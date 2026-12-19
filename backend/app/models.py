from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel


class OrderStatus(str, Enum):
    PENDING = "pending"
    PAID = "paid"
    EXPIRED = "expired"
    PAID_LATE = "paid_late"


class DeliveryStatus(str, Enum):
    PENDING = "pending"
    DELIVERED = "delivered"
    DEAD = "dead"


class Merchant(BaseModel):
    id: str
    name: str
    upi_id: str
    webhook_url: Optional[str] = None
    webhook_secret: str
    api_key_hash: str
    device_key_hash: str
    created_at: datetime


class Order(BaseModel):
    id: str
    merchant_id: str
    merchant_name: str
    upi_id: str
    reference: str
    amount_paise: int
    pay_amount_paise: int
    status: OrderStatus = OrderStatus.PENDING
    created_at: datetime
    expires_at: datetime
    paid_at: Optional[datetime] = None
    confirmed_by: Optional[str] = None
    return_url: Optional[str] = None
    idempotency_key: Optional[str] = None


class WebhookDelivery(BaseModel):
    id: str
    merchant_id: str
    order_id: str
    event_id: str
    url: str
    body: str
    status: DeliveryStatus = DeliveryStatus.PENDING
    attempts: int = 0
    next_attempt_at: datetime
    last_error: Optional[str] = None
