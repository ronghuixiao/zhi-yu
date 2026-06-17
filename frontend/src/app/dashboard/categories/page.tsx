/**
 * 分类浏览页
 *
 * 像浏览网页一样浏览自己的知识库。
 * 按分类组织文档，点击分类查看该分类下的所有文档。
 */

"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { documentsApi } from "@/lib/api";
import type { Document } from "@/types";

interface Category {
  path: string;
  document_count: number;
  description: string | null;
}

export default function CategoriesPage() {
  const [categories, setCategories] = useState<Category[]>([]);
  const [selectedCategory, setSelectedCategory] = useState<string | null>(null);
  const [documents, setDocuments] = useState<Document[]>([]);

  useEffect(() => {
    fetch("/api/v1/categories/", {
      headers: { Authorization: `Bearer ${localStorage.getItem("token")}` },
    })
      .then((r) => r.json())
      .then(setCategories)
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (selectedCategory) {
      fetch(`/api/v1/categories/${encodeURIComponent(selectedCategory)}/documents`, {
        headers: { Authorization: `Bearer ${localStorage.getItem("token")}` },
      })
        .then((r) => r.json())
        .then(setDocuments)
        .catch(() => {});
    }
  }, [selectedCategory]);

  // 构建分类树
  const categoryTree = categories.reduce((acc, cat) => {
    const parts = cat.path.split("/");
    let current = acc;
    for (let i = 0; i < parts.length; i++) {
      const part = parts[i];
      if (!current[part]) {
        current[part] = { children: {}, count: 0, fullPath: parts.slice(0, i + 1).join("/") };
      }
      if (i === parts.length - 1) {
        current[part].count = cat.document_count;
      }
      current = current[part].children;
    }
    return acc;
  }, {} as any);

  const renderTree = (tree: any, depth = 0) => {
    return Object.entries(tree).map(([name, node]: [string, any]) => (
      <div key={node.fullPath} style={{ paddingLeft: `${depth * 16}px` }}>
        <button
          onClick={() => setSelectedCategory(node.fullPath)}
          className={`w-full text-left px-3 py-2 rounded-lg text-sm transition-colors ${
            selectedCategory === node.fullPath
              ? "bg-blue-50 text-blue-700 font-medium"
              : "text-gray-600 hover:bg-gray-50"
          }`}
        >
          📁 {name}
          <span className="text-xs text-gray-400 ml-2">({node.count})</span>
        </button>
        {node.children && Object.keys(node.children).length > 0 && renderTree(node.children, depth + 1)}
      </div>
    ));
  };

  return (
    <div>
      <h1 className="text-2xl font-bold text-gray-900 mb-6">📂 分类浏览</h1>

      <div className="flex gap-6">
        {/* 左侧：分类树 */}
        <div className="w-64 shrink-0">
          <div className="bg-white rounded-xl border border-gray-200 p-4">
            <h2 className="text-sm font-medium text-gray-500 mb-3">所有分类</h2>
            {categories.length === 0 ? (
              <p className="text-sm text-gray-400">暂无分类</p>
            ) : (
              renderTree(categoryTree)
            )}
          </div>
        </div>

        {/* 右侧：文档列表 */}
        <div className="flex-1">
          {selectedCategory ? (
            <>
              <h2 className="text-lg font-semibold text-gray-900 mb-4">
                📁 {selectedCategory}
              </h2>
              {documents.length === 0 ? (
                <p className="text-gray-400">该分类下暂无文档</p>
              ) : (
                <div className="space-y-3">
                  {documents.map((doc) => (
                    <Link
                      key={doc.id}
                      href={`/dashboard/documents/${doc.id}`}
                      className="block bg-white p-5 rounded-xl border border-gray-200 hover:border-blue-300 transition-all"
                    >
                      <h3 className="font-medium text-gray-900">{doc.title}</h3>
                      <p className="text-sm text-gray-500 mt-1 line-clamp-2">
                        {doc.summary || doc.content.slice(0, 100)}
                      </p>
                      <div className="flex items-center gap-3 mt-2 text-xs text-gray-400">
                        <span>{doc.doc_type}</span>
                        {doc.tags.length > 0 && <span>{doc.tags.join(", ")}</span>}
                      </div>
                    </Link>
                  ))}
                </div>
              )}
            </>
          ) : (
            <div className="flex items-center justify-center h-64 text-gray-400">
              <div className="text-center">
                <p className="text-4xl mb-2">📂</p>
                <p>选择左侧分类查看文档</p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
