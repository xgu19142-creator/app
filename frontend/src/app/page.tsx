"use client";

import { useEffect, useState } from "react";
import UploadCard from "@/components/UploadCard";
import SummaryCards from "@/components/SummaryCards";
import CategoryPieChart from "@/components/CategoryPieChart";
import MonthlyTrendChart from "@/components/MonthlyTrendChart";
import AiInsightPanel from "@/components/AiInsightPanel";
import { getSummary, checkHealth } from "@/lib/api";
import type { BillRecord, BillSummary } from "@/types/bill";

export default function Home() {
  const [records, setRecords] = useState<BillRecord[]>([]);
  const [summary, setSummary] = useState<BillSummary | null>(null);
  const [summaryLoading, setSummaryLoading] = useState(false);
  const [summaryError, setSummaryError] = useState<string | null>(null);
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);

  useEffect(() => {
    checkHealth()
      .then(() => setApiOnline(true))
      .catch(() => setApiOnline(false));
  }, []);

  useEffect(() => {
    if (records.length === 0) {
      setSummary(null);
      setSummaryError(null);
      return;
    }
    setSummaryLoading(true);
    setSummaryError(null);
    getSummary(records)
      .then((res) => setSummary(res.summary))
      .catch((e: unknown) => {
        setSummary(null);
        setSummaryError(e instanceof Error ? e.message : "汇总计算失败");
      })
      .finally(() => setSummaryLoading(false));
  }, [records]);

  return (
    <main className="max-w-6xl mx-auto px-4 py-8 lg:py-12">
      {/* Header */}
      <header className="flex items-center justify-between mb-8 flex-wrap gap-2">
        <div>
          <h1 className="text-2xl lg:text-3xl font-bold tracking-tight">
            财务分析 <span className="text-primary">·</span> Finance Analyzer
          </h1>
          <p className="text-sm text-gray-400 mt-1">
            支付宝账单 → 自动清洗 → AI 洞察
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <span
            className={`w-2 h-2 rounded-full ${
              apiOnline === null ? "bg-gray-500" : apiOnline ? "bg-emerald-400" : "bg-red-400"
            }`}
          />
          <span className="text-gray-400">
            后端{apiOnline === null ? "检测中" : apiOnline ? "在线" : "离线"}
          </span>
        </div>
      </header>

      {/* Upload */}
      <section className="mb-8">
        <UploadCard onParsed={setRecords} />
      </section>

      {/* Dashboard */}
      {summaryLoading && (
        <p className="text-sm text-gray-400 text-center py-4">计算汇总中...</p>
      )}
      {summaryError && (
        <p className="text-sm text-red-400 text-center py-4">{summaryError}</p>
      )}
      {summary && !summaryLoading && (
        <>
          <section className="mb-6">
            <SummaryCards summary={summary} />
          </section>

          <section className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-6">
            <CategoryPieChart data={summary.by_category} />
            <MonthlyTrendChart records={records} />
          </section>

          <section className="mb-6">
            <AiInsightPanel records={records} />
          </section>
        </>
      )}

      <footer className="mt-16 text-center text-xs text-gray-500">
        v0.1.0 · 长期个人项目
      </footer>
    </main>
  );
}
