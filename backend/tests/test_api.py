from app.config import Settings
from app.main import create_app
from app.repository import MemoryRepository
from fastapi.testclient import TestClient


def register(client, **overrides):
    payload = {"name": "Demo Store", "upi_id": "demo@okbank", "webhook_url": "https://shop.example/hook"}
    payload.update(overrides)
    response = client.post("/v1/merchants", json=payload)
    assert response.status_code == 201
    return response.json()["credentials"]


def bearer(creds):
    return {"Authorization": f"Bearer {creds['api_key']}"}


def make_order(client, creds, amount=499, **extra):
    response = client.post(
        "/v1/orders", json={"amount": amount, "reference": "pdf_1"}, headers={**bearer(creds), **extra}
    )
    assert response.status_code == 201
    return response.json()


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_signup_rejects_an_invalid_upi_id(client):
    response = client.post("/v1/merchants", json={"name": "Bad Store", "upi_id": "not-a-upi-id"})
    assert response.status_code == 422


def test_orders_require_a_valid_api_key(client):
    body = {"amount": 10, "reference": "x"}
    assert client.post("/v1/orders", json=body).status_code == 401
    bad = client.post("/v1/orders", json=body, headers={"Authorization": "Bearer nope"})
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "unauthorized"


def test_order_response_contains_checkout_and_upi_links(client):
    order = make_order(client, register(client))
    assert order["status"] == "pending"
    assert "/checkout?order=" in order["checkout_url"]
    assert order["upi_link"].startswith("upi://pay?")
    assert set(order["app_links"]) == {"any", "gpay", "phonepe", "paytm"}
    assert float(order["pay_amount"]) >= 499


def test_full_sandbox_flow_unlocks_the_checkout(client):
    creds = register(client)
    order = make_order(client, creds)
    assert client.get(f"/v1/checkout/{order['id']}").json()["status"] == "pending"
    paid = client.post(f"/v1/sandbox/orders/{order['id']}/pay", headers=bearer(creds))
    assert paid.status_code == 200 and paid.json()["confirmed_by"] == "sandbox"
    assert client.get(f"/v1/checkout/{order['id']}").json()["status"] == "paid"


def test_dashboard_approval_flow(client):
    creds = register(client)
    order = make_order(client, creds)
    pending = client.get("/v1/merchant/orders?status=pending", headers=bearer(creds)).json()["orders"]
    assert [item["id"] for item in pending] == [order["id"]]
    approved = client.post(f"/v1/orders/{order['id']}/approve", headers=bearer(creds))
    assert approved.json()["status"] == "paid"
    again = client.post(f"/v1/orders/{order['id']}/approve", headers=bearer(creds))
    assert again.status_code == 409


def test_sms_ingest_matches_with_the_device_key(client):
    creds = register(client)
    order = make_order(client, creds)
    sms = {
        "sender": "VM-HDFCBK",
        "body": f"Rs {order['pay_amount']} credited to a/c XX1234 UPI Ref No 412345678901",
    }
    response = client.post("/v1/ingest/sms", json=sms, headers={"X-Device-Key": creds["device_key"]})
    assert response.status_code == 200
    assert response.json() == {"result": "matched", "order_id": order["id"]}
    assert client.get(f"/v1/checkout/{order['id']}").json()["status"] == "paid"


def test_sms_ingest_rejects_wrong_keys(client):
    creds = register(client)
    sms = {"sender": "VM-HDFCBK", "body": "Rs 10.00 credited"}
    assert client.post("/v1/ingest/sms", json=sms).status_code == 401
    wrong = client.post("/v1/ingest/sms", json=sms, headers={"X-Device-Key": creds["api_key"]})
    assert wrong.status_code == 401


def test_idempotency_key_replays_the_same_order(client):
    creds = register(client)
    first = make_order(client, creds, **{"Idempotency-Key": "purchase-42"})
    second = make_order(client, creds, **{"Idempotency-Key": "purchase-42"})
    assert first["id"] == second["id"]


def test_unknown_checkout_order_is_404(client):
    assert client.get("/v1/checkout/does-not-exist").status_code == 404


def test_sandbox_can_be_disabled(clock, sender):
    app = create_app(
        settings=Settings(run_worker=False, sandbox_enabled=False),
        repo=MemoryRepository(),
        clock=clock,
        sender=sender,
    )
    local_client = TestClient(app)
    creds = register(local_client)
    order = make_order(local_client, creds)
    response = local_client.post(f"/v1/sandbox/orders/{order['id']}/pay", headers=bearer(creds))
    assert response.status_code == 403
