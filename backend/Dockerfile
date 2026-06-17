# ============================================================
# 后端 Dockerfile
# ============================================================
# Dockerfile 是什么？
# 它是一个"食谱"，告诉 Docker 怎么把你的代码打包成一个"容器镜像"
#
# 镜像 vs 容器：
# - 镜像（Image）= 菜谱（模板，不可变）
# - 容器（Container）= 菜（镜像的运行实例）
#
# 这个 Dockerfile 做了什么？
# 1. 基于 Python 3.12 镜像
# 2. 安装所有依赖
# 3. 复制代码
# 4. 启动服务
# ============================================================

# --- 第一步：选择基础镜像 ---
# python:3.12-slim 是 Python 官方的精简版镜像
# slim: 去掉了一些不常用的工具，体积更小（约 150MB vs 完整版 900MB）
FROM python:3.12-slim

# --- 第二步：设置工作目录 ---
# WORKDIR 相当于 cd /app
# 后面所有命令都在这个目录下执行
WORKDIR /app

# --- 第三步：安装系统依赖 ---
# 有些 Python 包需要编译，需要安装对应的系统库
# --no-install-recommends: 不安装推荐的额外包，保持镜像精简
# apt-get clean + rm: 清理安装缓存，减小镜像体积
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# --- 第四步：安装 Python 依赖 ---
# 先只复制 requirements.txt，利用 Docker 的层缓存
# 如果 requirements.txt 没变，这一层就不会重新执行（即使代码变了）
# 这大大加快了重新构建的速度
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# --no-cache-dir: 不缓存 pip 下载的包，减小镜像体积

# --- 第五步：复制代码 ---
# 把所有代码复制到容器中
# 这一步放在最后，因为代码经常变
# 代码变了只需要重新执行这一步，不需要重新安装依赖
COPY . .

# --- 第六步：创建上传目录 ---
RUN mkdir -p uploads

# --- 第七步：暴露端口 ---
# EXPOSE 只是声明容器使用哪个端口（文档作用）
# 实际的端口映射在 docker-compose.yml 中配置
EXPOSE 8000

# --- 第八步：启动命令 ---
# uvicorn 是 ASGI 服务器，用来运行 FastAPI 应用
# 参数解释：
#   app.main:app → app 目录下的 main.py 文件中的 app 变量
#   --host 0.0.0.0 → 监听所有网络接口（不只是 localhost）
#   --port 8000 → 监听端口 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
