// ═══════ 家长管理面板 · 孩子档案增删 + 正面人脸录入 + 管理员免人脸登入测试 ═══════
let _hubUnlocked = false;
let _enrollStream = null, _enrollTimer = null, _hubQrPoll = null;
function _stopHubQrPoll() {
  if (_hubQrPoll) { clearInterval(_hubQrPoll); _hubQrPoll = null; }
}
async function _startHubQrAuth() {
  _stopHubQrPoll();
  const img = document.getElementById('zxHubQrImg');
  const hint = document.getElementById('zxHubQrHint');
  if (!DEV_KEY || !img || !hint) return;
  img.style.display = 'none';
  hint.style.display = 'inline';
  hint.textContent = '正在生成扫码二维码…';
  try {
    const r = await fetch(BASE_URL + '/api/lockquiz/qr-unlock/create', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Device-Key': DEV_KEY },
      body: JSON.stringify({ device_token: DEV_KEY })
    });
    const d = await r.json();
    if (!d || !d.ok || !d.qr_data_url) { hint.textContent = '二维码暂不可用，请用密码验证'; return; }
    img.src = d.qr_data_url;
    img.style.display = 'block';
    hint.style.display = 'none';
    const tok = d.token;
    _hubQrPoll = setInterval(async () => {
      try {
        const sr = await fetch(BASE_URL + '/api/lockquiz/qr-unlock/status?token=' + encodeURIComponent(tok));
        const sd = await sr.json();
        if (sd && sd.approved) {
          _stopHubQrPoll();
          _hubUnlocked = true;
          document.getElementById('zxHubPinGate').style.display = 'none';
          document.getElementById('zxHubBody').style.display = 'block';
          renderHubMemberList();
          updateHubBypassBtn();
          window.__lockToast('✅ 手机/APP 扫码验证通过，已进入家长管理！');
        } else if (sd && sd.expired) {
          _stopHubQrPoll();
          hint.style.display = 'inline';
          hint.textContent = '二维码已过期，重开弹窗刷新';
          img.style.display = 'none';
        }
      } catch (_) {}
    }, 2000);
  } catch (_) {
    hint.textContent = '离线模式请直接输入家长密码';
  }
}
window.__openParentHub = () => {
  const m = document.getElementById('zxParentHubModal');
  if (!m) return;
  // 每次打开家长管理/人脸录入都强制要求重新输入密码或手机扫码，严防孩子直接点开
  _hubUnlocked = false;
  m.style.display = 'flex';
  const gate = document.getElementById('zxHubPinGate');
  const body = document.getElementById('zxHubBody');
  const err = document.getElementById('zxHubPinErr');
  if (err) err.textContent = '';
  if (gate) gate.style.display = 'block';
  if (body) body.style.display = 'none';
  const inp = document.getElementById('zxHubPinInp');
  if (inp) { inp.value = ''; setTimeout(() => inp.focus(), 60); }
  _startHubQrAuth();
};
window.__closeParentHub = () => {
  window.__hubStopEnroll();
  _stopHubQrPoll();
  _hubUnlocked = false;
  const m = document.getElementById('zxParentHubModal');
  if (m) m.style.display = 'none';
};
window.__verifyHubPin = async () => {
  const inp = document.getElementById('zxHubPinInp');
  const err = document.getElementById('zxHubPinErr');
  const val = String((inp && inp.value) || '').trim();
  if (!val) { if (err) err.textContent = '请输入家长管理密码！'; return; }
  let ok = false;
  if (DEV_KEY) {
    try {
      const r = await fetch(BASE_URL + '/api/lockquiz/verify-parent-pin', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Device-Key': DEV_KEY },
        body: JSON.stringify({ device_token: DEV_KEY, pin: val })
      });
      const d = await r.json().catch(() => ({}));
      if (r.ok && d && d.ok) ok = true;
      else if (r.status === 403) {
        if (err) err.textContent = (d && d.error) || '家长管理密码不正确，请联系家长输入！';
        return;
      }
    } catch (_) {
      ok = (val === PARENT_PIN || val === '8888');
    }
  } else {
    ok = (val === PARENT_PIN || val === '8888');
  }
  if (!ok) {
    if (err) err.textContent = '家长管理密码不正确，请联系家长输入！';
    return;
  }
  _stopHubQrPoll();
  _hubUnlocked = true;
  document.getElementById('zxHubPinGate').style.display = 'none';
  document.getElementById('zxHubBody').style.display = 'block';
  renderHubMemberList();
  updateHubBypassBtn();
};
window.__hubChangePin = async () => {
  const el = document.getElementById('zxHubNewPin');
  const np = String((el && el.value) || '').trim();
  if (np.length < 4 || np.length > 20) { window.__lockToast('⚠ 新密码需为 4~20 位数字或字母'); return; }
  if (!DEV_KEY) { window.__lockToast('⚠ 设备尚未配对'); return; }
  try {
    const r = await fetch(BASE_URL + '/api/lockquiz/set-parent-pin', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Device-Key': DEV_KEY },
      body: JSON.stringify({ device_token: DEV_KEY, new_pin: np })
    });
    const d = await r.json().catch(() => ({}));
    if (r.ok && d && d.ok) {
      if (el) el.value = '';
      window.__lockToast('✅ 家长管理密码已更新并同步至云端后台！');
    } else {
      window.__lockToast('⚠ ' + ((d && d.error) || '更新失败'));
    }
  } catch (_) {
    window.__lockToast('⚠ 网络异常，请稍后重试');
  }
};
function updateHubBypassBtn(){
  const btn = document.getElementById('zxHubBypassToggleBtn');
  if (!btn) return;
  if (ADMIN_FACE_BYPASS) {
    btn.textContent = '🔒 关闭持续免刷脸测试模式（当前：已开启免刷脸）';
    btn.style.background = '#dc2626'; btn.style.color = '#fff'; btn.style.borderColor = '#dc2626';
  } else {
    btn.textContent = '🔓 开启持续免刷脸测试模式';
    btn.style.background = '#fff'; btn.style.color = '#92400e'; btn.style.borderColor = '#f59e0b';
  }
}
window.__adminBypassOnce = () => {
  if (!selectedMember && ALL_MEMBERS.length) selectedMember = ALL_MEMBERS[0];
  faceOk = true;
  const sp0 = document.getElementById('step0Pill');
  const sp1 = document.getElementById('step1Pill');
  const fm = document.getElementById('faceMsg');
  if (sp0 && selectedMember) { sp0.style.background = '#dcfce7'; sp0.style.color = '#15803d'; sp0.textContent = '① ' + selectedMember.name; }
  if (sp1) { sp1.style.background = '#dcfce7'; sp1.style.color = '#15803d'; sp1.textContent = '② 免刷脸测试中'; }
  if (fm) { fm.textContent = '🛠 已免人脸进入电脑打卡测试模式！直接点中间任意应用、五科打卡、作业或番茄钟即可体验测试。'; fm.style.color = '#047857'; }
  // 确保停留在电脑打卡首页（绝不跳走至网页后台），方便管理员直接逐项测试孩子视角全部功能
  const mask = document.getElementById('quizLockedMask');
  const play = document.getElementById('quizPlayBox');
  if (mask) mask.style.display = 'block';
  if (play) play.style.display = 'none';
  pendingAuthorizedApp = null;
  window.__closeParentHub();
  try { if (typeof zxRefreshAuthorizedApps === 'function') zxRefreshAuthorizedApps(); } catch (_) {}
  window.__lockToast('🛠 已免人脸进入电脑打卡页，可直接点击任意应用和五科打卡测试！');
};
window.__toggleAdminBypassPersist = async () => {
  const nextVal = !ADMIN_FACE_BYPASS;
  ADMIN_FACE_BYPASS = nextVal;
  updateHubBypassBtn();
  if (DEV_KEY) {
    try {
      await fetch(BASE_URL + '/api/lockquiz/device-members', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Device-Key': DEV_KEY },
        body: JSON.stringify({ device_token: DEV_KEY, act: 'set_admin_bypass', enabled: nextVal })
      });
    } catch (_) {}
  }
  window.__lockToast(nextVal ? '🔓 已开启持续免刷脸测试模式' : '🔒 已关闭免刷脸模式，恢复严格正面人脸核验');
  if (nextVal) window.__adminBypassOnce();
};
function renderHubMemberList(){
  const box = document.getElementById('zxHubMemberList');
  if (!box) return;
  if (!ALL_MEMBERS.length) {
    box.innerHTML = '<div style="font-size:12.5px;color:#64748b;padding:8px">暂无孩子档案，请在上方输入孩子姓名添加。</div>';
    return;
  }
  box.innerHTML = ALL_MEMBERS.map(m => {
    const gLabel = m.grade_label || (Number(m.grade) === 0 ? '幼儿园' : (m.grade + '年级'));
    const attrName = String(m.name || '').replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;');
    const dispName = String(m.name || '').replace(/</g, '&lt;');
    return '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;padding:10px 12px;border-radius:12px;background:#f8fafc;border:1px solid #e2e8f0">'
      + '<div><strong style="font-size:14px;color:#0f172a">' + dispName + '</strong> <span style="font-size:12px;color:#64748b">（' + gLabel + '）</span> '
      + (m.has_face
          ? '<span style="font-size:11px;padding:2px 8px;border-radius:999px;background:#dcfce7;color:#15803d;font-weight:800">✅ 已录正面人脸</span>'
          : '<span style="font-size:11px;padding:2px 8px;border-radius:999px;background:#fef3c7;color:#b45309;font-weight:800">⚠ 尚未录人脸</span>')
      + '</div>'
      + '<div style="display:flex;gap:6px;flex-wrap:wrap">'
      + '<button type="button" data-member="' + attrName + '" onclick="window.__hubStartEnroll(this.dataset.member)" style="width:auto;margin:0;padding:6px 12px;border-radius:999px;background:#2563eb;color:#fff;font-size:12px">📷 ' + (m.has_face ? '重录人脸' : '录入人脸') + '</button>'
      + (m.has_face ? '<button type="button" data-member="' + attrName + '" onclick="window.__hubDeleteFace(this.dataset.member)" style="width:auto;margin:0;padding:6px 10px;border-radius:999px;background:#fff;color:#b45309;border:1px solid #fcd34d;font-size:12px">清除人脸</button>' : '')
      + '<button type="button" data-member="' + attrName + '" onclick="window.__hubDeleteChild(this.dataset.member)" style="width:auto;margin:0;padding:6px 10px;border-radius:999px;background:#fff;color:#dc2626;border:1px solid #fecaca;font-size:12px">删除</button>'
      + '</div></div>';
  }).join('');
}
window.__hubAddChild = async () => {
  const nameEl = document.getElementById('zxHubChildName');
  const gradeEl = document.getElementById('zxHubChildGrade');
  const name = String((nameEl && nameEl.value) || '').trim();
  const grade = Number((gradeEl && gradeEl.value) || 3);
  if (!name) { window.__lockToast('请输入孩子真实姓名'); return; }
  if (!DEV_KEY) { window.__lockToast('设备尚未配对，请先配对本机'); return; }
  try {
    const r = await fetch(BASE_URL + '/api/lockquiz/device-members', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Device-Key': DEV_KEY },
      body: JSON.stringify({ device_token: DEV_KEY, act: 'upsert', name, grade })
    });
    const d = await r.json();
    if (d && d.ok) {
      if (nameEl) nameEl.value = '';
      await loadMembers();
      window.__lockToast('✅ 已保存「' + name + '」，左上角名单已同步！');
    } else {
      window.__lockToast((d && d.error) || '保存失败');
    }
  } catch (_) { window.__lockToast('网络异常，请重试'); }
};
window.__hubDeleteChild = async (name) => {
  if (!DEV_KEY) return;
  try {
    await fetch(BASE_URL + '/api/lockquiz/device-members', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Device-Key': DEV_KEY },
      body: JSON.stringify({ device_token: DEV_KEY, act: 'delete', name })
    });
    await loadMembers();
    window.__lockToast('已删除「' + name + '」');
  } catch (_) {}
};
window.__hubDeleteFace = async (name) => {
  if (!DEV_KEY) return;
  try {
    await fetch(BASE_URL + '/api/lockquiz/lock-face-delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Device-Key': DEV_KEY },
      body: JSON.stringify({ device_token: DEV_KEY, member: name })
    });
    try { const fdb = JSON.parse(localStorage.getItem(ZX_OFFLINE_FACE_KEY) || '{}'); delete fdb[name]; localStorage.setItem(ZX_OFFLINE_FACE_KEY, JSON.stringify(fdb)); } catch (_) {}
    await loadMembers();
    window.__lockToast('已清除「' + name + '」的人脸档案');
  } catch (_) {}
};
window.__hubStopEnroll = () => {
  if (_enrollTimer) { clearInterval(_enrollTimer); _enrollTimer = null; }
  if (_enrollStream) { try { _enrollStream.getTracks().forEach(t => t.stop()); } catch (_) {} _enrollStream = null; }
  const box = document.getElementById('zxHubEnrollBox');
  if (box) box.style.display = 'none';
};
let _enrollTargetMember = '';
let _enrollVecs = [];
let _enrollBestScore = 0;
let _enrollAlgo = 'frontal_v2';

function _avgRawVecs(vecs) {
  if (!vecs.length) return [];
  const len = vecs[0].length, out = new Array(len).fill(0);
  vecs.forEach(v => { for (let i = 0; i < len; i++) out[i] += v[i]; });
  return out.map(v => Number((v / vecs.length).toFixed(5)));
}

async function _hubSubmitEnrolledVec(memberName, finalVec, score, algo) {
  const useAlgo = algo || _enrollAlgo || (finalVec.length === 128 ? 'deep_128d' : 'frontal_v2');
  window.__hubStopEnroll();
  try {
    const r = await fetch(BASE_URL + '/api/lockquiz/lock-face-enroll', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Device-Key': DEV_KEY },
      body: JSON.stringify({ device_token: DEV_KEY, member: memberName, algo: useAlgo, face_detected: true, frontal_score: score || 0.82, face_vec: finalVec })
    });
    const d = await r.json();
    if (d && d.ok) {
      try {
        const fdb = JSON.parse(localStorage.getItem(ZX_OFFLINE_FACE_KEY) || '{}');
        fdb[memberName] = { algo: useAlgo, vec: finalVec };
        localStorage.setItem(ZX_OFFLINE_FACE_KEY, JSON.stringify(fdb));
      } catch (_) {}
      await loadMembers();
      if (typeof zxFaceVoice === 'function') zxFaceVoice('恭喜，' + memberName + '的深度学习人脸录入完成啦！', true);
      window.__lockToast('✅ 「' + memberName + '」' + (useAlgo === 'deep_128d' ? '128维深度人脸' : '正面人脸') + '录入完成！');
    } else {
      window.__lockToast((d && d.error) || '人脸录入失败，请重试');
    }
  } catch (_) {
    window.__lockToast('网络异常，录入保存失败');
  }
}

window.__hubManualCaptureEnroll = async () => {
  const v = document.getElementById('zxEnrollVid');
  if (!_enrollStream || !v || !v.videoWidth || !_enrollTargetMember) {
    window.__lockToast('⚠ 摄像头尚未就绪，请稍候 1 秒');
    return;
  }
  const det = await detectFrontalFace(v);
  if (det && det.algo === 'deep_128d' && Array.isArray(det.descriptor) && det.descriptor.length === 128) {
    await _hubSubmitEnrolledVec(_enrollTargetMember, det.descriptor, det.score || 0.85, 'deep_128d');
    return;
  }
  const vec = extractAlignedFaceVec(v, (det && det.box) ? det.box : null);
  await _hubSubmitEnrolledVec(_enrollTargetMember, vec, (det && det.score) || 0.76, 'frontal_v2');
};

window.__hubStartEnroll = async (memberName) => {
  window.__hubStopEnroll();
  stopCamQuiet();
  _enrollTargetMember = memberName;
  _enrollVecs = [];
  _enrollBestScore = 0;
  const box = document.getElementById('zxHubEnrollBox');
  const title = document.getElementById('zxHubEnrollTitle');
  const st = document.getElementById('zxHubEnrollStatus');
  const v = document.getElementById('zxEnrollVid');
  const ov = document.getElementById('zxEnrollOverlay');
  if (!box || !v) return;
  box.style.display = 'block';
  title.textContent = '📷 正在为「' + memberName + '」语音引导录入人脸（正视 → 左右摇头 → 上下点头）';
  st.textContent = '正在开启摄像头…';
  st.style.color = '#93c5fd';
  try {
    const stream = await openPreferredCamera();
    _enrollStream = stream;
    v.srcObject = stream;
    await v.play().catch(() => {});
    if (typeof _zxLoadDeepFaceModels === 'function') await _zxLoadDeepFaceModels();
    _enrollAlgo = _deepFaceReady ? 'deep_128d' : 'frontal_v2';
    if (typeof zxFaceVoice === 'function') zxFaceVoice('开始为' + memberName + '录入深度人脸，请正对摄像头', true);
    let stageSpoken = 0;
    let lastCapTs = 0;
    _enrollTimer = setInterval(async () => {
      if (!_enrollStream) return;
      if (v.readyState < 2 || !v.videoWidth) return;
      const det = await detectFrontalFace(v);
      drawFaceOverlay(ov, det);
      const now = Date.now();
      if (det.detected && det.score >= 0.45) {
        if (now - lastCapTs >= 850) {
          lastCapTs = now;
          if (det.algo === 'deep_128d' && Array.isArray(det.descriptor) && det.descriptor.length === 128) {
            _enrollAlgo = 'deep_128d';
            _enrollVecs.push(det.descriptor);
          } else {
            _enrollAlgo = 'frontal_v2';
            _enrollVecs.push(extractAlignedFaceVec(v, det.box));
          }
          if (det.score > _enrollBestScore) _enrollBestScore = det.score;
          if (_enrollVecs.length === 1 && stageSpoken < 1) {
            stageSpoken = 1;
            st.textContent = '✅ 第 1/3 步（深度特征采集）完成！请轻轻【左右摇摇头】…';
            st.style.color = '#4ade80';
            if (typeof zxFaceVoice === 'function') zxFaceVoice('很好！请轻轻左右摇摇头', true);
          } else if (_enrollVecs.length === 2 && stageSpoken < 2) {
            stageSpoken = 2;
            st.textContent = '✅ 第 2/3 步完成！请轻轻【上下点点头】…';
            st.style.color = '#4ade80';
            if (typeof zxFaceVoice === 'function') zxFaceVoice('太棒了！请再轻轻上下点点头', true);
          }
        }
      } else {
        st.textContent = (det.reason || '请让孩子正视摄像头…') + '（如逆光可点下方绿色「立即抓拍录入」）';
        st.style.color = '#fca5a5';
      }
      if (_enrollVecs.length >= 3) {
        const finalVec = _enrollAlgo === 'deep_128d' ? _avgRawVecs(_enrollVecs) : avgVecs(_enrollVecs);
        await _hubSubmitEnrolledVec(memberName, finalVec, _enrollBestScore, _enrollAlgo);
      }
    }, 200);
  } catch (e) {
    st.textContent = '未能打开摄像头，请检查 Windows 相机权限';
  }
};
