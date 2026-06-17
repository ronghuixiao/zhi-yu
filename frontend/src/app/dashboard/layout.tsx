/**
 * 仪表盘布局 — 侧边栏 + 内容区
 *
 * 这是登录后所有页面共用的布局：
 * - 左侧：导航侧边栏
 * - 右侧：页面内容
 *
 * 所有 /dashboard/* 的页面都会被这个布局包裹
 */

"use client";

import { useEffect, useState } from "react";
import { useRouter, usePathname } from "next/navigation";
import Link from "next/link";
import { useAuthStore } from "@/store/auth";

/** 侧边栏导航项 */
const navItems = [
  { href: "/dashboard", label: "📊 仪表盘", icon: "📊" },
  { href: "/dashboard/chat", label: "💬 AI 对话", icon: "💬" },
  { href: "/dashboard/knowledge", label: "📚 知识库", icon: "📚" },
  { href: "/dashboard/documents", label: "📝 文档管理", icon: "📝" },
  { href: "/dashboard/categories", label: "📂 分类", icon: "📂" },
  { href: "/dashboard/search", label: "🔍 搜索", icon: "🔍" },
  { href: "/dashboard/quiz", label: "🧠 复习", icon: "🧠" },
  { href: "/dashboard/logs", label: "📋 AI 日志", icon: "📋" },
  { href: "/dashboard/settings", label: "⚙️ 设置", icon: "⚙️" },
];

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const router = useRouter();
  const pathname = usePathname();
  const { user, restore, logout } = useAuthStore();
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    restore();
    setMounted(true);
  }, []);

  useEffect(() => {
    if (mounted && !user) {
      router.replace("/login");
    }
  }, [mounted, user, router]);

  // 未登录时不渲染
  if (!mounted || !user) {
    return null;
  }

  return (
    <div className="flex h-screen bg-gray-50">
      {/* 侧边栏 */}
      <aside className="w-64 bg-white border-r border-gray-200 flex flex-col">
        {/* Logo */}
        <div className="p-6 border-b border-gray-100">
          <h1 className="text-xl font-bold text-gray-900">🌱 LifeTrail</h1>
          <p className="text-xs text-gray-500 mt-1">个人知识助手</p>
        </div>

        {/* 导航菜单 */}
        <nav className="flex-1 p-4 space-y-1">
          {navItems.map((item) => {
            const isActive = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center px-4 py-2.5 rounded-lg text-sm transition-colors ${
                  isActive
                    ? "bg-blue-50 text-blue-700 font-medium"
                    : "text-gray-600 hover:bg-gray-50"
                }`}
              >
                <span className="mr-3">{item.icon}</span>
                {item.label}
              </Link>
            );
          })}
        </nav>

        {/* 用户信息 */}
        <div className="p-4 border-t border-gray-100">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-gray-900">{user.username}</p>
              <p className="text-xs text-gray-500">{user.email}</p>
            </div>
            <button
              onClick={() => {
                logout();
                router.push("/login");
              }}
              className="text-xs text-gray-400 hover:text-red-500 transition-colors"
              title="退出登录"
            >
              退出
            </button>
          </div>
        </div>
      </aside>

      {/* 主内容区 */}
      <main className="flex-1 overflow-auto">
        <div className="p-8">
          {children}
        </div>
      </main>
    </div>
  );
}
