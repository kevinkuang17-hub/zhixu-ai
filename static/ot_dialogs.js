/* ★ 2026-10-08 现场：「弹窗不是用系统内的弹窗格式，整个系统查一下还有哪些模块没改，全局应用」——
 * 全站 147 个文件、约 460 处用的是浏览器自带的 alert / confirm / prompt（灰色小框、各浏览器长得不一样）。
 * 逐个改容易漏、新模块又会冒出来，所以在这里**全局接管**（base.html 最早加载），以后的页面自动生效：
 *   · alert(msg)          → 系统弹窗 otAlert。不阻塞；若弹出后页面马上跳走/刷新，消息带到下一页再弹，不会丢。
 *   · confirm(msg)        → 早已由 static/confirm_modal.js 接管（同样的「先拦下、确认后重放」）。
 *   · prompt(msg, 默认值)  → 系统弹窗 otAsk。浏览器的 prompt 要「同步」返回结果，系统弹窗做不到，所以先返回「取消」，用户点了确定后，把**刚才那次点击 / 提交 / 回车原样重放一遍**，
 *                           重放时 confirm 返回 true、prompt 返回填的值 —— 原来的代码一行不用改。
 *                           同一次点击里连着问好几次（先问名称、再问网址）也行：答案按顺序记住、逐个重放。
 *   · 不是由点击/提交/按键触发的（比如定时器里）→ 退回浏览器自带的，保证功能不坏。
 * 真要用浏览器自带的：window.otNative.confirm(...)。 */
/* ── otCopyBtn(按钮, 取文字的函数)：点了复制「内容 + 页面地址 + 时间」，按钮上显示「已复制」；http 下退回老办法。弹窗通用 ── */
if (!window.otCopyBtn) {
  window.otCopyBtn = function (btn, getText) {
    if (!btn || btn.__otCopy) { return; }
    btn.__otCopy = true;
    var lbl = btn.innerHTML;
    btn.addEventListener('click', function (ev) {
      ev.preventDefault(); ev.stopPropagation();
      var txt = String(getText() || '').trim() + '\n---\n页面：' + location.href + '\n时间：' + new Date().toLocaleString();
      var done = function (ok) {
        btn.innerHTML = ok ? '<i class="bi bi-check2"></i> 已复制' : '<i class="bi bi-x"></i> 复制失败，请手动选中';
        setTimeout(function () { btn.innerHTML = lbl; }, 2000);
      };
      if (navigator.clipboard && window.isSecureContext) {
        navigator.clipboard.writeText(txt).then(function () { done(true); }, function () { done(false); });
      } else {
        var ta = document.createElement('textarea');
        ta.value = txt; ta.style.position = 'fixed'; ta.style.opacity = '0';
        document.body.appendChild(ta); ta.select();
        var ok = false;
        try { ok = document.execCommand('copy'); } catch (x) { ok = false; }
        ta.remove(); done(ok);
      }
    });
  };
}

/* ── 系统弹窗：otPick（下拉+搜索）/ otAsk（输入）/ otAlert（提示）/ otConfirm（确认），都返回 Promise（原在 base.html，2026-10-08 搬来）── */
if (!window.otAlert) {
  (function () {
  // ★ 2026-10-08 现场：「弹窗要有复制功能，原先都有，现在又没有了」—— 提示 / 确认弹窗右上角都带「📋 复制内容」（内容 + 页面地址 + 时间）
  // ★ 2026-12-15 升级：统一知序 AI 柔和圆角毛玻璃视觉系统（柔和渐变顶栏、胶囊主按钮、精致复制图标、暗色模式自适应）
  (function injectZxModalCss() {
    if (document.getElementById('zxSysModalCss')) return;
    var st = document.createElement('style');
    st.id = 'zxSysModalCss';
    st.textContent = [
      '.zx-sys-modal .modal-dialog{max-width:430px;margin:1rem auto;padding:0 12px}',
      '.zx-sys-modal .modal-content{border:1px solid rgba(255,255,255,.85)!important;border-radius:26px!important;overflow:hidden;background:linear-gradient(180deg,rgba(255,255,255,.98),rgba(248,250,255,.97))!important;box-shadow:0 24px 64px rgba(15,23,42,.22),0 4px 18px rgba(99,102,241,.12)!important;backdrop-filter:blur(18px);-webkit-backdrop-filter:blur(18px)}',
      '.zx-sys-modal .modal-header{border-bottom:1px solid rgba(148,163,184,.16)!important;padding:15px 18px 13px!important;background:linear-gradient(135deg,rgba(238,242,255,.85),rgba(240,249,255,.78))!important;gap:8px}',
      '.zx-sys-modal.zx-kind-success .modal-header{background:linear-gradient(135deg,rgba(236,253,245,.92),rgba(254,249,195,.55))!important}',
      '.zx-sys-modal.zx-kind-warning .modal-header{background:linear-gradient(135deg,rgba(255,251,235,.95),rgba(254,243,199,.75))!important}',
      '.zx-sys-modal.zx-kind-error .modal-header,.zx-sys-modal.zx-kind-danger .modal-header{background:linear-gradient(135deg,rgba(254,242,242,.95),rgba(255,228,230,.78))!important}',
      '.zx-sys-modal .modal-title{font-size:15.5px!important;font-weight:900!important;color:#0f172a!important;gap:8px;letter-spacing:.2px}',
      '.zx-sys-modal .zx-m-badge{width:28px;height:28px;border-radius:10px;display:inline-flex;align-items:center;justify-content:center;font-size:15px;flex-shrink:0;box-shadow:0 4px 12px rgba(15,23,42,.08)}',
      '.zx-sys-modal.zx-kind-info .zx-m-badge,.zx-sys-modal.zx-kind-ask .zx-m-badge,.zx-sys-modal.zx-kind-question .zx-m-badge{background:linear-gradient(135deg,#6366f1,#3b82f6);color:#fff}',
      '.zx-sys-modal.zx-kind-success .zx-m-badge{background:linear-gradient(135deg,#10b981,#14b8a6);color:#fff}',
      '.zx-sys-modal.zx-kind-warning .zx-m-badge{background:linear-gradient(135deg,#f59e0b,#f97316);color:#fff}',
      '.zx-sys-modal.zx-kind-error .zx-m-badge,.zx-sys-modal.zx-kind-danger .zx-m-badge{background:linear-gradient(135deg,#ef4444,#e11d48);color:#fff}',
      '.zx-sys-modal .ot-copy,.zx-sys-modal #crmConfirmCopy,.zx-sys-modal #flashCopy{border-radius:999px!important;border:1px solid rgba(148,163,184,.28)!important;background:rgba(255,255,255,.78)!important;color:#475569!important;font-size:11.5px!important;font-weight:700!important;padding:3px 10px!important;line-height:1.5!important;transition:all .16s ease}',
      '.zx-sys-modal .ot-copy:hover,.zx-sys-modal #crmConfirmCopy:hover,.zx-sys-modal #flashCopy:hover{background:#fff!important;color:#1e293b!important;border-color:#94a3b8!important}',
      '.zx-sys-modal .btn-close{width:26px;height:26px;border-radius:999px;background-color:rgba(15,23,42,.06);opacity:.72;transition:all .16s ease}',
      '.zx-sys-modal .btn-close:hover{background-color:rgba(15,23,42,.12);opacity:1}',
      '.zx-sys-modal .modal-body{padding:20px 22px 18px!important;font-size:14.5px!important;line-height:1.75!important;color:#1e293b!important;word-break:break-word}',
      '.zx-sys-modal .modal-footer{border-top:1px solid rgba(148,163,184,.12)!important;padding:12px 18px 16px!important;background:rgba(248,250,252,.65)!important;gap:8px}',
      '.zx-sys-modal .ot-ok,.zx-sys-modal #crmConfirmOk,.zx-sys-modal #flashOk{border:0!important;border-radius:999px!important;padding:8px 24px!important;font-size:13.5px!important;font-weight:800!important;letter-spacing:.3px;color:#fff!important;background:linear-gradient(135deg,#4f46e5,#6366f1,#06b6d4)!important;box-shadow:0 8px 20px rgba(79,70,229,.28)!important;transition:transform .14s ease,box-shadow .14s ease}',
      '.zx-sys-modal .ot-ok:hover,.zx-sys-modal #crmConfirmOk:hover,.zx-sys-modal #flashOk:hover{transform:translateY(-1px);box-shadow:0 10px 24px rgba(79,70,229,.35)!important}',
      '.zx-sys-modal.zx-kind-success .ot-ok,.zx-sys-modal.zx-kind-success #flashOk{background:linear-gradient(135deg,#10b981,#0d9488)!important;box-shadow:0 8px 20px rgba(16,185,129,.28)!important}',
      '.zx-sys-modal.zx-kind-warning .ot-ok,.zx-sys-modal.zx-kind-warning #flashOk{background:linear-gradient(135deg,#f59e0b,#ea580c)!important;box-shadow:0 8px 20px rgba(245,158,11,.28)!important}',
      '.zx-sys-modal.zx-kind-error .ot-ok,.zx-sys-modal.zx-kind-danger .ot-ok,.zx-sys-modal.zx-kind-danger #crmConfirmOk,.zx-sys-modal.zx-kind-error #flashOk{background:linear-gradient(135deg,#ef4444,#e11d48)!important;box-shadow:0 8px 20px rgba(239,68,68,.28)!important}',
      '.zx-sys-modal .btn-outline-secondary:not(.ot-copy):not(#crmConfirmCopy):not(#flashCopy){border-radius:999px!important;padding:7px 18px!important;font-weight:700!important;font-size:13px!important;border-color:rgba(148,163,184,.4)!important;color:#475569!important;background:#fff!important}',
      'html[data-theme="dark"] .zx-sys-modal .modal-content,html.dark .zx-sys-modal .modal-content{background:linear-gradient(180deg,#1e293b,#0f172a)!important;border-color:rgba(148,163,184,.24)!important}',
      'html[data-theme="dark"] .zx-sys-modal .modal-header,html.dark .zx-sys-modal .modal-header{background:rgba(30,41,59,.92)!important;border-bottom-color:rgba(148,163,184,.16)!important}',
      'html[data-theme="dark"] .zx-sys-modal .modal-title,html.dark .zx-sys-modal .modal-title,html[data-theme="dark"] .zx-sys-modal .modal-body,html.dark .zx-sys-modal .modal-body{color:#f1f5f9!important}',
      'html[data-theme="dark"] .zx-sys-modal .modal-footer,html.dark .zx-sys-modal .modal-footer{background:rgba(15,23,42,.8)!important}'
    ].join('');
    (document.head || document.documentElement).appendChild(st);
  })();
  function kindOf(t) {
    t = String(t || '');
    if (/失败|错误|出错|异常|无法|不能|拒绝|不对|没有权限|超时/.test(t)) { return 'error'; }
    if (/警告|注意|⚠|过期|即将|小心|扣除|惩罚/.test(t)) { return 'warning'; }
    if (/恭喜|抽中|奖励|解锁|通关|成功|已保存|已完成|已复制|已生成|已发送|已提交|打卡/.test(t)) { return 'success'; }
    return 'info';
  }
  function badgeFor(kind) {
    var map = { success: '🎉', error: '⚠️', danger: '🛡️', warning: '✨', ask: '✏️', question: '💬', info: '💡' };
    return '<span class="zx-m-badge">' + (map[kind] || '💡') + '</span>';
  }
  function mk(title, bodyHtml, okText, cancelText, copyText, kind) {
    var k = kind || 'info';
    var el = document.createElement('div');
    el.className = 'modal fade zx-sys-modal zx-kind-' + k; el.tabIndex = -1;
    el.innerHTML = '<div class="modal-dialog modal-dialog-centered"><div class="modal-content">'
      + '<div class="modal-header"><h6 class="modal-title d-flex align-items-center">' + badgeFor(k) + '<span>' + title + '</span></h6><div class="ms-auto d-flex align-items-center gap-2">'
      + (copyText != null ? '<button type="button" class="btn btn-sm ot-copy" title="复制内容（含页面与时间）"><i class="bi bi-clipboard"></i> 复制</button>' : '')
      + '<button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="关闭"></button></div></div>'
      + '<div class="modal-body">' + bodyHtml + '</div>'
      + '<div class="modal-footer">' + (cancelText ? '<button type="button" class="btn btn-sm btn-outline-secondary" data-bs-dismiss="modal">' + cancelText + '</button>' : '')
      + '<button type="button" class="btn btn-sm btn-primary ot-ok">' + (okText || '确定') + '</button></div></div></div>';
    document.body.appendChild(el);
    if (copyText != null) { window.otCopyBtn(el.querySelector('.ot-copy'), function () { return copyText; }); }
    var mo = window.bootstrap ? new bootstrap.Modal(el) : null;
    el.addEventListener('hidden.bs.modal', function () { el.remove(); });
    return { el: el, show: function () { if (mo) { mo.show(); } else { el.style.display = 'block'; el.classList.add('show'); } },
             hide: function () { if (mo) { mo.hide(); } else { el.remove(); } } };
  }
  function e(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  // otPick({title, label, options: [{value, label, sub}], value}) → Promise<value | null>
  window.otPick = function (o) {
    return new Promise(function (resolve) {
      var opts = o.options || [], cur = o.value, done = false;
      var m = mk(e(o.title || '请选择'), (o.label ? '<div class="small text-secondary mb-2">' + e(o.label) + '</div>' : '')
        + '<input type="search" class="form-control form-control-sm mb-2 ot-q" placeholder="输入关键字搜索…" autocomplete="off">'
        + '<div class="list-group ot-list" style="max-height:320px;overflow:auto"></div>', '确定', '取消');
      var list = m.el.querySelector('.ot-list'), q = m.el.querySelector('.ot-q');
      function draw() {
        var k = (q.value || '').trim().toLowerCase();
        var hits = opts.filter(function (x) { return !k || (String(x.label) + ' ' + String(x.value) + ' ' + String(x.sub || '')).toLowerCase().indexOf(k) >= 0; });
        list.innerHTML = hits.map(function (x) {
          return '<button type="button" class="list-group-item list-group-item-action py-2 d-flex justify-content-between' + (x.value === cur ? ' active' : '') + '" data-v="' + e(x.value) + '">'
            + '<span>' + e(x.label) + '</span>' + (x.sub ? '<span class="small opacity-75">' + e(x.sub) + '</span>' : '') + '</button>';
        }).join('') || '<div class="text-secondary small p-2">没有匹配的</div>';
      }
      list.addEventListener('click', function (ev) { var b = ev.target.closest('[data-v]'); if (!b) { return; } cur = b.dataset.v; draw(); });
      list.addEventListener('dblclick', function (ev) { var b = ev.target.closest('[data-v]'); if (b) { done = true; m.hide(); resolve(b.dataset.v); } });
      q.addEventListener('input', draw);
      q.addEventListener('keydown', function (ev) { if (ev.key === 'Enter') { var f = list.querySelector('[data-v]'); if (f) { done = true; m.hide(); resolve(f.dataset.v); } } });
      m.el.querySelector('.ot-ok').onclick = function () { done = true; m.hide(); resolve(cur == null ? null : cur); };
      m.el.addEventListener('hidden.bs.modal', function () { if (!done) { resolve(null); } });
      m.el.addEventListener('shown.bs.modal', function () { q.focus(); });
      draw(); m.show();
    });
  };
  window.otAsk = function (title, label, value) {
    return new Promise(function (resolve) {
      var done = false, m = mk(e(title), (label ? '<div class="small text-secondary mb-2">' + e(label) + '</div>' : '') + '<input class="form-control ot-in">', '确定', '取消', null, 'ask');
      var inp = m.el.querySelector('.ot-in'); inp.value = value || '';
      function ok() { done = true; m.hide(); resolve(inp.value); }
      m.el.querySelector('.ot-ok').onclick = ok;
      inp.addEventListener('keydown', function (ev) { if (ev.key === 'Enter') { ok(); } });
      m.el.addEventListener('hidden.bs.modal', function () { if (!done) { resolve(null); } });
      m.el.addEventListener('shown.bs.modal', function () { inp.focus(); inp.select(); });
      m.show();
    });
  };
  window.otAlert = function (msg, title) {
    return new Promise(function (resolve) {
      var m = mk(e(title || '提示'), '<div style="white-space:pre-wrap">' + e(msg) + '</div>', '知道了', '', String(msg == null ? '' : msg), kindOf((title || '') + ' ' + msg));
      m.el.querySelector('.ot-ok').onclick = function () { m.hide(); };
      m.el.addEventListener('hidden.bs.modal', function () { resolve(); });
      m.show();
    });
  };
  window.otConfirm = function (msg, title) {
    return new Promise(function (resolve) {
      var done = false, m = mk(e(title || '请确认'), '<div style="white-space:pre-wrap">' + e(msg) + '</div>', '确定', '取消', String(msg == null ? '' : msg),
                               /删除|清空|不可恢复|无法恢复|重启|停用|作废|断开/.test(String(msg) + (title || '')) ? 'danger' : 'question');
      m.el.querySelector('.ot-ok').onclick = function () { done = true; m.hide(); resolve(true); };
      m.el.addEventListener('hidden.bs.modal', function () { if (!done) { resolve(false); } });
      m.show();
    });
  };
})();
}

(function () {
  if (window.otNative) { return; }
  var N = { alert: window.alert.bind(window), confirm: window.confirm.bind(window), prompt: window.prompt.bind(window) };
  window.otNative = N;
  var replay = null;                       // 重放中：{ answers: [...], i: 下一个要用的答案 }
  var QK = 'ot_alert_q';

  function ready() { return !!(window.otConfirm && window.otAsk && window.otAlert && window.bootstrap); }
  function str(m) { return m == null ? '' : String(m); }

  function grab() {
    var ev = window.event;
    if (!ev || !ev.type || !ev.target) { return null; }
    if (!/^(click|submit|change|input|keydown|keyup|keypress|dblclick)$/.test(ev.type)) { return null; }
    return { type: ev.type, target: ev.target, submitter: ev.submitter || null,
             init: { bubbles: true, cancelable: true, ctrlKey: ev.ctrlKey, shiftKey: ev.shiftKey, altKey: ev.altKey,
                     metaKey: ev.metaKey, key: ev.key, code: ev.code } };
  }

  function redo(c, answers) {
    replay = { answers: answers, i: 0 };
    try {
      var t = c.target;
      if (!t.isConnected) { return; }
      if (c.type === 'submit') {
        if (t.requestSubmit) { t.requestSubmit(c.submitter && c.submitter.form === t ? c.submitter : undefined); } else { t.submit(); }
      } else if (c.type === 'click') {
        if (typeof t.click === 'function') { t.click(); } else { t.dispatchEvent(new MouseEvent('click', c.init)); }
      } else if (c.type === 'dblclick') {
        t.dispatchEvent(new MouseEvent('dblclick', c.init));
      } else if (/^key/.test(c.type)) {
        t.dispatchEvent(new KeyboardEvent(c.type, c.init));
      } else {
        t.dispatchEvent(new Event(c.type, c.init));
      }
    } finally {
      replay = null;
    }
  }

  function ask(kind, msg, def) {
    if (replay && replay.i < replay.answers.length) { return replay.answers[replay.i++]; }
    var c = grab();
    if (!c || !ready()) { return kind === 'confirm' ? N.confirm(msg) : N.prompt(msg, def); }
    var prev = replay ? replay.answers.slice(0, replay.i) : [];
    var p = kind === 'confirm' ? window.otConfirm(str(msg)) : window.otAsk('请填写', str(msg), def == null ? '' : str(def));
    p.then(function (v) {
      if (kind === 'confirm' && !v) { return; }
      if (kind === 'prompt' && v === null) { return; }
      setTimeout(function () { redo(c, prev.concat([kind === 'confirm' ? true : v])); }, 30);
    });
    return kind === 'confirm' ? false : null;
  }

  // confirm 由 confirm_modal.js 接管（2026-09-21 起，删除类操作红色按钮）；这里只管 prompt 和 alert
  window.prompt = function (msg, def) { return ask('prompt', msg, def); };

  function qGet() { try { return JSON.parse(sessionStorage.getItem(QK) || '[]') || []; } catch (e) { return []; } }
  function qSet(a) { try { if (a.length) { sessionStorage.setItem(QK, JSON.stringify(a.slice(-5))); } else { sessionStorage.removeItem(QK); } } catch (e) { /* 隐私模式 */ } }
  function showAlert(m) {
    var id = Date.now() + Math.random();
    qSet(qGet().concat([{ id: id, m: m }]));
    return window.otAlert(m).then(function () { qSet(qGet().filter(function (x) { return x.id !== id; })); });
  }
  window.alert = function (msg) {
    if (!ready()) { return N.alert(msg); }
    showAlert(str(msg));
  };
  // 上一页弹出来还没来得及看就跳走了的提示：这一页接着弹（依次弹，不叠在一起）
  function drain() {
    var q = qGet();
    if (!q.length || !ready()) { return; }
    qSet([]);
    var chain = Promise.resolve();
    q.forEach(function (x) { chain = chain.then(function () { return showAlert(x.m); }); });
  }
  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', function () { setTimeout(drain, 200); }); } else { setTimeout(drain, 200); }
})();

/* ── otPanel({title, body, footer, width, cls, bodyCls, onClose})：页面自己拼的业务弹窗统一用它（2026-10-18「这个弹窗就不行，检查其余的弹窗，做到跟 CRM 标准化弹窗一样」）。
 *   外观就是 CRM 标准弹窗（Bootstrap .modal-header 标题 + ×、.modal-body、.modal-footer 取消在左 / 主按钮在右、遮罩、可拖动标题栏）；
 *   不依赖 bootstrap.Modal 的显示 / 隐藏，返回的元素直接 .remove() 就关（老代码习惯这样关），也可调 m.close()。
 *   点遮罩、点 × / 任何 [data-x]、按 Esc 都会关；body 里的内容用 bodyCls 带上页面自己的样式作用域（如路由器监控的 .nm）。
 *   返回的元素里：.modal-content 同时带 .ot-panel-box（调宽度用）、.modal-body 带 .dbody（填内容用）。 */
if (!window.otPanel) {
  window.otPanel = function (o) {
    o = o || {};
    var m = document.createElement('div');
    m.className = 'modal ot-panel d-block'; m.tabIndex = -1; m.setAttribute('role', 'dialog');
    m.innerHTML = '<div class="modal-dialog"><div class="modal-content ot-panel-box ' + (o.cls || '') + '" style="width:' + (o.width || 'min(560px,96vw)') + '">'
      + '<div class="modal-header"><h5 class="modal-title">' + (o.title || '') + '</h5><button type="button" class="btn-close" data-x aria-label="关闭"></button></div>'
      + '<div class="modal-body dbody ' + (o.bodyCls || '') + '">' + (o.body || '') + '</div>'
      + (o.footer ? '<div class="modal-footer">' + o.footer + '</div>' : '') + '</div></div>';
    (o.parent || document.body).appendChild(m);
    m.style.zIndex = String(window.otTopZ(m) + 10);           // 从别的弹窗里再开：叠在它上面
    var done = false;
    function close() { if (done) { return; } done = true; m.remove(); document.removeEventListener('keydown', esc); if (o.onClose) { try { o.onClose(m); } catch (e) { /* 关的时候别再抛 */ } } }
    function esc(e) { if (e.key === 'Escape' && document.body.contains(m) && !document.querySelector('.modal.show')) { close(); } }
    document.addEventListener('keydown', esc);
    m.addEventListener('click', function (e) {
      if (e.target === m || e.target.classList.contains('modal-dialog') || e.target.closest('[data-x]')) { close(); }
    });
    // 老代码直接 m.remove() 关：照样触发收尾（清定时器 / 解绑 Esc）
    var rm = m.remove.bind(m);
    m.remove = function () { if (!done) { done = true; document.removeEventListener('keydown', esc); rm(); if (o.onClose) { try { o.onClose(m); } catch (e) { /* noop */ } } } else { rm(); } };
    m.close = close;
    return m;
  };
}

/* ── otToast(文字, 类型)：右上角轻提示，几秒后自己消失（类型：success / danger / info / warning）── */
if (!window.otToast) {
  window.otToast = function (msg, kind, ms) {
    var box = document.getElementById('otToastBox');
    if (!box) {
      box = document.createElement('div'); box.id = 'otToastBox';
      box.style.cssText = 'position:fixed;top:64px;right:16px;z-index:4000;display:flex;flex-direction:column;gap:8px;max-width:min(420px,90vw)';
      document.body.appendChild(box);
    }
    var el = document.createElement('div');
    el.className = 'alert alert-' + (kind || 'success') + ' shadow py-2 px-3 mb-0 small d-flex align-items-start';
    el.style.cssText = 'transition:opacity .3s;word-break:break-all';
    var ic = document.createElement('span');            // ★ 2026-10-09 3D 小图标（关掉 3D 图标时不显示）
    ic.className = 'i3d i3d-' + ({ danger: 'error', warning: 'warning', info: 'info' }[kind] || 'success');
    var tx = document.createElement('span'); tx.textContent = msg == null ? '' : String(msg);
    el.appendChild(ic); el.appendChild(tx);
    box.appendChild(el);
    setTimeout(function () { el.style.opacity = '0'; setTimeout(function () { el.remove(); }, 350); }, ms || 4500);
  };
}

/* ── otPrintPreview(网址, 标题, PDF 下载地址)：打印 / 存 PDF 在当前页弹窗里预览（不新开页面），弹窗里也能一键新窗口打开 ──
   ★ 2026-10-20「打印存 PDF 文档弹窗但是不能新开页面，同时也可以新开页面」。网址自动带 embed=1（打印页去掉自己的按钮条）。 */
if (!window.otPrintPreview) {
  window.otPrintPreview = function (url, title, pdfUrl) {
    var sep = url.indexOf('?') >= 0 ? '&' : '?';
    var el = document.createElement('div');
    el.className = 'modal fade'; el.tabIndex = -1;
    el.innerHTML = '<div class="modal-dialog modal-xl modal-dialog-scrollable" style="max-width:min(1000px,96vw)"><div class="modal-content" style="height:92vh">'
      + '<div class="modal-header py-2"><span class="modal-title fs-6 fw-semibold"></span>'
      + '<div class="ms-auto d-flex gap-2 me-2">'
      + '<button type="button" class="btn btn-primary btn-sm ot-pp-print"><i class="bi bi-printer"></i> 打印 / 存 PDF</button>'
      + (pdfUrl ? '<a class="btn btn-outline-primary btn-sm ot-pp-pdf"><i class="bi bi-file-earmark-pdf"></i> 下载 PDF</a>' : '')
      + '<a class="btn btn-outline-secondary btn-sm ot-pp-new" target="_blank" rel="noopener"><i class="bi bi-box-arrow-up-right"></i> 新窗口打开</a></div>'
      + '<button type="button" class="btn-close" data-bs-dismiss="modal"></button></div>'
      + '<div class="modal-body p-0" style="background:#e5e7eb"><iframe class="ot-pp-frame" style="width:100%;height:100%;border:0;background:#fff"></iframe></div></div></div>';
    el.querySelector('.modal-title').textContent = title || '打印预览';
    var fr = el.querySelector('.ot-pp-frame');
    fr.src = url + sep + 'embed=1';
    el.querySelector('.ot-pp-new').href = url;
    if (pdfUrl) { el.querySelector('.ot-pp-pdf').href = pdfUrl; }
    el.querySelector('.ot-pp-print').onclick = function () {
      try { fr.contentWindow.focus(); fr.contentWindow.print(); } catch (e) { window.open(url, '_blank'); }
    };
    document.body.appendChild(el);
    var mo = new bootstrap.Modal(el);
    el.addEventListener('hidden.bs.modal', function () { el.remove(); });
    mo.show();
    return false;
  };
}


/* ── 弹窗叠放顺序（2026-10-21 现场：「点保存一直没有反应，关闭后才发现提示窗在设置窗口下面……原先也出现过，需要一次性解决，提示窗肯定需要在设置窗口最上面」）──
 *   根因：页面自己拼的业务弹窗 otPanel 是 z-index 1060，而系统提示 otAlert / otConfirm / otAsk / otPick 和其它 Bootstrap 弹窗是 1055 —— 在设置窗口里点保存，
 *   出错提示弹出来却压在设置窗口下面，看着像「没反应」。
 *   一次性解决：任何弹窗（Bootstrap .modal、otPanel、系统提示）打开时，都排到当前所有可见弹窗的最上面（遮罩跟着排在它下面一层）；轻提示 otToast 永远最上层。 */
window.otTopZ = function (except) {
  var z = 1055;
  document.querySelectorAll('.modal.show, .modal.d-block, .ot-panel, .offcanvas.show, [data-ot-layer]').forEach(function (m) {
    if (m === except || !m.isConnected) { return; }
    var cs = window.getComputedStyle(m);
    if (cs.display === 'none' || cs.visibility === 'hidden') { return; }
    var v = parseInt(cs.zIndex, 10) || 0;
    if (v > z) { z = v; }
  });
  // 页面自己画的全屏遮罩 / 大面板（直接挂在 body 下、position:fixed、占大半屏）也算：从它里面弹的提示一样要在它上面
  var vw = window.innerWidth, vh = window.innerHeight;
  Array.prototype.forEach.call(document.body ? document.body.children : [], function (m) {
    if (m === except || m.id === 'otToastBox' || m.classList.contains('modal-backdrop')) { return; }
    var cs = window.getComputedStyle(m);
    if (cs.position !== 'fixed' || cs.display === 'none' || cs.visibility === 'hidden' || cs.pointerEvents === 'none') { return; }   // 水印层（点不到的）不算
    var r = m.getBoundingClientRect();
    if (r.width * r.height < vw * vh * 0.25) { return; }
    var v = parseInt(cs.zIndex, 10) || 0;
    if (v > z && v < 1000000) { z = v; }
  });
  return z;
};
(function () {
  function lift(e) {
    var el = e.target;
    if (!el || !el.classList || !el.classList.contains('modal')) { return; }
    var z = window.otTopZ(el) + 10;
    el.style.zIndex = String(z);
    var fix = function () {
      var bds = document.querySelectorAll('.modal-backdrop');
      var bd = bds[bds.length - 1];
      if (bd) { bd.style.zIndex = String(z - 5); }
    };
    setTimeout(fix, 0);
    el.addEventListener('shown.bs.modal', fix, { once: true });
  }
  document.addEventListener('show.bs.modal', lift, true);
})();

/* ── 表格里的「更多」下拉被表格滚动框裁掉（2026-10-23「我的任务更多展开的字段无法正常显示」）──
 *   表格包在 .table-responsive / .table-scroll-container（overflow:auto）里时，下拉菜单超出框就被切掉、只露一条边。
 *   全站统一：这类下拉第一次点开前改用 fixed 定位（菜单浮在页面最上层，跟着按钮位置），已经显式配过的不动。 */
(function () {
  // 挂在 window 的捕获阶段：Bootstrap 自己的下拉处理挂在 document 的捕获阶段，要比它更早改好配置
  window.addEventListener('click', function (e) {
    var t = e.target && e.target.closest ? e.target.closest('[data-bs-toggle="dropdown"]') : null;
    if (!t || t.hasAttribute('data-bs-popper-config') || t.dataset.otFixed) { return; }
    if (!t.closest('.table-responsive, .table-scroll-container, .nm-tw, [style*="overflow"]')) { return; }
    t.dataset.otFixed = '1';
    t.setAttribute('data-bs-popper-config', '{"strategy":"fixed"}');
    try { var inst = window.bootstrap && bootstrap.Dropdown.getInstance(t); if (inst) { inst.dispose(); } } catch (x) { /* 还没建过就算了 */ }
  }, true);
})();
