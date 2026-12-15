/* 知序 AI · 3D 电子百拼 3.0（电量/动态电流走势/灯泡亮度/蜂鸣发声/错误报警/24套图纸） & 3D 物理冰壶 3.0（18套战术图纸/动能曲线/犯规报警） */
(function () {
  'use strict';

  // ==================== 1. 通用 WebAudio 真实物理声效（蜂鸣器/警报器/冰壶哨声） ====================
  let _proAudioCtx = null;
  let _scSoundEnabled = true;
  let _scBuzzOsc = null, _scBuzzGain = null;
  let _scAlarmTimer = null;

  function _getAudio() {
    try {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return null;
      if (!_proAudioCtx) _proAudioCtx = new AC();
      if (_proAudioCtx.state === 'suspended') _proAudioCtx.resume().catch(() => {});
      return _proAudioCtx;
    } catch (_) { return null; }
  }

  function scStopBuzzer() {
    try {
      if (_scBuzzOsc) { _scBuzzOsc.stop(); _scBuzzOsc.disconnect(); _scBuzzOsc = null; }
      if (_scBuzzGain) { _scBuzzGain.disconnect(); _scBuzzGain = null; }
    } catch (_) {}
  }

  function scUpdateBuzzer(active, currentA) {
    if (!active || !_scSoundEnabled || currentA <= 0.01) {
      scStopBuzzer();
      return;
    }
    const ctx = _getAudio();
    if (!ctx) return;
    try {
      const freq = Math.round(420 + Math.min(900, currentA * 950));
      const vol = Math.min(0.14, 0.03 + currentA * 0.14);
      if (!_scBuzzOsc) {
        _scBuzzOsc = ctx.createOscillator();
        _scBuzzGain = ctx.createGain();
        _scBuzzOsc.type = 'triangle';
        _scBuzzOsc.frequency.setValueAtTime(freq, ctx.currentTime);
        _scBuzzGain.gain.setValueAtTime(vol, ctx.currentTime);
        _scBuzzOsc.connect(_scBuzzGain);
        _scBuzzGain.connect(ctx.destination);
        _scBuzzOsc.start();
      } else {
        _scBuzzOsc.frequency.setTargetAtTime(freq, ctx.currentTime, 0.05);
        _scBuzzGain.gain.setTargetAtTime(vol, ctx.currentTime, 0.05);
      }
    } catch (_) {}
  }

  function playAlarmSiren(kind) {
    if (!_scSoundEnabled) return;
    const ctx = _getAudio();
    if (!ctx) return;
    try {
      const now = ctx.currentTime;
      const notes = kind === 'short'
        ? [[880, 0.12], [620, 0.12], [880, 0.12], [620, 0.14]]
        : kind === 'foul'
          ? [[740, 0.15], [520, 0.22]]
          : [[660, 0.10], [500, 0.12]];
      let t = now;
      notes.forEach(([f, dur]) => {
        const osc = ctx.createOscillator();
        const g = ctx.createGain();
        osc.type = kind === 'short' ? 'sawtooth' : 'sine';
        osc.frequency.setValueAtTime(f, t);
        g.gain.setValueAtTime(0.09, t);
        g.gain.exponentialRampToValueAtTime(0.001, t + dur);
        osc.connect(g); g.connect(ctx.destination);
        osc.start(t); osc.stop(t + dur);
        t += dur + 0.02;
      });
    } catch (_) {}
  }

  window.scToggleSound = function (btn) {
    _scSoundEnabled = !_scSoundEnabled;
    if (!_scSoundEnabled) scStopBuzzer();
    if (btn) btn.textContent = _scSoundEnabled ? '🔊 音效：开' : '🔇 音效：关';
  };

  // ==================== 2. 扩充电子百拼图纸至 24 套（小学 8 + 初中 8 + 高中 8） ====================
  const EXTRA_SC_BLUEPRINTS = [
    // 小学新增 4 套（共 8 套）
    { id: 'e5', g: 'elem', name: '🌙 声光床头小夜灯', tip: '🎒 小学科学：小灯泡和蜂鸣器一起串联，按下开关既有柔和灯光又有欢迎提示音！',
      cells: [[0,1,'bat'],[0,2,'sw',1],[0,3,'led'],[0,4,'wire'],[1,4,'buzz'],[2,4,'wire'],[2,3,'wire'],[2,2,'wire'],[2,1,'wire'],[1,1,'wire']] },
    { id: 'e6', g: 'elem', name: '🌬️ 迷你静音小风扇', tip: '🎒 小学科学：串联一个变阻器给风扇减速，感受风力变温柔的同时也更省电！',
      cells: [[1,0,'bat'],[1,1,'sw',1],[1,2,'res'],[1,3,'fan'],[1,4,'wire'],[2,4,'wire'],[3,4,'wire'],[3,3,'wire'],[3,2,'wire'],[3,1,'wire'],[3,0,'wire'],[2,0,'wire']] },
    { id: 'e7', g: 'elem', name: '✨ 音乐闪光魔法棒', tip: '🎒 小学科学：两盏 LED 灯加音乐蜂鸣器同时工作，看看串联三个用电器时亮度有什么变化！',
      cells: [[0,0,'bat'],[0,1,'sw',1],[0,2,'led'],[0,3,'led'],[0,4,'buzz'],[1,4,'wire'],[2,4,'wire'],[2,3,'wire'],[2,2,'wire'],[2,1,'wire'],[2,0,'wire'],[1,0,'wire']] },
    { id: 'e8', g: 'elem', name: '🛟 卧室安全小警报', tip: '🎒 小学科学：风扇+警报灯+蜂鸣器三合一！点击开关体验快速启停安全警报！',
      cells: [[0,1,'bat'],[0,2,'sw',1],[0,3,'fan'],[0,4,'led'],[1,4,'buzz'],[2,4,'wire'],[2,3,'wire'],[2,2,'wire'],[2,1,'wire'],[1,1,'wire']] },
    // 初中新增 4 套（共 8 套）
    { id: 'm5', g: 'mid', name: '🌀 变阻器无级调速风扇', tip: '🏫 初中物理（欧姆定律）：拖动变阻器 R 滑块，电阻越小电流越大，观察风扇转速肉眼可见地飙升！',
      cells: [[1,1,'bat'],[1,2,'sw',1],[1,3,'res'],[1,4,'fan'],[2,4,'wire'],[3,4,'wire'],[3,3,'wire'],[3,2,'wire'],[3,1,'wire'],[2,1,'wire']] },
    { id: 'm6', g: 'mid', name: '🛡️ 夜间防盗声光报警器', tip: '🏫 初中物理（传感器联动）：把光照调到夜晚(<40%)，光敏电阻导通，自动触发警报灯和蜂鸣器！',
      cells: [[0,1,'bat'],[0,2,'ldr'],[0,3,'sw',1],[0,4,'buzz'],[1,4,'led'],[2,4,'wire'],[2,3,'wire'],[2,2,'wire'],[2,1,'wire'],[1,1,'wire']] },
    { id: 'm7', g: 'mid', name: '📊 串联分压亮度对比', tip: '🏫 初中物理（串联分压 U=U₁+U₂）：三盏灯串联总电阻翻倍，电流减小，每盏灯都明显变暗！',
      cells: [[1,0,'bat'],[1,1,'sw',1],[1,2,'led'],[1,3,'led'],[1,4,'led'],[2,4,'wire'],[3,4,'wire'],[3,3,'wire'],[3,2,'wire'],[3,1,'wire'],[3,0,'wire'],[2,0,'wire']] },
    { id: 'm8', g: 'mid', name: '🏠 客厅并联节能灯组', tip: '🏫 初中物理（家庭电路并联）：家里每盏灯都是并联的，断开其中一条支路开关，另一盏灯照常明亮！',
      cells: [[0,1,'bat'],[0,2,'wire'],[0,3,'led'],[0,4,'wire'],[1,1,'wire'],[1,4,'wire'],[2,1,'wire'],[2,2,'sw',1],[2,3,'led'],[2,4,'wire'],[3,1,'wire'],[3,2,'wire'],[3,3,'fan'],[3,4,'wire']] },
    // 高中新增 4 套（共 8 套）
    { id: 'h5', g: 'high', name: '🛡️ 二极管防反接保护', tip: '🎓 高中物理（单向导电保护）：串联二极管防止电源接反烧毁昂贵电子元件，同时串联变阻器限流！',
      cells: [[0,1,'bat'],[0,2,'diode'],[0,3,'res'],[0,4,'fan'],[1,4,'led'],[2,4,'wire'],[2,3,'wire'],[2,2,'wire'],[2,1,'wire'],[1,1,'wire']] },
    { id: 'h6', g: 'high', name: '🔋 电容滤波稳压指示灯', tip: '🎓 高中物理（电容储能滤波）：电容器与限流电阻协同工作，稳定供电并减少电流突变冲击！',
      cells: [[0,1,'bat'],[0,2,'sw',1],[0,3,'cap'],[0,4,'res'],[1,4,'led'],[2,4,'buzz'],[3,4,'wire'],[3,3,'wire'],[3,2,'wire'],[3,1,'wire'],[2,1,'wire'],[1,1,'wire']] },
    { id: 'h7', g: 'high', name: '🎛️ 多级限流声光监测台', tip: '🎓 高中物理（串联总电阻与电功率）：双变阻器精细调节电流，观察电功率 P = I²R 变化！',
      cells: [[0,0,'bat'],[0,1,'sw',1],[0,2,'res'],[0,3,'res'],[0,4,'led'],[1,4,'buzz'],[2,4,'wire'],[2,3,'wire'],[2,2,'wire'],[2,1,'wire'],[2,0,'wire'],[1,0,'wire']] },
    { id: 'h8', g: 'high', name: '🔐 双重安全门禁报警', tip: '🎓 高中数字电路（AND与门+声光执行）：两把安全开关同时闭合，与门输出高电平触发声光警报！',
      cells: [[0,0,'bat'],[0,1,'sw',1],[0,2,'sw',1],[0,3,'and'],[0,4,'led'],[1,4,'buzz'],[2,4,'wire'],[2,3,'wire'],[2,2,'wire'],[2,1,'wire'],[2,0,'wire'],[1,0,'wire']] }
  ];

  if (typeof SC_BLUEPRINTS !== 'undefined' && Array.isArray(SC_BLUEPRINTS)) {
    EXTRA_SC_BLUEPRINTS.forEach(bp => {
      if (!SC_BLUEPRINTS.some(x => x.id === bp.id)) SC_BLUEPRINTS.push(bp);
    });
  }

  // ==================== 3. 电子百拼实时电量 + 电流线路动画 + 亮度/声音/转速 + 错误报警 ====================
  let scBatteryPct = 100;
  let scFlowPath = [];
  let scFlowState = 'idle'; // 'idle' | 'live' | 'overload' | 'short' | 'dead'
  let scFlowI = 0;
  let scFlowOffset = 0;
  let scSparks = [];
  let scAnimRaf = null;
  let scLastAlarmKey = '';

  window.scRechargeBattery = function () {
    scBatteryPct = 100;
    scUpdateBatteryUI();
    if (typeof scSimulate === 'function') scSimulate();
    if (window.ZXCreative) { ZXCreative.sfx('sparkle'); ZXCreative.toast('🔋 已更换全新满格电池（电量 100%）！'); }
  };

  function scUpdateBatteryUI() {
    const bar = document.getElementById('scBatBar');
    const txt = document.getElementById('scBatPctTxt');
    if (bar) {
      bar.style.width = Math.max(0, Math.min(100, scBatteryPct)).toFixed(0) + '%';
      bar.style.background = scBatteryPct > 40 ? 'linear-gradient(90deg,#22c55e,#4ade80)' : (scBatteryPct > 15 ? '#f59e0b' : '#ef4444');
    }
    if (txt) txt.textContent = Math.max(0, Math.round(scBatteryPct)) + '%';
  }

  // 电量实时消耗定时（每秒按电流消耗，短路消耗极快）
  setInterval(() => {
    const studio = document.getElementById('slSnapStudio');
    if (!studio || studio.style.display === 'none') { scStopBuzzer(); return; }
    if (scFlowState === 'short' && scBatteryPct > 0) {
      scBatteryPct = Math.max(0, scBatteryPct - 6);
      scUpdateBatteryUI();
      if (scBatteryPct <= 0 && typeof scSimulate === 'function') scSimulate();
    } else if ((scFlowState === 'live' || scFlowState === 'overload') && scBatteryPct > 0) {
      const drain = Math.min(2.2, 0.25 + scFlowI * 1.1);
      scBatteryPct = Math.max(0, scBatteryPct - drain);
      scUpdateBatteryUI();
      if (scBatteryPct <= 0 && typeof scSimulate === 'function') scSimulate();
    }
  }, 1000);

  // BFS 找出从电池出发的真实闭合路径（返回有序格子坐标数组，用来画流动电流线）
  function scFindClosedPath() {
    if (typeof scGrid === 'undefined') return [];
    let bat = null;
    for (let r = 0; r < 5; r++) for (let c = 0; c < 6; c++) {
      if (scGrid[r][c] && scGrid[r][c].type === 'bat') bat = [r, c];
    }
    if (!bat) return [];
    const dirs = [[1, 0], [-1, 0], [0, 1], [0, -1]];
    const passable = (r, c) => {
      if (r < 0 || r >= 5 || c < 0 || c >= 6) return false;
      const x = scGrid[r][c];
      if (!x) return false;
      if (x.type === 'sw' && !x.on) return false;
      if (x.type === 'ldr' && typeof scLight !== 'undefined' && scLight >= 40) return false;
      return true;
    };
    const nbs = dirs.map(([dr, dc]) => [bat[0] + dr, bat[1] + dc]).filter(([nr, nc]) => passable(nr, nc));
    if (nbs.length < 2) return [];
    // BFS parent tracking from nbs[0] to nbs[1] without passing through bat
    const startK = nbs[0][0] + ',' + nbs[0][1];
    const endK = nbs[1][0] + ',' + nbs[1][1];
    const batK = bat[0] + ',' + bat[1];
    const parent = {};
    const vis = new Set([batK, startK]);
    const q = [nbs[0]];
    let found = false;
    while (q.length) {
      const [cr, cc] = q.shift();
      const ck = cr + ',' + cc;
      if (ck === endK) { found = true; break; }
      for (const [dr, dc] of dirs) {
        const nr = cr + dr, nc = cc + dc, nk = nr + ',' + nc;
        if (!vis.has(nk) && passable(nr, nc)) {
          vis.add(nk);
          parent[nk] = [cr, cc];
          q.push([nr, nc]);
        }
      }
    }
    if (!found) return [];
    const path = [bat];
    const rev = [];
    let cur = nbs[1];
    while (cur) {
      rev.push(cur);
      const pk = cur[0] + ',' + cur[1];
      if (pk === startK) break;
      cur = parent[pk];
    }
    rev.reverse().forEach(p => path.push(p));
    path.push(bat); // 闭环回到电池
    return path;
  }

  function scDrawFlowOverlay() {
    const cvs = document.getElementById('scFlowCanvas');
    const bd = document.getElementById('scBoard');
    if (!cvs || !bd) return;
    const bw = bd.offsetWidth || 0, bh = bd.offsetHeight || 0;
    if (bw < 20 || bh < 20) {
      scAnimRaf = requestAnimationFrame(scDrawFlowOverlay);
      return;
    }
    if (cvs.width !== bw || cvs.height !== bh) {
      cvs.width = bw;
      cvs.height = bh;
    }
    const ctx = cvs.getContext('2d');
    ctx.clearRect(0, 0, cvs.width, cvs.height);

    if (scFlowPath.length >= 4 && (scFlowState === 'live' || scFlowState === 'overload' || scFlowState === 'short')) {
      const pts = scFlowPath.map(([r, c]) => {
        const el = document.getElementById(`scC_${r}_${c}`);
        if (!el) return null;
        return { x: el.offsetLeft + el.offsetWidth / 2, y: el.offsetTop + el.offsetHeight / 2 };
      }).filter(Boolean);

      if (pts.length >= 4) {
        const isShort = scFlowState === 'short';
        const isOver = scFlowState === 'overload';
        const lineCol = isShort ? '#ef4444' : (isOver ? '#f97316' : '#38bdf8');
        const dotCol = isShort ? '#fef08a' : (isOver ? '#fed7aa' : '#fde047');

        ctx.save();
        ctx.lineJoin = 'round';
        ctx.lineCap = 'round';
        // 发光导线主干
        ctx.strokeStyle = lineCol;
        ctx.lineWidth = isShort ? 5 : (2.5 + Math.min(3, scFlowI * 3.5));
        ctx.globalAlpha = isShort ? (0.55 + 0.4 * Math.abs(Math.sin(Date.now() / 90))) : 0.72;
        ctx.beginPath();
        pts.forEach((p, idx) => { if (idx === 0) ctx.moveTo(p.x, p.y); else ctx.lineTo(p.x, p.y); });
        ctx.stroke();

        // 沿闭合路径绘制流动的发光电流光点 + 方向箭头
        const speed = isShort ? 4.2 : Math.max(0.7, Math.min(3.4, 0.5 + scFlowI * 3.8));
        scFlowOffset = (scFlowOffset + speed) % 28;
        ctx.globalAlpha = 1;
        for (let i = 0; i < pts.length - 1; i++) {
          const a = pts[i], b = pts[i + 1];
          const segLen = Math.hypot(b.x - a.x, b.y - a.y);
          if (segLen < 4) continue;
          const ux = (b.x - a.x) / segLen, uy = (b.y - a.y) / segLen;
          for (let d = scFlowOffset; d < segLen; d += 28) {
            const px = a.x + ux * d, py = a.y + uy * d;
            ctx.beginPath();
            ctx.arc(px, py, isShort ? 4.8 : 3.8, 0, Math.PI * 2);
            ctx.fillStyle = dotCol;
            ctx.shadowColor = dotCol;
            ctx.shadowBlur = 8;
            ctx.fill();
          }
          // 段落中点方向小箭头
          const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
          const ang = Math.atan2(uy, ux);
          ctx.save();
          ctx.translate(mx, my); ctx.rotate(ang);
          ctx.fillStyle = '#fff';
          ctx.beginPath(); ctx.moveTo(5, 0); ctx.lineTo(-4, -3.5); ctx.lineTo(-4, 3.5); ctx.closePath();
          ctx.fill();
          ctx.restore();
        }

        // 短路火星粒子特效
        if (isShort && pts[0]) {
          if (scSparks.length < 24) {
            scSparks.push({
              x: pts[0].x + (Math.random() - 0.5) * 14,
              y: pts[0].y + (Math.random() - 0.5) * 14,
              vx: (Math.random() - 0.5) * 4.5,
              vy: (Math.random() - 0.5) * 4.5 - 1,
              life: 20
            });
          }
        }
        scSparks = scSparks.filter(sp => {
          sp.x += sp.vx; sp.y += sp.vy; sp.life--;
          ctx.fillStyle = sp.life > 10 ? '#fef08a' : '#ef4444';
          ctx.globalAlpha = sp.life / 20;
          ctx.beginPath(); ctx.arc(sp.x, sp.y, 3, 0, Math.PI * 2); ctx.fill();
          return sp.life > 0;
        });
        ctx.restore();
      }
    }
    scAnimRaf = requestAnimationFrame(scDrawFlowOverlay);
  }

  // 增强原 scSimulate()：注入电量校验、动态亮度/风扇转速/蜂鸣器发声、错误报警横幅、真实线路流向
  const _origScSimulate = window.scSimulate;
  if (typeof _origScSimulate === 'function') {
    window.scSimulate = function () {
      _origScSimulate();
      const s = (typeof scLastSim !== 'undefined' && scLastSim) ? scLastSim : {};
      const alarmBox = document.getElementById('scAlarmBanner');
      scFlowPath = scFindClosedPath();
      const pathOk = scFlowPath.length >= 4;

      // 清理每个格子的动态效果样式
      for (let r = 0; r < 5; r++) for (let c = 0; c < 6; c++) {
        const el = document.getElementById(`scC_${r}_${c}`);
        if (!el) continue;
        el.style.boxShadow = '';
        const svg = el.querySelector('.zx-3d-svg');
        if (svg) svg.style.filter = '';
        const sp = el.querySelector('.sc-dyn-tag');
        if (sp) sp.remove();
        const fanIco = el.querySelector('.sc-fan-spin');
        if (fanIco) fanIco.style.animationDuration = '';
      }

      if (scBatteryPct <= 0 && s.hasBat) {
        scFlowState = 'dead'; scFlowI = 0;
        scStopBuzzer();
        if (alarmBox) {
          alarmBox.style.display = 'flex';
          alarmBox.style.background = '#fef2f2'; alarmBox.style.borderColor = '#ef4444'; alarmBox.style.color = '#991b1b';
          alarmBox.innerHTML = '<span>🚨 <strong>电池电量已耗尽 (0%)！</strong>电路已自动断电，请点右侧「⚡ 换新电池」补充电能！</span>';
        }
        return;
      }

      if (s.short) {
        scFlowState = 'short'; scFlowI = 2.5;
        scStopBuzzer();
        if (scLastAlarmKey !== 'short') { scLastAlarmKey = 'short'; playAlarmSiren('short'); }
        if (alarmBox) {
          alarmBox.style.display = 'flex';
          alarmBox.style.background = '#fee2e2'; alarmBox.style.borderColor = '#dc2626'; alarmBox.style.color = '#991b1b';
          alarmBox.innerHTML = '<span>🚨 <strong>严重短路报警！</strong>正负极直接用导线连通，电流瞬间飙升且电池极速发热耗电！请立即串联 💡 LED灯 或 🎚️ 变阻器！</span>';
        }
        return;
      }

      if (s.closed && pathOk) {
        scFlowI = s.I || 0;
        const isOver = scFlowI > 0.85;
        scFlowState = isOver ? 'overload' : 'live';
        if (isOver) {
          if (scLastAlarmKey !== 'overload') { scLastAlarmKey = 'overload'; playAlarmSiren('warn'); }
          if (alarmBox) {
            alarmBox.style.display = 'flex';
            alarmBox.style.background = '#fff7ed'; alarmBox.style.borderColor = '#f97316'; alarmBox.style.color = '#9a3412';
            alarmBox.innerHTML = `<span>⚠️ <strong>过流警告（I = ${scFlowI.toFixed(2)}A）！</strong>电流偏大容易烧毁灯泡，建议调低电压 U 或调大变阻器 R！</span>`;
          }
        } else {
          scLastAlarmKey = '';
          if (alarmBox) alarmBox.style.display = 'none';
        }

        // 依据真实电流 I 与功率 P 动态渲染灯泡亮度、风扇转速、蜂鸣器真实发声
        const ledCnt = (s.loads || []).filter(x => x === 'led').length || 1;
        const brightPct = Math.min(100, Math.max(18, Math.round((scFlowI / 0.35) * 100 / Math.sqrt(ledCnt))));
        const hasBuzz = (s.loads || []).includes('buzz');
        scUpdateBuzzer(hasBuzz, scFlowI);

        for (let r = 0; r < 5; r++) for (let c = 0; c < 6; c++) {
          const cell = scGrid[r][c];
          const el = document.getElementById(`scC_${r}_${c}`);
          if (!cell || !el) continue;
          if (cell.type === 'led') {
            const glow = Math.round(10 + brightPct * 0.28);
            const alpha = (0.45 + brightPct * 0.005).toFixed(2);
            const svg = el.querySelector('.zx-3d-svg');
            if (svg) svg.style.filter = `drop-shadow(0 0 ${glow}px rgba(250,204,21,${alpha})) drop-shadow(0 0 ${Math.round(glow * 0.45)}px #fef08a) drop-shadow(0 6px 6px rgba(0,0,0,.45))`;
            const tag = document.createElement('span');
            tag.className = 'sc-dyn-tag';
            tag.style.cssText = 'position:absolute;top:-8px;left:50%;transform:translateX(-50%);font-size:9.5px;color:#713f12;background:linear-gradient(135deg,#fef08a,#facc15);padding:1px 7px;border-radius:999px;font-weight:900;box-shadow:0 3px 10px rgba(250,204,21,.65);z-index:11;white-space:nowrap';
            tag.textContent = brightPct + '%亮';
            el.appendChild(tag);
          } else if (cell.type === 'fan') {
            const fanIco = el.querySelector('.sc-fan-spin');
            const dur = Math.max(0.14, 0.95 / (0.5 + scFlowI * 3.5)).toFixed(2);
            if (fanIco) fanIco.style.animationDuration = dur + 's';
            const tag = document.createElement('span');
            tag.className = 'sc-dyn-tag';
            tag.style.cssText = 'position:absolute;top:-8px;left:50%;transform:translateX(-50%);font-size:9.5px;color:#0c4a6e;background:#bae6fd;padding:1px 7px;border-radius:999px;font-weight:900;box-shadow:0 3px 8px rgba(56,189,248,.55);z-index:11;white-space:nowrap';
            tag.textContent = Math.round(600 + scFlowI * 3200) + 'rpm';
            el.appendChild(tag);
          } else if (cell.type === 'buzz') {
            const svg = el.querySelector('.zx-3d-svg');
            if (svg) svg.style.filter = 'drop-shadow(0 0 16px rgba(192,132,252,.85)) drop-shadow(0 6px 6px rgba(0,0,0,.45))';
            const tag = document.createElement('span');
            tag.className = 'sc-dyn-tag';
            tag.style.cssText = 'position:absolute;top:-8px;left:50%;transform:translateX(-50%);font-size:9.5px;color:#3b0764;background:#e9d5ff;padding:1px 7px;border-radius:999px;font-weight:900;box-shadow:0 3px 8px rgba(168,85,247,.55);z-index:11;white-space:nowrap';
            tag.textContent = '🎵发声中';
            el.appendChild(tag);
          }
        }
      } else {
        scFlowState = 'idle'; scFlowI = 0; scLastAlarmKey = '';
        scStopBuzzer();
        if (alarmBox) {
          if (!s.hasBat) {
            alarmBox.style.display = 'flex';
            alarmBox.style.background = '#fefce8'; alarmBox.style.borderColor = '#eab308'; alarmBox.style.color = '#854d0e';
            alarmBox.innerHTML = '<span>💡 <strong>缺少电源：</strong>请先放置 1 个「🔋 电源」为电路提供电能！</span>';
          } else if (s.hasAnd && s.swOn < 2) {
            alarmBox.style.display = 'flex';
            alarmBox.style.background = '#eff6ff'; alarmBox.style.borderColor = '#3b82f6'; alarmBox.style.color = '#1e40af';
            alarmBox.innerHTML = '<span>🧠 <strong>与门未导通：</strong>请闭合全部 2 个开关（1 AND 1 = 1）才能输出电流！</span>';
          } else {
            alarmBox.style.display = 'none';
          }
        }
      }
    };
  }

  // ==================== 4. 3D 物理冰壶 3.0：18 套 K12 战术图纸 + 动能曲线 + 犯规报警 ====================
  const CU_BLUEPRINTS = [
    // 小学 6 套
    { id:'ce1', g:'elem', name:'① 直线进营初体验', mu:0.025, v0:4.2, ang:0, spin:0, s2:null, tip:'🎒 小学：观察冰壶依靠惯性直线滑进大本营，途中点击「🧹 扫冰」可以滑得更远！' },
    { id:'ce2', g:'elem', name:'② 极滑比赛冰控速', mu:0.015, v0:3.2, ang:0, spin:0, s2:null, tip:'🎒 小学：比赛冰摩擦力极小(μ=0.015)，推力太大容易冲出底线，轻轻推就能滑进圆心！' },
    { id:'ce3', g:'elem', name:'③ 粗糙霜冰疯狂扫冰', mu:0.040, v0:5.2, ang:0, spin:0, s2:null, tip:'🎒 小学：霜冰阻力大(μ=0.040)，投出后立刻疯狂按住「🧹 扫冰」融化表层霜降低摩擦！' },
    { id:'ce4', g:'elem', name:'④ 轻壶 vs 重壶对比', mu:0.025, v0:4.3, ang:0, spin:0, s2:null, tip:'🎒 小学：试着调大或调小红壶质量 m₁，看看自由滑行距离与质量有没有关系！' },
    { id:'ce5', g:'elem', name:'⑤ 偏角回正微调局', mu:0.025, v0:4.4, ang:-3, spin:2, s2:null, tip:'🎒 小学：投偏了怎么办？加上「右旋弧线」把冰壶优雅地弯回大本营！' },
    { id:'ce6', g:'elem', name:'⑥ 靶心百步穿杨', mu:0.020, v0:3.8, ang:0, spin:0, s2:null, tip:'🎒 小学终极局：精准控制停在红色靶心 18px 内，拿下 100 分大满贯！' },
    // 初中 6 套
    { id:'cm1', g:'mid', name:'① 动能定理精准刹车', mu:0.026, v0:4.5, ang:0, spin:0, s2:null, tip:'🏫 初中（W = -μmgs = 0 - ½mv₀²）：先用公式算出 s = v₀²/(2μg)，一投定圆心！' },
    { id:'cm2', g:'mid', name:'② 守门黄壶正面清障', mu:0.024, v0:4.9, ang:0, spin:0, s2:{x:575,y:155,m:20}, tip:'🏫 初中（力的相互作用）：正撞对手守在大本营里的黄壶，把黄壶顶出圈外！' },
    { id:'cm3', g:'mid', name:'③ 绕开前场防守壶', mu:0.022, v0:4.3, ang:-4, spin:3, s2:{x:430,y:155,m:20}, tip:'🏫 初中（曲线运动）：中线有防守壶挡路！调好偏角 + 旋壶弧线绕过它溜进圆心！' },
    { id:'cm4', g:'mid', name:'④ 大质量重壶冲击', mu:0.025, v0:5.0, ang:0, spin:0, s2:{x:600,y:155,m:14}, tip:'🏫 初中（惯性与质量）：把红壶质量调到 28kg 撞击 14kg 轻黄壶，观察碰撞后红壶继续前进！' },
    { id:'cm5', g:'mid', name:'⑤ 边线反弹几何局', mu:0.020, v0:5.2, ang:-7, spin:2, s2:{x:510,y:145,m:20}, tip:'🏫 初中（反射角=入射角）：利用上方冰道边墙反弹绕过障碍进营！' },
    { id:'cm6', g:'mid', name:'⑥ 双区变速控距赛', mu:0.032, v0:4.8, ang:1, spin:-1, s2:{x:635,y:155,m:20}, tip:'🏫 初中挑战：对手壶卡在圆心后方，轻磕对手壶停在圆心拿下 100 分！' },
    // 高中 6 套
    { id:'ch1', g:'high', name:'① 经典等质量弹性正碰', mu:0.022, v0:4.8, ang:0, spin:0, s2:{x:590,y:155,m:20}, tip:'🎓 高中（动量守恒 m₁v₁=m₁v₁\'+m₂v₂\'）：等质量弹性正碰交换速度，红壶定停圆心、黄壶飞出！' },
    { id:'ch2', g:'high', name:'② 轻撞重反弹验证', mu:0.022, v0:5.2, ang:0, spin:0, s2:{x:560,y:155,m:30}, tip:'🎓 高中（弹性碰撞特例）：把红壶质量调到 12kg 撞 30kg 重黄壶，观察红壶反向弹回！' },
    { id:'ch3', g:'high', name:'③ 斜碰矢量动量分解', mu:0.022, v0:5.1, ang:2, spin:-1, s2:{x:585,y:168,m:20}, tip:'🎓 高中（二维动量守恒）：斜向击打黄壶侧面，按 90° 分离角将黄壶清出大本营！' },
    { id:'ch4', g:'high', name:'④ 冬奥弧线旋球绝杀', mu:0.018, v0:4.0, ang:-5, spin:4, s2:{x:470,y:148,m:20}, tip:'🎓 高中（马格努斯/冰面非对称摩擦旋壶）：大弧线绕过前场防守壶精准落入圆心！' },
    { id:'ch5', g:'high', name:'⑤ 高速 Takeout 暴力清场', mu:0.016, v0:6.2, ang:0, spin:0, s2:{x:600,y:155,m:22}, tip:'🎓 高中（高动能碰撞）：高速清掉圆心黄壶，注意控制红壶不要冲出底线犯规！' },
    { id:'ch6', g:'high', name:'⑥ 冬奥金牌决赛决胜局', mu:0.017, v0:4.4, ang:3, spin:-3, s2:{x:540,y:165,m:20}, tip:'🎓 高中大师局：结合斜碰、左旋弧线与中途扫冰，打出教科书级冠军一投！' }
  ];

  window.cuRenderBlueprints = function (g) {
    const bar = document.getElementById('cuBlueprintBar');
    if (!bar) return;
    const list = CU_BLUEPRINTS.filter(x => x.g === g);
    bar.innerHTML = list.map(b =>
      `<button type="button" class="btn btn-sm btn-outline-info rounded-pill px-3 fw-bold text-dark" style="background:#f0f9ff" onclick="cuLoadBlueprint('${b.id}')">${b.name}</button>`
    ).join('');
  };

  window.cuLoadBlueprint = function (id) {
    const b = CU_BLUEPRINTS.find(x => x.id === id);
    if (!b) return;
    if (typeof cuReset === 'function') cuReset();
    if (typeof cuMu !== 'undefined') cuMu = b.mu;
    if (typeof cuV0 !== 'undefined') cuV0 = b.v0;
    if (typeof cuAng !== 'undefined') cuAng = b.ang;
    if (typeof cuSpin !== 'undefined') cuSpin = b.spin;
    const vEl = document.getElementById('cuValV0'); if (vEl) vEl.textContent = b.v0.toFixed(1) + ' m/s';
    const mEl = document.getElementById('cuValMu'); if (mEl) mEl.textContent = b.mu.toFixed(3);
    const aEl = document.getElementById('cuValAng'); if (aEl) aEl.textContent = b.ang + '°';
    const sEl = document.getElementById('cuValSpin'); if (sEl) sEl.textContent = b.spin === 0 ? '0 (直行)' : (b.spin > 0 ? '+' + b.spin + ' 右旋弧线' : b.spin + ' 左旋弧线');
    if (typeof cuS2 !== 'undefined') {
      if (b.s2) { cuS2.active = true; cuS2.x = b.s2.x; cuS2.y = b.s2.y; cuS2.m = b.s2.m || 20; cuS2.vx = 0; cuS2.vy = 0; }
      else { cuS2.active = false; }
    }
    const fc = document.getElementById('cuFormulaCard');
    if (fc) fc.innerHTML = `<strong>📐 当前战术图纸《${b.name}》：</strong><br>${b.tip}`;
    const st = document.getElementById('cuStatusBadge');
    if (st) { st.className = 'badge bg-info text-dark rounded-pill px-3 py-1'; st.textContent = `📐 已载入图纸：${b.name}，点击「🚀 投出冰壶」开始！`; }
    if (typeof cuDraw === 'function') cuDraw();
    if (window.ZXCreative) ZXCreative.sfx('pop');
  };

  // 挂钩 cuSetGrade，切换学段自动刷新 6 套对应冰壶战术图纸
  const _origCuSetGrade = window.cuSetGrade;
  if (typeof _origCuSetGrade === 'function') {
    window.cuSetGrade = function (g) {
      _origCuSetGrade(g);
      window.cuRenderBlueprints(g);
    };
  }

  // 增强冰壶物理步进：增加实时动能 Ek 显示 + 未过前掷线/冲出底线犯规报警！
  const _origCuDraw = window.cuDraw;
  if (typeof _origCuDraw === 'function') {
    window.cuDraw = function () {
      _origCuDraw();
      const cvs = document.getElementById('cuCanvas');
      if (!cvs || typeof cuS1 === 'undefined') return;
      const ctx = cvs.getContext('2d');
      // 绘制实时动能条 & 出界底线
      const v1 = Math.hypot(cuS1.vx || 0, cuS1.vy || 0);
      const ek = 0.5 * (cuS1.m || 20) * v1 * v1;
      const ekPct = Math.min(100, (ek / 420) * 100);
      ctx.save();
      ctx.strokeStyle = '#dc2626'; ctx.lineWidth = 2; ctx.setLineDash([4, 4]);
      ctx.beginPath(); ctx.moveTo(735, 0); ctx.lineTo(735, 310); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = '#dc2626'; ctx.font = 'bold 10px sans-serif'; ctx.fillText('出界底线', 692, 16);
      // 左下角实时动能条
      ctx.fillStyle = 'rgba(15,23,42,.78)';
      ctx.fillRect(10, 274, 175, 26);
      ctx.fillStyle = '#38bdf8';
      ctx.fillRect(14, 290, 1.65 * ekPct, 6);
      ctx.fillStyle = '#f8fafc'; ctx.font = 'bold 10.5px sans-serif';
      ctx.fillText(`⚡ 动能 Ek=${ek.toFixed(0)}J · μ=${(typeof cuSweeping !== 'undefined' && cuSweeping ? cuMu * 0.52 : cuMu).toFixed(3)}`, 14, 286);
      // 若冰壶正在运动，画速度矢量箭头
      if (v1 > 0.15) {
        ctx.strokeStyle = '#ef4444'; ctx.lineWidth = 2.5;
        ctx.beginPath(); ctx.moveTo(cuS1.x, cuS1.y); ctx.lineTo(cuS1.x + cuS1.vx * 14, cuS1.y + cuS1.vy * 14); ctx.stroke();
      }
      ctx.restore();

      // 犯规实时检测（静止后未过前掷线 或 滑行冲出底线）
      if (typeof cuRunning !== 'undefined' && !cuRunning && cuS1.x > 65) {
        const b = document.getElementById('cuStatusBadge');
        if (cuS1.x < 155) {
          if (b && !b.dataset.foulWarned) {
            b.dataset.foulWarned = '1';
            b.className = 'badge bg-danger rounded-pill px-3 py-1';
            b.textContent = '🚨 犯规报警：未过前掷线 (Hog Line)！初速度 v₀ 太小，请调大推力再投！';
            playAlarmSiren('foul');
          }
        } else if (cuS1.x >= 735) {
          if (b && !b.dataset.foulWarned) {
            b.dataset.foulWarned = '1';
            b.className = 'badge bg-danger rounded-pill px-3 py-1';
            b.textContent = '🚨 出界报警：动能过剩冲出底线！请调小初速度 v₀ 或减少扫冰！';
            playAlarmSiren('foul');
          }
        }
      } else {
        const b = document.getElementById('cuStatusBadge');
        if (b) delete b.dataset.foulWarned;
      }
    };
  }

  // ==================== 5. 1-9年级标准电子百拼 150 件全套零件箱 + 分类搜索 + 拖拽拼装 + 一键 × 秒拆 ====================
  const FULL_SC_PARTS = (Array.isArray(window.ZX_SNAP_PARTS_150) && window.ZX_SNAP_PARTS_150.length)
    ? window.ZX_SNAP_PARTS_150
    : [
      { id:'bat',   code:'B1',  cat:'电源', g:'elem', role:'bat',   ico:'🔋', name:'1.5V电池盒', desc:'提供直流电能', r:0 },
      { id:'wire',  code:'W2',  cat:'导线', g:'elem', role:'wire',  ico:'🔌', name:'2扣按扣导线', desc:'传导电流连线', r:0 },
      { id:'sw',    code:'S1',  cat:'开关', g:'elem', role:'sw',    ico:'🔘', name:'拨动总开关', desc:'点击通断开关', r:0 },
      { id:'led',   code:'L1',  cat:'灯光', g:'elem', role:'led',   ico:'💡', name:'2.5V小灯泡', desc:'电流变光亮度', r:15 },
      { id:'fan',   code:'M1',  cat:'动力', g:'elem', role:'fan',   ico:'🌀', name:'直流电机风扇', desc:'电变高速风力', r:20 },
      { id:'buzz',  code:'SP1', cat:'声学', g:'elem', role:'buzz',  ico:'🔊', name:'8Ω动圈小喇叭', desc:'通电实时发声', r:25 },
      { id:'res',   code:'RP1', cat:'电阻传感', g:'elem', role:'res', ico:'🎚️', name:'滑动变阻器', desc:'滑块无级调流', r:20 },
      { id:'ldr',   code:'RP3', cat:'电阻传感', g:'elem', role:'ldr', ico:'☀️', name:'光敏电阻', desc:'暗通亮断路灯', r:15 },
      { id:'diode', code:'D11', cat:'芯片仪表', g:'elem', role:'diode', ico:'➡️', name:'整流二极管', desc:'单向导电保护', r:5 },
      { id:'cap',   code:'C4',  cat:'电阻传感', g:'elem', role:'cap', ico:'⚡', name:'100μF储能电容', desc:'储能滤波延时', r:10 },
      { id:'and',   code:'IC1', cat:'芯片仪表', g:'elem', role:'and', ico:'🧠', name:'与门(AND)芯片', desc:'双开关全通才亮', r:10 },
      { id:'erase', code:'DEL', cat:'工具', g:'elem', role:'erase', ico:'🧽', name:'批量拆件', desc:'点格子快速移除零件', r:0 }
    ];

  const SC_PART_BY_ID = Object.create(null);
  FULL_SC_PARTS.forEach(p => { SC_PART_BY_ID[p.id] = p; });
  const SC_PART_CATS = ['全部', '电源', '导线', '开关', '灯光', '声学', '动力', '电阻传感', '芯片仪表'];
  let scPartGrade = 'elem'; // 默认小学1-6年级(126件)，可一键切换1-9年级全套(150件)
  let scPartCat = '全部';
  let scPartQuery = '';

  // 合并进全局 SC_PARTS（兼容原有 12 个基础零件 ID + 扩展到 1-9 年级 150 件完整配置）
  if (typeof SC_PARTS !== 'undefined' && Array.isArray(SC_PARTS)) {
    SC_PARTS.length = 0;
    FULL_SC_PARTS.forEach(p => SC_PARTS.push(p));
  }

  let _scDragPayload = null;
  let _scMusicTimer = null;
  function scUpdateMusicIc(active) {
    if (!active || !_scSoundEnabled) {
      if (_scMusicTimer) { clearInterval(_scMusicTimer); _scMusicTimer = null; }
      return;
    }
    if (_scMusicTimer) return;
    const melody = [523, 587, 659, 784, 659, 784, 1046, 784];
    let idx = 0;
    const playStep = () => {
      if (!_scSoundEnabled) return;
      const ctx = _getAudio();
      if (!ctx) return;
      try {
        const osc = ctx.createOscillator(), g = ctx.createGain();
        osc.type = 'sine';
        osc.frequency.setValueAtTime(melody[idx % melody.length], ctx.currentTime);
        g.gain.setValueAtTime(0.08, ctx.currentTime);
        g.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.24);
        osc.connect(g); g.connect(ctx.destination);
        osc.start(); osc.stop(ctx.currentTime + 0.25);
        idx++;
      } catch (_) {}
    };
    playStep();
    _scMusicTimer = setInterval(playStep, 300);
  }

  // 撤销 / 重做历史栈 + 3D 视角切换 + 实时 BOM 清单 + 随机创意挑战
  const _scUndoStack = [];
  const _scRedoStack = [];
  function _scCloneGrid() {
    if (typeof scGrid === 'undefined') return null;
    return scGrid.map(row => row.map(cell => cell ? { ...cell } : null));
  }
  function scPushHistory() {
    const snap = _scCloneGrid();
    if (!snap) return;
    _scUndoStack.push(snap);
    if (_scUndoStack.length > 30) _scUndoStack.shift();
    _scRedoStack.length = 0;
  }
  window.scUndo = function () {
    if (!_scUndoStack.length || typeof scGrid === 'undefined') {
      if (window.ZXCreative) ZXCreative.toast('已回到最初状态啦');
      return;
    }
    _scRedoStack.push(_scCloneGrid());
    const prev = _scUndoStack.pop();
    for (let r = 0; r < 5; r++) for (let c = 0; c < 6; c++) scGrid[r][c] = prev[r][c];
    if (window.ZXCreative) ZXCreative.sfx('pop');
    scRenderBoard(); scSimulate();
  };
  window.scRedo = function () {
    if (!_scRedoStack.length || typeof scGrid === 'undefined') {
      if (window.ZXCreative) ZXCreative.toast('没有可重做的步骤了');
      return;
    }
    _scUndoStack.push(_scCloneGrid());
    const next = _scRedoStack.pop();
    for (let r = 0; r < 5; r++) for (let c = 0; c < 6; c++) scGrid[r][c] = next[r][c];
    if (window.ZXCreative) ZXCreative.sfx('pop');
    scRenderBoard(); scSimulate();
  };
  window.scToggle3DView = function (btn) {
    const stage = document.getElementById('scBoardStage');
    if (!stage) return;
    const is3d = stage.classList.toggle('is-3d');
    if (btn) btn.textContent = is3d ? '🧊 3D立体：开' : '📐 2D平面：开';
    if (window.ZXCreative) ZXCreative.sfx('pop');
  };

  const SC_CREATIVE_CHALLENGES = [
    { title:'🏠 卧室台灯电路', desc:'自由拼出：1 个电源 + 1 个开关 + 1 个灯光零件，闭合开关让台灯发光！', check:(s) => s.closed && s.hasBat && s.swOn >= 1 && (s.loads || []).includes('led') },
    { title:'🌬️ 夏日清凉小风扇', desc:'自由拼出：1 个电源 + 1 个开关 + 1 个动力风扇零件，通电让风叶呼呼转动！', check:(s) => s.closed && s.hasBat && s.swOn >= 1 && (s.loads || []).includes('fan') },
    { title:'🎶 派对声光小音箱', desc:'自由拼出：同时包含灯光（小灯泡/RGB）+ 声学（喇叭/音乐芯片）的闭合电路！', check:(s) => s.closed && s.hasBat && (s.loads || []).includes('led') && (s.loads || []).includes('buzz') },
    { title:'🌙 智能光控小路灯', desc:'放入 1 个光敏电阻 + 1 个灯光零件，调暗环境光照让路灯自动亮起来！', check:(s) => s.closed && s.hasBat && s.hasLdr && (s.loads || []).includes('led') },
    { title:'🎛️ 无级调光护眼灯', desc:'放入 1 个电阻/变阻器 + 1 个灯光零件，用滑块安全控流护眼发光！', check:(s) => s.closed && s.hasBat && s.hasRes && (s.loads || []).includes('led') },
    { title:'🔐 双开关安防警报', desc:'放入 1 个与门(AND) + 2 个开关 + 1 个发声/灯光零件，两把锁全开才触发！', check:(s) => s.closed && s.hasBat && s.hasAnd && s.swOn >= 2 }
  ];
  let _scCurChallenge = null;
  window.scRandomChallenge = function () {
    const ch = SC_CREATIVE_CHALLENGES[Math.floor(Math.random() * SC_CREATIVE_CHALLENGES.length)];
    _scCurChallenge = ch;
    const bar = document.getElementById('scMissionBar');
    const txt = document.getElementById('scMissionTxt');
    if (bar && txt) {
      bar.style.display = 'flex';
      txt.innerHTML = `🎲 创意自由挑战【${ch.title}】：${ch.desc}`;
    }
    if (window.ZXCreative) { ZXCreative.sfx('pop'); ZXCreative.toast(`🎲 新挑战：${ch.title}`); }
  };
  const _origVerifyMission = window.scVerifyMission;
  window.scVerifyMission = function () {
    if (_scCurChallenge) {
      const s = (typeof scLastSim !== 'undefined' && scLastSim) ? scLastSim : {};
      if (_scCurChallenge.check(s)) {
        const name = _scCurChallenge.title;
        _scCurChallenge = null;
        const bar = document.getElementById('scMissionBar');
        if (bar) bar.style.display = 'none';
        if (window.ZXCreative) {
          ZXCreative.sfx('win');
          ZXCreative.reward('snap_creative_challenge', 25, `🎉 创意挑战《${name}》验收通过！`);
        }
      } else {
        if (window.ZXCreative) ZXCreative.toast('❌ 还没完全满足挑战条件哦，检查零件是否齐全并闭合回路！');
      }
      return;
    }
    if (typeof _origVerifyMission === 'function') _origVerifyMission();
  };

  function scUpdateBomBar() {
    const bar = document.getElementById('scBomBar');
    if (!bar || typeof scGrid === 'undefined') return;
    const counts = Object.create(null);
    let total = 0;
    for (let r = 0; r < 5; r++) for (let c = 0; c < 6; c++) {
      const cell = scGrid[r][c];
      if (!cell) continue;
      counts[cell.type] = (counts[cell.type] || 0) + 1;
      total++;
    }
    if (!total) {
      bar.innerHTML = '<span style="color:#64748b">📋 当前底板空空如也：从右侧 150 件零件箱拖入电源、导线、开关和灯泡开始拼装吧！</span>';
      return;
    }
    const chips = Object.keys(counts).map(id => {
      const m = SC_PART_BY_ID[id];
      return `<span style="background:rgba(30,41,59,.9);border:1px solid #334155;border-radius:999px;padding:1px 7px;color:#e2e8f0">${m ? m.ico : ''} ${m ? m.name : id} <strong style="color:#38bdf8">×${counts[id]}</strong></span>`;
    }).join('');
    bar.innerHTML = `<span style="color:#fde047;font-weight:900">📋 用料清单（${total}件）：</span>${chips}`;
  }

  // 零件自由旋转（0°/90°/180°/270°） + 快捷键 R + AI 智能一键补线修复
  let _scLastFocus = null;
  window.scRotateCell = function (r, c, ev) {
    if (ev) { ev.stopPropagation(); ev.preventDefault(); }
    if (typeof scGrid === 'undefined' || !scGrid[r] || !scGrid[r][c]) return;
    scPushHistory();
    scGrid[r][c].rot = ((scGrid[r][c].rot || 0) + 90) % 360;
    _scLastFocus = [r, c];
    if (window.ZXCreative) ZXCreative.sfx('pop');
    scRenderBoard(); scSimulate();
  };
  window.scRotateSelected = function () {
    if (_scLastFocus && typeof scGrid !== 'undefined' && scGrid[_scLastFocus[0]] && scGrid[_scLastFocus[0]][_scLastFocus[1]]) {
      scRotateCell(_scLastFocus[0], _scLastFocus[1]);
      return;
    }
    if (typeof scGrid !== 'undefined') {
      for (let r = 0; r < 5; r++) for (let c = 0; c < 6; c++) {
        if (scGrid[r][c]) { scRotateCell(r, c); return; }
      }
    }
    if (window.ZXCreative) ZXCreative.toast('请先在底板上放一个零件，再点 ↻ 或按 R 键自由旋转方向！');
  };
  document.addEventListener('keydown', function (e) {
    if ((e.key === 'r' || e.key === 'R') && !/INPUT|TEXTAREA|SELECT/.test((document.activeElement && document.activeElement.tagName) || '')) {
      const snap = document.getElementById('slSnapStudio');
      if (snap && snap.style.display !== 'none') scRotateSelected();
    }
  });

  window.scAiAutoFix = function () {
    if (typeof scGrid === 'undefined') return;
    scPushHistory();
    const s = (typeof scLastSim !== 'undefined' && scLastSim) ? scLastSim : {};
    let msg = '';
    if (scBatteryPct <= 0) {
      scRechargeBattery();
      msg = '✨ AI 已为你更换满电新电池（100%）！';
    } else if (!s.hasBat) {
      scGrid[1][1] = { type: 'bat', on: true, rot: 0 };
      msg = '✨ AI 发现缺少电源，已自动在 (2,2) 放入 1.5V 电池盒！';
    } else if (s.short) {
      let fixed = false;
      for (let r = 0; r < 5 && !fixed; r++) for (let c = 0; c < 6 && !fixed; c++) {
        const cell = scGrid[r][c];
        const m = cell ? SC_PART_BY_ID[cell.type] : null;
        if (cell && ((m && m.role === 'wire') || cell.type === 'wire')) {
          scGrid[r][c] = { type: 'led', on: true, rot: 0 };
          fixed = true;
        }
      }
      msg = fixed
        ? '✨ AI 检测到短路风险！已自动将一段导线替换为 2.5V 小灯泡作为保护负载，回路安全通电！'
        : '✨ AI 提示：请在电池与导线之间串联小灯泡或电阻防止短路！';
    } else if (!s.closed) {
      let toggled = false;
      for (let r = 0; r < 5; r++) for (let c = 0; c < 6; c++) {
        const cell = scGrid[r][c];
        const m = cell ? SC_PART_BY_ID[cell.type] : null;
        if (cell && ((m && m.role === 'sw') || cell.type === 'sw') && !cell.on) {
          cell.on = true; toggled = true;
        }
      }
      if (toggled) {
        msg = '✨ AI 发现电路里有断开的开关，已自动帮你全部闭合！';
      } else {
        // 自动沿着标准矩形回路补齐缺口导线
        const ring = [[1,1,'bat'],[1,2,'wire'],[1,3,'sw'],[1,4,'wire'],[2,4,'led'],[3,4,'wire'],[3,3,'wire'],[3,2,'wire'],[3,1,'wire'],[2,1,'wire']];
        let filled = 0;
        ring.forEach(([r, c, tp]) => {
          if (!scGrid[r][c]) { scGrid[r][c] = { type: tp, on: true, rot: 0 }; filled++; }
        });
        msg = filled > 0
          ? `✨ AI 检测到回路断路，已智能补齐 ${filled} 处按扣连接，闭合回路成功点亮！`
          : '✨ 当前电路已尝试智能重连，可切换任意 24 套图纸对比接线！';
      }
    } else {
      msg = '🎉 AI 诊断通过：当前闭合回路非常标准，电压电流都在安全范围内！';
    }
    scRenderBoard(); scSimulate();
    if (window.ZXCreative) { ZXCreative.sfx('win'); ZXCreative.toast(msg); ZXCreative.speak(msg.replace(/[✨🎉]/g, '')); }
  };

  // 一键移除单个格子上的零件（点左上角精致圆 × 或右键即秒拆！）
  window.scQuickRemoveCell = function (r, c, ev) {
    if (ev) { ev.stopPropagation(); ev.preventDefault(); }
    if (typeof scGrid === 'undefined' || !scGrid[r] || !scGrid[r][c]) return;
    scPushHistory();
    scGrid[r][c] = null;
    if (window.ZXCreative) ZXCreative.sfx('pop');
    if (typeof scRenderBoard === 'function') scRenderBoard();
    if (typeof scSimulate === 'function') scSimulate();
  };

  window.scDragStartPart = function (partId, ev) {
    _scDragPayload = { from: 'tray', partId };
    if (ev && ev.dataTransfer) { ev.dataTransfer.setData('text/plain', partId); ev.dataTransfer.effectAllowed = 'copy'; }
    if (typeof scPickTool === 'function') scPickTool(partId);
  };
  window.scDragStartCell = function (r, c, ev) {
    if (typeof scGrid === 'undefined' || !scGrid[r][c]) return;
    _scDragPayload = { from: 'board', r, c, cell: { ...scGrid[r][c] } };
    if (ev && ev.dataTransfer) { ev.dataTransfer.setData('text/plain', scGrid[r][c].type); ev.dataTransfer.effectAllowed = 'move'; }
  };
  window.scDragOverCell = function (el, ev) {
    ev.preventDefault();
    if (el) el.classList.add('drag-over');
  };
  window.scDragLeaveCell = function (el) {
    if (el) el.classList.remove('drag-over');
  };
  window.scDropOnCell = function (r, c, el, ev) {
    ev.preventDefault();
    if (el) el.classList.remove('drag-over');
    if (!_scDragPayload || typeof scGrid === 'undefined') return;
    scPushHistory();
    if (_scDragPayload.from === 'tray') {
      if (_scDragPayload.partId === 'erase') scGrid[r][c] = null;
      else scGrid[r][c] = { type: _scDragPayload.partId, on: true };
    } else if (_scDragPayload.from === 'board') {
      const sr = _scDragPayload.r, sc = _scDragPayload.c;
      if (sr === r && sc === c) return;
      const targetOld = scGrid[r][c];
      scGrid[r][c] = _scDragPayload.cell;
      scGrid[sr][sc] = targetOld || null; // 支持直接交换两个零件位置，改模板超顺手！
    }
    _scDragPayload = null;
    if (window.ZXCreative) ZXCreative.sfx('bead_snap');
    if (typeof scRenderBoard === 'function') scRenderBoard();
    if (typeof scSimulate === 'function') scSimulate();
  };

  function _scGradePool() {
    return FULL_SC_PARTS.filter(p => p.id !== 'erase' && (scPartGrade === 'all' || p.g === 'elem'));
  }

  function scRenderPartCatTabs() {
    const tabs = document.getElementById('scPartCatTabs');
    const badge = document.getElementById('scPartCountBadge');
    const pool = _scGradePool();
    if (badge) badge.textContent = `${pool.length}件`;
    const bElem = document.getElementById('scPgElem');
    const bAll = document.getElementById('scPgAll');
    if (bElem && bAll) {
      bElem.className = scPartGrade === 'elem'
        ? 'btn btn-xs btn-warning rounded-pill px-2 py-0 fw-bold text-dark'
        : 'btn btn-xs btn-outline-secondary rounded-pill px-2 py-0 fw-bold';
      bAll.className = scPartGrade === 'all'
        ? 'btn btn-xs btn-primary rounded-pill px-2 py-0 fw-bold text-white'
        : 'btn btn-xs btn-outline-primary rounded-pill px-2 py-0 fw-bold';
    }
    if (!tabs) return;
    tabs.innerHTML = SC_PART_CATS.map(cat => {
      const cnt = cat === '全部' ? pool.length : pool.filter(p => p.cat === cat).length;
      const act = scPartCat === cat;
      return `<button type="button" onclick="scSetPartCat('${cat}')" style="border:1px solid ${act ? '#f59e0b' : '#e2e8f0'};background:${act ? '#fef3c7' : '#fff'};color:${act ? '#92400e' : '#475569'};border-radius:999px;padding:2px 8px;font-size:10.5px;font-weight:800;cursor:pointer">${cat}(${cnt})</button>`;
    }).join('');
  }

  window.scSetPartGrade = function (g) {
    scPartGrade = (g === 'all') ? 'all' : 'elem';
    scRenderPartCatTabs();
    scRenderFullPartsTray();
    if (window.ZXCreative) ZXCreative.sfx('pop');
  };

  window.scSetPartCat = function (cat) {
    scPartCat = cat || '全部';
    scRenderPartCatTabs();
    scRenderFullPartsTray();
    if (window.ZXCreative) ZXCreative.sfx('pop');
  };

  window.scFilterPartsSearch = function (q) {
    scPartQuery = String(q || '').trim().toLowerCase();
    scRenderFullPartsTray();
  };

  function scRenderFullPartsTray() {
    const tray = document.getElementById('scPartsTray');
    if (!tray) return;
    const pool = _scGradePool();
    let list = pool.filter(p => {
      if (scPartCat !== '全部' && p.cat !== scPartCat) return false;
      if (scPartQuery) {
        const hay = `${p.name} ${p.code} ${p.cat} ${p.desc} ${p.id}`.toLowerCase();
        if (!hay.includes(scPartQuery)) return false;
      }
      return true;
    });
    const erasePart = SC_PART_BY_ID['erase'];
    if (erasePart && !scPartQuery) list = list.concat([erasePart]);
    if (!list.length) {
      tray.innerHTML = `<div class="text-muted small py-2 px-1" style="grid-column:1/-1">未找到匹配「${scPartQuery}」的零件，可切换到「🌟 1-9年级全套(150件)」或清空搜索词。</div>`;
      return;
    }
    const has3d = !!(window.ZXSnap3D && window.ZXSnap3D.renderPartSvg);
    tray.innerHTML = list.map(p => {
      const active = (typeof scTool !== 'undefined' && p.id === scTool);
      const isDel = p.id === 'erase';
      const isMid = p.g === 'mid';
      const svgThumb = (!isDel && has3d)
        ? window.ZXSnap3D.renderPartSvg(p, { mini: true, on: true, live: false })
        : `<span style="font-size:24px">${p.ico}</span>`;
      return `<button type="button" id="scPart_${p.id}" class="sc-part-card-3d ${active ? 'active' : ''} ${isDel ? 'is-del' : ''}" draggable="true" ondragstart="scDragStartPart('${p.id}',event)" onclick="scPickTool('${p.id}')" title="${p.code} ${p.name}（${p.cat}${isMid ? '·初中进阶' : '·小学标准'}）：${p.desc} — 可点击选中或直接拖到底板">
        <span class="sc-card-svg">${svgThumb}</span>
        <span class="sc-card-code">${p.code}</span>
        <span class="sc-card-name">${p.name}</span>
      </button>`;
    }).join('');
  }

  // 重写 scInit，确保切换到电子百拼标签时渲染完整 126/150 件分类零件箱而非原始未分类列表
  window.scInit = function () {
    scRenderPartCatTabs();
    scRenderFullPartsTray();
    if (typeof scFilterGrade === 'function') scFilterGrade('elem');
    if (typeof scLoadBlueprint === 'function') scLoadBlueprint('e1');
  };

  // 重写 scRenderBoard：1:1 真实 3D 透明亚克力底板 + 实体 3D SVG 电子百拼零件（绿电池盒/宝蓝互联导线/绿拨动开关/玻璃灯泡/红电机/紫芯片）
  window.scRenderBoard = function () {
    const bd = document.getElementById('scBoard');
    if (!bd || typeof scGrid === 'undefined') return;
    const has3d = !!(window.ZXSnap3D && window.ZXSnap3D.renderPartSvg);
    const isLiveNow = (scFlowState === 'live' || scFlowState === 'overload');
    let html = '';
    for (let r = 0; r < 5; r++) {
      for (let c = 0; c < 6; c++) {
        const cell = scGrid[r][c];
        const meta = cell ? (SC_PART_BY_ID[cell.type] || FULL_SC_PARTS.find(p => p.id === cell.type)) : null;
        const role = meta ? (meta.role || cell.type) : (cell ? cell.type : '');
        const isSwitchLike = cell && role === 'sw';
        const delBtn = cell ? `<button type="button" class="sc-del-btn" title="点击移除此零件（或右键秒拆）" onclick="scQuickRemoveCell(${r},${c},event)">×</button>` : '';
        const rotBtn = cell ? `<button type="button" class="sc-rot-btn" title="顺时针旋转 90°（快捷键 R）" onclick="scRotateCell(${r},${c},event)">↻</button>` : '';
        const rotDeg = (cell && cell.rot) ? cell.rot : 0;
        let cellExtraCls = '';
        let innerHtml = '';
        if (!cell) {
          innerHtml = `<span class="sc-peg-stud"></span>`;
        } else {
          cellExtraCls = `brick-${role}` + (isSwitchLike && !cell.on ? ' sw-off' : '');
          if (role === 'wire') {
            // 真实电子百拼宝蓝按扣导线：自动检测上下左右相邻零件，直接浮贴在透明底板上无缝延伸！
            const hasT = r > 0 && !!scGrid[r - 1][c];
            const hasB = r < 4 && !!scGrid[r + 1][c];
            const hasL = c > 0 && !!scGrid[r][c - 1];
            const hasR = c < 5 && !!scGrid[r][c + 1];
            const anyNb = hasT || hasB || hasL || hasR;
            const arms = (hasT ? '<span class="sc-wire-arm arm-t"></span>' : '')
              + (hasB ? '<span class="sc-wire-arm arm-b"></span>' : '')
              + (hasL || !anyNb ? '<span class="sc-wire-arm arm-l"></span>' : '')
              + (hasR || !anyNb ? '<span class="sc-wire-arm arm-r"></span>' : '');
            innerHtml = `<div class="sc-rot-wrap" style="transform:rotate(${rotDeg}deg)">${arms}<span class="sc-snap-rivet"></span></div>`;
          } else if (has3d) {
            innerHtml = `<div class="sc-rot-wrap" style="transform:rotate(${rotDeg}deg)">${window.ZXSnap3D.renderPartSvg(meta || { role, code: cell.type }, { on: cell.on !== false, live: isLiveNow })}</div>`;
          } else {
            innerHtml = `<div class="sc-rot-wrap" style="transform:rotate(${rotDeg}deg)"><span class="sc-ico">${meta ? meta.ico : '🧩'}</span></div>`;
          }
        }
        const tipTitle = cell && meta ? `${meta.code} ${meta.name}（${rotDeg}°）：${meta.desc}（悬停点 ↻ 旋转方向、× 或右键秒拆）` : '空按扣孔位：点击或拖入零件拼装';
        html += `<div class="sc-cell ${cell ? 'has ' + cellExtraCls : ''}" id="scC_${r}_${c}" title="${tipTitle}" ${cell ? 'draggable="true" ondragstart="scDragStartCell(' + r + ',' + c + ',event)"' : ''} ondragover="scDragOverCell(this,event)" ondragleave="scDragLeaveCell(this)" ondrop="scDropOnCell(${r},${c},this,event)" oncontextmenu="scQuickRemoveCell(${r},${c},event)" onclick="scClickCell(${r},${c})">
          ${delBtn}${rotBtn}
          ${innerHtml}
        </div>`;
      }
    }
    bd.innerHTML = html;
    scUpdateBomBar();
  };

  // 重写 scClickCell：支持所有 role==='sw' 开关类（18种开关/继电器）点击切换通断 + 任意 150 件零件安装 + 撤销记录
  window.scClickCell = function (r, c) {
    if (typeof scGrid === 'undefined') return;
    scPushHistory();
    _scLastFocus = [r, c];
    const cur = scGrid[r][c];
    const curMeta = cur ? SC_PART_BY_ID[cur.type] : null;
    if (cur && ((curMeta && curMeta.role === 'sw') || cur.type === 'sw') && scTool !== 'erase') {
      cur.on = !cur.on;
      if (window.ZXCreative) ZXCreative.sfx('pop');
      scRenderBoard(); scSimulate();
      return;
    }
    if (scTool === 'erase') scGrid[r][c] = null;
    else scGrid[r][c] = { type: scTool, on: true, rot: 0 };
    if (window.ZXCreative) ZXCreative.sfx('bead_snap');
    scRenderBoard(); scSimulate();
  };

  // 增强 scSimulate：按 150 件全套零件的 role 自动映射到物理引擎（供电/导线/开关/灯效/动力/声学/音乐IC/电阻传感/逻辑芯片）
  const _proWrappedSim = window.scSimulate;
  window.scSimulate = function () {
    let hasMusic = false, hasSolar = false;
    const swapped = [];
    const roleMap = {
      bat: 'bat', wire: 'wire', sw: 'sw', led: 'led', rgb: 'led',
      fan: 'fan', buzz: 'buzz', music: 'buzz', res: 'res',
      ldr: 'ldr', diode: 'diode', cap: 'cap', and: 'and'
    };
    if (typeof scGrid !== 'undefined') {
      for (let r = 0; r < 5; r++) for (let c = 0; c < 6; c++) {
        const cell = scGrid[r][c];
        if (!cell) continue;
        const meta = SC_PART_BY_ID[cell.type];
        const role = meta ? meta.role : cell.type;
        if (role === 'music') hasMusic = true;
        if (cell.type === 'solar') hasSolar = true;
        const baseType = roleMap[role] || 'wire';
        if (cell.type !== baseType) {
          swapped.push([r, c, cell.type]);
          cell.type = baseType;
        }
      }
    }
    try {
      if (typeof _proWrappedSim === 'function') _proWrappedSim();
    } finally {
      swapped.forEach(([r, c, orig]) => { if (scGrid[r] && scGrid[r][c]) scGrid[r][c].type = orig; });
    }
    const liveNow = (scFlowState === 'live' || scFlowState === 'overload');
    if (hasMusic && liveNow) {
      scStopBuzzer();
      scUpdateMusicIc(true);
    } else {
      scUpdateMusicIc(false);
    }
    if (hasSolar && typeof scLight !== 'undefined' && scLight < 30 && liveNow) {
      const ab = document.getElementById('scAlarmBanner');
      if (ab) {
        ab.style.display = 'flex';
        ab.style.background = '#fefce8'; ab.style.borderColor = '#eab308'; ab.style.color = '#854d0e';
        ab.innerHTML = '<span>🔆 <strong>太阳能板光照偏弱：</strong>当前光照 &lt;30%，把右侧光照滑块调亮，太阳能供电更强劲！</span>';
      }
    }
  };

  // 初始化启动：更新电子百拼按钮计数 + 渲染 1-9 年级 150 件标准零件箱 + 冰壶战术图纸 + 启动电流流动动画循环
  function bootSciencePro() {
    const bElem = document.querySelector('#slSnapStudio button[onclick*="scFilterGrade(\'elem\'"]');
    const bMid = document.querySelector('#slSnapStudio button[onclick*="scFilterGrade(\'mid\'"]');
    const bHigh = document.querySelector('#slSnapStudio button[onclick*="scFilterGrade(\'high\'"]');
    if (bElem) bElem.textContent = '🎒 小学启蒙(8)';
    if (bMid) bMid.textContent = '🏫 初中物理(8)';
    if (bHigh) bHigh.textContent = '🎓 高中电路(8)';
    scRenderPartCatTabs();
    scRenderFullPartsTray();
    if (typeof scFilterGrade === 'function') scFilterGrade('elem');
    if (typeof scRenderBoard === 'function') scRenderBoard();
    if (typeof scSimulate === 'function') scSimulate();
    window.cuRenderBlueprints('elem');
    scUpdateBatteryUI();
    if (!scAnimRaf) scAnimRaf = requestAnimationFrame(scDrawFlowOverlay);
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => setTimeout(bootSciencePro, 120));
  else setTimeout(bootSciencePro, 120);
})();
