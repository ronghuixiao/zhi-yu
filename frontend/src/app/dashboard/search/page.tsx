/**
 * 搜索页
 */

"use client";

import { useState } from "react";
import Link from "next/link";
import { searchApi } from "@/lib/api";
import type { Document } from "@/types";

export default function SearchPage() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Document[]>([]);
  const [loading, setLoading] = useState(false);
  const [searched, setSearched] = useState(false);

  const handleSearch = async () => {
    if (!query.trim()) return;
    setLoading(true);
    setSearched(true);
    try {
      const docs = await searchApi.search(query);
      setResults(docs);
    } catch {
      setResults([]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <h1 className="text-2xl font-bold text-gray-900 mb-6">🔍 搜索</h1>

      <div className="flex gap-2 mb-6">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && handleSearch()}
          placeholder="搜索文档标题和内容..."
          className="flex-1 max-w-lg px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none text-sm"
        />
        <button
          onClick={handleSearch}
          disabled={loading}
          className="px-6 py-3 bg-blue-600 text-white rounded-xl hover:bg-blue-700 disabled:opacity-50 transition-colors text-sm"
        >
          {loading ? "搜索中..." : "搜索"}
        </button>
      </div>

      {searched && results.length === 0 && !loading && (
        <div className="text-center py-12 text-gray-400">
          <p className="text-4xl mb-2">🔍</p>
          <p>没有找到相关文档</p>
        </div>
      )}

      <div className="space-y-3">
        {results.map((doc) => (
          <Link
            key={doc.id}
            href={`/dashboard/documents/${doc.id}`}
            className="block bg-white p-5 rounded-xl border border-gray-200 hover:border-blue-300 transition-all"
          >
            <h3 className="font-medium text-gray-900">{doc.title}</h3>
            <p className="text-sm text-gray-500 mt-1 line-clamp-2">
              {doc.summary || doc.content.slice(0, 150)}
            </p>
            <div className="flex items-center gap-3 mt-2 text-xs text-gray-400">
              <span>{doc.doc_type}</span>
              {doc.tags.length > 0 && <span>{doc.tags.join(", ")}</span>}
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
