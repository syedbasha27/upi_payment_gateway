"use client";

import { useCallback, useEffect, useState } from "react";

import SuccessMark from "@/components/SuccessMark";
import { createOrder, errorMessage, getOrder, sandboxPay } from "@/lib/api";
import type { CreatedOrder } from "@/lib/api";
import { formatRupees } from "@/lib/format";
import { API_KEY_SLOT, readStore, removeStore, writeStore } from "@/lib/store";

const PENDING_SLOT = "easypay_demo_pending";
const UNLOCKED_SLOT = "easypay_demo_unlocked";

interface Pdf {
  id: string;
  title: string;
  blurb: string;
  price: number;
  file: string;
}

const CATALOG: Pdf[] = [
  { id: "os", title: "Operating Systems Quick Notes", blurb: "Processes, scheduling, memory and deadlocks.", price: 19, file: "/samples/os-notes.pdf" },
  { id: "dbms", title: "DBMS Interview Handbook", blurb: "Normalisation, transactions and indexing.", price: 29, file: "/samples/dbms-handbook.pdf" },
  { id: "cn", title: "Computer Networks Cheat Sheet", blurb: "TCP/IP, routing and application protocols.", price: 39, file: "/samples/cn-cheatsheet.pdf" },
];

interface PendingPayment {
  orderId: string;
  pdfId: string;
}

function parseList(raw: string | null): string[] {
  if (!raw) {
    return [];
  }
  try {
    const value: unknown = JSON.parse(raw);
    return Array.isArray(value) ? value.filter((item): item is string => typeof item === "string") : [];
  } catch {
    return [];
  }
}

function parsePending(raw: string | null): PendingPayment | null {
  if (!raw) {
    return null;
  }
  try {
    const value = JSON.parse(raw) as Partial<PendingPayment>;
    if (typeof value.orderId === "string" && typeof value.pdfId === "string") {
      return { orderId: value.orderId, pdfId: value.pdfId };
    }
    return null;
  } catch {
    return null;
  }
}

export default function DemoPage() {
  const [ready, setReady] = useState(false);
  const [apiKey, setApiKey] = useState("");
  const [keyInput, setKeyInput] = useState("");
  const [unlocked, setUnlocked] = useState<string[]>([]);
  const [pending, setPending] = useState<PendingPayment | null>(null);
  const [pendingOrder, setPendingOrder] = useState<CreatedOrder | null>(null);
  const [banner, setBanner] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  useEffect(() => {
    setApiKey(readStore(API_KEY_SLOT) ?? "");
    setUnlocked(parseList(readStore(UNLOCKED_SLOT)));
    setPending(parsePending(readStore(PENDING_SLOT)));
    setReady(true);
  }, []);

  const verify = useCallback(async () => {
    if (!pending || !apiKey) {
      return;
    }
    try {
      const order = await getOrder(apiKey, pending.orderId);
      setPendingOrder(order);
      if (order.status === "paid") {
        setUnlocked((current) => {
          const next = current.includes(pending.pdfId) ? current : [...current, pending.pdfId];
          writeStore(UNLOCKED_SLOT, JSON.stringify(next));
          return next;
        });
        removeStore(PENDING_SLOT);
        setPending(null);
        setPendingOrder(null);
        setBanner("Payment successful. Your PDF is unlocked.");
      } else if (order.status === "expired" || order.status === "paid_late") {
        removeStore(PENDING_SLOT);
        setPending(null);
        setPendingOrder(null);
        setError("That payment expired. Please try again.");
      }
    } catch (err) {
      setError(errorMessage(err));
    }
  }, [pending, apiKey]);

  useEffect(() => {
    if (!ready || !pending || !apiKey) {
      return;
    }
    void verify();
    const id = setInterval(() => void verify(), 3000);
    return () => clearInterval(id);
  }, [ready, pending, apiKey, verify]);

  const saveKey = () => {
    const trimmed = keyInput.trim();
    if (!trimmed) {
      return;
    }
    writeStore(API_KEY_SLOT, trimmed);
    setApiKey(trimmed);
    setKeyInput("");
    setError(null);
  };

  const unlock = async (pdf: Pdf) => {
    if (!apiKey) {
      setError("Add your merchant API key first (create one on the Dashboard page).");
      return;
    }
    setBusyId(pdf.id);
    setError(null);
    setBanner(null);
    try {
      const order = await createOrder(
        apiKey,
        { amount: pdf.price, reference: `pdf_${pdf.id}`, return_url: `${window.location.origin}/demo/` },
        `demo-${pdf.id}-${Date.now()}`,
      );
      writeStore(PENDING_SLOT, JSON.stringify({ orderId: order.id, pdfId: pdf.id }));
      window.location.href = order.checkout_url;
    } catch (err) {
      setError(errorMessage(err));
      setBusyId(null);
    }
  };

  const simulate = async () => {
    if (!pending || !apiKey) {
      return;
    }
    try {
      await sandboxPay(apiKey, pending.orderId);
      await verify();
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const reset = () => {
    removeStore(UNLOCKED_SLOT);
    removeStore(PENDING_SLOT);
    setUnlocked([]);
    setPending(null);
    setPendingOrder(null);
    setBanner(null);
  };

  return (
    <div className="container stack">
      <div>
        <span className="eyebrow">Demo merchant site</span>
        <h1 style={{ fontSize: "2.2rem" }}>The Reading Room</h1>
        <p className="muted">
          Pay a few rupees to unlock a PDF. This page plays the role of a merchant application using EasyPay.
        </p>
      </div>

      {!apiKey ? (
        <div className="card">
          <h3>Connect your merchant account</h3>
          <p className="banner banner-note">
            Demo only: a real application makes these API calls from its own server, so the API key never reaches
            the browser. Use a test merchant here.
          </p>
          <div className="field">
            <label htmlFor="demo-key">Merchant API key</label>
            <input
              id="demo-key"
              type="password"
              value={keyInput}
              onChange={(event) => setKeyInput(event.target.value)}
              placeholder="epk_..."
              autoComplete="off"
            />
          </div>
          <button type="button" className="btn" onClick={saveKey} disabled={!keyInput.trim()}>
            Save key
          </button>
        </div>
      ) : null}

      {banner ? (
        <div className="card result">
          <SuccessMark />
          <h3>{banner}</h3>
        </div>
      ) : null}
      {error ? <p className="banner banner-error">{error}</p> : null}

      {pending ? (
        <div className="card">
          <div className="status-line" role="status" style={{ marginTop: 0 }}>
            <span className="waiting">
              <span className="pulse-dot" aria-hidden="true" />
              Waiting for your payment to be confirmed
              <span className="dots" aria-hidden="true">
                <span />
                <span />
                <span />
              </span>
            </span>
          </div>
          <div className="hero-actions" style={{ marginTop: "1rem", justifyContent: "flex-start" }}>
            {pendingOrder ? (
              <a className="btn btn-ghost btn-sm" href={pendingOrder.checkout_url}>
                Open checkout again
              </a>
            ) : null}
            <button type="button" className="btn btn-gold btn-sm" onClick={() => void simulate()}>
              Simulate payment (sandbox)
            </button>
          </div>
        </div>
      ) : null}

      <div className="pdf-grid">
        {CATALOG.map((pdf) => {
          const isUnlocked = unlocked.includes(pdf.id);
          return (
            <article className={`card pdf-card${isUnlocked ? " unlocked" : ""}`} key={pdf.id}>
              <div className="pdf-cover" aria-hidden="true">
                {isUnlocked ? "Open" : "PDF"}
              </div>
              <h3 style={{ marginBottom: 0 }}>{pdf.title}</h3>
              <p className="muted" style={{ marginBottom: "0.4rem" }}>
                {pdf.blurb}
              </p>
              {isUnlocked ? (
                <a className="btn btn-gold" href={pdf.file} target="_blank" rel="noopener noreferrer">
                  Read PDF
                </a>
              ) : (
                <button
                  type="button"
                  className="btn"
                  disabled={busyId === pdf.id || Boolean(pending)}
                  onClick={() => void unlock(pdf)}
                >
                  {busyId === pdf.id ? "Opening checkout..." : `Unlock for ${formatRupees(String(pdf.price))}`}
                </button>
              )}
            </article>
          );
        })}
      </div>

      {unlocked.length > 0 ? (
        <div>
          <button type="button" className="btn btn-ghost btn-sm" onClick={reset}>
            Reset demo
          </button>
        </div>
      ) : null}
    </div>
  );
}
