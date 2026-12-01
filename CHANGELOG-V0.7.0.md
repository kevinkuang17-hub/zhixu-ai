# 知序 AI V0.7.0 整合开发记录

## 已纳入代码
- 用户协议、隐私政策页面与登录同意审计（原 V0.7.0 基础）。
- 超级管理员系统设置页：品牌、副标题、ICP备案、版权、联系信息、公告、政策版本。
- 超级管理员统一权限页：账号角色、权限集合、停用登录。
- 增加 `grading.use / grading.review / grading.export` 权限代码。
- 阅卷中心页面：教师生成/撤销插件令牌、查看个人阅卷成绩。
- 插件访问令牌仅存 SHA-256 摘要，原始令牌仅创建时显示。
- `/api/scores` 成绩归档 API，校验分数范围、令牌和用户权限。
- `/api/grading/records` 成绩查询 API，按教师隔离，管理员可查看全局。
- `/api/grade` 评分入口完成令牌鉴权；真实 AI provider adapter 尚未接入，未配置时返回 503，防止模拟判分。
- Chrome 扩展源码随部署包提供，默认 API 与看板域名改为 portal.aikstar.com，扩展版本 1.1.0。
- Electron 工程 package version 更新为 0.7.0。

## 尚待真实环境完成
- 接入实际 AI 评分供应商及其数据处理披露、区域和授权审查。
- Chrome 插件目标阅卷平台逐站适配及浏览器端到端验收。
- Windows x64 EXE 在 Windows CI 构建、安装/卸载测试及代码签名。
- Cloudflare 五域名、8443 源站、证书续签和线上健康检查。
- 数据库迁移、备份恢复演练和安全渗透测试。
- 登录页及所有页面的真实品牌/ICP动态展示范围复核。
- 运营主体、联系方式、ICP备案真实性及隐私政策法律审核。

## 下载中心与阅卷服务补充
- 新增登录用户可访问的 `/downloads` 官方下载中心。
- 新增超级管理员 `/admin/downloads`，可上传 Windows EXE、设置版本及更新说明。
- Windows 安装包通过 Windows GitHub Actions workflow 构建，产物由管理员上传后可在后台下载。
- Chrome 插件下载通过登录保护的 `/downloads/chrome-extension` 提供。
- 新增 AI 评分、评分细则草稿与优化 API，调用系统已配置的 AI 服务。
- 阅卷提示词调用关闭内容日志，避免学生试卷图片持久化到 AI 审计表。
- 真实评分效果仍需在部署环境配置 AI 模型并以真实样卷验收；评分结果默认应由教师复核。

## Windows 安装包品牌化补充
- 使用现有 `static/zhixu-logo.svg` 生成 Windows ICO、PNG 和安装向导品牌侧边图。
- 设置产品名称“知序 AI”、应用 ID `cc.zhixu.ai`、安装程序名称 `ZhixuAI-Setup-0.7.0-x64.exe`。
- NSIS 安装向导加入协议许可页，随包提供《用户协议》《隐私政策》文本。
- 安装程序、卸载程序、桌面快捷方式、开始菜单统一使用知序 AI 名称和图标。
- Electron 首次启动显示独立协议确认页，分别勾选用户协议和隐私政策后才能进入系统；协议版本变化时重新确认。
- 首次启动同意版本和时间保存在当前 Windows 用户配置；网页版登录仍保留服务端同意校验。
- 添加儿童照片用途说明、AI 阅卷辅助说明、官网和政策链接。
- 当前源码包不包含已构建的 Windows EXE；需运行 Windows GitHub Actions 工作流后上传后台发布。
