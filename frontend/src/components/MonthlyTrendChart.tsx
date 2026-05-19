"use client";

import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend, CartesianGrid } from "recharts";
import type { BillRecord } from "@/types/bill";
import { useMemo, useState } from "react";

interface Props {
  records: BillRecord[];
}

interface DayPoint {
  date: string;
  income: number;
  expense: number;
}

export default function MonthlyTrendChart({ records }: Props) {
  const months = useMemo(() => {
    const set = new Set<string>();
    for (const r of records) {
      if (r.transaction_time) set.add(r.transaction_time.slice(0, 7));
    }
    return Array.from(set).sort();
  }, [records]);

  const [selectedMonth, setSelectedMonth] = useState<string>("all");

  const data = useMemo<DayPoint[]>(() => {
    const filtered =
      selectedMonth === "all"
        ? records
        : records.filter((r) => r.transaction_time?.startsWith(selectedMonth));

    const map = new Map<string, DayPoint>();
    for (const r of filtered) {
      if (!r.transaction_time) continue;
      const day = r.transaction_time.slice(0, 10);
      const point = map.get(day) ?? { date: day, income: 0, expense: 0 };
      const amt = Number(r.amount) || 0;
      if (r.income_or_expense === "支出") point.expense += amt;
      else if (r.income_or_expense === "收入") point.income += amt;
      map.set(day, point);
    }
    return Array.from(map.values())
      .sort((a, b) => a.date.localeCompare(b.date))
      .map((p) => ({ ...p, income: +p.income.toFixed(2), expense: +p.expense.toFixed(2) }));
  }, [records, selectedMonth]);

  if (data.length === 0) {
    return (
      <div className="rounded-xl bg-card border border-border p-5 h-80 flex items-center justify-center text-gray-500">
        暂无趋势数据
      </div>
    );
  }

  return (
    <div className="rounded-xl bg-card border border-border p-5">
      <div className="flex items-center justify-between mb-4 gap-2 flex-wrap">
        <h3 className="text-base font-medium">每日收支趋势</h3>
        {months.length > 1 && (
          <select
            value={selectedMonth}
            onChange={(e) => setSelectedMonth(e.target.value)}
            className="text-xs px-2 py-1 rounded-lg bg-ink border border-border text-gray-300 focus:border-primary focus:outline-none"
          >
            <option value="all">全部月份</option>
            {months.map((m) => (
              <option key={m} value={m}>{m}</option>
            ))}
          </select>
        )}
      </div>
      <div className="h-72">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1f2330" />
            <XAxis dataKey="date" stroke="#6b7280" fontSize={11} />
            <YAxis stroke="#6b7280" fontSize={11} />
            <Tooltip
              contentStyle={{
                backgroundColor: "#13161d",
                border: "1px solid #1f2330",
                borderRadius: "8px",
              }}
              formatter={(v: number) => `¥${v.toFixed(2)}`}
            />
            <Legend wrapperStyle={{ fontSize: "12px" }} />
            <Bar dataKey="income" name="收入" fill="#10b981" radius={[4, 4, 0, 0]} />
            <Bar dataKey="expense" name="支出" fill="#ef4444" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
