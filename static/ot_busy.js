/* ★ 2026-10-12「去处理实际上已经点击了，但是系统按钮还是可以继续点击，正常应该是已经在处理了不能在点击，其余模块也是一样的道理，做成标准化配置」
 * 全站统一（base.html 引入，所有页面自动生效，不用各页面自己写）：
 *   · 点了按钮、它发出的请求还没回来 → 按钮转圈、变灰，再点会被拦下并提示「正在处理」；请求回来自动恢复。
 *   · 请求回来后按钮右上角闪一下结果：✓ 成功 / ✗ 没成功（悬停看原因）—— 页面自己没提示的也能知道处理完没有。
 *   · 表单提交后，提交按钮转圈，几秒内重复提交被拦下（防止连点建出两条一样的记录）。
 *   · 要等后台跑完的（如路由器一键修复要轮询结果）：页面用 otBusy.hold(按钮) 保持「处理中」，出结果后 otBusy.done(按钮, 成功?, 说明)。
 *   · 不想要的按钮加 data-no-busy。不改按钮文字、不动 disabled（页面自己的逻辑照旧），只加样式和拦截。
 */
(function () {
  'use strict';
  if (window.otBusy) { return; }
  var SEL = 'button, input[type=button], input[type=submit], a.btn, a[role=button], [data-busy]';
  var SKIP = '[data-no-busy], [data-bs-dismiss], [data-bs-toggle], .btn-close, .dropdown-toggle, .nav-link, [role=tab], .page-link, .ot-copy';
  var last = null, lastWarn = 0;
  var css = document.createElement('style');
  css.textContent = '.ot-busy{position:relative;opacity:.62;cursor:progress!important}'
    + 'button.ot-busy::before,a.ot-busy::before,[data-busy].ot-busy::before{content:"";display:inline-block;width:.85em;height:.85em;margin-right:.35em;vertical-align:-.1em;border:2px solid currentColor;border-right-color:transparent;border-radius:50%;animation:otSpin .7s linear infinite}'
    + '@keyframes otSpin{to{transform:rotate(360deg)}}'
    + '.ot-res-ok,.ot-res-fail{position:relative}'
    + '.ot-res-ok::after,.ot-res-fail::after{position:absolute;top:-7px;right:-7px;width:16px;height:16px;border-radius:50%;font-size:11px;line-height:16px;text-align:center;color:#fff;font-weight:700;box-shadow:0 1px 3px rgba(0,0,0,.25);pointer-events:none;z-index:2}'
    + '.ot-res-ok::after{content:"✓";background:#16a34a}.ot-res-fail::after{content:"✗";background:#dc2626}';
  (document.head || document.documentElement).appendChild(css);

  function actionable(t) {
    var el = t && t.closest ? t.closest(SEL) : null;
    if (!el || el.matches(SKIP) || el.closest('[data-no-busy]')) { return null; }
    if (el.tagName === 'A') {
      var h = (el.getAttribute('href') || '').trim();
      if (h && h !== '#' && h.indexOf('javascript:') !== 0) { return null; }     // 真跳转的链接不管
    }
    return el;
  }
  function warn() {
    var n = Date.now(); if (n - lastWarn < 1500) { return; } lastWarn = n;
    // ★ 2026-10-20 提示放屏幕正中（「正在加载」框下面），不再弹在右上角（用户看不到）
    if (window.pageLoading && window.pageLoading.note) { window.pageLoading.note('正在处理，请等它出结果再操作'); return; }
    if (window.otToast) { window.otToast('正在处理，请等它出结果再操作', 'info', 2000); }
  }
  // 拦截「处理中」按钮上的再次点击（捕获阶段，先于页面自己的处理函数）
  document.addEventListener('click', function (e) {
    var el = actionable(e.target);
    if (!el) { return; }
    if (el.classList.contains('ot-busy')) { e.preventDefault(); e.stopImmediatePropagation(); warn(); return; }
    el.__otClickSig = sig(el);                                       // 点下去那一刻的样子（页面可能马上把文字改成「处理中…」）
    last = { el: el, t: Date.now() };
  }, true);

  // ★ 2026-10-12「这个版本都处理完成了，但是实际没有管控到」：很多页面定时重画（卡片每几秒刷新），重画出来的是新按钮 —— 原来的「处理中」跟着旧按钮没了，
  //   新按钮又能点。现在按「按钮长什么样」（标签 + data-* + 文字）记住处理中的，重画出来的同一个按钮也接着转圈、不能点，处理完一起恢复。
  var BUSY = {}, nBusy = 0;
  function sig(el) {
    var a = [el.tagName];
    for (var i = 0; i < el.attributes.length; i++) { var n = el.attributes[i].name; if (n.indexOf('data-') === 0 && n.indexOf('data-ot') !== 0) { a.push(n + '=' + el.attributes[i].value); } }
    a.push((el.textContent || el.value || '').replace(/\s+/g, ' ').trim().slice(0, 40));
    return a.join('|');
  }
  function remember(el) { var k = el.__otClickSig || sig(el); if (!BUSY[k]) { nBusy++; } BUSY[k] = Date.now(); el.__otSig = k; }
  function forget(el) { var k = el.__otSig; if (k && BUSY[k]) { delete BUSY[k]; nBusy--; Array.prototype.forEach.call(document.querySelectorAll('.ot-busy'), function (x) { if (x !== el && x.__otSig === k) { x.classList.remove('ot-busy'); x.removeAttribute('aria-busy'); } }); } }
  new MutationObserver(function (ms) {
    if (!nBusy) { return; }
    var now = Date.now();
    ms.forEach(function (m) { Array.prototype.forEach.call(m.addedNodes, function (n) {
      if (n.nodeType !== 1) { return; }
      var list = n.matches && n.matches(SEL) ? [n] : []; if (n.querySelectorAll) { list = list.concat(Array.prototype.slice.call(n.querySelectorAll(SEL))); }
      list.forEach(function (el) { if (el.matches(SKIP) || el.__otN) { return; } var k = sig(el);
        if (BUSY[k] && now - BUSY[k] < 150000) { el.__otSig = k; el.classList.add('ot-busy'); el.setAttribute('aria-busy', 'true'); }
        else if (el.classList.contains('ot-busy')) { el.classList.remove('ot-busy'); el.removeAttribute('aria-busy'); } });   // 复制来的旧样式（cloneNode）不算
    }); });
  }).observe(document.documentElement, { childList: true, subtree: true });
  function begin(el) {
    remember(el);
    el.__otN = (el.__otN || 0) + 1;
    el.classList.remove('ot-res-ok', 'ot-res-fail');
    el.classList.add('ot-busy'); el.setAttribute('aria-busy', 'true');
    clearTimeout(el.__otSafe);
    el.__otSafe = setTimeout(function () { el.__otN = 0; el.__otHold = false; release(el); }, 150000);   // 兜底：最多 2.5 分钟
  }
  function release(el) { el.classList.remove('ot-busy'); el.removeAttribute('aria-busy'); forget(el); }
  function mark(el, ok, msg) {
    if (!el || !el.isConnected) { return; }
    el.classList.remove('ot-res-ok', 'ot-res-fail');
    el.classList.add(ok ? 'ot-res-ok' : 'ot-res-fail');
    if (!ok && msg) { el.setAttribute('data-ot-why', String(msg).slice(0, 200)); if (!el.title) { el.title = '没成功：' + String(msg).slice(0, 200); el.__otTitle = true; } }
    clearTimeout(el.__otMarkT);
    el.__otMarkT = setTimeout(function () { el.classList.remove('ot-res-ok', 'ot-res-fail'); if (el.__otTitle) { el.title = ''; el.__otTitle = false; } }, ok ? 1800 : 6000);
  }
  function end(el, res) {
    el.__otN = Math.max(0, (el.__otN || 1) - 1);
    if (res && res.pending) { el.__otHold = true; }                   // 后台还在跑：等页面调 otBusy.done
    if (el.__otN > 0 || el.__otHold) { return; }
    var tgt = el;                                                      // 旧按钮已被重画掉：结果标在重画出来的同一个按钮上
    if (!el.isConnected && el.__otSig) { tgt = Array.prototype.filter.call(document.querySelectorAll('.ot-busy'), function (x) { return x.__otSig === el.__otSig; })[0] || el; }
    clearTimeout(el.__otSafe); release(el);
    if (res && typeof res.ok === 'boolean') { mark(tgt, res.ok, res.error || res.msg); }
  }
  function owner() {                                                  // 这个请求是不是刚才那次点击发出的
    if (!last || Date.now() - last.t > 1200 || !last.el.isConnected) { return null; }
    return last.el;
  }
  function inspect(resp) {
    try {
      var ct = (resp.headers && resp.headers.get && resp.headers.get('content-type')) || '';
      if (ct.indexOf('json') < 0) { return Promise.resolve(resp.ok ? null : { ok: false, error: 'HTTP ' + resp.status }); }
      return resp.clone().json().then(function (j) { return j && typeof j === 'object' ? { ok: typeof j.ok === 'boolean' ? j.ok : resp.ok, error: j.error, msg: j.msg, pending: !!j.pending } : null; },
        function () { return null; });
    } catch (x) { return Promise.resolve(null); }
  }
  var of = window.fetch;
  if (of) {
    window.fetch = function () {
      var el = owner(), p = of.apply(this, arguments);
      if (el) {
        begin(el);
        p.then(function (r) { inspect(r).then(function (res) { end(el, res); }); }, function () { end(el, { ok: false, error: '网络错误' }); });
      }
      return p;
    };
  }
  var XO = window.XMLHttpRequest && window.XMLHttpRequest.prototype.send;
  if (XO) {
    window.XMLHttpRequest.prototype.send = function () {
      var el = owner(), x = this;
      if (el) {
        begin(el);
        x.addEventListener('loadend', function () {
          var res = null;
          try { var j = JSON.parse(x.responseText || 'null'); if (j && typeof j === 'object') { res = { ok: typeof j.ok === 'boolean' ? j.ok : (x.status < 400), error: j.error, msg: j.msg, pending: !!j.pending }; } } catch (e) { res = x.status >= 400 ? { ok: false, error: 'HTTP ' + x.status } : null; }
          end(el, res);
        });
      }
      return XO.apply(this, arguments);
    };
  }
  // 表单：提交后几秒内不许再提交（真跳转了页面自然就换了；下载类的页面不跳，6 秒后恢复）
  document.addEventListener('submit', function (e) {
    var f = e.target;
    if (!f || f.hasAttribute('data-no-busy')) { return; }
    if (f.__otSubmitting && Date.now() - f.__otSubmitting < 6000) { e.preventDefault(); e.stopImmediatePropagation(); warn(); return; }
    setTimeout(function () {
      if (e.defaultPrevented) { return; }
      f.__otSubmitting = Date.now();
      var bs = f.querySelectorAll('button[type=submit], button:not([type]), input[type=submit]');
      Array.prototype.forEach.call(bs, function (b) { if (!b.matches(SKIP)) { b.classList.add('ot-busy'); } });
      setTimeout(function () { f.__otSubmitting = 0; Array.prototype.forEach.call(bs, release); }, 6000);
    }, 0);
  }, true);
  window.addEventListener('pageshow', function (e) {                // 浏览器后退回来（页面是缓存的）：全部恢复
    if (e.persisted) { Array.prototype.forEach.call(document.querySelectorAll('.ot-busy'), release); }
  });

  // 先弹系统确认框（otConfirm / otAsk / otPick）再发请求：锁的是**最初点的那个按钮**，不是确认框里的「确定」（确认框一关它就没了）
  function wrapDlg(name) {
    var f = window[name];
    if (typeof f !== 'function' || f.__otWrapped) { return; }
    var w = function () {
      var origin = last && Date.now() - last.t < 1500 && last.el.isConnected && !last.el.closest('.modal') ? last.el : null;
      var r = f.apply(this, arguments);
      if (origin && r && typeof r.then === 'function') {
        r.then(function (v) { if (v) { last = { el: origin, t: Date.now() }; } });
      }
      return r;
    };
    w.__otWrapped = true;
    window[name] = w;
  }
  function wrapAll() { ['otConfirm', 'otAsk', 'otPick'].forEach(wrapDlg); }
  wrapAll();
  document.addEventListener('DOMContentLoaded', wrapAll);

  window.otBusy = {
    current: function () { return last && Date.now() - last.t < 3000 && last.el.isConnected ? last.el : null; },
    hold: function (el) { if (!el) { return; } begin(el); el.__otHold = true; },
    done: function (el, ok, msg) { if (!el) { return; } el.__otHold = false; el.__otN = 0; clearTimeout(el.__otSafe); release(el); if (typeof ok === 'boolean') { mark(el, ok, msg); } },
    isBusy: function (el) { return !!(el && el.classList.contains('ot-busy')); }
  };
})();
