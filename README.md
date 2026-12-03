# 知序 AI

版本：0.9.0（MySQL 8 数据底座、统一 CI/CD、智能教师工作台与安全运维）

> **生产数据库要求：MySQL 8.0。应用运行时不支持 SQLite，不会在本地创建 SQLite 数据库。**
> 若从旧版升级，部署程序会在 MySQL 初始化后，将已存在的旧 SQLite 文件作为一次性迁移源导入 MySQL；源文件保留，不作为新版本运行数据库。

## 当前架构

- Flask + SQLAlchemy + PyMySQL，MySQL 8.0 / InnoDB / utf8mb4。
- 登录后统一进入应用门户 /apps；教师、学校管理、学生、学习、宠物、阅卷和系统管理使用按角色与业务路由切换的独立工作区。学校与学生端使用独立 MySQL 租户/身份模型。UI 规范见 docs/APP_PORTAL_AND_UI.md。
- Docker Compose 使用独立 zhixu-mysql 服务和命名卷 zhixu_mysql_data；3306 不映射到宿主机或公网。
- 应用只使用 zhixu_app 数据库账号；root 密码仅用于 MySQL 容器初始化。
- 数据库连接池启用 pool_pre_ping、连接回收及 READ COMMITTED。
- 启动时执行 MySQL schema 初始化和受控的增量补列，并在 zhixu_schema_migration 记录迁移历史。
- 用户上传、媒体、密钥及任务锁仍保存在 data/ 文件目录；业务数据保存在 MySQL。
- 不导入其他 LockQuiz/CRM 系统的历史业务数据库。只允许将本套知序 AI 旧版运行数据库一次性迁入 MySQL。

## 中英文双语支持

- 网页端提供简体中文 / English 语言切换，登录页、登录后工作区共用语言偏好；首次访问按浏览器语言自动选择，默认回退简体中文。
- 语言选择保存在浏览器本地并写入同源 Cookie；刷新、重新登录及桌面客户端 WebView 重启后保留。
- Windows/macOS/Linux 桌面端首次使用协议、隐私提示、语言选择、自动更新对话框支持中英文；桌面端语言偏好同步到内嵌网页版。
- Chrome 阅卷扩展提供中英文切换，记住用户选择；扩展名称、说明和工具栏标题使用 Chrome 本地化资源。
- 翻译层只处理系统界面文案，不翻译用户姓名、学校名称、题目、作业内容、消息正文等业务数据。
- 双语验收需覆盖教师、学校管理员、学生、家长、系统管理员各角色的导航、表单、弹窗、验证消息、报表和空状态；未纳入词典的页面文案不得视为已完成翻译。
 
## 全局工程管理与企业进化

- 工程管理统一执行六化：标准化、规范化、精细化、信息化、可视化、智能化；适用于教师、学校、教务、区域、学生、家长、AI 宠物、Electron、Windows LockQuiz、Chrome、数据、AI 和运维。
- 企业能力按七级进化：标准化 → 流程化 → 信息化 → 数字化 → 数智化 → 智能化 → AI 化；按模块评估、凭证据晋级，不将单个模块进度外推为全平台成熟度。
- 全局规范：[docs/GLOBAL_ENGINEERING_GOVERNANCE.md](docs/GLOBAL_ENGINEERING_GOVERNANCE.md)；七级模型：[docs/ENTERPRISE_EVOLUTION_MODEL.md](docs/ENTERPRISE_EVOLUTION_MODEL.md)；项目运营机制：[docs/PROJECT_OPERATING_SYSTEM.md](docs/PROJECT_OPERATING_SYSTEM.md)。
- 机器可读规则：`governance/zhixu-engineering-standard.json`；CI 运行 `python tools/validate_governance.py` 并执行治理测试。新 PR 必须按六化逐项说明证据或 N/A 原因。

## 智能化与自动化

- 教师工作台按登录账号显示真实业务统计和趋势图。
- AI 智能备课：按年级、学科和课时生成教师审核的教案草稿，原始提示词不写入审计日志。
- AI 智能出题：支持单选、多选、判断、简答和计算/应用题；按难度和知识点生成结构化题目、参考答案及解析，生成成功后自动保存到教师私有 MySQL 题库。
- 教师个人题库：按教师账号隔离保存题干、选项、答案、解析、学科、知识点和难度；支持搜索、学科筛选、编辑和软删除，题库内容不向其他教师或学生开放。可多选最多 50 道题直接组建教师作业草稿，支持关联本人班级，生成后在作业中心继续审核。
- 教学数据分析：按教师账号隔离汇总阅卷得分率、学科表现和 7/30/90 天趋势；页面只展示聚合数据，不展示学生姓名、考号或个人成绩明细。
- AI 作业中心：教师可按班级、年级、学科和知识点生成练习作业，题目与答案保存到 MySQL 私有草稿，支持详情复核、打印和归档；教师可将审核后的作业发布到自己担任班主任的学校班级，学生端仅接收题目，不接收答案和解析。
- AI 阅卷人工复核：具备 `grading.review` 权限的教师可按权限修改最终分数；复核分数必须为有限数值且在有效范围内，操作记录审计日志。
- AI 智能备课：按年级、学科、教学主题和课时生成可编辑教案草稿；使用独立权限，提示词不写入审计日志，并提醒教师避免输入学生个人信息。
- 教案库：AI 生成的教案自动保存到 MySQL，教师可按账号查看详情、打印和归档；不自动发布给学生。
- 系统健康页检查 MySQL 引擎/版本、连接、磁盘、会话 Cookie、CSRF、客户端发布文件及备份状态。
- 网站、Windows 客户端和 Chrome 插件使用统一品牌配置。
- GitHub Actions 对源码、MySQL schema、Windows 安装包和 Chrome 插件执行验证；main 合并后自动生成 Release。
- Windows 客户端通过 electron-updater 检查并安装更新。
- 知序 AI Electron 桌面客户端启动后进入 /desktop 角色工作台；学生、家长、教师、学校和管理员入口仍由服务端角色/租户权限路由控制。桌面端使用独立持久化 session partition，preload 只暴露平台和运行时版本，不暴露文件系统或任意 IPC。
- 学生 AI 宠物、教师班级鼓励活动、家长只读成长页面统一读取服务端 MySQL 宠物档案与事件流水；桌面 WebView 不建立本地宠物等级/经验副本。
- 原生 LockQuiz Windows 打卡/锁屏代理与 Electron 桌面助手是两个不同交付物；其学校学生宠物关联需在验证家长授权的设备—学生绑定后实施，不能根据家庭设备归属或 Windows 用户名猜测学生身份。
- VPS 自动部署由受限 SSH 工作流执行；部署前备份，MySQL 健康检查通过后才启动应用。
- 每日 mysqldump 一致性备份、gzip 与 SHA256 校验，保留 14 天。

## 当前交付边界与上线状态

- 教师端：教师工作台、AI 备课/教案库、AI 出题/个人题库、作业中心、教学分析、阅卷人工复核和学校班级作业发布。
- 学校管理端：学校租户、成员角色、班级/班主任、学生档案和独立学生账号、班级调动、密码重置、成员/学生停用、作业提交与评分管理。
- 学生端：独立学生登录、首次登录强制改密、个人档案、班级作业列表、作业答题提交、提交状态与教师评分反馈。
- 学生建档必须由学校管理员核验监护人同意并记录学校内部编号；系统不收集监护人身份证件或家庭地址。学生账号与教师账号分离，学生响应不含答案和解析。
- 学校/学生业务代码已实现并纳入本分支验收；只有完成 CI、跨租户安全测试、教师-学生端到端测试、备份恢复演练后，才允许与教师端一起统一升级生产 VPS。
- 交付验收和生产上线门槛见 [docs/DELIVERY_STATUS.md](docs/DELIVERY_STATUS.md)；学校/学生 API 规范见 [docs/API_CONTRACTS_V1.md](docs/API_CONTRACTS_V1.md)。
- GitHub Actions PR 构建通过不等于生产部署完成。生产部署需要配置并核实 VPS SSH Secrets、完成备份回滚审查并启用双重部署开关。
- 备份成功不等于恢复成功；上线前必须在隔离环境完成 MySQL、配置和媒体恢复演练。
- Chrome Web Store 发布需要商店账号凭据及 Google 审核；Windows 代码签名需要证书。未配置时不得声称已上架或已签名。

## 学校管理端与学生端 V1

- 学校租户与成员：全局管理员创建学校；学校管理员添加教师/学校管理员，分配班主任并维护学校组织。
- 班级与花名册：创建/编辑班级、分配班主任、创建学生账号、调整班级、重置初始密码、停用学生账号或成员。
- 学生账号：使用独立学生角色和 student.portal 权限；系统随机生成初始密码，首次登录必须修改为至少 12 位且包含字母和数字的密码。
- 监护人同意：创建学生账号前学校管理员必须核验同意并记录学校内部编号、核验人和时间；不在平台保存不必要的家庭敏感信息。
- 作业发布：教师从个人作业草稿选择其担任班主任的学校班级发布；学生题目与教师答案/解析分开存储。
- 学生提交：按学校、班级、学生档案三重范围校验；支持截止时间、提交修改、评分锁定和教师反馈。
- 评分复核：教师或学校管理员查看有权访问的提交记录，录入 0 至满分范围内的评分和反馈。
- 新增 MySQL 表：zhixu_school、zhixu_school_membership、zhixu_school_class、zhixu_school_student、zhixu_school_assignment、zhixu_school_submission。
- 完整 API、角色、数据范围与验收规范见 docs/API_CONTRACTS_V1.md。生产升级前必须完成跨租户越权、学生账号、答案泄露、CSRF 和端到端流程测试。

## 首次部署

推荐 Ubuntu 22.04/24.04、Docker Engine 与 Docker Compose 插件。生产部署建议至少 2 vCPU / 4 GB RAM，启用 OCR、PDF、音视频功能时建议 4 vCPU / 8 GB RAM 及以上。

    # 在项目目录执行
    sudo bash deploy.sh portal.example.com

若使用当前 aikstar.com 的 Cloudflare DNS-01 + Nginx 8443 方案：

    sudo bash manage.sh install

安装脚本会生成缺失的 MySQL 随机密码并写入 .env（权限 600），启动私有 MySQL，检查是否存在旧版知序 AI 数据库并执行一次性迁移，然后启动应用。MySQL 密码不会显示在终端。

## 旧版升级到 MySQL

    cd /root/zhixu-ai
    sudo bash manage.sh update

升级步骤：
1. 先备份当前运行数据、配置和媒体。
2. 启动 MySQL 8 并等待健康检查通过。
3. 仅当明确存在 data/instance/zhixu-ai.db 时，将其以只读方式作为知序 AI 旧版迁移源导入 MySQL；不会导入其他系统的 lockquiz.db。
4. 目标 MySQL 已有业务记录但没有迁移标记时，迁移程序会拒绝覆盖，需先人工核对。
5. 原数据库文件不会删除；应用切换到 MySQL 后不再连接 SQLite。

**不要删除 zhixu_mysql_data 卷，不要执行 docker compose down -v。** 这会删除生产数据库。

## 常用运维命令

    # 状态与日志
    docker compose ps
    docker compose logs -f --tail=200

    # 备份（MySQL dump + 配置、媒体、发布文件）
    sudo bash manage.sh backup

    # 更新（备份、MySQL 检查、迁移、应用健康检查）
    sudo bash manage.sh update

    # 健康检查（响应中会显示 database.engine=mysql）
    curl -fsS http://127.0.0.1:5101/healthz

    # 停止应用但保留 MySQL 数据卷
    docker compose down

## 数据与安全

- MySQL 数据持久化在 Docker 命名卷 zhixu_mysql_data，不对公网发布 3306。
- .env 保存随机数据库密码、root 密码和应用密钥，必须保持 chmod 600，严禁提交 Git。
- 备份归档包含 MySQL SQL dump、配置、实例附属文件、媒体和客户端发布文件；归档与 SHA256 文件权限为 600。
- 恢复前必须暂停应用写入，并先对当前状态再做一次备份。
- 旧版 SQLite 数据文件只在一次性迁移期间读取；迁移完成且恢复演练通过后，管理员可另行归档或安全删除旧文件。

## 首次登录

用户名：admin
密码：查看 data/instance/初始管理员密码.txt。首次登录后立即修改密码，并删除该文件。

## CI/CD 与恢复手册

- 自动发布、VPS SSH 配置及 Secrets：ops/CICD.md
- MySQL 备份与恢复：ops/RESTORE.md
- 生产 VPS 从 V0.7.0 SQLite 切换至 MySQL 8：ops/PRODUCTION_CUTOVER.md
- 本版本记录：CHANGELOG-V0.9.0.md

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

## V0.3.0 历史家庭答题模块边界（非教师工作台交付项）

以下记录属于早期 LockQuiz 家庭答题/宠物模块的历史范围说明，保留用于兼容维护；不属于当前知序 AI 教师工作台的上线验收范围。学校管理端和学生端的当前范围以本 README 的「当前交付边界」及 `docs/API_CONTRACTS_V1.md` 为准。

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
