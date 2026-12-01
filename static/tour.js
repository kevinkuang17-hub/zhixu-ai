/* 页面使用引导（全局） —— 2026-09-21 现场："第一次使用就告知应该如何做"（参考截图里的分步引导）。
 *
 * 用法：页面里定义 window.PAGE_TOUR 就有引导，不定义就什么都不做：
 *   window.PAGE_TOUR = {
 *     key: 'container_auto_calc',   // 引导的名字（按用户记"看过没"）
 *     version: 1,                   // 引导内容大改时 +1，所有人会再看一次
 *     steps: [ { el: '#calcBtn', title: '开始计算', text: '……' }, ... ]
 *   };
 *   el 可写多个选择器（逗号分隔），取**第一个看得见的**（页面两种模式各有一张表时有用）。
 *   找不到或看不见的步骤自动跳过 —— 页面改版少了某块，引导不会卡死。
 *
 * 行为：
 *   · 第一次打开这个页面自动播放；看完或点「跳过」都记为看过，不再自动弹（不烦人）。
 *     "看过"按**用户**存在服务器（/api/ui_pref，key = tour:<名字>），换电脑、换浏览器也不重复。
 *   · 页面标题旁有「使用引导」按钮，随时重看。
 *   · 高亮当前区域、其余变暗；「上一步 / 下一步 / 跳过」，Esc 退出，← → 键翻页。
 *   · 引导期间遮罩拦住点击（免得误点把页面状态弄乱），结束即恢复。
 */
(function () {
  if (window.__pageTourLoaded) return;
  window.__pageTourLoaded = true;

  var cur = -1, steps = [], cfg = null, els = {};

  function visible(el) {
    if (!el) return false;
    var r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden';
  }
  function pick(sel) {
    var list = [];
    try { list = document.querySelectorAll(sel); } catch (e) { return null; }
    for (var i = 0; i < list.length; i++) if (visible(list[i])) return list[i];
    return null;
  }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c];
    });
  }

  function ensureDom() {
    if (els.mask) return;
    var st = document.createElement('style');
    st.textContent =
      '#ptMask{position:fixed;inset:0;z-index:10900;background:transparent}' +
      '#ptHole{position:fixed;z-index:10901;border-radius:8px;pointer-events:none;' +
      'box-shadow:0 0 0 9999px rgba(15,23,42,.55),0 0 0 3px #fff,0 0 0 6px var(--bs-primary,#1a6e9e);' +
      'transition:all .22s ease}' +
      '#ptPop{position:fixed;z-index:10902;width:340px;max-width:calc(100vw - 24px);' +
      'background:var(--bs-body-bg,#fff);color:var(--bs-body-color,#222);border-radius:10px;' +
      'box-shadow:0 10px 30px rgba(0,0,0,.25);padding:14px 16px 12px;font-size:13.5px;line-height:1.65}' +
      '#ptPop .pt-step{font-size:12px;color:var(--bs-primary,#1a6e9e);font-weight:600;margin-bottom:2px}' +
      '#ptPop .pt-title{font-size:16px;font-weight:700;margin-bottom:6px}' +
      '#ptPop .pt-text{color:var(--bs-secondary-color,#555)}' +
      '#ptPop .pt-bar{display:flex;align-items:center;gap:8px;margin-top:12px}' +
      '#ptPop .pt-dots{display:flex;gap:4px;margin-right:auto}' +
      '#ptPop .pt-dots i{width:6px;height:6px;border-radius:50%;background:#cfd6de;display:block}' +
      '#ptPop .pt-dots i.on{background:var(--bs-primary,#1a6e9e);width:14px;border-radius:3px}' +
      '.pt-help{margin-left:10px;vertical-align:middle;font-size:12px}'
      // ★ 2026-09-22 现场：渐变 / 深色顶栏上灰色描边按钮看不清 —— 统一白底深字胶囊，任何主题都清楚
      + '.pt-help.btn{background:#fff !important;color:#1f2937 !important;border:1px solid rgba(15,23,42,.14) !important;border-radius:999px;padding:1px 10px;box-shadow:0 1px 2px rgba(0,0,0,.08)}'
      + '.pt-help.btn:hover{background:#f3f4f6 !important;color:#111827 !important}'
      + '.pt-help.btn .bi{color:#1f2937 !important}';
    document.head.appendChild(st);
    els.mask = document.createElement('div'); els.mask.id = 'ptMask';
    els.hole = document.createElement('div'); els.hole.id = 'ptHole';
    els.pop = document.createElement('div'); els.pop.id = 'ptPop';
    els.pop.setAttribute('role', 'dialog'); els.pop.setAttribute('aria-live', 'polite');
    document.body.appendChild(els.mask); document.body.appendChild(els.hole); document.body.appendChild(els.pop);
    els.mask.addEventListener('click', function (e) { e.stopPropagation(); });
  }

  function place() {
    if (cur < 0) return;
    var t = steps[cur].target, pad = 6;
    var r = t.getBoundingClientRect();
    var hx = Math.max(4, r.left - pad), hy = Math.max(4, r.top - pad);
    var hw = Math.min(window.innerWidth - hx - 4, r.width + pad * 2);
    var hh = Math.min(window.innerHeight - hy - 4, r.height + pad * 2);
    var h = els.hole.style;
    h.left = hx + 'px'; h.top = hy + 'px'; h.width = hw + 'px'; h.height = hh + 'px';
    // 弹窗放在高亮区下方；下方放不下就放上方；都放不下放右侧/左侧；再不行居中
    var pw = els.pop.offsetWidth, ph = els.pop.offsetHeight, gap = 12, W = window.innerWidth, H = window.innerHeight;
    var left = Math.min(Math.max(12, hx), W - pw - 12), top;
    if (hy + hh + gap + ph < H - 8) top = hy + hh + gap;
    else if (hy - gap - ph > 8) top = hy - gap - ph;
    else if (hx + hw + gap + pw < W - 8) { left = hx + hw + gap; top = Math.min(Math.max(12, hy), H - ph - 12); }
    else if (hx - gap - pw > 8) { left = hx - gap - pw; top = Math.min(Math.max(12, hy), H - ph - 12); }
    else { left = (W - pw) / 2; top = (H - ph) / 2; }
    els.pop.style.left = left + 'px'; els.pop.style.top = top + 'px';
  }

  function render() {
    var s = steps[cur], n = steps.length;
    var dots = '';
    for (var i = 0; i < n; i++) dots += '<i class="' + (i === cur ? 'on' : '') + '"></i>';
    els.pop.innerHTML =
      '<div class="pt-step">第 ' + (cur + 1) + ' 步 / 共 ' + n + ' 步</div>' +
      '<div class="pt-title">' + esc(s.title) + '</div>' +
      '<div class="pt-text">' + esc(s.text) + '</div>' +
      '<div class="pt-bar"><div class="pt-dots">' + dots + '</div>' +
      '<button type="button" class="btn btn-sm btn-link text-secondary px-1" data-pt="skip">跳过</button>' +
      (cur > 0 ? '<button type="button" class="btn btn-sm btn-outline-secondary" data-pt="prev">上一步</button>' : '') +
      '<button type="button" class="btn btn-sm btn-primary" data-pt="next">' + (cur === n - 1 ? '完成' : '下一步') + '</button>' +
      '</div>';
    els.pop.querySelectorAll('[data-pt]').forEach(function (b) {
      b.addEventListener('click', function () {
        var a = b.getAttribute('data-pt');
        if (a === 'next') go(cur + 1); else if (a === 'prev') go(cur - 1); else end();
      });
    });
    var nb = els.pop.querySelector('[data-pt="next"]'); if (nb) nb.focus();
  }

  function go(i) {
    if (i >= steps.length) return end();
    if (i < 0) i = 0;
    cur = i;
    var t = steps[cur].target;
    // 先把目标滚到视野中间，滚完再定位（滚动中定位会错位）
    try { t.scrollIntoView({ block: 'center', inline: 'nearest' }); } catch (e) { t.scrollIntoView(); }
    render();
    setTimeout(place, 260);
    place();
  }

  function end() {
    if (cur < 0) return;
    cur = -1;
    ['mask', 'hole', 'pop'].forEach(function (k) { if (els[k]) { els[k].remove(); els[k] = null; } });
    markSeen();
  }

  // ★ 2026-09-22：何时自动弹出由「系统设置 → 使用习惯 → 页面使用引导」决定（window.TOUR_MODE）：
  //   account 每个账号一次（存服务器） / browser 每个浏览器一次（存本机） / login 每次登录一次 / off 不自动弹
  function mode() { return window.TOUR_MODE || 'account'; }
  function localKey() { return 'pt:' + cfg.key + ':v' + (cfg.version || 1); }
  function markSeen() {
    var m = mode();
    try {
      if (m === 'browser') localStorage.setItem(localKey(), '1');
      else if (m === 'login') localStorage.setItem(localKey() + ':login', window.TOUR_LOGIN_AT || '');
      else fetch('/api/ui_pref', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin',
        body: JSON.stringify({ key: 'tour:' + cfg.key, value: { v: cfg.version || 1, at: Date.now() } })
      });
    } catch (e) {}
  }
  // ★ 2026-09-22 现场："目前只有自动算柜有引导，其余全部加上"。一百多个页面逐页手写会漏（新页面更会漏），
  //   所以没手写引导的页面按**页面实际结构**自动生成：页面标题 → 主要操作 → 筛选 → 列表 → 各块卡片 → 翻页 → 排版。
  //   每步的说明取自页面上的实际文字（按钮名、卡片标题和第一句说明），页面改版了引导也跟着变。
  function txt(el) { return (el && (el.innerText || el.textContent) || '').replace(/\s+/g, ' ').trim(); }
  function firstSentence(el) {
    var t = txt(el); var m = t.match(/^(.{6,70}?)[。；;！!？?]/);
    return m ? m[1] + '。' : (t.length > 70 ? t.slice(0, 70) + '…' : t);
  }
  function headTitle(h) {            // 卡片标题只取标题本身：去掉标题栏里的按钮、数字、下拉、灰色说明
    var c = h.cloneNode(true);
    c.querySelectorAll('button, .btn, .badge, select, input, small, .small, .text-secondary, .text-muted, .form-text, .dropdown, .btn-group, a, .form-check, .spinner-border').forEach(function (x) { x.remove(); });
    var t = txt(c) || txt(h);
    return t.length > 20 ? t.slice(0, 20) + '…' : t;
  }
  // ★ 2026-09-22 现场二："要选了组织右边才显示 —— 引导应该按实际页面去匹配；而且要按正常流程：先新建、保存、查询…"
  //   ① 点「使用引导」时按**当前**页面重新生成（先选好再点，就讲显示出来的那些）；
  //   ② 步骤按操作流程排：新建 → 选择 → 填写（带上保存按钮） → 查询 / 筛选 → 列表 → 翻页 → 排版。
  var RX_NEW = /新建|新增|添加|登记|创建|写邮件|写信|发送（写|导入|上传|开通|邀请/;
  var RX_SAVE = /保存|提交|确定|应用|执行|发送|生成|开通|创建|存为/;
  var RX_QUERY = /查询|搜索|筛选/;
  function autoTour() {
    var root = document.querySelector('.content') || document.querySelector('main') || document.body;
    var h1 = document.querySelector('.topbar h1'), title = (h1 && headTitle(h1)) || document.title || '这个页面';
    var st = [], used = [];
    function ok(el) { return el && visible(el) && !el.closest('.modal, .dropdown-menu, #layoutPanel, #layoutAppear, .toast, .flash-modal, #ptPop'); }
    function add(el, t, x) {
      if (!ok(el) || used.some(function (u) { return u === el || u.contains(el) || el.contains(u); })) return false;
      used.push(el); el.setAttribute('data-pt-auto', st.length);
      st.push({ el: '[data-pt-auto="' + st.length + '"]', title: t, text: x });
      return true;
    }
    function btnText(b) { return txt(b).replace(/\s+/g, ''); }
    var buttons = Array.prototype.filter.call(root.querySelectorAll('a.btn, button.btn, button[type=submit], input[type=submit]'), ok);
    // 0 标题
    if (h1) { h1.setAttribute('data-pt-auto', 'h'); st.push({ el: '[data-pt-auto="h"]', title: '这里是「' + title + '」',
      text: '下面按平时的操作顺序介绍这一页。页面内容变了（比如选了某一项、右边出了新内容），再点标题旁的「使用引导」，会按当前显示的内容重新介绍。' }); }
    // 1 新建 / 添加 / 导入
    var news = buttons.filter(function (b) { return RX_NEW.test(btnText(b)) && btnText(b).length <= 14 && !b.closest('table'); });
    news.sort(function (a, b) { var r = function (x) { return /新建|新增|添加|登记|创建|写/.test(btnText(x)) ? 0 : 1; }; return r(a) - r(b); });   // 新建在前，导入在后
    news.slice(0, 2).forEach(function (b, i) {
      add(b, (i === 0 ? '第一步：「' : '或者：「') + btnText(b) + '」', i === 0 ? '新的内容从这里开始录入。' : '数据多时用它批量录入。');
    });
    // 2 选择区：一块里有很多可点的项、没有输入框（组织树、分类列表…）→ 先选一项
    var picker = Array.prototype.filter.call(root.querySelectorAll('.card, aside, nav:not(.sidebar-nav)'), function (c) {
      if (!ok(c) || c.closest('.sidebar')) return false;
      var clicks = c.querySelectorAll('a[href], [role=treeitem], .list-group-item, [data-node], [data-sel], [data-id], [onclick]').length;
      // 可以带一个"筛选"小输入框（组织树上面常有），但不能是要填要提交的表单
      return clicks >= 5 && !c.querySelector('textarea, select, form[method=post], form[method=POST]')
             && c.querySelectorAll('input:not([type=hidden]):not([type=checkbox])').length <= 1;
    })[0];
    if (picker) {
      var ph = picker.querySelector(':scope > .card-header'), pn = ph ? headTitle(ph) : '';
      var hasDetail = Array.prototype.some.call(root.querySelectorAll('form'), function (f) { return ok(f) && !picker.contains(f); });
      add(picker, '选择：' + (pn ? '「' + pn + '」' : '先点选一项'),
          hasDetail ? '在这里点选一项，旁边会显示它对应的设置和操作（下面几步讲的就是当前选中的这一项）。'
                    : '先在这里点选一项，旁边才会出现它的内容和操作。选好后再点「使用引导」，会接着介绍显示出来的内容。');
    }
    // 2.5 页面上标了 data-tour="标题|说明" 的重要区域（不是卡片，如收发邮件的功能区 / 文件夹 / 列表 / 阅读区）
    Array.prototype.forEach.call(document.querySelectorAll('[data-tour]'), function (el) {
      var p = (el.getAttribute('data-tour') || '').split('|'); add(el, p[0], p[1] || '');
    });
    // 3 填写 → 保存：每块带表单的卡片，说明里写上用哪个按钮保存
    Array.prototype.filter.call(root.querySelectorAll('.card'), function (c) {
      return ok(c) && c.querySelector('form') && c.querySelector('input:not([type=hidden]), textarea, select') && !(picker && picker.contains(c));
    }).slice(0, 5).forEach(function (c, i) {
      var h = c.querySelector(':scope > .card-header'), body = c.querySelector(':scope > .card-body') || c;
      var sv = Array.prototype.filter.call(c.querySelectorAll('button[type=submit], button.btn-primary, input[type=submit]'), ok)
        .filter(function (b) { return RX_SAVE.test(btnText(b) || b.value || ''); })[0];
      var name = h ? headTitle(h) : '填写';
      // 说明取卡片里的说明文字（在第一个输入框之前的段落 / 灰字），取不到用通用说法 —— 不再把字段名拼成一句
      var first = c.querySelector('input:not([type=hidden]), textarea, select'), desc = '';
      Array.prototype.some.call(body.querySelectorAll('p, .text-secondary, .text-muted, .form-text, .small, .alert'), function (d) {
        if (first && (d.compareDocumentPosition(first) & Node.DOCUMENT_POSITION_PRECEDING)) return false;   // 在输入框后面的不要
        if (d.closest('label') || txt(d).length < 6) return false;
        desc = firstSentence(d); return true;
      });
      add(c, (i === 0 ? '填写：' : '') + '「' + name + '」',
          ((desc && !/[。！？.!?…]$/.test(desc) ? desc + '。' : desc) || '在这里填写。') + (sv ? '填好后点「' + (btnText(sv) || sv.value) + '」。' : ''));
    });
    // 4 查询 / 筛选
    var filt = Array.prototype.filter.call(root.querySelectorAll('form'), function (f) {
      return ok(f) && (f.getAttribute('method') || 'get').toLowerCase() === 'get' && f.querySelector('input:not([type=hidden]), select'); })[0];
    var qb = buttons.filter(function (b) { return RX_QUERY.test(btnText(b)); })[0];
    if (filt) add(filt, '查询 / 筛选', '填好条件后点「' + (qb ? btnText(qb) : '查询') + '」；「清空」回到全部。条件会跟着翻页一起带上。');
    else if (qb) add(qb, '查询：「' + btnText(qb) + '」', '按上面的条件查找。');
    // 5 列表
    var tbl = Array.prototype.filter.call(root.querySelectorAll('table'), function (t) { return ok(t) && t.querySelector('thead'); })[0];
    if (tbl) add(tbl.closest('.card') || tbl, '列表', '点表头可以排序；往下翻时表头固定在顶部；右上角「字段」可以选显示哪些列。');
    // 6 其余只读的卡片（统计、说明）
    Array.prototype.filter.call(root.querySelectorAll('.card > .card-header'), ok).forEach(function (h) {
      if (st.length >= 9) return;
      var card = h.parentElement, body = card.querySelector(':scope > .card-body');
      if (tbl && card.contains(tbl)) return;
      add(card, '「' + headTitle(h) + '」', firstSentence(body) || '这一块的内容都在卡片里。');
    });
    // 7 翻页、排版
    var pg = root.querySelector('.pager-bar, #cfPager');
    if (pg) add(pg, '翻页', '看共多少条、第几页；可以直接输入页码跳转。');
    var lay = document.getElementById('layoutToggle');
    if (lay && visible(lay)) add(lay, '排版', '拖动卡片换位置、拖右边的色条改宽度；管理员可以「保存为全员默认」。');
    return st.length >= 2 ? { key: 'auto:' + location.pathname, version: 2, auto: true, steps: st.slice(0, 11) } : null;
  }


  function start() {
    steps = [];
    (cfg.steps || []).forEach(function (s) {
      var t = pick(s.el);
      if (t) steps.push({ target: t, title: s.title, text: s.text });
    });
    if (!steps.length) return;
    ensureDom();
    go(0);
  }

  function addHelpButton() {
    var h1 = document.querySelector('.topbar h1');
    if (!h1 || document.getElementById('ptHelpBtn')) return;
    var b = document.createElement('button');
    b.type = 'button'; b.id = 'ptHelpBtn';
    b.className = 'btn btn-sm btn-outline-secondary py-0 pt-help';
    b.innerHTML = '<i class="bi bi-signpost-split"></i> ' + (document.body && document.body.getAttribute('data-ui-lang') === 'en' ? 'Guide' : '使用引导');
    b.title = '一步步介绍这个页面怎么用';
    b.addEventListener('click', function () {
      if (!window.PAGE_TOUR || cfg && cfg.auto) {                // 自动生成的引导：按**当前**页面重新生成
        document.querySelectorAll('[data-pt-auto]').forEach(function (x) { x.removeAttribute('data-pt-auto'); });
        cfg = autoTour() || cfg;
      }
      start();
    });
    h1.parentNode.insertBefore(b, h1.nextSibling);
  }

  function init() {
    cfg = window.PAGE_TOUR;
    if (!cfg || !cfg.key || !(cfg.steps || []).length) cfg = autoTour();     // 没手写引导 → 按页面结构生成
    if (!cfg || !cfg.key || !(cfg.steps || []).length) return;
    addHelpButton();
    var m = mode();
    if (m === 'off') return;
    try {
      if (m === 'browser') { if (!localStorage.getItem(localKey())) setTimeout(start, 900); return; }
      if (m === 'login') { if (localStorage.getItem(localKey() + ':login') !== (window.TOUR_LOGIN_AT || '')) setTimeout(start, 900); return; }
    } catch (e) {}
    fetch('/api/ui_pref?keys=' + encodeURIComponent('tour:' + cfg.key), { credentials: 'same-origin' })
      .then(function (r) { return r.ok ? r.json() : {}; })
      .then(function (d) {
        var seen = d && d['tour:' + cfg.key];
        if (!seen || (seen.v || 0) < (cfg.version || 1)) setTimeout(start, 700);   // 等页面布局稳定
      })
      .catch(function () {});
  }

  document.addEventListener('keydown', function (e) {
    if (cur < 0) return;
    if (e.key === 'Escape') { e.preventDefault(); end(); }
    else if (e.key === 'ArrowRight') { e.preventDefault(); go(cur + 1); }
    else if (e.key === 'ArrowLeft') { e.preventDefault(); go(cur - 1); }
  });
  window.addEventListener('resize', function () { if (cur >= 0) place(); });
  window.addEventListener('scroll', function () { if (cur >= 0) place(); }, true);

  window.pageTour = { start: function () { cfg = cfg || window.PAGE_TOUR; if (cfg) start(); }, end: end };
  function boot() { setTimeout(init, window.PAGE_TOUR ? 0 : 500); }   // 自动生成的引导等页面内容排好再量
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
