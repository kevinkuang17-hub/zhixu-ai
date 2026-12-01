/* ★ 2026-11-10「页面需要固定，不管孩子如何点击都是一样大小，也不能被移开」：孩子端网页（电脑锁屏里用受控 Edge 打开）
   不让缩放：Ctrl + 滚轮、Ctrl + 加 / 减 / 0、触摸板 / 触屏两指捏合都拦下；图片、文字不能拖走。 */
(function () {
  'use strict';
  window.addEventListener('wheel', function (e) { if (e.ctrlKey) { e.preventDefault(); } }, { passive: false });
  window.addEventListener('keydown', function (e) {
    if ((e.ctrlKey || e.metaKey) && ['+', '-', '=', '_', '0', 'Add', 'Subtract'].indexOf(e.key) >= 0) { e.preventDefault(); }
  }, true);
  ['gesturestart', 'gesturechange', 'gestureend'].forEach(function (n) { document.addEventListener(n, function (e) { e.preventDefault(); }, { passive: false }); });
  document.addEventListener('touchmove', function (e) { if (e.touches && e.touches.length > 1) { e.preventDefault(); } }, { passive: false });
  document.addEventListener('dragstart', function (e) { var t = e.target; if (t && (t.tagName === 'IMG' || t.tagName === 'A' || t.nodeType === 3)) { e.preventDefault(); } });
  var st = document.createElement('style');
  st.textContent = 'html{touch-action:pan-x pan-y;-ms-content-zooming:none;-webkit-text-size-adjust:100%;text-size-adjust:100%}img{-webkit-user-drag:none;user-select:none}';
  (document.head || document.documentElement).appendChild(st);
})();
