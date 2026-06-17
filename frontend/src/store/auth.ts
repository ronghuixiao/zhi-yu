/**
 * 认证状态管理（Zustand）
 *
 * === Zustand 是什么？ ===
 * 一个轻量级的状态管理库。
 * "状态"就是多个组件共享的数据（比如当前登录的用户）。
 *
 * 为什么不用 React 的 useState？
 * useState 只在一个组件内共享。
 * Zustand 可以在任何组件中访问同一个状态。
 *
 * 比如：
 * - 侧边栏需要显示用户名
 * - 设置页面需要修改用户信息
 * - 退出登录需要清除用户数据
 * 这些组件都能访问同一个 authStore。
 *
 * === 用法 ===
 * const { user, login, logout } = useAuthStore();
 */

import { create } from "zustand";
import type { User, TokenResponse } from "@/types";
import { authApi } from "@/lib/api";

/** 认证状态的类型定义 */
interface AuthState {
  /** 当前用户（null 表示未登录） */
  user: User | null;
  /** JWT Token */
  token: string | null;
  /** 是否正在加载 */
  loading: boolean;

  /** 登录 */
  login: (username: string, password: string) => Promise<void>;
  /** 注册 */
  register: (username: string, email: string, password: string) => Promise<void>;
  /** 退出登录 */
  logout: () => void;
  /** 从 localStorage 恢复登录状态 */
  restore: () => void;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  token: null,
  loading: false,

  login: async (username, password) => {
    set({ loading: true });
    try {
      const result = await authApi.login({ username, password });
      // 保存到 localStorage（浏览器本地存储，关闭浏览器后还在）
      localStorage.setItem("token", result.access_token);
      localStorage.setItem("user", JSON.stringify(result.user));
      set({ user: result.user, token: result.access_token, loading: false });
    } catch (error) {
      set({ loading: false });
      throw error;
    }
  },

  register: async (username, email, password) => {
    set({ loading: true });
    try {
      const result = await authApi.register({ username, email, password });
      localStorage.setItem("token", result.access_token);
      localStorage.setItem("user", JSON.stringify(result.user));
      set({ user: result.user, token: result.access_token, loading: false });
    } catch (error) {
      set({ loading: false });
      throw error;
    }
  },

  logout: () => {
    localStorage.removeItem("token");
    localStorage.removeItem("user");
    set({ user: null, token: null });
  },

  restore: () => {
    const token = localStorage.getItem("token");
    const userStr = localStorage.getItem("user");
    if (token && userStr) {
      try {
        const user = JSON.parse(userStr);
        set({ user, token });
      } catch {
        localStorage.removeItem("token");
        localStorage.removeItem("user");
      }
    }
  },
}));
