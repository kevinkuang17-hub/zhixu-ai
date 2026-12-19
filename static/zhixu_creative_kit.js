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

  // 全局稳定性护盾：首次交互自动唤醒 WebAudio，防止 iOS/Safari/PC 端静音失效
  function unlockAudioOnce() {
    try {
      var ac = getCtx();
      if (ac && ac.state === 'suspended') ac.resume();
    } catch (_) {}
    window.removeEventListener('pointerdown', unlockAudioOnce);
  }
  window.addEventListener('pointerdown', unlockAudioOnce, { passive: true });

  function getCreatorRank(xp, streak) {
    var score = (Number(xp) || 0) + (Number(streak) || 1) * 25;
    if (score >= 500) return { icon:'👑', name:'超级智学王者', col:'#f59e0b' };
    if (score >= 300) return { icon:'💎', name:'钻石创客大师', col:'#0284c7' };
    if (score >= 160) return { icon:'🥇', name:'黄金创意达人', col:'#d97706' };
    if (score >= 60)  return { icon:'🥈', name:'白银探索少年', col:'#64748b' };
    return { icon:'🥉', name:'青铜启航新星', col:'#b45309' };
  }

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
        playTone(ac, 880, 0.08, 0, 0.085, 'sine');
        playTone(ac, 1174.66, 0.18, 0.07, 0.09, 'sine');
      } else if (kind === 'win') {
        [523.25, 659.25, 783.99, 1046.5].forEach(function (f, i) {
          playTone(ac, f, 0.24, i * 0.075, 0.09, 'sine');
        });
      } else if (kind === 'err') {
        // 柔和可爱的小木鱼轻提示音（绝不刺耳、绝不吓人）
        playTone(ac, 392, 0.09, 0, 0.065, 'sine');
        playTone(ac, 330, 0.12, 0.08, 0.06, 'sine');
      }
    } catch (_) {}
  }

  function isMuted() { return muted; }
  function toggleMute() {
    muted = !muted;
    try { localStorage.setItem('zx_creative_muted', muted ? '1' : '0'); } catch (_) {}
    var b = document.getElementById('zxCreativeMuteBtn');
    if (b) b.textContent = muted ? '🔇' : '🔊';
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

  function updatePetBadge(lv, xp) {
    var b = document.getElementById('zxPetSyncPill');
    if (b) {
      var stages = ['🥚','🐣','🐥','🦫','🦄','🐉'];
      var av = stages[Math.min(stages.length - 1, Math.floor((lv - 1) / 2))];
      b.innerHTML = av + ' Lv.' + lv + ' <span style="opacity:.82;font-size:10px">' + (xp % 100) + 'XP</span>';
    }
  }
  function isDoubleXpActive() {
    try { return Number(localStorage.getItem('zx_double_xp_until') || 0) > Date.now(); } catch (_) { return false; }
  }
  function activateDoubleXp(mins) {
    var m = mins || 10;
    try { localStorage.setItem('zx_double_xp_until', String(Date.now() + m * 60 * 1000)); } catch (_) {}
    sfx('sparkle'); fireworks();
    toast('⚡ 已激活全站 2× 双倍积分与萌宠经验狂欢（持续 ' + m + ' 分钟）！');
  }
  function reward(moduleId, points, label) {
    sfx('win');
    fireworks();
    markDailyTask(moduleId);
    // 认真学习答对/完成任务后，自动清零连续失误计数（鼓励认真学习）
    try { localStorage.setItem('zx_strike_count_v1', '0'); } catch (_) {}
    var boosted = isDoubleXpActive();
    var addPts = (points || 5) * (boosted ? 2 : 1);
    var prefix = boosted ? '⚡[2×双倍] ' : '';
    fetch('/api/zhixu/quiet-book/reward', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ points: addPts, book_id: moduleId || 'creative' })
    }).then(function (r) { return r.json(); }).then(function (d) {
      if (d && d.ok) {
        updatePetBadge(d.pet_level || 1, d.pet_xp || 0);
        try { localStorage.setItem('zx_pet_sync_v1', JSON.stringify({ lv: d.pet_level || 1, xp: d.pet_xp || 0 })); } catch (_) {}
        if (d.leveled_up) {
          setTimeout(function () {
            fireworks();
            toast('🎊 恭喜升级！你的 AI 萌宠突破至 Lv.' + d.pet_level + '！获赠【' + d.pet_reward + '】');
            speak('太棒啦！你的 AI 萌宠升级啦！');
          }, 900);
        } else {
          toast('🎉 ' + prefix + (label || '太棒啦！') + ' +' + d.added + '积分 · 萌宠+' + (d.pet_xp_added || 20) + 'XP · 获赠【' + d.pet_reward + '】');
        }
      } else {
        toast('🎉 ' + prefix + (label || '太棒啦！') + ' 获得 +' + addPts + ' 成就积分！');
      }
    }).catch(function () {
      toast('🎉 ' + prefix + (label || '太棒啦！') + ' 获得 +' + addPts + ' 成就积分！');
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
  function pad2(n) { return n < 10 ? '0' + n : '' + n; }
  function isoDayKey(dt) {
    var d = dt || new Date();
    return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate());
  }
  function getCheckinLogs() {
    try {
      var raw = JSON.parse(localStorage.getItem('zx_checkin_time_log_v1') || '{}');
      if (raw && typeof raw === 'object') return raw;
    } catch (_) {}
    return {};
  }
  function recordCheckinLog(modLabel, detail, xp) {
    try {
      var logs = getCheckinLogs();
      var dk = isoDayKey();
      var now = new Date();
      var tm = pad2(now.getHours()) + ':' + pad2(now.getMinutes()) + ':' + pad2(now.getSeconds());
      if (!Array.isArray(logs[dk])) logs[dk] = [];
      logs[dk].unshift({ time: tm, mod: String(modLabel || '学习打卡'), detail: String(detail || '完成打卡'), xp: Number(xp || 0) });
      if (logs[dk].length > 30) logs[dk] = logs[dk].slice(0, 30);
      localStorage.setItem('zx_checkin_time_log_v1', JSON.stringify(logs));
      if (/多邻国|duolingo|科学|science|财商|dream/i.test(String(modLabel || ''))) {
        addPlayCredits(15, true);
      }
      scheduleCloudPush();
    } catch (_) {}
  }
  function renderMonthlyCalendarHtml(year, month, selectedKey, onSelectFnName) {
    var logs = getCheckinLogs();
    var first = new Date(year, month, 1);
    var daysInMonth = new Date(year, month + 1, 0).getDate();
    var startDow = (first.getDay() + 6) % 7;
    var td = isoDayKey();
    var sel = selectedKey || td;
    var cells = [];
    for (var b = 0; b < startDow; b++) cells.push('<div></div>');
    for (var day = 1; day <= daysInMonth; day++) {
      var k = year + '-' + pad2(month + 1) + '-' + pad2(day);
      var arr = logs[k] || [];
      var has = arr.length > 0;
      var isTd = k === td;
      var isSel = k === sel;
      cells.push(
        '<button type="button" onclick="' + onSelectFnName + '(\'' + k + '\')" style="border:' +
        (isSel ? '2px solid #2563eb' : (has ? '1.5px solid #f59e0b' : '1px solid #e2e8f0')) +
        ';background:' + (has ? 'linear-gradient(145deg,#fffbeb,#fef3c7)' : (isTd ? '#eff6ff' : '#fff')) +
        ';border-radius:10px;padding:4px 2px;text-align:center;cursor:pointer;line-height:1.15">' +
        '<div style="font-size:11px;font-weight:900;color:' + (isTd ? '#1d4ed8' : '#334155') + '">' + day + '</div>' +
        '<div style="font-size:10px">' + (has ? '🔥' : '·') + '</div>' +
        (has ? '<div style="font-size:8.5px;color:#b45309;font-weight:800">' + arr[arr.length - 1].time.slice(0, 5) + '</div>' : '') +
        '</button>'
      );
    }
    var selLogs = logs[sel] || [];
    var detailHtml = selLogs.length
      ? selLogs.map(function (it) {
          return '<div style="display:flex;justify-content:space-between;align-items:center;padding:5px 10px;border-radius:10px;background:#fff;border:1px solid #f1f5f9;font-size:11.5px">' +
            '<span><strong style="color:#0284c7">🕒 ' + it.time + '</strong> · ' + it.mod + ' <span style="color:#64748b">(' + it.detail + ')</span></span>' +
            (it.xp ? '<span style="font-weight:900;color:#d97706">+' + it.xp + '</span>' : '') + '</div>';
        }).join('')
      : '<div style="font-size:11.5px;color:#94a3b8;text-align:center;padding:8px">' + sel + ' 暂无打卡时间记录，完成任意学习或签到即可自动记录精确时间！</div>';
    return '<div style="background:#f8fafc;border:1.5px solid #e2e8f0;border-radius:18px;padding:12px">' +
      '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">' +
        '<strong style="font-size:13px;color:#1e293b">📅 ' + year + '年' + (month + 1) + '月 每日打卡时间日历</strong>' +
        '<span style="font-size:11px;color:#64748b">点击任意日期查看精确打卡时间</span>' +
      '</div>' +
      '<div style="display:grid;grid-template-columns:repeat(7,1fr);gap:4px;text-align:center;font-size:10.5px;font-weight:800;color:#64748b;margin-bottom:4px"><span>一</span><span>二</span><span>三</span><span>四</span><span>五</span><span>六</span><span>日</span></div>' +
      '<div style="display:grid;grid-template-columns:repeat(7,1fr);gap:4px">' + cells.join('') + '</div>' +
      '<div style="margin-top:10px;display:flex;flex-direction:column;gap:5px;max-height:110px;overflow-y:auto">' + detailHtml + '</div>' +
    '</div>';
  }
  function markDailyTask(mod) {
    if (!mod) return;
    var st = getDailyState();
    var norm = String(mod).split('_')[0];
    recordCheckinLog(norm, '完成创意/学习任务', 10);
    if (st.mods.indexOf(norm) === -1) {
      st.mods.push(norm);
      if (st.mods.length >= 3 && !st.bonusClaimed) {
        st.bonusClaimed = true;
        setTimeout(function () {
          toast('🏆 今日三环完美打卡达成！额外获赠 +15 智学积分 & 萌宠升级大礼包！');
          fireworks();
        }, 1400);
      }
      try { localStorage.setItem('zx_creative_daily_v1', JSON.stringify(st)); } catch (_) {}
      var b = document.getElementById('zxDailyTaskBtn');
      if (b) b.textContent = '🔥 打卡 ' + Math.min(3, st.mods.length) + '/3';
    }
  }

  // ===== 大厂级每日打卡中心：7天连签日历 + 月度打卡时间记录 + 幸运大转盘 + 每日三环 =====
  var _zxCalSelected = isoDayKey();
  function selectCheckinCalDay(k) { _zxCalSelected = k; openCheckinModal(); }
  function getCheckinState() {
    try {
      var c = JSON.parse(localStorage.getItem('zx_daily_checkin_v1') || '{}');
      if (c && typeof c === 'object') return Object.assign({ streak: 1, lastDay: '', spunDay: '' }, c);
    } catch (_) {}
    return { streak: 1, lastDay: '', spunDay: '' };
  }
  function saveCheckinState(c) { try { localStorage.setItem('zx_daily_checkin_v1', JSON.stringify(c)); } catch (_) {} }
  function openCheckinModal() {
    var m = document.getElementById('zxCheckinModal');
    if (!m) {
      m = document.createElement('div');
      m.id = 'zxCheckinModal';
      m.style.cssText = 'position:fixed;inset:0;z-index:2750;background:rgba(15,23,42,.68);backdrop-filter:blur(6px);display:flex;align-items:center;justify-content:center;padding:16px';
      m.onclick = function (e) { if (e.target === m) m.style.display = 'none'; };
      document.body.appendChild(m);
    }
    var st = getDailyState(), ck = getCheckinState(), td = todayKey();
    var signed = ck.lastDay === td;
    var spun = ck.spunDay === td;
    var mods = st.mods || [];
    var r1 = mods.some(function (x) { return /duolingo|story/.test(x); });
    var r2 = mods.some(function (x) { return /science|dream/.test(x); });
    var r3 = mods.some(function (x) { return /quiet|perler|guka|beatbox/.test(x); });
    var daysHtml = [1,2,3,4,5,6,7].map(function (d) {
      var done = d <= Math.min(7, ck.streak) && (signed || d < ck.streak);
      var prizes = ['+10分','+30XP','🍓零食','+15💎','🎴闪卡','+20分','👑王冠'];
      return '<div style="flex:1;min-width:54px;border-radius:14px;padding:8px 4px;text-align:center;border:1.5px solid ' + (done ? '#f59e0b' : '#e2e8f0') + ';background:' + (done ? 'linear-gradient(145deg,#fffbeb,#fef3c7)' : '#f8fafc') + '">' +
        '<div style="font-size:10.5px;font-weight:900;color:#64748b">第' + d + '天</div>' +
        '<div style="font-size:18px;margin:2px 0">' + (done ? '🔥' : '🎁') + '</div>' +
        '<div style="font-size:10px;font-weight:800;color:#b45309">' + prizes[d - 1] + '</div></div>';
    }).join('');
    var rk = getCreatorRank((st.mods || []).length * 30, ck.streak);
    var nowDt = new Date();
    var calHtml = renderMonthlyCalendarHtml(nowDt.getFullYear(), nowDt.getMonth(), _zxCalSelected, 'ZXCreative.selectCheckinCalDay');
    var passportList = [
      { k: 'duolingo', ic: '🦉', n: '多邻国' }, { k: 'quiet', ic: '📚', n: '安静书' },
      { k: 'beatbox', ic: '🎵', n: '节奏' }, { k: 'perler', ic: '🧩', n: '拼豆' },
      { k: 'guka', ic: '🍡', n: '咕卡' }, { k: 'science', ic: '🧪', n: '科学' },
      { k: 'story', ic: '📖', n: '绘本' }, { k: 'dream', ic: '🏪', n: '小镇' }
    ];
    var litCnt = 0;
    var passHtml = passportList.map(function (p) {
      var ok = mods.some(function (x) { return String(x).indexOf(p.k) !== -1; });
      if (ok) litCnt++;
      return '<div style="flex:1;min-width:60px;padding:5px 2px;border-radius:12px;text-align:center;border:1.5px solid ' + (ok ? '#10b981' : '#e2e8f0') + ';background:' + (ok ? '#ecfdf5' : '#f8fafc') + ';opacity:' + (ok ? '1' : '.62') + '">' +
        '<div style="font-size:16px">' + p.ic + (ok ? '✅' : '') + '</div><div style="font-size:10px;font-weight:900;color:' + (ok ? '#047857' : '#64748b') + '">' + p.n + '</div></div>';
    }).join('');
    m.innerHTML = '<div style="background:#fffdf9;border-radius:28px;max-width:650px;width:100%;max-height:90vh;overflow-y:auto;padding:20px 22px;box-shadow:0 28px 64px rgba(0,0,0,.35);border:2px solid #fde68a">' +
      '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">' +
        '<div><h4 style="margin:0;font-weight:900;color:#1e293b">🔥 每日大厂打卡中心 · 连签 ' + ck.streak + ' 天 <span style="font-size:12px;padding:3px 9px;border-radius:999px;background:#fef3c7;color:' + rk.col + ';vertical-align:middle">' + rk.icon + ' ' + rk.name + '</span></h4>' +
        '<div style="font-size:12px;color:#64748b;margin-top:2px">精确记录每天打卡时间、集齐 8 馆印章、拆稀有宠物盲盒！</div></div>' +
        '<div style="display:flex;gap:6px;flex-wrap:wrap"><button type="button" onclick="ZXCreative.openParentReportModal()" style="border:1px solid #10b981;background:#ecfdf5;color:#047857;border-radius:999px;padding:5px 11px;font-size:12px;font-weight:900;cursor:pointer">👨‍👩‍👧 家长日报</button>' +
        '<button type="button" onclick="ZXCreative.exportWeeklyPoster()" style="border:1px solid #f59e0b;background:#fffbeb;color:#b45309;border-radius:999px;padding:5px 11px;font-size:12px;font-weight:900;cursor:pointer">📜 荣誉海报</button>' +
        '<button type="button" onclick="document.getElementById(\'zxCheckinModal\').style.display=\'none\'" style="border:1px solid #cbd5e1;background:#fff;border-radius:999px;padding:5px 14px;font-weight:800;cursor:pointer">关闭</button></div>' +
      '</div>' +
      '<div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px">' + daysHtml + '</div>' +
      '<div style="margin-bottom:10px"><div style="display:flex;justify-content:space-between;font-size:11.5px;font-weight:900;color:#334155;margin-bottom:5px"><span>🗺️ 今日 8 馆集章护照</span><span style="color:#059669">已点亮 ' + litCnt + ' / 8 馆</span></div><div style="display:flex;gap:5px;flex-wrap:wrap">' + passHtml + '</div></div>' +
      '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:12px">' +
        '<div style="padding:8px;border-radius:14px;text-align:center;background:' + (r1 ? '#dcfce7;border:1.5px solid #22c55e' : '#f8fafc;border:1.5px solid #e2e8f0') + '"><div style="font-size:18px">' + (r1 ? '🟢' : '⚪') + '</div><div style="font-size:11.5px;font-weight:900">英语语言环</div></div>' +
        '<div style="padding:8px;border-radius:14px;text-align:center;background:' + (r2 ? '#dbeafe;border:1.5px solid #3b82f6' : '#f8fafc;border:1.5px solid #e2e8f0') + '"><div style="font-size:18px">' + (r2 ? '🔵' : '⚪') + '</div><div style="font-size:11.5px;font-weight:900">科学思维环</div></div>' +
        '<div style="padding:8px;border-radius:14px;text-align:center;background:' + (r3 ? '#fce7f3;border:1.5px solid #ec4899' : '#f8fafc;border:1.5px solid #e2e8f0') + '"><div style="font-size:18px">' + (r3 ? '🩷' : '⚪') + '</div><div style="font-size:11.5px;font-weight:900">艺术专注环</div></div>' +
      '</div>' +
      '<div style="margin-bottom:14px">' + calHtml + '</div>' +
      '<div style="display:flex;gap:10px;justify-content:center;flex-wrap:wrap">' +
        '<button type="button" id="zxSignBtn" onclick="ZXCreative.doDailySign()" ' + (signed ? 'disabled' : '') + ' style="border:0;border-radius:999px;padding:10px 24px;font-size:14px;font-weight:900;color:#fff;cursor:pointer;background:' + (signed ? '#94a3b8' : 'linear-gradient(135deg,#58cc02,#10b981)') + '">' + (signed ? '✅ 今日已签到' : '📅 立即签到领 +10 积分') + '</button>' +
        '<button type="button" id="zxSpinBtn" onclick="ZXCreative.doDailySpin()" ' + (spun ? 'disabled' : '') + ' style="border:0;border-radius:999px;padding:10px 24px;font-size:14px;font-weight:900;color:#fff;cursor:pointer;background:' + (spun ? '#94a3b8' : 'linear-gradient(135deg,#f59e0b,#ec4899)') + '">' + (spun ? '🎡 今日转盘已抽' : '🎡 免费转动今日幸运转盘！') + '</button>' +
        '<button type="button" onclick="ZXCreative.openDailyMysteryBox()" style="border:0;border-radius:999px;padding:10px 20px;font-size:13.5px;font-weight:900;color:#fff;cursor:pointer;background:linear-gradient(135deg,#8b5cf6,#ec4899)">🎁 开启今日神秘宠物盲盒</button>' +
        '<button type="button" onclick="ZXCreative.activateDoubleXp(10)" style="border:0;border-radius:999px;padding:10px 18px;font-size:13px;font-weight:900;color:#fff;cursor:pointer;background:linear-gradient(135deg,#0ea5e9,#2563eb)">' + (isDoubleXpActive() ? '⚡ 2×双倍生效中！' : '⚡ 激活10分钟2×双倍') + '</button>' +
      '</div></div>';
    m.style.display = 'flex';
  }
  function doDailySign() {
    var ck = getCheckinState(), td = todayKey();
    if (ck.lastDay === td) return;
    ck.streak = (ck.lastDay ? ck.streak + 1 : 1);
    ck.lastDay = td;
    saveCheckinState(ck);
    recordCheckinLog('每日签到', '第 ' + ck.streak + ' 天连续打卡', 10);
    reward('daily_checkin', 10, '🔥 第 ' + ck.streak + ' 天每日打卡签到成功！');
    speak('太棒啦！第' + ck.streak + '天打卡成功！你的 AI 萌宠好开心！');
    openCheckinModal();
  }
  function doDailySpin() {
    var ck = getCheckinState(), td = todayKey();
    if (ck.spunDay === td) return;
    ck.spunDay = td;
    saveCheckinState(ck);
    var prizes = [
      { pts: 15, lbl: '🎉 转盘特等奖！+15 智学积分 & 萌宠+60XP' },
      { pts: 10, lbl: '💎 幸运大奖！+10 智学积分 & 萌宠智慧果' },
      { pts: 8,  lbl: '🍓 萌宠美食包！+8 智学积分 & 草莓布丁' },
      { pts: 12, lbl: '⚡ 能量爆发奖！+12 智学积分 & 双倍灵感' }
    ];
    var pick = prizes[Math.floor(Math.random() * prizes.length)];
    sfx('bead_pour');
    setTimeout(function () {
      reward('daily_wheel', pick.pts, pick.lbl);
      openCheckinModal();
    }, 350);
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
      if (mb) mb.textContent = '🏛 馆(' + list.length + ')';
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
    var cards = list.length ? list.map(function (it, idx) {
      return '<div style="background:#fff;border:1.5px solid #f1e8dc;border-radius:18px;overflow:hidden;box-shadow:0 6px 16px rgba(15,23,42,.08)">' +
        (it.img ? '<img src="' + it.img + '" style="width:100%;height:140px;object-fit:contain;background:#fffdf9;display:block">' : '<div style="height:120px;display:flex;align-items:center;justify-content:center;font-size:40px;background:#fdf2f8">🎨</div>') +
        '<div style="padding:10px 12px"><div style="font-size:12.5px;font-weight:900;color:#1e293b">' + it.title + '</div>' +
        '<div style="font-size:10.5px;color:#64748b;margin-top:2px">' + it.mod + ' · ' + it.time + '</div>' +
        '<div style="display:flex;gap:8px;align-items:center;margin-top:6px;flex-wrap:wrap">' +
          (it.img ? '<a href="' + it.img + '" download="' + it.title + '.png" style="font-size:11px;font-weight:800;color:#db2777;text-decoration:none">⬇ 下载原图</a>' : '') +
          (it.img ? '<button type="button" onclick="ZXCreative.publishMuseumWorkToPlaza(' + idx + ')" style="border:0;background:#eff6ff;color:#2563eb;border-radius:999px;padding:2px 9px;font-size:11px;font-weight:800;cursor:pointer">🚀 发到班级广场</button>' : '') +
        '</div></div></div>';
    }).join('') : '<div style="grid-column:1/-1;text-align:center;padding:34px 12px;color:#64748b;font-weight:700">🌟 博物馆还是空的哦～ 快去拼豆、做咕卡、拍安静书作品，导出时会自动收藏到这里！</div>';
    var allMods = [
      { k:'duolingo', lbl:'🦉 多邻国英语' }, { k:'quiet', lbl:'📚 3D安静书' }, { k:'perler', lbl:'🧩 3D拼豆' },
      { k:'guka', lbl:'🍡 咕卡捏捏' }, { k:'beatbox', lbl:'🎵 节奏盒子' }, { k:'science', lbl:'🧪 科学实验' },
      { k:'story', lbl:'📖 魔法绘本' }, { k:'dream', lbl:'🏪 梦想小镇' }
    ];
    var badgesHtml = allMods.map(function (bm) {
      var lit = (st.mods || []).some(function (x) { return String(x).indexOf(bm.k) !== -1; });
      return '<span style="padding:4px 10px;border-radius:999px;font-size:11.5px;font-weight:800;' +
        (lit ? 'background:linear-gradient(135deg,#fef08a,#f59e0b);color:#78350f;box-shadow:0 3px 8px rgba(245,158,11,.25)' : 'background:#f1f5f9;color:#94a3b8') + '">' +
        (lit ? '✅ ' : '🔒 ') + bm.lbl + '</span>';
    }).join('');
    m.innerHTML = '<div style="background:#fffdf9;border-radius:26px;max-width:820px;width:100%;max-height:86vh;overflow-y:auto;padding:22px 24px;box-shadow:0 28px 64px rgba(0,0,0,.35)">' +
      '<div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">' +
      '<div><h4 style="margin:0;font-weight:900;color:#1e293b">🏛 我的小小创作者博物馆 & 8大模块勋章墙</h4>' +
      '<div style="font-size:12px;color:#64748b;margin-top:3px">今日创意三选一任务进度：<strong>' + Math.min(3, st.mods.length) + ' / 3</strong>（完成任意 3 个模块即领 +15 额外积分！）</div></div>' +
      '<div style="display:flex;gap:8px;flex-wrap:wrap"><button type="button" onclick="ZXCreative.openPlazaModal()" style="border:0;background:linear-gradient(135deg,#0ea5e9,#6366f1);color:#fff;border-radius:999px;padding:6px 14px;font-size:12px;font-weight:800;cursor:pointer">🌟 班级作品广场</button>' +
      '<button type="button" onclick="window.print()" style="border:0;background:linear-gradient(135deg,#ec4899,#8b5cf6);color:#fff;border-radius:999px;padding:6px 14px;font-size:12px;font-weight:800;cursor:pointer">🖨 打印成长荣誉单</button>' +
      '<button type="button" onclick="document.getElementById(\'zxMuseumModal\').style.display=\'none\'" style="border:1px solid #cbd5e1;background:#fff;border-radius:999px;padding:6px 16px;font-weight:800;cursor:pointer">关闭</button></div></div>' +
      '<div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:12px;padding:10px 12px;background:#faf5ff;border:1px solid #e9d5ff;border-radius:16px">' + badgesHtml + '</div>' +
      '<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:14px;margin-top:16px">' + cards + '</div></div>';
    m.style.display = 'flex';
  }

  var _zxNeuralAudio = null;
  var _zxTtsCache = {};
  function speakFallbackLocal(text, targetLang, opts) {
    try {
      if (!window.speechSynthesis) { if (opts && opts.onEnd) opts.onEnd(); return; }
      window.speechSynthesis.cancel();
      var u = new SpeechSynthesisUtterance(text);
      u.lang = targetLang || 'zh-CN';
      u.rate = (opts && opts.slow) ? 0.80 : 0.96;
      u.pitch = 1.0;
      u.volume = 0.90;
      var vs = window.speechSynthesis.getVoices() || [];
      var pref = u.lang.indexOf('en') === 0
        ? ['Natural', 'Ava', 'Andrew', 'Aria', 'Sonia', 'Samantha', 'Jenny', 'Google US English']
        : ['Natural', 'Xiaoxiao', 'Xiaoyi', 'Tingting', 'Meijia', 'Google 普通话'];
      for (var i = 0; i < pref.length; i++) {
        var hit = vs.find(function (v) { return (v.name || '').toLowerCase().indexOf(pref[i].toLowerCase()) !== -1; });
        if (hit) { u.voice = hit; break; }
      }
      if (opts && opts.onEnd) { u.onend = opts.onEnd; u.onerror = opts.onEnd; }
      window.speechSynthesis.speak(u);
    } catch (_) {
      if (opts && opts.onEnd) opts.onEnd();
    }
  }
  function speak(text, langOrOpts) {
    if (muted) return;
    var clean = String(text || '').trim();
    if (!clean) return;
    var opts = (typeof langOrOpts === 'object' && langOrOpts) ? langOrOpts : { lang: langOrOpts };
    var targetLang = opts.lang || '';
    try {
      if (_zxNeuralAudio) { _zxNeuralAudio.pause(); _zxNeuralAudio = null; }
      if (window.speechSynthesis) window.speechSynthesis.cancel();
    } catch (_) {}

    var cacheKey = (opts.voice || '') + '|' + targetLang + '|' + (opts.slow ? '1' : '0') + '|' + clean;
    function playUrl(url) {
      var a = new Audio(url);
      a.volume = 0.94;
      _zxNeuralAudio = a;
      var done = false;
      var finish = function () { if (!done) { done = true; if (opts.onEnd) opts.onEnd(); } };
      a.onended = finish;
      a.onerror = function () { if (!done) { done = true; speakFallbackLocal(clean, targetLang || 'zh-CN', opts); } };
      var p = a.play();
      if (p && p.catch) p.catch(function () { if (!done) { done = true; speakFallbackLocal(clean, targetLang || 'zh-CN', opts); } });
    }
    if (_zxTtsCache[cacheKey]) { playUrl(_zxTtsCache[cacheKey]); return; }

    var csrfMeta = document.querySelector('meta[name="csrf-token"]');
    var csrf = csrfMeta ? (csrfMeta.getAttribute('content') || '') : '';
    fetch('/api/zhixu/tts', {
      method: 'POST',
      headers: Object.assign({ 'Content-Type': 'application/json' }, csrf ? { 'X-CSRF-Token': csrf } : {}),
      body: JSON.stringify({ text: clean, lang: targetLang, voice: opts.voice || '', slow: !!opts.slow })
    }).then(function (r) { return r.json(); }).then(function (d) {
      if (d && d.ok && d.audio_url) {
        _zxTtsCache[cacheKey] = d.audio_url;
        playUrl(d.audio_url);
      } else {
        speakFallbackLocal(clean, targetLang || 'zh-CN', opts);
      }
    }).catch(function () {
      speakFallbackLocal(clean, targetLang || 'zh-CN', opts);
    });
  }

  // 自动挂载「✨ 7大创意乐园极速直通车 + 全局音效开关」
  function mountCreativeSwitcher() {
    if (document.getElementById('zxCreativeQuickBar')) return;
    var duoBirdIco = '<span id="zxBarDuoIcon" style="display:inline-flex;vertical-align:middle;margin-right:3px"><svg viewBox="0 0 120 120" width="18" height="18"><rect x="2" y="2" width="116" height="116" rx="28" fill="#ddf4ff"/><path d="M26 54 C24 28 40 17 55 24 Q60 27 65 24 C80 17 96 28 94 54 C95 85 80 102 60 102 C40 102 25 85 26 54 Z" fill="#58cc02"/><ellipse cx="44" cy="49" rx="14" ry="15" fill="#fff"/><ellipse cx="76" cy="49" rx="14" ry="15" fill="#fff"/><ellipse cx="46" cy="46" rx="8.5" ry="10" fill="#1e3a42"/><ellipse cx="74" cy="46" rx="8.5" ry="10" fill="#1e3a42"/><circle cx="49" cy="42" r="3" fill="#fff"/><circle cx="77" cy="42" r="3" fill="#fff"/><path d="M51 62 Q60 54 69 62 Q65 74 60 75 Q55 74 51 62 Z" fill="#ffb020"/></svg></span>';
    var items = [
      { url: '/zhixu/duolingo', lbl: duoBirdIco + '多邻国英语' },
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
    bar.style.cssText = 'position:relative;z-index:20;width:100%;margin:0 auto 12px;display:flex;align-items:center;gap:4px;overflow-x:auto;scrollbar-width:none;-ms-overflow-style:none;padding:6px 10px;background:rgba(255,255,255,.95);backdrop-filter:blur(18px);-webkit-backdrop-filter:blur(18px);border:1.5px solid rgba(255,255,255,.98);border-radius:18px;box-shadow:0 6px 20px rgba(15,23,42,.07)';
    var st = getDailyState();
    var mCnt = 0;
    try { mCnt = (JSON.parse(localStorage.getItem('zx_creative_museum_v1') || '[]') || []).length; } catch (_) {}
    var isEmbed = window.self !== window.top || /[?&]embed=(1|true)/i.test(location.search || '');
    bar.innerHTML = items.map(function (it) {
      var act = p.indexOf(it.url) === 0;
      var href = it.url + (isEmbed ? '?embed=1' : '');
      return '<a href="' + href + '"' + (act ? ' class="zx-bar-active"' : '') + ' style="flex:0 0 auto;text-decoration:none;border-radius:999px;padding:4px 9px;font-size:11.5px;font-weight:800;transition:all .18s;white-space:nowrap;' +
        (act ? 'background:linear-gradient(135deg,#ec4899,#8b5cf6);color:#fff;box-shadow:0 4px 12px rgba(236,72,153,.30)' : 'background:rgba(255,255,255,.95);color:#475569;border:1px solid rgba(226,232,240,.9)') + '">' + it.lbl + '</a>';
    }).join('') +
    '<span style="margin-left:auto;display:inline-flex;align-items:center;gap:3px;background:rgba(255,255,255,.92);border:1px solid #e2e8f0;border-radius:999px;padding:3px 6px;flex:0 0 auto" title="一键切换极光皮肤">' +
      '<span onclick="ZXCreative.setSkin(\'sakura\')" style="width:12px;height:12px;border-radius:50%;background:linear-gradient(135deg,#fbcfe8,#f472b6);cursor:pointer;border:1.5px solid #fff"></span>' +
      '<span onclick="ZXCreative.setSkin(\'sky\')" style="width:12px;height:12px;border-radius:50%;background:linear-gradient(135deg,#bae6fd,#38bdf8);cursor:pointer;border:1.5px solid #fff"></span>' +
      '<span onclick="ZXCreative.setSkin(\'matcha\')" style="width:12px;height:12px;border-radius:50%;background:linear-gradient(135deg,#bbf7d0,#34d399);cursor:pointer;border:1.5px solid #fff"></span>' +
      '<span onclick="ZXCreative.setSkin(\'star\')" style="width:12px;height:12px;border-radius:50%;background:linear-gradient(135deg,#312e81,#8b5cf6);cursor:pointer;border:1.5px solid #fff"></span>' +
    '</span>' +
    '<a href="/zhixu/class-pets" id="zxPetSyncPill" title="去 AI 萌宠乐园喂养与装扮" style="flex:0 0 auto;text-decoration:none;border-radius:999px;padding:4px 9px;font-size:11px;font-weight:900;white-space:nowrap;background:linear-gradient(135deg,#fef3c7,#fce7f3);color:#9d174d;border:1.5px solid #f9a8d4">🦫 Lv.1</a>' +
    '<button type="button" id="zxDailyTaskBtn" onclick="ZXCreative.openCheckinModal()" style="flex:0 0 auto;border-radius:999px;padding:4px 9px;font-size:11px;font-weight:900;white-space:nowrap;background:linear-gradient(135deg,#fffbeb,#fef3c7);color:#b45309;border:1.5px solid #f59e0b;cursor:pointer">🔥 打卡 ' + Math.min(3, st.mods.length) + '/3</button>' +
    '<button type="button" id="zxMuseumBtn" onclick="ZXCreative.openMuseumModal()" style="flex:0 0 auto;border-radius:999px;padding:4px 9px;font-size:11px;font-weight:800;white-space:nowrap;background:#fdf2f8;color:#be185d;border:1px solid #fbcfe8;cursor:pointer">🏛 馆(' + mCnt + ')</button>' +
    '<button type="button" id="zxCreativeMuteBtn" onclick="ZXCreative.toggleMute()" title="开关音效" style="flex:0 0 auto;border-radius:999px;padding:4px 8px;font-size:11.5px;font-weight:800;white-space:nowrap;background:#fff;color:#334155;border:1px solid #e2e8f0;cursor:pointer">' +
    (muted ? '🔇' : '🔊') + '</button>';

    var host = document.querySelector('.bb-shell,.pb-shell,.gk-shell,.sl-shell,.sb-shell,.dt-shell,.duo-app,.qb-app');
    if (host && host.firstChild) {
      // 统一封装为「永久吸顶固定头部区」：包含 8 大模块栏 + 本模块主导航条（截图红框全部固定不随页面滚动）
      var stickyWrap = document.createElement('div');
      stickyWrap.id = 'zxStickyHeaderWrap';
      stickyWrap.style.cssText = 'position:sticky;top:52px;z-index:30;padding:4px 0 6px;margin-bottom:10px;background:rgba(255,248,252,.92);backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px);border-radius:0 0 22px 22px';
      stickyWrap.appendChild(bar);
      var modNav = host.querySelector(':scope > .qb-header, :scope > .bb-nav, :scope > .pb-nav, :scope > .gk-nav, :scope > .sl-nav, :scope > .sb-nav, :scope > .dt-nav');
      if (modNav) {
        modNav.style.marginBottom = '6px';
        stickyWrap.appendChild(modNav);
      }
      // 科学实验台同时固定学科分类与 12 项实验快捷胶囊栏
      var slCats = host.querySelector(':scope > .sl-cats');
      var slTabs = host.querySelector(':scope > .sl-tabs');
      if (slCats) { slCats.style.marginBottom = '6px'; slCats.style.paddingRight = '8px'; stickyWrap.appendChild(slCats); }
      if (slTabs) { slTabs.style.marginBottom = '2px'; stickyWrap.appendChild(slTabs); }
      host.insertBefore(stickyWrap, host.firstChild);
    }
    // 自动将横向应用导航栏居中定位到当前选中项（如咕卡捏捏、科学实验、魔法绘本、梦想小镇）
    setTimeout(function () {
      try {
        var actEl = bar.querySelector('.zx-bar-active');
        if (actEl && actEl.scrollIntoView) {
          actEl.scrollIntoView({ inline: 'center', block: 'nearest', behavior: 'instant' });
        }
      } catch (_) {}
    }, 60);
    if (!isEmbed) mountProVisualAndAiBuddy();
    fetch('/api/zhixu/creative/pet-sync').then(function (r) { return r.json(); }).then(function (d) {
      if (d && d.ok) updatePetBadge(d.pet_level || 1, d.pet_xp || 0);
    }).catch(function () {
      try {
        var sv = JSON.parse(localStorage.getItem('zx_pet_sync_v1') || 'null');
        if (sv) updatePetBadge(sv.lv || 1, sv.xp || 0);
      } catch (_) {}
    });
    // 每日首次上线温柔引导领取免费转盘与连签礼包
    try {
      var ck = getCheckinState();
      if (ck.lastDay !== todayKey() && !sessionStorage.getItem('zx_greeted_today')) {
        sessionStorage.setItem('zx_greeted_today', '1');
        setTimeout(function () {
          toast('🎁 欢迎回来！点顶部「🔥 打卡」领取今日签到 +10 积分与免费幸运转盘！');
        }, 1600);
      }
    } catch (_) {}
  }

  // ===== 全站高颜值极光皮肤 + 悬浮「🤖 知序小豆 AI 创意精灵」 =====
  function setSkin(skin) {
    try { localStorage.setItem('zx_creative_skin_v1', skin); } catch (_) {}
    var bgs = {
      sakura: 'radial-gradient(circle at 12% 10%,rgba(251,207,232,.46),transparent 40%),radial-gradient(circle at 88% 12%,rgba(221,214,254,.44),transparent 42%),radial-gradient(circle at 50% 92%,rgba(254,243,199,.45),transparent 46%),#fff9fb',
      sky: 'radial-gradient(circle at 15% 10%,rgba(186,230,253,.52),transparent 42%),radial-gradient(circle at 85% 18%,rgba(199,210,254,.44),transparent 42%),radial-gradient(circle at 50% 90%,rgba(224,242,254,.5),transparent 46%),#f4faff',
      matcha: 'radial-gradient(circle at 14% 12%,rgba(187,247,208,.48),transparent 42%),radial-gradient(circle at 86% 16%,rgba(254,240,138,.38),transparent 42%),radial-gradient(circle at 50% 90%,rgba(236,253,245,.5),transparent 46%),#f6fdf8',
      star: 'radial-gradient(circle at 15% 10%,rgba(139,92,246,.32),transparent 40%),radial-gradient(circle at 85% 15%,rgba(236,72,153,.26),transparent 40%),linear-gradient(145deg,#1e1b4b,#312e81 55%,#1e293b)'
    };
    var host = document.querySelector('.bb-shell,.pb-shell,.gk-shell,.sl-shell,.sb-shell,.dt-shell');
    if (host) {
      host.style.background = bgs[skin] || bgs.sakura;
      host.style.borderRadius = '32px';
      host.style.padding = '16px 18px 44px';
      host.style.transition = 'background .45s ease';
    }
    sfx('sparkle');
  }

  function mountProVisualAndAiBuddy() {
    if (!document.getElementById('zxCreativeProStyle')) {
      var st = document.createElement('style');
      st.id = 'zxCreativeProStyle';
      st.textContent =
        'html,body,.main-area,.content{overflow-x:clip!important}' +
        '#zxCreativeQuickBar::-webkit-scrollbar{display:none}' +
        '.bb-nav,.pb-nav,.gk-nav,.sl-nav,.sb-nav,.dt-nav{background:rgba(255,255,255,.88)!important;backdrop-filter:blur(18px);border:2px solid rgba(255,255,255,.95)!important;box-shadow:0 14px 36px rgba(139,92,246,.10),0 2px 8px rgba(15,23,42,.04)!important}' +
        '.pb-card,.dt-upg-card,.sl-ctrl-card{background:rgba(255,255,255,.92)!important;backdrop-filter:blur(14px);border:1.5px solid rgba(255,255,255,.95)!important}' +
        '.btn{transition:transform .16s cubic-bezier(.34,1.56,.64,1),box-shadow .16s!important}' +
        '.btn:hover{transform:translateY(-2px)}' +
        '.zx-ai-fab{display:inline-flex;align-items:center;gap:7px;border:2px solid #fff;border-radius:999px;padding:8px 15px 8px 11px;background:linear-gradient(135deg,#ec4899,#8b5cf6 60%,#38bdf8);color:#fff;font-size:13px;font-weight:900;cursor:pointer;box-shadow:0 10px 26px rgba(139,92,246,.35)}' +
        '.zx-ai-panel{position:fixed;right:20px;bottom:84px;z-index:2410;width:min(340px,90vw);background:rgba(255,255,255,.97);backdrop-filter:blur(18px);border:2px solid #fbcfe8;border-radius:26px;padding:16px;box-shadow:0 24px 56px rgba(45,36,56,.22);display:none}' +
        '.zx-ai-panel.show{display:block}' +
        '.zx-ai-chip{border:1px solid #e9d5ff;background:#faf5ff;color:#6b21a8;border-radius:999px;padding:4px 10px;font-size:11.5px;font-weight:800;cursor:pointer}';
      document.head.appendChild(st);
    }
    var savedSkin = 'sakura';
    try { savedSkin = localStorage.getItem('zx_creative_skin_v1') || 'sakura'; } catch (_) {}
    setSkin(savedSkin);

    if (document.getElementById('zxAiFab')) return;
    document.body.classList.add('zx-has-creative-ai'); // 创意/多邻国页与全局「知序小豆」合并去重，只保留一个自动贴边隐藏的 AI 入口
    var path = location.pathname || '';
    var modMap = {
      'duolingo': { name: '知序多邻国英语', tips: ['教我快速记住今天的新单词', '怎么练好自然拼读发音？', '出 1 道趣味英语小测验考考我'] },
      'quiet-book': { name: '3D 互动安静书', tips: ['帮我构思一个有趣的安静书故事', '推荐一套超好看的贴纸搭配', '用英语夸夸我的安静书作品'] },
      'perler-beads': { name: '3D 立体拼豆工坊', tips: ['帮我推荐一个好看的配色方案', '拼豆怎么拼出立体感？', '给我一个创意图案灵感'] },
      'guka-squishy': { name: '奶油胶咕卡工坊', tips: ['帮我设计一个网红爆款咕卡搭配', '奶油胶怎么挤出花边更好看？', '夸夸我今天的创意作品'] },
      'beatbox': { name: '萌宠节奏盒子', tips: ['教我怎么搭配出超燃电音节奏', '国风古筝配什么鼓点好听？', '给我一个小音乐家灵感'] },
      'science-lab': { name: '3D 科学实验台', tips: ['为什么天空是蓝色的？', '彩虹为什么有七种颜色？', '火箭是怎么飞上太空的？'] },
      'story-book': { name: 'AI 魔法冒险绘本', tips: ['帮我想一个超酷的故事转折！', '给我的魔法伙伴起个响亮外号', '怎么让故事结尾更感人？'] },
      'dream-town': { name: '梦想小镇财商', tips: ['教我快速口算找零的小技巧！', '什么是营业额和净利润？', '小店怎么经营赚更多金币？'] }
    };
    var curKey = Object.keys(modMap).find(function (k) { return path.indexOf(k) !== -1; }) || 'perler-beads';
    var curMod = modMap[curKey];

    var fab = document.createElement('button');
    fab.type = 'button'; fab.id = 'zxAiFab'; fab.className = 'zx-ai-fab';
    fab.innerHTML = '<span style="font-size:18px">🤖</span><span>知序小豆 AI</span>';
    fab.onclick = function () {
      var pn = document.getElementById('zxAiPanel');
      if (pn) { pn.classList.toggle('show'); sfx('sparkle'); }
    };
    var dock = document.getElementById('zxFloatDock');
    if (dock) {
      var row = document.createElement('div');
      row.className = 'zx-dock-row';
      row.appendChild(fab);
      dock.appendChild(row);
    } else {
      fab.style.cssText = 'position:fixed;right:16px;bottom:20px;z-index:2400';
      document.body.appendChild(fab);
    }

    var pn = document.createElement('div');
    pn.id = 'zxAiPanel'; pn.className = 'zx-ai-panel';
    pn.innerHTML =
      '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">' +
        '<div style="font-weight:900;color:#4c1d95;font-size:14px">🤖 知序小豆 · AI 创意精灵</div>' +
        '<div style="display:flex;gap:5px;align-items:center">' +
          '<a href="/zhixu/ai-assistant" style="font-size:11px;font-weight:800;color:#2563eb;text-decoration:none;background:#eff6ff;padding:2px 8px;border-radius:999px">🎙 全屏语音</a>' +
          '<button type="button" onclick="ZXCreative.toggleCmdFab()" style="border:0;background:#f1f5f9;color:#475569;border-radius:999px;padding:2px 8px;font-size:11px;font-weight:800;cursor:pointer" title="显示或隐藏快捷直达按钮">🔍 直达开关</button>' +
          '<button type="button" onclick="document.getElementById(\'zxAiPanel\').classList.remove(\'show\')" style="border:0;background:#f3e8ff;color:#6b21a8;border-radius:999px;padding:2px 9px;font-size:11px;font-weight:900;cursor:pointer">收起</button>' +
        '</div>' +
      '</div>' +
      '<div id="zxAiReply" style="font-size:12.5px;line-height:1.65;color:#334155;background:#fdf4ff;border:1px solid #f3e8ff;border-radius:16px;padding:10px 12px;margin-bottom:10px;min-height:54px">嗨小创作者！我正在「' + curMod.name + '」陪你玩，点下方灵感或直接问我任何问题哦～ ✨</div>' +
      '<div style="display:flex;flex-wrap:wrap;gap:5px;margin-bottom:10px">' +
        curMod.tips.map(function (t) { return '<button type="button" class="zx-ai-chip" onclick="ZXCreative.askAi(\'' + t + '\',\'' + curMod.name + '\')">✨ ' + t + '</button>'; }).join('') +
      '</div>' +
      '<div style="display:flex;gap:6px">' +
        '<input id="zxAiInp" class="form-control form-control-sm rounded-pill" placeholder="问小豆任何创意或科学问题…" onkeydown="if(event.key===\'Enter\')ZXCreative.askAi(this.value,\'' + curMod.name + '\')">' +
        '<button type="button" class="btn btn-sm rounded-pill px-3 fw-bold text-white" style="background:linear-gradient(135deg,#ec4899,#8b5cf6);white-space:nowrap" onclick="ZXCreative.askAi(document.getElementById(\'zxAiInp\').value,\'' + curMod.name + '\')">发送</button>' +
      '</div>';
    document.body.appendChild(pn);
    if (!document.getElementById('zxBackTopBtn')) {
      var bt = document.createElement('button');
      bt.id = 'zxBackTopBtn'; bt.type = 'button'; bt.title = '一键回到顶部'; bt.textContent = '⬆️';
      bt.style.cssText = 'position:fixed;right:24px;bottom:146px;z-index:2390;width:40px;height:40px;border-radius:50%;border:2px solid #fff;background:rgba(255,255,255,.92);box-shadow:0 8px 20px rgba(15,23,42,.16);cursor:pointer;display:none;font-size:17px';
      bt.onclick = function () { window.scrollTo({ top: 0, behavior: 'smooth' }); sfx('pop'); };
      document.body.appendChild(bt);
      window.addEventListener('scroll', function () { bt.style.display = window.scrollY > 280 ? 'block' : 'none'; }, { passive: true });
    }
  }

  function localSmartReply(q, modName) {
    var s = String(q || '');
    if (/配色|颜色|好看|搭配/.test(s)) return '🎨 配色秘诀：主色占 70%（如奶油白或浅粉），点缀色占 30%（如暖金黄或晴空蓝），再用深色勾出眼睛和轮廓，作品瞬间高级！';
    if (/立体|拼豆|怎么拼/.test(s)) return '🧩 拼豆技巧：先开启「🎯 编号填色」或「🪞 对称画笔」拼出外轮廓，再填内部颜色，最后点「🔥 蒸汽熨斗」立刻变 3D 挂件！';
    if (/蓝|天空/.test(s)) return '🌤️ 阳光里的蓝光波长短，最容易被空气分子向四面八方散射开，所以我们抬头看到的天空是蔚蓝色的哦！';
    if (/彩虹|七种/.test(s)) return '🌈 雨后空气中的小水滴就像无数微型三棱镜，把太阳白光折射色散成红、橙、黄、绿、蓝、靛、紫七种颜色！';
    if (/火箭|太空/.test(s)) return '🚀 火箭利用牛顿第三定律（反作用力）：向下高速喷出炽热燃气，就能产生巨大向上的推力冲出地球引力！';
    if (/口算|找零|利润|营业额/.test(s)) return '🧮 巧算秘诀：找零用「凑十法/拆十法」，比如 50-18，先算 50-10=40，再算 40-8=32！净利润 = 总营收 − 原料成本哦！';
    if (/节奏|鼓点|古筝|电音/.test(s)) return '🎵 编曲公式：先给 1 号萌宠戴「🥁 动感底鼓」，2 号戴「🎸 弹跳贝斯」打好地基，再叠 2 个旋律帽子就超燃！';
    if (/故事|开头|转折|结尾/.test(s)) return '📖 魔法故事公式：主角遇到一个小难题 → 神奇伙伴带来意想不到的道具 → 勇敢合作化解危机并收获成长！';
    return '✨ 小豆觉得「' + s + '」超有想法！大胆动手试试看，完成后点保存自动收藏进你的「🏛 创意博物馆」还能给 AI 萌宠加经验哦！';
  }
  function askAi(q, modName) {
    q = String(q || '').trim();
    if (!q) return;
    var inp = document.getElementById('zxAiInp');
    if (inp) inp.value = '';
    var box = document.getElementById('zxAiReply');
    var fallback = localSmartReply(q, modName);
    if (box) box.textContent = fallback;
    sfx('pop');
    fetch('/api/zhixu/creative/ai-assist', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode: (modName || '').indexOf('科学') !== -1 ? 'science' : 'coach', module: modName || '创意工坊', prompt: q })
    }).then(function (r) { return r.json(); }).then(function (d) {
      var ans = (d && d.ok && d.ai && d.reply) ? d.reply : fallback;
      if (box) box.textContent = ans;
      speak(ans);
    }).catch(function () {
      speak(fallback);
    });
  }
  function exportWeeklyPoster() {
    var ck = getCheckinState(), st = getDailyState(), logs = getCheckinLogs();
    var col = [];
    try { col = JSON.parse(localStorage.getItem('zx_blindbox_collection_v1') || '[]'); } catch (_) {}
    var totalDays = Object.keys(logs).length || 1;
    var rk = getCreatorRank((st.mods || []).length * 30, ck.streak);
    var w = window.open('', '_blank', 'width=760,height=860');
    if (!w) { toast('请允许浏览器弹出窗口以查看荣誉海报！'); return; }
    w.document.write('<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>知序 AI 全能小创作者成长荣誉海报</title></head>' +
      '<body style="margin:0;padding:28px;background:linear-gradient(135deg,#fffbeb,#fdf2f8,#eff6ff);font-family:sans-serif;text-align:center">' +
      '<div style="max-width:640px;margin:0 auto;background:#fff;border:6px double #f59e0b;border-radius:28px;padding:30px;box-shadow:0 20px 50px rgba(0,0,0,.12)">' +
        '<div style="font-size:54px">🏆</div>' +
        '<h1 style="margin:8px 0;color:#92400e">知序 AI · 每日打卡成长荣誉海报</h1>' +
        '<div style="display:inline-block;padding:5px 16px;border-radius:999px;background:#fef3c7;color:' + rk.col + ';font-weight:900;font-size:15px">' + rk.icon + ' ' + rk.name + '</div>' +
        '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:22px 0">' +
          '<div style="background:#fffbeb;border-radius:16px;padding:14px"><div style="font-size:12px;color:#64748b">连续打卡</div><strong style="font-size:26px;color:#d97706">🔥 ' + ck.streak + ' 天</strong></div>' +
          '<div style="background:#ecfdf5;border-radius:16px;padding:14px"><div style="font-size:12px;color:#64748b">累计记录天数</div><strong style="font-size:26px;color:#059669">📅 ' + totalDays + ' 天</strong></div>' +
          '<div style="background:#fdf2f8;border-radius:16px;padding:14px"><div style="font-size:12px;color:#64748b">稀有盲盒藏品</div><strong style="font-size:26px;color:#db2777">🎁 ' + col.length + '/8</strong></div>' +
        '</div>' +
        '<div style="background:#f8fafc;border-radius:16px;padding:14px;text-align:left;font-size:13px;color:#334155;line-height:1.8">' +
          '<strong>🎁 已收集稀有宠物配饰：</strong>' + (col.length ? col.join('、') : '今日开启盲盒即可收集！') + '<br>' +
          '<strong>📅 生成日期：</strong>' + isoDayKey() +
        '</div>' +
        '<button onclick="window.print()" style="margin-top:20px;border:0;border-radius:999px;padding:11px 28px;background:linear-gradient(135deg,#f59e0b,#ec4899);color:#fff;font-size:15px;font-weight:900;cursor:pointer">🖨 打印 / 保存荣誉海报</button>' +
      '</div></body></html>');
    w.document.close();
  }
  function openDailyMysteryBox() {
    var td = isoDayKey();
    var col = [];
    try { col = JSON.parse(localStorage.getItem('zx_blindbox_collection_v1') || '[]'); } catch (_) {}
    if (localStorage.getItem('zx_blindbox_day_v1') === td) {
      toast('🎁 今日神秘盲盒已开启！已集齐 ' + col.length + ' / 8 款稀有宠物配饰，明天再来拆新盲盒吧！');
      return;
    }
    var pool = ['🌈 彩虹天使翅膀', '👑 黄金王者皇冠', '🚀 星际宇航头盔', '🦄 梦幻独角兽角', '🎸 闪耀摇滚吉他', '🪄 魔法星光权杖', '🧸 奶油草莓泰迪', '💎 传奇钻石徽章'];
    var remain = pool.filter(function (x) { return col.indexOf(x) === -1; });
    var pick = (remain.length ? remain : pool)[Math.floor(Math.random() * (remain.length ? remain.length : pool.length))];
    if (col.indexOf(pick) === -1) col.push(pick);
    try {
      localStorage.setItem('zx_blindbox_day_v1', td);
      localStorage.setItem('zx_blindbox_collection_v1', JSON.stringify(col));
    } catch (_) {}
    recordCheckinLog('每日盲盒', '拆出稀有配饰：' + pick, 15);
    reward('daily_mystery_box', 15, '🎁 拆出限定稀有配饰【' + pick + '】！(已收集 ' + col.length + '/8)');
    speak('哇塞！你拆出了稀有配饰' + pick + '！');
  }
  function toggleCmdFab() {
    var hidden = document.body.classList.toggle('zx-hide-cmd-fab');
    try { localStorage.setItem('zx_hide_cmd_fab', hidden ? '1' : '0'); } catch (_) {}
    toast(hidden ? '🙈 已隐藏「快捷直达」按钮（仍可按 Ctrl+K 呼出）' : '🔍 已恢复显示「快捷直达」按钮');
  }
  // ===== ☁️ 跨设备云端同步 + 🎟️ 学玩时长券 + 👨‍👩‍👧 家长日报 + 🌟 班级作品广场 =====
  function getPlayCredits() {
    try { return Math.max(0, parseInt(localStorage.getItem('zx_play_credits_min') || '15', 10) || 15); } catch (_) { return 15; }
  }
  function addPlayCredits(mins, silent) {
    var next = Math.min(180, getPlayCredits() + (mins || 15));
    try { localStorage.setItem('zx_play_credits_min', String(next)); } catch (_) {}
    if (!silent) toast('🎟️ 学玩奖励：获得 +' + (mins || 15) + ' 分钟创意娱乐时长券（当前共 ' + next + ' 分钟）！');
    scheduleCloudPush();
  }
  var _cloudPushTimer = null;
  function scheduleCloudPush() {
    clearTimeout(_cloudPushTimer);
    _cloudPushTimer = setTimeout(cloudPush, 1200);
  }
  function cloudPush(claimCheers) {
    try {
      var dl = {}, av = null, vv = null, sp = null, slp = null, bb = [];
      try { dl = JSON.parse(localStorage.getItem('zhixu_duo_v2') || '{}') || {}; } catch (_) {}
      try { bb = JSON.parse(localStorage.getItem('zx_blindbox_collection_v1') || '[]') || []; } catch (_) {}
      try { av = JSON.parse(localStorage.getItem('zx_duo_zoe_avatar_v3') || 'null'); } catch (_) {}
      try { vv = JSON.parse(localStorage.getItem('zx_duo_vivid_v1') || 'null'); } catch (_) {}
      try { sp = JSON.parse(localStorage.getItem('zx_duo_ski_puzzle_v1') || 'null'); } catch (_) {}
      try { slp = JSON.parse(localStorage.getItem('zhixu_sl_passport_v2') || 'null'); } catch (_) {}
      var csrfMeta = document.querySelector('meta[name="csrf-token"]');
      var csrf = csrfMeta ? (csrfMeta.getAttribute('content') || '') : '';
      fetch('/api/zhixu/creative/cloud-sync', {
        method: 'POST',
        headers: Object.assign({ 'Content-Type': 'application/json' }, csrf ? { 'X-CSRF-Token': csrf } : {}),
        body: JSON.stringify({
          checkin_logs: getCheckinLogs(),
          daily_checkin: getCheckinState(),
          blindbox: bb,
          duolingo: { xp: dl.xp || 0, streak: dl.streak || 1, gems: dl.gems || 120, done: dl.done || [], mastered: dl.mastered || [] },
          duo_avatar: av,
          duo_vivid: vv,
          duo_ski_puzzle: sp,
          science_passport: slp,
          play_credits_min: getPlayCredits(),
          claim_cheers: !!claimCheers
        })
      }).catch(function () {});
    } catch (_) {}
  }
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'hidden') cloudPush(false);
  });
  function cloudPull() {
    fetch('/api/zhixu/creative/cloud-sync').then(function (r) { return r.json(); }).then(function (d) {
      if (!d || !d.ok) return;
      var cl = d.cloud || {};
      if (cl.checkin_logs && typeof cl.checkin_logs === 'object') {
        var localLogs = getCheckinLogs();
        Object.keys(cl.checkin_logs).forEach(function (dk) {
          if (!localLogs[dk] || (cl.checkin_logs[dk] || []).length > (localLogs[dk] || []).length) {
            localLogs[dk] = cl.checkin_logs[dk];
          }
        });
        try { localStorage.setItem('zx_checkin_time_log_v1', JSON.stringify(localLogs)); } catch (_) {}
      }
      if (Array.isArray(cl.blindbox) && cl.blindbox.length) {
        var locBb = [];
        try { locBb = JSON.parse(localStorage.getItem('zx_blindbox_collection_v1') || '[]') || []; } catch (_) {}
        cl.blindbox.forEach(function (x) { if (locBb.indexOf(x) === -1) locBb.push(x); });
        try { localStorage.setItem('zx_blindbox_collection_v1', JSON.stringify(locBb)); } catch (_) {}
      }
      // 合并三端多邻国核心进度、拽姐/绿鸟造型、3x3 拼图与科学实验护照
      if (cl.duolingo && typeof cl.duolingo === 'object') {
        try {
          var ldl = JSON.parse(localStorage.getItem('zhixu_duo_v2') || '{}') || {};
          ldl.xp = Math.max(Number(ldl.xp || 0), Number(cl.duolingo.xp || 0));
          ldl.streak = Math.max(Number(ldl.streak || 1), Number(cl.duolingo.streak || 1));
          ldl.gems = Math.max(Number(ldl.gems || 120), Number(cl.duolingo.gems || 120));
          if (Array.isArray(cl.duolingo.done)) {
            ldl.done = Array.from(new Set((ldl.done || []).concat(cl.duolingo.done)));
          }
          if (Array.isArray(cl.duolingo.mastered)) {
            ldl.mastered = Array.from(new Set((ldl.mastered || []).concat(cl.duolingo.mastered)));
          }
          localStorage.setItem('zhixu_duo_v2', JSON.stringify(ldl));
        } catch (_) {}
      }
      if (cl.duo_avatar && typeof cl.duo_avatar === 'object' && cl.duo_avatar.mode) {
        try {
          if (!localStorage.getItem('zx_duo_zoe_avatar_v3')) {
            localStorage.setItem('zx_duo_zoe_avatar_v3', JSON.stringify(cl.duo_avatar));
            if (window.ZXDuoCast && ZXDuoCast.refreshTopAvatar) ZXDuoCast.refreshTopAvatar();
          }
        } catch (_) {}
      }
      if (Array.isArray(cl.duo_ski_puzzle) && cl.duo_ski_puzzle.length) {
        try {
          var lsp = JSON.parse(localStorage.getItem('zx_duo_ski_puzzle_v1') || '[]') || [];
          var msp = Array.from(new Set(lsp.concat(cl.duo_ski_puzzle)));
          localStorage.setItem('zx_duo_ski_puzzle_v1', JSON.stringify(msp));
        } catch (_) {}
      }
      if (Array.isArray(cl.science_passport) && cl.science_passport.length) {
        try {
          var lsl = JSON.parse(localStorage.getItem('zhixu_sl_passport_v2') || '[]') || [];
          localStorage.setItem('zhixu_sl_passport_v2', JSON.stringify(Array.from(new Set(lsl.concat(cl.science_passport)))));
        } catch (_) {}
      }
      if (cl.play_credits_min) {
        try { localStorage.setItem('zx_play_credits_min', String(Math.max(getPlayCredits(), cl.play_credits_min))); } catch (_) {}
      }
      if (Array.isArray(d.unclaimed_cheers) && d.unclaimed_cheers.length) {
        var ch = d.unclaimed_cheers[d.unclaimed_cheers.length - 1];
        addPlayCredits(ch.bonus_minutes || 15, true);
        setTimeout(function () {
          fireworks();
          toast('🌟 收到来自【' + ch.parent_name + '】的小红花鼓励：“' + ch.message + '” (+' + (ch.bonus_gems || 30) + '💎 · +' + (ch.bonus_minutes || 15) + '分钟创意时长！)');
          speak('太开心啦！收到爸爸妈妈发来的小红花鼓励！');
          cloudPush(true);
        }, 1200);
      }
    }).catch(function () {});
  }
  function openParentReportModal() {
    var old = document.getElementById('zxParentReportModal'); if (old) old.remove();
    var m = document.createElement('div');
    m.id = 'zxParentReportModal';
    m.style.cssText = 'position:fixed;inset:0;z-index:2780;background:rgba(15,23,42,.68);backdrop-filter:blur(6px);display:flex;align-items:center;justify-content:center;padding:16px';
    m.onclick = function (e) { if (e.target === m) m.remove(); };
    m.innerHTML = '<div style="background:#fffdf9;border-radius:26px;max-width:580px;width:100%;max-height:88vh;overflow-y:auto;padding:22px 24px;box-shadow:0 28px 64px rgba(0,0,0,.35);border:2px solid #86efac"><div style="text-align:center;padding:24px;color:#64748b">⏳ 正在同步跨端云端成长日报…</div></div>';
    document.body.appendChild(m);
    cloudPush();
    fetch('/api/zhixu/creative/parent-report').then(function (r) { return r.json(); }).then(function (d) {
      if (!d || !d.ok) return;
      var tl = (d.today_logs || []).length
        ? d.today_logs.map(function (x) { return '<div style="padding:6px 10px;border-radius:10px;background:#fff;border:1px solid #e2e8f0;font-size:12px">🕒 <strong>' + x.time + '</strong> · ' + x.mod + '（' + x.detail + '）</div>'; }).join('')
        : '<div style="font-size:12px;color:#94a3b8;text-align:center;padding:8px">今天还没有打卡时间记录，完成任意学习或签到立刻同步到这里！</div>';
      m.firstChild.innerHTML =
        '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">' +
          '<div><h4 style="margin:0;font-weight:900;color:#166534">👨‍👩‍👧 家长端 · 每日成长报告与一键激励</h4><div style="font-size:12px;color:#64748b">孩子：<strong>' + d.student_name + '</strong> · ☁️ 手机/平板/电脑云端实时互通</div></div>' +
          '<button type="button" onclick="document.getElementById(\'zxParentReportModal\').remove()" style="border:1px solid #cbd5e1;background:#fff;border-radius:999px;padding:5px 14px;font-weight:800;cursor:pointer">关闭</button>' +
        '</div>' +
        '<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-bottom:12px;text-align:center">' +
          '<div style="background:#fffbeb;border-radius:14px;padding:10px"><div style="font-size:11px;color:#64748b">连续打卡</div><strong style="font-size:18px;color:#d97706">🔥 ' + d.streak + '天</strong></div>' +
          '<div style="background:#eff6ff;border-radius:14px;padding:10px"><div style="font-size:11px;color:#64748b">英语经验</div><strong style="font-size:18px;color:#2563eb">⚡ ' + ((d.duolingo && d.duolingo.xp) || 0) + '</strong></div>' +
          '<div style="background:#fdf2f8;border-radius:14px;padding:10px"><div style="font-size:11px;color:#64748b">稀有盲盒</div><strong style="font-size:18px;color:#db2777">🎁 ' + (d.blindbox || []).length + '/8</strong></div>' +
          '<div style="background:#ecfdf5;border-radius:14px;padding:10px"><div style="font-size:11px;color:#64748b">创意时长券</div><strong style="font-size:18px;color:#059669">🎟️ ' + (d.play_credits_min || 15) + '分</strong></div>' +
        '</div>' +
        '<div style="font-size:12.5px;font-weight:900;color:#334155;margin-bottom:6px">📅 今日精确打卡时间线 (' + d.today + ')</div>' +
        '<div style="display:flex;flex-direction:column;gap:5px;max-height:140px;overflow-y:auto;margin-bottom:14px">' + tl + '</div>' +
        '<div style="background:#f0fdf4;border:1.5px solid #86efac;border-radius:18px;padding:14px">' +
          '<div style="font-size:13px;font-weight:900;color:#166534;margin-bottom:8px">🌟 家长一键发送小红花鼓励（孩子打开即弹出烟花与奖励！）</div>' +
          '<div style="display:flex;gap:8px">' +
            '<input id="zxParentCheerMsg" class="form-control form-control-sm rounded-pill" value="宝贝今天坚持打卡太棒啦！奖励你 30 蓝宝石和 15 分钟创意时间！" placeholder="写一句给孩子的夸奖…">' +
            '<button type="button" onclick="ZXCreative.sendParentCheer()" style="border:0;border-radius:999px;padding:6px 16px;background:linear-gradient(135deg,#f59e0b,#ec4899);color:#fff;font-size:12.5px;font-weight:900;white-space:nowrap;cursor:pointer">🌟 发小红花</button>' +
          '</div></div>';
    }).catch(function () {});
  }
  function sendParentCheer() {
    var inp = document.getElementById('zxParentCheerMsg');
    var msg = (inp && inp.value.trim()) || '宝贝今天表现超棒！爸爸妈妈为你骄傲！';
    fetch('/api/zhixu/creative/parent-cheer', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: msg, bonus_gems: 30, bonus_minutes: 15 })
    }).then(function (r) { return r.json(); }).then(function (d) {
      if (d && d.ok) {
        addPlayCredits(15, true);
        sfx('win'); fireworks();
        toast('🌟 家长小红花已发送！孩子端将收到烟花鼓励 +30💎 +15分钟创意时长！');
        var m = document.getElementById('zxParentReportModal'); if (m) m.remove();
      }
    }).catch(function () {});
  }
  function publishMuseumWorkToPlaza(idx) {
    var list = [];
    try { list = JSON.parse(localStorage.getItem('zx_creative_museum_v1') || '[]') || []; } catch (_) {}
    var it = list[idx];
    if (!it || !it.img) return;
    fetch('/api/zhixu/creative/plaza/publish', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mod: it.mod, title: it.title, img: it.img })
    }).then(function (r) { return r.json(); }).then(function (d) {
      if (d && d.ok) {
        sfx('win'); fireworks();
        toast('🚀 作品《' + it.title + '》已发布到班级/全校点赞广场！快去看看吧！');
        openPlazaModal();
      } else {
        toast('发布失败，请换一张较小的作品重试～');
      }
    }).catch(function () {});
  }
  function openPlazaModal() {
    var old = document.getElementById('zxPlazaModal'); if (old) old.remove();
    var m = document.createElement('div');
    m.id = 'zxPlazaModal';
    m.style.cssText = 'position:fixed;inset:0;z-index:2790;background:rgba(15,23,42,.68);backdrop-filter:blur(6px);display:flex;align-items:center;justify-content:center;padding:16px';
    m.onclick = function (e) { if (e.target === m) m.remove(); };
    m.innerHTML = '<div style="background:#fffdf9;border-radius:26px;max-width:840px;width:100%;max-height:88vh;overflow-y:auto;padding:22px 24px;box-shadow:0 28px 64px rgba(0,0,0,.35);border:2px solid #bae6fd"><div style="text-align:center;padding:28px;color:#64748b">⏳ 正在加载班级/全校创意作品广场…</div></div>';
    document.body.appendChild(m);
    fetch('/api/zhixu/creative/plaza').then(function (r) { return r.json(); }).then(function (d) {
      var items = (d && d.items) || [];
      var grid = items.length ? items.map(function (w) {
        return '<div style="background:#fff;border:1.5px solid #e2e8f0;border-radius:18px;overflow:hidden;box-shadow:0 6px 16px rgba(15,23,42,.07)">' +
          '<img src="' + w.img + '" style="width:100%;height:145px;object-fit:contain;background:#f8fafc;display:block">' +
          '<div style="padding:10px 12px"><div style="font-size:13px;font-weight:900;color:#0f172a">' + w.title + '</div>' +
          '<div style="font-size:11px;color:#64748b;margin:2px 0 8px">👤 ' + w.author + ' · ' + w.mod + ' · ' + w.at + '</div>' +
          '<button type="button" id="zxLikeBtn_' + w.id + '" onclick="ZXCreative.likePlazaWork(\'' + w.id + '\')" style="border:1px solid #fbcfe8;background:#fdf2f8;color:#db2777;border-radius:999px;padding:3px 12px;font-size:12px;font-weight:900;cursor:pointer">❤️ 点赞 (' + (w.likes || 1) + ')</button>' +
          '</div></div>';
      }).join('') : '<div style="grid-column:1/-1;text-align:center;padding:36px;color:#64748b;font-weight:700">🌟 广场虚位以待！在「🏛 博物馆」点击作品下方的「🚀 发到班级广场」，成为第一位人气小创作者吧！</div>';
      m.firstChild.innerHTML =
        '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">' +
          '<div><h4 style="margin:0;font-weight:900;color:#0f172a">🌟 班级/全校创意作品点赞广场</h4><div style="font-size:12px;color:#64748b">欣赏同学们的拼豆、咕卡、安静书与科学实验作品，互相点赞送花！</div></div>' +
          '<button type="button" onclick="document.getElementById(\'zxPlazaModal\').remove()" style="border:1px solid #cbd5e1;background:#fff;border-radius:999px;padding:5px 14px;font-weight:800;cursor:pointer">关闭</button>' +
        '</div>' +
        '<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(195px,1fr));gap:14px">' + grid + '</div>';
    }).catch(function () {});
  }
  function likePlazaWork(workId) {
    fetch('/api/zhixu/creative/plaza/' + encodeURIComponent(workId) + '/like', { method: 'POST' })
      .then(function (r) { return r.json(); }).then(function (d) {
        if (d && d.ok) {
          var b = document.getElementById('zxLikeBtn_' + workId);
          if (b) b.textContent = '❤️ 已赞 (' + d.likes + ')';
          sfx('coin');
        }
      }).catch(function () {});
  }
  // ===== ⚠️ 防乱来惩罚引擎：答错扣分 + 连续 3 次限制玩乐 + 仅限真实学习积分兑换解封 =====
  function getStrikes() {
    try { return parseInt(localStorage.getItem('zx_strike_count_v1') || '0', 10) || 0; } catch (_) { return 0; }
  }
  function isRestricted() {
    try { return localStorage.getItem('zx_restricted_until_redeem') === '1'; } catch (_) { return false; }
  }
  function showRestrictionOverlay(reasonText) {
    var old = document.getElementById('zxRestrictMask'); if (old) old.remove();
    var m = document.createElement('div');
    m.id = 'zxRestrictMask';
    m.style.cssText = 'position:fixed;inset:0;z-index:2950;background:rgba(15,23,42,.78);backdrop-filter:blur(8px);display:flex;align-items:center;justify-content:center;padding:16px';
    m.innerHTML =
      '<div style="background:#fffdf9;border:3px solid #f87171;border-radius:28px;max-width:460px;width:100%;padding:24px;text-align:center;box-shadow:0 28px 64px rgba(0,0,0,.45)">' +
        '<div style="font-size:56px">🛑🦉</div>' +
        '<h4 style="margin:8px 0;font-weight:900;color:#b91c1c">防乱来冷静保护已触发！</h4>' +
        '<p style="font-size:13.5px;color:#475569;line-height:1.7;margin-bottom:12px">' + (reasonText || '你刚刚连续答错或乱操作达到 3 次啦～ 为了养成认真思考的好习惯，创意玩乐已暂时锁定！') + '</p>' +
        '<div id="zxRestrictPtsInfo" style="background:#fffbeb;border:1.5px solid #fde68a;border-radius:14px;padding:10px;font-size:13px;font-weight:900;color:#92400e;margin-bottom:14px">⏳ 正在核验你的真实学习积分…（积分只能通过认真学习获得，不能手动增加）</div>' +
        '<div style="display:flex;flex-direction:column;gap:8px">' +
          '<button type="button" id="zxRedeemUnlockBtn" onclick="ZXCreative.redeemUnlock()" style="border:0;border-radius:999px;padding:11px 20px;background:linear-gradient(135deg,#f59e0b,#ec4899);color:#fff;font-size:14px;font-weight:900;cursor:pointer">💎 花费 10 学习积分兑换解封继续</button>' +
          '<a href="/zhixu/duolingo" onclick="try{localStorage.setItem(\'zx_strike_count_v1\',\'0\');}catch(_){}" style="text-decoration:none;border:2px solid #58cc02;border-radius:999px;padding:9px 20px;background:#f0fdf4;color:#15803d;font-size:13.5px;font-weight:900">🦉 积分不够？去知序多邻国认真答题赚积分 →</a>' +
        '</div>' +
      '</div>';
    document.body.appendChild(m);
    fetch('/api/zhixu/creative/pet-sync').then(function (r) { return r.json(); }).then(function (d) {
      var el = document.getElementById('zxRestrictPtsInfo');
      if (el && d && d.ok) {
        el.textContent = '🪙 你当前通过学习赚取的真实积分：' + (d.points || 0) + ' 分（解封需 10 分）';
      }
    }).catch(function () {});
  }
  function redeemUnlock() {
    var btn = document.getElementById('zxRedeemUnlockBtn');
    if (btn) { btn.disabled = true; btn.textContent = '⏳ 正在核验并扣除 10 学习积分…'; }
    fetch('/api/zhixu/creative/redeem-unlock', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ cost: 10 })
    }).then(function (r) { return r.json(); }).then(function (d) {
      if (d && d.ok && d.unlocked) {
        try {
          localStorage.setItem('zx_restricted_until_redeem', '0');
          localStorage.setItem('zx_strike_count_v1', '0');
        } catch (_) {}
        var m = document.getElementById('zxRestrictMask'); if (m) m.remove();
        sfx('coin');
        toast('✅ 已扣除 10 学习积分成功解封！接下来要认真思考，不要再乱点啦！');
      } else {
        if (btn) { btn.disabled = false; btn.textContent = '💎 花费 10 学习积分兑换解封继续'; }
        sfx('err');
        toast((d && d.error) || '学习积分不足，请先去认真学习赚取积分！');
      }
    }).catch(function () {
      if (btn) { btn.disabled = false; btn.textContent = '💎 花费 10 学习积分兑换解封继续'; }
    });
  }
  function penalize(moduleId, costPts, reason) {
    var pts = Math.max(1, Number(costPts) || 2);
    var strikes = getStrikes() + 1;
    try { localStorage.setItem('zx_strike_count_v1', String(strikes)); } catch (_) {}
    sfx('err');
    fetch('/api/zhixu/creative/penalty', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ module: moduleId || 'creative', points: pts, reason: reason || '' })
    }).catch(function () {});
    if (strikes >= 3) {
      try { localStorage.setItem('zx_restricted_until_redeem', '1'); } catch (_) {}
      showRestrictionOverlay((reason || '多次答错或乱操作') + '（已扣除 ' + pts + ' 学习积分，连续失误达 3 次触发限制！）');
    } else {
      toast('⚠️ ' + (reason || '答错/操作失误') + '：扣除 ' + pts + ' 学习积分！（连续失误 ' + strikes + '/3 次，满 3 次将限制玩乐）');
    }
  }
  function checkRestrictionOnBoot() {
    var path = location.pathname || '';
    // 创意娱乐馆启动时严格检查冷静限制（知序多邻国允许进入认真答题赚积分）
    if (isRestricted() && /\/zhixu\/(quiet-book|beatbox|perler-beads|guka-squishy|story-book|dream-town|science-lab)/i.test(path)) {
      setTimeout(function () { showRestrictionOverlay(); }, 350);
    }
  }
  // ===== 🖥️ 全屏沉浸工作台引擎（支持 8 大应用带零件/工具箱一起满屏，兼容桌面助手 & 浏览器 & ESC 退出） =====
  var _zxFsEl = null;
  var _zxFsOrigBg = '';
  function _ensureFsStyle() {
    if (document.getElementById('zxWsFsStyle')) return;
    var st = document.createElement('style');
    st.id = 'zxWsFsStyle';
    st.textContent = [
      'body.zx-ws-fs-lock{overflow:hidden!important}',
      'body.zx-ws-fs-lock #zxCmdFab{display:none!important}',
      '.zx-ws-fs-active{position:fixed!important;inset:0!important;z-index:9980!important;width:100vw!important;height:100vh!important;max-width:none!important;max-height:none!important;margin:0!important;border-radius:0!important;border:0!important;overflow-y:auto!important;overflow-x:hidden!important;padding:54px 20px 24px!important;box-sizing:border-box!important;background:var(--zx-fs-bg,#f8fafc)!important}',
      '.zx-ws-fs-active #zxCreativeTopDock,.zx-ws-fs-active .bb-nav,.zx-ws-fs-active .pb-nav,.zx-ws-fs-active .gk-nav,.zx-ws-fs-active .dt-nav,.zx-ws-fs-active .sb-nav,.zx-ws-fs-active .sl-nav{position:static!important;top:auto!important;margin-bottom:12px!important;z-index:auto!important}',
      '.zx-ws-fs-active#slSnapStudio,.zx-ws-fs-active#slCurlStudio{background:linear-gradient(180deg,#fffdf8,#f8fafc)!important}',
      '.zx-ws-fs-active#slSnapStudio #scPartsTray{max-height:calc(100vh - 340px)!important}',
      '.zx-ws-fs-active#slSnapStudio .sc-grid-wrap{grid-template-columns:1.45fr 1fr!important;gap:18px!important}',
      '.zx-ws-fs-active#slCurlStudio .sc-grid-wrap{grid-template-columns:1.55fr 1fr!important;gap:18px!important}',
      '.zx-ws-fs-active#duoApp{padding:48px 12px 12px!important;height:100vh!important;overflow:hidden!important}',
      '.zx-ws-fs-active.pb-shell .pb-grid-layout{max-width:none!important}',
      '.zx-ws-fs-active.sl-main{grid-template-columns:1.55fr 1fr!important;padding-top:58px!important;background:#f8fafc!important}',
      '#zxWsFsHud{position:fixed;top:10px;right:16px;z-index:9995;display:none;align-items:center;gap:8px;background:rgba(15,23,42,.88);backdrop-filter:blur(10px);color:#f8fafc;padding:6px 10px 6px 14px;border-radius:999px;border:1px solid rgba(148,163,184,.35);box-shadow:0 10px 28px rgba(15,23,42,.38);font-size:12px;font-weight:800}',
      '#zxWsFsHud.show{display:inline-flex}',
      '#zxWsFsExitBtn{border:0;border-radius:999px;padding:4px 12px;background:linear-gradient(135deg,#ef4444,#f97316);color:#fff;font-size:11.5px;font-weight:900;cursor:pointer;line-height:1.3}'
    ].join('\n');
    document.head.appendChild(st);
  }
  function _ensureFsHud() {
    var hud = document.getElementById('zxWsFsHud');
    if (hud) return hud;
    hud = document.createElement('div');
    hud.id = 'zxWsFsHud';
    hud.innerHTML = '<span id="zxWsFsTitle">🖥️ 全屏沉浸工作台</span><button type="button" onclick="ZXCreative.openSmartCoach()" style="border:0;border-radius:999px;padding:4px 10px;background:linear-gradient(135deg,#06b6d4,#6366f1);color:#fff;font-size:11.5px;font-weight:900;cursor:pointer;line-height:1.3">✨ AI参谋</button><button type="button" id="zxWsFsExitBtn" onclick="ZXCreative.exitWorkspaceFullscreen()">✕ 退出全屏 (ESC)</button>';
    document.body.appendChild(hud);
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && _zxFsEl) exitWorkspaceFullscreen();
    });
    document.addEventListener('fullscreenchange', function () {
      if (!document.fullscreenElement && _zxFsEl && _zxFsEl.dataset.zxNativeFs === '1') {
        _zxFsEl.dataset.zxNativeFs = '0';
        exitWorkspaceFullscreen(true);
      }
    });
    return hud;
  }
  function _resolveDefaultFsTarget() {
    var snap = document.getElementById('slSnapStudio');
    if (snap && snap.style.display !== 'none') return { el: snap, title: '⚡ 3D 电子百拼全屏工作台（含 150 件零件箱）' };
    var curl = document.getElementById('slCurlStudio');
    if (curl && curl.style.display !== 'none') return { el: curl, title: '🥌 3D 物理冰壶全屏实验室' };
    var slShell = document.querySelector('.sl-shell');
    if (slShell) return { el: slShell, title: '🧪 3D 科学实验台全屏模式（含全部实验切换栏）' };
    var map = [
      ['#duoApp', '🦉 知序多邻国 · 全屏沉浸学习岛'],
      ['#qbApp', '📚 3D 互动立体安静书 · 全屏创作台'],
      ['.pb-shell', '🧩 3D 立体拼豆工坊 · 420色全屏创作台'],
      ['.bb-shell', '🎵 萌宠节奏盒子 · 全屏打碟舞台'],
      ['.gk-shell', '🍡 奶油胶咕卡捏捏 · 全屏手工台'],
      ['.sb-shell', '📖 AI 魔法互动绘本 · 全屏阅读创作台'],
      ['.dt-shell', '🏪 梦想小镇 · 全屏 3D 经营舞台']
    ];
    for (var i = 0; i < map.length; i++) {
      var found = document.querySelector(map[i][0]);
      if (found) return { el: found, title: map[i][1] };
    }
    return null;
  }
  function _syncFsButtons(active) {
    document.querySelectorAll('[data-zx-fs-btn]').forEach(function (b) {
      b.textContent = active ? '↙️ 退出全屏' : '🖥️ 全屏沉浸';
    });
  }
  function exitWorkspaceFullscreen(skipNative) {
    if (!_zxFsEl) return;
    _zxFsEl.classList.remove('zx-ws-fs-active');
    _zxFsEl.dataset.zxNativeFs = '0';
    _zxFsEl = null;
    document.body.classList.remove('zx-ws-fs-lock');
    var hud = document.getElementById('zxWsFsHud');
    if (hud) hud.classList.remove('show');
    _syncFsButtons(false);
    if (!skipNative && document.fullscreenElement && document.exitFullscreen) {
      try { document.exitFullscreen().catch(function () {}); } catch (_) {}
    }
    setTimeout(function () { window.dispatchEvent(new Event('resize')); }, 80);
  }
  function toggleWorkspaceFullscreen(selectorOrEl, title) {
    _ensureFsStyle();
    var hud = _ensureFsHud();
    if (_zxFsEl) {
      exitWorkspaceFullscreen();
      sfx('pop');
      return;
    }
    var target = null, label = title || '';
    if (typeof selectorOrEl === 'string' && selectorOrEl) {
      target = document.querySelector(selectorOrEl);
    } else if (selectorOrEl && selectorOrEl.nodeType === 1) {
      target = selectorOrEl;
    }
    if (!target) {
      var auto = _resolveDefaultFsTarget();
      if (auto) { target = auto.el; if (!label) label = auto.title; }
    }
    if (!target) return;
    _zxFsEl = target;
    target.classList.add('zx-ws-fs-active');
    document.body.classList.add('zx-ws-fs-lock');
    var titleEl = document.getElementById('zxWsFsTitle');
    if (titleEl) titleEl.textContent = label || '🖥️ 全屏沉浸工作台';
    hud.classList.add('show');
    _syncFsButtons(true);
    sfx('pop');
    if (document.documentElement && document.documentElement.requestFullscreen && !document.fullscreenElement) {
      try {
        var p = document.documentElement.requestFullscreen();
        if (p && p.then) p.then(function () { if (_zxFsEl) _zxFsEl.dataset.zxNativeFs = '1'; }).catch(function () {});
      } catch (_) {}
    }
    setTimeout(function () { window.dispatchEvent(new Event('resize')); }, 100);
  }

  // ===== 🧊 全站 8 大应用实体 3D 物理质感增强 + AI 智能创意参谋 =====
  function _injectPhysical3DTheme() {
    if (document.getElementById('zxPhysical3dCss')) return;
    var st = document.createElement('style');
    st.id = 'zxPhysical3dCss';
    st.textContent = [
      /* 1. 3D 互动立体安静书：精装纸艺厚边 + 贴纸实体悬浮阴影 */
      '.qb-studio-desk,.qb-book-spread,.qb-stage{box-shadow:0 10px 0 rgba(180,155,120,.45),0 22px 44px rgba(15,23,42,.22),inset 0 2px 3px rgba(255,255,255,.85)!important}',
      '.qb-sticker,.qb-item-chip{box-shadow:0 4px 0 rgba(15,23,42,.16),0 8px 14px rgba(15,23,42,.14)!important;transition:transform .16s cubic-bezier(.3,1.3,.4,1),box-shadow .16s!important}',
      '.qb-sticker:hover,.qb-item-chip:hover{transform:translateY(-4px) scale(1.06)!important;box-shadow:0 8px 0 rgba(15,23,42,.14),0 14px 22px rgba(15,23,42,.22)!important}',
      /* 2. 萌宠节奏盒子：3D 立体深邃舞台 + 浮雕音色帽 */
      '.bb-stage{box-shadow:0 12px 0 #1e1b4b,0 26px 48px rgba(15,23,42,.45),inset 0 2px 3px rgba(255,255,255,.22)!important}',
      '.bb-hat-btn,.bb-hat{box-shadow:0 5px 0 rgba(15,23,42,.35),0 8px 14px rgba(0,0,0,.22),inset 0 1.5px 1px rgba(255,255,255,.5)!important;transition:transform .16s!important}',
      '.bb-hat-btn:hover,.bb-hat:hover{transform:translateY(-4px) scale(1.06)!important}',
      /* 3. 奶油胶咕卡捏捏：实体厚亚克力咕卡盘 + 3D 果冻浮雕 */
      '#gkDisk,.gk-disk{box-shadow:0 10px 0 rgba(203,213,225,.85),0 22px 40px rgba(236,72,153,.24),inset 0 3px 6px rgba(255,255,255,.95),inset 0 -4px 8px rgba(148,163,184,.35)!important;border:3px solid rgba(255,255,255,.92)!important}',
      '.gk-charm-btn,.gk-swatch{box-shadow:0 4px 0 rgba(15,23,42,.16),inset 0 2px 2px rgba(255,255,255,.7)!important;transition:transform .15s!important}',
      '.gk-charm-btn:hover,.gk-swatch:hover{transform:translateY(-3px) scale(1.08)!important}',
      /* 4. AI 魔法互动绘本：精装 3D 书脊厚度与厚纸质感 */
      '.sb-book-card{box-shadow:0 12px 0 #d97706,0 24px 48px rgba(180,83,9,.22),inset 0 2px 4px rgba(255,255,255,.95)!important}',
      '.sb-choice-btn{box-shadow:0 5px 0 rgba(139,92,246,.32),0 10px 18px rgba(139,92,246,.14)!important}',
      /* 5. 梦想小镇：3D 经营台与立体商品卡 */
      '.dt-stage,.dt-shop-card{box-shadow:0 10px 0 rgba(148,163,184,.4),0 20px 36px rgba(15,23,42,.15),inset 0 2px 3px rgba(255,255,255,.9)!important}',
      /* 6. 知序多邻国：实体 3D 浮雕闯关节点 */
      '.duo-node-btn,.duo-node{box-shadow:0 7px 0 rgba(0,0,0,.24),0 12px 20px rgba(0,0,0,.16),inset 0 2px 3px rgba(255,255,255,.55)!important}',
      /* 7. 手机端全尺寸自适应引擎（Android & iOS：彻底消除 sticky 重叠、右侧裁切与双底栏，全面适配全部 8 大应用） */
      '@media (max-width: 900px){',
      '  html,body{max-width:100vw!important;overflow-x:hidden!important;-webkit-text-size-adjust:100%;box-sizing:border-box}',
      '  .content,.container,.container-fluid{padding:8px 8px 18px!important;max-width:100%!important;overflow-x:hidden!important}',
      '  .content *,.container *{max-width:100%;box-sizing:border-box}',
      '  /* 解除桌面端 sticky 定位，彻底防止多邻国学段条/侧栏、安静书顶栏互相遮挡重叠 */',
      '  .duo-left,.duo-right,.duo-grade-bar,.duo-center-scroll,.qb-topbar,.qb-header,.qb-head,.pb-header,.bb-header,.gk-header,.sl-header,.sb-header,.dt-header,.zx-studio-header,#zxCreativeBar{position:static!important;top:auto!important;left:auto!important;right:auto!important;z-index:auto!important;max-height:none!important;overflow:visible!important}',
      '  /* 知序多邻国手机竖屏完全自适应：侧栏变横向可滑胶囊，主区与学段条 100% 宽度不溢出 */',
      '  .duo-layout{display:flex!important;flex-direction:column!important;grid-template-columns:1fr!important;gap:10px!important;width:100%!important;max-width:100%!important}',
      '  .duo-left,.duo-center,.duo-right{width:100%!important;max-width:100%!important;min-width:0!important;padding:12px!important}',
      '  .duo-grade-bar{display:flex!important;flex-direction:column!important;align-items:stretch!important;gap:8px!important;width:100%!important;padding:12px!important;white-space:normal!important;word-break:break-word!important}',
      '  .duo-grade-bar *{white-space:normal!important;max-width:100%!important}',
      '  .duo-grade-bar .d-flex,.duo-grade-pills{display:flex!important;flex-wrap:wrap!important;gap:6px!important}',
      '  .duo-stat-cards{grid-template-columns:repeat(3,1fr)!important;gap:8px!important;max-width:100%!important}',
      '  .duo-match-grid{display:grid!important;grid-template-columns:1fr 1fr!important;gap:10px!important;width:100%!important}',
      '  .duo-match-grid .duo-opt,.duo-match-grid button{font-size:13px!important;padding:10px 8px!important;min-height:46px!important;word-break:break-word!important}',
      '  .duo-img-grid{display:grid!important;grid-template-columns:1fr 1fr!important;gap:10px!important}',
      '  /* 3D 安静书手机端专属防重叠排版：四角机关等比精致缩放，故事栏沉底不遮挡 */',
      '  .qb-stage,.qb-spread{min-height:360px!important;padding-bottom:62px!important}',
      '  .qb-flap-wrap{transform:scale(.66)!important;transform-origin:top left!important;top:6px!important;left:6px!important}',
      '  .qb-scratch-wrap{transform:scale(.66)!important;transform-origin:top right!important;top:6px!important;right:6px!important}',
      '  .qb-wheel-wrap{transform:scale(.68)!important;transform-origin:bottom left!important;bottom:56px!important;left:6px!important}',
      '  .qb-pulltab{transform:scale(.68)!important;transform-origin:bottom right!important;bottom:56px!important;right:6px!important}',
      '  .qb-story-banner{left:8px!important;right:8px!important;bottom:6px!important;padding:6px 10px!important;gap:6px!important;border-radius:14px!important}',
      '  .qb-story-banner #qbStoryText{font-size:11.5px!important;line-height:1.35!important}',
      '  .qb-story-banner button{padding:4px 10px!important;font-size:11px!important;white-space:nowrap!important}',
      '  /* 安静书、拼豆、科学实验、节奏盒子、咕卡、魔法绘本、梦想小镇统一单列自适应 */',
      '  .qb-hero,.qb-layout,.pb-layout,.sl-layout,.sc-layout,.sc-workbench,.dt-layout,.gk-layout,.bb-layout,.sb-layout,.lab-grid,.town-grid,.book-grid{display:flex!important;flex-direction:column!important;grid-template-columns:1fr!important;gap:10px!important;width:100%!important}',
      '  .pb-left,.pb-right,.qb-sidebar,.sl-sidebar,.sc-palette,.dt-sidebar,.gk-palette{width:100%!important;max-width:100%!important;position:static!important;max-height:none!important}',
      '  .pb-stage,.qb-stage,.sl-stage,.sc-board-wrap,.dt-stage,.gk-stage,.bb-stage,.sb-book-card{width:100%!important;max-width:100%!important;overflow-x:auto!important;padding:10px!important}',
      '  canvas,svg.sc-svg-board,.pb-grid-canvas{max-width:100%!important;height:auto!important;touch-action:manipulation!important}',
      '  .bb-chars-row,.bb-stage-row{display:grid!important;grid-template-columns:repeat(3,1fr)!important;gap:8px!important}',
      '  .bb-hats-grid,.gk-charms-grid{grid-template-columns:repeat(4,1fr)!important;gap:6px!important}',
      '  .qb-book-grid,.qb-shelf-grid{grid-template-columns:repeat(2,1fr)!important;gap:10px!important}',
      '  .sc-parts-grid{grid-template-columns:repeat(3,1fr)!important;gap:6px!important}',
      '  .dt-menu-grid{grid-template-columns:repeat(2,1fr)!important;gap:8px!important}',
      '  .duo-tabs,.sl-tabs,.qb-tabs,.sc-cat-tabs{flex-wrap:nowrap!important;overflow-x:auto!important;-webkit-overflow-scrolling:touch;padding-bottom:4px}',
      '  .duo-tabs>*,.sl-tabs>*,.qb-tabs>*,.sc-cat-tabs>*{flex-shrink:0!important;white-space:nowrap!important}',
      '  button,.btn{touch-action:manipulation}',
      '}',
      '@media (max-width: 420px){',
      '  .bb-chars-row,.bb-stage-row,.sc-parts-grid,.qb-book-grid{grid-template-columns:repeat(2,1fr)!important}',
      '}'
    ].join('\n');
    document.head.appendChild(st);
  }
  function openSmartCoach() {
    var path = location.pathname || '';
    var tips = {
      science: '⚡ AI 电子百拼参谋：试试用悬停右上角 ↻ 按钮或按 R 键把零件自由转方向！拼完如果灯没亮，点「✨ AI智能补线修复」会自动帮你查短路、合开关并补全导线！',
      perler: '🧩 AI 拼豆参谋：已为你开启 3D 透明塑料钉板视角！可切换 2.6mm 迷你豆 / 5mm 大豆实时查看成品厘米尺寸，卡壳时点「✨ AI帮拼8颗」自动填豆！',
      quiet: '📚 AI 安静书参谋：试试把 3D 立体贴纸叠放营造前后景层次，再开启全屏沉浸模式，用角色配音演一段专属小剧场！',
      beatbox: '🎵 AI 节奏参谋：推荐黄金编曲公式——先给 1 号萌宠戴鼓点帽定节拍，再加 1 个贝斯 + 2 个旋律 + 1 个人声，点 Solo 按钮还能瞬间制造高潮掉拍！',
      guka: '🍡 AI 咕卡参谋：试试“浅粉/奶白底胶 + 边框一圈同色系裱花 + 对角线贴 2 个大主图贴纸 + 零星珍珠亮片”的大师构图法，立体感瞬间拉满！',
      story: '📖 AI 绘本参谋：选一个最意想不到的分支剧情，听完中英双语朗读后再点「🖥️ 全屏沉浸」，像翻实体精装绘本一样读给爸爸妈妈听！',
      dream: '🏪 AI 小镇参谋：优先满足限时 VIP 顾客订单赚双倍金币，攒够金币升级店面装饰能吸引更多回头客哦！',
      duolingo: '🦉 AI 英语参谋：先听自然拼读拆解音节，再大声跟读练口语，把今天做错的词在错题本里再过一遍就能稳拿满星！'
    };
    var key = /science/.test(path) ? 'science' : /perler/.test(path) ? 'perler' : /quiet/.test(path) ? 'quiet'
      : /beatbox/.test(path) ? 'beatbox' : /guka/.test(path) ? 'guka' : /story/.test(path) ? 'story'
      : /dream/.test(path) ? 'dream' : 'duolingo';
    var msg = tips[key];
    sfx('pop');
    toast(msg);
    speak(msg.replace(/[⚡🧩📚🎵🍡📖🏪🦉✨↻]/g, ''));
  }

  function _loadMobileStudioEngine() {
    if (location.pathname.indexOf('/duolingo') >= 0) {
      if (!document.getElementById('zxDuoCastScript')) {
        var dc = document.createElement('script');
        dc.id = 'zxDuoCastScript';
        dc.src = '/static/zhixu_duo_cast.js?v=20261219g';
        (document.head || document.documentElement).appendChild(dc);
      }
      if (!document.getElementById('zxDuoProScript')) {
        var dp = document.createElement('script');
        dp.id = 'zxDuoProScript';
        dp.src = '/static/zhixu_duo_pro.js?v=20261219g';
        (document.head || document.documentElement).appendChild(dp);
      }
      if (!document.getElementById('zxDuoRadioScript')) {
        var dr = document.createElement('script');
        dr.id = 'zxDuoRadioScript';
        dr.src = '/static/zhixu_duo_radio.js?v=20261219g';
        (document.head || document.documentElement).appendChild(dr);
      }
      if (!document.getElementById('zxDuoVividScript')) {
        var dv = document.createElement('script');
        dv.id = 'zxDuoVividScript';
        dv.src = '/static/zhixu_duo_vivid.js?v=20261219g';
        dv.defer = true;
        (document.head || document.documentElement).appendChild(dv);
      }
    }
    if (document.getElementById('zxMobileStudioScript')) return;
    if (window.innerWidth > 900 && !/iPhone|iPad|iPod|Android|Mobile/i.test(navigator.userAgent || '')) return;
    var s = document.createElement('script');
    s.id = 'zxMobileStudioScript';
    s.src = '/static/zhixu_mobile_studio.js?v=20261216c';
    s.defer = true;
    (document.head || document.documentElement).appendChild(s);
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { _injectPhysical3DTheme(); _loadMobileStudioEngine(); mountCreativeSwitcher(); setTimeout(cloudPull, 900); checkRestrictionOnBoot(); });
  else { _injectPhysical3DTheme(); _loadMobileStudioEngine(); mountCreativeSwitcher(); setTimeout(cloudPull, 900); checkRestrictionOnBoot(); }

  return { sfx: sfx, fireworks: fireworks, toast: toast, reward: reward, speak: speak, isMuted: isMuted, toggleMute: toggleMute, saveMuseumWork: saveMuseumWork, openMuseumModal: openMuseumModal, setSkin: setSkin, askAi: askAi, openCheckinModal: openCheckinModal, doDailySign: doDailySign, doDailySpin: doDailySpin, recordCheckinLog: recordCheckinLog, getCheckinLogs: getCheckinLogs, renderMonthlyCalendarHtml: renderMonthlyCalendarHtml, selectCheckinCalDay: selectCheckinCalDay, toggleCmdFab: toggleCmdFab, activateDoubleXp: activateDoubleXp, isDoubleXpActive: isDoubleXpActive, openDailyMysteryBox: openDailyMysteryBox, exportWeeklyPoster: exportWeeklyPoster, getPlayCredits: getPlayCredits, addPlayCredits: addPlayCredits, cloudPush: cloudPush, cloudPull: cloudPull, openParentReportModal: openParentReportModal, sendParentCheer: sendParentCheer, openPlazaModal: openPlazaModal, publishMuseumWorkToPlaza: publishMuseumWorkToPlaza, likePlazaWork: likePlazaWork, penalize: penalize, redeemUnlock: redeemUnlock, showRestrictionOverlay: showRestrictionOverlay, toggleWorkspaceFullscreen: toggleWorkspaceFullscreen, exitWorkspaceFullscreen: exitWorkspaceFullscreen, openSmartCoach: openSmartCoach };
})();
