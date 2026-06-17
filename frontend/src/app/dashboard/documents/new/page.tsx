/**
 * 新建文档页
 */

"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { documentsApi } from "@/lib/api";

export default function NewDocumentPage() {
  const router = useRouter();
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [docType, setDocType] = useState("note");
  const [tags, setTags] = useState("");
  const [saving, setSaving] = useState(false);

  const handleSave = async () => {
    if (!title.trim()) return;
    setSaving(true);
    try {
      const doc = await documentsApi.create({
        title,
        content,
        doc_type: docType,
        tags: tags.split(",").map((t) => t.trim()).filter(Boolean),
      });
      router.push(`/dashboard/documents/${doc.id}`);
    } catch (err: any) {
      alert(err.message || "保存失败");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold text-gray-900">📝 新建文档</h1>
        <button
          onClick={handleSave}
          disabled={saving || !title.trim()}
          className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 transition-colors text-sm"
        >
          {saving ? "保存中..." : "保存"}
        </button>
      </div>

      <div className="bg-white rounded-xl border border-gray-200 p-6">
        {/* 标题 */}
        <input
          type="text"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="文档标题"
          className="w-full text-xl font-medium border-none outline-none mb-4"
        />

        {/* 类型和标签 */}
        <div className="flex gap-4 mb-4">
          <select
            value={docType}
            onChange={(e) => setDocType(e.target.value)}
            className="px-3 py-1.5 border border-gray-300 rounded-lg text-sm outline-none"
          >
            <option value="note">📝 笔记</option>
            <option value="article">📄 文章</option>
            <option value="bookmark">🔗 书签</option>
            <option value="idea">💡 灵感</option>
            <option value="log">📋 日志</option>
          </select>
          <input
            type="text"
            value={tags}
            onChange={(e) => setTags(e.target.value)}
            placeholder="标签（逗号分隔）"
            className="flex-1 px-3 py-1.5 border border-gray-300 rounded-lg text-sm outline-none"
          />
        </div>

        {/* 内容 */}
        <textarea
          value={content}
          onChange={(e) => setContent(e.target.value)}
          placeholder="开始写作...（支持 Markdown）"
          className="w-full min-h-[400px] border-none outline-none resize-none text-sm leading-relaxed"
        />
      </div>
    </div>
  );
}
