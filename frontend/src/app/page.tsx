"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import dynamic from "next/dynamic";
import UploadCard from "@/components/UploadCard";
import SummaryCards from "@/components/SummaryCards";
import AiInsightPanel, { aiInsightCacheKey } from "@/components/AiInsightPanel";
import ThemeToggle from "@/components/ThemeToggle";
import RecordFilter, { DEFAULT_FILTER, type FilterState } from "@/components/RecordFilter";
import CategoryRulesModal from "@/components/CategoryRulesModal";
import RecordTable from "@/components/RecordTable";
import AuthModal from "@/components/AuthModal";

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
  deleteMonth,
  getAuthToken,
  getAuthUsername,
  logout,
  type MonthEntry,
  type ImportResult,
} from "@/lib/api";
import { previousMonth } from "@/lib/month";
import { applyRules, loadRules } from "@/lib/categoryRules";
import { sendBudgetNotification } from "@/lib/notifications";
import type { BillRecord, BillSummary } from "@/types/bill";

export default function Home() {
  const [authenticated, setAuthenticated] = useState<boolean>(() => !!getAuthToken());
  const [authUsername, setAuthUsername] = useState<string>(() => getAuthUsername() ?? "");

  const [records, setRecords] = useState<BillRecord[]>([]);
  const [recordsLoading, setRecordsLoading] = useState(false);
  const [summary, setSummary] = useState<BillSummary | null>(null);
  const [months, setMonths] = useState<MonthEntry[]>([]);
  const [currentMonth, setCurrentMonth] = useState<string | null>(null);
  const [compareEnabled, setCompareEnabled] = useState(false);
  const [previousRecords, setPreviousRecords] = useState<BillRecord[]>([]);
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);
  const retryTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const lastNotifyKeyRef = useRef<string>("");

  // 统一处理 401 — 清空状态，弹登录框
  const handleUnauthorized = useCallback(() => {
    logout();
    setAuthenticated(false);
    setAuthUsername("");
    setMonths([]);
    setCurrentMonth(null);
    setRecords([]);
    setSummary(null);
  }, []);

  function handleAuthSuccess(username: string) {
    setAuthenticated(true);
    setAuthUsername(username);
  }

  // P3-2: search/filter
  const [filter, setFilter] = useState<FilterState>(DEFAULT_FILTER);

  // P3-4: custom category rules
  const [rules, setRules] = useState(() => loadRules());
  const [rulesOpen, setRulesOpen] = useState(false);

  // P3-5: budget — lifted from AiInsightPanel for notification access
  const [budget, setBudgetRaw] = useState<string>(() => {
    try { return localStorage.getItem("finance_budget") ?? ""; } catch { return ""; }
  });
  const setBudget = useCallback((v: string) => {
    setBudgetRaw(v);
    try { localStorage.setItem("finance_budget", v); } catch { /* ignore quota */ }
  }, []);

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
    if (!authenticated) return;
    pingHealth();
    const onVisible = () => {
      if (document.visibilityState === "visible") pingHealth();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      if (retryTimerRef.current) clearTimeout(retryTimerRef.current);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [pingHealth, authenticated]);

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
    } catch (e) {
      if (e instanceof Error && e.message === "UNAUTHORIZED") handleUnauthorized();
    }
  }, [handleUnauthorized]);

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
      .catch((e) => {
        if (!ctrl.signal.aborted) {
          setSummary(null);
          if (e instanceof Error && e.message === "UNAUTHORIZED") handleUnauthorized();
        }
      });

    setRecordsLoading(true);
    fetchRecordsByMonth(currentMonth, { signal: ctrl.signal })
      .then(({ records: rows }) => { if (!ctrl.signal.aborted) setRecords(rows); })
      .catch((e) => {
        if (!ctrl.signal.aborted) {
          setRecords([]);
          if (e instanceof Error && e.message === "UNAUTHORIZED") handleUnauthorized();
        }
      })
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

  // P3-5: budget overage notification（每个"月份+超支额"组合只通知一次）
  useEffect(() => {
    if (!summary || !budget || !currentMonth) return;
    const budgetNum = parseFloat(budget);
    if (!isFinite(budgetNum) || budgetNum <= 0) return;
    if (summary.total_expense > budgetNum) {
      const overage = (summary.total_expense - budgetNum).toFixed(0);
      const key = `${currentMonth}|${budgetNum}|${overage}`;
      if (lastNotifyKeyRef.current === key) return;
      lastNotifyKeyRef.current = key;
      sendBudgetNotification(
        "⚠️ 本月支出已超预算",
        `已支出 ¥${summary.total_expense.toFixed(0)}，超出预算 ¥${overage}`,
      );
    }
  }, [summary, budget, currentMonth]);

  // P3-4 + P3-2: apply category rules then filter
  const processedRecords = useMemo(() => applyRules(records, rules), [records, rules]);

  // 饼图用规则应用后的数据，与过滤器分类保持一致（不依赖后端 summary.by_category）
  const categoryData = useMemo(() => {
    const map: Record<string, number> = {};
    for (const r of processedRecords) {
      if (r.income_or_expense !== "支出") continue;
      const cat = r.ai_category || r.category || "未分类";
      map[cat] = (map[cat] ?? 0) + (r.amount ?? 0);
    }
    return Object.fromEntries(
      Object.entries(map)
        .map(([k, v]): [string, number] => [k, Math.round(v * 100) / 100])
        .sort((a, b) => b[1] - a[1])
    );
  }, [processedRecords]);

  const filteredRecords = useMemo(() => {
    if (!filter.search && filter.direction === "all" && !filter.category) return processedRecords;
    return processedRecords.filter((r) => {
      if (filter.direction !== "all" && r.income_or_expense !== filter.direction) return false;
      const cat = r.ai_category || r.category || "";
      if (filter.category && cat !== filter.category) return false;
      if (filter.search.trim()) {
        const q = filter.search.trim().toLowerCase();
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
    result.months.forEach((m) => {
      try { localStorage.removeItem(aiInsightCacheKey(m)); } catch { /* ignore */ }
    });
    const latest =
      result.months.length > 0 ? result.months.sort().slice(-1)[0] : undefined;
    refreshMonths(latest);
  }

  // P3-3: print/PDF
  function handlePrint() {
    window.print();
  }

  async function handleDeleteMonth() {
    if (!currentMonth) return;
    if (!window.confirm(`确认删除 ${currentMonth} 的全部记录？此操作不可恢复。`)) return;
    try {
      await deleteMonth(currentMonth);
      await refreshMonths();
    } catch (e) {
      if (e instanceof Error && e.message === "UNAUTHORIZED") { handleUnauthorized(); return; }
      alert(e instanceof Error ? e.message : "删除失败，请稍后重试");
    }
  }

  function handleExportCsv() {
    if (filteredRecords.length === 0) return;
    const headers = ["交易时间", "收/支", "金额", "分类", "交易对方", "商品说明", "支付方式", "状态", "订单号", "备注"];
    const rows = filteredRecords.map((r) => [
      r.transaction_time ?? "",
      r.income_or_expense ?? "",
      r.amount ?? "",
      r.ai_category || r.category || "",
      r.counterparty ?? "",
      r.product ?? "",
      r.payment_method ?? "",
      r.status ?? "",
      r.order_id ?? "",
      r.note ?? "",
    ]);
    const csv = [headers, ...rows]
      .map((row) => row.map((cell) => `"${String(cell).replace(/"/g, '""')}"`).join(","))
      .join("\n");
    const blob = new Blob(["﻿" + csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `账单_${currentMonth ?? "导出"}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  const hasPrevMonthData = compareEnabled && previousRecords.length > 0;

  return (
    <>
    {!authenticated && <AuthModal onSuccess={handleAuthSuccess} />}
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

          {/* 导出 CSV */}
          <button
            type="button"
            onClick={handleExportCsv}
            disabled={filteredRecords.length === 0}
            title={filteredRecords.length === 0 ? "暂无数据可导出" : `导出当前 ${filteredRecords.length} 条记录`}
            className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-border bg-card text-xs text-gray-600 dark:text-gray-400 hover:border-primary/60 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/>
            </svg>
            导出 CSV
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

          {/* User / logout */}
          {authenticated && (
            <div className="flex items-center gap-2 pl-1 border-l border-border">
              <span className="text-xs text-gray-500 dark:text-gray-400">{authUsername}</span>
              <button
                type="button"
                onClick={handleUnauthorized}
                title="退出登录"
                className="text-xs text-gray-500 hover:text-red-400 transition-colors"
              >
                退出
              </button>
            </div>
          )}
        </div>
      </header>

      {/* Upload */}
      <section className="mb-6 no-print">
        <UploadCard onImported={handleImported} onUnauthorized={handleUnauthorized} />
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
          <button
            type="button"
            onClick={handleDeleteMonth}
            disabled={!currentMonth}
            title="删除当前月份全部记录"
            className="p-1.5 rounded-lg border border-border bg-card text-gray-400 hover:text-red-400 hover:border-red-400/60 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v6M14 11v6"/><path d="M9 6V4h6v2"/>
            </svg>
          </button>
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

          {/* P3-2: filter bar + record table */}
          {records.length > 0 && (
            <section className="mb-4 no-print">
              <RecordFilter
                records={processedRecords}
                filter={filter}
                onFilterChange={setFilter}
              />
            </section>
          )}

          {records.length > 0 && (
            <section className="mb-6 no-print">
              <RecordTable records={filteredRecords} loading={recordsLoading} />
            </section>
          )}

          <section className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-6">
            <CategoryPieChart data={categoryData} />
            <MonthlyTrendChart records={processedRecords} loading={recordsLoading} />
          </section>

          <section className="mb-6 no-print">
            <AiInsightPanel
              month={currentMonth}
              previousMonth={hasPrevMonthData ? previousMonth(currentMonth!) : undefined}
              budget={budget}
              onBudgetChange={setBudget}
              onUnauthorized={handleUnauthorized}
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
        onRulesChange={() => setRules(loadRules())}
      />
    </main>
    </>
  );
}
