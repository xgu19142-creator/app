"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import dynamic from "next/dynamic";
import UploadCard from "@/components/UploadCard";
import SummaryCards from "@/components/SummaryCards";
import AiInsightPanel from "@/components/AiInsightPanel";

// Recharts 体积大且只在客户端可见,拆成独立 chunk 减小首屏 JS
const ChartFallback = () => (
  <div className="rounded-xl bg-card border border-border p-5 h-80 flex items-center justify-center text-gray-600 text-sm">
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

  // 健康检查:指数退避(2/4/8s)覆盖后端慢启动,之后停止自动重试,等用户点或页面回前台
  // 每次调用先清掉旧 timer,避免 visibilitychange + 重试链叠加触发多次请求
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
          const delay = 2000 * 2 ** attempt; // 2s → 4s → 8s
          retryTimerRef.current = setTimeout(() => pingHealth(attempt + 1), delay);
        }
      });
  }, []);

  useEffect(() => {
    pingHealth();
    // 页面从后台回来时主动 ping 一次(笔记本合盖、移动端切应用都会触发)
    const onVisible = () => {
      if (document.visibilityState === "visible") pingHealth();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      if (retryTimerRef.current) clearTimeout(retryTimerRef.current);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [pingHealth]);

  // 启动时拉月份列表;有数据就默认选最新月份
  const refreshMonths = useCallback(async (preferred?: string) => {
    try {
      const { months: list } = await listMonths();
      setMonths(list);
      if (list.length === 0) {
        setCurrentMonth(null);
        setRecords([]);
        return;
      }
      const next = preferred && list.some((m) => m.month === preferred)
        ? preferred
        : list[0].month;
      setCurrentMonth(next);
    } catch {
      // 后端不可用时静默,健康检查会另外提示
    }
  }, []);

  useEffect(() => {
    if (apiOnline) refreshMonths();
  }, [apiOnline, refreshMonths]);

  // 切月份 → 先拉 summary(立即渲染饼图/卡片)，再异步拉 records(趋势图 / AI)
  // 快速切换月份时 abort 旧请求,防止旧响应晚到覆盖新月份数据
  useEffect(() => {
    if (!currentMonth) {
      setRecords([]);
      setSummary(null);
      return;
    }
    const ctrl = new AbortController();

    // summary 优先：让 UI 第一时间可见
    fetchSummaryByMonth(currentMonth, { signal: ctrl.signal })
      .then((res) => { if (!ctrl.signal.aborted) setSummary(res.summary); })
      .catch(() => { if (!ctrl.signal.aborted) setSummary(null); });

    // records 惰性加载：网络慢或数据量大时不阻塞 summary 展示
    setRecordsLoading(true);
    fetchRecordsByMonth(currentMonth, { signal: ctrl.signal })
      .then(({ records: rows }) => {
        if (!ctrl.signal.aborted) setRecords(rows);
      })
      .catch(() => { if (!ctrl.signal.aborted) setRecords([]); })
      .finally(() => { if (!ctrl.signal.aborted) setRecordsLoading(false); });

    return () => { ctrl.abort(); setRecordsLoading(false); };
  }, [currentMonth]);

  // 上月对比开关 / 当前月变化时,按需拉上月数据
  useEffect(() => {
    if (!compareEnabled || !currentMonth) {
      setPreviousRecords([]);
      return;
    }
    const ctrl = new AbortController();
    const prev = previousMonth(currentMonth);
    fetchRecordsByMonth(prev, { signal: ctrl.signal })
      .then(({ records }) => {
        if (!ctrl.signal.aborted) setPreviousRecords(records);
      })
      .catch(() => {
        if (!ctrl.signal.aborted) setPreviousRecords([]);
      });
    return () => ctrl.abort();
  }, [compareEnabled, currentMonth]);

  function manualRetry() {
    if (retryTimerRef.current) clearTimeout(retryTimerRef.current);
    setApiOnline(null);
    pingHealth();
  }

  function handleImported(result: ImportResult) {
    // 上传成功后:刷新月份列表,跳到最新影响的月份
    const latest = result.months.length > 0 ? result.months.sort().slice(-1)[0] : undefined;
    refreshMonths(latest);
  }

  const hasPrevMonthData = compareEnabled && previousRecords.length > 0;

  return (
    <main className="max-w-6xl mx-auto px-4 py-8 lg:py-12">
      {/* Header */}
      <header className="flex items-center justify-between mb-8 flex-wrap gap-2">
        <div>
          <h1 className="text-2xl lg:text-3xl font-bold tracking-tight">
            财务分析 <span className="text-primary">·</span> Finance Analyzer
          </h1>
          <p className="text-sm text-gray-400 mt-1">
            支付宝/微信账单 → 自动清洗 → 持久化 → AI 洞察
          </p>
        </div>
        <button
          type="button"
          onClick={manualRetry}
          disabled={apiOnline === null}
          title={apiOnline ? "后端在线" : apiOnline === false ? "点击重连" : "检测中"}
          className="flex items-center gap-2 text-xs hover:opacity-80 disabled:cursor-default"
        >
          <span
            className={`w-2 h-2 rounded-full ${
              apiOnline === null ? "bg-gray-500 animate-pulse" : apiOnline ? "bg-emerald-400" : "bg-red-400"
            }`}
          />
          <span className="text-gray-400">
            后端{apiOnline === null ? "检测中" : apiOnline ? "在线" : "离线 · 点此重连"}
          </span>
        </button>
      </header>

      {/* Upload */}
      <section className="mb-6">
        <UploadCard onImported={handleImported} />
      </section>

      {/* 月份选择 + 对比开关 */}
      {months.length > 0 && (
        <section className="mb-6 flex items-center gap-3 flex-wrap rounded-xl bg-card border border-border px-4 py-3">
          <label className="text-sm text-gray-400">月份:</label>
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
          <label className="flex items-center gap-2 text-sm text-gray-400 cursor-pointer ml-auto">
            <input
              type="checkbox"
              checked={compareEnabled}
              onChange={(e) => setCompareEnabled(e.target.checked)}
              className="accent-primary"
            />
            对比上月
            {compareEnabled && currentMonth && (
              <span className="text-xs text-gray-500">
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

          <section className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-6">
            <CategoryPieChart data={summary.by_category} />
            <MonthlyTrendChart records={records} loading={recordsLoading} />
          </section>

          <section className="mb-6">
            <AiInsightPanel
              records={records}
              previousMonthRecords={hasPrevMonthData ? previousRecords : undefined}
            />
          </section>
        </>
      )}

      <footer className="mt-16 text-center text-xs text-gray-500">
        v0.2.0 · 长期个人项目
      </footer>
    </main>
  );
}
