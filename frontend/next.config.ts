/**
 * Next.js 配置文件
 *
 * 这个文件配置 Next.js 的行为。
 * 我们只配置了一个关键项：API 代理。
 *
 * 什么是 API 代理？
 * 前端运行在 localhost:3000，后端在 localhost:8000
 * 直接从前端调用后端会遇到 CORS 问题
 * 代理让前端通过自己的端口（3000）转发请求到后端（8000）
 * 这样浏览器认为是同一个源，不会触发 CORS
 */

import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // API 代理：把 /api/* 的请求转发到后端
  async rewrites() {
    return [
      {
        source: "/api/:path*",           // 前端请求 /api/xxx
        destination: "http://localhost:8000/api/:path*",  // 转发到后端
      },
    ];
  },
};

export default nextConfig;
