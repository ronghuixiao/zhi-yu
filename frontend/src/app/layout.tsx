/**
 * 根布局 — 所有页面的"外壳"
 *
 * === Next.js App Router 的布局系统 ===
 * layout.tsx 是一个特殊的文件，它会包裹所有子页面。
 * 比如访问 /dashboard/chat，渲染结构是：
 *   <RootLayout>
 *     <DashboardLayout>
 *       <ChatPage />
 *     </DashboardLayout>
 *   </RootLayout>
 *
 * 这个文件设置：
 * 1. HTML 的 <head>（标题、图标）
 * 2. 全局字体
 * 3. 全局样式
 */

import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "LifeTrail - 个人知识助手",
  description: "伴随你成长的 AI 知识伙伴",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="zh-CN">
      <body className="bg-gray-50 text-gray-900 antialiased">
        {children}
      </body>
    </html>
  );
}
