/* ★ 2026-10-20 单据「所属组织」下拉联动（全站一份，配合 templates/_org_pick.html）：
   选客户后取 /partners/<id>/info/json 的组织（按显示格式的 label，完整路径放悬停提示）刷新下拉；客户只关联一个组织就自动选上；
   客户没关联组织 / 没选客户 → 列全部组织。 */
(function () {
  function esc(x) { return String(x == null ? '' : x).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function fill(sel, list, keep, allMode) {
    var cur = keep || sel.value;
    sel.innerHTML = (allMode ? '<option value="">（不指定）</option>' : (list.length > 1 ? '<option value="">请选择</option>' : '')) +
      list.map(function (o) { return '<option value="' + o.id + '" title="' + esc(o.full_path) + '">' + esc(o.label || o.full_path) + '</option>'; }).join('');
    if (cur && list.some(function (o) { return String(o.id) === String(cur); })) { sel.value = cur; }
    else if (!allMode && list.length === 1) { sel.value = list[0].id; }
  }
  function wire(sel) {
    if (sel.dataset.orgWired) return; sel.dataset.orgWired = '1';
    var ps = sel.dataset.partnerSel ? document.querySelector(sel.dataset.partnerSel) : null;
    if (!ps) return;
    var all = []; try { all = JSON.parse(sel.dataset.all || '[]'); } catch (e) { all = []; }
    ps.addEventListener('change', function () {
      var pid = ps.value;
      if (!pid) { fill(sel, all, '', true); return; }
      fetch('/partners/' + pid + '/info/json', { credentials: 'same-origin' }).then(function (r) { return r.json(); }).then(function (info) {
        var orgs = info.organizations || [];
        if (orgs.length) { fill(sel, orgs, '', false); } else { fill(sel, all, '', true); }
      }).catch(function () {});
    });
  }
  function init() { document.querySelectorAll('select[data-org-pick]').forEach(wire); }
  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', init); } else { init(); }
  window.otOrgPickInit = init;
})();
