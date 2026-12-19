# EasyPay Frontend (Next.js)

Static Next.js 14 app (TypeScript) that provides the customer checkout, the merchant
dashboard and a pay-to-read PDF demo. It exports to plain HTML so it deploys on Firebase
Hosting's free Spark plan.

## Pages

| Route | Purpose |
|---|---|
| `/` | Landing page |
| `/checkout?order=<id>` | Customer payment page: UPI app buttons, QR code, live waiting state |
| `/dashboard` | Create a merchant, see pending payments, press "I received it" |
| `/demo` | Sample merchant site that unlocks PDFs after payment |

## Run locally

```bash
cd frontend
npm install
cp .env.example .env.local        # Windows: copy .env.example .env.local
npm run dev                       # http://localhost:3000
npm run typecheck
```

Start the backend first (`uvicorn app.main:create_app --factory --reload` in `backend/`).
The backend's `EASYPAY_CORS_ORIGINS` and `EASYPAY_CHECKOUT_BASE_URL` must match this app's URL.

## Try the whole flow in two minutes

1. Open `/dashboard`, create a merchant, and copy the API key.
2. Open `/demo`, paste the API key, and press "Unlock".
3. You land on the checkout page. Either press "I received it" on the dashboard in another tab,
   or return to `/demo` and use "Simulate payment (sandbox)".
4. The checkout shows the animated success state and sends you back, and the PDF unlocks.

Sample PDFs: the setup script generates three simple placeholder files in `public/samples/`
(`os-notes.pdf`, `dbms-handbook.pdf`, `cn-cheatsheet.pdf`). Replace them with real notes if you like.
Files in `public/` are public, so this demo does not truly protect them. A real merchant serves PDFs
from its server after verifying the signed webhook (see the backend README).

## Deploy to Firebase Hosting (free)

```bash
npm install -g firebase-tools
firebase login
firebase init hosting        # choose your project; public directory: out; single-page app: No
npm run build                # creates the out/ folder
firebase deploy --only hosting
```

`firebase.json` is already configured with `trailingSlash` so `/checkout/?order=...` works.
Set `NEXT_PUBLIC_API_URL` to your Render URL **before** `npm run build`, because it is
baked in at build time.

## Design notes

- Palette (in `app/globals.css`): ivory paper, navy ink, antique gold, sage for success, rose for errors.
- Fonts: Playfair Display (headings) and Inter (body) via `next/font`, downloaded at build time,
  so the first build needs an internet connection.
- Motion: fade-ups, a pulsing waiting state, a drawn checkmark, hover lifts; all disabled
  when the visitor prefers reduced motion.
- The checkout polls `GET /v1/checkout/{id}` every 3 seconds and stops when the order is final.
  Firestore's free tier allows 50,000 reads per day, so keep an eye on this if many people wait at once.
- The QR code is hidden on small screens, where the app buttons are more useful.

## Known limits

- The demo stores the API key in the browser's local storage. That is acceptable only for a
  test merchant; real integrations call EasyPay from a server.
- No automated frontend tests are included. Run `npm run typecheck` and `npm run build` as a check.
