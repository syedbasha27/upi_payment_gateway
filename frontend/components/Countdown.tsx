"use client";

import { useEffect, useState } from "react";

import { formatClock, secondsUntil } from "@/lib/format";

export default function Countdown({ expiresAt, className }: { expiresAt: string; className?: string }) {
  const [seconds, setSeconds] = useState(() => secondsUntil(expiresAt));

  useEffect(() => {
    setSeconds(secondsUntil(expiresAt));
    const id = setInterval(() => setSeconds(secondsUntil(expiresAt)), 1000);
    return () => clearInterval(id);
  }, [expiresAt]);

  return <span className={className}>{seconds > 0 ? formatClock(seconds) : "Expired"}</span>;
}
