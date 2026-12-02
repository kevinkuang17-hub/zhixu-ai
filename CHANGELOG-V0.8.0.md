# 知序 AI V0.8.0

## 智能化与可视化
- 新增教师工作台，按登录账号汇总班级、学生、积分、评价、阅卷及 AI 调用数据。
- 新增近 7 天积分和评价趋势图、待办提醒和最近积分流水。
- 不使用演示数字；无业务数据时明确显示空状态。

## 安全化
- 为 Cookie 会话的写请求增加 CSRF Token 校验，覆盖表单、Fetch 和 XMLHttpRequest。
- 下载前校验发布清单 SHA256；部署时校验 Windows latest.yml SHA512、EXE 和 Chrome ZIP。
- 发布清单存在但校验失败时，停止下载，不回退到旧版文件。
- 新增每日 SQLite 一致性快照、integrity_check、SHA256 和 14 天备份保留。
- 部署归档拒绝路径穿越、符号链接和特殊文件；更新时保留数据库、媒体、密钥和用户下载文件。

## 自动化发布
- Windows 安装包与 Chrome 扩展在 Pull Request 阶段也构建并验证。
- main 分支发布 GitHub Release，生成 release.json 并可选自动部署 VPS。
- Windows 客户端通过 electron-updater 自动检查更新。
- Chrome Web Store API v2 可选自动上传并提交审核。
- 网站、桌面客户端与 Chrome 插件使用统一 branding.json；管理员改名后可触发 CI 重建。

## 兼容与上线说明
- 保留原有 appId，避免因显示品牌变化破坏 Windows 原位升级。
- 生产 VPS 自动部署默认关闭，需先完成 SSH、备份恢复和回滚验证。
- Windows 代码签名、Chrome Web Store 发布及 VPS 自动部署均需各自配置凭据。
