# ============================================================
# 前端 Dockerfile
# ============================================================
# 多阶段构建：
# 1. 构建阶段：安装依赖、编译代码
# 2. 运行阶段：只包含编译后的文件，体积小
# ============================================================

# --- 构建阶段 ---
FROM node:20-alpine AS builder
WORKDIR /app
COPY package.json package-lock.json* ./
RUN npm install
COPY . .
RUN npm run build

# --- 运行阶段 ---
FROM node:20-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
COPY --from=builder /app/public ./public

EXPOSE 3000
CMD ["node", "server.js"]
