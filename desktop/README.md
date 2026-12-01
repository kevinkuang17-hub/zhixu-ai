# 知序 AI Windows 桌面客户端 V0.7.0

## 品牌与安装体验
- 产品名称：知序 AI
- 英文标识：Zhixu AI
- 产品描述：家庭学习管理平台
- 默认服务器：https://portal.aikstar.com
- 安装程序：`ZhixuAI-Setup-0.7.0-x64.exe`
- Windows 安装图标、安装向导侧边品牌图、桌面快捷方式、开始菜单和卸载图标统一使用 `build/icon.ico` / `build/installer-sidebar.bmp`。

## 安装时协议确认
NSIS 安装向导展示 `build/license.txt`，要求用户接受后继续安装。随安装资源同时提供：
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
2. 打开 Actions，运行 `Build Zhixu AI Windows Installer`，或推送 `desktop-v0.7.0` 标签。
3. 下载 Actions Artifact 中的 `.exe`。
4. 登录知序 AI，打开 `/admin/downloads`，上传以 `ZhixuAI` 开头的 `.exe`，填写版本与更新说明。
5. 普通登录用户在 `/downloads` 下载。

## 说明
- 当前源码包包含安装品牌资源、安装协议、首次启动同意页及自动构建工作流。
- 当前交付环境不是 Windows，尚未在本次会话生成真实 `.exe`；需要运行 Windows 工作流后再上传发布。
- 本构建尚未配置代码签名证书。正式广泛分发前，建议配置可信代码签名证书并在 Windows 10/11 上测试安装、升级和卸载。
