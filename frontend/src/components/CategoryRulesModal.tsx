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
  const [editingId, setEditingId] = useState<string | null>(null);

  useEffect(() => {
    if (open) setRules(loadRules());
  }, [open]);

  function resetForm() {
    setKeyword("");
    setCategory("");
    setEditingId(null);
  }

  function saveRule() {
    if (!keyword.trim() || !category.trim()) return;
    const updated = editingId
      ? rules.map((r) =>
          r.id === editingId ? { ...r, keyword: keyword.trim(), category: category.trim() } : r
        )
      : [...rules, { id: crypto.randomUUID(), keyword: keyword.trim(), category: category.trim() }];
    setRules(updated);
    saveRules(updated);
    resetForm();
    onRulesChange();
  }

  function startEdit(r: CategoryRule) {
    setEditingId(r.id);
    setKeyword(r.keyword);
    setCategory(r.category);
  }

  function deleteRule(id: string) {
    if (editingId === id) resetForm();
    const updated = rules.filter((r) => r.id !== id);
    setRules(updated);
    saveRules(updated);
    onRulesChange();
  }

  function exportRules() {
    const blob = new Blob([JSON.stringify(rules, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "category_rules.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function importRules(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = (ev) => {
      try {
        const raw: unknown = JSON.parse(ev.target?.result as string);
        if (!Array.isArray(raw)) { alert("文件格式错误：根节点应为数组"); return; }
        const valid = raw.filter(
          (r): r is CategoryRule =>
            typeof r === "object" && r !== null &&
            typeof (r as Record<string, unknown>).keyword === "string" &&
            typeof (r as Record<string, unknown>).category === "string",
        ).map((r) => ({ ...r, id: crypto.randomUUID() } as CategoryRule));
        const merged = [...rules, ...valid.filter((v) => !rules.some((r) => r.keyword === v.keyword))];
        setRules(merged);
        saveRules(merged);
        onRulesChange();
      } catch {
        alert("解析失败，请确认是合法的 JSON 文件");
      }
      e.target.value = "";
    };
    reader.readAsText(file);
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
            onKeyDown={(e) => e.key === "Enter" && saveRule()}
            className="w-28 px-3 py-1.5 rounded-lg bg-ink border border-border text-sm focus:border-primary focus:outline-none"
          />
          <button
            type="button"
            onClick={saveRule}
            disabled={!keyword.trim() || !category.trim()}
            className="px-3 py-1.5 rounded-lg bg-primary text-white text-sm font-medium hover:bg-primary/90 disabled:opacity-50 disabled:cursor-not-allowed transition"
          >
            {editingId ? "保存" : "添加"}
          </button>
          {editingId && (
            <button
              type="button"
              onClick={resetForm}
              className="px-2 py-1.5 rounded-lg border border-border text-xs text-gray-500 hover:text-gray-800 dark:hover:text-gray-200 transition-colors"
            >
              取消
            </button>
          )}
        </div>

        {rules.length === 0 ? (
          <p className="text-sm text-center text-gray-600 dark:text-gray-500 py-6">暂无规则</p>
        ) : (
          <div className="space-y-1.5 max-h-64 overflow-y-auto">
            {rules.map((r) => (
              <div
                key={r.id}
                className={`flex items-center justify-between py-2 px-3 rounded-lg border text-sm transition-colors ${
                  editingId === r.id
                    ? "border-primary/60 bg-primary/5"
                    : "bg-ink border-border"
                }`}
              >
                <span>
                  <span className="text-gray-600 dark:text-gray-400">含 </span>
                  <strong className="font-medium">{r.keyword}</strong>
                  <span className="text-gray-600 dark:text-gray-400"> → </span>
                  {r.category}
                </span>
                <div className="flex items-center gap-1.5 ml-3">
                  <button
                    type="button"
                    onClick={() => startEdit(r)}
                    className="text-gray-400 hover:text-primary transition-colors text-xs"
                    title="编辑"
                  >
                    ✎
                  </button>
                  <button
                    type="button"
                    onClick={() => deleteRule(r.id)}
                    className="text-gray-400 hover:text-red-400 transition-colors"
                    title="删除"
                  >
                    ✕
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}

        <div className="flex gap-2 mt-4 pt-4 border-t border-border">
          <button
            type="button"
            onClick={exportRules}
            disabled={rules.length === 0}
            className="flex-1 px-3 py-1.5 rounded-lg border border-border bg-card text-xs text-gray-600 dark:text-gray-400 hover:border-primary/60 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
          >
            导出规则
          </button>
          <label className="flex-1 px-3 py-1.5 rounded-lg border border-border bg-card text-xs text-gray-600 dark:text-gray-400 hover:border-primary/60 cursor-pointer transition-colors text-center">
            导入规则
            <input type="file" accept=".json" className="hidden" onChange={importRules} />
          </label>
        </div>
      </div>
    </div>
  );
}
