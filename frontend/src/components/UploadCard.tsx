"use client";

import { useRef, useState } from "react";
import clsx from "clsx";
import { parseBill } from "@/lib/api";
import type { BillRecord } from "@/types/bill";

interface Props {
  onParsed: (records: BillRecord[]) => void;
}

export default function UploadCard({ onParsed }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fileName, setFileName] = useState<string | null>(null);

  async function handleFile(file: File) {
    setError(null);
    setLoading(true);
    setFileName(file.name);
    try {
      const { records } = await parseBill(file);
      onParsed(records);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "上传失败");
    } finally {
      setLoading(false);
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
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={onDrop}
      onClick={() => inputRef.current?.click()}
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
          {loading ? "解析中..." : fileName ?? "拖拽账单文件到此处"}
        </p>
        <p className="text-sm text-gray-400">
          支持支付宝 CSV / 微信 XLSX。如需合并两个平台，用 Excel 手工合并后再上传
        </p>
        {error && <p className="text-sm text-red-400 mt-2">{error}</p>}
      </div>
    </div>
  );
}
