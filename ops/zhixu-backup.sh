#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

ROOT="${ZHIXU_ROOT:-/root/zhixu-ai}"
BACKUP_DIR="$ROOT/data/backups/daily"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DB_DUMP="$BACKUP_DIR/.zhixu-mysql-$STAMP.sql.gz"
OUT="$BACKUP_DIR/zhixu-backup-$STAMP.tar.gz"

cleanup(){ rm -f "$DB_DUMP" "$OUT.tmp"; }
trap cleanup EXIT

[[ -s "$ROOT/.env" ]] || { echo "Missing application .env" >&2; exit 1; }
docker inspect zhixu-mysql >/dev/null 2>&1 || { echo "MySQL container zhixu-mysql is unavailable" >&2; exit 1; }
docker inspect zhixu-ai >/dev/null 2>&1 || { echo "Application container zhixu-ai is unavailable" >&2; exit 1; }
mkdir -p "$BACKUP_DIR" "$ROOT/data/instance" "$ROOT/data/media" "$ROOT/static/updates" "$ROOT/static/downloads"
chmod 700 "$ROOT/data" "$ROOT/data/backups" "$BACKUP_DIR"

echo "[知序 AI 备份] 创建 MySQL 一致性逻辑备份"
docker exec zhixu-mysql sh -c '
set -eu
umask 077
cfg="$(mktemp)"
trap "rm -f $cfg" EXIT
printf "[client]\nuser=%s\npassword=%s\nhost=127.0.0.1\n" "$MYSQL_USER" "$MYSQL_PASSWORD" > "$cfg"
mysqldump --defaults-extra-file="$cfg" --single-transaction --quick --no-tablespaces --add-drop-table \
  --routines --triggers --events --hex-blob --default-character-set=utf8mb4 "$MYSQL_DATABASE"
' | gzip -9 > "$DB_DUMP"

[[ -s "$DB_DUMP" ]] || { rm -f "$DB_DUMP"; echo "MySQL dump was not created" >&2; exit 1; }
gzip -t "$DB_DUMP" || { rm -f "$DB_DUMP"; echo "MySQL dump gzip validation failed" >&2; exit 1; }

tar -czf "$OUT.tmp" -C "$ROOT" .env VERSION data/instance data/media static/updates static/downloads \
  -C "$BACKUP_DIR" "$(basename "$DB_DUMP")"
tar -tzf "$OUT.tmp" | grep "$(basename "$DB_DUMP")" >/dev/null || {
  rm -f "$OUT.tmp" "$DB_DUMP"
  echo "MySQL dump missing from backup archive" >&2
  exit 1
}
mv "$OUT.tmp" "$OUT"
sha256sum "$OUT" > "$OUT.sha256"
chmod 600 "$OUT" "$OUT.sha256"
rm -f "$DB_DUMP"

find "$BACKUP_DIR" -maxdepth 1 -type f \( -name 'zhixu-backup-*.tar.gz' -o -name 'zhixu-backup-*.tar.gz.sha256' \) -mtime +14 -delete
echo "[知序 AI 备份] 完成：$(basename "$OUT")"
echo "[知序 AI 备份] SHA256：$(sha256sum "$OUT" | awk '{print $1}')"
