/* =====================================================================
 * 知序 AI 创意工坊共享旗舰引擎 2.0
 * （高保真 ASMR/乐器音效合成 · 全屏烟花 · 智学积分/萌宠联动 · 7大模块极速切换）
 * ===================================================================== */
window.ZXCreative = (function () {
  var ctx = null;
  var noiseBuf = null;
  var pentaIdx = 0;
  var lastSnapTs = 0;
  var PENTA = [523.25, 587.33, 659.25, 783.99, 880.0, 1046.5, 1174.66, 1318.51, 1567.98];
  var muted = false;
  try { muted = localStorage.getItem('zx_creative_muted') === '1'; } catch (_) {}

  function getCtx() {
    var AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return null;
    if (!ctx) ctx = new AC();
    if (ctx.state === 'suspended') ctx.resume();
    return ctx;
  }

  function getNoise(ac) {
    if (noiseBuf && noiseBuf.sampleRate === ac.sampleRate) return noiseBuf;
    var len = ac.sampleRate * 1.6;
    var buf = ac.createBuffer(1, len, ac.sampleRate);
    var d = buf.getChannelData(0);
    var b0 = 0, b1 = 0, b2 = 0;
    for (var i = 0; i < len; i++) {
      var w = Math.random() * 2 - 1;
      b0 = 0.997 * b0 + w * 0.029;
      b1 = 0.985 * b1 + w * 0.032;
      b2 = 0.950 * b2 + w * 0.048;
      d[i] = Math.max(-1, Math.min(1, (b0 + b1 + b2 + w * 0.18) * 1.4));
    }
    noiseBuf = buf;
    return buf;
  }

  function playTone(ac, f, dur, dl, vol, wave, fEnd) {
    var now = ac.currentTime + (dl || 0);
    var o = ac.createOscillator();
    var g = ac.createGain();
    o.type = wave || 'sine';
    o.frequency.setValueAtTime(f, now);
    if (fEnd) o.frequency.exponentialRampToValueAtTime(fEnd, now + dur);
    g.gain.setValueAtTime(0.0008, now);
    g.gain.linearRampToValueAtTime(vol || 0.14, now + Math.min(0.012, dur * 0.25));
    g.gain.exponentialRampToValueAtTime(0.0008, now + dur);
    o.connect(g);
    g.connect(ac.destination);
    o.start(now);
    o.stop(now + dur + 0.02);
  }

  function playNoise(ac, dur, dl, vol, bpFreq, bpQ, bpEnd) {
    var now = ac.currentTime + (dl || 0);
    var src = ac.createBufferSource();
    src.buffer = getNoise(ac);
    var flt = ac.createBiquadFilter();
    flt.type = 'bandpass';
    flt.frequency.setValueAtTime(bpFreq || 2400, now);
    if (bpEnd) flt.frequency.exponentialRampToValueAtTime(bpEnd, now + dur);
    flt.Q.setValueAtTime(bpQ || 2.0, now);
    var g = ac.createGain();
    g.gain.setValueAtTime(0.0008, now);
    g.gain.linearRampToValueAtTime(vol || 0.12, now + Math.min(0.01, dur * 0.2));
    g.gain.exponentialRampToValueAtTime(0.0008, now + dur);
    src.connect(flt);
    flt.connect(g);
    g.connect(ac.destination);
    src.start(now, Math.random() * 0.4, dur + 0.02);
  }

  function sfx(kind, opts) {
    if (muted) return;
    try {
      var ac = getCtx();
      if (!ac) return;
      var nowMs = Date.now();

      if (kind === 'bead_snap') {
        // 梦幻木琴 + 真实塑料卡扣脆响（连滑自动走五声音阶）
        if (nowMs - lastSnapTs > 650) pentaIdx = 0;
        lastSnapTs = nowMs;
        var freq = PENTA[pentaIdx % PENTA.length];
        pentaIdx++;
        playNoise(ac, 0.022, 0, 0.13, 3200, 2.8);
        playTone(ac, freq, 0.16, 0, 0.15, 'sine');
        playTone(ac, freq * 2, 0.09, 0, 0.05, 'triangle');
      } else if (kind === 'bead_asmr') {
        // 纯正拼豆入板 ASMR 咔哒清脆声
        var jitter = 0.92 + Math.random() * 0.18;
        playNoise(ac, 0.018, 0, 0.18, 3600 * jitter, 3.2);
        playTone(ac, 1480 * jitter, 0.028, 0, 0.10, 'triangle', 680 * jitter);
        playTone(ac, 420 * jitter, 0.032, 0.004, 0.07, 'sine', 240);
      } else if (kind === 'bead_erase') {
        // 柔和拔豆气泡声
        playTone(ac, 460, 0.09, 0, 0.11, 'sine', 210);
        playNoise(ac, 0.028, 0, 0.07, 1400, 1.8);
      } else if (kind === 'bead_pour') {
        // 倒豆哗啦声（油漆桶 / 载入模板）
        for (var i = 0; i < 8; i++) {
          var dl = i * 0.032;
          var jf = 2600 + Math.random() * 1800;
          playNoise(ac, 0.02, dl, 0.11, jf, 2.8);
          playTone(ac, PENTA[i % PENTA.length], 0.11, dl, 0.07, 'sine');
        }
      } else if (kind === 'iron_steam') {
        // 真实魔法熨斗滋滋蒸汽声 + 融合光效和弦
        playNoise(ac, 0.95, 0, 0.14, 1500, 1.2, 3200);
        playNoise(ac, 0.55, 0.55, 0.10, 2800, 1.5, 1100);
        [523.25, 659.25, 783.99, 1046.5].forEach(function (f, i) {
          playTone(ac, f, 0.36, 0.85 + i * 0.07, 0.12, 'sine');
        });
      } else if (kind === 'bubble_pop') {
        // 灭鼠先锋硅胶脆啵声
        var bf = 260 + Math.random() * 80;
        playTone(ac, bf, 0.065, 0, 0.18, 'sine', bf * 2.7);
        playNoise(ac, 0.015, 0.01, 0.12, 2900, 2.4);
      } else if (kind === 'squish') {
        // 慢回弹捏捏 ASMR 软糯解压声
        playNoise(ac, 0.18, 0, 0.08, 700, 1.4, 380);
        playTone(ac, 190, 0.14, 0, 0.11, 'sine', 110);
        playTone(ac, 120, 0.16, 0.11, 0.08, 'sine', 210);
      } else if (kind === 'page_flip') {
        // 仿真纸页翻动沙沙声
        playNoise(ac, 0.14, 0, 0.10, 1600, 1.1, 3400);
      } else if (kind === 'sparkle') {
        [1046.5, 1318.5, 1567.98, 2093].forEach(function (f, i) {
          playTone(ac, f, 0.18, i * 0.05, 0.09, 'sine');
        });
      } else if (kind === 'pop') {
        playTone(ac, 540, 0.07, 0, 0.13, 'sine', 780);
        playNoise(ac, 0.016, 0, 0.08, 2800, 2.4);
      } else if (kind === 'coin') {
        playTone(ac, 987.77, 0.09, 0, 0.14, 'sine');
        playTone(ac, 1318.51, 0.22, 0.075, 0.15, 'sine');
        playTone(ac, 1975.53, 0.16, 0.08, 0.05, 'triangle');
      } else if (kind === 'win') {
        [523.25, 659.25, 783.99, 1046.5, 1318.51].forEach(function (f, i) {
          playTone(ac, f, 0.28, i * 0.075, 0.14, 'sine');
          playTone(ac, f * 2, 0.15, i * 0.075, 0.04, 'triangle');
        });
      } else if (kind === 'err') {
        playTone(ac, 300, 0.13, 0, 0.12, 'triangle', 210);
      }
    } catch (_) {}
  }

  function isMuted() { return muted; }
  function toggleMute() {
    muted = !muted;
    try { localStorage.setItem('zx_creative_muted', muted ? '1' : '0'); } catch (_) {}
    var b = document.getElementById('zxCreativeMuteBtn');
    if (b) b.textContent = muted ? '🔇 音效：关' : '🔊 音效：开';
    if (!muted) sfx('sparkle');
    return muted;
  }

  function fireworks() {
    var c = document.createElement('canvas');
    c.style.cssText = 'position:fixed;inset:0;width:100vw;height:100vh;z-index:2500;pointer-events:none';
    document.body.appendChild(c);
    c.width = window.innerWidth; c.height = window.innerHeight;
    var g = c.getContext('2d');
    var cols = ['#ec4899', '#8b5cf6', '#f59e0b', '#10b981', '#38bdf8', '#fb7185'];
    var ps = Array.from({ length: 68 }, function () {
      var a = Math.random() * Math.PI * 2, sp = 2.6 + Math.random() * 6.5;
      return { x: c.width * 0.5, y: c.height * 0.42, vx: Math.cos(a) * sp, vy: Math.sin(a) * sp - 2.2, r: 4 + Math.random() * 4, col: cols[Math.floor(Math.random() * cols.length)], life: 1 };
    });
    var f = 0;
    (function step() {
      g.clearRect(0, 0, c.width, c.height);
      ps.forEach(function (p) {
        p.x += p.vx; p.y += p.vy; p.vy += 0.14; p.life -= 0.018;
        g.globalAlpha = Math.max(0, p.life); g.fillStyle = p.col;
        g.beginPath(); g.arc(p.x, p.y, p.r, 0, Math.PI * 2); g.fill();
      });
      if (++f < 56) requestAnimationFrame(step); else c.remove();
    })();
  }

  function toast(msg) {
    var el = document.getElementById('zxCreativeToast');
    if (!el) {
      el = document.createElement('div');
      el.id = 'zxCreativeToast';
      el.style.cssText = 'position:fixed;top:22px;left:50%;transform:translateX(-50%) translateY(-110px);z-index:2600;background:linear-gradient(135deg,#1e1b4b,#4c1d95);color:#fef3c7;border:1.5px solid #f59e0b;border-radius:999px;padding:10px 22px;font-size:13.5px;font-weight:900;box-shadow:0 16px 36px rgba(0,0,0,.35);transition:transform .34s cubic-bezier(.22,.9,.32,1);pointer-events:none;white-space:nowrap;max-width:92vw;overflow:hidden;text-overflow:ellipsis';
      document.body.appendChild(el);
    }
    el.textContent = msg;
    el.style.transform = 'translateX(-50%) translateY(0)';
    clearTimeout(window._zxCrToastT);
    window._zxCrToastT = setTimeout(function () { el.style.transform = 'translateX(-50%) translateY(-110px)'; }, 3400);
  }

  function reward(moduleId, points, label) {
    sfx('win');
    fireworks();
    markDailyTask(moduleId);
    fetch('/api/zhixu/quiet-book/reward', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ points: points || 5, book_id: moduleId || 'creative' })
    }).then(function (r) { return r.json(); }).then(function (d) {
      if (d && d.ok) toast('🎉 ' + (label || '太棒啦！') + ' +' + d.added + ' 智学积分 · 获赠萌宠道具【' + d.pet_reward + '】');
      else toast('🎉 ' + (label || '太棒啦！') + ' 获得 +' + (points || 5) + ' 成就积分！');
    }).catch(function () {
      toast('🎉 ' + (label || '太棒啦！') + ' 获得 +' + (points || 5) + ' 成就积分！');
    });
  }

  // ===== 跨模块联动：每日创意三选一任务 + 统一创意博物馆 =====
  function todayKey() {
    var d = new Date();
    return d.getFullYear() + '-' + (d.getMonth() + 1) + '-' + d.getDate();
  }
  function getDailyState() {
    try {
      var st = JSON.parse(localStorage.getItem('zx_creative_daily_v1') || '{}');
      if (st && st.day === todayKey()) return st;
    } catch (_) {}
    return { day: todayKey(), mods: [], bonusClaimed: false };
  }
  function markDailyTask(mod) {
    if (!mod) return;
    var st = getDailyState();
    var norm = String(mod).split('_')[0];
    if (st.mods.indexOf(norm) === -1) {
      st.mods.push(norm);
      if (st.mods.length >= 3 && !st.bonusClaimed) {
        st.bonusClaimed = true;
        setTimeout(function () {
          toast('🏆 今日创意三选一任务全部达成！额外获赠 +15 智学积分 & 神秘装扮！');
          fireworks();
        }, 1400);
      }
      try { localStorage.setItem('zx_creative_daily_v1', JSON.stringify(st)); } catch (_) {}
      var b = document.getElementById('zxDailyTaskBtn');
      if (b) b.textContent = '🎯 今日任务 ' + Math.min(3, st.mods.length) + '/3';
    }
  }
  function saveMuseumWork(moduleName, title, dataUrl) {
    try {
      var list = JSON.parse(localStorage.getItem('zx_creative_museum_v1') || '[]');
      if (!Array.isArray(list)) list = [];
      list.unshift({
        id: 'mw_' + Date.now(),
        mod: moduleName || '创意作品',
        title: title || '我的作品',
        img: dataUrl || '',
        time: new Date().toLocaleString()
      });
      if (list.length > 24) list = list.slice(0, 24);
      localStorage.setItem('zx_creative_museum_v1', JSON.stringify(list));
      var mb = document.getElementById('zxMuseumBtn');
      if (mb) mb.textContent = '🏛 博物馆 (' + list.length + ')';
    } catch (_) {}
  }
  function openMuseumModal() {
    var m = document.getElementById('zxMuseumModal');
    if (!m) {
      m = document.createElement('div');
      m.id = 'zxMuseumModal';
      m.style.cssText = 'position:fixed;inset:0;z-index:2700;background:rgba(15,23,42,.66);backdrop-filter:blur(6px);display:flex;align-items:center;justify-content:center;padding:16px';
      m.onclick = function (e) { if (e.target === m) m.style.display = 'none'; };
      document.body.appendChild(m);
    }
    var list = [];
    try { list = JSON.parse(localStorage.getItem('zx_creative_museum_v1') || '[]') || []; } catch (_) {}
    var st = getDailyState();
    var cards = list.length ? list.map(function (it) {
      return '<div style="background:#fff;border:1.5px solid #f1e8dc;border-radius:18px;overflow:hidden;box-shadow:0 6px 16px rgba(15,23,42,.08)">' +
        (it.img ? '<img src="' + it.img + '" style="width:100%;height:140px;object-fit:contain;background:#fffdf9;display:block">' : '<div style="height:120px;display:flex;align-items:center;justify-content:center;font-size:40px;background:#fdf2f8">🎨</div>') +
        '<div style="padding:10px 12px"><div style="font-size:12.5px;font-weight:900;color:#1e293b">' + it.title + '</div>' +
        '<div style="font-size:10.5px;color:#64748b;margin-top:2px">' + it.mod + ' · ' + it.time + '</div>' +
        (it.img ? '<a href="' + it.img + '" download="' + it.title + '.png" style="display:inline-block;margin-top:6px;font-size:11px;font-weight:800;color:#db2777;text-decoration:none">⬇ 下载高清原图</a>' : '') +
        '</div></div>';
    }).join('') : '<div style="grid-column:1/-1;text-align:center;padding:34px 12px;color:#64748b;font-weight:700">🌟 博物馆还是空的哦～ 快去拼豆、做咕卡、拍安静书作品，导出时会自动收藏到这里！</div>';
    m.innerHTML = '<div style="background:#fffdf9;border-radius:26px;max-width:820px;width:100%;max-height:86vh;overflow-y:auto;padding:22px 24px;box-shadow:0 28px 64px rgba(0,0,0,.35)">' +
      '<div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">' +
      '<div><h4 style="margin:0;font-weight:900;color:#1e293b">🏛 我的小小创作者博物馆</h4>' +
      '<div style="font-size:12px;color:#64748b;margin-top:3px">今日创意三选一任务进度：<strong>' + Math.min(3, st.mods.length) + ' / 3</strong>（在任意 3 个创意模块完成创作即领 +15 额外积分！）</div></div>' +
      '<button type="button" onclick="document.getElementById(\'zxMuseumModal\').style.display=\'none\'" style="border:1px solid #cbd5e1;background:#fff;border-radius:999px;padding:6px 16px;font-weight:800;cursor:pointer">关闭</button></div>' +
      '<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:14px;margin-top:16px">' + cards + '</div></div>';
    m.style.display = 'flex';
  }

  function speak(text, lang) {
    if (muted) return;
    try {
      if (!window.speechSynthesis) return;
      window.speechSynthesis.cancel();
      var u = new SpeechSynthesisUtterance(text);
      u.lang = lang || 'zh-CN'; u.rate = 1.0; u.pitch = 1.08;
      window.speechSynthesis.speak(u);
    } catch (_) {}
  }

  // 自动挂载「✨ 7大创意乐园极速直通车 + 全局音效开关」
  function mountCreativeSwitcher() {
    if (document.getElementById('zxCreativeQuickBar')) return;
    var items = [
      { url: '/zhixu/quiet-book', lbl: '📚 安静书' },
      { url: '/zhixu/beatbox', lbl: '🎵 节奏盒子' },
      { url: '/zhixu/perler-beads', lbl: '🧩 3D拼豆' },
      { url: '/zhixu/guka-squishy', lbl: '🍡 咕卡捏捏' },
      { url: '/zhixu/science-lab', lbl: '🧪 科学实验' },
      { url: '/zhixu/story-book', lbl: '📖 魔法绘本' },
      { url: '/zhixu/dream-town', lbl: '🏪 梦想小镇' }
    ];
    var p = location.pathname || '';
    var bar = document.createElement('div');
    bar.id = 'zxCreativeQuickBar';
    bar.style.cssText = 'max-width:1320px;margin:0 auto 12px;display:flex;align-items:center;gap:7px;overflow-x:auto;padding:4px 2px';
    var st = getDailyState();
    var mCnt = 0;
    try { mCnt = (JSON.parse(localStorage.getItem('zx_creative_museum_v1') || '[]') || []).length; } catch (_) {}
    bar.innerHTML = items.map(function (it) {
      var act = p.indexOf(it.url) === 0;
      return '<a href="' + it.url + '" style="flex:0 0 auto;text-decoration:none;border-radius:999px;padding:6px 14px;font-size:12px;font-weight:800;' +
        (act ? 'background:linear-gradient(135deg,#ec4899,#8b5cf6);color:#fff;box-shadow:0 5px 14px rgba(236,72,153,.26)' : 'background:#fff;color:#475569;border:1px solid #e2e8f0') + '">' + it.lbl + '</a>';
    }).join('') +
    '<button type="button" id="zxDailyTaskBtn" onclick="ZXCreative.openMuseumModal()" style="margin-left:auto;flex:0 0 auto;border-radius:999px;padding:6px 12px;font-size:11.5px;font-weight:800;background:#fffbeb;color:#b45309;border:1px solid #fde68a;cursor:pointer">🎯 今日任务 ' + Math.min(3, st.mods.length) + '/3</button>' +
    '<button type="button" id="zxMuseumBtn" onclick="ZXCreative.openMuseumModal()" style="flex:0 0 auto;border-radius:999px;padding:6px 12px;font-size:11.5px;font-weight:800;background:#fdf2f8;color:#be185d;border:1px solid #fbcfe8;cursor:pointer">🏛 博物馆 (' + mCnt + ')</button>' +
    '<button type="button" id="zxCreativeMuteBtn" onclick="ZXCreative.toggleMute()" style="flex:0 0 auto;border-radius:999px;padding:6px 12px;font-size:11.5px;font-weight:800;background:#fff;color:#334155;border:1px solid #e2e8f0;cursor:pointer">' +
    (muted ? '🔇 音效：关' : '🔊 音效：开') + '</button>';
    var host = document.querySelector('.bb-shell,.pb-shell,.gk-shell,.sl-shell,.sb-shell,.dt-shell');
    if (host && host.firstChild) host.insertBefore(bar, host.firstChild);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mountCreativeSwitcher);
  else mountCreativeSwitcher();

  return { sfx: sfx, fireworks: fireworks, toast: toast, reward: reward, speak: speak, isMuted: isMuted, toggleMute: toggleMute, saveMuseumWork: saveMuseumWork, openMuseumModal: openMuseumModal };
})();
