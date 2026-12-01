"""Read-only operational diagnostics; never expose secrets, filenames or user data."""
import os
import shutil
from datetime import datetime, timezone
from sqlalchemy import text


def collect_health(A, db, clients):
    checks = []

    def add(label, state, detail, advice=''):
        checks.append(dict(label=label, state=state, detail=detail, advice=advice))

    try:
        db.session.execute(text('SELECT 1'))
        add('数据库', 'ok', '只读连接检查通过')
    except Exception:
        db.session.rollback()
        add('数据库', 'error', '连接检查失败', '检查应用日志及数据库服务。')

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
    add('会话 Cookie', 'ok' if cookie_secure else 'warn',
        '已启用 Secure 属性' if cookie_secure else 'Secure 属性未启用',
        'HTTPS 生产环境应启用 Secure Cookie。')
    secret = A.app.config.get('SECRET_KEY') or ''
    add('会话密钥长度', 'ok' if len(secret) >= 32 else 'warn',
        '长度达到最低检查标准' if len(secret) >= 32 else '长度不足或未设置',
        '长度检查不代表密钥随机性；不要在日志输出密钥。')
    for kind, label in [('windows', 'Windows 发布'), ('chrome', 'Chrome 发布')]:
        item = clients.get(kind)
        add(label, 'ok' if item else 'unknown',
            ('已登记版本 ' + item['version']) if item else '未检测到自动发布清单',
            '文件存在不代表数字签名或安装测试通过。')
    add('备份恢复', 'unknown', '尚无恢复演练证据', '上线自动升级前完成隔离环境恢复测试。')
    return dict(checked_at=datetime.now(timezone.utc).isoformat(), checks=checks,
                counts={state: sum(x['state'] == state for x in checks)
                        for state in ('ok', 'warn', 'error', 'unknown')})
