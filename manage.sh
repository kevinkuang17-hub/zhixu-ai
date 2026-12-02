#!/usr/bin/env bash
set -Eeuo pipefail

# Zhixu AI unified operations: install | update | backup | renew | status
ROOT="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
DOMAIN="portal.aikstar.com"
EMAIL="admin@aikstar.com"
APP_PORT="5101"
ORIGIN_PORT="8443"
CF_DIR="/root/.secrets/certbot"
CF_FILE="${CF_DIR}/cloudflare.ini"
NGINX_CONF="/etc/nginx/conf.d/zhixu-portal-8443.conf"
HOOK_DIR="/etc/letsencrypt/renewal-hooks/deploy"
HOOK_FILE="${HOOK_DIR}/zhixu-reload-nginx.sh"
CERT_NAME="zhixu-portal-aikstar"

log(){ printf '\n\033[1;34m[知序 AI] %s\033[0m\n' "$*"; }
die(){ echo "[错误] $*" >&2; exit 1; }
need_root(){ [[ "$EUID" -eq 0 ]] || die "请使用 sudo bash manage.sh $1"; }

prepare_mysql(){
  bash "$ROOT/ops/prepare-mysql.sh" "$ROOT/.env"
}

start_mysql_migrate(){
  cd "$ROOT"
  log "构建知序 AI 应用镜像"
  docker compose build zhixu-web
  docker compose stop zhixu-web >/dev/null 2>&1 || true
  log "启动私有 MySQL 8"
  docker compose up -d db
  local mysql_ok=0
  for _ in $(seq 1 90); do
    local state
    state="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' zhixu-mysql 2>/dev/null || true)"
    if [[ "$state" == "healthy" ]]; then mysql_ok=1; break; fi
    sleep 2
  done
  [[ "$mysql_ok" == 1 ]] || { docker compose logs --tail=120 db; die "MySQL 8 启动失败"; }

  local legacy=""
  for candidate in "$ROOT/data/instance/zhixu-ai.db" "$ROOT/data/instance/lockquiz.db"; do
    if [[ -s "$candidate" ]]; then legacy="$candidate"; break; fi
  done
  if [[ -n "$legacy" ]]; then
    log "发现旧数据库，导入 MySQL（旧文件保留不删除）"
    docker compose run -T --rm --no-deps --name "zhixu-mysql-migrate-$" zhixu-web python tools/migrate_legacy_sqlite_to_mysql.py --source "/data/instance/$(basename "$legacy")"
  else
    log "未发现旧数据库，将在 MySQL 中创建全新业务表"
  fi

  log "启动应用并等待健康检查"
  docker compose up -d --no-deps zhixu-web
  local app_ok=0
  for _ in $(seq 1 120); do
    if curl -fsS "http://127.0.0.1:${APP_PORT}/healthz" >/dev/null 2>&1; then app_ok=1; break; fi
    sleep 2
  done
  [[ "$app_ok" == 1 ]] || { docker compose logs --tail=150; die "MySQL 应用健康检查失败"; }
}

backup(){
  need_root backup
  mkdir -p "$ROOT/data/backups"
  log "备份 MySQL 数据库、媒体和环境配置"
  if [[ "$(docker inspect --format '{{.State.Running}}' zhixu-mysql 2>/dev/null || true)" == "true" && "$(docker inspect --format '{{.State.Running}}' zhixu-ai 2>/dev/null || true)" == "true" ]]; then
    bash "$ROOT/ops/zhixu-backup.sh"
  else
    local stamp out
    stamp="$(date -u +%Y%m%dT%H%M%SZ)"
    out="$ROOT/data/backups/zhixu-legacy-before-mysql-$stamp.tar.gz"
    tar -czf "$out" --exclude='./data/backups' -C "$ROOT" .env VERSION data/instance data/media static/updates static/downloads
    chmod 600 "$out"
    echo "旧实例文件备份完成：$out"
  fi
}

install_docker(){
  if ! command -v docker >/dev/null 2>&1; then
    log "安装 Docker Engine"
    curl -fsSL https://get.docker.com | sh
  fi
  systemctl enable --now docker
  docker compose version >/dev/null 2>&1 || die "Docker Compose 插件不可用"
}

write_nginx(){
  install -d -m 755 /etc/nginx/conf.d
  install -d -m 700 /etc/nginx/ssl
  cat > "$NGINX_CONF" <<NGINX
# Managed by Zhixu AI. Does not bind or modify ports 80/443.
server {
    listen ${ORIGIN_PORT} ssl;
    listen [::]:${ORIGIN_PORT} ssl;
    server_name ${DOMAIN};

    ssl_certificate /etc/letsencrypt/live/${CERT_NAME}/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/${CERT_NAME}/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_session_cache shared:ZHIXU:10m;
    ssl_session_timeout 10m;

    client_max_body_size 50m;

    location / {
        proxy_pass http://127.0.0.1:${APP_PORT};
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$http_cf_connecting_ip;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_connect_timeout 60s;
        proxy_send_timeout 300s;
        proxy_read_timeout 300s;
    }
}
NGINX
}

install_certbot_dns(){
  log "安装 Certbot 和 Cloudflare DNS 插件"
  if ! command -v snap >/dev/null 2>&1; then
    apt-get update
    apt-get install -y snapd
  fi
  systemctl enable --now snapd.socket || true
  snap install core >/dev/null 2>&1 || true
  snap refresh core >/dev/null 2>&1 || true
  if ! snap list certbot >/dev/null 2>&1; then
    snap install --classic certbot
  fi
  snap set certbot trust-plugin-with-root=ok
  if ! snap list certbot-dns-cloudflare >/dev/null 2>&1; then
    snap install certbot-dns-cloudflare
  fi
  snap connect certbot:plugin certbot-dns-cloudflare
  ln -sf /snap/bin/certbot /usr/local/bin/certbot
  ln -sf /snap/bin/certbot /usr/bin/certbot
  certbot plugins 2>&1 | grep -q dns-cloudflare || die "Certbot Cloudflare 插件未加载"
}

setup_cloudflare_token(){
  if [[ -s "$CF_FILE" ]]; then
    chmod 600 "$CF_FILE"
    log "检测到已有 Cloudflare Token，复用现有凭据"
    return
  fi
  echo
  echo "请创建仅限 aikstar.com Zone 的 Cloudflare API Token："
  echo "权限：Zone / DNS / Edit；建议 Zone / Zone / Read。不要使用 Global API Key。"
  read -r -s -p "请输入 Cloudflare API Token（输入隐藏）： " token
  echo
  [[ -n "${token:-}" ]] || die "未提供 Cloudflare API Token"
  install -d -m 700 "$CF_DIR"
  umask 077
  printf 'dns_cloudflare_api_token = %s\n' "$token" > "$CF_FILE"
  unset token
  chmod 600 "$CF_FILE"
}

issue_or_configure_certificate(){
  log "配置 Let's Encrypt DNS-01 证书"
  install_certbot_dns
  setup_cloudflare_token

  # Reuse any existing Certbot lineage that already covers portal.aikstar.com.
  local existing_name=""
  existing_name="$(python3 - "$DOMAIN" <<'PY'
import configparser, glob, os, sys
target = sys.argv[1].lower()
for path in glob.glob("/etc/letsencrypt/renewal/*.conf"):
    cp = configparser.ConfigParser()
    try:
        cp.read(path)
        domains = [x.strip().lower() for x in cp.get("renewalparams", "domains", fallback="").split(",")]
        if target in domains:
            print(os.path.basename(path)[:-5])
            break
    except Exception:
        pass
PY
)"
  if [[ -n "$existing_name" ]]; then
    CERT_NAME="$existing_name"
    log "复用已有证书 lineage：${CERT_NAME}，切换为 DNS-01 自动续签"
    certbot reconfigure \
      --cert-name "$CERT_NAME" \
      --authenticator dns-cloudflare \
      --dns-cloudflare-credentials "$CF_FILE" \
      --dns-cloudflare-propagation-seconds 30
  else
    log "未找到覆盖 ${DOMAIN} 的现有证书，申请专用 DNS-01 证书"
    certbot certonly \
      --non-interactive --agree-tos \
      --email "$EMAIL" \
      --authenticator dns-cloudflare \
      --dns-cloudflare-credentials "$CF_FILE" \
      --dns-cloudflare-propagation-seconds 30 \
      --cert-name "$CERT_NAME" \
      -d "$DOMAIN"
  fi

  [[ -s "/etc/letsencrypt/live/${CERT_NAME}/fullchain.pem" ]] || die "证书文件不存在"
  [[ -s "/etc/letsencrypt/live/${CERT_NAME}/privkey.pem" ]] || die "证书私钥不存在"
}

setup_renewal_hook(){
  install -d -m 755 "$HOOK_DIR"
  cat > "$HOOK_FILE" <<'HOOK'
#!/usr/bin/env bash
set -Eeuo pipefail
if systemctl is-active --quiet nginx; then
  nginx -t
  systemctl reload nginx
fi
HOOK
  chmod 750 "$HOOK_FILE"

  if systemctl list-unit-files 2>/dev/null | grep -q '^snap.certbot.renew.timer'; then
    systemctl enable --now snap.certbot.renew.timer
  elif systemctl list-unit-files 2>/dev/null | grep -q '^certbot.timer'; then
    systemctl enable --now certbot.timer
  fi
}

install_app(){
  need_root install
  . /etc/os-release
  [[ "${ID:-}" == "ubuntu" ]] || die "当前脚本针对 Ubuntu 24.04"
  export DEBIAN_FRONTEND=noninteractive

  log "安装基础依赖（不占用/修改 80、443）"
  apt-get update
  apt-get install -y ca-certificates curl nginx snapd ufw
  systemctl enable --now nginx

  # If UFW is already active, allow origin TLS only from Cloudflare networks.
  # Do not enable UFW or modify existing 80/443 policy automatically.
  if command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -q "Status: active"; then
    log "为 Cloudflare 官方网段添加 8443 入站规则"
    for iprange in $(curl -fsS https://www.cloudflare.com/ips-v4) $(curl -fsS https://www.cloudflare.com/ips-v6); do
      ufw allow from "$iprange" to any port 8443 proto tcp >/dev/null
    done
  else
    echo "提示：UFW 未启用；请在 VPS 安全组中仅允许 Cloudflare IP 网段访问 TCP 8443。"
  fi

  install_docker

  mkdir -p "$ROOT/data/instance" "$ROOT/data/media" "$ROOT/data/backups"
  chmod 700 "$ROOT/data" "$ROOT/data/instance" "$ROOT/data/backups"

  if [[ ! -f "$ROOT/.env" ]]; then
    cp "$ROOT/.env.example" "$ROOT/.env"
    secret="$(python3 -c 'import secrets; print(secrets.token_urlsafe(64))')"
    sed -i "s#^LQ_SECRET_KEY=.*#LQ_SECRET_KEY=${secret}#" "$ROOT/.env"
  fi

  python3 - "$ROOT/.env" "$DOMAIN" <<'PY'
import sys
p, domain = sys.argv[1], sys.argv[2]
lines = open(p, encoding="utf-8").read().splitlines()
values = {
    "LQ_PUBLIC_URL": f"https://{domain}",
    "WEB_BIND": "127.0.0.1",
    "WEB_PORT": "5101",
    "LQ_COOKIE_SECURE": "1",
}
for k, v in values.items():
    prefix = k + "="
    found = False
    for i, line in enumerate(lines):
        if line.startswith(prefix):
            lines[i] = prefix + v
            found = True
            break
    if not found:
        lines.append(prefix + v)
open(p, "w", encoding="utf-8").write("\n".join(lines) + "\n")
PY
  chmod 600 "$ROOT/.env"
  prepare_mysql
  log "安装 MySQL 8 并初始化知序 AI"
  cd "$ROOT"
  start_mysql_migrate

  issue_or_configure_certificate
  write_nginx
  nginx -t
  systemctl reload nginx
  setup_renewal_hook

  log "执行 DNS-01 模拟续签测试"
  certbot renew --dry-run --cert-name "$CERT_NAME"

  echo
  echo "安装配置完成。"
  echo "应用：https://${DOMAIN}"
  echo "源站 TLS 端口：${ORIGIN_PORT}"
  echo "应用本地端口：127.0.0.1:${APP_PORT}"
  echo "管理员账号规划：${EMAIL}"
  echo "管理员初始密码：请检查 ${ROOT}/data/instance/初始管理员密码.txt"
  echo "Cloudflare Origin Rule：portal.aikstar.com -> 8443（需在 Cloudflare 控制台单独创建）"
  echo "注意：本脚本不会修改现有 80/443 监听或 Cloudflare 规则。"
}

update_app(){
  need_root update
  [[ -f "$ROOT/docker-compose.yml" ]] || die "未找到 docker-compose.yml"
  prepare_mysql
  backup
  log "更新知序 AI 与 MySQL 数据架构（保留数据库卷、用户数据和媒体）"
  start_mysql_migrate
  echo "更新完成：https://${DOMAIN}"
}

renew(){
  need_root renew
  command -v certbot >/dev/null 2>&1 || die "未安装 Certbot"
  certbot renew --cert-name "$CERT_NAME"
  nginx -t
  systemctl reload nginx
}

status(){
  echo "=== Docker ==="
  (cd "$ROOT" && docker compose ps) || true
  echo
  echo "=== MySQL 8 ==="
  docker inspect --format 'MySQL container={{.Name}} status={{.State.Status}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}n/a{{end}}' zhixu-mysql 2>/dev/null || echo "MySQL container not found"
  echo
  echo "=== App health (includes database engine/version) ==="
  curl -fsS "http://127.0.0.1:${APP_PORT}/healthz" || true
  echo
  echo "=== Certificate ==="
  certbot certificates 2>/dev/null || true
  echo
  echo "=== Renewal timers ==="
  systemctl list-timers --all 2>/dev/null | grep -E 'certbot|snap.certbot' || true
  echo
  echo "=== Nginx ==="
  nginx -t 2>&1 || true
  ss -lntp 2>/dev/null | grep -E ':(80|443|8443|5098)\b' || true
}

case "${1:-help}" in
  install) install_app ;;
  update) update_app ;;
  backup) backup ;;
  renew) renew ;;
  status) status ;;
  *)
    cat <<USAGE
知序 AI 统一运维命令

  sudo bash manage.sh install   首次安装 + Cloudflare DNS-01 + Nginx 8443
  sudo bash manage.sh update    自动备份后更新 Docker 应用
  sudo bash manage.sh backup    备份数据库、媒体和 .env
  sudo bash manage.sh renew     手动触发证书续签
  sudo bash manage.sh status    检查应用、证书、定时器和监听端口

重要：
- 不占用或修改宿主机 80、443。
- Nginx 使用 8443，Docker 应用绑定 127.0.0.1:5098。
- Cloudflare DNS 必须代理 portal.aikstar.com，并配置 Origin Rule 将源站端口改为 8443。
- Cloudflare API Token 只在首次配置时输入，保存在 /root/.secrets/certbot/cloudflare.ini。
USAGE
    ;;
esac
