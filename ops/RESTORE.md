# 知序 AI 备份与恢复操作手册

## 自动备份

VPS 初始化后会安装 systemd timer，每天约 03:30（服务器本地时间）执行一次：
- SQLite 使用 sqlite3 backup API 创建一致性快照并运行 integrity_check；
- 归档数据库快照、.env、实例附属文件、媒体、客户端更新和下载文件；
- 生成 SHA256 校验文件；
- 保留最近 14 天的每日备份。

查看任务：

    systemctl status zhixu-backup.timer
    systemctl list-timers zhixu-backup.timer
    journalctl -u zhixu-backup.service -n 100 --no-pager

手动备份：

    sudo /usr/local/sbin/zhixu-backup

## 恢复前注意

恢复会覆盖当前数据库、媒体和配置。必须先暂停写入并额外备份当前状态。不要把备份发给第三方；其中可能包含儿童资料、账号信息和密钥。

## 恢复步骤

1. 选择一份已校验的备份文件：

       cd /root/zhixu-ai/data/backups/daily
       sha256sum -c zhixu-backup-YYYYMMDDTHHMMSSZ.tar.gz.sha256

2. 先将当前实例备份到独立位置，然后停止应用：

       cd /root/zhixu-ai
       sudo /usr/local/sbin/zhixu-backup
       docker compose stop zhixu-web

3. 将选定归档解压到隔离临时目录并检查内容：

       mkdir -p /root/zhixu-restore-check
       tar -tzf /root/zhixu-ai/data/backups/daily/zhixu-backup-YYYYMMDDTHHMMSSZ.tar.gz
       tar -xzf /root/zhixu-ai/data/backups/daily/zhixu-backup-YYYYMMDDTHHMMSSZ.tar.gz -C /root/zhixu-restore-check

4. 先核对 .env、VERSION、数据库快照和媒体目录。数据库快照位于 data/backups/daily/.zhixu-db-*.sqlite3.tmp。将它复制为 data/instance/zhixu-ai.db；再恢复 data/instance 的附属文件、data/media、static/updates 和 static/downloads。不要覆盖错误实例的 .env。

5. 启动并验证：

       docker compose up -d
       docker compose ps
       docker compose logs --tail=150 zhixu-web
       curl -fsS http://127.0.0.1:5101/healthz

6. 登录网站，检查班级、学生、作业附件、积分流水、兑换记录和客户端下载。确认无误后再恢复正常使用。

## 恢复演练

首次生产自动部署前，应在隔离 VPS 或独立目录完成一次恢复演练。仅有备份文件和 SHA256 不代表已经验证可恢复。
