import { BillRecord, BillSummary } from "@/types/bill";

const BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, init);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail ?? "请求失败");
  }
  return res.json() as Promise<T>;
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

// ── Analysis ─────────────────────────────────────────────────────────────────

export async function getSummary(
  records: BillRecord[],
  budget?: number,
  previousMonthRecords?: BillRecord[]
): Promise<{ summary: BillSummary }> {
  return request("/api/analysis/summary", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      records,
      budget,
      previous_month_records: previousMonthRecords,
    }),
  });
}

export async function getAiInsights(
  records: BillRecord[],
  budget?: number,
  previousMonthRecords?: BillRecord[]
): Promise<{ insights: string }> {
  return request("/api/analysis/ai-insights", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      records,
      budget,
      previous_month_records: previousMonthRecords,
    }),
  });
}
