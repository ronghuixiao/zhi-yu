/**
 * Tailwind CSS 配置
 *
 * Tailwind 是什么？
 * 一个 CSS 框架，用类名直接写样式，不用写 CSS 文件。
 * 比如：<div className="text-white bg-blue-500 p-4 rounded-lg">
 * 等于写了：color: white; background: blue; padding: 1rem; border-radius: 0.5rem;
 *
 * 为什么用 Tailwind？
 * 1. 不用在 CSS 文件和 HTML 文件之间来回跳
 * 2. 响应式简单：md:text-lg 表示中等屏幕以上字体变大
 * 3. 暗色模式简单：dark:bg-gray-900
 */

import type { Config } from "tailwindcss";

const config: Config = {
  // 告诉 Tailwind 扫描哪些文件中的类名
  content: [
    "./src/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {},
  },
  plugins: [],
};

export default config;
