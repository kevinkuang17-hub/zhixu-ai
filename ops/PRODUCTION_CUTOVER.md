# 知序 AI 生产 VPS → MySQL 8 切换执行单

状态：待生产环境所有者执行并回报验证结果  
适用域名：portal.aikstar.com  
目标版本：当前 main 分支 V0.9.0  
目标架构：Docker Compose + MySQL 8.0 + zhixu-web

## 已知基线与限制

- 环境所有者最近一次报告的服务器目录为 `/opt/zhixu-ai/app`；容器包括 `zhixu-mysql`、`zhixu-ai`、`zhixu-wsi-worker`，MySQL 版本为 8.0.46，应用 `/healthz` 曾返回版本 0.9.0（记录日期：2026-12-05）。这些是历史报告，不替代本次部署前的现场核验。
- 旧版 SQLite 文件历史位置为 `/opt/zhixu-ai/app/data/instance/zhixu-ai.db`；仅当该文件确实存在时才执行一次性只读迁移。
- 当前仓库 main 已切换为 MySQL 8.0。新版本应用运行时不支持 SQLite。
- 自动迁移器只允许把明确指定的知序 AI 旧数据库作为只读来源导入空 MySQL；不自动搜索、不导入其他项目的数据库。
- 自动部署默认关闭。未完成备份、SSH 主机指纹核验、回滚准备和本切换单之前，不得启用生产部署开关。

## A. 切换前现场核验（只读）

在 VPS 管理终端执行；不要把任何密码、私钥、Token 或完整 .env 内容粘贴到聊天、工单或 GitHub Issue。

```bash
cd /opt/zhixu-ai/app
date -Is
pwd
docker --version
docker compose version
docker compose ps
df -h / /root
free -h
test -s .env && stat -c '%a %U:%G %n' .env
test -s data/instance/zhixu-ai.db && stat -c '%s bytes %a %U:%G %n' data/instance/zhixu-ai.db || true
docker inspect --format '{{.State.Health.Status}}' zhixu-mysql zhixu-ai zhixu-wsi-worker 2>/dev/null || true
```

检查现有服务和域名链路，确认当前应用健康、Cloudflare/Nginx 8443 源站配置不需改动。不要更改现有 80/443 监听，不要开放 MySQL 3306 到公网。

## B. 切换前备份（必须）

```bash
cd /opt/zhixu-ai
sudo install -d -m 700 /root/zhixu-pre-mysql-backups
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
sudo tar -czf "/root/zhixu-pre-mysql-backups/zhixu-v07-pre-mysql-$STAMP.tar.gz" \
  .env data/instance data/media static/downloads
sudo chmod 600 "/root/zhixu-pre-mysql-backups/zhixu-v07-pre-mysql-$STAMP.tar.gz"
sudo sha256sum "/root/zhixu-pre-mysql-backups/zhixu-v07-pre-mysql-$STAMP.tar.gz" \
  | sudo tee "/root/zhixu-pre-mysql-backups/zhixu-v07-pre-mysql-$STAMP.tar.gz.sha256" >/dev/null
sudo chmod 600 "/root/zhixu-pre-mysql-backups/zhixu-v07-pre-mysql-$STAMP.tar.gz.sha256"
sudo sha256sum -c "/root/zhixu-pre-mysql-backups/zhixu-v07-pre-mysql-$STAMP.tar.gz.sha256"
```

确认归档校验通过且备份位于 VPS 本机受限目录。不要删除或改写旧 SQLite 文件。不要执行 `docker compose down -v`。

## C. 准备 MySQL 8

使用仓库 main 中的 `docker-compose.yml`、`ops/prepare-mysql.sh` 和 `ops/zhixu-deploy-root.sh`。部署流程会：

1. 保护原有 `.env`、`data`、媒体文件和发布目录。
2. 生成/保留强随机 MySQL 密码，应用密钥保存在 VPS 权限 600 的 `.env`。
3. 创建 MySQL 8.0 私有容器与命名卷 `zhixu_mysql_data`；3306 只在 Docker 内网。
4. 等待 MySQL 健康检查通过。
5. 构建新版本应用镜像并停止旧版 SQLite worker。
6. 仅在 `data/instance/zhixu-ai.db` 确实存在时，以只读模式执行一次性迁移。
7. 如果目标 MySQL 已存在业务数据且没有迁移标记，迁移器会拒绝继续，不会自动合并或覆盖。
8. 启动新应用并等待 Docker healthcheck 通过；失败时执行代码/运行文件回滚尝试。

迁移成功后旧 SQLite 文件仍保留在原位置作为只读归档；应用运行时只连接 MySQL。

## D. 切换后验收（全部通过才算完成）

```bash
cd /opt/zhixu-ai
docker compose ps
docker compose logs --tail=150 zhixu-wsi-worker
docker compose logs --tail=150 zhixu-mysql
docker compose logs --tail=200 zhixu-web
curl -fsS http://127.0.0.1:5101/healthz
```

必须确认：

- `zhixu-mysql`、`zhixu-ai` 与 `zhixu-wsi-worker` 均为 healthy。
- `/healthz` 返回成功，数据库引擎为 mysql，数据库版本为 MySQL 8.0。
- `zhixu-wsi-worker` 日志显示 Worker 已启动，且任务领取、MySQL 连接与健康检查正常。
- `docker compose config --services` 中存在 `zhixu-mysql` 与 `zhixu-web`。
- `docker compose ps` 不显示 MySQL 端口发布到宿主机；公网无法访问 3306。
- HTTPS 域名 `https://portal.aikstar.com` 可正常访问，登录、退出、CSRF 和 Secure Cookie 正常。
- 使用现有管理员账号登录，检查教师工作台、班级、学生、积分、教案、题库、作业和阅卷记录。
- 抽查迁移前后关键表的记录数；如发现数据不一致，立即停止继续写入并保留现场，先调查，不要重复运行迁移。
- 原始 SQLite 文件 SHA256 与迁移前备份一致，且仍存在。

## E. 备份与恢复演练（生产自动部署启用前必须完成）

1. 检查 `zhixu-backup.timer` 已启用，手动运行一次 `sudo /usr/local/sbin/zhixu-backup`。
2. 使用 `ops/RESTORE.md` 在隔离环境恢复 SQL dump、实例附属文件、媒体与发布文件。
3. 验证恢复后的 MySQL 8 版本、表记录数、媒体文件和应用健康。
4. 验证失败回滚路径；不得在唯一生产数据库上做破坏性演练。
5. 将演练日期、备份文件名（不要包含密钥）、校验结果和验收人记录在内部运维记录。

## F. 自动部署授权

只有 A–E 全部通过，并已从可信 VPS 控制台核验 SSH 主机指纹后，才配置 GitHub Actions：

- Secrets：`VPS_HOST`、`VPS_SSH_PORT`、`VPS_SSH_KEY`、`VPS_SSH_KNOWN_HOSTS`
- Variables：`ENABLE_VPS_DEPLOY=true`、`DEPLOY_SECURITY_REVIEWED=true`

部署 SSH 私钥只保存在 GitHub Actions Secret 与 VPS 指定密钥文件中，不放进仓库、不发到聊天。若任何一项尚未完成，两个部署开关保持关闭。

## G. 当前未由代码仓库自动完成的事项

- 不能从 GitHub CI 推断 VPS 已切换或生产数据已迁移。
- GitHub Release 成功不代表生产部署成功。
- 备份文件和 SHA256 成功不代表恢复演练通过。
- Chrome Web Store 需要商店账号凭据与 Google 审核。
- Windows 数字签名需要证书及对应 Secrets。

完成本执行单后，再更新 `docs/DELIVERY_STATUS.md` 中的生产状态；未现场验证的项目必须保持“待执行”。
