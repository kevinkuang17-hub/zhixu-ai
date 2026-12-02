#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

ROOT="/root/zhixu-ai"
BACKUP_DIR="$ROOT/data/backups/daily"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DB_TMP="/data/backups/daily/.zhixu-db-$STAMP.sqlite3.tmp"
DB_TMP_HOST="$BACKUP_DIR/.zhixu-db-$STAMP.sqlite3.tmp"
OUT="$BACKUP_DIR/zhixu-backup-$STAMP.tar.gz"

[[ -s "$ROOT/.env" ]] || { echo "Missing application .env" >&2; exit 1; }
docker inspect zhixu-ai >/dev/null 2>&1 || { echo "Container zhixu-ai is unavailable" >&2; exit 1; }
mkdir -p "$BACKUP_DIR" "$ROOT/data/instance" "$ROOT/data/media" "$ROOT/static/updates" "$ROOT/static/downloads"
chmod 700 "$ROOT/data" "$ROOT/data/backups" "$BACKUP_DIR"

echo "[知序 AI 备份] 创建 SQLite 一致性快照"
docker exec -i zhixu-ai python3 - "$DB_TMP" <<'PY'
import sqlite3, sys
target = sys.argv[1]
src = sqlite3.connect("file:/data/instance/zhixu-ai.db?mode=ro", uri=True, timeout=30)
dst = sqlite3.connect(target, timeout=30)
try:
    src.backup(dst, pages=256, sleep=0.05)
    result = dst.execute("PRAGMA integrity_check").fetchone()
    if not result or result[0] != "ok":
        raise RuntimeError("SQLite integrity_check failed")
finally:
    dst.close()
    src.close()
PY

[[ -s "$DB_TMP_HOST" ]] || { echo "SQLite snapshot was not created" >&2; exit 1; }
tar -czf "$OUT.tmp" \
  --exclude='data/instance/zhixu-ai.db*' \
  --exclude='./data/instance/zhixu-ai.db*' \
  -C "$ROOT" .env VERSION data/instance data/media static/updates static/downloads \
  "data/backups/daily/$(basename "$DB_TMP_HOST")"
tar -tzf "$OUT.tmp" | grep "$(basename "$DB_TMP_HOST")" >/dev/null || {
  rm -f "$OUT.tmp" "$DB_TMP_HOST"
  echo "Database snapshot missing from archive" >&2
  exit 1
}
mv "$OUT.tmp" "$OUT"
sha256sum "$OUT" > "$OUT.sha256"
chmod 600 "$OUT" "$OUT.sha256"
rm -f "$DB_TMP_HOST"

find "$BACKUP_DIR" -maxdepth 1 -type f -name 'zhixu-backup-*.tar.gz' -mtime +14 -delete
find "$BACKUP_DIR" -maxdepth 1 -type f -name 'zhixu-backup-*.tar.gz.sha256' -mtime +14 -delete

echo "[知序 AI 备份] 完成：$(basename "$OUT")"
echo "[知序 AI 备份] SHA256：$(sha256sum "$OUT" | awk '{print $1}')"
