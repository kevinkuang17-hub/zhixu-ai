#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

if [[ "$EUID" -ne 0 ]]; then
  echo "请使用 root 执行：bash ops/setup-github-deploy.sh"
  exit 1
fi

APP_DIR="${ZHIXU_APP_DIR:-}"
if [[ -z "$APP_DIR" ]]; then
  for candidate in /opt/zhixu-ai/app /opt/zhixu-ai; do
    if [[ -s "$candidate/docker-compose.yml" && -s "$candidate/.env" ]]; then
      APP_DIR="$candidate"
      break
    fi
  done
fi
[[ -n "$APP_DIR" && -s "$APP_DIR/docker-compose.yml" && -s "$APP_DIR/.env" ]] || {
  echo "找不到包含 docker-compose.yml 和 .env 的知序 AI 部署目录（已检查 /opt/zhixu-ai/app 与 /opt/zhixu-ai）" >&2
  exit 1
}
DEPLOY_USER="zhixu-deploy"
KEY="/root/.ssh/zhixu-actions-deploy"

[[ -d "$APP_DIR" ]] || { echo "找不到 $APP_DIR"; exit 1; }
command -v visudo >/dev/null 2>&1 || { echo "缺少 visudo，请先安装 sudo"; exit 1; }
if ! id "$DEPLOY_USER" >/dev/null 2>&1; then
  useradd --create-home --shell /bin/bash "$DEPLOY_USER"
fi

install -d -o "$DEPLOY_USER" -g "$DEPLOY_USER" -m 700 "/home/$DEPLOY_USER/.ssh"
install -d -o "$DEPLOY_USER" -g "$DEPLOY_USER" -m 700 "/home/$DEPLOY_USER/incoming"
install -d -m 700 /root/.ssh

if [[ ! -s "$KEY" ]]; then
  ssh-keygen -t ed25519 -C "github-actions-zhixu-ai" -f "$KEY" -N ""
fi
chmod 600 "$KEY"
chmod 644 "$KEY.pub"

PUB="$(cat "$KEY.pub")"
AUTH="/home/$DEPLOY_USER/.ssh/authorized_keys"
touch "$AUTH"
tmp="$(mktemp)"
grep -vF "$PUB" "$AUTH" > "$tmp" || true
printf 'restrict %s\n' "$PUB" >> "$tmp"
install -o "$DEPLOY_USER" -g "$DEPLOY_USER" -m 600 "$tmp" "$AUTH"
rm -f "$tmp"

install -m 0755 "$APP_DIR/ops/zhixu-deploy-root.sh" /usr/local/sbin/zhixu-deploy
install -m 0750 "$APP_DIR/ops/zhixu-backup.sh" /usr/local/sbin/zhixu-backup
install -m 0644 "$APP_DIR/ops/systemd/zhixu-backup.service" /etc/systemd/system/zhixu-backup.service
install -m 0644 "$APP_DIR/ops/systemd/zhixu-backup.timer" /etc/systemd/system/zhixu-backup.timer
systemctl daemon-reload
systemctl enable --now zhixu-backup.timer
cat > /etc/sudoers.d/zhixu-deploy <<'SUDO'
zhixu-deploy ALL=(root) NOPASSWD: /usr/local/sbin/zhixu-deploy ""
SUDO
chmod 440 /etc/sudoers.d/zhixu-deploy
visudo -cf /etc/sudoers.d/zhixu-deploy

echo
echo "部署用户已创建：$DEPLOY_USER"
echo "SSH key 已限制为无端口转发、无代理转发、无 X11、无 PTY。"
echo "该用户只能通过 sudo 无参数执行已安装的部署脚本。"
echo
echo "请将以下完整私钥保存到 GitHub 仓库 Actions Secret：VPS_SSH_KEY"
echo "不要将私钥发给任何人或提交到 Git。"
echo "----- PRIVATE KEY BEGIN -----"
cat "$KEY"
echo "----- PRIVATE KEY END -----"
echo
echo "GitHub Actions Secrets："
echo "VPS_HOST=你的 VPS 主机名或 IP"
echo "VPS_SSH_PORT=22（如 SSH 使用其他端口，请填写实际端口）"
echo "VPS_SSH_KNOWN_HOSTS=经可信方式核实的 SSH 主机公钥记录（必填）"
echo
echo "GitHub Actions Variables："
echo "ENABLE_VPS_DEPLOY=true"
echo "DEPLOY_SECURITY_REVIEWED=true（完成本次部署安全检查后再开启）"
echo
echo "部署账号：$DEPLOY_USER"
