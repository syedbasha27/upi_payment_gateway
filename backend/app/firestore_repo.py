import json
import os

import firebase_admin
from firebase_admin import credentials
from google.api_core.exceptions import AlreadyExists
from google.cloud import firestore as gcf
from google.cloud.firestore_v1.base_query import FieldFilter

from .models import DeliveryStatus, Merchant, Order, OrderStatus, WebhookDelivery
from .repository import Repository


class FirestoreRepository(Repository):
    """Firestore storage. Documents are plain JSON (ISO datetimes), so no custom types."""

    def __init__(self, db):
        self._db = db
        self._merchants = db.collection("merchants")
        self._orders = db.collection("orders")
        self._deliveries = db.collection("webhook_deliveries")
        self._credits = db.collection("credits")

    @classmethod
    def from_environment(cls):
        try:
            firebase_admin.get_app()
        except ValueError:
            raw = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON")
            if raw:
                firebase_admin.initialize_app(credentials.Certificate(json.loads(raw)))
            else:
                firebase_admin.initialize_app()
        return cls(gcf.Client())

    @staticmethod
    def _eq(collection, field, value):
        return collection.where(filter=FieldFilter(field, "==", value))

    # merchants
    def create_merchant(self, merchant):
        self._merchants.document(merchant.id).set(merchant.model_dump(mode="json"))

    def get_merchant(self, merchant_id):
        snap = self._merchants.document(merchant_id).get()
        return Merchant.model_validate(snap.to_dict()) if snap.exists else None

    def _find_merchant(self, field, value):
        for snap in self._eq(self._merchants, field, value).limit(1).stream():
            return Merchant.model_validate(snap.to_dict())
        return None

    def find_merchant_by_api_key_hash(self, key_hash):
        return self._find_merchant("api_key_hash", key_hash)

    def find_merchant_by_device_key_hash(self, key_hash):
        return self._find_merchant("device_key_hash", key_hash)

    # orders
    def create_order(self, order):
        self._orders.document(order.id).set(order.model_dump(mode="json"))

    def get_order(self, order_id):
        snap = self._orders.document(order_id).get()
        return Order.model_validate(snap.to_dict()) if snap.exists else None

    def find_order_by_idempotency_key(self, merchant_id, key):
        query = self._eq(self._orders, "merchant_id", merchant_id)
        query = query.where(filter=FieldFilter("idempotency_key", "==", key)).limit(1)
        for snap in query.stream():
            return Order.model_validate(snap.to_dict())
        return None

    def list_orders(self, merchant_id, statuses=None):
        wanted = set(statuses) if statuses is not None else None
        orders = []
        for snap in self._eq(self._orders, "merchant_id", merchant_id).stream():
            order = Order.model_validate(snap.to_dict())
            if wanted is None or order.status in wanted:
                orders.append(order)
        orders.sort(key=lambda order: order.created_at, reverse=True)
        return orders

    def _transition(self, order_id, from_status, to_status, confirmed_by, now,
                    delivery=None, require_open=False):
        ref = self._orders.document(order_id)
        delivery_ref = self._deliveries.document(delivery.id) if delivery else None

        @gcf.transactional
        def run(txn):
            snap = ref.get(transaction=txn)
            if not snap.exists:
                return None
            order = Order.model_validate(snap.to_dict())
            if order.status != from_status:
                return None
            if require_open and order.expires_at <= now:
                return None
            updated = order.model_copy(
                update={"status": to_status, "paid_at": now, "confirmed_by": confirmed_by}
            )
            txn.set(ref, updated.model_dump(mode="json"))
            if delivery_ref is not None:
                txn.set(delivery_ref, delivery.model_dump(mode="json"))
            return updated

        return run(self._db.transaction())

    def confirm_order(self, order_id, confirmed_by, now, delivery):
        return self._transition(
            order_id, OrderStatus.PENDING, OrderStatus.PAID, confirmed_by, now,
            delivery=delivery, require_open=True,
        )

    def mark_paid_late(self, order_id, confirmed_by, now):
        return self._transition(
            order_id, OrderStatus.EXPIRED, OrderStatus.PAID_LATE, confirmed_by, now
        )

    def _expire_one(self, ref, now):
        @gcf.transactional
        def run(txn):
            snap = ref.get(transaction=txn)
            if not snap.exists:
                return False
            order = Order.model_validate(snap.to_dict())
            if order.status != OrderStatus.PENDING or order.expires_at > now:
                return False
            txn.update(ref, {"status": OrderStatus.EXPIRED.value})
            return True

        return run(self._db.transaction())

    def expire_due_orders(self, now):
        count = 0
        for snap in self._eq(self._orders, "status", OrderStatus.PENDING.value).stream():
            order = Order.model_validate(snap.to_dict())
            if order.expires_at <= now and self._expire_one(snap.reference, now):
                count += 1
        return count

    # credits
    def register_credit(self, merchant_id, key):
        try:
            self._credits.document(f"{merchant_id}_{key}").create(
                {"merchant_id": merchant_id, "key": key}
            )
        except AlreadyExists:
            return False
        return True

    # webhook deliveries
    def list_due_deliveries(self, now, limit):
        due = []
        for snap in self._eq(self._deliveries, "status", DeliveryStatus.PENDING.value).stream():
            delivery = WebhookDelivery.model_validate(snap.to_dict())
            if delivery.next_attempt_at <= now:
                due.append(delivery)
        due.sort(key=lambda delivery: delivery.next_attempt_at)
        return due[:limit]

    def update_delivery(self, delivery):
        self._deliveries.document(delivery.id).set(delivery.model_dump(mode="json"))

    def list_deliveries(self, merchant_id):
        return [
            WebhookDelivery.model_validate(snap.to_dict())
            for snap in self._eq(self._deliveries, "merchant_id", merchant_id).stream()
        ]
