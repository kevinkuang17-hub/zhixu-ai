# 知序 AI 原生移动客户端（Android & iOS）

本目录为 **Capacitor 6** 原生移动 App 工程，通过 `server.url = "https://portal.aikstar.com/apps?app_shell=1"` 与服务端实时绑定：

- **真正原生 App 体验**：无浏览器地址栏、原生顶部栏与底部 5-Tab 导航、刘海屏/灵动岛安全区适配、禁用 iOS 长按链接预览 (`allowsLinkPreview: false`)。
- **防转发与动态水印**：禁用 `navigator.share`、长按菜单与复制链接；内置动态防泄密水印（`知序 AI · 当前账号 · 日期`）。
- **网页端更新实时同步手机端**：每次网页端发布新版本后，Android 与 iOS 客户端通过 `/api/client/release-manifest` 自动检测版本变化并即时刷新同步，无需重新过审发版。

## 打包原生 Android APK / AAB
```bash
cd mobile
npm install
npx cap add android
npx cap sync android
cd android && ./gradlew assembleRelease
```

## 打包并签名原生 iOS IPA（App Store / TestFlight / Ad-Hoc）
1. 在 macOS 上使用 Xcode 打开工程：
```bash
cd mobile
npm install
npx cap add ios
npx cap sync ios
npx cap open ios
```
2. 在 Xcode → **Signing & Capabilities** 中选择你的 **Apple Developer Team**（需 Apple Developer Program 证书 `$99/年`），即可构建已签名的 `.ipa` 上传 TestFlight / App Store。
3. 如使用免审核的 **iOS 描述文件（`.mobileconfig`）** 方式：服务端 `lq_sys.py` 已内置 OpenSSL CMS/PKCS#7 自动签名，部署在配置了域名 HTTPS 证书（如 Let's Encrypt `portal.aikstar.com`）的 VPS 后，iOS 安装界面将自动显示绿色 **「已验证」**（也可通过环境变量 `IOS_PROFILE_CERT` / `IOS_PROFILE_KEY` / `IOS_PROFILE_CHAIN` 指定证书路径）。
