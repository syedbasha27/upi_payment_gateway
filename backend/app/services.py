import hashlib
import random
import uuid
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional

from .config import Settings
from .errors import Conflict, Forbidden, NotFound, Unauthorized, ValidationFailed
from .models import Merchant, Order, OrderStatus
from .repository import Repository
from .security import generate_token, hash_token
from .sms_parser import parse_credit_sms
from .upi import build_app_links, build_upi_query, paise_to_rupees_str, rupees_to_paise
from .webhooks import build_delivery

LATE_WINDOW = timedelta(hours=24)
MIN_AMOUNT_PAISE = 100
MAX_AMOUNT_PAISE = 10_000_000
AMOUNT_SLOTS = 100


def order_to_dict(order: Order, status: Optional[OrderStatus] = None) -> dict:
    return {
        "id": order.id,
        "reference": order.reference,
        "status": (status or order.status).value,
        "amount": paise_to_rupees_str(order.amount_paise),
        "pay_amount": paise_to_rupees_str(order.pay_amount_paise),
        "created_at": order.created_at.isoformat(),
        "expires_at": order.expires_at.isoformat(),
        "paid_at": order.paid_at.isoformat() if order.paid_at else None,
        "confirmed_by": order.confirmed_by,
    }


def merchant_to_dict(merchant: Merchant) -> dict:
    return {
        "id": merchant.id,
        "name": merchant.name,
        "upi_id": merchant.upi_id,
        "webhook_url": merchant.webhook_url,
    }


class EasyPayService:
    def __init__(
        self,
        repo: Repository,
        settings: Settings,
        clock: Optional[Callable[[], datetime]] = None,
        rng: Optional[random.Random] = None,
    ):
        self.repo = repo
        self.settings = settings
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._rng = rng or random.Random()

    def now(self) -> datetime:
        return self._clock()

    # merchants and auth
    def register_merchant(self, name: str, upi_id: str, webhook_url: Optional[str]):
        api_key = generate_token("epk")
        device_key = generate_token("epd")
        secret = generate_token("whsec")
        merchant = Merchant(
            id=uuid.uuid4().hex,
            name=name.strip(),
            upi_id=upi_id.strip(),
            webhook_url=webhook_url,
            webhook_secret=secret,
            api_key_hash=hash_token(api_key),
            device_key_hash=hash_token(device_key),
            created_at=self.now(),
        )
        self.repo.create_merchant(merchant)
        credentials = {"api_key": api_key, "device_key": device_key, "webhook_secret": secret}
        return merchant, credentials

    def authenticate_merchant(self, api_key: str) -> Merchant:
        merchant = self.repo.find_merchant_by_api_key_hash(hash_token(api_key))
        if merchant is None:
            raise Unauthorized("Invalid API key")
        return merchant

    def authenticate_device(self, device_key: str) -> Merchant:
        merchant = self.repo.find_merchant_by_device_key_hash(hash_token(device_key))
        if merchant is None:
            raise Unauthorized("Invalid device key")
        return merchant

    # orders
    def _effective_status(self, order: Order) -> OrderStatus:
        if order.status == OrderStatus.PENDING and order.expires_at <= self.now():
            return OrderStatus.EXPIRED
        return order.status

    def describe_order(self, order: Order) -> dict:
        data = order_to_dict(order, self._effective_status(order))
        query = build_upi_query(order.upi_id, order.merchant_name, order.pay_amount_paise, order.id)
        data["checkout_url"] = f"{self.settings.checkout_base_url}/checkout?order={order.id}"
        data["upi_link"] = f"upi://pay?{query}"
        data["app_links"] = build_app_links(query)
        return data

    def create_order(
        self,
        merchant: Merchant,
        amount_rupees,
        reference: str,
        return_url: Optional[str],
        idempotency_key: Optional[str],
    ) -> Order:
        if idempotency_key:
            existing = self.repo.find_order_by_idempotency_key(merchant.id, idempotency_key)
            if existing is not None:
                return existing

        amount_paise = rupees_to_paise(amount_rupees)
        if not MIN_AMOUNT_PAISE <= amount_paise <= MAX_AMOUNT_PAISE:
            raise ValidationFailed("Amount must be between 1 and 100000 rupees")

        now = self.now()
        self.repo.expire_due_orders(now)
        open_orders = self.repo.list_orders(merchant.id, [OrderStatus.PENDING])
        taken = {order.pay_amount_paise for order in open_orders}

        offsets = list(range(AMOUNT_SLOTS))
        self._rng.shuffle(offsets)
        pay_amount = None
        for offset in offsets:
            candidate = amount_paise + offset
            if candidate not in taken:
                pay_amount = candidate
                break
        if pay_amount is None:
            raise Conflict("Too many pending payments for this amount. Try again shortly.")

        order = Order(
            id=uuid.uuid4().hex,
            merchant_id=merchant.id,
            merchant_name=merchant.name,
            upi_id=merchant.upi_id,
            reference=reference,
            amount_paise=amount_paise,
            pay_amount_paise=pay_amount,
            created_at=now,
            expires_at=now + timedelta(seconds=self.settings.order_ttl_seconds),
            return_url=return_url,
            idempotency_key=idempotency_key,
        )
        self.repo.create_order(order)
        return order

    def _owned_order(self, merchant: Merchant, order_id: str) -> Order:
        order = self.repo.get_order(order_id)
        if order is None or order.merchant_id != merchant.id:
            raise NotFound("Order not found")
        return order

    def get_order(self, merchant: Merchant, order_id: str) -> Order:
        return self._owned_order(merchant, order_id)

    def list_merchant_orders(self, merchant: Merchant, status: Optional[OrderStatus]) -> list:
        self.repo.expire_due_orders(self.now())
        statuses = [status] if status else None
        return [order_to_dict(order) for order in self.repo.list_orders(merchant.id, statuses)]

    def checkout_view(self, order_id: str) -> dict:
        order = self.repo.get_order(order_id)
        if order is None:
            raise NotFound("Order not found")
        data = self.describe_order(order)
        return {
            "order_id": order.id,
            "status": data["status"],
            "merchant_name": order.merchant_name,
            "amount": data["amount"],
            "pay_amount": data["pay_amount"],
            "expires_at": data["expires_at"],
            "return_url": order.return_url,
            "upi_link": data["upi_link"],
            "app_links": data["app_links"],
        }

    # confirmation
    def _confirm(self, order: Order, confirmed_by: str, now: datetime) -> Optional[Order]:
        merchant = self.repo.get_merchant(order.merchant_id)
        delivery = None
        if merchant is not None and merchant.webhook_url:
            delivery = build_delivery(order, merchant, confirmed_by, now)
        return self.repo.confirm_order(order.id, confirmed_by, now, delivery)

    def approve_order(self, merchant: Merchant, order_id: str) -> Order:
        order = self._owned_order(merchant, order_id)
        now = self.now()
        self.repo.expire_due_orders(now)
        updated = self._confirm(order, "merchant", now)
        if updated is None:
            current = self.repo.get_order(order_id)
            raise Conflict(f"Order is {current.status.value} and cannot be approved")
        return updated

    def simulate_payment(self, merchant: Merchant, order_id: str) -> Order:
        if not self.settings.sandbox_enabled:
            raise Forbidden("Sandbox is disabled")
        order = self._owned_order(merchant, order_id)
        now = self.now()
        self.repo.expire_due_orders(now)
        updated = self._confirm(order, "sandbox", now)
        if updated is None:
            current = self.repo.get_order(order_id)
            raise Conflict(f"Order is {current.status.value} and cannot be paid")
        return updated

    def _sender_allowed(self, sender: str) -> bool:
        allowed = self.settings.allowed_sms_senders
        if not allowed:
            return True
        upper = sender.upper()
        return any(item.upper() in upper for item in allowed)

    def ingest_sms(self, merchant: Merchant, sender: str, body: str) -> dict:
        if not self._sender_allowed(sender):
            return {"result": "ignored", "reason": "sender_not_allowed"}
        parsed = parse_credit_sms(body)
        if parsed is None:
            return {"result": "ignored", "reason": "not_a_credit"}

        key = parsed.utr or hashlib.sha256(f"{sender}|{body}".encode("utf-8")).hexdigest()
        if not self.repo.register_credit(merchant.id, key):
            return {"result": "duplicate"}

        now = self.now()
        self.repo.expire_due_orders(now)

        pending = [
            order
            for order in self.repo.list_orders(merchant.id, [OrderStatus.PENDING])
            if order.pay_amount_paise == parsed.amount_paise
        ]
        if pending:
            oldest = min(pending, key=lambda order: order.created_at)
            updated = self._confirm(oldest, "sms", now)
            if updated is not None:
                return {"result": "matched", "order_id": updated.id}

        late = [
            order
            for order in self.repo.list_orders(merchant.id, [OrderStatus.EXPIRED])
            if order.pay_amount_paise == parsed.amount_paise and now - order.expires_at <= LATE_WINDOW
        ]
        if late:
            newest = max(late, key=lambda order: order.expires_at)
            updated = self.repo.mark_paid_late(newest.id, "sms", now)
            if updated is not None:
                return {"result": "matched_late", "order_id": updated.id}

        return {"result": "unmatched"}
