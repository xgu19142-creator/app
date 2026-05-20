import type { Metadata, Viewport } from "next";
import SWRegistrar from "@/components/SWRegistrar";
import "./globals.css";

export const metadata: Metadata = {
  title: "财务分析 · Finance Analyzer",
  description: "上传支付宝账单，AI 自动分析消费结构",
  manifest: "/manifest.json",
  appleWebApp: {
    capable: true,
    statusBarStyle: "black-translucent",
    title: "财务分析",
  },
};

export const viewport: Viewport = {
  themeColor: "#0b0d12",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="zh-CN">
      <body className="min-h-screen font-sans">
        <SWRegistrar />
        {children}
      </body>
    </html>
  );
}
