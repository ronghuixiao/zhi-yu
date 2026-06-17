/**
 * 首页 — 根据登录状态跳转
 *
 * 已登录 → 跳转到 /dashboard
 * 未登录 → 跳转到 /login
 */

"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/store/auth";

export default function HomePage() {
  const router = useRouter();
  const { user, restore } = useAuthStore();

  useEffect(() => {
    // 从 localStorage 恢复登录状态
    restore();
  }, []);

  useEffect(() => {
    // 根据登录状态跳转
    if (user) {
      router.replace("/dashboard");
    } else {
      router.replace("/login");
    }
  }, [user, router]);

  return (
    <div className="flex items-center justify-center min-h-screen">
      <div className="text-gray-500">加载中...</div>
    </div>
  );
}
