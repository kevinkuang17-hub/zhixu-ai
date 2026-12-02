"""Read-only operational diagnostics; never expose secrets, filenames or user data."""
import glob
import os
import shutil
from datetime import datetime, timezone
from sqlalchemy import text


def _latest_backup(backup_dir):
    files = glob.glob(os.path.join(backup_dir, "zhixu-backup-*.tar.gz"))
    files = [p for p in files if os.path.isfile(p)]
    return max(files, key=os.path.getmtime) if files else None


def collect_health(A, db, clients):
    checks = []

    def add(label, state, detail, advice=''):
        checks.append(dict(label=label, state=state, detail=detail, advice=advice))

    try:
        if db.engine.dialect.name != 'mysql':
            raise RuntimeError('non-MySQL database backend')
        db_version = str(db.session.execute(text('SELECT VERSION()')).scalar() or '')
        if 'mariadb' in db_version.lower() or not db_version.startswith('8.'):
            raise RuntimeError('MySQL 8 is required')
        add('数据库引擎', 'ok', f'MySQL 8 · {db_version}')
        add('数据库连接', 'ok', 'MySQL 只读连接检查通过')
    except Exception:
        db.session.rollback()
        add('数据库引擎', 'error', '未连接到受支持的 MySQL 8', '检查 MYSQL_HOST、MYSQL_DATABASE、MYSQL_USER、MySQL 容器健康状态和应用日志。')

    try:
        with db.engine.connect() as conn:
            max_connections = int(conn.execute(text('SELECT @@GLOBAL.max_connections')).scalar() or 0)
            status_row = conn.execute(text("SHOW GLOBAL STATUS LIKE 'Threads_connected'")).first()
            connected = int(status_row[1]) if status_row else 0
        ratio = round(100 * connected / max_connections, 1) if max_connections else 0
        add('MySQL 连接使用率', 'warn' if ratio >= 80 else 'ok',
            f'{connected}/{max_connections} 个连接（{ratio}%）',
            '接近 80% 时检查连接池、后台任务并评估 max_connections。')
    except Exception:
        db.session.rollback()
        add('MySQL 连接使用率', 'unknown', '无法读取 MySQL 全局连接状态',
            '检查当前数据库账号对状态变量的读取权限。')

    try:
        pool = db.engine.pool
        pool_size = int(pool.size()) if hasattr(pool, 'size') else 0
        checked_out = int(pool.checkedout()) if hasattr(pool, 'checkedout') else 0
        overflow = int(pool.overflow()) if hasattr(pool, 'overflow') else 0
        state = 'warn' if pool_size and checked_out >= pool_size else 'ok'
        add('应用数据库连接池', state,
            f'池容量 {pool_size} · 使用中 {checked_out} · 溢出 {overflow}',
            '持续接近池容量时检查慢查询、请求并发和后台任务。')
    except Exception:
        add('应用数据库连接池', 'unknown', '连接池状态暂不可用')

    try:
        usage = shutil.disk_usage(os.path.join(A.BASE_DIR, 'static'))
        percent = round(100 * usage.used / usage.total, 1)
        add('容器可见磁盘', 'warn' if percent >= 85 else 'ok',
            f'已使用 {percent}%', '超过 85% 时检查存储容量和备份保留策略。')
    except OSError:
        add('容器可见磁盘', 'unknown', '无法读取')

    public_url = os.environ.get('LQ_PUBLIC_URL', '')
    add('公开地址配置', 'ok' if public_url.startswith('https://') else 'warn',
        '已配置 HTTPS' if public_url.startswith('https://') else '未配置 HTTPS 地址',
        '此项仅检查配置，不代表外部证书已验证。')

    cookie_secure = bool(A.app.config.get('SESSION_COOKIE_SECURE'))
    add('会话 Cookie Secure', 'ok' if cookie_secure else 'warn',
        '已启用 Secure 属性' if cookie_secure else 'Secure 属性未启用',
        'HTTPS 生产环境应启用 Secure Cookie。')
    cookie_httponly = bool(A.app.config.get('SESSION_COOKIE_HTTPONLY'))
    add('会话 Cookie HttpOnly', 'ok' if cookie_httponly else 'warn',
        '已启用 HttpOnly' if cookie_httponly else 'HttpOnly 未启用',
        '生产环境应阻止前端脚本读取会话 Cookie。')
    same_site = str(A.app.config.get('SESSION_COOKIE_SAMESITE') or '').lower()
    add('会话 Cookie SameSite', 'ok' if same_site in ('lax', 'strict') else 'warn',
        'SameSite 策略已设置' if same_site in ('lax', 'strict') else 'SameSite 策略未设置为 Lax/Strict',
        '建议生产环境使用 Lax 或 Strict，并验证第三方登录流程。')
    csrf_on = bool(A.app.config.get('ZHIXU_CSRF_ENABLED'))
    add('CSRF 防护', 'ok' if csrf_on else 'error',
        '已启用会话 CSRF 校验' if csrf_on else '未检测到 CSRF 防护',
        '所有基于 Cookie 的写请求都应校验 CSRF Token。')

    secret = A.app.config.get('SECRET_KEY') or ''
    add('会话密钥长度', 'ok' if len(secret) >= 32 else 'warn',
        '长度达到最低检查标准' if len(secret) >= 32 else '长度不足或未设置',
        '长度检查不代表密钥随机性；不要在日志输出密钥。')

    brand_token = bool((os.environ.get('ZHIXU_GITHUB_TOKEN') or '').strip())
    add('品牌自动同步', 'ok' if brand_token else 'warn',
        '已配置仓库同步凭据' if brand_token else '未配置仓库同步凭据',
        '未配置时网站品牌可即时更新，但 Chrome 插件名称不会自动重建。')

    for kind, label in [('windows', 'Windows 发布'), ('chrome', 'Chrome 发布')]:
        item = clients.get(kind)
        add(label, 'ok' if item else 'unknown',
            ('已登记版本 ' + item['version']) if item else '未检测到自动发布清单',
            '文件存在不代表数字签名或安装测试通过。')

    release_root = os.path.join(A.BASE_DIR, 'static', 'updates')
    release_manifest = os.path.join(release_root, 'release.json')
    if os.path.isfile(release_manifest):
        try:
            from tools.release_manifest import verify
            verify(release_root)
            add('发布文件完整性', 'ok', '发布清单、版本、文件大小及 SHA256/SHA512 校验通过')
        except Exception:
            add('发布文件完整性', 'error', '发布清单与实际文件不一致或校验失败',
                '暂停客户端更新发布，重新构建并核对 release.json 与安装包。')
    else:
        add('发布文件完整性', 'unknown', '尚无发布清单',
            '首次自动发布完成后会生成并验证 release.json。')

    backup_dir = os.environ.get('ZHIXU_BACKUP_DIR', '/data/backups/daily')
    try:
        latest = _latest_backup(backup_dir)
        if latest:
            age_hours = round((datetime.now(timezone.utc).timestamp() - os.path.getmtime(latest)) / 3600, 1)
            add('每日备份新鲜度', 'ok' if age_hours <= 36 else 'warn',
                f'最近备份约 {age_hours} 小时前',
                '超过 36 小时请检查 systemd timer 和备份任务日志。')
        else:
            add('每日备份新鲜度', 'warn', '未发现每日自动备份文件',
                '执行 /usr/local/sbin/zhixu-backup 并检查 zhixu-backup.timer。')
    except OSError:
        add('每日备份新鲜度', 'unknown', '无法读取备份目录',
            '检查 /data/backups 挂载和目录权限。')

    add('备份恢复演练', 'unknown', '当前没有自动记录的恢复演练证据',
        '在隔离环境执行一次数据库、媒体和配置恢复演练。')

    return dict(checked_at=datetime.now(timezone.utc).isoformat(), checks=checks,
                counts={state: sum(x['state'] == state for x in checks)
                        for state in ('ok', 'warn', 'error', 'unknown')})
