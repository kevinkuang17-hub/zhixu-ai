# 知序 AI MySQL 备份与恢复操作手册

## 数据架构

生产环境只使用 MySQL 8.0。数据库数据目录位于 Docker named volume `zhixu_mysql_data`，MySQL 仅加入 Docker 内部网络，不对公网发布 3306。应用容器使用 `zhixu_app` 最小权限账号连接。

## 自动备份

VPS 初始化后会安装 systemd timer，每天约 03:30（服务器本地时间）执行：
- 通过 MySQL `mysqldump --single-transaction` 导出数据库；
- 归档 SQL、`.env`、实例附属文件、媒体、客户端更新和下载文件；
- 生成 SHA256 校验文件；
- 保留最近 14 天备份。

查看任务：

    systemctl status zhixu-backup.timer
    systemctl list-timers zhixu-backup.timer
    journalctl -u zhixu-backup.service -n 100 --no-pager

手动备份：

    sudo /usr/local/sbin/zhixu-backup

## 恢复前注意

恢复会覆盖 MySQL 当前数据。先暂停应用写入，并将当前数据库另行备份。备份可能包含儿童资料、账号信息和密钥，不要发给第三方。

## 恢复步骤

1. 选择并验证备份：

       cd /root/zhixu-ai/data/backups/daily
       sha256sum -c zhixu-backup-YYYYMMDDTHHMMSSZ.tar.gz.sha256

2. 解压到隔离目录：

       mkdir -p /root/zhixu-restore-check
       tar -xzf zhixu-backup-YYYYMMDDTHHMMSSZ.tar.gz -C /root/zhixu-restore-check

3. 暂停应用并确保 MySQL 正常：

       cd /root/zhixu-ai
       docker compose stop zhixu-web
       docker compose up -d zhixu-mysql
       docker compose ps zhixu-mysql

4. 确认归档中存在 `zhixu-mysql-*.sql`，再导入（替换 SQL 文件名）：

       docker exec -i zhixu-mysql sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" "$MYSQL_DATABASE"' < /root/zhixu-restore-check/data/backups/daily/zhixu-mysql-YYYYMMDDTHHMMSSZ.sql

5. 恢复 `.env`、媒体及实例附属文件前，先核对目标实例和文件内容。不要覆盖错误实例的 `.env`。不要恢复旧 SQLite 文件作为运行数据库。

6. 启动并验证：

       docker compose up -d
       docker compose ps
       docker compose logs --tail=150 zhixu-web
       curl -fsS http://127.0.0.1:5101/healthz

7. 登录网站检查账号、班级、学生、作业附件、积分流水、兑换记录和客户端下载。

## 旧数据迁移说明

首次切换 MySQL 时，部署脚本会在 MySQL 目标库为空的情况下执行一次性导入。迁移工具会拒绝向非空数据库重复写入，并在成功后写入 `data/instance/.mysql-migration-complete` 标记。旧数据库文件不会自动删除，待完成业务核对和 MySQL 备份恢复演练后，才可以由管理员按数据保留要求安全归档或删除。

## 恢复演练

生产自动部署启用前，应在隔离环境完成 MySQL 逻辑备份导入、应用启动、关键业务抽查及回滚验证。仅有备份文件和 SHA256 不代表已经验证可恢复。
