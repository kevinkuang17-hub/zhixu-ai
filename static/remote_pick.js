/* 全站「远程搜索选择」标准（2026-10-22 现场：底价授权的客户下拉把几千个客户全列出来 ——
 * 「客户 10 个没有问题可以展示，几千个客户这样肯定不现实，需要智能」）。
 *
 * 规则：客户 / 物料 / 人 这种可能几千条的下拉，页面**不再把全部选项渲染出来**，
 * 只渲染已选中的那几条；用户打字 → 向 /api/pick/<kind> 要前 20 条匹配（名称 / 简称 / 编码 / 联系人都能搜）。
 * 单选、多选都支持；多选显示成一个个「小标签」，点 × 去掉。
 *
 * 用法（后端一行不用改，name / value 照旧跟表单 POST）：
 *   <select name="partner_id" data-remote="partner" data-type="客户">
 *     <option value="{{ p.id }}" selected>{{ p.name }}</option>   ← 只放已选中的
 *   </select>
 *   <select name="partner_ids" data-remote="partner" multiple>…</select>
 *   kind：partner（客户 / 供应商，data-type 限定类型）、user（人；data-scope="assist" 把我的助理 / 本团队排前面）、product（物料）、org（组织）
 *
 * 另外：页面里**普通的多选框**（<select multiple>，没写 data-remote）也在这里升级成「小标签 + 可打字筛选」（选项取自页面），
 * 原来的多选框要按住 Ctrl 点，谁都不会用。想保留原样：<select multiple data-search="off">。
 *
 * 和 search_select.js 的分工：它管选项在页面里的单选下拉；这里管远程的和多选的。
 * 原生 <select> 留在 DOM 里（opacity:0，不 display:none —— required 校验才弹得出来），选中后派发 change 事件（bubbles），
 * 页面原来 onchange / addEventListener('change') 的联动照常。
 */
(function (global) {
  'use strict';
  var DEBOUNCE = 220, LIMIT = 20;

  function esc(s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }

  function shouldWire(sel) {
    if (!sel || sel.tagName !== 'SELECT' || sel._rpWired) return false;
    if (sel.getAttribute('data-search') === 'off') return false;
    if (sel.hasAttribute('data-remote')) return true;
    return !!sel.multiple;                                   // 普通多选框：本地筛选 + 小标签
  }

  function selectedOpts(sel) { return Array.prototype.filter.call(sel.options, function (o) { return o.selected && o.value !== ''; }); }

  function wire(sel) {
    if (!shouldWire(sel)) return;
    sel._rpWired = true;
    var kind = sel.getAttribute('data-remote') || '';
    var remote = !!kind;
    var multi = !!sel.multiple;
    var small = /form-select-sm|form-control-sm/.test(sel.className);
    var placeholder = sel.getAttribute('data-placeholder') || (sel.options.length && sel.options[0].value === '' ? sel.options[0].textContent.trim() : '') || (remote ? '输入名称 / 编码搜索' : '输入筛选');

    var wrap = document.createElement('div');
    wrap.className = 'rp-wrap';
    wrap.style.cssText = 'position:relative;display:block';
    sel.parentNode.insertBefore(wrap, sel);
    wrap.appendChild(sel);
    sel.style.cssText = 'position:absolute;opacity:0;pointer-events:none;left:0;top:0;width:100%;height:100%;';
    sel.setAttribute('tabindex', '-1');

    var box = document.createElement('div');
    box.className = (small ? 'form-control form-control-sm' : 'form-control') + ' rp-box';
    box.style.cssText = 'display:flex;flex-wrap:wrap;gap:4px;align-items:center;min-height:' + (small ? '31px' : '38px') + ';height:auto;padding-top:3px;padding-bottom:3px;cursor:text';
    if (sel.disabled) { box.classList.add('disabled'); box.style.background = 'var(--bs-secondary-bg,#e9ecef)'; }
    var inp = document.createElement('input');
    inp.type = 'text';
    inp.autocomplete = 'off';
    inp.className = 'rp-input';
    inp.placeholder = placeholder;
    inp.style.cssText = 'border:0;outline:0;background:transparent;flex:1 1 80px;min-width:60px;font:inherit;color:inherit;padding:0';
    if (sel.disabled) inp.disabled = true;
    box.appendChild(inp);
    wrap.appendChild(box);

    var panel = document.createElement('div');
    panel.className = 'rp-panel';
    panel.style.cssText = 'position:fixed;z-index:1090;display:none;max-height:280px;overflow:auto;background:var(--bs-body-bg,#fff);border:1px solid var(--bs-border-color,#dee2e6);border-radius:.375rem;box-shadow:0 6px 18px rgba(0,0,0,.12);font-size:' + (small ? '.875rem' : '1rem');
    document.body.appendChild(panel);

    var items = [], active = -1, timer = null, lastQ = null, seq = 0;

    function renderChips() {
      Array.prototype.slice.call(box.querySelectorAll('.rp-chip, .rp-single')).forEach(function (n) { n.remove(); });
      var sels = selectedOpts(sel);
      if (multi) {
        sels.forEach(function (o) {
          var chip = document.createElement('span');
          chip.className = 'rp-chip badge rounded-pill text-bg-light border';
          chip.style.cssText = 'font-weight:500;display:inline-flex;align-items:center;gap:4px;max-width:100%';
          chip.innerHTML = '<span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' + esc(o.textContent.trim()) + '</span>' +
            (sel.disabled ? '' : '<a href="#" class="rp-x text-secondary text-decoration-none" title="去掉" style="line-height:1">&times;</a>');
          var x = chip.querySelector('.rp-x');
          if (x) x.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); unselect(o); });
          box.insertBefore(chip, inp);
        });
        inp.placeholder = sels.length ? '' : placeholder;
      } else {
        var o = sels[0];
        if (o && !inp.value) {
          var one = document.createElement('span');
          one.className = 'rp-single';
          one.style.cssText = 'overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1 1 auto';
          one.textContent = o.textContent.trim();
          box.insertBefore(one, inp);
          inp.style.flex = '0 0 0';
          inp.style.minWidth = '2px';
          inp.placeholder = '';
        } else {
          inp.style.flex = '1 1 80px';
          inp.style.minWidth = '60px';
          inp.placeholder = placeholder;
        }
      }
    }

    function fire() { sel.dispatchEvent(new Event('change', { bubbles: true })); }

    function unselect(o) {
      o.selected = false;
      if (remote) o.remove();
      renderChips(); fire();
    }

    function choose(it) {
      var o = null;
      Array.prototype.forEach.call(sel.options, function (x) { if (x.value === String(it.id)) o = x; });
      if (!o) { o = document.createElement('option'); o.value = String(it.id); o.textContent = it.text; sel.appendChild(o); }
      if (!multi) Array.prototype.forEach.call(sel.options, function (x) { x.selected = false; });
      o.selected = true;
      inp.value = '';
      hide();
      renderChips(); fire();
      if (multi) inp.focus();
    }

    function position() {
      var r = box.getBoundingClientRect();
      panel.style.left = r.left + 'px';
      panel.style.top = (r.bottom + 2) + 'px';
      panel.style.width = Math.max(r.width, 220) + 'px';
    }

    function show() { position(); panel.style.display = 'block'; }
    function hide() { panel.style.display = 'none'; active = -1; }

    function render(list, note) {
      items = list;
      active = -1;
      var chosen = {};
      selectedOpts(sel).forEach(function (o) { chosen[o.value] = 1; });
      var html = '', lastGroup = null;
      list.forEach(function (it, i) {
        if (it.group && it.group !== lastGroup) { html += '<div class="px-2 pt-1 small text-secondary">' + esc(it.group) + '</div>'; lastGroup = it.group; }
        html += '<div class="rp-item px-2 py-1" data-i="' + i + '" style="cursor:pointer' + (chosen[String(it.id)] ? ';opacity:.55' : '') + '">' +
          esc(it.text) + (it.sub ? ' <span class="text-secondary small">' + esc(it.sub) + '</span>' : '') + (chosen[String(it.id)] ? ' <span class="small text-success">已选</span>' : '') + '</div>';
      });
      if (!list.length) html = '<div class="px-2 py-2 text-secondary small">' + esc(note || '没有匹配的，换个关键词') + '</div>';
      panel.innerHTML = html;
      Array.prototype.forEach.call(panel.querySelectorAll('.rp-item'), function (n) {
        n.addEventListener('mousedown', function (e) { e.preventDefault(); choose(items[parseInt(n.getAttribute('data-i'), 10)]); });
        n.addEventListener('mouseenter', function () { setActive(parseInt(n.getAttribute('data-i'), 10)); });
      });
      show();
    }

    function setActive(i) {
      active = i;
      Array.prototype.forEach.call(panel.querySelectorAll('.rp-item'), function (n, k) { n.style.background = k === i ? 'var(--bs-tertiary-bg,#f1f3f5)' : ''; });
    }

    function localList(q) {
      q = (q || '').toLowerCase();
      var out = [];
      Array.prototype.forEach.call(sel.options, function (o) {
        if (o.value === '' || o.disabled) return;
        var t = o.textContent.trim();
        if (!q || t.toLowerCase().indexOf(q) >= 0) out.push({ id: o.value, text: t });
      });
      return out.slice(0, 300);
    }

    function search(q) {
      if (!remote) { render(localList(q)); return; }
      var my = ++seq;
      var url = '/api/pick/' + encodeURIComponent(kind) + '?q=' + encodeURIComponent(q || '') + '&limit=' + LIMIT;
      ['type', 'scope', 'extra'].forEach(function (k) { var v = sel.getAttribute('data-' + k); if (v) url += '&' + k + '=' + encodeURIComponent(v); });
      fetch(url, { credentials: 'same-origin', headers: { 'X-Requested-With': 'XMLHttpRequest' } }).then(function (r) { return r.json(); }).then(function (d) {
        if (my !== seq) return;
        render((d && d.items) || [], d && d.note);
      }).catch(function () { if (my === seq) render([], '搜索失败，稍后再试'); });
    }

    inp.addEventListener('input', function () {
      if (!multi) { Array.prototype.slice.call(box.querySelectorAll('.rp-single')).forEach(function (n) { n.remove(); }); inp.style.flex = '1 1 80px'; inp.style.minWidth = '60px'; }
      clearTimeout(timer);
      var q = inp.value.trim();
      timer = setTimeout(function () { if (q !== lastQ) { lastQ = q; search(q); } else show(); }, DEBOUNCE);
    });
    inp.addEventListener('focus', function () { lastQ = null; search(inp.value.trim()); });
    inp.addEventListener('blur', function () { setTimeout(function () { hide(); inp.value = ''; renderChips(); }, 150); });
    inp.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown') { e.preventDefault(); if (panel.style.display === 'none') search(inp.value.trim()); else setActive(Math.min(items.length - 1, active + 1)); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(Math.max(0, active - 1)); }
      else if (e.key === 'Enter') { if (panel.style.display !== 'none' && items.length) { e.preventDefault(); choose(items[active >= 0 ? active : 0]); } else if (panel.style.display !== 'none') e.preventDefault(); }
      else if (e.key === 'Escape') { hide(); }
      else if (e.key === 'Backspace' && !inp.value) { var s = selectedOpts(sel); if (s.length) unselect(s[s.length - 1]); }
    });
    box.addEventListener('click', function (e) { if (e.target === box || e.target.classList.contains('rp-single')) inp.focus(); });
    window.addEventListener('scroll', function () { if (panel.style.display !== 'none') position(); }, true);
    window.addEventListener('resize', function () { if (panel.style.display !== 'none') position(); });
    // 页面脚本改了 select（设值 / 加选项）→ 标签跟着变
    sel.addEventListener('change', function () { if (!inp.value) renderChips(); });
    new MutationObserver(function () { if (!inp.value) renderChips(); }).observe(sel, { childList: true, attributes: true, subtree: true, attributeFilter: ['selected', 'disabled'] });
    renderChips();
  }

  function scan(root) {
    Array.prototype.forEach.call((root || document).querySelectorAll('select[data-remote], select[multiple]'), wire);
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { scan(document); });
  else scan(document);
  new MutationObserver(function (muts) {
    muts.forEach(function (m) { Array.prototype.forEach.call(m.addedNodes, function (n) { if (n.nodeType === 1) { if (n.tagName === 'SELECT') wire(n); else scan(n); } }); });
  }).observe(document.documentElement, { childList: true, subtree: true });
  /** 页面脚本给远程下拉设值：otRemotePick.set(selectEl, id) —— 选项不在页面里就先去后台取名字再选上 */
  function setValue(sel, id, text) {
    if (!sel) return;
    id = String(id || '');
    var has = null;
    Array.prototype.forEach.call(sel.options, function (o) { if (o.value === id) has = o; });
    function apply(label) {
      if (!has) { has = document.createElement('option'); has.value = id; has.textContent = label || id; sel.appendChild(has); }
      if (!sel.multiple) Array.prototype.forEach.call(sel.options, function (o) { o.selected = false; });
      has.selected = true;
      sel.dispatchEvent(new Event('change', { bubbles: true }));
    }
    if (!id) { Array.prototype.forEach.call(sel.options, function (o) { o.selected = o.value === ''; }); sel.dispatchEvent(new Event('change', { bubbles: true })); return; }
    if (has || text || !sel.getAttribute('data-remote')) { apply(text); return; }
    fetch('/api/pick/' + encodeURIComponent(sel.getAttribute('data-remote')) + '?ids=' + encodeURIComponent(id), { credentials: 'same-origin' })
      .then(function (r) { return r.json(); }).then(function (d) { var it = (d.items || [])[0]; apply(it ? it.text : id); }).catch(function () { apply(id); });
  }
  global.otRemotePick = { wire: wire, scan: scan, set: setValue };
})(window);
