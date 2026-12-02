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

mkdir -p data/instance data/media data/backups static/updates static/downloads
chmod 700 data data/instance data/backups
if [[ ! -f .env ]]; then cp .env.example .env; fi

if [[ -n "$DOMAIN" ]]; then
  [[ "$DOMAIN" =~ ^[A-Za-z0-9.-]+\.[A-Za-z]{2,}$ ]] || die "域名格式不正确：$DOMAIN"
  python3 - "$DOMAIN" <<'PY'
import sys
p = ".env"
lines = open(p, encoding="utf-8").read().splitlines()
values = {"LQ_PUBLIC_URL": "https://" + sys.argv[1], "WEB_BIND": "127.0.0.1", "WEB_PORT": "5101", "LQ_COOKIE_SECURE": "1"}
for key, value in values.items():
    prefix = key + "="
    found = False
    for i, line in enumerate(lines):
        if line.startswith(prefix):
            lines[i] = prefix + value
            found = True
            break
    if not found:
        lines.append(prefix + value)
open(p, "w", encoding="utf-8").write("\n".join(lines) + "\n")
PY
  echo "已设置域名：$DOMAIN。请确保 DNS A 记录已指向本 VPS。"
fi

say "安全生成 MySQL 8 凭据"
bash ops/prepare-mysql.sh .env
chmod 600 .env
set -a
# shellcheck disable=SC1091
source .env
set +a
APP_PORT="${WEB_PORT:-5101}"

say "构建知序 AI 应用镜像"
docker compose build zhixu-web
docker compose stop zhixu-web >/dev/null 2>&1 || true

say "启动私有 MySQL 8"
docker compose up -d db
mysql_ok=0
for _ in $(seq 1 90); do
  state="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' zhixu-mysql 2>/dev/null || true)"
  if [[ "$state" == "healthy" ]]; then mysql_ok=1; break; fi
  sleep 2
done
[[ "$mysql_ok" == 1 ]] || { docker compose logs --tail=120 db; die "MySQL 8 启动失败"; }

legacy=""
for candidate in data/instance/zhixu-ai.db data/instance/lockquiz.db; do
  if [[ -s "$candidate" ]]; then legacy="$candidate"; break; fi
done
if [[ -n "$legacy" ]]; then
  say "导入旧数据库数据到 MySQL（源文件保留不删除）"
  docker compose run -T --rm --no-deps --name "zhixu-mysql-migrate-$" zhixu-web python tools/migrate_legacy_sqlite_to_mysql.py --source "/data/instance/$(basename "$legacy")"
else
  say "没有旧数据库文件，将创建全新 MySQL 数据结构"
fi

say "启动知序 AI 应用"
docker compose up -d --no-deps zhixu-web
healthy=0
for _ in $(seq 1 120); do
  if curl -fsS "http://127.0.0.1:${APP_PORT}/healthz" >/dev/null 2>&1; then healthy=1; break; fi
  sleep 2
done
[[ "$healthy" == 1 ]] || { docker compose logs --tail=150; die "MySQL 应用健康检查失败"; }

printf '\n============================================\n'
printf '知序 AI 已启动（MySQL 8）\n'
if [[ -n "$DOMAIN" ]]; then
  printf '应用地址（配置反向代理及 HTTPS 后）：https://%s\n' "$DOMAIN"
else
  printf '应用本地地址：http://127.0.0.1:%s\n' "$APP_PORT"
fi
printf '登录地址：/login\n'
printf '应用容器：zhixu-ai\n'
printf '数据库容器：zhixu-mysql（仅 Docker 私有网络，无公网端口）\n'
printf '持久化卷：zhixu_mysql_data\n'
printf '============================================\n'
if [[ -f data/instance/初始管理员密码.txt ]]; then
  printf '\n首次管理员凭据：\n'
  cat data/instance/初始管理员密码.txt
  printf '\n请首次登录后立即修改密码，并删除服务器上的初始管理员密码文件。\n'
fi
printf '\n常用命令：\n'
printf '查看日志：docker compose logs -f --tail=200\n'
printf '重启服务：docker compose restart\n'
printf '更新代码：sudo bash manage.sh update\n'
printf '备份数据：sudo bash manage.sh backup\n'
printf '停止服务：docker compose down（不会删除 MySQL 数据卷）\n'
printf '健康检查：curl http://127.0.0.1:%s/healthz\n' "$APP_PORT"
