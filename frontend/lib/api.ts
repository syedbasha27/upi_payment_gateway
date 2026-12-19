export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");

export type OrderStatus = "pending" | "paid" | "expired" | "paid_late";

export interface AppLinks {
  any: string;
  gpay: string;
  phonepe: string;
  paytm: string;
}

export interface Checkout {
  order_id: string;
  status: OrderStatus;
  merchant_name: string;
  amount: string;
  pay_amount: string;
  expires_at: string;
  return_url: string | null;
  upi_link: string;
  app_links: AppLinks;
}

export interface OrderSummary {
  id: string;
  reference: string;
  status: OrderStatus;
  amount: string;
  pay_amount: string;
  created_at: string;
  expires_at: string;
  paid_at: string | null;
  confirmed_by: string | null;
}

export interface CreatedOrder extends OrderSummary {
  checkout_url: string;
  upi_link: string;
  app_links: AppLinks;
}

export interface Credentials {
  api_key: string;
  device_key: string;
  webhook_secret: string;
}

export interface MerchantProfile {
  id: string;
  name: string;
  upi_id: string;
  webhook_url: string | null;
}

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong. Please try again.";
}

interface RequestOptions {
  method?: "GET" | "POST";
  body?: unknown;
  apiKey?: string;
  headers?: Record<string, string>;
}

function messageFrom(data: unknown, fallback: string): string {
  if (data && typeof data === "object") {
    const record = data as Record<string, unknown>;
    const error = record.error as { message?: unknown } | undefined;
    if (error && typeof error.message === "string") {
      return error.message;
    }
    if (Array.isArray(record.detail) && record.detail.length > 0) {
      const first = record.detail[0] as { msg?: unknown } | undefined;
      if (first && typeof first.msg === "string") {
        return first.msg;
      }
    }
  }
  return fallback;
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = { ...(options.headers ?? {}) };
  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (options.apiKey) {
    headers["Authorization"] = `Bearer ${options.apiKey}`;
  }

  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      method: options.method ?? "GET",
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      cache: "no-store",
    });
  } catch {
    throw new ApiError("Cannot reach the EasyPay server. Please try again.", 0);
  }

  const data: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(messageFrom(data, `Request failed (${response.status})`), response.status);
  }
  return data as T;
}

export const getCheckout = (orderId: string) =>
  request<Checkout>(`/v1/checkout/${encodeURIComponent(orderId)}`);

export const createMerchant = (input: { name: string; upi_id: string; webhook_url?: string }) =>
  request<{ merchant: MerchantProfile; credentials: Credentials }>("/v1/merchants", {
    method: "POST",
    body: input,
  });

export const createOrder = (
  apiKey: string,
  input: { amount: number; reference: string; return_url?: string },
  idempotencyKey?: string,
) =>
  request<CreatedOrder>("/v1/orders", {
    method: "POST",
    apiKey,
    body: input,
    headers: idempotencyKey ? { "Idempotency-Key": idempotencyKey } : undefined,
  });

export const getOrder = (apiKey: string, orderId: string) =>
  request<CreatedOrder>(`/v1/orders/${encodeURIComponent(orderId)}`, { apiKey });

export async function listOrders(apiKey: string, status?: OrderStatus): Promise<OrderSummary[]> {
  const query = status ? `?status=${status}` : "";
  const result = await request<{ orders: OrderSummary[] }>(`/v1/merchant/orders${query}`, { apiKey });
  return result.orders;
}

export const approveOrder = (apiKey: string, orderId: string) =>
  request<OrderSummary>(`/v1/orders/${encodeURIComponent(orderId)}/approve`, { method: "POST", apiKey });

export const sandboxPay = (apiKey: string, orderId: string) =>
  request<OrderSummary>(`/v1/sandbox/orders/${encodeURIComponent(orderId)}/pay`, {
    method: "POST",
    apiKey,
  });
