#!/usr/bin/env python3
"""装好 / 升级完以后显示「网站 + 管理员账号」；忘了密码就重置。

    python3 tools/access_info.py [--url https://lq.aikstar.com]      显示管理员账号（第一次装的初始密码也显示）
    python3 tools/access_info.py --reset [用户名]                     给这个账号（不写 = 第一个管理员）换一个新随机密码并解锁
"""
import argparse
import os
import secrets
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('LQ_NO_JOBS', '1')
os.environ.setdefault('LQ_SKIP_ADMIN', '1')

import lq_app as A                                           # noqa: E402
from werkzeug.security import generate_password_hash         # noqa: E402

PW_FILE = os.path.join(A.INSTANCE, '初始管理员密码.txt')


def _admins():
    q = A.User.query.filter(A.User.role == 'admin').order_by(A.User.id)
    return [u for u in q.all() if not u.login_disabled and u.is_active_employee is not False]


def _init_pw():
    try:
        with open(PW_FILE, encoding='utf-8') as f:
            for ln in f:
                if ln.startswith('密码 '):
                    return ln[3:].strip()
    except OSError:
        pass
    return None


def show(url):
    ads = _admins()
    init = _init_pw()
    print('网站地址：%s/login' % url.rstrip('/'))
    if not ads:
        print('管理员账号：（没有可用的管理员）→ 执行：bash deploy.sh --reset-pw  会建一个 admin 并给出密码')
        return
    for u in ads:
        pw = init if (init and u.username == 'admin' and A.check_password_hash(u.password_hash, init)) else None
        print('管理员账号：%-14s 密码：%s' % (u.username, pw if pw else '（沿用原来的密码%s）' % ('，从 CRM 搬过来的就是 CRM 里的密码' if u.crm_uid else '')))
    if not init:
        print('忘了密码：bash deploy.sh --reset-pw%s   （换一个新密码并显示出来）' % ('' if len(ads) == 1 else '=用户名'))
    else:
        print('（初始密码：登录后在「个人中心」改掉；改掉以后这里就不再显示）')


def reset(name):
    if name:
        u = A.User.query.filter_by(username=name).first()
        if u is None:
            raise SystemExit('没有账号「%s」。现有管理员：%s' % (name, '、'.join(x.username for x in _admins()) or '无'))
    else:
        ads = _admins()
        u = ads[0] if ads else None
        if u is None:                                       # 一个管理员都没有：建一个
            u = A.User.query.filter_by(username='admin').first() or A.User(username='admin', display_name='管理员')
            u.role = 'admin'
            A.db.session.add(u)
    pw = secrets.token_urlsafe(9)
    u.password_hash = generate_password_hash(pw)
    u.login_disabled, u.login_fail_count, u.locked_until = False, 0, None
    u.is_active_employee = True
    u.login_totp_secret = None                              # 二次验证也清掉，免得换了手机进不来
    A.db.session.commit()
    if u.username == 'admin':
        with open(PW_FILE, 'w', encoding='utf-8') as fh:
            fh.write('账号 admin\n密码 %s\n（登录后在「个人中心」改掉，并删除本文件）\n' % pw)
    print('已重置：账号 %s  新密码 %s（登录后在「个人中心」改掉）' % (u.username, pw))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', default=os.environ.get('LQ_PUBLIC_URL') or 'https://lq.aikstar.com')
    ap.add_argument('--reset', nargs='?', const='', default=None)
    a = ap.parse_args()
    with A.app.app_context():
        if a.reset is not None:
            reset(a.reset.strip())
        else:
            show(a.url)


if __name__ == '__main__':
    main()
