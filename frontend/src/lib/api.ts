/**
 * API 客户端封装
 *
 * === 这个文件做什么？ ===
 * 封装所有和后端 API 的交互。
 * 前端页面只需要调用这些方法，不用关心 HTTP 请求的细节。
 *
 * === 为什么要封装？ ===
 * 1. 统一管理 API 地址（改一处就行）
 * 2. 统一添加 Token（不用每个请求都手动加）
 * 3. 统一处理错误（Token 过期自动跳转登录）
 * 4. 类型安全（TypeScript 知道返回什么数据）
 */

import type {
  TokenResponse,
  User,
  Document,
  DocumentListResponse,
  Conversation,
  Message,
  ChatResponse,
} from "@/types";

// API 基础地址
// 通过 Next.js 的 rewrites 代理，我们用相对路径 /api 就行
const BASE_URL = "/api/v1";

/**
 * 通用请求函数
 *
 * 自动处理：
 * 1. 添加 Authorization 请求头（带 Token）
 * 2. JSON 序列化请求体
 * 3. 错误处理（401 跳转登录）
 */
async function request<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  // 从 localStorage 取 Token
  const token = typeof window !== "undefined" ? localStorage.getItem("token") : null;

  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };

  // 如果有 Token，加到请求头
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(`${BASE_URL}${path}`, {
    ...options,
    headers,
  });

  // 401 = Token 无效或过期，跳转登录页
  if (response.status === 401) {
    if (typeof window !== "undefined") {
      localStorage.removeItem("token");
      localStorage.removeItem("user");
      window.location.href = "/login";
    }
    throw new Error("未登录或登录已过期");
  }

  // 204 = 删除成功，没有响应体
  if (response.status === 204) {
    return null as T;
  }

  // 其他错误
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: "请求失败" }));
    throw new Error(error.detail || "请求失败");
  }

  return response.json();
}

// ==================== 认证 API ====================

export const authApi = {
  /** 注册 */
  register(data: { username: string; email: string; password: string }) {
    return request<TokenResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  /** 登录 */
  login(data: { username: string; password: string }) {
    return request<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  /** 获取当前用户信息 */
  getMe() {
    return request<User>("/auth/me");
  },
};

// ==================== 文档 API ====================

export const documentsApi = {
  /** 文档列表 */
  list(params?: {
    page?: number;
    page_size?: number;
    doc_type?: string;
    tag?: string;
    search?: string;
  }) {
    const searchParams = new URLSearchParams();
    if (params?.page) searchParams.set("page", String(params.page));
    if (params?.page_size) searchParams.set("page_size", String(params.page_size));
    if (params?.doc_type) searchParams.set("doc_type", params.doc_type);
    if (params?.tag) searchParams.set("tag", params.tag);
    if (params?.search) searchParams.set("search", params.search);

    const query = searchParams.toString();
    return request<DocumentListResponse>(`/documents/${query ? `?${query}` : ""}`);
  },

  /** 获取文档详情 */
  get(id: string) {
    return request<Document>(`/documents/${id}`);
  },

  /** 创建文档 */
  create(data: {
    title: string;
    content?: string;
    doc_type?: string;
    tags?: string[];
    is_public?: boolean;
  }) {
    return request<Document>("/documents/", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  /** 更新文档 */
  update(id: string, data: Partial<{ title: string; content: string; doc_type: string; tags: string[]; is_public: boolean }>) {
    return request<Document>(`/documents/${id}`, {
      method: "PUT",
      body: JSON.stringify(data),
    });
  },

  /** 删除文档 */
  delete(id: string) {
    return request<null>(`/documents/${id}`, {
      method: "DELETE",
    });
  },
};

// ==================== 搜索 API ====================

export const searchApi = {
  /** 搜索文档 */
  search(query: string, limit?: number) {
    const params = new URLSearchParams({ q: query });
    if (limit) params.set("limit", String(limit));
    return request<Document[]>(`/search/?${params.toString()}`);
  },
};

// ==================== 对话 API ====================

export const chatApi = {
  /** 发送消息（普通） */
  send(message: string, conversationId?: string) {
    return request<ChatResponse>("/chat/", {
      method: "POST",
      body: JSON.stringify({
        message,
        conversation_id: conversationId,
      }),
    });
  },

  /** 对话列表 */
  conversations() {
    return request<Conversation[]>("/chat/conversations");
  },

  /** 对话消息历史 */
  messages(conversationId: string) {
    return request<Message[]>(`/chat/conversations/${conversationId}/messages`);
  },
};

// ==================== 分类 API ====================

export const categoriesApi = {
  /** 获取所有分类 */
  list() {
    return request<{ path: string; document_count: number; description: string | null }[]>(
      "/categories/"
    );
  },

  /** 获取分类下的文档 */
  documents(categoryPath: string) {
    return request<Document[]>(`/categories/${encodeURIComponent(categoryPath)}/documents`);
  },
};

// ==================== 测验 API ====================

export const quizApi = {
  /** 生成测验题 */
  generate(category?: string, count?: number) {
    const params = new URLSearchParams();
    if (category) params.set("category", category);
    if (count) params.set("count", String(count));
    return request<{
      question: string;
      reference_answer: string;
      source_doc_id: string | null;
      source_doc_title: string | null;
    }[]>(`/quiz/generate?${params.toString()}`);
  },

  /** 评判答案 */
  grade(question: string, referenceAnswer: string, userAnswer: string) {
    return request<{
      score: number;
      feedback: string;
      correct_points: string[];
      missing_points: string[];
    }>("/quiz/grade", {
      method: "POST",
      body: JSON.stringify({
        question,
        reference_answer: referenceAnswer,
        user_answer: userAnswer,
      }),
    });
  },
};

// ==================== 日志 API ====================

export const logsApi = {
  /** 获取工具调用日志 */
  list(params?: { conversation_id?: string; tool_name?: string; limit?: number }) {
    const searchParams = new URLSearchParams();
    if (params?.conversation_id) searchParams.set("conversation_id", params.conversation_id);
    if (params?.tool_name) searchParams.set("tool_name", params.tool_name);
    if (params?.limit) searchParams.set("limit", String(params.limit));
    return request<any[]>(`/logs/?${searchParams.toString()}`);
  },

  /** 获取统计 */
  stats() {
    return request<Record<string, { count: number; avg_duration_ms: number; total_tokens: number }>>(
      "/logs/stats"
    );
  },
};
