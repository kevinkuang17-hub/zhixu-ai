"""家庭答题（独立系统）· 主程序：Flask 应用、数据库、登录、设置、审计、和 CRM 的签名对接。

★ 2026-10-26 从 CRM 拆出（lq.aikstar.cn）。本文件分两段：
  ① 手写：应用 / 账号 / 设置 / 审计 / CRM 回调（提醒、微信推送、小程序通知、远程开机）
  ② 「从 CRM app.py 抽出」：家庭答题用到的 CRM 通用函数（AI 调用与记账、节假日、加解密……），拆分工具按依赖自动抽出，之后就是本系统自己的代码。
家庭答题全部业务都在这一个文件里（和在 CRM 里时一样是一个模块：回归 / 打补丁 / 后台任务看到的是同一份全局变量）。
"""
import base64
import calendar  # noqa: F401
import concurrent.futures as _futures  # noqa: F401
import hashlib
import hmac
import io
import json
import logging
import logging as _swlog
import math as _math  # noqa: F401
import mimetypes  # noqa: F401
import os
import re
import secrets
import shutil  # noqa: F401
import string  # noqa: F401
import subprocess  # noqa: F401
import sys
import tempfile  # noqa: F401
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid  # noqa: F401
import zipfile  # noqa: F401
import zoneinfo
from datetime import date, datetime, timedelta

from flask import (Flask, Response, abort, flash, g, has_app_context, has_request_context, jsonify, make_response, redirect,
                   render_template, render_template_string, request, send_file, send_from_directory, session, stream_with_context,
                   url_for)
from flask_login import LoginManager, current_user, login_required, login_user, logout_user  # noqa: F401
from markupsafe import Markup  # noqa: F401
from sqlalchemy import func  # noqa: F401
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash  # noqa: F401
from werkzeug.utils import secure_filename  # noqa: F401
from itsdangerous import BadSignature, URLSafeTimedSerializer

from lq_models import *  # noqa: F401,F403
from lq_models import db, set_local_now_provider, User, Setting, AuditLog, LqNotice

VERSION = (open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'VERSION'), encoding='utf-8').readline().strip()
           if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'VERSION')) else 'dev')
_HERE = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = _HERE
INSTANCE = os.environ.get('LQ_INSTANCE') or os.path.join(_HERE, 'instance')
os.makedirs(INSTANCE, exist_ok=True)

if os.environ.get('LQ_MEDIA_DIR') and not os.environ.get('OT_LQ_MEDIA_DIR'):
    os.environ['OT_LQ_MEDIA_DIR'] = os.environ['LQ_MEDIA_DIR']      # 课本 / 视频 / 照片目录（部署时挂原 CRM 的 lq_media 目录，不用复制）
if os.environ.get('LQ_NO_JOBS') == '1':
    os.environ.setdefault('ORDER_TRACKER_NO_BG', '1')

app = Flask(__name__, instance_path=INSTANCE, template_folder=os.path.join(_HERE, 'templates'), static_folder=None)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)


@app.route('/static/<path:filename>', endpoint='static')
def _static(filename):
    import lq_std
    for d in lq_std.static_dirs():
        if os.path.isfile(os.path.join(d, filename)):
            return send_from_directory(d, filename, max_age=86400 * 7)
    abort(404)


def _secret_key():
    k = os.environ.get('LQ_SECRET_KEY')
    if k:
        return k
    p = os.path.join(INSTANCE, '.secret_key')
    if not os.path.exists(p):
        with open(p, 'w') as fh:
            fh.write(secrets.token_urlsafe(48))
    return open(p).read().strip()


app.secret_key = _secret_key()
_LEGACY_SECRET = app.secret_key
def _mysql_database_url():
    """Build the runtime MySQL URL without interpolating credentials into a URL string."""
    if os.environ.get('LQ_DB_URI', '').strip():
        raise RuntimeError('请移除 LQ_DB_URI，使用 MYSQL_* 环境变量配置 MySQL。')
    required = ('MYSQL_USER', 'MYSQL_PASSWORD', 'MYSQL_DATABASE')
    missing = [key for key in required if not os.environ.get(key)]
    if missing:
        raise RuntimeError('缺少 MySQL 环境变量：' + ', '.join(missing))
    return URL.create(
        'mysql+pymysql',
        username=os.environ['MYSQL_USER'],
        password=os.environ['MYSQL_PASSWORD'],
        host=os.environ.get('MYSQL_HOST', 'zhixu-mysql'),
        port=int(os.environ.get('MYSQL_PORT', '3306')),
        database=os.environ['MYSQL_DATABASE'],
        query={'charset': 'utf8mb4'},
    )


app.config.update(
    SQLALCHEMY_DATABASE_URI=_mysql_database_url(),
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    SQLALCHEMY_ENGINE_OPTIONS={'pool_pre_ping': True, 'pool_recycle': 1800, 'pool_size': 10, 'max_overflow': 40, 'pool_timeout': 30, 'isolation_level': 'READ COMMITTED'},
    SESSION_COOKIE_NAME='lq_s',
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=os.environ.get('LQ_COOKIE_SECURE', '0') == '1',
    PERMANENT_SESSION_LIFETIME=timedelta(days=7),
    MAX_CONTENT_LENGTH=int(os.environ.get('LQ_MAX_UPLOAD_MB', '800')) * 1024 * 1024,
    JSON_AS_ASCII=False,
)
app.json.ensure_ascii = False

db.init_app(app)
logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
log = logging.getLogger('lq')

login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = '请先登录'


@login_manager.user_loader
def _load_user(uid):
    try:
        u = db.session.get(User, int(uid))
    except (TypeError, ValueError):
        return None
    return u if (u is not None and u.is_active) else None


_SWALLOW_LOG = _swlog.getLogger('lq.swallow')


def _swallow():
    try:
        _SWALLOW_LOG.debug('吞掉的异常', exc_info=True)
    except Exception:                                          # noqa: BLE001
        pass


# ═══════ 设置（本系统自己的 setting 表；按请求缓存整张表）═══════
def _settings_cache():
    if not has_request_context():
        return None
    c = getattr(g, '_settings_cache', None)
    if c is None:
        c = g._settings_cache = {r.key: r.value for r in Setting.query.all()}
    return c


@app.before_request
def _reset_settings_cache():
    g._settings_cache = None


@app.before_request
def _device_token_auto_auth():
    """已配对的学习电脑免密直达授权应用：凭有效 device_token 自动建立受限学习会话，不再弹窗要账号密码，且严格禁止访问家长/管理员后台。"""
    p = request.path or ''
    if p.startswith('/static/') or p == '/favicon.ico':
        return None
    # 若当前是已配对孩子电脑的受限免密会话，禁止越权访问系统后台与家长远程管控页
    if session.get('zx_device_child_mode'):
        if (p == '/users' or p.startswith('/users/') or p.startswith('/admin')
                or p.startswith('/lockquiz/remote') or p.startswith('/lockquiz/device/')):
            return redirect(url_for('desktop_bound_space'))
        return None
    if current_user.is_authenticated:
        return None
    raw_tok = (request.args.get('device_token') or request.headers.get('X-Device-Key') or request.cookies.get('zhixu_dev_token') or '').strip()
    if not raw_tok:
        return None
    # 仅允许孩子学习空间与创意/打卡应用免密进入，绝不放行管理后台
    blocked_prefixes = ('/users', '/admin', '/lockquiz/remote', '/lockquiz/device/', '/login', '/logout')
    if any(p == bp or p.startswith(bp) for bp in blocked_prefixes):
        return None
    allowed_prefixes = ('/desktop/bound', '/zhixu/', '/lockquiz', '/lqf/', '/api/zhixu/', '/api/lockquiz/')
    if not any(p == ap or p.startswith(ap) for ap in allowed_prefixes):
        return None
    try:
        dev = _auth_device_key(raw_tok)
        if dev and dev.owner_id:
            owner = db.session.get(User, int(dev.owner_id))
            if owner:
                login_user(owner, remember=False)
                session['zx_device_child_mode'] = int(dev.id)
                g._zx_set_dev_cookie = raw_tok
    except Exception:
        pass
    return None


@app.after_request
def _device_token_persist_cookie(resp):
    tok = getattr(g, '_zx_set_dev_cookie', None)
    if tok:
        try:
            resp.set_cookie('zhixu_dev_token', tok, httponly=False, samesite='Lax', max_age=86400 * 30)
        except Exception:
            pass
    return resp


def get_setting(key, default=None):
    c = _settings_cache()
    if c is not None:
        return c.get(key, default)
    s = Setting.query.filter_by(key=key).first()
    return s.value if s else default


def set_setting(key, value):
    s = Setting.query.filter_by(key=key).first()
    if not s:
        s = Setting(key=key)
        db.session.add(s)
    s.value = value
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        s2 = Setting.query.filter_by(key=key).first()
        if s2 is None:
            raise
        s2.value = value
        db.session.commit()
    c = _settings_cache()
    if c is not None:
        c[key] = value


def setting_json_update(key, fn, default=None):
    import copy as _cp
    for _try in range(3):
        try:
            q = Setting.query.filter_by(key=key).populate_existing()
            if db.engine.dialect.name == 'mysql':
                q = q.with_for_update()
            s = q.first()
            try:
                cur = json.loads(s.value) if (s is not None and s.value) else None
            except ValueError:
                cur = None
            if cur is None:
                cur = _cp.deepcopy(default) if default is not None else {}
            res = fn(cur)
            new = cur if res is None else res
            val = json.dumps(new, ensure_ascii=False)
            if s is None:
                s = Setting(key=key)
                db.session.add(s)
            s.value = val
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            continue
        c = _settings_cache()
        if c is not None:
            c[key] = val
        return new
    raise RuntimeError('setting_json_update 写不进去：%s' % key)


def get_local_now():
    tz_name = get_setting('system_timezone', 'Asia/Shanghai') or 'Asia/Shanghai'
    try:
        return datetime.now(zoneinfo.ZoneInfo(tz_name)).replace(tzinfo=None)
    except Exception:                                          # noqa: BLE001
        return datetime.now()


def _local_now_safe():
    try:
        if has_app_context():
            return get_local_now()
    except Exception:                                          # noqa: BLE001
        pass
    return datetime.now(zoneinfo.ZoneInfo(os.environ.get('APP_TZ', 'Asia/Shanghai'))).replace(tzinfo=None)


set_local_now_provider(_local_now_safe)


def get_client_ip():
    if not has_request_context():
        return ''
    xff = [x.strip() for x in request.headers.get('X-Forwarded-For', '').split(',') if x.strip()]
    return (xff[0] if xff else None) or request.remote_addr or 'unknown'


def audit(action, module, target='', detail='', user=None):
    try:
        u = user or (current_user if (has_request_context() and current_user.is_authenticated) else None)
        db.session.add(AuditLog(user_id=u.id if u else None, username=u.username if u else 'system', action=action, module=module,
                                target=(target or '')[:200], detail=detail, ip=get_client_ip()))
        db.session.commit()
    except Exception:                                          # noqa: BLE001
        _swallow()


def _license_ok(code=None):
    """独立系统没有租户授权：家庭答题 / 家庭打卡一律可用。"""
    return True


def t(s, *a, **k):
    return s


# ═══════ 和 CRM 的签名对接（服务器之间）═══════
# CRM → 本系统：/api/crm/*（一键进入票据、小程序家长端、账号同步）；本系统 → CRM：提醒中心、微信推送、小程序通知、路由器远程开机。
# 签名：HMAC-SHA256(密钥, 时间戳\nnonce\n请求体)，表头 X-Lq-Ts / X-Lq-Nonce / X-Lq-Sign；5 分钟内有效、nonce 不许重复。
class LqCrmError(Exception):
    def __init__(self, msg):
        super().__init__(msg)
        self.msg = msg


def crm_link():
    """(CRM 地址, 密钥)。部署时 deploy.sh 写进环境变量；也可以在「系统设置」里改。"""
    base = (get_setting('crm_base', '') or os.environ.get('LQ_CRM_BASE', '') or '').rstrip('/')
    if get_setting('lq_crm_mode', '') == 'login':                # 和 CRM 只留一键登录（tools/prune_keep.py 设）：不再回调 CRM
        base = ''
    key = get_setting('crm_key', '') or os.environ.get('LQ_CRM_KEY', '') or ''
    return base, key


def lq_sign(key, ts, nonce, body):
    return hmac.new(key.encode(), ('%s\n%s\n' % (ts, nonce)).encode() + (body or b''), hashlib.sha256).hexdigest()


_NONCES = {}


def lq_verify(req, key):
    """校验 CRM 发来的签名请求。返回 (ok, 错误说明)。"""
    if not key:
        return False, '本系统还没设 CRM 对接密钥'
    ts, nonce, sig = req.headers.get('X-Lq-Ts', ''), req.headers.get('X-Lq-Nonce', ''), req.headers.get('X-Lq-Sign', '')
    try:
        if abs(time.time() - int(ts)) > 300:
            return False, '时间戳过期（两台服务器时间差太多？）'
    except ValueError:
        return False, '缺时间戳'
    if not nonce or nonce in _NONCES:
        return False, 'nonce 重复'
    if not hmac.compare_digest(lq_sign(key, ts, nonce, req.get_data() or b''), sig):
        return False, '签名不对（两边密钥不一致）'
    now = time.time()
    _NONCES[nonce] = now
    if len(_NONCES) > 5000:
        for k2, v2 in list(_NONCES.items()):
            if now - v2 > 600:
                _NONCES.pop(k2, None)
    return True, ''


CRM_HTTP = None                                                 # 回归里换成假的：fn(url, body_bytes, headers, timeout) -> (状态码, 响应体 bytes)


def crm_call(op, payload=None, timeout=20):
    """调 CRM 的 /api/lqsys/<op>（签名）。CRM 没对接 / 连不上抛 LqCrmError。"""
    base, key = crm_link()
    if not base or not key:
        raise LqCrmError('还没和 CRM 对接（系统设置 → CRM 对接）')
    body = json.dumps(payload or {}, ensure_ascii=False).encode()
    ts, nonce = str(int(time.time())), secrets.token_hex(8)
    hd = {'Content-Type': 'application/json', 'X-Lq-Ts': ts, 'X-Lq-Nonce': nonce, 'X-Lq-Sign': lq_sign(key, ts, nonce, body)}
    url = base + '/api/lqsys/' + op
    try:
        if CRM_HTTP is not None:
            st, raw = CRM_HTTP(url, body, hd, timeout)
        else:
            rq = urllib.request.Request(url, data=body, headers=hd, method='POST')
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(rq, timeout=timeout) as r:
                st, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        st, raw = e.code, e.read()
    except Exception as e:                                     # noqa: BLE001
        raise LqCrmError('连不上 CRM（%s）：%s' % (base, getattr(e, 'reason', e)))
    try:
        d = json.loads((raw or b'{}').decode('utf-8', 'replace'))
    except ValueError:
        d = {}
    if st != 200 or not d.get('ok', False):
        raise LqCrmError(d.get('error') or ('CRM 返回 HTTP %s' % st))
    return d


def _crm_uid(owner_id):
    u = db.session.get(User, owner_id) if owner_id else None
    return (u.crm_uid if u is not None else None) or None


def _crm_async(op, payload):
    """提醒 / 推送这类「发出去就行」的：后台线程发，失败只记日志，不拖慢页面。回归里同步执行。"""
    def _go():
        try:
            crm_call(op, payload)
        except Exception as e:                                 # noqa: BLE001
            log.info('[CRM 回调] %s 没送达：%s', op, getattr(e, 'msg', e))
    if app.config.get('TESTING') or CRM_HTTP is not None:
        _go()
    else:
        threading.Thread(target=_go, daemon=True).start()


def push_user(owner_id, title, text, ev='digest'):
    """推给家长（CRM 那边绑定的企业微信 / Telegram / 小程序……）。"""
    cu = _crm_uid(owner_id)
    if cu:
        _crm_async('push', {'crm_uid': cu, 'title': title, 'text': text, 'ev': ev})


Reminder = LqNotice                                             # 老代码 / 用例里叫 Reminder（CRM 提醒中心），独立系统里就是本系统的家长提醒


def _lq_notice_add(owner_id, title, detail='', target_type=None, target_id=None, category='家庭答题', source='lockquiz'):
    try:
        db.session.add(LqNotice(owner_id=owner_id, title=(title or '')[:200], detail=(detail or '')[:4000], due_date=get_local_now().date(),
                                target_type=target_type, target_id=target_id, category=category or '家庭答题', source=source or 'lockquiz'))
    except Exception:                                          # noqa: BLE001
        _swallow()
    cu = _crm_uid(owner_id)
    if cu:
        _crm_async('remind', {'crm_uid': cu, 'title': (title or '')[:200], 'detail': (detail or '')[:1500], 'target_type': target_type or '',
                              'target_id': target_id or 0, 'link': _lq_link_for(target_type, target_id)})


def _lq_link_for(target_type, target_id):
    try:
        base = (get_setting('lq_public_url', '') or '').rstrip('/')
        if target_type == 'lq_face':
            return base + '/lockquiz/review?show=todo&rec=%s' % target_id
        if target_type == 'lq_exam':
            return base + '/lockquiz/exams'
        return base + '/lockquiz'
    except Exception:                                          # noqa: BLE001
        return ''


def _smart_rem_add(owner_id, title, detail='', category='其他', target_type=None, target_id=None, source=None):
    _lq_notice_add(owner_id, title, detail, target_type, target_id, category=category, source=source or 'lockquiz')


def _lq_notice_done(target_type, target_id, by_id=None):
    for n in LqNotice.query.filter_by(target_type=target_type, target_id=target_id, status='待办').all():
        n.status, n.done_at, n.done_by_id = '已完成', get_local_now(), by_id
    _crm_async('remind_done', {'target_type': target_type, 'target_id': target_id})


def _pet_mp_notice_crm(owner_id, title, detail='', link=''):
    cu = _crm_uid(owner_id)
    if not cu:
        return False
    _crm_async('mp_notice', {'crm_uid': cu, 'title': title, 'detail': detail or '', 'link': link or ''})
    return True


# —— 远程开机：家里的路由器接在「路由器监控」里，由它发网络唤醒包（经 CRM 转过去）——
def _nm_routers():
    return crm_call('nm/routers').get('routers') or []


def _nm_router(rid):
    r = next((x for x in _nm_routers() if x.get('id') == rid), None)
    if r is None:
        raise LqCrmError('没有这台路由器（或 CRM 上已删掉）')
    return r


def _nm_run(r):
    return r


class NM:
    @staticmethod
    def dhcp_leases(r):
        return crm_call('nm/leases', {'rid': r.get('id')}, timeout=60).get('leases') or []

    @staticmethod
    def wol_send(r, mac, iface='br-lan'):
        return crm_call('nm/wol', {'rid': r.get('id'), 'mac': mac, 'iface': iface}, timeout=60).get('msg') or '已发出'


# ═══════ 从 CRM app.py 抽出的通用函数（拆分工具按依赖自动抽出）═══════


# ← CRM app.py:34375
def _cn_schedule(year):
    """★ 2026-10-06「中国的调休补班日也要做进去，不然数据不准确」：国务院每年发的放假安排（holiday-cn 数据集，
    按国务院办公厅通知整理，每天标「放假 / 补班」）。返回 ({日期: 节名} 放假日, {日期: 节名} 补班日)；取不到返回 None。
    缓存 7 天（国务院一般 11 月底发下一年的安排，发布后几天内就能取到）。"""
    key = 'wb_cnsched:%d' % year
    try:
        c = json.loads(get_setting(key, '') or '{}')
    except ValueError:
        c = {}
    if c.get('days') is None or time.time() - float(c.get('t') or 0) > 7 * 86400:
        for url in ('https://raw.githubusercontent.com/NateScarlet/holiday-cn/master/%d.json' % year,
                    'https://cdn.jsdelivr.net/gh/NateScarlet/holiday-cn@master/%d.json' % year):
            try:
                import urllib.request as _urc
                js = json.loads(_urc.urlopen(_urc.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=10).read().decode() or '{}')
                c = {'days': [[x['date'], x.get('name', ''), bool(x.get('isOffDay'))] for x in js.get('days') or []], 't': time.time()}
                set_setting(key, json.dumps(c, ensure_ascii=False))
                break
            except Exception:                                 # noqa: BLE001
                continue
    if c.get('days') is None:
        return None
    off, work = {}, {}
    for d, n, is_off in c['days']:
        (off if is_off else work)[date.fromisoformat(d)] = n
    return off, work


# ← CRM app.py:59654
def ai_module_provider(module):
    """这个模块当前用的是哪家。三个模块各有自己的设置，没配就跟全局。

    ★ 2026-09-11 现场："装柜AI / AI智能体 / 数字员工 的剩余额度也要显示，
      用 deepseek 就接 deepseek，切到 openai 就按 openai"。
      所以余额必须**跟着各模块自己的供应商走**，不能统一查一家。
    """
    # 2026-09-14：备用（fallback）与轻量档也各一行 —— 现场"其余模型也要展示各模块的 AI 额度"
    _map = {'ds': 'ds_ai_provider', 'pack': 'pack_ai_provider', 'ai': 'ai_provider',
            'fallback': 'ai_fallback_provider', 'light': 'ai_light_provider',
            # ★ 2026-09-20：数字员工的**备用**也要能单独拉模型/测试 —— 加一个模块键，
            #   否则前端传 ds_fb 时后端认不得，会退回全局设置，测出来的不是备用那套。
            'ds_fb': 'ds_ai_fb_provider', 'pack_fb': 'pack_ai_fb_provider', 'lq': 'lq_ai_provider'}
    _k = _map.get(module, 'ai_provider')
    if module == 'lq':                            # 家庭答题·AI 改作业：要能看图，没配时默认阿里百炼（通义），不跟全局
        return (get_setting(_k, '') or '').strip() or 'qwen'
    return ((get_setting(_k, '') or '').strip()
            or (get_setting('ai_provider', '') or '').strip() or 'deepseek')


# ← CRM app.py:59674
def ai_module_key(module):
    """这个模块用的 Key（没单配就用全局的）。"""
    if module == 'lq':
        return _lq_ai_key_and_source()[0]
    # ★ 2026-09-20 现场修正：数字员工/装柜AI 的 Key 实际存的是 ds_ai_key / pack_ai_key
    #   （保存与真实调用都用这两个名字），这里原来写成了 ds_ai_api_key / pack_ai_api_key ——
    #   于是它们**单独配了 Key 也查不到自己的额度**，被当成"跟主模型同一把"错误合并。
    _map = {'ds': 'ds_ai_key', 'pack': 'pack_ai_key', 'ai': 'ai_api_key',
            'fallback': 'ai_fallback_api_key', 'light': 'ai_light_api_key',
            'ds_fb': 'ds_ai_fb_api_key', 'pack_fb': 'pack_ai_fb_api_key'}
    # ★ 2026-09-21：备用档没填自己的 Key 时，**实际调用**是先回落到本模块主模型那把，
    #   再回落全局（见 _ai_resolve_cfg：ds_fb → ds_ai_key → ai_api_key，pack_fb 同理）。
    #   这里原来直接跳到全局 —— 主模型填了专用 Key、备用没填时，额度卡按全局那把去查，
    #   **查错了一把**。改成与真实调用同一条回落链。
    _mid = {'ds_fb': 'ds_ai_key', 'pack_fb': 'pack_ai_key'}.get(module)
    return ((get_setting(_map.get(module, 'ai_api_key'), '') or '').strip()
            or ((get_setting(_mid, '') or '').strip() if _mid else '')
            or (get_setting('ai_api_key', '') or '').strip()
            or (get_setting('avatar_dashscope_key', '') or '').strip()
            or (get_setting('lq_ai_key', '') or '').strip()
            or (get_setting('dashscope_api_key', '') or '').strip())


# ★ 2026-09-21 现场："费用查询凭证 API 也需要对应分开，这样查询的数据才准确"。
#   原来只有一把全局 compat_balance_key，而 2026-09-21 早些时候它被扩到**所有厂商**——
#   于是主模型接 DeepSeek、备用接 OpenRouter 时，两边都拿同一把去查，必然查错一边。
#   额度是按 Key 算的，每档用的 Key 本就可能不同 → 余额查询凭证也要每档一份。


# ← CRM app.py:59698
AI_BALANCE_KEY_SETTINGS = {
    'ai': 'ai_balance_key', 'fallback': 'ai_fallback_balance_key',
    'light': 'ai_light_balance_key',
    'ds': 'ds_ai_balance_key', 'ds_fb': 'ds_ai_fb_balance_key',
    'pack': 'pack_ai_balance_key', 'pack_fb': 'pack_ai_fb_balance_key', 'lq': 'lq_ai_balance_key'}


# ← CRM app.py:59705
def ai_module_balance_key(module):
    """查这档余额时实际用哪把 Key：本档专用 → 全局通用 → 本档的模型调用 Key。

    ★ 顺序不能反：本档专用的最准（就是为这家平台配的）；全局那把是老用法，
      留着兼容已配好的系统；都没有才退回模型调用 Key（多数平台用它也能查）。
    """
    _own = AI_BALANCE_KEY_SETTINGS.get(module)
    return (((get_setting(_own, '') or '').strip() if _own else '')
            or (get_setting('compat_balance_key', '') or '').strip()
            or (ai_module_key(module) or '').strip())


# ═════════════════════ 报错提示「下一步」（全局） ═════════════════════
# ★ 2026-09-21 现场："系统报错提示窗报错时要告诉人下一步怎么做，而不是一句『请改为停用』就完，全局设置"。
#   盘过一遍：报错/警告类提示约 615 条，约一半只说"出了什么错"、没说"该怎么办"
#   （如「名称不能为空」「该部门已存在」「文件读取失败」）。逐条改既慢又必然漏，以后新写的也会漏，
#   所以在**弹窗这一处**统一补：
#     ① 报错里已经说了怎么办（请/先/联系/重新…）→ 不重复；
#     ② 认得出是哪类问题 → 给针对性的下一步（下表，按顺序匹配第一条）；
#     ③ 认不出 → 兜底：刷新重试，还不行就「复制报错」发给管理员。
#   需要精确指路（带「去处理」按钮）的地方，用 flash_next_step()。


# ← CRM app.py:59852
def _key_tail(v):
    """Key 只露尾巴 —— **全站一个口径**（额度卡与各 Key 输入框共用，尾号才对得上）。

    ≥20 字露 6 位、≥12 字露 4 位，更短的一位都不露（短到那种程度，露 6 位就等于露了大半把）。
    """
    v = (v or '').strip()
    if len(v) >= 20:
        return v[-6:]
    if len(v) >= 12:
        return v[-4:]
    return ''


# 某把 Key 没填时，**实际调用**会回落到谁（与 _ai_resolve_cfg / ai_module_key 同一条链）。
# ★ 这张表错了，页面上就会告诉人"在用 A"而实际在用 B —— 比不显示更糟；改回落逻辑时这里要一起改。


# ← CRM app.py:59916
def ai_module_base_url(module):
    """这个模块配的接口地址 Base URL（没单配就回落全局）。用于按地址自动判定聚合平台背后是哪家。"""
    if module == 'lq':
        return (get_setting('lq_ai_base_url', '') or '').strip()
    _map = {'ds': 'ds_ai_base_url', 'pack': 'pack_ai_base_url', 'ai': 'ai_base_url',
            'fallback': 'ai_fallback_base_url', 'light': 'ai_light_base_url',
            'ds_fb': 'ds_ai_fb_base_url', 'pack_fb': 'pack_ai_fb_base_url'}
    return ((get_setting(_map.get(module, 'ai_base_url'), '') or '').strip()
            or (get_setting('ai_base_url', '') or '').strip())


# ← CRM app.py:59927
def ai_module_model(module):
    """这个模块**管理员配好的模型名**（留空=用服务商默认）。用于"用户只能选设置里配的模型"。"""
    if module == 'lq':                           # ★ 2026-11-09 通义：没手选 → 按这把 Key 能用的清单自动挑看图模型
        return _lq_model('vision')
    _map = {'ds': 'ds_ai_model', 'pack': 'pack_ai_model', 'ai': 'ai_model',
            'fallback': 'ai_fallback_model', 'light': 'ai_light_model',
            'ds_fb': 'ds_ai_fb_model', 'pack_fb': 'pack_ai_fb_model'}
    _m = (get_setting(_map.get(module, 'ai_model'), '') or '').strip()
    if not _m:                                   # 留空：回落到该模块服务商的默认型号
        _pk = ai_module_provider(module)
        _m = ((AI_PROVIDERS.get(_pk) or {}).get('model') or '').strip()
    return _m


# ← CRM app.py:59952
def _openrouter_no_endpoint_reason(detail):
    """OpenRouter 回「No endpoints found for X」时，说清**是哪一步把它过滤没了**。

    ★ 2026-09-21 现场（数字员工备用 404）：报错里 routing_funnel 写着
      Initial Endpoints: 1 —— 模型是**存在**的（有 1 个 endpoint），是后面某一步
      按你的账号设置把它筛成了 0。而系统原来只认 'guardrail' 字样，其余一律报
      「接口不存在：Base URL 路径不对」—— 地址明明是对的，照着改只会白折腾。
      这里把漏斗解析出来，指名道姓说是哪一步、该去哪儿改。
    返回 (原因说明, 是否确定) —— 解析不出来就返回 ('', False)，由调用方给通用话术。
    """
    _d = detail or ''
    _funnel = []
    try:
        _j = json.loads(_d)
        _funnel = (((_j.get('error') or {}).get('metadata') or {}).get('routing_funnel')) or []
    except Exception:                                        # noqa: BLE001
        _funnel = []
    if not isinstance(_funnel, list) or not _funnel:
        return '', False
    # 找到第一个把候选数干到 0 的步骤；它前一步的名字用来说明"本来还有几个"
    _prev, _culprit = None, None
    for _s in _funnel:
        if not isinstance(_s, dict):
            continue
        _n = _s.get('endpoint_count')
        if isinstance(_n, int) and _n == 0:
            _culprit = _s
            break
        _prev = _s
    if not _culprit:
        return '', False
    _step = str(_culprit.get('step') or '').strip()
    _had = _prev.get('endpoint_count') if isinstance(_prev, dict) else None
    _sl = _step.lower()
    # ★ 第一步就是 0：模型名本身在 OpenRouter 上不存在（拼错/过期/换名），
    #   这时让人去后台"放开设置"是错的方向 —— 要让他从清单里重选。
    if 'initial' in _sl or _prev is None:
        _nm = ''
        try:
            if _d.strip().startswith('{'):
                _nm = (((json.loads(_d).get('error') or {}).get('message') or '')
                       .replace('No endpoints found for', '').strip(' .'))
        except Exception:                                    # noqa: BLE001
            _nm = ''
        return (('模型名「%s」' % _nm if _nm else '这个模型名')
                + '在 OpenRouter 上不存在（写错、已下架或改名了）——'
                  '点「拉取可用模型」从清单里选一个，别手填'), True
    # 常见步骤给对症话；认不出就至少把步骤名报出来（比"Base URL 不对"强得多）
    if 'guardrail' in _sl:
        _why = ('被工作区 guardrail 拦下 —— 到 OpenRouter 后台把该模型加进允许列表：'
                'https://openrouter.ai/workspaces/default/guardrails')
    elif 'data policy' in _sl or 'privacy' in _sl:
        _why = ('被你账号的**数据策略**筛掉 —— OpenRouter 后台 Settings → Privacy 里，'
                '该模型的供应商要求允许记录提示词，你当前设置不允许：'
                'https://openrouter.ai/settings/privacy')
    elif 'provider' in _sl:
        _why = '被**供应商偏好**筛掉 —— 后台 Settings 里限定了可用供应商，这个模型不在其中'
    elif 'price' in _sl or 'cost' in _sl:
        _why = '被**最高价格**限制筛掉 —— 该模型单价超过你设的上限，调高上限或换模型'
    elif 'region' in _sl or 'geo' in _sl:
        _why = ('被**地区**筛掉 —— 服务器出口 IP 所在地区不被该模型的供应商接受，'
                '开「出站代理」把出口换到支持地区')
    elif 'parameter' in _sl or 'context' in _sl or 'quantiz' in _sl:
        _why = ('该模型的可用 endpoint 不满足本次请求的参数要求（上下文长度/参数支持等）——'
                '换个模型或调小请求')
    else:
        _why = '被「%s」这一步筛掉 —— 到 OpenRouter 后台对应设置里放开' % (_step or '未知步骤')
    _pre = ('模型本身存在（筛选前还有 %d 个可用 endpoint），但' % _had) if isinstance(_had, int) and _had > 0 else ''
    return _pre + _why, True


# ← CRM app.py:60023
def _is_aggregator_url(base_url):
    """这个接口地址是不是第三方聚合平台（OpenRouter / Requesty 等）。

    ★ 2026-09-21 现场（数字员工 403 ToS）：「聚合平台也走此代理」的判据原来是
      `服务商下拉 == 其它 OpenAI 兼容接口`。可只要有人把下拉选成具体厂商
      （如 DeepSeek/OpenAI）、地址却填 openrouter.ai —— 轻量档现场就是这么配的 ——
      开关就被完全忽略，请求拿**服务器本机 IP** 直连聚合平台，
      上游按地区/ToS 拒绝，回 403「violation of provider Terms Of Service」。
      代理该不该走，取决于**请求实际打到哪**，所以按地址认。
      只认聚合平台；DeepSeek/通义等直连的家不受影响（它们本来就不该绕美国）。
    """
    _u = (base_url or '').lower()
    return any(_n in _u for _n in ('openrouter.ai', 'requesty.ai'))


# ← CRM app.py:60038
def _ai_compat_proxy_on(prov_key, base_url):
    """兼容口/聚合平台要不要走「海外厂商代理」：开关打开，且确实是聚合平台。"""
    if not ((prov_key == 'openai_compatible') or _is_aggregator_url(base_url)):
        return False
    return (get_setting('ai_compat_use_proxy', '') or '').strip() in ('1', 'true', 'on')


# ← CRM app.py:60045
def _compat_vendor_by_url(base_url):
    """按接口地址认出聚合平台背后是哪家 —— 比让人在下拉里手选可靠（现场：配了 OpenRouter
    却因为没手选、系统按残留的"阿里百炼"去查，显示 CNY 0.00）。认不出返回 ''，再回落到手选。"""
    _u = (base_url or '').lower()
    for _needle, _vendor in (('openrouter.ai', 'openrouter'), ('deepseek.com', 'deepseek'),
                             ('dashscope', 'qwen'), ('aliyuncs', 'qwen'),
                             ('moonshot', 'moonshot'), ('api.openai.com', 'openai')):
        if _needle in _u:
            return _vendor
    return ''


# ← CRM app.py:60057
def _aliyun_bss_balance(ak, sk):
    """调阿里云 BSS QueryAccountBalance（RPC 风格 + HMAC-SHA1 签名）。

    ★ 签名按阿里云 RPC 规范：参数排序 → 特殊字符转义 → 拼成
      "GET&%2F&<编码后的参数串>" → HMAC-SHA1(sk + '&') → Base64。
      这段没有 SDK 可用（装 aliyun-python-sdk 会把依赖拉进来一大串），
      而签名规则本身是稳定的公开规范，自己实现更可控。
    ★ 用的必须是 **RAM 子账号 + AliyunBSSReadOnlyAccess**（只读费用）。
      主账号 AK 能开整个云账号，不该出现在这里。
    """
    import base64
    import hashlib
    import hmac
    import urllib.parse
    import urllib.request
    import uuid
    _params = {
        'Action': 'QueryAccountBalance', 'Version': '2017-12-14',
        'Format': 'JSON', 'AccessKeyId': ak,
        'SignatureMethod': 'HMAC-SHA1', 'SignatureVersion': '1.0',
        'SignatureNonce': uuid.uuid4().hex,
        'Timestamp': datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ'),
    }

    def _enc(_v):
        return (urllib.parse.quote(str(_v), safe='~')
                .replace('+', '%20').replace('*', '%2A').replace('%7E', '~'))
    _canon = '&'.join('%s=%s' % (_enc(k), _enc(_params[k])) for k in sorted(_params))
    _to_sign = 'GET&%s&%s' % (_enc('/'), _enc(_canon))
    _sig = base64.b64encode(hmac.new((sk + '&').encode(), _to_sign.encode(),
                                     hashlib.sha1).digest()).decode()
    _url = 'https://business.aliyuncs.com/?%s&Signature=%s' % (_canon, _enc(_sig))
    with urllib.request.urlopen(_url, timeout=15) as _r:
        return json.loads(_r.read().decode('utf-8', 'replace'))


# ← CRM app.py:60093
def ai_balance_of(module):
    """查这个模块所用供应商的余额。返回给页面直接用的 dict。

    ★ 缓存 10 分钟：余额不是实时决策数据，而每开一个页面查一次，
      一天下来是几千次无谓请求（对方也会限流）。
    ★ 查不了就说清楚**为什么**（OpenAI/百炼没有公开余额接口）——
      页面上留一句"官方不提供"，比留一个空格子强：人不会以为是系统坏了。
    """
    import ai_balance as _ab
    _prov_key = ai_module_provider(module)
    # AI_PROVIDERS 里的键与余额接口的键对法：qwen→百炼
    # ★ 2026-09-14 现场："其它 OpenAI 兼容接口 实际用的是千问，系统当成 OpenAI 去查花费" ——
    #   原来 openai_compatible 硬映射成 openai。聚合平台背后是哪家系统不可能知道，
    #   由管理员在设置里选（ai_compat_vendor：qwen/deepseek/moonshot/openai/none），额度按那家查；
    #   没选就明说"查不了"，不冒充。Claude 也不再冒充 OpenAI（Anthropic 没有公开余额接口）。
    _alias = {'deepseek_anthropic': 'deepseek', 'qwen': 'bailian'}
    # 按接口地址认出实际厂商（认不出是 ''）。额度是**跟着 Key 实际打到哪个接口**算的，
    # 所以地址比下拉里选的那一项更可信。
    _url_vendor = _compat_vendor_by_url(ai_module_base_url(module))
    _vendor_map = {'qwen': 'qwen', 'deepseek': 'deepseek', 'moonshot': 'moonshot',
                   'openai': 'openai', 'openrouter': 'openrouter'}
    if _prov_key == 'openai_compatible':
        # ★ 2026-09-17 现场：配的是 OpenRouter，余额却当成阿里百炼、显示 0 —— 原来只靠管理员在
        #   下拉里手选「背后是哪家」，没选/选错就查错家。改成先按接口地址自动判定
        #   （openrouter.ai → openrouter、deepseek.com → deepseek …），认不出再回落到手选。
        _vendor = _url_vendor
        if not _vendor:
            _vk = {'ds': 'ds_ai_compat_vendor', 'pack': 'pack_ai_compat_vendor',
                   'fallback': 'ai_fallback_compat_vendor', 'light': 'ai_light_compat_vendor',
                   # 数字员工主备同属一个模块，兼容厂商共用主模型那个设置
                   'ds_fb': 'ds_ai_compat_vendor',
                   'lq': 'lq_ai_compat_vendor',            # ★ 2026-09-28 家庭答题看图 AI 也能按背后厂商查额度
                   # ★ 2026-09-21：装柜备用改为**自己一份**（它有独立的服务商/Key/地址，
                   #   完全可能接另一个聚合平台）；留空再回落装柜主模型那个，最后才是全局。
                   'pack_fb': 'pack_ai_fb_compat_vendor'}.get(module)
            _vendor = ((get_setting(_vk, '') or '').strip() if _vk else '')
            if not _vendor and module == 'pack_fb':
                _vendor = (get_setting('pack_ai_compat_vendor', '') or '').strip()
            _vendor = _vendor or (get_setting('ai_compat_vendor', '') or '').strip()
        _prov_key = _vendor_map.get(_vendor, 'compat_unknown')
    elif _url_vendor:
        # ★ 2026-09-21 现场（轻量档 401）：服务商下拉选的是 DeepSeek，接口地址填的却是
        #   openrouter.ai（模型名 deepseek/deepseek-v4-pro 就是 OpenRouter 的写法）——
        #   系统照下拉去查 api.deepseek.com/user/balance，拿的却是 OpenRouter 的 Key，必然 401。
        #   按地址判定原来**只对「OpenAI 兼容接口」生效**，选了具体厂商就不查地址了。
        #   现在一视同仁：地址认出来的厂商与下拉不一致时以**地址**为准（Key 打到哪就查哪家）。
        _by_url = _vendor_map.get(_url_vendor)
        if _by_url and _alias.get(_by_url, _by_url) != _alias.get(_prov_key, _prov_key):
            _prov_key = _by_url
    _p = _alias.get(_prov_key, _prov_key)
    _meta = _ab.PROVIDERS.get(_p) or {}
    _out = {'provider': _p, 'label': _meta.get('label') or _prov_key,
            'supported': _ab.supports(_p), 'why': _ab.why_not(_p),
            'doc': _meta.get('doc') or '', 'ok': False, 'total': None,
            'currency': '', 'note': '', 'at': ''}
    if not _out['supported']:
        return _out
    import ai_balance as _ab2
    _kind = _ab2.kind_of(_p)
    _out['kind'] = _kind
    _out['kind_label'] = _ab2.KIND_LABELS.get(_kind, '额度')
    # ★ 口径跟着数走：OpenAI 给的是"本期已花费"、百炼给的是"整个云账户余额"，
    #   都不是"这个模块还能用多少"。标签写错，人会照着它判断还能用多久。
    if _kind == 'cost':
        _key = (get_setting('openai_admin_key', '') or '').strip()
        if not _key:
            _out['note'] = ('需要 OpenAI 组织管理员 Key（sk-admin-…）才能读消费数据，'
                            '它和模型调用 Key 不是同一把 —— 在 AI 设置里单独填')
            return _out
    elif _kind == 'aliyun_bss':
        _ak = (get_setting('aliyun_bss_ak', '') or '').strip()
        _sk = (get_setting('aliyun_bss_sk', '') or '').strip()
        if not (_ak and _sk):
            _out['note'] = ('需要阿里云 RAM 子账号的 AK/SK（只授 AliyunBSSReadOnlyAccess）'
                            '才能读账户余额 —— 在 AI 设置里单独填，别用主账号 AK')
            return _out
        _key = _ak
    else:
        # ★ 2026-09-21：每档自己的「余额查询 Key」优先，其次全局那把，最后才回落
        #   模型调用 Key（见 ai_module_balance_key）。主/备用接不同平台时，
        #   只有各查各的 Key 才查得准 —— 一把全局 Key 套所有档必然查错一边。
        _key = ai_module_balance_key(module)
        if not _key:
            _out['note'] = '这个模块还没配 API Key'
            return _out
    _cache_key = 'ai_balance_%s_%s' % (_p, hash(_key) & 0xffff)
    try:
        _cached = json.loads(get_setting(_cache_key, '') or '{}')
    except ValueError:
        _cached = {}
    _now = get_local_now()
    if _cached.get('at'):
        try:
            if (_now - datetime.strptime(_cached['at'], '%Y-%m-%d %H:%M')).total_seconds() < 600:
                _cached['provider'] = _p
                _cached['label'] = _out['label']
                _cached['supported'] = True
                return _cached
        except ValueError:
            _swallow()
    try:
        if _kind == 'aliyun_bss':
            _data = _aliyun_bss_balance(_ak, _sk)
        else:
            import urllib.request
            _hdr = {k: v.replace('{key}', _key).replace('{admin_key}', _key)
                    for k, v in (_meta.get('headers') or {}).items()}
            _u = _meta['url']
            if _kind == 'cost':
                # Costs API 要时间窗：取本月 1 号起（现场看的就是"本月花了多少"）
                _t0 = int(get_local_now().replace(day=1, hour=0, minute=0,
                                                  second=0, microsecond=0).timestamp())
                _u = '%s?start_time=%d&limit=31' % (_u, _t0)
            _req = urllib.request.Request(_u, headers=_hdr,
                                          method=_meta.get('method') or 'GET')
            # ★ 2026-09-15 现场：OpenAI 额度一直"查不到（HTTPError）" —— 这条请求走的是直连，
            #   而 OpenAI 在这台服务器上必须走代理（模型调用早就走了，额度查询漏了）。
            #   海外厂商（openai/anthropic）用与模型同一个代理；国内厂商不绕。
            _need_px = _p in AI_PROXY_PROVIDER_KEYS
            _px = (get_setting('ai_proxy', '') or '').strip() if _need_px else ''
            _opener = (urllib.request.build_opener(urllib.request.ProxyHandler({'http': _px, 'https': _px}))
                       if _px else urllib.request.build_opener())
            with _opener.open(_req, timeout=20) as _r:
                _data = json.loads(_r.read().decode('utf-8', 'replace'))
    except Exception as _e:                                  # noqa: BLE001
        # 报错带原因但**不带 Key**（它在请求头里，日志和页面都不该出现）
        _code = getattr(_e, 'code', None)
        _hint = ''
        # ★ 2026-09-21 现场：DeepSeek 余额 401，页面却提示"Admin Key 不是 sk-admin-…" ——
        #   那是 OpenAI 专属话术（只有 OpenAI 的消费接口要组织管理员 Key），套到
        #   DeepSeek/Kimi/OpenRouter 上就是误导。401/403 的原因按供应商分开说，各说各的凭证。
        if _code in (401, 403):
            if _p == 'openai':
                _hint = (' —— Admin Key 不对或不是 sk-admin- 开头的组织管理员 Key' if _code == 401
                         else ' —— 这个 Key 没有读取用量的权限（要组织 Owner 建的 Admin Key）')
            elif _p == 'deepseek':
                _hint = (' —— 余额查询 Key 不对/已失效，或不是 DeepSeek 官方账户 Key'
                         '（转售/兼容渠道的 Key 常能调模型却查不了 /user/balance；'
                         '可在「费用查询凭证」里单独填一把官方只读 Key）')
            elif _p == 'moonshot':
                _hint = ' —— 余额查询 Key 不对/已失效，或不是 Moonshot（Kimi）官方账户 Key'
            elif _p == 'openrouter':
                _hint = ' —— OpenRouter Key 不对/已失效（查余额走 /api/v1/key，普通调用 Key 即可）'
            else:
                _hint = ' —— 余额查询 Key 不对，或这把 Key 没有查询余额的权限'
        elif _p in AI_PROXY_PROVIDER_KEYS and not (get_setting('ai_proxy', '') or '').strip():
            _hint = ' —— 没填「海外厂商代理」，这家在本机直连不通（OpenAI/Claude/Gemini 都要美国出口）'
        _out['note'] = '查不到余额（%s%s）%s' % (type(_e).__name__,
                                                 ' %s' % _code if _code else '', _hint)
        return _out
    _parsed = _ab.parse_balance(_p, _data)
    _out.update(ok=_parsed['ok'], total=_parsed['total'], currency=_parsed['currency'],
                granted=_parsed.get('granted'), topped_up=_parsed.get('topped_up'),
                note=_parsed['raw_note'], at=_now.strftime('%Y-%m-%d %H:%M'))
    # ★ OpenRouter 的口径按实际返回定（设了上限=剩余额度；没设=本期已花费）——
    #   parse 会带回 kind，这里覆盖掉静态 kind_of，让页面标签跟着数走。
    if _parsed.get('kind'):
        _out['kind'] = _parsed['kind']
        _out['kind_label'] = _ab2.KIND_LABELS.get(_parsed['kind'], '额度')
    if _p == 'openrouter':
        _out['cap'], _out['used'] = _parsed.get('cap'), _parsed.get('used')
        _out['account'] = _or_account_credits(_key)
    if _parsed['ok']:
        set_setting(_cache_key, json.dumps(_out, ensure_ascii=False))
    return _out


# ← CRM app.py:60260
def _or_account_credits(key):
    """OpenRouter 账户真实余额（GET /api/v1/credits）。官方要「管理 Key」（Management key）；
    普通调用 Key 会被拒 → 返回提示，告诉人去哪儿填管理 Key，而不是冒充一个数。"""
    import urllib.request
    import ai_balance as _abx
    try:
        _req = urllib.request.Request('https://openrouter.ai/api/v1/credits',
                                      headers={'Authorization': 'Bearer ' + key, 'Accept': 'application/json'})
        with urllib.request.build_opener().open(_req, timeout=20) as _r:
            got = _abx.parse_openrouter_credits(json.loads(_r.read().decode('utf-8', 'replace')))
        if got is None:
            return {'ok': False, 'note': '账户余额接口返回看不懂'}
        got.update(ok=True, low=got['left'] < 1)
        return got
    except Exception as _e:                                  # noqa: BLE001
        if getattr(_e, 'code', None) in (401, 403):
            return {'ok': False, 'note': '账户真实余额要用 OpenRouter「管理 Key」才能查：在这个模块的「专用余额 Key」里'
                                         '填一把管理 Key（openrouter.ai → Settings → Management Keys）就能显示；'
                                         '现在请到 openrouter.ai/settings/credits 看余额'}
        return {'ok': False, 'note': '账户余额暂时查不到（%s）' % type(_e).__name__}


# ← CRM app.py:60376
AI_DEFAULT_MODEL = 'deepseek-v4-pro'

# 可选服务商。国内/香港服务器可直连的排在前面。


# ← CRM app.py:60379
AI_PROVIDERS = {
    'deepseek':  {'label': 'DeepSeek（无地区限制，中文强，便宜）',
                  'base': 'https://api.deepseek.com/v1', 'model': 'deepseek-v4-pro', 'fmt': 'openai',
                  'hint': 'deepseek-v4-pro（质量优先）/ deepseek-v4-flash（更快更便宜）',
                  'tag': 'deepseek'},
    'deepseek_anthropic': {
                  'label': 'DeepSeek（Anthropic 兼容接口，推荐）',
                  'base': 'https://api.deepseek.com/anthropic',
                  'model': 'deepseek-v4-pro', 'fmt': 'anthropic',
                  'hint': 'deepseek-v4-pro（质量优先）/ deepseek-v4-flash（更快更便宜）',
                  'tag': 'deepseek'},
    'qwen':      {'label': '阿里通义千问（无地区限制）',
                  'base': 'https://dashscope.aliyuncs.com/compatible-mode/v1',
                  'model': 'qwen-plus', 'fmt': 'openai',
                  'hint': 'qwen-plus / qwen-max', 'tag': 'qwen'},
    'moonshot':  {'label': 'Moonshot / Kimi（无地区限制）',
                  'base': 'https://api.moonshot.cn/v1', 'model': 'moonshot-v1-8k', 'fmt': 'openai',
                  'hint': 'moonshot-v1-8k / moonshot-v1-32k', 'tag': 'moonshot'},
    'openai_compatible': {'label': '其它 OpenAI 兼容接口 / 第三方聚合平台（自填地址）',
                  'base': '', 'model': '', 'fmt': 'openai',
                  'hint': '接口地址(Base URL)必填，通常以 /v1 结尾；模型名按平台文档填。'
                          '适用于 qwencloud、one-api、new-api 等聚合/转售平台'},
    'anthropic': {'label': 'Anthropic Claude（香港/内地不支持，需美国代理）',
                  'base': 'https://api.anthropic.com', 'model': 'claude-sonnet-4-6',
                  'fmt': 'anthropic', 'hint': 'claude-sonnet-4-6 等', 'tag': 'claude',
                  'needs_proxy': True},
    # ★ 2026-09-14 现场：按 developers.openai.com/api/docs 接 OpenAI。
    #   文档现在主推 **Responses API**（POST /v1/responses，参数 input，取 output_text），
    #   Chat Completions 只是兼容保留 —— 所以新开一种 fmt='responses'，不走 /chat/completions。
    #   当前模型：gpt-6-astra（最强）/ gpt-5.6-sol（旗舰）/ gpt-5.6-terra（均衡）/ gpt-5.6-luna（省钱）。
    #   香港/内地不支持，必须走美国代理 —— needs_proxy 标记，只有它和 Claude 走代理，
    #   国内厂商不绕（绕了又慢又浪费代理流量）。
    'openai':    {'label': 'OpenAI（Responses API，需美国代理）',
                  'base': 'https://api.openai.com', 'model': 'gpt-5.6-terra', 'fmt': 'responses',
                  'hint': 'gpt-6-astra（最强）/ gpt-5.6-sol（旗舰）/ gpt-5.6-terra（均衡，默认）/ gpt-5.6-luna（省钱）',
                  'tag': 'openai', 'needs_proxy': True},
    # ★ 2026-09-21 现场："Gemini 也是需要美国的，其它国外的也都要走代理"。
    #   Google 官方提供 **OpenAI 兼容接口**（/v1beta/openai/，Bearer 鉴权、走
    #   chat/completions），所以用 fmt='openai' 直接接入，不必另写一套协议。
    #   ⚠ 不能用 fmt='responses' —— Gemini 没有 /responses 端点（会 404）。
    #   香港/内地同样不支持 → needs_proxy=True，与 OpenAI/Claude 一致。
    #   型号更新很快，默认给个通用的；设置页点「拉取可用模型」按当前清单选更稳。
    'gemini':    {'label': 'Google Gemini（香港/内地不支持，需美国代理）',
                  'base': 'https://generativelanguage.googleapis.com/v1beta/openai',
                  'model': 'gemini-3-flash-preview', 'fmt': 'openai',
                  'hint': 'gemini-3-flash-preview（均衡）/ gemini-3-pro-preview（更强）—— '
                          '型号更新快，建议点「拉取可用模型」按当前清单选',
                  'tag': 'gemini', 'needs_proxy': True},
    # ★ 2026-09-28 现场：按 AWS 文档 getting-started-api-ex-python 接 Amazon Bedrock，「所有模型都加入 AWS 的」。
    #   Bedrock 上一家接口通吃 Claude / Nova / Llama / Mistral / DeepSeek / Qwen …：走 **Converse API**
    #   （POST {base}/model/{模型ID}/converse，各家模型同一种请求/返回格式，也收图片）。
    #   鉴权两种都认：① Bedrock API Key（控制台生成，Bearer，文档推荐的上手方式）；
    #   ② IAM 访问密钥，Key 栏填「AccessKeyId:SecretAccessKey」（临时凭证再加「:SessionToken」），按 SigV4 签名 —— 不装 boto3。
    #   区域 = 接口地址里的那段（默认 us-east-1），换区域就改接口地址。模型点「拉取可用模型」从账号实际开通的清单里选：
    #   跨区域推理的模型要用 us./eu./apac./global. 开头的推理配置 ID（清单里一并列出）。
    'bedrock':   {'label': 'Amazon Bedrock（AWS：Claude / Nova / Llama / DeepSeek / Qwen 等，一个 Key 通吃）',
                  'base': 'https://bedrock-runtime.us-east-1.amazonaws.com', 'model': 'us.amazon.nova-pro-v1:0',
                  'fmt': 'bedrock',
                  'hint': 'Key 填 Bedrock API Key，或「AccessKeyId:SecretAccessKey」；区域改接口地址（如 '
                          'https://bedrock-runtime.us-west-2.amazonaws.com）；模型点「拉取可用模型」从本账号已开通的清单里选',
                  'tag': 'bedrock'},
}

# ★ 2026-09-21 现场："Gemini 也需要美国，其它国外的都要走代理" —— 原来好几处把
#   需要代理的家**硬编码**成 ('openai', 'anthropic')，新增一家就漏一处（Gemini 就是这么漏的）。
#   改成从 AI_PROVIDERS 的 needs_proxy 推导：以后再加国外厂商，只要在表里标一次，各处自动跟上。


# ← CRM app.py:60445
AI_PROXY_PROVIDER_KEYS = frozenset(
    _k for _k, _v in AI_PROVIDERS.items() if _v.get('needs_proxy'))

# ★ 2026-09-28 Bedrock 常用型号（拉不到账号清单时的兜底；实际能用哪些以控制台「模型访问」为准）。
#   带 us. 前缀的是跨区域推理配置 ID —— Claude 4 系、Nova 2、Llama 4 等只能用这种 ID 调，直接用裸模型 ID 会报「不支持按需吞吐」。


# ← CRM app.py:60450
BEDROCK_PRESET_MODELS = [{'id': i, 'name': n} for i, n in (
    ('us.amazon.nova-pro-v1:0', 'Amazon Nova Pro（能看图）'), ('us.amazon.nova-lite-v1:0', 'Amazon Nova Lite（能看图，便宜）'),
    ('us.amazon.nova-micro-v1:0', 'Amazon Nova Micro（纯文本，最便宜）'),
    ('us.anthropic.claude-sonnet-4-5-20250929-v1:0', 'Claude Sonnet 4.5（能看图）'),
    ('us.anthropic.claude-opus-4-1-20250805-v1:0', 'Claude Opus 4.1（能看图）'),
    ('us.anthropic.claude-3-5-haiku-20241022-v1:0', 'Claude 3.5 Haiku'),
    ('us.meta.llama4-maverick-17b-instruct-v1:0', 'Llama 4 Maverick（能看图）'),
    ('us.deepseek.r1-v1:0', 'DeepSeek-R1（纯文本，不能看图）'),
    # ★ 2026-09-30 现场：看图 AI 选了「Qwen3 235B」测试报 400「is not a valid model ID」—— 它只在美西 / 东京等几个区域有（美东没有），而且只收文字不能看图
    ('qwen.qwen3-235b-a22b-2507-v1:0', 'Qwen3 235B（纯文本，不能看图；只在美西 us-west-2 / 东京等区域有）'),
    ('mistral.mistral-large-2407-v1:0', 'Mistral Large（纯文本，不能看图）'))]


# ← CRM app.py:60461
_BEDROCK_TEXT_ONLY = ('qwen.', 'deepseek.', 'us.deepseek.', 'mistral.mistral-large', 'amazon.nova-micro', 'us.amazon.nova-micro',
                      'apac.amazon.nova-micro', 'eu.amazon.nova-micro', 'us.anthropic.claude-3-5-haiku', 'anthropic.claude-3-5-haiku')


# ← CRM app.py:60465
def _bedrock_text_only(model):
    """Bedrock 上已知只收文字的型号（看图 AI 选了必失败）。不在名单里的不下结论（交给测一次）。"""
    return str(model or '').lower().startswith(_BEDROCK_TEXT_ONLY)


# ← CRM app.py:60470
def _bedrock_models(base, key):
    """本账号在这个区域能调的全部模型：ListFoundationModels（按需、能出文字的）+ ListInferenceProfiles（跨区域推理配置）。
    控制面地址由运行时地址推出（bedrock-runtime.X → bedrock.X）。能看图的在名字后标「能看图」。"""
    import urllib.request as _urb
    ctl = re.sub(r'://bedrock-runtime([.-])', r'://bedrock\1', base.rstrip('/'))
    out, seen, vision = [], set(), set()

    def _get(path):
        url = ctl + path
        req = _urb.Request(url, headers=dict({'accept': 'application/json'}, **_bedrock_auth_headers(key, 'GET', url, b'')), method='GET')
        with _urb.build_opener().open(req, timeout=15) as r:
            return json.loads(r.read().decode('utf-8', 'replace'))
    for m in (_get('/foundation-models?byOutputModality=TEXT').get('modelSummaries') or []):
        if 'IMAGE' in (m.get('inputModalities') or []):
            vision.add(m.get('modelId'))
        if 'ON_DEMAND' in (m.get('inferenceTypesSupported') or []) and (m.get('modelLifecycle') or {}).get('status', 'ACTIVE') == 'ACTIVE':
            out.append({'id': m['modelId'], 'name': '%s · %s%s' % (m.get('providerName', ''), m.get('modelName', m['modelId']),
                                                                    '（能看图）' if m['modelId'] in vision else '')})
            seen.add(m['modelId'])
    try:
        for p in (_get('/inference-profiles?maxResults=1000').get('inferenceProfileSummaries') or []):
            pid = p.get('inferenceProfileId')
            if pid and pid not in seen and p.get('status', 'ACTIVE') == 'ACTIVE':
                base_ids = [str(x.get('modelArn', '')).split('/')[-1] for x in p.get('models') or []]
                out.append({'id': pid, 'name': '%s（跨区域推理%s）' % (p.get('inferenceProfileName', pid),
                                                                      '，能看图' if any(b in vision for b in base_ids) else '')})
    except Exception:                                        # noqa: BLE001  推理配置列不出来（权限不够）不影响基础模型清单
        _swallow()
    return out


# 走轻量模型的调用来源（只要结构化 JSON、不需要长思考的活）


# ← CRM app.py:60502
AI_LIGHT_SOURCES = {'digital_staff_plan', 'digital_staff_actions', 'ticket_classify', 'ai_memory', 'lqpet_chat', 'zhixu_voice_assistant',   # 宠物/小豆实时语音对话：优先走快模型，拒绝长思考卡顿
                    'digital_staff_sop_compile', 'digital_staff_sop_compile_retry',
                    'digital_staff_wizard',      # 一句话建岗：只要 JSON，走轻量档
                    'web_decide',
                    'container_requirements',    # 2026-10-16 装柜要求（说人话）→ 装柜位置 / 顺序 / 规则，只要 JSON
                    # 2026-10-14 智能选型：需求抽参数 / 规格书、网页抽型号参数 —— 都只要 JSON，配了轻量模型就走它（便宜、快）
                    'sel_parse', 'sel_datasheet', 'sel_fetch'}


# ← CRM app.py:60511
def _ai_light_cfg():
    """轻量模型档：(provider, model)，都空 = 未配置。"""
    return ((get_setting('ai_light_provider', '') or '').strip(),
            (get_setting('ai_light_model', '') or '').strip())


# ← CRM app.py:60517
def _ai_call(messages, system=None, max_tokens=1500, source=None, user_input=None, log=True,
             provider=None, model=None):
    """统一 AI 调用入口(带审计日志)。真正的请求在 _ai_call_raw；这里计时并把每次调用
    记入 AiCallLog，供「AI智能体 → 日志审计」查看。日志写入用独立 session，
    绝不干扰调用方事务，也绝不因日志失败而影响 AI 调用本身。
    provider/model：可由提示词模板覆盖本次调用使用的服务商/模型；留空则用全局设置。"""
    import time as _time
    t0 = _time.time()
    _trace = []
    # ★ 2026-09-04 模型分档（"更强能力 vs 更低 Token 成本"）：结构化小活（取数计划/
    #   写入提案/SOP 编译/网页判定这类只要 JSON 的）统一走「轻量模型」——推理型主力
    #   模型干这些活会把额度全花在思考上、又慢又贵。轻量档在 AI 设置配；没配则原样。
    if source in AI_LIGHT_SOURCES:
        _lp, _lm = _ai_light_cfg()
        if _lp or _lm:
            provider, model = (_lp or provider), (_lm or model)
            source = (source or '') + '_light'
    # ★ 前缀稳定（吃服务商的 Prefix Cache 折扣）：system 若以"今天是/当前时间"这类
    #   每次都变的行开头，挪到末尾 —— 静态部分在前，缓存才命中。
    if system and isinstance(system, str):
        import re as _re8
        _m8 = _re8.match(r'^((?:今天是|当前时间|现在是|当前日期)[^\n]*\n)', system)
        if _m8:
            system = system[_m8.end():].lstrip('\n') + '\n' + _m8.group(1).rstrip('\n')
    _AI_TL.usage = None                                    # 2026-09-25：本次调用的用量从零记
    ok, text = _ai_call_raw(messages, system=system, max_tokens=max_tokens,
                            provider=provider, model=model, trace=_trace,
                            source=source or '')
    # 退避重试 / 切备用服务商都记进 source，日志审计里能直接看出"这次是兜底跑成的"
    if _trace:
        source = (source or '') + '_' + '_'.join(_trace)
    # 推理型模型经常把额度全花在思考上、正文一个字没写。与其让调用方拿到失败，
    # 不如自动加倍额度重试一次 —— 大多数情况下这一次就出正文了。只重试一次，
    # 避免"越试越贵"；上限 12000 是为了不至于一次调用烧掉太多 token。
    if (not ok and '思考过程' in str(text) and max_tokens < 12000):
        bigger = min(max(max_tokens * 2, 8000), 12000)
        app.logger.info(f'[AI] 正文为空（额度被思考占满），自动把 max_tokens '
                        f'{max_tokens} → {bigger} 重试一次 source={source}')
        ok, text = _ai_call_raw(messages, system=system, max_tokens=bigger,
                                provider=provider, model=model, source=source or '')
        source = (source or '') + '_retry_bigger'
    # ★ 2026-09-05 现场（艾伦第 5 步 finish_reason=length、8000 token 全在思考）：加倍仍不出正文，
    #   就自动切到「轻量模型」（非推理型）再来一次 —— 写开发信/整理表格这类产出，
    #   非推理模型本来就更稳。只在配了轻量档、且这次不是已经在用它的情况下切。
    if not ok and '思考过程' in str(text):
        _lp, _lm = _ai_light_cfg()
        if (_lp or _lm) and (provider, model) != ((_lp or provider), (_lm or model)):
            app.logger.info('[AI] 正文仍为空，自动切到轻量模型兜底 source=%s', source)
            ok, text = _ai_call_raw(messages, system=system, max_tokens=max(max_tokens, 4000),
                                    provider=(_lp or provider), model=(_lm or model), source=source or '')
            source = (source or '') + '_light_fallback'
    if log:
        try:
            _log_ai_call(source, user_input, messages, system, ok, text,
                         int((_time.time() - t0) * 1000), usage=getattr(_AI_TL, 'usage', None))
        except Exception:
            _swallow()
    _AI_TL.usage = None
    return ok, text


# ← CRM app.py:60578
def _log_ai_call(source, user_input, messages, system, ok, text, duration_ms, usage=None):
    """把一次 AI 调用写进 AiCallLog。使用独立 session, 不触碰请求的 db.session。"""
    from sqlalchemy.orm import sessionmaker
    # 组装"发给 AI 的内容"
    parts = []
    if system:
        parts.append('[system] ' + str(system))
    for m in (messages or []):
        parts.append('[%s] %s' % (m.get('role', '?'), str(m.get('content', ''))))
    prompt_sent = '\n'.join(parts)[:8000]
    # 用户输入: 优先显式传入, 否则取最后一条 user 消息
    if user_input is None:
        us = [str(m.get('content', '')) for m in (messages or []) if m.get('role') == 'user']
        user_input = us[-1] if us else ''
    # 当前用户(无请求上下文如定时任务则留空)
    uid = None
    if has_request_context():
        try:
            if current_user and current_user.is_authenticated:
                uid = current_user.id
        except Exception:
            uid = None
    row = AiCallLog(
        user_id=uid, source=(source or '')[:40],
        user_input=(user_input or '')[:8000],
        prompt_sent=prompt_sent,
        ai_reply=((text or '') if ok else '')[:16000],
        error=('' if ok else (text or ''))[:2000],
        duration_ms=duration_ms,
    )
    # ★ 2026-09-25：模型、token、费用。服务商没返回用量时按字数估（约 2 字符 1 token），并标"估算"
    try:
        _u = usage or {}
        row.provider = (_u.get('provider') or '')[:40] or None
        row.model = (_u.get('model') or '')[:80] or None
        if _u.get('prompt') or _u.get('completion'):
            row.prompt_tokens, row.completion_tokens, row.tokens_estimated = int(_u.get('prompt') or 0), int(_u.get('completion') or 0), False
        else:
            row.prompt_tokens = (len(prompt_sent or '') + 1) // 2
            row.completion_tokens = (len(text or '') + 1) // 2 if ok else 0
            row.tokens_estimated = True
        if not row.model:
            try:
                row.model = (_ai_resolve_cfg(source=source) or {}).get('model')
            except Exception:                                # noqa: BLE001
                _swallow()
        _pi, _po = _ai_price(row.model)
        row.cost_usd = round(((row.prompt_tokens or 0) * _pi + (row.completion_tokens or 0) * _po) / 1e6, 6)
        if not ok and row.tokens_estimated:              # ★ 2026-09-25：失败且服务商没返回用量 = 被拒的请求，一般不计费
            row.cost_usd = 0.0
        if _u.get('cost_usd') is not None:              # ★ 2026-10-20 按张 / 按秒计费的（AI 创作图片 / 视频）：调用方直接给费用，不按 token 算
            row.cost_usd = float(_u['cost_usd'])
    except Exception:                                        # noqa: BLE001
        _swallow()
    S = sessionmaker(bind=db.engine)
    s = S()
    try:
        s.add(row)
        s.commit()
    finally:
        s.close()


# ← CRM app.py:60641
def _ai_clean_model(v):
    """把模型名规整成"有值"或"空"。

    专门挡一类脏数据：模板里写 {{ staff.model }} 而值是 None 时，Jinja 渲染出字符串 "None"，
    存回库、再当模型名发出去，接口就回 400「you passed None」。
    同理还有 null / undefined / 空白。这些一律按"没填"处理，走默认模型。

    ★ 2026-09-21 现场（备用服务商 HTTP 404）：选了 anthropic/claude-opus-5**:batch** ——
      OpenRouter 的 `:batch` 是**变体后缀**，那一份只能走 /api/v1/batches，
      普通 chat 调用一律 404（页面上只有一句红字提醒，没真拦住）。
      去掉后缀就是同一个模型的标准版（`:free`/`:nitro` 等同理，但只有 :batch 会 404，
      所以只剥它，不动其它变体）。在这里剥 = 已经存下的坏配置也能自愈，不用等人去改。
    """
    v = (v or '').strip()
    if v.lower().endswith(':batch'):
        v = v[:-len(':batch')]
    return '' if v.lower() in ('none', 'null', 'undefined', 'nan') else v


# ← CRM app.py:60660
def _ai_strip_think(text):
    """剥掉模型输出里的思考过程，只留正文。

    三种形态都要处理：
      1) <think>...</think> 成对出现 —— 直接删掉整段；
      2) 只有开标签没有闭标签 —— 说明思考没写完就被 max_tokens 截断了，
         后面根本没有正文，整条作废（返回空，交由调用方按"没产出"处理）；
      3) 只有闭标签 —— 前面是思考、后面才是正文，取闭标签之后的部分。
    """
    import re as _re
    t = (text or '').strip()
    if not t:
        return ''
    t = _re.sub(r'<think(?:ing)?>.*?</think(?:ing)?>', '', t, flags=_re.S | _re.I).strip()
    m = _re.search(r'</think(?:ing)?>', t, flags=_re.I)
    if m:
        return t[m.end():].strip()
    if _re.search(r'<think(?:ing)?>', t, flags=_re.I):
        return ''       # 思考被截断，没有正文
    return t


# ---------------------------------------------------------------
# 失败重试 / 备用服务商
# HTTP 503「Service is too busy」是服务商侧过载，跟 Key、参数、提示词都无关，
# 唯一正确的处理就是等一会儿再发。但重试必须带指数退避 + 抖动：不退避的重试
# 只会加重对方过载，几台机器同时踩还容易被判成攻击。
# 主服务商退避到底仍不行，就切到备用服务商（备用有自己的 Key —— 各家 Key 互不
# 通用，只换地址不换 Key 换来的只是一个 401）。
# ---------------------------------------------------------------
# 值得重试的状态码：服务端过载/限流/网关抖动。400/401/402/422 这类重试多少次
# 都是同样的错，重试只是白等。


# ← CRM app.py:60692
_AI_RETRY_CODES = {408, 429, 500, 502, 503, 504, 529}


# ← CRM app.py:60695
def _ai_resolve_cfg(provider=None, model=None, fallback=False, source=''):
    """把「全局设置 + 模板覆盖」解析成一次调用所需的配置。
    返回 dict(prov_key, prov, base, model, key)，配置不全时返回 None。
    fallback=True 读「备用服务商」那一组独立设置。

    ★ source 以 `container_` 开头（装柜相关的 AI 调用）时，优先读**装柜专用**的那一组
      配置（pack_ai_*）—— 现场要求装柜的 AI 接口和 AI 智能体分开。
      分开的实际理由不只是"想分开"：
        · 装柜要的是**几何推理**，AI 智能体要的是业务问答，适合的模型往往不是同一个；
        · 装柜一次算柜要连调好几次，把智能体那家的额度吃光会连带影响全员问答；
        · 装柜这条路调不通时，希望只影响装柜，不要让整个 AI 助手跟着报错。
      装柜那组没填就**自动沿用全局的**，所以升级上来的系统行为不变、不需要先去配。
    """
    if (source or '').startswith('digital_staff') and not fallback:
        # ★ 数字员工域独立配置（ds_ai_*）：现场要求「AI智能体 / 数字员工 /
        #   AI智能装柜」三个模块的模型彻底分开选型 —— 数字员工跑的是长链路
        #   SOP/自主规划，适合深度推理模型；智能体是即问即答，适合快模型；
        #   装柜是结构化小任务（已分，pack_ai_*）。整组没配 Key 就沿用全局，
        #   升级上来行为不变。
        _dk = (get_setting('ds_ai_key', '') or '').strip()
        if _dk:
            _dp = (get_setting('ds_ai_provider', '') or 'deepseek').strip()
            _dprov = AI_PROVIDERS.get(_dp, AI_PROVIDERS['deepseek'])
            _dbase = ((get_setting('ds_ai_base_url', '') or _dprov['base'])
                      .strip().rstrip('/'))
            _dmdl = (_ai_clean_model(model)
                     or _ai_clean_model(get_setting('ds_ai_model', ''))
                     or _dprov['model'] or AI_DEFAULT_MODEL).strip()
            if _dbase:
                return {'prov_key': _dp, 'prov': _dprov, 'base': _dbase,
                        'model': _dmdl, 'key': _dk}
    if (source or '').startswith('container_') and not fallback:
        _pk = (get_setting('pack_ai_key', '') or '').strip()
        if _pk:
            _pp = (get_setting('pack_ai_provider', '') or 'deepseek').strip()
            _prov = AI_PROVIDERS.get(_pp, AI_PROVIDERS['deepseek'])
            _base = ((get_setting('pack_ai_base_url', '') or _prov['base'])
                     .strip().rstrip('/'))
            _mdl = (_ai_clean_model(model)
                    or _ai_clean_model(get_setting('pack_ai_model', ''))
                    or _prov['model'] or AI_DEFAULT_MODEL).strip()
            if _base:
                return {'prov_key': _pp, 'prov': _prov, 'base': _base,
                        'model': _mdl, 'key': _pk}
        # 装柜那组没配全 → 落回下面的全局配置（不报错、不中断）
    if fallback:
        # ★ 装柜域自己的备用组（pack_ai_fb_*）：现场要求"每个服务都做一个备用
        #   服务商" —— 装柜主配置挂了切装柜自己的备用（模型选型和智能体不同，
        #   切到智能体的备用等于换了物种）。没配这组 → 落回全局备用，行为不变。
        if (source or '').startswith('digital_staff'):
            _dfp = (get_setting('ds_ai_fb_provider', '') or '').strip()
            if _dfp in AI_PROVIDERS:
                _dfprov = AI_PROVIDERS[_dfp]
                _dfkey = ((get_setting('ds_ai_fb_api_key', '') or '').strip()
                          or (get_setting('ds_ai_key', '') or '').strip()
                          or (get_setting('ai_api_key', '') or '').strip())
                _dfbase = ((get_setting('ds_ai_fb_base_url', '') or _dfprov['base'])
                           .strip().rstrip('/'))
                _dfmdl = (_ai_clean_model(get_setting('ds_ai_fb_model', ''))
                          or _dfprov['model'] or AI_DEFAULT_MODEL).strip()
                if _dfkey and _dfbase:
                    return {'prov_key': _dfp, 'prov': _dfprov, 'base': _dfbase,
                            'model': _dfmdl, 'key': _dfkey}
        if (source or '').startswith('container_'):
            _fpp = (get_setting('pack_ai_fb_provider', '') or '').strip()
            if _fpp in AI_PROVIDERS:
                _fprov = AI_PROVIDERS[_fpp]
                _fkey = ((get_setting('pack_ai_fb_api_key', '') or '').strip()
                         or (get_setting('pack_ai_key', '') or '').strip()
                         or (get_setting('ai_api_key', '') or '').strip())
                _fbase = ((get_setting('pack_ai_fb_base_url', '') or _fprov['base'])
                          .strip().rstrip('/'))
                _fmdl = (_ai_clean_model(get_setting('pack_ai_fb_model', ''))
                         or _fprov['model'] or AI_DEFAULT_MODEL).strip()
                if _fkey and _fbase:
                    return {'prov_key': _fpp, 'prov': _fprov, 'base': _fbase,
                            'model': _fmdl, 'key': _fkey}
        prov_key = (get_setting('ai_fallback_provider', '') or '').strip()
        if prov_key not in AI_PROVIDERS:
            return None
        prov = AI_PROVIDERS[prov_key]
        # 备用 Key 留空就沿用主 Key —— 只有「同一家的两个入口」（如 DeepSeek 的
        # OpenAI 兼容口 / Anthropic 兼容口）才该这么用，换家必须单独填。
        key = ((get_setting('ai_fallback_api_key', '') or '').strip()
               or (get_setting('ai_api_key', '') or '').strip())
        base = ((get_setting('ai_fallback_base_url', '') or prov['base'])
                .strip().rstrip('/'))
        # 备用服务商用自己的模型名。模板里 pin 的模型名不能带过来：
        # 把 deepseek-v4-flash 发给通义，对方只会回「不支持的模型」。
        mdl = (_ai_clean_model(get_setting('ai_fallback_model', ''))
               or prov['model'] or AI_DEFAULT_MODEL).strip()
        if not (key and base):
            return None
        return {'prov_key': prov_key, 'prov': prov, 'base': base,
                'model': mdl, 'key': key}

    key = (get_setting('ai_api_key', '') or '').strip()
    global_prov_key = (get_setting('ai_provider', '') or 'deepseek').strip()
    # 自动复用已配置的阿里百炼 (DashScope) API Key，避免在数字人/家庭答题填过百炼 Key 后小豆对话仍提示「未配置 API」
    if not key:
        _ds_fallback = (
            (get_setting('avatar_dashscope_key', '') or '').strip()
            or (get_setting('lq_ai_key', '') or '').strip()
            or (get_setting('dashscope_api_key', '') or '').strip()
        )
        if _ds_fallback:
            key = _ds_fallback
            global_prov_key = 'qwen'
            _qprov = AI_PROVIDERS.get('qwen') or AI_PROVIDERS['deepseek']
            return {
                'prov_key': 'qwen',
                'prov': _qprov,
                'base': (_qprov.get('base') or 'https://dashscope.aliyuncs.com/compatible-mode/v1').rstrip('/'),
                'model': _ai_clean_model(model) or _qprov.get('model') or 'qwen-plus',
                'key': key,
            }
    prov_key = (_ai_clean_model(provider) or global_prov_key).strip()
    prov = AI_PROVIDERS.get(prov_key, AI_PROVIDERS['deepseek'])
    # ★ 2026-09-14 现场："只有主模型有高级设置，其余选 OpenAI 都无法使用"。
    #   轻量档原来只存供应商+模型，Key 和接口地址**借主模型的** —— 主模型是 DeepSeek、
    #   轻量档选 OpenAI，就拿 DeepSeek 的 Key 去调 OpenAI，必然失败。
    #   轻量档现在有自己的 Key/Base（ai_light_api_key / ai_light_base_url），空则回落主模型：
    #   同一家换个模型时不用重复填 Key，换一家时必须填。
    _lp0 = (get_setting('ai_light_provider', '') or '').strip()
    if provider and _lp0 and prov_key == _lp0:
        _lk = (get_setting('ai_light_api_key', '') or '').strip()
        if _lk:
            key = _lk
        elif prov_key != global_prov_key:
            return None                  # 换了一家却没填 Key：宁可不调，也别拿别家的 Key 去撞
        _lb = (get_setting('ai_light_base_url', '') or '').strip().rstrip('/')
        base = (_lb or prov['base'] or get_setting('ai_base_url', '')).strip().rstrip('/')
    elif provider and prov_key != global_prov_key:
        base = (prov['base'] or get_setting('ai_base_url', '')).strip().rstrip('/')
    else:
        base = (get_setting('ai_base_url', '') or prov['base']).strip().rstrip('/')
    if not key:
        return None
    override_model = _ai_clean_model(model)         # 模板显式指定的模型名(信任管理员选择)
    mdl = override_model or _ai_clean_model(get_setting('ai_model', ''))
    # 防呆：换过服务商但模型名还留着上一家的（如把 claude-xxx 发给 DeepSeek），
    # 对方会直接报「不支持的模型名」。这里检测到明显不匹配就忽略，改用该服务商默认模型。
    # 仅对「来自全局设置」的模型名做此兜底；模板里显式选定的模型名按原样使用，不擅自回落。
    if mdl and not override_model:
        _tags = {v.get('tag') for v in AI_PROVIDERS.values() if v.get('tag')}
        _own = prov.get('tag')
        _low = mdl.lower()
        if _own and any(t in _low for t in _tags if t != _own) and _own not in _low:
            app.logger.warning(f'[AI] 模型名 {mdl} 与服务商 {prov_key} 不匹配，已回落到默认模型')
            mdl = ''
    mdl = (mdl or prov['model'] or AI_DEFAULT_MODEL).strip()
    if not base:
        return {'prov_key': prov_key, 'prov': prov, 'base': '', 'model': mdl, 'key': key}
    return {'prov_key': prov_key, 'prov': prov, 'base': base, 'model': mdl, 'key': key}


# ★ token 额度按**模块**配（2026-09-11 现场）：装柜AI、AI智能体、数字员工各算各的，
#   跟客户资料查询那套「总额度 / 已用 / 剩余」一个样式。
#   ★ 总额度是**管理员填的**，不是接口给的 —— 各家大模型的计费口径不一样
#     （有的按 token 包、有的按金额），系统不去猜。填了就显示进度条，不填只显示已用量。


# ← CRM app.py:60837
AI_TOKEN_MODULES = [
    ('packing', '装柜 AI'),
    ('agent', 'AI 智能体'),
    ('ds', '数字员工'),
    ('lq', '家庭答题·看图 AI'),        # ★ 2026-09-28 现场：「看图 AI 的费用没有计算」—— 看图调用原来直接 _ai_call_once，不记账
]


# ← CRM app.py:60843
AI_TOKEN_MODULE_LABELS = dict(AI_TOKEN_MODULES)


# ← CRM app.py:60846
def ai_token_stat(source):
    """某模块的 token 用量与剩余。返回 dict，页面直接用。"""
    _used = (db.session.query(db.func.coalesce(db.func.sum(AiTokenUsage.total_tokens), 0))
             .filter(AiTokenUsage.source == source).scalar() or 0)
    try:
        _quota = int((get_setting('ai_token_quota_%s' % source, '') or '0').strip() or 0)
    except ValueError:
        _quota = 0
    _month = (db.session.query(db.func.coalesce(db.func.sum(AiTokenUsage.total_tokens), 0))
              .filter(AiTokenUsage.source == source,
                      AiTokenUsage.created_at >= get_local_now().replace(
                          day=1, hour=0, minute=0, second=0, microsecond=0)).scalar() or 0)
    return {'source': source, 'label': AI_TOKEN_MODULE_LABELS.get(source, source),
            'used': int(_used), 'month': int(_month), 'quota': _quota,
            'left': (max(0, _quota - int(_used)) if _quota else None),
            'pct': (round(min(100.0, int(_used) * 100.0 / _quota), 1) if _quota else None)}


# ← CRM app.py:60870
_AI_TL = threading.local()

# ★ 2026-09-25：模型价目表（美元 / 每百万 token：输入、输出）。默认值取各家公开价，仅供参考 ——
#   在「AI 用量与费用」页可按实际账单改；按模型名**包含**匹配，最长的优先（gpt-4o-mini 先于 gpt-4o）。


# ← CRM app.py:60874
AI_PRICE_DEFAULTS = {
    'deepseek-reasoner': [0.55, 2.19], 'deepseek-chat': [0.27, 1.10], 'deepseek': [0.27, 1.10],
    'gpt-4o-mini': [0.15, 0.60], 'gpt-4o': [2.50, 10.0], 'gpt-4.1-nano': [0.10, 0.40], 'gpt-4.1-mini': [0.40, 1.60],
    'gpt-4.1': [2.00, 8.00], 'o4-mini': [1.10, 4.40], 'o3': [2.00, 8.00], 'gpt-5-mini': [0.25, 2.00], 'gpt-5': [1.25, 10.0],
    'claude-haiku': [1.00, 5.00], 'claude-sonnet': [3.00, 15.0], 'claude-opus': [15.0, 75.0],
    'gemini-2.5-flash': [0.30, 2.50], 'gemini-2.5-pro': [1.25, 10.0], 'gemini': [0.30, 2.50],
    'qwen-turbo': [0.05, 0.20], 'qwen-plus': [0.40, 1.20], 'qwen-max': [1.60, 6.40], 'qwen': [0.40, 1.20],
    'moonshot': [1.70, 1.70], 'kimi': [0.60, 2.50], 'glm': [0.70, 0.70],
}


# ← CRM app.py:60885
def _ai_price_table():
    try:
        _t = json.loads(get_setting('ai_price_table', '') or '{}')
    except Exception:                                        # noqa: BLE001
        _t = {}
    _out = dict(AI_PRICE_DEFAULTS)
    for k, v in (_t or {}).items():
        try:
            _out[str(k).strip().lower()] = [float(v[0]), float(v[1])]
        except Exception:                                    # noqa: BLE001
            continue
    return _out


# ← CRM app.py:60899
def _ai_price(model):
    """这个模型每百万 token 多少美元（输入, 输出）；认不出的返回 (0, 0)，页面上会标"未定价"。"""
    _m = (model or '').lower()
    if not _m:
        return 0.0, 0.0
    try:
        _tb = _ai_price_table()
    except Exception:                                        # noqa: BLE001
        _tb = AI_PRICE_DEFAULTS
    for k in sorted(_tb, key=len, reverse=True):
        if k and k in _m:
            return float(_tb[k][0]), float(_tb[k][1])
    return 0.0, 0.0


# ← CRM app.py:60914
def _ai_usage_record(source):
    """把本次调用的 token 用量落库（2026-09-11）。

    ★ 记账失败绝不能影响调用本身：AI 已经把结果算出来了，
      为了一条统计写不进去而把整次调用判失败，那是本末倒置。所以整段 try 住。
    ★ 只记聚合量，不记提示词与产出：那些可能含客户信息与报价，
      为了一个用量看板把它们长期留在库里不划算。
    """
    try:
        _u = (getattr(g, '_ai_last_usage', None) if has_request_context() else None) or getattr(_AI_TL, 'usage', None)
        if not _u:
            return
        if has_request_context():
            g._ai_last_usage = None
        _src = (source or 'other').split('_light')[0][:40]
        _uid9 = None
        try:
            if has_request_context() and current_user and current_user.is_authenticated:
                _uid9 = current_user.id
        except Exception:                                    # noqa: BLE001
            _uid9 = None
        _pin9, _pout9 = _ai_price(_u.get('model'))
        _cost9 = round(((_u.get('prompt') or 0) * _pin9 + (_u.get('completion') or 0) * _pout9) / 1e6, 6)
        if not has_request_context():                        # 后台线程：没有请求级 session，独立会话写
            from sqlalchemy.orm import sessionmaker as _sm9
            _s9 = _sm9(bind=db.engine)()
            try:
                _s9.add(AiTokenUsage(source=_src, model=(_u.get('model') or '')[:60],
                                     prompt_tokens=_u.get('prompt') or 0, completion_tokens=_u.get('completion') or 0,
                                     total_tokens=_u.get('total') or ((_u.get('prompt') or 0) + (_u.get('completion') or 0)),
                                     cost_usd=_cost9))
                _s9.commit()
            finally:
                _s9.close()
            return
        db.session.add(AiTokenUsage(
            cost_usd=_cost9,
            source=_src, model=(_u.get('model') or '')[:60],
            prompt_tokens=_u.get('prompt') or 0,
            completion_tokens=_u.get('completion') or 0,
            total_tokens=(_u.get('total')
                          or (_u.get('prompt') or 0) + (_u.get('completion') or 0)),
            user_id=(current_user.id if current_user.is_authenticated else None)))
        db.session.commit()
    except Exception:                                        # noqa: BLE001
        try:
            db.session.rollback()
        except Exception:                                    # noqa: BLE001
            _swallow()


# ← CRM app.py:60965
_AI_OPTS = threading.local()        # 调用方临时指定的选项（目前只有 effort：推理模型的思考强度）


# ← CRM app.py:60968
def _ai_effort_for(model):
    """★ 2026-09-26 现场（界面翻译 openai/gpt-5 成批失败，输出 0）：GPT-5 默认先「思考」再答，翻界面文字这种活
    又慢又贵，思考还会把输出上限吃光 → 超时或空回复。调用方设了 effort 时按模型给：gpt-5 用 minimal，o 系列最低 low。"""
    eff = getattr(_AI_OPTS, 'effort', None)
    m = (model or '').lower()
    if not eff or not re.search(r'(^|/)(gpt-5|o[1-9])', m):
        return None
    return eff if re.search(r'(^|/)gpt-5', m) else ('low' if eff == 'minimal' else eff)


# ← CRM app.py:60978
def _ai_msgs_for_fmt(fmt, messages):
    """★ 2026-09-28（看图 AI 不只千问）：调用方统一用 OpenAI 的消息写法（content 可以是
    [{'type':'text'}, {'type':'image_url','image_url':{'url':'data:image/jpeg;base64,…'}}]），这里按各家格式改写：
    Anthropic 要 {'type':'image','source':{base64}}；OpenAI Responses 要 input_text / input_image；
    Bedrock Converse 要 {'text'} / {'image':{'format','source':{'bytes'}}}。纯文本消息原样返回（不影响原有调用）。"""
    def _parts(c):
        return c if isinstance(c, list) else [{'type': 'text', 'text': str(c or '')}]

    def _img(part):
        u = ((part.get('image_url') or {}).get('url') if isinstance(part.get('image_url'), dict) else part.get('image_url')) or ''
        m = re.match(r'data:image/(\w+);base64,(.*)$', u, re.S)
        return (m.group(1).lower().replace('jpg', 'jpeg'), m.group(2)) if m else (None, u)
    out = []
    for msg in messages:
        c = msg.get('content', '')
        if fmt == 'bedrock':
            blocks = []
            for part in _parts(c):
                if part.get('type') == 'image_url':
                    f, data = _img(part)
                    if f:
                        blocks.append({'image': {'format': f if f in ('png', 'jpeg', 'gif', 'webp') else 'jpeg', 'source': {'bytes': data}}})
                elif part.get('text'):
                    blocks.append({'text': part['text']})
            out.append({'role': 'assistant' if msg.get('role') == 'assistant' else 'user', 'content': blocks or [{'text': ' '}]})
        elif not isinstance(c, list):
            out.append(msg)
        elif fmt == 'anthropic':
            blocks = []
            for part in c:
                if part.get('type') == 'image_url':
                    f, data = _img(part)
                    blocks.append({'type': 'image', 'source': {'type': 'base64', 'media_type': 'image/' + (f or 'jpeg'), 'data': data}}
                                  if f else {'type': 'image', 'source': {'type': 'url', 'url': data}})
                else:
                    blocks.append({'type': 'text', 'text': part.get('text', '')})
            out.append(dict(msg, content=blocks))
        elif fmt == 'responses':
            out.append(dict(msg, content=[{'type': 'input_image', 'image_url': (part.get('image_url') or {}).get('url', '')}
                                          if part.get('type') == 'image_url' else {'type': 'input_text', 'text': part.get('text', '')}
                                          for part in c]))
        else:
            out.append(msg)
    return out


# ← CRM app.py:61024
def _bedrock_auth_headers(key, method, url, body_bytes):
    """Bedrock 鉴权：Bedrock API Key → Bearer；「AccessKeyId:Secret[:SessionToken]」→ AWS SigV4 签名（标准库实现，不装 boto3）。"""
    import hashlib as _hl
    import hmac as _hm
    import urllib.parse as _up
    parts = (key or '').split(':')
    if not (len(parts) in (2, 3) and re.match(r'^(AKIA|ASIA)[A-Z0-9]{12,}$', parts[0])):
        return {'authorization': 'Bearer ' + (key or '')}
    ak, sk = parts[0], parts[1]
    token = parts[2] if len(parts) == 3 else ''
    u = _up.urlsplit(url)
    host = u.netloc
    m = re.match(r'^(bedrock(?:-runtime)?)[.-](?:fips\.)?([a-z0-9-]+)\.amazonaws\.com', host)
    service, region = ('bedrock', m.group(2)) if m else ('bedrock', 'us-east-1')
    now = datetime.utcnow()
    amz_date, day = now.strftime('%Y%m%dT%H%M%SZ'), now.strftime('%Y%m%d')
    # 非 S3 的服务：规范路径是把「发出去的路径」（已经百分号编码过）再编码一遍 —— 模型 ID 里的「:」发出去是 %3A，签名里要写 %253A
    #（和 botocore 逐字节对过）
    canon_uri = '/'.join(_up.quote(seg, safe='-_.~') for seg in (u.path or '/').split('/'))
    q = sorted(_up.parse_qsl(u.query, keep_blank_values=True))
    canon_q = '&'.join('%s=%s' % (_up.quote(k, safe='-_.~'), _up.quote(v, safe='-_.~')) for k, v in q)
    payload_hash = _hl.sha256(body_bytes or b'').hexdigest()
    hdrs = {'host': host, 'x-amz-date': amz_date, 'x-amz-content-sha256': payload_hash}
    if token:
        hdrs['x-amz-security-token'] = token
    signed = ';'.join(sorted(hdrs))
    canon_h = ''.join('%s:%s\n' % (k, hdrs[k]) for k in sorted(hdrs))
    creq = '\n'.join([method, canon_uri, canon_q, canon_h, signed, payload_hash])
    scope = '%s/%s/%s/aws4_request' % (day, region, service)
    sts = '\n'.join(['AWS4-HMAC-SHA256', amz_date, scope, _hl.sha256(creq.encode('utf-8')).hexdigest()])

    def _sign(k, msg):
        return _hm.new(k, msg.encode('utf-8'), _hl.sha256).digest()
    kd = _sign(_sign(_sign(_sign(('AWS4' + sk).encode('utf-8'), day), region), service), 'aws4_request')
    sig = _hm.new(kd, sts.encode('utf-8'), _hl.sha256).hexdigest()
    out = {k: v for k, v in hdrs.items() if k != 'host'}
    out['authorization'] = 'AWS4-HMAC-SHA256 Credential=%s/%s, SignedHeaders=%s, Signature=%s' % (ak, scope, signed, sig)
    return out


# ← CRM app.py:61064
def _ai_call_once(messages, system, max_tokens, cfg, timeout):
    """发一次请求。返回 (ok, 文本或错误信息, retryable, retry_after秒或None)。
    retryable=True 表示「同样的请求等一会儿再发有希望成功」。"""
    import json as _json
    import urllib.request as _ur
    import urllib.error as _ue
    prov, base, model, key = cfg['prov'], cfg['base'], cfg['model'], cfg['key']
    messages = _ai_msgs_for_fmt(prov['fmt'], messages)      # ★ 2026-09-28：带图片的消息按各家格式改写（纯文本不变）
    _bedrock_body = None

    if prov['fmt'] == 'bedrock':
        # ★ 2026-09-28 Amazon Bedrock Converse API（见 AI_PROVIDERS['bedrock']）
        import urllib.parse as _upb
        url = base.rstrip('/') + '/model/' + _upb.quote(model, safe='') + '/converse'
        body = {'messages': messages, 'inferenceConfig': {'maxTokens': max_tokens}}
        if system:
            body['system'] = [{'text': system}]
        _bedrock_body = json.dumps(body).encode('utf-8')
        headers = dict({'content-type': 'application/json', 'accept': 'application/json'},
                       **_bedrock_auth_headers(key, 'POST', url, _bedrock_body))
    elif prov['fmt'] == 'anthropic':
        url = base + '/v1/messages'
        body = {'model': model, 'max_tokens': max_tokens, 'messages': messages}
        if system:
            body['system'] = system
        headers = {'content-type': 'application/json', 'x-api-key': key,
                   'anthropic-version': '2023-06-01'}
    elif prov['fmt'] == 'responses':
        # OpenAI Responses API（2026-09-14 按官方文档）：system 走 instructions，
        # 对话历史走 input（角色数组），输出上限叫 max_output_tokens。
        url = base.rstrip('/') + '/v1/responses'
        body = {'model': model, 'max_output_tokens': max_tokens,
                'input': [{'role': m.get('role', 'user'), 'content': m.get('content', '')} for m in messages]}
        if system:
            body['instructions'] = system
        if _ai_effort_for(model):
            body['reasoning'] = {'effort': _ai_effort_for(model)}
        headers = {'content-type': 'application/json', 'authorization': 'Bearer ' + key}
    else:
        url = base + '/chat/completions'
        msgs = ([{'role': 'system', 'content': system}] if system else []) + messages
        body = {'model': model, 'max_tokens': max_tokens, 'messages': msgs}
        if re.search(r'(^|/)(gpt-5|o[1-9])', (model or '').lower()):   # 2026-09-25：推理模型不收 max_tokens
            body['max_completion_tokens'] = body.pop('max_tokens')
        if _ai_effort_for(model):
            body['reasoning_effort'] = _ai_effort_for(model)
        headers = {'content-type': 'application/json', 'authorization': 'Bearer ' + key}

    req = _ur.Request(url, data=_bedrock_body if _bedrock_body is not None else _json.dumps(body).encode('utf-8'),
                      headers=headers, method='POST')     # Bedrock 的签名是按这份字节算的，不能再序列化一次
    # ★ 代理只给标了 needs_proxy 的供应商（OpenAI / Claude）：原来一个全局代理对所有厂商生效，
    #   DeepSeek/通义也被绕到美国，又慢又浪费代理流量。ai_proxy 现在的语义 = "海外厂商用的代理"。
    # ★ 2026-09-19 现场：走 OpenRouter 选 Claude 报 403 "not available in your region" ——
    #   聚合平台按**服务器出口 IP 的地区**放行模型，而兼容口原来一律不走代理，等于用本机 IP 直连。
    #   加一个开关 ai_compat_use_proxy：打开后兼容口（OpenRouter/Requesty 等）也走同一个海外代理，
    #   出口换到支持地区，这类 403 才解得掉。默认关（不影响 DeepSeek/通义等直连的场景）。
    _use_px = bool(prov.get('needs_proxy'))
    if not _use_px:
        # ★ 2026-09-21：判据从"下拉选了兼容口"扩到"地址就是聚合平台" —— 下拉选具体厂商
        #   但地址填 openrouter.ai 时，原来开关失效、直连必 403（见 _is_aggregator_url）。
        _use_px = _ai_compat_proxy_on(cfg.get('prov_key'), cfg.get('base') or url)
    proxy = (get_setting('ai_proxy', '') or '').strip() if _use_px else ''
    opener = _ur.build_opener(_ur.ProxyHandler({'http': proxy, 'https': proxy})) if proxy \
        else _ur.build_opener()
    try:
        with opener.open(req, timeout=timeout) as resp:
            raw = resp.read().decode('utf-8')
        # DeepSeek 在请求排队等待时会发 keep-alive：非流式返回空行、流式返回 SSE 注释。
        # 那不是「坏掉的响应」，是「还在排队」，属于可重试。
        if not (raw or '').strip():
            return False, '服务商返回了空响应（请求可能仍在排队）', True, None
        data = _json.loads(raw)
    except _ue.HTTPError as e:
        try:
            _raw = _json.loads(e.read().decode('utf-8'))
            detail = (_raw.get('error') or {}).get('message', '') or str(_raw)[:200]
        except Exception:
            detail = ''
        # 服务商给了 Retry-After 就听它的，比我们自己猜的退避时间准
        ra = None
        try:
            ra = float((e.headers or {}).get('Retry-After') or 0) or None
        except Exception:
            ra = None
        if e.code == 401:
            _pk401 = str((cfg or {}).get('prov_key') or '')
            _key401 = str((cfg or {}).get('key') or '')
            _fp401 = (_key401[:6] + '…' + _key401[-4:]) if len(_key401) > 12 else '(过短)'
            if _pk401 == 'qwen':
                # ★ 百炼 401 的三个经典坑（现场"实际已经配置了"还 401）：
                #   ① 填的是阿里云主账号 AccessKey，不是百炼的 API-KEY（百炼的
                #     以 sk- 开头，在 百炼控制台→API-KEY管理 里生成）；
                #   ② 国内站/国际站的 Key 不通用（国内 dashscope.aliyuncs.com，
                #     国际 dashscope-intl），Key 和地址要同一站点；
                #   ③ Key 生成后被删除或禁用。
                _hint401 = ('通义千问(百炼) 401 排查：① 必须用百炼「API-KEY管理」里'
                            '生成的 sk- 开头的 Key（阿里云主账号 AccessKey 不行）；'
                            '② 国内/国际站 Key 不通用，与接口地址要同站点；'
                            '③ 确认这把 Key 没被删除或禁用。')
                if _key401 and not _key401.startswith('sk-'):
                    _hint401 = ('当前填的 Key 不是 sk- 开头 —— 这多半是阿里云'
                                'AccessKey，不是百炼的 API-KEY。到 百炼控制台 →'
                                ' API-KEY 管理 生成一把 sk- 开头的粘进来。')
                elif _key401.startswith(('sk-sp-', 'sk-or-', 'sk-proxy-')):
                    # ★ 现场实锤（Key 指纹 sk-sp-…）：sk- 后带平台代号的 Key 是
                    #   **第三方中转/聚合平台**发的，只能打该平台自己的地址 ——
                    #   拿它打阿里官方 dashscope 必 401，换多少把都一样。
                    _hint401 = ('这把 Key 的前缀（sk-sp-/sk-or- 等）是**第三方中转'
                                '平台**的格式，不是百炼官方 Key —— 中转 Key 只能配'
                                '该平台自己的接口地址：把平台给的地址填进 Base URL；'
                                '或到 百炼控制台 → API-KEY 管理 生成官方 sk- Key'
                                '（Base URL 留空）。')
                return False, (f'API Key 无效(HTTP 401)。本次使用的 Key：{_fp401}。'
                               f'{_hint401}'
                               + (f' 原始信息：{detail}' if detail else '')), False, None
            return False, (f'API Key 无效或已失效(HTTP 401)，本次使用的 Key：{_fp401}，'
                           '请检查系统设置里的配置。'
                           + ('（注意：这看起来是**接口地址**，不是 API Key —— 你多半把 Base URL '
                              '填到「API Key」栏了。把真正的 Key（如 sk-or-v1-…）填进 API Key，'
                              '接口地址填到「Base URL」栏。）'
                              if _key401.lower().startswith('http') else '')
                           + (f' 原始信息：{detail}' if detail else '')), False, None
        if e.code == 400:
            # ★ 2026-09-18 现场：OpenRouter 返回 "0 endpoints ... matching your guardrail
            #   / Model blocked by guardrail" —— 是**工作区 guardrail 把模型拦了**，不是接口不存在。
            #   原来落进 404 分支误报"Base URL 路径不对"，人照着白改地址。先在这里认出来。
            _dlg = (detail or '')
            if 'guardrail' in _dlg.lower():
                _mdlg = str((cfg or {}).get('model') or '')
                return False, (f'模型被 OpenRouter 的 guardrail 拦下了：你的 OpenRouter 工作区禁用了'
                               f'模型「{_mdlg}」（返回 0 个可用 endpoint）。到 OpenRouter 后台把该模型'
                               '加进允许列表，或改用 guardrail 允许的模型：'
                               'https://openrouter.ai/workspaces/default/guardrails'
                               + (f' 原始信息：{detail}' if detail else '')), False, None
            #   连上了，是请求被拒。三类最常见：模型名写错/未开通（deepseek
            #   "Model Not Exist" / qwen "InvalidParameter…model" / kimi
            #   "model not found" / glm "模型不存在"）、上下文超长、参数错。
            _dl400 = (detail or '')
            _mdl400 = str((cfg or {}).get('model') or '')
            if ('Model Not Exist' in _dl400 or 'model not found' in _dl400.lower()
                    or '模型不存在' in _dl400
                    or ('InvalidParameter' in _dl400 and 'model' in _dl400.lower())):
                return False, (f'请求被拒(HTTP 400)：模型名「{_mdl400}」不存在或'
                               '这把 Key 未开通该模型 —— 检查模型名拼写，或到服务商'
                               '控制台确认已开通。'
                               + (f' 原始信息：{detail}' if detail else '')), False, None
            if ('context length' in _dl400.lower() or 'maximum context' in _dl400.lower()
                    or 'Range of input length' in _dl400 or 'too long' in _dl400.lower()):
                return False, ('请求被拒(HTTP 400)：本次内容超过了模型的上下文长度上限 ——'
                               '换上下文更长的模型，或减少一次传入的数据量。'
                               + (f' 原始信息：{detail}' if detail else '')), False, None
            if (cfg or {}).get('prov_key') == 'bedrock' and ('not a valid model id' in _dl400.lower()
                                                            or 'model identifier is invalid' in _dl400.lower()):
                # ★ 2026-09-30 现场：Bedrock 报「qwen.qwen3-235b-a22b-2507-v1:0 is not a valid model ID」
                _rg = (re.search(r'bedrock-runtime\.([a-z0-9-]+)\.', str((cfg or {}).get('base') or '')) or [None, 'us-east-1'])[1]
                return False, (f'请求被拒(HTTP 400)：Amazon Bedrock 在这个区域（{_rg}）不认模型「{(cfg or {}).get("model")}」—— '
                               '常见原因：① 这个模型在这个区域没有（比如 Qwen3 只在美西 us-west-2、东京等区域有，美东没有）；'
                               '② 账号还没在 Bedrock 控制台「Model access」里开通；③ 这个模型要用跨区域推理 ID（us. / apac. 开头）。'
                               '点「拉取可用模型」，从本账号本区域真实能用的清单里选；看图 AI 要选标了「能看图」的。'
                               + (f' 原始信息：{detail}' if detail else '')), False, None
            return False, ('请求被拒(HTTP 400)：请求参数不合法（多半是模型名或参数写法）。'
                           + (f' 原始信息：{detail}' if detail else '')), False, None
        if e.code == 404:
            if 'guardrail' in (detail or '').lower():
                _mdl404 = str((cfg or {}).get('model') or '')
                return False, (f'模型被 OpenRouter 的 guardrail 拦下了：你的 OpenRouter 工作区禁用了'
                               f'模型「{_mdl404}」（返回 0 个可用 endpoint）。到 OpenRouter 后台把该模型'
                               '加进允许列表，或改用 guardrail 允许的模型：'
                               'https://openrouter.ai/workspaces/default/guardrails'
                               + (f' 原始信息：{detail}' if detail else '')), False, None
            # ★ 2026-09-21 现场：「No endpoints found for openai/gpt-5.2-chat」——
            #   routing_funnel 显示模型存在、是后面某一步筛没的。原来这里一律报
            #   「Base URL 路径不对」，地址其实是好的，照着改白折腾。按漏斗指名道姓。
            if 'no endpoints found' in (detail or '').lower():
                _mdl_ne = str((cfg or {}).get('model') or '')
                _why_ne, _sure_ne = _openrouter_no_endpoint_reason(detail)
                if not _sure_ne:
                    _why_ne = ('多半是模型名写错、或你账号的设置（guardrail / 数据策略 /'
                               '供应商偏好 / 价格上限）把它筛掉了。先点「拉取可用模型」'
                               '从清单里选一个，别手填')
                return False, (f'模型不可用(HTTP 404)：OpenRouter 找不到「{_mdl_ne}」的可用 endpoint。'
                               f'{_why_ne}'
                               + (f' 原始信息：{detail}' if detail else '')), False, None
            # ★ 2026-11-09 现场：通义报 404「Model not exist.」被说成「Base URL 路径不对」—— 其实是模型名这把 Key 用不了
            if _lq_model_missing(detail):
                return False, (f'模型「{str((cfg or {}).get("model") or "")}」这把 Key 用不了（不存在或没开通）—— '
                               '地址是好的，不用改。把模型选成「自动匹配」，或在下拉里从这把 Key 能用的清单里选一个。'
                               + (f' 原始信息：{detail}' if detail else '')), False, None
            return False, ('接口不存在(HTTP 404)：Base URL 路径不对或该服务商没有这个'
                           '接口 —— Base URL 一般留空用系统默认地址即可。'
                           + (f' 原始信息：{detail}' if detail else '')), False, None
        if e.code == 402:
            # ★ 2026-09-26 现场：AI 设置页卡片上「剩余 40.02」，调用却 402 —— OpenRouter 卡片显示的是 Key 的使用上限，
            #   不是账户里的钱。报错直接点明，免得照着卡片以为还有钱、去怀疑别的配置。
            _or = 'openrouter' in (base or '').lower() or 'openrouter' in str(detail or '').lower()
            return False, (('OpenRouter 账户余额不够(HTTP 402)：请到 openrouter.ai/settings/credits 充值。'
                            '注意 AI 设置页卡片上的「剩余额度」是这把 Key 的使用上限，不是账户余额，'
                            '那里还有额度也可能报这个错。' if _or else '账户余额不足(HTTP 402)，请先到服务商控制台充值。')
                           + (f' 原始信息：{detail}' if detail else '')), False, None
        if e.code == 403:
            # ★ 403 要分诊，不能一句"地区限制"包打天下（现场：qwen 的"模型无权限"
            #   被硬套上 Anthropic 地区提示，用户照着改服务商白折腾）。
            #   常见三类：① 地区封锁（Anthropic/OpenAI 官方对内地/香港）；
            #   ② Key 没有该模型的调用权限（通义千问 "Access to model denied /
            #      eligible"：百炼控制台没开通模型服务、或 Key 所在业务空间
            #      没有这个模型）；③ 其它权限拒绝。按报错内容与服务商给对症话。
            _pk403 = str((cfg or {}).get('prov_key') or '')
            _dl403 = (detail or '')
            if 'eligible' in _dl403 or 'Access to model denied' in _dl403:
                _mdl403 = str((cfg or {}).get('model') or '')
                return False, (f'调用被拒绝(HTTP 403)：这把 Key 没有模型「{_mdl403}」的'
                               '调用权限（不是地区问题）。到服务商控制台确认：'
                               '① 已开通模型服务/计费；② Key 所在业务空间勾选了该模型；'
                               '③ 或先换个基础模型试（如 qwen-turbo / deepseek-chat）。'
                               + (f' 原始信息：{detail}' if detail else '')), False, None
            if _pk403 in ('anthropic', 'openai', 'gemini'):
                return False, ('调用被拒绝(HTTP 403)：当前服务商不向服务器所在地区提供服务。'
                               'OpenAI / Claude / Gemini 官方都不支持香港与内地，请填「海外厂商代理」，'
                               '或在「系统设置 → AI智能体」改用 DeepSeek / 通义千问 / Kimi 等'
                               '无地区限制的服务商。'
                               + (f' 原始信息：{detail}' if detail else '')), False, None
            # ★ 2026-09-21 现场：经 OpenRouter 调 OpenAI/Claude 回 403
            #   「violation of provider Terms Of Service」 —— 聚合平台按**服务器出口 IP 的地区**
            #   放行这类模型，本机直连就被上游拒。这不是 Key 坏了，也不是模型没了：
            #   要么没开「聚合平台也走此代理」，要么代理出口地区本身不被支持。
            _base403 = str((cfg or {}).get('base') or '')
            if ('terms of service' in _dl403.lower()
                    or 'not available in your region' in _dl403.lower()):
                if _is_aggregator_url(_base403) or _pk403 == 'openai_compatible':
                    _px_on403 = _ai_compat_proxy_on(_pk403, _base403)
                    _px_set403 = bool((get_setting('ai_proxy', '') or '').strip())
                    if not _px_set403:
                        _tip403 = ('「出站代理」还没填 —— 到「系统设置 → AI智能体 → 出站代理」'
                                   '填美国代理地址')
                    elif not _px_on403:
                        _tip403 = ('代理填了但这条请求没走它 —— 到「出站代理」卡勾上'
                                   '「第三方聚合平台（OpenRouter / Requesty 等）也走此代理」')
                    else:
                        _tip403 = ('已走代理仍被拒 —— 多半是代理出口地区本身不被支持，'
                                   '或该模型在你账号下未开通（点「测试代理」看出口 IP）')
                    return False, ('调用被拒绝(HTTP 403)：聚合平台按服务器出口 IP 的地区放行'
                                   'OpenAI/Claude 这类模型，本机直连被上游按 ToS 拒了。%s。'
                                   '也可改用 DeepSeek / 通义 / Kimi 这类无地区限制的模型。' % _tip403
                                   + (f' 原始信息：{detail}' if detail else '')), False, None
            return False, ('调用被拒绝(HTTP 403)：服务商拒绝了这次请求（权限或地区）。'
                           + (f' 原始信息：{detail}' if detail else '')), False, None
        if e.code == 429:
            return False, ('调用过于频繁或额度已用尽(HTTP 429)。'
                           + (f' 原始信息：{detail}' if detail else '')), True, ra
        if e.code in (500, 502, 503, 504):
            return False, (f'服务商故障(HTTP {e.code})：对方服务器出错或过载，'
                           '这不是本系统或 Key 的问题，稍后重试或临时切备用服务商。'
                           '可稍后重试，或在「系统设置 → AI智能体」配一个备用服务商自动兜底。'
                           + (f' 原始信息：{detail}' if detail else '')), True, ra
        return (False, f'调用失败(HTTP {e.code}) {detail}',
                e.code in _AI_RETRY_CODES, ra)
    except Exception as e:
        # 超时、连接重置、DNS、读到一半断了 —— 都属于网络抖动，值得重试
        return False, (f'无法连接 AI 服务：{e}'
                       '（请确认服务器能出网、接口地址填写正确）'), True, None

    if prov['fmt'] == 'bedrock':
        # Converse 返回：output.message.content[].text；stopReason；usage.inputTokens / outputTokens
        _blocks = ((data.get('output') or {}).get('message') or {}).get('content') or []
        txt = _ai_strip_think(''.join(b.get('text', '') for b in _blocks if isinstance(b, dict)))
        try:
            _u = data.get('usage') or {}
            _ud = {'model': cfg.get('model'), 'provider': cfg.get('prov_key'), 'prompt': int(_u.get('inputTokens') or 0),
                   'completion': int(_u.get('outputTokens') or 0), 'total': int(_u.get('totalTokens') or 0)}
            _AI_TL.usage = _ud
            if has_request_context():
                g._ai_last_usage = _ud
        except Exception:                                    # noqa: BLE001
            _swallow()
        if not (txt or '').strip():
            return False, '模型返回了空内容（stopReason=%s）。多为 maxTokens 太小或触发了内容过滤，换个模型再试。' % data.get('stopReason'), False, None
        return True, txt, False, None
    if prov['fmt'] == 'anthropic':
        txt = _ai_strip_think(''.join(b.get('text', '') for b in (data.get('content') or [])
                                      if b.get('type') == 'text'))
        if not (txt or '').strip():
            stop = data.get('stop_reason')
            return False, ('模型返回了空内容'
                           + (f'（stop_reason={stop}）' if stop else '')
                           + ('。多为 max_tokens 太小、推理型模型把额度用在思考上，'
                              '或触发了内容过滤。可调大 max_tokens 或换一个模型再试。')), False, None
        return True, txt, False, None
    if prov['fmt'] == 'responses':
        # output_text 是 SDK 的便捷属性，原始 JSON 里要自己从 output[].content[] 里拼
        _parts = []
        for _it in (data.get('output') or []):
            if _it.get('type') == 'message':
                for _c in (_it.get('content') or []):
                    if _c.get('type') == 'output_text':
                        _parts.append(_c.get('text') or '')
        txt = _ai_strip_think(''.join(_parts))
        if not txt.strip():
            _st = data.get('status') or ''
            _inc = (data.get('incomplete_details') or {}).get('reason') or ''
            return False, ('模型返回了空内容' + (f'（status={_st}' + (f', {_inc}' if _inc else '') + '）' if _st else '')
                           + '。多为 max_output_tokens 太小、推理型模型把额度用在思考上。'), False, None
        try:
            _u = data.get('usage') or {}
            if isinstance(_u, dict):
                _ud = {'model': cfg.get('model'), 'provider': cfg.get('prov_key'),
                       'prompt': int(_u.get('input_tokens') or 0),
                       'completion': int(_u.get('output_tokens') or 0),
                       'total': int(_u.get('total_tokens') or 0)}
                _AI_TL.usage = _ud                          # 2026-09-25：线程里也带一份（后台任务没有请求上下文）
                if has_request_context():
                    g._ai_last_usage = _ud
        except Exception:                                    # noqa: BLE001
            _swallow()
        return True, txt, False, None
    choice = (data.get('choices') or [{}])[0]
    msg = choice.get('message') or {}
    # 推理型模型（DeepSeek-R1 / QwQ 等）会把思考过程单独放在 reasoning_content，
    # 正文放在 content。也有些中转接口把思考塞在 content 里用 <think></think> 包着。
    # 两种都要剥掉——思考过程绝不能当成产出：它会被当作交付物、喂给下一步、
    # 生成 Word/Excel、推送到 IM 群里，一路污染下去。
    txt = _ai_strip_think(msg.get('content') or '')
    # ★ 2026-09-11 现场："把装柜AI / AI智能体 / 数字员工的剩余 token 也展示出来"。
    #   查下来这套系统**从来没记过 token**：接口返回的 usage 只在报错分支被读一次，
    #   成功路径直接丢掉 —— 没有账，谈不上"还剩多少"。这里把它带出去（挂 g，
    #   不改函数签名，免得动到两处调用方），由 _ai_call 按模块落库。
    try:
        _u = data.get('usage') or {}
        if isinstance(_u, dict):
            _ud = {
                'model': cfg.get('model'), 'provider': cfg.get('prov_key'),
                'prompt': int(_u.get('prompt_tokens') or _u.get('input_tokens') or 0),
                'completion': int(_u.get('completion_tokens') or _u.get('output_tokens') or 0),
                'total': int(_u.get('total_tokens') or 0),
            }
            _AI_TL.usage = _ud                              # 2026-09-25：线程里也带一份
            if has_request_context():
                g._ai_last_usage = _ud
    except Exception:                                        # noqa: BLE001
        _swallow()
    if not txt:
        fr = choice.get('finish_reason')
        usage = data.get('usage') or {}
        had_reasoning = bool((msg.get('reasoning_content') or '').strip())
        if had_reasoning or fr == 'length':
            # 之前这里会把 reasoning_content 当答案返回。出发点是"总比空白强"，
            # 但实际结果更糟：用户拿到的是一段"让我们再检查一下…因此最终答复应该是…"
            # 的自言自语，还常常在中途被截断。宁可明确报错，也不能交付这种东西。
            return False, ('模型把输出额度全用在思考过程上了，没有产出正文'
                           + (f'（finish_reason={fr}' if fr else '（')
                           + (f'，已用 {usage.get("completion_tokens")} 个输出 token）'
                              if usage.get('completion_tokens') is not None else '）')
                           + '。这是推理型模型（如 DeepSeek-R1、QwQ）的典型表现。'
                             '解决办法：把「单次回复上限」调大到 8000 以上，'
                             '或在「系统设置 → AI智能体」换成非推理型模型'
                             '（如 deepseek-chat）——数字员工的取数规划和格式化产出'
                             '用非推理模型又快又稳。'), False, None
        return False, ('模型返回了空内容'
                       + (f'（finish_reason={fr}）' if fr else '')
                       + '。常见原因：max_tokens 太小被截断，或提示词触发了内容过滤。'), False, None
    return True, txt, False, None


# ← CRM app.py:61421
def _ai_call_raw(messages, system=None, max_tokens=1500, provider=None, model=None,
                 retries=None, trace=None, source=''):
    """调用所配置的大模型服务；返回 (成功?, 文本或错误信息)。
    支持 OpenAI 兼容接口(DeepSeek/通义/Kimi等)与 Anthropic 原生接口两种格式。
    provider/model：提示词模板可覆盖本次调用的服务商/模型；均留空则完全走全局设置。
    retries：可重试错误(503/429/超时等)的重试次数，留空取系统设置。
    trace：传一个 list 进来的话，会记下实际用了哪家服务商、重试了几次，方便审计日志。"""
    import time as _time
    import random as _random

    def _note(s):
        if trace is not None:
            trace.append(s)

    # 传 source：装柜相关的调用（source 以 container_ 开头）会优先用装柜专用的那组配置
    cfg = _ai_resolve_cfg(provider=provider, model=model, source=source)
    if cfg is None:
        return False, ('尚未配置 API Key。装柜相关功能到「AI智能体设置 → 装柜AI接口」填，'
                       '其余到「系统设置 → AI智能体」填。'
                       if str(source or '').startswith('container_') else
                       '尚未配置 API Key，请到「系统设置 → AI智能体」填写。')
    if not cfg['base']:
        return False, '未填写接口地址（Base URL），请到「系统设置 → AI智能体」补充。'

    # ★ 2026-09-19 现场：日志抓到 84.9 秒的 /api/ai/chat —— 单次超时默认 90 秒，等满就逼近
    #   Cloudflare 100 秒的 524 红线（页面直接报错，用户什么也拿不到）。默认压到 45 秒：
    #   正常回答绝大多数在 10 秒内，45 秒够用；卡住的则早点失败、早点切备用，而不是干等。
    #   仍可在「AI设置 → ai_timeout」按需调大（自建/内网不过 CF 的场景）。
    try:
        timeout = max(15, int(float(get_setting('ai_timeout', '45') or 45)))
    except Exception:
        timeout = 45
    if retries is None:
        try:
            retries = max(0, min(5, int(float(get_setting('ai_retry_max', '2') or 2))))
        except Exception:
            retries = 2

    fb_cfg = None
    if (get_setting('ai_fallback_enabled', '0') or '0') == '1':
        fb_cfg = _ai_resolve_cfg(fallback=True, source=source)

    # 总时间预算：gunicorn 的 --timeout 是 300s，超了 worker 会被杀、前端看到 502。
    # 单次 90s × 3 次 × 主备两家 = 540s，光靠单次超时兜不住，必须有个总闸。
    try:
        budget = max(30, int(float(get_setting('ai_total_budget', '85') or 85)))
    except Exception:
        budget = 85
    # ★ 2026-09-14：「测试连接」用短闸（20s/0 次重试/25s 总预算），否则经 Cloudflare 超 100 秒被掐成 524
    try:
        _ovr_t = getattr(g, '_ai_test_override', None) if has_request_context() else None
        if _ovr_t:
            timeout = int(_ovr_t.get('timeout', timeout))
            retries = int(_ovr_t.get('retries', retries))
            budget = int(_ovr_t.get('budget', budget))
    except Exception:                                        # noqa: BLE001
        _swallow()
    _t_start = _time.time()

    # ★ 2026-09-25：AI 网关（Bifrost 试点）—— 开启时先走网关一次；网关不通 / 出任何错都落回下面原来的直连链路
    try:
        _gw = _ai_gateway_cfg(cfg)
    except Exception:                                        # noqa: BLE001
        _gw = None
    if _gw:
        try:
            _gok, _gtext, _grt, _gra = _ai_call_once(messages, system, max_tokens, _gw, min(timeout, 45))
        except Exception as _ge:                             # noqa: BLE001
            _gok, _gtext = False, str(_ge)[:200]
        if _gok:
            _note('gateway:' + _gw['prov_key'])
            _ai_usage_record(source)
            return True, _gtext
        _note('gateway_fail')
        app.logger.warning('[AI] 网关调用失败，已落回直连：%s' % str(_gtext)[:150])

    last_err = ''
    last_retryable = False
    # 先把主服务商试满（含退避重试），仍不行再整体切备用
    for idx, c in enumerate([cfg] + ([fb_cfg] if fb_cfg else [])):
        is_fb = idx > 0
        for attempt in range(retries + 1):
            # 预算不够再发一次完整请求了就收手，把明确的错误交回去，
            # 而不是让 worker 被 gunicorn 杀掉换来一个没有任何信息的 502。
            if _time.time() - _t_start + timeout > budget and (attempt or is_fb):
                app.logger.warning(f'[AI] 已用满 {budget}s 总预算，停止重试/兜底')
                return False, ((last_err or '调用失败')
                               + f'（已重试至 {budget}s 时间预算上限）')
            ok, text, retryable, retry_after = _ai_call_once(
                messages, system, max_tokens, c, timeout)
            if ok:
                if is_fb:
                    _note(f'fallback:{c["prov_key"]}')
                    app.logger.warning(
                        f'[AI] 主服务商 {cfg["prov_key"]} 不可用，已由备用 '
                        f'{c["prov_key"]}/{c["model"]} 完成本次调用')
                elif attempt:
                    _note(f'retry:{attempt}')
                _ai_usage_record(source)
                return True, text
            last_err, last_retryable = text, retryable
            if not retryable or attempt >= retries:
                break
            # 指数退避 + 抖动。抖动很关键：多 worker / 多定时任务同时被 503 打回时，
            # 没有抖动它们会在同一秒集体重发，等于自己给自己造了一次尖峰。
            delay = retry_after if retry_after else (2 ** attempt) * 1.5
            delay = min(delay, 20) + _random.uniform(0, 0.8)
            app.logger.info(f'[AI] {c["prov_key"]} 第 {attempt + 1} 次失败（可重试），'
                            f'{delay:.1f}s 后重试：{str(text)[:120]}')
            _time.sleep(delay)
        # 只有「服务商不可用」才值得切备用。Key 填错、参数非法、模型返回空内容
        # 这些换一家照样错，切过去只是把一个清楚的报错换成一个模糊的报错，
        # 还顺手把配置问题掩盖掉了——那才是真正难查的故障。
        # ★ 2026-10-14 现场（科士达按品牌拉取 4 次全被拒）：聚合平台按服务器出口地区拒绝 OpenAI / Claude（HTTP 403）——
        #   这不是 Key 填错，是「这条线路在这台服务器上用不了」，换一家（备用服务商，通常是 DeepSeek / 通义这类）就能用，所以也切备用。
        _region_block = '按服务器出口 IP 的地区放行' in str(last_err)
        if not last_retryable and not (_region_block and not is_fb and fb_cfg):
            return False, last_err
        if not is_fb and fb_cfg:
            app.logger.warning(f'[AI] 主服务商 {cfg["prov_key"]} 重试 {retries} 次仍失败，'
                               f'切换备用服务商 {fb_cfg["prov_key"]}')
    if fb_cfg:
        last_err = (last_err or '') + '（主、备用服务商均失败）'
    return False, last_err


# ================================================================
# AI 自动联网：系统自动判断某个问题是否需要外部/实时信息，需要才联网搜索，
# 把结果(带来源链接)喂给模型再作答。默认开启，可在「系统设置 → AI智能体」关闭或换搜索商。
# ================================================================


# ← CRM app.py:73474
@app.route('/api/ai/model_check')
@login_required
def api_ai_model_check():
    """测某个模型此刻能不能用：用该模块的服务商真发一次极小请求（max_tokens=1）。
    ★ 专治 OpenRouter guardrail —— 官方没有"读取白名单"的接口，只能实际试一下：
      被 guardrail 拦 → 明确返回 blocked（带放行链接）；能通 → ok；其它错 → error。"""
    if not (current_user.has_perm('ai.chat') or current_user.role == 'admin'):
        return jsonify(ok=False, msg='无权限'), 403
    _module = (request.args.get('module') or 'ai').strip()
    _model = (request.args.get('model') or '').strip()
    if not _model:
        return jsonify(ok=True, status='skip', msg='没填模型名')
    # ★ 2026-09-21 现场：备用模型选了 …:batch，测试与实际调用都回 HTTP 404
    #   （"This model is only available through the Batch API"）。系统现在统一把
    #   :batch 后缀剥掉再调（见 _ai_clean_model），所以这里也测**剥掉后**的那个，
    #   并明确告诉人：保存后实际用的是标准版，不是 batch 版。
    _batch_note = ''
    if _model.lower().endswith(':batch'):
        _model = _model[:-len(':batch')]
        _batch_note = ('（原填的 :batch 版只能走 Batch API、普通调用必 404；'
                       '已自动按标准版 %s 测试，实际调用也会用它）' % _model)
    _prov_key = ai_module_provider(_module)
    _meta = AI_PROVIDERS.get(_prov_key) or {}
    _fmt = _meta.get('fmt') or 'openai'
    _base = (ai_module_base_url(_module) or _meta.get('base') or '').strip().rstrip('/')
    if _fmt == 'bedrock' and _base:                          # ★ 2026-09-28 Bedrock：真发一次最小的 Converse
        _okb, _txtb, _r, _a = _ai_call_once([{'role': 'user', 'content': 'ping'}], None, 5,
                                            {'prov_key': _prov_key, 'prov': _meta, 'base': _base, 'model': _model,
                                             'key': ai_module_key(_module)}, 20)
        return jsonify(ok=True, status='ok' if _okb else 'error', msg=('可用 ✓' + _batch_note) if _okb else _txtb[:200])
    if _fmt != 'openai' or not _base:
        return jsonify(ok=True, status='skip', msg='该服务商无法在线校验，以实际调用为准')
    # ★ 2026-09-20 现场：测试模型报 403 ToS，删掉「第三方模型余额查询 Key」就好了 ——
    #   原来这里优先用那把**余额查询 Key**，可它和模型调用 Key 往往不是同一把
    #   （权限/额度/限制都不同），于是"实际能调通的模型，测试却报错"。
    #   测的是"这个模型能不能调用"，就必须用**模型调用 Key**；余额查询 Key 只给余额接口用。
    _key = ai_module_key(_module)
    try:
        import urllib.request
        import urllib.error
        _body = json.dumps({'model': _model, 'max_tokens': 1,
                            'messages': [{'role': 'user', 'content': 'ping'}]}).encode('utf-8')
        _hdr = {'Content-Type': 'application/json', 'Accept': 'application/json'}
        if _key:
            _hdr['Authorization'] = 'Bearer ' + _key
        # ★ 2026-09-19：兼容口(OpenRouter/Requesty)按开关也走代理 —— 否则会出现
        #   「实际调用能通、点测试/拉取却报 region 403」的自相矛盾。
        _use_px = (bool(_meta.get('needs_proxy'))
                   or _ai_compat_proxy_on(_prov_key, _base))
        _proxy = (get_setting('ai_proxy', '') or '').strip() if _use_px else ''
        _op = (urllib.request.build_opener(urllib.request.ProxyHandler({'http': _proxy, 'https': _proxy}))
               if _proxy else urllib.request.build_opener())
        _req = urllib.request.Request(_base + '/chat/completions', data=_body, headers=_hdr, method='POST')
        # ★ 2026-09-19：只是 ping 一下看通不通，8 秒足够（现场日志有 15.4 秒的 model_check）。
        with _op.open(_req, timeout=8):
            return jsonify(ok=True, status='ok', msg='可用 ✓' + _batch_note)
    except urllib.error.HTTPError as _he:
        try:
            _det = _he.read().decode('utf-8', 'replace')
        except Exception:                                   # noqa: BLE001
            _det = ''
        if 'guardrail' in _det.lower():
            return jsonify(ok=True, status='blocked',
                           msg='被 OpenRouter guardrail 拦下 —— 去后台放行或换模型：'
                               'https://openrouter.ai/workspaces/default/guardrails')
        # ★ 2026-09-21 现场：403「violation of provider Terms Of Service」/ not available in your region ——
        #   聚合平台按**服务器出口 IP 的地区**放行 OpenAI/Claude 这类模型，本机直连就被上游拒。
        #   解法是把出口换到支持地区（AI 设置 →「出站代理」那张卡），不是换 Key、也不是模型没了。
        _dl = (_det or '').lower()
        if _he.code == 403 and ('terms of service' in _dl or 'not available in your region' in _dl
                                or 'region' in _dl):
            _px_on = _ai_compat_proxy_on(_prov_key, _base)
            _px_set = bool((get_setting('ai_proxy', '') or '').strip())
            if not _px_set:
                _tip = '「出站代理」还没填 —— 填上美国代理地址再测'
            elif not _px_on:
                _tip = ('代理填了但这条请求没走它 —— 到「出站代理」卡勾上'
                        '「第三方聚合平台（OpenRouter / Requesty 等）也走此代理」')
            else:
                _tip = ('已走代理仍被拒 —— 多半是代理出口地区本身不被支持，'
                        '或该模型在你账号下未开通（点「测试代理」看出口 IP）')
            return jsonify(ok=True, status='blocked',
                           msg='上游按地区/ToS 拒绝（HTTP 403）：%s' % _tip)
        if _he.code == 404 and 'no endpoints found' in _dl:
            _why_ne, _sure_ne = _openrouter_no_endpoint_reason(_det)
            if not _sure_ne:
                _why_ne = ('多半是模型名写错，或账号设置（guardrail / 数据策略 / 供应商偏好 /'
                           '价格上限）把它筛掉了 —— 点「拉取可用模型」从清单里选，别手填')
            return jsonify(ok=True, status='blocked',
                           msg='这个模型没有可用 endpoint（HTTP 404）：%s' % _why_ne)
        return jsonify(ok=True, status='error', msg='HTTP %s：%s' % (_he.code, (_det or '')[:160]))
    except Exception as _e:                                 # noqa: BLE001
        return jsonify(ok=True, status='error', msg='测试失败：%s' % type(_e).__name__)


# ← CRM app.py:73569
@app.route('/api/ai/models')
@login_required
def api_ai_models():
    """列出该模块所接服务商**当前可用的全部模型**：直接问各家自己的 /models 接口
    —— OpenAI/DeepSeek/Kimi/千问/OpenRouter 等 OpenAI 兼容口走 GET {base}/models，
    Claude 走 /v1/models。拉不到（无接口/被墙/超时）就回落到该服务商的默认型号，保证下拉不空。
    ★ 这里只负责列出"有哪些型号"；能不能真跑还看权限（OpenRouter 看 guardrail、官方看 Key 是否开通）。"""
    _module = (request.args.get('module') or 'ai').strip()
    if not (current_user.has_perm('ai.chat') or current_user.role == 'admin'
            or (_module == 'lq' and current_user.has_perm('lockquiz.global_cfg'))):   # 家庭答题的看图 AI 也能拉模型清单
        return jsonify(ok=False, msg='无权限'), 403
    _prov_key = ai_module_provider(_module)
    _key_override = None
    if _module == 'lq' and request.args.get('prov') in AI_PROVIDERS:
        # ★ 2026-09-28 现场：「看图模型拉取可用模型没有用」—— 按页面上**刚选、还没保存**的服务商 / 地址拉，不用先保存
        _prov_key = request.args.get('prov')
        _key_override = _lq_ai_key_and_source(_prov_key)[0]
    _meta = AI_PROVIDERS.get(_prov_key) or AI_PROVIDERS.get('deepseek') or {}
    _fmt = _meta.get('fmt') or 'openai'
    _base = ((request.args.get('base') if _key_override is not None else '') or ai_module_base_url(_module)
             or (_lq_ai_shared_base() if _module == 'lq' else '') or _meta.get('base') or '').strip().rstrip('/')
    if _key_override is not None and request.args.get('prov') != ai_module_provider('lq') and not request.args.get('base'):
        _base = (_meta.get('base') or '').rstrip('/')        # 换了服务商又没填地址：用新服务商的默认地址，不沿用旧地址
    _fallback = ([{'id': _meta.get('model'), 'name': _meta.get('model') + '（默认）'}]
                 if _meta.get('model') else [])
    if not _base:
        return jsonify(ok=True, models=_fallback, msg='该服务商没有在线模型列表，模型名请手填')
    # OpenRouter 的余额/查询 Key 可能单独填在费用凭证里；其余用模块调用 Key
    # ★ 2026-09-20：拉模型列表同理 —— 用**模型调用 Key**，不要借余额查询 Key（两者权限不同）。
    _key = ai_module_key(_module)
    if _key_override is not None:                            # 看图 AI 按刚选的服务商拉：用那家实际会用的 Key（仍是模型调用 Key）
        _key = _key_override
    if _fmt == 'bedrock':
        # ★ 2026-09-28「所有模型都加入 AWS 的」：本账号在这个区域能用的全部模型 = 基础模型（ON_DEMAND）+ 推理配置（跨区域 us./eu./apac./global.）
        def _vis_first(ms):                                   # ★ 2026-09-30 看图 AI 拉清单：能看图的排前面，其余标「不能看图」
            if _module != 'lq':
                return ms
            ms = [dict(m, name=m['name'] + ('' if '能看图' in m['name'] or '不能看图' in m['name'] else '（不能看图）')) for m in ms]
            return sorted(ms, key=lambda m: 0 if ('能看图' in m['name'] and '不能看图' not in m['name']) else 1)
        try:
            return jsonify(ok=True, models=_vis_first(_bedrock_models(_base, _key)), msg='' if _module != 'lq' else '看图 AI 要选标了「能看图」的')
        except Exception as _eb:                              # noqa: BLE001
            return jsonify(ok=True, models=_vis_first(_fallback + BEDROCK_PRESET_MODELS),
                           msg='拉不到本账号的清单（%s），先列常用型号；以 Bedrock 控制台「模型访问」里开通的为准' % str(_eb)[:120])
    if _fmt == 'anthropic':
        _url = _base + '/v1/models'
        _hdr = {'x-api-key': _key, 'anthropic-version': '2023-06-01', 'Accept': 'application/json'}
    elif _fmt == 'responses':
        _url = _base + '/v1/models'
        _hdr = {'Authorization': 'Bearer ' + _key, 'Accept': 'application/json'}
    else:                                                    # openai 兼容（含 openrouter/deepseek/kimi/千问）
        _url = _base + '/models'
        _hdr = {'Accept': 'application/json'}
        if _key:
            _hdr['Authorization'] = 'Bearer ' + _key
    try:
        import urllib.request
        # ★ 2026-09-19：兼容口(OpenRouter/Requesty)按开关也走代理 —— 否则会出现
        #   「实际调用能通、点测试/拉取却报 region 403」的自相矛盾。
        _use_px = (bool(_meta.get('needs_proxy'))
                   or _ai_compat_proxy_on(_prov_key, _base))
        _proxy = (get_setting('ai_proxy', '') or '').strip() if _use_px else ''
        _op = (urllib.request.build_opener(urllib.request.ProxyHandler({'http': _proxy, 'https': _proxy}))
               if _proxy else urllib.request.build_opener())
        with _op.open(urllib.request.Request(_url, headers=_hdr, method='GET'), timeout=15) as _r:
            _d = json.loads(_r.read().decode('utf-8', 'replace'))
        _items = _d.get('data') or _d.get('models') or []
        # ★ 2026-09-21 现场（备用服务商 404）：OpenRouter 的列表里混着 `模型名:batch` 变体，
        #   那一份**只能走 /api/v1/batches**，被选中做普通调用必 404。页面原本只有一句红字
        #   提醒，挡不住人手滑选中 —— 既然它永远不能用于这里的调用，就不要放进清单。
        #   （同一个模型的标准版本来就在列表里，不影响可选范围。）
        _items = [_m for _m in _items
                  if not str((_m.get('id') or _m.get('name') or '')
                             if isinstance(_m, dict) else '').lower().endswith(':batch')]
        # ★ 2026-09-20 现场："按最新模型排序，比如 GPT-6 Astra 最新就排最前" ——
        #   原来按 id 字母排，amazon/… 永远在最上面、新模型埋在中间。
        #   OpenRouter 等返回里带 created（模型上线时间戳），按它**倒序**才是真正的"最新在前"；
        #   没有 created 的（部分自建/兼容平台）排在后面，组内仍按 id 稳定排序。
        _raw_models = [_m for _m in _items
                       if isinstance(_m, dict) and (_m.get('id') or _m.get('name'))]

        def _created_of(_m):
            for _k in ('created', 'created_at', 'updated_at'):
                _v = _m.get(_k)
                if isinstance(_v, (int, float)) and _v > 0:
                    return float(_v)
            return -1.0
        _models = [{'id': (_m.get('id') or _m.get('name')),
                    'name': (_m.get('name') or _m.get('id'))}
                   for _m in sorted(_raw_models,
                                    key=lambda m: (-_created_of(m), (m.get('id') or '')))]
        return jsonify(ok=True, models=_models or _fallback)
    except Exception as _e:                                  # noqa: BLE001
        return jsonify(ok=True, models=_fallback,
                       msg='在线列表拉取失败（%s），已给默认型号，可手填完整型号名' % type(_e).__name__)


# ← CRM app.py:114840
def _ai_gateway_cfg(cfg):
    """把一份直连配置改写成"走网关"的配置；网关没开返回 None。"""
    if get_setting('ai_gateway_enabled', '0') != '1' or not cfg:
        return None
    if (cfg.get('prov') or {}).get('fmt') == 'bedrock':     # ★ 2026-09-28 Bedrock 直连（SigV4 / Bedrock Key 网关转不了），不走网关
        return None
    _url = (get_setting('ai_gateway_url', '') or '').strip().rstrip('/') or 'http://ot-bifrost:8080'   # 同一容器网络里用容器名直连
    try:
        _pm = json.loads(get_setting('ai_gateway_prefix_map', '') or '{}')
    except Exception:                                        # noqa: BLE001
        _pm = {}
    _prov = dict(cfg.get('prov') or {})
    _pfx = (_pm.get(cfg.get('prov_key')) or _pm.get(_prov.get('tag')) or _prov.get('tag') or cfg.get('prov_key') or 'openai')
    # ★ 2026-09-25 现场（界面翻译经网关一串失败，模型 openai/gpt-5）：原来一律强转成聊天补全格式，
    #   GPT-5 在聊天补全里不收 max_tokens → 被拒。Responses 格式（OpenAI 直连本来就用它）原样走网关的
    #   /v1/responses；其余（OpenAI 兼容 / Anthropic 格式）走网关的聊天补全。
    _is_resp = _prov.get('fmt') == 'responses'
    _prov['fmt'] = 'responses' if _is_resp else 'openai'
    _mdl = cfg.get('model') or ''
    return {'prov_key': 'bifrost:' + _pfx, 'prov': _prov, 'base': _url if _is_resp else _url + '/v1',
            'model': _mdl if '/' in _mdl else '%s/%s' % (_pfx, _mdl),
            'key': (get_setting('ai_gateway_key', '') or '').strip() or 'bifrost'}


# ← CRM app.py:125930
def _ship_enc(plain):
    """Key 加密存储（PRD 9）：HMAC-SHA256 计数器流 + 随机盐，密钥取 SECRET_KEY；库里只见 enc1: 开头的密文。"""
    import hmac as _h, hashlib as _hl, base64 as _b64
    if not plain:
        return ''
    salt = os.urandom(12)
    k = (app.config.get('SECRET_KEY') or 'ot').encode()
    data = plain.encode('utf-8')
    stream = b''
    i = 0
    while len(stream) < len(data):
        stream += _h.new(k, salt + i.to_bytes(4, 'big'), _hl.sha256).digest()
        i += 1
    ct = bytes(a ^ b for a, b in zip(data, stream))
    tag = _h.new(k, salt + ct, _hl.sha256).digest()[:8]
    return 'enc1:' + _b64.urlsafe_b64encode(salt + tag + ct).decode()


# ← CRM app.py:125948
def _ship_dec(token):
    import hmac as _h, hashlib as _hl, base64 as _b64
    if not token or not str(token).startswith('enc1:'):
        return token or ''
    try:
        raw = _b64.urlsafe_b64decode(str(token)[5:].encode())
        salt, tag, ct = raw[:12], raw[12:20], raw[20:]
        k = (app.config.get('SECRET_KEY') or 'ot').encode()
        if not _h.compare_digest(tag, _h.new(k, salt + ct, _hl.sha256).digest()[:8]):
            k = _LEGACY_SECRET.encode()                       # ★ 2026-10-18 租户换成独立密钥前加密的：用原默认密钥再试
            if not _h.compare_digest(tag, _h.new(k, salt + ct, _hl.sha256).digest()[:8]):
                return ''
        stream = b''
        i = 0
        while len(stream) < len(ct):
            stream += _h.new(k, salt + i.to_bytes(4, 'big'), _hl.sha256).digest()
            i += 1
        return bytes(a ^ b for a, b in zip(ct, stream)).decode('utf-8')
    except Exception:                                        # noqa: BLE001
        return ''


# ═══════════════════════════════════════════════════════════════════════════════
# ↓↓↓ 家庭答题业务（从 CRM app.py 搬过来，CRM 原 116924 行起）
# ═══════════════════════════════════════════════════════════════════════════════
# 家庭答题（锁屏答题 LockQuiz 的网页后台，2026-09-25）
#   现场原话：「手机网页后台集成到目前这个里面，前台布局、后台查看及设置全局服务；
#   再设置奖励机制，答对了可以兑换礼品、零食、积分，都在后台设置 —— 90 分的奖励跟 80 分
#   不一样，跟 70 分又不一样，低于 70 分（含 69 分）没有，必须达到 70 分」。
#
#   两条通道：
#     · 家长：手机/电脑浏览器登录本系统 → 侧栏「家庭答题」（正常的登录、权限、租户授权闸）
#     · 孩子的电脑：/api/lockquiz/*，用配对时下发的**设备密钥**鉴权（不用任何人的账号密码）
#   口径（分数、奖励档位、配置校验）只在 lockquiz_rules.py 一份 —— 见该文件头。
#   数据归属：一个家庭 = 一个 CRM 账号（owner_id）；有 lockquiz.all_family 的人可看全部。
# ═══════════════════════════════════════════════════════════════════════════════
import hmac as _lq_hmac
import lockquiz_rules as LQR
from lq_models import (LqDevice, LqRecord, LqKid, LqPointLog, LqPrize, LqRedeem, LqFamilySetting, LqPhoto, LqVideo, LqUpdate, LqWebSession, LqBook, LqWrong, LqHomework, LqTask, LqCheckin, LqBoot, ZhixuStudentPetDeviceBinding, ZhixuParentStudentLink, ZhixuSchoolStudent, ZhixuSchool, ZhixuSchoolClass, ZhixuStudentPetProfile)
LQ_MEDIA_DIR = os.path.join(app.instance_path, 'lq_media')      # 照片/视频：私有目录，不在公开的 static 下
# ★ 2026-09-28 现场：「拉取的平台目录、下载记录，每次都没了」—— 发版闸门在线上容器里跑 _regress.py，instance/ 就是线上真目录，
#   回归里好几批用完就 rmtree(LQ_SE_DIR / LQ_BOOK_DIR / LQ_BOOK_DRAFTS / LQ_MODEL_DIR)，每发一次版就把平台目录、下载记录、
#   下载的课本、目录草稿、人脸模型全删了。回归在 import app 之前设 OT_LQ_MEDIA_DIR 指向临时目录，家庭答题的文件一律落到那里。
if os.environ.get('OT_LQ_MEDIA_DIR'):
    LQ_MEDIA_DIR = os.environ['OT_LQ_MEDIA_DIR']

LQ_ONLINE_SECONDS = 120          # 电脑每 30 秒同步一次，2 分钟没动静算离线


def _lq_all():
    return current_user.role == 'admin' or current_user.has_perm('lockquiz.all_family')


def _lq_guard(action='view'):
    if not (current_user.role == 'admin' or current_user.has_perm('lockquiz.%s' % action)):
        abort(403)


def _lq_scope(model):
    """列表范围：自己家的；有「查看全部家庭」的看全部。"""
    q = model.query
    return q if _lq_all() else q.filter(model.owner_id == current_user.id)


def _lq_owned(model, oid):
    row = model.query.get_or_404(oid)
    if row.owner_id != current_user.id and not _lq_all():
        abort(404)                   # 别人家的东西：当它不存在（不用 403 暴露「有这么个东西」）
    return row


def _lq_default_reward():
    try:
        _r, _e = LQR.normalize_reward(json.loads(get_setting('lq_reward_default', '') or 'null') or LQR.DEFAULT_REWARD)
        return _r
    except (ValueError, TypeError):
        return LQR.normalize_reward(LQR.DEFAULT_REWARD)[0]


def _lq_reward(owner_id):
    """这个家庭的奖励设置；没自己设过就用全局默认。返回 (设置, 是否自定义)。"""
    row = LqFamilySetting.query.get(owner_id)
    if row and row.reward_json:
        try:
            return LQR.normalize_reward(json.loads(row.reward_json))[0], True
        except (ValueError, TypeError):
            _swallow()
    return _lq_default_reward(), False


def _lq_kid(owner_id, name, create=True):
    name = (name or '').strip()[:40]
    if not name:
        return None
    k = LqKid.query.filter_by(owner_id=owner_id, name=name).first()
    if k is None and create:
        k = LqKid(owner_id=owner_id, name=name, points=0)
        db.session.add(k)
        db.session.flush()
    return k


def _lq_points(kid, delta, kind, note, ref_id=None, by_id=None, allow_debt=False):
    """记一笔积分（唯一入口：余额与流水同时写，不许别处直接改 kid.points）。
    ★ 2026-09-27 欠分：allow_debt 的扣分（如重启罚分）积分不够就扣到 0、差的记成欠分；以后任何加分先还欠分，流水里写明。
    流水的 delta 永远等于余额的实际变化（对账不乱）。"""
    delta, debt = int(delta), int(kid.debt or 0)
    note = note or ''
    if delta > 0 and debt > 0:
        pay = min(delta, debt)
        kid.debt = debt - pay
        note += '（其中 %d 分先还欠分%s）' % (pay, '，还欠 %d 分' % kid.debt if kid.debt else '，欠分已还清')
        delta -= pay
    elif delta < 0 and allow_debt and int(kid.points or 0) < -delta:
        short = -delta - int(kid.points or 0)
        kid.debt = debt + short
        note += '（积分不够，差的 %d 分记成欠分，以后得分先抵扣）' % short
        delta = -int(kid.points or 0)
    kid.points = int(kid.points or 0) + delta
    db.session.add(LqPointLog(owner_id=kid.owner_id, kid_id=kid.id, delta=delta, balance=kid.points,
                              kind=kind, note=note[:200], ref_id=ref_id, created_by_id=by_id))


def _lq_ledger(owner_id, member, n=8):
    """孩子看的积分明细：最近几笔收支 + 最近几次兑换（打卡完成后、答完题都给孩子看）。"""
    kid = _lq_kid(owner_id, member, create=False)
    if kid is None:
        return {'points': 0, 'debt': 0, 'logs': [], 'redeems': []}
    logs = LqPointLog.query.filter_by(kid_id=kid.id).order_by(LqPointLog.id.desc()).limit(n).all()
    reds = LqRedeem.query.filter_by(owner_id=owner_id, kid_id=kid.id).order_by(LqRedeem.id.desc()).limit(5).all()
    return {'points': int(kid.points or 0), 'debt': int(kid.debt or 0),
            'logs': [{'at': l.created_at.strftime('%m-%d %H:%M') if l.created_at else '', 'delta': l.delta,
                      'balance': l.balance, 'note': l.note or ''} for l in logs],
            'redeems': [{'at': r.created_at.strftime('%m-%d %H:%M') if getattr(r, 'created_at', None) else '',
                         'prize': r.prize_name or '', 'cost': r.cost or 0, 'status': r.status or ''} for r in reds]}


def _lq_take_boots(dev, boots):
    """电脑上报的开机时间：去重入库；当天第 (reboot_limit+1) 次起按 reboot_penalty 扣「重启前最后用这台电脑的孩子」。"""
    rw, _c = _lq_reward(dev.owner_id)
    limit, pen = int(rw.get('reboot_limit', 3)), int(rw.get('reboot_penalty', 10))
    acked = []
    for b in (boots or [])[:50]:
        at = str(b or '')[:19]
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}', at):
            continue
        acked.append(at)
        if LqBoot.query.filter_by(device_id=dev.id, boot_at=at).first():
            continue
        day = at[:10]
        nth = LqBoot.query.filter_by(device_id=dev.id, day=day).count() + 1
        last = LqRecord.query.filter(LqRecord.device_id == dev.id, LqRecord.rec_time <= at, LqRecord.member != '') \
            .order_by(LqRecord.rec_time.desc()).first()
        who = last.member if last else ''
        bt = LqBoot(owner_id=dev.owner_id, device_id=dev.id, boot_at=at, day=day, nth=nth, member=who)
        db.session.add(bt)
        if limit and pen and nth > limit and who:
            kid = _lq_kid(dev.owner_id, who)
            _lq_points(kid, -pen, 'reboot', '%s 当天第 %d 次重启电脑（一天超过 %d 次，每次扣 %d 分）' % (day, nth, limit, pen), allow_debt=True)
            bt.penalty = pen
            _pet_violation(dev.owner_id, who)                # ★ 2026-10-23 家长开了「违规时宠物也难过」才降心情（默认不影响宠物）
            _lq_remind(dev.owner_id, '🔁 %s 今天第 %d 次重启电脑，扣了 %s %d 积分' % (dev.name or '电脑', nth, who, pen),
                       '按「重启前最后用这台电脑的孩子」扣；扣错了在「积分与兑换」里手动加回。')
        db.session.commit()
    return acked



def _lq_remind(owner_id, title, detail='', target_type=None, target_id=None):
    # ★ 2026-10-26 独立系统：本系统存一份家长提醒，同时经签名接口推给 CRM 提醒中心（链接直接打开本系统对应页面）
    _lq_notice_add(owner_id, title, detail, target_type, target_id)


def _lq_face_mark(rec, face_dec):
    """★ 2026-11-10「人脸识别有误的问题，需要家长确认了马上就可以开放」：没有积分可发（没到奖励档 / 今天奖励满了 / 奖励没开）
    的那次答题，人脸没认出本人时电脑照样被拦下 —— 原来不进复核列表，家长没处点「是本人」。现在也进复核（暂扣 0 分）。"""
    if face_dec not in ('hold', 'void'):
        return
    rec.points_held = 0
    rec.points = 0
    _v = LQR.FACE_VERDICTS.get(rec.face_verdict or '', rec.face_verdict or '')
    rec.face_review = '待复核' if face_dec == 'hold' else '自动作废'
    rec.reward_note = '人脸判定：%s，电脑没开；%s' % (_v, rec.reward_note or '')
    _lq_face_notify(rec, face_dec)


def _lq_award(rec, face_dec='pass'):
    """一次答题入库后算分、定档、发奖。只在这里发 —— 同步上传、回归都走这一个函数。
    face_dec：人脸核验的处理结论（lockquiz_rules.face_decision）—— hold 暂扣等复核、void 作废。"""
    rec.score = LQR.score_of(rec.correct, rec.wrong)
    # ★ 2026-11-10「三次还不对才需要家长审核」：电脑端答完了、但人脸三次都没认出本人 → 记成「无效（…）」、电脑没开。
    #   原来这里只认「通过」，无效的直接跳过 → 不进人脸复核，家长没处点「是本人」。现在按答完处理，人脸一律暂扣等家长看照片。
    _inv = (rec.result or '').startswith('无效') and rec.member and (rec.correct or rec.wrong)
    if _inv:
        face_dec = face_dec if face_dec in ('hold', 'void') else 'hold'
    else:
        _pet_from_quiz(rec)                                  # ★ 2026-10-23 家庭打卡：答题 → 宠物物资（请求结束后发，幂等；无效的不给）
    if (rec.result != '通过' and not _inv) or not rec.member:
        rec.reward_note = '家长解锁，不计奖励' if rec.result == '家长解锁' else '没有答题，不计奖励'
        return
    rw, _cust = _lq_reward(rec.owner_id)
    if not rw.get('enabled', True):
        rec.reward_note = '奖励未开启'
        _lq_face_mark(rec, face_dec)
        return
    tier = LQR.tier_for(rec.score, rw.get('tiers'))
    if tier is None:
        _low = min([t['min'] for t in rw.get('tiers') or []] or [0])
        rec.reward_note = '%s 分，未达到 %d 分，没有奖励' % (rec.score if rec.score is not None else '-', _low)
        _lq_face_mark(rec, face_dec)
        return
    rec.tier_label = tier.get('label')
    _cap = int(rw.get('daily_cap') or 0)
    if _cap:
        _n = LqRecord.query.filter(LqRecord.owner_id == rec.owner_id, LqRecord.member == rec.member,
                                   LqRecord.rec_time.like(rec.rec_time[:10] + '%'),
                                   LqRecord.tier_label.isnot(None), LqRecord.id != rec.id).count()
        if _n >= _cap:
            rec.reward_note = '今天已奖励 %d 次（上限 %d 次），本次只记分不加奖励' % (_n, _cap)
            _lq_face_mark(rec, face_dec)
            return
    if face_dec in ('hold', 'void'):
        # 人脸存疑：积分先记在 points_held，不进孩子余额；复核「是本人」再补发（奖品档也一并补）
        rec.points_held = int(tier.get('points') or 0)
        rec.points = 0
        _v = LQR.FACE_VERDICTS.get(rec.face_verdict or '', rec.face_verdict or '')
        if face_dec == 'hold':
            rec.face_review = '待复核'
            rec.reward_note = '人脸存疑（%s），%d 积分暂扣，等复核' % (_v, rec.points_held)
        else:
            rec.face_review = '自动作废'
            rec.reward_note = '人脸判定：%s，按自动判断作废本次 %d 积分（可改判）' % (_v, rec.points_held)
        _lq_face_notify(rec, face_dec)
        return
    _lq_grant(rec, tier)


def _lq_grant(rec, tier):
    """把一档奖励真正发下去（积分进余额 + 档位直送的奖品）。首发与复核补发共用这一处。"""
    kid = _lq_kid(rec.owner_id, rec.member)
    _notes = []
    if tier.get('points'):
        rec.points = int(tier['points'])
        _lq_points(kid, rec.points, 'quiz', '%s 答题 %d 分（%s）' % (rec.rec_time[5:16], rec.score, rec.tier_label),
                   ref_id=rec.id)
        _notes.append('+%d 积分' % rec.points)
    if tier.get('prize_id'):
        _pz = LqPrize.query.filter_by(id=tier['prize_id'], owner_id=rec.owner_id, is_active=True).first()
        if _pz and (_pz.stock is None or _pz.stock > 0):
            if _pz.stock is not None:
                _pz.stock -= 1
            db.session.add(LqRedeem(owner_id=rec.owner_id, kid_id=kid.id, prize_id=_pz.id, prize_name=_pz.name,
                                    kind=_pz.kind, cost=0, source='tier', status='待兑现',
                                    note='%d 分直接奖励（%s）' % (rec.score, rec.tier_label)))
            _notes.append('奖励「%s」' % _pz.name)
            _lq_remind(rec.owner_id, '🎁 %s 答了 %d 分，奖励「%s」待兑现' % (kid.name, rec.score, _pz.name),
                       '家庭答题 → 兑换中心 里点「已兑现」')
    rec.reward_note = '，'.join(_notes) or '达到「%s」档' % rec.tier_label


def _lq_face_reviewers(owner_id):
    """人脸存疑推送给谁：本家庭家长 + 有「人脸复核」权限的人（现场：推送后台给管理员判断）。"""
    _ids = {owner_id}
    try:
        for _u in User.query.filter(User.is_active_employee == True).all():   # noqa: E712
            if _u.has_perm('lockquiz.face_review'):
                _ids.add(_u.id)
    except Exception:                                        # noqa: BLE001
        _swallow()
    return _ids


def _lq_face_notify(rec, face_dec):
    _v = LQR.FACE_VERDICTS.get(rec.face_verdict or '', rec.face_verdict or '')
    _t = ('📷 %s 答题人脸存疑（%s），请复核' if face_dec == 'hold' else '📷 %s 答题人脸判定：%s，已自动作废积分') \
        % (rec.member, _v)
    for _uid in _lq_face_reviewers(rec.owner_id):
        _lq_remind(_uid, _t, '%s %s 得分 %s。点「看照片 · 复核」在弹窗里看照片，点「是本人」补发积分，或「不是本人」。'
                   % (rec.rec_time[:16].replace('T', ' '), rec.reason or '', rec.score), target_type='lq_face', target_id=rec.id)


def _lq_face_resolve(rec, is_self, by_id):
    """复核结论：是本人 → 补发暂扣的积分（与首发同一函数）；不是本人 → 维持不发。可以改判（自动作废的也能改）。"""
    if rec.face_review not in ('待复核', '自动作废', '不是本人'):
        return False, '这条记录不需要复核'
    rec.reviewed_by_id, rec.reviewed_at = by_id, get_local_now()
    if not is_self:
        rec.face_review = '不是本人'
        rec.reward_note = '复核：不是本人，本次不发积分'
        return True, '已判定「不是本人」，本次不发积分'
    _held = int(rec.points_held or 0)
    rec.face_review = '是本人'
    if (rec.result or '').startswith('无效'):                # 电脑上判了无效的：家长确认是本人 → 这次答题算通过（统计、打卡跟着算）
        rec.result = '通过'
    rw, _c = _lq_reward(rec.owner_id)
    _tier = next((t for t in rw.get('tiers') or [] if t.get('label') == rec.tier_label), None) \
        or {'points': _held, 'label': rec.tier_label, 'prize_id': None}
    _lq_grant(rec, dict(_tier, points=_held))
    rec.points_held = 0
    rec.reward_note = '复核：是本人，' + (rec.reward_note or '')
    return True, '已判定「是本人」，补发 %d 积分' % _held


LQ_FACE_UNLOCK_HOURS = 6


def _lq_face_unlock(rec):
    """★ 2026-11-10「是本人复核后需要打开电脑，其次按照设置好的时间设置使用时间，到了锁屏」：
    这次答题当时被判无效（电脑没开）→ 家长看照片确认是本人 → 让那台电脑像「答题通过」一样打开：
    下发 face_ok_at（心跳 2 秒内到），电脑端照答题通过处理（记这个时段已完成、从现在起算可用时长），
    之后照常按家长设的时段 / 可用时长 / 定时答题到点锁屏。太早的记录（超过 6 小时）不远程开，免得翻旧账把电脑打开。"""
    dev = db.session.get(LqDevice, rec.device_id) if rec.device_id else None
    if dev is None:
        return ''
    if rec.created_at and (get_local_now() - rec.created_at).total_seconds() > LQ_FACE_UNLOCK_HOURS * 3600:
        return '（这条是 %d 小时前的，没有远程打开电脑）' % LQ_FACE_UNLOCK_HOURS
    cfg = _lq_cfg(dev)
    cfg['face_ok_at'] = time.time()
    cfg['face_ok_member'] = rec.member or ''
    _lq_save_cfg(dev, cfg)
    _um = int(cfg.get('unlock_minutes') or 0)
    return '，「%s」电脑几秒内打开（%s，到点自动锁屏；不在开放时段就还是休息）' % (dev.name or '孩子', ('可用 %d 分钟' % _um) if _um else '按开放时段')


def _lq_can_see_photos(owner_id):
    return current_user.id == owner_id or current_user.has_perm('lockquiz.face_review')


def _lq_save_photos(rec, shots):
    """电脑上传的照片（base64 JPEG）落盘。只收真 JPEG、单张 ≤ 300KB、每次最多 6 张。"""
    import base64 as _b64
    _dir = os.path.join(LQ_MEDIA_DIR, 'photos', str(rec.owner_id))
    _n = 0
    for _i, _sh in enumerate((shots or [])[:6]):
        try:
            _raw = _b64.b64decode((_sh.get('b64') or '').encode('ascii'), validate=True)
        except (ValueError, TypeError, AttributeError):
            continue
        if not _raw.startswith(b'\xff\xd8') or len(_raw) > 300 * 1024:
            continue
        os.makedirs(_dir, exist_ok=True)
        _p = os.path.join(_dir, '%d_%d.jpg' % (rec.id, _i))
        with open(_p, 'wb') as _f:
            _f.write(_raw)
        try:
            _conf = float(_sh.get('conf')) if _sh.get('conf') is not None else None
        except (TypeError, ValueError):
            _conf = None
        db.session.add(LqPhoto(owner_id=rec.owner_id, record_id=rec.id, taken_at=str(_sh.get('at') or '')[:19],
                               verdict=str(_sh.get('verdict') or '')[:12], conf=_conf, path=_p))
        _n += 1
    return _n


def _lq_purge_photos(owner_id, limit=100):
    """照片超过保留天数就删（文件 + 记录）。挂在同步里顺手做，每次最多删 limit 张。"""
    try:
        _days = max(1, int(get_setting('lq_photo_days', '30') or 30))
    except ValueError:
        _days = 30
    _cut = get_local_now() - timedelta(days=_days)
    for _ph in LqPhoto.query.filter(LqPhoto.owner_id == owner_id, LqPhoto.created_at < _cut).limit(limit).all():
        try:
            os.remove(_ph.path)
        except OSError:
            _swallow()
        db.session.delete(_ph)


def _lq_redeem_create(owner_id, kid, prize, source, client_ref=None, by_id=None):
    """兑换：扣积分、扣库存、生成待兑现单。返回 (ok, 说明)。
    ★ 2026-09-25 现场：「如果是电脑使用时间，兑换后直接打开电脑」—— 孩子在电脑上兑换「电脑时间」自动兑现
      （扣分即放行，家长只收告知）；iPad 上苹果不允许程序放行，仍要家长在 iPhone 上批准。"""
    if prize is None or prize.owner_id != owner_id or not prize.is_active:
        return False, '这个奖品不存在或已下架'
    if prize.stock is not None and prize.stock <= 0:
        return False, '「%s」已经兑完了' % prize.name
    if int(kid.points or 0) < int(prize.cost or 0):
        return False, '积分不够：需要 %d，现在只有 %d' % (prize.cost, kid.points or 0)
    if prize.stock is not None:
        prize.stock -= 1
    r = LqRedeem(owner_id=owner_id, kid_id=kid.id, prize_id=prize.id, prize_name=prize.name, kind=prize.kind,
                 cost=int(prize.cost or 0), source=source, status='待兑现', client_ref=client_ref)
    db.session.add(r)
    db.session.flush()
    if r.cost:
        _lq_points(kid, -r.cost, 'redeem', '兑换「%s」' % prize.name, ref_id=r.id, by_id=by_id)
    if source == 'pc' and prize.kind == 'screen' and prize.minutes:
        _lq_redeem_finish(r, True, by_id)              # 电脑时间：自动兑现，电脑马上放行（电脑端本地也已先放行）
        _lq_remind(owner_id, '⏱ %s 用 %d 积分兑换了 %d 分钟电脑时间（已自动生效）' % (kid.name, r.cost, prize.minutes),
                   '不同意的话：家庭答题 → 积分与兑换，手工把积分加回去，并在电脑页点「恢复」。')
    elif source == 'pad' and prize.kind == 'screen':
        _lq_remind(owner_id, '📱 %s 用 %d 积分兑换了 %s 分钟 iPad 时间，请批准' % (kid.name, r.cost, prize.minutes or '?'),
                   '在你的 iPhone「设置 → 屏幕使用时间」里批准孩子的延长请求，然后在「积分与兑换」点「已兑现」。')
    elif source in ('pc', 'pad'):
        _lq_remind(owner_id, '🎁 %s 申请兑换「%s」（%d 积分）' % (kid.name, prize.name, r.cost),
                   '积分已先扣下。家庭答题 → 兑换中心：给了东西点「已兑现」，不同意点「拒绝」（积分自动退回）。')
    return True, '已兑换「%s」，扣 %d 积分，剩 %d' % (prize.name, r.cost, kid.points)


def _lq_cfg(dev):
    try:
        return json.loads(dev.config_json or '{}') or {}
    except ValueError:
        return {}


def _lq_save_cfg(dev, cfg):
    """改了电脑配置就升版本号：电脑下次同步发现版本变了就整份拉下来。"""
    dev.config_json = json.dumps(cfg, ensure_ascii=False)
    dev.config_version = int(dev.config_version or 0) + 1


def _lq_redeem_finish(r, approve, by_id):
    if r.status != '待兑现':
        return False, '这张单已经是「%s」了' % r.status
    r.done_at, r.done_by_id = get_local_now(), by_id
    if approve:
        r.status = '已兑现'
        if r.kind == 'screen' and r.prize_id:
            _pz = LqPrize.query.get(r.prize_id)
            _min = int((_pz.minutes if _pz else 0) or 0)
            if _min:
                # 电脑时间：给这个孩子出现过的每台电脑都放行 N 分钟（从现在起算）
                _until = time.time() + _min * 60
                for _d in LqDevice.query.filter_by(owner_id=r.owner_id, is_active=True).all():
                    _c = _lq_cfg(_d)
                    if any((m.get('name') == (r.kid.name if r.kid else '')) for m in _c.get('members') or []):
                        _c['remote_override_until'] = max(float(_c.get('remote_override_until') or 0), _until)
                        _lq_save_cfg(_d, _c)
                return True, '已兑现：%s 可以用电脑 %d 分钟（电脑半分钟内生效）' % (r.kid.name if r.kid else '', _min)
        return True, '已兑现「%s」' % r.prize_name
    r.status = '已拒绝'
    if r.prize_id:
        _pz = LqPrize.query.get(r.prize_id)
        if _pz and _pz.stock is not None:
            _pz.stock += 1
    if r.cost and r.kid:
        _lq_points(r.kid, r.cost, 'refund', '「%s」未兑现，退回积分' % r.prize_name, ref_id=r.id, by_id=by_id)
    return True, '已拒绝，%d 积分已退回' % (r.cost or 0)


def _lq_public_base():
    _u = (get_setting('lq_public_url', '') or '').strip().rstrip('/')
    return _u or request.url_root.rstrip('/')


def _lq_online(dev):
    return bool(dev.last_seen and (get_local_now() - dev.last_seen).total_seconds() <= LQ_ONLINE_SECONDS)


# ─────────────── 电脑端接口（设备密钥鉴权，不走登录） ───────────────
def _lq_api_err(msg, code=400):
    payload = {'ok': False, 'error': msg}
    if has_request_context() and getattr(g, 'lq_reauth_required', False):
        reason = str(getattr(g, 'lq_reauth_reason', 'account_security_changed'))
        payload['reauth_required'] = True
        payload['reauth_reason'] = reason
        payload['next_action'] = 'contact_admin' if reason == 'account_disabled' else 're-pair'
    return jsonify(**payload), code


@app.route('/api/lockquiz/pair', methods=['POST'])
def lq_api_pair():
    """电脑用家长在网页上生成的配对码换设备密钥（配对码一次有效、30 分钟过期）。"""
    if not _license_ok('lockquiz.view'):
        return _lq_api_err('本系统未开通「智能学习中心」模块', 403)
    d = request.get_json(silent=True) or {}
    code = (d.get('code') or '').strip().upper().replace(' ', '').replace('-', '')
    if len(code) != 8:
        return _lq_api_err('配对码是 8 位')
    dev = LqDevice.query.filter_by(pair_code=code, is_active=True).first()
    if dev is None or not dev.pair_expires or dev.pair_expires < get_local_now():
        return _lq_api_err('配对码不对或已过期：请在网页「智能学习中心 → 电脑远程管控」里重新生成', 404)
    owner = db.session.get(User, dev.owner_id) if dev.owner_id else None
    if not owner or not owner.is_active:
        return _lq_api_err('所属账号已停用，不能完成设备配对', 403)
    raw = LQR.new_device_key()
    dev.prev_key_hash = dev.key_hash or dev.prev_key_hash        # 旧密钥留到电脑用上新密钥为止（见 _lq_device_auth）
    dev.key_hash, dev.pair_code, dev.pair_expires = LQR.key_hash(raw), None, None
    dev.owner_security_revision = int(owner.security_revision or 1)
    dev.hostname = (d.get('hostname') or '')[:80]
    dev.client_version = (d.get('client_version') or '')[:20]
    dev.last_seen, dev.last_ip = get_local_now(), request.headers.get('X-Forwarded-For', request.remote_addr)
    if not dev.config_json and isinstance(d.get('config'), dict):
        _lq_save_cfg(dev, d['config'])          # 第一次配对：以电脑上现有的设置为起点
    db.session.commit()
    audit('create', 'lockquiz', target='device:%s' % dev.id, detail='电脑配对成功：%s（%s）' % (dev.name, dev.hostname))
    return jsonify(ok=True, device_id=dev.id, key=raw, name=dev.name, version=dev.config_version or 0)


def _lq_wrong_add(owner_id, member, grade, qd, ok, retry_key=None, at=None):
    """错题本唯一入口：答错 → 进本/次数+1；错题重练答对 → 连对+1，连对够了算已掌握（规则在 lockquiz_rules）。
    ★ 2026-10-16 间隔复习：同一天（20 小时内）反复答对只算一次；答对后按 1→2→4→7→15 天再出；掌握后 30 天抽查，答错退回。
    at：这次作答的时间（电脑端同步上来的记录用记录里的时间，不用服务器收到的时间）。"""
    now = at or get_local_now()
    key = retry_key or LQR.qkey(qd.get('subject'), qd.get('text') or qd.get('q'), qd.get('answer'))
    w = LqWrong.query.filter_by(owner_id=owner_id, member=member, qkey=key).first()
    if w is None:
        if ok:
            return None
        w = LqWrong(owner_id=owner_id, member=member, qkey=key, wrong_times=0, right_streak=0, mastered=False)
        db.session.add(w)
    if not ok:
        _full = {k: qd.get(k) for k in ('subject', 'answer', 'options', 'explain', 'hint', 'lesson', 'unit_key', 'unit', 'ordered')}
        _full['text'] = qd.get('text') or qd.get('q')
        if _full.get('text') and _full.get('answer') is not None and (not w.q_json or _full.get('explain')):
            w.q_json = json.dumps(_full, ensure_ascii=False)
        w.subject, w.grade, w.unit = (qd.get('subject') or w.subject), (grade or w.grade), (qd.get('unit') or w.unit or '')[:80]
        w.last_wrong_at = now
    if ok and w.last_right_at and not w.mastered and abs((now - w.last_right_at).total_seconds()) < LQR.SR_SAME_DAY_H * 3600:
        w.updated_at = now                                   # 同一天又答对一次：不算连对，复习时间不变
        return w
    _was = bool(w.mastered)
    w.wrong_times, w.right_streak, w.mastered = LQR.wrong_update(w.wrong_times, w.right_streak, ok)
    w.interval_d = LQR.sr_next(w.interval_d, ok)
    if ok:
        w.last_right_at = now
        w.due_at = now + timedelta(days=(LQR.SR_MASTER_RECHECK_D * (2 if _was else 1)) if w.mastered else w.interval_d)
        # ★ 2026-10-23 家庭打卡二期「错题复习喂宠」：错题隔天重做答对 → 宠物智慧果 + 经验（每天最多 5 次）
        _pet_defer(owner_id, member, 'review', ('rv:%s:%s:%s' % (owner_id, key, now.strftime('%Y%m%d')))[:64], day=now.strftime('%Y-%m-%d'))
    else:
        w.due_at = now
    w.updated_at = now
    return w


def _lq_rec_time(s):
    """电脑端记录时间（ISO 字符串）→ datetime；解析不了或在未来就用现在。"""
    try:
        t = datetime.strptime(str(s)[:19], '%Y-%m-%dT%H:%M:%S')
        return t if t <= get_local_now() else get_local_now()
    except (TypeError, ValueError):
        return None


def _lq_wrong_due(owner_id, member, limit=40):
    """该复习的错题（错得多、错得近的在前），电脑同步下发 / iPad 开局装进来。
    ★ 2026-10-16 间隔复习：没掌握的 → 到了复习时间（或刚答错 / 被家长重置）才出；已掌握的 → 到 30 天抽查时间再出一次。"""
    out = []
    now = get_local_now()
    due = db.or_(db.and_(LqWrong.mastered.isnot(True),
                         db.or_(LqWrong.due_at.is_(None), LqWrong.due_at <= now, db.func.coalesce(LqWrong.right_streak, 0) == 0)),
                 db.and_(LqWrong.mastered.is_(True), LqWrong.due_at.isnot(None), LqWrong.due_at <= now))
    for w in LqWrong.query.filter(LqWrong.owner_id == owner_id, LqWrong.member == member, due) \
            .order_by(LqWrong.mastered, LqWrong.wrong_times.desc(), LqWrong.last_wrong_at.desc()).limit(limit).all():
        try:
            d = json.loads(w.q_json or '{}')
        except ValueError:
            continue
        if d.get('text') and d.get('answer') is not None:
            d.update(key=w.qkey, wrong_times=w.wrong_times or 0, hard=(w.wrong_times or 0) >= LQR.HARD_TIMES)
            out.append(d)
    return out


def _lq_video_for(owner_id, q):
    """这道题有没有讲解视频：按课本单元（书键:单元键）或拼读课挂的。"""
    keys = [k for k in (q.get('unit_key'), q.get('lesson')) if k]
    if not keys:
        return None
    return LqVideo.query.filter(LqVideo.owner_id == owner_id, LqVideo.is_active == True,     # noqa: E712
                                LqVideo.lesson_key.in_(keys)).order_by(LqVideo.id).first()


def _lq_device_auth():
    """电脑端接口的设备鉴权（唯一实现）：X-LQ-Device + X-LQ-Key，密钥只比哈希。"""
    try:
        _did = int(request.headers.get('X-LQ-Device') or 0)
    except ValueError:
        _did = 0
    dev = LqDevice.query.get(_did) if _did else None
    _key = request.headers.get('X-LQ-Key') or ''
    if dev is None or not dev.is_active or not _key:
        return None
    owner = db.session.get(User, dev.owner_id) if dev.owner_id else None
    if not owner:
        return None
    if not owner.is_active:
        g.lq_reauth_required = True
        g.lq_reauth_reason = 'account_disabled'
        return None
    if int(dev.owner_security_revision or 1) != int(owner.security_revision or 1):
        g.lq_reauth_required = True
        g.lq_reauth_reason = 'account_security_changed'
        return None
    _h = LQR.key_hash(_key)
    if dev.key_hash and _lq_hmac.compare_digest(dev.key_hash, _h):
        if dev.prev_key_hash:                       # 电脑已经用上新密钥：旧的这才作废
            dev.prev_key_hash = None
            db.session.commit()
        return dev
    # ★ 2026-10-15 现场「电脑端配对保存了过段时间就清空，然后离线」：重新配对时服务器立刻换了新密钥、旧的作废，
    #   可电脑那边（家长设置没以管理员身份运行）新密钥存不进去 → 同步服务拿旧密钥被拒 → 离线。
    #   现在旧密钥一直有效，直到电脑第一次用新密钥同步；删除设备才立即全部作废。
    if dev.prev_key_hash and _lq_hmac.compare_digest(dev.prev_key_hash, _h):
        return dev
    return None


_SCHOOL_PET_VIEW_SALT = 'zhixu-lockquiz-school-pet-view-v1'


def _school_pet_view_serializer():
    return URLSafeTimedSerializer(app.secret_key, salt=_SCHOOL_PET_VIEW_SALT)


def _lq_school_pet_snapshot(dev):
    """Read-only school pet snapshot for parent-authorized PC members; never mutates pet state."""
    if not dev or not dev.is_active or dev.kind != 'pc':
        return {}
    owner = db.session.get(User, dev.owner_id) if dev.owner_id else None
    if not owner or owner.role != 'parent' or not owner.is_active:
        return {}
    configured_names = {
        str(member.get('name') or '').strip()[:40]
        for member in (_lq_cfg(dev).get('members') or [])
        if isinstance(member, dict) and str(member.get('name') or '').strip()
    }
    if not configured_names:
        return {}
    bindings = ZhixuStudentPetDeviceBinding.query.filter_by(
        device_id=dev.id, owner_user_id=dev.owner_id
    ).all()
    result = {}
    for binding in bindings:
        if binding.member_name not in configured_names:
            continue
        link = ZhixuParentStudentLink.query.filter_by(
            parent_user_id=dev.owner_id, school_id=binding.school_id,
            student_id=binding.student_id, status='active'
        ).first()
        if not link or not link.parent or link.parent.role != 'parent' or not link.parent.is_active:
            continue
        student = ZhixuSchoolStudent.query.filter_by(
            id=binding.student_id, school_id=binding.school_id, status='active'
        ).first()
        if not student or student.guardian_consent_revoked_at is not None:
            continue
        school = ZhixuSchool.query.filter_by(
            id=binding.school_id, status='active'
        ).first()
        classroom = ZhixuSchoolClass.query.filter_by(
            id=student.class_id, school_id=binding.school_id, status='active'
        ).first()
        if not school or not classroom:
            continue
        pet = ZhixuStudentPetProfile.query.filter_by(
            student_id=student.id, school_id=school.id
        ).first()
        if not pet:
            continue
        view_token = _school_pet_view_serializer().dumps({
            'device_id': int(dev.id), 'binding_id': int(binding.id)})
        result[binding.member_name] = {
            'pet_name': str(pet.pet_name or '小伙伴')[:40],
            'pet_code': str(pet.pet_code or 'cat')[:24],
            'level': max(1, min(50, int(pet.level or 1))),
            'experience': max(0, int(pet.experience or 0)),
            'updated_at': pet.updated_at.isoformat() if pet.updated_at else '',
            'view_url': url_for('lq_api_school_pet_view', token=view_token, _external=True),
        }
    return result


@app.route('/api/lockquiz/pet-view/<token>', methods=['GET'])
def lq_api_school_pet_view(token):
    """Short-lived, read-only 3D companion view for an explicitly parent-authorized LockQuiz PC member."""
    try:
        claims = _school_pet_view_serializer().loads(token, max_age=900)
        device_id = int(claims.get('device_id') or 0)
        binding_id = int(claims.get('binding_id') or 0)
    except (BadSignature, TypeError, ValueError):
        abort(403)
    if not device_id or not binding_id:
        abort(403)
    dev = db.session.get(LqDevice, device_id)
    if not dev or not dev.is_active or dev.kind != 'pc':
        abort(403)
    owner = db.session.get(User, dev.owner_id) if dev.owner_id else None
    if not owner or owner.role != 'parent' or not owner.is_active:
        abort(403)
    binding = ZhixuStudentPetDeviceBinding.query.filter_by(
        id=binding_id, device_id=dev.id, owner_user_id=owner.id
    ).first()
    if not binding:
        abort(403)
    link = ZhixuParentStudentLink.query.filter_by(
        parent_user_id=owner.id, school_id=binding.school_id,
        student_id=binding.student_id, status='active'
    ).first()
    if not link or not link.parent or link.parent.role != 'parent' or not link.parent.is_active:
        abort(403)
    student = ZhixuSchoolStudent.query.filter_by(
        id=binding.student_id, school_id=binding.school_id, status='active'
    ).first()
    if not student or student.guardian_consent_revoked_at is not None:
        abort(403)
    school = ZhixuSchool.query.filter_by(id=binding.school_id, status='active').first()
    classroom = ZhixuSchoolClass.query.filter_by(
        id=student.class_id, school_id=binding.school_id, status='active'
    ).first()
    if not school or not classroom:
        abort(403)
    pet = ZhixuStudentPetProfile.query.filter_by(
        student_id=student.id, school_id=school.id
    ).first_or_404()
    code_map = {'cat': 'ragdoll', 'fox': 'fox', 'panda': 'panda',
                'rabbit': 'bunny', 'unicorn': 'unicorn', 'whale': 'dolphin',
                'dragon': 'azure', 'deer': 'fawn'}
    look = LQP2.look3d(code_map.get(pet.pet_code, 'ragdoll'),
                       max(1, min(50, int(pet.level or 1))), True, False, '', {}, 'happy')
    emoji_map = {'cat': '🐱', 'fox': '🦊', 'panda': '🐼', 'rabbit': '🐰',
                 'unicorn': '🦄', 'whale': '🐳', 'dragon': '🐉', 'deer': '🦌'}
    response = make_response(render_template('lockquiz_school_pet_view.html',
        pet_name=str(pet.pet_name or '小伙伴')[:40],
        pet_code=pet.pet_code, pet_level=max(1, min(50, int(pet.level or 1))),
        pet_experience=max(0, int(pet.experience or 0)),
        pet_emoji=emoji_map.get(pet.pet_code, '🐾'), pet_look3d=look))
    response.headers['Cache-Control'] = 'no-store, private'
    response.headers['Referrer-Policy'] = 'no-referrer'
    return response


# ─────────── 英语视频课：跟读检测 + 真人老师视频（2026-09-29 现场）───────────
# 「轮到你大声跟我说的时候，需要听小孩读检测是否准确，不准确需要纠正」→ 跟读检测用阿里百炼（通义）语音识别（用户选定）。
#   密钥不放孩子电脑上：电脑录音传到这里，CRM 用家庭答题看图 AI / AI 智能体里配的通义 Key 调 qwen3-asr-flash（OpenAI 兼容口，音频 base64），
#   按 LQR.read_check 判对错，记账进「家庭答题·看图 AI」（来源 lq_asr）。
# 「英语视频课应该需要视频，展示口语的发声、对话」→ 课前先放同步课堂里这个单元的真人老师视频（签名播放页，电脑用 Edge 展台全屏打开）。
LQ_ASR_BASE = 'https://dashscope.aliyuncs.com/compatible-mode/v1'


def _lq_asr_cfg(auto=True):
    """语音识别用的配置：通义（qwen）的 Key —— 看图 AI 自己填的、或 AI 智能体里配过通义的那档。没有返回 None。"""
    key = (get_setting('lq_ai_key', '') or '').strip() if ai_module_provider('lq') == 'qwen' else ''
    for _m, _pk, _kk, _label in ([] if key else _LQ_KEY_TIERS):   # 看图 AI 不是通义：借 AI 智能体里配了通义的那档
        try:
            if ai_module_provider(_m) == 'qwen' and (ai_module_key(_m) or '').strip():
                key = ai_module_key(_m).strip()
                break
        except Exception:                                    # noqa: BLE001
            continue
    if not key:
        return None
    base = (get_setting('lq_ai_base_url', '') or '').strip() if ai_module_provider('lq') == 'qwen' else ''
    if 'dashscope' not in base:
        base = LQ_ASR_BASE
    return {'prov_key': 'qwen', 'prov': AI_PROVIDERS['qwen'], 'base': base.rstrip('/'),
            'model': _lq_model('asr') if auto else 'qwen3-asr-flash', 'key': key}


# ★ 2026-11-09 现场「模型无法下拉选择，正常比如我需要生成图像，或者表情，系统自动拉取对应模型，然后输出内容，而不是这种固定的」——
#   每种用途（看图 / 手写识别 / 文字讲解 / 语音识别 / 朗读 / 生成图像 / 改图 / 老师视频）一张候选表（按好用、便宜排），
#   系统拿这把通义 Key 拉一次「能用的模型清单」（6 小时刷新），自动选清单里有的第一个；家长在设置页下拉可以改（改了以家长为准）。
#   清单里本来就不列的（生成图像 / 朗读 / 视频这类不是聊天模型）就按候选表第一个；调用报「模型不存在」时自动换下一个。
LQ_MODEL_PURPOSES = [
    # (用途, 名称, 用在哪, 候选（第一个 = 默认）, 下拉里列哪些（正则）)
    ('vision', '看图', 'AI 改作业、读课本、打卡识别', ['qwen-vl-max', 'qwen-vl-max-latest', 'qwen3-vl-plus', 'qwen-vl-plus', 'qwen2.5-vl-72b-instruct', 'qwen2.5-vl-32b-instruct'], r'vl|omni|vision'),
    ('ocr', '手写识别', '听写 / 默写手写的字', ['qwen-vl-ocr-latest', 'qwen-vl-ocr', 'qwen-vl-max', 'qwen-vl-plus'], r'ocr|vl'),
    ('text', '文字讲解', '问老师、单词卡、AI 出题讲解', ['qwen-plus', 'qwen-plus-latest', 'qwen3-max', 'qwen-turbo', 'qwen-max'], r'^qwen(?!.*(vl|ocr|asr|tts|audio|omni|coder|math|image|mt))'),
    ('asr', '语音识别', '跟读打分、说答案、问老师语音', ['qwen3-asr-flash', 'qwen-audio-asr', 'qwen-audio-turbo'], r'asr|audio|paraformer'),
    ('tts', '朗读', '听写读音、讲题朗读、AI 老师配音', ['qwen3-tts-flash', 'qwen-tts', 'qwen-tts-latest'], r'tts'),
    ('image', '生成图像 / 表情', '宠物形象、节日装扮、表情、AI 老师形象', ['wanx2.1-t2i-turbo', 'wan2.2-t2i-flash', 'wanx2.1-t2i-plus', 'qwen-image'], r't2i|qwen-image(?!-edit)|wanx|wan2'),
    ('image_edit', '改图', '照片变卡通、宠物换装', ['wanx2.1-imageedit', 'qwen-image-edit'], r'imageedit|image-edit'),
    ('video', '老师视频', 'AI 老师讲课视频（照片 + 声音 → 视频）', ['emo-v1'], r'^emo'),
]
_LQ_MP = {p[0]: p for p in LQ_MODEL_PURPOSES}


def _lq_models_list(refresh=False):
    """这把通义 Key 现在能用的模型 id 清单（OpenAI 兼容口 /models，存起来 6 小时刷新）。→ (ids, 拉取时间, 出错说明)。"""
    try:
        c = json.loads(get_setting('lq_models_cache', '') or '{}') or {}
    except ValueError:
        c = {}
    cfg = _lq_asr_cfg(False)
    if cfg is None:
        return [], '', '还没有通义（阿里百炼）的 Key'
    fp = hashlib.sha1(cfg['key'].encode()).hexdigest()[:10]
    if not refresh and c.get('fp') == fp and time.time() - float(c.get('t') or 0) < 6 * 3600:
        return c.get('ids') or [], c.get('at') or '', c.get('err') or ''
    if os.environ.get('OT_REGRESS'):
        return c.get('ids') or [], c.get('at') or '', ''
    ids, err = [], ''
    try:
        import urllib.request as _ur
        req = _ur.Request(cfg['base'] + '/models', headers={'Authorization': 'Bearer ' + cfg['key'], 'Accept': 'application/json'})
        with _ur.build_opener().open(req, timeout=15) as r:
            d = json.loads(r.read().decode('utf-8', 'replace'))
        ids = sorted({str(m.get('id') or '') for m in (d.get('data') or []) if isinstance(m, dict) and m.get('id')})
    except Exception as e:                                   # noqa: BLE001
        err = '拉模型清单没成功（%s），先按默认用' % str(e)[:80]
        ids = c.get('ids') or [] if c.get('fp') == fp else []
    c = {'fp': fp, 't': time.time(), 'at': get_local_now().strftime('%m-%d %H:%M'), 'ids': ids, 'err': err}
    set_setting('lq_models_cache', json.dumps(c, ensure_ascii=False))
    try:
        db.session.commit()
    except Exception:                                        # noqa: BLE001
        db.session.rollback()
    return ids, c['at'], err


def _lq_model_auto(purpose, ids=None):
    """不看家长手选，系统自动挑：候选表里清单有的第一个；清单里一个都没有（这类模型清单不列）→ 候选第一个。"""
    p = _LQ_MP[purpose]
    ids = _lq_models_list()[0] if ids is None else ids
    have = set(ids or [])
    return next((m for m in p[3] if m in have), p[3][0])


def _lq_model(purpose):
    """这个用途现在用哪个模型：家长手选的 > 自动匹配。"""
    if purpose == 'vision':
        v = (get_setting('lq_ai_vision_model', '') or '').strip()
        if v or ai_module_provider('lq') != 'qwen':
            return v or LQ_VISION_DEFAULTS.get(ai_module_provider('lq'), 'qwen-vl-max')
    v = (get_setting('lq_model:' + purpose, '') or '').strip()
    if purpose == 'asr':
        v = v or (get_setting('lq_asr_model', '') or '').strip()
    if purpose == 'text':
        v = v or (get_setting('lq_ask_model', '') or '').strip()
    return v or _lq_model_auto(purpose)


def _lq_model_candidates(purpose, first=None):
    """调用报「模型不存在」时依次换着试：先现在选的，再候选表里清单有的，最后候选表其余的。"""
    p = _LQ_MP[purpose]
    have = set(_lq_models_list()[0])
    out = []
    for m in [first or _lq_model(purpose)] + [m for m in p[3] if m in have] + list(p[3]):
        if m and m not in out:
            out.append(m)
    return out


def _lq_model_rows():
    """设置页「各用途用的模型」表：每行 用途 / 用在哪 / 现在用的 / 自动会选的 / 手选的 / 下拉选项 / 状态。"""
    ids, at, err = _lq_models_list()
    have = set(ids)
    rows = []
    for key, name, use, cands, rx in LQ_MODEL_PURPOSES:
        manual = (get_setting('lq_ai_vision_model' if key == 'vision' else 'lq_model:' + key, '') or '').strip()
        if key == 'asr':
            manual = manual or (get_setting('lq_asr_model', '') or '').strip()
        if key == 'text':
            manual = manual or (get_setting('lq_ask_model', '') or '').strip()
        auto = _lq_model_auto(key, ids)
        opts = [m for m in cands if m in have] + sorted(m for m in ids if re.search(rx, m) and m not in cands)
        listed = any(re.search(rx, m) for m in ids)
        if not listed:
            opts = list(cands)
        for m in [manual] if manual and manual not in opts else []:
            opts.insert(0, m)
        if not ids:
            st = ('warn', '还没拉到清单，先按默认用')
        elif manual and listed and manual not in have:
            st = ('bad', '这把 Key 的清单里没有「%s」，会报「模型不存在」—— 改回「自动匹配」' % manual)
        elif not listed:
            st = ('info', '这类模型清单里不列，按默认用；报「模型不存在」会自动换下一个')
        else:
            st = ('ok', '清单里有，能用')
        rows.append({'key': key, 'name': name, 'use': use, 'manual': manual, 'auto': auto, 'now': manual or auto, 'opts': opts[:120], 'st': st})
    return {'rows': rows, 'n': len(ids), 'at': at, 'err': err}


def _lq_model_missing(err):
    t = str(err or '').lower()
    return ('model' in t and ('not exist' in t or 'not found' in t or 'does not exist' in t or 'invalidparameter' in t)) or '模型不存在' in t


@app.route('/api/lockquiz/asr', methods=['POST'])
def api_lockquiz_asr():
    """电脑端跟读检测：{expect: 该读的英文, audio: WAV 的 base64} → {ok, pass, score, wrong, heard}。没配通义 Key 回 ok=false（电脑端退回不检测）。"""
    dev = _lq_device_auth()
    if dev is None:
        return jsonify(ok=False, error='设备未配对或密钥不对'), 401
    d = request.get_json(silent=True) or {}
    audio = str(d.get('audio') or '')
    if not audio or len(audio) > 3 * 1024 * 1024:
        return jsonify(ok=False, error='没收到录音或录音太长'), 400
    cfg = _lq_asr_cfg()
    if cfg is None:
        return jsonify(ok=False, error='CRM 还没配置阿里百炼（通义）的 Key：家庭答题 → 全局设置 → 看图 AI 选通义并填 Key（或 AI 智能体里配通义）')
    ok, text, _r, _a = _lq_ai_call([{'role': 'user', 'content': [
        {'type': 'input_audio', 'input_audio': {'data': 'data:audio/wav;base64,' + audio}}]}], 200, cfg, 30, 'asr')
    if not ok:
        return jsonify(ok=False, error=('语音识别失败：%s' % text)[:200])
    res = LQR.read_check(str(d.get('expect') or ''), (text or '').strip())
    return jsonify(ok=True, **res)


def _lq_scv_sig(owner, exp, aid):
    return _lq_scp_sig(owner, exp, 'scv:' + aid)


@app.route('/lq/scv/<int:owner>/<int:exp>/<sig>/<aid>')
def lq_sync_video_page(owner, exp, sig, aid):
    """电脑端英语视频课用的真人老师视频页（签名、6 小时有效；不用登录）。"""
    import hmac as _hmv
    from flask import Response
    if exp < time.time() or not _hmv.compare_digest(sig, _lq_scv_sig(owner, exp, aid)):
        return Response('链接无效或已过期', status=403, mimetype='text/plain')
    try:
        vids, err = _lq_sync_video_urls(aid, owner), ''
    except Exception as e:                                   # noqa: BLE001
        vids, err = [], str(e)[:200]
    title = (_lq_sync_read('d_' + re.sub(r'[^0-9a-fA-F-]', '', aid)[:40]) or {}).get('title', '')
    return render_template('lockquiz/sync_play.html', title=title or '同步课堂', err=err, vids=vids, next_url='', pos=-1, total=0, diag_url='', cache_url='', live_url='', platform_url='', protected=False, aiv_mp4='', aiv_why='')


# ─────────── 英语视频课：AI 生成老师讲课视频（2026-09-29 现场：「同步课堂没有对应的视频，那么 AI 自动生成」）───────────
# 用户定：模型用 EMO（悦动人像，比 wan2.2-s2v 便宜约 8 成）、每月上限 100 元、密钥和 AI 智能体用同一把（北京地域的通义 Key）；家长不用设置。
# 流程（每个单元只生成一次、存服务器、以后反复放）：
#   讲解稿（单元名 + 单词读一遍说意思 + 句子读一遍说意思，≤550 字）→ qwen3-tts-flash 读成音频（返回临时公网地址）
#   → 老师形象图（没有就用通义万相画一张卡通老师；家长可上传替换）经 emo-detect-v1 检测拿到脸部框
#   → emo-v1 异步生成口型视频 → 轮询 → 下载 MP4 存 lq_media/aivideo/ → 电脑 / 网页用签名地址播放。
#   开生成前按字数估时长 × 单价预估费用，本月花费 + 预估超过上限就不生成（那个单元照旧上跟读课）。
LQ_AIV_DIR = os.path.join(LQ_MEDIA_DIR, 'aivideo')
LQ_DS_BASE = 'https://dashscope.aliyuncs.com'
LQ_AIV_PRICE = 0.16                  # 元 / 秒（EMO 3:4 画幅的公开价；按实际时长记账，价目变了在设置里改 lq_aiv_price）


def _ds_http(key, method, path, body=None, is_async=False, timeout=60, oss=False):
    """百炼（DashScope 原生接口）一次 HTTP 调用 —— 家庭答题 AI 老师视频、AI 创作共用这一份。返回 JSON。
    oss=True：输入里有 oss:// 临时文件（_ds_upload 传上去的），要带 X-DashScope-OssResourceResolve。"""
    import urllib.request as _urd
    import urllib.error as _ued
    hdr = {'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'}
    if is_async:
        hdr['X-DashScope-Async'] = 'enable'
    if oss:
        hdr['X-DashScope-OssResourceResolve'] = 'enable'
    req = _urd.Request(LQ_DS_BASE + path, data=json.dumps(body).encode('utf-8') if body is not None else None, method=method, headers=hdr)
    try:
        with _urd.build_opener().open(req, timeout=timeout) as r:
            return json.loads(r.read().decode('utf-8', 'replace'))
    except _ued.HTTPError as e:
        raise RuntimeError('百炼 HTTP %s：%s' % (e.code, e.read().decode('utf-8', 'replace')[:200]))


def _ds_upload(key, data, filename, model):
    """★ 2026-11-10 现场「任务失败：InvalidParameter HTTPSConnectionPool(host='lq.aikstar.com', port=443): Read timed out」——
    原来给万相改图 / 老师视频的是本站公网地址，要阿里的服务器回头来拉；本站在 Cloudflare 后面（国内访问慢、443 还转了一道），
    阿里那边 10 秒拉不下来就失败。改成先把文件传到百炼自带的临时存储（48 小时自动删），给 oss:// 地址，阿里内网直接读。
    返回 'oss://…'。调用时要带 X-DashScope-OssResourceResolve（_ds_http(oss=True)；_lq_ds 看到 oss:// 会自动带）。"""
    import urllib.request as _urd
    import urllib.parse as _upa
    import uuid as _uu
    req = _urd.Request(LQ_DS_BASE + '/api/v1/uploads?action=getPolicy&model=' + _upa.quote(model),
                       headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'})
    with _urd.build_opener().open(req, timeout=30) as r:
        pol = (json.loads(r.read().decode('utf-8', 'replace')) or {}).get('data') or {}
    if not pol.get('upload_host'):
        raise RuntimeError('百炼临时存储拿不到上传凭证：%s' % str(pol)[:160])
    okey = '%s/%s' % (pol['upload_dir'].rstrip('/'), re.sub(r'[^A-Za-z0-9._-]', '_', filename)[-60:] or 'f.bin')
    fields = [('OSSAccessKeyId', pol['oss_access_key_id']), ('Signature', pol['signature']), ('policy', pol['policy']),
              ('x-oss-object-acl', pol.get('x_oss_object_acl', 'private')), ('x-oss-forbid-overwrite', pol.get('x_oss_forbid_overwrite', 'true')),
              ('key', okey), ('success_action_status', '200')]
    bd = '----lq' + _uu.uuid4().hex
    body = b''.join(('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n' % (bd, k, v)).encode('utf-8') for k, v in fields)
    body += ('--%s\r\nContent-Disposition: form-data; name="file"; filename="%s"\r\nContent-Type: application/octet-stream\r\n\r\n'
             % (bd, okey.rsplit('/', 1)[-1])).encode('utf-8') + data + ('\r\n--%s--\r\n' % bd).encode('utf-8')
    up = _urd.Request(pol['upload_host'], data=body, method='POST', headers={'Content-Type': 'multipart/form-data; boundary=' + bd})
    with _urd.build_opener().open(up, timeout=120) as r:
        r.read()
    return 'oss://' + okey


def _lq_ds_file(data_or_path, filename, model):
    """家庭答题：本地文件 / 字节 → 百炼临时存储 oss:// 地址（没 Key 抛错）。"""
    key = (_lq_asr_cfg(False) or {}).get('key')
    if not key:
        raise RuntimeError('没有通义（阿里百炼）的 Key')
    if isinstance(data_or_path, str):
        with open(data_or_path, 'rb') as f:
            data_or_path = f.read()
    return _ds_upload(key, data_or_path, filename, model)


def _ds_wait(call, task_id, timeout_s=1200, interval=10, beat=None):
    """轮询百炼异步任务到结束（call = 各模块自己的调用函数）。返回 output（SUCCEEDED，带 _usage）或抛错。beat：每轮回调一次（记心跳）。"""
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        d = call('GET', '/api/v1/tasks/' + task_id)
        o = d.get('output') or {}
        if o.get('task_status') == 'SUCCEEDED':
            return dict(o, _usage=d.get('usage') or {})
        if o.get('task_status') in ('FAILED', 'CANCELED', 'UNKNOWN'):
            raise RuntimeError('任务失败：%s %s' % (o.get('code', ''), o.get('message', '')))
        if beat:
            beat(o.get('task_status') or '')
        time.sleep(interval)
    raise RuntimeError('生成超时')


_NO_EMOJI_RE = re.compile('[\U0001F000-\U0001FAFF\U0001F1E6-\U0001F1FF\u2600-\u27BF\u2B00-\u2BFF\u2190-\u21FF\u25A0-\u25FF'
                          '\u2300-\u23FF\u3030\u303D\u3297\u3299\uFE0F\u200D\u20E3\U000E0020-\U000E007F]')


def no_emoji(text):
    """★ 2026-11-08「语音播放会把表情也会说出来」：送去朗读前去掉表情和装饰符号（😀 ⭐ ✔ 🔊 ▶ …）。"""
    return re.sub(r'\s{2,}', ' ', _NO_EMOJI_RE.sub(' ', str(text or ''))).strip()


def _ds_tts(call, text, voice='Cherry'):
    """百炼语音合成（qwen3-tts-flash）→ 音频地址。AI 老师视频、数字人口播共用。"""
    text = no_emoji(text)
    tts = call('POST', '/api/v1/services/aigc/multimodal-generation/generation',
               {'model': 'qwen3-tts-flash', 'input': {'text': text, 'voice': voice or 'Cherry', 'language_type': 'Auto'}})
    audio = ((tts.get('output') or {}).get('audio') or {}).get('url')
    if not audio:
        raise RuntimeError('语音合成没返回音频：%s' % str(tts)[:160])
    return audio


def _ds_emo_detect(call, image_url):
    """EMO 人像检测：返回 (face_bbox, ext_bbox)；不合格抛错（说明换什么样的图）。"""
    d = call('POST', '/api/v1/services/aigc/image2video/face-detect',
             {'model': 'emo-detect-v1', 'input': {'image_url': image_url}, 'parameters': {'ratio': '1:1'}})
    o = d.get('output') or {}
    if not o.get('check_pass'):
        raise RuntimeError('人像图没通过检测（%s）：换一张正面、脸清楚的半身像' % (o.get('message') or o.get('code') or '不合格'))
    return o['face_bbox'], o['ext_bbox']


def _ds_emo_video(call, wait, image_url, audio_url, face_bbox, ext_bbox):
    """EMO 数字人视频（人像 + 音频 → 开口说话）。返回 (视频地址, output)。"""
    t = call('POST', '/api/v1/services/aigc/image2video/video-synthesis', {
        'model': 'emo-v1', 'input': {'image_url': image_url, 'audio_url': audio_url, 'face_bbox': face_bbox, 'ext_bbox': ext_bbox},
        'parameters': {'style_level': 'normal'}}, is_async=True)
    o = wait(t['output']['task_id'])
    vurl = (o.get('results') or {}).get('video_url') if isinstance(o.get('results'), dict) else \
        (((o.get('results') or [{}])[0]).get('video_url') or o.get('video_url'))
    return vurl, o


def _lq_ds(method, path, body=None, is_async=False, timeout=60):
    """调百炼（DashScope 原生接口）。返回 JSON。回归里替换。
    ★ 2026-11-09：请求里写的是某个用途的默认模型（生成图像 wanx… / 朗读 qwen3-tts… / 文字 qwen-plus …）→ 换成这个用途现在选的模型
    （家长手选的 > 按清单自动匹配）；报「模型不存在 / 没开通」就自动换下一个候选再试（最多 4 个）。"""
    key = (_lq_asr_cfg(False) or {}).get("key")
    if not key:
        raise RuntimeError('没有通义（阿里百炼）的 Key：AI 智能体里配一档通义，或家庭答题看图 AI 选通义')
    oss = 'oss://' in json.dumps(body or {}, ensure_ascii=False)[:20000]     # 传的是百炼临时存储里的文件 → 要带解析头
    pur = None
    if isinstance(body, dict) and body.get('model'):
        pur = next((p[0] for p in LQ_MODEL_PURPOSES if p[0] != 'vision' and body['model'] in p[3]), None)
    if not pur:
        return _ds_http(key, method, path, body, is_async, timeout, oss=oss)
    first = _lq_model(pur) if body['model'] == _LQ_MP[pur][3][0] else body['model']
    last = None
    fam = body['model'][:3]                                  # 只在同一家族里换（wan… 和 qwen… 的接口格式不一样，混着换必错）
    for m in [x for x in _lq_model_candidates(pur, first) if x[:3] == fam][:4] or [body['model']]:
        try:
            return _ds_http(key, method, path, dict(body, model=m), is_async, timeout, oss=oss)
        except RuntimeError as e:
            if not _lq_model_missing(e):
                raise
            last = e
            app.logger.info('[模型自动匹配] %s 用不了（%s），换下一个', m, str(e)[:120])
    raise last


def _lq_ds_task(task_id, timeout_s=1200):
    """轮询异步任务到结束。返回 output（SUCCEEDED）或抛错。"""
    return _ds_wait(lambda *a, **k: _lq_ds(*a, **k), task_id, timeout_s, 0 if app.config.get('LQ_HW_SYNC') else 10)


def _lq_aiv_script(book, unit):
    """讲解稿（≤550 字，tts 单次上限 600）：英语按单词 + 句子（中英双语）；其它科目按这一课的字词 / 要点，让 AI 写成 1~2 分钟口语讲解。
    ★ 2026-10-01「没有的（加密课 / 平台没有）做 AI 老师视频」—— 不只英语，数学 / 语文 / 科学…都能出，前提是这本书读过目录（有内容）。"""
    subj = book.get('subject', '')
    words = []
    for w in (unit.get('words') or '').split(';'):
        m = re.fullmatch(r'\s*([^=]+?)\s*=\s*(.+?)\s*(?:@\d+)?\s*', w or '')
        if m:
            words.append((m.group(1), re.sub(r'[（(][^）)]*[）)]', '', m.group(2).split('；')[0]).strip()))
    sents = [(x[0], x[1]) for x in unit.get('sents') or [] if isinstance(x, (list, tuple)) and len(x) >= 2]
    sents += [(r['s'], r.get('zh', '')) for r in unit.get('read') or [] if r.get('s') and (r['s'], r.get('zh', '')) not in sents]
    if subj == '英语':
        parts = ['Hello, boys and girls! 今天我们学习 %s。' % unit.get('title', '')]
        if words:
            parts.append('先学单词。')
            parts += ['%s，%s。%s。' % (en, zh, en) for en, zh in words]
        if sents:
            parts.append('再学句子。')
            parts += ['%s %s。' % (en, zh) for en, zh in sents]
        parts.append('Great job! 现在跟着老师一起读吧！')
        out = ''
        for p_ in parts:
            if len(out) + len(p_) > 550:
                break
            out += p_
        return out
    # 其它科目：把这一课的字词 / 词语交给 AI，写成给小学生听的口语讲解；AI 没配或没内容时用兜底稿
    chars = (unit.get('chars') or unit.get('words') or '')
    kp = '、'.join(dict.fromkeys(re.split(r'[;；,，\s]+', re.sub(r'[=@][^;；]*', '', chars)))) if chars else ''
    if not kp and unit.get('topics'):                        # 数学等程序出题的单元没有字词，用题型中文名当要点
        import lq_questions as _LQQk
        _tn = getattr(_LQQk, '_TOPIC_NAMES', {}) if hasattr(_LQQk, '_TOPIC_NAMES') else {}
        try:
            import lq_textbooks as _TBk
            _tn = dict(getattr(_TBk, 'TOPIC_NAMES', {}), **_tn)
        except Exception:                                    # noqa: BLE001
            _swallow()
        kp = '、'.join(_tn.get(t, t) for t in unit.get('topics') if t != 'review')
    kp = '、'.join([x for x in kp.split('、') if x][:20])
    base = '同学们好！今天我们一起学习%s《%s》。' % (subj, unit.get('title', ''))
    cfg = _lq_hw_cfg()
    if cfg is not None and (kp or unit.get('title')):
        prompt = ('你是小学%s老师，给三年级学生讲这一课。课题：《%s》。这一课的%s：%s。\n'
                  '写一段 350~480 字的口语讲解：先一句话引入，再把要点一个一个讲清楚（举小学生懂的例子），最后一句鼓励的话。'
                  '直接输出讲解词本身，不要分点、不要标题、不要旁白提示。') % (subj, unit.get('title', ''), '生字 / 词语' if subj == '语文' else '知识点 / 要点', kp or unit.get('title'))
        ok, text, _r, _a = _lq_ai_call([{'role': 'user', 'content': [{'type': 'text', 'text': prompt}]}], 900, cfg, 60, 'aivscript')
        text = re.sub(r'\s+', '', text or '') if ok else ''
        if ok and len(text) >= 80:
            return (base + text)[:550]
    if kp:
        return (base + '这一课的重点有：%s。我们一个一个认真学，把每个都记牢。加油！' % kp)[:550]
    return (base + '我们把课本翻到这一课，跟着老师一句一句读、一个一个认，学完就都会啦。加油！')[:550]


def _lq_aiv_key(book_key, unit_title):
    import hashlib as _hlv
    return _hlv.sha1(('%s|%s' % (book_key, unit_title)).encode('utf-8')).hexdigest()[:16]


def _lq_aiv_state(h):
    try:
        with open(os.path.join(LQ_AIV_DIR, h + '.json'), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _lq_aiv_save(h, d):
    os.makedirs(LQ_AIV_DIR, exist_ok=True)
    with open(os.path.join(LQ_AIV_DIR, h + '.json.tmp'), 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(os.path.join(LQ_AIV_DIR, h + '.json.tmp'), os.path.join(LQ_AIV_DIR, h + '.json'))


def _lq_aiv_cap():
    try:
        return float(get_setting('lq_aiv_cap', '100') or 100)
    except ValueError:
        return 100.0


def _lq_aiv_spent(month=None):
    try:
        d = json.loads(get_setting('lq_aiv_spend', '') or '{}')
    except ValueError:
        d = {}
    return float(d.get(month or get_local_now().strftime('%Y-%m')) or 0)


def _lq_aiv_add_spend(yuan):
    m = get_local_now().strftime('%Y-%m')
    setting_json_update('lq_aiv_spend', lambda d: d.__setitem__(m, round(float(d.get(m) or 0) + float(yuan), 2)))


def _lq_aiv_public_base():
    """百炼 / 电脑要能从公网访问的地址（后台任务里没有请求，只能用设置里填的）。"""
    _b = (get_setting('lq_public_url', '') or get_setting('site_url', '') or '').strip().rstrip('/')
    return _b or (request.url_root.rstrip('/') if has_request_context() else '')   # 电脑端要绝对地址（Edge 打开）


def _lq_aiv_file_url(name, hours=24):
    """lq_media/aivideo 里的文件 → 公网签名地址（给百炼拉老师图 / 给电脑放视频）。"""
    exp = int(time.time()) + hours * 3600
    # 后台生成任务里没有请求上下文，url_for 用不了 —— 路径自己拼（和 lq_aiv_file 路由一致）
    return _lq_aiv_public_base() + '/lq/aivf/%d/%s/%s' % (exp, _lq_scp_sig(0, exp, 'aiv:' + name), name)


def _lq_aiv_src(name):
    """给百炼的老师形象图：先传百炼临时存储（oss://，阿里内网读，不经 Cloudflare）；传不上去再退回本站签名地址。"""
    try:
        return _lq_ds_file(os.path.join(LQ_AIV_DIR, name), name, 'emo-v1')
    except Exception as e:                                   # noqa: BLE001
        app.logger.info('[AI 老师视频] 老师图传百炼临时存储没成功，改给本站地址：%s', str(e)[:160])
        return _lq_aiv_file_url(name, 2)


@app.route('/lq/aivf/<int:exp>/<sig>/<name>')
def lq_aiv_file(exp, sig, name):
    import hmac as _hma
    from flask import Response, send_file as _sfa
    if exp < time.time() or not _hma.compare_digest(sig, _lq_scp_sig(0, exp, 'aiv:' + name)) or not re.fullmatch(r'[\w.]{1,60}', name):
        return Response('链接无效或已过期', status=403, mimetype='text/plain')
    p = os.path.join(LQ_AIV_DIR, name)
    if not os.path.exists(p):
        abort(404)
    return _sfa(p, max_age=3600, conditional=True)


@app.route('/lq/aiv/<int:exp>/<sig>/<h>')
def lq_aiv_page(exp, sig, h):
    """电脑英语视频课用的 AI 老师视频播放页（签名、不用登录）。"""
    import hmac as _hmp
    from flask import Response
    if exp < time.time() or not _hmp.compare_digest(sig, _lq_scp_sig(0, exp, 'aivp:' + h)):
        return Response('链接无效或已过期', status=403, mimetype='text/plain')
    st = _lq_aiv_state(h)
    if st.get('status') != 'done':
        abort(404)
    src = url_for('lq_aiv_file', exp=exp, sig=_lq_scp_sig(0, exp, 'aiv:' + h + '.mp4'), name=h + '.mp4')
    return render_template('lockquiz/sync_play.html', title='AI 老师 · %s' % st.get('unit', ''), err='', vids=[[src]],
                           next_url='', pos=-1, total=0, diag_url='', cache_url='', live_url='', platform_url='', protected=False, aiv_mp4='', aiv_why='')


def _lq_aiv_avatar():
    """老师形象：家长上传的 / 之前画好的；都没有就用通义万相画一张卡通老师。检测过关后记下脸部框。返回 dict。"""
    try:
        av = json.loads(get_setting('lq_aiv_avatar', '') or '{}')
    except ValueError:
        av = {}
    if av.get('file') and av.get('face_bbox') and os.path.exists(os.path.join(LQ_AIV_DIR, av['file'])):
        return av
    os.makedirs(LQ_AIV_DIR, exist_ok=True)
    if not (av.get('file') and os.path.exists(os.path.join(LQ_AIV_DIR, av['file']))):
        t = _lq_ds('POST', '/api/v1/services/aigc/text2image/image-synthesis', {
            'model': 'wanx2.1-t2i-turbo',
            'input': {'prompt': '一位亲切微笑的年轻女英语老师，正面半身像，看着镜头，嘴巴自然闭合，干净的浅色教室背景，明亮柔和的光线，卡通插画风格，高清'},
            'parameters': {'size': '1024*1024', 'n': 1}}, is_async=True)
        o = _lq_ds_task(t['output']['task_id'], 300)
        img = ((o.get('results') or [{}])[0]).get('url')
        import urllib.request as _uri
        with _uri.urlopen(img, timeout=60) as r, open(os.path.join(LQ_AIV_DIR, 'avatar.png'), 'wb') as f:
            f.write(r.read())
        av = {'file': 'avatar.png', 'src': 'ai'}
    _fb, _eb = _ds_emo_detect(lambda *a_, **k_: _lq_ds(*a_, **k_), _lq_aiv_src(av['file']))
    av.update(face_bbox=_fb, ext_bbox=_eb)
    set_setting('lq_aiv_avatar', json.dumps(av))
    return av


def _lq_aiv_job(h, book_key, unit_title):
    with app.app_context():
        st = _lq_aiv_state(h)
        try:
            book = _lq_all_books().get(book_key) or {}
            unit = next((u for u in book.get('units') or [] if u.get('title') == unit_title), None)
            if not unit:
                # ★ 2026-10-03 修：同步课传进来的是「课名」（观察简单的立体积木），不是课本「单元名」（一 观察物体）——
                #   原来按单元名精确找，永远找不到、生成直接失败。改按课名 / 单元名模糊对到课本单元，讲解稿标题用课名。
                st_ = st.get('ctx_unit') or ''
                _u2 = _lq_sync_unit_for(book, unit_title, st_)
                unit = dict(_u2, title=unit_title) if _u2 else ({'title': unit_title} if book else None)
            if not unit:
                raise RuntimeError('课本里没有这个单元')
            script = _lq_aiv_script(book, unit)
            est = round(len(script) / 4.0 * float(get_setting('lq_aiv_price', '') or LQ_AIV_PRICE), 2)   # 中英混读约 4 字 / 秒
            if _lq_aiv_spent() + est > _lq_aiv_cap():
                st.update(status='over_budget', err='本月 AI 视频费用快到上限（已花 %.2f 元 / 上限 %.0f 元，这节预计 %.2f 元）'
                          % (_lq_aiv_spent(), _lq_aiv_cap(), est))
                return _lq_aiv_save(h, st)
            if not _lq_aiv_public_base():
                raise RuntimeError('系统设置里没填对外地址（百炼要从公网拉老师图）')
            st.update(status='running', stage='读课文', est=est)
            _lq_aiv_save(h, st)
            audio = _ds_tts(lambda *a_, **k_: _lq_ds(*a_, **k_), script)
            st.update(stage='准备老师形象')
            _lq_aiv_save(h, st)
            av = _lq_aiv_avatar()
            st.update(stage='生成视频（几分钟）')
            _lq_aiv_save(h, st)
            vurl, o = _ds_emo_video(lambda *a_, **k_: _lq_ds(*a_, **k_), lambda tid: _lq_ds_task(tid), _lq_aiv_src(av['file']), audio,
                                    av['face_bbox'], av['ext_bbox'])
            import urllib.request as _urv
            with _urv.urlopen(vurl, timeout=300) as r, open(os.path.join(LQ_AIV_DIR, h + '.mp4.part'), 'wb') as f:
                for chunk in iter(lambda: r.read(1 << 20), b''):
                    f.write(chunk)
            os.replace(os.path.join(LQ_AIV_DIR, h + '.mp4.part'), os.path.join(LQ_AIV_DIR, h + '.mp4'))
            secs = float((o.get('_usage') or {}).get('video_duration') or (o.get('_usage') or {}).get('duration') or len(script) / 4.0)
            cost = round(secs * float(get_setting('lq_aiv_price', '') or LQ_AIV_PRICE), 2)
            _lq_aiv_add_spend(cost)
            try:
                _log_ai_call('lq_aivideo', 'AI 老师视频：%s %s（%.0f 秒，约 %.2f 元）' % (book.get('title', ''), unit_title, secs, cost),
                             [{'role': 'user', 'content': script}], None, True, '视频 %.0f 秒' % secs, 0,
                             usage={'provider': 'qwen', 'model': 'emo-v1'})
            except Exception:                                # noqa: BLE001
                _swallow()
            st.update(status='done', stage='', secs=secs, cost=cost, done_at=get_local_now().strftime('%Y-%m-%d %H:%M'))
        except Exception as e:                               # noqa: BLE001
            st.update(status='failed', err=str(e)[:200], failed_at=time.time())
        _lq_aiv_save(h, st)


def _lq_aiv_for(book_key, unit_title, ctx_unit=''):
    """这个单元的 AI 老师视频：生成好了返回 (播放页地址, '')；没有就（没超预算时）开始生成，返回 ('', 说明)。"""
    h = _lq_aiv_key(book_key, unit_title)
    st = _lq_aiv_state(h)
    if st.get('status') == 'done' and os.path.exists(os.path.join(LQ_AIV_DIR, h + '.mp4')):
        exp = int(time.time()) + 6 * 3600
        return _lq_aiv_public_base() + url_for('lq_aiv_page', exp=exp, sig=_lq_scp_sig(0, exp, 'aivp:' + h), h=h), ''
    if st.get('status') == 'running' and time.time() - float(st.get('beat') or st.get('started') or 0) < 1800:
        return '', 'AI 老师视频正在生成（%s），下次上课就有' % st.get('stage', '')
    if st.get('status') == 'failed' and time.time() - float(st.get('failed_at') or 0) < 6 * 3600:
        return '', 'AI 老师视频生成失败：%s（6 小时后自动再试）' % st.get('err', '')
    if st.get('status') == 'over_budget' and st.get('month') == get_local_now().strftime('%Y-%m'):
        return '', st.get('err', '')
    _lq_aiv_save(h, {'status': 'running', 'stage': '排队', 'book': book_key, 'unit': unit_title, 'started': time.time(),
                     'month': get_local_now().strftime('%Y-%m'), 'ctx_unit': ctx_unit})
    _lq_sync_bg(_lq_aiv_job, h, book_key, unit_title)
    return '', '同步课堂里没有这一课，正在用 AI 生成老师讲课视频（约几分钟），下次上课就有'


# ─────────── 每日 AI 老师课（2026-10-25 现场：「AI 老师视频的课程也可以；需要自动生成，每天课程不一样，根据系统的书本出作业，就跟每天出题一样的」）───────────
# 口径和每天出题一致：按孩子课本进度（日期估页码）找正在学的单元 → lq_daily.pick 把单元切成几份、每天讲一份（单词 / 句子 / 生字 / 古诗 / 知识点轮换 + 上单元复习）
# → 逐页语音合成 + 程序画课件 → ffmpeg 合成 MP4（lq_media/aivideo/d<键>.mp4）。只花语音合成的钱（几分钱一节），所以每天都能出；
# 每天 05:20 给所有孩子提前做好当天的课，孩子点「看课」时没做好就当场做（一两分钟）。60 天没用的自动删。家庭答题全局设置 lq_daily_lesson=0 可关。
LQ_DAILY_KEEP_DAYS = 60


def _lq_daily_on():
    """默认开（全局设置 lq_daily_lesson=0 关）；回归环境默认关，免得别的批次看课时去调真的语音合成 —— 测它的批次自己打开。"""
    return ((get_setting('lq_daily_lesson', '') or '') or ('0' if os.environ.get('OT_REGRESS') else '1')) != '0'


def _lq_daily_target(m, bc):
    """(课本键, 课本, 正在学的单元, 上一单元) —— 和每天出题同一套进度；没课本 / 空目录返回 None。"""
    import lq_textbooks as _TBd
    import lq_questions as LQQd
    k = (bc or {}).get('book')
    b = _lq_all_books().get(k) if k else None
    units = [u for u in (b or {}).get('units') or [] if u.get('title')]
    if not units:
        return None
    with _LQ_ENGINE_LOCK:
        LQQd.PROGRESS = LQR.progress_value(m.get('progress') or 'auto', get_local_now().date())
        try:
            learned, _ah = _TBd.unit_sets(k, LQQd.book_page(bc, k), 0)
        except Exception:                                    # noqa: BLE001
            learned = []
    cur = learned[-1].get('title') if learned else ''
    i = next((j for j, u in enumerate(units) if u.get('title') == cur), None)
    if i is None:
        i = next((j for j, u in enumerate(units) if cur and _lq_title_match(u.get('title', ''), cur)), 0)
    return k, b, units[i], (units[i - 1] if i > 0 else None)


def _lq_daily_get(k, b, unit, prev, start=True):
    """今天这本书的 AI 老师课：做好了 status=done；没做就（start 时）后台开做。返回 dict（h / part / parts / status / why / secs / items / pk）。"""
    import lq_daily as LD
    day_no = get_local_now().date().toordinal()
    pk = LD.pick(k, b, unit, prev, day_no)
    h = LD.key_of(k, unit.get('title', ''), pk['part'], pk.get('variant', ''))
    st = _lq_aiv_state('d' + h)
    base = {'h': h, 'part': pk['part'], 'parts': pk['parts'], 'unit': unit.get('title', ''), 'pk': pk}
    if st.get('status') == 'done' and os.path.exists(os.path.join(LQ_AIV_DIR, 'd%s.mp4' % h)):
        return dict(base, status='done', why='', secs=st.get('secs'), items=st.get('items') or [])
    if st.get('status') == 'running' and time.time() - float(st.get('started') or 0) < 1200:
        return dict(base, status='running', why='正在准备今天的课（%s），一两分钟后再点' % (st.get('stage') or '排队'))
    if st.get('status') == 'failed' and time.time() - float(st.get('failed_at') or 0) < 1800:
        return dict(base, status='failed', why='今天的课没做出来：%s（半小时后自动再试）' % st.get('err', ''))
    if not start:
        return dict(base, status='none', why='')
    _lq_aiv_save('d' + h, {'status': 'running', 'stage': '排队', 'started': time.time(), 'book': k, 'unit': unit.get('title', ''),
                           'part': pk['part'], 'parts': pk['parts']})
    _lq_sync_bg(_lq_daily_job, h, k, unit.get('title', ''), (prev or {}).get('title', ''), day_no)
    if _lq_aiv_state('d' + h).get('status') in ('done', 'failed'):      # 同步做完的（回归 / 单进程）直接给结果
        return _lq_daily_get(k, b, unit, prev, start=False)
    return dict(base, status='running', why='正在准备今天的课（第一次约 1~2 分钟），过一会儿再点')


def _lq_daily_tts(text):
    """讲解词一段 → 音频字节（通义 qwen3-tts-flash）。回归里替换。"""
    import urllib.request as _urt
    url = _ds_tts(lambda *a_, **k_: _lq_ds(*a_, **k_), text, get_setting('lq_daily_voice', '') or 'Cherry')
    with _urt.urlopen(url, timeout=120) as r:
        return r.read()


def _lq_daily_ai(prompt):
    """其它科目（数学 / 科学…）的课件和 3 道题交 AI 写；没配 AI 返回 None（用兜底稿）。回归里替换。"""
    cfg = _lq_hw_cfg()
    if cfg is None:
        return None
    ok, text, _r, _a = _lq_ai_call([{'role': 'user', 'content': [{'type': 'text', 'text': prompt}]}], 1500, cfg, 90, 'dailylesson')
    return text if ok else None


def _lq_daily_job(h, k, unit_title, prev_title, day_no):
    import shutil as _shd
    import lq_daily as LD
    with app.app_context():
        st = _lq_aiv_state('d' + h)
        wd = os.path.join(LQ_AIV_DIR, 'tmp_d' + h)
        try:
            b = _lq_all_books().get(k) or {}
            units = b.get('units') or []
            unit = next((u for u in units if u.get('title') == unit_title), None)
            if not unit:
                raise RuntimeError('课本里没有这个单元')
            prev = next((u for u in units if u.get('title') == prev_title), None) if prev_title else None
            pk = LD.pick(k, b, unit, prev, day_no)
            try:
                import lq_textbooks as _TBn
                _tn = dict(getattr(_TBn, 'TOPIC_NAMES', {}) or {})
            except Exception:                                # noqa: BLE001
                _tn = {}
            st.update(stage='写讲解词')
            _lq_aiv_save('d' + h, st)
            slides, items = LD.slides_for(b, unit, pk, topic_name=lambda t: _tn.get(t, t), ai=_lq_daily_ai)
            st.update(stage='读讲解词、画课件（%d 页）' % len(slides))
            _lq_aiv_save('d' + h, st)
            av = next((os.path.join(LQ_AIV_DIR, f_) for f_ in ('avatar_user.png', 'avatar.png') if os.path.exists(os.path.join(LQ_AIV_DIR, f_))),
                      os.path.join(LQ_AIV_DIR, 'avatar.png'))          # 家长上传的老师形象优先
            secs = LD.build_video(slides, _lq_daily_tts, os.path.join(LQ_AIV_DIR, 'd%s.mp4' % h), b.get('subject', ''),
                                  av if os.path.exists(av) else None, theme=day_no % 4, workdir=wd)
            st.update(status='done', stage='', secs=secs, items=items, slides=len(slides), done_at=get_local_now().strftime('%Y-%m-%d %H:%M'))
            try:
                _log_ai_call('lq_daily', '每日 AI 老师课：%s %s 第 %d/%d 课（%d 页，%.0f 秒）' % (b.get('title', ''), unit_title, pk['part'], pk['parts'], len(slides), secs),
                             [{'role': 'user', 'content': '\n'.join(x['say'] for x in slides)[:4000]}], None, True, '视频 %.0f 秒' % secs, 0,
                             usage={'provider': 'qwen', 'model': 'qwen3-tts-flash'})
            except Exception:                                # noqa: BLE001
                _swallow()
        except Exception as e:                               # noqa: BLE001
            st.update(status='failed', err=str(e)[:200], failed_at=time.time())
        finally:
            _shd.rmtree(wd, ignore_errors=True)
        _lq_aiv_save('d' + h, st)


def _lq_daily_prepare_all():
    """每天早上给所有在用设备的每个孩子、每本课本把当天的课做好（一节一节做，不并发）；顺手删 60 天没用的旧课。"""
    if not _lq_daily_on():
        return 0
    n = 0
    seen = set()
    for dev in LqDevice.query.filter_by(is_active=True).all():
        for m in _lq_cfg(dev).get('members') or []:
            for _subj, bc in _lq_member_books(m).items():
                tg = _lq_daily_target(m, bc)
                if not tg:
                    continue
                g = _lq_daily_get(*tg, start=False)
                if g['h'] in seen or g['status'] in ('done', 'running'):
                    continue
                seen.add(g['h'])
                _lq_aiv_save('d' + g['h'], {'status': 'running', 'stage': '排队', 'started': time.time(), 'book': tg[0], 'unit': tg[2].get('title', '')})
                _lq_daily_job(g['h'], tg[0], tg[2].get('title', ''), (tg[3] or {}).get('title', ''), get_local_now().date().toordinal())
                n += 1
    try:
        cut = time.time() - LQ_DAILY_KEEP_DAYS * 86400
        for fn in os.listdir(LQ_AIV_DIR):
            if fn.startswith('d') and fn.endswith(('.mp4', '.json')) and os.path.getmtime(os.path.join(LQ_AIV_DIR, fn)) < cut:
                os.remove(os.path.join(LQ_AIV_DIR, fn))
    except OSError:
        pass
    return n


_lq_daily_started = False


def start_lq_daily_scheduler():
    global _lq_daily_started
    if _lq_daily_started:
        return
    _lq_daily_started = True

    def _loop():
        time.sleep(300)
        while True:
            try:
                with app.app_context():
                    _today = get_local_now().strftime('%Y-%m-%d')
                    if get_local_now().hour >= 5 and (get_setting('lq_daily_prepared', '') or '') != _today:
                        set_setting('lq_daily_prepared', _today)
                        _n = _lq_daily_prepare_all()
                        app.logger.info('[每日 AI 老师课] 今天提前做好 %d 节', _n)
            except Exception as e:                           # noqa: BLE001
                try:
                    app.logger.warning('[每日 AI 老师课] 出错：%s' % str(e)[:200])
                except Exception:                            # noqa: BLE001
                    _swallow()
            time.sleep(600)
    threading.Thread(target=_loop, daemon=True, name='lq-daily').start()


# 独立系统：后台任务由 lq_sys.start_jobs() 在一个进程里启动（gunicorn 多个 worker 不重复跑）


@app.route('/api/lockquiz/lesson-video', methods=['POST'])
def api_lockquiz_lesson_video():
    """电脑端上英语视频课前问：这个孩子英语课本当前单元，同步课堂里有没有真人老师视频？有就给一个签名播放页地址。"""
    dev = _lq_device_auth()
    if dev is None:
        return jsonify(ok=False, error='设备未配对或密钥不对'), 401
    d = request.get_json(silent=True) or {}
    m = next((x for x in (_lq_cfg(dev).get('members') or []) if x.get('name') == d.get('member')), None)
    bk = (_lq_member_books(m).get('英语') or {}).get('book') if m else None
    if not bk:
        return jsonify(ok=True, url='', why='这个孩子没设英语课本')
    bd, why = _lq_sync_autobind(bk, dev.owner_id)            # ① 没对应就自动对应
    unit = str(d.get('unit') or '')
    st = _lq_sync_read('m_' + bd['mid']) if bd else {}
    hit = next((x for u in st.get('units') or [] for x in u['lessons'] if _lq_title_match(x['title'], unit)), None) or \
        next((u['lessons'][0] for u in st.get('units') or [] if u['lessons'] and _lq_title_match(u['title'], unit)), None)
    if not hit:
        # ③ 同步课堂里没有这一课（或课本对不上同步课堂）：AI 生成老师讲课视频（EMO，每月上限内，生成一次存服务器）
        if bd and not st.get('units') and st.get('running'):
            return jsonify(ok=True, url='', why='正在拉同步课堂课表，下次上课就有')
        url_, why2 = _lq_aiv_for(bk, unit)
        return jsonify(ok=True, url=url_, title='AI 老师 · %s' % unit if url_ else '', why=why2 or why, ai=bool(url_))
    owner, exp = int(bd.get('by') or dev.owner_id), int(time.time()) + 6 * 3600
    _lq_sync_bg(_lq_sync_prefetch, bd['mid'], hit['id'], owner)       # ② 这一课和后面两课先存到服务器
    base = (get_setting('site_url', '') or '').strip().rstrip('/') or request.url_root.rstrip('/')
    return jsonify(ok=True, title=hit['title'],
                   url=base + url_for('lq_sync_video_page', owner=owner, exp=exp, sig=_lq_scv_sig(owner, exp, hit['id']), aid=hit['id']))


# ─────────── AI 核对是不是小孩（2026-09-29 现场：「实时监控不准确，我去都可以识别到是本人，加上 AI 识别」）───────────
# 电脑人脸核验通过后，把那张脸交这里的看图 AI 判：画面里是不是一个儿童、大概几岁。是大人 → 电脑把这次标「疑似大人代答」，积分暂扣等家长看。
# AI 不拿来判「是不是同一个人」（大模型做不准，那个交给电脑上的深度模型），只判年龄段 —— 专治「大人替孩子答」。家长在设备页打开才做（照片要发给云端 AI）。
FACE_AGE_PROMPT = ('这是一台儿童学习电脑摄像头拍到的画面。只判断画面里正对镜头的那个人是不是儿童（18 岁以下）、大约几岁，不要识别是谁。'
                   '只输出 JSON：{"faces": 画面里的人脸数, "child": true 或 false, "age": 估计年龄整数}')


def _lq_face_age_ai(b64):
    """看图 AI 判年龄段（回归里替换）。返回 dict 或 None。"""
    cfg = _lq_hw_cfg()
    if cfg is None:
        return None
    ok, text, _r, _a = _lq_ai_call([{'role': 'user', 'content': [{'type': 'text', 'text': FACE_AGE_PROMPT},
                                    {'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + b64}}]}], 1500, cfg, 45, 'face_age')
    d = LQR.parse_ai_json(text) if ok else None
    return d if isinstance(d, dict) else None


@app.route('/api/lockquiz/face-age', methods=['POST'])
def api_lockquiz_face_age():
    dev = _lq_device_auth()
    if dev is None:
        return jsonify(ok=False, error='设备未配对或密钥不对'), 401
    if not _lq_cfg(dev).get('face_ai'):
        return jsonify(ok=False, error='家长没打开「AI 核对是不是小孩」')
    img = str((request.get_json(silent=True) or {}).get('image') or '')
    if not img or len(img) > 600 * 1024:
        return jsonify(ok=False, error='没收到照片或太大')
    d = _lq_face_age_ai(img)
    if d is None:
        return jsonify(ok=False, error='看图 AI 没配置或没判出来')
    try:
        age = int(d.get('age'))
    except (TypeError, ValueError):
        age = None
    lim = int(get_setting('lq_face_adult_age', '16') or 16)
    adult = (d.get('child') is False) or (age is not None and age >= lim)
    return jsonify(ok=True, adult=bool(adult), age=age, child=d.get('child'), faces=d.get('faces'))


# ─────────── 人脸识别模型（2026-09-27 现场：「人脸识别太不准确了，都是本人还一直说不是本人」）───────────
# 旧办法（LBPH）对光线、角度、远近很敏感。换 OpenCV 官方的深度模型：YuNet（找脸）+ SFace（认人），OpenCV 4.10 自带接口。
# 模型文件（约 38MB）由 CRM 服务器从 OpenCV 官方仓库拉一次（也可手工上传），电脑同步时带设备密钥下载、SHA-256 校验。
LQ_MODEL_DIR = os.path.join(LQ_MEDIA_DIR, 'models')
LQ_FACE_MODELS = (
    ('face_detection_yunet_2023mar.onnx',
     'https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx', 100 * 1024, 8 << 20),
    ('face_recognition_sface_2021dec.onnx',
     'https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx', 20 << 20, 80 << 20),
)
_LQ_MODEL_SHA = {}
_LQ_MODEL_FETCHING = {'on': False}


def _lq_model_valid(raw_head, size, lo, hi):
    """看起来是 ONNX 模型（protobuf 第一个字段 ir_version：0x08 开头）、大小在合理范围 —— 挡住下载到的错误页 / 残缺文件。"""
    return raw_head[:1] == b'\x08' and lo <= size <= hi


def _lq_models():
    """模型清单：[{file, size, sha256}]；缺的标 missing。sha 按 (路径, 修改时间, 大小) 缓存，不每次重算 38MB。"""
    out = []
    for fn, _url, lo, hi in LQ_FACE_MODELS:
        p = os.path.join(LQ_MODEL_DIR, fn)
        if not os.path.exists(p):
            out.append({'file': fn, 'missing': True})
            continue
        st = os.stat(p)
        key = (p, st.st_mtime, st.st_size)
        if key not in _LQ_MODEL_SHA:
            import hashlib as _hlm
            h = _hlm.sha256()
            with open(p, 'rb') as f:
                for chunk in iter(lambda: f.read(1 << 20), b''):
                    h.update(chunk)
            _LQ_MODEL_SHA[key] = h.hexdigest()
        out.append({'file': fn, 'size': st.st_size, 'sha256': _LQ_MODEL_SHA[key]})
    return out


def _lq_fetch_models():
    """后台从 OpenCV 官方仓库下载缺的模型（同一时间只跑一个）。结果写进设置 lq_model_status，「电脑端更新」页显示。"""
    import urllib.request as _urm
    if _LQ_MODEL_FETCHING['on']:
        return
    _LQ_MODEL_FETCHING['on'] = True
    msgs = []
    try:
        os.makedirs(LQ_MODEL_DIR, exist_ok=True)
        for fn, url, lo, hi in LQ_FACE_MODELS:
            p = os.path.join(LQ_MODEL_DIR, fn)
            if os.path.exists(p):
                continue
            try:
                req = _urm.Request(url, headers={'User-Agent': 'Mozilla/5.0 (order-tracker)'})
                with _urm.urlopen(req, timeout=180) as r, open(p + '.part', 'wb') as f:
                    for chunk in iter(lambda: r.read(1 << 20), b''):
                        f.write(chunk)
                with open(p + '.part', 'rb') as f:
                    head = f.read(4)
                if _lq_model_valid(head, os.path.getsize(p + '.part'), lo, hi):
                    os.replace(p + '.part', p)
                    msgs.append('%s 已下载' % fn)
                else:
                    os.remove(p + '.part')
                    msgs.append('%s 下载到的不是模型文件（可能被拦截），请手工上传' % fn)
            except Exception as e:                        # noqa: BLE001
                try:
                    os.remove(p + '.part')
                except OSError:
                    _swallow()
                msgs.append('%s 下载失败：%s（服务器连不上 GitHub 的话请手工上传）' % (fn, str(e)[:120]))
    finally:
        _LQ_MODEL_FETCHING['on'] = False
        with app.app_context():
            set_setting('lq_model_status', '%s　%s' % (get_local_now().strftime('%m-%d %H:%M'), '；'.join(msgs) or '模型齐了'))
            set_setting('lq_model_tried', str(int(time.time())))


@app.route('/api/lockquiz/model/<fn>')
def lq_api_model(fn):
    """电脑下载人脸识别模型（设备密钥鉴权；只给清单里的两个文件）。"""
    if not _license_ok('lockquiz.view'):
        return _lq_api_err('本系统未开通「家庭答题」模块', 403)
    if _lq_device_auth() is None:
        return _lq_api_err('设备未配对或密钥无效', 401)
    if fn not in {m[0] for m in LQ_FACE_MODELS} or not os.path.exists(os.path.join(LQ_MODEL_DIR, fn)):
        return _lq_api_err('没有这个模型', 404)
    return send_file(os.path.join(LQ_MODEL_DIR, fn), mimetype='application/octet-stream', conditional=True)


@app.route('/api/lockquiz/media/<int:vid>')
def lq_api_media(vid):
    """电脑下载教学视频（设备密钥鉴权，只给本家庭的视频）。"""
    if not _license_ok('lockquiz.view'):
        return _lq_api_err('本系统未开通「家庭答题」模块', 403)
    dev = _lq_device_auth()
    if dev is None:
        return _lq_api_err('设备未配对或密钥无效', 401)
    v = LqVideo.query.get(vid)
    if v is None or v.owner_id != dev.owner_id or not v.is_active or not os.path.exists(v.path or ''):
        return _lq_api_err('视频不存在或已删除', 404)
    return send_file(v.path, mimetype='video/mp4' if v.path.endswith('.mp4') else 'video/webm', conditional=True)


def _lq_cn_cal(years=None):
    """★ 2026-10-07「家庭作业的日历没有按国家节假日：国庆还在放假系统还是上课；有些是补课」——
    国务院放假安排（外贸工作台世界时钟同一份数据：放假日 + 调休补班日），给电脑端的时段和网页日历用。
    {'off': {日期: 节名}, 'work': {日期: 节名}}；取不到返回 None。"""
    today = get_local_now().date()
    ys = years or ([today.year, today.year + 1] if today.month >= 11 else [today.year])
    off, work, got = {}, {}, False
    for y in ys:
        try:
            r = _cn_schedule(y)
        except Exception:                                     # noqa: BLE001
            r = None
        if r:
            got = True
            off.update({d.isoformat(): n for d, n in r[0].items()})
            work.update({d.isoformat(): n for d, n in r[1].items()})
    return {'off': off, 'work': work} if got else None


def _lq_ver_tuple(v):
    try:
        return tuple(int(x) for x in re.findall(r'\d+', str(v or ''))[:3])
    except ValueError:
        return ()


def _lq_offline_diag(dev):
    """★ 2026-10-08 现场：「电脑在线，系统显示还是离线」—— 设备页把能看到的线索都摆出来，告诉家长是哪一种情况、怎么处理。
    在线只看「同步服务」（SYSTEM 计划任务）最近 2 分钟有没有报到；锁屏界面在跑不代表同步服务在跑。"""
    hb = {}
    try:
        hb = json.loads(get_setting('lq_ping:%d' % dev.id, '') or '{}') or {}
    except ValueError:
        hb = {}
    _up = LqUpdate.query.filter_by(is_active=True).order_by(LqUpdate.id.desc()).first()
    latest = _up.version if _up else ''
    cv = dev.client_version or ''
    tips = []
    if not dev.key_hash:
        tips.append('还没配对：在电脑「家长设置 → 远程管理」填配对码。')
    elif not dev.last_seen:
        tips.append('配对后一次都没同步上来：电脑上的同步服务没跑起来，或连不上本系统（代理 / 网络）。')
    else:
        if _lq_ver_tuple(cv) and _lq_ver_tuple(cv) < (2, 44):
            tips.append('电脑还是 %s 旧版：2.44 起有独立心跳和「卡死自动接班」，在线状态才准。'
                        '旧版的更新也要靠同步服务 —— 服务停了就收不到更新，需要到电脑上手动处理一次（见下）。' % cv)
        if hb.get('sync_err'):
            tips.append('电脑报上来的最近一次同步出错：%s' % hb.get('sync_err'))
        if hb.get('busy'):
            tips.append('电脑最近在忙：%s（重活卡住不影响心跳，但超过 10 分钟会被看门狗重启）' % hb.get('busy'))
    return {'hb': hb, 'latest': latest, 'tips': tips,
            'old': bool(_lq_ver_tuple(cv) and _lq_ver_tuple(cv) < (2, 44))}


@app.route('/api/lockquiz/ping', methods=['POST'])
def lq_api_ping():
    """★ 2026-10-07 现场：「电脑开着，系统却显示离线；系统跟电脑应该实时匹配」——
    电脑端 2.44 起另开一条轻量心跳（每 20 秒），只报「我在线 + 版本 + 刚才同步卡没卡」，不跟重活（传照片、下视频、更新）挤在一起：
    重活卡住了在线状态也照样准。"""
    if not _license_ok('lockquiz.view'):
        return _lq_api_err('本系统未开通「家庭答题」模块', 403)
    dev = _lq_device_auth()
    if dev is None:
        return _lq_api_err('设备未配对或密钥无效', 401)
    d = request.get_json(silent=True) or {}
    # ★ 2026-11-08「需要立即锁屏，立即开放，而不是半分钟」：电脑端 2.80 心跳改成每 2 秒 → 写库最多 15 秒一次（在线状态照样准）
    _now9 = get_local_now()
    if not dev.last_seen or (_now9 - dev.last_seen).total_seconds() >= 15 or (d.get('client_version') or '') != (dev.client_version or ''):
        dev.last_seen, dev.last_ip = _now9, request.headers.get('X-Forwarded-For', request.remote_addr)
        dev.client_version = (d.get('client_version') or dev.client_version or '')[:20]
        _hb = {'at': _now9.strftime('%Y-%m-%d %H:%M:%S'), 'sync_ok_at': str(d.get('sync_ok_at') or '')[:19],
               'sync_err': str(d.get('sync_err') or '')[:200], 'busy': str(d.get('busy') or '')[:60], 'boot': str(d.get('boot') or '')[:19]}
        set_setting('lq_ping:%d' % dev.id, json.dumps(_hb, ensure_ascii=False))
        db.session.commit()
    _cf9 = _lq_cfg(dev)
    _rc = {k: _cf9.get(k) for k in ('hard_lock_at', 'open_now_at', 'remote_override_until', 'force_lock_at', 'pause_date', 'face_skip_until',
                                    'face_ok_at')}            # ★ 2026-11-10 人脸复核「是本人」→ 电脑当作答题通过打开
    _rc['v'] = int(dev.config_version or 0)                     # 心跳带回「锁 / 开」开关：电脑 2 秒内照办，不用等 30 秒一次的同步
    _rc['account_sync_revision'] = int(dev.owner.sync_revision or 1) if dev.owner else 0
    _rc['account_sync_changed'] = str(d.get('account_sync_revision') or '') != str(_rc['account_sync_revision'])
    _rc['pcmsg_v'] = int(get_setting('lq_pcmsg_v:%d' % dev.owner_id, '0') or 0)   # ★ 2026-11-10 家长留言变了 → 电脑马上同步一次拿到
    try:
        _rc['pet_penalty'] = _pet_penalty_map(dev.owner_id)     # ★ 2026-11-10 奖罚：昨天没完成 → 今天电脑上关掉哪些应用（按孩子）
    except Exception:                                          # noqa: BLE001
        _rc['pet_penalty'] = {}
    # ★ 2026-10-15 作业资料「推送到电脑」：心跳带回推送（20 秒内弹出），电脑报回弹出 / 看了多久。出错不影响心跳本身
    _push = None
    try:
        _lq_push_ack(dev, d.get('push_state'))
        _push = _lq_push_payload(dev)
    except Exception as _epu:                                  # noqa: BLE001
        db.session.rollback()
        app.logger.warning('[家庭答题] 推送处理出错：%r', _epu)
    _hbx = {}
    try:                                                       # ★ 2026-11-10「电脑留言需要实时展示」：留言直接跟 2 秒一次的心跳走
        if d.get('pcmsg_ack'):
            _lq_pcmsg_ack(dev, d.get('pcmsg_ack') or [])
            _hbx['pcmsg_acked'] = [str(x) for x in d.get('pcmsg_ack') or []][:100]
        if str(d.get('pcmsg_v', '')) != str(_rc['pcmsg_v']):  # 电脑手上的不是最新版 → 整份带回去（新留言 / 撤下的）
            _hbx['pcmsg'] = _lq_pcmsg_for(dev)
    except Exception as _epm:                                  # noqa: BLE001
        db.session.rollback()
        app.logger.warning('[家庭答题] 留言处理出错：%r', _epm)
    return jsonify(ok=True, push=_push, rc=_rc, **_hbx)


@app.route('/api/lockquiz/sync', methods=['POST'])
def lq_api_sync():
    """电脑每 30 秒来一次：上传答题记录/兑换申请/状态；拿回最新设置、积分、奖品。"""
    if not _license_ok('lockquiz.view'):
        return _lq_api_err('本系统未开通「家庭答题」模块', 403)
    dev = _lq_device_auth()
    if dev is None:
        return _lq_api_err('设备未配对或密钥无效：请在电脑的「家长设置 → 远程管理」里重新配对', 401)
    d = request.get_json(silent=True) or {}
    dev.last_seen, dev.last_ip = get_local_now(), request.headers.get('X-Forwarded-For', request.remote_addr)
    dev.client_version = (d.get('client_version') or dev.client_version or '')[:20]
    dev.hostname = (d.get('hostname') or dev.hostname or '')[:80]
    if isinstance(d.get('status'), dict):
        _st9 = d['status'] if isinstance(d['status'], dict) else {}
        if isinstance(d.get('update_state'), dict):          # 2026-09-28：更新卡在哪、为什么（电脑 2.36 起每次同步都报）
            _st9 = dict(_st9, update_state=d['update_state'])
        dev.status_json = json.dumps(_st9, ensure_ascii=False)[:20000]
    # ★ 2026-09-25 现场：「电脑都在线，但实际显示没有在线」。心跳**先单独提交** ——
    #   原来心跳和记录处理在同一个事务里，后面任何一步出错（一条坏记录），整次回滚、心跳也没写上；
    #   电脑下次还重传同一批，于是每次都失败，页面就一直停在最后一次成功的时间上。
    db.session.commit()
    # 1) 设置：电脑上本地改过（家长在电脑上开了家长设置）且版本没落后 → 收下；否则以网页为准
    _cv = int(d.get('remote_version') or 0)
    if isinstance(d.get('local_config'), dict) and _cv == int(dev.config_version or 0):
        _lq_save_cfg(dev, d['local_config'])
    # 1.5) 开机记录（重启次数 / 超过次数扣分）—— 放在记录前：扣分要算「重启前最后用电脑的孩子」，已有的记录就够了
    try:
        _boots_ack = _lq_take_boots(dev, d.get('boots'))
    except Exception:                                        # noqa: BLE001  开机记录出问题不影响同步
        db.session.rollback()
        _boots_ack = []
    # 2) 答题记录（按 电脑+时间+账户+孩子 去重，重复上传不重复发奖）
    _got = 0
    for _r in (d.get('records') or [])[:500]:
        _c = LQR.clean_record(_r)
        if not _c:
            continue
        if LqRecord.query.filter_by(device_id=dev.id, rec_time=_c['time'], win_user=_c['win_user'],
                                    member=_c['member']).first():
            continue
        rec = LqRecord(owner_id=dev.owner_id, device_id=dev.id, rec_time=_c['time'], win_user=_c['win_user'],
                       member=_c['member'], grade=_c['grade'], reason=_c['reason'], result=_c['result'],
                       correct=_c['correct'], wrong=_c['wrong'],
                       wrongs_json=json.dumps(_c['wrongs'], ensure_ascii=False))
        _fc = _r.get('face') if isinstance(_r.get('face'), dict) else {}
        rec.face_mode = str(_fc.get('mode') or 'off')[:10]
        rec.face_verdict = str(_fc.get('verdict') or rec.face_mode)[:12]
        # 每条记录一个保存点：一条出错只丢这一条（记日志），不连累整批和后面的同步 —— 否则同一批会被永远重传、永远失败
        _sp = db.session.begin_nested()
        try:
            db.session.add(rec)
            db.session.flush()
            if _fc.get('shots'):
                _lq_save_photos(rec, _fc.get('shots'))
            _lq_award(rec, LQR.face_decision(rec.face_mode, rec.face_verdict, bool(_lq_cfg(dev).get('face_auto'))))
            # 错题本：这次答错的进本；错题重练的结果（retries）更新连对；分科统计给报表
            for _w in (_r.get('wrongs') or [])[:50]:
                if isinstance(_w, dict) and not _w.get('retry'):
                    _lq_wrong_add(dev.owner_id, rec.member, rec.grade, _w, False, at=_lq_rec_time(rec.rec_time))
            for _t in (_r.get('retries') or [])[:50]:
                if isinstance(_t, dict) and _t.get('key'):
                    _lq_wrong_add(dev.owner_id, rec.member, rec.grade, _t, bool(_t.get('ok')), retry_key=str(_t['key'])[:16],
                                  at=_lq_rec_time(rec.rec_time))
            if isinstance(_r.get('by_subject'), dict):
                rec.subj_json = json.dumps({str(k)[:10]: [int(v[0]), int(v[1])] for k, v in _r['by_subject'].items()
                                            if isinstance(v, (list, tuple)) and len(v) == 2}, ensure_ascii=False)
            _sp.commit()
            _got += 1
        except Exception as _e:                              # noqa: BLE001
            _sp.rollback()
            app.logger.warning('[家庭答题] 电脑 %s 的一条答题记录处理失败，已跳过（%s %s）：%s',
                               dev.id, _c['time'], _c['member'], _e)
    # 3) 孩子在电脑上申请的兑换（client_ref 去重）
    _rres = {}
    for _q in (d.get('redeem_requests') or [])[:20]:
        _ref = str(_q.get('ref') or '')[:40]
        if not _ref:
            continue
        _old = LqRedeem.query.filter_by(owner_id=dev.owner_id, client_ref=_ref).first()
        if _old:
            _rres[_ref] = {'ok': True, 'msg': '已提交'}
            continue
        kid = _lq_kid(dev.owner_id, _q.get('member'), create=False)
        _pz = LqPrize.query.get(int(_q.get('prize_id') or 0)) if str(_q.get('prize_id') or '').isdigit() else None
        if kid is None:
            _rres[_ref] = {'ok': False, 'msg': '还没有积分记录'}
            continue
        _ok, _msg = _lq_redeem_create(dev.owner_id, kid, _pz, 'pc', client_ref=_ref)
        _rres[_ref] = {'ok': _ok, 'msg': _msg}
    _lq_purge_photos(dev.owner_id)
    db.session.commit()
    # 4) 回给电脑：设置（版本比电脑新才给整份）、积分、奖品、最近兑换、教学视频清单
    _kids = LqKid.query.filter_by(owner_id=dev.owner_id).all()
    try:                                                    # ★ 2026-11-10 家长给电脑的留言（弹窗）：先收孩子点掉的，再下发还要显示的
        _lq_pcmsg_ack(dev, d.get('pcmsg_ack') or [])
        _pcm = _lq_pcmsg_for(dev)
    except Exception:                                       # noqa: BLE001
        app.logger.exception('pcmsg')
        _pcm = None
    _out = {'ok': True, 'version': dev.config_version or 0, 'accepted_records': _got, 'redeem_results': _rres,
            'server_time': time.time(),
            'kids': [{'name': k.name, 'points': k.points or 0} for k in _kids],
            'prizes': [{'id': p.id, 'name': p.name, 'kind': p.kind, 'cost': p.cost or 0, 'stock': p.stock,
                        'minutes': p.minutes}
                       for p in LqPrize.query.filter_by(owner_id=dev.owner_id, is_active=True)
                       .order_by(LqPrize.sort, LqPrize.cost).all()],
            'redeems': [{'kid': (r.kid.name if r.kid else ''), 'prize': r.prize_name, 'status': r.status,
                         'at': r.created_at.strftime('%m-%d %H:%M') if r.created_at else ''}
                        for r in LqRedeem.query.filter_by(owner_id=dev.owner_id)
                        .order_by(LqRedeem.id.desc()).limit(20).all()],
            'reward_rule': LQR.describe_tiers(_lq_reward(dev.owner_id)[0].get('tiers')),
            'reward': {k: _lq_reward(dev.owner_id)[0].get(k) for k in ('enabled', 'tiers', 'daily_cap')},
            'videos': [{'id': v.id, 'title': v.title, 'subject': v.subject, 'lesson_key': v.lesson_key or '',
                        'grades': [g for g in (v.grades or '').split(',') if g], 'sha256': v.sha256, 'size': v.size,
                        'ext': os.path.splitext(v.path or '')[1] or '.mp4'}
                       for v in LqVideo.query.filter_by(owner_id=dev.owner_id, is_active=True).order_by(LqVideo.id).all()]}
    owner = db.session.get(User, dev.owner_id) if dev.owner_id else None
    _out['account_sync'] = ({
        'username': str(owner.username or ''),
        'display_name': str(owner.display_name or ''),
        'role': str(owner.role or ''),
        'sync_revision': int(owner.sync_revision or 1),
        'security_revision': int(owner.security_revision or 1),
    } if owner else {})
    try:
        _out['school_pets'] = _lq_school_pet_snapshot(dev)
    except Exception as _pet_sync_error:             # Pet sync is additive; never break learning sync.
        db.session.rollback()
        app.logger.warning('[LockQuiz] school pet snapshot skipped for device %s: %s',
                           dev.id, _pet_sync_error)
        _out['school_pets'] = {}
    _out['school_pets_version'] = 1
    _out['books'] = _lq_load_books()                 # 后台导入的其他版本课本（电脑端按页码出题要用）
    _out['wrongbook'] = {m.get('name'): _lq_wrong_due(dev.owner_id, m.get('name'))            # 错题重练（每人最多 40 道）
                         for m in (_lq_cfg(dev).get('members') or []) if m.get('name')}
    _out['today'] = {m.get('name'): _lq_today_pool(dev.owner_id, m.get('name'))                # 今天作业的同类题
                     for m in (_lq_cfg(dev).get('members') or []) if m.get('name')}
    _out['boots_ack'] = _boots_ack
    _out['ledger'] = {m.get('name'): _lq_ledger(dev.owner_id, m.get('name'))                  # 孩子看的积分明细
                      for m in (_lq_cfg(dev).get('members') or []) if m.get('name')}
    # ★ 2026-09-26 现场：「布置了打卡任务，电脑屏幕上不显示；应该在名字下面展示自己的打卡任务」
    _out['checkin'] = {m.get('name'): _lq_checkin_today(dev.owner_id, m.get('name'))
                       for m in (_lq_cfg(dev).get('members') or []) if m.get('name')}
    _out['ck_gate'] = _lq_ck_gate_on(dev.owner_id)              # ★ 2026-10-27 答题通过 + 今天打卡完成才进电脑桌面（电脑端 2.77 起认）
    _out['checkin_day'] = get_local_now().strftime('%Y-%m-%d')
    _fm = _lq_models()
    _out['face_models'] = [m for m in _fm if not m.get('missing')] if not any(m.get('missing') for m in _fm) else []
    if not _out['face_models'] and (_lq_cfg(dev).get('face_mode') or 'off') != 'off' and not app.config.get('TESTING'):
        try:
            if time.time() - int(get_setting('lq_model_tried', '0') or 0) > 6 * 3600:
                set_setting('lq_model_tried', str(int(time.time())))
                import threading as _thm
                _thm.Thread(target=_lq_fetch_models, daemon=True).start()
        except ValueError:
            _swallow()
    _wl = _lq_web_links(dev.owner_id)
    _out['web_link'] = {'url': _wl[0][1], 'qr': _lq_qr_png_b64(_wl[0][1], box=4)} if _wl else {}
    # 电脑上打卡：给这台电脑配一个网页口令（第一次同步时生成），锁屏用受控 Edge 打开「这个孩子的每日打卡」
    if not dev.web_token:
        dev.web_token = _lq_uuid.uuid4().hex
        db.session.commit()
    from urllib.parse import quote as _q_ck
    _out['ck_url'] = {m.get('name'): '%s%s?m=%s&tab=daily&pc=1' % (_lq_public_base(), url_for('lq_web_quiz', token=dev.web_token),
                                                                  _q_ck(m.get('name')))
                      for m in (_lq_cfg(dev).get('members') or []) if m.get('name')}
    # ★ 2026-09-30 电脑锁屏端单元测：锁屏用受控 Edge 全屏打开网页单元测（同一套组卷 / 判分 / 报告），家长布置的单元在锁屏上提示
    _out['ex_url'] = {m.get('name'): '%s%s?m=%s&tab=exam&pc=1' % (_lq_public_base(), url_for('lq_web_quiz', token=dev.web_token), _q_ck(m.get('name')))
                      for m in (_lq_cfg(dev).get('members') or []) if m.get('name')}
    # ★ 2026-10-08「点自己的名字进去看作业资料（翻页 / 放大），不用下载」：锁屏名字下面的「📎 作业资料」打开这个链接（同打卡 / 单元测的受控全屏窗口）
    _out['mat_url'] = {m.get('name'): '%s%s?m=%s&tab=mat&pc=1' % (_lq_public_base(), url_for('lq_web_quiz', token=dev.web_token), _q_ck(m.get('name')))
                       for m in (_lq_cfg(dev).get('members') or []) if m.get('name')}
    try:
        _out['pet'] = _pet_device_view(dev)                  # ★ 2026-10-23 家庭打卡：锁屏「🐾 宠物 · 商城」「⏰ 时长券」、电脑停用、壁纸版本（电脑端 2.61）
    except Exception:                                        # noqa: BLE001
        db.session.rollback()
        app.logger.exception('[家庭打卡] 电脑同步的宠物信息出错')
    try:
        _lq_exam_auto(dev.owner_id)                          # ★ 2026-10-20 学完一个单元自动布置单元测（每小时最多算一次）
    except Exception:                                        # noqa: BLE001
        db.session.rollback()
        app.logger.exception('[单元测] 自动布置失败')
    _ex_todo = {}
    for _a in _lq_exam_assigns(dev.owner_id):
        if not _a.get('eid'):
            _ex_todo.setdefault(_a.get('member'), []).append(_a.get('title', '') + ('（%s 前）' % _a['due'] if _a.get('due') else ''))
    _out['ex_todo'] = _ex_todo
    # ★ 2026-10-08 现场：「作业资料上传了没有推送到电脑端」—— 原来只做了网页答题（iPad）那边。电脑端 2.45 起：
    #   每次同步带上每个孩子能看的资料清单（锁屏名字下面显示「📎 作业资料（N 份）」，点开 mat_url 在受控窗口里看，不下载到电脑）
    try:
        _mats9 = LqMaterial.query.filter_by(owner_id=dev.owner_id, is_active=True).order_by(LqMaterial.sort_order, LqMaterial.id.desc()).limit(200).all()
        _out['mat_play'] = _lq_mat_play(dev.owner_id)            # ★ 2026-10-22 家长设的播放方式（电脑端 2.57 起按它依次 / 循环播放）
        _out['mat_noskip'] = _lq_mat_noskip(dev.owner_id)        # ★ 2026-10-22 不许快进
        _out['materials'] = {m.get('name'): [{'id': x.id, 'title': x.title, 'note': x.note or '', 'kind': x.kind, 'subject': x.subject or '',
                                              'name': x.file_name, 'size': x.size, 'day': x.created_at.strftime('%m-%d') if x.created_at else '', 'dur': x.duration or 0,
                                              'url': url_for('lq_api_mat_file', mid=x.id)}
                                             for x in _mats9 if _lq_mat_visible(x, m.get('name'))]
                             for m in (_lq_cfg(dev).get('members') or []) if m.get('name')}
    except Exception:                                         # noqa: BLE001
        _out['materials'] = {}
    # ★ 2026-09-30「做个控制端跟电脑端实时同步验证」：网页下发的远程命令（立即换新版等），电脑执行后下次同步报 cmd_done
    try:
        _cmd = json.loads(get_setting('lq_cmd:%d' % dev.id, '') or '{}')
    except ValueError:
        _cmd = {}
    _done = ((d.get('update_state') or {}).get('cmd_done') or {}) if isinstance(d.get('update_state'), dict) else {}
    if _cmd.get('id') and _done.get('id') == _cmd['id'] and not _cmd.get('done'):
        _upd = dict(done=True, ok=bool(_done.get('ok')), msg=str(_done.get('msg') or '')[:200], done_at=get_local_now().strftime('%m-%d %H:%M:%S'))
        _cid = _cmd['id']
        # ★ 2026-10-23 原子写：家长在同步的这几秒里刚下了新命令，不能拿旧快照把新命令盖成「已完成」
        _cmd = setting_json_update('lq_cmd:%d' % dev.id, lambda c: c.update(_upd) if c.get('id') == _cid else None)
    if _cmd.get('id') and not _cmd.get('done'):
        _out['cmd'] = {'id': _cmd['id'], 'action': _cmd.get('action')}
    # 远程更新：发布了比这台电脑新的版本才下发（电脑端自己再校验一遍）
    _up = LqUpdate.query.filter_by(is_active=True).order_by(LqUpdate.id.desc()).first()
    if _up and LQR.version_newer(_up.version, dev.client_version or '0'):
        _out['update'] = {'id': _up.id, 'version': _up.version, 'sha256': _up.sha256, 'size': _up.size}
    _rt9 = get_setting('lq_retry_update:%d' % dev.id, '')
    if _rt9:                                                # 家长点了「让这台电脑重试」：下发一次就清掉
        _out['retry_update'] = _rt9
        set_setting('lq_retry_update:%d' % dev.id, '')
    if int(dev.config_version or 0) > _cv:
        _out['config'] = _lq_cfg_effective(_lq_cfg(dev))          # ★ 2026-09-28 成员课本按地区默认补齐后再下发
    if _pcm is not None:
        _out['pcmsg'] = _pcm
    _sk9 = get_setting('ui_skin:%d' % dev.owner_id, '') or get_setting('ui_skin', 'paper') or 'paper'   # ★ 2026-11-10 界面风格：先看这家家长自己选的（后台 / 锁屏同步，取值见 lq_sys.UI_SKINS）：每次同步都带上，电脑端锁屏跟着换
    _out['skin'] = _sk9 if _sk9 in ('paper', 'cat', 'dream', 'classic') else 'paper'
    _cal = _lq_cn_cal()                                     # ★ 2026-10-07 国务院放假安排（放假 / 调休补班），电脑端时段跟着走
    if _cal:
        _out['cn_cal'] = _cal
    return jsonify(_out)


# ─────────────── 家长网页 ───────────────
@app.route('/lockquiz')
@login_required
def lq_home():
    _lq_guard('view')
    devs = _lq_scope(LqDevice).filter_by(is_active=True).order_by(LqDevice.id).all()
    kids = _lq_scope(LqKid).order_by(LqKid.owner_id, LqKid.name).all()
    _today = get_local_now().strftime('%Y-%m-%d')
    today = {}
    for r in _lq_scope(LqRecord).filter(LqRecord.rec_time.like(_today + '%')).all():
        _t = today.setdefault((r.owner_id, r.member), {'n': 0, 'pts': 0, 'best': None, 'last': None})
        if r.result == '通过':
            _t['n'] += 1
            _t['pts'] += r.points or 0
            _t['best'] = max(_t['best'] or 0, r.score or 0)
        _t['last'] = r
    pending = _lq_scope(LqRedeem).filter_by(status='待兑现').count()
    # ★ 2026-09-28 现场：「积分兑换确认，点击进去什么都没有」—— 待兑现的单子直接列在总览提醒里，就地点「已兑现 / 拒绝」
    pend_list = _lq_scope(LqRedeem).filter_by(status='待兑现').order_by(LqRedeem.id).limit(10).all()
    _wlinks = [(d, u, _lq_qr_svg(u)) for d, u in _lq_web_links(current_user.id)]
    # ★ 2026-09-27 现场（「视频认证很不准确，我去认证都说是本人，完全是摆设」）：设成人脸核验、实际没用上深度识别的电脑，总览上明确警告
    face_warn = []
    for _d in devs:
        try:
            _why = LQR.face_engine_problem((_lq_cfg(_d).get('face_mode') or 'off'),
                                           (json.loads(_d.status_json or '{}') or {}).get('face'))
        except (ValueError, TypeError):
            _why = ''
        if _why:
            face_warn.append((_d, _why))
    _bt_day = get_local_now().strftime('%Y-%m-%d')
    boots_today = {did: n for did, n in db.session.query(LqBoot.device_id, db.func.count(LqBoot.id))
                   .filter(LqBoot.day == _bt_day, LqBoot.device_id.in_([d.id for d in devs] or [0])).group_by(LqBoot.device_id).all()}
    return render_template('lockquiz/home.html', devs=devs, kids=kids, today=today, pending=pending, web_links=_wlinks, lq_wol=_lq_wol_all(),
                           pc_states={d.id: _lq_pc_state(d) for d in devs if (d.kind or 'pc') != 'web'},   # 2026-10-22 电脑现在在干什么
                           pend_list=pend_list, can_redeem=(current_user.role == 'admin' or current_user.has_perm('lockquiz.redeem')),
                           kid_names={k.id: k.name for k in _lq_scope(LqKid).all()}, boots_today=boots_today, face_warn=face_warn,
                           online=_lq_online, cfg_of=_lq_cfg, show_owner=_lq_all(), now_ts=time.time(), today_str=_today,
                           reward_text=LQR.describe_tiers(_lq_reward(current_user.id)[0].get('tiers')))


@app.route('/lockquiz/device/new', methods=['POST'])
@login_required
def lq_device_new():
    _lq_guard('edit')
    if request.form.get('kind') == 'web':
        # iPad/手机：没有电脑程序，孩子用浏览器打开带口令的链接答题（见 lq_web_quiz）
        dev = LqDevice(owner_id=current_user.id, kind='web', name=(request.form.get('name') or '').strip()[:60] or '孩子的 iPad',
                       web_token=LQR.new_device_key(), config_version=0)
        db.session.add(dev)
        db.session.commit()
        audit('create', 'lockquiz', target='device:%s' % dev.id, detail='新增网页答题设备「%s」' % dev.name)
        flash('已添加「%s」。下一步：先在「答题成员」里加孩子，再用 iPad 扫下面的二维码打开答题页，并「添加到主屏幕」。' % dev.name,
              'success')
        return redirect(url_for('lq_device', did=dev.id) + '#tMembers')
    dev = LqDevice(owner_id=current_user.id, name=(request.form.get('name') or '').strip()[:60] or '孩子的电脑',
                   pair_code=LQR.new_pair_code(), pair_expires=get_local_now() + timedelta(minutes=30),
                   config_version=0)
    db.session.add(dev)
    db.session.commit()
    audit('create', 'lockquiz', target='device:%s' % dev.id, detail='新增电脑「%s」，生成配对码' % dev.name)
    flash('已添加「%s」。下一步：在孩子电脑上打开「锁屏答题-家长设置 → 远程管理」，填服务地址和配对码（30 分钟内有效）。'
          % dev.name, 'success')
    return redirect(url_for('lq_device', did=dev.id))


def _lq_form_members(form):
    out, i = [], 0
    while ('m-%d-name' % i) in form:
        if not form.get('m-%d-del' % i) and (form.get('m-%d-name' % i) or '').strip():
            out.append({'name': form.get('m-%d-name' % i), 'grade': form.get('m-%d-grade' % i),
                        'subjects': form.getlist('m-%d-subjects' % i), 'count': form.get('m-%d-count' % i),
                        'windows_user': form.get('m-%d-wu' % i), 'progress': form.get('m-%d-prog' % i),
                        'region': form.get('m-%d-region' % i), 'school': form.get('m-%d-school' % i),
                        'class_name': form.get('m-%d-class' % i),
                        # 按课本页码出题：每科一组 m-i-book-<科目> / m-i-page-<科目> / m-i-pre-<科目>
                        'books': {k[len('m-%d-book-' % i):]: {'book': form.get(k), 'page': form.get(k.replace('-book-', '-page-')),
                                                             'preview': form.get(k.replace('-book-', '-pre-'))}
                                  for k in form if k.startswith('m-%d-book-' % i) and form.get(k)}})
        i += 1
    return out


def _lq_form_periods(form):
    out, i = [], 0
    while ('p-%d-start' % i) in form:
        if not form.get('p-%d-del' % i) and (form.get('p-%d-start' % i) or '').strip():
            out.append({'name': form.get('p-%d-name' % i), 'days': form.getlist('p-%d-days' % i),
                        'start': form.get('p-%d-start' % i), 'end': form.get('p-%d-end' % i),
                        'subject_mode': form.get('p-%d-mode' % i), 'subjects': form.getlist('p-%d-subjects' % i),
                        'count': form.get('p-%d-count' % i), 'requiz_minutes': form.get('p-%d-rq' % i)})
        i += 1
    return out


# ═══════════ 家庭答题 · 远程开机（2026-10-18「家庭答题，还需要支持可以远程开机，因为小孩关机了我们就无法开机了」）═══════════
# 电脑关机后它自己什么都做不了，只能由**同一局域网里一台开着的设备**发网络唤醒包（Wake-on-LAN 魔包）。
# 家里的路由器本来就接进了「路由器监控」（CRM 能 SSH 上去），那边已有 NM.wol_send（etherwake / ether-wake / wakeonlan）
# 和 NM.dhcp_leases（路由器 DHCP 在线清单）—— 这里复用：每台答题电脑记「用哪台路由器唤醒 + 网卡 MAC」，
# MAC 不用手抄：按电脑同步上来的主机名去那台路由器的 DHCP 清单里自动找。配置存设置项 lq_wol（不改表）。
LQ_WOL_KEY = 'lq_wol'


def _lq_wol_all():
    try:
        v = json.loads(get_setting(LQ_WOL_KEY, '') or '{}')
        return v if isinstance(v, dict) else {}
    except (TypeError, ValueError):
        return {}


def _lq_wol_of(dev):
    return dict(_lq_wol_all().get(str(dev.id)) or {})


def _lq_wol_routers():
    try:
        return [{'id': r.get('id'), 'name': r.get('name') or r.get('id')} for r in _nm_routers() if r.get('id')]
    except Exception:                                         # noqa: BLE001
        return []


def _lq_wol_find(dev, rid=None):
    """按主机名在路由器 DHCP 清单里找这台电脑的 MAC。返回 (rid, mac, 说明)。"""
    host = (dev.hostname or '').strip().lower()
    if not host:
        return None, None, '这台电脑还没同步过主机名（配对后开机同步一次就有）—— 可以手动填 MAC'
    rids = [rid] if rid else [r['id'] for r in _lq_wol_routers()]
    tried = []
    for _rid in rids:
        try:
            r = _nm_router(_rid)
            leases = NM.dhcp_leases(_nm_run(r)) or []
        except Exception as e:                                # noqa: BLE001
            tried.append('%s：%s' % (_rid, getattr(e, 'msg', None) or str(e)[:80]))
            continue
        for x in leases:
            nm = str(x.get('name') or x.get('hostname') or '').strip().lower()
            if nm and (nm == host or nm.split('.')[0] == host):
                return _rid, str(x.get('mac') or '').upper(), '在路由器「%s」的 DHCP 清单里找到 %s' % (r.get('name') or _rid, dev.hostname)
        tried.append('%s：清单里没有 %s' % (r.get('name') or _rid, dev.hostname))
    return None, None, '没找到（%s）—— 电脑要开着、插着网线连在这台路由器下面；也可以手动填 MAC' % '；'.join(tried[:4] or ['还没有接入路由器监控的路由器'])


@app.route('/lockquiz/device/<int:did>/wol', methods=['POST'])
@login_required
def lq_device_wol(did):
    """act=find：自动找 MAC；save：保存（路由器 + MAC）；wake：远程开机。选路由器要能看「路由器监控」。"""
    _lq_guard('edit')
    dev = _lq_owned(LqDevice, did)
    act = request.form.get('act') or ''
    allc = _lq_wol_all()
    cur = dict(allc.get(str(dev.id)) or {})
    if act in ('find', 'save') and not (current_user.role == 'admin' or current_user.has_perm('netmon.view')):
        return jsonify(ok=False, error='选唤醒用的路由器要有「路由器监控」权限，请管理员帮你设一次')
    if act == 'find':
        rid, mac, why = _lq_wol_find(dev, request.form.get('rid') or None)
        return jsonify(ok=bool(mac), rid=rid, mac=mac, msg=why, error=None if mac else why)
    if act == 'save':
        rid = (request.form.get('rid') or '').strip()
        mac = (request.form.get('mac') or '').strip().upper().replace('-', ':')
        if not rid and not mac:
            allc.pop(str(dev.id), None)
            set_setting(LQ_WOL_KEY, json.dumps(allc, ensure_ascii=False)); db.session.commit()
            return jsonify(ok=True, msg='已关闭这台电脑的远程开机')
        if rid not in {r['id'] for r in _lq_wol_routers()}:
            return jsonify(ok=False, error='请选一台已接入「路由器监控」的路由器（和这台电脑在同一个家里网络）')
        if not re.fullmatch(r'([0-9A-F]{2}:){5}[0-9A-F]{2}', mac):
            return jsonify(ok=False, error='MAC 地址格式不对（例：AA:BB:CC:DD:EE:FF）—— 点「自动查找」可以不用手填')
        cur.update(rid=rid, mac=mac)
        allc[str(dev.id)] = cur
        set_setting(LQ_WOL_KEY, json.dumps(allc, ensure_ascii=False)); db.session.commit()
        audit('update', 'lockquiz', target='device:%d' % dev.id, detail='远程开机：路由器 %s，MAC %s' % (rid, mac))
        return jsonify(ok=True, msg='已保存，以后在这里点「远程开机」就行')
    if act == 'wake':
        if not cur.get('rid') or not cur.get('mac'):
            return jsonify(ok=False, error='还没设置远程开机：先在下面选路由器、自动查找 MAC 并保存')
        if _lq_online(dev):
            return jsonify(ok=False, error='这台电脑现在在线（开着），不用开机')
        try:
            msg = NM.wol_send(_nm_run(_nm_router(cur['rid'])), cur['mac'], cur.get('iface') or 'br-lan')
        except Exception as e:                                # noqa: BLE001
            m9 = getattr(e, 'msg', None) or str(e)[:200]
            return jsonify(ok=False, error='唤醒包没发出去：%s' % m9)
        cur['last_wake'] = get_local_now().strftime('%m-%d %H:%M')
        allc[str(dev.id)] = cur
        set_setting(LQ_WOL_KEY, json.dumps(allc, ensure_ascii=False)); db.session.commit()
        audit('update', 'lockquiz', target='device:%d' % dev.id, detail='远程开机「%s」' % (dev.name or dev.id))
        return jsonify(ok=True, msg='已让路由器发出开机信号。电脑开机、进系统、同步上来一般要 1~2 分钟，页面上变「在线」就成功了。'
                                    '一直没反应：检查电脑 BIOS 里 Wake on LAN 打开了、Windows 关了「快速启动」、电脑插着网线并接着电源。')
    return jsonify(ok=False, error='不认识的操作')


@app.route('/lockquiz/device/<int:did>', methods=['GET', 'POST'])
@login_required
def lq_device(did):
    _lq_guard('view')
    _lq_load_books()                               # 后台导入的课本也能选（校验成员设置也要认它们）
    dev = _lq_owned(LqDevice, did)
    cfg = _lq_cfg(dev)
    if request.method == 'POST':
        _lq_guard('edit')
        act = request.form.get('act')
        _tab = request.form.get('tab') or ''
        if act == 'quick':
            q = request.form.get('q')
            if q not in ('lock', 'face_skip', 'face_unskip'):
                cfg['hard_lock_at'] = 0                 # ★ 2026-11-08 除了「立即锁定」（和测试用的免人脸开关），别的操作都解除家长锁定
            if q == 'pause':
                cfg['pause_date'] = get_local_now().strftime('%Y-%m-%d')
                _msg = '今天暂停答题（不锁屏）'
            elif q == 'unpause':
                cfg['pause_date'] = ''
                cfg['remote_override_until'] = 0
                _msg = '已恢复正常答题'
            elif q == 'open':
                _m = max(5, min(600, int(request.form.get('minutes') or 60)))
                cfg['remote_override_until'] = time.time() + _m * 60
                cfg['open_now_at'] = time.time()        # 正在答题 / 休息的锁屏也立刻关掉（电脑端 2.80）
                _msg = '临时开放 %d 分钟（从现在起）' % _m
            elif q == 'open_now':                       # ★ 2026-11-08「立即开放」：不用答题，放行到今晚 24 点，明天照常
                _end = get_local_now().replace(hour=23, minute=59, second=59, microsecond=0)
                cfg['remote_override_until'] = time.time() + max(60, (_end - get_local_now()).total_seconds())
                cfg['open_now_at'] = time.time()
                cfg['force_lock_at'] = 0
                _msg = '已立即开放（到今晚 24 点，明天恢复正常规则）'
            elif q == 'lock':                           # ★ 2026-11-08「立即锁定」：整屏锁住，答题也解不开，等家长开放
                cfg['hard_lock_at'] = time.time()
                cfg['force_lock_at'] = time.time()      # 旧版电脑端（2.80 以前）不认 hard_lock_at：至少马上弹出答题
                cfg['remote_override_until'] = 0
                cfg['pause_date'] = ''
                _msg = '已立即锁定（答题也解不开，点「立即开放」或「恢复正常」才解除）'
            elif q == 'face_skip':                      # ★ 2026-11-09「家长测试的时候需要可以在后台设置免人脸识别」：到点自动恢复
                _m = max(10, min(480, int(request.form.get('minutes') or 60)))
                cfg['face_skip_until'] = time.time() + _m * 60
                _msg = '测试：%d 分钟内免人脸识别（到 %s 自动恢复）' % (_m, (get_local_now() + timedelta(minutes=_m)).strftime('%H:%M'))
            elif q == 'face_unskip':
                cfg['face_skip_until'] = 0
                _msg = '已恢复人脸识别'
            elif q == 'force':
                cfg['force_lock_at'] = time.time()
                cfg['remote_override_until'] = 0
                cfg['pause_date'] = ''          # 家长明确要现在答题：当天的暂停一并取消（暂停优先级更高，不清会点了没反应）
                _msg = '已要求孩子现在答一轮题'
            else:
                abort(400)
            _lq_save_cfg(dev, cfg)
            # 同步写入 remote_control 状态，确保「学习总览→设备页」与「电脑远程管控台」双向实时联动
            _rc_sync = _get_device_remote_control(dev)
            if q == 'lock':
                _rc_sync['computer_enabled'] = False
                _rc_sync['lock_message'] = '家长已锁住这台电脑（答题也解不开），请在家长端点击「立即开放」或「恢复正常」解除。'
            elif q == 'force':
                _rc_sync['computer_enabled'] = True
                _rc_sync['study_lock_seq'] = int(_rc_sync.get('study_lock_seq') or 0) + 1
            elif q in ('open_now', 'open', 'unpause', 'pause'):
                _rc_sync['computer_enabled'] = True
                _rc_sync['unlock_now_seq'] = int(_rc_sync.get('unlock_now_seq') or 0) + 1
            _save_device_remote_control(dev, _rc_sync)
            db.session.commit()
            audit('update', 'lockquiz', target='device:%s' % dev.id, detail='远程操作：' + _msg)
            flash(_msg + ('。电脑在线，几秒内生效（电脑端 2.80 起；旧版本约半分钟）。' if _lq_online(dev) else '。电脑现在离线，下次开机联网后生效。'), 'success')
        elif act in ('members', 'periods', 'rules', 'face'):
            if act == 'face':
                _raw = {'face_mode': request.form.get('face_mode'), 'face_strict': request.form.get('face_strict'),
                        'face_auto': bool(request.form.get('face_auto')), 'phonics_on': bool(request.form.get('phonics_on')),
                        'lesson_on_wrong': bool(request.form.get('lesson_on_wrong')),
                        'face_gate': bool(request.form.get('face_gate')), 'show_keypad': bool(request.form.get('show_keypad')),
                        'face_live': bool(request.form.get('face_live')), 'face_ai': bool(request.form.get('face_ai')),
                        'video_on_wrong': bool(request.form.get('video_on_wrong')), 'mat_theme': request.form.get('mat_theme') or 'auto',
                        'auto_read': request.form.get('auto_read') or 'auto', 'voice_answer': bool(request.form.get('voice_answer')),
                        'ask_teacher': bool(request.form.get('ask_teacher'))}
            elif act == 'members':
                _raw = {'members': _lq_form_members(request.form)}
            elif act == 'periods':
                _raw = {'periods': _lq_form_periods(request.form), 'use_periods': bool(request.form.get('use_periods')),
                        'lock_outside': bool(request.form.get('lock_outside')),
                        'holiday_mode': bool(request.form.get('holiday_mode')),
                        'follow_cn_holidays': bool(request.form.get('follow_cn_holidays')),   # ★ 2026-10-07 跟国务院放假安排
                        'holiday_start': request.form.get('holiday_start'), 'holiday_end': request.form.get('holiday_end'),
                        'parent_unlock_minutes': request.form.get('parent_unlock_minutes'),
                        'warn_minutes': request.form.get('warn_minutes'), 'screen_off_min': request.form.get('screen_off_min'),
                        'video_lesson_minutes': request.form.get('video_lesson_minutes'),
                        'question_seconds': request.form.get('question_seconds')}
                if request.form.get('preset'):
                    _raw['periods'] = [dict(p) for p in LQR.PRESET_SCHOOL]
                    _raw['use_periods'] = True
            else:
                # 只收表单上真有的项：iPad 设备的表单没有电脑专属项，不能把它们当成「清空/关闭」
                _raw = {k: request.form.get(k) for k in ('login_mode', 'pass_mode', 'pass_rate', 'unlock_minutes',
                                                         'exempt_users') if k in request.form}
                if dev.kind != 'web':
                    for k in ('lock_on_login', 'block_taskmgr', 'block_taskmgr_always', 'block_video'):
                        _raw[k] = bool(request.form.get(k))
            new, errs = LQR.normalize_config(_raw, base=cfg)
            if errs:
                flash('没有保存，请改一下：\n' + '\n'.join('· ' + e for e in errs), 'danger')
            else:
                _lq_save_cfg(dev, new)
                if act == 'members':                       # 学校、班级落到孩子档案：报表按它分组
                    # 同一个孩子可能挂在电脑和 iPad 两台设备上：空着的不覆盖（回归抓到：存 iPad 把电脑上填的学校清掉了）
                    for _m in new.get('members') or []:
                        _kid = _lq_kid(dev.owner_id, _m['name'])
                        if _m.get('school'):
                            _kid.school = _m['school']
                        if _m.get('class_name'):
                            _kid.class_name = _m['class_name']
                db.session.commit()
                audit('update', 'lockquiz', target='device:%s' % dev.id, detail='远程修改设置：%s' % act)
                flash('已保存。%s' % ('电脑在线，半分钟内生效。' if _lq_online(dev) else '电脑现在离线，下次联网后生效。'),
                      'success')
        elif act == 'password':
            p1, p2 = request.form.get('p1') or '', request.form.get('p2') or ''
            if len(p1) < 4 or p1 != p2:
                flash('家长解锁密码至少 4 位，两次要一致', 'danger')
            else:
                cfg['salt'], cfg['admin_hash'] = LQR.hash_parent_password(p1)
                _lq_save_cfg(dev, cfg)
                db.session.commit()
                audit('update', 'lockquiz', target='device:%s' % dev.id, detail='远程修改家长解锁密码')
                flash('家长解锁密码已改（锁屏「家长」按钮和电脑上的家长设置都用新密码）', 'success')
        elif act == 'reset_link' and dev.kind == 'web':
            dev.web_token = LQR.new_device_key()
            db.session.commit()
            audit('update', 'lockquiz', target='device:%s' % dev.id, detail='重置网页答题链接（旧链接作废）')
            flash('旧链接已作废。请用 iPad 重新扫描新二维码，并重新「添加到主屏幕」。', 'success')
        elif act == 'rename':
            dev.name = (request.form.get('name') or '').strip()[:60] or dev.name
            db.session.commit()
            flash('已改名', 'success')
        elif act == 'repair':
            dev.prev_key_hash = dev.key_hash or dev.prev_key_hash   # 电脑用新配对码配好、用上新密钥后旧的才作废（配好之前电脑照常在线）
            dev.key_hash = None
            dev.pair_code, dev.pair_expires = LQR.new_pair_code(), get_local_now() + timedelta(minutes=30)
            db.session.commit()
            audit('update', 'lockquiz', target='device:%s' % dev.id, detail='重新配对（旧密钥作废）')
            flash('已生成新配对码（30 分钟内有效）。在电脑上以管理员身份打开家长设置，用新码重新配对；配好之前电脑照常在线，配好后旧密钥自动作废。设置和记录都保留。', 'success')
        elif act == 'delete':
            dev.is_active, dev.key_hash, dev.pair_code, dev.prev_key_hash = False, None, None, None
            if dev.kind == 'web':
                dev.web_token = None                         # iPad 的答题链接立刻作废
            db.session.commit()
            audit('delete', 'lockquiz', target='device:%s' % dev.id, detail='删除设备「%s」' % dev.name)
            if dev.kind == 'web':
                flash('已删除「%s」：它的答题链接已作废，答题记录和积分保留。' % dev.name, 'success')
            else:
                flash('已停用「%s」：这台电脑不再同步，答题记录和积分保留。电脑上的锁屏照常按最后一次的设置工作，'
                      '要彻底去掉请在电脑上运行 uninstall.bat。' % dev.name, 'success')
            return redirect(url_for('lq_home'))
        return redirect(url_for('lq_device', did=dev.id) + ('#' + _tab if _tab else ''))
    _st = {}
    try:
        _st = json.loads(dev.status_json or '{}') or {}
    except ValueError:
        _swallow()
    _web_url, _web_qr = '', ''
    if dev.kind == 'web' and dev.web_token:
        _web_url = _lq_public_base() + url_for('lq_web_quiz', token=dev.web_token)
        _web_qr = _lq_qr_svg(_web_url)
    return render_template('lockquiz/device.html', fmt_ts=lambda t_: datetime.fromtimestamp(float(t_ or 0)).strftime('%m-%d %H:%M'), dev=dev, cfg=cfg, status=_st, online=_lq_online(dev), mat_themes=list(LQR.MAT_THEMES.items()), auto_read_opts=LQR.AUTO_READ, pc_state=_lq_pc_state(dev), guard_acts=LQ_GUARD_ACTS,
                           wol=_lq_wol_of(dev), wol_routers=_lq_wol_routers() if (current_user.role == 'admin' or current_user.has_perm('netmon.view')) else [],
                           web_url=_web_url, web_qr=_web_qr,
                           grades=LQR.GRADES, subjects_for=LQR.subjects_for, all_subjects=LQR.ALL_SUBJECTS,
                           days=LQR.DAYS, public_base=_lq_public_base(), now_ts=time.time(),
                           can_edit=(current_user.role == 'admin' or current_user.has_perm('lockquiz.edit')),
                           subjects_map={g: LQR.subjects_for(g) for g in LQR.GRADES}, face_modes=LQR.FACE_MODES,
                           progress_choices=LQR.PROGRESS_CHOICES, progress_value=LQR.progress_value,
                           books_for=_lq_books_for, unit_at=_lq_unit_at, unit_sets=_lq_unit_sets,
                           region_default=_lq_region_default,
                           all_books_map=__import__('lq_textbooks').all_books(),
                           kid_info={k.name: k for k in LqKid.query.filter_by(owner_id=dev.owner_id).all()},
                           today=get_local_now().date(), diag=_lq_offline_diag(dev))


@app.route('/lockquiz/records')
@login_required
def lq_records():
    _lq_guard('view')
    q = _lq_scope(LqRecord)
    _f = {k: (request.args.get(k) or '').strip() for k in ('member', 'device', 'date_from', 'date_to', 'result')}
    if _f['member']:
        q = q.filter(LqRecord.member.contains(_f['member']))
    if _f['device'].isdigit():
        q = q.filter(LqRecord.device_id == int(_f['device']))
    if _f['date_from']:
        q = q.filter(LqRecord.rec_time >= _f['date_from'])
    if _f['date_to']:
        q = q.filter(LqRecord.rec_time <= _f['date_to'] + 'T99')
    if _f['result']:
        q = q.filter(LqRecord.result == _f['result'])
    pg = q.order_by(LqRecord.rec_time.desc(), LqRecord.id.desc()).paginate(
        page=max(1, request.args.get('page', 1, type=int)), per_page=30, error_out=False)
    _phs = {}
    for _ph in LqPhoto.query.filter(LqPhoto.record_id.in_([r.id for r in pg.items] or [0])).order_by(LqPhoto.id).all():
        if _lq_can_see_photos(_ph.owner_id):
            _phs.setdefault(_ph.record_id, []).append(_ph)
    return render_template('lockquiz/records.html', pg=pg, f=_f, json=json, photos=_phs, verdicts=LQR.FACE_VERDICTS,
                           devs=_lq_scope(LqDevice).order_by(LqDevice.id).all())


def _lq_form_tiers(form):
    out, i = [], 0
    while ('t-%d-min' % i) in form:
        if not form.get('t-%d-del' % i) and (form.get('t-%d-min' % i) or '').strip():
            out.append({'min': form.get('t-%d-min' % i), 'points': form.get('t-%d-points' % i) or 0,
                        'label': form.get('t-%d-label' % i), 'prize_id': form.get('t-%d-prize' % i)})
        i += 1
    return out


@app.route('/lockquiz/rewards', methods=['GET', 'POST'])
@login_required
def lq_rewards():
    _lq_guard('view')
    oid = current_user.id
    if request.method == 'POST':
        _lq_guard('reward')
        act = request.form.get('act')
        if act == 'tiers':
            rw, errs = LQR.normalize_reward({'enabled': bool(request.form.get('enabled')),
                                             'daily_cap': request.form.get('daily_cap'),
                                             'reboot_limit': request.form.get('reboot_limit'),
                                             'reboot_penalty': request.form.get('reboot_penalty'),
                                             'tiers': _lq_form_tiers(request.form)})
            if errs:
                flash('没有保存，请改一下：\n' + '\n'.join('· ' + e for e in errs), 'danger')
            else:
                row = LqFamilySetting.query.get(oid) or LqFamilySetting(owner_id=oid)
                row.reward_json, row.updated_at = json.dumps(rw, ensure_ascii=False), get_local_now()
                db.session.add(row)
                db.session.commit()
                audit('update', 'lockquiz', target='reward', detail='奖励档位：' + LQR.describe_tiers(rw['tiers']))
                flash('奖励档位已保存：' + LQR.describe_tiers(rw['tiers']), 'success')
        elif act == 'reset':
            row = LqFamilySetting.query.get(oid)
            if row:
                db.session.delete(row)
                db.session.commit()
            flash('已恢复为系统默认的奖励档位', 'success')
        elif act in ('prize_save', 'prize_toggle'):
            pid = request.form.get('pid', type=int)
            pz = _lq_owned(LqPrize, pid) if pid else LqPrize(owner_id=oid)
            if act == 'prize_toggle':
                pz.is_active = not pz.is_active
                flash('「%s」已%s' % (pz.name, '上架' if pz.is_active else '下架'), 'success')
            else:
                _name = (request.form.get('name') or '').strip()[:60]
                _cost = request.form.get('cost', type=int)
                if not _name or _cost is None or _cost < 0:
                    flash('奖品名称和所需积分（不小于 0 的整数）必须填', 'danger')
                    return redirect(url_for('lq_rewards') + '#prizes')
                pz.name, pz.cost = _name, _cost
                pz.kind = request.form.get('kind') if request.form.get('kind') in dict(LQR.PRIZE_KINDS) else 'gift'
                _stk = (request.form.get('stock') or '').strip()
                pz.stock = int(_stk) if _stk.isdigit() else None
                _mn = (request.form.get('minutes') or '').strip()
                pz.minutes = int(_mn) if (_mn.isdigit() and pz.kind == 'screen') else None
                if pz.kind == 'screen' and not pz.minutes:
                    flash('「电脑时间」类奖品要填分钟数', 'danger')
                    return redirect(url_for('lq_rewards') + '#prizes')
                pz.note = (request.form.get('note') or '').strip()[:200]
                db.session.add(pz)
                flash('奖品「%s」已保存' % pz.name, 'success')
            db.session.commit()
            return redirect(url_for('lq_rewards') + '#prizes')
        return redirect(url_for('lq_rewards'))
    rw, custom = _lq_reward(oid)
    prizes = LqPrize.query.filter_by(owner_id=oid).order_by(LqPrize.is_active.desc(), LqPrize.sort, LqPrize.cost).all()
    return render_template('lockquiz/rewards.html', rw=rw, custom=custom, prizes=prizes, kinds=LQR.PRIZE_KINDS,
                           tier_text=LQR.describe_tiers(rw.get('tiers')),
                           can_edit=(current_user.role == 'admin' or current_user.has_perm('lockquiz.reward')))


@app.route('/lockquiz/redeem', methods=['GET', 'POST'])
@login_required
def lq_redeem():
    _lq_guard('view')
    if request.method == 'POST':
        _lq_guard('redeem')
        act = request.form.get('act')
        if act in ('approve', 'reject'):
            r = _lq_owned(LqRedeem, request.form.get('rid', type=int))
            _ok, _msg = _lq_redeem_finish(r, act == 'approve', current_user.id)
            db.session.commit()
            flash(_msg, 'success' if _ok else 'warning')
            if request.form.get('back') == 'home':          # 从总览提醒里就地处理的，回总览
                return redirect(url_for('lq_home'))
        elif act == 'adjust':
            kid = _lq_owned(LqKid, request.form.get('kid', type=int))
            _raw_d = (request.form.get('delta') or '').strip().replace('＋', '+').replace('－', '-').replace(' ', '')
            try:
                _d = int(_raw_d)
            except ValueError:
                _d = None
            _note = (request.form.get('note') or '').strip()
            # ★ 2026-09-26 现场：只填了 10、原因空着，提示「要填数量和原因」—— 看着像数字有问题。分开说清楚。
            if not _d:
                flash('请填要加减多少分：加分直接写数字（如 10），扣分写负数（如 -10）', 'danger')
            elif not _note:
                flash('请填原因（比如：奖励做家务 / 扣分：没收拾书包）—— 积分流水里要写清楚为什么', 'danger')
            elif (kid.points or 0) + _d < 0:
                flash('扣完会变成负数（现在 %d 分），没有扣' % (kid.points or 0), 'danger')
            else:
                _lq_points(kid, _d, 'manual', _note, by_id=current_user.id)
                db.session.commit()
                audit('update', 'lockquiz', target='kid:%s' % kid.id, detail='手工调整积分 %+d：%s' % (_d, _note))
                flash('%s 积分 %+d，现在 %d 分' % (kid.name, _d, kid.points), 'success')
        elif act == 'redeem':
            kid = _lq_owned(LqKid, request.form.get('kid', type=int))
            _pz = LqPrize.query.get(request.form.get('prize', type=int) or 0)
            _ok, _msg = _lq_redeem_create(kid.owner_id, kid, _pz, 'web', by_id=current_user.id)
            db.session.commit()
            flash(_msg, 'success' if _ok else 'danger')
        elif act == 'kid_new':
            _nm = (request.form.get('name') or '').strip()
            if _nm:
                _lq_kid(current_user.id, _nm)
                db.session.commit()
                flash('已添加孩子「%s」（电脑上的成员名要和这里一致，积分才会记到一起）' % _nm, 'success')
        return redirect(url_for('lq_redeem'))
    kids = _lq_scope(LqKid).order_by(LqKid.name).all()
    pend = _lq_scope(LqRedeem).filter_by(status='待兑现').order_by(LqRedeem.id).all()
    done = _lq_scope(LqRedeem).filter(LqRedeem.status != '待兑现').order_by(LqRedeem.id.desc()).limit(30).all()
    logs = _lq_scope(LqPointLog).order_by(LqPointLog.id.desc()).limit(50).all()
    kid_name = {k.id: k.name for k in kids}
    prizes = LqPrize.query.filter_by(owner_id=current_user.id, is_active=True).order_by(LqPrize.cost).all()
    return render_template('lockquiz/redeem.html', kids=kids, pend=pend, done=done, logs=logs, kid_name=kid_name,
                           prizes=prizes, kinds=dict(LQR.PRIZE_KINDS),
                           can_edit=(current_user.role == 'admin' or current_user.has_perm('lockquiz.redeem')))


@app.route('/lockquiz/settings', methods=['GET', 'POST'])
@login_required
def lq_settings():
    _lq_guard('global_cfg')
    if request.method == 'POST':
        act = request.form.get('act')
        if act == 'base':
            _u = (request.form.get('lq_public_url') or '').strip().rstrip('/')
            if _u and not _u.startswith(('http://', 'https://')):
                flash('服务地址要以 https:// 开头，例如 https://crm.example.com', 'danger')
                return redirect(url_for('lq_settings'))
            set_setting('lq_public_url', _u)
            for _pp in LQ_MODEL_PURPOSES:                    # ★ 2026-11-09 各用途的模型：空 = 自动匹配
                if _pp[0] != 'vision' and request.form.get('lq_model:' + _pp[0]) is not None:
                    set_setting('lq_model:' + _pp[0], (request.form.get('lq_model:' + _pp[0]) or '').strip()[:120])
            if request.form.get('lq_models_refresh'):
                if (request.form.get('lq_ai_key') or '').strip():
                    set_setting('lq_ai_key', request.form.get('lq_ai_key').strip())
                _ids, _at, _er = _lq_models_list(True)
                flash(('已拉取：这把通义 Key 能用 %d 个模型，各用途已按清单自动匹配（下拉里手选的不动）' % len(_ids)) if _ids else (_er or '没拉到模型清单'),
                      'success' if _ids else 'warning')
                return redirect(url_for('lq_settings'))
            _lqp = request.form.get('lq_ai_provider')
            if _lqp in LQ_VISION_UNSUPPORTED:
                flash('%s 的接口不能看图（收不了图片），看图 AI 请选通义千问 / Claude / OpenAI / Gemini / Bedrock / Kimi 视觉等' % AI_PROVIDERS[_lqp]['label'], 'danger')
                _lqp = None
            if request.form.get('lq_ai_test'):
                if _lqp in AI_PROVIDERS:       # 先按页面上刚选的存，再测
                    set_setting('lq_ai_provider', _lqp)
                if (request.form.get('lq_ai_key') or '').strip():
                    set_setting('lq_ai_key', request.form.get('lq_ai_key').strip())
                if request.form.get('lq_ai_vision_model') is not None:
                    set_setting('lq_ai_vision_model', (request.form.get('lq_ai_vision_model') or '').strip()[:200])
                if request.form.get('lq_ai_base_url') is not None:   # Bedrock 的区域在接口地址里：测之前也要存
                    set_setting('lq_ai_base_url', (request.form.get('lq_ai_base_url') or '').strip()[:200])
                _cfg = _lq_hw_cfg()
                if _cfg is None:
                    flash('还没有可用的 Key：填本档密钥，或在「AI 智能体设置」里给同一家服务商配好 Key', 'danger')
                elif _cfg['prov_key'] == 'bedrock' and _bedrock_text_only(_cfg['model']):
                    # ★ 2026-09-30：已知只收文字的型号不去白调一次（还会报一个看不懂的 400）
                    flash('「%s」只收文字、不能看图，看图 AI 用不了。Bedrock 上能看图的有：Amazon Nova Pro / Nova Lite、Claude Sonnet、'
                          'Llama 4 Maverick 等 —— 点「拉取可用模型」选标了「能看图」的（清空模型名 = 默认 Nova Pro）' % _cfg['model'], 'danger')
                else:
                    _ok, _txt, _r, _a = _lq_ai_call([{'role': 'user', 'content': [
                        {'type': 'text', 'text': '这张图是什么颜色？只回答一个汉字。'},
                        {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + _LQ_TEST_PNG}}]}], 2048, _cfg, 60, 'test')
                    # ★ 2026-09-30 现场：「测一次」报 finish_reason=length、只用了 20 个输出 token —— 上限原来只给 20，
                    #   会先「思考」的模型（Claude 3.7 / Nova Premier / Qwen3 思考版…）连思考都不够、正文一个字没出。给到 2048（按实际用量计费，普通模型照样只回一个字）
                    _auto_msg = ''
                    if not _ok and _cfg['prov_key'] == 'qwen' and _lq_model_missing(_txt):
                        # ★ 2026-11-09 现场「Model not exist」：这把 Key 用不了这个模型 → 按清单自动换能看图的，测通了就记下来
                        _bad = _cfg['model']
                        _lq_models_list(True)
                        for _vm in [m for m in _lq_model_candidates('vision', _lq_model_auto('vision')) if m != _bad][:4]:
                            _ok, _txt, _r, _a = _lq_ai_call([{'role': 'user', 'content': [
                                {'type': 'text', 'text': '这张图是什么颜色？只回答一个汉字。'},
                                {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + _LQ_TEST_PNG}}]}], 2048, dict(_cfg, model=_vm), 60, 'test')
                            if _ok:
                                set_setting('lq_ai_vision_model', '' if _vm == _lq_model_auto('vision') else _vm)
                                _cfg = dict(_cfg, model=_vm)
                                _auto_msg = '「%s」这把 Key 用不了，已自动换成「%s」。' % (_bad, _vm)
                                break
                    _seen = _ok and '红' in (_txt or '')
                    flash(_auto_msg + ('测试通过（看图也行）：%s / %s 看出是「%s」' % (_cfg['prov_key'], _cfg['model'], (_txt or '').strip()[:20])) if _seen
                          else ('接口测试通过，但模型没认出图片颜色（回复「%s」）—— 这个模型多半不能看图，换一个带视觉的模型'
                                % (_txt or '').strip()[:40]) if _ok
                          else ('测试没通过：%s' % (('这个模型会先长篇「思考」再回答，2048 个 token 还不够它想完（finish_reason=length）。看图 AI 建议换非推理型的看图模型：'
                                                     'Bedrock 选 Nova Pro / Nova Lite，通义选 qwen-vl-max，OpenRouter 选 qwen/qwen2.5-vl-72b-instruct')
                                                    if 'finish_reason=length' in (_txt or '') else (_txt or '')[:300])),
                          'success' if _seen else ('warning' if _ok else 'danger'))
                return redirect(url_for('lq_settings'))
            if request.form.get('lq_ai_base_url') is not None:
                set_setting('lq_ai_base_url', (request.form.get('lq_ai_base_url') or '').strip()[:200])
            if request.form.get('lq_ai_compat_vendor') is not None:          # 聚合平台背后的厂商（额度按它查），同 AI 智能体
                set_setting('lq_ai_compat_vendor', (request.form.get('lq_ai_compat_vendor') or '').strip()[:20])
            if _lqp in AI_PROVIDERS:
                set_setting('lq_ai_provider', _lqp)
            if request.form.get('lq_ai_vision_model') is not None:
                set_setting('lq_ai_vision_model', (request.form.get('lq_ai_vision_model') or '').strip()[:200])   # 留空 = 按服务商给默认看图模型
            if (request.form.get('lq_ai_key') or '').strip():
                set_setting('lq_ai_key', request.form.get('lq_ai_key').strip())
            _cd = request.form.get('lq_ck_days', type=int)
            if _cd is not None and 1 <= _cd <= 365:
                set_setting('lq_ck_days', str(_cd))
            _cap = request.form.get('lq_aiv_cap', type=float)            # AI 老师视频每月费用上限（元，2026-09-29）
            if _cap is not None and 0 <= _cap <= 10000:
                set_setting('lq_aiv_cap', str(_cap))
            _avf = request.files.get('lq_aiv_avatar')
            if _avf and _avf.filename:                                    # 家长换老师形象图：下次生成时重新检测
                os.makedirs(LQ_AIV_DIR, exist_ok=True)
                _avf.save(os.path.join(LQ_AIV_DIR, 'avatar_user.png'))
                set_setting('lq_aiv_avatar', json.dumps({'file': 'avatar_user.png', 'src': 'upload'}))
            if 'lq_daily_lesson' in request.form:                         # ★ 2026-10-25 每日 AI 老师课开关
                set_setting('lq_daily_lesson', '1' if request.form.get('lq_daily_lesson') == '1' else '0')
            _sp = request.form.get('lq_sync_points', type=int)          # 同步课堂看完小测满 60 分，每天一次（2026-09-28）
            if _sp is not None and 0 <= _sp <= 100:
                set_setting('lq_sync_points', str(_sp))
            _rp = request.form.get('lq_read_points', type=int)          # 课本跟读小测满 60 分，每天一次（2026-09-28）
            if _rp is not None and 0 <= _rp <= 100:
                set_setting('lq_read_points', str(_rp))
            if request.form.get('lq_hw_mode') in [k for k, _ in LQ_HW_MODES]:      # 2026-10-22 作业批改方式（默认本机批改，免费）
                set_setting('lq_hw_mode', request.form['lq_hw_mode'])
            _hp = request.form.get('lq_hw_points', type=int)
            if _hp is not None and 0 <= _hp <= 100:
                set_setting('lq_hw_points', str(_hp))
            _pd = request.form.get('lq_photo_days', type=int)
            if _pd and 1 <= _pd <= 365:
                set_setting('lq_photo_days', str(_pd))
            flash('已保存：电脑配对时填 %s；答题照片保留 %s 天' % (_u or request.url_root.rstrip('/'),
                                                          get_setting('lq_photo_days', '30')), 'success')
        elif act == 'tiers':
            rw, errs = LQR.normalize_reward({'enabled': bool(request.form.get('enabled')),
                                             'daily_cap': request.form.get('daily_cap'),
                                             'reboot_limit': request.form.get('reboot_limit'),
                                             'reboot_penalty': request.form.get('reboot_penalty'),
                                             'tiers': [dict(t, prize_id=None) for t in _lq_form_tiers(request.form)]})
            if errs:
                flash('没有保存，请改一下：\n' + '\n'.join('· ' + e for e in errs), 'danger')
            else:
                set_setting('lq_reward_default', json.dumps(rw, ensure_ascii=False))
                audit('update', 'lockquiz', target='reward_default', detail='默认奖励档位：' + LQR.describe_tiers(rw['tiers']))
                flash('默认奖励档位已保存（没自己设过的家庭都按这个）：' + LQR.describe_tiers(rw['tiers']), 'success')
        return redirect(url_for('lq_settings'))
    rw = _lq_default_reward()
    _stats = {'devices': LqDevice.query.filter_by(is_active=True).count(),
              'online': sum(1 for d in LqDevice.query.filter_by(is_active=True).all() if _lq_online(d)),
              'families': db.session.query(LqDevice.owner_id).filter_by(is_active=True).distinct().count(),
              'records': LqRecord.query.count(), 'kids': LqKid.query.count()}
    return render_template('lockquiz/settings.html', public_url=get_setting('lq_public_url', ''),
                           photo_days=get_setting('lq_photo_days', '30'),
                           ai_providers=AI_PROVIDERS, lq_ai_provider=get_setting('lq_ai_provider', 'qwen'),
                           lq_no_vision=LQ_VISION_UNSUPPORTED, lq_keyed={(get_setting(pk, '') or '').strip(): label
                                                                          for _m, pk, kk, label in _LQ_KEY_TIERS if (get_setting(kk, '') or '').strip()},
                           ai_main_prov=ai_module_provider('ai'), ai_main_model=ai_module_model('ai'),
                           lq_ai_model=get_setting('lq_ai_vision_model', ''),
                           lq_models=_lq_model_rows(),
                           lq_ai_key_set=bool((get_setting('lq_ai_key', '') or '').strip()),
                           lq_ai_ready=_lq_hw_cfg() is not None, lq_ai_note=(_lq_hw_cfg() or {}).get('note', ''), lq_hw_points=get_setting('lq_hw_points', '5'), lq_hw_mode=get_setting('lq_hw_mode', 'local') or 'local', lq_hw_modes=LQ_HW_MODES, lq_ocr_ok=bool(_lq_ocr_probe()), lq_read_points=get_setting('lq_read_points', '5'), lq_aiv_cap=_lq_aiv_cap(), lq_aiv_spent=_lq_aiv_spent(), lq_aiv_avatar=(json.loads(get_setting('lq_aiv_avatar', '') or '{}') or {}).get('src', ''), lq_sync_points=get_setting('lq_sync_points', '5'), lq_daily_on=_lq_daily_on(),
                           lq_ai_src=_lq_ai_key_and_source()[1], lq_ai_tail=_key_tail(ai_module_key('lq')),
                           lq_ai_bal=ai_balance_of('lq') if ai_module_key('lq') else None, lq_vision_defaults=LQ_VISION_DEFAULTS,
                           lq_ai_base=get_setting('lq_ai_base_url', ''), lq_ai_model_eff=ai_module_model('lq'),
                           lq_ai_compat_vendor=get_setting('lq_ai_compat_vendor', ''), lq_tok=ai_token_stat('lq'),
                           lq_cost_month=float(db.session.query(db.func.coalesce(db.func.sum(AiTokenUsage.cost_usd), 0))
                                               .filter(AiTokenUsage.source == 'lq', AiTokenUsage.created_at >= get_local_now().replace(
                                                   day=1, hour=0, minute=0, second=0, microsecond=0)).scalar() or 0),
                           lq_ck_days=get_setting('lq_ck_days', '60'),
                           default_url=request.url_root.rstrip('/'), rw=rw, stats=_stats,
                           tier_text=LQR.describe_tiers(rw.get('tiers')))


# ─────────────── 家庭答题 · 电脑留言（2026-11-10） ───────────────
# 「增加一个系统输入内容，电脑端弹窗展示，也需要可以选择表情，弹窗孩子点击后就去掉，家长也可以设置一直显示」
#   家长在网页写一句话 + 选个表情 → 给哪个孩子 / 全家、哪台电脑 → 电脑几秒内弹出来（不管锁没锁屏）；
#   普通留言：孩子点一下就收起，网页上显示「几点几分看到了」；「一直显示」：孩子关不掉，缩在屏幕右上角，家长撤下才没。
PCMSG_EMOJI = ['😘', '😀', '🥰', '👍', '💪', '🎉', '🌟', '❤️', '😴', '🍎', '📚', '✏️', '⏰', '🏃', '🛁', '🍚', '🎹', '🐶', '😠', '🙏', '☀️', '🌙', '🎁', '✅']
PCMSG_MAX = 40


def _lq_pcmsg_all(owner_id):
    try:
        return json.loads(get_setting('lq_pcmsg:%d' % owner_id, '[]') or '[]') or []
    except ValueError:
        return []


def _lq_pcmsg_bump(owner_id):
    set_setting('lq_pcmsg_v:%d' % owner_id, str(int(time.time() * 1000) % 2000000000))


def _lq_pcmsg_voice_path(owner_id, mid):
    if not re.fullmatch(r'\d{6,20}', str(mid or '')):
        return ''
    return os.path.join(LQ_MEDIA_DIR, 'pcmsg', str(int(owner_id)), '%s.wav' % mid)


def _lq_pcmsg_for(dev):
    """这台电脑现在要弹的留言：没撤下、发给这台电脑（或全部电脑）；普通留言这台电脑点掉了就不再给。"""
    out = []
    for m in _lq_pcmsg_all(dev.owner_id):
        if m.get('off') or (m.get('dev') and int(m['dev']) != dev.id):
            continue
        if not m.get('sticky') and str(dev.id) in (m.get('acks') or {}):
            continue
        out.append({k: m.get(k) for k in ('id', 'text', 'emoji', 'sticky', 'member', 'at', 'by', 'voice', 'vsec')})
    return out


def _lq_pcmsg_ack(dev, ids):
    ids = {str(x) for x in ids if x}
    if not ids:
        return
    now = get_local_now().strftime('%m-%d %H:%M')

    def _f(lst):
        for m in lst:
            if str(m.get('id')) in ids and str(dev.id) not in (m.get('acks') or {}):
                m.setdefault('acks', {})[str(dev.id)] = now
    setting_json_update('lq_pcmsg:%d' % dev.owner_id, _f, default=[])


@app.route('/lockquiz/pcmsg', methods=['GET', 'POST'])
@login_required
def lq_pcmsg():
    _lq_guard('view')
    oid = current_user.id
    devs = LqDevice.query.filter_by(owner_id=oid).order_by(LqDevice.id).all()
    kids = sorted({m.get('name') for dv in devs for m in (_lq_cfg(dv).get('members') or []) if m.get('name')})
    if request.method == 'POST':
        _lq_guard('edit')
        act = request.form.get('act')
        if act == 'add':
            text = (request.form.get('text') or '').strip()[:200]
            emoji = (request.form.get('emoji') or '').strip()[:8]
            # ★ 2026-11-10「电脑留言是否支持语音」：网页上按住录的一段话（浏览器直接录成 16k 单声道 WAV，电脑自带播放就能放）
            _vf = request.files.get('voice')
            _vraw = _vf.read(3 * 1024 * 1024 + 1) if _vf else b''
            if _vraw and (len(_vraw) > 3 * 1024 * 1024 or _vraw[:4] != b'RIFF' or _vraw[8:12] != b'WAVE'):
                flash('语音不对（只收 60 秒以内的录音）', 'warning')
                return redirect(url_for('lq_pcmsg'))
            if not text and not emoji and not _vraw:
                flash('写一句话、选个表情或者录一段语音', 'warning')
                return redirect(url_for('lq_pcmsg'))
            mem = request.form.get('member') or ''
            dv = request.form.get('dev', type=int) or 0
            item = {'id': '%d%03d' % (int(time.time()), secrets.randbelow(1000)), 'text': text, 'emoji': emoji,
                    'sticky': bool(request.form.get('sticky')), 'member': mem if mem in kids else '',
                    'dev': dv if any(x.id == dv for x in devs) else 0, 'at': get_local_now().strftime('%m-%d %H:%M'),
                    'by': current_user.display_name or current_user.username, 'acks': {}}
            if _vraw:
                _vp = _lq_pcmsg_voice_path(oid, item['id'])
                os.makedirs(os.path.dirname(_vp), exist_ok=True)
                with open(_vp, 'wb') as _fv:
                    _fv.write(_vraw)
                try:
                    import wave as _wv
                    with _wv.open(_vp, 'rb') as _w:
                        item['vsec'] = max(1, int(round(_w.getnframes() / float(_w.getframerate() or 16000))))
                except Exception:                            # noqa: BLE001
                    item['vsec'] = 0
                item['voice'] = True

            def _add(lst):
                lst.insert(0, item)
                for _old in lst[PCMSG_MAX:]:                # 挤出去的老留言：录音一起删
                    try:
                        os.remove(_lq_pcmsg_voice_path(oid, _old.get('id')))
                    except OSError:
                        pass
                del lst[PCMSG_MAX:]
            setting_json_update('lq_pcmsg:%d' % oid, _add, default=[])
            _lq_pcmsg_bump(oid)
            audit('create', 'lockquiz', target='pcmsg:%s' % item['id'], detail='电脑留言：%s %s%s' % (emoji, text[:40], '（一直显示）' if item['sticky'] else ''))
            flash('已发出：孩子电脑几秒内弹出来' + ('（一直显示，等你撤下）' if item['sticky'] else '（孩子点一下就收起）'), 'success')
        elif act in ('off', 'del'):
            mid = request.form.get('id') or ''

            def _off(lst):
                if act == 'del':
                    lst[:] = [m for m in lst if str(m.get('id')) != mid]
                    try:
                        os.remove(_lq_pcmsg_voice_path(oid, mid))
                    except OSError:
                        pass
                for m in lst:
                    if str(m.get('id')) == mid:
                        m['off'] = True
            setting_json_update('lq_pcmsg:%d' % oid, _off, default=[])
            _lq_pcmsg_bump(oid)
            flash('已撤下，电脑上几秒内消失' if act == 'off' else '已删除', 'success')
        return redirect(url_for('lq_pcmsg'))
    msgs = _lq_pcmsg_all(oid)
    if request.args.get('json'):                             # ★ 网页每 3 秒刷一下状态：孩子一点掉，这边马上显示「看到了」
        return jsonify(ok=True, items=[{'id': m.get('id'), 'off': bool(m.get('off')), 'sticky': bool(m.get('sticky')),
                                        'seen': (list((m.get('acks') or {}).values()) or [''])[0]} for m in msgs])
    dname = {str(x.id): x.name or ('电脑 #%d' % x.id) for x in devs}
    return render_template('lockquiz/pcmsg.html', msgs=msgs, devs=devs, kids=kids, emojis=PCMSG_EMOJI, dname=dname)


@app.route('/lockquiz/pcmsg/voice/<mid>.wav')
@login_required
def lq_pcmsg_voice(mid):
    """家长自己回听录音。"""
    _lq_guard('view')
    fp = _lq_pcmsg_voice_path(current_user.id, mid)
    if not fp or not os.path.exists(fp):
        abort(404)
    return send_file(fp, mimetype='audio/wav', max_age=0)


@app.route('/api/lockquiz/pcmsg/<mid>.wav')
def lq_api_pcmsg_voice(mid):
    """电脑凭设备密钥下载留言录音（只给这台电脑所属家庭的）。"""
    dev = _lq_device_auth()
    if dev is None:
        return _lq_api_err('设备未配对或密钥无效', 401)
    fp = _lq_pcmsg_voice_path(dev.owner_id, mid)
    if not fp or not os.path.exists(fp):
        abort(404)
    return send_file(fp, mimetype='audio/wav', max_age=0)


# ─────────────── 家庭答题 · 人脸复核 / 照片 / 教学视频（2026-09-25） ───────────────
def _lq_review_guard():
    if not (current_user.role == 'admin' or current_user.has_perm('lockquiz.view')
            or current_user.has_perm('lockquiz.face_review')):
        abort(403)


@app.route('/lockquiz/review', methods=['GET', 'POST'])
@login_required
def lq_review():
    """人脸存疑的答题：看照片 → 是本人（补发积分）/ 不是本人。本家庭家长 + 有人脸复核权限的人可处理。"""
    _lq_review_guard()
    if request.method == 'POST':
        rec = LqRecord.query.get_or_404(request.form.get('rid', type=int))
        if not _lq_can_see_photos(rec.owner_id):
            abort(404)
        _was = rec.face_review
        _ok, _msg = _lq_face_resolve(rec, request.form.get('act') == 'self', current_user.id)
        # ★ 2026-11-10「家长确认了马上就可以根据系统默认的时间开放」：电脑端 2.87 起人脸只要不是「本人」就不开（拿不准也拦），
        #   所以待复核的也一样没开过 → 三种都要远程打开（按设置的可用时长 / 时段到点再锁）
        if _ok and rec.face_review == '是本人' and _was in ('待复核', '自动作废', '不是本人'):
            _msg += _lq_face_unlock(rec)                       # ★ 2026-11-10「是本人复核后需要打开电脑，按设置好的时间使用，到了锁屏」
        db.session.commit()
        if _ok:
            audit('update', 'lockquiz', target='record:%s' % rec.id, detail='人脸复核：%s' % _msg)
        if _ok:                                               # ★ 2026-10-24 复核完：这条记录挂的「人脸判定」待办一起标成已完成
            _lq_notice_done('lq_face', rec.id, current_user.id)     # 独立系统：本系统的提醒 + CRM 提醒中心那条一起标完成
            db.session.commit()
        flash(_msg, 'success' if _ok else 'warning')
        _kw = {k: request.form.get(k) for k in ('rec', 'embed') if request.form.get(k)}   # 弹窗里复核：留在弹窗、只看这一条
        return redirect(url_for('lq_review', show=request.form.get('show') or '', **_kw))
    _show = request.args.get('show') or 'todo'
    q = LqRecord.query
    if not current_user.has_perm('lockquiz.face_review'):
        q = q.filter(LqRecord.owner_id == current_user.id)
    _one = request.args.get('rec', type=int)
    if _one:                                                  # ★ 2026-10-24 从待办 / 答题记录点进来：只看这一条（含已处理的，可改判）
        q = q.filter(LqRecord.id == _one)
    else:
        q = q.filter(LqRecord.face_review.in_(('待复核',) if _show == 'todo' else ('待复核', '自动作废', '是本人', '不是本人')))
    recs = q.order_by(LqRecord.id.desc()).limit(100).all()
    photos = {}
    for _ph in LqPhoto.query.filter(LqPhoto.record_id.in_([r.id for r in recs] or [0])).order_by(LqPhoto.id).all():
        photos.setdefault(_ph.record_id, []).append(_ph)
    return render_template('lockquiz/review.html', recs=recs, photos=photos, show=_show, verdicts=LQR.FACE_VERDICTS,
                           photo_days=get_setting('lq_photo_days', '30'))


@app.route('/lockquiz/photo/<int:pid>')
@login_required
def lq_photo(pid):
    """答题照片。只给本家庭家长和有人脸复核权限的人；每次查看记操作日志。"""
    _lq_review_guard()                    # 先过模块闸（家庭答题查看 / 人脸复核），再判这张照片归不归他看
    ph = LqPhoto.query.get_or_404(pid)
    if not _lq_can_see_photos(ph.owner_id) or not os.path.exists(ph.path or ''):
        abort(404)
    audit('view', 'lockquiz', target='photo:%s' % ph.id, detail='查看答题照片（记录 #%s）' % ph.record_id)
    resp = send_file(ph.path, mimetype='image/jpeg')
    resp.headers['Cache-Control'] = 'private, no-store'
    return resp


@app.route('/lockquiz/videos', methods=['GET', 'POST'])
@login_required
def lq_videos():
    """家长上传教学视频 → 同步到孩子电脑，在锁屏里受控播放（可挂到某一节拼读课）。"""
    _lq_guard('view')
    if request.method == 'POST':
        _lq_guard('edit')
        act = request.form.get('act')
        if act == 'upload':
            f = request.files.get('file')
            _title = (request.form.get('title') or '').strip()[:80]
            _ext = os.path.splitext((f.filename if f else '') or '')[1].lower()
            if not f or _ext not in ('.mp4', '.webm') or not _title:
                flash('请选择 mp4 或 webm 视频，并填写标题', 'danger')
                return redirect(url_for('lq_videos'))
            import hashlib as _hl9, uuid as _uu9
            _dir = os.path.join(LQ_MEDIA_DIR, 'videos', str(current_user.id))
            os.makedirs(_dir, exist_ok=True)
            _p = os.path.join(_dir, _uu9.uuid4().hex + _ext)
            f.save(_p)
            _h = _hl9.sha256()
            with open(_p, 'rb') as _fh:
                for _chunk in iter(lambda: _fh.read(1 << 20), b''):
                    _h.update(_chunk)
            _lk = request.form.get('lesson_key') or ''
            v = LqVideo(owner_id=current_user.id, title=_title, subject=request.form.get('subject') or '英语',
                        lesson_key=_lk if (_lk in dict(LQR.PHONICS_LESSONS) or re.fullmatch(r'[\w-]{1,40}:[\w-]{1,20}', _lk)) else '',
                        grades=','.join(g for g in request.form.getlist('grades') if g in LQR.GRADES),
                        path=_p, size=os.path.getsize(_p), sha256=_h.hexdigest(), is_active=True)
            db.session.add(v)
            db.session.commit()
            audit('create', 'lockquiz', target='video:%s' % v.id, detail='上传教学视频「%s」（%.1f MB）' % (v.title, v.size / 1048576))
            flash('已上传「%s」。孩子电脑下次同步时自动下载（视频大的话要几分钟）。' % v.title, 'success')
        elif act in ('toggle', 'delete'):
            v = _lq_owned(LqVideo, request.form.get('vid', type=int))
            if act == 'toggle':
                v.is_active = not v.is_active
                flash('「%s」已%s' % (v.title, '启用' if v.is_active else '停用（电脑上会删掉本地副本）'), 'success')
            else:
                try:
                    os.remove(v.path)
                except OSError:
                    _swallow()
                db.session.delete(v)
                flash('已删除「%s」' % v.title, 'success')
            db.session.commit()
        return redirect(url_for('lq_videos'))
    vids = _lq_scope(LqVideo).order_by(LqVideo.id.desc()).all()
    import lq_textbooks as _TB
    _units, _names = {}, dict(LQR.PHONICS_LESSONS)
    for bk, b in dict(_TB.BOOKS, **_lq_load_books()).items():          # 课本单元也能挂视频：答错这个单元的题自动播放
        _units[(bk, b['title'])] = [('%s:%s' % (bk, u['key']), u['title']) for u in b['units']]
        _names.update({'%s:%s' % (bk, u['key']): '%s · %s' % (b['title'], u['title']) for u in b['units']})
    return render_template('lockquiz/videos.html', vids=vids, lessons=LQR.PHONICS_LESSONS, grades=LQR.GRADES,
                           units_by_book=_units, lesson_name=_names,
                           can_edit=(current_user.role == 'admin' or current_user.has_perm('lockquiz.edit')))



# ─────────────── 家庭答题 · 电脑端远程更新（2026-09-25） ───────────────
@app.route('/api/lockquiz/update/<int:uid>')
def lq_api_update(uid):
    """电脑下载更新包（设备密钥鉴权，只给「已发布」的那一个）。"""
    if not _license_ok('lockquiz.view'):
        return _lq_api_err('本系统未开通「家庭答题」模块', 403)
    dev = _lq_device_auth()
    if dev is None:
        return _lq_api_err('设备未配对或密钥无效', 401)
    u = LqUpdate.query.get(uid)
    if u is None or not u.is_active or not os.path.exists(u.path or ''):
        return _lq_api_err('更新包不存在或未发布', 404)
    return send_file(u.path, mimetype='application/zip', as_attachment=True, download_name='update-%s.zip' % u.version)


LQ_PC_STATES = {                                        # 2.59 心跳 detail → 网页上的叫法 / 颜色（现场：「在 CRM 系统端展示电脑目前的状态，是解锁，还是答题，还是休息」）
    'quiz': ('答题中', 'primary'), 'face_gate': ('人脸核验', 'info'), 'paused_face': ('暂停等本人回来', 'warning'), 'pick': ('停在选名字页', 'secondary'),
    'explain': ('看错题讲解', 'info'), 'checkin': ('打卡中', 'primary'), 'video': ('看讲解视频', 'info'), 'material': ('看作业资料', 'info'),
    'rest': ('休息倒计时', 'secondary'), 'quiz_unlocked': ('答题通过 · 已解锁', 'success'), 'parent_unlocked': ('家长解锁 · 已解锁', 'success'),
    'unlocked': ('已解锁', 'success'), 'push': ('看作业资料', 'info'),
    'wx_share': ('打完卡发微信群', 'info'),
}
LQ_GUARD_ACTS = {'close': '关掉', 'min': '最小化', 'popup': '收起'}


def _lq_pc_state(dev):
    """这台电脑现在在干什么（给设备页 / 总览 / live.json）。只认 2.59 起的心跳；老版本只有 screen。
    返回 {'key','label','cls','who','until','age','fresh','guard':[...],'text'}；没心跳 → key ''。"""
    try:
        us = ((json.loads(dev.status_json or '{}') or {}).get('update_state') or {}).get('ui_state') or {}
    except ValueError:
        us = {}
    if not us or not us.get('screen'):
        return {'key': '', 'label': '', 'cls': 'secondary', 'who': '', 'until': '', 'age': None, 'fresh': False, 'guard': [], 'text': ''}
    key = us.get('detail') or us.get('screen') or ''
    label, cls = LQ_PC_STATES.get(key, (key, 'secondary'))
    age = int(us.get('age') or 0)
    fresh = age < 180 and _lq_online(dev)
    who, until = us.get('who') or '', us.get('until') or ''
    # 2.60 倒计时（2026-10-22「答题解锁后，还需要增加倒数关闭时间…还需要匹配上学时间段」）：电脑报「还剩几秒锁屏 / 开放」+ 原因 + 当前上学时段；
    #   网页按「报上来的剩余秒数 − 心跳过去了几秒」算，不受两边时钟差影响
    try:
        _lf = int(us.get('left', -1))
    except (TypeError, ValueError):
        _lf = -1
    left = max(0, _lf - age) if _lf >= 0 else -1
    why, period = us.get('why') or '', us.get('period') or ''
    text = label + ('（%s）' % who if who else '') + ('，到 %s' % until if until and (key.endswith('unlocked') or key == 'rest') else '')
    if left >= 0 and (key.endswith('unlocked') or key == 'rest'):
        text += ' · %s %s' % ('还剩' if key != 'rest' else '还要等', _lq_dur(left))
    if period and key.endswith('unlocked'):
        text += '（%s）' % period
    if not fresh:
        text = (text + ' · ' if text else '') + '%d 秒前的状态，心跳已停' % age if age else '（锁屏界面没在跑）'
        cls = 'secondary'
    guard = [g for g in (us.get('guard') or []) if isinstance(g, dict)][-10:]
    return {'key': key, 'label': label, 'cls': cls, 'who': who, 'until': until, 'age': age, 'fresh': fresh, 'guard': guard, 'text': text,
            'left': left if fresh else -1, 'why': why, 'period': period}


def _lq_dur(sec):
    """剩余秒数 → 「25 分钟」「1 小时 5 分」「40 秒」（网页倒计时的服务端初值；页面上 JS 每秒接着走）。"""
    sec = max(0, int(sec or 0))
    if sec < 60:
        return '%d 秒' % sec
    m = sec // 60
    return ('%d 小时 %d 分' % (m // 60, m % 60)) if m >= 60 else '%d 分钟' % m


def _lq_ui_verdict(us):
    """这台电脑锁屏界面实际在跑什么版本（孩子屏幕上看到的那个），和装好的新版对不对得上。
    依据（新到旧）：界面心跳 ui_state（2.42 起，带画面和几秒前）→ 界面写的版本文件 ui_running（2.41）→
    界面进程的启动时间早于新版装好时间（老界面什么都不写时，只能这样判断它还是旧代码）。"""
    inst = us.get('installed') or ''
    st = us.get('ui_state') or {}
    screens = {'pick': '停在选名字页', 'quiz': '有人在答题 / 打卡', 'rest': '休息倒计时', 'unlocked': '没锁屏'}
    if st.get('version'):
        ok = not inst or st['version'] == inst
        return {'ver': st['version'], 'ok': ok and st.get('age', 999) < 180, 'known': True,
                'text': '锁屏界面 v%s · %s · %d 秒前' % (st['version'], screens.get(st.get('screen'), st.get('screen', '')), st.get('age', 0))
                        + ('' if st.get('age', 999) < 180 else '（心跳停了：界面可能没在运行）')}
    if us.get('ui_running'):
        return {'ver': us['ui_running'], 'ok': not inst or us['ui_running'] == inst, 'known': True, 'text': '锁屏界面 v%s' % us['ui_running']}
    procs, at = us.get('ui_procs') or [], us.get('installed_at') or 0
    if procs and at:
        old = [p for p in procs if p.get('started', 0) < at - 5]
        if old:
            return {'ver': '', 'ok': False, 'known': False,
                    'text': '锁屏界面还是旧代码（进程是 %s 开的，早于 %s 装好新版）' % (
                        datetime.fromtimestamp(min(p['started'] for p in old)).strftime('%m-%d %H:%M'), inst)}
        return {'ver': inst, 'ok': True, 'known': True, 'text': '锁屏界面是新版装好之后开的，应为 v%s' % inst}
    if not us:
        return {'ver': '', 'ok': False, 'known': False, 'text': ''}
    return {'ver': '', 'ok': False, 'known': False, 'text': '锁屏界面版本未知（旧版界面不上报；装好 2.42 后会实时显示）'}


@app.route('/lockquiz/updates', methods=['GET', 'POST'])
@login_required
def lq_updates():
    """★ 现场：「每次更新都需要更改 LockQuiz 包吗？是否可以远程直接下达更新」。
    上传更新包 → 发布 → 所有已配对电脑半分钟内下载、校验、换新代码（锁屏空闲时生效）。
    ⚠ 发布 = 在所有电脑上以 SYSTEM 身份运行这份代码：只给「全局设置」权限的人，每步记操作日志。"""
    _lq_guard('global_cfg')
    if request.method == 'POST' and request.form.get('act') == 'restart_ui':
        # ★ 2026-09-30「控制端已经更新很久了，电脑端还是原先的，这个问题必须要解决」：网页一键让电脑立刻把锁屏界面换成新版
        _d9 = LqDevice.query.get_or_404(request.form.get('did', type=int))
        set_setting('lq_cmd:%d' % _d9.id, json.dumps({'id': _lq_uuid.uuid4().hex[:12], 'action': 'restart_ui',
                                                      'at': get_local_now().strftime('%m-%d %H:%M:%S')}))
        audit('update', 'lockquiz', target='device:%d' % _d9.id, detail='让电脑立即把锁屏界面换成新版')
        flash('已通知「%s」：下次同步（半分钟内）立刻重启锁屏界面换成新版；这页会自动刷新，看到「锁屏界面 v新版号 ✓」就好了' % _d9.name, 'success')
        return redirect(url_for('lq_updates'))
    if request.method == 'POST' and request.form.get('act') == 'retry_update':
        _d9 = LqDevice.query.get_or_404(request.form.get('did', type=int))
        _v9 = re.sub(r'[^0-9A-Za-z._-]', '', request.form.get('ver') or '')[:20]
        if _v9:
            set_setting('lq_retry_update:%d' % _d9.id, _v9)
            audit('update', 'lockquiz', target='device:%d' % _d9.id, detail='让电脑重试更新 %s' % _v9)
            flash('已通知「%s」重试 %s：下次同步（半分钟内）去掉失败标记、重新下载安装' % (_d9.name, _v9), 'success')
        return redirect(url_for('lq_updates'))
    if request.method == 'POST' and request.form.get('act') in ('models_fetch', 'models_upload'):
        if request.form.get('act') == 'models_fetch':
            set_setting('lq_model_tried', str(int(time.time())))
            import threading as _thm2
            _thm2.Thread(target=_lq_fetch_models, daemon=True).start()
            flash('已开始从 OpenCV 官方仓库下载人脸识别模型（约 38MB），一两分钟后刷新本页看结果', 'success')
        else:
            f = request.files.get('model')
            spec = next((m for m in LQ_FACE_MODELS if f and m[0] == os.path.basename(f.filename or '')), None)
            if spec is None:
                flash('文件名要是 %s 之一' % ' / '.join(m[0] for m in LQ_FACE_MODELS), 'danger')
            else:
                os.makedirs(LQ_MODEL_DIR, exist_ok=True)
                dst = os.path.join(LQ_MODEL_DIR, spec[0])
                f.save(dst + '.part')
                with open(dst + '.part', 'rb') as _fh:
                    _head = _fh.read(4)
                if _lq_model_valid(_head, os.path.getsize(dst + '.part'), spec[2], spec[3]):
                    os.replace(dst + '.part', dst)
                    flash('已上传 %s' % spec[0], 'success')
                    audit('update', 'lockquiz', target='model:%s' % spec[0], detail='上传人脸识别模型')
                else:
                    os.remove(dst + '.part')
                    flash('这不是有效的模型文件（大小或格式不对）', 'danger')
        return redirect(url_for('lq_updates'))
    if request.method == 'POST':
        act = request.form.get('act')
        if act == 'upload':
            f = request.files.get('file')
            data = f.read(25 * 1024 * 1024 + 1) if f else b''
            if not data or len(data) > 25 * 1024 * 1024:
                flash('请选择更新包（zip，25 MB 以内）', 'danger')
                return redirect(url_for('lq_updates'))
            # ★ 2026-11-08 现场：传成了「电脑端手动更新-x.zip」（里面套着 LockQuiz-update-x.zip + 手动更新脚本）→ 自动取里面那个
            try:
                import zipfile as _zfu
                with _zfu.ZipFile(io.BytesIO(data)) as _zu:
                    _inner = [n_ for n_ in _zu.namelist() if re.fullmatch(r'LockQuiz-update-[0-9A-Za-z._-]+\.zip', n_.rsplit('/', 1)[-1])]
                    if _inner and 'manifest.json' not in _zu.namelist():
                        data = _zu.read(sorted(_inner)[-1])
            except Exception:                                    # noqa: BLE001  不是 zip：交给下面的校验报错
                pass
            ver, n, err = LQR.check_update_zip(data)
            if err:
                flash('更新包不能用：%s（要传的是 LockQuiz-update-版本号.zip；「电脑端手动更新」工具包也可以，会自动取里面的更新包）' % err, 'danger')
                return redirect(url_for('lq_updates'))
            if LqUpdate.query.filter_by(version=ver).first():
                flash('版本 %s 已经上传过了；要重传请先删除旧的' % ver, 'warning')
                return redirect(url_for('lq_updates'))
            import hashlib as _hlu
            _dir = os.path.join(LQ_MEDIA_DIR, 'updates')
            os.makedirs(_dir, exist_ok=True)
            _p = os.path.join(_dir, 'update-%s.zip' % ver)
            with open(_p, 'wb') as _fh:
                _fh.write(data)
            u = LqUpdate(version=ver, notes=(request.form.get('notes') or '').strip()[:500], path=_p, size=len(data),
                         sha256=_hlu.sha256(data).hexdigest(), files=n, is_active=False, created_by_id=current_user.id)
            db.session.add(u)
            db.session.commit()
            audit('create', 'lockquiz', target='update:%s' % ver, detail='上传电脑端更新包 %s（%d 个文件）' % (ver, n))
            flash('已上传 %s（%d 个文件，校验通过）。确认无误后点「发布」。' % (ver, n), 'success')
        elif act in ('publish', 'unpublish', 'delete'):
            u = LqUpdate.query.get_or_404(request.form.get('uid', type=int))
            if act == 'publish':
                LqUpdate.query.update({LqUpdate.is_active: False})
                u.is_active = True
                u.published_at = u.published_at or get_local_now()
                _msg = '已发布 %s：电脑同步时（半分钟内）自动下载安装，锁屏空闲时生效' % u.version
            elif act == 'unpublish':
                u.is_active = False
                _msg = '已停止发布 %s（已经装上的电脑不会退回）' % u.version
            else:
                try:
                    os.remove(u.path)
                except OSError:
                    _swallow()
                db.session.delete(u)
                _msg = '已删除 %s' % u.version
            db.session.commit()
            audit('update', 'lockquiz', target='update:%s' % u.version, detail=_msg)
            flash(_msg, 'success')
        return redirect(url_for('lq_updates'))
    ups = LqUpdate.query.order_by(LqUpdate.id.desc()).all()
    devs = LqDevice.query.filter_by(is_active=True).order_by(LqDevice.id).all()
    live = next((u for u in ups if u.is_active), None)
    # ★ 2026-09-26 现场：「2.19 实际已经发版，但上传了 2.20 又显示没有发版」—— 发布新版本会把旧的撤下（同一时间只发一个），
    #   旧的原来只剩「未发布」一种说法。现在按真实情况分：当前 / 已被新版取代 / 已停止发布 / 未发布，并显示几台电脑在用。
    using = {}
    for d in devs:
        if d.client_version:
            using[d.client_version] = using.get(d.client_version, 0) + 1
    state = {}
    for u in ups:
        was = bool(u.published_at) or using.get(u.version, 0) > 0         # 老数据没记发布时间：有电脑在用就说明发过
        if u.is_active:
            state[u.id] = ('current', '已发布（当前）')
        elif was and live and LQR.version_newer(live.version, u.version):
            state[u.id] = ('superseded', '已被 %s 取代' % live.version)
        elif was:
            state[u.id] = ('stopped', '已停止发布')
        else:
            state[u.id] = ('draft', '未发布')
    upd_states = {}
    for _dv in devs:                                        # 2026-09-28：每台电脑上报的更新情况（卡在哪、为什么）
        try:
            upd_states[_dv.id] = (json.loads(_dv.status_json or '{}') or {}).get('update_state') or {}
        except (ValueError, TypeError, AttributeError):
            upd_states[_dv.id] = {}
    ui_view, cmds = {}, {}
    for _dv in devs:
        ui_view[_dv.id] = _lq_ui_verdict(upd_states.get(_dv.id) or {})
        try:
            cmds[_dv.id] = json.loads(get_setting('lq_cmd:%d' % _dv.id, '') or '{}')
        except ValueError:
            cmds[_dv.id] = {}
    # ★ 2026-11-08「既然电脑端自动更新，那么电脑端更新也加入目前自动更新的进展」：每台电脑归到一个阶段，页面顶部显示总进度
    prog = {'items': [], 'done': 0, 'total': 0}
    if live:
        for _dv in devs:
            if _dv.kind == 'web' or not _dv.key_hash:
                continue                                  # 网页答题（iPad）没有电脑端
            _us = upd_states.get(_dv.id) or {}
            _ver = (ui_view.get(_dv.id) or {}).get('ver') or _us.get('ui_running') or _dv.client_version or ''
            _on = _lq_online(_dv)
            _seen = _dv.last_seen.strftime('%m-%d %H:%M') if _dv.last_seen else '从没连上'
            if _ver and not LQR.version_newer(live.version, _ver):
                st9 = ('done', '✔ 已是新版 %s' % _ver)
            elif live.version in (_us.get('bad') or {}):
                st9 = ('fail', '✘ %s 装不上：%s' % (live.version, str((_us.get('bad') or {}).get(live.version) or '')[:60]))
            elif _us.get('installed') == live.version:
                st9 = ('ready', '⏳ 已下载装好 %s，锁屏空闲时自动换上（现在 %s）' % (live.version, _ver or '—'))
            elif _on:
                st9 = ('going', '⬇ 在线，正在自动更新（现在 %s，一般几分钟内完成）' % (_ver or '—'))
            else:
                st9 = ('offline', '💤 离线（最后在线 %s），开机联网后自动更新（现在 %s）' % (_seen, _ver or '—'))
            prog['items'].append({'id': _dv.id, 'name': _dv.name, 'stage': st9[0], 'text': st9[1]})
        prog['total'] = len(prog['items'])
        prog['done'] = sum(1 for x in prog['items'] if x['stage'] == 'done')
    return render_template('lockquiz/updates.html', ups=ups, devs=devs, live=live, online=_lq_online, upd_states=upd_states,
                           ui_view=ui_view, cmds=cmds, prog=prog,
                           face_models=_lq_models(), model_status=get_setting('lq_model_status', ''),
                           newer=LQR.version_newer, state=state, using=using)



# ─────────────── 家庭答题 · 网页版答题（iPad / 手机，2026-09-25） ───────────────
# 现场：「iPad 网页版答题的方案 做」。苹果不允许第三方程序锁住 iPad，所以分工是：
#   · 锁：家长用苹果「屏幕使用时间」管 iPad（停用时间 / App 限额），答题网页设为始终允许；
#   · 答：孩子在 Safari 打开这个页面答题（可添加到主屏幕），题库/进度/积分/解析与电脑端同一套；
#   · 放行：答完家长铃铛收到提醒，在自己 iPhone 上批准「屏幕使用时间」的延长请求（苹果只允许家长手动放行）。
# 题目和答案都存在服务端（LqWebSession），页面只拿题面 —— 孩子在浏览器里翻不到答案。
import random as _lq_rand
import threading as _lq_th
import uuid as _lq_uuid

_LQ_ENGINE_LOCK = _lq_th.Lock()          # 出题引擎用模块级的进度/拼读开关，多线程下按锁串行
_LQ_ICON = {}


def _lq_qr_png_b64(text, box=8):
    """二维码 PNG 的 base64（网页 <img> 和电脑锁屏 Tk 都能直接用）。"""
    import base64 as _b64q
    import qrcode
    _img = qrcode.make(text, box_size=box, border=3)
    _buf = io.BytesIO()
    _img.save(_buf, format='PNG')
    return _b64q.b64encode(_buf.getvalue()).decode('ascii')


# ─────────── 家长扫码确认（2026-10-10「家庭答题电脑端的家长登入更改为扫码绑定登入，不用再输入密码」）───────────
# 电脑上要家长出面的四处（锁屏「家长解锁」、人脸认不出时「家长确认是本人」、托盘「退出锁屏答题」、「家长设置」登录）
# 改成：电脑屏幕出一个二维码 → 家长用手机扫 → 手机上登录 CRM（一般已经登着）→ 看清是哪台电脑要做什么、点「同意」→ 电脑 2 秒内放行。
# 二维码 5 分钟有效、只能用一次；只有这台电脑所属的家长（或能看全部家庭的管理员）能同意。电脑没网时电脑端还能退回输密码。
LQ_PQ_TTL = 300
LQ_PQ_PURPOSES = {'unlock': '家长解锁（开放电脑）', 'confirm': '确认是孩子本人（人脸没认出来）', 'exit': '退出锁屏答题程序', 'admin': '打开「家长设置」'}


def _lq_pq_all():
    try:
        d = json.loads(get_setting('lq_parent_qr', '') or '{}')
    except ValueError:
        d = {}
    now = time.time()
    return {k: v for k, v in d.items() if isinstance(v, dict) and float(v.get('exp') or 0) > now - 600}


def _lq_pq_save(d):
    set_setting('lq_parent_qr', json.dumps(d, ensure_ascii=False))


@app.route('/api/lockquiz/parent-qr', methods=['POST'])
def api_lockquiz_parent_qr():
    """电脑要一个家长确认二维码：{purpose, member?} → {token, url, qr(PNG base64), ttl}。"""
    dev = _lq_device_auth()
    if dev is None:
        return _lq_api_err('设备未配对或密钥不对', 401)
    d = request.get_json(silent=True) or {}
    purpose = d.get('purpose') if d.get('purpose') in LQ_PQ_PURPOSES else 'unlock'
    import secrets as _scq
    tok = _scq.token_urlsafe(18)
    allq = _lq_pq_all()
    allq = {k: v for k, v in allq.items() if not (v.get('dev') == dev.id and v.get('status') == 'wait')}   # 同一台电脑只留最新的一个
    allq[tok] = {'dev': dev.id, 'owner': dev.owner_id, 'purpose': purpose, 'member': str(d.get('member') or '')[:40],
                 'minutes': int(d.get('minutes') or 0), 'exp': time.time() + LQ_PQ_TTL, 'status': 'wait'}
    _lq_pq_save(allq)
    url = _lq_public_base() + url_for('lq_parent_qr_page', tok=tok)
    return jsonify(ok=True, token=tok, url=url, qr=_lq_qr_png_b64(url, box=6), ttl=LQ_PQ_TTL)


@app.route('/api/lockquiz/parent-qr/<tok>', methods=['GET', 'POST'])
def api_lockquiz_parent_qr_poll(tok):
    """电脑轮询：wait / ok / denied / expired。ok 之后这个码作废（只能用一次）。"""
    dev = _lq_device_auth()
    if dev is None:
        return _lq_api_err('设备未配对或密钥不对', 401)
    allq = _lq_pq_all()
    v = allq.get(tok)
    if not v or v.get('dev') != dev.id:
        return jsonify(ok=True, status='expired')
    if v['status'] == 'wait' and time.time() > float(v['exp']):
        return jsonify(ok=True, status='expired')
    if v['status'] in ('ok', 'denied'):
        allq.pop(tok, None)
        _lq_pq_save(allq)
    return jsonify(ok=True, status=v['status'], who=v.get('who', ''))


@app.route('/lq/pq/<tok>', methods=['GET', 'POST'])
@login_required
def lq_parent_qr_page(tok):
    """家长手机扫码打开：看清是哪台电脑、要做什么 → 同意 / 拒绝。"""
    allq = _lq_pq_all()
    v = allq.get(tok)
    dev = db.session.get(LqDevice, int(v['dev'])) if v else None
    why = ''
    if not v or dev is None:
        why = '二维码已失效（5 分钟有效、只能用一次）：在电脑上重新点一次'
    elif v['status'] != 'wait':
        why = '这个二维码已经处理过了（%s）' % ('已同意' if v['status'] == 'ok' else '已拒绝')
    elif time.time() > float(v['exp']):
        why = '二维码已过期：在电脑上重新点一次'
    elif not (current_user.role == 'admin' or current_user.has_perm('lockquiz.view')) or (dev.owner_id != current_user.id and not _lq_all()):
        why = '这台电脑不是你家的（只有电脑所属的家长能同意）'
    done = ''
    auto = session.pop('lq_pq_auto', '') == tok                # 扫码 → 登录 → 回到这页：本人刚登录确认过身份，直接同意
    if not why and (request.method == 'POST' or auto):
        ok = auto or request.form.get('act') == 'ok'
        v['status'] = 'ok' if ok else 'denied'
        v['who'] = current_user.display_name or current_user.username
        allq[tok] = v
        _lq_pq_save(allq)
        try:
            audit('update', 'lockquiz', target='device:%s' % dev.id, detail='扫码%s：%s（%s）' % ('同意' if ok else '拒绝', LQ_PQ_PURPOSES.get(v['purpose']), dev.name))
        except Exception:                                     # noqa: BLE001
            _swallow()
        done = '已同意，电脑几秒内就会放行' if ok else '已拒绝'
    # 同意之后：手机直接进这台电脑的家庭答题设置页（家长设置 / 密码 / 时段都在那里），不用再自己去模块里找
    can_dev = bool(dev) and (current_user.role == 'admin' or current_user.has_perm('lockquiz.view')) and (dev.owner_id == current_user.id or _lq_all())
    go = url_for('lq_device', did=dev.id) if can_dev else ''
    return render_template('lockquiz/parent_qr.html', why=why, done=done, dev=dev, v=v or {}, auto=auto and bool(done), go=go,
                           go_auto=bool(go and done and '同意' in done and (v or {}).get('purpose') == 'admin'),
                           what=LQ_PQ_PURPOSES.get((v or {}).get('purpose'), ''))


def _lq_qr_svg(text):
    """答题链接二维码。用 PNG（本身就是白底）而不是 SVG —— 不再抄一份「SVG 补白底」的写法（那份只许有两处，回归钉着）。"""
    return '<img alt="答题链接二维码" style="width:100%%;max-width:220px;image-rendering:pixelated" src="data:image/png;base64,%s">' \
        % _lq_qr_png_b64(text)


def _lq_web_links(owner_id):
    """这个家庭的 iPad / 手机答题网址（总览页显示、同步给电脑在锁屏上放二维码）。"""
    return [(d, _lq_public_base() + url_for('lq_web_quiz', token=d.web_token))
            for d in LqDevice.query.filter_by(owner_id=owner_id, is_active=True, kind='web').order_by(LqDevice.id).all()
            if d.web_token]


LQ_AUTO_CK_N = {'英语': 5, '语文': 6}                     # 系统每天出几句（英语跟读 5 句；语文朗读 6 句 ≈ 一段）


# ═══════════════ v3.111 英语单词速记手册 + 每日听写（2026-11-07「家庭打卡还缺少英语听写：系统语音出题，孩子在电脑上拼出来；
#   作业帮单词速记手册也要做进系统（字母表 / 自然拼读 / 字母组合 / 国际音标 / 课内单词），在电脑上展示；每天出题听写，
#   英文写中文、中文写英文；电脑可以切换手写和拼音」）——
#   页面在网页答题（templates/lockquiz/webquiz.html，电脑锁屏「在电脑上打卡」用受控 Edge 打开的就是它）→ 电脑端不用升级。
#   听写 = 每日打卡里的一项（系统自动布置，kind='dictation'），写完按正确率打分，≥ 60 分达标发积分（和其它打卡一样）。
import lq_words as LQW  # noqa: E402
import lq_cnwords as LQCN  # noqa: E402  ★ 2026-11-09 语文默写
LQ_DICT_DIR = os.path.join(INSTANCE, 'dictation')
LQ_WB_DIR = os.path.join(BASE_DIR, 'static', 'wb')                # 单词手册读音包（tools/gen_wb_audio.py 离线生成，英音女声，不花钱、不用 Key）
_WB_IDX = {}


def _wb_index():
    """读音包索引 {'f': {key: 文件}, 'a': {/音标/: key}}；key：l:a 字母名、p:音素、w:单词、s:例句（按单词）。"""
    if not _WB_IDX:
        try:
            with open(os.path.join(LQ_WB_DIR, 'index.json'), encoding='utf-8') as f:
                _WB_IDX.update(json.load(f))
        except (OSError, ValueError):
            _WB_IDX.update(f={}, a={})
    return _WB_IDX


def _wb_file(key):
    fn = (_wb_index().get('f') or {}).get(key)
    fp = os.path.join(LQ_WB_DIR, fn) if fn else None
    return fp if fp and os.path.exists(fp) else None


def _lq_asr_short(b64, mime):
    """孩子跟读 / 说答案的短录音 → 文字（通义 qwen3-asr-flash；和宠物聊天、电脑端跟读同一条通道）。认不出 / 没 Key → None。"""
    if os.environ.get('OT_REGRESS'):
        return None
    cfg = _lq_asr_cfg()
    if cfg is None:
        return None
    mime = mime if re.fullmatch(r'audio/[a-z0-9.+-]+', mime or '') else 'audio/webm'
    ok, heard, _r, _a = _lq_ai_call([{'role': 'user', 'content': [
        {'type': 'input_audio', 'input_audio': {'data': 'data:%s;base64,%s' % (mime, b64)}}]}], 200, cfg, 30, 'asr')
    return re.sub(r'\s+', ' ', str(heard or '')).strip()[:200] if ok else None


LQ_ASK_DAILY = 80                                            # 每台设备每天问老师上限（防孩子刷着玩）
_LQ_ASK_DIR = os.path.join(INSTANCE, 'ask_cache')


def _lq_ask_teacher(dev_id, grade, q, user, kid_q=''):
    """「🤔 问老师」：按年级一步一步讲这道题（讲思路、不只报答案），答错的讲错在哪；孩子还可以追问一句。
    → (ok, 文字)。同一道题同样的问法缓存起来（再问不花钱）；没 Key / 超次数给本地讲解兜底。"""
    import hashlib as _hq
    import lq_questions as LQQ
    text = str(q.get('text') or '')[:600]
    ans = str(q.get('answer') or '')[:80]
    opts = [str(o)[:60] for o in (q.get('options') or [])][:6]
    user = str(user or '')[:80]
    kid_q = LQAI.kid_input_ok(kid_q)
    subj = str(q.get('subject') or '')[:10]
    explain = str(q.get('explain') or '')[:300]
    key = _hq.sha1(json.dumps([grade, subj, text, ans, opts, user if user != ans else '', kid_q], ensure_ascii=False).encode()).hexdigest()[:24]
    fp = os.path.join(_LQ_ASK_DIR, key + '.txt')
    try:
        with open(fp, encoding='utf-8') as f:
            return True, f.read()
    except OSError:
        pass
    _gen = '先把题目再读一遍，找出题目问的是什么，再一步一步做。'
    if user:
        local = ('正确答案是 %s。' % ans) + (explain if explain and explain != '正确答案是 %s' % ans else _gen)
    else:                                                    # 还没作答：本地讲解也不能说出答案
        local = (LQQ.mask_answer(explain, ans) if explain and explain != '正确答案是 %s' % ans else '') or _gen
    cfg = _lq_asr_cfg()
    if cfg is None or os.environ.get('OT_REGRESS'):
        return False, local
    used = {}
    setting_json_update('lq_ask_n:%d' % dev_id, lambda d_: used.update(n=(int(d_.get('n') or 0) if d_.get('day') == get_local_now().strftime('%Y-%m-%d') else 0))
                        or d_.update(day=get_local_now().strftime('%Y-%m-%d'), n=used['n'] + 1))
    if used.get('n', 0) >= LQ_ASK_DAILY:
        return False, '今天问老师的次数用完啦，先看看下面的讲解。' + local
    sys_p = ('你是一位耐心的小学 / 初中老师，正在给一个%s的孩子讲题。要求：用孩子听得懂的口语，分 2~4 小步讲清楚「怎么想、怎么做」，'
             '每步一句；数学要把算式和每一步结果写出来；孩子答错了先说错在哪（不批评）；最后一句鼓励。不超过 150 字，不用 Markdown 符号，不要列表编号以外的格式。'
             '只讲这道题和学习相关的内容；孩子问与学习无关的事，温和地把话题带回题目。') % (grade or '小学')
    msg = '科目：%s\n题目：%s\n%s正确答案：%s\n%s%s%s' % (
        subj, text, ('选项：' + ' / '.join(opts) + '\n') if opts else '', ans,
        ('孩子的答案：%s（%s）\n' % (user, '对' if user == ans else '错')) if user else '孩子还没作答，只讲思路，不要直接说出答案。\n',
        ('参考讲解：%s\n' % explain) if explain else '', ('孩子追问：%s' % kid_q) if kid_q else '')
    if not user:
        msg = msg.replace('正确答案：%s\n' % ans, '（答案先保密）\n')
    ok, txt, _r, _a = _lq_ai_call([{'role': 'system', 'content': sys_p}, {'role': 'user', 'content': msg}], 400,
                                  dict(cfg, model=_lq_model('text')), 25, '问老师')
    txt = re.sub(r'[*#`>]+', '', str(txt or '')).strip()
    if not ok or not txt:
        return False, local
    if not user and ans and len(ans) >= 2 and ans in txt:                 # 没作答时不能把答案说出来
        txt = txt.replace(ans, '（答案）')
    try:
        os.makedirs(_LQ_ASK_DIR, exist_ok=True)
        with open(fp, 'w', encoding='utf-8') as f:
            f.write(txt[:800])
    except OSError:
        pass
    return True, txt[:800]


@app.route('/api/lockquiz/ask', methods=['POST'])
def api_lockquiz_ask():
    """电脑端「🤔 问老师」：{grade, q: {subject, text, answer, options, explain}, user, ask(孩子追问的话) 或 audio(说的追问, WAV base64)}
    → {ok, ai(是不是 AI 讲的), text, heard}。"""
    dev = _lq_device_auth()
    if dev is None:
        return jsonify(ok=False, error='设备未配对或密钥不对'), 401
    d = request.get_json(silent=True) or {}
    q = d.get('q') if isinstance(d.get('q'), dict) else {}
    if not str(q.get('text') or '').strip():
        return jsonify(ok=False, error='没有题目')
    ask, heard = str(d.get('ask') or ''), ''
    if not ask and d.get('audio'):
        aud = str(d.get('audio') or '')
        if len(aud) > 3 * 1024 * 1024:
            return jsonify(ok=False, error='说得太长啦，短一点再说一次')
        heard = _lq_asr_short(aud, 'audio/wav') or ''
        if not heard:
            return jsonify(ok=False, error='没听清，再说一次，或者打字问')
        ask = heard
    ok, txt = _lq_ask_teacher(dev.id, str(d.get('grade') or ''), q, d.get('user'), ask)
    return jsonify(ok=True, ai=ok, text=txt, heard=heard)


LQ_FOLLOW_DAILY = 300
LQ_OCR_DAILY = 400                                           # 每台设备每天最多手写识别 400 次


def _lq_dict_on(owner_id):
    return get_setting('lq_dict:%d' % int(owner_id or 0), '1') != '0'


def _lq_dict_n(owner_id):
    try:
        return max(3, min(30, int(get_setting('lq_dict_n:%d' % int(owner_id or 0), '') or LQW.DICT_N)))
    except ValueError:
        return LQW.DICT_N


def _lq_en_units(m):
    """这个孩子的英语课本：(书, 学过的单元, 预习单元)。没有英语课本 → (None, [], [])。"""
    import lq_textbooks as _TB
    import lq_questions as LQQ
    if not m:
        return None, [], []
    books = _lq_member_books(m)
    v = books.get('英语')
    allb = _TB.all_books()
    key = (v or {}).get('book')
    if key not in allb:
        return None, [], []
    learned, ahead = _TB.unit_sets(key, LQQ.book_page(v, key), (v or {}).get('preview', 1))
    return dict(allb[key], key=key), learned, ahead


def _lq_dict_words(m):
    """听写的词库：学过的单元 + 正在预习的单元（按课本顺序）。"""
    _b, learned, ahead = _lq_en_units(m)
    out = []
    for u in list(learned) + list(ahead):
        out += [(w, c) for w, c in LQR.unit_words(u)]
    return out


def _lq_dictcn_on(owner_id):
    return get_setting('lq_dictcn:%d' % int(owner_id or 0), '1') != '0'


def _lq_cn_grade(m):
    import lq_questions as LQQ
    try:
        return LQQ.GRADES.index((m or {}).get('grade') or '') - 2      # 一年级 = 1；幼儿园 ≤ 0
    except ValueError:
        return 0


def _lq_cn_pool(m):
    """★ 2026-11-09 语文默写的字词库：语文课本学过的单元 + 预习的那一课（写字表）；课本没录写字表 → 按年级常用生字。幼儿园不默写。"""
    import lq_textbooks as _TB
    import lq_questions as LQQ
    import lq_bank as _LB
    g = _lq_cn_grade(m)
    if g < 1:
        return []
    v = _lq_member_books(m).get('语文')
    key = (v or {}).get('book')
    units = []
    if key in _TB.all_books():
        learned, ahead = _TB.unit_sets(key, LQQ.book_page(v, key), (v or {}).get('preview', 1))
        units = [u for u in list(learned) + list(ahead) if u.get('chars')]
    fb = []
    for gg in range(max(1, g - 1), min(9, g) + 1):
        fb += list(_LB.SHENGZI.get(gg) or [])
    return LQCN.pool(units, fb)


def _lq_dict_key(owner_id, member, what):
    return 'lq_dict_%s:%d:%s' % (what, int(owner_id), member)


def _lq_dict_state(owner_id, member, cn=False):
    try:
        return json.loads(get_setting(_lq_dict_key(owner_id, member, 'cnst' if cn else 'st'), '') or '{}') or {}
    except ValueError:
        return {}


def _lq_dict_parent_items(task, cn):
    """★ 2026-11-09「家长选取书本上面的题目读取：选第几页，对应圈出来的内容听写」：家长布置的听写单（任务原文一行一个）→ 题目。"""
    out, seen = [], set()
    for ln in (task.target_text or '').splitlines():
        ln = ln.strip()
        if not ln or ln.startswith('#'):
            continue
        if cn:
            w = LQCN.norm(ln)[:8]
            if w and w not in seen:
                seen.add(w)
                out.append({'w': w, 'cn': LQCN.py_of(w), 'mode': 'cn_char' if len(w) == 1 else 'cn_word', 'les': task.title})
        else:
            mm = re.match(r"([A-Za-z][A-Za-z' .-]*[A-Za-z.]|[A-Za-z])\s*[=:：,，\s]?\s*(.*)$", ln)
            if mm and mm.group(1).strip().lower() not in seen:
                seen.add(mm.group(1).strip().lower())
                out.append({'w': mm.group(1).strip(), 'cn': mm.group(2).strip()[:40], 'mode': 'listen'})
    return out[:40]


def _lq_dict_today(owner_id, m, today, cn=False, task=None):
    """今天这一卷（第一次打开时按课本进度 + 复习计划出好，存起来，当天再进来还是这一卷、接着写）。cn=True：语文默写。
    task 是家长布置的听写单（source=parent、原文有内容）→ 就按家长圈的出，不按课本进度自动出。"""
    k = _lq_dict_key(owner_id, m['name'], 'cnday' if cn else 'day')
    try:
        cur = json.loads(get_setting(k, '') or '{}') or {}
    except ValueError:
        cur = {}
    tid = task.id if task is not None and (task.source or 'parent') == 'parent' and (task.target_text or '').strip() else 0
    if cur.get('day') == today and cur.get('items') and int(cur.get('task') or 0) == tid:
        return cur
    if tid:
        items = _lq_dict_parent_items(task, cn)
    elif cn:
        items = LQCN.pick_today(_lq_cn_pool(m), _lq_dict_state(owner_id, m['name'], True), today, _lq_dict_n(owner_id))
    else:
        items = LQW.pick_today(_lq_dict_words(m), _lq_dict_state(owner_id, m['name']), today, _lq_dict_n(owner_id))
    cur = {'day': today, 'items': items, 'round': 1, 'task': tid}
    set_setting(k, json.dumps(cur, ensure_ascii=False))
    return cur


def _lq_dict_public(it, i, reveal=False):
    """给孩子看的一题（没答之前不给答案：听音写单词只给几个字母，读音走 /say?i= 不在页面里出现单词）。"""
    mode = it['mode']
    if mode in LQCN.MODE_NAME:                              # ★ 语文默写：页面里不出现要写的字（读音走 /say?i=&lang=cn）
        out = {'i': i, 'mode': mode, 'mode_name': LQCN.MODE_NAME[mode], 'answered': 'ok' in it, 'n': len(it['w']),
               'prompt': '听一听，写出这个字' if mode == 'cn_char' else '听一听，写出这个词语', 'hints': it.get('hints') or 0,
               'hint_txt': [LQCN.hint(it, k) for k in range(1, int(it.get('hints') or 0) + 1)]}
        if 'ok' in it or reveal:
            out.update(ok=it.get('ok'), ans=it.get('ans', ''), via=it.get('via', ''), word=it['w'], cn=it.get('cn', ''), les=it.get('les', ''))
        return out
    d = LQW.detail(it['w']) or {}
    out = {'i': i, 'mode': mode, 'mode_name': LQW.MODE_NAME[mode], 'pic': d.get('pic', ''), 'answered': 'ok' in it,
           'hints': it.get('hints') or 0, 'hint_txt': [LQCN.en_hint(it, _lq_word_detail(it['w']), k) for k in range(1, int(it.get('hints') or 0) + 1)]}
    if mode == 'listen':
        out['prompt'] = '听一听，写出这个单词'
        out['hint'] = ' '.join('_' if ch.isalpha() else ch for ch in it['w'])
    elif mode == 'c2e':
        out['prompt'] = it['cn']
        out['hint'] = ' '.join('_' if ch.isalpha() else ch for ch in it['w'])
    else:
        out['prompt'] = it['w']
        out['ipa'] = d.get('ipa', '')
    if 'ok' in it or reveal:
        out.update(ok=it.get('ok'), ans=it.get('ans', ''), via=it.get('via', ''), word=it['w'], cn=it['cn'], ipa=d.get('ipa', ''),
                   ex=d.get('ex', ''), ex_cn=d.get('ex_cn', ''))
    return out


def _lq_ocr(img_b64, lang):
    """手写识别（通义 qwen-vl-ocr；认不出 / 没 Key → ''）。"""
    if os.environ.get('OT_REGRESS') or _lq_asr_cfg(False) is None:
        return ''
    prompt = ('图片里是小学生用鼠标手写的中文词语。只输出你认出来的汉字，不要解释，不要加标点；认不出就什么都不输出。' if lang == 'zh' else
              '图片里是小学生用鼠标手写的英文单词（可能有空格或撇号）。只输出认出来的字母，不要解释；认不出就什么都不输出。')
    for model in _lq_model_candidates('ocr')[:3]:         # ★ 2026-11-09 按清单自动挑（家长可在设置里改）
        try:
            r = _lq_ds('POST', '/api/v1/services/aigc/multimodal-generation/generation', {
                'model': model, 'input': {'messages': [{'role': 'user', 'content': [
                    {'image': 'data:image/png;base64,' + img_b64}, {'text': prompt}]}]}}, timeout=40)
            c = ((((r.get('output') or {}).get('choices') or [{}])[0].get('message') or {}).get('content') or [])
            txt = ''.join(x.get('text', '') for x in c if isinstance(x, dict)).strip()
            if lang == 'zh':
                txt = re.sub(r'[^一-鿿]', '', txt)
            else:
                txt = re.sub(r"[^A-Za-z' ]", '', txt).strip()
            return txt[:40]
        except Exception:                                    # noqa: BLE001
            continue
    return ''


def _lq_word_ai_fill(words):
    """课本里没有内置详情的词：让通义补音标 / 词性 / 拼读拆分 / 例句（后台跑，存起来，下次直接用）。"""
    if os.environ.get('OT_REGRESS') or _lq_asr_cfg(False) is None or not words:
        return
    try:
        have = json.loads(get_setting('lq_words_ai', '') or '{}') or {}
    except ValueError:
        have = {}
    todo = [w for w in words if w not in have][:20]
    if not todo:
        return
    stamp = get_setting('lq_words_ai_at', '') or '0'
    if time.time() - float(stamp) < 600:
        return
    set_setting('lq_words_ai_at', str(time.time()))
    db.session.commit()

    def work():
        with app.app_context():
            try:
                prompt = ('给小学生做英语单词卡。对下面每个单词给出：英式音标 ipa（带斜杠）、词性缩写 pos（n./v./adj./adv./pron./num./prep.）、'
                          '自然拼读拆分 split（数组，每块 {"c": 字母块, "s": 这块的音标}）、一个简单例句 ex（小学三四年级能看懂）和中文翻译 ex_cn、一个贴切的 emoji 图 pic。'
                          '只输出 JSON 对象：{"单词": {...}}，不要解释。单词：' + json.dumps(todo, ensure_ascii=False))
                r = _lq_ds('POST', '/api/v1/services/aigc/text-generation/generation', {
                    'model': 'qwen-plus', 'input': {'messages': [{'role': 'user', 'content': prompt}]},
                    'parameters': {'result_format': 'message'}}, timeout=90)
                txt = (((r.get('output') or {}).get('choices') or [{}])[0].get('message') or {}).get('content') or ''
                m_ = re.search(r'\{.*\}', txt, re.S)
                got = json.loads(m_.group(0)) if m_ else {}
                clean = {}
                for w, v in (got or {}).items():
                    if w in todo and isinstance(v, dict) and v.get('ipa'):
                        clean[w] = {'ipa': str(v.get('ipa'))[:40], 'pos': str(v.get('pos') or '')[:10], 'ex': str(v.get('ex') or '')[:120],
                                    'ex_cn': str(v.get('ex_cn') or '')[:80], 'pic': str(v.get('pic') or '')[:4], 'ai': 1,
                                    'split': [{'c': str(x.get('c'))[:8], 's': str(x.get('s'))[:12]} for x in (v.get('split') or []) if isinstance(x, dict)][:8]}
                setting_json_update('lq_words_ai', lambda d_: d_.update(clean))
                db.session.commit()
            except Exception as e:                           # noqa: BLE001
                app.logger.info('[单词手册] AI 补全没成功：%s', str(e)[:160])
    threading.Thread(target=work, daemon=True).start()


def _lq_word_detail(w):
    d = LQW.detail(w)
    if d:
        return d
    try:
        return (json.loads(get_setting('lq_words_ai', '') or '{}') or {}).get(w)
    except ValueError:
        return None


def _lq_dict_api(dev, token, cfg, m, act, d):
    today = get_local_now().strftime('%Y-%m-%d')
    if act == 'wd_book':                                     # 单词速记手册
        book, learned, ahead = _lq_en_units(m)
        units, lack = [], []
        for u in (book or {}).get('units') or []:
            ws = []
            for w, c in LQR.unit_words(u):
                dd = _lq_word_detail(w)
                if not dd:
                    lack.append(w)
                ws.append(dict(dd or {}, w=w, cn=c))
            if ws:
                units.append({'key': u.get('key'), 'title': u.get('title'), 'words': ws,
                              'learned': any(x is u for x in learned), 'ahead': any(x is u for x in ahead)})
        _lq_word_ai_fill(lack)
        cur = next((u['key'] for u in reversed(units) if u['learned']), units[0]['key'] if units else '')
        return jsonify(ok=True, alphabet=LQW.ALPHABET, phonics=LQW.PHONICS, ipa=LQW.IPA, units=units, cur=cur,
                       book=(book or {}).get('title', ''), tts=_lq_asr_cfg(False) is not None, wb=_wb_index(), asr=_lq_asr_cfg(False) is not None, lsound=LQW.LETTER_SOUND)
    if act == 'wd_follow':                                   # 跟我读：孩子读一个词 / 一句话 → 识别 → 和原文比
        target = str(d.get('target') or '')[:200].strip()
        aud = str(d.get('audio') or '')
        if not target or not aud or len(aud) > 1500000:
            return _lq_api_err('没录到声音')
        got = {}
        setting_json_update('lq_follow_n:%d' % dev.id, lambda d_: got.update(n=(int(d_.get('n') or 0) if d_.get('day') == today else 0))
                            or d_.update(day=today, n=got['n'] + 1))
        if got.get('n', 0) >= LQ_FOLLOW_DAILY:
            return _lq_api_err('今天跟读打分用得太多了，明天再来')
        mime = aud[5:aud.index(';')] if aud.startswith('data:') and ';' in aud[:60] else 'audio/webm'
        heard = _lq_asr_short(aud.split(',', 1)[-1], mime)
        if heard is None:
            return jsonify(ok=True, heard=None, score=None)
        sc = LQR.read_score(target, heard, 'en')
        return jsonify(ok=True, heard=heard, score=sc.get('score'), missed=sc.get('missed') or [])
    cn = d.get('lang') == 'cn'                               # ★ 2026-11-09 语文默写和英语听写共用这一套（各存各的）
    task = LqTask.query.filter_by(owner_id=dev.owner_id, member=m['name'], kind='dict_cn' if cn else 'dictation',
                                  is_active=True).order_by(LqTask.id.desc()).first()
    if act == 'dict_today':
        if d.get('task'):                                    # 页面点的是哪一项（家长布置的听写单 / 系统每天出的）
            _tk = LqTask.query.get(int(d.get('task') or 0)) if str(d.get('task')).isdigit() else None
            if _tk is not None and _tk.owner_id == dev.owner_id and _tk.member == m['name'] and _tk.is_active and _tk.kind == (task.kind if task else _tk.kind):
                task = _tk
        cur = _lq_dict_today(dev.owner_id, m, today, cn, task)
        if not cur.get('items'):
            return _lq_api_err('还没有可以默写的生字：到「家庭答题 → 设备」给孩子选语文课本' if cn else '还没有可以听写的单词：到「家庭答题 → 设备」给孩子选英语课本')
        return jsonify(ok=True, items=[_lq_dict_public(it, i) for i, it in enumerate(cur['items'])], round=cur.get('round', 1), lang='cn' if cn else 'en',
                       tts=_lq_asr_cfg(False) is not None, ocr=_lq_asr_cfg(False) is not None, task=task.id if task else None, hint_max=LQCN.HINT_MAX)
    k = _lq_dict_key(dev.owner_id, m['name'], 'cnday' if cn else 'day')
    try:
        cur = json.loads(get_setting(k, '') or '{}') or {}
    except ValueError:
        cur = {}
    if cur.get('task'):                                      # 这一卷是家长的听写单：打卡记到那个任务上
        _tk = LqTask.query.get(int(cur['task']))
        if _tk is not None and _tk.owner_id == dev.owner_id:
            task = _tk
    if cur.get('day') != today or not cur.get('items'):
        return _lq_api_err('今天的听写还没开始，返回再进来')
    if act == 'dict_ocr':
        img = str(d.get('img') or '')
        if not img or len(img) > 900000:
            return _lq_api_err('没写字')
        got = {}
        setting_json_update('lq_ocr_n:%d' % dev.id, lambda d_: got.update(n=(int(d_.get('n') or 0) if d_.get('day') == today else 0))
                            or d_.update(day=today, n=got['n'] + 1))
        if got.get('n', 0) >= LQ_OCR_DAILY:
            return _lq_api_err('今天手写识别用得太多了，换键盘输入吧')
        return jsonify(ok=True, text=_lq_ocr(img.split(',', 1)[-1], 'zh' if d.get('lang') == 'zh' else 'en'))
    if act == 'dict_hint':                                  # ★ 提示：一级一级给，不出现答案（服务器出，页面拿不到答案）
        try:
            i = int(d.get('i'))
            it = cur['items'][i]
        except (TypeError, ValueError, IndexError):
            return _lq_api_err('没有这一题')
        if 'ok' not in it:
            it['hints'] = min(LQCN.HINT_MAX, int(it.get('hints') or 0) + 1)
            set_setting(k, json.dumps(cur, ensure_ascii=False))
            db.session.commit()
        return jsonify(ok=True, item=_lq_dict_public(it, i), more=int(it.get('hints') or 0) < LQCN.HINT_MAX)
    if act == 'dict_check':
        try:
            i = int(d.get('i'))
            it = cur['items'][i]
        except (TypeError, ValueError, IndexError):
            return _lq_api_err('没有这一题')
        if 'ok' not in it:
            ans = str(d.get('text') or '').strip()[:60]
            it.update(ans=ans, ok=LQCN.check(it, ans) if cn else LQW.check(it['mode'], it['w'], it['cn'], ans), via='hand' if d.get('via') == 'hand' else 'kbd')
            img = str(d.get('img') or '')
            if img and len(img) < 900000:                     # 手写的留一张图，家长在打卡记录里能看到孩子写的样子
                try:
                    raw = base64.b64decode(img.split(',', 1)[-1])
                    if raw[:8] == b'\x89PNG\r\n\x1a\n':
                        os.makedirs(os.path.join(LQ_DICT_DIR, str(dev.owner_id)), exist_ok=True)
                        fn = '%s_%s_%d_%d.png' % (today, hashlib.sha1((m['name'] + ('#cn' if cn else '')).encode()).hexdigest()[:8], cur.get('round', 1), i)
                        with open(os.path.join(LQ_DICT_DIR, str(dev.owner_id), fn), 'wb') as f:
                            f.write(raw)
                        it['img'] = fn
                except (ValueError, OSError):
                    pass
            stk = _lq_dict_key(dev.owner_id, m['name'], 'cnst' if cn else 'st')
            setting_json_update(stk, lambda d_: d_.__setitem__(it['w'], LQW.after_answer(d_.get(it['w']), it['ok'], today)))
            set_setting(k, json.dumps(cur, ensure_ascii=False))
            db.session.commit()
        return jsonify(ok=True, item=_lq_dict_public(it, i))
    if act == 'dict_finish':
        if any('ok' not in it for it in cur['items']):
            return _lq_api_err('还有题没写完')
        sc = LQW.score(cur['items'])
        ck = None
        if task is not None and not cur.get('ck_round') == cur.get('round', 1):
            ck = LqCheckin(owner_id=dev.owner_id, member=m['name'], task_id=task.id, day=today, kind=task.kind, title=task.title,
                           video_path='', size=0, status='done', score=sc, base_url=_lq_public_base(),
                           transcript='；'.join('%s%s%s' % (it['w'], '✓' if it['ok'] else '✗（写成 %s）' % (it.get('ans') or '空'),
                                                          '（用了 %d 次提示）' % it['hints'] if it.get('hints') else '') for it in cur['items'])[:3000],
                           detail_json=json.dumps({'dict': [{k2: it.get(k2) for k2 in ('w', 'cn', 'mode', 'ans', 'ok', 'via', 'img', 'hints')} for it in cur['items']],
                                                   'round': cur.get('round', 1), 'matched': sum(1 for it in cur['items'] if it['ok']),
                                                   'total': len(cur['items'])}, ensure_ascii=False))
            db.session.add(ck)
            db.session.flush()
            _lq_ck_award(ck, task)
            cur['ck_round'] = cur.get('round', 1)
            set_setting(k, json.dumps(cur, ensure_ascii=False))
            db.session.commit()
        return jsonify(ok=True, score=sc, passed=sc >= LQR.CHECKIN_PASS, points=(ck.points if ck else 0) or 0,
                       items=[_lq_dict_public(it, i, True) for i, it in enumerate(cur['items'])])
    if act == 'dict_redo':                                   # 没达标：错的词再写一遍（对过的保留）
        for it in cur['items']:
            if not it.get('ok'):
                for k2 in ('ok', 'ans', 'via', 'img', 'hints'):
                    it.pop(k2, None)
        cur['round'] = cur.get('round', 1) + 1
        set_setting(k, json.dumps(cur, ensure_ascii=False))
        db.session.commit()
        return jsonify(ok=True)
    return _lq_api_err('不认识的操作')


@app.route('/lq/q/<token>/say')
def lq_web_say(token):
    """网页听写 / 单词手册的读音（通义真人音，全站缓存）。听写题按序号读（页面里看不到单词）；手册直接给词。没 Key → 204（页面改用浏览器朗读）。"""
    dev = _lq_web_dev(token)
    if dev is None:
        abort(404)
    text = request.args.get('w', '')
    if request.args.get('i') is not None:
        cfg = _lq_cfg(dev)
        m = next((x for x in cfg.get('members') or [] if x.get('name') == request.args.get('m')), None)
        cn = request.args.get('lang') == 'cn'
        try:
            cur = json.loads(get_setting(_lq_dict_key(dev.owner_id, (m or {}).get('name', ''), 'cnday' if cn else 'day'), '') or '{}') or {}
            it = cur['items'][int(request.args.get('i'))]
        except (ValueError, KeyError, IndexError, TypeError):
            abort(404)
        if cn:                                               # ★ 语文默写：读「春，春天的春」；没 Key 时 fmt=txt 给浏览器朗读用
            text = LQCN.say_text(it)
            if request.args.get('fmt') == 'txt':
                return Response(text, mimetype='text/plain; charset=utf-8')
            fp = _lq_tts_file(text, 'zh', 'lq_tts_n:%d' % dev.id)
            return send_file(fp, mimetype='audio/wav', max_age=86400 * 30) if fp else ('', 204)
        text = it['w']
    off = _wb_file('w:' + text.strip().lower())                # 读音包里有的词直接用（不花钱、不用 Key、秒出）
    if off:
        return send_file(off, mimetype='audio/mpeg', max_age=86400 * 30)
    fp = _lq_tts_file(text[:80], 'en', 'lq_tts_n:%d' % dev.id)
    if not fp:
        return ('', 204)
    return send_file(fp, mimetype='audio/wav', max_age=86400 * 30)


@app.route('/lockquiz/dictation/img/<int:owner>/<name>')
@login_required
def lq_dict_img(owner, name):
    """家长看孩子手写的听写（打卡记录里）。"""
    _lqf_guard('view')
    if owner != _lqf_owner() or not re.fullmatch(r'[0-9-]{10}_[0-9a-f]{8}_\d+_\d+\.png', name or ''):
        abort(404)
    fp = os.path.join(LQ_DICT_DIR, str(owner), name)
    if not os.path.exists(fp):
        abort(404)
    return send_file(fp, mimetype='image/png')


def _lq_auto_ck_on(owner_id):
    return get_setting('lq_auto_ck:%d' % int(owner_id or 0), '1') != '0'


def _lq_ck_gate_on(owner_id):
    """★ 2026-10-27 家长定：孩子进电脑桌面 = 答题通过 + 今天的打卡都完成（默认开；家长解锁、时长券不受影响）。"""
    return get_setting('lq_ck_gate:%d' % int(owner_id or 0), '1') != '0'


def _lq_auto_tasks(owner_id, member, day=None):
    """★ 2026-10-22 现场：「每日打卡系统根据书本知识自动生成及发布，根据发布的内容跟孩子打卡的对比是否正确，也可以家长布置，正常默认是系统」。
    每个孩子每天一次（幂等）：按他实际用的课本（_lq_member_books：家长选的 / 地区默认）和学到的页码找到当前单元，
      · 英语 → 「英语跟读」：当前单元的句子 + 单词，按日期轮着取 5 句；
      · 语文 → 「朗读课文」：当前单元课文 / 古诗，按日期轮着取一段；
    原文写进任务，孩子拍视频打卡后照旧语音识别逐字（英文逐词）比对打分 —— 就是「发布的内容和打卡对比是否正确」。
    家长自己布置了同类型的任务 → 这一类系统不再出（家长优先）；家长关了「系统自动布置」→ 不出；家长停用了今天的系统任务 → 今天不再补。
    过了当天的系统任务自动停用（打卡记录里存着标题 / 类型，历史不受影响）。member 可以是名字或设备配置里的成员 dict。"""
    import lq_textbooks as _TB
    import lq_questions as LQQ
    day = day or get_local_now().strftime('%Y-%m-%d')
    m = member if isinstance(member, dict) else None
    name = (m or {}).get('name') if m else member
    if not name or not owner_id:
        return 0
    try:
        stale = LqTask.query.filter(LqTask.owner_id == owner_id, LqTask.member == name, LqTask.source == 'system',
                                    LqTask.is_active.is_(True), LqTask.day != day).all()
        for t in stale:
            t.is_active = False
        for t in LqTask.query.filter(LqTask.owner_id == owner_id, LqTask.member == name,
                                     LqTask.kind.in_(('dictation_cn', 'dictation_'))).all():     # 1.3.0 用过的长类型名（MySQL 列只有 10 位）
            t.kind = 'dict_cn'
            stale.append(t)
        # ★ 2026-11-09 家长从课本圈的听写单：只在布置的那一天做（过了自动停用）；排在以后哪天的到了那天才出来
        for t in LqTask.query.filter(LqTask.owner_id == owner_id, LqTask.member == name, LqTask.source == 'parent',
                                     LqTask.kind.in_(('dictation', 'dict_cn')), LqTask.day != '', LqTask.day.isnot(None)).all():
            if t.day < day and t.is_active:
                t.is_active = False
                stale.append(t)
            elif t.day == day and not t.is_active and (t.target_num or 0) == 1:     # target_num=1：排好的、还没出（家长删了的是 -1）
                t.is_active, t.target_num = True, 0
                stale.append(t)
        _auto_on = _lq_auto_ck_on(owner_id)
        if not _auto_on and not _lq_dict_on(owner_id) and not _lq_dictcn_on(owner_id):
            if stale:
                db.session.commit()
            return 0
        if m is None:                                      # 只给了名字：从这个家庭的设备配置里找成员
            for d in LqDevice.query.filter_by(owner_id=owner_id, is_active=True).all():
                m = next((x for x in (_lq_cfg(d).get('members') or []) if x.get('name') == name), None)
                if m:
                    break
        if not m:
            if stale:
                db.session.commit()
            return 0
        mine = LqTask.query.filter(LqTask.owner_id == owner_id, LqTask.member == name).all()
        parent_kinds = {t.kind for t in mine if t.is_active and (t.source or 'parent') != 'system'}
        today_kinds = {t.kind for t in mine if t.source == 'system' and t.day == day}      # 今天出过（含家长停用的）就不再出
        books = _lq_member_books(m)
        allb = _TB.all_books()
        n_new = 0
        rot = datetime.strptime(day, '%Y-%m-%d').toordinal()
        # v3.111 每日英语听写（2026-11-07）：有英语课本的孩子每天一项「英语听写 · N 个词」（自己的开关，和自动跟读分开）
        if _lq_dict_on(owner_id) and 'dictation' not in parent_kinds and 'dictation' not in today_kinds and _lq_dict_words(m):
            db.session.add(LqTask(owner_id=owner_id, member=name, kind='dictation', title='英语听写 · %d 个词' % _lq_dict_n(owner_id),
                                  target_text='听写课本学过的单词：听音写单词、看中文写英文、看英文写中文（键盘 / 手写都行）', target_num=0,
                                  points=int(get_setting('lq_dict_points:%d' % owner_id, '') or get_setting('lq_auto_ck_points', '5') or 5),
                                  is_active=True, source='system', day=day))
            n_new += 1
        # ★ 2026-11-09 每日语文默写：一年级起、按语文课本学过的生字（系统读，孩子手写 / 拼音打字）
        if _lq_dictcn_on(owner_id) and 'dict_cn' not in parent_kinds and 'dict_cn' not in today_kinds and _lq_cn_pool(m):
            db.session.add(LqTask(owner_id=owner_id, member=name, kind='dict_cn', title='语文默写 · %d 个' % _lq_dict_n(owner_id),
                                  target_text='听系统读生字 / 词语，写在屏幕上（手写 / 拼音打字都行；可以暂停，不会写可以看提示）', target_num=0,
                                  points=int(get_setting('lq_dict_points:%d' % owner_id, '') or get_setting('lq_auto_ck_points', '5') or 5),
                                  is_active=True, source='system', day=day))
            n_new += 1
        for subj, kind in (('英语', 'read_en'), ('语文', 'read_cn')):
            if not _auto_on or kind in parent_kinds or kind in today_kinds or subj not in books:
                continue
            key = (books[subj] or {}).get('book')
            if key not in allb:
                continue
            learned, ahead = _TB.unit_sets(key, LQQ.book_page(books[subj], key), (books[subj] or {}).get('preview', 1))
            # 当前单元没有可读的（语文很多单元只录了题目）→ 往回找最近学过、有课文 / 古诗 / 句子的单元，再不行用预习单元
            unit = next((u for u in list(reversed(learned)) + list(ahead)
                         if LQR.unit_reads(u) or (subj == '英语' and LQR.unit_words(u))), None)
            if not unit:
                continue
            reads = [r['s'].strip() for r in LQR.unit_reads(unit) if (r.get('s') or '').strip()]
            if subj == '英语':
                words = [w[0] for w in LQR.unit_words(unit)]
                if not reads and not words:
                    continue
                n = LQ_AUTO_CK_N[subj]
                pick = [reads[(rot * n + i) % len(reads)] for i in range(min(n, len(reads)))] if reads else []
                wpick = [words[(rot * 6 + i) % len(words)] for i in range(min(6, len(words)))] if words else []
                text = '\n'.join(list(dict.fromkeys(pick)) + ([', '.join(dict.fromkeys(wpick))] if wpick else []))
                title = '英语跟读 · %s' % (unit.get('title') or '本单元')
            else:
                if not reads:
                    continue
                n = LQ_AUTO_CK_N[subj]
                k0 = (rot * n) % len(reads) if len(reads) > n else 0
                pick = (reads + reads)[k0:k0 + min(n, len(reads))]
                text = '，'.join(x.rstrip('，。,.') for x in dict.fromkeys(pick)) + '。'
                title = '朗读 · %s' % (unit.get('title') or '本课')
            db.session.add(LqTask(owner_id=owner_id, member=name, kind=kind, title=title[:60], target_text=text[:3000], target_num=0,
                                  points=int(get_setting('lq_auto_ck_points', '5') or 5), is_active=True, source='system', day=day))
            n_new += 1
        if n_new or stale:
            db.session.commit()
        return n_new
    except Exception:                                     # noqa: BLE001  —— 自动布置失败不能挡住打卡页
        db.session.rollback()
        _swallow()
        return 0


def _lq_checkin_today(owner_id, member):
    """这个孩子今天的打卡任务和完成情况（电脑锁屏显示用）。"""
    today = get_local_now().strftime('%Y-%m-%d')
    _lq_auto_tasks(owner_id, member, today)
    done = {}
    for c in LqCheckin.query.filter_by(owner_id=owner_id, member=member, day=today).filter(LqCheckin.status != 'uploading').all():
        sc = c.parent_score if c.parent_score is not None else c.score
        if c.task_id not in done or (sc or 0) > (done[c.task_id] or 0):
            done[c.task_id] = sc
    return [{'title': t.title, 'kind': t.kind, 'done': t.id in done and (done[t.id] or 0) >= LQR.CHECKIN_PASS,
             'tried': t.id in done, 'score': done.get(t.id)}
            for t in LqTask.query.filter_by(owner_id=owner_id, member=member, is_active=True).order_by(LqTask.id).all()]


def _lq_load_books():
    """把后台导入的课本装进题库引擎（lq_textbooks.EXTRA），键 = c<id>。返回装进去的 dict（同步下发给电脑用）。"""
    import lq_textbooks as _TB
    extra = {}
    for b in LqBook.query.filter_by(is_active=True).all():
        try:
            extra['c%d' % b.id] = json.loads(b.data_json)
        except (TypeError, ValueError):
            continue
    # ★ 2026-09-28：按单元读正文审过的题目 / 跟读句子（lq_media/bookextra）合进来；内置课本也能加（同键覆盖内置那份）
    for _k, _x in _lq_book_extras().items():
        _base = extra.get(_k) or _TB.BOOKS.get(_k)
        if _base:
            extra[_k] = LQR.apply_book_extra(_base, _x)
    _TB.EXTRA = extra
    return extra


def _lq_region_default(region, grade, subject):
    import lq_textbooks as _TB
    try:
        rules = json.loads(get_setting('lq_region_books', '[]') or '[]')
    except ValueError:
        rules = []
    return LQR.region_book(rules, region, grade, subject, _TB.all_books())


def _lq_member_books(m):
    """★ 2026-09-28 现场：「地区默认课本，根据地区默认的来出题，每个地区不一样设置不一样」——
    成员每科实际用哪本书出题（唯一实现：网页答题、电脑同步、课本跟读都调它）：
      家长在设备页明确选了课本 → 用它；明确选了「不按课本」（存 '-'）→ 不按课本；
      没选（跟随地区默认）→ 按成员填的地区找默认课本（县 > 市 > 省，同年级同科），页码按日期估、预习 1 页。"""
    _lq_load_books()
    out, explicit = {}, m.get('books') or {}
    allowed = LQR.subjects_for(m.get('grade') or '')
    subs = [x for x in m.get('subjects') or [] if x in allowed] or list(allowed)
    for s in list(dict.fromkeys(list(subs) + list(explicit))):
        v = explicit.get(s)
        if isinstance(v, dict) and v.get('book') == '-':
            continue
        if isinstance(v, dict) and v.get('book'):
            out[s] = v
            continue
        rd = _lq_region_default(m.get('region') or '', m.get('grade') or '', s) if (m.get('region') or '').strip() else None
        if rd:
            out[s] = {'book': rd, 'page': 0, 'preview': 1, 'by_region': True}
    return out


def _lq_cfg_effective(cfg):
    """下发给电脑的配置：成员的 books 换成实际生效的（含地区默认），电脑端不用懂地区规则。"""
    import copy as _cpe
    c = _cpe.deepcopy(cfg or {})
    for m in c.get('members') or []:
        m['books'] = _lq_member_books(m)
    return c


def _lq_books_for(grade, subject):
    import lq_textbooks as _TB
    return _TB.books_for(grade, subject)


def _lq_unit_at(book, page):
    import lq_textbooks as _TB
    return _TB.unit_at(book, page)


def _lq_unit_sets(book, page, preview):
    import lq_textbooks as _TB
    return _TB.unit_sets(book, page, preview)


def _lq_web_dev(token):
    if not token or not _license_ok('lockquiz.view'):
        return None
    # ★ 2026-09-26 现场：「视频打卡电脑也可以，iPad 很难管控」—— 电脑也有自己的网页口令，锁屏里用受控 Edge 打开打卡页
    dev = LqDevice.query.filter(LqDevice.web_token == token, LqDevice.kind.in_(('web', 'pc')),
                                LqDevice.is_active == True).first()                       # noqa: E712
    return dev


# ─────────── 家庭作业资料（2026-10-07「画画参考图的上传，展示在前端；图片、PDF、Excel 都要能看，能上下滑动」）───────────
LQ_MAT_EXT = {'.jpg': 'image', '.jpeg': 'image', '.png': 'image', '.gif': 'image', '.webp': 'image', '.bmp': 'image',
              '.pdf': 'pdf', '.xlsx': 'excel', '.xlsm': 'excel', '.xls': 'excel', '.csv': 'excel', '.docx': 'word',
              # ★ 2026-10-14「作业资料需要支持上传视频，同步到电脑端，可以播放，不需要孩子下载」：浏览器 / 电脑受控窗口能直接放的格式
              '.mp4': 'video', '.m4v': 'video', '.mov': 'video', '.webm': 'video', '.ogv': 'video',
              # ★ 2026-10-18「家庭作业资料还需要支持 MP3 的上传，上传的资料需要标识是 MP3 还是 MP4 还是图片格式」：
              #   音频（MP3；手机录音 M4A；WAV）—— 网页答题用 <audio> 放；孩子电脑端走同一个播放组件（Windows MCI mpegvideo，MP3 原生支持），2.53 不用升级
              '.mp3': 'audio', '.m4a': 'audio', '.wav': 'audio'}
LQ_MAT_MEDIA = ('video', 'audio')                       # 走大文件分片上传、按需分段取、电脑端用播放器打开的种类
LQ_MAT_MIME = {'.mp4': 'video/mp4', '.m4v': 'video/mp4', '.mov': 'video/mp4', '.mp3': 'audio/mpeg', '.m4a': 'audio/mp4', '.wav': 'audio/wav'}


def lq_mat_fmt(file_name, kind):
    """资料格式标识（列表 / 孩子端卡片上的小标签）：MP3 / MP4 / 图片 · JPG / PDF / Excel / Word。返回 (文字, 颜色类)。"""
    ext = os.path.splitext(file_name or '')[1].lstrip('.').upper()
    if kind == 'image':
        return '图片 · %s' % (ext or 'IMG'), 'info'
    if kind == 'audio':
        return ext or '音频', 'warning'
    if kind == 'video':
        return ext or '视频', 'danger'
    return {'pdf': ('PDF', 'secondary'), 'excel': ('Excel' if ext != 'CSV' else 'CSV', 'success'), 'word': ('Word', 'primary')}.get(kind, (ext or '文件', 'secondary'))


app.jinja_env.globals['lq_mat_fmt'] = lq_mat_fmt


def _jinja_from_json(v):
    """模板过滤器 from_json（CRM 里有、拆分时漏带）：JSON 文本 → 对象；坏数据给空 dict，页面不崩。"""
    if isinstance(v, (dict, list)):
        return v
    try:
        return json.loads(v or '{}')
    except (TypeError, ValueError):
        return {}


app.jinja_env.filters.setdefault('from_json', _jinja_from_json)
LQ_MAT_MAX = 50 * 1024 * 1024
LQ_MAT_VIDEO_MAX = 1024 * 1024 * 1024                     # 视频单个 1GB（分片上传，不受网站反向代理的上传大小限制）
LQ_MAT_VIDEO_BAD = ('.avi', '.wmv', '.flv', '.mkv', '.rmvb', '.rm', '.3gp', '.mpg', '.mpeg', '.ts', '.vob')
LQ_MAT_CHUNK = 8 * 1024 * 1024


def _lq_video_hevc(path):
    """视频是不是 H.265（HEVC）编码：苹果手机默认拍的就是，很多 Windows 电脑的 Edge / Chrome 放不了（有声音没画面或黑屏）。
    MP4 / MOV 的编码标记（hvc1 / hev1）在 moov 里，可能在文件头也可能在文件尾，两头各读 4MB 找。"""
    try:
        sz = os.path.getsize(path)
        with open(path, 'rb') as f:
            head = f.read(4 * 1024 * 1024)
            tail = b''
            if sz > 8 * 1024 * 1024:
                f.seek(sz - 4 * 1024 * 1024)
                tail = f.read()
        return any(t in head or t in tail for t in (b'hvc1', b'hev1'))
    except OSError:
        return False


# ★ 2026-10-16 现场「家庭作业推送到电脑端无法播放（初始化 MCI 时发生问题），上传的就是正常 MP4」：
#   查实（ffprobe）：文件是 MP4 容器，但视频编码是 H.265 / HEVC（hvc1，苹果手机默认拍的格式）—— 扩展名是 .mp4 不代表编码是 H.264。
#   孩子电脑端用 Windows 自带的播放组件（MCI / DirectShow），没有 HEVC 解码器就打不开。原来只在上传时提示家长自己去转，现在服务器自动转：
#   上传完（以及已经传上去的老视频第一次被打开 / 推送 / 列表显示时）发现是 HEVC 或 MOV → 后台用 ffmpeg 转成 H.264 + AAC 的 MP4（faststart，边下边放），
#   转好替换原文件；转换期间电脑端取文件得到「正在转换」的说明，不再拿到放不了的原文件。
_LQ_VTX_LK = threading.Lock()
_LQ_VTX_RUN = set()


def _lq_ffmpeg():
    import shutil as _shf
    p = _shf.which('ffmpeg')
    if p:
        return p
    try:
        import imageio_ffmpeg as _iif                         # 镜像里没装 ffmpeg 时用 pip 包自带的
        return _iif.get_ffmpeg_exe()
    except Exception:                                         # noqa: BLE001
        return ''


def _lq_vtx_state(mid):
    try:
        return json.loads(get_setting('lq_mat_tx:%d' % int(mid), '') or '{}')
    except ValueError:
        return {}


def _lq_video_need_tx(m):
    """要不要转：HEVC 编码，或 MOV / M4V 容器（Windows 自带播放组件对 MOV 支持也不好）。结果记下来，不用每次读文件。"""
    if m.kind != 'video':
        return False
    st = _lq_vtx_state(m.id)
    if st.get('st') in ('ok', 'skip', 'fail'):
        return False
    path = os.path.join(LQ_MEDIA_DIR, m.file_path or '')
    if not os.path.exists(path):
        return False
    need = _lq_video_hevc(path) or os.path.splitext(path)[1].lower() in ('.mov', '.m4v')
    if not need and st.get('st') != 'running':
        set_setting('lq_mat_tx:%d' % m.id, json.dumps({'st': 'skip'}))
    return need


def _lq_video_tx_cmd(ff, src, dst):
    return [ff, '-y', '-v', 'error', '-i', src, '-map', '0:v:0', '-map', '0:a:0?', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23',
            '-profile:v', 'main', '-pix_fmt', 'yuv420p', '-vf', "scale='trunc(min(iw,1920)/2)*2':-2", '-c:a', 'aac', '-b:a', '128k', '-ac', '2',
            '-movflags', '+faststart', dst]


def _lq_video_tx_run(mid):
    """后台线程：转码一个视频（app 上下文里）。"""
    import subprocess as _spv
    with app.app_context():
        try:
            m = db.session.get(LqMaterial, mid)
            if not m or m.kind != 'video':
                return
            src = os.path.join(LQ_MEDIA_DIR, m.file_path)
            ff = _lq_ffmpeg()
            if not ff:
                set_setting('lq_mat_tx:%d' % mid, json.dumps({'st': 'fail', 'msg': '服务器没有 ffmpeg（发版重建镜像后自动装上）'}, ensure_ascii=False))
                return
            dst = os.path.splitext(src)[0] + '_h264.mp4'
            t0 = time.time()
            p = _spv.run(_lq_video_tx_cmd(ff, src, dst), capture_output=True, timeout=7200)
            if p.returncode != 0 or not os.path.exists(dst) or os.path.getsize(dst) < 1024:
                try:
                    os.remove(dst)
                except OSError:
                    _swallow()
                set_setting('lq_mat_tx:%d' % mid, json.dumps({'st': 'fail', 'msg': (p.stderr or b'').decode('utf-8', 'replace')[-300:]}, ensure_ascii=False))
                return
            m = db.session.get(LqMaterial, mid)
            old = m.file_path
            m.file_path = os.path.relpath(dst, LQ_MEDIA_DIR)
            m.size = os.path.getsize(dst)
            if not m.file_name.lower().endswith('.mp4'):
                m.file_name = os.path.splitext(m.file_name)[0] + '.mp4'
            db.session.commit()
            try:
                if old != m.file_path:
                    os.remove(os.path.join(LQ_MEDIA_DIR, old))
            except OSError:
                _swallow()
            set_setting('lq_mat_tx:%d' % mid, json.dumps({'st': 'ok', 'secs': int(time.time() - t0)}))
            app.logger.info('[家庭作业] 视频 %s 已转成 H.264（%d 秒）', mid, time.time() - t0)
        except Exception as e:                                # noqa: BLE001
            db.session.rollback()
            set_setting('lq_mat_tx:%d' % mid, json.dumps({'st': 'fail', 'msg': str(e)[:300]}, ensure_ascii=False))
        finally:
            with _LQ_VTX_LK:
                _LQ_VTX_RUN.discard(mid)


def _lq_video_fix(m, wait=False):
    """需要就开始转（同一个视频只转一次）。返回 'running' / 'ok' / 'skip' / 'fail'。"""
    if m.kind != 'video':
        return 'skip'
    st = _lq_vtx_state(m.id).get('st')
    if st in ('ok', 'skip', 'fail'):
        return st
    with _LQ_VTX_LK:
        if m.id in _LQ_VTX_RUN:
            return 'running'
    if st == 'running' and time.time() - float(_lq_vtx_state(m.id).get('t') or 0) < 7200:
        return 'running'                                     # 别的进程正在转
    if not _lq_video_need_tx(m):
        return 'skip'
    with _LQ_VTX_LK:
        _LQ_VTX_RUN.add(m.id)
    set_setting('lq_mat_tx:%d' % m.id, json.dumps({'st': 'running', 't': time.time()}))
    if wait or os.environ.get('OT_REGRESS'):                 # 回归里同步转（结果确定，不和后面的断言抢）
        _lq_video_tx_run(m.id)
        return _lq_vtx_state(m.id).get('st') or 'fail'
    threading.Thread(target=_lq_video_tx_run, args=(m.id,), daemon=True, name='lq-vtx-%d' % m.id).start()
    return 'running'


def _lq_video_sig_ok(path, ext):
    """文件头和扩展名对得上（防止把别的文件改个后缀传上来）。"""
    try:
        with open(path, 'rb') as f:
            b = f.read(16)
    except OSError:
        return False
    if ext in ('.mp4', '.m4v', '.mov'):
        return b[4:8] in (b'ftyp', b'moov', b'mdat', b'wide', b'free', b'skip')
    if ext == '.webm':
        return b[:4] == b'\x1a\x45\xdf\xa3'
    if ext == '.ogv':
        return b[:4] == b'OggS'
    return False


def _lq_mat_owner(mem):
    """资料归到「这个孩子所在的家庭」（设备主人）名下（2026-10-12）。"""
    _own = current_user.id
    _devs = [dv for dv in _lq_scope(LqDevice).filter_by(is_active=True).all()]
    _mine = [dv for dv in _devs if dv.owner_id == current_user.id]
    _hit = [dv for dv in _devs if mem and any(m.get('name') == mem for m in (_lq_cfg(dv).get('members') or []))]
    if _hit and not any(dv.owner_id == current_user.id for dv in _hit):
        _own = _hit[0].owner_id
    elif not mem and not _mine and len({dv.owner_id for dv in _devs}) == 1:
        _own = _devs[0].owner_id
    return _own


def _lq_mat_dir(owner_id):
    d = os.path.join(LQ_MEDIA_DIR, 'materials', str(int(owner_id)))
    os.makedirs(d, exist_ok=True)
    return d


def _lq_mat_visible(m, member):
    if not m.is_active:
        return False
    if m.member and m.member != member:
        return False
    if m.show_until and m.show_until < get_local_now().strftime('%Y-%m-%d'):
        return False
    return True


def _lq_mat_public(m, token):
    return {'id': m.id, 'title': m.title, 'note': m.note or '', 'kind': m.kind, 'subject': m.subject or '', 'name': m.file_name,
            'fmt': lq_mat_fmt(m.file_name, m.kind)[0],
            'size': m.size, 'day': m.created_at.strftime('%m-%d') if m.created_at else '',
            'url': url_for('lq_web_mat_file', token=token, mid=m.id)}


def _lq_docx_html(path, max_img=40):
    """Word（.docx）→ 简单网页：按原顺序出段落（标题 / 加粗 / 斜体 / 下划线）、表格、图片（内嵌成 data URI）。
    只给孩子在作业资料里看，不追求版式一模一样。文字全部转义，不带任何脚本。"""
    import base64 as _b64
    import html as _h
    from docx import Document as _Doc
    from docx.oxml.ns import qn as _qn
    doc = _Doc(path)
    rels = doc.part.related_parts
    out, n_img = [], [0]

    def run_html(r):
        parts = []
        for blip in r._element.iter(_qn('a:blip')):
            rid = blip.get(_qn('r:embed'))
            part = rels.get(rid)
            if part is not None and n_img[0] < max_img and getattr(part, 'content_type', '').startswith('image/'):
                n_img[0] += 1
                parts.append('<img style="max-width:100%%;height:auto" src="data:%s;base64,%s">' % (part.content_type, _b64.b64encode(part.blob).decode()))
        t = _h.escape(r.text or '')
        if t:
            if r.bold:
                t = '<b>%s</b>' % t
            if r.italic:
                t = '<i>%s</i>' % t
            if r.underline:
                t = '<u>%s</u>' % t
            parts.append(t)
        return ''.join(parts)

    def para_html(p):
        inner = ''.join(run_html(r) for r in p.runs) or '&nbsp;'
        sty = (p.style.name if p.style is not None else '') or ''
        m = re.match(r'(?:Heading|标题)\s*(\d)', sty)
        if m:
            lv = min(6, int(m.group(1)) + 1)
            return '<h%d>%s</h%d>' % (lv, inner, lv)
        if sty.lower().startswith('title'):
            return '<h1 style="text-align:center">%s</h1>' % inner
        al = {1: 'center', 2: 'right'}.get(int(p.alignment) if p.alignment is not None else 0, '')
        return '<p%s>%s</p>' % (' style="text-align:%s"' % al if al else '', inner)
    from docx.table import Table as _T
    from docx.text.paragraph import Paragraph as _P
    for el in doc.element.body.iterchildren():
        if el.tag == _qn('w:p'):
            out.append(para_html(_P(el, doc)))
        elif el.tag == _qn('w:tbl'):
            tb = _T(el, doc)
            rows = []
            for row in tb.rows:
                cells = ''.join('<td style="border:1px solid #999;padding:6px 10px;vertical-align:top">%s</td>'
                                % ''.join(para_html(pp) for pp in c.paragraphs) for c in row.cells)
                rows.append('<tr>%s</tr>' % cells)
            out.append('<div style="overflow:auto"><table style="border-collapse:collapse;margin:8px 0">%s</table></div>' % ''.join(rows))
    return ''.join(out) or '<p>（文档是空的）</p>'


def _lq_excel_sheets(path, max_rows=2000, max_cols=60):
    """Excel / CSV → [{name, rows: [[单元格文字…]]}]（给孩子页面画成表格，能上下左右滑）。"""
    ext = os.path.splitext(path)[1].lower()
    out = []
    if ext == '.csv':
        import csv as _csv
        raw = open(path, 'rb').read()
        txt = None
        for enc in ('utf-8-sig', 'gbk', 'latin-1'):
            try:
                txt = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        rows = [r[:max_cols] for r in _csv.reader(io.StringIO(txt or ''))][:max_rows]
        return [{'name': '表格', 'rows': rows}]
    if ext == '.xls':
        try:
            import xlrd as _xr
            wb = _xr.open_workbook(path)
            for sh in wb.sheets()[:10]:
                out.append({'name': sh.name, 'rows': [[str(v) for v in sh.row_values(i)[:max_cols]] for i in range(min(sh.nrows, max_rows))]})
            return out
        except Exception:                                     # noqa: BLE001
            return [{'name': '提示', 'rows': [['这个 .xls 是老格式，打不开：请另存为 .xlsx 再传']]}]
    import openpyxl as _ox
    wb = _ox.load_workbook(path, read_only=True, data_only=True)
    for ws in wb.worksheets[:10]:
        rows = []
        for r in ws.iter_rows(values_only=True):
            rows.append(['' if v is None else (v.strftime('%Y-%m-%d') if hasattr(v, 'strftime') else str(v)) for v in r[:max_cols]])
            if len(rows) >= max_rows:
                break
        while rows and not any(c.strip() for c in rows[-1]):
            rows.pop()
        out.append({'name': ws.title, 'rows': rows})
    return out


# ★ 2026-10-15 现场「作业资料不能去 Edge 那边，需要直接在电脑端展示，要不然程序出问题没法监控」：
#   电脑锁屏程序里直接按页显示 —— 服务器把每份资料转成一页页的图片：PDF 用 pdftoppm；Word / Excel 先用 Chromium 转成 PDF 再出图；
#   图片按要的宽度缩放。锁屏程序是孩子的账户在跑、读不到设备密钥，所以和网页答题一样凭答题口令取（/lq/q/<口令>/mat/<id>?pages=1 / ?page=N&w=宽）。
LQ_MAT_RENDER = os.path.join(LQ_MEDIA_DIR, 'materials', '_render')


def _office_html(src, kind):
    """Word / Excel 文件 → 打印用 HTML（Chromium 再转 PDF）。返回 (html, 是否横向)。
    ★ 2026-10-19 从 _lq_mat_pdf 提出来（电子印章「任意文件盖章」也要把 Word / Excel 自动转 PDF）—— 同一口径只许一份实现。"""
    import html as _hm
    if kind == 'word':
        body, land = _lq_docx_html(src), False
    else:
        body, land = '', True
        for sh in _lq_excel_sheets(src):
            rows = ''.join('<tr>%s</tr>' % ''.join('<%s>%s</%s>' % ('th' if i == 0 else 'td', _hm.escape(str(c)), 'th' if i == 0 else 'td') for c in r)
                           for i, r in enumerate(sh['rows']))
            body += '<h3>%s</h3><table>%s</table>' % (_hm.escape(sh['name']), rows)
    page = ('<!doctype html><html><head><meta charset="utf-8"><style>@page{size:A4 %s;margin:12mm}'
            'body{font:15px/1.7 "WenQuanYi Zen Hei","Noto Sans CJK SC",sans-serif;color:#111}'
            'table{border-collapse:collapse;margin:6px 0}td,th{border:1px solid #999;padding:4px 8px;vertical-align:top}th{background:#f1f5f9}'
            'img{max-width:100%%}</style></head><body>%s</body></html>') % ('landscape' if land else 'portrait', body)
    return page, land


def _pdf_chromium():
    """找能打印 PDF 的 Chromium：OT_CHROMIUM 指定 > PATH 里的 chromium / chrome > Playwright 自带的那份。
    ★ 2026-10-22 现场「转 PI 后需要可以导出」：原来只认截图引擎探测的结果 —— 机器上同时有 wkhtmltoimage 时探测返回它，PDF 就直接失败。"""
    import shutil, glob as _gl
    c = os.environ.get('OT_CHROMIUM') or ''
    if c and os.path.exists(c):
        return c
    for _name in ('chromium', 'chromium-browser', 'google-chrome', 'google-chrome-stable'):
        c = shutil.which(_name)
        if c:
            return c
    for c in sorted(_gl.glob('/opt/pw-browsers/chromium-*/chrome-linux/chrome')) + sorted(_gl.glob(os.path.expanduser('~/.cache/ms-playwright/chromium-*/chrome-linux/chrome'))):
        if os.access(c, os.X_OK):
            return c
    return None


def _html_to_pdf(page, out):
    """HTML 字符串 → PDF 文件（Chromium headless 打印；没有 Chromium 再试 wkhtmltopdf）。成功返回 out，失败 None。唯一实现，勿再各处复制。"""
    import subprocess as _spm, shutil as _shp
    hp = out + '.html'
    with open(hp, 'w', encoding='utf-8') as f:
        f.write(page)
    chrome = _pdf_chromium()
    try:
        if chrome:
            _spm.run([chrome, '--headless=new', '--no-sandbox', '--disable-gpu', '--no-pdf-header-footer',
                      '--print-to-pdf=' + out, 'file://' + hp], timeout=120, capture_output=True)
        if not (os.path.exists(out) and os.path.getsize(out) > 0) and _shp.which('wkhtmltopdf'):
            _spm.run([_shp.which('wkhtmltopdf'), '--quiet', '--enable-local-file-access', '--encoding', 'utf-8', hp, out], timeout=120, capture_output=True)
    except (OSError, _spm.SubprocessError):
        _swallow()
    try:
        os.remove(hp)
    except OSError:
        _swallow()
    return out if os.path.exists(out) and os.path.getsize(out) > 0 else None


def _lq_mat_pdf(m):
    """作业资料 → PDF 文件路径（按页出图用）。PDF 原样；Word / Excel 转一份（缓存，原文件改了重转）；图片 / 视频返回 None。"""
    src = os.path.join(LQ_MEDIA_DIR, m.file_path)
    if m.kind == 'pdf':
        return src
    if m.kind not in ('word', 'excel') or not os.path.exists(src):
        return None
    d = os.path.join(LQ_MAT_RENDER, str(int(m.id)))
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, 'doc_%d.pdf' % int(os.path.getmtime(src)))
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return out
    page, _land = _office_html(src, m.kind)
    return _html_to_pdf(page, out)


# ★ 2026-10-16 现场「打开 PDF、Excel、Word 一直显示『第 22 页加载中』，很慢」：查代码，电脑端每翻一页，服务器现场
#   pdftoppm 出图 → 缩放 → 存 PNG（压缩级别 3，文字页一张 1~3MB）再从香港传回家里；Word / Excel 第一次还要先用 Chromium 转 PDF。
#   改成：① 成品 PNG 按（页, 宽度）落盘缓存，同一页第二次直接给；② PNG 用 256 色调色板（文字 / 表格页小 5~10 倍，画面看不出差别）；
#   ③ 上传完 / 推送时 / 电脑端问页数时，后台把全部页提前出好（先出前 3 页，常用宽度一起出），孩子翻页时基本都是现成的。
LQ_MAT_PNG_W = (1200, 1600)
_LQ_PRE_RUN = set()


def _lq_png_bytes(im):
    from PIL import Image
    buf = io.BytesIO()
    try:
        q = im.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        q.save(buf, 'PNG', optimize=True)
    except Exception:                                         # noqa: BLE001  老 Pillow 没有这些常量
        buf = io.BytesIO()
        im.save(buf, 'PNG', compress_level=6)
    return buf.getvalue()


def _lq_mat_png_cache(m, n, width):
    pdf = os.path.join(LQ_MEDIA_DIR, m.file_path or '')
    try:
        mt = int(os.path.getmtime(pdf))
    except OSError:
        mt = 0
    d = os.path.join(LQ_MAT_RENDER, str(int(m.id)), 'png')
    return os.path.join(d, '%d_%d_%d.png' % (mt, int(n), int(width)))


def _lq_mat_page_count(m):
    pdf = _lq_mat_pdf(m)
    if not pdf:
        return 0
    try:
        import pypdf as _pp
        return len(_pp.PdfReader(pdf).pages)
    except Exception:                                         # noqa: BLE001
        return 0


def _lq_mat_prerender(m, widths=None):
    """后台把这份资料的所有页提前出好（同一份同时只跑一个）。"""
    if m.kind not in ('pdf', 'word', 'excel', 'image'):
        return False
    mid = int(m.id)
    ws = tuple(widths or LQ_MAT_PNG_W)
    key = (mid, ws)
    with _LQ_VTX_LK:
        if key in _LQ_PRE_RUN:
            return False
        _LQ_PRE_RUN.add(key)

    def _run():
        with app.app_context():
            try:
                mm = db.session.get(LqMaterial, mid)
                if not mm:
                    return
                n = 1 if mm.kind == 'image' else _lq_mat_page_count(mm)
                for i in range(1, min(n, 300) + 1):
                    for w in ws:
                        try:
                            _lq_mat_page_png(mm, i, w)
                        except Exception:                     # noqa: BLE001
                            _swallow()
            finally:
                with _LQ_VTX_LK:
                    _LQ_PRE_RUN.discard(key)
    if os.environ.get('OT_REGRESS'):                          # 回归里同步跑（不留后台线程和测试抢库）
        _run()
    else:
        threading.Thread(target=_run, daemon=True, name='lq-pre-%d' % mid).start()
    return True


def _lq_mat_page_png(m, n, width):
    """第 n 页 → PNG（按要的宽度缩放；电脑锁屏的 Tk 只认 PNG）。出不了返回 None。成品按（页, 宽度）缓存。"""
    from PIL import Image
    width = max(200, min(3000, int(width or 1200)))
    cp = _lq_mat_png_cache(m, n, width)
    if os.path.exists(cp) and os.path.getsize(cp) > 0:
        with open(cp, 'rb') as f:
            return f.read()
    src = os.path.join(LQ_MEDIA_DIR, m.file_path)
    if m.kind == 'image':
        im = Image.open(src)
    else:
        pdf = _lq_mat_pdf(m)
        if not pdf:
            return None
        import hashlib as _hmp
        raw = _lq_pdf_render(pdf, _hmp.md5(('mat%d:%s' % (m.id, os.path.getmtime(pdf))).encode()).hexdigest(), int(n),
                             dpi=150 if width <= 1240 else 200)
        if not raw:
            return None
        im = Image.open(io.BytesIO(raw))
    im = im.convert('RGB')
    if im.width != width:
        im = im.resize((width, max(1, int(im.height * width / im.width))), Image.LANCZOS)
    raw = _lq_png_bytes(im)
    try:
        os.makedirs(os.path.dirname(cp), exist_ok=True)
        with open(cp + '.tmp', 'wb') as f:
            f.write(raw)
        os.replace(cp + '.tmp', cp)
    except OSError:
        _swallow()
    return raw


@app.route('/lockquiz/materials', methods=['GET', 'POST'])
@login_required
def lq_materials():
    """后台：上传 / 管理作业资料（给哪个孩子、科目、要求、显示到哪天）。"""
    _lq_guard('view')
    if request.method == 'POST':
        _lq_guard('edit')
        act = request.form.get('act')
        if act in ('order', 'bulk_delete', 'play_mode', 'noskip'):          # ★ 2026-10-22 拖动排序 / 全选删除 / 播放方式（页面里异步提交）
            return _lq_mat_bulk(act)
        if act == 'delete':
            m = db.session.get(LqMaterial, int(request.form.get('mid') or 0))
            if m and (m.owner_id == current_user.id or _lq_all()):
                m.is_active = False
                db.session.commit()
                audit('delete', 'lockquiz', target='material:%d' % m.id, detail='删除作业资料「%s」' % m.title)
                flash('已删除「%s」' % m.title, 'success')
            return redirect(url_for('lq_materials'))
        files = [f for f in request.files.getlist('files') if f and f.filename]
        if not files:
            flash('请选择要上传的文件（图片 / PDF / Excel）', 'danger')
            return redirect(url_for('lq_materials'))
        import uuid as _uu
        n = 0
        # ★ 2026-10-12：资料归到「这个孩子所在的家庭」（设备主人）名下 —— 管理员 / 能看全部家庭的人替别人家传资料时，
        #   原来记在上传人名下，孩子那台电脑（按设备主人取资料）就永远看不到
        _mem = (request.form.get('member') or '').strip()[:40]
        _own = _lq_mat_owner(_mem)
        _new9 = []
        for f in files[:20]:
            ext = os.path.splitext(f.filename)[1].lower()
            kind = LQ_MAT_EXT.get(ext)
            if not kind:
                flash('「%s」格式不支持（支持图片、PDF、Excel、CSV、Word、视频 MP4 / MOV / WebM、音频 MP3 / M4A / WAV）%s' % (
                    f.filename, '；这个视频格式浏览器放不了，请先转成 MP4 再传' if ext in LQ_MAT_VIDEO_BAD else ''), 'warning')
                continue
            path = os.path.join(_lq_mat_dir(_own), _uu.uuid4().hex + ext)
            f.save(path)
            size = os.path.getsize(path)
            if size > (LQ_MAT_VIDEO_MAX if kind in LQ_MAT_MEDIA else LQ_MAT_MAX):
                os.remove(path)
                flash('「%s」超过 %s，没传上' % (f.filename, '1GB' if kind in LQ_MAT_MEDIA else '50MB'), 'warning')
                continue
            if kind == 'video' and not _lq_video_sig_ok(path, ext):
                os.remove(path)
                flash('「%s」不是有效的视频文件，没传上' % f.filename, 'warning')
                continue
            title = (request.form.get('title') or '').strip()
            if not title or len(files) > 1:
                title = (title + ' · ' if title else '') + os.path.splitext(f.filename)[0]
            _nm9 = LqMaterial(owner_id=_own, member=_mem,
                              subject=(request.form.get('subject') or '').strip()[:20], title=title[:120],
                              note=(request.form.get('note') or '').strip()[:500], kind=kind,
                              file_path=os.path.relpath(path, LQ_MEDIA_DIR), file_name=f.filename[:200], size=size,
                              show_until=(request.form.get('show_until') or '').strip()[:10])
            db.session.add(_nm9)
            _new9.append(_nm9)
            n += 1
        db.session.commit()
        for _x9 in _new9:                                     # ★ 2026-10-16 文档提前出图；HEVC / MOV 视频自动转 H.264
            if _x9.kind == 'video' and _lq_video_fix(_x9) == 'running':
                flash('「%s」是 H.265（HEVC）/ MOV：孩子电脑放不了这种编码，服务器正在自动转成 H.264 的 MP4，转好后就能播放，不用重传' % _x9.file_name, 'info')
            elif _x9.kind in ('pdf', 'word', 'excel'):
                _lq_mat_prerender(_x9)
        if n:
            audit('create', 'lockquiz', target='material', detail='上传作业资料 %d 个' % n)
            flash('已上传 %d 个，孩子在答题页「📎 作业资料」里就能看到' % n, 'success')
        return redirect(url_for('lq_materials'))
    q = LqMaterial.query.filter_by(is_active=True)
    if not _lq_all():
        q = q.filter_by(owner_id=current_user.id)
    mats = q.order_by(LqMaterial.sort_order, LqMaterial.id.desc()).limit(300).all()
    _nd9 = 0
    for _x9 in mats:                                          # 音频 / 视频时长：没量过的补量（每次最多 12 个，免得页面慢）
        if _x9.kind in LQ_MAT_MEDIA and not _x9.duration and _nd9 < 12:
            _nd9 += 1
            _lq_mat_dur(_x9)
    if _nd9:
        db.session.commit()
    _vtx = {}
    for _x9 in mats:                                          # ★ 2026-10-16 已经传上去的 HEVC 老视频：打开列表时自动补转
        if _x9.kind == 'video':
            try:
                _vtx[_x9.id] = _lq_video_fix(_x9)
            except Exception:                                 # noqa: BLE001
                _vtx[_x9.id] = ''
    members = []
    for dv in _lq_scope(LqDevice).filter_by(is_active=True).all():
        for m in (_lq_cfg(dv).get('members') or []):
            if m.get('name') and m['name'] not in members:
                members.append(m['name'])
    try:
        _pst = _lq_push_status([x.id for x in mats])
    except Exception as _eps:                                  # noqa: BLE001  推送表还没建好等情况：页面照常打开
        db.session.rollback()
        app.logger.warning('[家庭答题] 推送状态读取出错：%r', _eps)
        _pst = {}
    return render_template('lockquiz/materials.html', mats=mats, members=members, today=get_local_now().strftime('%Y-%m-%d'), play_mode=_lq_mat_play(_lq_mat_owner('')),
                           no_skip=_lq_mat_noskip(_lq_mat_owner('')),
                           play_modes=LQ_MAT_PLAY_MODES,
                           chunk=LQ_MAT_CHUNK, video_max=LQ_MAT_VIDEO_MAX, push_status={str(k): v for k, v in _pst.items()}, vtx=_vtx)


# ═══════════ 作业资料：排序 / 时长 / 播放方式 / 批量（2026-10-22）═══════════
# 现场：「作业资料需要家长可以排序，排序后显示在电脑上面，可以设置为依次播放、重复播放，其次展示播放的时间，这样家长更好把握观看时间；增加全选框删除」。
LQ_MAT_PLAY_MODES = [('seq', '依次播放（播完自动放下一份）'), ('loop_all', '全部循环（放完一轮从头再来）'), ('one', '单个重复（一份反复放）'), ('stop', '播完就停')]


def _lq_mat_noskip(owner_id):
    return (get_setting('lq_mat_noskip:%s' % owner_id, '') or '') == '1'


def _lq_mat_play(owner_id):
    v = (get_setting('lq_mat_play:%s' % owner_id, '') or 'seq').strip()
    return v if v in dict(LQ_MAT_PLAY_MODES) else 'seq'


def _lq_mat_dur(m):
    """量音频 / 视频时长（秒，ffmpeg 读头）。量不到记 -1，下次不再量。调用方 commit。"""
    if m.kind not in LQ_MAT_MEDIA or m.duration:
        return m.duration or 0
    import subprocess
    ff = _lq_ffmpeg()
    dur = -1
    if ff:
        try:
            out = subprocess.run([ff, '-hide_banner', '-i', os.path.join(LQ_MEDIA_DIR, m.file_path)], capture_output=True, timeout=20).stderr.decode('utf-8', 'replace')
            mm = re.search(r'Duration: (\d+):(\d+):([\d.]+)', out)
            if mm:
                dur = max(1, int(int(mm.group(1)) * 3600 + int(mm.group(2)) * 60 + float(mm.group(3)) + 0.5))
        except Exception:                                    # noqa: BLE001
            dur = -1
    m.duration = dur
    return dur


def lq_fmt_dur(n):
    n = int(n or 0)
    if n <= 0:
        return ''
    return ('%d:%02d:%02d' % (n // 3600, n // 60 % 60, n % 60)) if n >= 3600 else ('%d:%02d' % (n // 60, n % 60))


app.jinja_env.globals['lq_fmt_dur'] = lq_fmt_dur


def _lq_mat_bulk(act):
    """拖动排序 / 全选删除 / 播放方式。只动自己家的（能看全部家庭的人照旧）。"""
    if act == 'noskip':
        on = request.form.get('on') == '1'
        set_setting('lq_mat_noskip:%s' % _lq_mat_owner(''), '1' if on else '')
        audit('update', 'lockquiz', target='material', detail='作业资料%s快进' % ('不许' if on else '允许'))
        return jsonify(ok=True, msg=('已设为不许快进：孩子只能往回拖、不能往前跳' if on else '已允许快进') + '（电脑端 2.57 起，下次同步生效）')
    if act == 'play_mode':
        v = request.form.get('mode') or 'seq'
        if v not in dict(LQ_MAT_PLAY_MODES):
            return jsonify(ok=False, error='不认识的播放方式')
        set_setting('lq_mat_play:%s' % _lq_mat_owner(''), v)
        audit('update', 'lockquiz', target='material', detail='作业资料播放方式：%s' % dict(LQ_MAT_PLAY_MODES)[v])
        return jsonify(ok=True, msg='已设为「%s」，孩子电脑下次同步（约 1 分钟内）生效' % dict(LQ_MAT_PLAY_MODES)[v].split('（')[0])
    ids = [int(x) for x in (request.form.get('ids') or '').split(',') if x.strip().isdigit()][:500]
    q = LqMaterial.query.filter(LqMaterial.id.in_(ids)) if ids else None
    if q is None:
        return jsonify(ok=False, error='没选资料')
    if not _lq_all():
        q = q.filter(LqMaterial.owner_id == current_user.id)
    rows = {m.id: m for m in q.all()}
    if act == 'order':
        for i, mid in enumerate(ids):
            if mid in rows:
                rows[mid].sort_order = i + 1
        db.session.commit()
        return jsonify(ok=True, msg='顺序已保存，孩子电脑上按这个顺序显示 / 播放')
    n = 0
    for m in rows.values():
        if m.is_active:
            m.is_active = False
            n += 1
    db.session.commit()
    audit('delete', 'lockquiz', target='material', detail='批量删除作业资料 %d 份：%s' % (n, '、'.join(m.title for m in rows.values())[:300]))
    return jsonify(ok=True, n=n, msg='已删除 %d 份' % n)


@app.route('/lockquiz/materials/push_many', methods=['POST'])
@login_required
def lq_material_push_many():
    """选中的几份按排好的顺序一起推送：孩子电脑弹出一个查看器，按家长的播放方式依次 / 循环播放。"""
    _lq_guard('edit')
    ids = [int(x) for x in (request.form.get('ids') or '').split(',') if x.strip().isdigit()][:40]
    try:
        mins = max(0, min(7200, int(request.form.get('min_seconds') or 0)))
    except ValueError:
        mins = 0
    q = LqMaterial.query.filter(LqMaterial.id.in_(ids), LqMaterial.is_active.is_(True)) if ids else None
    if q is None:
        return jsonify(ok=False, error='没选资料')
    if not _lq_all():
        q = q.filter(LqMaterial.owner_id == current_user.id)
    mats = sorted(q.all(), key=lambda m: (m.sort_order or 0, -m.id))
    n, devs = 0, set()
    for m in mats:
        targets = _lq_push_devices(m)
        if m.kind in ('pdf', 'word', 'excel'):
            _lq_mat_prerender(m)
        for dv, mem in targets:
            LqMatPush.query.filter(LqMatPush.material_id == m.id, LqMatPush.device_id == dv.id,
                                   LqMatPush.state.in_(('pending', 'deferred'))).update({'state': 'canceled', 'msg': '重新推送'}, synchronize_session=False)
            db.session.add(LqMatPush(owner_id=m.owner_id, material_id=m.id, device_id=dv.id, member=mem, min_seconds=mins, by=(current_user.username or '')[:60]))
            devs.add(dv.id)
        if targets:
            n += 1
    if not n:
        return jsonify(ok=False, error='选中的资料都还没有配对好的电脑，推送不了：先在「家庭答题 → 电脑」里给孩子的电脑配对')
    db.session.commit()
    tot = sum(max(0, m.duration or 0) for m in mats)
    audit('update', 'lockquiz', target='material', detail='按顺序推送作业资料 %d 份到 %d 台电脑' % (n, len(devs)))
    return jsonify(ok=True, msg='已按顺序推送 %d 份到 %d 台电脑（%s），20 秒内弹出%s' % (
        n, len(devs), dict(LQ_MAT_PLAY_MODES)[_lq_mat_play(_lq_mat_owner(''))].split('（')[0],
        ('，音视频合计 %s' % lq_fmt_dur(tot)) if tot else ''), status=_lq_push_status([m.id for m in mats]))


# ═══════════ 作业资料「推送到电脑」（2026-10-15） ═══════════
# 现场：「作业资料，是否可以加个按钮，用户上传了可以点击马上展示到电脑端，这样就避免了孩子不看」。
#   家长点「📺 推送到电脑」（可选至少看多久）→ 每台该看的电脑记一行 LqMatPush → 电脑端心跳（20 秒一次，2.52 起）带走 →
#   锁屏程序全屏弹出这份资料（没锁屏也弹，孩子在看的视频 / 音乐先暂停；正在答题就答完再弹）→ 弹出、看了多久报回来，页面上实时显示。
LQ_PUSH_TTL = 24 * 3600                 # 电脑 24 小时都没接收（一直关机）就作废，免得几天后突然弹出旧资料
LQ_PUSH_MIN_VER = (2, 52)
LQ_PUSH_LIVE = ('pending', 'deferred', 'shown')


def _lq_push_devices(m):
    """这份资料该弹到哪几台电脑：资料所在家庭的、配对好的电脑；指定了孩子的只给有这个孩子的电脑。[(设备, 孩子)]"""
    out = []
    for dv in LqDevice.query.filter_by(owner_id=m.owner_id, is_active=True).all():
        if not dv.key_hash or (dv.kind or 'pc') != 'pc':
            continue
        names = [x.get('name') for x in (_lq_cfg(dv).get('members') or []) if x.get('name')]
        if m.member:
            if m.member in names:
                out.append((dv, m.member))
        elif names:
            out.append((dv, ''))
    return out


def _lq_push_expire():
    lim = get_local_now() - timedelta(seconds=LQ_PUSH_TTL)
    n = LqMatPush.query.filter(LqMatPush.state.in_(('pending', 'deferred')), LqMatPush.created_at < lim).update(
        {'state': 'expired'}, synchronize_session=False)
    if n:
        db.session.commit()


def _lq_push_payload(dev):
    """给电脑心跳回的推送：还没看完的那几份，一起放进一个查看器（上一份 / 下一份）。没有返回 None。"""
    lim = get_local_now() - timedelta(seconds=LQ_PUSH_TTL)
    rows = LqMatPush.query.filter(LqMatPush.device_id == dev.id, LqMatPush.state.in_(LQ_PUSH_LIVE),
                                  LqMatPush.created_at >= lim).order_by(LqMatPush.id).limit(40).all()
    _ord = {x.id: (x.sort_order or 0) for x in LqMaterial.query.filter(LqMaterial.id.in_({r.material_id for r in rows})).all()} if rows else {}
    rows.sort(key=lambda r: (_ord.get(r.material_id, 0), r.id))     # ★ 2026-10-22 按家长排的顺序弹出 / 播放
    items, ids, mins, who, by, dirty = [], [], 0, [], '', False
    for r in rows:
        m = db.session.get(LqMaterial, r.material_id)
        if m is None or not m.is_active or m.owner_id != dev.owner_id:
            r.state, r.msg, dirty = 'canceled', '资料已删除', True
            continue
        ids.append(r.id)
        items.append({'id': m.id, 'kind': m.kind, 'title': m.title, 'note': m.note or '', 'push': r.id})
        mins = max(mins, int(r.min_seconds or 0))
        if r.member and r.member not in who:
            who.append(r.member)
        by = r.by or by
    if dirty:
        db.session.commit()
    if not items:
        return None
    if not dev.web_token:
        dev.web_token = _lq_uuid.uuid4().hex
        db.session.commit()
    names = [x.get('name') for x in (_lq_cfg(dev).get('members') or []) if x.get('name')]
    from urllib.parse import quote as _q_pu
    url = '%s%s?m=%s&tab=mat&pc=1' % (_lq_public_base(), url_for('lq_web_quiz', token=dev.web_token), _q_pu((who or names or [''])[0]))
    return {'ids': ids, 'items': items, 'mat_url': url, 'min_seconds': mins, 'member': '、'.join(who), 'by': by, 'play_mode': _lq_mat_play(dev.owner_id), 'no_skip': _lq_mat_noskip(dev.owner_id)}


def _lq_push_ack(dev, ps):
    """电脑报回来的推送状态 {推送编号: {state: shown / done / deferred, seconds, msg}}。"""
    if not isinstance(ps, dict) or not ps:
        return
    ids = [int(k) for k in list(ps)[:100] if str(k).isdigit()]
    if not ids:
        return
    now = get_local_now()
    for r in LqMatPush.query.filter(LqMatPush.id.in_(ids), LqMatPush.device_id == dev.id).all():
        v = ps.get(str(r.id)) or {}
        st = v.get('state') if isinstance(v, dict) else None
        if r.state in ('done', 'expired') or (r.state == 'canceled' and st != 'done'):
            continue
        if st == 'done':
            r.state, r.msg = 'done', ''
            r.shown_at = r.shown_at or now
            r.closed_at = r.closed_at or now
            try:
                r.seconds = max(0, min(86400, int(v.get('seconds') or 0)))
            except (TypeError, ValueError):
                r.seconds = 0
        elif st == 'shown' and r.state != 'shown':
            r.state, r.msg = 'shown', ''
            r.shown_at = r.shown_at or now
        elif st == 'deferred' and r.state == 'pending':
            r.state, r.msg = 'deferred', str(v.get('msg') or '')[:200]
    db.session.commit()


def _lq_fmt_secs(n):
    n = int(n or 0)
    return ('%d 分 %d 秒' % (n // 60, n % 60)) if n >= 60 else ('%d 秒' % n)


def _lq_push_status(mids):
    """{资料 id: [{text, cls, pid, cancel}]}：最近 24 小时的推送，每台电脑只看最新一条。"""
    if not mids:
        return {}
    _lq_push_expire()
    lim = get_local_now() - timedelta(seconds=LQ_PUSH_TTL)
    rows = LqMatPush.query.filter(LqMatPush.material_id.in_(list(mids)), LqMatPush.created_at >= lim).order_by(LqMatPush.id.desc()).all()
    devs = {d.id: d for d in LqDevice.query.filter(LqDevice.id.in_({r.device_id for r in rows})).all()} if rows else {}
    _durs = {x.id: (x.duration or 0) for x in LqMaterial.query.filter(LqMaterial.id.in_(list(mids))).all()}
    multi = len({r.device_id for r in rows}) > 1
    now, out, seen = get_local_now(), {}, set()
    for r in rows:
        if (r.material_id, r.device_id) in seen:
            continue
        seen.add((r.material_id, r.device_id))
        dv = devs.get(r.device_id)
        pre = ('「%s」' % ((dv.name or dv.hostname or '电脑') if dv else '电脑')) if multi else ''
        t0 = r.created_at.strftime('%H:%M') if r.created_at else ''
        if r.state == 'pending':
            txt, cls = '⏳ %s等电脑接收（%s 推送）' % (pre, t0), 'text-primary'
            if dv is not None and _lq_ver_tuple(dv.client_version) and _lq_ver_tuple(dv.client_version) < LQ_PUSH_MIN_VER:
                txt += ' · 电脑端还是 %s，要升级到 2.52 才会弹出' % dv.client_version
                cls = 'text-danger'
            elif dv is not None and (not dv.last_seen or (now - dv.last_seen).total_seconds() > 120):
                txt += ' · 电脑现在离线，开机联网后马上弹出'
                cls = 'text-warning'
        elif r.state == 'deferred':
            txt, cls = '⏸ %s%s' % (pre, r.msg or '孩子正在答题，答完马上弹出'), 'text-warning'
        elif r.state == 'shown':
            txt, cls = '👀 %s%s 已在电脑上弹出，正在看' % (pre, r.shown_at.strftime('%H:%M') if r.shown_at else ''), 'text-success'
        elif r.state == 'done':
            _du9 = _durs.get(r.material_id) or 0
            txt, cls = '✅ %s%s 弹出，这份看了 %s%s' % (pre, r.shown_at.strftime('%H:%M') if r.shown_at else '', _lq_fmt_secs(r.seconds),
                                                    ('（时长 %s%s）' % (lq_fmt_dur(_du9), '，没听完' if (r.seconds or 0) < _du9 * 0.9 else '，听完了')) if _du9 > 0 else ''), \
                ('text-success' if not _du9 or (r.seconds or 0) >= _du9 * 0.9 else 'text-warning')
        elif r.state == 'expired':
            txt, cls = '%s24 小时内电脑都没接收，已作废' % pre, 'text-secondary'
        else:
            txt, cls = '%s已取消（%s 推送）' % (pre, t0), 'text-secondary'
        out.setdefault(r.material_id, []).append({'text': txt, 'cls': cls, 'pid': r.id, 'cancel': r.state in ('pending', 'deferred')})
    return out


@app.route('/lockquiz/materials/<int:mid>/push', methods=['POST'])
@login_required
def lq_material_push(mid):
    """家长点「推送到电脑」：这份资料马上在孩子电脑上全屏弹出。"""
    _lq_guard('edit')
    m = _lq_owned(LqMaterial, mid)
    if not m.is_active:
        return jsonify(ok=False, error='这份资料已删除')
    try:
        mins = max(0, min(3600, int(request.form.get('min_seconds') or 0)))
    except ValueError:
        mins = 0
    targets = _lq_push_devices(m)
    if not targets:
        return jsonify(ok=False, error='「%s」还没有配对好的电脑，推送不了：先在「家庭答题 → 电脑」里给孩子的电脑配对' % (m.member or '家里的孩子'))
    now, notes = get_local_now(), []
    if m.kind == 'video' and _lq_video_fix(m) == 'running':
        notes.append('这个视频是 H.265（HEVC）/ MOV，服务器正在转成电脑能放的 H.264，转好前电脑上会提示「过几分钟再打开」')
    elif m.kind in ('pdf', 'word', 'excel'):
        _lq_mat_prerender(m)
    for dv, mem in targets:
        LqMatPush.query.filter(LqMatPush.material_id == m.id, LqMatPush.device_id == dv.id,
                               LqMatPush.state.in_(('pending', 'deferred'))).update({'state': 'canceled', 'msg': '重新推送'},
                                                                                    synchronize_session=False)
        db.session.add(LqMatPush(owner_id=m.owner_id, material_id=m.id, device_id=dv.id, member=mem, min_seconds=mins,
                                 by=(current_user.username or '')[:60]))
        nm = dv.name or dv.hostname or '电脑'
        if _lq_ver_tuple(dv.client_version) and _lq_ver_tuple(dv.client_version) < LQ_PUSH_MIN_VER:
            notes.append('「%s」电脑端还是 %s：要先升级到 2.52 才会弹出（家庭答题 → 电脑端更新 里发布 2.52）' % (nm, dv.client_version))
        elif not dv.last_seen or (now - dv.last_seen).total_seconds() > 120:
            notes.append('「%s」现在离线：开机联网后马上弹出（24 小时内有效）' % nm)
    db.session.commit()
    audit('update', 'lockquiz', target='material:%d' % m.id, detail='推送作业资料「%s」到 %d 台电脑%s' % (
        m.title, len(targets), '（至少看 %d 分钟）' % (mins // 60) if mins else ''))
    msg = '已推送到 %d 台电脑，20 秒内全屏弹出%s。' % (len(targets), '，至少看 %s 才能关' % _lq_fmt_secs(mins) if mins else '')
    return jsonify(ok=True, msg=msg + ('\n\n' + '\n'.join(notes) if notes else ''), status=_lq_push_status([m.id]))


@app.route('/lockquiz/materials/push/<int:pid>/cancel', methods=['POST'])
@login_required
def lq_material_push_cancel(pid):
    _lq_guard('edit')
    r = _lq_owned(LqMatPush, pid)
    if r.state in ('pending', 'deferred'):
        r.state, r.msg = 'canceled', '家长取消'
        db.session.commit()
    return jsonify(ok=True, status=_lq_push_status([r.material_id]))


@app.route('/lockquiz/materials/push_status')
@login_required
def lq_material_push_status():
    _lq_guard('view')
    ids = [int(x) for x in (request.args.get('ids') or '').split(',')[:300] if x.isdigit()]
    q = LqMaterial.query.filter(LqMaterial.id.in_(ids)) if ids else None
    if q is not None and not _lq_all():
        q = q.filter(LqMaterial.owner_id == current_user.id)
    return jsonify(ok=True, status=_lq_push_status([x.id for x in q.all()] if q is not None else []))


@app.route('/lockquiz/materials/chunk', methods=['POST'])
@login_required
def lq_material_chunk():
    """作业资料分片上传（视频 / 大文件，2026-10-14）：每片 8MB，按顺序传；最后一片到齐后拼起来、校验、登记。
    为什么分片：网站前面的反向代理一般限制单次上传几十 MB（client_max_body_size），整段视频一次传会被 413 挡掉。"""
    _lq_guard('edit')
    up = (request.form.get('up') or '').strip()
    if not re.fullmatch(r'[0-9a-f]{16,32}', up):
        return jsonify(ok=False, error='上传编号不对'), 400
    try:
        idx, total = int(request.form.get('idx')), int(request.form.get('total'))
    except (TypeError, ValueError):
        return jsonify(ok=False, error='分片序号不对'), 400
    name = (request.form.get('name') or '')[:200]
    ext = os.path.splitext(name)[1].lower()
    kind = LQ_MAT_EXT.get(ext)
    if not kind:
        return jsonify(ok=False, error='「%s」格式不支持%s' % (name, '：这个视频格式浏览器放不了，请先转成 MP4 再传' if ext in LQ_MAT_VIDEO_BAD else '')), 400
    mx = LQ_MAT_VIDEO_MAX if kind in LQ_MAT_MEDIA else LQ_MAT_MAX
    if total < 1 or total > mx // LQ_MAT_CHUNK + 2 or not (0 <= idx < total):
        return jsonify(ok=False, error='「%s」超过 %s' % (name, '1GB' if kind in LQ_MAT_MEDIA else '50MB')), 400
    f = request.files.get('chunk')
    if not f:
        return jsonify(ok=False, error='没收到分片'), 400
    tmpd = os.path.join(LQ_MEDIA_DIR, 'materials', '_up')
    os.makedirs(tmpd, exist_ok=True)
    part = os.path.join(tmpd, '%d_%s.part' % (current_user.id, up))
    have = os.path.getsize(part) if os.path.exists(part) else 0
    if idx == 0 and have:
        os.remove(part)
        have = 0
    if have != idx * LQ_MAT_CHUNK:                            # 断线重传同一片：按已收到的长度判断，顺序不对就让前端从这里续传
        return jsonify(ok=False, error='分片顺序不对', resume=have // LQ_MAT_CHUNK), 409
    data = f.read(LQ_MAT_CHUNK + 1)
    if len(data) > LQ_MAT_CHUNK or (idx < total - 1 and len(data) != LQ_MAT_CHUNK):
        return jsonify(ok=False, error='分片大小不对'), 400
    with open(part, 'ab') as fh:
        fh.write(data)
    if idx < total - 1:
        return jsonify(ok=True, next=idx + 1)
    size = os.path.getsize(part)
    if size > mx:
        os.remove(part)
        return jsonify(ok=False, error='「%s」超过 %s' % (name, '1GB' if kind in LQ_MAT_MEDIA else '50MB')), 400
    if kind == 'video' and not _lq_video_sig_ok(part, ext):
        os.remove(part)
        return jsonify(ok=False, error='「%s」不是有效的视频文件' % name), 400
    mem = (request.form.get('member') or '').strip()[:40]
    own = _lq_mat_owner(mem)
    import uuid as _uu
    path = os.path.join(_lq_mat_dir(own), _uu.uuid4().hex + ext)
    os.replace(part, path)
    title = (request.form.get('title') or '').strip()
    if not title or request.form.get('multi') == '1':
        title = (title + ' · ' if title else '') + os.path.splitext(name)[0]
    m = LqMaterial(owner_id=own, member=mem, subject=(request.form.get('subject') or '').strip()[:20], title=title[:120],
                   note=(request.form.get('note') or '').strip()[:500], kind=kind, file_path=os.path.relpath(path, LQ_MEDIA_DIR),
                   file_name=name, size=size, show_until=(request.form.get('show_until') or '').strip()[:10])
    db.session.add(m)
    db.session.commit()
    audit('create', 'lockquiz', target='material:%d' % m.id, detail='上传作业资料「%s」（%s，%.1f MB）' % (m.title, kind, size / 1048576.0))
    if kind in LQ_MAT_MEDIA:
        try:
            _lq_mat_dur(m)
            db.session.commit()
        except Exception:                                     # noqa: BLE001
            db.session.rollback()
    if kind in ('pdf', 'word', 'excel'):
        _lq_mat_prerender(m)                                  # ★ 2026-10-16 上传完就把每一页提前出好图，孩子打开时不用等
    if kind == 'audio' and not app.config.get('TESTING'):
        try:                                                  # ★ 2026-10-22 音频上传完就开始出字幕，孩子打开时多半已经好了
            _lq_mat_lyrics(m, request.url_root)
        except Exception:                                     # noqa: BLE001
            _swallow()
    warn = ''
    _tx9 = _lq_video_fix(m) if kind == 'video' else 'skip'
    if _tx9 == 'running':
        warn = ('「%s」是 H.265（HEVC，苹果手机默认格式）或 MOV：孩子电脑放不了这种编码，服务器正在自动转成 H.264 的 MP4（大约是视频时长的一半），'
                '转好后电脑端就能正常播放，不用你重传。' % name)
    elif _tx9 == 'ok':
        warn = '「%s」原来是 H.265（HEVC）/ MOV，已自动转成孩子电脑能放的 H.264 MP4。' % name
    elif _tx9 == 'fail':
        warn = ('「%s」是 H.265（HEVC，苹果手机默认格式）/ MOV，服务器自动转换没成功（%s）：孩子电脑可能放不出画面。'
                '请在手机「设置 → 相机 → 格式」选「兼容性最佳」重拍，或转成 H.264 的 MP4 再传。' % (name, (_lq_vtx_state(m.id).get('msg') or '')[:80]))
    return jsonify(ok=True, id=m.id, done=True, warn=warn)


@app.route('/lockquiz/materials/<int:mid>/file')
@login_required
def lq_material_file(mid):
    """后台预览原文件。"""
    _lq_guard('view')
    m = db.session.get(LqMaterial, mid)
    if not m or (m.owner_id != current_user.id and not _lq_all()):
        abort(404)
    from flask import send_file as _sfm
    return _sfm(os.path.join(LQ_MEDIA_DIR, m.file_path), download_name=m.file_name, as_attachment=bool(request.args.get('dl')), conditional=True,
                mimetype=LQ_MAT_MIME.get(os.path.splitext(m.file_name or '')[1].lower()) if m.kind in LQ_MAT_MEDIA else None)


@app.route('/api/lockquiz/mat/<int:mid>')
def lq_api_mat_file(mid):
    """电脑端取作业资料文件（设备密钥鉴权；只给这家的、没删的）。"""
    from flask import send_file as _sfa
    dev = _lq_device_auth()
    if dev is None:
        return _lq_api_err('设备未配对或密钥无效', 401)
    m = db.session.get(LqMaterial, mid)
    if not m or not m.is_active or m.owner_id != dev.owner_id:
        return _lq_api_err('没有这个资料', 404)
    if m.kind == 'video' and _lq_video_fix(m) == 'running':
        return _lq_api_err('这个视频正在转成电脑能放的格式（H.264），过几分钟再打开', 503)
    return _sfa(os.path.join(LQ_MEDIA_DIR, m.file_path), download_name=m.file_name, max_age=0)


# ═══════ 作业资料 · 音频字幕（2026-10-22）═══════
# 现场：「听 MP3 的时候页面是黑色的，孩子看到就不起劲；识别到 MP3 的时候可以显示点内容？比如播放出来的单词音调，展示出来」。
# 做法：音频第一次被打开（或上传完）时，服务器用阿里百炼录音识别（paraformer-v2，和朗读打卡同一把 Key）转出「带时间的每一句 + 每个词」，
#   再让 AI 给里面的英文单词标上音标和中文意思；结果存在音频旁边（<文件>.lyr.json），以后直接用。
#   电脑端 / 网页播放时：屏幕上跟着声音滚动字幕（当前句大字、前后句淡色），正在读的英文单词单独放大显示「单词 /音标/ 中文」，下面一排跳动的音柱。
_LQ_LYR_RUN = {}


def _lq_lyr_path(m):
    return os.path.join(LQ_MEDIA_DIR, m.file_path) + '.lyr.json'


def _lq_asr_timed(url):
    """录音识别，带时间：返回 (ok, [{'b','e','text','words':[{'b','e','w'}]}] 或错误)。回归里会替换。"""
    import urllib.request as _ur
    import time as _tm
    cfg = _lq_hw_cfg()
    if cfg is None or cfg['prov_key'] != 'qwen':
        return False, '字幕要用阿里百炼（通义）语音识别：家庭答题 → 全局设置 → AI 改作业 里选「阿里通义千问」并填密钥'
    base = (get_setting('lq_asr_base', 'https://dashscope.aliyuncs.com/api/v1') or '').rstrip('/')
    hdr = {'Authorization': 'Bearer ' + cfg['key'], 'Content-Type': 'application/json'}
    body = {'model': get_setting('lq_asr_model', 'paraformer-v2') or 'paraformer-v2', 'input': {'file_urls': [url]},
            'parameters': {'language_hints': ['en', 'zh']}}
    try:
        req = _ur.Request(base + '/services/audio/asr/transcription', data=json.dumps(body).encode('utf-8'),
                          headers=dict(hdr, **{'X-DashScope-Async': 'enable'}))
        tid = json.loads(_ur.urlopen(req, timeout=30).read().decode('utf-8'))['output']['task_id']
        for _i in range(120):                                    # 最多等约 10 分钟（长音频）
            _tm.sleep(5)
            out = json.loads(_ur.urlopen(_ur.Request(base + '/tasks/' + tid, headers=hdr), timeout=30).read().decode('utf-8'))['output']
            if out.get('task_status') == 'SUCCEEDED':
                sens = []
                for r in out.get('results') or []:
                    if r.get('subtask_status') == 'SUCCEEDED' and r.get('transcription_url'):
                        tj = json.loads(_ur.urlopen(r['transcription_url'], timeout=30).read().decode('utf-8'))
                        for t in tj.get('transcripts') or []:
                            for x in t.get('sentences') or []:
                                sens.append({'b': int(x.get('begin_time') or 0), 'e': int(x.get('end_time') or 0), 'text': (x.get('text') or '').strip(),
                                             'words': [{'b': int(w.get('begin_time') or 0), 'e': int(w.get('end_time') or 0),
                                                        'w': ((w.get('text') or '') + (w.get('punctuation') or '')).strip()} for w in x.get('words') or []]})
                sens.sort(key=lambda z: z['b'])
                return True, sens
            if out.get('task_status') == 'FAILED':
                return False, '语音识别失败：%s' % (out.get('message') or out.get('code') or '')[:200]
        return False, '语音识别超时'
    except Exception as e:                                        # noqa: BLE001
        return False, '语音识别出错：%s' % str(e)[:200]


def _lq_lyr_words(sens):
    """给字幕里的英文单词标音标和中文（AI 一次标完，最多 200 个）。返回 {小写单词: {'ipa','cn'}}。回归里会替换。"""
    ws = []
    for x in sens:
        for w in re.findall(r"[A-Za-z][A-Za-z'\-]*", x.get('text') or ''):
            lw = w.lower().strip("'-")
            if len(lw) > 1 and lw not in ws:
                ws.append(lw)
    if not ws:
        return {}
    cfg = _lq_hw_cfg()
    if cfg is None:
        return {}
    prompt = ('给下面这些英语单词标注英式音标（IPA，不带斜杠）和简短中文意思（小学生能懂，最多 6 个字）。'
              '只输出 JSON 对象：{"单词": {"ipa": "...", "cn": "..."}}。单词：' + ', '.join(ws[:200]))
    ok, text, _r, _a = _lq_ai_call([{'role': 'user', 'content': prompt}], 6000, cfg, 120, 'lyrics')
    d = LQR.parse_ai_json(text) if ok else None
    out = {}
    if isinstance(d, dict):
        for k, v in d.items():
            if isinstance(v, dict):
                out[str(k).lower()] = {'ipa': str(v.get('ipa') or '').strip('/ ')[:40], 'cn': str(v.get('cn') or '')[:20]}
    return out


def _lq_mat_lyrics(m, root=''):
    """音频字幕：有现成的直接给；没有就后台开始识别（state=running），客户端隔几秒再问。"""
    p = _lq_lyr_path(m)
    if os.path.exists(p):
        try:
            d = json.load(io.open(p, encoding='utf-8'))
            return dict(d, ok=True, state=d.get('state') or 'ok')
        except ValueError:
            _swallow()
    if _LQ_LYR_RUN.get(m.id):
        return {'ok': True, 'state': 'running', 'msg': '正在识别里面说的话，马上出字幕'}
    cfg = _lq_hw_cfg()
    if cfg is None or cfg['prov_key'] != 'qwen':
        return {'ok': True, 'state': 'off', 'msg': '家长还没开语音识别，只能听（家庭答题 → 全局设置 → AI 改作业 选阿里通义千问）'}
    root = (root or get_setting('site_url', '') or '').rstrip('/')
    if not root:
        return {'ok': True, 'state': 'off', 'msg': '服务器地址不明，暂时出不了字幕'}
    exp = int(time.time()) + 7200
    url = '%s/lq/matpub/%d/%d/%s' % (root, m.id, exp, LQR.media_sig(app.secret_key, 'm%d' % m.id, exp))
    mid = m.id
    _LQ_LYR_RUN[mid] = time.time()

    def _go():
        with app.app_context():
            try:
                ok, sens = _lq_asr_timed(url)
                if not ok:
                    d = {'state': 'fail', 'msg': sens, 'sentences': [], 'dict': {}}
                else:
                    d = {'state': 'ok', 'sentences': sens, 'dict': _lq_lyr_words(sens)}
                if d['state'] == 'ok' or 'Key' not in (d.get('msg') or ''):
                    with io.open(p, 'w', encoding='utf-8') as fh:
                        json.dump(d, fh, ensure_ascii=False)
            except Exception as e:                            # noqa: BLE001
                app.logger.warning('[家庭答题] 音频字幕失败：%s', e)
            finally:
                _LQ_LYR_RUN.pop(mid, None)
    if app.config.get('LQ_HW_SYNC'):                          # 回归 / 测试：同步跑（全量回归机器忙时后台线程 20 秒都可能没轮到，偶发红）
        _go()
    else:
        threading.Thread(target=_go, daemon=True).start()
    return {'ok': True, 'state': 'running', 'msg': '正在识别里面说的话，马上出字幕'}


@app.route('/lq/matpub/<int:mid>/<int:exp>/<sig>')
def lq_mat_pub_file(mid, exp, sig):
    """给语音识别服务取音频用的限时签名链接（2 小时有效；不登录、只凭签名）。"""
    if exp < time.time() or not _lq_hmac.compare_digest(sig, LQR.media_sig(app.secret_key, 'm%d' % mid, exp)):
        return 'forbidden', 403
    m = db.session.get(LqMaterial, mid)
    if m is None or m.kind != 'audio':
        return 'not found', 404
    return send_file(os.path.join(LQ_MEDIA_DIR, m.file_path), conditional=True)


# ★ 2026-10-24 现场「视频还是无法播放，系统显示都已经转了格式」：电脑端用 Windows 自带的 MCI（DirectShow）放视频，
#   很多 Windows 10/11 没有 MP4 的拆包组件，H.264 的 MP4 也打不开（「初始化 MCI 时发生问题」）。电脑端（2.71）打不开时改要 ?fmt=mpg：
#   这里转成 MPEG-1 视频 + MP2 声音（.mpg，所有 Windows 自带就能放），第一次后台转、转好缓存在原文件旁边，以后直接给。
_LQ_MPG_RUN = set()
_LQ_MPG_LK = threading.Lock()


def _lq_video_mpg_cmd(ff, src, dst):
    return [ff, '-y', '-v', 'error', '-i', src, '-map', '0:v:0', '-map', '0:a:0?', '-c:v', 'mpeg1video', '-q:v', '3',
            '-vf', "scale='trunc(min(iw,1280)/2)*2':-2,fps=25", '-c:a', 'mp2', '-b:a', '192k', '-ar', '44100', '-ac', '2', '-f', 'mpeg', dst]


def _lq_video_mpg(m):
    """MPEG-1 版的路径（转好了）；还没转好返回 None 并在后台开转（同一个视频只转一次）；转不了返回 ''。"""
    src = os.path.join(LQ_MEDIA_DIR, m.file_path or '')
    dst = src + '.mpg1.mpg'
    if os.path.exists(dst) and os.path.getsize(dst) > 1024:
        return dst
    st = _lq_vtx_state(m.id)
    if st.get('mpg') == 'fail':
        return ''
    ff = _lq_ffmpeg()
    if not ff or not os.path.exists(src):
        return ''
    with _LQ_MPG_LK:
        if m.id in _LQ_MPG_RUN:
            return None
        _LQ_MPG_RUN.add(m.id)
    mid = m.id

    def _go():
        import subprocess as _spm
        try:
            p = _spm.run(_lq_video_mpg_cmd(ff, src, dst + '.part.mpg'), capture_output=True, timeout=7200)
            if p.returncode == 0 and os.path.exists(dst + '.part.mpg') and os.path.getsize(dst + '.part.mpg') > 1024:
                os.replace(dst + '.part.mpg', dst)
            else:
                with app.app_context():
                    setting_json_update('lq_mat_tx:%d' % mid, lambda d_: d_.update(mpg='fail', mpg_msg=(p.stderr or b'').decode('utf-8', 'replace')[-200:]))
        except Exception:                                    # noqa: BLE001
            _swallow()
        finally:
            with _LQ_MPG_LK:
                _LQ_MPG_RUN.discard(mid)
    if app.config.get('LQ_HW_SYNC'):
        _go()
        return dst if os.path.exists(dst) else ''
    threading.Thread(target=_go, daemon=True).start()
    return None


@app.route('/lq/q/<token>/mat/<int:mid>')
def lq_web_mat_file(token, mid):
    """答题页取资料文件（凭答题口令；只给这家的、没删的）。?sheets=1：Excel 转成表格数据。"""
    from flask import send_file as _sfw, Response as _Rm
    dev = _lq_web_dev(token)
    m = db.session.get(LqMaterial, mid)
    if dev is None or not m or not m.is_active or m.owner_id != dev.owner_id:
        return _Rm('没有这个资料', status=404, mimetype='text/plain')
    if m.kind == 'video' and _lq_video_fix(m) == 'running':      # ★ 2026-10-16 HEVC 正在转 H.264：先别给放不了的原文件
        if request.args.get('pages'):
            return jsonify(ok=False, error='这个视频正在转成电脑能放的格式（H.264），过几分钟再打开')
        return _Rm('这个视频正在转成电脑能放的格式（H.264），过几分钟再打开', status=503, mimetype='text/plain; charset=utf-8')
    path = os.path.join(LQ_MEDIA_DIR, m.file_path)
    if request.args.get('fmt') == 'mpg' and m.kind == 'video':   # 电脑端 2.71：这台电脑放不了 MP4 → 要 MPEG-1 版
        mp = _lq_video_mpg(m)
        if mp is None:
            return _Rm('正在转成这台电脑能放的格式，一两分钟后自动播放', status=503, mimetype='text/plain; charset=utf-8')
        if not mp:
            return _Rm('这个视频转不了格式（服务器缺 ffmpeg 或文件损坏）：请换一个视频再传', status=404, mimetype='text/plain; charset=utf-8')
        return _sfw(mp, mimetype='video/mpeg', download_name=os.path.splitext(m.file_name or 'video')[0] + '.mpg', max_age=0)
    if request.args.get('lyrics'):                           # ★ 2026-10-22 听音频时屏幕上跟着出字幕 + 单词音标（电脑端 2.57 / 网页）
        if m.kind != 'audio':
            return jsonify(ok=False, error='只有音频有字幕')
        return jsonify(_lq_mat_lyrics(m, request.url_root))
    if request.args.get('pages'):                            # ★ 2026-10-15 电脑锁屏里直接显示：先问这份有几页
        if m.kind in LQ_MAT_MEDIA:                            # 音频也回 kind=video：电脑端（2.53）走同一个播放器（MCI 原生能放 MP3），media 给以后的版本区分
            return jsonify(ok=True, kind='video', media=m.kind, n=0, size=m.size, name=m.file_name)
        if m.kind == 'image':
            return jsonify(ok=True, kind='image', n=1)
        pdf = _lq_mat_pdf(m)
        if not pdf:
            return jsonify(ok=False, error='这份资料转换不了（服务器缺 Chromium 转换组件，或文件已损坏）：请换成 PDF 再传')
        try:
            import pypdf as _pp
            n = len(_pp.PdfReader(pdf).pages)
        except Exception as e:                                # noqa: BLE001
            return jsonify(ok=False, error='资料打不开：%s' % type(e).__name__)
        _w9 = request.args.get('w', type=int)
        _lq_mat_prerender(m, sorted({min(3000, max(200, _w9))} | set(LQ_MAT_PNG_W)) if _w9 else None)   # 孩子翻页前把后面的页都出好
        return jsonify(ok=True, kind=m.kind, n=n)
    if request.args.get('page'):                             # 第 N 页的图片（按电脑屏幕要的宽度）
        try:
            raw = _lq_mat_page_png(m, request.args.get('page', type=int) or 1, request.args.get('w', type=int) or 1200)
        except Exception:                                     # noqa: BLE001
            raw = None
        if not raw:
            return _Rm('这一页出不了图', status=404, mimetype='text/plain')
        _wq = request.args.get('w', type=int) or 1200
        if m.kind != 'image' and not os.path.exists(_lq_mat_png_cache(m, (request.args.get('page', type=int) or 1) + 1, max(200, min(3000, _wq)))):
            _lq_mat_prerender(m, [max(200, min(3000, _wq))])     # 电脑端（2.52）按自己窗口宽度要图：这个宽度的后面几页一起提前出
        r = _Rm(raw, mimetype='image/png')
        r.headers['Cache-Control'] = 'private, max-age=3600'
        return r
    if request.args.get('html') and m.kind == 'word':        # ★ 2026-10-09 Word 转网页（电脑受控窗口不能下载，原来看不了）
        try:
            return jsonify(ok=True, html=_lq_docx_html(path))
        except Exception as e:                                # noqa: BLE001
            return jsonify(ok=False, error='文档打不开（%s）：请换成 PDF 再传' % type(e).__name__)
    if request.args.get('sheets') and m.kind == 'excel':
        try:
            return jsonify(ok=True, sheets=_lq_excel_sheets(path))
        except Exception as e:                                # noqa: BLE001
            return jsonify(ok=False, error='表格打不开：%s' % type(e).__name__)
    # 视频按需分段取（Range / 206），边下边放、拖进度条不用等整段；inline 显示，不弹下载
    return _sfw(path, download_name=m.file_name, max_age=3600, conditional=True,
                mimetype=LQ_MAT_MIME.get(os.path.splitext(m.file_name or '')[1].lower()) if m.kind in LQ_MAT_MEDIA else None)


def _lq_q_public(q, qno, cfg):
    """题目给页面的部分：不含答案与解析。键盘类型与电脑端屏幕键盘同一规则。"""
    import lq_questions as LQQ
    ans = str(q.answer)
    if q.options:
        pad, extra = 'none', ''
    elif re.fullmatch(r'[A-Za-z]+', ans):
        pad, extra = 'letters', ''
    elif all(ch in '0123456789.-/:,，' for ch in ans):
        pad, extra = 'digits', ''.join(c for c in '.-/:,' if c in ans or c in (q.hint or ''))
    else:
        pad, extra = 'text', ''
    return {'no': qno, 'subject': q.subject, 'text': q.text, 'options': list(q.options), 'hint': q.hint,
            'preview': bool(getattr(q, 'preview', False)),
            # 💡提示 = 解题方法（答案遮住）；错过 HARD_TIMES 次的错题直接亮出来
            'tip': LQQ.mask_answer(q.explain, q.answer),
            'speak_en': q.speak, 'speech': LQQ.speech_text(q, qno), 'pad': pad, 'extra': extra}


def _lq_web_pub(q, st, cfg):
    """题面 + 错题重练标记（错过几次；错得多的直接给提示）。"""
    d = _lq_q_public(q, st['qno'], cfg)
    qd = st.get('q') or {}
    if qd.get('retry'):
        d.update(retry=True, wrong_times=qd.get('wrong_times', 0), hard=qd.get('wrong_times', 0) >= LQR.HARD_TIMES)
    return d


def _lq_q_dump(q):
    return {'subject': q.subject, 'text': q.text, 'answer': q.answer, 'options': list(q.options), 'explain': q.explain,
            'hint': q.hint, 'ordered': q.ordered, 'speak': q.speak, 'lesson': q.lesson,
            'preview': bool(getattr(q, 'preview', False)), 'unit': getattr(q, 'unit', '')}


# ─────────── 家庭答题 · 单元测（PRD「K-9 单元阶段性测试系统」第一期，2026-09-29）───────────
# 盘问全部按推荐 +「做到家庭答题里面一起，比如原先第一单元做完的题目加一些没有做过的整合一个单元的测试题目」：
#   · 卷子 = 这个孩子这单元做过的题（LqDone + 错题本里这单元的，错过的优先，约 4 成）+ 没做过的新题（程序 / 审过的课文题，每个知识点至少一道），
#     题干和已选题相似度 ≥ 60% 的不要；
#   · 学到的页码翻过的单元都能考（孩子答题页「单元测」分区），全屏、计时、答题卡、切屏 3 次自动交卷；
#   · 交卷立刻判分 → A/B/C/D、知识点掌握率（< 60% 标红）、诊断语（程序写，不用 AI）→ 错题进错题本 → 每道错题的知识点再出 3 道变式题练；
#   · A 奖 20 分、B 奖 10 分（全局设置可改），同一单元每天只奖一次。
LQ_EXAM_OLD_SHARE = 0.4


def _lq_week_report(owner_id, member, now=None):
    """一个孩子的本周学习周报（dict）：答题次数、正确率及环比、单元测、最弱知识点、到期错题、积分收支。"""
    now = now or get_local_now()
    d0 = (now - timedelta(days=7)).strftime('%Y-%m-%dT%H:%M:%S')
    d_1 = (now - timedelta(days=14)).strftime('%Y-%m-%dT%H:%M:%S')

    def _rate(a, b):
        rs = LqRecord.query.filter(LqRecord.owner_id == owner_id, LqRecord.member == member, LqRecord.rec_time >= a,
                                   LqRecord.rec_time < b).all()
        c = sum(r.correct or 0 for r in rs)
        w = sum(r.wrong or 0 for r in rs)
        return len(rs), (round(c * 100.0 / (c + w), 1) if (c + w) else None), c + w
    n, rate, qn = _rate(d0, now.strftime('%Y-%m-%dT%H:%M:%S') + 'Z')
    n0, rate0, _q0 = _rate(d_1, d0)
    exams = LqExam.query.filter(LqExam.owner_id == owner_id, LqExam.member == member, LqExam.status == 'completed',
                                LqExam.finished_at >= now - timedelta(days=7)).order_by(LqExam.finished_at).all()
    mt = _lq_topic_mastery(owner_id, member, days=14)
    weak = sorted(mt.items(), key=lambda x: x[1])[:3]
    due_n = len(_lq_wrong_due(owner_id, member, limit=200))
    kid = LqKid.query.filter_by(owner_id=owner_id, name=member).first()
    pin = pout = 0
    if kid is not None:
        for pl in LqPointLog.query.filter(LqPointLog.kid_id == kid.id, LqPointLog.created_at >= now - timedelta(days=7)).all():
            if (pl.delta or 0) > 0:
                pin += pl.delta
            else:
                pout += -(pl.delta or 0)
    return {'member': member, 'sessions': n, 'questions': qn, 'rate': rate, 'rate_prev': rate0, 'sessions_prev': n0,
            'exams': [(e.unit_title or e.unit_key or '', e.level or '', e.score) for e in exams], 'weak': weak, 'due_wrong': due_n,
            'points_in': pin, 'points_out': pout, 'points_now': (kid.points if kid else None)}


def _lq_week_text(r):
    def _cmp(a, b):
        if a is None:
            return '—'
        if b is None:
            return '%s%%' % a
        d = round(a - b, 1)
        return '%s%%（%s%s）' % (a, '比上周 +' if d >= 0 else '比上周 ', d)
    lines = ['%s 本周：答题 %d 次 / %d 题，正确率 %s' % (r['member'], r['sessions'], r['questions'], _cmp(r['rate'], r['rate_prev']))]
    if r['exams']:
        lines.append('单元测：' + '；'.join('%s %s 级（%s 分）' % (t, lv or '-', ('%g' % sc) if sc is not None else '-') for t, lv, sc in r['exams']))
    if r['weak']:
        lines.append('最需要加强：' + '、'.join('%s（%d%%）' % (t, round(v * 100)) for t, v in r['weak']))
    lines.append('到期该复习的错题 %d 道；积分 +%d / -%d%s' % (r['due_wrong'], r['points_in'], r['points_out'],
                                                   ('，现有 %d' % r['points_now']) if r['points_now'] is not None else ''))
    if r['sessions'] == 0:
        lines.append('这周没有答题记录 —— 看看锁屏答题是不是没开 / 电脑没联网。')
    return '\n'.join(lines)


def _lq_weekly_sweep(now=None, force=False):
    """每小时调用：每天清一次 90 天前的逐题记录；每周日 19 点后给每个家庭发一份学习周报（待办 + 推送），同一周只发一次。"""
    now = now or get_local_now()
    _day = now.strftime('%Y-%m-%d')
    if get_setting('lq_done_pruned', '') != _day:
        try:
            LqDone.query.filter(LqDone.created_at < now - timedelta(days=90)).delete(synchronize_session=False)
            db.session.commit()
        except Exception:                                    # noqa: BLE001
            db.session.rollback()
        set_setting('lq_done_pruned', _day)
    if not force and (now.weekday() != 6 or now.hour < 19):
        return 0
    wk = now.strftime('%G-W%V')
    if not force and get_setting('lq_week_sent', '') == wk:
        return 0
    n = 0
    owners = {}
    for k in LqKid.query.all():
        owners.setdefault(k.owner_id, []).append(k.name)
    for oid, names in owners.items():
        parts = [_lq_week_text(_lq_week_report(oid, nm, now)) for nm in names if nm]
        if not parts:
            continue
        txt = '\n\n'.join(parts)
        _lq_remind(oid, '家庭答题周报（%s）' % wk, txt)
        try:
            push_user(oid, '家庭答题周报', txt, ev='digest')
        except Exception:                                    # noqa: BLE001
            _swallow()
        n += 1
    db.session.commit()
    set_setting('lq_week_sent', wk)
    return n


def _lq_topic_mastery(owner_id, member, days=30):
    """知识点掌握度：近 N 天逐题记录按知识点算正确率，越近的权重越大（7 天内 ×2）。样本少于 3 题的不算。→ {topic: 0~1}"""
    now = get_local_now()
    acc = {}
    try:
        for t, ok, at in db.session.query(LqDone.topic, LqDone.ok, LqDone.created_at).filter(
                LqDone.owner_id == owner_id, LqDone.member == member, LqDone.created_at >= now - timedelta(days=days),
                LqDone.topic.isnot(None), LqDone.topic != '').all():
            wgt = 2.0 if at and (now - at).days < 7 else 1.0
            a = acc.setdefault(t, [0.0, 0.0, 0])
            a[0] += wgt * (1 if ok else 0)
            a[1] += wgt
            a[2] += 1
    except Exception:                                        # noqa: BLE001
        return {}
    return {t: round(a[0] / a[1], 3) for t, a in acc.items() if a[2] >= 3 and a[1]}


def _lq_done_add(owner_id, member, qd, ok):
    """网页答题逐题记「做过的题」（只记按课本出、带单元的）。"""
    if not qd.get('unit_key') or qd.get('retry') or qd.get('today'):
        return
    try:
        db.session.add(LqDone(owner_id=owner_id, member=member, unit_key=qd['unit_key'][:80], topic=(qd.get('topic') or '')[:30],
                              qkey=LQR.qkey(qd.get('subject'), qd.get('text'), qd.get('answer')), ok=bool(ok),
                              q_json=json.dumps({k: qd.get(k) for k in ('subject', 'text', 'answer', 'options', 'explain', 'hint',
                                                                       'ordered', 'speak', 'topic', 'unit')}, ensure_ascii=False)))
    except Exception:                                        # noqa: BLE001
        _swallow()


def _lq_exam_assigns(owner_id):
    """家长布置的单元测：[{id, member, book, ui, title, due, created, eid(考完填)}]。"""
    try:
        return json.loads(get_setting('lq_exam_assign:%d' % owner_id, '') or '[]')
    except ValueError:
        return []


def _lq_exam_assigns_save(owner_id, rows):
    set_setting('lq_exam_assign:%d' % owner_id, json.dumps(rows[-200:], ensure_ascii=False))


def _lq_exam_units(owner_id, m):
    """这个孩子能考的单元：各科设的课本里，学到的页码已经翻到（起始页 ≤ 当前页）的单元，带最近一次成绩。"""
    import lq_textbooks as _TB
    import lq_questions as LQQ
    books = _lq_all_books()
    out = []
    # ★ 2026-10-16 原来每个单元各查 3 次（最近一次、最高分、做过的题数）；改成一次全取再按单元分
    _last, _best, _done = {}, {}, {}
    for e in LqExam.query.filter_by(owner_id=owner_id, member=m['name'], status='completed').order_by(LqExam.finished_at).all():
        _last[e.unit_key] = e
        if e.score is not None and (_best.get(e.unit_key) is None or e.score > _best[e.unit_key]):
            _best[e.unit_key] = e.score
    for uk_, n_ in db.session.query(LqDone.unit_key, db.func.count(LqDone.id)).filter(
            LqDone.owner_id == owner_id, LqDone.member == m['name']).group_by(LqDone.unit_key).all():
        _done[uk_] = n_
    for subj, bc in _lq_member_books(m).items():
        k = (bc or {}).get('book')
        b = books.get(k)
        if not b:
            continue
        with _LQ_ENGINE_LOCK:
            LQQ.PROGRESS = LQR.progress_value(m.get('progress') or 'auto', get_local_now().date())
            try:
                learned, _ah = _TB.unit_sets(k, LQQ.book_page(bc, k), 0)
            except Exception:                               # noqa: BLE001
                learned = []
        titles = {u.get('title') for u in learned}
        todo = {(a['book'], a['ui']): a for a in _lq_exam_assigns(owner_id) if a.get('member') == m['name'] and not a.get('eid')}
        for ui, u in enumerate(b.get('units') or []):
            if (u.get('title') not in titles and (k, ui) not in todo) or not ((u.get('topics') or []) != ['review'] and (u.get('topics') or u.get('items'))):
                continue
            uk = '%s:%s' % (k, u.get('key') or ui)
            last = _last.get(uk)
            best = _best.get(uk)
            out.append({'book': k, 'ui': ui, 'subject': subj, 'book_title': b['title'], 'title': u.get('title', ''),
                        'assigned': bool(todo.get((k, ui))), 'due': (todo.get((k, ui)) or {}).get('due', ''),
                        'current': u is learned[-1], 'last_level': last.level if last else '', 'best': best,
                        'done': _done.get(uk, 0)})
    return out


LQ_EXAM_AUTO_MIN_DONE = 8                                    # 这个单元至少做过几道题才算「学过」，才自动布置单元测


def _lq_exam_auto(owner_id, force=False):
    """★ 2026-10-20 现场「第一单元学习完成后可以出单元测试题目」：学完一个单元（课本进度已经翻到下一个单元、这个单元做过 ≥ 8 道题、
    还没考过也没布置过）→ 自动布置这个单元的单元测（截止 3 天后），孩子锁屏名字下面 / 答题页「单元测」置顶出现，家长收到铃铛。
    每个孩子一次最多补 2 个单元（刚开始用时前面学过的单元不会一下子全压上来）；家长取消过的自动布置不再出；家长可以关掉。
    每小时最多算一次（设备同步时顺带调用）。返回新布置了几个。"""
    if (get_setting('lq_exam_auto:%d' % owner_id, '1') or '1') == '0':
        return 0
    now = get_local_now()
    key = 'lq_exam_auto_at:%d' % owner_id
    try:
        last = float(get_setting(key, '') or 0)
    except ValueError:
        last = 0
    if not force and now.timestamp() - last < 3600:
        return 0
    set_setting(key, str(now.timestamp()))
    rows = _lq_exam_assigns(owner_id)
    seen = {(a.get('member'), a.get('book'), a.get('ui')) for a in rows}
    skip = set(json.loads(get_setting('lq_exam_auto_skip:%d' % owner_id, '') or '[]'))
    members = {}
    for dv in LqDevice.query.filter_by(owner_id=owner_id, is_active=True).all():
        for m in (_lq_cfg(dv).get('members') or []):
            if m.get('name'):
                members.setdefault(m['name'], m)
    made = []
    for name, m in members.items():
        try:
            units = _lq_exam_units(owner_id, m)
        except Exception:                                   # noqa: BLE001
            app.logger.exception('[单元测] 自动布置：算单元失败')
            continue
        cands = [u for u in units if not u['current'] and not u['assigned'] and u['best'] is None and not u['last_level']
                 and u['done'] >= LQ_EXAM_AUTO_MIN_DONE and (name, u['book'], u['ui']) not in seen
                 and '%s|%s|%s' % (name, u['book'], u['ui']) not in skip]
        for u in sorted(cands, key=lambda x: x['ui'], reverse=True)[:2]:
            rows.append({'id': _lq_uuid.uuid4().hex[:10], 'member': name, 'book': u['book'], 'ui': u['ui'], 'title': u['title'],
                         'book_title': u['book_title'], 'due': (now.date() + timedelta(days=3)).isoformat(),
                         'created': now.strftime('%Y-%m-%d %H:%M'), 'auto': True})
            made.append('%s「%s · %s」' % (name, u['subject'], u['title']))
    if made:
        _lq_exam_assigns_save(owner_id, rows)
        _smart_rem_add(owner_id, ('单元学完了，已自动布置单元测：' + '、'.join(made))[:200],
                       '孩子在电脑锁屏名字下面 / 答题页「单元测」里考（3 天内）。不想考可以在「家庭答题 → 单元测」里取消，或关掉「学完自动布置」。',
                       '其他', 'lq_exam', 0, 'lq_exam')
    db.session.commit()
    return len(made)


def _lq_exam_build(owner_id, member, grade, book_key, ui, n):
    """组一张单元卷。返回 (题目列表[含答案], 单元)。"""
    import lq_questions as LQQ
    import lq_textbooks as _TB
    b = _lq_all_books()[book_key]
    unit = b['units'][ui]
    uk = '%s:%s' % (book_key, unit.get('key') or ui)
    topics = [t for t in (unit.get('topics') or []) if t != 'review' and t in LQQ._TOPICS] + (['custom'] if unit.get('items') else [])
    paper, texts = [], []

    def take(qd, src):
        if not qd.get('text') or qd.get('answer') in (None, ''):
            return False
        # 题干去重：课文题 / 文字题相似度 ≥ 60% 不要（PRD）；程序出的题同一模板只是数字不同 —— 数字不同就是不同的题，
        #   只挡几乎一模一样的（≥ 90%），否则「观察物体」这种单题型单元连 20 题都凑不齐（回归抓到）
        # ★ 2026-10-05 回归连续两天抓到：门槛只看「新来的这道」—— 先进卷一道课文题、后来一道程序题跟它像 70%，
        #   按程序题的 90% 放行了，卷面上就有两道很像的题。改成两道里只要有一道是课文 / 文字题就按 60% 挡。
        _cq = (qd.get('topic') or 'custom') == 'custom'
        if any(LQR.similar(qd['text'], t) >= (0.6 if (_cq or tc) else 0.9) for t, tc in texts):
            return False
        paper.append(dict(qd, src=src))
        texts.append((qd['text'], _cq))
        return True
    # ★ 2026-10-15 回归偶发「每个知识点都覆盖到」漏题（单独压测 40 次漏 10 次）：原来先放做过的题、再出新题 ——
    #   做过的题里有家长自建的文字题（如「5 × 6 = ?」），去重规则「有一道是课文 / 文字题就按 60% 挡」会把同类口算新题一道道挡掉，
    #   整张卷就没有这个知识点。改成：① 先每个知识点各出一道新题（出不成放回队尾重试，每个最多 15 次）→ ② 再放做过的题 → ③ 新题轮流补满。
    #   去重规则不变，冲突时被挡的是做过的题（候选多，换一道就是），知识点不会缺。
    done = LqDone.query.filter_by(owner_id=owner_id, member=member, unit_key=uk).order_by(LqDone.created_at.desc()).limit(300).all()
    wb = LqWrong.query.filter_by(owner_id=owner_id, member=member, unit=unit.get('title', '')).all()
    seen_texts = {json.loads(r.q_json or '{}').get('text') for r in done}
    with _LQ_ENGINE_LOCK:
        _lq_load_books()
        bc = {'book': book_key, 'page': unit.get('page') or 0, 'preview': 0}
        learned, _ah = _TB.unit_sets(book_key, unit.get('page') or 0, 0)
        ctx = {'book': book_key, 'units': learned, 'page': unit.get('page') or 0, 'preview': 0, 'ahead': False}
        _ = bc

        def gen(t):
            try:
                q = LQQ._TOPICS[t](unit, ctx)
            except Exception:                               # noqa: BLE001
                return False
            return bool(q) and q.text not in seen_texts and take(dict(_lq_q_dump(q), topic=t, unit=unit.get('title', '')), 'new')
        # ① 每个知识点先保证一道新题
        cover, cover_fail, tries = list(topics), {}, 0
        while cover and len(paper) < n and tries < n * 25:
            tries += 1
            t = cover.pop(0)
            if not gen(t):
                cover_fail[t] = cover_fail.get(t, 0) + 1
                if cover_fail[t] < 15:
                    cover.append(t)
        # ② 做过的题：错过的优先，再随机
        pool = [(0, json.loads(w.q_json or '{}')) for w in wb] + [(0 if not r.ok else 1, json.loads(r.q_json or '{}')) for r in done]
        _lq_rand.shuffle(pool)
        pool.sort(key=lambda x: x[0])
        old_cap, old_n = int(round(n * LQ_EXAM_OLD_SHARE)), 0
        for _p, qd in pool:
            if old_n >= old_cap or len(paper) >= n:
                break
            if take(dict(qd, topic=qd.get('topic') or 'custom'), 'old'):
                old_n += 1
        # ③ 新题轮流补满
        tries = 0
        while topics and len(paper) < n and tries < n * 25:
            tries += 1
            gen(topics[tries % len(topics)])
        # ③ 还不够（题型少的小单元，如「观察物体」只有 6 种题）：用前面学过的单元出复习题补，最多补到卷子的一半
        #   （2026-09-29「继续」：上一版说「需要的话把前面学过的单元混进来做复习」）
        prev = [u_ for u_ in learned if u_.get('title') != unit.get('title') and (u_.get('topics') or []) != ['review']]
        cap = n - len(paper) if len(paper) >= n // 2 else n // 2
        added, tries = 0, 0
        while prev and len(paper) < n and added < cap and tries < n * 25:
            tries += 1
            u_ = prev[tries % len(prev)]
            ts = [t for t in (u_.get('topics') or []) if t in LQQ._TOPICS]
            if not ts:
                continue
            t = ts[tries % len(ts)]
            try:
                q = LQQ._TOPICS[t](u_, dict(ctx, units=learned))
            except Exception:                               # noqa: BLE001
                continue
            if q and take(dict(_lq_q_dump(q), topic='review:' + t, unit=u_.get('title', '')), 'review'):
                added += 1
    _lq_rand.shuffle(paper)
    paper = paper[:n]
    # ④ 动笔题（第二期「拍照批改主观题」，2026-09-29）：挑 2～3 道短答案的填空题改成「写在纸上、拍照交」——
    #   答案是程序 / 审过的题库给的，AI 只负责认孩子写的字（不让 AI 判对错的标准），认出来再用同一个判题函数比对。
    k_w = int(get_setting('lq_exam_written', '') or (2 if LQR.GRADES.index(grade) <= 5 else 3) if grade in LQR.GRADES else 2)
    cands = [q for q in paper if not q.get('options') and 0 < len(str(q.get('answer') or '')) <= 20]
    for q in cands[-k_w:] if k_w > 0 else []:
        q['written'] = True
    paper = [q for q in paper if not q.get('written')] + [q for q in paper if q.get('written')]   # 动笔题放最后
    return paper, unit, uk


def _lq_exam_pub(q, i):
    return {'i': i, 'subject': q.get('subject'), 'text': q.get('text'), 'options': q.get('options') or [],
            'hint': q.get('hint') or '', 'speak': q.get('speak') or '', 'written': bool(q.get('written'))}


LQ_EXAM_PHOTO_DIR = os.path.join(LQ_MEDIA_DIR, 'exam')
EXAM_OCR_PROMPT = ('这是小学生写在纸上的考试答案照片。下面是要找的题号和题目（只用来定位，不要替孩子作答、不要改正孩子写的）：\n%s\n'
                   '请逐题读出孩子**最后写下的答案**（涂改掉的不算；竖式只要最后的得数；看不清就写空字符串）。只输出 JSON：'
                   '{"answers": {"题号": "孩子写的答案"}}')


def _lq_exam_ocr(images_b64, written):
    """AI 认动笔题的答案（回归里替换）。written: [(题号, 题目)]。返回 (ok, {题号: 孩子写的} 或 错误说明)。"""
    cfg = _lq_hw_cfg()
    if cfg is None:
        return False, '还没配置看图 AI'
    content = [{'type': 'text', 'text': EXAM_OCR_PROMPT % '\n'.join('第 %d 题：%s' % (n_, t_) for n_, t_ in written)}] + \
              [{'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + b}} for b in images_b64]
    ok, text, _r, _a = _lq_ai_call([{'role': 'user', 'content': content}], 3000, cfg, 120, 'exam_ocr')
    d = LQR.parse_ai_json(text) if ok else None
    if not isinstance(d, dict) or not isinstance(d.get('answers'), dict):
        return False, (text if not ok else 'AI 没认出来')[:200]
    return True, {str(k): str(v or '').strip() for k, v in d['answers'].items()}


def _lq_exam_api(dev, cfg, m, act, d):
    """网页答题 act = ex_units / ex_start / ex_cheat / ex_submit / ex_vcheck（孩子「单元测」分区）。"""
    import lq_questions as LQQ
    import lq_textbooks as _TB
    if act == 'ex_units':
        return jsonify(ok=True, units=_lq_exam_units(dev.owner_id, m))
    if act == 'ex_start':
        units = _lq_exam_units(dev.owner_id, m)
        u = next((x for x in units if x['book'] == d.get('book') and x['ui'] == d.get('ui')), None)
        if u is None:
            return _lq_api_err('这个单元还没学到，不能考')
        n, minutes, total = LQR.exam_plan(m.get('grade'))
        n = int(get_setting('lq_exam_n', '') or n)
        minutes = int(get_setting('lq_exam_minutes', '') or minutes)
        paper, unit, uk = _lq_exam_build(dev.owner_id, m['name'], m.get('grade'), u['book'], u['ui'], n)
        if not paper:
            return _lq_api_err('这个单元暂时组不出卷子')
        ex = LqExam(id=_lq_uuid.uuid4().hex, owner_id=dev.owner_id, device_id=dev.id, member=m['name'], book_key=u['book'],
                    unit_key=uk, unit_title=unit.get('title', ''), paper_json=json.dumps(paper, ensure_ascii=False),
                    total=total, minutes=minutes, status='testing')
        db.session.add(ex)
        db.session.commit()
        return jsonify(ok=True, eid=ex.id, title='%s · %s' % (u['book_title'], ex.unit_title), minutes=minutes, total=total,
                       speak_all=LQR.GRADES.index(m.get('grade')) <= 4 if m.get('grade') in LQR.GRADES else False,
                       questions=[_lq_exam_pub(q, i) for i, q in enumerate(paper)],
                       n_old=sum(1 for q in paper if q.get('src') == 'old'))
    ex = db.session.get(LqExam, str(d.get('eid') or ''))
    if ex is None or ex.device_id != dev.id or ex.member != m['name']:
        return _lq_api_err('没有这场考试')
    if act == 'ex_photo':                                   # 动笔题拍照（可多张，交卷前传）
        import base64 as _b64e
        if ex.status != 'testing':
            return _lq_api_err('已经交卷了')
        try:
            raw = _b64e.b64decode(str(d.get('image') or '').split(',')[-1])
        except (ValueError, TypeError):
            raw = b''
        if not raw or len(raw) > 12 * 1024 * 1024:
            return _lq_api_err('照片没传上来或太大')
        os.makedirs(LQ_EXAM_PHOTO_DIR, exist_ok=True)
        k_ = len([f for f in os.listdir(LQ_EXAM_PHOTO_DIR) if f.startswith(ex.id)])
        if k_ >= 4:
            return _lq_api_err('最多 4 张')
        with open(os.path.join(LQ_EXAM_PHOTO_DIR, '%s_%d.jpg' % (ex.id, k_)), 'wb') as f:
            f.write(raw)
        return jsonify(ok=True, n=k_ + 1)
    if act == 'ex_cheat':
        if ex.status == 'testing':
            ex.cheat_count = int(ex.cheat_count or 0) + 1
            db.session.commit()
        return jsonify(ok=True, cheat=ex.cheat_count, force=ex.cheat_count >= 3)
    if act == 'ex_submit':
        if ex.status != 'testing':
            return jsonify(ok=True, report=json.loads(ex.report_json or '{}'), points=ex.points or 0)
        paper = json.loads(ex.paper_json or '[]')
        ans = d.get('answers') if isinstance(d.get('answers'), dict) else {}
        # 动笔题：拍了照就交 AI 认字，再用同一个判题函数比对；没拍 / 认不出 → 待家长批改（先按没答算，家长在报告里改）
        written = [(i, qd) for i, qd in enumerate(paper) if qd.get('written')]
        wstat = {}
        if written:
            import base64 as _b64w
            import glob as _gbw
            photos = sorted(_gbw.glob(os.path.join(LQ_EXAM_PHOTO_DIR, ex.id + '_*.jpg')))
            if photos:
                imgs = []
                for p_ in photos:
                    try:
                        imgs.append(_lq_img_b64(open(p_, 'rb').read()))
                    except Exception:                        # noqa: BLE001  拍坏的照片跳过
                        _swallow()
                okw, got = _lq_exam_ocr([x for x in imgs if x], [(i + 1, qd['text']) for i, qd in written])
                for i, _qd in written:
                    if okw and str(got.get(str(i + 1)) or '').strip():
                        ans[str(i)] = got[str(i + 1)]
                        wstat[i] = 'ai'
                    else:
                        wstat[i] = 'pending'
            else:
                wstat = {i: 'pending' for i, _qd in written}
        results, wrong_list = [], []
        for i, qd in enumerate(paper):
            val = str(ans.get(str(i)) or '').strip()
            q = LQQ.Q(**{k: qd.get(k) for k in ('subject', 'text', 'answer', 'options', 'explain', 'hint', 'ordered', 'speak')
                         if qd.get(k) is not None})
            ok = bool(val) and LQQ.check_answer(q, val)
            results.append({'topic': qd.get('topic') or 'custom', 'ok': ok, 'written': wstat.get(i, ''), 'user': val})
            _lq_done_add(dev.owner_id, m['name'], dict(qd, unit_key=ex.unit_key), ok)
            if not ok:
                _lq_wrong_add(dev.owner_id, m['name'], m.get('grade'), qd, False)            # 错题同步进错题本
                wrong_list.append({'i': i, 'text': qd['text'], 'answer': qd['answer'], 'user': val, 'explain': qd.get('explain') or '',
                                   'topic': qd.get('topic') or 'custom'})
        b = _lq_all_books().get(ex.book_key) or {}
        unit = next((u for u in b.get('units') or [] if u.get('title') == ex.unit_title), {})
        _tn = dict(_TB.TOPIC_NAMES, **{'review:' + k_: '复习 · ' + v_ for k_, v_ in _TB.TOPIC_NAMES.items()})
        rep = LQR.exam_report(results, _tn, ex.unit_title, unit.get('page'), ex.total or 100)
        rep.update(wrongs=wrong_list, cheat=int(ex.cheat_count or 0), auto=bool(d.get('auto')), results=results,
                   written=[{'i': i, 'text': qd['text'], 'answer': qd['answer'], 'user': results[i]['user'], 'ok': results[i]['ok'],
                             'by': wstat.get(i)} for i, qd in written],
                   pending=sum(1 for v in wstat.values() if v == 'pending'))
        # 变式题：每个错的知识点 3 道（程序题换数字重出；课文题从同单元别的审过的题里挑）
        variants = []
        with _LQ_ENGINE_LOCK:
            _lq_load_books()
            learned, _ah = _TB.unit_sets(ex.book_key, unit.get('page') or 0, 0)
            ctx = {'book': ex.book_key, 'units': learned, 'page': unit.get('page') or 0, 'preview': 0, 'ahead': False}
            for t in dict.fromkeys(w['topic'] for w in wrong_list):
                got, tries = 0, 0
                while got < 3 and tries < 30:
                    tries += 1
                    try:
                        _t0 = t.split(':', 1)[-1]
                        q = LQQ._TOPICS[_t0](unit, ctx) if _t0 in LQQ._TOPICS else None
                    except Exception:                       # noqa: BLE001
                        q = None
                    if q is None or any(LQR.similar(q.text, v['text']) >= 0.95 for v in variants) or \
                            any(LQR.similar(q.text, p_['text']) >= 0.95 for p_ in paper):
                        continue
                    variants.append(dict(_lq_q_dump(q), topic=t))
                    got += 1
        rep['n_variants'] = len(variants)
        pts = 0
        kid = _lq_kid(dev.owner_id, m['name'])
        today0 = datetime.combine(get_local_now().date(), datetime.min.time())
        already = LqExam.query.filter(LqExam.owner_id == dev.owner_id, LqExam.member == m['name'], LqExam.unit_key == ex.unit_key,
                                      LqExam.status == 'completed', LqExam.points > 0, LqExam.finished_at >= today0).count()
        want = {'A': int(get_setting('lq_exam_points_a', '20') or 0), 'B': int(get_setting('lq_exam_points_b', '10') or 0)}.get(rep['level'], 0)
        if want and not already and not rep['auto']:
            pts = want
            _lq_points(kid, pts, 'exam', '单元测「%s」%s（%s 分）' % (ex.unit_title, rep['level'], rep['score']))
        rep['points'] = pts
        rep['points_why'] = '' if pts or not want else ('今天这个单元已经奖过了' if already else '切屏太多被自动交卷，这次不奖积分')
        ex.answers_json = json.dumps(ans, ensure_ascii=False)
        ex.score, ex.level, ex.points, ex.status = rep['score'], rep['level'], pts, 'completed'
        ex.report_json = json.dumps(dict(rep, variants=variants), ensure_ascii=False)
        ex.finished_at = get_local_now()
        _pet_defer(dev.owner_id, m['name'], 'exam', 'exam:%s' % ex.id, score=rep['score'])     # ★ 2026-10-23 单元测 → 大餐（≥90 分加进化石）
        _as = _lq_exam_assigns(dev.owner_id)                 # 家长布置的这单元：记上是哪次考的
        for a in _as:
            if a.get('member') == m['name'] and a.get('book') == ex.book_key and not a.get('eid') and a.get('title') == ex.unit_title:
                a['eid'], a['done_at'] = ex.id, get_local_now().strftime('%Y-%m-%d %H:%M')
        _lq_exam_assigns_save(dev.owner_id, _as)
        db.session.commit()
        return jsonify(ok=True, report=rep, variants=[_lq_exam_pub(v, i) for i, v in enumerate(variants)],
                       ledger=_lq_ledger(dev.owner_id, m['name']))
    if act == 'ex_vcheck':
        rep = json.loads(ex.report_json or '{}')
        vs = rep.get('variants') or []
        i = int(d.get('i') or 0)
        if not 0 <= i < len(vs):
            return _lq_api_err('没有这道题')
        v = vs[i]
        q = LQQ.Q(**{k: v.get(k) for k in ('subject', 'text', 'answer', 'options', 'explain', 'hint', 'ordered', 'speak') if v.get(k) is not None})
        ok = LQQ.check_answer(q, str(d.get('value') or ''))
        # ★ 2026-10-16 变式题结果接回来：第一次作答记进「做过的题」（知识点掌握度）和错题本（错了进本 / 对了算一次重练）
        if 'answered' not in v:
            try:
                _lq_done_add(dev.owner_id, m['name'], dict(v, unit_key=ex.unit_key), ok)
                _lq_wrong_add(dev.owner_id, m['name'], m.get('grade'), v, ok)
                v['answered'] = bool(ok)
                rep['variants'] = vs
                ex.report_json = json.dumps(rep, ensure_ascii=False)
                db.session.commit()
            except Exception as _e:                          # noqa: BLE001
                db.session.rollback()
                app.logger.info('[单元测] 变式题记录失败：%s', _e)
        return jsonify(ok=True, right=ok, answer=v['answer'], explain=v.get('explain') or '')
    return _lq_api_err('未知动作')


@app.route('/lockquiz/manual')
def lq_manual():
    """打卡学习助手中英双语用户手册与互动语音英语跟读页面。"""
    return render_template('lockquiz/manual.html', brand=(get_setting('brand_name', '知序 AI') or '知序 AI'))


@app.route('/lockquiz/exams', methods=['GET', 'POST'])
@login_required
def lq_exams():
    """家长看单元测：每个孩子每次考试的分数、评级、知识点掌握率、诊断语、错题；给孩子布置单元测（没学到的单元也能布置）。"""
    _lq_guard('view')
    if request.method == 'POST':
        _lq_guard('edit')
        rows = _lq_exam_assigns(current_user.id)
        if request.form.get('act') == 'assign':
            try:
                mem, bk, ui = request.form.get('member', ''), request.form.get('unit', '').rsplit('|', 1)[0], int(request.form.get('unit', '|-1').rsplit('|', 1)[1])
            except (ValueError, IndexError):
                mem, bk, ui = '', '', -1
            b = _lq_all_books().get(bk)
            if not mem or not b or not 0 <= ui < len(b.get('units') or []):
                flash('先选孩子和单元', 'danger')
            else:
                rows.append({'id': _lq_uuid.uuid4().hex[:10], 'member': mem, 'book': bk, 'ui': ui, 'title': b['units'][ui].get('title', ''),
                             'book_title': b.get('title', ''), 'due': (request.form.get('due') or '')[:10],
                             'created': get_local_now().strftime('%Y-%m-%d %H:%M')})
                _lq_exam_assigns_save(current_user.id, rows)
                flash('已布置：%s 考「%s」，孩子答题页「单元测」里置顶显示' % (mem, b['units'][ui].get('title', '')), 'success')
        elif request.form.get('act') == 'cancel':
            _x = next((a for a in rows if a.get('id') == request.form.get('aid')), None)
            if _x is not None and _x.get('auto'):              # 自动布置的被家长取消：记下来，以后不再自动出这个单元
                _sk = json.loads(get_setting('lq_exam_auto_skip:%d' % current_user.id, '') or '[]')
                _sk.append('%s|%s|%s' % (_x.get('member'), _x.get('book'), _x.get('ui')))
                set_setting('lq_exam_auto_skip:%d' % current_user.id, json.dumps(_sk[-300:], ensure_ascii=False))
            _lq_exam_assigns_save(current_user.id, [a for a in rows if a.get('id') != request.form.get('aid')])
            flash('已取消布置', 'success')
        elif request.form.get('act') == 'auto':
            set_setting('lq_exam_auto:%d' % current_user.id, '1' if request.form.get('on') == '1' else '0')
            if request.form.get('on') == '1':
                _n = _lq_exam_auto(current_user.id, force=True)
                flash('已开启「学完一个单元自动布置单元测」' + ('，刚布置了 %d 个' % _n if _n else '（目前没有刚学完、还没考的单元）'), 'success')
            else:
                flash('已关闭自动布置，单元测由你手动布置', 'success')
        elif request.form.get('act') == 'fix':                 # 家长批改动笔题：改对 / 改错 → 重算分数和评级（积分不追补）
            import lq_textbooks as _TBf
            ex = _lq_owned(LqExam, request.form.get('eid'))
            rep = json.loads(ex.report_json or '{}')
            i = request.form.get('i', type=int)
            res = rep.get('results') or []
            if i is not None and 0 <= i < len(res):
                res[i]['ok'] = request.form.get('ok') == '1'
                for w in rep.get('written') or []:
                    if w['i'] == i:
                        w['ok'], w['by'] = res[i]['ok'], 'parent'
                b = _lq_all_books().get(ex.book_key) or {}
                unit = next((u for u in b.get('units') or [] if u.get('title') == ex.unit_title), {})
                _tn = dict(_TBf.TOPIC_NAMES, **{'review:' + k_: '复习 · ' + v_ for k_, v_ in _TBf.TOPIC_NAMES.items()})
                new = LQR.exam_report(res, _tn, ex.unit_title, unit.get('page'), ex.total or 100)
                rep.update(new)
                rep['pending'] = sum(1 for w in rep.get('written') or [] if w.get('by') == 'pending')
                ex.report_json, ex.score, ex.level = json.dumps(rep, ensure_ascii=False), rep['score'], rep['level']
                db.session.commit()
                flash('已改判，重算为 %s 分（%s）' % (rep['score'], rep['level']), 'success')
            return redirect(url_for('lq_exams', id=ex.id))
        return redirect(url_for('lq_exams'))
    _members = {}
    for _dv in _lq_scope(LqDevice).filter_by(is_active=True).all():
        for _m in (_lq_cfg(_dv).get('members') or []):
            if _m.get('name') and _m['name'] not in _members:
                _members[_m['name']] = [(k_, b_) for k_, b_ in ((v.get('book'), _lq_all_books().get(v.get('book'))) for v in _lq_member_books(_m).values()) if b_]
    rows = _lq_scope(LqExam).filter_by(status='completed').order_by(LqExam.finished_at.desc()).limit(300).all()
    cur = _lq_owned(LqExam, request.args.get('id')) if request.args.get('id') else None
    return render_template('lockquiz/exams.html', rows=rows, cur=cur, rep=json.loads(cur.report_json or '{}') if cur else None,
                           names=LQR.LEVEL_NAMES, members=_members, assigns=list(reversed(_lq_exam_assigns(current_user.id)))[:50],
                           exam_auto=(get_setting('lq_exam_auto:%d' % current_user.id, '1') or '1') != '0',
                           photos=[url_for('lq_exam_photo', eid=cur.id, k=k_) for k_ in range(4)
                                   if os.path.exists(os.path.join(LQ_EXAM_PHOTO_DIR, '%s_%d.jpg' % (cur.id, k_)))] if cur else [])


@app.route('/lockquiz/exams/<eid>/photo/<int:k>')
@login_required
def lq_exam_photo(eid, k):
    """家长看孩子动笔题的照片（自家的才看得到）。"""
    from flask import send_file as _sfe
    _lq_guard('view')
    ex = _lq_owned(LqExam, eid)
    p_ = os.path.join(LQ_EXAM_PHOTO_DIR, '%s_%d.jpg' % (ex.id, k))
    if not os.path.exists(p_):
        abort(404)
    return _sfe(p_, mimetype='image/jpeg')


def _lq_web_next(st):
    """按成员设置出下一题（与电脑端同一引擎、同一进度口径）；约三成从错题本里出（错题重练）。"""
    import lq_questions as LQQ
    subj = st['subjects'][st['sub_i'] % len(st['subjects'])]
    st['sub_i'] += 1
    st['qno'] += 1
    # 今天作业的同类题（程序出题）优先，其次错题重练
    _td = [w for w in st.get('td') or [] if w.get('subject') in st['subjects']]
    if _td and _lq_rand.random() < LQR.RETRY_SHARE:
        w = _td[0]
        st['td'] = [x for x in st['td'] if x.get('key') != w['key']]
        q = LQQ.Q(w['subject'], w['text'], str(w['answer']), [], w.get('explain') or '', '只填数字')
        st['q'] = dict(_lq_q_dump(q), today=True)
        st['answered_cur'] = False
        return q
    _wb = [w for w in st.get('wb') or [] if w.get('subject') in st['subjects']]
    # ★ 2026-10-16 错题重练占比随到期错题量变：积得多就多练（0.4），只剩一两道就少插（0.15）
    _share = 0.4 if len(_wb) >= 10 else (0.15 if len(_wb) < 3 else LQR.RETRY_SHARE)
    if _wb and _lq_rand.random() < _share:
        w = _wb[0]
        st['wb'] = [x for x in st['wb'] if x.get('key') != w['key']]
        q = LQQ.Q(w['subject'], w['text'], str(w['answer']), list(w.get('options') or []), w.get('explain') or '',
                  w.get('hint') or '', bool(w.get('ordered', True)))
        st['q'] = dict(_lq_q_dump(q), retry=True, key=w['key'], wrong_times=int(w.get('wrong_times') or 0),
                       unit_key=w.get('unit_key') or '', lesson=w.get('lesson') or '')
        st['answered_cur'] = False
        return q
    with _LQ_ENGINE_LOCK:
        _lq_load_books()
        LQQ.PROGRESS, LQQ.PHONICS_ON, LQQ.BOOK_CFG = st['progress'], st['phonics'], st.get('books') or {}
        q = LQQ.make_one(st['grade'], subj, None, set(st['seen']))
        # ★ 2026-10-16 往薄弱知识点倾斜：多出两道候选，挑掌握度最低的知识点那道（没数据的知识点按 0.7 算）
        _mt = st.get('mastery') or {}
        if _mt:
            _best, _bm = q, _mt.get(getattr(q, 'topic', '') or '', 0.7)
            for _x in range(2):
                _c = LQQ.make_one(st['grade'], subj, None, set(st['seen']) | {_best.text})
                _cm = _mt.get(getattr(_c, 'topic', '') or '', 0.7)
                if _cm < _bm:
                    _best, _bm = _c, _cm
            q = _best
    st['seen'] = (st['seen'] + [q.text])[-300:]
    st['q'] = dict(_lq_q_dump(q), unit_key=getattr(q, 'unit_key', '') or '', topic=getattr(q, 'topic', '') or '')
    st['answered_cur'] = False
    return q


def _lq_lesson_public(key):
    import lq_phonics as LQP
    if key not in LQP.LESSONS:
        return None
    t, intro, sounds, exs = LQP.LESSONS[key]
    return {'key': key, 'title': t, 'intro': intro,
            'sounds': [[LQP.SOUND_BY_ID[x][1], LQP.SOUND_BY_ID[x][2]] for x in sounds if x in LQP.SOUND_BY_ID],
            'examples': [[w, LQP.show_word(p), cn] for w, p, cn in exs]}


@app.route('/lq/q/<token>')
def lq_web_quiz(token):
    dev = _lq_web_dev(token)
    if dev is None:
        return ('<meta name="viewport" content="width=device-width,initial-scale=1">'
                '<p style="font:18px sans-serif;padding:24px">这个答题链接已失效，请让爸爸妈妈在「家庭答题」里重新扫码。</p>', 404)
    # ★ 2026-09-27 现场：「网页版的版本号要显示电脑更新里的版本号，不是 CRM 的」
    _live_up = LqUpdate.query.filter_by(is_active=True).first()
    _lqver = (dev.client_version if dev.kind == 'pc' and dev.client_version else (_live_up.version if _live_up else '')) or ''
    _skw = get_setting('ui_skin:%d' % dev.owner_id, '') or get_setting('ui_skin', 'paper') or 'paper'   # ★ 2026-11-10 孩子端答题页跟着界面风格
    return render_template('lockquiz/webquiz.html', dev=dev, token=token, lq_ver=_lqver,
                           skin=_skw if _skw in ('paper', 'cat', 'dream', 'classic') else 'paper')


@app.route('/lq/q/<token>/manifest.webmanifest')
def lq_web_manifest(token):
    dev = _lq_web_dev(token)
    if dev is None:
        abort(404)
    return jsonify(name='答题 · %s' % dev.name, short_name='答题', display='standalone', background_color='#EAF2FC',
                   theme_color='#2F80ED', start_url=url_for('lq_web_quiz', token=token),
                   icons=[{'src': url_for('lq_web_icon', token=token), 'sizes': '180x180', 'type': 'image/png'}])


@app.route('/lq/q/<token>/icon.png')
def lq_web_icon(token):
    if _lq_web_dev(token) is None:
        abort(404)
    if 'png' not in _LQ_ICON:
        from PIL import Image, ImageDraw
        im = Image.new('RGB', (180, 180), '#2F80ED')
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((34, 40, 146, 140), radius=14, fill='#FFFFFF')
        d.line((58, 92, 82, 116, 124, 66), fill='#27AE60', width=14)                 # 一个大对勾
        _b = io.BytesIO()
        im.save(_b, 'PNG')
        _LQ_ICON['png'] = _b.getvalue()
    from flask import Response
    return Response(_LQ_ICON['png'], mimetype='image/png', headers={'Cache-Control': 'public, max-age=86400'})


@app.route('/lq/q/<token>/api', methods=['POST'])
def lq_web_api(token):
    """网页答题的全部动作：hello / start / answer / next / redeem。答案只在服务端比对。"""
    import lq_questions as LQQ
    dev = _lq_web_dev(token)
    if dev is None:
        return _lq_api_err('答题链接已失效', 404)
    d = request.get_json(silent=True) or {}
    act = d.get('act')
    cfg = _lq_cfg(dev)
    dev.last_seen, dev.last_ip = get_local_now(), request.headers.get('X-Forwarded-For', request.remote_addr)
    db.session.commit()
    members = cfg.get('members') or []
    if act == 'hello':
        _kids = {k.name: k.points or 0 for k in LqKid.query.filter_by(owner_id=dev.owner_id).all()}
        return jsonify(ok=True, device=dev.name,
                       members=[{'name': m['name'], 'grade': m['grade'], 'points': _kids.get(m['name'], 0)} for m in members],
                       prizes=[{'id': p.id, 'name': p.name, 'kind': p.kind, 'cost': p.cost or 0, 'stock': p.stock,
                                'minutes': p.minutes}
                               for p in LqPrize.query.filter_by(owner_id=dev.owner_id, is_active=True).order_by(LqPrize.cost).all()],
                       rule=LQR.describe_tiers(_lq_reward(dev.owner_id)[0].get('tiers')))
    if act in ('ck_tasks', 'ck_start', 'ck_finish', 'ck_status'):
        m = next((x for x in members if x.get('name') == d.get('member')), None)
        if m is None:
            return _lq_api_err('没有这个答题成员')
        today = get_local_now().strftime('%Y-%m-%d')
        if act == 'ck_tasks':
            # ★ 2026-10-20「打完卡需要自动去掉今天的任务，明天再发起新的任务」：每个任务取今天「最好的一次」（达标的优先、分高的优先；
            #   原来取最后一次 —— 打卡成功后又试一次没打成，就又变回「没打成」）；达标的 = 今天完成，页面从待办里拿掉；第二天自动重新出现
            done = {}
            for c in LqCheckin.query.filter_by(owner_id=dev.owner_id, member=m['name'], day=today).filter(LqCheckin.status != 'uploading').order_by(LqCheckin.id).all():
                cur = done.get(c.task_id)
                if cur is None or _lq_ck_rank(c) >= _lq_ck_rank(cur):
                    done[c.task_id] = c
            _lq_auto_tasks(dev.owner_id, m, today)                   # 2026-10-22 系统按课本出今天的打卡（幂等）
            tasks = LqTask.query.filter_by(owner_id=dev.owner_id, member=m['name'], is_active=True).order_by(LqTask.id).all()
            return jsonify(ok=True, tasks=[{'id': t.id, 'kind': t.kind, 'title': t.title, 'text': t.target_text or '', 'source': t.source or 'parent',
                                            'num': _pet_sport_target(dev.owner_id, m['name'], t.target_num or 0) if t.kind == 'sport' else (t.target_num or 0),
                                            'points': t.points or 0,
                                            'done': _lq_ck_public(done[t.id]) if t.id in done else None,
                                            'passed': t.id in done and _lq_ck_passed(done[t.id])} for t in tasks],
                           fun=_lq_ck_fun(dev.owner_id, m['name'], tasks, today))
        if act == 'ck_start':
            t = LqTask.query.get(int(d.get('task_id') or 0))
            if t is None or t.owner_id != dev.owner_id or t.member != m['name'] or not t.is_active:
                return _lq_api_err('没有这个打卡任务')
            ext = '.' + re.sub(r'[^a-z0-9]', '', str(d.get('ext') or 'mp4').lower())[:5]
            if ext not in ('.mp4', '.mov', '.webm', '.m4v', '.3gp'):
                return _lq_api_err('只收 mp4 / mov / webm 视频')
            os.makedirs(os.path.join(LQ_CK_DIR, str(dev.owner_id)), exist_ok=True)
            import uuid as _uck
            ck = LqCheckin(owner_id=dev.owner_id, member=m['name'], task_id=t.id, day=today, kind=t.kind, title=t.title,
                           video_path=os.path.join(LQ_CK_DIR, str(dev.owner_id), _uck.uuid4().hex + ext), size=0,
                           duration=max(0, min(7200, int(float(d.get('duration') or 0)))),
                           self_count=(int(d.get('self_count')) if str(d.get('self_count') or '').isdigit() else None),
                           status='uploading', base_url=_lq_public_base())
            db.session.add(ck)
            db.session.commit()
            return jsonify(ok=True, cid=ck.id, chunk=4 * 1024 * 1024)
        ck = LqCheckin.query.get(int(d.get('cid') or 0))
        if ck is None or ck.owner_id != dev.owner_id or ck.member != m['name']:
            return _lq_api_err('找不到这次打卡')
        if act == 'ck_finish':
            if ck.status != 'uploading' or not os.path.exists(ck.video_path + '.part') or not ck.size:
                return _lq_api_err('视频没传上来')
            os.replace(ck.video_path + '.part', ck.video_path)
            fr = []
            for b in (d.get('frames') or [])[:6]:
                try:
                    raw = __import__('base64').b64decode(str(b), validate=True)
                    if raw[:2] == b'\xff\xd8' and len(raw) < 600 * 1024:
                        fr.append(str(b))
                except (ValueError, TypeError):
                    _swallow()
            ck.frames_json, ck.status = json.dumps(fr), 'scoring'
            db.session.commit()
            if app.config.get('LQ_HW_SYNC'):
                _lq_ck_score(ck.id)
            else:
                import threading as _thc
                _thc.Thread(target=_lq_ck_score, args=(ck.id,), daemon=True).start()
            return jsonify(ok=True)
        _lq_fix_stuck(dev.owner_id)
        db.session.refresh(ck)
        return jsonify(ok=True, ck=_lq_ck_public(ck), ledger=_lq_ledger(dev.owner_id, m['name']))
    if act in ('wd_book', 'wd_follow', 'dict_today', 'dict_check', 'dict_ocr', 'dict_finish', 'dict_redo', 'dict_hint'):   # ★ v3.111 单词手册 + 每日听写
        m = next((x for x in members if x.get('name') == d.get('member')), None)
        if m is None:
            return _lq_api_err('没有这个答题成员')
        return _lq_dict_api(dev, token, cfg, m, act, d)
    if act in ('ex_units', 'ex_start', 'ex_cheat', 'ex_submit', 'ex_vcheck', 'ex_photo'):   # ★ 2026-09-29 单元测
        m = next((x for x in members if x.get('name') == d.get('member')), None)
        if m is None:
            return _lq_api_err('没有这个答题成员')
        return _lq_exam_api(dev, cfg, m, act, d)
    if act in ('sc_units', 'sc_start', 'sc_finish'):               # ★ 2026-09-28 同步课堂看课
        m = next((x for x in members if x.get('name') == d.get('member')), None)
        if m is None:
            return _lq_api_err('没有这个答题成员')
        return _lq_sync_api(dev, cfg, m, act, d)
    if act in ('rd_units', 'rd_start', 'rd_finish'):               # ★ 2026-09-28 课本跟读
        m = next((x for x in members if x.get('name') == d.get('member')), None)
        if m is None:
            return _lq_api_err('没有这个答题成员')
        return _lq_read_api(dev, token, cfg, m, act, d)
    if act == 'prog':                                       # ★ 2026-10-09 看课 / 跟读进度：返回再进来接着上次（只留今天的）
        m = next((x for x in members if x.get('name') == d.get('member')), None)
        if m is None:
            return _lq_api_err('没有这个答题成员')
        _pk9, _today9 = 'lq_prog_%d' % dev.owner_id, get_local_now().strftime('%Y-%m-%d')
        try:
            _st9 = json.loads(get_setting(_pk9, '') or '{}')
        except ValueError:
            _st9 = {}
        _st9 = {k: v for k, v in _st9.items() if isinstance(v, dict) and v.get('day') == _today9}
        _key9 = '%s|%s' % (m['name'], str(d.get('key') or '')[:80])
        if 'data' in d:
            _dv = d.get('data')
            _nv9 = {'day': _today9, 'data': _dv} if (isinstance(_dv, dict) and len(json.dumps(_dv)) < 500) else None

            def _put9(x):                                    # ★ 2026-10-23 两个孩子同时存进度：只改自己这一条（原子），不互相冲掉
                x = {k: v for k, v in x.items() if isinstance(v, dict) and v.get('day') == _today9}
                if _nv9:
                    x[_key9] = _nv9
                else:
                    x.pop(_key9, None)
                return x
            setting_json_update(_pk9, _put9)
            return jsonify(ok=True)
        return jsonify(ok=True, data=(_st9.get(_key9) or {}).get('data'))
    if act == 'mat_list':                                   # ★ 2026-10-07 作业资料：这个孩子能看的（给他的 + 给全家的、没过期）
        m = next((x for x in members if x.get('name') == d.get('member')), None)
        if m is None:
            return _lq_api_err('没有这个答题成员')
        mats = [x for x in LqMaterial.query.filter_by(owner_id=dev.owner_id, is_active=True).order_by(LqMaterial.id.desc()).limit(200).all()
                if _lq_mat_visible(x, m['name'])]
        return jsonify(ok=True, items=[_lq_mat_public(x, token) for x in mats])
    if act in ('hw_upload', 'hw_status', 'hw_list'):
        m = next((x for x in members if x.get('name') == d.get('member')), None)
        if m is None:
            return _lq_api_err('没有这个答题成员')
        if act == 'hw_upload':
            hw, _err = _lq_hw_submit(dev.owner_id, m['name'], d.get('subject'), d.get('images'))
            return jsonify(ok=hw is not None, error=_err, hid=hw.id if hw else None)
        if act == 'hw_status':
            _lq_fix_stuck(dev.owner_id)
            hw = LqHomework.query.get(int(d.get('hid') or 0))
            if hw is None or hw.owner_id != dev.owner_id or hw.member != m['name']:
                return _lq_api_err('找不到这份作业')
            return jsonify(ok=True, hw=_lq_hw_child(hw))
        _since = (get_local_now().date() - timedelta(days=62)).isoformat()   # 日历可往前翻几周
        rows = LqHomework.query.filter(LqHomework.owner_id == dev.owner_id, LqHomework.member == m['name'],
                                       LqHomework.day >= _since).order_by(LqHomework.id.desc()).all()
        _cal = _lq_cn_cal() or {'off': {}, 'work': {}}
        return jsonify(ok=True, days=sorted({r.day for r in rows}), today=get_local_now().strftime('%Y-%m-%d'),
                       recent=[_lq_hw_child(r) for r in rows[:10]],
                       cal={k: (['off', v] if k in _cal['off'] else ['work', v]) for k, v in list(_cal['off'].items()) + list(_cal['work'].items())})
    if act == 'start':
        m = next((x for x in members if x.get('name') == d.get('member')), None)
        if m is None:
            return _lq_api_err('没有这个答题成员，请让爸爸妈妈先在「家庭答题」里添加')
        LqWebSession.query.filter(LqWebSession.device_id == dev.id,
                                  LqWebSession.created_at < get_local_now() - timedelta(days=2)).delete()
        allowed = LQR.subjects_for(m['grade'])
        subs = [x for x in m.get('subjects') or [] if x in allowed] or allowed[:2]
        _lq_rand.shuffle(subs)
        st = {'grade': m['grade'], 'subjects': subs, 'need': int(m.get('count') or 10),
              'mode': cfg.get('pass_mode', 'all_correct'), 'rate': int(cfg.get('pass_rate', 80)),
              'progress': LQR.progress_value(m.get('progress') or 'auto', get_local_now().date()),
              'phonics': bool(cfg.get('phonics_on', True)), 'lesson_on_wrong': bool(cfg.get('lesson_on_wrong', True)),
              'books': _lq_member_books(m),            # ★ 2026-09-28 含地区默认课本
              'wb': _lq_wrong_due(dev.owner_id, m['name']), 'bs': {}, 'td': _lq_today_pool(dev.owner_id, m['name']),
              'mastery': _lq_topic_mastery(dev.owner_id, m['name']),
              'correct': 0, 'wrong': 0, 'answered': 0, 'total_correct': 0, 'total_wrong': 0,
              'qno': 0, 'sub_i': 0, 'seen': [], 'wrongs': [], 'q': None, 'answered_cur': False}
        q = _lq_web_next(st)
        ws = LqWebSession(id=_lq_uuid.uuid4().hex, device_id=dev.id, member=m['name'],
                          state_json=json.dumps(st, ensure_ascii=False), finished=False)
        db.session.add(ws)
        db.session.commit()
        return jsonify(ok=True, sid=ws.id, need=st['need'], mode=st['mode'], q=_lq_web_pub(q, st, cfg),
                       qsecs=int(cfg.get('question_seconds', 60) or 0),       # ★ 2026-09-29 每题限时（与电脑端同一设置）
                       auto_read=(cfg.get('auto_read', 'auto') == 'on' or (cfg.get('auto_read', 'auto') == 'auto' and m['grade'] in LQR.GRADES[:5])),
                       voice=bool(cfg.get('voice_answer', True)) and _lq_asr_cfg(False) is not None, ask=bool(cfg.get('ask_teacher', True)), asr=_lq_asr_cfg(False) is not None,
                       progress=[0, st['need']])
    ws = LqWebSession.query.get(str(d.get('sid') or ''))
    if ws is None or ws.device_id != dev.id or ws.finished:
        if act == 'redeem':
            ws = None
        else:
            return _lq_api_err('这一轮已经结束或过期，请重新开始')
    if act == 'redeem':
        kid = _lq_kid(dev.owner_id, d.get('member'), create=False)
        _pz = LqPrize.query.get(int(d.get('prize_id') or 0))
        if kid is None:
            return _lq_api_err('还没有积分')
        _ok, _msg = _lq_redeem_create(dev.owner_id, kid, _pz, 'pad', client_ref='pad-' + _lq_uuid.uuid4().hex[:16])
        db.session.commit()
        return jsonify(ok=_ok, msg=_msg, points=kid.points or 0)
    st = json.loads(ws.state_json)
    qd = st['q']
    if act == 'help':
        # 讲解弹窗：答题前讲同类例题；答完讲这道题；上传的讲解视频排第一（与电脑端同一份讲解数据）
        q = LQQ.Q(**{k: qd[k] for k in ('subject', 'text', 'answer', 'options', 'explain', 'hint', 'ordered', 'speak', 'lesson')})
        before = not st['answered_cur']
        plans = LQQ.explain_plans(q, before=before)
        _vd = None if before else _lq_video_for(dev.owner_id, qd)
        if _vd:
            plans = [{'title': '讲解视频：%s' % _vd.title, 'video': url_for('lq_web_video', token=token, vid=_vd.id)}] + plans
        for p in plans:
            for stp in p.get('steps') or []:
                stp['speech'] = LQQ.speech_plain(stp.get('say') or '')
        return jsonify(ok=True, plans=plans)
    if act == 'ask':                                         # ★ 2.79「🤔 问老师」（和电脑端同一个 AI 老师）
        aud = str(d.get('audio') or '')
        ask, heard = str(d.get('ask') or ''), ''
        if not ask and aud:
            if len(aud) > 3 * 1024 * 1024:
                return _lq_api_err('说得太长啦，短一点再说一次')
            mime = aud[5:aud.index(';')] if aud.startswith('data:') and ';' in aud[:60] else 'audio/webm'
            heard = _lq_asr_short(aud.split(',', 1)[-1], mime) or ''
            if not heard:
                return _lq_api_err('没听清，再说一次，或者打字问')
            ask = heard
        okk, txt = _lq_ask_teacher(dev.id, st.get('grade') or '', qd, st.get('last_val', '') if st['answered_cur'] else '', ask)
        return jsonify(ok=True, ai=okk, text=txt, heard=heard, speech=LQQ.speech_plain(txt))
    if act == 'voice':                                       # ★ 2.79「🎤 说答案」：录音 → 文字 → 能交的答案（孩子确认后再交）
        aud = str(d.get('audio') or '')
        if not aud or len(aud) > 3 * 1024 * 1024:
            return _lq_api_err('没录到声音')
        if _lq_asr_cfg(False) is None:
            return jsonify(ok=False, nokey=True, error='还没配语音识别（通义 Key），先用键盘答')
        mime = aud[5:aud.index(';')] if aud.startswith('data:') and ';' in aud[:60] else 'audio/webm'
        heard = _lq_asr_short(aud.split(',', 1)[-1], mime)
        if not heard:
            return _lq_api_err('没听清，大声一点再说一次')
        q = LQQ.Q(**{k: qd[k] for k in ('subject', 'text', 'answer', 'options', 'explain', 'hint', 'ordered', 'speak', 'lesson')})
        val, why = LQQ.voice_answer(q, heard)
        return jsonify(ok=True, heard=heard, value=val, msg=why)
    if act == 'answer':
        if st['answered_cur']:
            return _lq_api_err('这题已经答过了')
        val = str(d.get('value') or '').strip()
        if not val:
            return _lq_api_err('还没填答案')
        st['last_val'] = val[:80]
        q = LQQ.Q(**{k: qd[k] for k in ('subject', 'text', 'answer', 'options', 'explain', 'hint', 'ordered', 'speak', 'lesson')})
        ok = LQQ.check_answer(q, val)
        st['answered_cur'] = True
        st['answered'] += 1
        _bs = st.setdefault('bs', {}).setdefault(q.subject, [0, 0])
        _bs[0 if ok else 1] += 1
        # 错题本：重练的题记连对/再错；新题答错进本（预习题不进）
        _lq_done_add(dev.owner_id, ws.member, qd, ok)        # ★ 2026-09-29 单元测要用「做过的题」
        if qd.get('retry'):
            _lq_wrong_add(dev.owner_id, ws.member, st['grade'], qd, ok, retry_key=qd.get('key'))
        elif not ok and not qd.get('preview'):
            _lq_wrong_add(dev.owner_id, ws.member, st['grade'], qd, False)
        if ok:
            st['correct'] += 1
            st['total_correct'] += 1
        elif qd.get('preview'):
            st['answered'] -= 1                      # 预习题答错不扣分：不算错题、不占作答数（与电脑端一致）
        else:
            st['wrong'] += 1
            st['total_wrong'] += 1
            st['wrongs'] = (st['wrongs'] + [{'subject': q.subject, 'q': q.text, 'answer': q.answer, 'user': val}])[-50:]
        if st['mode'] == 'all_correct':
            done = st['correct'] >= st['need']
            prog = [st['correct'], st['need']]
        else:
            done = st['answered'] >= st['need']
            prog = [st['answered'], st['need']]
        ws.state_json, ws.updated_at = json.dumps(st, ensure_ascii=False), get_local_now()
        db.session.commit()
        _exp = q.explain if (q.explain and q.explain != '正确答案是 %s' % q.answer) else ''
        _vd = _lq_video_for(dev.owner_id, qd) if not ok else None
        _has_help = (not ok) and bool(_vd or LQQ.explain_plans(q))
        return jsonify(ok=True, right=ok, answer=q.answer, explain=_exp, done=done, progress=prog,
                       preview=bool(qd.get('preview')), has_help=_has_help,
                       video=({'url': url_for('lq_web_video', token=token, vid=_vd.id), 'title': _vd.title} if _vd else None),
                       explain_speech=LQQ.speech_plain('正确答案是%s。%s' % (q.answer, _exp)),
                       lesson=(_lq_lesson_public(q.lesson) if (not ok and q.lesson and st['lesson_on_wrong']) else None))
    if act == 'next':
        if not st['answered_cur']:
            return _lq_api_err('先答完这一题')
        need_more = (st['correct'] < st['need']) if st['mode'] == 'all_correct' else (st['answered'] < st['need'])
        if need_more:
            q = _lq_web_next(st)
            ws.state_json = json.dumps(st, ensure_ascii=False)
            db.session.commit()
            return jsonify(ok=True, q=_lq_web_pub(q, st, cfg))
        if st['mode'] == 'rate' and st['correct'] * 100 < st['rate'] * st['need']:
            _pct = st['correct'] * 100 // st['need']
            st.update(correct=0, wrong=0, answered=0)
            q = _lq_web_next(st)
            ws.state_json = json.dumps(st, ensure_ascii=False)
            db.session.commit()
            return jsonify(ok=True, round_failed=True, msg='这一轮答对 %d%%，要达到 %d%%，再来一轮！' % (_pct, st['rate']),
                           q=_lq_web_pub(q, st, cfg))
        # 答完：像电脑端一样入库、算分、发奖、提醒家长（去 iPhone 上批准屏幕使用时间）
        rec = LqRecord(owner_id=dev.owner_id, device_id=dev.id, rec_time=get_local_now().strftime('%Y-%m-%dT%H:%M:%S'),
                       win_user='网页', member=ws.member, grade=st['grade'], reason='iPad/手机答题', result='通过',
                       correct=st['total_correct'], wrong=st['total_wrong'],
                       wrongs_json=json.dumps(st['wrongs'], ensure_ascii=False), face_mode='off', face_verdict='off',
                       subj_json=json.dumps(st.get('bs') or {}, ensure_ascii=False))
        db.session.add(rec)
        db.session.flush()
        _lq_award(rec, 'pass')
        ws.finished = True
        kid = _lq_kid(dev.owner_id, ws.member, create=False)
        _lq_remind(dev.owner_id, '📱 %s 在「%s」上答完了：%s 分' % (ws.member, dev.name, rec.score),
                   '%s。要给 iPad 开放时间：在你的 iPhone「设置 → 屏幕使用时间」里批准孩子的「请求更多时间」。'
                   % (rec.reward_note or ''))
        db.session.commit()
        return jsonify(ok=True, finished=True, score=rec.score, note=rec.reward_note or '',
                       points=(kid.points if kid else 0), correct=st['total_correct'], wrong=st['total_wrong'])
    return _lq_api_err('不认识的动作')


# ─────────────── 家庭答题 · 课本截图 / PDF → AI 生成教材目录（2026-09-27） ───────────────
# 现场：「两种方案都做吧」—— ① 在国家中小学智慧教育平台登录看书，截目录页 + 生字表 / 单词表几页上传；② 上传自己保存的整本 PDF。
# AI 读完先出「草稿」给家长预览，确认才导入（与 CSV 导入同一格式）。PDF 只放私有目录，只有「全局设置」权限的人能看。
LQ_BOOK_DIR = os.path.join(LQ_MEDIA_DIR, 'textbooks')
LQ_BOOK_DRAFTS = os.path.join(LQ_MEDIA_DIR, 'bookdrafts')


def _lq_img_b64(raw, maxside=1600):
    """图片 → 缩到长边 1600 的 JPEG base64（截图 / PDF 页图都走这里，省流量、省 AI 费用）。"""
    import base64 as _b64b
    from PIL import Image
    im = Image.open(io.BytesIO(raw)).convert('RGB')
    im.thumbnail((maxside, maxside))
    buf = io.BytesIO()
    im.save(buf, 'JPEG', quality=85)
    return _b64b.b64encode(buf.getvalue()).decode('ascii')


def _lq_pdf_pages(path, head=8, tail=16):
    """整本 PDF 只取前 8 页（封面、目录）和后 16 页（写字表、词语表、单词表）：有文字层就取文字，扫描版就取页图。"""
    import pypdf
    r = pypdf.PdfReader(path)
    n = len(r.pages)
    texts, imgs = [], []
    for i in sorted(set(list(range(min(head, n))) + list(range(max(0, n - tail), n)))):
        pg = r.pages[i]
        try:
            t = (pg.extract_text() or '').strip()
        except Exception:                                   # noqa: BLE001
            t = ''
        if len(t) >= 60:
            texts.append('【PDF 第 %d 页】\n%s' % (i + 1, t[:3000]))
            continue
        try:
            ims = sorted(pg.images, key=lambda x: len(x.data), reverse=True)
            if ims:
                imgs.append(_lq_img_b64(ims[0].data))
        except Exception:                                   # noqa: BLE001
            _swallow()
    return n, texts, imgs


def _lq_book_ai_call(images, texts):
    """分批让看图 AI 读（每批最多 5 张图 / 约 1.2 万字文字）。返回 (各批 JSON, 错误列表)。回归里会替换。"""
    import lq_textbooks as _TB
    cfg = _lq_hw_cfg()
    if cfg is None:
        return [], ['还没配置看图的 AI：家庭答题 → 全局设置 → AI 改作业（阿里百炼 / 通义）']
    prompt = LQR.book_ai_prompt(_TB.TOPIC_NAMES)
    batches, cur, size = [], [], 0
    for t in texts:
        if cur and size + len(t) > 12000:
            batches.append((cur, []))
            cur, size = [], 0
        cur.append(t)
        size += len(t)
    if cur:
        batches.append((cur, []))
    for i in range(0, len(images), 5):
        batches.append(([], images[i:i + 5]))
    parts, errs = [], []
    for tb, ib in batches[:12]:
        content = [{'type': 'text', 'text': prompt + ('\n\n' + '\n\n'.join(tb) if tb else '')}] + \
                  [{'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + b}} for b in ib]
        ok, text, _r, _a = _lq_ai_call([{'role': 'user', 'content': content}], 6000, cfg, 180, 'read_toc')
        d = LQR.parse_ai_json(text) if ok else None
        if isinstance(d, dict):
            parts.append(d)
        else:
            errs.append((text if not ok else 'AI 这一批没读出来')[:200])
    return parts, errs


def _lq_draft_path(did):
    return os.path.join(LQ_BOOK_DRAFTS, re.sub(r'[^0-9a-f]', '', did or '')[:32] + '.json')


def _lq_draft_load(did):
    try:
        with open(_lq_draft_path(did), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _lq_draft_save(d):
    os.makedirs(LQ_BOOK_DRAFTS, exist_ok=True)
    tmp = _lq_draft_path(d['id']) + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(tmp, _lq_draft_path(d['id']))


def _lq_book_job(did, images, texts, pdf_path=None):
    """后台：（PDF 先取前后几页）→ AI 分批读 → 合并 → 生成课本草稿。"""
    import lq_textbooks as _TB
    with app.app_context():
        d = _lq_draft_load(did) or {'id': did}
        try:
            if pdf_path:
                try:
                    n, texts, images = _lq_pdf_pages(pdf_path)
                    d['pdf_pages'] = n
                except ImportError:
                    raise RuntimeError('服务器还没装读 PDF 的组件（pypdf）：重新发版一次就有了')
            parts, errs = _lq_book_ai_call(images, texts)
            book, notes = LQR.build_book_from_ai(LQR.merge_ai_parts(parts), set(_TB.TOPIC_NAMES))
            d.update(status='done' if book else 'failed', book=book, notes=(notes + errs)[:8])
        except Exception as e:                              # noqa: BLE001
            d.update(status='failed', notes=['读课本出错：%s' % str(e)[:200]])
        _lq_draft_save(d)


def _lq_start_book_job(owner_id, source, images=None, texts=None, pdf_path=None):
    import uuid as _ubk
    d = {'id': _ubk.uuid4().hex, 'owner': owner_id, 'status': 'running', 'source': source,
         'created': get_local_now().strftime('%Y-%m-%d %H:%M'), 'pdf': os.path.basename(pdf_path) if pdf_path else ''}
    _lq_draft_save(d)
    if app.config.get('LQ_HW_SYNC'):
        _lq_book_job(d['id'], images or [], texts or [], pdf_path)
    else:
        import threading as _thbk
        _thbk.Thread(target=_lq_book_job, args=(d['id'], images or [], texts or [], pdf_path), daemon=True).start()
    return d['id']


def _lq_drafts(owner_id):
    """这个人的课本草稿（最近 10 个）；超过 7 天的清掉。"""
    import glob as _gbk
    out = []
    for p in _gbk.glob(os.path.join(LQ_BOOK_DRAFTS, '*.json')):
        try:
            if time.time() - os.path.getmtime(p) > 7 * 86400:
                os.remove(p)
                continue
            with open(p, encoding='utf-8') as f:
                d = json.load(f)
        except (OSError, ValueError):
            continue
        if d.get('owner') == owner_id:
            out.append(d)
    return sorted(out, key=lambda x: x.get('created', ''), reverse=True)[:10]


def _lq_pdf_lib(owner_id):
    import glob as _gbk2
    d = os.path.join(LQ_BOOK_DIR, str(owner_id))
    out = []
    for p in sorted(_gbk2.glob(os.path.join(d, '*.json')), reverse=True):
        try:
            with open(p, encoding='utf-8') as f:
                out.append(json.load(f))
        except (OSError, ValueError):
            continue
    return sorted(out, key=lambda m: m.get('uploaded') or '', reverse=True)      # 新存的在前（原来按随机文件名排）


# ─────────────── 家庭答题 · 整本课本按单元读正文 → 单元题目 + 课本跟读课（2026-09-28） ───────────────
# 现场：「都已经下载了教材，为什么还需要 AI 自动生成教材目录？能不能直接使用下载的教材直接出题目，出教材视频」
#       →「教材视频做成课本页 + 朗读配音 —— 可以，全部一起做」。
# 目录（单元 + 起始页）仍是出题引擎的骨架（学到第几页 → 哪些单元），这一步省不掉；这里在目录之上按单元把正文页读一遍：
#   · AI 出选择 / 判断题（每题带课本页码 + 原文依据），家长逐题勾选审核后才进题库；数学不让 AI 出题；
#   · 同一次读出跟读句子 → 孩子答题页「课本跟读」：课本页图 + 朗读 + 逐句高亮 + 停顿跟读，读完小测发积分。
# 附加内容按「书键 + 单元标题」存在 lq_media/bookextra/<书键>.json，出题时由 _lq_load_books 合进课本（内置课本也能加），
# 不改内置课本文件（那份与电脑端同步），也不改导入课本的 data_json（重导目录不会把审过的题冲掉）。
LQ_BOOK_EXTRA_DIR = os.path.join(LQ_MEDIA_DIR, 'bookextra')
LQ_UNIT_DRAFTS = os.path.join(LQ_MEDIA_DIR, 'unitdrafts')
LQ_PAGE_CACHE = os.path.join(LQ_MEDIA_DIR, 'pagecache')
LQ_READ_SESS = os.path.join(LQ_MEDIA_DIR, 'readsess')


def _lq_safe_key(k):
    return re.sub(r'[^A-Za-z0-9_\-]', '', str(k or ''))[:60]


def _lq_book_extra_load(key):
    try:
        with open(os.path.join(LQ_BOOK_EXTRA_DIR, _lq_safe_key(key) + '.json'), encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _lq_book_extra_save(key, data):
    os.makedirs(LQ_BOOK_EXTRA_DIR, exist_ok=True)
    p = os.path.join(LQ_BOOK_EXTRA_DIR, _lq_safe_key(key) + '.json')
    if not data:
        try:
            os.remove(p)
        except OSError:
            _swallow()
        return
    with open(p + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(p + '.tmp', p)


def _lq_book_extras():
    """所有书的附加内容 {书键: {单元标题: {items, read}}}。"""
    import glob as _gbx
    out = {}
    for p in _gbx.glob(os.path.join(LQ_BOOK_EXTRA_DIR, '*.json')):
        k = os.path.basename(p)[:-5]
        x = _lq_book_extra_load(k)
        if x:
            out[k] = x
    return out


def _lq_pdf_meta(owner_id, fid):
    """课本库里的一本 PDF：(meta, pdf 路径)；不存在返回 (None, None)。只认这个人自己的目录。"""
    fid = re.sub(r'[^0-9a-f]', '', str(fid or ''))[:32]
    d = os.path.join(LQ_BOOK_DIR, str(owner_id))
    pdf = os.path.join(d, fid + '.pdf')
    if not fid or not os.path.exists(pdf):
        return None, None
    try:
        with open(os.path.join(d, fid + '.json'), encoding='utf-8') as f:
            meta = json.load(f)
    except (OSError, ValueError):
        meta = {'id': fid, 'name': '课本.pdf'}
    meta['id'] = fid
    return meta, pdf


def _lq_pdf_meta_save(owner_id, meta):
    d = os.path.join(LQ_BOOK_DIR, str(owner_id))
    p = os.path.join(d, meta['id'] + '.json')
    with open(p + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False)
    os.replace(p + '.tmp', p)


def _lq_pdf_count(pdf_path):
    import pypdf
    return len(pypdf.PdfReader(pdf_path).pages)


def _lq_pdf_texts(pdf_path):
    """{PDF 页序(从1): 文字层}（扫描版每页都是空串）。"""
    import pypdf
    out = {}
    for i, pg in enumerate(pypdf.PdfReader(pdf_path).pages):
        try:
            out[i + 1] = (pg.extract_text() or '').strip()
        except Exception:                                   # noqa: BLE001
            out[i + 1] = ''
    return out


def _lq_pdf_render(pdf_path, fid, n, dpi=110):
    """PDF 第 n 页 → JPEG 字节（缓存）。优先 pdftoppm（镜像里已装 poppler-utils，文字版 / 扫描版都能出图）；
    没有就取这一页最大的嵌入图（扫描版课本每页就是一张图）。出不了图返回 None。"""
    import subprocess as _spr
    cdir = os.path.join(LQ_PAGE_CACHE, re.sub(r'[^0-9a-f]', '', fid)[:32])
    cp = os.path.join(cdir, '%d_%d.jpg' % (int(n), int(dpi)))
    if os.path.exists(cp):
        with open(cp, 'rb') as f:
            return f.read()
    os.makedirs(cdir, exist_ok=True)
    raw = None
    try:
        pre = cp[:-4] + '_tmp'
        _spr.run(['pdftoppm', '-f', str(int(n)), '-l', str(int(n)), '-r', str(int(dpi)), '-jpeg', '-jpegopt', 'quality=82',
                  '-singlefile', pdf_path, pre], check=True, timeout=60, capture_output=True)
        with open(pre + '.jpg', 'rb') as f:
            raw = f.read()
        os.remove(pre + '.jpg')
    except (OSError, _spr.SubprocessError):
        try:
            import pypdf
            from PIL import Image
            ims = sorted(pypdf.PdfReader(pdf_path).pages[int(n) - 1].images, key=lambda x: len(x.data), reverse=True)
            if ims:
                im = Image.open(io.BytesIO(ims[0].data)).convert('RGB')
                im.thumbnail((1400, 1400))
                buf = io.BytesIO()
                im.save(buf, 'JPEG', quality=82)
                raw = buf.getvalue()
        except Exception:                                   # noqa: BLE001
            raw = None
    if raw:
        with open(cp, 'wb') as f:
            f.write(raw)
    return raw


def _lq_all_books():
    import lq_textbooks as _TB
    _lq_load_books()
    return _TB.all_books()


def _lq_pdf_book_key(owner_id, meta):
    """这本 PDF 对应哪本课本（书键）：家长选过的 > AI 目录草稿导入的那本 > 书名同名的导入课本 > 科目 / 年级 / 上下册唯一对上的内置课本。"""
    import lq_textbooks as _TB
    books = _lq_all_books()
    if meta.get('book_key') in books:
        return meta['book_key']
    titles = []
    dr = _lq_draft_load(meta.get('draft') or '') if meta.get('draft') else None
    if (dr or {}).get('book'):
        titles.append(dr['book'].get('title'))
    name = re.sub(r'\.pdf$', '', meta.get('name') or '')
    titles.append(name)
    for t in titles:
        b = LqBook.query.filter(LqBook.title == t, LqBook.is_active.is_(True)).first() if t else None
        if b is not None:
            return 'c%d' % b.id
    hits = [k for k, b in _TB.BOOKS.items() if b.get('subject') and b['subject'] in name and b.get('grade') and b['grade'] in name
            and ('%s册' % b.get('term', '上')) in name]
    return hits[0] if len(hits) == 1 else ''


def _lq_unit_ai_call(prompt, text, images):
    """读一批正文页。返回 (JSON dict 或 None, 错误说明)。回归里会替换。"""
    cfg = _lq_hw_cfg()
    if cfg is None:
        return None, '还没配置看图的 AI：家庭答题 → 全局设置 → AI 改作业（阿里百炼 / 通义）'
    content = [{'type': 'text', 'text': prompt + ('\n\n' + text if text else '')}] + \
              [{'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + b}} for b in images]
    ok, out, _r, _a = _lq_ai_call([{'role': 'user', 'content': content}], 6000, cfg, 180, 'read_unit')
    d = LQR.parse_ai_json(out) if ok else None
    return (d, '') if isinstance(d, dict) else (None, (out if not ok else 'AI 这一批没读出来')[:200])


def _lq_udraft_path(did):
    return os.path.join(LQ_UNIT_DRAFTS, re.sub(r'[^0-9a-f]', '', did or '')[:32] + '.json')


def _lq_udraft_load(did):
    try:
        with open(_lq_udraft_path(did), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _lq_udraft_save(d):
    os.makedirs(LQ_UNIT_DRAFTS, exist_ok=True)
    with open(_lq_udraft_path(d['id']) + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(_lq_udraft_path(d['id']) + '.tmp', _lq_udraft_path(d['id']))


def _lq_udraft_for(owner_id, fid):
    """这本 PDF 最近一份按单元读的草稿（超过 14 天的清掉）。"""
    import glob as _gbu
    best = None
    for p in _gbu.glob(os.path.join(LQ_UNIT_DRAFTS, '*.json')):
        try:
            if time.time() - os.path.getmtime(p) > 14 * 86400:
                os.remove(p)
                continue
            with open(p, encoding='utf-8') as f:
                d = json.load(f)
        except (OSError, ValueError):
            continue
        if d.get('owner') == owner_id and d.get('fid') == fid and (best is None or d.get('created', '') > best.get('created', '')):
            best = d
    if best and best.get('status') == 'running' and time.time() - float(best.get('beat') or 0) > 900:
        best.update(status='failed', notes=(best.get('notes') or []) + ['读到一半中断了（服务器重启？），再点一次「开始读」'])
        _lq_udraft_save(best)
    return best


_LQ_UNIT_MAX_CALLS = 40            # 一本书最多调 40 次 AI（语文三上约 25 次），防止页码设错时一口气读几百页


def _lq_unit_job(did):
    """后台：定页码偏移 → 按单元分批（每批 ≤ 5 页）读正文 → 题目 + 跟读句子 → 草稿（每读完一个单元存一次，页面能看进度）。"""
    import base64 as _b64u
    with app.app_context():
        d = _lq_udraft_load(did)
        if d is None:
            return
        notes = []
        try:
            meta, pdf = _lq_pdf_meta(d['owner'], d['fid'])
            book = _lq_all_books().get(d['book_key'])
            if meta is None or not book:
                raise RuntimeError('课本 PDF 或对应的课本目录不存在了')
            texts = _lq_pdf_texts(pdf)
            n = len(texts)
            off = meta.get('offset') if isinstance(meta.get('offset'), int) else LQR.detect_offset(texts)
            if off is None:                              # 扫描版：挑 3 页让 AI 报页码
                probe = [max(1, n * k // 10) for k in (3, 5, 7)]
                imgs = [_b64u.b64encode(x).decode('ascii') for x in (_lq_pdf_render(pdf, d['fid'], p, 90) for p in probe) if x]
                jd, _e = _lq_unit_ai_call('这几张是课本内页，按顺序写出每张图上印的页码（看不到写 0）。只输出 JSON：{"pages": [页码]}', '', imgs)
                off = LQR.offset_from_ai_pages(probe, (jd or {}).get('pages'))
            if off is None:
                raise RuntimeError('认不出课本页码和 PDF 页的对应关系：在「📖 阅读」里设好「课本第 1 页在 PDF 第几页」并保存，再点一次「开始读」')
            if not isinstance(meta.get('offset'), int):
                meta.update(offset=off, offset_src='auto')
                _lq_pdf_meta_save(d['owner'], meta)
            ranges = LQR.unit_page_ranges(book.get('units'), n, off)
            d.update(offset=off, pdf_pages=n, units=[{'title': r['title'], 'page': r['page'], 'pdf': r['pdf'], 'items': [], 'read': []}
                                                     for r in ranges])
            calls = 0
            for ui, r in enumerate(ranges):
                for i in range(0, len(r['pdf']), 5):
                    if calls >= _LQ_UNIT_MAX_CALLS:
                        notes.append('读到上限（%d 次 AI 调用）就停了，后面的单元没读' % _LQ_UNIT_MAX_CALLS)
                        break
                    if _lq_udraft_load(did) is None:     # 家长中途放弃
                        return
                    batch = r['pdf'][i:i + 5]
                    printed = [p - off for p in batch]
                    if all(len(texts.get(p, '')) >= 60 for p in batch):
                        txt, imgs = '\n\n'.join('【课本第 %d 页】\n%s' % (p - off, texts[p][:3000]) for p in batch), []
                        desc = '课本第 %d～%d 页的文字' % (printed[0], printed[-1])
                    else:
                        txt = ''
                        imgs = [_b64u.b64encode(x).decode('ascii') for x in (_lq_pdf_render(pdf, d['fid'], p, 120) for p in batch) if x]
                        desc = '课本第 %d～%d 页，共 %d 张图' % (printed[0], printed[-1], len(imgs))
                        if not imgs:
                            notes.append('「%s」第 %d～%d 页出不了图，跳过' % (r['title'], printed[0], printed[-1]))
                            continue
                    jd, e = _lq_unit_ai_call(LQR.unit_ai_prompt(book['subject'], book['grade'], r['title'], desc,
                                                                5 if len(batch) >= 3 else 3), txt, imgs)
                    calls += 1
                    if jd is None:
                        notes.append('「%s」第 %d～%d 页没读出来：%s' % (r['title'], printed[0], printed[-1], e))
                        continue
                    its, rds, _pg = LQR.clean_unit_ai(jd, book['subject'], printed)
                    u = d['units'][ui]
                    have = {x['t'] for x in u['items']}
                    u['items'] += [x for x in its if x['t'] not in have]
                    hs = {x['s'] for x in u['read']}
                    u['read'] += [x for x in rds if x['s'] not in hs]
                d.update(progress='%d / %d 个单元' % (ui + 1, len(ranges)), beat=time.time(), calls=calls)
                _lq_udraft_save(d)
            d.update(status='done', notes=notes[:10], beat=time.time())
        except Exception as e:                              # noqa: BLE001
            d.update(status='failed', notes=(notes + ['读课本出错：%s' % str(e)[:200]])[:10])
        if _lq_udraft_load(did) is not None:
            _lq_udraft_save(d)


def _lq_start_unit_job(owner_id, fid, book_key):
    import uuid as _uuj
    d = {'id': _uuj.uuid4().hex, 'owner': owner_id, 'fid': fid, 'book_key': book_key, 'status': 'running',
         'created': get_local_now().strftime('%Y-%m-%d %H:%M'), 'progress': '准备中', 'beat': time.time(), 'units': []}
    _lq_udraft_save(d)
    if app.config.get('LQ_HW_SYNC'):
        _lq_unit_job(d['id'])
    else:
        import threading as _thuj
        _thuj.Thread(target=_lq_unit_job, args=(d['id'],), daemon=True).start()
    return d['id']


@app.route('/lockquiz/textbook/<fid>/units', methods=['GET', 'POST'])
@login_required
def lq_textbook_units(fid):
    """整本课本按单元读正文：选对应课本 → 开始读 → 逐题勾选审核 → 导入（题目进单元题库、跟读句子给「课本跟读」用）。"""
    _lq_guard('global_cfg')
    meta, pdf = _lq_pdf_meta(current_user.id, fid)
    if meta is None:
        abort(404)
    fid = meta['id']
    books = _lq_all_books()
    if request.method == 'POST':
        act = request.form.get('act')
        d = _lq_udraft_for(current_user.id, fid)
        if act == 'link':
            k = request.form.get('book_key') or ''
            if k in books:
                meta['book_key'] = k
                _lq_pdf_meta_save(current_user.id, meta)
                flash('已把这本 PDF 对应到「%s」' % books[k]['title'], 'success')
        elif act == 'offset':
            meta['offset'] = max(-5, min(200, (request.form.get('first', type=int) or 1) - 1))
            meta['offset_src'] = 'parent'
            _lq_pdf_meta_save(current_user.id, meta)
            flash('已保存：课本第 1 页 = PDF 第 %d 页' % (meta['offset'] + 1), 'success')
        elif act == 'start':
            k = _lq_pdf_book_key(current_user.id, meta)
            if not k:
                flash('先选这本 PDF 对应哪本课本（没有的话先在「教材目录」页用 AI 生成目录并确认导入）', 'danger')
            elif _lq_hw_cfg() is None:
                flash('还没配置看图的 AI：家庭答题 → 全局设置 → AI 改作业', 'danger')
            elif d and d.get('status') == 'running':
                flash('已经在读了（%s），页面会自动刷新' % d.get('progress', ''), 'info')
            else:
                _lq_start_unit_job(current_user.id, fid, k)
                audit('import', 'lockquiz', target='textbook:%s' % fid, detail='按单元读正文出题 + 跟读「%s」' % books[k]['title'])
                flash('已开始按单元读「%s」（一本书约 5～10 分钟，页面每 8 秒自动刷新）' % books[k]['title'], 'success')
        elif act == 'discard' and d:
            try:
                os.remove(_lq_udraft_path(d['id']))
            except OSError:
                _swallow()
            flash('已放弃这份草稿', 'success')
        elif act == 'confirm' and d and d.get('status') == 'done':
            pick = set(request.form.getlist('it'))
            keep_read = set(request.form.getlist('rd'))
            ex = _lq_book_extra_load(d['book_key'])
            ni = nr = 0
            for ui, u in enumerate(d.get('units') or []):
                its = [x for j, x in enumerate(u.get('items') or []) if '%d-%d' % (ui, j) in pick]
                rds = u.get('read') if str(ui) in keep_read else []
                if its or rds:
                    ex[u['title']] = LQR.merge_unit_extra(ex.get(u['title']), its, rds)
                    ni += len(its)
                    nr += len(rds or [])
            _lq_book_extra_save(d['book_key'], ex)
            d['status'] = 'imported'
            _lq_udraft_save(d)
            audit('import', 'lockquiz', target='books', detail='按单元读正文导入「%s」：题目 %d 道、跟读句子 %d 句'
                  % (books.get(d['book_key'], {}).get('title', d['book_key']), ni, nr))
            flash('已导入：%d 道题进了单元题库（按课本进度出题时会出到），%d 句跟读句子给孩子「课本跟读」用' % (ni, nr), 'success')
        elif act == 'clear':
            k = request.form.get('book_key') or ''
            if k:
                _lq_book_extra_save(k, {})
                audit('delete', 'lockquiz', target='books', detail='清除「%s」按单元读出的题目和跟读句子' % books.get(k, {}).get('title', k))
                flash('已清除这本书按单元读出的题目和跟读句子（目录和原来的题不动）', 'success')
        return redirect(url_for('lq_textbook_units', fid=fid))
    key = _lq_pdf_book_key(current_user.id, meta)
    d = _lq_udraft_for(current_user.id, fid)
    ex = _lq_book_extra_load(key) if key else {}
    try:
        n_pages = _lq_pdf_count(pdf)
    except Exception:                                       # noqa: BLE001
        n_pages = 0
    return render_template('lockquiz/units.html', meta=meta, key=key, books=books, d=d, n_pages=n_pages,
                           ex_items=sum(len(x.get('items') or []) for x in ex.values()),
                           ex_reads=sum(len(x.get('read') or []) for x in ex.values()), ai_ready=_lq_hw_cfg() is not None,
                           book=books.get(key) or {}, has_offset=isinstance(meta.get('offset'), int))


# ── 孩子端「课本跟读」：页图、句子、小测（答案只在服务端） ──
def _lq_read_pdf_for(owner_id, book_key):
    """家长课本库里对应这本书的 PDF（meta, 路径）；没有返回 (None, None)。"""
    for m in _lq_pdf_lib(owner_id):
        if m.get('id') and _lq_pdf_book_key(owner_id, m) == book_key:
            return _lq_pdf_meta(owner_id, m['id'])
    return None, None


def _lq_read_sess_path(sid):
    return os.path.join(LQ_READ_SESS, re.sub(r'[^0-9a-f]', '', sid or '')[:32] + '.json')


def _lq_read_units(owner_id, m):
    """这个成员能上的跟读课：他各科设的课本里，有跟读句子的单元；标出「正在学」的那个单元（学到的页码所在单元）。"""
    import lq_textbooks as _TB
    import lq_questions as LQQ
    books = _lq_all_books()
    out = []
    for subj, bc in _lq_member_books(m).items():
        k = (bc or {}).get('book')
        b = books.get(k)
        if not b:
            continue
        with _LQ_ENGINE_LOCK:
            LQQ.PROGRESS = LQR.progress_value(m.get('progress') or 'auto', get_local_now().date())
            try:
                learned, _ah = _TB.unit_sets(k, LQQ.book_page(bc, k), 0)
            except Exception:                               # noqa: BLE001
                learned = []
        cur = learned[-1].get('title') if learned else ''
        for ui, u in enumerate(b.get('units') or []):
            rs = LQR.unit_reads(u)
            if rs:
                out.append({'book': k, 'ui': ui, 'subject': b['subject'], 'book_title': b['title'], 'title': u.get('title', ''),
                            'n': len(rs), 'cur': u.get('title') == cur, 'page': u.get('page')})
    return out


@app.route('/lq/q/<token>/page/<fid>/<int:n>.jpg')
def lq_web_book_page(token, fid, n):
    """孩子跟读课看的课本页图（只认这台设备所属家长自己课本库里的 PDF；服务器出图，不把整本 PDF 发给孩子）。"""
    dev = _lq_web_dev(token)
    if dev is None:
        abort(404)
    meta, pdf = _lq_pdf_meta(dev.owner_id, fid)
    if meta is None or not 1 <= n <= 800:
        abort(404)
    raw = _lq_pdf_render(pdf, meta['id'], n, 110)
    if not raw:
        abort(404)
    from flask import Response
    return Response(raw, mimetype='image/jpeg', headers={'Cache-Control': 'private, max-age=86400'})


def _lq_lesson_finish(dev, m, d, kind):
    """课本跟读（rd）/ 同步课堂看课（sc）交小测 —— 唯一实现：核会话 → 核时长 → 判分 → 满 60 分每天一次发积分。
    时长：跟读按读完所需秒数（min_s）；看课按孩子报的已看秒数 ≥ 视频时长 8 成，且服务器计时也对得上（防直接交）。"""
    p = _lq_read_sess_path(str(d.get('sid') or ''))
    try:
        with open(p, encoding='utf-8') as f:
            s = json.load(f)
    except (OSError, ValueError):
        return _lq_api_err('这节课已过期，请重新开始')
    if s.get('dev') != dev.id or s.get('member') != m['name'] or s.get('done') or s.get('kind', 'rd') != kind:
        return _lq_api_err('这节课已经交过了')
    elapsed = time.time() - s['started']
    if kind == 'rd' and elapsed < s['min_s'] * 0.8:
        return _lq_api_err('还没读完，先跟着读完再做小测')
    if kind == 'sc':
        dur = max(0.0, min(float(d.get('duration') or 0), 3 * 3600))
        watched = max(0.0, float(d.get('watched') or 0))
        need = dur * 0.8
        if s.get('platform') and d.get('via') != 'aiv':  # ★ 2026-09-30 跳平台看：时长用服务器取的，只按服务器计时（孩子报的不作数）；
            dur = float(s.get('dur') or 1200)             #   走 AI 老师视频（本页直接播）的按真实播放时间算（via=aiv）
            need = dur * 0.8
            watched = elapsed
        if dur < 30 or watched < need or elapsed < need * 0.9:
            return _lq_api_err('视频还没看完（要看完 8 成），看完再做小测')
    ans = d.get('answers') if isinstance(d.get('answers'), list) else []
    res = [{'t': q['t'], 'ok': LQR.lesson_check(q, ans[i] if i < len(ans) else ''), 'a': q['a'], 'e': q.get('e', '')}
           for i, q in enumerate(s['qs'])]
    score = int(round(100.0 * sum(1 for r in res if r['ok']) / len(res))) if res else 100
    s['done'] = True
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(s, f, ensure_ascii=False)
    pts, why = 0, ''
    if score >= LQR.READ_PASS_SCORE:                          # ★ 2026-10-23 家庭打卡：英语跟读 → 玩具 + 书本；语文朗读 → 书本；看课 → 书本
        _bk9 = str(s.get('book') or '')
        _pet_defer(dev.owner_id, m['name'], 'lesson' if kind == 'sc' else ('english' if '-eng' in _bk9 else ('reading' if '-cn' in _bk9 else 'lesson')),
                   '%s:%s' % (kind, os.path.basename(p))[:64], score=score)
    pk, label, skey = {'rd': ('read', '课本跟读', 'lq_read_points'), 'sc': ('sync', '同步课堂', 'lq_sync_points')}[kind]
    kid = _lq_kid(dev.owner_id, m['name'])
    today0 = datetime.combine(get_local_now().date(), datetime.min.time())
    got = LqPointLog.query.filter(LqPointLog.kid_id == kid.id, LqPointLog.kind == pk, LqPointLog.created_at >= today0).count()
    if score < LQR.READ_PASS_SCORE:
        why = '小测 %d 分，满 %d 分才有积分，再%s一遍试试' % (score, LQR.READ_PASS_SCORE, '读' if kind == 'rd' else '看')
    elif got:
        why = '今天的%s积分已经拿过了' % ('跟读' if kind == 'rd' else '看课')
    else:
        pts = int(get_setting(skey, '5') or 5)
        if pts > 0:
            _lq_points(kid, pts, pk, '%s「%s」小测 %d 分' % (label, s.get('unit', ''), score))
    db.session.commit()
    return jsonify(ok=True, score=score, points=pts, why=why, results=res, ledger=_lq_ledger(dev.owner_id, m['name']))


def _lq_read_api(dev, token, cfg, m, act, d):
    """网页答题 act = rd_units / rd_start / rd_finish。"""
    import random as _rrd
    if act == 'rd_units':
        return jsonify(ok=True, units=_lq_read_units(dev.owner_id, m),
                       minutes=int(cfg.get('video_lesson_minutes') or 10), points=int(get_setting('lq_read_points', '5') or 5))
    if act == 'rd_start':
        b = _lq_all_books().get(str(d.get('book') or ''))
        ui = d.get('ui') if isinstance(d.get('ui'), int) else -1
        if not b or not 0 <= ui < len(b.get('units') or []) or b['subject'] not in _lq_member_books(m):
            return _lq_api_err('没有这节课')
        u = b['units'][ui]
        reads = LQR.unit_reads(u)
        if not reads:
            return _lq_api_err('这个单元还没有跟读内容')
        meta, _pdf = _lq_read_pdf_for(dev.owner_id, str(d.get('book')))
        off = meta.get('offset') if meta and isinstance(meta.get('offset'), int) else None
        rnd = _rrd.Random()
        qs = LQR.lesson_quiz(u, b['subject'], rnd)
        import uuid as _uurd
        sid = _uurd.uuid4().hex
        minutes = int(cfg.get('video_lesson_minutes') or 10)
        os.makedirs(LQ_READ_SESS, exist_ok=True)
        with open(_lq_read_sess_path(sid), 'w', encoding='utf-8') as f:
            json.dump({'dev': dev.id, 'member': m['name'], 'book': d.get('book'), 'unit': u.get('title', ''), 'qs': qs,
                       'started': time.time(), 'min_s': LQR.lesson_min_seconds(len(reads), minutes), 'done': False}, f, ensure_ascii=False)
        img = (lambda p: url_for('lq_web_book_page', token=token, fid=meta['id'], n=p + off)
               if meta and off is not None and p and 1 <= p + off <= 800 else '')
        return jsonify(ok=True, sid=sid, title='%s · %s' % (b['title'], u.get('title', '')), subject=b['subject'],
                       lang='en-US' if b['subject'] == '英语' else 'zh-CN', minutes=minutes,
                       min_s=LQR.lesson_min_seconds(len(reads), minutes),
                       sents=[{'s': r['s'], 'zh': r.get('zh', ''), 'img': img(int(r.get('p') or 0))} for r in reads],
                       quiz=[{'kind': q['kind'], 't': q['t'], 'say': q['say'], 'lang': q['lang'], 'o': q['o']} for q in qs])
    if act == 'rd_finish':
        return _lq_lesson_finish(dev, m, d, 'rd')
    return _lq_api_err('未知动作')


# ─────────────── 国家中小学智慧教育平台 · 课本下载（2026-09-27 现场：「现成工具很多不能下载，集成到 CRM 家庭作业里」）───────────────
# 用家长自己账号的登录凭证；搜平台目录 → 选书 → 后台逐本下载进私有课本库 → 可自动交给「AI 生成教材目录」。逻辑在 lq_smartedu.py。
LQ_SE_DIR = os.path.join(LQ_MEDIA_DIR, 'smartedu')


def _lq_se_cred(uid):
    try:
        c = json.loads(get_setting('lq_smartedu_cred:%d' % uid, '') or 'null')
    except ValueError:
        return None
    if c and uid:
        _lq_se_maybe_refresh(uid, c)
    return c


def _lq_se_refresh_state(uid):
    try:
        return json.loads(get_setting('lq_se_refresh:%d' % uid, '') or '{}')
    except ValueError:
        return {}


def _lq_se_maybe_refresh(uid, c, force=False):
    """★ 2026-10-01「系统发现凭证过期了，自动获取」：离到期不到 2 天（或已过期）且有刷新令牌，就在后台用刷新令牌换新的
    （每小时最多试一次，不卡页面）。成功：存新凭证、记住哪个续期地址好用；失败：记原因，页面上提醒家长点书签。"""
    import lq_smartedu as SE
    exp = SE.cred_expires(c)
    if not force and (exp is None or exp - time.time() > 2 * 86400):
        return
    st = _lq_se_refresh_state(uid)
    if not force and time.time() - float(st.get('at') or 0) < 3600:
        return
    if not c.get('refresh_token'):
        return
    set_setting('lq_se_refresh:%d' % uid, json.dumps(dict(st, at=time.time(), running=True)))

    def _go():
        with app.app_context():
            new, info = SE.refresh_credential(c, get_setting('lq_se_refresh_tpl', ''))
            if new:
                new['saved'] = get_local_now().strftime('%Y-%m-%d %H:%M')
                new['auto'] = True
                set_setting('lq_smartedu_cred:%d' % uid, json.dumps(new))
                set_setting('lq_se_refresh_tpl', info)
                set_setting('lq_se_refresh:%d' % uid, json.dumps({'at': time.time(), 'ok': True, 'msg': '已自动续期',
                                                                    'when': get_local_now().strftime('%m-%d %H:%M')}))
                try:
                    audit('update', 'lockquiz', target='smartedu', detail='平台凭证已用刷新令牌自动续期')
                except Exception:                            # noqa: BLE001
                    _swallow()
            else:
                set_setting('lq_se_refresh:%d' % uid, json.dumps({'at': time.time(), 'ok': False, 'msg': info,
                                                                    'when': get_local_now().strftime('%m-%d %H:%M')}))
    if app.config.get('LQ_HW_SYNC'):
        _go()
    else:
        threading.Thread(target=_go, daemon=True).start()


def _lq_se_cred_info(uid):
    """教材目录页显示：凭证到哪天、带没带刷新令牌、上次自动续期结果。"""
    import lq_smartedu as SE
    try:
        c = json.loads(get_setting('lq_smartedu_cred:%d' % uid, '') or 'null')
    except ValueError:
        c = None
    if not c:
        return None
    exp = SE.cred_expires(c)
    st = _lq_se_refresh_state(uid)
    return {'exp': datetime.fromtimestamp(exp).strftime('%m-%d %H:%M') if exp else '', 'days': int((exp - time.time()) // 86400) if exp else None,
            'has_rt': bool(c.get('refresh_token')), 'auto': bool(c.get('auto')), 'saved': c.get('saved', ''),
            'last': ('%s %s' % (st.get('when', ''), st.get('msg', ''))).strip() if st.get('msg') else ''}


def _lq_cred_warn(uid):
    """平台凭证提醒（教材目录 / 家庭答题页顶上）：没保存 / 快到期 / 已过期且自动续期没成功。返回 (级别, 文字) 或 None。"""
    import lq_smartedu as SE
    try:
        c = json.loads(get_setting('lq_smartedu_cred:%d' % uid, '') or 'null')
    except ValueError:
        c = None
    if not c:
        return None
    exp = SE.cred_expires(c)
    if exp is None:
        return None
    left = exp - time.time()
    st = _lq_se_refresh_state(uid)
    tail = '（自动续期：%s）' % st['msg'] if st.get('msg') and not st.get('ok') else ''
    if left <= 0:
        return 'danger', '智慧教育平台凭证已过期%s：同步课堂、下载课本都用不了。请到 basic.smartedu.cn 登录后点一次书签「📥 保存平台凭证」。' % tail
    if left < 86400:
        return 'warning', '智慧教育平台凭证不到 1 天就过期%s。系统会先试自动续期；没成功的话请到平台点一次书签「📥 保存平台凭证」。' % tail
    return None


def _lq_se_jobs_path(uid):
    return os.path.join(LQ_SE_DIR, 'jobs_%d.json' % uid)


def _lq_se_jobs(uid):
    try:
        with open(_lq_se_jobs_path(uid), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _lq_se_jobs_save(uid, jobs):
    os.makedirs(LQ_SE_DIR, exist_ok=True)
    with open(_lq_se_jobs_path(uid) + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(jobs[-30:], f, ensure_ascii=False)
    os.replace(_lq_se_jobs_path(uid) + '.tmp', _lq_se_jobs_path(uid))


def _lq_book_from_platform(se_id, uid):
    """平台教材目录里的一本书 → 系统课本键（已有同名的直接用；没有就建空目录课本 + 后台下载 PDF）。返回 (键, 说明)。"""
    it = next((x for x in (_lq_se_catalog().get('items') or []) if x.get('id') == se_id), None)
    if it is None:
        return '', '平台目录里没有这本书（先在上面「拉取平台目录」）'
    name = it.get('title') or ''
    hay = name + ' ' + ' '.join(it.get('path') or [])
    subj = next((w for w in _LQ_SUBJECT_WORDS if w in hay), '')
    gm = re.search(r'([一二三四五六七八九])年级', hay)
    if not subj or not gm:
        return '', '认不出这本书的科目 / 年级'
    term = '下' if '下册' in hay else '上'
    title = re.sub(r'^[（(][^）)]*[）)]', '', name).replace('义务教育教科书', '').strip(' ·.')[:70] or name[:70]
    for k, b in _lq_all_books().items():                     # 系统里已有同一本（内置的按科目年级册 + 版本对得上；导入的按书名）
        if b.get('title') == title or (b.get('subject') == subj and b.get('grade') == gm.group(1) + '年级'
                                       and b.get('term', '上') == term and any(h in hay for h in _lq_edition_hints(k, b) if h)):
            return k, ''
    b = LqBook(title=title, subject=subj, grade=gm.group(1) + '年级', term=term, is_active=True, created_by_id=uid,
               data_json=json.dumps({'title': title, 'subject': subj, 'grade': gm.group(1) + '年级', 'term': term, 'units': [],
                                     'src': 'platform_catalog', 'se_id': se_id}, ensure_ascii=False))
    db.session.add(b)
    db.session.commit()
    if _lq_se_cred(uid):
        if app.config.get('LQ_HW_SYNC'):
            _lq_se_run(uid, [se_id], False)
        else:
            threading.Thread(target=_lq_se_run, args=(uid, [se_id], False), daemon=True).start()
    return 'c%d' % b.id, ''


def _lq_se_catalog():
    try:
        with open(os.path.join(LQ_SE_DIR, 'catalog.json'), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _lq_se_write_catalog(d):
    os.makedirs(LQ_SE_DIR, exist_ok=True)
    with open(os.path.join(LQ_SE_DIR, 'catalog.json') + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(os.path.join(LQ_SE_DIR, 'catalog.json') + '.tmp', os.path.join(LQ_SE_DIR, 'catalog.json'))


def _lq_se_refresh_catalog():
    """★ 2026-09-27 现场（「拉取好久了，都没有任何用」）：原来在后台线程里没开应用上下文，取当前时间就出错、记失败原因时又出错 ——
    线程悄悄退出、什么都没写，页面永远「还没拉取」。现在：开上下文；拉的过程写进度（页面每 5 秒刷新）；出任何错都写下原因。"""
    import lq_smartedu as SE
    with app.app_context():
        cur = _lq_se_catalog()
        t0 = time.time()
        cur.update(running=True, started=int(t0), progress='连接平台……', err='')
        _lq_se_write_catalog(cur)

        def prog(i, n):
            c = _lq_se_catalog()
            c.update(progress='第 %d / %d 份，已用 %d 秒' % (i + 1, n, int(time.time() - t0)))
            _lq_se_write_catalog(c)
        try:
            items = SE.fetch_catalog(progress=prog)
            _lq_se_write_catalog({'at': get_local_now().strftime('%Y-%m-%d %H:%M'), 'items': items, 'err': '', 'running': False})
        except Exception as e:                             # noqa: BLE001
            c = _lq_se_catalog()
            c.update(running=False, err=str(e)[:200], err_at=get_local_now().strftime('%Y-%m-%d %H:%M'))
            _lq_se_write_catalog(c)


def _lq_se_run(uid, ids, auto_ai):
    """后台逐本下载（一本一本来，中间停 2 秒，不给平台添压力）。"""
    import lq_smartedu as SE
    import uuid as _use
    with app.app_context():
        cred = _lq_se_cred(uid)
        cat = {x['id']: x for x in (_lq_se_catalog().get('items') or [])}
        for n, cid in enumerate(ids):
            job = {'id': cid, 'title': (cat.get(cid) or {}).get('title') or cid, 'status': 'running', 'msg': '',
                   'at': get_local_now().strftime('%m-%d %H:%M')}
            _lq_se_jobs_save(uid, _lq_se_jobs(uid) + [job])
            fid = _use.uuid4().hex
            d = os.path.join(LQ_BOOK_DIR, str(uid))
            os.makedirs(d, exist_ok=True)
            path = os.path.join(d, fid + '.pdf')
            try:
                if not cred:
                    raise SE.SmartEduError('还没保存平台登录凭证')
                _last = {'mb': -1}

                def _prog(got, total, job=job):                # 每下 1MB 记一次进度（「看书」等待页显示）
                    mb = got >> 20
                    if mb != _last['mb']:
                        _last['mb'] = mb
                        job['msg'] = '已下载 %d MB%s' % (mb, (' / %d MB' % (total >> 20)) if total else '')
                        _lq_se_jobs_save(uid, [j for j in _lq_se_jobs(uid) if not (j['id'] == cid and j['status'] == 'running')] + [job])
                title = SE.download(cid, cred, path, progress=_prog)
                job.update(status='done', title=title, msg='%.1f MB' % (os.path.getsize(path) / 1048576.0))
                # ★ 2026-09-28 现场截图：没配看图 AI 也照样交给 AI → 草稿红字「没读出来」，像是书没存下来。没配就不读，提示去课本库补读
                _ai_ok = auto_ai and _lq_hw_cfg() is not None
                did = _lq_start_book_job(uid, 'PDF：%s（智慧教育平台）' % title[:50], pdf_path=path) if _ai_ok else ''
                with open(os.path.join(d, fid + '.json'), 'w', encoding='utf-8') as mf:
                    json.dump({'id': fid, 'name': '%s.pdf' % title[:80], 'size': os.path.getsize(path),
                               'uploaded': get_local_now().strftime('%Y-%m-%d %H:%M'), 'draft': did, 'source': 'smartedu',
                               'se_id': cid}, mf, ensure_ascii=False)
                job['msg'] += '，已存进服务器课本库'
                if _ai_ok:
                    job['msg'] += '，已交给 AI 生成教材目录'
                elif auto_ai:
                    job['msg'] += '（还没配看图 AI，没读目录：配好后在课本库点「读目录」）'
            except Exception as e:                         # noqa: BLE001
                job.update(status='failed', msg=str(e)[:200])
            _lq_se_jobs_save(uid, [j for j in _lq_se_jobs(uid) if not (j['id'] == cid and j['status'] == 'running')] + [job])
            if n + 1 < len(ids) and not app.config.get('LQ_HW_SYNC'):
                time.sleep(2)


@app.route('/lockquiz/smartedu/cred')
@login_required
def lq_smartedu_cred_page():
    """「📥 保存平台凭证」书签打开的接收页：从网址 # 后面取凭证，马上清掉地址栏里的 #，再按正常流程提交保存。"""
    _lq_guard('global_cfg')
    return render_template('lockquiz/se_cred.html', save_url=url_for('lq_books'))


@app.route('/lockquiz/smartedu/<cid>/read')
@login_required
def lq_smartedu_read(cid):
    """平台上的书「📖 看书」（2026-09-27 现场：「要像智慧教育平台那样看书，要不然哪里知道是什么书」）：
    已经在课本库里 → 直接打开阅读器；没有 → 后台下载（显示进度）、下完自动打开；下载失败写明原因。下载的书留在课本库，下次秒开。"""
    import lq_smartedu as SE
    _lq_guard('global_cfg')
    cid = SE.content_id(cid)
    if not cid:
        abort(404)
    _modal = {'modal': 1} if request.args.get('modal') else {}
    for m in _lq_pdf_lib(current_user.id):
        if m.get('se_id') == cid:
            return redirect(url_for('lq_textbook_read', fid=m['id'], **_modal))
    jobs = [j for j in _lq_se_jobs(current_user.id) if j.get('id') == cid]
    job = jobs[-1] if jobs else None
    if not _lq_se_cred(current_user.id) and _modal:
        return render_template('lockquiz/read_msg.html', title='看书', cands=[], back=url_for('lq_books'),
                               msg='先在「从国家中小学智慧教育平台下载课本」第 1 步保存平台登录凭证，才能看平台上的书。')
    if not _lq_se_cred(current_user.id):
        flash('先在「从国家中小学智慧教育平台下载课本」第 1 步保存平台登录凭证，才能看平台上的书', 'danger')
        return redirect(url_for('lq_books'))
    if job is None or (job['status'] == 'failed' and request.args.get('retry')):
        if app.config.get('LQ_HW_SYNC'):
            _lq_se_run(current_user.id, [cid], False)
        else:
            import threading as _thrd
            _thrd.Thread(target=_lq_se_run, args=(current_user.id, [cid], False), daemon=True).start()
        return redirect(url_for('lq_smartedu_read', cid=cid, **_modal))
    title = (job or {}).get('title') or next((x['title'] for x in (_lq_se_catalog().get('items') or []) if x['id'] == cid), cid)
    return render_template('lockquiz/se_wait.html', job=job, title=title, cid=cid)


@app.route('/lockquiz/books/platform')
@login_required
def lq_books_platform():
    """教材浏览（2026-09-28 现场截图：「家庭答题的教材系统可以做到智慧教育平台这样的展示？」）：
    左边学段，上面 学科 / 版本 / 年级 一排排点选，每本书封面 + 书名 + 出版社 +「📖 看书」「加入课本库」。数据是拉下来的平台目录。"""
    import lq_smartedu as SE
    _lq_guard('global_cfg')
    a = request.args
    items = _lq_se_catalog().get('items') or []
    fs, res = SE.browse(items, a.get('stage', ''), a.get('subject', ''), a.get('edition', ''), a.get('grade', ''), a.get('q', ''))
    page = max(1, a.get('page', type=int) or 1)
    per = 20
    pages = max(1, (len(res) + per - 1) // per)
    page = min(page, pages)
    have = {m.get('se_id') for m in _lq_pdf_lib(current_user.id) if m.get('se_id')}
    sel = {k: a.get(k, '') for k in ('subject', 'edition', 'grade', 'q')}
    sel['stage'] = fs['stage']
    return render_template('lockquiz/platform.html', fs=fs, sel=sel, rows=res[(page - 1) * per: page * per], total=len(res),
                           page=page, pages=pages, have=have, has_cat=bool(items), cat_at=_lq_se_catalog().get('at', ''),
                           no_cover=bool(items) and not any(x.get('cover') for x in items[:200]), has_cred=bool(_lq_se_cred(current_user.id)))


@app.route('/lockquiz/books/builtin/<key>/read')
@login_required
def lq_builtin_read(key):
    """内置课本「📖 看书」：在平台目录里按 科目 + 年级 + 上下册 + 版本 找到这本书，打开阅读器；对不上唯一一本就列候选让家长挑。"""
    import lq_smartedu as SE
    import lq_textbooks as _TB9
    _lq_guard('global_cfg')
    b = _TB9.BOOKS.get(key)
    if not b:
        abort(404)
    items = _lq_se_catalog().get('items') or []
    q = '%s %s %s册' % (b.get('subject', ''), b.get('grade', ''), b.get('term', '上'))
    _modal = bool(request.args.get('modal'))              # ★ 2026-09-28 在看书弹窗里打开：不跳回列表页，就地说明 / 列候选
    if not items:
        if _modal:
            return render_template('lockquiz/read_msg.html', title=b['title'], cands=[], back=url_for('lq_books'),
                                   msg='还没拉取平台目录：在「从国家中小学智慧教育平台下载课本」第 2 步点「拉取平台目录」后再看。')
        flash('还没拉取平台目录：先在「从国家中小学智慧教育平台下载课本」第 2 步点「拉取平台目录」', 'warning')
        return redirect(url_for('lq_books'))
    cands, top, second = SE.match_book(items, b.get('subject', ''), b.get('grade', ''), b.get('term', '上'), SE.EDITION_HINTS.get(key, ()))
    if cands and top > second:
        return redirect(url_for('lq_smartedu_read', cid=cands[0]['id'], **({'modal': 1} if _modal else {})))
    if _modal:
        return render_template('lockquiz/read_msg.html', title=b['title'], cands=cands[:12], back=url_for('lq_books', se_q=q) + '#seResults',
                               back_label='到教材目录里搜', msg='平台上对应「%s」的书不止一本（或没对上），点一本打开：' % b['title']
                               if cands else '平台目录里没找到这本书，到教材目录页搜一下。')
    flash('平台上「%s」不止一本（或没对上），在下面搜索结果里挑是哪一本，点「📖 看书」' % b['title'], 'info')
    return redirect(url_for('lq_books', se_q=q) + '#seResults')


@app.route('/lockquiz/textbook/<fid>/read', methods=['GET', 'POST'])
@login_required
def lq_textbook_read(fid):
    """课本阅读器（2026-09-27 现场：「书本的查看需要跟智慧教育平台一样查看，有所有的内容」）：
    整本逐页看（PDF.js 渲染）、翻页 / 跳页 / 缩放 / 单双页 / 全屏、缩略图导航；做过 AI 教材目录的书按单元跳转。
    POST 保存「课本第 1 页在 PDF 第几页」（单元页码是课本上印的页码，和 PDF 页序差封面、前言那几页）。"""
    _lq_guard('global_cfg')
    fid = re.sub(r'[^0-9a-f]', '', fid)[:32]
    d = os.path.join(LQ_BOOK_DIR, str(current_user.id))
    mp = os.path.join(d, fid + '.json')
    if not os.path.exists(os.path.join(d, fid + '.pdf')):
        abort(404)
    try:
        with open(mp, encoding='utf-8') as f:
            meta = json.load(f)
    except (OSError, ValueError):
        meta = {'id': fid, 'name': '课本.pdf'}
    if request.method == 'POST':
        meta['offset'] = max(-50, min(200, request.form.get('offset', type=int) or 0))
        with open(mp, 'w', encoding='utf-8') as f:
            json.dump(meta, f, ensure_ascii=False)
        return jsonify(ok=True, offset=meta['offset'])
    units = []
    dr = _lq_draft_load(meta.get('draft') or '') if meta.get('draft') else None
    book = (dr or {}).get('book') or {}
    if not book:                                          # 没有草稿：按书名找已导入的教材目录
        _t = re.sub(r'\.pdf$', '', meta.get('name') or '')
        _b = LqBook.query.filter(LqBook.title == _t).first() if _t else None
        if _b is not None:
            try:
                book = json.loads(_b.data_json or '{}')
            except ValueError:
                book = {}
    for u in book.get('units') or []:
        if isinstance(u, dict) and u.get('title') and u.get('page'):
            units.append({'title': u['title'], 'page': int(u['page'])})
    _lq_media_audit('textbook:%s' % fid, '阅读课本')
    return render_template('lockquiz/reader.html', meta=meta, units=units,
                           pdf_url=url_for('lq_textbook_pdf', fid=fid), save_url=url_for('lq_textbook_read', fid=fid))


@app.route('/lockquiz/textbook/<fid>')
@login_required
def lq_textbook_pdf(fid):
    """课本 PDF 在线看（只本人、需「全局设置」权限；记日志）。"""
    _lq_guard('global_cfg')
    p = os.path.join(LQ_BOOK_DIR, str(current_user.id), re.sub(r'[^0-9a-f]', '', fid)[:32] + '.pdf')
    if not os.path.exists(p):
        abort(404)
    _lq_media_audit('textbook:%s' % fid, '查看课本 PDF')
    return send_file(p, mimetype='application/pdf', conditional=True)


# ─────────────── 家庭答题 · 同步课堂视频（2026-09-28） ───────────────
# 现场：「同步课堂视频做了吗？」→ 家长贴了一节课的网址，探测确认了课程目录 / 章节树 / 每节课 / m3u8 视频的地址（结构见 lq_smartedu 末尾）。
# 做法：课本 ↔ 平台上的一门同步课（按科目 / 年级 / 册自动匹配，或贴一节课网址指定）→ 拉章节和课 → 家长预览、孩子「看课」分区看；
# 视频在平台 private 域名：服务器带家长凭证代取，m3u8 里的地址改写成本站签名代理（6 小时有效、只许平台域名），孩子设备上不放家长凭证。
# 看完 8 成才能做小测（按这节课对应的课本单元出：听音选句 / 听写 / 课文题），满 60 分每天一次发积分（「同步课堂奖励积分」）。
LQ_SYNC_DIR = os.path.join(LQ_SE_DIR, 'sync')


def _lq_sync_binds():
    try:
        d = json.loads(get_setting('lq_sync_bind', '{}') or '{}')
        return d if isinstance(d, dict) else {}
    except ValueError:
        return {}


def _lq_sync_file(name):
    return os.path.join(LQ_SYNC_DIR, re.sub(r'[^0-9A-Za-z_\-]', '', name)[:80] + '.json')


def _lq_sync_read(name):
    try:
        with open(_lq_sync_file(name), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _lq_sync_write(name, d):
    os.makedirs(LQ_SYNC_DIR, exist_ok=True)
    with open(_lq_sync_file(name) + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(_lq_sync_file(name) + '.tmp', _lq_sync_file(name))


def _lq_sync_refresh_catalog():
    """后台拉同步课堂的课程总目录（公开静态文件，和课本目录同一套拉法）。"""
    import lq_smartedu as SE
    with app.app_context():
        _lq_sync_write('catalog', dict(_lq_sync_read('catalog'), running=True, started=int(time.time()), err=''))
        try:
            items = SE.fetch_catalog(index=SE.SYNC_CATALOG_INDEX)
            _lq_sync_write('catalog', {'at': get_local_now().strftime('%Y-%m-%d %H:%M'), 'items': items, 'running': False, 'err': ''})
        except Exception as e:                             # noqa: BLE001
            _lq_sync_write('catalog', dict(_lq_sync_read('catalog'), running=False, err=str(e)[:200]))


def _lq_sync_fetch(mid, uid):
    """后台拉一门同步课的章节树和全部课 → 按单元排好的课表。"""
    import lq_smartedu as SE
    with app.app_context():
        cur = _lq_sync_read('m_' + mid)
        _lq_sync_write('m_' + mid, dict(cur, running=True, started=int(time.time()), err=''))
        try:
            cred = _lq_se_cred(uid)
            units = SE.sync_structure(SE.sync_tree(mid, cred), SE.sync_lessons(mid, cred))
            if not units:
                raise SE.SmartEduError('这门课在平台上没有课（章节是空的）')
            _lq_sync_write('m_' + mid, {'mid': mid, 'units': units, 'at': get_local_now().strftime('%Y-%m-%d %H:%M'),
                                        'running': False, 'err': '', 'n': sum(len(u['lessons']) for u in units)})
        except Exception as e:                             # noqa: BLE001
            _lq_sync_write('m_' + mid, dict(_lq_sync_read('m_' + mid), running=False, err=str(e)[:200]))


def _lq_sync_bg(fn, *args):
    if app.config.get('LQ_HW_SYNC'):
        fn(*args)
    else:
        import threading as _thsc
        _thsc.Thread(target=fn, args=args, daemon=True).start()


def _lq_sync_detail(aid, uid):
    """一节课的视频（缓存 12 小时）：{'title', 'videos': [{key, urls}]}。"""
    import lq_smartedu as SE
    aid = re.sub(r'[^0-9a-fA-F-]', '', aid or '')[:40]
    c = _lq_sync_read('d_' + aid)
    if c.get('videos') and time.time() - float(c.get('ts') or 0) < 12 * 3600:
        return c
    d = SE.sync_detail(aid, _lq_se_cred(uid))
    out = {'title': SE._title(d), 'videos': SE.parse_videos(d), 'ts': time.time()}
    if not out['videos']:
        raise SE.SmartEduError('这节课的资料里没有视频')
    _lq_sync_write('d_' + aid, out)
    return out


def _lq_scp_sig(owner, exp, url):
    import hmac as _hm
    import hashlib as _hl
    return _hm.new(str(app.secret_key).encode('utf-8'), ('%d|%d|%s' % (owner, exp, url)).encode('utf-8'), _hl.sha256).hexdigest()[:32]


def _lq_scp_url(owner, url, hours=6):
    """平台视频地址 → 本站签名代理地址（谁的凭证去取 = owner；6 小时有效）。"""
    exp = int(time.time()) + hours * 3600
    return url_for('lq_sync_proxy', owner=owner, exp=exp, sig=_lq_scp_sig(owner, exp, url), u=url)


@app.route('/lq/scp/<int:owner>/<int:exp>/<sig>')
def lq_sync_proxy(owner, exp, sig):
    """同步课堂视频代理：m3u8 改写地址后返回；分片 / 密钥原样转发（边取边发）。签名不对 / 过期 / 不是平台域名 → 403。"""
    import hmac as _hm
    import lq_smartedu as SE
    from flask import Response, stream_with_context
    u = request.args.get('u') or ''
    if exp < time.time() or not _hm.compare_digest(sig, _lq_scp_sig(owner, exp, u)) or not SE.MEDIA_HOST_RE.match(u):
        # ★ 不用 abort(403)：孩子端不登录，403 页模板要用 current_user.has_perm，匿名访问会变成 500（回归抓到的）
        return Response('链接无效或已过期', status=403, mimetype='text/plain')
    try:
        r = SE.fetch_raw(u, _lq_se_cred(owner))
    except Exception as e:                                 # noqa: BLE001
        app.logger.warning('[同步课堂] 代取失败 %s：%s', u[:120], e)
        return Response('取视频失败：%s' % (SE._why(e) if not isinstance(e, SE.SmartEduError) else e), status=502, mimetype='text/plain')
    ctype = r.headers.get('Content-Type') or ''
    if '.m3u8' in u.split('?')[0] or 'mpegurl' in ctype.lower():
        text = r.read(4 * 1024 * 1024).decode('utf-8', 'replace')
        r.close()
        return Response(SE.rewrite_m3u8(text, u, lambda x: _lq_scp_url(owner, x)), mimetype='application/vnd.apple.mpegurl',
                        headers={'Cache-Control': 'private, max-age=60'})

    def gen():
        try:
            for chunk in iter(lambda: r.read(64 * 1024), b''):
                yield chunk
        finally:
            r.close()
    return Response(stream_with_context(gen()), mimetype=ctype or 'video/mp2t', headers={'Cache-Control': 'private, max-age=3600'})


def _lq_norm_title(t):
    return re.sub(r'[\s·・:：,，.。、（）()《》<>「」\-—_*＊!！?？]+', '', str(t or '')).lower()


_CN_ORD = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9, '十': 10}


def _lq_title_parts(t):
    """课名 / 单元名 → (序号, 正文)：「第一单元 观察物体」「一 观察物体」「1 观察物体」「Unit 2 Different families」都拆成 (1, 观察物体) 这种。
    ★ 2026-09-29「需要更加智能」：数学课本写「一 观察物体」、平台写「第一单元 观察物体」，原来去标点后互相不包含，对不上。"""
    x = _lq_norm_title(t)
    m = re.match(r'^(?:第)?([一二三四五六七八九十]{1,3}|\d{1,2})(?:单元|课|章)?(.*)$', x) or re.match(r'^unit(\d{1,2})(.*)$', x)
    if not m:
        return None, x
    num = m.group(1)
    if not num.isdigit():
        num = (_CN_ORD.get(num[0], 0) * 10 + _CN_ORD.get(num[-1], 0)) if len(num) == 2 and num[0] != '十' else \
            (10 + _CN_ORD.get(num[-1], 0) if num.startswith('十') and len(num) == 2 else _CN_ORD.get(num, 0))
    return int(num), m.group(2)


def _lq_title_match(a, b):
    """同步课的课名 ↔ 课本单元名：去掉空格标点后互相包含；或拆掉序号后正文互相包含（至少 2 个字）；
    或都是「Unit N / 第N单元」这种而且序号一样（正文可以不同）。只有数字序号相同、正文不像的不算（第 6 课 ≠ 第 6 单元）。"""
    x, y = _lq_norm_title(a), _lq_norm_title(b)
    if not x or not y:
        return False
    if x in y or y in x:
        return True
    (na, ca), (nb, cb) = _lq_title_parts(a), _lq_title_parts(b)
    if ca and cb and len(min(ca, cb, key=len)) >= 2 and (ca in cb or cb in ca):
        return na is None or nb is None or na == nb
    ua = re.match(r'(unit\d+|第.{1,3}单元)', x)
    ub = re.match(r'(unit\d+|第.{1,3}单元)', y)
    return bool(ua and ub and ua.group(1) == ub.group(1))


def _lq_sync_unit_for(book, lesson_title, unit_title):
    """这节同步课对应课本的哪个单元（出小测用）：先按课名，再按所在单元名。"""
    us = book.get('units') or []
    return next((u for u in us if _lq_title_match(lesson_title, u.get('title'))), None) or \
        next((u for u in us if _lq_title_match(unit_title, u.get('title'))), None)


# ─────────── 同步课堂：自动对应 + 视频存到服务器（2026-09-29 现场：「是需要用户设置吗？」→「1.2.3 全部做」）───────────
# ① 自动对应：孩子要看某本书的视频时还没对应，就按 科目 / 年级 / 册 / 版本 在同步课堂目录里找，唯一最像的那门直接对应（记 auto=True，家长可改）；
#    目录没拉过就后台拉一次。
# ② 存到服务器：凭证有效时把一节课的视频（480P）的 m3u8 + 分片 + 密钥整份下载到 LQ_SYNC_DIR/cache/<课ID>/，以后播放走本地文件，
#    平台凭证过期也照放；只保留最近 LQ_SYNC_CACHE_KEEP 节（按最后播放时间删最旧的）。
LQ_SYNC_CACHE_KEEP = 16


def _lq_sync_cred_owner(prefer):
    """谁的平台凭证能用：优先 prefer（课程对应人 / 设备家长），否则任何保存过凭证的人。"""
    if prefer and _lq_se_cred(prefer):
        return prefer
    for s_ in Setting.query.filter(Setting.key.like('lq_smartedu_cred:%')).all():
        try:
            uid = int(s_.key.split(':')[1])
        except ValueError:
            continue
        if _lq_se_cred(uid):
            return uid
    return None


_EDITION_WORDS = ('人教', 'PEP', '统编', '部编', '北师大', '苏教', '外研', '沪教', '冀教', '译林', '湘教', '青岛', '西师', '浙教', '鲁教', '教科')


def _lq_edition_hints(book_key, b):
    """版本提示：内置课本用登记好的；导入的课本从书名里认（人教 / PEP / 统编 / 北师大 / 苏教 / 外研……）。"""
    import lq_smartedu as SE
    h = list(SE.EDITION_HINTS.get(book_key, ()))
    t = (b or {}).get('title', '')
    h += [w for w in _EDITION_WORDS if w in t and w not in h]
    if '部编' in h and '统编' not in h:
        h.append('统编')
    return h


_LQ_SUBJECT_WORDS = ('道德与法治', '体育与健康', '信息科技', '生物学', '语文', '数学', '英语', '科学', '音乐', '美术', '劳动', '历史',
                     '地理', '物理', '化学', '书法')


def _lq_pdf_skeleton_books(uid):
    """★ 2026-09-29 现场：「服务器课本库里有科学、道德与法治，对应课本却是空的，同步课堂也只有语数英」——
    课本库里对不上任何课本的 PDF（多半是没配看图 AI、没读目录），按书名认出 科目 / 年级 / 上下册，建一本「空目录」的课本挂上：
    同步课堂能对应、孩子能选这本书看课；以后读了目录再把单元补进来（同名课本合并）。返回新建了几本。"""
    n = 0
    for m in _lq_pdf_lib(uid):
        if not m.get('id') or _lq_pdf_book_key(uid, m):
            continue
        name = re.sub(r'\.pdf$', '', m.get('name') or '')
        subj = next((w for w in _LQ_SUBJECT_WORDS if w in name), '')
        gm = re.search(r'([一二三四五六七八九])年级', name)
        if not subj or not gm:
            continue
        term = '下' if '下册' in name else '上'
        title = re.sub(r'^[（(][^）)]*[）)]', '', name).replace('义务教育教科书', '').strip(' ·.')[:70] or name[:70]
        b = LqBook.query.filter_by(title=title).first()
        if b is None:
            b = LqBook(title=title, subject=subj, grade=gm.group(1) + '年级', term=term, is_active=True, created_by_id=uid,
                       data_json=json.dumps({'title': title, 'subject': subj, 'grade': gm.group(1) + '年级', 'term': term, 'units': [],
                                             'src': 'pdf_skeleton'}, ensure_ascii=False))
            db.session.add(b)
            db.session.flush()
            n += 1
        meta, _p = _lq_pdf_meta(uid, m['id'])
        if meta is not None:
            meta['book_key'] = 'c%d' % b.id
            _lq_pdf_meta_save(uid, meta)
    db.session.commit()
    return n


def _lq_sync_autobind_all(uid):
    """★ 2026-09-29「一键全部自动对应」：目录没拉就先拉，再给每本在用的课本（内置 + 启用的导入课本）自动对应、拉课表。结果写到 sync/autobind.json。"""
    with app.app_context():
        _lq_sync_write('autobind', {'running': True, 'started': int(time.time()), 'results': []})
        res = []
        try:
            if not _lq_sync_read('catalog').get('items'):
                _lq_sync_refresh_catalog()
            _lq_pdf_skeleton_books(uid)                     # 课本库里对不上课本的 PDF（科学、道法……）先建空目录课本
            for k, b in _lq_all_books().items():
                if k.startswith('c') and not LqBook.query.filter_by(id=int(k[1:]) if k[1:].isdigit() else 0, is_active=True).first():
                    continue
                bd, why = _lq_sync_autobind(k, uid)
                res.append({'key': k, 'title': b.get('title', ''), 'ok': bool(bd), 'bind': (bd or {}).get('title', ''), 'why': why})
        except Exception as e:                               # noqa: BLE001
            res.append({'key': '', 'title': '出错', 'ok': False, 'bind': '', 'why': str(e)[:160]})
        _lq_sync_write('autobind', {'running': False, 'at': get_local_now().strftime('%Y-%m-%d %H:%M'), 'results': res})


def _lq_sync_autobind(book_key, owner_hint):
    """返回 (对应信息 或 None, 说明)。已对应直接返回；没对应就尽量自动对应。"""
    import lq_smartedu as SE
    binds = _lq_sync_binds()
    if binds.get(book_key):
        return binds[book_key], ''
    b = _lq_all_books().get(book_key)
    if not b:
        return None, '没有这本课本'
    # ★ 2026-10-25 现场（孩子「看课」：还没有同步课堂的课）：课程目录、章节树、课表都是平台公开的静态文件，不登录也拉得到 ——
    #   以前没人保存过平台凭证就整个不对应，孩子那页永远空。现在没凭证也照样自动对应、拉课表；
    #   放视频时没凭证的课走「跳平台看 + 计时」或 AI 老师视频（sc_start 里本来就有这两条路）。
    uid = _lq_sync_cred_owner(owner_hint) or owner_hint
    cat = _lq_sync_read('catalog')
    if not cat.get('items'):
        if not (cat.get('running') and time.time() - int(cat.get('started') or 0) < 400):
            _lq_sync_bg(_lq_sync_refresh_catalog)
        return None, '正在拉同步课堂目录，下次上课就能自动对应'
    cands, top, second = SE.match_book(cat['items'], b.get('subject', ''), b.get('grade', ''), b.get('term', '上'),
                                       _lq_edition_hints(book_key, b))
    if not cands:
        return None, '同步课堂目录里没有「%s %s %s册」的课' % (b.get('grade', ''), b.get('subject', ''), b.get('term', '上'))
    if top <= second:
        # 分数打平：挑标题里带新课标 / 年份最新的那门；还分不出来就交家长选
        def _yr(it):
            m = re.findall(r'20\d\d', it.get('title', '') + ' '.join(it.get('path') or []))
            return max([int(y) for y in m] or [0])
        tied = [c for c in cands if SE.match_book([c], b.get('subject', ''), b.get('grade', ''), b.get('term', '上'),
                                                  _lq_edition_hints(book_key, b))[1] == top]
        tied.sort(key=_yr, reverse=True)
        if len(tied) > 1 and _yr(tied[0]) == _yr(tied[1]):
            return None, '同步课堂里有 %d 门都像（%s），请手动选' % (len(tied), '、'.join(c['title'][:20] for c in tied[:3]))
        cands = tied
    binds[book_key] = {'mid': cands[0]['id'], 'title': cands[0]['title'], 'by': uid, 'auto': True}
    set_setting('lq_sync_bind', json.dumps(binds, ensure_ascii=False))
    _lq_sync_bg(_lq_sync_fetch, cands[0]['id'], uid)
    return binds[book_key], ''


def _lq_sync_cache_dir(aid):
    return os.path.join(LQ_SYNC_DIR, 'cache', re.sub(r'[^0-9a-fA-F-]', '', aid or '')[:40])


def _lq_sync_cached(aid):
    p = os.path.join(_lq_sync_cache_dir(aid), 'index.m3u8')
    return p if os.path.exists(p) else None


def _lq_sync_cache_one(aid, owner):
    """把一节课的第一个视频（480P）整份下载到服务器。已存过就只更新「最后用到」时间。返回 (ok, 说明)。"""
    import lq_smartedu as SE
    import urllib.parse as _upc
    d = _lq_sync_cache_dir(aid)
    if _lq_sync_cached(aid):
        os.utime(os.path.join(d, 'index.m3u8'), None)
        return True, '已存'
    try:
        det = _lq_sync_detail(aid, owner)
        cred = _lq_se_cred(owner)
        urls = (det.get('videos') or [{}])[0].get('urls') or []
        if not urls:
            return False, '这节课没有视频'
        tmp = d + '.part'
        os.makedirs(tmp, exist_ok=True)
        last = None
        for u in urls:                                       # 三个镜像轮着试
            try:
                txt, base = SE.fetch_raw(u, cred).read().decode('utf-8', 'replace'), u
                if '#EXT-X-STREAM-INF' in txt:               # 主列表：取第一个子列表
                    sub = next(l_.strip() for l_ in txt.splitlines() if l_.strip() and not l_.startswith('#'))
                    base = _upc.urljoin(u, sub)
                    txt = SE.fetch_raw(base, cred).read().decode('utf-8', 'replace')
                break
            except Exception as e:                           # noqa: BLE001
                last, txt = e, None
        if txt is None:
            raise last or RuntimeError('取不到视频列表')
        n = [0]
        _total = sum(1 for l_ in txt.splitlines() if l_.strip() and not l_.startswith('#')) + txt.count('URI="')

        def _prog(err=''):                                   # ★ 2026-09-30 进度（播放页显示「正在存到服务器 12 / 60」）
            try:
                with open(d + '.progress', 'w', encoding='utf-8') as _pf:
                    json.dump({'done': n[0], 'total': _total, 'err': err, 't': time.time()}, _pf)
            except OSError:
                _swallow()
        _prog()

        def fetch(rel):
            n[0] += 1
            if n[0] % 3 == 0:
                _prog()
            name = '%04d%s' % (n[0], os.path.splitext(_upc.urlsplit(rel).path)[1][:6] or '.bin')
            r = SE.fetch_raw(_upc.urljoin(base, rel), cred, timeout=60)
            with open(os.path.join(tmp, name), 'wb') as f:
                for chunk in iter(lambda: r.read(1 << 20), b''):
                    f.write(chunk)
            r.close()
            return name
        _km = re.search(r'URI="([^"]+)"', txt)
        if _km and 'ndvideo-key.' in _upc.urljoin(base, _km.group(1)):
            # ★ 2026-09-30 现场诊断：「取解密密钥 ❌ 平台返回错误 400」—— 密钥服务 ndvideo-key.ykt.eduyun.cn 挂着华为 WAF（要真浏览器执行 JS 才放行），
            #   服务器拿不到密钥、也不该去绕它（那是平台的防护）。这类加密课只能在平台自己的播放器里看，直接说明，别反复去撞 WAF。
            raise RuntimeError('PROTECTED：这节课的视频是平台加密的，密钥服务有防护，只能在国家平台自己的播放器里看')
        out = []
        for line in txt.splitlines():
            s_ = line.strip()
            if s_ and not s_.startswith('#'):
                out.append(fetch(s_))
            elif 'URI="' in s_:
                out.append(re.sub(r'URI="([^"]+)"', lambda m: 'URI="%s"' % fetch(m.group(1)), line))
            else:
                out.append(line)
        with open(os.path.join(tmp, 'index.m3u8'), 'w', encoding='utf-8') as f:
            f.write('\n'.join(out) + '\n')
        import shutil as _shc
        _shc.rmtree(d, ignore_errors=True)
        os.replace(tmp, d)
        _lq_sync_cache_trim()
        try:
            os.remove(d + '.progress')
        except OSError:
            _swallow()
        return True, '已存到服务器'
    except Exception as e:                                   # noqa: BLE001
        import shutil as _shc2
        _shc2.rmtree(d + '.part', ignore_errors=True)
        try:
            import lq_smartedu as _SEe
            _why = str(e) if (isinstance(e, _SEe.SmartEduError) or str(e).startswith('PROTECTED')) else _SEe._why(e)
        except Exception:                                    # noqa: BLE001
            _why = str(e)
        try:
            with open(d + '.progress', 'w', encoding='utf-8') as _pf:
                json.dump({'done': 0, 'total': 0, 'err': _why[:200], 't': time.time()}, _pf)
        except OSError:
            _swallow()
        return False, _why[:160]


def _lq_sync_cache_trim():
    import glob as _gbc
    import shutil as _shc3
    ds = sorted((p for p in _gbc.glob(os.path.join(LQ_SYNC_DIR, 'cache', '*')) if os.path.exists(os.path.join(p, 'index.m3u8'))),
                key=lambda p: os.path.getmtime(os.path.join(p, 'index.m3u8')), reverse=True)
    for p in ds[LQ_SYNC_CACHE_KEEP:]:
        _shc3.rmtree(p, ignore_errors=True)


def _lq_sync_prefetch(mid, aid, owner, ahead=2):
    """后台：把这一课和后面 ahead 课先存到服务器（孩子上课前就备好，平台凭证过期也能放）。"""
    with app.app_context():
        st = _lq_sync_read('m_' + mid)
        ids = [x['id'] for u in st.get('units') or [] for x in u['lessons']]
        k = ids.index(aid) if aid in ids else 0
        for a in ids[k:k + 1 + ahead]:
            _lq_sync_cache_one(a, owner)


def _lq_sync_lookup(aid):
    """课 ID → (课本键, 对应信息, 课所在单元名, 课名)；找不到返回 (None, None, '', '')。"""
    for k, bd in _lq_sync_binds().items():
        st = _lq_sync_read('m_' + (bd or {}).get('mid', ''))
        for u in st.get('units') or []:
            for x in u.get('lessons') or []:
                if x.get('id') == aid:
                    return k, bd, u.get('title', ''), x.get('title', '')
    return None, None, '', ''


def _lq_aiv_signed_mp4(h, hours=6):
    exp = int(time.time()) + hours * 3600
    return url_for('lq_aiv_file', exp=exp, sig=_lq_scp_sig(0, exp, 'aiv:' + h + '.mp4'), name=h + '.mp4')


def _lq_sync_is_protected(aid, owner):
    """这节课是不是平台加密课（密钥在 ndvideo-key，挂着 WAF，服务器 / 本站播放器都解不了）。
    先看存档进度里记过的结论，再看缓存的判定 prot_<课ID>；都没有就取一次 m3u8 开头看密钥地址（不去碰密钥服务本身）。"""
    import lq_smartedu as SE
    import urllib.parse as _upk
    aid = re.sub(r'[^0-9a-fA-F-]', '', aid)[:40]
    try:
        with open(_lq_sync_cache_dir(aid) + '.progress', encoding='utf-8') as f:
            if str((json.load(f) or {}).get('err') or '').startswith('PROTECTED'):
                return True
    except (OSError, ValueError):
        _swallow()
    c = _lq_sync_read('prot_' + aid)
    if 'p' in c:
        return bool(c['p'])
    try:
        cred = _lq_se_cred(owner) or _lq_se_cred(_lq_sync_cred_owner(owner) or 0)
        det = _lq_sync_detail(aid, owner)
        u = ((det.get('videos') or [{}])[0].get('urls') or [''])[0]
        txt = SE.fetch_raw(u, cred, timeout=15).read(200000).decode('utf-8', 'replace')
        if '#EXT-X-STREAM-INF' in txt:
            sub = next(l_.strip() for l_ in txt.splitlines() if l_.strip() and not l_.startswith('#'))
            u = _upk.urljoin(u, sub)
            txt = SE.fetch_raw(u, cred, timeout=15).read(200000).decode('utf-8', 'replace')
        km = re.search(r'URI="([^"]+)"', txt)
        p_ = bool(km and 'ndvideo-key.' in _upk.urljoin(u, km.group(1)))
    except Exception:                                        # noqa: BLE001
        return False
    _lq_sync_write('prot_' + aid, {'p': p_})
    return p_


def _lq_sync_lesson_secs(aid, owner):
    """一节课的视频总时长（秒）：各课时 m3u8 里 #EXTINF 加起来（m3u8 不加密、服务器取得到）；存 dur_<课ID> 下次直接用。取不到按 20 分钟。"""
    import lq_smartedu as SE
    import urllib.parse as _upd2
    key = 'dur_' + re.sub(r'[^0-9a-fA-F-]', '', aid)[:40]
    c = _lq_sync_read(key)
    if c.get('secs'):
        return int(c['secs'])
    total = 0.0
    try:
        cred = _lq_se_cred(owner) or _lq_se_cred(_lq_sync_cred_owner(owner) or 0)
        det = _lq_sync_detail(aid, owner)
        for v in (det.get('videos') or [])[:6]:
            u = (v.get('urls') or [''])[0]
            txt = SE.fetch_raw(u, cred, timeout=15).read(400000).decode('utf-8', 'replace')
            if '#EXT-X-STREAM-INF' in txt:
                sub = next(l_.strip() for l_ in txt.splitlines() if l_.strip() and not l_.startswith('#'))
                txt = SE.fetch_raw(_upd2.urljoin(u, sub), cred, timeout=15).read(400000).decode('utf-8', 'replace')
            total += sum(float(x) for x in re.findall(r'#EXTINF:([0-9.]+)', txt))
    except Exception:                                        # noqa: BLE001
        total = 0
    secs = int(total) if total >= 60 else 1200
    if total >= 60:
        _lq_sync_write(key, {'secs': secs})
    return secs


def _lq_sync_video_urls(aid, owner):
    """播放用的地址：服务器上存过就用存档（不需要平台凭证），没存过走代理。返回 [[地址…]…]；取不到抛异常。"""
    if _lq_sync_cached(aid):
        os.utime(_lq_sync_cached(aid), None)
        exp = int(time.time()) + 6 * 3600
        return [[url_for('lq_sync_local', exp=exp, sig=_lq_scp_sig(0, exp, 'local:' + aid), aid=aid, fname='index.m3u8')]]
    det = _lq_sync_detail(aid, owner)
    return [[_lq_scp_url(owner, u) for u in v['urls']] for v in det['videos']]


@app.route('/lq/scl/<int:exp>/<sig>/<aid>/<fname>')
def lq_sync_local(exp, sig, aid, fname):
    """服务器上存的同步课堂视频（签名、6 小时）。m3u8 里的分片名换成带签名的本地地址。"""
    import hmac as _hml
    from flask import Response, send_file as _sfl
    if exp < time.time() or not _hml.compare_digest(sig, _lq_scp_sig(0, exp, 'local:' + aid)) or not re.fullmatch(r'[\w.]{1,40}', fname):
        return Response('链接无效或已过期', status=403, mimetype='text/plain')
    p = os.path.join(_lq_sync_cache_dir(aid), fname)
    if not os.path.exists(p):
        abort(404)
    if fname.endswith('.m3u8'):
        with open(p, encoding='utf-8') as f:
            txt = f.read()
        mk = lambda n: url_for('lq_sync_local', exp=exp, sig=sig, aid=aid, fname=n)            # noqa: E731
        out = []
        for line in txt.splitlines():
            s_ = line.strip()
            out.append(mk(s_) if s_ and not s_.startswith('#') else re.sub(r'URI="([^"]+)"', lambda m: 'URI="%s"' % mk(m.group(1)), line))
        return Response('\n'.join(out) + '\n', mimetype='application/vnd.apple.mpegurl')
    return _sfl(p, mimetype='video/mp2t' if fname.endswith('.ts') else 'application/octet-stream', max_age=3600)


@app.route('/lockquiz/sync/<key>', methods=['GET', 'POST'])
@login_required
def lq_sync_page(key):
    """课本 ↔ 同步课堂：自动匹配平台上的课 / 贴一节课网址指定 → 拉课表 → 预览播放。"""
    import lq_smartedu as SE
    _lq_guard('global_cfg')
    books = _lq_all_books()
    b = books.get(key)
    if not b:
        abort(404)
    binds = _lq_sync_binds()
    if request.method == 'POST':
        act = request.form.get('act')
        if act == 'catalog':
            _lq_sync_bg(_lq_sync_refresh_catalog)
            flash('正在拉同步课堂的课程目录（约 1 分钟，页面自动刷新）', 'success')
        elif act == 'bind':
            mid = (request.form.get('mid') or '').strip() or SE.lesson_ids(request.form.get('url') or '').get('material')
            mid = re.sub(r'[^0-9a-fA-F-]', '', mid or '')[:40]
            if not mid:
                flash('请从候选里选一门课，或粘贴这本书任意一节同步课的网址（含 teachingmaterialId）', 'danger')
            elif not _lq_se_cred(current_user.id):
                flash('先在「教材目录」页第 1 步保存平台登录凭证', 'danger')
            else:
                title = next((x['title'] for x in _lq_sync_read('catalog').get('items') or [] if x['id'] == mid), '') or mid
                binds[key] = {'mid': mid, 'title': title, 'by': current_user.id}
                set_setting('lq_sync_bind', json.dumps(binds, ensure_ascii=False))
                _lq_sync_bg(_lq_sync_fetch, mid, current_user.id)
                audit('update', 'lockquiz', target='sync', detail='「%s」对应同步课堂「%s」' % (b['title'], title))
                flash('已对应，正在拉这门课的章节和视频列表（页面自动刷新）', 'success')
        elif act == 'fetch' and binds.get(key):
            _lq_sync_bg(_lq_sync_fetch, binds[key]['mid'], current_user.id)
            flash('正在重新拉课表', 'success')
        elif act == 'unbind' and binds.pop(key, None):
            set_setting('lq_sync_bind', json.dumps(binds, ensure_ascii=False))
            flash('已取消对应', 'success')
        return redirect(url_for('lq_sync_page', key=key))
    cat = _lq_sync_read('catalog')
    cands = SE.match_book(cat.get('items') or [], b.get('subject', ''), b.get('grade', ''), b.get('term', '上'),
                          SE.EDITION_HINTS.get(key, ()))[0][:8] if cat.get('items') else []
    bd = binds.get(key)
    st = _lq_sync_read('m_' + bd['mid']) if bd else {}
    running = (bool(cat.get('running')) and time.time() - int(cat.get('started') or 0) < 400) or \
              (bool(st.get('running')) and time.time() - int(st.get('started') or 0) < 400)
    import lq_smartedu as _SEt
    _own = int((bd or {}).get('by') or current_user.id)
    # ★ 2026-10-03「加密课程加个筛选，用户就看得出来」：每节课标 加密 / 可直接播放 / 检测中；还没检测的后台挨个查（只看 m3u8 开头，不碰密钥服务）
    prot, aiv = {}, {}
    _ids = [x['id'] for u in st.get('units') or [] for x in u['lessons']]
    for _a in _ids:
        _c = _lq_sync_read('prot_' + re.sub(r'[^0-9a-fA-F-]', '', _a)[:40])
        prot[_a] = (True if _c.get('p') else False) if 'p' in _c else (False if _lq_sync_cached(_a) else None)
    for u in st.get('units') or []:
        for x in u['lessons']:
            aiv[x['id']] = _lq_aiv_state(_lq_aiv_key(key, x['title'])).get('status', '')
    _scan = _lq_sync_read('protscan_' + key)
    if bd and any(v is None for v in prot.values()) and not (_scan.get('running') and time.time() - float(_scan.get('t') or 0) < 900) \
            and _lq_sync_cred_owner(_own):
        _lq_sync_write('protscan_' + key, {'running': True, 't': time.time()})

        def _scan_job(ids=_ids, own=_own, k=key):
            with app.app_context():
                for _a in ids:
                    if 'p' not in _lq_sync_read('prot_' + re.sub(r'[^0-9a-fA-F-]', '', _a)[:40]) and not _lq_sync_cached(_a):
                        _lq_sync_is_protected(_a, own)
                _lq_sync_write('protscan_' + k, {'running': False, 't': time.time()})
        _lq_sync_bg(_scan_job)
    return render_template('lockquiz/sync.html', key=key, book=b, bind=bd, st=st, cat=cat, cands=cands, running=running,
                           prot=prot, aiv=aiv,
                           has_cred=bool(_lq_se_cred(current_user.id)),
                           thumb=lambda u: _lq_scp_url(_own, u) if u and _SEt.MEDIA_HOST_RE.match(u) else '')


@app.route('/lockquiz/sync/play/<aid>')
@login_required
def lq_sync_play(aid):
    """家长预览一节同步课（弹窗里打开）。"""
    _lq_guard('global_cfg')
    try:
        vids, err = _lq_sync_video_urls(aid, current_user.id), ''      # 服务器上存过就放存档
        title = (_lq_sync_read('d_' + re.sub(r'[^0-9a-fA-F-]', '', aid)[:40]) or {}).get('title', '')
    except Exception as e:                                 # noqa: BLE001
        vids, err, title = [], str(e)[:200], ''
    # ★ 2026-09-29「加上一键播放」：list = 这一串课的 ID（一个单元 / 整本），放完自动接下一节
    lst = [x for x in re.sub(r'[^0-9a-fA-F,-]', '', request.args.get('list') or '').split(',') if x][:200]
    pos = lst.index(aid) if aid in lst else -1
    nxt = url_for('lq_sync_play', aid=lst[pos + 1], list=','.join(lst), modal=request.args.get('modal') or None) \
        if 0 <= pos < len(lst) - 1 else ''
    cached = bool(_lq_sync_cached(aid))
    if not cached and request.args.get('live') and _lq_sync_is_protected(aid, _lq_sync_cred_owner(current_user.id) or current_user.id):
        # ★ 2026-10-01 现场：点「不等了，直接在线播放」又报密钥 400 —— 加密课在线播放同样解不了密，直接给「在国家平台打开」
        vids = []
        _force_prot = True
    else:
        _force_prot = False
    if not cached and not request.args.get('live'):
        vids = []                                            # 先存到服务器再放（进度见页面）；?live=1 = 直接在线播放（边播边代取）
    _pf = ''
    try:
        with open(_lq_sync_cache_dir(aid) + '.progress', encoding='utf-8') as _f9:
            _pf = (json.load(_f9) or {}).get('err') or ''
    except (OSError, ValueError):
        _swallow()
    _mid9 = next((bd_.get('mid') for bd_ in _lq_sync_binds().values()
                  if aid in [x['id'] for u in (_lq_sync_read('m_' + bd_.get('mid', '')).get('units') or []) for x in u['lessons']]), '')
    platform_url = 'https://basic.smartedu.cn/syncClassroom/classActivity?activityId=%s%s' % (aid, ('&teachingmaterialId=' + _mid9) if _mid9 else '')
    _prot = _pf.startswith('PROTECTED') or _force_prot
    aiv_mp4, aiv_why = '', ''
    if _prot:
        # ★ 2026-10-03「加密课程直接识别后使用 AI 老师讲解，这样就不影响了」：加密课直接放 AI 老师视频（有就放、没有就开始生成），平台入口保留
        _bk, _bd, _ut, _lt = _lq_sync_lookup(aid)
        if _bk:
            _hv = _lq_aiv_key(_bk, _lt)
            _sv = _lq_aiv_state(_hv)
            if _sv.get('status') == 'done' and os.path.exists(os.path.join(LQ_AIV_DIR, _hv + '.mp4')):
                aiv_mp4 = _lq_aiv_signed_mp4(_hv)
                vids = [[aiv_mp4]]
                title = 'AI 老师 · ' + (title or _lt)
            else:
                _, aiv_why = _lq_aiv_for(_bk, _lt, _ut)
    return render_template('lockquiz/sync_play.html', title=title or '同步课堂', vids=vids, err=err if (cached or request.args.get('live')) else '',
                           platform_url=platform_url, protected=_prot and not aiv_mp4, aiv_mp4=aiv_mp4, aiv_why=aiv_why,
                           next_url=nxt, pos=pos, total=len(lst), diag_url=url_for('lq_sync_diag', aid=aid),
                           cache_url='' if cached or request.args.get('live') else url_for('lq_sync_cache_api', aid=aid),
                           live_url=url_for('lq_sync_play', aid=aid, list=request.args.get('list') or None, live=1))


@app.route('/lockquiz/sync/cache/<aid>', methods=['GET', 'POST'])
@login_required
def lq_sync_cache_api(aid):
    """★ 2026-09-30 现场：「同步课堂视频点开转圈一会就没反应」—— 边播边从平台代取，每个视频分片都要占住服务器一个工作进程等平台慢慢回，
    几个分片一起取就把服务器占满，播放器一直转圈。改成：没存过的课先在后台整节下载到服务器（不占网页进程），播放页显示进度，存好了再放本地文件。
    POST = 开始存（已在存就不重复）；GET = 进度 {cached, running, done, total, err}。"""
    _lq_guard('global_cfg')
    aid = re.sub(r'[^0-9a-fA-F-]', '', aid)[:40]
    d = _lq_sync_cache_dir(aid)
    if _lq_sync_cached(aid):
        return jsonify(ok=True, cached=True)
    try:
        with open(d + '.progress', encoding='utf-8') as f:
            pg = json.load(f)
    except (OSError, ValueError):
        pg = {}
    running = bool(pg) and not pg.get('err') and time.time() - float(pg.get('t') or 0) < 120
    if request.method == 'POST' and not running:
        owner = _lq_sync_cred_owner(current_user.id) or current_user.id
        try:
            os.makedirs(os.path.dirname(d), exist_ok=True)
            with open(d + '.progress', 'w', encoding='utf-8') as f:
                json.dump({'done': 0, 'total': 0, 'err': '', 't': time.time()}, f)
        except OSError:
            _swallow()

        def _job():
            with app.app_context():
                _lq_sync_cache_one(aid, owner)
        threading.Thread(target=_job, daemon=True).start()
        return jsonify(ok=True, cached=False, running=True, done=0, total=0, err='')
    return jsonify(ok=True, cached=False, running=running, done=int(pg.get('done') or 0), total=int(pg.get('total') or 0),
                   err=pg.get('err') or '')


@app.route('/lockquiz/sync/diag/<aid>')
@login_required
def lq_sync_diag(aid):
    """★ 2026-09-29 现场：「点击播放弹窗加载半天没有播放」—— 一步步试给家长看卡在哪：课的详情 → 视频列表（m3u8）→ 密钥 → 第一个分片。"""
    import lq_smartedu as SE
    import urllib.parse as _upd
    _lq_guard('global_cfg')
    steps = []

    def run(name, fn):
        t0 = time.time()
        try:
            r = fn()
            steps.append({'step': name, 'ok': True, 'ms': int((time.time() - t0) * 1000), 'info': r})
            return r
        except Exception as e:                               # noqa: BLE001
            steps.append({'step': name, 'ok': False, 'ms': int((time.time() - t0) * 1000),
                          'info': SE._why(e) if not isinstance(e, SE.SmartEduError) else str(e)})
            return None
    if _lq_sync_cached(aid):
        steps.append({'step': '服务器存档', 'ok': True, 'ms': 0, 'info': '这节课已存在服务器上，播放不需要连平台'})
        return jsonify(ok=True, steps=steps)
    cred = _lq_se_cred(_lq_sync_cred_owner(current_user.id) or current_user.id)
    if not cred:
        return jsonify(ok=True, steps=[{'step': '平台凭证', 'ok': False, 'ms': 0, 'info': '没有保存过智慧教育平台登录凭证'}])
    det = run('取课的详情', lambda: SE.sync_detail(aid, cred))
    if steps and steps[-1]['ok']:
        steps[-1]['info'] = '找到 %d 个视频' % len(SE.parse_videos(det) or [])      # 原来直接把整份详情丢给页面，显示成 [object Object]
    vids = SE.parse_videos(det) if det else []
    if det is not None and not vids:
        steps.append({'step': '找视频', 'ok': False, 'ms': 0, 'info': '详情里没有 m3u8 视频地址'})
    if vids:
        u = vids[0]['urls'][0]
        txt = run('取视频列表（m3u8）', lambda: SE.fetch_raw(u, cred, timeout=15).read(200000).decode('utf-8', 'replace'))
        if txt:
            lines = [l_.strip() for l_ in txt.splitlines() if l_.strip()]
            steps[-1]['info'] = '共 %d 行，%s' % (len(lines), '有加密密钥' if 'EXT-X-KEY' in txt else '没加密')
            key = re.search(r'URI="([^"]+)"', txt)
            if key:
                _ku = _upd.urljoin(u, key.group(1))
                _ks = _upd.urlsplit(_ku)
                steps.append({'step': '密钥地址', 'ok': True, 'ms': 0, 'info': '%s://%s%s' % (_ks.scheme, _ks.netloc, (_ks.path or '')[:50])})
                if 'ndvideo-key.' in _ku:
                    # 平台密钥服务挂着 WAF（只放行平台自己的网页）—— 诊断也不去碰它，直接下结论
                    steps.append({'step': '结论', 'ok': False, 'ms': 0,
                                  'info': '这节课是平台加密课，密钥只给平台自己的播放器：请点「在国家平台打开这节课」看（这不是故障，修不了也不该绕）'})
                    _lq_sync_write('prot_' + re.sub(r'[^0-9a-fA-F-]', '', aid)[:40], {'p': True})
                else:
                    run('取解密密钥', lambda: '%d 字节' % len(SE.fetch_raw(_ku, cred, timeout=15).read(64)))
            seg = next((l_ for l_ in lines if not l_.startswith('#')), None)
            if seg:
                run('取第一个视频分片', lambda: '%d KB' % (len(SE.fetch_raw(_upd.urljoin(u, seg), cred, timeout=20).read(3 << 20)) // 1024))
    return jsonify(ok=True, steps=steps)


def _lq_sync_api(dev, cfg, m, act, d):
    """网页答题 act = sc_units / sc_start / sc_finish（孩子「看课」分区）。"""
    import random as _rsc
    import lq_textbooks as _TB
    import lq_questions as LQQ
    binds, books = _lq_sync_binds(), _lq_all_books()
    mb = _lq_member_books(m)
    if act == 'sc_units':
        out, why = [], []
        _daily_on = _lq_daily_on()
        if not mb:
            why.append('还没给%s设课本：请爸爸妈妈在「家庭答题 → 设备」里给这个孩子填地区（自动用当地课本）或选课本' % m.get('name', ''))
        for subj, bc in mb.items():
            k = bc.get('book')
            b = books.get(k)
            # ★ 2026-10-25「AI 老师视频的课程也可以；需要自动生成，每天课程不一样，根据系统的书本出」：每本书先给「今日 AI 老师课」——
            #   和每天出题一样按课本进度找正在学的单元，每天讲其中一份；不依赖同步课堂有没有对上
            dly = None
            if _daily_on and b:
                _tg = _lq_daily_target(m, bc)
                if _tg:
                    _dg = _lq_daily_get(*_tg)
                    dly = {k2: _dg.get(k2) for k2 in ('status', 'why', 'part', 'parts', 'unit', 'secs')}
            if binds.get(k):
                bd = binds.get(k)
            else:                                            # 没对应就自动对应（★ 2026-10-25 对应不上把原因带回去，孩子页写清楚）
                bd, _w = _lq_sync_autobind(k, dev.owner_id) if k else (None, '没选课本')
                if not bd and not dly:
                    why.append('%s：%s' % (subj, _w))
            if not bd or not b:
                if dly:
                    out.append({'book': k, 'subject': subj, 'title': b['title'], 'units': [], 'daily': dly})
                continue
            st = _lq_sync_read('m_' + bd['mid'])
            if not st.get('units'):                          # 课表还没拉到：没在拉就（重新）拉，上次失败的过 30 分钟再试
                if not (st.get('running') and time.time() - int(st.get('started') or 0) < 400) and \
                        (not st.get('err') or time.time() - int(st.get('started') or 0) > 1800):
                    _lq_sync_bg(_lq_sync_fetch, bd['mid'], int(bd.get('by') or dev.owner_id))
                if not dly:
                    why.append('%s：%s' % (subj, ('课表没拉下来（%s），系统会自动再试' % st['err'][:60]) if st.get('err')
                                           else '正在从平台拉「%s」的课表，过一两分钟再点「看课」' % bd.get('title', '')[:30]))
            with _LQ_ENGINE_LOCK:
                LQQ.PROGRESS = LQR.progress_value(m.get('progress') or 'auto', get_local_now().date())
                try:
                    learned, _ah = _TB.unit_sets(k, LQQ.book_page(bc, k), 0)
                except Exception:                           # noqa: BLE001
                    learned = []
            cur = learned[-1].get('title') if learned else ''
            units = [{'title': u['title'], 'lessons': [dict(x, cur=bool(cur) and (_lq_title_match(x['title'], cur) or _lq_title_match(u['title'], cur)))
                                                       for x in u['lessons']]} for u in st.get('units') or []]
            if units or dly:
                out.append({'book': k, 'subject': subj, 'title': b['title'], 'units': units, 'daily': dly})
        return jsonify(ok=True, books=out, why=why, points=int(get_setting('lq_sync_points', '5') or 5))
    if act == 'sc_start' and str(d.get('aid') or '') == 'daily':
        # ★ 2026-10-25 今日 AI 老师课：本页直接放（服务器上的 MP4），看完 8 成做小测（今天讲的单词 / 句子 / 生字，或 AI 出的 3 道题）
        k = str(d.get('book') or '')
        bc = next((v for v in mb.values() if v.get('book') == k), None)
        _tg = _lq_daily_target(m, bc) if bc else None
        if not _tg:
            return _lq_api_err('没有这节课')
        _dg = _lq_daily_get(*_tg)
        if _dg.get('status') != 'done':
            return _lq_api_err(_dg.get('why') or '今天的课还在准备，过一会儿再点')
        b, unit = _tg[1], _tg[2]
        qs = LQR.lesson_quiz(_dg['pk']['sub_unit'], b['subject'], _rsc.Random()) if _dg.get('pk') else []
        for it in (_dg.get('items') or [])[:3]:
            qs.append({'kind': 'item', 't': it['t'], 'say': '', 'lang': 'zh-CN', 'o': list(it['o']), 'a': it['a'], 'e': it.get('e', '')})
        import uuid as _uudl
        sid = _uudl.uuid4().hex
        os.makedirs(LQ_READ_SESS, exist_ok=True)
        with open(_lq_read_sess_path(sid), 'w', encoding='utf-8') as f:
            json.dump({'kind': 'sc', 'dev': dev.id, 'member': m['name'], 'book': k, 'unit': unit.get('title', ''), 'qs': qs,
                       'started': time.time(), 'min_s': 0, 'done': False, 'platform': False, 'dur': float(_dg.get('secs') or 0), 'daily': True},
                      f, ensure_ascii=False)
        _exp = int(time.time()) + 6 * 3600
        _nm = 'd%s.mp4' % _dg['h']
        return jsonify(ok=True, sid=sid, daily=True, platform=False, videos=[],
                       title='今日 AI 老师课 · %s%s' % (unit.get('title', ''), ('（第 %d / %d 课）' % (_dg['part'], _dg['parts'])) if _dg['parts'] > 1 else ''),
                       aiv_url=url_for('lq_aiv_file', exp=_exp, sig=_lq_scp_sig(0, _exp, 'aiv:' + _nm), name=_nm),
                       quiz=[{'kind': q['kind'], 't': q['t'], 'say': q['say'], 'lang': q['lang'], 'o': q['o']} for q in qs])
    if act == 'sc_start':
        k, aid = str(d.get('book') or ''), str(d.get('aid') or '')
        bd, b = binds.get(k), books.get(k)
        if not bd or not b or k not in [v.get('book') for v in mb.values()]:
            return _lq_api_err('没有这节课')
        st = _lq_sync_read('m_' + bd['mid'])
        hit = next(((u, x) for u in st.get('units') or [] for x in u['lessons'] if x['id'] == aid), None)
        if hit is None:
            return _lq_api_err('没有这节课')
        owner = int(bd.get('by') or dev.owner_id)
        # ★ 2026-09-30 用户定：平台加密课（密钥服务有 WAF，服务器取不到）→ 孩子「跳平台看 + 按课时长计时」：
        #   服务器上存过档的照旧在本页放；没存档的一律给平台地址 + 这节课的时长（取 m3u8 把各段时长加起来，取不到按 20 分钟），
        #   看满 8 成时长才能做小测，服务器按自己的计时核对（孩子页面关了再开不算数）。
        unit = _lq_sync_unit_for(b, hit[1]['title'], hit[0]['title'])
        _aiv_url, _aiv_why = '', ''
        _plat = not _lq_sync_cached(aid)
        if _plat:
            _vids = []
            _dur = _lq_sync_lesson_secs(aid, owner)
            # ★ 2026-10-01 用户定：平台里打不开的（加密课）→ 也给一个「AI 老师视频」，孩子在本页就能看、能计时；这本书读过目录才生成得出
            # AI 老师视频：这本书读过目录（有字词 / 句子 / 题型 / 要点）就能生成；完全空目录的（只有书名）才跳过
            if unit and (unit.get('chars') or unit.get('words') or unit.get('sents') or unit.get('read') or unit.get('topics') or b.get('subject') == '英语'):
                _hv = _lq_aiv_key(k, hit[1]['title'])
                _sv = _lq_aiv_state(_hv)
                if _sv.get('status') == 'done' and os.path.exists(os.path.join(LQ_AIV_DIR, _hv + '.mp4')):
                    _exp = int(time.time()) + 6 * 3600
                    _aiv_url = url_for('lq_aiv_file', exp=_exp, sig=_lq_scp_sig(0, _exp, 'aiv:' + _hv + '.mp4'), name=_hv + '.mp4')
                else:
                    _, _aiv_why = _lq_aiv_for(k, hit[1]['title'], hit[0]['title'])
        else:
            try:
                _vids = _lq_sync_video_urls(aid, owner)      # 服务器上存过就放存档（平台凭证过期也能看）
            except Exception as e:                         # noqa: BLE001
                return _lq_api_err('这节课的视频取不到：%s（请爸爸妈妈在「教材目录 → 保存平台凭证」重新保存一次）' % str(e)[:120])
            _dur = 0
            _lq_sync_bg(_lq_sync_prefetch, bd['mid'], aid, owner)
        qs = LQR.lesson_quiz(unit, b['subject'], _rsc.Random()) if unit else []
        import uuid as _uusc
        sid = _uusc.uuid4().hex
        os.makedirs(LQ_READ_SESS, exist_ok=True)
        with open(_lq_read_sess_path(sid), 'w', encoding='utf-8') as f:
            json.dump({'kind': 'sc', 'dev': dev.id, 'member': m['name'], 'book': k, 'unit': hit[1]['title'], 'qs': qs,
                       'started': time.time(), 'min_s': 0, 'done': False, 'platform': _plat, 'dur': _dur}, f, ensure_ascii=False)
        return jsonify(ok=True, sid=sid, title='%s · %s' % (hit[0]['title'], hit[1]['title']),
                       videos=_vids, platform=_plat, dur=_dur, aiv_url=_aiv_url, aiv_why=_aiv_why,
                       platform_url='https://basic.smartedu.cn/syncClassroom/classActivity?activityId=%s&teachingmaterialId=%s' % (aid, bd['mid']),
                       quiz=[{'kind': q['kind'], 't': q['t'], 'say': q['say'], 'lang': q['lang'], 'o': q['o']} for q in qs])
    if act == 'sc_finish':
        return _lq_lesson_finish(dev, m, d, 'sc')
    return _lq_api_err('未知动作')


# ─────────────── 家庭答题 · 教材目录导入 / 地区默认课本（2026-09-25） ───────────────
def _lq_book_view(b, topic_names):
    """课本 → 家长看的内容（2026-09-27 现场：「课本导入的、AI 识别的，都需要给家长展示出来」）。
    各科存法不一样（单词「英=中@页」串、生字「字拼音」串、句子 / 古诗 / 多音字 / 常识题元组、导入课本的题目），统一成
    [{title, page, topics:[题型名], rows:[(栏目, 内容)]}]。"""
    out = []
    for u in (b or {}).get('units') or []:
        rows = []
        w = u.get('words')
        if isinstance(w, str) and w.strip():
            ws = [x.split('@')[0] for x in w.split(';') if x.strip()]
            rows.append(('单词 %d 个' % len(ws), '、'.join(x.replace('=', ' ') for x in ws[:80])))
        if u.get('sents'):
            rows.append(('常用句 %d 句' % len(u['sents']), '；'.join('%s（%s）' % (a, z) for a, z in list(u['sents'])[:20])))
        c = u.get('chars')
        if isinstance(c, str) and c.strip():
            cs = c.split()
            rows.append(('生字 %d 个' % len(cs), '、'.join(cs[:120])))
        if u.get('reads'):
            rows.append(('多音字 %d 组' % len(u['reads']), '、'.join('%s（%s 读 %s）' % (r[0], r[1], r[2]) for r in list(u['reads'])[:20])))
        if u.get('poems'):
            rows.append(('古诗 %d 首' % len(u['poems']), '、'.join('《%s》%s' % (p[0], p[1]) for p in u['poems'])))
        if u.get('facts'):
            rows.append(('课文常识题 %d 道' % len(u['facts']), '；'.join('%s → %s' % (f[0], f[1]) for f in list(u['facts'])[:10])))
        if u.get('read'):
            rows.append(('跟读句子 %d 句' % len(u['read']), '；'.join(r.get('s', '') for r in u['read'][:10]) + (' ……' if len(u['read']) > 10 else '')))
        if u.get('items'):
            rows.append(('题目 %d 道' % len(u['items']), '；'.join('%s → %s' % (it.get('t', ''), it.get('a', '')) for it in u['items'][:12])
                         + (' ……' if len(u['items']) > 12 else '')))
        out.append({'title': u.get('title', ''), 'page': u.get('page', ''),
                    'topics': [topic_names.get(t, t) for t in u.get('topics') or []], 'rows': rows})
    return out


@app.route('/lockquiz/books', methods=['GET', 'POST'])
@login_required
def lq_books():
    """★ 现场：「题库需要可以切换别的省份、市区、县来出题目」。内置三本（家长拍目录录入的人教/PEP/统编三上）；
    别的版本在这里用 CSV 导入目录（单元+起始页+内置题型）和单元题目；再按地区设默认课本（县 > 市 > 省）。"""
    _lq_guard('global_cfg')
    import lq_textbooks as _TB
    if request.method == 'POST':
        act = request.form.get('act')
        if act in ('import_books', 'import_items'):
            f = request.files.get('file')
            text = LQR.decode_csv(f.read(2 * 1024 * 1024)) if f else None
            if not text:
                flash('请选择 CSV 文件（Excel「另存为 CSV」即可）', 'danger')
                return redirect(url_for('lq_books'))
            existing = {b.title: b for b in LqBook.query.all()}
            if act == 'import_books':
                parsed, errs = LQR.parse_book_csv(text, set(_TB.TOPIC_NAMES))
                for title, data in parsed.items():
                    old = existing.get(title)
                    if old is not None:               # 重导同名课本：同名单元保留原来导入的题目
                        _old_items = {u['title']: u.get('items') for u in json.loads(old.data_json or '{}').get('units', [])}
                        for u in data['units']:
                            if _old_items.get(u['title']):
                                u['items'] = _old_items[u['title']]
                        old.data_json = json.dumps(data, ensure_ascii=False)
                        old.subject, old.grade, old.term = data['subject'], data['grade'], data['term']
                    else:
                        db.session.add(LqBook(title=title, subject=data['subject'], grade=data['grade'], term=data['term'],
                                              data_json=json.dumps(data, ensure_ascii=False), is_active=True,
                                              created_by_id=current_user.id))
                _msg = '导入目录：%d 本课本' % len(parsed)
            else:
                books = {t: json.loads(b.data_json) for t, b in existing.items()}
                n, errs = LQR.parse_item_csv(text, books)
                for t, data in books.items():
                    existing[t].data_json = json.dumps(data, ensure_ascii=False)
                _msg = '导入单元题目：%d 道' % n
            db.session.commit()
            audit('import', 'lockquiz', target='books', detail=_msg + ('；%d 行有问题' % len(errs) if errs else ''))
            if errs:
                flash(_msg + '。以下行没导入：' + '；'.join(errs[:8]) + ('……' if len(errs) > 8 else ''), 'warning')
            else:
                flash(_msg + '。', 'success')
        elif act == 'ai_shots':
            imgs = []
            for f in request.files.getlist('shots')[:12]:
                raw = f.read(10 * 1024 * 1024)
                try:
                    imgs.append(_lq_img_b64(raw))
                except Exception:                           # noqa: BLE001
                    _swallow()
            if not imgs:
                flash('请选择课本截图（目录页、生字表 / 单词表那几页）', 'danger')
            else:
                _lq_start_book_job(current_user.id, '截图 %d 张' % len(imgs), images=imgs)
                flash('已交给 AI 读 %d 张截图，大约一两分钟后刷新看草稿' % len(imgs), 'success')
        elif act == 'ai_pdf':
            f = request.files.get('pdf')
            head = f.read(5) if f else b''
            if head != b'%PDF-':
                flash('请选择 PDF 文件', 'danger')
            else:
                import uuid as _upd
                fid = _upd.uuid4().hex
                d = os.path.join(LQ_BOOK_DIR, str(current_user.id))
                os.makedirs(d, exist_ok=True)
                path = os.path.join(d, fid + '.pdf')
                with open(path, 'wb') as out:
                    out.write(head)
                    for chunk in iter(lambda: f.read(1 << 20), b''):
                        out.write(chunk)
                did = _lq_start_book_job(current_user.id, 'PDF：%s' % (f.filename or '')[:60], pdf_path=path)
                with open(os.path.join(d, fid + '.json'), 'w', encoding='utf-8') as mf:
                    json.dump({'id': fid, 'name': (f.filename or '课本.pdf')[:80], 'size': os.path.getsize(path),
                               'uploaded': get_local_now().strftime('%Y-%m-%d %H:%M'), 'draft': did}, mf, ensure_ascii=False)
                audit('import', 'lockquiz', target='textbook:%s' % fid, detail='上传课本 PDF %s' % (f.filename or '')[:60])
                flash('已上传，AI 正在读目录和字表 / 单词表那几页，大约一两分钟后刷新看草稿', 'success')
        elif act in ('ai_confirm', 'ai_discard'):
            d = _lq_draft_load(request.form.get('did'))
            if d is None or d.get('owner') != current_user.id:
                flash('草稿不存在或已过期', 'danger')
            elif act == 'ai_discard':
                try:
                    os.remove(_lq_draft_path(d['id']))
                except OSError:
                    _swallow()
                flash('已放弃这份草稿', 'success')
            elif not d.get('book'):
                flash('这份草稿没读出课本，不能导入', 'danger')
            else:
                data = d['book']
                old = LqBook.query.filter_by(title=data['title']).first()
                if old is not None:                         # 同名课本：单元按标题合并，原来导入的题目保留、去重
                    _old = {u['title']: u.get('items') or [] for u in json.loads(old.data_json or '{}').get('units', [])}
                    for u in data['units']:
                        _seen = {it['t'] for it in u.get('items') or []}
                        u['items'] = (u.get('items') or []) + [it for it in _old.get(u['title'], []) if it['t'] not in _seen]
                    old.data_json = json.dumps(data, ensure_ascii=False)
                    old.subject, old.grade, old.term, old.is_active = data['subject'], data['grade'], data['term'], True
                else:
                    db.session.add(LqBook(title=data['title'], subject=data['subject'], grade=data['grade'], term=data['term'],
                                          data_json=json.dumps(data, ensure_ascii=False), is_active=True, created_by_id=current_user.id))
                db.session.commit()
                d['status'] = 'imported'
                _lq_draft_save(d)
                audit('import', 'lockquiz', target='books', detail='AI 生成教材目录导入「%s」' % data['title'])
                flash('已导入「%s」：%d 个单元，%d 个生字、%d 个单词变成了题目。设备页的课本下拉里就能选了。'
                      % (data['title'], len(data['units']), data.get('n_chars', 0), data.get('n_words', 0)), 'success')
        elif act in ('lib_toc', 'lib_del'):                 # ★ 2026-09-28 服务器课本库：重新读目录 / 删除
            meta, pdfp = _lq_pdf_meta(current_user.id, request.form.get('fid'))
            if meta is None:
                flash('课本库里没有这本书', 'danger')
            elif act == 'lib_toc':
                if _lq_hw_cfg() is None:
                    flash('还没配置看图的 AI：家庭答题 → 全局设置 → AI 改作业（阿里百炼 / 通义），配好再点', 'danger')
                elif (_lq_draft_load(meta.get('draft') or '') or {}).get('status') == 'running':
                    flash('这本正在读，等一两分钟', 'info')
                else:
                    meta['draft'] = _lq_start_book_job(current_user.id, 'PDF：%s（课本库重新读）' % re.sub(r'\.pdf$', '', meta.get('name') or '')[:50],
                                                       pdf_path=pdfp)
                    _lq_pdf_meta_save(current_user.id, meta)
                    flash('已交给 AI 读「%s」的目录，一两分钟后在上面「AI 读出来的草稿」里确认导入' % meta.get('name', ''), 'success')
            else:
                import shutil as _shl
                for _pp in (pdfp, pdfp[:-4] + '.json'):
                    try:
                        os.remove(_pp)
                    except OSError:
                        _swallow()
                _shl.rmtree(os.path.join(LQ_PAGE_CACHE, meta['id']), ignore_errors=True)
                audit('delete', 'lockquiz', target='textbook:%s' % meta['id'], detail='从服务器课本库删除「%s」' % meta.get('name', ''))
                flash('已从服务器删除「%s」（教材目录和审过的题不受影响）' % meta.get('name', ''), 'success')
        elif act == 'sync_autobind':                           # ★ 2026-09-29 一键全部自动对应同步课堂
            _st_ab = _lq_sync_read('autobind')
            if _st_ab.get('running') and time.time() - int(_st_ab.get('started') or 0) < 600:
                flash('正在自动对应，稍等一两分钟刷新', 'info')
            elif not _lq_sync_cred_owner(current_user.id):
                flash('先在上面第 1 步保存智慧教育平台登录凭证，再点一键对应', 'danger')
            else:
                _lq_sync_bg(_lq_sync_autobind_all, current_user.id)
                flash('已开始一键自动对应：先拉同步课堂目录（第一次约 1 分钟），再给每本课本对应、拉课表。稍后刷新看结果', 'success')
        elif act == 'se_cred':
            import lq_smartedu as SE
            try:
                cred = SE.parse_credential(request.form.get('cred'))
                cred['saved'] = get_local_now().strftime('%Y-%m-%d %H:%M')
                set_setting('lq_smartedu_cred:%d' % current_user.id, json.dumps(cred))
                set_setting('lq_se_refresh:%d' % current_user.id, '')
                _exp9 = SE.cred_expires(cred)
                flash('已保存平台登录凭证%s%s' % (
                    ('，%s 到期' % datetime.fromtimestamp(_exp9).strftime('%m-%d %H:%M')) if _exp9 else '',
                    ('；带了刷新令牌，快到期时系统会自动续期' if cred.get('refresh_token') else
                     '（这次没带刷新令牌：用新书签再保存一次，以后就能自动续期）') if cred['mac_key']
                    else '（没有 mac_key：平台可能不认，建议用说明里的命令整行复制）'), 'success')
            except SE.SmartEduError as e:
                flash(str(e), 'danger')
        elif act == 'se_catalog':
            import lq_smartedu as SE
            _c9 = _lq_se_catalog()
            _why9 = SE.probe()                                 # 先试一下能不能连上平台：连不上马上说，不让人干等
            if _why9:
                _c9.update(err=_why9, err_at=get_local_now().strftime('%Y-%m-%d %H:%M'), running=False)
                _lq_se_write_catalog(_c9)
                flash('服务器连不上智慧教育平台：%s' % _why9, 'danger')
            elif _c9.get('running') and time.time() - int(_c9.get('started') or 0) < 330:
                flash('已经在拉了（%s），页面会自动刷新' % (_c9.get('progress') or ''), 'info')
            elif app.config.get('LQ_HW_SYNC'):
                _lq_se_refresh_catalog()
            else:
                import threading as _thse
                _thse.Thread(target=_lq_se_refresh_catalog, daemon=True).start()
                flash('能连上平台，正在拉课本目录（页面每 5 秒自动刷新，显示进度）', 'success')
        elif act == 'se_probe':
            import lq_smartedu as SE
            _u9 = (request.form.get('lesson_url') or '').strip()
            _ids9 = SE.lesson_ids(_u9)
            if not (_ids9.get('activity') or _ids9.get('material') or _ids9.get('tags')):
                flash('请粘贴同步课堂一节课的网址（含 activityId），或课程列表页网址（含 defaultTag）', 'danger')
            elif not _lq_se_cred(current_user.id):
                flash('先在第 1 步保存平台登录凭证', 'danger')
            else:
                _uid9 = current_user.id

                def _run_probe():
                    with app.app_context():
                        _p = os.path.join(LQ_SE_DIR, 'probe_%d.json' % _uid9)
                        os.makedirs(LQ_SE_DIR, exist_ok=True)
                        with open(_p, 'w', encoding='utf-8') as f:
                            json.dump({'running': True, 'url': _u9, 'started': int(time.time())}, f)
                        try:
                            ids, rows = SE.probe_lesson(_u9, _lq_se_cred(_uid9))
                            out = {'running': False, 'url': _u9, 'ids': ids, 'rows': rows, 'at': get_local_now().strftime('%Y-%m-%d %H:%M')}
                        except Exception as e:                      # noqa: BLE001
                            out = {'running': False, 'url': _u9, 'error': str(e)[:200]}
                        with open(_p, 'w', encoding='utf-8') as f:
                            json.dump(out, f, ensure_ascii=False)
                if app.config.get('LQ_HW_SYNC'):
                    _run_probe()
                else:
                    import threading as _thpr
                    _thpr.Thread(target=_run_probe, daemon=True).start()
                flash('正在探测（每个地址试三个镜像，约 1～2 分钟），页面会自动刷新', 'success')
        elif act == 'se_download':
            import lq_smartedu as SE
            ids = [i for i in request.form.getlist('se_id') if SE.content_id(i)]
            ids += [SE.content_id(u) for u in re.split(r'[\s,，]+', request.form.get('se_urls') or '') if SE.content_id(u)]
            ids = list(dict.fromkeys(i.lower() for i in ids))[:10]
            if not _lq_se_cred(current_user.id):
                flash('先在第 1 步保存平台登录凭证', 'danger')
            elif not ids:
                flash('先勾选要下载的课本，或粘贴课本页面网址', 'danger')
            else:
                _auto = bool(request.form.get('se_ai'))
                if app.config.get('LQ_HW_SYNC'):
                    _lq_se_run(current_user.id, ids, _auto)
                else:
                    import threading as _thse2
                    _thse2.Thread(target=_lq_se_run, args=(current_user.id, ids, _auto), daemon=True).start()
                audit('import', 'lockquiz', target='smartedu', detail='从智慧教育平台下载课本 %d 本' % len(ids))
                flash('已开始下载 %d 本（一本一本来），下面「下载记录」里看进度' % len(ids), 'success')
        elif act in ('toggle', 'delete'):
            b = LqBook.query.get_or_404(request.form.get('bid', type=int))

            if act == 'toggle':
                b.is_active = not b.is_active
                _msg = '已%s「%s」' % ('启用' if b.is_active else '停用', b.title)
            else:
                _msg = '已删除「%s」' % b.title
                db.session.delete(b)
            db.session.commit()
            audit('update', 'lockquiz', target='books', detail=_msg)
            flash(_msg, 'success')
        elif act in ('rule_add', 'rule_del'):
            try:
                rules = json.loads(get_setting('lq_region_books', '[]') or '[]')
            except ValueError:
                rules = []
            _all = dict(_TB.BOOKS, **_lq_load_books())
            if act == 'rule_add':
                rg, bk = (request.form.get('region') or '').strip()[:40], request.form.get('book') or ''
                if bk.startswith('se:'):
                    # ★ 2026-10-01「地区默认课本应该用搜出来的教材，而不是固定的」（按推荐 A）：选的是平台目录里的书 ——
                    #   系统里还没有就建一本空目录课本挂上，并后台下载这本书的 PDF（下好、读完目录后单元补进同一本）
                    bk, _why = _lq_book_from_platform(bk[3:], current_user.id)
                    if not bk:
                        flash(_why, 'danger')
                        return redirect(url_for('lq_books'))
                    _all = dict(_TB.BOOKS, **_lq_load_books())
                if rg and bk in _all:
                    _nb = _all[bk]
                    # 同一地区、同一年级同一科只留一条（后设的覆盖）
                    rules = [r for r in rules if not (r.get('region') == rg and r.get('book') in _all
                                                      and _all[r['book']]['grade'] == _nb['grade']
                                                      and _all[r['book']]['subject'] == _nb['subject'])]
                    rules.append({'region': rg, 'book': bk})
            else:
                i = request.form.get('i', type=int)
                if i is not None and 0 <= i < len(rules):
                    rules.pop(i)
            set_setting('lq_region_books', json.dumps(rules, ensure_ascii=False))
            for _dv in LqDevice.query.filter_by(is_active=True).all():   # 电脑下次同步重新拉配置（成员课本按新规则补齐）
                _dv.config_version = int(_dv.config_version or 0) + 1
            db.session.commit()
            flash('地区默认课本已更新：填了这个地区、没自己选课本的孩子，下次答题就按它出题', 'success')
        return redirect(url_for('lq_books'))
    if request.args.get('cands'):
        # ★ 2026-10-01 地区默认课本的候选：系统里的课本 + 平台教材目录里这个年级 / 科目的全部版本（可搜索）
        _g, _sj = request.args.get('grade') or '', request.args.get('subject') or ''
        out = [{'v': k, 't': '%s · %s · %s（系统里已有）' % (b.get('grade', ''), b.get('subject', ''), b.get('title', ''))}
               for k, b in _lq_all_books().items() if (not _g or b.get('grade') == _g) and (not _sj or b.get('subject') == _sj)]
        for it in _lq_se_catalog().get('items') or []:
            hay = (it.get('title') or '') + ' ' + ' '.join(it.get('path') or [])
            if it.get('special') or (_g and _g not in hay) or (_sj and _sj not in hay):
                continue
            out.append({'v': 'se:' + it['id'], 't': '%s%s' % (re.sub(r'^[（(][^）)]*[）)]', '', it.get('title') or '').replace('义务教育教科书', '').strip(' ·'),
                                                         ('（%s）' % it['publisher']) if it.get('publisher') else '')})
        return jsonify(ok=True, items=out[:400], catalog=bool(_lq_se_catalog().get('items')))
    if request.args.get('tpl') in ('books', 'items'):
        import csv as _csv
        _b = io.StringIO()
        w = _csv.writer(_b)
        if request.args['tpl'] == 'books':
            w.writerow(LQR.BOOK_CSV_HEAD)
            w.writerow(['北师大版 数学 三年级上册', '数学', '三年级', '上', '一 混合运算', '1', 'mixed_ops'])
            w.writerow(['北师大版 数学 三年级上册', '数学', '三年级', '上', '二 观察物体', '19', 'observe'])
            w.writerow(['北师大版 数学 三年级上册', '数学', '三年级', '上', '三 加与减', '27', ''])
        else:
            w.writerow(LQR.ITEM_CSV_HEAD)
            w.writerow(['北师大版 数学 三年级上册', '三 加与减', '356 + 278 = ?', '634', '', '个位 6+8=14 写 4 进 1……'])
            w.writerow(['北师大版 数学 三年级上册', '二 观察物体', '从上面看一个立着的圆柱，看到的是？', '圆形', '圆形|长方形|三角形', ''])
        from flask import Response
        _fn = 'lockquiz-books-template.csv' if request.args['tpl'] == 'books' else 'lockquiz-items-template.csv'
        return Response('\ufeff' + _b.getvalue(), mimetype='text/csv; charset=utf-8',
                        headers={'Content-Disposition': 'attachment; filename=%s' % _fn})
    _extra = _lq_load_books()
    books = LqBook.query.order_by(LqBook.grade, LqBook.subject, LqBook.id).all()
    stats = {}
    for b in books:
        try:
            _d = _extra.get('c%d' % b.id) or json.loads(b.data_json)      # 含按单元读正文审过的题
        except ValueError:
            _d = {}
        stats[b.id] = (len(_d.get('units', [])), sum(len(u.get('items') or []) for u in _d.get('units', [])))
    try:
        rules = json.loads(get_setting('lq_region_books', '[]') or '[]')
    except ValueError:
        rules = []
    # ★ 2026-09-28：每条地区规则现在有几个孩子按它出题（没自己选课本、地区匹配上这条的）
    _rule_use = [0] * len(rules)
    for _dv in LqDevice.query.filter_by(is_active=True).all():
        for _m in (_lq_cfg(_dv).get('members') or []):
            _rg = ''.join((_m.get('region') or '').split())
            for _s, _v in _lq_member_books(_m).items():
                if not _v.get('by_region'):
                    continue
                _hits = [i for i, r in enumerate(rules) if r.get('book') == _v['book'] and _rg.startswith(''.join(str(r.get('region') or '').split()))]
                if _hits:
                    _rule_use[max(_hits, key=lambda i: len(''.join(str(rules[i].get('region') or '').split())))] += 1
    _drafts = _lq_drafts(current_user.id)
    _views = {('b:%s' % _k): _lq_book_view(_extra.get(_k, _b), _TB.TOPIC_NAMES) for _k, _b in _TB.BOOKS.items()}
    for _bk in books:
        try:
            _views[_bk.id] = _lq_book_view(_extra.get('c%d' % _bk.id) or json.loads(_bk.data_json or '{}'), _TB.TOPIC_NAMES)
        except ValueError:
            _views[_bk.id] = []
    import lq_smartedu as _SEm
    _se_cat = _lq_se_catalog()
    _se_q = (request.args.get('se_q') or '').strip()
    _se_res = _SEm.filter_catalog(_se_cat.get('items') or [], _se_q) if _se_q else []
    _se_jobs = list(reversed(_lq_se_jobs(current_user.id)))[:15]
    try:
        with open(os.path.join(LQ_SE_DIR, 'probe_%d.json' % current_user.id), encoding='utf-8') as _pf:
            _se_probe = json.load(_pf)
    except (OSError, ValueError):
        _se_probe = {}
    if _se_probe.get('running') and time.time() - int(_se_probe.get('started') or 0) > 600:
        _se_probe = dict(_se_probe, running=False, error='探测超过 10 分钟没结束（可能被中断），再点一次')
    _site9 = (get_setting('site_url', '') or '').strip().rstrip('/') or request.url_root.rstrip('/')
    _lib, _allb = [], dict(_TB.BOOKS, **_extra)
    for _m in _lq_pdf_lib(current_user.id):                  # 课本库每本：目录读到哪一步、对应哪本课本
        if not _m.get('id') or not os.path.exists(os.path.join(LQ_BOOK_DIR, str(current_user.id), _m['id'] + '.pdf')):
            continue
        _dr = _lq_draft_load(_m.get('draft') or '') if _m.get('draft') else None
        _bk = _lq_pdf_book_key(current_user.id, _m)
        _lib.append(dict(_m, toc_status=(_dr or {}).get('status') or ('imported' if _bk and _bk.startswith('c') else ''),
                         book_title=_allb.get(_bk, {}).get('title', '') if _bk else ''))
    # ★ 2026-09-28 现场：「这个播放是在哪里，根本没有看到入口」—— 同步课堂单独一张卡，每本书一行：对应了哪门课、几节、进去看
    _sb = _lq_sync_binds()
    sync_rows = []
    for _k, _b in _allb.items():
        if _k.startswith('c') and not any(('c%d' % x.id) == _k and x.is_active for x in books):
            continue
        _bd = _sb.get(_k)
        _stm = _lq_sync_read('m_' + _bd['mid']) if _bd else {}
        _ids = [x['id'] for u in _stm.get('units') or [] for x in u['lessons']]
        sync_rows.append({'key': _k, 'title': _b.get('title', ''), 'grade': _b.get('grade', ''), 'subject': _b.get('subject', ''),
                          'bind': (_bd or {}).get('title', ''), 'auto': bool((_bd or {}).get('auto')), 'n': _stm.get('n', 0),
                          'cached': sum(1 for a_ in _ids if _lq_sync_cached(a_)), 'err': _stm.get('err', ''),
                          'why': next((r_['why'] for r_ in _lq_sync_read('autobind').get('results') or [] if r_.get('key') == _k and not r_.get('ok')), '')})
    return render_template('lockquiz/books.html', books=books, stats=stats, builtin=_TB.BOOKS, sync_rows=sync_rows,
                           sync_ab=_lq_sync_read('autobind'), sync_cat=_lq_sync_read('catalog'), sync_has_cred=bool(_lq_sync_cred_owner(current_user.id)),
                           se_bookmarklet=_SEm.bookmarklet(_site9 + url_for('lq_smartedu_cred_page')),
                           se_cred_info=_lq_se_cred_info(current_user.id),
                           se_snippet=_SEm.CONSOLE_SNIPPET, se_cred=_lq_se_cred(current_user.id) or {}, se_cat=_se_cat,
                           se_q=_se_q, se_res=_se_res, se_jobs=_se_jobs, se_running=any(j.get('status') == 'running' for j in _se_jobs),
                           se_cat_running=bool(_se_cat.get('running')) and time.time() - int(_se_cat.get('started') or 0) < 330,
                           se_probe=_se_probe, views=_views,
                           drafts=_drafts, pdf_lib=_lib, lib_mb=sum(int(x.get('size') or 0) for x in _lib) / 1048576.0,
                           ai_ready=_lq_hw_cfg() is not None,
                           drafts_running=any(d.get('status') == 'running' for d in _drafts),
                           all_books=dict(_TB.BOOKS, **_extra), rules=rules, rule_use=_rule_use, topics=_TB.TOPIC_NAMES)



@app.route('/lockquiz/live.json')
@login_required
def lq_live():
    """★ 2026-09-25 现场：「网页跟电脑匹配应该实时取数据」—— 总览/设备页每 10 秒来取一次在线状态（lockquiz/_live.html）。"""
    _lq_guard('view')
    now = get_local_now()
    out = {}
    for d in _lq_scope(LqDevice).filter_by(is_active=True).all():
        _pcs = _lq_pc_state(d) if (d.kind or 'pc') != 'web' else {}
        out[str(d.id)] = {'online': _lq_online(d), 'paired': bool(d.key_hash), 'kind': d.kind or 'pc',
                          'ago': int((now - d.last_seen).total_seconds()) if d.last_seen else None,
                          'last': d.last_seen.strftime('%m-%d %H:%M:%S') if d.last_seen else '',
                          'state': {'key': _pcs.get('key', ''), 'text': _pcs.get('text', ''), 'cls': _pcs.get('cls', 'secondary'),   # 2.59 电脑现在在干什么
                                    'left': _pcs.get('left', -1), 'until': _pcs.get('until', ''), 'why': _pcs.get('why', ''), 'period': _pcs.get('period', ''),
                                    'guard': [{'t': g.get('t', ''), 'exe': g.get('exe', ''), 'title': g.get('title', ''), 'act': LQ_GUARD_ACTS.get(g.get('act'), g.get('act', ''))}
                                              for g in _pcs.get('guard', [])]}}
    resp = jsonify(ok=True, devices=out)
    resp.headers['Cache-Control'] = 'no-store'
    return resp



@app.route('/lq/q/<token>/video/<int:vid>')
def lq_web_video(token, vid):
    """iPad 答错时的讲解视频（只给这个家庭、已启用的）。"""
    dev = _lq_web_dev(token)
    v = LqVideo.query.get(vid)
    if dev is None or v is None or v.owner_id != dev.owner_id or not v.is_active or not os.path.exists(v.path or ''):
        return 'not found', 404                                  # iPad 不登录：不走站点错误页
    return send_file(v.path, mimetype='video/mp4' if v.path.endswith('.mp4') else 'video/webm', conditional=True)


# ─────────────── 家庭答题 · 错题本 / 报表分析（2026-09-25） ───────────────
@app.route('/lockquiz/wrongbook', methods=['GET', 'POST'])
@login_required
def lq_wrongbook():
    """错题本：孩子答错的题集中在这里，答题时约三成拿来重练，连对两次算掌握。家长可以手工标「已掌握」或删掉。"""
    _lq_guard('view')
    if request.method == 'POST':
        _lq_guard('edit')
        w = _lq_owned(LqWrong, request.form.get('wid', type=int))
        if request.form.get('act') == 'master':
            w.mastered = True
        elif request.form.get('act') == 'reset':
            w.mastered, w.right_streak = False, 0
        else:
            db.session.delete(w)
        db.session.commit()
        return redirect(url_for('lq_wrongbook', **{k: v for k, v in request.args.items()}))
    q = _lq_scope(LqWrong)
    f = {k: (request.args.get(k) or '').strip() for k in ('member', 'subject', 'status')}
    if f['member']:
        q = q.filter(LqWrong.member == f['member'])
    if f['subject']:
        q = q.filter(LqWrong.subject == f['subject'])
    if f['status'] != 'all':
        q = q.filter(LqWrong.mastered == (f['status'] == 'mastered'))
    items = q.order_by(LqWrong.mastered, LqWrong.wrong_times.desc(), LqWrong.last_wrong_at.desc()).limit(500).all()
    qs = {}
    for w in items:
        try:
            qs[w.id] = json.loads(w.q_json or '{}')
        except ValueError:
            qs[w.id] = {}
    members = sorted({m for (m,) in _lq_scope(LqWrong).with_entities(LqWrong.member).distinct().all() if m})
    return render_template('lockquiz/wrongbook.html', items=items, qs=qs, f=f, members=members,
                           subjects=LQR.ALL_SUBJECTS, hard=LQR.HARD_TIMES, streak=LQR.MASTER_STREAK)


@app.route('/lockquiz/report')
@login_required
def lq_report():
    """★ 现场：「做一个报表分析，按照学校、班级、姓名、科目、时间来展示」。
    数据：答题记录（分科统计 subj_json；2026-09-25 以前的记录没有分科，归「未分科」）+ 孩子档案里的学校班级 + 错题本。
    家长看自己家；有「查看全部家庭」权限的（老师/管理员）看全部，可按学校、班级汇总。"""
    _lq_guard('view')
    today = get_local_now().date()
    f = {k: (request.args.get(k) or '').strip() for k in ('school', 'class_name', 'member', 'subject', 'start', 'end')}
    try:
        d0 = datetime.strptime(f['start'], '%Y-%m-%d').date() if f['start'] else today - timedelta(days=29)
        d1 = datetime.strptime(f['end'], '%Y-%m-%d').date() if f['end'] else today
    except ValueError:
        d0, d1 = today - timedelta(days=29), today
    f['start'], f['end'] = d0.isoformat(), d1.isoformat()
    kids = {(k.owner_id, k.name): k for k in _lq_scope(LqKid).all()}
    recs = _lq_scope(LqRecord).filter(LqRecord.result == '通过', LqRecord.rec_time >= d0.isoformat(),
                                     LqRecord.rec_time < (d1 + timedelta(days=1)).isoformat()).all()
    rows, days = {}, {}
    for r in recs:
        k = kids.get((r.owner_id, r.member))
        school, cls = (k.school if k else '') or '（未填学校）', (k.class_name if k else '') or '（未填班级）'
        if (f['school'] and school != f['school']) or (f['class_name'] and cls != f['class_name']) \
                or (f['member'] and r.member != f['member']):
            continue
        try:
            bs = json.loads(r.subj_json) if r.subj_json else {}
        except ValueError:
            bs = {}
        if not bs:
            bs = {'（未分科）': [r.correct or 0, r.wrong or 0]}
        for subj, (c, w) in bs.items():
            if f['subject'] and subj != f['subject']:
                continue
            key = (school, cls, r.member, subj)
            a = rows.setdefault(key, {'sessions': set(), 'c': 0, 'w': 0, 'scores': []})
            a['sessions'].add(r.id)
            a['c'] += int(c)
            a['w'] += int(w)
            if r.score is not None:
                a['scores'].append(r.score)
            dd = days.setdefault(r.rec_time[:10], [0, 0])
            dd[0] += int(c)
            dd[1] += int(w)
    wq = _lq_scope(LqWrong).filter(LqWrong.mastered == False)                                   # noqa: E712
    if f['member']:
        wq = wq.filter(LqWrong.member == f['member'])
    if f['subject']:
        wq = wq.filter(LqWrong.subject == f['subject'])
    open_wrong = {}
    for w in wq.all():
        open_wrong[(w.member, w.subject)] = open_wrong.get((w.member, w.subject), 0) + 1
    table = []
    for (school, cls, member, subj), a in sorted(rows.items()):
        n = a['c'] + a['w']
        table.append({'school': school, 'class_name': cls, 'member': member, 'subject': subj, 'sessions': len(a['sessions']),
                      'questions': n, 'correct': a['c'], 'wrong': a['w'], 'rate': round(a['c'] * 100.0 / n, 1) if n else None,
                      'avg_score': round(sum(a['scores']) / len(a['scores']), 1) if a['scores'] else None,
                      'open_wrong': open_wrong.get((member, subj), 0)})
    top_wrong = wq.order_by(LqWrong.wrong_times.desc()).limit(10).all()
    if request.args.get('export') == 'csv':
        import csv as _csv
        _b = io.StringIO()
        w = _csv.writer(_b)
        w.writerow(['学校', '班级', '姓名', '科目', '答题次数', '题数', '答对', '答错', '正确率%', '平均分', '未掌握错题'])
        for t in table:
            w.writerow([t['school'], t['class_name'], t['member'], t['subject'], t['sessions'], t['questions'], t['correct'],
                        t['wrong'], t['rate'] if t['rate'] is not None else '', t['avg_score'] if t['avg_score'] is not None else '',
                        t['open_wrong']])
        from flask import Response
        return Response('\ufeff' + _b.getvalue(), mimetype='text/csv; charset=utf-8',
                        headers={'Content-Disposition': 'attachment; filename=lockquiz-report-%s-%s.csv' % (f['start'], f['end'])})
    schools = sorted({(k.school or '（未填学校）') for k in kids.values()})
    classes = sorted({(k.class_name or '（未填班级）') for k in kids.values()})
    members = sorted({k.name for k in kids.values()})
    trend = sorted(days.items())
    # ★ 2026-10-16 知识点掌握度 + 本周周报预览（每个孩子；按姓名筛了就只看这一个）
    _mk = [k for k in kids.values() if not f['member'] or k.name == f['member']][:20]
    mastery = []
    for k in _mk:
        _m = _lq_topic_mastery(k.owner_id, k.name)
        if _m:
            mastery.append((k.name, sorted(_m.items(), key=lambda x: x[1])))
    weekly = [_lq_week_text(_lq_week_report(k.owner_id, k.name)) for k in _mk[:6]]
    return render_template('lockquiz/report.html', table=table, f=f, schools=schools, classes=classes, members=members, mastery=mastery, weekly=weekly,
                           subjects=LQR.ALL_SUBJECTS + ['（未分科）'], trend=trend, top_wrong=top_wrong,
                           tq={w.id: json.loads(w.q_json or '{}') for w in top_wrong})



# ─────────────── 家庭答题 · AI 改作业 / 作业打卡（2026-09-26） ───────────────
# 现场：「前台分区：做题、AI 智能改作业、作业打卡」「不想拍目录，但拍当天作业可以」。
# 孩子拍写完的作业 → 后台线程调视觉大模型逐题识别 → 计算题程序重算判对错 → 错题进错题本 →
# 按今天的计算题生成同类练习（今晚答题优先出，也就知道了「今天学到哪」）→ 当天第一次交作业算打卡、发积分。
LQ_HW_DIR = os.path.join(LQ_MEDIA_DIR, 'homework')


LQ_VISION_DEFAULTS = {'qwen': 'qwen-vl-max', 'openai_compatible': 'qwen/qwen2.5-vl-72b-instruct', 'openai': 'gpt-4o-mini',
                      'moonshot': 'moonshot-v1-8k-vision-preview',
                      # ★ 2026-09-28 现场：「看图 AI 只能用千问吗？」—— 不是：能看图的服务商都能用（图片消息按各家格式改写，见 _ai_msgs_for_fmt）
                      'anthropic': 'claude-sonnet-4-6', 'gemini': 'gemini-3-flash-preview', 'bedrock': 'us.amazon.nova-pro-v1:0'}
LQ_VISION_UNSUPPORTED = {'deepseek', 'deepseek_anthropic'}      # DeepSeek 官方接口不收图片：选了也看不了图，设置页置灰
# 「测一次」发一张 32×32 的红色小图问颜色 —— 纯文字「回 OK」测不出模型会不会看图（选了不能看图的模型也会显示通过）
_LQ_TEST_PNG = 'iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAIAAAD8GO2jAAAAK0lEQVR4nO3NQQEAAATAQGTQP54cSvC7BdjldMdn9XoHAAAAAAAAAAAAhy1ZaAFO2ej7gQAAAABJRU5ErkJggg=='   # 「其它 OpenAI 兼容」多半是 OpenRouter，给它上面的通义看图模型
_LQ_KEY_TIERS = (('ai', 'ai_provider', 'ai_api_key', 'AI智能体·主模型'), ('fallback', 'ai_fallback_provider', 'ai_fallback_api_key', 'AI智能体·备用'),
                 ('light', 'ai_light_provider', 'ai_light_api_key', '轻量档'), ('ds', 'ds_ai_provider', 'ds_ai_key', '数字员工·主模型'),
                 ('pack', 'pack_ai_provider', 'pack_ai_key', '装柜AI·主模型'))
# 沿用某档的 Key 时连它的接口地址一起沿用（OpenRouter 等是「其它 OpenAI 兼容」+ 地址：只拿 Key 不拿地址会发错地方）


def _lq_ai_key_and_source(prov=None):
    """★ 2026-09-27 现场：「模型需要跟系统的 AI 智能体一样」—— 家庭答题·AI 改作业算 AI 智能体设置里的一档：
    自己填了 Key 用自己的；没填就沿用「AI 智能体设置」里**同一家服务商**那档的 Key（共用同一笔额度，额度卡上标「共用」）。
    返回 (key, 来源说明)。"""
    own = (get_setting('lq_ai_key', '') or '').strip()
    if own:
        return own, '本档自己的 Key'
    prov = prov or ai_module_provider('lq')                  # prov：页面上刚选、还没保存的服务商（拉模型清单用）
    for _m, _pk, _kk, label in _LQ_KEY_TIERS:
        # ★ 2026-09-28 现场截图：AI 智能体明明配了「其它 OpenAI 兼容 / OpenRouter」，看图 AI 选同一家仍显示「还没配置」——
        #   原来直接读 ai_fallback_provider 这类原始设置键：备用 / 轻量档没单独选服务商时存的是空（实际跟主模型），就对不上。
        #   改用各档**实际生效**的服务商和 Key（ai_module_provider / ai_module_key），和 AI 智能体页显示的一致。
        try:
            _p, _k = ai_module_provider(_m), (ai_module_key(_m) or '').strip()
        except Exception:                                    # noqa: BLE001
            continue
        if _p == prov and _k:
            return _k, '沿用「%s」的 Key' % label
    return '', ''


def _lq_ai_shared_base():
    """没填本档 Key、沿用了别档时：那一档配的接口地址（没有就空）。"""
    if (get_setting('lq_ai_key', '') or '').strip():
        return ''
    prov = ai_module_provider('lq')
    for _m, _pk, _kk, _label in _LQ_KEY_TIERS:
        try:
            if ai_module_provider(_m) == prov and (ai_module_key(_m) or '').strip():
                return (ai_module_base_url(_m) or '').strip()
        except Exception:                                    # noqa: BLE001
            continue
    return ''


def _lq_hw_cfg():
    """作业批改 / 读课本 / 打卡识别用的看图 AI —— 「AI 智能体设置」框架里的 lq 档（服务商 / 模型 / Key / 额度同一套）。"""
    prov_key = ai_module_provider('lq')
    prov = AI_PROVIDERS.get(prov_key)
    key = ai_module_key('lq')
    if not prov or not key:
        return None
    base = (ai_module_base_url('lq') or _lq_ai_shared_base() or prov['base'] or '').rstrip('/')
    if not base:
        return None                               # 「其它 OpenAI 兼容」没有地址：没法调用
    model = ai_module_model('lq')
    note = ''
    if prov_key == 'bedrock' and _bedrock_text_only(model):
        # ★ 2026-09-30 现场（第二次报「qwen.qwen3-235b-a22b-2507-v1:0 is not a valid model ID」，课本库「没读出来」也是它）：
        #   看图模型填了只收文字的 Qwen3 —— 看图的活（改作业 / 读目录 / 读正文 / 打卡）它本来就干不了。
        #   不再每次报错：自动改用 Bedrock 默认的看图模型（Nova Pro），设置页黄条说明，家长改对了黄条就没了。
        note = '看图模型「%s」只收文字、不能看图，已自动改用 %s' % (model, LQ_VISION_DEFAULTS['bedrock'])
        model = LQ_VISION_DEFAULTS['bedrock']
    return {'prov_key': prov_key, 'prov': prov, 'base': base, 'model': model, 'key': key, 'note': note}


def _lq_ai_call(messages, max_tokens, cfg, timeout, what='看图'):
    """★ 2026-09-28 现场：「看图 AI 的费用没有计算」—— 家庭答题所有看图调用（改作业 / 读目录 / 读正文 / 打卡识别 / 测一次）的唯一出口：
    调一次 _ai_call_once，再像 AI 智能体一样记账：token 用量落 AiTokenUsage（模块 lq，额度卡「已用」按它算），
    调用日志落 AiCallLog（来源 lq_…，日志审计 / 费用统计里看得到，按价目表算美元）。图片在日志里只记「[图片]」，不存 base64。
    记账失败不影响调用结果。"""
    import time as _tlq
    _t0 = _tlq.time()
    _AI_TL.usage = None
    if has_request_context():
        g._ai_last_usage = None
    ok, text, r, a = _ai_call_once(messages, None, max_tokens, cfg, timeout)
    _u = getattr(_AI_TL, 'usage', None)
    try:
        _ai_usage_record('lq')
    except Exception:                                        # noqa: BLE001
        _swallow()
    try:
        _slim = [{'role': m.get('role', 'user'),
                  'content': ''.join(('[图片]' if c.get('type') == 'image_url' else c.get('text', '')) for c in m['content'])
                  if isinstance(m.get('content'), list) else m.get('content', '')} for m in messages]
        _n_img = sum(1 for m in messages if isinstance(m.get('content'), list) for c in m['content'] if c.get('type') == 'image_url')
        _log_ai_call('lq_' + what, '家庭答题·%s（%d 张图）' % (what, _n_img), _slim, None, ok, text,
                     int((_tlq.time() - _t0) * 1000), usage=_u or {'provider': cfg.get('prov_key'), 'model': cfg.get('model')})
    except Exception:                                        # noqa: BLE001
        _swallow()
    _AI_TL.usage = None
    return ok, text, r, a


def _lq_hw_ai(images_b64):
    """调视觉大模型批改（OpenAI 兼容的图片消息格式）。返回 (ok, 文本或错误)。回归里会替换掉这个函数。"""
    cfg = _lq_hw_cfg()
    if cfg is None:
        return False, '还没有配置作业批改用的 AI：家庭答题 → 全局设置 → AI 改作业，填阿里百炼（通义）的密钥'
    content = [{'type': 'text', 'text': LQR.HW_PROMPT}] + \
              [{'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + b}} for b in images_b64]
    ok, text, _retry, _ra = _lq_ai_call([{'role': 'user', 'content': content}], 3000, cfg, 120, 'homework')
    return ok, text


def _lq_hw_grade(hid):
    """后台线程：批改一份作业（不占请求，前台轮询 hw_status）。"""
    import base64 as _b64h
    with app.app_context():
        hw = LqHomework.query.get(hid)
        if hw is None:
            return
        try:
            imgs = []
            for p in json.loads(hw.images_json or '[]'):
                with open(p, 'rb') as _f:
                    imgs.append(_b64h.b64encode(_f.read()).decode('ascii'))
            # ★ 2026-10-22「批改作业不用 AI 最好，AI 费用高」：默认本机批改（免费）—— 本机 OCR 认出计算题 → 程序重算判对错 + 不含答案的讲解；
            #   设置成「本机先改，认不出的再交 AI」时，本机一题都没认出才调 AI；「全部交 AI」照旧
            mode = get_setting('lq_hw_mode', 'local') or 'local'
            loc = _lq_hw_local(hw) if mode != 'ai' else None
            if loc is not None and (loc[2] > 0 or mode == 'local'):
                items, right, n, _nl = loc
                hw.subject = (hw.subject or '数学')[:10]
                hw.topics = ('计算' if n else '')[:300]
                hw.grade_by = 'local'
                hw.grade_note = ('' if n else '这份作业系统没认出计算题（可能是语文 / 英语，或照片不清楚），已交给爸爸妈妈看')[:300]
            else:
                if mode == 'local':
                    hw.status, hw.error = 'failed', '这台服务器还没装本机识别（RapidOCR / Tesseract），请管理员处理；或在「全局设置」改成可以用 AI'
                    db.session.commit()
                    return
                ok, text = _lq_hw_ai(imgs)
                data = LQR.parse_ai_json(text) if ok else None
                if not ok or not isinstance(data, dict):
                    hw.status, hw.error = 'failed', (text if not ok else 'AI 返回的内容看不懂，请重新拍清楚一点再试')[:300]
                    db.session.commit()
                    return
                items, right, n = LQR.grade_items(data.get('items'))
                for _it in items:                                # AI 写的讲解也不许带答案
                    _it['explain'] = LQR.strip_answer(_it.get('explain') or '', _it.get('correct_answer') or '')
                hw.subject = (data.get('subject') or hw.subject or '')[:10]
                hw.topics = '、'.join(str(t) for t in (data.get('topics') or []) if t)[:300]
                hw.grade_by = 'ai' if mode == 'ai' else 'local_ai'
            hw.result_json = json.dumps(items, ensure_ascii=False)
            hw.n_items, hw.n_right, hw.status = n, right, 'done'
            # 错题进错题本（与答题错题同一本）
            grade = next((m.get('grade') for d in LqDevice.query.filter_by(owner_id=hw.owner_id, is_active=True).all()
                          for m in (_lq_cfg(d).get('members') or []) if m.get('name') == hw.member), '')
            for it in items:
                if not it['is_correct'] and it['question'] and it['correct_answer']:
                    _lq_wrong_add(hw.owner_id, hw.member, grade,
                                  {'subject': hw.subject or '数学', 'text': '（作业）' + it['question'],
                                   'answer': it['correct_answer'], 'explain': it.get('explain') or ''}, False)
            # 按今天的计算题出同类题：今晚答题优先出（程序出题、程序算答案）
            import lq_questions as LQQ
            today = []
            for it in items:
                if it['verified'] and it['expression']:
                    base = it['expression'].replace('*', '×').replace('x', '×').replace('/', '÷')
                    m = re.match(r'^\s*(\d+)\s*([+\-×÷])\s*(\d+)\s*$', base)
                    for _k in range(3 if not it['is_correct'] else 1):
                        ex = LQQ._example_of('%s %s %s = ?' % (m.group(1), m.group(2), m.group(3))) if m else None
                        v = LQR.calc_value(ex.replace(' = ?', '')) if ex else None
                        if ex and v is not None and v.denominator == 1:
                            today.append({'subject': '数学', 'text': ex, 'answer': LQR.fmt_value(v),
                                          'explain': LQQ.explain_calc(ex), 'key': 'hw%d-%d' % (hw.id, len(today))})
            hw.today_json = json.dumps(today[:12], ensure_ascii=False)
            _pet_defer(hw.owner_id, hw.member, 'homework', 'hw:%d' % hw.id, day=hw.day)      # ★ 2026-10-23 作业打卡 → 粮食
            # 作业打卡：当天第一份批改成功的作业发积分
            first = not LqHomework.query.filter(LqHomework.owner_id == hw.owner_id, LqHomework.member == hw.member,
                                                LqHomework.day == hw.day, LqHomework.id != hw.id,
                                                LqHomework.points > 0).count()
            pts = int(get_setting('lq_hw_points', '5') or 0)
            if first and pts > 0:
                kid = _lq_kid(hw.owner_id, hw.member)
                _lq_points(kid, pts, 'homework', '作业打卡 %s' % hw.day, ref_id=hw.id)
                hw.points = pts
            db.session.commit()
            _lq_remind(hw.owner_id, '📝 %s 交了作业：%d 题对 %d 题' % (hw.member, n, right),
                       ('家庭答题 → 作业与打卡 里看每题批改（本机批改：计算题程序核对，没用 AI）。%s' % (hw.grade_note or '')) if hw.grade_by == 'local'
                       else '家庭答题 → 作业与打卡 里看每题批改（计算题程序核对过，其余是 AI 批改，可改判）。')
            db.session.commit()
            _lq_grp_async('homework', hw.id)                   # 2026-10-22 自动发到群
        except Exception as e:                                    # noqa: BLE001
            db.session.rollback()
            hw = LqHomework.query.get(hid)
            if hw is not None:
                hw.status, hw.error = 'failed', ('批改出错：%s' % e)[:300]
                db.session.commit()


def _lq_hw_submit(owner_id, member, subject, images):
    """保存照片、建记录、起后台批改线程。images：base64 JPEG 列表（前台已缩到长边 1600）。返回 (hw, 错误)。"""
    import base64 as _b64h
    import uuid as _uh
    raws = []
    for b in (images or [])[:6]:
        try:
            raw = _b64h.b64decode(str(b).split(',')[-1], validate=True)
        except (ValueError, TypeError):
            continue
        if raw[:2] == b'\xff\xd8' and len(raw) <= 3 * 1024 * 1024:
            raws.append(raw)
    if not raws:
        return None, '没收到照片（要 JPG，单张 3MB 以内）'
    d = os.path.join(LQ_HW_DIR, str(owner_id))
    os.makedirs(d, exist_ok=True)
    paths = []
    for raw in raws:
        p = os.path.join(d, '%s.jpg' % _uh.uuid4().hex)
        with open(p, 'wb') as f:
            f.write(raw)
        paths.append(p)
    hw = LqHomework(owner_id=owner_id, member=member, day=get_local_now().strftime('%Y-%m-%d'),
                    subject=(subject or '')[:10], images_json=json.dumps(paths), status='grading')
    db.session.add(hw)
    db.session.commit()
    if app.config.get('LQ_HW_SYNC'):                              # 回归里同步跑，方便断言
        _lq_hw_grade(hw.id)
    else:
        import threading as _th
        _th.Thread(target=_lq_hw_grade, args=(hw.id,), daemon=True).start()
    return hw, ''


_LQ_MEDIA_SEEN = {}


def _lq_media_audit(target, detail, always=False):
    """看照片 / 播视频的日志：同一个人看同一个文件 10 分钟内只记一次（浏览器播视频会分几十段来取，
    每段都写库会拖慢整个系统 —— 2026-09-26 现场「加载很慢，很多模块都这样」排查时发现）；下载（always）每次都记。"""
    key = (current_user.id, target)
    now = time.time()
    if always or now - _LQ_MEDIA_SEEN.get(key, 0) > 600:
        _LQ_MEDIA_SEEN[key] = now
        if len(_LQ_MEDIA_SEEN) > 5000:
            _LQ_MEDIA_SEEN.clear()
        audit('view', 'lockquiz', target=target, detail=detail)


def _lq_fix_stuck(owner_id=None):
    """后台任务被打断的善后（发版会重启服务，正在批改 / 打分的线程就没了，状态会一直卡着）：
    批改中超过 10 分钟、打分中超过 20 分钟 → 标失败请重交；上传一天没传完 → 删残片。"""
    now = get_local_now()
    q1 = LqHomework.query.filter(LqHomework.status == 'grading', LqHomework.created_at < now - timedelta(minutes=10))
    q2 = LqCheckin.query.filter(LqCheckin.status == 'scoring', LqCheckin.created_at < now - timedelta(minutes=20))
    q3 = LqCheckin.query.filter(LqCheckin.status == 'uploading', LqCheckin.created_at < now - timedelta(days=1))
    if owner_id is not None:
        q1, q2, q3 = (q.filter_by(owner_id=owner_id) for q in (q1, q2, q3))
    n = 0
    for hw in q1.limit(50).all():
        hw.status, hw.error = 'failed', '批改被中断了（可能服务器刚更新重启），请重新拍照提交'
        n += 1
    for ck in q2.limit(50).all():
        ck.status, ck.error = 'failed', '打分被中断了（可能服务器刚更新重启），家长可以看视频手动打分'
        n += 1
    for ck in q3.limit(50).all():
        try:
            os.remove((ck.video_path or '') + '.part')
        except OSError:
            _swallow()
        ck.status, ck.error, ck.video_path = 'failed', '视频没传完', ''
        n += 1
    if n:
        db.session.commit()
    return n


def _lq_hw_public(hw):
    try:
        items = json.loads(hw.result_json or '[]')
    except ValueError:
        items = []
    return {'id': hw.id, 'day': hw.day, 'subject': hw.subject, 'status': hw.status, 'error': hw.error or '',
            'topics': hw.topics or '', 'n': hw.n_items or 0, 'right': hw.n_right or 0, 'points': hw.points or 0,
            'items': [{k: it.get(k) for k in ('no', 'question', 'student_answer', 'correct_answer', 'is_correct',
                                              'verified', 'explain', 'override')} for it in items]}


def _lq_hw_child(hw):
    """给孩子看的批改结果（2026-10-22「错了马上反馈哪里错了、讲解怎么做，但是不能告知孩子答案」）：
    去掉正确答案；错题带讲解（程序生成 / AI 写的都过滤掉答案）和在照片上的位置；照片用限时签名链接。"""
    d = _lq_hw_public(hw)
    try:
        items = json.loads(hw.result_json or '[]')
    except ValueError:
        items = []
    d['items'] = LQR.child_view(items)
    d['local_only'] = hw.grade_by == 'local'
    d['local_note'] = hw.grade_note or ''
    exp = int(time.time()) + 86400
    sig = _lq_share_sig('homework', hw.id, exp)
    d['photos'] = [_lq_share_file_url('homework', hw.id, i, exp, sig) for i in range(len(_lq_grp_media('homework', hw)))]
    return d


def _lq_today_pool(owner_id, member):
    """最近两天作业生成的同类练习题（今晚答题优先出）。"""
    since = (get_local_now() - timedelta(days=1)).strftime('%Y-%m-%d')
    out = []
    for hw in LqHomework.query.filter(LqHomework.owner_id == owner_id, LqHomework.member == member,
                                      LqHomework.day >= since, LqHomework.status == 'done').order_by(LqHomework.id.desc()).all():
        try:
            out += json.loads(hw.today_json or '[]')
        except ValueError:
            _swallow()
    return out[:20]


@app.route('/lockquiz/homework', methods=['GET', 'POST'])
@login_required
def lq_homework():
    """家长看作业批改与打卡：每题对错、AI 批改的可以一键改判；照片只给本家庭看（记日志）。"""
    _lq_guard('view')
    if request.method == 'POST':
        _lq_guard('edit')
        hw = _lq_owned(LqHomework, request.form.get('hid', type=int))
        items = json.loads(hw.result_json or '[]')
        i = request.form.get('i', type=int)
        if i is not None and 0 <= i < len(items):
            items[i]['is_correct'] = not items[i]['is_correct']
            items[i]['override'] = True                          # 家长改判过
            hw.result_json = json.dumps(items, ensure_ascii=False)
            hw.n_right = sum(1 for it in items if it['is_correct'])
            db.session.commit()
            audit('update', 'lockquiz', target='homework:%s' % hw.id, detail='作业改判第 %s 题' % items[i].get('no'))
        return redirect(url_for('lq_homework', member=request.args.get('member', ''), start=request.args.get('start', ''),
                                end=request.args.get('end', ''), hid=hw.id))
    _lq_fix_stuck(current_user.id)
    try:                                                      # 作业照片保留天数：和答题照片同一个设置
        _pdays = max(1, int(get_setting('lq_photo_days', '30') or 30))
    except ValueError:
        _pdays = 30
    for _old in LqHomework.query.filter(LqHomework.owner_id == current_user.id, LqHomework.images_json != '[]',
                                        LqHomework.created_at < get_local_now() - timedelta(days=_pdays)).limit(50).all():
        for _pp in json.loads(_old.images_json or '[]'):
            try:
                os.remove(_pp)
            except OSError:
                _swallow()
        _old.images_json = '[]'
    db.session.commit()
    f, days, day_from, day_to = _lq_range_args()
    if not any((request.args.get(k) or '').strip() for k in ('start', 'end', 'member')) and session.get('lqrange:%s' % request.endpoint) \
            and not request.args.get('hid'):
        # 用了上次的查询条件：跳到带条件的地址，工具条才显示「查询（生效中）」，看得出现在是按什么查的
        return redirect(url_for(request.endpoint, **{k: v for k, v in session['lqrange:%s' % request.endpoint].items() if v}))
    q = _lq_scope(LqHomework).filter(LqHomework.day >= day_from, LqHomework.day <= day_to)
    if f['member']:
        q = q.filter(LqHomework.member == f['member'])
    hws = q.order_by(LqHomework.id.desc()).limit(300).all()
    members = sorted({m for (m,) in _lq_scope(LqHomework).with_entities(LqHomework.member).distinct().all() if m})
    done = {}
    for (m, d) in _lq_scope(LqHomework).filter(LqHomework.day >= day_from, LqHomework.day <= day_to) \
            .with_entities(LqHomework.member, LqHomework.day).all():
        done.setdefault(m, set()).add(d)
    cur = _lq_owned(LqHomework, request.args.get('hid', type=int)) if request.args.get('hid', type=int) else None
    _hcal = _lq_cn_cal() or {'off': {}, 'work': {}}
    return render_template('lockquiz/homework.html', cn_off=_hcal['off'], cn_work=_hcal['work'], hws=hws, pub={h.id: _lq_hw_public(h) for h in hws + ([cur] if cur else [])},
                           f=f, members=members, days=days, done=done, cur=cur,
                           nimg={h.id: len(json.loads(h.images_json or '[]')) for h in hws + ([cur] if cur else [])})


def _lq_range_args(default_days=14, max_days=92):
    """★ 2026-09-27 现场：「作业打卡的时间应该是用户可以选择，而不是固定的时间」—— 开始 / 结束日期由查询条件定，
    默认最近 14 天，最长 92 天（日历一列一天，再长看不过来）。返回 (条件, 日期列表, 起, 止)。"""
    import datetime as _dtr
    from urllib.parse import urlparse as _upr
    today = get_local_now().date()
    # ★ 2026-09-29 现场：「查询时改了日期，关掉再进来又回到默认」—— 记住上次的查询条件（按页面分开存在会话里）：
    #   带了条件 → 记下；没带条件、从别的页面 / 菜单 / 标签进来 → 用上次的；在本页点「重置」（来源就是本页）→ 清掉用默认。
    _sk = 'lqrange:%s' % request.endpoint
    _args = {k: (request.args.get(k) or '').strip() for k in ('start', 'end', 'member')}
    if any(_args.values()):
        session[_sk] = _args
    else:
        _ref = _upr(request.referrer or '')
        if _ref.path == request.path and (not _ref.netloc or _ref.netloc == request.host):
            session.pop(_sk, None)
        elif session.get(_sk):
            _args = dict(session[_sk])

    def _d(k, dv):
        try:
            return _dtr.date.fromisoformat(_args.get(k) or '')
        except ValueError:
            return dv
    d1 = _d('end', today)
    d0 = _d('start', d1 - timedelta(days=default_days - 1))
    if d0 > d1:
        d0, d1 = d1, d0
    if (d1 - d0).days >= max_days:
        d0 = d1 - timedelta(days=max_days - 1)
    days = [(d0 + timedelta(days=n)).isoformat() for n in range((d1 - d0).days + 1)]
    f = {'member': _args.get('member') or '', 'start': d0.isoformat(), 'end': d1.isoformat()}
    return f, days, d0.isoformat(), d1.isoformat()


@app.route('/lockquiz/hw_photo/<int:hid>/<int:n>')
@login_required
def lq_hw_photo(hid, n):
    _lq_guard('view')
    hw = _lq_owned(LqHomework, hid)
    paths = json.loads(hw.images_json or '[]')
    if not (0 <= n < len(paths)) or not os.path.exists(paths[n]):
        abort(404)
    _lq_media_audit('homework:%s' % hid, '查看作业照片')
    resp = send_file(paths[n], mimetype='image/jpeg')
    resp.headers['Cache-Control'] = 'private, max-age=3600'           # 只本人浏览器缓存，不再每次都重新取
    return resp



# ─────────────── 家庭答题 · 每日视频打卡（2026-09-26 第二期） ───────────────
LQ_CK_DIR = os.path.join(LQ_MEDIA_DIR, 'checkin')
LQ_CK_MAX = 800 * 1024 * 1024                                   # 单个视频上限 800MB（分段上传，每段 ≤ 8MB 绕开 Cloudflare 100MB）


def _lq_asr(url, lang):
    """阿里百炼录音文件识别（paraformer-v2，异步）：提交 → 轮询 → 取转写结果。直接吃 mp4/mov 视频。返回 (ok, 文本或错误)。
    回归里会替换掉这个函数。"""
    import urllib.request as _ur
    import time as _tm
    cfg = _lq_hw_cfg()
    if cfg is None or cfg['prov_key'] != 'qwen':
        return False, '朗读打分要用阿里百炼（通义）：家庭答题 → 全局设置 → AI 改作业 里选「阿里通义千问」并填密钥'
    base = (get_setting('lq_asr_base', 'https://dashscope.aliyuncs.com/api/v1') or '').rstrip('/')
    hdr = {'Authorization': 'Bearer ' + cfg['key'], 'Content-Type': 'application/json'}
    body = {'model': get_setting('lq_asr_model', 'paraformer-v2') or 'paraformer-v2', 'input': {'file_urls': [url]},
            'parameters': {'language_hints': ['en'] if lang == 'en' else ['zh', 'en']}}
    try:
        req = _ur.Request(base + '/services/audio/asr/transcription', data=json.dumps(body).encode('utf-8'),
                          headers=dict(hdr, **{'X-DashScope-Async': 'enable'}))
        tid = json.loads(_ur.urlopen(req, timeout=30).read().decode('utf-8'))['output']['task_id']
        for _i in range(60):                                      # 最多等约 5 分钟
            _tm.sleep(5)
            out = json.loads(_ur.urlopen(_ur.Request(base + '/tasks/' + tid, headers=hdr), timeout=30).read().decode('utf-8'))['output']
            if out.get('task_status') == 'SUCCEEDED':
                texts = []
                for r in out.get('results') or []:
                    if r.get('subtask_status') == 'SUCCEEDED' and r.get('transcription_url'):
                        tj = json.loads(_ur.urlopen(r['transcription_url'], timeout=30).read().decode('utf-8'))
                        texts += [t.get('text', '') for t in tj.get('transcripts') or []]
                return True, ''.join(texts)
            if out.get('task_status') == 'FAILED':
                return False, '语音识别失败：%s' % (out.get('message') or out.get('code') or '')[:200]
        return False, '语音识别超时'
    except Exception as e:                                        # noqa: BLE001
        return False, '语音识别出错：%s' % str(e)[:200]


def _lq_ck_vision(frames, kind, title):
    """运动/其他：看浏览器截的几帧，判断是不是在做这件事（不数次数）。返回 (ok, dict 或错误)。回归里会替换。"""
    cfg = _lq_hw_cfg()
    if cfg is None:
        return False, '还没配置看图的 AI（家庭答题 → 全局设置 → AI 改作业）'
    prompt = ('这是孩子打卡视频里按时间顺序截的几张画面，打卡任务是「%s」。请判断画面里孩子是不是在做这件事，'
              '只输出 JSON：{"doing": true 或 false, "desc": "一句话描述画面里在做什么", "note": "动作或姿势上一两句建议，没有就空"}' % title)
    content = [{'type': 'text', 'text': prompt}] + [{'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + f}} for f in frames]
    ok, text, _r, _a = _lq_ai_call([{'role': 'user', 'content': content}], 2500, cfg, 90, 'checkin')
    d = LQR.parse_ai_json(text) if ok else None
    return (True, d) if isinstance(d, dict) else (False, text if not ok else 'AI 返回看不懂')


def _lq_ck_url(ck):
    exp = int(time.time()) + 7200
    return '%s/lq/ckfile/%d/%d/%s' % (ck.base_url.rstrip('/'), ck.id, exp, LQR.media_sig(app.secret_key, ck.id, exp))


def _lq_ck_score(cid):
    """后台线程：给一次打卡打分。朗读 → 语音识别 + 逐字比对；运动/其他 → 看截图判断是不是在做。"""
    with app.app_context():
        ck = LqCheckin.query.get(cid)
        if ck is None:
            return
        task = LqTask.query.get(ck.task_id)
        try:
            detail = {}
            if ck.kind in ('read_cn', 'read_en'):
                ok, text = _lq_asr(_lq_ck_url(ck), 'en' if ck.kind == 'read_en' else 'zh')
                if not ok:
                    ck.status, ck.error = 'failed', text[:300]
                    db.session.commit()
                    return
                ck.transcript = text[:5000]
                detail = LQR.read_score(task.target_text if task else '', text, 'en' if ck.kind == 'read_en' else 'zh')
                ck.score = detail['score']
            else:
                frames = json.loads(ck.frames_json or '[]')
                ok, d = _lq_ck_vision(frames, ck.kind, ck.title) if frames else (False, '没有截到画面')
                if not ok:
                    ck.status, ck.error = 'failed', str(d)[:300]
                    db.session.commit()
                    return
                detail = {'doing': bool(d.get('doing')), 'desc': str(d.get('desc') or '')[:200], 'note': str(d.get('note') or '')[:200]}
                tgt = int(task.target_num or 0) if task else 0
                if ck.kind == 'sport' and tgt:
                    tgt = _pet_sport_target(ck.owner_id, ck.member, tgt)   # 家庭打卡难度自动调节放宽中：运动目标降到 7 成
                if ck.kind == 'sport':                          # 次数孩子自己报，AI 只核实在不在做
                    got = int(ck.self_count or 0)
                    ck.score = (min(100, int(100 * got / tgt)) if tgt else 100) if detail['doing'] else 0
                else:                                           # 其他：按时长（分钟）
                    mins = (ck.duration or 0) / 60.0
                    ck.score = (min(100, int(100 * mins / tgt)) if tgt else 100) if detail['doing'] else 0
            ck.detail_json = json.dumps(detail, ensure_ascii=False)
            ck.status = 'done'
            _lq_ck_award(ck, task)
            db.session.commit()
            _lq_remind(ck.owner_id, '🎬 %s 打卡「%s」：%s 分' % (ck.member, ck.title, ck.score),
                       '家庭答题 → 每日打卡：看视频、下载、改分。')
            db.session.commit()
            _lq_grp_async('checkin', ck.id)                    # 2026-10-22 自动发到群（企业微信 / 钉钉 / 飞书），失败不影响打分
        except Exception as e:                                  # noqa: BLE001
            db.session.rollback()
            ck = LqCheckin.query.get(cid)
            if ck is not None:
                ck.status, ck.error = 'failed', ('打分出错：%s' % e)[:300]
                db.session.commit()


def _lq_ck_passed(ck):
    sc = ck.parent_score if ck.parent_score is not None else ck.score
    return ck.status == 'done' and sc is not None and sc >= LQR.CHECKIN_PASS


def _lq_ck_rank(ck):
    """同一任务一天打了好几次：达标 > 打完分 > 打分中 > 失败；同档按分数、再按先后。"""
    sc = ck.parent_score if ck.parent_score is not None else ck.score
    lvl = 3 if _lq_ck_passed(ck) else {'done': 2, 'scoring': 1}.get(ck.status, 0)
    return (lvl, sc or 0, ck.id)


LQ_CK_STREAK_BONUS = ((3, 5), (7, 15), (14, 30), (21, 40), (30, 60))     # 连续全部完成 N 天 → 额外奖励积分（30 天以后每满 30 天再奖 60）


def _lq_ck_daymap(owner_id, member, days=70):
    """最近 days 天每天达标完成了哪些任务：{day: set(task_id)}。"""
    since = (get_local_now() - timedelta(days=days)).strftime('%Y-%m-%d')
    out = {}
    for c in LqCheckin.query.filter(LqCheckin.owner_id == owner_id, LqCheckin.member == member, LqCheckin.day >= since,
                                    LqCheckin.status == 'done').all():
        if _lq_ck_passed(c):
            out.setdefault(c.day, set()).add(c.task_id)
    return out


def _lq_ck_streak(owner_id, member, tasks, today):
    """连续「当天任务全部达标」的天数：今天全完成就算到今天，否则从昨天往前数。
    返回 (今天达标数, 连续天数, 今天是否全完成, 最近 7 天 [{day, w, n, all}])。
    家长中途加了任务：以前那些天按「当天达标的任务数 ≥ 现在的任务数」也算全完成，不会因为加任务把火苗清零。"""
    need = {t.id for t in tasks}
    N = len(need)
    dm = _lq_ck_daymap(owner_id, member)
    d0 = datetime.strptime(today, '%Y-%m-%d')

    def complete(day):
        got = dm.get(day, set())
        return N > 0 and (need <= got or len(got) >= N)
    all_today = complete(today)
    n, k = 0, (0 if all_today else 1)
    while k < 70:
        if not complete((d0 - timedelta(days=k)).strftime('%Y-%m-%d')):
            break
        n += 1
        k += 1
    week = []
    for k2 in range(6, -1, -1):
        dd = d0 - timedelta(days=k2)
        day = dd.strftime('%Y-%m-%d')
        week.append({'day': day[5:], 'w': '一二三四五六日'[dd.weekday()], 'n': len(dm.get(day, set())), 'all': complete(day)})
    return len(dm.get(today, set()) & need), n, all_today, week


def _lq_ck_fun(owner_id, member, tasks, today):
    """打卡页的「好玩」数据：今天进度、连续天数（火苗）、下一个连续奖励、今天打卡得的积分、最近 7 天。"""
    try:
        n_today, streak, all_today, week = _lq_ck_streak(owner_id, member, tasks, today)
    except Exception:                                        # noqa: BLE001
        n_today, streak, all_today, week = 0, 0, False, []
    nxt = next(((d, b) for d, b in LQ_CK_STREAK_BONUS if d > streak), None)
    if nxt is None:
        d9 = (streak // 30 + 1) * 30
        nxt = (d9, 60)
    pts = db.session.query(db.func.coalesce(db.func.sum(LqCheckin.points), 0)).filter(
        LqCheckin.owner_id == owner_id, LqCheckin.member == member, LqCheckin.day == today).scalar() or 0
    kid = _lq_kid(owner_id, member, create=False)
    return {'total': len(tasks), 'done': n_today, 'all': all_today, 'streak': streak, 'next_days': nxt[0], 'next_bonus': nxt[1],
            'today_points': int(pts), 'balance': int(kid.points or 0) if kid else 0, 'week': week}


def _lq_ck_streak_bonus(ck):
    """今天的任务全部达标的那一刻：连续天数到了 3 / 7 / 14 / 21 / 30（之后每满 30）天就发额外奖励，一天最多一次。"""
    tasks = LqTask.query.filter_by(owner_id=ck.owner_id, member=ck.member, is_active=True).all()
    if not tasks:
        return
    _n, streak, all_today, _w = _lq_ck_streak(ck.owner_id, ck.member, tasks, ck.day)
    if not all_today:
        return
    bonus = dict(LQ_CK_STREAK_BONUS).get(streak) or (60 if streak > 30 and streak % 30 == 0 else 0)
    key = 'lq_ck_streak_award:%d:%s:%s' % (ck.owner_id, ck.member, ck.day)
    if not bonus or get_setting(key, ''):
        return
    set_setting(key, str(bonus))
    _lq_points(_lq_kid(ck.owner_id, ck.member), bonus, 'checkin', '🔥 连续 %d 天打卡全部完成，额外奖励' % streak, ref_id=ck.id)
    _lq_remind(ck.owner_id, '🔥 %s 连续 %d 天打卡全部完成，奖励 %d 积分' % (ck.member, streak, bonus), '家庭答题 → 每日打卡')


def _lq_ck_award(ck, task):
    """达标（≥ 及格线）且这个任务今天还没发过 → 发积分。家长改分后也走这里。"""
    score = ck.parent_score if ck.parent_score is not None else ck.score
    if ck.points or score is None or score < LQR.CHECKIN_PASS or not task or not task.points:
        return
    if LqCheckin.query.filter(LqCheckin.owner_id == ck.owner_id, LqCheckin.member == ck.member, LqCheckin.task_id == ck.task_id,
                              LqCheckin.day == ck.day, LqCheckin.points > 0, LqCheckin.id != ck.id).count():
        return
    _lq_points(_lq_kid(ck.owner_id, ck.member), task.points, 'checkin', '打卡「%s」%s' % (ck.title, ck.day), ref_id=ck.id)
    ck.points = task.points
    db.session.flush()
    _pet_from_checkin(ck)                                    # ★ 2026-10-23 家庭打卡：运动 → 玩具；英语 → 玩具 + 书本；朗读 → 书本；其他 → 肥皂
    try:
        _lq_ck_streak_bonus(ck)                                # ★ 2026-10-20 连续打卡奖励（让孩子爱上打卡）
    except Exception:                                        # noqa: BLE001
        app.logger.exception('连续打卡奖励出错')


def _lq_ck_public(ck):
    try:
        d = json.loads(ck.detail_json or '{}')
    except ValueError:
        d = {}
    return {'id': ck.id, 'day': ck.day, 'title': ck.title, 'kind': ck.kind, 'status': ck.status, 'error': ck.error or '',
            'score': ck.parent_score if ck.parent_score is not None else ck.score, 'points': ck.points or 0,
            'transcript': ck.transcript or '', 'detail': d}


@app.route('/lq/q/<token>/ckup', methods=['POST'])
def lq_ck_upload(token):
    """分段上传视频（每段 ≤ 8MB，按顺序追加）。"""
    dev = _lq_web_dev(token)
    ck = LqCheckin.query.get(request.args.get('cid', type=int) or 0)
    if dev is None or ck is None or ck.owner_id != dev.owner_id or ck.status != 'uploading':
        return _lq_api_err('这次打卡不存在或已经传完', 404)
    data = request.get_data(cache=False)
    if len(data) > 9 * 1024 * 1024 or (ck.size or 0) + len(data) > LQ_CK_MAX:
        return _lq_api_err('视频太大')
    with open(ck.video_path + '.part', 'ab') as f:
        f.write(data)
    ck.size = (ck.size or 0) + len(data)
    db.session.commit()
    return jsonify(ok=True, size=ck.size)


@app.route('/lq/ckfile/<int:cid>/<int:exp>/<sig>')
def lq_ck_file(cid, exp, sig):
    """给语音识别服务取视频用的限时签名链接（2 小时有效；不登录、只凭签名）。"""
    # 不登录的访问（阿里的识别服务）：出错直接回纯文本 —— 站点的错误页要登录用户才渲染得了（回归抓到 500）
    if exp < time.time() or not _lq_hmac.compare_digest(sig, LQR.media_sig(app.secret_key, cid, exp)):
        return 'forbidden', 403
    ck = LqCheckin.query.get(cid)
    if ck is None or not os.path.exists(ck.video_path or ''):
        return 'not found', 404
    return send_file(ck.video_path, conditional=True)


@app.route('/lockquiz/checkin/parse')
@login_required
def lq_checkin_parse():
    """★ 2026-09-29「家长输入内容，系统自动发布打卡」：一句话 → 类型 / 任务名 / 目标 / 限时 / 原文（背古诗自动带课本里的原文）。"""
    _lq_guard('edit')
    r = LQR.parse_task_sentence(request.args.get('s') or '')
    m = re.search(r'《([^》]{1,20})》', r.get('title') or '')
    if r.get('kind') == 'read_cn' and m and not r.get('target_text'):
        for _t, _a, _body in _lq_all_poems():
            if _t == m.group(1):
                r['target_text'] = _body
                break
    return jsonify(ok=True, **r)


def _lq_all_poems():
    """课本里的古诗 [(题目, 作者, 正文)]（布置背诵任务用；与打卡页「选一首」同一来源）。"""
    out = []
    for _k, _b in _lq_all_books().items():
        for _u in _b.get('units') or []:
            for _p in _u.get('poems') or []:
                if isinstance(_p, (list, tuple)) and len(_p) >= 3:
                    out.append((_p[0], _p[1], str(_p[2]).replace('|', '，') + '。'))
                elif isinstance(_p, dict) and _p.get('title'):
                    out.append((_p['title'], _p.get('author', ''), _p.get('text') or _p.get('body') or ''))
    return out


# ═══════ 2026-11-09「听写需要支持家长选取书本上面的题目读取，比如已经存的书可以选择第几页，对应圈出来的内容听写」═══════
#   家长：选孩子 → 选课本库里的书 → 翻到第几页 → 在页面上拖框圈出要听写的地方 → 「识别圈出的内容」（看图 AI 认字，认完可改）
#   → 选哪天 → 布置。孩子那天的每日打卡里多一项「听写 · 书名 第 N 页」，按家长圈的读、写、打分（同系统听写：暂停 / 提示 / 手写 / 拼音）。
def _lq_dictpick_books(owner_id):
    out = []
    for mt in _lq_pdf_lib(owner_id):
        if mt.get('id') and os.path.exists(os.path.join(LQ_BOOK_DIR, str(owner_id), mt['id'] + '.pdf')):
            nm = mt.get('title') or mt.get('name') or '课本'
            out.append({'id': mt['id'], 'name': re.sub(r'\.pdf$', '', nm, flags=re.I), 'offset': mt.get('offset') if isinstance(mt.get('offset'), int) else 0,
                        'en': bool(re.search(r'英语|English|PEP|外研|译林', nm, re.I))})
    return out


@app.route('/lockquiz/dictpick/page/<fid>/<int:n>.jpg')
@login_required
def lq_dictpick_page(fid, n):
    _lq_guard('view')
    meta, pdf = _lq_pdf_meta(current_user.id, fid)
    if meta is None or not 1 <= n <= 800:
        abort(404)
    try:
        if n > _lq_pdf_count(pdf):
            abort(404)
    except Exception:                                        # noqa: BLE001
        _swallow()
    raw = _lq_pdf_render(pdf, meta['id'], n, 130)
    if not raw:
        abort(404)
    return Response(raw, mimetype='image/jpeg', headers={'Cache-Control': 'private, max-age=86400'})


_DICT_OCR_PROMPT = {
    'cn': '这是小学语文课本上家长圈出来的几块地方（上下拼在一起）。请列出里面要听写的生字或词语，每行一个，按出现顺序；'
          '只输出汉字字词，不要拼音、不要序号、不要解释；看不清的不要猜。',
    'en': '这是小学英语课本上家长圈出来的几块地方（上下拼在一起）。请列出里面的英语单词或短语，每行一个，按出现顺序；'
          '格式：英文 空格 中文意思（课本上印了中文就照抄，没印就写最常用的意思）；不要序号、不要音标、不要解释。',
}


@app.route('/lockquiz/dictpick', methods=['GET', 'POST'])
@login_required
def lq_dictpick():
    _lq_guard('view')
    uid = current_user.id
    if request.method == 'POST':
        _lq_guard('edit')
        d = request.get_json(silent=True) or {}
        act = d.get('act') or request.form.get('act')
        if act == 'ocr':                                     # 圈出来的几块 → 拼成一张图 → 看图 AI 认字
            meta, pdf = _lq_pdf_meta(uid, d.get('fid'))
            if meta is None:
                return jsonify(ok=False, error='没有这本书')
            rects = [r for r in (d.get('rects') or []) if isinstance(r, list) and len(r) == 4][:12]
            if not rects:
                return jsonify(ok=False, error='先在书页上拖框圈出要听写的地方')
            cfg = _lq_hw_cfg()
            if cfg is None:
                return jsonify(ok=False, error='还没配看图 AI（全局设置 → AI 服务），先把要听写的字词手动填在下面')
            raw = _lq_pdf_render(pdf, meta['id'], max(1, int(d.get('n') or 1)), 220)
            if not raw:
                return jsonify(ok=False, error='这一页出不了图')
            from PIL import Image as _Im
            im = _Im.open(io.BytesIO(raw)).convert('RGB')
            W, H = im.size
            parts = []
            for x, y, w, h in rects:
                try:
                    box = (max(0, int(float(x) * W)), max(0, int(float(y) * H)), min(W, int((float(x) + float(w)) * W)), min(H, int((float(y) + float(h)) * H)))
                except (TypeError, ValueError):
                    continue
                if box[2] - box[0] > 8 and box[3] - box[1] > 8:
                    parts.append(im.crop(box))
            if not parts:
                return jsonify(ok=False, error='圈的框太小了')
            cw = max(p_.size[0] for p_ in parts)
            canvas = _Im.new('RGB', (cw, sum(p_.size[1] for p_ in parts) + 24 * (len(parts) - 1)), 'white')
            yy = 0
            for p_ in parts:
                canvas.paste(p_, (0, yy))
                yy += p_.size[1] + 24
            canvas.thumbnail((1600, 2400))
            buf = io.BytesIO()
            canvas.save(buf, 'JPEG', quality=88)
            lang = 'en' if d.get('lang') == 'en' else 'cn'
            ok, txt, _r, _a = _lq_ai_call([{'role': 'user', 'content': [
                {'type': 'text', 'text': _DICT_OCR_PROMPT[lang]},
                {'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode()}}]}],
                800, cfg, 60, '听写圈词')
            if not ok:
                return jsonify(ok=False, error='认字没成功：%s（可以手动填）' % str(txt or '')[:160])
            lines = []
            for ln in str(txt or '').splitlines():
                ln = re.sub(r'^\s*(?:\d+[.、)）]|[-*•·])\s*', '', ln).strip()
                if lang == 'cn':
                    ln = ' '.join(LQCN.norm(x) for x in re.split(r'[\s,，、；;]+', ln) if LQCN.norm(x))
                    lines += [x for x in ln.split() if x]
                elif re.match(r'[A-Za-z]', ln):
                    lines.append(ln[:60])
            return jsonify(ok=True, words=list(dict.fromkeys(lines))[:40])
        if act == 'save':
            member = (request.form.get('member') or '').strip()[:40]
            lang = 'en' if request.form.get('lang') == 'en' else 'cn'
            words = [x.strip() for x in (request.form.get('words') or '').splitlines() if x.strip()][:40]
            day = (request.form.get('day') or '').strip()
            today = get_local_now().strftime('%Y-%m-%d')
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', day) or day < today:
                day = today
            if not member or not words:
                flash('要选孩子，并且至少有一个要听写的字词', 'danger')
                return redirect(url_for('lq_dictpick'))
            t = LqTask(owner_id=uid, member=member, kind='dictation' if lang == 'en' else 'dict_cn',
                       title=((request.form.get('title') or '').strip() or ('听写' if lang == 'en' else '默写'))[:60],
                       target_text='\n'.join(words), target_num=0 if day == today else 1,
                       points=max(0, min(100, request.form.get('points', type=int) if request.form.get('points', type=int) is not None else 5)),
                       is_active=day == today, source='parent', day=day)
            db.session.add(t)
            db.session.commit()
            flash('已布置给 %s：%s（%d 个，%s）' % (member, t.title, len(words), '今天就能做' if day == today else day + ' 那天出现在每日打卡里'), 'success')
            return redirect(url_for('lq_dictpick'))
        if act == 'del':
            t = _lq_owned(LqTask, request.form.get('tid', type=int))
            t.is_active, t.target_num = False, -1
            db.session.commit()
            flash('已撤销', 'success')
            return redirect(url_for('lq_dictpick'))
        return jsonify(ok=False, error='不认识的操作')
    members = sorted({m.get('name') for dv in _lq_scope(LqDevice).filter_by(is_active=True).all()
                      for m in (_lq_cfg(dv).get('members') or []) if m.get('name')})
    today = get_local_now().strftime('%Y-%m-%d')
    lists = LqTask.query.filter(LqTask.owner_id == uid, LqTask.source == 'parent', LqTask.kind.in_(('dictation', 'dict_cn')),
                                LqTask.day >= today, LqTask.target_num >= 0).order_by(LqTask.day, LqTask.id).all()
    return render_template('lockquiz/dictpick.html', members=members, books=_lq_dictpick_books(uid), today=today,
                           lists=[{'id': t.id, 'member': t.member, 'title': t.title, 'day': t.day, 'kind': t.kind, 'active': t.is_active,
                                   'n': len([x for x in (t.target_text or '').splitlines() if x.strip()]), 'text': t.target_text or ''} for t in lists],
                           vis_ok=_lq_hw_cfg() is not None)


@app.route('/lockquiz/checkin', methods=['GET', 'POST'])
@login_required
def lq_checkin():
    """家长：布置每日打卡任务、看打卡视频（在线看/下载）、AI 打分与改分。"""
    _lq_guard('view')
    if request.method == 'POST':
        _lq_guard('edit')
        act = request.form.get('act')
        if act == 'task_add':
            kind = request.form.get('kind')
            if kind in dict(LQR.CHECKIN_KINDS) and (request.form.get('member') or '').strip() and (request.form.get('title') or '').strip():
                db.session.add(LqTask(owner_id=current_user.id, member=request.form['member'].strip()[:40], kind=kind,
                                      title=request.form['title'].strip()[:60], target_text=(request.form.get('target_text') or '')[:3000],
                                      target_num=request.form.get('target_num', type=int) or 0,
                                      points=max(0, min(100, request.form.get('points', type=int) or 0)), is_active=True))
                db.session.commit()
                flash('已布置打卡任务', 'success')
            else:
                flash('请填孩子、类型和任务名', 'danger')
        elif act == 'task_del':
            t = _lq_owned(LqTask, request.form.get('tid', type=int))
            t.is_active = False
            db.session.commit()
        elif act == 'dict_cfg':                             # v3.111 每日英语听写：开关 / 每天几个词 / 达标积分
            uid = current_user.id
            set_setting('lq_dict:%d' % uid, '1' if request.form.get('on') == '1' else '0')
            set_setting('lq_dict_n:%d' % uid, str(max(3, min(30, request.form.get('n', type=int) or LQW.DICT_N))))
            set_setting('lq_dict_points:%d' % uid, str(max(0, min(100, request.form.get('points', type=int) if request.form.get('points', type=int) is not None else 5))))
            if request.form.get('on') != '1':                 # 关掉：今天系统出的听写一起停用
                for t in LqTask.query.filter_by(owner_id=uid, kind='dictation', source='system', is_active=True).all():
                    t.is_active = False
                db.session.commit()
            flash('每日英语听写：%s' % ('已开启，每天 %s 个词（明天起按新数量出；今天已经出好的不变）' % get_setting('lq_dict_n:%d' % uid, '10')
                                   if request.form.get('on') == '1' else '已关闭'), 'success')
        elif act == 'dictcn_cfg':                           # ★ 2026-11-09 每日语文默写开关
            uid = current_user.id
            set_setting('lq_dictcn:%d' % uid, '1' if request.form.get('on') == '1' else '0')
            if request.form.get('on') != '1':
                for t in LqTask.query.filter_by(owner_id=uid, kind='dict_cn', source='system', is_active=True).all():
                    t.is_active = False
                db.session.commit()
            flash('每日语文默写：%s' % ('已开启（今天还没出的话，孩子下次打开打卡就有）' if request.form.get('on') == '1' else '已关闭'), 'success')
        elif act == 'ck_gate':                              # 2026-10-27 打卡完成才进桌面（默认开）
            set_setting('lq_ck_gate:%d' % current_user.id, '1' if request.form.get('on') == '1' else '0')
            flash('孩子进电脑桌面：%s' % ('答题通过 + 今天打卡完成（电脑下次同步后生效）' if request.form.get('on') == '1' else '答题通过就能进（打卡不拦）'), 'success')
        elif act == 'auto_ck':                              # 2026-10-22 系统自动布置开关（默认开）
            set_setting('lq_auto_ck:%d' % current_user.id, '1' if request.form.get('on') == '1' else '0')
            if request.form.get('on') != '1':
                for t in LqTask.query.filter_by(owner_id=current_user.id, source='system', is_active=True).all():
                    t.is_active = False
                db.session.commit()
            flash('系统自动布置打卡：%s' % ('已开启（每天按课本当前单元出英语跟读 / 语文朗读）' if request.form.get('on') == '1' else '已关闭（只做家长布置的）'), 'success')
        elif act == 'auto_ck_now':
            _n = sum(_lq_auto_tasks(current_user.id, _m) for _d in _lq_scope(LqDevice).filter_by(is_active=True).all()
                     for _m in (_lq_cfg(_d).get('members') or []) if _m.get('name'))
            flash('已按课本生成今天的打卡 %d 条' % _n if _n else '今天的系统打卡已经有了（或没设课本 / 家长已布置同类任务）', 'success' if _n else 'info')
        elif act == 'score':
            ck = _lq_owned(LqCheckin, request.form.get('cid', type=int))
            v = request.form.get('score', type=int)
            if v is not None and 0 <= v <= 100:
                ck.parent_score = v
                _lq_ck_award(ck, LqTask.query.get(ck.task_id))
                db.session.commit()
                audit('update', 'lockquiz', target='checkin:%s' % ck.id, detail='打卡改分为 %s' % v)
        return redirect(url_for('lq_checkin', member=request.args.get('member', ''), start=request.args.get('start', ''),
                                end=request.args.get('end', ''), cid=request.form.get('cid', type=int) or None))
    _lq_fix_stuck(current_user.id)
    # 视频保留天数：过期的删掉（文件 + 截图），记录留着
    try:
        _days = max(1, int(get_setting('lq_ck_days', '60') or 60))
    except ValueError:
        _days = 60
    for old in LqCheckin.query.filter(LqCheckin.owner_id == current_user.id,
                                      LqCheckin.created_at < get_local_now() - timedelta(days=_days),
                                      LqCheckin.video_path != '').limit(50).all():
        try:
            os.remove(old.video_path)
        except OSError:
            _swallow()
        old.video_path, old.frames_json = '', None
    db.session.commit()
    f, _days, day_from, day_to = _lq_range_args(default_days=14)
    q = _lq_scope(LqCheckin).filter(LqCheckin.status != 'uploading', LqCheckin.day >= day_from, LqCheckin.day <= day_to)
    if f['member']:
        q = q.filter(LqCheckin.member == f['member'])
    cks = q.order_by(LqCheckin.id.desc()).limit(300).all()
    cur = _lq_owned(LqCheckin, request.args.get('cid', type=int)) if request.args.get('cid', type=int) else None
    if cur is not None and cur not in cks:
        cks = [cur] + cks
    for _d in _lq_scope(LqDevice).filter_by(is_active=True).all():        # 2026-10-22 打开页面时把今天的系统打卡补上（幂等）
        for _m in (_lq_cfg(_d).get('members') or []):
            if _m.get('name'):
                _lq_auto_tasks(_d.owner_id, _m)
    tasks = _lq_scope(LqTask).filter_by(is_active=True).order_by(LqTask.member, LqTask.id).all()
    members = sorted({m.get('name') for d in _lq_scope(LqDevice).filter_by(is_active=True).all()
                      for m in (_lq_cfg(d).get('members') or []) if m.get('name')})
    import lq_textbooks as _TB
    poems = [(p[0], p[1], p[2].replace('|', '，') + '。') for b in _TB.BOOKS.values() for u in b['units'] for p in u.get('poems', [])]
    return render_template('lockquiz/checkin.html', cks=cks, pub={c.id: _lq_ck_public(c) for c in cks}, tasks=tasks, f=f, cur=cur,
                           members=members, kinds=LQR.CHECKIN_KINDS, kind_name=dict(LQR.CHECKIN_KINDS), poems=poems,
                           dict_on=_lq_dict_on(current_user.id), dict_n=_lq_dict_n(current_user.id),
                           dictcn_on=_lq_dictcn_on(current_user.id),
                           dict_points=int(get_setting('lq_dict_points:%d' % current_user.id, '') or get_setting('lq_auto_ck_points', '5') or 5),
                           passline=LQR.CHECKIN_PASS, keep_days=_days, auto_ck=_lq_auto_ck_on(current_user.id),
                           ck_gate=_lq_ck_gate_on(current_user.id))


@app.route('/lockquiz/ck_video/<int:cid>')
@login_required
def lq_ck_video(cid):
    """家长看 / 下载打卡视频（?dl=1 下载）。只给本家庭，记日志。"""
    _lq_guard('view')
    ck = _lq_owned(LqCheckin, cid)
    if not os.path.exists(ck.video_path or ''):
        abort(404)
    dl = request.args.get('dl') == '1'
    _lq_media_audit('checkin:%s' % cid, '%s打卡视频' % ('下载' if dl else '查看'), always=dl)
    ext = os.path.splitext(ck.video_path)[1] or '.mp4'
    return send_file(ck.video_path, conditional=True, as_attachment=dl,
                     download_name='%s-%s-%s%s' % (ck.member, ck.day, ck.title, ext))


# ═══════════════ 本机 OCR（2026-10-22「批改作业不用 AI 最好，AI 费用高」）：RapidOCR（ONNX，免费、不联网）→ 没装退到 Tesseract ═══════════════
_OCR_ENGINE = {}


def local_ocr_lines(path):
    """图片 → [(文字, 框[[x,y]×4], 置信度)]；本机都认不了返回 None。回归里会替换。"""
    eng = _OCR_ENGINE.get('rapid')
    if eng is None and 'rapid' not in _OCR_ENGINE:
        try:
            from rapidocr_onnxruntime import RapidOCR as _RO
            eng = _RO()
        except Exception as e:                               # noqa: BLE001  没装 / 缺系统库（libGL）
            app.logger.info('[本机OCR] RapidOCR 不可用：%s', str(e)[:160])
            eng = False
        _OCR_ENGINE['rapid'] = eng
    if eng:
        try:
            res, _el = eng(path)
            return [(r[1], [[float(a), float(b)] for a, b in r[0]], float(r[2] or 0)) for r in (res or [])]
        except Exception as e:                               # noqa: BLE001
            app.logger.warning('[本机OCR] 识别出错：%s', str(e)[:160])
    try:
        import pytesseract as _pt
        from PIL import Image as _Im
        d = _pt.image_to_data(_Im.open(path), lang='chi_sim+eng', config='--psm 6', output_type=_pt.Output.DICT)
        rows = {}
        for i, w in enumerate(d['text']):
            if not str(w).strip():
                continue
            k = (d['block_num'][i], d['par_num'][i], d['line_num'][i])
            x, y, ww, hh = d['left'][i], d['top'][i], d['width'][i], d['height'][i]
            r = rows.setdefault(k, {'t': [], 'x0': x, 'y0': y, 'x1': x + ww, 'y1': y + hh, 'c': []})
            r['t'].append(str(w))
            r['x0'], r['y0'], r['x1'], r['y1'] = min(r['x0'], x), min(r['y0'], y), max(r['x1'], x + ww), max(r['y1'], y + hh)
            try:
                r['c'].append(float(d['conf'][i]) / 100.0)
            except (TypeError, ValueError):
                _swallow()
        return [(' '.join(r['t']), [[r['x0'], r['y0']], [r['x1'], r['y0']], [r['x1'], r['y1']], [r['x0'], r['y1']]],
                 (sum(r['c']) / len(r['c'])) if r['c'] else 0.5) for r in rows.values()]
    except Exception:                                        # noqa: BLE001
        return None


def _lq_ocr_probe():
    """本机 OCR 能不能用（设置页显示）。"""
    if _OCR_ENGINE.get('rapid'):
        return 'RapidOCR'
    try:
        import rapidocr_onnxruntime  # noqa: F401
        return 'RapidOCR'
    except Exception:                                        # noqa: BLE001
        _swallow()
    try:
        import shutil as _sh
        return 'Tesseract' if _sh.which('tesseract') else ''
    except Exception:                                        # noqa: BLE001
        return ''


def as_ocr_text(path):
    lines = local_ocr_lines(path)
    return '\n'.join(t for t, _b, _c in (lines or []))


LQ_HW_MODES = [('local', '只用本机批改（免费，推荐）'), ('local_ai', '本机先改，认不出的再交 AI'), ('ai', '全部交 AI 批改（费用最高）')]


def _lq_hw_local(hw):
    """本机批改：OCR 每张照片 → 认出计算题 → 程序重算判对错 + 不含答案的讲解。→ (items, right, n, 认出的行数)"""
    items, nlines = [], 0
    for pi_, p in enumerate(json.loads(hw.images_json or '[]')):
        lines = local_ocr_lines(p)
        if lines is None:
            return None
        nlines += len(lines)
        items += LQR.ocr_line_items(lines, pi_)
    for i, it in enumerate(items):
        it['no'] = str(i + 1)
    got, right, n = LQR.grade_local(items)
    return got, right, n, nlines


# ═══════════════ 打卡 / 作业自动发群（2026-10-22 现场：「打卡作业需要可以自动发的微信群，比如视频，照片等等」）═══════════════
# 企业微信群机器人：文字 + 照片（≤2MB 自动压缩）+ 视频（≤20MB 当文件发，超了发观看链接）全自动；
# 钉钉 / 飞书群机器人：机器人接口不能直接传文件 → 发 markdown / 富文本卡片（照片缩略 + 观看链接）；
# 个人微信群：微信没有给个人群发消息的官方接口（第三方外挂违反微信协议、会封号，不做）→ 每条打卡 / 作业都有「分享页」，
#   打卡页点「转发」复制链接，粘到微信群里点开就能看视频、照片和 AI 打分（30 天有效，凭签名、不用登录）。
from lq_models import LqGroupPush, LqGroupPushLog   # noqa: E402

LQ_GRP_KINDS = [('wecom', '企业微信群机器人'), ('dingtalk', '钉钉群机器人'), ('feishu', '飞书群机器人'), ('wechat_pc', '电脑微信（孩子在电脑上打完卡，弹出微信、选好群，孩子点发送）')]
LQ_SHARE_DAYS = 30


def _lq_share_sig(kind, oid, exp):
    return _lq_hmac.new(str(app.secret_key).encode(), ('lqshare:%s:%s:%s' % (kind, oid, exp)).encode(), hashlib.sha256).hexdigest()[:32]


def _lq_share_url(kind, obj, base=None):
    exp = int(time.time()) + LQ_SHARE_DAYS * 86400
    b = (base or getattr(obj, 'base_url', '') or _lq_base_any(getattr(obj, 'owner_id', None)) or '').rstrip('/')
    return '%s/lq/share/%s/%d/%d/%s' % (b, kind, obj.id, exp, _lq_share_sig(kind, obj.id, exp))


def _lq_base_any(owner_id=None):
    """后台线程里也能拿到对外地址：家庭答题对外地址 → 请求里的地址 → 这家最近一次打卡记下的地址 → 反向代理设置的地址。"""
    u = (get_setting('lq_public_url', '') or '').strip().rstrip('/')
    if u:
        return u
    if has_request_context():
        return request.url_root.rstrip('/')
    ck = LqCheckin.query.filter(LqCheckin.base_url.isnot(None), LqCheckin.base_url != '')
    if owner_id:
        ck = ck.filter_by(owner_id=owner_id)
    ck = ck.order_by(LqCheckin.id.desc()).first()
    return (ck.base_url if ck else '') or (get_setting('proxy_base_url', '') or '').rstrip('/')


def _lq_share_file_url(kind, oid, idx, exp, sig, base=''):
    return '%s/lq/sharefile/%s/%d/%d/%d/%s' % (base.rstrip('/'), kind, oid, idx, exp, sig)


def _lq_grp_text(kind, obj):
    """群里那段文字（企业微信 / 钉钉 / 飞书共用）。"""
    if kind == 'checkin':
        sc = obj.parent_score if obj.parent_score is not None else obj.score
        try:
            d = json.loads(obj.detail_json or '{}')
        except ValueError:
            d = {}
        star = '⭐' * (3 if (sc or 0) >= 90 else 2 if (sc or 0) >= 75 else 1 if (sc or 0) >= LQR.CHECKIN_PASS else 0)
        extra = ''
        if obj.kind in ('read_cn', 'read_en') and d.get('total'):
            extra = '读对 %s / %s' % (d.get('matched'), d.get('total'))
        elif obj.kind == 'sport' and obj.self_count is not None:
            extra = '完成 %s 次' % obj.self_count
        elif obj.duration:
            extra = '时长 %d 分 %02d 秒' % (obj.duration // 60, obj.duration % 60)
        return '🎬 %s %s 打卡「%s」\nAI 老师打分：%s 分 %s%s' % (obj.member, obj.day, obj.title, sc if sc is not None else '—', star,
                                                         ('\n' + extra) if extra else '')
    n, r = obj.n_items or 0, obj.n_right or 0
    return '📝 %s %s 作业打卡%s\n共 %d 题，对 %d 题%s' % (obj.member, obj.day, ('（%s）' % obj.subject) if obj.subject else '', n, r,
                                                ('\n知识点：%s' % obj.topics) if obj.topics else '')


def _lq_http_json(url, payload, timeout=20):
    import urllib.request as _ur
    req = _ur.Request(url, data=json.dumps(payload, ensure_ascii=False).encode('utf-8'), headers={'Content-Type': 'application/json'})
    with _ur.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode('utf-8', 'ignore')
    try:
        js = json.loads(body or '{}')
    except ValueError:
        js = {}
    code = js.get('errcode', js.get('code', js.get('StatusCode', 0)))
    if code not in (0, None, '0'):
        raise RuntimeError('%s %s' % (code, js.get('errmsg') or js.get('msg') or body[:120]))
    return js


def _lq_wecom_upload(webhook, path, fname):
    """企业微信群机器人上传文件（≤20MB）→ media_id。"""
    import urllib.request as _ur, uuid as _uuid
    key = re.search(r'key=([\w\-]+)', webhook or '')
    if not key:
        raise RuntimeError('机器人地址里没有 key=')
    bd = '----lq%s' % _uuid.uuid4().hex
    with open(path, 'rb') as fp:
        data = fp.read()
    body = ('--%s\r\nContent-Disposition: form-data; name="media"; filename="%s"; filelength=%d\r\nContent-Type: application/octet-stream\r\n\r\n'
            % (bd, fname, len(data))).encode('utf-8') + data + ('\r\n--%s--\r\n' % bd).encode()
    req = _ur.Request('https://qyapi.weixin.qq.com/cgi-bin/webhook/upload_media?key=%s&type=file' % key.group(1), data=body,
                      headers={'Content-Type': 'multipart/form-data; boundary=%s' % bd})
    with _ur.urlopen(req, timeout=120) as resp:
        js = json.loads(resp.read().decode('utf-8', 'ignore') or '{}')
    if js.get('errcode') not in (0, None) or not js.get('media_id'):
        raise RuntimeError('上传文件失败：%s' % (js.get('errmsg') or js))
    return js['media_id']


def _lq_grp_img_b64(path, limit=2 * 1024 * 1024):
    """照片转 base64（企业微信限 2MB，超了自动压缩成 JPG）。→ (b64, md5)"""
    import base64 as _b, io as _io
    with open(path, 'rb') as fp:
        raw = fp.read()
    if len(raw) > limit or not raw[:3] in (b'\xff\xd8\xff',) and not raw[:4] == b'\x89PNG':
        try:
            from PIL import Image as _Im
            im = _Im.open(_io.BytesIO(raw)).convert('RGB')
            q, side = 85, 2000
            while True:
                im2 = im.copy()
                im2.thumbnail((side, side))
                buf = _io.BytesIO()
                im2.save(buf, 'JPEG', quality=q)
                raw = buf.getvalue()
                if len(raw) <= limit or q <= 40:
                    break
                q, side = q - 10, int(side * 0.85)
        except Exception:                                    # noqa: BLE001
            _swallow()
    return _b.b64encode(raw).decode('ascii'), hashlib.md5(raw).hexdigest()


def _lq_sign_url(kind, url, secret):
    """钉钉 / 飞书「加签」。"""
    import base64 as _b, urllib.parse as _up
    ts = int(time.time())
    if kind == 'dingtalk':
        ms = ts * 1000
        sig = _b.b64encode(_lq_hmac.new(secret.encode(), ('%d\n%s' % (ms, secret)).encode(), hashlib.sha256).digest()).decode()
        return url + ('&' if '?' in url else '?') + 'timestamp=%d&sign=%s' % (ms, _up.quote_plus(sig)), None
    sig = _b.b64encode(_lq_hmac.new(('%d\n%s' % (ts, secret)).encode(), b'', hashlib.sha256).digest()).decode()
    return url, {'timestamp': str(ts), 'sign': sig}


def _lq_grp_media(kind, obj):
    """要发出去的文件：打卡 → [视频]；作业 → [照片…]（只取还在的）。"""
    if kind == 'checkin':
        return [obj.video_path] if obj.video_path and os.path.exists(obj.video_path) else []
    try:
        return [p for p in json.loads(obj.images_json or '[]') if p and os.path.exists(p)]
    except ValueError:
        return []


def _lq_grp_send_one(gp, kind, obj, share):
    """发一个群。返回 (ok, 说明)。"""
    url = _ship_dec(gp.webhook_enc or '')
    if not url:
        return False, '没填机器人地址'
    text = _lq_grp_text(kind, obj)
    media = _lq_grp_media(kind, obj) if gp.with_media else []
    if gp.kind == 'wecom':
        _lq_http_json(url, {'msgtype': 'text', 'text': {'content': '%s\n👉 点开看%s：%s' % (text, '视频' if kind == 'checkin' else '照片和批改', share)}})
        sent = 0
        for p in media[:9]:
            if kind == 'homework':
                b64, md5 = _lq_grp_img_b64(p)
                _lq_http_json(url, {'msgtype': 'image', 'image': {'base64': b64, 'md5': md5}})
                sent += 1
            elif os.path.getsize(p) <= 20 * 1024 * 1024:
                ext = os.path.splitext(p)[1] or '.mp4'
                mid = _lq_wecom_upload(url, p, '%s-%s-%s%s' % (obj.member, obj.day, obj.title, ext))
                _lq_http_json(url, {'msgtype': 'file', 'file': {'media_id': mid}})
                sent += 1
        return True, '已发到企业微信群' + ('（含 %d 个%s）' % (sent, '视频' if kind == 'checkin' else '照片') if sent else '')
    sec = _ship_dec(gp.secret_enc or '')
    exp_sig = re.search(r'/lq/share/\w+/\d+/(\d+)/(\w+)', share)
    imgs = []
    if kind == 'homework' and exp_sig:
        base = share.split('/lq/share/')[0]
        imgs = [_lq_share_file_url('homework', obj.id, i, int(exp_sig.group(1)), exp_sig.group(2), base) for i in range(len(media[:4]))]
    if gp.kind == 'dingtalk':
        md = '### %s\n\n%s\n\n%s\n\n[👉 点开看%s](%s)' % (text.split('\n')[0], '\n\n'.join(text.split('\n')[1:]),
                                                       '\n\n'.join('![](%s)' % u for u in imgs), '视频' if kind == 'checkin' else '照片和批改', share)
        u2, _h = _lq_sign_url('dingtalk', url, sec) if sec else (url, None)
        _lq_http_json(u2, {'msgtype': 'markdown', 'markdown': {'title': text.split('\n')[0][:30], 'text': md}})
        return True, '已发到钉钉群'
    body = {'msg_type': 'post', 'content': {'post': {'zh_cn': {'title': text.split('\n')[0], 'content': [
        [{'tag': 'text', 'text': '\n'.join(text.split('\n')[1:])}],
        [{'tag': 'a', 'text': '👉 点开看%s' % ('视频' if kind == 'checkin' else '照片和批改'), 'href': share}]]}}}}
    if sec:
        _u, extra = _lq_sign_url('feishu', url, sec)
        body.update(extra)
    _lq_http_json(url, body)
    return True, '已发到飞书群'


def _lq_grp_dispatch(kind, oid, force_push_id=None):
    """一条打卡 / 作业打完分后：按家长配置自动发到群（每个群只发一次；force_push_id = 家长点「重发」）。后台线程里跑，失败不影响打分。"""
    with app.app_context():
        obj = (LqCheckin if kind == 'checkin' else LqHomework).query.get(oid)
        if obj is None or obj.status != 'done':
            return 0
        q = LqGroupPush.query.filter(LqGroupPush.owner_id == obj.owner_id, LqGroupPush.enabled.is_(True), LqGroupPush.kind != 'wechat_pc')
        if force_push_id:
            q = LqGroupPush.query.filter_by(owner_id=obj.owner_id, id=force_push_id)
        n = 0
        share = None
        for gp in q.all():
            if not force_push_id:
                if not (gp.send_checkin if kind == 'checkin' else gp.send_homework):
                    continue
                mem = [m.strip() for m in (gp.members or '').replace('，', ',').split(',') if m.strip()]
                if mem and obj.member not in mem:
                    continue
                if gp.only_pass and kind == 'checkin' and not _lq_ck_passed(obj):
                    continue
                if LqGroupPushLog.query.filter_by(push_id=gp.id, ref_type=kind, ref_id=obj.id, ok=True).first():
                    continue
            share = share or _lq_share_url(kind, obj)
            try:
                ok, msg = _lq_grp_send_one(gp, kind, obj, share)
            except Exception as e:                           # noqa: BLE001
                ok, msg = False, ('发送失败：%s' % e)[:280]
            db.session.add(LqGroupPushLog(push_id=gp.id, owner_id=obj.owner_id, ref_type=kind, ref_id=obj.id, ok=ok, msg=msg[:300]))
            gp.last_at, gp.last_msg = get_local_now(), ('%s：%s' % (obj.member, msg))[:300]
            n += 1 if ok else 0
        db.session.commit()
        return n


def _lq_grp_async(kind, oid):
    if not LqGroupPush.query.filter_by(enabled=True).first():
        return
    if app.config.get('TESTING') or os.environ.get('OT_REGRESS_SYNC'):
        _lq_grp_dispatch(kind, oid)
        return
    threading.Thread(target=_lq_grp_dispatch, args=(kind, oid), daemon=True).start()


@app.template_global()
def lq_grp_list():
    try:
        return LqGroupPush.query.filter_by(owner_id=current_user.id).order_by(LqGroupPush.id).all()
    except Exception:                                        # noqa: BLE001
        return []


@app.template_global()
def lq_grp_members():
    try:
        return sorted({m.get('name') for d in LqDevice.query.filter_by(owner_id=current_user.id, is_active=True).all()
                       for m in (_lq_cfg(d).get('members') or []) if m.get('name')})
    except Exception:                                        # noqa: BLE001
        return []


app.jinja_env.globals['lq_grp_kinds'] = LQ_GRP_KINDS


@app.route('/lockquiz/group_push', methods=['POST'])
@login_required
def lq_group_push():
    """家长配置「自动发到群」：新增 / 修改 / 删除 / 启停 / 测试 / 重发某条打卡或作业。"""
    _lq_guard('edit')
    act = request.form.get('act')
    back = request.form.get('back') or url_for('lq_checkin')
    if not back.startswith('/'):
        back = url_for('lq_checkin')
    gp = None
    if request.form.get('gid', type=int):
        gp = LqGroupPush.query.filter_by(id=request.form.get('gid', type=int), owner_id=current_user.id).first_or_404()
    if act == 'save':
        url = (request.form.get('webhook') or '').strip()
        kind = request.form.get('kind') if request.form.get('kind') in dict(LQ_GRP_KINDS) else 'wecom'
        if kind == 'wechat_pc':
            if not (request.form.get('name') or '').strip():
                flash('「电脑微信」要填微信群名（和微信里的群名一样，电脑上会按这个名字搜群）', 'danger')
                return redirect(back)
            url = ''
        elif gp is None and not url:
            flash('请填群机器人地址（Webhook）', 'danger')
            return redirect(back)
        if url and not re.match(r'^https://(qyapi\.weixin\.qq\.com|oapi\.dingtalk\.com|open\.feishu\.cn|open\.larksuite\.com)/', url):
            flash('机器人地址不对：企业微信 https://qyapi.weixin.qq.com/…、钉钉 https://oapi.dingtalk.com/…、飞书 https://open.feishu.cn/…', 'danger')
            return redirect(back)
        if gp is None:
            gp = LqGroupPush(owner_id=current_user.id)
            db.session.add(gp)
        gp.name = (request.form.get('name') or '').strip()[:60] if kind == 'wechat_pc' else (request.form.get('name') or LQ_GRP_KINDS[[k for k, _ in LQ_GRP_KINDS].index(kind)][1])[:60]
        gp.kind = kind
        if url:
            gp.webhook_enc = _ship_enc(url)
        if (request.form.get('secret') or '').strip():
            gp.secret_enc = _ship_enc(request.form['secret'].strip())
        gp.members = ','.join(request.form.getlist('members'))[:300]
        gp.send_checkin = request.form.get('send_checkin') == '1'
        gp.send_homework = request.form.get('send_homework') == '1'
        gp.only_pass = request.form.get('only_pass') == '1'
        gp.with_media = request.form.get('with_media') == '1'
        gp.enabled = True
        db.session.commit()
        audit('update', 'lockquiz', target='group_push:%s' % gp.id, detail='自动发群：%s' % gp.name)
        flash('已保存「%s」：以后打卡 / 作业打完分自动发到群' % gp.name, 'success')
    elif act == 'toggle' and gp:
        gp.enabled = not gp.enabled
        db.session.commit()
        flash('「%s」已%s' % (gp.name, '启用' if gp.enabled else '停用'), 'success')
    elif act == 'delete' and gp:
        LqGroupPushLog.query.filter_by(push_id=gp.id).delete()
        _nm = gp.name
        db.session.delete(gp)
        db.session.commit()
        flash('已删除群「%s」的自动推送' % _nm, 'success')
    elif act == 'test' and gp and gp.kind == 'wechat_pc':
        flash('「电脑微信」不用测试：孩子下次在电脑上打完卡，会自动弹出微信打开「%s」' % gp.name, 'info')
    elif act == 'test' and gp:
        try:
            url = _ship_dec(gp.webhook_enc or '')
            if gp.kind == 'wecom':
                _lq_http_json(url, {'msgtype': 'text', 'text': {'content': '✅ 家庭答题：群推送测试成功，以后打卡 / 作业会自动发到这里'}})
            elif gp.kind == 'dingtalk':
                sec = _ship_dec(gp.secret_enc or '')
                u2, _x = _lq_sign_url('dingtalk', url, sec) if sec else (url, None)
                _lq_http_json(u2, {'msgtype': 'text', 'text': {'content': '✅ 家庭答题：群推送测试成功'}})
            else:
                body = {'msg_type': 'text', 'content': {'text': '✅ 家庭答题：群推送测试成功'}}
                sec = _ship_dec(gp.secret_enc or '')
                if sec:
                    body.update(_lq_sign_url('feishu', url, sec)[1])
                _lq_http_json(url, body)
            gp.last_at, gp.last_msg = get_local_now(), '测试成功'
            flash('测试消息已发出，去群里看看', 'success')
        except Exception as e:                               # noqa: BLE001
            gp.last_at, gp.last_msg = get_local_now(), ('测试失败：%s' % e)[:300]
            flash('测试失败：%s（检查机器人地址；钉钉 / 飞书开了「加签」要填密钥，开了「关键词」要包含「家庭答题」）' % str(e)[:200], 'danger')
        db.session.commit()
    elif act == 'resend':
        kind = 'homework' if request.form.get('ref_type') == 'homework' else 'checkin'
        obj = _lq_owned(LqCheckin if kind == 'checkin' else LqHomework, request.form.get('ref_id', type=int))
        pids = [g.id for g in LqGroupPush.query.filter(LqGroupPush.owner_id == current_user.id, LqGroupPush.enabled.is_(True), LqGroupPush.kind != 'wechat_pc').all()]
        if not pids:
            flash('还没配置群机器人：在「每日打卡」页「自动发到群」里加一个', 'warning')
        n = sum(_lq_grp_dispatch(kind, obj.id, force_push_id=pid) for pid in pids)
        if pids:
            flash('已发到 %d 个群' % n if n else '发送失败，看「自动发到群」里的最近结果', 'success' if n else 'danger')
    return redirect(back)


# ★ 2026-10-22「电脑端不能给孩子复制等情况，最好是电脑端完成马上弹出微信及转发，孩子只需要确认群即可发」：
#   家长在「自动发到群」里加一个「电脑微信」：填微信群名。孩子在电脑锁屏里打完卡 / 交完作业一回到锁屏，电脑端（2.58）马上：
#   把视频 / 照片放进剪贴板 → 拉起电脑版微信 → 搜到这个群并打开 → 粘贴好；孩子只看一眼群名对不对、点「发送」。孩子不用复制、不用找群。
LQ_PC_SHARE_MIN = 40                                          # 打完多久之内的才弹（分钟）


def _lq_pc_groups(owner_id, member, kind):
    out = []
    for g in LqGroupPush.query.filter_by(owner_id=owner_id, kind='wechat_pc', enabled=True).all():
        mem = [m.strip() for m in (g.members or '').replace('，', ',').split(',') if m.strip()]
        if mem and member not in mem:
            continue
        if not (g.send_checkin if kind == 'checkin' else g.send_homework):
            continue
        out.append(g)
    return out


@app.route('/api/lockquiz/share-pending', methods=['POST'])
def api_lockquiz_share_pending():
    """电脑端：这个孩子刚打完的卡 / 刚交的作业，要不要弹微信转发（家长配了「电脑微信」群才有）。"""
    dev = _lq_device_auth()
    if dev is None:
        return jsonify(ok=False, error='设备未配对或密钥不对'), 401
    member = str((request.get_json(silent=True) or {}).get('member') or '')
    since = get_local_now() - timedelta(minutes=LQ_PC_SHARE_MIN)
    items = []
    for kind, M in (('checkin', LqCheckin), ('homework', LqHomework)):
        q = M.query.filter(M.owner_id == dev.owner_id, M.member == member, M.created_at >= since)
        q = q.filter(M.status.in_(('scoring', 'done'))) if kind == 'checkin' else q.filter(M.status.in_(('grading', 'done')))
        for obj in q.order_by(M.id.desc()).limit(3).all():
            for g in _lq_pc_groups(dev.owner_id, member, kind):
                if LqGroupPushLog.query.filter_by(push_id=g.id, ref_type=kind, ref_id=obj.id).first():
                    continue
                media = _lq_grp_media(kind, obj)
                if not media:
                    continue
                url = _lq_share_url(kind, obj, _lq_base_any(dev.owner_id))
                m = re.search(r'/lq/share/\w+/\d+/(\d+)/(\w+)', url)
                base = url.split('/lq/share/')[0]
                txt = _lq_grp_text(kind, obj) if obj.status == 'done' else ('🎬 %s %s 打卡「%s」（AI 老师打分中）' % (obj.member, obj.day, obj.title) if kind == 'checkin'
                                                                            else '📝 %s %s 交了作业（批改中）' % (obj.member, obj.day))
                items.append({'kind': kind, 'id': obj.id, 'group': g.name, 'gid': g.id, 'text': txt, 'link': url,
                              'files': [{'url': _lq_share_file_url(kind, obj.id, i, int(m.group(1)), m.group(2), base),
                                         'name': '%s-%s-%s%s' % (obj.member, obj.day, getattr(obj, 'title', '') or '作业%d' % (i + 1), (os.path.splitext(p)[1] or '.jpg').lower()),
                                         'size': os.path.getsize(p)} for i, p in enumerate(media[:9])]})
    return jsonify(ok=True, items=items[:2])


@app.route('/api/lockquiz/share-done', methods=['POST'])
def api_lockquiz_share_done():
    """电脑端：孩子在微信里点了发送（或者选了「不发了」），记一笔，不再弹。"""
    dev = _lq_device_auth()
    if dev is None:
        return jsonify(ok=False, error='设备未配对或密钥不对'), 401
    d = request.get_json(silent=True) or {}
    kind = 'homework' if d.get('kind') == 'homework' else 'checkin'
    obj = (LqCheckin if kind == 'checkin' else LqHomework).query.get(int(d.get('id') or 0))
    g = LqGroupPush.query.get(int(d.get('gid') or 0))
    if obj is None or obj.owner_id != dev.owner_id or g is None or g.owner_id != dev.owner_id:
        return jsonify(ok=False, error='找不到这条记录'), 404
    sent = bool(d.get('sent'))
    msg = ('电脑微信：已发到「%s」' % g.name) if sent else ('电脑微信：没发（%s）' % (str(d.get('why') or '孩子选了不发')[:100]))
    db.session.add(LqGroupPushLog(push_id=g.id, owner_id=dev.owner_id, ref_type=kind, ref_id=obj.id, ok=sent, msg=msg[:300]))
    g.last_at, g.last_msg = get_local_now(), ('%s：%s' % (obj.member, msg))[:300]
    db.session.commit()
    return jsonify(ok=True)


@app.route('/lockquiz/share_link')
@login_required
def lq_share_link():
    """家长点「转发」：拿分享页链接（个人微信群就复制这个链接粘过去）。"""
    _lq_guard('view')
    kind = 'homework' if request.args.get('t') == 'homework' else 'checkin'
    obj = _lq_owned(LqCheckin if kind == 'checkin' else LqHomework, request.args.get('id', type=int))
    _lq_media_audit('%s:%s' % (kind, obj.id), '生成分享链接', always=True)
    url = _lq_share_url(kind, obj, request.host_url)
    m = re.search(r'/lq/share/\w+/\d+/(\d+)/(\w+)', url)
    files = []
    for i, p in enumerate(_lq_grp_media(kind, obj)):
        ext = (os.path.splitext(p)[1] or '.jpg').lower()
        files.append({'url': _lq_share_file_url(kind, obj.id, i, int(m.group(1)), m.group(2), ''), 'size': os.path.getsize(p),
                      'name': '%s-%s-%s%s' % (obj.member, obj.day, getattr(obj, 'title', '') or '作业%d' % (i + 1), ext),
                      'type': {'.webm': 'video/webm', '.mp4': 'video/mp4', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg'}.get(ext, 'application/octet-stream')})
    return jsonify(ok=True, url=url, text=_lq_grp_text(kind, obj), days=LQ_SHARE_DAYS, files=files)


@app.route('/lockquiz/share_done', methods=['POST'])
@login_required
def lq_share_done():
    """手机「转发」→ 系统分享面板选了微信、发完回来：后台记一笔（前台不弹任何东西）。"""
    _lq_guard('view')
    kind = 'homework' if request.form.get('t') == 'homework' else 'checkin'
    obj = _lq_owned(LqCheckin if kind == 'checkin' else LqHomework, request.form.get('id', type=int))
    via = (request.form.get('via') or 'share')[:20]
    db.session.add(LqGroupPushLog(push_id=0, owner_id=obj.owner_id, ref_type=kind, ref_id=obj.id, ok=True,
                                  msg={'share': '已用手机分享转发（微信）', 'desktop': '已打开电脑微信转发'}.get(via, '已转发')))
    db.session.commit()
    return jsonify(ok=True)


def _lq_share_obj(kind, oid, exp, sig):
    if kind not in ('checkin', 'homework') or exp < time.time() or not _lq_hmac.compare_digest(sig, _lq_share_sig(kind, oid, exp)):
        return None
    return (LqCheckin if kind == 'checkin' else LqHomework).query.get(oid)


@app.route('/lq/share/<kind>/<int:oid>/<int:exp>/<sig>')
def lq_share_page(kind, oid, exp, sig):
    """分享页（不登录、凭签名、30 天有效）：发到微信群 / 钉钉群里点开看打卡视频或作业照片 + AI 打分。"""
    obj = _lq_share_obj(kind, oid, exp, sig)
    if obj is None:
        return '链接已过期或不正确', 403
    media = _lq_grp_media(kind, obj)
    files = [_lq_share_file_url(kind, oid, i, exp, sig) for i in range(len(media))]
    pub = _lq_ck_public(obj) if kind == 'checkin' else _lq_hw_public(obj)
    return render_template('lockquiz/share.html', kind=kind, o=obj, files=files, pub=pub, text=_lq_grp_text(kind, obj), passline=LQR.CHECKIN_PASS)


@app.route('/lq/sharefile/<kind>/<int:oid>/<int:idx>/<int:exp>/<sig>')
def lq_share_file(kind, oid, idx, exp, sig):
    obj = _lq_share_obj(kind, oid, exp, sig)
    if obj is None:
        return 'forbidden', 403
    media = _lq_grp_media(kind, obj)
    if idx < 0 or idx >= len(media):
        return 'not found', 404
    return send_file(media[idx], conditional=True)




# ═══════════════════════════════════════════════════════════════════════════════
# ↓↓↓ 从 CRM app.py 搬过来的家庭打卡 / 宠物 / 商城（CRM 原 141057 行起）
# ════════════════════════════════════════════════════════════════════════
# 家庭打卡 · 宠物 / 商城 / 报表（2026-10-23 PRD「家庭答题 · 打卡养宠物」一期）
#   · 打卡不直接变积分，而是变成宠物物资（粮食 / 玩具 / 书本 / 肥皂 / 经验）；积分体系不变，两套并行
#   · 唯一入口 pet_award()：答题 / 单元测 / 运动 / 英语 / 看课 / 作业 / 家长自定义打卡完成后调用；source_id 唯一 → 重复提交、离线补发都不重复发；
#     同来源同日只按最高分发，更高分来了补差
#   · 0 点结算（start_lqpet_scheduler，另外每次读状态也会顺手补结算，后台线程没起也不漏）：衰减、streak、饥饿 / 生病 / 停止成长、电脑停用
#   · 孩子端（iPad 网页 / 电脑锁屏里受控 Edge 打开 / 宠物墙）萌系；家长端按 CRM 标准化（侧栏「家庭打卡 → 宠物 / 商城 / 报表」，权限分开）
#   · 规则与目录、画图都在 lqpet.py
# ════════════════════════════════════════════════════════════════════════
import math
import lqpet as LQP2
from lq_models import (PetConfig, Pet, PetInventory, PetEvent, PetActionLog, PetStreak, PetCalendar, PetCoopGoal, PetWardrobe,   # noqa: E402
                    ShopItem, ShopOrder, PcTimeVoucher, PcTimeLog, PraiseDef, PraiseLog, WallDevice, ShopItemDraft, WishItem,
                    PetSaving, PetDailyStat, PetBadge, PetWeekly)

LQF_MEDIA = os.path.join(os.environ.get('OT_LQ_MEDIA_DIR') or os.path.join(app.instance_path, 'lq_media'), 'shop')

PET_CFG_DEFAULT = {
    'enabled': {},                       # {kid_id: False} 停用（冻结所有状态）；没写 = 启用
    'kid_mode': {},                      # {kid_id: 'auto' / 'kid' / 'std'}；auto = 幼儿园年级自动幼儿模式
    'supply': None,                      # None = lqpet.SUPPLY_DEFAULT
    'valid_rule': 'quiz',                # quiz = 完成锁屏答题；any:N = 任意 N 项打卡
    'decay': dict(LQP2.DECAY_DEFAULT),
    'makeup_monthly': 1,
    'allow_downgrade': False,
    'violation_sad': False,              # 违规（重启扣分）时宠物也难过（只降心情）
    'ban': {'on': True, 'first': 3, 'step': 2, 'days': 2},
    'sound': True,
    'wallpaper': True,
    'coop': True,
    'cheers': None,                      # None = 预置 50 条
    'voucher': dict(LQP2.VOUCHER_RULES),
    'snack': dict(LQP2.SNACK_RULES),
    'repeat_days': LQP2.REPEAT_DAYS,
    'interest_rate': 0.05, 'interest_cap': 50, 'saving_lock_days': 7,
    'wish_max': 3, 'wish_confirm_over': 3000,
    'daily_report': '20:30',
    'auto_difficulty': True,             # 三期：难度自动调节（近 7 天完成率 < 50% 放宽，≥ 80% 恢复）
    'diff_relaxed': {},                  # {kid_id: '放宽日期'}
    'auto_price': True,                  # 三期：商城价格每月 1 日按孩子近 4 周日均积分自动校准
    'price_manual': [],                  # 家长手动改过价格的预置商品 id（校准跳过）
    'sounds': {},                        # 三期：{kid_id: {voice, timbre, pack, up, volume, mute}}
    'fest_seeds': {},                    # 节日「换一套」次数 {'spring:2027': 1}
    'exam_end': [],                      # 期末考试结束日（家长填）
    'wall_tpl': {},                      # {kid_id: room / task / big / badge} 壁纸模板（孩子自己选，随等级解锁）
    'pet_ball': True,                    # 电脑解锁后显示宠物悬浮球（宠物 / 商城 / 我的兑换）
    'ai_tts': True,                      # 宠物说话用通义语音合成（计入 AI 台词每月上限）
    'mp_push': True,                     # 提醒同时推到家长的 CRM 小程序
    'fest_ai': True,                     # 节日宠物屋背景用通义万相生成（每个节日 ≤ 20 元、全年 ≤ 200 元）
    'ai_chat': True,                     # v3.91 AI 宠物：孩子能和宠物聊天（大模型以宠物口吻回答，儿童安全过滤）
    'ai_chat_daily': 30,                 # 每个孩子每天最多聊几句
    'ai_look': True,                     # 宠物形象 / 装扮用通义万相画成 3D 萌系（同一组合全站只画一次）
    'moments': True,                     # 洗澡 / 喂食 / 玩耍 / 跳舞 / 读书 自动录小视频存「精彩瞬间」
}


def _pet_cfg(owner_id):
    row = db.session.get(PetConfig, owner_id)
    cfg = json.loads(json.dumps(PET_CFG_DEFAULT))
    if row and row.cfg_json:
        try:
            got = json.loads(row.cfg_json) or {}
        except ValueError:
            got = {}
        for k, v in got.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    cfg['_ver'] = int(row.ver or 0) if row else 0
    return cfg


def _pet_cfg_save(owner_id, patch, who=''):
    """改设置：只改给出的键；版本号 +1（电脑端 / 网页 / 宠物墙马上刷新）；记操作日志。已发放的奖励不追溯。"""
    row = db.session.get(PetConfig, owner_id)
    if row is None:
        row = PetConfig(owner_id=owner_id, cfg_json='{}', ver=0)
        db.session.add(row)
    try:
        cur = json.loads(row.cfg_json or '{}') or {}
    except ValueError:
        cur = {}
    for k, v in patch.items():
        if k.startswith('_'):
            continue
        if isinstance(v, dict) and isinstance(cur.get(k), dict):
            cur[k].update(v)
        else:
            cur[k] = v
    row.cfg_json = json.dumps(cur, ensure_ascii=False)
    row.ver = int(row.ver or 0) + 1
    row.updated_at = get_local_now()
    for st in PetStreak.query.filter_by(owner_id=owner_id).all():
        st.ver = int(st.ver or 0) + 1
    db.session.commit()
    try:
        audit('update', 'lqfam', target='pet_config:%d' % owner_id, detail='家庭打卡设置：%s' % '、'.join(sorted(patch.keys()))[:300])
    except Exception:                                        # noqa: BLE001
        _swallow()


def _pet_today():
    return get_local_now().date()


def _pet_kids(owner_id):
    return LqKid.query.filter_by(owner_id=owner_id).order_by(LqKid.id).all()


def _pet_kid_grade(owner_id, name):
    for dev in LqDevice.query.filter_by(owner_id=owner_id, is_active=True).all():
        try:
            c = json.loads(dev.config_json or '{}')
        except ValueError:
            continue
        for m in c.get('members') or []:
            if m.get('name') == name and m.get('grade'):
                return m['grade']
    return ''


def _pet_kid_mode(owner_id, kid, cfg=None):
    """幼儿模式（不显示数字、爱心表示状态、语音）：家长指定的优先；auto = 年级是幼儿园就开。"""
    cfg = cfg or _pet_cfg(owner_id)
    m = (cfg.get('kid_mode') or {}).get(str(kid.id), 'auto')
    if m in ('kid', 'std'):
        return m == 'kid'
    return '幼儿园' in str(_pet_kid_grade(owner_id, kid.name) or '')


def _pet_enabled(owner_id, kid_id, cfg=None):
    cfg = cfg or _pet_cfg(owner_id)
    return (cfg.get('enabled') or {}).get(str(kid_id), True) is not False


def _pet_streak(kid):
    st = db.session.get(PetStreak, kid.id)
    if st is None:
        st = PetStreak(kid_id=kid.id, owner_id=kid.owner_id, current=0, best=0, makeup_cards=0, ver=1,
                       settled_day=(_pet_today() - timedelta(days=1)).isoformat(), tokens_json='{}')
        db.session.add(st)
        db.session.flush()
    return st


def _pet_bump(kid_id):
    """孩子的宠物数据变了：版本 +1（页面轮询看到就重画；电脑端壁纸下一次心跳刷新）。"""
    st = db.session.get(PetStreak, kid_id)
    if st is not None:
        st.ver = int(st.ver or 0) + 1


def _pet_main(kid_id):
    p = Pet.query.filter_by(kid_id=kid_id, is_main=True).first()
    if p is None:
        p = Pet.query.filter_by(kid_id=kid_id).order_by(Pet.id).first()
        if p is not None:
            p.is_main = True
    return p


def _pet_equip(p):
    try:
        return json.loads(p.equip_json or '{}') or {}
    except ValueError:
        return {}


def _pet_inv(kid_id):
    return {r.item: int(r.qty or 0) for r in PetInventory.query.filter_by(kid_id=kid_id).all()}


def _pet_inv_add(kid, item, n):
    if not n:
        return
    r = PetInventory.query.filter_by(kid_id=kid.id, item=item).first()
    if r is None:
        r = PetInventory(owner_id=kid.owner_id, kid_id=kid.id, item=item, qty=0)
        db.session.add(r)
    r.qty = max(0, int(r.qty or 0) + int(n))


def _pet_tokens(st):
    try:
        t = json.loads(st.tokens_json or '{}') or {}
    except ValueError:
        t = {}
    for k in ('normal', 'rare', 'myth', 'rare_given', 'myth_given', 'normal_given'):
        t.setdefault(k, 0)
    return t


def _pet_log(kid, pet, action, item='', delta=None):
    db.session.add(PetActionLog(owner_id=kid.owner_id, kid_id=kid.id, pet_id=pet.id if pet else None, action=action, item=item[:20],
                                delta_json=json.dumps(delta or {}, ensure_ascii=False), day=_pet_today().isoformat()))


# —— 开放日 / 请假 ——
_PET_CN_CAL = {}


def _pet_cn_off(d):
    """国务院放假安排里的放假日（取不到用内置表）。"""
    y = d.year
    if y not in _PET_CN_CAL:
        off = set()
        try:
            r = _cn_schedule(y)
            if r:
                off = {x.isoformat() for x in r[0].keys()}
        except Exception:                                    # noqa: BLE001
            off = set()
        _PET_CN_CAL[y] = off
    return d.isoformat() in _PET_CN_CAL[y] or (not _PET_CN_CAL[y] and LQP2.is_holiday(d))


def _pet_open_weekdays(owner_id, name):
    """沿用锁屏答题的开放日历：这个孩子用的电脑上开放时段覆盖的星期几；没设时段 = 每天都算。"""
    days = set()
    for dev in LqDevice.query.filter_by(owner_id=owner_id, is_active=True).all():
        try:
            c = json.loads(dev.config_json or '{}')
        except ValueError:
            continue
        if name and c.get('members') and not any(m.get('name') == name for m in c.get('members') or []):
            continue
        if c.get('use_periods') and c.get('periods'):
            for p in c['periods']:
                days.update(int(x) for x in (p.get('days') or []) if str(x).isdigit())
    return days or set(range(7))


def _pet_day_kind(kid, d, wk=None):
    """这一天算不算「开放日」：返回 (open?, 原因)。请假日 / 家长关闭日 / 法定节假日 / 不在开放日历里 → 不衰减、streak 不断。"""
    ds = d.isoformat()
    row = PetCalendar.query.filter(PetCalendar.owner_id == kid.owner_id, PetCalendar.day == ds,
                                   PetCalendar.kid_id.in_((0, kid.id))).first()
    if row is not None:
        return False, {'leave': '请假', 'off': '家长关闭', 'holiday': '节假日'}.get(row.kind, row.kind)
    if _pet_cn_off(d):
        return False, '法定节假日'
    if LQP2.in_vacation(d, _pet_cfg(kid.owner_id).get('vacations') or None):
        return True, ''                                      # 二期 假期模式：寒暑假每天都算开放日（白天）
    if d.weekday() not in (wk if wk is not None else _pet_open_weekdays(kid.owner_id, kid.name)):
        return False, '非开放日'
    return True, ''


def _pet_day_sources(kid_id, ds):
    """某天各来源打卡次数（只算打卡来源，不算礼包 / 奖励）。"""
    out = {}
    for src, n in db.session.query(PetEvent.source, db.func.count(PetEvent.id)).filter(
            PetEvent.kid_id == kid_id, PetEvent.day == ds, PetEvent.status == 'granted',
            PetEvent.source.in_(LQP2.CHECKIN_SOURCES + ('praise',))).group_by(PetEvent.source).all():
        out[src] = int(n)
    return out


def _pet_is_valid_day(kid_id, ds, cfg, base=False):
    srcs = _pet_day_sources(kid_id, ds)
    rule = str(cfg.get('valid_rule') or 'quiz')
    if not base and cfg.get('auto_difficulty', True) and (cfg.get('diff_relaxed') or {}).get(str(kid_id)):
        rule = 'any:1'                                            # 三期：难度自动调节放宽中 → 任意 1 项打卡就算有效
    if rule.startswith('any:'):
        try:
            need = max(1, int(rule.split(':', 1)[1]))
        except ValueError:
            need = 1
        return sum(1 for k in srcs if k in LQP2.CHECKIN_SOURCES) >= need
    return srcs.get('quiz', 0) > 0


def _pet_banned(kid):
    st = db.session.get(PetStreak, kid.id)
    return bool(st and int(st.ban_left or 0) > 0)


# ═══════════════ 统一入口：打卡 → 物资 ═══════════════
def pet_award(owner_id, member, source, source_id, score=None, meta=None, day=None, kid=None):
    """打卡完成后调用（各模块只加这一行，不改它们自己的逻辑）。幂等：source_id 唯一。
    返回 {'items': {...}, 'exp': n, 'level_up': n, ...} 或 None（没开宠物 / 重复）。任何异常都吞掉（宠物出错不能影响打卡本身）。"""
    try:
        return _pet_award(owner_id, member, source, source_id, score, meta or {}, day, kid)
    except Exception:                                        # noqa: BLE001
        app.logger.exception('[家庭打卡] 发物资出错：%s %s', source, source_id)
        try:
            db.session.rollback()
        except Exception:                                    # noqa: BLE001
            _swallow()
        return None


def _pet_award(owner_id, member, source, source_id, score, meta, day, kid):
    if not _license_ok('lockquiz.view'):
        return None
    kid = kid or _lq_kid(owner_id, member, create=False)
    if kid is None:
        return None
    cfg = _pet_cfg(owner_id)
    if not _pet_enabled(owner_id, kid.id, cfg):
        return None
    sid = str(source_id)[:64]
    if PetEvent.query.filter_by(source_id=sid).first() is not None:
        return None                                          # 同一次打卡重复提交 / 离线补发：不重复发
    ds = (day or _pet_today().isoformat())[:10]
    _pet_settle_kid(kid, cfg)
    st = _pet_streak(kid)
    pet = _pet_main(kid.id)
    if source == 'praise':
        target = (dict(meta.get('items') or {}), int(meta.get('exp') or 0), meta.get('name') or '')
        got_exp = db.session.query(db.func.coalesce(db.func.sum(PetEvent.exp_base), 0)).filter(
            PetEvent.kid_id == kid.id, PetEvent.day == ds, PetEvent.source == 'praise', PetEvent.status == 'granted').scalar() or 0
        target = (target[0], max(0, min(target[1], LQP2.PRAISE_EXP_CAP - int(got_exp))), target[2])   # 点评经验每天合计 ≤ 60
        items, exp_base = target[0], target[1]
    elif source in ('gift', 'bonus'):
        items, exp_base = dict(meta.get('items') or {}), int(meta.get('exp') or 0)
    elif source == 'review':                                  # 二期 错题复习喂宠：每答对一道给智慧果 + 经验，每天最多 5 次
        n_rv = PetEvent.query.filter_by(kid_id=kid.id, day=ds, source='review', status='granted').count()
        items, exp_base, _l = LQP2.supply_for('review', None, cfg)
        if n_rv >= LQP2.REVIEW_DAILY_CAP:
            items, exp_base = {}, 0
    else:
        target = LQP2.supply_for(source, score, cfg)
        prev = PetEvent.query.filter_by(kid_id=kid.id, day=ds, source=source, status='granted').all()
        if prev:                                             # 同来源同日：之前已经按当时的最高分发过 = supply_for(最高分)；这次只补差
            best = max([e.score for e in prev if e.score is not None] or [None], key=lambda x: -1 if x is None else x)
            g_items, g_exp, _l = LQP2.supply_for(source, best, cfg)
            items, exp_base = LQP2.supply_diff(target, (g_items, g_exp))
        else:
            items, exp_base = dict(target[0]), int(target[1])
        if prev and not items and not exp_base:
            db.session.add(PetEvent(owner_id=owner_id, kid_id=kid.id, source=source, source_id=sid, day=ds, score=score,
                                    items_json='{}', exp=0, exp_base=0, note='同来源今天已经按更高分发过'))
            db.session.commit()
            return {'items': {}, 'exp': 0, 'note': '今天这一项已经领过了（按当天最高分）'}
    first_today = not PetEvent.query.filter(PetEvent.kid_id == kid.id, PetEvent.day == ds, PetEvent.status == 'granted',
                                            PetEvent.source.in_(LQP2.CHECKIN_SOURCES)).count() and source in LQP2.CHECKIN_SOURCES
    notes = []
    if first_today:
        items['food'] = items.get('food', 0) + 1                 # 每天首次打卡惊喜：额外粮食 ×1
        notes.append('今天第一次打卡，多送 1 份粮食')
    if source == 'quiz' and score is not None and meta.get('prev_score') is not None and int(score) - int(meta['prev_score']) >= 10:
        for k, n in LQP2.PROGRESS_BONUS['items'].items():        # 进步奖：比上次进步 10 分以上（不到 70 分也有）
            items[k] = items.get(k, 0) + n
        exp_base += LQP2.PROGRESS_BONUS['exp']
        notes.append('比上次进步 %d 分，进步奖' % (int(score) - int(meta['prev_score'])))
    res = {'items': items, 'exp': 0, 'level_up': 0, 'hatched': False, 'notes': notes}
    if pet is not None and not pet.hatched and source in LQP2.CHECKIN_SOURCES:
        _pet_hatch(kid, pet)                                    # 第一次打卡孵化（马上就有回报）
        res['hatched'] = True
        notes.append('🥚 蛋孵化了！新手礼包到账')
    for k, n in items.items():
        _pet_inv_add(kid, k, n)
    exp_gain = exp_base
    if pet is not None and pet.hatched and exp_base:
        if pet.state == 'sick':
            exp_gain = exp_base // 2                            # 生病：经验减半
            notes.append('它生病了，经验减半')
        elif pet.state == 'stunted':
            exp_gain = 0                                        # 停止成长：经验条锁住
            notes.append('它停止成长了，先治好病')
        _fest_names, _fest_double, _fest_on = _pet_fest_gift(kid, cfg, source) if source in LQP2.CHECKIN_SOURCES else ([], False, [])
        if _fest_names:
            notes.append('🎉 %s礼物：%s' % ('、'.join(f['name'] for f in _fest_on), '、'.join(_fest_names)))
        if exp_gain and pet.hatched_at and (get_local_now() - pet.hatched_at).days < LQP2.NEWBIE_DOUBLE_DAYS:
            exp_gain *= 2                                       # 新手期前 7 天经验翻倍
        elif exp_gain and _fest_double:
            exp_gain *= 2                                       # 二期：节日 / 生日双倍经验（不和新手双倍叠加）
        if exp_gain:
            res['level_up'] = _pet_gain_exp(kid, pet, exp_gain)
    res['exp'] = exp_gain
    ev = PetEvent(owner_id=owner_id, kid_id=kid.id, source=source, source_id=sid, day=ds, score=score,
                  items_json=json.dumps(items, ensure_ascii=False), exp=exp_gain, exp_base=exp_base,
                  note=('；'.join(notes) or meta.get('note') or '')[:200])
    db.session.add(ev)
    db.session.flush()
    if source in LQP2.CHECKIN_SOURCES:
        _pet_after_checkin(kid, st, pet, ds, cfg, res)
    _pet_bump(kid.id)
    db.session.commit()
    try:
        _pet_daily_stat(kid, ds)
        db.session.commit()
    except Exception:                                        # noqa: BLE001
        db.session.rollback()
    res['event_id'] = ev.id
    res['label'] = LQP2.SOURCE_LABEL.get(source, source)
    try:
        res['badges'] = _pet_check_badges(kid)                # 二期：成就徽章自动颁发
        if res['badges']:
            res['notes'].append('🏅 新徽章：' + '、'.join(res['badges']))
    except Exception:                                        # noqa: BLE001
        db.session.rollback()
    return res


def _pet_hatch(kid, pet):
    pet.hatched, pet.hatched_at = True, get_local_now()
    pet.satiety = pet.mood = pet.wisdom = pet.clean = 80
    g = LQP2.NEWBIE_GIFT
    for code in g['deco']:
        _pet_own(kid, code, 'deco', 'gift')
    for code in g['toys']:
        _pet_own(kid, code, 'toy', 'gift')
    if g.get('points'):
        _lq_points(kid, int(g['points']), 'pet', '🎁 宠物孵化新手礼包')
    _pet_log(kid, pet, 'hatch', pet.species)


def _pet_own(kid, code, kind, source='shop', order_id=None):
    if PetWardrobe.query.filter_by(kid_id=kid.id, code=code).first() is not None:
        return False
    db.session.add(PetWardrobe(owner_id=kid.owner_id, kid_id=kid.id, code=code, kind=kind, source=source, order_id=order_id))
    db.session.flush()
    return True


def _pet_gain_exp(kid, pet, gain):
    old = pet.level or 1
    lv, ex, up = LQP2.add_exp(old, pet.exp, gain)
    pet.level, pet.exp = lv, ex
    for L in range(old + 1, lv + 1):
        rw = LQP2.level_reward(L)
        for code in rw.get('deco') or []:
            _pet_own(kid, code, 'deco', 'level')
        for code in rw.get('toys') or []:
            _pet_own(kid, code, 'toy', 'level')
        if rw.get('points'):
            _lq_points(kid, int(rw['points']), 'pet', '🎉 宠物升到 Lv%d 的奖励' % L)
        _pet_log(kid, pet, 'levelup', 'Lv%d' % L, {'note': rw.get('note', '')})
        st = _pet_streak(kid)
        t = _pet_tokens(st)
        if L % 10 == 0:                                         # 每满 Lv10 可再领养一只普通宠物
            t['normal'] += 1
        if L == 18 and not t.get('myth_lv18'):                  # 主宠 Lv18 → 神兽一只（与连续 30 天二选一）
            t['myth_lv18'] = 1
            if not t.get('myth_s30'):
                t['myth'] += 1
        st.tokens_json = json.dumps(t)
    return up


def _pet_after_checkin(kid, st, pet, ds, cfg, res):
    """打卡后：有效日判定 → streak、7 天礼包、里程碑、状态恢复、电脑停用清零。"""
    srcs = _pet_day_sources(kid.id, ds)
    n_today = sum(v for k, v in srcs.items() if k in LQP2.CHECKIN_SOURCES)
    if pet is not None and pet.state != 'normal':
        old = pet.state
        if pet.state == 'hungry':
            pet.state = 'normal'
        elif pet.state == 'sick' and n_today >= 2:
            pet.state = 'normal'                               # 当天完成 2 项打卡 = 治好
        if old != pet.state:
            _pet_log(kid, pet, 'state', pet.state, {'from': old})
            res['notes'].append('🎉 %s' % ('病好啦，谢谢你！' if old == 'sick' else '它不饿了！'))
    if not _pet_is_valid_day(kid.id, ds, cfg):
        return
    if st.last_day == ds:
        return                                               # 今天已经算过有效日
    st.last_day = ds
    st.missed, st.ban_given = 0, 0                           # 打卡了：连续未打卡清零（已判的停用照常执行）
    if pet is not None and pet.state == 'stunted':
        st.recover = int(st.recover or 0) + (1 if n_today >= 2 or st.recover else 0)
        if int(st.recover or 0) >= 2:
            pet.state, st.recover, st.stunt_days = 'normal', 0, 0
            _pet_log(kid, pet, 'state', 'normal', {'from': 'stunted'})
            res['notes'].append('🌱 又开始长大了！')
        elif n_today >= 2:
            res['notes'].append('病治好了，再连续打卡 %d 天就恢复成长' % (2 - int(st.recover or 0)))
    st.current = int(st.current or 0) + 1
    st.best = max(int(st.best or 0), st.current)
    res['streak'] = st.current
    # 7 天打卡礼包（第 1~7 天每天一份，一天比一天好）
    g = st.gift7 or ''
    gd = int(g.split(':')[0]) if g and g.split(':')[0].isdigit() else 0
    if st.current <= 7 and gd < st.current:
        gift = LQP2.GIFT7.get(st.current) or {}
        for k, n in gift.items():
            _pet_inv_add(kid, k, n)
        st.gift7 = '%d:%s' % (st.current, ds)
        res['gift7'] = {'day': st.current, 'items': gift}
        res['notes'].append('🎁 7 天打卡礼包 · 第 %d 天' % st.current)
    # 里程碑
    got = set(x for x in (st.milestones or '').split(',') if x)
    for days_, label in LQP2.STREAK_MILESTONES:
        if st.current >= days_ and str(days_) not in got:
            got.add(str(days_))
            if days_ == 7:
                st.makeup_cards = int(st.makeup_cards or 0) + 1
            elif days_ == 14:
                _pet_own(kid, 'room_forest', 'room', 'milestone')
                _pet_own(kid, 'snd_fest', 'sound', 'milestone')        # 三期：14 天送「节日」音效包
            elif days_ == 30:
                _pet_own(kid, 'cl_cape30', 'deco', 'milestone')
                _pet_own(kid, 'snd_magic', 'sound', 'milestone')       # 三期：30 天送「魔法」音效包
            elif days_ == 100:
                _pet_own(kid, 'hat_gold_crown', 'deco', 'milestone')
            res.setdefault('milestones', []).append(label)
            res['notes'].append('🏅 连续 %d 天：%s' % (days_, label))
            if days_ >= 7:
                _pet_remind(kid.owner_id, '🔥 %s 连续打卡 %d 天' % (kid.name, days_), '得到：%s' % label, 'lqf_pet')
            if pet is not None:
                _pet_log(kid, pet, 'milestone', str(days_), {'label': label})
    st.milestones = ','.join(sorted(got, key=lambda x: int(x)))
    # 解锁名额：稀有每满 7 天一只（最多 6）；神兽连续 30 天（或 Lv18）一只，之后每再满 30 天一只
    t = _pet_tokens(st)
    n_rare = min(len([s for s in LQP2.SPECIES if s['tier'] == 'rare']), st.current // 7)
    if n_rare > t['rare_given']:
        t['rare'] += n_rare - t['rare_given']
        t['rare_given'] = n_rare
        res['notes'].append('✨ 可以领养一只稀有宠物啦！')
    n_myth = st.current // 30
    if n_myth >= 1 and not t.get('myth_s30'):
        t['myth_s30'] = 1
        if not t.get('myth_lv18'):
            t['myth'] += 1
            res['notes'].append('🐉 可以领养一只神兽啦！')
        t['myth_given'] = max(t['myth_given'], 1)
    if n_myth > max(1, t['myth_given']):
        t['myth'] += n_myth - max(1, t['myth_given'])
        t['myth_given'] = n_myth
    st.tokens_json = json.dumps(t)
    _pet_coop_progress(kid.owner_id)


def _pet_coop_progress(owner_id):
    """兄妹合作目标：只算合计。"""
    cfg = _pet_cfg(owner_id)
    if not cfg.get('coop', True):
        return
    today = _pet_today()
    mon = today - timedelta(days=today.weekday())
    g = PetCoopGoal.query.filter_by(owner_id=owner_id, week=mon.isoformat()).first()
    if g is None:
        t = LQP2.coop_for_week(mon)
        g = PetCoopGoal(owner_id=owner_id, week=mon.isoformat(), kind=t['kind'], title=t['title'], target=t['target'], progress=0)
        db.session.add(g)
        db.session.flush()
    kids = [k.id for k in _pet_kids(owner_id)]
    days = [(mon + timedelta(days=i)).isoformat() for i in range(7)]
    q = PetEvent.query.filter(PetEvent.kid_id.in_(kids or [0]), PetEvent.day.in_(days), PetEvent.status == 'granted')
    if g.kind == 'days':
        prog = len({(e.kid_id, e.day) for e in q.filter(PetEvent.source.in_(LQP2.CHECKIN_SOURCES)).all()})
    elif g.kind == 'sport':
        prog = q.filter(PetEvent.source == 'sport').count()
    elif g.kind == 'quiz90':
        prog = q.filter(PetEvent.source == 'quiz', PetEvent.score >= 90).count()
    else:
        prog = q.filter(PetEvent.source == 'praise').count()
    g.progress = prog
    if prog >= g.target and not g.done:
        g.done = True
        for kid in _pet_kids(owner_id):                        # 达成：两只宠物一起去郊游，各得一件纪念品
            _pet_inv_add(kid, 'feast', 1)
            p = _pet_main(kid.id)
            if p is not None:
                p.mood = 100
                _pet_log(kid, p, 'coop', g.title)
            _pet_bump(kid.id)


# ═══════════════ 0 点结算：衰减 / streak / 饥饿生病停止成长 / 电脑停用 ═══════════════
def _pet_settle_kid(kid, cfg=None, upto=None):
    """把 settled_day 之后、今天之前的每一天结算掉（幂等：settled_day 记到哪天）。最多回补 31 天。"""
    cfg = cfg or _pet_cfg(kid.owner_id)
    st = _pet_streak(kid)
    today = upto or _pet_today()
    try:
        last = datetime.strptime(st.settled_day or '', '%Y-%m-%d').date()
    except ValueError:
        last = today - timedelta(days=1)
    if last >= today - timedelta(days=1):
        return 0
    if db.engine.dialect.name == 'mysql':                     # 多 worker 同时结算：行锁，拿到锁再看一次做到哪天了
        db.session.query(PetStreak).filter_by(kid_id=kid.id).with_for_update().populate_existing().first()
        try:
            last = datetime.strptime(st.settled_day or '', '%Y-%m-%d').date()
        except ValueError:
            last = today - timedelta(days=1)
        if last >= today - timedelta(days=1):
            db.session.commit()
            return 0
    last = max(last, today - timedelta(days=31))
    enabled = _pet_enabled(kid.owner_id, kid.id, cfg)
    wk = _pet_open_weekdays(kid.owner_id, kid.name)
    pet_list = Pet.query.filter_by(kid_id=kid.id, hatched=True).all()
    main = _pet_main(kid.id)
    n = 0
    d = last + timedelta(days=1)
    while d < today:
        ds = d.isoformat()
        n += 1
        if not enabled:                                       # 停用：冻结所有状态
            d += timedelta(days=1)
            continue
        open_, _why = _pet_day_kind(kid, d, wk)
        if open_:
            if int(st.ban_left or 0) > 0:
                st.ban_left = int(st.ban_left) - 1             # 这一天的电脑停用执行掉了
            dec = cfg.get('decay') or LQP2.DECAY_DEFAULT
            for p in pet_list:
                for k, _nm in LQP2.STATS:
                    setattr(p, k, max(0, int(getattr(p, k) or 0) - int(dec.get(k, 0))))
            if _pet_is_valid_day(kid.id, ds, cfg):
                pass
            elif st.last_day != ds:
                st.missed = int(st.missed or 0) + 1
                if main is not None and main.hatched:
                    old = main.state
                    new = LQP2.state_for_missed(st.missed)
                    rank = {'normal': 0, 'hungry': 1, 'sick': 2, 'stunted': 3}
                    if rank[new] > rank.get(old, 0):
                        main.state = new
                        _pet_log(kid, main, 'state', new, {'from': old, 'missed': st.missed})
                    if main.state == 'stunted':
                        st.stunt_days = int(st.stunt_days or 0) + 1
                        if cfg.get('allow_downgrade') and st.stunt_days >= 7:          # 允许降级（默认关）：每天扣当前等级 20% 经验进度
                            floor = LQP2.STAGE_START.get(LQP2.stage_of(main.level), 1)
                            cut = int(LQP2.exp_need(main.level) * 0.2)
                            if main.exp >= cut:
                                main.exp -= cut
                            elif main.level > floor:
                                main.level -= 1
                                main.exp = max(0, LQP2.exp_need(main.level) - (cut - main.exp))
                if int(st.current or 0) > 0:
                    _pet_log(kid, main, 'streak_reset', '', {'was': int(st.current), 'day': ds})
                st.current = 0                                 # 断签（第二天 24 点前可用补签卡补回）
                st.recover = 0
                b = cfg.get('ban') or {}
                if b.get('on', True):
                    tot = LQP2.ban_days_for_missed(st.missed, int(b.get('first', 3)), int(b.get('step', 2)), int(b.get('days', 2)))
                    if tot > int(st.ban_given or 0):
                        add = tot - int(st.ban_given or 0)
                        st.ban_left = int(st.ban_left or 0) + add
                        st.ban_given = tot
                        _pet_remind(kid.owner_id, '💻 %s 连续 %d 天没打卡，电脑停用 %d 天' % (kid.name, st.missed, add),
                                   '停用期间学习功能（答题、单元测、看课、英语跟读、运动打卡）照常开放；家长可在「家庭打卡 → 宠物」一键提前解除。')
        d += timedelta(days=1)
    st.settled_day = (today - timedelta(days=1)).isoformat()
    # 每月 1 日发补签卡
    mon = today.strftime('%Y-%m')
    if st.makeup_month != mon:
        st.makeup_month = mon
        st.makeup_cards = int(st.makeup_cards or 0) + int(cfg.get('makeup_monthly', 1) or 0)
    st.ver = int(st.ver or 0) + 1
    db.session.commit()
    return n


def _pet_settle_all():
    """后台每分钟醒一次：过了 00:05 就把所有家庭结算到昨天；顺带做时长券过期退分、心愿自动收货、周日利息、日汇总。"""
    now = get_local_now()
    if now.strftime('%H:%M') < '00:05':
        return 0
    n = 0
    for st_owner in db.session.query(Pet.owner_id).distinct().all():
        oid = st_owner[0]
        cfg = _pet_cfg(oid)
        for kid in _pet_kids(oid):
            try:
                n += _pet_settle_kid(kid, cfg)
            except Exception:                                # noqa: BLE001
                db.session.rollback()
                app.logger.exception('[家庭打卡] 结算出错 kid=%s', kid.id)
    _shop_housekeeping(now)
    y = (now.date() - timedelta(days=1)).isoformat()            # 前一天的日汇总补齐（报表读汇总表）
    for st_owner in db.session.query(Pet.owner_id).distinct().all():
        for kid in _pet_kids(st_owner[0]):
            if PetDailyStat.query.filter(PetDailyStat.kid_id == kid.id, PetDailyStat.day == y, PetDailyStat.updated_at >= datetime.combine(now.date(), datetime.min.time())).first() is None:
                try:
                    _pet_daily_stat(kid, y)
                    db.session.commit()
                except Exception:                            # noqa: BLE001
                    db.session.rollback()
    _lqf_daily_report_tick()
    try:
        _pet_difficulty_tick(now)
        _shop_price_tick(now)
        _pet_fest_art_tick(now)
    except Exception:                                        # noqa: BLE001
        db.session.rollback()
        app.logger.exception('[家庭打卡] 难度调节 / 价格校准出错')
    try:
        _pet_weekly_tick(now)
    except Exception:                                        # noqa: BLE001
        db.session.rollback()
        app.logger.exception('[家庭打卡] 每周成长报告出错')
    return n


def _pet_violation(owner_id, member):
    """违规（重启超次数扣分）：家长开了「违规时宠物也难过」才降心情（-15），不扣经验；默认不影响宠物。"""
    try:
        if not _pet_cfg(owner_id).get('violation_sad'):
            return
        kid = _lq_kid(owner_id, member, create=False)
        p = _pet_main(kid.id) if kid else None
        if p is not None:
            p.mood = max(0, int(p.mood or 0) - 15)
            _pet_log(kid, p, 'violation', 'reboot', {'mood': -15})
            _pet_bump(kid.id)
    except Exception:                                        # noqa: BLE001
        _swallow()


_lqpet_started = False


def start_lqpet_scheduler():
    global _lqpet_started
    if _lqpet_started:
        return
    _lqpet_started = True

    def _loop():
        time.sleep(120)
        while True:
            try:
                with app.app_context():
                    _pet_settle_all()
            except Exception as e:                           # noqa: BLE001
                try:
                    app.logger.warning('[家庭打卡] 调度出错：%s' % str(e)[:200])
                except Exception:                            # noqa: BLE001
                    _swallow()
            time.sleep(60)
    threading.Thread(target=_loop, daemon=True, name='lqpet').start()


# 独立系统：后台任务由 lq_sys.start_jobs() 启动


# ═══════════════ 孩子的动作：喂食 / 陪玩 / 读书 / 洗澡 / 收藏玩具 / 换装 / 切换主宠 / 领养 / 补签 ═══════════════
class PetErr(Exception):
    pass


def _pet_use(kid, item, n=1):
    """用一样物资（一次一个，没有可无限点击的玩法）。"""
    meta = LQP2.ITEMS.get(item)
    if not meta or not meta.get('act'):
        raise PetErr('这个不能直接用')
    pet = _pet_main(kid.id)
    if pet is None or not pet.hatched:
        raise PetErr('宠物还没孵化：先去打一次卡吧')
    inv = PetInventory.query.filter_by(kid_id=kid.id, item=item).first()
    if inv is None or int(inv.qty or 0) < 1:
        raise PetErr('背包里没有%s了，去打卡就能得到' % meta['name'])
    cur = int(getattr(pet, meta['stat']) or 0)
    if cur >= 100:
        raise PetErr('它已经%s了，留着下次用吧' % {'satiety': '吃得饱饱的', 'mood': '很开心', 'wisdom': '学得很多', 'clean': '香喷喷'}[meta['stat']])
    inv.qty = int(inv.qty) - 1
    new = min(100, cur + int(meta['amt']))
    setattr(pet, meta['stat'], new)
    if meta.get('mood') and meta['stat'] != 'mood':                # 三期：节日物资喂了心情也加
        pet.mood = min(100, int(pet.mood or 0) + int(meta['mood']))
    _pet_log(kid, pet, meta['act'], item, {meta['stat']: new - cur})
    _pet_bump(kid.id)
    db.session.commit()
    return {'stat': meta['stat'], 'from': cur, 'to': new, 'act': meta['act']}


def _pet_play_toy(kid, code):
    t = LQP2.CTOY.get(code)
    if not t or PetWardrobe.query.filter_by(kid_id=kid.id, code=code).first() is None:
        raise PetErr('还没有这个玩具')
    pet = _pet_main(kid.id)
    if pet is None or not pet.hatched:
        raise PetErr('宠物还没孵化')
    today = _pet_today().isoformat()
    played = (pet.toy_day or '').split('|')
    if played and played[0] == today and code in played[1:]:
        raise PetErr('今天已经陪它玩过%s啦，明天再玩' % t['name'])
    pet.toy_day = '|'.join([today] + ([x for x in played[1:]] if played and played[0] == today else []) + [code])[:200]
    old = int(pet.mood or 0)
    pet.mood = min(100, old + 10)
    _pet_log(kid, pet, 'toy', code, {'mood': pet.mood - old})
    _pet_bump(kid.id)
    db.session.commit()
    return {'stat': 'mood', 'from': old, 'to': pet.mood, 'act': 'play'}


def _pet_equip_set(kid, slot, code):
    pet = _pet_main(kid.id)
    if pet is None:
        raise PetErr('还没有宠物')
    eq = _pet_equip(pet)
    if not code:
        eq.pop(slot, None)
    else:
        d = LQP2.deco_info(code)
        if not d or d['slot'] != slot:
            raise PetErr('这件装扮穿不到这个位置')
        if PetWardrobe.query.filter_by(kid_id=kid.id, code=code).first() is None:
            raise PetErr('还没有这件装扮：去商城用积分换')
        if slot != 'skin' and slot not in LQP2.slots_open(pet.level or 1):
            need = dict((k, lv) for k, _n, lv in LQP2.SLOTS).get(slot, 1)
            raise PetErr('%s位 Lv%d 才开放（现在 Lv%d），可以先试穿' % (LQP2.SLOT_LABEL.get(slot, slot), need, pet.level or 1))
        eq[slot] = code
    pet.equip_json = json.dumps(eq)
    _pet_log(kid, pet, 'equip', code or ('-' + slot))
    _pet_bump(kid.id)
    db.session.commit()
    return eq


def _pet_switch(kid, pet_id):
    p = Pet.query.filter_by(id=pet_id, kid_id=kid.id).first()
    if p is None:
        raise PetErr('没有这只宠物')
    for x in Pet.query.filter_by(kid_id=kid.id).all():
        x.is_main = (x.id == p.id)
    _pet_bump(kid.id)
    db.session.commit()
    return p


def _pet_adopt(kid, species_code, name, via=''):
    """领养：第一只任选普通；之后按名额（满 Lv10 普通 / 连续 7 天稀有 / 连续 30 天或 Lv18 神兽）；稀有也可 800 积分兑换。"""
    sp = LQP2.SP.get(species_code)
    if not sp:
        raise PetErr('没有这个物种')
    name = (name or sp['name']).strip()[:12] or sp['name']
    have = Pet.query.filter_by(kid_id=kid.id).all()
    if any(p.species == species_code for p in have):
        raise PetErr('已经有一只%s了，换一种吧' % sp['name'])
    st = _pet_streak(kid)
    t = _pet_tokens(st)
    by = 'choose'
    if have:
        tier = sp['tier']
        if via == 'points' and tier == 'rare':
            avail = int(kid.points or 0) - _wish_locked(kid.id)
            if int(kid.debt or 0) > 0 or avail < LQP2.RARE_PRICE:
                raise PetErr('积分不够：稀有宠物要 %d 积分（现在可用 %d）' % (LQP2.RARE_PRICE, max(0, avail)))
            _lq_points(kid, -LQP2.RARE_PRICE, 'shop', '兑换稀有宠物「%s」' % sp['name'])
            db.session.add(ShopOrder(owner_id=kid.owner_id, kid_id=kid.id, name='稀有宠物 · %s' % sp['name'], category='pet', points=LQP2.RARE_PRICE,
                                     type='virtual', status='done', ref=species_code))
            by = 'points'
        else:
            if int(t.get(tier, 0)) < 1:
                need = {'normal': '主宠每满 Lv10 可以再领养一只普通宠物', 'rare': '连续打卡满 7 天解锁一只稀有宠物（也可以 800 积分兑换）',
                        'myth': '连续打卡 30 天，或主宠到 Lv18，可以领养一只神兽'}[tier]
                raise PetErr('还不能领养%s宠物：%s' % (LQP2.TIER_LABEL[tier], need))
            t[tier] = int(t[tier]) - 1
            st.tokens_json = json.dumps(t)
            by = {'normal': 'level', 'rare': 'streak', 'myth': 'myth'}[tier]
    elif sp['tier'] != 'normal':
        raise PetErr('第一只宠物先从普通宠物里选一只')
    p = Pet(owner_id=kid.owner_id, kid_id=kid.id, species=species_code, name=name, level=1, exp=0, hatched=bool(have),
            hatched_at=get_local_now() if have else None, is_main=not have, unlocked_by=by, equip_json='{}')
    db.session.add(p)
    db.session.flush()
    _pet_log(kid, p, 'unlock' if have else 'adopt', species_code, {'by': by})
    _pet_bump(kid.id)
    db.session.commit()
    return p


def _pet_makeup(kid):
    """补签卡：断签次日 24 点前可用，补回前一天（算有效打卡日，streak 接上）。"""
    st = _pet_streak(kid)
    if int(st.makeup_cards or 0) < 1:
        raise PetErr('没有补签卡了（每月 1 日自动发 1 张，连续 7 天再送 1 张）')
    y = (_pet_today() - timedelta(days=1)).isoformat()
    if st.last_day == y:
        raise PetErr('昨天已经打过卡了，不用补')
    if _pet_is_valid_day(kid.id, y, _pet_cfg(kid.owner_id)):
        raise PetErr('昨天已经算有效打卡日了')
    st.makeup_cards = int(st.makeup_cards) - 1
    db.session.add(PetEvent(owner_id=kid.owner_id, kid_id=kid.id, source='makeup', source_id='makeup:%d:%s' % (kid.id, y), day=y,
                            items_json='{}', exp=0, exp_base=0, note='补签卡补回 %s' % y))
    # 把昨天当作有效日：streak 接上、未打卡天数退一天、昨天判的停用撤回
    prev_streak = 0
    try:
        logs = PetActionLog.query.filter(PetActionLog.kid_id == kid.id, PetActionLog.action == 'streak_reset').order_by(PetActionLog.id.desc()).first()
        prev_streak = int((json.loads(logs.delta_json or '{}') or {}).get('was', 0)) if logs else 0
    except (ValueError, TypeError):
        prev_streak = 0
    st.current = max(int(st.current or 0), prev_streak) + 1
    st.best = max(int(st.best or 0), st.current)
    st.last_day = y
    if int(st.missed or 0) > 0:
        st.missed = int(st.missed) - 1
        b = _pet_cfg(kid.owner_id).get('ban') or {}
        tot = LQP2.ban_days_for_missed(st.missed, int(b.get('first', 3)), int(b.get('step', 2)), int(b.get('days', 2)))
        if int(st.ban_given or 0) > tot:                      # 昨天因为没打卡判的停用一起撤回
            st.ban_left = max(0, int(st.ban_left or 0) - (int(st.ban_given) - tot))
            st.ban_given = tot
    pet = _pet_main(kid.id)
    if pet is not None and pet.state in ('hungry',) and not st.missed:
        pet.state = 'normal'
    _pet_bump(kid.id)
    db.session.commit()
    return st.current


# ═══════════════ 商城：积分 / 实物 / 虚拟 / 心愿 / 储蓄罐 / 时长券 ═══════════════
def _wish_locked(kid_id):
    return int(db.session.query(db.func.coalesce(db.func.sum(WishItem.locked_points), 0)).filter(
        WishItem.kid_id == kid_id, WishItem.status == 'active').scalar() or 0)


def _kid_avail(kid):
    """可用积分 = 余额 − 锁进心愿的。欠分时只能看不能买。"""
    return max(0, int(kid.points or 0) - _wish_locked(kid.id))


def _shop_seed(owner_id):
    """首次打开：预置 20 学习用品 + 15 零食 + 6 家庭特权 + 3 张电脑时长券（带图、带默认库存）。幂等。"""
    if ShopItem.query.filter_by(owner_id=owner_id, preset=True).first() is not None:
        return 0
    n = 0
    for it in LQP2.shop_presets():
        db.session.add(ShopItem(owner_id=owner_id, category=it['category'], name=it['name'], icon=it['icon'], price=it['price'],
                                stock=it.get('stock'), stock_initial=it.get('stock'), minutes=it.get('minutes'), health=it.get('health', ''),
                                preset=True, on_sale=True, sort=it.get('sort', 0)))
        n += 1
    for d in LQP2.PRAISE_DEFAULT:
        if PraiseDef.query.filter_by(owner_id=owner_id, code=d['code']).first() is None:
            db.session.add(PraiseDef(owner_id=owner_id, code=d['code'], name=d['name'], icon=d['icon'], items_json=json.dumps(d['items']),
                                     exp=d['exp'], on=True, sort=len(d['code'])))
    db.session.commit()
    return n


def _shop_week_start(now=None):
    d = (now or get_local_now()).date()
    return datetime.combine(d - timedelta(days=d.weekday()), datetime.min.time())


def _shop_item_view(it, kid=None, now=None):
    """孩子端商品卡：价格（健康零食九折）、库存（剩 3 件 / 最后一件 / 已兑完）、下次可兑、还差多少分、再打几次卡。"""
    now = now or get_local_now()
    price = LQP2.snack_price({'category': it.category, 'health': it.health, 'price': it.price})
    v = {'id': it.id, 'name': it.name, 'category': it.category, 'cat_label': LQP2.CATEGORY_LABEL.get(it.category, it.category),
         'price': price, 'orig': it.price if price != it.price else None, 'icon': it.icon or '🎁', 'health': it.health or '',
         'image': url_for('lqf_shop_img', iid=it.id, v=(it.image or 'svg')[-12:]), 'stock': it.stock, 'limited': bool(it.limited),
         'minutes': it.minutes, 'level_req': int(it.level_req or 0), 'can': True, 'why': '', 'next_at': ''}
    if it.stock is not None:
        v['stock_label'] = '已兑完' if it.stock <= 0 else ('最后一件' if it.stock == 1 else '剩 %d 件' % it.stock)
        if it.stock <= 0:
            v['can'], v['why'] = False, '已兑完'
    if kid is not None:
        if v['can'] and it.category in LQP2.PHYSICAL:
            pend = ShopOrder.query.filter_by(kid_id=kid.id, item_id=it.id, status='pending').first()
            if pend is not None:
                v['can'], v['why'] = False, '已经下单，等爸爸妈妈给你'
            else:
                rd = int(it.repeat_days or _pet_cfg(kid.owner_id).get('repeat_days') or LQP2.REPEAT_DAYS)
                last = ShopOrder.query.filter(ShopOrder.kid_id == kid.id, ShopOrder.item_id == it.id, ShopOrder.status == 'delivered',
                                              ShopOrder.handled_at >= now - timedelta(days=rd)).order_by(ShopOrder.handled_at.desc()).first()
                if last is not None:
                    nx = last.handled_at + timedelta(days=rd)
                    v['can'], v['why'], v['next_at'] = False, '下次可兑：%d 月 %d 日' % (nx.month, nx.day), nx.strftime('%m-%d')
        if v['can'] and it.weekly_limit:
            n = ShopOrder.query.filter(ShopOrder.kid_id == kid.id, ShopOrder.item_id == it.id, ShopOrder.created_at >= _shop_week_start(now),
                                       ShopOrder.status.notin_(('rejected', 'cancelled', 'revoked'))).count()
            if n >= int(it.weekly_limit):
                v['can'], v['why'] = False, '这周已经换了 %d 次（每周最多 %d 次）' % (n, it.weekly_limit)
        avail = _kid_avail(kid)
        if v['can'] and int(kid.debt or 0) > 0:
            v['can'], v['why'] = False, '还欠 %d 分，先打卡把欠分还上' % kid.debt
        if v['can'] and avail < price:
            short = price - avail
            per = _kid_daily_avg(kid) or 30
            v['can'], v['why'] = False, '还差 %d 积分，大约再打 %d 次卡就够了' % (short, max(1, int(math.ceil(short / float(per)))))
            v['short'] = short
    return v


def _kid_daily_avg(kid):
    """孩子近 4 周平均每天得多少积分（估算「再打几次卡」、心愿进度）。"""
    since = get_local_now() - timedelta(days=28)
    tot = db.session.query(db.func.coalesce(db.func.sum(LqPointLog.delta), 0)).filter(
        LqPointLog.kid_id == kid.id, LqPointLog.delta > 0, LqPointLog.created_at >= since,
        LqPointLog.kind.notin_(('refund', 'shop_refund', 'saving_out', 'wish_unlock'))).scalar() or 0
    return int(round(float(tot) / 28.0)) if tot else 0


def _shop_buy(kid, item_id, now=None):
    """积分兑换（事务内：校验积分、欠分、库存、限兑、等级门槛 → 扣分建单）。两人同时抢最后一件只成功一个（条件更新库存）。"""
    now = now or get_local_now()
    it = ShopItem.query.filter_by(id=item_id, owner_id=kid.owner_id, on_sale=True).first()
    if it is None:
        raise PetErr('这个商品下架了')
    cfg = _pet_cfg(kid.owner_id)
    v = _shop_item_view(it, kid, now)
    if not v['can']:
        raise PetErr(v['why'])
    pet = _pet_main(kid.id)
    if it.level_req and (pet is None or (pet.level or 1) < it.level_req):
        raise PetErr('宠物 Lv%d 才能兑换' % it.level_req)
    if it.category == 'snack':
        day0 = datetime.combine(now.date(), datetime.min.time())
        tq = ShopOrder.query.filter(ShopOrder.kid_id == kid.id, ShopOrder.category == 'snack',
                                    ShopOrder.status.notin_(('rejected', 'cancelled', 'revoked')))
        today_n = tq.filter(ShopOrder.created_at >= day0).count()
        sweet_ids = [x.id for x in ShopItem.query.filter(ShopItem.owner_id == kid.owner_id, ShopItem.health.in_(('甜食', '零食'))).all()]
        week_n = tq.filter(ShopOrder.created_at >= _shop_week_start(now), ShopOrder.item_id.in_(sweet_ids or [0])).count()
        ok, why = LQP2.snack_check({'category': 'snack', 'health': it.health}, now, today_n, week_n, cfg.get('snack'))
        if not ok:
            raise PetErr(why)
    if it.category == 'pc_time':
        vr = cfg.get('voucher') or {}
        wk = ShopOrder.query.filter(ShopOrder.kid_id == kid.id, ShopOrder.category == 'pc_time', ShopOrder.created_at >= _shop_week_start(now),
                                    ShopOrder.status.notin_(('revoked', 'cancelled'))).count()
        if wk >= int(vr.get('weekly_buy', 5)):
            raise PetErr('这周已经换了 %d 张时长券（每周最多 %d 张）' % (wk, int(vr.get('weekly_buy', 5))))
    price = v['price']
    if it.stock is not None:                                  # 条件扣库存：抢最后一件，后提交的扣不到 → 提示已兑完、不扣积分
        got = db.session.query(ShopItem).filter(ShopItem.id == it.id, ShopItem.stock > 0).update({ShopItem.stock: ShopItem.stock - 1},
                                                                                              synchronize_session=False)
        if not got:
            it.out_count = int(it.out_count or 0) + 1
            db.session.commit()
            raise PetErr('刚刚被兑完了，没有扣你的积分')
    virtual = it.category == 'pc_time'
    o = ShopOrder(owner_id=kid.owner_id, kid_id=kid.id, item_id=it.id, name=it.name, category=it.category, points=price,
                  type='virtual' if virtual else 'normal', status='done' if virtual else 'pending')
    db.session.add(o)
    db.session.flush()
    _lq_points(kid, -price, 'shop', '兑换「%s」' % it.name, ref_id=o.id)
    res = {'order_id': o.id, 'virtual': virtual}
    if it.category == 'pc_time':
        vc = PcTimeVoucher(owner_id=kid.owner_id, kid_id=kid.id, order_id=o.id, minutes=int(it.minutes or 10), status='unused',
                           expires_at=now + timedelta(days=int((cfg.get('voucher') or {}).get('valid_days', 7))))
        db.session.add(vc)
        db.session.flush()
        o.ref = 'v%d' % vc.id
        res['voucher_id'] = vc.id
    else:
        _pet_remind(kid.owner_id, '🛍 %s 兑换了「%s」（%d 积分），待发放' % (kid.name, it.name, price),
                   '东西给到孩子后，在「家庭打卡 → 商城 → 待兑换」勾选「已兑换」；不同意点「撤销」（积分和库存自动退回）。')
    db.session.refresh(it) if it.stock is not None else None
    if it.stock is not None and it.stock <= 0 and it.limited:
        it.on_sale = False                                    # 限量款兑完自动下架
    _pet_bump(kid.id)
    db.session.commit()
    return res


def _shop_buy_decor(kid, code, early=False):
    """宠物装扮 / 收藏玩具 / 房间：虚拟商品，兑换后马上到账（不需要家长确认）。只有特效 / 金色 / 进化有等级门槛，差 3 级以内 1.5 倍积分提前兑。"""
    d = LQP2.DECO.get(code)
    kind = 'deco'
    if d is None and code in LQP2.CTOY:
        d, kind = dict(LQP2.CTOY[code], level=0, slot='toy'), 'toy'
    if d is None and code in LQP2.ROOM:
        d, kind = dict(LQP2.ROOM[code], level=0, slot='room'), 'room'
    if d is None and code in LQP2.FURN:
        d, kind = dict(LQP2.FURN[code], level=0, slot='furn'), 'furn'
    if d is None and code in LQP2.SOUND_PACK:                  # 三期：音效主题包（和皮肤放在一起卖）
        d, kind = dict(LQP2.SOUND_PACK[code], level=0, slot='sound'), 'sound'
        if d.get('ms'):
            raise PetErr('这个音效包要连续打卡 %d 天才能得到' % d['ms'])
        if not d['price']:
            raise PetErr('这个音效包是免费的，直接选就行')
    if d is None and code.startswith('tb_') and code[3:] in LQP2.TIMBRE_VOICE:   # 三期：说话音色
        _tb = {c: (n, pr) for c, n, pr in LQP2.TIMBRES}[code[3:]]
        d, kind = dict(name='说话音色「%s」' % _tb[0], price=_tb[1], level=0, slot='sound'), 'sound'
        if not d['price']:
            raise PetErr('这是默认音色，直接选就行')
    if d is None:
        raise PetErr('没有这件')
    if d.get('milestone'):
        raise PetErr('这是连续打卡 %d 天的限定，不卖' % d['milestone'])
    if PetWardrobe.query.filter_by(kid_id=kid.id, code=code).first() is not None:
        raise PetErr('已经有了')
    pet = _pet_main(kid.id)
    lv = pet.level if pet else 1
    price = int(d.get('price') or 0)
    if d.get('level') and lv < d['level']:
        if lv >= d['level'] - LQP2.EARLY_LEVEL_GAP and early:
            price = int(math.ceil(price * LQP2.EARLY_FACTOR))
        else:
            raise PetErr('宠物 Lv%d 才能兑换（差 %d 级以内可以 1.5 倍积分提前兑换）' % (d['level'], LQP2.EARLY_LEVEL_GAP))
    if int(kid.debt or 0) > 0:
        raise PetErr('还欠 %d 分，先打卡把欠分还上' % kid.debt)
    if _kid_avail(kid) < price:
        raise PetErr('积分不够：要 %d，现在可用 %d' % (price, _kid_avail(kid)))
    o = ShopOrder(owner_id=kid.owner_id, kid_id=kid.id, name=d['name'], category='pet_decor', points=price, type='virtual', status='done', ref=code)
    db.session.add(o)
    db.session.flush()
    if price:
        _lq_points(kid, -price, 'shop', '宠物装扮「%s」' % d['name'], ref_id=o.id)
    _pet_own(kid, code, kind, 'shop', o.id)
    out = {'order_id': o.id, 'kind': kind, 'price': price}
    if kind == 'toy' and pet is not None and pet.hatched:      # 收藏玩具：宠物马上玩一次（心情 +10）
        try:
            out['play'] = _pet_play_toy(kid, code)
        except PetErr:
            pass
    _pet_bump(kid.id)
    db.session.commit()
    return out


def _shop_refund(o, by_id=None, why='家长撤销'):
    """撤销兑换：积分全额退回；实物库存退回；虚拟商品收回（已经用掉的时长不退）。"""
    if o.status in ('rejected', 'cancelled', 'revoked', 'expired'):
        return False
    kid = db.session.get(LqKid, o.kid_id)
    refund = int(o.points or 0)
    if o.category == 'pc_time' and o.ref and o.ref.startswith('v'):
        vc = db.session.get(PcTimeVoucher, int(o.ref[1:]))
        if vc is not None:
            used_min = int(vc.used_seconds or 0) // 60
            if vc.status in ('used',):
                refund = 0
            elif used_min:
                refund = int(round(refund * max(0, vc.minutes - used_min) / float(vc.minutes or 1)))
            vc.status = 'revoked'
    if o.category == 'pet_decor' and o.ref:
        w = PetWardrobe.query.filter_by(kid_id=o.kid_id, code=o.ref).first()
        if w is not None:
            db.session.delete(w)
            for p in Pet.query.filter_by(kid_id=o.kid_id).all():
                eq = _pet_equip(p)
                if o.ref in eq.values():
                    p.equip_json = json.dumps({k: v for k, v in eq.items() if v != o.ref})
    if o.item_id and o.category in LQP2.PHYSICAL:
        it = db.session.get(ShopItem, o.item_id)
        if it is not None and it.stock is not None:
            it.stock = int(it.stock) + 1
    if o.type == 'wish' and o.wish_item_id:
        w = db.session.get(WishItem, o.wish_item_id)
        if w is not None:
            w.status = 'active'
            w.locked_points = 0
    if kid is not None and refund:
        _lq_points(kid, refund, 'shop_refund', '「%s」%s，退回积分' % (o.name, why), ref_id=o.id, by_id=by_id)
    o.status = 'revoked' if o.type == 'virtual' else ('cancelled' if o.type == 'wish' else 'rejected')
    o.handled_by_id, o.handled_at = by_id, get_local_now()
    if kid is not None:
        _pet_bump(kid.id)
    return True


def _shop_deliver(o, by_id):
    if o.status != 'pending':
        return False
    o.status, o.handled_by_id, o.handled_at = 'delivered', by_id, get_local_now()
    _pet_bump(o.kid_id)
    return True


def _shop_housekeeping(now):
    """后台：时长券过期退分、心愿「已购买」7 天自动完成、周日 21 点储蓄罐利息、周一零食自动补货。"""
    for vc in PcTimeVoucher.query.filter(PcTimeVoucher.status.in_(('unused', 'paused')), PcTimeVoucher.expires_at < now).limit(200).all():
        kid = db.session.get(LqKid, vc.kid_id)
        o = db.session.get(ShopOrder, vc.order_id) if vc.order_id else None
        left = max(0, vc.minutes - int(vc.used_seconds or 0) // 60)
        pts = int(round((o.points if o else 0) * left / float(vc.minutes or 1)))
        vc.status = 'expired_refunded'
        if kid is not None and pts:
            _lq_points(kid, pts, 'shop_refund', '电脑时长券过期（剩 %d 分钟没用），退回积分' % left, ref_id=vc.order_id)
            _pet_bump(kid.id)
    for o in ShopOrder.query.filter(ShopOrder.status == 'bought', ShopOrder.bought_at < now - timedelta(days=7)).limit(200).all():
        o.status = 'received'
        o.handled_at = now
    if now.weekday() == 6 and now.strftime('%H:%M') >= '21:00':
        key = now.strftime('%Y-%m-%d')
        for oid in [x[0] for x in db.session.query(PetSaving.owner_id).distinct().all()]:
            got = {}
            setting_json_update('lqpet_interest:%d' % oid, lambda d_, _k=key: got.update(first=d_.get('day') != _k) or d_.update(day=_k))
            if got.get('first'):
                _saving_interest(oid, now)
    if now.weekday() == 0:
        key = now.strftime('%Y-%m-%d')
        for it in ShopItem.query.filter(ShopItem.auto_restock == True, ShopItem.limited == False, ShopItem.stock_initial.isnot(None),   # noqa: E712
                                        ShopItem.stock < ShopItem.stock_initial).all():
            st_k = 'lqpet_restock:%d' % it.id
            if get_setting(st_k, '') != key:
                it.stock = it.stock_initial
                set_setting(st_k, key)
    db.session.commit()


def _saving_bal(kid_id):
    return int(db.session.query(db.func.coalesce(db.func.sum(PetSaving.amount), 0)).filter(
        PetSaving.kid_id == kid_id, PetSaving.withdrawn_at.is_(None)).scalar() or 0)


def _saving_interest(owner_id, now):
    cfg = _pet_cfg(owner_id)
    for kid in _pet_kids(owner_id):
        bal = _saving_bal(kid.id)
        if bal <= 0:
            continue
        it = min(int(cfg.get('interest_cap', 50)), int(bal * float(cfg.get('interest_rate', 0.05))))
        if it > 0:
            db.session.add(PetSaving(owner_id=owner_id, kid_id=kid.id, amount=it, kind='interest', deposited_at=now))
            _pet_bump(kid.id)


def _saving_deposit(kid, amount):
    amount = int(amount or 0)
    if amount <= 0:
        raise PetErr('存多少积分？')
    if _kid_avail(kid) < amount:
        raise PetErr('可用积分不够（现在 %d）' % _kid_avail(kid))
    _lq_points(kid, -amount, 'saving', '存进储蓄罐 %d 分（存满 7 天才能取，每周日发利息）' % amount)
    db.session.add(PetSaving(owner_id=kid.owner_id, kid_id=kid.id, amount=amount, kind='deposit'))
    _pet_bump(kid.id)
    db.session.commit()
    return _saving_bal(kid.id)


def _saving_withdraw(kid):
    """取出存满 7 天的（利息跟着一起取，利息不受 7 天限制）。"""
    cfg = _pet_cfg(kid.owner_id)
    now = get_local_now()
    lock = timedelta(days=int(cfg.get('saving_lock_days', 7)))
    rows = PetSaving.query.filter(PetSaving.kid_id == kid.id, PetSaving.withdrawn_at.is_(None)).all()
    ok = [r for r in rows if r.kind == 'interest' or (now - (r.deposited_at or now)) >= lock]
    if not ok:
        nx = min((r.deposited_at + lock for r in rows if r.kind == 'deposit'), default=None)
        raise PetErr('还没存满 7 天%s' % ('，%s 以后能取' % nx.strftime('%m 月 %d 日') if nx else ''))
    tot = sum(int(r.amount or 0) for r in ok)
    for r in ok:
        r.withdrawn_at = now
    _lq_points(kid, tot, 'saving_out', '从储蓄罐取出 %d 分' % tot)
    _pet_bump(kid.id)
    db.session.commit()
    return tot


# —— 心愿 ——
def _wish_price(owner_id, name, guess=None):
    """心愿自动定价：按素材库同类 / 预置商品的价格推算（积分比例由预置商品价格自动推算）。"""
    it, conf = LQP2.guess_from_name(name)
    if it is not None and conf >= 0.5:
        return int(it['price']), 'auto', it
    if guess:
        return int(guess), 'ai', None
    return 500, 'auto', None


def _wish_add(kid, name, shop_item_id=None, image='', icon=''):
    cfg = _pet_cfg(kid.owner_id)
    if WishItem.query.filter_by(kid_id=kid.id, status='active').count() >= int(cfg.get('wish_max', 3)):
        raise PetErr('心愿单最多放 %d 个，先实现或移掉一个' % int(cfg.get('wish_max', 3)))
    src, price, by, ic = 'child', 0, 'auto', icon or '🎁'
    if shop_item_id:
        it = ShopItem.query.filter_by(id=shop_item_id, owner_id=kid.owner_id).first()
        if it is None:
            raise PetErr('没有这个商品')
        name, price, src, ic = it.name, LQP2.snack_price({'category': it.category, 'health': it.health, 'price': it.price}), 'shop', it.icon or ic
    else:
        name = (name or '').strip()[:40]
        if not name:
            raise PetErr('想要什么？写个名字')
        price, by, lib = _wish_price(kid.owner_id, name)
        if lib is not None and not icon:
            ic = lib['icon']
    w = WishItem(owner_id=kid.owner_id, kid_id=kid.id, name=name, icon=ic, image=image or '', source=src, shop_item_id=shop_item_id,
                 price=price, price_by=by, need_confirm=price > int(cfg.get('wish_confirm_over', 3000)))
    db.session.add(w)
    db.session.flush()
    if w.need_confirm:
        _pet_remind(kid.owner_id, '⭐ %s 想要「%s」（%d 积分，超过 %d 要你确认一次）' % (kid.name, name, price, int(cfg.get('wish_confirm_over', 3000))),
                   '在「家庭打卡 → 商城 → 心愿」里确认或改价。')
    _pet_bump(kid.id)
    db.session.commit()
    return w


def _wish_lock(kid, wid, amount):
    w = WishItem.query.filter_by(id=wid, kid_id=kid.id, status='active').first()
    if w is None:
        raise PetErr('没有这个心愿')
    amount = int(amount or 0)
    if amount < 0:                                             # 解锁
        w.locked_points = max(0, int(w.locked_points or 0) + amount)
    else:
        room = max(0, int(w.price or 0) - int(w.locked_points or 0))
        amount = min(amount, room, _kid_avail(kid))
        if amount <= 0:
            raise PetErr('没有可以锁进去的积分了')
        w.locked_points = int(w.locked_points or 0) + amount
    _pet_bump(kid.id)
    db.session.commit()
    return w


def _wish_redeem(kid, wid):
    w = WishItem.query.filter_by(id=wid, kid_id=kid.id, status='active').first()
    if w is None:
        raise PetErr('没有这个心愿')
    if w.need_confirm:
        raise PetErr('这个心愿要爸爸妈妈先确认一次')
    have = int(kid.points or 0) - (_wish_locked(kid.id) - int(w.locked_points or 0))
    if int(kid.debt or 0) > 0 or have < int(w.price or 0):
        raise PetErr('积分还差 %d' % max(0, int(w.price or 0) - have))
    w.locked_points = 0
    w.status, w.achieved_at = 'achieved', get_local_now()
    o = ShopOrder(owner_id=kid.owner_id, kid_id=kid.id, item_id=w.shop_item_id, name=w.name, category='wish', points=int(w.price or 0),
                  type='wish', status='to_buy', wish_item_id=w.id)
    db.session.add(o)
    db.session.flush()
    _lq_points(kid, -int(w.price or 0), 'wish', '兑换心愿「%s」' % w.name, ref_id=o.id)
    _pet_remind(kid.owner_id, '⭐ %s 的心愿「%s」攒够积分下单了' % (kid.name, w.name), '买好后在「家庭打卡 → 商城 → 待购买」点「已购买」（唯一需要的操作）。')
    _pet_bump(kid.id)
    db.session.commit()
    return o


def _wish_check_remind(kid):
    """进度到 80% 时提前提醒家长准备购买（一次）。"""
    for w in WishItem.query.filter_by(kid_id=kid.id, status='active', reminded=False).all():
        if w.price and int(kid.points or 0) >= int(w.price * 0.8):
            w.reminded = True
            _pet_remind(kid.owner_id, '⭐ %s 的心愿「%s」快攒够了（%d / %d）' % (kid.name, w.name, int(kid.points or 0), w.price), '可以提前准备购买。')


# —— 电脑时长券（LockQuiz 客户端调用；以服务器心跳累计为准）——
def _vc_today_usage(kid_id, now):
    day0 = datetime.combine(now.date(), datetime.min.time())
    logs = PcTimeLog.query.join(PcTimeVoucher, PcTimeVoucher.id == PcTimeLog.voucher_id).filter(
        PcTimeVoucher.kid_id == kid_id, PcTimeLog.at >= day0).all()
    uses = len([l for l in logs if l.event == 'start'])
    secs = 0
    for l in logs:
        if l.event in ('heartbeat', 'finish', 'lock', 'remote_end', 'pause'):
            try:
                secs += int((l.detail or '0').split(':')[0])
            except ValueError:
                pass
    ends = [l.at for l in logs if l.event in ('finish', 'lock', 'remote_end', 'pause')]
    return uses, secs // 60, (max(ends) if ends else None), secs


def _vc_view(vc):
    left = max(0, (vc.minutes + int(vc.extended_minutes or 0)) * 60 - int(vc.used_seconds or 0))
    return {'id': vc.id, 'minutes': vc.minutes, 'extended': int(vc.extended_minutes or 0), 'status': vc.status,
            'status_label': {'unused': '未使用', 'in_use': '使用中', 'paused': '暂停（可续用）', 'used': '已用完',
                             'expired_refunded': '已过期退分', 'revoked': '已撤销'}.get(vc.status, vc.status),
            'left_seconds': left, 'used_seconds': int(vc.used_seconds or 0),
            'expires': vc.expires_at.strftime('%m-%d %H:%M') if vc.expires_at else ''}


def _vc_start(kid, vid, device_id=None, now=None):
    now = now or get_local_now()
    vc = PcTimeVoucher.query.filter_by(id=vid, kid_id=kid.id).first()
    if vc is None or vc.status not in ('unused', 'paused'):
        raise PetErr('这张券不能用了')
    if vc.expires_at and vc.expires_at < now:
        raise PetErr('这张券过期了（积分会自动退回）')
    if PcTimeVoucher.query.filter(PcTimeVoucher.kid_id == kid.id, PcTimeVoucher.status == 'in_use', PcTimeVoucher.id != vc.id).first():
        raise PetErr('每次只能用 1 张券')
    cfg = _pet_cfg(kid.owner_id)
    uses, mins, last_end, _secs = _vc_today_usage(kid.id, now)
    ok, why, left_today = LQP2.voucher_check(now, uses, mins, last_end, cfg.get('voucher'), banned=_pet_banned(kid), resume=vc.status == 'paused')
    if not ok:
        raise PetErr(why)
    left = max(0, (vc.minutes + int(vc.extended_minutes or 0)) * 60 - int(vc.used_seconds or 0))
    run = min(left, left_today * 60)
    if run <= 0:
        raise PetErr('这张券已经用完了')
    resumed = vc.status == 'paused'
    vc.status, vc.session_at, vc.last_heartbeat_at, vc.device_id, vc.cmd = 'in_use', now, now, device_id, ''
    vc.started_at = vc.started_at or now
    db.session.add(PcTimeLog(voucher_id=vc.id, owner_id=kid.owner_id, event='start' if not resumed else 'resume', at=now,
                             detail='本段最多 %d 秒' % run))
    _pet_bump(kid.id)
    db.session.commit()
    return {'voucher': _vc_view(vc), 'run_seconds': run, 'ends_at': (now + timedelta(seconds=run)).strftime('%H:%M:%S'),
            'warn': [120, 60]}


def _vc_heartbeat(kid, vid, used_delta, device_id=None, final=False, why='', now=None):
    """心跳：客户端报这一段新用掉的秒数（单调计时器累计，改系统时间不影响）；服务器按两次心跳的间隔封顶（关机 / 睡眠的时间不算）。
    补报和服务器记录不一致时取较大值（宁可多算不少算）。返回剩余秒数和家长命令（end / extend）。"""
    now = now or get_local_now()
    vc = PcTimeVoucher.query.filter_by(id=vid, kid_id=kid.id).first()
    if vc is None:
        raise PetErr('没有这张券')
    try:
        used_delta = max(0, min(int(used_delta or 0), 3600))
    except (TypeError, ValueError):
        used_delta = 0
    gap = int((now - (vc.last_heartbeat_at or now)).total_seconds()) if vc.status == 'in_use' else 0
    if vc.status == 'in_use':
        srv = min(gap, 15) if gap > 0 else 0                    # 服务器侧：两次心跳之间最多算 15 秒（心跳 3~10 秒一次；断开的时间不算）
        add = max(used_delta, srv) if used_delta <= gap + 5 else used_delta     # 断网补报：客户端报的大于间隔 → 用客户端的（取较大值）
        if used_delta > gap + 120 and gap > 0:
            db.session.add(PcTimeLog(voucher_id=vc.id, owner_id=kid.owner_id, event='anomaly', at=now,
                                     detail='补报 %d 秒，间隔 %d 秒（断网后补报或改了系统时间）' % (used_delta, gap)))
        vc.used_seconds = int(vc.used_seconds or 0) + add
        db.session.add(PcTimeLog(voucher_id=vc.id, owner_id=kid.owner_id, event='finish' if final else 'heartbeat', at=now,
                                 detail='%d:%s' % (add, why[:60])))
    vc.last_heartbeat_at = now
    total = (vc.minutes + int(vc.extended_minutes or 0)) * 60
    left = max(0, total - int(vc.used_seconds or 0))
    cfg = _pet_cfg(kid.owner_id)
    end_hm = (cfg.get('voucher') or {}).get('end', '20:30')
    cmd = vc.cmd or ''
    if vc.status == 'in_use' and now.strftime('%H:%M') >= end_hm:
        cmd = cmd or 'end'                                      # 可使用时段结束：自动暂停
        why = why or '到了 %s，时长券暂停' % end_hm
    _secs_today = _vc_today_usage(kid.id, now)[3]
    _daily_left = int((cfg.get('voucher') or {}).get('daily_minutes', 30)) * 60 - _secs_today
    try:
        _end_left = int((datetime.combine(now.date(), datetime.strptime(end_hm, '%H:%M').time()) - now).total_seconds())
    except ValueError:
        _end_left = left
    if vc.status == 'in_use' and _daily_left <= 0:
        cmd = cmd or 'end'
        why = why or '今天时长券用满了'
    if final or left <= 0 or cmd == 'end':
        if vc.status == 'in_use':
            vc.status = 'used' if left <= 0 else 'paused'
            db.session.add(PcTimeLog(voucher_id=vc.id, owner_id=kid.owner_id, event='remote_end' if vc.cmd == 'end' else ('lock' if left <= 0 else 'pause'),
                                     at=now, detail='0:%s' % (why or '')[:60]))
        vc.cmd = ''
        cmd = 'end' if not final else ''
    _pet_bump(kid.id)
    db.session.commit()
    # 这一段还能用多久 = 券剩余、今天时长券剩余额度、离可用时段结束 三者取小（倒计时条显示的就是这个）
    eff = max(0, min(left, _daily_left, _end_left)) if vc.status == 'in_use' else 0
    return {'voucher': _vc_view(vc), 'left_seconds': eff, 'cmd': cmd, 'why': why}


def _vc_parent(vc, act, minutes=0, by_id=None):
    if act == 'end':
        if vc.status != 'in_use':
            raise PetErr('这张券现在没在用')
        vc.cmd = 'end'
        db.session.add(PcTimeLog(voucher_id=vc.id, owner_id=vc.owner_id, event='remote_end', at=get_local_now(), detail='0:家长远程提前结束'))
    elif act == 'extend':
        m = max(1, min(120, int(minutes or 10)))
        vc.extended_minutes = int(vc.extended_minutes or 0) + m
        if vc.status == 'used':
            vc.status = 'paused'
        db.session.add(PcTimeLog(voucher_id=vc.id, owner_id=vc.owner_id, event='extend', at=get_local_now(), detail='0:家长延长 %d 分钟（不扣积分）' % m))
    _pet_bump(vc.kid_id)
    db.session.commit()


# ═══════════════ 状态（锁屏端 / 网页孩子端 / 宠物墙共用）═══════════════
def _pet_rest_now(owner_id, name):
    """现在是不是「休息时间」（电脑锁屏作息的非开放时段）：宠物任何声音都不出、显示睡着。"""
    now = get_local_now()
    for dev in LqDevice.query.filter_by(owner_id=owner_id, is_active=True, kind='pc').all():
        try:
            c = json.loads(dev.config_json or '{}')
        except ValueError:
            continue
        if not (c.get('use_periods') and c.get('periods')):
            continue
        hm = now.strftime('%H:%M')
        inside = any(now.weekday() in [int(x) for x in (p.get('days') or [])] and str(p.get('start', '')) <= hm < str(p.get('end', ''))
                     for p in c['periods'])
        return not inside
    return now.strftime('%H:%M') >= '21:30' or now.strftime('%H:%M') < '06:30'


def _pet_line(kid, pet, today_srcs, cfg, kid_mode):
    """宠物说的话：只夸具体行为（按今天的打卡结果），不说「你真聪明」类评价。"""
    if pet is None:
        return '来领养一只小宠物吧！'
    if not pet.hatched:
        return '我还在蛋里，打一次卡我就出来啦！'
    if pet.state == 'sick':
        return LQP2.CARE_LINES[2]
    if pet.state == 'stunted':
        return '我停止长大了……先治好病，再连续打卡 2 天我就能长大！'
    if pet.state == 'hungry' or int(pet.satiety or 0) < 30:
        return LQP2.CARE_LINES[0]
    if today_srcs.get('english'):
        return '今天英语读得真好，我都听懂啦！'
    if today_srcs.get('sport'):
        return '你运动的样子真帅，我也想跳！'
    if today_srcs.get('exam'):
        return '单元测做完啦，好认真！'
    if today_srcs.get('quiz'):
        return '今天答题好认真，我吃得饱饱的！'
    if today_srcs.get('praise'):
        return '谢谢你今天的好表现！'
    act, _up = _pet_festivals(kid.owner_id, kid.id, cfg=cfg)
    if act:
        return act[0]['line']
    cheers = cfg.get('cheers') or LQP2.CHEERS
    fb = LQP2.CARE_LINES[3] if not today_srcs else cheers[(_pet_today().toordinal() + kid.id) % len(cheers)]
    return _pet_ai_line(kid, today_srcs, fb) if today_srcs else fb


def _pet_tasks_today(kid, today_srcs):
    """今日任务卡：答题、运动、英语、看课、好表现（家长布置的打卡任务也列上）。"""
    ts = [{'key': 'quiz', 'label': '锁屏答题', 'icon': '✏️', 'done': bool(today_srcs.get('quiz'))}]
    have = {t.kind for t in LqTask.query.filter_by(owner_id=kid.owner_id, member=kid.name, is_active=True).all()}
    if 'sport' in have or not have:
        ts.append({'key': 'sport', 'label': '运动打卡', 'icon': '🏃', 'done': bool(today_srcs.get('sport'))})
    if have & {'english', 'read'} or not have:
        ts.append({'key': 'english', 'label': '英语跟读', 'icon': '🔤', 'done': bool(today_srcs.get('english'))})
    ts.append({'key': 'lesson', 'label': '看课', 'icon': '📺', 'done': bool(today_srcs.get('lesson'))})
    ts.append({'key': 'praise', 'label': '好表现', 'icon': '⭐', 'done': bool(today_srcs.get('praise'))})
    return ts


def _pet_view(p, rest=False, size=200, anim=True):
    eq = _pet_equip(p)
    stage = LQP2.stage_of(p.level or 1, p.hatched, p.evolved)
    expr = LQP2.expression({k: getattr(p, k) for k, _n in LQP2.STATS} | {'state': p.state}, rest)
    sp = LQP2.species(p.species)
    return {'id': p.id, 'species': p.species, 'species_name': sp['name'], 'tier': sp['tier'], 'tier_label': LQP2.TIER_LABEL[sp['tier']],
            'name': p.name or sp['name'], 'level': p.level or 1, 'exp': p.exp or 0, 'exp_need': LQP2.exp_need(p.level or 1),
            'stage': stage, 'stage_label': LQP2.STAGE_LABEL[stage], 'state': p.state or 'normal', 'state_label': LQP2.STATE_LABEL.get(p.state or 'normal'),
            'stats': {k: int(getattr(p, k) or 0) for k, _n in LQP2.STATS}, 'hearts': {k: LQP2.hearts(getattr(p, k)) for k, _n in LQP2.STATS},
            'expr': expr, 'equip': eq, 'is_main': bool(p.is_main), 'hatched': bool(p.hatched), 'sound': sp['sound'],
            'slots': LQP2.slots_open(p.level or 1), 'evo_dir': p.evo_dir or '',
            'svg': LQP2.pet_svg(p.species, stage, expr, eq, p.state or 'normal', LQP2.level_skin(p.level or 1), p.evo_dir or '', size=size, anim=anim),
            # v3.110 3D 形象（static/pet3d.js 画）：等级形态的装扮 + 自己穿的（按部位顶替）
            'look3d': _fig_with_ref(LQP2.look3d(p.species, p.level or 1, bool(p.hatched), bool(p.evolved), p.evo_dir or '', eq, expr, p.state or 'normal'), p)}


def _pet_state(kid, full=True):
    cfg = _pet_cfg(kid.owner_id)
    _pet_settle_kid(kid, cfg)
    st = _pet_streak(kid)
    db.session.commit()
    pets = Pet.query.filter_by(kid_id=kid.id).order_by(Pet.is_main.desc(), Pet.id).all()
    main = next((p for p in pets if p.is_main), pets[0] if pets else None)
    today = _pet_today().isoformat()
    srcs = _pet_day_sources(kid.id, today)
    if main is not None and not main.hatched and any(srcs.get(s_) for s_ in LQP2.CHECKIN_SOURCES):
        # ★ 2026-10-24 现场截图：今天先答了题、后领养的蛋 —— 当天答题只发一次，蛋一直不孵化，孩子不知道还要做什么。今天已经打过卡就马上孵化
        _pet_hatch(kid, main)
        _pet_bump(kid.id)
        db.session.commit()
    kid_mode = _pet_kid_mode(kid.owner_id, kid, cfg)
    rest = _pet_rest_now(kid.owner_id, kid.name)
    ev_today = PetEvent.query.filter(PetEvent.kid_id == kid.id, PetEvent.day == today, PetEvent.status == 'granted').order_by(PetEvent.id.desc()).limit(12).all()
    out = {'ok': True, 'ver': int(st.ver or 0), 'cfg_ver': int(cfg.get('_ver') or 0), 'kid': {'id': kid.id, 'name': kid.name},
           'kid_mode': kid_mode, 'rest': rest, 'sound': bool(cfg.get('sound', True)) and not rest, 'enabled': _pet_enabled(kid.owner_id, kid.id, cfg),
           'points': int(kid.points or 0), 'avail': _kid_avail(kid), 'debt': int(kid.debt or 0),
           'streak': {'current': int(st.current or 0), 'best': int(st.best or 0), 'missed': int(st.missed or 0), 'makeup': int(st.makeup_cards or 0),
                      'ban_left': int(st.ban_left or 0), 'milestones': LQP2.STREAK_MILESTONES,
                      'next': next(({'days': d, 'label': l} for d, l in LQP2.STREAK_MILESTONES if d > int(st.current or 0)), None)},
           'tokens': {k: v for k, v in _pet_tokens(st).items() if k in ('normal', 'rare', 'myth')},
           'inv': _pet_inv(kid.id), 'items': LQP2.ITEMS, 'tasks': _pet_tasks_today(kid, srcs), 'today_sources': srcs,
           'today': [{'label': LQP2.SOURCE_LABEL.get(e.source, e.source), 'items': json.loads(e.items_json or '{}'), 'exp': e.exp,
                      'score': e.score, 'note': e.note or '', 'at': e.created_at.strftime('%H:%M') if e.created_at else ''} for e in ev_today],
           'line': _pet_line(kid, main, srcs, cfg, kid_mode), 'pets': [], 'main': None}
    if main is not None:
        out['main'] = _pet_view(main, rest)
        try:                                                     # ★ 2026-11-10 宠物的心情：撒娇 / 卖萌 / 发脾气…（按孩子今天的状态）
            out['emotion'] = _pet_emotion(kid, main, srcs, st, cfg)
        except Exception:                                        # noqa: BLE001
            _swallow()
        # v3.110（2026-11-01「宠物参考截图做成 3D 展示动画」「孩子说现在的宠物一点都不好看」）：
        #   形象 = AI 公仔图（截图同画风；说话换闭嘴图、眨眼换闭眼图）；还没画好就用程序 3D（static/pet3d.js），都没有才用老 SVG。
        #   原来的 8 级插画（形态之间装扮乱跳、和自己穿的衣服对不上）不再用。
        _lk = out['main']['look3d']
        out['main']['fig'] = _fig_view(_lk, kid.owner_id, cfg) if main.hatched else {'img': '', 'busy': False}
        if not main.hatched and cfg.get('ai_look', True) and _lq_asr_cfg(False) is not None:
            # ★ 2026-11-10「宠物形态需要刚从蛋里面出来就要有」：还是蛋的时候就把孵出来的样子（正面 + 表情 + 侧面 / 背面）先画好，一破壳就是公仔
            try:
                _hl = _fig_with_ref(LQP2.look3d(main.species, main.level or 1, True, bool(main.evolved), main.evo_dir or '', _pet_equip(main), 'happy', 'normal'), main)
                _fig_view(_hl, kid.owner_id, cfg)
            except Exception:                                # noqa: BLE001
                _swallow()
        out['main']['ai_img'] = out['main']['fig'].get('img') or ''
        out['main']['look_art'] = False
        _t = LQP2.art_tier(main.level or 1, main.evolved)
        _nx = LQP2.art_next(main.level or 1, main.evolved)
        _f3 = LQP2.forms3d(main.species, bool(main.evolved))
        _fk = 0
        for _f in _f3:
            _f['url'] = _fig_url(LQFIG.look_key(_f['look']))
            if not _f['url'] and out['main']['fig'].get('img') and _fk < 1 and _f['tier'] <= _t + 1 and cfg.get('ai_look', True):
                _fig_want(_f['look'], kid.owner_id, (), 4)          # 长大预告：先画到「下一个形态」，每次最多排一张
                _fk += 1
        out['main'].update({'forms': _f3, 'art_tier': _t, 'art_tier_name': LQP2.ART_TIER_NAMES[_t - 1], 'art': '',
                            'art_next': ({'tier': _nx[0], 'level': _nx[1], 'name': LQP2.ART_TIER_NAMES[_nx[0] - 1], 'url': _f3[_nx[0] - 1]['url'],
                                          'look': _f3[_nx[0] - 1]['look']} if _nx else None)})
        out['main']['form'] = _t
        out['main']['snap_key'] = _pet3d_key(_lk)
    out['ai'] = {'chat': bool(cfg.get('ai_chat', True)), 'moments': bool(cfg.get('moments', True))}
    out['grow'] = _pet_grow_card(kid, main, srcs) if main is not None else {}   # 还需要做什么、怎么养大（孩子端「接下来」卡片）
    try:                                                         # ★ 2026-11-10 权限 / 奖罚
        _rs = _pet_rule_state(kid, cfg)
        out['rules'] = {'closed': sorted(_rs['closed']), 'why_of': _rs['why_of'], 'why': _rs['why'], 'lift': _rs['lift'],
                        'pc': [dict(PET_PC_APPS)[c] for c in _rs['pc']]}
        if full and main is not None and main.hatched:
            _rw = _pet_rule_reward(kid, cfg)
            if _rw:
                out['reward_msg'] = _rw
    except Exception:                                            # noqa: BLE001
        _swallow()
    out['sounds'] = _pet_sound_view(kid, cfg, main)                 # 三期：孩子自己选的声音（立即生效）
    out['diff_relaxed'] = bool(cfg.get('auto_difficulty', True) and (cfg.get('diff_relaxed') or {}).get(str(kid.id)))
    if full:
        out['pets'] = [_pet_view(p, rest, size=120, anim=False) for p in pets]
        _sl, _kb = {}, 0                                 # v3.110 领养页：AI 公仔基础形象（没画好 = ''，孩子端用程序 3D）
        for _s in LQP2.SPECIES:
            _sl[_s['code']] = _fig_base_url(_s['code'])
            if not _sl[_s['code']] and _kb < 2 and cfg.get('ai_look', True) and (main is None or out['main']['fig'].get('img')):
                _fig_want(LQP2.look3d(_s['code'], 1, True, False, '', {}, 'happy'), kid.owner_id, (), 6, base_only=True)
                _kb += 1
        out['species'] = [{'code': s['code'], 'name': s['name'], 'tier': s['tier'], 'tier_label': LQP2.TIER_LABEL[s['tier']],
                           'owned': any(p.species == s['code'] for p in pets), 'persona': LQAI.PERSONA.get(s['code'], ''), 'ai_img': _sl.get(s['code'], ''), 'sound': s['sound'], 'art': False,
                           'forms': [],
                           'svg': LQP2.pet_svg(s['code'], 'baby', 'happy', {}, size=96, anim=False, shadow=False),
                           'look3d': LQP2.look3d(s['code'], 1, True, False, '', {}, 'happy')} for s in LQP2.SPECIES]
        own = {w.code for w in PetWardrobe.query.filter_by(kid_id=kid.id).all()}
        lv = main.level if main else 1
        out['wardrobe'] = {
            'decos': [dict(d, owned=d['code'] in own, locked=bool(d.get('level')) and lv < d['level'],
                           early=bool(d.get('level')) and lv < d['level'] and lv >= d['level'] - LQP2.EARLY_LEVEL_GAP,
                           early_price=int(math.ceil(d['price'] * LQP2.EARLY_FACTOR)) if d.get('level') else None) for d in LQP2.DECOS],
            'toys': [dict(t, owned=t['code'] in own) for t in LQP2.COLLECT_TOYS],
            'rooms': [dict(r, owned=r['code'] in own or r['price'] == 0) for r in LQP2.ROOMS],
            'slots': [{'key': k, 'label': n, 'level': l} for k, n, l in LQP2.SLOTS]}
        out['tier_wear'] = [LQP2.tier_wear(i) for i in range(1, 9)]      # v3.110 8 个形态的装扮（孩子端拼图鉴 / 领养展示台的长大预告）
        out['room'] = (cfg.get('room') or {}).get(str(kid.id)) or 'room_home'
        wish = WishItem.query.filter_by(kid_id=kid.id, status='active').order_by(WishItem.id).all()
        per = _kid_daily_avg(kid) or 30
        out['wishes'] = [{'id': w.id, 'name': w.name, 'icon': w.icon or '🎁', 'price': w.price, 'locked': int(w.locked_points or 0),
                          'need_confirm': bool(w.need_confirm), 'short': max(0, int(w.price or 0) - int(kid.points or 0)),
                          'days': max(0, int(math.ceil(max(0, int(w.price or 0) - int(kid.points or 0)) / float(per)))),
                          'pct': min(100, int(100.0 * int(kid.points or 0) / max(1, int(w.price or 1))))} for w in wish]
        out['saving'] = {'balance': _saving_bal(kid.id), 'rate': cfg.get('interest_rate', 0.05), 'cap': cfg.get('interest_cap', 50),
                         'lock_days': cfg.get('saving_lock_days', 7)}
        out['vouchers'] = [_vc_view(v) for v in PcTimeVoucher.query.filter(PcTimeVoucher.kid_id == kid.id,
                                                                           PcTimeVoucher.status.in_(('unused', 'in_use', 'paused'))).order_by(PcTimeVoucher.id).all()]
        mon = _pet_today() - timedelta(days=_pet_today().weekday())
        g = PetCoopGoal.query.filter_by(owner_id=kid.owner_id, week=mon.isoformat()).first()
        out['coop'] = {'title': g.title, 'target': g.target, 'progress': g.progress, 'done': g.done} if g and cfg.get('coop', True) else None
        out['praise'] = [{'id': d.id, 'name': d.name, 'icon': d.icon, 'need_confirm': bool(d.need_confirm)}
                         for d in PraiseDef.query.filter_by(owner_id=kid.owner_id, on=True).order_by(PraiseDef.sort, PraiseDef.id).all()]
        out['cheer_voice'] = kid_mode
        # —— 二期 ——
        _fa, _fu = _pet_festivals(kid.owner_id, kid.id, cfg=cfg)
        for _f in _fa:                                           # 节日任务早就做够了（比如节日开始前已有的打卡）→ 打开就补发
            _t = _f.get('task')
            if _t and main is not None and main.hatched and _t['deco']['code'] not in own and _pet_fest_task_progress(kid, _f) >= _t['n']:
                if _pet_own(kid, _t['deco']['code'], 'deco', 'festival'):
                    own.add(_t['deco']['code'])
                    db.session.commit()
        for _f in _fa:
            if _f.get('room') is not None:
                _f['room'] = dict(_f['room'], img=_pet_fest_art_url(_f['code'], _f['year'], _f.get('seed') or 0))
        out['festival'] = {'active': [{'name': f['name'], 'line': f['line'], 'decos': [d['name'] for d in f['decos']], 'room': f.get('room'),
                                       'task': ({'label': f['task']['label'], 'n': f['task']['n'], 'deco': f['task']['deco']['name'],
                                                 'done': min(f['task']['n'], _pet_fest_task_progress(kid, f)), 'got': f['task']['deco']['code'] in own} if f.get('task') else None)} for f in _fa],
                           'upcoming': [{'name': f['name'], 'days': f['days'] - LQP2.FEST_WINDOW, 'date': f['date'], 'decos': [d['name'] for d in f['decos']]} for f in _fu]}
        out['vacation'] = LQP2.in_vacation(_pet_today(), cfg.get('vacations') or None)
        _have = {b.code: b.created_at for b in PetBadge.query.filter_by(kid_id=kid.id).all()}
        out['badges'] = [{'code': b[0], 'name': b[1], 'icon': b[2], 'have': b[0] in _have,
                          'at': _have[b[0]].strftime('%m-%d') if _have.get(b[0]) else ''} for b in LQP2.BADGES]
        _wk = PetWeekly.query.filter_by(kid_id=kid.id).order_by(PetWeekly.id.desc()).first()
        out['diary'] = {'week': _wk.week, 'text': _wk.diary} if _wk else None
        out['furniture'] = [dict(f, owned=f['code'] in own) for f in LQP2.FURNITURE]
        out['room_items'] = (cfg.get('room_items') or {}).get(str(kid.id)) or {}
        out['room_slots'] = LQP2.ROOM_SLOTS
        out['can_evolve'] = bool(main and main.hatched and not main.evolved and (main.level or 1) >= LQP2.EVO_LEVEL and out['inv'].get('stone'))
        _fest_own = [w.code for w in PetWardrobe.query.filter_by(kid_id=kid.id).all() if (w.code or '').startswith('fs_')]
        out['wardrobe']['decos'] += [dict(LQP2.deco_info(c), owned=True, locked=False, early=False, early_price=None) for c in _fest_own if LQP2.deco_info(c)]
        for _d in out['wardrobe']['decos']:                      # v3.110 3D 试穿：这件挂在哪个部位、什么造型
            _d['l3'], _d['r3'] = LQP2.deco_layer(_d)
        out['siblings'] = [{'id': k.id, 'name': k.name} for k in _pet_kids(kid.owner_id) if k.id != kid.id and _pet_main(k.id) is not None]
        # ★ 2026-11-10 兄弟姐妹的招呼 / 礼物：今天没看过的，打开宠物页就弹出来
        out['greets_in'] = [e.note for e in PetEvent.query.filter(PetEvent.kid_id == kid.id, PetEvent.source == 'pl_in',
                                                                   PetEvent.day == _pet_today().isoformat()).order_by(PetEvent.id).all()][-6:]
        out['book'] = _pet_book(kid, own, pets)                     # 三期：宠物图鉴 + 纪念相框
        _lv = int(main.level or 1) if main else 1
        out['wall'] = {'tpl': LQP2.wall_tpl_ok((cfg.get('wall_tpl') or {}).get(str(kid.id)) or 'room', _lv),
                       'tpls': [{'code': c, 'name': n, 'level': l, 'locked': _lv < l} for c, n, l in LQP2.WALL_TPLS]}
    return out


# ═══════════════ 孩子端鉴权：网页口令（iPad / 电脑锁屏里的受控 Edge）或 电脑设备密钥；家长登录也能代看 ═══════════════
def _pet_kid_ctx(token=None):
    """返回 (kid, dev)；认不出来返回 (None, None)。"""
    d = request.get_json(silent=True) if request.method == 'POST' else None
    d = d or {}
    member = (request.args.get('m') or d.get('m') or request.headers.get('X-Pet-Member') or '').strip()
    token = token or request.args.get('t') or d.get('t') or request.headers.get('X-Pet-Token')
    dev = None
    if token:
        dev = _lq_web_dev(token)
    elif request.headers.get('X-LQ-Device'):
        dev = _lq_device_auth()
    if dev is not None:
        if not member:
            return None, dev
        k = _lq_kid(dev.owner_id, member, create=True)
        db.session.commit()
        return k, dev
    if current_user.is_authenticated and (current_user.has_perm('lqfam.view') or current_user.role == 'admin'):
        kid_id = request.args.get('child', type=int) or d.get('child')
        k = db.session.get(LqKid, int(kid_id)) if kid_id else None
        if k is not None and (k.owner_id == current_user.id or _lq_all()):
            return k, None
    return None, None


def _pet_api_err(msg, code=400):
    return jsonify(ok=False, error=msg), code


@app.route('/family-quiz/kid/<token>')
def lqf_kid(token):
    """孩子端（iPad 网页 / 电脑锁屏里用受控 Edge 打开）：宠物、宠物屋、背包、衣柜、商城、心愿、我的订单、时长券。萌系。"""
    dev = _lq_web_dev(token)
    if dev is None:
        abort(404)
    members = [m.get('name') for m in (_lq_cfg(dev).get('members') or []) if m.get('name')]
    m = (request.args.get('m') or '').strip()
    if m and m not in members:
        m = ''
    return render_template('lqfam/kid.html', token=token, members=members, member=m, pc=bool(request.args.get('pc')),
                           tab=request.args.get('tab') or 'pet', dev_name=dev.name or '')


@app.route('/family-quiz/kid-bye')
def lqf_kid_bye():
    """孩子在受控窗口里点「回到锁屏 / 关掉宠物页」：跳到这个小页（标题「回到锁屏」），电脑端（2.74）看到标题就把窗口关掉、回到原来的界面。"""
    from flask import Response as _Rb
    return _Rb('<!doctype html><html><head><meta charset="utf-8"><title>回到锁屏</title></head>'
               '<body style="margin:0;height:100vh;display:flex;align-items:center;justify-content:center;background:#2B2E5A;color:#fff;'
               'font:24px Microsoft YaHei UI,sans-serif">正在回到锁屏……</body></html>', mimetype='text/html')


@app.route('/family-quiz/pet/state')
def lqf_pet_state():
    kid, _dev = _pet_kid_ctx()
    if kid is None:
        return _pet_api_err('认不出是谁（链接失效或没选孩子）', 403)
    since = request.args.get('since', type=int)
    st = db.session.get(PetStreak, kid.id)
    if since is not None and st is not None and request.args.get('wait') and int(st.ver or 0) == since:
        st = _pet_wait_change(kid.id, since, min(25, max(1, request.args.get('wait', type=int) or 20))) or st   # 实时：有变化马上回（长轮询）
    if since is not None and st is not None and int(st.ver or 0) == since \
            and (st.settled_day or '') >= (_pet_today() - timedelta(days=1)).isoformat():
        return jsonify(ok=True, same=True, ver=since, wp=_pet_wp_sig(kid, since))   # 没变：页面不用重画（每 2 秒问一次，几乎不花资源）
    _shop_seed(kid.owner_id)
    if request.args.get('lite') == '1' and request.headers.get('X-LQ-Device'):
        _o = _pet_state(kid, full=False)
        _o['wp'] = _pet_wp_sig(kid, _o['ver'])
        return jsonify(_o)
    return jsonify(_pet_state(kid, full=request.args.get('lite') != '1'))


# ═══════ 2026-11-10「宠物，游乐场，等加上权限，设置奖罚规则，比如有一天没有完成就关闭某些应用」═══════
#   ① 权限：每个孩子单独开关 —— 宠物 / 游乐场 / 串门 / 商城 / 和宠物聊天（关了孩子端那一块显示「爸爸妈妈关掉了」）；
#   ② 罚：前一天（开放日）没完成打卡 → 今天关掉家长选的功能（游乐场 / 串门 / 商城 / 聊天）和电脑上的应用（视频 / 游戏 / 家长填的程序），
#      直到「今天把打卡补完」或「一整天」（家长选）；请假 / 节假日 / 非开放日不罚；
#   ③ 奖：连续 N 天完成 → 送一份礼物（大餐 / 玩具…，每到 N 的倍数送一次），宠物撒娇谢谢。
PET_FEATURES = [('pet', '宠物'), ('play', '游乐场'), ('visit', '串门 / 送礼物'), ('shop', '商城'), ('chat', '和宠物聊天')]
PET_PC_APPS = [('pc_video', '电脑上的视频（爱奇艺、B 站、抖音…网站和软件）'), ('pc_game', '电脑上的游戏（我的世界、Steam、4399、Roblox…）'), ('pc_custom', '家长填的程序')]
_PET_ACT_FEATURE = {'peek': 'visit', 'visit': 'visit', 'gift': 'visit', 'greet': 'visit', 'game_score': 'play', 'game_board': 'play',
                    'shop_buy': 'shop', 'decor_buy': 'shop', 'wish_redeem': 'shop', 'wish_add': 'shop', 'want': 'shop'}
PET_RULES_DEFAULT = {'penalty_on': False, 'penalty_close': ['play', 'visit', 'pc_game'], 'penalty_until': 'done', 'pc_custom': '',
                     'reward_on': True, 'reward_days': 3, 'reward_items': {'feast': 1, 'toy': 1}}


def _pet_rules(cfg):
    r = dict(PET_RULES_DEFAULT)
    r.update(cfg.get('rules') or {})
    return r


def _pet_rule_state(kid, cfg=None):
    """这个孩子现在哪些功能关着、为什么、电脑上要关哪些应用。→ {closed, why_of, pc, why, lift, perm, penalty}"""
    cfg = cfg or _pet_cfg(kid.owner_id)
    perm = (cfg.get('perm') or {}).get(str(kid.id)) or {}
    closed, why_of = set(), {}
    for f, nm in PET_FEATURES:
        if perm.get(f) is False:
            closed.add(f)
            why_of[f] = '爸爸妈妈把「%s」关掉了' % nm
    if 'pet' in closed:                                       # 宠物都关了，其它跟着关
        for f, _nm in PET_FEATURES:
            closed.add(f)
            why_of.setdefault(f, why_of['pet'])
    rules = _pet_rules(cfg)
    pen = None
    if rules.get('penalty_on'):
        today = _pet_today()
        y = today - timedelta(days=1)
        try:
            y_open = _pet_day_kind(kid, y)[0]
        except Exception:                                    # noqa: BLE001
            y_open = False
        if y_open and not _pet_is_valid_day(kid.id, y.isoformat(), cfg):
            lifted = rules.get('penalty_until') == 'done' and _pet_is_valid_day(kid.id, today.isoformat(), cfg)
            if not lifted:
                pen = {'day': y.isoformat(), 'close': [c for c in rules.get('penalty_close') or [] if c in dict(PET_FEATURES + PET_PC_APPS)],
                       'lift': '今天把打卡完成就恢复' if rules.get('penalty_until') == 'done' else '明天恢复'}
                for f in pen['close']:
                    if f in dict(PET_FEATURES):
                        closed.add(f)
                        why_of.setdefault(f, '昨天（%s）的打卡没完成，「%s」今天先关着；%s' % (y.strftime('%m-%d'), dict(PET_FEATURES)[f], pen['lift']))
    pc = [c for c in (pen or {}).get('close', []) if c.startswith('pc_')]
    return {'closed': closed, 'why_of': why_of, 'pc': pc, 'pc_custom': [x.strip().lower() for x in re.split(r'[,，\s]+', rules.get('pc_custom') or '') if x.strip()],
            'penalty': pen, 'perm': perm, 'why': ('昨天（%s）的打卡没完成' % pen['day'][5:]) if pen else '', 'lift': (pen or {}).get('lift', '')}


def _pet_rule_reward(kid, cfg=None):
    """连续 N 天完成 → 送礼物（每到 N 的倍数送一次，同一次连续只送一回）。返回说明文字或 ''。"""
    cfg = cfg or _pet_cfg(kid.owner_id)
    rules = _pet_rules(cfg)
    n = int(rules.get('reward_days') or 0)
    if not rules.get('reward_on') or n < 2:
        return ''
    st = _pet_streak(kid)
    cur = int(st.current or 0)
    if cur < n or cur % n:
        return ''
    key = 'lqpet_rw:%d' % kid.id
    if get_setting(key, '') == '%s:%d' % ((_pet_today() - timedelta(days=cur)).isoformat(), cur):
        return ''
    items = {k: int(v) for k, v in (rules.get('reward_items') or {}).items() if k in LQP2.ITEMS and int(v or 0) > 0}
    if not items:
        return ''
    for k, v in items.items():
        _pet_inv_add(kid, k, v)
    set_setting(key, '%s:%d' % ((_pet_today() - timedelta(days=cur)).isoformat(), cur))
    db.session.add(PetEvent(owner_id=kid.owner_id, kid_id=kid.id, status='play', source='pl_reward', source_id='rw:%d:%d:%s' % (kid.id, cur, _pet_today()),
                            day=_pet_today().isoformat(), items_json=json.dumps(items), note='连续 %d 天完成打卡的奖励' % cur))
    _pet_bump(kid.id)
    db.session.commit()
    return '连续 %d 天完成打卡！奖励：%s' % (cur, '、'.join('%s%s×%d' % (LQP2.ITEMS[k]['icon'], LQP2.ITEMS[k]['name'], v) for k, v in items.items()))


def _pet_penalty_map(owner_id):
    """给电脑端：{孩子名: {'apps': [...], 'custom': [...], 'why': ..., 'lift': ...}}（只放现在在罚的）。60 秒缓存。"""
    ck = 'pen:%d' % int(owner_id or 0)
    hit = _PEN_CACHE.get(ck)
    if hit and time.time() - hit[0] < 60:
        return hit[1]
    out = {}
    try:
        cfg = _pet_cfg(owner_id)
        for k in _pet_kids(owner_id):
            rs = _pet_rule_state(k, cfg)
            if rs['pc']:
                out[k.name] = {'apps': rs['pc'], 'custom': rs['pc_custom'] if 'pc_custom' in rs['pc'] else [], 'why': rs['why'], 'lift': rs['lift']}
    except Exception:                                        # noqa: BLE001
        _swallow()
    _PEN_CACHE[ck] = (time.time(), out)
    return out


_PEN_CACHE = {}

# ═══════ 2026-11-10「宠物需要会说话，会撒娇，卖萌，发脾气，等状态，根据孩子状态来表现」═══════
_EMO_LINES = {
    'angry': ['哼！昨天你都没来打卡，我生气了！💢', '我饿扁啦！再不喂我就不理你了！哼！', '哼哼！说好的打卡呢？我要跺脚了！'],
    'clingy': ['抱抱嘛～你终于来看我啦，好想你呀🥺', '陪我一下嘛～先把今天的打卡做了好不好呀？', '身上痒痒的，帮我洗个澡嘛～🛁', '人家想你了嘛，摸摸头～'],
    'cute': ['今天你好棒！给你比个心 🫶', '嘿嘿，看我可不可爱～✨', '连续打卡好多天啦，我要给你跳个舞！', '你是全世界最好的主人💗'],
    'happy': ['今天任务都完成啦，陪我玩一会儿吧～', '耶！我又长大一点点了！', '和你在一起好开心呀💗'],
    'sad': ['好几天没见到你了……我好孤单💧', '你是不是忘了我呀……呜呜'],
    'sleepy': ['呼…好困呀，明天见～💤', '晚安，明天也要一起加油哦🌙'],
}


def _pet_sleep_times(cfg, kid):
    """(睡觉, 起床) 的分钟数：家长给这个孩子设的，没设用全家的，再没有 21:00 / 07:00。"""
    def hm(v, d):
        try:
            h, m = str(v).split(':')
            return int(h) % 24 * 60 + int(m) % 60
        except (ValueError, AttributeError):
            return d
    sl = (cfg.get('sleep') or {})
    one = sl.get(str(kid.id)) or {}
    return hm(one.get('bed') or sl.get('bed'), 21 * 60), hm(one.get('wake') or sl.get('wake'), 7 * 60)


def _pet_emotion(kid, p, srcs, st, cfg):
    """→ {'kind': angry/clingy/cute/happy/sad/sleepy, 'line', 'why'}：宠物现在的情绪（孩子页一打开就表现出来）。"""
    if not p.hatched:
        return {'kind': 'happy', 'line': '', 'why': ''}
    now = get_local_now()
    today = _pet_today()
    done_today = _pet_is_valid_day(kid.id, today.isoformat(), cfg)
    missed = int(st.missed or 0)
    try:
        y_open = _pet_day_kind(kid, today - timedelta(days=1))[0]
    except Exception:                                        # noqa: BLE001
        y_open = False
    y_done = _pet_is_valid_day(kid.id, (today - timedelta(days=1)).isoformat(), cfg)
    sat, clean, mood = int(p.satiety or 0), int(p.clean or 0), int(p.mood or 0)
    # ★ 2026-11-10「困了 —— 根据家长设置的休息及起床时间」：每个孩子自己的睡觉 / 起床时间（宠物设置里填，默认 21:00 / 07:00）
    bed, wake = _pet_sleep_times(cfg, kid)
    nm = now.hour * 60 + now.minute
    asleep = (bed <= nm or nm < wake) if bed > wake else (bed <= nm < wake)
    soon = 0 < ((bed - nm) % 1440) <= 30
    morning = 0 <= ((nm - wake) % 1440) < 60
    if asleep:
        kind, why = 'sleepy', '睡觉时间'
    elif soon:
        return {'kind': 'sleepy', 'line': '快到睡觉时间（%02d:%02d）啦，收拾一下准备睡觉吧～🌙' % (bed // 60, bed % 60), 'why': '快睡觉了'}
    elif morning and done_today is False and missed < 2 and sat >= 25:
        return {'kind': 'cute', 'line': '早上好呀☀️ 睡得香不香？今天也一起加油哦！', 'why': '刚起床'}
    elif missed >= 2 and not done_today:
        kind, why = 'sad', '好几天没打卡'
    elif sat < 25:
        kind, why = 'angry', '饿了'
    elif y_open and not y_done and not done_today:
        kind, why = 'angry', '昨天没打卡'
    elif not done_today:
        kind, why = 'clingy', '今天还没打卡'
    elif clean < 30:
        kind, why = 'clingy', '要洗澡'
    elif int(st.current or 0) >= 3 or mood >= 80:
        kind, why = 'cute', '连续打卡' if int(st.current or 0) >= 3 else '心情好'
    else:
        kind, why = 'happy', '今天完成了'
    pool = _EMO_LINES[kind]
    if kind == 'angry' and why == '饿了':
        line = pool[1]
    elif kind == 'angry':
        line = pool[0]
    elif kind == 'clingy' and why == '要洗澡':
        line = pool[2]
    elif kind == 'clingy' and missed:
        line = pool[0]
    elif kind == 'clingy':
        line = pool[1]
    else:
        line = pool[(today.toordinal() + kid.id) % len(pool)]
    return {'kind': kind, 'line': (p.name + '：' if False else '') + line, 'why': why}


# ═══════ 2026-11-10 兄弟姐妹一起玩：串门送礼物、打招呼、游乐场小游戏（比一比今天谁最厉害）═══════
#   记录都用 PetEvent，status='play'（不是打卡：连续天数、来源占比、日历都只认 granted，这些不算进去）
_PLAY_GIFTS = ('food', 'feast', 'toy', 'book', 'soap', 'fruit')
_PLAY_GIFT_DAY = 3                                           # 每天最多送 3 次（防把背包全送光）
_PLAY_GAME_DAY = 5                                           # 每天前 5 局给宠物加心情（之后照样能玩，只是不加）
_PLAY_GREETS = ['你好呀！👋', '一起玩吧！🎈', '你的宠物好可爱！💗', '加油加油！💪', '晚安～🌙', '今天打卡了吗？📚', '我想你啦！🤗', '给你比个心 🫶']
_PLAY_GAMES = [{'code': 'race', 'name': '宠物赛跑', 'icon': '🏃', 'tip': '10 秒内狂点按钮，点得越多跑得越远', 'better': 'high', 'unit': '下'},
               {'code': 'memory', 'name': '记忆翻牌', 'icon': '🃏', 'tip': '翻开两张一样的就消掉，越快越好', 'better': 'low', 'unit': '秒'},
               {'code': 'catch', 'name': '接星星', 'icon': '⭐', 'tip': '左右移动宠物接住掉下来的星星，30 秒', 'better': 'high', 'unit': '颗'},
               {'code': 'rps', 'name': '石头剪刀布', 'icon': '✊', 'tip': '和对方的宠物三局两胜', 'better': 'high', 'unit': '胜'}]
_PLAY_GAME_MAP = {g['code']: g for g in _PLAY_GAMES}


def _pet_play_count(kid, kind):
    day = _pet_today().isoformat()
    return PetEvent.query.filter(PetEvent.kid_id == kid.id, PetEvent.source == 'pl_' + kind, PetEvent.day == day).count()


def _pet_play_board(kid):
    """今天游乐场排行：每个游戏，家里每个孩子的最好成绩。"""
    day = _pet_today().isoformat()
    kids = {k.id: k.name for k in _pet_kids(kid.owner_id)}
    best = {}
    for e in PetEvent.query.filter(PetEvent.owner_id == kid.owner_id, PetEvent.source == 'pl_game', PetEvent.day == day).all():
        try:
            g, sc = (e.note or '').split(':', 1)
            sc = float(sc)
        except ValueError:
            continue
        gm = _PLAY_GAME_MAP.get(g)
        if not gm or e.kid_id not in kids:
            continue
        cur = best.setdefault(g, {}).get(e.kid_id)
        if cur is None or (sc > cur if gm['better'] == 'high' else sc < cur):
            best[g][e.kid_id] = sc
    out = {}
    for g, row in best.items():
        rows = sorted(row.items(), key=lambda x: -x[1] if _PLAY_GAME_MAP[g]['better'] == 'high' else x[1])
        out[g] = [{'name': kids[k], 'me': k == kid.id, 'score': (int(v) if float(v).is_integer() else round(v, 1))} for k, v in rows]
    return out


def _pet_play_together(kid, act, d):
    day = _pet_today().isoformat()
    if act == 'game_board':
        return {'board': _pet_play_board(kid), 'games': _PLAY_GAMES}
    if act == 'greet_seen':
        for e in PetEvent.query.filter(PetEvent.kid_id == kid.id, PetEvent.source == 'pl_in', PetEvent.day == day).all():
            e.source = 'pl_read'
        db.session.commit()
        return {}
    if act == 'game_score':
        g = _PLAY_GAME_MAP.get(str(d.get('game') or ''))
        if g is None:
            raise PetErr('没有这个游戏')
        try:
            sc = float(d.get('score'))
        except (TypeError, ValueError):
            raise PetErr('成绩不对')
        sc = max(0.0, min({'race': 200, 'memory': 600, 'catch': 120, 'rps': 3}[g['code']], sc))
        n = _pet_play_count(kid, 'game')
        prev = _pet_play_board(kid).get(g['code']) or []
        my_old = next((r['score'] for r in prev if r['me']), None)
        db.session.add(PetEvent(owner_id=kid.owner_id, status='play', kid_id=kid.id, source='pl_game', source_id='game:%d:%s:%s' % (kid.id, g['code'], time.time()),
                                day=day, items_json='{}', note='%s:%s' % (g['code'], sc)))
        msg = ''
        if n < _PLAY_GAME_DAY:                                 # 玩一局：自己宠物心情 +4；兄弟姐妹的宠物也跟着开心 +2（一起玩）
            mp = _pet_main(kid.id)
            if mp is not None:
                mp.mood = min(100, int(mp.mood or 0) + 4)
            for k in _pet_kids(kid.owner_id):
                if k.id != kid.id:
                    op = _pet_main(k.id)
                    if op is not None:
                        op.mood = min(100, int(op.mood or 0) + 2)
                        _pet_bump(k.id)
            msg = '宠物心情 +4，一起玩的宠物也开心 +2'
        new_best = my_old is None or (sc > my_old if g['better'] == 'high' else sc < my_old)
        _pet_bump(kid.id)
        db.session.commit()
        board = _pet_play_board(kid).get(g['code']) or []
        top = board[0] if board else None
        return {'msg': msg, 'best': new_best, 'board': board, 'first': bool(top and top['me'])}
    other = LqKid.query.filter_by(id=int(d.get('kid_id') or 0), owner_id=kid.owner_id).first()
    if other is None or other.id == kid.id:
        raise PetErr('要选一个兄弟姐妹')
    op = _pet_main(other.id)
    if act == 'gift':
        item = str(d.get('item') or '')
        if item not in _PLAY_GIFTS:
            raise PetErr('这个不能送')
        if _pet_play_count(kid, 'gift') >= _PLAY_GIFT_DAY:
            raise PetErr('今天已经送了 %d 次啦，明天再送' % _PLAY_GIFT_DAY)
        if _pet_inv(kid.id).get(item, 0) < 1:
            raise PetErr('背包里没有%s了' % LQP2.ITEMS[item]['name'])
        if op is None:
            raise PetErr('TA 还没有宠物')
        _pet_inv_add(kid, item, -1)
        _pet_inv_add(other, item, 1)
        it = LQP2.ITEMS[item]
        db.session.add(PetEvent(owner_id=kid.owner_id, status='play', kid_id=kid.id, source='pl_gift', source_id='gift:%d:%s' % (kid.id, time.time()), day=day,
                                items_json=json.dumps({item: -1}), note='送给 %s 一份%s' % (other.name, it['name'])))
        db.session.add(PetEvent(owner_id=kid.owner_id, status='play', kid_id=other.id, source='pl_in', source_id='giftin:%d:%s' % (other.id, time.time()), day=day,
                                items_json=json.dumps({item: 1}), note='%s 送你一份%s %s' % (kid.name, it['name'], it['icon'])))
        mp = _pet_main(kid.id)
        if mp is not None:                                     # 送东西的人也开心
            mp.mood = min(100, int(mp.mood or 0) + 3)
        _pet_bump(other.id)
        _pet_bump(kid.id)
        db.session.commit()
        return {'msg': '送给 %s 一份%s %s，放进 TA 的背包了；你的宠物心情 +3' % (other.name, it['name'], it['icon'])}
    if act == 'greet':
        txt = str(d.get('text') or '')
        if txt not in _PLAY_GREETS:
            raise PetErr('选一句话')
        if _pet_play_count(kid, 'greet') >= 10:
            raise PetErr('今天打招呼够多啦')
        db.session.add(PetEvent(owner_id=kid.owner_id, status='play', kid_id=kid.id, source='pl_greet', source_id='greet:%d:%s' % (kid.id, time.time()), day=day,
                                items_json='{}', note='对 %s 说：%s' % (other.name, txt)))
        db.session.add(PetEvent(owner_id=kid.owner_id, status='play', kid_id=other.id, source='pl_in', source_id='greetin:%d:%s' % (other.id, time.time()), day=day,
                                items_json='{}', note='%s 对你说：%s' % (kid.name, txt)))
        _pet_bump(other.id)
        db.session.commit()
        return {'msg': '已经告诉 %s 啦，TA 打开宠物就能看到' % other.name}
    raise PetErr('不认识的操作')


@app.route('/family-quiz/pet/act', methods=['POST'])
def lqf_pet_act():
    """孩子的全部动作（一个入口，按 act 分）：use / toy / equip / switch / adopt / makeup / room / visit / praise_request /
    shop_buy / decor_buy / want / received / wish_add / wish_remove / wish_lock / wish_redeem / save / withdraw。"""
    kid, dev = _pet_kid_ctx()
    if kid is None:
        return _pet_api_err('认不出是谁（链接失效或没选孩子）', 403)
    d = request.get_json(silent=True) or {}
    act = d.get('act') or ''
    _feat = _PET_ACT_FEATURE.get(act)                         # ★ 2026-11-10 权限 / 奖罚：家长关掉的、罚停的功能，这里挡住
    if _feat:
        _rs = _pet_rule_state(kid)
        if _feat in _rs['closed']:
            return _pet_api_err(_rs['why_of'].get(_feat) or '这个功能现在关着')
    try:
        if act == 'use':
            return jsonify(ok=True, r=_pet_use(kid, str(d.get('item') or '')), state=_pet_state(kid, False))
        if act == 'toy':
            return jsonify(ok=True, r=_pet_play_toy(kid, str(d.get('code') or '')), state=_pet_state(kid, False))
        if act == 'equip':
            return jsonify(ok=True, equip=_pet_equip_set(kid, str(d.get('slot') or ''), str(d.get('code') or '')))
        if act == 'switch':
            _pet_switch(kid, int(d.get('pet_id') or 0))
            return jsonify(ok=True)
        if act == 'adopt':
            p = _pet_adopt(kid, str(d.get('species') or ''), str(d.get('name') or ''), str(d.get('via') or ''))
            return jsonify(ok=True, pet_id=p.id)
        if act == 'rename':
            p = Pet.query.filter_by(id=int(d.get('pet_id') or 0), kid_id=kid.id).first()
            if p is None:
                raise PetErr('没有这只宠物')
            p.name = (str(d.get('name') or '').strip() or p.name)[:12]
            _pet_bump(kid.id)
            db.session.commit()
            return jsonify(ok=True)
        if act == 'makeup':
            return jsonify(ok=True, streak=_pet_makeup(kid))
        if act == 'room':
            code = str(d.get('code') or '')
            r = LQP2.ROOM.get(code)
            if r is None or (r['price'] and PetWardrobe.query.filter_by(kid_id=kid.id, code=code).first() is None):
                raise PetErr('还没有这个房间')
            _pet_cfg_save(kid.owner_id, {'room': {str(kid.id): code}})
            return jsonify(ok=True)
        if act == 'visit':                                       # 串门点赞：每天 1 次，对方宠物心情 +5
            other = LqKid.query.filter_by(id=int(d.get('kid_id') or 0), owner_id=kid.owner_id).first()
            if other is None or other.id == kid.id:
                raise PetErr('串门要去别人家')
            sid = 'visit:%d:%d:%s' % (kid.id, other.id, _pet_today().isoformat())
            if PetEvent.query.filter_by(source_id=sid).first() is not None:
                raise PetErr('今天已经去点过赞啦')
            op = _pet_main(other.id)
            if op is not None:
                op.mood = min(100, int(op.mood or 0) + 5)
            db.session.add(PetEvent(owner_id=kid.owner_id, kid_id=other.id, source='visit', source_id=sid, day=_pet_today().isoformat(),
                                    items_json='{}', note='%s 来串门点了赞' % kid.name))
            _pet_bump(other.id)
            db.session.commit()
            return jsonify(ok=True, msg='送了一颗爱心给 %s 的宠物' % other.name)
        if act == 'praise_request':
            return jsonify(ok=True, r=_praise_give(kid, int(d.get('praise_id') or 0), note=str(d.get('note') or ''), by_kid=True))
        if act == 'shop_buy':
            return jsonify(ok=True, r=_shop_buy(kid, int(d.get('item_id') or 0)))
        if act == 'decor_buy':
            return jsonify(ok=True, r=_shop_buy_decor(kid, str(d.get('code') or ''), bool(d.get('early'))))
        if act == 'want':
            it = ShopItem.query.filter_by(id=int(d.get('item_id') or 0), owner_id=kid.owner_id).first()
            if it is None:
                raise PetErr('没有这个商品')
            it.want_count = int(it.want_count or 0) + 1
            db.session.commit()
            return jsonify(ok=True, msg='好的，爸爸妈妈会看到你还想要「%s」' % it.name)
        if act == 'received':                                    # 心愿订单：孩子点「已收到」完成
            o = ShopOrder.query.filter_by(id=int(d.get('order_id') or 0), kid_id=kid.id).first()
            if o is None or o.status not in ('bought', 'to_buy'):
                raise PetErr('这个订单不能点收到')
            o.status, o.handled_at = 'received', get_local_now()
            _pet_bump(kid.id)
            db.session.commit()
            return jsonify(ok=True)
        if act == 'wish_add':
            w = _wish_add(kid, str(d.get('name') or ''), int(d.get('item_id') or 0) or None)
            return jsonify(ok=True, wish_id=w.id, price=w.price)
        if act == 'wish_remove':
            w = WishItem.query.filter_by(id=int(d.get('wish_id') or 0), kid_id=kid.id, status='active').first()
            if w is None:
                raise PetErr('没有这个心愿')
            w.status, w.locked_points = 'removed', 0
            _pet_bump(kid.id)
            db.session.commit()
            return jsonify(ok=True)
        if act == 'wish_lock':
            w = _wish_lock(kid, int(d.get('wish_id') or 0), int(d.get('amount') or 0))
            return jsonify(ok=True, locked=w.locked_points)
        if act == 'wish_redeem':
            o = _wish_redeem(kid, int(d.get('wish_id') or 0))
            return jsonify(ok=True, order_id=o.id)
        if act == 'save':
            return jsonify(ok=True, balance=_saving_deposit(kid, d.get('amount')))
        if act == 'withdraw':
            return jsonify(ok=True, got=_saving_withdraw(kid))
        if act == 'evolve':                                      # 二期：进化
            d9 = _pet_evolve(kid)
            return jsonify(ok=True, evo=d9, label=LQP2.EVO_DIR.get(d9, d9))
        if act == 'furnish':                                     # 二期：宠物屋摆家具
            return jsonify(ok=True, items=_pet_furnish(kid, str(d.get('slot') or ''), str(d.get('code') or '')))
        # ★ 2026-11-10「两个小孩需要支持互动，串门，一起玩耍，等游戏，增加孩子的玩乐，其余什么好玩的可以一起增加」
        if act in ('gift', 'greet', 'game_score', 'game_board', 'greet_seen'):
            return jsonify(ok=True, **_pet_play_together(kid, act, d))
        if act == 'peek':                                        # 二期：串门 —— 看看兄弟姐妹的宠物（只看，不比较）
            other = LqKid.query.filter_by(id=int(d.get('kid_id') or 0), owner_id=kid.owner_id).first()
            op = _pet_main(other.id) if other else None
            if op is None:
                raise PetErr('TA 还没有宠物')
            _cfg_pk = _pet_cfg(kid.owner_id)
            _pv_pk = _pet_view(op, size=200)
            _fv_pk = _fig_view(_pv_pk['look3d'], kid.owner_id, _cfg_pk, kick=False) if op.hatched and _cfg_pk.get('ai_look', True) else {}
            _fig_pk = (_fv_pk or {}).get('img') or ''
            _me_pk = _pet_main(kid.id)
            _mfig, _mfv = '', {}
            if _me_pk is not None and _me_pk.hatched and _cfg_pk.get('ai_look', True):
                _mfv = _fig_view(_pet_view(_me_pk)['look3d'], kid.owner_id, _cfg_pk, kick=False) or {}
                _mfig = _mfv.get('img') or ''
            return jsonify(ok=True, name=other.name, pet=_pv_pk, fig=_fig_pk or '', figv=_turn_imgs(_fv_pk), room=(_cfg_pk.get('room') or {}).get(str(other.id)) or 'room_home',
                           me={'name': _me_pk.name if _me_pk else '', 'fig': _mfig, 'figv': _turn_imgs(_mfv), 'svg': _pet_view(_me_pk, size=160)['svg'] if _me_pk else ''},
                           inv={k_: n_ for k_, n_ in _pet_inv(kid.id).items() if n_ > 0 and k_ in _PLAY_GIFTS},
                           gifts_left=max(0, _PLAY_GIFT_DAY - _pet_play_count(kid, 'gift')), greets=_PLAY_GREETS, games=_PLAY_GAMES,
                           board=_pet_play_board(kid))
        if act == 'wall_tpl':                                    # 壁纸模板（随等级解锁，孩子自己选；电脑壁纸 3 秒内跟着换）
            tpl = str(d.get('tpl') or 'room')
            p9 = _pet_main(kid.id)
            lv9 = {c: l for c, _n, l in LQP2.WALL_TPLS}
            if tpl not in lv9:
                raise PetErr('没有这个壁纸样式')
            if (p9.level if p9 else 1) < lv9[tpl]:
                raise PetErr('宠物 Lv%d 才能用这个壁纸样式' % lv9[tpl])
            _pet_cfg_save(kid.owner_id, {'wall_tpl': {str(kid.id): tpl}})
            return jsonify(ok=True, tpl=tpl)
        if act == 'sound':                                       # 三期：孩子选声音（叫声风格 / 音色 / 音效包 / 升级音 / 音量）
            return jsonify(ok=True, sounds=_pet_sound_set(kid, d.get('set') or {}))
        if act == 'voice':                                       # 幼儿模式：宠物每天最多说 5 句（超了只显示文字）
            st = _pet_streak(kid)
            today = _pet_today().isoformat()
            dd, _s, nn = (st.voice_n or '').partition(':')
            n = int(nn) if dd == today and nn.isdigit() else 0
            if n >= 5:
                return jsonify(ok=True, speak=False)
            st.voice_n = '%s:%d' % (today, n + 1)
            db.session.commit()
            return jsonify(ok=True, speak=True)
    except PetErr as e:
        db.session.rollback()
        return _pet_api_err(str(e))
    return _pet_api_err('不认识的操作')


@app.route('/family-quiz/shop/items')
def lqf_shop_items():
    kid, _dev = _pet_kid_ctx()
    if kid is None:
        return _pet_api_err('认不出是谁', 403)
    _shop_seed(kid.owner_id)
    cat = request.args.get('category') or ''
    q = ShopItem.query.filter_by(owner_id=kid.owner_id, on_sale=True)
    if cat:
        q = q.filter_by(category=cat)
    now = get_local_now()
    items = [_shop_item_view(it, kid, now) for it in q.order_by(ShopItem.sort, ShopItem.id).all()]
    items.sort(key=lambda v: (v['stock'] is not None and v['stock'] <= 0, 0))   # 已兑完排到末尾
    cats = [(k, LQP2.CATEGORY_LABEL[k]) for k in ('stationery', 'snack', 'privilege', 'book', 'toy', 'gift', 'pc_time')
            if ShopItem.query.filter_by(owner_id=kid.owner_id, on_sale=True, category=k).first() is not None]
    return jsonify(ok=True, items=items, cats=cats + [('pet_decor', '宠物装扮')], avail=_kid_avail(kid), points=int(kid.points or 0))


@app.route('/family-quiz/shop/orders')
def lqf_shop_orders():
    kid, _dev = _pet_kid_ctx()
    if kid is None:
        return _pet_api_err('认不出是谁', 403)
    st_lab = {'pending': '待发放', 'delivered': '已兑换', 'rejected': '已撤销', 'to_buy': '待购买', 'bought': '已购买', 'received': '已收到',
              'cancelled': '已撤销', 'done': '已到账', 'revoked': '已撤销'}
    rows = ShopOrder.query.filter_by(kid_id=kid.id).order_by(ShopOrder.id.desc()).limit(80).all()
    return jsonify(ok=True, orders=[{'id': o.id, 'name': o.name, 'cat': LQP2.CATEGORY_LABEL.get(o.category, '心愿' if o.category == 'wish' else '宠物' if o.category == 'pet' else o.category),
                                     'points': o.points, 'status': o.status, 'status_label': st_lab.get(o.status, o.status),
                                     'at': o.created_at.strftime('%m-%d %H:%M') if o.created_at else '', 'can_receive': o.status == 'bought'} for o in rows])


@app.route('/family-quiz/shop/img/<int:iid>')
def lqf_shop_img(iid):
    """商品图：家长上传的实物照片；没有就用内置统一风格插图（SVG）。孩子端免登录可看（只是商品图）。"""
    it = db.session.get(ShopItem, iid) or abort(404)
    if it.image:
        p = os.path.join(LQF_MEDIA, os.path.basename(it.image))
        if os.path.isfile(p):
            return send_file(p, max_age=86400)
    from flask import Response as _R
    return _R(LQP2.item_svg(it.name, it.icon, it.category), mimetype='image/svg+xml', headers={'Cache-Control': 'public, max-age=86400'})


@app.route('/family-quiz/shop/draftimg/<int:did>')
@login_required
def lqf_draft_img(did):
    _lqf_guard('view')
    dr = db.session.get(ShopItemDraft, did) or abort(404)
    if dr.owner_id != current_user.id and not _lq_all():
        abort(404)
    if dr.image:
        p = os.path.join(LQF_MEDIA, os.path.basename(dr.image))
        if os.path.isfile(p):
            return send_file(p, max_age=600)
    from flask import Response as _R
    return _R(LQP2.item_svg(dr.name, dr.icon, dr.category), mimetype='image/svg+xml')


# —— 电脑时长券：LockQuiz 客户端（设备密钥）——
@app.route('/family-quiz/voucher/<act>', methods=['POST'])
def lqf_voucher(act):
    kid, dev = _pet_kid_ctx()
    if kid is None:
        return _pet_api_err('认不出是谁', 403)
    d = request.get_json(silent=True) or {}
    try:
        if act == 'start':
            return jsonify(ok=True, **_vc_start(kid, int(d.get('voucher_id') or 0), dev.id if dev else None))
        if act in ('heartbeat', 'finish'):
            return jsonify(ok=True, **_vc_heartbeat(kid, int(d.get('voucher_id') or 0), d.get('used'), dev.id if dev else None,
                                                     final=act == 'finish', why=str(d.get('why') or '')))
        if act == 'list':
            return jsonify(ok=True, vouchers=[_vc_view(v) for v in PcTimeVoucher.query.filter(
                PcTimeVoucher.kid_id == kid.id, PcTimeVoucher.status.in_(('unused', 'paused', 'in_use'))).order_by(PcTimeVoucher.id).all()],
                banned=_pet_banned(kid))
    except PetErr as e:
        db.session.rollback()
        return _pet_api_err(str(e))
    return _pet_api_err('不认识的操作')


@app.route('/family-quiz/pet/wallpaper')
def lqf_wallpaper():
    """电脑壁纸 / 锁屏背景：按宠物图层合成 PNG（宠物在右、左边留给桌面图标）。LockQuiz 下载后设成壁纸；iPad 网页「保存为壁纸」。"""
    kid, _dev = _pet_kid_ctx()
    if kid is None:
        abort(403)
    p = _pet_main(kid.id)
    if p is None:
        abort(404)
    st = _pet_streak(kid)
    cfg = _pet_cfg(kid.owner_id)
    today = _pet_today().isoformat()
    srcs = _pet_day_sources(kid.id, today)
    tasks = _pet_tasks_today(kid, srcs)
    w = WishItem.query.filter_by(kid_id=kid.id, status='active').order_by(WishItem.id).first()
    stage = LQP2.stage_of(p.level or 1, p.hatched, p.evolved)
    rest = _pet_rest_now(kid.owner_id, kid.name)
    pet = {'species': p.species, 'stage': stage, 'expr': LQP2.expression({k: getattr(p, k) for k, _n in LQP2.STATS} | {'state': p.state}, rest),
           'equip': _pet_equip(p), 'state': p.state, 'lvskin': LQP2.level_skin(p.level or 1), 'evo': p.evo_dir, 'name': p.name, 'level': p.level}
    info = {'streak': int(st.current or 0), 'tasks_done': sum(1 for t in tasks if t['done']), 'tasks_total': len(tasks),
            'wish': {'name': w.name, 'have': int(kid.points or 0), 'target': w.price} if w else None,
            'line': _pet_line(kid, p, srcs, cfg, False), 'room': (cfg.get('room') or {}).get(str(kid.id)) or 'room_home',
            'state_label': '' if (p.state or 'normal') == 'normal' else LQP2.STATE_LABEL.get(p.state), 'kid_mode': _pet_kid_mode(kid.owner_id, kid, cfg),
            'tasks': [(t['label'], bool(t['done'])) for t in tasks]}
    tpl = LQP2.wall_tpl_ok(request.args.get('tpl') or (cfg.get('wall_tpl') or {}).get(str(kid.id)) or 'room', p.level or 1)
    if tpl == 'badge':
        _hb = {b.code for b in PetBadge.query.filter_by(kid_id=kid.id).all()}
        info['badges'] = [(b[1], b[0] in _hb) for b in LQP2.BADGES]
    _fa, _fu = _pet_festivals(kid.owner_id, kid.id, cfg=cfg)
    if _fa and request.args.get('fest') != '0':
        info['fest'] = dict(_fa[0]['room'])                   # 节日期间壁纸自动换成节日版，过完节自动换回
        _st9 = _pet_fest_art_state().get(_pet_fest_art_key(_fa[0]['code'], _fa[0]['year'], _fa[0].get('seed') or 0)) or {}
        if _st9.get('status') == 'ok' and _st9.get('file') and os.path.exists(os.path.join(PET_FEST_DIR, _st9['file'])):
            info['fest']['img_path'] = os.path.join(PET_FEST_DIR, _st9['file'])
    img = LQP2.wallpaper_png(request.args.get('w', type=int) or 1920, request.args.get('h', type=int) or 1080, pet, info, tpl)
    buf = io.BytesIO()
    img.save(buf, 'PNG', optimize=True)
    buf.seek(0)
    return send_file(buf, mimetype='image/png', download_name='pet-wallpaper.png', max_age=0)


@app.route('/family-quiz/pet/preview')
def lqf_pet_preview():
    """衣柜 / 商城里每件装扮都穿在自己的主宠身上预览（SVG，不带动画）。"""
    kid, _dev = _pet_kid_ctx()
    if kid is None:
        abort(403)
    p = _pet_main(kid.id)
    code = request.args.get('code') or ''
    d = LQP2.deco_info(code)
    sp, lv, eq, evo, hatched = (p.species, p.level or 1, _pet_equip(p), p.evo_dir, p.hatched) if p else ('orange', 1, {}, '', True)
    if d:
        eq = dict(eq, **{d['slot']: code})
    stage = LQP2.stage_of(max(lv, d.get('level') or 0) if d else lv, True, False)
    from flask import Response as _R
    return _R(LQP2.pet_svg(sp, stage, 'happy', eq, 'normal', LQP2.level_skin(lv), evo or '', size=160, anim=False),
              mimetype='image/svg+xml', headers={'Cache-Control': 'private, max-age=300'})


_PET_ANIM_CACHE = {}


def _pet_cutout(im):
    """★ 2026-11-09 现场「背景是黑的，需要跟宠物实际背景一致」：AI 公仔图 / 3D 照片是整张图带底色（黑底），
    从四周往里按底色灌水（每个边缘点各按自己的颜色比，渐变底也行），灌到的就是背景 → 透明，边缘羽化一下不留黑边。
    返回 (RGBA, 是否抠成功)；本来就透明的直接用；四周不是一片底色（整张场景画）就不抠。"""
    from PIL import Image as _Ia, ImageDraw as _Da, ImageChops as _Ch, ImageFilter as _Fi
    im = im.convert('RGBA')
    w, h = im.size
    a = im.getchannel('A')
    corners = [a.getpixel((0, 0)), a.getpixel((w - 1, 0)), a.getpixel((0, h - 1)), a.getpixel((w - 1, h - 1))]
    if max(corners) < 40:
        return _pet_square(im), True
    rgb = im.convert('RGB')
    fl = rgb.copy()
    mark = (255, 0, 254)
    step = max(4, min(w, h) // 40)
    pts = [(x, 0) for x in range(0, w, step)] + [(x, h - 1) for x in range(0, w, step)] + \
          [(0, y) for y in range(0, h, step)] + [(w - 1, y) for y in range(0, h, step)]
    for pt in pts:
        if fl.getpixel(pt) != mark:
            _Da.floodfill(fl, pt, mark, thresh=54)
    bgm = _Ch.difference(rgb, fl).convert('L').point(lambda v: 255 if v else 0)
    border = sum(1 for pt in pts if bgm.getpixel(pt)) / max(1, len(pts))
    fg_frac = 1 - sum(bgm.histogram()[255:]) / float(w * h)
    if border < 0.85 or not 0.06 < fg_frac < 0.92:
        return im, False
    fg = _Ch.invert(bgm).filter(_Fi.MinFilter(5 if w >= 300 else 3)).filter(_Fi.GaussianBlur(max(0.8, w / 260.0)))
    im.putalpha(_Ch.multiply(a, fg))
    return _pet_square(im), True


def _pet_square(im):
    """裁到宠物本身再放回正方形（底边对齐）：四周不留大片空白，几只宠物大小统一。"""
    from PIL import Image as _Ia
    bb = im.getchannel('A').point(lambda v: 255 if v > 24 else 0).getbbox()
    if not bb:
        return im
    im = im.crop(bb)
    side = max(im.size)
    sq = _Ia.new('RGBA', (side, side), (0, 0, 0, 0))
    sq.paste(im, ((side - im.size[0]) // 2, side - im.size[1]))
    return sq


def _pet_anim_strip(im, sz, bg, n, egg, shadow=True, cycle=0):
    """★ 2026-11-09 现场「宠物移动很卡顿」：电脑上逐像素挪图只能整像素跳，3 像素浮动看着一顿一顿。
    改成服务器一次画好 n 帧（3 倍大画再缩小 = 亚像素平滑）：上下浮动 + 呼吸（身体微微伸缩）+ 影子跟着变；蛋左右晃。
    横排一条 PNG（每帧正方形，底色就是卡片颜色，电脑不用处理透明），电脑按时间切帧播放。"""
    from PIL import Image as _Ia, ImageDraw as _Da, ImageFilter as _Fi
    F = int(sz * 1.15)
    K = 3
    ps = int(sz * 0.9)                                  # 宠物占 9 成，上面留出浮起来的空间，耳朵不会被切
    # ★ 2026-11-10「宠物在任何页面都要自己转动，跟电脑端一样」：im 也可以是每一帧一张（转身那一圈：侧身 / 背面 / 另一侧 / 正面）
    _ims = im if isinstance(im, list) else [im] * n
    _bigs = {}
    for _x in _ims:
        if id(_x) not in _bigs:
            _bigs[id(_x)] = _x.resize((ps * K, ps * K), _Ia.LANCZOS)
    rgb = tuple(int(bg[i:i + 2], 16) for i in (0, 2, 4))
    shc = tuple(max(0, c - 22) for c in rgb)
    strip = _Ia.new('RGB', (F * n, F), rgb)
    for i in range(n):
        t = 2 * _math.pi * ((i % cycle) / cycle if cycle else i / n)     # cycle：每多少帧一个来回（转身版一条里有三个来回）
        lift = (1 - _math.cos(t)) / 2                       # 0（落地）→ 1（最高）→ 0，循环首尾接得上
        amp = sz * 0.07
        dy = -lift * amp
        sy = 1 + 0.028 * _math.cos(t)                       # 落地时微微压扁、起来时拉长 —— 像在呼吸
        sx = 1 - 0.018 * _math.cos(t)
        ang = 0.0
        if egg:
            ang = 7 * _math.sin(4 * t) * (_math.sin(t) if t < _math.pi else 0)
            dy *= 0.35
        fr = _Ia.new('RGB', (F * K, F * K), rgb)
        d = _Da.Draw(fr)
        sw = (sz * 0.34) * (1 - 0.25 * lift) * K
        gy = (F - sz * 0.07) * K
        if shadow:                                      # 自带影子的画（蛋 / 矢量宠物）不再加一层
            d.ellipse((F * K / 2 - sw, gy - sz * 0.05 * K, F * K / 2 + sw, gy + sz * 0.03 * K), fill=shc)
            fr = fr.filter(_Fi.GaussianBlur(K * 1.5))
        pw, ph = int(ps * K * sx), int(ps * K * sy)
        p = _bigs[id(_ims[i])].resize((pw, ph), _Ia.BILINEAR)
        if ang:
            p = p.rotate(ang, resample=_Ia.BICUBIC, expand=True, center=(pw / 2, ph * 0.9))
        x = int((F * K - p.size[0]) / 2)
        y = int(gy - sz * 0.02 * K - p.size[1] + dy * K)
        fr.paste(p, (x, y), p)
        strip.paste(fr.resize((F, F), _Ia.LANCZOS), (i * F, 0))
    return strip


@app.route('/family-quiz/pet/png')
def lqf_pet_png():
    """单张宠物图（锁屏右下角小窗、弹层用）。"""
    kid, _dev = _pet_kid_ctx()
    if kid is None:
        abort(403)
    p = _pet_main(kid.id)
    if p is None:
        abort(404)
    rest = _pet_rest_now(kid.owner_id, kid.name)
    _sz = max(64, min(512, request.args.get('s', type=int) or 200))
    _bg = (request.args.get('bg') or '').strip().lstrip('#')                 # ★ 2026-11-09 电脑选名字页：要动图（anim=帧数）+ 卡片底色
    _bg = _bg.upper() if re.fullmatch(r'[0-9A-Fa-f]{6}', _bg) else 'FFFFFF'
    _anim_n = max(0, min(60, request.args.get('anim', type=int) or 0))
    _af = os.path.join(PET_ART_DIR, p.species, 'lv%d.webp' % LQP2.art_tier(p.level or 1, p.evolved))
    _lk3 = _pet_view(p, rest)['look3d'] if p.hatched else None
    _p3 = _pet3d_path(_pet3d_key(_lk3)) if _lk3 else ''
    if _p3 and os.path.exists(_p3):
        _af = _p3                                            # v3.110 孩子端传上来的 3D 照片（和孩子在网页上看到的一模一样）
    if _lk3:
        _fv = LQFIG.variant_for(_lk3)
        _fp = _fig_file(LQFIG.look_key(_lk3), _fv) if _fv and os.path.exists(_fig_file(LQFIG.look_key(_lk3), _fv)) else _fig_file(LQFIG.look_key(_lk3))
        if os.path.exists(_fp):
            _af = _p3 = _fp                                  # v3.110 AI 公仔图优先
    if p.hatched and (_af == _p3 or p.species in LQP2.ART_SPECIES) and os.path.exists(_af):
        # v3.96 电脑锁屏右下角 / 选名字页 / 悬浮球也用当前形态插画（圆角卡片，Tk 只认 PNG）
        from PIL import Image as _Ia, ImageDraw as _Da
        if _anim_n:
            try:
                _turn_on = request.args.get('turn') == '1'
                _tf = [_fig_file(LQFIG.look_key(_lk3), v_) for v_ in ('turn', 'back')] if (_turn_on and _lk3 and _af == _p3) else []
                _tf = _tf if _tf and os.path.exists(_tf[0]) else []
                _ck = (_af, os.path.getmtime(_af), _sz, _bg, _anim_n, tuple((f_, os.path.getmtime(f_)) for f_ in _tf if os.path.exists(f_)))
                if _ck not in _PET_ANIM_CACHE and _tf:
                    # ★ 2026-11-10 电脑锁屏也会自己转：两圈原地呼吸 + 一圈蹦着转身（侧身 → 背面 → 另一侧 → 正面），和网页上同一套动作
                    def _cut_of(path_):
                        _s = _Ia.open(path_)
                        _s.thumbnail((max(256, _sz * 3), max(256, _sz * 3)), _Ia.LANCZOS)
                        _c, _o = _pet_cutout(_s)
                        return _c.convert('RGBA')
                    _front = _cut_of(_af)
                    _side = _cut_of(_tf[0])
                    _back = _cut_of(_tf[1]) if os.path.exists(_tf[1]) else _side
                    _side2 = _side.transpose(_Ia.FLIP_LEFT_RIGHT)
                    _seq = [_front] * (2 * _anim_n) + [(_side, _back, _side2, _front)[min(3, int(4 * i_ / _anim_n))] for i_ in range(_anim_n)]
                    if len(_PET_ANIM_CACHE) > 64:
                        _PET_ANIM_CACHE.clear()
                    _PET_ANIM_CACHE[_ck] = _pet_anim_strip(_seq, _sz, _bg, 3 * _anim_n, False, cycle=_anim_n)
                if _ck not in _PET_ANIM_CACHE:
                    _src = _Ia.open(_af)
                    _src.thumbnail((max(256, _sz * 3), max(256, _sz * 3)), _Ia.LANCZOS)
                    _cut, _ok = _pet_cutout(_src)
                    if not _ok:                              # 整张场景画抠不出来：还是圆角卡片，但也照样动
                        _cut = _cut.convert('RGBA')
                        _m0 = _Ia.new('L', _cut.size, 0)
                        _Da.Draw(_m0).rounded_rectangle((0, 0, _cut.size[0] - 1, _cut.size[1] - 1), radius=max(8, _cut.size[0] // 6), fill=255)
                        _cut.putalpha(_m0)
                    if len(_PET_ANIM_CACHE) > 64:
                        _PET_ANIM_CACHE.clear()
                    _PET_ANIM_CACHE[_ck] = _pet_anim_strip(_cut, _sz, _bg, _anim_n, False)
                buf = io.BytesIO()
                _PET_ANIM_CACHE[_ck].save(buf, 'PNG', optimize=True)
                buf.seek(0)
                return send_file(buf, mimetype='image/png', max_age=0)
            except Exception:                                # noqa: BLE001  动图做不出来就退回单张图
                app.logger.exception('pet anim strip')
        im = _Ia.open(_af).convert('RGBA').resize((_sz, _sz), _Ia.LANCZOS)
        mk = _Ia.new('L', (_sz, _sz), 0)
        _Da.Draw(mk).rounded_rectangle((0, 0, _sz - 1, _sz - 1), radius=max(8, _sz // 6), fill=255)
        im.putalpha(mk)
        buf = io.BytesIO()
        im.save(buf, 'PNG')
        buf.seek(0)
        return send_file(buf, mimetype='image/png', max_age=0)
    img = LQP2.pet_png(p.species, LQP2.stage_of(p.level or 1, p.hatched, p.evolved),
                       LQP2.expression({k: getattr(p, k) for k, _n in LQP2.STATS} | {'state': p.state}, rest), _pet_equip(p), p.state,
                       LQP2.level_skin(p.level or 1), p.evo_dir, size=_sz)
    if _anim_n:
        try:
            _cut, _ok = _pet_cutout(img)
            img = _pet_anim_strip(_cut, _sz, _bg, _anim_n, not p.hatched, shadow=False)
            buf = io.BytesIO()
            img.save(buf, 'PNG', optimize=True)
            buf.seek(0)
            return send_file(buf, mimetype='image/png', max_age=0)
        except Exception:                                    # noqa: BLE001
            app.logger.exception('pet anim strip')
    buf = io.BytesIO()
    img.save(buf, 'PNG')
    buf.seek(0)
    return send_file(buf, mimetype='image/png', max_age=0)


def _pet_grow_card(kid, p, srcs):
    """电脑锁屏右下角宠物卡片（2026-10-24 现场「右下角需要显示宠物的形状，然后告知还需要做什么，怎么样才能养大」）。"""
    if p is None:
        return {}
    stage = LQP2.stage_of(p.level or 1, p.hatched, p.evolved)
    lv = int(p.level or 1)
    todo = [t['label'] for t in _pet_tasks_today(kid, srcs) if not t['done'] and t['key'] != 'praise']
    if not p.hatched:
        tip = '打一次卡（答题、运动、英语、看课都行）蛋就孵化出来'
    elif (p.state or 'normal') in ('hungry', 'sick'):
        tip = '它%s了：先打卡拿粮食喂它，恢复了才会继续长大' % LQP2.STATE_LABEL.get(p.state, '')
    elif p.species in LQP2.ART_SPECIES and LQP2.art_next(lv, p.evolved):           # v3.96 有 8 级形态：说下一个形态
        _nx = LQP2.art_next(lv, p.evolved)
        tip = '再升 %d 级变成「%s」形态（第 %d / 8 个样子）：每次打卡都得经验，喂食、洗澡、玩耍让它健康' % (_nx[1] - lv, LQP2.ART_TIER_NAMES[_nx[0] - 1], _nx[0])
    else:
        nxt = next(((s, lvl) for s, lvl in (('teen', LQP2.STAGE_START['teen']), ('adult', LQP2.STAGE_START['adult']), ('evolved', LQP2.EVO_LEVEL)) if lvl > lv), None)
        if nxt:
            tip = '再升 %d 级变成%s：每次打卡都得经验，喂食、洗澡、玩耍让它健康' % (nxt[1] - lv, LQP2.STAGE_LABEL[nxt[0]]) + ('（进化要进化石，单元测 90 分以上送）' if nxt[0] == 'evolved' else '')
        else:
            tip = '已经长到最大啦，继续打卡解锁更多装扮和徽章'
    return {'pet_name': p.name or LQP2.species(p.species)['name'], 'stage_label': LQP2.STAGE_LABEL[stage], 'hatched': bool(p.hatched),
            'exp': int(p.exp or 0), 'exp_need': LQP2.exp_need(lv), 'todo': todo, 'grow_tip': tip}


def _pet_device_view(dev):
    """电脑同步 / 心跳带回去的宠物信息：每个孩子的状态一句话、能不能用时长券、电脑是不是停用、壁纸版本。"""
    from urllib.parse import quote as _qp
    out = {}
    if not _license_ok('lockquiz.view'):
        return out
    cfg = _pet_cfg(dev.owner_id)
    for m in (_lq_cfg(dev).get('members') or []):
        name = m.get('name')
        kid = _lq_kid(dev.owner_id, name, create=False) if name else None
        if kid is None:
            continue
        try:
            _pet_settle_kid(kid, cfg)
        except Exception:                                    # noqa: BLE001
            db.session.rollback()
        st = db.session.get(PetStreak, kid.id)
        p = _pet_main(kid.id)
        srcs = _pet_day_sources(kid.id, _pet_today().isoformat())
        vcs = PcTimeVoucher.query.filter(PcTimeVoucher.kid_id == kid.id, PcTimeVoucher.status.in_(('unused', 'paused', 'in_use'))).count()
        out[name] = {'ver': int(st.ver or 0) if st else 0, 'line': _pet_line(kid, p, srcs, cfg, False), 'has_pet': p is not None,
                     'level': p.level if p else 0, 'state': p.state if p else '', 'expr': LQP2.expression(
                         {k: getattr(p, k) for k, _n in LQP2.STATS} | {'state': p.state}) if p else '',
                     'streak': int(st.current or 0) if st else 0, 'banned': bool(st and int(st.ban_left or 0) > 0),
                     'ban_left': int(st.ban_left or 0) if st else 0, 'vouchers': vcs, 'enabled': _pet_enabled(dev.owner_id, kid.id, cfg),
                     'url': '%s%s?m=%s&pc=1' % (_lq_public_base(), url_for('lqf_kid', token=dev.web_token), _qp(name)) if dev.web_token else ''}
        out[name].update(_pet_grow_card(kid, p, srcs))             # 2.68 锁屏右下角：还需要做什么、怎么养大
    out['_cfg'] = {'wallpaper': bool(cfg.get('wallpaper', True)), 'sound': bool(cfg.get('sound', True)), 'ver': int(cfg.get('_ver') or 0),
                   'pet_ball': bool(cfg.get('pet_ball', True)),
                   'supply': (cfg.get('supply') or LQP2.SUPPLY_DEFAULT).get('quiz')}
    return out


# —— 宠物墙（客厅电视 / 闲置 iPad，绑定码登录，只看不操作）——
@app.route('/family-quiz/wall')
def lqf_wall_page():
    return render_template('lqfam/wall.html')


@app.route('/family-quiz/pet/wall', methods=['GET', 'POST'])
def lqf_wall():
    """GET ?k=口令 → 两只主宠、状态、今日打卡、连续天数、好表现滚动、合作目标（无排名、无积分对比）；POST {code} 用绑定码换口令。"""
    if request.method == 'POST':
        code = re.sub(r'\D', '', str((request.get_json(silent=True) or {}).get('code') or ''))[:8]
        w = WallDevice.query.filter_by(bind_code=code).first() if len(code) >= 6 else None
        if w is None:
            return _pet_api_err('绑定码不对：家长在「家庭打卡 → 宠物 → 宠物墙」里生成')
        import secrets as _sw
        w.token = _sw.token_urlsafe(24)
        w.bind_code = None                                    # 绑定码用一次就作废
        db.session.commit()
        return jsonify(ok=True, k=w.token)
    w = WallDevice.query.filter_by(token=request.args.get('k') or '-').first() if request.args.get('k') else None
    if w is None or not _license_ok('lockquiz.view'):
        return _pet_api_err('这台屏幕还没绑定（或已被家长解绑）', 403)
    w.last_seen = get_local_now()
    db.session.commit()
    kids = []
    for kid in _pet_kids(w.owner_id):
        p = _pet_main(kid.id)
        if p is None:
            continue
        st = _pet_streak(kid)
        srcs = _pet_day_sources(kid.id, _pet_today().isoformat())
        tasks = _pet_tasks_today(kid, srcs)
        rest = _pet_rest_now(w.owner_id, kid.name)
        _pvw = _pet_view(p, rest, size=260)
        _fvw = {}
        if p.hatched and _pet_cfg(w.owner_id).get('ai_look', True):          # ★ 2026-11-10 宠物墙也用 AI 公仔图，并且会自己转
            try:
                _fvw = _fig_view(_pvw['look3d'], w.owner_id, _pet_cfg(w.owner_id), kick=False) or {}
            except Exception:                                # noqa: BLE001
                _fvw = {}
        kids.append({'name': kid.name, 'pet': _pvw, 'fig': _fvw.get('img') or '', 'figv': _turn_imgs(_fvw), 'streak': int(st.current or 0),
                     'tasks_done': sum(1 for t in tasks if t['done']), 'tasks_total': len(tasks), 'line': _pet_line(kid, p, srcs, _pet_cfg(w.owner_id), False)})
    db.session.commit()
    praise = PraiseLog.query.filter(PraiseLog.owner_id == w.owner_id, PraiseLog.status == 'approved').order_by(PraiseLog.id.desc()).limit(12).all()
    names = {k.id: k.name for k in _pet_kids(w.owner_id)}
    mon = _pet_today() - timedelta(days=_pet_today().weekday())
    g = PetCoopGoal.query.filter_by(owner_id=w.owner_id, week=mon.isoformat()).first()
    st_v = sum(int((db.session.get(PetStreak, k.id) or PetStreak(ver=0)).ver or 0) for k in _pet_kids(w.owner_id))
    return jsonify(ok=True, kids=kids, ver=st_v, dark=get_local_now().strftime('%H:%M') >= '22:00' or get_local_now().strftime('%H:%M') < '06:30',
                   praise=['%s：%s%s' % (names.get(x.kid_id, ''), x.name, ('（%s）' % x.note) if x.note else '') for x in praise],
                   coop={'title': g.title, 'target': g.target, 'progress': g.progress, 'done': g.done} if g else None)


# ═══════════════ 好表现 ═══════════════
def _praise_give(kid, pid, note='', by_kid=False, by_id=None):
    """家长一键点评 / 孩子申请（默认自动发放，24 小时内家长可撤销；同一项被撤销 2 次后改为要家长确认）。每项每天 1 次，经验每天合计 ≤60。"""
    d = PraiseDef.query.filter_by(id=pid, owner_id=kid.owner_id).first()
    if d is None or not d.on:
        raise PetErr('没有这个好表现项')
    today = _pet_today().isoformat()
    if PraiseLog.query.filter(PraiseLog.kid_id == kid.id, PraiseLog.praise_id == d.id, PraiseLog.day == today,
                              PraiseLog.status.in_(('approved', 'requested'))).first() is not None:
        raise PetErr('「%s」今天已经记过了（每项每天 1 次）' % d.name)
    lg = PraiseLog(owner_id=kid.owner_id, kid_id=kid.id, praise_id=d.id, name=d.name, note=(note or '')[:100], by_kid=by_kid, by_id=by_id, day=today,
                   status='requested' if (by_kid and d.need_confirm) else 'approved')
    db.session.add(lg)
    db.session.flush()
    if lg.status == 'requested':
        db.session.commit()
        _pet_remind(kid.owner_id, '⭐ %s 说「%s」，等你确认' % (kid.name, d.name), '在「家庭打卡 → 宠物 → 好表现」里确认或不同意。')
        db.session.commit()
        return {'status': 'requested', 'msg': '已经告诉爸爸妈妈啦，等他们确认'}
    try:
        items = json.loads(d.items_json or '{}') or {}
    except ValueError:
        items = {}
    db.session.commit()
    r = pet_award(kid.owner_id, kid.name, 'praise', 'praise:%d' % lg.id, meta={'items': items, 'exp': d.exp, 'name': d.name}, kid=kid)
    ev = PetEvent.query.filter_by(source_id='praise:%d' % lg.id).first()
    lg = db.session.get(PraiseLog, lg.id)
    lg.event_id = ev.id if ev else None
    if by_kid:
        _pet_remind(kid.owner_id, '⭐ %s：%s（孩子自己申请，已自动发放）' % (kid.name, d.name), '24 小时内可在「家庭打卡 → 宠物 → 好表现」撤销。')
    db.session.commit()
    return {'status': 'approved', 'thanks': LQP2.PRAISE_THANKS.get(d.code, '谢谢你！'), 'award': r}


def _praise_revoke(lg, by_id):
    """撤销点评：积分和物资自动收回（背包里不够就收到 0）；同一项被撤销 2 次 → 改为要家长确认。"""
    if lg.status not in ('approved', 'requested'):
        return False
    kid = db.session.get(LqKid, lg.kid_id)
    if lg.status == 'approved' and lg.event_id:
        ev = db.session.get(PetEvent, lg.event_id)
        if ev is not None and ev.status == 'granted':
            ev.status = 'revoked'
            try:
                for k, n in (json.loads(ev.items_json or '{}') or {}).items():
                    _pet_inv_add(kid, k, -int(n))
            except ValueError:
                pass
            p = _pet_main(kid.id)
            if p is not None and ev.exp:
                if p.exp >= ev.exp:
                    p.exp -= ev.exp
                else:
                    p.exp = 0
        d = db.session.get(PraiseDef, lg.praise_id)
        if d is not None and lg.by_kid:
            d.revoked_n = int(d.revoked_n or 0) + 1
            if d.revoked_n >= 2:
                d.need_confirm = True
    lg.status = 'revoked' if lg.status == 'approved' else 'rejected'
    lg.by_id = by_id
    _pet_bump(lg.kid_id)
    return True


# ═══════════════ 日汇总（报表 / 日报 / 周报共用）═══════════════
_PET_OUT_KIND = {'pet_decor': '宠物装扮', 'stationery': '学习用品', 'book': '学习用品', 'snack': '零食', 'privilege': '家庭特权',
                 'wish': '心愿', 'pc_time': '时长券', 'pet': '宠物', 'toy': '玩具', 'gift': '礼物'}


def _pet_daily_stat(kid, ds):
    """生成 / 刷新某个孩子某一天的日汇总（幂等）。打卡、兑换、喂食后顺手刷新当天的；00:05 结算时补齐前一天。"""
    row = PetDailyStat.query.filter_by(kid_id=kid.id, day=ds).first()
    if row is None:
        row = PetDailyStat(owner_id=kid.owner_id, kid_id=kid.id, day=ds)
        db.session.add(row)
    d0 = datetime.strptime(ds, '%Y-%m-%d')
    d1 = d0 + timedelta(days=1)
    srcs = _pet_day_sources(kid.id, ds)
    row.checkin_json = json.dumps(srcs, ensure_ascii=False)
    row.valid_day = _pet_is_valid_day(kid.id, ds, _pet_cfg(kid.owner_id))
    row.leave_day = PetCalendar.query.filter(PetCalendar.owner_id == kid.owner_id, PetCalendar.day == ds, PetCalendar.kid_id.in_((0, kid.id))).first() is not None
    logs = LqPointLog.query.filter(LqPointLog.kid_id == kid.id, LqPointLog.created_at >= d0, LqPointLog.created_at < d1).all()
    row.points_in = sum(int(l.delta or 0) for l in logs if (l.delta or 0) > 0 and l.kind not in ('shop_refund', 'refund', 'saving_out'))
    outs = {}
    for o in ShopOrder.query.filter(ShopOrder.kid_id == kid.id, ShopOrder.created_at >= d0, ShopOrder.created_at < d1,
                                    ShopOrder.status.notin_(('rejected', 'cancelled', 'revoked'))).all():
        k = _PET_OUT_KIND.get(o.category, '其他')
        outs[k] = outs.get(k, 0) + int(o.points or 0)
    row.points_out_json = json.dumps(outs, ensure_ascii=False)
    row.orders_n = ShopOrder.query.filter(ShopOrder.kid_id == kid.id, ShopOrder.created_at >= d0, ShopOrder.created_at < d1).count()
    row.balance = int(kid.points or 0) if ds == _pet_today().isoformat() else (logs[-1].balance if logs else row.balance or 0)
    row.savings = _saving_bal(kid.id)
    secs = 0
    for l in PcTimeLog.query.join(PcTimeVoucher, PcTimeVoucher.id == PcTimeLog.voucher_id).filter(
            PcTimeVoucher.kid_id == kid.id, PcTimeLog.at >= d0, PcTimeLog.at < d1, PcTimeLog.event.in_(('heartbeat', 'finish'))).all():
        try:
            secs += int((l.detail or '0').split(':')[0])
        except ValueError:
            pass
    row.pc_minutes = secs // 60
    p = _pet_main(kid.id)
    row.pet_level, row.pet_exp, row.pet_state = (p.level, p.exp, p.state) if p else (0, 0, '')
    st = db.session.get(PetStreak, kid.id)
    row.pc_banned = bool(st and int(st.ban_left or 0) > 0)
    acts = PetActionLog.query.filter(PetActionLog.kid_id == kid.id, PetActionLog.day == ds).all()
    row.feed_n = sum(1 for a in acts if a.action == 'feed')
    row.play_n = sum(1 for a in acts if a.action in ('play', 'toy'))
    used = {}
    for a in acts:
        if a.action in ('feed', 'play', 'read', 'bath'):
            used[a.item] = used.get(a.item, 0) + 1
    row.items_used_json = json.dumps(used, ensure_ascii=False)
    got = {}
    for e in PetEvent.query.filter_by(kid_id=kid.id, day=ds, status='granted').all():
        try:
            for k, n in (json.loads(e.items_json or '{}') or {}).items():
                got[k] = got.get(k, 0) + int(n)
        except ValueError:
            pass
    row.items_in_json = json.dumps(got, ensure_ascii=False)
    row.updated_at = get_local_now()
    return row


# ═══════════════ 家长端：宠物 / 商城 / 报表（CRM 标准化）═══════════════
def _lqf_guard(action='view'):
    if not (current_user.role == 'admin' or current_user.has_perm('lqfam.' + action)):
        abort(403)


def _lqf_can(action):
    return current_user.role == 'admin' or current_user.has_perm('lqfam.' + action)


def _lqf_owner():
    """家长端看的是自己家（owner = 当前账号）；有「查看全部家庭」的可以 ?owner= 切换。"""
    oid = request.args.get('owner', type=int) or request.form.get('owner', type=int)
    if oid and oid != current_user.id and _lq_all():
        return oid
    return current_user.id


def _lqf_kid(oid, kid_id):
    k = db.session.get(LqKid, int(kid_id or 0))
    if k is None or k.owner_id != oid:
        abort(404)
    return k


@app.route('/family-quiz/admin/pet', methods=['GET', 'POST'])
@login_required
def lqf_pet():
    """家长端 · 宠物：看板（两个孩子的宠物、streak、近 30 天打卡日历、来源占比、等级曲线）/ 好表现 / 请假与补签 / 宠物墙 / 设置。"""
    _lqf_guard('view')
    oid = _lqf_owner()
    _shop_seed(oid)
    if request.method == 'POST':
        _lqf_guard('pet')
        d = request.get_json(silent=True) or request.form.to_dict()
        act = d.get('act') or ''
        try:
            msg = _lqf_pet_post(oid, act, d)
        except PetErr as e:
            db.session.rollback()
            return jsonify(ok=False, error=str(e))
        return jsonify(ok=True, msg=msg)
    if request.args.get('fig_status'):                       # ★ 2026-11-10 画图进度（AI 页每 4 秒刷一次）
        st_ = _fig_admin_status()
        imgs = {}
        for k in _pet_kids(oid):
            p_ = _pet_main(k.id)
            if p_ is not None and p_.hatched:
                f_ = _fig_view(_pet_view(p_)['look3d'], oid, _pet_cfg(oid), kick=False)
                imgs[k.id] = {'img': f_.get('img') or '', 'closed': f_.get('closed') or '', 'blink': f_.get('blink') or '',
                              'turn': f_.get('turn') or '', 'back': f_.get('back') or '', 'hold': f_.get('hold')}
        return jsonify(ok=True, st=st_, imgs=imgs)
    cfg = _pet_cfg(oid)
    kids = _pet_kids(oid)
    cards = []
    today = _pet_today()
    for kid in kids:
        try:
            _pet_settle_kid(kid, cfg)
        except Exception:                                    # noqa: BLE001
            db.session.rollback()
        p = _pet_main(kid.id)
        st = _pet_streak(kid)
        cal = []
        stats = {r.day: r for r in PetDailyStat.query.filter(PetDailyStat.kid_id == kid.id,
                                                             PetDailyStat.day >= (today - timedelta(days=29)).isoformat()).all()}
        mix = {}
        for i in range(29, -1, -1):
            dd = today - timedelta(days=i)
            ds = dd.isoformat()
            srcs = _pet_day_sources(kid.id, ds)
            for k, n in srcs.items():
                mix[k] = mix.get(k, 0) + n
            open_, why = _pet_day_kind(kid, dd)
            cal.append({'day': ds, 'd': dd.day, 'w': '一二三四五六日'[dd.weekday()], 'done': _pet_is_valid_day(kid.id, ds, cfg),
                        'n': sum(srcs.values()), 'off': not open_, 'why': why})
        curve = [[r.day[5:], r.pet_level] for r in sorted(stats.values(), key=lambda x: x.day) if r.pet_level]
        cards.append({'kid': kid, 'pet': _pet_view(p, size=150) if p else None, 'st': st, 'cal': cal, 'mix': mix, 'curve': curve,
                      'kid_mode': _pet_kid_mode(oid, kid, cfg), 'enabled': _pet_enabled(oid, kid.id, cfg),
                      'inv': _pet_inv(kid.id), 'pets_n': Pet.query.filter_by(kid_id=kid.id).count()})
        # ★ 2026-11-10「已经画好了，但是看板、首页没有同步更新，其次穿着也是需要一起更新」：看板用 AI 公仔图（就是现在这一身）
        if p is not None and p.hatched and cfg.get('ai_look', True):
            try:
                _fv = _fig_view(cards[-1]['pet']['look3d'], oid, cfg, kick=False) or {}
                cards[-1]['fig'] = _fv.get('img') or ''
                # ★ 2026-11-10「首页的宠物为什么不会动了」：换成 AI 公仔图后只放了一张静态图。现在把眨眼 / 侧身 / 背面图一起给，看板上会呼吸、眨眼、蹦跳，点一下转一圈
                cards[-1]['figv'] = _turn_imgs(_fv)
            except Exception:                                # noqa: BLE001
                cards[-1]['fig'] = ''
    db.session.commit()
    praise_defs = PraiseDef.query.filter_by(owner_id=oid).order_by(PraiseDef.sort, PraiseDef.id).all()
    praise_logs = PraiseLog.query.filter_by(owner_id=oid).order_by(PraiseLog.id.desc()).limit(100).all()
    leaves = PetCalendar.query.filter(PetCalendar.owner_id == oid, PetCalendar.day >= (today - timedelta(days=60)).isoformat()).order_by(PetCalendar.day.desc()).all()
    walls = WallDevice.query.filter_by(owner_id=oid).order_by(WallDevice.id.desc()).all()
    web_dev = LqDevice.query.filter(LqDevice.owner_id == oid, LqDevice.is_active == True, LqDevice.web_token.isnot(None)).order_by(LqDevice.kind.desc()).first()   # noqa: E712
    weeklies = PetWeekly.query.filter_by(owner_id=oid).order_by(PetWeekly.week.desc(), PetWeekly.kid_id).limit(40).all()
    fest_act, fest_up = LQP2.festival_now(_pet_today(), cfg.get('festivals') or {}, {}, cfg.get('fest_seeds') or {}, cfg.get('exam_end') or [])
    fest_year = LQP2.fest_year_list(_pet_today().year, cfg.get('festivals') or {}, cfg.get('fest_seeds') or {}, cfg.get('exam_end') or []) + \
        [x for x in LQP2.fest_year_list(_pet_today().year + 1, cfg.get('festivals') or {}, cfg.get('fest_seeds') or {}, cfg.get('exam_end') or [])
         if x['date'] <= (_pet_today() + timedelta(days=60)).isoformat()]
    fest_year = [x for x in fest_year if x['date'] >= (_pet_today() - timedelta(days=LQP2.FEST_WINDOW)).isoformat()]
    badge_n = {k.id: PetBadge.query.filter_by(kid_id=k.id).count() for k in kids}
    ai_rows, ai_spent = _pet_ai_admin(oid, kids, cfg) if (request.args.get('tab') == 'ai') else ([], 0.0)
    fig_st = _fig_admin_status() if (request.args.get('tab') == 'ai') else {}
    _rules_view = {'rules': _pet_rules(cfg), 'perm': cfg.get('perm') or {}, 'features': PET_FEATURES, 'pc_apps': PET_PC_APPS,
                   'sleep': {k.id: '%02d:%02d|%02d:%02d' % (_pet_sleep_times(cfg, k)[0] // 60, _pet_sleep_times(cfg, k)[0] % 60,
                                                         _pet_sleep_times(cfg, k)[1] // 60, _pet_sleep_times(cfg, k)[1] % 60) for k in kids},
                   'now': {k.id: _pet_rule_state(k, cfg) for k in kids}}
    return render_template('lqfam/pet.html', rules_view=_rules_view, cfg=cfg, cards=cards, kids=kids, ai_rows=ai_rows, ai_spent=ai_spent, LQAI=LQAI, fig_st=fig_st, praise_defs=praise_defs, praise_logs=praise_logs,
                           weeklies=weeklies, fest_act=fest_act, fest_up=fest_up, badge_n=badge_n, fest_year=fest_year,
                           fest_art={x['code'] + '.' + str(x['year']): dict(_pet_fest_art_state().get(_pet_fest_art_key(x['code'], x['year'], x['seed'])) or {},
                                                                          url=_pet_fest_art_url(x['code'], x['year'], x['seed'])) for x in fest_year},
                           vac_default=LQP2.vacation_default(_pet_today().year), json_loads=json.loads,
                           leaves=leaves, walls=walls, tab=request.args.get('tab') or 'board', can_edit=_lqf_can('pet'), L=LQP2,
                           kid_names={k.id: k.name for k in kids}, web_dev=web_dev, now=get_local_now(), timedelta=timedelta,
                           kid_url=(_lq_public_base() + url_for('lqf_kid', token=web_dev.web_token)) if web_dev and web_dev.web_token else '',
                           wall_url=_lq_public_base() + url_for('lqf_wall_page'))


def _lqf_pet_post(oid, act, d):
    who = current_user.username
    if act == 'praise':
        kid = _lqf_kid(oid, d.get('kid'))
        r = _praise_give(kid, int(d.get('praise_id') or 0), note=str(d.get('note') or ''), by_id=current_user.id)
        audit('create', 'lqfam', target='praise:%d' % kid.id, detail='好表现：%s %s' % (kid.name, r.get('thanks', '')))
        return '已点评，%s' % r.get('thanks', '')
    if act == 'care':                                         # 需改进提醒：只让宠物说一句关心的话，不扣任何数值
        kid = _lqf_kid(oid, d.get('kid'))
        db.session.add(PraiseLog(owner_id=oid, kid_id=kid.id, name='需改进：%s' % str(d.get('note') or '')[:30], note=str(d.get('note') or '')[:100],
                                 status='care', by_id=current_user.id, day=_pet_today().isoformat()))
        _pet_bump(kid.id)
        db.session.commit()
        return '已提醒（只让宠物说一句关心的话，不扣任何数值）'
    if act in ('praise_revoke', 'praise_approve'):
        lg = PraiseLog.query.filter_by(id=int(d.get('id') or 0), owner_id=oid).first()
        if lg is None:
            raise PetErr('没有这条点评')
        if act == 'praise_approve':
            if lg.status != 'requested':
                raise PetErr('这条不用确认')
            kid = db.session.get(LqKid, lg.kid_id)
            dd = db.session.get(PraiseDef, lg.praise_id)
            lg.status = 'approved'
            db.session.commit()
            pet_award(oid, kid.name, 'praise', 'praise:%d' % lg.id, meta={'items': json.loads(dd.items_json or '{}') if dd else {}, 'exp': dd.exp if dd else 0, 'name': lg.name}, kid=kid)
            ev = PetEvent.query.filter_by(source_id='praise:%d' % lg.id).first()
            lg = db.session.get(PraiseLog, lg.id)
            lg.event_id = ev.id if ev else None
            db.session.commit()
            return '已确认并发放'
        if lg.created_at and get_local_now() - lg.created_at > timedelta(hours=24) and lg.status == 'approved':
            raise PetErr('超过 24 小时了，不能撤销')
        _praise_revoke(lg, current_user.id)
        db.session.commit()
        audit('update', 'lqfam', target='praise:%d' % lg.id, detail='撤销好表现「%s」' % lg.name)
        return '已撤销，物资和经验已收回'
    if act == 'praise_def':
        pid = int(d.get('id') or 0)
        pd = PraiseDef.query.filter_by(id=pid, owner_id=oid).first() if pid else None
        if d.get('delete'):
            if pd is not None:
                db.session.delete(pd)
                db.session.commit()
            return '已删除点评项「%s」' % (pd.name if pd else '')
        if pd is None:
            pd = PraiseDef(owner_id=oid, code='c%d' % int(time.time()), sort=99)
            db.session.add(pd)
        pd.name = str(d.get('name') or pd.name or '好表现')[:40]
        pd.icon = str(d.get('icon') or pd.icon or '⭐')[:8]
        item = str(d.get('item') or 'food')
        pd.items_json = json.dumps({item: max(0, min(5, int(d.get('qty') or 1)))} if item in LQP2.ITEMS else {})
        pd.exp = max(0, min(60, int(d.get('exp') or 5)))
        pd.on = str(d.get('on', '1')) not in ('0', 'false', 'False')
        pd.need_confirm = str(d.get('need_confirm', '0')) in ('1', 'true', 'True')
        db.session.commit()
        return '已保存点评项「%s」' % pd.name
    if act == 'leave':
        kid_id = int(d.get('kid') or 0)
        if kid_id:
            _lqf_kid(oid, kid_id)
        days = [x for x in re.split(r'[,\s，]+', str(d.get('days') or '')) if re.fullmatch(r'\d{4}-\d{2}-\d{2}', x)]
        if not days and d.get('day'):
            days = [str(d['day'])[:10]]
        if not days:
            raise PetErr('选请假的日期')
        today = _pet_today()
        n = 0
        for ds in days[:31]:
            if ds < (today - timedelta(days=3)).isoformat():
                raise PetErr('请假最多补设前 3 天')
            if PetCalendar.query.filter_by(owner_id=oid, kid_id=kid_id, day=ds).first() is None:
                db.session.add(PetCalendar(owner_id=oid, kid_id=kid_id, day=ds, kind=str(d.get('kind') or 'leave')[:10],
                                           note=str(d.get('note') or '')[:100], created_by_id=current_user.id))
                n += 1
        # 补设的过去几天：把那几天当时判的「没打卡」撤回（重算：从最早那天重新结算）
        past = sorted(x for x in days if x < today.isoformat())
        for kid in ([_lqf_kid(oid, kid_id)] if kid_id else _pet_kids(oid)):
            _pet_bump(kid.id)
            if past:
                st = _pet_streak(kid)
                for ds in past:
                    if st.missed and int(st.missed) > 0 and not _pet_is_valid_day(kid.id, ds, _pet_cfg(oid)):
                        st.missed = int(st.missed) - 1
                b = _pet_cfg(oid).get('ban') or {}
                tot = LQP2.ban_days_for_missed(int(st.missed or 0), int(b.get('first', 3)), int(b.get('step', 2)), int(b.get('days', 2)))
                if int(st.ban_given or 0) > tot:
                    st.ban_left = max(0, int(st.ban_left or 0) - (int(st.ban_given) - tot))
                    st.ban_given = tot
                p = _pet_main(kid.id)
                if p is not None and p.state != 'normal':
                    p.state = LQP2.state_for_missed(int(st.missed or 0))
        db.session.commit()
        audit('create', 'lqfam', target='leave', detail='请假 %s（%s）' % ('、'.join(days[:10]), kid_id or '全家'))
        return '已请假 %d 天：这些天宠物不掉状态、连续打卡不断' % n
    if act == 'leave_del':
        row = PetCalendar.query.filter_by(id=int(d.get('id') or 0), owner_id=oid).first()
        if row is not None:
            db.session.delete(row)
            db.session.commit()
        return '已取消这天的请假'
    if act == 'makeup_add':
        kid = _lqf_kid(oid, d.get('kid'))
        st = _pet_streak(kid)
        n = max(1, min(10, int(d.get('n') or 1)))
        st.makeup_cards = int(st.makeup_cards or 0) + n
        _pet_bump(kid.id)
        db.session.commit()
        audit('update', 'lqfam', target='makeup:%d' % kid.id, detail='给 %s 加发补签卡 %d 张' % (kid.name, n))
        return '已给 %s 加发 %d 张补签卡' % (kid.name, n)
    if act == 'ban_lift':
        kid = _lqf_kid(oid, d.get('kid'))
        st = _pet_streak(kid)
        st.ban_left = 0
        _pet_bump(kid.id)
        db.session.commit()
        audit('update', 'lqfam', target='ban:%d' % kid.id, detail='提前解除 %s 的电脑停用' % kid.name)
        return '已提前解除 %s 的电脑停用' % kid.name
    if act == 'enable':
        kid = _lqf_kid(oid, d.get('kid'))
        on = str(d.get('on', '1')) in ('1', 'true', 'True')
        _pet_cfg_save(oid, {'enabled': {str(kid.id): on}}, who)
        return '%s的宠物已%s' % (kid.name, '启用' if on else '停用（所有状态冻结）')
    if act == 'kid_mode':
        kid = _lqf_kid(oid, d.get('kid'))
        m = d.get('mode') if d.get('mode') in ('auto', 'kid', 'std') else 'auto'
        _pet_cfg_save(oid, {'kid_mode': {str(kid.id): m}}, who)
        return '已切换界面模式'
    if act == 'settings':
        patch = {}
        if 'valid_rule' in d:
            v = str(d['valid_rule'])
            patch['valid_rule'] = v if v == 'quiz' or re.fullmatch(r'any:\d', v) else 'quiz'
        for k in ('satiety', 'mood', 'wisdom', 'clean'):
            if ('decay_' + k) in d:
                patch.setdefault('decay', {})[k] = max(0, min(100, int(d['decay_' + k] or 0)))
        for k in ('allow_downgrade', 'violation_sad', 'sound', 'wallpaper', 'coop'):
            if k in d:
                patch[k] = str(d[k]) in ('1', 'true', 'True', 'on')
        if 'makeup_monthly' in d:
            patch['makeup_monthly'] = max(0, min(5, int(d['makeup_monthly'] or 0)))
        if 'ban_on' in d or 'ban_first' in d:
            patch['ban'] = {'on': str(d.get('ban_on', '1')) in ('1', 'true', 'on'), 'first': max(2, min(10, int(d.get('ban_first') or 3))),
                            'step': max(1, min(10, int(d.get('ban_step') or 2))), 'days': max(1, min(10, int(d.get('ban_days') or 2)))}
        if 'supply_json' in d:
            try:
                sup = json.loads(d['supply_json'])
                assert isinstance(sup, dict)
                patch['supply'] = sup
            except (ValueError, AssertionError):
                raise PetErr('打卡产出格式不对')
        if 'cheers' in d:
            lines = [x.strip()[:60] for x in str(d['cheers']).splitlines() if x.strip()]
            patch['cheers'] = lines[:200] or None
        # —— 二期：节日开关、孩子生日、寒暑假、AI 台词 ——
        if 'festivals' in d and isinstance(d['festivals'], dict):
            patch['festivals'] = {k: bool(v) for k, v in d['festivals'].items() if k in LQP2.FEST}
        if 'birthdays' in d and isinstance(d['birthdays'], dict):
            bd = {}
            for k, v in d['birthdays'].items():
                v = str(v or '').strip()[-5:]
                if re.fullmatch(r'\d{2}-\d{2}', v):
                    bd[str(int(k))] = v
            patch['birthdays'] = bd
        if 'vacations' in d:
            rg = []
            for ln in str(d['vacations']).splitlines():
                m9 = re.findall(r'\d{4}-\d{2}-\d{2}', ln)
                if len(m9) == 2 and m9[0] <= m9[1] and [m9[0], m9[1]] not in rg:      # 同一段选了两次只留一次
                    rg.append([m9[0], m9[1]])
            patch['vacations'] = rg or None
        if 'ai_line' in d:
            patch['ai_line'] = str(d['ai_line']) in ('1', 'true', 'True', 'on')
        if str(d.get('ai_month_cap') or '').replace('.', '', 1).isdigit():
            patch['ai_month_cap'] = max(0.0, min(500.0, float(d['ai_month_cap'])))
        if 'exam_end' in d:                                           # 期末考试结束日（一行一个日期）
            patch['exam_end'] = sorted(set(re.findall(r'\d{4}-\d{2}-\d{2}', str(d['exam_end']))))[:20] or None
        if str(d.get('ai_chat_daily') or '').isdigit():
            patch['ai_chat_daily'] = max(0, min(200, int(d['ai_chat_daily'])))
        for _k3 in ('auto_difficulty', 'auto_price', 'pet_ball', 'ai_tts', 'mp_push', 'fest_ai', 'ai_chat', 'ai_look', 'moments'):   # 三期开关 + v3.91 AI 宠物
            if _k3 in d:
                patch[_k3] = str(d[_k3]) in ('1', 'true', 'True', 'on')
        if not patch:
            raise PetErr('没有要保存的设置')
        _pet_cfg_save(oid, patch, who)
        return '已保存，马上生效（电脑端、网页端、宠物墙同步刷新；已发放的奖励不追溯）'
    if act == 'fest_art_now':                                 # 节日 AI 背景：现在就生成（后台跑，一两分钟）
        code, year, seed = str(d.get('code') or ''), int(d.get('year') or 0), int(d.get('seed') or 0)
        if code not in LQP2.FEST or not year:
            raise PetErr('没有这个节日')

        def _job():
            with app.app_context():
                try:
                    _pet_fest_art_gen(code, year, seed)
                except Exception:                            # noqa: BLE001
                    app.logger.exception('[家庭打卡] 节日 AI 背景生成出错')
        threading.Thread(target=_job, daemon=True).start()
        return '已开始生成（一两分钟后刷新页面看预览）；没配通义 Key 或超预算会自动用模板配色兜底'
    if act == 'fest_reroll':                                  # 节日主题「换一套」：还没开始发放的才能换（已得到的永远不变）
        code, year = str(d.get('code') or ''), int(d.get('year') or 0)
        if code not in LQP2.FEST or not year:
            raise PetErr('没有这个节日')
        cfg9 = _pet_cfg(oid)
        dates = [x['date'] for x in LQP2.fest_year_list(year, {code: True}, cfg9.get('fest_seeds') or {}, cfg9.get('exam_end') or []) if x['code'] == code]
        if not dates:
            raise PetErr('这一年没有这个节日的日期')
        if min((datetime.strptime(x, '%Y-%m-%d').date() - _pet_today()).days for x in dates) <= LQP2.FEST_WINDOW:
            raise PetErr('这个节日已经开始发放了，不能再换（孩子已经拿到的装扮要保持不变）')
        key = '%s:%d' % (code, year)
        seeds = dict(cfg9.get('fest_seeds') or {})
        seeds[key] = int(seeds.get(key) or 0) + 1
        _pet_cfg_save(oid, {'fest_seeds': seeds}, who)
        nd = LQP2.fest_decos(code, year, seeds[key])
        return '已换一套：%s' % '、'.join(x['name'] for x in nd)
    if act == 'price_cal_now':                                # 三期：现在就校准商城价格
        n, avg = _shop_price_calibrate(oid, force=True)
        if not avg:
            raise PetErr('孩子近 4 周还没有积分记录，没法按日均定价')
        audit('update', 'lqfam', target='shop_price', detail='手动触发价格校准：日均 %d，调整 %d 件' % (avg, n))
        return '按孩子近 4 周平均每天 %d 积分校准完成：调整了 %d 件预置商品（手动改过价的不动）' % (avg, n)
    if act == 'weekly_now':                                   # 二期：现在就生成本周成长报告（预览；周日晚上会自动生成）
        monday = _pet_today() - timedelta(days=_pet_today().weekday())
        n = 0
        for kid in _pet_kids(oid):
            p = _pet_main(kid.id)
            if p is None:
                continue
            w = _pet_weekly_build(kid, monday)
            row = PetWeekly.query.filter_by(kid_id=kid.id, week=monday.isoformat()).first() or PetWeekly(owner_id=oid, kid_id=kid.id, week=monday.isoformat())
            row.data_json, row.diary = json.dumps(w, ensure_ascii=False), LQP2.weekly_diary(kid.name, p.name or '小宠物', w)
            db.session.add(row)
            _pet_bump(kid.id)
            n += 1
        db.session.commit()
        return '已生成本周成长报告 %d 份（孩子端「宠物日记」同步显示）' % n
    if act == 'wall_new':
        import secrets as _sw
        code = ''.join(_sw.choice('0123456789') for _ in range(6))
        w = WallDevice(owner_id=oid, bind_code=code, name=str(d.get('name') or '客厅电视')[:40])
        db.session.add(w)
        db.session.commit()
        return '绑定码：%s（在电视 / iPad 上打开宠物墙网址输入，用一次就作废）' % code
    if act == 'wall_del':
        w = WallDevice.query.filter_by(id=int(d.get('id') or 0), owner_id=oid).first()
        if w is not None:
            db.session.delete(w)
            db.session.commit()
        return '已解绑'
    if act == 'rules_save':                                    # ★ 2026-11-10 权限与奖罚
        perm = {}
        for k in _pet_kids(oid):
            pk = (d.get('perm') or {}).get(str(k.id)) or {}
            perm[str(k.id)] = {f: bool(pk.get(f, True)) for f, _n in PET_FEATURES}
        r = d.get('rules') or {}
        allowed = dict(PET_FEATURES + PET_PC_APPS)
        rules = {'penalty_on': bool(r.get('penalty_on')), 'penalty_close': [c for c in (r.get('penalty_close') or []) if c in allowed and c != 'pet'],
                 'penalty_until': 'day' if r.get('penalty_until') == 'day' else 'done', 'pc_custom': re.sub(r'[^\w.,，\s-]', '', str(r.get('pc_custom') or ''))[:300],
                 'reward_on': bool(r.get('reward_on')), 'reward_days': max(2, min(30, int(r.get('reward_days') or 3))),
                 'reward_items': {k: max(0, min(10, int(v or 0))) for k, v in (r.get('reward_items') or {}).items() if k in LQP2.ITEMS and k != 'makeup'}}
        sleep = {}
        for k in _pet_kids(oid):
            sk = (d.get('sleep') or {}).get(str(k.id)) or {}
            sleep[str(k.id)] = {x: v for x, v in (('bed', str(sk.get('bed') or '')), ('wake', str(sk.get('wake') or ''))) if re.fullmatch(r'\d{2}:\d{2}', v)}
        _pet_cfg_save(oid, {'perm': perm, 'rules': rules, 'sleep': sleep})
        _PEN_CACHE.pop('pen:%d' % oid, None)
        return '已保存：权限马上生效；奖罚从今天开始按新规则算（电脑上 2 秒内跟着变）'
    if act == 'fig_cancel':                                    # ★ 2026-11-10 取消：排队的全清掉，正在画的这一张画完就停
        with _FIG_LOCK:
            n = len(_FIG['q'])
            _FIG['q'].clear()
            _FIG['stop'] = bool(_FIG.get('cur'))
        return '已取消排队的 %d 件%s' % (n, '；正在画的这一张画完就停（已经发出去的这一张没法撤回）' if _FIG['stop'] else '')
    if act in ('fig_ok', 'fig_ref', 'fig_ref_clear'):
        k = next((x for x in _pet_kids(oid) if x.id == int(d.get('kid') or 0)), None)
        if k is None:
            raise PetErr('没有这个孩子')
        p = _pet_main(k.id)
        if act == 'fig_ok':                                    # 预览满意：接着画表情
            if p is None:
                raise PetErr('还没有宠物')
            lk = _pet_view(p)['look3d']
            setting_json_update('lqpet_fig_hold', lambda d_: (d_.pop(LQFIG.look_key(lk), None), None)[1])
            db.session.commit()
            _fig_want(lk, oid, ('closed', 'blink') + (('sad',) if LQFIG.variant_for(lk) == 'sad' else ()) + LQFIG.TURN_VARS, 0, who=k.name)
            return '好的，接着画说话、眨眼的表情和侧面、背面（转圈用，每张约 0.3 元），画好孩子端自动换上'
        if act == 'fig_ref_clear':
            set_setting('lqpet_ref:%d' % k.id, '')
            return '已清掉参考 / 要求，%s 的宠物回到通用形象' % k.name
        text = re.sub(r'\s+', ' ', str(d.get('text') or '')).strip()[:300]
        img = None
        f = request.files.get('img') if has_request_context() else None
        if f is not None and f.filename:
            try:
                from PIL import Image as _Ir
                im = _Ir.open(f.stream)
                im.thumbnail((1024, 1024))
                buf = io.BytesIO()
                im.convert('RGBA').save(buf, 'PNG')
                img = buf.getvalue()
            except Exception:                                  # noqa: BLE001
                raise PetErr('参考图打不开，换一张 jpg / png')
        old = _fig_ref(k.id)
        if img is None and old.get('img') and d.get('keep_img') == '1':
            try:
                with open(os.path.join(PET_FIG_DIR, 'ref_%s.png' % old['h']), 'rb') as f2:
                    img = f2.read()
            except OSError:
                img = None
        if not text and img is None:
            raise PetErr('写一句要求，或者传一张参考图')
        h = hashlib.sha1(text.encode('utf-8') + (img or b'')).hexdigest()[:12]
        if img is not None:
            os.makedirs(PET_FIG_DIR, exist_ok=True)
            with open(os.path.join(PET_FIG_DIR, 'ref_%s.png' % h), 'wb') as f3:
                f3.write(img)
        setting_json_update('lqpet_refs', lambda d_: d_.__setitem__(h, {'text': text, 'img': img is not None}))
        set_setting('lqpet_ref:%d' % k.id, json.dumps({'h': h, 'text': text, 'img': img is not None, 'at': get_local_now().strftime('%m-%d %H:%M')}, ensure_ascii=False))
        if p is None or not p.hatched:
            return '已记下，宠物孵出来后按这个画'
        lk = _pet_view(p)['look3d']
        for v in ('', 'raw', 'closed', 'blink', 'sad', 'turn', 'back'):          # 同样的要求再提交一次 = 重画
            for fp in ([_fig_file(_fig_bk(lk), v)] if v in ('', 'raw') else []) + [_fig_file(LQFIG.look_key(lk), v)]:
                try:
                    os.remove(fp)
                except OSError:
                    pass
        setting_json_update('lqpet_fig_hold', lambda d_: d_.__setitem__(LQFIG.look_key(lk), True))
        setting_json_update('lqpet_fig', lambda d_: d_.clear())
        db.session.commit()
        _fig_want(lk, oid, ('closed', 'blink') + LQFIG.TURN_VARS, 0, who=k.name)
        return '已按要求开始画 %s 的宠物：先画一张主图给你看（约半分钟，下面「正在画」能看到进度），满意了再点「满意，接着画表情」' % k.name
    if act in ('fig_now', 'fig_redo'):                         # v3.110 AI 公仔形象：现在就画 / 不满意重画
        cfg = _pet_cfg(oid)
        if _lq_asr_cfg(False) is None:
            raise PetErr('还没有通义（阿里百炼）的 Key：到「家庭答题 → 设置」的看图 AI 选通义并填 Key，或在 AI 智能体里配一档通义')
        if not cfg.get('ai_look', True):
            raise PetErr('「宠物设置」里 AI 形象是关着的，先打开')
        setting_json_update('lqpet_fig', lambda d_: d_.clear())          # 清掉失败记录（不用等 6 小时）
        n = 0
        for k in _pet_kids(oid):
            if act == 'fig_redo' and int(d.get('kid') or 0) != k.id:
                continue
            p = _pet_main(k.id)
            if p is None or not p.hatched:
                continue
            lk = _pet_view(p)['look3d']
            if act == 'fig_redo':                              # 连物种基础形象一起重画（这一身、表情跟着重新改）；★ 先画一张主图给家长看
                setting_json_update('lqpet_fig_hold', lambda d_: d_.__setitem__(LQFIG.look_key(lk), True))
                for _f in LQP2.forms3d(p.species, bool(p.evolved)):     # ★ 以后的样子也一起清掉（原来换毛色的形态是另画的一只，不像）
                    _fl = _fig_with_ref(_f['look'], p)
                    for fp in [_fig_file(LQFIG.look_key(_fl), v) for v in ('', 'raw', 'closed', 'blink', 'sad', 'turn', 'back')] + \
                              ([_fig_file(_fig_bk(_fl), v) for v in ('', 'raw')] if _fl.get('skin') else []):
                        try:
                            os.remove(fp)
                        except OSError:
                            pass
                for fp in [_fig_file(_fig_bk(lk), v) for v in ('', 'raw')] + \
                          [_fig_file(LQFIG.look_key(lk), v) for v in ('', 'raw', 'closed', 'blink', 'sad', 'turn', 'back')]:
                    try:
                        os.remove(fp)
                    except OSError:
                        pass
            _fig_want(lk, oid, ('closed', 'blink') + (('sad',) if LQFIG.variant_for(lk) == 'sad' else ()) + LQFIG.TURN_VARS, 0, who=k.name)
            n += 1
        if act == 'fig_now' and d.get('all'):
            for sp in LQP2.SPECIES:
                if not _fig_base_url(sp['code']):
                    _fig_want(LQP2.look3d(sp['code'], 1, True, False, '', {}, 'happy'), oid, (), 6, base_only=True)
        return ('已开始重画：先画一张主图给你看（约半分钟），满意了再点「满意，接着画表情」' if act == 'fig_redo' else
                '已排队：%d 个孩子的宠物%s，画好孩子端自动换上（每张约半分钟，按本月额度画）' % (n, '，并补画全部物种的基础形象' if d.get('all') else ''))
    raise PetErr('不认识的操作')


@app.route('/family-quiz/admin/shop', methods=['GET', 'POST'])
@login_required
def lqf_shop():
    """家长端 · 商城：待兑换（批量勾选已兑换 / 撤销）/ 待购买（心愿）/ 商品（新增、批量改价上下架、补货、导入导出）/ 待上架 / 时长券 / 心愿 / 储蓄罐 / 设置。"""
    _lqf_guard('view')
    oid = _lqf_owner()
    _shop_seed(oid)
    if request.method == 'POST':
        _lqf_guard('shop')
        if 'item_img' in request.files:                       # 商品换图（实物照片，自动裁成正方形）
            it = ShopItem.query.filter_by(id=request.form.get('item_id', type=int) or 0, owner_id=oid).first()
            if it is not None:
                name = _lqf_save_img(request.files['item_img'].read(), 'x.jpg')
                if name:
                    it.image = name
                    db.session.commit()
            return jsonify(ok=True, msg='已换图')
        if request.files:
            try:
                msg = _lqf_shop_upload(oid)
            except PetErr as e:
                db.session.rollback()
                return jsonify(ok=False, error=str(e))
            return jsonify(ok=True, msg=msg)
        d = request.get_json(silent=True) or request.form.to_dict()
        try:
            msg = _lqf_shop_post(oid, d.get('act') or '', d)
        except PetErr as e:
            db.session.rollback()
            return jsonify(ok=False, error=str(e))
        return jsonify(ok=True, msg=msg)
    if request.args.get('export') == 'items':
        return _lqf_export('商城商品', ['分类', '名称', '积分', '库存', '原库存', '健康标签', '每周限兑', '几天内不重复', '限量', '上架'],
                           [[LQP2.CATEGORY_LABEL.get(i.category, i.category), i.name, i.price, '' if i.stock is None else i.stock,
                             '' if i.stock_initial is None else i.stock_initial, i.health or '', i.weekly_limit or '', i.repeat_days or '',
                             '是' if i.limited else '', '是' if i.on_sale else '否'] for i in ShopItem.query.filter_by(owner_id=oid).order_by(ShopItem.sort, ShopItem.id).all()])
    if request.args.get('tpl') == '1':
        return _lqf_export('商品导入模板', ['名称', '分类', '积分', '库存', '图片文件名'],
                           [['水彩笔（24 色）', '学习用品', 120, 5, 'shuicaibi.jpg'], ['酸奶', '零食', 30, 3, ''], ['周末去公园', '家庭特权', 400, 2, '']])
    kids = _pet_kids(oid)
    tab = request.args.get('tab') or 'pending'
    ctx = dict(kids=kids, kid_names={k.id: k.name for k in kids}, tab=tab, can_edit=_lqf_can('shop'), L=LQP2, now=get_local_now(), cfg=_pet_cfg(oid))
    ctx['pending'] = ShopOrder.query.filter_by(owner_id=oid, status='pending').order_by(ShopOrder.id).all()
    ctx['to_buy'] = ShopOrder.query.filter(ShopOrder.owner_id == oid, ShopOrder.status.in_(('to_buy', 'bought'))).order_by(ShopOrder.id).all()
    ctx['items'] = ShopItem.query.filter_by(owner_id=oid).order_by(ShopItem.on_sale.desc(), ShopItem.sort, ShopItem.id).all()
    ctx['drafts'] = ShopItemDraft.query.filter_by(owner_id=oid).order_by(ShopItemDraft.ai_confidence, ShopItemDraft.id).all()
    ctx['vouchers'] = PcTimeVoucher.query.filter_by(owner_id=oid).order_by(PcTimeVoucher.status.in_(('in_use',)).desc(), PcTimeVoucher.id.desc()).limit(200).all()
    ctx['vc_logs'] = PcTimeLog.query.filter_by(owner_id=oid).order_by(PcTimeLog.id.desc()).limit(60).all()
    ctx['wishes'] = WishItem.query.filter(WishItem.owner_id == oid, WishItem.status != 'removed').order_by(WishItem.status, WishItem.id.desc()).all()
    ctx['savings'] = {k.id: _saving_bal(k.id) for k in kids}
    ctx['recent'] = ShopOrder.query.filter(ShopOrder.owner_id == oid, ShopOrder.created_at >= get_local_now() - timedelta(days=1),
                                           ShopOrder.type == 'virtual').order_by(ShopOrder.id.desc()).all()
    ctx['lib_cats'] = [(k, LQP2.CATEGORY_LABEL[k]) for k in ('stationery', 'snack', 'toy', 'privilege', 'book')]
    ctx['restock'] = [i for i in ctx['items'] if i.stock is not None and i.on_sale and i.stock <= 1]
    return render_template('lqfam/shop.html', **ctx)


def _lqf_shop_post(oid, act, d):
    ids = [int(x) for x in (d.get('ids') or []) if str(x).isdigit()] if isinstance(d.get('ids'), list) else \
        [int(x) for x in str(d.get('ids') or '').split(',') if x.strip().isdigit()]
    if act in ('deliver', 'reject', 'bought', 'cancel_wish'):
        n = 0
        for o in ShopOrder.query.filter(ShopOrder.owner_id == oid, ShopOrder.id.in_(ids or [0])).all():
            if act == 'deliver':
                n += _shop_deliver(o, current_user.id)
            elif act == 'bought':
                if o.status == 'to_buy':
                    o.status, o.bought_at, o.handled_by_id = 'bought', get_local_now(), current_user.id
                    _pet_bump(o.kid_id)
                    n += 1
            else:
                n += _shop_refund(o, current_user.id)
        db.session.commit()
        audit('update', 'lqfam', target='shop_order', detail='%s %d 单' % ({'deliver': '已兑换', 'reject': '撤销', 'bought': '已购买', 'cancel_wish': '撤销心愿订单'}[act], n))
        return {'deliver': '已勾选「已兑换」%d 单（7 天内同一孩子不能再兑同款）', 'reject': '已撤销 %d 单（积分和库存已退回）',
                'bought': '已标记「已购买」%d 单（孩子点「已收到」完成，7 天没点自动完成）', 'cancel_wish': '已撤销 %d 单心愿订单（积分全额退回）'}[act] % n
    if act == 'revoke_virtual':
        o = ShopOrder.query.filter_by(id=int(d.get('id') or 0), owner_id=oid, type='virtual').first()
        if o is None:
            raise PetErr('没有这个兑换')
        if o.created_at and get_local_now() - o.created_at > timedelta(hours=24):
            raise PetErr('超过 24 小时，不能撤销虚拟商品了')
        _shop_refund(o, current_user.id)
        db.session.commit()
        return '已撤销：积分退回，商品已收回（已经用掉的时长不退）'
    if act == 'item_save':
        iid = int(d.get('id') or 0)
        it = ShopItem.query.filter_by(id=iid, owner_id=oid).first() if iid else None
        if it is None:
            it = ShopItem(owner_id=oid, preset=False, sort=999)
            db.session.add(it)
        name = str(d.get('name') or '').strip()[:60]
        if not name:
            raise PetErr('商品名称不能空')
        if ShopItem.query.filter(ShopItem.owner_id == oid, ShopItem.name == name, ShopItem.id != (it.id or 0)).first() is not None:
            raise PetErr('已经有同名商品「%s」了' % name)
        cat = d.get('category') if d.get('category') in LQP2.CATEGORY_LABEL else 'stationery'
        if cat == 'pc_time' and not (str(d.get('minutes') or '').isdigit() and 0 < int(d['minutes']) <= 600) and not it.minutes:
            raise PetErr('电脑时长券要写分钟数（1~600）')
        it.name, it.category = name, cat
        _old_price = it.price
        it.price = max(0, min(99999, int(d.get('price') or 0)))
        if it.id and it.preset and _old_price != it.price:        # 三期：家长手动改过价格 → 以后每月自动校准跳过它
            _pm = set(int(x) for x in (_pet_cfg(oid).get('price_manual') or []))
            if it.id not in _pm:
                _pet_cfg_save(oid, {'price_manual': sorted(_pm | {it.id})}, who=current_user.username)
        st_ = str(d.get('stock') if d.get('stock') is not None else '').strip()
        it.stock = None if st_ == '' and cat in ('pc_time',) else (int(st_) if st_.lstrip('-').isdigit() else (it.stock if it.id else LQP2.DEFAULT_STOCK.get(cat)))
        it.stock_initial = it.stock if (not it.stock_initial or (it.stock or 0) > (it.stock_initial or 0)) else it.stock_initial
        it.weekly_limit = int(d['weekly_limit']) if str(d.get('weekly_limit') or '').isdigit() else None
        it.repeat_days = int(d['repeat_days']) if str(d.get('repeat_days') or '').isdigit() else None
        it.health = d.get('health') if d.get('health') in LQP2.HEALTH_TAGS else ''
        it.limited = str(d.get('limited', '')) in ('1', 'true', 'on')
        it.auto_restock = str(d.get('auto_restock', '')) in ('1', 'true', 'on')
        it.level_req = int(d['level_req']) if str(d.get('level_req') or '').isdigit() else 0
        it.minutes = int(d['minutes']) if cat == 'pc_time' and str(d.get('minutes') or '').isdigit() else it.minutes
        it.icon = (str(d.get('icon') or '').strip() or it.icon or '🎁')[:8]
        it.on_sale = str(d.get('on_sale', '1')) in ('1', 'true', 'on')
        db.session.commit()
        audit('update', 'lqfam', target='shop_item:%d' % it.id, detail='商品「%s」%d 分' % (it.name, it.price))
        return '已保存商品「%s」' % it.name
    if act == 'items_batch':                                  # 批量改价 / 上下架 / 补货 / 删除
        what = d.get('what')
        rows = ShopItem.query.filter(ShopItem.owner_id == oid, ShopItem.id.in_(ids or [0])).all()
        for it in rows:
            if what == 'on':
                it.on_sale = True
            elif what == 'off':
                it.on_sale = False
            elif what == 'restock':
                if it.stock_initial is not None and not it.limited:
                    it.stock = it.stock_initial
            elif what == 'price':
                pct = float(d.get('pct') or 0)
                it.price = max(0, int(round(it.price * (1 + pct / 100.0))))
            elif what == 'delete':
                db.session.delete(it)
        db.session.commit()
        return {'on': '已上架 %d 个', 'off': '已下架 %d 个', 'restock': '已补货 %d 个（恢复到原库存）', 'price': '已调价 %d 个',
                'delete': '已删除 %d 个'}.get(what, '已处理 %d 个') % len(rows)
    if act == 'restock_all':
        n = 0
        for it in ShopItem.query.filter(ShopItem.owner_id == oid, ShopItem.on_sale == True, ShopItem.limited == False,   # noqa: E712
                                        ShopItem.stock_initial.isnot(None)).all():
            if it.stock is not None and it.stock <= 1:
                it.stock = it.stock_initial
                n += 1
        db.session.commit()
        return '一键补货 %d 个商品' % n
    if act == 'drafts_from_library':
        lib = {x['id']: x for x in LQP2.library()}
        n = 0
        for i in ids:
            x = lib.get(i)
            if x is None:
                continue
            if ShopItem.query.filter_by(owner_id=oid, name=x['name']).first() or ShopItemDraft.query.filter_by(owner_id=oid, name=x['name']).first():
                continue
            db.session.add(ShopItemDraft(owner_id=oid, source='library', name=x['name'], category=x['category'], icon=x['icon'], price=x['price'],
                                         stock=LQP2.DEFAULT_STOCK.get(x['category']), health=x.get('health', ''), ai_confidence=1.0))
            n += 1
        db.session.commit()
        return '已加入待上架 %d 个（同名的自动跳过）' % n
    if act == 'draft_save':
        dr = ShopItemDraft.query.filter_by(id=int(d.get('id') or 0), owner_id=oid).first()
        if dr is None:
            raise PetErr('没有这条')
        dr.name = (str(d.get('name') or dr.name)).strip()[:60]
        if d.get('category') in LQP2.CATEGORY_LABEL:
            dr.category = d['category']
        if str(d.get('price') or '').isdigit():
            dr.price = int(d['price'])
        if str(d.get('stock') or '').isdigit():
            dr.stock = int(d['stock'])
        dr.ai_confidence = 1.0
        db.session.commit()
        return '已改'
    if act in ('drafts_publish', 'drafts_delete'):
        rows = ShopItemDraft.query.filter(ShopItemDraft.owner_id == oid, ShopItemDraft.id.in_(ids)).all() if ids else \
            ShopItemDraft.query.filter_by(owner_id=oid).all()
        n = 0
        for dr in rows:
            if act == 'drafts_publish':
                if ShopItem.query.filter_by(owner_id=oid, name=dr.name).first() is not None:
                    db.session.delete(dr)
                    continue
                db.session.add(ShopItem(owner_id=oid, category=dr.category or 'stationery', name=dr.name, icon=dr.icon or '🎁', image=dr.image or '',
                                        price=dr.price or 0, stock=dr.stock, stock_initial=dr.stock, weekly_limit=dr.weekly_limit, health=dr.health or '',
                                        on_sale=True, sort=500))
            db.session.delete(dr)
            n += 1
        db.session.commit()
        return ('一键上架 %d 个' if act == 'drafts_publish' else '已删除 %d 条草稿') % n
    if act in ('vc_end', 'vc_extend'):
        vc = PcTimeVoucher.query.filter_by(id=int(d.get('id') or 0), owner_id=oid).first()
        if vc is None:
            raise PetErr('没有这张券')
        _vc_parent(vc, 'end' if act == 'vc_end' else 'extend', int(d.get('minutes') or 10), current_user.id)
        audit('update', 'lqfam', target='voucher:%d' % vc.id, detail='时长券%s' % ('远程提前结束' if act == 'vc_end' else '延长 %s 分钟' % d.get('minutes')))
        return '已提前结束（电脑几秒内锁屏）' if act == 'vc_end' else '已延长 %s 分钟（不扣积分）' % (d.get('minutes') or 10)
    if act == 'wish_add':                                     # ★ 2026-10-24「心愿储蓄罐增加商品」：家长替孩子加心愿（可从商城商品选、可直接定价）
        kid = next((k for k in _pet_kids(oid) if str(k.id) == str(d.get('kid_id') or '')), None)
        if kid is None:
            raise PetErr('选一个孩子')
        sid = int(d['shop_item_id']) if str(d.get('shop_item_id') or '').isdigit() else None
        w = _wish_add(kid, str(d.get('name') or ''), shop_item_id=sid, icon=str(d.get('icon') or '').strip()[:8])
        if str(d.get('price') or '').isdigit() and int(d['price']) > 0:
            w.price, w.price_by = min(99999, int(d['price'])), 'parent'
        w.need_confirm = False                                # 家长自己加的，不用再确认
        _pet_bump(kid.id)
        db.session.commit()
        audit('create', 'lqfam', target='wish:%d' % w.id, detail='家长给 %s 加心愿「%s」%d 积分' % (kid.name, w.name, w.price))
        return '已给 %s 加上心愿「%s」（%d 积分）' % (kid.name, w.name, w.price)
    if act in ('wish_confirm', 'wish_price', 'wish_remove', 'wish_to_shop'):
        w = WishItem.query.filter_by(id=int(d.get('id') or 0), owner_id=oid).first()
        if w is None:
            raise PetErr('没有这个心愿')
        if act == 'wish_confirm':
            w.need_confirm = False
        elif act == 'wish_price':
            w.price, w.price_by = max(1, int(d.get('price') or w.price)), 'parent'
            w.locked_points = min(int(w.locked_points or 0), w.price)
        elif act == 'wish_remove':
            w.status, w.locked_points = 'removed', 0
        else:                                                 # 心愿达成后「也放进商城」，下次直接兑换
            if ShopItem.query.filter_by(owner_id=oid, name=w.name).first() is None:
                db.session.add(ShopItem(owner_id=oid, category='gift', name=w.name, icon=w.icon or '🎁', image=w.image or '', price=w.price, stock=1, stock_initial=1, on_sale=True, sort=600))
        _pet_bump(w.kid_id)
        db.session.commit()
        return '已处理心愿「%s」' % w.name
    if act == 'settings':
        patch = {}
        vr = {}
        for k in ('gap_min', 'daily_uses', 'daily_minutes', 'weekly_buy', 'valid_days'):
            if str(d.get('v_' + k) or '').isdigit():
                vr[k] = int(d['v_' + k])
        for k in ('start', 'end'):
            if re.fullmatch(r'\d{2}:\d{2}', str(d.get('v_' + k) or '')):
                vr[k] = d['v_' + k]
        if vr:
            patch['voucher'] = vr
        sn = {}
        for k in ('daily_max', 'weekly_sweet_max'):
            if str(d.get('s_' + k) or '').isdigit():
                sn[k] = int(d['s_' + k])
        if re.fullmatch(r'\d{2}:\d{2}', str(d.get('s_sweet_after') or '')):
            sn['sweet_after'] = d['s_sweet_after']
        if d.get('s_healthy_discount'):
            try:
                sn['healthy_discount'] = max(0.5, min(1.0, float(d['s_healthy_discount'])))
            except ValueError:
                pass
        if sn:
            patch['snack'] = sn
        for k, lo, hi in (('repeat_days', 0, 90), ('interest_cap', 0, 1000), ('saving_lock_days', 0, 60), ('wish_max', 1, 10), ('wish_confirm_over', 100, 100000)):
            if str(d.get(k) or '').isdigit():
                patch[k] = max(lo, min(hi, int(d[k])))
        if d.get('interest_rate'):
            try:
                patch['interest_rate'] = max(0.0, min(0.2, float(d['interest_rate'])))
            except ValueError:
                pass
        if not patch:
            raise PetErr('没有要保存的设置')
        _pet_cfg_save(oid, patch)
        return '已保存，马上生效'
    raise PetErr('不认识的操作')


def _lqf_shop_upload(oid):
    """批量上传图片（AI 识图自动填名称 / 分类 / 积分，识别不出用文件名）；Excel 导入（+ 图片压缩包，按文件名匹配，缺图用素材库同名图补）。"""
    os.makedirs(LQF_MEDIA, exist_ok=True)
    files = request.files.getlist('files') or request.files.getlist('file')
    imgs, excel, zipf = [], None, None
    for f in files:
        ext = os.path.splitext(f.filename or '')[1].lower()
        if ext in ('.xlsx', '.xlsm'):
            excel = f
        elif ext == '.zip':
            zipf = f
        elif ext in ('.jpg', '.jpeg', '.png', '.webp', '.gif', '.bmp', '.heic'):
            imgs.append(f)
    pics = {}
    if zipf is not None:
        import zipfile
        with zipfile.ZipFile(zipf.stream) as z:
            for nm in z.namelist()[:500]:
                if os.path.splitext(nm)[1].lower() in ('.jpg', '.jpeg', '.png', '.webp'):
                    pics[os.path.basename(nm).lower()] = z.read(nm)
    lib = LQP2.library()
    n = 0
    if excel is not None:
        import openpyxl
        wb = openpyxl.load_workbook(excel, read_only=True, data_only=True)
        ws = wb.active
        head = None
        rev = {v: k for k, v in LQP2.CATEGORY_LABEL.items()}
        for row in ws.iter_rows(values_only=True):
            vals = [str(x).strip() if x is not None else '' for x in row]
            if head is None:
                if '名称' in vals:
                    head = {h: i for i, h in enumerate(vals)}
                continue
            name = vals[head['名称']] if head.get('名称') is not None and head['名称'] < len(vals) else ''
            if not name:
                continue
            cat = rev.get(vals[head['分类']] if '分类' in head and head['分类'] < len(vals) else '', 'stationery')
            g, _c = LQP2.guess_from_name(name, lib)
            try:
                price = int(float(vals[head['积分']])) if '积分' in head and vals[head['积分']] else (g['price'] if g else 50)
            except ValueError:
                price = g['price'] if g else 50
            try:
                stock = int(float(vals[head['库存']])) if '库存' in head and vals[head['库存']] else LQP2.DEFAULT_STOCK.get(cat)
            except ValueError:
                stock = LQP2.DEFAULT_STOCK.get(cat)
            img = ''
            fn = (vals[head['图片文件名']] if '图片文件名' in head and head['图片文件名'] < len(vals) else '').lower()
            if fn and fn in pics:
                img = _lqf_save_img(pics[fn], fn)
            db.session.add(ShopItemDraft(owner_id=oid, source='excel', name=name[:60], category=cat, image=img, icon=(g['icon'] if g else '🎁'),
                                         price=price, stock=stock, health=(g.get('health', '') if g and cat == 'snack' else ''), ai_confidence=1.0))
            n += 1
    for f in imgs[:30]:
        data = f.read()
        if len(data) > 12 * 1024 * 1024:
            continue
        base = os.path.splitext(os.path.basename(f.filename or ''))[0]
        img = _lqf_save_img(data, f.filename or 'x.jpg')
        name, cat, price, conf, icon = _lqf_ai_recognize(data, base, lib)
        db.session.add(ShopItemDraft(owner_id=oid, source='upload', name=name[:60], category=cat, image=img, icon=icon, price=price,
                                     stock=LQP2.DEFAULT_STOCK.get(cat), ai_confidence=conf))
        n += 1
    db.session.commit()
    # 把握大的直接上架（家长什么都不用填），只有识别不准的留在「待核对」
    auto = ShopItemDraft.query.filter(ShopItemDraft.owner_id == oid, ShopItemDraft.source == 'upload', ShopItemDraft.ai_confidence >= 0.85).all()
    for dr in auto:
        if ShopItem.query.filter_by(owner_id=oid, name=dr.name).first() is None:
            db.session.add(ShopItem(owner_id=oid, category=dr.category, name=dr.name, icon=dr.icon, image=dr.image, price=dr.price, stock=dr.stock,
                                    stock_initial=dr.stock, on_sale=True, sort=500))
        db.session.delete(dr)
    db.session.commit()
    if not n:
        raise PetErr('没有认出可以导入的文件（图片 / Excel / 图片压缩包）')
    return '收到 %d 个：把握大的 %d 个已直接上架，其余在「待上架」里核对后一键上架' % (n, len(auto))


def _lqf_save_img(data, fn):
    """图片统一裁成正方形并压缩（512×512 JPG）。"""
    import hashlib as _h
    from PIL import Image
    try:
        im = Image.open(io.BytesIO(data))
        im = im.convert('RGB')
        w, h = im.size
        s = min(w, h)
        im = im.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s)).resize((512, 512))
        buf = io.BytesIO()
        im.save(buf, 'JPEG', quality=85)
        data = buf.getvalue()
    except Exception:                                        # noqa: BLE001
        return ''
    name = _h.sha1(data).hexdigest()[:20] + '.jpg'
    os.makedirs(LQF_MEDIA, exist_ok=True)
    with open(os.path.join(LQF_MEDIA, name), 'wb') as f:
        f.write(data)
    return name


def _lqf_ai_recognize(data, base, lib):
    """AI 识图（通义视觉，复用已有 Key）→ (名称, 分类, 积分, 把握, 图标)。没配 / 失败：用文件名在素材库里找。"""
    name, conf = base or '新商品', 0.3
    try:
        import base64
        ok, txt = _ai_call_vision(base64.b64encode(data).decode(), '这是一张孩子奖励用的商品照片。只回 JSON：{"name":"商品中文名（简短）","category":"stationery|snack|toy|privilege|book","confidence":0~1}')
        if ok:
            m = re.search(r'\{.*\}', txt or '', re.S)
            js = json.loads(m.group(0)) if m else {}
            if js.get('name'):
                name, conf = str(js['name'])[:40], float(js.get('confidence') or 0.7)
    except Exception:                                        # noqa: BLE001
        _swallow()
    g, gc = LQP2.guess_from_name(name, lib)
    if g is not None and gc >= 0.5:
        return name if conf >= 0.6 else g['name'], g['category'], int(g['price']), max(conf if conf >= 0.6 else 0, gc), g['icon']
    return name, 'stationery', 80, min(conf, 0.6), '🎁'


def _ai_call_vision(b64, prompt):
    """通义视觉识图（复用家庭答题「AI 改作业」配的看图 Key，记进 AI 用量与费用）。没配返回 (False, '')。"""
    cfg = _lq_hw_cfg()
    if cfg is None:
        return False, ''
    content = [{'type': 'text', 'text': prompt}, {'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + b64}}]
    try:
        ok, text, _r, _a = _lq_ai_call([{'role': 'user', 'content': content}], 300, cfg, 40, '商城识图')
        return ok, text
    except Exception:                                        # noqa: BLE001
        return False, ''


def _lqf_export(title, head, rows):
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = title[:30]
    ws.append(head)
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = PatternFill('solid', fgColor='EEF2F7')
    for r in rows:
        ws.append(r)
    for i, h in enumerate(head, 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = max(10, min(40, len(str(h)) * 2 + 6))
    ws.freeze_panes = 'A2'
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name='%s-%s.xlsx' % (title, get_local_now().strftime('%Y%m%d')),
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


@app.route('/family-quiz/shop/library')
@login_required
def lqf_shop_library():
    _lqf_guard('view')
    cat, q = request.args.get('category') or '', (request.args.get('q') or '').strip()
    rows = [x for x in LQP2.library() if (not cat or x['category'] == cat) and (not q or q in x['name'])]
    have = {i.name for i in ShopItem.query.filter_by(owner_id=_lqf_owner()).all()}
    return jsonify(ok=True, items=[dict(x, have=x['name'] in have, cat_label=LQP2.CATEGORY_LABEL.get(x['category'], '')) for x in rows])


LQP2_MANUAL = """家庭打卡是「家庭答题」下面的独立模块：孩子每完成一项学习 / 运动打卡，就得到宠物物资（粮食、玩具、书本、肥皂、经验），给自己的电子宠物喂食、陪玩，宠物随打卡长大；不打卡宠物会饿、会生病、停止成长，但永远不会死。积分体系不变，两套并行：积分还能在商城里换学习用品、零食、家庭特权、电脑时长和宠物装扮。

## 在哪里
2026-10-24 起放在侧栏「家庭答题」组里（数据本来就和家庭答题、电脑端互通），三个页面，权限分开（系统设置 → 权限模板 →「家庭教育」分组）；只有家庭打卡权限、没有家庭答题权限的账号，侧栏仍单独显示「家庭打卡」：
- **打卡宠物**（lqfam.view 查看 / lqfam.pet 管理）：两个孩子的宠物看板、好表现点评、请假与补签、电脑停用提前解除、宠物墙、宠物设置
- **打卡商城**（lqfam.shop 管理）：待兑换、待购买（心愿）、商品、待上架、电脑时长券、心愿与储蓄罐、商城设置
- **宠物报表**（lqfam.report）：8 张宠物与兑换报表 + 指标卡

孩子端不登录 CRM：iPad / 手机打开「宠物 → 宠物墙与孩子端」里的链接（添加到主屏幕像 App 一样用）；孩子电脑的锁屏界面（电脑端 2.61 起）有宠物、时长券按钮，答完题也会弹出这次得到的物资；电脑端 2.62 起「🐾 宠物」「🛍 商城」「📦 我的兑换」分开进，解锁后右边还有宠物悬浮球；2.63 起 Windows 锁屏背景也换成宠物、锁屏界面能看到宠物；2.64 起多块显示器各自一张壁纸。

## 家长要做什么
基本不用做。第一次打开自动开好：打卡产出、商品（20 种学习用品、15 种零食、6 种家庭特权、3 种电脑时长券，都带图和库存）、好表现 7 项都按默认值。家长只在这几种时候动手：
1. 东西给到孩子后，在「商城 → 待兑换」勾选「已兑换」（可一次勾多单）；不同意点「撤销」（积分和库存自动退回）
2. 心愿订单买好后点「已购买」
3. 孩子生病：「宠物 → 请假」（这几天宠物不掉状态、连续打卡不断、不计电脑停用）
4. 想表扬作业、家务这些系统采集不到的：「宠物 → 看板」点一下好表现按钮
每天 20:30 会在提醒中心收到一条「家庭打卡日报」：谁还没打卡、待兑换 / 待购买、待补货、异常。

## 规则要点
- 打卡 → 物资：锁屏答题 ≥90 分粮食 ×3、80–89 ×2、70–79 ×1、<70 只给经验；单元测大餐 + ≥90 分进化石；运动玩具；英语跟读玩具 + 书本；看课书本；家长自定义打卡肥皂。同一来源每天只按最高分算一次，更高分补差；重复提交、离线补发不重复发
- 每天 0 点结算：饱食 -30、心情 -25、智慧 -20、清洁 -20（只在开放日；请假、节假日不算）；连续没打卡 1 天饥饿、2–3 天生病（经验减半，当天打 2 项治好）、4 天以上停止成长（治好后再连续 2 天恢复）
- 连续不打卡电脑停用：3–4 天停 2 天、5–6 天停 4 天……停用期间答完题不解锁，但学习功能照常，时长券不能用；家长可一键提前解除
- 电脑时长券：10 / 20 / 30 分钟（100 / 180 / 250 积分）；两次间隔 ≥30 分钟、每天 ≤2 次、累计 ≤30 分钟、每周最多换 5 张、08:00–20:30 可用、7 天有效期过期退分；只算电脑解锁着的时间，改系统时间、断网都不能多用；家长可远程提前结束 / 延长
- 零食：每天最多 2 件，「甜食」「零食」每周合计 5 件，19:30 以后不能换甜食；健康零食九折
- 实物：同一孩子同一件 7 天内不能重复兑（待兑换期间也不能再下同款）；库存为 0 显示「已兑完」，孩子可以点「我还想要」
- 好表现：每项每天 1 次，点评经验每天合计 ≤60；孩子自己申请默认自动发放，24 小时内可撤销，同一项被撤销 2 次后改为要家长确认
- 宠物墙：客厅电视 / 闲置 iPad 打开宠物墙网址，输入绑定码，只看不操作；不显示排名、不比较积分；22:00 后自动暗屏

## 二期新增
- **进化**：主宠 Lv25、背包里有进化石（单元测 90 分以上得）就能进化；进化方向按近 30 天打卡构成自动决定（答题多 → 学者型、运动多 → 活力型、英语多 → 歌唱型）
- **成就徽章墙**：预置 30 枚（第一次满分、连续 7 / 30 / 100 天、运动 50 次、第一次进化……），达到就自动颁发
- **错题复习喂宠**：错题本里的题隔天重做答对，宠物得「智慧果」+ 经验（每天最多 5 次）
- **每周成长报告**：每周日 21:00 自动生成，进提醒中心；孩子端是宠物写的「宠物日记」；「宠物 → 成长报告」可随时预览
- **节日与生日**：元旦、春节、元宵、劳动节、儿童节、端午、开学、教师节、中秋、国庆、冬至（圣诞、万圣默认关）；节前 7 天预告，节日当天及前后 3 天打卡送当年限定装扮、经验翻倍；在「宠物设置」填孩子生日，生日当天也有限定装扮
- **假期模式**：寒暑假每天都算开放日，孩子端换成「假期冒险」主题（默认暑假 7/5–8/31、寒假春节前后各 16 天，可改）
- **宠物屋家具**：30 款家具用积分换，摆在小窝 / 地毯 / 左右 / 墙上
- **串门**：去兄弟姐妹家看看 TA 的宠物，每天送一颗爱心（对方宠物心情 +5），不比较、不排名
- **AI 台词**：宠物每天按当天的打卡用 AI 说一句话（只夸具体行为，过儿童安全过滤），每月上限默认 20 元，超了或没配 AI 自动用鼓励语库

## 三期新增
- **宠物图鉴**：孩子端「📖 图鉴」—— 32 个物种（没解锁的显示剪影）、装扮 / 玩具 / 家具 / 房间 / 音效包收集度、节日收藏（过了年的进「往年收藏」）、纪念相框
- **纪念相框**：第一次孵化、连续打卡 30 / 100 天、宠物满级、进化、每年生日，自动得到一张方形相框图，孩子点「保存」下载
- **更多物种**：新增小刺猬、小松鼠、小鹿、小猴（普通）、小海獭、小狮子（稀有）、鲲、九尾狐（神兽），共 32 个
- **节日更丰富**：每个节日 3–5 款限定装扮 + 一套当年的节日音效（节日期间自动启用，过完节换回孩子自己选的）；节日期间每天第一次打卡送节日物资（春节红包粮、元宵汤圆、端午粽子、中秋月饼、冬至饺子、生日蛋糕……）
- **孩子自己选声音**：孩子端「🔊 声音」—— 叫声风格（原声 / 卡通 / 萌化，Lv5 解锁）、说话音色 4 种、升级音 4 种、12 个音效主题包（森林免费，其余积分换；连续 14 天送「节日」、30 天送「魔法」），先试听、选好立即生效；音量、静音
- **难度自动调节**：每天看近 7 个开放日按你设的有效打卡规则完成了几天，低于 50% 自动放宽为「完成任意 1 项就算有效」，回到 80% 以上恢复，都会发提醒；「宠物设置 → 自动调节」可关
- **商城价格自动校准**：每月 1 日按孩子近 4 周平均每天积分重新给预置商品定价（文具约 1–3 天、课外书约 1 周能换到）；你手动改过价的商品、电脑时长券不动；也可点「现在校准」
- **节日更完整**：每个节日还有节日宠物屋 / 电脑壁纸（节日期间自动换上）和一个节日任务（如春节「每天背一首新年古诗」，做够次数再送任务限定装扮）；「期末考试结束」在宠物设置里填日期；「近期节日主题预览」里可以提前「换一套」
- **壁纸样式**：宠物屋、今日任务卡（Lv3）、宠物大图（Lv5）、成就徽章墙（Lv10），孩子在「🖼 壁纸」里自己选，电脑壁纸几秒内跟着换
- **场景声音**：宠物饿了 / 生病会委屈地叫（每小时最多一次），病好了开心地叫并说「我好啦，谢谢你！」；每次叫法略有不同
- **实时**：打卡、点评、兑换、换装后孩子端网页和电脑壁纸 1 秒左右就变（服务器有变化马上通知）
- **宠物说话**：用通义语音合成（孩子选的音色：软萌 / 活泼 / 憨厚 / 沉稳），同一句只合成一次，计入「AI 台词每月上限」；没配或超额自动用浏览器语音；幼儿模式第一次会语音引导「点一下苹果，喂给 TA 吃」
- **运动打卡**：计数结束后宠物在右下角跟着跳一次绳 / 拍一次球；难度放宽期间运动目标自动降到 7 成
- **英语跟读录音时**宠物不出声，录完再补播
- **节日宠物屋背景**：节前 30 天用通义万相自动画一张（和往年同节日比对，太像重画；每个节日 ≤ 20 元、全年 ≤ 200 元，超了用模板配色），「近期节日主题预览」里能看图、点「现在生成」
- **小程序推送**：日报、心愿、兑换、连续打卡、每周成长报告等提醒同时推到家长的 CRM 小程序（「🐾 家庭打卡」通知会话）；报表多了同比（去年同期）
- **电脑端（LockQuiz 2.62）**：锁屏名字下面「🐾 宠物」「🛍 商城」「📦 我的兑换」分开进；答完题的宠物弹层按孩子选的声音出声（休息时间不出声）；解锁后右边有宠物悬浮球，点开就是宠物 / 商城 / 我的兑换（宠物设置里可关）

[[shot:lqf_pet]]
[[shot:lqf_shop]]
[[shot:lqf_report]]
"""


# ═══════════════ 报表（家庭打卡 › 报表：8 张宠物与兑换报表 + 指标卡）═══════════════
LQF_REPORTS = [(1, '宠物总览', 'bi-emoji-smile'), (2, '宠物成长与状态', 'bi-graph-up'), (3, '宠物解锁与装扮', 'bi-stars'),
               (4, '商品兑换汇总', 'bi-bag-check'), (5, '兑换订单明细', 'bi-receipt'), (6, '库存与补货', 'bi-box-seam'),
               (7, '电脑时长券', 'bi-clock-history'), (8, '积分消耗去向', 'bi-pie-chart')]
_ORDER_ST = {'pending': '待发放', 'delivered': '已兑换', 'rejected': '已撤销', 'to_buy': '待购买', 'bought': '已购买', 'received': '已收到',
             'cancelled': '已撤销', 'done': '已到账', 'revoked': '已撤销'}


def _lqf_period():
    """时间口径：默认近 30 天；按日 / 周 / 月 / 自定义；同时给出上一期（环比）。"""
    today = _pet_today()
    p = request.args.get('p') or '30'
    try:
        d0 = datetime.strptime(request.args.get('d0') or '', '%Y-%m-%d').date()
        d1 = datetime.strptime(request.args.get('d1') or '', '%Y-%m-%d').date()
        p = 'custom'
    except ValueError:
        if p == '7':
            d0, d1 = today - timedelta(days=6), today
        elif p == 'month':
            d0, d1 = today.replace(day=1), today
        elif p == 'lastmonth':
            d1 = today.replace(day=1) - timedelta(days=1)
            d0 = d1.replace(day=1)
        else:
            p, d0, d1 = '30', today - timedelta(days=29), today
    span = (d1 - d0).days + 1
    return p, d0, d1, d0 - timedelta(days=span), d0 - timedelta(days=1)


def _lqf_report_rows(oid, r, kid_id, d0, d1):
    """→ (表头, 行, 合计行 or None, 图表数据 or None)。行里第一个元素可以是 dict（带下钻链接）。"""
    kids = [k for k in _pet_kids(oid) if not kid_id or k.id == kid_id]
    kn = {k.id: k.name for k in kids}
    kids_ids = list(kn) or [0]
    t0, t1 = datetime.combine(d0, datetime.min.time()), datetime.combine(d1 + timedelta(days=1), datetime.min.time())
    ds0, ds1 = d0.isoformat(), d1.isoformat()
    if r == 1:
        head = ['孩子', '宠物', '物种', '档位', '主宠', '等级', '经验', '成长阶段', '进化方向', '当前状态', '饱食', '心情', '智慧', '清洁', '获得方式', '领养时间']
        rows = []
        for p in Pet.query.filter(Pet.kid_id.in_(kids_ids)).order_by(Pet.kid_id, Pet.is_main.desc(), Pet.id).all():
            sp = LQP2.species(p.species)
            rows.append([kn.get(p.kid_id, ''), p.name, sp['name'], LQP2.TIER_LABEL[sp['tier']], '是' if p.is_main else '', p.level, p.exp,
                         LQP2.STAGE_LABEL[LQP2.stage_of(p.level or 1, p.hatched, p.evolved)], LQP2.EVO_DIR.get(p.evo_dir or '', '—'),
                         LQP2.STATE_LABEL.get(p.state or 'normal'), p.satiety, p.mood, p.wisdom, p.clean,
                         {'choose': '首次选择', 'streak': '连续打卡', 'level': '等级', 'points': '积分兑换', 'myth': '神兽解锁'}.get(p.unlocked_by, p.unlocked_by),
                         p.created_at.strftime('%Y-%m-%d') if p.created_at else ''])
        return head, rows, None, None
    if r == 2:
        head = ['孩子', '日期', '等级', '当日经验', '状态', '有效打卡', '请假', '喂食', '陪玩', '获得物资', '使用物资', '电脑停用']
        rows, chart = [], {}
        stats = PetDailyStat.query.filter(PetDailyStat.kid_id.in_(kids_ids), PetDailyStat.day >= ds0, PetDailyStat.day <= ds1).order_by(PetDailyStat.kid_id, PetDailyStat.day).all()
        expd = {(k, d): int(n or 0) for k, d, n in db.session.query(PetEvent.kid_id, PetEvent.day, db.func.sum(PetEvent.exp)).filter(
            PetEvent.kid_id.in_(kids_ids), PetEvent.day >= ds0, PetEvent.day <= ds1, PetEvent.status == 'granted').group_by(PetEvent.kid_id, PetEvent.day).all()}
        cnt = {'hungry': 0, 'sick': 0, 'stunted': 0}

        def fmt(js):
            try:
                return '、'.join('%s×%s' % (LQP2.ITEMS.get(k, {}).get('name', k), v) for k, v in (json.loads(js or '{}') or {}).items())
            except ValueError:
                return ''
        for s in stats:
            if s.pet_state in cnt:
                cnt[s.pet_state] += 1
            rows.append([kn.get(s.kid_id, ''), s.day, s.pet_level, expd.get((s.kid_id, s.day), 0), LQP2.STATE_LABEL.get(s.pet_state or 'normal', ''),
                         '✓' if s.valid_day else '', '请假' if s.leave_day else '', s.feed_n, s.play_n, fmt(s.items_in_json), fmt(s.items_used_json),
                         '停用' if s.pc_banned else ''])
            chart.setdefault(kn.get(s.kid_id, ''), []).append([s.day[5:], s.pet_level or 0])
        tot = ['合计', '%d 天' % len(rows), '', sum(x[3] for x in rows), '饥饿 %d / 生病 %d / 停止成长 %d 天' % (cnt['hungry'], cnt['sick'], cnt['stunted']),
               sum(1 for x in rows if x[5]), sum(1 for x in rows if x[6]), sum(x[7] for x in rows), sum(x[8] for x in rows), '', '', sum(1 for x in rows if x[11])]
        return head, rows, tot, {'type': 'line', 'series': chart, 'title': '等级曲线'}
    if r == 3:
        head = ['孩子', '拥有宠物（普通 / 稀有 / 神兽）', '图鉴完成度', '装扮', '收藏玩具', '房间', '家具', '声音包 / 音色', '纪念相框', '节日限定收集', '徽章', '装扮兑换次数', '装扮花费积分', '里程碑限定', '解锁记录']
        rows = []
        for k in kids:
            ps = Pet.query.filter_by(kid_id=k.id).all()
            tiers = {'normal': 0, 'rare': 0, 'myth': 0}
            for p in ps:
                tiers[LQP2.species(p.species)['tier']] += 1
            ws = PetWardrobe.query.filter_by(kid_id=k.id).all()
            od = ShopOrder.query.filter(ShopOrder.kid_id == k.id, ShopOrder.category == 'pet_decor', ShopOrder.status == 'done',
                                        ShopOrder.created_at >= t0, ShopOrder.created_at < t1).all()
            unl = '；'.join('%s %s（%s）' % (p.created_at.strftime('%m-%d') if p.created_at else '', LQP2.species(p.species)['name'],
                                             {'choose': '选择', 'streak': '连续打卡', 'level': '等级', 'points': '积分', 'myth': '神兽'}.get(p.unlocked_by, p.unlocked_by)) for p in ps)
            rows.append([k.name, '%d / %d / %d' % (tiers['normal'], tiers['rare'], tiers['myth']), '%d%%' % (100 * len(ps) // len(LQP2.SPECIES)),
                         '%d / %d' % (sum(1 for w in ws if w.kind == 'deco'), len(LQP2.DECOS)), '%d / %d' % (sum(1 for w in ws if w.kind == 'toy'), len(LQP2.COLLECT_TOYS)),
                         '%d / %d' % (sum(1 for w in ws if w.kind == 'room') + 1, len(LQP2.ROOMS)),
                         '%d / %d' % (sum(1 for w in ws if w.kind == 'furn'), len(LQP2.FURNITURE)),
                         '%d / %d' % (sum(1 for w in ws if w.kind == 'sound' and not (w.code or '').startswith('sf_')) + 2, len(LQP2.SOUND_PACKS) + len(LQP2.TIMBRES)),   # 森林包、软萌音色默认就有
                         len(_pet_frames(k, ps)),
                         '、'.join(LQP2.deco_info(w.code)['name'] for w in ws if (w.code or '').startswith('fs_') and LQP2.deco_info(w.code)) or '—',
                         '%d / %d' % (PetBadge.query.filter_by(kid_id=k.id).count(), len(LQP2.BADGES)), len(od), sum(int(o.points or 0) for o in od),
                         '、'.join(LQP2.DECO[w.code]['name'] for w in ws if w.code in LQP2.DECO and LQP2.DECO[w.code].get('milestone')) or '—', unl])
        return head, rows, None, None
    if r == 4:
        head = ['月份', '分类', '商品', '孩子', '兑换次数', '消耗积分', '撤销次数']
        agg = {}
        for o in ShopOrder.query.filter(ShopOrder.kid_id.in_(kids_ids), ShopOrder.created_at >= t0, ShopOrder.created_at < t1).all():
            key = (o.created_at.strftime('%Y-%m'), LQP2.CATEGORY_LABEL.get(o.category, '心愿' if o.category == 'wish' else '宠物' if o.category == 'pet' else o.category), o.name, kn.get(o.kid_id, ''))
            a = agg.setdefault(key, [0, 0, 0])
            if o.status in ('rejected', 'cancelled', 'revoked'):
                a[2] += 1
            else:
                a[0] += 1
                a[1] += int(o.points or 0)
        rows = [list(k) + v for k, v in sorted(agg.items(), key=lambda kv: (-kv[1][0], kv[0]))]
        bycat = {}
        for row in rows:
            bycat[row[1]] = bycat.get(row[1], 0) + row[5]
        tot = ['合计', '', '%d 种' % len(rows), '', sum(x[4] for x in rows), sum(x[5] for x in rows), sum(x[6] for x in rows)]
        return head, rows, tot, {'type': 'bar', 'data': sorted(bycat.items(), key=lambda x: -x[1]), 'title': '分类消耗积分占比'}
    if r == 5:
        head = ['单号', '孩子', '类型', '商品', '积分', '状态', '下单时间', '完成时间', '经手']
        st = request.args.get('st') or ''
        q = ShopOrder.query.filter(ShopOrder.kid_id.in_(kids_ids))
        if st == 'todo':
            q = q.filter(ShopOrder.status.in_(('pending', 'to_buy')))
        else:
            q = q.filter(ShopOrder.created_at >= t0, ShopOrder.created_at < t1)
            if st:
                q = q.filter(ShopOrder.status == st)
        if request.args.get('item'):
            q = q.filter(ShopOrder.name == request.args.get('item'))
        users = {u.id: u.username for u in User.query.all()}
        rows = [[o.id, kn.get(o.kid_id, ''), {'normal': '实物', 'wish': '心愿', 'virtual': '虚拟'}.get(o.type, o.type), o.name, o.points,
                 _ORDER_ST.get(o.status, o.status), o.created_at.strftime('%Y-%m-%d %H:%M') if o.created_at else '',
                 o.handled_at.strftime('%Y-%m-%d %H:%M') if o.handled_at else '', users.get(o.handled_by_id, '')] for o in q.order_by(ShopOrder.id.desc()).limit(2000).all()]
        return head, rows, ['合计', '%d 单' % len(rows), '', '', sum(int(x[4] or 0) for x in rows), '', '', '', ''], None
    if r == 6:
        head = ['商品', '分类', '剩余库存', '原库存', '状态', '缺货次数', '「我还想要」', '限量款', '自动补货', '本期兑换']
        sold = dict(db.session.query(ShopOrder.item_id, db.func.count(ShopOrder.id)).filter(
            ShopOrder.owner_id == oid, ShopOrder.created_at >= t0, ShopOrder.created_at < t1,
            ShopOrder.status.notin_(('rejected', 'cancelled', 'revoked'))).group_by(ShopOrder.item_id).all())
        rows = []
        for it in ShopItem.query.filter(ShopItem.owner_id == oid, ShopItem.stock.isnot(None)).order_by(ShopItem.stock, ShopItem.id).all():
            stt = '已兑完' if it.stock <= 0 else ('待补货' if it.stock <= 1 else '正常')
            rows.append([it.name, LQP2.CATEGORY_LABEL.get(it.category, it.category), it.stock, it.stock_initial if it.stock_initial is not None else '', stt,
                         it.out_count or 0, it.want_count or 0, '是' if it.limited else '', '是' if it.auto_restock else '', sold.get(it.id, 0)])
        return head, rows, None, None
    if r == 7:
        head = ['孩子', '日期', '兑换张数', '实际使用分钟', '使用次数', '远程结束', '延长分钟', '过期退回', '异常']
        rows, chart = [], {}
        for k in kids:
            d = d0
            while d <= d1:
                a, b = datetime.combine(d, datetime.min.time()), datetime.combine(d + timedelta(days=1), datetime.min.time())
                bought = ShopOrder.query.filter(ShopOrder.kid_id == k.id, ShopOrder.category == 'pc_time', ShopOrder.created_at >= a, ShopOrder.created_at < b).count()
                logs = PcTimeLog.query.join(PcTimeVoucher, PcTimeVoucher.id == PcTimeLog.voucher_id).filter(PcTimeVoucher.kid_id == k.id, PcTimeLog.at >= a, PcTimeLog.at < b).all()
                secs = 0
                for l in logs:
                    if l.event in ('heartbeat', 'finish'):
                        try:
                            secs += int((l.detail or '0').split(':')[0])
                        except ValueError:
                            pass
                ext = 0
                for l in logs:
                    if l.event == 'extend':
                        m = re.search(r'延长 (\d+)', l.detail or '')
                        ext += int(m.group(1)) if m else 0
                exp = PcTimeVoucher.query.filter(PcTimeVoucher.kid_id == k.id, PcTimeVoucher.status == 'expired_refunded',
                                                 PcTimeVoucher.expires_at >= a, PcTimeVoucher.expires_at < b).count()
                row = [k.name, d.isoformat(), bought, secs // 60, sum(1 for l in logs if l.event == 'start'), sum(1 for l in logs if l.event == 'remote_end'),
                       ext, exp, sum(1 for l in logs if l.event == 'anomaly')]
                if any(row[2:]):
                    rows.append(row)
                if d > d1 - timedelta(days=7):
                    chart.setdefault(k.name, []).append([d.isoformat()[5:], secs // 60])
                d += timedelta(days=1)
        unused = sum(max(0, v.minutes + int(v.extended_minutes or 0) - int(v.used_seconds or 0) // 60)
                     for v in PcTimeVoucher.query.filter(PcTimeVoucher.kid_id.in_(kids_ids), PcTimeVoucher.status.in_(('unused', 'paused'))).all())
        tot = ['合计', '剩余未用 %d 分钟' % unused, sum(x[2] for x in rows), sum(x[3] for x in rows), sum(x[4] for x in rows), sum(x[5] for x in rows),
               sum(x[6] for x in rows), sum(x[7] for x in rows), sum(x[8] for x in rows)]
        return head, rows, tot, {'type': 'bars', 'series': chart, 'title': '近 7 天使用分钟'}
    if r == 8:
        cats = ['宠物装扮', '学习用品', '零食', '家庭特权', '心愿', '时长券', '宠物', '玩具', '礼物', '其他']
        head = ['孩子', '月份'] + cats + ['合计']
        agg = {}
        for o in ShopOrder.query.filter(ShopOrder.kid_id.in_(kids_ids), ShopOrder.created_at >= t0, ShopOrder.created_at < t1,
                                        ShopOrder.status.notin_(('rejected', 'cancelled', 'revoked'))).all():
            key = (kn.get(o.kid_id, ''), o.created_at.strftime('%Y-%m'))
            a = agg.setdefault(key, {c: 0 for c in cats})
            a[_PET_OUT_KIND.get(o.category, '其他')] = a.get(_PET_OUT_KIND.get(o.category, '其他'), 0) + int(o.points or 0)
        rows = [[k[0], k[1]] + [v[c] for c in cats] + [sum(v.values())] for k, v in sorted(agg.items())]
        tots = [sum(row[2 + i] for row in rows) for i in range(len(cats))]
        return head, rows, ['合计', ''] + tots + [sum(tots)], {'type': 'bar', 'data': [(c, t) for c, t in zip(cats, tots) if t], 'title': '消耗占比'}
    return [], [], None, None


@app.route('/family-quiz/admin/report')
@login_required
def lqf_report():
    _lqf_guard('view')
    if not _lqf_can('report'):
        abort(403)
    oid = _lqf_owner()
    r = request.args.get('r', type=int) or 0
    kid_id = request.args.get('kid', type=int) or 0
    p, d0, d1, pd0, pd1 = _lqf_period()
    kids = _pet_kids(oid)
    for k in kids:                                            # 先把今天的汇总刷一下（报表读汇总表）
        try:
            _pet_daily_stat(k, _pet_today().isoformat())
        except Exception:                                    # noqa: BLE001
            db.session.rollback()
    db.session.commit()
    # 指标卡：每个孩子的主宠等级、本月兑换次数、待购买订单数、缺货商品数（点卡片跳到对应报表）
    m0 = datetime.combine(_pet_today().replace(day=1), datetime.min.time())
    kpi = []
    for k in kids:
        pm = _pet_main(k.id)
        kpi.append({'kid': k, 'level': pm.level if pm else 0, 'pet': pm.name if pm else '—',
                    'month_orders': ShopOrder.query.filter(ShopOrder.kid_id == k.id, ShopOrder.created_at >= m0,
                                                           ShopOrder.status.notin_(('rejected', 'cancelled', 'revoked'))).count()})
    todo = ShopOrder.query.filter(ShopOrder.owner_id == oid, ShopOrder.status.in_(('pending', 'to_buy'))).count()
    out = ShopItem.query.filter(ShopItem.owner_id == oid, ShopItem.on_sale == True, ShopItem.stock.isnot(None), ShopItem.stock <= 0).count()   # noqa: E712
    head, rows, tot, chart, cmp_ = [], [], None, None, None
    if r:
        head, rows, tot, chart = _lqf_report_rows(oid, r, kid_id, d0, d1)
        if r in (4, 7, 8) and tot:                             # 环比：上一期同口径合计
            _h2, _r2, tot2, _c2 = _lqf_report_rows(oid, r, kid_id, pd0, pd1)
            idx = {4: 5, 7: 3, 8: len(head) - 1}[r]
            try:
                a, b = float(tot[idx] or 0), float((tot2 or [0] * len(head))[idx] or 0)
                cmp_ = {'label': head[idx], 'now': int(a), 'prev': int(b), 'pct': (round((a - b) * 100.0 / b) if b else None)}
                _h3, _r3, tot3, _c3 = _lqf_report_rows(oid, r, kid_id, _lqf_year_ago(d0), _lqf_year_ago(d1))   # 同比：去年同期
                y = float((tot3 or [0] * len(head))[idx] or 0)
                cmp_.update(ly=int(y), yoy=(round((a - y) * 100.0 / y) if y else None))
            except (TypeError, ValueError, IndexError):
                cmp_ = None
        if request.args.get('export'):
            return _lqf_export(dict((x[0], x[1]) for x in LQF_REPORTS)[r], head, rows + ([tot] if tot else []))
    return render_template('lqfam/report.html', reports=LQF_REPORTS, r=r, head=head, rows=rows, tot=tot, chart=chart, cmp=cmp_,
                           kids=kids, kid_id=kid_id, p=p, d0=d0, d1=d1, kpi=kpi, todo=todo, out=out,
                           title=dict((x[0], x[1]) for x in LQF_REPORTS).get(r, '报表'), st=request.args.get('st') or '')


# ═══════════════ 家长日报（20:30 合并成一条）═══════════════
def _lqf_daily_report(oid):
    """未打卡提醒、兑换与心愿订单、待补货、异常汇总；请假日不提醒打卡。返回文字（同时写进提醒中心）。"""
    today = _pet_today()
    lines = []
    for kid in _pet_kids(oid):
        open_, why = _pet_day_kind(kid, today)
        st = _pet_streak(kid)
        if open_ and not _pet_is_valid_day(kid.id, today.isoformat(), _pet_cfg(oid)):
            lines.append('· %s 今天还没打卡%s' % (kid.name, '（明天再不打卡，电脑要停用 2 天）' if int(st.missed or 0) == 1 else ''))
        elif not open_ and why == '请假':
            pass
        else:
            lines.append('· %s 今天已打卡，连续 %d 天' % (kid.name, int(st.current or 0)))
    pend = ShopOrder.query.filter_by(owner_id=oid, status='pending').all()
    if pend:
        old = [o for o in pend if o.created_at and (get_local_now() - o.created_at).days >= 3]
        lines.append('· 待兑换 %d 单%s' % (len(pend), '（其中 %d 单超过 3 天没勾选）' % len(old) if old else ''))
    tb = ShopOrder.query.filter_by(owner_id=oid, status='to_buy').count()
    if tb:
        lines.append('· 心愿订单待购买 %d 单' % tb)
    low = ShopItem.query.filter(ShopItem.owner_id == oid, ShopItem.on_sale == True, ShopItem.stock.isnot(None), ShopItem.stock <= 1).all()   # noqa: E712
    if low:
        lines.append('· 待补货：%s' % '、'.join('%s（%s）' % (i.name, '已兑完' if i.stock <= 0 else '剩 1 件') for i in low[:8]))
    want = ShopItem.query.filter(ShopItem.owner_id == oid, ShopItem.want_count > 0, ShopItem.stock <= 0).all()
    if want:
        lines.append('· 孩子还想要：%s' % '、'.join('%s ×%d' % (i.name, i.want_count) for i in want[:6]))
    an = PcTimeLog.query.filter(PcTimeLog.owner_id == oid, PcTimeLog.event == 'anomaly', PcTimeLog.at >= datetime.combine(today, datetime.min.time())).count()
    if an:
        lines.append('· 电脑时长券异常 %d 次（断网补报 / 改系统时间），看「家庭打卡 → 商城 → 时长券」' % an)
    pr = PraiseLog.query.filter(PraiseLog.owner_id == oid, PraiseLog.by_kid == True, PraiseLog.day == today.isoformat()).all()   # noqa: E712
    if pr:
        lines.append('· 孩子自己申请的好表现 %d 条（已自动发放，24 小时内可撤销）' % len(pr))
    return '\n'.join(lines)


def _lqf_daily_report_tick():
    now = get_local_now()
    for oid in [x[0] for x in db.session.query(Pet.owner_id).distinct().all()]:
        cfg = _pet_cfg(oid)
        if now.strftime('%H:%M') < str(cfg.get('daily_report') or '20:30'):
            continue
        got = {}
        setting_json_update('lqpet_daily:%d' % oid, lambda d_, _k=now.strftime('%Y-%m-%d'): got.update(first=d_.get('day') != _k) or d_.update(day=_k))
        if got.get('first'):
            txt = _lqf_daily_report(oid)
            if txt:
                _pet_remind(oid, '🐾 家庭打卡日报 %s' % now.strftime('%m-%d'), txt)
                db.session.commit()


# ═══════════════ 打卡来源接入（各模块只加一行；放到请求结束后发，不影响原来的提交）═══════════════
def _pet_defer(owner_id, member, source, source_id, **kw):
    if has_request_context():
        q = getattr(g, '_pet_q', None)
        if q is None:
            q = g._pet_q = []
        q.append((owner_id, member, source, source_id, kw))
        return
    pet_award(owner_id, member, source, source_id, **kw)


@app.after_request
def _pet_flush_deferred(resp):
    q = getattr(g, '_pet_q', None) if has_request_context() else None
    if q:
        g._pet_q = []
        for owner_id, member, source, source_id, kw in q:
            pet_award(owner_id, member, source, source_id, **kw)
    return resp


def _pet_from_quiz(rec):
    """锁屏答题入库（_lq_award）→ 宠物物资。按 设备+时间+成员 当幂等键（重复上传不重复发）。"""
    if rec.result != '通过' or not rec.member or rec.score is None:
        return
    prev = LqRecord.query.filter(LqRecord.owner_id == rec.owner_id, LqRecord.member == rec.member, LqRecord.score.isnot(None),
                                 LqRecord.rec_time < rec.rec_time, LqRecord.result == '通过').order_by(LqRecord.rec_time.desc()).first()
    _pet_defer(rec.owner_id, rec.member, 'quiz', 'quiz:%s:%s:%s' % (rec.device_id, rec.rec_time, rec.member)[:64], score=rec.score,
               day=(rec.rec_time or '')[:10] or None, meta={'prev_score': prev.score if prev else None})


def _pet_from_checkin(ck):
    kind = {'sport': 'sport', 'read_en': 'english', 'dictation': 'english', 'dict_cn': 'reading', 'read_cn': 'reading'}.get(ck.kind or '', 'custom')
    score = ck.parent_score if ck.parent_score is not None else ck.score
    _pet_defer(ck.owner_id, ck.member, kind, 'ck:%d' % ck.id, score=score, day=ck.day)


# ═══════════════ 家庭打卡 二期（2026-10-23）：进化 / 徽章墙 / 错题喂宠 / 每周成长报告 / 节日与生日 / 假期 / 宠物屋家具 / AI 台词 ═══════════════
def _pet_fest_cfg(owner_id, cfg=None):
    cfg = cfg or _pet_cfg(owner_id)
    return cfg.get('festivals') or {}, {str(k): v for k, v in (cfg.get('birthdays') or {}).items() if v}


def _pet_festivals(owner_id, kid_id=None, d=None, cfg=None):
    en, bd = _pet_fest_cfg(owner_id, cfg)
    if kid_id is not None:
        bd = {k: v for k, v in bd.items() if str(k) == str(kid_id)}
    cfg = cfg or _pet_cfg(owner_id)
    return LQP2.festival_now(d or _pet_today(), en, bd, cfg.get('fest_seeds') or {}, cfg.get('exam_end') or [])


def _pet_fest_task_progress(kid, f, extra_source=None):
    """节日专属任务进度：节日窗口内（前后 3 天）指定来源的打卡次数。extra_source = 正在发放、还没入库的这一次。"""
    t = f.get('task')
    if not t:
        return 0
    fd = datetime.strptime(f['date'], '%Y-%m-%d').date()
    d0, d1 = (fd - timedelta(days=LQP2.FEST_WINDOW)).isoformat(), (fd + timedelta(days=LQP2.FEST_WINDOW)).isoformat()
    n = PetEvent.query.filter(PetEvent.kid_id == kid.id, PetEvent.status == 'granted', PetEvent.source.in_(t['sources']),
                              PetEvent.day >= d0, PetEvent.day <= d1).count()
    return n + (1 if extra_source in t['sources'] else 0)


def _pet_fest_gift(kid, cfg=None, source=None):
    """节日 / 生日期间打卡：送当年的限定装扮（每件只送一次，之后进图鉴「往年收藏」），并返回要不要双倍经验。"""
    active, _up = _pet_festivals(kid.owner_id, kid.id, cfg=cfg)
    got = []
    today = _pet_today().isoformat()
    for f in active:
        for d in f['decos']:
            if _pet_own(kid, d['code'], 'deco', 'festival'):
                got.append(d['name'])
        snd = f.get('sound') or LQP2.fest_sound(f['code'], f['year'])   # 三期：节日限定音效（每年一套，进图鉴往年收藏）
        if _pet_own(kid, snd['code'], 'sound', 'festival'):
            got.append(snd['name'])
        t = f.get('task')                                       # 节日专属任务：做够次数再送 1 件任务限定装扮
        if t and PetWardrobe.query.filter_by(kid_id=kid.id, code=t['deco']['code']).first() is None \
                and _pet_fest_task_progress(kid, f, source) >= t['n'] and _pet_own(kid, t['deco']['code'], 'deco', 'festival'):
            got.append('%s（完成节日任务）' % t['deco']['name'])
        it = LQP2.FEST_ITEM_OF.get(f['code'])                  # 三期：节日物资（红包粮 / 粽子 / 月饼…），每天第一次打卡送 1 份
        if it:
            sid = 'festitem:%d:%s:%s' % (kid.id, f['code'], today)
            if PetEvent.query.filter_by(source_id=sid).first() is None:
                db.session.add(PetEvent(owner_id=kid.owner_id, kid_id=kid.id, source='gift', source_id=sid, day=today,
                                        items_json=json.dumps({it: 1}), exp=0, exp_base=0, note='%s节日物资' % f['name']))
                db.session.flush()
                _pet_inv_add(kid, it, 1)
                got.append(LQP2.ITEMS[it]['name'])
    return got, bool(active), active


def _pet_counts(kid):
    """徽章用的累计数据。"""
    c = {}
    for src, n in db.session.query(PetEvent.source, db.func.count(PetEvent.id)).filter(
            PetEvent.kid_id == kid.id, PetEvent.status == 'granted').group_by(PetEvent.source).all():
        c[src] = int(n)
    c['quiz_full'] = PetEvent.query.filter(PetEvent.kid_id == kid.id, PetEvent.source == 'quiz', PetEvent.score >= 100).count()
    c['quiz90'] = PetEvent.query.filter(PetEvent.kid_id == kid.id, PetEvent.source == 'quiz', PetEvent.score >= 90).count()
    c['exam90'] = PetEvent.query.filter(PetEvent.kid_id == kid.id, PetEvent.source == 'exam', PetEvent.score >= 90).count()
    c['feed'] = PetActionLog.query.filter_by(kid_id=kid.id, action='feed').count()
    pets = Pet.query.filter_by(kid_id=kid.id).all()
    c['level'] = max([p.level or 1 for p in pets] or [0])
    c['evolved'] = sum(1 for p in pets if p.evolved)
    c['rare'] = sum(1 for p in pets if LQP2.species(p.species)['tier'] == 'rare')
    c['myth'] = sum(1 for p in pets if LQP2.species(p.species)['tier'] == 'myth')
    c['wish'] = WishItem.query.filter_by(kid_id=kid.id, status='achieved').count()
    c['saving'] = _saving_bal(kid.id)
    st = db.session.get(PetStreak, kid.id)
    c['streak_best'] = int(st.best or 0) if st else 0
    return c


def _pet_check_badges(kid):
    """自动颁发徽章（已有的不重复）。返回新拿到的徽章名。"""
    have = {b.code for b in PetBadge.query.filter_by(kid_id=kid.id).all()}
    new = LQP2.badges_due(_pet_counts(kid), have)
    for b in new:
        db.session.add(PetBadge(owner_id=kid.owner_id, kid_id=kid.id, code=b[0]))
    if new:
        _pet_bump(kid.id)
        db.session.commit()
    return [b[1] for b in new]


def _pet_evolve(kid):
    """进化：主宠 Lv25 且背包有进化石 → 用掉 1 颗；方向按近 30 天打卡构成自动决定（学者 / 活力 / 歌唱），不用选。"""
    p = _pet_main(kid.id)
    if p is None or not p.hatched:
        raise PetErr('还没有宠物')
    if p.evolved:
        raise PetErr('它已经进化过了')
    if (p.level or 1) < LQP2.EVO_LEVEL:
        raise PetErr('Lv%d 才能进化（现在 Lv%d）' % (LQP2.EVO_LEVEL, p.level or 1))
    inv = PetInventory.query.filter_by(kid_id=kid.id, item='stone').first()
    if inv is None or int(inv.qty or 0) < 1:
        raise PetErr('还需要 1 颗进化石：单元测考 90 分以上就能得到')
    since = (_pet_today() - timedelta(days=30)).isoformat()
    mix = dict(db.session.query(PetEvent.source, db.func.count(PetEvent.id)).filter(
        PetEvent.kid_id == kid.id, PetEvent.day >= since, PetEvent.status == 'granted').group_by(PetEvent.source).all())
    inv.qty = int(inv.qty) - 1
    p.evolved, p.evo_dir = True, LQP2.evolution_dir(mix)
    _pet_log(kid, p, 'evolve', p.evo_dir, {'mix': mix})
    _pet_bump(kid.id)
    db.session.commit()
    _pet_check_badges(kid)
    return p.evo_dir


def _pet_furnish(kid, slot, code):
    """宠物屋摆家具：每个位置放一件（小窝 / 地毯 / 左边 / 右边 / 墙上）。"""
    if slot not in dict(LQP2.ROOM_SLOTS):
        raise PetErr('没有这个位置')
    if code:
        f = LQP2.FURN.get(code)
        if f is None or PetWardrobe.query.filter_by(kid_id=kid.id, code=code).first() is None:
            raise PetErr('还没有这件家具：去「商城 → 宠物装扮 → 家具」换')
        if f['place'] != slot and not (f['place'] in ('left', 'right') and slot in ('left', 'right')):
            raise PetErr('「%s」不能放在%s' % (f['name'], dict(LQP2.ROOM_SLOTS)[slot]))
    cfg = _pet_cfg(kid.owner_id)
    cur = dict((cfg.get('room_items') or {}).get(str(kid.id)) or {})
    if code:
        cur[slot] = code
    else:
        cur.pop(slot, None)
    _pet_cfg_save(kid.owner_id, {'room_items': {str(kid.id): cur}})
    return cur


# —— AI 台词：按当天打卡生成（只夸具体行为、儿童安全过滤），每月有上限，超额 / 没配 / 出错都用鼓励语库 ——
_PET_LINE_BUSY = set()


def _pet_ai_line(kid, srcs, fallback, force=False):
    cfg = _pet_cfg(kid.owner_id)
    if (os.environ.get('OT_REGRESS') or os.environ.get('ORDER_TRACKER_NO_BG')) and not force:
        return fallback                                      # 回归 / 本地自测不去调外部 AI
    if not cfg.get('ai_line', True):
        return fallback
    sig = '%s|%s' % (_pet_today().isoformat(), ','.join('%s%d' % kv for kv in sorted(srcs.items())))
    key = 'lqpet_line:%d' % kid.id
    try:
        c = json.loads(get_setting(key, '') or '{}')
    except ValueError:
        c = {}
    if c.get('sig') == sig:
        return c.get('line') or fallback                     # 这一组打卡已经生成过（或生成失败过）：不重复调
    if c.get('fail_at') and time.time() - float(c['fail_at']) < 1800:
        return fallback                                      # 刚失败过（没配 AI / 出错）：半小时内不再试
    if not srcs or kid.id in _PET_LINE_BUSY:
        return fallback
    month = get_local_now().strftime('%Y-%m')
    try:
        spent = float((json.loads(get_setting('lqpet_ai_spend', '') or '{}') or {}).get(month) or 0)
    except (ValueError, TypeError):
        spent = 0.0
    if spent >= float(cfg.get('ai_month_cap', 20) or 0):
        return fallback                                      # 超过本月上限：自动用鼓励语库
    _PET_LINE_BUSY.add(kid.id)
    pet = _pet_main(kid.id)
    names = '、'.join(LQP2.SOURCE_LABEL.get(k, k) for k in srcs)
    oid, kname, pname = kid.owner_id, kid.name, (pet.name if pet else '小宠物')

    def work():
        try:
            with app.app_context():
                ok, txt = _ai_call([{'role': 'user', 'content': '孩子「%s」今天完成了：%s。你是 TA 的电子宠物「%s」，用一句话（20 个字以内）夸 TA 做的具体事情。'
                                     '不要说聪明、天才之类的评价，不和别人比较，语气可爱。只回这一句话。' % (kname, names, pname)}],
                                   system='你是儿童学习软件里的电子宠物，说话温暖、具体、简短，只夸具体行为。', max_tokens=80, source='lqpet_line')
                line = LQP2.safe_line(txt) if ok else ''
                if ok:
                    setting_json_update('lqpet_ai_spend', lambda d_: d_.__setitem__(month, round(float(d_.get(month) or 0) + 0.002, 4)))
                set_setting(key, json.dumps({'sig': sig, 'line': line} if ok else {'fail_at': time.time()}, ensure_ascii=False))
                if line:
                    st = db.session.get(PetStreak, kid.id)
                    if st is not None:
                        st.ver = int(st.ver or 0) + 1
                        db.session.commit()
        except Exception:                                    # noqa: BLE001
            app.logger.info('[家庭打卡] AI 台词没生成，用鼓励语库')
        finally:
            _PET_LINE_BUSY.discard(kid.id)
    threading.Thread(target=work, daemon=True).start()
    return fallback


# —— 每周成长报告（周日 21:00 后生成；孩子端宠物日记、家长提醒）——
def _pet_weekly_build(kid, monday):
    days = [(monday + timedelta(days=i)).isoformat() for i in range(7)]
    ev = PetEvent.query.filter(PetEvent.kid_id == kid.id, PetEvent.day.in_(days), PetEvent.status == 'granted').all()
    w = {'days': len({e.day for e in ev if e.source in LQP2.CHECKIN_SOURCES})}
    for s in ('quiz', 'sport', 'english', 'lesson', 'reading', 'exam', 'homework', 'praise', 'review'):
        w[s] = sum(1 for e in ev if e.source == s)
    qs = [e.score for e in ev if e.source == 'quiz' and e.score is not None]
    w['quiz_avg'] = int(round(sum(qs) / float(len(qs)))) if qs else None
    d0, d1 = datetime.combine(monday, datetime.min.time()), datetime.combine(monday + timedelta(days=7), datetime.min.time())
    logs = LqPointLog.query.filter(LqPointLog.kid_id == kid.id, LqPointLog.created_at >= d0, LqPointLog.created_at < d1).all()
    w['points_in'] = sum(int(l.delta) for l in logs if (l.delta or 0) > 0)
    w['points_out'] = -sum(int(l.delta) for l in logs if (l.delta or 0) < 0)
    p = _pet_main(kid.id)
    ups = PetActionLog.query.filter(PetActionLog.kid_id == kid.id, PetActionLog.action == 'levelup', PetActionLog.created_at >= d0, PetActionLog.created_at < d1).count()
    w['level_up'], w['level'] = ups, (p.level if p else 0)
    w['badges'] = [LQP2.BADGE[b.code][1] for b in PetBadge.query.filter(PetBadge.kid_id == kid.id, PetBadge.created_at >= d0, PetBadge.created_at < d1).all() if b.code in LQP2.BADGE]
    return w


def _pet_weekly_tick(now=None):
    now = now or get_local_now()
    if now.weekday() != 6 or now.strftime('%H:%M') < '21:00':
        return 0
    monday = now.date() - timedelta(days=6)
    n = 0
    for oid in [x[0] for x in db.session.query(Pet.owner_id).distinct().all()]:
        lines = []
        for kid in _pet_kids(oid):
            if PetWeekly.query.filter_by(kid_id=kid.id, week=monday.isoformat()).first() is not None:
                continue
            p = _pet_main(kid.id)
            if p is None:
                continue
            w = _pet_weekly_build(kid, monday)
            diary = LQP2.weekly_diary(kid.name, p.name or '小宠物', w)
            db.session.add(PetWeekly(owner_id=oid, kid_id=kid.id, week=monday.isoformat(), data_json=json.dumps(w, ensure_ascii=False), diary=diary))
            _pet_bump(kid.id)
            lines.append('· %s：打卡 %d 天%s，运动 %d 次，英语 %d 次，好表现 %d 次，积分 +%d / -%d，宠物 Lv%d%s' % (
                kid.name, w['days'], ('，答题平均 %d 分' % w['quiz_avg']) if w['quiz_avg'] is not None else '', w['sport'], w['english'], w['praise'],
                w['points_in'], w['points_out'], w['level'], ('（新徽章：%s）' % '、'.join(w['badges'])) if w['badges'] else ''))
            n += 1
        if lines:
            _pet_remind(oid, '📈 本周成长报告 %s ~ %s' % (monday.strftime('%m-%d'), now.strftime('%m-%d')), '\n'.join(lines) + '\n（孩子端「宠物日记」里有宠物写给孩子的话）')
        db.session.commit()
    return n


# ═══════════════ 家庭打卡 三期（2026-10-23）：宠物图鉴 / 纪念相框 / 声音设置 / 节日物资与音效 / 难度自动调节 / 商城价格自动校准 ═══════════════
def _pet_sound_view(kid, cfg=None, main=None, own=None):
    """孩子端声音设置：叫声风格（原声免费，卡通 / 萌化 Lv5）、说话音色、12 个音效主题包、升级音；节日期间自动换节日音效。"""
    cfg = cfg or _pet_cfg(kid.owner_id)
    main = main if main is not None else _pet_main(kid.id)
    own = own if own is not None else {w.code for w in PetWardrobe.query.filter_by(kid_id=kid.id).all()}
    fest = None
    try:
        _fa, _fu = _pet_festivals(kid.owner_id, kid.id, cfg=cfg)
        if _fa:
            fest = _fa[0].get('sound') or LQP2.fest_sound(_fa[0]['code'], _fa[0]['year'])
    except Exception:                                        # noqa: BLE001
        fest = None
    return LQP2.sound_view((cfg.get('sounds') or {}).get(str(kid.id)) or {}, own, int(main.level or 1) if main else 1, fest)


def _pet_sound_set(kid, d):
    """孩子选声音：选好立即生效（版本号 +1，电脑端 / 网页同步）。没解锁 / 没兑换的不让选。"""
    cfg = _pet_cfg(kid.owner_id)
    main = _pet_main(kid.id)
    lv = int(main.level or 1) if main else 1
    own = {w.code for w in PetWardrobe.query.filter_by(kid_id=kid.id).all()}
    cur = dict(LQP2.SOUND_DEFAULT, **((cfg.get('sounds') or {}).get(str(kid.id)) or {}))
    if 'voice' in d:
        v = str(d['voice'])
        lvl = {c: l for c, _n, l in LQP2.VOICE_STYLES}
        if v not in lvl:
            raise PetErr('没有这种叫声')
        if lv < lvl[v]:
            raise PetErr('宠物 Lv%d 才能用「%s」叫声' % (lvl[v], dict((c, n) for c, n, _l in LQP2.VOICE_STYLES)[v]))
        cur['voice'] = v
    if 'timbre' in d:
        t = str(d['timbre'])
        if t not in LQP2.TIMBRE_VOICE:
            raise PetErr('没有这种音色')
        if t != 'soft' and 'tb_' + t not in own:
            raise PetErr('这个音色还没兑换：在「商城 → 宠物装扮 → 声音」里换')
        cur['timbre'] = t
    if 'pack' in d:
        pk = LQP2.SOUND_PACK.get(str(d['pack']))
        if pk is None:
            raise PetErr('没有这个音效包')
        if (pk['price'] or pk.get('ms')) and pk['code'] not in own:
            raise PetErr('还没有「%s」音效包%s' % (pk['name'], ('：连续打卡 %d 天送' % pk['ms']) if pk.get('ms') else '：在商城里用积分换'))
        cur['pack'] = pk['code']
    if 'up' in d:
        if str(d['up']) not in dict(LQP2.UP_STYLES):
            raise PetErr('没有这种升级音')
        cur['up'] = str(d['up'])
    if 'volume' in d:
        cur['volume'] = max(0, min(100, int(d.get('volume') or 0)))
    if 'mute' in d:
        cur['mute'] = bool(d.get('mute'))
    _pet_cfg_save(kid.owner_id, {'sounds': {str(kid.id): cur}})
    return _pet_sound_view(kid, _pet_cfg(kid.owner_id), main, own)


def _pet_frames(kid, pets=None):
    """孩子已经得到的纪念相框：连续 30 / 100 天、宠物满级、进化、生日（每年一张）、第一次见面（孵化）。"""
    pets = pets if pets is not None else Pet.query.filter_by(kid_id=kid.id).all()
    bd = {b.code: b.created_at for b in PetBadge.query.filter_by(kid_id=kid.id).all()}
    out = []
    for kind, badge in (('streak30', 'streak30'), ('streak100', 'streak100'), ('lv30', 'lv30'), ('evolve', 'evolve')):
        if badge in bd:
            out.append({'kind': kind, 'year': 0, 'at': bd[badge]})
    hatched = sorted([p.hatched_at for p in pets if p.hatched and p.hatched_at])
    if hatched:
        out.append({'kind': 'hatch', 'year': 0, 'at': hatched[0]})
    for w in PetWardrobe.query.filter(PetWardrobe.kid_id == kid.id, PetWardrobe.code.like('fs_bday_%_0')).all():
        try:
            out.append({'kind': 'birthday', 'year': int(w.code.split('_')[2]), 'at': w.created_at})
        except (ValueError, IndexError):
            continue
    res = []
    for f in sorted(out, key=lambda x: x['at'] or datetime.min):
        k = LQP2.FRAME[f['kind']]
        res.append({'kind': f['kind'], 'year': f['year'], 'title': k[1] + ((' · %d' % f['year']) if f['year'] else ''), 'icon': k[2],
                    'at': f['at'].strftime('%Y-%m-%d') if f['at'] else ''})
    return res


def _pet_book(kid, own, pets):
    """宠物图鉴：物种（拥有 / 未解锁）、装扮与玩具收集度、往年节日收藏（按「年 · 节日」分组）、徽章、纪念相框。"""
    have_sp = {p.species for p in pets}
    tiers = {}
    for sp in LQP2.SPECIES:
        t = tiers.setdefault(sp['tier'], [0, 0])
        t[1] += 1
        t[0] += 1 if sp['code'] in have_sp else 0
    cats = []
    for slot, nm in (('skin', '配色皮肤'), ('hat', '帽子'), ('clothes', '衣服'), ('acc', '配饰'), ('fx', '特效')):
        lst = [d for d in LQP2.DECOS if d['slot'] == slot]
        cats.append({'name': nm, 'have': sum(1 for d in lst if d['code'] in own), 'total': len(lst)})
    cats.append({'name': '收藏玩具', 'have': sum(1 for t in LQP2.COLLECT_TOYS if t['code'] in own), 'total': len(LQP2.COLLECT_TOYS)})
    cats.append({'name': '家具', 'have': sum(1 for f in LQP2.FURNITURE if f['code'] in own), 'total': len(LQP2.FURNITURE)})
    cats.append({'name': '房间', 'have': sum(1 for r in LQP2.ROOMS if r['code'] in own or not r['price']), 'total': len(LQP2.ROOMS)})
    cats.append({'name': '音效包', 'have': sum(1 for p in LQP2.SOUND_PACKS if p['code'] in own or (not p['price'] and not p.get('ms'))), 'total': len(LQP2.SOUND_PACKS)})
    groups = {}
    for c in sorted(own):
        if c.startswith('fs_'):
            info = LQP2.deco_info(c)
            if not info:
                continue
            fc = info.get('festival') or ''
            key = (int(info.get('year') or 0), fc)
            groups.setdefault(key, []).append(info['name'])
        elif c.startswith('sf_'):
            parts = c.split('_')
            try:
                _fc, _sd = ('_'.join(parts[1:-1]).split('.') + ['0'])[:2]
                key = (int(parts[-1]), _fc)
            except ValueError:
                continue
            groups.setdefault(key, []).append('🎵 ' + LQP2.fest_sound(_fc, key[0], int(_sd) if _sd.isdigit() else 0)['name'])
    this_year = _pet_today().year
    fest = [{'year': y, 'name': ('生日' if fc == 'birthday' else (LQP2.FEST.get(fc) or (0, fc))[1]), 'items': names, 'past': y < this_year}
            for (y, fc), names in sorted(groups.items(), key=lambda kv: (-kv[0][0], kv[0][1]))]
    return {'tiers': [{'tier': t, 'label': LQP2.TIER_LABEL[t], 'have': v[0], 'total': v[1]} for t, v in tiers.items()],
            'cats': cats, 'fest': fest, 'frames': _pet_frames(kid, pets)}


def _pet_difficulty_tick(now=None):
    """每天一次（00:05 结算后）：按家长原来的有效打卡规则算近 7 个开放日完成率，< 50% 自动放宽为任意 1 项，≥ 80% 恢复；告诉家长，不用家长调。"""
    now = now or get_local_now()
    today = now.date()
    n = 0
    for oid in [x[0] for x in db.session.query(Pet.owner_id).distinct().all()]:
        got = {}
        setting_json_update('lqpet_diff_day:%d' % oid, lambda d_, _k=today.isoformat(): got.update(first=d_.get('day') != _k) or d_.update(day=_k))
        if not got.get('first'):
            continue
        cfg = _pet_cfg(oid)
        if not cfg.get('auto_difficulty', True):
            continue
        relaxed = dict(cfg.get('diff_relaxed') or {})
        changed, lines = False, []
        for kid in _pet_kids(oid):
            if _pet_main(kid.id) is None or not _pet_enabled(oid, kid.id, cfg):
                continue
            wk = _pet_open_weekdays(oid, kid.name)
            days, ok = 0, 0
            d = today - timedelta(days=1)
            for _i in range(21):                                 # 往回找 7 个开放日（最多看 3 周）
                if days >= LQP2.DIFF_DAYS:
                    break
                open_, _why = _pet_day_kind(kid, d, wk)
                if open_:
                    days += 1
                    ok += 1 if _pet_is_valid_day(kid.id, d.isoformat(), cfg, base=True) else 0
                d -= timedelta(days=1)
            if days < 3:
                continue
            rate = ok / float(days)
            nxt = LQP2.difficulty_next(bool(relaxed.get(str(kid.id))), rate)
            if nxt is True:
                relaxed[str(kid.id)] = today.isoformat()
                lines.append('· %s：近 %d 个开放日完成 %d 天（%d%%），已自动放宽为「完成任意 1 项打卡就算有效」' % (kid.name, days, ok, int(rate * 100)))
                changed = True
            elif nxt is False:
                relaxed.pop(str(kid.id), None)
                lines.append('· %s：近 %d 个开放日完成 %d 天（%d%%），已恢复原来的有效打卡规则' % (kid.name, days, ok, int(rate * 100)))
                changed = True
        if changed:
            _pet_cfg_save(oid, {'diff_relaxed': None})          # 字典是合并保存的：先清掉再整个写回（恢复的孩子才会真的去掉）
            _pet_cfg_save(oid, {'diff_relaxed': relaxed})
            db.session.commit()
            _pet_remind(oid, '🎚 难度自动调节', '\n'.join(lines) + '\n（宠物设置里可以关掉「难度自动调节」）')
            n += len(lines)
    return n


def _shop_price_calibrate(oid, now=None, force=False):
    """按孩子近 4 周平均每天积分重新给预置商品定价（文具约 1–3 天、课外书约 1 周能换到）；家长手动改过价的、电脑时长券不动。返回 (改了几件, 日均)。"""
    cfg = _pet_cfg(oid)
    if not force and not cfg.get('auto_price', True):
        return 0, 0
    avgs = [a for a in (_kid_daily_avg(k) for k in _pet_kids(oid)) if a > 0]
    if not avgs:
        return 0, 0
    avg = int(round(sum(avgs) / float(len(avgs))))
    base = {it['name']: it['price'] for it in LQP2.shop_presets()}
    manual = set(int(x) for x in (cfg.get('price_manual') or []))
    n = 0
    for it in ShopItem.query.filter(ShopItem.owner_id == oid, ShopItem.preset == True, ShopItem.category != 'pc_time').all():   # noqa: E712
        if it.id in manual or it.name not in base:
            continue
        np_ = LQP2.calibrated_price(base[it.name], avg)
        if np_ != it.price:
            it.price = np_
            n += 1
    _pet_cfg_save(oid, {'price_cal_last': {'at': (now or get_local_now()).strftime('%Y-%m-%d'), 'avg': avg, 'n': n}})
    db.session.commit()
    return n, avg


def _shop_price_tick(now=None):
    """每月 1 日（00:05 后）自动校准一次。"""
    now = now or get_local_now()
    if now.day != 1:
        return 0
    month = now.strftime('%Y-%m')
    tot = 0
    for oid in [x[0] for x in db.session.query(ShopItem.owner_id).filter(ShopItem.preset == True).distinct().all()]:   # noqa: E712
        got = {}
        setting_json_update('lqpet_price_cal:%d' % oid, lambda d_, _k=month: got.update(first=d_.get('month') != _k) or d_.update(month=_k))
        if not got.get('first'):
            continue
        n, avg = _shop_price_calibrate(oid, now)
        if n:
            _pet_remind(oid, '🏷 商城价格已自动校准', '按孩子近 4 周平均每天 %d 积分，调整了 %d 件预置商品的价格（你手动改过价的商品不动）。' % (avg, n))
        tot += n
    return tot


@app.route('/family-quiz/pet/frame.png')
def lqf_pet_frame():
    """纪念相框（孩子端「图鉴 → 纪念相框」保存 / 家长代看）：只给已经得到的。"""
    kid, _dev = _pet_kid_ctx()
    if kid is None:
        abort(403)
    kind, year = request.args.get('k') or '', request.args.get('y', type=int) or 0
    fr = next((f for f in _pet_frames(kid) if f['kind'] == kind and int(f['year'] or 0) == year), None)
    if fr is None:
        abort(404)
    p = _pet_main(kid.id)
    if p is None:
        abort(404)
    extra = ''
    if kind == 'lv30':
        extra = 'Lv30'
    elif kind == 'evolve' and p.evo_dir:
        extra = LQP2.EVO_DIR.get(p.evo_dir, '')
    img = LQP2.frame_png(kind, {'species': p.species, 'stage': LQP2.stage_of(p.level or 1, p.hatched, p.evolved), 'equip': _pet_equip(p),
                                'lvskin': LQP2.level_skin(p.level or 1), 'evo': p.evo_dir, 'name': p.name},
                         kid.name, fr['at'], extra, size=max(480, min(2400, request.args.get('s', type=int) or 1080)))
    buf = io.BytesIO()
    img.save(buf, 'PNG')
    buf.seek(0)
    return send_file(buf, mimetype='image/png', max_age=0, as_attachment=bool(request.args.get('dl')),
                     download_name='纪念相框-%s-%s.png' % (kid.name, fr['title'].replace(' · ', '-')))


def _pet_wp_sig(kid, ver):
    """电脑壁纸签名：宠物数据版本 + 设置版本 + 正在过的节日 + 壁纸模板（节日开始 / 结束、换模板电脑都会马上重下壁纸）。"""
    cfg = _pet_cfg(kid.owner_id)
    try:
        fa, _fu = _pet_festivals(kid.owner_id, kid.id, cfg=cfg)
    except Exception:                                        # noqa: BLE001
        fa = []
    art = ''
    if fa:
        try:
            art = 'a' if _pet_fest_art_url(fa[0]['code'], fa[0]['year'], fa[0].get('seed') or 0) else ''
        except Exception:                                    # noqa: BLE001
            art = ''
    return '%s.%s.%s%s.%s' % (ver, cfg.get('_ver') or 0, fa[0]['code'] if fa else '-', art, (cfg.get('wall_tpl') or {}).get(str(kid.id)) or 'room')


@app.route('/family-quiz/pet/sound.wav')
def lqf_pet_sound():
    """电脑端（LockQuiz 锁屏弹层 / 悬浮球）播放的宠物声音：按孩子自己选的叫声风格、音效包、升级音、音量合成，节日期间用节日音效；
    休息时间、家长关了声音、孩子静音 → 204（不出声）。"""
    kid, _dev = _pet_kid_ctx()
    if kid is None:
        abort(403)
    cfg = _pet_cfg(kid.owner_id)
    p = _pet_main(kid.id)
    sv = _pet_sound_view(kid, cfg, p)
    if not cfg.get('sound', True) or sv['cur'].get('mute') or _pet_rest_now(kid.owner_id, kid.name) or p is None:
        return ('', 204)
    kind = request.args.get('k') or 'get'
    if kind not in ('get', 'up', 'eat', 'pop', 'cry', 'happy', 'pet'):
        kind = 'get'
    data = LQP2.sound_wav(kind, sv['cur'], sv['active'], LQP2.species(p.species).get('sound') or 'meow')
    return send_file(io.BytesIO(data), mimetype='audio/wav', max_age=0)


# ═══════════════ 家庭打卡收尾（2026-10-23）：运动目标降低 / 实时（长轮询）/ 报表同比 / 小程序通知 / 通义语音 / 节日 AI 生图 ═══════════════
def _pet_sport_target(owner_id, member, num):
    """难度自动调节放宽中：运动目标降到 7 成（家长原目标不改，恢复后自动回去）。"""
    try:
        num = int(num or 0)
        if not num:
            return num
        cfg = _pet_cfg(owner_id)
        if not cfg.get('auto_difficulty', True):
            return num
        kid = _lq_kid(owner_id, member, create=False)
        if kid is not None and (cfg.get('diff_relaxed') or {}).get(str(kid.id)):
            return max(1, int(round(num * 0.7)))
    except Exception:                                        # noqa: BLE001
        db.session.rollback()
    return num


_PET_WAITING = {'n': 0}
_PET_WAIT_MAX = 12                                           # 每个进程最多同时挂 12 个长轮询，多了直接回（退回普通轮询）


def _pet_wait_change(kid_id, since, secs):
    """长轮询：宠物数据版本变了马上返回（打卡、点评、兑换、换装 1 秒内到电脑 / 网页 / 宠物墙）；最多等 secs 秒。"""
    if _PET_WAITING['n'] >= _PET_WAIT_MAX:
        return None
    _PET_WAITING['n'] += 1
    try:
        end = time.time() + secs
        while time.time() < end:
            db.session.rollback()                             # 结束当前事务，下一次读到别的进程刚提交的
            ver = db.session.query(PetStreak.ver).filter_by(kid_id=kid_id).scalar()
            if ver is not None and int(ver or 0) != int(since):
                return db.session.get(PetStreak, kid_id)
            time.sleep(0.5)
        return None
    finally:
        _PET_WAITING['n'] -= 1


def _lqf_year_ago(d):
    try:
        return d.replace(year=d.year - 1)
    except ValueError:                                       # 2 月 29 日
        return d.replace(year=d.year - 1, day=28)


def _pet_remind(owner_id, title, detail='', page='lqf_pet'):
    """家庭打卡的提醒：进 CRM 提醒中心，同时推到家长的 CRM 小程序（「🐾 家庭打卡」通知会话，实时推送开了马上到）。"""
    _lq_remind(owner_id, title, detail)
    try:
        _pet_mp_notice(owner_id, title, detail, page)
    except Exception:                                        # noqa: BLE001  小程序推送出错不影响提醒中心
        _swallow()


def _pet_mp_notice(owner_id, title, detail='', page='lqf_pet'):
    cfg = _pet_cfg(owner_id)
    if not cfg.get('mp_push', True):
        return False
    # ★ 2026-10-26 独立系统：小程序在 CRM 那边 —— 经签名接口让 CRM 发到家长的「🐾 家庭打卡」通知会话（没绑小程序 CRM 自己跳过）
    link = ''
    try:
        link = '%s%s' % (_lq_public_base(), url_for(page))
    except Exception:                                        # noqa: BLE001
        link = ''
    return _pet_mp_notice_crm(owner_id, title, detail, link)


# —— 宠物说话：通义语音合成（复用家庭答题那把 Key），按孩子选的音色；同一句缓存不重复花钱；超上限 / 没配 / 出错 → 浏览器语音 ——
PET_TTS_DIR = os.path.join(os.path.dirname(LQF_MEDIA), 'pet_tts')
PET_TTS_DAILY = 40                                           # 每个孩子每天最多新合成 40 句（缓存命中不算）


def _pet_tts_call(text, voice):
    text = no_emoji(text)
    try:
        r = _lq_ds('POST', '/api/v1/services/aigc/multimodal-generation/generation', {'model': 'qwen-tts', 'input': {'text': text, 'voice': voice}})
        url = ((r.get('output') or {}).get('audio') or {}).get('url')
        if url:
            return url
    except Exception:                                        # noqa: BLE001
        _swallow()
    return _ds_tts(lambda *a_, **k_: _lq_ds(*a_, **k_), text, 'Cherry')


@app.route('/family-quiz/pet/say')
def lqf_pet_say():
    kid, _dev = _pet_kid_ctx()
    if kid is None:
        abort(403)
    text = re.sub(r'\s+', ' ', request.args.get('text') or '').strip()[:40]
    cfg = _pet_cfg(kid.owner_id)
    if not text or not cfg.get('sound', True) or not cfg.get('ai_tts', True) or _pet_rest_now(kid.owner_id, kid.name):
        return ('', 204)
    sv = _pet_sound_view(kid, cfg)
    if sv['cur'].get('mute'):
        return ('', 204)
    voice = LQP2.TIMBRE_TTS.get(sv['cur'].get('timbre') or 'soft', 'Cherry')
    import hashlib as _hts
    h = _hts.sha1(('%s|%s' % (voice, text)).encode('utf-8')).hexdigest()[:20]
    fp = os.path.join(PET_TTS_DIR, h + '.wav')
    if not os.path.exists(fp):
        month = get_local_now().strftime('%Y-%m')
        try:
            spent = float((json.loads(get_setting('lqpet_ai_spend', '') or '{}') or {}).get(month) or 0)
        except (ValueError, TypeError):
            spent = 0.0
        if spent >= float(cfg.get('ai_month_cap', 20) or 0):
            return ('', 204)
        got = {}
        setting_json_update('lqpet_tts_n:%d' % kid.id, lambda d_, _k=_pet_today().isoformat(): got.update(
            n=(int(d_.get('n') or 0) if d_.get('day') == _k else 0)) or d_.update(day=_k, n=got['n'] + 1))
        if got.get('n', 0) >= PET_TTS_DAILY:
            return ('', 204)
        try:
            url = _pet_tts_call(text, voice)
            import urllib.request as _uts
            with _uts.urlopen(url, timeout=30) as r:
                data = r.read()
            os.makedirs(PET_TTS_DIR, exist_ok=True)
            with open(fp + '.tmp', 'wb') as f:
                f.write(data)
            os.replace(fp + '.tmp', fp)
            setting_json_update('lqpet_ai_spend', lambda d_: d_.__setitem__(month, round(float(d_.get(month) or 0) + 0.002, 4)))
        except Exception:                                    # noqa: BLE001
            return ('', 204)
    return send_file(fp, mimetype='audio/wav', max_age=86400)


# ═══════════════ v3.91.0 AI 宠物：会聊天、AI 画的 3D 形象 / 装扮、精彩瞬间小视频（2026-10-24 现场） ═══════════════
#   「宠物需要做到 AI 宠物，可以自由动起来，会说话，跳舞，其余都用 AI 做」「孩子给宠物洗澡会记录一段视频，需要可爱」「还有喂食，或者其余的都可以」
#   纯函数在 lqpet_ai.py；这里是路由 + 缓存 + 花费上限（和 AI 台词 / 语音共用「宠物 AI 每月上限」，超了自动退回兜底，孩子端照常能玩）。
import lqpet_ai as LQAI

PET_LOOK_DIR = os.path.join(os.path.dirname(LQF_MEDIA), 'pet_look')
PET_MOMENT_DIR = os.path.join(os.path.dirname(LQF_MEDIA), 'pet_moment')
_PET_LOOK_BUSY = set()


def _pet_ai_spent():
    month = get_local_now().strftime('%Y-%m')
    try:
        return month, float((json.loads(get_setting('lqpet_ai_spend', '') or '{}') or {}).get(month) or 0)
    except (ValueError, TypeError):
        return month, 0.0


def _pet_ai_charge(cost):
    month = get_local_now().strftime('%Y-%m')
    setting_json_update('lqpet_ai_spend', lambda d_: d_.__setitem__(month, round(float(d_.get(month) or 0) + float(cost), 4)))


def _pet_ai_room(cfg, cost):
    """本月宠物 AI 花费 + 这一笔会不会超家长设的上限。"""
    _m, spent = _pet_ai_spent()
    return spent + float(cost) <= float(cfg.get('ai_month_cap', 20) or 0)


def _pet_chat_log(kid_id):
    try:
        return json.loads(get_setting('lqpet_chat:%d' % kid_id, '') or '[]') or []
    except ValueError:
        return []


def _pet_chat_push(kid_id, who, text, action=''):
    def upd(lst):
        lst.append({'at': get_local_now().strftime('%Y-%m-%d %H:%M'), 'who': who, 'text': text, 'act': action})
        del lst[:-200]                                       # 留最近 200 句给家长看
    raw = _pet_chat_log(kid_id)
    upd(raw)
    set_setting('lqpet_chat:%d' % kid_id, json.dumps(raw, ensure_ascii=False))


def _pet_chat_count(kid_id, bump=False):
    got = {}
    day = _pet_today().isoformat()

    def f(d_):
        n = int(d_.get('n') or 0) if d_.get('day') == day else 0
        got['n'] = n
        if bump:
            d_.update(day=day, n=n + 1)
    setting_json_update('lqpet_chat_n:%d' % kid_id, f)
    return got.get('n', 0)


def _pet_chat_reply(kid, text):
    """孩子说一句 → (回复, 动作, 来源 ai/local, 今天还能聊几句)。"""
    cfg = _pet_cfg(kid.owner_id)
    p = _pet_main(kid.id)
    stats = {k: int(getattr(p, k) or 0) for k, _n in LQP2.STATS} if p else {}
    hungry, dirty = stats.get('satiety', 60) < 30, stats.get('clean', 60) < 30
    pname = (p.name if p else '') or '小宠物'
    cap = int(cfg.get('ai_chat_daily', LQAI.CHAT_DAILY) or 0)
    used = _pet_chat_count(kid.id)
    if used >= cap:
        r, a = '今天我们聊了好多啦，我的小嘴巴要休息咯，明天再聊吧～🌙', 'sleep'
        return r, a, 'local', 0
    _pet_chat_count(kid.id, bump=True)
    left = max(0, cap - used - 1)
    use_ai = cfg.get('ai_chat', True) and not (os.environ.get('OT_REGRESS') or os.environ.get('ORDER_TRACKER_NO_BG')) \
        and _pet_ai_room(cfg, LQAI.CHAT_PRICE)
    if use_ai and p is not None:
        sp = LQP2.species(p.species)
        srcs = _pet_day_sources(kid.id, _pet_today().isoformat())
        sys_p = LQAI.chat_system(pname, sp['name'], p.species, kid.name, LQAI.mood_desc(stats, p.state or 'normal'),
                                 _pet_kid_mode(kid.owner_id, kid, cfg), '、'.join(LQP2.SOURCE_LABEL.get(k, k) for k in srcs))
        hist = []
        for x in _pet_chat_log(kid.id)[-8:]:
            if x.get('at', '')[:10] == _pet_today().isoformat():
                hist.append({'role': 'user' if x.get('who') == 'kid' else 'assistant',
                             'content': x.get('text') if x.get('who') == 'kid' else json.dumps({'reply': x.get('text'), 'action': x.get('act') or 'happy'}, ensure_ascii=False)})
        # ★ 2026-10-24 现场截图：宠物只会回「嗯嗯，我在听呢」—— 用的是全局主力模型（推理型），120 个字的额度全花在「思考」上、正文空了，
        #   于是退回固定回答。现在先用通义（阿里百炼）的 qwen-turbo 直接聊（不思考、一两秒回），没配再走 AI 智能体的轻量模型档，额度给够。
        ok, txt, why = False, '', ''
        _q = _lq_asr_cfg()
        if _q is not None:
            try:
                ok, txt, _r9, _a9 = _lq_ai_call([{'role': 'system', 'content': sys_p}] + hist + [{'role': 'user', 'content': LQAI.kid_input_ok(text)}],
                                                300, dict(_q, model=(get_setting('lqpet_chat_model', '') or '').strip() or 'qwen-turbo-latest'), 20, '宠物聊天')
            except Exception as e:                           # noqa: BLE001
                ok, txt, why = False, '', '通义：%s' % str(e)[:80]
            if not ok and not why:
                why = '通义：%s' % str(txt)[:80]
        if not ok:
            try:
                ok, txt = _ai_call(hist + [{'role': 'user', 'content': LQAI.kid_input_ok(text)}], system=sys_p, max_tokens=600, source='lqpet_chat')
            except Exception as e:                           # noqa: BLE001
                ok, txt = False, str(e)
            if not ok:
                why = (why + '；' if why else '') + 'AI 智能体：%s' % str(txt)[:80]
        if not ok:
            set_setting('lqpet_chat_err', json.dumps({'at': get_local_now().strftime('%Y-%m-%d %H:%M'), 'why': why[:200]}, ensure_ascii=False))
        if ok:
            _pet_ai_charge(LQAI.CHAT_PRICE)
            r, a = LQAI.parse_reply(txt)
            if r:
                return r, a, 'ai', left
    r, a = LQAI.canned_reply(text, pname, hungry, dirty)
    return r, a, 'local', left


@app.route('/family-quiz/pet/chat', methods=['POST'])
def lqf_pet_chat():
    """孩子端 / 电脑悬浮球：和宠物聊天。{t, m, text} 或 {t, m, audio: WAV/WebM 的 base64}（先语音识别）→ {ok, heard, reply, action, left}。"""
    kid, _dev = _pet_kid_ctx()
    if kid is None:
        return _pet_api_err('认不出是谁（链接失效或没选孩子）', 403)
    d = request.get_json(silent=True) or {}
    text = re.sub(r'\s+', ' ', str(d.get('text') or '')).strip()[:120]
    if not text and d.get('audio'):
        audio = str(d.get('audio') or '')
        mime = re.sub(r'[^a-z0-9/;=.-]', '', str(d.get('mime') or 'audio/wav'))[:40] or 'audio/wav'
        if len(audio) > 3 * 1024 * 1024:
            return _pet_api_err('说得太长啦，短一点再说一次')
        acfg = _lq_asr_cfg()
        if acfg is None or os.environ.get('OT_REGRESS'):
            return _pet_api_err('还没配语音识别，打字和我说吧')
        ok, heard, _r, _a = _lq_ai_call([{'role': 'user', 'content': [
            {'type': 'input_audio', 'input_audio': {'data': 'data:%s;base64,%s' % (mime.split(';')[0], audio)}}]}], 200, acfg, 30, 'asr')
        text = re.sub(r'\s+', ' ', str(heard or '')).strip()[:120] if ok else ''
        if not text:
            return _pet_api_err('没听清，再说一次吧')
    if not text:
        return _pet_api_err('想和我说什么呀？')
    _rs = _pet_rule_state(kid)
    if 'chat' in _rs['closed']:
        return _pet_api_err(_rs['why_of'].get('chat') or '聊天现在关着')
    reply, action, src, left = _pet_chat_reply(kid, text)
    _pet_chat_push(kid.id, 'kid', text)
    _pet_chat_push(kid.id, 'pet', reply, action)
    return jsonify(ok=True, heard=text, reply=reply, action=action, src=src, left=left)


# —— AI 形象：物种 + 阶段 + 进化 + 皮肤 + 装扮 → 一张 3D 萌系透明底 PNG（全站缓存，同一组合只画一次）——
def _pet_look_parts(p):
    eq = _pet_equip(p) or {}
    stage = LQP2.stage_of(p.level or 1, p.hatched, p.evolved)
    parts = {'species': p.species, 'stage': stage, 'evo': (p.evo_dir or '') if stage == 'evolved' else '',
             'skin': eq.get('skin') or '', 'hat': eq.get('hat') or '', 'clothes': eq.get('clothes') or '', 'acc': eq.get('acc') or ''}
    return parts, LQAI.look_key(**parts)


def _pet_look_state():
    try:
        return json.loads(get_setting('lqpet_look', '') or '{}') or {}
    except ValueError:
        return {}


def _pet_look_url(p, cfg=None, kick=True):
    """这只宠物现在这身打扮的 AI 形象地址；还没画好返回 ''（kick=True 时顺手在后台开画，画好页面下次刷新就换上）。"""
    if p is None or not p.hatched:
        return ''
    cfg = cfg or _pet_cfg(p.owner_id)
    if not cfg.get('ai_look', True):
        return ''
    parts, key = _pet_look_parts(p)
    fp = os.path.join(PET_LOOK_DIR, key + '.png')
    if os.path.exists(fp):
        return url_for('lqf_pet_look', name=key + '.png')
    if p.species in LQP2.ART_SPECIES and not any(parts.get(k) for k in ('skin', 'hat', 'clothes', 'acc')):
        return ''                                          # v3.96 有形态插画、又没穿装扮：用插画，不花钱画 AI
    if kick and not (os.environ.get('OT_REGRESS') or os.environ.get('ORDER_TRACKER_NO_BG')):
        _pet_look_kick(parts, key, cfg)
    return ''


def _pet_look_kick(parts, key, cfg):
    st = (_pet_look_state().get(key) or {})
    if key in _PET_LOOK_BUSY or (st.get('fail_at') and time.time() - float(st['fail_at']) < 3600 * 6):
        return
    if not _pet_ai_room(cfg, LQAI.LOOK_PRICE) or _lq_asr_cfg(False) is None:
        return                                              # 没配通义 Key / 超上限：继续用程序画的形象
    _PET_LOOK_BUSY.add(key)

    def work():
        try:
            with app.app_context():
                ok, why = _pet_look_gen(parts, key)
                if not ok:
                    setting_json_update('lqpet_look', lambda d_: d_.__setitem__(key, {'fail_at': time.time(), 'err': why[:160]}))
        except Exception as e:                               # noqa: BLE001
            app.logger.info('[家庭打卡] AI 形象没画成：%s', str(e)[:160])
        finally:
            _PET_LOOK_BUSY.discard(key)
    threading.Thread(target=work, daemon=True).start()


def _pet_look_gen(parts, key):
    sp = LQP2.species(parts['species'])
    outfit = [(LQP2.deco_info(parts[s]) or {}).get('name') for s in ('hat', 'clothes', 'acc') if parts.get(s)]
    skin = (LQP2.deco_info(parts['skin']) or {}).get('name') if parts.get('skin') else ''
    prompt = LQAI.look_prompt(sp, parts['stage'], parts.get('evo') or '', skin or '', [x for x in outfit if x])
    try:
        t = _lq_ds('POST', '/api/v1/services/aigc/text2image/image-synthesis', {
            'model': 'wanx2.1-t2i-turbo', 'input': {'prompt': prompt, 'negative_prompt': LQAI.LOOK_NEG},
            'parameters': {'size': '1024*1024', 'n': 1}}, is_async=True)
        o = _lq_ds_task(t['output']['task_id'], 300)
        img = ((o.get('results') or [{}])[0]).get('url')
        if not img:
            return False, '没返回图片'
        import urllib.request as _ulk
        with _ulk.urlopen(img, timeout=60) as r:
            data = r.read()
        _pet_ai_charge(LQAI.LOOK_PRICE)
        png = LQAI.cutout(data)
        os.makedirs(PET_LOOK_DIR, exist_ok=True)
        fp = os.path.join(PET_LOOK_DIR, key + '.png')
        with open(fp + '.tmp', 'wb') as f:
            f.write(png)
        os.replace(fp + '.tmp', fp)
        setting_json_update('lqpet_look', lambda d_: d_.__setitem__(key, dict(parts, ok=1, at=get_local_now().strftime('%Y-%m-%d %H:%M'), prompt=prompt[:200])))
        for _k in [x.kid_id for x in Pet.query.filter_by(species=parts['species'], is_main=True).all()]:
            _pet_bump(_k)                                    # 孩子端马上换上新形象
        db.session.commit()
        return True, '已画好'
    except Exception as e:                                   # noqa: BLE001
        return False, str(e)[:160]


def _pet_species_looks(cfg):
    """领养页每个物种的 AI 形象（幼崽、不穿装扮）。已画好的给地址；没画好的每次最多开画 2 张（后台，全站共用，画一次永久用）。"""
    out, kicked = {}, 0
    for s in LQP2.SPECIES:
        if s['code'] in LQP2.ART_SPECIES:                  # v3.96 有形态插画的直接用第 1 形态
            out[s['code']] = _pet_art_url(s['code'], 1)
            continue
        parts = {'species': s['code'], 'stage': 'baby', 'evo': '', 'skin': '', 'hat': '', 'clothes': '', 'acc': ''}
        key = LQAI.look_key(**parts)
        if os.path.exists(os.path.join(PET_LOOK_DIR, key + '.png')):
            out[s['code']] = url_for('lqf_pet_look', name=key + '.png')
        elif kicked < 2 and cfg.get('ai_look', True) and not (os.environ.get('OT_REGRESS') or os.environ.get('ORDER_TRACKER_NO_BG')):
            _pet_look_kick(parts, key, cfg)
            kicked += 1
    return out


# —— v3.110 AI 公仔形象（lqpet_fig：截图同画风；先画物种基础形象，再「改图」加装扮 / 表情 → 始终是同一只）——
import lqpet_fig as LQFIG  # noqa: E402
PET_FIG_DIR = os.path.join(os.path.dirname(LQF_MEDIA), 'pet_fig')
_FIG = {'q': {}, 'busy': False, 'cur': None, 'stop': False}
_FIG_LOCK = threading.Lock()
_FIG_VARS = ('closed', 'blink', 'sad')


def _fig_file(key, var=''):
    return os.path.join(PET_FIG_DIR, '%s%s.png' % (key, ('_' + var) if var else ''))


# ★ 2026-11-10 现场「画图需要增加参考图案：说明、要求，根据要求画图，或者上传的图片画图」
#   「画图需要展示出来，画的怎么样，如果不合适可以取消，目前这样无法查看，画到最后不喜欢还浪费钱了」——
#   ① 每个孩子的宠物可以填「画图要求」+ 传一张参考图；有了就这只单独画一套（按要求 / 照着参考图画），没有就用物种的通用形象；
#   ② 先只画一张主图给家长看（预览），家长点「满意，接着画表情」才画闭嘴 / 眨眼等（每张约 0.3 元）；不满意改要求再画，不白花钱；
#   ③ 后台画图实时显示：正在画哪个孩子的哪一张、第几步、已经画了多久；排队的可以「取消」（正在画的这一张画完就停）。
def _fig_ref(kid_id):
    try:
        return json.loads(get_setting('lqpet_ref:%d' % int(kid_id or 0), '') or '{}') or {}
    except ValueError:
        return {}


def _fig_with_ref(look, p):
    r = _fig_ref(getattr(p, 'kid_id', 0))
    if r.get('h'):
        look = dict(look, ref=r['h'])
    return look


def _fig_ref_by_hash(h):
    try:
        return (json.loads(get_setting('lqpet_refs', '') or '{}') or {}).get(h) or {}
    except ValueError:
        return {}


def _fig_bk(look):
    """基础形象的编号：物种 + 皮肤；家长给了参考 / 要求的再带上它（这只单独一张，不和别家同物种共用）。"""
    sp = (look.get('sp') or {})
    return LQFIG.base_key(sp.get('code'), (look.get('skin') or '') + ('|ref:' + look['ref'] if look.get('ref') else ''))


def _fig_hold():
    try:
        return json.loads(get_setting('lqpet_fig_hold', '') or '{}') or {}
    except ValueError:
        return {}


def _turn_imgs(fv):
    """★ 2026-11-10「宠物在任何页面展示都要自己转动」：页面上让宠物转身 / 眨眼用的几张图（侧身、背面、眨眼、闭眼）。"""
    fv = fv or {}
    return {k_: fv.get(k_) or '' for k_ in ('turn', 'back', 'blink', 'closed') if fv.get(k_)}


def _fig_url(key, var=''):
    fp = _fig_file(key, var)
    if not os.path.exists(fp):
        return ''
    return '/family-quiz/pet/fig/%s?v=%d' % (os.path.basename(fp), int(os.path.getmtime(fp)))      # 不用 url_for：后台画图线程里没有请求上下文


@app.route('/family-quiz/pet/fig/<name>')
def lqf_pet_fig(name):
    if not re.fullmatch(r'[0-9a-f]{20}(_(closed|blink|sad|raw|turn|back))?\.png|ref_[0-9a-f]{12}\.png|cpg_ai_[0-9a-f]{8,16}(_card|_raw|_lv[1-8])?\.png', name or ''):
        abort(404)
    fp = os.path.join(PET_FIG_DIR, name)
    if not os.path.exists(fp):
        abort(404)
    # ★ 2026-11-10「图标底色是黑色，正常应该是透明」：以前只抠白底，黑底 / 彩色底的图带着一块方块 —— 第一次被看到时按新办法重抠一遍存回去
    _ck = (name, os.path.getmtime(fp))
    if '_raw' not in name and '_card' not in name and not name.startswith('ref_') and _ck not in _FIG_RECUT:
        _FIG_RECUT.add(_ck)
        try:
            if LQAI.needs_cut(fp):
                with open(fp, 'rb') as _f:
                    _png = LQAI.cutout(_f.read())
                if not LQAI.needs_cut_bytes(_png):
                    with open(fp + '.tmp', 'wb') as _f:
                        _f.write(_png)
                    os.replace(fp + '.tmp', fp)
                    _FIG_RECUT.add((name, os.path.getmtime(fp)))
        except Exception:                                    # noqa: BLE001
            app.logger.exception('fig recut')
    return send_file(fp, mimetype='image/png', max_age=0 if request.args.get('v') is None else 86400 * 30)


_FIG_RECUT = set()


def _fig_state():
    try:
        return json.loads(get_setting('lqpet_fig', '') or '{}') or {}
    except ValueError:
        return {}


def _fig_failed_recently(key):
    st = _fig_state().get(key) or {}
    return bool(st.get('fail_at') and time.time() - float(st['fail_at']) < 3600 * 6)


def _fig_fetch(url):
    import urllib.request as _ulf
    with _ulf.urlopen(url, timeout=90) as r:
        return r.read()


def _fig_t2i(prompt):
    t = _lq_ds('POST', '/api/v1/services/aigc/text2image/image-synthesis', {
        'model': LQFIG.T2I_MODEL, 'input': {'prompt': prompt, 'negative_prompt': LQFIG.NEG},
        'parameters': {'size': '1024*1024', 'n': 1, 'prompt_extend': False, 'watermark': False}}, is_async=True)
    o = _lq_ds_task(t['output']['task_id'], 300)
    img = ((o.get('results') or [{}])[0]).get('url')
    if not img:
        raise RuntimeError('没返回图片')
    _pet_ai_charge(LQFIG.T2I_PRICE)
    return _fig_fetch(img)


def _fig_edit(raw, prompt, raw_name=''):
    """在原图上改（保持同一只）：先用通义千问改图（直接传图片）；不行再用万相改图（给公网地址）。"""
    err = ''
    try:
        d = _lq_ds('POST', '/api/v1/services/aigc/multimodal-generation/generation', {
            'model': LQFIG.EDIT_MODEL, 'input': {'messages': [{'role': 'user', 'content': [
                {'image': 'data:image/png;base64,' + base64.b64encode(raw).decode()}, {'text': prompt}]}]},
            'parameters': {'negative_prompt': LQFIG.NEG, 'watermark': False}}, timeout=240)
        img = (((((d.get('output') or {}).get('choices') or [{}])[0].get('message') or {}).get('content') or [{}])[0]).get('image')
        if img:
            _pet_ai_charge(LQFIG.EDIT_PRICE)
            return _fig_fetch(img)
        err = str(d)[:160]
    except Exception as e:                                   # noqa: BLE001
        err = str(e)[:160]
    if raw_name or raw:
        err1 = err
        try:
            # ★ 2026-11-10：原图先传到百炼临时存储（oss://），不再让阿里回头拉本站地址（经 Cloudflare 常常 10 秒拉不下来）
            src = _lq_ds_file(raw, 'pet_%s.png' % hashlib.sha1(raw).hexdigest()[:12], _lq_model('image_edit'))
            t = _lq_ds('POST', '/api/v1/services/aigc/image2image/image-synthesis', {
                'model': 'wanx2.1-imageedit', 'input': {'function': 'description_edit', 'prompt': prompt, 'base_image_url': src},
                'parameters': {'n': 1, 'watermark': False}}, is_async=True)
            o = _lq_ds_task(t['output']['task_id'], 300)
            img = ((o.get('results') or [{}])[0]).get('url')
            if img:
                _pet_ai_charge(LQFIG.EDIT_PRICE)
                return _fig_fetch(img)
            err = '%s；万相改图没返回图片' % err1
        except Exception as e:                               # noqa: BLE001
            err = '%s；万相改图：%s' % (err1, str(e)[:160])
    raise RuntimeError('改图没成功：%s' % err)


def _fig_save(key, var, data):
    os.makedirs(PET_FIG_DIR, exist_ok=True)
    if not var:
        with open(_fig_file(key, 'raw') + '.tmp', 'wb') as f:
            f.write(data)
        os.replace(_fig_file(key, 'raw') + '.tmp', _fig_file(key, 'raw'))
    png = LQAI.cutout(data)
    fp = _fig_file(key, var)
    with open(fp + '.tmp', 'wb') as f:
        f.write(png)
    os.replace(fp + '.tmp', fp)


def _fig_room(cfg, n=1):
    return bool(cfg.get('ai_look', True)) and _pet_ai_room(cfg, LQFIG.EDIT_PRICE * n) and _lq_asr_cfg(False) is not None


def _fig_run(job, cfg):
    """一件活：保证物种基础形象 →（有装扮）改出这一身 → 要的表情变体。每一步都先看本月额度。"""
    look = job['look']
    sp = (look.get('sp') or {})
    code, skin = sp.get('code'), look.get('skin') or ''
    bk = _fig_bk(look)

    def step(t):
        with _FIG_LOCK:
            if _FIG.get('cur') is not None:
                _FIG['cur']['step'] = t
        if _FIG.get('stop'):
            raise RuntimeError('家长取消了')
    if not os.path.exists(_fig_file(bk, 'raw')):
        if not _fig_room(cfg):
            return False, '本月 AI 额度不够'
        prompt = LQFIG.base_prompt(code, LQP2.species(code)['name'], skin, LQP2.species(code)['tier'] == 'myth')
        ref = _fig_ref_by_hash(look.get('ref')) if look.get('ref') else {}
        if ref.get('text'):
            prompt += '家长的要求（一定照做）：%s。' % ref['text']
        rimg = os.path.join(PET_FIG_DIR, 'ref_%s.png' % look['ref']) if ref.get('img') else ''
        plain = _fig_bk(dict(look, skin=''))
        if skin and plain != bk:
            # ★ 2026-11-10「升级之后怎么跟原先的不一样，越来越丑」：换皮肤的形态原来重新文生图 —— 画出来是另一只猫（花色、脸型都变了）。
            #   改成在这只原来的样子上只换毛色（没有原来的就先画原来的），保证一直是同一只
            if not os.path.exists(_fig_file(plain, 'raw')):
                _r0, _w0 = _fig_run(dict(job, look=dict(look, skin=''), base_only=True, vars=()), cfg)
                if not _r0:
                    return _r0, _w0
            step('在原来的样子上换毛色')
            with open(_fig_file(plain, 'raw'), 'rb') as f:
                _fig_save(bk, '', _fig_edit(f.read(), '把这个角色的毛色换成%s，其它（脸、眼睛、身形、姿势、画风）都不变，还是同一只。' % LQFIG.color_word(skin) + LQFIG.KEEP))
        elif rimg and os.path.exists(rimg):
            step('照着家长传的参考图画基础形象')
            with open(rimg, 'rb') as f:
                _fig_save(bk, '', _fig_edit(f.read(), '参考这张图里的角色（样子、颜色、特征），画成下面这样的公仔：' + prompt))
        else:
            step('画基础形象' + ('（按家长的要求）' if ref.get('text') else ''))
            _fig_save(bk, '', _fig_t2i(prompt))
    if job.get('base_only'):
        return True, ''
    lk = LQFIG.look_key(look)
    ep = LQFIG.edit_prompt(look.get('wear') or {})
    if not os.path.exists(_fig_file(lk, 'raw')):
        if not ep:
            import shutil as _shf
            os.makedirs(PET_FIG_DIR, exist_ok=True)
            _shf.copyfile(_fig_file(bk, 'raw'), _fig_file(lk, 'raw'))
            _shf.copyfile(_fig_file(bk), _fig_file(lk))
        else:
            if not _fig_room(cfg):
                return False, '本月 AI 额度不够'
            step('在基础形象上穿上现在的装扮')
            with open(_fig_file(bk, 'raw'), 'rb') as f:
                raw = f.read()
            _fig_save(lk, '', _fig_edit(raw, ep, os.path.basename(_fig_file(bk, 'raw'))))
    for v in job.get('vars') or ():
        if os.path.exists(_fig_file(lk, v)):
            continue
        if _fig_hold().get(lk):                              # 预览还没被家长认可：先不画表情（省钱）
            break
        step({'closed': '画说话（闭嘴）的表情', 'blink': '画眨眼 / 睡觉的表情', 'sad': '画难过的表情',
              'turn': '画侧面（转圈用）', 'back': '画背面（转圈用）'}.get(v, '画表情'))
        if not _fig_room(cfg):
            return False, '本月 AI 额度不够'
        with open(_fig_file(lk, 'raw'), 'rb') as f:
            raw = f.read()
        data = _fig_edit(raw, LQFIG.VARIANTS[v] + ('' if v in LQFIG.TURN_VARS else LQFIG.KEEP), os.path.basename(_fig_file(lk, 'raw')))
        os.makedirs(PET_FIG_DIR, exist_ok=True)
        fp = _fig_file(lk, v)
        png = LQAI.cutout(data)
        with open(fp + '.tmp', 'wb') as f:
            f.write(png)
        os.replace(fp + '.tmp', fp)
    return True, ''


def _fig_want(look, owner_id, vars_=(), prio=5, base_only=False, who=''):
    """排进画图队列（同一套只排一次；一次只画一张，后台慢慢画，画好孩子端下次刷新就换上）。"""
    if os.environ.get('OT_REGRESS') or os.environ.get('ORDER_TRACKER_NO_BG') or os.environ.get('LQ_NO_JOBS') == '1':
        return
    jk = (LQFIG.base_key((look.get('sp') or {}).get('code'), look.get('skin') or '') if base_only else LQFIG.look_key(look)) + '|' + ','.join(vars_)
    if _fig_failed_recently(jk):
        return
    with _FIG_LOCK:
        old = _FIG['q'].get(jk)
        if old is None or old['prio'] > prio:
            _FIG['q'][jk] = {'look': look, 'vars': tuple(vars_), 'prio': prio, 'base_only': base_only, 'owner': owner_id,
                             'who': who or ((old or {}).get('who') or '')}
        if _FIG['busy']:
            return
        _FIG['busy'] = True

    def work():
        try:
            while True:
                with _FIG_LOCK:
                    if not _FIG['q']:
                        _FIG['busy'] = False
                        return
                    k = min(_FIG['q'], key=lambda x: _FIG['q'][x]['prio'])
                    job = _FIG['q'].pop(k)
                    _FIG['stop'] = False
                    _FIG['cur'] = {'k': k, 'who': job.get('who') or '', 'step': '准备', 't0': time.time(), 'lk': LQFIG.look_key(job['look']),
                                   'what': '基础形象' if job.get('base_only') else ('主图 + 表情' if job.get('vars') else '主图')}
                try:
                    with app.app_context():
                        ok, why = _fig_run(job, _pet_cfg(job['owner']))
                        if not ok:
                            setting_json_update('lqpet_fig', lambda d_: d_.__setitem__(k, {'fail_at': time.time(), 'err': why[:160]}))
                        else:
                            for _kid in _pet_kids(job['owner']):
                                _pet_bump(_kid.id)                  # 孩子端马上换上新形象
                        db.session.commit()
                except Exception as e:                       # noqa: BLE001
                    app.logger.info('[家庭打卡] AI 公仔形象没画成：%s', str(e)[:200])
                    try:
                        with app.app_context():
                            setting_json_update('lqpet_fig', lambda d_: d_.__setitem__(k, {'fail_at': time.time(), 'err': str(e)[:160]}))
                            db.session.commit()
                    except Exception:                        # noqa: BLE001
                        pass
        finally:
            with _FIG_LOCK:
                _FIG['busy'] = False
                _FIG['cur'] = None
    threading.Thread(target=work, daemon=True).start()


def _fig_view(look, owner_id, cfg, kick=True, main=True):
    """这一身的 AI 公仔图（img = 现在该显示的表情；closed / blink 用来做说话、眨眼）。没画好的排队去画。"""
    lk = LQFIG.look_key(look)
    v = LQFIG.variant_for(look)
    r = {'img': _fig_url(lk), 'closed': _fig_url(lk, 'closed'), 'blink': _fig_url(lk, 'blink'), 'sad': _fig_url(lk, 'sad'),
         'turn': _fig_url(lk, 'turn'), 'back': _fig_url(lk, 'back'), 'key': lk}
    want = ('closed', 'blink') + (('sad',) if v == 'sad' else ()) + LQFIG.TURN_VARS if main else ()
    r['hold'] = bool(_fig_hold().get(lk))
    if r['hold']:                                            # 家长还没看预览：只要主图，表情先不画
        want = ()
    if r['img'] and v and r.get(v):
        r['img'] = r[v]
    miss = (not r['img']) or any(not r.get(x) for x in want)
    r['busy'] = bool(miss and cfg.get('ai_look', True))
    if kick and miss and cfg.get('ai_look', True):
        _fig_want(look, owner_id, want, 0 if main else 3)
    return r


def _fig_base_url(code, skin=''):
    return _fig_url(LQFIG.base_key(code, skin))


# —— v3.110 3D 形象拍照缓存（孩子端网页画好 3D 后传一张 PNG 上来；电脑锁屏右下角、家长端用同一张，不用服务器画 3D）——
PET3D_DIR = os.path.join(INSTANCE, 'pet3d')


def _pet3d_key(look):
    return hashlib.sha1(json.dumps(look, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()[:20]


def _pet3d_path(key):
    return os.path.join(PET3D_DIR, key + '.png') if re.fullmatch(r'[0-9a-f]{20}', key or '') else ''


@app.route('/family-quiz/pet/snap', methods=['POST'])
def lqf_pet_snap():
    """孩子端把当前主宠的 3D 照片传上来（只认当前主宠这身打扮的编号；重新编码成 PNG、限 512 像素）。"""
    kid, _dev = _pet_kid_ctx()
    if kid is None:
        abort(403)
    p = _pet_main(kid.id)
    d = request.get_json(silent=True) or {}
    if p is None or not p.hatched:
        return jsonify(ok=False, error='还没有孵化的宠物')
    key = _pet3d_key(_pet_view(p, _pet_rest_now(kid.owner_id, kid.name))['look3d'])
    if d.get('key') != key:
        return jsonify(ok=False, error='打扮已经变了，刷新后再传')
    raw = str(d.get('png') or '')
    if not raw.startswith('data:image/png;base64,') or len(raw) > 1500000:
        return jsonify(ok=False, error='图片不对')
    try:
        from PIL import Image as _Ip
        im = _Ip.open(io.BytesIO(base64.b64decode(raw.split(',', 1)[1]))).convert('RGBA')
        im.thumbnail((512, 512))
        os.makedirs(PET3D_DIR, exist_ok=True)
        fp = _pet3d_path(key)
        im.save(fp + '.tmp', 'PNG')
        os.replace(fp + '.tmp', fp)
    except Exception as e:                                   # noqa: BLE001
        return jsonify(ok=False, error='图片读不出来：%s' % str(e)[:80])
    return jsonify(ok=True)


# —— v3.96 8 级形态插画（2026-10-24「打卡宠物根据 class-pet-garden 优化」「图标很好看，会展示每个等级的样子，首先要让孩子有趣、会来打卡」）——
PET_ART_DIR = os.path.join(BASE_DIR, 'static', 'pets')


def _pet_art_url(code, tier):
    if code not in LQP2.ART_SPECIES or not os.path.exists(os.path.join(PET_ART_DIR, code, 'lv%d.webp' % int(tier))):
        return ''
    return url_for('static', filename='pets/%s/lv%d.webp' % (code, int(tier)))


def _pet_art_view(p):
    """宠物现在的形态插画 + 8 个形态 + 下一个形态在几级。没有插画的物种返回 {}。"""
    if p is None or p.species not in LQP2.ART_SPECIES:
        return {}
    t = LQP2.art_tier(p.level or 1, p.evolved)
    nx = LQP2.art_next(p.level or 1, p.evolved)
    forms = [{'tier': i, 'name': LQP2.ART_TIER_NAMES[i - 1], 'level': LQP2.ART_TIER_LEVELS[i - 1], 'url': _pet_art_url(p.species, i)} for i in range(1, 9)]
    return {'art': _pet_art_url(p.species, t) if p.hatched else '', 'art_tier': t, 'art_tier_name': LQP2.ART_TIER_NAMES[t - 1], 'forms': forms,
            'art_next': ({'tier': nx[0], 'level': nx[1], 'name': LQP2.ART_TIER_NAMES[nx[0] - 1], 'url': _pet_art_url(p.species, nx[0])} if nx else None)}


@app.route('/family-quiz/pet/look/<name>')
def lqf_pet_look(name):
    if not re.fullmatch(r'[0-9a-f]{16}\.png', name or ''):
        abort(404)
    fp = os.path.join(PET_LOOK_DIR, name)
    if not os.path.exists(fp):
        abort(404)
    return send_file(fp, mimetype='image/png', max_age=86400 * 30)


# —— 精彩瞬间：孩子端用画布把洗澡 / 喂食 / 玩耍 / 跳舞 / 读书 录成几秒小视频，传上来存着（孩子相册 + 家长端「AI 宠物」页看）——
def _pet_moments(kid_id):
    try:
        return json.loads(get_setting('lqpet_moments:%d' % kid_id, '') or '[]') or []
    except ValueError:
        return []


def _pet_moment_view(kid, m):
    return dict(m, url=url_for('lqf_pet_moment_file', kid_id=kid.id, name=m['file']), label=LQAI.MOMENT_KINDS.get(m.get('kind'), ('✨', '精彩瞬间'))[1])


@app.route('/family-quiz/pet/moment', methods=['POST'])
def lqf_pet_moment_up():
    kid, _dev = _pet_kid_ctx()
    if kid is None:
        kid_t = request.form.get('t')
        if kid_t:
            dev = _lq_web_dev(kid_t)
            mem = (request.form.get('m') or '').strip()
            kid = _lq_kid(dev.owner_id, mem, create=False) if dev is not None and mem else None
        if kid is None:
            return _pet_api_err('认不出是谁（链接失效或没选孩子）', 403)
    cfg = _pet_cfg(kid.owner_id)
    if not cfg.get('moments', True):
        return _pet_api_err('爸爸妈妈关掉了精彩瞬间')
    f = request.files.get('file')
    kind = (request.form.get('kind') or 'play').strip()
    if f is None or kind not in LQAI.MOMENT_KINDS:
        return _pet_api_err('没收到视频')
    data = f.read(LQAI.MOMENT_MAX_BYTES + 1)
    if not data or len(data) > LQAI.MOMENT_MAX_BYTES:
        return _pet_api_err('视频太大了')
    head = data[:16]
    ext = 'mp4' if b'ftyp' in head else ('webm' if head[:4] == b'\x1a\x45\xdf\xa3' else '')
    if not ext:
        return _pet_api_err('不是视频文件')
    d = os.path.join(PET_MOMENT_DIR, str(kid.id))
    os.makedirs(d, exist_ok=True)
    name = '%s_%s_%s.%s' % (get_local_now().strftime('%Y%m%d%H%M%S'), kind, secrets.token_hex(3), ext)
    with open(os.path.join(d, name), 'wb') as fo:
        fo.write(data)
    p = _pet_main(kid.id)
    try:
        secs = max(1, min(60, int(float(request.form.get('secs') or 0))))
    except ValueError:
        secs = 0
    item = {'file': name, 'kind': kind, 'at': get_local_now().strftime('%Y-%m-%d %H:%M'), 'secs': secs,
            'title': LQAI.moment_title(kind, (p.name if p else '') or ''), 'size': len(data)}
    lst = _pet_moments(kid.id)
    lst.append(item)
    for old in lst[:-LQAI.MOMENT_KEEP]:
        try:
            os.remove(os.path.join(d, old['file']))
        except OSError:
            pass
    lst = lst[-LQAI.MOMENT_KEEP:]
    set_setting('lqpet_moments:%d' % kid.id, json.dumps(lst, ensure_ascii=False))
    return jsonify(ok=True, moment=_pet_moment_view(kid, item), n=len(lst))


@app.route('/family-quiz/pet/moments')
def lqf_pet_moments():
    kid, _dev = _pet_kid_ctx()
    if kid is None:
        return _pet_api_err('认不出是谁（链接失效或没选孩子）', 403)
    return jsonify(ok=True, items=[_pet_moment_view(kid, m) for m in reversed(_pet_moments(kid.id))])


@app.route('/family-quiz/pet/moment/<int:kid_id>/<name>')
def lqf_pet_moment_file(kid_id, name):
    kid, _dev = _pet_kid_ctx()
    if kid is None or kid.id != kid_id:
        if not (current_user.is_authenticated and (current_user.has_perm('lqfam.view') or current_user.role == 'admin')):
            return ('', 403)
        k2 = db.session.get(LqKid, kid_id)
        if k2 is None or not (k2.owner_id == current_user.id or _lq_all()):
            return ('', 403)
    if not re.fullmatch(r'[0-9]{14}_[a-z]+_[0-9a-f]{6}\.(webm|mp4)', name or ''):
        abort(404)
    fp = os.path.join(PET_MOMENT_DIR, str(kid_id), name)
    if not os.path.exists(fp):
        abort(404)
    return send_file(fp, mimetype='video/mp4' if name.endswith('.mp4') else 'video/webm', conditional=True, max_age=86400)


def _pet_ai_admin(oid, kids, cfg):
    """家长端「AI 宠物」页：每个孩子的精彩瞬间、最近聊天、今天聊了几句；本月花费。"""
    out = []
    for k in kids:
        p = _pet_main(k.id)
        out.append({'kid': k, 'moments': [_pet_moment_view(k, m) for m in reversed(_pet_moments(k.id))][:24],
                    'chat': list(reversed(_pet_chat_log(k.id)))[:60], 'chat_today': _pet_chat_count(k.id),
                    'look': '', 'pet': p})
        if p is not None and p.hatched:                        # v3.110 AI 公仔形象：三张图 + 现在穿着（和 3D、发给 AI 的同一份清单）
            _lk = _pet_view(p)['look3d']
            out[-1]['fig'] = _fig_view(_lk, oid, cfg, kick=False)
            out[-1]['ref'] = _fig_ref(k.id)
            out[-1]['look'] = out[-1]['fig'].get('img') or ''
            out[-1]['wear'] = LQFIG.wear_words(_lk.get('wear') or {}, _lk.get('wear', {}).get('evo', {}).get('s', '') if isinstance(_lk.get('wear', {}).get('evo'), dict) else '')
            out[-1]['form'] = '第 %d 个样子 · %s' % (_lk['form'], LQP2.ART_TIER_NAMES[_lk['form'] - 1])
    _m, spent = _pet_ai_spent()
    try:
        _ce = json.loads(get_setting('lqpet_chat_err', '') or '{}')
    except ValueError:
        _ce = {}
    for r in out:
        r['chat_err'] = _ce
    return out, spent


def _fig_admin_status():
    """后台「AI 公仔形象」：Key 能不能用、画好几张、还在排几件、最近失败原因。"""
    n = 0
    if os.path.isdir(PET_FIG_DIR):
        n = len([f for f in os.listdir(PET_FIG_DIR) if f.endswith('.png') and not f.endswith('_raw.png')])
    st = _fig_state()
    fails = sorted([dict(v, k=k) for k, v in st.items() if isinstance(v, dict) and v.get('fail_at')], key=lambda x: -float(x['fail_at']))
    with _FIG_LOCK:
        q = len(_FIG['q'])
        cur = dict(_FIG['cur']) if _FIG.get('cur') else None
        waiting = [{'who': j.get('who') or '', 'what': '基础形象' if j.get('base_only') else ('主图 + 表情' if j.get('vars') else '主图')}
                   for _k, j in sorted(_FIG['q'].items(), key=lambda x: x[1]['prio'])][:8]
    if cur:
        cur['secs'] = int(time.time() - cur.get('t0', time.time()))
    return {'key_ok': _lq_asr_cfg(False) is not None, 'done': n, 'queue': q, 'busy': _FIG['busy'], 'cur': cur, 'waiting': waiting,
            'fail': (fails[0].get('err') or '') if fails else '', 'fail_at': (datetime.fromtimestamp(float(fails[0]['fail_at'])).strftime('%m-%d %H:%M') if fails else '')}


# ═══════════════ v3.91.0 电脑端朗读用通义真人音（2026-10-24 现场「英语读题不清楚，朗读题目的时候也是一样」）═══════════════
#   原因：电脑端用 Windows 自带语音（System.Speech）—— 中文版 Windows 常常只装了中文语音「慧慧」，英语单词也拿中文语音念，含糊不清。
#   现在：电脑端把要读的话发过来，这里用 qwen3-tts-flash（Cherry，中英文都清楚）合成 WAV；全站按「文字 + 语种」缓存，同一句只合成一次，
#   电脑端也缓存在本机，第二次点立刻读。没配通义 Key / 超上限 / 出错 → 回 204，电脑端退回 Windows 语音。
LQ_TTS_DIR = os.path.join(LQ_MEDIA_DIR, 'tts')
LQ_TTS_DAILY = 3000                                          # 每台电脑每天最多新合成 3000 句（缓存命中不算）


@app.route('/api/lockquiz/tts', methods=['POST'])
def api_lockquiz_tts():
    dev = _lq_device_auth()
    if dev is None:
        return jsonify(ok=False, error='设备未配对或密钥不对'), 401
    d = request.get_json(silent=True) or {}
    fp = _lq_tts_file(d.get('text'), d.get('lang'), 'lq_tts_n:%d' % dev.id)
    if not fp:
        return ('', 204)
    return send_file(fp, mimetype='audio/wav', max_age=86400 * 30)


def _lq_tts_file(text, lang_code, limit_key):
    """通义真人音合成 + 全站缓存（同一句只合成一次）。没 Key / 超当天上限 / 出错 → None。电脑端朗读、网页听写共用。"""
    text = no_emoji(re.sub(r'\s+', ' ', str(text or '')).strip())[:300]
    lang = {'en': 'English', 'zh': 'Chinese'}.get(str(lang_code or ''), 'Auto')
    if not text:
        return None
    import hashlib as _hlt
    h = _hlt.sha1(('v1|%s|%s' % (lang, text)).encode('utf-8')).hexdigest()[:24]
    fp = os.path.join(LQ_TTS_DIR, h[:2], h + '.wav')
    if not os.path.exists(fp):
        if os.environ.get('OT_REGRESS') or _lq_asr_cfg(False) is None:
            return None
        got = {}
        _day = get_local_now().strftime('%Y-%m-%d')
        setting_json_update(limit_key, lambda d_: got.update(n=(int(d_.get('n') or 0) if d_.get('day') == _day else 0))
                            or d_.update(day=_day, n=got['n'] + 1))
        if got.get('n', 0) >= LQ_TTS_DAILY:
            return None
        try:
            r = _lq_ds('POST', '/api/v1/services/aigc/multimodal-generation/generation',
                       {'model': 'qwen3-tts-flash', 'input': {'text': text, 'voice': 'Cherry', 'language_type': lang}})
            url = ((r.get('output') or {}).get('audio') or {}).get('url')
            if not url:
                return None
            import urllib.request as _ult
            with _ult.urlopen(url, timeout=20) as rr_:
                data = rr_.read()
            if data[:4] != b'RIFF':
                return None
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            with open(fp + '.tmp', 'wb') as f:
                f.write(data)
            os.replace(fp + '.tmp', fp)
        except Exception:                                    # noqa: BLE001
            return None
    return fp


# —— 节日 AI 生图（PRD 3.9）：节前 30 天用通义万相生成当年节日宠物屋背景；与往年同节日比对，太像重画；
#    每个节日 ≤ 20 元、全年 ≤ 200 元；没配 Key / 超预算 / 失败 → 用模板配色兜底（一定有新东西）——
PET_FEST_DIR = os.path.join(os.path.dirname(LQF_MEDIA), 'pet_fest')
PET_FEST_PRICE = 0.14                                        # 万相文生图 元 / 张
PET_FEST_CAP_ONE, PET_FEST_CAP_YEAR = 20.0, 200.0


def _pet_fest_art_state():
    try:
        return json.loads(get_setting('lqpet_fest_art', '') or '{}') or {}
    except ValueError:
        return {}


def _pet_fest_art_key(code, year, seed=0):
    return '%s.%d.%d' % (code, int(year), int(seed or 0))


def _pet_fest_art_url(code, year, seed=0):
    st = _pet_fest_art_state().get(_pet_fest_art_key(code, year, seed)) or {}
    if st.get('status') == 'ok' and st.get('file') and os.path.exists(os.path.join(PET_FEST_DIR, st['file'])):
        return url_for('lqf_fest_art', name=st['file'])
    return ''


def _ahash(path):
    from PIL import Image
    im = Image.open(path).convert('L').resize((8, 8))
    px = list(im.getdata())
    avg = sum(px) / 64.0
    return ''.join('1' if p > avg else '0' for p in px)


def _pet_fest_art_gen(code, year, seed=0):
    """生成一张节日宠物屋背景。返回 (ok, 说明)。"""
    key = _pet_fest_art_key(code, year, seed)
    st_all = _pet_fest_art_state()
    one = st_all.get(key) or {}
    if one.get('status') == 'ok':
        return True, '已有'
    spent_year = sum(float(v.get('cost') or 0) for k, v in st_all.items() if isinstance(v, dict) and k.split('.')[1:2] == [str(year)])
    if float(one.get('cost') or 0) + PET_FEST_PRICE > PET_FEST_CAP_ONE or spent_year + PET_FEST_PRICE > PET_FEST_CAP_YEAR:
        setting_json_update('lqpet_fest_art', lambda d_: d_.setdefault(key, {}).update(status='over_budget'))
        return False, '超预算，用模板兜底'
    name = '生日' if code == 'birthday' else (LQP2.FEST.get(code) or (0, code))[1]
    zod = LQP2.zodiac(year)
    themes = {'spring': '红灯笼、春联、烟花、年夜饭', 'lantern': '花灯、汤圆、月亮', 'dragonboat': '龙舟、粽子、河边', 'midautumn': '圆月、玉兔、月饼、桂花',
              'winter': '雪花、饺子、暖炉', 'newyear': '烟花、彩带、气球', 'children': '气球、彩旗、游乐园', 'national': '红旗、烟花、城市夜景',
              'school': '书包、课桌、校门', 'teacher': '鲜花、黑板、爱心', 'labor': '小花园、工具、阳光', 'halloween': '南瓜灯、星空（不吓人）',
              'christmas': '圣诞树、雪人、礼物', 'examend': '书本、星星、暑假海边', 'birthday': '生日蛋糕、气球、彩带'}.get(code, '彩带、星星')
    tries = int(one.get('tries') or 0)
    prompt = ('儿童绘本风格的可爱房间背景插画，%d年%s主题（%s年），元素：%s。马卡龙柔和配色、圆润线条、温馨明亮，'
              '画面下方三分之一是地板，中间留空（放宠物），没有文字、没有人物、没有动物。第%d版。') % (year, name, zod, themes, tries + int(seed or 0) + 1)
    try:
        t = _lq_ds('POST', '/api/v1/services/aigc/text2image/image-synthesis', {
            'model': 'wanx2.1-t2i-turbo', 'input': {'prompt': prompt, 'negative_prompt': '文字, 水印, 恐怖, 暴力, 真人'},
            'parameters': {'size': '1280*720', 'n': 1}}, is_async=True)
        o = _lq_ds_task(t['output']['task_id'], 300)
        img = ((o.get('results') or [{}])[0]).get('url')
        if not img:
            raise RuntimeError('没返回图片')
        import urllib.request as _ufa
        os.makedirs(PET_FEST_DIR, exist_ok=True)
        fn = '%s_%d_%d_%d.png' % (code, year, int(seed or 0), tries)
        with _ufa.urlopen(img, timeout=60) as r, open(os.path.join(PET_FEST_DIR, fn), 'wb') as f:
            f.write(r.read())
    except Exception as e:                                   # noqa: BLE001
        _err = str(e)[:200]
        setting_json_update('lqpet_fest_art', lambda d_: d_.setdefault(key, {}).update(status='failed', err=_err))
        return False, '生成失败，用模板兜底'
    # 质检：和往年同节日比，太像就重画（最多 3 次）
    sim = None
    prev = [v for k, v in st_all.items() if isinstance(v, dict) and k.startswith(code + '.') and k != key and v.get('status') == 'ok' and v.get('hash')]
    hsh = _ahash(os.path.join(PET_FEST_DIR, fn))
    if prev:
        sim = max(sum(1 for a, b in zip(hsh, v['hash']) if a == b) / 64.0 for v in prev)
    too_close = sim is not None and sim > 0.9 and tries < 2
    setting_json_update('lqpet_fest_art', lambda d_: d_.setdefault(key, {}).update(
        status='retry' if too_close else 'ok', file=fn, hash=hsh, sim=sim, tries=tries + 1, prompt=prompt[:300],
        cost=round(float((d_.get(key) or {}).get('cost') or 0) + PET_FEST_PRICE, 2), at=get_local_now().strftime('%Y-%m-%d %H:%M')))
    if too_close:
        return _pet_fest_art_gen(code, year, seed)
    return True, '已生成'


def _pet_fest_art_tick(now=None):
    """每天 03:00 后：节前 30 天内的节日（任一家开着节日 AI 生图）还没有背景的，生成一张。每天最多 3 张。"""
    now = now or get_local_now()
    if now.strftime('%H:%M') < '03:00':
        return 0
    got = {}
    setting_json_update('lqpet_fest_art_day', lambda d_, _k=now.strftime('%Y-%m-%d'): got.update(first=d_.get('day') != _k) or d_.update(day=_k))
    if not got.get('first'):
        return 0
    todo = {}
    for oid in [x[0] for x in db.session.query(Pet.owner_id).distinct().all()]:
        cfg = _pet_cfg(oid)
        if not cfg.get('fest_ai', True):
            continue
        for y in (now.year, now.year + 1):
            for f in LQP2.fest_year_list(y, cfg.get('festivals') or {}, cfg.get('fest_seeds') or {}, cfg.get('exam_end') or []):
                dd = (datetime.strptime(f['date'], '%Y-%m-%d').date() - now.date()).days
                if f['on'] and -LQP2.FEST_WINDOW <= dd <= 30:
                    todo[_pet_fest_art_key(f['code'], f['year'], f['seed'])] = (f['code'], f['year'], f['seed'])
    n = 0
    st = _pet_fest_art_state()
    for k, (c, y, sd) in sorted(todo.items()):
        if (st.get(k) or {}).get('status') in ('ok', 'over_budget') or n >= 3:
            continue
        _pet_fest_art_gen(c, y, sd)
        n += 1
    return n


@app.route('/family-quiz/pet/fest-art/<name>')
def lqf_fest_art(name):
    if not re.fullmatch(r'[a-z]+_\d{4}_\d+_\d+\.png', name or ''):
        abort(404)
    fp = os.path.join(PET_FEST_DIR, name)
    if not os.path.exists(fp):
        abort(404)
    return send_file(fp, mimetype='image/png', max_age=86400 * 30)




# ═══════ 独立运行需要的部分（登录 / 账号 / 设置 / CRM 对接 / 换服务器地址 / 后台任务）在 lq_sys.py ═══════
import lq_sys  # noqa: E402,F401
lq_sys.boot()

# ═══════════════ 知序 AI 班级宠物积分中心（V0.2）═══════════════
# 班级宠物养成与互动投票路由已模块化至 routes/class_pets_routes.py
from routes.class_pets_routes import register_class_pets_routes as _register_class_pets_routes
_register_class_pets_routes(app, globals())


# 8 大创意模块与多邻国同步/积分惩罚路由已模块化至 routes/creative_routes.py
from routes.creative_routes import register_creative_routes as _register_creative_routes
_register_creative_routes(app, globals())


@app.route('/zhixu/ai-apps')
@login_required
def zhixu_ai_apps_plaza():
    if getattr(current_user, 'role', '') in {'student', 'parent'}:
        abort(403)
    cat = _load_ot_apps_catalog()
    history_rows = ZhixuAiAppHistory.query.filter_by(
        owner_id=current_user.id
    ).order_by(ZhixuAiAppHistory.id.desc()).limit(60).all()
    history_list = [{
        'id': h.id,
        'app_id': h.app_id,
        'app_name': h.app_name,
        'scene_name': h.scene_name,
        'grade': h.grade,
        'subject': h.subject,
        'prompt_text': h.prompt_text,
        'response_md': h.response_md,
        'created_at': h.created_at.strftime('%Y-%m-%d %H:%M') if h.created_at else '',
    } for h in history_rows]
    return render_template(
        'zhixu/ai_apps_plaza.html',
        scenes=cat['scenes'],
        apps=cat['apps'],
        total_apps=cat['total'],
        history_list=history_list,
    )


@app.route('/api/zhixu/ai-apps/run', methods=['POST'])
@login_required
def zhixu_ai_apps_run():
    if getattr(current_user, 'role', '') in {'student', 'parent'}:
        return jsonify({'ok': False, 'error': '无权限'}), 403
    data = request.get_json(silent=True) or {}
    app_id = str(data.get('app_id') or '').strip()[:64]
    app_name = str(data.get('app_name') or '知序 AI 教学助手').strip()[:120]
    scene_name = str(data.get('scene_name') or '').strip()[:80]
    grade = str(data.get('grade') or '').strip()[:40]
    subject = str(data.get('subject') or '').strip()[:40]
    input_text = str(data.get('input_text') or '').strip()
    prior = data.get('history') or []

    if not input_text:
        return jsonify({'ok': False, 'error': '请输入具体的教学需求、课文内容或学生作品'}), 400

    system_prompt = (
        f'你是「知序 AI · {app_name}」特级教研专家与一线名师助手。'
        f'当前应用分类：{scene_name or "智能教学"}。'
        '请紧扣中国中小学/幼儿园新课标与真实课堂教学场景，直接输出高质量、可直接打印/复制进课件或发给家长的专业成品。'
        '使用清晰的 Markdown 标题、项目符号与表格排版，不写空泛套话。'
    )
    user_ctx_parts = []
    if grade:
        user_ctx_parts.append(f'学段/年级：{grade}')
    if subject:
        user_ctx_parts.append(f'学科：{subject}')
    user_ctx_parts.append(f'应用：{app_name}')
    user_ctx_parts.append(f'需求内容：\n{input_text}')
    full_user_msg = '\n'.join(user_ctx_parts)

    messages = []
    if isinstance(prior, list):
        for m in prior[-6:]:
            if isinstance(m, dict) and m.get('role') in ('user', 'assistant') and m.get('content'):
                messages.append({'role': m['role'], 'content': str(m['content'])[:4000]})
    messages.append({'role': 'user', 'content': full_user_msg})

    ok, reply_text = _ai_call(
        messages,
        system=system_prompt,
        max_tokens=2800,
        source='zhixu_ai_apps',
        user_input=f'[{app_name}] {input_text[:200]}',
    )
    is_fallback = False
    if not ok:
        err_s = str(reply_text or '')
        if any(k in err_s for k in ('未配置', '没有配置', 'API Key', 'api_key', '未设置')):
            is_fallback = True
            reply_text = (
                f'### ✨ {app_name} · 结构化参考方案\n\n'
                f'> 当前系统尚未配置在线大模型 API Key，已为您自动生成可直接修改使用的教学框架（管理员在「系统设置 → AI 设置」配置 API Key 后即可启用实时大模型生成）。\n\n'
                f'- **适用学段**：{grade or "全学段"}\n'
                f'- **所属学科**：{subject or "综合学科"}\n'
                f'- **核心主题**：{input_text[:120]}\n\n'
                f'#### 一、教学/任务目标\n1. 紧扣核心素养，明确知识与能力达成指标。\n2. 结合课堂情境，设计可观察、可评价的学习任务。\n\n'
                f'#### 二、实施步骤与内容要点\n1. **情境导入（3-5分钟）**：结合学生生活经验提出驱动性问题。\n2. **核心探究（15-20分钟）**：围绕「{input_text[:40]}」开展分层任务与互动展示。\n3. **巩固提升（8-10分钟）**：设置梯度练习与同伴互评，结合班级宠物积分即时激励。\n\n'
                f'#### 三、评价与作业建议\n- 课堂表现：积极发言 +1 积分，合作展示 +2 积分。\n- 分层作业：基础巩固题 + 拓展实践题。\n'
            )
        else:
            return jsonify({'ok': False, 'error': err_s or 'AI 生成失败，请稍后重试'}), 502

    row = ZhixuAiAppHistory(
        owner_id=current_user.id,
        app_id=app_id,
        app_name=app_name,
        scene_name=scene_name,
        grade=grade,
        subject=subject,
        prompt_text=input_text[:4000],
        response_md=reply_text,
    )
    db.session.add(row)
    db.session.commit()

    return jsonify({
        'ok': True,
        'content': reply_text,
        'fallback': is_fallback,
        'history_id': row.id,
        'app_name': row.app_name,
        'created_at': row.created_at.strftime('%Y-%m-%d %H:%M') if row.created_at else '',
    })


@app.route('/api/zhixu/ai-apps/history/delete', methods=['POST'])
@login_required
def zhixu_ai_apps_history_delete():
    if getattr(current_user, 'role', '') in {'student', 'parent'}:
        return jsonify({'ok': False, 'error': '无权限'}), 403
    data = request.get_json(silent=True) or {}
    hid = data.get('id')
    row = ZhixuAiAppHistory.query.filter_by(id=hid, owner_id=current_user.id).first()
    if not row:
        return jsonify({'ok': False, 'error': '记录不存在'}), 404
    db.session.delete(row)
    db.session.commit()
    return jsonify({'ok': True})


# ═══════ CRM 级租户授权管理 + 可编辑邮箱通知模板 + 豆包风格语音学习助手 ═══════
_DEFAULT_EMAIL_TEMPLATES = [
    {
        'code': 'account_opened',
        'name': '开通账号通知邮件',
        'subject': '【{{brand}}】您的专属账号已开通',
        'variables_hint': '{{brand}} {{username}} {{password}} {{role_name}} {{login_url}}',
        'body_html': (
            '<div style="font-family:Microsoft YaHei,sans-serif;max-width:600px;margin:0 auto;padding:24px;border:1px solid #e2e8f0;border-radius:14px">'
            '<h2 style="color:#2563eb;margin-top:0">欢迎使用 {{brand}}</h2>'
            '<p>您好，管理员已为您开通系统账号：</p>'
            '<ul><li><strong>登录账号：</strong>{{username}}</li>'
            '<li><strong>初始密码：</strong>{{password}}</li>'
            '<li><strong>账号角色：</strong>{{role_name}}</li></ul>'
            '<p><a href="{{login_url}}" style="display:inline-block;padding:10px 22px;background:#2563eb;color:#fff;border-radius:8px;text-decoration:none;font-weight:bold">立即登录系统</a></p>'
            '<p style="color:#64748b;font-size:12px">首次登录后请及时修改密码，祝您使用愉快！</p></div>'
        ),
    },
    {
        'code': 'tenant_opened',
        'name': '开通租户 / 学校授权邮件',
        'subject': '【{{brand}}】租户「{{tenant_name}}」授权已正式开通',
        'variables_hint': '{{brand}} {{tenant_name}} {{plan_name}} {{expire_at}} {{modules}} {{contact_name}} {{login_url}}',
        'body_html': (
            '<div style="font-family:Microsoft YaHei,sans-serif;max-width:600px;margin:0 auto;padding:24px;border:1px solid #e2e8f0;border-radius:14px">'
            '<h2 style="color:#0f9d7a;margin-top:0">🎉 租户授权开通成功</h2>'
            '<p>尊敬的 {{contact_name}}，您好：</p>'
            '<p>贵校/机构 <strong>{{tenant_name}}</strong> 已完成 {{brand}} 租户授权开通：</p>'
            '<ul><li><strong>授权套餐：</strong>{{plan_name}}</li>'
            '<li><strong>已开通模块：</strong>{{modules}}</li>'
            '<li><strong>授权有效期至：</strong>{{expire_at}}</li></ul>'
            '<p><a href="{{login_url}}" style="display:inline-block;padding:10px 22px;background:#0f9d7a;color:#fff;border-radius:8px;text-decoration:none;font-weight:bold">进入管理门户</a></p></div>'
        ),
    },
    {
        'code': 'tenant_updated',
        'name': '租户续期 / 权限变更通知邮件',
        'subject': '【{{brand}}】租户「{{tenant_name}}」授权与权限已更新',
        'variables_hint': '{{brand}} {{tenant_name}} {{plan_name}} {{expire_at}} {{modules}} {{contact_name}} {{login_url}}',
        'body_html': (
            '<div style="font-family:Microsoft YaHei,sans-serif;max-width:600px;margin:0 auto;padding:24px;border:1px solid #e2e8f0;border-radius:14px">'
            '<h2 style="color:#2563eb;margin-top:0">租户授权配置已更新</h2>'
            '<p>尊敬的 {{contact_name}}：</p>'
            '<p>租户 <strong>{{tenant_name}}</strong> 的最新授权信息如下：</p>'
            '<ul><li><strong>套餐版本：</strong>{{plan_name}}</li>'
            '<li><strong>授权模块：</strong>{{modules}}</li>'
            '<li><strong>有效期至：</strong>{{expire_at}}</li></ul>'
            '<p><a href="{{login_url}}">点击登录查看详情</a></p></div>'
        ),
    },
    {
        'code': 'password_reset',
        'name': '密码重置通知邮件',
        'subject': '【{{brand}}】账号密码已重置通知',
        'variables_hint': '{{brand}} {{username}} {{password}} {{login_url}}',
        'body_html': (
            '<div style="font-family:Microsoft YaHei,sans-serif;max-width:600px;margin:0 auto;padding:24px;border:1px solid #e2e8f0;border-radius:14px">'
            '<h2 style="color:#f59e0b;margin-top:0">账号密码已重置</h2>'
            '<p>账号 <strong>{{username}}</strong> 的密码已由管理员重置为：<code>{{password}}</code></p>'
            '<p>请尽快前往 <a href="{{login_url}}">{{login_url}}</a> 登录并修改为个人密码。</p></div>'
        ),
    },
    {
        'code': 'homework_notice',
        'name': '学习与作业打卡提醒邮件',
        'subject': '【{{brand}}】今日学习任务与作业提醒',
        'variables_hint': '{{brand}} {{student_name}} {{task_title}} {{login_url}}',
        'body_html': (
            '<div style="font-family:Microsoft YaHei,sans-serif;max-width:600px;margin:0 auto;padding:24px;border:1px solid #e2e8f0;border-radius:14px">'
            '<h2 style="color:#6366f1;margin-top:0">📚 今日学习打卡提醒</h2>'
            '<p>{{student_name}} 同学/家长您好，今日学习任务：<strong>{{task_title}}</strong>。</p>'
            '<p>完成后即可领取宠物成长经验，快打开知序 AI 开始学习吧！</p></div>'
        ),
    },
]

_TENANT_MODULE_CATALOG = [
    ('ai_apps', 'AI 教师应用广场（370+）'),
    ('class_pets', '班级宠物中心'),
    ('teacher_workbench', '教师工作台（备课/出题/题库）'),
    ('grading', 'AI 智能阅卷'),
    ('learning_lock', '电脑锁屏学习与家庭打卡'),
    ('voice_assistant', 'AI 语音对话学习助手'),
]


def _ensure_default_email_templates():
    existing = {t.code for t in ZhixuEmailTemplate.query.all()}
    added = False
    for item in _DEFAULT_EMAIL_TEMPLATES:
        if item['code'] not in existing:
            db.session.add(ZhixuEmailTemplate(
                code=item['code'],
                name=item['name'],
                subject=item['subject'],
                body_html=item['body_html'],
                variables_hint=item['variables_hint'],
                enabled=True,
            ))
            added = True
    if added:
        db.session.commit()


def _render_email_vars(text, variables):
    import html as _html
    out = str(text or '')
    for k, v in (variables or {}).items():
        out = out.replace('{{' + str(k) + '}}', _html.escape(str(v or '')))
    return out


def _brand_name():
    return (get_setting('site_name', '') or get_setting('lq_brand', '知序 AI') or '知序 AI').strip()


def _aliyun_rpc_call(host, action, version, biz_params, access_key, access_secret):
    """Pure-stdlib Aliyun OpenAPI RPC v1.0 HMAC-SHA1 signed request (works for dypnsapi & dysmsapi)."""
    import hmac as _hmac, base64 as _b64, uuid as _uuid, urllib.parse as _up, urllib.request as _ur
    params = {
        'AccessKeyId': access_key,
        'Action': action,
        'Format': 'JSON',
        'RegionId': 'cn-hangzhou',
        'SignatureMethod': 'HMAC-SHA1',
        'SignatureNonce': _uuid.uuid4().hex,
        'SignatureVersion': '1.0',
        'Timestamp': datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ'),
        'Version': version,
    }
    for k, v in (biz_params or {}).items():
        if v is not None and v != '':
            params[k] = str(v)

    def _pct(s):
        return _up.quote(str(s), safe='~')

    canonical = '&'.join(f'{_pct(k)}={_pct(params[k])}' for k in sorted(params))
    string_to_sign = 'POST&%2F&' + _pct(canonical)
    sig = _b64.b64encode(_hmac.new((access_secret + '&').encode('utf-8'), string_to_sign.encode('utf-8'), hashlib.sha1).digest()).decode('utf-8')
    params['Signature'] = sig
    body = _up.urlencode(params).encode('utf-8')
    req = _ur.Request(f'https://{host}/', data=body, headers={'Content-Type': 'application/x-www-form-urlencoded'}, method='POST')
    with _ur.urlopen(req, timeout=12) as resp:
        return json.loads(resp.read().decode('utf-8', 'replace'))


def _send_sms(phone, text, code=None, operator_id=None, log_code='sms_notice'):
    phone = (phone or '').strip()
    if not phone or not re.fullmatch(r'[0-9+\-\s]{6,20}', phone):
        return False, '手机号码格式无效'
    if get_setting('sms_enabled', '0') != '1':
        return False, '短信通知功能当前已关闭（可在「邮箱与短信通知」中开启）'
    provider = (get_setting('sms_provider', 'aliyun_dypns') or 'aliyun_dypns').strip()
    api_url = (get_setting('sms_api_url', '') or '').strip()
    ak = (get_setting('sms_access_key', '') or '').strip()
    sk = (get_setting('sms_access_secret', '') or '').strip()
    sign = (get_setting('sms_sign_name', '') or _brand_name()).strip()
    tpl_code = (get_setting('sms_template_code', '') or '').strip()

    try:
        if provider == 'aliyun_dypns':
            # 阿里云个人短信验证（号码认证服务 dypnsapi.aliyuncs.com，个人开发者可开通）
            if not ak or not sk or not sign or not tpl_code:
                raise RuntimeError('请先填写阿里云 AccessKey ID、AccessKey Secret、签名名称与模板编号')
            vcode = code or '886622'
            res = _aliyun_rpc_call(
                'dypnsapi.aliyuncs.com', 'SendSmsVerifyCode', '2017-05-25',
                {
                    'PhoneNumber': phone,
                    'SignName': sign,
                    'TemplateCode': tpl_code,
                    'TemplateParam': json.dumps({'code': str(vcode), 'min': '5'}, ensure_ascii=False),
                },
                ak, sk,
            )
            if str(res.get('Code') or '').upper() == 'OK' or res.get('Success') is True:
                db.session.add(ZhixuEmailLog(template_code=log_code, to_email=phone, subject=f'[阿里个人短信] {text[:60]}', status='sent', error_msg='', operator_id=operator_id))
                db.session.commit()
                return True, '阿里云个人短信发送成功'
            raise RuntimeError(f"{res.get('Code', 'ERR')}: {res.get('Message', str(res)[:160])}")

        if provider in ('aliyun_dysms', 'aliyun'):
            # 阿里云标准短信服务（dysmsapi.aliyuncs.com）
            if not ak or not sk or not sign or not tpl_code:
                raise RuntimeError('请先填写阿里云 AccessKey ID、AccessKey Secret、签名名称与模板编号')
            tparam = {'code': str(code)} if code else {'msg': text[:60]}
            res = _aliyun_rpc_call(
                'dysmsapi.aliyuncs.com', 'SendSms', '2017-05-25',
                {
                    'PhoneNumbers': phone,
                    'SignName': sign,
                    'TemplateCode': tpl_code,
                    'TemplateParam': json.dumps(tparam, ensure_ascii=False),
                },
                ak, sk,
            )
            if str(res.get('Code') or '').upper() == 'OK':
                db.session.add(ZhixuEmailLog(template_code=log_code, to_email=phone, subject=f'[阿里云短信] {text[:60]}', status='sent', error_msg='', operator_id=operator_id))
                db.session.commit()
                return True, '阿里云短信发送成功'
            raise RuntimeError(f"{res.get('Code', 'ERR')}: {res.get('Message', str(res)[:160])}")

        # 第三方 HTTP 短信网关 / 腾讯云代理接口
        if not api_url:
            raise RuntimeError(f'尚未配置第三方短信网关接口地址（当前通道：{provider}）')
        import urllib.request as _ur
        payload = json.dumps({
            'provider': provider, 'phone': phone, 'message': text,
            'code': code or '', 'sign_name': sign, 'template_code': tpl_code,
            'access_key': ak, 'access_secret': sk,
        }, ensure_ascii=False).encode('utf-8')
        req = _ur.Request(api_url, data=payload, headers={'Content-Type': 'application/json'}, method='POST')
        with _ur.urlopen(req, timeout=10) as resp:
            status_code = getattr(resp, 'status', 200)
            if 200 <= status_code < 300:
                db.session.add(ZhixuEmailLog(template_code=log_code, to_email=phone, subject=f'[短信] {text[:60]}', status='sent', error_msg='', operator_id=operator_id))
                db.session.commit()
                return True, '短信发送成功'
            raise RuntimeError(f'HTTP {status_code}')
    except Exception as exc:
        err = str(exc)[:260]
        db.session.add(ZhixuEmailLog(template_code=log_code, to_email=phone, subject=f'[短信] {text[:60]}', status='failed', error_msg=err, operator_id=operator_id))
        db.session.commit()
        return False, err


def _send_template_email(code, to_email, variables=None, operator_id=None):
    _ensure_default_email_templates()
    to_email = (to_email or '').strip()
    if not to_email or '@' not in to_email:
        return False, '收件人邮箱格式无效'
    tpl = ZhixuEmailTemplate.query.filter_by(code=code).first()
    if not tpl:
        return False, f'邮件模板 {code} 不存在'
    if not tpl.enabled:
        return False, f'邮件模板「{tpl.name}」已停用'

    vars_map = dict(variables or {})
    vars_map.setdefault('brand', _brand_name())
    vars_map.setdefault('login_url', request.host_url.rstrip('/') + '/login')
    subject = _render_email_vars(tpl.subject, vars_map)
    body_html = _render_email_vars(tpl.body_html, vars_map)

    host = (get_setting('smtp_host', '') or '').strip()
    if not host:
        log = ZhixuEmailLog(template_code=code, to_email=to_email, subject=subject,
                            status='failed', error_msg='未配置 SMTP 服务器', operator_id=operator_id)
        db.session.add(log)
        db.session.commit()
        return False, '尚未在「系统设置」配置 SMTP 服务器地址'

    try:
        port = max(1, min(65535, int((get_setting('smtp_port', '465') or '465').strip())))
    except ValueError:
        port = 465
    security = (get_setting('smtp_security', 'ssl') or 'ssl').strip().lower()
    username = (get_setting('smtp_username', '') or '').strip()
    password = get_setting('smtp_password', '') or ''
    from_email = (get_setting('smtp_from_email', '') or username or '').strip()
    from_name = (get_setting('smtp_from_name', '') or _brand_name()).strip()
    if not from_email:
        return False, '未配置发件人邮箱'

    import smtplib
    from email.message import EmailMessage
    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = f'{from_name} <{from_email}>'
    msg['To'] = to_email
    msg.set_content(re.sub(r'<[^>]+>', '', body_html))
    msg.add_alternative(body_html, subtype='html')

    try:
        if security == 'ssl':
            with smtplib.SMTP_SSL(host, port, timeout=10) as client:
                if username and password:
                    client.login(username, password)
                client.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=10) as client:
                client.ehlo()
                if security == 'starttls':
                    client.starttls()
                    client.ehlo()
                if username and password:
                    client.login(username, password)
                client.send_message(msg)
        db.session.add(ZhixuEmailLog(
            template_code=code, to_email=to_email, subject=subject,
            status='sent', error_msg='', operator_id=operator_id,
        ))
        db.session.commit()
        return True, '邮件发送成功'
    except Exception as exc:
        err = str(exc)[:300]
        db.session.add(ZhixuEmailLog(
            template_code=code, to_email=to_email, subject=subject,
            status='failed', error_msg=err, operator_id=operator_id,
        ))
        db.session.commit()
        return False, err


def _send_raw_html_email(to_email, subject, body_html, code='system_report', operator_id=None):
    """Send rich HTML email via configured SMTP and record into ZhixuEmailLog."""
    to_email = (to_email or '').strip()
    if not to_email or '@' not in to_email:
        return False, '收件邮箱格式无效'
    host = (get_setting('smtp_host', '') or '').strip()
    if not host:
        return False, '尚未在「系统设置 / 邮箱模板」配置 SMTP 发信服务器'
    try:
        port = max(1, min(65535, int((get_setting('smtp_port', '465') or '465').strip())))
    except ValueError:
        port = 465
    security = (get_setting('smtp_security', 'ssl') or 'ssl').strip().lower()
    username = (get_setting('smtp_username', '') or '').strip()
    password = get_setting('smtp_password', '') or ''
    from_email = (get_setting('smtp_from_email', '') or username or '').strip()
    from_name = (get_setting('smtp_from_name', '') or _brand_name()).strip()
    if not from_email:
        return False, '未配置发件人邮箱'
    import smtplib
    from email.message import EmailMessage
    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = f'{from_name} <{from_email}>'
    msg['To'] = to_email
    msg.set_content(re.sub(r'<[^>]+>', '', body_html))
    msg.add_alternative(body_html, subtype='html')
    try:
        if security == 'ssl':
            with smtplib.SMTP_SSL(host, port, timeout=10) as client:
                if username and password:
                    client.login(username, password)
                client.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=10) as client:
                client.ehlo()
                if security == 'starttls':
                    client.starttls()
                    client.ehlo()
                if username and password:
                    client.login(username, password)
                client.send_message(msg)
        db.session.add(ZhixuEmailLog(
            template_code=code, to_email=to_email, subject=subject,
            status='sent', error_msg='', operator_id=operator_id,
        ))
        db.session.commit()
        return True, '邮件发送成功'
    except Exception as exc:
        err = str(exc)[:300]
        db.session.add(ZhixuEmailLog(
            template_code=code, to_email=to_email, subject=subject,
            status='failed', error_msg=err, operator_id=operator_id,
        ))
        db.session.commit()
        return False, err


def _all_perm_templates():
    import lq_sys as _sys
    builtin = list(getattr(_sys, '_BUILTIN_PERM_TEMPLATES', None) or getattr(_sys, 'BUILTIN_PERM_TEMPLATES', []) or [])
    return builtin + list(_sys._load_custom_perm_templates())


_TENANT_PLAN_PRESETS = [
    {
        'name': '标准校园版',
        'template_id': 'builtin_teacher',
        'max_teachers': 50,
        'max_students': 1000,
        'days': 365,
        'modules': ['ai_apps', 'class_pets', 'teacher_workbench', 'voice_assistant'],
        'desc': '适合中小学常规教学与班级宠物养成管理',
    },
    {
        'name': '旗舰全功能版',
        'template_id': 'builtin_school_admin',
        'max_teachers': 200,
        'max_students': 5000,
        'days': 365,
        'modules': ['ai_apps', 'class_pets', 'teacher_workbench', 'grading', 'learning_lock', 'voice_assistant'],
        'desc': '全校级全模块授权，含智能阅卷、电脑锁屏与 AI 语音助手',
    },
    {
        'name': '班主任专享版',
        'template_id': 'builtin_homeroom',
        'max_teachers': 20,
        'max_students': 300,
        'days': 365,
        'modules': ['ai_apps', 'class_pets', 'learning_lock', 'voice_assistant'],
        'desc': '聚焦班级宠物积分、家校锁屏协同与 AI 教学应用',
    },
    {
        'name': '集团多校区版',
        'template_id': 'builtin_admin',
        'max_teachers': 500,
        'max_students': 15000,
        'days': 730,
        'modules': ['ai_apps', 'class_pets', 'teacher_workbench', 'grading', 'learning_lock', 'voice_assistant'],
        'desc': '适合教育集团/多校区全功能总控授权与专属独立域名',
    },
    {
        'name': '试用体验版',
        'template_id': 'builtin_homeroom',
        'max_teachers': 10,
        'max_students': 100,
        'days': 30,
        'modules': ['ai_apps', 'class_pets', 'voice_assistant'],
        'desc': '30 天快速体验版，开通即用',
    },
]


def _load_tenant_domains():
    try:
        d = json.loads(get_setting('tenant_custom_domains_v1', '') or '{}')
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _save_tenant_domain(school_id, domain_val):
    doms = _load_tenant_domains()
    clean = re.sub(r'^https?://', '', (domain_val or '').strip(), flags=re.I).strip('/').split('/')[0][:120]
    if clean:
        doms[str(school_id)] = clean
    else:
        doms.pop(str(school_id), None)
    set_setting('tenant_custom_domains_v1', json.dumps(doms, ensure_ascii=False))
    return clean


def _append_tenant_plain_log(action_label, tenant_name, plaintext, operator_name=''):
    try:
        rows = json.loads(get_setting('tenant_ops_logs_v1', '') or '[]')
        if not isinstance(rows, list):
            rows = []
    except Exception:
        rows = []
    rows.insert(0, {
        'time': get_local_now().strftime('%Y-%m-%d %H:%M:%S'),
        'operator': operator_name or getattr(current_user, 'username', 'admin'),
        'action': action_label,
        'tenant': tenant_name or '全站系统',
        'plaintext': plaintext,
        'ip': (request.headers.get('X-Forwarded-For') or request.remote_addr or '').split(',')[0].strip()[:48],
    })
    set_setting('tenant_ops_logs_v1', json.dumps(rows[:120], ensure_ascii=False))


def _load_tenant_plain_logs():
    try:
        rows = json.loads(get_setting('tenant_ops_logs_v1', '') or '[]')
        return rows if isinstance(rows, list) else []
    except Exception:
        return []


def _gen_strong_init_password():
    import secrets as _sec
    alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghjkmnpqrstuvwxyz23456789'
    return 'Zx' + ''.join(_sec.choice(alphabet) for _ in range(6))


@app.route('/admin/tenants', methods=['GET', 'POST'])
@login_required
def admin_tenant_center():
    if getattr(current_user, 'role', '') != 'admin':
        abort(403)
    _ensure_default_email_templates()
    templates_list = _all_perm_templates()
    tpl_map = {t['id']: t for t in templates_list}
    plan_map = {p['name']: p for p in _TENANT_PLAN_PRESETS}
    mod_name_map = dict(_TENANT_MODULE_CATALOG)

    if request.method == 'POST':
        act = (request.form.get('action') or '').strip()
        if act == 'create_tenant':
            name = (request.form.get('name') or '').strip()[:120]
            plan_name = (request.form.get('plan_name') or '标准校园版').strip()[:60]
            preset = plan_map.get(plan_name) or _TENANT_PLAN_PRESETS[0]
            template_id = (request.form.get('template_id') or preset['template_id']).strip()[:64]
            modules = [m for m in request.form.getlist('modules') if m in mod_name_map]
            if not modules:
                modules = list(preset['modules'])
            max_teachers = max(1, min(5000, int(request.form.get('max_teachers') or preset['max_teachers'])))
            max_students = max(1, min(100000, int(request.form.get('max_students') or preset['max_students'])))
            expire_str = (request.form.get('expire_at') or '').strip()
            expire_dt = None
            if expire_str:
                try:
                    expire_dt = datetime.strptime(expire_str[:10], '%Y-%m-%d')
                except ValueError:
                    expire_dt = None
            else:
                expire_dt = get_local_now() + timedelta(days=int(preset.get('days', 365)))
            custom_domain = (request.form.get('custom_domain') or '').strip()
            contact_name = (request.form.get('contact_name') or '').strip()[:80]
            contact_email = (request.form.get('contact_email') or '').strip()[:160]
            notes = (request.form.get('notes') or '').strip()[:500]
            send_mail = request.form.get('send_mail') == '1'

            if not name:
                flash('请填写租户 / 学校名称', 'warning')
                return redirect(url_for('admin_tenant_center'))

            import secrets as _sec
            code = 'ZX' + _sec.token_hex(4).upper()
            school = ZhixuSchool(name=name, code=code, status='active', created_by_id=current_user.id)
            db.session.add(school)
            db.session.flush()
            lic = ZhixuTenantLicense(
                school_id=school.id, plan_name=plan_name, template_id=template_id,
                modules_json=json.dumps(modules, ensure_ascii=False),
                max_teachers=max_teachers, max_students=max_students,
                expire_at=expire_dt, contact_name=contact_name, contact_email=contact_email,
                status='active', notes=notes,
            )
            db.session.add(lic)
            saved_dom = _save_tenant_domain(school.id, custom_domain)
            tpl_nm = (tpl_map.get(template_id) or {}).get('name') or template_id
            exp_txt = expire_dt.strftime('%Y-%m-%d') if expire_dt else '长期有效'
            mods_txt = '、'.join(mod_name_map.get(m, m) for m in modules)
            _append_tenant_plain_log(
                '开通新租户',
                name,
                f'管理员 {current_user.username} 开通租户「{name}」（编码 {code}），授权套餐【{plan_name}】，'
                f'自动绑定权限模板【{tpl_nm}】，配额：教师 {max_teachers} 人 / 学生 {max_students} 人，'
                f'到期日：{exp_txt}，自定义域名：{saved_dom or "未设置"}，开通模块：{mods_txt}'
                + (f'，备注：{notes}' if notes else ''),
            )
            db.session.commit()
            msg = f'租户「{name}」已创建（编码 {code}）'
            if send_mail and contact_email:
                ok, emsg = _send_template_email('tenant_opened', contact_email, {
                    'tenant_name': name,
                    'plan_name': plan_name,
                    'expire_at': exp_txt,
                    'modules': mods_txt,
                    'contact_name': contact_name or '负责人',
                }, operator_id=current_user.id)
                msg += ('，通知邮件已发送' if ok else f'，但邮件发送失败：{emsg}')
            flash(msg, 'success')
            return redirect(url_for('admin_tenant_center'))

        if act == 'save_license':
            sid = int(request.form.get('school_id') or 0)
            school = ZhixuSchool.query.get(sid)
            if not school:
                flash('租户不存在', 'danger')
                return redirect(url_for('admin_tenant_center'))
            lic = ZhixuTenantLicense.query.filter_by(school_id=school.id).first()
            if not lic:
                lic = ZhixuTenantLicense(school_id=school.id)
                db.session.add(lic)
            lic.plan_name = (request.form.get('plan_name') or '标准校园版').strip()[:60]
            lic.template_id = (request.form.get('template_id') or 'builtin_homeroom').strip()[:64]
            modules = [m for m in request.form.getlist('modules') if m in mod_name_map]
            lic.modules_json = json.dumps(modules, ensure_ascii=False)
            lic.max_teachers = max(1, min(5000, int(request.form.get('max_teachers') or 50)))
            lic.max_students = max(1, min(100000, int(request.form.get('max_students') or 1000)))
            lic.status = (request.form.get('status') or 'active').strip()[:20]
            school.status = 'active' if lic.status == 'active' else 'suspended'
            lic.contact_name = (request.form.get('contact_name') or '').strip()[:80]
            lic.contact_email = (request.form.get('contact_email') or '').strip()[:160]
            lic.notes = (request.form.get('notes') or '').strip()[:500]
            saved_dom = _save_tenant_domain(school.id, request.form.get('custom_domain') or '')
            expire_str = (request.form.get('expire_at') or '').strip()
            if expire_str:
                try:
                    lic.expire_at = datetime.strptime(expire_str[:10], '%Y-%m-%d')
                except ValueError:
                    pass
            else:
                lic.expire_at = None
            lic.updated_at = get_local_now()

            applied_cnt = 0
            if request.form.get('apply_template_to_members') == '1' and lic.template_id in tpl_map:
                tpl = tpl_map[lic.template_id]
                perms_csv = ','.join(tpl.get('permissions') or [])
                mems = ZhixuSchoolMembership.query.filter_by(school_id=school.id, status='active').all()
                for m in mems:
                    if m.user and m.user.role != 'admin':
                        m.user.permissions = perms_csv
                        applied_cnt += 1
            tpl_nm = (tpl_map.get(lic.template_id) or {}).get('name') or lic.template_id
            exp_txt = lic.expire_at.strftime('%Y-%m-%d') if lic.expire_at else '长期有效'
            st_zh = {'active': '启用', 'suspended': '暂停授权', 'expired': '已到期'}.get(lic.status, lic.status)
            _append_tenant_plain_log(
                '修改租户授权',
                school.name,
                f'管理员 {current_user.username} 更新租户「{school.name}」授权：状态【{st_zh}】，套餐【{lic.plan_name}】，'
                f'绑定模板【{tpl_nm}】，自定义域名：{saved_dom or "未设置"}，到期日：{exp_txt}，'
                f'配额：教师 {lic.max_teachers} / 学生 {lic.max_students}'
                + (f'，已同步权限至 {applied_cnt} 名成员' if applied_cnt else ''),
            )
            db.session.commit()

            msg = f'租户「{school.name}」授权已保存'
            if applied_cnt:
                msg += f'，并已将权限模板批量同步至 {applied_cnt} 名成员'
            if request.form.get('send_mail') == '1' and lic.contact_email:
                ok, emsg = _send_template_email('tenant_updated', lic.contact_email, {
                    'tenant_name': school.name,
                    'plan_name': lic.plan_name,
                    'expire_at': exp_txt,
                    'modules': '、'.join(mod_name_map.get(m, m) for m in modules),
                    'contact_name': lic.contact_name or '负责人',
                }, operator_id=current_user.id)
                msg += ('，变更通知邮件已发送' if ok else f'，邮件发送失败：{emsg}')
            flash(msg, 'success')
            return redirect(url_for('admin_tenant_center'))

        if act == 'send_account_mail':
            uid = int(request.form.get('user_id') or 0)
            custom_uname = (request.form.get('custom_username') or '').strip()[:64]
            to_email = (request.form.get('to_email') or '').strip()[:160]
            init_pwd = (request.form.get('init_password') or '').strip()[:64] or _gen_strong_init_password()
            reset_pwd = request.form.get('reset_pwd') == '1'
            u = None
            created_new = False
            if custom_uname:
                u = User.query.filter_by(username=custom_uname).first()
                if not u:
                    u = User(
                        username=custom_uname,
                        role='user',
                        email=to_email or '',
                        active=True,
                        permissions=','.join((tpl_map.get('builtin_teacher') or {}).get('permissions') or []),
                    )
                    u.set_password(init_pwd)
                    db.session.add(u)
                    db.session.flush()
                    created_new = True
            if u is None and uid:
                u = User.query.get(uid)
            if not u:
                flash('请选择系统账号或填写要开通的新账号名', 'warning')
                return redirect(url_for('admin_tenant_center'))
            if reset_pwd and not created_new:
                u.set_password(init_pwd)
            if to_email and not u.email:
                u.email = to_email
            target_email = to_email or u.email
            _append_tenant_plain_log(
                '发送开通账号邮件',
                u.username,
                f'管理员 {current_user.username} 为账号「{u.username}」{"（新自动创建账号）" if created_new else ""}发送开通通知邮件至 {target_email or "未填邮箱"}，'
                f'{"已同步重置登录初始密码" if (reset_pwd or created_new) else "仅附带初始密码提示"}',
            )
            db.session.commit()
            if not target_email:
                flash(f'账号「{u.username}」已就绪（初始密码：{init_pwd}），但未填写收件邮箱未发邮件', 'warning')
                return redirect(url_for('admin_tenant_center'))
            ok, emsg = _send_template_email('account_opened', target_email, {
                'username': u.username,
                'password': init_pwd,
                'role_name': u.role,
            }, operator_id=current_user.id)
            flash(
                (f'账号「{u.username}」开通邮件已发送至 {target_email}（初始密码：{init_pwd}）' if ok else '发送失败：' + emsg),
                'success' if ok else 'danger',
            )
            return redirect(url_for('admin_tenant_center'))

    schools = ZhixuSchool.query.order_by(ZhixuSchool.id.desc()).limit(200).all()
    school_ids = [s.id for s in schools]
    lic_map = {l.school_id: l for l in ZhixuTenantLicense.query.filter(ZhixuTenantLicense.school_id.in_(school_ids)).all()} if school_ids else {}
    dom_map = _load_tenant_domains()
    teacher_cnt_map = dict(
        db.session.query(ZhixuSchoolMembership.school_id, db.func.count(ZhixuSchoolMembership.id))
        .filter(ZhixuSchoolMembership.school_id.in_(school_ids), ZhixuSchoolMembership.status == 'active')
        .group_by(ZhixuSchoolMembership.school_id).all()
    ) if school_ids else {}
    student_cnt_map = dict(
        db.session.query(ZhixuSchoolStudent.school_id, db.func.count(ZhixuSchoolStudent.id))
        .filter(ZhixuSchoolStudent.school_id.in_(school_ids))
        .group_by(ZhixuSchoolStudent.school_id).all()
    ) if school_ids else {}
    tenant_rows = []
    for s in schools:
        lic = lic_map.get(s.id)
        try:
            mods = json.loads(lic.modules_json) if lic and lic.modules_json else [k for k, _ in _TENANT_MODULE_CATALOG]
        except Exception:
            mods = [k for k, _ in _TENANT_MODULE_CATALOG]
        tenant_rows.append({
            'school': s, 'lic': lic, 'modules': mods,
            'custom_domain': dom_map.get(str(s.id), ''),
            'teacher_cnt': int(teacher_cnt_map.get(s.id, 0)),
            'student_cnt': int(student_cnt_map.get(s.id, 0)),
        })

    users_list = User.query.order_by(User.id.desc()).limit(200).all()
    return render_template(
        'zhixu/admin_tenants.html',
        tenant_rows=tenant_rows,
        module_catalog=_TENANT_MODULE_CATALOG,
        plan_presets=_TENANT_PLAN_PRESETS,
        perm_templates=templates_list,
        users_list=users_list,
        auto_init_pwd=_gen_strong_init_password(),
        ops_logs=_load_tenant_plain_logs()[:30],
        smtp_ready=bool((get_setting('smtp_host', '') or '').strip()),
    )


@app.route('/admin/tenants/<int:school_id>/ops-login', methods=['POST'])
@login_required
def admin_tenant_ops_login(school_id):
    """超级管理员运维免密码巡检登入指定租户工作空间（全程中文明码留痕，随时一键退回超管）"""
    if getattr(current_user, 'role', '') != 'admin':
        abort(403)
    school = ZhixuSchool.query.get_or_404(school_id)
    reason = (request.form.get('ops_reason') or '日常运维巡检与故障排查').strip()[:200]
    lic = ZhixuTenantLicense.query.filter_by(school_id=school.id).first()
    # 优先登入该租户的校管/教师账号；若尚无成员则自动创建租户专属运维校管账号
    mem = ZhixuSchoolMembership.query.filter_by(school_id=school.id, status='active').order_by(ZhixuSchoolMembership.id.asc()).first()
    target_user = mem.user if (mem and mem.user) else None
    if not target_user:
        ops_uname = ('ops_' + re.sub(r'[^a-zA-Z0-9]', '', school.code or str(school.id))).lower()[:32]
        target_user = User.query.filter_by(username=ops_uname).first()
        if not target_user:
            tpl_map = {t['id']: t for t in _all_perm_templates()}
            tpl = tpl_map.get(lic.template_id if lic else 'builtin_school_admin') or tpl_map.get('builtin_school_admin') or {}
            target_user = User(
                username=ops_uname,
                role='user',
                active=True,
                permissions=','.join(tpl.get('permissions') or []),
            )
            target_user.set_password(_gen_strong_init_password() + 'Ops!')
            db.session.add(target_user)
            db.session.flush()
        db.session.add(ZhixuSchoolMembership(school_id=school.id, user_id=target_user.id, role='school_admin', status='active'))
        db.session.flush()

    orig_id = current_user.id
    orig_name = current_user.username
    _append_tenant_plain_log(
        '运维免密登入租户',
        school.name,
        f'超级管理员 {orig_name} 以【运维免密巡检】身份登入租户「{school.name}」（编码 {school.code}），'
        f'接管账号：{target_user.username}，巡检原因：{reason}',
        operator_name=orig_name,
    )
    db.session.commit()

    session['_ops_impersonator_id'] = orig_id
    session['_ops_impersonator_name'] = orig_name
    session['_ops_tenant_name'] = school.name
    session['_ops_target_user'] = target_user.username
    login_user(target_user)
    flash(f'已进入租户「{school.name}」运维免密巡检模式（当前身份：{target_user.username}），点击顶部横幅可随时返回超管后台。', 'info')
    return redirect(url_for('app_portal'))


@app.route('/admin/ops-exit', methods=['POST', 'GET'])
@login_required
def admin_tenant_ops_exit():
    orig_id = session.pop('_ops_impersonator_id', None)
    orig_name = session.pop('_ops_impersonator_name', '')
    t_name = session.pop('_ops_tenant_name', '')
    t_user = session.pop('_ops_target_user', '')
    if not orig_id:
        return redirect(url_for('app_portal'))
    orig_admin = User.query.get(int(orig_id))
    if orig_admin and orig_admin.role == 'admin':
        login_user(orig_admin)
        _append_tenant_plain_log(
            '退出运维免密巡检',
            t_name,
            f'超级管理员 {orig_admin.username} 已退出租户「{t_name}」（原接管账号：{t_user}）的运维免密巡检模式，安全恢复超管身份',
            operator_name=orig_admin.username,
        )
        db.session.commit()
        flash(f'已安全退出租户「{t_name}」巡检模式，恢复超级管理员身份。', 'success')
        return redirect(url_for('admin_tenant_center'))
    return redirect(url_for('app_portal'))


@app.route('/admin/email-templates', methods=['GET', 'POST'])
@login_required
def admin_email_templates():
    if getattr(current_user, 'role', '') != 'admin':
        abort(403)
    _ensure_default_email_templates()

    if request.method == 'POST':
        act = (request.form.get('action') or '').strip()
        if act == 'save_smtp':
            set_setting('smtp_enabled', '1' if request.form.get('smtp_enabled') == '1' else '0')
            smtp_host = (request.form.get('smtp_host') or '').strip()
            if smtp_host and re.search(r'\s', smtp_host):
                flash('SMTP 服务器地址不能包含空格', 'danger')
                return redirect(url_for('admin_email_templates'))
            set_setting('smtp_host', smtp_host[:255])
            try:
                smtp_port = max(1, min(65535, int((request.form.get('smtp_port') or '465').strip())))
            except ValueError:
                smtp_port = 465
            set_setting('smtp_port', str(smtp_port))
            smtp_sec = (request.form.get('smtp_security') or 'ssl').strip().lower()
            if smtp_sec not in ('ssl', 'starttls', 'none'):
                smtp_sec = 'ssl'
            set_setting('smtp_security', smtp_sec)
            set_setting('smtp_username', (request.form.get('smtp_username') or '').strip()[:160])
            set_setting('smtp_from_email', (request.form.get('smtp_from_email') or '').strip()[:160])
            set_setting('smtp_from_name', (request.form.get('smtp_from_name') or '').strip()[:100])
            if request.form.get('smtp_password_clear') == '1':
                set_setting('smtp_password', '')
            elif (request.form.get('smtp_password') or '').strip():
                set_setting('smtp_password', request.form.get('smtp_password').strip())
            flash('SMTP 邮箱服务器配置已保存', 'success')
            return redirect(url_for('admin_email_templates'))
        if act == 'save_template':
            tid = int(request.form.get('id') or 0)
            tpl = ZhixuEmailTemplate.query.get(tid)
            if tpl:
                tpl.name = (request.form.get('name') or tpl.name).strip()[:100]
                tpl.subject = (request.form.get('subject') or tpl.subject).strip()[:200]
                tpl.body_html = request.form.get('body_html') or tpl.body_html
                tpl.enabled = request.form.get('enabled') == '1'
                tpl.updated_at = get_local_now()
                db.session.commit()
                flash(f'邮件模板「{tpl.name}」已保存', 'success')
        elif act == 'create_template':
            code = re.sub(r'[^a-z0-9_]+', '_', (request.form.get('code') or '').strip().lower())[:64]
            name = (request.form.get('name') or '').strip()[:100]
            subject = (request.form.get('subject') or '').strip()[:200]
            body_html = (request.form.get('body_html') or '').strip()
            if not code or not name or not subject:
                flash('请完整填写模板编码、名称与邮件主题', 'warning')
            elif ZhixuEmailTemplate.query.filter_by(code=code).first():
                flash(f'模板编码 {code} 已存在', 'warning')
            else:
                db.session.add(ZhixuEmailTemplate(
                    code=code, name=name, subject=subject,
                    body_html=body_html or '<p>{{brand}} 系统通知</p>',
                    variables_hint=(request.form.get('variables_hint') or '{{brand}} {{username}} {{login_url}}')[:255],
                    enabled=True,
                ))
                db.session.commit()
                flash(f'自定义邮件模板「{name}」已创建', 'success')
        elif act == 'save_sms':
            set_setting('sms_enabled', '1' if request.form.get('sms_enabled') == '1' else '0')
            set_setting('sms_login_verify_enabled', '1' if request.form.get('sms_login_verify_enabled') == '1' else '0')
            set_setting('email_login_verify_enabled', '1' if request.form.get('email_login_verify_enabled') == '1' else '0')
            set_setting('sms_provider', (request.form.get('sms_provider') or 'custom_webhook').strip()[:40])
            set_setting('sms_api_url', (request.form.get('sms_api_url') or '').strip()[:300])
            set_setting('sms_access_key', (request.form.get('sms_access_key') or '').strip()[:160])
            if request.form.get('sms_secret_clear') == '1':
                set_setting('sms_access_secret', '')
            elif (request.form.get('sms_access_secret') or '').strip():
                set_setting('sms_access_secret', request.form.get('sms_access_secret').strip()[:200])
            set_setting('sms_sign_name', (request.form.get('sms_sign_name') or '').strip()[:60])
            set_setting('sms_template_code', (request.form.get('sms_template_code') or '').strip()[:80])
            flash('第三方短信与验证码登录配置已保存', 'success')
            return redirect(url_for('admin_email_templates'))
        elif act == 'test_sms':
            phone = (request.form.get('test_phone') or '').strip()
            ok, smsg = _send_sms(phone, f'【{_brand_name()}】这是一条第三方短信通道测试消息，验证码 886622。', code='886622', operator_id=current_user.id, log_code='sms_test')
            flash('测试短信已发送至 ' + phone if ok else '短信测试失败：' + smsg, 'success' if ok else 'danger')
            return redirect(url_for('admin_email_templates'))
        elif act == 'test_template':
            code = (request.form.get('code') or '').strip()
            to_email = (request.form.get('to_email') or '').strip()
            ok, emsg = _send_template_email(code, to_email, {
                'username': current_user.username,
                'password': 'Zx2026(测试)',
                'role_name': '学校管理员',
                'tenant_name': '示范实验小学',
                'plan_name': '旗舰校园版',
                'expire_at': '2027-12-31',
                'modules': 'AI 教师应用广场、班级宠物中心、AI 语音助手',
                'contact_name': current_user.username,
                'student_name': '林子涵',
                'task_title': '三年级上册第三单元单词打卡',
            }, operator_id=current_user.id)
            flash('测试邮件已发送至 ' + to_email if ok else '测试发送失败：' + emsg, 'success' if ok else 'danger')
        return redirect(url_for('admin_email_templates'))

    tpls = ZhixuEmailTemplate.query.order_by(ZhixuEmailTemplate.id.asc()).all()
    logs = ZhixuEmailLog.query.order_by(ZhixuEmailLog.id.desc()).limit(50).all()
    smtp_cfg = {
        'enabled': get_setting('smtp_enabled', '0') == '1',
        'host': get_setting('smtp_host', '') or '',
        'port': get_setting('smtp_port', '465') or '465',
        'security': get_setting('smtp_security', 'ssl') or 'ssl',
        'username': get_setting('smtp_username', '') or '',
        'has_password': bool(get_setting('smtp_password', '')),
        'from_email': get_setting('smtp_from_email', '') or '',
        'from_name': get_setting('smtp_from_name', '') or _brand_name(),
    }
    sms_cfg = {
        'enabled': get_setting('sms_enabled', '0') == '1',
        'login_verify': get_setting('sms_login_verify_enabled', '0') == '1',
        'email_verify': get_setting('email_login_verify_enabled', '0') == '1',
        'provider': get_setting('sms_provider', 'custom_webhook') or 'custom_webhook',
        'api_url': get_setting('sms_api_url', '') or '',
        'access_key': get_setting('sms_access_key', '') or '',
        'has_secret': bool(get_setting('sms_access_secret', '')),
        'sign_name': get_setting('sms_sign_name', '') or _brand_name(),
        'template_code': get_setting('sms_template_code', '') or '',
    }
    return render_template(
        'zhixu/admin_email_templates.html',
        templates=tpls,
        logs=logs,
        smtp_cfg=smtp_cfg,
        sms_cfg=sms_cfg,
        smtp_host=smtp_cfg['host'],
        smtp_from=smtp_cfg['from_email'] or smtp_cfg['username'],
    )


@app.route('/api/auth/send-verify-code', methods=['POST'])
def api_auth_send_verify_code():
    data = request.get_json(silent=True) or {}
    target = str(data.get('target') or '').strip()[:120]
    channel = str(data.get('channel') or '').strip().lower()
    if not target:
        return jsonify({'ok': False, 'error': '请输入已注册的手机号或邮箱'}), 400
    is_email = (channel == 'email') or ('@' in target and channel != 'sms')
    if is_email:
        if '@' not in target:
            return jsonify({'ok': False, 'error': '请输入正确的电子邮箱地址'}), 400
        if get_setting('email_login_verify_enabled', '0') != '1':
            return jsonify({'ok': False, 'error': '管理员未开启邮箱验证码登录'}), 403
        u = User.query.filter(User.email == target).first()
        if not u:
            return jsonify({'ok': False, 'error': '该邮箱尚未注册，请先联系管理员开通账号后再登录'}), 404
    else:
        if not re.fullmatch(r'[0-9+\-\s]{6,20}', target):
            return jsonify({'ok': False, 'error': '请输入正确的手机号码'}), 400
        if get_setting('sms_login_verify_enabled', '0') != '1':
            return jsonify({'ok': False, 'error': '管理员已关闭短信验证码登录'}), 403
        u = User.query.filter(User.phone == target).first()
        if not u:
            return jsonify({'ok': False, 'error': '该手机号尚未注册，请先联系管理员开通账号后再登录'}), 404
    if not u.is_active:
        return jsonify({'ok': False, 'error': '该账号已停用，请联系管理员'}), 403
    last_ts = float(session.get('login_vcode_at') or 0)
    if time.time() - last_ts < 45:
        return jsonify({'ok': False, 'error': '发送过于频繁，请 45 秒后再试'}), 429
    import random as _rnd
    code = ''.join(str(_rnd.randint(0, 9)) for _ in range(6))
    if is_email:
        ok, msg = _send_template_email('account_opened', target, {
            'username': u.username, 'password': f'本次登录验证码：{code}（5分钟内有效）', 'role_name': u.role,
        })
    else:
        ok, msg = _send_sms(target, f'【{_brand_name()}】您的登录验证码是 {code}，5 分钟内有效，请勿泄露。', code=code, log_code='sms_verify')
    if not ok:
        return jsonify({'ok': False, 'error': msg}), 502
    session['login_vcode'] = code
    session['login_vcode_target'] = target
    session['login_vcode_uid'] = u.id
    session['login_vcode_at'] = time.time()
    return jsonify({'ok': True, 'msg': '验证码已发送至已注册' + ('邮箱' if is_email else '手机号') + '，5 分钟内有效'})


# ═══════ 电脑远程管控（默认开启，家长后台可一键关闭知序小豆、控制分应用权限或直接关闭整台电脑使用）═══════
_DEFAULT_VIDEO_KEYWORDS = 'bilibili,哔哩哔哩,抖音,douyin,快手,kuaishou,爱奇艺,iqiyi,腾讯视频,优酷,youku,芒果tv,youtube,西瓜视频,虎牙,斗鱼,小红书,potplayer,vlc,qqlive,qyclient,电影,电视剧,直播'

_DEFAULT_REMOTE_CONTROL = {
    'computer_enabled': True,
    'xiaodou_enabled': True,
    'xiaodou_homework_only': False,
    'allow_learning': True,
    'allow_pets': True,
    'allow_duolingo': True,
    'allow_science_lab': True,
    'allow_quiet_book': False,
    'allow_perler_beads': False,
    'allow_beatbox': False,
    'allow_guka_squishy': False,
    'allow_story_book': False,
    'allow_dream_town': False,
    'allow_ai_apps': False,
    'allow_wechat_checkin': True,
    'allow_online_class': True,
    'allow_screen_tools': False,
    'video_guard_enabled': True,
    'video_guard_keywords': _DEFAULT_VIDEO_KEYWORDS,
    'eye_care_enabled': True,
    'eye_rest_202020_enabled': True,
    'bedtime_lock_enabled': False,
    'bedtime_start': '21:30',
    'bedtime_end': '07:00',
    'pet_time_limit_min': 15,
    'ai_apps_time_limit_min': 20,
    'xiaodou_time_limit_min': 30,
    'wechat_time_limit_min': 10,
    'online_class_time_limit_min': 45,
    'lock_message': '家长已在后台暂时关闭本电脑的使用，请先休息一下或联系家长重新开启。',
}


def _get_device_remote_control(dev):
    rc = dict(_DEFAULT_REMOTE_CONTROL)
    if dev and dev.config_json:
        try:
            cfg = json.loads(dev.config_json)
            if isinstance(cfg, dict) and isinstance(cfg.get('remote_control'), dict):
                raw = cfg['remote_control']
                rc['computer_enabled'] = bool(raw.get('computer_enabled', True))
                rc['xiaodou_enabled'] = bool(raw.get('xiaodou_enabled', True))
                rc['xiaodou_homework_only'] = bool(raw.get('xiaodou_homework_only', False))
                rc['allow_learning'] = bool(raw.get('allow_learning', True))
                rc['allow_pets'] = bool(raw.get('allow_pets', True))
                rc['allow_duolingo'] = bool(raw.get('allow_duolingo', True))
                rc['allow_science_lab'] = bool(raw.get('allow_science_lab', True))
                rc['allow_quiet_book'] = bool(raw.get('allow_quiet_book', False))
                rc['allow_perler_beads'] = bool(raw.get('allow_perler_beads', False))
                rc['allow_beatbox'] = bool(raw.get('allow_beatbox', False))
                rc['allow_guka_squishy'] = bool(raw.get('allow_guka_squishy', False))
                rc['allow_story_book'] = bool(raw.get('allow_story_book', False))
                rc['allow_dream_town'] = bool(raw.get('allow_dream_town', False))
                rc['allow_ai_apps'] = bool(raw.get('allow_ai_apps', False))
                rc['allow_wechat_checkin'] = bool(raw.get('allow_wechat_checkin', True))
                rc['allow_online_class'] = bool(raw.get('allow_online_class', True))
                rc['allow_screen_tools'] = bool(raw.get('allow_screen_tools', False))
                rc['video_guard_enabled'] = bool(raw.get('video_guard_enabled', True))
                rc['eye_care_enabled'] = bool(raw.get('eye_care_enabled', True))
                rc['eye_rest_202020_enabled'] = bool(raw.get('eye_rest_202020_enabled', True))
                rc['bedtime_lock_enabled'] = bool(raw.get('bedtime_lock_enabled', False))
                rc['bedtime_start'] = str(raw.get('bedtime_start') or '21:30').strip()[:5]
                rc['bedtime_end'] = str(raw.get('bedtime_end') or '07:00').strip()[:5]
                rc['pet_time_limit_min'] = max(5, min(180, int(raw.get('pet_time_limit_min') or 15)))
                rc['ai_apps_time_limit_min'] = max(5, min(180, int(raw.get('ai_apps_time_limit_min') or 20)))
                rc['xiaodou_time_limit_min'] = max(5, min(180, int(raw.get('xiaodou_time_limit_min') or 30)))
                rc['wechat_time_limit_min'] = max(3, min(60, int(raw.get('wechat_time_limit_min') or 10)))
                rc['online_class_time_limit_min'] = max(10, min(180, int(raw.get('online_class_time_limit_min') or 45)))
                rc['study_lock_seq'] = int(raw.get('study_lock_seq') or 0)
                rc['unlock_now_seq'] = int(raw.get('unlock_now_seq') or 0)
                kw = str(raw.get('video_guard_keywords') or '').strip()
                if kw:
                    rc['video_guard_keywords'] = kw[:500]
                msg = str(raw.get('lock_message') or '').strip()
                if msg:
                    rc['lock_message'] = msg[:200]
        except Exception:
            pass
    return rc


def _save_device_remote_control(dev, rc):
    cfg = {}
    if dev.config_json:
        try:
            parsed = json.loads(dev.config_json)
            if isinstance(parsed, dict):
                cfg = parsed
        except Exception:
            cfg = {}
    cfg['remote_control'] = {
        'computer_enabled': bool(rc.get('computer_enabled', True)),
        'xiaodou_enabled': bool(rc.get('xiaodou_enabled', True)),
        'xiaodou_homework_only': bool(rc.get('xiaodou_homework_only', False)),
        'allow_learning': bool(rc.get('allow_learning', True)),
        'allow_pets': bool(rc.get('allow_pets', True)),
        'allow_duolingo': bool(rc.get('allow_duolingo', True)),
        'allow_science_lab': bool(rc.get('allow_science_lab', True)),
        'allow_quiet_book': bool(rc.get('allow_quiet_book', False)),
        'allow_perler_beads': bool(rc.get('allow_perler_beads', False)),
        'allow_beatbox': bool(rc.get('allow_beatbox', False)),
        'allow_guka_squishy': bool(rc.get('allow_guka_squishy', False)),
        'allow_story_book': bool(rc.get('allow_story_book', False)),
        'allow_dream_town': bool(rc.get('allow_dream_town', False)),
        'allow_ai_apps': bool(rc.get('allow_ai_apps', False)),
        'allow_wechat_checkin': bool(rc.get('allow_wechat_checkin', True)),
        'allow_online_class': bool(rc.get('allow_online_class', True)),
        'allow_screen_tools': bool(rc.get('allow_screen_tools', False)),
        'video_guard_enabled': bool(rc.get('video_guard_enabled', True)),
        'eye_care_enabled': bool(rc.get('eye_care_enabled', True)),
        'eye_rest_202020_enabled': bool(rc.get('eye_rest_202020_enabled', True)),
        'bedtime_lock_enabled': bool(rc.get('bedtime_lock_enabled', False)),
        'bedtime_start': str(rc.get('bedtime_start') or '21:30').strip()[:5],
        'bedtime_end': str(rc.get('bedtime_end') or '07:00').strip()[:5],
        'pet_time_limit_min': max(5, min(180, int(rc.get('pet_time_limit_min') or 15))),
        'ai_apps_time_limit_min': max(5, min(180, int(rc.get('ai_apps_time_limit_min') or 20))),
        'xiaodou_time_limit_min': max(5, min(180, int(rc.get('xiaodou_time_limit_min') or 30))),
        'wechat_time_limit_min': max(3, min(60, int(rc.get('wechat_time_limit_min') or 10))),
        'online_class_time_limit_min': max(10, min(180, int(rc.get('online_class_time_limit_min') or 45))),
        'study_lock_seq': int(rc.get('study_lock_seq') or 0),
        'unlock_now_seq': int(rc.get('unlock_now_seq') or 0),
        'video_guard_keywords': str(rc.get('video_guard_keywords') or _DEFAULT_VIDEO_KEYWORDS).strip()[:500],
        'lock_message': str(rc.get('lock_message') or _DEFAULT_REMOTE_CONTROL['lock_message']).strip()[:200],
    }
    dev.config_json = json.dumps(cfg, ensure_ascii=False)
    dev.config_version = int(dev.config_version or 0) + 1


def _auth_device_key(raw_key):
    raw_key = (raw_key or '').strip()
    if not raw_key or len(raw_key) < 12:
        return None
    h = LQR.key_hash(raw_key)
    dev = LqDevice.query.filter(
        LqDevice.is_active == True,
        db.or_(LqDevice.key_hash == h, LqDevice.prev_key_hash == h),
    ).first()
    return dev


def _resolve_assistant_actor():
    """Returns (owner_id, dev_or_none, rc_dict, error_tuple_or_none)."""
    dev_token = (
        request.args.get('device_token')
        or request.headers.get('X-Device-Key')
        or (request.get_json(silent=True) or {}).get('device_token')
        or request.cookies.get('zhixu_dev_token')
        or ''
    ).strip()
    if getattr(current_user, 'is_authenticated', False) and not dev_token:
        return current_user.id, None, dict(_DEFAULT_REMOTE_CONTROL), None
    if dev_token:
        dev = _auth_device_key(dev_token)
        if not dev:
            if getattr(current_user, 'is_authenticated', False):
                return current_user.id, None, dict(_DEFAULT_REMOTE_CONTROL), None
            return None, None, None, ('设备配对令牌无效或已解绑，请重新配对电脑', 401)
        rc = _get_device_remote_control(dev)
        if not rc['computer_enabled']:
            return None, dev, rc, (rc['lock_message'], 403)
        if not rc['xiaodou_enabled']:
            return None, dev, rc, ('家长已在后台暂时关闭「知序小豆」AI 语音助手', 403)
        return (dev.owner_id or 0), dev, rc, None
    return None, None, None, ('请先登录账号，或在已配对的孩子电脑上打开', 401)


def _lq_load_cfg(dev):
    """安全解析设备 config_json 配置字典，避免空值或异常 JSON 导致 500。"""
    try:
        cfg = json.loads(getattr(dev, 'config_json', '') or '{}')
        return cfg if isinstance(cfg, dict) else {}
    except Exception:
        return {}


# 电脑端远程管控、设备配对、人脸核验与锁屏打卡接口已模块化至 routes/lockquiz_device_routes.py
from routes.lockquiz_device_routes import register_lockquiz_device_routes as _register_lockquiz_device_routes
_register_lockquiz_device_routes(app, globals())


# /desktop/bound、知序小豆 AI 语音助手、截屏工坊与客户端下载路由已模块化至 routes/desktop_assistant_routes.py
from routes.desktop_assistant_routes import register_desktop_assistant_routes as _register_desktop_assistant_routes
_register_desktop_assistant_routes(app, globals())

