/* =====================================================================
 * 知序 AI 创意工坊共享旗舰引擎（音效 · 全屏烟花 · 智学积分/萌宠联动 · 奖励横幅）
 * ===================================================================== */
window.ZXCreative = (function () {
  var ctx = null;
  function sfx(kind) {
    try {
      var AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      if (!ctx) ctx = new AC();
      if (ctx.state === 'suspended') ctx.resume();
      var now = ctx.currentTime;
      function tone(f, d, dl, v, w) {
        var o = ctx.createOscillator(), g = ctx.createGain();
        o.type = w || 'triangle'; o.frequency.setValueAtTime(f, now + dl);
        g.gain.setValueAtTime(0.001, now + dl);
        g.gain.exponentialRampToValueAtTime(v || 0.18, now + dl + 0.015);
        g.gain.exponentialRampToValueAtTime(0.001, now + dl + d);
        o.connect(g); g.connect(ctx.destination);
        o.start(now + dl); o.stop(now + dl + d + 0.02);
      }
      if (kind === 'pop') { tone(560, 0.09, 0, 0.16, 'triangle'); tone(820, 0.11, 0.05, 0.16, 'sine'); }
      else if (kind === 'coin') { tone(987, 0.09, 0, 0.16, 'sine'); tone(1318, 0.18, 0.08, 0.18, 'triangle'); }
      else if (kind === 'win') { [523, 659, 784, 1046].forEach(function (f, i) { tone(f, 0.22, i * 0.08, 0.18, 'triangle'); }); }
      else if (kind === 'err') { tone(280, 0.14, 0, 0.14, 'sawtooth'); }
    } catch (_) {}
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

  function speak(text, lang) {
    try {
      if (!window.speechSynthesis) return;
      window.speechSynthesis.cancel();
      var u = new SpeechSynthesisUtterance(text);
      u.lang = lang || 'zh-CN'; u.rate = 1.0; u.pitch = 1.08;
      window.speechSynthesis.speak(u);
    } catch (_) {}
  }

  // 自动挂载「✨ 7大创意乐园极速直通车」悬浮胶囊条，任意模块 1 秒无缝互跳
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
    bar.style.cssText = 'max-width:1320px;margin:0 auto 12px;display:flex;gap:7px;overflow-x:auto;padding:4px 2px';
    bar.innerHTML = items.map(function (it) {
      var act = p.indexOf(it.url) === 0;
      return '<a href="' + it.url + '" style="flex:0 0 auto;text-decoration:none;border-radius:999px;padding:6px 14px;font-size:12px;font-weight:800;' +
        (act ? 'background:linear-gradient(135deg,#ec4899,#8b5cf6);color:#fff;box-shadow:0 5px 14px rgba(236,72,153,.26)' : 'background:#fff;color:#475569;border:1px solid #e2e8f0') + '">' + it.lbl + '</a>';
    }).join('');
    var host = document.querySelector('.bb-shell,.pb-shell,.gk-shell,.sl-shell,.sb-shell,.dt-shell');
    if (host && host.firstChild) host.insertBefore(bar, host.firstChild);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mountCreativeSwitcher);
  else mountCreativeSwitcher();

  return { sfx: sfx, fireworks: fireworks, toast: toast, reward: reward, speak: speak };
})();
