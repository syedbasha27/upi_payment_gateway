import threading
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Iterable, List, Optional

from .models import DeliveryStatus, Merchant, Order, OrderStatus, WebhookDelivery


class Repository(ABC):
    """Storage contract. confirm_order must be atomic in every implementation."""

    @abstractmethod
    def create_merchant(self, merchant: Merchant) -> None:
        pass

    @abstractmethod
    def get_merchant(self, merchant_id: str) -> Optional[Merchant]:
        pass

    @abstractmethod
    def find_merchant_by_api_key_hash(self, key_hash: str) -> Optional[Merchant]:
        pass

    @abstractmethod
    def find_merchant_by_device_key_hash(self, key_hash: str) -> Optional[Merchant]:
        pass

    @abstractmethod
    def create_order(self, order: Order) -> None:
        pass

    @abstractmethod
    def get_order(self, order_id: str) -> Optional[Order]:
        pass

    @abstractmethod
    def find_order_by_idempotency_key(self, merchant_id: str, key: str) -> Optional[Order]:
        pass

    @abstractmethod
    def list_orders(
        self, merchant_id: str, statuses: Optional[Iterable[OrderStatus]] = None
    ) -> List[Order]:
        pass

    @abstractmethod
    def confirm_order(
        self,
        order_id: str,
        confirmed_by: str,
        now: datetime,
        delivery: Optional[WebhookDelivery],
    ) -> Optional[Order]:
        """pending -> paid and enqueue the webhook, atomically. None if not possible."""

    @abstractmethod
    def mark_paid_late(self, order_id: str, confirmed_by: str, now: datetime) -> Optional[Order]:
        """expired -> paid_late. None if the order is not expired."""

    @abstractmethod
    def expire_due_orders(self, now: datetime) -> int:
        pass

    @abstractmethod
    def register_credit(self, merchant_id: str, key: str) -> bool:
        """Record a bank credit once. False if this credit was already recorded."""

    @abstractmethod
    def list_due_deliveries(self, now: datetime, limit: int) -> List[WebhookDelivery]:
        pass

    @abstractmethod
    def update_delivery(self, delivery: WebhookDelivery) -> None:
        pass

    @abstractmethod
    def list_deliveries(self, merchant_id: str) -> List[WebhookDelivery]:
        pass


class MemoryRepository(Repository):
    """In-memory storage for tests and local demos."""

    def __init__(self):
        self._lock = threading.RLock()
        self._merchants = {}
        self._orders = {}
        self._deliveries = {}
        self._credits = set()

    def create_merchant(self, merchant):
        with self._lock:
            self._merchants[merchant.id] = merchant.model_copy(deep=True)

    def get_merchant(self, merchant_id):
        with self._lock:
            merchant = self._merchants.get(merchant_id)
            return merchant.model_copy(deep=True) if merchant else None

    def find_merchant_by_api_key_hash(self, key_hash):
        with self._lock:
            for merchant in self._merchants.values():
                if merchant.api_key_hash == key_hash:
                    return merchant.model_copy(deep=True)
        return None

    def find_merchant_by_device_key_hash(self, key_hash):
        with self._lock:
            for merchant in self._merchants.values():
                if merchant.device_key_hash == key_hash:
                    return merchant.model_copy(deep=True)
        return None

    def create_order(self, order):
        with self._lock:
            self._orders[order.id] = order.model_copy(deep=True)

    def get_order(self, order_id):
        with self._lock:
            order = self._orders.get(order_id)
            return order.model_copy(deep=True) if order else None

    def find_order_by_idempotency_key(self, merchant_id, key):
        with self._lock:
            for order in self._orders.values():
                if order.merchant_id == merchant_id and order.idempotency_key == key:
                    return order.model_copy(deep=True)
        return None

    def list_orders(self, merchant_id, statuses=None):
        wanted = set(statuses) if statuses is not None else None
        with self._lock:
            result = [
                order.model_copy(deep=True)
                for order in self._orders.values()
                if order.merchant_id == merchant_id and (wanted is None or order.status in wanted)
            ]
        result.sort(key=lambda order: order.created_at, reverse=True)
        return result

    def _transition(self, order_id, from_status, to_status, confirmed_by, now,
                    delivery=None, require_open=False):
        with self._lock:
            order = self._orders.get(order_id)
            if order is None or order.status != from_status:
                return None
            if require_open and order.expires_at <= now:
                return None
            updated = order.model_copy(
                update={"status": to_status, "paid_at": now, "confirmed_by": confirmed_by}
            )
            self._orders[order_id] = updated
            if delivery is not None:
                self._deliveries[delivery.id] = delivery.model_copy(deep=True)
            return updated.model_copy(deep=True)

    def confirm_order(self, order_id, confirmed_by, now, delivery):
        return self._transition(
            order_id, OrderStatus.PENDING, OrderStatus.PAID, confirmed_by, now,
            delivery=delivery, require_open=True,
        )

    def mark_paid_late(self, order_id, confirmed_by, now):
        return self._transition(
            order_id, OrderStatus.EXPIRED, OrderStatus.PAID_LATE, confirmed_by, now
        )

    def expire_due_orders(self, now):
        with self._lock:
            count = 0
            for order_id, order in list(self._orders.items()):
                if order.status == OrderStatus.PENDING and order.expires_at <= now:
                    self._orders[order_id] = order.model_copy(update={"status": OrderStatus.EXPIRED})
                    count += 1
            return count

    def register_credit(self, merchant_id, key):
        with self._lock:
            entry = (merchant_id, key)
            if entry in self._credits:
                return False
            self._credits.add(entry)
            return True

    def list_due_deliveries(self, now, limit):
        with self._lock:
            due = [
                delivery.model_copy(deep=True)
                for delivery in self._deliveries.values()
                if delivery.status == DeliveryStatus.PENDING and delivery.next_attempt_at <= now
            ]
        due.sort(key=lambda delivery: delivery.next_attempt_at)
        return due[:limit]

    def update_delivery(self, delivery):
        with self._lock:
            self._deliveries[delivery.id] = delivery.model_copy(deep=True)

    def list_deliveries(self, merchant_id):
        with self._lock:
            return [
                delivery.model_copy(deep=True)
                for delivery in self._deliveries.values()
                if delivery.merchant_id == merchant_id
            ]
