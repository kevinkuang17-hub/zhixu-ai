/* ★ 2026-11-10「宠物在任何页面展示的时候都是需要可以自己转动，跟电脑端显示一样」
   所有页面（家长看板、孩子页串门、宠物墙…）共用：AI 公仔图自己会动 ——
     · 一直轻轻呼吸（身体微微伸缩）+ 影子；
     · 每 3~6 秒眨一下眼（换闭眼图）；
     · 每 8~13 秒原地转一圈：侧身 → 背面 → 另一侧 → 正面（和电脑锁屏同一套动作、同一个节奏）；
     · 鼠标放上去蹦一下冒爱心，点一下马上转一圈。
   用法：LqSpin.html({img, turn, back, blink, closed}, 兜底svg, 'width:150px;height:150px') 生成标签；页面里的 img.lqspin 自动接管（后插进来的也认）。 */
(function () {
  'use strict';
  if (window.LqSpin) { return; }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  var css = document.createElement('style');
  css.textContent = ''
    + '.lqspin-w{position:relative;display:inline-block;cursor:pointer}'
    + '.lqspin-w img.lqspin{width:100%;height:100%;object-fit:contain;display:block;transform-origin:50% 92%;animation:lqsBreath 2.8s ease-in-out infinite;-webkit-user-drag:none;user-select:none;position:relative;z-index:1}'
    + '.lqspin-w .lqs-sh{position:absolute;left:27%;right:27%;bottom:3%;height:7%;border-radius:50%;background:rgba(80,60,30,.16);animation:lqsSh 2.8s ease-in-out infinite}'
    + '.lqspin-w.sad img.lqspin{animation:lqsSad 4.2s ease-in-out infinite}'
    + '.lqspin-w.hop img.lqspin{animation:lqsHop .62s cubic-bezier(.3,.7,.4,1)}'
    + '.lqspin-w.turning img.lqspin{animation:lqsTurn .17s ease}'
    + '.lqspin-w .lqs-ht{position:absolute;left:50%;top:6%;z-index:2;pointer-events:none;font-size:18px;animation:lqsHeart 1.2s ease-out forwards}'
    + '@keyframes lqsBreath{0%,100%{transform:scale(1,1) translateY(0)}50%{transform:scale(1.03,.975) translateY(1px)}}'
    + '@keyframes lqsSad{0%,100%{transform:rotate(-2deg) translateY(2px)}50%{transform:rotate(2deg) translateY(3px)}}'
    + '@keyframes lqsSh{0%,100%{transform:scaleX(1)}50%{transform:scaleX(1.06)}}'
    + '@keyframes lqsHop{0%{transform:scale(1,1)}18%{transform:scale(1.08,.9)}45%{transform:translateY(-14%) scale(.96,1.05)}75%{transform:translateY(0) scale(1.06,.93)}100%{transform:scale(1,1)}}'
    + '@keyframes lqsTurn{0%{transform:scaleX(1)}50%{transform:scaleX(.84) translateY(-3%)}100%{transform:scaleX(1)}}'
    + '@keyframes lqsHeart{0%{transform:translate(-50%,0) scale(.5);opacity:0}20%{opacity:1;transform:translate(-50%,-6px) scale(1)}100%{transform:translate(-30%,-46px) scale(1.1);opacity:0}}'
    + '@media (prefers-reduced-motion:reduce){.lqspin-w img.lqspin,.lqspin-w .lqs-sh{animation:none!important}}';
  (document.head || document.documentElement).appendChild(css);

  function html(fv, svg, style, sad) {
    fv = fv || {};
    var img = typeof fv === 'string' ? fv : fv.img;
    if (!img) { return svg || ''; }
    var a = '';
    ['turn', 'back', 'blink', 'closed'].forEach(function (k) { if (fv[k]) { a += ' data-' + k + '="' + esc(fv[k]) + '"'; } });
    return '<span class="lqspin-w' + (sad ? ' sad' : '') + '" style="' + esc(style || 'width:100%;height:100%') + '" title="点我转一圈">'
      + '<img class="lqspin" src="' + esc(img) + '" data-front="' + esc(img) + '"' + a + ' alt="" draggable="false"><i class="lqs-sh"></i></span>';
  }
  function now() { return Date.now(); }
  function rnd(a, b) { return a + Math.random() * (b - a); }
  function wrapOf(img) { return img.parentNode && img.parentNode.classList && img.parentNode.classList.contains('lqspin-w') ? img.parentNode : null; }
  function hop(img, heart) {
    var w = wrapOf(img);
    if (!w || img._lqs.busy) { return; }
    w.classList.remove('hop'); void w.offsetWidth; w.classList.add('hop');
    setTimeout(function () { w.classList.remove('hop'); }, 650);
    if (heart) {
      var h = document.createElement('i'); h.className = 'lqs-ht'; h.textContent = ['💗', '✨', '⭐'][Math.floor(Math.random() * 3)];
      w.appendChild(h); setTimeout(function () { if (h.parentNode) { h.parentNode.removeChild(h); } }, 1300);
    }
  }
  function spin(img) {
    var d = img.dataset, s = img._lqs;
    if (!d.turn || s.busy) { hop(img, true); return; }
    s.busy = true;
    var w = wrapOf(img), seq = [[d.turn, ''], [d.back || d.turn, ''], [d.turn, '-1 1'], [d.front, '']], i = 0;
    (function step() {
      if (!img.isConnected) { return; }
      if (i >= seq.length) { img.style.scale = ''; s.busy = false; s.nextTurn = now() + rnd(8000, 13000); return; }
      if (w) { w.classList.remove('turning'); void w.offsetWidth; w.classList.add('turning'); }
      img.src = seq[i][0]; img.style.scale = seq[i][1]; i++;
      setTimeout(step, 170);
    })();
  }
  function setup(img) {
    if (img._lqs) { return; }
    var d = img.dataset, t = now();
    img._lqs = { busy: false, nextBlink: t + rnd(1500, 3500), nextTurn: t + rnd(2500, 6000) };
    [d.turn, d.back, d.blink, d.closed].forEach(function (u) { if (u) { var p = new Image(); p.src = u; } });   // 先下好，换图不闪
    var w = wrapOf(img) || img;
    w.addEventListener('mouseenter', function () { hop(img, true); });
    w.addEventListener('click', function (e) { e.stopPropagation(); spin(img); });
  }
  function tick() {
    if (document.hidden) { return; }
    var t = now();
    document.querySelectorAll('img.lqspin').forEach(function (img) {
      setup(img);
      var s = img._lqs, d = img.dataset;
      if (s.busy) { return; }
      if (t >= s.nextTurn) {
        if (d.turn) { spin(img); } else { hop(img, false); s.nextTurn = t + rnd(7000, 12000); }
        return;
      }
      if (t >= s.nextBlink) {
        s.nextBlink = t + rnd(3000, 6000);
        var u = d.blink || d.closed;
        if (u) { img.src = u; setTimeout(function () { if (!img._lqs.busy) { img.src = d.front; } }, 160); }
      }
    });
  }
  setInterval(tick, 200);
  window.LqSpin = { html: html, spin: spin };
})();
