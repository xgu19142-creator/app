import type { BillSummary } from "@/types/bill";

interface Props {
  summary: BillSummary;
}

export default function SummaryCards({ summary }: Props) {
  const cards = [
    { label: "总收入", value: summary.total_income, color: "text-emerald-400" },
    { label: "总支出", value: summary.total_expense, color: "text-rose-400" },
    {
      label: "净额",
      value: summary.net,
      color: summary.net >= 0 ? "text-emerald-400" : "text-rose-400",
    },
    { label: "笔数", value: summary.record_count, color: "text-cyan-400", isCount: true },
  ];

  const dateRange =
    summary.date_range_start && summary.date_range_end
      ? summary.date_range_start === summary.date_range_end
        ? summary.date_range_start
        : `${summary.date_range_start} ~ ${summary.date_range_end}`
      : null;

  return (
    <div className="space-y-3">
      {dateRange && (
        <p className="text-xs text-gray-600 dark:text-gray-500">数据周期：{dateRange}</p>
      )}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {cards.map((c) => (
          <div key={c.label} className="rounded-xl bg-card border border-border p-5">
            <div className="text-sm text-gray-600 dark:text-gray-400">{c.label}</div>
            <div className={`mt-2 text-2xl font-semibold ${c.color}`}>
              {c.isCount ? c.value : `¥${c.value.toFixed(2)}`}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
