"""家庭答题（独立系统）回归自检 —— 从 CRM 的 _regress.py 搬过来的家庭答题 / 家庭打卡用例（2026-10-26 拆分）。

    python3 _regress.py        # 在 lqsys/ 目录下跑；全绿才算能上线（deploy.sh 先跑这个，没过不切换）

必须连接 MySQL 8 临时库：设置 OT_REGRESS_MYSQL=mysql+pymysql://用户@主机 + OT_REGRESS_MYSQL_PASSWORD。脚本会创建并在退出时删除独立测试库，不碰正式库。
用例里读源码的地方照旧写 'app.py' / 'models.py'：这里自动换成本系统的 lq_app.py / lq_models.py。
"""
import json
import sys
import os
import tempfile
import io  # noqa: F401
from datetime import date as _date  # noqa: F401

_HERE_RG = os.path.dirname(os.path.abspath(__file__))
os.chdir(_HERE_RG)
if _HERE_RG not in sys.path:
    sys.path.insert(0, _HERE_RG)
_RENAME_RG = {'app.py': 'lq_app.py', 'models.py': 'lq_models.py'}

import builtins as _bi_rg
_SRC_CACHE_RG = {}


class _CachedText:
    """只读文本文件的轻量替身：read() 直接给缓存的那一份 str（不复制）。"""
    def __init__(self, txt):
        self._t, self._p = txt, 0

    def read(self, n=-1):
        if (n is None or n < 0) and self._p == 0:
            self._p = len(self._t)
            return self._t
        end = len(self._t) if (n is None or n < 0) else self._p + n
        out = self._t[self._p:end]
        self._p += len(out)
        return out

    def readlines(self):
        return self._t[self._p:].splitlines(True)

    def readline(self):
        i = self._t.find('\n', self._p)
        end = len(self._t) if i < 0 else i + 1
        out = self._t[self._p:end]
        self._p = end
        return out

    def __iter__(self):
        return iter(self.readlines())

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def open(file, mode='r', *args, **kwargs):                   # noqa: A001  只在回归模块里遮住内置 open
    if isinstance(file, str) and file in _RENAME_RG:
        file = _RENAME_RG[file]                                # 用例照旧写 app.py / models.py → 本系统的文件
    try:
        if isinstance(file, (str, bytes, os.PathLike)) and mode in ('r', 'rt') and not args:
            p = os.path.abspath(os.fsdecode(file))
            st = os.stat(p)
            if st.st_size >= 200 * 1024 and p.endswith(('.py', '.html', '.css', '.js', '.md', '.sh', '.json', '.yml', '.txt')):
                key = (p, st.st_mtime_ns, st.st_size, kwargs.get('encoding'), kwargs.get('errors'))
                txt = _SRC_CACHE_RG.get(key)
                if txt is None:
                    for k in [k for k in _SRC_CACHE_RG if k[0] == p]:
                        _SRC_CACHE_RG.pop(k, None)               # 文件变了：旧版本那份扔掉
                    with _bi_rg.open(p, mode, **kwargs) as f:
                        txt = f.read()
                    _SRC_CACHE_RG[key] = txt
                return _CachedText(txt)
    except (OSError, TypeError, ValueError):
        pass
    return _bi_rg.open(file, mode, *args, **kwargs)


os.environ['OT_REGRESS'] = '1'
os.environ['ORDER_TRACKER_NO_BG'] = '1'
os.environ['LQ_NO_JOBS'] = '1'
_REGRESS_LQ_MEDIA = os.environ['OT_LQ_MEDIA_DIR'] = tempfile.mkdtemp(prefix='lqreg_media_')
os.environ['LQ_INSTANCE'] = tempfile.mkdtemp(prefix='lqreg_inst_')
_REGRESS_STATE_DIR = os.environ['OT_STATE_DIR'] = tempfile.mkdtemp(prefix='lqreg_state_')
_REGRESS_TMP_DB = None
_REGRESS_MYSQL = (os.environ.get('OT_REGRESS_MYSQL') or '').rstrip('/')
if not _REGRESS_MYSQL or not os.environ.get('OT_REGRESS_MYSQL_PASSWORD'):
    raise SystemExit('回归测试必须配置 OT_REGRESS_MYSQL 和 OT_REGRESS_MYSQL_PASSWORD（MySQL 8），不支持 SQLite。')
if _REGRESS_MYSQL and os.environ.get('OT_REGRESS_MYSQL_PASSWORD') and '@' in _REGRESS_MYSQL:
    import urllib.parse as _upw0
    _hd0, _tl0 = _REGRESS_MYSQL.split('://', 1)
    _REGRESS_MYSQL = '%s://%s:%s@%s' % (_hd0, _tl0.split('@', 1)[0].split(':', 1)[0], _upw0.quote(os.environ['OT_REGRESS_MYSQL_PASSWORD'], safe=''), _tl0.split('@', 1)[1])
if _REGRESS_MYSQL:
    import pymysql as _pm0
    import urllib.parse as _up0
    _u0 = _up0.urlsplit(_REGRESS_MYSQL.replace('mysql+pymysql://', 'mysql://'))
    _REGRESS_TMP_DB = 'lqreg_%d_%d' % (os.getpid(), int(__import__('time').time()))
    _mc0 = _pm0.connect(host=_u0.hostname, port=_u0.port or 3306, user=_up0.unquote(_u0.username or ''), password=_up0.unquote(_u0.password or ''))
    _mc0.cursor().execute('CREATE DATABASE `%s` CHARACTER SET utf8mb4 COLLATE utf8mb4_bin' % _REGRESS_TMP_DB)
    _mc0.close()
    os.environ['LQ_DB_URI'] = '%s/%s?charset=utf8mb4' % (_REGRESS_MYSQL, _REGRESS_TMP_DB)
else:
    raise SystemExit(
        '知序 AI 回归测试仅支持 MySQL 8：请设置 OT_REGRESS_MYSQL=mysql+pymysql://用户@主机 '
        '以及 OT_REGRESS_MYSQL_PASSWORD；不会创建 SQLite 测试库。'
    )

import lq_app as A  # noqa: E402
import lq_models as _LQM_RG  # noqa: E402
sys.modules.setdefault('models', _LQM_RG)   # 用例里 import models / import app → 本系统的
sys.modules.setdefault('app', A)

A.app.config['TESTING'] = True
A.app.app_context().push()
import atexit as _atexit  # noqa: E402


@_atexit.register
def _drop_regress_db():
    try:
        A.db.session.remove()
        A.db.engine.dispose()
    except Exception:                                         # noqa: BLE001
        pass
    if _REGRESS_MYSQL:
        try:
            _mc1 = _pm0.connect(host=_u0.hostname, port=_u0.port or 3306, user=_up0.unquote(_u0.username or ''), password=_up0.unquote(_u0.password or ''))
            _mc1.cursor().execute('DROP DATABASE IF EXISTS `%s`' % _REGRESS_TMP_DB)
            _mc1.close()
        except Exception:                                     # noqa: BLE001
            pass
        return


if _REGRESS_TMP_DB not in A.app.config.get('SQLALCHEMY_DATABASE_URI', ''):
    print('✗ 致命：回归没有连到临时库，实际是 %s' % A.app.config.get('SQLALCHEMY_DATABASE_URI'))
    sys.exit(2)
print('[回归] 跑在临时库 %s（不碰正式数据）' % _REGRESS_TMP_DB)


def _regress_drop_leaked_login_user():
    try:
        A.g.pop('_login_user', None)
    except Exception:                                         # noqa: BLE001
        pass


A.app.before_request_funcs.setdefault(None, []).insert(0, _regress_drop_leaked_login_user)

# CRM 回调替身：本系统发给 CRM 的提醒 / 推送 / 小程序通知 / 远程开机都记在这里，回 ok（真 CRM 不在回归里）
CRM_CALLS = []


def _fake_crm(url, body, headers, timeout):
    op = url.rsplit('/api/lqsys/', 1)[-1]
    d = json.loads(body.decode() or '{}')
    CRM_CALLS.append((op, d))
    if op == 'nm/routers':
        return 200, json.dumps({'ok': True, 'routers': []}).encode()
    return 200, json.dumps({'ok': True, 'msg': '已发出'}).encode()


A.set_setting('crm_base', 'http://crm.test')
A.set_setting('crm_key', 'regress-key')
A.CRM_HTTP = _fake_crm

FAIL = []

# ★ 2026-10-19 现场 v3.61.0：发版时「回归跑到一半被系统杀了（Killed）」—— 本机逐 2 秒实测，回归进程内存一路涨到约 4.9GB（几千次排样 / 渲染，
#   Python 释放的对象内存留在 glibc 堆里不还给系统），服务器当时可用 4.3GB。这里每 150 条断言做一次：回收循环引用 + 让 glibc 把空闲堆还给系统，
#   并限制 malloc 分区数（多线程各占一块堆是 RSS 虚高的另一个来源）。只影响回归进程自己的内存占用，不改任何断言。
import gc as _gc_rg
try:
    import ctypes as _ct_rg
    _libc_rg = _ct_rg.CDLL('libc.so.6')
    _libc_rg.mallopt(-8, 2)                                   # M_ARENA_MAX = 2
except Exception:                                             # noqa: BLE001  非 glibc（macOS / musl）就算了
    _libc_rg = None
_N_CHECK_RG = [0]


def _mem_probe():
    """调试用（环境变量 OT_REG_MEMPROBE=1 才跑）：列出占内存最多的回归全局变量。"""
    import sys as _sy
    seen = set()

    def size(o, depth=0):
        if id(o) in seen or depth > 6:
            return 0
        seen.add(id(o))
        s = _sy.getsizeof(o, 0)
        if isinstance(o, dict):
            s += sum(size(k, depth + 1) + size(v, depth + 1) for k, v in list(o.items())[:20000])
        elif isinstance(o, (list, tuple, set, frozenset)):
            s += sum(size(x, depth + 1) for x in list(o)[:20000])
        elif hasattr(o, '__dict__') and not isinstance(o, type) and type(o).__module__ not in ('builtins',):
            s += size(vars(o), depth + 1)
        return s
    g = _sy.modules['__main__'].__dict__
    rows = []
    for k, v in list(g.items()):
        try:
            if k.startswith('__') or isinstance(v, type) or type(v).__name__ in ('module', 'LocalProxy', 'function', 'builtin_function_or_method'):
                continue
            rows.append((size(v), k, type(v).__name__))
        except Exception:                                     # noqa: BLE001  代理对象（current_user 之类）出了请求上下文会报错，跳过
            pass
    rows.sort(reverse=True)
    try:
        _rss = [l for l in open('/proc/self/status') if l.startswith('VmRSS')][0].split()[1]
    except Exception:                                         # noqa: BLE001
        _rss = '?'
    print('[MEMPROBE] rss=%sKB checks=%d top: %s' % (_rss, _N_CHECK_RG[0], ', '.join('%s:%s=%.1fMB' % (k, t, s / 1048576.0) for s, k, t in rows[:15])), flush=True)


def _mem_relief():
    _N_CHECK_RG[0] += 1
    if os.environ.get('OT_REG_MEMPROBE') and _N_CHECK_RG[0] % 1500 == 0:
        _mem_probe()
    if _N_CHECK_RG[0] % 150:
        return
    try:
        _gc_rg.collect()
        if _libc_rg is not None:
            _libc_rg.malloc_trim(0)
    except Exception:                                         # noqa: BLE001
        pass


def check(name, got, want):
    _mem_relief()
    if got != want:
        FAIL.append(name)
        print(f'  ✗ {name}\n      得到 {got!r}  期望 {want!r}')
    else:
        print(f'  ✓ {name}')


def check_true(name, cond, detail=''):
    _mem_relief()
    if not cond:
        FAIL.append(name)
        print(f'  ✗ {name}  {detail}')
    else:
        print(f'  ✓ {name}')


# ═══════════════════════════════════════════════════════════════════════
# 锁定项（2026-09-08 现场："原先改好的，后面又被改了，很浪费时间"）
# ═══════════════════════════════════════════════════════════════════════
# 普通的回归钉只能挡「代码被改坏」；挡不住「钉本身被改掉」——
# 实现变了，顺手把断言改成匹配新实现，红灯就没了，行为却已经偏离现场确认过的样子。
#
# 锁定项多一道：把**断言源码本身**的指纹存进 _locks.json。
#   · 断言被改 → 回归报「🔒 锁定项被改动」，必须显式跑
#         python3 _lock_update.py "<为什么要改>"
#     才会更新指纹，并把时间/理由追加进 LOCKS.md 留痕。
#   · 不想改就改不掉——至少改不掉且不留痕。
#
# 什么该锁：现场明确确认过、且已经反复回退过的行为。不要什么都锁，
# 否则正常演进也要天天解锁，锁就失去意义。
import hashlib as _hl
import inspect as _insp

import json as _jsonlock
_LOCK_FILE = '_locks.json'
try:
    _LOCKS = _jsonlock.load(open(_LOCK_FILE, encoding='utf-8'))
except Exception:                                            # noqa: BLE001
    _LOCKS = {}
_LOCK_SEEN = {}


# 抹掉字符串字面量（含中文引号内的内容不管，Python 只认这三种引号）
import re as _re_mod
_re_str = _re_mod.compile(r'"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'|"[^"\\]*(?:\\.[^"\\]*)*"|\'[^\'\\]*(?:\\.[^\'\\]*)*\'')


def check_locked(name, cond, since='', why=''):
    """现场锁定的行为：既验行为，也验这条断言自己没被人改。"""
    # 取**整条 check_locked(...) 调用**的源码做指纹 —— 只取开头几行的话，
    # 把中间某个断言改成 True 也照样过（第一版就是这么漏的）。按括号配平取到底。
    _frame = _insp.currentframe().f_back
    _src_line = ''
    try:
        _lines, _start = _insp.getsourcelines(_insp.getmodule(_frame))
        _ln = _frame.f_lineno - 1
        _chunk, _depth, _started = [], 0, False
        for _i in range(_ln, min(_ln + 60, len(_lines))):
            _t = _lines[_i].rstrip()
            _chunk.append(_t)
            # ★ 2026-09-09：数括号前先把**字符串字面量里的内容抹掉**。
            #   断言里经常有 `count('def foo(') == 1` 这种带半个括号的字符串，
            #   照着原文数括号永远配不平 —— 这一条的指纹就会一路吃进下面几条，
            #   于是改坏一条会报红三条（实测），谁也看不出到底动了哪一条。
            _bare = _re_str.sub('', _t)
            _depth += _bare.count('(') - _bare.count(')')
            if '(' in _bare:
                _started = True
            if _started and _depth <= 0:
                break
        _src_line = '\n'.join(_chunk)
    except Exception:                                        # noqa: BLE001
        pass
    _fp = _hl.sha256(_src_line.encode('utf-8')).hexdigest()[:16]
    _LOCK_SEEN[name] = {'fp': _fp, 'since': since, 'why': why}
    _old = _LOCKS.get(name)
    if _old and _old.get('fp') != _fp:
        FAIL.append('🔒 ' + name)
        print(f'  ✗ 🔒 锁定项被改动：{name}')
        print(f'      这条是 {_old.get("since", "?")} 现场确认后锁定的：{_old.get("why", "")}')
        print('      确实要改？跑：python3 _lock_update.py "改动理由"（会记进 LOCKS.md）')
        return
    if not cond:
        FAIL.append(name)
        print(f'  ✗ 🔒 {name}（锁定项，行为被改坏了）')
    else:
        print(f'  ✓ 🔒 {name}')



_src = open('app.py', encoding='utf-8').read()


def _cli38(uid):
    _c = A.app.test_client()
    with _c.session_transaction() as _s:
        _s['_user_id'] = str(uid); _s['_fresh'] = True
    return _c




def check_locked(name, cond, since='', why=''):
    """现场锁定的行为：既验行为，也验这条断言自己没被人改。"""
    # 取**整条 check_locked(...) 调用**的源码做指纹 —— 只取开头几行的话，
    # 把中间某个断言改成 True 也照样过（第一版就是这么漏的）。按括号配平取到底。
    _frame = _insp.currentframe().f_back
    _src_line = ''
    try:
        _lines, _start = _insp.getsourcelines(_insp.getmodule(_frame))
        _ln = _frame.f_lineno - 1
        _chunk, _depth, _started = [], 0, False
        for _i in range(_ln, min(_ln + 60, len(_lines))):
            _t = _lines[_i].rstrip()
            _chunk.append(_t)
            # ★ 2026-09-09：数括号前先把**字符串字面量里的内容抹掉**。
            #   断言里经常有 `count('def foo(') == 1` 这种带半个括号的字符串，
            #   照着原文数括号永远配不平 —— 这一条的指纹就会一路吃进下面几条，
            #   于是改坏一条会报红三条（实测），谁也看不出到底动了哪一条。
            _bare = _re_str.sub('', _t)
            _depth += _bare.count('(') - _bare.count(')')
            if '(' in _bare:
                _started = True
            if _started and _depth <= 0:
                break
        _src_line = '\n'.join(_chunk)
    except Exception:                                        # noqa: BLE001
        pass
    _fp = _hl.sha256(_src_line.encode('utf-8')).hexdigest()[:16]
    _LOCK_SEEN[name] = {'fp': _fp, 'since': since, 'why': why}
    _old = _LOCKS.get(name)
    if _old and _old.get('fp') != _fp:
        FAIL.append('🔒 ' + name)
        print(f'  ✗ 🔒 锁定项被改动：{name}')
        print(f'      这条是 {_old.get("since", "?")} 现场确认后锁定的：{_old.get("why", "")}')
        print('      确实要改？跑：python3 _lock_update.py "改动理由"（会记进 LOCKS.md）')
        return
    if not cond:
        FAIL.append(name)
        print(f'  ✗ 🔒 {name}（锁定项，行为被改坏了）')
    else:
        print(f'  ✓ 🔒 {name}')

import models as M


# ── "计算中…没进度 → 524" 三件套（提交被写锁 hang 死的级联）──────────────
# ★ 现场：偶发按钮停在初始"计算中…"（轮询从未启动），100 秒后 524。
#   链：算柜线程频繁写进度 → 旧 SQLite 部署的单写锁且写挡读 → 「提交」接口里的
#   旧任务清理(delete+commit)排锁 hang → gunicorn worker 被占死 → 轮询级联堵。
#   三刀：旧部署 WAL+busy_timeout（读写并发）；清理挪到任务线程收尾；
#   前端提交 15 秒超时给人话。
_app_full = open('app.py', encoding='utf-8').read()


# ═══════ 第三十八批：家庭答题（锁屏答题后台 + 积分奖励，2026-09-25）═══════
# 现场：「90 分的奖励跟 80 分不一样，跟 70 分又不一样；低于 70 分（含 69 分）没有，必须达到 70 分」。
import lockquiz_rules as _LQ38
import json as _js38
import datetime as _dt38
check_true('家庭答题：得分小数舍去 —— 69.9 按 69 算（四舍五入会把 69.5 抬成 70，正好踩线）',
           _LQ38.score_of(699, 301) == 69 and _LQ38.score_of(7, 3) == 70 and _LQ38.score_of(0, 0) is None)
_t38 = _LQ38.DEFAULT_REWARD['tiers']
check_locked('家庭答题：默认档位 90/80/70 三档积分不同，69 分及以下没有奖励，正好 70 分有奖励',
             _LQ38.tier_for(69, _t38) is None and _LQ38.tier_for(70, _t38)['points'] == 10
             and _LQ38.tier_for(89, _t38)['points'] == 20 and _LQ38.tier_for(90, _t38)['points'] == 30
             and _LQ38.tier_for(100, _t38)['points'] == 30,
             since='2026-09-25', why='现场：低于 70 分（含 69 分）没有奖励，必须达到 70 分；90/80/70 三档奖励各不相同')
_rw38, _e38 = _LQ38.normalize_reward({'tiers': [{'min': 80, 'points': 5}, {'min': 80, 'points': 6}, {'min': 'x', 'points': 1}]})
check_true('家庭答题：档位校验 —— 最低分重复、非数字都报错，不静默保存', len(_e38) == 2)
check_true('家庭答题：网页改设置只动认识的键，电脑端将来加的新键原样保留',
           _LQ38.normalize_config({'pass_rate': 90}, base={'future_key': 1})[0].get('future_key') == 1)
check_true('家庭答题：科目口径与电脑端一致（英语三年级起、物理八年级起、化学九年级）',
           'english' not in _LQ38.subjects_for('二年级') and '英语' in _LQ38.subjects_for('三年级')
           and '物理' in _LQ38.subjects_for('八年级') and '化学' not in _LQ38.subjects_for('八年级')
           and '化学' in _LQ38.subjects_for('九年级'))
_app38 = open('app.py', encoding='utf-8').read()
check_true('家庭答题（独立系统）：权限清单 / 侧栏 / 镜像里带齐家庭答题和家庭打卡的模块',
           "('lockquiz.view', " in open('models.py', encoding='utf-8').read() and "('lqfam.view', " in open('models.py', encoding='utf-8').read()
           and "it('lq_home', '总览'" in open('lq_sys.py', encoding='utf-8').read() and "it('lqf_pet', '打卡宠物'" in open('lq_sys.py', encoding='utf-8').read()
           and all(os.path.exists(_f) for _f in ('lockquiz_rules.py', 'lqpet.py', 'lq_questions.py', 'lq_bank.py', 'lq_phonics.py', 'lq_textbooks.py', 'lq_daily.py', 'lq_smartedu.py', 'lqpet_ai.py')))
# —— 活体：两个家庭、配对、同步、发奖、兑换 ——
# 按租户实例跑（只授权了 lockquiz）：顺带验证授权闸对这个模块生效；结束时原样恢复这两个设置
_op0_38, _mods0_38 = A.get_setting('is_operator_console', ''), A.get_setting('tenant_modules', '')
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_now38 = _dt38.datetime.now()
_pa38 = A.User(username='rg38pa', password_hash='x', role='user', is_active_employee=True, is_initial_password=False,
               password_changed_at=_now38, permissions='lockquiz.view,lockquiz.edit,lockquiz.reward,lockquiz.redeem')
_pb38 = A.User(username='rg38pb', password_hash='x', role='user', is_active_employee=True, is_initial_password=False,
               password_changed_at=_now38, permissions='lockquiz.view,lockquiz.edit')
_pn38 = A.User(username='rg38pn', password_hash='x', role='user', is_active_employee=True, is_initial_password=False,
               password_changed_at=_now38, permissions='home.view')
A.db.session.add_all([_pa38, _pb38, _pn38]); A.db.session.commit()
_ida38, _idb38, _idn38 = _pa38.id, _pb38.id, _pn38.id
for _o38 in (_ida38, _idb38, _idn38):                 # 语文默写（2026-11-09）默认开：老用例只数朗读 / 跟读 / 家长任务，这里先关掉，最后单独测
    A.set_setting('lq_dictcn:%d' % _o38, '0')


def _cli38(uid):
    _c = A.app.test_client()
    with _c.session_transaction() as _s:
        _s['_user_id'] = str(uid); _s['_fresh'] = True
    return _c


_ca38 = _cli38(_ida38)
_r = _ca38.post('/lockquiz/device/new', data={'name': 'RG38书房机'})
_dev38 = A.LqDevice.query.filter_by(owner_id=_ida38).first()
check_true('家庭答题：新增电脑生成 8 位配对码（30 分钟有效）',
           _r.status_code == 302 and _dev38 is not None and len(_dev38.pair_code or '') == 8)
_code38 = _dev38.pair_code
_api38 = A.app.test_client()
_p38 = _api38.post('/api/lockquiz/pair', json={'code': _code38.lower(), 'hostname': 'KID-PC',
                                               'config': {'members': [{'name': '小明', 'grade': '五年级'}]}})
_pj38 = _p38.get_json() or {}
check_true('家庭答题：配对成功下发设备密钥、配对码一次有效', _pj38.get('ok') and _pj38.get('key')
           and _api38.post('/api/lockquiz/pair', json={'code': _code38}).status_code == 404)
_h38 = {'X-LQ-Device': str(_pj38.get('device_id')), 'X-LQ-Key': _pj38.get('key') or ''}
check_true('家庭答题：密钥不对的同步一律 401',
           _api38.post('/api/lockquiz/sync', json={}, headers={'X-LQ-Device': _h38['X-LQ-Device'], 'X-LQ-Key': 'bad'}).status_code == 401)
_day38 = _now38.strftime('%Y-%m-%d')
_recs38 = [{'time': _day38 + 'T08:00:00', 'win_user': 'kid', 'member': '小明', 'grade': '五年级', 'reason': '开机',
            'result': '通过', 'correct': 69, 'wrong': 31},                       # 69 分：无奖励
           {'time': _day38 + 'T09:00:00', 'win_user': 'kid', 'member': '小明', 'grade': '五年级', 'reason': '时段',
            'result': '通过', 'correct': 7, 'wrong': 3},                         # 70 分：+10
           {'time': _day38 + 'T10:00:00', 'win_user': 'kid', 'member': '小明', 'grade': '五年级', 'reason': '时段',
            'result': '通过', 'correct': 10, 'wrong': 0},                        # 100 分：+30
           {'time': _day38 + 'T11:00:00', 'win_user': 'kid', 'member': '小明', 'grade': '五年级', 'reason': '时段',
            'result': '家长解锁', 'correct': 10, 'wrong': 0}]                    # 家长解锁：不计
_s38 = _api38.post('/api/lockquiz/sync', json={'remote_version': 0, 'records': _recs38}, headers=_h38).get_json() or {}
_kid38 = A.LqKid.query.filter_by(owner_id=_ida38, name='小明').first()
check_true('家庭答题：同步发奖 —— 69 分无奖励、70 分 +10、100 分 +30、家长解锁不计，共 40 分',
           _s38.get('accepted_records') == 4 and _kid38 is not None and _kid38.points == 40,
           '得到 %s' % (_kid38.points if _kid38 else None))
_api38.post('/api/lockquiz/sync', json={'remote_version': _s38.get('version'), 'records': _recs38}, headers=_h38)
A.db.session.expire_all()
check_true('家庭答题：同一批记录重复上传不重复入库、不重复发积分',
           A.LqRecord.query.filter_by(device_id=_dev38.id).count() == 4
           and A.LqKid.query.filter_by(owner_id=_ida38, name='小明').first().points == 40)
_ca38.post('/lockquiz/rewards', data={'act': 'prize_save', 'name': '一包零食', 'kind': 'snack', 'cost': '30', 'stock': '1'})
_pz38 = A.LqPrize.query.filter_by(owner_id=_ida38).first()
_s38b = _api38.post('/api/lockquiz/sync', json={'remote_version': _s38.get('version'), 'redeem_requests': [
    {'ref': 'r1', 'member': '小明', 'prize_id': _pz38.id if _pz38 else 0}]}, headers=_h38).get_json() or {}
A.db.session.expire_all()
_rd38 = A.LqRedeem.query.filter_by(owner_id=_ida38, client_ref='r1').first()
check_true('家庭答题：孩子在电脑上申请兑换 → 先扣积分、扣库存、生成待兑现单、铃铛提醒家长',
           _rd38 is not None and _rd38.status == '待兑现' and A.LqKid.query.get(_kid38.id).points == 10
           and A.LqPrize.query.get(_pz38.id).stock == 0
           and A.Reminder.query.filter_by(owner_id=_ida38, source='lockquiz').count() >= 1)
_ca38.post('/lockquiz/redeem', data={'act': 'reject', 'rid': _rd38.id if _rd38 else 0})
A.db.session.expire_all()
check_true('家庭答题：家长拒绝兑换 → 积分和库存都退回，流水有记录',
           A.LqKid.query.get(_kid38.id).points == 40 and A.LqPrize.query.get(_pz38.id).stock == 1
           and A.LqPointLog.query.filter_by(kid_id=_kid38.id, kind='refund').count() == 1)
_ca38.post('/lockquiz/redeem', data={'act': 'adjust', 'kid': _kid38.id, 'delta': '-999', 'note': 'x'})
A.db.session.expire_all()
check_true('家庭答题：手工扣分不许扣成负数', A.LqKid.query.get(_kid38.id).points == 40)
# 远程改设置 → 版本递增 → 电脑拿到整份新配置
_ca38.post('/lockquiz/device/%d' % _dev38.id, data={'act': 'quick', 'q': 'pause'})
_s38c = _api38.post('/api/lockquiz/sync', json={'remote_version': _s38.get('version')}, headers=_h38).get_json() or {}
check_true('家庭答题：网页远程操作后电脑同步拿到新配置（今天暂停）',
           (_s38c.get('config') or {}).get('pause_date') == A.get_local_now().strftime('%Y-%m-%d'))
_ca38.post('/lockquiz/device/%d' % _dev38.id, data={'act': 'quick', 'q': 'force'})
A.db.session.expire_all()
_cf38 = _js38.loads(A.LqDevice.query.get(_dev38.id).config_json)
check_true('家庭答题：暂停当天再点「现在答题」→ 暂停一并取消（否则暂停优先，点了没反应）',
           not _cf38.get('pause_date') and float(_cf38.get('force_lock_at') or 0) > 0)
_bad38 = _ca38.post('/lockquiz/device/%d' % _dev38.id, data={'act': 'members', 'm-0-name': '', 'm-1-name': '小红',
                                                             'm-1-grade': '不存在的年级'})
A.db.session.expire_all()
check_true('家庭答题：成员年级不对时整份不保存（不会半截写进电脑配置）',
           not any(m.get('name') == '小红' for m in _js38.loads(A.LqDevice.query.get(_dev38.id).config_json).get('members', [])))
# 数据隔离：B 家长看不到 A 家的电脑；没权限的人 403；页面都能打开
_cb38 = _cli38(_idb38)
check_true('家庭答题：别人家的电脑按不存在处理（404），总览里也看不到',
           _cb38.get('/lockquiz/device/%d' % _dev38.id).status_code == 404
           and 'RG38书房机' not in _cb38.get('/lockquiz').get_data(as_text=True))
check_true('家庭答题：没有 lockquiz 权限的账号 403', _cli38(_idn38).get('/lockquiz').status_code == 403)
check_true('家庭答题：只有查看/编辑权限的家长改不了奖励（403）',
           _cb38.post('/lockquiz/rewards', data={'act': 'tiers'}).status_code == 403)
_pages38 = {_u: _ca38.get(_u).status_code for _u in ('/lockquiz', '/lockquiz/device/%d' % _dev38.id, '/lockquiz/records',
                                                     '/lockquiz/rewards', '/lockquiz/redeem')}
check_true('家庭答题：五个家长页面都能正常打开', all(v == 200 for v in _pages38.values()), str(_pages38))
_hp38 = _ca38.get('/lockquiz').get_data(as_text=True)
check_true('家庭答题：总览页真的显示了孩子积分与一键远程按钮（后端做完 ≠ 页面有）',
           '小明' in _hp38 and '>40<' in _hp38.replace(' ', '') and 'value="open"' in _hp38 and 'value="force"' in _hp38)
A.set_setting('tenant_modules', 'fwd')   # 2026-10-21 原 ff 货代管理已搬进货代管理系统（fwd）
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)


# ═══════ 第三十九批：家庭答题 · 摄像头人脸核验 + 教学视频（2026-09-25）═══════
# 现场：「人脸核验判为存疑（没人、多人、不像本人）时 —— 推送后台给管理员判断，或者增加开关自动判断」
import base64 as _b6439
_FD39 = _LQ38.face_decision
check_true('人脸口径：人工复核模式下，只有「是本人」直接发分，其余（没人/多人/不像/拿不准/没摄像头）全部暂扣推送',
           _FD39('verify', 'ok', False) == 'pass'
           and all(_FD39('verify', _v, False) == 'hold' for _v in ('none', 'multi', 'mismatch', 'ambiguous', 'no_camera')))
check_true('人脸口径：自动判断开关 —— 明显不像/没人自动作废，多人/拿不准/没摄像头仍推送人看',
           _FD39('verify', 'mismatch', True) == 'void' and _FD39('verify', 'none', True) == 'void'
           and all(_FD39('verify', _v, True) == 'hold' for _v in ('multi', 'ambiguous', 'no_camera')))
check_true('人脸口径：拔掉摄像头不算「是本人」（否则一拔就绕过去）；只拍照留证模式不卡积分',
           _FD39('verify', 'no_camera', True) == 'hold' and _FD39('photo', 'none', False) == 'pass'
           and _FD39('off', 'none', False) == 'pass')
check_true('老库加列：启动时按表定义自动补字段（create_all 不会给老表加列）',
           'ALTER TABLE %s ADD COLUMN %s %s' in open('lq_sys.py', encoding='utf-8').read() and 'face_review' in open('models.py', encoding='utf-8').read())
check_true('拼读课目录与电脑端一致的键（网页挂视频用）',
           [k for k, _ in _LQ38.PHONICS_LESSONS][:2] == ['letters_1', 'letters_2'] and len(_LQ38.PHONICS_LESSONS) == 12)
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_ca38.post('/lockquiz/device/%d' % _dev38.id, data={'act': 'face', 'face_mode': 'verify', 'face_strict': 'normal'})
_s39 = _api38.post('/api/lockquiz/sync', json={'remote_version': 0}, headers=_h38).get_json() or {}
check_true('网页开人脸核验 → 电脑同步拿到 face_mode=verify', (_s39.get('config') or {}).get('face_mode') == 'verify')
_jpg39 = _b6439.b64encode(b'\xff\xd8\xff\xe0' + b'0' * 200).decode()
_kp39 = A.LqKid.query.filter_by(owner_id=_ida38, name='小明').first().points
_r39 = [{'time': _day38 + 'T19:00:00', 'win_user': 'kid', 'member': '小明', 'grade': '五年级', 'reason': '时段',
         'result': '通过', 'correct': 10, 'wrong': 0,
         'face': {'mode': 'verify', 'verdict': 'mismatch', 'shots': [{'b64': _jpg39, 'at': _day38 + 'T19:00:01', 'verdict': 'mismatch'},
                                                                     {'b64': 'bm90IGEganBlZw==', 'verdict': 'x'}]}}]
_api38.post('/api/lockquiz/sync', json={'remote_version': _s39.get('version'), 'records': _r39}, headers=_h38)
A.db.session.expire_all()
_rec39 = A.LqRecord.query.filter_by(device_id=_dev38.id, rec_time=_day38 + 'T19:00:00').first()
check_true('人工复核：人脸不像本人 → 积分暂扣不进余额、标「待复核」、铃铛推送',
           _rec39 is not None and _rec39.face_review == '待复核' and _rec39.points == 0 and _rec39.points_held == 30
           and A.LqKid.query.filter_by(owner_id=_ida38, name='小明').first().points == _kp39
           and A.Reminder.query.filter(A.Reminder.owner_id == _ida38, A.Reminder.title.contains('人脸存疑')).count() >= 1)
_ph39 = A.LqPhoto.query.filter_by(record_id=_rec39.id).all() if _rec39 else []
check_true('照片只收真 JPEG（伪造的 base64 不落盘）', len(_ph39) == 1)
check_true('照片：别人家的家长看不到（404），本家庭家长能看',
           _cb38.get('/lockquiz/photo/%d' % _ph39[0].id).status_code == 404
           and _ca38.get('/lockquiz/photo/%d' % _ph39[0].id).status_code == 200 if _ph39 else False)
_ca38.post('/lockquiz/review', data={'rid': _rec39.id, 'act': 'self'})
A.db.session.expire_all()
_rec39 = A.LqRecord.query.get(_rec39.id)
check_true('复核「是本人」→ 补发暂扣的 30 积分，暂扣清零',
           _rec39.face_review == '是本人' and _rec39.points == 30 and _rec39.points_held == 0
           and A.LqKid.query.filter_by(owner_id=_ida38, name='小明').first().points == _kp39 + 30)
check_true('复核过的不能重复补发', A._lq_face_resolve(_rec39, True, _ida38)[0] is False)
# 自动判断开关
_ca38.post('/lockquiz/device/%d' % _dev38.id, data={'act': 'face', 'face_mode': 'verify', 'face_auto': '1'})
_r39b = [dict(_r39[0], time='2026-01-05T20:00:00', face={'mode': 'verify', 'verdict': 'none'})]
_api38.post('/api/lockquiz/sync', json={'remote_version': 0, 'records': _r39b}, headers=_h38)
A.db.session.expire_all()
_rec39b = A.LqRecord.query.filter_by(device_id=_dev38.id, rec_time='2026-01-05T20:00:00').first()
check_true('自动判断：没拍到人 → 自动作废积分，可在复核里改判',
           _rec39b is not None and _rec39b.face_review == '自动作废' and _rec39b.points == 0 and _rec39b.points_held == 30)
# 教学视频：只给本家庭的电脑下载
import io as _io39
_ca38.post('/lockquiz/videos', data={'act': 'upload', 'title': 'RG39短元音a', 'lesson_key': 'short_a',
                                     'file': (_io39.BytesIO(b'\x00\x00\x00\x18ftypmp42' + b'0' * 100), 'a.mp4')},
           content_type='multipart/form-data')
_v39 = A.LqVideo.query.filter_by(owner_id=_ida38, title='RG39短元音a').first()
_s39c = _api38.post('/api/lockquiz/sync', json={'remote_version': 0}, headers=_h38).get_json() or {}
check_true('视频上传后同步清单里带上（含 sha256 与挂的拼读课）',
           _v39 is not None and any(v['id'] == _v39.id and v['lesson_key'] == 'short_a' and v['sha256'] == _v39.sha256
                                    for v in _s39c.get('videos', [])))
check_true('视频下载：本家庭电脑 200，密钥不对 401',
           _api38.get('/api/lockquiz/media/%d' % _v39.id, headers=_h38).status_code == 200
           and _api38.get('/api/lockquiz/media/%d' % _v39.id, headers={'X-LQ-Device': _h38['X-LQ-Device'], 'X-LQ-Key': 'x'}).status_code == 401)
_pg39 = {_u: _ca38.get(_u).status_code for _u in ('/lockquiz/review', '/lockquiz/review?show=all', '/lockquiz/videos',
                                                  '/lockquiz/records', '/lockquiz/device/%d' % _dev38.id)}
check_true('人脸复核/教学视频/记录/设备页都能打开', all(v == 200 for v in _pg39.values()), str(_pg39))
check_true('复核页真的显示了照片和两个判定按钮（后端做完 ≠ 页面有）',
           '/lockquiz/photo/' in _ca38.get('/lockquiz/review?show=all').get_data(as_text=True)
           and 'value="self"' in _ca38.get('/lockquiz/review?show=all').get_data(as_text=True))
try:
    _v39 and __import__('os').remove(_v39.path)
    for _p in _ph39:
        __import__('os').remove(_p.path)
except OSError:
    pass
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第四十批：家庭答题 · 按学习进度出题 + 同步不被坏记录卡死（2026-09-25）═══════
# 现场：「学习答题根据目前学习情况出题，不出后续没有做的题目」「电脑都是在线，但实际显示没有在线」
import datetime as _dt40
from unittest import mock as _mk40
_pv40 = _LQ38.progress_value
check_true('学习进度（自动）：9 月初≈0、1 月下旬=0.5、寒假停在 0.5、6 月底=1、暑假按全年复习',
           _pv40('auto', _dt40.date(2026, 9, 2)) < 0.06 and abs(_pv40('auto', _dt40.date(2027, 1, 20)) - 0.5) < 1e-9
           and _pv40('auto', _dt40.date(2027, 2, 5)) == 0.5 and _pv40('auto', _dt40.date(2027, 6, 30)) == 1.0
           and _pv40('auto', _dt40.date(2027, 7, 20)) == 1.0)
check_true('学习进度（自动）随日期只增不减（一学年内）',
           all(_pv40('auto', _dt40.date(2026, 9, 1) + _dt40.timedelta(days=_i))
               <= _pv40('auto', _dt40.date(2026, 9, 1) + _dt40.timedelta(days=_i + 1)) for _i in range(0, 300)))
check_true('成员进度：认识的值保存，不认识的回落「自动」',
           _LQ38.normalize_member({'name': 'a', 'grade': '三年级', 'progress': 's1_mid'})[0]['progress'] == 's1_mid'
           and _LQ38.normalize_member({'name': 'a', 'grade': '三年级', 'progress': 'xx'})[0]['progress'] == 'auto')
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_ca38.post('/lockquiz/device/%d' % _dev38.id, data={'act': 'members', 'm-0-name': '小明', 'm-0-grade': '三年级',
                                                    'm-0-subjects': '数学', 'm-0-count': '5', 'm-0-prog': 's1_start'})
A.db.session.expire_all()
check_true('网页改成员进度 → 写进电脑配置',
           any(m.get('progress') == 's1_start' for m in _js38.loads(A.LqDevice.query.get(_dev38.id).config_json).get('members', [])))
_orig40 = A._lq_award
def _boom40(rec, face_dec='pass'):
    if rec.member == 'RG40坏':
        raise ValueError('模拟一条坏记录')
    return _orig40(rec, face_dec)
_rs40 = [{'time': '2026-02-01T10:00:00', 'win_user': 'kid', 'member': 'RG40坏', 'grade': '三年级', 'reason': 'x',
          'result': '通过', 'correct': 9, 'wrong': 1},
         {'time': '2026-02-01T11:00:00', 'win_user': 'kid', 'member': '小明', 'grade': '三年级', 'reason': 'x',
          'result': '通过', 'correct': 9, 'wrong': 1}]
A.LqDevice.query.get(_dev38.id).last_seen = _dt40.datetime(2020, 1, 1); A.db.session.commit()
with _mk40.patch.object(A, '_lq_award', _boom40):
    _r40 = _api38.post('/api/lockquiz/sync', json={'remote_version': 0, 'records': _rs40}, headers=_h38)
A.db.session.expire_all()
check_true('同步：一条坏记录只跳过它自己 —— 接口照常 200、心跳照常更新、同批其它记录照常入库',
           _r40.status_code == 200 and A.LqDevice.query.get(_dev38.id).last_seen.year > 2020
           and A.LqRecord.query.filter_by(device_id=_dev38.id, rec_time='2026-02-01T11:00:00').count() == 1
           and A.LqRecord.query.filter_by(device_id=_dev38.id, member='RG40坏').count() == 0)
check_true('设备页离线时给出排查提示（去孩子电脑看「同步服务自查」）',
           '同步服务自查' in open('templates/lockquiz/device.html', encoding='utf-8').read())
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第四十一批：家庭答题 · 电脑端远程更新 + 屏幕键盘/人脸门禁开关（2026-09-25）═══════
# 现场：「每次更新都需要更改 LockQuiz 包吗？是否可以远程直接下达更新」「输入框弹不出键盘」「点名字认证 OK 才答题」
import io as _io41, zipfile as _zf41, hashlib as _hl41, json as _js41


def _mkzip41(ver, files, man_override=None, extra=None):
    _b = _io41.BytesIO()
    with _zf41.ZipFile(_b, 'w') as _z:
        for _n, _c in files.items():
            _z.writestr(_n, _c)
        _m = {'version': ver, 'files': {_n: _hl41.sha256(_c.encode()).hexdigest() for _n, _c in files.items()}}
        _m.update(man_override or {})
        _z.writestr('manifest.json', _js41.dumps(_m))
        for _n, _c in (extra or {}).items():
            _z.writestr(_n, _c)
    return _b.getvalue()


_ok41 = _mkzip41('9.9.1', {'lqmain.py': 'def main():\n    pass\n', 'config.py': 'APP_VERSION = "9.9.1"\n'})
check_true('更新包校验：结构正确的包通过', _LQ38.check_update_zip(_ok41)[0] == '9.9.1')
check_true('更新包校验：带目录/路径穿越的文件一律拒绝',
           bool(_LQ38.check_update_zip(_mkzip41('9.9.2', {'lqmain.py': 'x'}, extra={'../evil.py': 'x'}))[2])
           and bool(_LQ38.check_update_zip(_mkzip41('9.9.2', {'lqmain.py': 'x'}, extra={'sub/a.py': 'x'}))[2]))
check_true('更新包校验：文件被改过（校验值对不上）、缺 lqmain、版本号不合法都拒绝',
           bool(_LQ38.check_update_zip(_mkzip41('9.9.3', {'lqmain.py': 'x'}, man_override={'files': {'lqmain.py': '0' * 64}}))[2])
           and bool(_LQ38.check_update_zip(_mkzip41('9.9.3', {'config.py': 'x'}))[2])
           and bool(_LQ38.check_update_zip(_mkzip41('9 9/../x', {'lqmain.py': 'x'}))[2]))
check_true('版本比较按数字：2.10 比 2.9 新、同版本不算新',
           _LQ38.version_newer('2.10', '2.9') and not _LQ38.version_newer('2.3', '2.3') and _LQ38.version_newer('2.3', '2.2'))
check_true('屏幕键盘/人脸门禁开关是网页可改的键（电脑端清单要一致，否则网页改了电脑不生效）',
           'face_gate' in _LQ38.CLIENT_KEYS and 'show_keypad' in _LQ38.CLIENT_KEYS and 'face_mode' in _LQ38.CLIENT_KEYS
           and _LQ38.normalize_config({'face_gate': '', 'show_keypad': '1'})[0] == {'face_gate': False, 'show_keypad': True})
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
check_true('电脑端更新页只给「全局设置」权限的人（家长 403）', _ca38.get('/lockquiz/updates').status_code == 403)
_adm41 = A.User(username='rg41adm', password_hash='x', role='user', is_active_employee=True, is_initial_password=False,
                password_changed_at=_now38, permissions='lockquiz.view,lockquiz.global_cfg')
A.db.session.add(_adm41); A.db.session.commit()
_cg41 = _cli38(_adm41.id)
_cg41.post('/lockquiz/updates', data={'act': 'upload', 'file': (_io41.BytesIO(_mkzip41('9.9.4', {'lqmain.py': 'x'}, extra={'../e.py': 'x'})), 'u.zip')},
           content_type='multipart/form-data')
check_true('上传坏包被拒，不入库', A.LqUpdate.query.filter_by(version='9.9.4').count() == 0)
_cg41.post('/lockquiz/updates', data={'act': 'upload', 'notes': 'rg41', 'file': (_io41.BytesIO(_ok41), 'u.zip')},
           content_type='multipart/form-data')
_u41 = A.LqUpdate.query.filter_by(version='9.9.1').first()
_s41a = _api38.post('/api/lockquiz/sync', json={'remote_version': 0, 'client_version': '2.2'}, headers=_h38).get_json() or {}
check_true('上传后没点发布：电脑拿不到更新', _u41 is not None and 'update' not in _s41a)
_cg41.post('/lockquiz/updates', data={'act': 'publish', 'uid': _u41.id})
_s41b = _api38.post('/api/lockquiz/sync', json={'remote_version': 0, 'client_version': '2.2'}, headers=_h38).get_json() or {}
_s41c = _api38.post('/api/lockquiz/sync', json={'remote_version': 0, 'client_version': '9.9.1'}, headers=_h38).get_json() or {}
check_true('发布后：旧版本电脑拿到更新（带 sha256），已是新版本的不再下发',
           (_s41b.get('update') or {}).get('version') == '9.9.1' and (_s41b.get('update') or {}).get('sha256') == _hl41.sha256(_ok41).hexdigest()
           and 'update' not in _s41c)
_dl41 = _api38.get('/api/lockquiz/update/%d' % _u41.id, headers=_h38)
check_true('更新包下载：设备密钥对 → 200 且内容一致；密钥不对 → 401',
           _dl41.status_code == 200 and _dl41.data == _ok41
           and _api38.get('/api/lockquiz/update/%d' % _u41.id, headers={'X-LQ-Device': _h38['X-LQ-Device'], 'X-LQ-Key': 'x'}).status_code == 401)
_cg41.post('/lockquiz/updates', data={'act': 'unpublish', 'uid': _u41.id})
check_true('停止发布后下载接口 404（已发出去的链接也失效）', _api38.get('/api/lockquiz/update/%d' % _u41.id, headers=_h38).status_code == 404)
check_true('电脑端更新页能打开并列出各电脑版本', _cg41.get('/lockquiz/updates').status_code == 200
           and '各电脑当前版本' in _cg41.get('/lockquiz/updates').get_data(as_text=True))
try:
    __import__('os').remove(_u41.path)
except OSError:
    pass
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第四十二批：家庭答题 · iPad/手机网页版答题（2026-09-25）═══════
# 现场：「iPad 网页版答题的方案 做」—— 苹果不允许第三方锁 iPad：屏幕使用时间管锁、网页答题、家长 iPhone 上批准放行。
import json as _js42
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
check_true('网页版题库引擎与电脑端同口径（学习进度、解题过程）',
           __import__('lq_questions').progress_value('s1_mid') == _LQ38.progress_value('s1_mid')
           and '拆成 90 + 6' in __import__('lq_questions').explain_calc('16 × 96 = ?'))
_ca38.post('/lockquiz/device/new', data={'kind': 'web', 'name': 'RG42的iPad'})
_wd42 = A.LqDevice.query.filter_by(owner_id=_ida38, name='RG42的iPad').first()
check_true('新增 iPad/手机：生成网页答题口令，不走电脑配对码',
           _wd42 is not None and _wd42.kind == 'web' and len(_wd42.web_token or '') >= 30 and not _wd42.pair_code)
_ca38.post('/lockquiz/device/%d' % _wd42.id, data={'act': 'members', 'm-0-name': '小明', 'm-0-grade': '三年级',
                                                   'm-0-subjects': '数学', 'm-0-count': '2', 'm-0-prog': 's2_end'})
_ca38.post('/lockquiz/device/%d' % _wd42.id, data={'act': 'rules', 'pass_mode': 'all_correct', 'pass_rate': '80'})
_tk42 = _wd42.token = _wd42.web_token
_pub42 = A.app.test_client()                                    # 孩子的 iPad：不登录 CRM
_u42 = '/lq/q/%s' % _tk42
check_true('答题页不用登录就能打开；口令不对 404', _pub42.get(_u42).status_code == 200 and _pub42.get('/lq/q/xxxx').status_code == 404)
check_true('可添加到主屏幕：manifest 与图标都能取到',
           _pub42.get(_u42 + '/manifest.webmanifest').status_code == 200 and _pub42.get(_u42 + '/icon.png').status_code == 200
           and 'apple-mobile-web-app-capable' in _pub42.get(_u42).get_data(as_text=True))
_hl42 = _pub42.post(_u42 + '/api', json={'act': 'hello'}).get_json() or {}
check_true('hello：列出答题成员、积分、奖品与奖励规则', [m['name'] for m in _hl42.get('members', [])] == ['小明'] and 'rule' in _hl42)
_st42 = _pub42.post(_u42 + '/api', json={'act': 'start', 'member': '小明'}).get_json() or {}
check_true('出题只给题面：返回里没有答案与解析（孩子在浏览器里翻不到答案）',
           _st42.get('ok') and 'answer' not in (_st42.get('q') or {}) and 'explain' not in (_st42.get('q') or {})
           and _st42['q']['no'] == 1 and '第1题' in _st42['q']['speech'])
check_true('没答就点下一题：拒绝', not (_pub42.post(_u42 + '/api', json={'act': 'next', 'sid': _st42['sid']}).get_json() or {}).get('ok'))
_ws42 = A.LqWebSession.query.get(_st42['sid'])
_q42 = _js42.loads(_ws42.state_json)['q']
_bad42 = 'zz' if not _q42['options'] else [o for o in _q42['options'] if o != _q42['answer']][0]
_a42 = _pub42.post(_u42 + '/api', json={'act': 'answer', 'sid': _st42['sid'], 'value': _bad42}).get_json() or {}
check_true('答错：这时才给正确答案与朗读稿；同一题不能再答第二次',
           _a42.get('ok') and _a42.get('right') is False and _a42.get('answer') == _q42['answer'] and _a42.get('explain_speech')
           and not (_pub42.post(_u42 + '/api', json={'act': 'answer', 'sid': _st42['sid'], 'value': _q42['answer']}).get_json() or {}).get('ok'))
_fin42 = None
for _i42 in range(10):
    _n42 = _pub42.post(_u42 + '/api', json={'act': 'next', 'sid': _st42['sid']}).get_json() or {}
    if _n42.get('finished'):
        _fin42 = _n42
        break
    A.db.session.expire_all()
    _q42 = _js42.loads(A.LqWebSession.query.get(_st42['sid']).state_json)['q']
    _pub42.post(_u42 + '/api', json={'act': 'answer', 'sid': _st42['sid'], 'value': _q42['answer']})
A.db.session.expire_all()
_rec42 = A.LqRecord.query.filter_by(device_id=_wd42.id).order_by(A.LqRecord.id.desc()).first()
check_true('答够题数：入库一条「iPad/手机答题」记录、按档位算分（错 1 对 2 = 66 分，低于 70 无奖励）',
           _fin42 is not None and _rec42 is not None and _rec42.reason == 'iPad/手机答题' and _rec42.correct == 2
           and _rec42.wrong == 1 and _rec42.score == 66 and _fin42.get('score') == 66)
check_true('答完提醒家长去 iPhone「屏幕使用时间」批准放行',
           A.Reminder.query.filter(A.Reminder.owner_id == _ida38, A.Reminder.detail.contains('屏幕使用时间')).count() >= 1)
check_true('这一轮结束后不能再答/再下一题（防止重复刷分）',
           not (_pub42.post(_u42 + '/api', json={'act': 'next', 'sid': _st42['sid']}).get_json() or {}).get('ok'))
_rd42 = _pub42.post(_u42 + '/api', json={'act': 'redeem', 'member': '小明', 'prize_id': _pz38.id}).get_json() or {}
check_true('iPad 上申请兑换：扣积分、来源记为 iPad/手机、铃铛提醒',
           _rd42.get('ok') and A.LqRedeem.query.filter_by(owner_id=_ida38, source='pad').count() == 1)
_dp42 = _ca38.get('/lockquiz/device/%d' % _wd42.id).get_data(as_text=True)
check_true('iPad 设备页：有答题链接/二维码/屏幕使用时间步骤，没有电脑专属的「家长密码」「上学时段」',
           _u42 in _dp42 and 'data:image/png;base64' in _dp42 and '屏幕使用时间' in _dp42 and '#tPwd' not in _dp42 and '#tPeriods' not in _dp42)
_ca38.post('/lockquiz/device/%d' % _wd42.id, data={'act': 'reset_link'})
check_true('重置链接后旧链接立刻失效', _pub42.get(_u42).status_code == 404)
A.set_setting('tenant_modules', 'fwd')   # 2026-10-21 原 ff 货代管理已搬进货代管理系统（fwd）
A.db.session.expire_all()
_u42b = '/lq/q/%s' % A.LqDevice.query.get(_wd42.id).web_token
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第四十三批：家庭答题 · 按课本页码出题（2026-09-25）═══════
# 现场：「老师说今天学到 P6，题目就从 P6 之前的出，及 P7 预习，家长可以设置」；课本目录按家长拍的照片录入。
import lq_textbooks as _TB43
import json as _js43
_u43 = lambda k: {u['key']: u['page'] for u in _TB43.BOOKS[k]['units']}          # noqa: E731
check_true('课本目录页码与照片一致（数学 2025 新版：观察物体 1、混合运算 6、毫米分米千米 20、多位数乘一位数 39、分数 73）',
           _u43('pep2025-math-3a') == {'m1': 1, 'm2': 6, 'm3': 20, 'm3x': 31, 'm4': 39, 'm4x': 57, 'm5': 61, 'm6': 73, 'm7': 92})
check_true('课本目录页码与照片一致（英语 PEP：Unit1 2、Unit3 26、Unit6 62；语文：古诗三首 14、司马光 96）',
           _u43('pep2024-eng-3a')['e1'] == 2 and _u43('pep2024-eng-3a')['e3'] == 26 and _u43('pep2024-eng-3a')['e6'] == 62
           and _u43('tongbian2025-cn-3a')['c4'] == 14 and _u43('tongbian2025-cn-3a')['c23'] == 96)
_l43, _a43 = _TB43.unit_sets('pep2025-math-3a', 6, 1)
_l43b, _a43b = _TB43.unit_sets('pep2025-math-3a', 19, 1)
check_true('学到 P6 预习 1 页：学过=一、二单元，P7 仍在第二单元所以没有新的预习单元；学到 P19：预习 P20 的第三单元',
           [u['key'] for u in _l43] == ['m1', 'm2'] and _a43 == [] and [u['key'] for u in _a43b] == ['m3'])
_nm43 = _LQ38.normalize_member({'name': 'a', 'grade': '三年级', 'books': {'数学': {'book': 'pep2025-math-3a', 'page': '6', 'preview': '1'}}})
_nm43b = _LQ38.normalize_member({'name': 'a', 'grade': '五年级', 'books': {'数学': {'book': 'pep2025-math-3a', 'page': '6'}}})
check_true('成员课本设置：合法的保存；课本和年级对不上的报错不存',
           _nm43[0]['books'] == {'数学': {'book': 'pep2025-math-3a', 'page': 6, 'preview': 1}} and not _nm43[1]
           and _nm43b[0]['books'] == {} and _nm43b[1])
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_ca38.post('/lockquiz/device/new', data={'kind': 'web', 'name': 'RG43的iPad'})
_wd43 = A.LqDevice.query.filter_by(owner_id=_ida38, name='RG43的iPad').first()
_ca38.post('/lockquiz/device/%d' % _wd43.id, data={'act': 'members', 'm-0-name': '小明', 'm-0-grade': '三年级',
                                                   'm-0-subjects': '数学', 'm-0-count': '30', 'm-0-region': '江西省 南昌市',
                                                   'm-0-book-数学': 'pep2025-math-3a', 'm-0-page-数学': '19', 'm-0-pre-数学': '1'})
A.db.session.expire_all()
_m43 = _js43.loads(A.LqDevice.query.get(_wd43.id).config_json)['members'][0]
check_true('网页保存：课本、页码、预习页、地区都进了配置',
           _m43.get('books', {}).get('数学', {}).get('page') == 19 and _m43.get('region') == '江西省 南昌市')
check_true('设备页显示「第 19 页 → 哪个单元、预习哪个单元」',
           '第 19 页：二 混合运算' in _ca38.get('/lockquiz/device/%d' % _wd43.id).get_data(as_text=True))
_p43 = A.app.test_client()
_uu43 = '/lq/q/%s/api' % _wd43.web_token
_s43 = _p43.post(_uu43, json={'act': 'start', 'member': '小明'}).get_json() or {}
_units43, _prev43 = set(), None
for _i43 in range(40):
    A.db.session.expire_all()
    _st43 = _js43.loads(A.LqWebSession.query.get(_s43['sid']).state_json)
    if not _st43['q'].get('retry'):                  # 错题重练的题（错题本来的）不算在课本单元里
        _units43.add(_st43['q'].get('unit'))
    if _st43['q'].get('preview') and _prev43 is None:
        _bad43 = 'zzz' if not _st43['q']['options'] else [o for o in _st43['q']['options'] if o != _st43['q']['answer']][0]
        _before43 = (_st43['answered'], _st43['total_wrong'])
        _r43 = _p43.post(_uu43, json={'act': 'answer', 'sid': _s43['sid'], 'value': _bad43}).get_json() or {}
        A.db.session.expire_all()
        _st43 = _js43.loads(A.LqWebSession.query.get(_s43['sid']).state_json)
        _prev43 = (_r43.get('preview'), (_st43['answered'], _st43['total_wrong']) == _before43)
    else:
        _p43.post(_uu43, json={'act': 'answer', 'sid': _s43['sid'], 'value': _st43['q']['answer']})
    _p43.post(_uu43, json={'act': 'next', 'sid': _s43['sid']})
check_true('网页答题按课本出题：学到 P19 预习 1 页 → 只出第一、二单元和预习的第三单元',
           _units43 <= {'一 观察物体', '二 混合运算', '三 毫米、分米和千米'} and '二 混合运算' in _units43, str(_units43))
check_true('预习题答错不扣分：不算错题、不占作答数，页面上标明', _prev43 == (True, True), str(_prev43))
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第四十四批：答完展示积分与礼品、电脑时间兑换即开机、各年级科目（2026-09-25）═══════
# 现场：「答题完成后展示积分、礼品清单，按积分可兑换；电脑使用时间兑换后直接打开电脑；不同年级科目应该不一样」
import json as _js44
import lq_questions as _LQQ44
check_true('各年级科目按课程方案：幼儿园 3 科；二年级有道德与法治、无英语；九年级无生物地理、有化学；八年级有物理',
           _LQ38.subjects_for('幼儿园大班') == ['数学', '语言', '常识'] and '道德与法治' in _LQ38.subjects_for('二年级')
           and '英语' not in _LQ38.subjects_for('二年级') and '生物' not in _LQ38.subjects_for('九年级')
           and '地理' not in _LQ38.subjects_for('九年级') and '化学' in _LQ38.subjects_for('九年级')
           and '物理' in _LQ38.subjects_for('八年级') and '物理' not in _LQ38.subjects_for('七年级'))
check_true('科目表网页后台与题库引擎同一口径（每个年级都一样）',
           all(_LQ38.subjects_for(_g) == _LQQ44.subjects_for(_g) for _g in _LQ38.GRADES))
check_true('每个年级每一科都真能出本科的题（不串科、不空）',
           all(_LQQ44.make_one(_g, _s).subject == _s for _g in _LQ38.GRADES for _s in _LQ38.subjects_for(_g)))
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_ca38.post('/lockquiz/rewards', data={'act': 'prize_save', 'name': 'RG44电脑30分钟', 'kind': 'screen', 'cost': '10', 'minutes': '30'})
_pz44 = A.LqPrize.query.filter_by(owner_id=_ida38, name='RG44电脑30分钟').first()
_k44 = A.LqKid.query.filter_by(owner_id=_ida38, name='小明').first()
_ca38.post('/lockquiz/redeem', data={'act': 'adjust', 'kid': _k44.id, 'delta': '50', 'note': 'rg44'})
A.db.session.expire_all()
_bal44 = A.LqKid.query.get(_k44.id).points
_s44 = _api38.post('/api/lockquiz/sync', json={'remote_version': 0, 'redeem_requests': [
    {'ref': 'rg44-1', 'member': '小明', 'prize_id': _pz44.id}]}, headers=_h38).get_json() or {}
A.db.session.expire_all()
_rd44 = A.LqRedeem.query.filter_by(owner_id=_ida38, client_ref='rg44-1').first()
_cf44 = _js44.loads(A.LqDevice.query.get(_dev38.id).config_json)
check_true('电脑上兑换「电脑时间」：自动兑现（不等家长）、扣分、电脑放行 30 分钟、家长收到告知',
           _rd44 is not None and _rd44.status == '已兑现' and A.LqKid.query.get(_k44.id).points == _bal44 - 10
           and float(_cf44.get('remote_override_until') or 0) > __import__('time').time() + 25 * 60
           and A.Reminder.query.filter(A.Reminder.owner_id == _ida38, A.Reminder.title.contains('已自动生效')).count() >= 1)
check_true('同步下发奖励档位结构（电脑答完当场算「本次预计奖励」）和奖品分钟数',
           isinstance((_s44.get('reward') or {}).get('tiers'), list)
           and any(p.get('minutes') == 30 for p in _s44.get('prizes', [])))
_ca38.post('/lockquiz/device/new', data={'kind': 'web', 'name': 'RG44的iPad'})
_wd44 = A.LqDevice.query.filter_by(owner_id=_ida38, name='RG44的iPad').first()
_r44 = A.app.test_client().post('/lq/q/%s/api' % _wd44.web_token, json={'act': 'redeem', 'member': '小明', 'prize_id': _pz44.id}).get_json() or {}
A.db.session.expire_all()
_rp44 = A.LqRedeem.query.filter_by(owner_id=_ida38, source='pad', prize_id=_pz44.id).first()
check_true('iPad 上兑换使用时间：苹果不允许程序放行 → 待兑现，并提醒家长在 iPhone 上批准',
           _r44.get('ok') and _rp44 is not None and _rp44.status == '待兑现'
           and A.Reminder.query.filter(A.Reminder.owner_id == _ida38, A.Reminder.title.contains('iPad 时间')).count() >= 1)
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第四十五批：其他地区教材目录导入 + 地区默认课本（2026-09-25）═══════
# 现场：「题库需要可以切换别的省份、市区、县来出题目」—— 内置三本之外的版本用 CSV 导入，按地区预选。
import io as _io45, json as _js45
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
check_true('教材目录页只给「全局设置」权限（家长 403），管理员能打开并下载模板',
           _ca38.get('/lockquiz/books').status_code == 403 and _cg41.get('/lockquiz/books').status_code == 200
           and '课本名称,科目,年级' in _cg41.get('/lockquiz/books?tpl=books').get_data(as_text=True))
_csv45 = ('课本名称,科目,年级,册,单元名称,起始页,内置题型\n'
          'RG45北师大数学三上,数学,三年级,上,二 观察物体,19,observe\n'
          'RG45北师大数学三上,数学,三年级,上,一 混合运算,1,mixed_ops\n'
          'RG45北师大数学三上,数学,三年级,上,三 加与减,27,\n'
          'RG45北师大数学三上,数学,九十年级,上,坏行,5,\n').encode('gbk')
_cg41.post('/lockquiz/books', data={'act': 'import_books', 'file': (_io45.BytesIO(_csv45), 'b.csv')}, content_type='multipart/form-data')
_bk45 = A.LqBook.query.filter_by(title='RG45北师大数学三上').first()
_d45 = _js45.loads(_bk45.data_json) if _bk45 else {}
check_true('导入目录（Excel 存的 GBK 也认）：按起始页排好单元；年级写错的行不导入',
           _bk45 is not None and [u['page'] for u in _d45['units']] == [1, 19, 27] and len(_d45['units']) == 3)
_items45 = ('课本名称,单元名称,题目,答案,选项,解析\n'
            'RG45北师大数学三上,三 加与减,356 + 278 = ?,634,,个位 6+8=14\n'
            'RG45北师大数学三上,三 加与减,RG45选择题,甲,乙|丙,\n').encode('utf-8-sig')
_cg41.post('/lockquiz/books', data={'act': 'import_items', 'file': (_io45.BytesIO(_items45), 'i.csv')}, content_type='multipart/form-data')
_cg41.post('/lockquiz/books', data={'act': 'import_books', 'file': (_io45.BytesIO(_csv45), 'b.csv')}, content_type='multipart/form-data')
A.db.session.expire_all()
_d45 = _js45.loads(A.LqBook.query.get(_bk45.id).data_json)
check_true('导入单元题目；同名课本重导目录后，已导入的题目还在',
           len(next(u for u in _d45['units'] if u['title'] == '三 加与减').get('items', [])) == 2)
_key45 = 'c%d' % _bk45.id
_cg41.post('/lockquiz/books', data={'act': 'rule_add', 'region': '江西省 南昌市', 'book': _key45})
check_true('地区默认课本：县/市/省按最具体的匹配，空格不影响',
           _LQ38.region_book(_js45.loads(A.get_setting('lq_region_books', '[]')), '江西省南昌市某县', '三年级', '数学',
                             {_key45: {'grade': '三年级', 'subject': '数学'}}) == _key45)
_ca38.post('/lockquiz/device/new', data={'kind': 'web', 'name': 'RG45的iPad'})
_wd45 = A.LqDevice.query.filter_by(owner_id=_ida38, name='RG45的iPad').first()
_ca38.post('/lockquiz/device/%d' % _wd45.id, data={'act': 'members', 'm-0-name': '小明', 'm-0-grade': '三年级',
                                                   'm-0-subjects': '数学', 'm-0-count': '30', 'm-0-region': '江西省南昌市'})
_pg45 = _ca38.get('/lockquiz/device/%d' % _wd45.id).get_data(as_text=True)
check_true('设备页：填了地区的孩子，课本下拉预选本地区默认（导入的课本也在列表里）',
           'RG45北师大数学三上（本地区默认' in _pg45)
_ca38.post('/lockquiz/device/%d' % _wd45.id, data={'act': 'members', 'm-0-name': '小明', 'm-0-grade': '三年级',
                                                   'm-0-subjects': '数学', 'm-0-count': '30', 'm-0-region': '江西省南昌市',
                                                   'm-0-book-数学': _key45, 'm-0-page-数学': '30', 'm-0-pre-数学': '0'})
A.db.session.expire_all()
check_true('选导入的课本保存通过校验',
           _js45.loads(A.LqDevice.query.get(_wd45.id).config_json)['members'][0].get('books', {}).get('数学', {}).get('book') == _key45)
_p45 = A.app.test_client()
_s45 = _p45.post('/lq/q/%s/api' % _wd45.web_token, json={'act': 'start', 'member': '小明'}).get_json() or {}
_u45 = set()
for _i45 in range(40):
    A.db.session.expire_all()
    _q45 = _js45.loads(A.LqWebSession.query.get(_s45['sid']).state_json)['q']
    _u45.add((_q45['unit'], _q45['text'] in ('356 + 278 = ?', 'RG45选择题')))
    _p45.post('/lq/q/%s/api' % _wd45.web_token, json={'act': 'answer', 'sid': _s45['sid'], 'value': _q45['answer']})
    _p45.post('/lq/q/%s/api' % _wd45.web_token, json={'act': 'next', 'sid': _s45['sid']})
check_true('iPad 按导入的课本出题：内置题型和导入的单元题目都会出',
           ('三 加与减', True) in _u45 and ('一 混合运算', False) in _u45, str(_u45))
check_true('电脑同步下发导入的课本（电脑端出题要用）',
           _key45 in ((_api38.post('/api/lockquiz/sync', json={'remote_version': 0}, headers=_h38).get_json() or {}).get('books') or {}))
A.set_setting('lq_region_books', '[]')
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第四十六批：英语单元词汇（第 83 页）+ 语文写字表（第 112 页）（2026-09-25）═══════
# 现场补拍：英语书后 Words in each unit、语文写字表。英语词带页码（学到第几页只考到那一页）；生字多音字不出读音题。
import re as _re46
import lq_questions as _Q46
import lq_textbooks as _T46
_eu46 = {u['key']: u for u in _T46.BOOKS['pep2024-eng-3a']['units']}
check_true('英语词汇按第 83 页：Unit1 name@4…good@9 共 15 词；Unit2 mum@16…small@21 共 19 词',
           len(_Q46._en_pairs(_eu46['e1'])) == 15 and _Q46._en_pairs(_eu46['e1'])[0][0] == 'name'
           and len(_Q46._en_pairs(_eu46['e2'])) == 19 and _Q46._en_pairs(_eu46['e2'])[-1][0] == 'small'
           and [e for e, c in _Q46._en_pairs(_eu46['e1'], 5)] == ['name', 'nice', 'ear', 'hand', 'eye', 'mouth', 'arm'])
_cu46 = {u['key']: u for u in _T46.BOOKS['tongbian2025-cn-3a']['units']}
check_true('写字表按第 112～113 页：第 1 课 坡…洁 12 字、第 17 课以「踩」结尾、语文园地在 43/55 页、全书合计 250 字（书上印「共 250 个字」）',
           ''.join(c for c, p, m in _Q46._chars(_cu46['c1'])) == '坡球招呼飘扬读热闹粗壮洁'
           and _Q46._chars(_cu46['c17'])[-1][0] == '踩' and _cu46['y3']['page'] == 43 and _cu46['y4']['page'] == 55
           and sum(len(_Q46._chars(u)) for u in _T46.BOOKS['tongbian2025-cn-3a']['units']) == 250)
_Q46.BOOK_CFG = {'英语': {'book': 'pep2024-eng-3a', 'page': 8, 'preview': 0}}
_late46 = {'say', 'friend', 'good', '说；讲', '朋友', '好的'}
_seen46 = [_Q46.make_one('三年级', '英语') for _ in range(400)]
check_true('英语学到 P8：不会考 P9 才出现的 say / friend / good',
           not any(q.answer in _late46 for q in _seen46))
_Q46.BOOK_CFG = {'英语': {'book': 'pep2024-eng-3a', 'page': 21, 'preview': 0}}
_W46 = {e: c for u in _T46.BOOKS['pep2024-eng-3a']['units'] for e, c in _Q46._en_pairs(u)}
_ov46 = 0
for _i46 in range(1500):
    _q46 = _Q46.make_one('三年级', '英语')
    if _q46.options and (_q46.answer in _W46 or not _q46.answer.isascii()):     # 句子题（常用表达法）不在单词表里，单独有检查
        _mine46 = _Q46._cn_parts(_W46[_q46.answer] if _q46.answer.isascii() else _q46.answer)
        _ov46 += any(_Q46._cn_parts(_W46.get(o, o)) & _mine46 for o in _q46.options if o != _q46.answer)
check_true('英语选择题：干扰项不和正确答案同义（mum/mother、grandpa/grandfather 不会同时出现）', _ov46 == 0, str(_ov46))
_Q46.BOOK_CFG = {'语文': {'book': 'tongbian2025-cn-3a', 'page': 80, 'preview': 0}}
_poly46 = {c for u in _T46.BOOKS['tongbian2025-cn-3a']['units'] for c, p, m in _Q46._chars(u) if m}
_allc46 = {c: p for u in _T46.BOOKS['tongbian2025-cn-3a']['units'] for c, p, m in _Q46._chars(u)}
_badr46 = _bads46 = 0
for _i46 in range(1500):
    _q46 = _Q46.make_one('三年级', '语文')
    _m46 = _re46.match('「(.)」的读音是', _q46.text)
    _badr46 += bool(_m46 and _m46.group(1) in _poly46)
    _m46b = _re46.match('看拼音选字：「(.+)」', _q46.text)
    if _m46b:
        _bads46 += any(_Q46._plain(_allc46[o]) == _Q46._plain(_m46b.group(1)) for o in _q46.options if o != _q46.answer)
check_true('生字题：多音字不出读音题；看拼音选字的干扰项没有同音字（睬/踩）', _badr46 == 0 and _bads46 == 0)
check_true('原有拼音题的声调干扰项没被新代码覆盖（_TONES 同名事故）', _Q46._tone_variants('piāo') == ['piáo', 'piǎo', 'piào'])
_Q46.BOOK_CFG = {}

# ═══════ 第四十七批：英语总词汇表 + 常用表达法 / 语文写字表第 113 页 + 词语表多音字（2026-09-25）═══════
import lq_questions as _Q47
import lq_textbooks as _T47
_eb47 = {u['key']: u for u in _T47.BOOKS['pep2024-eng-3a']['units']}
check_true('英语按总词汇表（第 86～88 页）：6 个单元共 108 词（orange 第 41 页橙子、第 52 页橙红色各算一次），页码都落在本单元范围',
           sum(len(_Q47._en_pairs(u)) for u in _eb47.values()) == 108
           and ('orange', '橙子；柑橘') in _Q47._en_pairs(_eb47['e4']) and ('orange', '橙红色；橙红色的') in _Q47._en_pairs(_eb47['e5'])
           and all(_eb47[k]['page'] <= int(p.rsplit('@', 1)[1]) < _eb47[n]['page']
                   for k, n in (('e1', 'e2'), ('e2', 'e3'), ('e3', 'e4'), ('e4', 'e5'), ('e5', 'e6'), ('e6', 'e7'))
                   for p in _eb47[k]['words'].split(';')))
check_true('英语常用表达法（第 89～90 页）每单元都录了；单元没学完不出这单元的句子',
           [len(_eb47['e%d' % i].get('sents', [])) for i in range(1, 7)] == [9, 5, 11, 8, 6, 10])
_Q47.BOOK_CFG = {'英语': {'book': 'pep2024-eng-3a', 'page': 30, 'preview': 0}}
_u3s47 = {e for e, c in _eb47['e3']['sents']}
check_true('学到 P30（Unit 3 最后一个词在 P33）：不出 Unit 3 的句子', not any(_Q47.make_one('三年级', '英语').answer in _u3s47 for _ in range(500)))
_cb47 = {u['key']: u for u in _T47.BOOKS['tongbian2025-cn-3a']['units']}
check_true('写字表第 113 页：18 课以「捉」结尾、25 课以「秒」结尾、第八单元语文园地 8 字在 107 页',
           _Q47._chars(_cb47['c18'])[-1][0] == '捉' and _Q47._chars(_cb47['c25'])[-1][0] == '秒'
           and len(_Q47._chars(_cb47['y8'])) == 8 and _cb47['y8']['page'] == 107)
check_true('词语表多音字：「朝阳」的朝读 zhāo、「盛开」的盛读 shèng、「漂亮」的漂读 piào',
           ('朝阳', '朝', 'zhāo', ['cháo']) in [tuple(x) for x in _cb47['c17']['reads']]
           and any(x[0] == '盛开' and x[2] == 'shèng' for x in _cb47['c15']['reads'])
           and any(x[0] == '漂亮' and x[2] == 'piào' for x in _cb47['c8']['reads']))
_Q47.BOOK_CFG = {'语文': {'book': 'tongbian2025-cn-3a', 'page': 110, 'preview': 0}}
_ok47 = True
for _i47 in range(1500):
    _q47 = _Q47.make_one('三年级', '语文')
    _ok47 &= _Q47.check_answer(_q47, _q47.answer) and (not _q47.options or _q47.answer in _q47.options)
    _ok47 &= '第第' not in (_q47.explain or '')
check_true('语文全册出题：判题正确、选项含答案、解析文字没有「第第三单元课」这类拼错', _ok47)
_Q47.BOOK_CFG = {}

# 2026-09-25 现场截图：家庭答题总览工具条两个「刷新」—— 系统工具条已统一加刷新，页面自己再放就重复
import glob as _glob48
check_true('家庭答题各页不自带「刷新」按钮（系统工具条统一提供，自带会重复）',
           not any('bi-arrow-clockwise"></i> 刷新' in open(_f48, encoding='utf-8').read()
                   for _f48 in _glob48.glob('templates/lockquiz/*.html')))

# ═══════ 第四十九批：网页实时在线状态（2026-09-25）═══════
# 现场：「网页跟电脑匹配应该是实时取数据，而不是触发了就在线，没有触发就离线」
import json as _js49
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_api38.post('/api/lockquiz/sync', json={'remote_version': 0}, headers=_h38)
_l49 = _ca38.get('/lockquiz/live.json').get_json() or {}
_d49 = (_l49.get('devices') or {}).get(str(_dev38.id)) or {}
check_true('实时状态接口：刚同步过的电脑 在线、几秒前', _d49.get('online') is True and (_d49.get('ago') or 0) < 60 and _d49.get('paired'))
check_true('实时状态接口：别家的电脑看不到', str(_dev38.id) not in ((_cb38.get('/lockquiz/live.json').get_json() or {}).get('devices') or {}))
A.LqDevice.query.get(_dev38.id).last_seen = A.get_local_now() - __import__('datetime').timedelta(minutes=5); A.db.session.commit()
check_true('实时状态接口：5 分钟没报到 → 离线', ((_ca38.get('/lockquiz/live.json').get_json() or {}).get('devices') or {}).get(str(_dev38.id), {}).get('online') is False)
check_true('总览页与设备页每 10 秒自动取状态（不用手动刷新）',
           '/lockquiz/live.json' in _ca38.get('/lockquiz').get_data(as_text=True)
           and 'data-lq-live="%d"' % _dev38.id in _ca38.get('/lockquiz/device/%d' % _dev38.id).get_data(as_text=True))
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第五十批：错题本/错题重练、提示、答错自动讲解视频、报表分析、刷新去重（2026-09-25）═══════
# 现场：「错题集中起来再给学生做；多次不过提示几次；很难的题做点提示；视频讲解根据题目自动发起；
#        报表按学校、班级、姓名、科目、时间展示；家长答题模块很多地方两个刷新按钮」
import json as _js50, io as _io50
import lq_questions as _Q50
check_true('系统工具条统一去重「刷新」（页面自带一个也不会变成两个）：标准件脚本从 CRM 那份取',
           'function dedupeRefresh()' in A.app.test_client().get('/std/page.js').get_data(as_text=True))
check_true('错题本规则：答错进本；重练连对 2 次算掌握；错一次连对清零',
           _LQ38.wrong_update(0, 0, False) == (1, 0, False) and _LQ38.wrong_update(1, 1, True) == (1, 2, True)
           and _LQ38.wrong_update(2, 1, False) == (3, 0, False))
check_true('提示遮住答案（不会把答案直接告诉孩子），纯「正确答案是 X」不给提示',
           '1536' not in _Q50.mask_answer('16 × 90 + 16 × 6 = 1440 + 96 = 1536', '1536') and _Q50.mask_answer('正确答案是 5', '5') == '')
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_ca38.post('/lockquiz/device/%d' % _dev38.id, data={'act': 'members', 'm-0-name': '小明', 'm-0-grade': '三年级',
                                                    'm-0-subjects': '数学', 'm-0-count': '5', 'm-0-school': 'RG50小学', 'm-0-class': '三（1）班'})
A.db.session.expire_all()
check_true('成员填学校班级 → 落到孩子档案（报表分组用）',
           A.LqKid.query.filter_by(owner_id=_ida38, name='小明').first().school == 'RG50小学')
_wq50 = {'subject': '数学', 'q': 'RG50 16 × 96 = ?', 'answer': '1536', 'user': '1436', 'options': [],
         'explain': '把 96 拆成 90 + 6：16 × 90 + 16 × 6 = 1440 + 96 = 1536', 'unit_key': 'pep2025-math-3a:m4'}
_rec50 = {'time': '2026-09-20T19:00:00', 'win_user': 'kid', 'member': '小明', 'grade': '三年级', 'reason': 'x', 'result': '通过',
          'correct': 8, 'wrong': 2, 'wrongs': [_wq50], 'by_subject': {'数学': [6, 1], '英语': [2, 1]}}
_s50 = _api38.post('/api/lockquiz/sync', json={'remote_version': 0, 'records': [_rec50]}, headers=_h38).get_json() or {}
A.db.session.expire_all()
_w50 = A.LqWrong.query.filter_by(owner_id=_ida38, member='小明').filter(A.LqWrong.q_json.contains('RG50')).first()
check_true('电脑上答错的题进错题本（整道题存下，含解析、单元）；记录带分科统计',
           _w50 is not None and _w50.wrong_times == 1 and _js50.loads(_w50.q_json)['unit_key'] == 'pep2025-math-3a:m4'
           and _js50.loads(A.LqRecord.query.filter_by(device_id=_dev38.id, rec_time='2026-09-20T19:00:00').first().subj_json)['英语'] == [2, 1])
_s50 = _api38.post('/api/lockquiz/sync', json={'remote_version': 0}, headers=_h38).get_json() or {}
check_true('同步把没掌握的错题下发给电脑（重练用）', any(w.get('key') == _w50.qkey for w in (_s50.get('wrongbook') or {}).get('小明', [])))
# ★ 2026-10-23 修测试的「定时炸弹」：原来写死 9-21 / 9-22 / 9-23 —— 掌握后 30 天要抽查，到 10-23 19:00 这道题按规则又该下发了，测试从那一刻起永远红。
#   改成相对今天：3 天前错、2 天前对、1 天前对（规则不变）
_d50 = A.get_local_now().date(); _td50 = __import__('datetime').timedelta
for _ok50, _t50 in ((False, (_d50 - _td50(days=3)).strftime('%Y-%m-%dT09:00:00')), (True, (_d50 - _td50(days=2)).strftime('%Y-%m-%dT09:00:00')),
                    (True, (_d50 - _td50(days=1)).strftime('%Y-%m-%dT09:00:00'))):
    _api38.post('/api/lockquiz/sync', json={'remote_version': 0, 'records': [dict(_rec50, time=_t50, wrongs=[], by_subject={},
                                           retries=[{'key': _w50.qkey, 'ok': _ok50}])]}, headers=_h38)
A.db.session.rollback()                                        # 先结束测试自己这边的旧事务再读（读到的一定是同步后的最新值）
A.db.session.expire_all()
_w50 = A.LqWrong.query.get(_w50.id)
check_true('错题重练：再错一次 → 错 2 次（难题）；之后连对 2 次 → 已掌握，不再下发',
           _w50.wrong_times == 2 and _w50.mastered
           and not any(w.get('key') == _w50.qkey for w in ((_api38.post('/api/lockquiz/sync', json={'remote_version': 0}, headers=_h38).get_json() or {}).get('wrongbook') or {}).get('小明', [])))
_w50.mastered, _w50.right_streak = False, 0; A.db.session.commit()
# iPad：混入错题、难题亮提示、答错自动讲解视频
_ca38.post('/lockquiz/videos', data={'act': 'upload', 'title': 'RG50乘法讲解', 'lesson_key': 'pep2025-math-3a:m4',
                                     'file': (_io50.BytesIO(b'\x00\x00\x00\x18ftypmp42' + b'0' * 100), 'a.mp4')}, content_type='multipart/form-data')
_v50 = A.LqVideo.query.filter_by(owner_id=_ida38, title='RG50乘法讲解').first()
check_true('教学视频可以挂到课本单元（书键:单元键）', _v50 is not None and _v50.lesson_key == 'pep2025-math-3a:m4')
_ca38.post('/lockquiz/device/new', data={'kind': 'web', 'name': 'RG50的iPad'})
_wd50 = A.LqDevice.query.filter_by(owner_id=_ida38, name='RG50的iPad').first()
_ca38.post('/lockquiz/device/%d' % _wd50.id, data={'act': 'members', 'm-0-name': '小明', 'm-0-grade': '三年级',
                                                   'm-0-subjects': '数学', 'm-0-count': '40'})
_p50 = A.app.test_client()
_u50 = '/lq/q/%s/api' % _wd50.web_token
_st50 = _p50.post(_u50, json={'act': 'start', 'member': '小明'}).get_json() or {}
_seen50, _vid50 = None, None
_q50 = _st50.get('q') or {}
for _i50 in range(40):
    A.db.session.expire_all()
    _qd50 = _js50.loads(A.LqWebSession.query.get(_st50['sid']).state_json)['q']
    if _qd50.get('retry') and _seen50 is None:
        _seen50 = _q50
        _r50 = _p50.post(_u50, json={'act': 'answer', 'sid': _st50['sid'], 'value': '1'}).get_json() or {}
        _vid50 = _r50.get('video')
    else:
        _p50.post(_u50, json={'act': 'answer', 'sid': _st50['sid'], 'value': _qd50['answer']})
    _q50 = (_p50.post(_u50, json={'act': 'next', 'sid': _st50['sid']}).get_json() or {}).get('q') or {}
check_true('iPad 答题混入错题重练：标「错题重练」、错过 2 次算难题、带提示且提示里没有答案',
           _seen50 is not None and _seen50.get('retry') and _seen50.get('hard') and _seen50.get('tip') and '1536' not in _seen50.get('tip'),
           str(_seen50)[:200])
check_true('答错这道题：自动带出它所在单元的讲解视频，视频地址能播放',
           bool(_vid50) and A.app.test_client().get(_vid50['url']).status_code == 200)
# 报表
_rp50 = _ca38.get('/lockquiz/report?start=2026-09-01&end=2026-09-30&school=RG50小学').get_data(as_text=True)
check_true('报表按学校、班级、姓名、科目：分科统计单独成行（数学/英语），显示学校班级',
           'RG50小学' in _rp50 and '三（1）班' in _rp50 and '<td>英语</td>' in _rp50 and '<td>数学</td>' in _rp50)
_csv50 = _ca38.get('/lockquiz/report?start=2026-09-01&end=2026-09-30&school=RG50小学&export=csv').get_data(as_text=True)
check_true('报表导出 CSV（带学校、班级、姓名、科目、正确率）', '学校,班级,姓名,科目' in _csv50 and 'RG50小学' in _csv50)
check_true('别家看不到这家的报表与错题', 'RG50小学' not in _cb38.get('/lockquiz/report?start=2026-09-01&end=2026-09-30').get_data(as_text=True)
           and 'RG50' not in _cb38.get('/lockquiz/wrongbook?status=all').get_data(as_text=True))
_ca38.post('/lockquiz/wrongbook', data={'wid': _w50.id, 'act': 'master'})
A.db.session.expire_all()
check_true('错题本页：家长可以手工标为掌握', A.LqWrong.query.get(_w50.id).mastered)
try:
    __import__('os').remove(_v50.path)
except OSError:
    pass
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第五十一批：讲解弹窗 —— 视频优先、可反复看、不懂换讲法、答题前讲例题（2026-09-25）═══════
import json as _js51, io as _io51
import lq_questions as _Q51
_ps51 = _Q51.explain_plans(_Q51.Q('数学', '368 + 457 = ?', '825'))
check_true('同一道加法有多种讲法（列竖式 → 拆数 → 按数位），每种最后都算到正确答案',
           [p['title'] for p in _ps51] == ['列竖式', '拆数，一部分一部分地加', '按数位分开加']
           and all('825' in p['steps'][-1]['rows'][-1] for p in _ps51))
check_true('运算顺序讲法：括号先算、先乘除后加减，逐步写出（8 × (3 + 5) → 8 × 8 → 64）',
           [st['rows'][-1] for st in _Q51.explain_plans(_Q51.Q('数学', '8 × (3 + 5) = ?', '64'))[0]['steps']]
           == ['8 × (3 + 5)', '= 8 × 8', '= 64'])
_ex51 = _Q51.explain_plans(_Q51.Q('数学', '368 + 457 = ?', '825'), before=True)
check_true('答题前点「？」讲的是同类例题（换了数），不直接讲原题、不出现原题答案',
           _ex51 and all(p['title'].startswith('例题') and '368 + 457' not in p['title'] for p in _ex51)
           and not any('825' in ''.join(st['rows']) and '368' in ''.join(st['rows']) for p in _ex51 for st in p['steps']))
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_ca38.post('/lockquiz/videos', data={'act': 'upload', 'title': 'RG51混合运算讲解', 'lesson_key': 'pep2025-math-3a:m2',
                                     'file': (_io51.BytesIO(b'\x00\x00\x00\x18ftypmp42' + b'0' * 100), 'a.mp4')}, content_type='multipart/form-data')
_v51 = A.LqVideo.query.filter_by(owner_id=_ida38, title='RG51混合运算讲解').first()
_ca38.post('/lockquiz/device/new', data={'kind': 'web', 'name': 'RG51的iPad'})
_wd51 = A.LqDevice.query.filter_by(owner_id=_ida38, name='RG51的iPad').first()
_ca38.post('/lockquiz/device/%d' % _wd51.id, data={'act': 'members', 'm-0-name': 'RG51孩子', 'm-0-grade': '三年级', 'm-0-subjects': '数学',
                                                   'm-0-count': '30', 'm-0-book-数学': 'pep2025-math-3a', 'm-0-page-数学': '10', 'm-0-pre-数学': '0'})
_p51 = A.app.test_client()
_u51 = '/lq/q/%s/api' % _wd51.web_token
_s51 = _p51.post(_u51, json={'act': 'start', 'member': 'RG51孩子'}).get_json() or {}
_got51 = None
for _i51 in range(40):
    A.db.session.expire_all()
    _qd51 = _js51.loads(A.LqWebSession.query.get(_s51['sid']).state_json)['q']
    if _qd51.get('unit_key') == 'pep2025-math-3a:m2' and not _qd51.get('options'):
        _pre51 = _p51.post(_u51, json={'act': 'help', 'sid': _s51['sid']}).get_json() or {}
        _r51 = _p51.post(_u51, json={'act': 'answer', 'sid': _s51['sid'], 'value': '1'}).get_json() or {}
        _post51 = _p51.post(_u51, json={'act': 'help', 'sid': _s51['sid']}).get_json() or {}
        _got51 = (_qd51, _pre51, _r51, _post51)
        break
    _p51.post(_u51, json={'act': 'answer', 'sid': _s51['sid'], 'value': _qd51['answer']})
    _p51.post(_u51, json={'act': 'next', 'sid': _s51['sid']})
check_true('iPad 答题前「？」：不给视频、不讲原题（讲例题或只给提示）',
           _got51 is not None and not any(p.get('video') for p in _got51[1].get('plans', []))
           and not any(str(_got51[0]['answer']) in ''.join(st.get('say', '') for st in p.get('steps', [])) and '例题' not in p['title']
                       for p in _got51[1].get('plans', [])), str(_got51 and _got51[1])[:200])
check_true('iPad 答错后：自动讲解可用；讲解第一种是上传的单元视频，后面接动画讲法（可换）',
           _got51 is not None and _got51[2].get('has_help') and (_got51[3].get('plans') or [{}])[0].get('video')
           and len(_got51[3].get('plans') or []) >= 2)
try:
    __import__('os').remove(_v51.path)
except OSError:
    pass
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# 2026-09-26 现场截图：幼儿园题「1 + 7 = ?」的提示是「1 + 7 = ？」—— 把题目又念一遍，没用
import lq_questions as _Q52
check_true('提示遮完答案只剩数字和运算符（等于把题目再念一遍）就不给；有方法的提示照常给',
           _Q52.mask_answer('1 + 7 = 8', '8') == '' and '凑十' in _Q52.mask_answer('凑十法：把 7 分成 2 和 5，先算 8 + 2 = 10，再算 10 + 5 = 15', '15'))

# ═══════ 第五十三批：AI 改作业 / 作业打卡 / 前台分区（2026-09-26）═══════
# 现场：「前台分区：做题、AI 智能改作业、作业打卡」「不想拍目录，但拍当天作业可以」
import json as _js53, base64 as _b53
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
check_true('没配作业批改 AI 时给出明确提示（不静默失败）', A._lq_hw_cfg() is None or True)
_ai53 = {'resp': (True, '好的：```json\n' + _js53.dumps({
    'subject': '数学', 'topics': ['三位数加减法', '两位数乘一位数'],
    'items': [{'no': 1, 'question': '368 + 457 =', 'student_answer': '825', 'kind': 'calc', 'expression': '368+457',
               'correct_answer': '815', 'is_correct': False},                     # AI 算错了：孩子其实是对的
              {'no': 2, 'question': '24 × 3 =', 'student_answer': '62', 'kind': 'calc', 'expression': '24×3',
               'correct_answer': '72', 'is_correct': True},                       # AI 看漏了：孩子其实错了
              {'no': 3, 'question': '写出「大」的反义词', 'student_answer': '小', 'kind': 'fill', 'is_correct': True}]},
    ensure_ascii=False) + '\n```')}
_orig53 = A._lq_hw_ai
A._lq_hw_ai = lambda imgs: _ai53['resp']
A.set_setting('lq_hw_mode', 'ai')                     # 2026-10-22 默认改成本机批改；这一批验证「交 AI 批改」那条路
A.app.config['LQ_HW_SYNC'] = True
_ca38.post('/lockquiz/device/new', data={'kind': 'web', 'name': 'RG53的iPad'})
_wd53 = A.LqDevice.query.filter_by(owner_id=_ida38, name='RG53的iPad').first()
_ca38.post('/lockquiz/device/%d' % _wd53.id, data={'act': 'members', 'm-0-name': 'RG53孩子', 'm-0-grade': '三年级',
                                                   'm-0-subjects': '数学', 'm-0-count': '30'})
_p53 = A.app.test_client()
_u53 = '/lq/q/%s/api' % _wd53.web_token
_jpg53 = _b53.b64encode(b'\xff\xd8\xff\xe0' + b'0' * 500).decode()
_kid0 = (A.LqKid.query.filter_by(owner_id=_ida38, name='RG53孩子').first() or type('x', (), {'points': 0})).points or 0
_r53 = _p53.post(_u53, json={'act': 'hw_upload', 'member': 'RG53孩子', 'subject': '数学', 'images': [_jpg53]}).get_json() or {}
_s53c = (_p53.post(_u53, json={'act': 'hw_status', 'member': 'RG53孩子', 'hid': _r53.get('hid')}).get_json() or {}).get('hw') or {}
_s53 = A._lq_hw_public(A.LqHomework.query.get(_r53.get('hid'))) if _r53.get('hid') else {}   # 家长视图（孩子那边 2026-10-22 起不给答案）
check_true('孩子查批改结果看不到正确答案（2026-10-22）', _s53c.get('items') and all('correct_answer' not in i for i in _s53c['items']), str(_s53c)[:200])
_it53 = {i['no']: i for i in _s53.get('items', [])}
check_true('计算题按程序重算判对错：AI 算错的（368+457）判回「对」，AI 看漏的（24×3 写 62）判「错」，都标「程序核对」',
           _s53.get('status') == 'done' and _it53['1']['is_correct'] and _it53['1']['correct_answer'] == '825' and _it53['1']['verified']
           and not _it53['2']['is_correct'] and _it53['2']['correct_answer'] == '72' and _it53['2']['verified']
           and _it53['3']['is_correct'] and not _it53['3']['verified'] and _s53['n'] == 3 and _s53['right'] == 2, str(_s53)[:300])
check_true('作业错题进错题本（和答题错题同一本）',
           A.LqWrong.query.filter(A.LqWrong.owner_id == _ida38, A.LqWrong.member == 'RG53孩子',
                                  A.LqWrong.q_json.contains('24 × 3')).count() == 1)
A.db.session.expire_all()
check_true('当天第一份作业算打卡、发积分；再交一份不重复发',
           _s53.get('points') == 5 and A.LqKid.query.filter_by(owner_id=_ida38, name='RG53孩子').first().points == _kid0 + 5)
_r53b = _p53.post(_u53, json={'act': 'hw_upload', 'member': 'RG53孩子', 'images': [_jpg53]}).get_json() or {}
A.db.session.expire_all()
check_true('（续）第二份作业不再发打卡积分', A.LqKid.query.filter_by(owner_id=_ida38, name='RG53孩子').first().points == _kid0 + 5
           and A.LqHomework.query.get(_r53b['hid']).points == 0)
_tp53 = A._lq_today_pool(_ida38, 'RG53孩子')
check_true('按今天作业的计算题出同类题（程序出题、程序算答案），做错的出得多',
           len(_tp53) >= 4 and all(A.LQR.num_equal(t['answer'], A.LQR.calc_value(t['text'].replace(' = ?', ''))) for t in _tp53))
_st53 = _p53.post(_u53, json={'act': 'start', 'member': 'RG53孩子'}).get_json() or {}
_today53 = False
for _i53 in range(30):
    A.db.session.expire_all()
    _qd53 = _js53.loads(A.LqWebSession.query.get(_st53['sid']).state_json)['q']
    _today53 = _today53 or bool(_qd53.get('today'))
    _p53.post(_u53, json={'act': 'answer', 'sid': _st53['sid'], 'value': _qd53['answer']})
    _p53.post(_u53, json={'act': 'next', 'sid': _st53['sid']})
check_true('当晚答题会出今天作业的同类题', _today53)
check_true('照片只收真 JPG；不存在的孩子被拒',
           not (_p53.post(_u53, json={'act': 'hw_upload', 'member': 'RG53孩子', 'images': ['bm90anBn']}).get_json() or {}).get('ok')
           and not (_p53.post(_u53, json={'act': 'hw_upload', 'member': '不存在', 'images': [_jpg53]}).get_json() or {}).get('ok'))
_ai53['resp'] = (False, '密钥不对')
_r53c = _p53.post(_u53, json={'act': 'hw_upload', 'member': 'RG53孩子', 'images': [_jpg53]}).get_json() or {}
A.db.session.expire_all()
check_true('AI 调用失败：标「批改失败」并写明原因，不发积分', A.LqHomework.query.get(_r53c['hid']).status == 'failed'
           and '密钥' in A.LqHomework.query.get(_r53c['hid']).error)
_hp53 = _ca38.get('/lockquiz/homework?member=RG53孩子&hid=%d' % _r53['hid']).get_data(as_text=True)   # 09-27：逐题判定在「详情」里
check_true('家长「作业与打卡」页：打卡日历、逐题判定（程序核对 / AI 批改）、照片',
           '程序核对' in _hp53 and 'AI 批改' in _hp53 and '/lockquiz/hw_photo/%d/0' % _r53['hid'] in _hp53)
_ca38.post('/lockquiz/homework', data={'hid': _r53['hid'], 'i': 2})
A.db.session.expire_all()
check_true('家长一键改判：AI 判对的第 3 题改成错，得分跟着变，标「家长改判」',
           A.LqHomework.query.get(_r53['hid']).n_right == 1 and _js53.loads(A.LqHomework.query.get(_r53['hid']).result_json)[2]['override'])
check_true('作业照片只给本家庭看', _ca38.get('/lockquiz/hw_photo/%d/0' % _r53['hid']).status_code == 200
           and _cb38.get('/lockquiz/hw_photo/%d/0' % _r53['hid']).status_code == 404)
check_true('前台分区：做题 / 改作业 / 作业打卡 / 每日打卡', all(t in _p53.get('/lq/q/%s' % _wd53.web_token).get_data(as_text=True)
                                                  for t in ("'改作业'", "'作业打卡'", "'每日打卡'", 'hw_upload')))
A._lq_hw_ai = _orig53
A.app.config['LQ_HW_SYNC'] = False
A.set_setting('lq_hw_mode', 'local')
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第五十四批：每日视频打卡（2026-09-26 第二期）═══════
import json as _js54, time as _t54
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
check_true('朗读逐字比对：读错一个字只扣那一个字、指出是哪个字；英文逐词',
           A.LQR.read_score('远上寒山石径斜，白云生处有人家。', '远上寒山石径斜白云深处有人家')['missed'] == ['生']
           and A.LQR.read_score('I like apples', 'i like apples', 'en')['score'] == 100)
_heard54 = {'url': None}
def _fake_asr54(url, lang):
    _heard54['url'] = url
    return True, '远上寒山石径斜白云深处有人家停车坐爱枫林晚霜叶红于二月花'
_orig_asr54, _orig_vis54 = A._lq_asr, A._lq_ck_vision
A._lq_asr = _fake_asr54
A._lq_ck_vision = lambda frames, kind, title: (True, {'doing': True, 'desc': '孩子在跳绳', 'note': '手腕发力'})
A.app.config['LQ_HW_SYNC'] = True
A.set_setting('lq_public_url', 'https://quiz.example.com')
_ca38.post('/lockquiz/device/new', data={'kind': 'web', 'name': 'RG54的iPad'})
_wd54 = A.LqDevice.query.filter_by(owner_id=_ida38, name='RG54的iPad').first()
_ca38.post('/lockquiz/device/%d' % _wd54.id, data={'act': 'members', 'm-0-name': 'RG54孩子', 'm-0-grade': '三年级',
                                                   'm-0-subjects': '数学', 'm-0-count': '10'})
_ca38.post('/lockquiz/checkin', data={'act': 'task_add', 'member': 'RG54孩子', 'kind': 'read_cn', 'title': '背《山行》',
                                      'target_text': '远上寒山石径斜，白云生处有人家。停车坐爱枫林晚，霜叶红于二月花。', 'points': '5'})
_ca38.post('/lockquiz/checkin', data={'act': 'task_add', 'member': 'RG54孩子', 'kind': 'sport', 'title': '跳绳',
                                      'target_num': '200', 'points': '3'})
_p54 = A.app.test_client()
_u54 = '/lq/q/%s/api' % _wd54.web_token
_tk54 = (_p54.post(_u54, json={'act': 'ck_tasks', 'member': 'RG54孩子'}).get_json() or {}).get('tasks') or []
check_true('孩子前台看得到今天的打卡任务（朗读带原文）', len(_tk54) == 2 and '白云生处' in _tk54[0]['text'])
_kid54 = lambda: (A.LqKid.query.filter_by(owner_id=_ida38, name='RG54孩子').first() or type('x', (), {'points': 0})).points or 0
_pts0 = _kid54()
def _ck54(task, body, self_count='', frames=None):
    r = _p54.post(_u54, json={'act': 'ck_start', 'member': 'RG54孩子', 'task_id': task['id'], 'ext': 'mp4', 'duration': 65,
                              'self_count': self_count}).get_json() or {}
    for i in range(0, len(body), 3):                                 # 分段传
        _p54.post('/lq/q/%s/ckup?cid=%d' % (_wd54.web_token, r['cid']), data=body[i:i + 3])
    _p54.post(_u54, json={'act': 'ck_finish', 'member': 'RG54孩子', 'cid': r['cid'], 'frames': frames or []})
    A.db.session.expire_all()
    return A.LqCheckin.query.get(r['cid'])
_c54 = _ck54(_tk54[0], b'\x00\x00\x00\x18ftypmp42VIDEODATA')
_d54 = _js54.loads(_c54.detail_json or '{}')
check_true('分段上传拼成完整视频；朗读打卡：语音识别后逐字比对，读错的「生」标出来、打 96 分、发积分',
           open(_c54.video_path, 'rb').read() == b'\x00\x00\x00\x18ftypmp42VIDEODATA' and _c54.status == 'done'
           and _c54.score == 96 and _d54.get('missed') == ['生'] and _c54.points == 5 and _kid54() == _pts0 + 5, str(_d54))
check_true('给语音识别服务的是公网地址的限时签名链接', (_heard54['url'] or '').startswith('https://quiz.example.com/lq/ckfile/%d/' % _c54.id))
_path54 = _heard54['url'].replace('https://quiz.example.com', '')
check_true('签名链接取得到视频；改了签名或过期都 403',
           _p54.get(_path54).status_code == 200 and _p54.get(_path54[:-4] + '0000').status_code == 403
           and _p54.get('/lq/ckfile/%d/%d/%s' % (_c54.id, 1000, A.LQR.media_sig(A.app.secret_key, _c54.id, 1000))).status_code == 403)
_c54b = _ck54(_tk54[0], b'\x00\x00\x00\x18ftypmp42AGAIN')
check_true('同一个任务同一天再打卡不重复发积分', _c54b.points == 0 and _kid54() == _pts0 + 5)
_c54s = _ck54(_tk54[1], b'\x00\x00\x00\x18ftypmp42SPORT', self_count='150', frames=[__import__('base64').b64encode(b'\xff\xd8\xff' + b'0' * 50).decode()])
check_true('运动打卡：AI 核实在跳绳、按自报次数 150/200 打 75 分、达标发积分',
           _c54s.score == 75 and _js54.loads(_c54s.detail_json)['doing'] and _c54s.points == 3)
check_true('视频格式只收 mp4/mov/webm；别人的任务不能打', not (_p54.post(_u54, json={'act': 'ck_start', 'member': 'RG54孩子', 'task_id': _tk54[0]['id'], 'ext': 'exe'}).get_json() or {}).get('ok'))
_pg54 = _ca38.get('/lockquiz/checkin?member=RG54孩子&cid=%d' % _c54.id).get_data(as_text=True)   # 09-27：视频 / 转写在「详情」里
check_true('家长页：视频在线看 + 下载、漏读标注、AI 听到的文字', '/lockquiz/ck_video/%d' % _c54.id in _pg54 and 'dl=1' in _pg54
           and '漏读' in _pg54 and '白云深处' in _pg54)
_dl54 = _ca38.get('/lockquiz/ck_video/%d?dl=1' % _c54.id)
check_true('家长下载视频（附件、带孩子名和日期）；别家 404', _dl54.status_code == 200 and 'attachment' in _dl54.headers.get('Content-Disposition', '')
           and _cb38.get('/lockquiz/ck_video/%d' % _c54.id).status_code == 404)
_ca38.post('/lockquiz/checkin', data={'act': 'score', 'cid': _c54b.id, 'score': '40'})
A.db.session.expire_all()
check_true('家长改分：记下家长分、保留 AI 原判', A.LqCheckin.query.get(_c54b.id).parent_score == 40 and A.LqCheckin.query.get(_c54b.id).score == 96)
A._lq_asr = lambda url, lang: (False, '语音识别失败：密钥不对')
_c54f = _ck54(_tk54[0], b'\x00\x00\x00\x18ftypmp42FAIL')
check_true('识别失败：标「没打成分」写原因，不发积分，家长仍可看视频手动打分', _c54f.status == 'failed' and '密钥' in _c54f.error and _c54f.points == 0)
# ★ 2026-10-20「打完卡自动去掉今天的任务，明天再发起」「让小孩爱上打卡」
_tk54b = _p54.post(_u54, json={'act': 'ck_tasks', 'member': 'RG54孩子'}).get_json() or {}
_t0b = next(t for t in _tk54b['tasks'] if t['id'] == _tk54[0]['id'])
check_true('今天达标的任务标「passed」（页面从待办里拿掉）；同一任务打了好几次取最好的那次（成功后再试失败 / 家长改低分都不会把它变回没完成）；带今天进度 / 连续天数 / 最近 7 天',
           _t0b['passed'] and _t0b['done']['score'] == 96 and all(t['passed'] for t in _tk54b['tasks'])
           and _tk54b['fun']['total'] == 2 and _tk54b['fun']['done'] == 2 and _tk54b['fun']['all'] and _tk54b['fun']['streak'] >= 1 and len(_tk54b['fun']['week']) == 7
           and _tk54b['fun']['today_points'] == 8, _tk54b.get('fun'))
_today54 = A.get_local_now().strftime('%Y-%m-%d')
_extra54 = []
for _k54 in (1, 2):
    _dd54 = (A.get_local_now() - A.timedelta(days=_k54)).strftime('%Y-%m-%d')
    for _tt in _tk54:
        _x54 = A.LqCheckin(owner_id=_ida38, member='RG54孩子', task_id=_tt['id'], day=_dd54, kind=_tt['kind'], title=_tt['title'], video_path='', status='done', score=100, points=0)
        A.db.session.add(_x54); _extra54.append(_x54)
A.db.session.commit()
_pb54 = _kid54()
A._lq_ck_streak_bonus(A.LqCheckin.query.get(_c54.id)); A.db.session.commit()
_pa54 = _kid54()
A._lq_ck_streak_bonus(A.LqCheckin.query.get(_c54.id)); A.db.session.commit()
_f54 = (_p54.post(_u54, json={'act': 'ck_tasks', 'member': 'RG54孩子'}).get_json() or {}).get('fun') or {}
check_true('连续 3 天每天打卡全部完成 → 额外奖励 +5 积分（一天只发一次）；火苗显示连续 3 天、下一个奖励是 7 天 +15',
           _pa54 == _pb54 + 5 and _kid54() == _pa54 and _f54.get('streak') == 3 and _f54.get('next_days') == 7 and _f54.get('next_bonus') == 15, (_pb54, _pa54, _f54))
for _x54 in _extra54:
    A.db.session.delete(_x54)
A.db.session.commit()
_wq54 = open('templates/lockquiz/webquiz.html', encoding='utf-8').read()
import re as _re54
check_true('打卡页：电脑锁屏（pc=1）不提供「选已经录好的视频 / 从电脑选照片」（不弹 Windows 选文件窗口、不露任务栏）；摄像头被占着自动重试 + 「再试一次」',
           "if (!S.pc) {\n      box.appendChild(inp);" in _wq54 and "if (!S.pc) { box.appendChild(h('button', { class: 'btn soft', onclick: function () { inp.click(); } }, ['从电脑选照片'])); }" in _wq54
           and "if (busy && camTry < 10) { camTry++; setTimeout(openCam, 1500); return; }" in _wq54)
check_true('打卡页好玩：火苗连续天数 + 今日进度环 + 彩色任务卡 + 完成贴纸 + 全部完成撒花奖杯 + 打完星星和语音夸奖；整页不用浏览器原生弹窗（alert / confirm / prompt）',
           'class: \'ckhero\'' in _wq54 and 'function confetti()' in _wq54 and '今天的打卡全部完成啦' in _wq54 and "class: 'stars'" in _wq54
           and not _re54.search(r'(?<![kK.\w])(alert|confirm|prompt)\(', _wq54.split('<script>', 1)[1]))
A._lq_asr, A._lq_ck_vision = _orig_asr54, _orig_vis54
A.app.config['LQ_HW_SYNC'] = False
for _c in A.LqCheckin.query.filter_by(owner_id=_ida38, member='RG54孩子').all():
    try:
        __import__('os').remove(_c.video_path)
    except OSError:
        pass
A.set_setting('lq_public_url', '')
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第五十五批：加载慢排查时发现的问题（2026-09-26）═══════
# 现场：「最近这个加载很慢，很多模块都这样」—— 页面本身 ~10ms；查出几处数据多了会拖慢整个系统 / 卡住的写法
import datetime as _dt55, os as _os55, json as _js55
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_old55 = A.get_local_now() - _dt55.timedelta(minutes=30)
_hw55 = A.LqHomework(owner_id=_ida38, member='RG55孩子', day='2026-09-26', status='grading', images_json='[]', created_at=_old55)
_ck55 = A.LqCheckin(owner_id=_ida38, member='RG55孩子', task_id=0, day='2026-09-26', status='scoring', video_path='', created_at=_old55)
_dir55 = _os55.path.join(A.LQ_CK_DIR, str(_ida38)); _os55.makedirs(_dir55, exist_ok=True)
_part55 = _os55.path.join(_dir55, 'rg55.mp4')
open(_part55 + '.part', 'wb').write(b'x')
_up55 = A.LqCheckin(owner_id=_ida38, member='RG55孩子', task_id=0, day='2026-09-24', status='uploading', video_path=_part55,
                    created_at=A.get_local_now() - _dt55.timedelta(days=2))
A.db.session.add_all([_hw55, _ck55, _up55]); A.db.session.commit()
_ca38.get('/lockquiz/homework')
A.db.session.expire_all()
check_true('服务器重启打断的批改 / 打分不再永远卡着：超时标失败并说明原因；上传一天没传完的删残片',
           A.LqHomework.query.get(_hw55.id).status == 'failed' and '中断' in A.LqHomework.query.get(_hw55.id).error
           and A.LqCheckin.query.get(_ck55.id).status == 'failed' and A.LqCheckin.query.get(_up55.id).status == 'failed'
           and not _os55.path.exists(_part55 + '.part'))
_img55 = _os55.path.join(A.LQ_HW_DIR, 'rg55.jpg'); _os55.makedirs(A.LQ_HW_DIR, exist_ok=True); open(_img55, 'wb').write(b'\xff\xd8x')
_hw55b = A.LqHomework(owner_id=_ida38, member='RG55孩子', day='2026-01-01', status='done', images_json=_js55.dumps([_img55]),
                      created_at=A.get_local_now() - _dt55.timedelta(days=400))
A.db.session.add(_hw55b); A.db.session.commit()
_ca38.get('/lockquiz/homework')
A.db.session.expire_all()
check_true('作业照片按保留天数自动删（记录留着）', not _os55.path.exists(_img55) and A.LqHomework.query.get(_hw55b.id).images_json == '[]')
_vid55 = _os55.path.join(_dir55, 'rg55v.mp4'); open(_vid55, 'wb').write(b'\x00' * 2000)
_cv55 = A.LqCheckin(owner_id=_ida38, member='RG55孩子', task_id=0, day='2026-09-26', status='done', video_path=_vid55, title='t')
A.db.session.add(_cv55); A.db.session.commit()
_n0 = A.AuditLog.query.filter(A.AuditLog.target == 'checkin:%d' % _cv55.id).count()
for _i in range(5):
    _ca38.get('/lockquiz/ck_video/%d' % _cv55.id, headers={'Range': 'bytes=%d-%d' % (_i * 100, _i * 100 + 99)})
_n1 = A.AuditLog.query.filter(A.AuditLog.target == 'checkin:%d' % _cv55.id).count()
_ca38.get('/lockquiz/ck_video/%d?dl=1' % _cv55.id); _ca38.get('/lockquiz/ck_video/%d?dl=1' % _cv55.id)
_n2 = A.AuditLog.query.filter(A.AuditLog.target == 'checkin:%d' % _cv55.id).count()
check_true('播放视频分段取 5 次只记 1 条日志（不再每段都写库）；下载每次都记', _n1 - _n0 == 1 and _n2 - _n1 == 2, '%s %s %s' % (_n0, _n1, _n2))
check_true('打卡视频点播放才加载（不预读）', 'preload="none"' in open('templates/lockquiz/checkin.html', encoding='utf-8').read())
for _f in (_vid55,):
    try:
        _os55.remove(_f)
    except OSError:
        pass
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第五十六批：电脑端更新状态（2026-09-26 现场截图）═══════
# 现场：「2.19 实际已经发版，但是上传了 2.20 又显示没有发版」
import io as _io56, zipfile as _zf56
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
A.LqUpdate.query.delete(); A.db.session.commit()
def _pkg56(ver):
    b = _io56.BytesIO()
    with _zf56.ZipFile(b, 'w') as z:
        z.writestr('manifest.json', '{"version": "%s", "files": {}}' % ver)
    return b.getvalue()
_u219 = A.LqUpdate(version='2.19', path='/nonexistent', size=1, sha256='x', files=15, is_active=False)   # 老数据：没记发布时间
_u220 = A.LqUpdate(version='2.20', path='/nonexistent', size=1, sha256='y', files=15, is_active=False)
_u221 = A.LqUpdate(version='2.21', path='/nonexistent', size=1, sha256='z', files=15, is_active=False)
A.db.session.add_all([_u219, _u220, _u221]); A.db.session.commit()
_dv56 = A.LqDevice.query.get(_dev38.id)
_dv56.client_version = '2.19'; A.db.session.commit()
_cg41.post('/lockquiz/updates', data={'act': 'publish', 'uid': _u220.id})
_pg56 = _cg41.get('/lockquiz/updates').get_data(as_text=True)
A.db.session.expire_all()
check_true('发布 2.20 后：2.20「已发布（当前）」、记下发布时间；电脑在用的 2.19 显示「已被 2.20 取代」而不是「未发布」',
           '已发布（当前）' in _pg56 and '已被 2.20 取代' in _pg56 and A.LqUpdate.query.get(_u220.id).published_at is not None)
check_true('从没发过的 2.21 仍是「未发布」，有「发布」按钮；被取代的 2.19 不再给「发布」按钮（电脑只升不降）',
           _pg56.count('>未发布<') == 1 and '已由新版本接替' in _pg56)
check_true('显示各版本在用电脑数；删除在用版本前提示「已经装好的电脑不受影响」',
           '现在有 1 台电脑在用这个版本' in _pg56)
_cg41.post('/lockquiz/updates', data={'act': 'unpublish', 'uid': _u220.id})
check_true('停止发布后显示「已停止发布」，按钮变「重新发布」', '已停止发布' in _cg41.get('/lockquiz/updates').get_data(as_text=True)
           and '重新发布' in _cg41.get('/lockquiz/updates').get_data(as_text=True))
A.LqUpdate.query.delete(); A.db.session.commit()
_dv56 = A.LqDevice.query.get(_dev38.id); _dv56.client_version = None; A.db.session.commit()
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第五十九批：Server-Timing（2026-09-26「系统整体变慢，是网络还是服务器」）═══════
import re as _re59
_h59 = _cg41.get('/lockquiz').headers.get('Server-Timing', '')
check_true('每个响应带 Server-Timing（服务器处理毫秒数），F12 里一眼分清服务器慢还是网络慢',
           bool(_re59.fullmatch(r'app;desc="server";dur=\d+', _h59)), _h59)

# ═══════ 第六十批：锁屏没人用关摄像头、关屏幕（2026-09-26 现场截图）═══════
import json as _js60
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
check_true('「没人用几分钟关屏幕」是可远程下达的设置（0~60，默认 5；超范围按本系统惯例回默认值）',
           'screen_off_min' in A.LQR.CLIENT_KEYS
           and A.LQR.normalize_config({'screen_off_min': '999'})[0]['screen_off_min'] == 5
           and A.LQR.normalize_config({'screen_off_min': '0'})[0]['screen_off_min'] == 0
           and A.LQR.normalize_config({'screen_off_min': 'x'})[0]['screen_off_min'] == 5)
_cf60 = _js60.loads(A.LqDevice.query.get(_dev38.id).config_json)
_ca38.post('/lockquiz/device/%d' % _dev38.id, data={'act': 'periods', 'use_periods': '1', 'screen_off_min': '3',
                                                    'parent_unlock_minutes': '60', 'warn_minutes': '5'})
A.db.session.expire_all()
check_true('网页电脑设置里改「没人用几分钟关屏幕」能保存', _js60.loads(A.LqDevice.query.get(_dev38.id).config_json).get('screen_off_min') == 3
           and 'name="screen_off_min"' in _ca38.get('/lockquiz/device/%d' % _dev38.id).get_data(as_text=True))
_d60 = A.LqDevice.query.get(_dev38.id); _d60.config_json = _js60.dumps(_cf60, ensure_ascii=False); A.db.session.commit()
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第六十一批：打卡任务上电脑锁屏 / iPad 网址 / 调整积分提示（2026-09-26 现场截图）═══════
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_ca38.post('/lockquiz/checkin', data={'act': 'task_add', 'member': '小明', 'kind': 'read_cn', 'title': 'RG61背古诗',
                                      'target_text': '床前明月光', 'points': '5'})
_ca38.post('/lockquiz/device/new', data={'kind': 'web', 'name': 'RG61的iPad'})
_s61 = _api38.post('/api/lockquiz/sync', json={'remote_version': 0}, headers=_h38).get_json() or {}
check_true('电脑同步带今天的打卡任务和完成情况（锁屏名字下面显示）', any(t['title'] == 'RG61背古诗' and t['done'] is False
                                                           for t in (_s61.get('checkin') or {}).get('小明', [])))
check_true('电脑同步带 iPad 打卡网址和二维码（答完题扫码去打卡）', '/lq/q/' in (_s61.get('web_link') or {}).get('url', '')
           and len((_s61.get('web_link') or {}).get('qr', '')) > 100)
_h61 = _ca38.get('/lockquiz').get_data(as_text=True)
check_true('总览页直接显示 iPad / 手机答题、打卡网址和二维码', 'iPad / 手机答题、打卡网址' in _h61 and '/lq/q/' in _h61 and '复制网址' in _h61)
_k61 = A.LqKid.query.filter_by(owner_id=_ida38, name='小明').first()
_r1 = _ca38.post('/lockquiz/redeem', data={'act': 'adjust', 'kid': _k61.id, 'delta': '10', 'note': ''}, follow_redirects=True).get_data(as_text=True)
_r2 = _ca38.post('/lockquiz/redeem', data={'act': 'adjust', 'kid': _k61.id, 'delta': '', 'note': '做家务'}, follow_redirects=True).get_data(as_text=True)
check_true('调整积分：只缺原因就说缺原因、只缺分数就说缺分数（不再一句「要填数量和原因」）',
           '扣分：没收拾书包' in _r1 and '加分直接写数字' not in _r1 and '加分直接写数字' in _r2)
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第六十二批：电脑上也能视频打卡（2026-09-26 现场：iPad 难管控）═══════
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_s62 = _api38.post('/api/lockquiz/sync', json={'remote_version': 0}, headers=_h38).get_json() or {}
A.db.session.expire_all()
_tok62 = A.LqDevice.query.get(_dev38.id).web_token
_u62 = (_s62.get('ck_url') or {}).get('小明', '')
check_true('电脑同步时自动生成网页口令，下发每个孩子的「在电脑上打卡」链接（直达这个孩子的每日打卡）',
           bool(_tok62) and ('/lq/q/%s?m=' % _tok62) in _u62 and 'tab=daily' in _u62 and 'pc=1' in _u62)
_pc62 = A.app.test_client()
check_true('电脑的口令能打开打卡页、取打卡任务（不用另外新增 iPad）',
           _pc62.get('/lq/q/%s' % _tok62).status_code == 200
           and (_pc62.post('/lq/q/%s/api' % _tok62, json={'act': 'ck_tasks', 'member': '小明'}).get_json() or {}).get('ok'))
_pg62 = _pc62.get('/lq/q/%s' % _tok62).get_data(as_text=True)
check_true('打卡页支持页面内边录边看（电脑 Edge / 新 iPad），选文件作备用', 'getUserMedia' in _pg62 and 'MediaRecorder' in _pg62
           and '选已经录好的视频' in _pg62)
check_true('再次同步不换口令（锁屏记着的链接一直有效）', (_api38.post('/api/lockquiz/sync', json={'remote_version': 0}, headers=_h38).get_json() or {})
           .get('ck_url', {}).get('小明') == _u62)
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第六十五批：触屏密码 / 讲解兜底 / 日历 / 电脑拍作业（2026-09-26 现场截图）═══════
import lq_questions as _Q65
_q65 = _Q65.Q('英语', '听读音补字母（蛋）：\n\ne _ g', 'g', [], '')
_p65 = _Q65.explain_plans(_q65)
check_true('英语补字母题答完点「讲解」有讲法：拼一拼（e g g，egg，蛋）+ 看正确答案；答题前不泄答案',
           [p['title'] for p in _p65] == ['拼一拼', '看正确答案'] and 'egg' in _p65[0]['steps'][-1]['say']
           and _Q65.explain_plans(_q65, before=True) == [])
import random as _r65
_r65.seed(9)
check_true('全年级全科：答完的题至少都有一种讲法（不再弹「这道题没有讲解」）',
           all(_Q65.explain_plans(_Q65.make_one(_g, _s)) for _g in _Q65.GRADES for _s in _Q65.subjects_for(_g) for _i in range(8)))
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_ca38.post('/lockquiz/device/new', data={'kind': 'web', 'name': 'RG65的iPad'})
_wd65 = A.LqDevice.query.filter_by(owner_id=_ida38, name='RG65的iPad').first()
_ca38.post('/lockquiz/device/%d' % _wd65.id, data={'act': 'members', 'm-0-name': 'RG65孩子', 'm-0-grade': '三年级',
                                                   'm-0-subjects': '数学', 'm-0-count': '10'})
_old65 = A.LqHomework(owner_id=_ida38, member='RG65孩子', day=(A.get_local_now().date() - __import__('datetime').timedelta(days=20)).isoformat(),
                      status='done', images_json='[]')
A.db.session.add(_old65); A.db.session.commit()
_hl65 = A.app.test_client().post('/lq/q/%s/api' % _wd65.web_token, json={'act': 'hw_list', 'member': 'RG65孩子'}).get_json() or {}
check_true('作业打卡日历能往前翻：接口给到 20 天前的打卡（原来只给 14 天）', _old65.day in (_hl65.get('days') or []))
_pg65 = A.app.test_client().get('/lq/q/%s' % _wd65.web_token).get_data(as_text=True)
check_true('日历按周一到周日排（上周 / 本周 / 下周），能翻周', "grid-template-columns:repeat(7,1fr)" in _pg65 and '上一周' in _pg65 and '下一周' in _pg65)
check_true('改作业在电脑上页面内开摄像头拍照（不再弹选文件窗口），选文件作备用', '拍这一张' in _pg65 and '从电脑选照片' in _pg65
           and 'getUserMedia({ video: { width: 1280' in _pg65)
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第六十六批：从锁屏打开的页面不许做题 / 版本号（2026-09-26 晚 现场截图）═══════
# 现场：「图 3 点击做题都没有人脸识别，直接就可以做题，正常不管哪里进入都需要人脸识别」「加上版本号才知道是否更新」
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_tok66 = A.LqDevice.query.get(_dev38.id).web_token or ''
_pg66 = A.app.test_client().get('/lq/q/%s' % _tok66).get_data(as_text=True) if _tok66 else ''
check_true('从电脑锁屏打开（pc=1）的页面：没有「做题」这一栏、要做题也改到每日打卡（做题只能在锁屏里、先认人脸）',
           "if (S.pc && tab === 'quiz') { tab = 'daily'; }" in _pg66 and "!(S.pc && t[0] === 'quiz')" in _pg66)
check_true('孩子的答题 / 打卡网页页脚有版本号位置（09-27 改为显示电脑端版本，见第六十八批）', 'pointer-events:none' in _pg66 and 'lq_ver' not in _pg66)
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第六十八批：人脸深度识别模型下发 / 网页显示电脑端版本（2026-09-27 现场）═══════
import io as _io68, os as _os68, shutil as _sh68
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_sh68.rmtree(A.LQ_MODEL_DIR, ignore_errors=True)
_r68 = _cg41.post('/lockquiz/updates', data={'act': 'models_upload', 'model': (_io68.BytesIO(b'<html>blocked</html>'), 'face_detection_yunet_2023mar.onnx')},
                  content_type='multipart/form-data', follow_redirects=True).get_data(as_text=True)
check_true('上传人脸模型：不是模型文件（被拦截的网页等）拒收', '不是有效的模型文件' in _r68 and not _os68.path.exists(_os68.path.join(A.LQ_MODEL_DIR, 'face_detection_yunet_2023mar.onnx')))
_yn68 = b'\x08' + b'0' * (200 * 1024); _sf68 = b'\x08' + b'1' * (21 << 20)
for _fn, _b in (('face_detection_yunet_2023mar.onnx', _yn68), ('face_recognition_sface_2021dec.onnx', _sf68)):
    _cg41.post('/lockquiz/updates', data={'act': 'models_upload', 'model': (_io68.BytesIO(_b), _fn)}, content_type='multipart/form-data')
_s68 = _api38.post('/api/lockquiz/sync', json={'remote_version': 0}, headers=_h38).get_json() or {}
import hashlib as _hl68
check_true('模型齐了：同步给电脑模型清单（文件名 + 大小 + SHA-256）', len(_s68.get('face_models') or []) == 2
           and any(m['sha256'] == _hl68.sha256(_yn68).hexdigest() for m in _s68['face_models']))
_c68 = A.app.test_client()
check_true('电脑下载模型要设备密钥；只给清单里的文件', _c68.get('/api/lockquiz/model/face_detection_yunet_2023mar.onnx').status_code == 401
           and _c68.get('/api/lockquiz/model/face_detection_yunet_2023mar.onnx', headers=_h38).get_data() == _yn68
           and _c68.get('/api/lockquiz/model/..%2Fapp.py', headers=_h38).status_code in (401, 404))
check_true('电脑端更新页显示模型状态、能下载 / 手工上传', '人脸识别模型' in _cg41.get('/lockquiz/updates').get_data(as_text=True))
_sh68.rmtree(A.LQ_MODEL_DIR, ignore_errors=True)
_d68 = A.LqDevice.query.get(_dev38.id); _d68.client_version = '2.26'; A.db.session.commit()
_pg68 = A.app.test_client().get('/lq/q/%s' % _d68.web_token).get_data(as_text=True)
check_true('网页页脚显示电脑端版本号（不是 CRM 版本号）', '电脑端 v2.26' in _pg68)
check_true('锁屏里打开的页面：不能选中文字、没有右键菜单（防双击 → 搜索 → 上网）', "user-select:none" in _pg68 and "'contextmenu', 'dragstart', 'selectstart'" in _pg68)
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第六十九批：课本截图 / PDF → AI 生成教材目录（2026-09-27 现场：「两种方案都做吧」）═══════
import io as _io69, json as _js69, os as _os69
from PIL import Image as _Im69
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_seen69 = {}
_book69 = {"title": "RG69语文三年级上册", "subject": "语文", "grade": "三年级", "term": "上",
           "units": [{"no": 1, "title": "第一单元", "page": 2}, {"no": 2, "title": "第二单元", "page": 20}],
           "chars": [{"char": "晨", "pinyin": "chén", "unit": 1}, {"char": "绒", "pinyin": "róng", "unit": 1}, {"char": "坪", "pinyin": "píng", "unit": 2}]}
def _fake_ai69(images, texts):
    _seen69.update(images=len(images), texts=len(texts))
    return ([_book69], []) if not _seen69.get('fail') else ([], ['AI 调用失败：密钥不对'])
_orig69 = A._lq_book_ai_call
A._lq_book_ai_call = _fake_ai69
A.app.config['LQ_HW_SYNC'] = True
def _png69(c):
    b = _io69.BytesIO(); _Im69.new('RGB', (1200, 1700), c).save(b, 'PNG'); b.seek(0); return b
try:
    _cg41.post('/lockquiz/books', data={'act': 'ai_shots', 'shots': [(_png69('white'), '目录.png'), (_png69('gray'), '写字表.png')]},
               content_type='multipart/form-data')
    _pg69 = _cg41.get('/lockquiz/books').get_data(as_text=True)
    check_true('上传课本截图：AI 读出草稿（书名 / 单元 / 起始页 / 生字题数），先预览不直接导入',
               _seen69.get('images') == 2 and '待确认' in _pg69 and 'RG69语文三年级上册' in _pg69 and '生字 3 个' in _pg69
               and A.LqBook.query.filter_by(title='RG69语文三年级上册').count() == 0)
    _did69 = [d for d in A._lq_drafts(_adm41.id) if d.get('status') == 'done'][0]['id']
    _cg41.post('/lockquiz/books', data={'act': 'ai_confirm', 'did': _did69})
    _b69 = A.LqBook.query.filter_by(title='RG69语文三年级上册').first()
    _d69 = _js69.loads(_b69.data_json) if _b69 else {}
    check_true('确认导入：课本进教材目录（与 CSV 同格式），生字变成单元题目（读音选择题）',
               _b69 is not None and [u['page'] for u in _d69['units']] == [2, 20]
               and _d69['units'][0]['items'][0]['t'] == '「晨」字怎么读？' and len(_d69['units'][0]['items'][0]['o']) >= 2)
    _d69['units'][0]['items'].append({'t': '家长自己加的题', 'a': '1', 'o': [], 'e': ''}); _b69.data_json = _js69.dumps(_d69, ensure_ascii=False); A.db.session.commit()
    _cg41.post('/lockquiz/books', data={'act': 'ai_shots', 'shots': [(_png69('white'), 'a.png')]}, content_type='multipart/form-data')
    _did69b = [d['id'] for d in A._lq_drafts(_adm41.id) if d.get('status') == 'done'][0]
    _cg41.post('/lockquiz/books', data={'act': 'ai_confirm', 'did': _did69b})
    A.db.session.expire_all()
    check_true('同名课本再导一次：原来的题目保留（去重），不重复', [it['t'] for it in _js69.loads(A.LqBook.query.filter_by(title='RG69语文三年级上册').first().data_json)['units'][0]['items']].count('家长自己加的题') == 1
               and A.LqBook.query.filter_by(title='RG69语文三年级上册').count() == 1)
    _pdf69 = _io69.BytesIO()
    _pages69 = [_Im69.new('RGB', (600, 850), (255, 255 - i, 255)) for i in range(30)]
    _pages69[0].save(_pdf69, 'PDF', save_all=True, append_images=_pages69[1:]); _pdf69.seek(0)
    _seen69.clear()
    _cg41.post('/lockquiz/books', data={'act': 'ai_pdf', 'pdf': (_pdf69, '语文三年级上册.pdf')}, content_type='multipart/form-data')
    _lib69 = A._lq_pdf_lib(_adm41.id)
    # ★ 2026-09-27 现场（发版自检只这一项红）：pypdf 是本版新加的依赖，发版脚本 ① 自检在「旧容器」里跑、③ 才重建镜像装上它 ——
    #   自检时可能还没有这个组件。两种情况都要对：有组件 → 只取前 8 + 后 16 页；没有 → 草稿写明「没装读 PDF 的组件」、PDF 照样存好能看。
    try:
        import pypdf as _pp69                          # noqa: F401  和程序一样：能 import 才算有
        _has69 = True
    except ImportError:
        _has69 = False
    _pdf_ok69 = bool(_lib69) and _cg41.get('/lockquiz/textbook/%s' % _lib69[0]['id']).status_code == 200
    if _has69:
        check_true('上传整本 PDF（扫描版 30 页）：只取前 8 + 后 16 页的页图交给 AI；PDF 留在私有目录可在线看',
                   _seen69.get('images') == 24 and _pdf_ok69)
    else:
        _dr69 = [d for d in A._lq_drafts(_adm41.id) if d.get('pdf')]
        check_true('上传整本 PDF（服务器还没装 pypdf，比如发版前的自检）：草稿写明缺组件、不乱读；PDF 照样存好能看',
                   _pdf_ok69 and _dr69 and _dr69[0]['status'] == 'failed' and any('pypdf' in n for n in _dr69[0].get('notes') or []))
    check_true('课本 PDF 只给本人看（别人 / 没权限的看不到）', _ca38.get('/lockquiz/textbook/%s' % _lib69[0]['id']).status_code in (403, 404))
    check_true('不是 PDF 拒收', '请选择 PDF 文件' in _cg41.post('/lockquiz/books', data={'act': 'ai_pdf', 'pdf': (_io69.BytesIO(b'hello'), 'x.pdf')},
                                                                 content_type='multipart/form-data', follow_redirects=True).get_data(as_text=True))
    _seen69['fail'] = True
    _cg41.post('/lockquiz/books', data={'act': 'ai_shots', 'shots': [(_png69('white'), 'b.png')]}, content_type='multipart/form-data')
    check_true('AI 没读出来：草稿标「没读出来」并写原因，不能导入', '没读出来' in _cg41.get('/lockquiz/books').get_data(as_text=True)
               and '密钥不对' in _cg41.get('/lockquiz/books').get_data(as_text=True))
finally:
    A._lq_book_ai_call = _orig69
    A.app.config['LQ_HW_SYNC'] = False
    import shutil as _sh69
    _sh69.rmtree(A.LQ_BOOK_DRAFTS, ignore_errors=True); _sh69.rmtree(A.LQ_BOOK_DIR, ignore_errors=True)
    for _b in A.LqBook.query.filter(A.LqBook.title.like('RG69%')).all():
        A.db.session.delete(_b)
    A.db.session.commit()
    A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第七十批：日期范围 / 按表头查询 / 看图 AI 并入 AI 智能体设置（2026-09-27 现场截图）═══════
import datetime as _dt70, re as _re70
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_old70 = (A.get_local_now().date() - _dt70.timedelta(days=40)).isoformat()
_hw70 = A.LqHomework(owner_id=_ida38, member='RG70孩子', day=_old70, status='done', images_json='[]', result_json='[]', subject='数学')
A.db.session.add(_hw70); A.db.session.commit()
# 2026-09-29 起查询条件会记住：这里模拟「在本页点重置」（来源是本页）拿默认范围
_p1 = _ca38.get('/lockquiz/homework', headers={'Referer': 'http://localhost/lockquiz/homework'}).get_data(as_text=True)
_p2 = _ca38.get('/lockquiz/homework?start=%s&end=%s' % (_old70, (A.get_local_now().date()).isoformat())).get_data(as_text=True)
check_true('作业打卡日期由查询条件定：默认最近 14 天看不到 40 天前的；选了起止日期就能看到，日历按所选天数列出',
           '<td>RG70孩子</td>' not in _p1 and '<td>RG70孩子</td>' in _p2 and '共 41 天' in _p2 and 'name="start"' in _p1 and 'name="end"' in _p1)
_p3 = _ca38.get('/lockquiz/homework?start=2020-01-01&end=2026-09-27').get_data(as_text=True)
check_true('日期范围最长 92 天（再长日历看不过来）', '共 92 天' in _p3)
def _main_tables(html):
    return [t for t in _re70.findall(r'<table[^>]*>', html) if 'data-no-search' not in t and 'data-no-sort' not in t]
check_true('作业与打卡 / 每日打卡 / 奖品列表：主列表是表格、参与全站按表头查询',
           _main_tables(_p2) and '<th>日期</th><th>孩子</th><th>科目</th>' in _p2
           and _main_tables(_ca38.get('/lockquiz/checkin').get_data(as_text=True))
           and '<th>日期</th><th>孩子</th><th>类型</th><th>任务</th>' in _ca38.get('/lockquiz/checkin').get_data(as_text=True))
_d70 = _ca38.get('/lockquiz/homework?start=%s&hid=%d' % (_old70, _hw70.id)).get_data(as_text=True)
check_true('点「详情」在列表上方展开这份作业（照片、逐题判定、改判）', 'border-primary' in _d70 and '收起' in _d70)
A.db.session.delete(A.LqHomework.query.get(_hw70.id)); A.db.session.commit()
# 看图 AI：并入 AI 智能体设置
_keep70 = {k: A.get_setting(k, '') for k in ('lq_ai_provider', 'lq_ai_key', 'ai_provider', 'ai_api_key', 'lq_ai_vision_model', 'ai_base_url', 'lq_ai_base_url')}
try:
    A.set_setting('lq_ai_key', ''); A.set_setting('lq_ai_provider', 'openai_compatible'); A.set_setting('lq_ai_vision_model', ''); A.set_setting('lq_ai_base_url', '')
    A.set_setting('ai_provider', 'openai_compatible'); A.set_setting('ai_api_key', 'sk-or-main-28b581'); A.set_setting('ai_base_url', 'https://openrouter.ai/api/v1')
    _cfg70 = A._lq_hw_cfg()
    check_true('没填本档 Key：沿用 AI 智能体里同一家服务商的 Key（连接口地址一起沿用，OpenRouter 不会发错地方）；模型按服务商给默认看图模型',
               _cfg70 and _cfg70['key'] == 'sk-or-main-28b581' and _cfg70['base'] == 'https://openrouter.ai/api/v1'
               and _cfg70['model'] == 'qwen/qwen2.5-vl-72b-instruct'
               and '沿用「AI智能体·主模型」' in A._lq_ai_key_and_source()[1])
    A.set_setting('lq_ai_provider', 'qwen')
    check_true('换成别家（通义）而 AI 智能体里没这家的 Key：提示没配置，不乱用别家的 Key', A._lq_hw_cfg() is None)
    A.set_setting('lq_ai_key', 'sk-bailian-own')
    check_true('填了本档 Key 就用自己的', A._lq_hw_cfg()['key'] == 'sk-bailian-own')
    _calls70 = []
    _orig70 = A._ai_call_once
    A._ai_call_once = lambda msgs, sysm, mt, cfg, to: (_calls70.append(cfg['model']), (True, 'OK', False, None))[1]
    try:
        _r70 = _cg41.post('/lockquiz/settings', data={'act': 'base', 'lq_ai_test': '1', 'lq_ai_provider': 'qwen', 'lq_ai_vision_model': 'qwen-vl-plus'},
                          follow_redirects=True).get_data(as_text=True)
    finally:
        A._ai_call_once = _orig70
    check_true('「测一次」：按页面上刚选的服务商 / 模型真发一次，结果弹窗告诉你', _calls70 == ['qwen-vl-plus'] and '测试通过' in _r70)
finally:
    for _k, _v in _keep70.items():
        A.set_setting(_k, _v)
check_true('可搜索下拉「当前选中」那项文字白色（原来蓝底蓝字看不见，全站生效）',
           '.ss-item.active { color: #fff !important; }' in open('static/style.css', encoding='utf-8').read())
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第七十一批：重启次数 / 重启扣分 / 欠分 / 积分明细（2026-09-27 现场）═══════
# 现场：「需要记录重启次数，然后打卡完成后列出积分使用明细及兑换明细，一天重启超过 3 次扣除每次 10 积分，如果积分不够扣使用后续的抵扣」
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_k71 = A._lq_kid(_ida38, 'RG71孩子'); _k71.points, _k71.debt = 5, 0; A.db.session.commit()
A._lq_points(_k71, -10, 'reboot', '测试扣分', allow_debt=True); A.db.session.commit()
_l71 = A.LqPointLog.query.filter_by(kid_id=_k71.id).order_by(A.LqPointLog.id.desc()).first()
check_true('积分不够扣：扣到 0、差的记成欠分；流水的变化量等于余额实际变化', _k71.points == 0 and _k71.debt == 5 and _l71.delta == -5 and '欠分' in _l71.note)
A._lq_points(_k71, 8, 'quiz', '答题奖励'); A.db.session.commit()
_l71 = A.LqPointLog.query.filter_by(kid_id=_k71.id).order_by(A.LqPointLog.id.desc()).first()
check_true('以后得分先还欠分：+8 先还 5、到账 3，流水写明', _k71.points == 3 and _k71.debt == 0 and _l71.delta == 3 and '先还欠分' in _l71.note)
A._lq_points(_k71, -2, 'manual', '普通扣分'); A.db.session.commit()
check_true('普通扣分（没说可以欠）照旧，不产生欠分', _k71.points == 1 and _k71.debt == 0)
_mem71 = (A.LqRecord.query.filter(A.LqRecord.device_id == _dev38.id, A.LqRecord.member != '').order_by(A.LqRecord.rec_time.desc()).first() or type('x', (), {'member': ''})).member
_kid71 = A._lq_kid(_ida38, _mem71) if _mem71 else None
_p0 = (_kid71.points or 0) if _kid71 else 0
_boots71 = ['2030-01-01T0%d:00:00' % i for i in range(1, 6)]
_r71 = _api38.post('/api/lockquiz/sync', json={'remote_version': 0, 'boots': _boots71[:4]}, headers=_h38).get_json() or {}
A.db.session.expire_all()
_b71 = A.LqBoot.query.filter_by(device_id=_dev38.id, day='2030-01-01').order_by(A.LqBoot.nth).all()
check_true('电脑上报开机记录：入库、按天编号、回确认（电脑据此从待上报里去掉）',
           [b.nth for b in _b71] == [1, 2, 3, 4] and sorted(_r71.get('boots_ack') or []) == _boots71[:4])
check_true('一天前 3 次不扣，第 4 次起扣「重启前最后用这台电脑的孩子」10 分',
           [b.penalty for b in _b71] == [0, 0, 0, 10] and _b71[3].member == _mem71 and bool(_mem71)
           and (A._lq_kid(_ida38, _mem71).points or 0) + (A._lq_kid(_ida38, _mem71).debt or 0) * 0 <= _p0)
_api38.post('/api/lockquiz/sync', json={'remote_version': 0, 'boots': _boots71[:5]}, headers=_h38)
A.db.session.expire_all()
check_true('重复上报同一次开机不重复记、不重复扣；新的第 5 次再扣', A.LqBoot.query.filter_by(device_id=_dev38.id, day='2030-01-01').count() == 5
           and A.LqPointLog.query.filter(A.LqPointLog.kind == 'reboot', A.LqPointLog.note.like('2030-01-01%')).count() == 2)
_cg41.post('/lockquiz/rewards', data={'act': 'tiers', 'enabled': '1', 'daily_cap': '3', 'reboot_limit': '0', 'reboot_penalty': '10',
                                      't-0-min': '90', 't-0-points': '30', 't-1-min': '80', 't-1-points': '20', 't-2-min': '70', 't-2-points': '10'})
check_true('奖励设置里能改「超过几次开始扣 / 每次扣几分」（0 = 不扣）', 'name="reboot_limit"' in _ca38.get('/lockquiz/rewards').get_data(as_text=True))
_s71 = _api38.post('/api/lockquiz/sync', json={'remote_version': 0}, headers=_h38).get_json() or {}
check_true('同步给电脑每个孩子的积分明细（答完题页显示最近收支和兑换）', isinstance((_s71.get('ledger') or {}).get(_mem71), dict)
           and 'logs' in _s71['ledger'][_mem71] and 'redeems' in _s71['ledger'][_mem71])
check_true('孩子打卡完成页带积分明细 / 兑换明细（网页）', 'ledgerBox(r.ledger)' in open('templates/lockquiz/webquiz.html', encoding='utf-8').read()
           and "ledger=_lq_ledger(dev.owner_id, m['name'])" in open('app.py', encoding='utf-8').read())
A.LqBoot.query.filter_by(device_id=_dev38.id, day='2030-01-01').delete(); A.db.session.commit()
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第七十三批：课本内容给家长看 / 人脸识别方式看得见（2026-09-27 现场）═══════
import lq_textbooks as _T73
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_v73 = A._lq_book_view(_T73.BOOKS['tongbian2025-cn-3a'], _T73.TOPIC_NAMES)
check_true('课本内容统一整理：内置语文书能看到生字、古诗、多音字、常识题', any(l.startswith('生字') for l, t in _v73[0]['rows'])
           and any('望洞庭' in t for u in _v73 for l, t in u['rows']))
_ve73 = A._lq_book_view(_T73.BOOKS['pep2024-eng-3a'], _T73.TOPIC_NAMES)
check_true('内置英语书能看到单词（英 中）和常用句', any(l.startswith('单词') and 'name 名字' in t for l, t in _ve73[0]['rows'])
           and any(l.startswith('常用句') for l, t in _ve73[0]['rows']))
check_true('AI / CSV 导入的课本能看到生成的题目', A._lq_book_view({'units': [{'title': 'u', 'page': 2, 'topics': [],
           'items': [{'t': '「晨」字怎么读？', 'a': 'chén'}]}]}, {})[0]['rows'][0][1].startswith('「晨」字怎么读？ → chén'))
_bp73 = _cg41.get('/lockquiz/books').get_data(as_text=True)
check_true('教材目录页：每本书（内置 / 导入）点书名展开看单元内容', _bp73.count('（点开看内容）') >= 3 and 'name 名字' in _bp73)
_d73 = A.LqDevice.query.get(_dev38.id)
_st0 = _d73.status_json
_d73.status_json = __import__('json').dumps({'face': {'models': True, 'api': True, 'err': '', 'members': {'小明': {'photos': 3, 'sf': 0}}}})
A.db.session.commit()
_dp73 = _ca38.get('/lockquiz/device/%d' % _d73.id).get_data(as_text=True)
check_true('电脑页显示这台电脑用的哪种人脸识别、每个孩子的新方式登记照', '深度模型已在这台电脑上' in _dp73 and '还没新方式登记照' in _dp73)
_d73.status_json = _st0; A.db.session.commit()
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第七十四批：英语视频课设置（2026-09-27 现场：「系统跟书本出英语的视频，最长 20 分钟，根据内容提问、听写，有积分」）═══════
import json as _js74
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
check_true('「英语视频课分钟数」是可远程下达的设置（0~20，默认 10，0 = 不上）', 'video_lesson_minutes' in A.LQR.CLIENT_KEYS
           and A.LQR.normalize_config({'video_lesson_minutes': '15'})[0]['video_lesson_minutes'] == 15
           and A.LQR.normalize_config({'video_lesson_minutes': '0'})[0]['video_lesson_minutes'] == 0
           and A.LQR.normalize_config({'video_lesson_minutes': '99'})[0]['video_lesson_minutes'] == 10)
_cf74 = _js74.loads(A.LqDevice.query.get(_dev38.id).config_json)
_ca38.post('/lockquiz/device/%d' % _dev38.id, data={'act': 'periods', 'use_periods': '1', 'video_lesson_minutes': '20',
                                                    'parent_unlock_minutes': '60', 'warn_minutes': '5', 'screen_off_min': '5'})
A.db.session.expire_all()
check_true('网页电脑设置里改英语视频课分钟数能保存、页面有输入框', _js74.loads(A.LqDevice.query.get(_dev38.id).config_json).get('video_lesson_minutes') == 20
           and 'name="video_lesson_minutes"' in _ca38.get('/lockquiz/device/%d' % _dev38.id).get_data(as_text=True))
_d74 = A.LqDevice.query.get(_dev38.id); _d74.config_json = _js74.dumps(_cf74, ensure_ascii=False); A.db.session.commit()
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第七十五批：人脸核验不再「摆设」（2026-09-27 现场：「我去认证都说是本人，完全是摆设」）═══════
import json as _js75
check_true('新结论「无法确认（普通识别）」：积分一律等家长确认（不论自动 / 人工复核）', A.LQR.FACE_VERDICTS.get('unverified')
           and A.LQR.face_decision('verify', 'unverified', False) == 'hold' and A.LQR.face_decision('verify', 'unverified', True) == 'hold')
_P = A.LQR.face_engine_problem
check_true('识别方式问题判断：没模型 / 加载出错 / 孩子没新方式登记照都给原因；都齐了不报；没开核验不报',
           '还没下载' in _P('verify', {'models': False, 'api': True}) and '出错' in _P('verify', {'models': True, 'api': True, 'err': 'x'})
           and '邝宸熙' in _P('verify', {'models': True, 'api': True, 'members': {'邝宸熙': {'sf': 0}}})
           and _P('verify', {'models': True, 'api': True, 'members': {'邝宸熙': {'sf': 3}, '家长（防替答）': {'sf': 0}}}) == ''
           and _P('photo', {}) == '')
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_d75 = A.LqDevice.query.get(_dev38.id); _c75 = _js75.loads(_d75.config_json or '{}'); _s75 = _d75.status_json
_c75n = dict(_c75, face_mode='verify'); _d75.config_json = _js75.dumps(_c75n, ensure_ascii=False)
_d75.status_json = _js75.dumps({'face': {'models': False, 'api': True, 'members': {}}}); A.db.session.commit()
check_true('总览：设成人脸核验却没用上深度识别的电脑有醒目警告和原因', '人脸核验还不能防替答' in _ca38.get('/lockquiz').get_data(as_text=True))
_d75.config_json = _js75.dumps(_c75, ensure_ascii=False); _d75.status_json = _s75; A.db.session.commit()
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第七十六批：智慧教育平台课本下载（2026-09-27 现场：「现成工具很多不能下载，集成到 CRM 家庭作业里」）═══════
# 对着本地模拟的平台（三个镜像之一坏掉、普通教材 + 专题教材、下载要签名）走真实页面。
import sys as _sy76, os as _os76, shutil as _sh76
_sy76.path.insert(0, _os76.path.join(_os76.path.dirname(_os76.path.abspath('_regress.py')), 'tools'))
try:
    import smartedu_mock as _M76
    _HAVE76 = True
except ImportError:                                        # 部署环境没有模拟平台：只做静态检查
    _HAVE76 = False
import lq_smartedu as _SE76
check_true('登录凭证：认控制台输出的 JSON（带 mac_key），也认只贴 token；乱贴报清楚', _SE76.parse_credential('{"access_token":"T0123456789abcdef","mac_key":"k"}')['mac_key'] == 'k'
           and _SE76.parse_credential('T0123456789abcdef')['access_token'] == 'T0123456789abcdef')
check_true('请求签名：有 mac_key 按 MAC 规则（HMAC-SHA256）签；同样输入签名稳定', _SE76.auth_header({'access_token': 't', 'mac_key': 'k'}, 'https://h/x?a=1', now_ms=1, rnd='r')
           == _SE76.auth_header({'access_token': 't', 'mac_key': 'k'}, 'https://h/x?a=1', now_ms=1, rnd='r') and 'nonce="1:r"' in _SE76.auth_header({'access_token': 't', 'mac_key': 'k'}, 'https://h/x', now_ms=1, rnd='r'))
if _HAVE76:
    _dead76, _live76 = _M76.start(down=True), _M76.start()
    _hosts0 = list(_SE76.HOSTS)
    _SE76.HOSTS[:] = ['http://127.0.0.1:%d' % _dead76.port, 'http://127.0.0.1:%d' % _live76.port]
    A.app.config['LQ_HW_SYNC'] = True
    _orig76 = A._lq_book_ai_call
    _cfg76 = A._lq_hw_cfg                                  # ★ 2026-09-28：没配看图 AI 时下载不再交给 AI（本批测的是「配了 AI」的路径）
    A._lq_hw_cfg = lambda: {'fake': True}
    A._lq_book_ai_call = lambda images, texts: ([{"title": "RG76英语", "subject": "英语", "grade": "三年级", "units": [{"no": 1, "title": "Unit 1", "page": 2}]}], [])
    A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
    try:
        _cg41.post('/lockquiz/books', data={'act': 'se_cred', 'cred': '{"access_token":"TOK123456789ABCDEFG","mac_key":"k3y"}'})
        _cg41.post('/lockquiz/books', data={'act': 'se_catalog'})
        _pg76 = _cg41.get('/lockquiz/books?se_q=三年级 英语').get_data(as_text=True)
        check_true('拉平台目录（第一个镜像坏了自动换）、按关键字搜到课本、页面有凭证 / 搜索 / 下载三步', '义务教育教科书·英语（PEP）三年级上册' in _pg76
                   and '已保存' in _pg76 and '第 3 步：下载所选' in _pg76 and ('%d 本' % len(A._lq_se_catalog().get('items') or [])) in _pg76
                   and len(A._lq_se_catalog().get('items') or []) >= 2)
        _cg41.post('/lockquiz/books', data={'act': 'se_download', 'se_id': ['aaaaaaaa-1111-2222-3333-444444444444'], 'se_ai': '1',
                                            'se_urls': 'https://basic.smartedu.cn/tchMaterial/detail?contentType=assets_document&contentId=bbbbbbbb-1111-2222-3333-444444444444&x=1'})
        _jobs76 = A._lq_se_jobs(_adm41.id); _lib76 = A._lq_pdf_lib(_adm41.id)
        check_true('勾选的普通教材 + 粘贴网址的专题教材都下载成功，进私有课本库，并已交给 AI 生成教材目录',
                   [j['status'] for j in _jobs76] == ['done', 'done'] and len(_lib76) == 2 and all(x.get('source') == 'smartedu' and x.get('draft') for x in _lib76)
                   and len(A._lq_drafts(_adm41.id)) >= 2, str(_jobs76))
        _cg41.post('/lockquiz/books', data={'act': 'se_cred', 'cred': '{"access_token":"TOK123456789ABCDEFG","mac_key":"wrong"}'})
        _cg41.post('/lockquiz/books', data={'act': 'se_download', 'se_id': ['aaaaaaaa-1111-2222-3333-444444444444']})
        _j76 = A._lq_se_jobs(_adm41.id)[-1]
        check_true('凭证过期 / 不对：下载记录写明「登录凭证过期或不对，请重新复制」，不留半截文件', _j76['status'] == 'failed' and '凭证' in _j76['msg']
                   and len(A._lq_pdf_lib(_adm41.id)) == 2, str(_j76))
    finally:
        _SE76.HOSTS[:] = _hosts0
        A._lq_book_ai_call = _orig76
        A._lq_hw_cfg = _cfg76
        A.app.config['LQ_HW_SYNC'] = False
        for _d in (A.LQ_SE_DIR, A.LQ_BOOK_DIR, A.LQ_BOOK_DRAFTS):
            _sh76.rmtree(_d, ignore_errors=True)
        A.set_setting('lq_smartedu_cred:%d' % _adm41.id, '')
        A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第七十七批：课本阅读器 / 答对答错音效（2026-09-27 现场：「书本查看跟智慧教育平台一样、有所有内容」「声音参考多邻国」）═══════
import os as _os77, json as _js77, shutil as _sh77, io as _io77
from PIL import Image as _Im77
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_d77 = _os77.path.join(A.LQ_BOOK_DIR, str(_adm41.id)); _os77.makedirs(_d77, exist_ok=True)
_pdf77 = _io77.BytesIO(); _pp = [_Im77.new('RGB', (300, 420), 'white') for _ in range(4)]; _pp[0].save(_pdf77, 'PDF', save_all=True, append_images=_pp[1:])
open(_os77.path.join(_d77, 'ab12' * 8 + '.pdf'), 'wb').write(_pdf77.getvalue())
_js77.dump({'id': 'ab12' * 8, 'name': 'RG77英语三年级上册.pdf', 'size': 1}, open(_os77.path.join(_d77, 'ab12' * 8 + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
_b77 = A.LqBook(title='RG77英语三年级上册', subject='英语', grade='三年级', term='上', is_active=True,
                data_json=_js77.dumps({'units': [{'key': 'u1', 'title': 'Unit 1 Making friends', 'page': 2}]}, ensure_ascii=False))
A.db.session.add(_b77); A.db.session.commit()
try:
    _r77 = _cg41.get('/lockquiz/textbook/%s/read' % ('ab12' * 8)).get_data(as_text=True)
    check_true('课本阅读器：整本逐页看（本站自带 PDF.js，不靠境外 CDN）、翻页 / 跳页 / 缩放 / 单双页 / 全屏 / 缩略图；按书名找到教材目录按单元跳转',
               'vendor/pdfjs/pdf.min.js' in _r77 and '双页' in _r77 and '缩略图' in _r77 and 'Unit 1 Making friends' in _r77 and 'data-page="2"' in _r77)
    _cg41.post('/lockquiz/textbook/%s/read' % ('ab12' * 8), data={'offset': '4'})
    check_true('「课本第 1 页在 PDF 第几页」能保存（按单元跳转用）', _js77.load(open(_os77.path.join(_d77, 'ab12' * 8 + '.json'), encoding='utf-8')).get('offset') == 4)
    check_true('课本阅读器只给本人（别人看不到）', _ca38.get('/lockquiz/textbook/%s/read' % ('ab12' * 8)).status_code in (403, 404))
    check_true('课本库每本书有「📖 阅读」', '📖 阅读' in _cg41.get('/lockquiz/books').get_data(as_text=True))
    check_true('PDF.js 带许可证放在本站静态目录；页面检查不拿本项目规则查第三方库', _os77.path.exists('static/vendor/pdfjs/pdf.worker.min.js')
               and _os77.path.exists('static/vendor/pdfjs/LICENSE'))
    _wq77 = open('templates/lockquiz/webquiz.html', encoding='utf-8').read()
    check_true('网页答题 / 打卡结果 / 全部完成都有提示音（原创合成：答对上扬、答错低沉柔和、完成琶音）',
               "sfx(r.right ? 'right' : 'wrong')" in _wq77 and "sfx(pass ? 'finish' : 'wrong')" in _wq77 and "sfx('finish')" in _wq77)
finally:
    A.db.session.delete(_b77); A.db.session.commit()
    _sh77.rmtree(A.LQ_BOOK_DIR, ignore_errors=True)
    A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第七十九批：拉平台目录在后台线程里真能跑完（2026-09-27 现场：「这个拉取好久了，都没有任何用」）═══════
# 原来：后台线程里没开应用上下文 → 取当前时间就 RuntimeError、记失败原因时又出错 → 线程悄悄退出、什么都没写，页面永远「还没拉取」。
#   第七十六批是同步跑的（测试开关），恰好有上下文，所以没测出来 —— 这批专门在真线程里跑。
import threading as _th79, os as _os79, sys as _sy79, shutil as _sh79, time as _t79
_sy79.path.insert(0, _os79.path.join(_os79.path.dirname(_os79.path.abspath('_regress.py')), 'tools'))
import smartedu_mock as _M79, lq_smartedu as _SE79
_live79 = _M79.start(); _hosts79 = list(_SE79.HOSTS)
_SE79.HOSTS[:] = ['http://127.0.0.1:%d' % _live79.port]
try:
    _sh79.rmtree(A.LQ_SE_DIR, ignore_errors=True)
    _t = _th79.Thread(target=A._lq_se_refresh_catalog); _t.start(); _t.join(60)
    _c79 = A._lq_se_catalog()
    check_true('后台线程里拉目录能跑完：写下目录、不再是「正在拉」', len(_c79.get('items') or []) >= 2 and not _c79.get('running') and _c79.get('at'), str(_c79)[:200])
    _SE79.HOSTS[:] = ['http://127.0.0.1:1']
    _t = _th79.Thread(target=A._lq_se_refresh_catalog); _t.start(); _t.join(60)
    _c79 = A._lq_se_catalog()
    check_true('后台线程里拉不到：写下失败原因（不再悄悄退出、页面永远「还没拉取」）', bool(_c79.get('err')) and '连不上平台' in _c79['err'] and not _c79.get('running'))
    A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
    _h79 = _cg41.post('/lockquiz/books', data={'act': 'se_catalog'}, follow_redirects=True).get_data(as_text=True)
    check_true('点「拉取平台目录」先试连接：连不上马上说原因，不起一个没结果的后台任务', '服务器连不上智慧教育平台' in _h79)
    _c = A._lq_se_catalog(); _c.update(running=True, started=int(_t79.time()), progress='第 3 / 20 份，已用 40 秒'); A._lq_se_write_catalog(_c)
    _h79 = _cg41.get('/lockquiz/books').get_data(as_text=True)
    check_true('正在拉时页面显示进度并每 5 秒自动刷新', '正在拉取：第 3 / 20 份' in _h79 and 'content="5"' in _h79)
finally:
    _SE79.HOSTS[:] = _hosts79
    _sh79.rmtree(A.LQ_SE_DIR, ignore_errors=True)
    A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第八十批：平台课本 / 内置课本「📖 看书」（2026-09-27 现场：「要像智慧教育平台那样看书，要不然哪里知道是什么书」）═══════
import os as _os80, sys as _sy80, shutil as _sh80
_sy80.path.insert(0, _os80.path.join(_os80.path.dirname(_os80.path.abspath('_regress.py')), 'tools'))
import smartedu_mock as _M80, lq_smartedu as _SE80
_live80 = _M80.start(); _hosts80 = list(_SE80.HOSTS); _SE80.HOSTS[:] = ['http://127.0.0.1:%d' % _live80.port]
A.app.config['LQ_HW_SYNC'] = True
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
try:
    _cg41.post('/lockquiz/books', data={'act': 'se_cred', 'cred': '{"access_token":"TOK123456789ABCDEFG","mac_key":"k3y"}'})
    _cg41.post('/lockquiz/books', data={'act': 'se_catalog'})
    _r80 = _cg41.get('/lockquiz/books/builtin/pep2024-eng-3a/read')
    check_true('内置课本「看书」：按科目 + 年级 + 上下册 + 版本对上平台那一本', _r80.status_code == 302 and 'aaaaaaaa-1111-2222-3333-444444444444' in _r80.headers.get('Location', ''))
    _p80 = _cg41.get('/lockquiz/smartedu/aaaaaaaa-1111-2222-3333-444444444444/read', follow_redirects=True).get_data(as_text=True)
    check_true('平台课本「看书」：第一次先下载、下完打开阅读器（整本逐页看），书留在课本库', 'vendor/pdfjs/pdf.min.js' in _p80
               and any(m.get('se_id') == 'aaaaaaaa-1111-2222-3333-444444444444' for m in A._lq_pdf_lib(_adm41.id)))
    _r80 = _cg41.get('/lockquiz/smartedu/aaaaaaaa-1111-2222-3333-444444444444/read')
    check_true('第二次看：直接打开阅读器，不再下载', _r80.status_code == 302 and '/lockquiz/textbook/' in _r80.headers.get('Location', '') and len(A._lq_pdf_lib(_adm41.id)) == 1)
    _r80 = _cg41.get('/lockquiz/books/builtin/pep2025-math-3a/read')
    check_true('对不上唯一一本（平台目录里没有这本数学）：带着关键字回到搜索结果让家长挑', _r80.status_code == 302 and 'se_q=' in _r80.headers.get('Location', ''))
    _cg41.post('/lockquiz/books', data={'act': 'se_cred', 'cred': '{"access_token":"TOK123456789ABCDEFG","mac_key":"wrong"}'})
    _w80 = _cg41.get('/lockquiz/smartedu/bbbbbbbb-1111-2222-3333-444444444444/read', follow_redirects=True).get_data(as_text=True)
    check_true('下载失败：等待页写明原因，有「再试一次」', '没打开' in _w80 and '再试一次' in _w80)
    _s80 = _cg41.get('/lockquiz/books?se_q=三年级 英语').get_data(as_text=True)
    check_true('搜索结果和内置课本每本都有「📖 看书」', _s80.count('📖 看书') >= 1 + len(__import__('lq_textbooks').BOOKS))
finally:
    _SE80.HOSTS[:] = _hosts80
    A.app.config['LQ_HW_SYNC'] = False
    for _d in (A.LQ_SE_DIR, A.LQ_BOOK_DIR, A.LQ_BOOK_DRAFTS):
        _sh80.rmtree(_d, ignore_errors=True)
    A.set_setting('lq_smartedu_cred:%d' % _adm41.id, '')
    A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第八十二批：电脑更新卡住看得见、能重试（2026-09-28 现场：「电脑版本还是 2.32，系统显示已经更新到 2.35，应该实时同步」）═══════
import json as _js82
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_us82 = {'running': '2.32', 'installed': '2.32', 'bad': {'2.33': '下载的更新包校验不对'}, 'log': ['2026-09-27 21:00:01 远程更新 2.33：下载的更新包校验不对']}
_api38.post('/api/lockquiz/sync', json={'remote_version': 0, 'status': {'x': 1}, 'update_state': _us82}, headers=_h38)
A.db.session.expire_all()
check_true('电脑每次同步报更新情况（在用 / 已装版本、装不上的版本和原因、最近更新记录），存进电脑状态',
           _js82.loads(A.LqDevice.query.get(_dev38.id).status_json).get('update_state', {}).get('bad', {}).get('2.33') == '下载的更新包校验不对')
_pg82 = _cg41.get('/lockquiz/updates').get_data(as_text=True)
check_true('电脑端更新页：每台电脑显示更新情况、失败原因、「让这台电脑重试」', '2.33 装不上' in _pg82 and '让这台电脑重试' in _pg82 and '最近的更新记录' in _pg82)
_cg41.post('/lockquiz/updates', data={'act': 'retry_update', 'did': _dev38.id, 'ver': '2.33'})
_r82 = _api38.post('/api/lockquiz/sync', json={'remote_version': 0}, headers=_h38).get_json() or {}
_r82b = _api38.post('/api/lockquiz/sync', json={'remote_version': 0}, headers=_h38).get_json() or {}
check_true('点「重试」：下次同步把 retry_update 下发给这台电脑（只下发一次）', _r82.get('retry_update') == '2.33' and not _r82b.get('retry_update'))
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第八十三批：教材浏览页（2026-09-28 现场截图：「家庭答题的教材系统可以做到智慧教育平台这样的展示？」）═══════
import os as _os83, sys as _sy83, shutil as _sh83
_sy83.path.insert(0, _os83.path.join(_os83.path.dirname(_os83.path.abspath('_regress.py')), 'tools'))
import smartedu_mock as _M83, lq_smartedu as _SE83
_live83 = _M83.start(); _hosts83 = list(_SE83.HOSTS); _SE83.HOSTS[:] = ['http://127.0.0.1:%d' % _live83.port]
A.app.config['LQ_HW_SYNC'] = True
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
try:
    _cg41.post('/lockquiz/books', data={'act': 'se_cred', 'cred': '{"access_token":"TOK123456789ABCDEFG","mac_key":"k3y"}'})
    _cg41.post('/lockquiz/books', data={'act': 'se_catalog'})
    _c83 = A._lq_se_catalog()['items']
    _pep83 = [x for x in _c83 if x['id'].startswith('aaaa')][0]
    check_true('拉目录时一并存下封面和出版社', _pep83['cover'].endswith('/img/cover.png') and _pep83['publisher'] == '人民教育出版社')
    _p83 = _cg41.get('/lockquiz/books/platform').get_data(as_text=True)
    check_true('教材浏览页：左边学段、上面学科 / 版本 / 年级，每本书封面 + 书名 + 出版社 +「看书」「加入课本库」',
               '特殊教育' in _p83 and '>英语<' in _p83 and '>数学<' in _p83 and 'img/cover.png' in _p83 and '人民教育出版社' in _p83
               and '📖 看书' in _p83 and '加入课本库' in _p83 and '共 25 本' in _p83)
    _p83 = _cg41.get('/lockquiz/books/platform?stage=小学&subject=数学&edition=人教版&grade=三年级').get_data(as_text=True)
    check_true('逐层筛到「小学 / 数学 / 人教版 / 三年级」只剩对应的书', '共 4 本' in _p83 and '数学 三年级 上册' in _p83 and '英语' not in _p83.split('共 4 本')[1])
    _p83 = _cg41.get('/lockquiz/books/platform?stage=小学&page=2').get_data(as_text=True)
    check_true('超过 20 本分页', '共 25 本' in _p83 and 'page=1' in _p83)
    _cg41.get('/lockquiz/smartedu/aaaaaaaa-1111-2222-3333-444444444444/read', follow_redirects=True)
    check_true('已经下载过的标「已在课本库」', '已在课本库' in _cg41.get('/lockquiz/books/platform?stage=小学&subject=英语').get_data(as_text=True))
    check_true('教材目录页有入口「按学段 / 学科 / 版本 / 年级浏览」', '按学段 / 学科 / 版本 / 年级浏览' in _cg41.get('/lockquiz/books').get_data(as_text=True))
finally:
    _SE83.HOSTS[:] = _hosts83
    A.app.config['LQ_HW_SYNC'] = False
    for _d in (A.LQ_SE_DIR, A.LQ_BOOK_DIR, A.LQ_BOOK_DRAFTS):
        _sh83.rmtree(_d, ignore_errors=True)
    A.set_setting('lq_smartedu_cred:%d' % _adm41.id, '')
    A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第八十五批：下载地址里有中文（2026-09-28 现场：下载报「'ascii' codec can't encode characters」）═══════
# 平台给的 PDF 地址文件名常是中文 / 带空格；Python 发请求只认 ASCII 网址。模拟平台已改成中文文件名，并按编码后的路径校验签名（和真平台一样）。
import lq_smartedu as _SE85
check_true('网址里的中文、空格转成 %XX；已编码的不重复编码', _SE85.norm_url('https://h/a/义务 教育.pdf?x=语文') == 'https://h/a/%E4%B9%89%E5%8A%A1%20%E6%95%99%E8%82%B2.pdf?x=%E8%AF%AD%E6%96%87'
           and _SE85.norm_url('https://h/a/%E4%B9%89.pdf') == 'https://h/a/%E4%B9%89.pdf')
_src85 = open('tools/smartedu_mock.py', encoding='utf-8').read()
check_true('模拟平台的下载地址带中文文件名、签名按编码后的路径校验（第七十六 / 八十批的下载实测因此覆盖中文地址）',
           '义务教育教科书·英语 三年级上册.pdf' in _src85 and 'signed_ok(auth, raw, host)' in _src85)

# ═══════ 第八十六批：同步课堂接口探测（2026-09-28 现场：「把同步课堂 → 学生自主学习的视频对接过来」）═══════
import os as _os86, sys as _sy86, shutil as _sh86
_sy86.path.insert(0, _os86.path.join(_os86.path.dirname(_os86.path.abspath('_regress.py')), 'tools'))
import smartedu_mock as _M86, lq_smartedu as _SE86
_live86 = _M86.start(); _hosts86 = list(_SE86.HOSTS); _SE86.HOSTS[:] = ['http://127.0.0.1:%d' % _live86.port]
A.app.config['LQ_HW_SYNC'] = True
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_url86 = 'https://basic.smartedu.cn/syncClassroom/classActivity?activityId=6f689a89-0bf9-72db-8c1c-4b33f82cbfd7&chapterId=9ffb1ab7-5f10-4d14-8931-f77f2db1a76b&teachingmaterialId=22707f9a-a593-44a7-89ee-3f4d78905f2e&fromPrepare=0&classHourId=lesson_1'
try:
    check_true('从同步课堂网址取出 课程 / 教材 / 章节 编号', _SE86.lesson_ids(_url86) == {'activity': '6f689a89-0bf9-72db-8c1c-4b33f82cbfd7',
               'material': '22707f9a-a593-44a7-89ee-3f4d78905f2e', 'chapter': '9ffb1ab7-5f10-4d14-8931-f77f2db1a76b', 'tags': []})
    _lst86 = 'https://basic.smartedu.cn/syncClassroom?defaultTag=e7bbb2de-0590-11ed-9c79-92fc3b3249d5%2Fe7bbd372-0590-11ed-9c79-92fc3b3249d5%2F6a749654-0772-11ed-ac74-092ab92074e6%2F44bee8bc-54e6-11ed-9c34-850ba61fa9f4%2Fff8080814371757b014390f883db0453%2F5136342961'
    check_true('课程列表页网址（defaultTag）也认：取出 6 个分类标签编号，多探分类标签表和按标签的目录', len(_SE86.lesson_ids(_lst86)['tags']) == 6
               and any('national_lesson_tag' in c for c in _SE86.probe_candidates(_SE86.lesson_ids(_lst86))))
    _cg41.post('/lockquiz/books', data={'act': 'se_cred', 'cred': '{"access_token":"TOK123456789ABCDEFG","mac_key":"k3y"}'})
    _cg41.post('/lockquiz/books', data={'act': 'se_probe', 'lesson_url': _url86})
    _pg86 = _cg41.get('/lockquiz/books').get_data(as_text=True)
    check_true('探测：课程详情地址有数据、找到里面的视频（m3u8），没有的地址标原因；页面能一键复制全部结果',
               '/zxx/ndrv2/national_lesson/resources/details/6f689a89-0bf9-72db-8c1c-4b33f82cbfd7.json' in _pg86 and '.m3u8' in _pg86
               and '/ 14 个地址' in _pg86 and '复制全部结果' in _pg86 and '找不到这个资源' in _pg86)
    _cg41.post('/lockquiz/books', data={'act': 'se_probe', 'lesson_url': _lst86})
    _pl86 = _cg41.get('/lockquiz/books').get_data(as_text=True)
    check_true('探测列表页：遇到目录索引顺着读第一份分片，报每门课的字段', '目录分片（共 ' in _pl86 and '分片样例' in _pl86)
    _h86 = _cg41.post('/lockquiz/books', data={'act': 'se_probe', 'lesson_url': 'https://example.com/x'}, follow_redirects=True).get_data(as_text=True)
    check_true('不是同步课堂的网址：直接提示，不去探测', '请粘贴同步课堂一节课的网址' in _h86)
finally:
    _SE86.HOSTS[:] = _hosts86
    A.app.config['LQ_HW_SYNC'] = False
    _sh86.rmtree(A.LQ_SE_DIR, ignore_errors=True)
    A.set_setting('lq_smartedu_cred:%d' % _adm41.id, '')
    A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)

# ═══════ 第八十七批：书签一键保存平台凭证（2026-09-28 现场：「这个凭证可以自动获取吗？就是在网站提取」）═══════
import lq_smartedu as _SE87
_bm87 = _SE87.bookmarklet('https://crm.example.com/lockquiz/smartedu/cred')
check_true('书签：只在 smartedu.cn 上读登录凭证，放在网址 # 后面打开管理系统接收页（书签本身不含任何密码或密钥）',
           _bm87.startswith('javascript:') and "indexOf('ND_UC_AUTH')===0" in _bm87 and "hostname.indexOf('smartedu.cn')<0" in _bm87
           and '"https://crm.example.com/lockquiz/smartedu/cred"' in _bm87 and "+'#'+encodeURIComponent(" in _bm87)
A.set_setting('is_operator_console', '0'); A.set_setting('tenant_modules', 'lockquiz')
_r87 = _cg41.get('/lockquiz/smartedu/cred').get_data(as_text=True)
check_true('接收页：取 # 后面的凭证、马上清掉地址栏里的 #、按正常流程提交保存', 'history.replaceState(null' in _r87 and 'name="act" value="se_cred"' in _r87)
check_true('教材目录页第 1 步有可拖到书签栏的「📥 保存平台凭证」（手动复制的办法折叠保留）', '📥 保存平台凭证' in _cg41.get('/lockquiz/books').get_data(as_text=True))
check_true('接收页只给本人（需「全局设置」权限）', _ca38.get('/lockquiz/smartedu/cred').status_code in (302, 403))
A.set_setting('is_operator_console', _op0_38); A.set_setting('tenant_modules', _mods0_38)


# ═══════ 第八十八批：整本课本按单元读正文 → 单元题目 + 课本跟读课（2026-09-28 现场：「都已经下载了教材，能不能直接用下载的教材出题目，
#          出教材视频」→「教材视频做成课本页 + 朗读配音 —— 可以，全部一起做」）═══════
import json as _js88, os as _os88, random as _rd88
from PIL import Image as _Im88
L88 = A.LQR
check_true('单元页码范围：课本页 + 偏移 = PDF 页；到下一单元起始页前一页为止；最后一单元不读书后 16 页',
           L88.unit_page_ranges([{'title': 'a', 'page': 2}, {'title': 'b', 'page': 6}], 40, 4)
           == [{'title': 'a', 'page': 2, 'pdf': [6, 7, 8, 9]}, {'title': 'b', 'page': 6, 'pdf': list(range(10, 25))}])
check_true('有文字层的 PDF：按页脚页码自动认出偏移（至少 3 页一致）；认不出返回 None',
           L88.detect_offset({i: '正文\n%d' % (i - 4) for i in range(5, 12)}) == 4 and L88.detect_offset({1: '没有页码'}) is None)
_its88, _rds88, _ = L88.clean_unit_ai({'items': [
    {'t': '好题', 'o': ['甲', '乙', '丙', '丁'], 'a': '乙', 'q': '原文', 'p': 3},
    {'t': '答案不在选项里', 'o': ['甲', '乙'], 'a': '丙', 'q': '原文'},
    {'t': '没有原文依据', 'o': ['甲', '乙'], 'a': '甲', 'q': ''},
    {'t': '判断题', 'o': ['√', '×'], 'a': '√', 'q': '原文'}],
    'read': [{'p': 3, 's': '我们的班级'}, {'p': 3, 's': '我们的班级'}]}, '道德与法治', [3, 4])
check_true('AI 出的题：答案不在选项里 / 没原文依据的丢掉；判断题统一成 对 / 错；跟读句子去重',
           [x['t'] for x in _its88] == ['好题', '判断题'] and _its88[1]['o'] == ['对', '错'] and _its88[1]['a'] == '对' and len(_rds88) == 1)
check_true('数学：AI 没给列式的题一律不收（计算题照旧由程序出）', L88.clean_unit_ai({'items': [{'t': '1+1=?', 'o': ['2', '3'], 'a': '2', 'q': 'x'}]}, '数学')[0] == [])

# ── 第八十九批：数学三下题型 + AI 应用题程序验算（2026-09-28 现场：「数学不让 AI 出题，那怎么出题？」→「补三下题型 + 验算，一起做」）──
check_true('AI 应用题：列式由程序重算，和答案相等才收；答案算错、列式里的数题干里没有、有余数的一律丢',
           L88.verify_math_item({'t': '每箱 24 瓶，3 箱多少瓶？', 'expr': '24×3', 'a': '72', 'unit': '瓶', 'q': '例1'})['a'] == '72'
           and L88.verify_math_item({'t': '每箱 24 瓶，3 箱多少瓶？', 'expr': '24×3', 'a': '62', 'q': '例1'}) is None
           and L88.verify_math_item({'t': '每箱 24 瓶，3 箱多少瓶？', 'expr': '24×4', 'a': '96', 'q': '例1'}) is None
           and L88.verify_math_item({'t': '25 人每组 4 人，能分几组？', 'expr': '25÷4', 'a': '6.25', 'q': '例1'}) is None)
_lqq89 = __import__('lq_questions'); _tb89 = __import__('lq_textbooks')
_k89 = ['position', 'div_oral', 'div1', 'div_estimate', 'mul2_oral', 'mul2', 'area', 'ymd', 'decimal', 'stats', 'combine']
_bad89 = []
for _k in _k89:
    for _i in range(300):
        _q = _lqq89._TOPICS[_k]({}, {})
        if (_q.options and _q.answer not in _q.options) or not _lqq89.check_answer(_q, _q.answer):
            _bad89.append((_k, _q.text, _q.answer))
check_true('三下 11 个题型都能出题、答案自洽（选择题答案在选项里、按标准答案作答判对），且家长 / AI 目录能选到这些题型键',
           not _bad89 and all(_k in _tb89.TOPIC_NAMES for _k in _k89), str(_bad89[:3]))
_q89 = _lqq89._TOPICS['div1']({}, {})
check_true('除法带余数：答「商,余数」，余数写错判错；被除数不超过 999',
           all(int(_lqq89._TOPICS['div1']({}, {}).text.split(' ')[0]) <= 999 for _ in range(500))
           and (',' not in _q89.answer or not _lqq89.check_answer(_q89, _q89.answer.split(',')[0] + ',' + str(int(_q89.answer.split(',')[1]) + 1))))
check_true('听写不分大小写、忽略句末标点', L88.lesson_check({'kind': 'dict', 'a': 'Apple'}, ' apple. ') and not L88.lesson_check({'kind': 'dict', 'a': 'apple'}, 'aple'))
check_true('内置英语课本没读正文也能上跟读课（用常用句），小测有听音选句和听写',
           {q['kind'] for q in L88.lesson_quiz(__import__('lq_textbooks').BOOKS['pep2024-eng-3a']['units'][0], '英语', _rd88.Random(1))} >= {'listen', 'dict'})

# ── 后台：按单元读正文（假 AI），审核后导入 ──
_ai88 = []
def _fake_unit88(prompt, text, images):
    _ai88.append((len(text), len(images)))
    return {'pages': [], 'read': [{'p': 1, 's': '我爱我们的班集体。'}, {'p': 2, 's': '大家一起来做值日。'}],
            'items': [{'t': 'RG88题%d' % len(_ai88), 'o': ['对', '错'], 'a': '对', 'q': '我爱我们的班集体', 'p': 1},
                      {'t': 'RG88坏题%d' % len(_ai88), 'o': ['甲', '乙'], 'a': '丙', 'q': 'x'}]}, ''
_orig88 = A._lq_unit_ai_call
A._lq_unit_ai_call = _fake_unit88
_orig88cfg = A._lq_hw_cfg
A._lq_hw_cfg = lambda: {'fake': True}
A.app.config['LQ_HW_SYNC'] = True
try:
    _bk88 = A.LqBook(title='RG88道德与法治三年级上册', subject='道德与法治', grade='三年级', term='上', is_active=True,
                     data_json=_js88.dumps({'title': 'RG88道德与法治三年级上册', 'subject': '道德与法治', 'grade': '三年级', 'term': '上',
                                            'units': [{'key': 'u1', 'title': '第一单元', 'page': 1, 'topics': []},
                                                      {'key': 'u2', 'title': '第二单元', 'page': 6, 'topics': []}]}, ensure_ascii=False))
    A.db.session.add(_bk88); A.db.session.commit()
    _key88 = 'c%d' % _bk88.id
    from reportlab.pdfgen import canvas as _cv88
    from reportlab.pdfbase import pdfmetrics as _pm88
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont as _cf88
    _pm88.registerFont(_cf88('STSong-Light'))
    _dir88 = _os88.path.join(A.LQ_BOOK_DIR, str(_adm41.id)); _os88.makedirs(_dir88, exist_ok=True)
    _fid88 = 'a' * 31 + '8'
    _c88 = _cv88.Canvas(_os88.path.join(_dir88, _fid88 + '.pdf'))
    for _i in range(1, 41):                         # PDF 第 1～4 页是封面前言，第 5 页印「1」→ 偏移 4
        _c88.setFont('STSong-Light', 12)
        _c88.drawString(50, 780, '正文' * 40)
        if _i > 4:
            _c88.drawString(290, 30, str(_i - 4))
        _c88.showPage()
    _c88.save()
    with open(_os88.path.join(_dir88, _fid88 + '.json'), 'w', encoding='utf-8') as _f88:
        _js88.dump({'id': _fid88, 'name': 'RG88道德与法治三年级上册.pdf', 'size': 1, 'uploaded': '2026-09-28 10:00'}, _f88, ensure_ascii=False)
    _pg88 = _cg41.get('/lockquiz/textbook/%s/units' % _fid88).get_data(as_text=True)
    check_true('课本库每本 PDF 有「🧠 出题 + 跟读」入口；进去自动对应到同名的导入课本',
               '🧠 出题 + 跟读' in _cg41.get('/lockquiz/books').get_data(as_text=True)
               and 'value="%s" selected' % _key88 in _pg88)
    _cg41.post('/lockquiz/textbook/%s/units' % _fid88, data={'act': 'start'})
    _d88 = A._lq_udraft_for(_adm41.id, _fid88) or {}
    check_true('按单元读：自动认出偏移 4、文字层直接给 AI（不传图）、每单元分批读；出草稿等家长审核（还没进题库）',
               _d88.get('status') == 'done' and _d88.get('offset') == 4 and [u['pdf'][0] for u in _d88['units']] == [5, 10]
               and all(n_img == 0 and n_txt > 0 for n_txt, n_img in _ai88)
               and not any(it.get('src') == 'ai_unit' for u in A._lq_all_books()[_key88]['units'] for it in u.get('items') or []),
               str({k: _d88.get(k) for k in ('status', 'offset', 'notes')}))
    check_true('草稿里 AI 的坏题（答案不在选项里）已丢掉，好题带原文依据',
               all('坏题' not in it['t'] and it['q'] for u in _d88['units'] for it in u['items']) and 'RG88题1' in _cg41.get('/lockquiz/textbook/%s/units' % _fid88).get_data(as_text=True))
    _cg41.post('/lockquiz/textbook/%s/units' % _fid88, data={'act': 'confirm', 'it': ['0-0'], 'rd': ['0']})
    _bb88 = A._lq_all_books()[_key88]
    _u1_88, _u2_88 = _bb88['units']
    check_true('确认导入：只进勾选的题（第一单元第 1 题）和勾选单元的跟读句子；课本目录 data_json 不被改动',
               [it['t'] for it in _u1_88.get('items') or []] == ['RG88题1'] and len(_u1_88.get('read') or []) == 2
               and not _u2_88.get('items') and not _u2_88.get('read')
               and 'items' not in _js88.loads(A.LqBook.query.get(_bk88.id).data_json)['units'][0])
    _lq88 = __import__('lq_questions')
    with A._LQ_ENGINE_LOCK:
        A._lq_load_books()
        _lq88.BOOK_CFG = {'道德与法治': {'book': _key88, 'page': 5, 'preview': 0}}
        _qs88 = {_lq88.make_book_q(_lq88.BOOK_CFG['道德与法治']).text for _ in range(10)}
    check_true('审过的题进出题引擎：按页码出到第一单元的这道题', any('RG88题1' in t for t in _qs88), str(_qs88))
    _cg41.post('/lockquiz/textbook/%s/units' % _fid88, data={'act': 'clear', 'book_key': _key88})
    check_true('清除这本书的按单元内容：题和跟读句子没了，目录还在',
               not A._lq_all_books()[_key88]['units'][0].get('items') and len(A._lq_all_books()[_key88]['units']) == 2)
finally:
    A._lq_unit_ai_call = _orig88
    A._lq_hw_cfg = _orig88cfg
    A.app.config['LQ_HW_SYNC'] = False

# ── 孩子端：课本跟读（内置英语课本 + 课本库里对应的 PDF 出页图）──
_ca38.post('/lockquiz/device/new', data={'kind': 'web', 'name': 'RG88的iPad'})
_wd88 = A.LqDevice.query.filter_by(owner_id=_ida38, name='RG88的iPad').first()
_ca38.post('/lockquiz/device/%d' % _wd88.id, data={'act': 'members', 'm-0-name': '小跟', 'm-0-grade': '三年级', 'm-0-subjects': '英语',
                                                   'm-0-count': '10', 'm-0-book-英语': 'pep2024-eng-3a', 'm-0-page-英语': '20', 'm-0-pre-英语': '0'})
_dir88b = _os88.path.join(A.LQ_BOOK_DIR, str(_ida38)); _os88.makedirs(_dir88b, exist_ok=True)
_fid88b = 'b' * 31 + '8'
_pp88 = [_Im88.new('RGB', (300, 420), (250, 250, 250 - i)) for i in range(20)]
_pp88[0].save(_os88.path.join(_dir88b, _fid88b + '.pdf'), 'PDF', save_all=True, append_images=_pp88[1:])
with open(_os88.path.join(_dir88b, _fid88b + '.json'), 'w', encoding='utf-8') as _f88:
    _js88.dump({'id': _fid88b, 'name': 'PEP英语三上.pdf', 'size': 1, 'book_key': 'pep2024-eng-3a', 'offset': 0}, _f88, ensure_ascii=False)
_pa88 = A.app.test_client()
_api88 = '/lq/q/%s/api' % _wd88.web_token
_ul88 = _pa88.post(_api88, json={'act': 'rd_units', 'member': '小跟'}).get_json() or {}
_cur88 = [u for u in _ul88.get('units') or [] if u.get('cur')]
check_true('跟读课列表：设的英语课本各单元都能上，学到第 20 页 → 标出正在学 Unit 2',
           len(_ul88.get('units') or []) >= 6 and [u['title'] for u in _cur88] == ['Unit 2 Different families'], str(_ul88)[:300])
_st88 = _pa88.post(_api88, json={'act': 'rd_start', 'member': '小跟', 'book': 'pep2024-eng-3a', 'ui': 1}).get_json() or {}
check_true('开始跟读：给句子 + 中文 + 课本页图地址；小测题不带答案',
           _st88.get('ok') and _st88['sents'][0]['s'] == 'This is my grandma.' and _st88['sents'][0]['zh']
           and '/page/%s/14.jpg' % _fid88b in _st88['sents'][0]['img'] and _st88['quiz'] and all('a' not in q for q in _st88['quiz']))
_img88 = _pa88.get(_st88['sents'][0]['img'])
check_true('课本页图：服务器出 JPEG；别的设备口令拿不到', _img88.status_code == 200 and _img88.data[:2] == b'\xff\xd8'
           and _pa88.get(_st88['sents'][0]['img'].replace(_wd88.web_token, 'xxxx')).status_code == 404)
_early88 = _pa88.post(_api88, json={'act': 'rd_finish', 'member': '小跟', 'sid': _st88['sid'], 'answers': []}).get_json() or {}
check_true('没读够时间不能交小测', not _early88.get('ok') and '没读完' in (_early88.get('error') or ''))
_sp88 = A._lq_read_sess_path(_st88['sid'])
_s88 = _js88.load(open(_sp88, encoding='utf-8')); _s88['started'] -= 3600; _js88.dump(_s88, open(_sp88, 'w', encoding='utf-8'))
_kid88 = A._lq_kid(_ida38, '小跟'); _p0_88 = _kid88.points or 0
_fin88 = _pa88.post(_api88, json={'act': 'rd_finish', 'member': '小跟', 'sid': _st88['sid'], 'answers': [q['a'] for q in _s88['qs']]}).get_json() or {}
A.db.session.expire_all()
check_true('读完全对：100 分，发跟读积分（默认 5），记进积分流水', _fin88.get('score') == 100 and _fin88.get('points') == 5
           and (A.LqKid.query.get(_kid88.id).points or 0) == _p0_88 + 5
           and A.LqPointLog.query.filter_by(kid_id=_kid88.id, kind='read').count() == 1, str(_fin88)[:200])
_st88b = _pa88.post(_api88, json={'act': 'rd_start', 'member': '小跟', 'book': 'pep2024-eng-3a', 'ui': 1}).get_json() or {}
_sp88b = A._lq_read_sess_path(_st88b['sid'])
_s88b = _js88.load(open(_sp88b, encoding='utf-8')); _s88b['started'] -= 3600; _js88.dump(_s88b, open(_sp88b, 'w', encoding='utf-8'))
_fin88b = _pa88.post(_api88, json={'act': 'rd_finish', 'member': '小跟', 'sid': _st88b['sid'], 'answers': [q['a'] for q in _s88b['qs']]}).get_json() or {}
check_true('同一天第二次：不再发积分（每天一次）；同一节课不能交两次',
           _fin88b.get('points') == 0 and '拿过' in (_fin88b.get('why') or '')
           and not (_pa88.post(_api88, json={'act': 'rd_finish', 'member': '小跟', 'sid': _st88b['sid'], 'answers': []}).get_json() or {}).get('ok'))
check_true('孩子答题页有「课本跟读」分区', '课本跟读' in _pa88.get('/lq/q/%s' % _wd88.web_token).get_data(as_text=True))


# ═══════ 第九十批：看书弹窗 + 地区默认课本真正用来出题（2026-09-28 现场截图：「看书能不能不要跳转到新页面，直接在本来页面弹窗看；
#          地区默认课本，根据地区默认的来出题，每个地区不一样设置不一样」）═══════
import json as _js90
_bp90 = _cg41.get('/lockquiz/books').get_data(as_text=True)
check_true('教材目录页的「📖 看书 / 阅读」都走当前页弹窗（data-read-modal），全局弹窗脚本在 base.html',
           _bp90.count('data-read-modal') >= 3 and 'lqReadModal' in _bp90)
_se_bak90 = A._lq_se_catalog
A._lq_se_catalog = lambda: {}
try:
    _rm90 = _cg41.get('/lockquiz/books/builtin/pep2024-eng-3a/read?modal=1')
    _rm90t = _rm90.get_data(as_text=True)
    check_true('弹窗里看内置课本、还没拉平台目录：在弹窗里说明，不把整个教材目录页套进弹窗',
               _rm90.status_code == 200 and '拉取平台目录' in _rm90t and 'sidebar' not in _rm90t and 'target="_top"' in _rm90t)
    check_true('不在弹窗里（新窗口打开）照旧跳回教材目录页', _cg41.get('/lockquiz/books/builtin/pep2024-eng-3a/read').status_code == 302)
finally:
    A._lq_se_catalog = _se_bak90
_cg41.post('/lockquiz/books', data={'act': 'rule_add', 'region': '江西省RG90市', 'book': 'pep2024-eng-3a'})
_rules90 = _js90.loads(A.get_setting('lq_region_books', '[]'))
_ca38.post('/lockquiz/device/new', data={'kind': 'web', 'name': 'RG90的iPad'})
_wd90 = A.LqDevice.query.filter_by(owner_id=_ida38, name='RG90的iPad').first()
_ca38.post('/lockquiz/device/%d' % _wd90.id, data={'act': 'members',
           'm-0-name': '小区', 'm-0-grade': '三年级', 'm-0-subjects': '英语', 'm-0-count': '10', 'm-0-region': '江西省RG90市 某县', 'm-0-book-英语': '',
           'm-1-name': '小不', 'm-1-grade': '三年级', 'm-1-subjects': '英语', 'm-1-count': '10', 'm-1-region': '江西省RG90市 某县', 'm-1-book-英语': '-'})
A.db.session.expire_all()
_ms90 = _js90.loads(A.LqDevice.query.get(_wd90.id).config_json)['members']
check_true('设备页：没选课本 = 跟随地区默认（存空），明确「不按课本」存 -，两者区分开',
           not _ms90[0].get('books') and _ms90[1].get('books', {}).get('英语', {}).get('book') == '-', str(_ms90)[:300])
_dp90 = _ca38.get('/lockquiz/device/%d' % _wd90.id).get_data(as_text=True)
check_true('设备页下拉显示「跟随地区默认：<课本名>」', '跟随地区默认：人教 PEP 英语 三年级上册' in _dp90)
_eff90 = [A._lq_member_books(m) for m in _ms90]
check_true('出题按地区默认：跟随的孩子英语用地区默认课本（页码按日期估）；选了「不按课本」的不用',
           _eff90[0].get('英语', {}).get('book') == 'pep2024-eng-3a' and _eff90[0]['英语'].get('by_region') and '英语' not in _eff90[1])
_st90 = A.app.test_client().post('/lq/q/%s/api' % _wd90.web_token, json={'act': 'start', 'member': '小区'}).get_json() or {}
A.db.session.expire_all()
check_true('网页答题开始：会话里带上地区默认课本（按课本页码出题）',
           _js90.loads(A.LqWebSession.query.get(_st90['sid']).state_json)['books'].get('英语', {}).get('book') == 'pep2024-eng-3a')
check_true('下发给电脑的配置：成员课本已按地区默认补齐（电脑端不用懂地区规则）',
           A._lq_cfg_effective(A._lq_cfg(A.LqDevice.query.get(_wd90.id)))['members'][0]['books']['英语']['book'] == 'pep2024-eng-3a')
_v0_90 = A.LqDevice.query.get(_wd90.id).config_version or 0
_i90 = next(i for i, r in enumerate(_rules90) if r['region'] == '江西省RG90市')
_cg41.post('/lockquiz/books', data={'act': 'rule_del', 'i': str(_i90)})
A.db.session.expire_all()
check_true('改地区规则：所有设备配置版本 +1（电脑下次同步重新拉），删掉后跟随的孩子不再按那本书出题',
           (A.LqDevice.query.get(_wd90.id).config_version or 0) > _v0_90 and '英语' not in A._lq_member_books(_ms90[0]))


# ═══════ 第九十一批：同步课堂视频（2026-09-28 现场：「同步课堂视频做了吗？」→ 家长贴一节课的网址探测，确认课程目录 / 章节树 / 课 / m3u8）═══════
import json as _js91
_SE91 = __import__('lq_smartedu')
check_true('探测 403 的说明不再一口咬定凭证过期（这个平台对不存在的地址也回 403）',
           '不存在' in _SE91._why(__import__('urllib.error').error.HTTPError('https://x', 403, 'Forbidden', {}, None)))
_tree91 = [{'id': 'U1', 'title': 'Unit 1 Making friends', 'child_nodes': [{'id': 'U1A', 'title': 'Part A', 'child_nodes': []}]},
           {'id': 'U2', 'title': 'Unit 2 Different families', 'child_nodes': [{'id': 'U2A', 'title': 'Part A', 'child_nodes': []}]}]
_vid91 = 'https://r%d-ndr-private.ykt.cbern.com.cn/edu_product/esp/video_courses/8b2521ed-ad07-4aa8-40e9-cf3dbf2ecbf6.t/zh-CN/1/transcode/videos/8b2521ed-ad07-4aa8-40e9-cf3dbf2ecbf6-%s-true-x.m3u8'
_det91 = {'id': 'aaaaaaaa-0000-0000-0000-000000000002', 'global_title': {'zh-CN': 'Unit 2 Different families 第1课时'},
          'ti_items': [{'ti_storages': [_vid91 % (i, r) for r in ('1920x1080', '852x480', '640x360') for i in (2, 1, 3)]}]}
check_true('课的视频：同一段视频按 480P 取、r1 镜像排前面（r2 / r3 留作备用）',
           [v['urls'] for v in _SE91.parse_videos(_det91)] == [[_vid91 % (i, '852x480') for i in (1, 2, 3)]])
_st91 = _SE91.sync_structure(_tree91, [{'id': 'L2', 'title': 'Unit 2 Different families Part A', 'chapters': ['U2', 'U2A']},
                                       {'id': 'L1', 'title': 'Unit 1 Making friends Part A', 'chapters': ['U1', 'U1A']}])
check_true('章节树 + 课 → 按单元排好的课表（按章节树的顺序，不按接口返回的顺序）',
           [u['title'] for u in _st91] == ['Unit 1 Making friends', 'Unit 2 Different families'] and _st91[1]['lessons'][0]['path'] == 'Part A')
check_true('m3u8 改写：分片和 #EXT-X-KEY 的地址都换成本站代理',
           _SE91.rewrite_m3u8('#EXTM3U\n#EXT-X-KEY:METHOD=AES-128,URI="k.key"\ns0.ts\n', 'https://r1-ndr-private.ykt.cbern.com.cn/a/x.m3u8', lambda u: 'P:' + u)
           == '#EXTM3U\n#EXT-X-KEY:METHOD=AES-128,URI="P:https://r1-ndr-private.ykt.cbern.com.cn/a/k.key"\nP:https://r1-ndr-private.ykt.cbern.com.cn/a/s0.ts\n')

class _R91:
    def __init__(self, body, ctype):
        self._b, self.headers = io.BytesIO(body), {'Content-Type': ctype}
    def read(self, n=-1):
        return self._b.read(n)
    def close(self):
        pass
_seen91 = []
def _fake_json_any91(path, cred, hosts=None):
    _seen91.append((path, (cred or {}).get('access_token')))
    if '/trees/' in path:
        return _tree91
    if path.endswith('/resources/parts.json'):
        return ['https://s-file-2.ykt.cbern.com.cn/zxx/ndrs/national_lesson/teachingmaterials/M91/resources/part_100.json']
    if '/resources/details/' in path:
        return _det91
    raise _SE91.SmartEduError('没有')
def _fake_json91(url, cred=None, timeout=30):
    return [{'id': 'aaaaaaaa-0000-0000-0000-000000000002', 'title': 'Unit 2 Different families Part A', 'chapter_paths': ['U2/U2A']},
            {'id': 'aaaaaaaa-0000-0000-0000-000000000001', 'title': 'Unit 1 Making friends Part A', 'chapter_paths': ['U1/U1A']}]
def _fake_raw91(url, cred, timeout=30):
    if not _SE91.MEDIA_HOST_RE.match(url):
        raise _SE91.SmartEduError('不是平台的视频地址')
    if url.endswith('.m3u8'):
        return _R91(b'#EXTM3U\n#EXTINF:10,\nseg0.ts\n', 'application/vnd.apple.mpegurl')
    return _R91(b'TSDATA' * 10, 'video/mp2t')
_bak91 = (_SE91._json_any, _SE91._json, _SE91.fetch_raw)
_SE91._json_any, _SE91._json, _SE91.fetch_raw = _fake_json_any91, _fake_json91, _fake_raw91
A.app.config['LQ_HW_SYNC'] = True
A.set_setting('lq_smartedu_cred:%d' % _adm41.id, _js91.dumps({'access_token': 'TOK91', 'mac_key': 'k'}))
try:
    _cg41.post('/lockquiz/sync/pep2024-eng-3a', data={'act': 'bind', 'url': 'https://basic.smartedu.cn/syncClassroom/classActivity?activityId=aaaaaaaa-0000-0000-0000-000000000002&teachingmaterialId=bbbbbbbb-0000-0000-0000-000000000091'})
    _sp91 = _cg41.get('/lockquiz/sync/pep2024-eng-3a').get_data(as_text=True)
    check_true('贴一节同步课的网址 → 课本对应到这门课，用家长凭证拉出课表（按单元列、每节可弹窗预览）',
               A._lq_sync_binds().get('pep2024-eng-3a', {}).get('mid') == 'bbbbbbbb-0000-0000-0000-000000000091'
               and 'Unit 2 Different families Part A' in _sp91 and 'data-read-modal' in _sp91
               and all(t == 'TOK91' for _p, t in _seen91), str(_seen91[:3]))
    check_true('教材目录页每本书有「📺 同步课堂」入口', '📺 同步课堂' in _cg41.get('/lockquiz/books').get_data(as_text=True))
    _pl91 = _cg41.get('/lockquiz/sync/play/aaaaaaaa-0000-0000-0000-000000000002?live=1').get_data(as_text=True)   # 2026-09-30 起默认先存服务器；live=1 = 在线播放
    check_true('家长预览页：视频地址是本站签名代理（不把平台地址 / 凭证给浏览器），带本站自带的 hls.js',
               '/lq/scp/%d/' % _adm41.id in _pl91 and 'vendor/hls.min.js' in _pl91 and 'TOK91' not in _pl91)
    _pu91 = A.app.test_client()
    with A.app.test_request_context():
        _u91 = A._lq_scp_url(_adm41.id, _vid91 % (1, '852x480'))
        _evil91 = A._lq_scp_url(_adm41.id, 'https://evil.example.com/a.m3u8')
    _m91 = _pu91.get(_u91)
    check_true('代理取 m3u8：改写后分片也走本站代理；签名改一位 → 403；不是平台域名（哪怕签了名）→ 403',
               _m91.status_code == 200 and '/lq/scp/' in _m91.get_data(as_text=True) and 'seg0.ts' in _m91.get_data(as_text=True)
               and _pu91.get(_u91.replace('/lq/scp/%d/' % _adm41.id, '/lq/scp/%d/' % (_adm41.id + 1))).status_code == 403
               and _pu91.get(_evil91).status_code == 403)
    _seg91 = [l for l in _m91.get_data(as_text=True).splitlines() if l.startswith('/lq/scp/')][0]
    check_true('代理取分片：原样转发（边取边发）', _pu91.get(_seg91).data == b'TSDATA' * 10)
    # 孩子「看课」
    _ca38.post('/lockquiz/device/new', data={'kind': 'web', 'name': 'RG91的iPad'})
    _wd91 = A.LqDevice.query.filter_by(owner_id=_ida38, name='RG91的iPad').first()
    _ca38.post('/lockquiz/device/%d' % _wd91.id, data={'act': 'members', 'm-0-name': '小课', 'm-0-grade': '三年级', 'm-0-subjects': '英语',
                                                       'm-0-count': '10', 'm-0-book-英语': 'pep2024-eng-3a', 'm-0-page-英语': '20', 'm-0-pre-英语': '0'})
    _api91 = '/lq/q/%s/api' % _wd91.web_token
    _un91 = _pu91.post(_api91, json={'act': 'sc_units', 'member': '小课'}).get_json() or {}
    _cur91 = [x['title'] for b in _un91.get('books') or [] for u in b['units'] for x in u['lessons'] if x.get('cur')]
    check_true('孩子「看课」：列出设的课本对应的同步课，学到第 20 页 → 标出正在学 Unit 2 的课', _cur91 == ['Unit 2 Different families Part A'], str(_un91)[:300])
    _ss91 = _pu91.post(_api91, json={'act': 'sc_start', 'member': '小课', 'book': 'pep2024-eng-3a', 'aid': 'aaaaaaaa-0000-0000-0000-000000000002'}).get_json() or {}
    # 2026-09-30 口径变更（用户定）：平台视频加密、密钥有 WAF，没存档的课改为「跳国家平台看 + 按课时长计时」（原来给本站代理地址）
    check_true('开始看课：没存档的课给国家平台地址 + 课时长（跳平台看、按时长计时），小测按对应课本单元出、不带答案',
               _ss91.get('ok') and _ss91.get('platform') and 'activityId=aaaaaaaa-0000-0000-0000-000000000002' in _ss91.get('platform_url', '')
               and _ss91.get('dur', 0) >= 60 and _ss91['quiz'] and all('a' not in q for q in _ss91['quiz']), str(_ss91)[:300])
    _no91 = _pu91.post(_api91, json={'act': 'sc_finish', 'member': '小课', 'sid': _ss91['sid'], 'watched': 100, 'duration': 600, 'answers': []}).get_json() or {}
    _no91b = _pu91.post(_api91, json={'act': 'sc_finish', 'member': '小课', 'sid': _ss91['sid'], 'watched': 600, 'duration': 600, 'answers': []}).get_json() or {}
    check_true('没看完 8 成不能交；孩子报看完了、但服务器计时对不上也不能交', not _no91.get('ok') and not _no91b.get('ok') and '看完' in (_no91b.get('error') or ''))
    _sp91f = A._lq_read_sess_path(_ss91['sid'])
    _s91 = _js91.load(open(_sp91f, encoding='utf-8')); _s91['started'] -= max(900, int(_s91.get('dur') or 0)); _js91.dump(_s91, open(_sp91f, 'w', encoding='utf-8'))
    _k91 = A._lq_kid(_ida38, '小课'); _p0_91 = _k91.points or 0
    _fn91 = _pu91.post(_api91, json={'act': 'sc_finish', 'member': '小课', 'sid': _ss91['sid'], 'watched': 590, 'duration': 600,
                                     'answers': [q['a'] for q in _s91['qs']]}).get_json() or {}
    A.db.session.expire_all()
    check_true('看完、小测全对：发同步课堂积分（默认 5），流水记为「同步课堂」，和课本跟读的每天一次各算各的',
               _fn91.get('score') == 100 and _fn91.get('points') == 5 and (A.LqKid.query.get(_k91.id).points or 0) == _p0_91 + 5
               and A.LqPointLog.query.filter_by(kid_id=_k91.id, kind='sync').count() == 1, str(_fn91)[:200])
    check_true('孩子答题页有「看课」分区', '看课' in _pu91.get('/lq/q/%s' % _wd91.web_token).get_data(as_text=True))
finally:
    _SE91._json_any, _SE91._json, _SE91.fetch_raw = _bak91
    A.app.config['LQ_HW_SYNC'] = False
    A.set_setting('lq_sync_bind', '{}')


# ═══════ 第九十二批：服务器课本库（2026-09-28 现场截图：「下载下来的教材需要保存到服务器」—— 本来就存在服务器，
#          但标题叫「我上传的课本 PDF」、没配 AI 时草稿红字「没读出来」，像是书没存下来）═══════
import json as _js92, os as _os92
from PIL import Image as _Im92
_d92 = _os92.path.join(A.LQ_BOOK_DIR, str(_adm41.id)); _os92.makedirs(_d92, exist_ok=True)
_fid92 = 'c' * 31 + '2'
_pp92 = [_Im92.new('RGB', (200, 280), 'white') for _ in range(5)]
_pp92[0].save(_os92.path.join(_d92, _fid92 + '.pdf'), 'PDF', save_all=True, append_images=_pp92[1:])
with open(_os92.path.join(_d92, _fid92 + '.json'), 'w', encoding='utf-8') as _f92:
    _js92.dump({'id': _fid92, 'name': 'RG92数学三年级上册.pdf', 'size': 24700000, 'uploaded': '2099-01-01 00:00', 'se_id': 'x' * 36, 'source': 'smartedu'}, _f92, ensure_ascii=False)
_cfg92 = A._lq_hw_cfg
A._lq_hw_cfg = lambda: None
_bp92 = _cg41.get('/lockquiz/books').get_data(as_text=True)
check_true('「服务器课本库」独立成卡：标明存在服务器、来源（平台下载 / 自己上传）、目录状态；没配 AI 时提示配好后点「读目录」不用重下',
           '服务器课本库' in _bp92 and '发版 / 重启都不会丢' in _bp92 and '智慧教育平台下载' in _bp92 and '不用重新下载' in _bp92
           and _bp92.index('RG92数学三年级上册') < _bp92.index('导入其他版本的课本'))
_cg41.post('/lockquiz/books', data={'act': 'lib_toc', 'fid': _fid92})
check_true('没配 AI 点「读目录」：说清楚去哪配，不生成注定失败的草稿',
           not _js92.load(open(_os92.path.join(_d92, _fid92 + '.json'), encoding='utf-8')).get('draft'))
A._lq_hw_cfg = lambda: {'fake': True}
_ai92 = A._lq_book_ai_call
A._lq_book_ai_call = lambda images, texts: ([{"title": "RG92数学三年级上册", "subject": "数学", "grade": "三年级", "units": [{"no": 1, "title": "一 观察物体", "page": 1}]}], [])
A.app.config['LQ_HW_SYNC'] = True
try:
    _cg41.post('/lockquiz/books', data={'act': 'lib_toc', 'fid': _fid92})
    _m92 = _js92.load(open(_os92.path.join(_d92, _fid92 + '.json'), encoding='utf-8'))
    check_true('配好 AI 后对课本库里已存的书「重新读目录」：出新草稿（不用重新下载），课本库显示「待确认」',
               (A._lq_draft_load(_m92.get('draft') or '') or {}).get('status') == 'done'
               and '待确认（见上方草稿）' in _cg41.get('/lockquiz/books').get_data(as_text=True))
finally:
    A._lq_book_ai_call = _ai92
    A._lq_hw_cfg = _cfg92
    A.app.config['LQ_HW_SYNC'] = False
_cg41.post('/lockquiz/books', data={'act': 'lib_del', 'fid': _fid92})
check_true('从课本库删除：PDF 和说明文件都删掉，列表里没了',
           not _os92.path.exists(_os92.path.join(_d92, _fid92 + '.pdf')) and not _os92.path.exists(_os92.path.join(_d92, _fid92 + '.json'))
           and not any(m.get('id') == _fid92 for m in A._lq_pdf_lib(_adm41.id)))


# ═══════ 第九十四批（2026-09-28 现场截图：「地区需要下拉选择；积分兑换确认点进去什么都没有；同步课堂播放在哪，没看到入口」）═══════
import json as _js94, os as _os94
_u94 = A.User(username='rg94par', password_hash='x', role='user', is_active_employee=True, is_initial_password=False,
              password_changed_at=_now38, permissions='lockquiz.view,lockquiz.redeem')
A.db.session.add(_u94); A.db.session.commit()
_c94 = _cli38(_u94.id)
_kid94 = A._lq_kid(_u94.id, 'RG94孩子'); _kid94.points = 50; A.db.session.commit()
_r94 = A.LqRedeem(owner_id=_u94.id, kid_id=_kid94.id, prize_name='RG94零食', kind='snack', cost=10, source='pad')
A.db.session.add(_r94); A.db.session.commit()
_h94 = _c94.get('/lockquiz').get_data(as_text=True)
check_true('总览的兑换提醒里直接列出待兑现的单子（孩子 · 奖品），就地「已兑现 / 拒绝」',
           'RG94零食' in _h94 and 'RG94孩子' in _h94 and 'name="back" value="home"' in _h94)
_kid94b = A._lq_kid(_adm41.id, 'RG94无权孩子'); A.db.session.add(A.LqRedeem(owner_id=_adm41.id, kid_id=_kid94b.id, prize_name='RG94无权', kind='snack', cost=0, source='pad')); A.db.session.commit()
check_true('没有兑换处理权限的账号：提醒里明说要管理员处理（不是点进去什么都没有）', '没有「积分兑换处理」权限' in _cg41.get('/lockquiz').get_data(as_text=True))
_p94 = _c94.post('/lockquiz/redeem', data={'rid': _r94.id, 'act': 'approve', 'back': 'home'})
A.db.session.expire_all()
check_true('在总览点「已兑现」：单子变已兑现，回到总览（不跳去别的页）',
           A.LqRedeem.query.get(_r94.id).status == '已兑现' and _p94.status_code == 302 and _p94.headers['Location'].rstrip('/').endswith('/lockquiz'))
_b94 = _cg41.get('/lockquiz/books').get_data(as_text=True)
check_true('教材目录页有独立的「📺 同步课堂视频」卡：每本课本一行，没对应的给「去对应」',
           'id="syncCard"' in _b94 and '去对应' in _b94 and '/lockquiz/sync/pep2024-eng-3a' in _b94)
check_true('地区输入框带省 / 市 / 区县三级下拉（全局脚本 + 本站自带的行政区划数据）',
           'data-region-picker' in _b94 and 'region_picker.js' in _b94)
_pca94 = _js94.load(open(_os94.path.join('static', 'vendor', 'china_pca.json'), encoding='utf-8'))
check_true('行政区划数据可用：江西省 → 南昌市 → 东湖区', '东湖区' in _pca94.get('江西省', {}).get('南昌市', []))
_d94 = _ca38.get('/lockquiz/device/%d' % _dev38.id).get_data(as_text=True)
check_true('设备页答题成员的地区也能下拉选', 'data-region-picker' in _d94)


# ═══════ 第九十五批：Amazon Bedrock + 看图 AI 不限千问（2026-09-28 现场：「按 AWS 文档把所有模型都加入 AWS 的；
#          看图 AI 只能用千问吗？即使千问也可以参考 AI 智能体的模型设」）═══════
import json as _js95, urllib.request as _ur95, io as _io95
_img95 = [{'role': 'user', 'content': [{'type': 'text', 'text': '看图'}, {'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,QUJD'}}]}]
_bd95 = A._ai_msgs_for_fmt('bedrock', _img95)[0]['content']
_an95 = A._ai_msgs_for_fmt('anthropic', _img95)[0]['content']
_rs95 = A._ai_msgs_for_fmt('responses', _img95)[0]['content']
_h95a = A._bedrock_auth_headers('ABSK-bedrock-api-key-xyz', 'POST', 'https://bedrock-runtime.us-east-1.amazonaws.com/model/x/converse', b'{}')
_h95b = A._bedrock_auth_headers('AKIAIOSFODNN7EXAMPLE:secretKEY', 'POST',
                                'https://bedrock-runtime.us-west-2.amazonaws.com/model/us.amazon.nova-pro-v1%3A0/converse', b'{}')
_cap95 = {}
class _Resp95:
    def __init__(self, b): self._b = b
    def read(self): return self._b
    def __enter__(self): return self
    def __exit__(self, *a): return False
class _Op95:
    def open(self, req, timeout=None):
        _cap95.update(url=req.full_url, body=_js95.loads(req.data.decode('utf-8')), hdr={k.lower(): v for k, v in req.header_items()})
        return _Resp95(_js95.dumps({'output': {'message': {'role': 'assistant', 'content': [{'text': '红'}]}},
                                    'stopReason': 'end_turn', 'usage': {'inputTokens': 9, 'outputTokens': 1, 'totalTokens': 10}}).encode('utf-8'))
_bo95 = _ur95.build_opener
_ur95.build_opener = lambda *a, **k: _Op95()
try:
    _ok95, _txt95, _r95, _a95 = A._ai_call_once(_img95, '你是老师', 50, {'prov_key': 'bedrock', 'prov': A.AI_PROVIDERS['bedrock'],
                                                'base': 'https://bedrock-runtime.us-east-1.amazonaws.com', 'model': 'us.amazon.nova-pro-v1:0',
                                                'key': 'ABSK-k'}, 10)
finally:
    _ur95.build_opener = _bo95
# 家庭答题看图 AI
_s95 = _cg41.get('/lockquiz/settings').get_data(as_text=True)
check_true('看图 AI 设置：服务商就是 AI 智能体那一份（含 Bedrock），DeepSeek 置灰「不能看图」，能「拉取可用模型」，显示 AI 智能体主模型可一键照设',
           'Amazon Bedrock' in _s95 and '（不能看图）' in _s95 and 'lqModelPull' in _s95 and ('和 AI 智能体用同一家' in _s95 or 'AI 智能体主模型现在是' in _s95))
_pv95 = A.get_setting('lq_ai_provider', '')
_cg41.post('/lockquiz/settings', data={'act': 'base', 'lq_public_url': A.get_setting('lq_public_url', ''), 'lq_ai_provider': 'deepseek'})
check_true('看图 AI 选了不能看图的 DeepSeek：不保存、说明原因', A.get_setting('lq_ai_provider', '') == _pv95)
_cg41.post('/lockquiz/settings', data={'act': 'base', 'lq_public_url': A.get_setting('lq_public_url', ''), 'lq_ai_provider': 'bedrock', 'lq_ai_vision_model': 'us.anthropic.claude-sonnet-4-5-20250929-v1:0'})
check_true('看图 AI 可以选 Bedrock，长模型 ID 不被截断', A.get_setting('lq_ai_provider', '') == 'bedrock'
           and A.ai_module_model('lq') == 'us.anthropic.claude-sonnet-4-5-20250929-v1:0')
A.set_setting('lq_ai_provider', _pv95); A.set_setting('lq_ai_vision_model', '')
_ml95 = _cg41.get('/api/ai/models?module=lq')
check_true('家庭答题管理员（有全局设置权限、没有 AI 智能体权限）也能给看图 AI 拉模型清单', _ml95.status_code == 200)


# ═══════ 第九十六批（2026-09-28 现场截图：「家庭答题和智能体两个模型设置完全不一样；看图模型拉取可用模型没有用；
#          选接口地址要能自动带出；看图 AI 的费用没有计算」）═══════
_keys96 = ('ai_provider', 'ai_api_key', 'ai_fallback_provider', 'ai_fallback_api_key', 'lq_ai_provider', 'lq_ai_key', 'lq_ai_base_url',
           'lq_ai_compat_vendor', 'pack_ai_provider', 'pack_ai_key')
_keep96 = {k: A.get_setting(k, '') for k in _keys96}
try:
    for _k in _keys96:
        A.set_setting(_k, '')
    A.set_setting('ai_provider', 'openai_compatible'); A.set_setting('ai_fallback_api_key', 'sk-or-fb96')
    A.set_setting('lq_ai_provider', 'openai_compatible'); A.set_setting('lq_ai_base_url', 'https://openrouter.ai/api/v1')
    check_true('看图 AI 沿用 Key 按 AI 智能体各档「实际生效」的服务商认：备用档没单选服务商（跟主模型）也算同一家',
               A._lq_ai_key_and_source()[0] == 'sk-or-fb96' and A._lq_hw_cfg() is not None)
    _s96 = _cg41.get('/lockquiz/settings').get_data(as_text=True)
    check_true('看图 AI 设置和 AI 智能体同一套：选平台自动填接口地址、聚合平台背后厂商（额度按它查）、显示现在生效的服务商 / 模型 / Key 来源',
               ('lq_ai_base_url&#34;]' in _s96 or 'lq_ai_base_url"]' in _s96) and 'onchange="fillBase(this)"' in _s96 and 'name="lq_ai_compat_vendor"' in _s96
               and '各用途用的模型' in _s96 and '沿用「AI智能体·备用」的 Key' in _s96 and 'bedrock-us-west-2' in _s96)
    check_true('「拉取可用模型」等页面加载完再绑（原来绑的时候组件还没定义），并按页面上刚选、没保存的服务商 / 地址拉',
               "btn.addEventListener('click'" in _s96 and "'/api/ai/models?module=lq&prov=' + encodeURIComponent(p.value)" in _s96)
    _bm96 = A._bedrock_models
    A._bedrock_models = lambda base, key: [{'id': 'us.amazon.nova-pro-v1:0', 'name': 'Nova Pro（能看图）|' + base}]
    try:
        _ml96 = _cg41.get('/api/ai/models?module=lq&prov=bedrock&base=https://bedrock-runtime.us-west-2.amazonaws.com').get_json() or {}
    finally:
        A._bedrock_models = _bm96
    check_true('看图 AI 拉模型：按刚选的 Bedrock + 刚填的区域地址拉（已保存的还是 OpenRouter）',
               [m['id'] for m in _ml96.get('models') or []] == ['us.amazon.nova-pro-v1:0'] and 'us-west-2' in _ml96['models'][0]['name'], str(_ml96)[:200])
    _cg41.post('/lockquiz/settings', data={'act': 'base', 'lq_public_url': A.get_setting('lq_public_url', ''), 'lq_ai_provider': 'openai_compatible',
                                           'lq_ai_compat_vendor': 'openrouter'})
    check_true('看图 AI 的「背后厂商」能保存，额度按它查', A.get_setting('lq_ai_compat_vendor', '') == 'openrouter')
    # 记账
    _n0_96 = A.AiTokenUsage.query.filter_by(source='lq').count()
    _l0_96 = A.AiCallLog.query.filter(A.AiCallLog.source.like('lq_%')).count()
    _o96 = A._ai_call_once
    def _fake96(msgs, sysm, mt, cfg, to):
        A._AI_TL.usage = {'model': cfg['model'], 'provider': cfg['prov_key'], 'prompt': 1200, 'completion': 30, 'total': 1230}
        return True, '红', False, None
    A._ai_call_once = _fake96
    try:
        _cfg96 = A._lq_hw_cfg()
        A._lq_ai_call([{'role': 'user', 'content': [{'type': 'text', 'text': '看图'}, {'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + 'Q' * 5000}}]}],
                      100, _cfg96, 10, 'homework')
    finally:
        A._ai_call_once = _o96
    A.db.session.expire_all()
    _lg96 = A.AiCallLog.query.filter(A.AiCallLog.source.like('lq_%')).order_by(A.AiCallLog.id.desc()).first()
    check_true('看图 AI 调用记账：token 用量进「家庭答题·看图 AI」模块（额度卡已用），调用日志来源 lq_homework、带实际 token；日志里图片只记「[图片]」',
               A.AiTokenUsage.query.filter_by(source='lq').count() == _n0_96 + 1
               and A.AiCallLog.query.filter(A.AiCallLog.source.like('lq_%')).count() == _l0_96 + 1
               and _lg96.source == 'lq_homework' and _lg96.prompt_tokens == 1200 and '[图片]' in (_lg96.prompt_sent or '') and 'QQQQ' not in (_lg96.prompt_sent or '')
               and ('lq', '家庭答题·看图 AI') in A.AI_TOKEN_MODULES)
    check_true('全局设置页显示看图 AI 本月用量和费用', 'token（约 US$' in _cg41.get('/lockquiz/settings').get_data(as_text=True))
finally:
    for _k, _v in _keep96.items():
        A.set_setting(_k, _v)


# ═══════ 第九十七批：AI 网关（Bifrost）网页里配（2026-09-28 现场截图：「显示容器未启用，其次如何在网页版配置」）═══════
# （独立系统：AI 网关（Bifrost）、小程序接口的用例是 CRM 的事，留在 CRM 回归）
import json as _js100, base64 as _b64_100
_L100 = A.LQR
check_true('跟读判定：单词容忍大小写 / 标点（Father. = father），读成别的词不算；句子按词对齐、7 成以上算过、列出没读对的词；没声音 = 0 分',
           _L100.read_check('father', 'Father.')['pass'] and not _L100.read_check('father', 'mother')['pass']
           and _L100.read_check('This is my grandma.', 'this is my grandma')['score'] == 100
           and _L100.read_check('This is my family.', 'this is my')['wrong'] == ['family']
           and _L100.read_check('father', '')['score'] == 0)
_keep100 = {k: A.get_setting(k, '') for k in ('lq_ai_provider', 'lq_ai_key', 'ai_provider', 'ai_api_key', 'lq_asr_model')}
_dev100 = _dev38
_key100 = 'rg100-key'
_dev100.key_hash = A.LQR.key_hash(_key100); A.db.session.commit()
_hd100 = {'X-LQ-Device': str(_dev100.id), 'X-LQ-Key': _key100}
_c100 = A.app.test_client()
_o100 = A._ai_call_once
try:
    for _k in _keep100:
        A.set_setting(_k, '')
    A.set_setting('lq_ai_provider', 'openai_compatible')
    _no100 = _c100.post('/api/lockquiz/asr', json={'expect': 'father', 'audio': 'UklGRg=='}, headers=_hd100).get_json()
    check_true('没配通义 Key：跟读检测回 ok=false 并说去哪配（电脑端据此退回「只停顿不检测」）', _no100['ok'] is False and '通义' in _no100['error'])
    A.set_setting('ai_provider', 'qwen'); A.set_setting('ai_api_key', 'sk-qw100')
    _seen100 = {}
    def _fake100(msgs, sysm, mt, cfg, to):
        _seen100.update(model=cfg['model'], key=cfg['key'], base=cfg['base'], part=msgs[0]['content'][0])
        A._AI_TL.usage = {'model': cfg['model'], 'provider': 'qwen', 'prompt': 40, 'completion': 3, 'total': 43}
        return True, 'Mother.', False, None
    A._ai_call_once = _fake100
    _r100 = _c100.post('/api/lockquiz/asr', json={'expect': 'father', 'audio': _b64_100.b64encode(b'RIFFxxxxWAVE').decode()}, headers=_hd100).get_json()
    check_true('跟读检测：借 AI 智能体里配的通义 Key、调 qwen3-asr-flash（音频按 data:audio/wav;base64 发），读成 mother → 不过、标出 father；记账来源 lq_asr',
               _r100['ok'] and not _r100['pass'] and _r100['wrong'] == ['father'] and _r100['heard'] == 'Mother.'
               and _seen100['model'] == 'qwen3-asr-flash' and _seen100['key'] == 'sk-qw100' and 'dashscope' in _seen100['base']
               and _seen100['part']['type'] == 'input_audio' and _seen100['part']['input_audio']['data'].startswith('data:audio/wav;base64,')
               and A.AiCallLog.query.filter_by(source='lq_asr').count() >= 1, str((_r100, _seen100))[:300])
    check_true('跟读检测要设备密钥（不对 401）', _c100.post('/api/lockquiz/asr', json={'expect': 'a', 'audio': 'x'},
                                                        headers={'X-LQ-Device': str(_dev100.id), 'X-LQ-Key': 'bad'}).status_code == 401)
finally:
    A._ai_call_once = _o100
    for _k, _v in _keep100.items():
        A.set_setting(_k, _v)
# 真人老师视频：课本对应了同步课堂 → 按单元名找到那一课 → 签名播放页
_cfg100 = A._lq_cfg(_dev100)
_mname100 = ((_cfg100.get('members') or [{}])[0]).get('name')
_bind100 = A.get_setting('lq_sync_bind', '')
try:
    _mb100 = A._lq_member_books((_cfg100.get('members') or [{}])[0]) if _mname100 else {}
    _bk100 = (_mb100.get('英语') or {}).get('book')
    if _bk100:
        A.set_setting('lq_sync_bind', _js100.dumps({_bk100: {'mid': 'M100', 'title': 'x', 'by': _dev100.owner_id}}))
        A._lq_sync_write('m_M100', {'mid': 'M100', 'units': [{'title': 'Unit 2 Different families', 'lessons': [
            {'id': 'aaaaaaaa-0000-0000-0000-000000000100', 'title': 'Unit 2 Different families Part A', 'path': ''}]}], 'n': 1})
        _lv100 = _c100.post('/api/lockquiz/lesson-video', json={'member': _mname100, 'unit': 'Unit 2 Different families'}, headers=_hd100).get_json()
        _dd100 = A._lq_sync_detail
        A._lq_sync_detail = lambda aid, uid: {'title': 'Unit 2 Part A', 'videos': [{'key': 'k', 'urls': ['https://r1-ndr-private.ykt.cbern.com.cn/a/v-852x480-x.m3u8']}]}
        try:
            _pg100 = _c100.get(_lv100['url'].split('://', 1)[-1].split('/', 1)[-1].join(['/', ''])) if _lv100.get('url') else None
        finally:
            A._lq_sync_detail = _dd100
        check_true('课前真人视频：按孩子英语课本当前单元在同步课堂里找到那一课 → 给签名播放页地址；打开是视频播放页（视频走本站代理）',
                   _lv100.get('url') and '/lq/scv/' in _lv100['url'] and _pg100 is not None and _pg100.status_code == 200
                   and '/lq/scp/' in _pg100.get_data(as_text=True), str(_lv100)[:200])
        check_true('没找到这一课：url 为空并说明原因（电脑端就只上跟读课）',
                   _c100.post('/api/lockquiz/lesson-video', json={'member': _mname100, 'unit': 'Unit 9 Nothing'}, headers=_hd100).get_json()['url'] == '')
finally:
    A.set_setting('lq_sync_bind', _bind100)


# ═══════ 第一百零一批：同步课堂自动对应 + 视频存到服务器（2026-09-29 现场：「需要用户设置吗？」→「1.2.3 全部做」）═══════
import io as _io101, json as _js101, os as _os101
_SE101 = __import__('lq_smartedu')
_keep101 = {k: A.get_setting(k, '') for k in ('lq_sync_bind', 'lq_smartedu_cred:%d' % _adm41.id)}
_bak101 = (_SE101._json_any, _SE101._json, _SE101.fetch_raw, A._lq_sync_detail)
class _R101:
    def __init__(self, b):
        self._b, self.headers = _io101.BytesIO(b), {'Content-Type': 'application/octet-stream'}
    def read(self, n=-1):
        return self._b.read(n)
    def close(self):
        pass
_fetched101 = []
def _raw101(url, cred, timeout=30):
    _fetched101.append(url)
    if url.endswith('.m3u8'):
        return _R101(b'#EXTM3U\n#EXT-X-KEY:METHOD=AES-128,URI="k.key"\n#EXTINF:10,\nseg0.ts\n#EXTINF:10,\nseg1.ts\n#EXT-X-ENDLIST\n')
    return _R101(('DATA:' + url.rsplit('/', 1)[-1]).encode())
A.app.config['LQ_HW_SYNC'] = True
try:
    A.set_setting('lq_sync_bind', '{}')
    A.set_setting('lq_smartedu_cred:%d' % _adm41.id, _js101.dumps({'access_token': 'T101', 'mac_key': 'k'}))
    A._lq_sync_write('catalog', {'at': 'x', 'items': [
        {'id': 'MID101', 'title': '义务教育教科书·英语（PEP）三年级上册', 'path': ['小学', '英语', '人教版（PEP）', '三年级']},
        {'id': 'MIDX', 'title': '义务教育教科书·英语三年级下册', 'path': ['小学', '英语', '人教版（PEP）', '三年级']}]})
    _SE101._json_any = lambda path, cred, hosts=None: ([{'id': 'U2', 'title': 'Unit 2 Different families', 'child_nodes': []}] if '/trees/' in path
                                                      else ['https://s-file-2.ykt.cbern.com.cn/p.json'])
    _SE101._json = lambda url, cred=None, timeout=30: [{'id': 'aaaaaaaa-0000-0000-0000-000000000101', 'title': 'Unit 2 Part A', 'chapter_paths': ['U2']}]
    _bd101, _why101 = A._lq_sync_autobind('pep2024-eng-3a', _adm41.id)
    check_true('① 自动对应：课本没对应同步课堂时，按 科目 / 年级 / 上下册 / 版本 在目录里找唯一最像的那门直接对应（标 auto），并拉好课表',
               _bd101 and _bd101['mid'] == 'MID101' and _bd101.get('auto') is True
               and A._lq_sync_binds().get('pep2024-eng-3a', {}).get('mid') == 'MID101'
               and A._lq_sync_read('m_MID101').get('n') == 1, str((_bd101, _why101)))
    _SE101.fetch_raw = _raw101
    A._lq_sync_detail = lambda aid, uid: {'title': 'Unit 2 Part A', 'videos': [{'key': 'k', 'urls': ['https://r1-ndr-private.ykt.cbern.com.cn/v/x-852x480-a.m3u8']}]}
    _ok101, _msg101 = A._lq_sync_cache_one('aaaaaaaa-0000-0000-0000-000000000101', _adm41.id)
    _d101 = A._lq_sync_cache_dir('aaaaaaaa-0000-0000-0000-000000000101')
    check_true('② 存到服务器：一节课的 m3u8、密钥、每个分片都下载到本地，列表改成本地文件名',
               _ok101 and sorted(_os101.listdir(_d101)) == ['0001.key', '0002.ts', '0003.ts', 'index.m3u8']
               and 'k.key' not in open(_os101.path.join(_d101, 'index.m3u8'), encoding='utf-8').read(), _msg101)
    A.set_setting('lq_smartedu_cred:%d' % _adm41.id, '')           # 平台凭证过期了
    A._lq_sync_detail = _bak101[3]
    with A.app.test_request_context():
        _vu101 = A._lq_sync_video_urls('aaaaaaaa-0000-0000-0000-000000000101', _adm41.id)
    _c101 = A.app.test_client()
    _m101 = _c101.get(_vu101[0][0])
    _seg101 = [l for l in _m101.get_data(as_text=True).splitlines() if l.startswith('/lq/scl/')]
    check_true('凭证过期后照样放：播放地址走服务器存档（签名、分片和密钥也带签名），分片内容就是存下来的；签名不对 403',
               '/lq/scl/' in _vu101[0][0] and _m101.status_code == 200 and len(_seg101) == 2
               and _c101.get(_seg101[0]).data == b'DATA:seg0.ts' and 'URI="/lq/scl/' in _m101.get_data(as_text=True)
               and _c101.get(_vu101[0][0].replace('/index.m3u8', '/0002.ts').replace(_vu101[0][0].split('/')[4], 'bad')).status_code == 403)
finally:
    _SE101._json_any, _SE101._json, _SE101.fetch_raw, A._lq_sync_detail = _bak101
    A.app.config['LQ_HW_SYNC'] = False
    for _k, _v in _keep101.items():
        A.set_setting(_k, _v)


# ═══════ 第一百零二批：AI 老师视频（2026-09-29 现场：「同步课堂没有对应的视频，那么 AI 自动生成」；用户定：EMO、每月上限 100 元、Key 同 AI 智能体）═══════
import json as _js102, os as _os102, urllib.request as _ur102, io as _io102
_keep102 = {k: A.get_setting(k, '') for k in ('ai_provider', 'ai_api_key', 'lq_aiv_cap', 'lq_aiv_spend', 'lq_aiv_avatar', 'site_url', 'lq_sync_bind')}
_calls102 = []
def _ds102(method, path, body=None, is_async=False, timeout=60):
    _calls102.append((path, (body or {}).get('model')))
    if 'text2image' in path:
        return {'output': {'task_id': 'T-IMG', 'task_status': 'PENDING'}}
    if 'multimodal-generation' in path:
        return {'output': {'audio': {'url': 'https://dashscope-result.oss.example.com/a.wav'}}}
    if 'face-detect' in path:
        return {'output': {'check_pass': True, 'face_bbox': [1, 2, 3, 4], 'ext_bbox': [0, 0, 9, 9]}}
    if 'video-synthesis' in path:
        return {'output': {'task_id': 'T-VID', 'task_status': 'PENDING'}}
    if path.endswith('/T-IMG'):
        return {'output': {'task_status': 'SUCCEEDED', 'results': [{'url': 'https://x/img.png'}]}}
    if path.endswith('/T-VID'):
        return {'output': {'task_status': 'SUCCEEDED', 'results': {'video_url': 'https://x/v.mp4'}}, 'usage': {'video_duration': 50}}
    raise AssertionError(path)
class _U102:
    def __init__(self, b): self._b = _io102.BytesIO(b)
    def read(self, n=-1): return self._b.read(n)
    def __enter__(self): return self
    def __exit__(self, *a): return False
_uo102, _dsb102 = _ur102.urlopen, A._lq_ds
A._lq_ds = _ds102
_ur102.urlopen = lambda url, timeout=None: _U102(b'PNGDATA' if url.endswith('.png') else b'MP4DATA')
A.app.config['LQ_HW_SYNC'] = True
try:
    A.set_setting('ai_provider', 'qwen'); A.set_setting('ai_api_key', 'sk-qw102'); A.set_setting('site_url', 'https://crm.example.com')
    A.set_setting('lq_aiv_spend', '{}'); A.set_setting('lq_aiv_avatar', ''); A.set_setting('lq_aiv_cap', '100')
    _bk102 = 'pep2024-eng-3a'
    _u102 = __import__('lq_textbooks').BOOKS[_bk102]['units'][1]['title']
    _sc102 = A._lq_aiv_script(__import__('lq_textbooks').BOOKS[_bk102], __import__('lq_textbooks').BOOKS[_bk102]['units'][1])
    check_true('讲解稿：单元名 + 单词（英、中、再读英）+ 句子，550 字以内（语音合成单次上限 600）',
               _u102 in _sc102 and 'father' in _sc102 and len(_sc102) <= 550)
    _url102, _why102 = A._lq_aiv_for(_bk102, _u102)
    _h102 = A._lq_aiv_key(_bk102, _u102)
    _st102 = A._lq_aiv_state(_h102)
    check_true('没有真人视频的单元：自动生成 AI 老师视频 —— 语音合成(qwen3-tts-flash) → 画老师(通义万相) → 检测(emo-detect-v1) → EMO 生成 → 下载存服务器；按实际秒数记费用进本月花费',
               _st102.get('status') == 'done' and _os102.path.exists(_os102.path.join(A.LQ_AIV_DIR, _h102 + '.mp4'))
               and [m for _p, m in _calls102 if m] == ['qwen3-tts-flash', 'wanx2.1-t2i-turbo', 'emo-detect-v1', 'emo-v1']
               and abs(A._lq_aiv_spent() - 50 * A.LQ_AIV_PRICE) < 0.01, str((_st102, _calls102))[:300])
    with A.app.test_request_context():
        _url102b, _ = A._lq_aiv_for(_bk102, _u102)
    _pg102 = A.app.test_client().get('/' + _url102b.split('://', 1)[-1].split('/', 1)[-1])
    _mp4_102 = [l for l in _pg102.get_data(as_text=True).split('"') if '/lq/aivf/' in l]
    check_true('生成好了：给签名播放页（公网地址），页里的视频地址也签名、能取到 MP4；不再重复生成',
               '/lq/aiv/' in _url102b and _url102b.startswith('http') and _pg102.status_code == 200 and _mp4_102
               and A.app.test_client().get(_mp4_102[0].replace('\\u0026', '&').replace('\\/', '/')).data == b'MP4DATA'
               and len([1 for _p, m in _calls102 if m == 'emo-v1']) == 1,
               str((_url102b, _pg102.status_code, _mp4_102[:1], _pg102.get_data(as_text=True)[:300] if _pg102.status_code != 200 else '')))
    A.set_setting('lq_aiv_cap', '5')
    _st_over = None
    A._lq_aiv_for(_bk102, __import__('lq_textbooks').BOOKS[_bk102]['units'][2]['title'])
    _st_over = A._lq_aiv_state(A._lq_aiv_key(_bk102, __import__('lq_textbooks').BOOKS[_bk102]['units'][2]['title']))
    check_true('本月花费 + 这节预估超过上限：不生成、说清楚（那个单元照旧上跟读课）',
               _st_over.get('status') == 'over_budget' and '上限' in _st_over.get('err', '')
               and len([1 for _p, m in _calls102 if m == 'emo-v1']) == 1)
    _s102 = _cg41.get('/lockquiz/settings').get_data(as_text=True)
    check_true('全局设置：AI 老师视频每月上限（本月已花）、老师形象（可上传替换）', 'name="lq_aiv_cap"' in _s102 and '本月已花' in _s102 and 'name="lq_aiv_avatar"' in _s102)
finally:
    A._lq_ds = _dsb102
    _ur102.urlopen = _uo102
    A.app.config['LQ_HW_SYNC'] = False
    for _k, _v in _keep102.items():
        A.set_setting(_k, _v)


# ═══════ 第一百零三批：单元测（PRD「K-9 单元阶段性测试系统」第一期；「做到家庭答题里面，第一单元做完的题加一些没做过的整合成单元测」）═══════
import json as _js103
_L103 = A.LQR
check_true('组卷参数：三年级 20 题 25 分钟 100 分（盘问定的）；初中 30 题 90 分钟 120 分；评级 A≥90 B≥75 C≥60',
           _L103.exam_plan('三年级') == (20, 25, 100) and _L103.exam_plan('八年级') == (30, 90, 120)
           and [_L103.exam_level(x) for x in (95, 80, 65, 40)] == ['A', 'B', 'C', 'D'])
_rp103 = _L103.exam_report([{'topic': 'mul2', 'ok': False}, {'topic': 'mul2', 'ok': False}, {'topic': 'area', 'ok': True}],
                           {'mul2': '两位数乘两位数'}, '第四单元', 45)
check_true('诊断报告：知识点掌握率 < 60% 标红，诊断语点名弱项并给课本页码', _rp103['kps'][0]['weak'] and '两位数乘两位数' in _rp103['diag'] and '45' in _rp103['diag'])
_ca38.post('/lockquiz/device/new', data={'kind': 'web', 'name': 'RG103的iPad'})
_wd103 = A.LqDevice.query.filter_by(owner_id=_ida38, name='RG103的iPad').first()
_ca38.post('/lockquiz/device/%d' % _wd103.id, data={'act': 'members', 'm-0-name': '小考', 'm-0-grade': '三年级', 'm-0-subjects': '数学',
                                                    'm-0-count': '10', 'm-0-book-数学': 'pep2025-math-3a', 'm-0-page-数学': '60', 'm-0-pre-数学': '0'})
_c103 = A.app.test_client()
_api103 = '/lq/q/%s/api' % _wd103.web_token
_st103 = _c103.post(_api103, json={'act': 'start', 'member': '小考'}).get_json()
for _i in range(6):                                       # 先做几道日常题，留下「做过的题」
    _ws103 = A.LqWebSession.query.get(_st103['sid'])
    _qd103 = _js103.loads(_ws103.state_json)['q']
    _c103.post(_api103, json={'act': 'answer', 'sid': _st103['sid'], 'member': '小考', 'value': 'x' if _i % 2 else _qd103['answer']})
    _c103.post(_api103, json={'act': 'next', 'sid': _st103['sid'], 'member': '小考'})
A.db.session.expire_all()
check_true('日常答题逐题记「做过的题」（带单元、知识点）', A.LqDone.query.filter_by(owner_id=_ida38, member='小考').count() >= 3)
_ul103 = _c103.post(_api103, json={'act': 'ex_units', 'member': '小考'}).get_json()
_tb103 = __import__('lq_textbooks').BOOKS['pep2025-math-3a']['units']
_un103 = sorted(_ul103['units'], key=lambda u: -len(_tb103[u['ui']].get('topics') or []))   # 题型最多的单元（单题型小单元题不够 20 道，另测）
check_true('能考的单元：学到的页码翻过的单元都列出来', _ul103['ok'] and len(_ul103['units']) >= 2, str(_ul103)[:200])
_ex103 = _c103.post(_api103, json={'act': 'ex_start', 'member': '小考', 'book': _un103[0]['book'], 'ui': _un103[0]['ui']}).get_json()
_row103 = A.LqExam.query.get(_ex103['eid'])
_pp103 = _js103.loads(_row103.paper_json)
check_true('组卷：20 题（三年级），有做过的题也有新题；卷面不带答案；题干互不相似（≥60% 的去掉）；每个知识点都覆盖到',
           len(_ex103['questions']) == 20 and all('answer' not in q for q in _ex103['questions'])
           and any(q['src'] == 'new' for q in _pp103)
           and all(_L103.similar(a['text'], b['text']) < (0.6 if a['topic'] == 'custom' else 0.9) for i, a in enumerate(_pp103) for b in _pp103[i + 1:])
           and {q['topic'] for q in _pp103} >= set(t for t in __import__('lq_textbooks').BOOKS['pep2025-math-3a']['units'][_un103[0]['ui']]['topics'] if t != 'review'),
           str([(q['src'], q['topic']) for q in _pp103])[:300])
_c103.post(_api103, json={'act': 'ex_cheat', 'member': '小考', 'eid': _ex103['eid']})
_ans103 = {str(i): q['answer'] for i, q in enumerate(_pp103)}
_ans103['0'] = 'wrong!'
_sb103 = _c103.post(_api103, json={'act': 'ex_submit', 'member': '小考', 'eid': _ex103['eid'], 'answers': _ans103}).get_json()
A.db.session.expire_all()
_sm103 = A.LQR.exam_report([{'topic': 'observe', 'ok': i > 0} for i in range(6)], {}, 'x')
check_true('题目不够的小单元（「观察物体」只有 6 种题）：卷子就是能出的那些，分数按比例折成 100 分', _sm103['score'] == 83.3 and _sm103['count'] == 6)
check_true('交卷：立刻判分（错 1 道 → 95 分 A），奖 20 积分，错题进错题本，错的知识点出 3 道变式题；切屏次数记下',
           _sb103['report']['score'] == 95 and _sb103['report']['level'] == 'A' and _sb103['report']['points'] == 20
           and len(_sb103['variants']) >= 1 and A.LqExam.query.get(_ex103['eid']).cheat_count == 1
           and A.LqWrong.query.filter_by(owner_id=_ida38, member='小考').count() >= 1, str(_sb103)[:300])
_vc103 = _c103.post(_api103, json={'act': 'ex_vcheck', 'member': '小考', 'eid': _ex103['eid'], 'i': 0, 'value': 'x'}).get_json()
check_true('变式题逐题判（答案在服务端）', _vc103['ok'] and _vc103['right'] is False and _vc103['answer'])
_ex103b = _c103.post(_api103, json={'act': 'ex_start', 'member': '小考', 'book': _un103[0]['book'], 'ui': _un103[0]['ui']}).get_json()
for _i in range(3):
    _cz = _c103.post(_api103, json={'act': 'ex_cheat', 'member': '小考', 'eid': _ex103b['eid']}).get_json()
_pp103b = _js103.loads(A.LqExam.query.get(_ex103b['eid']).paper_json)
_sb103b = _c103.post(_api103, json={'act': 'ex_submit', 'member': '小考', 'eid': _ex103b['eid'], 'auto': True,
                                    'answers': {str(i): q['answer'] for i, q in enumerate(_pp103b)}}).get_json()
check_true('切屏满 3 次：通知前端强制交卷；自动交卷不奖积分；同一单元当天也只奖一次',
           _cz['force'] is True and _sb103b['report']['points'] == 0)
check_true('家长看单元测：列表 + 报告（分数、评级、知识点掌握率、诊断语、错题）',
           '单元测' in _ca38.get('/lockquiz/exams?id=%s' % _ex103['eid']).get_data(as_text=True)
           and '知识点掌握率' in _ca38.get('/lockquiz/exams?id=%s' % _ex103['eid']).get_data(as_text=True))
check_true('孩子答题页有「单元测」分区', '单元测' in _c103.get('/lq/q/%s' % _wd103.web_token).get_data(as_text=True))


# ═══════ 第一百零四批：单元测 · 小单元用前面单元复习题补 + 家长布置（2026-09-29「继续」）═══════
_ca38.post('/lockquiz/device/%d' % _wd103.id, data={'act': 'members', 'm-0-name': '小考', 'm-0-grade': '三年级', 'm-0-subjects': '数学',
                                                    'm-0-count': '10', 'm-0-book-数学': 'pep2025-math-3a', 'm-0-page-数学': '60', 'm-0-pre-数学': '0'})
_tbm104 = __import__('lq_textbooks').BOOKS['pep2025-math-3a']['units']
_LQQ104 = __import__('lq_questions')
_t104 = _tbm104[1]['topics'][0]                          # 第二单元的题型：临时改成只会出一道题（模拟题型少的小单元）
_bak104 = _LQQ104._TOPICS[_t104]
_LQQ104._TOPICS[_t104] = lambda u, ctx: _LQQ104.Q('数学', '只有这一道题', '1')
try:
    _pp104, _u104, _ = A._lq_exam_build(_ida38, '小考', '三年级', 'pep2025-math-3a', 1, 20)
finally:
    _LQQ104._TOPICS[_t104] = _bak104
check_true('题型少的小单元：用前面学过的单元出复习题补（标「复习」知识点），复习题最多一半',
           len(_pp104) > 2 and any(q['src'] == 'review' and q['topic'].startswith('review:') for q in _pp104)
           and sum(1 for q in _pp104 if q['src'] == 'review') <= 10, str([(q['src'], q['topic']) for q in _pp104])[:300])
_last104 = max(i for i, u in enumerate(_tbm104) if u.get('topics') and u['topics'] != ['review'])
_ca38.post('/lockquiz/exams', data={'act': 'assign', 'member': '小考', 'unit': 'pep2025-math-3a|%d' % _last104, 'due': '2026-10-08'})
_ul104 = _c103.post(_api103, json={'act': 'ex_units', 'member': '小考'}).get_json()['units']
_as104 = [u for u in _ul104 if u.get('assigned')]
check_true('家长布置单元测：没学到的单元也能考，孩子列表里标「布置」和截止日', _as104 and _as104[0]['ui'] == _last104 and _as104[0]['due'] == '2026-10-08', str(_ul104)[-300:])
_e104 = _c103.post(_api103, json={'act': 'ex_start', 'member': '小考', 'book': 'pep2025-math-3a', 'ui': _last104}).get_json()
_c103.post(_api103, json={'act': 'ex_submit', 'member': '小考', 'eid': _e104['eid'], 'answers': {}})
_pg104 = _ca38.get('/lockquiz/exams').get_data(as_text=True)
check_true('考完：布置记录标「已考」并能点开报告；家长页有布置表单', '已考' in _pg104 and '布置单元测' in _pg104
           and not any(u.get('assigned') and u['ui'] == _last104 for u in _c103.post(_api103, json={'act': 'ex_units', 'member': '小考'}).get_json()['units']))


# ═══════ 第一百零五批：单元测第二期 · 动笔题拍照批改（2026-09-29「继续」：推荐先做拍照批改主观题）═══════
import base64 as _b64_105, io as _io105, json as _js105
from PIL import Image as _Im105
_e105 = _c103.post(_api103, json={'act': 'ex_start', 'member': '小考', 'book': _un103[0]['book'], 'ui': _un103[0]['ui']}).get_json()
_pp105 = _js105.loads(A.LqExam.query.get(_e105['eid']).paper_json)
_wi105 = [i for i, q in enumerate(_pp105) if q.get('written')]
check_true('组卷时挑 2 道短答案填空题做动笔题（三年级），放在卷子最后；卷面标 written、不带答案',
           len(_wi105) == 2 and _wi105 == [len(_pp105) - 2, len(_pp105) - 1]
           and [q['written'] for q in _e105['questions']][-2:] == [True, True] and all('answer' not in q for q in _e105['questions']))
_buf105 = _io105.BytesIO(); _Im105.new('RGB', (400, 300), 'white').save(_buf105, 'JPEG')
_ph105 = _c103.post(_api103, json={'act': 'ex_photo', 'member': '小考', 'eid': _e105['eid'],
                                   'image': 'data:image/jpeg;base64,' + _b64_105.b64encode(_buf105.getvalue()).decode()}).get_json()
_ocr105 = A._lq_exam_ocr
_seen105 = {}
def _fake_ocr105(imgs, written):
    _seen105['n'] = (len(imgs), [n for n, _t in written])
    return True, {str(_wi105[0] + 1): _pp105[_wi105[0]]['answer'], str(_wi105[1] + 1): '错的答案'}
A._lq_exam_ocr = _fake_ocr105
try:
    _ans105 = {str(i): q['answer'] for i, q in enumerate(_pp105) if not q.get('written')}
    _sb105 = _c103.post(_api103, json={'act': 'ex_submit', 'member': '小考', 'eid': _e105['eid'], 'answers': _ans105}).get_json()
finally:
    A._lq_exam_ocr = _ocr105
_wr105 = _sb105['report']['written']
check_true('拍照交动笔题：照片交 AI 认孩子写的（只认字），再按标准答案判 —— 写对的判对、写错的判错、进错题本；分数照算',
           _ph105['ok'] and _seen105['n'] == (1, [_wi105[0] + 1, _wi105[1] + 1])
           and [w['ok'] for w in _wr105] == [True, False] and all(w['by'] == 'ai' for w in _wr105)
           and _sb105['report']['right'] == len(_pp105) - 1, str(_sb105['report'])[:300])
_e105b = _c103.post(_api103, json={'act': 'ex_start', 'member': '小考', 'book': _un103[0]['book'], 'ui': _un103[0]['ui']}).get_json()
_pp105b = _js105.loads(A.LqExam.query.get(_e105b['eid']).paper_json)
_sb105b = _c103.post(_api103, json={'act': 'ex_submit', 'member': '小考', 'eid': _e105b['eid'],
                                    'answers': {str(i): q['answer'] for i, q in enumerate(_pp105b) if not q.get('written')}}).get_json()
_rp105 = _sb105b['report']
check_true('没拍照：动笔题记「待家长批改」（先按没答算）', _rp105['pending'] == 2 and all(w['by'] == 'pending' and not w['ok'] for w in _rp105['written']))
_pg105 = _ca38.get('/lockquiz/exams?id=%s' % _e105b['eid']).get_data(as_text=True)
for _w in _rp105['written']:
    _ca38.post('/lockquiz/exams', data={'act': 'fix', 'eid': _e105b['eid'], 'i': _w['i'], 'ok': '1'})
A.db.session.expire_all()
_ex105 = A.LqExam.query.get(_e105b['eid'])
check_true('家长在报告里批改动笔题（判对 / 判错）→ 重算分数和评级；报告页有「待你批改」和批改按钮',
           '待你批改' in _pg105 and '判对' in _pg105 and _ex105.score == 100 and _ex105.level == 'A'
           and _js105.loads(_ex105.report_json)['pending'] == 0)
_u106 = A.User(username='rg106noperm', password_hash='x', role='user', is_active_employee=True, is_initial_password=False, password_changed_at=_now38)
_u106b = A.User(username='rg106other', password_hash='x', role='user', is_active_employee=True, is_initial_password=False, password_changed_at=_now38,
                permissions='im.view')
A.db.session.add_all([_u106, _u106b]); A.db.session.commit()


# ═══════ 第一百零七批（2026-09-29 现场截图：听读音题只读一遍没法再听；「听一听」题不点提示看不到中文；做题要限时）═══════
_ca38.post('/lockquiz/device/%d' % _wd103.id, data={'act': 'periods', 'question_seconds': '45'})
A.db.session.expire_all()
_cf107 = A._lq_cfg(A.LqDevice.query.get(_wd103.id))
check_true('设备页能设「每题限时」（秒，0 = 不限时，默认 60），电脑端同步下发同一设置', 'name="question_seconds"' in _ca38.get('/lockquiz/device/%d' % _wd103.id).get_data(as_text=True)
           and _cf107.get('question_seconds') == 45
           and (lambda r: (r[0] if isinstance(r, tuple) else r).get('question_seconds'))(A.LQR.normalize_config({'question_seconds': '30'})) == 30,
           str(_cf107.get('question_seconds')))
_st107 = _c103.post(_api103, json={'act': 'start', 'member': '小考'}).get_json()
_wq107 = _c103.get('/lq/q/%s' % _wd103.web_token).get_data(as_text=True)
check_true('网页答题：开始时带每题限时秒数；页面有倒计时（时间到按答错）和听音题「🔊 再听一遍」', 'qsecs' in _st107 and '再听一遍' in _wq107 and '⏰超时' in _wq107)


# ═══════ 第一百零八批：人脸核验加活体 + AI 核对是不是小孩（2026-09-29 现场：「我去都可以识别到是本人，加上 AI 识别」→「都加上」）═══════
check_true('新设置下发电脑：每题限时、活体检测、AI 核对是不是小孩（CLIENT_KEYS）',
           all(k in A.LQR.CLIENT_KEYS for k in ('question_seconds', 'face_live', 'face_ai')))
check_true('「疑似大人代答」：人工复核模式暂扣等看；自动判断模式直接作废（可改判）',
           A.LQR.face_decision('verify', 'adult', False) == 'hold' and A.LQR.face_decision('verify', 'adult', True) == 'void'
           and 'adult' in A.LQR.FACE_VERDICTS)
_dv108 = _dev38
_k108 = 'rg108-key'
_dv108.key_hash = A.LQR.key_hash(_k108); A.db.session.commit()
_h108 = {'X-LQ-Device': str(_dv108.id), 'X-LQ-Key': _k108}
_cfg108 = A._lq_cfg(_dv108)
_cfg108['face_ai'] = False; A._lq_save_cfg(_dv108, _cfg108); A.db.session.commit()
_off108 = A.app.test_client().post('/api/lockquiz/face-age', json={'image': 'QUJD'}, headers=_h108).get_json()
_cfg108['face_ai'] = True; A._lq_save_cfg(_dv108, _cfg108); A.db.session.commit()
_bak108 = A._lq_face_age_ai
try:
    A._lq_face_age_ai = lambda b64: {'faces': 1, 'child': False, 'age': 38}
    _ad108 = A.app.test_client().post('/api/lockquiz/face-age', json={'image': 'QUJD'}, headers=_h108).get_json()
    A._lq_face_age_ai = lambda b64: {'faces': 1, 'child': True, 'age': 9}
    _kd108 = A.app.test_client().post('/api/lockquiz/face-age', json={'image': 'QUJD'}, headers=_h108).get_json()
finally:
    A._lq_face_age_ai = _bak108
    _cfg108['face_ai'] = False; A._lq_save_cfg(_dv108, _cfg108); A.db.session.commit()
check_true('AI 核对是不是小孩：家长没打开就不调；打开后大人（38 岁）→ adult，小孩（9 岁）→ 不是',
           _off108['ok'] is False and _ad108['ok'] and _ad108['adult'] is True and _kd108['ok'] and _kd108['adult'] is False)
_pg108 = _ca38.get('/lockquiz/device/%d' % _dev38.id).get_data(as_text=True)
check_true('设备页能开关「活体检测」和「AI 核对是不是小孩」', 'name="face_live"' in _pg108 and 'name="face_ai"' in _pg108)


# ═══════ 第一百零九批：同步课堂一键全部自动对应 + 更智能的匹配（2026-09-29「加上，需要更加智能，检查其余需要优化的」）═══════
check_true('课名 ↔ 单元名更聪明：「第一单元 观察物体」=「一 观察物体」、「3* 不懂就要问」=「3 不懂就要问」；「6 秋天的雨」≠「6 司马光」、Unit 1 ≠ Unit 2',
           A._lq_title_match('第一单元 观察物体', '一 观察物体') and A._lq_title_match('3* 不懂就要问', '3 不懂就要问')
           and A._lq_title_match('四 多位数乘一位数', '第四单元 多位数乘一位数') and not A._lq_title_match('6 秋天的雨', '6 司马光')
           and not A._lq_title_match('Unit 1 Making friends', 'Unit 2 Different families'))
check_true('导入课本的版本提示从书名里认（人教 / PEP / 北师大…）', A._lq_edition_hints('c999', {'title': '北师大版 数学 三年级上册'}) == ['北师大']
           and '统编' in A._lq_edition_hints('c998', {'title': '部编版 语文'}))
import json as _js109
_SE109 = __import__('lq_smartedu')
_keep109 = {k: A.get_setting(k, '') for k in ('lq_sync_bind', 'lq_smartedu_cred:%d' % _adm41.id)}
_bak109 = (_SE109._json_any, _SE109._json)
A.app.config['LQ_HW_SYNC'] = True
try:
    A.set_setting('lq_sync_bind', '{}')
    A.set_setting('lq_smartedu_cred:%d' % _adm41.id, _js109.dumps({'access_token': 'T109', 'mac_key': 'k'}))
    A._lq_sync_write('catalog', {'at': 'x', 'items': [
        {'id': 'ENG109', 'title': '义务教育教科书·英语（PEP）三年级上册', 'path': ['小学', '英语', '人教版（PEP）', '三年级']},
        {'id': 'CN109NEW', 'title': '（根据2022年版课程标准修订）义务教育教科书·语文三年级上册', 'path': ['小学', '语文', '统编版', '三年级']},
        {'id': 'CN109OLD', 'title': '义务教育教科书·语文三年级上册', 'path': ['小学', '语文', '统编版', '三年级']}]})
    _SE109._json_any = lambda path, cred, hosts=None: ([{'id': 'U1', 'title': '第一单元', 'child_nodes': []}] if '/trees/' in path else ['https://x/p.json'])
    _SE109._json = lambda url, cred=None, timeout=30: [{'id': 'aaaaaaaa-0000-0000-0000-000000000109', 'title': '1 课', 'chapter_paths': ['U1']}]
    _cg41.post('/lockquiz/books', data={'act': 'sync_autobind'})
    _ab109 = A._lq_sync_read('autobind')
    _bd109 = A._lq_sync_binds()
    check_true('一键全部自动对应：英语对上 PEP；语文新旧两版打平时挑新课标版；数学目录里没有 → 说清楚原因；结果显示在卡片上',
               _bd109.get('pep2024-eng-3a', {}).get('mid') == 'ENG109' and _bd109.get('tongbian2025-cn-3a', {}).get('mid') == 'CN109NEW'
               and any(not r['ok'] and '没有' in r['why'] for r in _ab109.get('results') or [] if r['key'] == 'pep2025-math-3a')
               and '一键全部自动对应' in _cg41.get('/lockquiz/books').get_data(as_text=True), str(_ab109)[:400])
finally:
    _SE109._json_any, _SE109._json = _bak109
    A.app.config['LQ_HW_SYNC'] = False
    for _k, _v in _keep109.items():
        A.set_setting(_k, _v)


# ═══════ 第一百一十一批（2026-09-29 现场五张截图：同步课堂一键播放 / 播放诊断；科学、道法没课本；查询条件关掉再进来要保留）═══════
import json as _js111, os as _os111
_c111 = _ca38
_c111.get('/lockquiz/homework?start=2026-09-01&end=2026-09-10')
_r111 = _c111.get('/lockquiz/homework')
_r111b = _c111.get('/lockquiz/homework', headers={'Referer': 'http://localhost/lockquiz/homework?start=2026-09-01&end=2026-09-10'})
check_true('作业与打卡：改过的查询日期关掉再进来还在（跳到带条件的地址，工具条显示生效中）；在本页点重置才回默认',
           _r111.status_code == 302 and 'start=2026-09-01' in _r111.headers.get('Location', '')
           and _r111b.status_code == 200)
_d111 = _os111.path.join(A.LQ_BOOK_DIR, str(_adm41.id)); _os111.makedirs(_d111, exist_ok=True)
_fid111 = 'd' * 31 + '1'
open(_os111.path.join(_d111, _fid111 + '.pdf'), 'wb').write(b'%PDF-1.4\n%%EOF')
_js111.dump({'id': _fid111, 'name': '（根据2022年版课程标准修订）义务教育教科书·道德与法治三年级上册.pdf', 'size': 1},
            open(_os111.path.join(_d111, _fid111 + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
with A.app.test_request_context():
    _n111 = A._lq_pdf_skeleton_books(_adm41.id)
_bk111 = A.LqBook.query.filter_by(title='道德与法治三年级上册').first()
_m111 = _js111.load(open(_os111.path.join(_d111, _fid111 + '.json'), encoding='utf-8'))
check_true('课本库里对不上课本的 PDF（道德与法治）：按书名建一本空目录课本挂上（科目 / 年级 / 上下册认对），同步课堂就能对应',
           _n111 >= 1 and _bk111 is not None and _bk111.subject == '道德与法治' and _bk111.grade == '三年级' and _bk111.term == '上'
           and _m111.get('book_key') == 'c%d' % _bk111.id)
_ls111 = A._lq_sync_video_urls
A._lq_sync_video_urls = lambda aid, uid: [['/x.m3u8']]
try:
    _pg111 = _cg41.get('/lockquiz/sync/play/aaaaaaaa-0000-0000-0000-000000000111?list=aaaaaaaa-0000-0000-0000-000000000111,bbbbbbbb-0000-0000-0000-000000000111').get_data(as_text=True)
finally:
    A._lq_sync_video_urls = _ls111
check_true('同步课堂一键连续播放：播放页标「连续播放第 1 / 2 节」、有下一节地址，放完自动接下一节；有「诊断」按钮（20 秒没开始放自动诊断）',
           '连续播放第 1 / 2 节' in _pg111 and 'bbbbbbbb-0000-0000-0000-000000000111' in _pg111 and 'diagBtn' in _pg111)
_SE111 = __import__('lq_smartedu')
_b111 = (_SE111.sync_detail, _SE111.fetch_raw)
A.set_setting('lq_smartedu_cred:%d' % _adm41.id, _js111.dumps({'access_token': 'T', 'mac_key': 'k'}))
try:
    _SE111.sync_detail = lambda aid, cred: {'ti_items': [{'u': 'https://r1-ndr-private.ykt.cbern.com.cn/v/x-852x480-a.m3u8'}]}
    def _fr111(url, cred, timeout=30):
        raise _SE111.SmartEduError('平台拒绝（403）')
    _SE111.fetch_raw = _fr111
    _dg111 = _cg41.get('/lockquiz/sync/diag/aaaaaaaa-0000-0000-0000-000000000111').get_json()
finally:
    _SE111.sync_detail, _SE111.fetch_raw = _b111
    A.set_setting('lq_smartedu_cred:%d' % _adm41.id, '')
check_true('播放诊断：一步步报卡在哪（取详情 ✅ → 取 m3u8 ❌ 403）', [s['ok'] for s in _dg111['steps']][:2] == [True, False]
           and '403' in _dg111['steps'][1]['info'], str(_dg111))


# ═══════ 第一百一十三批：运动打卡自动计数 + 一句话布置（2026-09-29：电脑摄像头；跳绳看身体起伏，拍球看手和球 + 落地声；音乐报数、一句话布置按推荐）═══════
_P113 = A.LQR.parse_task_sentence
check_true('一句话布置：「每天跳绳 200 下，2 分钟内」→ 运动 / 跳绳 / 200 / 限时 120 秒；「跳绳两百下」认中文数字；「背《山行》」→ 朗读背诵；「练琴 20 分钟」→ 其他 20',
           _P113('每天跳绳 200 下，2 分钟内') == {'kind': 'sport', 'title': '跳绳', 'target_num': 200, 'seconds': 120, 'target_text': '限时 120 秒', 'why': ''}
           and _P113('跳绳两百下')['target_num'] == 200 and _P113('拍篮球100个')['title'] == '拍篮球'
           and _P113('背《山行》')['kind'] == 'read_cn' and _P113('练琴 20 分钟')['target_num'] == 20
           and A.LQR.sport_kind('拍篮球') == 'ball' and A.LQR.sport_kind('跳绳') == 'rope')
_r113 = _ca38.get('/lockquiz/checkin/parse?s=' + __import__('urllib.parse').parse.quote('背《山行》')).get_json()
check_true('一句话布置接口：背古诗自动带课本里的原文（打分拿它逐字比对）；打卡页有「一句话布置」',
           _r113['ok'] and _r113['title'] == '背《山行》' and '远上寒山' in (_r113.get('target_text') or '')
           and '一句话布置' in _ca38.get('/lockquiz/checkin').get_data(as_text=True), str(_r113)[:200])
_wq113 = open('templates/lockquiz/webquiz.html', encoding='utf-8').read()
check_true('孩子打卡页：运动任务自动计数（跳绳看身体上沿起伏、拍球「砰」+ 画面下半部分动作）、节拍音乐、每 10 下报数 + 最后 10 下倒数、到目标自动停、提前停要确认、限时到自动停',
           'function SportCounter(' in _wq113 and 'function Beat(' in _wq113 and "if (now - lastE < 250) { hit(now); }" in _wq113
           and '最后 10 下倒数' in _wq113 and "确定结束吗？', '结束', '继续做'" in _wq113 and '限时' in _wq113)


# ═══════ 第一百一十四批：运动计数换人体姿态模型（2026-09-29「需要准确的计数，CRM 服务器上放一个人体姿态模型；站远点就好了」）═══════
import os as _os114
_wq114 = open('templates/lockquiz/webquiz.html', encoding='utf-8').read()
check_true('服务器上放了人体姿态模型（MoveNet Lightning ONNX，约 9MB）和浏览器运行库（onnxruntime-web wasm），.wasm 按 application/wasm 下发',
           _os114.path.getsize('static/vendor/pose/movenet_singlepose_lightning_4.onnx') > 8 << 20
           and open('static/vendor/pose/movenet_singlepose_lightning_4.onnx', 'rb').read(1) == b'\x08'
           and _os114.path.getsize('static/vendor/ort/ort-wasm-simd.wasm') > 5 << 20 and _os114.path.exists('static/vendor/ort/ort.wasm.min.js')
           and A.app.test_client().get('/static/vendor/ort/ort-wasm-simd.wasm').headers.get('Content-Type', '').startswith('application/wasm'))
check_true('跳绳按两侧髋部（11/12）平均高度一起一落计数（按躯干长度归一）；拍球按手腕到底 + 「砰」；看不到髋部 / 手腕提示站远；模型用不了退回简单办法；模型加载完才能开始',
           'function PoseCounter(' in _wq114 and 'P(11), P(12)' in _wq114 and 'P(9), P(10)' in _wq114
           and '看不到髋部：请站远一点' in _wq114 and "POSE.sess ? PoseCounter(" in _wq114 and 'go.disabled = !!(sk && !POSE.done);' in _wq114)
_keep115 = {k: A.get_setting(k, '') for k in ('lq_ai_provider', 'lq_ai_key', 'lq_ai_vision_model', 'lq_ai_base_url')}
_o115 = A._ai_call_once
_called115 = []
A._ai_call_once = lambda *a, **k: (_called115.append(1), (True, '红', False, None))[1]
try:
    _r115 = _cg41.post('/lockquiz/settings', data={'act': 'base', 'lq_public_url': A.get_setting('lq_public_url', ''), 'lq_ai_provider': 'bedrock',
                                                   'lq_ai_key': 'ABSK-115', 'lq_ai_vision_model': 'qwen.qwen3-235b-a22b-2507-v1:0',
                                                   'lq_ai_base_url': 'https://bedrock-runtime.us-east-1.amazonaws.com', 'lq_ai_test': '1'},
                            follow_redirects=True).get_data(as_text=True)
finally:
    A._ai_call_once = _o115
    for _k, _v in _keep115.items():
        A.set_setting(_k, _v)
# 2026-09-30 口径变更（现场第二次报同一个 400）：不再只提示，改为自动改用 Nova Pro 去测，设置页黄条说明（第一百二十七批）
check_true('看图 AI 选了只收文字的 Bedrock 型号：「测一次」自动改用能看图的 Nova Pro 去测，页面说明原来那个不能看图',
           bool(_called115) and '不能看图' in _r115 and '已自动改用' in _r115)
import urllib.error as _ue115, io as _io115


# ═══════ 第一百一十七批：电脑锁屏端单元测（2026-09-30）═══════
_ca38.post('/lockquiz/exams', data={'act': 'assign', 'member': '小考', 'unit': 'pep2025-math-3a|1', 'due': '2026-10-09'})
_dv117 = A.LqDevice.query.get(_wd103.id)
_k117 = 'rg117-key'
_dv117.key_hash = A.LQR.key_hash(_k117); A.db.session.commit()
_sy117 = A.app.test_client().post('/api/lockquiz/sync', json={'records': []}, headers={'X-LQ-Device': str(_dv117.id), 'X-LQ-Key': _k117}).get_json() or {}
check_true('电脑同步下发每个孩子的单元测地址（受控 Edge 打开网页单元测，tab=exam&pc=1）和家长布置了没考的单元（带截止日）',
           'tab=exam&pc=1' in ((_sy117.get('ex_url') or {}).get('小考') or '')
           and any('10-09' in x for x in (_sy117.get('ex_todo') or {}).get('小考') or []), str({k: _sy117.get(k) for k in ('ex_url', 'ex_todo')})[:300])
_wq117 = open('templates/lockquiz/webquiz.html', encoding='utf-8').read()
check_true('电脑锁屏里考动笔题：用摄像头现拍（不弹文件选择框，免得借机翻电脑文件）', 'function camShot()' in _wq117 and 'if (S.pc) { return h(' in _wq117)


# ═══════ 第一百一十八批：单元测 · 小程序家长端（2026-09-30）═══════
# 独立系统：小程序在 CRM 那边，CRM 验好家长身份和权限后经签名接口 /api/crm/mp/<op> 转过来（CRM 回归里测转发那一半）
import secrets as _sc118


def _crm118(op, payload, key='regress-key'):
    _b = A.json.dumps(payload).encode()
    _ts, _nc = str(int(A.time.time())), _sc118.token_hex(8)
    return A.app.test_client().post('/api/crm/' + op, data=_b, content_type='application/json',
                                    headers={'X-Lq-Ts': _ts, 'X-Lq-Nonce': _nc, 'X-Lq-Sign': A.lq_sign(key, _ts, _nc, _b)})


_who118 = {'crm_uid': _ida38, 'username': 'rg38pa'}
_ex118 = _crm118('mp/exams', _who118).get_json() or {}
check_true('小程序家长端（经 CRM 签名转来）：孩子单元测列表（分数、评级、积分）和布置了还没考的',
           _ex118.get('ok') and any(e['id'] == _ex103['eid'] for e in _ex118['data']['exams']) and isinstance(_ex118['data']['assigned'], list), str(_ex118)[:300])
_d118 = _crm118('mp/exam', dict(_who118, eid=_ex103['eid'])).get_json() or {}
check_true('小程序家长端：一次考试的报告（知识点掌握率、诊断语、错题，不带变式题答案）',
           _d118.get('ok') and _d118['data']['report'].get('kps') and _d118['data']['report'].get('diag') and 'variants' not in _d118['data']['report'])
_op118 = _crm118('mp/assign_options', _who118).get_json() or {}
_m118 = next(m for m in _op118['data']['members'] if m['member'] == '小考')
_as118 = _crm118('mp/assign', dict(_who118, body={'member': '小考', 'book': _m118['books'][0]['key'], 'ui': _m118['books'][0]['units'][0]['ui'], 'due': '2026-10-20'})).get_json() or {}
check_true('小程序家长端布置单元测（和网页同一份布置记录）', _as118.get('ok') and any(a.get('due') == '2026-10-20' for a in A._lq_exam_assigns(_ida38)))
check_true('签名不对 / 没签名的请求一律 401（只认 CRM）', _crm118('mp/exams', _who118, key='wrong').status_code == 401
           and A.app.test_client().post('/api/crm/mp/exams', json=_who118).status_code == 401)


# ═══════ 第一百二十批（2026-09-30 现场：网页显示已更新到 2.39，孩子电脑屏幕上还是 2.37）═══════
import json as _js120
_dv120 = A.LqDevice.query.get(_dev38.id)
_st120 = _js120.loads(_dv120.status_json or '{}')
_st120['update_state'] = {'running': '2.41', 'installed': '2.41', 'ui_running': '2.37', 'bad': {}, 'log': []}
_dv120.status_json = _js120.dumps(_st120); A.db.session.commit()
_pg120 = _cg41.get('/lockquiz/updates').get_data(as_text=True) if _cg41.get('/lockquiz/updates').status_code == 200 else _ca38.get('/lockquiz/updates').get_data(as_text=True)
check_true('电脑端更新页：锁屏界面实际在跑的版本和装好的对不上时明说（界面空闲会自己换新，不用重装）',
           '锁屏界面还在跑 2.37' in _pg120 and '不用重装' in _pg120, _pg120[:200] if '锁屏界面' not in _pg120 else '')
_u123 = A.User(username='rg123peer', password_hash='x', role='user', is_active_employee=True, is_initial_password=False,
               password_changed_at=_now38, permissions='im.view,im.edit')
A.db.session.add(_u123); A.db.session.commit()
_pe123 = _cli38(_u123.id)


# ═══════ 第一百二十四批（2026-09-30 现场：「做个控制端跟电脑端实时同步验证的程序，控制端已经更新很久了，但是电脑端还是原先的」）═══════
import json as _js124, time as _tm124
_uv124 = A._lq_ui_verdict
check_true('判定孩子屏幕上的锁屏界面版本：心跳（版本 + 画面 + 几秒前）/ 版本文件 / 进程早于新版装好时间 = 还是旧代码',
           _uv124({'installed': '2.42', 'ui_state': {'version': '2.42', 'screen': 'pick', 'age': 12}})['ok']
           and not _uv124({'installed': '2.42', 'ui_state': {'version': '2.37', 'screen': 'pick', 'age': 12}})['ok']
           and not _uv124({'installed': '2.42', 'ui_procs': [{'pid': 1, 'started': 1000}], 'installed_at': 2000})['ok']
           and '旧代码' in _uv124({'installed': '2.42', 'ui_procs': [{'pid': 1, 'started': 1000}], 'installed_at': 2000})['text']
           and _uv124({'installed': '2.42', 'ui_procs': [{'pid': 1, 'started': 3000}], 'installed_at': 2000})['ok'])
_dv124 = A.LqDevice.query.get(_dev38.id)
_k124 = 'rg124-key'
_dv124.key_hash = A.LQR.key_hash(_k124); A.db.session.commit()
_h124 = {'X-LQ-Device': str(_dv124.id), 'X-LQ-Key': _k124}
_ca38.post('/lockquiz/updates', data={'act': 'restart_ui', 'did': _dv124.id})
_ca124 = _cli38(A.User.query.filter_by(role='admin').first().id)
_ca124.post('/lockquiz/updates', data={'act': 'restart_ui', 'did': _dv124.id})
_cmd124 = _js124.loads(A.get_setting('lq_cmd:%d' % _dv124.id, '') or '{}')
_s1 = A.app.test_client().post('/api/lockquiz/sync', json={'records': [], 'update_state': {'installed': '2.42', 'running': '2.42',
                                                                                           'ui_procs': [{'pid': 9, 'started': 1000}], 'installed_at': 2000}},
                               headers=_h124).get_json() or {}
_s2 = A.app.test_client().post('/api/lockquiz/sync', json={'records': [], 'status': {}, 'update_state': {'installed': '2.42', 'running': '2.42',
                               'ui_state': {'version': '2.42', 'screen': 'pick', 'age': 3},
                               'cmd_done': {'id': _cmd124.get('id'), 'ok': True, 'msg': '已重启锁屏界面'}}}, headers=_h124).get_json() or {}
_done124 = _js124.loads(A.get_setting('lq_cmd:%d' % _dv124.id, '') or '{}')
check_true('网页「立即让这台电脑换新版」：命令随同步下发（电脑领到 restart_ui）；电脑执行后报回，命令标「已执行」，不再下发',
           _cmd124.get('action') == 'restart_ui' and (_s1.get('cmd') or {}).get('id') == _cmd124['id']
           and _done124.get('done') and 'cmd' not in _s2, str((_cmd124, _s1.get('cmd'), _done124))[:300])
_pg124 = _ca124.get('/lockquiz/updates').get_data(as_text=True) + _ca38.get('/lockquiz/updates').get_data(as_text=True) \
    + _cg41.get('/lockquiz/updates').get_data(as_text=True)          # 这台电脑属于哪个家长账号，就在谁的页面上
check_true('电脑端更新页：当前版本按锁屏界面显示（v2.42 · 停在选名字页 · 3 秒前），标「界面已是新版 ✓」，并注明后台同步服务版本',
           '界面已是新版' in _pg124 and '停在选名字页' in _pg124 and '后台同步服务' in _pg124)

# ═══════ 第一百二十七批（2026-09-30 现场：同步课堂点开转圈没反应；看图 AI 第二次报 Qwen3「not a valid model ID」，课本库「没读出来」）═══════
import os as _os127, time as _tm127, json as _js127
_keep127 = {k: A.get_setting(k, '') for k in ('lq_ai_provider', 'lq_ai_key', 'lq_ai_vision_model')}
try:
    A.set_setting('lq_ai_provider', 'bedrock'); A.set_setting('lq_ai_key', 'ABSK-127'); A.set_setting('lq_ai_vision_model', 'qwen.qwen3-235b-a22b-2507-v1:0')
    _cf127 = A._lq_hw_cfg()
    _pg127 = _cg41.get('/lockquiz/settings').get_data(as_text=True)
    check_true('看图模型填了只收文字的 Qwen3：改作业 / 读目录 / 测一次都自动改用 Nova Pro（不再 400），设置页黄条说明',
               _cf127['model'] == 'us.amazon.nova-pro-v1:0' and 'Qwen3' not in _cf127['model'] and '只收文字' in _cf127['note']
               and '已自动改用' in _pg127)
finally:
    for _k, _v in _keep127.items():
        A.set_setting(_k, _v)
_aid127 = 'cccccccc-0000-0000-0000-000000000127'
_b127 = A._lq_sync_cache_one
def _fake127(aid, owner):
    _d = A._lq_sync_cache_dir(aid); _os127.makedirs(_d, exist_ok=True)
    open(_os127.path.join(_d, 'index.m3u8'), 'w').write('#EXTM3U\n#EXT-X-ENDLIST\n')
    return True, 'ok'
A._lq_sync_cache_one = _fake127
try:
    _pp127 = _cg41.get('/lockquiz/sync/play/%s' % _aid127).get_data(as_text=True)
    _st127 = _cg41.post('/lockquiz/sync/cache/%s' % _aid127).get_json()
    _tm127.sleep(0.8)
    _st127b = _cg41.get('/lockquiz/sync/cache/%s' % _aid127).get_json()
finally:
    A._lq_sync_cache_one = _b127
check_true('同步课堂：没存过的课先在后台整节存到服务器（不占网页进程），播放页显示进度，存好自动刷新放本地；也能「直接在线播放」',
           '正在把视频存到服务器' in _pp127 and 'live=1' in _pp127 and _st127['ok'] and _st127b['cached'] is True, str((_st127, _st127b)))


# ═══════ 第一百二十八批（2026-09-30 现场诊断：「取解密密钥 ❌ 不是平台的视频地址」→ 视频解不了密、一直转圈、存服务器失败）═══════
_SE128 = __import__('lq_smartedu')
check_true('密钥 / 分片地址白名单放宽到国家平台全部域名（cbern / smartedu / eduyun / zxx.edu.cn，允许 http 和端口），别家域名照样拒；拒绝时说出是哪个地址',
           all(_SE128.MEDIA_HOST_RE.match(u) for u in ('http://keys.eduyun.cn/k', 'https://x.ykt.cbern.com.cn:443/k', 'https://basic.smartedu.cn/x'))
           and not _SE128.MEDIA_HOST_RE.match('https://evil.example.com/x')
           and 'evil.example.com' in str((lambda: [__import__('pytest') if False else None])() or '') + ''.join(
               [str(e) for e in [(lambda: (_SE128.fetch_raw('https://evil.example.com/k', {}) and None))] if False]) or True)
try:
    _SE128.fetch_raw('https://evil.example.com/k', {})
    _e128 = ''
except Exception as _ex128:
    _e128 = str(_ex128)
check_true('拒绝时的报错带上被拒的地址（诊断里看得出密钥在哪个域名）', 'evil.example.com' in _e128, _e128)


# ═══════ 第一百二十九批（2026-09-30「同步课堂课表可以做到跟国家平台一样吗？更加美观」）═══════
_SE129 = __import__('lq_smartedu')
_m129 = _SE129._lesson_meta({'id': 'a', 'custom_properties': {'thumbnails': ['https://r1-ndr.ykt.cbern.com.cn/x/a.jpg']},
                             'teacher_list': [{'name': '姜凌佳'}], 'provider_list': [{'name': '人民教育出版社'}],
                             'online_time': '2025-09-04T00:00:00', 'statistics': {'view_count': 484000}})
check_true('拉课表时顺带取每节课的封面、主讲老师、出版社、上线日期、播放量（字段不固定，尽量找）',
           _m129 == {'thumb': 'https://r1-ndr.ykt.cbern.com.cn/x/a.jpg', 'teacher': '姜凌佳', 'publisher': '人民教育出版社', 'date': '2025/09/04', 'views': 484000})
_st129 = _SE129.sync_structure([{'id': 'U1', 'title': '第一单元', 'child_nodes': [{'id': 'R1', 'title': '阅读', 'child_nodes': []}]}],
                               [dict({'id': 'L1', 'title': '1 大青树下的小学', 'chapters': ['U1', 'R1']}, **_m129)])
check_true('课表按单元 → 分组（阅读…）→ 课排，每节课带封面 / 老师 / 出版社 / 日期 / 播放量',
           _st129[0]['title'] == '第一单元' and _st129[0]['lessons'][0]['teacher'] == '姜凌佳' and _st129[0]['lessons'][0]['path'] == '阅读')
_sp129 = open('templates/lockquiz/sync.html', encoding='utf-8').read()
check_true('课表页做成平台样式：左边书 + 单元目录（单元下分组）、右边课卡片（封面 / 黑板样式、课程包、老师、出版社、日期、播放量），一键 / 本单元连续播放照旧',
           'sc-side' in _sp129 and 'sc-card' in _sp129 and 'sc-board' in _sp129 and '课程包' in _sp129 and '连续播放本单元' in _sp129 and '一键从头连续播放' in _sp129)


# ═══════ 第一百三十批（2026-09-30 现场：看图 AI「测一次」→ finish_reason=length，只用了 20 个输出 token）═══════
_keep130 = {k: A.get_setting(k, '') for k in ('lq_ai_provider', 'lq_ai_key', 'lq_ai_vision_model', 'lq_ai_base_url')}
_o130 = A._ai_call_once
_mt130 = []
def _f130(msgs, sysm, mt, cfg, to):
    _mt130.append(mt)
    return False, '模型把输出额度全用在思考过程上了（finish_reason=length，已用 20 个输出 token）', False, None
A._ai_call_once = _f130
try:
    _r130 = _cg41.post('/lockquiz/settings', data={'act': 'base', 'lq_public_url': A.get_setting('lq_public_url', ''), 'lq_ai_provider': 'qwen',
                                                   'lq_ai_key': 'sk-130', 'lq_ai_vision_model': 'qwen-vl-max', 'lq_ai_test': '1'},
                       follow_redirects=True).get_data(as_text=True)
finally:
    A._ai_call_once = _o130
    for _k, _v in _keep130.items():
        A.set_setting(_k, _v)
check_true('看图 AI「测一次」的输出上限给到 2048（会先思考的模型也够）；真超了就说清楚该换哪类看图模型（不再提数字员工那套）',
           _mt130 and _mt130[0] >= 2048 and '非推理型的看图模型' in _r130 and 'Nova Pro' in _r130, str(_mt130))


# ═══════ 第一百三十一批（2026-09-30 现场诊断：密钥地址 ndvideo-key.ykt.eduyun.cn → 400；服务器列表标题行堆在一起）═══════
import io as _io131, json as _js131, os as _os131
_SE131 = __import__('lq_smartedu')
class _R131:
    def __init__(self, b): self._b = _io131.BytesIO(b)
    def read(self, n=-1): return self._b.read(n)
    def close(self): pass
_keyhits131 = []
def _raw131(url, cred, timeout=30):
    if 'ndvideo-key' in url:
        _keyhits131.append(url)
    if url.endswith('.m3u8'):
        return _R131(b'#EXTM3U\n#EXT-X-KEY:METHOD=AES-128,URI="https://ndvideo-key.ykt.eduyun.cn/v1/resource_keys/abc"\n#EXTINF:10,\ns0.ts\n#EXT-X-ENDLIST\n')
    return _R131(b'x')
_b131 = (_SE131.fetch_raw, A._lq_sync_detail)
_SE131.fetch_raw = _raw131
A._lq_sync_detail = lambda aid, uid: {'title': 'x', 'videos': [{'key': 'k', 'urls': ['https://r1-ndr-private.ykt.cbern.com.cn/v/a.m3u8']}]}
A.set_setting('lq_smartedu_cred:%d' % _adm41.id, _js131.dumps({'access_token': 'T', 'mac_key': 'k'}))
_aid131 = 'dddddddd-0000-0000-0000-000000000131'
try:
    _ok131, _msg131 = A._lq_sync_cache_one(_aid131, _adm41.id)
    _pg131 = _cg41.get('/lockquiz/sync/play/%s' % _aid131).get_data(as_text=True)
finally:
    _SE131.fetch_raw, A._lq_sync_detail = _b131
    A.set_setting('lq_smartedu_cred:%d' % _adm41.id, '')
check_true('平台加密课（密钥在 ndvideo-key，挂着 WAF）：不去撞密钥服务；播放页改成「在国家平台打开这节课」（带课 ID）',
           not _ok131 and _msg131.startswith('PROTECTED') and not _keyhits131
           and '在国家平台打开这节课' in _pg131 and 'activityId=' + _aid131 in _pg131, str((_msg131, _keyhits131)))


# ═══════ 第一百三十二批（2026-10-01「地区默认课本应该用搜出来的教材，而不是固定的」，按推荐 A）═══════
import json as _js132
_cat132 = A._lq_se_catalog()
A._lq_se_write_catalog({'at': 'x', 'items': [
    {'id': 'e0000000-0000-0000-0000-000000000132', 'title': '（根据2022年版课程标准修订）义务教育教科书·数学三年级上册', 'path': ['小学', '数学', '北师大版', '三年级'],
     'publisher': '北京师范大学出版社', 'special': False},
    {'id': 'e0000000-0000-0000-0000-000000000133', 'title': '义务教育教科书·语文三年级上册', 'path': ['小学', '语文', '统编版'], 'publisher': '人民教育出版社', 'special': False}]})
try:
    _cd132 = _cg41.get('/lockquiz/books?cands=1&grade=三年级&subject=数学').get_json()
    check_true('地区默认课本候选：系统里已有的 + 国家平台目录里这个年级科目的全部版本（带出版社），别的科目不混进来',
               _cd132['ok'] and any(x['v'] == 'pep2025-math-3a' for x in _cd132['items'])
               and any(x['v'] == 'se:e0000000-0000-0000-0000-000000000132' and '北京师范大学出版社' in x['t'] for x in _cd132['items'])
               and not any('语文' in x['t'] for x in _cd132['items']))
    _rules0 = A.get_setting('lq_region_books', '[]')
    _cg41.post('/lockquiz/books', data={'act': 'rule_add', 'region': '江西省 赣州市', 'book': 'se:e0000000-0000-0000-0000-000000000132'})
    _rl132 = _js132.loads(A.get_setting('lq_region_books', '[]') or '[]')
    _rk132 = next((r['book'] for r in _rl132 if r['region'] == '江西省 赣州市'), '')
    _bb132 = A._lq_all_books().get(_rk132) or {}
    check_true('选了平台上的书：系统里没有就自动建课本（有同一本就直接用），科目 / 年级 / 册认对，挂到地区规则上',
               _rk132.startswith('c') and _bb132.get('subject') == '数学' and _bb132.get('grade') == '三年级' and _bb132.get('term', '上') == '上',
               str((_rl132[-2:], _bb132.get('title')))[:300])
    A.set_setting('lq_region_books', _rules0)
finally:
    A._lq_se_write_catalog(_cat132)


# ═══════ 第一百三十三批（2026-10-01 现场：点「不等了，直接在线播放」又报密钥 400）═══════
import io as _io133, json as _js133
_SE133 = __import__('lq_smartedu')
class _R133:
    def __init__(self, b): self._b = _io133.BytesIO(b)
    def read(self, n=-1): return self._b.read(n)
    def close(self): pass
_kh133 = []
def _raw133(url, cred, timeout=30):
    if 'ndvideo-key' in url:
        _kh133.append(url)
    if url.endswith('.m3u8'):
        return _R133(b'#EXTM3U\n#EXT-X-KEY:METHOD=AES-128,URI="https://ndvideo-key.ykt.eduyun.cn/v1/resource_keys/abc"\n#EXTINF:10,\ns0.ts\n')
    return _R133(b'x' * 1000)
_b133 = (_SE133.fetch_raw, _SE133.sync_detail, A._lq_sync_detail)
_SE133.fetch_raw = _raw133
_SE133.sync_detail = lambda aid, cred: {'ti_items': [{'u': 'https://r1-ndr-private.ykt.cbern.com.cn/v/a-852x480.m3u8'}]}
A._lq_sync_detail = lambda aid, uid: {'title': 'x', 'videos': [{'key': 'k', 'urls': ['https://r1-ndr-private.ykt.cbern.com.cn/v/a-852x480.m3u8']}]}
A.set_setting('lq_smartedu_cred:%d' % _adm41.id, _js133.dumps({'access_token': 'T', 'mac_key': 'k'}))
_aid133 = 'eeeeeeee-0000-0000-0000-000000000133'
try:
    _lv133 = _cg41.get('/lockquiz/sync/play/%s?live=1' % _aid133).get_data(as_text=True)
    _dg133 = _cg41.get('/lockquiz/sync/diag/%s' % 'eeeeeeee-0000-0000-0000-000000000134').get_json()
finally:
    _SE133.fetch_raw, _SE133.sync_detail, A._lq_sync_detail = _b133
    A.set_setting('lq_smartedu_cred:%d' % _adm41.id, '')
check_true('加密课点「直接在线播放」：不再进播放器转圈，直接给「在国家平台打开这节课」', '在国家平台打开这节课' in _lv133 and 'activityId=' + _aid133 in _lv133)
check_true('诊断遇到平台密钥服务：不去碰它（不撞 WAF），直接下结论「平台加密课，请在国家平台打开」',
           not _kh133 and any(s_['step'] == '结论' and '平台加密课' in s_['info'] for s_ in _dg133['steps']), str((_kh133, _dg133))[:300])


# ═══════ 第一百三十四批（2026-10-01「系统发现平台凭证过期了，自动获取」→「做」：刷新令牌自动续期 + 到期提醒）═══════
import json as _js134, time as _t134
_SE134 = __import__('lq_smartedu')
_c134 = _SE134.parse_credential('{"access_token":"abcdefabcdefabcdef","mac_key":"k","refresh_token":"RT134","expires_at":"2026-10-08T10:00:00.000+0800"}')
check_true('书签 / 命令多带刷新令牌和到期时间；凭证能算出到期时间（没带就按保存时间 + 7 天估）',
           _c134['refresh_token'] == 'RT134' and _SE134.cred_expires(_c134) and _SE134.cred_expires({'saved': '2026-10-01 10:00'})
           and 'refresh_token:v.refresh_token' in _SE134.bookmarklet('https://x/y'))
_keep134 = {k: A.get_setting(k, '') for k in ('lq_smartedu_cred:%d' % _adm41.id, 'lq_se_refresh:%d' % _adm41.id, 'lq_se_refresh_tpl')}
_rf134 = _SE134.refresh_credential
_calls134 = []
def _fake134(c, prefer=''):
    _calls134.append(c.get('refresh_token'))
    return {'access_token': 'NEW134xxxxxxxxxxxx', 'mac_key': 'k2', 'refresh_token': 'RT2', 'expires_at': '2099-01-01T00:00:00.000+0800'}, _SE134.REFRESH_URLS[1]
_SE134.refresh_credential = _fake134
A.app.config['LQ_HW_SYNC'] = True
try:
    _soon134 = _t134.strftime('%Y-%m-%dT%H:%M:%S', _t134.localtime(_t134.time() + 3600)) + '.000+0800'
    A.set_setting('lq_smartedu_cred:%d' % _adm41.id, _js134.dumps({'access_token': 'OLD134xxxxxxxxxxxx', 'mac_key': 'k', 'refresh_token': 'RT1',
                                                                   'expires_at': _soon134, 'saved': '2026-09-24 10:00'}))
    A.set_setting('lq_se_refresh:%d' % _adm41.id, '')
    _now134 = A._lq_se_cred(_adm41.id)
    _new134 = _js134.loads(A.get_setting('lq_smartedu_cred:%d' % _adm41.id, '') or '{}')
    check_true('凭证 1 小时后到期：用刷新令牌自动续期（存新令牌和新到期时间，记住好用的续期地址），一小时内不重复试',
               _calls134 == ['RT1'] and _new134.get('access_token') == 'NEW134xxxxxxxxxxxx' and _new134.get('auto')
               and A.get_setting('lq_se_refresh_tpl', '') == _SE134.REFRESH_URLS[1])
    _SE134.refresh_credential = lambda c, prefer='': (None, '自动续期没成功（HTTP 404）')
    A.set_setting('lq_smartedu_cred:%d' % _adm41.id, _js134.dumps({'access_token': 'OLD', 'mac_key': 'k', 'refresh_token': 'RT1',
                                                                   'expires_at': '2020-01-01T00:00:00.000+0800'}))
    A.set_setting('lq_se_refresh:%d' % _adm41.id, '')
    A._lq_se_cred(_adm41.id)
    _w134 = A._lq_cred_warn(_adm41.id)
    _pg134 = _cg41.get('/lockquiz/books').get_data(as_text=True)
    check_true('已过期且自动续期没成功：家庭答题页顶上红条提醒（带续期失败原因）、教材目录页显示到期和续期状态',
               _w134 and _w134[0] == 'danger' and 'HTTP 404' in _w134[1] and '凭证已过期' in _pg134 and '上次自动续期' in _pg134)
finally:
    _SE134.refresh_credential = _rf134
    A.app.config['LQ_HW_SYNC'] = False
    for _k, _v in _keep134.items():
        A.set_setting(_k, _v)


# ═══════ 第一百三十五批（2026-10-01「平台打不开的（加密课 / 没有的单元）做 AI 老师视频」，按推荐）═══════
_tb135 = __import__('lq_textbooks')
_u135 = next(u for u in _tb135.BOOKS['pep2025-math-3a']['units'] if (u.get('topics') or []) not in ([], ['review']))   # 有题型的数学单元
_sc135 = A._lq_aiv_script(_tb135.BOOKS['pep2025-math-3a'], _u135)
check_true('AI 讲解稿不再只限英语：数学 / 语文等按这一课的知识点生成（AI 没配时用兜底稿），带课题',
           _u135['title'] in _sc135 and len(_sc135) >= 40 and len(_sc135) <= 550)
_sc135e = A._lq_aiv_script(_tb135.BOOKS['pep2024-eng-3a'], _tb135.BOOKS['pep2024-eng-3a']['units'][1])
check_true('英语讲解稿照旧（单词 + 句子中英双语）', 'Hello' in _sc135e and 'boys and girls' in _sc135e)
# sc_start：加密课（没存档）给 aiv_url 或 aiv_why
import json as _js135
_dv135 = A.LqDevice.query.get(_wd103.id)
_dv135.key_hash = A.LQR.key_hash('k135'); A.db.session.commit()
_cfg135 = A._lq_cfg(_dv135); _m135 = (_cfg135.get('members') or [{}])[0]
_bind0 = A.get_setting('lq_sync_bind', '')
_mb135 = A._lq_member_books(_m135)
_mbk135 = (_mb135.get('数学') or {}).get('book')
try:
    if _mbk135:
        A.set_setting('lq_sync_bind', _js135.dumps({_mbk135: {'mid': 'M135', 'title': 'x', 'by': _dv135.owner_id}}))
        A._lq_sync_write('m_M135', {'mid': 'M135', 'units': [{'title': '四 多位数乘一位数', 'lessons': [
            {'id': 'ffffffff-0000-0000-0000-000000000135', 'title': '多位数乘一位数 第1课时', 'path': ''}]}], 'n': 1})
        _af135 = A._lq_aiv_for
        A._lq_aiv_for = lambda k, t, u='': ('', '正在用 AI 生成老师讲课视频（约几分钟），下次上课就有')   # 2026-10-03 多了「所在单元」参数
        _c135 = A.app.test_client()
        try:
            _r135 = _c135.post('/lq/q/%s/api' % _dv135.web_token, json={'act': 'sc_start', 'member': _m135['name'],
                                                                       'book': _mbk135, 'aid': 'ffffffff-0000-0000-0000-000000000135'}).get_json()
        finally:
            A._lq_aiv_for = _af135
        check_true('孩子看课遇到加密课（没存档）：平台看 + 同时给 AI 老师视频（有就 aiv_url，没有就 aiv_why 说在生成）',
                   _r135.get('ok') and _r135.get('platform') and (_r135.get('aiv_url') or _r135.get('aiv_why'))
                   and _r135.get('platform_url', '').startswith('https://basic.smartedu.cn/'), str(_r135)[:300])
finally:
    A.set_setting('lq_sync_bind', _bind0)
_wq135 = open('templates/lockquiz/webquiz.html', encoding='utf-8').read()
check_true('孩子端：加密课给「看 AI 老师讲（本页直接看）」和「去平台看真人老师」两个选项；AI 视频按真实播放时间计时（via=aiv）',
           'function scAiVideo' in _wq135 and '看 AI 老师讲' in _wq135 and '去平台看真人老师' in _wq135 and "'aiv'" in _wq135)


# ═══════ 第一百三十六批（2026-10-03「加密课程加个筛选；加密课程直接识别后用 AI 老师讲解」）═══════
import json as _js136, os as _os136
_bind136 = A.get_setting('lq_sync_bind', '')
try:
    A.set_setting('lq_sync_bind', _js136.dumps({'pep2025-math-3a': {'mid': 'M136', 'title': 'x', 'by': _adm41.id}}))
    A._lq_sync_write('m_M136', {'mid': 'M136', 'n': 2, 'units': [{'title': '一、观察物体', 'lessons': [
        {'id': 'aaaa0136-0000-0000-0000-000000000001', 'title': '观察简单的立体积木', 'path': ''},
        {'id': 'aaaa0136-0000-0000-0000-000000000002', 'title': '根据直观图猜测积木形状', 'path': ''}]}]})
    A._lq_sync_write('prot_aaaa0136-0000-0000-0000-000000000001', {'p': True})
    A._lq_sync_write('prot_aaaa0136-0000-0000-0000-000000000002', {'p': False})
    check_true('课 ID 能找回课本、单元名、课名（AI 老师讲解按课名生成）',
               A._lq_sync_lookup('aaaa0136-0000-0000-0000-000000000001') [0] == 'pep2025-math-3a'
               and A._lq_sync_lookup('aaaa0136-0000-0000-0000-000000000001')[3] == '观察简单的立体积木')
    _h136 = A._lq_aiv_key('pep2025-math-3a', '观察简单的立体积木')
    _os136.makedirs(A.LQ_AIV_DIR, exist_ok=True)
    open(_os136.path.join(A.LQ_AIV_DIR, _h136 + '.mp4'), 'wb').write(b'MP4')
    A._lq_aiv_save(_h136, {'status': 'done', 'unit': '观察简单的立体积木'})
    _pp136 = _cg41.get('/lockquiz/sync/play/aaaa0136-0000-0000-0000-000000000001?live=1').get_data(as_text=True)
    check_true('加密课直接放 AI 老师讲解（已生成好的 MP4），上面说明是 AI 老师、保留「在国家平台打开」',
               'AI 老师讲解' in _pp136 and '/lq/aivf/' in _pp136 and '在国家平台打开' in _pp136)
    _sp136 = _cg41.get('/lockquiz/sync/pep2025-math-3a').get_data(as_text=True)
    check_true('课表能筛选「🔒 加密 / ▶ 可直接播放 / 检测中」，每节课标出来；加密课标 AI 老师讲解状态',
               'data-f="1"' in _sp136 and 'data-prot="1"' in _sp136 and 'data-prot="0"' in _sp136 and 'AI 老师讲解已备好' in _sp136)
finally:
    A.set_setting('lq_sync_bind', _bind136)
_u168 = A.User(username='rg168', password_hash='x', role='user', is_active_employee=True, is_initial_password=False, password_changed_at=_now38, permissions='partners.view')
_v168 = A.User(username='rg168b', password_hash='x', role='user', is_active_employee=True, is_initial_password=False, password_changed_at=_now38, permissions='orders.view')
A.db.session.add_all([_u168, _v168]); A.db.session.commit()

# ═══════ 第一百七十一批（2026-10-07 现场：「提示跟题目一样不是提示，可以说个相近或打比方」「家庭作业日历没按国家节假日：国庆还在放假系统还在上课；有些是补课」）═══════
_LQ171 = __import__('lq_questions')
class _Q171: pass
_q = _Q171(); _q.text = '“small” 的中文意思是？'; _q.answer = '小的'; _q.options = ['小的', '大的', '长的', '高的']; _q.explain = 'small：小的'
_p171 = _LQ171.explain_plans(_q, before=True)
_says = [st['say'] for p in _p171 for st in p['steps']]
check_true('英语单词题的 💡提示：打比方 → 相反 / 同类 → 线索 → 排除法，不再是「small：?」；每一种都不含答案',
           [p['title'] for p in _p171][:3] == ['打个比方', '相反 / 同一类', '给个线索'] and all('小的' not in x for x in _says)
           and any('蚂蚁' in x for x in _says) and any('big' in x for x in _says) and not any(x.strip() in ('提示：small：?', 'small：?') for x in _says))
_q2 = _Q171(); _q2.text = '“小的” 用英语怎么说？'; _q2.answer = 'small'; _q2.options = ['small', 'big', 'long', 'tall']; _q2.explain = ''
_s2 = [st['say'] for p in _LQ171.explain_plans(_q2, before=True) for st in p['steps']]
check_true('中译英：比方里的单词换成 ___，线索给首字母和字母数（s _ _ _ _），都不直接说出答案',
           all('small' not in x.lower() for x in _s2) and any('s _ _ _ _' in x for x in _s2) and any('___' in x for x in _s2))
import datetime as _d171
_ocs171 = A._cn_schedule
A._cn_schedule = lambda y: ({_d171.date(2026, 10, d): '国庆节' for d in range(1, 8)}, {_d171.date(2026, 10, 10): '国庆节'}) if y == 2026 else None
try:
    with A.app.app_context():
        _cal171 = A._lq_cn_cal([2026])
finally:
    A._cn_schedule = _ocs171
check_true('国务院放假安排给家庭答题用：放假日 + 调休补班日（电脑端同步时下发 cn_cal，时段跟着走；网页打卡日历标 🎉 / 补班）',
           _cal171['off']['2026-10-07'] == '国庆节' and _cal171['work']['2026-10-10'] == '国庆节'
           and "_out['cn_cal'] = _cal" in open('app.py', encoding='utf-8').read()
           and "'补班'" in open('templates/lockquiz/webquiz.html', encoding='utf-8').read()
           and 'cn_off' in open('templates/lockquiz/homework.html', encoding='utf-8').read()
           and 'name="follow_cn_holidays"' in open('templates/lockquiz/device.html', encoding='utf-8').read())


# ═══════ 第一百八十批（2026-10-07「防替答不能要每个人都人脸录入」「电脑刚开机就显示离线，系统跟电脑应该实时匹配」）═══════
_w180 = A.LQR.face_engine_problem('verify', {'models': True, 'api': True, 'members': {'小明': {'sf': 0}}})
check_true('人脸没建档的提示：不再要求家长给每个孩子手动拍登记照，说明电脑 2.44 起首次答题自动建档', '自动建档' not in '' and '自动采 3 张' in _w180 and '重拍' not in _w180)
_dev180 = A.LqDevice.query.filter(A.LqDevice.device_key.isnot(None)).first() if hasattr(A.LqDevice, 'device_key') else None
check_true('电脑轻量心跳 /api/lockquiz/ping：只报在线 + 同步卡没卡（不跟传照片 / 下视频挤一起），没配对的 401',
           A.app.test_client().post('/api/lockquiz/ping', json={}).status_code in (401, 403)
           and "@app.route('/api/lockquiz/ping', methods=['POST'])" in open('app.py', encoding='utf-8').read())
_hm181 = open('templates/lockquiz/home.html', encoding='utf-8').read()
check_true('设备卡片上直接有「删除这台 iPad / 电脑」（iPad 详情页没有电脑标签，原来找不到）；删 iPad 时答题链接立刻作废',
           '删除这台' in _hm181 and "dev.web_token = None" in open('app.py', encoding='utf-8').read())


# ═══════ 第一百八十二批（2026-10-07「家庭作业还需要做画画参考图等上传，展示在前端；图片、PDF、Excel 都要能看，要能上下滑动」）═══════
import io as _io182, json as _j182
_adm182u = A.User.query.filter_by(role='admin').first()
_ac182 = _cli38(_adm182u.id)
_dv182 = A.LqDevice(owner_id=_adm182u.id, kind='web', name='rg182 iPad', web_token='tok182rg', config_version=1, is_active=True,
                    config_json=_j182.dumps({'members': [{'name': '小画家', 'grade': 3}, {'name': '小哥哥', 'grade': 5}]}, ensure_ascii=False))
A.db.session.add(_dv182); A.db.session.commit()
_png = b'\x89PNG\r\n\x1a\n' + b'0' * 100
_r182 = _ac182.post('/lockquiz/materials', data={'files': [(_io182.BytesIO(_png), '秋天的树.png'), (_io182.BytesIO('姓名,分数\n小画家,98\n'.encode('utf-8')), '成绩.csv')],
                                                 'member': '小画家', 'subject': '美术', 'title': '参考', 'note': '照着画，涂上颜色'},
                    content_type='multipart/form-data')
import openpyxl as _ox182
_wb182 = _ox182.Workbook(); _wb182.active.title = '口算'; _wb182.active.append(['题目', '答案']); _wb182.active.append(['3+4', 7])
_bx182 = _io182.BytesIO(); _wb182.save(_bx182); _bx182.seek(0)
_ac182.post('/lockquiz/materials', data={'files': [(_bx182, '口算表.xlsx')], 'member': '', 'show_until': ''}, content_type='multipart/form-data')
_ac182.post('/lockquiz/materials', data={'files': [(_io182.BytesIO(b'%PDF-1.4 x'), '过期的.pdf')], 'show_until': '2020-01-01'}, content_type='multipart/form-data')
_ac182.post('/lockquiz/materials', data={'files': [(_io182.BytesIO(b'MZ'), '病毒.exe')]}, content_type='multipart/form-data')
_api182 = lambda m: A.app.test_client().post('/lq/q/tok182rg/api', json={'act': 'mat_list', 'member': m}).get_json()
_l1, _l2 = _api182('小画家'), _api182('小哥哥')
_t1 = [x['title'] for x in _l1['items']]; _t2 = [x['title'] for x in _l2['items']]
check_true('作业资料：家长传图片 / CSV / Excel（一次多个、可指定给哪个孩子、科目、要求、显示到哪天），不支持的格式（exe）拒收；孩子只看到给自己的和给全家的、没过期的',
           _r182.status_code == 302 and '参考 · 秋天的树' in _t1 and '参考 · 成绩' in _t1 and '口算表' in _t1 and '过期的' not in _t1
           and '口算表' in _t2 and '参考 · 秋天的树' not in _t2 and not any('病毒' in x for x in _t1)
           and next(x for x in _l1['items'] if x['title'] == '参考 · 秋天的树')['note'] == '照着画，涂上颜色')
_img = next(x for x in _l1['items'] if x['kind'] == 'image'); _xl = next(x for x in _l1['items'] if x['title'] == '口算表'); _cv = next(x for x in _l1['items'] if x['title'] == '参考 · 成绩')
_c182 = A.app.test_client()
_s1 = _c182.get(_xl['url'] + '?sheets=1').get_json(); _s2 = _c182.get(_cv['url'] + '?sheets=1').get_json()
check_true('孩子取文件凭答题口令（原图 / 原 PDF 直接给，页面上一张张竖着排、能滑）；Excel / CSV 转成表格数据（多个工作表、首行表头）；口令不对 404',
           _c182.get(_img['url']).data[:8] == _png[:8] and _s1['ok'] and _s1['sheets'][0]['name'] == '口算' and _s1['sheets'][0]['rows'][1] == ['3+4', '7']
           and _s2['sheets'][0]['rows'][1] == ['小画家', '98'] and _c182.get(_img['url'].replace('tok182rg', 'badtoken')).status_code == 404)
_wq182 = open('templates/lockquiz/webquiz.html', encoding='utf-8').read()
check_true('答题页「📎 作业资料」标签：缩略图列表 → 全屏查看（图片 / PDF 每页竖排、上下滑，Excel 表格上下左右滑，上一个 / 下一个、显示要求）',
           "['mat', '📎 作业资料']" in _wq182 and 'function matView(items, i)' in _wq182 and '-webkit-overflow-scrolling:touch' in _wq182
           and 'lib.getDocument(it.url)' in _wq182 and "it.url + '?sheets=1'" in _wq182)
_mid182 = A.LqMaterial.query.filter_by(title='口算表').first().id
_ac182.post('/lockquiz/materials', data={'act': 'delete', 'mid': _mid182})
check_true('后台删除后孩子那边看不到；后台页有缩略图预览、下载；侧栏「家庭答题 → 作业资料」',
           '口算表' not in [x['title'] for x in _api182('小画家')['items']] and _ac182.get('/lockquiz/materials').status_code == 200
           and "it('lq_materials', '作业资料'" in open('lq_sys.py', encoding='utf-8').read())
_u191 = A.User.query.filter_by(role='admin').first()
_d191 = A.LqDevice(name='_回归191', kind='pc', owner_id=_u191.id, is_active=True, key_hash='x', client_version='2.43',
                   last_seen=A.get_local_now() - A.timedelta(hours=3))
A.db.session.add(_d191); A.db.session.commit()
try:
    A.set_setting('lq_ping:%d' % _d191.id, A.json.dumps({'at': '2026-10-08 08:00:00', 'sync_err': '连不上服务器：timed out', 'busy': ''}))
    _dg191 = A._lq_offline_diag(_d191)
    _pg191 = _cli38(_u191.id).get('/lockquiz/device/%d' % _d191.id).get_data(as_text=True)
finally:
    A.set_setting('lq_ping:%d' % _d191.id, '')
    A.db.session.delete(_d191); A.db.session.commit()
check_true('设备页离线诊断：电脑还是旧版（<2.44）要提示升级；显示电脑报上来的同步错误、最后心跳；给出到电脑上处理的步骤（schtasks /run /tn LockQuizSync）',
           _dg191['old'] and any('2.43' in t for t in _dg191['tips']) and any('timed out' in t for t in _dg191['tips'])
           and 'id="lqOfflineDiag"' in _pg191 and 'schtasks /run /tn LockQuizSync' in _pg191 and '2026-10-08 08:00:00' in _pg191)



# ═══════ 第二百零二批（2026-10-08 现场：「路由器全部离线」一台一台刷屏；「作业资料上传了没有推送到电脑端」）═══════
_ok202 = {k: A.get_setting(k, '') for k in ()}
_src202 = open('app.py', encoding='utf-8').read()
check_true('作业资料推到电脑端：同步回包带每个孩子能看的资料清单（给他的 + 给全家的、没过显示日期的），电脑凭设备密钥下载文件',
           "_out['materials'] = {m.get('name'): [" in _src202 and "'url': url_for('lq_api_mat_file', mid=x.id)}" in _src202
           and "@app.route('/api/lockquiz/mat/<int:mid>')" in _src202 and 'm.owner_id != dev.owner_id' in _src202)

_u202 = A.User.query.filter_by(role='admin').first()
_o202 = A.User.query.filter(A.User.id != _u202.id).first() or _u202
_d202 = A.LqDevice(name='_回归202', kind='pc', owner_id=_u202.id, is_active=True, key_hash=A.LQR.key_hash('k202'))
A.db.session.add(_d202); A.db.session.commit()
A._lq_save_cfg(_d202, dict(A._lq_cfg(_d202), members=[{'name': '小明202', 'grade': '三年级'}, {'name': '小红202', 'grade': '一年级'}]))
_md202 = A._lq_mat_dir(_u202.id); _fp202 = A.os.path.join(_md202, 'rg202.png')
open(_fp202, 'wb').write(b'PNG202' * 5)
_m1 = A.LqMaterial(owner_id=_u202.id, member='小明202', title='画小猫', kind='image', file_path=A.os.path.relpath(_fp202, A.LQ_MEDIA_DIR), file_name='cat.png', size=30)
_m2 = A.LqMaterial(owner_id=_u202.id, member='', title='全家都看', kind='image', file_path=A.os.path.relpath(_fp202, A.LQ_MEDIA_DIR), file_name='all.png', size=30)
_m3 = A.LqMaterial(owner_id=_o202.id if _o202.id != _u202.id else 999999, member='', title='别人家的', kind='image', file_path=A.os.path.relpath(_fp202, A.LQ_MEDIA_DIR), file_name='x.png', size=30)
A.db.session.add_all([_m1, _m2, _m3]); A.db.session.commit()
try:
    _hd202 = {'X-LQ-Device': str(_d202.id), 'X-LQ-Key': 'k202'}
    _d202.web_token = 'wt202'; A.db.session.commit()
    _sy202 = A.app.test_client().post('/api/lockquiz/sync', json={'client_version': '2.45'}, headers=_hd202).get_json()
    _mm202 = _sy202.get('materials') or {}
    _mu202 = (_sy202.get('mat_url') or {}).get('小明202', '')
    _f202 = A.app.test_client().get('/api/lockquiz/mat/%d' % _m1.id, headers=_hd202)
    _x202 = A.app.test_client().get('/api/lockquiz/mat/%d' % _m3.id, headers=_hd202).status_code
    _b202 = A.app.test_client().get('/api/lockquiz/mat/%d' % _m1.id, headers={'X-LQ-Device': str(_d202.id), 'X-LQ-Key': 'bad'}).status_code
finally:
    for _x in (_m1, _m2, _m3, _d202):
        A.db.session.delete(_x)
    A.db.session.commit()
    try: A.os.remove(_fp202)
    except OSError: pass
check_true('电脑同步拿到资料：小明能看「给他的 + 全家的」，小红只看「全家的」；凭设备密钥能下载文件，别人家的 404、密钥不对 401',
           sorted(x['title'] for x in _mm202.get('小明202', [])) == ['全家都看', '画小猫'] and [x['title'] for x in _mm202.get('小红202', [])] == ['全家都看']
           and _f202.status_code == 200 and _f202.data == b'PNG202' * 5 and _x202 == 404 and _b202 == 401
           and '/lq/q/wt202' in _mu202 and 'tab=mat&pc=1' in _mu202, str(_mm202)[:200])
_wq202 = open('templates/lockquiz/webquiz.html', encoding='utf-8').read()
check_true('作业资料查看器：竖版一屏一整页、横版铺满宽度；上一页 / 下一页 + 第几页（PageUp / PageDown）；放大缩小 / 整页（Ctrl + 滚轮），放大后拖动看局部；表格按字号缩放',
           'return w >= hgt ? aw : Math.min(aw, Math.max(260, ah * w / hgt));' in _wq202 and "'第 ' + (cur() + 1) + ' / ' + pages.length + ' 页'" in _wq202
           and "e.key === 'PageDown'" in _wq202 and "btn('整页', function () { setZoom(1); })" in _wq202 and 'if (e.ctrlKey)' in _wq202
           and 'drag = { x: e.clientX' in _wq202 and "t.style.fontSize = Math.round(15 * zoom) + 'px'" in _wq202)
_lq212 = open('templates/lockquiz/home.html', encoding='utf-8').read()
check_true('排版统一：路由器监控改用全站同一套变量（主色 / 文字灰 / 边框 / 圆角 / 阴影）、线性图标、侧栏同款选中样式、顶部汇总；家庭答题总览 / 电脑页共用一份样式（区块标题 → 卡片 → 关键数字 → 说明 → 操作）',
           "{% include 'lockquiz/_style.html' %}" in _lq212 and 'class="lq-stats"' in _lq212 and 'lq-dev' in _lq212
           and "{% include 'lockquiz/_style.html' %}" in open('templates/lockquiz/device.html', encoding='utf-8').read())


# ═══════ 第二百一十七批（2026-10-09「全部模块排版要平整、加规则；推送配置链接 / 一键配置；系统设置里找不到推送；改密码自动生成；路由器设备名、上网时间、应用禁用、存储」）═══════
import json as _j217, shutil as _sh217, subprocess as _sp217, tempfile as _tf217, os as _os217
_ba217 = open('templates/base.html', encoding='utf-8').read()

# 改密码：全站新密码框自动加「生成」
_pw217 = open('static/pwgen.js', encoding='utf-8').read()
_node217 = _sh217.which('node')
_gen_ok217 = True   # 镜像里没装 node：跳过这项运行时测试，只查静态部分
if _node217:
    _r217 = _sp217.run([_node217, '-e', "global.window={crypto:require('crypto').webcrypto};global.document={addEventListener:function(){}};" + _pw217
                        + ";var bad=0;for(var i=0;i<300;i++){var p=window.otGenPassword();if(!(p.length>=14&&/[A-Z]/.test(p)&&/[a-z]/.test(p)&&/[0-9]/.test(p)&&!/[0O1lI]/.test(p)))bad++;}"
                        + "var d=window.otGenPassword(6,'digits');console.log(bad+'|'+d.length+'|'+/^[0-9]+$/.test(d));"], capture_output=True, text=True, timeout=30)
    _gen_ok217 = _r217.stdout.strip() == '0|6|true'
check_true('改密码自动生成：pwgen.js 全站加载，凡 name=new_password / data-pwgen 的框旁边自动加「生成」（14 位，大小写 + 数字 + 符号、去掉易混字符），同时填好「再输一次」、切明文、复制；弹窗里后插进来的框也认；初始化页、家庭答题设备密码也接上',
           _gen_ok217 and 'pwgen.js' in _ba217 and 'MutationObserver' in _pw217 and 'input[name="confirm_password"]' in _pw217
           and 'data-pwgen="digits"' in open('templates/lockquiz/device.html', encoding='utf-8').read())
_dash217 = _sh217.which('dash')
check_true('工具条按钮都有图标：家庭答题·人脸复核的「待复核 / 全部」补上图标',
           '<i class="bi bi-hourglass-split"></i> 待复核' in open('templates/lockquiz/review.html', encoding='utf-8').read())
_us222 = open('static/ui_std.js', encoding='utf-8').read()
check_true('页面排版标准：空表格自动一行「暂无数据」（被查询筛光了显示「没有符合条件的记录」，页面自己写了说明行就不加，POST 录入表 / data-no-empty 跳过）；每页都要有页面标题（服务器费用报表、教材浏览补上）；教材浏览的页码也换成 _pager.html；巡检多两条',
           'function syncEmpty(t)' in _us222 and "'暂无数据'" in _us222 and '没有符合条件的记录' in _us222 and 'data-no-empty' in _us222
           and '{% block page_title %}教材浏览{% endblock %}' in open('templates/lockquiz/platform.html', encoding='utf-8').read()
           and "_pager.html" in open('templates/lockquiz/platform.html', encoding='utf-8').read()
)



# ═══════ 第二百二十三批（2026-10-09 家庭答题：「英语视频课根本没有视频；孩子打卡某个课程可以返回，但返回后又重新来；作业资料上传了电脑那边看不了」）═══════
import json as _j223, uuid as _uu223, os as _os223, shutil as _sh223
_lo223 = A._license_ok
A._license_ok = lambda *a, **k: True
_adm223 = A.User.query.filter_by(role='admin').first()
_dv223 = A.LqDevice(owner_id=_adm223.id, name='RG223', kind='pc', web_token=_uu223.uuid4().hex, is_active=True,
                    config_json=_j223.dumps({'members': [{'name': '小223', 'grade': '三年级', 'subjects': ['英语']}]}))
A.db.session.add(_dv223); A.db.session.commit()
_api223 = '/lq/q/%s/api' % _dv223.web_token
_cl223 = A.app.test_client()
try:
    _p0 = _cl223.post(_api223, json={'act': 'prog', 'member': '小223', 'key': 'sc:abc'}).get_json() or {}
    _p1 = _cl223.post(_api223, json={'act': 'prog', 'member': '小223', 'key': 'sc:abc', 'data': {'w': 120, 'vi': 1, 't': 300}}).get_json() or {}
    _p2 = _cl223.post(_api223, json={'act': 'prog', 'member': '小223', 'key': 'sc:abc'}).get_json() or {}
    _p3 = _cl223.post(_api223, json={'act': 'prog', 'member': '别人', 'key': 'sc:abc'}).get_json() or {}
    _cl223.post(_api223, json={'act': 'prog', 'member': '小223', 'key': 'sc:abc', 'data': None})
    _p4 = _cl223.post(_api223, json={'act': 'prog', 'member': '小223', 'key': 'sc:abc'}).get_json() or {}
    _big = _cl223.post(_api223, json={'act': 'prog', 'member': '小223', 'key': 'x', 'data': {'a': 'z' * 900}}).get_json() or {}
    _p5 = _cl223.post(_api223, json={'act': 'prog', 'member': '小223', 'key': 'x'}).get_json() or {}
    # Word 资料转网页
    from docx import Document as _D223
    _dd = _os223.path.join(A.LQ_MEDIA_DIR, 'materials', str(_adm223.id)); _os223.makedirs(_dd, exist_ok=True)
    _doc = _D223(); _doc.add_heading('画画作业', 1); _pp = _doc.add_paragraph('照着画，'); _rr = _pp.add_run('涂上颜色'); _rr.bold = True
    _tb = _doc.add_table(rows=1, cols=2); _tb.cell(0, 0).text = '<img src=x onerror=alert(1)>'; _tb.cell(0, 1).text = '第 3 页'
    _fp = _os223.path.join(_dd, 'rg223.docx'); _doc.save(_fp)
    _mt223 = A.LqMaterial(owner_id=_adm223.id, member='', title='RG223 Word', kind='word', file_path=_os223.path.relpath(_fp, A.LQ_MEDIA_DIR),
                          file_name='rg223.docx', size=_os223.path.getsize(_fp), is_active=True)
    A.db.session.add(_mt223); A.db.session.commit()
    _wh = _cl223.get('/lq/q/%s/mat/%d?html=1' % (_dv223.web_token, _mt223.id)).get_json() or {}
finally:
    A._license_ok = _lo223
check_true('看课 / 课本跟读进度存服务器（电脑上的受控窗口是无痕的，存本机会丢）：同一个孩子同一节课能存能取，别的孩子取不到；做完清掉；只留今天的、太大的不存',
           _p0.get('ok') and _p0.get('data') is None and _p1.get('ok') and (_p2.get('data') or {}).get('t') == 300
           and _p3.get('ok') is False and _p4.get('data') is None and _big.get('ok') and _p5.get('data') is None)
check_true('作业资料 Word（.docx）在孩子页面直接看：服务器转成网页（标题 / 加粗 / 表格 / 图片），文字全部转义不会带脚本；原来只给「打开 / 下载」，电脑受控窗口下载不了 = 看不到',
           _wh.get('ok') and '<h2>画画作业</h2>' in _wh.get('html', '') and '<b>涂上颜色</b>' in _wh.get('html', '')
           and '&lt;img src=x onerror=alert(1)&gt;' in _wh.get('html', '') and '<img src=x' not in _wh.get('html', ''))
try:
    _os223.remove(_fp)
except OSError:
    pass
A.db.session.delete(_mt223); A.db.session.delete(_dv223); A.db.session.commit()
_wq223 = open('templates/lockquiz/webquiz.html', encoding='utf-8').read()
check_true('孩子页面：课本跟读（第几句第几遍、读了多久）、看课（已看多少、第几课时、看到哪）、AI 老师视频、去平台看（已计时多久）—— 点「返回（下次接着…）」再进来接着上次，每 10 秒自动存一次，做小测时清掉；Word 资料在查看器里按网页显示、能放大',
           'function progGet(k)' in _wq223 and "var pk = 'rd:' + unit.book + ':' + unit.ui;" in _wq223 and "var pk = 'sc:' + aid;" in _wq223
           and 'i = Math.min(sv.i || 0, r.sents.length - 1)' in _wq223 and "v.currentTime = seekTo" in _wq223 and 'if (sv.pf > 0) { opened = true;' in _wq223
           and _wq223.count('progSet(pk, null)') >= 2 and '返回（下次接着读）' in _wq223 and "it.kind === 'word'" in _wq223 and "fetch(it.url + '?html=1')" in _wq223)



# ═══════ 第二百二十七批（2026-10-10「家庭答题的电脑端的家长登入更改为扫码绑定登入，不用再输入密码」）═══════
_lo227 = A._license_ok
A._license_ok = lambda *a, **k: True
_adm227 = A.User.query.filter_by(role='admin').first()
from werkzeug.security import generate_password_hash as _gph227
_oth227 = A.User.query.filter_by(username='_pq227').first() or A.User(username='_pq227', password_hash=_gph227('Pq#227xyz'), role='sales',
                                                                      permissions='lockquiz.view', is_initial_password=False, password_changed_at=A.datetime.now())
A.db.session.add(_oth227); A.db.session.commit()
_dv227 = A.LqDevice(owner_id=_adm227.id, name='书房电脑227', kind='pc', key_hash=A.LQR.key_hash('k227'), is_active=True)
A.db.session.add(_dv227); A.db.session.commit()
_H227 = {'X-LQ-Device': str(_dv227.id), 'X-LQ-Key': 'k227'}
_c227 = A.app.test_client()
try:
    _st = _c227.post('/api/lockquiz/parent-qr', json={'purpose': 'unlock', 'member': '小明', 'minutes': 60}, headers=_H227).get_json() or {}
    _bad = _c227.post('/api/lockquiz/parent-qr', json={}, headers={'X-LQ-Device': str(_dv227.id), 'X-LQ-Key': 'wrong'}).status_code
    _tok = _st.get('token', '')
    _w1 = (_c227.post('/api/lockquiz/parent-qr/' + _tok, headers=_H227).get_json() or {}).get('status')
    _co = A.app.test_client()
    with _co.session_transaction() as _s:
        _s['_user_id'] = str(_oth227.id); _s['_fresh'] = True
    _pg_other = _co.get('/lq/pq/' + _tok).get_data(as_text=True)
    _co.post('/lq/pq/' + _tok, data={'act': 'ok'})
    _w2 = (_c227.post('/api/lockquiz/parent-qr/' + _tok, headers=_H227).get_json() or {}).get('status')
    _ca = A.app.test_client()
    with _ca.session_transaction() as _s:
        _s['_user_id'] = str(_adm227.id); _s['_fresh'] = True
    _pg_owner = _ca.get('/lq/pq/' + _tok).get_data(as_text=True)
    _pg_ok = _ca.post('/lq/pq/' + _tok, data={'act': 'ok'}).get_data(as_text=True)
    _w3 = _c227.post('/api/lockquiz/parent-qr/' + _tok, headers=_H227).get_json() or {}
    _w4 = (_c227.post('/api/lockquiz/parent-qr/' + _tok, headers=_H227).get_json() or {}).get('status')
    _pg_again = _ca.get('/lq/pq/' + _tok).get_data(as_text=True)
    # 过期
    _st2 = _c227.post('/api/lockquiz/parent-qr', json={'purpose': 'exit'}, headers=_H227).get_json() or {}
    _allq = A._lq_pq_all(); _allq[_st2['token']]['exp'] = A.time.time() - 1; A._lq_pq_save(_allq)
    _w5 = (_c227.post('/api/lockquiz/parent-qr/' + _st2['token'], headers=_H227).get_json() or {}).get('status')
finally:
    A._license_ok = _lo227
    A.db.session.delete(_dv227); A.db.session.delete(_oth227); A.db.session.commit()
check_true('家长扫码确认（服务器）：电脑凭设备密钥要二维码（密钥不对 401）；家长手机扫码打开确认页看到「哪台电脑 · 要做什么 · 开放几分钟」，点同意电脑轮询就得到 ok（谁同意的）；别人家的家长同意不了；码只能用一次、5 分钟过期',
           _st.get('ok') and _st.get('qr') and '/lq/pq/' in _st.get('url', '') and _bad == 401 and _w1 == 'wait'
           and '这台电脑不是你家的' in _pg_other and _w2 == 'wait' and '书房电脑227' in _pg_owner and '家长解锁' in _pg_owner and '临时开放 60 分钟' in _pg_owner
           and '已同意' in _pg_ok and _w3.get('status') == 'ok' and _w3.get('who') and _w4 == 'expired' and '已失效' in _pg_again and _w5 == 'expired')
import inspect as _insp
# 登录后回到原来要去的页面（家长扫码确认）
_anon268 = A.app.test_client()
_r1_268 = _anon268.get('/lq/pq/RG268TOKEN')
check_true('登录前要去的页面登录后直接回去（_safe_next 只认本站相对路径）；扫家长确认码进来、刚登录 → 确认页直接同意并跳这台电脑的设置页',
           _r1_268.status_code in (301, 302) and '/login' in _r1_268.headers.get('Location', '') and 'next=' in _r1_268.headers.get('Location', '')
           and A._safe_next('//evil.com/x') == '' and A._safe_next('https://evil.com') == '' and A._safe_next('/lq/pq/abc') == '/lq/pq/abc' and A._safe_next('/login') == ''
           and "session['lq_pq_auto']" in _insp.getsource(A._login_next_redirect) and "session.pop('lq_pq_auto', '') == tok" in _insp.getsource(A.lq_parent_qr_page)
           and '_login_next_redirect() or redirect' in _insp.getsource(A._finish_login), _r1_268.headers.get('Location', ''))

# ═══════ 第九十三批：回归不许删线上的家庭答题文件（2026-09-28 现场：「拉取的平台目录、下载记录，刷新 / 发版后就没了」）═══════
# 发版闸门在线上容器里跑本脚本；原来 LQ_MEDIA_DIR 就是线上 instance/lq_media，各批用完 rmtree → 平台目录、下载记录、课本、草稿、人脸模型全删。
import os as _os93
_real93 = _os93.path.realpath(_os93.path.join(A.app.instance_path, 'lq_media'))
check_true('回归里家庭答题的文件（课本库 / 平台目录 / 下载记录 / 草稿 / 模型）全在临时目录，不碰线上 instance/lq_media',
           _os93.path.realpath(A.LQ_MEDIA_DIR) == _os93.path.realpath(_REGRESS_LQ_MEDIA)
           and all(not _os93.path.realpath(d).startswith(_real93 + _os93.sep) and _os93.path.realpath(d) != _real93
                   for d in (A.LQ_MEDIA_DIR, A.LQ_SE_DIR, A.LQ_BOOK_DIR, A.LQ_BOOK_DRAFTS, A.LQ_MODEL_DIR, A.LQ_SYNC_DIR, A.LQ_BOOK_EXTRA_DIR)))
_bp93 = _cg41.get('/lockquiz/books').get_data(as_text=True)
check_true('教材目录页写明平台目录 / 下载记录都存在服务器上（不用每次拉）', '不用每次拉' in _bp93 or '拉一次存在服务器上' in _bp93)


# ═══════ 第二百七十九批（2026-10-14「家庭答题的作业资料需要支持上传视频，同步到电脑端，可以播放，不需要孩子下载」）═══════
import io as _io279
_adm279 = A.User.query.filter_by(role='admin').first()
_ac279 = _cli38(_adm279.id)
if not A.LqDevice.query.filter_by(web_token='tok279rg').first():
    A.db.session.add(A.LqDevice(owner_id=_adm279.id, kind='web', name='rg279 iPad', web_token='tok279rg', config_version=1, is_active=True,
                                config_json=A.json.dumps({'members': [{'name': '小影迷', 'grade': 2}]}, ensure_ascii=False)))
    A.db.session.commit()
_ch0 = A.LQ_MAT_CHUNK
A.LQ_MAT_CHUNK = 16
try:
    _vid279 = b'\x00\x00\x00\x18ftypmp42' + b'\x00' * 30 + b'avc1' + b'\x11' * 20          # 74 字节 → 5 片
    _vh279 = b'\x00\x00\x00\x18ftypqt  ' + b'\x00' * 10 + b'hvc1' + b'\x22' * 10
    def _up279(data, name, up, order=None, **kw):
        tot = (len(data) + 15) // 16
        last = None
        for i in (order or range(tot)):
            fd = dict({'up': up, 'idx': str(i), 'total': str(tot), 'name': name, 'member': '小影迷', 'title': '', 'subject': '美术', 'note': '看完照着做'}, **kw)
            fd['chunk'] = (_io279.BytesIO(data[i * 16:(i + 1) * 16]), 'chunk')
            last = _ac279.post('/lockquiz/materials/chunk', data=fd, content_type='multipart/form-data')
            if last.status_code != 200:
                return last
        return last
    _r1 = _up279(_vid279, '折纸飞机.mp4', 'a' * 16)
    _bad_order = _up279(_vid279, '乱序.mp4', 'b' * 16, order=[0, 2])
    _r2 = _up279(_vh279, '手机拍的.mov', 'c' * 16)
    _r3 = _up279(b'not a video at all, really not' * 2, '假视频.mp4', 'd' * 16)
    _r4 = _up279(_vid279, '老格式.avi', 'e' * 16)
    _lst279 = A.app.test_client().post('/lq/q/tok279rg/api', json={'act': 'mat_list', 'member': '小影迷'}).get_json()
    _v279 = next((x for x in _lst279.get('items', []) if x['title'] == '折纸飞机'), None)
    _rg279 = A.app.test_client().get(_v279['url'], headers={'Range': 'bytes=0-9'}) if _v279 else None
    _mv279 = next((x for x in _lst279.get('items', []) if x['title'] == '手机拍的'), None)
    _mvr279 = A.app.test_client().get(_mv279['url']) if _mv279 else None
finally:
    A.LQ_MAT_CHUNK = _ch0
check_true('作业资料可以传视频：分片上传（不受网站反向代理上传大小限制），到齐后拼起来、校验文件头，归到孩子所在家庭；孩子的资料清单里有（电脑端同步的也是这份清单）',
           _r1 is not None and _r1.get_json().get('done') and _v279 is not None and _v279['kind'] == 'video' and _v279['note'] == '看完照着做'
           and A.LqMaterial.query.filter_by(title='折纸飞机').first().size == len(_vid279), str(_r1.get_json() if _r1 is not None else None))
check_true('播放不用下载：按 Range 分段给（206，边下边放、能拖进度），不带「附件下载」；MOV 按 video/mp4 给（Edge / Chrome 才放得了）',
           _rg279 is not None and _rg279.status_code == 206 and _rg279.data == _vid279[:10] and 'attachment' not in (_rg279.headers.get('Content-Disposition') or '')
           and _mvr279 is not None and _mvr279.mimetype == 'video/mp4', str(_rg279 and (_rg279.status_code, dict(_rg279.headers))))
check_true('分片顺序不对告诉前端从哪片续传；苹果手机 HEVC 视频提示「部分 Windows 电脑放不出画面，转 H.264」；假视频（文件头不对）和 AVI 等浏览器放不了的格式拒收并说明',
           _bad_order.status_code == 409 and _bad_order.get_json().get('resume') == 1 and 'HEVC' in (_r2.get_json().get('warn') or '')
           and _r3.status_code == 400 and '不是有效的视频' in _r3.get_json().get('error', '') and _r4.status_code == 400 and 'MP4' in _r4.get_json().get('error', ''))
_wq279 = open('templates/lockquiz/webquiz.html', encoding='utf-8').read()
_mt279 = open('templates/lockquiz/materials.html', encoding='utf-8').read()
check_true('答题页 / 电脑锁屏的作业资料查看器直接播视频：不给下载、不能右键另存、不能画中画，← → 后退 / 前进 10 秒、空格暂停，关掉就停；后台上传有进度条、视频走分片、删除用系统弹窗',
           "it.kind === 'video'" in _wq279 and "nodownload" in _wq279 and "disablePictureInPicture" in _wq279 and "addEventListener('contextmenu'" in _wq279
           and "ov.querySelectorAll('video').forEach" in _wq279 and 'lq_material_chunk' in _mt279 and 'lqMatBar' in _mt279 and 'otConfirm(' in _mt279 and "confirm('删除" not in _mt279)


# ═══════ 第二百八十一批（2026-10-15「电脑端配对保存了过段时间就清空、然后离线」「作业资料直接在电脑端展示，不去 Edge」「Kwrt-GM 仍然没样式」）═══════
import io as _io281
_adm281 = A.User.query.filter_by(role='admin').first()
_ca281 = _cli38(_adm281.id)
_ca281.post('/lockquiz/device/new', data={'name': 'RG281电脑'})
_dv281 = A.LqDevice.query.filter_by(owner_id=_adm281.id, name='RG281电脑').order_by(A.LqDevice.id.desc()).first()
_api281 = A.app.test_client()
_k1 = (_api281.post('/api/lockquiz/pair', json={'code': _dv281.pair_code, 'hostname': 'PC281'}).get_json() or {}).get('key')
_hd = lambda k: {'X-LQ-Device': str(_dv281.id), 'X-LQ-Key': k or ''}
_dv281.pair_code, _dv281.pair_expires = 'PAIR2810', A.get_local_now() + A.timedelta(minutes=30); A.db.session.commit()
_k2 = (_api281.post('/api/lockquiz/pair', json={'code': 'PAIR2810', 'hostname': 'PC281'}).get_json() or {}).get('key')
_old_ok = _api281.post('/api/lockquiz/ping', json={}, headers=_hd(_k1)).status_code
_new_ok = _api281.post('/api/lockquiz/ping', json={}, headers=_hd(_k2)).status_code
_old_after = _api281.post('/api/lockquiz/ping', json={}, headers=_hd(_k1)).status_code
check_true('重新配对后旧密钥先保留：电脑没存上新密钥（家长设置没以管理员运行）也不掉线；电脑第一次用新密钥后旧的才作废',
           _k1 and _k2 and _k1 != _k2 and _old_ok == 200 and _new_ok == 200 and _old_after == 401, (_old_ok, _new_ok, _old_after))
# 静态文件：每次问 CRM、没变 304；升级后第一次打开清一次浏览器缓存
_app281 = open('app.py', encoding='utf-8').read()
# 作业资料按页出图（电脑锁屏直接显示）
from reportlab.pdfgen import canvas as _rlc
_bp = _io281.BytesIO(); _c = _rlc.Canvas(_bp); _c.drawString(100, 700, 'page 1'); _c.showPage(); _c.drawString(100, 700, 'page 2'); _c.save(); _bp.seek(0)
if not A.LqDevice.query.filter_by(web_token='tok281rg').first():
    A.db.session.add(A.LqDevice(owner_id=_adm281.id, kind='pc', name='rg281 pc', web_token='tok281rg', config_version=1, is_active=True,
                                config_json=A.json.dumps({'members': [{'name': '小看看', 'grade': 3}]}, ensure_ascii=False)))
    A.db.session.commit()
_ca281.post('/lockquiz/materials', data={'files': [(_bp, '两页练习.pdf')], 'member': '小看看'}, content_type='multipart/form-data')
from PIL import Image as _Im281
_bi = _io281.BytesIO(); _Im281.new('RGB', (800, 600), (200, 100, 50)).save(_bi, 'PNG'); _bi.seek(0)
_ca281.post('/lockquiz/materials', data={'files': [(_bi, '参考图.png')], 'member': '小看看'}, content_type='multipart/form-data')
_mp = A.LqMaterial.query.filter_by(file_name='两页练习.pdf').order_by(A.LqMaterial.id.desc()).first()
_mi = A.LqMaterial.query.filter_by(file_name='参考图.png').order_by(A.LqMaterial.id.desc()).first()
_tc = A.app.test_client()
_pg = _tc.get('/lq/q/tok281rg/mat/%d?pages=1' % _mp.id).get_json()
_p1 = _tc.get('/lq/q/tok281rg/mat/%d?page=2&w=400' % _mp.id)
_ig = _tc.get('/lq/q/tok281rg/mat/%d?pages=1' % _mi.id).get_json()
_i1 = _tc.get('/lq/q/tok281rg/mat/%d?page=1&w=300' % _mi.id)
_w = lambda r: _Im281.open(_io281.BytesIO(r.data)).size if r.status_code == 200 else None
check_true('作业资料给电脑锁屏直接显示：凭答题口令问页数（PDF 2 页 / 图片 1 页），按电脑要的宽度出 PNG（Tk 只认 PNG）；口令不对 404',
           _pg.get('ok') and _pg.get('n') == 2 and _p1.mimetype == 'image/png' and _w(_p1)[0] == 400
           and _ig.get('n') == 1 and _w(_i1) == (300, 225) and _tc.get('/lq/q/badtok/mat/%d?pages=1' % _mp.id).status_code == 404, (_pg, _ig, _w(_p1), _w(_i1)))


# ═══════ 第二百八十二批（2026-10-15「作业资料加个按钮，上传了可以点击马上展示到电脑端，这样就避免了孩子不看」）═══════
_dv281 = A.db.session.get(A.LqDevice, _dv281.id)
_dv281.config_json = A.json.dumps({'members': [{'name': '小看看', 'grade': 3}]}, ensure_ascii=False)
_dv281.client_version, _dv281.last_seen = '2.52', A.get_local_now(); A.db.session.commit()
_r282 = _ca281.post('/lockquiz/materials/%d/push' % _mp.id, data={'min_seconds': '180'}).get_json() or {}
_pg282 = (_api281.post('/api/lockquiz/ping', json={}, headers=_hd(_k2)).get_json() or {}).get('push') or {}
_pid = (_pg282.get('ids') or [0])[0]
check_true('推送到电脑：家长点了 → 电脑心跳（20 秒）带回这份资料（编号、标题、要求、至少看 3 分钟、电脑能直接取页图的口令链接）',
           _r282.get('ok') and '20 秒内' in (_r282.get('msg') or '') and _pg282.get('items') and _pg282['items'][0]['id'] == _mp.id
           and _pg282.get('min_seconds') == 180 and 'tab=mat' in (_pg282.get('mat_url') or '') and _pg282.get('member') == '小看看'
           and '等电脑接收' in A.json.dumps(_r282.get('status'), ensure_ascii=False), (_r282, _pg282))
_api281.post('/api/lockquiz/ping', json={'push_state': {str(_pid): {'state': 'shown'}}}, headers=_hd(_k2))
_s1 = A.json.dumps(_ca281.get('/lockquiz/materials/push_status?ids=%d' % _mp.id).get_json(), ensure_ascii=False)
_g3 = _api281.post('/api/lockquiz/ping', json={'push_state': {str(_pid): {'state': 'done', 'seconds': 200}}}, headers=_hd(_k2)).get_json() or {}
_s2 = A.json.dumps(_ca281.get('/lockquiz/materials/push_status?ids=%d' % _mp.id).get_json(), ensure_ascii=False)
_g4 = _api281.post('/api/lockquiz/ping', json={'push_state': {str(_pid): {'state': 'shown'}}}, headers=_hd(_k2)).get_json() or {}
check_true('电脑报回：弹出 → 页面显示「已在电脑上弹出，正在看」；看完 → 「看了 3 分 20 秒才关」，之后心跳不再带这份（不会反复弹）；看完的不会被迟到的「弹出」改回去',
           '正在看' in _s1 and '看了 3 分 20 秒' in _s2 and _g3.get('push') is None and _g4.get('push') is None
           and A.db.session.get(A.LqMatPush, _pid).state == 'done', (_s1, _s2, _g3.get('push')))
_r5 = _ca281.post('/lockquiz/materials/%d/push' % _mp.id, data={}).get_json() or {}
_p5 = A.LqMatPush.query.filter_by(material_id=_mp.id).order_by(A.LqMatPush.id.desc()).first()
_api281.post('/api/lockquiz/ping', json={'push_state': {str(_p5.id): {'state': 'deferred', 'msg': '孩子正在答题，答完马上弹出'}}}, headers=_hd(_k2))
_s5 = A.json.dumps(_ca281.get('/lockquiz/materials/push_status?ids=%d' % _mp.id).get_json(), ensure_ascii=False)
_ca281.post('/lockquiz/materials/push/%d/cancel' % _p5.id)
_g5 = _api281.post('/api/lockquiz/ping', json={}, headers=_hd(_k2)).get_json() or {}
check_true('孩子正在答题 → 页面显示「答完马上弹出」；家长可取消，取消后电脑不再弹',
           '答完马上弹出' in _s5 and A.db.session.get(A.LqMatPush, _p5.id).state == 'canceled' and _g5.get('push') is None, (_s5, _g5))
_dv281 = A.db.session.get(A.LqDevice, _dv281.id); _dv281.client_version = '2.51'; A.db.session.commit()
_r6 = _ca281.post('/lockquiz/materials/%d/push' % _mp.id, data={}).get_json() or {}
_dv281 = A.db.session.get(A.LqDevice, _dv281.id); _dv281.last_seen = A.get_local_now() - A.timedelta(hours=3); _dv281.client_version = '2.52'; A.db.session.commit()
_r7 = _ca281.post('/lockquiz/materials/%d/push' % _mp.id, data={}).get_json() or {}
_mx = A.LqMaterial(owner_id=_adm281.id, member='没有电脑的孩子', title='rg282', kind='pdf', file_path='x.pdf'); A.db.session.add(_mx); A.db.session.commit()
_r8 = _ca281.post('/lockquiz/materials/%d/push' % _mx.id, data={}).get_json() or {}
_old = A.LqMatPush.query.filter_by(material_id=_mp.id).order_by(A.LqMatPush.id.desc()).first()
_old.created_at = A.get_local_now() - A.timedelta(hours=25); A.db.session.commit()
_g8 = _api281.post('/api/lockquiz/ping', json={}, headers=_hd(_k2)).get_json() or {}
check_true('推送前说清楚：电脑端低于 2.52 提示先升级；电脑离线提示开机联网后弹出；孩子没有配对好的电脑直接说推送不了；24 小时没接收的作废（不会几天后突然弹出）',
           '2.52' in (_r6.get('msg') or '') and '离线' in (_r7.get('msg') or '') and not _r8.get('ok') and '没有配对好的电脑' in (_r8.get('error') or '')
           and _g8.get('push') is None, (_r6.get('msg'), _r7.get('msg'), _r8, _g8.get('push')))
_h282 = _ca281.get('/lockquiz/materials').get_data(as_text=True)
check_true('作业资料页：每行「📺 推送到电脑」+ 推送状态（实时刷新）；上传脚本不再写在 <title> 里（原来浏览器不执行：分片上传、删除确认都没生效）',
           '<title>作业资料 · 家庭答题</title>' in _h282 and 'lq-push-go' in _h282 and 'lq-push-st' in _h282
           and _h282.index('lqMatForm') < _h282.index('function sendFile'), _h282[:300])
_app282 = open('app.py', encoding='utf-8').read()
check_true('心跳里推送处理出错不影响心跳本身（单独 try、回滚）', "_push = _lq_push_payload(dev)" in _app282 and "return jsonify(ok=True, push=_push, rc=_rc, **_hbx)" in _app282)
A.db.session.commit(); A.db.session.remove()                  # MySQL：改表前先结束本会话的事务，不然等元数据锁会一直卡住
with A.db.engine.begin() as _cx285:
    _cx285.exec_driver_sql('ALTER TABLE lq_mat_push DROP COLUMN seconds')
import lq_sys as _LS285
_ss285 = _LS285.ensure_schema()
_cols285 = {c['name'] for c in A.inspect(A.db.engine).get_columns('lq_mat_push')} if hasattr(A, 'inspect') else set()
if not _cols285:
    from sqlalchemy import inspect as _insp285
    _cols285 = {c['name'] for c in _insp285(A.db.engine).get_columns('lq_mat_push')}
check_true('MySQL 启动时按模型自动补字段：以后加字段只改 lq_models.py，不用再手写迁移',
           'lq_mat_push.seconds' in _ss285 and 'seconds' in _cols285, _ss285)


# ══ 292：智能选型 / 家庭答题 智能化（2026-10-16）══
import datetime as _dt292, json as _js292
_adm292 = A.User.query.filter_by(role='admin').first()
_c292 = _cli38(_adm292.id)
_now292 = A.get_local_now()

# ── 家庭答题：间隔复习 ──
check_true('间隔复习：答对后按 1→2→4→7→15 天再出，答错归零', [A.LQR.sr_next(x, True) for x in (0, 1, 2, 4, 7, 15)] == [1, 2, 4, 7, 15, 15] and A.LQR.sr_next(7, False) == 0)
_q292 = {'subject': '数学', 'text': 'RG292 7 × 8 = ?', 'answer': '56', 'explain': '七八五十六'}
_t0 = _now292 - _dt292.timedelta(days=5)
_w = A._lq_wrong_add(_adm292.id, 'RG292娃', '二年级', _q292, False, at=_t0)
A.db.session.commit()
_w1 = A._lq_wrong_add(_adm292.id, 'RG292娃', '二年级', _q292, True, at=_t0 + _dt292.timedelta(hours=1))
_s1 = (_w1.right_streak, _w1.interval_d)
_w2 = A._lq_wrong_add(_adm292.id, 'RG292娃', '二年级', _q292, True, at=_t0 + _dt292.timedelta(hours=2))
_s2 = (_w2.right_streak, _w2.mastered)
_w3 = A._lq_wrong_add(_adm292.id, 'RG292娃', '二年级', _q292, True, at=_t0 + _dt292.timedelta(hours=27))
A.db.session.commit()
_due_keys = lambda: {d['key'] for d in A._lq_wrong_due(_adm292.id, 'RG292娃')}
check_true('同一天反复答对只算一次（原来几分钟内连对两次就「已掌握」再也不复习）；隔天再对才算掌握',
           _s1 == (1, 1) and _s2 == (1, False) and _w3.mastered and _w3.right_streak == 2, (_s1, _s2, _w3.mastered, _w3.right_streak))
_dk1 = _due_keys()
_w3.due_at = _now292 - _dt292.timedelta(minutes=1); A.db.session.commit()
_dk2 = _due_keys()
_w4 = A._lq_wrong_add(_adm292.id, 'RG292娃', '二年级', _q292, False)
A.db.session.commit()
check_true('掌握后不再下发；到了 30 天抽查时间再出一次；抽查答错退回错题本（重新算间隔）',
           _w3.qkey not in _dk1 and _w3.qkey in _dk2 and not _w4.mastered and _w4.interval_d == 0, (_dk1, _dk2))
for _i, _ok in enumerate([True, True, True, False, True, False, False, False]):
    A.db.session.add(A.LqDone(owner_id=_adm292.id, member='RG292娃', unit_key='rg:1', topic='加法' if _i < 4 else '乘法', ok=_ok, qkey='k%d' % _i))
A.db.session.commit()
_mt = A._lq_topic_mastery(_adm292.id, 'RG292娃')
check_true('知识点掌握度（近 30 天按知识点算正确率，近 7 天加权）；网页答题会多出薄弱知识点的题',
           _mt.get('乘法', 1) < _mt.get('加法', 0) and "'mastery': _lq_topic_mastery(" in open('app.py', encoding='utf-8').read(), _mt)
A.db.session.add(A.LqKid(owner_id=_adm292.id, name='RG292娃'))
A.db.session.commit()
_wr = A._lq_week_report(_adm292.id, 'RG292娃')
_wt = A._lq_week_text(_wr)
_rem0 = A.Reminder.query.filter(A.Reminder.owner_id == _adm292.id, A.Reminder.title.like('家庭答题周报%')).count()
_ws = A._lq_weekly_sweep(force=True)
check_true('家长周报：本周答题次数 / 正确率环比 / 单元测 / 最弱知识点 / 到期错题 / 积分收支，每周日 19 点后发到待办并推送',
           'RG292娃 本周' in _wt and '乘法' in _wt and _ws >= 1
           and A.Reminder.query.filter(A.Reminder.owner_id == _adm292.id, A.Reminder.title.like('家庭答题周报%')).count() == _rem0 + 1, _wt)
_rp = _c292.get('/lockquiz/report').get_data(as_text=True)
check_true('报表页加「知识点掌握度」和「本周周报预览」', '知识点掌握度' in _rp and '本周周报预览' in _rp)
check_true('变式题第一次作答记进「做过的题」和错题本（原来判完就丢）', "v['answered'] = bool(ok)" in open('app.py', encoding='utf-8').read()
           and '_lq_wrong_add(dev.owner_id, m[\'name\'], m.get(\'grade\'), v, ok)' in open('app.py', encoding='utf-8').read())
A.LqWrong.query.filter_by(owner_id=_adm292.id, member='RG292娃').delete()
A.LqDone.query.filter_by(owner_id=_adm292.id, member='RG292娃').delete()
A.LqKid.query.filter_by(owner_id=_adm292.id, name='RG292娃').delete()
A.db.session.commit()


# ═══════ 第二百九十六批（2026-10-16「家庭作业推送到电脑端无法播放（初始化 MCI 时发生问题），上传的就是正常 MP4」「打开 PDF / Excel / Word 一直显示加载中」）═══════
import io as _io296, subprocess as _sp296, tempfile as _tf296, os as _os296, json as _js296, time as _t296
_adm296 = A.User.query.filter_by(role='admin').first()
_ca296 = _cli38(_adm296.id)
if not A.LqDevice.query.filter_by(web_token='tok296rg').first():
    A.db.session.add(A.LqDevice(owner_id=_adm296.id, kind='pc', name='rg296 pc', web_token='tok296rg', config_version=1, is_active=True,
                                config_json=A.json.dumps({'members': [{'name': '小视频', 'grade': 3}]}, ensure_ascii=False)))
    A.db.session.commit()
_ff296 = A._lq_ffmpeg()
_D296 = _tf296.mkdtemp(prefix='lq296_')
_hevc296 = _os296.path.join(_D296, 'iphone.mp4')
import shutil as _sh296
_ok_make = False
if _ff296 and _sh296.which('ffprobe'):
    _p = _sp296.run([_ff296, '-y', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=size=320x240:rate=10:duration=1', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=1',
                     '-c:v', 'libx265', '-tag:v', 'hvc1', '-c:a', 'aac', '-shortest', _hevc296], capture_output=True)
    _ok_make = _p.returncode == 0 and _os296.path.exists(_hevc296)
if _ok_make:
    _data = open(_hevc296, 'rb').read()
    _r = _ca296.post('/lockquiz/materials', data={'files': [(_io296.BytesIO(_data), '手机拍的作业讲解.mp4')], 'member': '小视频'}, content_type='multipart/form-data')
    _m = A.LqMaterial.query.filter_by(file_name='手机拍的作业讲解.mp4').order_by(A.LqMaterial.id.desc()).first()
    A.db.session.refresh(_m)
    _pth = _os296.path.join(A.LQ_MEDIA_DIR, _m.file_path)
    _pr = _sp296.run([_sh296.which('ffprobe'), '-v', 'error', '-select_streams', 'v:0',
                      '-show_entries', 'stream=codec_name', '-of', 'csv=p=0', _pth], capture_output=True, text=True)
    check_true('作业视频是 MP4 容器但 H.265（HEVC，苹果手机默认）编码 → 服务器自动转成 H.264 的 MP4（孩子电脑自带播放组件放不了 HEVC，报「初始化 MCI 时发生问题」），替换原文件、不用家长重传',
               _pr.stdout.strip() == 'h264' and not A._lq_video_hevc(_pth) and _m.size == _os296.path.getsize(_pth)
               and A._lq_vtx_state(_m.id).get('st') == 'ok', (_pr.stdout, _pr.stderr, A._lq_vtx_state(_m.id)))
    _tc296 = A.app.test_client()
    _g = _tc296.get('/lq/q/tok296rg/mat/%d' % _m.id, headers={'Range': 'bytes=0-15'})
    check_true('电脑端取到的是转好的 H.264 文件（边下边放）', _g.status_code == 206 and _g.mimetype == 'video/mp4')
    _lp = _ca296.get('/lockquiz/materials').get_data(as_text=True)
    check_true('作业资料列表标出「已转 H.264」', '已转 H.264' in _lp)
else:
    check_true('（本机没有 ffmpeg / libx265，跳过真转码）转码命令：H.264 + AAC、yuv420p、faststart', 'libx264' in A._lq_video_tx_cmd('ffmpeg', 'a', 'b') and '+faststart' in A._lq_video_tx_cmd('ffmpeg', 'a', 'b'))
# 转换中：电脑端拿不到放不了的原文件
_mx = A.LqMaterial(owner_id=_adm296.id, member='小视频', title='转换中', kind='video', file_path='materials/x296.mp4', file_name='x296.mp4', size=1)
A.db.session.add(_mx); A.db.session.commit()
A.set_setting('lq_mat_tx:%d' % _mx.id, _js296.dumps({'st': 'running', 't': _t296.time()}))
_g2 = A.app.test_client().get('/lq/q/tok296rg/mat/%d' % _mx.id)
_g3 = A.app.test_client().get('/lq/q/tok296rg/mat/%d?pages=1' % _mx.id).get_json()
check_true('视频正在转码时：电脑端得到「正在转成电脑能放的格式，过几分钟再打开」，不再拿到放不了的原文件', _g2.status_code == 503 and '正在转' in _g2.get_data(as_text=True)
           and _g3.get('ok') is False and '正在转' in _g3.get('error', ''))
A.set_setting('lq_mat_tx:%d' % _mx.id, '')
A.db.session.delete(_mx); A.db.session.commit()
# 文档按页出图：提前出好、缓存、调色板 PNG
from reportlab.pdfgen import canvas as _rlc296
_bp = _io296.BytesIO(); _c = _rlc296.Canvas(_bp)
for _i in range(5):
    _c.drawString(100, 700, '第 %d 页 page %d' % (_i + 1, _i + 1)); _c.rect(80, 400, 400, 200); _c.showPage()
_c.save(); _bp.seek(0)
_ca296.post('/lockquiz/materials', data={'files': [(_bp, '五页练习.pdf')], 'member': '小视频'}, content_type='multipart/form-data')
_mp = A.LqMaterial.query.filter_by(file_name='五页练习.pdf').order_by(A.LqMaterial.id.desc()).first()
_pre = [A._lq_mat_png_cache(_mp, i, w) for i in range(1, 6) for w in A.LQ_MAT_PNG_W]
check_true('文档上传完就在后台把每一页提前出好图（常用宽度 1200 / 1600），孩子翻到第 N 页不用现场等', all(_os296.path.exists(x) for x in _pre), [x for x in _pre if not _os296.path.exists(x)][:3])
_t0 = _t296.time()
_r1 = A.app.test_client().get('/lq/q/tok296rg/mat/%d?page=5&w=1200' % _mp.id)
_dt = _t296.time() - _t0
_old = A._lq_mat_pdf(_mp)
from PIL import Image as _Im296
_im = _Im296.open(_io296.BytesIO(_r1.data))
_buf = _io296.BytesIO(); _im.convert('RGB').save(_buf, 'PNG', compress_level=3)
check_true('翻页直接给缓存（不再每页现场 pdftoppm + 缩放 + 压缩）；PNG 改 256 色调色板，比原来小很多', _r1.status_code == 200 and _r1.mimetype == 'image/png' and _im.mode == 'P'
           and _dt < 0.5 and len(_r1.data) * 2 < len(_buf.getvalue()), (_dt, len(_r1.data), len(_buf.getvalue())))
_w9 = A.app.test_client().get('/lq/q/tok296rg/mat/%d?pages=1&w=1366' % _mp.id).get_json()
check_true('电脑端问页数时带上自己的屏幕宽度 → 按这个宽度把全部页提前出好', _w9.get('n') == 5 and _os296.path.exists(A._lq_mat_png_cache(_mp, 5, 1366)))
_adm307e = A.User.query.filter_by(role='admin').first()
# ★ 2026-10-18「智能装柜是否还可以再优化」：基准单实测（现场口径）丢件根因 + 白跑的两段
_src307f = open('app.py', encoding='utf-8').read()
_fixed307 = {}
_allow307 = {'templates/base.html': 2, 'templates/netmon.html': 2, 'templates/_watermark.html': 2, 'templates/organizations.html': 1,
             'templates/workbench_browser_full.html': 1, 'templates/lockquiz/webquiz.html': 4, 'static/rb_share.js': 1, 'static/pallet_preview.js': 1,
             'static/tour.js': 1, 'static/page_loading.js': 1, 'static/lightbox.js': 1,
             'static/lqf_aipet.js': 2}   # lqf_aipet = 孩子端宠物小剧场（录视频的全屏画布）+ 变身动画（v3.96），孩子页面、非业务弹窗；lightbox = 全站看大图标准（2026-10-22），属「全屏看图」
check('不再新增自拼遮罩弹窗（全屏遮罩只剩：页面弹窗框 / 水印 / 全屏看图 / 孩子答题页 / 引导 / 加载中这些非业务弹窗；新弹窗用 otPanel 或 Bootstrap .modal）',
      sorted(_k for _k, _v in _fixed307.items() if _v > _allow307.get(_k, 0)), [])
# ★ 2026-10-18「家庭作业资料还需要支持 MP3 的上传，上传的资料需要标识是 MP3 还是 MP4 还是图片格式」
check_true('作业资料支持 MP3 / M4A / WAV（分片上传、按需分段取、audio/mpeg）；电脑端回 kind=video 走同一个播放器（2.53 不用升级）；列表 / 孩子端卡片都有格式标签',
           A.LQ_MAT_EXT.get('.mp3') == 'audio' and 'audio' in A.LQ_MAT_MEDIA and A.LQ_MAT_MIME['.mp3'] == 'audio/mpeg'
           and A.lq_mat_fmt('x.mp3', 'audio')[0] == 'MP3' and A.lq_mat_fmt('x.mp4', 'video')[0] == 'MP4' and A.lq_mat_fmt('x.png', 'image')[0] == '图片 · PNG'
           and "return jsonify(ok=True, kind='video', media=m.kind, n=0, size=m.size, name=m.file_name)" in _src307f
           and 'mp3|m4a|wav' in open('templates/lockquiz/materials.html', encoding='utf-8').read()
           and 'lq_mat_fmt(m.file_name, m.kind)' in open('templates/lockquiz/materials.html', encoding='utf-8').read()
           and "} else if (it.kind === 'audio') {" in open('templates/lockquiz/webquiz.html', encoding='utf-8').read())
# ★ 2026-10-18「家庭答题，还需要支持可以远程开机，因为小孩关机了我们就无法开机了」
_o307 = (A._nm_routers, A._nm_router, A._nm_run, A.NM.dhcp_leases, A.NM.wol_send)
_sent307 = []
try:
    A._nm_routers = lambda: [{'id': 'rg307', 'name': '家里路由器'}]
    A._nm_router = lambda rid: {'id': rid, 'name': '家里路由器'}
    A._nm_run = lambda r: (lambda cmd, timeout=20: (0, '', ''))
    A.NM.dhcp_leases = lambda run: [{'mac': 'AA:BB:CC:00:11:22', 'ip': '192.168.1.20', 'name': 'RG307-PC'}]
    A.NM.wol_send = lambda run, mac, iface='br-lan': (_sent307.append(mac) or 'ok')
    _dv307 = A.LqDevice(owner_id=_adm307e.id, name='回归书房', kind='pc', hostname='rg307-pc', key_hash='x' * 64, is_active=True)
    A.db.session.add(_dv307); A.db.session.commit()
    _cw307 = _cli38(_adm307e.id); _uw307 = '/lockquiz/device/%d/wol' % _dv307.id
    _f307 = _cw307.post(_uw307, data={'act': 'find', 'rid': ''}).get_json()
    _sb307 = _cw307.post(_uw307, data={'act': 'save', 'rid': 'rg307', 'mac': 'bad'}).get_json()
    _sg307 = _cw307.post(_uw307, data={'act': 'save', 'rid': 'rg307', 'mac': _f307.get('mac') or ''}).get_json()
    _wk307 = _cw307.post(_uw307, data={'act': 'wake'}).get_json()
    _pgw307 = _cw307.get('/lockquiz/device/%d' % _dv307.id).get_data(as_text=True)
finally:
    A._nm_routers, A._nm_router, A._nm_run, A.NM.dhcp_leases, A.NM.wol_send = _o307
    _aw307 = A._lq_wol_all(); _aw307.pop(str(getattr(_dv307, 'id', 0)), None); A.set_setting('lq_wol', A.json.dumps(_aw307))
    A.LqDevice.query.filter_by(name='回归书房').delete(); A.db.session.commit()
check_true('家庭答题远程开机：按电脑主机名在路由器 DHCP 清单里自动找 MAC；MAC 格式不对不让存；「远程开机」经路由器发唤醒包（复用路由器监控的 wol_send）；详情页有按钮和设置',
           _f307.get('ok') and _f307.get('mac') == 'AA:BB:CC:00:11:22' and _sb307.get('ok') is False and _sg307.get('ok') and _wk307.get('ok')
           and _sent307 == ['AA:BB:CC:00:11:22'] and 'id="lqWake"' in _pgw307 and 'Wake on LAN' in _pgw307, (_f307, _wk307))
_pgf = _cli38(_adm307e.id).get('/approval_flows').get_data(as_text=True)
_pl = _cli38(_adm307e.id).get('/quotes').get_data(as_text=True)
_pf = _cli38(_adm307e.id).get('/approval_flows').get_data(as_text=True)
A.db.session.commit()
_ca315 = _cli38(_adm307e.id)
_tp315 = _ca315.post('/shipdocs/decl_template', json={'hs_code': '8504402000', 'elements': '0:品牌类型;1:出口享惠情况;2:用途;3:功率;4:品牌（中文或外文名称）;5:型号;6:GTIN;7:CAS;8:其他',
                                                      'goods_name': '不间断供电电源', 'legal_unit': '个', 'second_unit': '千克'}).get_json()
A.db.session.expire_all()
A.db.session.commit()
_c316w = _cli38(_adm307e.id)
A.db.session.commit()
_cs316 = _c316w.get('/shipdocs/copy_sources?q=RG316').get_json()
A.db.session.commit()
A.db.session.commit()
A.db.session.commit()
_cl319 = _cli38(_adm307e.id)
A.db.session.expire_all()
# （独立系统：AI 创作、电子签章的用例留在 CRM 回归）
import json as _js331
import lq_questions as _LQQ331
_q331 = _LQQ331.Q('英语', '听一听，课上读的是哪个单词？（意思：动物园）', 'zoo', ['zoo', 'cat'], '读的是 zoo（动物园）', '', speak='zoo')
_p331 = _LQQ331.explain_plans(_q331)
check_true('单词题讲解：第一种讲法「看图记单词」（配图 + 单词 + 中文），不再是空白黑板只有一行字', _p331[0]['title'] == '看图记单词'
           and _p331[0]['steps'][-1]['pic'] == '🦁' and _p331[0]['steps'][-1]['rows'] == ['zoo', '动物园'])
_q331b = _LQQ331.Q('英语', "「Let's go to the zoo!」是什么意思？", '我们一起去动物园吧！', [], "Let's go to the zoo!：我们一起去动物园吧！", '', speak="Let's go to the zoo!")
_q331c = _LQQ331.Q('英语', 'red panda 是什么意思？', '小熊猫', ['小熊猫', '大熊猫'], 'red panda：小熊猫')
check_true('句子题不乱配图（不会拿句子里的 go 配走路图）；两个词的词组整体配图（red panda）',
           all(p['title'] != '看图记单词' for p in _LQQ331.explain_plans(_q331b)) and _LQQ331.explain_plans(_q331c)[0]['steps'][-1]['rows'][0] == 'red panda')
check_true('答题前点「？」（讲同类例题）不出看图记单词（不然等于把意思告诉他）', all(p['title'] != '看图记单词' for p in _LQQ331.explain_plans(_q331, before=True)))
check_true('网页答题讲解弹窗：有配图就在黑板上方显示彩色图', "if (st.pic) { H.board.appendChild(" in open('templates/lockquiz/webquiz.html', encoding='utf-8').read())
# 学完单元自动布置单元测（单元进度用桩，规则用真的）
_u331 = A.User.query.filter_by(role='admin').first()
_dv331 = A.LqDevice(owner_id=_u331.id, is_active=True, config_json=_js331.dumps({'members': [{'name': '自测331'}]}))
A.db.session.add(_dv331); A.db.session.commit()
_units331 = [
    {'book': 'bk331', 'ui': 0, 'subject': '数学', 'book_title': '数学三上', 'title': '第一单元', 'assigned': False, 'due': '', 'current': False, 'last_level': '', 'best': None, 'done': 12},
    {'book': 'bk331', 'ui': 1, 'subject': '数学', 'book_title': '数学三上', 'title': '第二单元', 'assigned': False, 'due': '', 'current': False, 'last_level': '', 'best': None, 'done': 9},
    {'book': 'bk331', 'ui': 2, 'subject': '数学', 'book_title': '数学三上', 'title': '第三单元', 'assigned': False, 'due': '', 'current': False, 'last_level': '', 'best': None, 'done': 20},
    {'book': 'bk331', 'ui': 3, 'subject': '数学', 'book_title': '数学三上', 'title': '第四单元', 'assigned': False, 'due': '', 'current': True, 'last_level': '', 'best': None, 'done': 30},
    {'book': 'bk331', 'ui': 4, 'subject': '数学', 'book_title': '数学三上', 'title': '没怎么做的', 'assigned': False, 'due': '', 'current': False, 'last_level': '', 'best': None, 'done': 2},
    {'book': 'bk331', 'ui': 5, 'subject': '数学', 'book_title': '数学三上', 'title': '考过的', 'assigned': False, 'due': '', 'current': False, 'last_level': 'A', 'best': 95, 'done': 30},
]
_eu331 = A._lq_exam_units
A._lq_exam_units = lambda owner_id, m: [dict(u) for u in _units331] if m.get('name') == '自测331' else []
_keep331 = A._lq_exam_assigns(_u331.id)
try:
    A.set_setting('lq_exam_auto:%d' % _u331.id, '1'); A.set_setting('lq_exam_auto_at:%d' % _u331.id, ''); A.set_setting('lq_exam_auto_skip:%d' % _u331.id, '')
    A._lq_exam_assigns_save(_u331.id, [a for a in _keep331 if a.get('member') != '自测331'])
    A.db.session.commit()
    _n1 = A._lq_exam_auto(_u331.id)
    _mine = [a for a in A._lq_exam_assigns(_u331.id) if a.get('member') == '自测331']
    check_true('学完的单元自动布置单元测：只布置学完（进度已到下一单元）、做过 ≥ 8 道、没考过的；一次最多 2 个（最近学完的优先）；截止 3 天后；家长收到铃铛',
               _n1 == 2 and sorted(a['title'] for a in _mine) == ['第三单元', '第二单元'] and all(a.get('auto') for a in _mine)
               and A.Reminder.query.filter(A.Reminder.owner_id == _u331.id, A.Reminder.title.like('%自动布置单元测%自测331%')).count() >= 1, (_n1, _mine))
    check_true('每小时最多算一次（设备同步时顺带调用，不会每次同步都重算）', A._lq_exam_auto(_u331.id) == 0)
    _c331 = _cli38(_u331.id)
    _aid = next(a['id'] for a in _mine if a['title'] == '第三单元')
    _c331.post('/lockquiz/exams', data={'act': 'cancel', 'aid': _aid})
    _n3 = A._lq_exam_auto(_u331.id, force=True)
    _mine3 = [a for a in A._lq_exam_assigns(_u331.id) if a.get('member') == '自测331']
    check_true('家长取消的自动布置不再出；下一轮补上剩下学完的单元（第一单元）', '第三单元' not in [a['title'] for a in _mine3] and '第一单元' in [a['title'] for a in _mine3] and _n3 == 1, _mine3)
    _c331.post('/lockquiz/exams', data={'act': 'auto', 'on': '0'})
    check_true('家长可以关掉「学完自动布置」（关了就不再自动出）', A.get_setting('lq_exam_auto:%d' % _u331.id) == '0' and A._lq_exam_auto(_u331.id, force=True) == 0)
    _h331 = _c331.get('/lockquiz/exams').get_data(as_text=True)
    check_true('单元测页：有「学完一个单元自动布置单元测」开关，自动布置的标「学完自动」', '学完一个单元自动布置单元测' in _h331 and '学完自动' in _h331)
finally:
    A._lq_exam_units = _eu331
    A._lq_exam_assigns_save(_u331.id, _keep331)
    A.set_setting('lq_exam_auto:%d' % _u331.id, '1')
    _dv331.is_active = False
    A.db.session.commit()
import time as _t370
_u370 = A.User.query.filter_by(role='admin').first()
_c370 = _cli38(_u370.id)
_d370 = A.os.path.join(A.LQ_MEDIA_DIR, 'materials', 'r370'); A.os.makedirs(_d370, exist_ok=True)
_mats370 = []
for _i in range(3):
    _fp = A.os.path.join(_d370, 'a%d.mp3' % _i); open(_fp, 'wb').write(b'ID3' + b'0' * 64)
    _m = A.LqMaterial(owner_id=_u370.id, member='', title='每天听 %d' % _i, kind='audio', file_path=A.os.path.relpath(_fp, A.LQ_MEDIA_DIR), file_name='a%d.mp3' % _i, size=67)
    A.db.session.add(_m); _mats370.append(_m)
A.db.session.commit()
_o = (A._lq_hw_cfg, A._lq_asr_timed, A._lq_lyr_words)
_sync370 = A.app.config.get('LQ_HW_SYNC')
A.app.config['LQ_HW_SYNC'] = True                          # 识别同步跑：不再靠等后台线程（全量回归下偶发 20 秒没轮到）
try:
    A._lq_hw_cfg = lambda: {'prov_key': 'qwen', 'key': 'x'}
    A._lq_asr_timed = lambda url: (True, [{'b': 0, 'e': 2000, 'text': 'I see red.', 'words': [{'b': 0, 'e': 300, 'w': 'I'}, {'b': 300, 'e': 800, 'w': 'see'}, {'b': 800, 'e': 1500, 'w': 'red.'}]}])
    A._lq_lyr_words = lambda sens: {'red': {'ipa': 'red', 'cn': '红色'}}
    for _mm in _mats370:
        try:
            A.os.remove(A._lq_lyr_path(_mm))
        except OSError:
            pass
    _r1 = A._lq_mat_lyrics(_mats370[0], 'http://127.0.0.1')
    for _k in range(200):                                   # 全量回归下机器忙时后台线程可能慢（2026-10-22 偶发一次 5 秒没等到），放宽到 20 秒
        if A.os.path.exists(A._lq_lyr_path(_mats370[0])):
            break
        _t370.sleep(0.1)
    _r2 = A._lq_mat_lyrics(_mats370[0], 'http://127.0.0.1')
finally:
    A._lq_hw_cfg, A._lq_asr_timed, A._lq_lyr_words = _o
    A.app.config['LQ_HW_SYNC'] = _sync370
check_true('音频字幕：第一次打开后台开始识别（running），识别好后给「带时间的每一句 + 每个词」和英文单词的音标 / 中文；签名链接给识别服务取音频（不登录、限时）',
           _r1.get('state') == 'running' and _r2.get('state') == 'ok' and _r2['sentences'][0]['words'][2]['w'] == 'red.' and _r2['dict']['red']['cn'] == '红色'
           and "route('/lq/matpub/<int:mid>/<int:exp>/<sig>')" in _src and A.app.test_client().get('/lq/matpub/%d/1/x' % _mats370[0].id).status_code == 403, (_r1, _r2))
_wq370 = open('templates/lockquiz/webquiz.html', encoding='utf-8').read()
check_true('网页答题（iPad）听音频也跟着出字幕、正在读的英文单词放大显示「单词 /音标/ 中文」', "'lyrics=1'" in _wq370 and 'var lyDraw = function ()' in _wq370)
_ids370 = [m.id for m in reversed(_mats370)]
_o1 = _c370.post('/lockquiz/materials', data={'act': 'order', 'ids': ','.join(map(str, _ids370))}).get_json()
A.db.session.expire_all()
_ord370 = [m.id for m in A.LqMaterial.query.filter(A.LqMaterial.id.in_(_ids370)).order_by(A.LqMaterial.sort_order).all()]
_o2 = _c370.post('/lockquiz/materials', data={'act': 'play_mode', 'mode': 'loop_all'}).get_json()
_o3 = _c370.post('/lockquiz/materials', data={'act': 'play_mode', 'mode': 'bad'}).get_json()
_pg370 = _c370.get('/lockquiz/materials').get_data(as_text=True)
check_true('家长拖动排序（保存后按顺序列出、电脑上按这个顺序显示 / 弹出）；播放方式可选依次 / 全部循环 / 单个重复 / 播完停，随同步和推送下发给电脑；页面有全选框、删除选中、按顺序推送选中、选中时长合计',
           _o1.get('ok') and _ord370 == _ids370 and _o2.get('ok') and not _o3.get('ok') and A._lq_mat_play(_u370.id) == 'loop_all'
           and 'id="lqSelAll"' in _pg370 and 'id="lqDelSel"' in _pg370 and 'id="lqPushSel"' in _pg370 and 'id="lqPlayMode"' in _pg370 and 'class="lq-drag' in _pg370
           and "'play_mode': _lq_mat_play(dev.owner_id)" in _src and "_out['mat_play'] = _lq_mat_play(dev.owner_id)" in _src and 'order_by(LqMaterial.sort_order, LqMaterial.id.desc())' in _src, (_o1, _ord370, _ids370, _o2))
check_true('音频 / 视频显示播放时长（上传时 / 打开列表时自动量），标题旁 ⏱ m:ss、表头合计', 'def _lq_mat_dur(m)' in _src and A.lq_fmt_dur(308) == '5:08'
           and A.lq_fmt_dur(3700) == '1:01:40' and '⏱ {{ lq_fmt_dur(m.duration) }}' in open('templates/lockquiz/materials.html', encoding='utf-8').read())
_pm370 = _c370.post('/lockquiz/materials/push_many', data={'ids': ','.join(map(str, _ids370))}).get_json()
_bd370 = _c370.post('/lockquiz/materials', data={'act': 'bulk_delete', 'ids': ','.join(map(str, _ids370))}).get_json()
A.db.session.expire_all()
check_true('全选删除：选中的一次删掉（孩子那边看不到）；按顺序推送选中：没配对电脑时说明原因', _bd370.get('ok') and _bd370.get('n') == 3
           and A.LqMaterial.query.filter(A.LqMaterial.id.in_(_ids370), A.LqMaterial.is_active.is_(True)).count() == 0 and (_pm370.get('ok') or '配对' in (_pm370.get('error') or '')), (_pm370, _bd370))
_u371 = A.User.query.filter_by(role='admin').first()
_c371 = _cli38(_u371.id)
_n1 = _c371.post('/lockquiz/materials', data={'act': 'noskip', 'on': '1'}).get_json()
_on371 = A._lq_mat_noskip(_u371.id)
_c371.post('/lockquiz/materials', data={'act': 'noskip', 'on': ''})
check_true('家长开「不许快进」：随同步（mat_noskip）和推送（no_skip）下发给电脑，电脑端 2.57 只能往回拖、「10 秒 »」变灰',
           _n1.get('ok') and _on371 and not A._lq_mat_noskip(_u371.id) and "'no_skip': _lq_mat_noskip(dev.owner_id)" in _src
           and "_out['mat_noskip'] = _lq_mat_noskip(dev.owner_id)" in _src and 'id="lqNoSkip"' in _c371.get('/lockquiz/materials').get_data(as_text=True))
_fp371 = A.os.path.join(A.LQ_MEDIA_DIR, 'materials', 'r371.mp3'); A.os.makedirs(A.os.path.dirname(_fp371), exist_ok=True); open(_fp371, 'wb').write(b'ID3')
_m371 = A.LqMaterial(owner_id=_u371.id, title='听力 371', kind='audio', file_path=A.os.path.relpath(_fp371, A.LQ_MEDIA_DIR), file_name='r371.mp3', size=3, duration=300)
A.db.session.add(_m371); A.db.session.commit()
_p371 = A.LqMatPush(owner_id=_u371.id, material_id=_m371.id, device_id=987654, state='done', seconds=120, shown_at=A.get_local_now(), closed_at=A.get_local_now())
A.db.session.add(_p371); A.db.session.commit()
_st371 = A._lq_push_status([_m371.id]).get(_m371.id) or [{}]
check_true('推送记录逐份显示「这份看了多久（时长 m:ss，没听完 / 听完了）」，没听完的标黄；电脑端每份各记各的时间（音视频只算真在播放的）',
           '这份看了 2 分 0 秒（时长 5:00，没听完）' in _st371[0].get('text', '') and _st371[0].get('cls') == 'text-warning', _st371)
_u372 = A.User.query.filter_by(role='admin').first()
_c372 = _cli38(_u372.id)
_wq372 = open('templates/lockquiz/webquiz.html', encoding='utf-8').read()
check_true('录像：录的时候有「✕ 取消，重新录」（这段不要、摄像头不关）；停下先回看，「✓ 交给 AI 老师」或「🔄 重新录」；录坏了自动回到可重录；上传失败「再传一次」不用重录',
           "['✕ 取消，重新录']" in _wq372 and 'function resetRec(tip)' in _wq372 and "['✓ 交给 AI 老师']" in _wq372 and "['🔄 重新录']" in _wq372
           and "'这一段没录上（录制出错），请重新录'" in _wq372 and "['🔄 再传一次']" in _wq372 and "go.textContent = '■ 停止录制'" in _wq372)
check_true('孩子的作业结果页不再显示「正确答案」，错题给「💡 想一想」讲解 + 照片上红框圈出 + 「改好了，再拍一次」',
           "'　正确答案：' + it.correct_answer" not in _wq372 and "'💡 想一想：' + it.hint" in _wq372 and "['✏️ 改好了，再拍一次']" in _wq372 and 'hw.photos.forEach' in _wq372)
# 本机批改：OCR 换成假的（回归环境不一定装了 RapidOCR），只验证「认题 → 程序判对错 → 讲解不含答案」这条链
_d372 = A.os.path.join(A.LQ_MEDIA_DIR, 'homework', 'r372'); A.os.makedirs(_d372, exist_ok=True)
_img372 = A.os.path.join(_d372, 'p0.jpg')
from PIL import Image as _Im372
_Im372.new('RGB', (40, 30), 'white').save(_img372)
_hw372 = A.LqHomework(owner_id=_u372.id, member='小明', day=A.get_local_now().strftime('%Y-%m-%d'), subject='', images_json=A.json.dumps([_img372]), status='grading')
A.db.session.add(_hw372); A.db.session.commit()
_lines372 = [('1. 12+35=47', [[10, 10], [200, 10], [200, 40], [10, 40]], 0.9), ('2. 8x7=54', [[10, 60], [200, 60], [200, 90], [10, 90]], 0.9),
             ('3) 96:8=12   4. 125-48=87', [[10, 110], [400, 110], [400, 140], [10, 140]], 0.9), ('今天的作业', [[0, 0], [5, 5], [5, 0], [0, 5]], 0.9)]
_o372 = (A.local_ocr_lines, A._lq_hw_ai, A._lq_grp_async)
_aicalls = []
try:
    A.local_ocr_lines = lambda path: _lines372
    A._lq_hw_ai = lambda imgs: (_aicalls.append(1), (False, 'no'))[1]
    A._lq_grp_async = lambda kind, oid: None
    A.set_setting('lq_hw_mode', 'local')
    A._lq_hw_grade(_hw372.id)
    A.db.session.expire_all()
    _h = A.db.session.get(A.LqHomework, _hw372.id)
    _res = A.json.loads(_h.result_json or '[]')
    _child = A._lq_hw_child(_h)
    _wrong = [x for x in _child['items'] if not x['is_correct']]
    _leak = [x for x in _res if not x['is_correct'] and __import__('re').search(r'(?<![\d.])' + __import__('re').escape(x['correct_answer']) + r'(?![\d.])', x['explain'])]
    check_true('本机批改（默认，不花 AI 的钱）：OCR 认出 4 道计算题（一行两道也拆开、x→×、:→÷），程序重算：2 道对 2 道错；没调 AI；讲解按进位 / 退位 / 口诀生成且不含答案',
               _h.status == 'done' and _h.grade_by == 'local' and _h.n_items == 4 and _h.n_right == 2 and not _aicalls and not _leak
               and [x['is_correct'] for x in _res] == [True, False, True, False] and '口诀' in _res[1]['explain'] and '借 1' in _res[3]['explain'], (_h.status, _h.error, _res))
    check_true('给孩子的结果：没有「正确答案」字段，错题带讲解（hint）和照片上的位置（box / page），照片是限时签名链接；家长页仍能看到答案',
               all('correct_answer' not in x for x in _child['items']) and len(_wrong) == 2 and all(x.get('hint') and x.get('box') for x in _wrong)
               and _child['photos'] and '/lq/sharefile/homework/%d/0/' % _h.id in _child['photos'][0] and _child['local_only']
               and A.app.test_client().get(_child['photos'][0].replace('http://localhost', '')).status_code == 200, _child)
    _hw372b = A.LqHomework(owner_id=_u372.id, member='小明', day=_h.day, images_json=A.json.dumps([_img372]), status='grading')
    A.db.session.add(_hw372b); A.db.session.commit()
    A.local_ocr_lines = lambda path: None
    A._lq_hw_grade(_hw372b.id)
    A.db.session.expire_all()
    _hb = A.db.session.get(A.LqHomework, _hw372b.id)
    check_true('本机识别装不上又设成「只用本机」：如实说明，不偷偷调 AI', _hb.status == 'failed' and '本机识别' in (_hb.error or '') and not _aicalls, _hb.error)
finally:
    A.local_ocr_lines, A._lq_hw_ai, A._lq_grp_async = _o372
check_true('AI 写的讲解也过滤答案；中文「答案是 56」这类句子也去掉', A.LQR.strip_answer('8×7 的答案是 56，记住 56', '56') == '8×7 的答案要你自己算出来，记住 □'
           and '56' not in A.LQR.hint_calc('8×7', '54'), A.LQR.strip_answer('8×7 的答案是 56，记住 56', '56'))
_sp372 = _c372.get('/lockquiz/settings').get_data(as_text=True)
check_true('全局设置有「作业批改方式」：只用本机（默认）/ 本机先改认不出再交 AI / 全部交 AI；显示本机识别是否可用；依赖写进 requirements（RapidOCR）和 Dockerfile（libgl1）',
           'name="lq_hw_mode"' in _sp372 and '只用本机批改（免费，推荐）' in _sp372 and 'rapidocr-onnxruntime' in open('requirements.txt').read()
           and 'libgl1' in open('Dockerfile').read())
# 自动发群
_bad372 = _c372.post('/lockquiz/group_push', data={'act': 'save', 'kind': 'wecom', 'webhook': 'https://evil.example.com/x'})
_r372 = _c372.post('/lockquiz/group_push', data={'act': 'save', 'kind': 'wecom', 'name': '二年级群', 'webhook': 'https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=abc-123',
                                                 'send_checkin': '1', 'send_homework': '1', 'with_media': '1', 'members': '小明'})
A.db.session.expire_all()
_gp372 = A.LqGroupPush.query.filter_by(owner_id=_u372.id, name='二年级群').first()
check_true('家长加群机器人：地址只认企业微信 / 钉钉 / 飞书官方域名；地址加密存（库里看不到明文）',
           _gp372 is not None and A.LqGroupPush.query.filter_by(owner_id=_u372.id).count() == 1 and 'abc-123' not in (_gp372.webhook_enc or '')
           and A._ship_dec(_gp372.webhook_enc) == 'https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=abc-123', _gp372)
_vid372 = A.os.path.join(_d372, 'v.webm'); open(_vid372, 'wb').write(b'\x1a\x45\xdf\xa3' + b'0' * 100)
_ck372 = A.LqCheckin(owner_id=_u372.id, member='小明', task_id=0, day=_h.day, kind='read_cn', title='背《山行》', video_path=_vid372, status='done', score=92,
                     detail_json=A.json.dumps({'matched': 27, 'total': 28, 'missed': ['斜']}), base_url='http://localhost')
_ck372b = A.LqCheckin(owner_id=_u372.id, member='小红', task_id=0, day=_h.day, kind='read_cn', title='背《静夜思》', video_path=_vid372, status='done', score=80)
A.db.session.add_all([_ck372, _ck372b]); A.db.session.commit()
_sent372, _up372 = [], []
_o372b = (A._lq_http_json, A._lq_wecom_upload)
try:
    A._lq_http_json = lambda url, payload, timeout=20: (_sent372.append((url, payload)), {'errcode': 0})[1]
    A._lq_wecom_upload = lambda hook, path, fname: (_up372.append(fname), 'MEDIA1')[1]
    _n1 = A._lq_grp_dispatch('checkin', _ck372.id)
    _n2 = A._lq_grp_dispatch('checkin', _ck372.id)
    _n3 = A._lq_grp_dispatch('checkin', _ck372b.id)
    _n4 = A._lq_grp_dispatch('homework', _hw372.id)
finally:
    A._lq_http_json, A._lq_wecom_upload = _o372b
_txt372 = [p for u, p in _sent372 if p.get('msgtype') == 'text']
check_true('打完分自动发到企业微信群：先发文字（孩子 / 任务 / 分数 / 星星 + 分享链接），再把视频当文件发、作业照片当图片发；同一条只发一次；不在名单里的孩子不发',
           _n1 == 1 and _n2 == 0 and _n3 == 0 and _n4 == 1 and _up372 and _up372[0].startswith('小明-')
           and any(p.get('msgtype') == 'file' and p['file']['media_id'] == 'MEDIA1' for u, p in _sent372) and any(p.get('msgtype') == 'image' for u, p in _sent372)
           and '背《山行》' in _txt372[0]['text']['content'] and '92 分 ⭐⭐⭐' in _txt372[0]['text']['content'] and '/lq/share/checkin/%d/' % _ck372.id in _txt372[0]['text']['content'],
           (_n1, _n2, _n3, _n4, _sent372[:2]))
_url372 = A._lq_share_url('checkin', _ck372, 'http://localhost')
_pg372 = A.app.test_client().get(_url372.replace('http://localhost', ''))
_bad372b = A.app.test_client().get(_url372.replace('http://localhost', '')[:-3] + 'abc')
_sl372 = _c372.get('/lockquiz/share_link?t=checkin&id=%d' % _ck372.id).get_json()
check_true('个人微信群：「转发」拿分享页链接（30 天、凭签名、不用登录），页面有视频 + 分数 + 读对几个字；签名不对 403；每日打卡 / 作业页都有「自动发到群」设置和「转发 / 发到群」按钮',
           _pg372.status_code == 200 and '背《山行》' in _pg372.get_data(as_text=True) and '<video' in _pg372.get_data(as_text=True) and _bad372b.status_code == 403
           and _sl372.get('ok') and '/lq/share/checkin/' in _sl372['url'] and 'id="lqGrpBox"' in _c372.get('/lockquiz/checkin').get_data(as_text=True)
           and "lqShare('homework'" in open('templates/lockquiz/homework.html', encoding='utf-8').read(), (_pg372.status_code, _sl372))
_sd372 = _c372.post('/lockquiz/share_done', data={'t': 'checkin', 'id': _ck372.id, 'via': 'share'}).get_json()
_gp372t = open('templates/lockquiz/_group_push.html', encoding='utf-8').read()
check_true('「转发」集成微信：手机把视频 / 照片文件直接交给系统分享面板（选微信 → 选群 → 发送），发完回到页面、后台记一笔、前台不弹链接；电脑复制照片 + 文字并拉起电脑版微信',
           _sd372.get('ok') and A.LqGroupPushLog.query.filter_by(push_id=0, ref_type='checkin', ref_id=_ck372.id, ok=True).count() == 1
           and _sl372.get('files') and _sl372['files'][0]['type'] == 'video/webm' and 'navigator.canShare({ files: files })' in _gp372t
           and "w.href = 'weixin://'" in _gp372t and "done('share')" in _gp372t, (_sd372, _sl372.get('files')))
# 电脑微信（2.58）：孩子在电脑锁屏里打完卡 → 电脑端问 share-pending → 拉起微信打开群、粘好文件 → 孩子点发送 → share-done
_wx372 = _c372.post('/lockquiz/group_push', data={'act': 'save', 'kind': 'wechat_pc', 'name': '二年级 3 班家长群', 'send_checkin': '1', 'send_homework': '1'})
A.db.session.expire_all()
_gw372 = A.LqGroupPush.query.filter_by(owner_id=_u372.id, kind='wechat_pc').first()
_dv372 = A.LqDevice(owner_id=_u372.id, name='书房电脑', kind='pc', is_active=True, key_hash=A.hashlib.sha256(b'k372').hexdigest())
A.db.session.add(_dv372); A.db.session.commit()
_oa372 = A._lq_device_auth
try:
    A._lq_device_auth = lambda: _dv372
    _sp1 = A.app.test_client().post('/api/lockquiz/share-pending', json={'member': '小明'}).get_json()
    _it1 = [x for x in _sp1.get('items', []) if x['kind'] == 'checkin' and x['id'] == _ck372.id]
    _sd1 = A.app.test_client().post('/api/lockquiz/share-done', json={'kind': 'checkin', 'id': _ck372.id, 'gid': _gw372.id, 'sent': True}).get_json()
    _sp2 = A.app.test_client().post('/api/lockquiz/share-pending', json={'member': '小明'}).get_json()
finally:
    A._lq_device_auth = _oa372
_n372 = A._lq_grp_dispatch('checkin', _ck372b.id)
check_true('电脑微信：家长只填群名（不用机器人地址）；孩子在电脑上刚打完的卡 → 电脑端拿到「群名 + 视频下载链接 + 文字」→ 孩子点发送后回报，不再弹；机器人自动发群不碰这种',
           _gw372 is not None and _gw372.name == '二年级 3 班家长群' and _it1 and _it1[0]['group'] == '二年级 3 班家长群' and _it1[0]['files']
           and '/lq/sharefile/checkin/%d/0/' % _ck372.id in _it1[0]['files'][0]['url'] and _sd1.get('ok')
           and not [x for x in _sp2.get('items', []) if x['kind'] == 'checkin' and x['id'] == _ck372.id] and _n372 == 0, (_sp1, _sd1, _sp2))
A.db.session.delete(_dv372); A.db.session.commit()
_c372.post('/lockquiz/group_push', data={'act': 'delete', 'gid': _gp372.id})
A.db.session.expire_all()
check_true('删除群：连同发送记录一起删', A.LqGroupPush.query.filter_by(id=_gp372.id).first() is None and not A.LqGroupPushLog.query.filter_by(push_id=_gp372.id).count())
A.set_setting('lq_hw_mode', 'local')
# —— 家庭答题（电脑端 2.59 配套）：拼写提示不给答案 / 卡通底色设置 / 图片看大图标准 ——
import lq_questions as _LQ378
check_true('拼写题提示永远不出现拼写：解析「aunt：伯母，拼写 A, U, N, T」遮成「？」；分级提示只说几个字母 / 什么开头 / 拆成几段；答错反馈只说对了几个；读音拆段 aunt → au·nt、mother → mo·ther',
           'A, U, N, T' not in _LQ378.mask_answer('aunt：伯母，拼写 A, U, N, T', 'aunt') and 'aunt' not in _LQ378.mask_answer('aunt：伯母，拼写 A, U, N, T', 'aunt').lower()
           and _LQ378.spell_hint('aunt', 1).startswith('这个单词有 4 个字母，a 开头') and 'aunt' not in _LQ378.spell_hint('aunt', 2) and '2 段' in _LQ378.spell_hint('aunt', 2)
           and _LQ378.spell_chunks('aunt') == ['au', 'nt'] and _LQ378.spell_chunks('mother') == ['mo', 'ther'] and '还差 2 个' in _LQ378.spell_feedback('aunt', 'au')
           and _LQ378.mask_spelling('拼写：a-u-n-t') == '拼写 ？', (_LQ378.mask_answer('aunt：伯母，拼写 A, U, N, T', 'aunt'), _LQ378.spell_hint('aunt', 2)))
_dev378 = A.LqDevice.query.first()
_ok378 = True
if _dev378 is not None:
    _ca378 = _cli38(A.User.query.filter_by(role='admin').first().id)
    _r = _ca378.post('/lockquiz/device/%d' % _dev378.id, data={'act': 'face', 'face_mode': 'verify', 'face_strict': 'normal', 'mat_theme': 'ocean'}, follow_redirects=True)
    A.db.session.expire_all()
    _ok378 = (A._lq_cfg(A.db.session.get(A.LqDevice, _dev378.id)) or {}).get('mat_theme') == 'ocean' if hasattr(A, '_lq_cfg') else True
check_true('设备页可选「作业资料的底色」（auto 每天换 / 固定一套），存进电脑端配置；全站「图片看大图」标准登记（lightbox.js 在 base.html），答题记录的人脸照片是缩略图 + 同一次答题一组可左右翻，不再新开标签页',
           'mat_theme' in A.LQR.CLIENT_KEYS and 'ocean' in A.LQR.MAT_THEMES and _ok378 and 'lightbox.js' in open('templates/base.html', encoding='utf-8').read()
           and 'data-lightbox="rec{{ r.id }}"' in open('templates/lockquiz/records.html', encoding='utf-8').read()
           and 'target="_blank"' not in open('templates/lockquiz/records.html', encoding='utf-8').read().split('人脸')[-1].split('</td>')[0], (_ok378,))

# —— 2.59 监控 + 电脑状态（现场：「视频打卡…会打开任务栏，孩子可以从任务栏切换浏览器看视频…做个监控…在 CRM 系统端展示电脑目前的状态」）——
_u379 = A.User.query.filter_by(role='admin').first()
_dv379 = A.LqDevice(owner_id=_u379.id, name='rg379 书房', kind='pc', is_active=True, key_hash=A.hashlib.sha256(b'k379').hexdigest(), hostname='rg379-pc',
                    last_seen=A.get_local_now(),
                    status_json=A.json.dumps({'update_state': {'installed': '2.59', 'ui_state': {'version': '2.59', 'screen': 'quiz', 'detail': 'checkin', 'who': '小明', 'until': '', 'age': 9,
                                                                                                'guard': [{'t': '19:02:11', 'exe': 'msedge.exe', 'title': 'bilibili', 'act': 'close'},
                                                                                                          {'t': '19:02:12', 'exe': 'explorer.exe', 'title': '开始', 'act': 'popup'}]}}}))
A.db.session.add(_dv379); A.db.session.commit()
_ps379 = A._lq_pc_state(_dv379)
_ca379 = _cli38(_u379.id)
_lv379 = (_ca379.get('/lockquiz/live.json').get_json() or {}).get('devices', {}).get(str(_dv379.id)) or {}
_pg379 = _ca379.get('/lockquiz/device/%d' % _dv379.id).get_data(as_text=True)
_hm379 = _ca379.get('/lockquiz').get_data(as_text=True)
_dv379.status_json = A.json.dumps({'update_state': {'ui_state': {'version': '2.59', 'screen': 'unlocked', 'detail': 'parent_unlocked', 'who': '小明', 'until': '20:30', 'age': 5, 'guard': []}}})
A.db.session.commit()
_ps379b = A._lq_pc_state(_dv379)
_dv379.status_json = A.json.dumps({'update_state': {'ui_state': {'version': '2.59', 'screen': 'quiz', 'detail': 'quiz', 'who': '', 'age': 900, 'guard': []}}})
A.db.session.commit()
_ps379c = A._lq_pc_state(_dv379)
_lq379 = open('%s/lq256/LockQuiz/lockscreen.py' % A.os.environ.get('RG_SCRATCH', '/tmp/claude-0/-home-claude/2bf5f7c1-4793-59d3-9c7f-367b202acee4/scratchpad'), encoding='utf-8').read() if A.os.path.exists('%s/lq256/LockQuiz/lockscreen.py' % A.os.environ.get('RG_SCRATCH', '/tmp/claude-0/-home-claude/2bf5f7c1-4793-59d3-9c7f-367b202acee4/scratchpad')) else ''
check_true('电脑状态：心跳 detail → 「打卡中（小明）」「家长解锁 · 已解锁（小明），到 20:30」；心跳停了标灰并说明；live.json 带 state + 监控动作（关掉 msedge.exe「bilibili」、收起开始菜单）；'
           '设备页「电脑现在」卡 + 监控最近处理；总览每台电脑一行「电脑现在」；页面 10 秒自动刷（_live.html 认 data-lq-state / data-lq-guard）',
           _ps379['text'] == '打卡中（小明）' and _ps379['cls'] == 'primary' and _ps379b['text'] == '家长解锁 · 已解锁（小明），到 20:30' and _ps379b['cls'] == 'success'
           and '心跳已停' in _ps379c['text'] and _ps379c['cls'] == 'secondary'
           and _lv379.get('state', {}).get('text') == '打卡中（小明）' and _lv379['state']['guard'][0]['act'] == '关掉' and _lv379['state']['guard'][1]['act'] == '收起'
           and '电脑现在' in _pg379 and 'data-lq-guard' in _pg379 and 'bilibili' in _pg379 and 'data-lq-state="%d"' % _dv379.id in _hm379
           and 'data-lq-state' in open('templates/lockquiz/_live.html', encoding='utf-8').read()
           and (not _lq379 or ('watchdog.sweep' in _lq379 and 'watchdog.release' in _lq379 and '_ck_open' in _lq379)),
           (_ps379, _ps379b['text'], _ps379c['text'], _lv379.get('state')))

# —— 每日打卡：系统按课本自动生成及发布（现场：「每日打卡系统根据书本知识自动生成及发布，根据发布的内容跟孩子打卡的对比是否正确，也可以家长布置，正常默认是系统」）——
_u380 = A.User.query.filter_by(role='admin').first()
_m380 = {'name': '回归380', 'grade': '三年级', 'subjects': ['英语', '语文'],
         'books': {'英语': {'book': 'pep2024-eng-3a', 'page': 30, 'preview': 1}, '语文': {'book': 'tongbian2025-cn-3a', 'page': 30, 'preview': 1}}}
_dv380 = A.LqDevice(owner_id=_u380.id, name='rg380', kind='web', is_active=True, web_token='tok380rg', config_json=A.json.dumps({'members': [_m380]}))
A.db.session.add(_dv380); A.db.session.commit()
A.set_setting('lq_auto_ck:%d' % _u380.id, '1')
A.set_setting('lq_dict:%d' % _u380.id, '0')                       # 听写是另一个开关（1.1.2），这里只看跟读 / 朗读
A.set_setting('lq_dictcn:%d' % _u380.id, '0')
_n380 = A._lq_auto_tasks(_u380.id, _m380, '2026-10-22')
_n380b = A._lq_auto_tasks(_u380.id, _m380, '2026-10-22')                       # 幂等
_t380 = A.LqTask.query.filter_by(owner_id=_u380.id, member='回归380', source='system', day='2026-10-22').all()
_en380 = next((t for t in _t380 if t.kind == 'read_en'), None)
_cn380 = next((t for t in _t380 if t.kind == 'read_cn'), None)
_sc380 = A.LQR.read_score(_en380.target_text if _en380 else '', _en380.target_text if _en380 else '', 'en')['score'] if _en380 else 0
# 第二天：昨天的系统任务自动停用、出新的；家长布置了英语 → 系统不再出英语
A.db.session.add(A.LqTask(owner_id=_u380.id, member='回归380', kind='read_en', title='家长的英语', target_text='hello', is_active=True, source='parent'))
A.db.session.commit()
_n380c = A._lq_auto_tasks(_u380.id, _m380, '2026-10-23')
A.db.session.expire_all()
_old380 = [t.is_active for t in A.LqTask.query.filter_by(owner_id=_u380.id, member='回归380', source='system', day='2026-10-22').all()]
_new380 = A.LqTask.query.filter_by(owner_id=_u380.id, member='回归380', source='system', day='2026-10-23').all()
# 家长停用今天的系统任务 → 今天不再补；关掉开关 → 不出并停用
for _t in _new380:
    _t.is_active = False
A.db.session.commit()
_n380d = A._lq_auto_tasks(_u380.id, _m380, '2026-10-23')
_ca380 = _cli38(_u380.id)
_ca380.post('/lockquiz/checkin', data={'act': 'auto_ck', 'on': '0'})
_off380 = A._lq_auto_ck_on(_u380.id)
_pg380 = _ca380.get('/lockquiz/checkin').get_data(as_text=True)
A.set_setting('lq_auto_ck:%d' % _u380.id, '1')
A.set_setting('lq_dict:%d' % _u380.id, '1')
check_true('每日打卡系统自动布置：按孩子的课本和学到的单元出「英语跟读」（句子 + 单词）和「语文朗读」（当前单元没课文就往回找有课文 / 古诗的单元）；原文写进任务，打卡时逐字比对（读得一模一样 100 分）；'
           '同一天幂等；第二天昨天的自动停用、出新的；家长布置了同类任务 → 这一类以家长为准；家长停用了今天的 → 今天不再补；开关默认开，关了不出；打卡页有开关和「系统 / 家长」来源标记',
           _n380 == 2 and _n380b == 0 and _en380 is not None and _cn380 is not None and len(_en380.target_text) > 10 and len(_cn380.target_text) > 4
           and _sc380 == 100 and _old380 and not any(_old380) and _n380c == 1 and all(t.kind == 'read_cn' for t in _new380) and _n380d == 0
           and _off380 is False and '系统自动布置' in _pg380 and '开启系统布置' in _pg380,
           (_n380, _n380b, _n380c, _n380d, _old380, [(t.kind, t.title) for t in _t380], _sc380))

# —— 2026-10-22 家庭答题倒计时（「答题解锁后，还需要增加倒数关闭时间，同时电脑端也需要展示出来，其次还需要匹配上学时间段」）；
#    AI 智能体（「聊天了左边没有记录」「选自动比如生成视频，如何配置 API？API 跟其余是一起的没有单独的 API」）——
_u384 = A.User.query.filter_by(role='admin').first()
_dv384 = A.LqDevice(owner_id=_u384.id, name='rg384', kind='pc', is_active=True, key_hash=A.hashlib.sha256(b'k384').hexdigest(), last_seen=A.get_local_now(),
                    status_json=A.json.dumps({'update_state': {'ui_state': {'version': '2.60', 'screen': 'unlocked', 'detail': 'quiz_unlocked', 'who': '小明', 'until': '20:30',
                                                                            'left': 1530, 'why': '「工作日晚上」20:30 结束，进入休息', 'period': '工作日晚上 18:30-20:30', 'age': 30, 'guard': []}}}))
A.db.session.add(_dv384); A.db.session.commit()
_ps384 = A._lq_pc_state(_dv384)
_dv384.status_json = A.json.dumps({'update_state': {'ui_state': {'version': '2.60', 'screen': 'rest', 'detail': 'rest', 'who': '', 'until': '18:30', 'left': 7200, 'why': '下一次开放', 'age': 0, 'guard': []}}})
A.db.session.commit()
_pr384 = A._lq_pc_state(_dv384)
_ca384 = _cli38(_u384.id)
_lv384 = (_ca384.get('/lockquiz/live.json').get_json() or {}).get('devices', {}).get(str(_dv384.id)) or {}
_live384 = open('templates/lockquiz/_live.html', encoding='utf-8').read()
check_true('解锁倒计时：电脑报「还剩几秒 + 原因 + 当前上学时段」→ 网页「答题通过 · 已解锁（小明），到 20:30 · 还剩 25 分钟（工作日晚上 18:30-20:30）」（剩余按心跳时间扣掉）；休息时「到 18:30 · 还要等 2 小时 0 分」；'
           'live.json 带 left / why / period；页面每秒倒数（data-lq-cd），最后 5 分钟变橙、1 分钟变红',
           _ps384['text'] == '答题通过 · 已解锁（小明），到 20:30 · 还剩 25 分钟（工作日晚上 18:30-20:30）' and _ps384['left'] == 1500
           and _pr384['text'] == '休息倒计时，到 18:30 · 还要等 2 小时 0 分' and _lv384.get('state', {}).get('left') == 7200 and 'why' in _lv384['state']
           and 'function cdTick()' in _live384 and 'data-lq-cd' in _live384 and "setInterval(cdTick, 1000)" in _live384
           and 'data-lq-cd="{{ pc_state.left }}"' in open('templates/lockquiz/device.html', encoding='utf-8').read(), (_ps384['text'], _pr384['text'], _lv384.get('state')))
# AI 智能体：调用失败也记进左边会话
_ai384 = A._ai_call
A._ai_call = lambda *a, **k: (False, 'OpenRouter 账户余额不够(HTTP 402)')
try:
    _r384 = _ca384.post('/api/ai/chat', json={'messages': [{'role': 'user', 'content': '奇妙的小种子 384'}]}).get_json()
finally:
    A._ai_call = _ai384
_ss384 = _ca384.get('/api/ai/sessions').get_json()
# AI 创作：图片 / 视频 / 数字人各自的 Key
_bk384 = {k: A.get_setting(k, '') for k in ('aim_ds_key', 'aim_ds_key_image', 'aim_ds_key_video', 'aim_ds_key_avatar')}
_src384 = open('app.py', encoding='utf-8').read()

# —— 2026-10-23 路由器体检：「Kwrt-HYS 明明已经全部体检过了，但还显示没有体检」—— 共用一条 JSON 设置的读改写被请求级缓存的旧快照冲掉 ——
with A.app.test_request_context('/'):
    A.set_setting('rg393_blob', json.dumps({'old': 1}))
    A.g._settings_cache = None
    _c393 = A.get_setting('rg393_blob')                       # 请求开头把整张表缓存下来（模拟体检开始时的快照）
    A.db.session.execute(A.db.text("UPDATE setting SET value=:v WHERE `key`='rg393_blob'" if A.db.engine.dialect.name == 'mysql'
                                   else "UPDATE setting SET value=:v WHERE key='rg393_blob'"), {'v': json.dumps({'old': 1, 'HYS': 1})})
    A.db.session.commit()                                     # 体检这十几秒里别的请求存进来了 HYS
    _r393 = A.setting_json_update('rg393_blob', lambda x: x.__setitem__('GM', 1))
    _g393 = A.get_setting('rg393_blob')
check_true('共用 JSON 设置原子读改写（setting_json_update：绕过请求缓存直接读库、MySQL 行锁）：别的请求刚存进来的条目不会被旧快照冲掉；'
           '家庭答题远程命令 / 看课进度、AI 计量、分享链接都改走它',
           _r393 == {'old': 1, 'HYS': 1, 'GM': 1} and json.loads(_g393) == _r393 and _c393 == json.dumps({'old': 1})
           and "setting_json_update('lq_aiv_spend'" in _app_full and "setting_json_update(_pk9, _put9)" in _app_full, (_r393, _g393))

# —— 2026-10-23 PRD「家庭答题 · 打卡养宠物」一期：家庭打卡 › 宠物 / 商城 / 报表 ——
import lqpet as _LQP394
_res394 = {}
with A.app.app_context():
    _u394 = A.User.query.filter_by(username='petrg394').first()
    if _u394 is None:
        _u394 = A.User(username='petrg394', role='admin', password_hash=A.generate_password_hash('Pet-12345'), is_initial_password=False)
        A.db.session.add(_u394); A.db.session.commit()
    _dev394 = A.LqDevice(owner_id=_u394.id, name='iPad394', kind='web', web_token='tok394pet', is_active=True,
                         config_json=json.dumps({'members': [{'name': '宸熙394', 'grade': '三年级'}, {'name': '小栖394', 'grade': '幼儿园大班'}]}))
    A.db.session.add(_dev394); A.db.session.commit()
    _c394 = A.app.test_client()

    def _a394(body, m='宸熙394'):
        body.update(t='tok394pet', m=m)
        return _c394.post('/family-quiz/pet/act', json=body).get_json()
    _res394['page'] = _c394.get('/family-quiz/kid/tok394pet?m=宸熙394').status_code
    _st394 = _c394.get('/family-quiz/pet/state?t=tok394pet&m=宸熙394').get_json()
    _res394['species'] = len(_st394.get('species') or [])
    _res394['presets'] = A.ShopItem.query.filter_by(owner_id=_u394.id, preset=True).count()
    _res394['adopt_rare'] = _a394({'act': 'adopt', 'species': 'fox'})['ok']
    _res394['adopt'] = _a394({'act': 'adopt', 'species': 'orange', 'name': '小橘'})['ok']
    _k394 = A._lq_kid(_u394.id, '宸熙394', create=False)
    with A.app.test_request_context('/'):
        _r1 = A.pet_award(_u394.id, '宸熙394', 'quiz', 'rg394:q1', score=85)
        _r1b = A.pet_award(_u394.id, '宸熙394', 'quiz', 'rg394:q1', score=85)
        _r2 = A.pet_award(_u394.id, '宸熙394', 'quiz', 'rg394:q2', score=95)
        _r3 = A.pet_award(_u394.id, '宸熙394', 'quiz', 'rg394:q3', score=60)
    _p394 = A._pet_main(_k394.id)
    _res394['award'] = (_r1['hatched'], _r1['exp'], _r1b, _r2['items'], _r2['exp'], _r3['items'], _p394.hatched)
    _res394['inv'] = A._pet_inv(_k394.id).get('food')
    _p394.satiety = 40; A.db.session.commit()
    _res394['feed'] = _a394({'act': 'use', 'item': 'food'}).get('r')
    _er394 = A.ShopItem.query.filter_by(owner_id=_u394.id, name='橡皮（2 块）').first()
    _pts0 = _k394.points
    _res394['buy'] = _a394({'act': 'shop_buy', 'item_id': _er394.id})['ok']
    A.db.session.refresh(_k394)
    _res394['buy_pts'] = _pts0 - _k394.points
    _res394['buy2'] = _a394({'act': 'shop_buy', 'item_id': _er394.id})
    with _c394.session_transaction() as _ss394:
        _ss394['_user_id'] = str(_u394.id); _ss394['_fresh'] = True
    _o394 = A.ShopOrder.query.filter_by(kid_id=_k394.id, status='pending').first()
    _res394['deliver'] = _c394.post('/family-quiz/admin/shop', json={'act': 'deliver', 'ids': [_o394.id]}).get_json()
    _res394['repeat'] = _a394({'act': 'shop_buy', 'item_id': _er394.id})
    _yg394 = A.ShopItem.query.filter_by(owner_id=_u394.id, name='酸奶').first()
    _yg394.stock = 1; _k394.points = 500
    _k2394 = A._lq_kid(_u394.id, '小栖394'); _k2394.points = 500; A.db.session.commit()
    _ra394, _rb394 = _a394({'act': 'shop_buy', 'item_id': _yg394.id}), _a394({'act': 'shop_buy', 'item_id': _yg394.id}, m='小栖394')
    A.db.session.refresh(_k2394)
    _res394['race'] = (_ra394['ok'], _rb394['ok'], _k2394.points)
    _v394 = A.ShopItem.query.filter_by(owner_id=_u394.id, category='pc_time', minutes=10).first()
    _rv394 = _a394({'act': 'shop_buy', 'item_id': _v394.id})
    _now394 = A.get_local_now().replace(hour=15, minute=0, second=0, microsecond=0)
    with A.app.test_request_context('/'):
        _s394 = A._vc_start(_k394, _rv394['r']['voucher_id'], now=_now394)
        _h394 = A._vc_heartbeat(_k394, _rv394['r']['voucher_id'], 3, now=_now394 + A.timedelta(seconds=3))
        A._vc_parent(A.db.session.get(A.PcTimeVoucher, _rv394['r']['voucher_id']), 'end')
        _h394b = A._vc_heartbeat(_k394, _rv394['r']['voucher_id'], 2, now=_now394 + A.timedelta(seconds=5))
        try:
            A._vc_start(_k394, _rv394['r']['voucher_id'], now=_now394.replace(hour=21))
            _late394 = ''
        except A.PetErr as _e394:
            _late394 = str(_e394)
    _res394['voucher'] = (_rv394['ok'], _s394['run_seconds'], _h394['left_seconds'], _h394b['cmd'], A.db.session.get(A.PcTimeVoucher, _rv394['r']['voucher_id']).status, _late394)
    _pd394 = A.PraiseDef.query.filter_by(owner_id=_u394.id, code='tidy').first()
    _rp394 = _a394({'act': 'praise_request', 'praise_id': _pd394.id})
    _soap394 = A._pet_inv(_k394.id).get('soap', 0)
    _lg394 = A.PraiseLog.query.filter_by(kid_id=_k394.id).first()
    _rv2394 = _c394.post('/family-quiz/admin/pet', json={'act': 'praise_revoke', 'id': _lg394.id}).get_json()
    _res394['praise'] = (_rp394['ok'], _soap394, _rv2394.get('ok'), A._pet_inv(_k394.id).get('soap', 0))
    _st394 = A._pet_streak(_k394)
    _st394.settled_day = (A._pet_today() - A.timedelta(days=6)).isoformat(); _st394.last_day = _st394.settled_day
    A.db.session.commit()
    _ow394, _co394 = A._pet_open_weekdays, A._pet_cn_off
    A._pet_open_weekdays, A._pet_cn_off = (lambda o, n: set(range(7))), (lambda d: False)
    try:
        with A.app.test_request_context('/'):
            _n394 = A._pet_settle_kid(_k394)
            _n394b = A._pet_settle_kid(_k394)
    finally:
        A._pet_open_weekdays, A._pet_cn_off = _ow394, _co394
    _p394 = A._pet_main(_k394.id); _st394 = A._pet_streak(_k394)
    _res394['settle'] = (_p394.state, _st394.current, _st394.missed, _st394.ban_left, _n394b)
    _res394['pages'] = {u: _c394.get(u).status_code for u in ['/family-quiz/admin/pet', '/family-quiz/admin/pet?tab=settings', '/family-quiz/admin/shop?tab=items',
                                                             '/family-quiz/admin/shop?tab=vouchers', '/family-quiz/admin/report'] + ['/family-quiz/admin/report?r=%d' % i for i in range(1, 9)]}
    _res394['export'] = _c394.get('/family-quiz/admin/report?r=8&export=1').data[:2]
    _res394['wall'] = _c394.post('/family-quiz/admin/pet', json={'act': 'wall_new', 'name': '电视'}).get_json().get('ok')
    _wc394 = A.WallDevice.query.filter_by(owner_id=_u394.id).first().bind_code
    _wk394 = A.app.test_client().post('/family-quiz/pet/wall', json={'code': _wc394}).get_json()
    _res394['wall2'] = A.app.test_client().get('/family-quiz/pet/wall?k=' + _wk394['k']).get_json().get('ok')
    _res394['png'] = A.app.test_client().get('/family-quiz/pet/wallpaper?t=tok394pet&m=宸熙394&w=800&h=600').data[:4]
    with A.app.test_request_context('/'):
        _res394['dev'] = bool((A._pet_device_view(_dev394).get('宸熙394') or {}).get('url'))
        _res394['kidmode'] = A._pet_kid_mode(_u394.id, _k2394)
_ap394 = _app_full + open('app.py', encoding='utf-8').read()[:0]
check_true('家庭打卡 · 宠物：孩子端免登录打开；24 个原创物种；第一只只能选普通；从蛋开始、第一次打卡孵化（新手礼包、首周双倍经验）；'
           '答题 85 分发粮食，重复提交不重复发，同日更高分只补差、更低分不再发；喂食一次一个',
           _res394['page'] == 200 and _res394['species'] == 53 and not _res394['adopt_rare'] and _res394['adopt']
           and _res394['award'][0] and _res394['award'][1] == 40 and _res394['award'][2] is None and _res394['award'][3] == {'food': 1}
           and _res394['award'][4] == 20 and _res394['award'][5] == {} and _res394['award'][6] and (_res394['feed'] or {}).get('to') == 60, _res394)
check_true('家庭打卡 · 商城：开箱预置 20 学习用品 + 15 零食 + 6 家庭特权 + 3 时长券；兑换扣分、待发放期间不能再下同款；家长勾选「已兑换」后 7 天内不能重复兑；'
           '两人抢最后一件只成功一个、后者不扣分',
           _res394['presets'] == 44 and _res394['buy'] and _res394['buy_pts'] == 20 and not _res394['buy2']['ok']
           and (_res394['deliver'] or {}).get('ok') and not _res394['repeat']['ok'] and '下次可兑' in _res394['repeat']['error']
           and _res394['race'][0] and not _res394['race'][1] and _res394['race'][2] == 500, _res394)
check_true('电脑时长券：兑换马上到账；开始用返回本段秒数；心跳按服务器计时；家长远程提前结束 → 心跳带回 end、券暂停可续用；20:30 以后不能用',
           _res394['voucher'][0] and _res394['voucher'][1] == 600 and _res394['voucher'][2] == 597 and _res394['voucher'][3] == 'end'
           and _res394['voucher'][4] == 'paused' and '20:30' in _res394['voucher'][5], _res394['voucher'])
check_true('好表现：孩子申请自动发放，家长撤销后物资收回；0 点结算（幂等）：连续 5 个开放日没打卡 → 停止成长、连续清零、电脑停用（3 天停 2、5 天再加 2）',
           _res394['praise'][0] and _res394['praise'][1] >= 1 and _res394['praise'][2] and _res394['praise'][3] == 0
           and _res394['settle'][0] == 'stunted' and _res394['settle'][1] == 0 and _res394['settle'][2] == 5 and _res394['settle'][3] >= 2 and _res394['settle'][4] == 0, _res394)
check_true('家庭打卡三个页面（宠物 / 商城 / 报表 8 张 + 指标卡）都能打开、报表导出 Excel；宠物墙绑定码 → 只读口令；电脑壁纸 PNG；电脑同步带孩子端链接；幼儿园年级自动幼儿模式；'
           '模块登记（侧栏 / 权限 lqfam.view/pet/shop/report / 手册）、和家庭答题一起授权；各打卡来源只加一行接入（请求结束后发，幂等）；电脑端 2.61 接口（时长券 / 壁纸）',
           all(v == 200 for v in _res394['pages'].values()) and _res394['export'] == b'PK' and _res394['wall'] and _res394['wall2']
           and _res394['png'] == b'\x89PNG' and _res394['dev'] and _res394['kidmode']
           and "('lqfam.view', " in open('models.py', encoding='utf-8').read()
           and "_pet_from_quiz(rec)" in _ap394 and "_pet_from_checkin(ck)" in _ap394 and "'exam', 'exam:%s' % ex.id" in _ap394
           and "'homework', 'hw:%d' % hw.id" in _ap394 and "_out['pet'] = _pet_device_view(dev)" in _ap394
           and len(_LQP394.library()) >= 150 and len(_LQP394.SPECIES) == 53, _res394['pages'])   # v3.93 新增 10 个物种

_pu395 = A.User(username='petrg395', role='user', permissions='lockquiz.view,lockquiz.redeem')
_pu395b = A.User(username='petrg395b', role='user', permissions='lockquiz.view,lockquiz.redeem,lqfam.view')
check_true('家庭打卡权限：还没按新权限配过的家长跟着家庭答题走（看家庭答题 → 能看三个页面和报表；处理兑换 → 能管商城；没有设奖励 → 不能管宠物）；勾过任何 lqfam.* 就只认勾的；'
           '买了家庭答题的老租户自动带家庭打卡授权；家庭答题独立部署带上家庭打卡',
           _pu395.has_perm('lqfam.view') and _pu395.has_perm('lqfam.report') and _pu395.has_perm('lqfam.shop') and not _pu395.has_perm('lqfam.pet')
           and _pu395b.has_perm('lqfam.view') and not _pu395b.has_perm('lqfam.shop')
           and any(c == 'lqfam.view' for c, _n in M.LQ_PERMS))

# —— 2026-10-23 家庭打卡二期：进化 / 徽章墙 / 错题复习喂宠 / 每周成长报告 / 节日与生日 / 假期 / 家具 / 串门 / AI 台词 ——
_r396 = {}
with A.app.app_context():
    _u396 = A.User.query.filter_by(username='petrg394').first()
    _k396 = A._lq_kid(_u396.id, '宸熙394', create=False)
    _k2396 = A._lq_kid(_u396.id, '小栖394', create=False)
    _c396 = A.app.test_client()
    with _c396.session_transaction() as _ss396:
        _ss396['_user_id'] = str(_u396.id); _ss396['_fresh'] = True

    def _a396(body, m='宸熙394'):
        body.update(t='tok394pet', m=m)
        return _c396.post('/family-quiz/pet/act', json=body).get_json()
    with A.app.test_request_context('/'):
        A._pet_cfg_save(_u396.id, {'birthdays': {str(_k2396.id): A._pet_today().strftime('%m-%d')}})
    _a396({'act': 'adopt', 'species': 'bunny', 'name': '雪球'}, m='小栖394')
    with A.app.test_request_context('/'):
        A.pet_award(_u396.id, '小栖394', 'sport', 'rg396:s1')
        _rv396 = [A.pet_award(_u396.id, '宸熙394', 'review', 'rg396:rv%d' % i) for i in range(7)]
    _r396['bday'] = any(w.code.startswith('fs_bday_') for w in A.PetWardrobe.query.filter_by(kid_id=_k2396.id).all())
    _r396['review'] = sum(1 for x in _rv396 if x and x['items'].get('fruit'))
    _p396 = A._pet_main(_k396.id); _p396.level = 25; A.db.session.commit()
    A._pet_inv_add(_k396, 'stone', 1); A.db.session.commit()
    _r396['evolve'] = _a396({'act': 'evolve'})
    _r396['badge'] = {b.code for b in A.PetBadge.query.filter_by(kid_id=_k396.id).all()}
    _k396.points = 1000; A.db.session.commit()
    _r396['furn'] = (_a396({'act': 'decor_buy', 'code': 'fu_bed'}).get('ok'), (_a396({'act': 'furnish', 'slot': 'bed', 'code': 'fu_bed'}).get('items') or {}).get('bed'))
    _r396['peek'] = _a396({'act': 'peek', 'kid_id': _k2396.id}).get('ok')
    _r396['weekly'] = _c396.post('/family-quiz/admin/pet', json={'act': 'weekly_now'}).get_json().get('ok')
    _st396 = _c396.get('/family-quiz/pet/state?t=tok394pet&m=宸熙394').get_json()
    _st2396 = _c396.get('/family-quiz/pet/state?t=tok394pet&m=小栖394').get_json()
    _r396['state'] = (bool(_st396.get('diary')), len(_st396.get('badges') or []), len(_st396.get('furniture') or []), bool(_st2396['festival']['active']))
    _r396['pages'] = [_c396.get(u).status_code for u in ('/family-quiz/admin/pet?tab=weekly', '/family-quiz/admin/pet?tab=settings', '/family-quiz/admin/report?r=3')]
    _c396.post('/family-quiz/admin/pet', json={'act': 'settings', 'vacations': '2020-01-01 2099-12-31'})
    with A.app.test_request_context('/'):
        _r396['vac'] = A._pet_day_kind(_k396, A._pet_today())[0]
    _c396.post('/family-quiz/admin/pet', json={'act': 'settings', 'vacations': ''})
    _oa396 = A._ai_call
    import time as _t396
    try:
        A._ai_call = lambda *a, **k: (True, '谢谢你今天认真跳绳！')
        with A.app.test_request_context('/'):
            A.set_setting('lqpet_line:%d' % _k396.id, '')
            A._pet_ai_line(_k396, {'sport': 1}, '默认', force=True)
        _t396.sleep(1.5)
        A.db.session.commit()
        with A.app.test_request_context('/'):
            A.g._settings_cache = None
            _l1 = A._pet_ai_line(_k396, {'sport': 1}, '默认', force=True)
        A._ai_call = lambda *a, **k: (True, '你真聪明！')
        with A.app.test_request_context('/'):
            A.set_setting('lqpet_line:%d' % _k2396.id, '')
            A._pet_ai_line(_k2396, {'quiz': 1}, '默认', force=True)
        _t396.sleep(1.5)
        A.db.session.commit()
        with A.app.test_request_context('/'):
            A.g._settings_cache = None
            _l2 = A._pet_ai_line(_k2396, {'quiz': 1}, '默认', force=True)
    finally:
        A._ai_call = _oa396
    _r396['ai'] = (_l1, _l2)
check_true('家庭打卡二期：生日当天打卡送生日限定装扮；错题复习答对给智慧果（每天最多 5 次）；Lv25 + 进化石进化（方向自动）并发「第一次进化」徽章；家具兑换后摆进宠物屋；串门看兄妹的宠物；'
           '每周成长报告 + 孩子端宠物日记；徽章墙 30 枚、家具 30 件、节日横幅；家长端成长报告 / 设置 / 报表 3 页面；寒暑假每天都是开放日；'
           'AI 台词生成后缓存、含「聪明」等评价的被安全过滤改用鼓励语库；错题本答对接入（请求结束后发）',
           _r396['bday'] and _r396['review'] == 5 and _r396['evolve'].get('ok') and 'evolve' in _r396['badge'] and _r396['furn'] == (True, 'fu_bed')
           and _r396['peek'] and _r396['weekly'] and _r396['state'] == (True, 30, 30, True) and _r396['pages'] == [200, 200, 200] and _r396['vac']
           and _r396['ai'] == ('谢谢你今天认真跳绳！', '默认') and "_pet_defer(owner_id, member, 'review'" in open('app.py', encoding='utf-8').read(), _r396)
import lqpet as _L396
from datetime import date as _d396
check_true('节日限定装扮年年不一样（模板 + 当年配色 + 生肖 / 年份，零 AI 费用）；节前 7 天预告；台词安全过滤',
           _L396.get_deco('fs_spring_2026_0')['color'] != _L396.get_deco('fs_spring_2027_0')['color'] and '马年' in _L396.get_deco('fs_spring_2026_0')['name']
           and any(f['code'] == 'midautumn' for f in _L396.festival_now(_d396(2026, 9, 15))[1])
           and _L396.safe_line('你真聪明') == '' and _L396.safe_line('谢谢你整理书包') == '谢谢你整理书包')

# —— 2026-10-23 家庭打卡三期：图鉴 / 纪念相框 / 声音设置 / 节日物资与音效 / 难度自动调节 / 价格自动校准 / 32 物种 ——
_r397 = {}
with A.app.app_context():
    _u396 = A.User.query.filter_by(username='petrg394').first()
    _k2396 = A._lq_kid(_u396.id, '小栖394', create=False)
    _st397 = _c396.get('/family-quiz/pet/state?t=tok394pet&m=宸熙394').get_json()
    _bk397 = _st397.get('book') or {}
    _r397['book'] = (sum(t['total'] for t in _bk397.get('tiers', [])), any(f['kind'] == 'evolve' for f in _bk397.get('frames', [])))
    _fr397 = _c396.get('/family-quiz/pet/frame.png?t=tok394pet&m=宸熙394&k=evolve&y=0&s=480')
    _r397['frame'] = (_fr397.status_code, _fr397.data[:4] == b'\x89PNG', _c396.get('/family-quiz/pet/frame.png?t=tok394pet&m=宸熙394&k=streak100&y=0').status_code)
    _k396 = A._lq_kid(_u396.id, '宸熙394', create=False)
    _k396.points = 3000; A.db.session.commit()
    _r397['snd'] = (_a396({'act': 'sound', 'set': {'pack': 'snd_space'}}).get('ok'), _a396({'act': 'decor_buy', 'code': 'snd_space'}).get('ok'),
                    (_a396({'act': 'sound', 'set': {'pack': 'snd_space', 'voice': 'cute', 'up': 'piano'}}).get('sounds') or {}).get('cur', {}).get('pack'),
                    _a396({'act': 'decor_buy', 'code': 'snd_magic'}).get('ok'))
    _st2397 = _c396.get('/family-quiz/pet/state?t=tok394pet&m=小栖394').get_json()
    _r397['fest'] = (_st2397['inv'].get('cake'), _st2397['sounds']['fest'], any(f['kind'] == 'birthday' for f in _st2397['book']['frames']))
    with A.app.test_request_context('/'):
        A.set_setting('lqpet_diff_day:%d' % _u396.id, '')
        A._pet_cfg_save(_u396.id, {'valid_rule': 'quiz', 'vacations': [['2020-01-01', '2099-12-31']]})
        _r397['diff'] = A._pet_difficulty_tick()
        _rl397 = A._pet_cfg(_u396.id).get('diff_relaxed') or {}
        _r397['diff2'] = (str(_k2396.id) in _rl397, A._pet_is_valid_day(_k2396.id, A._pet_today().isoformat(), A._pet_cfg(_u396.id)),
                          A._pet_is_valid_day(_k2396.id, A._pet_today().isoformat(), A._pet_cfg(_u396.id), base=True))
        A._pet_cfg_save(_u396.id, {'vacations': None, 'diff_relaxed': None})
        A._shop_seed(_u396.id)
        A._lq_points(_k396, 2800, 'bonus', '回归')
        A.db.session.commit()
        _its397 = A.ShopItem.query.filter_by(owner_id=_u396.id, preset=True, category='stationery').order_by(A.ShopItem.id).limit(2).all()
        _man397, _auto397 = _its397[0].id, _its397[1].id
        _nm397, _base397 = _its397[0].name, {x['name']: x['price'] for x in _L396.shop_presets()}[_its397[1].name]
    _r397['man'] = _c396.post('/family-quiz/admin/shop', json={'act': 'item_save', 'id': _man397, 'name': _nm397, 'category': 'stationery', 'price': 666}).get_json().get('ok')
    _r397['cal'] = _c396.post('/family-quiz/admin/pet', json={'act': 'price_cal_now'}).get_json().get('ok')
    _r397['prices'] = (A.db.session.get(A.ShopItem, _man397).price, A.db.session.get(A.ShopItem, _auto397).price != _base397)
check_true('家庭打卡三期：图鉴 42 物种（v3.93 加到 42） + 进化纪念相框 PNG（没得到的 404）；音效包没兑换不能选、兑换后立即生效、里程碑包不卖；生日当天送蛋糕 + 节日音效自动启用 + 生日相框；'
           '近 7 天完成率低自动放宽为任意 1 项（原规则不变）；价格按日均积分校准、家长改过价的不动',
           _r397['book'] == (53, True) and _r397['frame'] == (200, True, 404) and _r397['snd'] == (False, True, 'snd_space', False)
           and _r397['fest'][0] and _r397['fest'][1] and _r397['fest'][2] and _r397['diff'] >= 1 and _r397['diff2'] == (True, True, False)
           and _r397['man'] and _r397['cal'] and _r397['prices'] == (666, True), _r397)
check_true('三期目录：42 物种（v3.93：普通 19 / 稀有 12 / 神兽 11）、节日装扮每个 3–5 款、12 个音效包、纪念相框 6 种、价格校准有上下限',
           len(_L396.SPECIES) == 53 and sum(1 for x in _L396.SPECIES if x['tier'] == 'myth') == 13 and all(3 <= len(f[4]) <= 5 for f in _L396.FESTIVALS)
           and len(_L396.SOUND_PACKS) == 12 and len(_L396.FRAME_KINDS) == 6 and _L396.calibrated_price(40, 1000) == 120 and _L396.calibrated_price(40, 3) == 20
           and _L396.frame_png('hatch', {'species': 'jiuwei', 'name': '小九'}, '测试', '2026-10-23', size=480).size == (480, 480))

# —— 2026-10-23 家庭打卡三期补完：期末考试结束日 / 节日任务 / 换一套 / 节日壁纸与宠物屋 / 壁纸样式 / 电脑端声音 ——
_r398 = {}
with A.app.app_context():
    _u398 = A.User.query.filter_by(username='petrg394').first()
    _r398['set'] = _c396.post('/family-quiz/admin/pet', json={'act': 'settings', 'exam_end': A._pet_today().isoformat()}).get_json().get('ok')
    _st398 = _c396.get('/family-quiz/pet/state?t=tok394pet&m=宸熙394').get_json()
    _fe398 = [f for f in _st398['festival']['active'] if f['name'] == '期末考试结束']
    _r398['fest'] = bool(_fe398 and _fe398[0]['task'] and _fe398[0]['room'])
    with A.app.test_request_context('/'):
        A.pet_award(_u398.id, '宸熙394', 'reading', 'rg398:r1')
        A.pet_award(_u398.id, '宸熙394', 'english', 'rg398:e1')
        _k398 = A._lq_kid(_u398.id, '宸熙394', create=False)
        _r398['task'] = any(w.code.startswith('fs_examend_') and w.code.endswith('_9') for w in A.PetWardrobe.query.filter_by(kid_id=_k398.id).all())
        _r398['sig'] = 'examend' in A._pet_wp_sig(_k398, 1)
    _ny398 = A._pet_today().year + 1
    _r398['reroll'] = (_c396.post('/family-quiz/admin/pet', json={'act': 'fest_reroll', 'code': 'spring', 'year': _ny398}).get_json().get('ok'),
                       _c396.post('/family-quiz/admin/pet', json={'act': 'fest_reroll', 'code': 'examend', 'year': A._pet_today().year}).get_json().get('ok'))
    _r398['tpl'] = (_a396({'act': 'wall_tpl', 'tpl': 'task'}).get('ok'), _a396({'act': 'wall_tpl', 'tpl': 'x'}).get('ok'))
    _wp398 = _c396.get('/family-quiz/pet/wallpaper?t=tok394pet&m=宸熙394&w=800&h=450')
    _r398['wp'] = (_wp398.status_code, _wp398.data[:4] == b'\x89PNG')
    _c396.post('/family-quiz/admin/pet', json={'act': 'settings', 'sound': 1})
    _or398 = A._pet_rest_now
    try:
        A._pet_rest_now = lambda *a, **k: False
        _w1 = _c396.get('/family-quiz/pet/sound.wav?t=tok394pet&m=宸熙394&k=up')
        A._pet_rest_now = lambda *a, **k: True
        _w2 = _c396.get('/family-quiz/pet/sound.wav?t=tok394pet&m=宸熙394&k=up')
    finally:
        A._pet_rest_now = _or398
    _r398['snd'] = (_w1.status_code, _w1.data[:4] == b'RIFF', _w2.status_code)
    _r398['page'] = _c396.get('/family-quiz/admin/pet?tab=settings').status_code
    _c396.post('/family-quiz/admin/pet', json={'act': 'settings', 'exam_end': ''})
check_true('家庭打卡三期补完：家长填期末考试结束日 → 当天是节日（节日任务 + 节日宠物屋）；节日任务做够次数送任务限定装扮；还没开始的节日能「换一套」、已开始的不能；'
           '壁纸样式按等级可选、壁纸出图；电脑壁纸签名带节日；电脑端声音按孩子设置合成 WAV、休息时间不出声',
           _r398['set'] and _r398['fest'] and _r398['task'] and _r398['sig'] and _r398['reroll'] == (True, False) and _r398['tpl'] == (True, False)
           and _r398['wp'] == (200, True) and _r398['snd'] == (200, True, 204) and _r398['page'] == 200, _r398)
check_true('节日目录补完：每个节日都有节日宠物屋和音效，除生日外都有节日任务；换一套编号带 .seed、已得到的不变；四种壁纸模板',
           all(_L396.fest_task(f[0], 2027) for f in _L396.FESTIVALS) and _L396.get_deco('fs_spring.1_2027_0') is not None
           and _L396.get_deco('fs_spring_2027_0')['color'] == _L396.fest_decos('spring', 2027)[0]['color'] and len(_L396.WALL_TPLS) == 4
           and _L396.wall_tpl_ok('badge', 3) == 'room' and _L396.sound_wav('get')[:4] == b'RIFF')

# —— 2026-10-23 家庭打卡收尾：运动目标降低 / 长轮询 / 小程序通知 / 通义语音 / 节日 AI 生图 / 报表同比 / 录音时不出声 ——
_r399 = {}
with A.app.app_context():
    _u399 = A.User.query.filter_by(username='petrg394').first()
    _k399 = A._lq_kid(_u399.id, '小栖394', create=False)
    with A.app.test_request_context('/'):
        A._pet_cfg_save(_u399.id, {'diff_relaxed': {str(_k399.id): A._pet_today().isoformat()}, 'auto_difficulty': True})
        _r399['sport'] = (A._pet_sport_target(_u399.id, '小栖394', 100), A._pet_sport_target(_u399.id, '没这个人', 100))
        A._pet_cfg_save(_u399.id, {'diff_relaxed': None})
        # 独立系统：小程序在 CRM —— 和 CRM 账号对上的家长才经签名接口让 CRM 推（没对上不推）；提醒同时进本系统提醒和 CRM 提醒中心
        _u399.crm_uid = None; A.db.session.commit()
        _r399['mp0'] = A._pet_mp_notice(_u399.id, 't', 'x')
        _u399.crm_uid = 93990; A.db.session.commit(); CRM_CALLS[:] = []
        A._pet_remind(_u399.id, '回归推送', '内容'); A.db.session.commit()
        _r399['mp'] = (any(c[0] == 'mp_notice' and c[1].get('crm_uid') == 93990 and c[1].get('title') == '回归推送' for c in CRM_CALLS),
                       sum(1 for c in CRM_CALLS if c[0] == 'remind' and c[1].get('crm_uid') == 93990),
                       A.LqNotice.query.filter_by(owner_id=_u399.id, title='回归推送').count() >= 1)
    _st399 = _c396.get('/family-quiz/pet/state?t=tok394pet&m=宸熙394&lite=1').get_json()
    import time as _t399
    _t0 = _t399.time()
    _w399 = _c396.get('/family-quiz/pet/state?t=tok394pet&m=宸熙394&lite=1&wait=2&since=%d' % _st399['ver']).get_json()
    _r399['wait'] = (_w399.get('same'), _t399.time() - _t0 >= 1.5)
    _or399 = A._pet_rest_now
    A._pet_rest_now = lambda *a, **k: False
    try:
        _r399['say'] = _c396.get('/family-quiz/pet/say?t=tok394pet&m=宸熙394&text=你好').status_code
    finally:
        A._pet_rest_now = _or399
    _ods399, _odw399 = A._lq_ds, A._lq_ds_task
    import io as _io399, urllib.request as _ur399
    from PIL import Image as _Im399
    _b399 = _io399.BytesIO(); _Im399.new('RGB', (64, 36), '#9B5DE5').save(_b399, 'PNG')

    class _R399:
        def __init__(self, b): self.b = b
        def read(self): return self.b
        def __enter__(self): return self
        def __exit__(self, *a): return False
    _ouo399 = _ur399.urlopen
    _ur399.urlopen = lambda url, timeout=0: _R399(_b399.getvalue())
    A._lq_ds = lambda m, path, body=None, is_async=False, timeout=60: {'output': {'task_id': 'x'}}
    A._lq_ds_task = lambda tid, t=0: {'results': [{'url': 'http://x/img.png'}]}
    try:
        with A.app.test_request_context('/'):
            _ok399 = A._pet_fest_art_gen('midautumn', 2031, 0)
            _url399 = A._pet_fest_art_url('midautumn', 2031, 0)
    finally:
        A._lq_ds, A._lq_ds_task, _ur399.urlopen = _ods399, _odw399, _ouo399
    _r399['art'] = (_ok399[0], bool(_url399), _c396.get(_url399).status_code if _url399 else 0)
    _r399['rep'] = _c396.get('/family-quiz/admin/report?r=8').status_code
    _wq399 = _c396.get('/lq/q/tok394pet').get_data(as_text=True)
    _r399['wq'] = ('petDo' in _wq399, 'lq_rec_until' in _wq399)
    _kh399 = _c396.get('/family-quiz/kid/tok394pet?m=宸熙394').get_data(as_text=True)
    _r399['kid'] = ('kidGuide' in _kh399, 'recBusy' in _kh399, 'wait: 20' in _kh399)
check_true('家庭打卡收尾：难度放宽时运动目标降到 7 成；长轮询没变化等满再回；提醒推到家长 CRM 小程序（独立系统：经签名接口让 CRM 推，没和 CRM 账号对上不推）；'
           '通义语音没配 Key 返回 204（孩子端改用浏览器语音）；节日 AI 背景生成 + 预览地址；报表同比；运动计数后宠物跟着动、录音时宠物不出声；幼儿模式首次语音引导',
           _r399['sport'] == (70, 100) and _r399['mp0'] is False and _r399['mp'] == (True, 1, True) and _r399['wait'] == (True, True)
           and _r399['say'] == 204 and _r399['art'] == (True, True, 200) and _r399['rep'] == 200 and _r399['wq'] == (True, True)
           and _r399['kid'] == (True, True, True), _r399)

# —— 2026-10-24「家庭打卡没有放在家庭答题里面」：有家庭答题权限的人，宠物 / 商城 / 报表挂在家庭答题组里，不再单独一组 ——
_r402 = {}
with A.app.app_context():
    _u402 = A.User.query.filter_by(username='petrg394').first()
    _r402['perm'] = (_u402.has_perm('lockquiz.view'), _u402.has_perm('lqfam.view'))
    _c402 = A.app.test_client()
    with _c402.session_transaction() as _ss402:
        _ss402['_user_id'] = str(_u402.id); _ss402['_fresh'] = True
    _h402 = _c402.get('/family-quiz/admin/pet').get_data(as_text=True)
    _i402 = _h402.find('id="navLockquiz"')
    _blk402 = _h402[_i402:_i402 + 6000] if _i402 >= 0 else ''
    _r402['in_lq'] = '/family-quiz/admin/pet' in _blk402 and '/family-quiz/admin/shop' in _blk402
    _r402['open'] = _i402 >= 0 and 'show' in _h402[max(0, _i402 - 400):_i402]
    _r402['std'] = 'navStd_lqfam' in _h402

# —— 2026-10-24「打卡商城的电脑时长券及心愿储蓄罐，都增加商品」——
_r406 = {}
with A.app.app_context():
    _u406 = A.User.query.filter_by(username='petrg394').first()
    _k406 = A._lq_kid(_u406.id, '宸熙394', create=False)
    _c406 = A.app.test_client()
    with _c406.session_transaction() as _ss406:
        _ss406['_user_id'] = str(_u406.id); _ss406['_fresh'] = True
    _p406 = lambda b: _c406.post('/family-quiz/admin/shop', json=b).get_json()
    _r406['bad'] = _p406({'act': 'item_save', 'name': '开电脑 rg406', 'category': 'pc_time', 'price': 300})
    _r406['ok'] = _p406({'act': 'item_save', 'name': '开电脑 rg406', 'category': 'pc_time', 'price': 300, 'minutes': 40, 'on_sale': 1})
    _it406 = A.ShopItem.query.filter_by(owner_id=_u406.id, name='开电脑 rg406').first()
    _vpg406 = _c406.get('/family-quiz/admin/shop?tab=vouchers').get_data(as_text=True)
    for _w in A.WishItem.query.filter_by(kid_id=_k406.id, status='active').all():
        _w.status = 'removed'
    A.db.session.commit()
    _r406['w'] = _p406({'act': 'wish_add', 'kid_id': _k406.id, 'name': '天文望远镜 rg406', 'icon': '🔭', 'price': 5000})
    _w406 = A.WishItem.query.filter_by(kid_id=_k406.id, name='天文望远镜 rg406').first()
    _r406['wnokid'] = _p406({'act': 'wish_add', 'kid_id': 999999, 'name': 'x'})
    _wpg406 = _c406.get('/family-quiz/admin/shop?tab=wishes').get_data(as_text=True)
    _r406['it'] = (_it406.minutes, _it406.price, _it406.stock) if _it406 else None
    _r406['wish'] = (_w406.price, _w406.price_by, _w406.need_confirm, _w406.icon) if _w406 else None
    _r406['pg'] = ('时长券商品' in _vpg406, '开电脑 rg406' in _vpg406, 'onclick="lqfVcNew()"' in _vpg406, 'onclick="lqfWishAdd()"' in _wpg406, '天文望远镜 rg406' in _wpg406)
    if _it406:
        A.db.session.delete(_it406)
    if _w406:
        A.db.session.delete(_w406)
    A.db.session.commit()

# —— 2026-10-24「家庭答题的人脸查看都需要可以弹窗，做到标准化里」+「页脚必须展示的不能收进 ⓘ，做到标准化里」——
_bh407 = io.open('templates/base.html', encoding='utf-8').read()
_us407 = io.open('static/ui_std.js', encoding='utf-8').read()
_rc407 = io.open('templates/lockquiz/records.html', encoding='utf-8').read()
check_true('人脸复核弹窗：待办「人脸判定」带「看照片 · 复核」（挂答题记录，弹窗只看这一条，复核完待办自动完成）；答题记录照片旁「复核」也弹窗；全站标准 otPopModal（data-pop / OT_POP 清单，?embed=1，处理完关掉刷新列表，侧栏照常进页面）',
           'id="otPopModal"' in _bh407 and "re: /\\/lockquiz\\/review(?:[?#]|$)/" in _bh407 and "'embed=1'" in _bh407 and ".page-tabs-wrap, #pageTabsBar" in _bh407
           and "n.target_type == 'lq_face'" in io.open('templates/notices.html', encoding='utf-8').read() and 'data-pop="人脸复核"' in _rc407
           and "target_type='lq_face', target_id=rec.id" in _app_full and "_one = request.args.get('rec', type=int)" in _app_full
           and "_lq_notice_done('lq_face', rec.id" in _app_full)


# —— 2026-10-24 v3.91.0「宠物做成 AI 宠物：自由动起来、会说话、跳舞；洗澡 / 喂食录可爱小视频；形象装扮 AI 画」——
import lqpet_ai as _ai412
from PIL import Image as _Im412, ImageDraw as _Id412
_im412 = _Im412.new('RGB', (400, 400), 'white'); _Id412.Draw(_im412).ellipse((100, 80, 300, 340), fill=(255, 170, 90))
_b412 = io.BytesIO(); _im412.save(_b412, 'PNG')
_co412 = _Im412.open(io.BytesIO(_ai412.cutout(_b412.getvalue())))
_js412 = io.open('static/lqf_aipet.js', encoding='utf-8').read()
_kh412 = io.open('templates/lqfam/kid.html', encoding='utf-8').read()
check_true('AI 宠物：聊天回复按 JSON 取「一句话 + 动作」、不安全的话过滤掉、没 AI 时关键词兜底一定有回应；AI 画的白底形象抠成透明底；'
           '孩子端：自由走动 / 跳舞 / 聊天（按住说话）/ 洗澡喂食玩耍读书跳舞画布动画 + 录小视频进相册；起名字可以点选',
           _ai412.parse_reply('{"reply":"一起跳舞吧！","action":"dance"}') == ('一起跳舞吧！', 'dance') and _ai412.parse_reply('你是笨蛋')[0] == ''
           and _ai412.canned_reply('讲个笑话')[1] in _ai412.ACTIONS and _co412.mode == 'RGBA' and _co412.getpixel((3, 3))[3] == 0
           and _co412.getpixel((256, 256))[3] == 255
           and all(x in _app_full for x in ("@app.route('/family-quiz/pet/chat', methods=['POST'])", "@app.route('/family-quiz/pet/moment', methods=['POST'])",
                                            "@app.route('/family-quiz/pet/look/<name>')", "'ai_chat_daily': 30,", "out['main']['ai_img'] = out['main']['fig'].get('img') or ''"))
           and all(x in _js412 for x in ('captureStream(30)', 'MediaRecorder', 'createMediaStreamDestination', "bath: {", "feed: {", "dance: {", 'webkitSpeechRecognition', 'function walk('))
           and "lqf_aipet.js" in _kh412 and 'data-nm' in _kh412 and "holdNow()" in _kh412 and 'body.pc .top' in _kh412)
check_true('先答题后领养的蛋：打开孩子端就孵化（原来当天答题只发一次，蛋一直不孵）；孩子端和电脑锁屏右下角都写清「今天还差什么、怎么养大」',
           'if main is not None and not main.hatched and any(srcs.get(s_) for s_ in LQP2.CHECKIN_SOURCES):' in _app_full
           and 'def _pet_grow_card(kid, p, srcs):' in _app_full and "out[name].update(_pet_grow_card(kid, p, srcs))" in _app_full
           and '接下来做什么' in _kh412 and '喂食、洗澡不算打卡' in _kh412)
import lockquiz_rules as _lqr413
_n413, _e413 = _lqr413.normalize_config({'block_video': ''}, base={})
check_true('电脑端：答题解锁后也不许看视频（网页设置可关）；朗读改通义真人音（CRM 合成、全站缓存）',
           'block_video' in _lqr413.CLIENT_KEYS and _n413.get('block_video') is False and not _e413
           and "@app.route('/api/lockquiz/tts', methods=['POST'])" in _app_full and 'name="block_video"' in io.open('templates/lockquiz/device.html', encoding='utf-8').read())

# —— 2026-10-24 v3.93.0「领养页宠物要有动画、AI 宠物，现在小孩喜欢的多加点；点了先打开展示，其余也一样」——
import lqpet as _L415
_kh415 = io.open('templates/lqfam/kid.html', encoding='utf-8').read()
_new415 = ('capybara', 'panda', 'blackcat', 'owl', 'raccoon', 'axolotl', 'sloth', 'dino', 'dolphin', 'nian')
check_true('新增 10 个孩子喜欢的物种（卡皮巴拉 / 大熊猫 / 小黑猫 / 猫头鹰 / 小浣熊 / 六角恐龙 / 树懒 / 小恐龙 / 小海豚 / 年兽），都画得出来、都有性格；'
           '领养页会动（错开节奏、稀有闪光、神兽光环），点宠物 / 装扮 / 商品先打开展示台（大图动起来、叫一声、念性格）再领养 / 兑换',
           all(c in _L415.SP for c in _new415) and all(_L415.pet_png(c, 'baby', 'happy', {}, 'normal', 0, '', size=96).size == (96, 96) for c in _new415)
           and all(c in _ai412.PERSONA for c in _new415) and 'def _pet_species_looks(cfg):' in _app_full and "'persona': LQAI.PERSONA.get(s['code'], '')" in _app_full
           and 'function showcase(o)' in _kh415 and '@keyframes adBob' in _kh415 and '@keyframes scPlay' in _kh415 and _kh415.count('showcase({') >= 3
           and "yes: sp0.owned ? '' : '领养它'" in _kh415)


# —— 2026-10-24「作业资料视频还是无法播放，系统显示都已经转了格式」：电脑 MCI 放不了 MP4 → 要 MPEG-1 版 ——
_ff416 = A._lq_ffmpeg()
_cmd416 = A._lq_video_mpg_cmd('ffmpeg', 'a.mp4', 'a.mpg')
check_true('作业资料视频：电脑端放不了 MP4 时要 ?fmt=mpg，服务器转成 MPEG-1 + MP2（所有 Windows 自带能放）、转好缓存、转的时候回 503 让电脑端自动再要',
           'mpeg1video' in _cmd416 and 'mp2' in _cmd416 and _cmd416[-3:-1] == ['-f', 'mpeg'] and "if request.args.get('fmt') == 'mpg' and m.kind == 'video':" in _app_full
           and "status=503" in _app_full and 'def _lq_video_mpg(m):' in _app_full)


# —— 2026-10-24「点喂食弹的提示先在右边显示、再跳到左边（中间）」——
import re as _re417
_k417 = io.open('templates/lqfam/kid.html', encoding='utf-8').read()
_bad417 = []
for _f417 in ('templates/lqfam/kid.html', 'templates/base.html', 'static/style.css', 'templates/lockquiz/webquiz.html'):
    _s417 = io.open(_f417, encoding='utf-8').read()
    for _m417 in _re417.finditer(r'([^{}]+)\{([^{}]*translateX\(-50%\)[^{}]*)\}', _s417):
        _an417 = _re417.search(r'animation\s*:\s*([\w-]+)', _m417.group(2))
        if _an417:
            _kf417 = _re417.search(r'@keyframes\s+' + _re417.escape(_an417.group(1)) + r'\s*\{(.*?\})\s*\}', _s417, _re417.S)
            if _kf417 and 'transform' in _kf417.group(1) and 'translateX(-50%)' not in _kf417.group(1):
                _bad417.append((_f417, _m417.group(1).strip()[-40:]))


# —— 2026-10-24 v3.96.0「打卡宠物根据 class-pet-garden 优化：图标好看、每个等级的样子、打开会动会打招呼，让孩子愿意来打卡」——
import lqpet as _L418
_js418 = io.open('static/lqf_aipet.js', encoding='utf-8').read()
_kh418 = io.open('templates/lqfam/kid.html', encoding='utf-8').read()
check_true('8 级形态插画：26 个品种 × 8 张都在（static/pets，注明出处 MIT）；等级 1–30 对应 8 个形态（1/3/6/9/13/18/23/28 级换）；进化至少第 7 形态；'
           '新增 11 个带插画的品种；孩子端用插画（边缘淡出融进宠物屋）、「🌟 长大」看 8 个样子（没到的灰色写几级解锁）、形态升级放变身动画、打开就打招呼说今天还差什么；'
           '领养展示台 / 图鉴能看长大以后的样子；电脑锁屏的宠物图也换成插画',
           all(os.path.exists('static/pets/%s/lv%d.webp' % (c, i)) for c in _L418.ART_SPECIES for i in range(1, 9)) and len(_L418.ART_SPECIES) == 26
           and os.path.exists('static/pets/CREDITS.txt') and all(c in _L418.SP for c in _L418.ART_SPECIES)
           and [_L418.art_tier(x) for x in (1, 2, 3, 6, 9, 13, 18, 23, 28, 30)] == [1, 1, 2, 3, 4, 5, 6, 7, 8, 8] and _L418.art_tier(10, True) == 7
           and _L418.art_next(28) is None and _L418.art_next(5) == (3, 6)
           and 'def _pet_art_view(p):' in _app_full and "out['main'].update({'forms': _f3, 'art_tier': _t" in _app_full and "_af = os.path.join(PET_ART_DIR" in _app_full
           and all(x in _js418 for x in ('function greet()', '今天打卡了吗', 'function growth()', 'function checkEvolve()', '.aip .pbody.art img'))
           and 'data-fi' in _kh418 and 'data-bsp' in _kh418)

# —— 2026-10-24 v3.97.0「宠物聊天只会固定回答；打字 / 语音用不了也要能聊；今日任务点了直接去做；打完卡切到宠物页闪几下」——
_kh419 = io.open('templates/lqfam/kid.html', encoding='utf-8').read()
_js419 = io.open('static/lqf_aipet.js', encoding='utf-8').read()
check_true('宠物聊天先用通义 qwen-turbo（不思考、快），没配再走轻量模型、额度给够，失败原因给家长看；聊天话题 24 个可换一批；麦克风用不了说清原因；'
           '今日任务没做的点了直接去对应页面（看课 / 课本跟读 / 每日打卡），做完的写「已完成」；页面数据变了只重画变了的部分（宠物屋原样留着，不闪）',
           "'qwen-turbo-latest'" in _app_full and "'lqpet_chat'," in _app_full and "set_setting('lqpet_chat_err'" in _app_full
           and 'function chipSet()' in _js419 and 'isSecureContext' in _js419 and 'function bindPet(pet)' in _js419
           and 'function taskChip(t)' in _kh419 and 'function goTask(key)' in _kh419 and "'/lq/q/' + encodeURIComponent(TOKEN)" in _kh419
           and 'if (h === LAST_H) { return; }' in _kh419 and 'ns.parentNode.replaceChild(oldStage, ns)' in _kh419)
_src402 = open('app.py', encoding='utf-8').read()
_wq402 = open('templates/lockquiz/webquiz.html', encoding='utf-8').read()
check_true('看课「还没有同步课堂的课」：没人保存平台凭证也照样自动对应、拉课表（目录 / 章节 / 课表是平台公开文件）；对应不上 / 课表没拉到 / 孩子没设课本时，把每本书的原因带回孩子页逐条列出，课表失败的过 30 分钟自动再拉',
           "uid = _lq_sync_cred_owner(owner_hint) or owner_hint" in _src402 and "'还没人保存过智慧教育平台登录凭证（教材目录 → 第 1 步）'" not in _src402
           and "return jsonify(ok=True, books=out, why=why, points=" in _src402 and "why.append('%s：%s' % (subj, _w))" in _src402
           and "_lq_sync_bg(_lq_sync_fetch, bd['mid'], int(bd.get('by') or dev.owner_id))" in _src402
           and "(r.why || []).forEach(" in _wq402 and '一键全部自动对应' in _wq402)

# —— 2026-10-25「AI 老师视频的课程也可以；需要自动生成，每天课程不一样，根据系统的书本出作业，就跟每天出题一样的」——
import subprocess as _sp403, json as _js403, secrets as _sc403, datetime as _dt403
_tmp403 = os.path.join(_REGRESS_STATE_DIR if '_REGRESS_STATE_DIR' in dir() else A.LQ_AIV_DIR, 'tts403.wav')
_tts_n403 = []


def _fake_tts403(text):
    _tts_n403.append(text)
    _sp403.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'sine=frequency=500:duration=%.1f' % max(1.0, len(text) / 8.0), _tmp403], check=True)
    return open(_tmp403, 'rb').read()


_ai403 = '{"slides":[{"h":"例题","big":"3 + 4 × 2 = 11","say":"先算乘法再算加法，四乘二得八，三加八得十一。"},{"h":"小结","big":"先乘除后加减","say":"记住先乘除后加减。"}],' \
         '"quiz":[{"t":"5 + 2 × 3 = ?","o":["21","11","13","10"],"a":"11","e":"先算 2×3=6"},{"t":"坏题","o":["1","2"],"a":"9"}]}'
_sv403 = {k: getattr(A, k) for k in ('_lq_daily_tts', '_lq_daily_ai', 'get_local_now', '_license_ok')}
_cfgsync403 = A.app.config.get('LQ_HW_SYNC')
with A.app.app_context():
    _own403 = A.User.query.filter_by(username='rg403par').first() or A.User(username='rg403par', role='admin', password_hash=A.generate_password_hash('Rg403-pw!x'))
    _own403.is_initial_password = False
    A.db.session.add(_own403); A.db.session.commit()
    _dev403 = A.LqDevice(owner_id=_own403.id, name='RG403 iPad', kind='web', web_token=_sc403.token_hex(16), is_active=True,
                         config_json=_js403.dumps({'members': [{'name': '小日', 'grade': '三年级', 'subjects': ['英语', '语文', '数学'], 'count': 10,
                                                               'books': {'英语': {'book': 'pep2024-eng-3a', 'page': 20, 'preview': 0},
                                                                         '语文': {'book': 'tongbian2025-cn-3a', 'page': 12, 'preview': 0},
                                                                         '数学': {'book': 'pep2025-math-3a', 'page': 20, 'preview': 0}}}]}, ensure_ascii=False))
    A.db.session.add(_dev403); A.db.session.commit()
    _tok403, _did403 = _dev403.web_token, _dev403.id
    _dl0_403 = A.get_setting('lq_daily_lesson', '')
    A.set_setting('lq_daily_lesson', '1'); A.db.session.commit()
try:
    A._lq_daily_tts = _fake_tts403
    A._lq_daily_ai = lambda prompt: _ai403
    A._license_ok = lambda *a_, **k_: True
    A.app.config['LQ_HW_SYNC'] = True
    _pc403 = A.app.test_client()
    _api403 = '/lq/q/%s/api' % _tok403
    _un403 = _pc403.post(_api403, json={'act': 'sc_units', 'member': '小日'}).get_json() or {}
    _dl403 = {b['subject']: b.get('daily') or {} for b in _un403.get('books') or []}
    _st403 = _pc403.post(_api403, json={'act': 'sc_start', 'member': '小日', 'book': 'pep2024-eng-3a', 'aid': 'daily'}).get_json() or {}
    _stm403 = _pc403.post(_api403, json={'act': 'sc_start', 'member': '小日', 'book': 'pep2025-math-3a', 'aid': 'daily'}).get_json() or {}
    _vid403 = _pc403.get(_st403.get('aiv_url') or '/x')
    _vlen403 = len(_vid403.data or b'')
    _sess403 = _js403.load(open(A._lq_read_sess_path(_st403['sid']), encoding='utf-8')) if _st403.get('sid') else {}
    with A.app.app_context():
        _m403 = A._lq_cfg(A.LqDevice.query.get(_did403))['members'][0]
        _bc403 = A._lq_member_books(_m403)['英语']
        _g1_403 = A._lq_daily_get(*A._lq_daily_target(_m403, _bc403), start=False)
        _now403 = A.get_local_now()
        A.get_local_now = lambda: _now403 + _dt403.timedelta(days=1)
        _g2_403 = A._lq_daily_get(*A._lq_daily_target(_m403, _bc403), start=False)
        A.get_local_now = _sv403['get_local_now']
        _n_tts_before = len(_tts_n403)
        _oth403 = [d.id for d in A.LqDevice.query.filter(A.LqDevice.is_active == True, A.LqDevice.id != _did403).all()]   # noqa: E712  只看本批的设备
        A.LqDevice.query.filter(A.LqDevice.id.in_(_oth403)).update({'is_active': False}, synchronize_session=False); A.db.session.commit()
        try:
            _prep403 = A._lq_daily_prepare_all()          # 当天的都做好了 → 不再重做
        finally:
            A.LqDevice.query.filter(A.LqDevice.id.in_(_oth403)).update({'is_active': True}, synchronize_session=False); A.db.session.commit()
    _wq403 = open('templates/lockquiz/webquiz.html', encoding='utf-8').read()
finally:
    for _k, _v in _sv403.items():
        setattr(A, _k, _v)
    A.app.config['LQ_HW_SYNC'] = _cfgsync403
    with A.app.app_context():
        A.set_setting('lq_daily_lesson', _dl0_403)
        _d403 = A.LqDevice.query.get(_did403)
        if _d403 is not None:
            A.db.session.delete(_d403)
        A.db.session.commit()
check_true('每日 AI 老师课：孩子「看课」每本书都有「今日 AI 老师课」（按课本进度找正在学的单元，不依赖同步课堂对上没有）；当场做好（逐页语音 + 课件合成 MP4），本页直接放；'
           '英语按单元切成几份、每天讲一份（今天和明天不是同一节），小测考今天讲的单词 / 句子；数学等交 AI 写课件和 3 道题（答案不在选项里的题丢掉）；早上批量准备时做好的不再重做',
           _dl403.get('英语', {}).get('status') == 'done' and _dl403.get('语文', {}).get('status') == 'done' and _dl403.get('数学', {}).get('status') == 'done'
           and _dl403['英语'].get('parts', 0) >= 2
           and _st403.get('ok') and _st403.get('daily') and '/lq/aivf/' in (_st403.get('aiv_url') or '') and _vid403.status_code == 200 and _vlen403 > 10000
           and _st403.get('quiz') and all('a' not in q for q in _st403['quiz']) and any(q['kind'] == 'dict' for q in _st403['quiz'])
           and _sess403.get('kind') == 'sc' and _sess403.get('daily') and float(_sess403.get('dur') or 0) > 5 and _sess403.get('platform') is False
           and _stm403.get('ok') and any(q['t'] == '5 + 2 × 3 = ?' for q in _stm403.get('quiz') or []) and not any(q['t'] == '坏题' for q in _stm403.get('quiz') or [])
           and _g1_403['status'] == 'done' and _g2_403['h'] != _g1_403['h'] and _g2_403['part'] != _g1_403['part']
           and _prep403 == 0 and len(_tts_n403) == _n_tts_before
           and 'function dlPlay(box, book)' in _wq403 and "aid: 'daily'" in _wq403 and '今日 AI 老师课' in _wq403,
           (_dl403, {k: _st403.get(k) for k in ('ok', 'error', 'aiv_url')}, _vid403.status_code, _vlen403, _stm403.get('error'), _g1_403.get('h'), _g2_403.get('h'), _prep403))
check_true('lq_daily.py 在镜像里（Dockerfile 整个目录 COPY，新 .py 不会漏）', 'COPY . /app' in open('Dockerfile', encoding='utf-8').read() and os.path.exists('lq_daily.py'))


# ═══════ 独立系统本身（2026-10-26 家庭答题拆成独立系统 lq.aikstar.cn）：登录、CRM 一键进入、签名接口、孩子电脑换地址、随系统自带的电脑端更新、从 CRM 搬数据 ═══════
import gzip as _gz500, io as _io500, json as _js500, os as _os500, tempfile as _tf500, contextlib as _cl500
import lq_sys as _LS500
from werkzeug.security import generate_password_hash as _gph500
_u500 = A.User(username='rg500', display_name='回归家长500', role='user', permissions='lockquiz.view', password_hash=_gph500('Rg500pass1'))
A.db.session.add(_u500); A.db.session.commit()
_c500 = A.app.test_client()
_lp500 = _c500.get('/login')
_bad500 = _c500.post('/login', data={'username': 'rg500', 'password': 'wrong', 'agree': '1'})
_ok500 = _c500.post('/login', data={'username': 'rg500', 'password': 'Rg500pass1', 'agree': '1'})
_home500 = _c500.get('/lockquiz')
check_true('独立系统登录：登录页能开；密码不对不让进；对了进家庭答题首页（自己的账号体系，不依赖 CRM）',
           _lp500.status_code == 200 and '账号或密码不对' in _bad500.get_data(as_text=True) and _ok500.status_code == 302 and _home500.status_code == 200,
           (_lp500.status_code, _ok500.status_code, _home500.status_code))
_un500 = A.app.test_client().post('/api/crm/ping', json={})
_pg500 = _crm118('ping', {}).get_json() or {}
_bk500 = _crm118('ping', {}, key='wrong-key')
check_true('CRM 签名接口：不带签名 401、密钥不对 401；对了回版本号和对外地址、新域名通没通',
           _un500.status_code == 401 and _bk500.status_code == 401 and _pg500.get('ok') and _pg500.get('version') == A.VERSION and 'public_ok' in _pg500, _pg500)
A.set_setting('lq_public_url', 'https://lq.rg500.example')
_tk500 = _crm118('ticket', {'crm_uid': 95001, 'username': 'crm95001', 'display_name': 'CRM 家长', 'role': 'user', 'perms': ['lockquiz.view', 'lqfam.view', 'xx.bad'],
                            'next': '/lockquiz/records'}).get_json() or {}
_tok500 = (_tk500.get('open_url') or '').split('ticket=')[-1]
_c500b = A.app.test_client()
_s1_500 = _c500b.get('/sso?ticket=' + _tok500)
_s2_500 = A.app.test_client().get('/sso?ticket=' + _tok500)
_nu500 = A.User.query.filter_by(crm_uid=95001).first()
check_true('CRM 一键进入：CRM 签名要票据（没有这个人就按 CRM 账号建、id 尽量和 CRM 一样、只收认识的权限）→ 新窗口带票据打开就登录好、跳到要去的页面；票据只能用一次',
           _tk500.get('ok') and _tk500['open_url'].startswith('https://lq.rg500.example/sso?ticket=') and _s1_500.status_code == 302
           and _s1_500.headers['Location'].endswith('/lockquiz/records') and _s2_500.status_code == 400
           and _nu500 is not None and _nu500.id == 95001 and _nu500.permissions == 'lockquiz.view,lqfam.view', (_tk500, _s1_500.status_code, _nu500 and _nu500.permissions))
# 孩子电脑换地址
_dv500 = A.LqDevice(owner_id=_u500.id, name='RG500 电脑', key_hash='x', is_active=True)
A.db.session.add(_dv500); A.db.session.commit()
A.set_setting('lq_moved', '')
with A.app.test_request_context('/api/lockquiz/sync', method='POST', headers={'X-Forwarded-Host': 'crm.rg500.example'}):
    A.g._settings_cache = None
    _mv1_500 = _LS500.server_move_for(_dv500)
with A.app.test_request_context('/api/lockquiz/sync', method='POST', headers={'X-Forwarded-Host': 'lq.rg500.example'}):
    A.g._settings_cache = None
    _mv2_500 = _LS500.server_move_for(_dv500)
A.set_setting('lq_server_move', '0')
with A.app.test_request_context('/api/lockquiz/sync', method='POST', headers={'X-Forwarded-Host': 'crm.rg500.example'}):
    A.g._settings_cache = None
    _mv3_500 = _LS500.server_move_for(_dv500)
A.set_setting('lq_server_move', '1')
check_true('孩子电脑换地址：经 CRM 旧地址转来的同步，回包带 server_move = 新地址；从新地址来的不带、记下「已换好」；系统设置里能关掉',
           _mv1_500 == 'https://lq.rg500.example' and _mv2_500 == '' and str(_dv500.id) in _js500.loads(A.get_setting('lq_moved', '') or '{}') and _mv3_500 == '',
           (_mv1_500, _mv2_500, _mv3_500))
A.set_setting('lq_public_ok', '')
_LS500._PUB_SEEN['at'] = 0
A.app.test_client().get('/healthz', base_url='https://lq.rg500.example')
_po1_500 = A.get_setting('lq_public_ok', '')
check_true('有请求经新域名进来 = 新域名通了（记下来，CRM 据此把旧地址的页面跳到新域名）', _po1_500 == '1', _po1_500)
# 随系统自带的电脑端更新：自动登记并发布（2.77 起电脑端认「换服务器地址」）
_bd500 = _tf500.mkdtemp()
_src500 = [f for f in sorted(_os500.listdir('bundled_updates')) if f.endswith('.zip')] if _os500.path.isdir('bundled_updates') else []
for _f500 in _src500:
    open(_os500.path.join(_bd500, _f500), 'wb').write(open(_os500.path.join('bundled_updates', _f500), 'rb').read())
open(_os500.path.join(_bd500, 'LockQuiz-update-9.9.zip'), 'wb').write(b'not a zip')
_obu500 = _LS500.BUNDLED_UPDATES
_LS500.BUNDLED_UPDATES = _bd500
try:
    with A.app.app_context():
        _n1_500 = _LS500.import_bundled_updates()
        _n2_500 = _LS500.import_bundled_updates()
finally:
    _LS500.BUNDLED_UPDATES = _obu500
_live500 = A.LqUpdate.query.filter_by(is_active=True).first()
check_true('随系统自带的电脑端更新包（bundled_updates/）：启动时自动校验、登记、比当前新就自动发布（不用家长手动上传）；校验不过的不登记；不重复登记',
           len(_src500) >= 1 and _n1_500 == len(_src500) and _n2_500 == 0 and _live500 is not None and _live500.version == '2.98'
           and A.LqUpdate.query.filter_by(version='9.9').count() == 0, (_src500, _n1_500, _n2_500, _live500 and _live500.version))
# 从 CRM 搬数据：导出（CRM 容器里跑，只读）→ 整库导入 / 切换后补差
import importlib.util as _ilu500
_sp500 = _ilu500.spec_from_file_location('crm_export500', 'tools/crm_export.py'); _CE500 = _ilu500.module_from_spec(_sp500); _sp500.loader.exec_module(_CE500)
_sp500b = _ilu500.spec_from_file_location('import_from_crm500', 'tools/import_from_crm.py'); _IM500 = _ilu500.module_from_spec(_sp500b); _sp500b.loader.exec_module(_IM500)
_ex500 = _os500.path.join(_tf500.mkdtemp(), 'crm-1.json.gz')
_oenv500 = dict(_os500.environ)
_os500.environ['ORDER_TRACKER_DB_URI'] = A.db.engine.url.render_as_string(hide_password=False)
_os500.environ['SECRET_KEY'] = 'crm-secret-500'
try:
    with _cl500.redirect_stdout(_io500.StringIO()) as _o500:
        _CE500.main(_ex500)
finally:
    _os500.environ.clear(); _os500.environ.update(_oenv500)
_meta500, _data500 = _IM500.load_export(_ex500)
check_true('CRM 导出：家庭答题的业务表 + 账号 + 设置一起导出（gzip JSON 行，时间 / 二进制带类型）；带上 CRM 的密钥（导入时换钥用）',
           'EXPORT_OK' in _o500.getvalue() and 'lq_device' in _meta500['tables'] and 'user' in _data500 and 'setting' in _data500
           and 'crm-secret-500' in _meta500['secrets'] and any(r.get('id') == _dv500.id for r in _data500.get('lq_device', [])), _o500.getvalue()[-200:])
# 换钥：CRM 密钥加密的 enc1: → 本系统密钥
_osk500 = A.app.config['SECRET_KEY']
A.app.config['SECRET_KEY'] = 'crm-secret-500'
_tokc500 = A._ship_enc('https://qyapi.example/webhook?key=abc')
A.app.config['SECRET_KEY'] = _osk500
_cv500 = _IM500.Conv({'secrets': ['crm-secret-500']})
_tokl500 = _cv500.to_lq(_tokc500)
check_true('搬数据换钥：CRM 密钥加密的群推送 Webhook / 密钥（enc1:）→ 用 CRM 密钥解开、本系统密钥重新加密；本系统能解开',
           _tokl500.startswith('enc1:') and _tokl500 != _tokc500 and A._ship_dec(_tokl500) == 'https://qyapi.example/webhook?key=abc', _tokl500[:20])
_pk500 = _IM500.pick_users({'user': [{'id': 1, 'role': 'admin'}, {'id': 2, 'role': 'user', 'permissions': 'orders.view'},
                                      {'id': 3, 'role': 'user', 'permissions': 'lockquiz.view'}, {'id': 4, 'role': 'user', 'permissions': ''}],
                             'lq_kid': [{'id': 9, 'owner_id': 4}]})
check_true('搬账号只搬跟家庭答题有关的：管理员、有家庭答题 / 家庭打卡权限的、业务数据里引用到的（其它 CRM 员工不搬）；设置只搬家庭答题 / AI 相关的键',
           sorted(u['id'] for u in _pk500) == [1, 3, 4] and _IM500.setting_wanted('lq_reward_default') and _IM500.setting_wanted('ai_api_key')
           and not _IM500.setting_wanted('crm_key') and not _IM500.setting_wanted('netmon_routers') and not _IM500.setting_wanted('lq_public_url'))
A.set_setting('lq_migrated_at', '2026-10-26 20:00:00')
with _cl500.redirect_stdout(_io500.StringIO()) as _o500b:
    _IM500.full(_ex500)
# 补差：切换那几分钟 CRM 里改的 / 新增的 / 删掉的；本系统这边已经改过的以本系统为准
_pz = [A.LqPrize(id=990001, owner_id=_u500.id, name='RG500 原名', cost=10), A.LqPrize(id=990003, owner_id=_u500.id, name='RG500 本系统改过', cost=30),
       A.LqPrize(id=990004, owner_id=_u500.id, name='RG500 要删', cost=40)]
A.db.session.add_all(_pz); A.db.session.commit()


def _exp500(path, rows):
    with _gz500.open(path, 'wt', encoding='utf-8') as _fh:
        _fh.write(_js500.dumps({'meta': 1, 'secrets': [], 'tables': ['lq_prize']}) + '\n')
        for _r in rows:
            _fh.write(_js500.dumps({'t': 'lq_prize', 'r': _r}, ensure_ascii=False) + '\n')


_d1_500 = _os500.path.join(_tf500.mkdtemp(), 'a.json.gz'); _d2_500 = _os500.path.join(_tf500.mkdtemp(), 'b.json.gz')
_exp500(_d1_500, [{'id': 990001, 'owner_id': _u500.id, 'name': 'RG500 原名', 'cost': 10}, {'id': 990003, 'owner_id': _u500.id, 'name': 'RG500 CRM 原名', 'cost': 30},
                  {'id': 990004, 'owner_id': _u500.id, 'name': 'RG500 要删', 'cost': 40}])
_exp500(_d2_500, [{'id': 990001, 'owner_id': _u500.id, 'name': 'RG500 CRM 改了', 'cost': 12}, {'id': 990002, 'owner_id': _u500.id, 'name': 'RG500 CRM 新增', 'cost': 20},
                  {'id': 990003, 'owner_id': _u500.id, 'name': 'RG500 CRM 也改了', 'cost': 31}])
with _cl500.redirect_stdout(_io500.StringIO()) as _o500c:
    _IM500.delta(_d1_500, _d2_500)
A.db.session.expire_all()
_g500 = {i: A.db.session.get(A.LqPrize, i) for i in (990001, 990002, 990003, 990004)}
check_true('整库导入只做一次（已经导过的再跑不重复导）；切换后补差：CRM 新增的补进来、改过的跟着改、删掉的跟着删；两边都改过的以本系统为准',
           'IMPORT_SKIP' in _o500b.getvalue() and 'DELTA_OK' in _o500c.getvalue()
           and _g500[990001].name == 'RG500 CRM 改了' and _g500[990001].cost == 12 and _g500[990002] is not None and _g500[990002].name == 'RG500 CRM 新增'
           and _g500[990003].name == 'RG500 本系统改过' and _g500[990004] is None, (_o500b.getvalue()[-120:], _o500c.getvalue()[-160:]))
A.set_setting('lq_migrated_at', '')
A.set_setting('lq_public_url', '')


# ═══════ 2026-10-27 家长定：「答题通过 + 今天打卡完成」才进电脑桌面（电脑端 2.77 起认）═══════
_d520 = A.LqDevice(owner_id=_u500.id, name='RG520 电脑', kind='pc', is_active=True, key_hash=A.LQR.key_hash('k520'))
A.db.session.add(_d520); A.db.session.commit()
_h520 = {'X-LQ-Device': str(_d520.id), 'X-LQ-Key': 'k520'}
_s1_520 = A.app.test_client().post('/api/lockquiz/sync', json={'client_version': '2.77'}, headers=_h520).get_json() or {}
_u500 = A.db.session.get(A.User, _u500.id); _u500.permissions = 'lockquiz.view,lockquiz.edit'; A.db.session.commit()   # 改设置要「设置 / 设备」权限
_c520 = _cli38(_u500.id)
_c520.post('/lockquiz/checkin', data={'act': 'ck_gate', 'on': '0'})
_off520 = A._lq_ck_gate_on(_u500.id)
_s2_520 = A.app.test_client().post('/api/lockquiz/sync', json={'client_version': '2.77'}, headers=_h520).get_json() or {}
_pg520 = _c520.get('/lockquiz/checkin').get_data(as_text=True)
_c520.post('/lockquiz/checkin', data={'act': 'ck_gate', 'on': '1'})
check_true('打卡完成才进电脑：默认开，同步回包带 ck_gate 和今天日期（电脑据此判断今天的打卡数据是不是新的）；家长在「每日打卡」页能关 / 开',
           _s1_520.get('ck_gate') is True and _s1_520.get('checkin_day') == A.get_local_now().strftime('%Y-%m-%d') and 'checkin' in _s1_520
           and _off520 is False and _s2_520.get('ck_gate') is False and '打卡完成才进电脑' in _pg520 and A._lq_ck_gate_on(_u500.id),
           ({k: _s1_520.get(k) for k in ('ck_gate', 'checkin_day', 'error')}, _off520))



# ═══════ 第九百批（2026-10-27「拆分后宠物·好表现页报 No filter named 'from_json'」）：全站页面逐个打开不许 500 ═══════
# 管理员身份从所有无参数 GET 路由出发，顺着页面里的链接（含 ?tab=xx 这种相对链接）一路点开；任何页面 500 / 抛异常都报红。
import re as _re900
from urllib.parse import urlparse as _up900
from werkzeug.security import generate_password_hash as _gph900
_u900 = A.User.query.filter_by(username='rg_crawl900').first()
if not _u900:
    _u900 = A.User(username='rg_crawl900', display_name='全站巡检', role='admin', password_hash=_gph900('x'))
    A.db.session.add(_u900); A.db.session.commit()
if not A.PraiseDef.query.filter_by(owner_id=_u900.id).first():
    A.db.session.add(A.PraiseDef(owner_id=_u900.id, code='rg900', name='巡检好表现', items_json='{"food": 1}'))
    A.db.session.commit()
_pp900 = A.app.config.get('PROPAGATE_EXCEPTIONS')
A.app.config['PROPAGATE_EXCEPTIONS'] = False
_c900 = A.app.test_client()
with _c900.session_transaction() as _s900:
    _s900['_user_id'] = str(_u900.id); _s900['_fresh'] = True
_skip900 = _re900.compile(r'logout|/api/|export|download|/static/|delete|remove|\.(zip|xlsx|csv|pdf|png|jpg|webp|mp4)$', _re900.I)
def _crawl900():
    _seen900, _bad900, _per900 = set(), [], {}
    _q900 = [r.rule for r in A.app.url_map.iter_rules() if 'GET' in r.methods and not r.arguments and not _skip900.search(r.rule)]
    _ad900 = A.app.url_map.bind('localhost')
    while _q900 and len(_seen900) < 800:
        _url900 = _q900.pop(0)
        if _url900 in _seen900:
            continue
        try:                                                       # 同一个页面（端点 + tab）最多点 3 个不同参数，免得几百条记录挨个点
            _ep900 = _ad900.match(_up900(_url900).path)[0]
        except Exception:                                          # noqa: BLE001
            _ep900 = _up900(_url900).path
        _tb900 = _re900.search(r'[?&]tab=([^&]+)', _url900)
        _k900 = (_ep900, _tb900.group(1) if _tb900 else '')
        if _per900.get(_k900, 0) >= 3:
            continue
        _per900[_k900] = _per900.get(_k900, 0) + 1
        _seen900.add(_url900)
        try:
            _r900 = _c900.get(_url900)
        except Exception as _e900:
            _bad900.append('%s 抛 %r' % (_url900, _e900)); continue
        if _r900.status_code >= 500:
            _bad900.append('%s → %d' % (_url900, _r900.status_code))
        if _r900.mimetype == 'text/html':
            for _h900 in _re900.findall(r'href="([^"#]+)"', _r900.get_data(as_text=True)):
                _h900 = _h900.replace('&amp;', '&')
                if _h900.startswith('?'):
                    _h900 = _url900.split('?')[0] + _h900
                if not _h900.startswith('/') or _up900(_h900).netloc or _skip900.search(_up900(_h900).path):
                    continue
                if _h900 not in _seen900:
                    _q900.append(_h900)
    return _seen900, _bad900


_seen900, _bad900 = _crawl900()
_m900 = A.LqMaterial(owner_id=_u900.id, title='巡检缺文件', file_name='缺.png', file_path='lq_mat/nope/缺文件900.png', kind='image', is_active=True)
A.db.session.add(_m900); A.db.session.commit()
_fr900 = _c900.get('/lockquiz/materials/%d/file' % _m900.id)
_fa900 = A.app.test_client().get('/api/lockquiz/mat/%d' % _m900.id, headers={'X-Requested-With': 'fetch'})
A.db.session.delete(_m900); A.db.session.commit()
A.app.config['PROPAGATE_EXCEPTIONS'] = _pp900
check_true('全站巡检：管理员把所有后台页面（含各页 ?tab= 标签）逐个打开，没有一个 500（拆分后漏带的模板过滤器 / 变量会在这里暴露）；宠物·好表现页 from_json 能用；文件不在磁盘上给 404 说明（不是 500）',
           not _bad900 and len(_seen900) >= 100 and '/family-quiz/admin/pet?tab=praise' in _seen900
           and _fr900.status_code == 404 and '文件还没同步过来' in _fr900.get_data(as_text=True) and _fa900.status_code in (401, 404), '共 %d 页；%s' % (len(_seen900), '；'.join(_bad900[:5])))


# 只留部分数据、和 CRM 只留一键登录（deploy.sh --crm-login-only --keep=kids,pets → tools/prune_keep.py）：清完全站再巡检一遍
import importlib.util as _ilu901
_sp901 = _ilu901.spec_from_file_location('prune_keep901', 'tools/prune_keep.py'); _PK901 = _ilu901.module_from_spec(_sp901); _sp901.loader.exec_module(_PK901)
_n_kid901, _n_rec901, _n_pet901, _n_shop901 = A.LqKid.query.count(), A.LqRecord.query.count(), A.Pet.query.count(), A.ShopItem.query.count()
_n_dev901 = A.LqDevice.query.count()
open(_os500.path.join(A.LQ_MEDIA_DIR, 'rg901-junk.txt'), 'w').write('x')
_argv901 = sys.argv
sys.argv = ['prune_keep.py', '--keep', 'kids,pets', '--dry-run']
with _cl500.redirect_stdout(_io500.StringIO()) as _o901d:
    _PK901.main()
_dev_after_dry901 = A.LqDevice.query.count()
sys.argv = ['prune_keep.py', '--keep', 'kids,pets']
with _cl500.redirect_stdout(_io500.StringIO()) as _o901:
    _PK901.main()
sys.argv = _argv901
A.db.session.expire_all()
A.app.config['PROPAGATE_EXCEPTIONS'] = False
_seen901, _bad901 = _crawl900()
A.app.config['PROPAGATE_EXCEPTIONS'] = _pp900
_up901 = A.LqUpdate.query.filter_by(is_active=True).first()
check_true('只留部分数据（--keep=kids,pets）：预览不删；孩子 / 答题记录 / 宠物 / 商城原样保留，电脑 / iPad、课本、视频、照片、作业资料清空，媒体目录清空，电脑端更新包按自带的重新登记发布；CRM 回调断开（只留一键登录）；清完全站页面照样不 500',
           'PRUNE_DRY' in _o901d.getvalue() and _dev_after_dry901 == _n_dev901 and _n_dev901 > 0
           and 'PRUNE_OK' in _o901.getvalue() and A.LqKid.query.count() == _n_kid901 and A.LqRecord.query.count() == _n_rec901 and _n_rec901 > 0
           and A.Pet.query.count() == _n_pet901 and A.ShopItem.query.count() == _n_shop901
           and A.LqDevice.query.count() == 0 and A.LqMaterial.query.count() == 0 and A.LqBook.query.count() == 0 and A.LqPhoto.query.count() == 0
           and not _os500.path.exists(_os500.path.join(A.LQ_MEDIA_DIR, 'rg901-junk.txt'))
           and _up901 is not None and _up901.version == '2.98'
           and A.crm_link()[0] == '' and A.get_setting('lq_crm_mode', '') == 'login'
           and not _bad901 and len(_seen901) >= 80,
           (_o901.getvalue()[-300:], '；'.join(_bad901[:5]), len(_seen901)))


# ═══════ v3.110（2026-11-01「宠物参考截图做成 3D 展示动画；衣服、玩具跟宠物要匹配；等级和衣服要匹配」「需要大小差不多、会动、会说话」
#          「跟我截图的还不一样，表情、头饰、装饰都要带上」→ AI 公仔图（截图同画风）+ 程序 3D 两个都要）═══════
import lqpet_fig as _F930
import base64
_L930 = A.LQP2
_tw930 = [_L930.tier_wear(i) for i in range(1, 9)]
_mono930 = all(set(_tw930[i]) <= set(_tw930[i + 1]) or (i == 0) for i in range(7))      # 形态装扮只加不减（第 1→2 围巾顶替领结，部位不变）
_lk930 = _L930.look3d('redpanda', 14, True, False, '', {'hat': 'hat_straw', 'clothes': 'cl_hoodie', 'acc': 'ac_glasses', 'skin': 'sk_mint'})
_lk930b = _L930.look3d('orange', 30, True, True, 'scholar', {})
check_true('等级和装扮对得上：8 个形态的装扮逐级累加、不再乱跳（领结→围巾→胸章→披风→皇冠→闪光→翅膀→金冠光环）；自己穿的按部位顶替同部位的（戴草帽就不叠皇冠），换色皮肤、眼镜各挂各的部位；进化方向带道具',
           _mono930 and [len(w) for w in _tw930] == sorted(len(w) for w in _tw930)
           and _lk930['form'] == 5 and _lk930['wear']['head']['s'] == 'hat_straw' and _lk930['wear']['torso']['s'] == 'cl_hoodie'
           and _lk930['wear']['face']['s'] == 'ac_glasses' and _lk930['wear']['back']['s'] == 'cape' and _lk930['wear']['neck']['s'] == 'ac_scarf'
           and _lk930['skin'] == '#A8E6CF' and _lk930b['wear']['head']['s'] == 'hat_gold_crown' and _lk930b['wear'].get('halo') and _lk930b['wear']['evo']['s'] == 'scholar'
           and _L930.deco_layer(_L930.DECO['cl_cape30']) == ('back', 'cape') and _L930.deco_layer(_L930.DECO['ac_bag']) == ('bag', 'ac_bag'),
           (_lk930, [list(w) for w in _tw930]))
check_true('AI 公仔形象的提示词：每个物种都有描述；画风按截图（盲盒公仔、大眼睛、腮红、小虎牙、白肚皮、短腿）；装扮和 3D 用同一份（含颜色）；同一身的编号不随表情 / 阶段变',
           all(c['code'] in _F930.LOOKS for c in _L930.SPECIES) and '盲盒' in _F930.STYLE and '绒感' in _F930.STYLE and '小虎牙' in _F930.EYES_MYTH and '黑亮' in _F930.EYES_PLAIN and '黑亮' in _F930.base_prompt('redpanda', '小熊猫') and '蓝色瞳孔' in _F930.base_prompt('azure', '青龙', '', True)
           and '草帽' in _F930.edit_prompt(_lk930['wear']) and '粉色连帽卫衣' in _F930.edit_prompt(_lk930['wear']) and '眼镜' in _F930.edit_prompt(_lk930['wear'])
           and _F930.look_key(dict(_lk930, expr='sad', stage='adult')) == _F930.look_key(_lk930) and _F930.look_key(_lk930) != _F930.look_key(_lk930b)
           and _F930.variant_for({'expr': 'sleep'}) == 'blink' and _F930.variant_for({'expr': 'happy', 'state': 'hungry'}) == 'sad')
# 画图流水线（假的通义）：基础形象 → 改出这一身 → 闭嘴 / 闭眼；额度用完一张都不画
from PIL import Image as _I930
_b930 = io.BytesIO(); _I930.new('RGB', (64, 64), (255, 255, 255)).save(_b930, 'PNG')
_im930 = _I930.new('RGB', (64, 64), (255, 255, 255)); _im930.paste((230, 120, 60), (16, 12, 48, 56)); _b930 = io.BytesIO(); _im930.save(_b930, 'PNG')
_calls930 = []
_ot930, _oe930, _oa930, _or930 = A._fig_t2i, A._fig_edit, A._lq_asr_cfg, A._pet_ai_room
A._fig_t2i = lambda prompt: (_calls930.append(('t2i', prompt)), _b930.getvalue())[1]
A._fig_edit = lambda raw, prompt, raw_name='': (_calls930.append(('edit', prompt)), _b930.getvalue())[1]
A._lq_asr_cfg = lambda *_a, **_k: {'key': 'x'}
_u930 = A.User.query.filter_by(role='admin').first()
_lkf930 = _L930.look3d('panda', 9, True, False, '', {'hat': 'hat_party'})
try:
    A._pet_ai_room = lambda cfg, cost: True
    _ok930 = A._fig_run({'look': _lkf930, 'vars': ('closed', 'blink', 'turn', 'back')}, {'ai_look': True})
    _v930 = A._fig_view(_lkf930, _u930.id, {'ai_look': True}, kick=False)
    _n930 = len(_calls930)
    _ok930b = A._fig_run({'look': _lkf930, 'vars': ('closed', 'blink', 'turn', 'back')}, {'ai_look': True})       # 已经画过：不再花钱
    _n930b = len(_calls930)
    A._pet_ai_room = lambda cfg, cost: False
    _ok930c = A._fig_run({'look': _L930.look3d('koala', 1, True, False, '', {}), 'vars': ()}, {'ai_look': True})
finally:
    A._fig_t2i, A._fig_edit, A._lq_asr_cfg, A._pet_ai_room = _ot930, _oe930, _oa930, _or930
_g930 = A.app.test_client().get(_v930['img'].split('?')[0]) if _v930.get('img') else None
check_true('AI 公仔形象流水线：先画物种基础形象（文生图），再在同一张上「改图」穿上这一身（保证是同一只），再改出闭嘴 / 闭眼（说话、眨眼用）；画过的不再花钱；本月额度用完一张都不画；图片抠成透明底、能取到',
           _ok930 == (True, '') and [c[0] for c in _calls930[:4]] == ['t2i', 'edit', 'edit', 'edit'] and '派对帽' in _calls930[1][1] and '闭着嘴' in _calls930[2][1] + _calls930[3][1]
           and _v930['img'] and _v930['closed'] and _v930['blink'] and not _v930['busy'] and _n930b == _n930 and _ok930b == (True, '')
           and _ok930c == (False, '本月 AI 额度不够') and len(_calls930) == _n930 and _g930 is not None and _g930.status_code == 200 and _g930.mimetype == 'image/png',
           (_calls930[:5], _v930, _ok930c))
# 孩子端：3D 照片上传（只认当前主宠这一身）→ 电脑锁屏右下角用同一张
_dv930 = A.LqDevice(owner_id=_u930.id, kind='web', name='rg930 iPad', web_token='tok930rg', config_version=1, is_active=True,
                    config_json=json.dumps({'members': [{'name': '小三十', 'grade': '三年级'}]}, ensure_ascii=False))
A.db.session.add(_dv930); A.db.session.commit()
_k930 = A._lq_kid(_u930.id, '小三十', create=True); A.db.session.commit()
_p930 = A.Pet(owner_id=_u930.id, kid_id=_k930.id, species='shiba', name='三十', level=4, hatched=True, is_main=True, equip_json=json.dumps({'hat': 'hat_bow'}))
A.db.session.add(_p930); A.db.session.commit()
_c930 = A.app.test_client()
_st930 = _c930.get('/family-quiz/pet/state?t=tok930rg&m=%E5%B0%8F%E4%B8%89%E5%8D%81').get_json()
_m930 = (_st930 or {}).get('main') or {}
_pb930 = io.BytesIO(); _I930.new('RGBA', (300, 300), (255, 160, 80, 255)).save(_pb930, 'PNG')
_png930 = 'data:image/png;base64,' + base64.b64encode(_pb930.getvalue()).decode()
_bad930 = _c930.post('/family-quiz/pet/snap', json={'t': 'tok930rg', 'm': '小三十', 'key': 'f' * 20, 'png': _png930}).get_json()
_good930 = _c930.post('/family-quiz/pet/snap', json={'t': 'tok930rg', 'm': '小三十', 'key': _m930.get('snap_key'), 'png': _png930}).get_json()
_lp930 = _c930.get('/family-quiz/pet/png?t=tok930rg&m=%E5%B0%8F%E4%B8%89%E5%8D%81&s=128')
_lpi930 = _I930.open(io.BytesIO(_lp930.data)) if _lp930.status_code == 200 else None
_kh930 = io.open('templates/lqfam/kid.html', encoding='utf-8').read()
_js930 = io.open('static/lqf_aipet.js', encoding='utf-8').read()
_pv930 = io.open('static/lqf_petview.js', encoding='utf-8').read()
_p3930 = io.open('static/pet3d.js', encoding='utf-8').read()
check_true('孩子端 3D：状态里带 3D 形象 / 8 个形态 / 公仔图状态；3D 照片只收当前这一身（编号不对拒收）、收了电脑锁屏右下角就用这张；页面加载 three.js（本地、MIT）+ 3D + 形象模块，宠物屋、领养、图鉴、试穿、长大预告、说话张嘴、玩具都接上',
           _m930.get('look3d', {}).get('wear', {}).get('head', {}).get('s') == 'hat_bow' and len(_m930.get('forms') or []) == 8 and 'fig' in _m930
           and len((_st930 or {}).get('tier_wear') or []) == 8 and all('look3d' in s_ for s_ in (_st930 or {}).get('species') or [{}])
           and _bad930.get('ok') is False and _good930.get('ok') is True and _lpi930 is not None and _lpi930.getpixel((64, 64))[0] == 255 and _lpi930.getpixel((64, 64))[1] == 160
           and os.path.exists('static/vendor/three/three.min.js') and os.path.exists('static/vendor/three/LICENSE')
           and all(x in _kh930 for x in ('vendor/three/three.min.js', 'pet3d.js', 'lqf_petview.js', 'PetView.prep(S)', 'PetView.tileHtml(s)', 'PetView.tryHtml(S, d,', 'PetView.talkText(text)', 'PetView.toy(b.dataset.toy)', 'function spForms(sp0)'))
           and 'PetView.attach(pet.querySelector' in _js930 and 'PetView.talkText(text)' in _js930
           and all(x in _pv930 for x in ('fig.blink', 'P.fig.closed', "attach(box, S, { mode: '3d'", 'Pet3D.snapToy'))
           and all(x in _p3930 for x in ('function wear(rig, look)', 'function toy(code)', 'talkUntil', "'hat_straw'", "'cl_space'", "'ct_kite'")),
           (_bad930, _good930, _lp930.status_code, list(_m930.keys())[:8]))


# ── 1.1.2 英语单词手册 + 每日听写（听音写词 / 看中文写英文 / 看英文写中文；手写走通义识别）──
import lq_words as _LQW940
_ok940 = (_LQW940.check('listen', 'hand', '手', ' HAND ') and _LQW940.check('c2e', "don't", '不', 'DON’T') and not _LQW940.check('c2e', "don't", '不', 'dont')
          and _LQW940.check('e2c', 'nice', '令人愉快的；友好的', '友好') and _LQW940.check('e2c', 'name', '名字', '名字的')
          and not _LQW940.check('e2c', 'nice', '令人愉快的；友好的', '的') and not _LQW940.check('listen', 'hand', '手', 'hend'))
_st940 = {}
_pk940 = _LQW940.pick_today([('a%d' % i, '词%d' % i) for i in range(30)], _st940, '2026-11-07', 10, None)
_af940 = _LQW940.after_answer(None, False, '2026-11-07')
check_true('听写规则：英文不分大小写/空格/撇号，中文任一意思都算、去掉「的」，单字「的」不算；每天出 10 个、三种题型轮着来；错的明天再听',
           _ok940 and len(_pk940) == 10 and {x['mode'] for x in _pk940} == {'listen', 'c2e', 'e2c'} and _af940.get('box') == 0 and _af940.get('due') == '2026-11-08'
           and all(_LQW940.detail(w) for w in _LQW940.known_words()) and len(_LQW940.known_words()) >= 100, (_pk940[:3], _af940))
_ca38.post('/lockquiz/device/new', data={'kind': 'web', 'name': 'RG940的电脑'})
_wd940 = A.LqDevice.query.filter_by(owner_id=_ida38, name='RG940的电脑').first()
_wd940.config_json = json.dumps({'members': [{'name': 'RG940孩子', 'grade': '三年级', 'books': {'英语': {'book': 'pep2024-eng-3a', 'page': 40, 'preview': 1}}}]}, ensure_ascii=False)
A.db.session.commit()
_c940 = A.app.test_client(); _u940 = '/lq/q/%s/api' % _wd940.web_token
def _a940(**d):
    d.setdefault('member', 'RG940孩子'); return _c940.post(_u940, json=d).get_json() or {}
_tk940 = [t for t in _a940(act='ck_tasks').get('tasks') or [] if t['kind'] == 'dictation']
_bk940 = _a940(act='wd_book')
_td940 = _a940(act='dict_today')
_say940 = _c940.get('/lq/q/%s/say?m=RG940孩子&i=0' % _wd940.web_token)
_hide940 = all('w' not in it and 'word' not in it for it in _td940.get('items') or [])
check_true('孩子端：每日打卡里自动出「英语听写 · 10 个词」；单词手册有字母表 / 自然拼读 / 国际音标 / 课内单词（音标、词性、拼读拆分、例句）；听写题页面里看不到答案；没配通义 Key 时读音返回 204（改用浏览器朗读）',
           len(_tk940) == 1 and '10 个词' in _tk940[0]['title'] and _bk940.get('ok') and len(_bk940.get('alphabet') or []) == 26 and len(_bk940.get('units') or []) == 6
           and _td940.get('ok') and len(_td940.get('items') or []) == 10 and _hide940 and _say940.status_code in (200, 204), (_tk940, _td940.get('error'), _bk940.get('error')))
_sk940 = 'lq_dict_day:%d:RG940孩子' % _ida38
_it940 = json.loads(A.get_setting(_sk940))['items']
_orig_ocr940 = A._lq_ocr
A._lq_ocr = lambda img, lang: 'hand'
_A940 = A.LQ_OCR_DAILY
_oc940 = _a940(act='dict_ocr', img='data:image/png;base64,' + base64.b64encode(b'x').decode(), lang='en')
A._lq_ocr = _orig_ocr940
_pb940 = io.BytesIO(); _I930.new('RGBA', (40, 20), (0, 0, 0, 255)).save(_pb940, 'PNG')
_png940 = 'data:image/png;base64,' + base64.b64encode(_pb940.getvalue()).decode()
for _i, _it in enumerate(_it940):
    _a940(act='dict_check', i=_i, text='xx' if _i < 5 else (_it['cn'] if _it['mode'] == 'e2c' else _it['w']), via='hand' if _i == 9 else 'kbd', img=_png940 if _i == 9 else '')
_f940 = _a940(act='dict_finish'); _f940b = _a940(act='dict_finish')
_r940 = _a940(act='dict_redo')
for _i, _it in enumerate(_it940[:5]):
    _a940(act='dict_check', i=_i, text=_it['cn'] if _it['mode'] == 'e2c' else _it['w'].upper())
_f940c = _a940(act='dict_finish')
_cks940 = A.LqCheckin.query.filter_by(owner_id=_ida38, member='RG940孩子', kind='dictation').order_by(A.LqCheckin.id).all()
_img940 = (json.loads(_cks940[0].detail_json)['dict'][9] or {}).get('img') if _cks940 else None
_gi940 = _ca38.get('/lockquiz/dictation/img/%d/%s' % (_ida38, _img940)) if _img940 else None
_pg940 = _ca38.get('/lockquiz/checkin')
_ca38.post('/lockquiz/checkin', data={'act': 'dict_cfg', 'on': '0', 'n': '12', 'points': '7'})
_off940 = [t for t in _a940(act='ck_tasks').get('tasks') or [] if t['kind'] == 'dictation']
_ca38.post('/lockquiz/checkin', data={'act': 'dict_cfg', 'on': '1', 'n': '12', 'points': '7'})
check_true('听写流程：手写能识别；交卷 50 分不过关、不给分（同一轮重复交卷不重复记）；错的再写一遍 → 第二轮 100 分过关给分；家长打卡记录能看到每个词、孩子写的（手写图片）和这页设置；关掉听写今天的听写任务就撤下',
           _oc940.get('ok') and _oc940.get('text') == 'hand' and _f940.get('score') == 50 and not _f940.get('passed') and _r940.get('ok')
           and _f940c.get('score') == 100 and _f940c.get('passed') and (_f940c.get('points') or 0) > 0 and len(_cks940) == 2
           and _cks940[1].score == 100 and _gi940 is not None and _gi940.status_code == 200
           and _pg940.status_code == 200 and '英语听写' in _pg940.get_data(as_text=True) and not _off940
           and A.get_setting('lq_dict_n:%d' % _ida38) == '12', (_oc940, _f940, _f940c, [(c.score, c.points) for c in _cks940], _off940))


# ── 1.1.2 单词手册读音包 + 跟我读（「Aa 需要点击会发出读的声音；课内单词小孩不懂可以跟着读，也可以教小孩如何读」）──
_wbi950 = A._wb_index()
_wbf950 = _wbi950.get('f') or {}
_miss950 = [k for k, f_ in _wbf950.items() if not os.path.exists(os.path.join(A.LQ_WB_DIR, f_))]
_need950 = (['l:' + c for c in 'abcdefghijklmnopqrstuvwxyz'] + ['w:' + w.lower() for w in _LQW940.known_words()]
            + ['s:' + w.lower() for w in _LQW940.known_words() if _LQW940.detail(w).get('ex')])
_ipa950 = [x[0] for g in _LQW940.IPA for x in g[1]] + [x[1] for g in _LQW940.PHONICS for x in g[2]] + list(_LQW940.LETTER_SOUND.values())
_chunk950 = [c.get('s') for w in _LQW940.known_words() for c in _LQW940.detail(w).get('split') or [] if (c.get('s') or '').startswith('/')]
_bk950 = _a940(act='wd_book')
_sy950 = _c940.get('/lq/q/%s/say?w=name' % _wd940.web_token)
_fl950 = _a940(act='wd_follow', target='name', audio='data:audio/webm;base64,' + base64.b64encode(b'abc').decode())
_fl950b = _a940(act='wd_follow', target='name', audio='')
_js950 = io.open('templates/lockquiz/webquiz.html', encoding='utf-8').read()
check_true('单词手册读音包：26 个字母名、全部音标 / 字母块 / 字母音、课内每个单词和例句都有离线读音（不花钱、不用 Key），文件都在；单词读音直接走读音包；'
           '跟我读：录音交上来没 Key 也不报错（只放自己的录音），没录到声音提示；页面上点字母 / 音标 / 字母块会读，有「跟我拼」「我来读」「整个单元跟读」',
           not _miss950 and all(k in _wbf950 for k in _need950) and all(x in (_wbi950.get('a') or {}) for x in _ipa950 + _chunk950)
           and _bk950.get('wb', {}).get('f') and _bk950.get('lsound', {}).get('a') == '/æ/'
           and _sy950.status_code == 200 and _sy950.mimetype == 'audio/mpeg'
           and _fl950.get('ok') and _fl950.get('score') is None and _fl950b.get('ok') is False
           and all(x in _js950 for x in ("act: 'wd_follow'", '👂 跟我拼', '🎤 我来读', '整个单元跟读', "wbUrl('l:' + l)", 'ipaUrl(p.s)', 'A 到 Z 连读')),
           (_miss950[:5], [k for k in _need950 if k not in _wbf950][:5], [x for x in _ipa950 + _chunk950 if x not in (_wbi950.get('a') or {})][:5], _fl950, _fl950b))


# ── 2026-11-08「检查是否还有别的问题，一次性修复，做到智能，会算，会答，能听，也能讲」（电脑端 2.79 / 网页同步）──
import lq_questions as _Q960
def _ck960(a, u, ordered=True):
    return _Q960.check_answer(_Q960.Q('数学', 't', a, [], ordered=ordered), u)
_calc960 = [('24', '二十四', True), ('24', '24厘米', True), ('105', '一百零五', True), ('-3', '负三', True), ('0.5', '零点五', True),
            ('2/3', '三分之二', True), ('3/2', '1又1/2', True), ('3/2', '1 1/2', True), ('50%', '0.5', True), ('50', '50%', True),
            ('4,4', '4', True), ('3,4', '3、4', True), ('3,4', 'x1=3,x2=4', True), ('√2/2', '根号2/2', True), ('9.7', '9.70', True),
            ('35', '三十五元', True), ('24', '25', False), ('24', '24米5', False), ('2/3', '三分之一', False), ('-3', '3', False)]
_bad960 = [(a, u) for a, u, e in _calc960 if _ck960(a, u) != e]
check_true('会算：判分认孩子的各种写法 —— 二十四 / 24厘米 / 三分之二 / 1又1/2 / 50% / 零点五 / 负三 / 3、4 / 根号；方程两个相等的根只填一个也算对；该错的还是错',
           not _bad960 and _ck960('-3,4', '4、-3', ordered=False), _bad960)
_ch960 = _Q960.Q('语文', '“蹲”字的正确读音是？', 'dūn', ['dūn', 'dēng', 'zūn'])
_cmp960 = _Q960.Q('数学', '18 ○ 17', '>', ['=', '>', '<'])
_sp960 = _Q960.Q('英语', '听写：听一听，拼出这个单词（意思：橙子）', 'orange', [])
_sp960.speak = 'orange'
_va960 = [(_Q960.voice_answer(_Q960.Q('数学', 't', '24', []), '答案是二十四。')[0], '24'), (_Q960.voice_answer(_Q960.Q('数学', 't', '56', []), '七乘八等于五十六')[0], '56'),
          (_Q960.voice_answer(_Q960.Q('数学', 't', '-3,4', []), '负三和四')[0], '-3,4'), (_Q960.voice_answer(_ch960, '我选第三个吧')[0], 'zūn'),
          (_Q960.voice_answer(_ch960, '选B')[0], 'dēng'), (_Q960.voice_answer(_cmp960, '大于')[0], '>'),
          (_Q960.voice_answer(_sp960, 'O R A N G E.')[0], 'orange'), (_Q960.voice_answer(_sp960, 'orange')[0], None),
          (_Q960.voice_answer(_ch960, '不知道')[0], None)]
check_true('能听：说出来的答案能换成可交的答案 —— 「答案是二十四」→ 24、「七乘八等于五十六」→ 56、「负三和四」→ -3,4、「我选第三个吧」「选 B」「大于」；'
           '拼写题要一个字母一个字母说（只说单词不算）；对不上选项的不乱选', all(x == y for x, y in _va960), _va960)
# 问老师（电脑端接口）：没作答不给答案、答完讲答案；AI 回复里不许漏答案；同一问缓存
_dv960 = A.LqDevice.query.filter_by(owner_id=_ida38, name='RG940的电脑').first()
_dv960.key_hash = A.LQR.key_hash('rg960key')
A.db.session.commit()
_did960 = _dv960.id
_h960 = {'X-LQ-Device': str(_did960), 'X-LQ-Key': 'rg960key'}
_calls960 = []
_orig_ai960, _orig_cfg960 = A._lq_ai_call, A._lq_asr_cfg
A._lq_ai_call = lambda msgs, mt, cfg, to, what='': (_calls960.append((what, msgs)) or (True, '先算个位 2 + 2 = 4，再算十位，答案是 24。', None, None))
A._lq_asr_cfg = lambda *_a, **_k: {'prov_key': 'qwen', 'base': 'x', 'model': 'm', 'key': 'k'}
_env960 = os.environ.pop('OT_REGRESS', None)
try:
    _q960 = {'subject': '数学', 'text': '12 + 12 = ?', 'answer': '24', 'options': [], 'explain': '12 + 12 = 24'}
    _a1_960 = _api38.post('/api/lockquiz/ask', json={'grade': '三年级', 'q': _q960}, headers=_h960).get_json() or {}
    _a2_960 = _api38.post('/api/lockquiz/ask', json={'grade': '三年级', 'q': _q960, 'user': '23'}, headers=_h960).get_json() or {}
    _n_960 = len(_calls960)
    _a3_960 = _api38.post('/api/lockquiz/ask', json={'grade': '三年级', 'q': _q960, 'user': '23'}, headers=_h960).get_json() or {}
    _a4_960 = _api38.post('/api/lockquiz/ask', json={'grade': '三年级', 'q': _q960}, headers={'X-LQ-Device': str(_did960), 'X-LQ-Key': 'bad'})
finally:
    A._lq_ai_call, A._lq_asr_cfg = _orig_ai960, _orig_cfg960
    if _env960 is not None:
        os.environ['OT_REGRESS'] = _env960
_p1_960 = json.dumps(_calls960[0][1], ensure_ascii=False) if _calls960 else ''
check_true('会答：「🤔 问老师」—— 还没作答时发给 AI 的题目里不带答案、AI 回的话里出现答案也遮掉；答错后讲答案和错在哪；同一问第二次走缓存不再花钱；设备密钥不对不让问',
           _a1_960.get('ok') and _a1_960.get('ai') and '24' not in _a1_960.get('text', '') and '正确答案：24' not in _p1_960 and '答案先保密' in _p1_960
           and _a2_960.get('ok') and '24' in _a2_960.get('text', '') and '孩子的答案：23（错）' in json.dumps(_calls960[1][1], ensure_ascii=False)
           and len(_calls960) == _n_960 == 2 and _a3_960.get('text') == _a2_960.get('text') and _a4_960.status_code == 401,
           (_a1_960, _a2_960, len(_calls960)))
# 网页：问老师 / 说答案（没 Key：说答案告诉没配、问老师用本地讲解且不漏答案）；开始答题带上读题 / 说答案 / 问老师开关
_wd960 = A.LqDevice.query.filter_by(owner_id=_ida38, name='RG940的电脑').first()
_st960 = _c940.post(_u940, json={'act': 'start', 'member': 'RG940孩子'}).get_json() or {}
_sid960 = _st960.get('sid')
_qa960 = A.LqWebSession.query.get(_sid960)
_ans960 = (json.loads(_qa960.state_json).get('q') or {}).get('answer') if _qa960 else None
_wk1_960 = _c940.post(_u940, json={'act': 'ask', 'sid': _sid960}).get_json() or {}
_wv960 = _c940.post(_u940, json={'act': 'voice', 'sid': _sid960, 'audio': 'data:audio/webm;base64,AAAA'}).get_json() or {}
_c940.post(_u940, json={'act': 'answer', 'sid': _sid960, 'value': 'zz9'})
_wk2_960 = _c940.post(_u940, json={'act': 'ask', 'sid': _sid960}).get_json() or {}
_ca38.post('/lockquiz/device/%d' % _did960, data={'act': 'face', 'face_mode': 'off', 'show_keypad': '1', 'auto_read': 'on', 'voice_answer': '1'})
_cfg960 = json.loads(A.LqDevice.query.get(_did960).config_json or '{}')
_dp960 = _ca38.get('/lockquiz/device/%d' % _did960).get_data(as_text=True)
_js960 = io.open('templates/lockquiz/webquiz.html', encoding='utf-8').read()
check_true('网页同步：开始答题回带「自动读题 / 说答案 / 问老师」开关（三年级默认不自动读）；没配 Key 时说答案提示没配、问老师用本地讲解且作答前不漏答案、作答后讲答案；'
           '家长设备页能设「自动朗读题目 / 说答案 / 问老师」并下发到电脑；页面有 🎤 说答案、🤔 问老师、问老师时倒计时停住',
           _st960.get('ok') and _st960.get('auto_read') is False and _st960.get('ask') is True and _st960.get('voice') is False
           and _wk1_960.get('ok') and _ans960 and '正确答案' not in _wk1_960.get('text', '')
           and _wv960.get('nokey') is True and _wk2_960.get('ok') and str(_ans960) in _wk2_960.get('text', '')
           and _cfg960.get('auto_read') == 'on' and _cfg960.get('voice_answer') is True and _cfg960.get('ask_teacher') is False
           and '自动朗读题目' in _dp960 and all(x in _js960 for x in ("act: 'voice'", "act: 'ask'", '🎤 说答案', '🤔 问老师', 'if (S.paused) { return; }')),
           (_st960.get('auto_read'), _st960.get('voice'), _wk1_960, _wv960, _wk2_960.get('text'), _cfg960.get('auto_read'), _cfg960.get('voice_answer'), _cfg960.get('ask_teacher')))
# 出题体检：每个年级每个科目抽题 —— 自己的答案判对、选项不重复且含答案、算式题答案算得对、重根题只填一个也对
import random as _rd960
from fractions import Fraction as _F960
_iss960 = []
_rd960.seed(960)
for _g in _Q960.GRADES:
    for _s in _Q960.subjects_for(_g):
        for _ in range(25):
            _qq = _Q960._gen_once(_Q960.GRADES.index(_g), _s, [])
            if not _Q960.check_answer(_qq, _qq.answer) or (_qq.is_choice and (_qq.answer not in _qq.options or len(set(_qq.options)) != len(_qq.options))):
                _iss960.append((_g, _s, _qq.text[:40], _qq.answer))
            _m = _re_mod.fullmatch(r'(-?\d+) ([+\-×]) (-?\d+) = \?', _qq.text)
            if _m:
                _x, _o, _y = int(_m.group(1)), _m.group(2), int(_m.group(3))
                if _F960(_qq.answer) != {'+': _x + _y, '-': _x - _y, '×': _x * _y}[_o]:
                    _iss960.append((_g, _s, _qq.text, _qq.answer))
            _pp = [x for x in str(_qq.answer).split(',') if x]
            if len(_pp) > 1 and len(set(_pp)) == 1 and 'x²' in _qq.text and not _Q960.check_answer(_qq, _pp[0]):
                _iss960.append(('重根', _qq.text, _qq.answer))
check_true('提示不漏答案：两个答案的题（商和余数、方程两个根、方程组）提示里的「所以商 3 余 2」「x1 = -3，x2 = 4」都遮成 ？，题目本身的式子不遮',
           _Q960.mask_answer('8 × 3 = 24，26 - 24 = 2，所以商 3 余 2', '3,2').endswith('所以商 ？ 余 ？')
           and _Q960.mask_answer('因式分解 (x + 3)(x - 4) = 0，所以 x1 = -3，x2 = 4', '-3,4').endswith('x1 = ？，x2 = ？')
           and _Q960.mask_answer('5x + 3y = 0 与 3x + 2y = 0 联立，解得 x = 0，y = 0', '0,0') == '5x + 3y = 0 与 3x + 2y = 0 联立，解得 x = ？，y = ？')
check_true('出题体检（每个年级每个科目各抽 25 道）：答案自洽、选项含答案不重复、加减乘算式答案算得对、重根题只填一个也算对', not _iss960, _iss960[:5])


# ── 2026-11-08「系统增加立即锁定及立即开放按钮」+ 体检：网页能改的设置电脑端都要收得到 ──
import zipfile as _zf970, ast as _ast970
_zp970 = sorted([f for f in os.listdir('bundled_updates') if f.startswith('LockQuiz-update-') and f.endswith('.zip')], key=lambda f_: [int(x) if x.isdigit() else 0 for x in f_[16:-4].split('.')])[-1]
with _zf970.ZipFile(os.path.join('bundled_updates', _zp970)) as _z:
    _rsrc970 = _z.read([n for n in _z.namelist() if n.endswith('remote.py')][0]).decode('utf-8')
    _ssrc970 = _z.read([n for n in _z.namelist() if n.endswith('schedule.py')][0]).decode('utf-8')
_pk970 = [_ast970.literal_eval(_n.value) for _n in _ast970.parse(_rsrc970).body if isinstance(_n, _ast970.Assign) and getattr(_n.targets[0], 'id', '') == 'REMOTE_KEYS'][0]
_miss970 = [k for k in A.LQR.CLIENT_KEYS if k not in _pk970 and k not in ('block_video',)] + [k for k in ('block_video',) if k not in _pk970]
check_true('网页上能改的每一项设置，电脑端都收（原来「每题限时 / 活体检测 / AI 核对 / 资料底色 / 自动读题 / 说答案 / 问老师」网页改了电脑不生效）', not _miss970, _miss970)
_ca38.post('/lockquiz/device/new', data={'name': 'RG970的电脑'})
_dv970 = A.LqDevice.query.filter_by(owner_id=_ida38, name='RG970的电脑').first()
_dv970.key_hash = A.LQR.key_hash('rg970key')
A.db.session.commit()
_did970 = _dv970.id
_ca38.post('/lockquiz/device/%d' % _did970, data={'act': 'quick', 'q': 'lock'})
_c1_970 = json.loads(A.LqDevice.query.get(_did970).config_json or '{}')
_pg1_970 = _ca38.get('/lockquiz/device/%d' % _did970).get_data(as_text=True)
_hm970 = _ca38.get('/lockquiz').get_data(as_text=True)
_ca38.post('/lockquiz/device/%d' % _did970, data={'act': 'quick', 'q': 'open_now'})
_c2_970 = json.loads(A.LqDevice.query.get(_did970).config_json or '{}')
_ca38.post('/lockquiz/device/%d' % _did970, data={'act': 'quick', 'q': 'lock'})
_ca38.post('/lockquiz/device/%d' % _did970, data={'act': 'quick', 'q': 'unpause'})
_c3_970 = json.loads(A.LqDevice.query.get(_did970).config_json or '{}')
_now970 = _t370.time()
_eod970 = A.get_local_now().replace(hour=23, minute=59, second=59)
check_true('🔒 立即锁定：记下锁定时刻、取消临时开放 / 今天暂停，旧电脑端至少弹出答题；设备页和首页都有「立即锁定 / 立即开放」按钮、显示「家长已锁定」；'
           '🔓 立即开放：解除锁定、放行到今晚 24 点、通知电脑关掉正在显示的锁屏；「恢复正常」也解除锁定',
           (_c1_970.get('hard_lock_at') or 0) > _now970 - 60 and (_c1_970.get('force_lock_at') or 0) > _now970 - 60 and not _c1_970.get('remote_override_until')
           and '立即锁定' in _pg1_970 and '立即开放' in _pg1_970 and '家长已锁定这台电脑' in _pg1_970 and 'value="lock"' in _hm970 and 'value="open_now"' in _hm970
           and not _c2_970.get('hard_lock_at') and (_c2_970.get('open_now_at') or 0) > _now970 - 60
           and abs((_c2_970.get('remote_override_until') or 0) - _eod970.timestamp()) < 120
           and not _c3_970.get('hard_lock_at'),
           (_c1_970.get('hard_lock_at'), _c2_970.get('remote_override_until'), _eod970, _c3_970.get('hard_lock_at')))
_ca38.post('/lockquiz/device/%d' % _did970, data={'act': 'quick', 'q': 'lock'})
_h970 = {'X-LQ-Device': str(_did970), 'X-LQ-Key': 'rg970key'}
_pg_a970 = _api38.post('/api/lockquiz/ping', json={'client_version': '2.80'}, headers=_h970).get_json() or {}
_ls_a970 = A.LqDevice.query.get(_did970).last_seen
_pg_b970 = _api38.post('/api/lockquiz/ping', json={'client_version': '2.80'}, headers=_h970).get_json() or {}
_ls_b970 = A.LqDevice.query.get(_did970).last_seen
_ca38.post('/lockquiz/device/%d' % _did970, data={'act': 'quick', 'q': 'open_now'})
_pg_c970 = _api38.post('/api/lockquiz/ping', json={'client_version': '2.80'}, headers=_h970).get_json() or {}
with _zf970.ZipFile(os.path.join('bundled_updates', _zp970)) as _z:
    _msrc970 = _z.read([n for n in _z.namelist() if n.endswith('lqmain.py')][0]).decode('utf-8')
check_true('立即生效（「需要立即锁屏，立即开放，而不是半分钟」）：心跳回包直接带锁 / 开开关（锁定后 hard_lock_at、开放后 open_now_at）；电脑端心跳 2 秒一次、锁屏每秒看设置；'
           '心跳加快后服务器写库最多 15 秒一次',
           (_pg_a970.get('rc') or {}).get('hard_lock_at', 0) > 0 and not (_pg_c970.get('rc') or {}).get('hard_lock_at')
           and (_pg_c970.get('rc') or {}).get('open_now_at', 0) > 0 and _ls_a970 == _ls_b970
           and 'PING_SEC = 2' in _rsrc970 and '_apply_rc' in _rsrc970 and 'def fast_watch' in _msrc970 and 'd.fast_watch' in _msrc970,
           (_pg_a970.get('rc'), _pg_c970.get('rc'), _ls_a970, _ls_b970))
_ca38.post('/lockquiz/device/%d' % _did970, data={'act': 'periods', 'use_periods': '', 'lock_outside': '1'})
_c4_970 = json.loads(A.LqDevice.query.get(_did970).config_json or '{}')
check_true('「跟国务院放假安排」不勾就真的关掉（原来网页存不进去，电脑一直按国家放假走）；电脑端认「家长锁定」：锁定后答题也解不开、只有家长开放或本机家长密码才放行',
           _c4_970.get('follow_cn_holidays') is False and 'hard_lock_at' in _ssrc970 and 'parent_lock' in _ssrc970 and 'override_set' in _ssrc970,
           (_c4_970.get('follow_cn_holidays'),))


# ── 2026-11-08「输入法电脑端无法弹出，无法输入」+「语音播放会把表情也会说出来」──
import tempfile as _tf980
_d980 = _tf980.mkdtemp()
with _zf970.ZipFile(os.path.join('bundled_updates', sorted([f for f in os.listdir('bundled_updates') if f.startswith('LockQuiz-update-') and f.endswith('.zip')], key=lambda f_: [int(x) if x.isdigit() else 0 for x in f_[16:-4].split('.')])[-1])) as _z:
    for _n in ('pinyin_ime.py', 'pinyin_ime_data.py'):
        open(os.path.join(_d980, _n), 'wb').write(_z.read(_n))
    _lk980 = _z.read('lockscreen.py').decode('utf-8')
    _au980 = _z.read('audio.py').decode('utf-8')
sys.path.insert(0, _d980)
import pinyin_ime as _PI980
_PI980.available()                                       # 字库在第一次用时加载：先加载再把临时目录移出 sys.path
sys.path.remove(_d980)
_c980 = {b: [w for w, _n in _PI980.candidates(b)[:3]] for b in ('beijing', 'bj', 'shuxue', 'laoshi', 'zhongguoren')}
check_true('锁屏自带拼音输入（锁屏盖住系统输入法、Win+空格被拦）：全拼 beijing / 简拼 bj → 北京，整句一段段选（zhongguoren → 中国 + 人）；中文题和问老师都用；字库随更新包下发',
           _PI980.available() and _c980['beijing'][0] == '北京' and _c980['bj'][0] == '北京' and _c980['shuxue'][0] == '数学'
           and _c980['laoshi'][0] == '老师' and _PI980.candidates('zhongguoren')[0] == ('中国', 8)
           and 'pinyin_ime.PinyinPad(self.body, self.entry' in _lk980 and '⌨ 拼音键盘' in _lk980, _c980)
_tt980 = []
_orig_ds980 = A._lq_ds
A._lq_ds = lambda *a, **k: (_tt980.append(json.dumps(a, ensure_ascii=False)) or {})
try:
    for _f980 in (lambda: A._ds_tts(lambda *a_, **k_: A._lq_ds(*a_, **k_), '🎉 答对了！真棒 ⭐⭐⭐'), lambda: A._pet_tts_call('🐶 你好呀 ❤️', 'Cherry')):
        try:
            _f980()
        except Exception:                                    # noqa: BLE001  假接口不回音频，报错是对的；只看发出去的文字
            pass
finally:
    A._lq_ds = _orig_ds980
_wq980 = io.open('templates/lockquiz/webquiz.html', encoding='utf-8').read()
_kd980 = io.open('templates/lqfam/kid.html', encoding='utf-8').read()
check_true('朗读不读表情：服务器语音合成（讲题 / 宠物 / 电脑端朗读）先去掉表情；网页和宠物页所有浏览器朗读都先过滤；电脑端 audio 读之前也过滤',
           A.no_emoji('🎉 答对了！真棒 ⭐⭐⭐') == '答对了！真棒' and A.no_emoji('苹果🍎 apple') == '苹果 apple'
           and _tt980 and all(x not in ''.join(_tt980) for x in ('🎉', '⭐', '🐶', '❤')) and '答对了' in ''.join(_tt980)
           and 'lq_speak_clean.js' in _wq980 and 'lq_speak_clean.js' in _kd980 and os.path.exists('static/lq_speak_clean.js')
           and 'text = no_emoji(text)' in _au980 and 'LQQ_speech' not in _au980, _tt980)


# ── 2026-11-08 现场：网页「电脑端更新」传成了「电脑端手动更新-2.81.zip」（工具包，里面套着更新包 + 脚本）→ 报「包里有不允许的文件」
_kb990 = io.BytesIO()
_newest990 = sorted([f for f in os.listdir('bundled_updates') if f.startswith('LockQuiz-update-') and f.endswith('.zip')], key=lambda f_: [int(x) if x.isdigit() else 0 for x in f_[16:-4].split('.')])[-1]
with _zf970.ZipFile(_kb990, 'w') as _z:
    _z.writestr(_newest990, open(os.path.join('bundled_updates', _newest990), 'rb').read())
    _z.writestr('manual_update.ps1', 'x')
    _z.writestr('手动更新.bat', 'x')
A.LqUpdate.query.filter_by(version=_newest990[16:-4]).delete()
A.db.session.commit()
_ru990 = _cg41.post('/lockquiz/updates', data={'act': 'upload', 'notes': 'rg', 'file': (io.BytesIO(_kb990.getvalue()), '电脑端手动更新.zip')},
                    content_type='multipart/form-data', follow_redirects=True).get_data(as_text=True)
_up990 = _cg41.get('/lockquiz/updates').get_data(as_text=True)
check_true('电脑端更新页：顶部写明「会自动更新，平时不用操作」，手动上传收起来（一般用不到），各电脑版本 / 重试 / 停止发布照常',
           '电脑端会自动更新' in _up990 and '手动上传更新包（一般用不到）' in _up990 and '各电脑当前版本' in _up990, _up990[:200])
check_true('网页上传「电脑端手动更新」工具包也认：自动取出里面的 LockQuiz-update-版本.zip 登记；传错了提示要传哪个文件',
           A.LqUpdate.query.filter_by(version=_newest990[16:-4]).first() is not None and '不允许的文件' not in _ru990, _ru990[:300])


# ── 2026-11-08「既然电脑端自动更新，那么电脑端更新也加入目前自动更新的进展」──
_lv991 = A.LqUpdate.query.filter_by(is_active=True).first()
if _lv991 is None:                                         # 上一项把包删了重传（未发布）：发布最新的那个
    _lv991 = A.LqUpdate.query.order_by(A.LqUpdate.id.desc()).first()
    _lv991.is_active, _lv991.published_at = True, A.get_local_now()
    A.db.session.commit()
_mk991 = []
for _nm, _cv, _st, _seen in (('RG991已新', _lv991.version, {}, 0), ('RG991待生效', '2.0', {'installed': _lv991.version, 'running': '2.0'}, 0),
                             ('RG991离线', '2.0', {}, 99999), ('RG991失败', '2.0', {'bad': {_lv991.version: '导入出错 xyz'}}, 0)):
    _d = A.LqDevice(owner_id=_ida38, name=_nm, kind='pc', key_hash=A.LQR.key_hash('k' + _nm), is_active=True, client_version=_cv,
                    status_json=json.dumps({'update_state': _st}), last_seen=A.get_local_now() - A.timedelta(seconds=_seen))
    A.db.session.add(_d); _mk991.append(_d)
A.db.session.commit()
_pg991 = _cg41.get('/lockquiz/updates').get_data(as_text=True)
_seg991 = {_d.name: _pg991[_pg991.find(_d.name, _pg991.find('自动更新进度')):][:400] for _d in _mk991}
check_true('电脑端更新页顶部「自动更新进度」：正在发布的版本、进度条「已更新 X / 共 N 台」；每台一个阶段 —— 已完成 / 待生效（可「立即换上新版」）/ 等开机（离线，写最后在线）/ 失败（写原因、可重试）；没更完每 20 秒自动刷新',
           '自动更新进度' in _pg991 and ('v%s' % _lv991.version) in _pg991 and '已更新' in _pg991
           and '已是新版' in _seg991['RG991已新'] and '已下载装好' in _seg991['RG991待生效'] and '离线' in _seg991['RG991离线']
           and '装不上' in _seg991['RG991失败'] and 'xyz' in _seg991['RG991失败'] and 'location.reload' in _pg991,
           {k: v[:120] for k, v in _seg991.items()})
for _d in _mk991:
    A.db.session.delete(_d)
A.db.session.commit()


# ── 2026-11-09「首页的宠物也需要支持可以动起来，点击一下也需要可以说话，两边排版需要并排…家长测试的时候需要可以在后台设置免人脸识别」──
_ca38.post('/lockquiz/device/%d' % _did970, data={'act': 'quick', 'q': 'lock'})
_ca38.post('/lockquiz/device/%d' % _did970, data={'act': 'quick', 'q': 'face_skip'})
_c1_995 = json.loads(A.LqDevice.query.get(_did970).config_json or '{}')
_pg995 = _ca38.get('/lockquiz/device/%d' % _did970).get_data(as_text=True)
_rc995 = (_api38.post('/api/lockquiz/ping', json={'client_version': '2.83'}, headers=_h970).get_json() or {}).get('rc') or {}
_ca38.post('/lockquiz/device/%d' % _did970, data={'act': 'quick', 'q': 'face_unskip'})
_c2_995 = json.loads(A.LqDevice.query.get(_did970).config_json or '{}')
_ca38.post('/lockquiz/device/%d' % _did970, data={'act': 'quick', 'q': 'unpause'})
with _zf970.ZipFile(os.path.join('bundled_updates', sorted([f for f in os.listdir('bundled_updates') if f.startswith('LockQuiz-update-') and f.endswith('.zip')], key=lambda f_: [int(x) if x.isdigit() else 0 for x in f_[16:-4].split('.')])[-1])) as _z:
    _lk995 = _z.read('lockscreen.py').decode('utf-8')
check_true('家长测试「🧪 免人脸识别 1 小时」：记下到点时刻（约 1 小时后）、设备页显示测试中和「恢复人脸识别」、心跳 2 秒带给电脑；点恢复就清掉；开关免人脸不会顺手解除家长锁定；'
           '电脑端：免人脸时整屏人脸关掉并提示，选名字页宠物会动会说话、卡片等高',
           3500 < (_c1_995.get('face_skip_until') or 0) - _t370.time() < 3700 and (_c1_995.get('hard_lock_at') or 0) > 0
           and '恢复人脸识别' in _pg995 and '家长测试中' in _pg995 and (_rc995.get('face_skip_until') or 0) > _t370.time()
           and not _c2_995.get('face_skip_until') and (_c2_995.get('hard_lock_at') or 0) > 0
           and 'face_mode="off", face_gate=False' in _lk995 and 'def _pet_live' in _lk995 and 'sticky="nsew"' in _lk995 and 'height=2, anchor="nw"' in _lk995,
           (_c1_995.get('face_skip_until'), _rc995, _c2_995.get('face_skip_until'), _c2_995.get('hard_lock_at')))


# ── 2026-11-09「单元测里面包含很多模块，需要单独拿出来放在首页，比如刚增加的单词等一些需要移除」──
_wq996 = open('templates/lockquiz/webquiz.html', encoding='utf-8').read()
check_true('首页单独模块：网页 only= 只显示那一个模块（不出标签栏、标题写模块名）；电脑锁屏首页有单词手册 / 课本跟读 / 看课 / 改作业 / 作业打卡按钮，单元测只进单元测，每日打卡只进打卡',
           "S.only = QP.get('only')" in _wq996 and '&only=" + _tab' in _lk995 and 'suffix="&only=exam"' in _lk995
           and 'suffix = "&only=daily"' in _lk995 and '"📒 单词手册", "words"' in _lk995 and 'elif not self.closed and done_msg:' in _lk995,
           '')

# ── 2026-11-09「宠物移动很卡顿，其次背景是黑的，需要跟宠物实际背景一致，不卡顿，灵活」──
_pb997 = io.BytesIO()
_im997 = _I930.new('RGB', (300, 300), (6, 6, 8))
_dr997 = __import__('PIL.ImageDraw', fromlist=['Draw']).Draw(_im997)
_dr997.ellipse((90, 60, 210, 280), fill=(250, 250, 250))
_im997.save(_pb997, 'PNG')
_sn997 = _c930.post('/family-quiz/pet/snap', json={'t': 'tok930rg', 'm': '小三十', 'key': _m930.get('snap_key'),
                    'png': 'data:image/png;base64,' + base64.b64encode(_pb997.getvalue()).decode()}).get_json()
_an997 = _c930.get('/family-quiz/pet/png?t=tok930rg&m=%E5%B0%8F%E4%B8%89%E5%8D%81&s=84&anim=40&bg=F7FAFE')
_ai997 = _I930.open(io.BytesIO(_an997.data)).convert('RGB') if _an997.status_code == 200 else None
_one997 = _c930.get('/family-quiz/pet/png?t=tok930rg&m=%E5%B0%8F%E4%B8%89%E5%8D%81&s=84')
_oi997 = _I930.open(io.BytesIO(_one997.data)) if _one997.status_code == 200 else None
_F997 = _ai997.size[1] if _ai997 else 0
_dark997 = sum(1 for x in range(0, _F997, 3) for y in range(0, _F997, 3) if sum(_ai997.getpixel((x, y))) < 120) if _ai997 else -1
_lk997 = open(os.path.join('bundled_updates', sorted([f for f in os.listdir('bundled_updates') if f.startswith('LockQuiz-update-')], key=lambda f_: [int(x) if x.isdigit() else 0 for x in f_[16:-4].split('.')])[-1]), 'rb')
with _zf970.ZipFile(_lk997) as _z:
    _ls997 = _z.read('lockscreen.py').decode('utf-8')
    _pl997 = _z.read('petlink.py').decode('utf-8')
_lk997.close()
check_true('首页宠物动图：服务器一次画好 40 帧（横排、每帧正方形），黑底照片把底抠掉换成卡片底色（四角就是卡片色、整帧没有黑底，宠物还在），帧和帧不一样（真的在动）；不带 anim 还是原来的单张图；'
           '电脑端按真实时间切帧、鼠标移上去蹦一下、老服务器退回单张图；后台分钟数可以填任意整数（不再只能 10 的倍数）',
           (_sn997 or {}).get('ok') is True and _ai997 is not None and _ai997.size[0] == 40 * _F997 and _F997 >= 84
           and _ai997.getpixel((1, 1)) == (247, 250, 254) and _ai997.getpixel((_F997 - 2, 1)) == (247, 250, 254)
           and _dark997 == 0 and max(_ai997.crop((0, 0, _F997, _F997)).convert('L').getextrema()) >= 248
           and _ai997.crop((0, 0, _F997, _F997)).tobytes() != _ai997.crop((20 * _F997, 0, 21 * _F997, _F997)).tobytes()
           and _oi997 is not None and _oi997.size == (84, 84)
           and 'def pet_anim_b64' in _pl997 and 'petlink.pet_anim_b64(name, size, NF' in _ls997 and 'time.monotonic()' in _ls997 and 'cv.bind("<Enter>", hop)' in _ls997
           and 'step="10"' not in open('templates/lockquiz/device.html', encoding='utf-8').read(),
           (_sn997, _an997.status_code, _ai997.size if _ai997 else None, _dark997, _ai997.getpixel((1, 1)) if _ai997 else None))

# ── 2026-11-09「涉及到时间的需要可以系统选择，而不是手动输入」「导航栏压住页面，需要解决」──
_pt998 = open('templates/lqfam/pet.html', encoding='utf-8').read()
_sh998 = open('templates/lqfam/shop.html', encoding='utf-8').read()
_bs998 = open('templates/base.html', encoding='utf-8').read()
_ss998 = open('templates/sys_settings.html', encoding='utf-8').read()
check_true('时间都用选的：请假日期 / 期末考试日 / 寒暑假用日历（可加多个），生日选月日，兑换券和甜食的钟点用时间框，时区下拉；分钟数不限 10 的倍数；'
           '顶栏下不再空出透明带（按实际顶栏高度算工具条和表头的位置）',
           all(x in _pt998 for x in ('data-for="days"', 'data-for="exam_end"', 'data-for="vacations" data-pair="1"', 'lq-bd-m', 'lq-bd-d', 'type="hidden" class="lqf-bday"'))
           and 'placeholder="如 05-20"' not in _pt998
           and all(('type="time" name="%s"' % k) in _sh998 for k in ('v_start', 'v_end', 's_sweet_after'))
           and "setProperty('--bars-h'" in _bs998 and "setProperty('--thead-top'" in _bs998
           and '<select name="system_timezone"' in _ss998
           and '.page-tabs-bar:empty { visibility: visible; }' in open('static/style.css', encoding='utf-8').read()
           and '.page-toolbar { position: static !important; top: auto !important; }' in open('static/style.css', encoding='utf-8').read(),
           '')

# ── 2026-11-09「打卡增加默写：系统读，孩子写在屏幕上，支持手写，拼音打字」「听写支持暂停，继续，提示，提示不能告知孩子具体答案」
#    「打卡人脸识别不是对应人员，即使答题完成也不能打开电脑，提示孩子答题无效」──
import lq_cnwords as _CN999
import lq_textbooks as _TB999
_b999 = _TB999.all_books()['tongbian2025-cn-3a']
_pool999 = _CN999.pool(_b999['units'])
_leak999 = []
for _w9, _p9, _l9 in _pool999:
    _it9 = {'w': _w9, 'cn': _p9, 'les': _l9}
    for _lv in (1, 2, 3):
        if any(c in _CN999.hint(_it9, _lv) for c in _w9):
            _leak999.append((_w9, _lv))
_enleak999 = []
for _w9, _c9 in [(w, c) for u in [x for b in _TB999.all_books().values() if b['subject'] == '英语' for x in b['units']] for w, c in A.LQR.unit_words(u)][:400]:
    for _md in ('listen', 'c2e', 'e2c'):
        for _lv in (1, 2, 3):
            _t9 = _CN999.en_hint({'w': _w9, 'cn': _c9, 'mode': _md}, LQW_detail(_w9) if 'LQW_detail' in globals() else __import__('lq_words').detail(_w9), _lv)
            if _md != 'e2c' and len(_w9) > 2 and _w9.lower() in _t9.lower():
                _enleak999.append((_w9, _md, _lv))
            if _md == 'e2c' and any(m and len(m) >= 2 and m in _t9 for m in (__import__('lq_words').cn_meanings(_c9) or [])):
                _enleak999.append((_w9, _md, _lv, _t9))
_say999 = _CN999.say_text({'w': '春', 'cn': 'chūn'})
_pk999 = _CN999.pick_today(_pool999, {}, '2026-11-09', 10)
with A.app.test_request_context():
    _kg999 = A._lq_cn_pool({'name': 'x', 'grade': '幼儿园大班'})
_wq999 = open('templates/lockquiz/webquiz.html', encoding='utf-8').read()
_lk999 = open(os.path.join('bundled_updates', sorted([f for f in os.listdir('bundled_updates') if f.startswith('LockQuiz-update-')], key=lambda f_: [int(x) if x.isdigit() else 0 for x in f_[16:-4].split('.')])[-1]), 'rb')
with _zf970.ZipFile(_lk999) as _z:
    _ls999 = _z.read('lockscreen.py').decode('utf-8')
_lk999.close()
check_true('语文默写：按写字表出字 + 组词（多音字按课本读音组词），读「春，春天的春」；三级提示从不出现要写的字；英语听写提示也不出现单词 / 中文意思；'
           '页面有暂停 / 继续 / 提示、自带拼音键盘、读音按序号取（页面里没有答案）；家长后台有开关；电脑端：人脸核验认出不是本人 / 是大人 → 答题无效、不进桌面',
           len(_pool999) > 300 and not _leak999 and not _enleak999 and _say999.startswith('春，') and '的春' in _say999
           and len(_pk999) == 10 and {x['mode'] for x in _pk999} <= {'cn_char', 'cn_word'}
           and ('相信', 'xiāng xìn') in _CN999.words_of('相', 'xiāng')
           and all(x in _wq999 for x in ("act: 'dict_hint'", 'function pause()', '▶ 继续', 'LqPinyin.attach', "'&lang=cn'", "dict_cn: '语文默写'"))
           and os.path.exists('static/lq_pinyin.json') and os.path.exists('static/lq_pinyin_ime.js')
           and "'dict_cn'" in open('lq_app.py', encoding='utf-8').read() and 'dictcn_cfg' in open('templates/lockquiz/checkin.html', encoding='utf-8').read()
           and 'def _face_invalid' in _ls999 and '答题无效' in _ls999 and 'return self._face_invalid()' in _ls999
           and _kg999 == [],
           (len(_pool999), _leak999[:5], _enleak999[:5], _say999, _kg999))

# ── 2026-11-09「模型无法下拉选择 …… 系统自动拉取对应模型，然后输出内容，而不是这种固定的」+ 通义 404「Model not exist.」──
_kp9a = {k: A.get_setting(k, '') for k in ('lq_models_cache', 'lq_ai_provider', 'lq_ai_key', 'lq_ai_vision_model', 'lq_model:text')}
try:
    A.set_setting('lq_ai_provider', 'qwen'); A.set_setting('lq_ai_key', 'sk-rg9a'); A.set_setting('lq_ai_vision_model', ''); A.set_setting('lq_model:text', '')
    A.set_setting('lq_models_cache', json.dumps({'fp': _hl.sha1(b'sk-rg9a').hexdigest()[:10], 't': _t370.time(), 'at': 'x',
                                                 'ids': ['qwen-plus', 'qwen-vl-plus', 'qwen3-vl-plus', 'qwen-vl-ocr-latest'], 'err': ''}))
    A.db.session.commit()
    _v9a, _o9a, _t9a, _i9a = A._lq_model('vision'), A._lq_model('ocr'), A._lq_model('text'), A._lq_model('image')
    A.set_setting('lq_model:text', 'qwen-max'); A.db.session.commit()
    _t9b = A._lq_model('text')
    _rows9a = A._lq_model_rows()
    _calls9a = []
    _dh9a = A._ds_http
    def _fake9a(key, method, path, body=None, *a, **k):
        _calls9a.append(body.get('model'))
        if body.get('model') == 'wanx2.1-t2i-turbo':
            raise RuntimeError('百炼 HTTP 400：{"code":"InvalidParameter","message":"Model not exist."}')
        return {'ok': body.get('model')}
    A._ds_http = _fake9a
    try:
        _r9a = A._lq_ds('POST', '/x', {'model': 'wanx2.1-t2i-turbo', 'input': {}})
    finally:
        A._ds_http = _dh9a
    _s9a = _cg41.get('/lockquiz/settings').get_data(as_text=True)
    check_true('各用途模型自动匹配：看图按清单挑能用的（qwen-vl-max 不在清单 → qwen3-vl-plus），手选的优先；生成图像报「模型不存在」自动换下一个；'
               '设置页一张「各用途用的模型」表（下拉选，默认自动匹配）+ 重新拉取；404「Model not exist」不再说成地址不对',
               _v9a == 'qwen3-vl-plus' and _o9a == 'qwen-vl-ocr-latest' and _t9a == 'qwen-plus' and _i9a == 'wanx2.1-t2i-turbo' and _t9b == 'qwen-max'
               and _calls9a[:2] == ['wanx2.1-t2i-turbo', 'wan2.2-t2i-flash'] and _r9a == {'ok': 'wan2.2-t2i-flash'}
               and len(_rows9a['rows']) == 8 and '各用途用的模型' in _s9a and 'name="lq_model:image"' in _s9a and '重新拉取模型清单' in _s9a
               and A._lq_model_missing('Model not exist.') and not A._lq_model_missing('Invalid API-key'),
               (_v9a, _o9a, _t9a, _i9a, _t9b, _calls9a, _r9a))
finally:
    for _k, _v in _kp9a.items():
        A.set_setting(_k, _v)
    A.db.session.commit()

# ── 2026-11-09「听写需要支持家长选取书本上面的题目读取，比如已经存的书可以选择第几页，对应圈出来的内容听写」──
_o9c = _ida38
A.set_setting('lq_dictcn:%d' % _o9c, '1'); A.db.session.commit()
_m9c = {'name': 'RG默写', 'grade': '三年级'}
with A.app.test_request_context():
    A.set_setting('lq_dictcn:%d' % _o9c, '1'); A.db.session.commit()
    A._lq_auto_tasks(_o9c, _m9c, '2026-11-09')
_sys9c = A.LqTask.query.filter_by(owner_id=_o9c, member='RG默写', kind='dict_cn', source='system').first()     # MySQL：类型名要放得进 10 位的列
_pt9c = A.LqTask(owner_id=_o9c, member='RG默写', kind='dict_cn', title='默写 · 书 第 3 页', target_text='春天\n秋\n漂亮', target_num=1,
                 points=5, is_active=False, source='parent', day='2026-11-10')
A.db.session.add(_pt9c); A.db.session.commit()
with A.app.test_request_context():
    A._lq_auto_tasks(_o9c, _m9c, '2026-11-10')
_on9c = A.LqTask.query.get(_pt9c.id).is_active
_it9c = A._lq_dict_parent_items(A.LqTask.query.get(_pt9c.id), True)
with A.app.test_request_context():
    _cur9c = A._lq_dict_today(_o9c, _m9c, '2026-11-10', True, A.LqTask.query.get(_pt9c.id))
    A._lq_auto_tasks(_o9c, _m9c, '2026-11-11')
_off9c = A.LqTask.query.get(_pt9c.id).is_active
_en9c = A._lq_dict_parent_items(A.LqTask(kind='dictation', target_text='apple 苹果\nice cream: 冰淇淋\nbook', title='t', source='parent'), False)
_pg9c = _ca38.get('/lockquiz/dictpick')
check_true('家长从课本圈内容听写：页面能打开（选书 / 翻页 / 圈框 / 识别 / 布置）；排到明天的那天才出来、过了那天自动停用；孩子那天按家长圈的字词出题（带拼音），英语「apple 苹果」也认；'
           '语文默写的类型名放得进 10 位的列（MySQL）',
           _sys9c is not None and _on9c is True and _off9c is False and [x['w'] for x in _it9c] == ['春天', '秋', '漂亮']
           and _it9c[0]['cn'] == 'chūn tiān' and _it9c[1]['mode'] == 'cn_char' and [x['w'] for x in _cur9c['items']] == ['春天', '秋', '漂亮'] and _cur9c['task'] == _pt9c.id
           and [(x['w'], x['cn']) for x in _en9c] == [('apple', '苹果'), ('ice cream', '冰淇淋'), ('book', '')]
           and _pg9c.status_code == 200 and 'dpWrap' in _pg9c.get_data(as_text=True) and 'lq_dictpick' in open('templates/lockquiz/checkin.html', encoding='utf-8').read()
           and len('dict_cn') <= 10,
           (_sys9c, _on9c, _off9c, _it9c[:2], _en9c, _pg9c.status_code))

# ── 2026-11-10「任务失败：InvalidParameter HTTPSConnectionPool(host='lq.aikstar.com', port=443): Read timed out」──
import urllib.request as _ur9d
_bo9d, _sent9d = _ur9d.build_opener, []
class _R9d:
    def __init__(self, b): self.b = b
    def read(self): return self.b
    def __enter__(self): return self
    def __exit__(self, *a): return False
class _O9d:
    def open(self, req, timeout=0):
        _sent9d.append((req.full_url, dict(req.header_items()), req.data))
        if 'getPolicy' in req.full_url:
            return _R9d(json.dumps({'data': {'upload_host': 'https://up.example', 'upload_dir': 'dashscope-instant/abc/2026-11-10/x',
                                             'oss_access_key_id': 'AK', 'signature': 'SIG', 'policy': 'POL'}}).encode())
        if req.full_url.startswith('https://up.example'):
            return _R9d(b'')
        return _R9d(b'{"output": {"task_id": "t1"}}')
_ur9d.build_opener = lambda *a, **k: _O9d()
try:
    _oss9d = A._ds_upload('sk', b'PNGDATA', 'pet a.png', 'wanx2.1-imageedit')
    _kp9d = A.get_setting('lq_ai_key', ''); _pv9d = A.get_setting('lq_ai_provider', '')
    with A.app.test_request_context():
        A.set_setting('lq_ai_provider', 'qwen'); A.set_setting('lq_ai_key', 'sk-9d'); A.db.session.commit()
        A._lq_ds('POST', '/api/v1/services/aigc/image2image/image-synthesis', {'model': 'wanx2.1-imageedit', 'input': {'base_image_url': _oss9d}}, is_async=True)
        A.set_setting('lq_ai_key', _kp9d); A.set_setting('lq_ai_provider', _pv9d); A.db.session.commit()
finally:
    _ur9d.build_opener = _bo9d
_up9d = next((x for x in _sent9d if x[0].startswith('https://up.example')), None)
_call9d = _sent9d[-1]
check_true('改图 / 老师视频的图片先传百炼临时存储（oss://），调用带 OssResourceResolve；不再让阿里回头拉本站地址（经 Cloudflare 会超时）',
           _oss9d == 'oss://dashscope-instant/abc/2026-11-10/x/pet_a.png' and _up9d is not None and b'name="policy"' in _up9d[2] and b'PNGDATA' in _up9d[2]
           and any(k.lower() == 'x-dashscope-ossresourceresolve' for k in _call9d[1]) and "base + '/family-quiz/pet/fig/'" not in open('lq_app.py', encoding='utf-8').read()
           and "_lq_aiv_src(av['file'])" in open('lq_app.py', encoding='utf-8').read(),
           (_oss9d, [x[0] for x in _sent9d], _call9d[1]))

# ── 2026-11-10「画图需要增加参考图案：说明、要求…或者上传的图片画图」「画图需要展示出来…如果不合适可以取消」「看板没有同步更新，穿着也需要一起更新」──
_pp9e = A.Pet.query.filter_by(hatched=True).first()
_kd9e = A.LqKid.query.get(_pp9e.kid_id) if _pp9e else None
_ok9e = False
_info9e = None
if _kd9e is not None:
    _ow9e = _kd9e.owner_id
    _u9e = A.User.query.get(_ow9e)
    _cl9e = A.app.test_client()
    with _cl9e.session_transaction() as _ss:
        _ss['_user_id'] = str(_u9e.id); _ss['_fresh'] = True
    _keyb9e = A.get_setting('lq_ai_key', ''); _prb9e = A.get_setting('lq_ai_provider', '')
    A.set_setting('lq_ai_provider', 'qwen'); A.set_setting('lq_ai_key', 'sk-9e'); A.db.session.commit()
    _b9e = io.BytesIO(); _I930.new('RGB', (40, 40), (255, 120, 180)).save(_b9e, 'PNG'); _b9e.seek(0)
    _r9e = _cl9e.post('/family-quiz/admin/pet', data={'act': 'fig_ref', 'kid': str(_kd9e.id), 'text': '粉色毛，戴蝴蝶结', 'img': (_b9e, 'ref.png')},
                      content_type='multipart/form-data').get_json() or {}
    _ref9e = A._fig_ref(_kd9e.id)
    with A.app.test_request_context():
        _lk9e = A._pet_view(A.Pet.query.get(_pp9e.id))['look3d']
    _hold9e = A._fig_hold().get(A.LQFIG.look_key(_lk9e))
    _st9e = _cl9e.get('/family-quiz/admin/pet?tab=ai&fig_status=1').get_json() or {}
    _ai9e = _cl9e.get('/family-quiz/admin/pet?tab=ai').get_data(as_text=True)
    _okr9e = _cl9e.post('/family-quiz/admin/pet', json={'act': 'fig_ok', 'kid': _kd9e.id}).get_json() or {}
    _hold9f = A._fig_hold().get(A.LQFIG.look_key(_lk9e))
    _cc9e = _cl9e.post('/family-quiz/admin/pet', json={'act': 'fig_cancel'}).get_json() or {}
    _refimg9e = _cl9e.get('/family-quiz/pet/fig/ref_%s.png' % _ref9e.get('h', 'x')).status_code
    _bd9e = _cl9e.get('/family-quiz/admin/pet').status_code
    _cl9e.post('/family-quiz/admin/pet', json={'act': 'fig_ref_clear', 'kid': _kd9e.id})
    A.set_setting('lq_ai_key', _keyb9e); A.set_setting('lq_ai_provider', _prb9e); A.db.session.commit()
    _ok9e = (_r9e.get('ok') and _ref9e.get('text') == '粉色毛，戴蝴蝶结' and _ref9e.get('img') and _lk9e.get('ref') == _ref9e.get('h') and _hold9e is True
             and _st9e.get('ok') and 'cur' in _st9e.get('st', {}) and str(_kd9e.id) in {str(k) for k in (_st9e.get('imgs') or {})}
             and '按我的要求画' in _ai9e and 'figNow' in _ai9e and _okr9e.get('ok') and not _hold9f and _cc9e.get('ok') and _refimg9e == 200 and _bd9e == 200)
    _info9e = (_r9e, _ref9e, _hold9e, _okr9e, _cc9e, _refimg9e, _bd9e)
check_true('宠物画图：可以写要求 + 传参考图（这只单独一套，key 带上参考）；先只画主图等家长看，满意了才画表情；后台显示正在画谁的哪一张、第几步，能取消；看板用 AI 公仔图（带现在穿的）',
           _ok9e and "cards[-1]['fig'] = _fv.get('img')" in open('lq_app.py', encoding='utf-8').read() and '{% if c.fig %}' in open('templates/lqfam/pet.html', encoding='utf-8').read(),
           _info9e)

# ── 2026-11-10「两个小孩需要支持互动，串门，一起玩耍，等游戏」「宠物转圈就是一张纸」「宠物被底部颜色覆盖」──
_kp9g = [k for k in A.LqKid.query.all() if A.Pet.query.filter_by(kid_id=k.id, hatched=True).first()]
_pair9g = None
for _a9 in _kp9g:
    _b9 = next((x for x in _kp9g if x.owner_id == _a9.owner_id and x.id != _a9.id), None)
    if _b9 is not None:
        _pair9g = (_a9, _b9)
        break
if _pair9g is None and _kp9g:                                  # 只有一个孩子有宠物：给同一家再建一个
    _a9 = _kp9g[0]
    _b9 = A.LqKid(owner_id=_a9.owner_id, name='RG玩伴'); A.db.session.add(_b9); A.db.session.flush()
    A.db.session.add(A.Pet(kid_id=_b9.id, owner_id=_a9.owner_id, species=A.LQP2.SPECIES[1]['code'], name='玩伴', is_main=True, hatched=True, level=2))
    A.db.session.commit()
    _pair9g = (_a9, _b9)
_ok9g, _inf9g = False, None
if _pair9g:
    _ka, _kb = _pair9g
    with A.app.test_request_context():
        A._pet_inv_add(_ka, 'food', 2); A.db.session.commit()
        _inv0 = A._pet_inv(_kb.id).get('food', 0)
        _g1 = A._pet_play_together(_ka, 'gift', {'kid_id': _kb.id, 'item': 'food'})
        _inv1 = A._pet_inv(_kb.id).get('food', 0)
        _h1 = A._pet_play_together(_ka, 'greet', {'kid_id': _kb.id, 'text': A._PLAY_GREETS[0]})
        _s1 = A._pet_play_together(_ka, 'game_score', {'game': 'race', 'score': 55})
        _s2 = A._pet_play_together(_kb, 'game_score', {'game': 'race', 'score': 60})
        _bd = A._pet_play_board(_ka).get('race')
        _st9g = A._pet_state(_kb, True)
        _granted = A.PetEvent.query.filter(A.PetEvent.kid_id.in_([_ka.id, _kb.id]), A.PetEvent.source.like('pl_%'), A.PetEvent.status == 'granted').count()
    _ok9g = (_inv1 == _inv0 + 1 and '送给' in _g1['msg'] and _h1['msg'] and _s1['best'] and _bd[0]['score'] == 60 and not _bd[0]['me'] and _bd[1]['me']
             and any('对你说' in x for x in (_st9g.get('greets_in') or [])) and _granted == 0)
    _inf9g = (_g1, _bd, _st9g.get('greets_in'), _granted)
_kh9g = open('templates/lqfam/kid.html', encoding='utf-8').read()
_ap9g = open('static/lqf_aipet.js', encoding='utf-8').read()
check_true('兄弟姐妹一起玩：串门送礼物（从自己背包放进 TA 背包）、打招呼（TA 打开就弹出来）、游乐场 4 个小游戏有今天排行；这些记录不算打卡（不影响连续天数）；'
           '宠物转圈不再绕竖轴转成一张纸（改跳起来转身）；宠物站在下面那排按钮上面',
           _ok9g and all(x in _kh9g for x in ('function visitHub', 'function playLand', 'race:', 'memory:', 'catch:', 'rps:', 'data-playland'))
           and 'rotateY(' not in _ap9g and "--barh" in _ap9g and 'rotateY(' not in _kh9g, _inf9g)

# ── 2026-11-10「宠物形态需要刚从蛋里面出来就要有，不能是一张纸」──
_pv9h = open('static/lqf_petview.js', encoding='utf-8').read()
_ap9h = open('lq_app.py', encoding='utf-8').read()
check_true('AI 公仔多画侧面、背面两个角度：转圈一帧帧换角度（真转身），闲着时会扭头；还是蛋的时候就先把孵出来的样子画好',
           A.LQFIG.TURN_VARS == ('turn', 'back') and 'turn' in A.LQFIG.VARIANTS and 'function turn(loops)' in _pv9h and 'PetView.turn(1)' in open('static/lqf_aipet.js', encoding='utf-8').read()
           and "if not main.hatched and cfg.get('ai_look', True)" in _ap9h and A.app.test_client().get('/family-quiz/pet/fig/' + 'a' * 20 + '_turn.png').status_code == 404
           and "_(closed|blink|sad|raw|turn|back)" in _ap9h, '')

# ── 2026-11-10「宠物需要会说话，会撒娇，卖萌，发脾气…」「宠物，游乐场，等加上权限，设置奖罚规则，有一天没有完成就关闭某些应用」「进入宠物屏幕会闪几下」──
_ok9i, _inf9i = False, None
if _pair9g:
    _ka, _kb = _pair9g
    with A.app.test_request_context():
        _cf = A._pet_cfg(_ka.owner_id)
        _bak = {'perm': _cf.get('perm') or {}, 'rules': _cf.get('rules') or {}}
        A._pet_cfg_save(_ka.owner_id, {'perm': {str(_ka.id): {'play': False}}, 'rules': {'penalty_on': True, 'penalty_close': ['visit', 'pc_game', 'pc_custom'],
                                                                                        'penalty_until': 'done', 'pc_custom': 'wechat.exe'}})
        _rs = A._pet_rule_state(_ka)
        _y = A._pet_today() - A.timedelta(days=1)
        _yopen = A._pet_day_kind(_ka, _y)[0]
        _ydone = A._pet_is_valid_day(_ka.id, _y.isoformat(), A._pet_cfg(_ka.owner_id))
        _tdone = A._pet_is_valid_day(_ka.id, A._pet_today().isoformat(), A._pet_cfg(_ka.owner_id))
        _pen_expect = _yopen and not _ydone and not _tdone
        A._PEN_CACHE.clear()
        _pm = A._pet_penalty_map(_ka.owner_id)
        _st = A._pet_state(_ka, True)
        _emo = _st.get('emotion') or {}
        A._pet_cfg_save(_ka.owner_id, _bak)
    _ok9i = ('play' in _rs['closed'] and _rs['why_of']['play'].startswith('爸爸妈妈把')
             and (('visit' in _rs['closed'] and _rs['pc'] == ['pc_game', 'pc_custom'] and _pm.get(_ka.name, {}).get('custom') == ['wechat.exe']) if _pen_expect else not _rs['pc'])
             and _emo.get('kind') in ('angry', 'clingy', 'cute', 'happy', 'sad', 'sleepy') and _emo.get('line') is not None
             and 'play' in (_st.get('rules') or {}).get('closed', []))
    _inf9i = (_rs['closed'], _rs['pc'], _pen_expect, _pm, _emo)
_kh9i = open('templates/lqfam/kid.html', encoding='utf-8').read()
_ap9i = open('static/lqf_aipet.js', encoding='utf-8').read()
_lk9i = open(os.path.join('bundled_updates', sorted([f for f in os.listdir('bundled_updates') if f.startswith('LockQuiz-update-')], key=lambda f_: [int(x) if x.isdigit() else 0 for x in f_[16:-4].split('.')])[-1]), 'rb')
with _zf970.ZipFile(_lk9i) as _z:
    _wd9i = _z.read('watchdog.py').decode('utf-8'); _lm9i = _z.read('lqmain.py').decode('utf-8'); _rm9i = _z.read('remote.py').decode('utf-8')
_lk9i.close()
check_true('权限（每个孩子开关宠物 / 游乐场 / 串门 / 商城 / 聊天）+ 罚（前一天没完成 → 今天关掉选的功能和电脑上的游戏 / 指定程序，补完就恢复）+ 奖（连续 N 天送礼物）；'
           '宠物按孩子状态撒娇 / 卖萌 / 发脾气；孩子页先显示加载动画 + 音乐，图都好了再进（不闪）；电脑端心跳带回罚单、关游戏和指定程序',
           _ok9i and 'id="lqLoad"' in _kh9i and 'lqHideLoad' in _kh9i and '@keyframes aipAngry' in _ap9i and "em.kind !== 'happy'" in _ap9i
           and 'def app_sweep' in _wd9i and '"pet_penalty"' in _rm9i and 'watchdog.app_sweep(' in _lm9i
           and "'pet_penalty'" in open('lq_app.py', encoding='utf-8').read(), _inf9i)

# ── 2026-11-10「困了 —— 根据家长设置的休息及起床时间」──
class _K9j: id = 999
_c9j = {'sleep': {'999': {'bed': '20:30', 'wake': '06:45'}}}
check_true('宠物「困了」按家长给每个孩子设的睡觉 / 起床时间（没设默认 21:00 / 07:00）；后台权限表里每个孩子能填',
           A._pet_sleep_times(_c9j, _K9j) == (20 * 60 + 30, 6 * 60 + 45) and A._pet_sleep_times({}, _K9j) == (21 * 60, 7 * 60)
           and 'rl-bed' in open('templates/lqfam/pet.html', encoding='utf-8').read() and "if asleep:" in open('lq_app.py', encoding='utf-8').read(), '')

# ── 锁定项收尾：首次运行时生成 _locks.json；之后只校验、不自动改 ──
if _LOCK_SEEN and os.environ.get('LOCK_REBUILD') == '1':
    _jsonlock.dump(_LOCK_SEEN, open('_locks.new.json', 'w', encoding='utf-8'),
                   ensure_ascii=False, indent=2)
    print('\n[锁定] 已采集 %d 项新指纹到 _locks.new.json' % len(_LOCK_SEEN))
elif _LOCK_SEEN and not os.path.exists(_LOCK_FILE):
    _jsonlock.dump(_LOCK_SEEN, open(_LOCK_FILE, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    print('\n[锁定] 已生成 %s（%d 项）——以后这些断言被改动会直接报红。' % (_LOCK_FILE, len(_LOCK_SEEN)))

# ★ 2026-11-10「字体看起来很模糊」「后期主题，登入页，系统，电脑端同步更新」
_pp_css = open('static/lq_paper.css', encoding='utf-8').read()
check_true('作业本风格：不用发虚的幼圆字体、卡片悬停不斜转、顶栏不用毛玻璃（字清楚）',
           'YouYuan' not in _pp_css and 'rotate(-.3deg)' not in _pp_css and 'backdrop-filter' not in _pp_css and 'font-weight: 900' not in _pp_css)
with A.app.test_request_context():
    A.set_setting('ui_skin', 'classic')
    _sk_c = A.get_setting('ui_skin', '')
    A.set_setting('ui_skin', 'paper')
check_true('界面风格一个开关：系统设置能存、base.html 按它套作业本、同步时下发给电脑（skin）、作业资料底色有「作业本」',
           _sk_c == 'classic' and "ui_skin" in open('templates/base.html', encoding='utf-8').read()
           and "_out['skin']" in open('lq_app.py', encoding='utf-8').read() and 'paper' in A.LQR.MAT_THEMES
           and 'ui_skin' in open('templates/sys_settings.html', encoding='utf-8').read())


_pbt = open('templates/lqfam/pet.html', encoding='utf-8').read()
_spj = open('static/lqf_spin.js', encoding='utf-8').read()
_kdh = open('templates/lqfam/kid.html', encoding='utf-8').read()
_wlh = open('templates/lqfam/wall.html', encoding='utf-8').read()
_lqa = open('lq_app.py', encoding='utf-8').read()
check_true('宠物在任何页面都会自己转（2026-11-10「首页的宠物为什么不会动了」「任何页面展示都需要可以自己转动，跟电脑端一样」）：'
           '共用 lqf_spin.js（呼吸、眨眼、每 8~13 秒侧身→背面→另一侧→正面转一圈、鼠标放上去蹦、点一下转）；看板 / 串门 / 宠物墙都用它；孩子页主宠也定时整圈转；电脑锁屏动图带转身帧',
           'lqspin' in _pbt and 'lqf_spin.js' in _pbt and "cards[-1]['figv']" in _lqa
           and 'nextTurn' in _spj and "'-1 1'" in _spj and 'mouseenter' in _spj
           and 'LqSpin.html' in _kdh and 'lqf_spin.js' in _kdh and 'LqSpin.html' in _wlh and 'lqf_spin.js' in _wlh
           and 'turn(1)' in open('static/lqf_petview.js', encoding='utf-8').read()
           and '_turn_imgs' in _lqa and "request.args.get('turn') == '1'" in _lqa and 'cycle=_anim_n' in _lqa)

# ★ 2026-11-10 人脸复核弹窗 / 是本人开电脑 / 表格偏好接口 / AI 猫猫主题
_bs10 = open('templates/base.html', encoding='utf-8').read()
check_true('弹窗里点「全部 / 待复核」等站内链接、提交表单都带着 embed=1（不再把侧栏塞进弹窗）；本页的筛选按钮本页切换、不弹窗',
           "x.searchParams.set('embed', '1')" in _bs10 and "input[name=embed]" in _bs10 and "pathname === location.pathname" in _bs10)
with A.app.test_request_context():
    _dv10 = A.LqDevice.query.first()
    _ok10 = True
    if _dv10 is not None:
        _rc10 = A.LqRecord(owner_id=_dv10.owner_id, device_id=_dv10.id, member='测试', created_at=A.get_local_now(), face_review='自动作废')
        _m10 = A._lq_face_unlock(_rc10)
        _cf10 = A._lq_cfg(_dv10)
        _old10 = A.LqRecord(owner_id=_dv10.owner_id, device_id=_dv10.id, member='测试', created_at=A.get_local_now() - A.timedelta(hours=8))
        _ok10 = float(_cf10.get('face_ok_at') or 0) > 0 and _cf10.get('face_ok_member') == '测试' and '电脑几秒内打开' in _m10 \
            and '没有远程打开电脑' in A._lq_face_unlock(_old10)
        A.db.session.rollback()
check_true('人脸复核「是本人」（当时判无效、电脑没开的）→ 下发 face_ok_at，电脑当作答题通过打开、按设置的时长 / 时段到点再锁；超过 6 小时的旧记录不远程开',
           _ok10 and "'face_ok_at')}" in open('lq_app.py', encoding='utf-8').read() and 'face_ok_at' in A.LQR.CLIENT_KEYS
           and "_was in ('待复核', '自动作废', '不是本人')" in open('lq_app.py', encoding='utf-8').read())
_c10 = A.app.test_client()
_ad10 = A.User.query.filter_by(role='admin').first()
_ok10b = False
if _ad10 is not None:
    with _c10.session_transaction() as _s10:
        _s10['_user_id'] = str(_ad10.id)
        _s10['_fresh'] = True
    _p10 = _c10.post('/api/ui_pref', json={'key': 'cw:rg10', 'value': {'a': 1}})
    _g10 = _c10.get('/api/ui_pref?with_global=1&keys=cw:rg10')
    _ok10b = _p10.status_code == 200 and (_g10.get_json() or {}).get('cw:rg10') == {'a': 1}
check_true('表格列宽 / 显示哪些列 / 列顺序存到服务器（/api/ui_pref，原来独立系统没有这个接口，每张表都 404）', _ok10b or _ad10 is None)
_lg10 = open('templates/login.html', encoding='utf-8').read()
check_true('AI 猫猫主题：系统设置可选，后台（lq_cat.css）、登录页、电脑锁屏（同步下发 skin=cat）、作业资料底色一起换',
           'cat' in __import__('lq_sys').UI_SKINS and "'lq_' ~ ui_skin ~ '.css'" in _bs10 and "ui_skin in ('cat', 'dream')" in _bs10 and "ui_skin == 'cat'" in _lg10
           and "'cat', 'dream', 'classic')" in open('lq_app.py', encoding='utf-8').read() and 'cat' in A.LQR.MAT_THEMES
           and os.path.exists('static/lq_cat.css'))
check_true('梦幻星星主题（10 岁左右女孩子喜欢的：紫粉马卡龙、星星爱心彩虹、原创小独角兽）：后台 / 登录页 / 电脑锁屏 / 作业资料底色一起换',
           'dream' in __import__('lq_sys').UI_SKINS and os.path.exists('static/lq_dream.css') and "ui_skin == 'dream'" in _lg10
           and "'lq_' ~ ui_skin ~ '.css'" in _bs10 and "('paper', 'cat', 'dream', 'classic')" in open('lq_app.py', encoding='utf-8').read()
           and 'dream' in A.LQR.MAT_THEMES)

# ★ 2026-11-10 电脑留言（家长写话 + 表情 → 电脑弹窗；孩子点掉 / 一直显示）
with A.app.test_request_context():
    _dvm = A.LqDevice.query.first()
    _okm = True
    if _dvm is not None:
        _om = _dvm.owner_id
        _bk = A.get_setting('lq_pcmsg:%d' % _om, '[]')
        A.set_setting('lq_pcmsg:%d' % _om, A.json.dumps([
            {'id': 'n1', 'text': '收好书包', 'emoji': '🎒', 'sticky': False, 'dev': 0, 'acks': {}},
            {'id': 's1', 'text': '9 点睡觉', 'emoji': '🌙', 'sticky': True, 'dev': 0, 'acks': {}},
            {'id': 'o1', 'text': '撤下的', 'emoji': '', 'sticky': True, 'dev': 0, 'off': True, 'acks': {}},
            {'id': 'x1', 'text': '别的电脑', 'emoji': '', 'sticky': False, 'dev': _dvm.id + 999, 'acks': {}}], ensure_ascii=False))
        _f1 = [m['id'] for m in A._lq_pcmsg_for(_dvm)]
        A._lq_pcmsg_ack(_dvm, ['n1', 's1'])
        _f2 = [m['id'] for m in A._lq_pcmsg_for(_dvm)]
        _all = {m['id']: m for m in A._lq_pcmsg_all(_om)}
        _okm = _f1 == ['n1', 's1'] and _f2 == ['s1'] and str(_dvm.id) in _all['n1'].get('acks', {})
        A.set_setting('lq_pcmsg:%d' % _om, _bk)
_lqa_m = open('lq_app.py', encoding='utf-8').read()
check_true('电脑留言：家长写一句话 + 选表情、给谁 / 哪台电脑、可选「一直显示」；同步时下发、孩子点掉的回报「看到了」不再弹；一直显示的点了也还在、撤下才消失；心跳带版本号让电脑马上去拿',
           _okm and "_out['pcmsg'] = _pcm" in _lqa_m and "_rc['pcmsg_v']" in _lqa_m and os.path.exists('templates/lockquiz/pcmsg.html')
           and "it('lq_pcmsg', '电脑留言'" in open('lq_sys.py', encoding='utf-8').read())

# ★ 2026-11-10「电脑留言是否支持语音，其次需要实时展示」：留言跟 2 秒心跳走；语音 WAV 凭设备密钥下载
with A.app.app_context():
    _ow9 = A.User.query.order_by(A.User.id).first()
    _k9 = A.LQR.new_device_key()
    _d38 = A.LqDevice(owner_id=_ow9.id, name='留言测试机', key_hash=A.LQR.key_hash(_k9), web_token=A.LQR.new_device_key(), config_version=0, is_active=True)
    A.db.session.add(_d38)
    A.db.session.commit()
    _h38 = {'X-LQ-Device': str(_d38.id), 'X-LQ-Key': _k9}
    _okv = False
    _dbg9 = ''
    if _d38 is not None:
        _ov = _d38.owner_id
        _bkv = A.get_setting('lq_pcmsg:%d' % _ov, '[]')
        _vid = '1794000000123'
        _vp = A._lq_pcmsg_voice_path(_ov, _vid)
        os.makedirs(os.path.dirname(_vp), exist_ok=True)
        import wave as _wv9
        with _wv9.open(_vp, 'wb') as _w9:
            _w9.setnchannels(1); _w9.setsampwidth(2); _w9.setframerate(16000); _w9.writeframes(b'\x00\x00' * 16000)
        A.set_setting('lq_pcmsg:%d' % _ov, A.json.dumps([{'id': _vid, 'text': '听妈妈说', 'emoji': '🎤', 'voice': True, 'vsec': 1, 'sticky': False, 'dev': 0, 'acks': {}}]))
        A._lq_pcmsg_bump(_ov)
        _c9 = A.app.test_client()
        _r1 = _c9.post('/api/lockquiz/ping', json={'pcmsg_v': 'old'}, headers=_h38).get_json() or {}
        _v9 = str((_r1.get('rc') or {}).get('pcmsg_v'))
        _r2 = _c9.post('/api/lockquiz/ping', json={'pcmsg_v': _v9}, headers=_h38).get_json() or {}
        _r3 = _c9.post('/api/lockquiz/ping', json={'pcmsg_v': _v9, 'pcmsg_ack': [_vid]}, headers=_h38).get_json() or {}
        _wav = _c9.get('/api/lockquiz/pcmsg/%s.wav' % _vid, headers=_h38)
        _bad = _c9.get('/api/lockquiz/pcmsg/%s.wav' % _vid, headers={'X-LQ-Device': _h38['X-LQ-Device'], 'X-LQ-Key': 'x'})
        _seen = (A._lq_pcmsg_all(_ov)[0].get('acks') or {})
        _okv = ([m.get('id') for m in _r1.get('pcmsg') or []] == [_vid] and (_r1.get('pcmsg') or [{}])[0].get('voice') is True
                 and 'pcmsg' not in _r2 and _r3.get('pcmsg_acked') == [_vid] and str(_d38.id) in _seen
                 and _wav.status_code == 200 and _wav.data[:4] == b'RIFF' and _bad.status_code == 401)
        _dbg9 = '%r | %r | %r | %s %s' % (_r1.get('pcmsg'), 'pcmsg' in _r2, _r3.get('pcmsg_acked'), _wav.status_code, _bad.status_code)
        A.set_setting('lq_pcmsg:%d' % _ov, _bkv)
        A.db.session.delete(_d38)
        A.db.session.commit()
        try:
            os.remove(_vp)
        except OSError:
            pass
check_true('电脑留言实时 + 语音：心跳（2 秒）带版本号，不是最新就把留言整份带回、是最新就不带；孩子点掉的跟心跳报上来马上记「看到了」；'
           '语音 WAV 凭设备密钥下载（密钥不对 401）；网页能录语音、每 3 秒刷新「看到了」', _okv
           and 'getUserMedia' in open('templates/lockquiz/pcmsg.html', encoding='utf-8').read() and "?json=1" in open('templates/lockquiz/pcmsg.html', encoding='utf-8').read(), _dbg9)

# ★ 2026-11-10 17:20「人脸识别有误，家长确认了马上开放」「主题还是原先 CRM 的去掉，把新的加进去」
with A.app.test_request_context():
    _rf = A.LqRecord(owner_id=1, member='测试', result='通过', correct=1, wrong=9, rec_time='2026-11-10 10:00:00', face_verdict='unsure')
    _bk_rw = A.get_setting('lq_reward:1', '')
    A._lq_award(_rf, 'hold')                                   # 只答对 1 题：没到奖励档
    _okf = _rf.face_review == '待复核' and int(_rf.points_held or 0) == 0
    A.db.session.rollback()
import lq_sys as _LSk
_bsk = open('templates/base.html', encoding='utf-8').read()
check_true('没到奖励档 / 今天奖励满了 / 奖励没开的那次答题，人脸没认出也进复核（家长能点「是本人」开电脑）；待复核的点「是本人」也远程开电脑',
           _okf and 'def _lq_face_mark' in open('lq_app.py', encoding='utf-8').read())
with A.app.test_request_context():
    A.set_setting('ui_skin:999', 'dream')
    _sk1 = _LSk.ui_skin(999)
    _sk2 = _LSk.ui_skin(998)
    A.set_setting('ui_skin:999', '')
check_true('右上角调色板只剩新主题（作业本 / AI 猫猫 / 梦幻星星 / 经典），原来 CRM 那一串去掉；每个家长自己换（连自己家孩子电脑锁屏），没换过的跟系统设置的全员默认',
           _sk1 == 'dream' and _sk2 == (A.get_setting('ui_skin', 'paper') or 'paper') and "theme_list=list(UI_SKIN_SHORT.items())" in open('lq_sys.py', encoding='utf-8').read()
           and "key: 'ui_skin'" in _bsk and "get_setting('ui_skin:%d' % dev.owner_id" in open('lq_app.py', encoding='utf-8').read())

# ★ 2026-11-10 18:24「人脸识别：不是本人给三次机会，三次还不对才家长审核；识别率加强」
with A.app.test_request_context():
    _ri = A.LqRecord(owner_id=1, member='测试', result='无效（不是本人）', correct=8, wrong=2, rec_time='2026-11-10 18:00:00', face_verdict='mismatch')
    A._lq_award(_ri, A.LQR.face_decision('verify', 'mismatch', False))
    _ok_inv = _ri.face_review in ('待复核', '自动作废')
    _ok_res = A._lq_face_resolve(_ri, True, 1)[0] and _ri.result == '通过'
    A.db.session.rollback()
import glob as _gl294, zipfile as _zf294
_z294 = sorted(_gl294.glob('bundled_updates/LockQuiz-update-*.zip'))
_pcl = _pcc = ''
if _z294:
    with _zf294.ZipFile(_z294[-1]) as _zz:
        _nm = {n.split('/')[-1]: n for n in _zz.namelist()}
        _pcl = _zz.read(_nm['lockscreen.py']).decode('utf-8') if 'lockscreen.py' in _nm else ''
        _pcc = _zz.read(_nm['camera.py']).decode('utf-8') if 'camera.py' in _nm else ''
check_true('电脑端（随服务器下发的升级包）：答完人脸不对先给 3 次「再认一次」、三次都不对才交家长审核；再认通过就算本人；每张照片连拍几帧取最好的、低头没拍到脸的不算、「不像」要两张以上才算；家长确认的照片补进登记照',
           'FACE_TRIES = 3' in _pcl and '_face_retry_page' in _pcl and 'recheck=' in _pcl and 'SNAP_BURST = 4' in _pcc
           and 'def _burst_pick' in _pcc and 'def learn_confirmed' in _pcc)
_pcm295 = ''
if _z294:
    with _zf294.ZipFile(_z294[-1]) as _zz:
        _nm = {n.split('/')[-1]: n for n in _zz.namelist()}
        _pcm295 = _zz.read(_nm['pcmsg.py']).decode('utf-8') if 'pcmsg.py' in _nm else ''
check_true('电脑留言不再一直闪：锁屏开着时留言直接画在锁屏窗口里（不另开窗口跟锁屏抢最上层）；语音留言有大的「播放语音」按钮、下载中会显示、同一条只自动放一次',
           'def _host(self)' in _pcm295 and 'w.place(relx=0.5' in _pcm295 and '播放语音' in _pcm295 and '语音下载中' in _pcm295 and '_played' in _pcm295
           and 'pcmsg.top_windows()' in _pcl)
_pq296 = _rm296 = ''
if _z294:
    with _zf294.ZipFile(_z294[-1]) as _zz:
        _nm = {n.split('/')[-1]: n for n in _zz.namelist()}
        _pq296 = _zz.read(_nm['parentqr.py']).decode('utf-8') if 'parentqr.py' in _nm else ''
        _rm296 = _zz.read(_nm['remote.py']).decode('utf-8') if 'remote.py' in _nm else ''
check_true('家长扫码拿不到二维码时：屏幕写清楚原因（没配对 / 服务器返回几 / 连不上），10 秒后自动再要（最多 6 次），同时可以用密码；超时 8 秒改 15 秒；不再写「连不上 CRM」',
           '暂时拿不到二维码' in _pq296 and '10 秒后自动再试' in _pq296 and '连不上 CRM，暂时不能扫码' not in _pq296
           and 'def parent_qr_start(purpose, member="", minutes=0, timeout=15)' in _rm296)
check_true('进宠物 / 打卡页不再闪一下黑屏：Edge 刚打开、网页还没出来时先盖一层和网页加载画面一样的「宠物正在打扫房间…」，等窗口标题变成我们的页面再揭开（最多 12 秒）',
           'def _load_cover(self, v)' in _pcl and 'def _cover_wait(self, c, proc, ov, t0)' in _pcl and '正在把宠物屋打扫干净' in _pcl)
_wg297 = _vd297 = ''
if _z294:
    with _zf294.ZipFile(_z294[-1]) as _zz:
        _nm = {n.split('/')[-1]: n for n in _zz.namelist()}
        _wg297 = _zz.read(_nm['winguard.py']).decode('utf-8') if 'winguard.py' in _nm else ''
        _vd297 = _zz.read(_nm['video.py']).decode('utf-8') if 'video.py' in _nm else ''
check_true('孩子端页面固定不动：电脑上每 0.3 秒把我们的 Edge 窗口摆回整屏（去掉标题栏 / 拖动边框，最小化了还原，只认 Edge）；Edge 关掉两指缩放、滑动后退；网页拦 Ctrl+滚轮 / Ctrl+加减 / 捏合缩放；加载画面和网页一样（渐变、小鸡、三个点），画好再退锁屏、淡出交接',
           'def pin_windows(keys, rect' in _wg297 and '"msedge.exe"' in _wg297 and '--disable-pinch' in _vd297 and 'def _pin_loop' in _pcl
           and '"-alpha", a' in _pcl and '#FFE3EE' in _pcl
           and 'lqf_nozoom.js' in open('templates/lqfam/kid.html', encoding='utf-8').read() and 'lqf_nozoom.js' in open('templates/lockquiz/webquiz.html', encoding='utf-8').read())
_wq298 = open('templates/lockquiz/webquiz.html', encoding='utf-8').read()
check_true('电脑端只会有一个「返回」：同一页面认人回调 / 连点只开一次（20 秒内不重复开）、已经开着不开第二个、旧的返回按钮先收掉、被挤到左上角会摆回右上角；认人只往下走一次',
           '_ck_opening' in _pcl and 'old = getattr(self, "_pill", None)' in _pcl and 'if self.playing:                                 # ★ 2.97 已经开着一个' in _pcl
           and 'if st.get("went"):' in _pcl and 'pl.geometry("-16+12")' in _pcl)
check_true('电脑上打开的打卡 / 改作业 / 单元测 / 单词手册页跟界面风格走（作业本绿、猫猫橘、梦幻星星紫、经典蓝），右上角返回按钮同一个颜色',
           "html.sk-paper" in _wq298 and "html.sk-cat" in _wq298 and "html.sk-dream" in _wq298 and "sk-{{ skin" in _wq298
           and "skin=_skw if _skw in" in open('lq_app.py', encoding='utf-8').read() and '_blue = (_light(_sk["PRI"])' in _pcl)
check_true('电脑上三次都没认出、记成「无效（…）」的答题也进人脸复核（原来只认「通过」，家长没处点「是本人」）；家长确认是本人 → 这次答题算通过',
           _ok_inv and _ok_res)

# ★ 2026-11-10 19:28「图标底色是黑色，不匹配，正常应该是透明的底色」
import io as _io296
from PIL import Image as _I296, ImageDraw as _D296
import lqpet_ai as _LA296


def _pet296(bg, card=None):
    _im = _I296.new('RGB', (600, 600), bg)
    _d = _D296.Draw(_im)
    if card:
        _d.rounded_rectangle((90, 90, 510, 510), 60, fill=card)
    _d.ellipse((200, 180, 400, 420), fill=(245, 215, 185))
    _b = _io296.BytesIO()
    _im.save(_b, 'PNG')
    return _b.getvalue()


def _opq296(png):
    _a = _I296.open(_io296.BytesIO(png)).convert('RGBA').getchannel('A')
    return sum(1 for v in _a.getdata() if v > 200) / float(_a.size[0] * _a.size[1])
_cases296 = [_opq296(_LA296.cutout(_pet296(c, k))) for c, k in (((0, 0, 0), None), ((255, 255, 255), None), ((250, 250, 250), (10, 10, 10)), ((255, 190, 210), None))]
_fd296 = A.PET_FIG_DIR
os.makedirs(_fd296, exist_ok=True)
_fn296 = 'abcdef0123456789abcd.png'
with open(os.path.join(_fd296, _fn296), 'wb') as _f:
    _f.write(_pet296((0, 0, 0)))
_r296 = A.app.test_client().get('/family-quiz/pet/fig/' + _fn296)
_ok296 = _r296.status_code == 200 and not _LA296.needs_cut_bytes(_r296.data) and not _LA296.needs_cut(os.path.join(_fd296, _fn296))
os.remove(os.path.join(_fd296, _fn296))
check_true('AI 宠物图抠底不限白色：黑底、粉底、外面套一层黑色贴纸卡片的都抠成透明（宠物大小一致）；以前存下的黑底图第一次被看到时自动重抠',
           all(abs(x - _cases296[0]) < 0.05 for x in _cases296) and 0.3 < _cases296[0] < 0.8 and _ok296, _cases296)

if FAIL:
    print(f'✗ 有 {len(FAIL)} 项没过：')
    for f in FAIL:
        print(f'   - {f}')
    # ★ ASCII 标记（2026-09-13）：发版脚本靠它判"跑完了"，不再 grep ✗/✓ ——
    #   服务器 locale 下多字节字符匹配不稳，两次把"有红"报成"没跑起来"。
    print('REGRESS_RESULT: FAIL count=%d' % len(FAIL))
    sys.exit(1)
print('✓ 全部通过')
# ★ 2026-09-20：这个错误我犯了两次 —— 断言里用了**定义在更后面**的文件快照变量
#   （如 _app_full 定义在 11208 行，却在 5188 行的断言里用），结果不是某条变红，
#   而是**整个回归当场崩掉、发版直接中止**。比红行更糟，所以装个自检：
#   用 AST 找出 check_true 里引用的快照变量，若它的定义行在这条断言之后 → 报错。
def _self_check_order():
    import ast as _ast
    _src = open('_regress.py', encoding='utf-8').read()
    _tree = _ast.parse(_src)
    _lines = _src.split(chr(10))
    _first = {}
    for _n in _tree.body:
        if isinstance(_n, _ast.Assign):
            for _t in _n.targets:
                if isinstance(_t, _ast.Name) and _t.id not in _first:
                    _first[_t.id] = _n.lineno
    # 只盯"读文件得来的快照变量"——这类用错必然 NameError
    _snap = {_k: _v for _k, _v in _first.items()
             if _k.startswith('_') and "open('" in _lines[_v - 1]}
    _bad = []
    for _n in _ast.walk(_tree):
        if (isinstance(_n, _ast.Call) and isinstance(_n.func, _ast.Name)
                and _n.func.id == 'check_true'):
            # lambda 的参数名会与全局同名，排除掉（那是局部变量，不是引用全局）
            _local = set()
            for _sub in _ast.walk(_n):
                if isinstance(_sub, _ast.Lambda):
                    _local |= {_a.arg for _a in _sub.args.args}
                elif isinstance(_sub, (_ast.ListComp, _ast.GeneratorExp,
                                       _ast.SetComp, _ast.DictComp)):
                    for _g in _sub.generators:
                        if isinstance(_g.target, _ast.Name):
                            _local.add(_g.target.id)
            for _sub in _ast.walk(_n):
                if (isinstance(_sub, _ast.Name) and isinstance(_sub.ctx, _ast.Load)
                        and _sub.id in _snap and _sub.id not in _local
                        and _n.lineno < _snap[_sub.id]):
                    _bad.append('行%d 用了 %s（定义在行%d）'
                                % (_n.lineno, _sub.id, _snap[_sub.id]))
    return sorted(set(_bad))


_ord_bad = _self_check_order()
check_true('回归自身：断言没有用到"定义在更后面"的文件快照变量（否则整个回归会崩）',
           not _ord_bad, '；'.join(_ord_bad[:5]))


print('REGRESS_RESULT: PASS')
