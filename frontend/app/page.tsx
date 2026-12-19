import Link from "next/link";

const FEATURES = [
  {
    mark: "\u20b9",
    title: "Any UPI app",
    text: "Customers choose Google Pay, PhonePe, Paytm or scan a QR code. Money goes straight to the merchant.",
  },
  {
    mark: "\u2713",
    title: "Automatic confirmation",
    text: "A companion app reads the bank credit SMS and confirms the order, with dashboard approval as a fallback.",
  },
  {
    mark: "\u2709",
    title: "Signed webhooks",
    text: "Your application is notified with an HMAC-signed webhook, retried with backoff until it is acknowledged.",
  },
];

const STEPS = [
  "Your server creates an order with one API call.",
  "The customer opens the checkout page and pays from any UPI app.",
  "EasyPay confirms the payment from the bank credit message or the merchant dashboard.",
  "Your application receives a signed webhook and unlocks the content.",
];

export default function HomePage() {
  return (
    <div className="container">
      <section className="hero">
        <span className="eyebrow">UPI payment gateway</span>
        <h1>UPI payments, made effortless.</h1>
        <p>
          Add UPI checkout to any application with a simple API, a ready-made payment page and automatic
          confirmation, built entirely on free services.
        </p>
        <div className="hero-actions">
          <Link href="/demo/" className="btn btn-gold">
            Try the demo
          </Link>
          <Link href="/dashboard/" className="btn btn-ghost">
            Merchant dashboard
          </Link>
        </div>
      </section>

      <section className="grid-3">
        {FEATURES.map((feature) => (
          <article className="card" key={feature.title}>
            <div className="feature-icon" aria-hidden="true">
              {feature.mark}
            </div>
            <h3>{feature.title}</h3>
            <p className="muted">{feature.text}</p>
          </article>
        ))}
      </section>

      <section className="card" style={{ marginTop: "1.5rem" }}>
        <h2>How it works</h2>
        <ol className="steps">
          {STEPS.map((step) => (
            <li key={step}>{step}</li>
          ))}
        </ol>
      </section>
    </div>
  );
}
