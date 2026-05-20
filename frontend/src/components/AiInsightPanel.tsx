"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import DOMPurify from "dompurify";
import { marked } from "marked";
import { streamAiInsights } from "@/lib/api";
import type { BillRecord } from "@/types/bill";

const PURIFY_CONFIG = {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "br", "h1", "h2", "h3"],
  ALLOWED_ATTR: [],
};

interface Props {
  records: BillRecord[];
  previousMonthRecords?: BillRecord[];
  budget: string;
  onBudgetChange: (v: string) => void;
  month: string | null;
}

const _cacheKey = (m: string) => `ai_insight_${m}`;

export default function AiInsightPanel({ records, previousMonthRecords, budget, onBudgetChange, month }: Props) {
  const [loading, setLoading] = useState(false);
  const [insights, setInsights] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const safeHtml = useMemo(
    () => (insights ? DOMPurify.sanitize(marked.parse(insights) as string, PURIFY_CONFIG) : ""),
    [insights],
  );

  // 卸载时中断流
  useEffect(() => {
    return () => abortRef.current?.abort();
  }, []);

  // 切月份：中断流 + 从本地缓存加载该月结果
  useEffect(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    setError(null);
    setLoading(false);
    if (!month) {
      setInsights("");
      return;
    }
    try {
      setInsights(localStorage.getItem(_cacheKey(month)) ?? "");
    } catch {
      setInsights("");
    }
  }, [month]);

  async function handleAnalyze() {
    abortRef.current?.abort();
    const ctrl = new AbortController();
    abortRef.current = ctrl;

    setLoading(true);
    setError(null);
    setInsights("");

    let collected = "";
    try {
      const budgetNum = budget !== "" ? parseFloat(budget) : NaN;
      const budgetValue = isFinite(budgetNum) && budgetNum > 0 ? budgetNum : undefined;
      await streamAiInsights(
        records,
        {
          onDelta: (t) => {
            collected += t;
            setInsights((prev) => prev + t);
          },
          onError: (msg) => setError(msg),
          signal: ctrl.signal,
        },
        budgetValue,
        previousMonthRecords,
      );
      // 流结束后持久化到 localStorage，下次切回该月免重新调用
      if (month && collected) {
        try { localStorage.setItem(_cacheKey(month), collected); } catch { /* ignore quota */ }
      }
    } catch (e: unknown) {
      if ((e as { name?: string }).name === "AbortError") return;
      setError(e instanceof Error ? e.message : "AI 分析失败");
    } finally {
      if (abortRef.current === ctrl) {
        setLoading(false);
        abortRef.current = null;
      }
    }
  }

  return (
    <div className="rounded-xl bg-card border border-border p-5">
      <div className="flex items-center justify-between gap-4 mb-4 flex-wrap">
        <h3 className="text-base font-medium">AI 消费洞察</h3>
        <div className="flex items-center gap-2">
          <input
            type="number"
            value={budget}
            onChange={(e) => onBudgetChange(e.target.value)}
            placeholder="本月预算(选填)"
            className="w-36 px-3 py-1.5 rounded-lg bg-ink border border-border text-sm focus:border-primary focus:outline-none"
          />
          <button
            onClick={handleAnalyze}
            disabled={loading || records.length === 0}
            title={
              records.length === 0
                ? "请先上传账单"
                : loading
                ? "正在分析中"
                : "调用 AI 生成消费洞察"
            }
            className="px-4 py-1.5 rounded-lg bg-primary text-white text-sm font-medium hover:bg-primary/90 disabled:opacity-50 disabled:cursor-not-allowed transition"
          >
            {loading ? "分析中..." : "AI 分析"}
          </button>
        </div>
      </div>

      {error && <p className="text-sm text-red-400">{error}</p>}

      {!insights && !error && !loading && (
        <p className="text-sm text-gray-600 dark:text-gray-500">
          点击「AI 分析」让大模型生成消费洞察。建议填写预算以获得更准的诊断。
        </p>
      )}

      {(insights || loading) && (
        <div className="text-sm leading-relaxed text-gray-800 dark:text-gray-200 [&_strong]:font-semibold [&_ul]:list-disc [&_ul]:pl-5 [&_ol]:list-decimal [&_ol]:pl-5 [&_li]:mb-1 [&_p]:mb-3 [&_h1]:text-base [&_h1]:font-semibold [&_h2]:text-base [&_h2]:font-semibold [&_h3]:text-sm [&_h3]:font-semibold">
          {/* eslint-disable-next-line react/no-danger */}
          <div dangerouslySetInnerHTML={{ __html: safeHtml }} />
          {loading && <span className="inline-block w-2 h-4 ml-0.5 bg-primary/70 animate-pulse align-middle" />}
        </div>
      )}
    </div>
  );
}
