# LifeTrail 部署指南（腾讯云）

## 一、服务器选购

### 推荐配置
| 项目 | 推荐 | 最低 |
|------|------|------|
| CPU | 2 核 | 2 核 |
| 内存 | 4 GB | 2 GB |
| 硬盘 | 50 GB SSD | 40 GB SSD |
| 带宽 | 5 Mbps | 3 Mbps |
| 系统 | Ubuntu 22.04 LTS | Ubuntu 22.04 LTS |

### 购买步骤
1. 登录 [腾讯云控制台](https://console.cloud.tencent.com/)
2. 搜索"轻量应用服务器"（比 ECS 便宜，个人项目够用）
3. 选择配置：
   - 地域：选离你最近的（如广州、上海）
   - 镜像：Ubuntu 22.04 LTS
   - 套餐：2核4G 约 ¥50-80/月
4. 购买后，记录**公网 IP** 和**root 密码**

---

## 二、服务器初始化

### 2.1 连接服务器
```bash
# Windows 用 PowerShell 或 Git Bash
ssh root@你的公网IP

# 输入密码（不会显示，输完回车就行）
```

### 2.2 安装 Docker
```bash
# 更新系统
apt update && apt upgrade -y

# 安装 Docker
curl -fsSL https://get.docker.com | sh

# 验证安装
docker --version

# 安装 Docker Compose（腾讯云的 Ubuntu 可能需要单独安装）
apt install docker-compose-plugin -y

# 验证
docker compose version
```

### 2.3 安装 Git
```bash
apt install git -y
```

---

## 三、部署项目

### 3.1 拉取代码
```bash
# 创建项目目录
mkdir -p /opt/lifetrail
cd /opt/lifetrail

# 如果代码在 GitHub 上：
git clone https://github.com/你的用户名/lifetrail.git .

# 如果代码在本地，用 scp 上传：
# 在本地执行：
# scp -r "d:/个人知识库/*" root@你的公网IP:/opt/lifetrail/
```

### 3.2 配置环境变量
```bash
# 复制环境变量模板
cp .env.example .env

# 编辑 .env 文件
nano .env
```

填写以下内容：
```env
# 数据库（用 Docker 内部地址，不用改）
DATABASE_URL=postgresql+asyncpg://lifetrail:lifetrail123@postgres:5432/lifetrail
DATABASE_URL_SYNC=postgresql://lifetrail:lifetrail123@postgres:5432/lifetrail

# Redis（用 Docker 内部地址）
REDIS_URL=redis://redis:6379/0

# JWT 密钥（必须改！用下面的命令生成）
SECRET_KEY=这里用openssl-rand-hex-32生成的随机字符串

# Claude API Key（必须）
ANTHROPIC_API_KEY=sk-ant-xxxxx你的key

# OpenAI API Key（可选，用于向量化）
OPENAI_API_KEY=sk-xxxxx你的key

# 生产环境
DEBUG=false
```

生成 SECRET_KEY：
```bash
openssl rand -hex 32
```

保存退出：`Ctrl + X` → `Y` → `Enter`

### 3.3 一键启动
```bash
cd /opt/lifetrail

# 构建并启动所有服务
docker compose up -d --build

# 查看运行状态
docker compose ps

# 查看日志（如果有问题）
docker compose logs -f
```

### 3.4 验证
```bash
# 检查后端是否正常
curl http://localhost:8000/

# 检查前端是否正常
curl http://localhost:3000/
```

---

## 四、域名与 HTTPS

### 4.1 购买域名
1. 在腾讯云搜索"域名注册"
2. 购买一个域名（如 `lifetrail.cn`，约 ¥30-60/年）
3. 在域名管理中，添加 A 记录：
   - 主机记录：`@`（根域名）→ 你的公网 IP
   - 主机记录：`www` → 你的公网 IP

### 4.2 配置 Nginx 反向代理
```bash
# 安装 Nginx
apt install nginx -y

# 创建配置文件
nano /etc/nginx/sites-available/lifetrail
```

写入以下内容：
```nginx
server {
    listen 80;
    server_name 你的域名.com www.你的域名.com;

    # 前端
    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    # 后端 API
    location /api/ {
        proxy_pass http://127.0.0.1:8000/api/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_buffering off;
    }

    # 后端 WebSocket（如果以后需要）
    location /ws/ {
        proxy_pass http://127.0.0.1:8000/ws/;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

启用配置：
```bash
ln -s /etc/nginx/sites-available/lifetrail /etc/nginx/sites-enabled/
rm /etc/nginx/sites-enabled/default  # 删除默认配置
nginx -t  # 测试配置是否正确
systemctl restart nginx
```

### 4.3 配置 HTTPS（免费 SSL 证书）
```bash
# 安装 Certbot
apt install certbot python3-certbot-nginx -y

# 申请证书（自动配置 Nginx）
certbot --nginx -d 你的域名.com -d www.你的域名.com

# 按提示输入邮箱，同意条款
# 证书会自动续期
```

完成后：
- `https://你的域名.com` → 前端
- `https://你的域名.com/api/docs` → API 文档

---

## 五、日常维护

### 查看日志
```bash
cd /opt/lifetrail
docker compose logs -f backend   # 后端日志
docker compose logs -f frontend  # 前端日志
docker compose logs -f postgres  # 数据库日志
```

### 重启服务
```bash
docker compose restart           # 重启所有
docker compose restart backend   # 只重启后端
```

### 更新代码
```bash
cd /opt/lifetrail
git pull                         # 拉取最新代码
docker compose up -d --build     # 重新构建并启动
```

### 数据库备份
```bash
# 备份
docker exec lifetrail-postgres pg_dump -U lifetrail lifetrail > backup_$(date +%Y%m%d).sql

# 恢复
cat backup_20260617.sql | docker exec -i lifetrail-postgres psql -U lifetrail lifetrail
```

### 查看资源使用
```bash
docker stats                     # 实时查看 CPU/内存使用
df -h                            # 查看磁盘使用
```

---

## 六、安全建议

1. **修改 SSH 端口**（默认 22 容易被扫描）
   ```bash
   nano /etc/ssh/sshd_config
   # 改 Port 22 为其他端口，如 Port 2222
   systemctl restart sshd
   ```

2. **配置防火墙**（腾讯云控制台 → 防火墙）
   - 开放：80（HTTP）、443（HTTPS）、22（SSH）
   - 关闭：8000、3000、5432、6379（这些通过 Nginx 代理，不需要直接暴露）

3. **定期更新系统**
   ```bash
   apt update && apt upgrade -y
   ```

4. **定期备份数据库**（可以用 crontab 自动化）
   ```bash
   crontab -e
   # 添加：每天凌晨 3 点备份
   0 3 * * * docker exec lifetrail-postgres pg_dump -U lifetrail lifetrail > /opt/lifetrail/backups/backup_$(date +\%Y\%m\%d).sql
   ```
