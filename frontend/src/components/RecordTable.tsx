"use client";

import { useState } from "react";
import type { BillRecord } from "@/types/bill";

interface Props {
  records: BillRecord[];
  loading?: boolean;
}

const PAGE_SIZE = 50;

export default function RecordTable({ records, loading }: Props) {
  const [page, setPage] = useState(0);

  const totalPages = Math.ceil(records.length / PAGE_SIZE);
  const start = page * PAGE_SIZE;
  const pageRows = records.slice(start, start + PAGE_SIZE);

  if (loading) {
    return (
      <div className="rounded-xl bg-card border border-border p-5 text-center text-sm text-gray-500 dark:text-gray-400">
        加载中…
      </div>
    );
  }

  if (records.length === 0) {
    return (
      <div className="rounded-xl bg-card border border-border p-5 text-center text-sm text-gray-500 dark:text-gray-400">
        无匹配记录
      </div>
    );
  }

  return (
    <div className="rounded-xl bg-card border border-border overflow-hidden">
      <div className="px-4 py-3 border-b border-border flex items-center justify-between">
        <span className="text-sm font-medium">明细记录</span>
        <span className="text-xs text-gray-500 dark:text-gray-400">{records.length} 条</span>
      </div>

      <div className="overflow-x-auto overscroll-x-contain">
        <p className="sm:hidden px-3 pt-2 pb-0 text-[10px] text-gray-400 dark:text-gray-500">
          ← 左右滑动查看更多 →
        </p>
        <table className="w-full text-xs min-w-[560px]">
          <thead className="sticky top-0 z-10">
            <tr className="border-b border-border bg-card">
              <th className="px-3 py-2 text-left text-gray-500 dark:text-gray-400 font-medium whitespace-nowrap">时间</th>
              <th className="px-3 py-2 text-left text-gray-500 dark:text-gray-400 font-medium whitespace-nowrap">收/支</th>
              <th className="px-3 py-2 text-right text-gray-500 dark:text-gray-400 font-medium whitespace-nowrap">金额</th>
              <th className="px-3 py-2 text-left text-gray-500 dark:text-gray-400 font-medium whitespace-nowrap">分类</th>
              <th className="px-3 py-2 text-left text-gray-500 dark:text-gray-400 font-medium whitespace-nowrap">交易对方</th>
              <th className="px-3 py-2 text-left text-gray-500 dark:text-gray-400 font-medium whitespace-nowrap">商品说明</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border/50">
            {pageRows.map((r, i) => {
              const isExpense = r.income_or_expense === "支出";
              const cat = r.ai_category || r.category || "—";
              const time = r.transaction_time ? String(r.transaction_time).slice(0, 16).replace("T", " ") : "—";
              return (
                <tr key={r.order_id ?? `${start + i}`} className="hover:bg-ink/40 transition-colors">
                  <td className="px-3 py-1.5 text-gray-500 dark:text-gray-400 whitespace-nowrap">{time}</td>
                  <td className="px-3 py-1.5 whitespace-nowrap">
                    <span className={isExpense ? "text-red-500" : "text-emerald-500"}>
                      {r.income_or_expense ?? "—"}
                    </span>
                  </td>
                  <td className={`px-3 py-1.5 text-right font-mono whitespace-nowrap ${isExpense ? "text-red-500" : "text-emerald-500"}`}>
                    {isExpense ? "-" : "+"}{r.amount?.toFixed(2) ?? "—"}
                  </td>
                  <td className="px-3 py-1.5 whitespace-nowrap">
                    <span className="px-1.5 py-0.5 rounded bg-primary/10 text-primary text-[11px]">
                      {cat}
                    </span>
                  </td>
                  <td className="px-3 py-1.5 max-w-[120px] truncate" title={r.counterparty ?? undefined}>{r.counterparty || "—"}</td>
                  <td className="px-3 py-1.5 max-w-[200px] truncate text-gray-500 dark:text-gray-400" title={r.product ?? undefined}>{r.product || "—"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {totalPages > 1 && (
        <div className="px-4 py-2.5 border-t border-border flex items-center justify-between text-xs text-gray-500 dark:text-gray-400">
          <span>第 {page + 1} / {totalPages} 页</span>
          <div className="flex gap-1.5">
            <button
              type="button"
              disabled={page === 0}
              onClick={() => setPage((p) => p - 1)}
              className="px-2 py-1 rounded border border-border hover:border-primary/60 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            >
              上一页
            </button>
            <button
              type="button"
              disabled={page >= totalPages - 1}
              onClick={() => setPage((p) => p + 1)}
              className="px-2 py-1 rounded border border-border hover:border-primary/60 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            >
              下一页
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
