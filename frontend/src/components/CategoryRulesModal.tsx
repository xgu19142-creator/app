"use client";

import { useEffect, useState } from "react";
import { loadRules, saveRules, type CategoryRule } from "@/lib/categoryRules";

interface Props {
  open: boolean;
  onClose: () => void;
  onRulesChange: () => void;
}

export default function CategoryRulesModal({ open, onClose, onRulesChange }: Props) {
  const [rules, setRules] = useState<CategoryRule[]>([]);
  const [keyword, setKeyword] = useState("");
  const [category, setCategory] = useState("");

  useEffect(() => {
    if (open) setRules(loadRules());
  }, [open]);

  function addRule() {
    if (!keyword.trim() || !category.trim()) return;
    const updated = [
      ...rules,
      { id: Date.now().toString(), keyword: keyword.trim(), category: category.trim() },
    ];
    setRules(updated);
    saveRules(updated);
    setKeyword("");
    setCategory("");
    onRulesChange();
  }

  function deleteRule(id: string) {
    const updated = rules.filter((r) => r.id !== id);
    setRules(updated);
    saveRules(updated);
    onRulesChange();
  }

  if (!open) return null;

  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50 p-4">
      <div className="rounded-xl bg-card border border-border w-full max-w-md p-6 shadow-xl">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-base font-medium">自定义分类规则</h3>
          <button
            type="button"
            onClick={onClose}
            className="text-gray-600 dark:text-gray-400 hover:text-gray-900 dark:hover:text-gray-200 transition-colors"
          >
            ✕
          </button>
        </div>

        <p className="text-xs text-gray-600 dark:text-gray-400 mb-4">
          关键词匹配交易方或商品名称，命中时覆盖原始分类，存储在本地。
        </p>

        <div className="flex gap-2 mb-4">
          <input
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            placeholder="关键词（如：美团）"
            className="flex-1 px-3 py-1.5 rounded-lg bg-ink border border-border text-sm focus:border-primary focus:outline-none"
          />
          <input
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            placeholder="分类（如：餐饮）"
            onKeyDown={(e) => e.key === "Enter" && addRule()}
            className="w-28 px-3 py-1.5 rounded-lg bg-ink border border-border text-sm focus:border-primary focus:outline-none"
          />
          <button
            type="button"
            onClick={addRule}
            disabled={!keyword.trim() || !category.trim()}
            className="px-3 py-1.5 rounded-lg bg-primary text-white text-sm font-medium hover:bg-primary/90 disabled:opacity-50 disabled:cursor-not-allowed transition"
          >
            添加
          </button>
        </div>

        {rules.length === 0 ? (
          <p className="text-sm text-center text-gray-600 dark:text-gray-500 py-6">暂无规则</p>
        ) : (
          <div className="space-y-1.5 max-h-64 overflow-y-auto">
            {rules.map((r) => (
              <div
                key={r.id}
                className="flex items-center justify-between py-2 px-3 rounded-lg bg-ink border border-border text-sm"
              >
                <span>
                  <span className="text-gray-600 dark:text-gray-400">含 </span>
                  <strong className="font-medium">{r.keyword}</strong>
                  <span className="text-gray-600 dark:text-gray-400"> → </span>
                  {r.category}
                </span>
                <button
                  type="button"
                  onClick={() => deleteRule(r.id)}
                  className="text-gray-400 hover:text-red-400 transition-colors ml-3"
                >
                  ✕
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
