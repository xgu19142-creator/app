"use client";

import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend, CartesianGrid } from "recharts";
import type { BillRecord } from "@/types/bill";
import { useMemo } from "react";
import { useTheme } from "./ThemeProvider";

interface Props {
  records: BillRecord[];
  loading?: boolean;
}

interface DayPoint {
  date: string;
  income: number;
  expense: number;
}

export default function MonthlyTrendChart({ records, loading }: Props) {
  const { isDark } = useTheme();

  const gridStroke    = isDark ? "#1f2330" : "#e2e8f0";
  const axisStroke    = isDark ? "#6b7280" : "#94a3b8";
  const tooltipBg     = isDark ? "#13161d" : "#ffffff";
  const tooltipBorder = isDark ? "#1f2330" : "#e2e8f0";
  const tooltipColor  = isDark ? "#e5e7eb" : "#111827";

  // records 已是单月数据，直接按"日"聚合即可
  const data = useMemo<DayPoint[]>(() => {
    const map = new Map<string, DayPoint>();
    for (const r of records) {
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
  }, [records]);

  if (loading) {
    return (
      <div className="rounded-xl bg-card border border-border p-5 h-80 flex items-center justify-center text-gray-600 dark:text-gray-500">
        <span className="animate-pulse">加载中…</span>
      </div>
    );
  }

  if (data.length === 0) {
    return (
      <div className="rounded-xl bg-card border border-border p-5 h-80 flex items-center justify-center text-gray-600 dark:text-gray-500">
        暂无趋势数据
      </div>
    );
  }

  return (
    <div className="rounded-xl bg-card border border-border p-5">
      <h3 className="text-base font-medium mb-4">每日收支趋势</h3>
      <div className="h-72">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data}>
            <CartesianGrid strokeDasharray="3 3" stroke={gridStroke} />
            <XAxis dataKey="date" stroke={axisStroke} fontSize={11} />
            <YAxis stroke={axisStroke} fontSize={11} />
            <Tooltip
              contentStyle={{
                backgroundColor: tooltipBg,
                border: `1px solid ${tooltipBorder}`,
                borderRadius: "8px",
                color: tooltipColor,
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
