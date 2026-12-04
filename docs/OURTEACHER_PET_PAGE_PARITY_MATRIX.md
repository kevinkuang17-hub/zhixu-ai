# OurTeacher 宠物中心逐页复刻对照矩阵

更新时间：2026-12-04  
验收原则：OurTeacher 是页面级视觉与交互基准。此矩阵只记录已核实的源码映射与采集状态；未采集的参考页不得按推测标记为完成。

## 1. 当前采集状态

已知参考入口：
- 宠物首页/教师工作区入口：`https://www.ourteacher.cc/next/chat/19?session=...`（用户提供的完整 URL 含会话参数；此处不保存会话参数）
- 成长档案：`https://otf-pub-cdn.ourteacher.cc/uploads/pet_view_0713/pet.html`

2026-12-04 通过当前网页读取环境访问以上两处均失败（页面不可访问）。这表示“未取得参考页面证据”，不代表参考页不存在或页面内容已采集。不得猜测其具体布局、颜色、插画、控件或弹窗。

仓库已有授权采集器：`tools/reference_site_capture.py`。它支持白名单域名/路径、人工正常登录、只读控件探测、页面清单、截图（仅在确认页面为合成/演示数据时启用）、版本差异及任务清单。遇到访问拒绝、验证码或 robots 限制必须停止，不得绕过。

## 2. 逐页对照矩阵

| # | OurTeacher 参考页面/状态 | 参考证据 | 知序 AI 现有代码候选 | 当前结论 |
|---|---|---|---|---|
| 1 | 宠物首页 / 我的宠物 | 待授权采集；用户历史截图需重新取得可读文件 | `templates/student_pet_home.html` | 代码存在；视觉一比一未验收 |
| 2 | 宠物形象选择 / 图鉴 | 待采集 | `templates/student_pet.html`、`static/pet3d.js`、`lqpet_fig.py` | 代码存在；形象与布局未验收 |
| 3 | 成长档案（pet_view_0713/pet.html） | 已知 URL；当前自动读取不可访问 | `templates/student_pet_archive.html`、`zhixu_pet_archive.py` | 代码存在；视觉一比一未验收 |
| 4 | 社区成长档案 / 班级宠物场景 | 待采集 | `templates/student_pet_community_archive.html`、`templates/zhixu/class_pets.html` | 代码存在；参考对应关系待确认 |
| 5 | 宠物周边 / 装扮衣橱 | 待采集 | `lqpet.py`、`static/lqf_aipet.js` | 有底层规则；学生端页面映射未验收 |
| 6 | 宠物房间 / 家具布置 | 待采集 | 需继续核对现有素材、模板和路由 | 未完成映射 |
| 7 | 宠物排行榜 | 待采集 | `templates/zhixu/class_pets.html`（教师班级积分中心含 ranking 数据） | 仅确认教师端候选，不代表学生端复刻 |
| 8 | 宠物小卖部 / 商品详情 / 兑换记录 | 待采集 | `templates/zhixu/class_pets.html`、`lq_app.py` 中 `/zhixu/class-pets` 处理逻辑 | 已有教师端商品/兑换逻辑；学生端体验未验收 |
| 9 | 评价记录 / 撤回评价 | 待采集 | `templates/zhixu/class_pets.html`、`lq_app.py` 中评价新增/撤回逻辑 | 已有教师端业务逻辑；视觉与完整交互未验收 |
| 10 | 教师宠物管理 / 班级展示 | 待采集 | `templates/school_pets.html`、`templates/zhixu/class_pets.html` | 代码存在；参考页对照未验收 |
| 11 | 家长宠物成长查看 | 待采集 | `templates/parent_pets.html` | 代码存在；只读授权及视觉仍需验收 |

## 3. 统一验收记录模板

每个页面正式验收前必须补齐：
- 参考 URL（去除会话参数、个人标识和敏感 query）
- 参考截图路径与采集时间
- 视口宽高、滚动位置、弹窗/标签/筛选等状态
- 知序 AI 页面路由与模板
- 页面骨架、主视觉占比、宠物主体尺寸/位置、内容宽度、卡片排列、间距、字体层级、色彩、边框/圆角、阴影、弹窗和按钮位置差异
- 可见控件清单：初始状态、触发方式、结果状态、关闭/返回行为、错误状态
- 差异修正记录、复测截图、验收人和结论

结论只允许：`未采集`、`待开发`、`开发中`、`待视觉验收`、`待交互验收`、`通过`。没有截图和状态证据不能标记“通过”。

## 4. 当前下一步（阻塞项）

1. 通过用户授权的正常浏览器会话或用户提供的原始截图，取得首页与成长档案的参考证据。
2. 先对首页、成长档案做相同视口的并排视觉样板；不先开发商城新功能。
3. 样板达到视觉验收后，再逐页推进图鉴、社区、装扮、房间、商城、排行榜和评价页面。
4. 最后再接入各页面业务闭环并进行 MySQL、权限、跨端和生产验收。

## 5. 当前禁止的完成声明

- 不得将 GitHub PR 合并等同于生产部署。
- 不得将模板/路由存在等同于 OurTeacher 视觉复刻。
- 不得将教师端商城等同于学生端小卖部已完成。
- 不得把未访问页面的推测写成已采集事实。
- 不得将静态截图当作真实交互功能。


## 6. 同视口截图比对工具

PR #120 新增 `tools/pet_visual_compare.py`。它只处理本地截图，不访问 OurTeacher，也不会修改原始图片。

安装依赖（项目 CI 已安装 Pillow）：
```bash
python -m pip install Pillow
```

采集两张相同视口、相同滚动位置、相同交互状态的 PNG 后执行：
```bash
python tools/pet_visual_compare.py \
  --reference evidence/ourteacher/pet-home-1440x900.png \
  --target evidence/zhixu/pet-home-1440x900.png \
  --output evidence/review/pet-home-1440x900-comparison.png
```

输出：
- `*-comparison.png`：从左到右为 OurTeacher 原图、知序 AI 页面、增强差异图。
- `*-comparison.json`：视口、RGB 平均差异、差异像素比例和计数。

注意：
- 两张图尺寸不一致时工具会拒绝运行，不自动缩放。
- 像素差异数值只用于定位，不是自动通过门槛；动态内容、字体抗锯齿、动画帧和滚动位置都会影响数值。
- 页面通过仍需人工核对主布局、宠物主体、字体、组件和交互状态。
- 不得将参考站的个人信息、学生姓名、头像或会话参数放进仓库；提交前使用合成数据或脱敏截图。
