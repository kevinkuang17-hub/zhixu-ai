/* ★ 2026-10-24「新的模版图标还不是 3D 的」：.e3d-scope 里文字中的 emoji（按钮、标题、提示）换成 3D 图（Fluent Emoji 3D，static/icons3d/e/）。
   右上角「主题 → 3D 图标」关着（html 没有 icons-3d 类）时不换；输入框 / 代码 / 下拉选项里的不动。图表由 tools/build_emoji3d.py 生成。 */
(function () {
  var MAP = /*MAP*/{"ℹ": "2139", "⏳": "23f3", "⚠": "26a0", "⚡": "26a1", "✅": "2705", "✔": "2714", "❌": "274c", "⬇": "2b07", "🎛": "1f39b", "💾": "1f4be", "📋": "1f4cb", "📍": "1f4cd", "📝": "1f4dd", "📟": "1f4df", "📡": "1f4e1", "📤": "1f4e4", "📥": "1f4e5", "🔍": "1f50d", "🔐": "1f510", "🔧": "1f527", "🔴": "1f534", "🕘": "1f558", "🖥": "1f5a5", "🚀": "1f680", "🚫": "1f6ab", "🛰": "1f6f0", "🟢": "1f7e2", "🧩": "1f9e9", "🩺": "1fa7a"}/*END*/;
  var keys = Object.keys(MAP).sort(function (a, b) { return b.length - a.length; });
  if (!keys.length) { return; }
  var re = new RegExp('(' + keys.map(function (k) { return k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }).join('|') + ')️?', 'g');
  var base = (document.currentScript && document.currentScript.src || '/static/emoji3d.js').replace(/emoji3d\.js.*$/, 'icons3d/e/');
  var SKIP = { PRE: 1, CODE: 1, TEXTAREA: 1, SCRIPT: 1, STYLE: 1, OPTION: 1, SELECT: 1, INPUT: 1 };
  function conv(root) {
    if (!document.documentElement.classList.contains('icons-3d')) { return; }
    var w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
      acceptNode: function (n) {
        for (var p = n.parentNode; p && p !== root.parentNode; p = p.parentNode) { if (SKIP[p.nodeName] || (p.isContentEditable)) { return NodeFilter.FILTER_REJECT; } }
        re.lastIndex = 0; return re.test(n.nodeValue) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP;
      } });
    var list = [], n;
    while ((n = w.nextNode())) { list.push(n); }
    list.forEach(function (t) {
      var s = t.nodeValue, frag = document.createDocumentFragment(), last = 0, m;
      re.lastIndex = 0;
      while ((m = re.exec(s))) {
        if (m.index > last) { frag.appendChild(document.createTextNode(s.slice(last, m.index))); }
        var img = document.createElement('img');
        img.className = 'e3d'; img.alt = m[0]; img.draggable = false; img.src = base + MAP[m[1]] + '.webp';
        frag.appendChild(img); last = m.index + m[0].length;
      }
      if (last < s.length) { frag.appendChild(document.createTextNode(s.slice(last))); }
      if (t.parentNode) { t.parentNode.replaceChild(frag, t); }
    });
  }
  function watch(sc) {
    conv(sc);
    var pend = false;
    new MutationObserver(function () {
      if (pend) { return; } pend = true;
      (window.requestAnimationFrame || setTimeout)(function () { pend = false; conv(sc); });
    }).observe(sc, { childList: true, subtree: true, characterData: true });
  }
  function start() {
    document.querySelectorAll('.e3d-scope').forEach(function (x) { x._e3d = 1; watch(x); });
    new MutationObserver(function (ms) {                       // 后来才出现的 .e3d-scope（弹窗）也换
      ms.forEach(function (m) { m.addedNodes.forEach(function (n) {
        if (n.nodeType !== 1) { return; }
        var l = n.matches && n.matches('.e3d-scope') ? [n] : [];
        l = l.concat(Array.prototype.slice.call(n.querySelectorAll ? n.querySelectorAll('.e3d-scope') : []));
        l.forEach(function (x) { if (!x._e3d) { x._e3d = 1; watch(x); } });
      }); });
    }).observe(document.body, { childList: true, subtree: true });
    var st = document.createElement('style');
    st.textContent = 'img.e3d{width:1.2em;height:1.2em;vertical-align:-.25em;display:inline-block;margin:0 .05em;filter:drop-shadow(0 1px 1px rgba(0,0,0,.18));pointer-events:none}';
    document.head.appendChild(st);
  }
  window.otEmoji3d = conv;
  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', start); } else { start(); }
})();
