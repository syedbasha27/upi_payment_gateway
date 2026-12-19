"use client";

import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";

import Countdown from "@/components/Countdown";
import StatusBadge from "@/components/StatusBadge";
import { ApiError, approveOrder, createMerchant, errorMessage, listOrders } from "@/lib/api";
import type { Credentials, OrderStatus, OrderSummary } from "@/lib/api";
import { formatDateTime, formatRupees } from "@/lib/format";
import { API_KEY_SLOT, readStore, removeStore, writeStore } from "@/lib/store";

type Filter = OrderStatus | "all";

const FILTERS: { value: Filter; label: string }[] = [
  { value: "pending", label: "Pending" },
  { value: "paid", label: "Paid" },
  { value: "paid_late", label: "Paid late" },
  { value: "expired", label: "Expired" },
  { value: "all", label: "All" },
];

function CopyField({ label, value }: { label: string; value: string }) {
  const [copied, setCopied] = useState(false);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // clipboard unavailable; the value is visible to copy by hand
    }
  };

  return (
    <div className="copy-field">
      <span className="field-label">{label}</span>
      <code>{value}</code>
      <button type="button" className="btn btn-ghost btn-sm" onClick={copy}>
        {copied ? "Copied" : "Copy"}
      </button>
    </div>
  );
}

function Onboarding({ onUseKey }: { onUseKey: (key: string) => void }) {
  const [keyInput, setKeyInput] = useState("");
  const [name, setName] = useState("");
  const [upiId, setUpiId] = useState("");
  const [webhookUrl, setWebhookUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<Credentials | null>(null);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const result = await createMerchant({
        name: name.trim(),
        upi_id: upiId.trim(),
        webhook_url: webhookUrl.trim() || undefined,
      });
      setCreated(result.credentials);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (created) {
    return (
      <div className="card">
        <h2>Merchant created</h2>
        <p className="banner banner-note">Save these now. The secrets are shown only once.</p>
        <CopyField label="API key (server side)" value={created.api_key} />
        <CopyField label="Device key (Android SMS listener)" value={created.device_key} />
        <CopyField label="Webhook secret" value={created.webhook_secret} />
        <button type="button" className="btn btn-gold" onClick={() => onUseKey(created.api_key)}>
          Open dashboard
        </button>
      </div>
    );
  }

  return (
    <div className="grid-3">
      <form
        className="card"
        onSubmit={(event) => {
          event.preventDefault();
          if (keyInput.trim()) {
            onUseKey(keyInput.trim());
          }
        }}
      >
        <h2>I have an API key</h2>
        <div className="field">
          <label htmlFor="api-key">API key</label>
          <input
            id="api-key"
            type="password"
            value={keyInput}
            onChange={(event) => setKeyInput(event.target.value)}
            placeholder="epk_..."
            autoComplete="off"
          />
        </div>
        <button type="submit" className="btn" disabled={!keyInput.trim()}>
          Open dashboard
        </button>
      </form>

      <form className="card" onSubmit={submit} style={{ gridColumn: "span 2" }}>
        <h2>Create a merchant</h2>
        <div className="field">
          <label htmlFor="name">Business name</label>
          <input id="name" value={name} onChange={(event) => setName(event.target.value)} required minLength={2} />
        </div>
        <div className="field">
          <label htmlFor="upi">UPI ID that receives payments</label>
          <input
            id="upi"
            value={upiId}
            onChange={(event) => setUpiId(event.target.value)}
            placeholder="name@bank"
            required
          />
        </div>
        <div className="field">
          <label htmlFor="hook">Webhook URL (optional)</label>
          <input
            id="hook"
            value={webhookUrl}
            onChange={(event) => setWebhookUrl(event.target.value)}
            placeholder="https://yourapp.com/easypay/webhook"
          />
        </div>
        {error ? <p className="banner banner-error">{error}</p> : null}
        <button type="submit" className="btn btn-gold" disabled={busy}>
          {busy ? "Creating..." : "Create merchant"}
        </button>
      </form>
    </div>
  );
}

function OrdersPanel({ apiKey, onSignOut }: { apiKey: string; onSignOut: () => void }) {
  const [filter, setFilter] = useState<Filter>("pending");
  const [orders, setOrders] = useState<OrderSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [loaded, setLoaded] = useState(false);

  const load = useCallback(async () => {
    try {
      const result = await listOrders(apiKey, filter === "all" ? undefined : filter);
      setOrders(result);
      setError(null);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        onSignOut();
        return;
      }
      setError(errorMessage(err));
    } finally {
      setLoaded(true);
    }
  }, [apiKey, filter, onSignOut]);

  useEffect(() => {
    void load();
    const id = setInterval(() => void load(), 5000);
    return () => clearInterval(id);
  }, [load]);

  const approve = async (orderId: string) => {
    setBusyId(orderId);
    try {
      await approveOrder(apiKey, orderId);
      await load();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="card">
      <div className="row-title">
        <h2 style={{ margin: 0 }}>Payments</h2>
        <button type="button" className="btn btn-ghost btn-sm" onClick={onSignOut}>
          Sign out
        </button>
      </div>

      <div className="tabs" role="group" aria-label="Filter payments">
        {FILTERS.map((item) => (
          <button
            key={item.value}
            type="button"
            className="tab"
            aria-pressed={filter === item.value}
            onClick={() => setFilter(item.value)}
          >
            {item.label}
          </button>
        ))}
      </div>

      {error ? <p className="banner banner-error">{error}</p> : null}
      {!loaded ? <div className="skeleton" style={{ height: 120 }} /> : null}
      {loaded && orders.length === 0 ? (
        <p className="muted">No payments here yet. New orders appear automatically.</p>
      ) : null}

      {orders.map((order) => (
        <div className="order-row" key={order.id}>
          <div>
            <strong>{order.reference}</strong>
            <div className="muted" style={{ fontSize: "0.82rem" }}>
              {formatDateTime(order.created_at)}
            </div>
          </div>
          <div>
            <div className="order-amount">{formatRupees(order.pay_amount)}</div>
            <div className="muted" style={{ fontSize: "0.8rem" }}>
              Match this exact amount
            </div>
          </div>
          <div>
            <StatusBadge status={order.status} />
            <div className="muted" style={{ fontSize: "0.82rem" }}>
              {order.status === "pending" ? (
                <>
                  Expires in <Countdown expiresAt={order.expires_at} />
                </>
              ) : order.status === "paid_late" ? (
                "Arrived after expiry. Resolve manually."
              ) : order.confirmed_by ? (
                `Confirmed by ${order.confirmed_by}`
              ) : null}
            </div>
          </div>
          <div>
            {order.status === "pending" ? (
              <button
                type="button"
                className="btn btn-gold btn-sm"
                disabled={busyId === order.id}
                onClick={() => void approve(order.id)}
              >
                {busyId === order.id ? "Approving..." : "I received it"}
              </button>
            ) : null}
          </div>
        </div>
      ))}
    </div>
  );
}

export default function DashboardPage() {
  const [apiKey, setApiKey] = useState<string | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    setApiKey(readStore(API_KEY_SLOT));
    setReady(true);
  }, []);

  const acceptKey = useCallback((key: string) => {
    writeStore(API_KEY_SLOT, key);
    setApiKey(key);
  }, []);

  const signOut = useCallback(() => {
    removeStore(API_KEY_SLOT);
    setApiKey(null);
  }, []);

  return (
    <div className="container stack">
      <div>
        <h1 style={{ fontSize: "2rem" }}>Merchant dashboard</h1>
        <p className="muted">
          Confirm payments by checking your bank or UPI app for the exact amount, then press &ldquo;I received
          it&rdquo;. Payments confirmed by the SMS listener show up automatically.
        </p>
      </div>
      {!ready ? <div className="skeleton" /> : apiKey ? <OrdersPanel apiKey={apiKey} onSignOut={signOut} /> : <Onboarding onUseKey={acceptKey} />}
    </div>
  );
}
