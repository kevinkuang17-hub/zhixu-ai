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

## 统一教育平台与电脑学习助手同步

- 桌面壳应用通过安全 WebView 加载知序 AI 统一平台；教师、学校、学生、家长工作空间及 AI 宠物中心的网页功能以服务端为准，使用同一账号和业务数据。
- 桌面端不得另建宠物、积分、打卡或学生账号数据库；宠物成长、打卡任务、完成记录和奖励流水均以服务端 MySQL 8 为唯一事实来源。
- 桌面端需提供适配电脑屏幕的学生学习入口：今日任务、打卡状态、宠物形象/成长状态、奖励反馈和家长设置的电脑使用规则。
- 在线状态、打卡结果与奖励必须通过认证 API 同步；断网时显示明确的离线状态，不伪造完成结果，不重复发放奖励；恢复网络后按唯一任务/提交 ID 幂等补传。
- 宠物视觉资源使用服务端发布的版本化 manifest；网页和桌面端按同一 asset_version 加载，资源缺失时回退到静态图，不影响打卡和电脑放行逻辑。
- 桌面更新应与网页版发布保持兼容：先发布向后兼容 API，再发布桌面端；保留稳定 appId、用户配置和原有数据。不得在卸载/升级时删除用户数据。
- 电脑端打卡/锁屏代理的原生源码和构建工程需独立纳入版本管理，并覆盖 Windows 自动更新、中文/英文、异常恢复、摄像头权限提示、家长解锁和离线安全行为的验收。

### 当前仓库范围说明
当前 desktop/ 是 Electron 桌面壳，加载统一平台网页；templates/lockquiz/checkin.html 是服务端打卡管理页面。当前仓库树中没有发现独立 Windows 锁屏打卡代理的原生源码工程。因此，本次桌面品牌元数据更新不等于已完成原生打卡客户端升级；该代理需要纳入仓库或明确其独立仓库后，才能安全修改、构建和发布。