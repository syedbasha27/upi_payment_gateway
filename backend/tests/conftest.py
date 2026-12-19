from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.repository import MemoryRepository
from app.services import EasyPayService


class FakeClock:
    def __init__(self):
        self.current = datetime(2026, 12, 6, 10, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.current

    def advance(self, seconds):
        self.current = self.current + timedelta(seconds=seconds)


class FakeSender:
    def __init__(self):
        self.calls = []
        self.status = 200

    def __call__(self, url, body, headers):
        self.calls.append({"url": url, "body": body, "headers": headers})
        return self.status


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def sender():
    return FakeSender()


@pytest.fixture
def settings():
    return Settings(
        run_worker=False,
        allowed_sms_senders=("HDFCBK",),
        webhook_max_attempts=3,
        order_ttl_seconds=600,
    )


@pytest.fixture
def repo():
    return MemoryRepository()


@pytest.fixture
def service(repo, settings, clock):
    return EasyPayService(repo, settings, clock=clock)


@pytest.fixture
def merchant_creds(service):
    return service.register_merchant("Test Store", "store@okbank", "https://shop.example/webhook")


@pytest.fixture
def client(repo, settings, clock, sender):
    app = create_app(settings=settings, repo=repo, clock=clock, sender=sender)
    return TestClient(app)
