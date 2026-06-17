/**
 * TypeScript 类型定义
 *
 * === 为什么要定义类型？ ===
 * TypeScript 是 JavaScript 的"带类型版本"
 * 定义类型的好处：
 * 1. 编译时就能发现错误（不用运行才发现）
 * 2. IDE 自动补全（输入 user. 会提示 id, username 等字段）
 * 3. 代码即文档（看类型就知道数据结构）
 *
 * 这些类型和后端的 Schema 一一对应
 */

/** 用户信息 */
export interface User {
  id: string;
  username: string;
  email: string;
  agent_name: string | null;
  agent_personality: string | null;
  created_at: string;
}

/** 登录/注册响应 */
export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

/** 文档 */
export interface Document {
  id: string;
  user_id: string;
  title: string;
  content: string;
  doc_type: string;
  category: string;
  tags: string[];
  is_public: boolean;
  summary: string | null;
  view_count: number;
  created_at: string;
  updated_at: string;
}

/** 文档列表响应（分页） */
export interface DocumentListResponse {
  items: Document[];
  total: number;
  page: number;
  page_size: number;
}

/** 对话 */
export interface Conversation {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

/** 消息 */
export interface Message {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  model_used: string | null;
  input_tokens: number;
  output_tokens: number;
  created_at: string;
}

/** AI 对话响应 */
export interface ChatResponse {
  content: string;
  conversation_id: string;
  model: string;
  input_tokens: number;
  output_tokens: number;
}
