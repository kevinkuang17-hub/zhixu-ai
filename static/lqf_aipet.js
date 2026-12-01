/* ★ v3.91.0 家庭打卡 · AI 宠物（孩子端网页；电脑锁屏里的受控 Edge 打开的是同一页）
 * 现场：「宠物需要做到 AI 宠物，可以自由动起来，会说话，跳舞，其余都用 AI 做」
 *       「孩子给宠物洗澡会记录一段视频，需要可爱」「还有喂食，或者其余的都可以」
 *
 * 1. 自由活动：宠物在宠物屋里自己走来走去（转身、蹦跶、东张西望、偶尔转圈 / 打瞌睡），头顶冒自言自语的气泡；点它会跳起来说话。
 * 2. 聊天：底部弹出聊天面板，按住🎤说话（浏览器语音识别；不支持就录音交给服务器识别）或打字；宠物用 AI 回答、念出来、配动作。
 * 3. 跳舞：放一段自己合成的小音乐，宠物跟着节拍扭、彩灯和音符飞。
 * 4. 精彩瞬间：洗澡 / 喂食 / 玩耍 / 读书 / 跳舞 —— 在画布上演一段 8 秒小动画（泡泡、小黄鸭、饭碗、小球、书本……），
 *    同时用 MediaRecorder 录成小视频（带配乐），自动存进「🎬 精彩瞬间」相册，爸爸妈妈在家长端也能看。
 * 形象：服务器用通义万相画好的 3D 萌系形象（S.main.ai_img）；还没画好就用程序画的 SVG。
 * 依赖 kid.html 暴露的 window.__LQK（状态、接口、说话、音效、提示……）。 */
(function () {
  'use strict';
  var K = null;                       // kid.html 给的接口
  var ROAM = { x: 0.5, dir: 1, timer: null, busy: false, act: '', lastTalk: 0 };
  var AC = null;

  function S() { return K.S(); }
  function $(sel, root) { return (root || document).querySelector(sel); }
  function esc(s) { return K.esc(s); }
  function rnd(a, b) { return a + Math.random() * (b - a); }
  function pick(a) { return a[Math.floor(Math.random() * a.length)]; }

  // ——— 样式 ———
  var CSS = ''
    + '.stage.aip{display:block}.stage.aip .pet{position:absolute;bottom:7%;left:50%;width:min(230px,46vw);margin-left:calc(min(230px,46vw)/-2);transition:left 2.4s cubic-bezier(.45,.05,.55,.95);z-index:2}'
    + '.stage.aip .pet.fast{transition:left .9s ease-out}'
    + '.aip .pflip{transition:transform .35s}.aip .pflip.l{transform:scaleX(-1)}'
    + '.aip .pbody{transform-origin:50% 92%;animation:aipBreath 2.6s ease-in-out infinite}'
    + '.aip .pbody img{width:100%;height:auto;display:block;-webkit-user-drag:none;user-select:none;filter:drop-shadow(0 6px 6px rgba(90,74,94,.18))}'
    // v3.96 形态插画带浅色底：边缘柔和淡出，融进宠物屋（不抠图，白色宠物也不会被抠坏）
    + '.aip .pbody.art img{-webkit-mask-image:radial-gradient(circle at 50% 52%,#000 56%,transparent 71%);mask-image:radial-gradient(circle at 50% 52%,#000 56%,transparent 71%);filter:none}'
    + '.stage.aip .pet.artp{width:min(270px,52vw);margin-left:calc(min(270px,52vw)/-2);bottom:3%}'
    + '.aip .pbody.pvm{animation:none}.aip .pbody.pvm img{filter:none}'
    + '.grow .big2{position:relative;width:min(300px,70vw);margin:0 auto 10px;border-radius:28px;overflow:hidden;box-shadow:0 10px 30px rgba(90,74,94,.18)}'
    + '.grow .big2 img{width:100%;display:block}.grow .big2 .lk{position:absolute;left:0;right:0;bottom:0;padding:8px;background:rgba(43,46,90,.62);color:#fff;font-weight:800}'
    + '.grow .lvtag{position:absolute;top:10px;right:10px;background:linear-gradient(90deg,#FFC93C,#FF8A3D);color:#fff;font-weight:800;border-radius:999px;padding:4px 12px}'
    + '.grow .strip{display:grid;grid-template-columns:repeat(8,1fr);gap:6px}.grow .strip div{position:relative;border-radius:14px;overflow:hidden;cursor:pointer;border:3px solid transparent;background:#FFF8F2}'
    + '.grow .strip img{width:100%;display:block}.grow .strip .off img{filter:grayscale(1) brightness(1.15);opacity:.45}.grow .strip .on{border-color:#FF8A3D}'
    + '.grow .strip span{position:absolute;left:0;right:0;bottom:0;font-size:11px;font-weight:800;background:rgba(255,255,255,.85);text-align:center}'
    + '@media (max-width:600px){.grow .strip{grid-template-columns:repeat(4,1fr)}}'
    + '.evo{position:fixed;inset:0;z-index:85;background:radial-gradient(circle,#3B2F6B 0,#1E1A3A 70%);display:flex;flex-direction:column;align-items:center;justify-content:center;color:#fff;text-align:center;padding:16px}'
    + '.evo .ring{position:relative;width:min(320px,74vw);aspect-ratio:1/1}.evo .ring:before{content:"";position:absolute;inset:-14px;border-radius:50%;background:conic-gradient(#FF8FB1,#FFC93C,#8FE3BB,#9FD0FF,#C9A8FF,#FF8FB1);animation:aipSpinR 3s linear infinite;filter:blur(2px)}'
    + '.evo .ring img{position:absolute;inset:0;width:100%;height:100%;border-radius:50%;object-fit:cover;transition:opacity 1s,transform 1s}'
    + '.evo .ring img.nw{opacity:0;transform:scale(.6) rotate(-20deg)}.evo.go .ring img.od{opacity:0;transform:scale(1.3)}.evo.go .ring img.nw{opacity:1;transform:scale(1) rotate(0)}'
    + '@keyframes aipSpinR{to{transform:rotate(360deg)}}.evo h2{font-size:28px;margin:22px 0 6px}.evo .s{opacity:.85;font-size:17px;margin-bottom:18px}'
    + '.aip .pshadow{position:absolute;left:18%;right:18%;bottom:-4px;height:14px;border-radius:50%;background:rgba(90,74,94,.16);filter:blur(2px);z-index:-1;transition:transform .3s}'
    + '@keyframes aipBreath{0%,100%{transform:scale(1,1)}50%{transform:scale(1.02,.975)}}'
    + '.aip .pet.walk .pbody{animation:aipWalk .5s ease-in-out infinite}'
    + '@keyframes aipWalk{0%,100%{transform:translateY(0) rotate(-3deg)}50%{transform:translateY(-10px) rotate(3deg)}}'
    + '.aip .pet.a-jump .pbody{animation:aipJump .7s cubic-bezier(.3,1.6,.5,1) 2}'
    + '@keyframes aipJump{0%,100%{transform:translateY(0) scale(1,1)}15%{transform:scale(1.12,.86)}45%{transform:translateY(-70px) scale(.92,1.08)}75%{transform:translateY(0) scale(1.1,.9)}}'
    + '.aip .pet.a-happy .pbody{animation:aipHappy .5s ease-in-out 4}'
    + '@keyframes aipHappy{0%,100%{transform:rotate(0) scale(1)}25%{transform:rotate(-8deg) scale(1.05,.95)}75%{transform:rotate(8deg) scale(1.05,.95)}}'
    + '.aip .pet.a-dance .pbody{animation:aipDance .9s ease-in-out infinite}'
    + '@keyframes aipDance{0%{transform:translateX(0) rotate(0) scale(1,1)}20%{transform:translateX(-18px) rotate(-14deg) scale(1.06,.94)}40%{transform:translateY(-30px) rotate(0) scale(.94,1.08)}'
    + '60%{transform:translateX(18px) rotate(14deg) scale(1.06,.94)}80%{transform:translateY(-14px) rotate(-6deg)}100%{transform:translateX(0) rotate(0) scale(1,1)}}'
    + '' /* ★ 2026-11-10「宠物转圈给我展示的就是一张纸，根本没有3D」：公仔图是一张平面图，绕竖轴转（rotateY）到侧面就是一条线、像一张纸。
         改成 2D 游戏里的「跳起来转身」：蹲 → 起跳时身子一歪、在空中瞬间转过身（镜像）→ 再转回来落地压一下，全程不变薄 */
      + '.aip .pet.a-spin .pbody{animation:aipSpin 1.1s cubic-bezier(.3,.7,.4,1) 1;transform-origin:50% 92%}'
      + '@keyframes aipSpin{0%{transform:translateY(0) scale(1,1)}12%{transform:translateY(0) scale(1.1,.88)}30%{transform:translateY(-34px) scale(.94,1.06) rotate(-10deg)}'
      + '39.9%{transform:translateY(-42px) scale(.94,1.06) rotate(-14deg)}40%{transform:translateY(-42px) scale(-.94,1.06) rotate(14deg)}'
      + '62%{transform:translateY(-30px) scale(-.96,1.04) rotate(8deg)}69.9%{transform:translateY(-18px) scale(-.98,1.02) rotate(4deg)}70%{transform:translateY(-18px) scale(.98,1.02) rotate(-4deg)}'
      + '86%{transform:translateY(0) scale(1.1,.9) rotate(0)}100%{transform:translateY(0) scale(1,1)}}'
      + '.aip .pet.a-turn .pbody{animation:aipTurn .75s ease-in-out 1;transform-origin:50% 92%}@keyframes aipTurn{0%,100%{transform:translateY(0)}20%{transform:translateY(0) scale(1.06,.94)}55%{transform:translateY(-26px) scale(.97,1.03)}85%{transform:translateY(0) scale(1.05,.95)}}'
      /* ★ 2026-11-10「会撒娇，卖萌，发脾气」：卖萌 = 歪头眨眼比心；撒娇 = 左右蹭蹭、扭来扭去；发脾气 = 跺脚、发抖、气鼓鼓（有背面图就转过身去「哼」） */
      + '.aip .pet.a-cute .pbody{animation:aipCute 1.2s ease-in-out 2;transform-origin:50% 90%}@keyframes aipCute{0%,100%{transform:rotate(0)}20%{transform:rotate(-12deg) scale(1.04)}40%{transform:rotate(0) translateY(-10px)}60%{transform:rotate(12deg) scale(1.04)}80%{transform:rotate(0) translateY(-6px)}}'
      + '.aip .pet.a-clingy .pbody{animation:aipCling .65s ease-in-out 4;transform-origin:50% 95%}@keyframes aipCling{0%,100%{transform:translateX(0) rotate(0)}25%{transform:translateX(-10px) rotate(-6deg) scale(1.02,.98)}75%{transform:translateX(10px) rotate(6deg) scale(1.02,.98)}}'
      + '.aip .pet.a-angry .pbody{animation:aipAngry .28s linear 10;transform-origin:50% 95%}@keyframes aipAngry{0%,100%{transform:translateX(0) scale(1.03,.97)}25%{transform:translateX(-5px) translateY(-6px)}50%{transform:translateX(5px) scale(1.05,.95)}75%{transform:translateX(-3px) translateY(-4px)}}'
      + '.aip .pet.a-angry .pbody img{filter:drop-shadow(0 0 14px rgba(255,80,60,.55)) saturate(1.2)}'
      + '.aip .pflip.l .spin3{transform:scaleX(-1)}.aip .pflip.l .busy{transform:translateX(-50%) scaleX(-1)}'
    + '.aip .pet.a-sleep .pbody{animation:aipSleep 3s ease-in-out infinite}@keyframes aipSleep{0%,100%{transform:rotate(-6deg) scale(1,.96)}50%{transform:rotate(-8deg) scale(1.02,.92)}}'
    + '.aip .pet.a-sad .pbody{animation:aipSad 1.6s ease-in-out 2}@keyframes aipSad{0%,100%{transform:scale(1,1)}50%{transform:scale(1.04,.9) translateY(6px) rotate(3deg)}}'
    + '.aip .pet.a-eat .pbody{animation:aipEat .32s ease-in-out 8}@keyframes aipEat{0%,100%{transform:scale(1,1)}50%{transform:scale(1.06,.9) translateY(4px)}}'
    + '.aip .pet.a-think .pbody{animation:aipThink 2s ease-in-out 1}@keyframes aipThink{0%,100%{transform:rotate(0)}30%,70%{transform:rotate(-10deg) translateX(-6px)}}'
    + '.aip .pet.a-shy .pbody{animation:aipShy .4s ease-in-out 5}@keyframes aipShy{0%,100%{transform:rotate(0)}50%{transform:rotate(5deg) scale(.97)}}'
    + '.aip .pet.a-wave .pbody{animation:aipWave .35s ease-in-out 6}@keyframes aipWave{0%,100%{transform:rotate(0)}50%{transform:rotate(-9deg)}}'
    + '.aip .pet .emo{position:absolute;top:-14px;right:4%;font-size:34px;animation:aipEmo 1.6s ease-out forwards;pointer-events:none}'
    + '@keyframes aipEmo{0%{transform:translateY(10px) scale(.3);opacity:0}20%{transform:translateY(0) scale(1.15);opacity:1}80%{opacity:1}100%{transform:translateY(-30px) scale(1);opacity:0}}'
    + '.stage.aip .bubble{left:auto;transform:none;top:auto;transition:left 2.4s cubic-bezier(.45,.05,.55,.95),opacity .3s;max-width:min(320px,80%)}'
    + '.aip-bar{position:absolute;left:0;right:0;bottom:8px;display:flex;justify-content:center;gap:8px;z-index:4;flex-wrap:wrap;padding:0 8px}'
    + '.aip-bar button{border:0;border-radius:999px;background:rgba(255,255,255,.92);box-shadow:0 4px 0 rgba(232,106,146,.35);font-family:inherit;font-weight:800;font-size:15px;'
    + 'padding:8px 12px;cursor:pointer;color:#5A4A5E;display:flex;align-items:center;gap:4px;transition:transform .12s}.aip-bar button:active{transform:translateY(3px) scale(.95)}'
    + '.aip-bar button b{font-size:22px;line-height:1}.stage.aip{min-height:420px;padding-bottom:58px}'
    + '.stage.aip .pet,.stage.aip .pet.artp{bottom:var(--barh,64px)}.stage.aip .floor{height:calc(30% + var(--barh,64px) - 40px)}'
    + '.aip-note{position:absolute;font-size:28px;pointer-events:none;z-index:3;animation:aipNote 2.2s ease-out forwards}'
    + '@keyframes aipNote{0%{transform:translate(0,0) rotate(0);opacity:0}15%{opacity:1}100%{transform:translate(var(--dx),-180px) rotate(var(--r));opacity:0}}'
    + '.aip-disco{position:absolute;inset:0;z-index:1;pointer-events:none;background:conic-gradient(from 0deg,rgba(255,143,177,.22),rgba(159,208,255,.22),rgba(255,224,122,.22),rgba(143,227,187,.22),rgba(255,143,177,.22));'
    + 'animation:aipDisco 3s linear infinite;mix-blend-mode:multiply}@keyframes aipDisco{to{filter:hue-rotate(360deg)}}'
    // 聊天面板
    + '.aip-sheet{position:fixed;left:0;right:0;bottom:0;z-index:60;display:flex;justify-content:center;pointer-events:none}'
    + '.aip-sheet .sh{pointer-events:auto;width:100%;max-width:760px;background:#fff;border-radius:30px 30px 0 0;box-shadow:0 -10px 40px rgba(90,74,94,.22);padding:14px 16px calc(14px + env(safe-area-inset-bottom));'
    + 'animation:aipUp .35s cubic-bezier(.3,1.4,.6,1);display:flex;flex-direction:column;max-height:56vh}@keyframes aipUp{from{transform:translateY(100%)}to{transform:none}}'
    + '.aip-sheet .hd{display:flex;align-items:center;gap:10px;margin-bottom:8px}.aip-sheet .hd img{width:44px;height:44px;object-fit:contain}.aip-sheet .hd b{font-size:19px}'
    + '.aip-sheet .x{margin-left:auto;border:0;background:#F4EEF6;border-radius:999px;width:40px;height:40px;font-size:20px;cursor:pointer}'
    + '.aip-msgs{flex:1;overflow:auto;padding:4px 2px;min-height:90px}'
    + '.aip-m{display:flex;margin:6px 0}.aip-m span{max-width:78%;padding:10px 14px;border-radius:20px;font-size:17px;font-weight:700;line-height:1.45;animation:pop .3s}'
    + '.aip-m.kid{justify-content:flex-end}.aip-m.kid span{background:linear-gradient(180deg,#9FD0FF,#7DBBF7);color:#fff;border-bottom-right-radius:6px}'
    + '.aip-m.pet span{background:#FFF0F5;color:#5A4A5E;border-bottom-left-radius:6px}.aip-m.wait span{color:#B8A9BE}'
    + '.aip-chips{display:flex;gap:6px;overflow-x:auto;padding:6px 0}.aip-chips button{flex:0 0 auto;border:0;border-radius:999px;background:#FFF4D6;font-family:inherit;font-weight:800;font-size:14px;padding:7px 12px;cursor:pointer;color:#7A5200}'
    + '.aip-in{display:flex;gap:8px;align-items:center}.aip-in input{flex:1;min-width:0;border:3px solid #F3ECF5;border-radius:18px;padding:10px 14px;font-size:17px;font-family:inherit;outline:none}'
    + '.aip-in input:focus{border-color:#FF8FB1}.aip-mic{border:0;border-radius:50%;width:56px;height:56px;font-size:26px;background:linear-gradient(180deg,#FFA9C4,#FF7FA6);box-shadow:0 4px 0 #E86A92;cursor:pointer;color:#fff;flex:0 0 auto;touch-action:none}'
    + '.aip-mic.on{animation:aipMic 1s ease-in-out infinite;background:linear-gradient(180deg,#8FE3BB,#4CCB8E);box-shadow:0 4px 0 #33A873}@keyframes aipMic{50%{transform:scale(1.12)}}'
    + '.aip-send{border:0;border-radius:999px;padding:12px 16px;font-weight:800;font-size:16px;background:#F4EEF6;cursor:pointer;font-family:inherit;flex:0 0 auto}'
    + '.aip-left{font-size:13px;color:#9A8AA0;text-align:center;margin-top:4px}'
    // 小剧场（录视频）
    + '.aip-th{position:fixed;inset:0;z-index:75;background:rgba(43,46,90,.55);display:flex;flex-direction:column;align-items:center;justify-content:center;padding:14px}'
    + '.aip-th canvas{width:min(92vw,66vh,640px);height:auto;aspect-ratio:1/1;border-radius:32px;box-shadow:0 20px 60px rgba(0,0,0,.35);background:#fff}'
    + '.aip-th .rec{color:#fff;font-weight:800;font-size:17px;margin-top:12px;display:flex;align-items:center;gap:8px}.aip-th .rec i{width:12px;height:12px;border-radius:50%;background:#FF5A6E;animation:aipMic 1s infinite}'
    + '.aip-th video{width:min(92vw,66vh,640px);border-radius:32px;background:#000}.aip-th .row{margin-top:14px;display:flex;gap:10px;justify-content:center;flex-wrap:wrap}'
    + '.aip-album{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}.aip-album .v{background:#FFF8F2;border-radius:20px;padding:6px;text-align:center;cursor:pointer}'
    + '.aip-album video{width:100%;aspect-ratio:1/1;object-fit:cover;border-radius:16px;background:#FFE3EC;pointer-events:none}.aip-album .t{font-weight:800;font-size:14px;margin-top:4px}.aip-album .d{font-size:12px;color:#9A8AA0}';

  function css() { if ($('#aipCss')) { return; } var st = document.createElement('style'); st.id = 'aipCss'; st.textContent = CSS; document.head.appendChild(st); }

  // ——— 形象 ———
  function petImgHtml() {
    var p = S().main;
    if (p.ai_img) { return '<img src="' + esc(p.ai_img) + '" alt="" draggable="false">'; }
    return p.svg;
  }
  function isArt() { var p = S().main; return !!(p && p.look_art); }
  function petImageSrc() {     // 画布用：AI 图直接用；SVG 转成图片地址
    var p = S().main;
    if (p.ai_img) { return p.ai_img; }
    var svg = String(p.svg || '').replace(/class="pet-svg anim"/, 'class="pet-svg"');
    if (svg.indexOf('xmlns=') < 0) { svg = svg.replace('<svg', '<svg xmlns="http://www.w3.org/2000/svg"'); }
    try { return URL.createObjectURL(new Blob([svg], { type: 'image/svg+xml' })); } catch (e) { return 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg); }
  }

  // ——— 挂到宠物屋上（每次页面重画后调一次）———
  function mount() {
    var st = $('.stage'), pet = $('#pet');
    if (!st || !pet || !S() || !S().main) { stopRoam(); return; }
    css();
    if (st.classList.contains('aip') && pet.querySelector('.pbody')) { bindPet(pet); return; }   // v3.97 宠物屋原样留着：只重新绑点击，不重画（不闪）
    st.classList.add('aip');
    pet.innerHTML = '<div class="pflip' + (ROAM.dir < 0 ? ' l' : '') + '"><div class="pbody' + (isArt() ? ' art' : '') + '">' + petImgHtml() + '</div></div><div class="pshadow"></div>';
    pet.classList.toggle('artp', isArt());
    // v3.110 形象换成 AI 公仔图 / 程序 3D（lqf_petview.js）：会呼吸、眨眼、说话张嘴，能转一转看三面
    if (window.PetView && S().main.hatched && PetView.attach(pet.querySelector('.pbody'), S())) { pet.querySelector('.pbody').classList.add('pvm'); pet.classList.add('artp'); }
    var bar = document.createElement('div');
    bar.className = 'aip-bar';
    var A = S().ai || {};
    bar.innerHTML = (A.chat !== false ? '<button data-ai="chat"><b>💬</b>聊天</button>' : '') + '<button data-ai="dance"><b>💃</b>跳舞</button>'
      + '<button data-ai="bath"><b>🛁</b>洗澡</button><button data-ai="feed"><b>🍖</b>喂食</button><button data-ai="play"><b>🎾</b>玩耍</button>'
      + '<button data-ai="read"><b>📖</b>读书</button>' + ((S().main.forms || []).length ? '<button data-ai="grow"><b>🌟</b>长大</button>' : '')
      + (A.moments !== false ? '<button data-ai="album"><b>🎬</b>相册</button>' : '');
    st.appendChild(bar);
    // ★ 2026-11-10「宠物被底部颜色覆盖了」：宠物脚底原来按舞台高度 3%~7% 放，下面那排按钮（洗澡、喂食…）正好压在脚上；
    //   量一下按钮排实际多高（窄屏会换成两行），宠物和展台都站到按钮上面
    var fitBar = function () { if (bar.isConnected) { st.style.setProperty('--barh', (bar.offsetHeight + 14) + 'px'); } };
    fitBar(); setTimeout(fitBar, 300);
    if (!window.__aipFit) { window.__aipFit = 1; window.addEventListener('resize', function () { var b2 = document.querySelector('.aip-bar'), s2 = document.querySelector('.stage.aip'); if (b2 && s2) { s2.style.setProperty('--barh', (b2.offsetHeight + 14) + 'px'); } }); }
    bar.querySelectorAll('[data-ai]').forEach(function (b) { b.onclick = function (e) { e.stopPropagation(); tap(b.dataset.ai); }; });
    place(true);
    bindPet(pet);
    if (!S().main.hatched) { stopRoam(); return; }
    if (!ROAM.greeted) { ROAM.greeted = true; setTimeout(greet, 900); }     // v3.96 一打开宠物就动起来打招呼
    checkEvolve();
    startRoam();
  }
  function bindPet(pet) {
    pet.onclick = function (e) {
      doAct(pick(['jump', 'happy', 'spin', 'shy']));
      K.snd(S().main.sound); K.burst('heart', e.clientX, e.clientY);
      var l = pick(lines()); talk(l); K.say(l, Date.now() - ROAM.lastTalk > 4000);
    };
  }
  function place(now) {
    var st = $('.stage'), pet = $('#pet'), bub = $('#bub');
    if (!st || !pet) { return; }
    var W = st.clientWidth, pw = pet.offsetWidth || 200;
    var x = Math.max(pw / 2 + 8, Math.min(W - pw / 2 - 8, ROAM.x * W));
    if (now) { pet.style.transition = 'none'; }
    pet.style.left = x + 'px';
    if (bub) {
      if (now) { bub.style.transition = 'none'; }
      var bw = bub.offsetWidth || 180;
      bub.style.left = Math.max(8, Math.min(W - bw - 8, x - bw / 2)) + 'px';
      bub.style.bottom = Math.min(st.clientHeight * 0.07 + (pet.offsetHeight || 200) + 18, st.clientHeight - (bub.offsetHeight || 60) - 10) + 'px';   // 话长时不顶出宠物屋
      bub.style.top = 'auto';
    }
    if (now) { void pet.offsetWidth; pet.style.transition = ''; if (bub) { bub.style.transition = ''; } }
  }
  function lines() {
    var s = S(), p = s.main, L = [s.line || '你好呀！'];
    if (p.stats.satiety < 40) { L.push('肚子咕咕叫…想吃好吃的！🍖', '我饿啦，打卡给我拿点吃的吧～'); }
    if (p.stats.clean < 40) { L.push('身上痒痒的，想洗泡泡澡🛁'); }
    if (p.stats.mood < 40) { L.push('陪我玩一会儿嘛🎾'); }
    L.push('我们来跳舞吧！💃', '今天你学了什么呀？', '和我说说话吧～💬', '我最喜欢你啦💗', '嘿嘿，我在散步～', '你看我跳得高不高！');
    return L;
  }
  function talk(text, ms) {
    var bub = $('#bub');
    if (!bub) { return; }
    bub.textContent = text; bub.style.opacity = '1';
    if (window.PetView) { PetView.talkText(text); }
    ROAM.lastTalk = Date.now();
    place(false);
    clearTimeout(ROAM.tt);
    ROAM.tt = setTimeout(function () { var b = $('#bub'); if (b) { b.style.opacity = '.0'; } }, ms || 5000);
  }
  function emo(ch) {
    var pet = $('#pet'); if (!pet) { return; }
    var e = document.createElement('div'); e.className = 'emo'; e.textContent = ch; pet.appendChild(e);
    setTimeout(function () { e.remove(); }, 1700);
  }
  var EMO = { happy: '💗', dance: '🎵', jump: '✨', think: '❓', sad: '💧', sleep: '💤', eat: '😋', spin: '🌟', shy: '☺️', wave: '👋', cute: '🥰', clingy: '💕', angry: '💢' };
  var DUR = { happy: 2000, dance: 6000, jump: 1400, think: 2000, sad: 3200, sleep: 6000, eat: 2600, spin: 1100, shy: 2000, wave: 2100, cute: 2400, clingy: 2600, angry: 2800 };
  function doAct(a, ms) {
    var pet = $('#pet'); if (!pet) { return; }
    a = DUR[a] ? a : 'happy';
    Object.keys(DUR).forEach(function (k) { pet.classList.remove('a-' + k); });
    pet.classList.remove('walk', 'a-turn'); void pet.offsetWidth;
    if (a === 'spin' && window.PetView && PetView.canTurn && PetView.canTurn()) {   // ★ 有侧面 / 背面图：跳起来一帧帧真转身
      pet.classList.add('a-turn'); PetView.turn(1);
    } else { pet.classList.add('a-' + a); }
    if (window.PetView) { PetView.act(a); }
    if (a === 'angry' && window.PetView && PetView.view) { PetView.view('back', 1500); }        // 生气：转过身去背对你（有背面图时）
    if (a === 'cute' || a === 'clingy') { var _h = 0; var _iv = setInterval(function () { emo(pick(a === 'cute' ? ['🥰', '✨', '🫶'] : ['💕', '🥺', '💗'])); if (++_h > 3) { clearInterval(_iv); } }, 500); }
    if (a === 'angry') { var _g = 0; var _ia = setInterval(function () { emo(pick(['💢', '😤', '💨'])); if (++_g > 3) { clearInterval(_ia); } }, 520); }
    ROAM.busy = true; ROAM.act = a;
    emo(EMO[a]);
    if (a === 'dance') { danceFx(ms || DUR.dance); }
    clearTimeout(ROAM.at);
    ROAM.at = setTimeout(function () { var p2 = $('#pet'); if (p2) { p2.classList.remove('a-' + a); } ROAM.busy = false; ROAM.act = ''; }, ms || DUR[a]);
  }
  function danceFx(ms) {
    var st = $('.stage'); if (!st) { return; }
    var d = document.createElement('div'); d.className = 'aip-disco'; st.appendChild(d);
    var stop = Date.now() + ms;
    music(ms / 1000, null);
    (function note() {
      if (Date.now() > stop || !document.body.contains(st)) { d.remove(); return; }
      var n = document.createElement('div'); n.className = 'aip-note'; n.textContent = pick(['🎵', '🎶', '✨', '💖', '⭐']);
      var pet = $('#pet'); var x = pet ? pet.offsetLeft : st.clientWidth / 2;
      n.style.left = (x + rnd(-90, 90)) + 'px'; n.style.bottom = rnd(80, 200) + 'px';
      n.style.setProperty('--dx', rnd(-60, 60) + 'px'); n.style.setProperty('--r', rnd(-40, 40) + 'deg');
      st.appendChild(n); setTimeout(function () { n.remove(); }, 2300);
      setTimeout(note, 280);
    })();
  }
  // ——— 自由活动 ———
  function startRoam() { if (ROAM.timer) { return; } ROAM.timer = setTimeout(step, 1200); }
  function stopRoam() { clearTimeout(ROAM.timer); ROAM.timer = null; }
  function step() {
    ROAM.timer = null;
    var pet = $('#pet');
    if (!pet || !S() || !S().main) { return; }
    if (ROAM.busy || document.hidden || document.querySelector('.aip-th')) { ROAM.timer = setTimeout(step, 1500); return; }
    var night = new Date().getHours() >= 21 || new Date().getHours() < 6, r = Math.random();
    if (night && r < 0.35) { doAct('sleep'); talk('呼…呼…好困呀💤', 4000); }
    else if (r < 0.62) { walk(); }
    else if (r < 0.74) { doAct(pick(['jump', 'happy', 'spin', 'wave'])); }
    else if (r < 0.86 && Date.now() - ROAM.lastTalk > 12000) { talk(pick(lines())); doAct('happy'); }
    else { ROAM.dir = -ROAM.dir; var f = pet.querySelector('.pflip'); if (f) { f.classList.toggle('l', ROAM.dir < 0); } }
    ROAM.timer = setTimeout(step, rnd(2600, 5200));
  }
  function walk(to) {
    var pet = $('#pet'); if (!pet) { return; }
    var nx = to == null ? Math.min(0.88, Math.max(0.12, ROAM.x + rnd(-0.45, 0.45))) : to;
    if (Math.abs(nx - ROAM.x) < 0.08) { nx = ROAM.x > 0.5 ? ROAM.x - 0.25 : ROAM.x + 0.25; }
    ROAM.dir = nx >= ROAM.x ? 1 : -1;
    var f = pet.querySelector('.pflip'); if (f) { f.classList.toggle('l', ROAM.dir < 0); }
    ROAM.x = nx;
    pet.classList.add('walk');
    place(false);
    setTimeout(function () { var p2 = $('#pet'); if (p2) { p2.classList.remove('walk'); } }, 2400);
  }

  // ——— 按钮 ———
  var NEED = { bath: ['soap', '香皂', '洗澡'], feed: ['food', '粮食', '喂食'], play: ['toy', '玩具', '玩耍'], read: ['book', '书', '读书'] };
  function tap(k) {
    if (k === 'chat') { chat(); return; }
    if (k === 'album') { album(); return; }
    if (k === 'grow') { growth(); return; }
    if (k === 'dance') { theater('dance'); return; }
    var nd = NEED[k], s = S();
    var have = (s.inv[nd[0]] || 0) + (k === 'feed' ? (s.inv.feast || 0) : 0);
    if (!have) { K.toast('🎒 背包里没有' + nd[1] + '啦<div style="font-size:16px;margin-top:6px">去答题、运动、读书打卡就能得到</div>', 2600); doAct('sad'); return; }
    var item = k === 'feed' && !(s.inv.food || 0) ? 'feast' : nd[0];
    K.act({ act: 'use', item: item }).then(function (r) {
      if (!r) { return; }
      K.merge(r.state);
      theater(k);
    });
  }

  // ——— 小音乐 / 音效（同时送进录像）———
  function ac() { try { AC = AC || new (window.AudioContext || window.webkitAudioContext)(); if (AC.state === 'suspended') { AC.resume(); } return AC; } catch (e) { return null; } }
  function canSound() { var s = S(); return s && s.sound && !(((s.sounds || {}).cur) || {}).mute; }
  function blip(f1, f2, dur, type, vol, t0, dest) {
    var a = ac(); if (!a || !canSound()) { return; }
    var t = a.currentTime + (t0 || 0), o = a.createOscillator(), g = a.createGain();
    o.type = type || 'sine'; o.frequency.setValueAtTime(f1, t); o.frequency.exponentialRampToValueAtTime(Math.max(30, f2 || f1), t + dur);
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(vol || 0.15, t + 0.02); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    o.connect(g); g.connect(a.destination); if (dest) { g.connect(dest); }
    o.start(t); o.stop(t + dur + 0.05);
  }
  var SONG = [523, 659, 784, 659, 587, 698, 880, 698, 523, 659, 784, 1047, 988, 784, 659, 587];
  function music(secs, dest) {
    var a = ac(); if (!a || !canSound()) { return; }
    var beat = 0.25, n = Math.floor(secs / beat);
    for (var i = 0; i < n; i++) {
      blip(SONG[i % SONG.length], SONG[i % SONG.length], 0.22, 'triangle', 0.09, i * beat, dest);
      if (i % 2 === 0) { blip(130, 60, 0.12, 'sine', 0.22, i * beat, dest); }            // 鼓点
      if (i % 4 === 2) { blip(2400, 1800, 0.05, 'square', 0.03, i * beat, dest); }       // 小镲
    }
  }

  // ——— 聊天 ———
  var CHIPS = ['你今天开心吗？', '给我讲个笑话', '我们跳舞吧', '你想吃什么？', '讲个小故事', '我今天学了新东西', '你最喜欢什么颜色？', '我们玩猜谜语吧',
               '你会唱歌吗？', '你今天做了什么？', '给我出一道题', '你害怕什么？', '你的好朋友是谁？', '我有点难过', '夸夸我吧', '你长大想做什么？',
               '我今天打卡了', '晚安', '你喜欢下雨吗？', '我们去冒险吧', '教我一个英语单词', '说一个动物冷知识', '你会变魔术吗？', '我想你了'];
  function chipSet() { return CHIPS.slice().sort(function () { return Math.random() - .5; }).slice(0, 6); }
  function chat() {
    if ($('.aip-sheet')) { return; }
    var s = S(), p = s.main;
    var el = document.createElement('div'); el.className = 'aip-sheet aip-hold';
    el.innerHTML = '<div class="sh"><div class="hd">' + (p.ai_img ? '<img src="' + esc(p.ai_img) + '" alt="">' : '<span style="font-size:34px">🐾</span>')
      + '<b>和' + esc(p.name) + '聊天</b><button class="x" title="关上">✕</button></div>'
      + '<div class="aip-msgs"></div><div class="aip-chips"></div>'
      + '<div class="aip-in"><button class="aip-mic" title="按住说话">🎤</button><input maxlength="60" placeholder="' + (s.kid_mode ? '按住🎤和我说话' : '按住🎤说话，或者打字…') + '"><button class="aip-send">发送</button></div>'
      + '<div class="aip-left"></div></div>';
    document.body.appendChild(el);
    window.scrollTo({ top: 0, behavior: 'smooth' });
    var box = el.querySelector('.aip-msgs'), inp = el.querySelector('input');
    function add(who, text, cls) { var d = document.createElement('div'); d.className = 'aip-m ' + who + (cls ? ' ' + cls : ''); d.innerHTML = '<span>' + esc(text) + '</span>'; box.appendChild(d); box.scrollTop = 1e6; return d; }
    add('pet', '嗨！我是' + p.name + '，想和我聊什么呀？');
    el.querySelector('.x').onclick = function () { el.remove(); };
    function send(body, shown) {
      if (shown) { add('kid', shown); }
      var w = add('pet', '…', 'wait');
      doAct('think', 1600);
      body.t = K.TOKEN; body.m = K.MEMBER();
      fetch(K.U.chat, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'fetch' }, credentials: 'same-origin', body: JSON.stringify(body) })
        .then(function (r) { return r.json(); }).then(function (d) {
          if (!d.ok) { w.remove(); add('pet', d.error || '我没听懂，再说一次吧～'); return; }
          if (!shown && d.heard) { box.insertBefore((function () { var x = document.createElement('div'); x.className = 'aip-m kid'; x.innerHTML = '<span>' + esc(d.heard) + '</span>'; return x; })(), w); }
          w.classList.remove('wait'); w.querySelector('span').textContent = d.reply;
          talk(d.reply, 6000); doAct(d.action);
          K.say(d.reply, true);
          el.querySelector('.aip-left').textContent = d.left != null && !S().kid_mode ? '今天还能聊 ' + d.left + ' 句' : '';
        }, function () { w.remove(); add('pet', '网络不太好，再说一次吧'); });
    }
    function sendText() { var v = inp.value.trim(); if (!v) { return; } inp.value = ''; send({ text: v }, v); }
    el.querySelector('.aip-send').onclick = sendText;
    inp.addEventListener('keydown', function (e) { if (e.key === 'Enter') { sendText(); } });
    function chips() {                                   // v3.97 一排话题点了就聊，「🎲 换一批」换别的（打不了字、用不了麦克风也能一直聊）
      var cb = el.querySelector('.aip-chips');
      cb.innerHTML = '<button data-more style="background:#E3F0FF;color:#2F6FD6">🎲 换一批</button>' + chipSet().map(function (c) { return '<button>' + esc(c) + '</button>'; }).join('');   // 换一批放最前，窄屏也看得到
      cb.scrollLeft = 0;
      cb.querySelectorAll('button').forEach(function (b) { b.onclick = function () { if (b.hasAttribute('data-more')) { chips(); return; } send({ text: b.textContent }, b.textContent); chips(); }; });
    }
    chips();
    micWire(el.querySelector('.aip-mic'), function (text) { send({ text: text }, text); }, function (b64, mime) { send({ audio: b64, mime: mime }, ''); }, function (msg) { add('pet', msg); });
  }
  // 按住说话：先用浏览器语音识别；不支持 / 出错 → 录音交给服务器识别
  function micWire(btn, onText, onAudio, onErr) {
    var SR = window.SpeechRecognition || window.webkitSpeechRecognition, rec = null, mr = null, chunks = [], got = '', srFail = false;
    function start(e) {
      e.preventDefault(); btn.classList.add('on'); got = ''; chunks = [];
      if (SR && !srFail) {
        try {
          rec = new SR(); rec.lang = 'zh-CN'; rec.interimResults = false; rec.maxAlternatives = 1;
          rec.onresult = function (ev) { got = Array.prototype.map.call(ev.results, function (r) { return r[0].transcript; }).join(''); };
          rec.onerror = function (ev) { if (ev.error === 'network' || ev.error === 'not-allowed' || ev.error === 'service-not-allowed') { srFail = true; } };
          rec.onend = function () { if (got) { onText(got); } else if (srFail) { onErr('我没听见，再按住🎤说一次吧'); } };
          rec.start(); return;
        } catch (er) { srFail = true; }
      }
      if (!window.isSecureContext) { btn.classList.remove('on'); onErr('这个网址不是 https，浏览器不让用麦克风：点下面的话题和我聊吧'); return; }
      if (!navigator.mediaDevices || !window.MediaRecorder) { btn.classList.remove('on'); onErr('这台设备不能录音，点下面的话题和我聊吧'); return; }
      navigator.mediaDevices.getUserMedia({ audio: true }).then(function (ms) {
        mr = new MediaRecorder(ms); mr.ondataavailable = function (ev) { if (ev.data && ev.data.size) { chunks.push(ev.data); } };
        mr.onstop = function () {
          ms.getTracks().forEach(function (t) { t.stop(); });
          var b = new Blob(chunks, { type: mr.mimeType || 'audio/webm' });
          if (b.size < 1500) { onErr('说得太短啦，按住🎤多说一会儿'); return; }
          var fr = new FileReader(); fr.onload = function () { onAudio(String(fr.result).split(',')[1], (mr.mimeType || 'audio/webm').split(';')[0]); }; fr.readAsDataURL(b);
        };
        mr.start();
        if (!btn.classList.contains('on')) { mr.stop(); }
      }, function (er) { btn.classList.remove('on'); onErr('麦克风用不了（' + ((er && (er.name || er.message)) || '没有权限') + '），点下面的话题和我聊吧'); });
    }
    function end() {
      if (!btn.classList.contains('on')) { return; }
      btn.classList.remove('on');
      if (rec) { try { rec.stop(); } catch (e) {} rec = null; }
      if (mr && mr.state === 'recording') { mr.stop(); }
    }
    btn.addEventListener('pointerdown', start); btn.addEventListener('pointerup', end); btn.addEventListener('pointerleave', end); btn.addEventListener('pointercancel', end);
  }

  // ——— 精彩瞬间小剧场：画布动画 + 录像 ———
  var TH = {
    bath: { secs: 9, title: '洗澡澡', sky: ['#E3F4FF', '#C8E9FF'], end: '洗得香香的！✨', say: '洗得香香的，谢谢你！' },
    feed: { secs: 8, title: '吃饭饭', sky: ['#FFF4E0', '#FFE3C8'], end: '吃得饱饱的！😋', say: '好好吃呀，谢谢你！' },
    play: { secs: 8, title: '玩小球', sky: ['#E8FFE8', '#C9F2DD'], end: '玩得好开心！🎾', say: '好好玩，再来一次！' },
    read: { secs: 8, title: '读书', sky: ['#F3E8FF', '#E3DAFF'], end: '又学到新东西啦！💡', say: '我又学到新东西啦！' },
    dance: { secs: 9, title: '跳舞', sky: ['#2B2E5A', '#5B4B8A'], end: '跳得真棒！💃', say: '跳舞真开心！' }
  };
  function theater(kind) {
    var T = TH[kind]; if (!T || $('.aip-th')) { return; }
    stopRoam();
    var s = S(), p = s.main;
    var el = document.createElement('div'); el.className = 'aip-th aip-hold';
    el.innerHTML = '<canvas width="720" height="720"></canvas><div class="rec"><i></i>正在录「' + esc(p.name) + T.title + '」</div>';
    document.body.appendChild(el);
    var cv = el.querySelector('canvas'), g = cv.getContext('2d');
    var img = new Image(); img.src = petImageSrc();
    if (isArt()) {                                   // v3.96 形态插画：画布里也做柔和圆形淡出（不然是一块带底色的方图）
      var raw = img; img = { width: 0, height: 0 };
      raw.onload = function () {
        var c2 = document.createElement('canvas'); c2.width = raw.width; c2.height = raw.height; var x2 = c2.getContext('2d');
        x2.drawImage(raw, 0, 0); x2.globalCompositeOperation = 'destination-in';
        var gr = x2.createRadialGradient(c2.width / 2, c2.height * .52, c2.width * .3, c2.width / 2, c2.height * .52, c2.width * .5);
        gr.addColorStop(0, 'rgba(0,0,0,1)'); gr.addColorStop(1, 'rgba(0,0,0,0)'); x2.fillStyle = gr; x2.fillRect(0, 0, c2.width, c2.height);
        img = c2; go();
      };
      raw.onerror = function () { go(); };
    }
    var a = ac(), dest = null, recd = null, chunks = [], t0 = 0, raf = 0, done = false;
    var canRec = (S().ai || {}).moments !== false && cv.captureStream && window.MediaRecorder;
    var parts = [], cap = esc(p.name) + T.title, date = new Date();
    var ds = date.getFullYear() + '-' + ('0' + (date.getMonth() + 1)).slice(-2) + '-' + ('0' + date.getDate()).slice(-2);
    if (canRec) {
      try {
        var vs = cv.captureStream(30), tracks = vs.getVideoTracks();
        if (a && canSound()) { dest = a.createMediaStreamDestination(); tracks = tracks.concat(dest.stream.getAudioTracks()); }
        var mime = ['video/webm;codecs=vp9,opus', 'video/webm;codecs=vp8,opus', 'video/webm', 'video/mp4'].filter(function (m) { return MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported(m); })[0] || '';
        recd = new MediaRecorder(new MediaStream(tracks), mime ? { mimeType: mime, videoBitsPerSecond: 1800000 } : undefined);
        recd.ondataavailable = function (ev) { if (ev.data && ev.data.size) { chunks.push(ev.data); } };
      } catch (e) { recd = null; }
    }
    if (!recd) { el.querySelector('.rec').innerHTML = '🎬 ' + esc(p.name) + T.title; }
    function go() {
      t0 = performance.now();
      if (recd) { try { recd.start(500); } catch (e) { recd = null; } }
      sceneSound(kind, T.secs, dest);
      frame();
    }
    img.onload = go; img.onerror = go;
    setTimeout(function () { if (!t0) { go(); } }, 2500);
    function frame() {
      var t = (performance.now() - t0) / 1000;
      draw(g, kind, T, t, img, parts, cap, ds);
      if (t < T.secs) { raf = requestAnimationFrame(frame); return; }
      finish();
    }
    function finish() {
      if (done) { return; } done = true;
      cancelAnimationFrame(raf);
      K.say(T.say, true);
      if (!recd) { close(); return; }
      recd.onstop = function () {
        var b = new Blob(chunks, { type: recd.mimeType || 'video/webm' });
        var url = URL.createObjectURL(b);
        el.innerHTML = '<video src="' + url + '" controls autoplay playsinline loop></video><div class="rec">🎬 精彩瞬间录好啦，正在存进相册…</div>'
          + '<div class="row"><button class="btn mint" data-again>再看一遍</button><button class="btn" data-ok>好的</button></div>';
        el.querySelector('[data-ok]').onclick = close;
        el.querySelector('[data-again]').onclick = function () { var v = el.querySelector('video'); v.currentTime = 0; v.play(); };
        upload(b, kind, T.secs).then(function (r) { var x = el.querySelector('.rec'); if (x) { x.textContent = r && r.ok ? '✅ 已经存进「🎬 精彩瞬间」，爸爸妈妈也能看到' : '😢 没存上：' + ((r && r.error) || '网络不好'); } });
      };
      try { recd.stop(); } catch (e) { close(); }
    }
    function close() { el.remove(); doAct(kind === 'dance' ? 'dance' : (kind === 'feed' ? 'eat' : 'happy'), kind === 'dance' ? 3000 : undefined); K.burst('party'); startRoam(); K.reload(); }
    el.addEventListener('click', function (e) { if (e.target === el && done) { close(); } });
  }
  function upload(blob, kind, secs) {
    var fd = new FormData();
    fd.append('file', blob, 'moment.' + (/mp4/.test(blob.type) ? 'mp4' : 'webm')); fd.append('kind', kind); fd.append('secs', secs);
    fd.append('t', K.TOKEN); fd.append('m', K.MEMBER());
    return fetch(K.U.moment + K.q({}), { method: 'POST', body: fd, credentials: 'same-origin', headers: { 'X-Requested-With': 'fetch' } })
      .then(function (r) { return r.json(); }, function () { return null; });
  }
  function sceneSound(kind, secs, dest) {
    if (!canSound()) { return; }
    if (kind === 'dance') { music(secs, dest); return; }
    music(secs, dest);                                                                          // 每段都有轻快配乐
    var n = Math.floor(secs * 2.5);
    for (var i = 0; i < n; i++) {
      var t = 0.6 + i * 0.4 + Math.random() * 0.2;
      if (kind === 'bath') { blip(rnd(700, 1400), rnd(1600, 2400), 0.08, 'sine', 0.12, t, dest); }        // 泡泡啵
      else if (kind === 'feed' && i % 2 === 0) { blip(220, 380, 0.09, 'square', 0.06, t, dest); }         // 吧唧
      else if (kind === 'play' && i % 2 === 0) { blip(300, 160, 0.1, 'sine', 0.2, t, dest); }            // 球弹
      else if (kind === 'read' && i % 3 === 0) { blip(1200, 1600, 0.15, 'triangle', 0.06, t, dest); }    // 叮
    }
    blip(880, 1760, 0.4, 'triangle', 0.15, secs - 1.2, dest); blip(1320, 2640, 0.4, 'triangle', 0.12, secs - 1.0, dest);   // 结尾闪亮
  }
  // —— 画面 ——
  function rr(g, x, y, w, h, r) { g.beginPath(); g.moveTo(x + r, y); g.arcTo(x + w, y, x + w, y + h, r); g.arcTo(x + w, y + h, x, y + h, r); g.arcTo(x, y + h, x, y, r); g.arcTo(x, y, x + w, y, r); g.closePath(); }
  function emoji(g, ch, x, y, sz, rot, alpha) { g.save(); g.globalAlpha = alpha == null ? 1 : alpha; g.translate(x, y); g.rotate(rot || 0); g.font = sz + 'px "Apple Color Emoji","Segoe UI Emoji","Noto Color Emoji",sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(ch, 0, 0); g.restore(); }
  function drawPet(g, img, cx, by, w, sx, sy, rot, flip) {
    if (!img || !img.width) { emoji(g, '🐾', cx, by - w / 2, w * 0.6); return; }
    var h = w * img.height / img.width;
    g.save(); g.translate(cx, by); g.rotate(rot || 0); g.scale((flip ? -1 : 1) * (sx || 1), sy || 1);
    g.shadowColor = 'rgba(90,74,94,.25)'; g.shadowBlur = 16; g.shadowOffsetY = 8;
    g.drawImage(img, -w / 2, -h, w, h); g.restore();
  }
  function draw(g, kind, T, t, img, parts, cap, ds) {
    var W = 720, H = 720, k = t / T.secs, i;
    var bg = g.createLinearGradient(0, 0, 0, H); bg.addColorStop(0, T.sky[0]); bg.addColorStop(1, T.sky[1]); g.fillStyle = bg; g.fillRect(0, 0, W, H);
    if (kind === 'bath') {
      for (i = 0; i < 6; i++) { g.fillStyle = i % 2 ? '#D6EEFF' : '#E9F6FF'; g.fillRect(i * 120, 0, 120, 470); }      // 瓷砖
      g.fillStyle = '#BFE3FA'; g.fillRect(0, 470, W, 250);
      if (t < 2.4) { for (i = 0; i < 26; i++) { var dx = 230 + ((i * 53) % 260), dy = (90 + ((t * 600 + i * 37) % 300)); g.fillStyle = 'rgba(100,180,255,.7)'; g.beginPath(); g.ellipse(dx, dy, 4, 9, 0, 0, 7); g.fill(); } emoji(g, '🚿', 360, 70, 80); }
      var wob = t > 2.2 && t < T.secs - 1.6 ? Math.sin(t * 9) * 0.06 : 0;
      drawPet(g, img, 360, 610, 340, 1 + wob, 1 - wob, Math.sin(t * 3) * 0.05);
      rr(g, 110, 540, 500, 160, 80); g.fillStyle = '#FFFFFF'; g.fill(); g.lineWidth = 8; g.strokeStyle = '#FFC6D9'; g.stroke(); g.fillStyle = '#FFE3EC'; for (i = 0; i < 6; i++) { g.beginPath(); g.arc(170 + i * 76, 640, 12, 0, 7); g.fill(); }      // 浴缸
      g.fillStyle = 'rgba(140,205,255,.85)'; g.beginPath(); g.ellipse(360, 552, 240, 28, 0, 0, 7); g.fill();
      for (i = 0; i < 18; i++) { var fx = 140 + i * 26, fy = 540 + Math.sin(t * 3 + i) * 6; g.fillStyle = '#fff'; g.beginPath(); g.arc(fx, fy, 22 + (i % 3) * 6, 0, 7); g.fill(); }   // 泡沫
      if (t > 2.2) { for (i = 0; i < 5; i++) { g.fillStyle = '#fff'; g.beginPath(); g.arc(320 + i * 20, 300 - (i % 2) * 14 + Math.sin(t * 4 + i) * 3, 18, 0, 7); g.fill(); } }   // 头顶泡泡
      emoji(g, '🦆', 170 + ((t * 60) % 380), 528 + Math.sin(t * 4) * 8, 58, Math.sin(t * 4) * 0.2);
      if (Math.random() < 0.45) { parts.push({ x: rnd(150, 570), y: 540, r: rnd(8, 26), v: rnd(60, 140), life: 0 }); }
      parts.forEach(function (b) { b.life += 1 / 30; b.y -= b.v / 30; b.x += Math.sin(b.life * 4) * 1.2; });
      for (i = parts.length - 1; i >= 0; i--) { if (parts[i].y < 40 || parts[i].life > 3.5) { parts.splice(i, 1); } }
      parts.forEach(function (b) { var gr = g.createRadialGradient(b.x - b.r / 3, b.y - b.r / 3, 1, b.x, b.y, b.r); gr.addColorStop(0, 'rgba(255,255,255,.95)'); gr.addColorStop(.7, 'rgba(200,235,255,.35)'); gr.addColorStop(1, 'rgba(255,180,220,.6)'); g.fillStyle = gr; g.beginPath(); g.arc(b.x, b.y, b.r, 0, 7); g.fill(); });
    } else if (kind === 'feed') {
      g.fillStyle = '#F2D3B3'; g.fillRect(0, 520, W, 200);
      var nom = t > 1.6 && t < T.secs - 1.4 ? Math.abs(Math.sin(t * 9)) * 0.08 : 0;
      drawPet(g, img, 360, 600, 320, 1 + nom, 1 - nom, 0);
      g.fillStyle = '#FF8FB1'; g.beginPath(); g.ellipse(360, 640, 130, 34, 0, 0, 7); g.fill(); g.fillStyle = '#FFB3C6'; g.beginPath(); g.ellipse(360, 618, 130, 28, 0, 0, 7); g.fill();   // 饭碗
      var left = Math.max(0, 1 - Math.max(0, t - 1.6) / (T.secs - 3));
      for (i = 0; i < Math.round(9 * left); i++) { emoji(g, ['🍎', '🍖', '🥕', '🍓'][i % 4], 290 + (i % 5) * 34, 606 - Math.floor(i / 5) * 22, 36); }
      if (t < 1.6) { for (i = 0; i < 6; i++) { emoji(g, ['🍎', '🍖', '🥕', '🍓'][i % 4], 300 + i * 24, -40 + Math.min(620, (t * 700) - i * 60), 40); } }
      if (t > 1.6 && Math.random() < 0.18) { parts.push({ x: rnd(260, 460), y: 380, life: 0, ch: pick(['💗', '😋', '✨']) }); }
      parts.forEach(function (b) { b.life += 1 / 30; b.y -= 2.4; }); for (i = parts.length - 1; i >= 0; i--) { if (parts[i].life > 2) { parts.splice(i, 1); } }
      parts.forEach(function (b) { emoji(g, b.ch, b.x, b.y, 40, 0, 1 - b.life / 2); });
    } else if (kind === 'play') {
      g.fillStyle = '#9FE0A8'; g.fillRect(0, 540, W, 180);
      for (i = 0; i < 12; i++) { emoji(g, '🌼', 40 + i * 60, 600 + (i % 2) * 40, 30); }
      var bx = 360 + Math.sin(t * 1.6) * 230, by = 540 - Math.abs(Math.sin(t * 3.2)) * 300;
      var px = 360 + Math.sin(t * 1.6 - 0.5) * 170, jump = Math.abs(Math.sin(t * 3.2 - 0.6)) * 90;
      drawPet(g, img, px, 590 - jump, 280, 1, 1, Math.sin(t * 3.2) * 0.1, Math.cos(t * 1.6 - 0.5) < 0);
      emoji(g, '🎾', bx, by, 64, t * 6);
      if (Math.random() < 0.15) { parts.push({ x: px + rnd(-80, 80), y: 400, life: 0, ch: pick(['⭐', '✨', '💫']) }); }
      parts.forEach(function (b) { b.life += 1 / 30; b.y -= 2; }); for (i = parts.length - 1; i >= 0; i--) { if (parts[i].life > 1.6) { parts.splice(i, 1); } }
      parts.forEach(function (b) { emoji(g, b.ch, b.x, b.y, 34, 0, 1 - b.life / 1.6); });
    } else if (kind === 'read') {
      g.fillStyle = '#E2D3F7'; g.fillRect(0, 540, W, 180);
      emoji(g, '🪴', 90, 480, 90); emoji(g, '📚', 630, 500, 80);
      drawPet(g, img, 360, 600, 300, 1, 1, Math.sin(t * 1.2) * 0.06);
      g.save(); g.translate(360, 560); g.rotate(Math.sin(t * 1.5) * 0.04);
      rr(g, -150, -10, 150, 110, 14); g.fillStyle = '#fff'; g.fill(); g.strokeStyle = '#B9A6FF'; g.lineWidth = 6; g.stroke();
      rr(g, 0, -10, 150, 110, 14); g.fill(); g.stroke();
      g.fillStyle = '#C9B8F0'; for (i = 0; i < 4; i++) { g.fillRect(-130, 14 + i * 20, 110, 6); g.fillRect(20, 14 + i * 20, 110, 6); } g.restore();
      if (Math.random() < 0.2) { parts.push({ x: rnd(220, 500), y: 520, life: 0, ch: pick(['A', 'B', 'C', '1', '2', '3', '字', '★', '♪']) }); }
      parts.forEach(function (b) { b.life += 1 / 30; b.y -= 2.2; }); for (i = parts.length - 1; i >= 0; i--) { if (parts[i].life > 2.4) { parts.splice(i, 1); } }
      g.font = 'bold 40px "Varela Round","Microsoft YaHei",sans-serif'; g.textAlign = 'center';
      parts.forEach(function (b) { g.globalAlpha = 1 - b.life / 2.4; g.fillStyle = ['#FF8FB1', '#7FB8FF', '#FFC23C', '#4CCB8E'][Math.floor(b.x) % 4]; g.fillText(b.ch, b.x, b.y); }); g.globalAlpha = 1;
      if (t > T.secs - 2) { emoji(g, '💡', 360, 150, 90 + Math.sin(t * 10) * 6); }
    } else if (kind === 'dance') {
      g.save(); g.translate(360, -60);
      for (i = 0; i < 8; i++) { g.rotate(Math.PI / 4 + Math.sin(t) * 0.02); g.fillStyle = ['rgba(255,143,177,.25)', 'rgba(159,208,255,.25)', 'rgba(255,224,122,.25)', 'rgba(143,227,187,.25)'][i % 4]; g.beginPath(); g.moveTo(0, 0); g.lineTo(-90, 900); g.lineTo(90, 900); g.fill(); }
      g.restore();
      g.fillStyle = '#3B3470'; g.fillRect(0, 560, W, 160);
      for (i = 0; i < 8; i++) { g.fillStyle = ['#FF8FB1', '#9FD0FF', '#FFE07A', '#8FE3BB'][(i + Math.floor(t * 4)) % 4]; g.fillRect(i * 90 + 4, 566, 82, 46); }      // 灯光地板
      emoji(g, '🪩', 600, 150, 70, t * 2);
      var bt = t * 4, ph = bt % 1, sq = Math.sin(ph * Math.PI) * 0.12;
      drawPet(g, img, 360 + Math.sin(t * 2) * 90, 600 - Math.abs(Math.sin(t * Math.PI * 2)) * 50, 300, 1 + sq, 1 - sq, Math.sin(t * Math.PI * 2) * 0.22, Math.sin(t * 2) < 0);
      if (Math.random() < 0.3) { parts.push({ x: rnd(80, 640), y: 560, life: 0, ch: pick(['🎵', '🎶', '✨', '💖', '⭐']) }); }
      parts.forEach(function (b) { b.life += 1 / 30; b.y -= 3; b.x += Math.sin(b.life * 5) * 2; }); for (i = parts.length - 1; i >= 0; i--) { if (parts[i].life > 2) { parts.splice(i, 1); } }
      parts.forEach(function (b) { emoji(g, b.ch, b.x, b.y, 40, 0, 1 - b.life / 2); });
    }
    // 片头标题 / 片尾
    g.save();
    rr(g, 20, 20, 680, 70, 35); g.fillStyle = 'rgba(255,255,255,.88)'; g.fill();
    g.fillStyle = '#E0588A'; g.font = 'bold 34px "Varela Round","PingFang SC","Microsoft YaHei",sans-serif'; g.textAlign = 'left'; g.textBaseline = 'middle';
    g.fillText('🎬 ' + cap, 46, 56); g.fillStyle = '#9A8AA0'; g.font = 'bold 22px "Varela Round","Microsoft YaHei",sans-serif'; g.textAlign = 'right'; g.fillText(ds, 676, 56);
    if (t > T.secs - 1.8) {
      var a2 = Math.min(1, (t - (T.secs - 1.8)) / 0.4), sc = 0.7 + 0.3 * Math.min(1, a2 * 1.4);
      g.globalAlpha = a2; g.translate(360, 330); g.scale(sc, sc);
      rr(g, -260, -60, 520, 120, 60); g.fillStyle = '#fff'; g.fill(); g.lineWidth = 6; g.strokeStyle = '#FFB3C6'; g.stroke();
      g.fillStyle = '#E0588A'; g.font = 'bold 46px "Varela Round","PingFang SC","Microsoft YaHei",sans-serif'; g.textAlign = 'center'; g.fillText(T.end, 0, 4);
    }
    g.restore();
    if (k > 0.98) { for (i = 0; i < 20; i++) { emoji(g, pick(['🎉', '✨', '💗', '⭐']), rnd(40, 680), rnd(120, 680), 34); } }
  }

  // ——— 相册 ———
  function album() {
    fetch(K.U.moments + K.q({}), { credentials: 'same-origin', headers: { 'X-Requested-With': 'fetch' } }).then(function (r) { return r.json(); }).then(function (d) {
      var items = ((d && d.items) || []).map(function (x) { return Object.assign({}, x, { url: x.url + K.q({}) }); });   // 带上孩子口令才能看
      var m = K.modal('<h2>🎬 精彩瞬间</h2>' + (items.length ? '<div class="aip-album">' + items.map(function (x, i) {
        return '<div class="v" data-i="' + i + '"><video src="' + esc(x.url) + '#t=1" preload="metadata" muted playsinline></video><div class="t">' + esc(x.title) + '</div><div class="d">' + esc(x.at) + '</div></div>'; }).join('') + '</div>'
        : '<div class="sub" style="text-align:center;padding:20px">还没有小视频～<br>给宠物洗澡、喂食、玩耍、读书、跳舞，都会自动录下来哦</div>')
        + '<div class="row" style="justify-content:center;margin-top:12px"><button class="btn ghost" data-x>关上</button></div>');
      m.querySelector('[data-x]').onclick = function () { m.remove(); };
      m.querySelectorAll('[data-i]').forEach(function (b) { b.onclick = function () {
        var x = items[+b.dataset.i], el = document.createElement('div'); el.className = 'aip-th';
        el.innerHTML = '<video src="' + esc(x.url) + '" controls autoplay playsinline></video><div class="rec">' + esc(x.title) + ' · ' + esc(x.at) + '</div><div class="row"><button class="btn" data-c>关上</button></div>';
        document.body.appendChild(el); el.querySelector('[data-c]').onclick = function () { el.remove(); };
      }; });
    });
  }

  // ——— v3.96 打开就打招呼（「打开宠物会动，比如说主人好呀，今天打卡了吗？已经打卡了就说还有什么没完成的继续完成」）———
  function greet() {
    var _ld = document.getElementById('lqLoad');                // 加载画面还没揭开：等它揭开再打招呼（孩子才看得到撒娇 / 发脾气）
    if (_ld && !_ld.classList.contains('out')) { setTimeout(greet, 400); return; }
    var s = S(); if (!s || !s.main) { return; }
    var ts = (s.tasks || []).filter(function (t) { return t.key !== 'praise'; });
    var done = ts.filter(function (t) { return t.done; }).map(function (t) { return t.label; });
    var todo = ts.filter(function (t) { return !t.done; }).map(function (t) { return t.label; });
    var who = '主人';
    var line;
    if (!done.length) { line = who + '好呀！今天打卡了吗？做完一项打卡，我就能长大一点哦～'; }
    else if (todo.length) { line = who + '好呀！今天你已经完成了' + done.slice(0, 2).join('、') + '，还有' + todo.slice(0, 2).join('、') + '没完成，继续加油！'; }
    else { line = who + '好呀！今天的任务全都完成啦，你真棒！陪我玩一会儿吧～'; }
    var p = s.main;
    if (p.stats && p.stats.satiety < 30) { line += '我有点饿了哦。'; }
    if (p.art_next && !s.kid_mode) { line += ' 再升 ' + Math.max(1, p.art_next.level - p.level) + ' 级我就变成「' + p.art_next.name + '」的样子啦！'; }
    // ★ 2026-11-10：按孩子今天的状态先表现情绪（撒娇 / 卖萌 / 发脾气 / 难过 / 困了），说它的话；然后再说今天的任务
    var em = s.emotion || {};
    if (em.kind && em.line && em.kind !== 'happy') {
      var EA = { angry: 'angry', clingy: 'clingy', cute: 'cute', sad: 'sad', sleepy: 'sleep' }[em.kind] || 'happy';
      setTimeout(function () { doAct(EA); }, 600);
      talk(em.line, 6000); K.say(em.line.replace(/[～！💢🥺🫶✨💗💧🌙🛁💤]/g, '，'), true);
      setTimeout(function () { talk(line, 8000); }, 6500);
      if (em.kind === 'angry') { setTimeout(function () { doAct('shy'); }, 6600); }     // 气完了又软下来
      return;
    }
    walk(0.5); setTimeout(function () { doAct(em.kind === 'happy' && Math.random() < 0.5 ? 'cute' : 'wave'); }, 2500); setTimeout(function () { doAct('jump'); }, 4600);
    talk(line, 9000); K.say(line.replace(/[～！]/g, '，'), true);
  }
  // ——— v3.96 成长之路：现在的样子 + 8 个形态（以后的样子先看一眼，灰色写「Lv X 解锁」）———
  function growth() {
    var p = S().main, F = p.forms || []; if (!F.length) { return; }
    var cur = p.art_tier || 1, now = (p.fig && p.fig.img) || p.ai_img || '';
    // ★ 2026-11-10：现在这一格永远是它现在的样子（AI 公仔图，带现在穿的）；以后的样子还没画好 → 用现在这只的剪影 + 「？」，不放画风不同的程序 3D
    function src(f) { return f.tier === cur && now ? now : (f.url || now); }
    function sil(f) { return !(f.tier === cur && now) && !f.url && now; }
    function big(t) {
      var f = F[t - 1], lock = t > cur, sh = sil(f);
      return '<div class="big2"><img src="' + esc(src(f)) + '" alt=""' + (sh ? ' style="filter:brightness(0) opacity(.18)"' : (lock ? ' style="filter:grayscale(.2)"' : '')) + '><span class="lvtag">Lv.' + f.level + '</span>'
        + (sh ? '<div style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-size:64px;color:#9A8FB0;font-weight:900">?</div>' : '')
        + (lock ? '<div class="lk">🔒 升到 Lv' + f.level + (sh ? ' 揭晓新样子（快升级时会先画好）' : ' 就变成这个样子') + '</div>' : '') + '</div>'
        + '<h2 style="margin:0">第 ' + t + ' 个样子 · ' + esc(f.name) + (t === cur ? ' <span class="chip" style="font-size:13px">现在</span>' : '') + '</h2>';
    }
    var nx = p.art_next;
    var m = K.modal('<div class="grow" style="text-align:center"><div data-big>' + big(cur) + '</div>'
      + '<div class="sub" style="margin:6px 0 12px">' + (nx ? '再升 <b>' + Math.max(1, nx.level - p.level) + '</b> 级就变成「' + esc(nx.name) + '」的样子；每次打卡都能得经验' : '已经是最厉害的「传说」样子啦！') + '</div>'
      + '<div class="strip">' + F.map(function (f) { return '<div data-t="' + f.tier + '" class="' + (f.tier > cur ? 'off' : '') + (f.tier === cur ? ' on' : '') + '"><img src="' + esc(src(f)) + '" alt="" loading="lazy"' + (sil(f) ? ' style="filter:brightness(0) opacity(.18)"' : '') + '><span>' + (f.tier > cur ? '🔒' : '') + 'Lv' + f.level + '</span></div>'; }).join('') + '</div>'
      + '<div class="row" style="justify-content:center;margin-top:14px"><button class="btn ghost" data-x>关上</button></div></div>');
    m.querySelector('[data-x]').onclick = function () { m.remove(); };
    m.querySelectorAll('[data-t]').forEach(function (d) { d.onclick = function () {
      m.querySelectorAll('[data-t]').forEach(function (x) { x.classList.remove('on'); }); d.classList.add('on');
      m.querySelector('[data-big]').innerHTML = big(+d.dataset.t); K.snd('pop'); }; });
  }
  // ——— v3.96 变身：形态升级时放一段「旧样子 → 新样子」的变身动画 ———
  function checkEvolve() {
    var p = S().main; if (!p || !p.forms || !p.art_tier) { return; }
    var key = 'lqart_' + p.id, old = 0;
    try { old = +localStorage.getItem(key) || 0; localStorage.setItem(key, p.art_tier); } catch (e) { return; }
    if (!old || p.art_tier <= old) { return; }
    var a = p.forms[old - 1], b = p.forms[p.art_tier - 1];
    var el = document.createElement('div'); el.className = 'evo aip-hold';
    el.innerHTML = '<div class="ring"><img class="od" src="' + esc(a.url) + '" alt=""><img class="nw" src="' + esc(b.url) + '" alt=""></div>'
      + '<h2>✨ ' + esc(p.name) + ' 变身啦！</h2><div class="s">变成了第 ' + p.art_tier + ' 个样子「' + esc(b.name) + '」' + (p.art_next ? '，Lv' + p.art_next.level + ' 还会再变哦' : '') + '</div>'
      + '<button class="btn gold">太棒了！</button>';
    document.body.appendChild(el);
    setTimeout(function () { el.classList.add('go'); K.snd('up'); K.burst('party'); }, 1300);
    setTimeout(function () { K.say(p.name + '变身啦！我变成了' + b.name + '的样子', true); }, 1500);
    el.querySelector('button').onclick = function () { el.remove(); };
  }

  window.AIPet = {
    init: function (api) { K = api; },
    mount: mount, act: doAct, talk: talk, chat: chat, theater: theater, album: album, growth: growth,
    busy: function () { return !!document.querySelector('.aip-hold'); }
  };
})();
