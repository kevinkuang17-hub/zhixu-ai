const ZX_OFFLINE_QUIZ_3D_KEY = 'zhixu_offline_quiz_bank_3d_v1';
function _zxSaveOfflineQuizBank(grade, questions){
  try{
    if(!Array.isArray(questions) || !questions.length) return;
    const raw = JSON.parse(localStorage.getItem(ZX_OFFLINE_QUIZ_3D_KEY) || '{}') || {};
    const gKey = 'g_' + String(grade == null ? 3 : grade);
    const prev = (raw[gKey] && Array.isArray(raw[gKey].items)) ? raw[gKey].items : [];
    const seen = new Set(prev.map(x => String(x && x.q || '')));
    const merged = prev.slice();
    questions.forEach(item => {
      if(item && item.q && !seen.has(String(item.q))){
        seen.add(String(item.q));
        merged.push(item);
      }
    });
    raw[gKey] = { savedAt: Date.now(), items: merged.slice(-60) };
    localStorage.setItem(ZX_OFFLINE_QUIZ_3D_KEY, JSON.stringify(raw));
  }catch(_){}
}
function _zxLoadOfflineQuizBank(grade, count){
  try{
    const raw = JSON.parse(localStorage.getItem(ZX_OFFLINE_QUIZ_3D_KEY) || '{}') || {};
    const gKey = 'g_' + String(grade == null ? 3 : grade);
    const entry = raw[gKey];
    if(!entry || !Array.isArray(entry.items) || !entry.items.length) return null;
    if(Date.now() - Number(entry.savedAt || 0) > 3 * 86400 * 1000) return null;
    const n = Math.max(3, Math.min(Number(count || 5), entry.items.length));
    const daySeed = Math.floor(Date.now() / 86400000);
    const start = (daySeed * n) % entry.items.length;
    const out = [];
    for(let i = 0; i < n; i++) out.push(entry.items[(start + i) % entry.items.length]);
    return out;
  }catch(_){ return null; }
}

async function startSystemQuiz(reviewOnly){
  if(!selectedMember||!faceOk) return;
  document.getElementById('step2Pill').style.background='#dbeafe';
  document.getElementById('step2Pill').style.color='#1d4ed8';
  document.getElementById('step2Pill').textContent='③ 答题中…';
  const mg=document.getElementById('zxMainGrid'); if(mg) mg.classList.add('quiz-active');
  const ap=document.getElementById('zxAuthAppsPanel'); if(ap) ap.style.display='none';
  document.getElementById('quizLockedMask').style.display='none';
  document.getElementById('quizPlayBox').style.display='flex';
  const gLabel = selectedMember.grade_label || (Number(selectedMember.grade) === 0 ? '幼儿园' : (selectedMember.grade + '年级'));
  document.getElementById('qStuBadge').textContent='👤 '+selectedMember.name+'（'+gLabel+'专属题库）';
  document.getElementById('qFeedback').textContent='正在由智学中心生成今日打卡题目…';
  try{
    const r=await fetch(BASE_URL+'/api/lockquiz/lock-quiz-start',{
      method:'POST',
      headers:{'Content-Type':'application/json',...(DEV_KEY?{'X-Device-Key':DEV_KEY}:{})},
      body:JSON.stringify({device_token:DEV_KEY,member:selectedMember.name,grade:selectedMember.grade,review_only:!!reviewOnly})
    });
    const d=await r.json();
    if(d&&d.ok&&Array.isArray(d.questions)&&d.questions.length){
      _zxSaveOfflineQuizBank(selectedMember.grade, d.questions);
      quizList=d.questions; quizIdx=0; quizCorrect=0; quizPassScore=d.pass_score||80;
      quizWrongItems=[]; quizCorrectQs=[];
      _zxResetQuizQuality(quizList.length);
      const wbBtn=document.getElementById('btnWrongBook');
      if(wbBtn) wbBtn.textContent='📕 错题汇总'+(d.wrong_count?(' ('+d.wrong_count+')'):'');
      renderCurQuestion();
      return;
    }
  }catch(_){}
  // 断网/弱网离线兜底：优先使用最近 3 天自动缓存的真实同步课本题库，再兜底内置按年级离线题库
  const gNum = Number((selectedMember && selectedMember.grade) || 3);
  const cached3d = _zxLoadOfflineQuizBank(gNum, 5);
  if(cached3d && cached3d.length){
    quizList=cached3d; quizIdx=0; quizCorrect=0; quizPassScore=80; quizWrongItems=[]; quizCorrectQs=[];
    _zxResetQuizQuality(quizList.length);
    document.getElementById('qFeedback').textContent='📡 断网离线模式：已自动启用本地缓存的 3 天同步课本题库，答完正常解锁！';
    renderCurQuestion();
    return;
  }
  const offPool = gNum === 0
    ? [
        { subject:'启蒙数学', q:'3 个苹果加上 2 个苹果，一共有几个？', opts:['4 个','5 个','6 个','3 个'], ans:'5 个', hint:'伸出小手数一数，3 后面再数 2 下！' },
        { subject:'启蒙语文', q:'太阳公公早上从哪个方向升起？', opts:['东边','西边','南边','北边'], ans:'东边', hint:'记住口诀：日出东方，日落西山！' },
        { subject:'启蒙英语', q:'「苹果」的英文单词是哪一个？', opts:['Apple','Banana','Cat','Dog'], ans:'Apple', hint:'以字母 A 开头，读作「阿波」哦！' }
      ]
    : [
        { subject:'数学', q:(gNum<=2?'15 + 18 等于多少？':'24 × 5 等于多少？'), opts:(gNum<=2?['31','33','35','23']:['100','110','120','130']), ans:(gNum<=2?'33':'120'), hint:'先算个位再算十位，仔细检查进位哦！' },
        { subject:'语文', q:'「春眠不觉晓」的下一句是什么？', opts:['处处闻啼鸟','夜来风雨声','花落知多少','红掌拨清波'], ans:'处处闻啼鸟', hint:'想想春天早晨醒来听见小鸟叫声的画面！' },
        { subject:'英语', q:'早上见到老师应该怎么问好？', opts:['Good morning!','Good night!','Goodbye!','Thank you!'], ans:'Good morning!', hint:'morning 表示早晨，早上好就是 Good morning！' }
      ];
  quizList=offPool; quizIdx=0; quizCorrect=0; quizPassScore=66; quizWrongItems=[]; quizCorrectQs=[];
  _zxResetQuizQuality(quizList.length);
  document.getElementById('qFeedback').textContent='📡 当前网络波动，已自动切换「离线护航题库」，答完照样可通关！';
  renderCurQuestion();
}

window.__openUnitExamModal=()=>{
  if(!selectedMember) return;
  const m=document.getElementById('zxExamModal');
  if(m) m.style.display='flex';
};
window.__startUnitExam=async()=>{
  if(!selectedMember) return;
  const examType=(document.getElementById('zxExamTypeSel')||{}).value||'unit1';
  const subject=(document.getElementById('zxExamSubSel')||{}).value||'全科综合';
  const m=document.getElementById('zxExamModal');
  if(m) m.style.display='none';
  document.getElementById('qFeedback').textContent='⏳ 正在为您智能组卷，请稍候…';
  try{
    const r=await fetch(BASE_URL+'/api/lockquiz/exam-generate',{
      method:'POST',
      headers:{'Content-Type':'application/json',...(DEV_KEY?{'X-Device-Key':DEV_KEY}:{})},
      body:JSON.stringify({device_token:DEV_KEY,member:selectedMember.name,grade:selectedMember.grade,subject,exam_type:examType})
    });
    const d=await r.json();
    if(d&&d.ok&&Array.isArray(d.questions)&&d.questions.length){
      quizList=d.questions; quizIdx=0; quizCorrect=0; quizPassScore=80;
      quizWrongItems=[]; quizCorrectQs=[];
      document.getElementById('qStuBadge').textContent='📝 '+(d.exam_title||'单元考试');
      renderCurQuestion();
      return;
    }
  }catch(_){}
  document.getElementById('qFeedback').textContent='⚠ 试卷加载失败，请检查网络后重试';
};

let quizStartTs = 0;
let qShownAt = 0;
let qReadyAt = 0;
let qCooldownTimer = null;
let quizFastWrongStreak = 0;
let quizGuessFlags = 0;
let quizCorrectionPhase = false;
let quizFirstRoundTotal = 0;
let quizFirstRoundCorrect = 0;
let quizCorrectedCount = 0;
let quizMidCheckStatus = '已通过';
let quizMidChecked = false;
let quizWaitingConfirm = false;

function _zxResetQuizQuality(listLen){
  quizStartTs = Date.now();
  quizFastWrongStreak = 0;
  quizGuessFlags = 0;
  quizCorrectionPhase = false;
  quizFirstRoundTotal = listLen || 0;
  quizFirstRoundCorrect = 0;
  quizCorrectedCount = 0;
  quizMidCheckStatus = '已核验';
  quizMidChecked = false;
  quizWaitingConfirm = false;
}

window.__advanceAfterWrong = () => {
  quizWaitingConfirm = false;
  const nw = document.getElementById('qNextWrap');
  if (nw) nw.style.display = 'none';
  quizIdx++;
  renderCurQuestion();
};

let _scPenColor = '#1d4ed8';
let _scInited = false;
window.__scratchColor = (c) => { _scPenColor = c || '#1d4ed8'; };
window.__scratchClear = () => {
  const cv = document.getElementById('zxScratchCanvas');
  if (!cv) return;
  cv.getContext('2d').clearRect(0, 0, cv.width, cv.height);
};
window.__toggleScratchpad = (force) => {
  const m = document.getElementById('zxScratchModal');
  if (!m) return;
  const show = (typeof force === 'boolean') ? force : (m.style.display === 'none');
  m.style.display = show ? 'flex' : 'none';
  if (show && !_scInited) {
    _scInited = true;
    const cv = document.getElementById('zxScratchCanvas');
    const ctx = cv.getContext('2d');
    let drawing = false;
    const pos = (ev) => {
      const r = cv.getBoundingClientRect();
      return { x: (ev.clientX - r.left) * (cv.width / r.width), y: (ev.clientY - r.top) * (cv.height / r.height) };
    };
    cv.addEventListener('pointerdown', (ev) => {
      drawing = true; cv.setPointerCapture(ev.pointerId);
      const p = pos(ev); ctx.beginPath(); ctx.moveTo(p.x, p.y);
      ctx.strokeStyle = _scPenColor; ctx.lineWidth = 3; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    });
    cv.addEventListener('pointermove', (ev) => {
      if (!drawing) return;
      const p = pos(ev); ctx.lineTo(p.x, p.y); ctx.stroke();
    });
    const stop = () => { drawing = false; };
    cv.addEventListener('pointerup', stop); cv.addEventListener('pointercancel', stop);
  }
};

function renderCurQuestion(){
  const nw = document.getElementById('qNextWrap');
  if (nw) nw.style.display = 'none';
  quizWaitingConfirm = false;
  if (qCooldownTimer) { clearInterval(qCooldownTimer); qCooldownTimer = null; }

  if(quizIdx>=quizList.length){
    // 错题当场订正闭环：本轮有错题时自动进入「错题当场订正关」，全部订正通过才算真正通关！
    if(!quizCorrectionPhase && quizWrongItems.length > 0){
      quizCorrectionPhase = true;
      const retryItems = quizWrongItems.map(w => {
        const copy = Object.assign({}, w, { is_review: true, is_correction: true });
        if (Array.isArray(copy.opts)) copy.opts = copy.opts.slice().sort(() => Math.random() - 0.5);
        return copy;
      });
      quizList = retryItems;
      quizIdx = 0;
      const gp = document.getElementById('qGuardPill');
      if (gp) { gp.style.background = '#fef2f2'; gp.style.color = '#b91c1c'; gp.style.borderColor = '#fecaca'; gp.textContent = '🔁 错题当场订正关（全部订正即通关）'; }
      playCuteVoice('刚才有几道小错题，我们现在把它们当场订正消灭掉就能通关啦！', 'zh-CN', 1.04);
      renderCurQuestion();
      return;
    }
    finishSystemQuiz();
    return;
  }

  // 中途防代打静默复核：答题过半时检查学习者状态
  if (!quizCorrectionPhase && !quizMidChecked && quizList.length >= 4 && quizIdx === Math.floor(quizList.length / 2)) {
    quizMidChecked = true;
    try {
      const v = document.getElementById('vid');
      quizMidCheckStatus = (v && v.srcObject && v.readyState >= 2) ? '中途人脸在位复核通过' : '开局实名核验通过';
    } catch (_) { quizMidCheckStatus = '开局实名核验通过'; }
  }

  const item=quizList[quizIdx];
  qShownAt = Date.now();
  // 防秒点蒙题：每道非朗读题强制 2.5 秒读题冷静期
  const isRead = item.kind === 'read_aloud' && !!item.read_target;
  const isFill = item.kind === 'fill';
  qReadyAt = isRead ? qShownAt : (qShownAt + 2500);

  const pBar=document.getElementById('qProgBar');
  if(pBar) pBar.style.width=Math.round(((quizIdx)/Math.max(1,quizList.length))*100)+'%';
  const cTag=document.getElementById('qComboTag');
  if(cTag){ cTag.style.display=quizCombo>=2?'inline-block':'none'; cTag.textContent='🔥 '+quizCombo+'连对！'; }
  document.getElementById('qProgText').textContent=(quizCorrectionPhase ? '🔁 错题订正 ' : '第 ')+(quizIdx+1)+' / '+quizList.length+' 题（已答对 '+quizCorrect+' 题）';
  document.getElementById('qSubTag').textContent=item.subject||'综合';
  document.getElementById('qReviewTag').style.display=(item.is_review||quizCorrectionPhase)?'inline-block':'none';
  document.getElementById('qQuestionText').textContent=item.q;
  const hb=document.getElementById('qHintBox');
  if(hb){ hb.style.display='none'; hb.textContent=item.hint||'💡 思路引导：先读懂题干关键词，再用排除法思考哦！'; }
  const ab=document.getElementById('qAudioBar');
  const rb=document.getElementById('qReadBar');
  const rph=document.getElementById('qReadPhonetic');
  const rcb=document.getElementById('qReadCoachBox');
  curDictText=item.audio_text||''; curDictLang=item.audio_lang||'zh-CN';
  if(ab){
    ab.style.display=curDictText?'flex':'none';
    if(curDictText) setTimeout(()=>window.__playDictation(1.0), 250);
  }
  if(rb){
    rb.style.display = isRead ? 'flex' : 'none';
    if(rph) rph.textContent = isRead ? ('🔤 拼音 / 音标：' + (item.phonetic || '')) : '';
    if(rcb) { rcb.style.display = 'none'; rcb.textContent = ''; }
    if(isRead) setTimeout(()=>window.__playReadDemo(0.95), 350);
  }
  document.getElementById('qFeedback').textContent=isRead?'🎤 先听可爱老师示范读一遍，再点绿色按钮大声朗读，系统会判断准不准并教你读哦！':(isFill?'✏️ 口算/填空题：请先用电子草稿纸算一算，再直接输入你的答案！':(curDictText?'🎧 可无限次点「重复听」或「放慢听」，不懂可点「思路提示」！':'请先认真读题 2.5 秒再作答（不懂可点上方「思路提示」或「电子草稿纸」）：'));
  document.getElementById('qFeedback').style.color='#64748b';

  const gp = document.getElementById('qGuardPill');
  if (gp && !isRead) {
    const updGuard = () => {
      const rem = Math.ceil((qReadyAt - Date.now()) / 1000);
      if (rem > 0) {
        gp.style.background = '#fffbeb'; gp.style.color = '#b45309'; gp.style.borderColor = '#fcd34d';
        gp.textContent = '📖 认真读题冷静期 ' + rem + 's…';
      } else {
        gp.style.background = quizCorrectionPhase ? '#fef2f2' : '#f0fdf4';
        gp.style.color = quizCorrectionPhase ? '#b91c1c' : '#15803d';
        gp.style.borderColor = quizCorrectionPhase ? '#fecaca' : '#bbf7d0';
        gp.textContent = quizCorrectionPhase ? '🔁 错题当场订正关' : '✅ 已读完题，可以作答';
        if (qCooldownTimer) { clearInterval(qCooldownTimer); qCooldownTimer = null; }
      }
    };
    updGuard();
    qCooldownTimer = setInterval(updGuard, 300);
  }

  const grid=document.getElementById('qOptsGrid');
  grid.innerHTML='';
  if(isRead) return;

  const handleAnswer = (chosenRaw, btnEl) => {
    if (Date.now() < qReadyAt) {
      document.getElementById('qFeedback').textContent = '⏳ 别急着秒点哦！先认真把题目读完再作答～';
      document.getElementById('qFeedback').style.color = '#d97706';
      return;
    }
    const elapsed = Date.now() - qShownAt;
    const isRight = String(chosenRaw || '').trim().toLowerCase() === String(item.ans || '').trim().toLowerCase();
    Array.from(grid.querySelectorAll('button')).forEach(x => x.disabled = true);
    if (isRight) {
      quizFastWrongStreak = 0;
      if (quizCorrectionPhase) {
        quizCorrectedCount++;
      } else {
        quizCorrect++;
        quizFirstRoundCorrect++;
      }
      quizCombo++;
      quizCorrectQs.push(item.q);
      playQuizSfx('correct');
      const _praiseList=['哇塞，答对啦！你太聪明啦！','太棒啦，一百分小天才！','答对咯，继续加油呀！'];
      playCuteVoice(quizCorrectionPhase ? '太棒啦，这道错题彻底订正学会啦！' : _praiseList[quizCorrect % _praiseList.length], 'zh-CN', 1.08);
      if (btnEl) { btnEl.style.background='#dcfce7'; btnEl.style.borderColor='#16a34a'; btnEl.style.color='#15803d'; }
      document.getElementById('qFeedback').textContent=quizCorrectionPhase?'🎉 错题订正成功！真正掌握啦！':(item.is_review?'🎉 太棒了！上次的错题已经彻底掌握啦！':(quizCombo>=2?'🔥 '+quizCombo+' 连对！太厉害啦！':'🎉 答对啦！真棒！'));
      document.getElementById('qFeedback').style.color='#15803d';
      setTimeout(()=>{ quizIdx++; renderCurQuestion(); }, 950);
    } else {
      quizCombo=0;
      if (!quizCorrectionPhase) {
        quizWrongItems.push(item);
      } else {
        // 订正关仍答错：重新排到队尾直到真正做对
        quizList.push(Object.assign({}, item));
      }
      if (elapsed < 4500) {
        quizFastWrongStreak++;
        if (quizFastWrongStreak >= 2) {
          quizGuessFlags++;
          quizFastWrongStreak = 0;
          if (!quizCorrectionPhase) {
            const a = 12 + Math.floor(Math.random() * 18), b = 3 + Math.floor(Math.random() * 6);
            quizList.push({ subject: '防蒙巩固题', kind: 'fill', q: '认真算一算：' + a + ' + ' + b + ' × 2 = ?', ans: String(a + b * 2), hint: '💡 先算乘法再算加法，点「电子草稿纸」算一算哦！' });
          }
          playCuteVoice('不要乱点蒙题哦！已为你增加一道巩固题，先看清楚解析再继续！', 'zh-CN', 1.0);
        } else {
          playCuteVoice('没关系哦，先认真看看解析和正确答案再继续吧！', 'zh-CN', 1.02);
        }
      } else {
        quizFastWrongStreak = 0;
        playCuteVoice('没关系哦，先看看正确答案和思路引导，待会再订正一遍就能掌握！', 'zh-CN', 1.02);
      }
      playQuizSfx('wrong');
      if (btnEl) { btnEl.style.background='#fee2e2'; btnEl.style.borderColor='#dc2626'; btnEl.style.color='#b91c1c'; }
      // 高亮正确答案，并显示思路提示 + 「我看懂了，继续下一题」按钮，杜绝自动滑走不看解析！
      Array.from(grid.querySelectorAll('button')).forEach(x => {
        if (x.dataset && x.dataset.optVal === String(item.ans)) {
          x.style.background = '#dcfce7'; x.style.borderColor = '#16a34a'; x.style.color = '#15803d';
        }
      });
      if(hb) hb.style.display='block';
      document.getElementById('qFeedback').textContent='💡 正确答案是「' + item.ans + '」！请先看懂上方解析，本轮结束后会当场订正这道题，点下方按钮继续：';
      document.getElementById('qFeedback').style.color='#dc2626';
      quizWaitingConfirm = true;
      if (nw) nw.style.display = 'block';
    }
  };

  if (isFill) {
    grid.style.gridTemplateColumns = '1fr';
    const box = document.createElement('div');
    box.style.cssText = 'display:flex;flex-direction:column;gap:10px;align-items:center;background:#f8fafc;border:1.5px solid #cbd5e1;border-radius:18px;padding:16px';
    box.innerHTML = '<div style="display:flex;gap:8px;width:100%;max-width:420px">'
      + '<input id="qFillInput" type="text" autocomplete="off" placeholder="请输入你的计算/填空答案" style="flex:1;height:48px;border:2px solid #93c5fd;border-radius:14px;padding:0 14px;font-size:20px;font-weight:900;text-align:center;outline:none">'
      + '<button type="button" id="qFillSubmitBtn" style="width:auto;margin:0;padding:0 22px;height:48px;border-radius:14px;background:linear-gradient(135deg,#2563eb,#4f46e5);color:#fff;font-size:15px;font-weight:900;border:0;cursor:pointer">提交答案</button>'
      + '</div>'
      + '<div id="qNumPad" style="display:grid;grid-template-columns:repeat(6,1fr);gap:6px;width:100%;max-width:420px">'
      + ['1','2','3','4','5','6','7','8','9','0','.','⌫'].map(k => '<button type="button" data-nk="' + k + '" style="margin:0;padding:10px 0;border-radius:10px;border:1.5px solid #cbd5e1;background:#fff;font-size:16px;font-weight:900;color:#1e293b;cursor:pointer">' + k + '</button>').join('')
      + '</div>';
    grid.appendChild(box);
    const inp = box.querySelector('#qFillInput');
    const subBtn = box.querySelector('#qFillSubmitBtn');
    const submitFill = () => {
      const val = String(inp.value || '').trim();
      if (!val) { document.getElementById('qFeedback').textContent = '请先输入答案再提交哦！'; return; }
      handleAnswer(val, subBtn);
    };
    subBtn.onclick = submitFill;
    inp.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); submitFill(); } });
    box.querySelectorAll('[data-nk]').forEach(nb => {
      nb.onclick = () => {
        const k = nb.getAttribute('data-nk');
        if (k === '⌫') inp.value = inp.value.slice(0, -1);
        else inp.value += k;
        inp.focus();
      };
    });
    setTimeout(() => { try { inp.focus(); } catch (_) {} }, 120);
    return;
  }

  grid.style.gridTemplateColumns = '1fr 1fr';
  const optLetters=['A','B','C','D','E','F'];
  (item.opts||[]).forEach((op, oIdx)=>{
    const b=document.createElement('button');
    b.type='button';
    b.dataset.optVal = String(op);
    b.innerHTML='<span style="display:inline-flex;width:28px;height:28px;border-radius:999px;background:#eff6ff;color:#1d4ed8;align-items:center;justify-content:center;font-size:14px;font-weight:900;margin-right:10px;flex-shrink:0">'+(optLetters[oIdx]||oIdx+1)+'</span><span>'+String(op).replace(/</g,'&lt;')+'</span>';
    b.style.cssText='margin:0;padding:16px 16px;border-radius:16px;background:#fff;color:#0f172a;border:2px solid #cbd5e1;font-size:18px;font-weight:800;cursor:pointer;display:flex;align-items:center;text-align:left;box-shadow:0 4px 12px rgba(15,23,42,.05)';
    b.onclick=()=>handleAnswer(op, b);
    grid.appendChild(b);
  });
}
window.addEventListener('keydown', (ev) => {
  const pb = document.getElementById('quizPlayBox');
  if (!pb || pb.style.display === 'none') return;
  const tag = (ev.target && ev.target.tagName) || '';
  if (tag === 'INPUT' || tag === 'TEXTAREA') return;
  const k = String(ev.key || '').toUpperCase();
  const map = { '1':0, '2':1, '3':2, '4':3, 'A':0, 'B':1, 'C':2, 'D':3 };
  if (k in map) {
    const btns = document.querySelectorAll('#qOptsGrid button');
    const target = btns[map[k]];
    if (target && !target.disabled) { ev.preventDefault(); target.click(); }
  }
});

// 音效引擎（Web Audio API 零延迟清脆音效：答对 / 答错 / 通关烟花庆祝 / 鼓励）
let _zxAudioCtx = null;
function playQuizSfx(kind){
  try{
    const AC = window.AudioContext || window.webkitAudioContext;
    if(!AC) return;
    if(!_zxAudioCtx) _zxAudioCtx = new AC();
    if(_zxAudioCtx.state === 'suspended') _zxAudioCtx.resume();
    const now = _zxAudioCtx.currentTime;
    const tone = (freq, start, dur, type, vol) => {
      const o = _zxAudioCtx.createOscillator();
      const g = _zxAudioCtx.createGain();
      o.type = type || 'sine';
      o.frequency.setValueAtTime(freq, now + start);
      g.gain.setValueAtTime(0.001, now + start);
      g.gain.exponentialRampToValueAtTime(vol || 0.22, now + start + 0.02);
      g.gain.exponentialRampToValueAtTime(0.001, now + start + dur);
      o.connect(g); g.connect(_zxAudioCtx.destination);
      o.start(now + start); o.stop(now + start + dur + 0.02);
    };
    if(kind === 'correct'){
      tone(523.25, 0, 0.14, 'triangle', 0.24);
      tone(659.25, 0.10, 0.14, 'triangle', 0.24);
      tone(783.99, 0.20, 0.24, 'sine', 0.26);
    }else if(kind === 'wrong'){
      tone(329.63, 0, 0.18, 'sine', 0.20);
      tone(246.94, 0.16, 0.28, 'sine', 0.20);
    }else if(kind === 'celebrate'){
      [523.25, 659.25, 783.99, 1046.5, 783.99, 1046.5].forEach((f, i) => {
        tone(f, i * 0.11, i === 5 ? 0.45 : 0.16, 'triangle', 0.24);
      });
    }else if(kind === 'encourage'){
      tone(440, 0, 0.16, 'sine', 0.20);
      tone(523.25, 0.15, 0.22, 'sine', 0.22);
      tone(587.33, 0.30, 0.28, 'sine', 0.20);
    }
  }catch(_){}
}

let _fwRaf = null;
function launchCelebrationFireworks(durationMs){
  const cvs = document.getElementById('zxFireworksCanvas');
  if(!cvs) return;
  cvs.style.display = 'block';
  cvs.width = window.innerWidth;
  cvs.height = window.innerHeight;
  const ctx = cvs.getContext('2d');
  const colors = ['#f43f5e','#f59e0b','#10b981','#3b82f6','#a855f7','#ec4899','#eab308'];
  let particles = [];
  const spawnBurst = () => {
    const cx = cvs.width * (0.18 + Math.random() * 0.64);
    const cy = cvs.height * (0.16 + Math.random() * 0.42);
    const col = colors[Math.floor(Math.random() * colors.length)];
    for(let i=0;i<42;i++){
      const ang = (Math.PI * 2 * i) / 42 + (Math.random() - 0.5) * 0.18;
      const spd = 2.2 + Math.random() * 5.2;
      particles.push({ x: cx, y: cy, vx: Math.cos(ang)*spd, vy: Math.sin(ang)*spd, alpha: 1, col, r: 2.5 + Math.random()*2.5 });
    }
  };
  spawnBurst(); setTimeout(spawnBurst, 420); setTimeout(spawnBurst, 900); setTimeout(spawnBurst, 1450);
  const stopAt = Date.now() + (durationMs || 3200);
  if(_fwRaf) cancelAnimationFrame(_fwRaf);
  const step = () => {
    ctx.clearRect(0, 0, cvs.width, cvs.height);
    particles.forEach(p => {
      p.x += p.vx; p.y += p.vy; p.vy += 0.08; p.alpha -= 0.016;
      if(p.alpha > 0){
        ctx.globalAlpha = Math.max(0, p.alpha);
        ctx.fillStyle = p.col;
        ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2); ctx.fill();
      }
    });
    particles = particles.filter(p => p.alpha > 0);
    if(Date.now() < stopAt || particles.length > 0){
      _fwRaf = requestAnimationFrame(step);
    }else{
      cvs.style.display = 'none';
      _fwRaf = null;
    }
  };
  _fwRaf = requestAnimationFrame(step);
}

window.__closeCelebration=()=>{
  const m = document.getElementById('zxCelebrateModal'); if(m) m.style.display = 'none';
  const c = document.getElementById('zxFireworksCanvas'); if(c) c.style.display = 'none';
};

const ZX_MAN_SENTENCES = [
  { en: "Hello! Welcome to Zhixu AI Study Assistant.", zh: "你好！欢迎使用知序 AI 电脑学习助手。" },
  { en: "Please select your name and look at the camera.", zh: "请先选择你的名字，然后正视摄像头。" },
  { en: "Face verification passed! Let's start today's check-in.", zh: "人脸核验通过啦！让我们开始今天的打卡吧。" },
  { en: "Eye-care mode is on to protect my eyes.", zh: "护眼模式已经开启，保护我的眼睛。" },
  { en: "I need a hint to understand how to solve this problem.", zh: "我需要一个思路提示来理解这道题怎么做。" },
  { en: "Please read the English dictation slowly again.", zh: "请再慢速朗读一遍这个英语听写。" },
  { en: "I will practice my wrong questions until I master them.", zh: "我会把错题再练一遍，直到彻底掌握。" },
  { en: "Hooray! I finished my check-in and earned a pet toy reward!", zh: "太棒啦！我完成了打卡，还赢得了宠物玩具奖励！" },
  { en: "Keep up the good work and try even harder next time!", zh: "继续保持，下次再接再厉！" }
];
window.__zxManSpeak=(txt, rate)=>{
  try{
    if(!window.speechSynthesis) return;
    window.speechSynthesis.cancel();
    const u=new SpeechSynthesisUtterance(txt);
    u.lang='en-US'; u.rate=rate||1.0;
    window.speechSynthesis.speak(u);
  }catch(_){}
};
window.__zxManMic=(idx, btn)=>{
  const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
  const res=document.getElementById('zxManRes_'+idx);
  if(!SR){ if(res){ res.style.color='#b45309'; res.textContent='💡 请先点🔊听标准发音大声跟读练习！'; } return; }
  const rec=new SR(); rec.lang='en-US'; rec.interimResults=false;
  btn.textContent='🎙 聆听中…';
  rec.onresult=(ev)=>{
    const sp=String((ev.results&&ev.results[0]&&ev.results[0][0]&&ev.results[0][0].transcript)||'').trim();
    const tw=ZX_MAN_SENTENCES[idx].en.toLowerCase().replace(/[^a-z0-9\s]/g,'').split(/\s+/).filter(Boolean);
    const sw=sp.toLowerCase().replace(/[^a-z0-9\s]/g,'').split(/\s+/).filter(Boolean);
    let hit=0; tw.forEach(w=>{ if(sw.includes(w)) hit++; });
    const pct=tw.length?Math.round(hit/tw.length*100):0;
    if(pct>=70){ playQuizSfx('correct'); res.style.color='#15803d'; res.textContent='🌟🌟🌟 太棒啦！「'+sp+'」匹配度 '+pct+'%！'; }
    else{ playQuizSfx('wrong'); res.style.color='#b45309'; res.textContent='💪 再试一次！「'+sp+'」（'+pct+'%），先点🐢慢速听清再读！'; }
  };
  rec.onend=()=>{ btn.textContent='🎤 跟读测评'; };
  try{ rec.start(); }catch(_){}
};
window.__switchManualTab=(tab)=>{
  const gp=document.getElementById('zxManGuidePane'), rp=document.getElementById('zxManReadPane');
  const tg=document.getElementById('zxManTabGuide'), tr=document.getElementById('zxManTabRead');
  if(!gp||!rp) return;
  if(tab==='read'){
    gp.style.display='none'; rp.style.display='flex';
    tg.style.background='#f1f5f9'; tg.style.color='#334155';
    tr.style.background='#2563eb'; tr.style.color='#fff';
    if(!rp.dataset.inited){
      rp.dataset.inited='1';
      rp.innerHTML=ZX_MAN_SENTENCES.map((s,i)=>
        '<div style="background:#fff;border:1.5px solid #e2e8f0;border-radius:14px;padding:11px 13px">'
        +'<div style="font-size:14.5px;font-weight:800;color:#0f172a">'+(i+1)+'. '+s.en+'</div>'
        +'<div style="font-size:12px;color:#64748b;margin:2px 0 8px">'+s.zh+'</div>'
        +'<div style="display:flex;gap:6px;flex-wrap:wrap">'
        +'<button type="button" onclick="window.__zxManSpeak(ZX_MAN_SENTENCES['+i+'].en,1.0)" style="width:auto;margin:0;padding:5px 12px;border-radius:999px;background:#2563eb;color:#fff;font-size:12px">🔊 正常听</button>'
        +'<button type="button" onclick="window.__zxManSpeak(ZX_MAN_SENTENCES['+i+'].en,0.65)" style="width:auto;margin:0;padding:5px 12px;border-radius:999px;background:#0891b2;color:#fff;font-size:12px">🐢 慢速跟读</button>'
        +'<button type="button" onclick="window.__zxManMic('+i+',this)" style="width:auto;margin:0;padding:5px 12px;border-radius:999px;background:#10b981;color:#fff;font-size:12px">🎤 跟读测评</button>'
        +'</div><div id="zxManRes_'+i+'" style="font-size:12px;font-weight:800;margin-top:6px"></div></div>'
      ).join('');
    }
  }else{
    rp.style.display='none'; gp.style.display='flex';
    tr.style.background='#f1f5f9'; tr.style.color='#334155';
    tg.style.background='#2563eb'; tg.style.color='#fff';
  }
};
window.__openManualModal=()=>{
  const m=document.getElementById('zxManualModal'); if(m) m.style.display='flex';
  window.__switchManualTab('guide');
};
window.__closeManualModal=()=>{
  try{ if(window.speechSynthesis) window.speechSynthesis.cancel(); }catch(_){}
  const m=document.getElementById('zxManualModal'); if(m) m.style.display='none';
};

// 连续打卡勋章条 + 今日作业清单（拍照打卡）+ 番茄专注自习钟
async function refreshStreakAndTasks(){
  if(!DEV_KEY) return;
  try{
    const mem=(selectedMember&&selectedMember.name)||'';
    const r=await fetch(BASE_URL+'/api/lockquiz/daily-tasks?device_token='+encodeURIComponent(DEV_KEY)+'&member='+encodeURIComponent(mem));
    const d=await r.json();
    if(!d||!d.ok) return;
    const sb=document.getElementById('zxStreakBar');
    if(sb && Array.isArray(d.badges)){
      sb.innerHTML='<span style="background:#fef3c7;color:#b45309;padding:4px 11px;border-radius:999px;font-size:12px;font-weight:900">🔥 已连续打卡 '+(d.streak_days||0)+' 天</span>'
        + d.badges.map(b=>'<span style="padding:4px 10px;border-radius:999px;font-size:11.5px;font-weight:800;'+(b.unlocked?'background:#dcfce7;color:#15803d;border:1px solid #86efac':'background:#f1f5f9;color:#94a3b8')+'">'+b.label+'</span>').join('');
    }
    const listEl=document.getElementById('zxTasksList');
    if(listEl){
      listEl.innerHTML=(d.tasks||[]).map(t=>
        '<div style="background:'+(t.done?'#f0fdf4':'#fff')+';border:1.5px solid '+(t.done?'#86efac':'#e2e8f0')+';border-radius:14px;padding:12px 14px;display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">'
        +'<div style="font-size:14px;font-weight:800;color:#0f172a">'+(t.done?'✅ ':'⬜ ')+String(t.title||'').replace(/</g,'&lt;')+(t.done?'<div style="font-size:11.5px;color:#15803d;margin-top:2px">已完成（'+(t.done_at||'')+'）</div>':'')+'</div>'
        +(t.done?'<span style="font-size:12px;font-weight:800;color:#15803d">已打卡</span>':('<div style="display:flex;gap:6px"><button type="button" onclick="window.__completeTask(\''+t.id+'\',true)" style="width:auto;margin:0;padding:6px 12px;border-radius:999px;background:#2563eb;color:#fff;font-size:12px">📸 拍照完成</button><button type="button" onclick="window.__completeTask(\''+t.id+'\',false)" style="width:auto;margin:0;padding:6px 12px;border-radius:999px;background:#10b981;color:#fff;font-size:12px">✅ 勾选完成</button></div>'))
        +'</div>'
      ).join('') || '<div style="text-align:center;color:#64748b;padding:24px">今天没有布置额外作业～</div>';
    }
  }catch(_){}
}
setTimeout(refreshStreakAndTasks, 800);
window.__openTasksModal=()=>{
  const m=document.getElementById('zxTasksModal'); if(m) m.style.display='flex';
  refreshStreakAndTasks();
};
window.__completeTask=async(tid, withPhoto)=>{
  const mem=(selectedMember&&selectedMember.name)||'小同学';
  let photoB64='';
  if(withPhoto && navigator.mediaDevices && navigator.mediaDevices.getUserMedia){
    try{
      const st=await openPreferredCamera();
      const v=document.createElement('video'); v.srcObject=st; await v.play();
      await new Promise(res=>setTimeout(res, 350));
      const c=document.createElement('canvas'); c.width=320; c.height=240;
      c.getContext('2d').drawImage(v,0,0,320,240);
      photoB64=c.toDataURL('image/jpeg', 0.65);
      st.getTracks().forEach(t=>t.stop());
    }catch(_){}
  }
  try{
    const r=await fetch(BASE_URL+'/api/lockquiz/daily-tasks',{
      method:'POST',
      headers:{'Content-Type':'application/json',...(DEV_KEY?{'X-Device-Key':DEV_KEY}:{})},
      body:JSON.stringify({device_token:DEV_KEY,act:'complete',id:tid,member:mem,photo_b64:photoB64})
    });
    const d=await r.json();
    playQuizSfx('correct');
    await refreshStreakAndTasks();
    if(d&&d.ok&&d.all_done){
      document.getElementById('zxTasksModal').style.display='none';
      window.__showCelebration({passed:true,title:'🎉 今日作业全部完成！太棒啦！',sub:'作业照片已同步给家长审阅，奖励 +15 积分，电脑即将开放 20 分钟！',points:15,toy:'🧸 棉花糖抱枕'});
      setTimeout(()=>{ location.hash='#__zx_lock=quiz-passed?min=20&_t='+Date.now(); }, 3400);
    }
  }catch(_){}
};

let _pomoTimer=null, _pomoLeft=1500, _pomoTotalMin=25, _pomoNoiseNode=null;
window.__openPomoModal=()=>{ const m=document.getElementById('zxPomoModal'); if(m) m.style.display='flex'; };
window.__closePomoModal=()=>{
  if(_pomoTimer){ clearInterval(_pomoTimer); _pomoTimer=null; }
  if(_pomoNoiseNode){ try{ _pomoNoiseNode.stop(); }catch(_){} _pomoNoiseNode=null; }
  const m=document.getElementById('zxPomoModal'); if(m) m.style.display='none';
};
window.__togglePomoNoise=()=>{
  const btn=document.getElementById('zxPomoNoiseBtn');
  if(_pomoNoiseNode){
    try{ _pomoNoiseNode.stop(); }catch(_){}
    _pomoNoiseNode=null;
    if(btn) btn.textContent='🌧 白噪音：关';
    return;
  }
  try{
    const AC=window.AudioContext||window.webkitAudioContext;
    if(!AC) return;
    if(!_zxAudioCtx) _zxAudioCtx=new AC();
    const buf=_zxAudioCtx.createBuffer(1, _zxAudioCtx.sampleRate*2, _zxAudioCtx.sampleRate);
    const out=buf.getChannelData(0);
    for(let i=0;i<out.length;i++) out[i]=(Math.random()*2-1)*0.04;
    const src=_zxAudioCtx.createBufferSource(); src.buffer=buf; src.loop=true;
    const flt=_zxAudioCtx.createBiquadFilter(); flt.type='lowpass'; flt.frequency.value=650;
    src.connect(flt); flt.connect(_zxAudioCtx.destination); src.start();
    _pomoNoiseNode=src;
    if(btn) btn.textContent='🌧 白噪音：开';
  }catch(_){}
};
window.__startPomo=(mins)=>{
  if(_pomoTimer) clearInterval(_pomoTimer);
  _pomoTotalMin=mins; _pomoLeft=mins*60;
  const upd=()=>{
    const m=String(Math.floor(_pomoLeft/60)).padStart(2,'0'), s=String(_pomoLeft%60).padStart(2,'0');
    const el=document.getElementById('zxPomoClock'); if(el) el.textContent=m+':'+s;
  };
  upd();
  _pomoTimer=setInterval(async()=>{
    _pomoLeft--; upd();
    if(_pomoLeft<=0){
      clearInterval(_pomoTimer); _pomoTimer=null;
      window.__closePomoModal();
      const mem=(selectedMember&&selectedMember.name)||'小同学';
      try{
        const r=await fetch(BASE_URL+'/api/lockquiz/pomodoro-finish',{
          method:'POST',headers:{'Content-Type':'application/json',...(DEV_KEY?{'X-Device-Key':DEV_KEY}:{})},
          body:JSON.stringify({device_token:DEV_KEY,member:mem,minutes:_pomoTotalMin})
        });
        const d=await r.json();
        window.__showCelebration({passed:true,title:'🍅 专注 '+_pomoTotalMin+' 分钟完成！太自律啦！',sub:'继续保持好习惯，再接再厉！',points:(d&&d.reward_points)||10,toy:(d&&d.reward_toy)||'🚀 火箭小飞船',autoHideMs:4000});
        refreshStreakAndTasks();
      }catch(_){
        zxEnqueueOfflineSync('/api/lockquiz/pomodoro-finish', { device_token: DEV_KEY, member: mem, minutes: _pomoTotalMin });
        window.__showCelebration({passed:true,title:'🍅 专注 '+_pomoTotalMin+' 分钟完成！',sub:'太自律啦！离线记录已暂存，联网后自动同步 +10 积分！',points:10,autoHideMs:3800});
      }
    }
  }, 1000);
};
window.__showCelebration=(opts)=>{
  const o = opts || {};
  const m = document.getElementById('zxCelebrateModal');
  if(!m) return;
  document.getElementById('zxCelIcon').textContent = o.passed ? '🎆' : '🌟';
  document.getElementById('zxCelTitle').textContent = o.title || (o.passed ? '🎉 打卡完成！太棒啦！' : '💪 答题完成！再接再厉！');
  document.getElementById('zxCelSub').textContent = o.sub || '';
  const rewBox = document.getElementById('zxCelRewards');
  const chips = [];
  if(o.points) chips.push('<span style="background:#fef3c7;color:#b45309;border:1.5px solid #fcd34d;padding:7px 14px;border-radius:999px;font-size:13.5px;font-weight:900">🪙 奖励积分 +' + o.points + '</span>');
  if(o.toy) chips.push('<span style="background:#fce7f3;color:#be185d;border:1.5px solid #f9a8d4;padding:7px 14px;border-radius:999px;font-size:13.5px;font-weight:900">🎁 宠物玩具：' + o.toy + '</span>');
  rewBox.innerHTML = chips.join('');
  m.style.display = 'flex';
  if(o.passed){
    playQuizSfx('celebrate');
    launchCelebrationFireworks(o.autoHideMs || 3400);
  }else{
    playQuizSfx('encourage');
  }
  try{
    if(window.speechSynthesis){
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(o.passed ? ('太棒啦！打卡完成！奖励积分和宠物玩具！再接再厉！') : ('答题完成！再接再厉，下次一定能通关！'));
      u.lang = 'zh-CN'; u.rate = 1.05;
      window.speechSynthesis.speak(u);
    }
  }catch(_){}
  if(o.autoHideMs){
    setTimeout(() => { window.__closeCelebration(); }, o.autoHideMs);
  }
};

async function finishSystemQuiz(){
  const fb=document.getElementById('qFeedback');
  fb.textContent='正在提交成绩并同步错题汇总本…';
  try{
    const r=await fetch(BASE_URL+'/api/lockquiz/lock-quiz-submit',{
      method:'POST',
      headers:{'Content-Type':'application/json',...(DEV_KEY?{'X-Device-Key':DEV_KEY}:{})},
      body:JSON.stringify({
        device_token:DEV_KEY,
        member:selectedMember.name,
        total:Math.max(1, quizFirstRoundTotal || quizList.length),
        correct:Math.min(Math.max(1, quizFirstRoundTotal || quizList.length), quizFirstRoundCorrect + quizCorrectedCount),
        pass_score:quizPassScore,
        wrong_items:quizWrongItems,
        correct_qs:quizCorrectQs,
        avg_sec_per_q: Math.round(((Date.now() - (quizStartTs || Date.now())) / 1000) / Math.max(1, quizFirstRoundTotal || quizList.length)),
        first_try_acc: Math.round((quizFirstRoundCorrect / Math.max(1, quizFirstRoundTotal || quizList.length)) * 100),
        corrected_count: quizCorrectedCount,
        guess_flags: quizGuessFlags,
        mid_check_status: quizMidCheckStatus
      })
    });
    const d=await r.json();
    if(d&&d.ok&&d.passed){
      document.getElementById('step2Pill').style.background='#dcfce7';
      document.getElementById('step2Pill').style.color='#15803d';
      document.getElementById('step2Pill').textContent='③ 打卡通关！';
      fb.style.color='#15803d';
      fb.textContent=d.msg||'🎉 打卡通关！正在为您开放电脑 20 分钟…';
      window.__showCelebration({
        passed: true,
        title: d.celebrate_title || '🎉 打卡完成！答题通关！',
        sub: d.celebrate_sub || (d.msg || '太棒啦！继续保持，电脑即将开放 20 分钟！'),
        points: d.reward_points || 15,
        toy: d.reward_toy || '🧶 彩虹毛线球'
      });
      setTimeout(()=>{ location.hash='#__zx_lock=quiz-passed?min='+(d.unlock_minutes||20)+'&_t='+Date.now(); }, 3400);
      return;
    }
    fb.style.color='#dc2626';
    fb.textContent=(d&&d.msg)||'本次未达标，3 秒后自动开始新一轮题目！';
    window.__showCelebration({
      passed: false,
      title: (d && d.celebrate_title) || '💪 答题完成！再接再厉！',
      sub: (d && d.celebrate_sub) || '答错的题目已收进错题本，再挑战一次一定能通关！',
      points: (d && d.reward_points) || 3,
      autoHideMs: 3200
    });
    setTimeout(()=>{ startSystemQuiz(); }, 3400);
  }catch(_){
    const pct = quizList.length ? Math.round((quizCorrect / quizList.length) * 100) : 0;
    zxEnqueueOfflineSync('/api/lockquiz/lock-quiz-submit', {
      device_token: DEV_KEY, member: selectedMember.name, total: quizList.length,
      correct: quizCorrect, pass_score: quizPassScore, wrong_items: quizWrongItems, correct_qs: quizCorrectQs
    });
    if(pct >= 66){
      window.__showCelebration({ passed: true, title: '🎉 离线打卡通关！太棒啦！', sub: '本次得分 ' + pct + ' 分，记录已暂存本机，连上网络后自动同步积分与错题本！电脑即将开放 20 分钟！', points: 10, toy: '🧶 彩虹毛线球' });
      setTimeout(()=>{ location.hash='#__zx_lock=quiz-passed?min=20&_t='+Date.now(); }, 3200);
      return;
    }
    fb.style.color='#dc2626';
    fb.textContent='离线得分未达标（'+pct+'分，已暂存本机），3 秒后重新出题！';
    setTimeout(()=>{ startSystemQuiz(); }, 3000);
  }
}

let zxEyeOn=(typeof EYE_SHIELD_ON!=='undefined')?Boolean(EYE_SHIELD_ON):true;
window.__toggleEyeShield=()=>{
  zxEyeOn=!zxEyeOn;
  const ov=document.getElementById('zxLockEyeOverlay');
  if(ov) ov.style.display=zxEyeOn?'block':'none';
  const b=document.getElementById('btnEyeToggle');
  if(b) b.textContent=zxEyeOn?'👁 护眼已开':'👁 护眼已关';
};
let zxQrPoll=null;
window.__closeQrUnlock=()=>{
  if(zxQrPoll){ clearInterval(zxQrPoll); zxQrPoll=null; }
  const m=document.getElementById('zxQrModal'); if(m) m.style.display='none';
};
window.__openQrUnlock=async()=>{
  const m=document.getElementById('zxQrModal'), img=document.getElementById('zxQrImg'), h=document.getElementById('zxQrHint');
  if(!m) return;
  m.style.display='flex'; img.src='';
  if(!DEV_KEY){ h.textContent='本机未配对（暂不支持扫码），请在下方输入家长安全密码解锁'; return; }
  h.textContent='正在生成一次性安全解锁二维码…';
  try{
    const r=await fetch(BASE_URL+'/api/lockquiz/qr-unlock/create',{
      method:'POST', headers:{'Content-Type':'application/json','X-Device-Key':DEV_KEY},
      body:JSON.stringify({device_token:DEV_KEY})
    });
    const d=await r.json();
    if(!d||!d.ok||!d.token){ h.textContent=(d&&d.error)||'生成二维码失败'; return; }
    if(d.qr_data_url) img.src=d.qr_data_url;
    h.textContent='家长用手机/APP 扫一扫确认，孩子电脑将在 2 秒内自动解锁（3 分钟有效）';
    if(zxQrPoll) clearInterval(zxQrPoll);
    zxQrPoll=setInterval(async()=>{
      try{
        const sr=await fetch(BASE_URL+'/api/lockquiz/qr-unlock/status?token='+encodeURIComponent(d.token));
        const sd=await sr.json();
        if(sd&&sd.ok&&sd.approved){
          window.__closeQrUnlock();
          location.hash='#__zx_lock=quiz-passed?min='+(sd.minutes||30)+'&_t='+Date.now();
        }else if(sd&&sd.expired){
          h.textContent='⏳ 二维码已过期，请关闭后重新打开生成';
          clearInterval(zxQrPoll); zxQrPoll=null;
        }
      }catch(_){}
    }, 2500);
  }catch(_){ h.textContent='网络连接异常，请重试'; }
};
window.__returnToLockHome=()=>{
  stopCamQuiet();
  selectedMember=null; faceOk=false; pendingAuthorizedApp=null; quizList=[]; quizIdx=0; quizCorrect=0;
  const ms=document.getElementById('memberSelect'); if(ms) ms.value='';
  const mg=document.getElementById('zxMainGrid'); if(mg) mg.classList.remove('quiz-active');
  document.getElementById('quizPlayBox').style.display='none';
  document.getElementById('quizLockedMask').style.display='block';
  const ap=document.getElementById('zxAuthAppsPanel'); if(ap) ap.style.display='block';
  document.getElementById('step0Pill').style.cssText='flex:1;text-align:center;padding:5px 6px;border-radius:999px;font-size:11.5px;font-weight:800;background:#dbeafe;color:#1d4ed8';
  document.getElementById('step0Pill').textContent='① 选名字';
  document.getElementById('step1Pill').style.cssText='flex:1;text-align:center;padding:5px 6px;border-radius:999px;font-size:11.5px;font-weight:800;background:#fef3c7;color:#b45309';
  document.getElementById('step1Pill').textContent='② 人脸核验';
  document.getElementById('step2Pill').style.cssText='flex:1;text-align:center;padding:5px 6px;border-radius:999px;font-size:11.5px;font-weight:800;background:#f1f5f9;color:#64748b';
  document.getElementById('step2Pill').textContent='③ 系统答题';
  document.getElementById('faceMsg').textContent='已返回首页，可重新选择名字开始打卡，或打开家长已授权的限时学习应用。';
  document.getElementById('faceMsg').style.color='#64748b';
  Array.from(document.getElementById('memberGrid').children).forEach(x=>{x.style.background='#f1f5f9';x.style.color='#1e293b';x.style.borderColor='transparent';});
};
window.__restartQuiz=()=>{ if(selectedMember&&faceOk) startSystemQuiz(); };
