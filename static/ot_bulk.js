/* ★ 2026-10-24 标准化「表格全选 + 批量操作（和表头做在一起）」
 * 现场：「我的待办很多是审批完成的、有些是提示，需要加上全选框，这个全选框放进标准化里面跟抬头做到一起去」。
 *
 * 用法（新页面只写属性，不写脚本）：
 *   <table data-bulk="/xxx/bulk" data-bulk-actions='[{"act":"done","label":"完成","icon":"bi-check-lg","cls":"success"},
 *                                                   {"act":"ignore","label":"忽略","confirm":"把选中的 {n} 条标记为忽略？"}]'>
 *   每行 <tr data-id="主键">（没有 data-id 的行不给勾选框，如「暂无数据」）
 * 效果：
 *   · 表头最左边一列是「全选」框，每行一个勾选框；按住 Shift 点可以连选一段
 *   · 勾了之后表头这一行原地变成批量操作条：☑ 已选 N 条 ·［完成］［忽略］… ·［取消选择］—— 不另起一条工具栏
 *   · 全选只选这一页看得见的行（分页 / 查询筛掉的不选）
 *   · 点操作 → （需要时）系统确认弹窗 → 后台 POST JSON {ids:[…], act:"…"}，回 {ok, msg} → 系统提示框告诉做了什么 → 刷新列表
 * 后台约定：只处理当前用户有权处理的那些，回 msg 写「已完成 12 条（2 条不是你的，没动）」这样的结果。 */
(function () {
  if (window.__otBulk) { return; }
  window.__otBulk = true;

  function hidden(tr) { return tr.style.display === 'none' || tr.classList.contains('ot-pg-off') || tr.offsetParent === null; }

  function init(t) {
    if (!t || t.__otBulk) { return; }
    var hr = t.tHead && t.tHead.rows[0];
    if (!hr || !t.tBodies[0]) { return; }
    t.__otBulk = true;
    var acts = [];
    try { acts = JSON.parse(t.getAttribute('data-bulk-actions') || '[]'); } catch (e) { acts = []; }
    var url = t.getAttribute('data-bulk');

    var th = document.createElement('th');
    th.className = 'ot-bulk-th';
    th.setAttribute('data-no-sort', '1');
    th.innerHTML = '<input type="checkbox" class="form-check-input ot-bulk-all" title="全选（只选这一页看得见的）" aria-label="全选">';
    hr.insertBefore(th, hr.firstChild);
    Array.prototype.forEach.call(t.tBodies[0].rows, function (tr) {
      if (tr.getAttribute('data-id')) {
        var td = document.createElement('td');
        td.className = 'ot-bulk-td';
        td.innerHTML = '<input type="checkbox" class="form-check-input ot-bulk-one" aria-label="选择这一行">';
        tr.insertBefore(td, tr.firstChild);
      } else {
        var c0 = tr.cells[0];
        if (c0 && c0.colSpan > 1) { c0.colSpan += 1; } else { tr.insertBefore(document.createElement('td'), tr.firstChild); }
      }
    });

    var bar = document.createElement('tr');
    bar.className = 'ot-bulk-bar';
    bar.style.display = 'none';
    var cell = document.createElement('th');
    cell.colSpan = 1000;                                   // 占满整行（列设置 / 冻结列后来加的列也盖住）
    cell.innerHTML = '<div class="ot-bulk-in"><input type="checkbox" class="form-check-input ot-bulk-all2" checked title="全选 / 全不选">'
      + '<span class="ot-bulk-n">已选 <b>0</b> 条</span>'
      + acts.map(function (a, i) {
        return '<button type="button" class="btn btn-sm btn-' + (a.cls ? 'outline-' + a.cls : 'outline-secondary') + ' ot-bulk-act" data-i="' + i + '">'
          + (a.icon ? '<i class="bi ' + a.icon + '"></i> ' : '') + String(a.label).replace(/</g, '&lt;') + '</button>';
      }).join('')
      + '<button type="button" class="btn btn-sm btn-link ot-bulk-clear">取消选择</button></div>';
    bar.appendChild(cell);
    t.tHead.appendChild(bar);

    var all = th.querySelector('.ot-bulk-all'), all2 = cell.querySelector('.ot-bulk-all2');
    function boxes() { return Array.prototype.slice.call(t.tBodies[0].querySelectorAll('.ot-bulk-one')); }
    function picked() { return boxes().filter(function (b) { return b.checked && !hidden(b.closest('tr')); }); }
    function refresh() {
      var vis = boxes().filter(function (b) { return !hidden(b.closest('tr')); });
      boxes().forEach(function (b) { if (b.checked && hidden(b.closest('tr'))) { b.checked = false; } b.closest('tr').classList.toggle('ot-bulk-on', b.checked); });
      var n = picked().length;
      all.checked = all2.checked = n > 0 && n === vis.length;
      all.indeterminate = all2.indeterminate = n > 0 && n < vis.length;
      cell.querySelector('.ot-bulk-n b').textContent = n;
      bar.style.display = n ? '' : 'none';
      hr.style.display = n ? 'none' : '';               // 表头原地变成批量操作条
    }
    function setAll(on) { boxes().forEach(function (b) { b.checked = on && !hidden(b.closest('tr')); }); refresh(); }
    all.addEventListener('change', function () { setAll(all.checked); });
    all2.addEventListener('change', function () { setAll(all2.checked); });
    cell.querySelector('.ot-bulk-clear').addEventListener('click', function () { setAll(false); });
    var last = null;
    t.tBodies[0].addEventListener('click', function (e) {
      var b = e.target.closest && e.target.closest('.ot-bulk-one');
      if (!b) { return; }
      if (e.shiftKey && last && last !== b) {               // Shift 连选
        var list = boxes().filter(function (x) { return !hidden(x.closest('tr')); }), i1 = list.indexOf(last), i2 = list.indexOf(b);
        if (i1 >= 0 && i2 >= 0) { list.slice(Math.min(i1, i2), Math.max(i1, i2) + 1).forEach(function (x) { x.checked = b.checked; }); }
      }
      last = b;
      setTimeout(refresh, 0);
    });
    cell.addEventListener('click', function (e) {
      var btn = e.target.closest && e.target.closest('.ot-bulk-act');
      if (!btn) { return; }
      var a = acts[+btn.getAttribute('data-i')], ids = picked().map(function (b) { return b.closest('tr').getAttribute('data-id'); });
      if (!a || !ids.length) { return; }
      var ask = a.confirm ? window.otConfirm(String(a.confirm).replace('{n}', ids.length), a.label) : Promise.resolve(true);
      ask.then(function (ok) {
        if (!ok) { return; }
        btn.disabled = true;
        fetch(url, { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
                     body: JSON.stringify({ ids: ids, act: a.act }) })
          .then(function (r) { return r.json(); })
          .then(function (d) {
            btn.disabled = false;
            (window.otAlert ? window.otAlert(d.msg || d.error || (d.ok ? '已处理' : '没处理成功'), d.ok ? a.label : '没处理成功') : Promise.resolve())
              .then(function () { if (d.ok) { location.reload(); } });
          })
          .catch(function () { btn.disabled = false; if (window.otAlert) { window.otAlert('网络出错，没处理成功，请重试', a.label); } });
      });
    });
    // 分页 / 查询把行藏起来后，选中数跟着变
    new MutationObserver(function () { refresh(); }).observe(t.tBodies[0], { attributes: true, attributeFilter: ['style', 'class'], subtree: true, childList: true });
    refresh();
  }

  window.otBulkInit = init;
  function scan() { document.querySelectorAll('table[data-bulk]').forEach(init); }
  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', scan); } else { scan(); }
  var st = document.createElement('style');
  st.textContent = '.ot-bulk-th,.ot-bulk-td{width:38px!important;min-width:34px!important;max-width:44px!important;padding-left:10px!important;padding-right:4px!important}'
    + '.ot-bulk-bar th{background:var(--bs-primary-bg-subtle,#e7f0ff)!important;padding:6px 10px!important}'
    + '.ot-bulk-in{display:flex;align-items:center;gap:8px;flex-wrap:wrap;font-weight:400}.ot-bulk-in .ot-bulk-n{margin-right:6px}.ot-bulk-in .ot-bulk-n b{color:var(--bs-primary,#2563eb)}'
    + 'tr.ot-bulk-on>td{background:var(--bs-primary-bg-subtle,#eef4ff)!important}';
  (document.head || document.documentElement).appendChild(st);
})();
