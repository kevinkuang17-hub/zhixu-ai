/* 排版守护（全局）—— 2026-09-21 现场：
 *   ①「系统全部模块的抬头固定，不能跟着表单一起移动」：表头固定的样式早就写了，但表格外面都包着
 *     横向滚动容器（.table-responsive），浏览器只让表头在"最近的可滚动容器"里固定，而那层只横向滚，
 *     于是表头照样跟着页面走。这里按实际情况二选一：
 *       · 表格没有横向超出 → 关掉那层的横向滚动，表头固定在页面顶部（顶栏 + 标签栏下方）；
 *       · 表格确实很宽、要横向滚 → 表格区域自己上下滚，表头固定在表格区域顶部。
 *     停靠高度按顶栏、标签栏的**实际**底边算（原来写死 88px，标签栏没显示时空一截）。
 *   ②「排版调整过、跟原先不一样的设为监听对象，一旦有错误马上修改」：每个页面加载后自动体检，
 *     发现问题当场修正并上报（管理员在排版面板「排版监听记录」里看）：
 *       · 卡片里的内容超出卡片底边     → 取消卡片固定高度；
 *       · 卡片里的文字贴着卡片边框     → 补左右内边距；
 *       · 调过宽度的卡片装不下内容     → 改回整行。
 *     页面上有调过宽度的卡片（.span-tuned）= 调整过排版 → 记为"监听对象"。
 *   ③ 2026-10-09「全部模块都必须平整」：同一行表单标题行数不同 → 补齐标题高度；表格比卡片宽 → 自动套横向滚动（见 check() 里 D 段）。
 */
(function () {
  if (window.__layoutGuard) return;
  window.__layoutGuard = true;

  // ───────── ① 表头固定 ─────────
  function barsBottom() {                 // 顶栏 + 标签栏的实际下沿
    var y = 0;
    ['.topbar', '#pageTabsBar'].forEach(function (s) {
      var e = document.querySelector(s); if (!e) return;
      var cs = getComputedStyle(e);
      if (cs.display === 'none' || !(cs.position === 'fixed' || cs.position === 'sticky')) return;
      y = Math.max(y, e.getBoundingClientRect().bottom);
    });
    return Math.round(y);
  }
  // ★ 2026-09-22 现场："订单列表抬头往上靠着导航栏，列表往上靠、抬头固定不动；其余模块也这样，节约空间显示更多内容"
  //   原来内容区顶部留白是写死的 52+34+8px（假设顶栏、标签栏正好那么高），实际高度一有出入就多出空白。
  //   现在量实际下沿写进 --bars-h；工具条（宽屏）滚动时固定在标签栏下方，表头固定在工具条下方。
  function stickyToolbar() {
    var t = document.querySelector('.content > .page-toolbar, .page-toolbar');
    return t && getComputedStyle(t).position === 'sticky' ? t : null;
  }
  function theadTop() {
    var t = stickyToolbar();
    return barsBottom() + (t ? Math.round(t.getBoundingClientRect().height) : 0);
  }
  function setBars() {
    document.documentElement.style.setProperty('--bars-h', barsBottom() + 'px');
  }
  function clippedAbove(el) {           // 往上有没有会"截断"固定表头的容器（overflow 不是 visible）
    for (var p = el.parentElement; p && p !== document.body && p !== document.documentElement; p = p.parentElement) {
      var cs = getComputedStyle(p);
      if (/(auto|scroll|hidden)/.test(cs.overflowX + ' ' + cs.overflowY)) return true;
    }
    return false;
  }
  // ★ 2026-09-22：宽表格在自己的区域里滚动，表头固定在"区域顶部"。页面往下翻、区域顶部钻到顶栏后面时，
  //   表头也跟着被顶栏盖住 —— 这里让表头往下让到顶栏下沿（--tb-off），区域还露在屏幕上表头就一直看得见。
  var _tbRaf = 0;
  function boxOffsets() {
    _tbRaf = 0;
    var top = theadTop();
    document.querySelectorAll('.table-responsive.thead-box').forEach(function (w) {
      var r = w.getBoundingClientRect();
      var off = Math.max(0, Math.min(top - r.top, r.height - 60));
      w.style.setProperty('--tb-off', Math.round(off) + 'px');
    });
  }
  window.addEventListener('scroll', function () { if (!_tbRaf) _tbRaf = requestAnimationFrame(boxOffsets); }, { passive: true });
  // ★ 2026-10-23 标准化抬头（现场：「抬头问题已经处理很多次了，做个标准化抬头，以后全部参考标准化抬头设置」）：
  //   一张表的抬头固定在哪，只看它是在「自己会滚动的小框」里，还是跟着整页滚：
  //   ① 在自己滚的框里（写了 max-height 的表格壳 / 弹窗正文 / 侧拉面板）→ 抬头贴住框的顶边（top:0），
  //      原来一律按「顶栏 + 标签栏」往下让 88px，框里抬头上面就露出一截被卷上去的行（智能装柜产品清单就是这样）；
  //   ② 跟着整页滚 → 贴住标签栏下沿（下面原来的 thead-free / thead-box 两种）。
  //   全站自动判定，新页面不用写任何东西；加了 class="thead-inner" 的表格也按①处理。
  function innerScroller(t) {
    for (var p = t.parentElement; p && p !== document.body; p = p.parentElement) {
      if (p.classList.contains('modal-body') || p.classList.contains('offcanvas-body') || p.classList.contains('dropdown-menu')) return p;
      if (p.classList.contains('content') || p.classList.contains('main-content')) return null;
      var cs = getComputedStyle(p);
      if (/(auto|scroll)/.test(cs.overflowY) && cs.maxHeight !== 'none' && !p.classList.contains('thead-box')) return p;
    }
    return null;
  }
  function markInner() {
    document.querySelectorAll('table.table').forEach(function (t) {
      if (!t.tHead) return;
      var inner = t.dataset.theadInner === '1' || !!innerScroller(t);
      t.classList.toggle('thead-inner', inner);
      var w = t.parentElement;
      if (inner && w && w.classList.contains('table-responsive')) { w.classList.remove('thead-free', 'thead-box'); w.classList.add('thead-own'); }
    });
  }
  window.otMarkTheadInner = markInner;
  if (window.MutationObserver) {
    var _miT = null;
    document.addEventListener('DOMContentLoaded', function () {
      markInner();
      new MutationObserver(function (ms) {
        for (var i = 0; i < ms.length; i++) {
          var n = ms[i].addedNodes;
          for (var j = 0; j < n.length; j++) {
            if (n[j].nodeType === 1 && (n[j].tagName === 'TABLE' || n[j].tagName === 'TR' || (n[j].querySelector && n[j].querySelector('table')))) { clearTimeout(_miT); _miT = setTimeout(markInner, 60); return; }
          }
        }
      }).observe(document.body, {childList: true, subtree: true});
    });
  }
  function stickyHeads() {
    setBars();
    document.documentElement.style.setProperty('--thead-top', theadTop() + 'px');
    markInner();
    document.querySelectorAll('.table-responsive').forEach(function (w) {
      if (!w.querySelector(':scope > table > thead')) return;
      if (w.classList.contains('thead-own')) return;                      // 在自己滚的框里：抬头贴框顶（markInner 已处理）
      w.classList.remove('thead-free', 'thead-box');
      var wide = w.scrollWidth > w.clientWidth + 1;
      if (!wide && !clippedAbove(w)) w.classList.add('thead-free');
      else if (w.scrollHeight > window.innerHeight * 0.7) w.classList.add('thead-box');
    });
    boxOffsets();
  }

  // ───────── ② 排版体检 ─────────
  function label(el) {
    var h = el.querySelector('.card-header, h5, h6, .stat-label');
    return ((h && h.textContent) || el.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 30);
  }
  function firstTextLeft(el) {
    var tw = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, null), n, k = 0, min = Infinity;
    while ((n = tw.nextNode()) && k < 5) {
      if (!n.nodeValue.trim()) continue;
      var r = document.createRange(); r.selectNodeContents(n);
      var b = r.getBoundingClientRect();
      if (b.width > 0) { min = Math.min(min, b.left); k++; }
    }
    return min;
  }
  var SKIP = /(^|\s)(card-header|card-body|card-footer|table-responsive|table|list-group|card-img\S*)(\s|$)|layout-/;
  function check() {
    var issues = [];
    if (document.querySelector('.layout-editing')) return issues;          // 正在调排版时不插手
    document.querySelectorAll('.card').forEach(function (c) {
      if (!c.offsetParent || (c.closest && c.closest('.modal, #layoutPanel'))) return;
      var cr = c.getBoundingClientRect(); if (cr.width < 60 || cr.height < 20) return;
      var last = null;
      Array.prototype.forEach.call(c.children, function (x) { if (x.offsetParent && !/layout-/.test(x.className || '')) last = x; });
      if (last && last.getBoundingClientRect().bottom > cr.bottom + 3) {          // A 内容超出卡片底边
        // ★ 2026-10-21「发现问题要自动处理」：一级一级加码 —— ① 去掉卡片固定高度；② 还不行：卡片里写死高度 / 溢出隐藏的子块放开；③ 再不行：卡片改成可滚动（至少内容能看全）
        c.style.height = 'auto'; c.style.maxHeight = 'none';
        var how = '去掉卡片固定高度';
        var still = function () { return last.getBoundingClientRect().bottom > c.getBoundingClientRect().bottom + 3; };
        if (still()) {
          c.style.overflow = 'visible';
          c.querySelectorAll('[style*="height"]').forEach(function (x) { if (!x.closest('.chart-box, canvas, svg, .table-responsive')) { x.style.height = 'auto'; x.style.maxHeight = 'none'; } });
          how = '放开卡片里写死的高度';
        }
        if (still()) { c.style.overflow = 'auto'; c.style.maxHeight = (window.innerHeight * 0.8) + 'px'; how = '卡片改成可滚动'; }
        issues.push({k: 'overflow', b: label(c), fixed: !still() || c.style.overflow === 'auto', how: how});
      }
      Array.prototype.forEach.call(c.children, function (x) {                    // B 文字贴边
        if (!x.offsetParent || SKIP.test(x.className || '') || /^(TABLE|IMG|HR|FORM|UL|OL|SCRIPT|STYLE)$/.test(x.tagName)) return;
        var l = firstTextLeft(x);
        if (l !== Infinity && l - cr.left < 6) {
          x.classList.add('lg-pad');
          var how2 = '补内边距';
          if (firstTextLeft(x) - c.getBoundingClientRect().left < 6) { x.style.setProperty('padding-left', '12px', 'important'); x.style.setProperty('padding-right', '12px', 'important'); how2 = '强制补内边距'; }
          issues.push({k: 'edge', b: label(c), fixed: firstTextLeft(x) - c.getBoundingClientRect().left >= 6, how: how2});
        }
      });
    });
    document.querySelectorAll('.span-tuned').forEach(function (t) {             // C 调过宽度却装不下
      if (!t.offsetParent || t.dataset.span === '12' || t.classList.contains('layout-gap-hint')) return;
      if (t.scrollWidth > t.clientWidth + 4 && !t.querySelector('.table-responsive, .thead-box')) {
        var s = t.dataset.span; t.dataset.span = '12';
        issues.push({k: 'too_narrow', b: label(t) + '（' + s + '/12 → 整行）', fixed: true});
      }
    });
    // ★ 2026-10-09「全部模块都必须做到平整」—— D 表单同一行对齐（CSS 管不到的两种情况，在这里补）：
    //   · 同一行几格的标题行数不同（有的标题长、折成两行）→ 输入框上下错开 → 把这一行的标题补到一样高；
    //   · 表格直接放在卡片里、比卡片宽 → 套一层横向滚动（原来直接撑出卡片右边）。
    document.querySelectorAll('.row').forEach(function (row) {
      if (!row.offsetParent || row.closest('.modal, #layoutPanel, .dropdown-menu')) return;
      var labs = [];
      Array.prototype.forEach.call(row.children, function (c) {
        var lb = c.offsetParent && c.querySelector(':scope > .form-label, :scope > label.form-label, :scope > label:first-child');
        if (lb && lb.nextElementSibling) labs.push(lb);
      });
      if (labs.length < 2) return;
      var lines = {};
      labs.forEach(function (lb) { lb.style.minHeight = ''; var t = Math.round(lb.parentElement.getBoundingClientRect().top / 8); (lines[t] = lines[t] || []).push(lb); });
      Object.keys(lines).forEach(function (k) {
        var g = lines[k]; if (g.length < 2) return;
        var hs = g.map(function (lb) { return lb.getBoundingClientRect().height; }), mx = Math.max.apply(null, hs);
        if (mx - Math.min.apply(null, hs) > 3) {
          g.forEach(function (lb) { lb.style.minHeight = mx + 'px'; });
          issues.push({k: 'label_h', b: label(row.closest('.card') || row), fixed: true});
        }
      });
    });
    document.querySelectorAll('.card table').forEach(function (t) {
      if (!t.offsetParent || t.closest('.table-responsive, .lg-wrap-x, .modal')) return;
      for (var a = t.parentElement; a && !a.classList.contains('card'); a = a.parentElement) {
        if (/(auto|scroll|hidden)/.test(getComputedStyle(a).overflowX)) return;
      }
      var c = t.parentElement, card = t.closest('.card');
      if (t.getBoundingClientRect().right > card.getBoundingClientRect().right + 2) {
        var w = document.createElement('div'); w.className = 'lg-wrap-x';
        c.insertBefore(w, t); w.appendChild(t);
        issues.push({k: 'table_overflow', b: label(c.closest('.card') || c), fixed: true});
      }
    });
    return issues;
  }
  function report(issues) {
    if (!window.fetch) return;
    if (!issues.length) {                     // 这一页干净：每个会话每页报一次「正常」，服务器把这页以前没修好的记为已处理
      try { if (sessionStorage.getItem('lg:ok:' + location.pathname)) return; sessionStorage.setItem('lg:ok:' + location.pathname, '1'); } catch (e) { return; }
      fetch('/api/layout_watch', {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({path: location.pathname, issues: []})}).catch(function () {});
      return;
    }
    var sig = location.pathname + '|' + issues.map(function (i) { return i.k + ':' + i.b; }).join(';');
    try { if (sessionStorage.getItem('lg:' + sig)) return; sessionStorage.setItem('lg:' + sig, '1'); } catch (e) {}
    fetch('/api/layout_watch', {
      method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({path: location.pathname + location.search, monitored: !!document.querySelector('.span-tuned'),
                            issues: issues.slice(0, 20)})
    }).catch(function () {});
  }
  // ── 侧栏自动对齐（2026-10-21 现场：「很多侧边栏没有对齐，不管是合并还是不合并都是需要自动对齐，全部检查，同时原先的监控也增加这个设置」）──
  //   一级（单独的模块链接 + 分组标题）图标排一条线、二级（分组里的子项 + 挂进别的组的模块）图标排一条线、同一级图标一样宽（文字也就对齐）。
  //   以 CSS 为准，量出来还有偏差的当场补齐，并作为一条排版问题上报（排版巡检里能看到哪页哪一项歪了）。
  function sbRows() {
    var sb = document.querySelector('.sidebar');
    if (!sb) return {l1: [], l2: []};
    var l1 = [], l2 = [];
    sb.querySelectorAll('.nav-group-header, a.sidebar-link, a.sidebar-sublink').forEach(function (el) {
      if (!el.offsetParent || el.closest('.sidebar-foot')) return;
      var deep = el.classList.contains('sidebar-sublink') || !!el.closest('.nav-attached') || (!!el.closest('.collapse') && !el.classList.contains('nav-group-header'));
      if (el.classList.contains('nav-group-header') && el.closest('.nav-attached')) return;
      (deep ? l2 : l1).push(el);
    });
    return {l1: l1, l2: l2};
  }
  function sbIcon(el) { return el.querySelector(':scope > i:not(.chevron), :scope > span > i:not(.chevron), :scope > img, :scope > span > img'); }
  function sbMode(xs) {
    var c = {}, best = null;
    xs.forEach(function (x) { c[x] = (c[x] || 0) + 1; if (best === null || c[x] > c[best]) best = x; });
    return best;
  }
  function alignSidebar() {
    var issues = [], rows = sbRows();
    [['l1', rows.l1], ['l2', rows.l2]].forEach(function (lv) {
      var items = lv[1].map(function (el) { var ic = sbIcon(el); return ic ? {el: el, ic: ic, x: Math.round(ic.getBoundingClientRect().left), w: Math.round(ic.getBoundingClientRect().width)} : null; })
        .filter(function (o) { return o && o.w > 0; });
      if (items.length < 2) return;
      var tx = sbMode(items.map(function (o) { return o.x; })), tw = sbMode(items.map(function (o) { return o.w; }));
      items.forEach(function (o) {
        var d = tx - o.x;
        if (Math.abs(d) > 1) {
          var pl = parseFloat(getComputedStyle(o.el).paddingLeft) || 0;
          o.el.style.setProperty('padding-left', Math.max(0, pl + d) + 'px', 'important');
          issues.push({k: 'sidebar_align', b: (o.el.innerText || '').trim().split('\n')[0].slice(0, 20) + '（' + (lv[0] === 'l1' ? '一级' : '二级') + ' 偏 ' + (-d) + 'px）', fixed: true});
        }
        if (Math.abs(tw - o.w) > 1) {
          o.ic.style.setProperty('width', tw + 'px', 'important'); o.ic.style.setProperty('min-width', tw + 'px', 'important');
          o.ic.style.setProperty('flex', '0 0 ' + tw + 'px', 'important'); o.ic.style.setProperty('text-align', 'center', 'important');
        }
      });
      // 文字也排一条线：图标和文字之间的空隙各处写法不一样（flex gap / 空格），量文字起点，差多少补在图标右边距上
      var tl = items.map(function (o) { return {o: o, x: sbTextX(o.el, o.ic)}; }).filter(function (t) { return t.x !== null; });
      if (tl.length < 2) return;
      var tt = sbMode(tl.map(function (t) { return t.x; }));
      tl.forEach(function (t) {
        var d = tt - t.x;
        if (Math.abs(d) > 1) {
          var mr = parseFloat(getComputedStyle(t.o.ic).marginRight) || 0;
          t.o.ic.style.setProperty('margin-right', (mr + d) + 'px', 'important');
        }
      });
    });
    return issues;
  }
  function sbTextX(el, ic) {
    var w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, null), n;
    while ((n = w.nextNode())) {
      if (!n.nodeValue.trim() || ic.contains(n) || (n.parentElement && n.parentElement.closest('.chevron, .badge, .dropdown-menu'))) continue;
      var r = document.createRange(); r.selectNodeContents(n);
      var rs = r.getClientRects(); if (!rs.length) continue;
      var lead = n.nodeValue.length - n.nodeValue.replace(/^\s+/, '').length;   // 前导空格不算
      if (lead) { r.setStart(n, lead); rs = r.getClientRects(); if (!rs.length) continue; }
      return Math.round(rs[0].left);
    }
    return null;
  }
  window.otAlignSidebar = alignSidebar;
  document.addEventListener('shown.bs.collapse', function (e) { if (e.target.closest && e.target.closest('.sidebar')) { alignSidebar(); } });
  document.addEventListener('DOMContentLoaded', function () {
    setTimeout(alignSidebar, 50);
    var sb = document.querySelector('.sidebar-nav') || document.querySelector('.sidebar');
    if (sb && window.MutationObserver) { var st = null; new MutationObserver(function () { clearTimeout(st); st = setTimeout(alignSidebar, 80); }).observe(sb, {childList: true, subtree: true}); }
  });
  function run() { stickyHeads(); report(alignSidebar().concat(check())); }
  window.layoutGuard = {run: run, check: check, stickyHeads: stickyHeads};
  window.addEventListener('load', function () { setTimeout(run, 600); });
  var rt = null;
  window.addEventListener('resize', function () { clearTimeout(rt); rt = setTimeout(run, 300); });
  // 顶栏 / 标签栏 / 工具条高度变化（标签多了换行、缩放、窗口变窄）→ 重算
  setBars();
  if (window.ResizeObserver) {
    var _roBars = new ResizeObserver(function () { setBars(); document.documentElement.style.setProperty('--thead-top', theadTop() + 'px'); });
    document.addEventListener('DOMContentLoaded', function () {
      ['.topbar', '#pageTabsBar', '.page-toolbar'].forEach(function (s) { var e = document.querySelector(s); if (e) _roBars.observe(e); });
    });
  }
})();