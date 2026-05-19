"use client";

import { useState } from "react";
import ReactMarkdown from "react-markdown";
import { getAiInsights } from "@/lib/api";
import type { BillRecord } from "@/types/bill";

interface Props {
  records: BillRecord[];
}

export default function AiInsightPanel({ records }: Props) {
  const [budget, setBudget] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const [insights, setInsights] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleAnalyze() {
    setLoading(true);
    setError(null);
    setInsights(null);
    try {
      const { insights } = await getAiInsights(records, budget ? Number(budget) : undefined);
      setInsights(insights);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "AI 分析失败");
    } finally {
      setLoading(false);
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
            onChange={(e) => setBudget(e.target.value)}
            placeholder="本月预算(选填)"
            className="w-36 px-3 py-1.5 rounded-lg bg-ink border border-border text-sm focus:border-primary focus:outline-none"
          />
          <button
            onClick={handleAnalyze}
            disabled={loading || records.length === 0}
            className="px-4 py-1.5 rounded-lg bg-primary text-white text-sm font-medium hover:bg-primary/90 disabled:opacity-50 disabled:cursor-not-allowed transition"
          >
            {loading ? "分析中..." : "AI 分析"}
          </button>
        </div>
      </div>

      {error && <p className="text-sm text-red-400">{error}</p>}

      {!insights && !error && (
        <p className="text-sm text-gray-500">
          点击「AI 分析」让大模型生成消费洞察。建议填写预算以获得更准的诊断。
        </p>
      )}

      {insights && (
        <div className="text-sm leading-relaxed text-gray-200 [&_strong]:text-gray-100 [&_ul]:list-disc [&_ul]:pl-5 [&_ol]:list-decimal [&_ol]:pl-5 [&_li]:mb-1 [&_p]:mb-3 [&_h1]:text-base [&_h1]:font-semibold [&_h2]:text-base [&_h2]:font-semibold [&_h3]:text-sm [&_h3]:font-semibold">
          <ReactMarkdown>{insights}</ReactMarkdown>
        </div>
      )}
    </div>
  );
}
