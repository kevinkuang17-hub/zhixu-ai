# Batch 49 — 工程任务与风险管理数据模型设计

状态：设计阶段；不代表已实现或已部署。  
标准依据：ZHIXU-GOV-001。

## 1. 目标与事实来源

将工程治理从只读静态基线升级为可审计的项目运营工作台。任务、风险和状态变更以 MySQL 8 为唯一运行时事实来源；GitHub PR/CI/Release 与生产部署记录作为外部证据引用，不复制凭证或秘密。

本阶段不改变学校教学业务数据模型，不读取学生个人数据，不把学生成绩或宠物数据作为研发绩效指标。

## 2. 工程任务实体

建议表：`zhixu_engineering_task`

| 字段 | 类型建议 | 规则 |
|---|---|---|
| id | BIGINT PK | 自增主键 |
| task_key | VARCHAR(40) UNIQUE | 稳定编号，如 G03/B49-T01 |
| title | VARCHAR(180) | 必填 |
| description | TEXT | 业务背景与范围 |
| module_id | VARCHAR(64) | 对应治理模块登记 |
| priority | VARCHAR(8) | P0/P1/P2/P3 |
| status | VARCHAR(24) | proposed/ready/in_progress/in_review/ci_passed/merged/released/deployed/accepted/blocked/deferred |
| owner_user_id | BIGINT NULL | 关联 user.id；删除账号时不得级联删除任务 |
| due_at | DATETIME(6) NULL | 明确时区口径 |
| acceptance_criteria | TEXT | 可验证的完成条件 |
| evidence_url | VARCHAR(512) NULL | PR/CI/测试/验收证据链接 |
| created_by / updated_by | BIGINT | 操作者 |
| created_at / updated_at | DATETIME(6) | 服务端时间 |

索引：task_key 唯一；(status, priority)、(module_id, status)、(owner_user_id, status)、due_at。

## 3. 工程风险实体

建议表：`zhixu_engineering_risk`

| 字段 | 类型建议 | 规则 |
|---|---|---|
| id | BIGINT PK | 自增主键 |
| risk_key | VARCHAR(40) UNIQUE | 稳定风险编号 |
| title | VARCHAR(180) | 必填 |
| description | TEXT | 风险事实与影响范围 |
| probability | TINYINT | 1–5，服务端校验 |
| impact | TINYINT | 1–5，服务端校验 |
| mitigation | TEXT | 缓解措施 |
| trigger_condition | TEXT | 风险触发条件 |
| owner_user_id | BIGINT NULL | 责任人 |
| status | VARCHAR(24) | open/mitigating/monitoring/closed/accepted |
| linked_task_key | VARCHAR(40) NULL | 关联工程任务编号 |
| created_by / updated_by | BIGINT | 操作者 |
| created_at / updated_at | DATETIME(6) | 服务端时间 |

风险分值由服务端按概率×影响计算；不能由客户端提交一个可任意修改的风险等级。

## 4. 审计与状态机

- 复用现有 AuditLog，module 固定为 engineering；记录 actor、实体编号、动作、状态前后变化和时间，不记录令牌、密钥或学生个人信息。
- 状态流转采用服务端白名单；非法跳转返回 400/409。
- `accepted` 必须有验收人和可复核证据；`deployed` 必须关联部署记录/健康检查证据。
- 完成、关闭或接受风险均保留审计历史；不提供物理删除入口。
- 写操作要求已登录、管理员/授权工程角色、CSRF 校验和幂等保护。

## 5. 成熟度评估

现有 `module-maturity-register.json` 作为基线快照。后续评估写入需包含模块、级别、六化证据、评估人、复核人、复核时间、结论和关联任务。不得通过表单直接提升等级；每次晋级必须经过证据评审。

## 6. MySQL 8 迁移与上线

- 新表通过显式、带版本号的迁移脚本创建；迁移前检查当前 schema 和备份。
- 迁移脚本应支持重复执行或通过 schema-version ledger 保证只执行一次。
- 不在应用请求路径执行 DDL，不依赖 SQLite，不直接删除/重建现有业务表。
- CI 使用 MySQL 8 验证列、索引、唯一约束、外键策略和迁移重复执行。
- 部署前执行备份完整性检查；失败即停止。提供前向修复与回滚/恢复方案。
- VPS 生产部署须另行授权，CI 的 schema 测试不等于生产迁移完成。

## 7. 驾驶舱指标

先接入可验证的任务和风险聚合：按状态/优先级/模块统计任务数、阻塞数、逾期数、风险分布、风险未缓解数。每项指标记录查询口径、更新时间、范围和责任人。没有真实记录时显示“暂无数据”，不得用静态样例填充。

## 8. 验收标准

- 多角色访问控制、管理员授权、CSRF 和对象级访问测试通过。
- 状态机非法流转、缺少验收证据、重复提交均被拒绝。
- MySQL 8 迁移和 schema 测试通过；迁移脚本重复运行无破坏。
- 所有变更写入审计日志，且日志无秘密/不必要个人数据。
- 驾驶舱数据能与 MySQL 查询结果复算一致。
- 生产部署、真实备份恢复和业务验收分别记录，不由 CI 推断。
