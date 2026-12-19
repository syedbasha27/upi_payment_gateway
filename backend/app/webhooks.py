import json
import uuid
from datetime import datetime, timedelta
from typing import Callable, Dict

import httpx

from .models import DeliveryStatus, Merchant, Order, WebhookDelivery
from .repository import Repository
from .security import sign_webhook
from .upi import paise_to_rupees_str

Sender = Callable[[str, bytes, Dict[str, str]], int]


def build_delivery(order: Order, merchant: Merchant, confirmed_by: str, now: datetime) -> WebhookDelivery:
    event_id = uuid.uuid4().hex
    payload = {
        "event_id": event_id,
        "type": "payment.success",
        "created_at": now.isoformat(),
        "data": {
            "order_id": order.id,
            "reference": order.reference,
            "amount": paise_to_rupees_str(order.amount_paise),
            "paid_amount": paise_to_rupees_str(order.pay_amount_paise),
            "confirmed_by": confirmed_by,
        },
    }
    body = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    return WebhookDelivery(
        id=uuid.uuid4().hex,
        merchant_id=merchant.id,
        order_id=order.id,
        event_id=event_id,
        url=merchant.webhook_url,
        body=body,
        next_attempt_at=now,
    )


def backoff_seconds(attempts: int) -> int:
    """5s, 10s, 20s, ... capped at 10 minutes. attempts is the count already made (>= 1)."""
    return min(5 * 2 ** (attempts - 1), 600)


def http_sender(url: str, body: bytes, headers: Dict[str, str]) -> int:
    response = httpx.post(url, content=body, headers=headers, timeout=10.0)
    return response.status_code


def process_due_deliveries(
    repo: Repository,
    now: datetime,
    sender: Sender = http_sender,
    max_attempts: int = 6,
    limit: int = 50,
) -> int:
    processed = 0
    for delivery in repo.list_due_deliveries(now, limit):
        merchant = repo.get_merchant(delivery.merchant_id)
        if merchant is None:
            delivery.status = DeliveryStatus.DEAD
            delivery.last_error = "merchant not found"
            repo.update_delivery(delivery)
            processed += 1
            continue

        body = delivery.body.encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "X-EasyPay-Event-Id": delivery.event_id,
            "X-EasyPay-Signature": sign_webhook(merchant.webhook_secret, body, int(now.timestamp())),
        }
        error = None
        try:
            status_code = sender(delivery.url, body, headers)
            ok = 200 <= status_code < 300
            if not ok:
                error = f"HTTP {status_code}"
        except Exception as exc:  # network errors are expected and retried
            ok = False
            error = str(exc)[:200] or exc.__class__.__name__

        delivery.attempts += 1
        if ok:
            delivery.status = DeliveryStatus.DELIVERED
            delivery.last_error = None
        elif delivery.attempts >= max_attempts:
            delivery.status = DeliveryStatus.DEAD
            delivery.last_error = error
        else:
            delivery.next_attempt_at = now + timedelta(seconds=backoff_seconds(delivery.attempts))
            delivery.last_error = error
        repo.update_delivery(delivery)
        processed += 1
    return processed
