# 知序 AI V0.9.0 — MySQL-only 数据底座

## 数据库
- 生产运行时仅允许 MySQL 8.0 + PyMySQL；SQLite URL 会在应用启动时被明确拒绝。
- Docker Compose 增加私有 MySQL 服务与持久化命名卷，数据库容器不发布公网端口。
- 数据库连接使用 SQLAlchemy URL.create，特殊字符密码可安全处理。
- MySQL 连接池、utf8mb4、READ COMMITTED、连接预检与连接回收统一配置。
- 增加 MySQL schema migration history，启动时记录基础架构版本及自动补列记录。
- 健康检查返回数据库引擎与版本；健康页明确检查 MySQL 8。

## 迁移与运维
- 提供一次性旧 SQLite → MySQL 导入工具，仅用于读取既有历史库；运行后的应用不再连接或创建 SQLite 数据库。
- 导入前检查目标 MySQL 是否为空；目标已有业务数据时拒绝覆盖。
- 备份改为 mysqldump 一致性导出、gzip 完整性检查、SHA256 校验及 14 天保留。
- 恢复流程改为 MySQL 导入；部署失败时保留数据库卷并执行应用代码回滚。
- MySQL 容器只在 Docker 私有网络中开放 3306，不映射到公网。
- 初次部署与自动部署都会生成缺失的数据库随机凭据，并在 MySQL 健康后再启动应用。

## CI/CD
- 增加 MySQL 8 服务容器 schema 集成测试，完整 ORM 表结构创建成功才允许后续构建和发布。
- 安装脚本、运维脚本、README、CI/CD 与恢复手册统一为 MySQL 8 操作口径。

## 兼容说明
- 旧 SQLite 数据库不会自动删除；迁移完成并完成恢复演练前保留只读副本。
- 旧 SQLite 文件只用于一次性导入；新版本应用不再使用 SQLite。
- 生产环境需确保 .env 中 MYSQL_PASSWORD 与 MYSQL_ROOT_PASSWORD 已生成并保持权限 600。
