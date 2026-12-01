/* 全站图片看大图（2026-10-22 现场：「人脸查看需要是可以弹窗，然后多个图像可以往左往右看，其余模块也是一样做」）。
 *
 * 规则：页面上的照片 / 截图一律点开在**页面里的弹层**看大图，同一组的可以 ‹ › 翻、键盘左右翻、手机左右滑；不再新开标签页。
 * 用法（后端不用改）：
 *   ① <a href="大图地址" data-lightbox="组名" data-caption="说明"><img src="缩略图"></a>   —— 同组的一起翻
 *   ② <a href="大图地址"><img ...></a>                                                  —— 链接里套着图片的，自动算一组（同一个容器 / 表格行）
 *   ③ <img src="..." data-lightbox="组名">                                              —— 没有链接的图片，点它看大图
 * 不想接管：<a data-lightbox="off">。
 */
(function (global) {
  'use strict';
  var IMG_RE = /\.(png|jpe?g|gif|webp|bmp|svg)(\?.*)?$/i;
  var box = null, items = [], cur = 0, startX = null;

  function esc(s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }

  function build() {
    if (box) return box;
    box = document.createElement('div');
    box.className = 'ot-lightbox';
    box.style.cssText = 'position:fixed;inset:0;z-index:2000;display:none;background:rgba(10,12,16,.92);align-items:center;justify-content:center;flex-direction:column;user-select:none';
    box.innerHTML =
      '<button type="button" class="lb-x" title="关闭 (Esc)" style="position:absolute;top:12px;right:16px;border:0;background:transparent;color:#fff;font-size:34px;line-height:1;cursor:pointer">&times;</button>' +
      '<button type="button" class="lb-prev" title="上一张 (←)" style="position:absolute;left:10px;top:50%;transform:translateY(-50%);border:0;background:rgba(255,255,255,.14);color:#fff;font-size:30px;width:52px;height:72px;border-radius:8px;cursor:pointer">&#8249;</button>' +
      '<button type="button" class="lb-next" title="下一张 (→)" style="position:absolute;right:10px;top:50%;transform:translateY(-50%);border:0;background:rgba(255,255,255,.14);color:#fff;font-size:30px;width:52px;height:72px;border-radius:8px;cursor:pointer">&#8250;</button>' +
      '<img class="lb-img" alt="" style="max-width:92vw;max-height:80vh;border-radius:8px;box-shadow:0 10px 40px rgba(0,0,0,.5);background:#111">' +
      '<div class="lb-cap" style="color:#e5e7eb;margin-top:12px;font-size:14px;max-width:92vw;text-align:center"></div>' +
      '<div class="lb-cnt" style="color:#9ca3af;margin-top:4px;font-size:13px"></div>' +
      '<a class="lb-dl" target="_blank" rel="noopener" style="color:#93c5fd;margin-top:6px;font-size:13px">在新标签页打开 / 下载</a>';
    document.body.appendChild(box);
    box.querySelector('.lb-x').addEventListener('click', close);
    box.querySelector('.lb-prev').addEventListener('click', function (e) { e.stopPropagation(); go(-1); });
    box.querySelector('.lb-next').addEventListener('click', function (e) { e.stopPropagation(); go(1); });
    box.addEventListener('click', function (e) { if (e.target === box) close(); });
    box.addEventListener('touchstart', function (e) { startX = e.touches[0].clientX; }, { passive: true });
    box.addEventListener('touchend', function (e) {
      if (startX == null) return;
      var dx = e.changedTouches[0].clientX - startX; startX = null;
      if (Math.abs(dx) > 40) go(dx < 0 ? 1 : -1);
    });
    document.addEventListener('keydown', function (e) {
      if (!box || box.style.display === 'none') return;
      if (e.key === 'Escape') close();
      else if (e.key === 'ArrowLeft') go(-1);
      else if (e.key === 'ArrowRight') go(1);
    });
    return box;
  }

  function show() {
    var it = items[cur];
    if (!it) return;
    var b = build();
    b.querySelector('.lb-img').src = it.src;
    b.querySelector('.lb-cap').textContent = it.caption || '';
    b.querySelector('.lb-cnt').textContent = items.length > 1 ? (cur + 1) + ' / ' + items.length + '　（← → 翻看，Esc 关闭）' : '';
    b.querySelector('.lb-dl').href = it.src;
    b.querySelector('.lb-prev').style.display = b.querySelector('.lb-next').style.display = items.length > 1 ? '' : 'none';
    b.style.display = 'flex';
    // 预加载前后一张
    [cur - 1, cur + 1].forEach(function (k) { if (items[k]) { var im = new Image(); im.src = items[k].src; } });
  }

  function go(d) { if (!items.length) return; cur = (cur + d + items.length) % items.length; show(); }
  function close() { if (box) box.style.display = 'none'; }

  function open(list, index) {
    items = list.filter(function (x) { return x && x.src; });
    cur = Math.max(0, Math.min(items.length - 1, index || 0));
    if (items.length) show();
  }

  function srcOf(el) {
    if (el.tagName === 'A') return el.getAttribute('href') || '';
    return el.getAttribute('data-src') || el.getAttribute('src') || '';
  }

  function groupOf(el) {
    var g = el.getAttribute('data-lightbox');
    if (g && g !== 'auto') return { key: 'g:' + g, nodes: document.querySelectorAll('[data-lightbox="' + g.replace(/"/g, '') + '"]') };
    // 自动分组：同一个表格行 / 同一个卡片 / 同一个容器里「链接套图片」的一起翻
    var scope = el.closest('tr, .card, figure, .lb-group, .modal-body, .col, .row, section') || document.body;
    return { key: 'auto', nodes: scope.querySelectorAll('a[href] > img, img[data-lightbox], a[data-lightbox]') };
  }

  function isTarget(el) {
    if (!el) return false;
    if (el.getAttribute('data-lightbox') === 'off') return false;
    if (el.tagName === 'A') {
      if (el.hasAttribute('data-lightbox')) return IMG_RE.test(el.getAttribute('href') || '') || el.querySelector('img') || el.hasAttribute('data-lightbox');
      return !!el.querySelector('img') && !el.getAttribute('download') && !/\.(pdf|zip|xlsx?|docx?|pptx?|csv|mp4|mp3)(\?|$)/i.test(el.getAttribute('href') || '');
    }
    if (el.tagName === 'IMG') return el.hasAttribute('data-lightbox');
    return false;
  }

  document.addEventListener('click', function (e) {
    var el = e.target.closest('a, img[data-lightbox]');
    if (!el || !isTarget(el)) return;
    if (el.tagName === 'IMG' && el.closest('a')) el = el.closest('a');
    var g = groupOf(el);
    var list = [], index = 0;
    Array.prototype.forEach.call(g.nodes, function (n) {
      var node = n.tagName === 'IMG' && n.closest('a') ? n.closest('a') : n;
      if (!isTarget(node)) return;
      var src = srcOf(node);
      if (!src) return;
      if (list.some(function (x) { return x.node === node; })) return;
      if (node === el) index = list.length;
      var img = node.tagName === 'IMG' ? node : node.querySelector('img');
      list.push({ src: src, node: node, caption: node.getAttribute('data-caption') || node.getAttribute('title') || (img && img.getAttribute('alt')) || '' });
    });
    if (!list.length) list = [{ src: srcOf(el), node: el, caption: el.getAttribute('data-caption') || el.getAttribute('title') || '' }];
    e.preventDefault();
    open(list, index);
  }, true);

  global.otLightbox = { open: open, close: close };
})(window);
