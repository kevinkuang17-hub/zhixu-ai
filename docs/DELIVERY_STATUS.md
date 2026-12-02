# 知序 AI 交付状态与上线门槛

更新日期：2026-12-02

## 最新核验（Batch 21 / V0.18）

- PR #36「家长请假申请与学校审批」已合并到 main，合并提交：`7e7f4f4f081b601f883d4f4542e83d9d957310fa`。
- GitHub Actions 主工作流 Run #200（`46906853883`）结论为 success。
- 已核验成功的工作：Validate source、Validate MySQL 8 schema、Build Windows desktop installer、Package Chrome extension、Submit Chrome extension to Web Store review workflow step、Publish GitHub Release。
- VPS 部署 job 为 skipped；Windows/Chrome PR artifact verification job 在 main push 工作流中为 skipped。不得据此声称 VPS 已部署。
- Batch 21 新增家长请假申请、班主任审批、审批审计及批准后在同一 MySQL 事务中生成考勤记录；普通考勤不能覆盖批准请假。
- PR #36 的代码、MySQL 8 schema、Windows 构建、Chrome ZIP 和 Release 工作流均已通过；Chrome Web Store 工作流步骤成功仅表示自动提交步骤执行成功，不代表 Google 审核通过或已上架。
- 当前生产部署仍未获得 VPS 现场证据；MySQL 8 生产切换、数据迁移、HTTPS 登录验收及隔离恢复演练仍为待执行。

## 当前交付决策

- 教师端、学校管理端、学生端及家长端统一完成验收后再升级生产 VPS，不提前分批上线。
- 生产环境升级前必须完成跨学校/跨学生 IDOR、CSRF、答案泄露、账号初始密码、截止时间、教师发布—学生提交—教师评分—学生/家长查看结果端到端演练，以及 MySQL 备份恢复演练。
- 生产部署开关在所有者完成 VPS SSH 主机指纹核验、备份回滚审查前保持关闭。

---

# 知序 AI 交付状态与上线门槛

更新日期：2026-12-02

## 2026-12-02 V0.12 学校管理端与学生端真实业务（已进入 main，继续完善）

- 用户确认：教师端、学校管理端、学生端全部完成后统一升级生产环境；不提前分批上线。
- 学校、班级、成员、学生、作业和提交的真实业务已随 PR #15 等变更进入 main；本轮继续做权限边界、成员生命周期和端到端验收。
- 新增 MySQL 租户表：学校、学校成员、学校班级、学生档案、学校作业、学生提交。
- 学校管理端：学校列表/创建、成员管理、班级创建/编辑与班主任分配、学生账号建档、班级调整、密码重置、学生/成员停用、作业提交与评分管理。
- 学生端：独立 student 角色和 student.portal 权限、首次登录强制改密、个人档案、班级作业列表、单选/多选/简答提交、提交状态和教师评分反馈。
- 教师端联动：教师可将个人作业草稿发布到自己担任班主任的学校班级；学生可见题目与教师答案/解析分开存储；教师可查看提交、答案和参考答案并评分。
- 隐私门槛：学生账号建档必须由学校管理员确认监护人同意并记录学校内部编号、核验时间和核验人；不在平台收集监护人身份证件、家庭地址或私人联系方式。
- 安全边界：学生账号不继承教师权限；教师仅访问其被分配班级；学生作业查询和提交按学校、班级、学生档案范围校验；学生 API 不返回答案/解析；Cookie 写请求继续要求 CSRF。
- 停用学生同步禁用登录，但保留历史提交和评分；学校至少保留一名有效学校管理员。
- 已有学校/学生模板、API 契约文档与 MySQL schema / Jinja / AST 契约测试；PR #18、#19、#21、#22 已合并，相关 CI 均通过。PR #23（学校成员重新启用）仍在 CI，尚未合并。
- 生产 VPS 尚未部署本轮学校/学生业务；PR 合并会触发 main 的 GitHub Release 构建，但 VPS 部署 job 当前为 skipped。必须完成跨学校/跨学生 IDOR、CSRF、答案泄露、账号初始密码、截止时间、端到端发布-提交-评分-查看结果演练和隔离恢复演练后，才授权统一生产升级。


## 2026-12-02 最近合并与发布状态

- PR #18：学生作业页面不再读取教师专用答案密钥；CI 通过并合并。
- PR #19：学生作业列表仅在本人提交状态为 `reviewed` 时返回成绩与评语；CI 通过并合并。
- PR #21：补充学生成绩反馈 API 契约与示例；CI 通过并合并。
- PR #22：教师阅卷列表和评分提交同时校验作业、学校、班级及学生提交归属；CI 通过并合并。
- PR #23：学校成员停用后可安全恢复原成员记录；该 PR 后续已进入主分支，详见最新核验记录。
- 此前可核实 main 工作流已发布 GitHub Release `v0.9.159`（历史记录；最新 Batch 21 工作流见上方核验），Windows x64 安装包与 Chrome 扩展 ZIP 均有发布资产；Chrome Web Store 提交步骤成功不等于 Google 已审核上架。
- 同一 main 工作流的 VPS 部署 job 为 skipped；没有证据证明生产 VPS 已升级。GitHub Release 仅代表发布资产生成，不代表生产部署。

## 已进入 main 的教师端能力

- 教师工作台：按登录账号聚合班级、学生、积分、兑换、阅卷与 AI 使用数据，展示趋势和待办。
- AI 备课与教案库：生成后保存 MySQL 私有草稿，支持查看、编辑/打印和归档。
- AI 智能出题与个人题库：生成后保存 MySQL；支持搜索、筛选、编辑、软删除。
- AI 作业中心：教师私有草稿、详情复核、打印与归档；从个人题库最多选 50 道题组建作业草稿。
- 教学分析：按教师账号隔离聚合数据，不展示学生个人成绩明细。
- AI 阅卷：插件令牌、记录、人工复核权限与审计。
- 系统：MySQL 8、CSRF、Cookie 安全设置、健康检查、发布文件校验、受限部署/备份/回滚脚本。
- 客户端：Windows 安装包和 Chrome 插件构建及发布清单校验。

## 已完成的 CI 证据

- PR #11（教师个人题库）与 PR #12（学校/学生预留 API、安全加固）均已合并；两项 PR 的 GitHub Actions 验收均通过源码检查、MySQL 8 schema、Chrome ZIP、Windows x64 安装包和产物清单校验。
- PR #12 的 Chrome 与 Windows 构建产物已上传为 Actions artifacts（保留 30 天）；PR 阶段不会生成正式 Release，也不会部署 VPS。
- PR 阶段的 Chrome Web Store 提交和 VPS 部署为跳过状态，这是按工作流门控设计，不代表已上架或已部署。main 分支正式发布流程需另行检查其 push 运行结果。

## 学校管理端与学生端

- 真实学校/学生业务已进入 main；近期安全修复已覆盖学生答案密钥隔离、成绩反馈释放条件和教师阅卷的学校/班级双重边界。仍需完成真实环境端到端与 IDOR 验收，尚未生产上线。
- 业务数据采用独立 MySQL 学校租户、成员、班级、学生档案、作业和提交表；教师个人数据不自动升级为学校共享数据。
- 完整 API、身份、监护人同意、对象级授权和生产验收边界见 `docs/API_CONTRACTS_V1.md`。

## 生产 VPS 当前基线与 MySQL 8 切换

- 最近可检索到的 VPS 历史部署记录为 V0.7.0，域名为 `portal.aikstar.com`，应用曾通过宿主机回环地址 `127.0.0.1:5101` 提供服务。
- 该历史部署记录仍使用 SQLite 文件 `data/instance/zhixu-ai.db`；尚无证据证明生产环境已经切换到 MySQL 8。
- 当前 main 的 Compose 服务名为 `zhixu-mysql` 和 `zhixu-web`，数据库卷为 `zhixu_mysql_data`。MySQL 3306 不应发布到宿主机或公网。
- 新增 `ops/PRODUCTION_CUTOVER.md`：按只读现场核验、旧版备份、MySQL 8 初始化、一次性只读迁移、业务抽查和隔离恢复演练的顺序执行。
- `ops/RESTORE.md` 中 MySQL Compose 服务命令已更正为 `zhixu-mysql`，不再引用不存在的 `db` 服务。
- 生产切换、旧数据迁移、HTTPS 登录验收和恢复演练均尚未获得 VPS 现场证据；不得标记为完成。

## 上线前必须由环境所有者完成

1. **生产 VPS**：配置并核实 `VPS_HOST`、`VPS_SSH_PORT`、`VPS_SSH_KEY`、`VPS_SSH_KNOWN_HOSTS`；VPS 侧创建受限部署账号并核对 SSH 主机指纹。
2. **部署开关**：完成安全审查、备份与回滚检查后，才可设置 `ENABLE_VPS_DEPLOY=true` 和 `DEPLOY_SECURITY_REVIEWED=true`。
3. **生产验证**：main 分支 Release 生成后，确认 VPS 健康检查、MySQL 8、HTTPS、下载文件校验和教师登录。
4. **恢复演练**：在隔离环境恢复 MySQL dump、配置和媒体文件，核对记录数/关键业务后再恢复服务。健康检查和备份文件存在都不等于恢复演练通过。
5. **第三方发布**：Chrome Web Store 凭据与发布开关由商店账号所有者配置；Google 审核通过前不能称为已上架。
6. **代码签名**：Windows 证书与密码由证书所有者通过 GitHub Secrets 配置；未签名构建不能标记为已签名。

## 不允许自动化代替的操作

- 不在聊天中收集 VPS 私钥、PAT、数据库密码、Cloudflare Token 或 Chrome Web Store 凭据。
- 不通过猜测主机指纹连接生产服务器。
- 不在未确认数据库备份与回滚策略时启用生产自动部署。
- 不把学生端/学校端预留接口误当作真实业务已交付。
