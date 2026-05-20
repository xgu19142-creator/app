"use client";

import { useMemo } from "react";
import type { BillRecord } from "@/types/bill";

export interface FilterState {
  search: string;
  direction: "all" | "收入" | "支出";
  category: string;
}

export const DEFAULT_FILTER: FilterState = { search: "", direction: "all", category: "" };

interface Props {
  records: BillRecord[];
  filter: FilterState;
  onFilterChange: (f: FilterState) => void;
}

export default function RecordFilter({ records, filter, onFilterChange }: Props) {
  const categories = useMemo(() => {
    const cats = new Set<string>();
    for (const r of records) {
      const cat = r.ai_category || r.category;
      if (cat) cats.add(cat);
    }
    return Array.from(cats).sort();
  }, [records]);

  const isActive = filter.search.trim() || filter.direction !== "all" || filter.category;

  return (
    <div className="flex flex-wrap gap-2 items-center">
      <input
        type="text"
        placeholder="搜索交易方/商品…"
        value={filter.search}
        onChange={(e) => onFilterChange({ ...filter, search: e.target.value })}
        className="px-3 py-1.5 rounded-lg bg-ink border border-border text-sm focus:border-primary focus:outline-none w-44"
      />
      <select
        value={filter.direction}
        onChange={(e) => onFilterChange({ ...filter, direction: e.target.value as FilterState["direction"] })}
        className="px-3 py-1.5 rounded-lg bg-ink border border-border text-sm focus:border-primary focus:outline-none"
      >
        <option value="all">全部收支</option>
        <option value="支出">仅支出</option>
        <option value="收入">仅收入</option>
      </select>
      {categories.length > 0 && (
        <select
          value={filter.category}
          onChange={(e) => onFilterChange({ ...filter, category: e.target.value })}
          className="px-3 py-1.5 rounded-lg bg-ink border border-border text-sm focus:border-primary focus:outline-none"
        >
          <option value="">全部分类</option>
          {categories.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
      )}
      {isActive && (
        <button
          type="button"
          onClick={() => onFilterChange(DEFAULT_FILTER)}
          className="text-xs text-gray-600 dark:text-gray-400 hover:text-primary transition-colors"
        >
          清除筛选
        </button>
      )}
    </div>
  );
}
