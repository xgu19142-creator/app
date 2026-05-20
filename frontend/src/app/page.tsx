"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import dynamic from "next/dynamic";
import UploadCard from "@/components/UploadCard";
import SummaryCards from "@/components/SummaryCards";
import AiInsightPanel from "@/components/AiInsightPanel";
import ThemeToggle from "@/components/ThemeToggle";
import RecordFilter, { DEFAULT_FILTER, type FilterState } from "@/components/RecordFilter";
import CategoryRulesModal from "@/components/CategoryRulesModal";

// Recharts is large + client-only — split into separate chunks
const ChartFallback = () => (
  <div className="rounded-xl bg-card border border-border p-5 h-80 flex items-center justify-center text-gray-600 dark:text-gray-500 text-sm">
    图表加载中...
  </div>
);
const CategoryPieChart = dynamic(() => import("@/components/CategoryPieChart"), {
  ssr: false,
  loading: ChartFallback,
});
const MonthlyTrendChart = dynamic(() => import("@/components/MonthlyTrendChart"), {
  ssr: false,
  loading: ChartFallback,
});

import {
  checkHealth,
  listMonths,
  fetchRecordsByMonth,
  fetchSummaryByMonth,
  type MonthEntry,
  type ImportResult,
} from "@/lib/api";
import { previousMonth } from "@/lib/month";
import { applyRules, loadRules } from "@/lib/categoryRules";
import { sendBudgetNotification } from "@/lib/notifications";
import type { BillRecord, BillSummary } from "@/types/bill";

export default function Home() {
  const [records, setRecords] = useState<BillRecord[]>([]);
  const [recordsLoading, setRecordsLoading] = useState(false);
  const [summary, setSummary] = useState<BillSummary | null>(null);
  const [months, setMonths] = useState<MonthEntry[]>([]);
  const [currentMonth, setCurrentMonth] = useState<string | null>(null);
  const [compareEnabled, setCompareEnabled] = useState(false);
  const [previousRecords, setPreviousRecords] = useState<BillRecord[]>([]);
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);
  const retryTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // P3-2: search/filter
  const [filter, setFilter] = useState<FilterState>(DEFAULT_FILTER);

  // P3-4: custom category rules (rule version triggers re-apply)
  const [rulesVersion, setRulesVersion] = useState(0);
  const [rulesOpen, setRulesOpen] = useState(false);

  // P3-5: budget — lifted from AiInsightPanel for notification access
  const [budget, setBudget] = useState<string>("");

  // 健康检查：指数退避 2/4/8s
  const pingHealth = useCallback((attempt = 0) => {
    if (retryTimerRef.current) {
      clearTimeout(retryTimerRef.current);
      retryTimerRef.current = null;
    }
    checkHealth()
      .then(() => setApiOnline(true))
      .catch(() => {
        setApiOnline(false);
        if (attempt < 3) {
          const delay = 2000 * 2 ** attempt;
          retryTimerRef.current = setTimeout(() => pingHealth(attempt + 1), delay);
        }
      });
  }, []);

  useEffect(() => {
    pingHealth();
    const onVisible = () => {
      if (document.visibilityState === "visible") pingHealth();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      if (retryTimerRef.current) clearTimeout(retryTimerRef.current);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [pingHealth]);

  const refreshMonths = useCallback(async (preferred?: string) => {
    try {
      const { months: list } = await listMonths();
      setMonths(list);
      if (list.length === 0) {
        setCurrentMonth(null);
        setRecords([]);
        return;
      }
      const next =
        preferred && list.some((m) => m.month === preferred) ? preferred : list[0].month;
      setCurrentMonth(next);
    } catch {
      // silent — health check surfaces the error
    }
  }, []);

  useEffect(() => {
    if (apiOnline) refreshMonths();
  }, [apiOnline, refreshMonths]);

  // 切月份 → summary 优先，records 惰性
  useEffect(() => {
    if (!currentMonth) {
      setRecords([]);
      setSummary(null);
      return;
    }
    const ctrl = new AbortController();

    fetchSummaryByMonth(currentMonth, { signal: ctrl.signal })
      .then((res) => { if (!ctrl.signal.aborted) setSummary(res.summary); })
      .catch(() => { if (!ctrl.signal.aborted) setSummary(null); });

    setRecordsLoading(true);
    fetchRecordsByMonth(currentMonth, { signal: ctrl.signal })
      .then(({ records: rows }) => { if (!ctrl.signal.aborted) setRecords(rows); })
      .catch(() => { if (!ctrl.signal.aborted) setRecords([]); })
      .finally(() => { if (!ctrl.signal.aborted) setRecordsLoading(false); });

    return () => { ctrl.abort(); setRecordsLoading(false); };
  }, [currentMonth]);

  // 上月对比
  useEffect(() => {
    if (!compareEnabled || !currentMonth) {
      setPreviousRecords([]);
      return;
    }
    const ctrl = new AbortController();
    const prev = previousMonth(currentMonth);
    fetchRecordsByMonth(prev, { signal: ctrl.signal })
      .then(({ records }) => { if (!ctrl.signal.aborted) setPreviousRecords(records); })
      .catch(() => { if (!ctrl.signal.aborted) setPreviousRecords([]); });
    return () => ctrl.abort();
  }, [compareEnabled, currentMonth]);

  // P3-5: budget overage notification
  useEffect(() => {
    if (!summary || !budget) return;
    const budgetNum = parseFloat(budget);
    if (!isFinite(budgetNum) || budgetNum <= 0) return;
    if (summary.total_expense > budgetNum) {
      const overage = (summary.total_expense - budgetNum).toFixed(0);
      sendBudgetNotification(
        "⚠️ 本月支出已超预算",
        `已支出 ¥${summary.total_expense.toFixed(0)}，超出预算 ¥${overage}`,
      );
    }
  }, [summary, budget]);

  // P3-4 + P3-2: apply category rules then filter
  const processedRecords = useMemo(() => {
    const rules = loadRules();
    return applyRules(records, rules);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [records, rulesVersion]);

  const filteredRecords = useMemo(() => {
    if (!filter.search && filter.direction === "all" && !filter.category) return processedRecords;
    return processedRecords.filter((r) => {
      if (filter.direction !== "all" && r.income_or_expense !== filter.direction) return false;
      const cat = r.ai_category || r.category || "";
      if (filter.category && cat !== filter.category) return false;
      if (filter.search) {
        const q = filter.search.toLowerCase();
        if (!(r.counterparty?.toLowerCase().includes(q) || r.product?.toLowerCase().includes(q)))
          return false;
      }
      return true;
    });
  }, [processedRecords, filter]);

  function manualRetry() {
    if (retryTimerRef.current) clearTimeout(retryTimerRef.current);
    setApiOnline(null);
    pingHealth();
  }

  function handleImported(result: ImportResult) {
    const latest =
      result.months.length > 0 ? result.months.sort().slice(-1)[0] : undefined;
    refreshMonths(latest);
  }

  // P3-3: print/PDF
  function handlePrint() {
    window.print();
  }

  const hasPrevMonthData = compareEnabled && previousRecords.length > 0;

  return (
    <main className="max-w-6xl mx-auto px-4 py-8 lg:py-12">
      {/* Header */}
      <header className="flex items-center justify-between mb-8 flex-wrap gap-2 no-print">
        <div>
          <h1 className="text-2xl lg:text-3xl font-bold tracking-tight">
            财务分析 <span className="text-primary">·</span> Finance Analyzer
          </h1>
          <p className="text-sm text-gray-600 dark:text-gray-400 mt-1">
            支付宝/微信账单 → 自动清洗 → 持久化 → AI 洞察
          </p>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          {/* P3-1: theme toggle */}
          <ThemeToggle />

          {/* P3-4: category rules */}
          <button
            type="button"
            onClick={() => setRulesOpen(true)}
            className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-border bg-card text-xs text-gray-600 dark:text-gray-400 hover:border-primary/60 transition-colors"
          >
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
              <path d="M4 6h16M4 12h10M4 18h7"/>
            </svg>
            分类规则
          </button>

          {/* P3-3: print/PDF */}
          <button
            type="button"
            onClick={handlePrint}
            className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-border bg-card text-xs text-gray-600 dark:text-gray-400 hover:border-primary/60 transition-colors"
          >
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
              <polyline points="6 9 6 2 18 2 18 9"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/>
              <rect x="6" y="14" width="12" height="8"/>
            </svg>
            打印/PDF
          </button>

          {/* Backend status */}
          <button
            type="button"
            onClick={manualRetry}
            disabled={apiOnline === null}
            title={apiOnline ? "后端在线" : apiOnline === false ? "点击重连" : "检测中"}
            className="flex items-center gap-2 text-xs hover:opacity-80 disabled:cursor-default"
          >
            <span
              className={`w-2 h-2 rounded-full ${
                apiOnline === null
                  ? "bg-gray-500 animate-pulse"
                  : apiOnline
                  ? "bg-emerald-400"
                  : "bg-red-400"
              }`}
            />
            <span className="text-gray-600 dark:text-gray-400">
              后端{apiOnline === null ? "检测中" : apiOnline ? "在线" : "离线 · 点此重连"}
            </span>
          </button>
        </div>
      </header>

      {/* Upload */}
      <section className="mb-6 no-print">
        <UploadCard onImported={handleImported} />
      </section>

      {/* 月份选择 + 对比开关 */}
      {months.length > 0 && (
        <section className="mb-6 flex items-center gap-3 flex-wrap rounded-xl bg-card border border-border px-4 py-3 no-print">
          <label className="text-sm text-gray-600 dark:text-gray-400">月份:</label>
          <select
            value={currentMonth ?? ""}
            onChange={(e) => setCurrentMonth(e.target.value)}
            className="px-3 py-1.5 rounded-lg bg-ink border border-border text-sm focus:border-primary focus:outline-none"
          >
            {months.map((m) => (
              <option key={m.month} value={m.month}>
                {m.month}（{m.count} 条）
              </option>
            ))}
          </select>
          <label className="flex items-center gap-2 text-sm text-gray-600 dark:text-gray-400 cursor-pointer ml-auto">
            <input
              type="checkbox"
              checked={compareEnabled}
              onChange={(e) => setCompareEnabled(e.target.checked)}
              className="accent-primary"
            />
            对比上月
            {compareEnabled && currentMonth && (
              <span className="text-xs text-gray-600 dark:text-gray-500">
                （{previousMonth(currentMonth)}
                {hasPrevMonthData ? `,${previousRecords.length} 条` : ",无数据"}）
              </span>
            )}
          </label>
        </section>
      )}

      {/* Dashboard */}
      {summary && (
        <>
          <section className="mb-6">
            <SummaryCards summary={summary} />
          </section>

          {/* P3-2: filter bar */}
          {records.length > 0 && (
            <section className="mb-4 no-print">
              <RecordFilter
                records={processedRecords}
                filter={filter}
                onFilterChange={setFilter}
              />
            </section>
          )}

          <section className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-6">
            <CategoryPieChart data={summary.by_category} />
            <MonthlyTrendChart records={filteredRecords} loading={recordsLoading} />
          </section>

          <section className="mb-6 no-print">
            <AiInsightPanel
              records={filteredRecords}
              previousMonthRecords={hasPrevMonthData ? previousRecords : undefined}
              budget={budget}
              onBudgetChange={setBudget}
            />
          </section>
        </>
      )}

      <footer className="mt-16 text-center text-xs text-gray-600 dark:text-gray-500 no-print">
        v0.3.0 · 长期个人项目
      </footer>

      {/* P3-4: category rules modal */}
      <CategoryRulesModal
        open={rulesOpen}
        onClose={() => setRulesOpen(false)}
        onRulesChange={() => setRulesVersion((v) => v + 1)}
      />
    </main>
  );
}
