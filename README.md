# EasyPay: UPI Payment Gateway

EasyPay lets any web application accept UPI payments through a simple API and a ready-made
checkout page. The customer picks a UPI app (or scans a QR code) and pays **directly to the
merchant's UPI ID**. EasyPay confirms the payment automatically from the merchant's bank SMS (or
manually from a dashboard) and then notifies the application with a **signed webhook** so it can
unlock the paid content.

The whole system runs on free tiers: Firebase Hosting and Firestore, Render, and an Android app
for the merchant's phone. It is a college project built to demonstrate the architecture of a real
payment gateway, and it is not a licensed payment service.

## Why it exists

Real gateways such as Razorpay get payment confirmation from a bank callback, which requires
being a licensed payment aggregator. EasyPay replaces that callback with signals a small merchant
already has (the bank's credit SMS and their own judgement) while keeping the rest of the design
production-style: orders, a state machine, idempotency, atomic confirmation, signed and retried
webhooks, and reconciliation of edge cases.

## Architecture

```
 Merchant app/server           EasyPay backend (FastAPI)            Merchant phone
 ---------------------         -------------------------            --------------
 POST /v1/orders  -----------> create order, unique amount
                                          |                          bank credit SMS
 Customer --> checkout page <-- GET /v1/checkout/{id}                       |
   |  (UPI app buttons + QR)              |                          Android Listener
   v                                      v                                 |
 pays in a UPI app            +-- confirm_order (atomic) <-- POST /v1/ingest/sms
 (money goes to merchant)     |         ^
                              |         +-- dashboard: "I received it"
                              v
                     webhook worker --signed POST--> merchant server --> unlocks content
                              |
                          Firestore (orders, deliveries, credits)
```

## Payment flow

1. The merchant server calls `POST /v1/orders` and gets an order, a UPI link and a checkout URL.
2. EasyPay reserves a unique payable amount (for example Rs 499.37) for 10 minutes.
3. The customer opens the checkout page, pays in any UPI app, and waits on a live status screen.
4. Confirmation arrives from one of two sources: the Android listener (automatic) or the merchant
   dashboard (manual). Whichever comes first wins; the other becomes a no-op.
5. In the same transaction the order becomes `paid` and a webhook row is queued.
6. The worker sends an HMAC-signed `payment.success` webhook, retrying with backoff.
7. The merchant server verifies the signature, then unlocks the content. The checkout page moves on.

## Technology

| Layer | Choice |
|---|---|
| Frontend | Next.js 14, TypeScript, static export on Firebase Hosting |
| Backend | FastAPI, Pydantic v2, httpx |
| Database | Firestore (Spark plan) through the Admin SDK, with an in-memory store for tests |
| Merchant device | Kotlin Android app: BroadcastReceiver and WorkManager |
| Security | Hashed API keys, device keys, HMAC-SHA256 webhook signatures with timestamps |
| Testing | pytest (backend), JUnit (Android) |

## Repository layout

```
easypay/
|-- backend/    FastAPI service, tests, Dockerfile
|-- frontend/   Checkout, dashboard and PDF demo (Next.js)
`-- android/    SMS listener app for the merchant's phone
```

Each folder has its own README with setup steps.

## Quick start (local, about 10 minutes)

```bash
# 1. backend
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && pytest
uvicorn app.main:create_app --factory --reload          # http://localhost:8000/docs

# 2. frontend (new terminal)
cd frontend && npm install && cp .env.example .env.local && npm run dev   # http://localhost:3000
```

On Windows, activate the virtual environment with `.venv\Scripts\activate` and copy the env file with
`copy .env.example .env.local`.

Then open `/dashboard` to create a merchant, use `/demo` to start a payment, and confirm it with the
dashboard button or the sandbox button. The Android app is optional for the first run.

## Design decisions worth explaining

- **Unique amounts:** each open order gets 0 to 99 extra paise, so one bank credit maps to exactly one order.
- **Atomic confirmation:** a single transaction moves `pending` to `paid` and writes the webhook row
  (the outbox pattern). SMS and dashboard confirmations cannot both win, and a paid order always
  produces its webhook.
- **Idempotency:** orders accept an `Idempotency-Key`; credits are de-duplicated by UTR; webhooks carry an `event_id`.
- **Signed webhooks:** `HMAC_SHA256(secret, timestamp + "." + body)` with a 5-minute tolerance against replay.
- **Late payments:** a credit within 24 hours after expiry becomes `paid_late` for the merchant to resolve.
- **Storage abstraction:** a `Repository` interface with memory and Firestore implementations.
- **Privacy:** the Android app uploads only credit alerts from alphanumeric bank senders.

## How this differs from a production gateway

| Production gateway | EasyPay |
|---|---|
| Bank sends an authoritative callback | A phone SMS or merchant approval is the signal |
| Licensed aggregator holds and settles funds | Money goes straight to the merchant; EasyPay never holds funds |
| Daily settlement files for reconciliation | Credits are matched by amount, time window and UTR |
| Redundant infrastructure | Single free-tier instance |

To go live, integrate a licensed provider (for example Razorpay or Cashfree) behind the same
interface instead of the SMS listener.

## Known limitations

- A missed or delayed SMS leaves an order pending until the merchant approves it; the phone must be online.
- Sign-up is open and webhook URLs are not checked against private networks.
- Amount reservation assumes a single server instance, and up to 100 open orders per amount.
- The Firestore adapter is not covered by automated tests; verify it with the emulator or a real project.
- Render's free tier sleeps when idle, which pauses retries until it wakes.

## Testing

- Backend: `cd backend && pytest` (security, UPI links, SMS parsing, services, webhooks, API).
- Android: `cd android && ./gradlew test`.
- Frontend: `npm run typecheck && npm run build`.

## References

- Kumar, Kishore, Lu and Prakash, "Security Analysis of Unified Payments Interface and Payment Apps in India", USENIX Security 2020.
- OWASP, Third Party Payment Gateway Integration Cheat Sheet.
- Cashfree documentation on webhook signature verification.
- RBI consolidated directions on payment aggregators (September 2025).
