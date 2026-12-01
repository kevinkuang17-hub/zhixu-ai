/* 家庭打卡 · 宠物形象（v3.110，2026-11-01）
 * 「宠物参考截图做成 3D 展示动画，可以动，也可以说话；衣服、玩具跟宠物要匹配；等级和衣服要匹配」
 *
 * 形象来源（按顺序）：
 *   1. AI 公仔图（服务器用通义按截图画风画、在同一张上改出装扮 / 表情）：呼吸、弹跳、眨眼（换闭眼图）、说话（张嘴 / 闭嘴来回换）；点「🔄 转一转」切到 3D 看三面
 *   2. 程序 3D（static/pet3d.js）：AI 图还没画好时直接用，会动、能拖着转、说话时嘴巴一张一合
 *   3. 都不行（老电脑不支持 3D）：原来的 SVG
 * 穿什么由服务器算好（lqpet.look3d），AI 图和 3D 用同一份 → 两边永远一致。 */
(function () {
  'use strict';
  var P = { h3: null, el: null, mode: '', talkT: 0, blinkT: 0, up: {}, fillQ: [], filling: false };
  function ok() { return !!(window.Pet3D && window.Pet3D.ok()); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function css() {
    if (document.getElementById('pvCss')) { return; }
    var st = document.createElement('style'); st.id = 'pvCss';
    st.textContent = ''
      + '.pv{position:relative;width:100%;aspect-ratio:1/1}.pv .p3{position:absolute;inset:0}'
      + '.pv img.fig{width:100%;height:100%;object-fit:contain;display:block;-webkit-user-drag:none;user-select:none;transform-origin:50% 92%;animation:pvBreath 2.8s ease-in-out infinite;filter:drop-shadow(0 8px 10px rgba(60,80,120,.18))}'
      + '@keyframes pvBreath{0%,100%{transform:scale(1,1) translateY(0)}50%{transform:scale(1.025,.985) translateY(1%)}}'
      + '.pv .spin3{position:absolute;right:-6px;top:-6px;z-index:3;border:0;border-radius:999px;background:rgba(255,255,255,.92);box-shadow:0 2px 8px rgba(60,80,120,.2);font-size:13px;font-weight:800;padding:4px 9px;cursor:pointer;color:#4A6FA5}'
      + '.pv .busy{position:absolute;left:50%;top:-22px;transform:translateX(-50%);white-space:nowrap;font-size:11px;color:#7A8AA8;background:rgba(255,255,255,.8);border-radius:999px;padding:1px 8px}'
      + '.pvtoy{position:absolute;z-index:4;width:30%;pointer-events:none;animation:pvToy 2.6s ease-in-out forwards}'
      + '@keyframes pvToy{0%{transform:translate(0,-60%) scale(.4);opacity:0}15%{transform:translate(0,0) scale(1);opacity:1}30%{transform:translate(-12%,-35%)}45%{transform:translate(-24%,0)}60%{transform:translate(-12%,-25%)}75%{transform:translate(0,0)}100%{transform:translate(0,0);opacity:1}}'
      + 'img.p3[data-p3]{min-height:40px}'
      // —— 展示台氛围（参考截图：浅蓝渐变 + 柔光 + 发光展台 + 星星泡泡 + 闪光 + 弧形光带）——
      + '.stage.pvst .floor{-webkit-mask-image:linear-gradient(180deg,transparent 0,#000 55%);mask-image:linear-gradient(180deg,transparent 0,#000 55%);opacity:.85}'
      + '.pvdeco{position:absolute;inset:0;pointer-events:none;z-index:1;overflow:hidden}'
      + '.pvdeco .arc{position:absolute;border-radius:50%;border:3px solid rgba(255,250,220,.75);border-color:rgba(255,250,220,.8) transparent transparent transparent;filter:drop-shadow(0 0 6px rgba(255,240,180,.8))}'
      + '.pvdeco .bub{position:absolute;border-radius:50%;background:radial-gradient(circle at 32% 28%,rgba(255,255,255,.95) 0 8%,rgba(255,255,255,.18) 22%,rgba(200,225,255,.12) 60%,rgba(255,255,255,.55) 100%);box-shadow:inset 0 0 12px rgba(255,255,255,.7);animation:pvFloat 6s ease-in-out infinite}'
      + '.pvdeco .bub i{position:absolute;inset:22%;background:radial-gradient(circle at 40% 35%,#FFF6B8,#FFD84D 70%);clip-path:polygon(50% 0,61% 35%,98% 35%,68% 57%,79% 91%,50% 70%,21% 91%,32% 57%,2% 35%,39% 35%);filter:drop-shadow(0 2px 3px rgba(240,180,40,.5))}'
      + '.pvdeco .tw{position:absolute;width:14px;height:14px;background:#fff;clip-path:polygon(50% 0,60% 40%,100% 50%,60% 60%,50% 100%,40% 60%,0 50%,40% 40%);animation:pvTw 2.4s ease-in-out infinite;filter:drop-shadow(0 0 4px #fff)}'
      + '@keyframes pvFloat{0%,100%{transform:translateY(0)}50%{transform:translateY(-12px)}}@keyframes pvTw{0%,100%{transform:scale(.4);opacity:.3}50%{transform:scale(1);opacity:1}}'
      + '.pvdeco .sun{position:absolute;left:50%;top:16%;width:min(330px,62%);aspect-ratio:1/1;transform:translateX(-50%);border-radius:50%;background:radial-gradient(circle at 40% 35%,#FFC98F,#FFA24C 70%);opacity:.92;box-shadow:0 0 40px rgba(255,170,90,.35)}'
      + '.pvdeco .ball{position:absolute;border-radius:50%;background:radial-gradient(circle at 32% 30%,#fff 0 6%,var(--c1) 24%,var(--c2) 100%);box-shadow:0 6px 10px rgba(80,110,160,.18)}'
      + '.pvdeco .cube{position:absolute;width:34px;height:34px;border-radius:9px;background:linear-gradient(135deg,rgba(255,255,255,.75),rgba(170,205,250,.45));box-shadow:inset 0 0 8px rgba(255,255,255,.8),0 4px 10px rgba(80,110,160,.15);transform:rotate(-14deg)}'
      + '.pvglow{position:absolute;left:50%;top:40%;width:108%;aspect-ratio:1/1;transform:translate(-50%,-50%);border-radius:50%;background:radial-gradient(circle at 40% 35%,#FFC98F,#FFA24C 70%);opacity:.9;box-shadow:0 0 40px rgba(255,170,90,.35);pointer-events:none;z-index:-1}'
      + '.pvpod{position:absolute;left:50%;bottom:2%;width:86%;height:15%;transform:translateX(-50%);border-radius:50%;background:radial-gradient(ellipse at 50% 40%,#FFFFFF 0,#EAF3FF 45%,#C9DDF7 75%,rgba(201,221,247,0) 100%);box-shadow:0 0 18px rgba(255,255,255,.9),inset 0 -4px 10px rgba(120,160,220,.25);pointer-events:none;z-index:-1}'
      + '.stage.pvst .pet .pshadow{display:none}';
    document.head.appendChild(st);
  }

  // —— 打扮好的 look 复制一份（试穿 / 形态预告用）——
  function clone(o) { return JSON.parse(JSON.stringify(o || {})); }
  function tryOnLook(look, d) {
    var lk = clone(look);
    lk.wear = lk.wear || {};
    if (!d || !d.l3) { return lk; }
    if (d.l3 === 'skin') { lk.skin = d.color || ''; }
    else if (d.l3 === 'wings') { lk.wear.wings = { c: d.color || '#FFFFFF', gold: (lk.wear.wings || {}).gold || 0 }; }
    else { lk.wear[d.l3] = { s: d.r3, c: d.color || '' }; }
    lk.expr = 'happy';
    return lk;
  }

  // —— 进页面先把图补齐：没 AI 图的用 3D 拍一张（睡觉弹层、聊天头像、精彩瞬间小视频都用 ai_img）——
  function prep(S) {
    css();
    if (!S || !ok()) { return; }
    var m = S.main;
    if (m && m.look3d) {
      if (!m.ai_img && m.hatched) { try { m.ai_img = Pet3D.snap(m.look3d, 384); m.ai_3d = true; } catch (e) { void e; } }
      // ★ 2026-11-10「升级之后怎么跟原先的不一样，越来越丑」：已经有 AI 公仔图的，以后的样子不再用程序 3D 拍（画风完全不同，像换了一只）；
      //   还没画好的形态由「长大」页用现在这只的剪影代替（AI 会先画好下一个形态）
      if (!(m.fig && m.fig.img)) {
        (m.forms || []).forEach(function (f) { if (!f.url && f.look) { try { f.url = Pet3D.snap(f.look, 224); } catch (e) { void e; } } });
        if (m.art_next && !m.art_next.url && m.art_next.look) { try { m.art_next.url = Pet3D.snap(m.art_next.look, 224); } catch (e) { void e; } }
      }
    }
  }

  // —— 宠物屋里那只 ——
  function stopTimers() { clearInterval(P.blinkT); clearInterval(P.talkT); P.talkT = 0; }
  function deco(stage) {
    if (!stage || stage.querySelector('.pvdeco')) { return; }
    stage.classList.add('pvst');
    var d = document.createElement('div'); d.className = 'pvdeco';
    d.innerHTML = '<div class="ball" style="left:7%;bottom:9%;width:34px;height:34px;--c1:#FFC27A;--c2:#FF8A3D"></div>'
      + '<div class="ball" style="right:9%;bottom:7%;width:28px;height:28px;--c1:#CDE6FF;--c2:#6FA8F0"></div><div class="cube" style="right:4%;top:30%"></div><div class="cube" style="left:3%;top:52%;transform:rotate(18deg) scale(.7)"></div>'
      + '<div class="arc" style="left:-12%;top:8%;width:62%;height:70%;transform:rotate(-18deg)"></div>'
      + '<div class="arc" style="right:-14%;top:-6%;width:58%;height:60%;transform:rotate(200deg);opacity:.7"></div>'
      + '<div class="bub" style="left:6%;top:24%;width:58px;height:58px"><i></i></div>'
      + '<div class="bub" style="right:7%;top:46%;width:72px;height:72px;animation-delay:-2s"><i></i></div>'
      + '<div class="bub" style="left:18%;top:62%;width:36px;height:36px;animation-delay:-4s"><i></i></div>'
      + '<div class="tw" style="left:12%;top:12%"></div><div class="tw" style="left:42%;top:9%;animation-delay:-.8s;width:10px;height:10px"></div>'
      + '<div class="tw" style="right:16%;top:20%;animation-delay:-1.5s;width:18px;height:18px"></div><div class="tw" style="right:30%;top:40%;animation-delay:-.4s;width:9px;height:9px"></div>';
    stage.insertBefore(d, stage.firstChild.nextSibling);
  }
  function attach(box, S, opt) {
    css();
    var _st = box && box.closest ? box.closest('.stage') : null;
    if (_st) { deco(_st); }
    opt = opt || {};
    detach();
    var m = S && S.main;
    if (!box || !m) { return false; }
    P.el = box; P.S = S;
    var fig = (m.fig || {});
    if (fig.img && opt.mode !== '3d') {
      P.mode = 'fig';
      box.innerHTML = '<div class="pv">' + (_st ? '<div class="pvglow"></div><div class="pvpod"></div>' : '') + '<img class="fig" src="' + esc(fig.img) + '" alt="" draggable="false">'
        + ((fig.turn || (ok() && m.look3d)) ? '<button class="spin3" type="button">🔄 转一转</button>' : '') + '</div>';
      P.img = box.querySelector('img.fig'); P.base = fig.img; P.fig = fig;
      [fig.closed, fig.blink, fig.turn, fig.back].forEach(function (u) { if (u) { var i = new Image(); i.src = u; } });     // 预先加载，换图不闪
      P.lookT = setInterval(function () {                       // ★ 有侧面图：时不时扭头看看左右（真的看到侧脸）
        if (!fig.turn || P.talkT || P.turning || !P.img || m.expr === 'sleep') { return; }
        if (Math.random() < 0.6) { turn(1); return; }           // ★ 2026-11-10「任何页面都要自己转动，跟电脑端一样」：多数时候原地整圈转（侧身→背面→另一侧→正面）
        var mir = Math.random() < 0.5;
        P.img.src = fig.turn; P.img.style.scale = mir ? '-1 1' : '';
        setTimeout(function () { if (P.img && !P.turning) { P.img.src = P.base; P.img.style.scale = ''; } }, 1400);
      }, 9000);
      P.blinkT = setInterval(function () {
        if (!fig.blink || P.talkT || !P.img || (m.expr === 'sleep')) { return; }
        P.img.src = fig.blink; setTimeout(function () { if (P.img && !P.talkT) { P.img.src = P.base; } }, 160);
      }, 3600 + Math.random() * 1500);
      var b = box.querySelector('.spin3');
      if (b) { b.onclick = function (e) { e.stopPropagation(); if (fig.turn) { turn(2); } else { attach(box, S, { mode: '3d', back: true }); } }; }
      return true;
    }
    if (ok() && m.look3d && m.hatched) {
      P.mode = '3d';
      box.innerHTML = '<div class="pv">' + (_st ? '<div class="pvglow"></div><div class="pvpod"></div>' : '') + '<div class="p3"></div>' + (opt.back ? '<button class="spin3" type="button">🖼 看公仔图</button>' : '')
        + (fig.busy && !fig.img ? '<div class="busy">✨ AI 正在给它画公仔照…</div>' : '') + '</div>';
      try { P.h3 = Pet3D.mount(box.querySelector('.p3'), m.look3d, { yaw: -0.25, onTap: function () { box.click(); } }); } catch (e) { P.h3 = null; }
      if (!P.h3) { box.innerHTML = m.svg || ''; P.mode = 'svg'; return false; }
      var bb = box.querySelector('.spin3');
      if (bb) { bb.onclick = function (e) { e.stopPropagation(); attach(box, S); }; }
      upload(m);
      return true;
    }
    P.mode = 'svg';
    box.innerHTML = m.ai_img ? '<img src="' + esc(m.ai_img) + '" alt="" draggable="false" style="width:100%">' : (m.svg || '');
    return false;
  }
  // ★ 2026-11-10「转圈是一张纸」：AI 画了侧面、背面 → 转圈 = 正面 → 侧面 → 背面 → 另一侧 → 正面，一帧帧换角度（真的转过去）
  function turn(loops) {
    var f = P.fig || {};
    if (P.mode !== 'fig' || !P.img || !f.turn) { return false; }
    if (P.turning) { return true; }
    P.turning = true;
    var seq = [[f.turn, ''], [f.back || f.turn, ''], [f.turn, '-1 1'], [P.base, '']], all = [], i = 0;
    for (var k = 0; k < (loops || 1); k++) { all = all.concat(seq); }
    (function step() {
      if (!P.img || i >= all.length) { if (P.img) { P.img.src = P.base; P.img.style.scale = ''; } P.turning = false; return; }
      P.img.src = all[i][0]; P.img.style.scale = all[i][1]; i++;
      setTimeout(step, 170);
    })();
    return true;
  }
  function canTurn() { return P.mode === 'fig' && !!(P.fig && P.fig.turn); }
  function view(which, ms) {                                    // 临时换成侧面 / 背面（发脾气转过身去）
    var f = P.fig || {}, u = f[which];
    if (P.mode !== 'fig' || !P.img || !u || P.turning) { return false; }
    P.turning = true; P.img.src = u;
    setTimeout(function () { if (P.img) { P.img.src = P.base; P.img.style.scale = ''; } P.turning = false; }, ms || 1500);
    return true;
  }
  function detach() { clearInterval(P.lookT); stopTimers(); if (P.h3) { try { P.h3.destroy(); } catch (e) { void e; } } P.h3 = null; P.img = null; }

  // 3D 拍一张传给服务器（电脑锁屏右下角、家长端用；同一身只传一次）
  function upload(m) {
    var k = m.snap_key;
    if (!k || P.up[k] || !window.__LQK) { return; }
    try { if (localStorage.getItem('pv3d:' + k)) { P.up[k] = 1; return; } } catch (e) { void e; }
    P.up[k] = 1;
    setTimeout(function () {
      var png = ''; try { png = Pet3D.snap(m.look3d, 384); } catch (e) { return; }
      var U = window.__LQK.U || {};
      if (!U.snap) { return; }
      fetch(U.snap, { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'fetch' }, body: JSON.stringify(Object.assign({ key: k, png: png }, window.__LQK.auth ? window.__LQK.auth() : {})) })
        .then(function (r) { return r.json(); }).then(function (d) { if (d && d.ok) { try { localStorage.setItem('pv3d:' + k, '1'); } catch (e) { void e; } } }).catch(function () {});
    }, 1500);
  }

  // —— 动作 / 说话 / 玩具 ——
  var ACT = { jump: 'hop', happy: 'happy', spin: 'spin', dance: 'dance', shy: 'happy', wave: 'happy', eat: 'hop' };
  function act(a) { if (P.h3 && ACT[a]) { P.h3.play(ACT[a]); } }
  function talk(ms) {
    ms = Math.max(800, Math.min(12000, ms || 2000));
    if (P.h3) { P.h3.talk(ms / 1000); return; }
    if (P.mode !== 'fig' || !P.img || !P.fig || !P.fig.closed) { return; }
    clearInterval(P.talkT);
    var t0 = Date.now(), open = true;
    P.talkT = setInterval(function () {
      if (!P.img || Date.now() - t0 > ms) { clearInterval(P.talkT); P.talkT = 0; if (P.img) { P.img.src = P.base; } return; }
      open = !open; P.img.src = open ? P.base : P.fig.closed;
    }, 150);
  }
  function talkText(text) { talk(String(text || '').replace(/\s/g, '').length * 230 + 300); }
  function toy(code) {
    if (P.h3) { P.h3.play('toy:' + code); return; }
    if (!P.el || !ok()) { return; }
    var u = ''; try { u = Pet3D.snapToy(code, 200); } catch (e) { return; }
    var box = P.el.querySelector('.pv') || P.el;
    var i = document.createElement('img'); i.className = 'pvtoy'; i.src = u; i.style.right = '-18%'; i.style.bottom = '0';
    box.appendChild(i);
    setTimeout(function () { i.remove(); }, 6000);
  }

  // —— 列表里的小图（领养、图鉴、换装试穿）：先放占位，再一张一张拍（不卡页面）——
  function tileHtml(s) {
    if (s.ai_img) { return '<img src="' + esc(s.ai_img) + '" alt="" loading="lazy">'; }
    if (ok() && s.look3d) { return '<img class="p3" data-p3="' + esc(s.code) + '" alt="">'; }
    return s.svg || '';
  }
  function fill(root, S) {
    if (!ok() || !root) { return; }
    var map = {}; (S && S.species || []).forEach(function (s) { map[s.code] = s.look3d; });
    var list = Array.prototype.slice.call(root.querySelectorAll('img[data-p3]:not([src])'));
    var tries = Array.prototype.slice.call(root.querySelectorAll('img[data-try]:not([src])'));
    var i = 0;
    function step() {
      var n = 0;
      while (i < list.length + tries.length && n < 3) {
        var el = i < list.length ? list[i] : tries[i - list.length]; i++; n++;
        try {
          if (el.dataset.p3 && map[el.dataset.p3]) { el.src = Pet3D.snap(map[el.dataset.p3], 224); }
          else if (el.dataset.try && P.tryLook) { el.src = Pet3D.snap(tryOnLook(P.tryLook, JSON.parse(el.dataset.try)), 224); }
        } catch (e) { void e; }
      }
      if (i < list.length + tries.length) { (window.requestAnimationFrame || setTimeout)(step); }
    }
    step();
  }
  // 换装：在自己这只宠物身上试穿（以前是一只通用小狗穿着，看不出穿在自己宠物身上是什么样）
  function tryHtml(S, d, fallbackSrc) {
    var m = S && S.main;
    if (!ok() || !m || !m.look3d || !d.l3) { return '<img src="' + esc(fallbackSrc) + '">'; }
    P.tryLook = m.look3d;
    return '<img data-try="' + esc(JSON.stringify({ l3: d.l3, r3: d.r3, color: d.color })) + '" alt="">';
  }

  window.PetView = { view: view, turn: turn, canTurn: canTurn, ok: ok, prep: prep, attach: attach, detach: detach, act: act, talk: talk, talkText: talkText, toy: toy, tileHtml: tileHtml, fill: fill, tryHtml: tryHtml, mode: function () { return P.mode; } };
})();
