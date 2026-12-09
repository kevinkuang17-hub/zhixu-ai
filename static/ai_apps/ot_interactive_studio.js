/* 知序 AI 教师应用广场 · 1:1 OurTeacher 交互式学科小游戏 / 音频听写 / 教学工具引擎 */
(function(){
  'use strict';

  // ---- Web Audio Sound Effects (zero external files needed) ----
  let _actx = null;
  function sfx(type){
    try{
      if(!_actx) _actx = new (window.AudioContext || window.webkitAudioContext)();
      if(_actx.state === 'suspended') _actx.resume();
      const now = _actx.currentTime;
      const o = _actx.createOscillator();
      const g = _actx.createGain();
      o.connect(g); g.connect(_actx.destination);
      if(type === 'ok'){
        o.type = 'sine';
        o.frequency.setValueAtTime(523, now);
        o.frequency.setValueAtTime(659, now + 0.08);
        o.frequency.setValueAtTime(784, now + 0.16);
        g.gain.setValueAtTime(0.16, now);
        g.gain.exponentialRampToValueAtTime(0.001, now + 0.32);
        o.start(now); o.stop(now + 0.34);
      }else if(type === 'bad'){
        o.type = 'sawtooth';
        o.frequency.setValueAtTime(220, now);
        o.frequency.exponentialRampToValueAtTime(110, now + 0.25);
        g.gain.setValueAtTime(0.14, now);
        g.gain.exponentialRampToValueAtTime(0.001, now + 0.28);
        o.start(now); o.stop(now + 0.3);
      }else if(type === 'tick'){
        o.type = 'triangle';
        o.frequency.setValueAtTime(880, now);
        g.gain.setValueAtTime(0.08, now);
        g.gain.exponentialRampToValueAtTime(0.001, now + 0.05);
        o.start(now); o.stop(now + 0.06);
      }else if(type === 'win'){
        [523,659,784,1046].forEach((f, i) => {
          const oo = _actx.createOscillator(), gg = _actx.createGain();
          oo.type = 'triangle'; oo.connect(gg); gg.connect(_actx.destination);
          oo.frequency.setValueAtTime(f, now + i * 0.1);
          gg.gain.setValueAtTime(0.16, now + i * 0.1);
          gg.gain.exponentialRampToValueAtTime(0.001, now + i * 0.1 + 0.28);
          oo.start(now + i * 0.1); oo.stop(now + i * 0.1 + 0.3);
        });
      }
    }catch(e){}
  }

  function speak(text, lang, rate){
    try{
      if(!('speechSynthesis' in window)) return;
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(String(text || ''));
      u.lang = lang || (/^[a-zA-Z0-9\s.,!?'-]+$/.test(text) ? 'en-US' : 'zh-CN');
      u.rate = rate || 0.95;
      window.speechSynthesis.speak(u);
    }catch(e){}
  }

  function esc(s){
    return String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
  }

  function shuffle(arr){
    const a = arr.slice();
    for(let i = a.length - 1; i > 0; i--){
      const j = Math.floor(Math.random() * (i + 1));
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
  }

  // ---- Built-in Rich Presets ----
  const PRESET_WORDS_EN = [
    ['apple','苹果','/ˈæpl/','An apple a day keeps the doctor away.'],
    ['elephant','大象','/ˈelɪfənt/','The elephant has a long nose.'],
    ['giraffe','长颈鹿','/dʒəˈrɑːf/','Look at that tall giraffe!'],
    ['school','学校','/skuːl/','I go to school every morning.'],
    ['library','图书馆','/ˈlaɪbrəri/','We read books in the library.'],
    ['sunny','晴朗的','/ˈsʌni/','It is warm and sunny today.'],
    ['teacher','老师','/ˈtiːtʃə/','Our English teacher is very kind.'],
    ['pencil','铅笔','/ˈpensl/','May I borrow your pencil?'],
    ['happy','开心的','/ˈhæpi/','Everyone is happy in class.'],
    ['rainbow','彩虹','/ˈreɪnbəʊ/','There is a rainbow after the rain.'],
    ['panda','熊猫','/ˈpændə/','The panda loves eating bamboo.'],
    ['morning','早晨','/ˈmɔːnɪŋ/','Good morning, boys and girls!'],
  ];
  const PRESET_PINYIN = [
    ['春风','chūn fēng'],['花朵','huā duǒ'],['快乐','kuài lè'],['阳光','yáng guāng'],
    ['朋友','péng you'],['学习','xué xí'],['书本','shū běn'],['月亮','yuè liang'],
    ['勇敢','yǒng gǎn'],['团结','tuán jié'],
  ];
  const PRESET_POEMS = [
    ['床前明月光','疑是地上霜'],['举头望明月','低头思故乡'],
    ['春眠不觉晓','处处闻啼鸟'],['夜来风雨声','花落知多少'],
    ['白日依山尽','黄河入海流'],['欲穷千里目','更上一层楼'],
    ['鹅鹅鹅','曲项向天歌'],['白毛浮绿水','红掌拨清波'],
  ];
  const PRESET_BE_CARDS = [
    ['I ___ a student.','am','第一人称单数 I 搭配 am'],
    ['You ___ my good friend.','are','第二人称 you 搭配 are'],
    ['He ___ playing football.','is','第三人称单数 he 搭配 is'],
    ['She ___ very kind.','is','第三人称单数 she 搭配 is'],
    ['It ___ a cute cat.','is','第三人称单数 it 搭配 is'],
    ['We ___ in Class 3.','are','复数主语 we 搭配 are'],
    ['They ___ reading books.','are','复数主语 they 搭配 are'],
    ['The apples ___ red.','are','复数名词 apples 搭配 are'],
  ];
  const PRESET_DIALOGUE = [
    {who:'Teacher', text:'Good morning, class! What is the weather like today?', zh:'同学们早上好！今天天气怎么样？'},
    {who:'Amy', text:'It is sunny and warm. Let us go to the park!', zh:'今天晴朗又温暖，我们去公园吧！'},
    {who:'Tom', text:'Great idea! I can fly my new kite there.', zh:'好主意！我可以在那里放我的新风筝。'},
    {who:'Teacher', text:'Remember to take some water and stay safe.', zh:'记得带上水，注意安全哦。'},
  ];

  // ---- Mode Router ----
  function resolveInteractiveMode(appName){
    const n = String(appName || '');
    if(/双人PK消消乐/.test(n)) return {mode:'match', sub:'dual'};
    if(/听写消消乐/.test(n)) return {mode:'match', sub:'audio'};
    if(/汉字拼音消消乐/.test(n)) return {mode:'match', sub:'pinyin'};
    if(/古诗消消乐/.test(n)) return {mode:'match', sub:'poem'};
    if(/口算消消乐/.test(n)) return {mode:'match', sub:'math'};
    if(/单词消消乐|趣味对对碰/.test(n)) return {mode:'match', sub:'en'};

    if(/计算大PK|双人成行数学版/.test(n)) return {mode:'pk', sub:'math'};
    if(/看拼音选汉字/.test(n)) return {mode:'pk', sub:'pinyin'};
    if(/单词PK|知识抢答|词语赛跑/.test(n)) return {mode:'pk', sub:'en'};

    if(/古诗九宫格/.test(n)) return {mode:'poem_grid', sub:'poem'};
    if(/be动词翻翻卡/.test(n)) return {mode:'flashcard', sub:'be'};
    if(/英语课本点读|单词拼读/.test(n)) return {mode:'reader', sub:'en'};
    if(/单词记忆卡片|AI单词卡|认字|可撕小诗句/.test(n)) return {mode:'flashcard', sub:'en'};

    if(/英语对话音频/.test(n)) return {mode:'dictation', sub:'dialogue'};
    if(/语文听写音频/.test(n)) return {mode:'dictation', sub:'zh'};
    if(/英语听写音频|英语听写播放器/.test(n)) return {mode:'dictation', sub:'en'};

    if(/英语单词默写纸/.test(n)) return {mode:'worksheet', sub:'en'};
    if(/语文字词默写纸|语文课文默写纸/.test(n)) return {mode:'worksheet', sub:'zh'};
    if(/课文挖空练习/.test(n)) return {mode:'worksheet', sub:'cloze'};
    if(/入园签到表/.test(n)) return {mode:'worksheet', sub:'signin'};

    if(/女巫的毒药|正话反做/.test(n)) return {mode:'witch', sub:'poison'};
    if(/单词五子棋/.test(n)) return {mode:'gomoku', sub:'en'};
    if(/单词华容道|趣味拼图/.test(n)) return {mode:'slider', sub:'en'};

    if(/天气转盘/.test(n)) return {mode:'wheel', sub:'weather'};
    if(/抽奖大转盘|随机点名|隔空手势抽奖/.test(n)) return {mode:'wheel', sub:'prize'};

    if(/时钟生成器/.test(n)) return {mode:'clock', sub:'clock'};
    if(/倒计时生成器|秒表计时器/.test(n)) return {mode:'timer', sub:/秒表/.test(n)?'stopwatch':'countdown'};
    if(/教室分贝管家/.test(n)) return {mode:'dbmeter', sub:'mic'};
    return null;
  }

  let _activeCleanups = [];
  function cleanupAll(){
    _activeCleanups.forEach(fn => { try{ fn(); }catch(e){} });
    _activeCleanups = [];
    try{ if('speechSynthesis' in window) window.speechSynthesis.cancel(); }catch(e){}
  }

  function openInteractiveStudio(appObj, fallbackToAiFn){
    const spec = resolveInteractiveMode(appObj.name);
    if(!spec) return false;
    cleanupAll();

    let mask = document.getElementById('otStudioMask');
    if(!mask){
      mask = document.createElement('div');
      mask.id = 'otStudioMask';
      mask.style.cssText = 'position:fixed;inset:0;background:rgba(15,23,42,.58);backdrop-filter:blur(5px);z-index:1070;display:flex;align-items:center;justify-content:center;padding:14px';
      mask.innerHTML = `
        <div id="otStudioBox" style="width:1120px;max-width:100%;height:88vh;background:#fffdf9;border-radius:22px;box-shadow:0 24px 64px rgba(15,23,42,.3);display:flex;flex-direction:column;overflow:hidden;border:1px solid #ede6dc">
          <div style="display:flex;align-items:center;justify-content:space-between;padding:13px 20px;background:#fff;border-bottom:1px solid #efe8de;gap:10px;flex-wrap:wrap">
            <div style="display:flex;align-items:center;gap:11px">
              <div id="otStIco" style="width:38px;height:38px;border-radius:11px;display:grid;place-items:center;font-size:20px">✨</div>
              <div>
                <div style="display:flex;align-items:center;gap:8px">
                  <strong id="otStTitle" style="font-size:16px;color:#0f172a"></strong>
                  <span style="padding:2px 8px;border-radius:999px;background:#ecfdf5;color:#059669;font-size:11px;font-weight:800">交互实操版 · 1:1 课堂可用</span>
                </div>
                <div id="otStSub" style="font-size:12px;color:#64748b">支持投屏全屏互动、自定义词库与实时音效</div>
              </div>
            </div>
            <div style="display:flex;align-items:center;gap:8px">
              <button type="button" id="otStAiBtn" style="border:1px solid #dbeafe;background:#eff6ff;color:#2563eb;border-radius:999px;padding:6px 13px;font-size:12px;font-weight:700;cursor:pointer">✨ AI 深度定制</button>
              <button type="button" id="otStFullBtn" style="border:1px solid #e2e8f0;background:#fff;color:#334155;border-radius:999px;padding:6px 13px;font-size:12px;font-weight:700;cursor:pointer">⛶ 全屏投屏</button>
              <button type="button" id="otStCloseBtn" style="width:34px;height:34px;border-radius:50%;border:none;background:#f1f5f9;color:#475569;font-size:17px;cursor:pointer">✕</button>
            </div>
          </div>
          <div id="otStBody" style="flex:1;overflow-y:auto;padding:18px 22px;background:#faf8f5"></div>
        </div>`;
      document.body.appendChild(mask);
      mask.addEventListener('click', e => { if(e.target === mask) closeStudio(); });
      document.getElementById('otStCloseBtn').onclick = closeStudio;
      document.getElementById('otStFullBtn').onclick = () => {
        const box = document.getElementById('otStudioBox');
        if(!document.fullscreenElement) box.requestFullscreen && box.requestFullscreen().catch(()=>{});
        else document.exitFullscreen && document.exitFullscreen().catch(()=>{});
      };
    }

    function closeStudio(){
      cleanupAll();
      mask.style.display = 'none';
    }

    const ico = document.getElementById('otStIco');
    ico.textContent = appObj.ico || '🎮';
    ico.style.background = appObj.bg || '#eff6ff';
    ico.style.color = appObj.color || '#2563eb';
    document.getElementById('otStTitle').textContent = appObj.name;
    document.getElementById('otStAiBtn').onclick = () => {
      closeStudio();
      if(typeof fallbackToAiFn === 'function') fallbackToAiFn(appObj);
    };
    mask.style.display = 'flex';

    const body = document.getElementById('otStBody');
    const runners = {
      match: renderMatchGame,
      pk: renderPkGame,
      flashcard: renderFlashcard,
      reader: renderReader,
      poem_grid: renderPoemGrid,
      dictation: renderDictation,
      worksheet: renderWorksheet,
      witch: renderWitchGame,
      gomoku: renderGomoku,
      slider: renderSlider,
      wheel: renderWheel,
      clock: renderClock,
      timer: renderTimer,
      dbmeter: renderDbMeter,
    };
    (runners[spec.mode] || renderMatchGame)(body, appObj, spec.sub);
    return true;
  }

  // ==================== 1. 消消乐引擎 ====================
  function renderMatchGame(body, appObj, sub){
    let pairs = [];
    if(sub === 'pinyin') pairs = PRESET_PINYIN.slice(0, 8);
    else if(sub === 'poem') pairs = PRESET_POEMS.slice(0, 8);
    else if(sub === 'math'){
      for(let i=0;i<8;i++){
        const a = 6 + Math.floor(Math.random()*18), b = 3 + Math.floor(Math.random()*15);
        pairs.push([`${a} + ${b}`, String(a+b)]);
      }
    }else{
      pairs = PRESET_WORDS_EN.slice(0, 8).map(w => [w[0], w[1]]);
    }

    let sec = 0, timerId = null, score = 0, combo = 0, selected = null, matchedCount = 0;
    const colors = ['#fef3c7','#dbeafe','#fce7f3','#dcfce7','#ede9fe','#ffedd5','#e0f2fe','#fae8ff'];

    function startBoard(customPairs){
      if(customPairs) pairs = customPairs;
      if(timerId) clearInterval(timerId);
      sec = 0; score = 0; combo = 0; selected = null; matchedCount = 0;
      const cards = [];
      pairs.forEach((p, idx) => {
        cards.push({id:`a${idx}`, pid:idx, side:'L', text:p[0], speakText:p[0], audioOnly:(sub==='audio')});
        cards.push({id:`b${idx}`, pid:idx, side:'R', text:p[1], speakText:p[0], audioOnly:false});
      });
      const deck = shuffle(cards);

      body.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:14px;background:#fff;padding:12px 16px;border-radius:14px;border:1px solid #eee7dd">
          <div style="display:flex;gap:16px;align-items:center;font-size:14px;font-weight:800;color:#1e293b">
            <span>⏱ 用时：<b id="mgTime" style="color:#2563eb">0</b>s</span>
            <span>⭐ 得分：<b id="mgScore" style="color:#f59e0b">0</b></span>
            <span>🔥 连击：<b id="mgCombo" style="color:#ef4444">0</b></span>
            <span>✅ 进度：<b id="mgProg">0/${pairs.length}</b></span>
          </div>
          <div style="display:flex;gap:8px">
            <button type="button" id="mgEditBtn" style="border:1px solid #e2e8f0;background:#fff;border-radius:9px;padding:6px 12px;font-size:12.5px;font-weight:700;cursor:pointer">📝 自定义词库</button>
            <button type="button" id="mgRestartBtn" style="border:none;background:#2563eb;color:#fff;border-radius:9px;padding:6px 14px;font-size:12.5px;font-weight:700;cursor:pointer">🔄 重新开局</button>
          </div>
        </div>
        <div id="mgEditor" style="display:none;background:#fff;padding:12px 14px;border-radius:12px;border:1px solid #dbeafe;margin-bottom:12px">
          <div style="font-size:12px;color:#475569;margin-bottom:6px;font-weight:700">每行一对，用中文或英文逗号隔开（例如：apple, 苹果）</div>
          <textarea id="mgRaw" style="width:100%;height:96px;border:1px solid #cbd5e1;border-radius:8px;padding:8px;font-size:13px">${pairs.map(p=>p[0]+', '+p[1]).join('\n')}</textarea>
          <div style="margin-top:8px;display:flex;gap:8px;justify-content:flex-end">
            <button type="button" id="mgApplyBtn" style="border:none;background:#10b981;color:#fff;padding:6px 14px;border-radius:8px;font-size:12.5px;font-weight:700;cursor:pointer">应用并开始</button>
          </div>
        </div>
        <div id="mgGrid" style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px"></div>`;

      const grid = document.getElementById('mgGrid');
      deck.forEach((c, i) => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.dataset.idx = i;
        btn.style.cssText = `min-height:92px;border-radius:16px;border:2px solid #e7e0d6;background:${colors[i % colors.length]};color:#1e293b;font-size:18px;font-weight:800;cursor:pointer;transition:all .18s;padding:10px;box-shadow:0 4px 10px rgba(0,0,0,.04)`;
        btn.innerHTML = c.audioOnly ? `<span style="font-size:24px">🔊</span><div style="font-size:12px;color:#475569;margin-top:3px">点击听音配对</div>` : esc(c.text);
        btn.onclick = () => {
          if(btn.dataset.done === '1') return;
          if(c.audioOnly || sub === 'en') speak(c.speakText, sub === 'en' || sub === 'audio' ? 'en-US' : 'zh-CN');
          if(selected && selected.btn === btn){
            btn.style.transform = ''; btn.style.borderColor = '#e7e0d6'; selected = null; return;
          }
          btn.style.transform = 'scale(1.04)';
          btn.style.borderColor = '#2563eb';
          if(!selected){
            selected = {btn, card:c};
            sfx('tick');
            return;
          }
          const prev = selected; selected = null;
          if(prev.card.pid === c.pid && prev.card.side !== c.side){
            sfx('ok');
            combo++; score += 10 + combo * 2; matchedCount++;
            [prev.btn, btn].forEach(b => {
              b.dataset.done = '1';
              b.style.opacity = '0.18';
              b.style.transform = 'scale(0.9)';
              b.style.pointerEvents = 'none';
            });
            document.getElementById('mgScore').textContent = score;
            document.getElementById('mgCombo').textContent = combo;
            document.getElementById('mgProg').textContent = `${matchedCount}/${pairs.length}`;
            if(matchedCount === pairs.length){
              clearInterval(timerId);
              sfx('win');
              grid.innerHTML = `<div style="grid-column:1/-1;text-align:center;padding:56px 20px;background:#fff;border-radius:18px;border:2px solid #fde68a">
                <div style="font-size:52px">🏆</div>
                <h3 style="font-size:24px;font-weight:900;color:#0f172a;margin:10px 0">全部消除成功！</h3>
                <p style="font-size:15px;color:#475569">总用时 <b>${sec} 秒</b> · 最终得分 <b style="color:#f59e0b">${score} 分</b></p>
                <button type="button" onclick="document.getElementById('mgRestartBtn').click()" style="margin-top:12px;border:none;background:linear-gradient(135deg,#f59e0b,#ef4444);color:#fff;padding:10px 24px;border-radius:999px;font-size:15px;font-weight:800;cursor:pointer">再来一局 ✨</button>
              </div>`;
            }
          }else{
            sfx('bad');
            combo = 0;
            document.getElementById('mgCombo').textContent = 0;
            [prev.btn, btn].forEach(b => { b.style.borderColor = '#ef4444'; });
            setTimeout(() => {
              [prev.btn, btn].forEach(b => {
                if(b.dataset.done !== '1'){ b.style.transform = ''; b.style.borderColor = '#e7e0d6'; }
              });
            }, 380);
          }
        };
        grid.appendChild(btn);
      });

      document.getElementById('mgEditBtn').onclick = () => {
        const ed = document.getElementById('mgEditor');
        ed.style.display = ed.style.display === 'none' ? 'block' : 'none';
      };
      document.getElementById('mgRestartBtn').onclick = () => startBoard();
      document.getElementById('mgApplyBtn').onclick = () => {
        const lines = document.getElementById('mgRaw').value.split('\n').map(s => s.trim()).filter(Boolean);
        const parsed = lines.map(l => l.split(/[,，\t]+/).map(x => x.trim())).filter(x => x.length >= 2);
        if(parsed.length >= 2) startBoard(parsed.slice(0, 12));
      };

      timerId = setInterval(() => {
        sec++;
        const el = document.getElementById('mgTime');
        if(el) el.textContent = sec;
      }, 1000);
      _activeCleanups.push(() => clearInterval(timerId));
    }
    startBoard();
  }

  // ==================== 2. 双人课堂大 PK 引擎 ====================
  function renderPkGame(body, appObj, sub){
    function makeQ(){
      if(sub === 'math'){
        const a = 5 + Math.floor(Math.random()*25), b = 3 + Math.floor(Math.random()*20);
        const op = Math.random() > 0.4 ? '+' : '-';
        const x = Math.max(a,b), y = Math.min(a,b);
        const ans = op === '+' ? x+y : x-y;
        const opts = shuffle([ans, ans+1, ans+2, Math.max(0, ans-2)]).map(String);
        return {q:`${x} ${op} ${y} = ?`, ans:String(ans), opts};
      }
      if(sub === 'pinyin'){
        const pool = shuffle(PRESET_PINYIN);
        const target = pool[0];
        const opts = shuffle([target[0], pool[1][0], pool[2][0], pool[3][0]]);
        return {q:target[1], ans:target[0], opts};
      }
      const pool = shuffle(PRESET_WORDS_EN);
      const target = pool[0];
      const opts = shuffle([target[1], pool[1][1], pool[2][1], pool[3][1]]);
      return {q:target[0], ans:target[1], opts, speak:target[0]};
    }

    let sL = 0, sR = 0, goal = 8, qL = makeQ(), qR = makeQ();
    function draw(){
      const pct = Math.min(92, Math.max(8, 50 + (sL - sR) * 6));
      body.innerHTML = `
        <div style="background:#fff;border-radius:16px;padding:14px 18px;border:1px solid #eee7dd;margin-bottom:14px">
          <div style="display:flex;justify-content:space-between;align-items:center;font-weight:900;font-size:16px;margin-bottom:8px">
            <span style="color:#ef4444">🔴 红队：${sL} / ${goal}</span>
            <span style="font-size:13px;color:#64748b">双人同屏竞速 · 先答对 ${goal} 题获胜！</span>
            <span style="color:#2563eb">🔵 蓝队：${sR} / ${goal}</span>
          </div>
          <div style="height:14px;border-radius:999px;background:#dbeafe;overflow:hidden;position:relative">
            <div style="height:100%;width:${pct}%;background:linear-gradient(90deg,#ef4444,#f97316);transition:width .25s"></div>
          </div>
        </div>
        ${(sL >= goal || sR >= goal) ? `
          <div style="text-align:center;padding:56px 20px;background:#fff;border-radius:20px;border:2px solid #fde68a">
            <div style="font-size:56px">🎉🏆🎉</div>
            <h2 style="font-size:28px;font-weight:900;margin:10px 0;color:${sL>=goal?'#ef4444':'#2563eb'}">${sL>=goal?'红队获胜！':'蓝队获胜！'}</h2>
            <p style="color:#64748b;font-size:15px">比分 ${sL} : ${sR}</p>
            <button type="button" id="pkReset" style="margin-top:12px;border:none;background:#2563eb;color:#fff;padding:11px 28px;border-radius:999px;font-size:15px;font-weight:800;cursor:pointer">再来一场 PK</button>
          </div>
        ` : `
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px">
          <div style="background:#fff5f5;border:2px solid #fecaca;border-radius:20px;padding:18px">
            <div style="text-align:center;font-size:13px;font-weight:800;color:#dc2626;margin-bottom:8px">红队答题区</div>
            <div style="text-align:center;font-size:32px;font-weight:900;color:#0f172a;padding:18px;background:#fff;border-radius:14px;margin-bottom:14px">${esc(qL.q)}</div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
              ${qL.opts.map(o => `<button type="button" class="pk-l-btn" data-v="${esc(o)}" style="padding:16px 10px;border-radius:14px;border:2px solid #fca5a5;background:#fff;font-size:18px;font-weight:800;color:#1e293b;cursor:pointer">${esc(o)}</button>`).join('')}
            </div>
          </div>
          <div style="background:#eff6ff;border:2px solid #bfdbfe;border-radius:20px;padding:18px">
            <div style="text-align:center;font-size:13px;font-weight:800;color:#2563eb;margin-bottom:8px">蓝队答题区</div>
            <div style="text-align:center;font-size:32px;font-weight:900;color:#0f172a;padding:18px;background:#fff;border-radius:14px;margin-bottom:14px">${esc(qR.q)}</div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
              ${qR.opts.map(o => `<button type="button" class="pk-r-btn" data-v="${esc(o)}" style="padding:16px 10px;border-radius:14px;border:2px solid #93c5fd;background:#fff;font-size:18px;font-weight:800;color:#1e293b;cursor:pointer">${esc(o)}</button>`).join('')}
            </div>
          </div>
        </div>`}`;

      const rst = document.getElementById('pkReset');
      if(rst){ rst.onclick = () => { sL=0; sR=0; qL=makeQ(); qR=makeQ(); draw(); }; return; }
      body.querySelectorAll('.pk-l-btn').forEach(b => b.onclick = () => {
        if(b.dataset.v === qL.ans){ sL++; sfx(sL>=goal?'win':'ok'); qL = makeQ(); draw(); }
        else { sfx('bad'); b.style.background = '#fee2e2'; }
      });
      body.querySelectorAll('.pk-r-btn').forEach(b => b.onclick = () => {
        if(b.dataset.v === qR.ans){ sR++; sfx(sR>=goal?'win':'ok'); qR = makeQ(); draw(); }
        else { sfx('bad'); b.style.background = '#fee2e2'; }
      });
    }
    draw();
  }

  // ==================== 3. 翻翻卡 / 记忆卡引擎 ====================
  function renderFlashcard(body, appObj, sub){
    const cards = sub === 'be'
      ? PRESET_BE_CARDS.map(c => ({front:c[0], sub:'点击翻转查看正确答案', back:c[1], note:c[2], lang:'en-US'}))
      : PRESET_WORDS_EN.map(w => ({front:w[0], sub:w[2], back:w[1], note:w[3], lang:'en-US'}));
    let idx = 0, flipped = false, mastered = new Set();

    function draw(){
      const c = cards[idx];
      body.innerHTML = `
        <div style="max-width:680px;margin:10px auto;text-align:center">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px;font-size:13.5px;font-weight:700;color:#475569">
            <span>第 ${idx+1} / ${cards.length} 张</span>
            <span style="color:#10b981">✅ 已掌握：${mastered.size} 张</span>
          </div>
          <div id="fcCard" style="min-height:280px;border-radius:24px;background:${flipped?'linear-gradient(135deg,#eff6ff,#dbeafe)':'#fff'};border:2px solid ${flipped?'#60a5fa':'#ede6dc'};box-shadow:0 12px 32px rgba(15,23,42,.08);display:flex;flex-direction:column;align-items:center;justify-content:center;padding:30px;cursor:pointer;transition:all .2s">
            ${!flipped ? `
              <div style="font-size:42px;font-weight:900;color:#0f172a;margin-bottom:10px">${esc(c.front)}</div>
              <div style="font-size:16px;color:#64748b;margin-bottom:16px">${esc(c.sub)}</div>
              <button type="button" id="fcSpeak" style="border:none;background:#eff6ff;color:#2563eb;padding:7px 16px;border-radius:999px;font-size:13px;font-weight:700;cursor:pointer">🔊 朗读发音</button>
            ` : `
              <div style="font-size:38px;font-weight:900;color:#1d4ed8;margin-bottom:10px">${esc(c.back)}</div>
              <div style="font-size:16px;color:#334155;max-width:480px;line-height:1.6">${esc(c.note)}</div>
            `}
          </div>
          <div style="display:flex;justify-content:center;gap:12px;margin-top:20px;flex-wrap:wrap">
            <button type="button" id="fcPrev" style="border:1px solid #cbd5e1;background:#fff;padding:10px 20px;border-radius:12px;font-weight:700;cursor:pointer">← 上一张</button>
            <button type="button" id="fcFlip" style="border:none;background:#f59e0b;color:#fff;padding:10px 24px;border-radius:12px;font-weight:800;cursor:pointer">🔄 翻面查看</button>
            <button type="button" id="fcKnow" style="border:none;background:#10b981;color:#fff;padding:10px 22px;border-radius:12px;font-weight:800;cursor:pointer">✅ 已掌握</button>
            <button type="button" id="fcNext" style="border:1px solid #cbd5e1;background:#fff;padding:10px 20px;border-radius:12px;font-weight:700;cursor:pointer">下一张 →</button>
          </div>
        </div>`;
      document.getElementById('fcCard').onclick = (e) => { if(e.target.id === 'fcSpeak') return; flipped = !flipped; sfx('tick'); draw(); };
      const sp = document.getElementById('fcSpeak');
      if(sp) sp.onclick = (e) => { e.stopPropagation(); speak(c.front.replace(/___/g,''), c.lang); };
      document.getElementById('fcFlip').onclick = () => { flipped = !flipped; sfx('tick'); draw(); };
      document.getElementById('fcPrev').onclick = () => { idx = (idx - 1 + cards.length) % cards.length; flipped = false; draw(); };
      document.getElementById('fcNext').onclick = () => { idx = (idx + 1) % cards.length; flipped = false; draw(); };
      document.getElementById('fcKnow').onclick = () => { mastered.add(idx); sfx('ok'); idx = (idx + 1) % cards.length; flipped = false; draw(); };
    }
    draw();
  }

  // ==================== 4. 课本点读 & 自然拼读 ====================
  function renderReader(body, appObj){
    let rate = 0.9;
    const units = PRESET_WORDS_EN;
    body.innerHTML = `
      <div style="background:#fff;border-radius:16px;padding:14px 18px;border:1px solid #eee7dd;margin-bottom:14px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
        <div style="font-size:14px;font-weight:800;color:#1e293b">👆 点击任意单词或例句即可真人语音点读</div>
        <div style="display:flex;gap:8px;align-items:center">
          <span style="font-size:12.5px;color:#64748b">语速：</span>
          <button type="button" class="rd-spd" data-r="0.65" style="border:1px solid #cbd5e1;background:#fff;padding:4px 10px;border-radius:8px;font-size:12px;font-weight:700;cursor:pointer">慢速 0.65x</button>
          <button type="button" class="rd-spd" data-r="0.9" style="border:1px solid #2563eb;background:#eff6ff;color:#2563eb;padding:4px 10px;border-radius:8px;font-size:12px;font-weight:700;cursor:pointer">标准 0.9x</button>
          <button type="button" class="rd-spd" data-r="1.15" style="border:1px solid #cbd5e1;background:#fff;padding:4px 10px;border-radius:8px;font-size:12px;font-weight:700;cursor:pointer">快速 1.15x</button>
        </div>
      </div>
      <div style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px">
        ${units.map((w, i) => `
          <div class="rd-tile" data-w="${esc(w[0])}" data-s="${esc(w[3])}" style="background:#fff;border:1.5px solid #ede6dc;border-radius:16px;padding:16px;cursor:pointer;transition:all .15s">
            <div style="display:flex;justify-content:space-between;align-items:center">
              <strong style="font-size:22px;color:#0f172a">${esc(w[0])}</strong>
              <span style="font-size:18px">🔊</span>
            </div>
            <div style="font-size:12.5px;color:#64748b;margin:4px 0">${esc(w[2])} · <b style="color:#2563eb">${esc(w[1])}</b></div>
            <div class="rd-sent" style="margin-top:8px;padding:8px 10px;background:#f8fafc;border-radius:10px;font-size:12.5px;color:#334155">📖 ${esc(w[3])}</div>
          </div>
        `).join('')}
      </div>`;
    body.querySelectorAll('.rd-spd').forEach(b => b.onclick = () => {
      rate = parseFloat(b.dataset.r);
      body.querySelectorAll('.rd-spd').forEach(x => { x.style.borderColor='#cbd5e1'; x.style.background='#fff'; x.style.color='#334155'; });
      b.style.borderColor='#2563eb'; b.style.background='#eff6ff'; b.style.color='#2563eb';
    });
    body.querySelectorAll('.rd-tile').forEach(t => {
      t.onclick = () => { speak(t.dataset.w, 'en-US', rate); t.style.borderColor='#3b82f6'; setTimeout(()=>t.style.borderColor='#ede6dc', 500); };
      t.querySelector('.rd-sent').onclick = (e) => { e.stopPropagation(); speak(t.dataset.s, 'en-US', rate); };
    });
  }

  // ==================== 5. 古诗九宫格 ====================
  function renderPoemGrid(body){
    const bank = [
      {title:'静夜思', line:'床前明月光', distract:'云风花雪'},
      {title:'春晓', line:'春眠不觉晓', distract:'山水月鸟'},
      {title:'登鹳雀楼', line:'白日依山尽', distract:'海风秋云'},
      {title:'咏鹅', line:'白毛浮绿水', distract:'青山红月'},
    ];
    let idx = 0, picked = '';
    function draw(){
      const p = bank[idx];
      const chars = shuffle((p.line + p.distract).split(''));
      picked = '';
      body.innerHTML = `
        <div style="max-width:520px;margin:10px auto;text-align:center">
          <div style="font-size:15px;font-weight:800;color:#475569;margin-bottom:8px">从九宫格中按顺序点出《${p.title}》的诗句</div>
          <div id="pgPicked" style="min-height:54px;background:#fff;border:2px dashed #f59e0b;border-radius:14px;display:flex;align-items:center;justify-content:center;font-size:28px;font-weight:900;letter-spacing:8px;color:#b45309;margin-bottom:16px"></div>
          <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:12px">
            ${chars.map(ch => `<button type="button" class="pg-ch" style="height:86px;border-radius:16px;border:2px solid #fde68a;background:#fffbeb;font-size:32px;font-weight:900;color:#78350f;cursor:pointer">${ch}</button>`).join('')}
          </div>
          <div style="margin-top:16px;display:flex;justify-content:center;gap:10px">
            <button type="button" id="pgClear" style="border:1px solid #cbd5e1;background:#fff;padding:8px 18px;border-radius:10px;font-weight:700;cursor:pointer">清空重选</button>
            <button type="button" id="pgNext" style="border:none;background:#2563eb;color:#fff;padding:8px 20px;border-radius:10px;font-weight:700;cursor:pointer">下一首 →</button>
          </div>
        </div>`;
      body.querySelectorAll('.pg-ch').forEach(b => b.onclick = () => {
        if(picked.length >= p.line.length) return;
        picked += b.textContent;
        document.getElementById('pgPicked').textContent = picked;
        b.style.opacity = '0.35'; b.disabled = true;
        sfx('tick');
        if(picked.length === p.line.length){
          if(picked === p.line){ sfx('win'); document.getElementById('pgPicked').innerHTML = `✅ ${picked} · 太棒了！`; }
          else { sfx('bad'); document.getElementById('pgPicked').innerHTML = `❌ ${picked}（正确：${p.line}）`; }
        }
      });
      document.getElementById('pgClear').onclick = draw;
      document.getElementById('pgNext').onclick = () => { idx = (idx + 1) % bank.length; draw(); };
    }
    draw();
  }

  // ==================== 6. 听写音频 & 对话播放器 ====================
  function renderDictation(body, appObj, sub){
    const isZh = sub === 'zh';
    const isDlg = sub === 'dialogue';
    const initList = isDlg
      ? PRESET_DIALOGUE.map(d => `${d.who}: ${d.text}`).join('\n')
      : (isZh ? PRESET_PINYIN.map(x => x[0]).join('\n') : PRESET_WORDS_EN.slice(0, 10).map(x => x[0]).join('\n'));
    let playing = false, timer = null, cur = 0, showAns = false;

    body.innerHTML = `
      <div style="display:grid;grid-template-columns:360px 1fr;gap:16px">
        <div style="background:#fff;border-radius:16px;padding:16px;border:1px solid #eee7dd">
          <div style="font-size:13px;font-weight:800;color:#334155;margin-bottom:8px">${isDlg?'对话脚本（每行一句）':'听写词表（每行一个词/句）'}</div>
          <textarea id="dtList" style="width:100%;height:260px;border:1px solid #cbd5e1;border-radius:10px;padding:10px;font-size:14px;line-height:1.7">${esc(initList)}</textarea>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:10px;font-size:12.5px">
            <label>每词朗读：<select id="dtRepeat" style="width:100%;margin-top:4px;padding:6px;border-radius:8px;border:1px solid #cbd5e1"><option value="1">1 遍</option><option value="2" selected>2 遍</option><option value="3">3 遍</option></select></label>
            <label>间隔秒数：<select id="dtGap" style="width:100%;margin-top:4px;padding:6px;border-radius:8px;border:1px solid #cbd5e1"><option value="3">3 秒</option><option value="5" selected>5 秒</option><option value="8">8 秒</option></select></label>
          </div>
        </div>
        <div style="background:#fff;border-radius:16px;padding:24px;border:1px solid #eee7dd;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center">
          <div style="font-size:48px;margin-bottom:8px">🎧</div>
          <div id="dtStatus" style="font-size:18px;font-weight:900;color:#0f172a;margin-bottom:8px">准备就绪 · 点击开始播放听写音频</div>
          <div id="dtDisplay" style="min-height:70px;font-size:30px;font-weight:900;color:#2563eb;display:flex;align-items:center;justify-content:center;margin:10px 0">• • •</div>
          <div style="display:flex;gap:10px;flex-wrap:wrap;justify-content:center;margin-top:12px">
            <button type="button" id="dtPlayBtn" style="border:none;background:linear-gradient(135deg,#2563eb,#4f46e5);color:#fff;padding:11px 26px;border-radius:999px;font-size:15px;font-weight:800;cursor:pointer">▶ 开始听写播报</button>
            <button type="button" id="dtStopBtn" style="border:1px solid #cbd5e1;background:#fff;color:#334155;padding:11px 18px;border-radius:999px;font-size:14px;font-weight:700;cursor:pointer">⏹ 停止</button>
            <button type="button" id="dtToggleAns" style="border:1px solid #fde68a;background:#fffbeb;color:#b45309;padding:11px 18px;border-radius:999px;font-size:14px;font-weight:700;cursor:pointer">👁 显示/隐藏答案</button>
          </div>
        </div>
      </div>`;

    function stopPlay(){
      playing = false;
      if(timer) clearTimeout(timer);
      try{ window.speechSynthesis.cancel(); }catch(e){}
      const st = document.getElementById('dtStatus');
      if(st) st.textContent = '已停止播报';
    }
    _activeCleanups.push(stopPlay);

    document.getElementById('dtStopBtn').onclick = stopPlay;
    document.getElementById('dtToggleAns').onclick = () => {
      showAns = !showAns;
      const items = document.getElementById('dtList').value.split('\n').map(s=>s.trim()).filter(Boolean);
      document.getElementById('dtDisplay').textContent = showAns ? (items[cur] || '• • •') : '🔒 已隐藏（点击显示校对）';
    };
    document.getElementById('dtPlayBtn').onclick = () => {
      stopPlay();
      const items = document.getElementById('dtList').value.split('\n').map(s=>s.trim()).filter(Boolean);
      if(!items.length) return;
      const rep = parseInt(document.getElementById('dtRepeat').value, 10) || 2;
      const gapMs = (parseInt(document.getElementById('dtGap').value, 10) || 5) * 1000;
      playing = true; cur = 0;

      function step(i, r){
        if(!playing) return;
        if(i >= items.length){
          document.getElementById('dtStatus').textContent = '✅ 全部听写播报完成！点击「显示答案」校对';
          sfx('win'); playing = false; return;
        }
        cur = i;
        const txt = items[i].replace(/^[A-Za-z]+:\s*/, '');
        document.getElementById('dtStatus').textContent = `正在播报第 ${i+1} / ${items.length} 题（第 ${r} / ${rep} 遍）`;
        document.getElementById('dtDisplay').textContent = showAns ? items[i] : `第 ${i+1} 题 · 请认真听写`;
        speak(txt, isZh ? 'zh-CN' : 'en-US', 0.88);
        timer = setTimeout(() => {
          if(r < rep) step(i, r + 1);
          else step(i + 1, 1);
        }, r < rep ? 2200 : gapMs);
      }
      step(0, 1);
    };
  }

  // ==================== 7. 可打印默写纸 & 签到表 ====================
  function renderWorksheet(body, appObj, sub){
    const defaultText = sub === 'en'
      ? PRESET_WORDS_EN.slice(0, 10).map(w => `${w[1]} | ${w[0]}`).join('\n')
      : sub === 'zh'
        ? PRESET_PINYIN.map(p => `${p[1]} | ${p[0]}`).join('\n')
        : sub === 'signin'
          ? '林子涵\n陈语桐\n王浩然\n周诗涵\n张明宇\n李欣怡\n赵子轩\n孙雨彤\n吴佳宁\n郑浩宇'
          : '床前（　　　）光，疑是（　　　）霜。\n举头望（　　　），低头思（　　　）。';

    body.innerHTML = `
      <div style="display:grid;grid-template-columns:320px 1fr;gap:16px">
        <div style="background:#fff;border-radius:16px;padding:16px;border:1px solid #eee7dd">
          <div style="font-size:13px;font-weight:800;margin-bottom:6px">标题设置</div>
          <input id="wsTitle" value="${esc(appObj.name)}" style="width:100%;padding:8px 10px;border:1px solid #cbd5e1;border-radius:9px;font-size:13px;margin-bottom:10px">
          <div style="font-size:13px;font-weight:800;margin-bottom:6px">内容编辑（实时生成 A4 打印稿）</div>
          <textarea id="wsInput" style="width:100%;height:260px;border:1px solid #cbd5e1;border-radius:9px;padding:9px;font-size:13px;line-height:1.6">${esc(defaultText)}</textarea>
          <button type="button" id="wsPrintBtn" style="margin-top:12px;width:100%;border:none;background:#2563eb;color:#fff;padding:10px;border-radius:10px;font-size:14px;font-weight:800;cursor:pointer">🖨 一键打印 A4 纸</button>
        </div>
        <div id="wsPreview" style="background:#fff;border-radius:14px;padding:28px 34px;border:1px solid #d6cbb8;box-shadow:0 6px 20px rgba(0,0,0,.05)"></div>
      </div>`;

    function drawSheet(){
      const title = document.getElementById('wsTitle').value || appObj.name;
      const lines = document.getElementById('wsInput').value.split('\n').map(s=>s.trim()).filter(Boolean);
      let inner = '';
      if(sub === 'en'){
        inner = `<div style="display:grid;grid-template-columns:1fr 1fr;gap:16px 28px;margin-top:20px">${lines.map((l,i) => {
          const hint = l.split(/[|｜]/)[0].trim();
          return `<div><div style="font-size:14px;font-weight:700;margin-bottom:6px">${i+1}. ${esc(hint)}</div>
            <div style="height:36px;border-top:1px solid #94a3b8;border-bottom:1px solid #94a3b8;position:relative">
              <div style="position:absolute;left:0;right:0;top:11px;border-top:1px dashed #cbd5e1"></div>
              <div style="position:absolute;left:0;right:0;top:23px;border-top:1px dashed #ef4444"></div>
            </div></div>`;
        }).join('')}</div>`;
      }else if(sub === 'zh'){
        inner = `<div style="display:grid;grid-template-columns:1fr 1fr;gap:16px 24px;margin-top:20px">${lines.map((l,i) => {
          const py = l.split(/[|｜]/)[0].trim();
          return `<div style="display:flex;align-items:center;gap:10px">
            <span style="min-width:110px;font-size:14px;font-weight:700">${i+1}. ${esc(py)}</span>
            <div style="display:flex;gap:4px">${[0,1,2].map(()=>'<div style="width:40px;height:40px;border:1.5px solid #ef4444;background:linear-gradient(to right,transparent 49%,#fca5a5 50%,transparent 51%),linear-gradient(to bottom,transparent 49%,#fca5a5 50%,transparent 51%)"></div>').join('')}</div>
          </div>`;
        }).join('')}</div>`;
      }else if(sub === 'signin'){
        inner = `<table style="width:100%;border-collapse:collapse;margin-top:18px;font-size:13.5px">
          <tr><th style="border:1px solid #94a3b8;padding:8px;background:#fef3c7">序号</th><th style="border:1px solid #94a3b8;padding:8px;background:#fef3c7">幼儿姓名</th><th style="border:1px solid #94a3b8;padding:8px;background:#fef3c7">周一</th><th style="border:1px solid #94a3b8;padding:8px;background:#fef3c7">周二</th><th style="border:1px solid #94a3b8;padding:8px;background:#fef3c7">周三</th><th style="border:1px solid #94a3b8;padding:8px;background:#fef3c7">周四</th><th style="border:1px solid #94a3b8;padding:8px;background:#fef3c7">周五</th></tr>
          ${lines.map((n,i)=>`<tr><td style="border:1px solid #cbd5e1;padding:9px;text-align:center">${i+1}</td><td style="border:1px solid #cbd5e1;padding:9px;font-weight:700">${esc(n)}</td><td style="border:1px solid #cbd5e1"></td><td style="border:1px solid #cbd5e1"></td><td style="border:1px solid #cbd5e1"></td><td style="border:1px solid #cbd5e1"></td><td style="border:1px solid #cbd5e1"></td></tr>`).join('')}
        </table>`;
      }else{
        inner = `<div style="margin-top:22px;font-size:18px;line-height:2.4">${lines.map(l=>`<div>${esc(l)}</div>`).join('')}</div>`;
      }
      document.getElementById('wsPreview').innerHTML = `
        <h2 style="text-align:center;font-size:22px;font-weight:900;margin:0 0 10px">${esc(title)}</h2>
        <div style="text-align:center;font-size:13px;color:#475569;padding-bottom:12px;border-bottom:2px solid #1e293b">班级：__________　　姓名：__________　　日期：____月____日　　评价：⭐⭐⭐⭐⭐</div>
        ${inner}`;
    }
    drawSheet();
    document.getElementById('wsTitle').oninput = drawSheet;
    document.getElementById('wsInput').oninput = drawSheet;
    document.getElementById('wsPrintBtn').onclick = () => {
      const w = window.open('', '_blank', 'width=860,height=740');
      w.document.write(`<html><head><meta charset="utf-8"><title>${esc(appObj.name)}</title></head><body style="font-family:'Microsoft YaHei',SimSun,sans-serif;padding:24px">${document.getElementById('wsPreview').innerHTML}</body></html>`);
      w.document.close(); w.focus(); w.print();
    };
  }

  // ==================== 8. 女巫的毒药 ====================
  function renderWitchGame(body){
    const items = ['🍎 apple','🍌 banana','🍇 grape','🍓 berry','🍉 melon','🍑 peach','🍒 cherry','🥝 kiwi','🍕 pizza','🍔 burger','🍰 cake','🍩 donut','🍦 icecream','🍪 cookie','🍿 popcorn','🍭 candy'];
    let poisonIdx = -1, safeCount = 0, over = false;
    function start(){
      poisonIdx = Math.floor(Math.random() * items.length);
      safeCount = 0; over = false;
      body.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;background:#fff;padding:12px 16px;border-radius:14px;border:1px solid #eee7dd;margin-bottom:14px">
          <div id="wtMsg" style="font-size:15px;font-weight:800;color:#6d28d9">🧙‍♀️ 16 个食物中藏了 1 瓶「女巫的毒药」！轮流读出单词并点击翻开</div>
          <button type="button" id="wtReset" style="border:none;background:#7c3aed;color:#fff;padding:7px 16px;border-radius:10px;font-weight:700;cursor:pointer">🔄 重置毒药</button>
        </div>
        <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:12px">
          ${items.map((it, i) => `<button type="button" class="wt-card" data-i="${i}" style="height:92px;border-radius:16px;border:2px solid #e9d5ff;background:#faf5ff;font-size:18px;font-weight:800;color:#3b0764;cursor:pointer;transition:all .16s">${it}</button>`).join('')}
        </div>`;
      document.getElementById('wtReset').onclick = start;
      body.querySelectorAll('.wt-card').forEach(b => b.onclick = () => {
        if(over || b.disabled) return;
        const i = parseInt(b.dataset.i, 10);
        speak(items[i].replace(/^[^\s]+\s/, ''), 'en-US');
        b.disabled = true;
        if(i === poisonIdx){
          over = true; sfx('bad');
          b.style.background = 'linear-gradient(135deg,#7c3aed,#db2777)';
          b.style.color = '#fff';
          b.innerHTML = '🧪 毒药中招！';
          document.getElementById('wtMsg').innerHTML = '💥 哎呀！踩中「女巫的毒药」啦！请这位同学朗读 3 遍单词或表演一个小节目～';
        }else{
          safeCount++; sfx('ok');
          b.style.background = '#dcfce7'; b.style.borderColor = '#4ade80'; b.style.color = '#166534';
          b.innerHTML = '✅ 安全！';
          document.getElementById('wtMsg').textContent = `✨ 安全过关（已安全翻开 ${safeCount} 个），下一位同学请出招！`;
        }
      });
    }
    start();
  }

  // ==================== 9. 单词五子棋 ====================
  function renderGomoku(body){
    const size = 9;
    const words = PRESET_WORDS_EN.map(w => w[0]);
    let turn = 'R', board = Array(size*size).fill(''), winner = '';
    function checkWin(r, c, p){
      const dirs = [[1,0],[0,1],[1,1],[1,-1]];
      for(const [dr,dc] of dirs){
        let cnt = 1;
        for(const s of [1,-1]){
          let nr = r+dr*s, nc = c+dc*s;
          while(nr>=0 && nr<size && nc>=0 && nc<size && board[nr*size+nc]===p){ cnt++; nr+=dr*s; nc+=dc*s; }
        }
        if(cnt >= 5) return true;
      }
      return false;
    }
    function draw(){
      body.innerHTML = `
        <div style="display:flex;justify-content:space-between;align-items:center;background:#fff;padding:10px 16px;border-radius:14px;border:1px solid #eee7dd;margin-bottom:12px">
          <div style="font-size:15px;font-weight:900;color:${turn==='R'?'#dc2626':'#2563eb'}">${winner ? `🏆 ${winner==='R'?'红方':'蓝方'}五子连珠获胜！` : `当前落子：${turn==='R'?'🔴 红方':'🔵 蓝方'}（先大声读出格子里的单词再落子）`}</div>
          <button type="button" id="gmReset" style="border:none;background:#2563eb;color:#fff;padding:6px 14px;border-radius:9px;font-weight:700;cursor:pointer">重新开局</button>
        </div>
        <div style="display:grid;grid-template-columns:repeat(${size},1fr);gap:4px;max-width:660px;margin:0 auto;background:#f5e6c8;padding:10px;border-radius:16px">
          ${board.map((v, i) => {
            const w = words[i % words.length];
            const piece = v==='R' ? '🔴' : (v==='B' ? '🔵' : `<span style="font-size:11px;color:#78350f">${w}</span>`);
            return `<button type="button" class="gm-cell" data-i="${i}" style="height:54px;border-radius:8px;border:1px solid #d6b88d;background:#fffaf0;font-weight:800;cursor:pointer;display:grid;place-items:center">${piece}</button>`;
          }).join('')}
        </div>`;
      document.getElementById('gmReset').onclick = () => { turn='R'; board=Array(size*size).fill(''); winner=''; draw(); };
      body.querySelectorAll('.gm-cell').forEach(b => b.onclick = () => {
        const i = parseInt(b.dataset.i, 10);
        if(winner || board[i]) return;
        speak(words[i % words.length], 'en-US');
        board[i] = turn;
        const r = Math.floor(i/size), c = i%size;
        if(checkWin(r, c, turn)){ winner = turn; sfx('win'); }
        else { sfx('ok'); turn = turn==='R'?'B':'R'; }
        draw();
      });
    }
    draw();
  }

  // ==================== 10. 单词华容道 ====================
  function renderSlider(body){
    const goal = ['A','B','C','D','E','F','G','H',''];
    let tiles = shuffle(goal), moves = 0;
    function draw(){
      const solved = tiles.every((v,i) => v === goal[i]);
      body.innerHTML = `
        <div style="max-width:420px;margin:10px auto;text-align:center">
          <div style="font-size:15px;font-weight:800;margin-bottom:12px">已移动 <b>${moves}</b> 步 · 按 A→H 顺序还原拼图 ${solved?'🎉 恭喜通关！':''}</div>
          <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px;background:#e2e8f0;padding:12px;border-radius:18px">
            ${tiles.map((t,i) => `<button type="button" class="sl-t" data-i="${i}" style="height:98px;border-radius:14px;border:none;background:${t?'#fff':'transparent'};font-size:34px;font-weight:900;color:#2563eb;cursor:${t?'pointer':'default'};box-shadow:${t?'0 4px 12px rgba(0,0,0,.08)':'none'}">${t}</button>`).join('')}
          </div>
          <button type="button" id="slShuffle" style="margin-top:14px;border:none;background:#2563eb;color:#fff;padding:9px 22px;border-radius:10px;font-weight:700;cursor:pointer">🔀 重新打乱</button>
        </div>`;
      document.getElementById('slShuffle').onclick = () => { tiles = shuffle(goal); moves = 0; draw(); };
      body.querySelectorAll('.sl-t').forEach(b => b.onclick = () => {
        const i = parseInt(b.dataset.i, 10), emp = tiles.indexOf('');
        const r1 = Math.floor(i/3), c1 = i%3, r2 = Math.floor(emp/3), c2 = emp%3;
        if(Math.abs(r1-r2) + Math.abs(c1-c2) === 1){
          [tiles[i], tiles[emp]] = [tiles[emp], tiles[i]];
          moves++; sfx('tick'); draw();
        }
      });
    }
    draw();
  }

  // ==================== 11. 抽奖大转盘 / 天气转盘 / 随机点名 ====================
  function renderWheel(body, appObj, sub){
    const defItems = sub === 'weather'
      ? ['☀️ Sunny 晴天','🌧 Rainy 下雨','⛅ Cloudy 多云','❄️ Snowy 下雪','🌬 Windy 刮风','⛈ Stormy 雷雨']
      : ['⭐ 加 2 积分','🎁 神秘小贴纸','👑 免作业一次','🎵 领唱一首歌','📚 优先选书权','👏 全班掌声鼓励'];
    let items = defItems.slice(), angle = 0, spinning = false;
    const palette = ['#fb923c','#60a5fa','#34d399','#f472b6','#a78bfa','#fbbf24','#38bdf8','#f87171'];

    body.innerHTML = `
      <div style="display:grid;grid-template-columns:1fr 300px;gap:18px;align-items:center">
        <div style="text-align:center;position:relative">
          <div style="font-size:28px;margin-bottom:-12px;position:relative;z-index:2">🔻</div>
          <canvas id="whCanvas" width="380" height="380" style="max-width:100%"></canvas>
          <div id="whRes" style="margin-top:8px;font-size:20px;font-weight:900;color:#2563eb;min-height:30px"></div>
          <button type="button" id="whSpin" style="margin-top:8px;border:none;background:linear-gradient(135deg,#f59e0b,#ef4444);color:#fff;padding:12px 34px;border-radius:999px;font-size:16px;font-weight:900;cursor:pointer;box-shadow:0 8px 20px rgba(239,68,68,.28)">🎯 开始转动</button>
        </div>
        <div style="background:#fff;border-radius:16px;padding:16px;border:1px solid #eee7dd">
          <div style="font-size:13px;font-weight:800;margin-bottom:8px">自定义转盘选项（每行一项）</div>
          <textarea id="whEdit" style="width:100%;height:240px;border:1px solid #cbd5e1;border-radius:10px;padding:9px;font-size:13.5px;line-height:1.7">${items.join('\n')}</textarea>
        </div>
      </div>`;

    const cv = document.getElementById('whCanvas'), ctx = cv.getContext('2d');
    function drawWheel(){
      const n = items.length || 1, cx = 190, cy = 190, r = 174;
      ctx.clearRect(0, 0, 380, 380);
      const step = (Math.PI * 2) / n;
      for(let i=0;i<n;i++){
        const a0 = angle + i*step - Math.PI/2, a1 = a0 + step;
        ctx.beginPath(); ctx.moveTo(cx, cy); ctx.arc(cx, cy, r, a0, a1); ctx.closePath();
        ctx.fillStyle = palette[i % palette.length]; ctx.fill();
        ctx.strokeStyle = '#fff'; ctx.lineWidth = 3; ctx.stroke();
        ctx.save(); ctx.translate(cx, cy); ctx.rotate(a0 + step/2);
        ctx.fillStyle = '#fff'; ctx.font = 'bold 15px Microsoft YaHei'; ctx.textAlign = 'right';
        ctx.fillText(items[i].slice(0, 12), r - 18, 6);
        ctx.restore();
      }
      ctx.beginPath(); ctx.arc(cx, cy, 24, 0, Math.PI*2); ctx.fillStyle = '#fff'; ctx.fill();
    }
    drawWheel();
    document.getElementById('whEdit').oninput = () => {
      items = document.getElementById('whEdit').value.split('\n').map(s=>s.trim()).filter(Boolean);
      if(!items.length) items = ['选项1'];
      drawWheel();
    };
    document.getElementById('whSpin').onclick = () => {
      if(spinning) return;
      spinning = true;
      const targetDelta = Math.PI * 8 + Math.random() * Math.PI * 2;
      const startAngle = angle, dur = 3200, t0 = performance.now();
      function frame(now){
        const p = Math.min(1, (now - t0) / dur);
        const ease = 1 - Math.pow(1 - p, 3);
        angle = startAngle + targetDelta * ease;
        drawWheel();
        if(p < 1){ requestAnimationFrame(frame); }
        else {
          spinning = false;
          const n = items.length;
          const norm = (((-angle) % (Math.PI*2)) + Math.PI*2) % (Math.PI*2);
          const idx = Math.floor(norm / ((Math.PI*2)/n)) % n;
          document.getElementById('whRes').textContent = '🎉 抽中：' + items[idx];
          sfx('win');
        }
      }
      requestAnimationFrame(frame);
    };
  }

  // ==================== 12. 教学时钟生成器 ====================
  function renderClock(body){
    let hh = 9, mm = 30, hideDigital = false;
    function draw(){
      const hAng = ((hh % 12) + mm/60) * 30, mAng = mm * 6;
      const dStr = `${String(hh).padStart(2,'0')}:${String(mm).padStart(2,'0')}`;
      body.innerHTML = `
        <div style="max-width:560px;margin:0 auto;text-align:center;background:#fff;padding:24px;border-radius:20px;border:1px solid #eee7dd">
          <svg width="260" height="260" viewBox="0 0 260 260">
            <circle cx="130" cy="130" r="118" fill="#fffdf9" stroke="#2563eb" stroke-width="8"/>
            ${Array.from({length:12},(_,i)=>{
              const a = (i+1)*30*Math.PI/180;
              const x = 130 + Math.sin(a)*92, y = 130 - Math.cos(a)*92 + 6;
              return `<text x="${x}" y="${y}" text-anchor="middle" font-size="18" font-weight="800" fill="#1e293b">${i+1}</text>`;
            }).join('')}
            <line x1="130" y1="130" x2="130" y2="66" stroke="#0f172a" stroke-width="7" stroke-linecap="round" transform="rotate(${hAng} 130 130)"/>
            <line x1="130" y1="130" x2="130" y2="42" stroke="#ef4444" stroke-width="4.5" stroke-linecap="round" transform="rotate(${mAng} 130 130)"/>
            <circle cx="130" cy="130" r="7" fill="#2563eb"/>
          </svg>
          <div style="font-size:34px;font-weight:900;color:#2563eb;margin:8px 0">${hideDigital ? '?? : ??' : dStr}</div>
          <div style="display:flex;gap:12px;justify-content:center;align-items:center;margin:12px 0;flex-wrap:wrap">
            <label style="font-weight:700">时：<input id="ckH" type="range" min="1" max="12" value="${hh}"></label>
            <label style="font-weight:700">分：<input id="ckM" type="range" min="0" max="59" value="${mm}"></label>
          </div>
          <div style="display:flex;gap:10px;justify-content:center;flex-wrap:wrap">
            <button type="button" id="ckRand" style="border:none;background:#f59e0b;color:#fff;padding:8px 18px;border-radius:10px;font-weight:700;cursor:pointer">🎲 随机出题</button>
            <button type="button" id="ckMask" style="border:1px solid #cbd5e1;background:#fff;padding:8px 18px;border-radius:10px;font-weight:700;cursor:pointer">${hideDigital?'👁 显示时间':'🙈 遮挡考考学生'}</button>
          </div>
        </div>`;
      document.getElementById('ckH').oninput = e => { hh = parseInt(e.target.value,10); draw(); };
      document.getElementById('ckM').oninput = e => { mm = parseInt(e.target.value,10); draw(); };
      document.getElementById('ckRand').onclick = () => { hh = 1 + Math.floor(Math.random()*12); mm = Math.floor(Math.random()*12)*5; draw(); };
      document.getElementById('ckMask').onclick = () => { hideDigital = !hideDigital; draw(); };
    }
    draw();
  }

  // ==================== 13. 倒计时 / 秒表 ====================
  function renderTimer(body, appObj, sub){
    const isSw = sub === 'stopwatch';
    let ms = isSw ? 0 : 300000, running = false, iv = null;
    function fmt(t){
      const s = Math.max(0, Math.floor(t/1000));
      const m = Math.floor(s/60), r = s%60, d = Math.floor((t%1000)/100);
      return `${String(m).padStart(2,'0')}:${String(r).padStart(2,'0')}${isSw?'.'+d:''}`;
    }
    body.innerHTML = `
      <div style="max-width:560px;margin:20px auto;text-align:center;background:#fff;padding:34px;border-radius:24px;border:1px solid #eee7dd">
        <div id="tmVal" style="font-size:78px;font-weight:900;color:#0f172a;font-variant-numeric:tabular-nums">${fmt(ms)}</div>
        ${!isSw ? `<div style="display:flex;gap:8px;justify-content:center;margin:12px 0">
          ${[1,3,5,10,15].map(m=>`<button type="button" class="tm-pre" data-m="${m}" style="border:1px solid #dbeafe;background:#eff6ff;color:#2563eb;padding:6px 14px;border-radius:999px;font-weight:700;cursor:pointer">${m} 分钟</button>`).join('')}
        </div>`:''}
        <div style="display:flex;gap:12px;justify-content:center;margin-top:18px">
          <button type="button" id="tmStart" style="border:none;background:#10b981;color:#fff;padding:12px 28px;border-radius:999px;font-size:16px;font-weight:800;cursor:pointer">▶ 开始</button>
          <button type="button" id="tmPause" style="border:1px solid #cbd5e1;background:#fff;padding:12px 22px;border-radius:999px;font-size:15px;font-weight:700;cursor:pointer">⏸ 暂停</button>
          <button type="button" id="tmReset" style="border:1px solid #fecaca;background:#fef2f2;color:#ef4444;padding:12px 22px;border-radius:999px;font-size:15px;font-weight:700;cursor:pointer">🔄 重置</button>
        </div>
      </div>`;
    function stop(){ running = false; if(iv) clearInterval(iv); iv = null; }
    _activeCleanups.push(stop);
    body.querySelectorAll('.tm-pre').forEach(b => b.onclick = () => { stop(); ms = parseInt(b.dataset.m,10)*60000; document.getElementById('tmVal').textContent = fmt(ms); });
    document.getElementById('tmPause').onclick = stop;
    document.getElementById('tmReset').onclick = () => { stop(); ms = isSw ? 0 : 300000; document.getElementById('tmVal').textContent = fmt(ms); };
    document.getElementById('tmStart').onclick = () => {
      if(running) return;
      running = true;
      iv = setInterval(() => {
        ms += isSw ? 100 : -100;
        if(!isSw && ms <= 0){ ms = 0; stop(); sfx('win'); }
        const el = document.getElementById('tmVal');
        if(el) el.textContent = fmt(ms);
      }, 100);
    };
  }

  // ==================== 14. 教室分贝管家 ====================
  function renderDbMeter(body){
    let stream = null, raf = null;
    body.innerHTML = `
      <div style="max-width:560px;margin:16px auto;text-align:center;background:#fff;padding:30px;border-radius:24px;border:1px solid #eee7dd">
        <div id="dbFace" style="font-size:64px">😊</div>
        <div id="dbNum" style="font-size:52px;font-weight:900;color:#10b981;margin:6px 0">0 dB</div>
        <div id="dbState" style="font-size:15px;font-weight:700;color:#475569;margin-bottom:16px">点击下方按钮开启麦克风实时监测教室音量</div>
        <div style="height:18px;background:#f1f5f9;border-radius:999px;overflow:hidden;margin-bottom:18px"><div id="dbBar" style="height:100%;width:5%;background:#10b981;transition:width .1s"></div></div>
        <button type="button" id="dbStart" style="border:none;background:#2563eb;color:#fff;padding:11px 28px;border-radius:999px;font-size:15px;font-weight:800;cursor:pointer">🎙 开启教室分贝监测</button>
      </div>`;
    function stopMic(){
      if(raf) cancelAnimationFrame(raf);
      if(stream) stream.getTracks().forEach(t => t.stop());
    }
    _activeCleanups.push(stopMic);
    document.getElementById('dbStart').onclick = async () => {
      try{
        stream = await navigator.mediaDevices.getUserMedia({audio:true});
        const ctx = new (window.AudioContext || window.webkitAudioContext)();
        const src = ctx.createMediaStreamSource(stream);
        const an = ctx.createAnalyser(); an.fftSize = 256; src.connect(an);
        const buf = new Uint8Array(an.frequencyBinCount);
        function loop(){
          an.getByteTimeDomainData(buf);
          let sum = 0; for(let i=0;i<buf.length;i++){ const v=(buf[i]-128)/128; sum += v*v; }
          const db = Math.min(100, Math.round(Math.sqrt(sum/buf.length)*220));
          const elN = document.getElementById('dbNum'); if(!elN) return;
          elN.textContent = db + ' dB';
          document.getElementById('dbBar').style.width = Math.max(4, db) + '%';
          if(db < 45){ elN.style.color='#10b981'; document.getElementById('dbBar').style.background='#10b981'; document.getElementById('dbFace').textContent='😊'; document.getElementById('dbState').textContent='安静专注，非常棒！'; }
          else if(db < 70){ elN.style.color='#f59e0b'; document.getElementById('dbBar').style.background='#f59e0b'; document.getElementById('dbFace').textContent='😮'; document.getElementById('dbState').textContent='声音有点大啦，请轻声讨论～'; }
          else { elN.style.color='#ef4444'; document.getElementById('dbBar').style.background='#ef4444'; document.getElementById('dbFace').textContent='🙉'; document.getElementById('dbState').textContent='太吵啦！请立刻保持安静！'; }
          raf = requestAnimationFrame(loop);
        }
        loop();
      }catch(e){
        document.getElementById('dbState').textContent = '⚠ 无法访问麦克风，请在浏览器地址栏允许麦克风权限';
      }
    };
  }

  window.OT_INTERACTIVE = {
    resolve: resolveInteractiveMode,
    open: openInteractiveStudio,
  };
})();
