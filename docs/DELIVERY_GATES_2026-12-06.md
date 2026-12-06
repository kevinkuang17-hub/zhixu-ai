# 知序 AI 当前交付门禁（2026-12-06）

> 本文记录 main 分支可核实状态。代码提交、CI、Release、VPS 部署、实站采集和业务验收分别计数，不互相替代。

## 当前 main

- HEAD：`28262f465a4995d9dcf49b55765cace159fafff8`（交付门禁台账更新）。
- 最新功能代码：`d5b1678a59c1d2d6e0de71e3a5271a67912b19e4`（登录态 SPA hash 路由身份与页面稳定等待修复）。
- 功能提交对应 push workflow run `47598791480`：结论 success。
- 已成功 job：源码校验、MySQL 8 schema、Chrome 扩展打包、Windows 安装包、macOS、Linux、GitHub Release。
- VPS 部署 job：skipped。不能标记生产部署完成。
- 文档提交本身不代表重新运行了完整构建。

## P0 网站智能采集中心剩余验收

1. 在 VPS 执行 main 更新、MySQL 幂等迁移、Worker/Web 重建与健康检查；记录镜像、容器、版本和迁移结果。
2. 在用户授权的 Chrome 登录会话中，对 OurTeacher `/next/chat` 与独立 CDN 成长档案入口执行递归采集；验证 hash 路由、深度/页数限制、断点续采、原标签恢复。
3. 核对 MySQL 页面记录、结构评分、层级孤儿/环路、登录墙、SPA 诊断、资源组件关联和任务审计。
4. 在演示数据确认前保持截图关闭；需要视觉验收时再启用截图，并完成并排查看、差异热区与设计 token 核对。
5. 用第二个独立授权网站做通用性验收；不得把 OurTeacher 特例写死。
6. 只有部署、实站采集、MySQL 记录和管理员验收均有证据后，才关闭 P0 采集中心。

## P0 宠物中心交付门禁

1. 将 OurTeacher 首页、成长档案、社区成长档案采集结果分别映射到知序 AI 页面。
2. 对 `student_pet_home.html`、`student_pet_archive.html` 和社区档案逐项核对布局、宠物展示、成长状态、周边/商城/排行榜/评价记录等功能；不得把素材元数据识别当作素材授权。
3. 生成差异任务，完成实现后再次采集知序 AI 页面并复验；未映射、低质量或未访问页面保持 needs_review。
4. 通过教师/学生权限、MySQL 持久化、交互回归和桌面端会话测试后再发布。

## 其他未关闭项

- PR #102：桌面端会话导航安全加固，仍为 open，head `164fe8082d95312e01c4be4a6207c2e33df7e152`。其 workflow run `47146441331` 的源码、MySQL、Windows、Linux、Chrome 扩展 job 通过；macOS job cancelled，VPS/Release/商店 job skipped，workflow 总结论 failure。PR 当前 mergeable=false，不能直接合并；需基于最新 main 重新同步后重跑完整 CI。
- Chrome Web Store 上架、VPS 下载中心同步及生产版本核验，不因 ZIP 构建成功而视为完成。
- 学校/学生真实业务闭环、统一权限中心及客户端正式发布仍需独立验收。

## 状态规则

`coded` → `CI passed` → `merged` → `deployed` → `live capture verified` → `accepted`。任何阶段缺少证据，不得跳级标记完成。
