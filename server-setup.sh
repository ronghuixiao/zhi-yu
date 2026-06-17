#!/bin/bash
# ============================================================
# LifeTrail 服务器部署脚本（宝塔面板 + 原生 PostgreSQL/Redis）
# ============================================================
# 使用方法：
#   1. 把代码上传到服务器 /www/wwwroot/lifetrail/
#   2. cd /www/wwwroot/lifetrail/
#   3. chmod +x server-setup.sh
#   4. ./server-setup.sh
# ============================================================

set -e  # 遇到错误立即停止

echo "🚀 开始部署 LifeTrail..."

# --- 1. 检查 Python ---
echo "📦 检查 Python..."
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 未安装，请在宝塔面板安装 Python 项目管理器"
    exit 1
fi
PYTHON_VERSION=$(python3 --version)
echo "✅ $PYTHON_VERSION"

# --- 2. 检查 Node.js ---
echo "📦 检查 Node.js..."
if ! command -v node &> /dev/null; then
    echo "❌ Node.js 未安装，请在宝塔面板安装 Node.js 版本管理器"
    exit 1
fi
NODE_VERSION=$(node --version)
echo "✅ Node.js $NODE_VERSION"

# --- 3. 检查 PostgreSQL ---
echo "📦 检查 PostgreSQL 连接..."
if ! command -v psql &> /dev/null; then
    echo "⚠️  psql 命令不存在，尝试安装..."
    apt install -y postgresql-client || yum install -y postgresql
fi

# 测试数据库连接
PGPASSWORD=1234 psql -h 127.0.0.1 -U zhiyu -d zhiyu -c "SELECT 1;" > /dev/null 2>&1
if [ $? -eq 0 ]; then
    echo "✅ PostgreSQL 连接成功"
else
    echo "❌ PostgreSQL 连接失败，请检查："
    echo "   - 数据库 zhiyu 是否已创建"
    echo "   - 用户 zhiyu 密码是否为 1234"
    echo "   - PostgreSQL 是否在运行"
    exit 1
fi

# --- 4. 检查 Redis ---
echo "📦 检查 Redis 连接..."
if redis-cli -a 123321 ping 2>/dev/null | grep -q PONG; then
    echo "✅ Redis 连接成功"
else
    echo "❌ Redis 连接失败，请检查 Redis 是否在运行，密码是否为 123321"
    exit 1
fi

# --- 5. 创建 Python 虚拟环境 ---
echo "🐍 创建 Python 虚拟环境..."
cd /www/wwwroot/lifetrail/backend
python3 -m venv .venv
source .venv/bin/activate
echo "✅ 虚拟环境已激活"

# --- 6. 安装 Python 依赖 ---
echo "📦 安装 Python 依赖..."
pip install --upgrade pip
pip install -r requirements.txt
echo "✅ Python 依赖安装完成"

# --- 7. 构建前端 ---
echo "📦 构建前端..."
cd /www/wwwroot/lifetrail/frontend
npm install
npm run build
echo "✅ 前端构建完成"

# --- 8. 创建 .env（如果没有）---
cd /www/wwwroot/lifetrail
if [ ! -f .env ]; then
    echo "⚠️  .env 文件不存在，请手动创建："
    echo "   cp .env.example .env"
    echo "   nano .env"
    echo "   填入你的 API Key 和 SECRET_KEY"
    exit 1
fi

# --- 9. 创建上传目录 ---
mkdir -p backend/uploads

# --- 10. 启动后端（后台运行）---
echo "🚀 启动后端..."
cd /www/wwwroot/lifetrail/backend

# 杀掉旧进程
pkill -f "uvicorn app.main:app" || true
sleep 1

# 用 nohup 后台启动
nohup .venv/bin/uvicorn app.main:app \
    --host 0.0.0.0 \
    --port 8000 \
    --workers 2 \
    > /www/wwwroot/lifetrail/backend.log 2>&1 &

echo "✅ 后端已启动（端口 8000）"
echo "   日志: tail -f /www/wwwroot/lifetrail/backend.log"

# --- 11. 启动前端（后台运行）---
echo "🚀 启动前端..."
cd /www/wwwroot/lifetrail/frontend

# 杀掉旧进程
pkill -f "next start" || true
sleep 1

# 用 nohup 后台启动
nohup npx next start -p 3000 \
    > /www/wwwroot/lifetrail/frontend.log 2>&1 &

echo "✅ 前端已启动（端口 3000）"
echo "   日志: tail -f /www/wwwroot/lifetrail/frontend.log"

echo ""
echo "============================================================"
echo "🎉 部署完成！"
echo ""
echo "访问地址："
echo "  前端: http://你的服务器IP:3000"
echo "  后端 API: http://你的服务器IP:8000/docs"
echo ""
echo "宝塔面板配置："
echo "  1. 安全 → 防火墙 → 放行端口 3000 和 8000"
echo "  2. 网站 → 添加站点 → 绑定域名（可选）"
echo "  3. 用 Nginx 反向代理（推荐，见 DEPLOY.md）"
echo "============================================================"
