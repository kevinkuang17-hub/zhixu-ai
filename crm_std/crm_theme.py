"""从 CRM app.py 抽出的主题定义（打包时自动生成，不要手改）。"""
def _theme(primary, primary_dark, primary_soft, primary_muted, bg, surface, sidebar_bg,
           border, ink, ink_soft, ink_muted, sidebar_text, sidebar_active_bg,
           shadow=None, radius=None, extra=None):
    """把一套配色摊平成 CSS 变量，省得每个主题手抄一遍键名。"""
    _v = {
        '--primary': primary, '--primary-dark': primary_dark,
        '--primary-soft': primary_soft, '--primary-muted': primary_muted,
        '--bg': bg, '--surface': surface, '--sidebar-bg': sidebar_bg,
        '--border': border, '--border-strong': border,
        '--ink': ink, '--ink-soft': ink_soft, '--ink-muted': ink_muted,
        '--sidebar-text': sidebar_text, '--sidebar-muted': ink_muted,
        '--sidebar-section': ink_muted, '--sidebar-active-bg': sidebar_active_bg,
        '--sidebar-active-text': primary, '--sidebar-hover-bg': 'rgba(125,125,135,.10)',
        '--card-border': border, '--row-hover': 'rgba(125,125,135,.08)',
    }
    if shadow:
        _v['--card-shadow'] = shadow
        _v['--shadow'] = shadow
        _v['--shadow-xs'] = shadow
    if radius:
        _v['--radius-lg'] = radius
    if extra:
        _v.update(extra)
    return _v


# ★ 2026-09-21 现场：参考别家 CRM"层次分明、颜色鲜明"，原有主题都只是换颜色、版式一样，显得单调。
#   「层次版」三套（科技蓝 / 清新绿 / 商务紫）除了配色，还带一组渐变色（grad），
#   当前主题 layered=True 时 _ui_css_extra() 额外注入 LAYERED_THEME_CSS：
#   渐变顶栏、侧栏选中项渐变胶囊、统计卡渐变底白字、更柔和的卡片阴影与圆角。

_LAYER_SHADOW = '0 1px 2px rgba(16,24,40,.04),0 4px 14px rgba(16,24,40,.06)'

UI_THEMES = {
    'default': {'label': '经典 · 清新绿', 'vars': {}, 'dark': {}},   # 2026-09-21：原名「默认 · …」易误会成管理员设的默认
    'layered_blue': {'label': '层次 · 科技蓝', 'layered': True, 'dark': {'--primary': '#60a5fa'},
                     'grad': {'--g1': '#2563eb', '--g2': '#38bdf8',
                              '--k1a': '#4f8ef7', '--k1b': '#7cc4fa', '--k2a': '#2bb3c0', '--k2b': '#7ad7d0',
                              '--k3a': '#5b8def', '--k3b': '#9cc3ff', '--k4a': '#7c83f2', '--k4b': '#b1b6ff'},
                     'vars': _theme('#2563eb', '#1d4ed8', '#eaf2ff', '#bfdbfe',
                                    '#f3f5f9', '#ffffff', '#ffffff', '#e6eaf1',
                                    '#1f2937', '#5b6475', '#8a93a5', '#334155', 'rgba(37,99,235,.10)',
                                    shadow=_LAYER_SHADOW, radius='14px')},
    'layered_green': {'label': '层次 · 清新绿', 'layered': True, 'dark': {'--primary': '#34d399'},
                      'grad': {'--g1': '#059669', '--g2': '#34d399',
                               '--k1a': '#10b981', '--k1b': '#6ee7b7', '--k2a': '#0ea5a4', '--k2b': '#67e0d6',
                               '--k3a': '#22a06b', '--k3b': '#8fe3b7', '--k4a': '#3b82f6', '--k4b': '#93c5fd'},
                      'vars': _theme('#059669', '#047857', '#e7f8f0', '#a7f3d0',
                                     '#f2f6f4', '#ffffff', '#ffffff', '#e2ebe6',
                                     '#1f2937', '#56645c', '#8a978f', '#2f4a3d', 'rgba(5,150,105,.10)',
                                     shadow=_LAYER_SHADOW, radius='14px')},
    'layered_purple': {'label': '层次 · 商务紫', 'layered': True, 'dark': {'--primary': '#a78bfa'},
                       'grad': {'--g1': '#6d28d9', '--g2': '#a78bfa',
                                '--k1a': '#7c3aed', '--k1b': '#c4b5fd', '--k2a': '#db2777', '--k2b': '#f9a8d4',
                                '--k3a': '#4f46e5', '--k3b': '#a5b4fc', '--k4a': '#0891b2', '--k4b': '#67e8f9'},
                       'vars': _theme('#6d28d9', '#5b21b6', '#f1ebff', '#ddd6fe',
                                      '#f5f3fa', '#ffffff', '#ffffff', '#e8e3f3',
                                      '#1f2937', '#5d5870', '#928ca6', '#3b3452', 'rgba(109,40,217,.10)',
                                      shadow=_LAYER_SHADOW, radius='14px')},
    'business': {'label': '商务 · 沉稳蓝', 'dark': {'--primary': '#60a5fa'}, 'vars': _theme(
        '#2563eb', '#1d4ed8', '#eff6ff', '#bfdbfe',
        '#f4f6fb', '#ffffff', '#eef2f9', '#e2e8f0',
        '#0f172a', '#475569', '#94a3b8', '#334155', 'rgba(37,99,235,.12)',
        radius='10px')},
    'graphite': {'label': '专业 · 石墨灰（信息密度高）', 'dark': {'--primary': '#94a3b8'}, 'vars': _theme(
        '#334155', '#1e293b', '#f1f5f9', '#cbd5e1',
        '#f6f7f9', '#ffffff', '#edf0f4', '#dfe3e8',
        '#111827', '#4b5563', '#9ca3af', '#374151', 'rgba(51,65,85,.12)',
        shadow='0 1px 2px rgba(16,24,40,.05)', radius='6px')},
    'warm': {'label': '温暖 · 琥珀橙', 'dark': {'--primary': '#fbbf24'}, 'vars': _theme(
        '#d97706', '#b45309', '#fffbeb', '#fde68a',
        '#faf7f2', '#fffdfa', '#f6f0e6', '#ecdfcc',
        '#292524', '#6b5b4b', '#a8998a', '#57493c', 'rgba(217,119,6,.14)',
        radius='12px')},
    'teal': {'label': '清爽 · 青碧', 'dark': {'--primary': '#2dd4bf'}, 'vars': _theme(
        '#0d9488', '#0f766e', '#f0fdfa', '#99f6e4',
        '#f1f7f7', '#ffffff', '#e7f3f2', '#d7e8e6',
        '#0f2c2a', '#41615e', '#8aa8a5', '#28504c', 'rgba(13,148,136,.13)')},
    'contrast': {'label': '高对比 · 无障碍（强边框、无阴影）', 'dark': {'--primary': '#8ab4f8'}, 'vars': _theme(
        '#0b5fff', '#0846c4', '#e8f0ff', '#9dc0ff',
        '#ffffff', '#ffffff', '#f2f4f8', '#9aa0a6',
        '#000000', '#3a3a3a', '#5f6368', '#202124', 'rgba(11,95,255,.16)',
        shadow='none', radius='4px')},
    # ── 深色系（2026-09-01 新增）：给"科技感"一个正经去处，而不是把全站改成霓虹。
    #    深灰蓝底而非纯黑：纯黑与白字对比过强，盯久了眼睛疼；面板分层做纵深。
    'tech': {'label': '科技 · 深色控制台（电蓝）', 'dark': {}, 'vars': _theme(
        '#3b82f6', '#60a5fa', 'rgba(59,130,246,.14)', 'rgba(59,130,246,.35)',
        '#0f1420', '#161c2b', '#0b0f18', '#232b3d',
        '#e6ebf5', '#9aa6bd', '#6b7793', '#c3ccdf', 'rgba(59,130,246,.18)',
        shadow='0 1px 2px rgba(0,0,0,.5)', radius='10px',
        extra={'--amber-soft': 'rgba(245,158,11,.14)', '--red-soft': 'rgba(239,68,68,.14)',
               '--blue-soft': 'rgba(59,130,246,.14)', '--primary-dark': '#93c5fd'})},
    'midnight': {'label': '科技 · 午夜青（数据大屏）', 'dark': {}, 'vars': _theme(
        '#22d3ee', '#67e8f9', 'rgba(34,211,238,.14)', 'rgba(34,211,238,.35)',
        '#0b1220', '#111a2b', '#080e19', '#1e2a3d',
        '#e2f2f7', '#93aab8', '#647a8a', '#bcd4de', 'rgba(34,211,238,.18)',
        shadow='0 1px 2px rgba(0,0,0,.55)', radius='8px',
        extra={'--amber-soft': 'rgba(245,158,11,.14)', '--red-soft': 'rgba(239,68,68,.14)',
               '--blue-soft': 'rgba(34,211,238,.14)', '--primary-dark': '#a5f3fc'})},
    'violet': {'label': '科技 · 暗紫（AI 风）', 'dark': {}, 'vars': _theme(
        '#8b5cf6', '#a78bfa', 'rgba(139,92,246,.14)', 'rgba(139,92,246,.35)',
        '#12101c', '#1a1727', '#0d0b14', '#2a2440',
        '#eae7f5', '#a49dbd', '#7a7295', '#cfc9e4', 'rgba(139,92,246,.20)',
        shadow='0 1px 2px rgba(0,0,0,.5)', radius='12px',
        extra={'--amber-soft': 'rgba(245,158,11,.14)', '--red-soft': 'rgba(239,68,68,.16)',
               '--blue-soft': 'rgba(139,92,246,.14)', '--primary-dark': '#c4b5fd'})},
    # ── 浅底 + 深侧边栏（2026-09-01 v131）：现代 SaaS 最常见的"既亮又高级"做法。
    #    内容区保持浅色（长时间看表格不累），侧边栏深色形成纵深，强调色饱和度高一档，
    #    于是"有科技感但不是一片黑"。这三套是给"觉得深色太暗"的人准备的。
    'aurora': {'label': '极光 · 浅底靛蓝（深色侧栏）', 'dark': {'--primary': '#818cf8'}, 'vars': _theme(
        '#4f46e5', '#4338ca', '#eef2ff', '#c7d2fe',
        '#f7f8fc', '#ffffff', '#1e1b4b', '#e6e8f2',
        '#111827', '#4b5563', '#9ca3af', '#c7d2fe', 'rgba(99,102,241,.22)',
        radius='12px',
        extra={'--sidebar-hover-bg': 'rgba(255,255,255,.08)', '--sidebar-active-text': '#ffffff',
               '--sidebar-muted': '#8b90c4', '--sidebar-section': '#8b90c4'})},
    'ocean': {'label': '海洋 · 浅底青蓝（深色侧栏）', 'dark': {'--primary': '#38bdf8'}, 'vars': _theme(
        '#0284c7', '#0369a1', '#f0f9ff', '#bae6fd',
        '#f5f9fb', '#ffffff', '#0c2233', '#e0eaf0',
        '#0f172a', '#475569', '#94a3b8', '#bae6fd', 'rgba(2,132,199,.24)',
        radius='10px',
        extra={'--sidebar-hover-bg': 'rgba(255,255,255,.08)', '--sidebar-active-text': '#ffffff',
               '--sidebar-muted': '#7d9db0', '--sidebar-section': '#7d9db0'})},
    'sunset': {'label': '暮光 · 浅底珊瑚（深色侧栏）', 'dark': {'--primary': '#fb7185'}, 'vars': _theme(
        '#e11d48', '#be123c', '#fff1f2', '#fecdd3',
        '#fbf7f7', '#ffffff', '#2b1220', '#f0e4e6',
        '#1c1917', '#57534e', '#a8a29e', '#fecdd3', 'rgba(225,29,72,.22)',
        radius='12px',
        extra={'--sidebar-hover-bg': 'rgba(255,255,255,.08)', '--sidebar-active-text': '#ffffff',
               '--sidebar-muted': '#a98a94', '--sidebar-section': '#a98a94'})},
    # ── AI CRM 双模（2026-09-01 v134）：日间冷灰 #F8F9FA / 暗黑深邃蓝黑 #0B0F19。
    #    主色沉稳（藏蓝），AI 相关组件另用高亮呼吸色（极光紫/电光蓝/青绿）——
    #    见 CSS 里的 .ai-accent / .ai-card：一眼分辨"这块是智能给的"。
    'aicrm': {'label': 'AI CRM · 日间（冷灰 + 藏蓝）', 'dark': {}, 'vars': _theme(
        '#1e3a8a', '#1e40af', '#eef2ff', '#c7d2fe',
        '#f8f9fa', '#ffffff', '#f2f4f7', '#e5e8ee',
        '#0b1220', '#4a5568', '#8a94a6', '#334155', 'rgba(30,58,138,.10)',
        shadow='0 1px 2px rgba(11,18,32,.05), 0 1px 3px rgba(11,18,32,.04)', radius='14px',
        extra={'--ai-accent': '#7c3aed', '--ai-accent-2': '#2563eb', '--ai-accent-3': '#06b6d4',
               '--glass-bg': 'rgba(255,255,255,.72)', '--glass-border': 'rgba(255,255,255,.55)'})},
    'aicrm_dark': {'label': 'AI CRM · 暗黑（深邃蓝黑 + 极光紫）', 'dark': {}, 'vars': _theme(
        '#818cf8', '#a5b4fc', 'rgba(129,140,248,.14)', 'rgba(129,140,248,.35)',
        '#0b0f19', '#131926', '#080b13', '#1e2536',
        '#e8ecf6', '#9aa3b8', '#6b7488', '#c7cde0', 'rgba(129,140,248,.18)',
        shadow='0 1px 2px rgba(0,0,0,.55)', radius='14px',
        extra={'--ai-accent': '#a78bfa', '--ai-accent-2': '#60a5fa', '--ai-accent-3': '#22d3ee',
               '--glass-bg': 'rgba(19,25,38,.62)', '--glass-border': 'rgba(255,255,255,.10)',
               '--amber-soft': 'rgba(245,158,11,.14)', '--red-soft': 'rgba(239,68,68,.15)',
               '--blue-soft': 'rgba(96,165,250,.14)'})},
    # ── 大屏风（2026-10-12「其余模块是否也可以参考这样的样式布局…看起来就很高大上，我们可以按照主题来选择匹配」）：
    #    配色和排版照路由器总览大屏 —— 深空蓝底 / 晨光白底、面板分层、细边框、大圆角；
    #    统计卡改成大屏的「小标签 + 图标一行、大数字」，卡片标题加大、表头淡化。wall=True 时注入 WALL_THEME_CSS。
    'wall_dark': {'label': '大屏 · 深空蓝（数据大屏排版）', 'wall': True, 'dark': {}, 'vars': _theme(
        '#38bdf8', '#7dd3fc', 'rgba(56,189,248,.14)', 'rgba(56,189,248,.35)',
        '#0b1220', '#111a2e', '#0a1020', '#1f2a40',
        '#e2e8f0', '#a3b1c6', '#7c8aa3', '#c3cfe0', 'rgba(56,189,248,.16)',
        shadow='inset 0 1px 0 rgba(255,255,255,.03)', radius='14px',
        extra={'--amber-soft': 'rgba(245,158,11,.14)', '--red-soft': 'rgba(239,68,68,.15)', '--blue-soft': 'rgba(56,189,248,.14)',
               '--row-hover': 'rgba(56,189,248,.06)', '--sidebar-hover-bg': 'rgba(255,255,255,.05)'})},
    'wall_light': {'label': '大屏 · 晨光白（数据大屏排版，深色侧栏）', 'wall': True, 'dark': {'--primary': '#38bdf8'}, 'vars': _theme(
        '#0284c7', '#0369a1', '#e0f2fe', '#bae6fd',
        '#f3f5fa', '#ffffff', '#0b1220', '#e3e8f0',
        '#0f172a', '#475569', '#64748b', '#c3cfe0', 'rgba(56,189,248,.18)',
        shadow='0 1px 2px rgba(15,23,42,.05),0 4px 14px rgba(15,23,42,.04)', radius='14px',
        extra={'--sidebar-hover-bg': 'rgba(255,255,255,.06)', '--sidebar-active-text': '#ffffff',
               '--sidebar-muted': '#7c8aa3', '--sidebar-section': '#7c8aa3', '--row-hover': 'rgba(2,132,199,.05)'})},
}

DARK_THEMES = ('tech', 'midnight', 'violet', 'aicrm_dark', 'wall_dark')   # 纯深色系：表单/下拉等需要额外压色

DARK_SIDEBAR_THEMES = ('aurora', 'ocean', 'sunset', 'wall_light')   # 浅底但侧边栏是深的：只压侧边栏



UI_APPEARANCE_DEFAULT = {'ui_font': '14px', 'ui_width': 'none', 'ui_density': 'normal', 'ui_sidebar': '220px',
                         'ui_th_align': 'left', 'ui_td_align': 'left', 'ui_theme': 'default',
                         'ui_card_h': 'auto'}



def _ui_css_vars():
    """把外观设置翻成 CSS 变量串，base.html 注进 <style>。全局打底、本模块覆盖。"""
    _a = _ui_appearance_for(_ui_prefix())
    _cell = {'compact': ('6px', '10px', '16px'), 'normal': ('10px', '14px', '24px'),
             'loose': ('14px', '18px', '32px')}[_a['ui_density']]
    # 字号标尺随"外观-字号"整体缩放（2026-09-01 v146）：选 13 则全体降一档，选 16 则升一档
    _fs = float(str(_a['ui_font']).replace('px', '') or 14)
    # ★ 2026-09-02 现场：字号从 14 调到 15"没反应" —— 原来是各档 +1px，
    #   而正文主力（表格/控件）本来就只有 12~13px，加 1px 肉眼几乎看不出。
    #   改成**按比例缩放**：选 15 = 全体 ×1.071，选 16 = ×1.14，档位间距也跟着放大，
    #   同时保留 0.5px 精度，缩放才有明显手感。
    _k = _fs / 14.0
    _r = lambda base: round(base * _k * 2) / 2        # noqa: E731  半像素精度
    _base = ('--fs-xs:%gpx;--fs-sm:%gpx;--fs-base:%gpx;--fs-md:%gpx;--fs-lg:%gpx;--fs-total:%gpx;'
             % (_r(11), _r(12), _r(13), _r(14), _r(16), _r(15)))
    _base += ('--ui-font:%s;--ui-content-max:%s;--ui-cell-y:%s;--ui-cell-x:%s;'
             '--ui-content-pad:%s;--ui-sidebar-w:%s;--ui-th-align:%s;--ui-td-align:%s;--ui-card-h:%s;'
             % (_a['ui_font'], _a['ui_width'], _cell[0], _cell[1], _cell[2], _a['ui_sidebar'],
                _a['ui_th_align'], _a['ui_td_align'], _a.get('ui_card_h', 'auto')))
    _cur = _ui_theme_current(_a)
    _th = UI_THEMES.get(_cur) or {}
    _vars = _th.get('vars') or {}
    _base += ''.join('%s:%s;' % (_k, _v) for _k, _v in _vars.items())
    # ★ 2026-09-21 现场："系统其余模块必须跟选择的主题匹配"：Bootstrap 的主色没接到主题上 ——
    #   全系统链接、药丸导航选中、下拉 / 列表选中等都是 Bootstrap 默认蓝。链接色 Bootstrap 用 RGB 数字形式，
    #   这里按当前主题的主色算出来写进 Bootstrap 的全局变量（组件内部写死的色值在 style.css 里指到主题色）。
    def _rgb9(h, dflt):
        h = str(h or '').strip().lstrip('#')
        if len(h) == 3:
            h = ''.join(c * 2 for c in h)
        try:
            return '%d,%d,%d' % (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
        except Exception:                                    # noqa: BLE001
            return dflt
    # ★ 2026-09-22 对比度体检（tools/contrast_audit.py）：按主题自动算"主色填充上的字色"等，不靠逐个主题手调
    def _lum9(h):
        try:
            _r, _g, _b = [int(x) / 255.0 for x in _rgb9(h, '').split(',')]
        except Exception:                                    # noqa: BLE001
            return None
        _f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4          # noqa: E731
        return 0.2126 * _f(_r) + 0.7152 * _f(_g) + 0.0722 * _f(_b)
    def _cr9(h1, h2):
        _a9, _b9 = _lum9(h1), _lum9(h2)
        if _a9 is None or _b9 is None:
            return 21
        return (max(_a9, _b9) + 0.05) / (min(_a9, _b9) + 0.05)
    _pr9, _pd9x = _vars.get('--primary', '#10b981'), _vars.get('--primary-dark', '#059669')
    _fill9 = _pr9 if _cr9('#ffffff', _pr9) >= 3 else (_pd9x if _cr9('#ffffff', _pd9x) >= 3 else _pr9)
    _on9 = '#ffffff' if _cr9('#ffffff', _fill9) >= 3 else '#0f172a'
    _sb9 = _vars.get('--sidebar-bg', '#ffffff')
    _sat9 = _vars.get('--sidebar-active-text', _pr9)
    if str(_sat9).startswith('#') and _cr9(_sat9, _sb9) < 3.5 and _cr9(_pd9x, _sb9) >= _cr9(_sat9, _sb9):
        _sat9 = _pd9x                                          # 侧栏选中项文字：主色在侧栏底上不够清楚 → 深一档
    _dark_sb9 = (_lum9(_sb9) or 1) < 0.2
    _surf9 = _vars.get('--surface', '#ffffff')
    _ptxt9 = _pr9 if _cr9(_pr9, _surf9) >= 3.5 else _pd9x         # 主色当文字（链接等）：卡片底上不够清楚 → 深一档
    _base += ('--primary-fill:%s;--on-primary:%s;--sidebar-active-text:%s;--sidebar-strong:%s;--primary-text:%s;'
              % (_fill9, _on9, _sat9, '#ffffff' if _dark_sb9 else _vars.get('--ink', '#0f172a'), _ptxt9))
    _p9 = _rgb9(_vars.get('--primary', '#10b981'), '16,185,129')
    _pd9 = _rgb9(_vars.get('--primary-dark', '#059669'), '5,150,105')
    _p9 = _rgb9(_ptxt9, _p9)                                 # 链接色用"文字用的主色"
    _base += ('--bs-primary:var(--primary);--bs-primary-rgb:%s;--bs-link-color:var(--primary-text);--bs-link-color-rgb:%s;'
              '--bs-link-hover-color:var(--primary-dark);--bs-link-hover-color-rgb:%s;'
              '--bs-primary-text-emphasis:var(--primary-dark);--bs-primary-bg-subtle:var(--primary-soft);'
              '--bs-primary-border-subtle:var(--primary-muted);--bs-focus-ring-color:rgba(%s,.25);' % (_p9, _p9, _pd9, _p9))
    # ★ 2026-09-01 现场：选了浅色主题却仍是一片黑 —— 因为 style.css 里的
    #   `body.dark-mode{...}` 选择器权重高于 `:root`，用户开着夜间模式时
    #   它把主题变量全盖了。所以主题变量必须**同时**写进 body.dark-mode：
    #   浅色主题在夜间模式下也按自己的配色走（夜间模式此时只影响主题没定义的少数变量）。
    #   default 主题不写，保持原来的夜间模式行为。
    if _vars:
        _base += '} body.dark-mode{' + ''.join('%s:%s;' % (_k, _v) for _k, _v in _vars.items())
    return _base



LAYERED_THEME_CSS = (
    # 顶栏：渐变底、白字；下拉菜单里的字仍是正文色
    '.topbar{background:linear-gradient(90deg,var(--g1),color-mix(in srgb,var(--g2) 30%,var(--g1)));border-bottom:0;'
    'box-shadow:0 2px 10px rgba(15,23,42,.10);color:#fff}'
    '.topbar h1,.topbar .topbar-notice,.topbar .topbar-notice a{color:#fff}'
    '.topbar .theme-btn{color:#fff;background:rgba(0,0,0,.16);border-color:rgba(255,255,255,.32)}'
    '.topbar .theme-btn:hover{background:rgba(255,255,255,.24);color:#fff}'
    '.topbar .dropdown-menu{color:var(--ink)}'
    # 顶栏里原有的灰字（通知翻页箭头、小字）、写死深色字的小标签、与主色同色的头像圈 —— 渐变底上看不清
    '.topbar .text-secondary:not(.dropdown-menu *),.topbar .tbn-nav{color:rgba(255,255,255,.85) !important}'
    '.topbar [style*="color:var(--sidebar-text"]:not(.dropdown-menu *){background:rgba(255,255,255,.18) !important;color:#fff !important}'
    '.topbar .avatar{box-shadow:0 0 0 2px rgba(255,255,255,.75)}'
    # 侧栏：选中项渐变胶囊
    '.sidebar-sublink.active,.sidebar-link.active:not(.nav-group-header){'
    'background:linear-gradient(90deg,var(--g1),color-mix(in srgb,var(--g2) 30%,var(--g1))) !important;color:#fff !important;'
    'border-radius:10px;box-shadow:0 4px 10px rgba(15,23,42,.12)}'
    '.nav-group-header.active{color:var(--primary-dark)}'
    # 页面标签栏：当前页用主题渐变（与侧栏选中项一致）（2026-09-21）
    '.page-tab.active{background:linear-gradient(90deg,var(--g1),color-mix(in srgb,var(--g2) 30%,var(--g1)))}'
    # 统计卡：渐变底白字；红/琥珀保留"警示"语义
    '.stat-card{border:0;color:#fff;position:relative;overflow:hidden;'
    'background:linear-gradient(120deg,color-mix(in srgb,var(--k3a) 68%,#0b1220),color-mix(in srgb,color-mix(in srgb,var(--k3b) 20%,var(--k3a)) 85%,#0b1220))}'
    '.stat-card.accent-primary{background:linear-gradient(120deg,color-mix(in srgb,var(--k1a) 68%,#0b1220),color-mix(in srgb,color-mix(in srgb,var(--k1b) 20%,var(--k1a)) 85%,#0b1220))}'
    '.stat-card.accent-blue{background:linear-gradient(120deg,color-mix(in srgb,var(--k2a) 68%,#0b1220),color-mix(in srgb,color-mix(in srgb,var(--k2b) 20%,var(--k2a)) 85%,#0b1220))}'
    '.stat-card.accent-red{background:linear-gradient(120deg,#dc2626,#ea6464)}'
    '.stat-card.accent-amber{background:linear-gradient(120deg,#b45309,#dd8a1a)}'
    '.stat-card::after{content:"";position:absolute;right:-28px;top:-28px;width:110px;height:110px;'
    'border-radius:50%;background:rgba(255,255,255,.12);pointer-events:none}'
    '.stat-card .stat-label,.stat-card .stat-value,.stat-card .stat-hint,.stat-card a:not(.btn){color:#fff !important}'
    # ★ 2026-09-22 对比度体检：渐变浅色那一端太浅，白字看不清 —— 浅端向深端靠拢 + 轻微字影
    '.stat-card .stat-label,.stat-card .stat-value,.stat-card .stat-hint,.stat-card .form-text{text-shadow:0 1px 2px rgba(0,0,0,.18)}'
    '.stat-card .stat-icon{background:rgba(255,255,255,.22) !important;color:#fff !important}'
    '.stat-card .text-secondary,.stat-card .text-muted,.stat-card .text-danger,.stat-card .text-success,'
    '.stat-card .text-warning,.stat-card .text-primary{color:rgba(255,255,255,.92) !important}'
    # 统计卡里有行内写死 color:var(--ink-muted) 的小字，渐变底上看不清 —— 压过行内样式
    '.stat-card [style*="color"]{color:rgba(255,255,255,.88) !important}'
    # ★ 2026-09-22 现场：统计卡里的「表单说明文字」（form-text，自带深灰）在渐变底上看不清；
    #   弹窗标题栏里标题旁的次要小字、按状态着色的图标同理
    '.stat-card .form-text,.stat-card .text-body-secondary,.stat-card .text-dark,.stat-card .text-body{color:rgba(255,255,255,.88) !important}'
    '.modal-header .text-secondary,.modal-header .text-muted,.modal-header .form-text,.modal-header small,'
    '.modal-header .text-danger,.modal-header .text-success,.modal-header .text-warning,.modal-header .text-primary,'
    '.modal-header .text-body-secondary,.modal-header [style*=\"color\"]{color:rgba(255,255,255,.9) !important}'
    # 卡片：标题更醒目
    '.card-header{background:transparent;font-weight:600}'
    # 弹窗（系统通知 / 确认框 / 各页弹窗）：标题栏用主题渐变、白字；主按钮跟主题色（2026-09-21）
    '.modal-content{border:0;border-radius:14px;overflow:hidden;box-shadow:0 18px 50px rgba(15,23,42,.25)}'
    '.modal-header{background:linear-gradient(90deg,var(--g1),color-mix(in srgb,var(--g2) 30%,var(--g1)));color:#fff;border-bottom:0}'
    '.modal-header .modal-title,.modal-header .modal-title i,.modal-header h5,.modal-header h6{color:#fff !important}'
    '.modal-header .btn-close{filter:invert(1) grayscale(1) brightness(2)}'
    '.modal-header .btn-outline-secondary{color:#fff;border-color:rgba(255,255,255,.6)}'
    '.modal-footer{border-top:0}'
    '.btn-primary{background:linear-gradient(90deg,var(--g1),color-mix(in srgb,var(--g2) 30%,var(--g1)));border-color:transparent}'
    '.btn-primary:hover,.btn-primary:focus{filter:brightness(1.06);border-color:transparent}'
)



WALL_THEME_CSS = (
    # 卡片：大圆角、细边框、面板分层；标题像大屏「线路地图」那样 —— 加大加粗、标题下不画分隔线
    '.card{border:1px solid var(--border);border-radius:14px;box-shadow:var(--card-shadow)}'
    '.card-header{border-bottom:0;font-size:15px;font-weight:700;padding:13px 16px 4px;letter-spacing:-.01em}'
    '.card-header .text-muted,.card-header .text-secondary,.card-header small{font-weight:400;font-size:12.5px}'
    '.card-footer{background:transparent}'
    # 统计卡：大屏 KPI 样式 —— 图标和小标签一行（图标不再垫色块），下面大数字；警示色只染数字
    '.stat-card{border-radius:14px;padding:12px 16px;box-shadow:var(--card-shadow)}'
    '.stat-card:hover{transform:none;border-color:color-mix(in srgb,var(--primary) 35%,var(--border))}'
    '.stat-card:has(>.stat-icon){display:grid;grid-template-columns:auto minmax(0,1fr);column-gap:6px;align-items:center}'
    '.stat-card:has(>.stat-icon)>*:not(.stat-icon):not(.stat-label){grid-column:1/-1}'
    '.stat-card .stat-icon{width:auto;height:auto;margin:0;background:none !important;font-size:13px;color:var(--ink-muted) !important}'
    '.stat-card .stat-label{font-size:12.5px;color:var(--ink-muted);margin:0;font-weight:500}'
    '.stat-card .stat-value{font-size:26px;font-weight:700;letter-spacing:-.02em;margin-top:2px}'
    '.stat-card.accent-red .stat-value{color:var(--red)}.stat-card.accent-amber .stat-value{color:var(--amber)}'
    '.stat-card.accent-primary .stat-value{color:var(--primary)}'
    # 表格：表头淡化（大屏列表的小灰字），行分隔更轻，悬停淡淡的主色
    '.table thead th{background:transparent !important;color:var(--ink-muted) !important;font-weight:600;font-size:12px;border-bottom:1px solid var(--border)}'
    '.table>:not(caption)>*>*{border-bottom-color:color-mix(in srgb,var(--border) 70%,transparent)}'
    '.table-hover>tbody>tr:hover>*{background:var(--row-hover);--bs-table-accent-bg:transparent}'
    # 顶栏融进背景、页面标签胶囊；按钮圆角跟大屏一致
    '.topbar{background:var(--bg);border-bottom:1px solid var(--border);box-shadow:none}'
    '.page-tab.active{background:var(--primary);color:#fff}'
    '.btn{border-radius:9px}.form-control,.form-select{border-radius:9px}'
    '.modal-content{border:1px solid var(--border);border-radius:16px;overflow:hidden}'
    '.modal-header{border-bottom:0;padding-bottom:6px}.modal-footer{border-top:0}'
    '.badge{font-weight:600;letter-spacing:.01em}'
)



def _ui_css_extra():
    """表头对齐非默认时强制覆盖（2026-08-31）：数字列的表头带 .text-end 优先级更高，
    用户设了"居中"却只有一半居中 —— 设了就全部按设的来（正文数字列仍右对齐，为了数字对齐）。"""
    _a = _ui_appearance_for(_ui_prefix())
    _css = ''
    if _a.get('ui_th_align', 'left') != 'left':
        _css += '.table thead th{text-align:%s !important}' % _a['ui_th_align']
    if _a.get('ui_width', 'none') == 'none':
        # ★ 2026-09-02 现场：外观明明选了「自适应全宽」，好些模块（SMTP 设置、IMAP 设置、
        #   联系人挖掘…）还是一张窄卡居中吊在页面中间。两个原因叠加：
        #   ① style.css 给 .content 的**每个顶层子元素**都上了 margin:auto（那是给
        #      「限宽 1600/1400/1200」档做居中用的）；
        #   ② 不少模块模板自己写死了 max-width:600/900px —— 窄 + 居中就这么来的。
        #   全宽档下把顶层区块的宽度上限和居中一并解除（!important 压过模板行内值）。
        #   限宽档不动 —— 那几档要的就是"限个上限、居中显示"。
        #   排除项：固定定位的浮层（toast）、弹窗、调色板 —— 它们不是正文区块。
        _css += ('.content>*:not(script):not(style):not(.toast-container)'
                 ':not(.position-fixed):not(.modal):not(.rtag-pal){'
                 'max-width:none !important;margin-left:0;margin-right:0}')
    _cur9 = _ui_theme_current(_a)
    _th = UI_THEMES.get(_cur9) or {}
    if _th.get('layered'):                          # 层次版主题（2026-09-21）：渐变色 + 版式
        _css += ':root{%s}' % ''.join('%s:%s;' % (_k, _v) for _k, _v in (_th.get('grad') or {}).items())
        _css += LAYERED_THEME_CSS
    if _th.get('wall'):                             # 大屏风主题（2026-10-12）：版式照路由器总览大屏
        _css += WALL_THEME_CSS
    if _th.get('dark'):
        _css += 'body.dark-mode{%s}' % ''.join('%s:%s;' % (_k, _v) for _k, _v in _th['dark'].items())
    if _cur9 in DARK_SIDEBAR_THEMES:
        # 浅底 + 深侧栏（2026-09-01）：只把侧边栏压深，正文区保持浅色。
        # 侧栏里的文字/图标要转成浅色，否则深底配深字看不清。
        _css += ('.sidebar,.sidebar-nav{background:var(--sidebar-bg)}'
                 '.sidebar a,.sidebar .sidebar-link,.sidebar .sidebar-sublink{color:var(--sidebar-text)}'
                 '.sidebar .sidebar-link.active,.sidebar .sidebar-sublink.active{'
                 'background:var(--sidebar-active-bg);color:var(--sidebar-active-text)}'
                 '.sidebar .sidebar-section,.sidebar .text-secondary{color:var(--sidebar-muted)}'
                 '.sidebar-logout{color:var(--sidebar-muted);border-color:rgba(255,255,255,.18)}'
                 '.sidebar-brand,.sidebar-brand *{color:#fff}')
    if _cur9 == 'wall_light':
        _css += '.stat-card.accent-amber .stat-value{color:#b45309}'   # ★ 2026-10-13 对比度体检：浅底上的琥珀色数字太淡（2.2:1）
    if _cur9 in DARK_THEMES:
        # 深色主题的收尾（2026-09-01）：Bootstrap 的表单/下拉/模态默认是白底，
        # 不处理的话深色主题里会有一块块刺眼白。这里统一压到面板色。
        _css += (
            # 2026-10-12：按 Bootstrap 变量写颜色的组件（首页小组件、路由器监控等）在深色主题里是白块 —— Bootstrap 变量跟主题走
            'body{--bs-body-bg:var(--surface);--bs-body-color:var(--ink);--bs-border-color:var(--border);--bs-secondary-color:var(--ink-muted);'
            '--bs-tertiary-bg:var(--bg);--bs-secondary-bg:var(--bg);--bs-emphasis-color:var(--ink);--bs-heading-color:var(--ink);background:var(--bg)}'
            '.form-control,.form-select,.input-group-text,textarea{'
            'background:var(--surface);color:var(--ink);border-color:var(--border)}'
            '.form-control::placeholder{color:var(--ink-muted)}'
            '.form-control:disabled,.form-control[readonly]{background:var(--bg);color:var(--ink-soft)}'
            '.dropdown-menu,.modal-content,.offcanvas,.popover{'
            'background:var(--surface);color:var(--ink);border-color:var(--border)}'
            '.dropdown-item{color:var(--ink)}'
            '.dropdown-item:hover,.dropdown-item:focus{background:var(--sidebar-hover-bg);color:var(--ink)}'
            '.table{color:var(--ink)}'
            '.table thead th{background:var(--bg);color:var(--ink-soft)}'
            '.table-light,.table-light>*{background:var(--bg)!important;color:var(--ink-soft)!important}'
            '.alert-light,.alert-info,.alert-secondary{'
            'background:var(--bg);color:var(--ink);border-color:var(--border)}'
            '.badge.bg-secondary-subtle,.badge.bg-primary-subtle,.badge.bg-info-subtle{'
            'background:var(--primary-soft)!important;color:var(--primary)!important}'
            '.btn-outline-secondary{color:var(--ink-soft);border-color:var(--border)}'
            # ★ 2026-10-13 全系统主题对比度体检：深色主题里「答复 / 转发 / 测试 / 导入」等描边按钮是深色字压深底（对比度 1.3~2.9 看不清）——描边按钮的字和边一律提亮
            '.btn-outline-primary{color:color-mix(in srgb,var(--primary) 55%,#fff);border-color:color-mix(in srgb,var(--primary) 70%,#fff)}'
            '.btn-outline-success{color:#4ade80;border-color:#22c55e}.btn-outline-info{color:#67e8f9;border-color:#22d3ee}'
            '.btn-outline-danger{color:#fca5a5;border-color:#f87171}.btn-outline-warning{color:#fcd34d;border-color:#fbbf24}'
            '.btn-outline-dark{color:var(--ink);border-color:var(--border)}.btn-light{background:var(--bg);color:var(--ink);border-color:var(--border)}'
            '.btn-outline-primary:hover,.btn-outline-success:hover,.btn-outline-info:hover,.btn-outline-danger:hover,.btn-outline-warning:hover{color:#fff}'
            '.due-badge-red,#dueAlertModal .due-badge-red{color:#fca5a5!important;background:rgba(248,113,113,.16)!important}'
            '.badge.bg-warning-subtle,.badge.bg-success-subtle,.badge.bg-danger-subtle{background:rgba(255,255,255,.08)!important}'
            '.text-success-emphasis{color:#86efac!important}.text-warning-emphasis{color:#fcd34d!important}.text-danger-emphasis{color:#fca5a5!important}'
            '.btn-outline-secondary:hover{background:var(--sidebar-hover-bg);color:var(--ink)}'
            '.page-tabs-bar,.topbar{background:var(--surface);border-color:var(--border)}'
            'hr{border-color:var(--border)}'
            '::-webkit-scrollbar{width:10px;height:10px}'
            '::-webkit-scrollbar-thumb{background:var(--border);border-radius:6px}'
            '::-webkit-scrollbar-track{background:transparent}'
            'body{color-scheme:dark}'
        )
    if _a.get('ui_td_align', 'left') != 'left':
        # 2026-08-31 现场：设了"正文居中"但金额列纹丝不动 —— 那些格子带 .text-end，
        # 优先级压过变量。设了非默认就一并强制（数字列也居中，这是用户明确要的）。
        _css += '.table tbody td{text-align:%s !important}' % _a['ui_td_align']
    return _css


