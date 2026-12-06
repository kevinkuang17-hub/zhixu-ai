#!/usr/bin/env bash
# Read-only production acceptance for Zhixu AI + Website Intelligence Center.
# Run after deployment from the application directory; this script never deploys,
# migrates, restarts or modifies production data.
set -Eeuo pipefail

APP_DIR="${ZHIXU_APP_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
[[ -d "$APP_DIR" ]] || { echo "[WSI验收] 应用目录不存在：$APP_DIR" >&2; exit 1; }
cd "$APP_DIR"

fail() {
  echo "[WSI验收] FAIL: $*" >&2
  exit 1
}
pass() {
  echo "[WSI验收] PASS: $*"
}

for command_name in docker curl python3; do
  command -v "$command_name" >/dev/null 2>&1 || fail "缺少命令：$command_name"
done
[[ -s docker-compose.yml ]] || fail "缺少 docker-compose.yml"
[[ -s .env ]] || fail "缺少 .env"

docker compose config --quiet || fail "Docker Compose 配置校验失败"
pass "Docker Compose 配置"

check_healthy() {
  local container="$1" status
  status="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$container" 2>/dev/null)" \
    || fail "容器不存在：$container"
  [[ "$status" == "healthy" ]] || fail "$container 状态不是 healthy：$status"
  pass "$container healthy"
}
check_healthy zhixu-mysql
check_healthy zhixu-ai
check_healthy zhixu-wsi-worker

WEB_PORT="${WEB_PORT:-$(awk -F= '$1=="WEB_PORT"{gsub(/[[:space:]]/,"",$2); value=$2} END{print value}' .env 2>/dev/null)}"
WEB_PORT="${WEB_PORT:-5101}"
LOCAL_HEALTH="$(curl -fsS --max-time 8 "http://127.0.0.1:${WEB_PORT}/healthz")" \
  || fail "本机 /healthz 不可访问"
python3 -c 'import json,sys; d=json.loads(sys.argv[1]); assert d.get("ok") is True, d; assert d.get("database_engine") in (None,"mysql"), d; print("[WSI验收] PASS: 本机应用健康，版本=%s，数据库=%s" % (d.get("version","unknown"), d.get("database_engine","unknown")))' "$LOCAL_HEALTH" \
  || fail "本机 /healthz 内容不符合预期"

MYSQL_RESULT="$(docker exec zhixu-mysql sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" "$MYSQL_DATABASE" -Nse "SELECT VERSION(), COUNT(*) FROM information_schema.tables WHERE table_schema=DATABASE() AND table_name IN (0x7A686978755F776562736974655F636170747572655F746172676574,0x7A686978755F776562736974655F636170747572655F6A6F62,0x7A686978755F776562736974655F636170747572655F70616765)"' 2>/dev/null)" \\
  || fail "无法读取 MySQL 版本与 WSI 核心表"
read -r MYSQL_VERSION WSI_TABLE_COUNT <<< "$MYSQL_RESULT"
[[ "$MYSQL_VERSION" == 8.* ]] || fail "生产数据库不是 MySQL 8：$MYSQL_VERSION"
[[ "$WSI_TABLE_COUNT" == "3" ]] || fail "WSI 核心表数量不完整：$WSI_TABLE_COUNT/3"
pass "MySQL $MYSQL_VERSION 与 3 张 WSI 核心表"

MYSQL_PORTS="$(docker inspect --format '{{json .NetworkSettings.Ports}}' zhixu-mysql)"
python3 -c 'import json,sys; ports=json.loads(sys.argv[1]); bindings=ports.get("3306/tcp"); assert not bindings, "MySQL 3306 exposed on host: %r" % (bindings,)' "$MYSQL_PORTS" \
  || fail "MySQL 3306 不能暴露到宿主机"
pass "MySQL 3306 未发布到宿主机"

WORKER_LOG="$(docker logs --tail=300 zhixu-wsi-worker 2>&1 || true)"
grep -q "Website Intelligence worker started" <<< "$WORKER_LOG" \
  || fail "最近 300 行 Worker 日志中没有启动记录"
pass "网站智能采集 Worker 已启动"

PUBLIC_URL="${LQ_PUBLIC_URL:-$(awk -F= '$1=="LQ_PUBLIC_URL"{sub(/^[^=]*=/,""); gsub(/[[:space:]]/,""); value=$0} END{print value}' .env 2>/dev/null)}"
PUBLIC_URL="${PUBLIC_URL:-https://portal.aikstar.com}"
PUBLIC_URL="${PUBLIC_URL%/}"
PUBLIC_HEALTH="$(curl -fsS --max-time 15 "$PUBLIC_URL/healthz")" \
  || fail "公网 HTTPS 健康检查失败：$PUBLIC_URL/healthz"
python3 -c 'import json,sys; d=json.loads(sys.argv[1]); assert d.get("ok") is True, d; print("[WSI验收] PASS: 公网 HTTPS 健康，版本=%s" % d.get("version","unknown"))' "$PUBLIC_HEALTH" \
  || fail "公网 /healthz 内容不符合预期"

if command -v systemctl >/dev/null 2>&1; then
  systemctl is-active --quiet zhixu-backup.timer \
    || fail "每日备份定时器 zhixu-backup.timer 未处于 active"
  pass "每日备份定时器 active"
else
  fail "无法检查 systemd 每日备份定时器"
fi

echo "[WSI验收] 所有只读生产检查通过。"
echo "[WSI验收] 注意：这不替代真实授权站点的登录态扩展采集、页面差异复验和人工业务验收。"
