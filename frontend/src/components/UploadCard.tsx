"use client";

import { useRef, useState } from "react";
import clsx from "clsx";
import { importBill, type ImportResult } from "@/lib/api";

interface Props {
  onImported: (result: ImportResult) => void;
  onUnauthorized?: () => void;
}

const MAX_UPLOAD_BYTES = 5 * 1024 * 1024; // 与后端 bills.py 同步

export default function UploadCard({ onImported, onUnauthorized }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fileName, setFileName] = useState<string | null>(null);
  const [lastStats, setLastStats] = useState<{ inserted: number; skipped: number } | null>(null);

  async function handleFile(file: File) {
    setError(null);
    setLastStats(null);
    if (file.size > MAX_UPLOAD_BYTES) {
      setError(`文件 ${(file.size / 1024 / 1024).toFixed(1)}MB,超过 5MB 限制`);
      return;
    }
    setLoading(true);
    setFileName(file.name);
    try {
      const result = await importBill(file);
      setLastStats({ inserted: result.inserted, skipped: result.skipped });
      onImported(result);
    } catch (e: unknown) {
      if (e instanceof Error && e.message === "UNAUTHORIZED") {
        onUnauthorized?.();
        return;
      }
      setFileName(null);
      setError(e instanceof Error ? e.message : "上传失败");
    } finally {
      setLoading(false);
      // 清空 input value，确保选同一文件仍能触发 onChange
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  function onDrop(e: React.DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file) handleFile(file);
  }

  return (
    <div
      role="button"
      tabIndex={0}
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={onDrop}
      onClick={() => inputRef.current?.click()}
      onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); inputRef.current?.click(); } }}
      className={clsx(
        "rounded-2xl border-2 border-dashed p-8 text-center cursor-pointer transition-all",
        dragging
          ? "border-primary bg-primary/10"
          : "border-border bg-card hover:border-primary/60 hover:bg-card/80"
      )}
    >
      <input
        ref={inputRef}
        type="file"
        accept=".csv,.xlsx,.xls"
        className="hidden"
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) handleFile(file);
        }}
      />
      <div className="flex flex-col items-center gap-2">
        <div className="text-4xl">📂</div>
        <p className="text-lg font-medium">
          {loading ? "解析并入库..." : fileName ?? "拖拽账单文件到此处"}
        </p>
        <p className="text-sm text-gray-600 dark:text-gray-400">
          支持支付宝 CSV / 微信 XLSX。重复账单自动按订单号去重
        </p>
        {lastStats && !error && (
          <p className="text-sm text-emerald-400 mt-2">
            ✓ 新增 {lastStats.inserted} 条
            {lastStats.skipped > 0 && `,跳过重复 ${lastStats.skipped} 条`}
          </p>
        )}
        {error && <p className="text-sm text-red-400 mt-2">{error}</p>}
      </div>
    </div>
  );
}
