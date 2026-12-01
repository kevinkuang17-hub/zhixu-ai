"""家庭答题（独立系统）· CRM 界面标准件复用（照搬股票 / 货代系统的做法）（★ 用户要求「排版、查询全部按 CRM 标准化执行」）。

不另写一套，直接用 CRM 的那一份 —— 两边永远一致，CRM 改了标准件，货代系统下次发版自动跟上：
  · 页面工具条 + 按表头生成的「查询」弹窗 + 冻结列 + 拖动换列 + 每人列宽 + 列显示 + 排序 + 主题切换：
    取 CRM templates/base.html 里那一整段脚本（从「主题切换」到「自动补全」，纯 JS，不含模板语法）原样下发（/std/page.js）；
  · 冻结列 / 工具条预隐藏样式：取 base.html 头部那段 <style>（/std/head.css）；
  · 主题：取 app.py 里 UI_THEMES 和生成主题变量的两个函数（_ui_css_vars / _ui_css_extra，按 AST 抽出来执行，
    只把「读系统设置」的几个函数换成本系统自己的设置），主题清单、配色、层次版渐变和 CRM 完全一样；
  · 静态文件（bootstrap / 图标 / style.css / ot_dialogs.js / ui_std.js / echarts / 世界地图 …）直接用 CRM 的 static/。
家庭答题单独部署：打包时把 CRM 的 base.html 放进 crm_std/、主题那几段抽成 crm_std/crm_theme.py、需要的静态文件放进 static/；
在 CRM 项目里开发时直接读 CRM 根目录的那几份。
"""
import ast
import builtins
import json
import os
import re
import threading

_HERE = os.path.dirname(os.path.abspath(__file__))
_PARENT = os.path.dirname(_HERE)
CRM_DIR = _PARENT if os.path.isfile(os.path.join(_PARENT, 'app.py')) and os.path.isdir(os.path.join(_PARENT, 'templates')) else os.path.join(_HERE, 'crm_std')


def static_dirs():
    """静态文件按顺序找：本系统 static/ → CRM 项目的 static/（开发时）。"""
    out = [os.path.join(_HERE, 'static')]
    if os.path.isdir(os.path.join(CRM_DIR, 'static')):
        out.append(os.path.join(CRM_DIR, 'static'))
    return out



_BASE_HTML = os.path.join(CRM_DIR, 'templates', 'base.html') if os.path.isfile(os.path.join(CRM_DIR, 'templates', 'base.html')) else os.path.join(CRM_DIR, 'base.html')
_APP_PY = os.path.join(CRM_DIR, 'app.py')
if not os.path.isfile(_APP_PY):                 # ★ 2026-10-23 单独部署包里没有 CRM 的 app.py：打包时只抽出主题那几段放在 crm_theme.py（同样的切块读法）
    _APP_PY = os.path.join(CRM_DIR, 'crm_theme.py')
_cache = {}
_lock = threading.Lock()


def _mtime(p):
    try:
        return os.path.getmtime(p)
    except OSError:
        return 0


def _cached(key, path, fn):
    with _lock:
        m = _mtime(path)
        hit = _cache.get(key)
        if hit and hit[0] == m:
            return hit[1]
        try:
            val = fn()
        except Exception as e:                                 # noqa: BLE001
            val = None
            C_log('[标准件] %s 取不到：%s' % (key, e))
        _cache[key] = (m, val)
        return val


def C_log(msg):
    import logging
    logging.getLogger('lq').warning(msg)


def page_js():
    """CRM base.html 里「主题切换 … 页面工具条 / 查询弹窗 … 自动补全」那一整段 <script>（纯 JS）。"""
    def _get():
        src = open(_BASE_HTML, encoding='utf-8').read()
        i = src.index('function initPageToolbar()')
        a = src.rfind('<script>', 0, i)
        b = src.index('</script>', i)
        js = src[a + len('<script>'):b]
        if '{{' in js or '{%' in js:
            raise ValueError('这段脚本里出现了模板语法，不能原样复用')
        return js
    return _cached('page_js', _BASE_HTML, _get) or 'window.initTableFeatures=function(){};'


def head_css():
    """CRM base.html 头部那段 <style>（工具条预隐藏、冻结列小锁）。"""
    def _get():
        src = open(_BASE_HTML, encoding='utf-8').read()
        i = src.index('cfz-lock')
        a = src.rfind('<style>', 0, i)
        b = src.index('</style>', i)
        css = src[a + len('<style>'):b]
        return re.sub(r'\{#.*?#\}', '', css, flags=re.S)
    return _cached('head_css', _BASE_HTML, _get) or ''


# ═══════ 主题：从 CRM app.py 抽 UI_THEMES + _ui_css_vars / _ui_css_extra ═══════
_OVERRIDE = {'_ui_appearance_for', '_ui_prefix', '_ui_theme_current', '_enabled_themes', 'get_setting', 'current_user'}


_TOP = re.compile(r'^(?:def|class)\s+([A-Za-z_]\w*)|^([A-Za-z_]\w*)\s*(?::[^=]*)?=(?!=)')


def _top_chunks(src):
    """按行切出模块顶层的定义块 {名字: (起始行号, 源码)}。★ 不对整个 app.py 做 ast.parse —— 11 万行一次解析要吃 1G 多内存，
    回归里和 CRM 主进程叠在一起会被 OOM 杀掉；这里只认顶层起始行，用到哪块再单独解析哪块。"""
    lines = src.split('\n')
    starts = []
    for i, ln in enumerate(lines):
        if not ln or ln[0] in ' \t#)]}\'"@':
            continue
        m = _TOP.match(ln)
        starts.append((i, (m.group(1) or m.group(2)) if m else None))
    out = {}
    for k, (i, name) in enumerate(starts):
        if not name or name in out:
            continue
        end = starts[k + 1][0] if k + 1 < len(starts) else len(lines)
        # 装饰器写在上一行的函数：起点往回包含装饰器
        b = i
        while b > 0 and lines[b - 1].startswith('@'):
            b -= 1
        out[name] = (b, '\n'.join(lines[b:end]))
    return out


def _crm_namespace():
    src = open(_APP_PY, encoding='utf-8').read()
    chunks = _top_chunks(src)
    del src
    want = ['UI_THEMES', 'UI_APPEARANCE_DEFAULT', '_ui_css_vars', '_ui_css_extra']
    picked, seen = {}, set()

    def need(name):
        if name in seen or name in _OVERRIDE or name not in chunks or hasattr(builtins, name):
            return
        seen.add(name)
        ln, code = chunks[name]
        try:
            tree = ast.parse(code)
        except SyntaxError:
            return
        picked[name] = (ln, code)
        for sub in ast.walk(tree):
            if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Load):
                need(sub.id)
    for w in want:
        need(w)
    ns = {'json': json, 're': re, 'os': os}
    for _name, (ln, code) in sorted(picked.items(), key=lambda kv: kv[1][0]):    # 按原文件顺序执行（常量先于用它的函数）
        exec(compile('\n' * ln + code, _APP_PY, 'exec'), ns)                      # noqa: S102  只执行 CRM 自己的常量 / 纯函数定义
    return ns


def _ns():
    return _cached('crm_ns', _APP_PY, _crm_namespace) or {}


def themes():
    """[(主题键, 名称)]，顺序同 CRM。"""
    t = _ns().get('UI_THEMES') or {'default': {'label': '经典 · 清新绿'}}
    return [(k, v.get('label', k)) for k, v in t.items()]


def theme_css(theme_key):
    """(:root 变量串, 额外 CSS) —— 和 CRM 页面上注入的完全一样（按 CRM 默认外观：字号 14、自适应全宽、标准密度）。"""
    ns = _ns()
    if not ns.get('_ui_css_vars'):
        return '', ''
    t = ns.get('UI_THEMES') or {}
    key = theme_key if theme_key in t else 'default'
    appearance = dict(ns.get('UI_APPEARANCE_DEFAULT') or {})
    appearance['ui_theme'] = key
    ns['_ui_appearance_for'] = lambda _p=None: dict(appearance)
    ns['_ui_prefix'] = lambda _p=None: ''
    ns['_ui_theme_current'] = lambda _a=None: key
    ns['_enabled_themes'] = lambda: list(t.keys())
    ns['get_setting'] = lambda k, d='': d
    try:
        return ns['_ui_css_vars'](), ns['_ui_css_extra']()
    except Exception as e:                                     # noqa: BLE001
        C_log('[标准件] 主题变量生成失败：%s' % e)
        return '', ''
