"use client";

import { useMemo } from "react";
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip, Legend } from "recharts";

interface Props {
  data: Record<string, number>;
}

const COLORS = [
  "#6366f1", "#22d3ee", "#f59e0b", "#ec4899", "#10b981",
  "#a855f7", "#ef4444", "#84cc16", "#0ea5e9", "#f97316",
];
const MAX_SLICES = 10; // 超出时尾部合并为"其他"，避免颜色循环造成视觉混淆

export default function CategoryPieChart({ data }: Props) {
  const { chartData, total } = useMemo(() => {
    const arr = Object.entries(data)
      .map(([name, value]) => ({ name, value }))
      .sort((a, b) => b.value - a.value);
    const sum = arr.reduce((s, d) => s + d.value, 0) || 1;

    if (arr.length <= MAX_SLICES) return { chartData: arr, total: sum };

    const top = arr.slice(0, MAX_SLICES - 1);
    const otherValue = arr.slice(MAX_SLICES - 1).reduce((s, d) => s + d.value, 0);
    return {
      chartData: [...top, { name: "其他", value: Math.round(otherValue * 100) / 100 }],
      total: sum,
    };
  }, [data]);

  if (chartData.length === 0) {
    return (
      <div className="rounded-xl bg-card border border-border p-5 h-80 flex items-center justify-center text-gray-500">
        暂无支出数据
      </div>
    );
  }

  return (
    <div className="rounded-xl bg-card border border-border p-5">
      <h3 className="text-base font-medium mb-4">分类占比</h3>
      <div className="h-72">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={chartData}
              dataKey="value"
              nameKey="name"
              cx="50%"
              cy="50%"
              outerRadius={90}
              innerRadius={50}
              paddingAngle={2}
            >
              {chartData.map((_, i) => (
                <Cell key={i} fill={COLORS[i % COLORS.length]} />
              ))}
            </Pie>
            <Tooltip
              contentStyle={{
                backgroundColor: "#13161d",
                border: "1px solid #1f2330",
                borderRadius: "8px",
              }}
              formatter={(v: number) => `¥${v.toFixed(2)} (${((v / total) * 100).toFixed(1)}%)`}
            />
            <Legend wrapperStyle={{ fontSize: "12px" }} />
          </PieChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
