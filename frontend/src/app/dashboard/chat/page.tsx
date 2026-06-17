/**
 * AI 对话页
 *
 * 核心功能：
 * 1. 聊天界面（消息气泡）
 * 2. 流式输出（打字效果）
 * 3. 对话列表
 * 4. 新建对话
 */

"use client";

import { useState, useEffect, useRef } from "react";
import { useSearchParams } from "next/navigation";
import { chatApi } from "@/lib/api";
import { useAuthStore } from "@/store/auth";
import type { Conversation, Message } from "@/types";

export default function ChatPage() {
  const { user } = useAuthStore();
  const searchParams = useSearchParams();
  const conversationId = searchParams.get("id");

  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [currentConvId, setCurrentConvId] = useState<string | null>(conversationId);

  // 消息列表自动滚动到底部
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // 加载对话列表
  useEffect(() => {
    chatApi.conversations().then(setConversations).catch(() => {});
  }, []);

  // 加载消息历史
  useEffect(() => {
    if (currentConvId) {
      chatApi.messages(currentConvId).then(setMessages).catch(() => {});
    } else {
      setMessages([]);
    }
  }, [currentConvId]);

  // 自动滚动
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  /** 发送消息（流式） */
  const handleSend = async () => {
    if (!input.trim() || loading) return;

    const userMessage = input.trim();
    setInput("");
    setLoading(true);

    // 先在界面上显示用户消息
    const tempUserMsg: Message = {
      id: "temp-user",
      role: "user",
      content: userMessage,
      model_used: null,
      input_tokens: 0,
      output_tokens: 0,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, tempUserMsg]);

    // 先显示一个空的 AI 回复
    const tempAiMsg: Message = {
      id: "temp-ai",
      role: "assistant",
      content: "",
      model_used: null,
      input_tokens: 0,
      output_tokens: 0,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, tempAiMsg]);

    try {
      // 使用 fetch + ReadableStream 实现流式输出
      const token = localStorage.getItem("token");
      const response = await fetch("/api/v1/chat/stream", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          message: userMessage,
          conversation_id: currentConvId,
        }),
      });

      if (!response.ok) {
        throw new Error("请求失败");
      }

      const reader = response.body?.getReader();
      const decoder = new TextDecoder();
      let fullContent = "";

      if (reader) {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          const text = decoder.decode(value);
          // 解析 SSE 数据
          const lines = text.split("\n");
          for (const line of lines) {
            if (line.startsWith("data: ")) {
              try {
                const data = JSON.parse(line.slice(6));
                if (data.type === "text") {
                  fullContent += data.content;
                  // 更新 AI 回复内容
                  setMessages((prev) => {
                    const updated = [...prev];
                    const lastMsg = updated[updated.length - 1];
                    if (lastMsg.role === "assistant") {
                      lastMsg.content = fullContent;
                    }
                    return [...updated];
                  });
                } else if (data.type === "done") {
                  // 对话结束，更新对话 ID
                  if (data.conversation_id) {
                    setCurrentConvId(data.conversation_id);
                    // 刷新对话列表
                    chatApi.conversations().then(setConversations).catch(() => {});
                  }
                }
              } catch {
                // 忽略解析错误
              }
            }
          }
        }
      }
    } catch (err: any) {
      setMessages((prev) => {
        const updated = [...prev];
        const lastMsg = updated[updated.length - 1];
        if (lastMsg.role === "assistant") {
          lastMsg.content = `错误：${err.message}`;
        }
        return [...updated];
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex h-[calc(100vh-8rem)]">
      {/* 左侧：对话列表 */}
      <div className="w-64 border-r border-gray-200 pr-4 flex flex-col">
        <button
          onClick={() => {
            setCurrentConvId(null);
            setMessages([]);
          }}
          className="w-full mb-4 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors text-sm"
        >
          + 新对话
        </button>
        <div className="flex-1 overflow-auto space-y-1">
          {conversations.map((conv) => (
            <button
              key={conv.id}
              onClick={() => setCurrentConvId(conv.id)}
              className={`w-full text-left px-3 py-2 rounded-lg text-sm transition-colors ${
                currentConvId === conv.id
                  ? "bg-blue-50 text-blue-700"
                  : "text-gray-600 hover:bg-gray-50"
              }`}
            >
              {conv.title}
            </button>
          ))}
        </div>
      </div>

      {/* 右侧：聊天区 */}
      <div className="flex-1 flex flex-col pl-6">
        {/* 消息列表 */}
        <div className="flex-1 overflow-auto space-y-4 mb-4">
          {messages.length === 0 && (
            <div className="flex items-center justify-center h-full text-gray-400">
              <div className="text-center">
                <p className="text-4xl mb-2">💬</p>
                <p>开始和 {user?.agent_name || "小知"} 对话吧</p>
              </div>
            </div>
          )}
          {messages.map((msg, i) => (
            <div
              key={i}
              className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
            >
              <div
                className={`max-w-[70%] px-4 py-3 rounded-2xl text-sm ${
                  msg.role === "user"
                    ? "bg-blue-600 text-white"
                    : "bg-white border border-gray-200 text-gray-900"
                }`}
              >
                <div className="whitespace-pre-wrap">{msg.content}</div>
                {msg.role === "assistant" && msg.model_used && (
                  <div className="text-xs text-gray-400 mt-2">
                    {msg.model_used} · {msg.input_tokens + msg.output_tokens} tokens
                  </div>
                )}
              </div>
            </div>
          ))}
          <div ref={messagesEndRef} />
        </div>

        {/* 输入框 */}
        <div className="flex gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && handleSend()}
            placeholder="输入消息..."
            className="flex-1 px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none text-sm"
            disabled={loading}
          />
          <button
            onClick={handleSend}
            disabled={loading || !input.trim()}
            className="px-6 py-3 bg-blue-600 text-white rounded-xl hover:bg-blue-700 disabled:opacity-50 transition-colors text-sm"
          >
            {loading ? "..." : "发送"}
          </button>
        </div>
      </div>
    </div>
  );
}
