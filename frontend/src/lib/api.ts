import { BillRecord, BillSummary } from "@/types/bill";

const BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "";
const FETCH_TIMEOUT_MS = 15_000;

// ── Auth token helpers ────────────────────────────────────────────────────────

const TOKEN_KEY = "auth_token";
const USERNAME_KEY = "auth_username";

export function getAuthToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function getAuthUsername(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(USERNAME_KEY);
}

export function setAuthToken(token: string, username: string): void {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USERNAME_KEY, username);
}

export function clearAuthToken(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USERNAME_KEY);
}

// ── Core request ──────────────────────────────────────────────────────────────

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), FETCH_TIMEOUT_MS);
  init?.signal?.addEventListener("abort", () => ctrl.abort(init.signal?.reason), { once: true });

  const token = getAuthToken();
  const headers: Record<string, string> = {
    ...(init?.headers as Record<string, string>),
  };
  if (token) headers["Authorization"] = `Bearer ${token}`;

  try {
    const res = await fetch(`${BASE_URL}${path}`, { ...init, headers, signal: ctrl.signal });
    if (res.status === 401) {
      clearAuthToken();
      throw new Error("UNAUTHORIZED");
    }
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(err.detail ?? "请求失败");
    }
    return res.json() as Promise<T>;
  } finally {
    clearTimeout(timer);
  }
}

// ── Auth ──────────────────────────────────────────────────────────────────────

interface AuthResponse {
  access_token: string;
  token_type: string;
  username: string;
}

export async function login(username: string, password: string): Promise<void> {
  const form = new URLSearchParams();
  form.set("username", username);
  form.set("password", password);
  const res = await fetch(`${BASE_URL}/api/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: form.toString(),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail ?? "登录失败");
  }
  const data: AuthResponse = await res.json();
  setAuthToken(data.access_token, data.username);
}

export async function register(username: string, password: string): Promise<void> {
  const res = await fetch(`${BASE_URL}/api/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail ?? "注册失败");
  }
  const data: AuthResponse = await res.json();
  setAuthToken(data.access_token, data.username);
}

export function logout(): void {
  clearAuthToken();
}

// ── Health ──────────────────────────────────────────────────────────────────

export async function checkHealth(): Promise<{ status: string; version: string }> {
  return request("/api/health");
}

// ── Bills ───────────────────────────────────────────────────────────────────

export async function parseBill(file: File): Promise<{ records: BillRecord[] }> {
  const form = new FormData();
  form.append("file", file);
  return request("/api/bills/parse", { method: "POST", body: form });
}

export interface ImportResult {
  inserted: number;
  skipped: number;
  months: string[];
}

export async function importBill(file: File): Promise<ImportResult> {
  const form = new FormData();
  form.append("file", file);
  return request("/api/bills/import", { method: "POST", body: form });
}

export interface MonthEntry {
  month: string;
  count: number;
}

export async function listMonths(): Promise<{ months: MonthEntry[] }> {
  return request("/api/bills/months");
}

export async function fetchRecordsByMonth(
  month: string,
  opts?: { limit?: number; offset?: number; signal?: AbortSignal }
): Promise<{ month: string; records: BillRecord[]; total?: number }> {
  const params = new URLSearchParams({ month });
  if (opts?.limit != null) params.set("limit", String(opts.limit));
  if (opts?.offset != null) params.set("offset", String(opts.offset));
  return request(`/api/bills/records?${params.toString()}`, { signal: opts?.signal });
}

export async function fetchSummaryByMonth(
  month: string,
  opts?: { signal?: AbortSignal }
): Promise<{ month: string; summary: BillSummary }> {
  return request(`/api/bills/summary?month=${encodeURIComponent(month)}`, {
    signal: opts?.signal,
  });
}

export async function deleteMonth(month: string): Promise<{ deleted: number }> {
  return request(`/api/bills/month/${encodeURIComponent(month)}`, {
    method: "DELETE",
  });
}

// ── Analysis ─────────────────────────────────────────────────────────────────

export interface AiStreamHandlers {
  onDelta: (text: string) => void;
  onDone?: () => void;
  onError?: (msg: string) => void;
  signal?: AbortSignal;
}

export async function streamAiInsights(
  month: string,
  handlers: AiStreamHandlers,
  budget?: number,
  previousMonth?: string,
): Promise<void> {
  const token = getAuthToken();
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (token) headers["Authorization"] = `Bearer ${token}`;

  const res = await fetch(`${BASE_URL}/api/analysis/ai-insights`, {
    method: "POST",
    headers,
    body: JSON.stringify({ month, budget, previous_month: previousMonth }),
    signal: handlers.signal,
  });

  if (res.status === 401) {
    clearAuthToken();
    throw new Error("UNAUTHORIZED");
  }
  if (!res.ok || !res.body) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail ?? "AI 请求失败");
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let sep: number;
    while ((sep = buffer.indexOf("\n\n")) !== -1) {
      const event = buffer.slice(0, sep);
      buffer = buffer.slice(sep + 2);
      const dataLine = event.split("\n").find((l) => l.startsWith("data:"));
      if (!dataLine) continue;
      const payload = dataLine.slice(5).trim();
      if (!payload) continue;
      try {
        const obj = JSON.parse(payload);
        if (obj.delta) handlers.onDelta(obj.delta);
        else if (obj.error) handlers.onError?.(obj.error);
        else if (obj.done) handlers.onDone?.();
      } catch {
        // 单个事件 JSON 解析失败就跳过
      }
    }
  }
}
