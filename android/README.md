# EasyPay Listener (Android)

A small native app for the **merchant's phone**. When a bank credit SMS arrives it forwards the
text to `POST /v1/ingest/sms` on your EasyPay server, which matches the amount to an open order
and confirms it automatically. Customers never install anything.

## Build and install

1. Install Android Studio and open the `android/` folder. Let it sync Gradle (accept upgrade
   suggestions if it offers any, and let it create the Gradle wrapper).
2. Run the unit tests: right-click `app/src/test` > Run Tests, or `./gradlew test`.
3. Build a debug APK: Build > Build APK(s), then copy it to the phone and install it.
   Because Google Play restricts the SMS permission, this app is meant to be installed directly.

## Set up on the phone

1. Open the app, enter your backend address (`https://...onrender.com`) and the **device key**
   shown when you created the merchant on the dashboard, then press Save.
2. Press "Allow SMS access" and accept.
3. Press "Test connection". You should see "Server reachable".
4. Keep the app allowed to run in the background: on Samsung, Xiaomi and similar phones, turn off
   battery optimisation for the app and allow auto-start.

## What it uploads

Only messages from alphanumeric sender IDs (like `VM-HDFCBK`) that mention a credit and an amount, and never
a message that mentions a debit. OTPs, personal messages and chats stay on the phone. The server
filters again using `EASYPAY_ALLOWED_SMS_SENDERS`. The SMS text is never written to the app's log.

## Reliability

Uploads go through WorkManager: they wait for a network connection and retry with exponential
backoff on server errors, and give up after 8 tries. The server de-duplicates by UTR, so a
retried message cannot confirm two orders.

## Testing without a real payment

- Emulator: use Extended controls > Phone > SMS to send a message. If it rejects a text sender,
  test on a real phone instead.
- Or skip SMS entirely: use the dashboard's "I received it" button or the sandbox pay button.

## Security notes

- The device key is a secret. The app refuses to send it over plain `http://` except to local
  development servers (`10.0.2.2`, `localhost`, `192.168.x.x`).
- `usesCleartextTraffic` is enabled only so local testing works. Remove it from the manifest for a
  production build.
- Do not share the APK with the device key typed in. Each merchant uses their own key.
