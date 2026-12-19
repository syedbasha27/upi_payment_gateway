import os
from dataclasses import dataclass


def _flag(value, default):
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _csv(value):
    return tuple(part.strip() for part in (value or "").split(",") if part.strip())


@dataclass(frozen=True)
class Settings:
    storage: str = "memory"
    sandbox_enabled: bool = True
    run_worker: bool = True
    order_ttl_seconds: int = 600
    webhook_max_attempts: int = 6
    worker_poll_seconds: float = 5.0
    allowed_sms_senders: tuple = ()
    cors_origins: tuple = ("http://localhost:3000",)
    checkout_base_url: str = "http://localhost:3000"


def load_settings() -> Settings:
    return Settings(
        storage=os.getenv("EASYPAY_STORAGE", "memory").strip().lower(),
        sandbox_enabled=_flag(os.getenv("EASYPAY_SANDBOX"), True),
        run_worker=_flag(os.getenv("EASYPAY_RUN_WORKER"), True),
        order_ttl_seconds=int(os.getenv("EASYPAY_ORDER_TTL_SECONDS", "600")),
        webhook_max_attempts=int(os.getenv("EASYPAY_WEBHOOK_MAX_ATTEMPTS", "6")),
        worker_poll_seconds=float(os.getenv("EASYPAY_WORKER_POLL_SECONDS", "5")),
        allowed_sms_senders=_csv(os.getenv("EASYPAY_ALLOWED_SMS_SENDERS")),
        cors_origins=_csv(os.getenv("EASYPAY_CORS_ORIGINS")) or ("http://localhost:3000",),
        checkout_base_url=os.getenv("EASYPAY_CHECKOUT_BASE_URL", "http://localhost:3000").rstrip("/"),
    )
