/* ============================================================================
 * 知序多邻国 · 1:1 复刻三大高人气互动模块 (zhixu_duo_radio.js)
 * 1. 🎙️ 多邻国电台听力剧场 (Duolingo Radio)：复刻图1/图2 莉莉演播室（调音台、能量罐、稿纸、麦克风、真人语音播客+听力问答）
 * 2. 🔥 1:1 连胜战绩大屏 (Streak Celebration)：复刻图3 发光火焰 + 超大橙色数字 + 7天打卡进度条与宝箱 + 蓝色3D按钮
 * 3. 🧩 1:1 3×3 套装拼图大屏 (Outfit Puzzle)：复刻图4 滑雪角色探头 + 天蓝小白鸟方块翻开拼接「雪上飞」3×3套装图鉴
 * ============================================================================ */
(function () {
  if (window.ZXDuoRadio) return;

  var PUZZLE_KEY = 'zx_duo_ski_puzzle_v1';

  var RADIO_EPISODES = [
    {
      id: 'lily_stranger',
      title: '莉莉遇见陌生人',
      host: '莉莉 Lily',
      accent: '#a855f7',
      lines: [
        { spk: 'Lily', pitch: 0.9, rate: 0.92, en: 'Welcome back to Lily Radio. Today, a mysterious stranger knocked on my studio door.', zh: '欢迎回到莉莉电台。今天，一位神秘的陌生人敲响了我的演播室大门。' },
        { spk: 'Stranger', pitch: 1.15, rate: 0.94, en: 'Excuse me! Is this the English radio station? I brought a box of purple donuts!', zh: '打扰一下！这里是英语广播电台吗？我带了一盒紫色甜甜圈！' },
        { spk: 'Lily', pitch: 0.9, rate: 0.92, en: 'Hmm... purple donuts? Okay, maybe you are not so annoying after all.', zh: '嗯……紫色甜甜圈？好吧，也许你也没那么讨厌啦。' }
      ],
      quiz: {
        q: '🎧 刚刚播客里，神秘陌生人给莉莉带了什么礼物？',
        opts: ['🍩 一盒紫色甜甜圈 (Purple donuts)', '🍕 一个海鲜披萨 (Seafood pizza)', '📚 三本数学书 (Three math books)'],
        ans: 0,
        exp: '陌生人说：“I brought a box of purple donuts!”，成功收买了酷酷的莉莉！'
      }
    },
    {
      id: 'bear_midnight',
      title: '大壮的星空广播',
      host: '棕熊大壮',
      accent: '#f59e0b',
      lines: [
        { spk: 'Bear', pitch: 0.72, rate: 0.88, en: 'Good evening, friends! Tonight we are talking about camping under the bright stars.', zh: '晚上好朋友们！今晚我们来聊聊在璀璨星空下露营的故事。' },
        { spk: 'Caller', pitch: 1.12, rate: 0.95, en: 'Hi Bear! I saw a shooting star and shared honey pancakes with my best friend!', zh: '嗨大壮！我看到了一颗流星，还和好朋友分享了蜂蜜松饼！' },
        { spk: 'Bear', pitch: 0.72, rate: 0.88, en: 'Honey pancakes under the stars? Save one plate for me next time!', zh: '星空下的蜂蜜松饼？下次一定给我留一盘！' }
      ],
      quiz: {
        q: '🎧 连线听众在露营时看到了什么并分享了什么美食？',
        opts: ['🌠 看到流星，分享蜂蜜松饼', '🌧️ 遇到大雨，喝热姜汤', '🦁 看到狮子，吃胡萝卜'],
        ans: 0,
        exp: '听众说：“I saw a shooting star and shared honey pancakes!”'
      }
    },
    {
      id: 'space_live',
      title: '里奥的太空直播间',
      host: '少年里奥',
      accent: '#0ea5e9',
      lines: [
        { spk: 'Leo', pitch: 1.06, rate: 0.96, en: 'Live from Space Station Seven! Zero gravity makes my orange juice float in bubbles!', zh: '太空七号空间站现场直播！失重让我的橙汁飘成了泡泡！' },
        { spk: 'Robot', pitch: 1.25, rate: 0.92, en: 'Beep boop! Warning: a floating juice bubble just landed on the captain hat!', zh: '哔啵！警报：一颗飘浮的橙汁泡泡刚好落在了船长帽子上！' },
        { spk: 'Leo', pitch: 1.06, rate: 0.96, en: 'Haha! No problem, space is always full of fun surprises!', zh: '哈哈！没关系，太空里总是充满有趣的惊喜！' }
      ],
      quiz: {
        q: '🎧 在太空直播间里，飘浮的橙汁泡泡落在了哪里？',
        opts: ['🧢 船长的帽子上 (Captain hat)', '🚀 火箭引擎里 (Rocket engine)', '🎸 吉他琴弦上 (Guitar string)'],
        ans: 0,
        exp: '机器人播报：“a floating juice bubble just landed on the captain hat!”'
      }
    }
  ];

  function loadPuzzle() {
    try {
      var a = JSON.parse(localStorage.getItem(PUZZLE_KEY) || '[7,8]');
      if (!Array.isArray(a)) return [7, 8];
      return a;
    } catch (_) { return [7, 8]; }
  }
  function savePuzzle(arr) {
    try { localStorage.setItem(PUZZLE_KEY, JSON.stringify(arr)); } catch (_) {}
  }

  function speakLine(text, pitch, rate, onEnd, speakerName) {
    // 优先使用真人级神经语音，按电台角色分配真实男女/童声音色！
    if (window.ZXCreative && typeof window.ZXCreative.speak === 'function') {
      var sp = String(speakerName || '').toLowerCase();
      var v = (sp.indexOf('bear') >= 0 || sp.indexOf('stranger') >= 0)
        ? 'en-US-AndrewMultilingualNeural'
        : ((sp.indexOf('leo') >= 0 || sp.indexOf('caller') >= 0) ? 'en-US-AnaNeural' : 'en-US-AvaMultilingualNeural');
      window.ZXCreative.speak(text, { lang: 'en-US', voice: v, slow: (rate && rate < 0.85), onEnd: onEnd });
      return;
    }
    try {
      if (!window.speechSynthesis) { if (onEnd) setTimeout(onEnd, 900); return; }
      window.speechSynthesis.cancel();
      var u = new SpeechSynthesisUtterance(text);
      u.lang = 'en-US';
      u.pitch = 1.0;
      u.rate = rate || 0.92;
      u.onend = function () { if (onEnd) onEnd(); };
      u.onerror = function () { if (onEnd) onEnd(); };
      window.speechSynthesis.speak(u);
    } catch (_) {
      if (onEnd) setTimeout(onEnd, 800);
    }
  }

  /* 1:1 复刻图2 莉莉演播室桌景矢量 SVG（紫发莉莉 + 调音台 + 紫色闪电能量罐 + 稿纸 + 电容麦） */
  function renderRadioDeskSvg(speaking, accent) {
    var wave = speaking
      ? '<path d="M225 148 Q232 138 239 148 T253 148" fill="none" stroke="#1cb0f6" stroke-width="3.5" stroke-linecap="round"/><path d="M220 138 Q234 124 248 138" fill="none" stroke="#a855f7" stroke-width="3" stroke-linecap="round" opacity=".8"/>'
      : '';
    var mouth = speaking
      ? '<ellipse cx="195" cy="113" rx="5.5" ry="4.5" fill="#7c2d12"/>'
      : '<path d="M188 115 Q196 109 203 113" fill="none" stroke="#df8e75" stroke-width="3.2" stroke-linecap="round"/>';
    return '<svg viewBox="0 0 340 245" width="100%" style="max-width:340px;display:block;margin:0 auto">'
      /* 黑色转椅背 */
      + '<path d="M214 114 L256 114 Q266 114 264 126 L252 178 L210 178 Z" fill="#475569"/>'
      /* 1:1 复刻紫发莉莉半身 */
      + '<path d="M118 148 L134 78 C140 46 164 38 186 38 C214 38 232 52 239 82 L250 148 Z" fill="' + (accent || '#a855f7') + '"/>'
      + '<path d="M158 178 L170 132 L212 132 L224 178 Z" fill="#581c87"/>'
      + '<rect x="172" y="152" width="38" height="24" fill="#8b5cf6" opacity=".6"/>'
      + '<circle cx="228" cy="86" r="10" fill="#ffd9c7"/>'
      + '<rect x="156" y="64" width="72" height="68" rx="18" fill="#ffd9c7"/>'
      /* 莉莉招牌紫色半眯眼皮 + 白杏眼 */
      + '<ellipse cx="176" cy="94" rx="11" ry="9" fill="#fff"/><ellipse cx="204" cy="94" rx="11" ry="9" fill="#fff"/>'
      + '<circle cx="173" cy="94" r="4.8" fill="#1e293b"/><circle cx="201" cy="94" r="4.8" fill="#1e293b"/>'
      + '<rect x="163" y="80" width="24" height="12" rx="4" fill="#a855f7"/><rect x="191" y="80" width="26" height="12" rx="4" fill="#a855f7"/>'
      + '<path d="M188 99 C184 105 184 110 189 110 C193 110 193 105 190 99 Z" fill="#e69278"/>'
      + mouth
      /* 左侧垂直偏分紫发帘 */
      + '<path d="M134 78 C140 46 164 38 186 38 C206 38 220 46 228 62 L218 66 C198 66 180 60 171 52 L171 148 L118 148 Z" fill="' + (accent || '#a855f7') + '"/>'
      /* 实木电台播音桌 */
      + '<rect x="6" y="162" width="328" height="44" rx="14" fill="#f3d6a2"/>'
      + '<rect x="6" y="198" width="328" height="38" rx="8" fill="#e4be7e"/>'
      /* 左侧调音台（带紫色发光按钮） */
      + '<path d="M14 166 L82 174 Q90 176 88 186 L76 204 Q72 210 62 208 L10 198 Z" fill="#475569"/>'
      + '<rect x="24" y="172" width="12" height="9" rx="2" fill="#c084fc"/><rect x="40" y="174" width="12" height="9" rx="2" fill="#c084fc"/>'
      + '<rect x="20" y="184" width="12" height="9" rx="2" fill="#a855f7"/><rect x="36" y="186" width="12" height="9" rx="2" fill="#a855f7"/>'
      + '<rect x="56" y="191" width="22" height="10" rx="3" fill="#7dd3fc"/>'
      /* 紫色闪电能量饮料罐 */
      + '<rect x="98" y="148" width="30" height="46" rx="10" fill="#1e293b"/>'
      + '<ellipse cx="113" cy="150" rx="15" ry="6" fill="#cbd5e1"/><ellipse cx="113" cy="150" rx="10" ry="3.5" fill="#94a3b8"/>'
      + '<polygon points="116,158 106,173 114,173 110,187 123,170 115,170" fill="#c084fc"/>'
      /* 播音稿纸 + 莉莉搭在桌上的手 */
      + '<polygon points="146,166 218,168 230,202 136,198" fill="#ffffff"/>'
      + '<line x1="154" y1="178" x2="188" y2="180" stroke="#cbd5e1" stroke-width="3.5" stroke-linecap="round"/>'
      + '<line x1="150" y1="188" x2="196" y2="190" stroke="#e2e8f0" stroke-width="3.5" stroke-linecap="round"/>'
      + '<ellipse cx="182" cy="166" rx="16" ry="8" fill="#ffd9c7"/>'
      /* 右侧黑色专业电容麦克风 + 底座 */
      + '<ellipse cx="242" cy="190" rx="20" ry="9" fill="#475569"/>'
      + '<rect x="236" y="164" width="12" height="26" rx="4" fill="#64748b"/>'
      + '<ellipse cx="232" cy="154" rx="24" ry="15" transform="rotate(24 232 154)" fill="#1e293b"/>'
      + '<ellipse cx="244" cy="160" rx="14" ry="12" transform="rotate(24 244 160)" fill="#cbd5e1"/>'
      + '<ellipse cx="248" cy="162" rx="11" ry="9" transform="rotate(24 248 162)" fill="#475569"/>'
      + wave + '</svg>';
  }

  /* ===== 1. 1:1 多邻国电台听力剧场（图1 介绍页 → 图2 演播室直播 + 听力问答） ===== */
  function openRadioStudio(epIdx) {
    var old = document.getElementById('zxDuoRadioModal');
    if (old) old.remove();
    var idx = Number(epIdx || 0) % RADIO_EPISODES.length;
    var ep = RADIO_EPISODES[idx];
    var step = 'intro'; // 'intro' | 'play' | 'quiz' | 'done'
    var lineIdx = 0;
    var showZh = false;
    var speaking = false;

    var m = document.createElement('div');
    m.id = 'zxDuoRadioModal';
    m.style.cssText = 'position:fixed;inset:0;z-index:99999;background:#fff;display:flex;flex-direction:column;font-family:"DIN Round Pro","PingFang SC","Microsoft YaHei",sans-serif;overflow-y:auto';

    function render() {
      var pct = step === 'intro' ? 14 : (step === 'play' ? Math.round(25 + ((lineIdx + 1) / ep.lines.length) * 45) : (step === 'quiz' ? 84 : 100));
      var topBar = '<div style="max-width:520px;width:100%;margin:0 auto;padding:16px 18px 8px;display:flex;align-items:center;gap:12px">'
        + '<button type="button" id="zxRadClose" style="border:0;background:transparent;color:#afafaf;font-size:24px;font-weight:900;cursor:pointer;line-height:1">✕</button>'
        + '<div style="flex:1;height:14px;background:#e5e5e5;border-radius:999px;overflow:hidden"><div style="height:100%;width:' + pct + '%;background:#58cc02;border-radius:999px;transition:width .35s"></div></div>'
        + '<span style="font-size:13px;font-weight:900;color:#ec4899;display:inline-flex;align-items:center;gap:3px">⚡ 25</span></div>';

      var epTabs = '<div style="max-width:520px;width:100%;margin:0 auto 4px;padding:0 18px;display:flex;gap:6px;overflow-x:auto;scrollbar-width:none">'
        + RADIO_EPISODES.map(function (e, i) {
          var act = i === idx;
          return '<button type="button" data-ep="' + i + '" style="flex-shrink:0;border:2px solid ' + (act ? e.accent : '#e5e5e5') + ';background:' + (act ? '#faf5ff' : '#fff') + ';color:' + (act ? e.accent : '#64748b') + ';border-radius:999px;padding:4px 12px;font-size:12px;font-weight:900;cursor:pointer">🎙️ ' + e.title + '</button>';
        }).join('') + '</div>';

      var body = '';
      if (step === 'intro') {
        /* 1:1 复刻图1：莉莉头像 + 紫色气泡标题 + 大电容麦 + 跳过介绍 */
        body = '<div style="flex:1;display:flex;flex-direction:column;align-items:center;justify-content:space-between;max-width:520px;width:100%;margin:0 auto;padding:24px 18px 28px;text-align:center">'
          + '<div style="margin-top:18px;display:flex;flex-direction:column;align-items:center">'
          + '<div style="width:116px;height:116px;border-radius:26px;background:#f3e8ff;display:flex;align-items:center;justify-content:center;overflow:hidden;box-shadow:0 10px 24px rgba(168,85,247,.2)">'
          + (window.ZXDuoCast ? window.ZXDuoCast.renderZoeSvg({ mode: 'zoe', bg: '#e9d5ff', hair: 'asym_bob', hairColor: ep.accent, expr: 'sleepy', outfit: 'turtleneck' }, 112, 'idle', { flatBg: true }) : '🎙️')
          + '</div>'
          + '<div style="margin-top:-10px;background:' + ep.accent + ';color:#fff;font-size:22px;font-weight:900;padding:8px 22px;border-radius:18px;box-shadow:0 5px 0 rgba(0,0,0,.15);letter-spacing:.5px">' + ep.title + '</div>'
          + '<div style="font-size:12.5px;color:#777;font-weight:800;margin-top:10px">🎙️ 多邻国电台听力剧场 · 主播：' + ep.host + '</div>'
          + '</div>'
          + '<div style="width:100%;margin:16px 0">' + renderRadioDeskSvg(false, ep.accent) + '</div>'
          + '<div style="width:100%;display:flex;flex-direction:column;gap:10px">'
          + '<button type="button" id="zxRadStart" style="width:100%;border:0;border-radius:16px;padding:14px;background:#58cc02;color:#fff;font-size:16px;font-weight:900;cursor:pointer;box-shadow:0 4px 0 #46a302">🎧 开始收听电台节目</button>'
          + '<button type="button" id="zxRadSkip" style="border:0;background:transparent;color:#777;font-size:13.5px;font-weight:800;cursor:pointer">⏩ 跳过介绍</button>'
          + '</div></div>';
      } else if (step === 'play') {
        /* 1:1 复刻图2：莉莉在演播室桌前实时播音 + 动态波形 + 字幕/重听/下一句 */
        var cur = ep.lines[lineIdx];
        body = '<div style="flex:1;display:flex;flex-direction:column;align-items:center;justify-content:space-between;max-width:520px;width:100%;margin:0 auto;padding:10px 18px 24px">'
          + '<div style="width:100%;margin-top:4px">' + renderRadioDeskSvg(speaking, ep.accent) + '</div>'
          + '<div style="width:100%;background:#f8fafc;border:2px solid #e5e5e5;border-radius:20px;padding:16px 18px;margin:10px 0">'
          + '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">'
          + '<span style="font-size:12px;font-weight:900;color:' + ep.accent + ';background:#f3e8ff;padding:3px 10px;border-radius:999px">🎙️ ' + cur.spk + '（' + (lineIdx + 1) + '/' + ep.lines.length + '）</span>'
          + '<button type="button" id="zxRadToggleZh" style="border:1.5px solid #e5e5e5;background:#fff;border-radius:999px;padding:3px 10px;font-size:11.5px;font-weight:800;color:#475569;cursor:pointer">' + (showZh ? '🙈 隐藏翻译' : '👀 看中文提示') + '</button></div>'
          + '<div style="font-size:16.5px;font-weight:900;color:#1e293b;line-height:1.55">' + cur.en + '</div>'
          + (showZh ? '<div style="font-size:13.5px;font-weight:700;color:#64748b;margin-top:6px">' + cur.zh + '</div>' : '')
          + '</div>'
          + '<div style="width:100%;display:flex;gap:10px">'
          + '<button type="button" id="zxRadReplay" style="flex:1;border:2px solid #e5e5e5;border-bottom-width:4px;background:#fff;color:#1cb0f6;border-radius:16px;padding:12px;font-size:14.5px;font-weight:900;cursor:pointer">🔊 再听一遍</button>'
          + '<button type="button" id="zxRadNext" style="flex:1.4;border:0;border-radius:16px;padding:12px;background:#1cb0f6;color:#fff;font-size:15px;font-weight:900;cursor:pointer;box-shadow:0 4px 0 #1899d6">' + (lineIdx + 1 < ep.lines.length ? '继续收听 →' : '进入听力问答 🎯') + '</button>'
          + '</div></div>';
      } else if (step === 'quiz') {
        body = '<div style="flex:1;display:flex;flex-direction:column;justify-content:center;max-width:520px;width:100%;margin:0 auto;padding:18px">'
          + '<div style="font-size:13px;font-weight:900;color:' + ep.accent + ';margin-bottom:6px">🎙️ 电台听力理解挑战</div>'
          + '<div style="font-size:21px;font-weight:900;color:#3c3c3c;margin-bottom:18px;line-height:1.4">' + ep.quiz.q + '</div>'
          + '<div style="display:flex;flex-direction:column;gap:10px">'
          + ep.quiz.opts.map(function (o, oi) {
            return '<button type="button" data-qopt="' + oi + '" style="border:2px solid #e5e5e5;border-bottom-width:4px;background:#fff;border-radius:16px;padding:14px 16px;font-size:15px;font-weight:900;color:#3c3c3c;text-align:left;cursor:pointer">' + o + '</button>';
          }).join('')
          + '</div><div id="zxRadQuizMsg" style="margin-top:14px;font-size:13.5px;font-weight:900"></div></div>';
      }

      m.innerHTML = topBar + epTabs + body;
      m.querySelector('#zxRadClose').onclick = function () { if (window.speechSynthesis) window.speechSynthesis.cancel(); m.remove(); };
      m.querySelectorAll('[data-ep]').forEach(function (b) {
        b.onclick = function () { openRadioStudio(Number(b.getAttribute('data-ep'))); };
      });
      var stBtn = m.querySelector('#zxRadStart'), skBtn = m.querySelector('#zxRadSkip');
      if (stBtn) stBtn.onclick = function () { step = 'play'; lineIdx = 0; playCurrent(); };
      if (skBtn) skBtn.onclick = function () { step = 'play'; lineIdx = 0; playCurrent(); };
      var tz = m.querySelector('#zxRadToggleZh');
      if (tz) tz.onclick = function () { showZh = !showZh; render(); };
      var rp = m.querySelector('#zxRadReplay');
      if (rp) rp.onclick = function () { playCurrent(); };
      var nx = m.querySelector('#zxRadNext');
      if (nx) nx.onclick = function () {
        if (lineIdx + 1 < ep.lines.length) { lineIdx++; playCurrent(); }
        else { step = 'quiz'; render(); }
      };
      m.querySelectorAll('[data-qopt]').forEach(function (b) {
        b.onclick = function () {
          var oi = Number(b.getAttribute('data-qopt'));
          var msg = m.querySelector('#zxRadQuizMsg');
          if (oi === ep.quiz.ans) {
            b.style.borderColor = '#58cc02'; b.style.background = '#d7ffb8'; b.style.color = '#166534';
            msg.style.color = '#16a34a'; msg.textContent = '🎉 完全听懂啦！' + ep.quiz.exp + '（+25 XP · 解锁 1 块拼图碎片！）';
            if (window.ZXCreative) ZXCreative.sfx('win');
            setTimeout(function () {
              m.remove();
              var pieceIdx = unlockNextPuzzlePiece();
              openPuzzleBoard(pieceIdx);
            }, 1200);
          } else {
            b.style.borderColor = '#ff4b4b'; b.style.background = '#ffdfe0'; b.style.color = '#b91c1c';
            msg.style.color = '#dc2626'; msg.textContent = '再仔细回想一下刚刚电台里的关键词哦～';
            if (window.ZXCreative) ZXCreative.sfx('err');
          }
        };
      });
    }

    function playCurrent() {
      speaking = true;
      render();
      var cur = ep.lines[lineIdx];
      speakLine(cur.en, cur.pitch, cur.rate, function () { speaking = false; if (step === 'play') render(); }, cur.spk);
    }

    document.body.appendChild(m);
    render();
  }

  /* ===== 2. 1:1 复刻图3 多邻国「连胜战绩」全屏庆祝大屏 ===== */
  function openStreakCelebration(streakOverride) {
    var old = document.getElementById('zxDuoStreakModal');
    if (old) old.remove();
    var streak = Number(streakOverride || 0);
    if (!streak) {
      try {
        var st = JSON.parse(localStorage.getItem('zx_duo_vivid_v1') || '{}') || {};
        streak = Math.max(1, (Array.isArray(st.days) ? st.days.length : 1));
      } catch (_) { streak = 1; }
    }
    var userLabel = (document.body && document.body.getAttribute('data-user-label')) || 'LILY';
    var litCnt = Math.min(7, Math.max(1, streak % 7 || 7));
    var remDays = Math.max(0, 7 - litCnt);
    var days = ['六', '日', '一', '二', '三', '四', '五'];

    var m = document.createElement('div');
    m.id = 'zxDuoStreakModal';
    m.style.cssText = 'position:fixed;inset:0;z-index:99999;background:#fff;display:flex;flex-direction:column;align-items:center;justify-content:space-between;padding:34px 22px 28px;font-family:"DIN Round Pro","PingFang SC","Microsoft YaHei",sans-serif;text-align:center';

    var dayNodes = days.map(function (lbl, i) {
      var isDone = i < litCnt;
      var isChest = i === 6;
      return '<div style="display:flex;flex-direction:column;align-items:center;gap:8px;flex:1">'
        + '<span style="font-size:13px;font-weight:900;color:' + (i === litCnt - 1 ? '#ff9600' : '#94a3b8') + '">' + lbl + '</span>'
        + (isChest
          ? '<button type="button" onclick="window.ZXDuoVivid && ZXDuoVivid.openWeeklyRewardModal(' + streak + ')" style="width:34px;height:34px;border:0;border-radius:10px;background:' + (isDone ? '#fef08a' : '#f1f5f9') + ';display:flex;align-items:center;justify-content:center;font-size:20px;cursor:pointer" title="点击查看一星期完美连胜周大宝箱奖励">🎁</button>'
          : '<div style="width:32px;height:32px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:15px;font-weight:900;color:#fff;background:' + (isDone ? 'linear-gradient(135deg,#ff9600,#f59e0b)' : '#e5e5e5') + ';box-shadow:' + (isDone ? '0 3px 10px rgba(255,150,0,.35)' : 'none') + '">' + (isDone ? '✓' : '') + '</div>')
        + '</div>';
    }).join('');

    m.innerHTML = '<div></div>'
      + '<div style="max-width:400px;width:100%">'
      /* 1:1 复刻图3 发光渐变多邻国大火焰 */
      + '<svg viewBox="0 0 120 130" width="118" height="126" style="display:block;margin:0 auto">'
      + '<defs><linearGradient id="zxFlG" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#ff6b00"/><stop offset="100%" stop-color="#ffc800"/></linearGradient></defs>'
      + '<ellipse cx="60" cy="116" rx="34" ry="8" fill="#fef3c7"/>'
      + '<path d="M62 10 C82 32 102 52 96 82 C92 104 78 114 60 114 C40 114 24 100 24 78 C24 60 32 48 38 36 C42 46 48 48 50 42 C52 28 56 18 62 10 Z" fill="#fde68a"/>'
      + '<path d="M62 22 C78 40 92 56 88 80 C85 98 74 106 60 106 C45 106 33 95 33 77 C33 63 39 54 44 45 C48 53 53 53 55 47 C56 36 58 29 62 22 Z" fill="url(#zxFlG)"/>'
      + '<path d="M60 60 C68 70 74 78 72 88 C70 96 65 100 60 100 C54 100 49 95 49 87 C49 78 55 68 60 60 Z" fill="#fff"/>'
      + '</svg>'
      + '<div style="font-size:66px;font-weight:900;color:#ff9600;line-height:1.02;margin-top:4px;letter-spacing:1px">' + streak + '</div>'
      + '<div style="font-size:21px;font-weight:900;color:#ff9600;margin-bottom:26px">连胜战绩</div>'
      /* 7天连胜横条 */
      + '<div style="display:flex;align-items:center;justify-content:space-between;background:#fffdf7;border:2px solid #fde68a;border-radius:20px;padding:12px 10px;margin-bottom:18px">' + dayNodes + '</div>'
      + '<div style="font-size:15px;font-weight:800;color:#4b5563;line-height:1.6">'
      + (remDays > 0 ? ('再连续练习 <strong style="color:#ff9600">' + remDays + ' 天</strong>，就能拿下你的完美连胜周奖励！') : '🎉 太牛啦！你已拿下本周完美连胜周宝箱奖励！')
      + '</div></div>'
      /* 底部 1:1 复刻蓝色 3D 按钮 + 分享图标 */
      + '<div style="max-width:400px;width:100%;display:flex;gap:10px;align-items:center">'
      + '<button type="button" id="zxStrShare" style="width:52px;height:50px;border:2px solid #e5e5e5;border-bottom-width:4px;background:#fff;color:#1cb0f6;border-radius:16px;font-size:20px;font-weight:900;cursor:pointer" title="查看年度/月度报告">📤</button>'
      + '<button type="button" id="zxStrGo" style="flex:1;height:50px;border:0;border-radius:16px;background:#1cb0f6;color:#fff;font-size:16px;font-weight:900;cursor:pointer;box-shadow:0 4px 0 #1899d6">谁也挡不住 ' + userLabel + ' ヾ!</button>'
      + '</div>';

    document.body.appendChild(m);
    if (window.ZXCreative) ZXCreative.sfx('win');
    m.querySelector('#zxStrGo').onclick = function () { m.remove(); };
    m.querySelector('#zxStrShare').onclick = function () { m.remove(); if (window.ZXDuoVivid && ZXDuoVivid.openReportModal) ZXDuoVivid.openReportModal('monthly'); };
  }

  /* ===== 3. 1:1 复刻图4 多邻国「3×3 雪上飞套装拼图」解锁大屏 ===== */
  function unlockNextPuzzlePiece() {
    var owned = loadPuzzle();
    for (var i = 0; i < 9; i++) {
      if (owned.indexOf(i) === -1) {
        owned.push(i);
        savePuzzle(owned);
        return i;
      }
    }
    return 8;
  }

  function openPuzzleBoard(highlightIdx) {
    var old = document.getElementById('zxDuoPuzzleModal');
    if (old) old.remove();
    var owned = loadPuzzle();
    var cnt = owned.length;
    var pct = Math.round((cnt / 9) * 100);

    var m = document.createElement('div');
    m.id = 'zxDuoPuzzleModal';
    m.style.cssText = 'position:fixed;inset:0;z-index:99999;background:#fff;display:flex;flex-direction:column;align-items:center;justify-content:space-between;padding:24px 20px 26px;font-family:"DIN Round Pro","PingFang SC","Microsoft YaHei",sans-serif;text-align:center;overflow-y:auto';

    // 3×3 拼图格：未解锁为天蓝 #1cb0f6 + 白小鸟剪影；已解锁显露对应的「雪上飞」滑雪连贯插画切片！
    var whiteBird = '<svg viewBox="0 0 60 50" width="38" height="32"><path d="M12 24 C11 11 20 6 28 10 Q30 12 32 10 C40 6 49 11 48 24 C48 38 40 46 30 46 C20 46 12 38 12 24 Z" fill="#fff"/><path d="M6 26 Q10 18 14 25 Z M54 26 Q50 18 46 25 Z" fill="#fff"/></svg>';
    var fullArtSvg = encodeURIComponent(
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 300">'
      + '<rect width="300" height="300" fill="#bae6fd"/>'
      + '<path d="M0 175 Q90 95 190 155 T300 130 L300 300 L0 300 Z" fill="#e0f2fe"/>'
      + '<path d="M0 220 Q120 170 300 240 L300 300 L0 300 Z" fill="#38bdf8"/>'
      /* 滑雪松树与橙色雪橇滑板 */
      + '<polygon points="45,250 75,180 105,250" fill="#0284c7"/><polygon points="220,255 255,175 290,255" fill="#0369a1"/>'
      + '<path d="M95 195 L235 255 Q255 262 248 278 Q238 292 215 282 L80 222 Z" fill="#f97316" stroke="#c2410c" stroke-width="4"/>'
      + '<circle cx="150" cy="140" r="46" fill="#2563eb"/><rect x="118" y="130" width="64" height="24" rx="12" fill="#facc15" stroke="#1e3a8a" stroke-width="5"/>'
      + '<rect x="122" y="182" width="56" height="44" rx="14" fill="#ef4444"/><rect x="115" y="176" width="70" height="14" rx="7" fill="#fde047"/>'
      + '<circle cx="60" cy="60" r="10" fill="#fff"/><circle cx="240" cy="70" r="14" fill="#fff"/><circle cx="190" cy="45" r="7" fill="#fff"/>'
      + '</svg>'
    );

    var cellsHtml = '';
    for (var i = 0; i < 9; i++) {
      var has = owned.indexOf(i) >= 0;
      var col = i % 3, row = Math.floor(i / 3);
      var isNew = i === highlightIdx;
      cellsHtml += '<div style="aspect-ratio:1/1;border-radius:14px;overflow:hidden;display:flex;align-items:center;justify-content:center;border:' + (isNew ? '3px solid #a855f7;box-shadow:0 0 0 4px rgba(168,85,247,.25)' : '2px solid rgba(255,255,255,.55)') + ';'
        + (has
          ? ('background-image:url(\'data:image/svg+xml,' + fullArtSvg + '\');background-size:300% 300%;background-position:' + (col * 50) + '% ' + (row * 50) + '%;')
          : 'background:#1cb0f6;')
        + '">' + (has ? '' : whiteBird) + '</div>';
    }

    m.innerHTML = '<div></div>'
      + '<div style="max-width:360px;width:100%">'
      /* 顶部探头滑雪小人（1:1 复刻图4） */
      + '<svg viewBox="0 0 120 76" width="110" height="70" style="display:block;margin:0 auto -8px;position:relative;z-index:2">'
      + '<circle cx="60" cy="14" r="9" fill="#93c5fd"/>'
      + '<path d="M28 48 C28 18 92 18 92 48 Z" fill="#2563eb"/>'
      + '<rect x="34" y="42" width="52" height="28" rx="14" fill="#ffd9c7"/>'
      + '<rect x="34" y="34" width="52" height="22" rx="11" fill="#1e3a8a"/><rect x="40" y="38" width="40" height="14" rx="7" fill="#fde047" opacity=".85"/>'
      + '<rect x="26" y="62" width="68" height="14" rx="7" fill="#fef08a"/>'
      + '</svg>'
      /* 3×3 天蓝拼图底框 */
      + '<div style="background:#cbe7f5;padding:12px;border-radius:26px;box-shadow:0 12px 28px rgba(28,176,246,.18);margin-bottom:18px">'
      + '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:6px">' + cellsHtml + '</div>'
      + '</div>'
      /* 进度条 X / 9 */
      + '<div style="position:relative;height:18px;background:#e5e5e5;border-radius:999px;overflow:hidden;margin-bottom:14px">'
      + '<div style="height:100%;width:' + pct + '%;background:#1cb0f6;border-radius:999px;transition:width .4s"></div>'
      + '<span style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-size:11.5px;font-weight:900;color:#475569">' + cnt + ' / 9</span>'
      + '</div>'
      + '<div style="font-size:18px;font-weight:900;color:#3c3c3c;line-height:1.5">'
      + (cnt >= 9
        ? '🎉 恭喜集齐 <span style="color:#1cb0f6">雪上飞</span> 全部 9 块套装拼图！专属套装已解锁！'
        : '你拿到了 <span style="color:#1cb0f6">雪上飞</span> 套装拼图的一块碎片！完成拼图就能解锁套装！')
      + '</div></div>'
      + '<div style="max-width:360px;width:100%">'
      + '<button type="button" id="zxPuzClose" style="width:100%;height:50px;border:0;border-radius:16px;background:#1cb0f6;color:#fff;font-size:16px;font-weight:900;cursor:pointer;box-shadow:0 4px 0 #1899d6">继续</button>'
      + '</div>';

    document.body.appendChild(m);
    if (window.ZXCreative) ZXCreative.sfx('sparkle');
    m.querySelector('#zxPuzClose').onclick = function () { m.remove(); };
  }

  window.ZXDuoRadio = {
    openRadioStudio: openRadioStudio,
    openStreakCelebration: openStreakCelebration,
    openPuzzleBoard: openPuzzleBoard,
    unlockNextPuzzlePiece: unlockNextPuzzlePiece,
    loadPuzzle: loadPuzzle
  };
})();
