# 知序 AI V1 学校管理与学生门户接口边界

## 当前状态

学校管理端与学生端真实网页业务已在 V1 分支实现。业务流程与权限模型见 SCHOOL_STUDENT_V1.md。

## 真实网页路由

| 方法 | 路径 | 访问身份 | 作用 |
|---|---|---|---|
| GET/POST | /school/manage | 平台管理员、学校所有者/管理员 | 学校、教师成员、班级关联、学生账号与授权 |
| GET | /school/health | 平台管理员、学校所有者/管理员 | 当前可管理租户的聚合健康统计 |
| GET/POST | /teacher/school-delivery | 学校教师 | 发布本人已审核作业 |
| GET/POST | /teacher/school-delivery/{publication_id}/submissions | 发布作业的教师 | 查看本次提交、人工评分与反馈 |
| GET/POST | /student/login | 学生独立账号 | 学生身份登录 |
| GET | /student | 学生独立会话 | 个人作业和成绩 |
| GET/POST | /student/assignment/{publication_id} | 学生独立会话 | 查看本班作业并提交一次 |
| GET/POST | /student/change-password | 学生独立会话 | 首次登录改密 |
| POST | /student/logout | 学生独立会话 | 退出 |

## 兼容 JSON 路由

以下旧接口继续保持 501，避免把网页工作流误当成已经稳定的外部 API：

| 方法 | 路径 | 当前状态 |
|---|---|---|
| GET | /api/v1/school/overview | 501，等待独立 DTO/API 版本化 |
| POST | /api/v1/school/classes | 501，网页端通过学校租户表创建关联 |
| GET | /api/v1/student/me | 501，学生网页会话已独立实现 |
| GET | /api/v1/student/assignments | 501，网页端学生作业列表已实现 |
| POST | /api/v1/student/submissions | 501，网页端提交流程已实现 |

## 身份、权限和数据隔离

- 教师和管理员继续使用 Flask-Login User。
- 学生使用 ZhixuStudentAccount，不复用教师凭据。
- 学校所有者/管理员仅能管理其 membership 所属学校；平台管理员拥有平台级支持能力。
- 教师只能发布自己的 TeacherAssignment，并且只能发布到本人任课且已关联的学校班级。
- 学生只能查询本人 school_class_id 的发布；提交唯一约束为 publication_id + student_account_id。
- 学生 DTO 必须剔除答案、解析和评分规则。
- 学生 POST 使用独立 CSRF token；密码哈希、失败限流、4 小时会话和 session_version 撤销机制均在服务端执行。
- 学校管理员需确认监护人授权后方可创建学生账号；撤销授权会停用账号并撤销会话。平台不收集监护人联系方式。

## 错误语义

- 未登录的教师/管理员页面遵循 Flask-Login 行为。
- 学生未登录跳转至 /student/login。
- 跨租户或跨教师对象访问返回 403/404，不返回其他租户数据。
- 重复提交返回 409；过期作业提交返回 403；CSRF 失败返回 400。

## 未来外部 API

若开放 JSON API，应新增单独的 schema/DTO、幂等键、分页上限、速率限制和 OpenAPI 文档。不得把 HTML form 路由或历史 501 占位接口当成外部 API 契约。
