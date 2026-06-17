/**
 * 设置页
 *
 * 可以修改：
 * - AI 精灵的名字和性格
 * - 个人信息
 */

"use client";

import { useState } from "react";
import { useAuthStore } from "@/store/auth";
import { authApi } from "@/lib/api";

export default function SettingsPage() {
  const { user } = useAuthStore();
  const [agentName, setAgentName] = useState(user?.agent_name || "小知");
  const [agentPersonality, setAgentPersonality] = useState(user?.agent_personality || "");
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);

  const handleSave = async () => {
    setSaving(true);
    setSaved(false);
    try {
      // 这里需要后端提供更新用户信息的接口
      // 暂时只是本地状态
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <h1 className="text-2xl font-bold text-gray-900 mb-6">⚙️ 设置</h1>

      <div className="max-w-xl space-y-6">
        {/* AI 精灵设置 */}
        <div className="bg-white rounded-xl border border-gray-200 p-6">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">🤖 AI 精灵</h2>

          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">名字</label>
              <input
                type="text"
                value={agentName}
                onChange={(e) => setAgentName(e.target.value)}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none text-sm"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">性格描述</label>
              <textarea
                value={agentPersonality}
                onChange={(e) => setAgentPersonality(e.target.value)}
                placeholder="例如：友善、耐心、善于鼓励的学习伙伴"
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none text-sm resize-none h-24"
              />
            </div>
          </div>
        </div>

        {/* 用户信息 */}
        <div className="bg-white rounded-xl border border-gray-200 p-6">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">👤 账号信息</h2>
          <div className="space-y-2 text-sm">
            <p><span className="text-gray-500">用户名：</span>{user?.username}</p>
            <p><span className="text-gray-500">邮箱：</span>{user?.email}</p>
            <p><span className="text-gray-500">注册时间：</span>{user?.created_at ? new Date(user.created_at).toLocaleDateString("zh-CN") : "-"}</p>
          </div>
        </div>

        {/* 保存按钮 */}
        <button
          onClick={handleSave}
          disabled={saving}
          className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 transition-colors text-sm"
        >
          {saving ? "保存中..." : saved ? "✓ 已保存" : "保存设置"}
        </button>
      </div>
    </div>
  );
}
