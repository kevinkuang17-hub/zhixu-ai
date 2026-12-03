# 授权参考网站采集器（开发工具）

## 用途
采集已获授权网站的页面标题、可见结构、导航链接、控件标签、基础视觉 token、资源元数据和截图，输出 JSON 清单供产品分析与页面映射。**不会下载或复制网站源代码，也不会镜像第三方图片/视频文件。**

## 安装
```bash
python -m pip install -r requirements-reference-capture.txt
python -m playwright install chromium
```

## 使用
仅在你拥有或已获明确授权访问的域名和路径范围内运行：

```bash
python tools/reference_site_capture.py \
  --start-url 'https://example.com/pet/' \
  --allow-origin 'https://example.com' \
  --path-prefix '/pet' \
  --max-pages 30 --max-depth 2 \
  --output ./artifacts/reference-pet
```

如页面需要登录，请在获授权的普通浏览器会话中人工查看；此 CLI 不接收 Cookie、密码或会话令牌，不处理登录绕过、验证码、付费墙或访问控制。遇到访问拒绝即记录并停止该页。

## 输出
- `manifest.json`：本次采集总清单、访问状态和页面结果。
- `*.json`：每页的可见区块、链接、控件标签、视觉 token 和资源元数据。
- `*.png`：对应页面截图。

## 安全边界
- 域名白名单与可选路径前缀双重限制；第三方来源请求被阻断。
- 尊重 robots.txt；无法读取 robots 策略时失败关闭。
- 页面数量、深度、视口和超时均有限制。
- 不读取输入框值、Cookie、LocalStorage、SessionStorage 或页面认证信息。
- 采集结果仅用于页面结构分析；第三方素材的复用需另行确认许可。
- 该工具目前是开发者 CLI，不代表已接入生产管理后台或已完成 OurTeacher 实站采集。
