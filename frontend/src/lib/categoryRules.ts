import type { BillRecord } from "@/types/bill";

export interface CategoryRule {
  id: string;
  keyword: string;
  category: string;
}

const STORAGE_KEY = "finance_category_rules";

export function loadRules(): CategoryRule[] {
  if (typeof window === "undefined") return [];
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
  } catch {
    return [];
  }
}

export function saveRules(rules: CategoryRule[]): void {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(rules));
}

export function applyRules(records: BillRecord[], rules: CategoryRule[]): BillRecord[] {
  if (rules.length === 0) return records;
  return records.map((r) => {
    const text = `${r.counterparty ?? ""} ${r.product ?? ""}`.toLowerCase();
    const match = rules.find((rule) => text.includes(rule.keyword.toLowerCase()));
    return match ? { ...r, ai_category: match.category } : r;
  });
}
