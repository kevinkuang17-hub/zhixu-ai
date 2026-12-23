// ═══════ 深度神经网络人脸识别引擎 v3（TinyFaceDetector + 68点关键点 + ResNet-34 128维深度特征向量，毫秒级极速精准防冒名） ═══════
let _nativeFaceDetector = null;
try { if (typeof window.FaceDetector === 'function') _nativeFaceDetector = new window.FaceDetector({ fastMode: true, maxDetectedFaces: 2 }); } catch (_) {}

let _deepFaceReady = false;
let _deepFaceLoading = false;
function _zxLoadDeepFaceModels() {
  if (_deepFaceReady || _deepFaceLoading) return Promise.resolve(_deepFaceReady);
  _deepFaceLoading = true;
  const modelBase = (typeof BASE_URL === 'string' && BASE_URL ? BASE_URL.replace(/\/$/, '') : '') + '/static/vendor/faceapi';
  return new Promise((resolve) => {
    const loadWeights = async () => {
      try {
        if (!window.faceapi || !window.faceapi.nets) { _deepFaceLoading = false; resolve(false); return; }
        await Promise.all([
          window.faceapi.nets.tinyFaceDetector.loadFromUri(modelBase),
          window.faceapi.nets.faceLandmark68TinyNet.loadFromUri(modelBase),
          window.faceapi.nets.faceRecognitionNet.loadFromUri(modelBase)
        ]);
        _deepFaceReady = true;
        _deepFaceLoading = false;
        resolve(true);
      } catch (_) {
        _deepFaceLoading = false;
        resolve(false);
      }
    };
    if (window.faceapi && window.faceapi.nets) { loadWeights(); return; }
    const sc = document.createElement('script');
    sc.src = modelBase + '/face-api.min.js?v=1.7.14';
    sc.async = true;
    sc.onload = loadWeights;
    sc.onerror = () => { _deepFaceLoading = false; resolve(false); };
    document.head.appendChild(sc);
  });
}
setTimeout(() => { _zxLoadDeepFaceModels(); }, 350);

function zxEuclidDist(v1, v2) {
  if (!Array.isArray(v1) || !Array.isArray(v2) || v1.length !== v2.length) return 9.9;
  let s = 0;
  for (let i = 0; i < v1.length; i++) { const d = v1[i] - v2[i]; s += d * d; }
  return Math.sqrt(s);
}

let _lastFaceVoiceTs = 0;
function zxFaceVoice(text, force) {
  try {
    const now = Date.now();
    if (!force && (now - _lastFaceVoiceTs) < 2600) return;
    _lastFaceVoiceTs = now;
    if (typeof playCuteVoice === 'function') {
      playCuteVoice(text, 'zh-CN', 1.05);
      return;
    }
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(String(text || ''));
      u.lang = 'zh-CN'; u.rate = 1.05;
      window.speechSynthesis.speak(u);
    }
  } catch (_) {}
}

async function detectFrontalFace(videoEl){
  const vw = videoEl.videoWidth || 0, vh = videoEl.videoHeight || 0;
  if (vw < 80 || vh < 80) return { detected: false, score: 0, reason: '摄像头初始化中…', box: null };
  // 优先使用 128 维深度神经网络模型（TinyFaceDetector + 68点关键点 + ResNet-34）
  if (_deepFaceReady && window.faceapi) {
    try {
      const opts = new window.faceapi.TinyFaceDetectorOptions({ inputSize: 224, scoreThreshold: 0.42 });
      const res = await window.faceapi.detectSingleFace(videoEl, opts).withFaceLandmarks(true).withFaceDescriptor();
      if (res && res.detection && res.descriptor && res.descriptor.length === 128) {
        const bb = res.detection.box;
        const sc = Number(res.detection.score || 0.85);
        return {
          detected: true,
          score: Number(Math.min(0.99, Math.max(0.55, sc)).toFixed(3)),
          algo: 'deep_128d',
          descriptor: Array.from(res.descriptor, x => Number(x.toFixed(5))),
          reason: '✅ 深度模型已锁定人脸（置信度 ' + Math.round(sc * 100) + '%）',
          box: { nx: Math.max(0, bb.x / vw), ny: Math.max(0, bb.y / vh), nw: Math.min(1, bb.width / vw), nh: Math.min(1, bb.height / vh) }
        };
      }
      return { detected: false, score: 0, algo: 'deep_128d', reason: '🚫 深度模型未检测到人脸，请正对摄像头！', box: null };
    } catch (_) {}
  }
  const W = 160, H = 120;
  const c = document.createElement('canvas'); c.width = W; c.height = H;
  const ctx = c.getContext('2d', { willReadFrequently: true });
  ctx.drawImage(videoEl, 0, 0, W, H);
  const img = ctx.getImageData(0, 0, W, H).data;

  let box = null;
  let nativeHit = false;
  if (_nativeFaceDetector) {
    try {
      const faces = await _nativeFaceDetector.detect(c);
      if (faces && faces.length) {
        faces.sort((a, b) => (b.boundingBox.width * b.boundingBox.height) - (a.boundingBox.width * a.boundingBox.height));
        const bb = faces[0].boundingBox;
        if (bb.width >= W * 0.16 && bb.height >= H * 0.20) {
          box = { x: Math.max(0, Math.round(bb.x)), y: Math.max(0, Math.round(bb.y)), w: Math.min(W, Math.round(bb.width)), h: Math.min(H, Math.round(bb.height)) };
          nativeHit = true;
        }
      }
    } catch (_) {}
  }

  const skin = new Uint8Array(W * H);
  const gray = new Float32Array(W * H);
  let totalLuma = 0;
  for (let i = 0; i < W * H; i++) {
    const r = img[i * 4], g = img[i * 4 + 1], b = img[i * 4 + 2];
    const y = 0.299 * r + 0.587 * g + 0.114 * b;
    gray[i] = y;
    totalLuma += y;
  }
  const avgLuma = totalLuma / (W * H);
  if (avgLuma < 14) {
    return { detected: false, score: 0, reason: '画面过暗或摄像头被遮挡，请开灯正视镜头', box: null };
  }
  // 增强低光/台灯/逆光自适应亮度增益，让室内光线也能秒速稳定检出人脸
  const gain = avgLuma < 105 ? Math.min(2.1, 125 / Math.max(18, avgLuma)) : (avgLuma > 200 ? 0.85 : 1.0);
  for (let i = 0; i < W * H; i++) {
    const r = Math.min(255, img[i * 4] * gain);
    const g = Math.min(255, img[i * 4 + 1] * gain);
    const b = Math.min(255, img[i * 4 + 2] * gain);
    const y = 0.299 * r + 0.587 * g + 0.114 * b;
    const cb = 128 - 0.168736 * r - 0.331264 * g + 0.5 * b;
    const cr = 128 + 0.5 * r - 0.418688 * g - 0.081312 * b;
    gray[i] = y;
    if (y > 32 && y < 250 && cb >= 68 && cb <= 138 && cr >= 126 && cr <= 182 && r > g * 0.92 && r > b * 0.96 && (r - Math.min(g, b)) > 8) {
      skin[i] = 1;
    }
  }

  if (!box) {
    let bestScore = 0, bestBox = null;
    const sizes = [30, 42, 56, 72];
    for (const fw of sizes) {
      const fh = Math.round(fw * 1.22);
      if (fh >= H - 4) continue;
      for (let y = 4; y <= H - fh - 4; y += 6) {
        for (let x = 8; x <= W - fw - 8; x += 6) {
          let sc = 0, tot = 0;
          for (let yy = y; yy < y + fh; yy += 2) {
            const row = yy * W;
            for (let xx = x; xx < x + fw; xx += 2) {
              tot++;
              if (skin[row + xx]) sc++;
            }
          }
          const ratio = sc / (tot || 1);
          if (ratio >= 0.22 && ratio <= 0.94) {
            const cx = (x + fw / 2) / W, cy = (y + fh / 2) / H;
            const centerBonus = 1 - Math.min(0.45, Math.hypot(cx - 0.5, cy - 0.48));
            const s = ratio * Math.sqrt(fw / 56) * centerBonus;
            if (s > bestScore) { bestScore = s; bestBox = { x, y, w: fw, h: fh }; }
          }
        }
      }
    }
    box = bestBox;
  }

  if (!box) {
    return { detected: false, score: 0, reason: '🚫 未检测到正面人脸，请让孩子靠近并正对镜头！', box: null };
  }

  const bx = Math.max(0, box.x), by = Math.max(0, box.y);
  const bw = Math.min(W - bx, box.w), bh = Math.min(H - by, box.h);
  let skinInBox = 0, boxPixels = 0;
  for (let y = by; y < by + bh; y++) {
    for (let x = bx; x < bx + bw; x++) {
      boxPixels++;
      if (skin[y * W + x]) skinInBox++;
    }
  }
  const skinRatio = skinInBox / (boxPixels || 1);
  if (skinRatio < (nativeHit ? 0.14 : 0.22)) {
    return { detected: false, score: 0.15, reason: '🚫 画面中人脸不清晰或被遮挡，请正视摄像头！', box: null };
  }

  const regionMean = (rx0, ry0, rx1, ry1) => {
    const x0 = bx + Math.floor(bw * rx0), x1 = bx + Math.ceil(bw * rx1);
    const y0 = by + Math.floor(bh * ry0), y1 = by + Math.ceil(bh * ry1);
    let s = 0, n = 0;
    for (let y = y0; y < y1 && y < H; y++) {
      for (let x = x0; x < x1 && x < W; x++) { s += gray[y * W + x]; n++; }
    }
    return n ? (s / n) : 0;
  };
  const forehead = regionMean(0.28, 0.08, 0.72, 0.24);
  const leftEye = regionMean(0.16, 0.25, 0.43, 0.45);
  const rightEye = regionMean(0.57, 0.25, 0.84, 0.45);
  const noseBridge = regionMean(0.42, 0.28, 0.58, 0.54);
  const cheeks = regionMean(0.20, 0.50, 0.80, 0.68);
  const eyeAvg = (leftEye + rightEye) / 2;
  const eyeContrast = Math.max(forehead - eyeAvg, noseBridge - eyeAvg, cheeks - eyeAvg);
  const eyeBalance = Math.abs(leftEye - rightEye);

  let symDot = 0, symN1 = 0, symN2 = 0, meanG = 0, cntG = 0;
  for (let y = by; y < by + bh; y += 2) {
    for (let x = bx; x < bx + bw; x += 2) { meanG += gray[y * W + x]; cntG++; }
  }
  meanG = cntG ? (meanG / cntG) : 128;
  const halfW = Math.floor(bw / 2);
  let varSum = 0;
  for (let y = by; y < by + bh; y += 2) {
    for (let dx = 0; dx < halfW; dx += 2) {
      const lv = gray[y * W + (bx + dx)] - meanG;
      const rv = gray[y * W + (bx + bw - 1 - dx)] - meanG;
      symDot += lv * rv; symN1 += lv * lv; symN2 += rv * rv;
      varSum += lv * lv + rv * rv;
    }
  }
  const symmetry = (symN1 > 10 && symN2 > 10) ? (symDot / (Math.sqrt(symN1) * Math.sqrt(symN2))) : 0;
  const stdDev = Math.sqrt(varSum / (cntG || 1));

  if (stdDev < 7) {
    return { detected: false, score: 0.1, reason: '🚫 画面无五官纹理（纯色墙面/背景），请站到镜头前！', box: null };
  }
  if (!nativeHit && eyeContrast < 2.2) {
    return { detected: false, score: 0.25, reason: '🚫 请正视摄像头，让脸部完全露在取景框里！', box: null };
  }
  if (!nativeHit && (symmetry < 0.22 || eyeBalance > 48)) {
    return { detected: false, score: 0.30, reason: '🚫 请转正脸部直视镜头！', box: null };
  }

  const frontalScore = Math.min(0.99, Math.max(0.52,
    (nativeHit ? 0.45 : 0.25) + Math.min(0.28, skinRatio * 0.45) + Math.min(0.22, Math.max(0, symmetry) * 0.28) + Math.min(0.15, Math.max(0, eyeContrast) / 45)
  ));
  return {
    detected: true,
    score: Number(frontalScore.toFixed(3)),
    reason: '✅ 已锁定正面人脸（清晰度 ' + Math.round(frontalScore * 100) + '%）',
    box: { nx: bx / W, ny: by / H, nw: bw / W, nh: bh / H }
  };
}

function drawFaceOverlay(canvasEl, res){
  if (!canvasEl) return;
  const w = canvasEl.clientWidth || 240, h = canvasEl.clientHeight || 120;
  if (canvasEl.width !== w || canvasEl.height !== h) { canvasEl.width = w; canvasEl.height = h; }
  const ctx = canvasEl.getContext('2d');
  ctx.clearRect(0, 0, w, h);
  if (!res) return;
  if (res.detected && res.box) {
    const x = res.box.nx * w, y = res.box.ny * h, bw = res.box.nw * w, bh = res.box.nh * h;
    ctx.strokeStyle = '#22c55e'; ctx.lineWidth = 2.5;
    ctx.strokeRect(x, y, bw, bh);
    ctx.fillStyle = 'rgba(34,197,94,0.90)';
    ctx.fillRect(x, Math.max(0, y - 16), Math.max(bw, 92), 16);
    ctx.fillStyle = '#fff'; ctx.font = 'bold 10px "Microsoft YaHei",sans-serif';
    ctx.fillText('正面锁定 ' + Math.round(res.score * 100) + '%', x + 4, Math.max(12, y - 4));
  } else {
    ctx.strokeStyle = 'rgba(251,191,36,0.9)'; ctx.lineWidth = 2; ctx.setLineDash([5, 4]);
    ctx.beginPath();
    ctx.ellipse(w * 0.5, h * 0.5, w * 0.24, h * 0.38, 0, 0, Math.PI * 2);
    ctx.stroke();
    ctx.setLineDash([]);
  }
}

function extractAlignedFaceVec(videoEl, normBox){
  const c = document.createElement('canvas'); c.width = 64; c.height = 64;
  const ctx = c.getContext('2d');
  const vw = videoEl.videoWidth || 320, vh = videoEl.videoHeight || 240;
  let sx = vw * 0.2, sy = vh * 0.15, sw = vw * 0.6, sh = vh * 0.7;
  if (normBox) {
    sx = Math.max(0, normBox.nx * vw);
    sy = Math.max(0, normBox.ny * vh);
    sw = Math.max(20, Math.min(vw - sx, normBox.nw * vw));
    sh = Math.max(20, Math.min(vh - sy, normBox.nh * vh));
  }
  ctx.drawImage(videoEl, sx, sy, sw, sh, 0, 0, 64, 64);
  const data = ctx.getImageData(0, 0, 64, 64).data;
  // 先对裁剪后人脸做局部亮度均值-方差归一化，抵抗白天/夜晚台灯色温与照度变化
  const ys = new Float32Array(64 * 64);
  let yMean = 0;
  for (let i = 0; i < 64 * 64; i++) {
    const r = data[i * 4], g = data[i * 4 + 1], b = data[i * 4 + 2];
    ys[i] = 0.299 * r + 0.587 * g + 0.114 * b;
    yMean += ys[i];
  }
  yMean /= (64 * 64);
  let yVar = 0;
  for (let i = 0; i < 64 * 64; i++) { const d = ys[i] - yMean; yVar += d * d; }
  const yStd = Math.sqrt(yVar / (64 * 64)) || 1;
  const vec = [];
  for (let gy = 0; gy < 8; gy++) {
    for (let gx = 0; gx < 8; gx++) {
      let ySum = 0, cbSum = 0, crSum = 0, cnt = 0;
      for (let y = gy * 8; y < (gy + 1) * 8; y++) {
        for (let x = gx * 8; x < (gx + 1) * 8; x++) {
          const p = y * 64 + x;
          const idx = p * 4;
          const r = data[idx], g = data[idx + 1], b = data[idx + 2];
          ySum += (ys[p] - yMean) / (yStd * 3);
          cbSum += (128 - 0.168736 * r - 0.331264 * g + 0.5 * b) / 255;
          crSum += (128 + 0.5 * r - 0.418688 * g - 0.081312 * b) / 255;
          cnt++;
        }
      }
      vec.push(ySum / cnt, cbSum / cnt, crSum / cnt);
    }
  }
  const mean = vec.reduce((a, b) => a + b, 0) / vec.length;
  const centered = vec.map(v => v - mean);
  const norm = Math.sqrt(centered.reduce((a, b) => a + b * b, 0)) || 1;
  return centered.map(v => Number((v / norm).toFixed(5)));
}

function avgVecs(vecs){
  if (!vecs.length) return [];
  const len = vecs[0].length, out = new Array(len).fill(0);
  vecs.forEach(v => { for (let i = 0; i < len; i++) out[i] += v[i]; });
  const norm = Math.sqrt(out.reduce((a, b) => a + b * b, 0)) || 1;
  return out.map(v => Number((v / norm).toFixed(5)));
}
loadMembers();

const ZX_CAM_PREF_KEY = 'zhixu_preferred_cam_id_v1';
let zxCamDevices = [];
async function refreshCameraList(){
  try{
    if(!navigator.mediaDevices||!navigator.mediaDevices.enumerateDevices) return;
    const devs=await navigator.mediaDevices.enumerateDevices();
    zxCamDevices=devs.filter(d=>d.kind==='videoinput');
    const sel=document.getElementById('camDeviceSel');
    if(!sel) return;
    if(zxCamDevices.length > 1){
      const saved=localStorage.getItem(ZX_CAM_PREF_KEY)||'';
      sel.style.display='block';
      sel.innerHTML=zxCamDevices.map((d,i)=>'<option value="'+String(d.deviceId||'').replace(/"/g,'&quot;')+'"'+(d.deviceId===saved?' selected':'')+'>📷 '+(d.label||('摄像头 '+(i+1))).slice(0,22)+'</option>').join('');
    }else{
      sel.style.display='none';
    }
  }catch(_){}
}
window.__onCamDeviceChange=()=>{
  const sel=document.getElementById('camDeviceSel');
  if(!sel) return;
  try{ localStorage.setItem(ZX_CAM_PREF_KEY, sel.value || ''); }catch(_){}
  if(selectedMember) startCam(true);
};
window.__cycleCamera=async()=>{
  await refreshCameraList();
  if(zxCamDevices.length <= 1){
    const msg=document.getElementById('faceMsg');
    if(msg){ msg.textContent='📷 当前电脑仅检测到 1 个摄像头；插上 USB 外接摄像头后可点此自由切换！'; msg.style.color='#0284c7'; }
    return;
  }
  const saved=localStorage.getItem(ZX_CAM_PREF_KEY)||'';
  const curIdx=Math.max(0, zxCamDevices.findIndex(d=>d.deviceId===saved));
  const nextDev=zxCamDevices[(curIdx + 1) % zxCamDevices.length];
  try{ localStorage.setItem(ZX_CAM_PREF_KEY, nextDev.deviceId || ''); }catch(_){}
  const sel=document.getElementById('camDeviceSel');
  if(sel) sel.value=nextDev.deviceId||'';
  if(selectedMember) startCam(true);
};
setTimeout(refreshCameraList, 600);

async function openPreferredCamera(){
  if(!navigator.mediaDevices||!navigator.mediaDevices.getUserMedia) throw new Error('无摄像头接口');
  const prefCamId=(localStorage.getItem(ZX_CAM_PREF_KEY)||'').trim();
  let stream=null;
  if(prefCamId){
    try{
      // 使用 ideal 而非 exact，且不强制 640x480，兼容 4K AutoFocus 等高清 USB 摄像头
      stream=await navigator.mediaDevices.getUserMedia({video:{deviceId:{ideal:prefCamId}},audio:false});
    }catch(_){ try{ localStorage.removeItem(ZX_CAM_PREF_KEY); }catch(__){} }
  }
  if(!stream){
    try{
      stream=await navigator.mediaDevices.getUserMedia({video:{facingMode:'user'},audio:false});
    }catch(_){
      stream=await navigator.mediaDevices.getUserMedia({video:true,audio:false});
    }
  }
  return stream;
}

let _verifyLoopTimer = null;
async function startCam(forceReopen){
  const msg=document.getElementById('faceMsg');
  const ov=document.getElementById('vidOverlay');
  if(!selectedMember){
    msg.textContent='⚠ 请先在上方选择你的名字，再开启摄像头人脸核验！';
    msg.style.color='#b91c1c';
    return;
  }
  if(ADMIN_FACE_BYPASS){
    faceOk=true;
    msg.textContent='🛠 管理员免人脸测试模式已生效，直接通过！';
    msg.style.color='#047857';
    document.getElementById('step1Pill').style.background='#dcfce7';
    document.getElementById('step1Pill').style.color='#15803d';
    document.getElementById('step1Pill').textContent='② 免刷脸测试';
    if(pendingAuthorizedApp){
      const targetApp=pendingAuthorizedApp; pendingAuthorizedApp=null;
      location.hash='#__zx_lock=open-timed-app?app='+encodeURIComponent(targetApp)+'&member='+encodeURIComponent(selectedMember.name)+'&_t='+Date.now();
      return;
    }
    startSystemQuiz();
    return;
  }
  try{
    if(_verifyLoopTimer){ clearInterval(_verifyLoopTimer); _verifyLoopTimer=null; }
    const v=document.getElementById('vid');
    const liveTrack = curStream && curStream.active && curStream.getVideoTracks && curStream.getVideoTracks()[0];
    const canReuse = !forceReopen && liveTrack && liveTrack.readyState === 'live' && v && v.srcObject === curStream;
    if(!canReuse){
      stopCamQuiet();
      msg.textContent='📷 正在唤醒摄像头，请稍候 1~2 秒…';
      msg.style.color='#0284c7';
      const stream = await openPreferredCamera();
      refreshCameraList();
      curStream=stream;
      v.srcObject=stream;
      await v.play().catch(()=>{});
    } else {
      await v.play().catch(()=>{});
    }
    msg.textContent='📷 正在极速识别人脸，请「'+selectedMember.name+'」正视摄像头…';
    msg.style.color='#0284c7';
    zxFaceVoice('正在识别人脸，请' + selectedMember.name + '正对摄像头', true);

    const goodVecs = [];
    const legacyVecs = [];
    let bestScore = 0;
    let detectedAlgo = 'frontal_v2';
    let ticks = 0;
    let missStreak = 0;
    let warmupTicks = 0;
    const maxTicks = 90;
    _zxLoadDeepFaceModels();
    _verifyLoopTimer = setInterval(async()=>{
      if(!curStream){ clearInterval(_verifyLoopTimer); _verifyLoopTimer=null; return; }
      // 等待 4K 摄像头首帧真正出图再开始计次，避免启动黑帧误判超时
      if((v.readyState < 2 || !v.videoWidth || !v.videoHeight) && warmupTicks < 25){
        warmupTicks++;
        msg.textContent='📷 摄像头预热出图中，请正视镜头…';
        msg.style.color='#0284c7';
        return;
      }
      ticks++;
      const det = await detectFrontalFace(v);
      drawFaceOverlay(ov, det);
      if (det.detected && det.score >= 0.45) {
        missStreak = 0;
        const lv = extractAlignedFaceVec(v, det.box);
        legacyVecs.push(lv);
        if (det.algo === 'deep_128d' && Array.isArray(det.descriptor) && det.descriptor.length === 128) {
          detectedAlgo = 'deep_128d';
          goodVecs.push(det.descriptor);
        } else {
          detectedAlgo = 'frontal_v2';
          goodVecs.push(lv);
        }
        if (det.score > bestScore) bestScore = det.score;
        const needFrames = detectedAlgo === 'deep_128d' ? 1 : 2;
        msg.textContent = (detectedAlgo === 'deep_128d' ? '🧠 深度模型极速核验中…' : ('✅ 已锁定正面人脸（' + goodVecs.length + '/' + needFrames + ' 帧）…'));
        msg.style.color = '#059669';
      } else {
        missStreak++;
        if (missStreak >= 3) { goodVecs.length = 0; legacyVecs.length = 0; }
        msg.textContent = det.reason || '🚫 未检测到正面人脸，请正视镜头！';
        msg.style.color = '#dc2626';
        if (ticks === 16) zxFaceVoice('请靠近一点，正对摄像头哦');
      }
      if (goodVecs.length >= (detectedAlgo === 'deep_128d' ? 1 : 2)) {
        clearInterval(_verifyLoopTimer); _verifyLoopTimer = null;
        const fvec = detectedAlgo === 'deep_128d' ? goodVecs[0] : avgVecs(goodVecs);
        const lvec = avgVecs(legacyVecs);
        try {
          if (DEV_KEY) {
            const vr = await fetch(BASE_URL + '/api/lockquiz/lock-face-verify', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json', 'X-Device-Key': DEV_KEY },
              body: JSON.stringify({ device_token: DEV_KEY, member: selectedMember.name, algo: detectedAlgo, face_detected: true, frontal_score: bestScore, face_vec: fvec, legacy_vec: lvec })
            });
            const vd = await vr.json();
            if (!vd || !vd.ok) {
              faceOk = false; stopCamQuiet(); drawFaceOverlay(ov, null);
              msg.textContent = (vd && vd.error) || ('🚫 人脸核验未通过：与「' + selectedMember.name + '」本人不符！');
              msg.style.color = '#dc2626';
              zxFaceVoice((vd && vd.need_enroll) ? '需要重新录入深度人脸，请家长帮忙录入' : '人脸不匹配，请本人正对摄像头重试', true);
              document.getElementById('step1Pill').style.background = '#fee2e2';
              document.getElementById('step1Pill').style.color = '#b91c1c';
              document.getElementById('step1Pill').textContent = (vd && vd.need_enroll) ? '② 需录脸' : '② 不匹配';
              return;
            }
            try {
              const fdb = JSON.parse(localStorage.getItem(ZX_OFFLINE_FACE_KEY) || '{}');
              fdb[selectedMember.name] = { algo: detectedAlgo, vec: fvec };
              localStorage.setItem(ZX_OFFLINE_FACE_KEY, JSON.stringify(fdb));
            } catch (_) {}
            msg.textContent = vd.msg || ('✅ 「' + selectedMember.name + '」本人正面人脸核验通过！');
          } else {
            msg.textContent = '✅ 「' + selectedMember.name + '」正面人脸核验通过！';
          }
          faceOk = true; stopCamQuiet(); drawFaceOverlay(ov, null);
          zxFaceVoice('人脸识别成功，欢迎' + selectedMember.name + '同学！', true);
          msg.style.color = '#047857';
          document.getElementById('step1Pill').style.background = '#dcfce7';
          document.getElementById('step1Pill').style.color = '#15803d';
          document.getElementById('step1Pill').textContent = '② 已核验';
          if (pendingAuthorizedApp) {
            const targetApp = pendingAuthorizedApp; pendingAuthorizedApp = null;
            location.hash = '#__zx_lock=open-timed-app?app=' + encodeURIComponent(targetApp) + '&member=' + encodeURIComponent(selectedMember.name) + '&_t=' + Date.now();
            return;
          }
          if (typeof _pendingModalCb === 'function') {
            const cb = _pendingModalCb; _pendingModalCb = null;
            cb();
            return;
          }
          startSystemQuiz();
        } catch (_) {
          try {
            const fdb = JSON.parse(localStorage.getItem(ZX_OFFLINE_FACE_KEY) || '{}');
            const rec = fdb[selectedMember.name];
            const selfVec = (rec && rec.algo === detectedAlgo) ? rec.vec : null;
            if (!selfVec) {
              faceOk = false; stopCamQuiet(); drawFaceOverlay(ov, null);
              msg.textContent = '⚠ 断网且本机尚未录入「' + selectedMember.name + '」的深度人脸，请先联网录入或使用管理员免人脸测试！';
              msg.style.color = '#dc2626';
              return;
            }
            let passOff = false, pctOff = 0;
            if (detectedAlgo === 'deep_128d') {
              const dist = zxEuclidDist(fvec, selfVec);
              passOff = dist <= 0.54;
              pctOff = Math.max(30, Math.min(99, Math.round((1 - dist * 0.72) * 100)));
            } else {
              const simSelf = zxCosSim(fvec, selfVec);
              passOff = simSelf >= 0.84;
              pctOff = Math.round(simSelf * 100);
            }
            if (!passOff) {
              faceOk = false; stopCamQuiet(); drawFaceOverlay(ov, null);
              msg.textContent = '🚫 离线深度人脸核验未通过（置信度 ' + pctOff + '%），请本人正视镜头！';
              msg.style.color = '#dc2626';
              return;
            }
            faceOk = true; stopCamQuiet(); drawFaceOverlay(ov, null);
            zxFaceVoice('离线人脸识别成功，欢迎' + selectedMember.name + '同学！', true);
            msg.textContent = '📡 离线深度人脸核验通过（' + pctOff + '%）！';
            msg.style.color = '#047857';
            document.getElementById('step1Pill').style.background = '#dcfce7';
            document.getElementById('step1Pill').style.color = '#15803d';
            document.getElementById('step1Pill').textContent = '② 离线通过';
            startSystemQuiz();
          } catch (__) {
            faceOk = false; stopCamQuiet(); drawFaceOverlay(ov, null);
            msg.textContent = '⚠ 人脸核验异常，请重试';
            msg.style.color = '#dc2626';
          }
        }
        return;
      }
      if (ticks >= maxTicks) {
        clearInterval(_verifyLoopTimer); _verifyLoopTimer = null;
        drawFaceOverlay(ov, null);
        faceOk = false;
        // 保持摄像头实时画面不黑屏，方便孩子对准后直接点击「开始正面人脸核验」
        msg.textContent = '🚫 暂未识别到清晰正面人脸，请正视镜头并点击「开始正面人脸核验」重试！';
        msg.style.color = '#dc2626';
      }
    }, 180);
  }catch(e){
    msg.textContent='未能打开摄像头（'+(e&&e.name?e.name:'权限未开')+'），请检查 Windows 相机权限。';
    msg.style.color='#b91c1c';
  }
}
