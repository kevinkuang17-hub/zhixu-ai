# 知序 AI 网站智能采集助手 v1.0.994

## 安装（官方 ZIP）
1. 在 Chrome 地址栏打开 `chrome://extensions`。
2. 开启「开发者模式」。
3. 点击「加载已解压的扩展程序」，选择本目录。
4. 登录 `https://portal.aikstar.com` 管理员账号。
5. 在「系统管理中心 → 网站智能采集中心」登记目标网站的授权源和允许路径。
6. 打开系统已登记授权的网站路径，点击扩展图标；确认演示/测试数据范围与网站访问授权后，可选择只采集当前页，或启动登录态递归采集。

## 当前能力
- 统一使用后台采集引擎读取标题、语义区块、导航、表单/表格/网格结构、控件标签、弹窗/Tab/展开状态、同源站内链接和资源元数据；依据实际观察到的结构自动归纳页面类型与模块名称。
- 不读取表单输入值，不导出 Cookie、密码、token、浏览器存储，不自动点击页面控件，不保存截图或第三方素材文件。
- 只支持 HTTPS 当前页面；服务端还会重新验证管理员授权 origin 和路径前缀。
- 提交时在一个后台临时标签页内使用已登录的知序 AI 同源会话及 CSRF token，提交完成后立即关闭标签页。
- 扩展只使用管理端预先登记的授权站点和路径前缀，用户不能在扩展中自行添加或修改站点。递归模式使用同一 Chrome 用户配置中的正常登录会话，在隐藏标签页逐页访问同源授权路径；上限 20 页、深度 3。
- 递归任务队列、已访问 URL 与会话幂等标识保存在 chrome.storage.local；chrome.alarms 周期唤醒用于 MV3 service worker 休眠后的续跑。每页重新向后台核验授权，跨域、越权或授权失效即停止。
- 扩展弹窗提供明确的“停止递归采集”按钮；停止后清除唤醒任务并关闭隐藏采集标签页，已提交记录保留。

## 注意
当前为开发包，尚未上架 Chrome Web Store。若浏览器无法访问知序 AI 管理员页面，请先登录知序 AI。遇到站点访问限制、验证码或无权限提示，应停止操作。


## 扩展职责边界（v1.0.994）

- Chrome 扩展是只读数据采集终端：读取当前页面的脱敏结构、控件、导航、弹窗/Tab 状态及资源元数据。
- 扩展只在用户明确确认后启动本地受限递归流程，不创建后台任务或修改业务数据；逐页证据仍由后台完成授权复核和 MySQL 持久化。
- 递归导航只访问当前授权 origin/path 范围内的已发现链接与 SPA 路由；不点击控件、不导出认证数据。
- 页面范围只接受管理员登记的 origin 与 path prefix；递归时只访问已发现的授权范围内页面，不允许用户自行添加站点或调整参数。
- 每次采集仍须明确确认演示/测试数据与网站访问授权；扩展不读取或导出 Cookie、密码、表单值、浏览器存储或 token。
- 用户可在扩展弹窗手动停止递归采集；停止动作不删除已经提交的页面证据。

## 官方 ZIP 安装与手动更新

1. 从知序 AI 官方下载中心下载网站智能采集扩展 ZIP，并解压到一个固定目录。
2. 打开 chrome://extensions，启用开发者模式，选择“加载已解压的扩展程序”，指向解压目录。
3. 更新时下载新 ZIP，将新文件覆盖到同一个目录（不要移动或重命名目录），再回到 chrome://extensions 点击扩展卡片上的“重新加载”。
4. 此独立分发方式不会通过 Chrome Web Store 自动更新；每次更新请从知序 AI 官方下载中心获取新 ZIP。


## Dialog and disclosure state inventory

The authenticated page inventory records visible and hidden dialog/modal/menu containers and native `details` disclosure elements, including observed state, visibility, heading/label and control counts. This is observational only: the extension does not click controls, open dialogs, submit forms or trigger business actions. Closed states are not claimed as captured until naturally opened by the authorized user.


## 登录态递归采集 v1.0.994

- 从当前授权页面开始，最多 20 页、深度 3；只跟随同源 HTTPS 且匹配后台 path prefix 的链接/SPA 路由。
- 使用独立隐藏标签页导航，不覆盖用户当前浏览标签；页面加载后复用统一 wsiReadPage 读取语义结构、资源与交互状态。
- 每页通过知序 AI 管理端第一方登录会话和 CSRF 提交；每个页面使用会话级幂等键，避免 service worker 中断重试造成重复记录。
- 队列、已访问 URL、进度和最后结果保存在 chrome.storage.local；chrome.alarms 周期唤醒负责续跑。每一页开始前重新查询授权状态。
- 登录跳转到授权范围外、跨域、授权撤销/过期、标签页关闭或页面加载失败时停止并保留失败状态；不会绕过验证码、访问控制或站点限制。
- 本地扩展队列是递归执行状态，不是后台 Worker 任务；页面数据、映射和研发待办仍由后台 API 负责。


## 手动停止递归采集

递归任务运行时，扩展弹窗启用“停止递归采集”。点击后会将本地任务标记为 stopped、清除 chrome.alarms 并关闭隐藏采集标签页；已提交的页面记录仍保留在知序 AI。

## 递归采集自动重试 v1.0.994

- 页面加载、读取或回传遇到临时异常时，当前页面最多自动重试 3 次；退避间隔为 30 秒、60 秒、120 秒。
- 重试继续使用同一 crawl session 与 URL 派生的幂等键，避免服务工作线程中断或回传响应丢失时重复创建页面记录。
- 重试次数、最近一次错误摘要会保存在本地采集状态，并在扩展弹窗显示；不会记录页面正文或认证信息。
- 超过重试上限后任务标记失败，保留已提交页面证据和待处理队列，管理员可检查原因后重新发起。


### 递归采集退避修正 v1.0.994

重试使用一次性 Chrome alarm，而不是固定周期 alarm，确保第二、第三次失败后的 60 秒与 120 秒退避不会被 30 秒周期唤醒提前打断。

## Backend-owned queue update (WSI-55)

- The extension no longer discovers, sorts, or enqueues child page URLs. It submits the explicitly authorized start page once, then asks the backend for the next page task in the same crawl group.
- The backend creates bounded child jobs from observed, normalized same-origin links within the registered path allowlist. The extension navigates only to the URL returned by the claim API and submits evidence with the claimed task key.
- Local extension storage contains session/resume metadata only; its legacy queue field is empty and is not the source of page work. Backend MySQL jobs are authoritative for discovery, deduplication, ordering, retries, and completion.
- The extension checks the active site scope before processing each claimed task. The server independently validates authorization, task lease, task key, crawl group, depth, and normalized URL on submission.
- The popup's start/stop controls remain as the explicit user consent and stop mechanism. It cannot add origins or widen administrator path scopes.
- No screenshot, cookie, browser storage, password, or form input values are submitted by this adapter.
