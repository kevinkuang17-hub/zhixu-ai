/* ★ 2026-10-09「个人资料更改密码，以及其余模块更改密码需要实现自动生成密码」——
 * 全站统一：页面上凡是「新密码」框（name=new_password，或带 data-pwgen 的框），旁边自动加一个「生成」按钮：
 *   · 生成 14 位强密码（大写 + 小写 + 数字 + 符号，去掉 0/O/l/1 这类容易看错的字），满足系统密码策略；
 *   · 同一个表单里的「再输一次」框（confirm_password / confirm / data-pwgen-confirm）一起填好；
 *   · 两个框都切成明文显示（看得见才记得住），并复制到剪贴板。
 * 后来动态插进页面的框（弹窗里的改密码）也认（MutationObserver）。新模块只要用 name=new_password 或加 data-pwgen 就自动有。 */
(function () {
  if (window.__pwgen) { return; }
  window.__pwgen = true;
  var U = 'ABCDEFGHJKLMNPQRSTUVWXYZ', L = 'abcdefghijkmnpqrstuvwxyz', D = '23456789', S = '!@#$%*?-_';
  function rnd(n) {
    try { var a = new Uint32Array(1); window.crypto.getRandomValues(a); return a[0] % n; } catch (e) { return Math.floor(Math.random() * n); }
  }
  function pick(s) { return s.charAt(rnd(s.length)); }
  window.otGenPassword = function (len, kind) {
    if (kind === 'digits') { var d = ''; for (var k = 0; k < (len || 6); k++) { d += pick('0123456789'); } return d; }
    len = Math.max(len || 14, 8);
    var all = U + L + D + S, out = [pick(U), pick(L), pick(D), pick(S)];
    while (out.length < len) { out.push(pick(all)); }
    for (var i = out.length - 1; i > 0; i--) { var j = rnd(i + 1), t = out[i]; out[i] = out[j]; out[j] = t; }
    return out.join('');
  };
  function confirmOf(inp) {
    var f = inp.form || inp.closest('form, .modal, .card') || document;
    var sel = inp.getAttribute('data-pwgen-confirm');
    return (sel && f.querySelector(sel)) || f.querySelector('input[name="confirm_password"], input[name="confirm"], input[name="p2"], input[name="new_password2"]');
  }
  function attach(inp) {
    if (inp.__pwgen || inp.disabled || inp.readOnly) { return; }
    inp.__pwgen = true;
    var kind = inp.getAttribute('data-pwgen') === 'digits' ? 'digits' : '';
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'btn btn-outline-secondary' + (/form-control-sm/.test(inp.className) ? ' btn-sm' : '') + ' ot-pwgen';
    btn.title = '自动生成强密码（同时填好「再输一次」，并复制）';
    btn.innerHTML = '<i class="bi bi-magic"></i> 生成';
    var p = inp.parentElement;
    if (p && p.classList.contains('input-group')) {
      p.appendChild(btn);
    } else {
      var g = document.createElement('div');
      g.className = 'input-group' + (/form-control-sm/.test(inp.className) ? ' input-group-sm' : '');
      p.insertBefore(g, inp); g.appendChild(inp); g.appendChild(btn);
    }
    btn.addEventListener('click', function () {
      var pw = window.otGenPassword(kind ? 6 : 14, kind);
      var c = confirmOf(inp);
      [inp, c].forEach(function (x) {
        if (!x) { return; }
        x.value = pw; x.type = 'text';
        x.dispatchEvent(new Event('input', { bubbles: true })); x.dispatchEvent(new Event('change', { bubbles: true }));
      });
      var done = function (ok) {
        var msg = '已生成新密码：' + pw + (ok ? '（已复制）' : '') + ' —— 保存前先记下来';
        if (window.otToast) { window.otToast(msg, 'success', 8000); }
      };
      try { navigator.clipboard.writeText(pw).then(function () { done(true); }, function () { done(false); }); } catch (e) { done(false); }
    });
  }
  function scan(root) {
    (root.querySelectorAll ? root : document).querySelectorAll('input[name="new_password"], input[data-pwgen]').forEach(attach);
  }
  document.addEventListener('DOMContentLoaded', function () {
    scan(document);
    if (window.MutationObserver) {
      new MutationObserver(function (ms) {
        ms.forEach(function (m) { m.addedNodes.forEach(function (n) { if (n.nodeType === 1) { scan(n); } }); });
      }).observe(document.body, { childList: true, subtree: true });
    }
  });
})();
