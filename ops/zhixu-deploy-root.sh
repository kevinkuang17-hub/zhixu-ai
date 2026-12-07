#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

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
INCOMING="/home/zhixu-deploy/incoming"
BACKUP_ROOT="${ZHIXU_BACKUP_ROOT:-}"
if [[ -z "$BACKUP_ROOT" ]]; then
  if [[ -d /data2 ]] && mountpoint -q /data2; then
    BACKUP_ROOT="/data2/zhixu-ai-cicd-backups"
  else
    BACKUP_ROOT="/opt/zhixu-ai-cicd-backups"
  fi
fi
SOURCE_ARCHIVE="$INCOMING/source.tar.gz"
ASSET_ARCHIVE="$INCOMING/assets.tar.gz"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
STAGE="/tmp/zhixu-deploy-$STAMP"
CODE_BACKUP="$BACKUP_ROOT/$STAMP-code.tar.gz"
RUNTIME_BACKUP="$BACKUP_ROOT/$STAMP-runtime.tar.gz"

log(){ printf '\n[知序 AI CI/CD] %s\n' "$*"; }
fail(){ printf '\n[知序 AI CI/CD] ERROR: %s\n' "$*" >&2; exit 1; }

# Replace only the named WSI worker container. Its bind-mounted data directory is preserved.
replace_wsi_worker() {
  docker compose -p zhixu-ai stop zhixu-wsi-worker || true
  docker compose -p zhixu-ai rm -f zhixu-wsi-worker || true
  if docker container inspect zhixu-wsi-worker >/dev/null 2>&1; then
    docker rm -f zhixu-wsi-worker
  fi
  docker compose -p zhixu-ai up -d --no-deps zhixu-wsi-worker
}

[[ -d "$APP_DIR" ]] || fail "应用目录不存在：$APP_DIR"
[[ -s "$APP_DIR/.env" ]] || fail "缺少 $APP_DIR/.env，拒绝部署"
[[ -s "$SOURCE_ARCHIVE" ]] || fail "缺少 source.tar.gz"
[[ -s "$ASSET_ARCHIVE" ]] || fail "缺少 assets.tar.gz"
command -v docker >/dev/null 2>&1 || fail "未安装 Docker"
docker compose -p zhixu-ai version >/dev/null 2>&1 || fail "未安装 Docker Compose"
exec 9>/run/lock/zhixu-deploy.lock
flock -n 9 || fail "已有部署任务正在执行"

mkdir -p "$BACKUP_ROOT" "$APP_DIR/static/updates/windows" "$APP_DIR/static/updates/chrome" \
  "$APP_DIR/static/downloads" "$APP_DIR/data/backups" "$APP_DIR/data/website-intelligence"
chmod 700 "$BACKUP_ROOT" "$APP_DIR/data" "$APP_DIR/data/backups" "$APP_DIR/data/website-intelligence"

sync_tree() {
  python3 - "$1" "$2" <<'PY'
import pathlib, shutil, sys
src = pathlib.Path(sys.argv[1])
dst = pathlib.Path(sys.argv[2])
protected = (".env", ".git", "data", "static/updates", "static/downloads")

def keep(rel):
    value = rel.as_posix()
    return any(value == item or value.startswith(item + "/") for item in protected)

def remove(path):
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.exists():
        shutil.rmtree(path)

def sync_dir(source, target, rel=pathlib.PurePosixPath(".")):
    target.mkdir(parents=True, exist_ok=True)
    source_items = {p.name: p for p in source.iterdir()}
    for old in list(target.iterdir()):
        child_rel = pathlib.PurePosixPath(old.name) if str(rel) == "." else rel / old.name
        if keep(child_rel):
            continue
        if old.name not in source_items:
            remove(old)
    for name, item in source_items.items():
        child_rel = pathlib.PurePosixPath(name) if str(rel) == "." else rel / name
        if keep(child_rel):
            continue
        if item.is_symlink():
            raise SystemExit("refusing to sync a symbolic link")
        dest = target / name
        if item.is_dir():
            if dest.exists() and not dest.is_dir():
                remove(dest)
            sync_dir(item, dest, child_rel)
        elif item.is_file():
            if dest.exists() and dest.is_dir():
                remove(dest)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, dest)
        else:
            raise SystemExit("refusing to sync a special file")

sync_dir(src, dst)
PY
}

validate_archive() {
  python3 - "$1" "$2" <<'PY'
import pathlib, sys, tarfile
archive, kind = sys.argv[1:3]
total = 0
count = 0
with tarfile.open(archive, "r:gz") as tf:
    for m in tf:
        count += 1
        if count > 50000:
            raise SystemExit("archive contains too many entries")
        p = pathlib.PurePosixPath(m.name)
        if p.is_absolute() or ".." in p.parts:
            raise SystemExit("archive contains an unsafe path")
        if not (m.isfile() or m.isdir()):
            raise SystemExit("archive contains a link or special file")
        total += m.size
        if total > 2 * 1024 * 1024 * 1024:
            raise SystemExit("archive expands beyond 2 GiB")
        if kind == "source":
            top = p.parts[0] if p.parts else ""
            suffix = p.suffix.lower()
            if (
                top in ("data", "instance", "backups")
                or ".secrets" in p.parts
                or (top.startswith(".env") and top != ".env.example")
                or suffix in (".pem", ".key", ".p12", ".pfx", ".sqlite", ".sqlite3", ".db")
                or p.name.lower() in ("id_rsa", "id_ed25519", "authorized_keys")
            ):
                raise SystemExit("source archive contains runtime or secret data")
print(f"{kind} archive structure OK ({count} entries)")
PY
}

log "验证归档路径，拒绝路径穿越、符号链接及特殊文件"
validate_archive "$SOURCE_ARCHIVE" source || fail "源码归档安全检查失败"
validate_archive "$ASSET_ARCHIVE" assets || fail "发布归档安全检查失败"

# Backup failures happen before app mutation: clean partial files, but never roll back from incomplete archives.
trap 'status=$?; rm -f "$CODE_BACKUP.partial" "$RUNTIME_BACKUP.partial" "$APP_DIR/data/backups/predeploy-mysql-$STAMP.sql"; rm -rf "$STAGE"; exit "$status"' EXIT

mkdir -p "$BACKUP_ROOT"
chmod 700 "$BACKUP_ROOT"
log "检查备份磁盘容量：$BACKUP_ROOT"
APP_BYTES="$(du -sb "$APP_DIR/.env" "$APP_DIR/data" "$APP_DIR/static/updates" "$APP_DIR/static/downloads" 2>/dev/null | awk '{s+=$1} END {print s+0}')"
CODE_BYTES="$(du -sb --exclude=.git --exclude=.env --exclude=data --exclude=static/updates --exclude=static/downloads "$APP_DIR" 2>/dev/null | awk 'END {print $1+0}')"
REQUIRED_BYTES="$(( (APP_BYTES + CODE_BYTES) * 11 / 10 + 1073741824 ))"
AVAILABLE_BYTES="$(df -PB1 --output=avail "$BACKUP_ROOT" | tail -1 | tr -d ' ')"
log "备份预估字节=$REQUIRED_BYTES，可用字节=$AVAILABLE_BYTES"
(( AVAILABLE_BYTES >= REQUIRED_BYTES )) || fail "备份空间不足，拒绝开始部署"

log "备份当前代码、运行数据、环境配置和已发布客户端"
tar -czf "$CODE_BACKUP.partial" \
  --exclude='./.git' --exclude='./.env' --exclude='./data' \
  --exclude='./static/updates' --exclude='./static/downloads' \
  -C "$APP_DIR" .
tar -tzf "$CODE_BACKUP.partial" >/dev/null
mv "$CODE_BACKUP.partial" "$CODE_BACKUP"
# If the current deployment already uses MySQL, include a logical dump in the rollback archive.
if docker inspect zhixu-mysql >/dev/null 2>&1 && [[ "$(docker inspect --format '{{.State.Running}}' zhixu-mysql 2>/dev/null || true)" == "true" ]]; then
  mkdir -p "$APP_DIR/data/backups"
  docker exec zhixu-mysql sh -ec 'exec mysqldump --user=root --password="$MYSQL_ROOT_PASSWORD" --single-transaction --routines --triggers --events --hex-blob "$MYSQL_DATABASE"' > "$APP_DIR/data/backups/predeploy-mysql-$STAMP.sql"
fi
tar -czf "$RUNTIME_BACKUP.partial" -C "$APP_DIR" .env data static/updates static/downloads
tar -tzf "$RUNTIME_BACKUP.partial" >/dev/null
mv "$RUNTIME_BACKUP.partial" "$RUNTIME_BACKUP"
rm -f "$APP_DIR/data/backups/predeploy-mysql-$STAMP.sql"
chmod 600 "$CODE_BACKUP" "$RUNTIME_BACKUP"

rollback() {
  log "部署失败，正在恢复上一版代码、运行数据和发布文件"
  mkdir -p "$STAGE/rollback-code"
  tar -xzf "$CODE_BACKUP" -C "$STAGE/rollback-code"
  sync_tree "$STAGE/rollback-code" "$APP_DIR" || true
  tar -xzf "$RUNTIME_BACKUP" -C "$APP_DIR" || true
  cd "$APP_DIR"
  docker compose -p zhixu-ai stop zhixu-wsi-worker || true
  docker compose -p zhixu-ai build zhixu-web || true
  docker compose -p zhixu-ai up -d --no-deps zhixu-web || true
  docker compose -p zhixu-ai build zhixu-wsi-worker || true
  replace_wsi_worker || true
  log "已执行回滚尝试；请检查容器健康状态及日志"
}

trap 'status=$?; if [ "$status" -ne 0 ]; then rollback; fi; rm -f "$CODE_BACKUP.partial" "$RUNTIME_BACKUP.partial"; rm -rf "$STAGE"; exit "$status"' EXIT

mkdir -p "$STAGE/source"
# Each incoming bundle must be verified in a clean directory. Reusing a prior
# extraction can leave obsolete installers beside the current version and make
# release_manifest.py correctly reject the directory as ambiguous.
rm -rf -- "$INCOMING/assets"
mkdir -p "$INCOMING/assets"
tar -xzf "$SOURCE_ARCHIVE" --no-same-owner --no-same-permissions -C "$STAGE/source"
tar -xzf "$ASSET_ARCHIVE" --no-same-owner --no-same-permissions -C "$INCOMING/assets"

[[ -s "$STAGE/source/docker-compose.yml" ]] || fail "源码包缺少 docker-compose.yml"
[[ -s "$STAGE/source/Dockerfile" ]] || fail "源码包缺少 Dockerfile"
[[ -s "$STAGE/source/tools/release_manifest.py" ]] || fail "源码包缺少发布校验工具"
[[ -s "$INCOMING/assets/release.json" ]] || fail "发布包缺少 release.json"

log "验证 Windows 安装包、Chrome 插件、版本及 SHA256/SHA512"
python3 "$STAGE/source/tools/release_manifest.py" "$INCOMING/assets" --verify

log "安装新版本代码（保护 .env、data、发布目录及用户上传文件）"
sync_tree "$STAGE/source" "$APP_DIR"

mkdir -p "$APP_DIR/static/updates/windows" "$APP_DIR/static/updates/chrome" "$APP_DIR/static/downloads"

# The release manifest verifier expects one current artifact of each managed type.
# Remove only versioned release files after the runtime backup above; preserve unrelated files.
python3 - "$INCOMING/assets" "$APP_DIR/static/updates" "$APP_DIR/static/downloads" <<'PY'
import json, pathlib, shutil, sys
assets, updates, downloads = map(pathlib.Path, sys.argv[1:])
manifest = json.loads((assets / "release.json").read_text(encoding="utf-8"))
win_info = manifest["windows"]
chrome_info = manifest["chrome"]
wsi_info = manifest["website_intelligence"]
sources = {
    "windows": assets / "windows",
    "chrome": assets / "chrome",
}
destinations = {
    "windows": updates / "windows",
    "chrome": updates / "chrome",
}
for key, path in {**sources, **destinations, "downloads": downloads}.items():
    if not path.is_dir() or path.is_symlink():
        raise SystemExit(f"release directory missing or unsafe ({key}): {path}")
managed = {
    destinations["windows"]: ("ZhixuAI-Setup-*-x64.exe", "ZhixuAI-Setup-*-x64.exe.blockmap",
                              "ZhixuAI-Setup-*-x64.exe.sha256", "latest.yml", "SHA256SUMS.txt"),
    destinations["chrome"]: ("zhixu-ai-chrome-extension-v*.zip",
                              "zhixu-ai-website-intelligence-extension-v*.zip", "SHA256SUMS.txt"),
    downloads: ("zhixu-ai-chrome-extension-v*.zip",
                "zhixu-ai-website-intelligence-extension-v*.zip"),
}
import fnmatch
for directory, patterns in managed.items():
    for item in directory.iterdir():
        if item.is_file() and not item.is_symlink() and any(fnmatch.fnmatchcase(item.name, p) for p in patterns):
            item.unlink()
shutil.copy2(assets / "release.json", updates / "release.json")
def copy_named(source, destination, name):
    src = source / name
    if not src.is_file() or src.is_symlink():
        raise SystemExit(f"release artifact missing or unsafe: {src}")
    shutil.copy2(src, destination / name)
    return destination / name
win_name = win_info["file"]
chrome_name = chrome_info["file"]
wsi_name = wsi_info["file"]
for name in (win_name, win_name + ".blockmap", win_name + ".sha256", "latest.yml"):
    copy_named(sources["windows"], destinations["windows"], name)
for name in (chrome_name, wsi_name):
    copy_named(sources["chrome"], destinations["chrome"], name)
    copy_named(sources["chrome"], downloads, name)
# Assert exact manifest-declared files at their final absolute destinations.
expected = {
    "windows": destinations["windows"] / win_name,
    "chrome": destinations["chrome"] / chrome_name,
    "website_intelligence": destinations["chrome"] / wsi_name,
}
for label, path in expected.items():
    if not path.is_file() or path.is_symlink() or path.stat().st_size <= 0:
        raise SystemExit(f"final release artifact missing/invalid ({label}): {path}")
actual_installers = sorted(p.name for p in destinations["windows"].glob("ZhixuAI-Setup-*-x64.exe") if p.is_file())
if actual_installers != [win_name]:
    raise SystemExit(f"Windows installer directory is ambiguous: {actual_installers}; expected {[win_name]}")
print("RELEASE_ASSET_ROOT:", assets.resolve())
print("RELEASE_UPDATE_ROOT:", updates.resolve())
print("FINAL_WINDOWS_FILES:", sorted(p.name for p in destinations["windows"].iterdir() if p.is_file()))
print("FINAL_CHROME_FILES:", sorted(p.name for p in destinations["chrome"].iterdir() if p.is_file()))
print("FINAL_DOWNLOAD_FILES:", sorted(p.name for p in downloads.iterdir() if p.is_file() and p.name in (chrome_name, wsi_name)))
PY

log "校验部署目录中的最终发布文件"
python3 - "$APP_DIR/static/updates" <<'PY'
import pathlib, sys
root = pathlib.Path(sys.argv[1]).resolve()
windows = root / "windows"
chrome = root / "chrome"
for label, path in (("windows", windows), ("chrome", chrome)):
    print(f"VERIFY_{label.upper()}_DIR:", path, "exists=", path.is_dir(), "real=", path.resolve())
    if not path.is_dir():
        raise SystemExit(f"release destination missing: {path}")
print("VERIFY_WINDOWS_INSTALLERS:", sorted(p.name for p in windows.glob("ZhixuAI-Setup-*-x64.exe")))
print("VERIFY_CHROME_ZIPS:", sorted(p.name for p in chrome.glob("*.zip")))
PY
python3 "$APP_DIR/tools/release_manifest.py" "$APP_DIR/static/updates" --verify

log "确保 MySQL 凭据已生成且不会使用 SQLite"
python3 - "$APP_DIR/.env" <<'PY'
import secrets, sys
path=sys.argv[1]
lines=open(path,encoding="utf-8").read().splitlines()
for key, default in (("MYSQL_DATABASE","zhixu_ai"),("MYSQL_USER","zhixu_app")):
    if not any(x.startswith(key+"=") for x in lines): lines.append(key+"="+default)
for key, size in (("MYSQL_PASSWORD",36),("MYSQL_ROOT_PASSWORD",40),("LQ_SECRET_KEY",48)):
    old=next((x.split("=",1)[1] for x in lines if x.startswith(key+"=")),"")
    if not old or old.startswith(("REPLACE_","CHANGE_ME")):
        val=secrets.token_urlsafe(size)
        for i,x in enumerate(lines):
            if x.startswith(key+"="): lines[i]=key+"="+val; break
        else: lines.append(key+"="+val)
open(path,"w",encoding="utf-8").write("\n".join(lines)+"\n")
PY
chmod 600 "$APP_DIR/.env"
cd "$APP_DIR"
docker compose -p zhixu-ai up -d zhixu-mysql
mysql_ready=0
for _ in $(seq 1 90); do
  status="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{end}}' zhixu-mysql 2>/dev/null || true)"
  if [[ "$status" == "healthy" ]]; then mysql_ready=1; break; fi
  sleep 2
done
[[ "$mysql_ready" == 1 ]] || { docker compose -p zhixu-ai logs --tail=120 zhixu-mysql; fail "MySQL 未达到 healthy"; }
docker compose -p zhixu-ai build zhixu-web zhixu-wsi-worker

log "应用网站智能采集中心自动版本监测数据库迁移"
docker compose -p zhixu-ai run --rm --no-deps --name zhixu-wsi-migrate zhixu-wsi-worker \
  python ops/migrations/20261205_website_intelligence_v5.py

log "应用网站智能采集中心人工页面映射数据库迁移"
docker compose -p zhixu-ai run --rm --no-deps --name zhixu-wsi-mapping-migrate zhixu-wsi-worker \
  python ops/migrations/20261206_website_intelligence_v6.py

log "应用网站智能采集中心定向补采来源链路数据库迁移"
docker compose -p zhixu-ai run --rm --no-deps --name zhixu-wsi-lineage-migrate zhixu-wsi-worker \
  python ops/migrations/20261206_website_intelligence_v7.py

# Stop old SQLite-backed workers before taking the one-time import snapshot.
docker compose -p zhixu-ai stop zhixu-web || true
if [[ -s "$APP_DIR/data/instance/zhixu-ai.db" ]]; then
  docker compose -p zhixu-ai run --rm --no-deps zhixu-web python tools/migrate_legacy_sqlite_to_mysql.py --source /data/instance/zhixu-ai.db
else
  log "未发现明确指定的知序 AI 旧数据库，跳过 SQLite 迁移"
fi
docker compose -p zhixu-ai up -d --no-deps zhixu-web

log "等待应用 Docker 健康检查"
healthy=0
for _ in $(seq 1 100); do
  status="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' zhixu-ai 2>/dev/null || true)"
  if [[ "$status" == "healthy" ]]; then healthy=1; break; fi
  sleep 2
done

if [[ "$healthy" -ne 1 ]]; then
  docker compose -p zhixu-ai ps || true
  docker compose -p zhixu-ai logs --tail=150 zhixu-web || true
  fail "容器未在 200 秒内达到 healthy"
fi

log "启动网站智能采集 Worker，并验证 MySQL 8 队列健康检查"
replace_wsi_worker
worker_healthy=0
for _ in $(seq 1 45); do
  status="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' zhixu-wsi-worker 2>/dev/null || true)"
  if [[ "$status" == "healthy" ]]; then worker_healthy=1; break; fi
  sleep 2
done
if [[ "$worker_healthy" -ne 1 ]]; then
  docker compose -p zhixu-ai ps || true
  docker compose -p zhixu-ai logs --tail=150 zhixu-wsi-worker || true
  fail "网站智能采集 Worker 未在 90 秒内达到 healthy"
fi

log "应用和网站智能采集 Worker 均健康，更新下一次部署使用的运维程序"
install -m 0755 "$APP_DIR/ops/zhixu-deploy-root.sh" /usr/local/sbin/zhixu-deploy
install -m 0750 "$APP_DIR/ops/zhixu-backup.sh" /usr/local/sbin/zhixu-backup
install -m 0644 "$APP_DIR/ops/systemd/zhixu-backup.service" /etc/systemd/system/zhixu-backup.service
install -m 0644 "$APP_DIR/ops/systemd/zhixu-backup.timer" /etc/systemd/system/zhixu-backup.timer
systemctl daemon-reload
systemctl enable --now zhixu-backup.timer

printf '\n部署成功\n版本：'
cat "$APP_DIR/VERSION" 2>/dev/null || true
docker compose -p zhixu-ai ps

rm -rf "$INCOMING/assets" "$STAGE"
rm -f "$SOURCE_ARCHIVE" "$ASSET_ARCHIVE"
find "$BACKUP_ROOT" -type f -mtime +14 -delete 2>/dev/null || true
trap - EXIT
