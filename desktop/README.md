# 知序 AI Windows 桌面客户端 V0.8.0

## 品牌与安装体验
- 产品名称：知序 AI
- 英文标识：Zhixu AI
- 产品描述：家庭学习管理平台
- 默认服务器：https://portal.aikstar.com
- 安装程序：`ZhixuAI-Setup-0.8.0-x64.exe`
- Windows 安装图标、安装向导侧边品牌图、桌面快捷方式、开始菜单和卸载图标统一使用 `build/icon.ico` / `build/installer-sidebar.bmp`。

## 安装时协议确认
NSIS 安装向导展示 `build/license.rtf`（RTF Unicode 编码，避免 NSIS 在不同 Windows 系统代码页下出现中文乱码），要求用户接受后继续安装。随安装资源同时提供：
- `build/terms.txt`
- `build/privacy.txt`

协议在线地址：
- https://portal.aikstar.com/legal/terms
- https://portal.aikstar.com/legal/privacy

## 首次启动确认
首次启动及协议版本变化后，显示独立的知序 AI 欢迎确认页。用户必须分别勾选《用户协议》和《隐私政策》才能继续。确认时间和协议版本保存在当前 Windows 用户配置目录；登录网页版时仍会执行服务端协议确认及同意记录。

## 构建 Windows 安装包
本项目需要 Windows GitHub Actions Runner：
1. 将代码推送至 GitHub。
2. 打开 Actions，运行 `Build Zhixu AI Windows Installer`，或推送 `desktop-v0.8.0` 标签。
3. 下载 Actions Artifact 中的 `.exe`。
4. 登录知序 AI，打开 `/admin/downloads`，上传以 `ZhixuAI` 开头的 `.exe`，填写版本与更新说明。
5. 普通登录用户在 `/downloads` 下载。

## 说明
- 当前源码包包含安装品牌资源、安装协议、首次启动同意页及自动构建工作流。
- 当前交付环境不是 Windows，尚未在本次会话生成真实 `.exe`；需要运行 Windows 工作流后再上传发布。
- 本构建尚未配置代码签名证书。正式广泛分发前，建议配置可信代码签名证书并在 Windows 10/11 上测试安装、升级和卸载。


## 自动版本发布
正式构建由 GitHub Actions 按运行序号生成 0.8.x 版本；部署包中的 VERSION 与 Windows 安装包版本保持一致。Chrome 扩展版本也会在每次正式构建时递增。Windows 自动升级使用稳定 appId，品牌显示名从统一品牌配置读取。


## 多平台客户端构建与启动稳定性
- Windows 使用 NSIS RTF Unicode 安装协议；保留 `build/license.txt` 原始 UTF-8 文本供审阅。
- Electron 运行时明确打包首次启动确认页所需的 `build/icon.png`；图标缺失时使用文字标识，不因可选品牌资源缺失而闪退。
- GitHub Actions 同时构建 Windows x64、macOS DMG、Linux AppImage 与 Chrome 扩展；平台产物分别上传并进入 GitHub Release。
- macOS/Linux 未配置签名/公证时，首次启动可能显示操作系统安全提示；不宣称已签名或已公证。

- Linux DEB 包暂不发布：electron-builder 要求真实维护者邮箱；在运营方确认正式联系邮箱前，不填入猜测地址。

## AI 宠物与桌面端数据同步（Batch 32）
- 桌面助手是知序 AI 网站的安全桌面容器，登录后加载同一服务端站点与账号会话；学生在学习空间打开「我的 AI 宠物」，无需另建桌面宠物账号。
- MySQL 中的学校学生宠物档案和成长事件流水是唯一数据源。桌面端不保存独立的宠物等级、经验或活动副本，避免网页端与桌面端状态分叉。
- 学生端可按本人登录身份查看和进行自愿互动；教师端只对其授权班级开展正向鼓励活动；家长端只读取学校审核通过且监护人同意有效的孩子信息。
- 家长宠物页是只读视图，不允许通过桌面端修改宠物昵称、形象、经验或成长事件。
- 网络中断时不得在本地伪造成长经验或排队补发互动奖励；恢复连接后重新从服务端读取最新状态。离线可用性只在不缓存儿童个人数据的范围内扩展。
- Electron 继续启用 `contextIsolation`、`nodeIntegration: false` 和 `sandbox: true`；不向网页暴露文件系统、数据库或任意 IPC 写入能力。
- 桌面端使用已登录网页会话的同源请求；不得把家长/学生账号密码或长期 bearer token 写入本地配置、日志或 URL。
