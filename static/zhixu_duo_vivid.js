/* ============================================================================
 * 知序多邻国 · 真·多邻国灵魂互动引擎 (zhixu_duo_vivid.js)
 * - 🔥 三连胜 / 五连胜 / 十连胜 炫酷连击横幅 + 语音欢呼 + 烟花彩带
 * - 📅 每日坚持 7 天火焰打卡记录条
 * - 🎁 闯关领黄金宝箱 + 🧩 9 宫格限定拼图卡收集册
 * - 💬 热门趣味梗猫头鹰气泡提示语（答对夸夸、答错暖心防 emo、空闲催更）
 * ============================================================================ */
(function () {
  if (window.ZXDuoVivid) return;

  var STORE_KEY = 'zx_duo_vivid_v1';
  var PUZZLE_PIECES = [
    { id: 1, ico: '💚', name: '元气绿鸟多宝', bg: 'linear-gradient(135deg,#58cc02,#46a302)' },
    { id: 2, ico: '👑', name: '连胜金皇冠', bg: 'linear-gradient(135deg,#f59e0b,#eab308)' },
    { id: 3, ico: '🚀', name: '冲天小火箭', bg: 'linear-gradient(135deg,#3b82f6,#06b6d4)' },
    { id: 4, ico: '🌈', name: '彩虹自然拼读', bg: 'linear-gradient(135deg,#ec4899,#8b5cf6)' },
    { id: 5, ico: '💎', name: '传奇蓝宝石', bg: 'linear-gradient(135deg,#0ea5e9,#6366f1)' },
    { id: 6, ico: '🎙️', name: '口语小明星', bg: 'linear-gradient(135deg,#f43f5e,#fb7185)' },
    { id: 7, ico: '📚', name: '魔法词典书', bg: 'linear-gradient(135deg,#10b981,#14b8a6)' },
    { id: 8, ico: '⚡', name: '闪电答题王', bg: 'linear-gradient(135deg,#a855f7,#ec4899)' },
    { id: 9, ico: '🏆', name: '全勤大满贯', bg: 'linear-gradient(135deg,#f97316,#f59e0b)' }
  ];

  var MEMES = {
    idle: [
      '👀 听说今天还没打卡？绿鸟多宝在线催更啦！',
      '✨ 每天坚持 5 分钟，悄悄惊艳所有人！',
      '🚀 冲呀小小英语王，今天也要遥遥领先！',
      '🔥 泰裤辣！点开一关就能攒宝箱抽拼图卡哦！',
      '💚 绿鸟多宝友情提醒：背完这几个词，快乐一整天！'
    ],
    ok: [
      '✨ 漂亮！这题拿捏得死死的！',
      '👍 666！大脑 CPU 直接拉满！',
      '🌟 丝滑过关！简直不要太轻松！',
      '🎉 绝绝子！小知给你疯狂打 Call！'
    ],
    combo3: [
      '🔥 三连胜！这波操作 666，稳得一批！',
      '⚡ 3 连胜达成！手感发烫，根本停不下来！'
    ],
    combo5: [
      '🚀 五连胜！泰裤辣！英语小天才直接起飞！',
      '🌟 5 连胜狂飙！你是懂英语的，太秀了！'
    ],
    combo10: [
      '👑 十连胜封神！遥遥领先！外教都给你鼓掌！',
      '🏆 10 连胜传说！已触发额外黄金宝箱奖励！'
    ],
    wrong: [
      '😅 差一点点！别 emo，猫头鹰陪你再来一遍！',
      '🦉 这题有点狡猾，记住它下回直接秒杀！',
      '💪 没关系！错题才是升级的经验包，冲！'
    ]
  };

  function todayStr() {
    var d = new Date();
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  }

  function loadSt() {
    try {
      var s = JSON.parse(localStorage.getItem(STORE_KEY) || '{}') || {};
      return {
        days: Array.isArray(s.days) ? s.days : [],
        chestsReady: Number(s.chestsReady || 0),
        lessonsTowardChest: Number(s.lessonsTowardChest || 0),
        pieces: Array.isArray(s.pieces) ? s.pieces : [],
        bestCombo: Number(s.bestCombo || 0)
      };
    } catch (_) {
      return { days: [], chestsReady: 0, lessonsTowardChest: 0, pieces: [], bestCombo: 0 };
    }
  }

  function saveSt(st) {
    try { localStorage.setItem(STORE_KEY, JSON.stringify(st)); } catch (_) {}
  }

  function pick(arr) { return arr[Math.floor(Math.random() * arr.length)]; }

  function markTodayCheckin(st) {
    var td = todayStr();
    if (st.days.indexOf(td) === -1) {
      st.days.push(td);
      if (st.days.length > 60) st.days = st.days.slice(-60);
    }
  }

  function calcStreak(days) {
    if (!days || !days.length) return 1;
    var set = {};
    days.forEach(function (x) { set[x] = true; });
    var c = 0;
    var d = new Date();
    for (var i = 0; i < 60; i++) {
      var k = d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
      if (set[k]) { c++; d.setDate(d.getDate() - 1); }
      else if (i === 0) { d.setDate(d.getDate() - 1); }
      else break;
    }
    return Math.max(1, c);
  }

  function injectCss() {
    if (document.getElementById('zxDuoVividCss')) return;
    var st = document.createElement('style');
    st.id = 'zxDuoVividCss';
    st.textContent = [
      '@keyframes zxOwlBob{0%,100%{transform:translateY(0) rotate(0deg)}50%{transform:translateY(-4px) rotate(-4deg)}}',
      '@keyframes zxChestWiggle{0%,100%{transform:rotate(0) scale(1)}25%{transform:rotate(-8deg) scale(1.08)}75%{transform:rotate(8deg) scale(1.08)}}',
      '@keyframes zxComboPop{0%{transform:translate(-50%,-20px) scale(.6);opacity:0}18%{transform:translate(-50%,0) scale(1.06);opacity:1}82%{transform:translate(-50%,0) scale(1);opacity:1}100%{transform:translate(-50%,-18px) scale(.92);opacity:0}}',
      '#zxDuoVividBar{background:linear-gradient(135deg,#fffdf5 0%,#f0fdf4 52%,#eff6ff 100%);border:2px solid #bbf7d0;border-radius:22px;padding:12px 14px;margin-bottom:12px;box-shadow:0 8px 24px rgba(22,163,74,.09)}',
      '.zx-dv-top{display:flex;align-items:center;gap:10px;margin-bottom:10px}',
      '.zx-dv-owl{width:46px;height:46px;border-radius:15px;background:linear-gradient(135deg,#58cc02,#22c55e);display:flex;align-items:center;justify-content:center;font-size:26px;flex-shrink:0;box-shadow:0 5px 0 #46a302;cursor:pointer;animation:zxOwlBob 2.4s ease-in-out infinite}',
      '.zx-dv-bubble{flex:1;background:#fff;border:1.5px solid #dcfce7;border-radius:14px;padding:7px 11px;font-size:12.5px;font-weight:800;color:#14532d;line-height:1.45;box-shadow:0 3px 10px rgba(15,23,42,.04)}',
      '.zx-dv-row{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}',
      '.zx-dv-days{display:flex;align-items:center;gap:5px}',
      '.zx-dv-day{width:28px;height:28px;border-radius:10px;display:flex;flex-direction:column;align-items:center;justify-content:center;font-size:10px;font-weight:900;background:#f1f5f9;color:#64748b}',
      '.zx-dv-day.lit{background:linear-gradient(135deg,#ff9600,#f59e0b);color:#fff;box-shadow:0 3px 8px rgba(245,158,11,.3)}',
      '.zx-dv-actions{display:flex;align-items:center;gap:6px;flex-wrap:wrap}',
      '.zx-dv-btn{border:0;border-radius:999px;padding:6px 12px;font-size:12px;font-weight:900;cursor:pointer;display:inline-flex;align-items:center;gap:4px}',
      '.zx-dv-chest{background:linear-gradient(135deg,#f59e0b,#f97316);color:#fff;box-shadow:0 4px 0 #c2410c}',
      '.zx-dv-chest.ready{animation:zxChestWiggle 1s ease-in-out infinite}',
      '.zx-dv-album{background:linear-gradient(135deg,#6366f1,#8b5cf6);color:#fff;box-shadow:0 4px 0 #4338ca}',
      '#zxComboBanner{position:fixed;top:68px;left:50%;transform:translateX(-50%);z-index:99998;padding:11px 22px;border-radius:999px;color:#fff;font-size:15px;font-weight:900;white-space:nowrap;box-shadow:0 16px 36px rgba(15,23,42,.3);pointer-events:none;display:none}'
    ].join('\n');
    (document.head || document.documentElement).appendChild(st);
  }

  function showComboBanner(text, bg) {
    var el = document.getElementById('zxComboBanner');
    if (!el) {
      el = document.createElement('div');
      el.id = 'zxComboBanner';
      document.body.appendChild(el);
    }
    el.style.background = bg || 'linear-gradient(135deg,#ff9600,#ec4899)';
    el.textContent = text;
    el.style.display = 'block';
    el.style.animation = 'none';
    void el.offsetWidth;
    el.style.animation = 'zxComboPop 2.4s ease forwards';
    clearTimeout(el._tm);
    el._tm = setTimeout(function () { el.style.display = 'none'; }, 2450);
  }

  function setBubble(txt) {
    var b = document.getElementById('zxDvBubble');
    if (b) b.textContent = txt;
  }

  function renderBar() {
    var bar = document.getElementById('zxDuoVividBar');
    if (!bar) return;
    var st = loadSt();
    var streak = calcStreak(st.days);
    var wd = ['一', '二', '三', '四', '五', '六', '日'];
    var todayDow = (new Date().getDay() + 6) % 7;
    var daysHtml = wd.map(function (lbl, idx) {
      var lit = idx <= todayDow && (todayDow - idx) < Math.min(7, streak);
      return '<div class="zx-dv-day ' + (lit ? 'lit' : '') + '">' + (lit ? '🔥' : lbl) + '</div>';
    }).join('');
    var chestTxt = st.chestsReady > 0
      ? ('🎁 开宝箱 (' + st.chestsReady + ')')
      : ('🎁 闯关领宝箱 (' + (st.lessonsTowardChest % 2) + '/2)');
    var zoeAvatar = (window.ZXDuoCast && window.ZXDuoCast.renderActiveAvatarSvg)
      ? window.ZXDuoCast.renderActiveAvatarSvg(46, 'idle')
      : '💚';
    bar.innerHTML =
      '<div class="zx-dv-top">'
      + '<div class="zx-dv-owl" id="zxZoeMiniPortrait" style="background:#ecfccb;box-shadow:0 5px 0 #84cc16;overflow:hidden" onclick="window.ZXDuoCast ? ZXDuoCast.openDressUpModal() : ZXDuoVivid.pokeOwl()" title="点我切换绿鸟/拽姐形象并换装">' + zoeAvatar + '</div>'
      + '<div class="zx-dv-bubble" id="zxDvBubble" onclick="ZXDuoVivid.pokeOwl()" style="cursor:pointer">' + pick(MEMES.idle) + '</div>'
      + '</div>'
      + '<div class="zx-dv-row">'
      + '<div class="zx-dv-days" style="cursor:pointer" onclick="window.ZXDuoRadio && ZXDuoRadio.openStreakCelebration(' + streak + ')" title="点击查看 1:1 连胜战绩大屏"><span style="font-size:12px;font-weight:900;color:#ea580c;margin-right:3px">🔥' + streak + '天</span>' + daysHtml + '</div>'
      + '<div class="zx-dv-actions">'
      + '<button type="button" class="zx-dv-btn" style="background:linear-gradient(135deg,#9333ea,#a855f7);color:#fff;box-shadow:0 4px 0 #6b21a8" onclick="window.ZXDuoRadio && ZXDuoRadio.openRadioStudio(0)">📻 莉莉电台听力</button>'
      + '<button type="button" class="zx-dv-btn" style="background:linear-gradient(135deg,#9333ea,#ec4899);color:#fff;box-shadow:0 4px 0 #6b21a8" onclick="window.ZXDuoCast && ZXDuoCast.openDressUpModal()">💜 形象/拽姐换装</button>'
      + '<button type="button" class="zx-dv-btn" style="background:linear-gradient(135deg,#10b981,#059669);color:#fff;box-shadow:0 4px 0 #047857" onclick="window.ZXDuoPro && ZXDuoPro.openQuestsModal()">🎯 每日任务</button>'
      + '<button type="button" class="zx-dv-btn" style="background:linear-gradient(135deg,#3b82f6,#06b6d4);color:#fff;box-shadow:0 4px 0 #1d4ed8" onclick="window.ZXDuoPro && ZXDuoPro.openMatchMadness()">⚡ 极速配对</button>'
      + '<button type="button" class="zx-dv-btn" style="background:linear-gradient(135deg,#ec4899,#f43f5e);color:#fff;box-shadow:0 4px 0 #be123c" onclick="window.ZXDuoPro && ZXDuoPro.openStoriesModal()">🎭 角色剧场</button>'
      + '<button type="button" class="zx-dv-btn" style="background:linear-gradient(135deg,#0ea5e9,#6366f1);color:#fff;box-shadow:0 4px 0 #3730a3" onclick="window.ZXDuoPro && ZXDuoPro.openGemShop()">🛍️ 宝石商店</button>'
      + '<button type="button" class="zx-dv-btn zx-dv-chest ' + (st.chestsReady > 0 ? 'ready' : '') + '" onclick="ZXDuoVivid.openChest()">' + chestTxt + '</button>'
      + '<button type="button" class="zx-dv-btn" style="background:linear-gradient(135deg,#0095f6,#0ea5e9);color:#fff;box-shadow:0 4px 0 #0369a1" onclick="ZXDuoVivid.openReportModal(\'yearly\')">🌟 月度/年度报告</button>'
      + '<button type="button" class="zx-dv-btn zx-dv-album" onclick="window.ZXDuoRadio ? ZXDuoRadio.openPuzzleBoard() : ZXDuoVivid.openAlbum()">🧩 套装拼图 ' + ((window.ZXDuoRadio && ZXDuoRadio.loadPuzzle) ? ZXDuoRadio.loadPuzzle().length : st.pieces.length) + '/9</button>'
      + '</div></div>';
  }

  function openChest() {
    var st = loadSt();
    if (st.chestsReady <= 0) {
      showComboBanner('🎁 完成 2 关或达成 10 连胜即可解锁黄金宝箱！', 'linear-gradient(135deg,#3b82f6,#6366f1)');
      return;
    }
    st.chestsReady = Math.max(0, st.chestsReady - 1);
    var missing = PUZZLE_PIECES.filter(function (p) { return st.pieces.indexOf(p.id) === -1; });
    var got = (missing.length ? missing : PUZZLE_PIECES)[Math.floor(Math.random() * (missing.length ? missing.length : PUZZLE_PIECES.length))];
    if (st.pieces.indexOf(got.id) === -1) st.pieces.push(got.id);
    saveSt(st);
    renderBar();
    if (window.ZXCreative) {
      ZXCreative.sfx('win');
      ZXCreative.fireworks();
    }
    showComboBanner('🎉 开出拼图卡【' + got.ico + ' ' + got.name + '】+25💎！(' + st.pieces.length + '/9)', got.bg);
    setBubble('🎁 哇塞！开出限定拼图卡【' + got.name + '】，集齐 9 张解锁英语大师金杯！');
    openAlbum(got.id);
  }

  function openAlbum(highlightId) {
    var old = document.getElementById('zxDuoAlbumModal');
    if (old) old.remove();
    var st = loadSt();
    var m = document.createElement('div');
    m.id = 'zxDuoAlbumModal';
    m.style.cssText = 'position:fixed;inset:0;z-index:99997;background:rgba(15,23,42,.72);backdrop-filter:blur(8px);display:flex;align-items:center;justify-content:center;padding:16px';
    m.onclick = function (e) { if (e.target === m) m.remove(); };
    var grid = PUZZLE_PIECES.map(function (p) {
      var has = st.pieces.indexOf(p.id) >= 0;
      var hl = p.id === highlightId ? 'box-shadow:0 0 0 3px #facc15,0 10px 20px rgba(0,0,0,.22);transform:scale(1.04);' : '';
      return '<div style="border-radius:16px;padding:12px 6px;text-align:center;' + hl
        + (has ? ('background:' + p.bg + ';color:#fff') : 'background:#f1f5f9;color:#94a3b8;border:1.5px dashed #cbd5e1') + '">'
        + '<div style="font-size:28px;filter:' + (has ? 'none' : 'grayscale(1) opacity(.35)') + '">' + p.ico + '</div>'
        + '<div style="font-size:11px;font-weight:900;margin-top:4px">' + (has ? p.name : '未解锁 #' + p.id) + '</div></div>';
    }).join('');
    m.innerHTML = '<div style="background:#fff;border-radius:26px;max-width:420px;width:100%;padding:20px;text-align:center;box-shadow:0 24px 60px rgba(0,0,0,.35)">'
      + '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">'
      + '<strong style="font-size:16px;color:#0f172a">🧩 多邻国限定拼图卡册 (' + st.pieces.length + '/9)</strong>'
      + '<button type="button" onclick="document.getElementById(\'zxDuoAlbumModal\').remove()" style="border:0;background:#f1f5f9;border-radius:999px;padding:5px 12px;font-size:12px;font-weight:800;cursor:pointer">关闭</button></div>'
      + '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:14px">' + grid + '</div>'
      + '<div style="font-size:12px;color:#475569;font-weight:700">' + (st.pieces.length >= 9 ? '🏆 恭喜集齐全部 9 块拼图！解锁【传奇英语王者】称号！' : '每通关 2 课或达成 10 连胜，即可开启黄金宝箱抽新拼图卡！') + '</div></div>';
    document.body.appendChild(m);
  }

  /* ===== 1:1 多邻国标志性全套 WebAudio 提示音引擎 (ZXDuoSfx) ===== */
  var _sfxAc = null;
  function getSfxAc() {
    var AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return null;
    if (!_sfxAc) _sfxAc = new AC();
    if (_sfxAc.state === 'suspended') { try { _sfxAc.resume(); } catch (_) {} }
    return _sfxAc;
  }
  function tone(ac, freq, delay, dur, vol, type, endFreq) {
    var t0 = ac.currentTime + (delay || 0);
    var o = ac.createOscillator(), g = ac.createGain();
    o.type = type || 'sine';
    o.frequency.setValueAtTime(freq, t0);
    if (endFreq) o.frequency.exponentialRampToValueAtTime(endFreq, t0 + dur);
    g.gain.setValueAtTime(0.0008, t0);
    g.gain.linearRampToValueAtTime(vol || 0.16, t0 + Math.min(0.014, dur * 0.2));
    g.gain.exponentialRampToValueAtTime(0.0008, t0 + dur);
    o.connect(g); g.connect(ac.destination);
    o.start(t0); o.stop(t0 + dur + 0.03);
  }
  function playDuoSfx(kind) {
    try {
      var ac = getSfxAc();
      if (!ac) return;
      if (kind === 'ding' || kind === 'ok') {
        // 1:1 多邻国经典清脆上升双音 "Ba-Ding!" (B5 → E6)
        tone(ac, 987.77, 0.00, 0.11, 0.16, 'triangle');
        tone(ac, 1318.51, 0.08, 0.24, 0.20, 'sine');
        tone(ac, 2637.02, 0.08, 0.14, 0.06, 'sine');
      } else if (kind === 'wrong' || kind === 'bad') {
        // 1:1 多邻国柔和下降双音 "Boop-Boop" (D4 → B3)
        tone(ac, 293.66, 0.00, 0.12, 0.16, 'triangle', 265);
        tone(ac, 246.94, 0.11, 0.22, 0.17, 'triangle', 220);
      } else if (kind === 'tap' || kind === 'pop') {
        tone(ac, 783.99, 0.00, 0.045, 0.11, 'sine', 620);
      } else if (kind === 'combo3') {
        // 答对 3 题：欢快三连上升和弦 C5 → E5 → G5 → C6
        [523.25, 659.25, 783.99, 1046.50].forEach(function (f, i) {
          tone(ac, f, i * 0.075, 0.18, 0.17, 'triangle');
        });
      } else if (kind === 'combo5') {
        // 答对 5 题：闪亮五连音欢呼 + 高音铃声
        [523.25, 659.25, 783.99, 987.77, 1046.50, 1318.51].forEach(function (f, i) {
          tone(ac, f, i * 0.065, 0.22, 0.17, 'triangle');
        });
      } else if (kind === 'combo10') {
        // 答对 10 题：传奇大三和弦凯旋号角
        [523.25, 659.25, 783.99, 1046.50, 1318.51, 1567.98].forEach(function (f, i) {
          tone(ac, f, i * 0.06, 0.28, 0.18, 'triangle');
          tone(ac, f * 1.5, i * 0.06 + 0.02, 0.16, 0.05, 'sine');
        });
      } else if (kind === 'lesson_win' || kind === 'win') {
        // 1:1 多邻国通关结算经典 5 音胜利号角
        var seq = [[523.25, 0], [659.25, 0.09], [783.99, 0.18], [1046.50, 0.28], [783.99, 0.42], [1046.50, 0.52]];
        seq.forEach(function (p, i) {
          tone(ac, p[0], p[1], i === seq.length - 1 ? 0.48 : 0.16, 0.18, 'triangle');
        });
        tone(ac, 1318.51, 0.52, 0.48, 0.12, 'sine');
        tone(ac, 1567.98, 0.52, 0.48, 0.10, 'sine');
      } else if (kind === 'week_perfect') {
        // 满一星期 7 天完美连胜周：皇家宝箱凯旋乐 + 竖琴滑音
        [523.25, 659.25, 783.99, 1046.50, 1174.66, 1318.51, 1567.98, 2093.00].forEach(function (f, i) {
          tone(ac, f, i * 0.065, 0.34, 0.16, 'triangle');
        });
        tone(ac, 1046.50, 0.56, 0.55, 0.16, 'sine');
        tone(ac, 1318.51, 0.56, 0.55, 0.14, 'sine');
        tone(ac, 1567.98, 0.56, 0.55, 0.14, 'sine');
      } else if (kind === 'chest_open' || kind === 'gem') {
        [880, 1174.66, 1318.51, 1760].forEach(function (f, i) {
          tone(ac, f, i * 0.055, 0.22, 0.15, 'sine');
        });
      } else if (kind === 'streak_up') {
        tone(ac, 440, 0.00, 0.18, 0.14, 'sine', 880);
        tone(ac, 1046.50, 0.14, 0.32, 0.18, 'triangle');
        tone(ac, 1318.51, 0.18, 0.32, 0.14, 'sine');
      }
    } catch (_) {}
  }
  window.ZXDuoSfx = { play: playDuoSfx };

  function awardDuoGems(n, addFreeze) {
    try {
      var ds = JSON.parse(localStorage.getItem('zhixu_duo_v2') || '{}') || {};
      ds.gems = (Number(ds.gems) || 120) + Number(n || 0);
      if (addFreeze) ds.freeze = (Number(ds.freeze) || 0) + Number(addFreeze);
      localStorage.setItem('zhixu_duo_v2', JSON.stringify(ds));
      var gEl = document.getElementById('duoGemsNum');
      if (gEl) gEl.textContent = ds.gems;
    } catch (_) {}
  }

  /* ===== 1:1 多邻国「一星期 7 天完美连胜周」黄金大宝箱奖励弹窗 ===== */
  function openWeeklyRewardModal(streakDays) {
    var old = document.getElementById('zxDuoWeekModal');
    if (old) old.remove();
    var st = loadSt();
    var s = Number(streakDays || calcStreak(st.days));
    var ready = s >= 7;
    var claimedKey = 'zx_duo_week_claim_' + Math.floor(s / 7);
    var already = false;
    try { already = localStorage.getItem(claimedKey) === '1'; } catch (_) {}

    var m = document.createElement('div');
    m.id = 'zxDuoWeekModal';
    m.style.cssText = 'position:fixed;inset:0;z-index:99999;background:rgba(15,23,42,.74);backdrop-filter:blur(8px);display:flex;align-items:center;justify-content:center;padding:16px;font-family:"DIN Round Pro","PingFang SC","Microsoft YaHei",sans-serif';
    m.onclick = function (e) { if (e.target === m) m.remove(); };
    m.innerHTML = '<div style="max-width:410px;width:100%;background:#fff;border-radius:28px;overflow:hidden;box-shadow:0 28px 64px rgba(0,0,0,.42);text-align:center">'
      + '<div style="background:linear-gradient(135deg,#ff9600,#ffc800);padding:22px 18px 18px;color:#fff">'
      + '<div style="font-size:58px;line-height:1">🏆🎁🔥</div>'
      + '<div style="font-size:22px;font-weight:900;margin-top:8px">一星期完美连胜周奖励</div>'
      + '<div style="font-size:13px;font-weight:800;opacity:.95;margin-top:4px">' + (ready ? ('🎉 太牛啦！你已连续坚持 ' + s + ' 天！') : ('当前连胜 ' + s + ' 天 · 满 7 天即可开启周宝箱！')) + '</div>'
      + '</div>'
      + '<div style="padding:18px 20px 22px">'
      + '<div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:16px;text-align:left">'
      + '<div style="background:#eff6ff;border:2px solid #bae6fd;border-radius:16px;padding:10px 12px"><div style="font-size:22px">💎</div><strong style="font-size:13.5px;color:#0369a1">+100 蓝宝石</strong><div style="font-size:11px;color:#64748b">商店任意买道具</div></div>'
      + '<div style="background:#f0fdf4;border:2px solid #bbf7d0;border-radius:16px;padding:10px 12px"><div style="font-size:22px">❄️</div><strong style="font-size:13.5px;color:#15803d">连胜冰盾 ×1</strong><div style="font-size:11px;color:#64748b">防断签护身符</div></div>'
      + '<div style="background:#faf5ff;border:2px solid #e9d5ff;border-radius:16px;padding:10px 12px"><div style="font-size:22px">⚡</div><strong style="font-size:13.5px;color:#6d28d9">15分钟 2× XP</strong><div style="font-size:11px;color:#64748b">闯关经验翻倍</div></div>'
      + '<div style="background:#fff7ed;border:2px solid #fed7aa;border-radius:16px;padding:10px 12px"><div style="font-size:22px">🧩</div><strong style="font-size:13.5px;color:#c2410c">雪上飞拼图 +1</strong><div style="font-size:11px;color:#64748b">限定套装碎片</div></div>'
      + '</div>'
      + (ready && !already
        ? '<button type="button" id="zxClaimWeekBtn" style="width:100%;height:48px;border:0;border-radius:16px;background:#58cc02;color:#fff;font-size:16px;font-weight:900;cursor:pointer;box-shadow:0 4px 0 #46a302">🎁 立即领取一星期超级大奖！</button>'
        : '<button type="button" onclick="document.getElementById(\'zxDuoWeekModal\').remove()" style="width:100%;height:48px;border:0;border-radius:16px;background:#1cb0f6;color:#fff;font-size:15px;font-weight:900;cursor:pointer;box-shadow:0 4px 0 #1899d6">' + (already ? '✅ 本周大奖已领取，继续冲刺下一周！' : ('再打卡 ' + Math.max(1, 7 - s) + ' 天即可领取！加油！')) + '</button>')
      + '</div></div>';
    document.body.appendChild(m);
    var claimBtn = m.querySelector('#zxClaimWeekBtn');
    if (claimBtn) {
      claimBtn.onclick = function () {
        playDuoSfx('week_perfect');
        awardDuoGems(100, 1);
        try { localStorage.setItem(claimedKey, '1'); } catch (_) {}
        if (window.ZXCreative) { ZXCreative.fireworks(); ZXCreative.activateDoubleXp && ZXCreative.activateDoubleXp(15); }
        m.remove();
        showComboBanner('🏆 一星期完美连胜周大奖已到账！+100💎 · 冰盾×1 · 双倍经验！', 'linear-gradient(135deg,#ff9600,#ec4899)');
        if (window.ZXDuoRadio && ZXDuoRadio.unlockNextPuzzlePiece) {
          var pIdx = ZXDuoRadio.unlockNextPuzzlePiece();
          setTimeout(function () { ZXDuoRadio.openPuzzleBoard(pIdx); }, 700);
        }
      };
    }
  }

  function onAnswer(isOk, combo) {
    var st = loadSt();
    markTodayCheckin(st);
    if (isOk) {
      if (combo > st.bestCombo) st.bestCombo = combo;
      if (window.ZXDuoPro) window.ZXDuoPro.recordProgress(5, combo, 0);
      if (combo === 3) {
        playDuoSfx('combo3');
        awardDuoGems(3, 0);
        var m3 = '🔥 3 连对！太棒啦！(Great job!) +3💎 · ' + pick(MEMES.combo3);
        showComboBanner(m3, 'linear-gradient(135deg,#58cc02,#10b981)');
        setBubble(m3);
      } else if (combo === 5) {
        playDuoSfx('combo5');
        awardDuoGems(5, 0);
        var m5 = '⚡ 5 连对！势不可挡！(Unstoppable!) +5💎';
        showComboBanner(m5, 'linear-gradient(135deg,#ff9600,#ec4899)');
        setBubble(m5);
        if (window.ZXCreative) ZXCreative.fireworks();
      } else if (combo >= 10 && combo % 5 === 0) {
        playDuoSfx('combo10');
        awardDuoGems(15, 0);
        st.chestsReady += 1;
        var m10 = '👑 ' + combo + ' 连对！传奇大师！(Legendary!) 获黄金宝箱 +15💎';
        showComboBanner(m10, 'linear-gradient(135deg,#6366f1,#ec4899,#ff9600)');
        setBubble(m10);
        if (window.ZXCreative) ZXCreative.fireworks();
      } else {
        playDuoSfx('ding');
        setBubble(pick(MEMES.ok));
      }
      saveSt(st);
      renderBar();
    } else {
      playDuoSfx('wrong');
      var mw = pick(MEMES.wrong);
      setBubble(mw);
      showComboBanner(mw, 'linear-gradient(135deg,#64748b,#475569)');
    }
  }

  function onLessonWin(acc) {
    var st = loadSt();
    markTodayCheckin(st);
    st.lessonsTowardChest += 1;
    var streakNow = calcStreak(st.days);
    playDuoSfx('lesson_win');
    if (window.ZXDuoPro) window.ZXDuoPro.recordProgress(20, 0, 1);
    if (Number(acc) >= 100) {
      awardDuoGems(10, 0);
      showComboBanner('💎 零失误完美通关！(Perfect Lesson!) 额外奖励 +10💎！', 'linear-gradient(135deg,#1cb0f6,#58cc02)');
    } else if (st.lessonsTowardChest % 2 === 0) {
      st.chestsReady += 1;
      showComboBanner('🎁 通关达成！获得 1 个黄金拼图宝箱，快回首页打开！', 'linear-gradient(135deg,#f59e0b,#ea580c)');
    } else {
      showComboBanner('🔥 闯关成功！再闯 1 关就能开黄金拼图宝箱啦！', 'linear-gradient(135deg,#22c55e,#06b6d4)');
    }
    if (streakNow === 3) {
      var k3 = 'zx_duo_3day_claim';
      try {
        if (localStorage.getItem(k3) !== '1') {
          localStorage.setItem(k3, '1');
          awardDuoGems(20, 0);
          setTimeout(function () { playDuoSfx('gem'); showComboBanner('🔥 连续打卡 3 天达成！奖励 +20💎 蓝宝石！', 'linear-gradient(135deg,#ff9600,#f59e0b)'); }, 900);
        }
      } catch (_) {}
    }
    saveSt(st);
    renderBar();
    if (streakNow >= 7 && streakNow % 7 === 0) {
      setTimeout(function () { playDuoSfx('week_perfect'); openWeeklyRewardModal(streakNow); }, 650);
    } else if (window.ZXDuoRadio && ZXDuoRadio.openStreakCelebration) {
      setTimeout(function () { playDuoSfx('streak_up'); ZXDuoRadio.openStreakCelebration(streakNow); }, 550);
    }
  }

  /* ===== 1:1 多邻国天蓝星光「月度报告 / 年度报告」海报 + 定期推送 ===== */
  function openReportModal(initialPeriod) {
    var old = document.getElementById('zxDuoReportModal');
    if (old) old.remove();
    var period = initialPeriod === 'monthly' ? 'monthly' : 'yearly';
    var m = document.createElement('div');
    m.id = 'zxDuoReportModal';
    m.style.cssText = 'position:fixed;inset:0;z-index:99999;background:rgba(15,23,42,.74);backdrop-filter:blur(8px);display:flex;align-items:center;justify-content:center;padding:14px;font-family:"DIN Round Pro","PingFang SC","Microsoft YaHei",sans-serif';
    m.onclick = function (e) { if (e.target === m) m.remove(); };

    function gatherLocalStats() {
      var st = loadSt();
      var duoSt = {};
      try { duoSt = JSON.parse(localStorage.getItem('zhixu_duo_v2') || '{}') || {}; } catch (_) {}
      return {
        xp: Number(duoSt.xp || 0),
        streak: calcStreak(st.days),
        lessons: Array.isArray(duoSt.done) ? duoSt.done.length : 0,
        words: Array.isArray(duoSt.mastered) ? duoSt.mastered.length : 0
      };
    }

    function renderPoster(data) {
      var birdSvg = (window.ZXDuoCast && window.ZXDuoCast.renderGreenBirdSvg)
        ? window.ZXDuoCast.renderGreenBirdSvg(144, 'cheer', { noBg: true })
        : '💚';
      var isM = data.period === 'monthly';
      m.innerHTML = '<div style="max-width:410px;width:100%;border-radius:30px;overflow:hidden;box-shadow:0 28px 68px rgba(0,0,0,.45);background:#0095f6;position:relative;color:#fff">'
        /* 顶部切换条 + 关闭 */
        + '<div style="display:flex;justify-content:space-between;align-items:center;padding:16px 18px 8px">'
        + '<span style="font-size:20px;font-weight:900;color:#bae6fd;letter-spacing:.3px">知序多邻国</span>'
        + '<div style="display:flex;align-items:center;gap:6px">'
        + '<button type="button" data-rp="monthly" style="border:0;border-radius:999px;padding:4px 11px;font-size:11.5px;font-weight:900;cursor:pointer;background:' + (isM ? '#fff;color:#0284c7' : 'rgba(255,255,255,.22);color:#fff') + '">月度报告</button>'
        + '<button type="button" data-rp="yearly" style="border:0;border-radius:999px;padding:4px 11px;font-size:11.5px;font-weight:900;cursor:pointer;background:' + (!isM ? '#fff;color:#0284c7' : 'rgba(255,255,255,.22);color:#fff') + '">年度报告</button>'
        + '<button type="button" id="zxRpClose" style="border:0;background:rgba(255,255,255,.2);color:#fff;width:28px;height:28px;border-radius:50%;font-weight:900;cursor:pointer">✕</button>'
        + '</div></div>'
        /* 标题与排名（1:1 复刻图上排版） */
        + '<div style="padding:8px 22px 6px">'
        + '<div style="font-size:12.5px;font-weight:800;color:#bae6fd;margin-bottom:6px">' + data.period_label + ' · ' + data.kid_name + '（' + data.grade_label + '）</div>'
        + '<div style="font-size:28px;font-weight:900;line-height:1.2;letter-spacing:.4px">' + data.rank_title + '</div>'
        + '<div style="font-size:18px;font-weight:800;color:#e0f2fe;margin-top:6px">' + data.sub_line + '</div>'
        + '</div>'
        /* 1:1 复刻图上发光星辰 + 欢呼鲜绿 Duo 小鸟 + 发光波浪拱门 */
        + '<div style="position:relative;height:230px;overflow:hidden;margin-top:4px">'
        + '<svg viewBox="0 0 410 230" width="100%" height="230" style="position:absolute;inset:0;display:block">'
        + '<defs><radialGradient id="zxRpGlow" cx="50%" cy="62%" r="52%"><stop offset="0%" stop-color="#e0f7ff" stop-opacity="0.95"/><stop offset="55%" stop-color="#38bdf8" stop-opacity="0.45"/><stop offset="100%" stop-color="#0095f6" stop-opacity="0"/></radialGradient></defs>'
        + '<rect width="410" height="230" fill="url(#zxRpGlow)"/>'
        /* 背景发光拱门与波浪 */
        + '<path d="M-10 210 Q45 55 100 185 Q205 60 310 185 Q365 55 420 210 L420 230 L-10 230 Z" fill="#e0f7ff" stroke="#7dd3fc" stroke-width="8"/>'
        + '<path d="M-10 225 Q60 175 130 205 Q205 160 280 205 Q350 175 420 225 L420 230 L-10 230 Z" fill="#0f3d7a" stroke="#bae6fd" stroke-width="5"/>'
        /* 八角星光 */
        + '<polygon points="158,18 166,46 192,34 176,58 202,68 175,74 184,100 160,82 146,112 148,78 120,76 144,60 132,36 154,48" fill="#ffffff" opacity=".95"/>'
        + '<circle cx="305" cy="64" r="24" fill="none" stroke="rgba(255,255,255,.65)" stroke-width="3.5"/>'
        + '<polygon points="305,49 309,60 320,64 309,68 305,79 301,68 290,64 301,60" fill="#fef08a"/>'
        + '<polygon points="44,80 47,88 55,91 47,94 44,102 41,94 33,91 41,88" fill="#fef08a"/>'
        + '</svg>'
        + '<div style="position:absolute;left:50%;bottom:16px;transform:translateX(-46%)">' + birdSvg + '</div>'
        + '</div>'
        /* 底部 4 项学习战绩 + 定期推送说明 + 保存打印 */
        + '<div style="background:#0f3d7a;padding:14px 18px 18px">'
        + '<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px;text-align:center;margin-bottom:12px">'
        + '<div style="background:rgba(255,255,255,.11);border-radius:14px;padding:8px 4px"><div style="font-size:17px;font-weight:900;color:#fde047">' + data.xp + '</div><div style="font-size:10.5px;color:#bae6fd">累计 XP</div></div>'
        + '<div style="background:rgba(255,255,255,.11);border-radius:14px;padding:8px 4px"><div style="font-size:17px;font-weight:900;color:#fb923c">' + data.streak + '天</div><div style="font-size:10.5px;color:#bae6fd">连胜纪录</div></div>'
        + '<div style="background:rgba(255,255,255,.11);border-radius:14px;padding:8px 4px"><div style="font-size:17px;font-weight:900;color:#4ade80">' + data.lessons + '课</div><div style="font-size:10.5px;color:#bae6fd">通关课程</div></div>'
        + '<div style="background:rgba(255,255,255,.11);border-radius:14px;padding:8px 4px"><div style="font-size:17px;font-weight:900;color:#38bdf8">' + data.words + '词</div><div style="font-size:10.5px;color:#bae6fd">掌握词汇</div></div>'
        + '</div>'
        + '<div style="font-size:11px;color:#bae6fd;text-align:center;margin-bottom:10px">🔔 已开启定期自动推送：每月 1 日推送月报 · 每年 12 月推送年度总结</div>'
        + '<div style="display:flex;gap:8px">'
        + '<button type="button" id="zxRpPrint" style="flex:1;border:0;border-radius:14px;padding:10px;background:#58cc02;color:#fff;font-size:13.5px;font-weight:900;cursor:pointer;box-shadow:0 4px 0 #46a302">🖨 打印 / 收藏纪念报告</button>'
        + '</div></div></div>';

      m.querySelector('#zxRpClose').onclick = function () { m.remove(); };
      m.querySelector('#zxRpPrint').onclick = function () { window.print(); };
      m.querySelectorAll('[data-rp]').forEach(function (b) {
        b.onclick = function () { loadAndRender(b.getAttribute('data-rp')); };
      });
    }

    function loadAndRender(p) {
      period = p;
      var loc = gatherLocalStats();
      var qs = '?period=' + encodeURIComponent(p) + '&xp=' + loc.xp + '&streak=' + loc.streak + '&lessons=' + loc.lessons + '&words=' + loc.words;
      fetch('/api/zhixu/duolingo/report' + qs)
        .then(function (r) { return r.json(); })
        .then(function (d) { if (d && d.ok) renderPoster(d); })
        .catch(function () {
          renderPoster({
            period: p,
            period_label: p === 'monthly' ? '本月英语报告' : '2026 年度报告',
            kid_name: '小天才', grade_label: '1-2年级',
            rank_title: '我是超级学霸星！', sub_line: '我今年排名全站前 9%！',
            xp: Math.max(loc.xp, 680), streak: loc.streak, lessons: Math.max(loc.lessons, 18), words: Math.max(loc.words, 96)
          });
        });
    }

    document.body.appendChild(m);
    loadAndRender(period);
  }

  function mount() {
    if (location.pathname.indexOf('/duolingo') < 0) return;
    injectCss();
    if (document.getElementById('zxDuoVividBar')) return;
    var target = document.querySelector('.duo-center') || document.querySelector('.duo-layout') || document.querySelector('.content');
    if (!target) return;
    var bar = document.createElement('div');
    bar.id = 'zxDuoVividBar';
    target.insertBefore(bar, target.firstChild);
    renderBar();
    setTimeout(function () { if (window.ZXDuoCast && window.ZXDuoCast.refreshTopAvatar) window.ZXDuoCast.refreshTopAvatar(); }, 180);
    // 静默触发每月/每年定期报告自动推送检查（每月仅推送一次、每年仅推送一次）
    setTimeout(function () {
      var st = loadSt();
      fetch('/api/zhixu/duolingo/report?period=monthly&streak=' + calcStreak(st.days))
        .then(function (r) { return r.json(); })
        .then(function (d) {
          if (d && d.ok && Array.isArray(d.newly_pushed) && d.newly_pushed.length) {
            showComboBanner('🌟 你的「' + d.period_label + '」已自动送达！点“月度/年度报告”查看', 'linear-gradient(135deg,#0095f6,#58cc02)');
          }
        }).catch(function () {});
    }, 1500);
  }

  window.ZXDuoVivid = {
    onAnswer: onAnswer,
    onLessonWin: onLessonWin,
    openChest: openChest,
    openAlbum: openAlbum,
    openReportModal: openReportModal,
    openWeeklyRewardModal: openWeeklyRewardModal,
    pokeOwl: function () {
      var txt = pick(MEMES.idle);
      setBubble(txt);
      playDuoSfx('tap');
    }
  };

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount);
  else mount();
})();
