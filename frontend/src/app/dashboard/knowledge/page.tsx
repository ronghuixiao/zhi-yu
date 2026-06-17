/**
 * 知识库浏览页 — 像笔记本一样的阅读体验
 *
 * 左侧：文档树（按分类/时间组织）
 * 右侧：文档内容（Markdown 渲染）
 *
 * 不需要 AI，就是纯粹的阅读和浏览。
 */

"use client";

import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import { documentsApi, categoriesApi } from "@/lib/api";
import type { Document } from "@/types";

export default function KnowledgePage() {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [categories, setCategories] = useState<{ path: string; count: number }[]>([]);
  const [selectedDoc, setSelectedDoc] = useState<Document | null>(null);
  const [filterCategory, setFilterCategory] = useState<string | null>(null);
  const [filterType, setFilterType] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState("");

  // 加载数据
  useEffect(() => {
    documentsApi.list({ page_size: 100 }).then((res) => {
      setDocuments(res.items);
      if (res.items.length > 0 && !selectedDoc) {
        setSelectedDoc(res.items[0]);
      }
    }).catch(() => {});

    categoriesApi.list().then((res) => {
      setCategories(res.map((c) => ({ path: c.path, count: c.document_count })));
    }).catch(() => {});
  }, []);

  // 过滤文档
  const filteredDocs = documents.filter((doc) => {
    if (filterCategory && doc.category !== filterCategory) return false;
    if (filterType && doc.doc_type !== filterType) return false;
    if (searchQuery) {
      const q = searchQuery.toLowerCase();
      if (!doc.title.toLowerCase().includes(q) && !doc.content.toLowerCase().includes(q)) {
        return false;
      }
    }
    return true;
  });

  // 按分类分组
  const grouped = filteredDocs.reduce((acc, doc) => {
    const cat = doc.category || "未分类";
    if (!acc[cat]) acc[cat] = [];
    acc[cat].push(doc);
    return acc;
  }, {} as Record<string, Document[]>);

  const docTypeIcons: Record<string, string> = {
    note: "📝", article: "📄", bookmark: "🔗", idea: "💡", log: "📋",
  };

  return (
    <div className="flex h-[calc(100vh-8rem)]">
      {/* 左侧：文档树 */}
      <div className="w-72 border-r border-gray-200 flex flex-col shrink-0">
        {/* 搜索 */}
        <div className="p-3 border-b border-gray-100">
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="🔍 搜索笔记..."
            className="w-full px-3 py-2 bg-gray-50 border border-gray-200 rounded-lg text-sm outline-none focus:ring-2 focus:ring-blue-500"
          />
        </div>

        {/* 类型过滤 */}
        <div className="flex gap-1 p-2 border-b border-gray-100 flex-wrap">
          {[null, "note", "article", "idea", "bookmark", "log"].map((type) => (
            <button
              key={type || "all"}
              onClick={() => setFilterType(type)}
              className={`px-2 py-1 rounded text-xs ${
                filterType === type ? "bg-blue-100 text-blue-700" : "text-gray-500 hover:bg-gray-100"
              }`}
            >
              {type ? `${docTypeIcons[type]} ${type}` : "全部"}
            </button>
          ))}
        </div>

        {/* 文档树 */}
        <div className="flex-1 overflow-auto p-2">
          {Object.entries(grouped).map(([category, docs]) => (
            <div key={category} className="mb-3">
              <button
                onClick={() => setFilterCategory(filterCategory === category ? null : category)}
                className="flex items-center gap-1 w-full text-left px-2 py-1.5 text-xs font-medium text-gray-500 hover:text-gray-700 hover:bg-gray-50 rounded"
              >
                <span>{filterCategory === category ? "📂" : "📁"}</span>
                <span className="flex-1">{category}</span>
                <span className="text-gray-400">{docs.length}</span>
              </button>
              <div className="ml-3 space-y-0.5">
                {docs.map((doc) => (
                  <button
                    key={doc.id}
                    onClick={() => setSelectedDoc(doc)}
                    className={`w-full text-left px-2 py-1.5 rounded text-sm transition-colors ${
                      selectedDoc?.id === doc.id
                        ? "bg-blue-50 text-blue-700 font-medium"
                        : "text-gray-700 hover:bg-gray-50"
                    }`}
                  >
                    <span className="mr-1">{docTypeIcons[doc.doc_type] || "📝"}</span>
                    {doc.title}
                  </button>
                ))}
              </div>
            </div>
          ))}

          {filteredDocs.length === 0 && (
            <div className="text-center py-8 text-gray-400 text-sm">
              <p>📭 没有找到笔记</p>
            </div>
          )}
        </div>

        {/* 统计 */}
        <div className="p-3 border-t border-gray-100 text-xs text-gray-400">
          共 {documents.length} 篇笔记 · {categories.length} 个分类
        </div>
      </div>

      {/* 右侧：文档内容 */}
      <div className="flex-1 overflow-auto">
        {selectedDoc ? (
          <div className="max-w-3xl mx-auto p-8">
            {/* 文档头 */}
            <div className="mb-6">
              <div className="flex items-center gap-2 mb-2">
                <span className="text-lg">{docTypeIcons[selectedDoc.doc_type] || "📝"}</span>
                <span className="text-xs bg-gray-100 text-gray-500 px-2 py-0.5 rounded">
                  {selectedDoc.doc_type}
                </span>
                {selectedDoc.category && selectedDoc.category !== "未分类" && (
                  <span className="text-xs bg-blue-50 text-blue-600 px-2 py-0.5 rounded">
                    {selectedDoc.category}
                  </span>
                )}
              </div>
              <h1 className="text-2xl font-bold text-gray-900">{selectedDoc.title}</h1>
              <div className="flex items-center gap-4 mt-2 text-xs text-gray-400">
                <span>创建：{new Date(selectedDoc.created_at).toLocaleDateString("zh-CN")}</span>
                <span>更新：{new Date(selectedDoc.updated_at).toLocaleDateString("zh-CN")}</span>
                <span>👁 {selectedDoc.view_count}</span>
              </div>
              {selectedDoc.tags.length > 0 && (
                <div className="flex gap-1.5 mt-3">
                  {selectedDoc.tags.map((tag) => (
                    <span key={tag} className="text-xs bg-gray-100 text-gray-600 px-2 py-0.5 rounded">
                      #{tag}
                    </span>
                  ))}
                </div>
              )}
            </div>

            {/* 分割线 */}
            <hr className="border-gray-200 mb-6" />

            {/* Markdown 内容 */}
            <article className="prose prose-sm max-w-none prose-headings:text-gray-900 prose-p:text-gray-700 prose-code:bg-gray-100 prose-code:px-1 prose-code:py-0.5 prose-code:rounded prose-pre:bg-gray-900 prose-pre:text-gray-100 prose-a:text-blue-600 prose-blockquote:border-blue-300 prose-blockquote:text-gray-600">
              <ReactMarkdown>{selectedDoc.content}</ReactMarkdown>
            </article>
          </div>
        ) : (
          <div className="flex items-center justify-center h-full text-gray-400">
            <div className="text-center">
              <p className="text-5xl mb-4">📚</p>
              <p className="text-lg">选择左侧笔记开始阅读</p>
              <p className="text-sm mt-1">或者创建你的第一篇笔记</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
