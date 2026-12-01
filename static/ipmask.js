/* IP 打码（2026-10-12「IP 需要可以打码」）：截图 / 投屏 / 给别人看时，页面上的 IP 只留前两段（14.127.*.*）。
 * OTIPMask.attach(根元素)：根元素里现在和以后出现的文字、悬停提示（title）里的 IP 都打码；输入框里的不动（要编辑）。
 * 开关记在本机（localStorage nm_ipmask），路由器监控各页、大屏共用；关掉后页面重画即恢复。
 */
(function () {
  'use strict';
  if (window.OTIPMask) { return; }
  var K = 'nm_ipmask';
  var V4 = /\b(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})\b/g;
  var V6 = /\b([0-9a-fA-F]{1,4}):([0-9a-fA-F]{1,4}):(?:[0-9a-fA-F]{0,4}:){1,6}[0-9a-fA-F]{0,4}\b/g;
  function on() { try { return localStorage.getItem(K) === '1'; } catch (e) { return false; } }
  function set(v) { try { localStorage.setItem(K, v ? '1' : '0'); } catch (e) { /* 无痕模式 */ } }
  function mask(s) {
    if (!s || (s.indexOf('.') < 0 && s.indexOf(':') < 0)) { return s; }
    return String(s).replace(V4, function (m, a, b, c, d) { return (+a <= 255 && +b <= 255 && +c <= 255 && +d <= 255) ? a + '.' + b + '.*.*' : m; })
      .replace(V6, function (m, a, b) { return a + ':' + b + ':****'; });
  }
  var SKIP = { SCRIPT: 1, STYLE: 1, TEXTAREA: 1, INPUT: 1, SELECT: 1, OPTION: 1 };
  function walk(node) {
    if (!on() || !node) { return; }
    if (node.nodeType === 3) {
      var p = node.parentNode;
      if (p && !SKIP[p.nodeName] && !(p.closest && p.closest('[data-noipmask],[contenteditable=true]'))) {
        var t = mask(node.nodeValue); if (t !== node.nodeValue) { node.nodeValue = t; }
      }
      return;
    }
    if (node.nodeType !== 1 || SKIP[node.nodeName] || (node.closest && node.closest('[data-noipmask]'))) { return; }
    if (node.hasAttribute && node.hasAttribute('title')) { var tt = mask(node.getAttribute('title')); if (tt !== node.getAttribute('title')) { node.setAttribute('title', tt); } }
    for (var c = node.firstChild; c; c = c.nextSibling) { walk(c); }
  }
  function attach(root) {
    root = root || document.body;
    if (!root || root.__otIpm) { return; }
    root.__otIpm = true;
    walk(root);
    new MutationObserver(function (ms) {
      if (!on()) { return; }
      ms.forEach(function (m) {
        if (m.type === 'characterData') { walk(m.target); }
        else if (m.type === 'attributes') {
          var el = m.target, ot = el.getAttribute('title'), tt = mask(ot);
          if (tt !== ot && !(el.closest && el.closest('[data-noipmask]'))) { el.setAttribute('title', tt); }
        }
        else { Array.prototype.forEach.call(m.addedNodes, walk); }
      });
    }).observe(root, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ['title'] });
  }
  window.OTIPMask = { attach: attach, on: on, set: set, mask: mask, apply: function (root) { walk(root || document.body); } };
})();
