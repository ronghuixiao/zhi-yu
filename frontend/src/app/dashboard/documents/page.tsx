/**
 * 文档列表页
 */

"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { documentsApi } from "@/lib/api";
import type { Document } from "@/types";

export default function DocumentsPage() {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");

  const loadDocs = async (p: number, q?: string) => {
    try {
      const res = await documentsApi.list({ page: p, page_size: 20, search: q || undefined });
      setDocuments(res.items);
      setTotal(res.total);
    } catch {}
  };

  useEffect(() => {
    loadDocs(page, search);
  }, [page]);

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold text-gray-900">📝 文档</h1>
        <Link
          href="/dashboard/documents/new"
          className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors text-sm"
        >
          + 新建文档
        </Link>
      </div>

      {/* 搜索 */}
      <div className="mb-4">
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && loadDocs(1, search)}
          placeholder="搜索文档..."
          className="w-full max-w-md px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none text-sm"
        />
      </div>

      {/* 文档列表 */}
      {documents.length === 0 ? (
        <div className="text-center py-12 text-gray-400">
          <p className="text-4xl mb-2">📄</p>
          <p>还没有文档</p>
          <Link href="/dashboard/documents/new" className="text-blue-600 hover:underline text-sm mt-2 inline-block">
            创建第一篇文档
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {documents.map((doc) => (
            <Link
              key={doc.id}
              href={`/dashboard/documents/${doc.id}`}
              className="block bg-white p-5 rounded-xl border border-gray-200 hover:border-blue-300 hover:shadow-sm transition-all"
            >
              <div className="flex items-start justify-between">
                <div>
                  <h3 className="font-medium text-gray-900">{doc.title}</h3>
                  <p className="text-sm text-gray-500 mt-1 line-clamp-2">
                    {doc.summary || doc.content.slice(0, 100)}
                  </p>
                </div>
                <span className="text-xs bg-gray-100 text-gray-500 px-2 py-1 rounded shrink-0 ml-4">
                  {doc.doc_type}
                </span>
              </div>
              <div className="flex items-center gap-4 mt-3 text-xs text-gray-400">
                <span>{new Date(doc.updated_at).toLocaleDateString("zh-CN")}</span>
                {doc.tags.length > 0 && (
                  <span>{doc.tags.join(", ")}</span>
                )}
                <span>👁 {doc.view_count}</span>
              </div>
            </Link>
          ))}
        </div>
      )}

      {/* 分页 */}
      {total > 20 && (
        <div className="flex justify-center gap-2 mt-6">
          <button
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            disabled={page === 1}
            className="px-3 py-1 border rounded disabled:opacity-50"
          >
            上一页
          </button>
          <span className="px-3 py-1 text-sm text-gray-500">
            第 {page} 页 / 共 {Math.ceil(total / 20)} 页
          </span>
          <button
            onClick={() => setPage((p) => p + 1)}
            disabled={page * 20 >= total}
            className="px-3 py-1 border rounded disabled:opacity-50"
          >
            下一页
          </button>
        </div>
      )}
    </div>
  );
}
