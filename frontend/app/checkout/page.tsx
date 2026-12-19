"use client";

import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { QRCodeSVG } from "qrcode.react";

import Countdown from "@/components/Countdown";
import SuccessMark from "@/components/SuccessMark";
import { ApiError, errorMessage, getCheckout } from "@/lib/api";
import type { AppLinks, Checkout } from "@/lib/api";
import { formatRupees } from "@/lib/format";

const APPS: { key: keyof AppLinks; label: string; mark: string }[] = [
  { key: "gpay", label: "Google Pay", mark: "G" },
  { key: "phonepe", label: "PhonePe", mark: "Pe" },
  { key: "paytm", label: "Paytm", mark: "Pt" },
  { key: "any", label: "Other UPI apps", mark: "UPI" },
];

function CheckoutInner() {
  const params = useSearchParams();
  const orderId = params.get("order");
  const [data, setData] = useState<Checkout | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!orderId) {
      return;
    }
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const poll = async () => {
      try {
        const next = await getCheckout(orderId);
        if (cancelled) {
          return;
        }
        setData(next);
        setError(null);
        if (next.status !== "pending") {
          return;
        }
      } catch (err) {
        if (cancelled) {
          return;
        }
        setError(errorMessage(err));
        if (err instanceof ApiError && err.status === 404) {
          return;
        }
      }
      timer = setTimeout(poll, 3000);
    };

    void poll();
    return () => {
      cancelled = true;
      if (timer) {
        clearTimeout(timer);
      }
    };
  }, [orderId]);

  useEffect(() => {
    if (!data || data.status !== "paid" || !data.return_url) {
      return;
    }
    const target = data.return_url;
    const id = setTimeout(() => {
      window.location.href = target;
    }, 2500);
    return () => clearTimeout(id);
  }, [data]);

  if (!orderId) {
    return (
      <div className="card result">
        <h2>Missing order</h2>
        <p className="muted">This payment link is incomplete. Please start the payment again.</p>
      </div>
    );
  }

  if (!data) {
    return error ? (
      <div className="card result">
        <h2>Payment page unavailable</h2>
        <p className="muted">{error}</p>
      </div>
    ) : (
      <div className="skeleton" aria-label="Loading payment" />
    );
  }

  if (data.status === "paid") {
    return (
      <div className="card result">
        <SuccessMark />
        <h2>Payment successful</h2>
        <p className="muted">
          {formatRupees(data.pay_amount)} paid to {data.merchant_name}.
        </p>
        {data.return_url ? (
          <>
            <p className="muted">Taking you back to the merchant...</p>
            <a className="btn btn-gold" href={data.return_url}>
              Continue now
            </a>
          </>
        ) : null}
      </div>
    );
  }

  if (data.status !== "pending") {
    return (
      <div className="card result">
        <div className="expired-mark" aria-hidden="true">
          !
        </div>
        <h2>This payment link has expired</h2>
        <p className="muted">
          If you already paid, the merchant will confirm it shortly. Otherwise, please start a new payment.
        </p>
        {data.return_url ? (
          <a className="btn btn-ghost" href={data.return_url}>
            Back to merchant
          </a>
        ) : null}
      </div>
    );
  }

  return (
    <div className="card">
      <div className="checkout-head">
        <div className="muted">Pay {data.merchant_name}</div>
        <div className="amount">{formatRupees(data.pay_amount)}</div>
        <span className="amount-note">Pay this exact amount so we can match your payment</span>
      </div>

      <div className="app-list">
        {APPS.map((app) => (
          <a className="app-btn" key={app.key} href={data.app_links[app.key]}>
            <span className="app-mark" aria-hidden="true">
              {app.mark}
            </span>
            {app.label}
          </a>
        ))}
      </div>

      <div className="qr-block">
        <QRCodeSVG value={data.upi_link} size={176} bgColor="#ffffff" fgColor="#1f2a44" />
        <span className="muted" style={{ fontSize: "0.85rem" }}>
          Or scan with any UPI app
        </span>
      </div>

      <div className="status-line" role="status">
        <span className="waiting">
          <span className="pulse-dot" aria-hidden="true" />
          Waiting for payment
          <span className="dots" aria-hidden="true">
            <span />
            <span />
            <span />
          </span>
        </span>
        <span>
          Expires in <Countdown expiresAt={data.expires_at} />
        </span>
      </div>
      {error ? <p className="muted" style={{ marginTop: "0.8rem" }}>Reconnecting... {error}</p> : null}
    </div>
  );
}

export default function CheckoutPage() {
  return (
    <div className="container checkout-wrap">
      <Suspense fallback={<div className="skeleton" aria-label="Loading payment" />}>
        <CheckoutInner />
      </Suspense>
    </div>
  );
}
