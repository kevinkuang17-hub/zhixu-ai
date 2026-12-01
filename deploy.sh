#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "$0")"

say(){ printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
die(){ printf '\n\033[1;31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

if [[ $EUID -ne 0 ]]; then
  echo "请使用 root 执行：sudo bash deploy.sh [域名]"
  exit 1
fi

DOMAIN="${1:-}"
if ! command -v docker >/dev/null 2>&1; then
  say "安装 Docker"
  curl -fsSL https://get.docker.com | sh
fi
docker compose version >/dev/null 2>&1 || die "未检测到 Docker Compose 插件，请先安装 docker-compose-plugin"

mkdir -p data/instance data/media data/backups
chmod 700 data data/instance data/backups

if [[ ! -f .env ]]; then
  cp .env.example .env
  SECRET="$(python3 - <<'PY'
import secrets
print(secrets.token_urlsafe(64))
PY
)"
  sed -i "s#^LQ_SECRET_KEY=.*#LQ_SECRET_KEY=${SECRET}#" .env
  if [[ -n "$DOMAIN" ]]; then
    sed -i "s#^LQ_PUBLIC_URL=.*#LQ_PUBLIC_URL=https://${DOMAIN}#" .env
  else
    IP="$(curl -4 -fsS --max-time 5 https://api.ipify.org 2>/dev/null || hostname -I | awk '{print $1}')"
    sed -i "s#^LQ_PUBLIC_URL=.*#LQ_PUBLIC_URL=http://${IP}:5098#" .env
  fi
  chmod 600 .env
fi

if [[ -n "$DOMAIN" ]]; then
  if ! [[ "$DOMAIN" =~ ^[A-Za-z0-9.-]+\.[A-Za-z]{2,}$ ]]; then die "域名格式不正确：$DOMAIN"; fi
  echo "已设置域名：$DOMAIN。请确保 DNS A 记录已指向本 VPS。"
fi

say "构建并启动知序 AI（全新数据库，不导入 LockQuiz 旧数据）"
docker compose up -d --build --remove-orphans

say "等待服务健康检查"
for i in $(seq 1 90); do
  if curl -fsS http://127.0.0.1:5098/healthz >/dev/null 2>&1; then break; fi
  sleep 2
done
curl -fsS http://127.0.0.1:5098/healthz >/dev/null 2>&1 || {
  docker compose logs --tail=100
  die "服务未能启动，请检查上方日志"
}

printf '\n============================================\n'
printf '知序 AI 已启动\n'
if [[ -n "$DOMAIN" ]]; then
  printf '应用地址（配置反向代理及 HTTPS 后）：https://%s\n' "$DOMAIN"
else
  printf '应用地址：http://服务器公网IP:5098\n'
fi
printf '登录地址：/login\n'
printf '容器名称：zhixu-ai\n'
printf '数据库：全新 SQLite，持久化目录 data/instance/\n'
printf '============================================\n'
if [[ -f data/instance/初始管理员密码.txt ]]; then
  printf '\n首次管理员凭据：\n'
  cat data/instance/初始管理员密码.txt
  printf '\n请首次登录后立即修改密码，并删除服务器上的初始管理员密码文件。\n'
fi
printf '\n常用命令：\n'
printf '查看日志：docker compose logs -f --tail=200\n'
printf '重启服务：docker compose restart\n'
printf '更新代码：docker compose up -d --build\n'
printf '停止服务：docker compose down\n'
printf '健康检查：curl http://127.0.0.1:5098/healthz\n'
