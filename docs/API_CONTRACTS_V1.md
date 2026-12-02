# 知序 AI V1 API 契约：学校管理与学生端预留接口

版本：V1（接口边界已建立；业务功能默认关闭）

## 设计原则

- 教师端先交付。学校管理端、学生端仅预留稳定 API 边界，不在本版本开放数据读写。
- 预留接口必须先经过登录态与独立权限检查；未登录返回 401，无权限返回 403，已授权但业务尚未启用返回 501。
- 501 响应统一使用 JSON，包含 `error=capability_not_enabled`、`capability` 和文档位置。
- 预留接口不查询、不返回教师、班级、学生、作业或成绩数据；POST 不创建任何业务记录。
- Cookie 会话的 POST 必须通过 CSRF 校验，提交 `X-CSRF-Token` 请求头或表单 `_csrf_token`。只有使用独立哈希令牌校验的阅卷插件接口可以走 Bearer 令牌通道。
- 不得将教师账号直接当成学生账号，也不得仅凭 URL 中的班级/学生 ID 访问数据。

## 当前已注册路由

| 方法 | 路径 | 权限 | 当前行为 |
|---|---|---|---|
| GET | `/api/v1/school/overview` | `school.manage` | 501，未开放 |
| POST | `/api/v1/school/classes` | `school.manage` | 501，不创建数据 |
| GET | `/api/v1/student/me` | `student.portal` | 501，未开放 |
| GET | `/api/v1/student/assignments` | `student.portal` | 501，不读取作业 |
| POST | `/api/v1/student/submissions` | `student.portal` | 501，不接收/保存提交 |

## 响应示例

未登录：

```json
{"ok": false, "error": "authentication_required"}
```

已登录但无对应权限：

```json
{"ok": false, "error": "permission_required"}
```

已登录且有权限，但功能尚未启用：

```json
{
  "ok": false,
  "error": "capability_not_enabled",
  "capability": "student_portal",
  "status": "reserved",
  "message": "该接口已预留，当前版本尚未启用对应业务和数据访问。",
  "documentation": "https://github.com/kevinkuang17-hub/zhixu-ai/blob/main/docs/API_CONTRACTS_V1.md"
}
```

## 权限

- `school.manage`：学校管理端预留权限。
- `student.portal`：学生端预留权限。

两个权限不会自动授予普通教师。超级管理员可在统一权限中心查看/管理权限，但授予权限不会绕过 501 关闭状态。

## 启用前置条件（不可跳过）

1. 明确学校、校区、班级、教师、学生和监护人之间的数据归属及授权关系。
2. 建立独立的学校租户与成员关系；不能把现有 `ZhixuClass.owner_id` 教师私有数据直接提升为学校共享数据。
3. 建立学生身份验证、监护人同意、账号恢复、会话过期和撤销机制；学生身份不能复用教师登录凭据。
4. 建立学校管理员、教师、学生、监护人角色矩阵和对象级访问控制。
5. 明确作业发布、撤回、截止时间、提交版本、迟交、评分可见性和教师复核规则。
6. 完成跨学校 IDOR、越权、CSRF、会话固定、速率限制、数据导出和删除测试。
7. 完成隐私政策、数据保留、删除与导出流程审查，再通过独立开关启用功能。

## 后续兼容约定

- API 前缀固定为 `/api/v1`；破坏性字段/语义变更必须升主版本。
- 时间使用带时区的 ISO 8601；分页使用 `limit` 与 `cursor`，服务端设置上限。
- 写请求应支持幂等键；错误响应提供稳定机器码。
- 学生端响应默认最小化字段，绝不向学生返回教师内部备注、评分规则草稿或其他学生信息。
