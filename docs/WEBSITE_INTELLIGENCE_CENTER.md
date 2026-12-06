# 知序 AI · 网站智能采集中心

更新：2026-12-05  
状态：管理后台、MySQL 队列、隔离 Worker、Chrome 登录态多页后台采集、截图视觉对比、差异任务闭环及最终验收报告均已进入 main。真实 OurTeacher 与第二个独立网站的线上采集验收仍需在用户授权的浏览器会话中执行；代码合并不等于实站采集完成。

## 1. 产品定位

将原「授权参考网站采集器」升级为知序 AI 内部长期使用的「网站智能采集中心」。它服务于产品、设计、研发和验收团队，不是面向公众的 URL 代理。

工作流：授权参考站点 → 自动发现页面 → 结构/资源/交互采集 → 版本快照 → 映射知序 AI 页面 → 差异与开发任务 → 人工验收。

## 2. V1 能力范围

- 自动发现页面：从已登记入口按站内链接逐层发现，严格限制域名、路径、页面数和深度；按视口分段滚动触发懒加载，并发现安全探测状态中出现的站内链接。
- 结构采集：页面标题、标题层级、语义区块、导航链接、控件标签、视口与页面尺寸。
- 资源清单：图片/视频/媒体来源 URL、类型、尺寸、alt、引用次数；只登记元数据，不下载或镜像素材。
- 交互目录：记录按钮、标签、筛选器、菜单、折叠区、弹窗触发器及安全探测结果；记录滚动位置、页面高度和弹窗内可访问链接。
- 安全状态探测：只探测语义 Tab、ARIA disclosure、声明式 modal/collapse/dropdown 等低风险 UI 控件；业务提交、购买、兑换、删除、发布、保存等操作一律不自动点击。
- 版本差异：通过 --compare-to 比较两次采集的页面增删改、标题和控件变化。
- 开发任务建议：结合 --target-manifest 与映射 JSON，生成目标页面缺失、区块/交互待核对、素材授权审查等任务；只生成待审任务，不自动修改应用代码。
- 授权会话：可用 headed 浏览器让管理员在浏览器窗口内自行登录；密码、Cookie、LocalStorage、SessionStorage 和 token 不导出、不保存。

## 3. 运行方式

安装可选依赖：

    python -m pip install -r requirements-reference-capture.txt
    python -m playwright install chromium

仅采集明确获授权的站点与路径：

    python tools/reference_site_capture.py --start-url 'https://example.com/pet/' --allow-origin 'https://example.com' --path-prefix '/pet' --max-pages 30 --max-depth 2 --probe-interactions --max-interactions 8 --max-scroll-steps 12 --output ./artifacts/reference-pet

如页面需要登录，由管理员自行在可见浏览器窗口完成正常登录：

    python tools/reference_site_capture.py --start-url 'https://example.com/pet/' --allow-origin 'https://example.com' --headed --wait-for-manual-login --probe-interactions --output ./artifacts/reference-pet

只有在使用演示/测试数据、确认截图不包含真实学生/家长/教师信息时，才加 --demo-data-confirmed 保存截图。默认只输出结构和元数据，不保存页面截图。

## 4. 对比与任务映射

重复采集并比较版本：

    python tools/reference_site_capture.py --start-url 'https://example.com/pet/' --allow-origin 'https://example.com' --compare-to ./artifacts/reference-pet-v1/manifest.json --output ./artifacts/reference-pet-v2

把参考站点快照映射到知序 AI 目标快照：

映射文件为 JSON 数组，每项包含 source_url、target_url，可选 target_route。示例：

    [
      {
        "source_url": "https://example.com/pet/",
        "target_url": "https://zhixu.example/student/pet",
        "target_route": "/student/pet"
      }
    ]

运行时同时提供 --target-manifest 和 --mapping-file，输出 development_tasks.json。如果只提供目标快照、不提供映射文件，则每个源页面会生成待映射任务。

## 5. 产物结构

- manifest.json：本轮页面目录、访问状态、采集参数与合规说明。
- 每页 *.json：标题、区块、链接、控件、资源元数据、交互状态。
- *.png 与 *-state-*.png：仅显式确认演示数据时生成。
- version_diff.json：与上一轮采集的页面变化。
- development_tasks.json：知序 AI 页面映射和开发任务建议。

## 6. 安全与隐私边界

- 只允许管理员登记的精确 origin 与 path prefix；拒绝任意跨域跳转。
- 不绕过登录、验证码、付费墙、访问控制、robots 限制或反爬机制。
- 不调用未公开 API，不复制源代码，不导出密码、Cookie、token、浏览器存储或表单输入值；敏感 query 参数和疑似记录 ID 路径段在持久化清单中脱敏。
- 不自动执行可能改变业务数据的动作；不点击购买、兑换、支付、删除、提交、保存、发布、发送、上传、授权、绑定、退出等控件。
- 仅采集语义标题、控件标签、导航和资源元数据；避免保存整段正文和个人档案内容。
- 截图默认关闭。启用截图前必须确认使用演示数据且不含真实学生、家长或教师信息。
- 不下载、复制或重新托管第三方图片/视频。素材使用前必须单独确认许可；默认以知序 AI 原创素材替换。
- 生产管理后台接入前需补 RBAC、任务审计、限流、文件保留/删除策略、对象存储隔离和管理员验收。

## 7. 当前未完成项

1. 完成 PR #96 CI 与代码审查；在 VPS 部署 Worker 容器并执行授权演示站点的端到端验证。
2. 在管理员审核后持久化页面映射、组件映射和开发任务状态。
3. 增加并排截图查看、像素差异热区与视觉 token 差异报告。
4. 以用户授权的 OurTeacher 演示账号运行首次实站采集，并对照用户提供截图核对页面范围。
5. 与 AI 宠物中心页面形成真实映射和逐项验收。
6. 通过浏览器 E2E、权限测试、MySQL 8 与生产安全验收。

## 8. 验收原则

「已提交代码」「CI 通过」「已合并」「已部署」「实站已采集」「已验收」是不同状态。页面访问失败必须标记未访问，推断内容必须标记推断，未完成任务不得标记完成。


## 9. V2 管理后台与 MySQL 任务队列（PR #96 开发分支）

- 管理员入口：系统管理中心 → 网站智能采集中心。
- 授权目标登记：只接受 HTTPS 公网 DNS origin、管理员明确填写的 1–20 个精确路径前缀和 10–500 字授权依据；不默认放开根路径，禁止本机/私网 IP、畸形域名、非 HTTPS、URL 凭据和任意跨域。
- 授权可撤销；撤销时自动取消排队任务，并向执行中任务发出协作停止请求；Worker 租约到期后可清理失联任务。
- 创建采集任务：页面数 1–100、发现深度 0–5；起始 URL 必须匹配登记 origin 与路径前缀。
- 敏感 query 参数在任务 URL 中过滤；所有任务都必须由管理员明确确认仅含测试/演示数据；截图是单独可选项，只有已确认演示数据时才允许开启。
- MySQL 8 新增目标、任务、页面快照三张表；页面快照只存脱敏元数据、指纹与受控截图 key，不存 Cookie/token 或第三方源代码。
- API 全部平台管理员限定，写操作要求登录会话和 CSRF；支持取消 queued 任务、请求停止 running 任务；页面元数据入库后提供管理员结果页、截图和 JSON 清单下载。
- 独立 Worker 使用 MySQL `FOR UPDATE SKIP LOCKED` 领取任务，具备 180 秒租约心跳、3 次退避重试、任务进度、DNS 公网地址校验与 Chromium host resolver pinning；只允许同源白名单请求，服务 Worker 被禁用。
- Worker 独立 Docker 镜像，Compose 共享只读 Web / 可写 Worker 的采集卷；浏览器 Worker 未在 VPS 启动，生产迁移、真实站点采集、截图视觉对比和验收均未完成。


## 10. Chrome 浏览器当前页采集（独立扩展 v1.0.0）

独立扩展源码位于 `chrome-extension/website-intelligence/`，不修改现有阅卷扩展。

当前工作流：
1. 管理员在采集中心登记参考站点 origin 与路径白名单。
2. 管理员正常登录知序 AI 和 OurTeacher。
3. 在 OurTeacher 目标页面点击扩展，明确勾选演示数据与授权确认。
4. 扩展只读取当前页面可见语义元数据：标题、标题层级、语义区域、控件标签、同源链接、已单独登记 CDN 的资源元数据、视口及基础设计参数。
5. 扩展在临时后台标签页中使用知序 AI 第一方登录会话和 CSRF token 提交；不导出或读取 Cookie、密码、表单值、LocalStorage、SessionStorage 或令牌。
6. 后端再次检查管理员角色、站点授权有效期、HTTPS origin、路径白名单和数据大小；对文本字段脱敏后将页面记录和清单存入 MySQL。
7. 结果页从 MySQL 还原 JSON 清单；网页容器不需要对 Worker 共享目录写权限。

当前 v1.0.0 限制：
- 每次只采集当前浏览器标签页；首页与成长档案需分别打开、分别点击。
- 不自动翻页、不自动点击弹窗、不自动展开菜单、不保存截图。
- 不下载图片、字体、CSS、JS 或第三方源代码；只保存已授权 origin/path 范围内的资源元数据。
- 需要在采集中心分别登记 `https://www.ourteacher.cc` 的 `/next/chat`，以及 `https://otf-pub-cdn.ourteacher.cc` 的 `/uploads/pet_view_0713`。若首页引用其他 CDN 资源，必须先单独登记其 origin 和最窄必要路径。
- 扩展目前通过 CI 生成 ZIP artifact；尚未发布到 Chrome Web Store，也尚未同步到生产下载中心。
- 采集结果只证明当前页面结构已读取，不等于 OurTeacher 一比一复刻完成。

CI 在每次验证时打包 `zhixu-ai-website-intelligence-extension-v1.0.0.zip` 并上传为 30 天构建 artifact。


## 11. 双采集通道与正式发布闭环（2026-12-04）

网站智能采集中心现在有两种互补的采集通道，不能混为一谈：

- **授权公开页面自动采集（Worker/CLI）**：在管理员明确登记 origin、路径前缀、页数和深度后，使用独立 Chromium Worker 从入口逐层发现同源页面，按限额抓取语义结构、资源元数据和安全交互状态。默认不保存截图；需明确确认演示数据后才可保存截图。
- **已登录页面手动采集（Chrome 扩展）**：用于需要管理员正常登录的参考页面。v1.0.0 每次只采集当前标签页的脱敏结构，不会把浏览器登录状态交给 Worker，也不会自动跳转页面。

### 本批发布管线修正

- 主分支 build-chrome 任务同时打包阅卷扩展和网站智能采集扩展。
- 两个 ZIP 与 SHA256 清单一起进入构建产物；GitHub Release 和受控 VPS 发布流程可取得网站智能采集扩展 ZIP。
- Chrome Web Store 提交流程明确只选择 zhixu-ai-chrome-extension-v*.zip，避免把内部网站采集助手误提交为阅卷插件。
- CI 对扩展 manifest、JS 语法、ZIP 完整性和发布文件选择执行测试。
- 此项代码合并后仍不代表生产已部署；只有主分支发布工作流成功、VPS 部署作业成功、服务器健康检查通过并在后台下载中心核实文件，才可标记为生产可用。

### 下一批工作

1. 对需要登录的 OurTeacher 页面，评估使用扩展在当前授权会话内的多页面发现流程；不得导出登录态或跨授权路径访问。
2. 增加截图采集与并排/像素差异查看；截图仍需演示数据确认。
3. 建立素材清单、引用页面映射、宠物页面组件映射和人工审核任务。
4. 完成生产部署及管理员端到端采集验收。


## 12. 采集结果一致性修复（开发 PR）

- 修复每页 JSON 文件早于模块识别和布局指纹生成的问题；现在单页 JSON 与 MySQL/manifest 中的增强记录字段一致。
- 内部队列字段 _queue_links 不写入每页 JSON；发现 URL 仍只进入受控任务队列。
- 新增回归测试锁定写入顺序和内部字段排除。
- 本项仅修改采集产物一致性，不改变授权范围、数据库结构或生产数据。


## 13. 2026-12-05 状态核对与登录态懒加载采集增强

已进入 main 的能力（按代码与 CI 核对）：
- 任意已授权 HTTPS 入口 URL 直接创建 MySQL 采集任务；新站点必须先明确登记授权和路径范围。
- 公开页面由独立 Worker 递归发现；需要登录的页面由 Chrome 扩展在用户正常登录的浏览器会话内同源递归。
- 登录态后台采集使用 chrome.storage.local 保存队列与断点，使用 alarms 恢复；每页单独幂等写入 MySQL。
- 页面结构、导航、控件、弹窗/Tab/展开状态、资源元数据、版本差异、跨任务截图比较、研发任务导入和部署后复验已有实现。
- 不允许导出 Cookie、密码、token 或浏览器存储；不自动点击业务提交、支付、兑换、删除、发布或游戏操作。

本批增强：
- 当前页采集与登录态递归采集统一复用后台 wsiReadPage，不再使用两套不同的 DOM 提取实现。
- 对页面执行最多 8 步、最大 12,000 px 的只读滚动，以触发懒加载；采集完成后恢复用户原滚动位置。
- 增加 data-src、data-original、data-lazy-src、data-srcset、srcset 候选、视频 poster、CSS 背景资源元数据。
- 保留弹窗、标签页、活动面板和展开状态目录；不读取表单值、不点击任何控件、不保存截图。
- 将滚动步数、页面高度、懒加载候选数和资源数量写入 MySQL 页面元数据，并在结果页显示。
- 后台开始/继续采集均重新要求明确授权与演示数据确认；断点恢复仅沿用已确认范围，不扩大授权路径。

验收口径：
- 本批需通过 JS 语法、Python/Jinja、MySQL 8、扩展 ZIP 与构建产物检查。
- 浏览器实际滚动加载与 MySQL 页面记录仍需在授权 Chrome 会话中验收；不能仅凭 CI 标记实站采集成功。


## 14. 2026-12-05 登录态页面的证据式结构识别

- Chrome 登录态采集现在同步记录导航地标、表单/表格/网格/文章等 DOM 结构提示。
- 后端复用公共 Worker 的结构证据引擎，生成页面类型、分类依据、置信度和站点自身的模块名称。
- 模块名称取自页面标题、可见标题、语义区块和导航链接，不使用 OurTeacher 专属固定模块表。
- 图片资源统一标注 asset_type，保证登录态采集与公开 Worker 的媒体页识别口径一致。
- 清理旧版重复的 popup DOM 抽取、单独 session crawl 与上传消息通道；当前页和递归采集共用同一后台实现。
- 页面结构识别只使用语义元数据，不保存表单值、正文全文、Cookie、浏览器存储或截图。


## 15. 2026-12-05 URL 自动识别与授权预检

- 管理端入口名称改为“URL 自动识别与采集计划”，避免误导用户填写自然语言需求。
- 入口 URL 解析后展示 origin、路径、页数上限、发现深度和执行方式。
- 明确区分新站点、已登记但授权过期/停用、已登记但路径越权、授权范围内四种状态。
- 新站点和失效站点必须人工确认授权依据；路径越权时不自动扩大白名单。
- 预检仅检查 URL 与本地授权登记，不会在授权前请求目标网站；页面模块识别发生在授权采集之后。
- 计划 URL 删除敏感 query 参数并移除 fragment；截图默认关闭。

---

## 16. Mainline reconciliation — 2026-12-06

This section supersedes earlier historical statements in sections 7, 9, 10, 11, 13 and 15 where those statements describe the then-current development state. Earlier sections are retained as implementation history, not as a current capability inventory.

### Current mainline capabilities verified in source/merged history

- MySQL administrator-confirmed page mappings are persisted and prioritized during comparison; mapping and incomplete-quality states remain distinguishable.
- Capture completeness scoring, semantic asset context comparison, DOM-component asset associations, component-aware asset gap tasks, and per-page verification evidence are implemented.
- Bounded crawl-frontier decisions are audited and preserved across resumed jobs; hierarchy reporting handles orphaned/cyclic relationships without dropping detached pages.
- Dynamic interaction coverage, dialog/disclosure state inventory, login-wall detection, per-page authentication status, and generic SPA runtime diagnostics are reported.
- Authorized Chrome-session capture discovers same-origin SPA route attributes and hash routes, queues eligible routes, performs bounded read-only lazy-load scrolling, and restores the user's original scroll position.
- Page mappings, capture manifests, result UI, and worker-side MySQL persistence are present on main. These code capabilities do not prove a live browser session has been run successfully.

### 2026-12-06 authenticated extension crawl implementation

- The dedicated Chrome extension now has an explicit “自动递归采集授权页面” action in addition to current-page capture.
- The operator must confirm demo/test data and site authorization. The popup requests an optional host permission for only the currently registered HTTPS origin from that user gesture; the extension does not request blanket host access at runtime.
- A hidden tab in the same Chrome profile navigates through discovered same-origin HTTPS links and SPA routes only, bounded to 20 pages and depth 3. The user's active tab is not repurposed.
- Before each page, the extension re-queries the administrator scope endpoint. Revoked/expired authorization, cross-origin navigation, or path-prefix escape stops the crawl.
- Queue, visited URLs, in-flight page, progress and session idempotency identity are persisted in chrome.storage.local. A repeating chrome.alarms wake-up and browser-startup hook resume a suspended MV3 service worker; an in-flight page is retried with the same idempotency key.
- Each submitted page carries a validated crawl-group, depth, sequence and referrer URL in its MySQL metadata, so the authenticated page tree can be reconstructed without treating a flat URL list as a complete hierarchy.
- Start URLs are normalized from the shared page reader before local persistence. No Cookie, password, browser storage, token, form value, screenshot or third-party asset file is exported.
- The extension's crawl queue is local orchestration only. Every page is submitted through the existing administrator-only backend endpoint and persisted as a MySQL page record; backend mapping and engineering-task workflows remain authoritative.
- CI success proves source/package checks only. Actual authenticated OurTeacher and second-site capture, MySQL row review and admin acceptance remain outstanding.

### Current production and acceptance blockers

1. **VPS deployment not evidenced:** the latest recorded mainline CI workflow had its VPS deployment job skipped. No current container/image/version/healthcheck evidence is available in this repository record.
2. **Authenticated reference-site run not evidenced:** the OurTeacher `/next/chat` and independent CDN growth-archive routes still require an authorized Chrome session run. No credentials, cookies, tokens, or browser storage may be exported.
3. **Database result verification not evidenced:** after a live run, an administrator must verify expected page rows, mapping decisions, capture-quality states, hierarchy relationships, asset-component associations, and audit trail in MySQL.
4. **Visual comparison not accepted:** same-viewport comparison and screenshot diffs require explicit demo-data confirmation. Third-party media is metadata-only until its reuse license is separately confirmed.
5. **Generic-site acceptance not evidenced:** repeat the workflow against a second independently authorized site to confirm it is not hard-coded to OurTeacher.
6. **Extension distribution not complete:** a CI ZIP artifact is not the same as Chrome Web Store approval or a verified production download-center package.

### Safe acceptance sequence

- Register each origin and narrow path prefix separately. The OurTeacher app origin and CDN archive origin are different authorization targets.
- Confirm demo/test data before enabling screenshots. Keep screenshots off otherwise.
- Run bounded capture in the already-authenticated browser session. Do not transfer browser authentication state to the headless Worker.
- Confirm results and mapping decisions in the admin UI and MySQL; mark inaccessible or ambiguous pages `needs_review`.
- Repeat with a second authorized site; only then request administrator acceptance.
- Deploy and release only through the approved deployment workflow after its required checks. Never infer deployment success from a merged commit or green build alone.

### Status vocabulary

Track each feature independently as `coded`, `CI passed`, `merged`, `deployed`, `live capture verified`, or `accepted`. Current repository evidence supports code/merge states for the listed mainline capabilities; it does not establish deployment, live-capture, or acceptance states.

### 2026-12-06 WSI-38 — explainable page mapping

The page mapping view now displays up to three deterministic path/title candidates for each unmapped source page. It displays the match basis and score, but does not persist any suggestion automatically. An administrator must explicitly confirm a candidate through the existing CSRF-protected route; the existing MySQL one-to-one constraints and audit log remain authoritative. Manual mapping is still available for ambiguous or semantically different routes.


### 2026-12-06 WSI-39 — SPA route identity correctness

The extension waits for the exact expected URL to remain stable for 1.2 seconds before reading a page, including same-document hash navigation. The backend retains safe `#/route` and `#!/route` values as distinct page identities after validating the outer HTTPS page against the registered origin and path prefixes. Ordinary anchors are dropped; sensitive route query parameters, traversal paths and likely record-ID routes are rejected. Cross-site matching now distinguishes different SPA routes.


### 2026-12-06 WSI-40 — grouped recursive crawl results

The admin interface now aggregates the extension's per-page MySQL evidence records into a read-only recursive page tree, grouped by crawl group and ordered by discovery sequence/depth with referrer relationships. Each row links to its original capture result. The report does not revisit the reference site and does not change authorization scope or existing one-page job records.


### 2026-12-06 WSI-41 — manual stop control

The extension popup now exposes a manual stop action while a recursive capture is running. It marks the local crawl as stopped, clears its alarm and closes the hidden tab. Previously submitted MySQL page evidence is retained. The popup's responsibility text now accurately describes the authorized recursive workflow.


### 2026-12-06 WSI-42 — bounded authenticated capture retries

- Authenticated extension crawl retries a failed in-flight page up to three times with bounded 30/60/120-second backoff.
- Retry reuses the same session-and-URL idempotency key; the backend's existing idempotency check prevents duplicate MySQL page/job records when a response is lost after persistence.
- Retry count and the latest sanitized error summary are persisted in local crawl state and exposed in the extension popup.
- Previously submitted pages and the remaining queue are retained. After the retry ceiling, the crawl is marked failed rather than silently claiming completion.
- This is a source/package capability; Chrome-session behavior and MySQL idempotent replay still require live authorized acceptance.


### 2026-12-06 WSI-43 — one-shot retry backoff correction

Retry alarms are one-shot. This preserves the intended 30/60/120-second bounded backoff; a repeating alarm would otherwise wake every 30 seconds and invalidate later backoff intervals. The extension package version is 1.0.993. CI and live browser acceptance remain separate gates.


### 2026-12-06 WSI-44 — recursive crawl evidence quality summary

- The MySQL-backed recursive crawl group view now aggregates observed counts per page for headings, sections, navigation, controls, dialogs, tabs, media assets, links, DOM elements and bounded scroll steps.
- Group-level totals and page-level evidence counts are displayed alongside the discovery depth and referrer lineage.
- These are evidence counts, not a completeness score or acceptance decision. Hidden dialogs are not claimed as captured unless naturally opened by the authorized user; zero counts must be interpreted in the context of the page type.
- Scroll evidence reads the actual `scroll_capture.steps` field emitted by the extension.
- Historical page rows are read-only; no existing capture evidence is rewritten.

### 2026-12-06 WSI-45 — per-dimension evidence coverage

- Capture reports now count how many successfully captured pages contain each evidence dimension: headings, sections, navigation, controls, dialog/state snapshots, assets, links, design tokens, readiness diagnostics, scroll capture and content modules.
- Coverage ratios explicitly use successfully captured pages as the denominator. Login walls, blocked pages and failed pages are reported separately and are not silently treated as missing evidence on a successfully loaded page.
- The report also counts quality labels and captured pages with no core structural evidence (headings, sections or content modules).
- The results page renders the coverage dimensions and denominator. No single weighted completeness score is invented; page archetypes legitimately expose different evidence types.
- Existing artifacts and MySQL capture rows are not rewritten. New report fields are generated for new capture jobs.

### 2026-12-06 WSI-46 — page-level evidence gap inventory

- The next-capture plan now inspects each successfully captured page for missing structural evidence across headings, sections, navigation, controls, assets, links, design tokens and content modules.
- The report groups missing evidence by field and includes a bounded inventory of up to 100 affected page routes, with redaction applied to sensitive route identifiers and query parameters.
- The results page displays the inventory as an administrator review list. It does not automatically request those URLs or create an expanded crawl scope.
- A medium-priority recommendation directs administrators to review page archetypes and arrange a targeted recapture under the existing origin and path allowlist.
- Authentication-required, blocked and failed pages remain separate from structural evidence gaps. The feature does not bypass login, robots rules, authorization or interaction safety limits.

### 2026-12-06 WSI-47 — targeted recapture queue from evidence gaps

- Added an administrator-only action beside each page in the evidence-gap inventory to create a one-page recapture job in the existing MySQL queue.
- The endpoint requires the requested route to match the current report's gap inventory, then resolves the redacted route back to its source manifest record. The actual URL is never exposed in the results list.
- Before queueing, the endpoint rechecks the target is active and unexpired, validates the URL against both the source job's original path prefixes and the target's current authorization prefixes, and requires the original explicit demo-data confirmation.
- The queued job is constrained to one page and depth zero, with interaction probing and screenshots disabled. It does not expand origin or path scope.
- The results UI uses the registered CSRF header and requires an administrator confirmation click. Queue creation is audited.
- Follow-up validation includes route-level contract tests and CI; live deployment smoke testing remains outstanding.


### 2026-12-06 WSI-48 — recapture lineage and read-only evidence merge

- Targeted recapture jobs now persist trigger_type=recapture and a nullable parent_job_id; the MySQL v7 migration adds a self-referencing foreign key and parent/time index.
- The original result page lists child recapture jobs; a recapture result links back to its parent capture.
- The original page evidence and latest matching recapture page are joined by the existing redacted source_url_hash.
- A read-only merged evidence view unions observed list evidence and fills previously absent scalar/dictionary evidence. It reports resolved and remaining evidence dimensions without rewriting either historical MySQL page row or original manifest.
- The deploy script applies v7 after the existing v4–v6 migrations; CI syntax checks the new migration and contract tests cover lineage, summary rendering, and the prior stale-variable correction.
- The merge is an evidence aggregation aid, not proof of semantic completeness or design acceptance. Human review and live deployment verification remain required.


### 2026-12-06 WSI-49 — visible DOM layout tree and computed style evidence

- Both the reference-site Playwright collector and the logged-in Chrome extension capture a bounded visible DOM inventory with per-snapshot node indexes and parent indexes.
- Each node includes viewport bounds, display/position, flex/grid configuration, spacing/alignment/overflow, typography, foreground/background, borders, radius and shadow. Text and labels remain redacted and bounded; no form values, cookies, storage, or page scripts are collected.
- The server reconstructs the hierarchy from validated DOM metadata; for browser-extension captures, the server derives the tree itself rather than trusting a client-provided derived tree.
- Capture results show page archetypes and a compact layout-tree preview.
- Node count is capped at 180 per page. This is a structural snapshot, not a full CSS source export or a guarantee that every off-screen/hidden component has been observed.
- Unit/contract coverage added for hierarchy reconstruction, computed styles, extension metadata, and result rendering. Live deployment and real-site verification remain pending.


### 2026-12-06 WSI-50 — layout-aware version diff and quality coverage

- The page fingerprint now includes a content-free layout signature based on visible DOM parent relationships, node semantics, viewport bounds and computed layout/style properties.
- Version comparisons can now flag style/layout-only changes even when page titles, text blocks, headings and controls remain unchanged; changed-page records include old/new layout signatures and a layout_changed flag.
- Capture quality reports now expose layout-tree evidence coverage and aggregate observed Grid/Flex/interactive-node counts. Layout tree remains an optional evidence dimension and does not make otherwise valid legacy pages fail the generic evidence-gap gate.
- Targeted recapture summaries can report layout-tree evidence as a separately resolved dimension without overwriting historical snapshots.
- Tests cover hierarchy reconstruction, malformed geometry handling, style-only version changes, and coverage aggregation. CI and live acceptance remain separate verification gates.


### 2026-12-06 WSI-51 — extension package version synchronization

- Bumped the dedicated Website Intelligence Chrome extension manifest to 1.0.994 for the DOM hierarchy/layout metadata change.
- Aligned the CI ZIP artifact filename and artifact name with the manifest version; added a regression contract that compares the package filename to manifest.version so they cannot silently drift.
- This is a CI artifact version update only. It does not mean the ZIP has been published to Chrome Web Store or deployed to the production download center.


### 2026-12-06 WSI-52 — responsive layout sampling and overflow diagnostics

- The reference-site collector now measures each authorized page at the configured desktop viewport plus tablet (768×1024) and mobile (390×844) widths, deduplicating repeated widths and restoring the original viewport after sampling.
- Each bounded snapshot records viewport/document dimensions, horizontal overflow, visible-node count, Grid/Flex counts, and a compact set of visible component layout descriptors. It does not click controls, read form values, export CSS source, or change page data.
- Server summaries identify observed viewport widths, widths with horizontal overflow, and components whose display/flex/grid/gap behavior differs between observed widths. Capture quality reports expose responsive evidence coverage and site-level metrics; result pages show both per-page and aggregate diagnostics.
- Responsive observations are included in the content-free page layout fingerprint so responsive-only changes can appear in version comparisons.
- Tests cover viewport summary aggregation, overflow detection, responsive-only fingerprint changes, and report coverage. Real authorized-site acceptance and CI remain pending.
- Scope note: this is bounded viewport sampling, not exhaustive browser/device emulation. It does not claim pixel-perfect screenshots or verify every breakpoint defined by the source site's CSS.


### 2026-12-06 WSI-53 — asset-to-DOM component traceability

- Asset component references now retain the nearest visible DOM node index, semantic tag/role, bounded class hint, and rendered bounds alongside the existing component label and heading.
- The site asset-component index preserves this linkage so a discovered image/icon/media item can be traced to a node in the page layout tree instead of only a textual component label.
- Capture results show the linked DOM node index, observed component dimensions, and class hint for each summarized asset-bearing component.
- Tests cover the DOM identity/geometry fields and the result-template contract. This is structural traceability, not a guarantee that every asset has a unique visual owner; shared backgrounds and reused assets may reference multiple components.



### 2026-12-06 WSI-54 — 后台主导采集架构与扩展职责边界（架构基线，待实现验收）

本批次明确下一阶段必须遵守的系统边界；本节是开发约束，不代表功能已经实现或已部署。

#### 目标流程

1. 管理员在知序 AI 网站智能采集中心提交一个 HTTPS 网站 URL，并确认其拥有访问/采集授权；后台规范化 origin、路径和 URL。
2. 后台匹配已登记且仍有效的站点授权策略；未登记、授权过期或超出路径范围时停止并给出明确原因，不得自动绕过授权。
3. 后台在 MySQL 中幂等创建站点采集任务、任务批次和初始页面队列项；用户不需要填写自然语言采集需求，也不需要手工创建每一页的子任务。
4. WSI Worker 负责领取任务、页面发现、优先级排序、页面任务派生、限流、重试、续租、取消、结果归档和后续复采调度。
5. 对无需登录的页面，Worker 在授权范围内直接采集；需要登录态的页面，后台向已登录且已获授权的扩展分发短时、限定 origin/path 的数据采集请求。
6. Chrome 扩展只作为浏览器数据采集适配器：接收后台签发的采集请求、读取当前授权页面的脱敏 DOM/布局/资源/交互元数据并回传结果。扩展不得创建、分类、排队、重试或决定业务任务，不得自行扩展授权范围。
7. 后台校验扩展回传数据与任务 nonce、origin、path、有效期、页面身份及幂等键的绑定关系，再写入 MySQL 页面证据；未经校验的数据不能推进任务状态。
8. 后台基于已采集证据自动分类页面、聚合资源关系、执行版本比较并生成带证据引用的开发建议；建议与自动接受/自动部署必须分离。

#### 任务状态与数据约束

- 站点任务和页面任务必须具有稳定的 task_key/page_key、父子关系、crawl_group、来源、尝试次数、租约、下次重试时间、取消原因及最终状态。
- 任务创建必须幂等：同一站点、规范化起始 URL、采集配置和有效时间窗口的重复提交不得产生重复批次；显式复采必须建立新的批次并保留 parent_job_key。
- Worker 是唯一任务状态机写入者；扩展回传只提交页面证据，不得直接将任务标记为 completed/failed。
- 页面发现必须记录 discovered/queued/rejected/visited 计数和原因；跨域链接只能作为待授权引用，不得自动访问。
- 所有网络访问继续执行 HTTPS、公网 DNS/IP 校验、同源/路径白名单、robots 策略、页面数/深度/资源大小上限和敏感参数脱敏。
- 扩展不得读取 Cookie、浏览器存储、密码、表单输入值或认证凭据。登录态由浏览器已有会话提供，不导出、不上传。
- 系统策略、允许的站点、默认采集模式和页面/深度上限由管理员统一配置；普通使用者不能修改扩展策略。涉及真实站点访问或登录态采集时，必须保留明确授权与适用的数据确认，不能用默认勾选代替同意。
- 任何页面、弹窗或资源未实际观察到时必须标记未访问/未观察；不得用推断内容冒充采集结果。

#### 分阶段实施与验收

- WSI-54A：后台 URL intake 服务，授权匹配、规范化、幂等创建 MySQL 站点任务与页面队列；单测覆盖非法 URL、越权路径、过期授权、重复提交和复采父子关系。
- WSI-54B：Worker 统一负责页面发现与队列派生；扩展递归调度职责逐步下线，保留受控登录态数据采集适配。
- WSI-54C：扩展任务拉取/回传协议，短时 nonce、签名/CSRF 校验、回传幂等和过期任务拒绝；后台统一记录审计事件。
- WSI-54D：后台结果流水线自动分类、资源关联、页面映射、差异分析和证据化开发任务生成。
- WSI-54E：在已授权测试站点完成无登录与登录态两条端到端链路；核验 MySQL 任务状态、页面数量、重试、取消、权限隔离和重复提交。
- 只有代码、CI、生产部署、真实授权站点端到端验收分别通过后，才可将对应阶段标记为完成。扩展 ZIP 构建不代表已发布商店或生产下载中心。

#### 当前实现差距（由 WSI-55/56 分支进展更新）

- 已有基线能力：授权目标登记与路径限制、MySQL capture job/page、常规 Playwright Worker、采集结果/manifest、页面结构与布局分析、资源清单、页面映射、结构/视觉比较入口、差异任务与工程建议接口。
- 分支已实现、待当前 CI 和真实站点验收：后台派生同源页面任务、按 crawl_group 领取任务、扩展按后台 URL 导航并回传 task_key、Worker 排除扩展专属任务、授权失效/取消处理、失败任务计数。
- 最新新增、待 CI 验证：浏览器任务租约续期 API，以及扩展导航后续租。
- 仍未完成的主要能力：通用 URL intake 将输入 URL 安全匹配到授权目标并自动创建批次；后台统一编排登录态与非登录态页面；弹窗/菜单/Tab 多状态探索（当前主要观察已呈现状态，不自动点击业务控件）；多视口响应式复采；跨站点待授权引用工作流；端到端视觉差异验收与复采闭环。
- 已有功能不得重复开发。当前状态以 docs/WSI_IMPLEMENTATION_LEDGER.md 为唯一登记；其他历史记录用于追溯，不得直接复制成新任务。
- 生产状态：PR 未合并，VPS 部署及 OurTeacher/第二个独立授权网站端到端验收尚未确认；不得标记为生产完成。


### 2026-12-06 WSI-54A — 单站点任务入口幂等保护（代码已提交分支，待 CI/生产验收）

- 单站点任务入口现在先对授权目标行加事务级行锁，串行化同一目标的并发提交。
- 对规范化后的起始 URL，查找该站点处于 queued/running 的活动任务；仅当页面数、深度、交互探测、截图、演示数据确认和采集模块配置均相同，才复用已有任务并返回 duplicate=true。
- 相同请求的浏览器重试不会重复创建 MySQL job；已完成/失败任务不阻止用户发起新的显式复采。
- 增加静态契约测试，验证目标行锁、活动任务匹配、配置相等和幂等返回顺序。
- 该保护是入口层并发幂等的第一步；生产环境仍需在 MySQL 上验证事务隔离/锁行为，并评估是否为未来批量入口增加请求幂等键或唯一约束。未完成 CI 和部署前不得标记为生产验收通过。

### 2026-12-06 WSI-55 — 后台派生页面队列与扩展领取（代码提交，待 CI/真实站点验收）

- 浏览器扩展提交入口页后，后台根据页面中实际观察到的链接、同源约束和已登记路径前缀派生子页面任务。
- 每个 crawl_group 有独立任务键前缀；后台对已发现页面去重，并限制整组页面总数和最大深度。
- 扩展从后台领取一个页面任务，按后台提供的 URL 导航，并携带 task_key 回传脱敏证据；后台验证任务租约、站点、URL 和 worker 身份后，才将对应任务标记成功。
- 常规 Playwright Worker 排除 browser_extension 任务，避免不同执行器竞争。
- 单页采集未提供递归 crawl_context 时只采集当前页，不会创建孤儿子任务。
- 本批仍需 CI、MySQL 集成测试、租约过期重领、授权撤销、重复回传和授权网站端到端验收；未通过前不部署生产。

### 2026-12-06 WSI-56 — 浏览器页面任务租约续期

- 增加管理员会话保护的任务租约续期 API；仅当前仍持有有效租约的 Chrome 扩展任务可续租。
- 续租重新检查 crawl_group、worker 身份、任务状态、取消请求、租约有效性、站点启用状态及授权有效期。
- 扩展完成后台派发页面导航后先续租，再读取页面证据并回传，降低页面加载较慢时租约过期和重复领取风险。
- 增加租约续期接口与扩展调用契约测试。
- 仍需通过 MySQL 并发集成测试及真实授权网站端到端验收；本项代码提交不代表生产已部署。
