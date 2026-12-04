# OurTeacher 参考站点数据采集执行手册

目标：先采集用户已指定的 OurTeacher 宠物首页与成长档案的页面结构、可见控件、页面链接和资源元数据，再据此制作逐页复刻任务。采集结果是设计参考证据，不是下载或复制第三方源代码。

## 0. 已确认的历史资料状态

用户在 2026-12-01 至 2026-12-03 的先前任务中已提供 OurTeacher 宠物中心截图与页面参考。当前可检索的历史上下文能确认截图曾上传及其内容类别，但未检索到可重新读取的原始图片字节、文件名或附件引用。因此不要求用户重复解释需求；先通过本手册恢复可访问的页面数据。

已知页面：
- 宠物首页/教师工作区：`https://www.ourteacher.cc/next/chat/19`（不把历史 URL 中的 session 参数写入文件或命令）
- 成长档案：`https://otf-pub-cdn.ourteacher.cc/uploads/pet_view_0713/pet.html`

## 1. 采集范围与安全边界

第一轮仅采集两个已知入口的页面结构和资源元数据：
- 页面标题、可见区块和标题层级
- 可见按钮/标签/菜单及其语义属性
- 页面内部链接（脱敏后）
- 图片、样式、脚本等资源 URL 与尺寸/类型元数据（不下载第三方代码或素材）
- 页面访问状态、滚动信息

第一轮默认不执行：
- 不点击购买、兑换、评价发布、删除、保存、提交、PK/挑战等可能产生业务副作用的操作
- 不调用或保存接口返回的学生资料
- 不导出密码、Cookie、session token、验证码或浏览器存储状态
- 不保存包含真实学生/家长/教师信息的截图
- 不绕过登录、访问控制、验证码或 robots.txt 限制

截图仅可在已确认的演示/合成数据页面启用；默认不启用截图。遇到 robots 拒绝、403、验证码或访问控制提示即停止并记录状态。

## 2. 在 Windows 电脑上执行（推荐）

在 PowerShell 中进入知序 AI 仓库目录：

```powershell
cd <知序AI仓库目录>
python -m venv .venv-capture
.\.venv-capture\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-reference-capture.txt
python -m playwright install chromium
```

### 2.1 宠物首页结构采集

```powershell
python tools/reference_site_capture.py `
  --start-url "https://www.ourteacher.cc/next/chat/19" `
  --allow-origin "https://www.ourteacher.cc" `
  --allow-origin "https://otf-pub-cdn.ourteacher.cc" `
  --output "reference-capture/ourteacher-home" `
  --max-pages 1 --max-depth 0 `
  --width 1440 --height 1000 `
  --headed --wait-for-manual-login
```

浏览器打开后，由用户本人通过正常页面流程登录；不要把密码、验证码、Cookie 或令牌发给开发人员或写入命令。登录完成后回到 PowerShell 按 Enter，采集器会使用当前浏览器上下文继续读取指定入口。若遇到验证码、403 或访问拒绝，停止采集，不尝试绕过。

### 2.2 成长档案结构采集

```powershell
python tools/reference_site_capture.py `
  --start-url "https://otf-pub-cdn.ourteacher.cc/uploads/pet_view_0713/pet.html" `
  --allow-origin "https://otf-pub-cdn.ourteacher.cc" `
  --output "reference-capture/ourteacher-growth-archive" `
  --max-pages 1 --max-depth 0 `
  --width 1440 --height 1000 `
  --headed
```

如果该页面正常访问需要登录，可在本地浏览器正常完成登录后再运行；不要分享账号凭据。

## 3. Linux 环境执行（如需在开发机运行）

```bash
cd /path/to/zhixu-ai
python3 -m venv .venv-capture
. .venv-capture/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-reference-capture.txt
python -m playwright install chromium
```

有桌面会话时可使用与 Windows 相同的参数；纯 SSH/VPS 无图形界面时不要使用人工登录选项。不要为了采集而把个人浏览器 Cookie 或会话令牌复制到 VPS。

## 4. 第一轮完成后应产生的文件

每个输出目录包含：
- `manifest.json`：采集总清单、页面访问状态、页面记录
- 若成功访问：按 URL 哈希命名的 `.json` 页面详情文件
- 第一轮不会生成截图，因为没有显式确认页面为合成/演示数据

请只回传脱敏后的 `manifest.json` 和页面详情 JSON。不要回传浏览器配置目录、Cookie、密码、完整 HAR、网络请求头或含学生个人资料的截图。

## 5. 第二轮：审核后再扩展自动发现

开发人员先检查第一轮 manifest 中的：
- 访问状态及 robots 结果
- 页面链接是否确属宠物中心范围
- 资源 CDN 域名及其必要性
- 是否存在个人资料、班级记录或敏感字段残留

只有确认页面路径范围后，才扩大 `--path-prefix`、`--max-pages` 和 `--max-depth`，并启用只读标签/折叠面板探测。每次最多探测 8 个安全控件；采集器会拒绝购买、兑换、删除、提交等操作。不要自动点击 PK、挑战或任何会改变业务状态的控件。

如需截图用于视觉验收，必须使用演示/合成账号或不含个人资料的公开展示页，并显式启用 `--demo-data-confirmed`。真实学生记录、照片或个人资料不进入仓库。

## 6. 采集结果如何用于一比一复刻

拿到数据后按以下顺序产出：
1. OurTeacher 页面/弹窗/标签/状态清单。
2. 每个页面的资源元数据和素材授权/原创替代清单。
3. OurTeacher → 知序 AI 路由与模板的一对一映射。
4. 首页与成长档案先行重构。
5. 相同视口截图对照（仅使用无个人资料的合成/演示数据）。
6. 逐项修正后再开发商城、装扮、房间、排行榜、评价和社区。

不得把“采集成功”写成“复刻完成”；页面级视觉和交互仍需独立验收。
