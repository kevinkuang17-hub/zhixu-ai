# 知序 AI 自动 CI/CD（V0.8.0）

## 自动化行为

- 每次推送到 `main`：执行 Python 语法和清单校验、Windows x64 安装包构建、Chrome 插件 ZIP 打包、GitHub Release 发布、VPS 部署。
- 每个主分支工作流运行生成唯一客户端版本：`0.8.<GitHub Actions run_number>`，例如 `0.8.12`。该版本号写入构建产物，不回写源码版本。
- Pull Request：只执行校验，不部署、不发布。
- Windows 客户端通过 electron-updater 从 `https://portal.aikstar.com/static/updates/windows/latest.yml` 检查更新。
- Windows 更新由用户选择下载；下载完成后可立即安装，或选择稍后并在退出时安装。
- Chrome 插件自动构建 ZIP 并同步到网站下载目录。Chrome Web Store 发布需要额外的商店 API 凭据及审核，当前流程不宣称可自动绕过审核。

## 一次性 VPS 配置

先将本分支合并到 main，再在 VPS 执行：

```bash
cd /root/zhixu-ai
bash ops/setup-github-deploy.sh
```

脚本会创建受限的 `zhixu-deploy` SSH 用户，并安装仅允许执行 `/usr/local/sbin/zhixu-deploy` 的 sudo 规则。私钥只在脚本输出一次，保存到 GitHub Secrets 的 `VPS_SSH_KEY`。

## GitHub 仓库 Secrets

在 Settings -> Secrets and variables -> Actions -> New repository secret 添加：

| Secret | 内容 |
|---|---|
| `VPS_HOST` | `70.39.207.61` |
| `VPS_SSH_PORT` | SSH 端口，通常为 `22` |
| `VPS_SSH_KEY` | setup 脚本输出的完整私钥 |
| `VPS_SSH_KNOWN_HOSTS` | 可选，`ssh-keyscan -H 70.39.207.61` 的输出 |

部署用户名固定为 `zhixu-deploy`，应用目录固定为 `/root/zhixu-ai`。不要将私钥放入仓库、工作流文件或聊天。

## 源站更新文件

Compose 将宿主机 `static/updates` 挂载到容器的 `/app/static/updates`。更新清单和安装包由受限部署脚本复制到：

- `/root/zhixu-ai/static/updates/windows/latest.yml`
- `/root/zhixu-ai/static/updates/windows/ZhixuAI-Setup-<version>-x64.exe`
- `/root/zhixu-ai/static/updates/windows/ZhixuAI-Setup-latest-x64.exe`

这些文件通过 Flask 静态目录提供，无需新增 Nginx 监听端口，也不会改变现有 Cloudflare 8443 源站转发。

## 备份和回滚

每次 VPS 部署先备份代码、`.env`、`data` 和客户端更新目录到 `/root/zhixu-ai-cicd-backups`。新镜像启动后必须通过 Docker healthcheck 才算成功；失败时自动恢复上一版代码及运行数据并重新构建。保留最近 14 天的备份。

## 首次上线注意事项

- 合并 PR 前，先执行 VPS 一次性配置并创建上述 Secrets，否则第一次自动部署 job 会明确失败。
- VPS 必须允许 GitHub-hosted runner 连接 SSH 端口。建议使用 SSH host key pinning（设置 `VPS_SSH_KNOWN_HOSTS`）。
- Windows 安装包当前未配置代码签名证书；Windows SmartScreen 可能显示未知发布者提示。
- 当前 Chrome ZIP 自动部署到网站下载目录；Chrome Web Store 自动上传/发布需后续添加商店开发者凭据。
- GitHub Release 会在每次 main 发布构建后自动生成 `v0.8.<run_number>` 标签。
