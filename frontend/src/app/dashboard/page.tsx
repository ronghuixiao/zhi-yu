/**
 * 仪表盘首页
 *
 * 显示概览信息：
 * - 文档数量
 * - 最近对话
 * - 快速入口
 */

"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useAuthStore } from "@/store/auth";
import { documentsApi, chatApi } from "@/lib/api";
import type { Document, Conversation } from "@/types";

export default function DashboardPage() {
  const { user } = useAuthStore();
  const [docCount, setDocCount] = useState(0);
  const [recentConversations, setRecentConversations] = useState<Conversation[]>([]);

  useEffect(() => {
    // 加载数据
    documentsApi.list({ page_size: 1 }).then((res) => setDocCount(res.total)).catch(() => {});
    chatApi.conversations().then((res) => setRecentConversations(res.slice(0, 5))).catch(() => {});
  }, []);

  return (
    <div>
      <h1 className="text-2xl font-bold text-gray-900 mb-6">
        你好，{user?.agent_name || "小知"} 在这里 🌱
      </h1>

      {/* 统计卡片 */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
        <div className="bg-white p-6 rounded-xl border border-gray-200">
          <p className="text-sm text-gray-500">文档数量</p>
          <p className="text-3xl font-bold text-gray-900 mt-1">{docCount}</p>
        </div>
        <div className="bg-white p-6 rounded-xl border border-gray-200">
          <p className="text-sm text-gray-500">对话数量</p>
          <p className="text-3xl font-bold text-gray-900 mt-1">{recentConversations.length}</p>
        </div>
        <div className="bg-white p-6 rounded-xl border border-gray-200">
          <p className="text-sm text-gray-500">AI 精灵</p>
          <p className="text-lg font-medium text-gray-900 mt-1">{user?.agent_name || "小知"}</p>
        </div>
      </div>

      {/* 快速入口 */}
      <h2 className="text-lg font-semibold text-gray-900 mb-4">快速入口</h2>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-8">
        <Link
          href="/dashboard/chat"
          className="bg-white p-6 rounded-xl border border-gray-200 hover:border-blue-300 hover:shadow-sm transition-all"
        >
          <p className="text-2xl mb-2">💬</p>
          <p className="font-medium text-gray-900">和 AI 对话</p>
          <p className="text-sm text-gray-500 mt-1">向 {user?.agent_name || "小知"} 提问</p>
        </Link>
        <Link
          href="/dashboard/documents/new"
          className="bg-white p-6 rounded-xl border border-gray-200 hover:border-blue-300 hover:shadow-sm transition-all"
        >
          <p className="text-2xl mb-2">📝</p>
          <p className="font-medium text-gray-900">新建文档</p>
          <p className="text-sm text-gray-500 mt-1">记录你的知识和想法</p>
        </Link>
      </div>

      {/* 最近对话 */}
      {recentConversations.length > 0 && (
        <>
          <h2 className="text-lg font-semibold text-gray-900 mb-4">最近对话</h2>
          <div className="space-y-2">
            {recentConversations.map((conv) => (
              <Link
                key={conv.id}
                href={`/dashboard/chat?id=${conv.id}`}
                className="block bg-white p-4 rounded-xl border border-gray-200 hover:border-blue-300 transition-all"
              >
                <p className="font-medium text-gray-900">{conv.title}</p>
                <p className="text-xs text-gray-400 mt-1">
                  {new Date(conv.updated_at).toLocaleString("zh-CN")}
                </p>
              </Link>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
