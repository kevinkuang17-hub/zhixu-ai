# 知序 AI 全项目持续任务台账
更新：2026-12-03。依据当前 main 的 docs/DELIVERY_STATUS.md 和历史需求整理；不是独立运行测试报告。

## 维护规则
每个任务保留稳定编号；新增需求追加，不覆盖历史任务。每次 PR 更新对应任务及证据（提交、测试、Release、生产验收）。已合并、CI 通过、已发布、已部署、已验收分别记录；未知状态标为待核验。禁止因新会话删除任务，禁止直接合并过期分支。详细旧记录保留于 DELIVERY_STATUS.md。

## 已有主分支成果
| ID | 任务 | 代码/测试证据 | 生产 |
|---|---|---|---|
| B21 | 家长请假、审批、考勤事务 | PR36，历史交付记录 | 待验收 |
| B22 | 学期、学科、任课、课表 | PR38，CI通过 | 待验收 |
| B23 | 考试、考场、座位 | PR39，CI通过 | 待验收 |
| B24 | 成绩录入、CSV导入、发布、审计 | PR40，源码/MySQL通过 | 待验收 |
| B25 | 学生/家长成绩、学校成绩分析 | PR41，CI通过 | 待验收 |
| B26 | 持久化错题本、复习 | PR42，CI通过 | 待验收 |
| B27 | 知识掌握分析 | PR43，CI通过 | 待验收 |
| B28 | 个性化周学习计划 | PR44，CI通过 | 待验收 |
| B29 | 教师学情建议 | PR45，CI通过 | 待验收 |
| B30 | 教案二次优化 | PR46，PR检查通过 | 待验收 |
| B31 | 批量考勤 | main，最新CI待核验 | 待验收 |
| I18 | 学生答案隔离、成绩释放、教师评分权限 | PR18/19/21/22，CI通过 | 待验收 |
| I23 | 学校成员恢复 | PR23 已于 2026-12-02 合并，提交 4c6dfffd65ca161245cb10cd7c217a94e9a1d9e9 | 待验收 |
| I24 | 登录二次验证账号状态复核 | PR65 已合并；Run #356 源码、MySQL 8、Windows/macOS/Linux、Chrome 和产物验证均通过；合并提交 d5b5394ad5b7cd8809d1971ff91af7ae3c18d9bc | 未部署 |
| I25 | 二次验证挑战绑定密码版本 | PR67 已合并；Run #360 源码、MySQL 8 与 Windows/macOS/Linux/Chrome 构建均通过；合并提交 8d93bb63bf9267be9c59d5c4a982102edd8c40ad | 未部署 |
| T01 | 教师工作台、教案库、题库、作业草稿、阅卷与分析 | main，详见交付文档 | 待验收 |
| S01 | 学校、班级、成员、学生、作业发布提交评分 | main，详见交付文档 | 待验收 |
| L01 | 中英文公共框架及核心业务词条 | main，最新覆盖测试待核验 | 待验收 |
| D01 | Windows协议乱码修复、启动提示、多平台构建 | 交付文档记录，真实设备待验收 | 待验收 |
| R01 | Windows/macOS/Linux/Chrome资产与校验清单 | 文档记载 v0.9.257 | 待验收 |

## 当前进行中的交付（未合并主分支，不代表生产完成）
| ID | 任务 | 代码/测试证据 | 生产 |
|---|---|---|---|
| B32-DESIGN | 学校学生宠物接入边界、MySQL模型、角色与桌面同步方案 | PR54 已合并；CI源码/MySQL校验通过 | 未部署 |
| B32-A | 学校学生宠物档案、成长事件、学生宠物页、3D软陶渲染、每日自愿互动、CSRF/租户权限测试 | PR55 已合并；源码语法、Jinja模板、全量单测、MySQL 8 schema、Windows/macOS/Linux/Chrome 构建与产物校验通过 | 未部署；VPS门控保持关闭 |
| B32-B | 教师班级宠物正向鼓励活动、经验上限、幂等请求、事务更新、租户/授权校验 | PR56 已合并；CI源码/MySQL/四平台构建检查通过 | 未部署 |
| B32-C | 家长宠物成长只读页、已审核监护关系过滤、学校/学生双重范围、最近成长记录 | PR59 已合并；CI源码、Jinja、MySQL 8、Windows/macOS/Linux/Chrome构建及四平台产物校验通过 | 未部署 |
| B32-D | 知序 AI 电脑学习助手工作台、角色入口、Electron持久化安全会话、服务端数据单一来源 | PR60 已合并；CI源码、Jinja、全量200项单测、MySQL 8、Windows/macOS/Linux/Chrome构建及四平台产物校验通过 | 未部署；PR60 main push发版流程待核验 |
| B32-E | LockQuiz Windows打卡/锁屏客户端与学校学生宠物的安全关联、按Windows成员只读展示、断网后重新拉取服务端状态 | 后端桥接 PR62 已合并；家长授权设备—学生绑定、同步只读快照、监护撤销后停止下发已完成；原生客户端消费转入 B32-F | 未部署 |
| B32-F | LockQuiz 原生 Windows 2.99 客户端接入知序 AI 学校宠物 | PR63 已合并（93a5262937a3067a1c237cf62bd97ac5f34a1788）；源码、211 项单测、MySQL 8、Windows/macOS/Linux/Chrome 构建及产物校验通过；生成并验证 LockQuiz-update-2.99.zip（28 模块）；锁屏卡片显示学校伙伴并可打开短时签名 3D 只读页 | 未部署；等待 Windows 10/11 实机回归和家长设备解绑/监护撤销测试 |
| SYNC01 | 网页、Electron、Chrome、LockQuiz 跨客户端账号与资料同步 | PR71（8a9a043229b634d30ec0ef939398330b50df39a0）与 PR72（85528c0b3095bfe1b0a7556e257956bebb5bdd5a）已合并；PR Run #374/#377 源码、MySQL 8、Windows/macOS/Linux/Chrome 构建和产物校验通过；主线 Run #376/#378 发布 v0.9.376/v0.9.378 | VPS 未部署；原生 LockQuiz 2.100 实包生成、错误提示/重新配对 UI 接入及 Win10/11 实机回归待完成 |
| B33 | 学生端 AI 宠物 3D 渲染初始化修复 | PR69 已合并（main commit 6d36e6eaf2efc0905861c1f6e80c0ab7dd6dde57）；PR Run #365 源码/MySQL/Windows/macOS/Linux/Chrome 与 Windows/Chrome 产物验证通过；main Run #368 发布 v0.9.368 | VPS 未部署；学生端真实浏览器回归待验收 |

## 最新主分支状态（2026-12-03）
- PR65：登录二次验证完成前重新确认账号仍存在且处于启用状态；合并提交 `d5b5394ad5b7cd8809d1971ff91af7ae3c18d9bc`。
- PR67：待完成 TOTP 前若密码被重置/修改，旧二次验证挑战失效；合并提交 `8d93bb63bf9267be9c59d5c4a982102edd8c40ad`；Run #360 通过。
- PR68：交付状态文档修订；合并提交 `ad520a73f30380be994f5713d42f7cd5aede2254`；Run #362 通过。
- PR69（B33）：修复学生端 Pet3D 初始化脚本误放 HTML title 区域；已合并至 main，提交 `6d36e6eaf2efc0905861c1f6e80c0ab7dd6dde57`。PR Run #365 的源码、MySQL 8、Windows/macOS/Linux/Chrome 构建和 Windows/Chrome 产物校验成功。
- main Run #368：源码、MySQL 8、Windows、macOS、Linux、Chrome 构建及 GitHub Release 发布成功；Chrome Web Store 提交动作成功（不代表 Google 审核通过）；VPS 部署 skipped。
- 最新已发布 GitHub Release：`v0.9.378`。main Run #378 源码、MySQL 8、Windows/macOS/Linux/Chrome 构建、Chrome Web Store 提交动作和 GitHub Release 发布成功；VPS 部署 skipped。
- PR71（SYNC01）已合并，提交 `8a9a043229b634d30ec0ef939398330b50df39a0`；Run #374/#375 全部检查通过。网页/Electron 45 秒轮询、Chrome 扩展 1 分钟后台轮询、账号/学校/班级/学生/家长关系/宠物/学习计划版本变更、旧会话/令牌/设备凭证撤销已进入 main。
- PR72 已合并，提交 `85528c0b3095bfe1b0a7556e257956bebb5bdd5a`；Run #377 源码、MySQL 8、Windows/macOS/Linux/Chrome 构建及产物校验通过；新增 LockQuiz 2.99→2.100 补丁工具、输入/输出 manifest 校验及设备安全版本变化后的机器可读重新配对原因。
- LockQuiz 原生 Windows 2.100 更新包尚未实际生成；当前工作区没有可读取的原生 2.99 更新 ZIP，故只完成补丁工具和合成包测试。原生客户端错误提示/重新配对 UI 与 Windows 10/11 实机回归仍待完成，不能将服务端 API 完成等同原生客户端端到端验收完成。
- PR70 文档分支已关闭，记录由 PR71/PR72 主线文档更新替代。
- 最新生产 VPS 状态：未部署本批变更；不将 GitHub Release 视为线上升级。
- PR37 文档分支已过期（落后 main 111 个提交且仅领先 1 个文档提交），不得直接合并。

## 持续需求（均保留，具体实现状态以代码及测试核验为准）
| ID | 模块 | 任务范围 | 状态 |
|---|---|---|---|
| P01 | 平台品牌 | 独立Logo、蓝色桌面优先、统一门户导航及组件、响应式、品牌资产 | 部分已有，待核验 |
| T02 | 教师端 | 班级、花名册、积分、教案、出题、试卷、作业、人工复核评分、课件、资源、课程课表、成绩分析、学情建议 | 部分已有，待完整闭环验收 |
| S02 | 学校端 | 组织、年级、班级、教师、学生、家长、学期、课程、排课、考试、成绩、请假、考勤、报表、权限审计 | 部分已有，待完整闭环验收 |
| U01 | 学生端 | 答题记录、作业打卡、每日打卡、错题本、单元测、报表、资料、视频、教材、兑换、课程、在线学习、考试、成绩、知识点、学习计划、报告 | 部分已有，待完整闭环验收 |
| F01 | 家长端 | 账号绑定、通知、提醒、请假审批、作业、成绩、评语、报告、宠物成长、家校互动 | 部分已有，待完整闭环验收 |
| A01 | 教务中心 | 保留现有入口和架构；组织、多校、教学计划、师资、课程考试统筹、教学质量、汇总仪表盘 | 待核验，不重复重建 |
| A02 | 区域教育中心 | 保留现有入口和架构；区域组织、学校、汇总、教学质量、考试、权限隔离、可视化 | 待核验，不重复重建 |
| PET01 | AI宠物 | 原创形象、选择、成长、等级、经验、任务、互动、装扮、道具、商城、积分、库存、评价撤回与流水、班级活动、教师及家长入口、客户端同步 | 待核验；自愿使用，不惩罚休息、不设置强制连续签到或付费随机奖励 |
| D02 | 电脑学习助手 | 参考原lockquiz-system-1.4.9源码；统一品牌、身份、学习任务/打卡、积分宠物同步、离线、异常恢复、安全退出、下载中心、版本日志、更新校验、签名、Windows/macOS/Linux安装测试 | 部分已有，待核验；采用自愿、透明且可退出的学习功能，不加入隐蔽监控或强制锁定 |
| E01 | Chrome | MV3、品牌、双语、统一身份、业务同步、最小权限、更新、构建、商店审核 | 部分已有，审核待核验 |
| L02 | 双语 | 教师/学校/学生/家长/系统管理逐页文案，动态提示、图表、第三方组件、协议隐私、首次登录、客户端及扩展 | 待全角色验收 |
| D03 | 安装发布 | Windows10/11、macOS、Linux安装启动升级卸载；Linux DEB维护者邮箱；签名；下载资产校验 | 待真实机器验收 |
| V01 | 智能可视化 | 教学/学习分析、规则化建议、知识掌握、班级/学校/区域汇总、驾驶舱、图表联动、报表及导出 | 部分已有，待核验；避免未经验证的个人能力标签 |
| SEC01 | 安全隐私 | RBAC、多租户、IDOR、CSRF、XSS、SQL注入、初始密码、会话安全、日志审计、数据最小化、监护人同意、保留期限与删除机制、监控告警 | 待完整安全验收 |
| QA01 | 端到端 | 发布作业—提交—评分—反馈；学校考试—成绩发布—学生家长查询；请假—审批—考勤；跨租户负面用例；宠物积分同步 | 待真实环境验收 |
| OPS01 | 生产运维 | MySQL8正式切换、历史SQLite只读迁移、数据核验、HTTPS、管理员初始化、AI Gateway、备份恢复、监控、性能、回滚 | 待现场验收 |
| OPS02 | 统一发布 | 全端验收后统一生产部署；SSH指纹、受限账号、备份回滚、安全审批、部署门控；商店审核和签名独立确认 | 待所有者现场核验 |

## 下一批优先级（建议）
先核对最新 main CI/Release及现有宠物、客户端、教务和区域模块实现；再补充缺失功能与测试，最后统一生产验收。不可将现有模块删除重建，也不可用新分支覆盖较新的主分支。生产部署开关保持原安全门控，不收集密钥。


## 全局治理专项任务

| ID | 任务 | 代码/测试证据 | 生产/验收 |
|---|---|---|---|
| G01 | 全局工程管理六化与企业进化七级 | Batch 47：PR #74 已合并，commit `b6ef60ee840c803eac6df6860856984b244952a7`；Run #382 源码、MySQL 8、Windows/macOS/Linux、Chrome 和 Windows/Chrome 产物检查全部通过 | 已进入 main；VPS 未部署；各模块成熟度评估持续待办 |

| G02 | 六化管理落地与工程治理驾驶舱 | Batch 48：PR #76 已合并，commit `eac975cf882904f153d81a9c8f86e9763805c545`；Run #385 源码、MySQL 8、Windows/macOS/Linux、Chrome 和四平台产物验证全部通过 | 已进入 main；VPS 未部署；指标仍未接入生产数据源 |


## Batch 49 — 工程任务与风险管理真实业务（PR #79 已合并，持续开发中）

- PR #77：数据模型设计已合并；main commit `0a66ce8e964693b4fb5c81974a236c9c8ab68ee4`。
- PR #79：首批运行时代码已合并；main commit `c9db60b7d95a6d3b768504a0cc695a03b4d7eb94`。
- 已实现：MySQL 工程任务/风险模型、唯一编号、查询索引、责任人删除时置空、概率/影响范围约束、管理员任务/风险列表与创建 API、重复编号幂等、服务端任务状态流转、部署/验收证据门槛、治理驾驶舱 MySQL 实时汇总、MySQL 8 建表迁移 SQL。
- PR Run #47078682480：238 项单元/契约测试通过；MySQL 8.0.46 schema 创建成功（96 张表）；Windows/macOS/Linux/Chrome 构建和产物 manifest 校验通过。
- GitHub Release、Chrome Web Store 提交及 VPS 部署在 PR 工作流中按门控跳过；PR 合并后的 main Run #47079249667 正在执行，不能提前标记完成。
- 未完成：风险更新/关闭生命周期 API、任务/风险交互管理 UI、迁移版本台账与真实重复执行测试、运行时 API 集成测试、生产迁移及验收。
- 生产状态：未部署。迁移 SQL 尚未在 VPS 执行；必须先备份、隔离演练并取得环境所有者授权。


## Batch 49 第二阶段 — 工程任务与风险管理交互闭环（PR #80 已合并）

- PR #80 已 squash 合并 main，commit `40cd3b6ca4b25868eeeb30883f93edbcf06cff3c`。
- 新增任务编辑 API：任务名称/描述/模块/优先级/责任人/截止日期/验收标准/阻塞原因/GitHub 仓库/PR/CI URL/CI 状态。
- 责任人必须为有效启用账号；截止日期校验 ISO 格式；GitHub 仓库、PR 编号、Actions URL 和 CI 状态均做服务端校验。
- 阻塞状态必须填写原因；解除阻塞时清除当前阻塞原因。部署和验收状态仍要求证据 URL。
- 新增风险编辑与状态生命周期 API：open、mitigating、monitoring、closed；关闭必须填写处置结论并记录责任人/时间；重新开启必须记录原因。
- 工程治理驾驶舱新增任务/风险创建、编辑、状态推进、风险关闭/重新开启、逾期与风险等级显示；写操作带会话 CSRF。
- GitHub 仓库/PR/CI 为人工关联字段，尚未实现 GitHub webhook/API 自动同步；页面明确不把人工登记伪装成实时同步。
- 新增 MySQL 8 可重复执行的 Python 增量迁移；CI 在 MySQL 8.0.46 上模拟旧表结构并连续执行两次，新增字段和外键核验通过。
- PR Run #47087024707：源码与 242 项单测/契约测试通过；MySQL 8 schema 96 张表通过；增量迁移双次执行通过；Windows/macOS/Linux/Chrome 构建和跨平台产物清单验证通过。
- 生产 VPS 未部署；迁移未在生产数据库执行；GitHub Release、Chrome Web Store 提交和 VPS 部署步骤均为 skipped。
- 仍未完成：GitHub PR/CI 自动同步、责任人姓名/选择器优化、真实 API/浏览器端到端测试、迁移前备份恢复演练、生产升级和管理员验收。


## Batch 49 第三阶段 — GitHub PR/Actions 自动同步（PR #81 已合并）

- PR #81 已 squash 合并 main，commit `eb3381df25edd58d0f592143710a26dca20714c7`。
- 新增管理员专用“同步 GitHub” API 与工作台按钮；根据已登记的 owner/repo + PR 编号访问 GitHub REST API，读取 PR 状态、合并状态、head SHA、PR 更新时间及该 SHA 对应的最新 Actions 运行状态/链接。
- API 请求限制为 GitHub API 域名、校验仓库和 PR 编号、8 秒超时、响应体上限 1 MiB；可选 `ZHIXU_GITHUB_TOKEN` 支持私有仓库/更高限额。
- 同步结果写入 MySQL；不自动推进工程任务状态，避免把 PR 合并/CI 成功误判为产品部署或验收。
- MySQL 8 增量迁移扩展 PR 状态、head SHA、更新时间、最后同步时间字段；CI 旧 schema 模拟迁移连续运行两次。
- PR Run #47088711339 全部通过：源码/测试、MySQL 8.0.46 schema/迁移、Windows/macOS/Linux/Chrome 构建及产物 manifest 验证。
- VPS 部署、GitHub Release 和 Chrome Web Store 提交步骤均为 skipped；生产环境未部署。
- 仍未完成：私有仓库 Token 的生产密钥配置、GitHub 同步实机验证、浏览器端到端测试、Webhook/定时同步（目前为管理员手动点击触发）、生产备份恢复与授权上线。


## Batch 49 第四阶段 — GitHub 同步边界加固（PR #82 已合并）

- PR #82 已通过全部 PR 检查并 squash 合并；main commit `2b9c6e0c53cf9c73f4caa244fb9ec4fe8658f13e`。
- 新增 `zhixu_github_sync.py`，将 GitHub REST 请求和 PR/Actions 响应校验从 Flask 路由中独立出来。
- 固定请求目标为 `api.github.com`；仓库名和 API path 输入校验；8 秒超时；1 MiB 响应体上限；校验 JSON 结构、PR state、head SHA 和 Actions runs 结构。
- Actions 运行记录按 `created_at` 排序选择最新记录；CI 状态仅取有效枚举；外链必须是 HTTPS 且 hostname 精确为 `github.com`，拒绝相似域名。
- 同步接口仍只更新 PR/CI 元数据，不自动推进任务状态；API 失败回滚事务并返回机器可读错误。
- 新增 GitHub helper 单元测试，覆盖 API 域名/超时/Token、路径注入、超大响应、最新 Actions 记录、queued/empty runs、非法 SHA/结构和伪造外链。
- PR Run #47091120254：251 项测试通过（1 项按环境条件跳过）；MySQL 8、Windows、macOS、Linux、Chrome 构建及 Windows/Chrome 产物验证全部通过。
- PR #82 已合并；main Run #47093107312 已启动，合并后生产发布与 VPS 部署仍需单独门控验证。
- 生产 VPS 未部署；未运行生产数据库迁移；未把 GitHub 合并或 CI 成功当作线上发布完成。

## Batch 49 第五阶段 — 自动同步与运维闭环（待开发）

1. 设计受控的批量同步服务：分页/批量上限、逐任务隔离、限流退避、失败计数、最后成功同步时间；不能因单条 PR 异常中断整批任务。
2. 采用可观测的调度入口（优先复用项目现有后台任务生命周期）；多 Gunicorn worker 下必须有 MySQL 分布式锁或独立调度器，禁止每个 worker 重复执行。
3. 增加同步审计和管理员可视化：上次运行、下次运行、成功/失败/跳过数、错误分类、重试入口；Token 只从环境密钥读取，不回显。
4. 为 GitHub API helper、批量服务、锁/重试策略补充确定性单元测试和 MySQL 8 集成测试。
5. 完成后再做浏览器端到端验证；VPS cron/调度与生产密钥需经备份、权限及上线门控核验。


## Batch 49 第五阶段 — GitHub 批量同步 API（PR #83 已合并）

- PR #83 已 squash 合并；main commit `83e442344cf5dd2a52d2348894ee9a81132868b6`。
- 新增可复用 `sync_task_metadata`，单条和批量同步共用同一套 PR/Actions 数据校验；仅更新 GitHub 元数据，不改变工程任务状态。
- 新增管理员专用 `POST /api/admin/engineering/github-sync`；批量上限 20、默认 10，优先同步从未同步/最久未同步的关联任务。
- 每条任务独立事务；单条异常不终止整批；GitHub 403/429 时停止批次并返回成功/失败/跳过统计；写入逐条及批次审计。
- PR Run #47094004935：254 项测试通过（1 项按环境条件跳过）；MySQL 8 schema、Windows/macOS/Linux/Chrome 构建及 Windows/Chrome 产物校验通过。
- PR 工作流中的 GitHub Release、Chrome Web Store 提交和 VPS 部署为 skipped；PR 合并后的 main Run #47094626235 正在排队/待运行，必须另行核验。
- 未完成：MySQL 分布式租约锁、定时/周期同步、退避重试与失败队列、同步运行状态/重试 UI、Webhook、浏览器端到端测试、生产密钥配置和生产上线。
- 调度器未启用：当前项目后台任务 leader 使用本地文件锁，不可据此宣称多容器/多主机安全。先实现 MySQL 原子租约锁和过期回收，再启用自动调度。
- 生产 VPS 未部署；未运行生产数据库迁移；GitHub 合并与 PR CI 通过不等于生产上线或业务验收。


## Batch 50 第一阶段 — MySQL 分布式调度与 GitHub 自动重试（PR #84 已合并）

- PR #84 已 squash 合并 main；commit `cc0d3542e3bcbbba543a4efea945c3a1d806d455`。
- 新增 `zhixu_job_lease` MySQL 模型及原子租约工具：INSERT IGNORE + 条件 UPDATE + owner token 核验；支持获取、续租、所有者限定释放。
- 新增 MySQL 8 幂等增量迁移 v3：租约表、GitHub 同步失败计数、下次重试时间；CI 将旧结构回退后连续执行迁移两次。
- 新增可选 GitHub 后台同步调度器：每轮最多 10 条，间隔 60–3600 秒；每条任务前续租；丢失租约即停止，跨主机由 MySQL 租约互斥。
- 失败指数退避 60 秒至 1 小时；GitHub 403/429 暂停 15 分钟；成功后清除失败计数和重试时间。
- 新增管理员同步状态 API 与单任务手动重排 API；不回显 Token。
- 调度默认关闭，只有明确设置 `ZHIXU_GITHUB_SYNC_ENABLED=1` 才启动；生产环境未配置或启用。
- PR Run #47096184635 全绿：262 项测试通过（1 项环境条件跳过）；MySQL 8 Schema 与 v3 迁移双次执行通过；Windows/macOS/Linux/Chrome 构建及 Windows/Chrome 产物验证通过。
- PR 合并后 main Run #47096688042 已排队，等待主分支最终核验。
- VPS 部署、生产迁移、生产密钥配置和生产调度启用均未执行。
- 下一阶段：工程治理驾驶舱接入同步状态/失败队列/手动重试交互；随后完成 API/浏览器端到端测试，再推进教师、学校、学生、家长真实业务闭环。


## Batch 50 第二阶段 — 工程治理驾驶舱同步运维交互（PR #85 已合并）

- PR #85 已 squash 合并 main；commit `673d1a748f9cad9c6b9991a963ecbb1f10b35897`。
- 修复工程治理模板与前端脚本不匹配问题：补齐工作台、任务/风险列表及创建表单，避免 JS 因缺少根节点提前退出。
- 增加 GitHub 同步状态统计：关联 PR 任务数、自动同步启用状态、等待重试数、失败数、最近成功同步和租约到期时间。
- 增加批量同步、单任务立即重试入口；任务列表展示失败次数和下次重试时间。
- 任务 API 增加重试元数据序列化；同步状态接口对非法间隔配置回退默认值。
- PR Run #47097132648：265 项测试通过；MySQL 8 schema 通过；Windows/macOS/Linux/Chrome 构建及跨平台产物验证通过。
- VPS 部署、生产迁移和生产密钥变更均未执行。

## Batch 51 第一阶段 — 教师工作台备课/作业草稿队列（PR #86 已合并）

- PR #86 已 squash 合并 main；commit `b05972d31d71cdd67311154d25b09125336be34d`。
- 教师工作台新增本人教案草稿数量、最近 5 份教案及直接打开入口。
- 新增本人作业草稿数量、最近 5 份作业及作业中心入口。
- 数据查询按当前教师 owner_id 隔离；教案与作业区域分别受 teaching.plan / teaching.assignments 权限控制。
- 复用现有 MySQL TeacherLessonPlan / TeacherAssignment 模型，不新增表、不需要迁移。
- 新增教师工作台队列契约测试；PR Run #47100110036：265 项测试通过；MySQL 8 schema 通过；Windows/macOS/Linux/Chrome 构建和跨平台产物清单验证通过。
- 合并后 main Run #47100724499 待执行/核验；生产 VPS 未部署。
- Batch 51 后续：完善教师端作业发布、收集、批改闭环及教学日历；做权限矩阵和真实浏览器端到端测试。

## Batch 52 — 学校考勤与请假业务闭环（待开发）

1. 盘点已有 ZhixuSchoolAttendance / ZhixuSchoolLeaveRequest 模型、家长请假申请和学校管理页面，复用现有数据结构，避免重复建表。
2. 补齐学校/班主任考勤登记与批量保存 API：严格校验学校、班级、学生归属，日期/节次/状态枚举、唯一记录冲突及审计。
3. 补齐请假审批队列与审批/驳回状态流转；仅有权限的班主任/学校管理员可处理本校学生的申请。
4. 家长端可查看申请状态和审批意见；学生/家长只能访问已授权关联学生的数据。
5. 学校管理中心增加考勤概览、待审批数量、按班级/日期筛选及操作入口。
6. 补充越权、跨学校、重复登记、并发唯一键、状态机、CSRF、MySQL 8 和浏览器端到端测试。
7. 不执行生产数据库迁移或生产部署，除非通过备份/恢复演练与上线授权。


## Batch 52 第一阶段 — 学校考勤与家长请假审批（PR #87 已合并）

- PR #87 已 squash 合并 main；commit `43f47ffc6117de4e2f27e9ad33691a3cc0bf769a`。
- 新增学校考勤页面：学校管理员可管理本校班级；班主任仅可管理自己担任班主任的班级。
- 支持按日期/上午/下午/全天登记和修改出勤、缺勤、迟到、已批准请假；未选择状态的学生不被覆盖；日期限制为最近 31 天且不能晚于今天。
- 已批准请假必须覆盖登记日期和时段，才允许登记为 excused；家长端考勤汇总将 excused 归入请假并正确显示。
- 新增本校/可管理班级范围内的请假审批队列；批准/驳回记录审批人、时间和意见；驳回必须填写至少 2 个字的说明；使用行锁保护待审批状态流转。
- 学校工作区增加考勤与请假入口；复用现有 MySQL 表，无 schema migration。
- PR Run #47102681584：269 项测试通过，MySQL 8 schema 通过，Windows/Linux/Chrome 构建通过；macOS 构建任务当时处于排队状态。此前同一代码变更的 Run #47102109090 中 macOS 构建和跨平台产物验证通过；该次运行没有包含最后追加的测试文件。
- 合并后 main CI 待核验；VPS 未部署。
- 后续待办：考勤真实浏览器端到端测试、审批通知推送、按日期范围导出、批量考勤操作审计和学校端汇总分析。


## Batch 53 第一阶段 — 学生宠物图鉴与成长档案（PR #90 待 CI 验收）

- 新增 8 个主题分类，复用知序 AI 已有原创宠物目录；学校学生端从 8 个选择项扩展到 53 种原创物种，并保留 5 个旧档案别名，兼容历史 pet_code。
- 学生宠物中心改为桌面优先双栏图鉴：分类标签、宠物卡片、选中状态、专属 3D 预览、静态图片降级、昵称保存和每日自愿互动。
- 3D 预览使用现有 `Pet3D.mount` 与原有物种规则；不支持 3D 时使用知序自有静态图片或 Emoji 降级。
- 新增只读成长档案路由 `/student/pet/archive`：按当前登录学生身份与 school_id 隔离，20 条/页展示已有成长事件；不信任客户端 student_id。
- 学生角色门禁和导航已加入成长档案入口；教师班级花名册复用同一套知序宠物图像。
- 无新增数据库表和迁移；复用 `ZhixuStudentPetProfile`、`ZhixuStudentPetEvent`。
- PR #90 Run #47111809165：源码单元测试成功；MySQL 8 Schema 验证仍在运行。此前两次运行失败分别为旧页面契约文字和旧测试要求的 Pet3D 预览未保留，已修复并触发新运行。
- OurTeacher 宠物成长档案地址 `https://otf-pub-cdn.ourteacher.cc/uploads/pet_view_0713/pet.html` 当前无法从自动化读取环境访问，页面请求失败且域名解析失败；当前成长档案先按知序现有数据实现基础只读时间轴，不声称已完成逐屏对照。
- 待用户补充成长档案页面截图或 HTML 导出后，再逐项核对档案布局、字段、图表、时间轴和交互状态。
- 生产 VPS 未部署；未运行生产数据库迁移；无生产密钥或配置变更。
- 下一阶段：按《知序 AI 宠物中心体验重构规范》继续统一学生首页、成长档案、教师班级宠物工作区、家长授权只读报告与桌面端同步；补齐真实浏览器 E2E 与多角色权限验收。

## Batch 54 — 宠物中心第一交付：学生首页与社区成长档案（开发分支）

- 基于已合并 PR #90（Batch 53）继续交付，不重复建设 53 种宠物图鉴与只读成长时间轴。
- 新增学生宠物中心首页 \`/student/pet/home\`：当前宠物、物种、等级、经验进度、3D 展示、每日自愿问候、最近成长事件及统一导航。
- 学生学习空间默认入口改为宠物中心首页；图鉴、成长档案、社区成长档案形成可互相访问的导航。
- 新增 \`/student/pet/community-archive\`：按用户提供的截图实现社区成长档案卡片布局、搜索和场景介绍；使用知序现有 3D 图标资产，不复制第三方图片/源代码。
- 社区图鉴首批场景：超市、图书馆、汉堡店、甜品店、花店、邮局、学校、火车站。当前仅为场景图鉴，不伪造学生已解锁/到访状态。
- 学生角色门禁增加新路由；首页互动复用既有服务端幂等照料事件，不让客户端提交经验值。
- 待验收：CI、MySQL 8、浏览器 E2E、3D 失败降级、键盘/屏幕阅读器、教师班级入口和家长只读视觉一致性。
- 当前仅在开发分支，未合并、未发布、未部署 VPS。



## WSI01 — 知序 AI 网站智能采集中心（V1 开发分支）

- 已建立独立开发分支 feat/website-intelligence-center-v1-mainline。
- V1 采集 CLI 已纳入自动站内页面发现、分段滚动触发懒加载、弹窗内链接发现、页面标题/语义区块/导航/控件目录、图片与视频元数据（尺寸、alt、引用次数）、低风险交互状态探测、页面快照版本差异及目标页面映射任务建议。
- 安全策略：仅探测 Tab、ARIA disclosure 和声明式 modal/collapse/dropdown；购买、兑换、支付、删除、提交、保存、发布、发送、上传、授权、绑定及游戏挑战动作不自动点击；截图默认关闭，只有明确确认演示数据时才保存。
- 授权登录使用 headed 浏览器由管理员本人正常登录；不导出/持久化密码、Cookie、浏览器存储或 token；敏感 query 参数会被剔除，常见邮箱/电话会脱敏。
- 已增加策略、隐私、版本差异和开发任务生成单元测试；PR CI 待核验。
- 尚未完成：管理员后台 UI、MySQL 8 任务队列/快照元数据、Worker 进度/重试/租约锁、并排截图与像素差异、OurTeacher 首次实站采集、与宠物中心页面逐项映射及生产权限验收。
- 状态口径：当前是开发工具 V1，不代表生产后台已接入，不代表 OurTeacher 实站已成功采集，不代表已部署或验收。


## Batch 55 — 宠物成长档案月历与日期筛选（已合并 main）

- PR #97 已 squash 合并 main，commit `0526924dff3a8d9f628b545647bf67869925560c`；PR Run #47126739593 全部检查通过。
- 学生档案增加周一开始的月历、按月导航、真实事件数/有记录天数/经验摘要，以及按日筛选成长时间轴。
- 数据仅从当前登录学生、当前学校的 `zhixu_student_pet_event` 聚合；拒绝未来日期、跨月日期和无效月份；保留 20 条分页。
- 不增加业务表、SQLite 或迁移；休息、请假和无记录日期不视为失败，不扣减经验。
- 尚待浏览器端 E2E、实际页面截图验收和生产 VPS 部署。

## Batch 56 — 宠物成长徽章墙（开发分支）

- 分支：`feat/pet-growth-badges-b56`，基于 Batch 55 合并后的最新 main 创建。
- 成长档案新增 5 个正向徽章：初次相遇（1 条记录）、温暖问候（5 次自愿问候）、收到鼓励（1 次教师鼓励）、成长伙伴（10 条记录）、经验收藏家（50 点经验）。
- 徽章由真实事件与宠物档案数据动态派生，展示达成状态与进度；只读纪念，不额外发放经验，不扣减经验，不要求连续签到。
- 数据范围由登录会话确定，只读取本人及当前学校数据；不接受客户端 student_id/school_id。
- 复用现有 MySQL 事件账本，不新增表、SQLite 或迁移；新增 helper、路由契约和模板测试。
- CI 待 PR 创建后执行；浏览器端 E2E、截图验收、照片/动画相册和周/月成长报告仍待后续开发。


## WSI02 — 网站智能采集中心 V2 管理后台与 MySQL 队列（开发分支）

- 分支：`feat/website-intelligence-admin-v2`。
- 新增管理员入口和授权目标登记 UI；仅允许 HTTPS 公网 origin、精确路径白名单、授权依据与有效期。
- 新增 MySQL 8 目标、采集任务和页面快照模型及 v4 幂等迁移。
- 新增管理员 API：登记/列出/撤销目标，创建/列出/取消排队任务、请求停止运行中任务；撤销授权时自动取消 queued 任务并请求 running Worker 停止。
- 起始 URL 必须同源且匹配路径白名单；限制页面数 1–100、深度 0–5；敏感 query 过滤；所有采集任务必须明确确认演示数据；截图为单独可选项且只能在确认后启用。
- 新增隔离 Chromium Worker：MySQL `FOR UPDATE SKIP LOCKED` 领取、180 秒租约心跳、3 次退避重试、DNS 公网校验与 IP pinning、robots.txt 和同源/路径拦截、协作取消、页面元数据/指纹/截图索引入库。
- 新增管理员结果页、截图预览和 JSON manifest 下载；独立 Dockerfile/Compose Worker 服务已接入。PR CI 待最终核验；未部署 VPS、未执行生产数据库迁移、未进行 OurTeacher 实站采集。



## Batch 57 — 统一业务系统租户权限边界加固（开发 PR）

- 对统一学校访问入口 `_school_access` 增加全局身份与学校成员身份双重校验。
- 即使学生/家长账号存在错误或历史遗留的 active membership，也不得继承教师/学校管理员工作区权限。
- 非平台管理员必须具备当前学校 active membership；成员角色仅允许 teacher / school_admin；调用方指定 roles 时继续执行最小权限约束。
- 平台 admin 保留跨学校管理入口；无效/停用学校仍返回 404；未授权成员返回 403。
- 更新学校业务契约测试；复用现有 MySQL membership 表，无新表、无 SQLite、无迁移。
- CI 与合并前验证待执行；生产 VPS 未部署。


## Batch 60 — 宠物中心教师与家长成长总览整合（基于最新 main 重建）

- 将 PR #108 教师班级宠物成长总览和 PR #109 家长只读成长周报/月报，重新基于当前 main（含 PR #107 学校角色边界加固）整合，避免旧基线冲突。
- 教师统计仅限授权班级及有效在籍名单；仅展示班级汇总，不展示个人排名。
- 家长统计仅限已审核、有效监护关系及对应 student_id + school_id，时间窗口采用半开区间。
- 复用现有 MySQL 8 宠物档案、成长事件账本和成长报告 helper；无新表、无 SQLite、无生产数据重置。
- 新增教师与家长路由/模板契约测试。CI、真实浏览器回归和 VPS 部署待验收。


## Batch 61 — 宠物图鉴全物种 3D 缩略图与静态降级修复

- 宠物图鉴对没有独立静态图片的物种，使用现有知序原创 Pet3D 程序模型生成缩略图；保留已有静态图片，不用 Emoji 冒充独立美术资产。
- 选择预览在 WebGL 不可用或 3D 挂载失败时，尝试使用同一 Pet3D 模型生成透明 PNG 快照，再回退到已有静态素材/Emoji。
- 首页宠物身份卡、成长档案宠物头像对缺少静态图的物种增加 Pet3D 快照降级；首页主舞台继续使用可交互 3D。
- 图鉴按分类懒生成可见面板的缩略图，减少首屏渲染开销；保留分类切换与键盘/按钮语义。
- 不增加数据库表、不引入 SQLite、不变更 MySQL 业务数据；不伪称 58 种均有独立静态美术图。
- 新增模板契约测试；CI、浏览器截图与 WebGL 不可用环境验收待执行。


## WSI03 — Chrome 递归任务入口与采集产物一致性（2026-12-05）

- PR #136 已 squash 合并 main，commit bc488a599ddb6f521b7be5e34b55a8cab3d3b006；CI 源码、MySQL 8、扩展打包与品牌检查全部通过。
- Chrome 扩展对任意已登记 HTTPS 授权站点提供当前页语义采集，并可创建受限递归 Worker 任务；默认 30 页/3 层，范围由后端重新校验。
- Worker 不继承浏览器登录态；登录后才能访问的页面仍需在授权浏览器会话内逐页采集。不得导出 Cookie、密码或令牌。
- 新发现问题：每页 JSON 曾在 content_modules/layout_signature 派生前写盘，导致单页 JSON 与 manifest 记录不一致；本批修复并加入回归测试。
- 真实 OurTeacher 实站采集、浏览器会话多页发现、并排截图/像素差异、宠物页面映射与生产部署仍未完成。


## Batch 62 — 学生宠物八阶段成长形态预览（mainline rebase）

- 成长档案新增 8 个官方形态阶段卡片，复用 lqpet.py 的 ART_TIER_LEVELS / forms3d，不另造等级阈值。
- 服务端按当前学生 pet_code 生成 8 个 Pet3D look；前端通过 Pet3D.snap 与 IntersectionObserver 懒渲染。
- 当前已达到阶段明确标识；未达到阶段仅为预览，不提前解锁、不修改经验、不写入成长账本。
- 继续使用现有 student_id + school_id 认证作用域；无新表、无 SQLite、无迁移。
- 视觉一比一验收仍需 OurTeacher 同视口授权截图；此批只交付八阶段成长形态功能与渲染，不宣称像素级一致。


## Batch 63 — 学生宠物正向互动闭环

- 学生宠物首页提供自愿打招呼、喂食、玩耍、清洁、聊天互动。
- 每种非问候互动每天最多记录一次，使用学生/学校作用域和唯一来源键幂等写入。
- 打招呼沿用现有每日 +1 成长经验规则；喂食、玩耍、清洁、聊天仅写入零经验陪伴事件，不增加可兑换积分。
- 首页和成长档案将零经验陪伴事件显示为“陪伴记录”，不显示为奖励。
- 不设置连续签到、惩罚、衰减、负经验或扣除；无需新增表，继续使用 MySQL 现有事件账本。


## 2026-12-05 — WSI-17 evidence-derived browser page understanding

- Chrome session capture now records navigation landmarks and structural DOM hints for forms, tables, grids and article content.
- Backend reuses the shared evidence engine to derive site-native module labels, generic page archetypes, confidence and classification evidence.
- Removed the duplicate legacy extension capture channel; one shared background extractor now serves current-page and recursive session capture.
- Runtime acceptance still requires an authorized browser session; source and CI checks alone do not mark live-site capture complete.


## 2026-12-05 — WSI-18 URL preflight and authorization-state clarity

- Replaced the misleading natural-language capture label with a URL-first capture plan.
- Added origin/path/page-limit/depth preview and explicit new, expired, out-of-scope and authorized states.
- Prevents duplicate registration confusion for expired/disabled origins and never auto-expands path authorization.
- Sanitizes sensitive query keys before creating the task; no pre-authorization target fetch.
