import { BillRecord, BillSummary } from "@/types/bill";

const BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "";

// 普通请求 15s 超时兜底；调用方同时传 AbortSignal 时两者并联（先触发者生效）
const FETCH_TIMEOUT_MS = 15_000;

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), FETCH_TIMEOUT_MS);
  // 若调用方也有 signal，监听其 abort 事件并转发给 ctrl
  init?.signal?.addEventListener("abort", () => ctrl.abort(init.signal?.reason), { once: true });

  try {
    const res = await fetch(`${BASE_URL}${path}`, { ...init, signal: ctrl.signal });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(err.detail ?? "请求失败");
    }
    return res.json() as Promise<T>;
  } finally {
    clearTimeout(timer);
  }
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
  records: BillRecord[];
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
  records: BillRecord[],
  handlers: AiStreamHandlers,
  budget?: number,
  previousMonthRecords?: BillRecord[]
): Promise<void> {
  const res = await fetch(`${BASE_URL}/api/analysis/ai-insights`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      records,
      budget,
      previous_month_records: previousMonthRecords,
    }),
    signal: handlers.signal,
  });

  if (!res.ok || !res.body) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail ?? "AI 请求失败");
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  // SSE 解析:逐行读,空行分隔事件,只关心 data: 行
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
        // 单个事件 JSON 解析失败就跳过,不打断整个流
      }
    }
  }
}
