# 知序 AI 安装包（基于 LockQuiz 1.4.9 可复用模块）

版本：0.8.2（MySQL 统一数据库、自动备份恢复及 CI/CD）

## 当前包包含

- LockQuiz 1.4.9 中现有的宠物、宠物成长、宠物商城、家庭学习、教材、作业、考试、错题本、学习报告等可复用业务代码。
- 品牌入口调整为「知序 AI」。
- 导航名称调整为「智能学习中心」「AI 宠物中心」「宠物管理」「宠物小卖部」。
- 班级花名册支持全选及批量积分调整，批量操作具备全量校验，任何一名学生余额不足则整批不执行。
- 小卖部支持商品编辑、复制为未上架草稿、上下架及库存维护。
- 评价撤回保留原记录，并追加反向积分流水。
- 独立 Docker Compose 部署，不依赖原项目的 `ot-shared` Docker 网络或 CRM 服务。
- 生产数据库统一使用 MySQL 8.0，Docker named volume `zhixu_mysql_data` 持久化；不支持 SQLite 作为运行数据库。
- 不导入 LockQuiz 原用户、积分、宠物、订单、答题等任何旧业务数据。
- 首次启动自动生成 `admin` 管理员，并将随机密码写入 `data/instance/初始管理员密码.txt`。

## 重要范围说明

这是可部署基础包，不应误认为 OUR TEACHER 全站功能已全部完成。上传的 LockQuiz 1.4.9 源码包含家庭宠物/宠物商城及学习业务，但未发现截图中所有班级级别的「宠物周边、排行榜、评价记录、撤回评价、班级货架、批量评价」等功能均已有可直接复用的完整实现。上述功能仍需按用户提供的参考截图继续开发、联调和验收。

宠物原始模型、插画和角色资产应使用知序 AI 自有或已获授权素材；本包不会复制 OUR TEACHER 的专有角色美术资源。

## V0.8.0 智能化与自动化能力

- 教师工作台按当前登录账号统计班级、学生、积分、有效评价、阅卷和 AI 调用；图表来自数据库实际记录。
- 系统健康页检查数据库、磁盘、会话 Cookie、CSRF、品牌同步、客户端发布文件完整性和每日备份新鲜度。
- 网站、桌面客户端和 Chrome 插件使用根目录 branding.json 作为统一品牌来源。
- GitHub Actions 在 Pull Request 阶段构建 Windows 安装包与 Chrome 插件并校验；合并到 main 后生成 GitHub Release。
- Windows 客户端通过 electron-updater 自动检查更新；Chrome Web Store 上传为可选流程，仍需 Google 审核。
- VPS 自动部署默认关闭；启用前需要配置受限 SSH 密钥、已核验 known_hosts、双重部署开关和备份恢复演练。
- 每日 MySQL `mysqldump --single-transaction` 逻辑备份、SHA256 校验及 14 天保留策略见 ops/CICD.md 和 ops/RESTORE.md。

发布版本记录：CHANGELOG-V0.8.0.md。自动化配置：ops/CICD.md。

## MySQL 数据库（V0.8.2 起的强制架构）

- 生产运行仅支持 MySQL 8.0；应用启动时拒绝 SQLite URI。
- MySQL 只加入 Docker 内部网络，不向公网或宿主机发布 3306。
- 数据存储在 Docker named volume：`zhixu_mysql_data`，容器重建不删除数据。
- 应用账号与 root 密码由 `.env` 单独生成，应用使用最小权限账号连接。
- 首次安装/升级会先启动 MySQL，执行一次性旧库导入工具，再启动应用。
- 旧 SQLite 文件只作为一次性迁移来源；迁移完成前保留在原位置，绝不自动删除。日常运行、备份、恢复均使用 MySQL。
- 日常备份使用 `mysqldump --single-transaction`，恢复通过 MySQL 客户端导入。

推荐首次部署及升级统一执行：

```bash
cd /root/zhixu-ai
sudo bash manage.sh update
```

生产升级前会先建立保护性归档；MySQL 逻辑备份脚本为 `ops/zhixu-backup.sh`。不要使用 `docker compose down -v`。

## 从 V0.2.0 升级

先备份 `data/instance`、`data/media` 和 `.env`。将新 ZIP 上传到旧项目目录的上一级目录，解压后进入新目录；确认 `.env` 与数据目录按需复制后再构建。不要在未备份时删除旧目录。

```bash
# 在新版本目录内执行；已有实例请先将旧 .env 和 data/instance、data/media 复制过来
docker compose up -d --build --remove-orphans
docker compose ps
curl -fsS http://127.0.0.1:5098/healthz
```

本次只新增页面交互和 API 动作，不要求导入 LockQuiz 旧业务数据。

## VPS 部署

推荐 Ubuntu 22.04/24.04，至少 2 vCPU、4GB RAM；启用 OCR、PDF、音视频处理等功能时建议 4 vCPU、8GB RAM 及以上。

```bash
# 1. 上传并解压安装包
unzip zhixu-ai-install-0.3.0.zip
cd zhixu-ai

# 2. 以 root 安装
bash deploy.sh
```

部署后访问：`http://服务器公网IP:5098/login`

## 使用域名

先将域名 DNS A 记录指向 VPS，再执行：

```bash
bash deploy.sh ai.example.com
```

脚本会设置应用的公开 URL；生产环境仍需在 VPS 上配置 Nginx/Caddy 反向代理和 HTTPS。不要将管理系统长期以明文 HTTP 暴露在公网。

Nginx 示例（将 `ai.example.com` 替换为自己的域名）：

```nginx
server {
    listen 80;
    server_name ai.example.com;
    client_max_body_size 800m;
    location / {
        proxy_pass http://127.0.0.1:5098;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 300s;
        proxy_request_buffering off;
    }
}
```

使用 Certbot 为域名签发 HTTPS 证书后，将 `.env` 中 `LQ_COOKIE_SECURE=1`，并设置 `LQ_PUBLIC_URL=https://ai.example.com`，然后：

```bash
docker compose up -d
```

## 常用运维命令

```bash
# 查看状态
docker compose ps

# 查看日志
docker compose logs -f --tail=200

# 重启
docker compose restart

# 更新/重建
docker compose up -d --build

# 备份数据库和文件（在项目目录执行）
mkdir -p data/backups
tar czf data/backups/zhixu-backup-$(date +%F-%H%M).tar.gz data/instance data/media

# 停止服务（保留数据）
docker compose down
```

## 数据策略

- 本包不包含原 LockQuiz 数据目录。
- 首次安装创建全新数据库。
- 后续升级保留 `data/`，不会自动清空知序 AI 新数据。
- `docker compose down -v` 不建议使用；本项目数据通过 bind mount 保存，但仍应先备份。
- MySQL 数据位于 Docker named volume `zhixu_mysql_data`；重置前必须完成逻辑备份并核对恢复结果，禁止直接删除该 volume。

## 首次登录

用户名：`admin`
密码：查看 `data/instance/初始管理员密码.txt`
首次登录后立即修改密码，并删除该文件。

## 已知后续开发项

1. 按参考页面完善班级宠物选择、宠物图鉴和宠物档案。
2. 完整实现宠物周边、排行榜、小卖部班级货架、宠物商店、兑换记录、宠物主题动画。
3. 完整实现班级积分、评价记录、撤回评价、快速操作和批量操作。
4. 完成知序 AI 统一的 AI 宠物聊天界面和模型配置。
5. 将教师工作台、学校管理端、学生端接入统一账号与组织权限体系。
6. 用原创或已授权宠物形象替换演示素材。


## V0.3.0 新增：班级宠物积分中心

登录后从侧栏「AI 宠物中心 → 班级宠物积分」进入，也可直接访问 `/zhixu/class-pets`。

本版本新增全新业务数据表（首次启动由 SQLAlchemy `create_all()` 自动创建）：

- 班级管理：创建教师自己的班级。
- 学生花名册：支持逐个或批量添加学生。
- 宠物周边：知序 AI 原创宠物图鉴占位与学生宠物形象选择。
- 排行榜：按当前班级积分实时排序。
- 班级货架：创建班级后自动生成 9 件可编辑示例奖励商品。
- 宠物商店：可创建宠物装扮类商品。
- 兑换记录：学生兑换后扣分、扣库存，教师确认发放或拒绝退款。
- 评价记录：教师对学生加分/扣分并记录评价。
- 撤回评价：保留原记录，写入反向积分流水；若积分已被消费，余额允许暂时为负，后续积分抵扣。
- 快速操作：学生花名册中可直接加分、扣分或写评价。

新增数据表：`zhixu_class`、`zhixu_student`、`zhixu_point_ledger`、`zhixu_evaluation`、`zhixu_shop_item`、`zhixu_shop_order`。这些表属于知序 AI 新业务，不导入任何 LockQuiz 历史数据。

## V0.3.0 当前边界

- 宠物图鉴当前使用 Emoji 示意形象，属于 UI/交互占位；尚未交付原创 2D/3D 宠物插画、蛋壳/孵化动画、服饰素材包。
- 宠物主题动画页面为主题入口占位，动画素材与编辑器尚未完成。
- 班级花名册暂不包含家长/学生账号邀请、CSV 导入、跨班级调动。
- 班级小卖部已支持商品创建、积分兑换、库存校验、订单确认和拒绝退款；图片上传、PDF 导出、商品复制、批量管理仍待后续迭代。
- 当前排行榜按班级总积分排序，周/月/学期筛选和隐私昵称策略待开发。
- 本版本新增班级积分系统与已有 LockQuiz 家庭宠物数据库分开存储；两者尚未做宠物拥有权/学生账号的自动关联。

## 升级到 V0.3.0

在 VPS 项目目录执行，先备份 `data/`：

```bash
mkdir -p data/backups
tar czf data/backups/zhixu-before-0.3.0-$(date +%F-%H%M).tar.gz data/instance data/media
docker compose down
# 用新版安装包覆盖项目代码，不要覆盖 .env 和 data/
docker compose up -d --build
docker compose logs -f --tail=200
```

## V0.4.0 更新

- 班级花名册支持 CSV 导出（UTF-8 BOM，兼容常见表格软件）。
- 评价记录支持 CSV 导出，包含状态和积分变化。
- 兑换记录支持 CSV 导出。
- 增加按班级导出入口，所有导出均按当前登录教师的数据权限过滤。
- 继续使用全新知序 AI 数据表，不导入 LockQuiz 历史用户和业务数据。

升级前建议备份 `data/instance` 与 `data/media`。部署后可在班级宠物积分页面使用各列表的导出按钮。


## V0.6.0 桌面客户端

- Electron 首次启动提供服务器地址设置，支持 HTTPS 站点及 localhost 本地测试。
- 客户端将服务器地址保存在本机用户配置目录；与网页版共用在线账号和数据。
- GitHub Actions 支持 Windows、macOS、Linux 分别构建安装包，并在打版本标签时上传 GitHub Release。
- 网站下载中心仅展示实际放入 `static/downloads/` 的安装文件；构建工作流不会自动把安装包上传到 VPS。
- 桌面端是在线服务入口，不是离线应用；网页功能更新通常无需重新安装客户端。

### 构建桌面客户端

在对应操作系统的 `desktop/` 目录执行 `npm install && npm run dist`。Windows 生成 NSIS EXE，macOS 生成 DMG，Linux 生成 AppImage/DEB。跨平台发布请使用 `.github/workflows/desktop-release.yml`。正式公开发布前建议配置 Windows 代码签名及 macOS Developer ID 签名/公证。

## V0.6.2 统一部署与运维（Cloudflare DNS-01）

本版本采用以下固定拓扑：

- Cloudflare 用户侧 HTTPS：443（Cloudflare 边缘）
- VPS 现有 80/443：保持原状，不修改、不占用
- VPS 知序 AI Nginx 源站 TLS：8443
- Docker 应用：127.0.0.1:5098
- 域名：portal.aikstar.com
- 证书：Let's Encrypt + Cloudflare DNS-01 自动验证

### Cloudflare 前置设置

1. DNS 添加 `A portal -> 70.39.207.61`，开启橙色代理。
2. 创建 API Token，限定 Zone `aikstar.com`：
   - Zone / DNS / Edit
   - Zone / Zone / Read（建议）
3. 在 Rules -> Origin Rules 创建规则：
   - 匹配：`http.host eq "portal.aikstar.com"`
   - 设置 Destination Port -> Rewrite to `8443`
4. SSL/TLS 模式设置为 Full (strict)。

### 首次安装

将安装包解压到 `/root/zhixu-ai`，然后：

```bash
cd /root/zhixu-ai
sudo bash manage.sh install
```

首次运行会安全提示输入 Cloudflare API Token（输入不回显）。Token 保存在：

`/root/.secrets/certbot/cloudflare.ini`（权限 600）

### 后续统一运维

```bash
# 自动先备份，再构建并更新应用
sudo bash manage.sh update

# 手动备份
sudo bash manage.sh backup

# 手动触发证书续签检查
sudo bash manage.sh renew

# 查看应用、证书、定时器和监听端口
sudo bash manage.sh status
```

Certbot timer 负责自动检查和续签。续签成功后 deploy hook 会先执行 `nginx -t`，再 reload Nginx。

### 重要安全与兼容说明

- 安装脚本不会运行 `ufw allow 80` 或 `ufw allow 443`，不会删除现有 Nginx default site，也不会覆盖现有 80/443 server block。
- 需要在 VPS 服务商安全组允许 TCP 8443 入站，并仅放行 Cloudflare 官方 IPv4/IPv6 网段。若 UFW 已启用，脚本会添加 Cloudflare 网段到 8443 的规则；不会自动启用 UFW，也不会修改现有 80/443 规则。
- Cloudflare Origin Rule 仅修改源站目标端口，不负责创建 DNS 记录或 API Token。
- 若已有 Certbot 证书与 `zhixu-portal-aikstar` 同名，脚本复用并尝试 `certbot reconfigure`；若没有则申请一张专用单域名证书。
- 脚本不会自动删除旧证书。
- 更新操作先备份 `data` 与 `.env`，不会导入 LockQuiz 旧数据。
- `admin@aikstar.com` 是管理员邮箱规划；是否已创建管理员及初始密码，以应用实际生成的 `data/instance/初始管理员密码.txt` 为准。


## V0.7.0 登录协议与隐私政策

- 登录页增加《用户协议》《隐私政策》可点击链接；未勾选不能提交。
- 新增 `/legal/terms` 和 `/legal/privacy` 页面。
- 登录成功（含完成二次验证）后记录同意版本、账号、时间、IP 与 User-Agent。
- 新增 `user_consent` 数据表；启动时由现有 `ensure_schema()` 创建。
- 政策文本明确孩子照片仅用于家庭学习管理，不用于广告、公开展示或出售；同时说明服务器存储、备份以及启用第三方服务时的额外告知要求。
- 正式运营前仍需补齐运营主体、联系信息、数据存储地点、第三方服务清单和实际删除期限，并进行适用法律审查。

## V0.7.0 管理中心与阅卷 API 整合补充

新增：
- `/admin/system`：超级管理员可管理品牌名称、副标题、ICP备案号、版权、联系信息、公告、用户协议/隐私政策版本。
- `/admin/permissions`：超级管理员按用户配置角色、模块权限和登录停用状态。
- `/grading`：教师阅卷中心，可生成一次性显示的插件 API Token、撤销令牌、查看本人阅卷记录。
- `/api/grade`：插件评分入口，先校验教师令牌和 `grading.use` 权限；真实 AI 评分服务未接入时明确返回 503，不生成模拟分数。
- `/api/scores`：接收并校验插件成绩，按令牌所属教师账号归档。
- `/api/grading/records`：登录用户查看本人阅卷记录，管理员查看全局记录。
- Chrome 插件源码整合至 `chrome-extension/ai-grading-extension`，默认域名更新为 `portal.aikstar.com`，版本 1.1.0。
- Windows Electron 工程版本号更新至 0.7.0。

注意：
- 角色权限基于现有 User.permissions 和 has_perm 机制，管理员页面只授予已定义的 LQ_PERMS 权限。
- `grading.use` 需在权限中心授予普通教师；超级管理员默认拥有全部权限。
- AI 评分供应商适配、真实端到端阅卷、Windows EXE 构建签名、Cloudflare 源站验收、备份恢复演练仍需完成，不能视为已上线。

### Chrome 插件下载
- 安装包随服务端部署，下载路由：`/downloads/chrome-extension`。
- 插件安装后，在知序 AI 登录并进入 `/grading` 生成令牌。
- Chrome 商店发布不是本次自动完成事项；当前交付为可加载的独立扩展 ZIP。

## 官方客户端下载中心（V0.7.0）
- 登录用户下载页：`/downloads`
- 超级管理员发布页：`/admin/downloads`
- Chrome 插件 ZIP：随服务端部署至 `static/downloads/zhixu-ai-chrome-extension-v1.1.0.zip`
- Windows 安装包：由 `.github/workflows/windows-desktop.yml` 在 GitHub Windows Runner 构建；构建后管理员上传 `.exe` 到 `/admin/downloads`，用户即可从 `/downloads` 下载。
- Windows 文件名必须以 `ZhixuAI` 开头；推荐 `ZhixuAI-Setup-0.7.0-x64.exe`。
- 下载页需要登录；发布管理仅超级管理员可访问。每次下载写入审计日志。
- 真实 EXE 尚未包含在本源代码交付包中，因为当前构建环境不是 Windows；不能将源码包伪装成 Windows 安装程序。

## Windows 安装包品牌化
- Windows 安装图标及 Electron 窗口图标：`desktop/build/icon.ico`、`desktop/build/icon.png`。
- 安装向导侧边品牌图：`desktop/build/installer-sidebar.bmp`。
- NSIS 安装许可页：`desktop/build/license.txt`；同时随包提供 `terms.txt` 和 `privacy.txt`。
- 首次启动必须分别勾选用户协议和隐私政策；记录本机确认版本及时间，协议版本变化后重新提示。
- 应用名：知序 AI；应用 ID：`cc.zhixu.ai`；安装包名：`ZhixuAI-Setup-0.7.0-x64.exe`。
- Windows EXE 需通过 `.github/workflows/windows-desktop.yml` 在 Windows Runner 构建，再由管理员上传 `/admin/downloads`。
