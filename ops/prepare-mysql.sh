#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
ENV_FILE="${1:-/root/zhixu-ai/.env}"
[[ -f "$ENV_FILE" ]] || { echo "Missing env file: $ENV_FILE" >&2; exit 1; }
python3 - "$ENV_FILE" <<'PY'
import os, secrets, sys
path = sys.argv[1]
with open(path, encoding="utf-8") as f:
    lines = f.read().splitlines()
values = {}
for line in lines:
    if not line or line.lstrip().startswith("#") or "=" not in line:
        continue
    k, v = line.split("=", 1)
    values[k.strip()] = v.strip()
# LQ_DB_URI is intentionally removed: the application builds a safely escaped MySQL URL.
values.pop("LQ_DB_URI", None)
defaults = {
    "MYSQL_HOST": "zhixu-mysql",
    "MYSQL_PORT": "3306",
    "MYSQL_DATABASE": "zhixu_ai",
    "MYSQL_USER": "zhixu_app",
    "MYSQL_POOL_SIZE": "5",
    "MYSQL_MAX_OVERFLOW": "10",
}
for k, v in defaults.items():
    values.setdefault(k, v)
for k in ("MYSQL_PASSWORD", "MYSQL_ROOT_PASSWORD", "LQ_SECRET_KEY"):
    if not values.get(k) or values[k].startswith("GENERATE_") or values[k] == "CHANGE_ME_TO_A_LONG_RANDOM_SECRET":
        values[k] = secrets.token_hex(32) if k != "LQ_SECRET_KEY" else secrets.token_urlsafe(64)
required = ("MYSQL_HOST", "MYSQL_PORT", "MYSQL_DATABASE", "MYSQL_USER", "MYSQL_PASSWORD", "MYSQL_ROOT_PASSWORD", "LQ_SECRET_KEY")
if any(not values.get(k) for k in required):
    raise SystemExit("MySQL environment is incomplete; refusing to start")
managed = set(defaults) | {"MYSQL_PASSWORD", "MYSQL_ROOT_PASSWORD", "LQ_SECRET_KEY", "LQ_DB_URI"}
out = [line for line in lines if not (line.split("=", 1)[0].strip() in managed if "=" in line else False)]
out.extend(f"{k}={values[k]}" for k in sorted(set(defaults) | {"MYSQL_PASSWORD", "MYSQL_ROOT_PASSWORD", "LQ_SECRET_KEY"}))
tmp = path + ".tmp"
with open(tmp, "w", encoding="utf-8") as f:
    f.write("\n".join(out) + "\n")
os.chmod(tmp, 0o600)
os.replace(tmp, path)
print("MySQL environment prepared; credentials generated or preserved (values hidden).")
PY
chmod 600 "$ENV_FILE"
