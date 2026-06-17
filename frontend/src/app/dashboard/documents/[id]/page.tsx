/**
 * 文档详情/编辑页
 */

"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { documentsApi } from "@/lib/api";
import type { Document } from "@/types";

export default function DocumentDetailPage() {
  const params = useParams();
  const router = useRouter();
  const docId = params.id as string;

  const [doc, setDoc] = useState<Document | null>(null);
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [tags, setTags] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    documentsApi.get(docId).then((d) => {
      setDoc(d);
      setTitle(d.title);
      setContent(d.content);
      setTags(d.tags.join(", "));
    }).catch(() => router.push("/dashboard/documents"));
  }, [docId]);

  const handleSave = async () => {
    setSaving(true);
    try {
      const updated = await documentsApi.update(docId, {
        title,
        content,
        tags: tags.split(",").map((t) => t.trim()).filter(Boolean),
      });
      setDoc(updated);
      setEditing(false);
    } catch (err: any) {
      alert(err.message || "保存失败");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!confirm("确定删除这篇文档吗？")) return;
    try {
      await documentsApi.delete(docId);
      router.push("/dashboard/documents");
    } catch (err: any) {
      alert(err.message || "删除失败");
    }
  };

  if (!doc) return <div className="text-gray-400">加载中...</div>;

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-3">
          <button onClick={() => router.back()} className="text-gray-400 hover:text-gray-600">
            ← 返回
          </button>
          <span className="text-xs bg-gray-100 text-gray-500 px-2 py-1 rounded">{doc.doc_type}</span>
        </div>
        <div className="flex gap-2">
          {editing ? (
            <>
              <button onClick={() => setEditing(false)} className="px-4 py-2 border rounded-lg text-sm">
                取消
              </button>
              <button onClick={handleSave} disabled={saving} className="px-4 py-2 bg-blue-600 text-white rounded-lg text-sm">
                {saving ? "保存中..." : "保存"}
              </button>
            </>
          ) : (
            <>
              <button onClick={() => setEditing(true)} className="px-4 py-2 border rounded-lg text-sm">
                编辑
              </button>
              <button onClick={handleDelete} className="px-4 py-2 border border-red-300 text-red-600 rounded-lg text-sm">
                删除
              </button>
            </>
          )}
        </div>
      </div>

      <div className="bg-white rounded-xl border border-gray-200 p-6">
        {editing ? (
          <>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full text-xl font-medium border-none outline-none mb-4"
            />
            <input
              type="text"
              value={tags}
              onChange={(e) => setTags(e.target.value)}
              placeholder="标签（逗号分隔）"
              className="w-full px-3 py-1.5 border border-gray-300 rounded-lg text-sm outline-none mb-4"
            />
            <textarea
              value={content}
              onChange={(e) => setContent(e.target.value)}
              className="w-full min-h-[400px] border-none outline-none resize-none text-sm leading-relaxed"
            />
          </>
        ) : (
          <>
            <h1 className="text-2xl font-bold text-gray-900 mb-2">{doc.title}</h1>
            <div className="flex items-center gap-3 text-xs text-gray-400 mb-6">
              <span>创建于 {new Date(doc.created_at).toLocaleString("zh-CN")}</span>
              <span>更新于 {new Date(doc.updated_at).toLocaleString("zh-CN")}</span>
              <span>👁 {doc.view_count}</span>
            </div>
            {doc.tags.length > 0 && (
              <div className="flex gap-2 mb-4">
                {doc.tags.map((tag) => (
                  <span key={tag} className="text-xs bg-blue-50 text-blue-600 px-2 py-1 rounded">
                    {tag}
                  </span>
                ))}
              </div>
            )}
            <div className="prose prose-sm max-w-none">
              <div className="whitespace-pre-wrap text-sm text-gray-700 leading-relaxed">
                {doc.content}
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
