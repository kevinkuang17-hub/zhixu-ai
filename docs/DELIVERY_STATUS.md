# 知序 AI 交付状态与上线门槛

更新日期：2026-12-02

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

- 本次版本只完成稳定的 API 预留边界与独立权限：`school.manage`、`student.portal`。
- 相关路由在未登录、无权限和功能关闭时分别返回 401、403、501。
- 501 是有意的安全关闭状态：不读取、不创建、不发布任何学校/学生数据。
- 多学校租户、学校管理员 UI、学生独立身份、作业发布/提交与家长授权仍不属于本次教师端交付，不得描述为已上线。启用前置条件见 `docs/API_CONTRACTS_V1.md`。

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
