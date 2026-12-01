/* 防浏览器自动填充（全局兜底）—— 2026-09-21 现场："手动开通账号会自动填写账号信息，检查其余模块，
 * 除非特殊设计的，不然不能自动填写"。
 * 浏览器看到"文本框 + 密码框"就当成登录表单，把保存的 CRM 登录账号密码填进去 ——
 * 开号时填成 admin、设置页里可能把登录密码填进 API Key / SMTP 密码框，一保存就覆盖了真正的值。
 * 模板里已逐个标好；这里兜住动态生成的、以后新加却忘了标的：
 *   · 密码框：除明确标了 current-password（登录用）外，一律 new-password（Chrome 对密码框不认 off）；
 *   · 同一表单里、排在密码框前面且没写 autocomplete 的文本/邮箱框 → off（免得被当成"用户名"连带填上）。
 */
(function () {
  function guard(root) {
    var pws = (root.querySelectorAll ? root.querySelectorAll('input[type="password"]') : []);
    Array.prototype.forEach.call(pws, function (pw) {
      if (pw.getAttribute('autocomplete') === 'current-password') return;
      pw.setAttribute('autocomplete', 'new-password');
      var scope = pw.form || pw.closest('.modal, .card, body');
      if (!scope) return;
      var ins = scope.querySelectorAll('input[type="text"], input[type="email"], input:not([type])');
      Array.prototype.forEach.call(ins, function (t) {
        if (t.hasAttribute('autocomplete')) return;
        if (t.compareDocumentPosition(pw) & Node.DOCUMENT_POSITION_FOLLOWING) t.setAttribute('autocomplete', 'off');
      });
    });
  }
  function start() {
    guard(document);
    if (window.MutationObserver) {
      new MutationObserver(function (ms) {
        ms.forEach(function (m) { Array.prototype.forEach.call(m.addedNodes, function (n) { if (n.nodeType === 1) guard(n.parentNode || n); }); });
      }).observe(document.body, { childList: true, subtree: true });
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
