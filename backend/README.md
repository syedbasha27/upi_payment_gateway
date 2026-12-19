# EasyPay Backend (FastAPI)

REST API for the EasyPay UPI payment gateway: merchants, orders with unique payable
amounts, SMS and dashboard confirmation, and signed webhook delivery.

## Quick start

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                                  # optional
pytest                                                # all tests run in memory
uvicorn app.main:create_app --factory --reload        # http://localhost:8000/docs
```

By default the API stores data in memory, so it is ready to demo with no setup.

## Using Firestore (free Spark plan)

1. Firebase console: create a project, enable Firestore (production mode).
2. Project settings > Service accounts > Generate new private key.
3. Set `EASYPAY_STORAGE=firestore` and put the whole JSON in `FIREBASE_SERVICE_ACCOUNT_JSON`
   (or point `GOOGLE_APPLICATION_CREDENTIALS` at the file).
4. Firestore rules: deny all client access (`allow read, write: if false;`). Only this
   backend, through the Admin SDK, reads and writes data.

Collections: `merchants`, `orders`, `webhook_deliveries`, `credits`.

## Deploy on Render (free tier)

- New Web Service from the repo, root directory `backend`.
- Build: `pip install -r requirements.txt`
- Start: `uvicorn app.main:create_app --factory --host 0.0.0.0 --port $PORT`
- Add the variables from `.env.example`. Set `EASYPAY_CORS_ORIGINS` and
  `EASYPAY_CHECKOUT_BASE_URL` to your Firebase Hosting URL.
- The free tier sleeps when idle, which pauses the webhook worker. Ping `/health` every
  10 minutes with a free cron service to keep it awake.

## API

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/v1/merchants` | none | Sign up; returns API key, device key, webhook secret (shown once) |
| POST | `/v1/orders` | Bearer API key | Create an order (`Idempotency-Key` header supported) |
| GET | `/v1/orders/{id}` | Bearer API key | Read one order |
| GET | `/v1/merchant/orders?status=pending` | Bearer API key | Dashboard list |
| POST | `/v1/orders/{id}/approve` | Bearer API key | Merchant confirms a payment |
| POST | `/v1/sandbox/orders/{id}/pay` | Bearer API key | Simulate a payment (sandbox only) |
| POST | `/v1/ingest/sms` | `X-Device-Key` | Android listener posts a bank SMS |
| GET | `/v1/checkout/{id}` | none | Public status for the checkout and waiting page |

Interactive docs are at `/docs`.

## Webhooks

Header `X-EasyPay-Signature: t=<unix>,v1=<hex>` where `v1 = HMAC_SHA256(secret, "<t>." + raw_body)`.
Reject signatures older than 5 minutes, and ignore an `event_id` you have already processed.
Retries use 5s, 10s, 20s... (cap 10 minutes), then the delivery is marked `dead`.

## Design notes

- **Unique amounts:** each open order gets `amount + 0..99 paise`, so a bank credit maps to one
  order. Up to 100 open orders per amount; the 101st gets 409.
- **Atomic confirmation:** `confirm_order` is a transaction (pending to paid plus the webhook
  row), so SMS and dashboard confirmations cannot both win and a paid order always has its webhook.
- **Late payments:** a credit that arrives within 24 hours of expiry marks the order `paid_late`
  with no webhook, for the merchant to resolve.
- **Storage abstraction:** `Repository` has a memory and a Firestore implementation, so tests
  need no Firebase.

## Known limits (be upfront about these)

- Sign-up is open and webhook URLs are not checked against private networks. Add both before any public use.
- Order creation reserves amounts without a transaction, so it assumes one server instance.
- `expire_due_orders` scans pending orders; fine for a demo, not for large volumes.
- The Firestore adapter is not covered by the automated tests. Test it manually with the
  Firestore emulator or a real project before relying on it.
