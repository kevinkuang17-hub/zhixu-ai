# 知序 AI 网站智能采集中心实施总台账

> 唯一当前状态台账。历史计划仅供追溯，不得复制成新任务。代码已提交不等于功能已交付。

## 状态定义
- **已有基线**：仓库已有实现，禁止重复开发。
- **分支已提交**：代码在 PR #173，尚未合并/部署。
- **待验证**：需 CI、MySQL 集成或真实网站验收。
- **未完成**：确实缺少的能力。
- **生产已验收**：CI、部署、健康检查及授权站点验收全部有证据。

## A. 已有基线（禁止重新开发）

| 能力 | 代码证据 | 后续动作 |
|---|---|---|
| 管理员站点授权登记、启停及路径前缀 | lq_sys.py targets API | 只补授权缺陷 |
| MySQL 采集任务与页面记录 | ZhixuWebsiteCaptureJob/Page | 只补字段/索引缺口 |
| 常规 Playwright Worker | tools/zhixu_website_worker.py | 与扩展统一职责 |
| Worker 租约、心跳、重试、取消 | heartbeat_loop/claim_next_job/_schedule_retry | 复用 |
| Manifest、质量诊断、采集报告 | ingest_manifest/build_capture_report | 补证据覆盖 |
| DOM、语义区块、导航、控件采集 | tools/reference_site_capture.py、扩展 wsiReadPage | 补覆盖率 |
| 页面布局树、结构理解、布局签名 | _derive_layout_tree/_derive_structural_understanding/_layout_signature | 不重写 |
| 图片、懒加载、srcset、媒体资源清单 | 扩展资产清单及测试 | 补资源关系 |
| 资源与 DOM 上下文关联 | asset_component_summary/assetContext | 补共享资源识别 |
| 页面映射、结构比较、视觉比较入口 | lq_sys.py page-mapping/compare/visual-compare | 做端到端验收 |
| Feature gap 与工程任务入口 | feature-gap-tasks/development-tasks、Worker 自动任务生成 | 验证证据关联 |
| 站点监控调度基础 | schedule_due_monitor_jobs/record_monitor_result | 补变化触发复采 |
| 浏览器采集扩展与授权检查 | chrome-extension/website-intelligence | 只调整协议 |

## B. PR #173 分支已提交（不重复开发，继续验收）

| 能力 | 批次 | 状态 |
|---|---|---|
| 同站点活动任务幂等 | WSI-54A | 待 MySQL 并发验证 |
| 后台派生同源页面子任务 | WSI-55 | 待集成验证 |
| 后台领取页面任务 | browser-capture-tasks/next | 待并发验证 |
| 扩展按后台 URL 导航并回传 task_key | portalClaimBrowserTask | 待真实浏览器验证 |
| 常规 Worker 排除扩展专属任务 | trigger_type 过滤 | 待集成验证 |
| 授权撤销/过期和管理员取消 | 领取端取消、回传端校验 | 待集成验证 |
| 失败页面计数与部分完成状态 | failed_count/partial | 待 UI 验证 |
| 浏览器任务租约续期 | WSI-56 | 最新提交，CI 待验证 |

## C. 真正未完成的能力

### P0 自动采集闭环
1. **通用 URL intake**：最新分支已新增服务端 `/url-intake`，执行 URL 规范化、授权 origin/path 匹配、任务创建和活动任务幂等；未知 origin 只返回待授权，不自动登记或访问。仍需 CI 和真实多站点验证。
2. 统一批次模型：统一关联 Playwright 与登录态扩展页面任务，记录 discovered/queued/running/succeeded/failed/rejected 计数。
3. 统一调度器：Worker 作为业务状态机唯一写入者；扩展只领取浏览器请求并回传证据。
4. 可靠租约：续租、过期回收、并发领取、重复回传幂等、中断恢复。
5. 页面发现：同源链接、SPA 路由、分页、懒加载入口；未观察页面明确标记。
6. 登录态与无登录态统一编排。
7. 交互状态覆盖：安全只读探索，不触发购买、提交、删除等动作。
8. 多视口采集：桌面、平板、手机形成可比较证据。
9. 跨域待授权引用：授权前不访问，授权后按独立 target/path scope 纳入批次。
10. 自动复采：变化触发新批次，保留版本关系并比较页面、布局、素材和交互状态。

### P0 分析与验收闭环
11. 页面分类与导航关系聚合，输出完整页面树。
12. 参考页与知序 AI 目标页自动候选映射并允许人工确认。
13. 结构、布局、资源、视觉差异报告均引用证据。
14. 开发任务去重、优先级排序，附验收标准及证据链接。
15. 开发后自动复采并比较；未通过项关联原任务，不生成重复任务。

### P1 运行治理
16. 多站点并行调度、站点级限流、失败隔离和配额。
17. 采集质量看板：覆盖率、成功率、失败原因、未观察项、资源完整性。
18. 历史版本和素材资源索引。
19. 授权、安全审计和数据保留策略。
20. 定时监控、变化触发复采、暂停恢复和通知。

## D. 验收门槛
- 代码：改动已提交 PR。
- CI：Python、扩展、模板、单测、MySQL schema 检查通过。
- 集成：MySQL 8 并发领取、租约续期/过期、重复回传、授权撤销、取消和重试通过。
- 浏览器：已登录管理员会话下完成真实授权网站采集。
- 多站点：至少两个不同 origin 授权测试站点验证，越权站点被拒绝。
- 生产：部署后检查容器、健康接口、任务/页面记录和扩展下载版本。
- 只有全部门槛通过才标记生产已验收。

## E. 最近批次
- WSI-54A：单站点活动任务幂等。
- WSI-55：后台派生页面队列、扩展领取、task_key 回传、授权取消和失败计数。
- WSI-56：浏览器任务租约续期。
- PR：https://github.com/kevinkuang17-hub/zhixu-ai/pull/173
- 分支：feat/wsi-backend-orchestrated-capture-b54
- PR 合并、VPS 部署和授权站点验收尚未完成。

## F. 最终交付四阶段状态（2026-12-06）

| 阶段 | 交付范围 | 当前证据 | 状态 |
|---|---|---|---|
| 1. 自动采集任务闭环 | URL intake、授权匹配、任务幂等、后台派发、扩展回传、租约续期、取消/重试、批次统计 | PR #173 最新代码提交 `5ca76402b5a71520a6feeffedce0332512ee1de7`；前一完整 CI run `47654349548` 的源码、MySQL 8、Chrome、Windows、macOS、Linux 和产物验证均通过；新增未知状态防误报修复的 CI run `47654683252` 源码与 MySQL 8 检查已通过，跨平台构建仍在运行 | **代码/CI 通过；仍待真实浏览器与生产 MySQL 验收** |
| 2. 整站采集与页面树 | 多层页面发现、SPA 路由、页面关系、资源、交互状态、失败页与未观察范围 | Worker/扩展已有实现及回归测试；递归批次报告现统计 root 与 child job 的 queued/running/succeeded/failed/cancelled | **代码基线存在；待授权双站点端到端验收** |
| 3. 智能分析与开发闭环 | 页面分类、参考页映射、结构/布局/资源/视觉比较、开发任务去重、复采回归 | 现有比较、Feature Gap、工程任务和验证采集入口 | **待逐项验证证据链和重复任务行为** |
| 4. 生产发布与验收 | PR 合并、版本发布、VPS 部署、健康检查、扩展安装、MySQL 任务记录和授权站点实测 | CI 部署和 Release job 在 PR 检查中按工作流条件跳过；PR #173 仍为 Draft | **未交付** |

### 2026-12-06 后续回归修复
- 提交 `225d522c7e4d591c87c594136d719fec66f8bca8` 修复批次总体状态测试的过期断言；CI run `47654349548` 全部必需源码、MySQL 8、Chrome、Windows、macOS、Linux 和构建产物检查通过，Release/Deploy 在 PR 检查中按条件跳过。
- 提交 `d65064fd31cab23c94148883b890d532329b440f` 与 `5ca76402b5a71520a6feeffedce0332512ee1de7`：未知/未来任务状态不再被错误显示为“全部成功”；最新 CI run `47654683252` 的源码单测、MySQL 8、JS、扩展打包步骤已通过，跨平台构建仍在运行。
- 批次报告只在所有任务状态均为已知且成功时显示“全部任务完成”；未知状态按部分完成处理，避免漏算新状态。
- 新增 SPA History API 运行时观察：在授权页面加载前安装只读观察器，记录同源 `pushState`/`replaceState`/`popstate`/`hashchange` 路由转移；仅保存路径，不保存查询字符串；不点击控件、不提交表单。观察结果写入页面 `spa_route_transitions` 证据字段。
- 新增回归测试 `test_reference_capture_observes_spa_history_transitions_without_executing_controls`；提交 `18188ebf0adf91f110a0b27241f1c8b1c27dd4ba`、`48bfb93ed94cc27cfb4bddcfceb7db4aa6fdb328`；待最新 CI 验证。

### 本次新增的批次报告规则
- 批次总量同时包含根页面已持久化任务与后台创建的全部子任务。
- 根任务通过页面记录的 `job_id` 关联；子任务通过 `X{crawl_group}-` 任务键关联。
- 批次统计分别显示 queued、running、succeeded、failed、cancelled；pending 为 queued + running。
- 页面证据数量只代表观察到的结构，不作为完整度或视觉验收通过的替代指标。

### 生产验收禁止跳步
- PR CI 通过不能替代 VPS 部署。
- Release 构建成功不能替代浏览器扩展安装与登录态采集。
- 至少两个不同授权 origin 需要完成真实采集；越权 origin/path 必须被拒绝。
- 需要验证 MySQL 8 并发领取、租约过期恢复、重复提交幂等、授权撤销、取消和失败重试。
- 只有部署、健康检查、真实任务/页面记录和授权站点采集全部有证据，才允许标记“最终交付完成”。

### SPA 路由发现补强（2026-12-06）
- 已将观察到的同源 SPA History 路由转移纳入常规递归采集 frontier，统一经过 URL 规范化、授权 origin/path、最大深度、页面上限和去重检查；不符合范围的路由不会派发。
- 页面报告记录 `queued_route_count`，页面 JSON 与 manifest 保持一致。
- 新增测试 `test_reference_capture_queues_observed_spa_routes_through_authorized_frontier`。
- 相关提交：`f6d7f3b37cb2437eade032824f63190825effc4f`、`ff854d9432d384fb6c82db099a22b88cb8ffe120`、`671109e7665d088db5b74d4719511a430fb28fec`；等待最新 CI 完成后更新验收状态。

### 2026-12-06 CI 回归处理
- CI run `47655372414`：MySQL 8 schema 通过；源码测试 590 项中 589 项通过、1 项失败（1 项跳过）。唯一失败为断点续采测试仍查找旧的 `enqueue_discovered(target)` 字符串，与新的来源标记入队逻辑不一致。
- 已提交 `a4300bf846b556aad0c2d6050dbaf8ff3d3cddbd`，将断点测试改为验证通用入队调用、来源标记及 SPA 路由队列证据；最新 CI run `47655607437` 正在执行，尚未宣告通过。

### 2026-12-06 SPA 路由入队安全补强
- 新增纯函数 `spa_route_event_url`：只接受字典事件和绝对站内路径，拒绝协议相对 URL、外部绝对 URL、反斜杠及控制字符；统一通过 `normalize_discovery_url` 清理敏感查询参数，并核验 origin 一致。
- 递归采集器现在通过该函数构造 SPA 路由目标，再统一交给 `enqueue_discovered` 执行授权路径、深度、页面上限和去重检查。
- 新增测试 `test_spa_route_event_targets_are_canonicalized_and_reject_unsafe_paths`，覆盖 hash 路由、敏感参数清理和恶意路径拒绝。
- 相关提交：`e0f71bd102ca81b4a04212f0dcde564bec544ff9`、`fc369c3aa1b2001d94f7e27742d36ca66b962517`、`8a0e950c4084e9ef08c1f8d878f2a0a55b97355f`、`46c5acc9ca27a26dc1e6991c8db7afb10a9c9fa7`。
- CI run `47655970264` 对应测试提交 `8a0e950c4084e9ef08c1f8d878f2a0a55b97355f`，当前正在运行；类型守卫追加提交后仍需以其最新 CI 结果为准。

### 2026-12-06 自动分析闭环单元测试补强
- 为纯函数 `build_auto_engineering_tasks` 增加确定性与证据边界测试：同一采集输入生成稳定任务键；仅将可用页面用于结构摘要；未完成/需登录页面生成覆盖率复核任务；明确禁止将参考站点功能直接认定为目标产品缺失。
- 为 `evaluate_feature_gap_resolution` 增加部分解决与证据质量不足测试：只对 reference/target 均为 usable 的页面比较；部分匹配必须返回 found/remaining 清单；低质量页面必须返回 inconclusive，不得误报已解决。
- 新增测试：`test_auto_engineering_tasks_are_evidence_backed_and_deterministic`、`test_feature_gap_resolution_requires_usable_evidence_and_reports_partial_state`。
- 提交：`6a9785d5290f1e7114d1783e7c1c3155b1d7199f`、`a0d953d39458e17081a374a1dd516fbffcdc0ab6`。CI run `47656449237` 正在执行，待最终结果确认。

### 2026-12-06 第三阶段证据链回归补强
- 新增安全断点续采纯函数测试：仅保留授权 origin/path 下的 frontier URL；重复 URL 去重；非法深度、越权父页面、站外 URL 与协议相对 URL 不进入续采队列。
- 新增页面映射验收测试：目标 URL 必须精确匹配且页面质量为 usable 才能形成 candidate_resolved；缺页或低质量页面均为 inconclusive，并保留剩余数量。
- MySQL 8 集成流水线增加真实租约所有权验证：并发领取后只有实际 worker owner 可更新进度；非 owner 被拒绝；租约过期后旧 owner 更新被拒绝；随后由新 worker 恢复任务。
- 新增测试：`test_frontier_continuation_keeps_only_deduplicated_authorized_urls`、`test_page_mapping_resolution_requires_exact_usable_target_page`。
- MySQL CI 扩展验证：使用实际 MySQL 8 与并发线程执行 worker claim/progress/recovery，不再仅依赖静态 SQL 字符串断言。
- 代码提交：`db7daf3d953d08b5a162002c3456ed739542c38d`、`a8a0f75591953959438a7ec1fab089231844f428`、`0220d922e0440c0949265feb4dd32f00f70af99c`；等待新 CI 完整结果。

### 2026-12-06 MySQL 8 重试状态机集成验收补强
- 在 MySQL 8 真实集成步骤中扩展任务状态验证：第 2 次尝试失败后进入 queued 并写入 page_timeout 与 next_attempt_at；同一已释放租约不得重复安排重试；到达第 3 次尝试后必须转为 failed 并写入 finished_at。
- 覆盖真实数据库中的 worker claim → retry backoff → re-claim → attempts exhausted 状态迁移。
- 提交：`f80c3251b0ee29e9c76b824fe376dc3e356ffea4`；待 CI 完成。

### 2026-12-06 MySQL 8 自动工程任务幂等验收补强
- 在 MySQL 8 集成步骤中使用真实工程任务表调用 `persist_auto_engineering_tasks` 两次：首次必须生成一条站点映射审核任务和一条覆盖率复核任务；第二次必须新增 0 条；数据库最终只保留两条唯一任务。
- 验证任务生成与数据库唯一键幂等行为，不以纯函数返回值代替真实持久化。
- 提交：`15227bd42fd9511494df8859d3f3251a2ba9f9e2`；待 CI 验证。

### 2026-12-06 最新批次 CI 验收结论
- CI run `47657933516` 对提交 `930166a4898490da4143ae55eb4f88990ab89906` 全部必需检查通过。
- 源码测试：595 项通过，1 项按预期跳过；MySQL 8 Schema/迁移及真实队列集成通过。
- MySQL 8 集成覆盖：并发 worker 不重复领取；仅当前 owner 可更新进度；过期租约禁止旧 owner 更新；过期任务可由新 worker 恢复；重试退避、最大尝试次数终止、自动工程任务数据库幂等写入均通过。
- Chrome 扩展 ZIP、Windows 安装包、Linux AppImage、macOS DMG 和构建产物完整性检查通过。
- CI 中 VPS deploy 与 GitHub Release job 均按 PR 条件跳过；不能据此声称已部署或已发布。
- PR #173 继续保持 Draft；真实授权双站点端到端采集、真实浏览器扩展回传、参考页/目标页复验和生产部署仍是最终验收门槛。
- 下一步不再增加重复模块：集中完成授权站点端到端验证与受限生产发布准备。

### 2026-12-06 WSI 真实浏览器采集 E2E 验收门禁
- 新增 `tests/test_reference_site_capture_browser_e2e.py`：使用真实 Chromium + Playwright，对本地合成的两个独立授权 origin 执行整站采集；测试不访问 OurTeacher 或其他真实第三方网站。
- 覆盖首页/子页面发现、第二授权 origin 页面、Sitemap 页面、SPA History 路由、弹窗安全探测、图片素材清单、三种响应式视口和越权站点拒绝；检查 manifest 落盘与采集记录一致。
- 新增独立 GitHub Actions job `wsi-browser-e2e`，安装隔离的 Playwright Chromium 并执行真实浏览器测试；GitHub Release 和 VPS deploy 均增加该 job 为硬依赖，避免只有静态契约测试通过就发布。
- 该 E2E 使用合成页面，只能证明通用采集器浏览器执行链路；不能代替用户授权的真实网站登录态扩展测试，也不等于生产环境验收。
- 提交：`5b3fec052740c270e1fc11de4d75108f1ce38180`、`2bf81dec83f28e603d05b79b98fb6853b79cd051`、`75ef896611ca810e301fe8a7945217e04d1fef7a`、`2c7691674a3404a4f46bf224d4f916df79efb6a9`；等待 CI 执行与必要修复。

### 2026-12-06 真实 Chromium 整站采集 E2E 通过
- CI run `47660402929` 对提交 `187af69209bc62684c4e0b2104005e6b791559ce` 全部必需 job 通过。
- 源码测试：596 项测试执行，当前流水线通过；MySQL 8 schema/迁移检查通过。
- 新增独立 Chromium E2E 使用本地合成的两个授权 origin，真实执行 Playwright 页面采集，验证首页/子页、Sitemap、SPA History 路由、弹窗状态、图片素材、响应式视口与外部待授权链接；未访问越权站点。
- Windows、macOS、Linux 桌面构建，Chrome 扩展打包及 Windows/Chrome/macOS/Linux release manifest 产物完整性校验全部通过。
- Release 与 VPS deploy job 在 PR 分支按预期跳过；没有生产部署、正式 Release 或真实第三方站点访问。
- 该 E2E 是合成站点浏览器验收，不替代真实用户授权网站的登录态扩展领取/回传与参考站点/目标站点差异复验。



## G. 2026-12-07 最新主线与集成批次

- PR #174 已合入 main：结构质量门禁与采集报告/Manifest/数据库质量状态一致性修复。
- PR #176 已合入 main：Worker 镜像构建优化、部署前受管理发布文件清理；CI run `47765314095` 的源码、MySQL 8、Windows、Chrome、macOS、Linux 和产物完整性检查全部通过；VPS deploy 与 GitHub Release 在 PR 检查中按条件跳过。
- PR #173 未直接合并：旧分支与 mainline 在 8 个后续主线提交上发生重叠。保留其功能证据，但改为从最新 mainline 受控移植，避免覆盖结构质量门禁、部署修复和现有素材关联功能。
- PR #177（`feat/wsi-backend-orchestrated-mainline`）集成：服务端 URL intake 与活动任务幂等；后台派生子页面任务；扩展后台领取、续租、回传；授权撤销/过期、管理员取消、失败计数和批次状态；SPA History 路由观察与授权 frontier；真实 MySQL 8 并发领取/租约/重试/任务幂等集成；合成双 origin Chromium E2E；只读生产验收脚本；扩展 Service Worker 编排测试。
- PR #177 的扩展编排测试使用实际 `background.js`，通过确定性的 Chrome/Portal API mock 检查页面领取、导航、续租、证据回传和领取下一任务。它是集成测试，不应标记为真实浏览器扩展登录态验收。
- **尚未生产验收：** 真实 Chrome 扩展安装、管理员登录态、真实授权双站点采集、生产 MySQL 队列记录、页面/交互/素材证据与目标站点差异复验、VPS 备份回滚和健康检查。
- **阶段门禁不变：** 上述生产验收未全部通过前，不开始宠物中心完整复刻开发。


### 2026-12-07 VPS 只读生产验收与 Run #1452 部署状态
- 用户在 VPS 执行从最新 main 提取到 /tmp 的 `ops/verify-wsi-production.sh`，只读检查全部通过：Docker Compose 配置；zhixu-mysql、zhixu-ai、zhixu-wsi-worker 均 healthy；本机应用与公网 HTTPS 健康；MySQL 8.0.46 与 3 张 WSI 核心表；MySQL 3306 未发布宿主机；WSI Worker 启动；每日备份定时器 active。
- 本次检查确认的运行版本仍为 `0.9.1`，不是新发布版本；脚本提示真实授权站点登录态扩展采集、页面差异复验及人工业务验收尚未覆盖。
- GitHub main 当前提交：`dff785c119ff5257bb7b1db4c60b4c05c76c50a2`。Push CI run `47784491823`（Run #1452）：源码、MySQL 8、Windows/macOS/Linux 构建、Chrome 扩展、合成 Chromium 双 origin E2E 和 GitHub Release 均通过。
- Run #1452 的 VPS 部署 job 已完成下载 Windows/Chrome 构建、生成并验证 release manifest、准备版本归档、配置受限 SSH、上传部署包；截至记录时 `Deploy with backup and automatic rollback` 正在执行，尚无成功结论。
- **当前判定：** 基础设施只读生产检查通过；新版本生产部署等待 Run #1452 最终结果；真实登录态扩展闭环及真实双授权 origin 验收未完成；不得标记 WSI 最终交付，也不得启动宠物中心完整复刻。


### 2026-12-07 PR #179 合并与部署备份临时停用
- PR #179 已 squash 合并至 main，合并提交 `27d8600ed1040ea2a7f9312c93dc61f2c19932dd`。
- PR 检查 Run #1456 全部必需检查通过：源码、MySQL 8 schema、合成双 origin Chromium E2E、Windows/macOS/Linux 构建及 Chrome 扩展打包。
- 发布安装逻辑改为依据 `release.json` 精确复制 manifest 指定的 Windows 安装包、blockmap、checksum、latest.yml 及 Chrome/WSI 扩展 ZIP，并在最终目标目录做明确校验。
- 按用户明确要求，暂时跳过部署前代码/运行数据归档、部署前 mysqldump 及依赖这些归档的自动回滚。该临时模式不删除或迁移 MySQL、`data/`、采集结果或已有业务数据备份。
- 用户在 VPS 手动清理了 `/opt/zhixu-ai-cicd-backups` 下 12 个旧 code/runtime tar.gz，并清理失败部署残留的 `predeploy-mysql-*.sql`；清理后部署归档目录约 4KB，`/opt/zhixu-ai/app/data/backups` 仍保留约 851MB，未删除。
- 合并后 main push workflow Run #1457（commit `27d8600e`）已触发；截至台账更新时源码及 MySQL 8 检查仍在执行，VPS deploy 尚未开始/完成。
- 生产环境仍待确认：新版本是否成功部署、容器镜像版本、生产 /healthz、真实 Chrome 扩展已登录会话领取/续租/回传，以及两个独立授权网站的页面/弹窗/Tab/素材/版本差异验收。
- **当前阶段门禁：** WSI 未完成真实生产验收，不启动宠物中心完整复刻。PR CI 合成双 origin E2E 通过不等于真实第三方网站验收。
### 2026-12-07 WSI-57 — 结构采集授权与演示数据确认边界统一

- 仅采集脱敏 DOM、布局、导航、控件与资源元数据的浏览器扩展流程，只要求管理员明确确认网站访问授权；不再要求操作者确认页面仅含演示数据。
- 扩展回传 `demo_data_confirmed=false`，后端浏览器采集记录及自动派生的结构任务明确保持 `screenshots_enabled=false`、`demo_data_confirmed=false`，不得以默认值或自动勾选伪造确认。
- 截图持久化仍是独立能力：只有明确启用截图且明确确认演示/测试数据时才允许保存；结构采集路径不接受截图参数，也不因结构采集授权而获得截图授权。
- 保留管理员角色、HTTPS origin、有效授权期限、精确路径前缀、CDN 独立登记、payload 上限、元数据字段白名单和脱敏校验。
- 回归测试覆盖扩展 UI 不显示演示数据必选框、消息仅要求网站授权、API 不要求演示数据确认、采集记录不声明截图确认。
- 本批代码与 CI 检查通过不等于生产部署或真实授权网站验收；仍须在部署后验证扩展安装、管理员会话、任务领取/续租/回传及 MySQL 页面证据。
### 2026-12-08 WSI-58 — VPS 部署入口版本一致性与发布文件安装诊断

- 已从 main push Run #1457 的部署日志确认：CI 成功下载 Windows/Chrome 构建产物、生成并校验 release.json、上传 source/assets 归档；VPS 在安装源码后，对 `/opt/zhixu-ai/app/static/updates` 执行最终 manifest 校验时找不到 Windows 安装包，随后触发部署失败处理。
- 生产环境同时存在仓库部署脚本 `ops/zhixu-deploy-root.sh` 与系统入口 `/usr/local/sbin/zhixu-deploy` 两份脚本。系统入口可能早于仓库版本，导致本次执行的部署流程与发布归档中的脚本不一致；当前生产容器仍为 0.9.1，下载目录只有旧 Chrome ZIP。
- CI 增加部署前 SHA256 一致性门禁：从本次 source archive 读取 `ops/zhixu-deploy-root.sh` 的摘要，与 VPS `/usr/local/sbin/zhixu-deploy` 比较；不一致则在执行部署前终止。新增回归测试保证该检查先于部署命令执行。
- 新版部署脚本输出发布源目录、最终 Windows/Chrome 文件清单和部署目录，发布校验异常包含目录与文件清单；用于定位归档、复制和最终目录之间的差异。
- 生产升级前仍需先只读核对两个部署脚本的 SHA256；只有 CI preflight 通过，才可执行受控部署。禁止绕过 SHA256 门禁直接运行部署。
- 生产 WSI 历史 8 个任务中 4 个 succeeded、4 个 failed，失败码为 `capture_quality_too_low`。需读取对应 manifest/capture_report，区分正文证据不足、SPA 未渲染、登录态要求、路径范围或页面发现限制，再针对真实原因修复；不得简单降低质量阈值或将失败任务强制改为成功。
- PR #185 的分支 Worker 已移除所有任务通用的 `demo_data_confirmation_required` 门槛，只保留截图启用时的独立确认；生产 0.9.1 Worker 尚未包含该修复，必须在合并和部署后验证结构任务可以执行且截图仍默认关闭。
- CI、代码提交、发布产物构建均不等于生产部署或真实站点验收。
### 2026-12-08 WSI-59 — 历史失败任务根因分类与生产版本证据

- 用户提供的生产报告显示历史 8 个任务中 4 succeeded、4 failed；失败不是统一的结构质量不足。
- `WSI-2AB5BBFEB1CA8899` 的 manifest 显示 `http_error` / HTTP 404，入口为 `/uploads/pet_view_0713` 目录地址；`WSI-5A37512C0557FEB5` 同为目录地址 HTTP 404；`WSI-55D68E434B92997C` 的入口 URL 尾部含空格及 `4.`，返回 HTTP 404；`WSI-1301083698307FB0` 对应 `robots_disallowed`，必须尊重站点 robots 规则，不可绕过。
- 历史成功任务 `WSI-C9436FD61FA6636B` 采集到 pet.html 的文本模块，但资源清单、链接、标题结构等证据不完整；任务 succeeded 不能替代完整站点验收。
- Worker 新增 `classify_capture_failure()`，将全体记录均为 robots 拒绝、HTTP 404/410、其他 HTTP 错误、登录要求、结构不完整分别写入可行动的 error_code；不降低 `assess_page_structural_quality` 阈值，也不把失败改为成功。新增对应回归测试。
- 生产只读输出证明 `/opt/zhixu-ai/app/ops/zhixu-deploy-root.sh` 与 `/usr/local/sbin/zhixu-deploy` SHA256 完全一致（两者均为 `37aaf3e5d44d1307965a3ee4174ed12651abab82703478b8b398a59be5f16bfe`）。因此“生产系统部署入口与仓库脚本不一致”不是当前已证实根因；之前的推断撤销。仍需根据 Run #1457 完整失败日志及 release archive 内容追查发布文件缺失发生在哪个环节。
- 生产宿主机与 Worker 容器内 `tools/zhixu_website_worker.py` SHA256 一致（均为 `815f76a9d1ec2b9123195076e2d25f7e27f912045de2c350da2aeacd514d55bc`），但该源码仍包含通用 `demo_data_confirmation_required` hard gate；当前 PR 分支已移除通用 gate，仅在截图启用且未确认时拒绝。文件一致只证明容器与宿主机同步，不代表它们已更新至 PR 修复版本。
- URL intake 必须继续拒绝含内部空白的 URL；不得静默删除 `4.` 等字符或猜测页面地址。404 任务应提示提交完整可访问页面 URL。robots 拒绝只能由站点方调整 robots/授权范围，或由其允许的正常登录浏览器扩展路径采集，不可绕过。
- 新代码提交和 CI 通过不等于生产部署；PR 合并、发布文件安装、Worker 规则升级及真实授权站点验收仍分别验证。
### 2026-12-08 WSI-60 — Run #1457 发布复制阶段的日志证据补充

- 重新读取 Run #1457 VPS deploy job 完整日志：incoming assets archive 结构检查通过（11 entries），incoming `release.json` 与 Windows/Chrome 构建产物哈希验证通过；源码同步后直接执行 `/opt/zhixu-ai/app/tools/release_manifest.py /opt/zhixu-ai/app/static/updates --verify`，Windows 安装包匹配数为 0，触发部署失败与回滚尝试。
- 该次失败日志未出现当前仓库部署脚本复制阶段应输出的 `RELEASE_ASSET_ROOT`、`FINAL_WINDOWS_FILES`、`FINAL_CHROME_FILES` 等诊断行，说明失败时执行的部署逻辑没有完成（或没有进入）manifest 驱动的发布文件复制步骤。该证据支持“失败当时运行的系统部署入口与期望发布脚本不一致/过旧”，但不能仅凭现在的 hash 还原当时入口内容。
- 用户随后提供的当前只读 SHA256 显示仓库脚本与 `/usr/local/sbin/zhixu-deploy` 已完全一致；因此当前入口已同步，但这不证明 Run #1457 失败时也一致。下次发布仍以 CI 对本次 source archive 中脚本与 VPS 系统入口的 SHA256 preflight 作为硬门禁，并检查复制阶段日志必须包含最终文件清单。
- 不得在未验证本次发布文件已复制到 `static/updates/windows` 与 `static/updates/chrome` 前重启应用或宣称部署成功。
