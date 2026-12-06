# 知序 AI 网站智能采集助手 v1.0.987

## 安装（官方 ZIP）
1. 在 Chrome 地址栏打开 `chrome://extensions`。
2. 开启「开发者模式」。
3. 点击「加载已解压的扩展程序」，选择本目录。
4. 登录 `https://portal.aikstar.com` 管理员账号。
5. 在「系统管理中心 → 网站智能采集中心」登记目标网站的授权源和允许路径。
6. 打开系统已登记授权的网站路径，点击扩展图标；系统自动显示授权站点并默认选择登录态递归模式。操作者仍须明确确认演示数据范围和网站访问授权后启动。

## 当前能力
- 统一使用后台采集引擎读取标题、语义区块、导航、表单/表格/网格结构、控件标签、弹窗/Tab/展开状态、同源站内链接和资源元数据；依据实际观察到的结构自动归纳页面类型与模块名称。
- 不读取表单输入值，不导出 Cookie、密码、token、浏览器存储，不自动点击页面控件，不保存截图或第三方素材文件。
- 只支持 HTTPS 当前页面；服务端还会重新验证管理员授权 origin 和路径前缀。
- 提交时在一个后台临时标签页内使用已登录的知序 AI 同源会话及 CSRF token，提交完成后立即关闭标签页。
- 扩展只使用管理端预先登记的授权站点和路径前缀，用户不能在扩展中自行添加或修改站点。默认使用当前已登录浏览器会话递归采集，页数上限 20、深度 3，由系统固定控制。
- 自动递归 Worker 不继承浏览器登录态；需要登录后才能访问的页面仍需在已授权浏览器会话中单独采集，不能通过导出 Cookie 或令牌解决。

## 注意
当前为开发包，尚未上架 Chrome Web Store。若浏览器无法访问知序 AI 管理员页面，请先登录知序 AI。遇到站点访问限制、验证码或无权限提示，应停止操作。


## 扩展职责边界（v1.0.987）

- Chrome 扩展是只读数据采集终端：读取当前页面的脱敏结构、控件、导航、弹窗/Tab 状态及资源元数据。
- 扩展不创建、启动、排队、暂停、恢复或管理采集任务，也不执行递归导航。
- 扩展仅将当前页面证据提交到知序 AI 后台；后端负责授权复核、MySQL 持久化、采集任务登记、页面发现、版本比较、分析任务和研发待办创建。
- 页面范围只接受管理员登记的 origin 与 path prefix；扩展仅对当前页面执行采集，不允许用户自行添加站点或调整参数。
- 每次采集仍须明确确认演示/测试数据与网站访问授权；扩展不读取或导出 Cookie、密码、表单值、浏览器存储或 token。

## 官方 ZIP 安装与手动更新

1. 从知序 AI 官方下载中心下载网站智能采集扩展 ZIP，并解压到一个固定目录。
2. 打开 chrome://extensions，启用开发者模式，选择“加载已解压的扩展程序”，指向解压目录。
3. 更新时下载新 ZIP，将新文件覆盖到同一个目录（不要移动或重命名目录），再回到 chrome://extensions 点击扩展卡片上的“重新加载”。
4. 此独立分发方式不会通过 Chrome Web Store 自动更新；每次更新请从知序 AI 官方下载中心获取新 ZIP。


## Dialog and disclosure state inventory

The authenticated page inventory records visible and hidden dialog/modal/menu containers and native `details` disclosure elements, including observed state, visibility, heading/label and control counts. This is observational only: the extension does not click controls, open dialogs, submit forms or trigger business actions. Closed states are not claimed as captured until naturally opened by the authorized user.
