#!/usr/bin/env bash
# 一键部署：在服务器的 Aiget 目录里执行  sudo bash deploy.sh
# 可以重复执行：已经做过的步骤会自动跳过。更新代码后也用它重新部署。
set -euo pipefail
cd "$(dirname "$0")"

green() { echo -e "\033[32m$*\033[0m"; }
red()   { echo -e "\033[31m$*\033[0m"; }

if [ "$(id -u)" != "0" ]; then
  red "请用 root 执行：sudo bash deploy.sh"; exit 1
fi

# 1. 安装 Docker
if ! command -v docker >/dev/null 2>&1 || ! docker compose version >/dev/null 2>&1; then
  green "[1/5] 安装 Docker…"
  apt-get update -y
  apt-get install -y docker.io docker-compose-v2 git openssl
else
  green "[1/5] Docker 已安装，跳过"
fi

# 2. 配置国内镜像加速
green "[2/5] 配置镜像加速…"
mkdir -p /etc/docker
cat > /etc/docker/daemon.json <<'EOF'
{
  "registry-mirrors": [
    "https://docker.1ms.run",
    "https://docker.m.daocloud.io",
    "https://docker.xuanyuan.me"
  ]
}
EOF
systemctl daemon-reload
systemctl enable docker >/dev/null 2>&1 || true
systemctl restart docker

# 3. 生成 .env（已有就保留，只补缺的项）
green "[3/5] 检查配置文件 .env…"
[ -f .env ] || cp .env.example .env
if grep -q '^DB_PASSWORD=请改' .env; then
  sed -i "s/^DB_PASSWORD=.*/DB_PASSWORD=$(openssl rand -hex 16)/" .env
fi
if grep -q '^JWT_SECRET=请改' .env || [ "${NEW_JWT:-0}" = "1" ]; then
  sed -i "s/^JWT_SECRET=.*/JWT_SECRET=$(openssl rand -hex 32)/" .env
fi
grep -q '^DOCKER_MIRROR=' .env || echo 'DOCKER_MIRROR=docker.1ms.run' >> .env
grep -q '^MCR_MIRROR=' .env || echo 'MCR_MIRROR=m.daocloud.io/mcr.microsoft.com' >> .env

# 4. 大模型 API Key（输入时不显示，也不会出现在屏幕上）
if grep -qE '^LLM_API_KEY=($|在这里)' .env; then
  green "[4/5] 填写大模型 API Key"
  echo "请粘贴大模型 API Key（DeepSeek / 通义千问等），输入时屏幕不显示，粘贴后按回车："
  read -rs KEY
  echo
  if [ -n "$KEY" ]; then
    KEY_ESC=$(printf '%s' "$KEY" | sed 's/[&/\]/\\&/g')
    sed -i "s/^LLM_API_KEY=.*/LLM_API_KEY=${KEY_ESC}/" .env
    green "API Key 已保存"
  else
    red "没有填写 API Key：系统能启动，但生成客户画像会失败。以后可再执行本脚本补填。"
  fi
else
  green "[4/5] API Key 已填写，跳过"
fi

# 5. 构建并启动
green "[5/5] 构建并启动（第一次 5–15 分钟）…"
docker compose up -d --build

echo
docker compose ps
echo
IP=$(curl -s --max-time 5 ifconfig.me || hostname -I | awk '{print $1}')
green "部署完成！浏览器打开：http://${IP}"
echo "测试模式登录验证码查看：docker compose logs backend | grep 验证码"
echo "看抖音任务日志：      docker compose logs -f worker"
