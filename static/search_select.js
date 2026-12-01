/* 全站可搜索下拉 —— 把普通 <select> 升级成"能打字筛选"的下拉。
 *
 * 为什么自己写、不用现成的 Select2：
 * 项目里原来有两处（转出人搜索、设置主管）调它，但**全项目从来没引过它依赖的 jQ 库**，
 * base.html 只有 bootstrap.bundle（BS5 早就不依赖它了）。
 * 那两处动态注入了它的 css+js 却没注入依赖库，于是根本起不来：
 * org_users 有「库不在就返回」的护栏，所以静默退化成原生下拉，
 * partner_handover 没护栏，直接抛 ReferenceError。
 * 也就是说这两个搜索框**在生产环境从来没工作过** —— 人少时原生下拉还能翻，
 * 几百个人就没法用了。为两个下拉补一整个依赖库太亏，所以这里零依赖重写一份，
 * 顺便全站生效：以后任何页面写普通 <select> 就自动有搜索，不用各自接一遍。
 *
 * 设计上的几个硬约束（都是踩过或差点踩的）：
 *
 * ① 原生 <select> 必须留在 DOM 里，而且不能 display:none。
 *    它是唯一的真值来源：name/value 照旧跟着表单 POST，后端一行都不用改。
 *    不能 display:none 是因为项目里有 12 个模板用了 required —— 隐藏的必填控件
 *    会让浏览器报 "An invalid form control is not focusable" 并**拒绝提交整个表单**，
 *    而且提示只在控制台，界面上就是"点保存没反应"。
 *    所以用 opacity:0 + pointer-events:none 叠在壳里：看不见、点不到，但仍可聚焦、
 *    校验提示照样能弹出来。
 *
 * ② 选中后必须派发真正的 change 事件（bubbles）。
 *    项目里有 onchange="this.form.submit()" 这种内联写法（转出人、BOM 几个页面），
 *    也有 addEventListener('change') 的。只改 select.value 不派发事件，
 *    这些联动全部失效，表现是"选了没反应"。
 *
 * ③ 面板用 position:fixed 定位。
 *    下拉出现在弹窗(modal)里、或出现在 overflow:auto 的表格容器里时，
 *    absolute 面板会被容器裁掉一半。fixed + 按 getBoundingClientRect 算坐标，
 *    再在滚动/改窗口时跟着动，才不会被裁。
 *
 * ④ 选项是后填的也要跟上。
 *    order_form / pi_application_form 是用 JS 往 select 里塞 option 的；
 *    新建算柜的集装箱区块是从 <template> 克隆出来的。
 *    所以既监听 select 自身的 childList（选项变了就重建列表），
 *    也监听 document.body（新进 DOM 的 select 自动升级）。
 *
 * 用法：什么都不用做，base.html 引了就全站生效。
 *   想让某个下拉别升级：<select data-search="off">
 *   想让选项很少的也带搜索：<select data-search="on">
 *   阈值和总开关在「系统设置 → 下拉搜索」里，由 base.html 写进 window.SEARCH_SELECT_*。
 */
(function (global) {
  'use strict';

  var DEFAULT_MIN = 8;        // 选项少于这个数就不升级：三五个选项加搜索框反而更慢
  var MAX_SHOW = 300;         // 列表一次最多渲染多少条，再多就靠打字缩小范围

  function esc(s) {
    return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function cfg() {
    return {
      on: global.SEARCH_SELECT_ON !== false,
      min: parseInt(global.SEARCH_SELECT_MIN, 10) > 0
        ? parseInt(global.SEARCH_SELECT_MIN, 10) : DEFAULT_MIN
    };
  }

  /** 这个 select 该不该升级 */
  function shouldWire(sel) {
    if (!sel || sel.tagName !== 'SELECT' || sel._ssWired) return false;
    if (sel.multiple || (sel.size && sel.size > 1)) return false;   // 多选/列表框不是下拉
    if (sel.hasAttribute('data-remote')) return false;           // 远程搜索的归 remote_pick.js 管
    var flag = sel.getAttribute('data-search');
    if (flag === 'off') return false;
    if (flag === 'on') return true;
    if (!cfg().on) return false;
    return sel.options.length >= cfg().min;
  }

  /** 读出 select 的选项（保留 optgroup 分组标题） */
  function readOptions(sel) {
    var out = [];
    Array.prototype.forEach.call(sel.options, function (o) {
      var gp = o.parentNode && o.parentNode.tagName === 'OPTGROUP'
        ? o.parentNode.label : '';
      out.push({
        value: o.value,
        text: o.textContent.replace(/\s+/g, ' ').trim(),
        group: gp,
        disabled: o.disabled,
        el: o
      });
    });
    return out;
  }

  function wire(sel) {
    if (!shouldWire(sel)) return;
    sel._ssWired = true;

    // ---- 外壳：原生 select 叠在里面（看不见、点不到，但还能聚焦，required 才校验得了）----
    var wrap = document.createElement('span');
    wrap.className = 'ss-wrap';
    wrap.style.cssText = 'position:relative;display:block';
    sel.parentNode.insertBefore(wrap, sel);
    wrap.appendChild(sel);
    sel.style.position = 'absolute';
    sel.style.opacity = '0';
    sel.style.pointerEvents = 'none';
    sel.style.left = '0';
    sel.style.top = '0';
    sel.style.width = '100%';
    sel.style.height = '100%';
    sel.setAttribute('tabindex', '-1');
    sel.setAttribute('aria-hidden', 'false');

    // ---- 可见的那个"框"：把 select 的 class 抄过来，大小/圆角跟原来一模一样 ----
    var box = document.createElement('div');
    box.className = (sel.className || 'form-select') + ' ss-box';
    box.setAttribute('role', 'combobox');
    box.setAttribute('tabindex', sel.disabled ? '-1' : '0');
    box.style.cssText = 'cursor:pointer;user-select:none;overflow:hidden;text-overflow:ellipsis;white-space:nowrap';
    wrap.appendChild(box);

    // ---- 面板：fixed 定位，弹窗里/滚动容器里都不会被裁 ----
    var panel = document.createElement('div');
    panel.className = 'ss-panel';
    panel.style.cssText = 'position:fixed;z-index:1090;display:none;background:#fff;' +
      'border:1px solid rgba(0,0,0,.15);border-radius:6px;box-shadow:0 .5rem 1rem rgba(0,0,0,.18);' +
      'padding:6px;max-height:min(60vh,340px);display:none;flex-direction:column';
    var input = document.createElement('input');
    input.type = 'text';
    input.className = 'form-control form-control-sm ss-input';
    input.placeholder = '打字搜索…';
    input.autocomplete = 'off';
    var list = document.createElement('div');
    list.className = 'ss-list list-group list-group-flush';
    list.style.cssText = 'overflow:auto;margin-top:6px;flex:1 1 auto';
    panel.appendChild(input);
    panel.appendChild(list);
    document.body.appendChild(panel);

    var open = false, active = -1, shown = [];

    function label() {
      var o = sel.options[sel.selectedIndex];
      return o ? o.textContent.replace(/\s+/g, ' ').trim() : '';
    }
    function syncBox() {
      var txt = label();
      box.textContent = txt || '';
      // 没选/选了空值时用灰字，跟原生 placeholder 的观感一致
      box.style.color = (sel.value === '' || !txt) ? '#8a8f98' : '';
      box.setAttribute('title', txt);
      box.setAttribute('tabindex', sel.disabled ? '-1' : '0');
      box.style.opacity = sel.disabled ? '.55' : '';
      box.style.cursor = sel.disabled ? 'not-allowed' : 'pointer';
    }

    function place() {
      var r = box.getBoundingClientRect();
      var w = Math.max(r.width, 220);
      var left = Math.min(r.left, window.innerWidth - w - 8);
      panel.style.width = w + 'px';
      panel.style.left = Math.max(8, left) + 'px';
      // 下面放不下就翻到上面去
      var below = window.innerHeight - r.bottom;
      var need = Math.min(340, window.innerHeight * 0.6);
      if (below < need && r.top > below) {
        panel.style.top = Math.max(8, r.top - need - 4) + 'px';
        panel.style.maxHeight = Math.min(need, r.top - 12) + 'px';
      } else {
        panel.style.top = (r.bottom + 4) + 'px';
        panel.style.maxHeight = Math.min(need, below - 12) + 'px';
      }
    }

    function match(text) {
      // 多个词按「与」匹配：输入「张 销售」能同时命中姓名和岗位
      var toks = String(text || '').toLowerCase().trim().split(/\s+/).filter(Boolean);
      var all = readOptions(sel);
      if (!toks.length) return all;
      return all.filter(function (o) {
        var t = (o.text + ' ' + o.group).toLowerCase();
        for (var i = 0; i < toks.length; i++) if (t.indexOf(toks[i]) === -1) return false;
        return true;
      });
    }

    function render(text) {
      var all = match(text);
      var more = all.length > MAX_SHOW;
      shown = more ? all.slice(0, MAX_SHOW) : all;
      active = shown.findIndex(function (o) { return o.value === sel.value; });
      if (!shown.length) {
        list.innerHTML = '<div class="list-group-item small text-secondary border-0">' +
          '没找到匹配项（共 ' + sel.options.length + ' 项）</div>';
        return;
      }
      var html = '', lastGroup = null;
      shown.forEach(function (o, i) {
        if (o.group && o.group !== lastGroup) {
          html += '<div class="small text-secondary fw-semibold px-2 pt-2 pb-1">' + esc(o.group) + '</div>';
          lastGroup = o.group;
        }
        html += '<a href="#" class="list-group-item list-group-item-action py-1 px-2 small ss-item border-0' +
          (o.value === sel.value ? ' active' : '') + (o.disabled ? ' disabled text-secondary' : '') +
          '" data-i="' + i + '">' + esc(o.text) + '</a>';
      });
      if (more) html += '<div class="small text-secondary px-2 py-1" style="font-size:10px">' +
        '还有 ' + (all.length - MAX_SHOW) + ' 项，继续输入可缩小范围</div>';
      list.innerHTML = html;
      highlight();
    }

    function highlight() {
      var items = list.querySelectorAll('.ss-item');
      items.forEach(function (el, k) {
        el.classList.toggle('active', k === active);
        if (k === active && el.scrollIntoView) el.scrollIntoView({ block: 'nearest' });
      });
    }
    function setActive(i) {
      var n = list.querySelectorAll('.ss-item').length;
      if (!n) return;
      active = i < 0 ? n - 1 : (i >= n ? 0 : i);
      highlight();
    }

    function show() {
      if (sel.disabled || open) return;
      open = true;
      // 若本下拉在 Bootstrap 弹窗内，把面板挂进该弹窗 —— 否则挂在 body 上的搜索框会被
      // 弹窗的 focustrap 把焦点抢回去，导致根本打不了字。fixed 定位不受影响（.modal 无 transform）。
      var host = box.closest('.modal') || document.body;
      if (panel.parentNode !== host) host.appendChild(panel);
      panel.style.display = 'flex';
      input.value = '';
      render('');
      place();
      input.focus();
    }
    function close() {
      if (!open) return;
      open = false;
      panel.style.display = 'none';
      active = -1;
    }
    function pick(o) {
      if (!o || o.disabled) return;
      var changed = sel.value !== o.value;
      sel.value = o.value;
      syncBox();
      close();
      box.focus();
      // 必须派发真事件：onchange="this.form.submit()" 这类内联联动全靠它
      if (changed) sel.dispatchEvent(new Event('change', { bubbles: true }));
    }

    box.addEventListener('click', function () { open ? close() : show(); });
    box.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' || e.key === ' ' || e.key === 'ArrowDown') { e.preventDefault(); show(); }
    });
    input.addEventListener('input', function () { render(input.value); });
    input.addEventListener('keydown', function (e) {
      if (e.key === 'ArrowDown') { e.preventDefault(); setActive(active + 1); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(active - 1); }
      else if (e.key === 'Enter') { e.preventDefault(); pick(shown[active >= 0 ? active : 0]); }
      else if (e.key === 'Escape') { e.preventDefault(); close(); box.focus(); }
      else if (e.key === 'Tab') { close(); }
    });
    list.addEventListener('mousedown', function (e) { e.preventDefault(); });
    list.addEventListener('click', function (e) {
      var a = e.target.closest('.ss-item');
      if (!a) return;
      e.preventDefault();
      pick(shown[parseInt(a.dataset.i, 10)]);
    });
    document.addEventListener('mousedown', function (e) {
      if (open && !panel.contains(e.target) && !wrap.contains(e.target)) close();
    });
    // 面板是 fixed 的，页面一滚就得跟着走，否则会飘在原地
    window.addEventListener('scroll', function () { if (open) place(); }, true);
    window.addEventListener('resize', function () { if (open) place(); });

    // 页面 JS 自己改了 value（回填、联动清空）时，框里的字要跟着变
    sel.addEventListener('change', syncBox);
    // 选项是后填的（order_form / pi_application_form 用 JS 塞 option）→ 重建列表
    new MutationObserver(function () {
      syncBox();
      if (open) render(input.value);
    }).observe(sel, { childList: true, subtree: true });

    sel._ssRefresh = function () { syncBox(); if (open) render(input.value); };

    // 页面 JS 常用 select.value = x 程序化回填（弹窗打开时尤其多），但这不触发 change，
    // 可见框就会停在旧值/占位（比如编辑用户时部门明明有值却显示「未分配」）。
    // 拦截本 select 的 value setter：一赋值就同步可见框。form.reset() 也兜一下。
    try {
      var _vdesc = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value');
      if (_vdesc && _vdesc.get && _vdesc.set) {
        Object.defineProperty(sel, 'value', {
          configurable: true,
          get: function () { return _vdesc.get.call(this); },
          set: function (v) { _vdesc.set.call(this, v); syncBox(); if (open) render(input.value); }
        });
      }
    } catch (e) { /* 某些环境不可重定义就算了，change 路径仍在 */ }
    if (sel.form) sel.form.addEventListener('reset', function () { setTimeout(syncBox, 0); });

    syncBox();
  }

  /** 扫描一个根节点下所有还没升级的 select */
  function scan(root) {
    var scope = root && root.querySelectorAll ? root : document;
    Array.prototype.forEach.call(scope.querySelectorAll('select'), wire);
    if (scope.tagName === 'SELECT') wire(scope);
  }

  /** 页面 JS 改完 select（换了选项/换了值）后可以手动叫一声，一般不用 */
  function refresh(sel) {
    if (sel && sel._ssRefresh) sel._ssRefresh();
    else wire(sel);
  }

  function init() {
    scan(document);
    // 弹窗、<template> 克隆出来的区块、异步渲染的表格 —— 新进 DOM 的 select 自动升级
    var pending = false;
    new MutationObserver(function () {
      if (pending) return;
      pending = true;
      setTimeout(function () { pending = false; scan(document); }, 60);
    }).observe(document.body, { childList: true, subtree: true });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();

  global.SearchSelect = { wire: wire, scan: scan, refresh: refresh, shouldWire: shouldWire };
})(window);
