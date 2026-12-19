import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from typing import Optional

from fastapi import Depends, FastAPI, Header, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .config import Settings, load_settings
from .errors import EasyPayError, Unauthorized
from .models import Merchant, OrderStatus
from .repository import MemoryRepository
from .services import EasyPayService, merchant_to_dict, order_to_dict
from .webhooks import http_sender, process_due_deliveries

logger = logging.getLogger("easypay")


class MerchantCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    upi_id: str = Field(pattern=r"^[A-Za-z0-9.\-_]{2,256}@[A-Za-z][A-Za-z0-9]{1,63}$")
    webhook_url: Optional[str] = Field(default=None, max_length=500, pattern=r"^https?://")


class OrderCreate(BaseModel):
    amount: float = Field(gt=0, le=100000)
    reference: str = Field(min_length=1, max_length=100)
    return_url: Optional[str] = Field(default=None, max_length=500, pattern=r"^https?://")


class SmsIngest(BaseModel):
    sender: str = Field(min_length=1, max_length=40)
    body: str = Field(min_length=1, max_length=1000)


def _build_repository(settings: Settings):
    if settings.storage == "firestore":
        from .firestore_repo import FirestoreRepository

        return FirestoreRepository.from_environment()
    return MemoryRepository()


def create_app(settings=None, repo=None, clock=None, sender=None) -> FastAPI:
    settings = settings or load_settings()
    repo = repo if repo is not None else _build_repository(settings)
    sender = sender or http_sender
    service = EasyPayService(repo, settings, clock=clock)

    async def worker_loop():
        while True:
            try:
                now = service.now()
                await asyncio.to_thread(repo.expire_due_orders, now)
                await asyncio.to_thread(
                    process_due_deliveries, repo, now, sender, settings.webhook_max_attempts
                )
            except Exception:
                logger.exception("Worker iteration failed")
            await asyncio.sleep(settings.worker_poll_seconds)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        task = asyncio.create_task(worker_loop()) if settings.run_worker else None
        yield
        if task is not None:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    app = FastAPI(title="EasyPay API", version="1.0.0", lifespan=lifespan)
    app.state.service = service
    app.state.repo = repo
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(EasyPayError)
    async def handle_easypay_error(_request: Request, exc: EasyPayError):
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": exc.code, "message": exc.message}},
        )

    def current_merchant(authorization: Optional[str] = Header(default=None)) -> Merchant:
        if not authorization or not authorization.lower().startswith("bearer "):
            raise Unauthorized("Missing bearer API key")
        return service.authenticate_merchant(authorization[7:].strip())

    def current_device(x_device_key: Optional[str] = Header(default=None)) -> Merchant:
        if not x_device_key:
            raise Unauthorized("Missing X-Device-Key header")
        return service.authenticate_device(x_device_key.strip())

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/v1/merchants", status_code=201)
    def create_merchant(body: MerchantCreate):
        merchant, credentials = service.register_merchant(body.name, body.upi_id, body.webhook_url)
        return {"merchant": merchant_to_dict(merchant), "credentials": credentials}

    @app.post("/v1/orders", status_code=201)
    def create_order(
        body: OrderCreate,
        merchant: Merchant = Depends(current_merchant),
        idempotency_key: Optional[str] = Header(default=None, max_length=128),
    ):
        order = service.create_order(
            merchant, body.amount, body.reference, body.return_url, idempotency_key
        )
        return service.describe_order(order)

    @app.get("/v1/orders/{order_id}")
    def get_order(order_id: str, merchant: Merchant = Depends(current_merchant)):
        return service.describe_order(service.get_order(merchant, order_id))

    @app.get("/v1/merchant/orders")
    def list_orders(
        status: Optional[OrderStatus] = Query(default=None),
        merchant: Merchant = Depends(current_merchant),
    ):
        return {"orders": service.list_merchant_orders(merchant, status)}

    @app.post("/v1/orders/{order_id}/approve")
    def approve_order(order_id: str, merchant: Merchant = Depends(current_merchant)):
        return order_to_dict(service.approve_order(merchant, order_id))

    @app.post("/v1/sandbox/orders/{order_id}/pay")
    def sandbox_pay(order_id: str, merchant: Merchant = Depends(current_merchant)):
        return order_to_dict(service.simulate_payment(merchant, order_id))

    @app.post("/v1/ingest/sms")
    def ingest_sms(body: SmsIngest, merchant: Merchant = Depends(current_device)):
        return service.ingest_sms(merchant, body.sender, body.body)

    @app.get("/v1/checkout/{order_id}")
    def checkout(order_id: str):
        return service.checkout_view(order_id)

    return app
