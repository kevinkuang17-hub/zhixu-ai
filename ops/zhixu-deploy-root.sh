#!/usr/bin/env bash
set -Eeuo pipefail

APP_DIR="/root/zhixu-ai"
INCOMING="/home/zhixu-deploy/incoming"
BACKUP_ROOT="/root/zhixu-ai-cicd-backups"
SOURCE_ARCHIVE="$INCOMING/source.tar.gz"
ASSET_ARCHIVE="$INCOMING/assets.tar.gz"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
STAGE="/tmp/zhixu-deploy-$STAMP"
CODE_BACKUP="$BACKUP_ROOT/$STAMP-code.tar.gz"
RUNTIME_BACKUP="$BACKUP_ROOT/$STAMP-runtime.tar.gz"

log(){ printf '\n[知序 AI CI/CD] %s\n' "$*"; }
fail(){ printf '\n[知序 AI CI/CD] ERROR: %s\n' "$*" >&2; exit 1; }

[[ -d "$APP_DIR" ]] || fail "应用目录不存在：$APP_DIR"
[[ -s "$APP_DIR/.env" ]] || fail "缺少 $APP_DIR/.env，拒绝部署"
[[ -s "$SOURCE_ARCHIVE" ]] || fail "缺少 source.tar.gz"
[[ -s "$ASSET_ARCHIVE" ]] || fail "缺少 assets.tar.gz"
command -v docker >/dev/null 2>&1 || fail "未安装 Docker"
docker compose version >/dev/null 2>&1 || fail "未安装 Docker Compose"

mkdir -p "$BACKUP_ROOT" "$APP_DIR/static/updates/windows" "$APP_DIR/data/backups"
chmod 700 "$BACKUP_ROOT" "$APP_DIR/data" "$APP_DIR/data/backups"

log "备份当前代码、运行数据、环境配置和客户端更新文件"
tar -czf "$CODE_BACKUP" \
  --exclude='./.git' --exclude='./.env' --exclude='./data' --exclude='./static/updates' \
  -C "$APP_DIR" .
tar -czf "$RUNTIME_BACKUP" -C "$APP_DIR" .env data static/updates

rollback() {
  log "部署失败，正在恢复上一版代码和运行数据"
  tar -xzf "$CODE_BACKUP" -C "$APP_DIR"
  tar -xzf "$RUNTIME_BACKUP" -C "$APP_DIR"
  cd "$APP_DIR"
  docker compose build zhixu-web || true
  docker compose up -d --no-deps zhixu-web || true
  log "已执行回滚尝试；请检查容器日志和健康状态"
}
trap 'status=$?; if [ "$status" -ne 0 ]; then rollback; fi; rm -rf "$STAGE"; exit "$status"' EXIT

mkdir -p "$STAGE" "$INCOMING/assets"
tar -xzf "$SOURCE_ARCHIVE" -C "$STAGE"
tar -xzf "$ASSET_ARCHIVE" -C "$INCOMING/assets"

log "安装新版本代码（保留 .env、data 和 updates 目录）"
cp -a "$STAGE/." "$APP_DIR/"
mkdir -p "$APP_DIR/static/updates/windows" "$APP_DIR/static/downloads"

if [[ -d "$INCOMING/assets/windows" ]]; then
  find "$INCOMING/assets/windows" -maxdepth 1 -type f \
    \( -name '*.exe' -o -name '*.blockmap' -o -name 'latest.yml' -o -name '*.sha256' \) \
    -exec cp -f {} "$APP_DIR/static/updates/windows/" \;
fi

if [[ -d "$INCOMING/assets/chrome" ]]; then
  find "$INCOMING/assets/chrome" -maxdepth 1 -type f -name 'zhixu-ai-chrome-extension-*.zip' \
    -exec cp -f {} "$APP_DIR/static/downloads/" \;
fi

LATEST_EXE="$(find "$APP_DIR/static/updates/windows" -maxdepth 1 -type f -name 'ZhixuAI-Setup-*-x64.exe' ! -name '*latest*' | sort -V | tail -n 1 || true)"
if [[ -n "$LATEST_EXE" ]]; then
  cp -f "$LATEST_EXE" "$APP_DIR/static/updates/windows/ZhixuAI-Setup-latest-x64.exe"
fi

log "构建并更新知序 AI Docker 服务"
cd "$APP_DIR"
docker compose build zhixu-web
docker compose up -d --no-deps zhixu-web

log "等待应用健康检查"
healthy=0
for _ in $(seq 1 90); do
  status="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' zhixu-ai 2>/dev/null || true)"
  if [[ "$status" == "healthy" ]]; then healthy=1; break; fi
  sleep 2
done

if [[ "$healthy" -ne 1 ]]; then
  docker compose ps || true
  docker compose logs --tail=150 zhixu-web || true
  fail "容器未在 180 秒内达到 healthy"
fi

log "部署成功"
printf '版本：'; cat "$APP_DIR/VERSION" 2>/dev/null || true
docker compose ps

rm -rf "$INCOMING/assets" "$STAGE"
rm -f "$SOURCE_ARCHIVE" "$ASSET_ARCHIVE"
find "$BACKUP_ROOT" -type f -mtime +14 -delete 2>/dev/null || true
trap - EXIT
