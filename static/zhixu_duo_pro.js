/* ============================================================================
 * 知序多邻国 · 1:1 多邻国旗舰闭环引擎 (zhixu_duo_pro.js)
 * 补齐正版多邻国 4 大核心高粘性玩法：
 *   1. 🎯 每日三任务 (Daily Quests)：赚XP / 连胜 / 闯关，实时进度条 + 领宝石/双倍药水/宝箱
 *   2. ⚡ 极速配对赛 (Match Madness)：60秒音阶递增闪电连连看，配对即无缝补新词
 *   3. 🎭 角色互动剧场 (Duolingo Stories)：拽姐 & 棕熊 & 莱拉双人有声情景剧 + 剧情问答
 *   4. 🛍️ 蓝宝石商店 (Gem Shop)：冰盾 / 满血红心 / 双倍经验药水 / 神秘拼图宝箱
 * ============================================================================ */
(function () {
  if (window.ZXDuoPro) return;

  var Q_KEY = 'zx_duo_quests_v1';

  function todayStr() {
    var d = new Date();
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  }

  function loadQuests() {
    var td = todayStr();
    try {
      var s = JSON.parse(localStorage.getItem(Q_KEY) || '{}') || {};
      if (s.day === td) return s;
    } catch (_) {}
    return {
      day: td,
      xp: 0, maxCombo: 0, lessons: 0,
      claimed: { q1: false, q2: false, q3: false }
    };
  }
  function saveQuests(q) {
    try { localStorage.setItem(Q_KEY, JSON.stringify(q)); } catch (_) {}
  }

  function getDuoState() {
    try { return (typeof duoState !== 'undefined' && duoState) ? duoState : null; } catch (_) { return null; }
  }
  function addGems(delta) {
    var ds = getDuoState();
    if (ds) {
      ds.gems = Math.max(0, (ds.gems || 0) + delta);
      if (typeof duoSave === 'function') duoSave();
      if (typeof duoRenderStats === 'function') duoRenderStats();
    }
  }
  function speakEn(txt) {
    if (typeof duoSpeak === 'function') { duoSpeak(txt, false); return; }
    try {
      if ('speechSynthesis' in window) {
        window.speechSynthesis.cancel();
        var u = new SpeechSynthesisUtterance(txt);
        u.lang = 'en-US'; u.rate = 0.94;
        window.speechSynthesis.speak(u);
      }
    } catch (_) {}
  }

  /* ── 1. 🎯 每日任务中心 (Daily Quests) ── */
  function openQuestsModal() {
    var old = document.getElementById('zxDuoProModal');
    if (old) old.remove();
    var q = loadQuests();
    var list = [
      { id: 'q1', ico: '⚡', title: '今日赚取 40 XP 经验值', cur: q.xp, target: 40, reward: '+20 💎 蓝宝石', onClaim: function () { addGems(20); } },
      { id: 'q2', ico: '🔥', title: '单局达成 5 连胜答对', cur: q.maxCombo, target: 5, reward: '⚡ 15分钟双倍经验', onClaim: function () { var ds = getDuoState(); if (ds) { ds.xp2x = true; if (typeof duoSave === 'function') duoSave(); } } },
      { id: 'q3', ico: '📚', title: '完成 2 节英语闯关课', cur: q.lessons, target: 2, reward: '🎁 1个黄金拼图宝箱', onClaim: function () {
        try {
          var vk = 'zx_duo_vivid_v1';
          var vs = JSON.parse(localStorage.getItem(vk) || '{}') || {};
          vs.chestsReady = Number(vs.chestsReady || 0) + 1;
          localStorage.setItem(vk, JSON.stringify(vs));
        } catch (_) {}
      } }
    ];
    var m = document.createElement('div');
    m.id = 'zxDuoProModal';
    m.style.cssText = 'position:fixed;inset:0;z-index:99998;background:rgba(15,23,42,.74);backdrop-filter:blur(8px);display:flex;align-items:center;justify-content:center;padding:14px';
    m.onclick = function (e) { if (e.target === m) m.remove(); };
    var rows = list.map(function (it) {
      var pct = Math.min(100, Math.round((it.cur / it.target) * 100));
      var done = it.cur >= it.target;
      var claimed = !!(q.claimed && q.claimed[it.id]);
      return '<div style="background:#f8fafc;border:1.5px solid ' + (done && !claimed ? '#f59e0b' : '#e2e8f0') + ';border-radius:18px;padding:12px 14px;margin-bottom:10px;text-align:left">'
        + '<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:6px">'
        + '<strong style="font-size:14px;color:#0f172a">' + it.ico + ' ' + it.title + '</strong>'
        + '<span style="font-size:11.5px;font-weight:900;color:#4f46e5">' + Math.min(it.cur, it.target) + ' / ' + it.target + '</span></div>'
        + '<div style="height:10px;border-radius:999px;background:#e2e8f0;overflow:hidden;margin-bottom:8px">'
        + '<div style="height:100%;width:' + pct + '%;background:linear-gradient(90deg,#22c55e,#10b981);border-radius:999px;transition:width .3s"></div></div>'
        + '<div style="display:flex;align-items:center;justify-content:space-between">'
        + '<span style="font-size:12px;font-weight:800;color:#d97706">奖励：' + it.reward + '</span>'
        + (claimed
          ? '<span style="font-size:12px;font-weight:900;color:#16a34a">✅ 已领取</span>'
          : (done
            ? '<button type="button" data-claim="' + it.id + '" style="border:0;border-radius:999px;padding:5px 14px;background:linear-gradient(135deg,#f59e0b,#f97316);color:#fff;font-size:12px;font-weight:900;cursor:pointer">🎁 立即领取</button>'
            : '<span style="font-size:11.5px;color:#94a3b8;font-weight:700">进行中…</span>'))
        + '</div></div>';
    }).join('');
    m.innerHTML = '<div style="background:#fff;border-radius:26px;max-width:440px;width:100%;padding:20px;box-shadow:0 24px 60px rgba(0,0,0,.36)">'
      + '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">'
      + '<strong style="font-size:17px;color:#0f172a">🎯 今日多邻国三连任务</strong>'
      + '<button type="button" onclick="document.getElementById(\'zxDuoProModal\').remove()" style="border:0;background:#f1f5f9;border-radius:999px;padding:5px 12px;font-size:12px;font-weight:800;cursor:pointer">关闭</button></div>'
      + rows + '</div>';
    m.querySelectorAll('[data-claim]').forEach(function (btn) {
      btn.onclick = function () {
        var id = btn.getAttribute('data-claim');
        var item = list.find(function (x) { return x.id === id; });
        if (!item) return;
        q.claimed[id] = true;
        saveQuests(q);
        item.onClaim();
        if (window.ZXCreative) { ZXCreative.sfx('win'); ZXCreative.fireworks(); ZXCreative.toast('🎉 每日任务奖励已发放：' + item.reward); }
        openQuestsModal();
      };
    });
    document.body.appendChild(m);
  }

  /* ── 2. ⚡ 60秒极速配对赛 (Match Madness) ── */
  var MM_BANK = [
    ['apple', '苹果'], ['teacher', '老师'], ['school', '学校'], ['friend', '朋友'], ['happy', '开心'],
    ['water', '水'], ['sun', '太阳'], ['moon', '月亮'], ['star', '星星'], ['book', '书本'],
    ['cat', '小猫'], ['dog', '小狗'], ['bird', '小鸟'], ['fish', '小鱼'], ['panda', '熊猫'],
    ['red', '红色'], ['blue', '蓝色'], ['green', '绿色'], ['yellow', '黄色'], ['purple', '紫色'],
    ['morning', '早上'], ['night', '夜晚'], ['music', '音乐'], ['family', '家庭'], ['science', '科学'],
    ['library', '图书馆'], ['breakfast', '早餐'], ['weekend', '周末'], ['rainbow', '彩虹'], ['dream', '梦想']
  ];
  function openMatchMadness() {
    var old = document.getElementById('zxDuoProModal');
    if (old) old.remove();
    var m = document.createElement('div');
    m.id = 'zxDuoProModal';
    m.style.cssText = 'position:fixed;inset:0;z-index:99998;background:rgba(15,23,42,.8);backdrop-filter:blur(8px);display:flex;align-items:center;justify-content:center;padding:12px';
    var leftSec = 60, score = 0, combo = 0, selL = null, selR = null, poolIdx = 0;
    var shuffled = MM_BANK.slice().sort(function () { return Math.random() - 0.5; });
    var slotsL = [], slotsR = [];
    for (var i = 0; i < 5; i++) {
      var p = shuffled[poolIdx++ % shuffled.length];
      slotsL.push({ en: p[0], zh: p[1] });
      slotsR.push({ en: p[0], zh: p[1] });
    }
    slotsR.sort(function () { return Math.random() - 0.5; });

    var timer = null;
    function cleanup() { if (timer) clearInterval(timer); m.remove(); }
    function draw() {
      var lHtml = slotsL.map(function (it, idx) {
        var act = selL === idx;
        return '<button type="button" data-ml="' + idx + '" style="width:100%;padding:12px 8px;border-radius:14px;border:2px solid ' + (act ? '#6366f1' : '#e2e8f0') + ';background:' + (act ? '#eef2ff' : '#fff') + ';font-size:14px;font-weight:900;color:#1e293b;cursor:pointer;box-shadow:0 3px 0 ' + (act ? '#6366f1' : '#cbd5e1') + '">' + it.en + '</button>';
      }).join('');
      var rHtml = slotsR.map(function (it, idx) {
        var act = selR === idx;
        return '<button type="button" data-mr="' + idx + '" style="width:100%;padding:12px 8px;border-radius:14px;border:2px solid ' + (act ? '#ec4899' : '#e2e8f0') + ';background:' + (act ? '#fdf2f8' : '#fff') + ';font-size:14px;font-weight:900;color:#1e293b;cursor:pointer;box-shadow:0 3px 0 ' + (act ? '#ec4899' : '#cbd5e1') + '">' + it.zh + '</button>';
      }).join('');
      m.innerHTML = '<div style="background:#fff;border-radius:26px;max-width:450px;width:100%;padding:18px;box-shadow:0 24px 60px rgba(0,0,0,.4)">'
        + '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">'
        + '<strong style="font-size:16px;color:#4f46e5">⚡ 极速配对 Match Madness</strong>'
        + '<button type="button" id="mmClose" style="border:0;background:#f1f5f9;border-radius:999px;padding:5px 12px;font-size:12px;font-weight:800;cursor:pointer">退出</button></div>'
        + '<div style="display:flex;justify-content:space-between;align-items:center;background:linear-gradient(135deg,#eef2ff,#fdf2f8);border-radius:14px;padding:8px 14px;margin-bottom:12px;font-weight:900;font-size:13.5px">'
        + '<span style="color:#dc2626">⏱️ ' + leftSec + 's</span>'
        + '<span style="color:#16a34a">✅ 已配对：' + score + '</span>'
        + '<span style="color:#f59e0b">🔥 连击 ×' + combo + '</span></div>'
        + '<div style="display:grid;grid-template-columns:1fr 1fr;gap:10px"><div style="display:flex;flex-direction:column;gap:8px">' + lHtml + '</div><div style="display:flex;flex-direction:column;gap:8px">' + rHtml + '</div></div></div>';
      m.querySelector('#mmClose').onclick = cleanup;
      m.querySelectorAll('[data-ml]').forEach(function (b) {
        b.onclick = function () { selL = Number(b.getAttribute('data-ml')); speakEn(slotsL[selL].en); checkPair(); };
      });
      m.querySelectorAll('[data-mr]').forEach(function (b) {
        b.onclick = function () { selR = Number(b.getAttribute('data-mr')); checkPair(); };
      });
    }
    function checkPair() {
      if (selL === null || selR === null) { draw(); return; }
      if (slotsL[selL].en === slotsR[selR].en) {
        score++; combo++;
        if (window.ZXCreative) ZXCreative.sfx('coin');
        var np = shuffled[poolIdx++ % shuffled.length];
        slotsL[selL] = { en: np[0], zh: np[1] };
        slotsR[selR] = { en: np[0], zh: np[1] };
        selL = null; selR = null;
      } else {
        combo = 0;
        if (window.ZXCreative) ZXCreative.sfx('bad');
        selL = null; selR = null;
      }
      draw();
    }
    timer = setInterval(function () {
      leftSec--;
      if (leftSec <= 0) {
        clearInterval(timer); timer = null;
        var rewardXp = Math.min(60, score * 2);
        var rewardGems = Math.min(30, Math.max(5, Math.floor(score / 2)));
        addGems(rewardGems);
        recordProgress(rewardXp, combo, 0);
        if (window.ZXCreative) { ZXCreative.sfx('win'); ZXCreative.fireworks(); }
        m.innerHTML = '<div style="background:#fff;border-radius:26px;max-width:400px;width:100%;padding:26px;text-align:center;box-shadow:0 24px 60px rgba(0,0,0,.4)">'
          + '<div style="font-size:60px">⚡</div><h2 style="margin:8px 0;font-weight:900;color:#4f46e5">极速挑战完成！</h2>'
          + '<p style="font-size:14.5px;color:#334155;font-weight:700">60 秒成功配对 <strong>' + score + '</strong> 组单词！<br>奖励 <strong>+' + rewardXp + ' XP</strong> 与 <strong>+' + rewardGems + ' 💎</strong>！</p>'
          + '<button type="button" onclick="document.getElementById(\'zxDuoProModal\').remove()" style="border:0;border-radius:999px;padding:10px 28px;background:linear-gradient(135deg,#22c55e,#10b981);color:#fff;font-size:15px;font-weight:900;cursor:pointer">收下奖励</button></div>';
        return;
      }
      draw();
    }, 1000);
    document.body.appendChild(m);
    draw();
  }

  /* ── 3. 🎭 角色互动剧场 (Duolingo Stories) ── */
  var STORIES = [
    {
      title: '《拽姐的神秘早餐》',
      lines: [
        { sp: 0, en: 'Good morning, Bruno! What is in your big bag?', zh: '早安大壮！你大袋子里装了什么？' },
        { sp: 1, en: 'I bought ten apples and a huge chocolate cake!', zh: '我买了十个苹果和一个超大巧克力蛋糕！' },
        { sp: 0, en: 'Ten apples? Are you opening a fruit shop?', zh: '十个苹果？你要开水果店吗？' },
        { sp: 1, en: 'No, they are for our English club party today!', zh: '不，是给我们今天英语角派对准备的！' }
      ],
      q: '大壮买十个苹果和蛋糕是用来干嘛的？',
      opts: ['开水果店', '给英语角派对准备的', '去动物园喂小熊'],
      ans: 1
    },
    {
      title: '《图书馆大冒险》',
      lines: [
        { sp: 2, en: 'Look! This magic book can speak English!', zh: '快看！这本魔法书会说英语！' },
        { sp: 0, en: 'Really? Let me read the first page.', zh: '真的吗？让我来读第一页。' },
        { sp: 3, en: 'Wow, your pronunciation is awesome!', zh: '哇，你的发音太标准啦！' }
      ],
      q: '莱拉在图书馆发现了什么？',
      opts: ['一本会说英语的魔法书', '一只会跳舞的猫', '一台冰淇淋机'],
      ans: 0
    }
  ];
  function openStoriesModal() {
    var old = document.getElementById('zxDuoProModal');
    if (old) old.remove();
    var m = document.createElement('div');
    m.id = 'zxDuoProModal';
    m.style.cssText = 'position:fixed;inset:0;z-index:99998;background:rgba(15,23,42,.76);backdrop-filter:blur(8px);display:flex;align-items:center;justify-content:center;padding:12px';
    var stIdx = Math.floor(Math.random() * STORIES.length);
    var story = STORIES[stIdx];
    var step = 1;
    function draw() {
      var shown = story.lines.slice(0, step).map(function (ln) {
        var sp = window.ZXDuoCast ? window.ZXDuoCast.getSpeaker(ln.sp) : { name: '学伴', render: function () { return '🦉'; } };
        return '<div style="display:flex;align-items:flex-start;gap:10px;margin-bottom:10px;text-align:left">'
          + '<div style="flex-shrink:0">' + (sp.render ? sp.render(52, 'talk') : '🦉') + '</div>'
          + '<div style="flex:1;background:#f8fafc;border:1.5px solid #e2e8f0;border-radius:16px;padding:9px 12px">'
          + '<div style="font-size:11px;font-weight:900;color:#6d28d9;margin-bottom:2px">' + sp.name + ' <button type="button" onclick="window.ZXDuoPro.speak(\'' + ln.en.replace(/'/g, "\\'") + '\')" style="border:0;background:transparent;cursor:pointer">🔊</button></div>'
          + '<div style="font-size:14px;font-weight:800;color:#0f172a">' + ln.en + '</div>'
          + '<div style="font-size:12px;color:#64748b;margin-top:2px">' + ln.zh + '</div></div></div>';
      }).join('');
      var bottom = '';
      if (step < story.lines.length) {
        bottom = '<button type="button" id="stNext" style="width:100%;border:0;border-radius:999px;padding:11px;background:linear-gradient(135deg,#22c55e,#10b981);color:#fff;font-size:15px;font-weight:900;cursor:pointer">继续看下一句 →</button>';
      } else {
        bottom = '<div style="background:#fefce8;border:1.5px solid #fde047;border-radius:16px;padding:12px;text-align:left">'
          + '<div style="font-size:13.5px;font-weight:900;color:#854d0e;margin-bottom:8px">❓ 剧情小问答：' + story.q + '</div>'
          + story.opts.map(function (o, i) {
            return '<button type="button" data-stans="' + i + '" style="display:block;width:100%;text-align:left;margin-bottom:6px;padding:9px 12px;border-radius:12px;border:1.5px solid #e2e8f0;background:#fff;font-size:13px;font-weight:800;cursor:pointer">' + o + '</button>';
          }).join('') + '</div>';
      }
      m.innerHTML = '<div style="background:#fff;border-radius:26px;max-width:460px;width:100%;max-height:88dvh;overflow-y:auto;padding:18px;box-shadow:0 24px 60px rgba(0,0,0,.4)">'
        + '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">'
        + '<strong style="font-size:16px;color:#0f172a">🎭 角色剧场 · ' + story.title + '</strong>'
        + '<button type="button" onclick="document.getElementById(\'zxDuoProModal\').remove()" style="border:0;background:#f1f5f9;border-radius:999px;padding:5px 12px;font-size:12px;font-weight:800;cursor:pointer">关闭</button></div>'
        + shown + bottom + '</div>';
      var nb = m.querySelector('#stNext');
      if (nb) nb.onclick = function () { step++; draw(); speakEn(story.lines[step - 1].en); };
      m.querySelectorAll('[data-stans]').forEach(function (b) {
        b.onclick = function () {
          if (Number(b.getAttribute('data-stans')) === story.ans) {
            addGems(15); recordProgress(30, 0, 1);
            if (window.ZXCreative) { ZXCreative.sfx('win'); ZXCreative.fireworks(); ZXCreative.toast('🎭 故事通关！奖励 +30 XP 与 +15 💎！'); }
            m.remove();
          } else {
            b.style.borderColor = '#ef4444'; b.style.background = '#fef2f2';
            if (window.ZXCreative) ZXCreative.sfx('bad');
          }
        };
      });
    }
    document.body.appendChild(m);
    draw();
    speakEn(story.lines[0].en);
  }

  /* ── 4. 🛍️ 蓝宝石道具商店 (Gem Shop) ── */
  function openGemShop() {
    var old = document.getElementById('zxDuoProModal');
    if (old) old.remove();
    var ds = getDuoState();
    var gems = ds ? (ds.gems || 0) : 120;
    var items = [
      { id: 'freeze', ico: '❄️', name: '连胜冻结冰盾', desc: '漏打卡 1 天自动保住火焰连胜', cost: 50 },
      { id: 'hearts', ico: '❤️', name: '满血红心补充包', desc: '立刻恢复 5 颗满血红心继续闯关', cost: 30 },
      { id: 'xp2x', ico: '⚡', name: '双倍经验药水', desc: '下一关享受 200% 双倍 XP 暴击', cost: 40 },
      { id: 'chest', ico: '🎁', name: '限定拼图黄金宝箱', desc: '立即抽 1 张多邻国限定拼图卡', cost: 60 }
    ];
    var m = document.createElement('div');
    m.id = 'zxDuoProModal';
    m.style.cssText = 'position:fixed;inset:0;z-index:99998;background:rgba(15,23,42,.74);backdrop-filter:blur(8px);display:flex;align-items:center;justify-content:center;padding:14px';
    m.onclick = function (e) { if (e.target === m) m.remove(); };
    m.innerHTML = '<div style="background:#fff;border-radius:26px;max-width:440px;width:100%;padding:20px;box-shadow:0 24px 60px rgba(0,0,0,.38)">'
      + '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">'
      + '<strong style="font-size:17px;color:#0f172a">🛍️ 蓝宝石道具商店</strong>'
      + '<span style="padding:4px 12px;border-radius:999px;background:#e0f2fe;color:#0369a1;font-weight:900;font-size:13px">💎 ' + gems + '</span></div>'
      + items.map(function (it) {
        return '<div style="display:flex;align-items:center;justify-content:space-between;gap:10px;padding:12px;border-radius:16px;border:1.5px solid #e2e8f0;margin-bottom:9px">'
          + '<div style="display:flex;align-items:center;gap:10px"><span style="font-size:28px">' + it.ico + '</span>'
          + '<div><div style="font-size:14px;font-weight:900;color:#0f172a">' + it.name + '</div><div style="font-size:11.5px;color:#64748b">' + it.desc + '</div></div></div>'
          + '<button type="button" data-buy="' + it.id + '" style="border:0;border-radius:999px;padding:7px 14px;background:linear-gradient(135deg,#0284c7,#2563eb);color:#fff;font-size:12.5px;font-weight:900;white-space:nowrap;cursor:pointer">💎 ' + it.cost + '</button></div>';
      }).join('')
      + '<button type="button" onclick="document.getElementById(\'zxDuoProModal\').remove()" style="width:100%;margin-top:4px;border:0;border-radius:999px;padding:9px;background:#f1f5f9;color:#475569;font-weight:800;cursor:pointer">关闭商店</button></div>';
    m.querySelectorAll('[data-buy]').forEach(function (b) {
      b.onclick = function () {
        var it = items.find(function (x) { return x.id === b.getAttribute('data-buy'); });
        if (!it) return;
        if (gems < it.cost) {
          if (window.ZXCreative) ZXCreative.toast('💎 蓝宝石不足（需要 ' + it.cost + ' 💎），去闯关或玩极速配对赚宝石吧！');
          return;
        }
        addGems(-it.cost);
        if (ds) {
          if (it.id === 'hearts') ds.hearts = 5;
          if (it.id === 'xp2x') ds.xp2x = true;
          if (typeof duoSave === 'function') duoSave();
          if (typeof duoRenderStats === 'function') duoRenderStats();
        }
        if (it.id === 'chest') {
          try {
            var vk = 'zx_duo_vivid_v1';
            var vs = JSON.parse(localStorage.getItem(vk) || '{}') || {};
            vs.chestsReady = Number(vs.chestsReady || 0) + 1;
            localStorage.setItem(vk, JSON.stringify(vs));
          } catch (_) {}
          m.remove();
          if (window.ZXDuoVivid) window.ZXDuoVivid.openChest();
          return;
        }
        if (window.ZXCreative) { ZXCreative.sfx('win'); ZXCreative.toast('✅ 兑换成功：【' + it.name + '】已生效！'); }
        openGemShop();
      };
    });
    document.body.appendChild(m);
  }

  function recordProgress(addXp, combo, addLessons) {
    var q = loadQuests();
    if (addXp) q.xp += addXp;
    if (combo && combo > q.maxCombo) q.maxCombo = combo;
    if (addLessons) q.lessons += addLessons;
    saveQuests(q);
  }

  window.ZXDuoPro = {
    openQuestsModal: openQuestsModal,
    openMatchMadness: openMatchMadness,
    openStoriesModal: openStoriesModal,
    openGemShop: openGemShop,
    recordProgress: recordProgress,
    speak: speakEn
  };
})();
