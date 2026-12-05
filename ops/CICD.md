# 知序 AI 自动 CI/CD、MySQL 8 与客户端品牌同步（V0.9.0）

## 自动化行为

- Pull Request：运行 Python 编译检查、发布清单单元测试、桌面端 JavaScript 语法检查；不部署生产、不发布正式版本。
- 每次推送到 main：构建 Windows x64 NSIS 安装包、阅卷 Chrome 扩展 ZIP 和网站智能采集 Chrome 扩展 ZIP，校验 SHA256/SHA512 与版本元数据，并生成 GitHub Release。
- Windows 客户端使用 electron-updater 从 https://portal.aikstar.com/static/updates/windows/latest.yml 检查更新。更新包下载完成后，用户可以立即安装或稍后退出时安装。
- 两套 Chrome ZIP 与 release.json 在生产部署门禁通过后同步到 VPS 的 static/updates/chrome/ 和 static/updates/release.json；下载中心只提供经过校验的正式包。
- Chrome 扩展采用知序 AI 官方 ZIP 独立分发，不依赖 Google Chrome Web Store、OAuth 凭据或商店审核；安装和升级由用户在开发者模式下手动完成。
- 桌面客户端保留稳定 appId 和安装产品身份；窗口标题、开始菜单快捷方式、卸载显示名及 Chrome 插件 manifest 名称由同一品牌配置生成。


## MySQL 8 数据库要求（V0.9.0）

- Compose 服务名：zhixu-mysql；容器名：zhixu-mysql；镜像：mysql:8.0。网站智能采集使用独立 `zhixu-wsi-worker` 容器，不与 Web/Gunicorn 进程共用浏览器运行时。
- MySQL 数据卷：zhixu_mysql_data。网站智能采集产物保存在宿主机 `data/website-intelligence/`，由 Web 只读挂载、Worker 可写挂载；该目录随 `data/` 一起备份。不要删除 MySQL 数据卷，不要使用 docker compose down -v。
- MySQL 3306 仅存在于 Docker 私有网络，不发布宿主机端口。
- 应用使用 MYSQL_USER / MYSQL_PASSWORD，仅访问 MYSQL_DATABASE；MYSQL_ROOT_PASSWORD 仅用于容器初始化及运维。
- prepare-mysql.sh 自动生成缺失的强随机凭据并从 .env 移除旧 LQ_DB_URI；所有密钥仅存放在权限 600 的 .env。
- lq_app.py 拒绝 SQLite URL；/healthz 和系统健康页会检查 MySQL 8 版本。
- CI 在 MySQL 8 服务容器中创建完整 ORM schema，未通过 MySQL schema job 时不构建正式 Release。WSI Worker 的健康检查会验证 MySQL 8 与目标/任务/页面三张表。
- 仅旧版知序 AI 自身的 data/instance/zhixu-ai.db 可在首次切换时作为显式只读源导入；不会自动搜索或导入 lockquiz.db；目标数据库非空且没有迁移标记时会拒绝覆盖。

### 手动查看 MySQL

    docker compose ps zhixu-mysql
    docker logs --tail=100 zhixu-mysql
    # Docker Compose reports (healthy) in the zhixu-mysql service status.

不要把上面的密码查询命令输出粘贴到聊天或工单。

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

VPS_SSH_KNOWN_HOSTS 不应直接信任未经核实的 ssh-keyscan 输出。请先通过 VPS 控制台或其他可信渠道核对主机指纹，再保存到 Secret。

## GitHub Actions Variables

在 Settings -> Secrets and variables -> Actions -> Variables 添加：

| Variable | 值 | 说明 |
|---|---|---|
| ENABLE_VPS_DEPLOY | true | 允许自动部署生产 VPS |
| DEPLOY_SECURITY_REVIEWED | true | 完成 SSH、备份、回滚及源站检查后才开启 |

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
- static/updates/chrome/zhixu-ai-website-intelligence-extension-<version>.zip

Compose 将宿主机 static/updates 以只读方式挂载进容器。宿主机部署脚本负责写入，应用容器只负责提供下载，不需要新增 Nginx 监听端口，也不改变现有 Cloudflare 8443 源站转发。

## 备份、校验与回滚

每次部署先备份代码、.env、data、static/updates 和 static/downloads 至 /root/zhixu-ai-cicd-backups。部署脚本拒绝归档路径穿越、链接和特殊文件；更新时保留数据库、媒体、密钥和用户上传文件。新容器必须达到 Docker healthy 才算成功；失败时恢复上一版代码和运行数据并重新启动。保留最近 14 天备份。

健康检查通过不等于恢复演练已通过。正式启用生产自动部署前，应在隔离环境验证数据库备份恢复、客户端升级、回滚和下载 URL。

## Windows 签名

配置 WINDOWS_CSC_LINK 和 WINDOWS_CSC_KEY_PASSWORD 后，electron-builder 会使用证书签名 Windows 安装包。没有证书时仍可构建，但 Windows 可能显示未知发布者提示；不要把未签名包描述为已通过签名验证。

## Chrome 扩展独立分发（方案 A）

- CI 将阅卷扩展和网站智能采集扩展分别打包为 ZIP，并附带 SHA256 校验及 release.json。
- GitHub Release 是版本归档源；生产部署启用时，发布包会同步到 static/updates/chrome/，知序 AI 官方下载中心按 release.json 校验后提供下载。
- 不需要 Google 开发者账号、Chrome Web Store Publisher ID、OAuth Client ID、Refresh Token 或任何商店发布密钥。
- 安装：从知序 AI 官方下载中心下载网站智能采集扩展 ZIP，解压到固定目录；打开 chrome://extensions，启用开发者模式，选择“加载已解压的扩展程序”。
- 更新：下载新版本 ZIP，覆盖原扩展目录中的文件（保持目录位置不变），在 chrome://extensions 对应扩展卡片点击“重新加载”。此独立分发方式不会通过 Chrome Web Store 自动更新。
- 不要把扩展加载目录移走或改名，否则 Chrome 可能为未打包扩展生成不同 ID；如发生 ID 变化，需要重新加载并重新确认后台授权。

## 每日自动备份

VPS 初始化脚本会安装 systemd 每日备份任务，默认在服务器本地时间 03:30 左右运行。备份使用 MySQL 8 的 mysqldump --single-transaction --quick 导出 InnoDB 一致性快照，gzip 压缩并验证，再归档 .env、实例附属文件、媒体、下载及客户端发布文件，生成 SHA256。备份保留 14 天。应用运行时只连接 MySQL；旧 SQLite 文件仅允许作为一次性迁移源读取。

查看任务和日志：

    systemctl status zhixu-backup.timer
    systemctl list-timers zhixu-backup.timer
    journalctl -u zhixu-backup.service -n 100 --no-pager

手动执行：

    sudo /usr/local/sbin/zhixu-backup

恢复步骤见 ops/RESTORE.md。备份任务成功不等于恢复演练成功；生产自动部署启用前仍需在隔离环境完成一次恢复验证。
