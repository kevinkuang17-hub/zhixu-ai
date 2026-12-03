# 知序 AI · 网站智能采集中心

更新：2026-12-03  
状态：V1 开发基线；工具代码进入仓库不代表已接入生产管理后台，也不代表 OurTeacher 已完成实站采集。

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

1. 将 CLI 接入管理员「网站智能采集中心」页面与 MySQL 8 任务队列。
2. 建立 worker 状态、失败重试、进度、审计和并发锁。
3. 在管理员审核后持久化页面映射、组件映射和任务状态。
4. 增加并排截图查看、像素差异热区与视觉 token 差异报告。
5. 以用户授权的 OurTeacher 演示账号运行首次实站采集，并对照用户提供截图核对页面范围。
6. 与 AI 宠物中心 P1 页面形成真实映射和逐项验收。
7. 通过浏览器 E2E、权限测试、MySQL 8 与生产安全验收。

## 8. 验收原则

「已提交代码」「CI 通过」「已合并」「已部署」「实站已采集」「已验收」是不同状态。页面访问失败必须标记未访问，推断内容必须标记推断，未完成任务不得标记完成。
