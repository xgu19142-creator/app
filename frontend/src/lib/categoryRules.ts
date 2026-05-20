import type { BillRecord } from "@/types/bill";

export interface CategoryRule {
  id: string;
  keyword: string;
  category: string;
}

const STORAGE_KEY = "finance_category_rules";

function isValidRule(obj: unknown): obj is CategoryRule {
  if (typeof obj !== "object" || obj === null) return false;
  const r = obj as Record<string, unknown>;
  return typeof r.id === "string" && typeof r.keyword === "string" && typeof r.category === "string";
}

export function loadRules(): CategoryRule[] {
  if (typeof window === "undefined") return [];
  try {
    const raw: unknown = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
    if (!Array.isArray(raw)) return [];
    return raw.filter(isValidRule);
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
