/* ★ 2026-10-09「其余模块的表单也设置为标准化，如图标、查询、页码都需要一致，全局设置，后面模块都使用这些标准化配置」
 *
 * 全站界面标准件（base.html / layout_embed.html 都引入，一处生效，新模块不用做任何事就跟上）：
 *
 *  ① 按钮标准图标：按钮文字是「新增 / 查询 / 删除 / 编辑 / 导入 / 导出 / 模板 / 刷新 / 重置 / 保存 / 查看 / 复制 / 打印 / 返回 / 下载 / 上传」
 *     这类标准动作时，图标一律换成下面 OT_STD_ICONS 里那一个（没图标的补上）。
 *     各页原来各画各的（新增有 plus / plus-lg / plus-circle / file-earmark-plus，导出有 excel / download…），看着像好几个系统。
 *     个别按钮确实要特殊图标：加 data-std-icon="off"。
 *
 *  ② 列表页码：主列表没有服务端分页（页面上没有 _pager.html 的 .pager-bar）、行数又超过每页条数时，
 *     自动在表格下面加**同一套样式**的页码条（共 N 条 / 第几页 / 首页 上一页 下一页 末页 / 跳转 / 每页条数），
 *     每页条数每人每页记在本机。查询弹窗的「按列筛选」、表头排序之后自动重新分页。
 *     服务端分页仍然用 {% include '_pager.html' %}（大数据量的页面）。
 *     不要分页的表（分组表、带展开行的表）加 data-no-paginate。
 *     ★ 2026-10-12「系统内全部模块涉及到列表的都要有页码，比如路由器监控的告警，多了整个页面会很大」：
 *       不是「主列表」的表（一页里的第二张表、页面脚本后来画出来的表，如路由器监控的告警 / 操作记录 / 连接明细）
 *       加 data-paginate="名字" 就用同一套页码条；表是后画的、整张换掉的也会自动挂上（每张表的每页条数各记各的）。
 *
 *  ③ 查询：全站统一走工具条「查询」弹窗（base.html initPageToolbar，按表头自动生成字段）——
 *     页面上不许再单独摆一个搜索框；排版巡检 tools/layout_sweep.py 会报「std:独立搜索框」。
 */
(function () {
  // ★ 2026-10-12 国外资产页面（body data-ui-lang="en"）分页 / 空表提示用英文
  function T(zh, en) { return document.body && document.body.getAttribute('data-ui-lang') === 'en' ? en : zh; }
  if (window.__otUiStd) { return; }
  window.__otUiStd = true;

  // ---------- ① 标准图标 ----------
  // 顺序有意义：先判更具体的（「下载模板」先于「下载」，「修改密码」不算编辑）
  var RULES = [
    [/^(下载)?(导入)?模板$|^下载模板|^模板下载/, 'bi-file-earmark-arrow-down'],
    [/^(批量)?导入/, 'bi-upload'],
    [/^(批量)?导出/, 'bi-download'],
    [/^(新增|新建|添加|＋新增|\+新增)/, 'bi-plus-lg'],
    [/^(查询|搜索)$/, 'bi-search'],
    [/^(批量)?删除/, 'bi-trash'],
    [/^(编辑|修改)(?!密码|PIN)/, 'bi-pencil-square'],
    [/^刷新$/, 'bi-arrow-clockwise'],
    [/^重置$|^重置筛选|^清空条件/, 'bi-eraser'],
    [/^保存/, 'bi-save'],
    [/^(查看|详情)/, 'bi-eye'],
    [/^复制/, 'bi-clipboard'],
    [/^打印/, 'bi-printer'],
    [/^返回/, 'bi-arrow-left'],
    [/^下载/, 'bi-download'],
    [/^上传/, 'bi-upload']
  ];
  var STD = {};
  RULES.forEach(function (r) { STD[r[0].source] = r[1]; });
  window.OT_STD_ICONS = RULES.map(function (r) { return { re: r[0].source, icon: r[1] }; });

  function label(b) {
    var c = b.cloneNode(true);
    c.querySelectorAll('i, .badge, .spinner-border, .i3d, svg, img, input, select').forEach(function (n) { n.remove(); });
    return (c.textContent || '').replace(/\s+/g, '');
  }
  function skip(b) {
    if (b.dataset.stdIcon === 'off' || b.classList.contains('btn-close') || b.classList.contains('dropdown-toggle-split')) { return true; }
    if (b.closest('#sidebar, .sidebar, .pager-bar, .ot-pager, [data-std-icon="off"], .wgrid, .lang-switch')) { return true; }
    return false;
  }
  window.otStdIconFor = function (b) {
    if (skip(b)) { return null; }
    var t = label(b);
    if (!t || t.length > 10) { return null; }        // 长句子按钮（「从运价带入并保存」）不动
    for (var i = 0; i < RULES.length; i++) { if (RULES[i][0].test(t)) { return RULES[i][1]; } }
    return null;
  };
  function fixBtn(b) {
    var want = window.otStdIconFor(b);
    if (!want) { return; }
    var ic = null;
    for (var k = 0; k < b.children.length; k++) {     // 只认按钮自己的图标（直接子元素），不碰里面徽标
      var ch = b.children[k];
      if (ch.tagName === 'I' && /\bbi-/.test(ch.className)) { ic = ch; break; }
    }
    if (ic) {
      if (ic.classList.contains(want)) { return; }
      ic.className = ic.className.replace(/\bbi-[a-z0-9-]+/g, '').replace(/\s+/g, ' ').trim();
      if (!ic.classList.contains('bi')) { ic.classList.add('bi'); }
      ic.classList.add(want);
    } else {
      ic = document.createElement('i');
      ic.className = 'bi ' + want;
      b.insertBefore(ic, b.firstChild);
      if (b.childNodes[1] && b.childNodes[1].nodeType === 3 && !/^\s/.test(b.childNodes[1].nodeValue)) {
        b.insertBefore(document.createTextNode(' '), b.childNodes[1]);
      }
    }
  }
  function fixIcons(root) {
    (root && root.querySelectorAll ? root : document).querySelectorAll('.btn').forEach(fixBtn);
    if (root && root.classList && root.classList.contains('btn')) { fixBtn(root); }
  }
  window.otStdFixIcons = fixIcons;

  // ---------- ② 列表页码（客户端） ----------
  var PER_OPTS = [20, 50, 100, 200];
  function perKey(t) { return 'ot_pp:' + location.pathname + (t && t.dataset && t.dataset.paginate ? ':' + t.dataset.paginate : ''); }
  function getPer(t) {
    try { var v = parseInt(localStorage.getItem(perKey(t)) || '', 10); if (PER_OPTS.indexOf(v) >= 0) { return v; } } catch (e) {}
    return t && t.dataset && t.dataset.paginate ? 20 : 50;
  }
  function pageable(t) {
    if (!t || t.dataset.noPaginate !== undefined || t.closest('.modal, .wgrid, [data-no-paginate]')) { return false; }
    if (t.tBodies.length !== 1) { return false; }
    var rows = t.tBodies[0].rows;
    for (var i = 0; i < rows.length; i++) {             // 分组 / 展开行 / 合并单元格的表，切页会把一组拆散 → 不分
      var r = rows[i];
      if (r.classList.contains('collapse') || r.classList.contains('group-row') || r.hasAttribute('data-parent') || r.querySelector('td[rowspan]')) { return false; }
    }
    return true;
  }
  function mainTable() {
    var best = null, cols = 0;
    document.querySelectorAll('.content table.table').forEach(function (t) {
      if (t.dataset.noSearch !== undefined || t.dataset.noSort !== undefined) { return; }
      var th = t.tHead; if (!th) { return; }
      var n = th.querySelectorAll('th').length;
      var rr = t.getBoundingClientRect();
      if (rr.width === 0 && t.offsetParent === null) { return; }
      if (n > cols) { cols = n; best = t; }
    });
    return cols >= 3 ? best : null;
  }
  function Pager(t) {
    this.t = t; this.page = 1; this.per = getPer(t); this.explicit = t.dataset.paginate !== undefined;
    var bar = document.createElement('div');
    bar.className = 'd-flex align-items-center justify-content-end gap-2 mt-2 pager-bar ot-pager flex-wrap';
    bar.innerHTML =
      '<div class="text-secondary small me-auto"><span class="op-sum"></span></div>' +
      '<button type="button" class="btn btn-sm btn-outline-secondary op-first" title="' + T('第一页', 'First page') + '">&lt;&lt;</button>' +
      '<button type="button" class="btn btn-sm btn-outline-secondary op-prev" title="' + T('上一页', 'Previous page') + '">&lt;</button>' +
      '<span class="small text-nowrap op-cur"></span>' +
      '<button type="button" class="btn btn-sm btn-outline-secondary op-next" title="' + T('下一页', 'Next page') + '">&gt;</button>' +
      '<button type="button" class="btn btn-sm btn-outline-secondary op-last" title="' + T('最后一页', 'Last page') + '">&gt;&gt;</button>' +
      '<span class="input-group input-group-sm" style="width:130px"><input type="number" min="1" class="form-control form-control-sm op-go" aria-label="' + T('跳到第几页', 'Go to page') + '">' +
      '<button class="btn btn-outline-secondary op-gobtn" type="button">' + T('跳转', 'Go') + '</button></span>' +
      '<select class="form-select form-select-sm op-per" style="width:auto" title="' + T('每页条数', 'Rows per page') + '">' +
      PER_OPTS.map(function (n) { return '<option value="' + n + '">' + T('每页 ' + n + ' 条', n + ' per page') + '</option>'; }).join('') + '</select>';
    var anchor = t.closest('.table-scroll-container, .table-responsive, .nm-tw, [data-pager-anchor]') || t;
    anchor.parentNode.insertBefore(bar, anchor.nextSibling);
    this.bar = bar;
    var self = this, q = function (s) { return bar.querySelector(s); };
    q('.op-per').value = String(this.per);
    q('.op-first').onclick = function () { self.go(1); };
    q('.op-prev').onclick = function () { self.go(self.page - 1); };
    q('.op-next').onclick = function () { self.go(self.page + 1); };
    q('.op-last').onclick = function () { self.go(1e9); };
    q('.op-gobtn').onclick = function () { self.go(parseInt(q('.op-go').value || '1', 10)); };
    q('.op-go').addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); self.go(parseInt(this.value || '1', 10)); } });
    q('.op-per').onchange = function () {
      self.per = parseInt(this.value, 10) || 50;
      try { localStorage.setItem(perKey(self.t), String(self.per)); } catch (e) {}
      self.go(1);
    };
    // 排序（行换顺序）、按列筛选（行 style.display 变）、异步重绘之后都重新分页
    var tm = null;
    this.mo = new MutationObserver(function (ms) {
      // 2026-10-12：分页自己只改行的 class（不在监听范围里），不会触发自己；原来「刚分完页这一刻」来的重绘被丢掉，页脚停在「共 0 条」
      var real = ms.some(function (m) { return m.type === 'childList' || (m.type === 'attributes' && m.attributeName === 'style'); });
      if (!real) { return; }
      clearTimeout(tm); tm = setTimeout(function () { self.render(); }, 30);
    });
    this.mo.observe(t.tBodies[0], { childList: true, attributes: true, attributeFilter: ['style'], subtree: true });
    // 「全选」只选看得见的这一页（以及按列筛选后剩下的行）：各页的全选脚本是 querySelectorAll 全勾，
    //   分页后会把别的页一起勾上 —— 批量删除就删到了看不见的行。全选之后把藏起来的行再取消勾选。
    document.addEventListener('change', function (e) {
      var cb = e.target;
      if (!cb || cb.type !== 'checkbox' || self.fixing) { return; }
      var tr = cb.closest('tr');
      if (tr && tr.parentNode === t.tBodies[0]) { return; }     // 勾的是某一行自己，不管
      setTimeout(function () {
        self.fixing = true;
        Array.prototype.forEach.call(t.tBodies[0].rows, function (r) {
          if (!(r.classList.contains('ot-pg-off') || r.style.display === 'none')) { return; }
          r.querySelectorAll('input[type=checkbox]:checked').forEach(function (x) {
            x.checked = false; x.dispatchEvent(new Event('change', { bubbles: true }));
          });
        });
        self.fixing = false;
      }, 0);
    }, true);
  }
  Pager.prototype.rows = function () {
    // 「被筛掉的行」= 行内 style.display=none（查询弹窗按列筛选就是这么藏的）；分页藏的行只加 .ot-pg-off 类，互不干扰
    return Array.prototype.filter.call(this.t.tBodies[0].rows, function (r) {
      return r.style.display !== 'none' && r.cells.length > 1;
    });
  };
  Pager.prototype.go = function (p) { this.page = p; this.render(); };
  Pager.prototype.render = function () {
    if (!this.explicit && document.querySelector('.pager-bar:not(.ot-pager)')) {   // 页面后来自己画了服务端页码（异步列表）→ 让位，不叠两条
      Array.prototype.forEach.call(this.t.tBodies[0].rows, function (r) { r.classList.remove('ot-pg-off'); });
      this.bar.style.display = 'none'; return;
    }
    this.busy = true;
    var rows = this.rows(), n = rows.length, pages = Math.max(1, Math.ceil(n / this.per));
    if (this.page > pages) { this.page = pages; }
    if (this.page < 1 || isNaN(this.page)) { this.page = 1; }
    var a = (this.page - 1) * this.per, b = a + this.per;
    Array.prototype.forEach.call(this.t.tBodies[0].rows, function (r) { r.classList.remove('ot-pg-off'); });
    rows.forEach(function (r, i) { if (i < a || i >= b) { r.classList.add('ot-pg-off'); } });
    var q = this.bar.querySelector.bind(this.bar);
    q('.op-sum').innerHTML = T('共 <b>' + n + '</b> 条，第 <b>' + this.page + '</b>/<b>' + pages + '</b> 页', 'Total <b>' + n + '</b>, page <b>' + this.page + '</b>/<b>' + pages + '</b>');
    q('.op-cur').innerHTML = T('当前第 <b>' + this.page + '</b> 页，共 ' + pages + ' 页', 'Page <b>' + this.page + '</b> of ' + pages);
    q('.op-go').max = pages; q('.op-go').value = this.page;
    q('.op-first').disabled = q('.op-prev').disabled = this.page <= 1;
    q('.op-next').disabled = q('.op-last').disabled = this.page >= pages;
    // 一页放得下就不显示页码条（和服务端 _pager 一样：少于一页时页面干净）
    this.bar.style.display = n > PER_OPTS[0] || pages > 1 ? '' : 'none';
    var self = this;
    setTimeout(function () { self.busy = false; }, 0);
  };
  function initPager() {
    if (document.querySelector('.pager-bar:not(.ot-pager)')) { return; }      // 页面已有服务端分页（_pager.html）
    var t = mainTable();
    if (!t || t.__otPager || !pageable(t)) { return; }
    if (t.tBodies[0].rows.length <= PER_OPTS[0] && !t.dataset.asyncRows) {
      // 现在行少：先不挂；行是后来异步加载的，等行变多再挂
      if (!t.__otWait) {
        t.__otWait = new MutationObserver(function () {
          if (t.tBodies[0] && t.tBodies[0].rows.length > PER_OPTS[0] && !t.__otPager) { t.__otWait.disconnect(); t.__otPager = new Pager(t); t.__otPager.render(); }
        });
        t.__otWait.observe(t.tBodies[0] || t, { childList: true, subtree: true });
      }
      return;
    }
    t.__otPager = new Pager(t);
    t.__otPager.render();
  }
  window.otStdInitPager = initPager;
  // 显式要分页的表（data-paginate）：现在有的、以后画出来的都挂上同一套页码条
  function paginate(t) {
    if (!t || t.__otPager || t.tagName !== 'TABLE' || t.tBodies.length !== 1 || t.dataset.noPaginate !== undefined) { return; }
    t.__otPager = new Pager(t);
    t.__otPager.render();
  }
  window.otStdPaginate = paginate;
  // 页面上的其它列表表（不是主列表的第二张、第三张……）：行数超过一页（20 行）也自动挂页码条 —— 日志、记录类的表多了不会把页面撑得很长。
  //   录入用的表（在 POST 表单里）、分组 / 展开行的表、data-no-paginate 的不动；主列表仍按上面的规则（可让位给服务端分页）。
  var autoTm = null;
  function scanAuto() {
    clearTimeout(autoTm);
    autoTm = setTimeout(function () {
      var main = mainTable(), i = 0;
      document.querySelectorAll('.content table.table').forEach(function (t) {
        i += 1;
        if (t === main || t.__otPager || t.dataset.noPaginate !== undefined || !t.tHead || t.closest('table table')) { return; }
        var f = t.closest('form'); if (f && (f.getAttribute('method') || 'get').toLowerCase() === 'post') { return; }
        if (!pageable(t) || t.tBodies[0].rows.length <= PER_OPTS[0]) { return; }
        if (!t.dataset.paginate) { t.dataset.paginate = 'auto' + i; }
        paginate(t);
      });
    }, 60);
  }
  window.otStdScanAuto = scanAuto;
  function initExplicit(root) {
    var r = root && root.querySelectorAll ? root : document;
    if (r.matches && r.matches('table[data-paginate]')) { paginate(r); }
    r.querySelectorAll('table[data-paginate]').forEach(paginate);
  }

  // ---------- ④ 空表格统一提示（2026-10-09「页面排版也要标准化」）----------
  //   表格一行都没有 → 一行「暂无数据」（带空状态图标）；有数据但被「查询 → 按列筛选」筛光了 → 「没有符合条件的记录」。
  //   页面自己写了「还没有报价单 ——…」这种说明行（单格合并行）的不动。录入用的表（在 POST 表单里）不加；个别表 data-no-empty 豁免。
  function emptyable(t) {
    if (!t.tHead || t.tBodies.length !== 1 || t.dataset.noEmpty !== undefined) { return false; }
    if (t.closest('.modal, .wgrid, [data-no-empty]')) { return false; }
    var f = t.closest('form'); if (f && (f.getAttribute('method') || 'get').toLowerCase() === 'post') { return false; }
    return t.tHead.querySelectorAll('th').length >= 3;
  }
  function syncEmpty(t) {
    var tb = t.tBodies[0]; if (!tb) { return; }
    var real = [], note = false, er = null;
    Array.prototype.forEach.call(tb.rows, function (r) {
      if (r.classList.contains('ot-empty-row')) { er = r; return; }
      if (r.cells.length > 1) { real.push(r); } else if (r.style.display !== 'none' && (r.textContent || '').trim()) { note = true; }
    });
    var shown = real.filter(function (r) { return r.style.display !== 'none'; }).length;
    var msg = '';
    if (!real.length && !note) { msg = T((window.OT_STD || {}).empty || '暂无数据', 'No data'); } else if (real.length && !shown) { msg = T('没有符合条件的记录（在「查询」里改一下条件或点「重置」）', 'No matching records (change the query or reset)'); }
    if (!msg) { if (er) { er.remove(); } return; }
    if (!er) {
      er = document.createElement('tr'); er.className = 'ot-empty-row';
      er.innerHTML = '<td class="text-center text-secondary py-4"><span class="i3d i3d-empty i3d-lg"></span><i class="bi bi-inbox me-1 ot-empty-ico"></i><span class="ot-empty-t"></span></td>';
      tb.appendChild(er);
    }
    er.cells[0].colSpan = t.tHead.rows[0] ? Array.prototype.reduce.call(t.tHead.rows[0].cells, function (n, c) { return n + (c.colSpan || 1); }, 0) : 1;
    er.querySelector('.ot-empty-t').textContent = msg;
  }
  function initEmpty() {
    document.querySelectorAll('.content table.table').forEach(function (t) {
      if (t.__otEmpty || !emptyable(t)) { return; }
      t.__otEmpty = true;
      syncEmpty(t);
      var tm = null;
      new MutationObserver(function (ms) {
        if (ms.every(function (m) { return m.target.classList && m.target.classList.contains('ot-empty-row') || (m.type === 'childList' && Array.prototype.every.call(m.addedNodes, function (n) { return n.classList && n.classList.contains('ot-empty-row'); }) && Array.prototype.every.call(m.removedNodes, function (n) { return n.classList && n.classList.contains('ot-empty-row'); })); })) { return; }
        clearTimeout(tm); tm = setTimeout(function () { syncEmpty(t); }, 40);
      }).observe(t.tBodies[0], { childList: true, attributes: true, attributeFilter: ['style'], subtree: false });
    });
  }
  window.otStdInitEmpty = initEmpty;

  // ---------- ⑤ 状态颜色（2026-10-21 标准化中心）----------
  //   页面上的状态标签（.badge）文字是标准状态词（草稿 / 审批中 / 待处理 / 已完成 / 已驳回 / 已作废…）→ 一律套标准化中心设的颜色。
  //   各模块原来各配各的（同样「审批中」有蓝有橙有灰），看着像几个系统。不要套色的写 data-std-color="off"。
  var SC = window.OT_STD || {};
  var BG_RE = /^(bg-|text-bg-|text-(primary|secondary|success|danger|warning|info|light|dark)(-emphasis)?$|border-(primary|secondary|success|danger|warning|info|dark)(-subtle)?$)/;
  function stdBadges(root) {
    var st = SC.st || {};
    var r = root && root.querySelectorAll ? root : document;
    var list = r.matches && r.matches('.badge') ? [r] : [];
    r.querySelectorAll('.badge').forEach(function (b) { list.push(b); });
    list.forEach(function (b) {
      if (b.__otSt || b.dataset.stdColor === 'off' || b.closest('[data-std-color="off"], .sidebar, #sidebar')) { return; }
      var w = (b.textContent || '').trim(), c = st[w];
      if (!c) { return; }
      b.__otSt = true;
      Array.prototype.slice.call(b.classList).forEach(function (k) { if (BG_RE.test(k)) { b.classList.remove(k); } });
      b.classList.add('bg-' + c + '-subtle', 'text-' + c + '-emphasis', 'border', 'border-' + c + '-subtle', 'ot-st');
    });
  }
  window.otStdBadges = stdBadges;

  // ---------- ⑥ 表单校验（2026-10-21 标准化中心）----------
  //   提交前按同一套规则查：手机号、邮箱、统一社会信用代码（含校验位）、税号、金额、整数。字段名是 phone / email / tax_no / credit_code…
  //   自动认（规则表在 stdcenter.FIELD_RULES）；其余字段写 data-std="phone"，不要校验写 data-std="off"。空值不查（必填由 required 管）。
  var USCC = '0123456789ABCDEFGHJKLMNPQRTUWXY', USCC_W = [1, 3, 9, 27, 19, 26, 16, 17, 20, 29, 25, 13, 8, 24, 10, 30, 28];
  function usccOk(c) {
    c = (c || '').trim().toUpperCase();
    if (c.length !== 18) { return false; }
    var s = 0;
    for (var i = 0; i < 17; i++) { var x = USCC.indexOf(c[i]); if (x < 0) { return false; } s += x * USCC_W[i]; }
    return USCC.indexOf(c[17]) >= 0 && USCC[(31 - s % 31) % 31] === c[17];
  }
  function phoneOk(v) {
    var d = v.replace(/\D/g, '');
    if (!/^[+\d][\d\s\-()]*$/.test(v)) { return false; }
    if (v.charAt(0) === '+') { return d.length >= 6 && d.length <= 20; }
    if (d.charAt(0) === '1' && !/[\s\-()]/.test(v)) { return d.length === 11; }
    return d.length >= 6 && d.length <= 20;
  }
  var VR = {
    email: function (v) { return /^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$/.test(v); },
    phone: phoneOk, uscc: usccOk,
    tax_no: function (v) { return /^[0-9A-Z]{15}$|^[0-9A-Z]{17,18}$|^[0-9A-Z]{20}$/.test(v.toUpperCase()); },
    money: function (v) { return /^-?\d{1,3}(,\d{3})*(\.\d{1,2})?$|^-?\d+(\.\d{1,2})?$/.test(v); },
    int: function (v) { return /^-?\d+$/.test(v); }
  };
  function ruleOf(el) {
    if (el.dataset.std) { return el.dataset.std; }
    if (/^(hidden|checkbox|radio|file|submit|button|password)$/i.test(el.type || '')) { return ''; }
    return (SC.fields || {})[el.name] || (el.type === 'email' ? 'email' : '');
  }
  function checkForm(f) {
    var bad = [];
    f.querySelectorAll('input, textarea').forEach(function (el) {
      if (el.disabled || el.closest('[data-std="off"]')) { return; }
      var rule = ruleOf(el), v = (el.value || '').trim();
      el.classList.remove('ot-std-bad');
      if (!rule || rule === 'off' || !v || !VR[rule] || VR[rule](v)) { return; }
      el.classList.add('is-invalid', 'ot-std-bad');
      var lab = '';
      var l = el.id && f.querySelector('label[for="' + el.id + '"]');
      if (l) { lab = l.textContent.trim(); } else if (el.closest('.mb-2, .mb-3, .col, [class*="col-"]')) {
        var l2 = el.closest('.mb-2, .mb-3, .col, [class*="col-"]').querySelector('label'); if (l2) { lab = l2.textContent.trim(); }
      }
      bad.push({ el: el, lab: (lab || el.placeholder || el.name).replace(/\s*\*\s*$/, ''), msg: (SC.msgs || {})[rule] || '格式不对' });
    });
    return bad;
  }
  window.otStdCheckForm = checkForm;
  window.addEventListener('submit', function (e) {
    var f = e.target;
    if (!SC.validate || !f || f.tagName !== 'FORM' || f.dataset.std === 'off') { return; }
    var bad = checkForm(f);
    if (!bad.length) { return; }
    e.preventDefault(); e.stopPropagation();
    try { bad[0].el.focus(); } catch (x) {}
    if (window.otFieldTip) { window.otFieldTip(bad[0].el, bad[0].lab + '：' + bad[0].msg + ' —— 怎么填：'); }
    var html = bad.map(function (b) { return '· ' + b.lab + '：' + b.msg; }).join('\n');
    if (window.otAlert) { window.otAlert('有 ' + bad.length + ' 项格式不对，改好再提交：\n' + html); }
  }, true);
  document.addEventListener('input', function (e) {
    var el = e.target;
    if (el && el.classList && el.classList.contains('ot-std-bad')) { el.classList.remove('is-invalid', 'ot-std-bad'); }
  }, true);


  // ---------- ⑦ 说明 / 提示收进 ⓘ（2026-10-21 标准化中心「页面提示与排版」）----------
  //   现场：「i 的信息后面可以设置隐藏起来，用户需要看点击 i 即可展示出来」→ 再要求：「类似这些提示全部做成 i 的提示，用户点击弹出显示，提示太长了
  //   系统自动判断时间弹窗久点；如果用户填写错误，系统自动弹窗告知如何填写；这个 i 也需要做到智能提醒；原先提示在哪里 i 就放在旁边」。
  //   ① 以 ⓘ 开头的说明、表单下面的说明（.form-text）、灰色 / 橙色 / 红色的小字说明（一句话以上）→ 收成一个 ⓘ，放在原来那句话所属的标签 / 标题旁边；
  //   ② 点 ⓘ（或鼠标停上去）弹出说明，按字数自动定停留时间（4–25 秒，鼠标移上去不消失），点别处 / Esc 关；红 / 橙色说明的 ⓘ 也是红 / 橙色；
  //   ③ 智能提醒：填错（提交时校验没过 / 浏览器判定不合格）→ 自动弹出这一项的说明；第一次点进一个空着的、带说明的输入框 → 自动提示一次。
  //   不收：标题、按钮、表格单元格、徽章、报错反馈（invalid-feedback）、会被页面脚本改写的状态文字（带 id）。单个不想收写 data-tip="keep"。
  //   ★ 2026-10-22 现场（截图：系统提示弹窗里的话被收成了一个 ⓘ）：「原先说的只是针对模块下面有一些小字体才需要做到 i 显示，弹窗都是给人看的…
  //     全部更改过来，弹窗还是按照原先标准化执行」→ 一切弹窗（系统提示 / 确认 / 输入 / 选择、otPanel、Bootstrap .modal、toast）里面一律不收，
  //     在弹窗里打开的嵌入页（layout_embed，body.embed-body）也不收；只收页面模块下面的小字说明。
  var TIP_ICO = 'i.bi-info-circle, i.bi-info-circle-fill, i.bi-question-circle';
  var DLG_SKIP = '.modal, .modal-dialog, .modal-content, [role="dialog"], [aria-modal="true"], .ot-panel, .toast, #otToastBox, .offcanvas, .popover';   // 弹窗里不收
  var TIP_SKIP = DLG_SKIP + ', button, a, label.btn, th, td, h1, h2, h3, h4, h5, h6, .modal-header, .badge, .nav, .dropdown-menu, select, option, '
    + '.alert-warning, .alert-danger, .warn, .bad, [data-tip="keep"], .ot-tip-btn, .ot-tip-pop, .sidebar, .page-toolbar, .invalid-feedback';
  var HINT_SEL = '.form-text, small.text-secondary, .small.text-secondary, small.text-muted, .small.text-muted, .text-warning.small, small.text-warning, '
    + '.small.text-warning-emphasis, small.text-warning-emphasis, .small.text-danger, small.text-danger, .form-hint';
  var HINT_SKIP = DLG_SKIP + ', table, thead, tbody, tr, th, td, .page-toolbar, .nav, .sidebar, .badge, .dropdown-menu, .modal-footer, .ot-tip, .ot-tip-pop, .ot-tip-btn, '
    + '[data-tip="keep"], .empty-state, .invalid-feedback, .valid-feedback, .toast, #otToastBox, .cl-wrap, .cl-side, .sv-gc, .stat-card, .cockpit-grid, .ot-flat, .card-footer, .pagination, .list-group, '
    + '.pager-bar, .ot-pager, [data-must-show], .ot-bulk-bar';   // ★ 2026-10-24「页脚应该展示出来，有些必须展示的需要判断不能隐藏，也不能使用 ⓘ」：页码条一律不收
  // ★ 2026-10-24 必须展示的数据（共 N 条 / 第 x/y 页 / 每页 N 条 / 合计 / 小计 / 已选 N 条 / 余额…）不是说明，判断出来就不收进 ⓘ
  var MUST_SHOW_RE = /共\s*\d[\d,]*\s*(条|项|个|笔|页|人|台|张)|第\s*\d+\s*\/\s*\d+\s*页|每页\s*\d+|合计|小计|总计|已选\s*\d+|余额|Total\s+\d|page\s+\d+\s*\/|per page/i;
  function tipSev(el) {
    var c = (el.className || '') + ' ' + ((el.closest && el.closest('.text-danger, .text-warning, .text-warning-emphasis')) ? el.closest('.text-danger, .text-warning, .text-warning-emphasis').className : '');
    return /text-danger/.test(c) ? 'danger' : (/text-warning/.test(c) ? 'warning' : 'info');
  }
  function tipBtn(sev) {
    var btn = document.createElement('button'); btn.type = 'button'; btn.className = 'ot-tip-btn ot-tip-' + (sev || 'info');
    btn.setAttribute('aria-label', '说明'); btn.innerHTML = '<i class="bi bi-' + (sev === 'danger' ? 'exclamation-circle' : (sev === 'warning' ? 'exclamation-circle' : 'info-circle')) + '"></i>';
    btn._tipBodies = [];
    btn.addEventListener('click', function (e) {
      e.preventDefault(); e.stopPropagation();
      if (tipCur && tipCur.btn === btn && !tipCur.hover) { tipHide(); return; }   // 点开的再点一下 = 关
      tipShow(btn);                                                               // 鼠标停上去弹的，点一下 = 钉住（按字数停留）
    });
    btn.addEventListener('mouseenter', function () { if (!tipCur || tipCur.btn !== btn) { tipShow(btn, {hover: true}); } });
    return btn;
  }
  var tipCur = null;
  function tipHide() {
    if (!tipCur) { return; }
    clearTimeout(tipCur.tm); tipCur.pop.remove(); tipCur.btn.classList.remove('on'); tipCur = null;
  }
  function tipText(btn) {
    return btn._tipBodies.map(function (b) { return b.innerHTML; }).filter(function (h) { return h && h.replace(/<[^>]+>/g, '').trim(); }).join('<hr class="my-1">');
  }
  function tipShow(btn, o) {
    o = o || {};
    var html = tipText(btn);
    if (!html) { return; }
    tipHide();
    var pop = document.createElement('div');
    pop.className = 'ot-tip-pop ot-tip-pop-' + (btn.dataset.sev || 'info');
    pop.innerHTML = (o.prefix ? '<div class="ot-tip-pre">' + o.prefix + '</div>' : '') + '<div>' + html + '</div>';
    pop.style.zIndex = String((window.otTopZ ? window.otTopZ() : 1055) + 20);
    document.body.appendChild(pop);
    var r = btn.getBoundingClientRect(), pw = pop.offsetWidth, ph = pop.offsetHeight;
    var left = Math.min(Math.max(8, r.left + r.width / 2 - 24), window.innerWidth - pw - 8);
    var top = r.bottom + 8;
    if (top + ph > window.innerHeight - 8 && r.top - ph - 8 > 8) { top = r.top - ph - 8; pop.classList.add('up'); }
    pop.style.left = left + 'px'; pop.style.top = top + 'px';
    pop.style.setProperty('--ax', Math.max(12, Math.min(pw - 12, r.left + r.width / 2 - left)) + 'px');
    btn.classList.add('on');
    var len = pop.textContent.length;
    var dur = Math.min(25000, Math.max(4000, 2500 + len * 70)) + (o.prefix ? 2000 : 0);   // 字多停久点
    tipCur = {btn: btn, pop: pop, tm: setTimeout(tipHide, dur), dur: dur, hover: !!o.hover};
    pop.addEventListener('mouseenter', function () { if (tipCur && tipCur.pop === pop) { clearTimeout(tipCur.tm); } });
    pop.addEventListener('mouseleave', function () { if (tipCur && tipCur.pop === pop) { tipCur.tm = setTimeout(tipHide, 1500); } });
    if (o.hover) {                                            // 鼠标停上去打开的：移开就收（点开的才按时间停留）
      var lv = function () { setTimeout(function () { if (tipCur && tipCur.pop === pop && tipCur.hover && !pop.matches(':hover') && !btn.matches(':hover')) { tipHide(); } }, 350); };
      btn.addEventListener('mouseleave', lv, {once: true});
      pop.addEventListener('mouseleave', lv);
    }
  }
  window.otTipShow = tipShow;
  document.addEventListener('click', function (e) { if (tipCur && !e.target.closest('.ot-tip-pop, .ot-tip-btn')) { tipHide(); } }, true);
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') { tipHide(); } });
  window.addEventListener('scroll', function () { if (tipCur) { tipHide(); } }, {passive: true, capture: true});
  function attachTip(anchor, body, sev, place) {
    // 同一个标签 / 标题上的几句说明合进一个 ⓘ
    var btn = anchor.querySelector(':scope > .ot-tip-btn');
    if (!btn) {
      btn = tipBtn(sev); btn.dataset.sev = sev;
      if (place === 'before') { anchor.parentNode.insertBefore(btn, anchor); } else { anchor.appendChild(btn); }
    } else if (sev === 'danger' || (sev === 'warning' && btn.dataset.sev === 'info')) {
      btn.dataset.sev = sev; btn.className = 'ot-tip-btn ot-tip-' + sev;
    }
    btn._tipBodies.push(body);
    return btn;
  }
  // ① 以 ⓘ 开头的说明（原来的写法）：图标变按钮，文字收进去
  function tipFold(ic) {
    var p = ic.parentElement;
    if (!p || p.querySelector(':scope > .ot-tip-btn') || ic.closest(TIP_SKIP) || p.closest(TIP_SKIP)) { return; }   // 页面重写过内容（innerHTML）会重新收
    for (var n = p.firstChild; n && n !== ic; n = n.nextSibling) {       // ⓘ 必须在最前面（前面只有空白）
      if (n.nodeType === 1 || (n.nodeType === 3 && n.nodeValue.trim())) { return; }
    }
    var txt = (p.textContent || '').replace(/\s+/g, ' ').trim();
    if (txt.length < 14 || p.querySelector('input, select, textarea, button, .btn, form, table')) { return; }
    var body = document.createElement('span'); body.className = 'ot-tip-body';
    while (ic.nextSibling) { body.appendChild(ic.nextSibling); }
    ic.remove();
    p.appendChild(body);
    p.classList.add('ot-tip');
    attachTip(p, body, tipSev(p), 'in').classList.add('ot-tip-lead');
  }
  // ② 表单说明 / 小字说明：收成 ⓘ 放到它所属的标签 / 标题旁边
  function hintAnchor(el) {
    var box = el.parentElement;
    for (var i = 0; i < 3 && box && box !== document.body; i++) {
      var lab = null;
      Array.prototype.some.call(box.children, function (c) {
        if (c === el || c.contains(el)) { return true; }                 // 只认说明前面的标签
        if (c.matches('label, .form-label, legend') && !c.matches('.btn, .form-check-label')) { lab = c; }
        else if (c.matches('b, strong, h5, h6, .fw-semibold, .fw-bold, .card-header, .sec-title')) { lab = c.matches('.card-header') ? (c.querySelector('b, strong, .fw-semibold') || c) : c; }
        return false;
      });
      if (lab) { return lab; }
      if (box.matches('.card-body, .modal-body, form, .card, .row')) { break; }
      box = box.parentElement;
    }
    var prev = el.previousElementSibling;
    if (prev && !prev.matches('input, select, textarea, .btn, button, .input-group, .form-check, br') && prev.textContent.trim().length && prev.textContent.trim().length < 60) { return prev; }
    return null;
  }
  function hintFold(el) {
    if (el.__otHint || el.closest(HINT_SKIP) || el.querySelector('input, select, textarea, button, .btn, table, img, canvas, [id]') || el.id) { return; }
    if (el.parentElement && el.parentElement.closest('.ot-tip-body')) { return; }
    var txt = (el.textContent || '').replace(/\s+/g, ' ').trim();
    if (MUST_SHOW_RE.test(txt) && txt.length < 80) { el.__otHint = true; return; }      // 页码 / 合计这类必须看得到的数据：不收
    if (txt.length < 24 || !/[，。；：（！？、—]|，|。/.test(txt)) { return; }   // 一句完整的话才算说明（「更新于 …」「Key ···34fcea」这类数据不收）
    el.__otHint = true;
    var sev = tipSev(el), anchor = hintAnchor(el);
    if (!anchor) {                                            // 卡片 / 弹窗正文最上面的说明 → ⓘ 放到卡片标题 / 弹窗标题旁边，不单独占一行
      var top = el, first = true;
      while (top.parentElement && !top.parentElement.matches('.card-body, .modal-body')) {
        if (top.previousElementSibling && top.previousElementSibling.textContent.trim()) { first = false; }
        top = top.parentElement;
        if (top === document.body) { first = false; break; }
      }
      if (first && top.previousElementSibling && top.previousElementSibling.textContent.trim()) { first = false; }
      var shell = first && top.parentElement ? top.parentElement.closest('.card, .modal-content') : null;
      var head = shell ? shell.querySelector(':scope > .card-header, :scope > .modal-header') : null;
      if (head) { anchor = head.querySelector('b, strong, .fw-semibold, .modal-title, h5, h6') || head; }
    }
    var body = document.createElement('div'); body.className = 'ot-tip-body ot-hint-body';
    el.parentNode.insertBefore(body, el); body.appendChild(el);
    if (anchor) { attachTip(anchor, body, sev, 'in'); }
    else {
      var holder = document.createElement('span'); holder.className = 'ot-tip-holder';
      body.parentNode.insertBefore(holder, body);
      attachTip(holder, body, sev, 'in');
    }
  }
  function foldTips(root) {
    if (!SC.tip_fold) { return; }
    if (document.body && document.body.classList.contains('embed-body')) { return; }      // 弹窗里打开的嵌入页：照原样显示
    if (root && root.closest && root.closest(DLG_SKIP)) { return; }
    var r = root && root.querySelectorAll ? root : document;
    if (r.matches && r.matches(TIP_ICO)) { tipFold(r); return; }
    r.querySelectorAll(TIP_ICO).forEach(tipFold);
    var scope = r === document ? (document.querySelector('.content') || document.body) : r;
    if (scope.closest && scope.closest('.sidebar')) { return; }
    var list = [];
    if (scope.matches && scope.matches(HINT_SEL)) { list.push(scope); }
    scope.querySelectorAll(HINT_SEL).forEach(function (x) { list.push(x); });
    list.forEach(hintFold);
  }
  window.otFoldTips = foldTips;
  ['shown.bs.tab', 'shown.bs.collapse'].forEach(function (ev) { document.addEventListener(ev, function (e) { foldTips(e.target); }); });
  // ③ 智能提醒：填错了自动弹出这一项的说明；第一次点进空着的、带说明的输入框提示一次
  function fieldTip(el) {
    var box = el.closest('.col, [class*="col-"], .mb-2, .mb-3, .form-group, td, .input-group') || el.parentElement;
    for (var i = 0; i < 3 && box; i++) {
      var b = box.querySelector('.ot-tip-btn');
      if (b) { return b; }
      if (box.matches('form, .card-body, .modal-body')) { break; }
      box = box.parentElement;
    }
    return null;
  }
  window.otFieldTip = function (el, prefix) { var b = fieldTip(el); if (b) { tipShow(b, {prefix: prefix || '这一项没填对，怎么填：'}); return true; } return false; };
  document.addEventListener('invalid', function (e) {
    var el = e.target; if (!el || !el.closest) { return; }
    if (el.__otInvTm) { return; }
    el.__otInvTm = setTimeout(function () { el.__otInvTm = null; }, 800);
    setTimeout(function () { window.otFieldTip(el, (el.validationMessage ? el.validationMessage + ' —— ' : '') + '怎么填：'); }, 60);
  }, true);
  document.addEventListener('focusin', function (e) {
    var el = e.target;
    if (!el || !el.matches || !el.matches('input:not([type=hidden]):not([type=checkbox]):not([type=radio]), textarea, select') || el.__otTipSeen || (el.value || '').trim()) { return; }
    el.__otTipSeen = true;
    var b = fieldTip(el);
    if (b && !tipCur) { tipShow(b, {hover: false}); }
  });


  // ---------- ⑧ 能一行就一行：报表查询条平铺（2026-10-21 标准化中心「页面提示与排版」）----------
  //   现场：「询盘分析这两个模块是可以合并，查询时间应该是可以平铺，其余模块也检查」「能够一行显示就不要分开两行，分开两行太乱了」。
  //   报表 / 分析页常见写法：一张卡「本年 / 上年…预设按钮 + 下面一行（标签在上）日期表单」，再一张卡「查看维度」。
  //   自动：日期表单改成标签在左、和预设按钮排同一行；紧跟着的「维度」卡并进同一条。不想动的表单写 data-flat="off"。
  function flatBars(root) {
    if (!SC.flat) { return; }
    var r = root && root.querySelectorAll ? root : document;
    r.querySelectorAll('form.row.align-items-end').forEach(function (f) {
      if (f.__otFlat || f.dataset.flat === 'off' || (f.getAttribute('method') || 'get').toLowerCase() !== 'get') { return; }
      if (f.closest('.modal, .page-toolbar, table, .offcanvas, .dropdown-menu') || f.querySelector('input[type=file], textarea')) { return; }
      var host = f.parentElement;
      if (!host || !host.classList.contains('card-body')) { return; }
      f.__otFlat = true;
      f.classList.add('ot-flat-auto');
      host.classList.add('ot-flat-host');
      var card = host.closest('.card'), nx = card && card.nextElementSibling;
      if (nx && nx.classList.contains('card') && !nx.dataset.flat && nx.children.length === 1 && nx.firstElementChild.classList.contains('card-body')) {
        var b2 = nx.firstElementChild;
        var plain = !b2.querySelector('table, form, canvas, input, select, textarea, .chart-box') && b2.querySelectorAll('a.btn').length >= 2;
        if (plain) {
          var sep = document.createElement('span'); sep.className = 'vr'; host.appendChild(sep);
          while (b2.firstChild) { host.appendChild(b2.firstChild); }
          nx.style.display = 'none';
          if (card.classList.contains('mb-3') || nx.classList.contains('mb-3')) { card.classList.add('mb-3'); }
        }
      }
    });
  }
  window.otFlatBars = flatBars;


  // ---------- ⑨ 设置页顶部分类标签统一成彩色胶囊（2026-10-21 现场：「原先提交的基础设置的抬头，也按照 AI 智能体的这个显示，居然没有做」）----------
  //   设置类页面（.set-page）顶上那排 nav-tabs → 和「AI 智能体设置」一样的 .sec-pills：每类一个颜色、前面一道色条、选中淡淡染色。
  var SEC_COLORS = ['#2563eb', '#ea580c', '#0d9488', '#7c3aed', '#db2777', '#0891b2', '#16a34a', '#ca8a04', '#dc2626', '#64748b'];
  // ⑩ 内容自适应（2026-10-22 标准化）：带 data-autofit 的固定高度区块，内容少就放大填满、差一点放不下就缩小放下，差太多才滚动；
  //    里面带 data-autofit-grow 的元素（如走势图）优先拉高填空。首页小组件由 widgets.js 自己调同一套逻辑（otWgFit）。
  window.otAutoFit = function (box) {
    if (!box || box.__fitting) { return; }
    if (window.otWgFit && box.closest('.wg')) { return window.otWgFit(box); }
    box.__fitting = true;
    try {
      var w = box.firstElementChild;
      if (!w || !w.classList.contains('ot-fit') || box.children.length > 1) {
        w = document.createElement('div'); w.className = 'ot-fit';
        while (box.firstChild) { w.appendChild(box.firstChild); }
        box.appendChild(w);
      }
      w.style.zoom = 1;
      var H = box.clientHeight; if (H < 24) { return; }
      var max = parseFloat(box.dataset.autofitMax || '1.5'), min = parseFloat(box.dataset.autofitMin || '0.72');
      var fits = function (z) { w.style.zoom = z; return w.getBoundingClientRect().height <= H + 0.5 && w.scrollWidth <= w.clientWidth + 1; };
      var lo, hi, i, m;
      if (fits(1)) { if (!fits(1.08)) { w.style.zoom = 1; return; } lo = 1.08; hi = max; for (i = 0; i < 7; i++) { m = (lo + hi) / 2; if (fits(m)) { lo = m; } else { hi = m; } } w.style.zoom = lo; return; }
      if (!fits(min)) { w.style.zoom = 1; return; }
      lo = min; hi = 1; for (i = 0; i < 7; i++) { m = (lo + hi) / 2; if (fits(m)) { lo = m; } else { hi = m; } } w.style.zoom = lo;
    } finally { box.__fitting = false; }
  };
  function autoFitAll() {
    document.querySelectorAll('[data-autofit]').forEach(function (b) {
      if (b.__afw) { return; } b.__afw = true;
      var t = 0, sch = function () { if (t) { return; } t = requestAnimationFrame(function () { t = 0; window.otAutoFit(b); }); };
      if (window.ResizeObserver) { new ResizeObserver(sch).observe(b); }
      new MutationObserver(function () { if (!b.__fitting) { sch(); } }).observe(b, { childList: true, subtree: true, characterData: true });
      sch();
    });
  }
  function secPills() {
    var c = document.querySelector('.content.set-page'); if (!c) { return; }
    var ul = null;
    Array.prototype.some.call(c.children, function (x) {
      if (x.matches && x.matches('ul.nav.nav-tabs')) { ul = x; return true; }
      if (x.matches && x.matches('.card, table, form')) { return true; }
      return false;
    });
    if (!ul || ul.__otSec) { return; }
    ul.__otSec = true;
    ul.classList.remove('nav-tabs'); ul.classList.add('nav-pills', 'sec-pills');
    var i = 0;
    ul.querySelectorAll(':scope > .nav-item > .nav-link').forEach(function (a) {
      if (!a.style.getPropertyValue('--sec-c')) { a.style.setProperty('--sec-c', SEC_COLORS[i % SEC_COLORS.length]); }
      a.classList.add('py-1'); i++;
    });
  }

  function settled() {                     // ★ 2026-10-23 正文排好再露出来（见 base.html 的 ot-settle）
    var h = document.documentElement;
    if (!h.classList.contains('ot-settle')) { return; }
    requestAnimationFrame(function () { requestAnimationFrame(function () { h.classList.remove('ot-settle'); }); });
  }
  function boot() {
    try { boot0(); } finally { settled(); }
  }
  function boot0() {
    fixIcons(document);
    initPager();
    initExplicit(document);
    scanAuto();
    initEmpty();
    stdBadges(document);
    secPills();
    foldTips(document);
    flatBars(document);
    autoFitAll();
    var tm = null, q = [];
    new MutationObserver(function (ms) {
      ms.forEach(function (m) { m.addedNodes && m.addedNodes.forEach(function (n) { if (n.nodeType === 1) { q.push(n); } }); });
      clearTimeout(tm);
      tm = setTimeout(function () { var list = q; q = []; list.forEach(function (n) { if (n.isConnected) { fixIcons(n); initExplicit(n); stdBadges(n); foldTips(n); } }); if (list.length) { scanAuto(); } }, 20);
    }).observe(document.body, { childList: true, subtree: true });
  }
  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', function () { setTimeout(boot, 0); }); } else { setTimeout(boot, 0); }
})();
