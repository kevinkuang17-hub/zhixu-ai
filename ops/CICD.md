# 知序 AI 自动 CI/CD 与客户端品牌同步（V0.8.1）

## 自动化行为

- Pull Request：运行 Python 编译检查、发布清单单元测试、桌面端 JavaScript 语法检查；不部署生产、不发布正式版本。
- 每次推送到 main：构建 Windows x64 NSIS 安装包、构建 Chrome 插件 ZIP、校验 SHA256/SHA512 和版本元数据、生成 GitHub Release。
- Windows 客户端使用 electron-updater 从 https://portal.aikstar.com/static/updates/windows/latest.yml 检查更新。更新包下载完成后，用户可以立即安装或稍后退出时安装。
- Chrome ZIP 与 release.json 自动同步到 VPS 的 static/updates/chrome/ 和 static/updates/release.json。下载中心以经过校验的清单为准。
- 若配置 Chrome Web Store 凭据，工作流会通过官方 API v2 上传并提交审核。Google 仍会执行审核；CI 不会绕过商店审核。
- 桌面客户端保留稳定 appId 和安装产品身份；窗口标题、开始菜单快捷方式、卸载显示名及 Chrome 插件 manifest 名称由同一品牌配置生成。

## 一次性 VPS 配置

先将本分支合并到 main，确认 VPS 的 /root/zhixu-ai 是同一套项目，再在 VPS 执行：

    cd /root/zhixu-ai
    bash ops/setup-github-deploy.sh

脚本会：
- 创建受限 zhixu-deploy 账号和 incoming 目录；
- 为部署 SSH 公钥设置 restrict，关闭 PTY、端口转发、代理转发和 X11；
- 仅允许该账号无参数执行 /usr/local/sbin/zhixu-deploy；
- 输出一次性私钥。请只将它保存到 GitHub Actions Secret VPS_SSH_KEY。

不要把私钥放进仓库、.env.example、工单或聊天记录。

## GitHub Actions Secrets

在仓库 Settings -> Secrets and variables -> Actions 添加：

| Secret | 用途 |
|---|---|
| VPS_HOST | VPS 主机名或 IP |
| VPS_SSH_PORT | SSH 端口，通常为 22 |
| VPS_SSH_KEY | 部署脚本生成的完整私钥 |
| VPS_SSH_KNOWN_HOSTS | 必填；经可信方式核实的 SSH host key 记录 |
| WINDOWS_CSC_LINK | 可选；Windows 代码签名 PFX 的安全文件/URL |
| WINDOWS_CSC_KEY_PASSWORD | 可选；PFX 密码 |
| CHROME_CLIENT_ID | 可选；Google OAuth 客户端 ID |
| CHROME_CLIENT_SECRET | 可选；Google OAuth 客户端密钥 |
| CHROME_REFRESH_TOKEN | 可选；包含 chromewebstore scope 的刷新令牌 |
| CHROME_PUBLISHER_ID | 可选；Chrome Web Store Publisher ID |
| CHROME_EXTENSION_ID | 可选；已在商店创建的扩展 ID |

VPS_SSH_KNOWN_HOSTS 不应直接信任未经核实的 ssh-keyscan 输出。请先通过 VPS 控制台或其他可信渠道核对主机指纹，再保存到 Secret。

## GitHub Actions Variables

在 Settings -> Secrets and variables -> Actions -> Variables 添加：

| Variable | 值 | 说明 |
|---|---|---|
| ENABLE_VPS_DEPLOY | true | 允许自动部署生产 VPS |
| DEPLOY_SECURITY_REVIEWED | true | 完成 SSH、备份、回滚及源站检查后才开启 |
| ENABLE_CHROME_STORE_PUBLISH | true | 可选的商店发布总开关（未配置凭据时仍会跳过） |

生产部署默认关闭。不要在 VPS 初始化、密钥尚未设置或回滚未验证时开启。HTTPS 正式环境还应在 VPS .env 设置 LQ_COOKIE_SECURE=1，并在系统健康页确认 Secure、HttpOnly、SameSite 与 CSRF 检查状态。

## 管理后台修改品牌名称

网站名称保存在数据库设置中，桌面端通过 /api/v1/brand 读取最新名称。Chrome 插件的名称属于浏览器 manifest，必须重新构建并发布。

要让管理员修改名称后自动触发完整构建：
1. 在 VPS /root/zhixu-ai/.env 配置一个仅限本仓库的 Fine-grained PAT。
2. 权限只需 Repository permissions -> Contents -> Read and write。
3. 配置：
   - ZHIXU_GITHUB_TOKEN=...
   - ZHIXU_GITHUB_REPOSITORY=kevinkuang17-hub/zhixu-ai
4. 确保 docker-compose.yml 已将变量传给容器，然后执行 docker compose up -d 使配置生效。

管理员在「品牌与备案设置」修改名称后，系统会安全更新仓库根目录 branding.json。PAT 推送的提交会触发 main CI/CD，重建桌面端和插件。不要把 PAT 提交到 Git，也不要在日志中输出它。若未配置 PAT，网站名称仍即时生效，桌面端会在启动/轮询时同步窗口名称，但 Chrome 插件只能在下一次构建后更新。

## 发布产物和目录

VPS 受限部署脚本在部署前验证 release.json、Windows latest.yml、EXE SHA512、ZIP 完整性和 SHA256。文件复制到：

- static/updates/release.json
- static/updates/windows/latest.yml
- static/updates/windows/ZhixuAI-Setup-<version>-x64.exe
- static/updates/chrome/zhixu-ai-chrome-extension-<version>.zip

Compose 将宿主机 static/updates 以只读方式挂载进容器。宿主机部署脚本负责写入，应用容器只负责提供下载，不需要新增 Nginx 监听端口，也不改变现有 Cloudflare 8443 源站转发。

## 备份、校验与回滚

每次部署先备份代码、.env、data、static/updates 和 static/downloads 至 /root/zhixu-ai-cicd-backups。部署脚本拒绝归档路径穿越、链接和特殊文件；更新时保留数据库、媒体、密钥和用户上传文件。新容器必须达到 Docker healthy 才算成功；失败时恢复上一版代码和运行数据并重新启动。保留最近 14 天备份。

健康检查通过不等于恢复演练已通过。正式启用生产自动部署前，应在隔离环境验证数据库备份恢复、客户端升级、回滚和下载 URL。

## Windows 签名

配置 WINDOWS_CSC_LINK 和 WINDOWS_CSC_KEY_PASSWORD 后，electron-builder 会使用证书签名 Windows 安装包。没有证书时仍可构建，但 Windows 可能显示未知发布者提示；不要把未签名包描述为已通过签名验证。

## Chrome Web Store

首次发布必须先在 Chrome Web Store Developer Dashboard 创建扩展、完成商店信息与隐私声明。后续工作流通过 API v2 上传新版本并提交审核。版本号按 GitHub Actions run number 递增；Google 的审核和正式上架时间不由 CI 控制。

官方文档：
- https://developer.chrome.com/docs/webstore/using-api/
- https://developer.chrome.com/docs/webstore/api/reference/rest/


## MySQL 每日自动备份

VPS 初始化脚本会安装 systemd 每日备份任务，默认在服务器本地时间 03:30 左右运行。任务通过 MySQL 容器执行 `mysqldump --single-transaction --routines --triggers --events --hex-blob`，将逻辑 SQL 与 `.env`、媒体、实例附属文件、下载和客户端发布文件归档，并生成 SHA256。备份保留 14 天。应用运行时不使用 SQLite。首次切换时的旧数据库只由 `tools/migrate_sqlite_to_mysql.py` 读取一次；迁移成功后不再参与日常运行。

查看任务和日志：

    systemctl status zhixu-backup.timer
    systemctl list-timers zhixu-backup.timer
    journalctl -u zhixu-backup.service -n 100 --no-pager

手动执行：

    sudo /usr/local/sbin/zhixu-backup

恢复步骤见 ops/RESTORE.md。备份任务成功不等于恢复演练成功；生产自动部署启用前仍需在隔离环境完成一次恢复验证。
