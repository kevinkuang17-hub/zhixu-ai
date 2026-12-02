# 知序 AI MySQL 8 备份与恢复手册（V0.9.0）

## 自动备份

VPS 初始化后安装 systemd timer，每天约 03:30（服务器本地时间）执行：

- 使用 MySQL 8 mysqldump --single-transaction --quick 导出 InnoDB 一致性数据库快照。
- gzip 压缩并执行 gzip -t 校验。
- 归档 SQL dump、.env、data/instance 附属文件、data/media、static/updates 和 static/downloads。
- 生成 SHA256 校验文件，权限 600。
- 保留最近 14 天备份。

查看任务：

    systemctl status zhixu-backup.timer
    systemctl list-timers zhixu-backup.timer
    journalctl -u zhixu-backup.service -n 100 --no-pager

手动备份：

    sudo /usr/local/sbin/zhixu-backup

## 恢复前注意

恢复会覆盖 MySQL 中的业务表数据和文件目录。必须先暂停写入，并先对当前状态再做一次备份。备份可能包含儿童照片、家庭学习记录、账号信息及密钥，禁止发送给第三方。

不要删除 Docker 卷 zhixu_mysql_data。不要执行 docker compose down -v。

## 恢复步骤

1. 选择 MySQL 格式的备份归档（新版本文件名以 zhixu-backup- 开头），先验证 SHA256：

       cd /root/zhixu-ai/data/backups/daily
       sha256sum -c zhixu-backup-YYYYMMDDTHHMMSSZ.tar.gz.sha256

2. 创建当前状态的额外备份，然后停止应用写入：

       cd /root/zhixu-ai
       sudo /usr/local/sbin/zhixu-backup
       docker compose stop zhixu-web

3. 将归档解压到受限临时目录并确认内容：

       mkdir -m 700 -p /root/zhixu-restore-check
       tar -tzf /root/zhixu-ai/data/backups/daily/zhixu-backup-YYYYMMDDTHHMMSSZ.tar.gz
       tar -xzf /root/zhixu-ai/data/backups/daily/zhixu-backup-YYYYMMDDTHHMMSSZ.tar.gz -C /root/zhixu-restore-check

   归档中应包含一个 .sql.gz 数据库导出，以及 .env、VERSION、data/instance、data/media、static/updates、static/downloads。不要覆盖当前 .env，除非已确认其中 MySQL 用户密码与现有 MySQL 数据卷一致。

4. 确认 MySQL 处于 healthy：

       docker compose up -d zhixu-mysql
       docker compose ps zhixu-mysql

5. 找到解压目录内的 SQL 压缩文件，并先验证：

       find /root/zhixu-restore-check -type f -name '*.sql.gz' -print
       gzip -t /root/zhixu-restore-check/数据库导出文件.sql.gz

6. 导入前再次确认应用已停止。mysqldump 由本项目生成时包含 DROP TABLE 语句，导入会替换同名业务表：

       docker exec zhixu-mysql sh -c 'umask 077; printf "[client]\nuser=%s\npassword=%s\nhost=127.0.0.1\n" "root" "$MYSQL_ROOT_PASSWORD" > /tmp/zhixu-restore.cnf; chmod 600 /tmp/zhixu-restore.cnf'
       gzip -dc /root/zhixu-restore-check/数据库导出文件.sql.gz | docker exec -i zhixu-mysql sh -c 'mysql --defaults-extra-file=/tmp/zhixu-restore.cnf "$MYSQL_DATABASE"; status=$?; rm -f /tmp/zhixu-restore.cnf; exit $status'

7. 将归档中的 data/instance、data/media、static/updates 和 static/downloads 恢复到项目目录。不要覆盖当前 .env，除非确认数据库凭据匹配：

       cd /root/zhixu-restore-check
       cp -a data/instance/. /root/zhixu-ai/data/instance/
       cp -a data/media/. /root/zhixu-ai/data/media/
       cp -a static/updates/. /root/zhixu-ai/static/updates/
       cp -a static/downloads/. /root/zhixu-ai/static/downloads/

8. 启动并验证：

       cd /root/zhixu-ai
       docker compose up -d --no-deps zhixu-web
       docker compose ps
       curl -fsS http://127.0.0.1:5101/healthz
       docker compose logs --tail=150 zhixu-web

   /healthz 应返回 database.engine=mysql，并显示 MySQL 8 版本。登录后抽查班级、学生、积分流水、评价、阅卷记录、附件和客户端下载。

## 旧版 SQLite 归档说明

V0.9.0 以前的备份可能包含 SQLite 文件，不是本手册所述的 MySQL SQL dump，不能直接导入 MySQL。旧版 SQLite 文件只通过 tools/migrate_legacy_sqlite_to_mysql.py 做一次性迁移。迁移程序会在目标 MySQL 已有业务记录且没有迁移标记时拒绝继续，避免覆盖数据。

完成迁移并验证 MySQL 备份可恢复后，才考虑将旧 SQLite 文件移出在线实例；不要在迁移前删除。

## 恢复演练

首次生产自动部署前，应在隔离 VPS 或独立目录完成一次 MySQL、媒体和配置恢复演练。仅有备份文件及 SHA256 不代表已经验证可恢复。
