/* 家庭打卡 · 3D 宠物（2026-11-01「宠物参考截图做成 3D 展示动画；衣服、玩具跟宠物要匹配；等级和衣服要匹配」「孩子说现在的宠物一点都不好看」）
 *
 * 风格：软陶 / 盲盒公仔 —— 大头圆身、亮晶晶大眼睛、粉腮红、哑光带绒感的材质、柔和打光、浅色渐变底。
 * 全部是程序生成的模型（不用外部 3D 文件）：每个物种按 lqpet.SPECIES 里的参数（毛色 / 耳朵 / 尾巴 / 花纹）拼出来，
 * 装扮、玩具都挂在固定部位（头顶 / 脖子 / 身体 / 背后 / 脸 / 胸前 / 翅膀）上 → 换哪个物种都对得上。
 * 穿什么由服务器算好（lqpet.look3d：等级形态的装扮逐级累加 + 孩子自己穿的按部位顶替），这里只负责画。
 *
 * 用法：
 *   Pet3D.ok()                          浏览器能不能画 3D（不能就继续用原来的图）
 *   var h = Pet3D.mount(el, look, opt)  在 el 里放一个会动的 3D 宠物（可拖动转圈看三面）
 *     h.set(look) / h.play('hop'|'spin'|'happy'|'dance'|'toy:ct_ball') / h.face(-1|1) / h.destroy()
 *   Pet3D.snap(look, size)              拍一张透明底 PNG（dataURL），给列表、相册、电脑锁屏用
 * 依赖 three.js r149（static/vendor/three/three.min.js，MIT）。 */
(function () {
  'use strict';
  var T = window.THREE;
  var VER = 1;

  // ═══════════════ 小工具 ═══════════════
  function col(c, d) { try { return new T.Color(c || d || '#FFFFFF'); } catch (e) { return new T.Color(d || '#FFFFFF'); } }
  function shade(c, k) { var x = col(c).clone(); var h = {}; x.getHSL(h); x.setHSL(h.h, h.s, Math.max(0, Math.min(1, h.l * k))); return x; }
  function mix(a, b, t) { return col(a).clone().lerp(col(b), t); }
  function lum(c) { var x = col(c); return 0.299 * x.r + 0.587 * x.g + 0.114 * x.b; }

  var MATS = {};
  function clay(c, o) {          // 软陶：哑光 + 一点绒感（sheen）
    o = o || {};
    var key = 'c' + col(c).getHexString() + JSON.stringify(o);
    if (MATS[key]) { return MATS[key]; }
    var m = new T.MeshPhysicalMaterial({ color: col(c), roughness: o.r != null ? o.r : 0.66, metalness: o.m || 0, sheen: (o.sheen != null ? o.sheen : 0.35) * 1.4,
      sheenRoughness: 0.6, sheenColor: col('#FFF6F0').multiplyScalar(0.5), clearcoat: o.cc != null ? o.cc : 0.06, clearcoatRoughness: 0.5,
      emissive: o.em ? col(o.em) : col('#000000'), emissiveIntensity: o.ei || 0, transparent: !!o.op, opacity: o.op || 1 });
    MATS[key] = m;
    return m;
  }
  function gloss(c) { return clay(c, { r: 0.12, sheen: 0, cc: 1 }); }                        // 眼睛、鼻头：亮晶晶
  function metal(c) { return clay(c, { r: 0.25, m: 0.25, sheen: 0, cc: 1, em: c, ei: 0.22 }); }     // 皇冠、铃铛（没有环境反光：金属度低一点 + 微微自发光，才是亮金色）
  function jelly(c) { return clay(c, { r: 0.12, sheen: 0, cc: 1, em: c, ei: 0.22, op: 0.92 }); }     // 果冻角：亮、透
  function glow(c, k) { return clay(c, { r: 0.4, sheen: 0, em: c, ei: k || 0.9 }); }

  var GEO = {};
  function sph(r, ws, hs) { var k = 's' + r + (ws || 32); return GEO[k] || (GEO[k] = new T.SphereGeometry(r, ws || 32, hs || 24)); }
  function mesh(g, m, p, s, rot) {
    var x = new T.Mesh(g, m);
    if (p) { x.position.set(p[0], p[1], p[2]); }
    if (s) { if (typeof s === 'number') { x.scale.setScalar(s); } else { x.scale.set(s[0], s[1], s[2]); } }
    if (rot) { x.rotation.set(rot[0], rot[1], rot[2]); }
    x.castShadow = true;
    return x;
  }
  function ball(r, m, p, s, rot) { return mesh(sph(r), m, p, s, rot); }
  function cone(r, h, m, p, rot, s) { return mesh(new T.ConeGeometry(r, h, 24, 1), m, p, s, rot); }
  function cyl(rt, rb, h, m, p, rot, s, seg) { return mesh(new T.CylinderGeometry(rt, rb, h, seg || 28, 1), m, p, s, rot); }
  function tor(R, r, m, p, rot, arc, s) { return mesh(new T.TorusGeometry(R, r, 14, 40, arc || Math.PI * 2), m, p, s, rot); }
  function tube(pts, r, m, closed) {
    var c = new T.CatmullRomCurve3(pts.map(function (a) { return new T.Vector3(a[0], a[1], a[2]); }));
    var x = new T.Mesh(new T.TubeGeometry(c, 40, r, 12, !!closed), m);
    x.castShadow = true;
    return x;
  }
  function rbox(w, h, d, rad, m, p, rot) {        // 圆角方块（书包、积木、书）
    var s = new T.Shape(), x = -w / 2, y = -h / 2, r = Math.min(rad, w / 2, h / 2);
    s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.quadraticCurveTo(x + w, y, x + w, y + r); s.lineTo(x + w, y + h - r);
    s.quadraticCurveTo(x + w, y + h, x + w - r, y + h); s.lineTo(x + r, y + h); s.quadraticCurveTo(x, y + h, x, y + h - r);
    s.lineTo(x, y + r); s.quadraticCurveTo(x, y, x + r, y);
    var g = new T.ExtrudeGeometry(s, { depth: Math.max(0.001, d - 2 * Math.min(rad, d / 2)), bevelEnabled: true, bevelSize: Math.min(rad, d / 2) * 0.9,
      bevelThickness: Math.min(rad, d / 2), bevelSegments: 4, curveSegments: 8 });
    g.center();
    return mesh(g, m, p, null, rot);
  }
  function grp(p, rot, s) { var g = new T.Group(); if (p) { g.position.set(p[0], p[1], p[2]); } if (rot) { g.rotation.set(rot[0], rot[1], rot[2]); } if (s) { g.scale.setScalar(s); } return g; }
  function add(g) { for (var i = 1; i < arguments.length; i++) { if (arguments[i]) { g.add(arguments[i]); } } return g; }

  var TEX = {};
  function canvasTex(key, w, h, draw) {
    if (TEX[key]) { return TEX[key]; }
    var c = document.createElement('canvas'); c.width = w; c.height = h;
    draw(c.getContext('2d'), w, h);
    var t = new T.CanvasTexture(c); t.encoding = T.sRGBEncoding; t.anisotropy = 4;
    TEX[key] = t;
    return t;
  }
  function starPath(ctx, x, y, r1, r2, n) {
    ctx.beginPath();
    for (var i = 0; i < n * 2; i++) { var a = -Math.PI / 2 + i * Math.PI / n, r = i % 2 ? r2 : r1; ctx.lineTo(x + Math.cos(a) * r, y + Math.sin(a) * r); }
    ctx.closePath();
  }
  function spriteTex(kind, c) {
    return canvasTex('sp' + kind + c, 128, 128, function (x, w) {
      var g;
      x.translate(w / 2, w / 2);
      if (kind === 'star') { x.fillStyle = c; starPath(x, 0, 0, 52, 22, 4); x.fill(); }
      else if (kind === 'heart') { x.fillStyle = c; x.beginPath(); x.moveTo(0, 40); x.bezierCurveTo(-70, -10, -30, -60, 0, -26); x.bezierCurveTo(30, -60, 70, -10, 0, 40); x.fill(); }
      else if (kind === 'petal') { x.fillStyle = c; x.beginPath(); x.ellipse(0, 0, 26, 46, 0.5, 0, Math.PI * 2); x.fill(); }
      else if (kind === 'bubble') { g = x.createRadialGradient(-14, -14, 4, 0, 0, 56); g.addColorStop(0, 'rgba(255,255,255,.95)'); g.addColorStop(0.35, 'rgba(255,255,255,.15)'); g.addColorStop(0.85, c); g.addColorStop(1, 'rgba(255,255,255,0)'); x.fillStyle = g; x.beginPath(); x.arc(0, 0, 58, 0, Math.PI * 2); x.fill(); }
      else if (kind === 'coin') { x.fillStyle = '#F5B82E'; x.beginPath(); x.arc(0, 0, 50, 0, Math.PI * 2); x.fill(); x.fillStyle = '#FFE27A'; x.beginPath(); x.arc(0, 0, 38, 0, Math.PI * 2); x.fill(); x.fillStyle = '#F5B82E'; x.fillRect(-9, -9, 18, 18); }
      else if (kind === 'z') { x.fillStyle = c; x.font = 'bold 96px sans-serif'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText('Z', 0, 0); }
      else { g = x.createRadialGradient(0, 0, 2, 0, 0, 62); g.addColorStop(0, c); g.addColorStop(0.4, c.replace(')', ',.5)').replace('rgb', 'rgba')); g.addColorStop(1, 'rgba(255,255,255,0)'); x.fillStyle = g; x.beginPath(); x.arc(0, 0, 62, 0, Math.PI * 2); x.fill(); }
    });
  }
  function sprite(kind, c, s) {
    var m = new T.SpriteMaterial({ map: spriteTex(kind, c), transparent: true, depthWrite: false });
    var x = new T.Sprite(m); x.scale.setScalar(s || 0.2);
    return x;
  }
  function rgbStr(c) { var x = col(c); return 'rgb(' + Math.round(x.r * 255) + ',' + Math.round(x.g * 255) + ',' + Math.round(x.b * 255) + ')'; }

  // 物体贴在球面上：中心 c、半径 r，方位 yaw（左右，0 = 正前）/ pitch（上下，0 = 赤道，正 = 往上）
  function onBall(c, r, yaw, pitch, out) {
    var cp = Math.cos(pitch);
    return [c[0] + r * Math.sin(yaw) * cp, c[1] + r * Math.sin(pitch), c[2] + r * Math.cos(yaw) * cp + (out || 0)];
  }
  function faceOut(o, yaw, pitch) { o.rotation.set(-pitch, yaw, 0, 'YXZ'); return o; }

  // ═══════════════ 宠物本体 ═══════════════
  // 比例：q 版公仔 —— 头大（半径 .62）身小；脚底在 y=0，头心 y≈1.36，整只高 ≈2
  var STAGE = { egg: { s: 0.9 }, baby: { s: 0.86, head: 1.08 }, teen: { s: 0.94, head: 1.0 }, adult: { s: 1.0, head: 0.96 }, evolved: { s: 1.04, head: 0.96 } };
  var BIRD = { beak: 1, beak_pen: 1 };
  var SEA = { flipper: 1 };

  function build(look) {
    var sp = look.sp || {};
    var st = STAGE[look.stage] || STAGE.baby;
    var root = new T.Group();
    var rig = { root: root, look: look };
    if (look.stage === 'egg') { return buildEgg(look, rig); }
    var bodyC = look.skin || sp.body || '#F7F1EA', bellyC = sp.belly || '#FFFFFF', accC = sp.accent || '#FFB3C6';
    if (look.skin && lum(bellyC) > 0.92) { bellyC = mix(look.skin, '#FFFFFF', 0.72); }
    if (lum(bellyC) < 0.4) { bellyC = '#F7F2EA'; }          // 深色肚皮（小熊猫）在公仔风格里显脏：改成浅色
    var mBody = clay(bodyC, { sheen: 0.55 + 0.08 * (look.glow || 0), cc: (look.glow || 0) >= 3 ? 0.25 : 0 });
    var mBelly = clay(bellyC), mAcc = clay(accC), mInner = clay(mix(accC, '#FFB3C6', 0.5)), mDark = clay('#3A2E2E', { r: 0.5 });
    var hs = st.head || 1;
    var HR = 0.72 * hs, HC = [0, 1.52 + (hs - 1) * 0.25, 0.04];
    rig.HR = HR; rig.HC = HC;
    var body = grp(), head = grp(HC), torso = grp([0, 0, 0]);
    rig.body = body; rig.head = head; rig.torso = torso;
    add(root, body); add(body, torso, head);

    // —— 身体：公仔式胖墩墩的身子 + 白肚皮 + 两条短腿 ——
    var B = { c: [0, 0.6, 0], r: 0.47, sy: 1.0, sz: 0.9 };
    rig.B = B;
    add(torso, ball(B.r, mBody, B.c, [1, B.sy, B.sz]));
    add(torso, ball(B.r * 0.94, mBody, [0, 0.42, 0], [1.08, 0.7, 0.95]));                 // 下半身更宽（坐得稳）
    add(torso, ball(B.r * 0.62, mBelly, [0, 0.56, B.r * 0.66], [0.95, 1.2, 0.5]));        // 白肚皮
    rig.legs = [];
    [-1, 1].forEach(function (k) {
      var f = grp([0.2 * k, 0.16, 0.04]);
      add(f, ball(0.19, mBody, [0, 0, 0], [0.95, 0.95, 1.05]));
      add(f, ball(0.17, mBody, [0, -0.08, 0.05], [1, 0.55, 1.2]));
      add(f, ball(0.07, mInner, [0, -0.09, 0.24], [1.1, 0.75, 0.3]));
      add(body, f);
      rig.legs.push(f);
    });
    // 手：短短的小胳膊（鸟是小翅膀，海里的是鳍）
    rig.arms = [];
    [-1, 1].forEach(function (k) {
      var a = grp([0.44 * k, 0.86, 0.06], [0, 0, 0.42 * k]);
      if (BIRD[sp.extra] || sp.ears === 'crest' && sp.tail === 'phoenix') { add(a, ball(0.17, mBody, [0.04 * k, -0.08, 0], [0.55, 1.15, 0.9], [0, 0, 0.3 * k])); }
      else if (SEA[sp.tail] && (sp.ears === 'none' || sp.code === 'kun')) { add(a, ball(0.16, mBody, [0.05 * k, -0.08, 0], [0.5, 1.1, 0.75], [0, 0, 0.5 * k])); }
      else { add(a, ball(0.14, mBody, [0, -0.16, 0], [0.85, 1.6, 0.85])); add(a, ball(0.1, mBody, [0, -0.36, 0.02])); }
      add(body, a);
      rig.arms.push(a);
    });

    // —— 头 ——
    add(head, ball(HR, mBody, [0, 0, 0], [1.12, 0.95, 0.96]));
    // 脸下半部浅色（嘴筒 / 脸颊）
    var beak = BIRD[sp.extra];
    if (!beak && sp.extra !== 'snout') {
      var muzC = (sp.extra === 'mask' || sp.extra === 'redmask' || lum(bodyC) < 0.45) ? bellyC : mix(bodyC, '#FFFFFF', 0.72);
      if (sp.code === 'panda' || sp.code === 'samoyed' || sp.code === 'bichon' || lum(bodyC) > 0.93 || lum(muzC) < 0.5) { muzC = '#FFFFFF'; }
      if (lum(muzC) > 0.9) { muzC = '#F7F2EA'; }
      add(head, ball(HR * 0.46, clay(muzC), onBall([0, 0, 0], HR * 0.66, 0, -0.42), [1.25, 0.82, 0.8]));
    }
    if (beak && lum(bodyC) < 0.6) { add(head, faceOut(ball(HR * 0.62, clay(lum(bellyC) > 0.6 ? bellyC : '#FFFFFF'), onBall([0, 0, 0], HR * 0.84, 0, -0.14), [1.2, 1.0, 0.18]), 0, -0.14)); }
    if (sp.code === 'fox' || sp.code === 'jiuwei') { [-1, 1].forEach(function (k) { add(head, ball(HR * 0.34, clay('#FFFFFF'), onBall([0, 0, 0], HR * 0.7, 0.55 * k, -0.42), [1.1, 0.8, 0.8])); }); }
    rig.face = grp(); add(head, rig.face);
    face(rig, look, sp, HR, mDark, accC);
    ears(rig, sp, HR, mBody, mInner, mAcc, bodyC, accC);
    extras(rig, sp, HR, mBody, mBelly, mAcc, mDark, bodyC, bellyC, accC);
    tail(rig, sp, mBody, mBelly, mAcc, bodyC, bellyC, accC);

    // 阶段比例
    root.scale.setScalar(st.s);
    wear(rig, look);
    fx(rig, look);
    return rig;
  }

  function buildEgg(look, rig) {
    var sp = look.sp || {};
    var e = grp([0, 0, 0]);
    add(e, ball(0.62, clay('#FFF7EC', { sheen: 0.6 }), [0, 0.72, 0], [0.9, 1.15, 0.9]));
    for (var i = 0; i < 7; i++) {
      var yaw = i * 0.9, pitch = -0.4 + (i % 3) * 0.45;
      add(e, faceOut(ball(0.13, clay(sp.body || '#FFB3C6'), onBall([0, 0.72, 0], 0.6, yaw, pitch), [1, 1, 0.25]), yaw, pitch));
    }
    rig.root.add(e); rig.egg = e; rig.body = e; rig.head = e; rig.HR = 0.6; rig.HC = [0, 0.72, 0];
    return rig;
  }

  // —— 五官 ——
  function face(rig, look, sp, HR, mDark, accC) {
    var f = rig.face, ex = look.expr || 'normal';
    var eyeC = sp.eye || '#2B2224';
    var ey = -0.04, ex0 = 0.36;
    if (sp.extra === 'mask' && (sp.code === 'panda' || sp.code === 'ragdoll' || sp.code === 'husky')) {      // 熊猫 / 布偶 / 哈士奇：眼圈
      var mc = sp.code === 'panda' ? '#2F2F3A' : shade(sp.body || '#888', sp.code === 'husky' ? 0.62 : 0.72);
      [-1, 1].forEach(function (k) { add(f, faceOut(ball(HR * 0.25, clay(sp.code === 'panda' ? '#26262E' : mc, { r: 0.6 }), onBall([0, 0, 0], HR * 0.9, (ex0 + 0.05) * k, ey - 0.04), [0.92, 1.18, 0.32], [0, 0, -0.6 * k]), (ex0 + 0.05) * k, ey - 0.04)); });
    }
    rig.eyes = [];
    [-1, 1].forEach(function (k) {
      var p = onBall([0, 0, 0], HR * 0.95, ex0 * k, ey);
      var g = faceOut(grp(p), ex0 * k, ey);
      if (ex === 'sleep' || ex === 'laugh') {        // 闭眼 ‿（睡觉）/ 笑眯眯 ^ ^（开心时还是睁着亮晶晶的大眼睛，和参考图一样）
        add(g, tor(HR * 0.12, HR * 0.035, mDark, [0, ex === 'sleep' ? HR * 0.03 : -HR * 0.04, 0.03], [0, 0, ex === 'sleep' ? Math.PI : 0], Math.PI));
      } else {
        var big = ex === 'sad' ? 0.18 : 0.2;
        var iris = eyeC === '#2B2224' ? '#2F4C8F' : eyeC;
        if (eyeC === '#2B2224' && sp.tier !== 'myth') {          // 黑亮圆眼（参考「不懒小熊」）
          add(g, ball(HR * big * 0.92, gloss('#141016'), [0, 0, 0], [1, 1.1, 0.55]));
          add(g, ball(HR * 0.065, glow('#FFFFFF', 1.3), [HR * 0.05 * k, HR * 0.06, HR * 0.1], [1, 1.1, 0.6]));
          add(g, ball(HR * 0.032, glow('#FFFFFF', 1.3), [-HR * 0.05 * k, -HR * 0.06, HR * 0.095]));
          iris = null;
        }
        if (iris) {
        add(g, ball(HR * big * 1.12, gloss('#FFFFFF'), [0, 0, -HR * 0.01], [1, 1.08, 0.45]));
        add(g, ball(HR * big, gloss(shade(iris, 0.75)), [0, -HR * 0.01, HR * 0.02], [1, 1.08, 0.48]));
        add(g, ball(HR * big * 0.68, gloss(iris), [0, -HR * 0.035, HR * 0.045], [1, 1, 0.42]));
        add(g, ball(HR * big * 0.46, gloss('#0E0C12'), [0, -HR * 0.005, HR * 0.06], [1, 1.08, 0.42]));
        add(g, ball(HR * 0.06, glow('#FFFFFF', 1.3), [HR * 0.055 * k, HR * 0.06, HR * 0.1], [1, 1.1, 0.6]));
        add(g, ball(HR * 0.03, glow('#FFFFFF', 1.3), [-HR * 0.06 * k, -HR * 0.07, HR * 0.095]));
        }
      }
      // 眉毛：软软一小条（难过时八字往下）
      var brC = mix(accC, '#FF8FB1', 0.45);
      if (lum(brC) > 0.85 || lum(brC) < 0.2) { brC = shade(look.skin || sp.body || '#F7A', 0.7); }
      add(g, ball(HR * 0.1, clay(brC), [HR * 0.02 * k, HR * 0.3, HR * 0.02], [1.6, 0.55, 0.5], [0, 0, (ex === 'sad' ? 0.45 : -0.18) * k]));
      add(f, g);
      rig.eyes.push(g);
    });
    // 腮红
    [-1, 1].forEach(function (k) { add(f, faceOut(ball(HR * 0.13, clay('#FF9EB5', { op: 0.85 }), onBall([0, 0, 0], HR * 0.97, 0.56 * k, -0.24), [1.25, 0.8, 0.25]), 0.56 * k, -0.24)); });
    if (BIRD[sp.extra]) {          // 鸟嘴
      var bc = sp.extra === 'beak_pen' ? '#FFB03B' : (sp.accent && lum(sp.accent) < 0.9 ? sp.accent : '#FFA53B');
      add(f, cone(HR * 0.16, HR * 0.3, clay(bc), onBall([0, 0, 0], HR * 1.02, 0, -0.2), [Math.PI / 2, 0, 0], [1.3, 1, 0.7]));
      return;
    }
    if (sp.extra === 'snout') {    // 猪鼻子
      var sn = faceOut(grp(onBall([0, 0, 0], HR * 0.95, 0, -0.32)), 0, -0.32);
      add(sn, cyl(HR * 0.2, HR * 0.22, HR * 0.14, clay(accC), [0, 0, HR * 0.03], [Math.PI / 2, 0, 0], [1.2, 1, 0.8]));
      [-1, 1].forEach(function (k) { add(sn, ball(HR * 0.04, mDark, [HR * 0.08 * k, 0, HR * 0.1], [1, 1.4, 0.5])); });
      add(f, sn);
    } else {                       // 鼻头（三角圆润）
      add(f, ball(HR * (sp.extra === 'nose' ? 0.16 : 0.075), gloss(sp.extra === 'nose' ? '#3A3440' : '#3A2A2C'), onBall([0, 0, 0], HR * 1.0, 0, -0.27), [1.35, 0.9, 0.8]));
    }
    // 嘴巴：ω / 张嘴笑 / 难过
    var mp = onBall([0, 0, 0], HR * 0.985, 0, -0.42);
    var m = faceOut(grp(mp), 0, -0.42);
    rig.mouth = m;
    var open = grp([0, -HR * 0.02, 0]);
    add(open, ball(HR * 0.13, clay('#D94A64', { cc: 0.5 }), [0, -HR * 0.02, 0], [1.25, 0.8, 0.4]));
    add(open, ball(HR * 0.075, clay('#FF8FA3'), [0, -HR * 0.07, HR * 0.03], [1.3, 0.6, 0.4]));
    [-1, 1].forEach(function (k) { add(open, cone(HR * 0.025, HR * 0.06, clay('#FFFFFF', { cc: 0.6 }), [HR * 0.08 * k, HR * 0.035, HR * 0.035], [Math.PI, 0, 0])); });
    rig.mouthOpen = open;
    if (ex === 'happy') {
      add(m, open);
    } else if (ex === 'sad') {
      add(m, tor(HR * 0.07, HR * 0.022, mDark, [0, -HR * 0.06, 0], [0, 0, 0], Math.PI));
      add(f, ball(HR * 0.05, clay('#8FD3FF', { op: 0.9, r: 0.1 }), onBall([0, 0, 0], HR * 0.98, 0.42, -0.2), [0.8, 1.2, 0.5]));
    } else {
      var closed = grp(); rig.mouthClosed = closed;
      [-1, 1].forEach(function (k) { add(closed, tor(HR * 0.055, HR * 0.02, mDark, [HR * 0.055 * k, 0, 0], [0, 0, Math.PI], Math.PI)); });
      add(m, closed);
      open.visible = false; add(m, open);
    }
    add(f, m);
  }

  // —— 耳朵 ——
  function ears(rig, sp, HR, mBody, mInner, mAcc, bodyC, accC) {
    var h = rig.head, E = sp.ears || 'round';
    rig.earG = grp(); add(h, rig.earG);
    var g = rig.earG;
    function pair(fn) { [-1, 1].forEach(function (k) { var e = fn(k); if (e) { add(g, e); } }); }
    function catEar(k, w, len, out, tilt, inner) {
      var e = grp([HR * out * k, HR * 0.72, -HR * 0.05], [0.12, 0, -tilt * k]);
      add(e, cone(HR * w, HR * len, mBody, [0, HR * len * 0.42, 0], null, [1, 1, 0.55]));
      if (inner !== false) { add(e, cone(HR * w * 0.62, HR * len * 0.72, mInner, [0, HR * len * 0.36, HR * w * 0.24], null, [1, 1, 0.35])); }
      return e;
    }
    if (E === 'cat') { pair(function (k) { return catEar(k, 0.3, 0.52, 0.62, 0.42); }); }
    else if (E === 'pointy') { pair(function (k) { return catEar(k, 0.24, 0.55, 0.58, 0.32); }); }
    else if (E === 'bigpointy') { pair(function (k) { return catEar(k, 0.34, 0.78, 0.6, 0.36); }); }
    else if (E === 'round' || E === 'pixiu') {
      pair(function (k) { var e = grp([HR * 0.7 * k, HR * 0.68, -HR * 0.08]); add(e, ball(HR * 0.27, rig.look.sp.code === 'panda' ? clay('#2F2F3A') : mBody, [0, 0, 0], [1, 1, 0.62])); add(e, ball(HR * 0.15, mInner, [0, -HR * 0.01, HR * 0.1], [1, 1, 0.4])); return e; });
      if (E === 'pixiu') { add(g, cone(HR * 0.11, HR * 0.42, metal('#F5C24B'), [0, HR * 1.08, 0.05], [0.25, 0, 0])); }
    }
    else if (E === 'bunny') {
      pair(function (k) { var e = grp([HR * 0.3 * k, HR * 0.82, -HR * 0.05], [-0.1, 0, -0.18 * k]); add(e, ball(HR * 0.2, mBody, [0, HR * 0.5, 0], [0.85, 2.5, 0.6])); add(e, ball(HR * 0.12, mInner, [0, HR * 0.5, HR * 0.07], [0.8, 2.2, 0.35])); return e; });
    }
    else if (E === 'pig') { pair(function (k) { var e = catEar(k, 0.25, 0.36, 0.6, 0.6); e.rotation.x = 0.7; return e; }); }
    else if (E === 'tuft') { pair(function (k) { return catEar(k, 0.13, 0.36, 0.5, 0.35, false); }); }
    else if (E === 'koala') { pair(function (k) { var e = grp([HR * 0.86 * k, HR * 0.5, -HR * 0.05]); add(e, ball(HR * 0.36, mBody, [0, 0, 0], [1, 1, 0.55])); add(e, ball(HR * 0.24, clay('#FFFFFF'), [0, 0, HR * 0.1], [1, 1, 0.4])); return e; }); }
    else if (E === 'alpaca') { pair(function (k) { var e = grp([HR * 0.45 * k, HR * 0.78, -HR * 0.1], [0, 0, -0.25 * k]); add(e, ball(HR * 0.13, mBody, [0, HR * 0.24, 0], [0.9, 2.1, 0.7])); return e; }); }
    else if (E === 'unicorn') {
      pair(function (k) { return catEar(k, 0.18, 0.42, 0.52, 0.3); });
      var horn = tube([[0, HR * 0.8, HR * 0.25], [0, HR * 1.12, HR * 0.38], [0, HR * 1.4, HR * 0.46]], HR * 0.05, metal('#F7D774'));
      add(g, cone(HR * 0.11, HR * 0.62, metal('#F7D774'), [0, HR * 1.12, HR * 0.33], [0.42, 0, 0]));
      void horn;
    }
    else if (E === 'qilin' || E === 'dragon') {
      pair(function (k) { return catEar(k, 0.17, 0.34, 0.66, 0.9); });
      var hc = E === 'qilin' ? '#FFD08A' : '#FFB0B8';
      pair(function (k) {
        var a = grp([HR * 0.3 * k, HR * 0.78, -HR * 0.1], [-0.25, 0, -0.2 * k]);
        var jm = jelly(hc);
        add(a, tube([[0, 0, 0], [0.03 * k, HR * 0.3, -0.03], [0.1 * k, HR * 0.55, -0.1]], HR * 0.07, jm));
        add(a, ball(HR * 0.075, jm, [0.1 * k, HR * 0.56, -0.1]));
        add(a, tube([[0.02 * k, HR * 0.22, -0.01], [0.15 * k, HR * 0.32, 0.0]], HR * 0.05, jm)); add(a, ball(HR * 0.055, jm, [0.15 * k, HR * 0.32, 0]));
        return a;
      });
    }
    else if (E === 'crest') {
      for (var i = -1; i <= 1; i++) { add(g, ball(HR * 0.12, mAcc, [HR * 0.12 * i, HR * (0.98 - Math.abs(i) * 0.08), -HR * 0.05 * Math.abs(i)], [0.7, 1.9, 0.7], [-0.2 - 0.1 * Math.abs(i), 0, -0.35 * i])); }
    }
  }

  // —— 花纹 / 特征 ——
  function extras(rig, sp, HR, mBody, mBelly, mAcc, mDark, bodyC, bellyC, accC) {
    var h = rig.head, t = rig.torso, X = sp.extra || '', B = rig.B;
    function headDecal(yaw, pitch, r, m, s, roll) { add(h, faceOut(ball(r, m, onBall([0, 0, 0], HR * 0.985, yaw, pitch), s || [1, 1, 0.22], [0, 0, roll || 0]), yaw, pitch)); }
    function bodyDecal(yaw, pitch, r, m, s) { add(t, faceOut(ball(r, m, onBall(B.c, B.r * 0.97, yaw, pitch), s || [1, 1, 0.22]), yaw, pitch)); }
    if (X === 'stripe' || X === 'tigerstripe') {
      var sc = X === 'tigerstripe' ? accC : (lum(accC) < lum(bodyC) - 0.08 ? accC : shade(bodyC, 0.72));
      var ms = clay(sc);
      [-0.22, 0, 0.22].forEach(function (y) { headDecal(y, 0.72, HR * 0.07, ms, [0.9, 2.8, 0.25]); });
      [-1, 1].forEach(function (k) { headDecal(0.95 * k, 0.12, HR * 0.06, ms, [2.6, 0.8, 0.25]); headDecal(1.05 * k, -0.08, HR * 0.05, ms, [2.4, 0.7, 0.25]); });
      [2.4, 2.9, 3.4, 3.9].forEach(function (yaw) { bodyDecal(yaw, 0.25, B.r * 0.12, ms, [0.6, 2.2, 0.25]); });
    }
    if (X === 'fluff' || X === 'mane') {
      for (var i = 0; i < 5; i++) { add(h, ball(HR * 0.16, mBody, [HR * (-0.24 + i * 0.12), HR * 0.86, HR * 0.12], [1, 0.8, 0.8])); }
      add(t, ball(B.r * 0.45, mBelly, [0, 0.86, B.r * 0.5], [1.2, 0.7, 0.6]));
    }
    if (X === 'mane') {
      var cs = ['#FF9EC7', '#FFD166', '#8FD3FF', '#C9A8FF'];
      for (var j = 0; j < 6; j++) { add(h, ball(HR * 0.17, clay(cs[j % 4]), onBall([0, 0, 0], HR * 0.9, Math.PI + (j - 2.5) * 0.18, 0.55 - j * 0.12), [0.8, 1.2, 0.8])); }
    }
    if (X === 'mane2') {          // 狮子鬃毛：一圈
      var mm = clay(accC);
      for (var k = 0; k < 14; k++) { var a = k / 14 * Math.PI * 2; add(h, ball(HR * 0.26, mm, [Math.cos(a) * HR * 0.98, Math.sin(a) * HR * 0.92, -HR * 0.18], [1, 1, 0.7])); }
    }
    if (X === 'redmask') {         // 小熊猫 / 浣熊：白色眉斑 + 腮
      var mw = clay(sp.code === 'raccoon' ? '#FFFFFF' : '#FFFFFF');
      [-1, 1].forEach(function (k) { headDecal(0.36 * k, 0.32, HR * 0.09, mw, [1.4, 0.8, 0.25]); headDecal(0.62 * k, -0.18, HR * 0.17, mw, [1.1, 1.2, 0.25]); });
      if (sp.code === 'raccoon') { [-1, 1].forEach(function (k) { headDecal(0.34 * k, -0.02, HR * 0.2, clay(accC), [1.3, 0.85, 0.25], 0.3 * k); }); }
    }
    if (X === 'cheek') { [-1, 1].forEach(function (k) { add(h, ball(HR * 0.3, mBelly, onBall([0, 0, 0], HR * 0.82, 0.7 * k, -0.36), [1, 0.85, 0.85])); }); }
    if (X === 'whisker' || X === 'whisker_long') {
      var mw2 = clay(X === 'whisker_long' ? accC : '#5A4A4A');
      [-1, 1].forEach(function (k) { [0.06, -0.04].forEach(function (dy, n) {
        var p0 = onBall([0, 0, 0], HR * 0.98, 0.5 * k, -0.3 + dy);
        var L = X === 'whisker_long' ? 0.45 : 0.3;
        add(h, tube([p0, [p0[0] + HR * L * 0.5 * k, p0[1] + dy * 0.6 + (X === 'whisker_long' ? -0.05 : 0), p0[2] - 0.02], [p0[0] + HR * L * k, p0[1] + dy * 1.4 + (X === 'whisker_long' ? -0.18 : 0), p0[2] - 0.08]], HR * 0.012, mw2));
        void n;
      }); });
    }
    if (X === 'scale') { for (var s2 = 0; s2 < 5; s2++) { add(t, cone(B.r * 0.1, B.r * 0.22, clay(accC), [0, 0.95 - s2 * 0.12, -B.r * 0.92], [-1.0, 0, 0])); } }
    if (X === 'shell') {
      var sh = grp([0, 0.62, -0.18]);
      add(sh, ball(B.r * 1.0, clay(accC), [0, 0, 0], [1.02, 0.95, 0.7]));
      for (var q = 0; q < 6; q++) { var yy = q / 6 * Math.PI * 2; add(sh, faceOut(ball(B.r * 0.2, clay(shade(accC, 1.25)), onBall([0, 0, -0.05], B.r * 0.62, Math.PI + Math.cos(yy) * 0.6, Math.sin(yy) * 0.55), [1, 1, 0.25]), Math.PI + Math.cos(yy) * 0.6, Math.sin(yy) * 0.55)); }
      add(t, sh);
    }
    if (X === 'spikes') {
      var mk = clay(accC);
      for (var y2 = 0; y2 < 4; y2++) { for (var x2 = -3; x2 <= 3; x2++) {
        var yaw2 = Math.PI + x2 * 0.32, pit = -0.1 + y2 * 0.32;
        var sp2 = grp(onBall([0, 0, 0], HR * 0.9, yaw2, pit)); faceOut(sp2, yaw2, pit);
        add(sp2, cone(HR * 0.09, HR * 0.3, mk, [0, 0, HR * 0.1], [Math.PI / 2, 0, 0]));
        add(h, sp2);
      } }
      for (var z2 = 0; z2 < 9; z2++) { var yw = Math.PI + (z2 % 3 - 1) * 0.5, pt = -0.2 + Math.floor(z2 / 3) * 0.35; var s3 = grp(onBall(B.c, B.r * 0.9, yw, pt)); faceOut(s3, yw, pt); add(s3, cone(B.r * 0.1, B.r * 0.32, mk, [0, 0, B.r * 0.12], [Math.PI / 2, 0, 0])); add(t, s3); }
    }
    if (X === 'spots') { var mw3 = clay(sp.code === 'succulent' ? shade(accC, 1.3) : '#FFFFFF'); [[2.6, 0.3], [3.1, 0.5], [3.6, 0.25], [2.9, -0.05], [3.4, 0.0], [0.9, 0.3], [-0.9, 0.3]].forEach(function (a) { bodyDecal(a[0], a[1], B.r * 0.09, mw3); }); }
    if (X === 'glowbook') { var bk = rbox(0.34, 0.24, 0.07, 0.02, glow('#9AA8FF', 0.6), [0.62, 1.05, 0.25], [0.3, -0.5, 0.2]); add(rig.root, bk); rig.floaty = bk; }
    if (sp.code === 'border_collie' || sp.code === 'husky') { headDecal(0, 0.55, HR * 0.12, clay('#FFFFFF'), [0.7, 2.4, 0.22]); }
    if (sp.code === 'corgi' || sp.code === 'shiba' || sp.code === 'fox' || sp.code === 'golden') { add(t, ball(B.r * 0.4, mBelly, [0, 0.9, B.r * 0.48], [1.1, 0.75, 0.55])); }
    if (sp.code === 'unicorn' || sp.code === 'alpaca') { void 0; }
  }

  // —— 尾巴 ——
  function tail(rig, sp, mBody, mBelly, mAcc, bodyC, bellyC, accC) {
    var T0 = sp.tail || 'none', g = grp([0, 0.42, -0.4]);
    rig.tail = g;
    if (T0 === 'none') { return; }
    add(rig.body, g);
    if (T0 === 'cat') { add(g, tube([[0, 0, 0], [0.12, 0.08, -0.25], [0.22, 0.38, -0.32], [0.18, 0.62, -0.22]], 0.075, mBody)); add(g, ball(0.08, mBody, [0.18, 0.62, -0.22])); }
    else if (T0 === 'puff' || T0 === 'fluffy') { add(g, ball(T0 === 'fluffy' ? 0.34 : 0.24, mBody, [0, T0 === 'fluffy' ? 0.42 : 0.18, -0.16], T0 === 'fluffy' ? [0.8, 1.35, 0.8] : [1, 1, 1])); if (T0 === 'fluffy') { add(g, ball(0.22, mBody, [0, 0.82, -0.04])); } }
    else if (T0 === 'stub' || T0 === 'puffball') { add(g, ball(T0 === 'puffball' ? 0.14 : 0.11, T0 === 'puffball' ? clay('#FFFFFF') : mBody, [0, 0.05, -0.04])); }
    else if (T0 === 'curl') { add(g, tor(0.13, 0.065, mBody, [0, 0.3, -0.06], [0, Math.PI / 2, 0], Math.PI * 1.6)); }
    else if (T0 === 'ringed' || T0 === 'tiger') {
      for (var i = 0; i < 6; i++) { var t = i / 5; add(g, ball(0.13 - t * 0.02, (i % 2) ? clay(T0 === 'tiger' ? accC : shade(bodyC, 0.62)) : mBody, [0.06 * Math.sin(t * 3), 0.05 + t * 0.55, -0.12 - Math.sin(t * 2.6) * 0.2], [1, 0.9, 1])); }
    }
    else if (T0 === 'fox' || T0 === 'ninetail') {
      var n = T0 === 'ninetail' ? 9 : 1;
      for (var j = 0; j < n; j++) {
        var a = n === 1 ? 0 : (j - (n - 1) / 2) * 0.32;
        var f = grp([0, 0, 0], [0, 0, a]);
        add(f, ball(0.2, mBody, [0, 0.3, -0.22], [0.8, 1.5, 0.8], [-0.5, 0, 0]));
        add(f, ball(0.13, clay('#FFFFFF'), [0, 0.58, -0.38], [0.8, 1.1, 0.8]));
        add(g, f);
      }
    }
    else if (T0 === 'flipper') { add(g, ball(0.18, mBody, [0, 0.0, -0.12], [1.6, 0.35, 1])); }
    else if (T0 === 'rainbow') { ['#FF9EC7', '#FFD166', '#8FD3FF', '#C9A8FF'].forEach(function (c, i) { add(g, tube([[0.02 * i, 0, 0], [0.06 + 0.02 * i, 0.2, -0.25], [0.04 * i, 0.5, -0.22]], 0.05, clay(c))); }); }
    else if (T0 === 'flame' || T0 === 'phoenix') {
      var cs = T0 === 'phoenix' ? [accC, '#FFD36B', '#FF6B6B'] : [accC, '#FFB23B', '#FF6B5E'];
      cs.forEach(function (c, i) { add(g, cone(0.11 - i * 0.02, 0.5 - i * 0.08, glow(c, 0.25), [(i - 1) * 0.12, 0.25, -0.18], [-0.7, 0, (i - 1) * 0.4])); });
    }
    else if (T0 === 'dragon') {
      add(g, tube([[0, 0, 0], [0, 0.05, -0.3], [0.15, 0.18, -0.5], [0.3, 0.35, -0.5]], 0.09, mBody));
      for (var k = 0; k < 3; k++) { add(g, cone(0.05, 0.12, clay(accC), [0.1 * k, 0.12 + 0.08 * k, -0.35 - 0.06 * k], [-0.3, 0, 0])); }
    }
  }

  // ═══════════════ 装扮（按部位）═══════════════
  function wear(rig, look) {
    var W = look.wear || {}, HR = rig.HR;
    var big = W.head && /hat_(beanie|helmet|straw|chef|grad)/.test(W.head.s);
    if (big && rig.earG) { rig.earG.scale.set(0.82, 0.82, 0.82); rig.earG.position.y -= HR * 0.06; }
    if (W.torso) { torsoWear(rig, W.torso.s, W.torso.c); }
    if (W.back) { backWear(rig, W.back.s, W.back.c); }
    if (W.bag) { backWear(rig, W.bag.s, W.bag.c); }
    if (W.wings) { wings(rig, W.wings.c || '#FFFFFF', W.wings.gold); }
    if (W.neck) { neckWear(rig, W.neck.s, W.neck.c); }
    if (W.chest) { chestWear(rig, W.chest.s, W.chest.c); }
    if (W.face) { faceWear(rig, W.face.s, W.face.c); }
    if (W.head) { hat(rig, W.head.s, W.head.c); }
    if (W.halo) { var h = tor(HR * 0.42, HR * 0.045, glow(W.halo.c || '#FFE27A', 1.1), [0, HR * 1.2, -0.05], [Math.PI / 2 - 0.15, 0, 0]); add(rig.head, h); rig.halo = h; }
    if (W.evo) { evoProp(rig, W.evo.s); }
  }

  function hat(rig, s, c) {
    var HR = rig.HR, h = grp([0, HR * 0.84, 0.0], [-0.1, 0, 0]);
    var m = clay(c || '#FF8FB1');
    if (s === 'hat_bow') {
      var b = grp([HR * 0.42, HR * 0.12, 0.05], [0, 0, -0.35]);
      [-1, 1].forEach(function (k) { add(b, cone(HR * 0.15, HR * 0.3, m, [HR * 0.15 * k, 0, 0], [0, 0, Math.PI / 2 * k], [1, 1, 0.55])); });
      add(b, ball(HR * 0.07, m, [0, 0, 0.02]));
      add(h, b);
    } else if (s === 'hat_grad') {
      add(h, cyl(HR * 0.4, HR * 0.44, HR * 0.24, clay(c || '#3D4A66'), [0, HR * 0.06, 0]));
      add(h, mesh(new T.BoxGeometry(HR * 1.05, HR * 0.05, HR * 1.05), clay(c || '#3D4A66'), [0, HR * 0.2, 0], null, [0, Math.PI / 4, 0]));
      add(h, tube([[0, HR * 0.23, 0], [HR * 0.38, HR * 0.22, HR * 0.1], [HR * 0.42, -HR * 0.05, HR * 0.14]], HR * 0.018, clay('#FFD24D')));
      add(h, ball(HR * 0.06, clay('#FFD24D'), [HR * 0.42, -HR * 0.08, HR * 0.14], [0.8, 1.4, 0.8]));
    } else if (s === 'hat_chef') {
      add(h, cyl(HR * 0.38, HR * 0.38, HR * 0.24, clay('#FFFFFF'), [0, HR * 0.08, 0]));
      [[0, 0.42, 0], [-0.22, 0.36, 0.05], [0.22, 0.36, 0.05], [0, 0.36, -0.2], [0, 0.34, 0.2]].forEach(function (p) { add(h, ball(HR * 0.24, clay('#FFFFFF'), [HR * p[0], HR * p[1], HR * p[2]])); });
    } else if (s === 'hat_crown' || s === 'hat_gold_crown') {
      var gc = s === 'hat_gold_crown' ? '#FFC93C' : (c || '#FFD24D'), mm = metal(gc), R = HR * (s === 'hat_gold_crown' ? 0.44 : 0.38);
      add(h, cyl(R, R * 1.08, HR * 0.17, mm, [0, HR * 0.02, 0], null, null, 32));
      for (var i = 0; i < 5; i++) { var a = i / 5 * Math.PI * 2; add(h, cone(HR * 0.1, HR * 0.24, mm, [Math.sin(a) * R, HR * 0.21, Math.cos(a) * R])); add(h, ball(HR * 0.05, mm, [Math.sin(a) * R, HR * 0.34, Math.cos(a) * R])); }
      ['#FF6B8A', '#5DB7E8', '#7BD389'].forEach(function (gcol, j) { add(h, ball(HR * 0.06, gloss(gcol), [Math.sin((j - 1) * 0.6) * R * 1.06, HR * 0.02, Math.cos((j - 1) * 0.6) * R * 1.06])); });
    } else if (s === 'hat_straw') {
      add(h, cyl(HR * 0.82, HR * 0.86, HR * 0.04, clay(c || '#F4D58D'), [0, 0, 0]));
      add(h, ball(HR * 0.42, clay(c || '#F4D58D'), [0, HR * 0.08, 0], [1, 0.7, 1]));
      add(h, cyl(HR * 0.43, HR * 0.43, HR * 0.08, clay('#FF8FB1'), [0, HR * 0.08, 0]));
    } else if (s === 'hat_helmet') {
      add(h, ball(HR * 0.72, clay(c || '#7FB8FF', { cc: 0.8, r: 0.3 }), [0, -HR * 0.12, -HR * 0.02], [1.06, 0.78, 1.04]));
      add(h, tor(HR * 0.73, HR * 0.05, clay('#FFFFFF'), [0, -HR * 0.16, 0], [Math.PI / 2, 0, 0], null, [1.05, 1.02, 1]));
      add(h, mesh(new T.BoxGeometry(HR * 0.12, HR * 0.5, HR * 0.05), clay('#FFFFFF'), [0, HR * 0.1, HR * 0.5], null, [-0.6, 0, 0]));
    } else if (s === 'hat_bunny') {
      add(h, tor(HR * 0.62, HR * 0.04, clay('#FF8FB1'), [0, -HR * 0.12, 0], [0.05, 0, 0], Math.PI, [1, 1.05, 1]));
      [-1, 1].forEach(function (k) { var e = grp([HR * 0.26 * k, HR * 0.18, 0], [0, 0, -0.2 * k]); add(e, ball(HR * 0.15, clay(c || '#FFFFFF'), [0, HR * 0.38, 0], [0.8, 2.4, 0.55])); add(e, ball(HR * 0.09, clay('#FFC2D4'), [0, HR * 0.38, HR * 0.05], [0.75, 2.1, 0.35])); add(h, e); });
    } else if (s === 'hat_beanie') {
      add(h, ball(HR * 0.7, clay(c || '#FF9F7A', { sheen: 0.9 }), [0, -HR * 0.08, -HR * 0.02], [1.06, 0.72, 1.04]));
      add(h, tor(HR * 0.7, HR * 0.09, clay(shade(c || '#FF9F7A', 0.85), { sheen: 0.9 }), [0, -HR * 0.1, 0], [Math.PI / 2, 0, 0], null, [1.04, 1.02, 1]));
      add(h, ball(HR * 0.18, clay('#FFFFFF', { sheen: 1 }), [0, HR * 0.44, 0]));
    } else if (s === 'hat_flower') {
      var fl = ['#FFB3C6', '#FFD166', '#FFFFFF', '#C9A8FF', '#8FD3FF'];
      for (var k2 = 0; k2 < 9; k2++) { var a2 = k2 / 9 * Math.PI * 2; add(h, ball(HR * 0.1, clay(fl[k2 % 5]), [Math.sin(a2) * HR * 0.5, -HR * 0.04, Math.cos(a2) * HR * 0.48])); add(h, ball(HR * 0.06, clay('#7BD389'), [Math.sin(a2 + 0.35) * HR * 0.52, -HR * 0.08, Math.cos(a2 + 0.35) * HR * 0.5], [1.4, 0.5, 0.8])); }
    } else if (s === 'hat_party') {
      var pt = canvasTex('party' + c, 128, 128, function (x, w) { x.fillStyle = rgbStr(c || '#9B8CFF'); x.fillRect(0, 0, w, w); x.fillStyle = '#FFFFFF'; for (var i = 0; i < 6; i++) { x.fillRect(0, i * 22 + 6, w, 7); } x.fillStyle = '#FFD166'; for (var j = 0; j < 12; j++) { x.beginPath(); x.arc((j * 37) % w, (j * 53) % w, 5, 0, 7); x.fill(); } });
      var pm = new T.MeshPhysicalMaterial({ map: pt, roughness: 0.6, sheen: 0.4, sheenColor: col('#FFFFFF') });
      add(h, cone(HR * 0.3, HR * 0.72, pm, [HR * 0.12, HR * 0.3, 0], [0, 0, -0.25]));
      add(h, ball(HR * 0.1, clay('#FFD166'), [HR * 0.28, HR * 0.64, 0]));
    } else {
      add(h, cyl(HR * 0.35, HR * 0.4, HR * 0.3, m, [0, HR * 0.1, 0]));
    }
    add(rig.head, h);
    rig.hat = h;
  }

  function band(rig, c, from, to, scl, mat) {      // 身体外面套一圈（衣服）：from/to = 从上往下的角度
    var B = rig.B;
    var g = new T.SphereGeometry(B.r * (scl || 1.045), 40, 24, 0, Math.PI * 2, from, to - from);
    var x = new T.Mesh(g, mat || clay(c, { sheen: 0.7 }));
    x.position.set(B.c[0], B.c[1], B.c[2]); x.scale.set(1, B.sy, B.sz); x.castShadow = true;
    add(rig.torso, x);
    return x;
  }
  function sleeves(rig, c) { rig.arms.forEach(function (a) { add(a, ball(0.15, clay(c, { sheen: 0.7 }), [0, -0.02, 0], [1, 0.75, 1])); }); }
  function texBand(rig, key, draw, from, to) {
    var t = canvasTex(key, 512, 256, draw);
    return band(rig, null, from, to, 1.05, new T.MeshPhysicalMaterial({ map: t, roughness: 0.65, sheen: 0.7, sheenRoughness: 0.8, sheenColor: col('#FFFFFF') }));
  }
  function frontX(w) { return w * 0.25; }              // 球的 UV：u = 0.25 是正前方

  function torsoWear(rig, s, c) {
    var B = rig.B;
    if (s === 'cl_tee') { band(rig, c || '#7FD1FF', 0.75, 2.0); sleeves(rig, c || '#7FD1FF'); add(rig.torso, ball(B.r * 0.16, clay('#FFFFFF'), [0, 0.68, B.r * 0.92], [1, 1, 0.3])); }
    else if (s === 'cl_school') {
      band(rig, c || '#4A78D6', 0.72, 2.15); sleeves(rig, c || '#4A78D6');
      add(rig.torso, tor(B.r * 0.42, 0.04, clay('#FFFFFF'), [0, 0.95, 0.05], [Math.PI / 2 - 0.2, 0, 0]));
      add(rig.torso, cone(0.06, 0.24, clay('#E9514F'), [0, 0.8, B.r * 0.96], [Math.PI, 0, 0], [1, 1, 0.4]));
    }
    else if (s === 'cl_space') {
      band(rig, '#F4F7FC', 0.55, 2.45, 1.06); sleeves(rig, '#F4F7FC');
      add(rig.torso, rbox(0.3, 0.2, 0.06, 0.03, clay('#5D7BD6'), [0, 0.68, B.r * 0.98]));
      [['#FF6B6B', -0.07], ['#FFD166', 0], ['#7BD389', 0.07]].forEach(function (a) { add(rig.torso, ball(0.025, gloss(a[0]), [a[1], 0.68, B.r * 1.03])); });
      add(rig.torso, rbox(0.42, 0.42, 0.18, 0.06, clay('#E2E8F2'), [0, 0.72, -B.r * 0.95]));
    }
    else if (s === 'cl_hanfu') {
      var hc = c || '#FF8A8A';
      var robe = new T.Mesh(new T.CylinderGeometry(B.r * 0.86, B.r * 1.2, 0.72, 40, 1, true), clay(hc, { sheen: 0.8 }));
      robe.material.side = T.DoubleSide; robe.position.set(0, 0.42, 0); robe.castShadow = true; add(rig.torso, robe);
      band(rig, hc, 0.7, 1.7, 1.05);
      [-1, 1].forEach(function (k) { add(rig.torso, mesh(new T.BoxGeometry(0.06, 0.42, 0.03), clay('#FFF4E0'), [0.07 * k, 0.86, B.r * 0.95], null, [0.25, 0, 0.55 * k])); });
      add(rig.torso, tor(B.r * 0.98, 0.045, clay('#FFD166'), [0, 0.6, 0], [Math.PI / 2, 0, 0], null, [1, 0.92, 1]));
      rig.arms.forEach(function (a, i) { add(a, cone(0.17, 0.32, clay(hc, { sheen: 0.8 }), [0, -0.12, 0], null, [1, 1, 0.8])); void i; });
    }
    else if (s === 'cl_soccer') {
      var sc = rgbStr(c || '#3CC27A');
      texBand(rig, 'soc' + sc, function (x, w, hh) { x.fillStyle = sc; x.fillRect(0, 0, w, hh); x.fillStyle = 'rgba(255,255,255,.9)'; x.fillRect(frontX(w) - 90, 0, 14, hh); x.fillRect(frontX(w) + 76, 0, 14, hh); x.font = 'bold 120px sans-serif'; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText('10', frontX(w), hh * 0.5); }, 0.75, 2.0);
      sleeves(rig, c || '#3CC27A');
    }
    else if (s === 'cl_rain') {
      band(rig, c || '#FFD84D', 0.6, 2.4, 1.06, clay(c || '#FFD84D', { cc: 0.9, r: 0.25, sheen: 0 })); sleeves(rig, c || '#FFD84D');
      add(rig.head, ball(rig.HR * 0.9, clay(c || '#FFD84D', { cc: 0.9, r: 0.25, sheen: 0 }), [0, -rig.HR * 0.05, -rig.HR * 0.35], [1.1, 1.0, 0.8]));
      [0.92, 0.72, 0.52].forEach(function (y) { add(rig.torso, ball(0.03, gloss('#3D4A66'), [0, y, B.r * 1.0])); });
    }
    else if (s === 'cl_pajama') {
      var pc = rgbStr(c || '#B9A6FF');
      texBand(rig, 'pj' + pc, function (x, w, hh) { x.fillStyle = pc; x.fillRect(0, 0, w, hh); x.fillStyle = '#FFF6B0'; for (var i = 0; i < 26; i++) { starPath(x, (i * 97) % w, (i * 41) % hh, 12, 5, 5); x.fill(); } }, 0.7, 2.3);
      sleeves(rig, c || '#B9A6FF');
    }
    else if (s === 'cl_hoodie') {
      band(rig, c || '#FFA6C9', 0.7, 2.2, 1.06); sleeves(rig, c || '#FFA6C9');
      add(rig.torso, ball(B.r * 0.62, clay(shade(c || '#FFA6C9', 0.92), { sheen: 0.8 }), [0, 0.98, -B.r * 0.55], [1.1, 0.7, 0.8]));
      add(rig.torso, rbox(0.32, 0.13, 0.05, 0.04, clay(shade(c || '#FFA6C9', 0.9)), [0, 0.5, B.r * 0.98]));
      [-1, 1].forEach(function (k) { add(rig.torso, cyl(0.012, 0.012, 0.2, clay('#FFFFFF'), [0.06 * k, 0.82, B.r * 0.98])); });
    }
    else if (s === 'cl_suit') {
      var su = c || '#2F3A55';
      band(rig, su, 0.72, 2.15, 1.05); sleeves(rig, su);
      add(rig.torso, cone(0.16, 0.36, clay('#FFFFFF'), [0, 0.8, B.r * 0.93], [Math.PI, 0, 0], [1, 1, 0.35]));
      bowtie(rig.torso, [0, 0.94, B.r * 1.0], '#E9514F', 0.07);
    }
    else if (s === 'cl_cape30') { backWear(rig, 'cape', c || '#E9514F', true); }
    else { band(rig, c || '#7FD1FF', 0.75, 2.0); }
  }

  function bowtie(parent, p, c, r) {
    var g = grp(p);
    [-1, 1].forEach(function (k) { add(g, cone(r, r * 2, clay(c), [r * 0.95 * k, 0, 0], [0, 0, Math.PI / 2 * k], [1, 1, 0.6])); });
    add(g, ball(r * 0.5, clay(shade(c, 0.85)), [0, 0, r * 0.15]));
    add(parent, g);
    return g;
  }

  function neckWear(rig, s, c) {
    var B = rig.B, y = 0.9, nr = B.r * 0.84;
    if (s === 'ac_scarf' || s === 'scarf') {
      var cc = c || '#FF6B6B';
      add(rig.torso, tor(nr, 0.11, clay(cc, { sheen: 1 }), [0, y, 0.05], [Math.PI / 2 + 0.15, 0, 0], null, [1.05, 1, 1]));
      add(rig.torso, rbox(0.16, 0.36, 0.08, 0.05, clay(cc, { sheen: 1 }), [0.17, y - 0.2, B.r * 0.86], [0.25, 0, 0.25]));
      add(rig.torso, ball(0.04, clay(shade(cc, 0.8)), [0.2, y - 0.39, B.r * 0.88]));
    } else if (s === 'ac_bowtie' || s === 'bowtie') {
      bowtie(rig.torso, [0, y - 0.02, B.r * 0.7], c || '#E9514F', 0.085);
    } else if (s === 'ac_bell' || s === 'ac_star') {
      add(rig.torso, tor(nr, 0.035, clay(s === 'ac_star' ? '#5D7BD6' : '#E9514F'), [0, y, 0.02], [Math.PI / 2 + 0.1, 0, 0], null, [1.05, 1, 1]));
      if (s === 'ac_bell') { var bl = grp([0, y - 0.1, B.r * 0.7]); add(bl, ball(0.08, metal(c || '#FFD24D'), [0, 0, 0])); add(bl, cyl(0.06, 0.06, 0.012, metal(c || '#FFD24D'), [0, 0.01, 0])); add(bl, ball(0.018, clay('#5A4A2A'), [0, -0.04, 0.06])); add(rig.torso, bl); rig.bell = bl; }
      else { add(rig.torso, starMesh(0.11, 0.05, 0.04, metal(c || '#FFC93C'), [0, y - 0.1, B.r * 0.72])); }
    } else {
      add(rig.torso, tor(nr, 0.04, clay(c || '#FF8FB1'), [0, y, 0.02], [Math.PI / 2 + 0.1, 0, 0], null, [1.05, 1, 1]));
    }
  }
  function starMesh(r1, r2, d, m, p, rot) {
    var s = new T.Shape();
    for (var i = 0; i < 10; i++) { var a = Math.PI / 2 + i * Math.PI / 5, r = i % 2 ? r2 : r1; if (i) { s.lineTo(Math.cos(a) * r, Math.sin(a) * r); } else { s.moveTo(Math.cos(a) * r, Math.sin(a) * r); } }
    var g = new T.ExtrudeGeometry(s, { depth: d, bevelEnabled: true, bevelSize: d * 0.4, bevelThickness: d * 0.4, bevelSegments: 3 });
    g.center();
    return mesh(g, m, p, null, rot);
  }
  function chestWear(rig, s, c) {
    var B = rig.B, p = [-0.17, 0.72, B.r * 1.02];
    if (s === 'badge') { add(rig.torso, starMesh(0.11, 0.05, 0.04, metal(c || '#FFC93C'), p, [0.25, 0, 0])); return; }
    var g = grp(p);
    for (var i = 0; i < 5; i++) { var a = i / 5 * Math.PI * 2; add(g, ball(0.045, clay(c || '#FF9EC7'), [Math.cos(a) * 0.05, Math.sin(a) * 0.05, 0], [1, 1, 0.5])); }
    add(g, ball(0.03, clay('#FFD166'), [0, 0, 0.02]));
    add(rig.torso, g);
  }
  function faceWear(rig, s, c) {
    var HR = rig.HR, m = clay(c || '#3D4A66', { r: 0.3 });
    var g = grp([0, -HR * 0.02, HR * 0.9]);
    [-1, 1].forEach(function (k) { add(g, tor(HR * 0.17, HR * 0.025, m, [HR * 0.33 * k, 0, 0], [0, 0.3 * k, 0])); add(g, mesh(new T.CircleGeometry(HR * 0.16, 24), clay('#FFFFFF', { op: 0.18, r: 0.05 }), [HR * 0.33 * k, 0, 0.005], null, [0, 0.3 * k, 0])); });
    add(g, tor(HR * 0.08, HR * 0.02, m, [0, HR * 0.03, 0.01], [0, 0, 0], Math.PI));
    add(rig.head, g);
  }
  function backWear(rig, s, c, gold) {
    var B = rig.B;
    if (s === 'ac_bag' || s === 'bag') {
      add(rig.torso, rbox(0.46, 0.5, 0.2, 0.08, clay(c || '#FF8F6B'), [0, 0.68, -B.r * 0.98]));
      add(rig.torso, rbox(0.3, 0.16, 0.08, 0.04, clay(shade(c || '#FF8F6B', 0.88)), [0, 0.56, -B.r * 1.14]));
      [-1, 1].forEach(function (k) { add(rig.torso, tor(0.26, 0.025, clay(shade(c || '#FF8F6B', 0.8)), [0.2 * k, 0.75, 0], [0, Math.PI / 2, 0], null, [1, 1.1, 1.3])); });
      return;
    }
    // 披风：从肩膀垂下来、下摆张开
    var cc = c || '#E9514F';
    var cape = new T.Mesh(new T.CylinderGeometry(B.r * 0.58, B.r * 1.15, 0.86, 40, 6, true, Math.PI * 0.62, Math.PI * 0.76), clay(cc, { sheen: 1 }));
    cape.material = cape.material.clone(); cape.material.side = T.DoubleSide;
    cape.position.set(0, 0.55, -0.04); cape.castShadow = true;
    add(rig.torso, cape);
    rig.cape = cape;
    add(rig.torso, tor(B.r * 0.6, 0.035, gold ? metal('#FFD24D') : clay(shade(cc, 0.8)), [0, 0.98, 0], [Math.PI / 2 + 0.1, 0, 0], null, [1.05, 1, 1]));
    add(rig.torso, ball(0.05, metal('#FFD24D'), [0, 0.96, B.r * 0.6]));
  }
  function wings(rig, c, gold) {
    var B = rig.B, m = gold ? clay('#FFE7A3', { sheen: 1, em: '#FFD24D', ei: 0.18 }) : clay(c, { sheen: 1 });
    rig.wings = [];
    [-1, 1].forEach(function (k) {
      var w = grp([0.22 * k, 0.9, -B.r * 0.6], [0, -0.55 * k, 0]);
      for (var i = 0; i < 4; i++) { add(w, ball(0.22 - i * 0.025, m, [k * (0.16 + i * 0.17), 0.22 - i * 0.1, -0.02], [1.5, 0.6, 0.24], [0, 0, (0.45 - i * 0.22) * k])); }
      add(rig.torso, w);
      rig.wings.push(w);
    });
  }
  function evoProp(rig, s) {
    var B = rig.B, hand = rig.arms[1];
    if (s === 'scholar') { add(hand, rbox(0.26, 0.2, 0.06, 0.02, clay('#5D7BD6'), [0.02, -0.22, 0.12], [0.2, -0.4, 0.1])); }
    else if (s === 'active') { add(rig.head, tor(rig.HR * 0.98, rig.HR * 0.07, clay('#FF6B6B', { sheen: 0.9 }), [0, rig.HR * 0.42, 0], [Math.PI / 2 - 0.2, 0, 0], null, [1.04, 1, 0.98])); }
    else if (s === 'singer') { var mic = grp([0.02, -0.2, 0.12], [0.4, 0, 0.2]); add(mic, cyl(0.025, 0.02, 0.22, clay('#3D4A66'), [0, -0.05, 0])); add(mic, ball(0.06, metal('#C9D3E3'), [0, 0.08, 0])); add(hand, mic); }
    void B;
  }

  // ═══════════════ 特效 ═══════════════
  var FX = { fx_stars: ['star', '#FFD24D'], fx_bubbles: ['bubble', 'rgba(159,219,255,.55)'], fx_sakura: ['petal', '#FFB3C6'], fx_hearts: ['heart', '#FF7FA6'], fx_halo: null,
    cloud: ['glow', 'rgb(255,255,255)'], fire: ['glow', 'rgb(255,140,60)'], swirl: ['glow', 'rgb(93,183,232)'], wind: ['glow', 'rgb(220,240,255)'],
    water: ['bubble', 'rgba(127,211,232,.6)'], glow: ['star', '#FFF1A8'], coin: ['coin', '#F5B82E'], sparkle: ['star', '#FFE27A'] };
  function fx(rig, look) {
    var W = look.wear || {}, list = [];
    if (W.fx && FX[W.fx.s]) { list.push(W.fx.s); }
    if (W.fx && W.fx.s === 'fx_halo' && !W.halo) { var h = tor(rig.HR * 0.42, rig.HR * 0.045, glow('#FFE27A', 1.1), [0, rig.HR * 1.2, -0.05], [Math.PI / 2 - 0.15, 0, 0]); add(rig.head, h); rig.halo = h; }
    if (look.sp && look.sp.fx && FX[look.sp.fx]) { list.push(look.sp.fx); }
    rig.parts = [];
    list.forEach(function (k, n) {
      var d = FX[k];
      for (var i = 0; i < (n ? 6 : 9); i++) {
        var s = sprite(d[0], d[1], d[0] === 'glow' ? 0.32 : 0.16);
        s.userData = { k: k, a: Math.random() * Math.PI * 2, r: 0.75 + Math.random() * 0.35, y: 0.2 + Math.random() * 1.6, sp: 0.4 + Math.random() * 0.6, ph: Math.random() * 10 };
        rig.root.add(s); rig.parts.push(s);
      }
    });
    if (W.aura) {
      var a = sprite('glow', rgbStr(W.aura.c || '#FFE27A'), 2.6); a.position.set(0, 1.0, -0.6); a.material.opacity = 0.55; rig.root.add(a); rig.aura = a;
    }
  }

  // ═══════════════ 玩具 ═══════════════
  function toy(code) {
    var g = new T.Group(), M = function (c, o) { return clay(c, o); };
    var t = String(code || '').replace(/^ct_/, '');
    if (t === 'yarn') { add(g, ball(0.18, M('#FF8FB1', { sheen: 1 }), [0, 0.18, 0])); for (var i = 0; i < 4; i++) { add(g, tor(0.18, 0.012, M('#FF6B9A'), [0, 0.18, 0], [i * 0.8, i * 0.5, 0])); } add(g, tube([[0.1, 0.05, 0.12], [0.3, 0.01, 0.2], [0.45, 0.01, 0.1]], 0.012, M('#FF6B9A'))); }
    else if (t === 'ball' || t === 'jump') { var bt = canvasTex('ball' + t, 256, 128, function (x, w, h) { var cs = t === 'jump' ? ['#FF5A5F', '#FF8A8A'] : ['#FFFFFF', '#3D4A66']; for (var i = 0; i < 8; i++) { x.fillStyle = cs[i % 2]; x.fillRect(i * w / 8, 0, w / 8, h); } }); add(g, mesh(sph(t === 'jump' ? 0.24 : 0.17), new T.MeshPhysicalMaterial({ map: bt, roughness: 0.35, clearcoat: 0.6 }), [0, t === 'jump' ? 0.24 : 0.17, 0])); }
    else if (t === 'frisbee') { add(g, cyl(0.24, 0.2, 0.05, M('#5DB7E8', { cc: 0.6 }), [0, 0.03, 0])); add(g, tor(0.21, 0.02, M('#FFFFFF'), [0, 0.06, 0], [Math.PI / 2, 0, 0])); }
    else if (t === 'bone') { add(g, cyl(0.045, 0.045, 0.36, M('#FFF4E0'), [0, 0.06, 0], [0, 0, Math.PI / 2])); [-1, 1].forEach(function (k) { add(g, ball(0.06, M('#FFF4E0'), [0.19 * k, 0.06, 0.04])); add(g, ball(0.06, M('#FFF4E0'), [0.19 * k, 0.06, -0.04])); }); }
    else if (t === 'wand') { add(g, cyl(0.015, 0.015, 0.6, M('#C98A5A'), [0, 0.3, 0], [0, 0, 0.5])); add(g, starMesh(0.08, 0.035, 0.03, M('#FFD24D'), [-0.15, 0.56, 0])); for (var f = 0; f < 3; f++) { add(g, ball(0.03, M(['#FF8FB1', '#8FD3FF', '#C9A8FF'][f]), [-0.15 + f * 0.03, 0.5 - f * 0.04, 0.02], [0.6, 1.8, 0.6])); } }
    else if (t === 'drum') { add(g, cyl(0.2, 0.2, 0.22, M('#FF6B6B'), [0, 0.11, 0])); add(g, cyl(0.205, 0.205, 0.02, M('#FFFFFF'), [0, 0.23, 0])); add(g, tor(0.2, 0.015, M('#FFD24D'), [0, 0.01, 0], [Math.PI / 2, 0, 0])); [-1, 1].forEach(function (k) { add(g, cyl(0.012, 0.012, 0.3, M('#C98A5A'), [0.1 * k, 0.32, 0.05], [0.3, 0, 0.6 * k])); }); }
    else if (t === 'kite') { var kg = grp([0, 1.2, -0.2]); var sh = new T.Shape(); sh.moveTo(0, 0.25); sh.lineTo(0.18, 0); sh.lineTo(0, -0.32); sh.lineTo(-0.18, 0); sh.closePath(); add(kg, mesh(new T.ShapeGeometry(sh), new T.MeshStandardMaterial({ color: col('#FF8FB1'), side: T.DoubleSide, roughness: 0.6 }))); add(kg, tube([[0, -0.32, 0], [0.05, -0.5, 0], [-0.04, -0.7, 0], [0.03, -0.9, 0]], 0.008, M('#FFD166'))); add(g, kg); add(g, tube([[0, -0.32 + 1.2, -0.2], [0.2, 0.6, -0.1], [0.3, 0.05, 0]], 0.004, M('#FFFFFF'))); g.userData.kite = kg; }
    else if (t === 'bubble') { add(g, rbox(0.24, 0.2, 0.16, 0.04, M('#8FD3FF'), [0, 0.1, 0])); add(g, cyl(0.03, 0.03, 0.1, M('#FFD166'), [0, 0.24, 0])); for (var b = 0; b < 5; b++) { var bs = sprite('bubble', 'rgba(159,219,255,.55)', 0.12 + b * 0.02); bs.position.set(0.05 * b, 0.35 + b * 0.14, 0); add(g, bs); } }
    else if (t === 'blocks') { [['#FF6B6B', 0, 0.08, 0], ['#FFD166', 0.17, 0.08, 0], ['#5DB7E8', 0.08, 0.24, 0], ['#7BD389', 0.09, 0.4, 0]].forEach(function (a) { add(g, rbox(0.15, 0.15, 0.15, 0.02, M(a[0]), [a[1], a[2], a[3]])); }); }
    else if (t === 'skate') { add(g, rbox(0.5, 0.04, 0.16, 0.02, M('#9B8CFF'), [0, 0.08, 0])); [-1, 1].forEach(function (k) { [-1, 1].forEach(function (j) { add(g, cyl(0.035, 0.035, 0.03, M('#FFD166'), [0.17 * k, 0.035, 0.07 * j], [Math.PI / 2, 0, 0])); }); }); }
    else if (t === 'swing') { [-1, 1].forEach(function (k) { add(g, cyl(0.025, 0.025, 1.0, M('#C98A5A'), [0.4 * k, 0.5, 0], [0, 0, -0.12 * k])); add(g, cyl(0.008, 0.008, 0.6, M('#FFFFFF'), [0.18 * k, 0.62, 0])); }); add(g, cyl(0.025, 0.025, 0.86, M('#C98A5A'), [0, 0.98, 0], [0, 0, Math.PI / 2])); add(g, rbox(0.42, 0.04, 0.16, 0.02, M('#FF8FB1'), [0, 0.32, 0])); }
    else if (t === 'train') { add(g, rbox(0.34, 0.18, 0.2, 0.04, M('#FF6B6B'), [0, 0.15, 0])); add(g, rbox(0.14, 0.14, 0.2, 0.03, M('#5DB7E8'), [-0.1, 0.3, 0])); add(g, cyl(0.04, 0.05, 0.12, M('#3D4A66'), [0.1, 0.3, 0])); [-1, 1].forEach(function (k) { [-1, 1].forEach(function (j) { add(g, cyl(0.05, 0.05, 0.03, M('#FFD166'), [0.11 * k, 0.05, 0.11 * j], [Math.PI / 2, 0, 0])); }); }); }
    else if (t === 'puzzle') { [['#FF8FB1', -0.1, -0.1], ['#FFD166', 0.1, -0.1], ['#8FD3FF', -0.1, 0.1], ['#7BD389', 0.1, 0.1]].forEach(function (a) { add(g, rbox(0.19, 0.03, 0.19, 0.01, M(a[0]), [a[1], 0.015, a[2]])); add(g, ball(0.035, M(a[0]), [a[1] + 0.09, 0.02, a[2]], [1, 0.4, 1])); }); }
    else if (t === 'top') { var tp = grp([0, 0, 0]); add(tp, cone(0.16, 0.22, M('#FF8F6B'), [0, 0.13, 0], [Math.PI, 0, 0])); add(tp, cyl(0.16, 0.16, 0.05, M('#FFD166'), [0, 0.26, 0])); add(tp, cyl(0.02, 0.02, 0.1, M('#3D4A66'), [0, 0.33, 0])); add(g, tp); g.userData.spin = tp; }
    else if (t === 'dragonfly') { add(g, cyl(0.012, 0.012, 0.4, M('#C98A5A'), [0, 0.2, 0])); var pr = grp([0, 0.41, 0]); add(pr, rbox(0.42, 0.015, 0.06, 0.007, M('#7BD389'), [0, 0, 0])); add(g, pr); g.userData.spin = pr; }
    else if (t === 'horn') { add(g, cone(0.12, 0.3, metal('#FFD24D'), [0.1, 0.12, 0], [0, 0, Math.PI / 2])); add(g, cyl(0.025, 0.025, 0.18, metal('#FFD24D'), [-0.12, 0.12, 0], [0, 0, Math.PI / 2])); }
    else if (t === 'slide') { add(g, rbox(0.3, 0.05, 0.9, 0.02, M('#FF8FB1'), [0, 0.32, 0], [0.75, 0, 0])); add(g, cyl(0.03, 0.03, 0.64, M('#5DB7E8'), [0.13, 0.32, -0.3])); add(g, cyl(0.03, 0.03, 0.64, M('#5DB7E8'), [-0.13, 0.32, -0.3])); }
    else if (t === 'sand') { add(g, ball(0.3, M('#F4D58D', { r: 0.95, sheen: 0 }), [0, 0, 0], [1.3, 0.55, 1])); add(g, cyl(0.1, 0.07, 0.16, M('#5DB7E8'), [0.32, 0.08, 0.1])); add(g, cyl(0.012, 0.012, 0.28, M('#FFD166'), [-0.1, 0.25, 0.05], [0, 0, 0.6])); }
    else if (t === 'tramp') { add(g, cyl(0.42, 0.42, 0.04, M('#3D4A66'), [0, 0.18, 0])); add(g, tor(0.42, 0.04, M('#5DB7E8'), [0, 0.2, 0], [Math.PI / 2, 0, 0])); for (var l = 0; l < 4; l++) { var a = l / 4 * Math.PI * 2 + 0.6; add(g, cyl(0.02, 0.02, 0.2, M('#9AA0AE'), [Math.cos(a) * 0.38, 0.09, Math.sin(a) * 0.38])); } }
    else { add(g, ball(0.16, M('#FF8FB1'), [0, 0.16, 0])); }
    g.userData.code = t;
    return g;
  }

  // ═══════════════ 场景 / 渲染 ═══════════════
  function lights(scene) {
    scene.add(new T.HemisphereLight(0xFFFFFF, 0xE8D8D0, 0.55));
    var key = new T.DirectionalLight(0xFFF4E8, 0.95); key.position.set(2.2, 4, 3.6); scene.add(key);
    var fill = new T.DirectionalLight(0xD6E6FF, 0.35); fill.position.set(-3, 1.5, 2.5); scene.add(fill);
    var rim = new T.DirectionalLight(0xFFFFFF, 0.55); rim.position.set(-1, 3, -4); scene.add(rim);
  }
  function floorShadow() {
    var t = canvasTex('shadow', 128, 128, function (x, w) { var g = x.createRadialGradient(w / 2, w / 2, 4, w / 2, w / 2, w / 2); g.addColorStop(0, 'rgba(60,40,60,.32)'); g.addColorStop(1, 'rgba(60,40,60,0)'); x.fillStyle = g; x.fillRect(0, 0, w, w); });
    var m = new T.Mesh(new T.PlaneGeometry(1.9, 1.3), new T.MeshBasicMaterial({ map: t, transparent: true, depthWrite: false }));
    m.rotation.x = -Math.PI / 2; m.position.y = 0.002;
    var g = new T.Group(); g.add(m);
    return g;
  }
  function newRenderer(w, h, keep) {
    var r = new T.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: !!keep, powerPreference: 'low-power' });
    r.setPixelRatio(Math.min(window.devicePixelRatio || 1, keep ? 1 : 1.75));
    r.setSize(w, h, false);
    r.outputEncoding = T.sRGBEncoding; r.toneMapping = T.NoToneMapping;
    r.physicallyCorrectLights = false;
    r.setClearColor(0x000000, 0);
    return r;
  }
  function camFor(scene, aspect, zoom) {
    var cam = new T.PerspectiveCamera(30, aspect, 0.1, 50);
    cam.position.set(0, 1.45, 5.2 / (zoom || 1)); cam.lookAt(0, 1.12, 0);
    return cam;
  }

  var OK = null;
  function ok() {
    if (OK !== null) { return OK; }
    try { var c = document.createElement('canvas'); OK = !!(T && window.WebGLRenderingContext && (c.getContext('webgl') || c.getContext('experimental-webgl'))); } catch (e) { OK = false; }
    return OK;
  }

  // 动起来：呼吸、眨眼、耳朵、尾巴、翅膀、特效粒子；动作（蹦、转圈、开心、跳舞、玩玩具）
  function animate(rig, t, dt, st) {
    var b = Math.sin(t * 2.4);
    if (rig.egg) { rig.egg.rotation.z = Math.sin(t * 3) * 0.08 * (1 + Math.max(0, Math.sin(t * 0.7)) * 1.5); return; }
    rig.torso.scale.set(1 + b * 0.012, 1 - b * 0.015, 1 + b * 0.012);
    rig.head.position.y = rig.HC[1] - b * 0.012;
    rig.head.rotation.z = Math.sin(t * 0.9) * 0.05;
    rig.head.rotation.x = Math.sin(t * 0.7) * 0.03;
    if (rig.tail) { rig.tail.rotation.y = Math.sin(t * 5) * 0.35; }
    if (rig.earG) { rig.earG.rotation.z = Math.max(0, Math.sin(t * 1.3 + 1)) * 0.04 * Math.sin(t * 18); }
    if (rig.wings) { rig.wings.forEach(function (w, i) { w.rotation.y = (i ? 1 : -1) * (-0.55 + Math.sin(t * 6) * 0.25); }); }
    if (rig.cape) { rig.cape.rotation.x = Math.sin(t * 1.8) * 0.03; }
    if (rig.halo) { rig.halo.position.y = rig.HR * 1.2 + Math.sin(t * 2) * 0.02; }
    if (rig.floaty) { rig.floaty.position.y = 1.05 + Math.sin(t * 2) * 0.06; rig.floaty.rotation.y += dt; }
    if (rig.aura) { rig.aura.material.opacity = 0.45 + Math.sin(t * 2) * 0.12; }
    // 说话：嘴巴一张一合
    if (rig.mouthOpen) {
      var talking = st.talkUntil && t < st.talkUntil;
      var o = talking ? (Math.sin(t * 22) > -0.2) : (rig.look.expr === 'happy');
      rig.mouthOpen.visible = o; if (rig.mouthClosed) { rig.mouthClosed.visible = !o; }
      if (talking) { rig.mouthOpen.scale.y = 0.7 + Math.abs(Math.sin(t * 11)) * 0.5; rig.head.rotation.z += Math.sin(t * 9) * 0.03; }
      else { rig.mouthOpen.scale.y = 1; }
    }
    // 眨眼
    if (rig.eyes && rig.look.expr !== 'sleep' && rig.look.expr !== 'laugh') {
      var bl = (t % 3.7) < 0.12 ? 0.12 : 1;
      rig.eyes.forEach(function (e) { e.scale.y = bl; });
    }
    (rig.parts || []).forEach(function (s) {
      var u = s.userData, k = u.k;
      if (k === 'fx_sakura' || k === 'water') { u.y -= dt * 0.35 * u.sp; if (u.y < 0) { u.y = 1.9; } s.position.set(Math.cos(u.a + t * 0.3) * u.r, u.y, Math.sin(u.a + t * 0.3) * u.r); }
      else if (k === 'fx_hearts' || k === 'fx_bubbles' || k === 'fire') { u.y += dt * 0.3 * u.sp; if (u.y > 2.1) { u.y = 0.2; } s.position.set(Math.cos(u.a) * u.r, u.y, Math.sin(u.a) * u.r * 0.6); s.material.opacity = Math.min(1, (2.1 - u.y) * 1.2); }
      else if (k === 'cloud') { s.position.set(Math.cos(u.a + t * 0.2) * u.r, 0.08 + Math.sin(t + u.ph) * 0.03, Math.sin(u.a + t * 0.2) * u.r * 0.5); }
      else { s.position.set(Math.cos(u.a + t * u.sp) * u.r, u.y + Math.sin(t * 2 + u.ph) * 0.08, Math.sin(u.a + t * u.sp) * u.r * 0.7); s.material.opacity = 0.6 + Math.sin(t * 4 + u.ph) * 0.4; }
    });
    // 动作
    var A = st.act;
    rig.root.position.y = 0; rig.root.rotation.z = 0;
    if (A) {
      var p = (t - A.t0) / A.dur;
      if (p >= 1) { st.act = null; rig.root.rotation.y = st.yaw; rig.arms.forEach(function (a, i) { a.rotation.z = 0.5 * (i ? 1 : -1); }); }
      else {
        if (A.k === 'hop' || A.k === 'happy') { var n = A.k === 'happy' ? 2 : 1; rig.root.position.y = Math.abs(Math.sin(p * Math.PI * n)) * 0.35; rig.arms.forEach(function (a, i) { a.rotation.z = (i ? 1 : -1) * (0.5 + Math.abs(Math.sin(p * Math.PI * n)) * 1.4); }); }
        else if (A.k === 'spin') { rig.root.rotation.y = st.yaw + p * Math.PI * 2; rig.root.position.y = Math.sin(p * Math.PI) * 0.2; }
        else if (A.k === 'dance') { rig.root.rotation.z = Math.sin(p * Math.PI * 8) * 0.18; rig.root.position.y = Math.abs(Math.sin(p * Math.PI * 8)) * 0.12; rig.arms.forEach(function (a, i) { a.rotation.z = (i ? 1 : -1) * (0.6 + Math.sin(p * Math.PI * 8 + i * Math.PI) * 1.0); }); }
        else if (A.k === 'toy' && A.toy) {
          var tg = A.toy, u2 = tg.userData;
          rig.root.position.y = Math.abs(Math.sin(p * Math.PI * 3)) * 0.18;
          if (u2.code === 'ball' || u2.code === 'jump' || u2.code === 'yarn') { tg.position.set(0.85 - Math.sin(p * Math.PI * 2) * 0.3, Math.abs(Math.sin(p * Math.PI * 4)) * 0.45, 0.35); tg.rotation.z -= dt * 6; }
          else if (u2.code === 'frisbee') { tg.position.set(Math.cos(p * Math.PI * 2) * 0.9, 0.5 + Math.sin(p * Math.PI) * 0.6, Math.sin(p * Math.PI * 2) * 0.5); tg.rotation.y += dt * 12; }
          else if (u2.code === 'tramp') { rig.root.position.y = 0.2 + Math.abs(Math.sin(p * Math.PI * 4)) * 0.5; }
          else if (u2.code === 'skate') { rig.root.position.x = Math.sin(p * Math.PI * 2) * 0.4; tg.position.x = 0.85 + rig.root.position.x; }
          if (u2.spin) { u2.spin.rotation.y += dt * 18; }
          if (u2.kite) { u2.kite.position.x = Math.sin(t * 1.5) * 0.15; u2.kite.rotation.z = Math.sin(t * 2) * 0.2; }
          rig.arms.forEach(function (a, i) { a.rotation.z = (i ? 1 : -1) * (0.5 + Math.abs(Math.sin(p * Math.PI * 3)) * 1.1); });
        }
      }
    }
    if (st.toyIdle && !A) { var ud = st.toyIdle.userData; if (ud.spin) { ud.spin.rotation.y += dt * 10; } if (ud.kite) { ud.kite.position.x = Math.sin(t * 1.5) * 0.15; } }
  }

  // ═══════════════ 对外：会动的 3D 宠物 ═══════════════
  function mount(el, look, opt) {
    opt = opt || {};
    if (!ok()) { return null; }
    var w = Math.max(80, el.clientWidth || 240), h = Math.max(80, el.clientHeight || w);
    var r = newRenderer(w, h, false);
    var cv = r.domElement; cv.style.width = '100%'; cv.style.height = '100%'; cv.style.display = 'block'; cv.style.touchAction = opt.drag === false ? 'auto' : 'pan-y';
    el.appendChild(cv);
    var scene = new T.Scene(), cam = camFor(scene, w / h, opt.zoom);
    lights(scene); scene.add(floorShadow());
    var st = { yaw: opt.yaw != null ? opt.yaw : 0, act: null, toyIdle: null, dead: false, drag: null, spinv: 0 };
    var rig = build(look); scene.add(rig.root); rig.root.rotation.y = st.yaw;
    var clock = new T.Clock(), raf = 0, t = 0;
    function loop() {
      if (st.dead) { return; }
      raf = requestAnimationFrame(loop);
      if (document.hidden) { return; }
      var dt = Math.min(0.05, clock.getDelta()); t += dt;
      if (!st.drag && !st.act) {
        if (Math.abs(st.spinv) > 0.001) { st.yaw += st.spinv; st.spinv *= 0.93; }
        else if (opt.sway !== false) { st.yaw += (Math.sin(t * 0.35) * 0.32 + (st.face || 0) * 0.45 - st.yaw) * 0.02; }
        rig.root.rotation.y = st.yaw;
      }
      animate(rig, t, dt, st);
      r.render(scene, cam);
    }
    loop();
    // 拖动转圈（看正面 / 侧面 / 背面）
    if (opt.drag !== false) {
      cv.addEventListener('pointerdown', function (e) { st.drag = { x: e.clientX, y0: st.yaw, moved: false }; try { cv.setPointerCapture(e.pointerId); } catch (x) { void x; } });
      cv.addEventListener('pointermove', function (e) { if (!st.drag) { return; } var dx = e.clientX - st.drag.x; if (Math.abs(dx) > 4) { st.drag.moved = true; } var ny = st.drag.y0 + dx * 0.012; st.spinv = ny - st.yaw; st.yaw = ny; rig.root.rotation.y = st.yaw; });
      var up = function () { if (st.drag && !st.drag.moved && opt.onTap) { opt.onTap(); } st.drag = null; };
      cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', up);
    }
    var ro = window.ResizeObserver ? new ResizeObserver(function () { var W2 = el.clientWidth, H2 = el.clientHeight; if (W2 > 10 && H2 > 10) { r.setSize(W2, H2, false); cam.aspect = W2 / H2; cam.updateProjectionMatrix(); } }) : null;
    if (ro) { ro.observe(el); }
    var api = {
      el: el,
      set: function (lk) { scene.remove(rig.root); rig = build(lk); scene.add(rig.root); rig.root.rotation.y = st.yaw; if (st.toyIdle) { scene.add(st.toyIdle); } },
      play: function (k) {
        if (/^toy:/.test(k)) {
          if (st.toyIdle) { scene.remove(st.toyIdle); }
          var tg = toy(k.slice(4)); tg.position.set(0.85, 0, 0.35); scene.add(tg); st.toyIdle = tg;
          st.act = { k: 'toy', t0: t, dur: 3.2, toy: tg };
          return;
        }
        st.act = { k: k, t0: t, dur: k === 'dance' ? 4 : k === 'spin' ? 1.2 : k === 'happy' ? 1.1 : 0.7 };
      },
      face: function (d) { st.face = d || 0; },
      talk: function (sec) { st.talkUntil = t + (sec || 2); },
      stopTalk: function () { st.talkUntil = 0; },
      snap: function (size) { return snap(rig.look, size); },
      destroy: function () { st.dead = true; cancelAnimationFrame(raf); if (ro) { ro.disconnect(); } try { r.dispose(); r.forceContextLoss(); } catch (e) { void e; } if (cv.parentNode) { cv.parentNode.removeChild(cv); } }
    };
    return api;
  }

  // ═══════════════ 对外：拍照（列表、相册、电脑锁屏用）═══════════════
  var SNAP = { r: null, cache: {} };
  function snap(look, size, opt) {
    if (!ok()) { return ''; }
    opt = opt || {};
    size = size || 256;
    var key = VER + '|' + size + '|' + (opt.yaw || 0) + '|' + JSON.stringify(look);
    if (SNAP.cache[key]) { return SNAP.cache[key]; }
    if (!SNAP.r) { SNAP.r = newRenderer(size, size, true); SNAP.scene = new T.Scene(); lights(SNAP.scene); SNAP.scene.add(floorShadow()); }
    SNAP.r.setSize(size, size, false);
    var rig = build(look);
    rig.root.rotation.y = opt.yaw != null ? opt.yaw : -0.28;
    animate(rig, 0.6, 0, { act: null });
    SNAP.scene.add(rig.root);
    var cam = camFor(SNAP.scene, 1, opt.zoom || 1.05);
    SNAP.r.render(SNAP.scene, cam);
    var url = SNAP.r.domElement.toDataURL('image/png');
    SNAP.scene.remove(rig.root);
    SNAP.cache[key] = url;
    return url;
  }

  function snapToy(code, size) {          // 玩具单独拍一张（AI 图模式下，玩具用同一套 3D 画法摆在宠物旁边）
    if (!ok()) { return ''; }
    size = size || 160;
    var key = 'toy|' + code + '|' + size;
    if (SNAP.cache[key]) { return SNAP.cache[key]; }
    snap({ sp: { code: 'bunny' }, stage: 'egg', wear: {} }, size);            // 确保拍照用的渲染器已建好
    SNAP.r.setSize(size, size, false);
    var g = toy(code); g.rotation.y = -0.5;
    SNAP.scene.add(g);
    var cam = new T.PerspectiveCamera(30, 1, 0.1, 50); cam.position.set(0, 1.0, 3.2); cam.lookAt(0, 0.3, 0);
    if (code === 'ct_kite') { cam.position.set(0, 1.0, 4.2); cam.lookAt(0, 0.7, 0); }
    if (code === 'ct_swing' || code === 'ct_slide' || code === 'ct_tramp') { cam.position.set(0, 1.2, 4.2); cam.lookAt(0, 0.45, 0); }
    SNAP.r.render(SNAP.scene, cam);
    var url = SNAP.r.domElement.toDataURL('image/png');
    SNAP.scene.remove(g);
    SNAP.cache[key] = url;
    return url;
  }

  window.Pet3D = { ok: ok, mount: mount, snap: snap, snapToy: snapToy, toy: toy, VER: VER };
})();
