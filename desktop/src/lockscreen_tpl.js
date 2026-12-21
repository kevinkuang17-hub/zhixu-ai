'use strict';
function buildLockScreenHtml({ PRODUCT_VERSION, eyeShieldOn, reasonSafe, remotePolicy, baseUrl, lockCfg, requireFace, hasCustomPin, loadDesktopSrc }) {
  const html = `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>知序 AI · 学习打卡锁屏</title>
<style>
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{margin:0;height:100vh;width:100vw;overflow:hidden;overscroll-behavior:none;touch-action:manipulation;user-select:none;-webkit-user-select:none;background:linear-gradient(145deg,#0f172a 0%,#1e293b 45%,#0f172a 100%);font:15px "PingFang SC","Microsoft YaHei UI",sans-serif;color:#1e293b;display:flex;flex-direction:column}
.bar{display:flex;justify-content:space-between;align-items:center;padding:12px 26px;background:rgba(15,23,42,.88);border-bottom:1px solid rgba(148,163,184,.2);color:#fff;gap:12px;flex-shrink:0}
.tools{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.tbtn{border:1px solid rgba(148,163,184,.32);background:rgba(255,255,255,.1);color:#fff;border-radius:12px;padding:7px 14px;font-size:13px;font-weight:700;cursor:pointer;width:auto;margin:0}
.tbtn:hover,.tbtn:active{background:#2563eb;border-color:#60a5fa}
.clock{font-size:22px;font-weight:900;color:#38bdf8;font-variant-numeric:tabular-nums;margin-left:8px}
.main{flex:1;min-height:0;display:grid;grid-template-columns:248px 1fr;gap:16px;padding:14px 20px 18px;max-width:100%;width:100%;margin:0 auto}
.main.quiz-active{grid-template-columns:248px 1fr}
.card{background:rgba(255,253,248,.98);border:1px solid rgba(255,255,255,.35);border-radius:22px;padding:14px 16px;display:flex;flex-direction:column;box-shadow:0 20px 50px rgba(0,0,0,.28);min-height:0;overflow:hidden}
.cam{width:100%;height:124px;border-radius:14px;background:#020617;object-fit:cover;margin-bottom:6px;transform:scaleX(-1);border:2px solid #cbd5e1;transition:height .22s ease}
.main.quiz-active .cam{height:92px}
button{border:0;border-radius:14px;padding:11px 16px;font-weight:800;cursor:pointer;font-size:14px;width:100%;margin-top:8px;transition:transform .12s ease}
button:active{transform:scale(.98)}
.b-green{background:linear-gradient(135deg,#059669,#10b981);color:#fff}.b-orange{background:linear-gradient(135deg,#f97316,#ea580c);color:#fff}.b-gray{background:#f1f5f9;color:#334155}
.pin-tip{font-size:11.5px;color:#64748b;background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;padding:7px 10px;margin-top:auto;line-height:1.5}
.pin-row{display:flex;gap:8px;margin-top:8px;padding-top:8px;border-top:1px dashed #e2e8f0}
.pin-row input{flex:1;padding:9px 12px;border:1.5px solid #cbd5e1;border-radius:12px;font-size:14px;outline:none}
.redeem-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:8px}
.zx-feat-4{display:grid;grid-template-columns:repeat(auto-fit,minmax(178px,1fr));gap:12px;margin:0 auto 16px;text-align:left}
@media(max-width:1280px){
  .bar{padding:9px 16px;gap:8px}
  .tbtn{padding:6px 10px;font-size:12px}
  .clock{font-size:18px}
  .main,.main.quiz-active{grid-template-columns:224px 1fr;gap:12px;padding:10px 14px 14px}
}
@media(max-height:780px){
  .bar{padding:8px 16px}
  .main{padding:8px 14px 12px}
  .cam{height:98px}
  #quizLockedMask h2{font-size:21px!important}
}
</style></head><body>
<div class="bar">
  <div id="zxStealthBrand" style="cursor:default"><div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap"><strong>🐾 知序 AI 电脑学习助手 · 专注打卡锁屏</strong><span style="padding:2px 9px;border-radius:999px;background:rgba(56,189,248,.22);border:1px solid rgba(56,189,248,.45);color:#7dd3fc;font-size:11.5px;font-weight:800">V${PRODUCT_VERSION}</span><span id="zxConnStatusPill" style="padding:2px 10px;border-radius:999px;font-size:11.5px;font-weight:800;${lockCfg.deviceKey ? 'background:rgba(16,185,129,.24);border:1px solid rgba(52,211,153,.5);color:#6ee7b7' : 'background:rgba(245,158,11,.24);border:1px solid rgba(251,191,36,.5);color:#fde68a'}">${lockCfg.deviceKey ? ('🟢 已联网配对 · ' + String(lockCfg.deviceName || ('设备#' + (lockCfg.deviceId || ''))).replace(/</g, '&lt;')) : '⚪ 未配对（请用 8 位配对码绑定）'}</span></div><div style="font-size:12px;color:#94a3b8">防误关 & 任务栏锁定守护已开启 · 选名字 → 刷脸核验 → 智学中心五科闯关解锁（支持键盘 1-4 / A-D 极速作答）</div></div>
  <div class="tools">
    <button class="tbtn" onclick="window.__openParentHub()" style="background:rgba(245,158,11,.34);border-color:#fbbf24;color:#fef3c7">⚙ 家长管理·人脸录入</button>
    <button class="tbtn" id="btnEyeToggle" onclick="window.__toggleEyeShield();window.__lockToast('🌿 已切换护眼滤镜模式')" style="background:rgba(16,185,129,.28);border-color:#34d399">${eyeShieldOn ? '👁 护眼已开' : '👁 护眼已关'}</button>
    <button class="tbtn" onclick="window.__openManualModal()" style="background:rgba(59,130,246,.28);border-color:#60a5fa">📖 手册·英语跟读</button>
    <button class="tbtn" onclick="window.__lockToast('⚡ 正在同步家长后台最新配置与孩子积分…');location.hash='#__zx_lock=sync-now&_t='+Date.now()" style="background:rgba(16,185,129,.24);border-color:#34d399">⚡ 同步配置</button>
    <button class="tbtn" onclick="window.__lockToast('🔄 正在检查最新版本…');location.hash='#__zx_lock=check-update&_t='+Date.now()" style="background:rgba(139,92,246,.28);border-color:#a78bfa">🔄 检查更新</button>
    <button class="tbtn" onclick="window.__toggleVkb();window.__lockToast('⌨ 已切换屏幕软键盘')">⌨ 软键盘</button>
    <div style="position:relative;display:inline-flex;align-items:center">
      <button class="tbtn" id="zxVolPillBtn" onclick="window.__toggleVolPanel(event)" style="background:rgba(14,165,233,.28);border-color:#38bdf8;min-width:86px">🔊 50%</button>
      <div id="zxVolPopover" style="display:none;position:absolute;top:44px;right:0;z-index:9996;width:246px;background:rgba(15,23,42,.96);backdrop-filter:blur(12px);border:1.5px solid rgba(56,189,248,.45);border-radius:18px;padding:12px 14px;box-shadow:0 18px 40px rgba(0,0,0,.45);color:#f8fafc">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;font-size:12px;font-weight:800">
          <span id="zxVolTitle">🔊 系统音量 50%</span>
          <button type="button" id="zxVolMuteBtn" onclick="window.__toggleVolMute()" style="width:auto;margin:0;padding:3px 10px;border-radius:999px;background:rgba(255,255,255,.14);color:#fde68a;font-size:11px;border:1px solid rgba(251,191,36,.4)">🔇 静音</button>
        </div>
        <div style="display:flex;align-items:center;gap:8px">
          <button type="button" onclick="window.__stepVol(-10)" style="width:28px;height:28px;margin:0;padding:0;border-radius:50%;background:rgba(255,255,255,.15);color:#fff;font-size:15px">−</button>
          <input id="zxVolSlider" type="range" min="0" max="100" step="2" value="50" oninput="window.__setVolSlider(this.value)" style="flex:1;accent-color:#38bdf8;cursor:pointer">
          <button type="button" onclick="window.__stepVol(10)" style="width:28px;height:28px;margin:0;padding:0;border-radius:50%;background:rgba(255,255,255,.15);color:#fff;font-size:15px">+</button>
        </div>
      </div>
    </div>
    <span class="clock" id="clk">--:--:--</span>
  </div>
</div>
<div id="zxLockToast" style="position:fixed;top:76px;right:24px;opacity:0;transform:translateY(-8px);z-index:9995;background:rgba(15,23,42,.92);color:#fef3c7;border:1px solid rgba(251,191,36,.5);border-radius:999px;padding:9px 20px;font-size:13px;font-weight:800;box-shadow:0 12px 30px rgba(0,0,0,.35);transition:opacity .22s ease,transform .22s ease;pointer-events:none;max-width:460px"></div>
<div id="zxLockEyeOverlay" style="position:fixed;inset:0;z-index:9990;pointer-events:none;background:rgba(255,204,102,0.13);mix-blend-mode:multiply;display:${eyeShieldOn ? 'block' : 'none'}"></div>
${reasonSafe ? `<div style="background:#fef2f2;border-bottom:1.5px solid #fca5a5;color:#b91c1c;padding:9px 24px;font-size:13.5px;font-weight:800;text-align:center">🚨 实时防沉迷监控拦截：${reasonSafe}（已自动暂停视频并锁定电脑！）</div>` : ''}
<div class="main" id="zxMainGrid">
  <div class="card" style="padding:12px">
    <div style="display:flex;gap:4px;margin-bottom:8px">
      <span id="step0Pill" style="flex:1;text-align:center;padding:4px 4px;border-radius:999px;font-size:11px;font-weight:800;background:#dbeafe;color:#1d4ed8">① 选名</span>
      <span id="step1Pill" style="flex:1;text-align:center;padding:4px 4px;border-radius:999px;font-size:11px;font-weight:800;background:#fef3c7;color:#b45309">② 核验</span>
      <span id="step2Pill" style="flex:1;text-align:center;padding:4px 4px;border-radius:999px;font-size:11px;font-weight:800;background:#f1f5f9;color:#64748b">③ 答题</span>
    </div>
    <div style="margin-bottom:8px">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:5px">
        <span style="font-size:11.5px;font-weight:800;color:#1e293b">👤 选择同学</span>
        <button type="button" onclick="window.__openParentHub()" style="width:auto;margin:0;padding:2px 7px;border-radius:999px;background:#fef3c7;color:#92400e;font-size:10.5px;font-weight:800">+ 姓名/录脸</button>
      </div>
      <div id="memberGrid" style="display:flex;flex-wrap:wrap;gap:5px"></div>
    </div>
    <div style="margin-top:auto">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:4px;margin-bottom:4px">
        <span style="font-size:11.5px;font-weight:800;color:#334155">📷 正面人脸核验</span>
        <button type="button" onclick="window.__cycleCamera()" title="切换摄像头" style="width:auto;margin:0;padding:2px 7px;border-radius:999px;background:#eff6ff;color:#1d4ed8;font-size:10.5px;font-weight:800">🔄 换镜头</button>
      </div>
      <select id="camDeviceSel" onchange="window.__onCamDeviceChange()" style="display:none;width:100%;margin-bottom:5px;padding:4px 6px;border-radius:8px;border:1px solid #cbd5e1;font-size:11px;font-weight:700;background:#fff;color:#1e293b"></select>
      <div style="position:relative;width:100%">
        <video id="vid" class="cam" autoplay playsinline muted></video>
        <canvas id="vidOverlay" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none;border-radius:14px"></canvas>
      </div>
      <div id="faceMsg" style="font-size:11px;color:#64748b;margin-bottom:6px;line-height:1.45;min-height:28px">先选名字再核验（需本人正视镜头，背影/空画面无法通过）</div>
      <button class="b-orange" id="btnFace" style="padding:8px 10px;font-size:12.5px;margin-top:4px">📷 开始正面人脸核验</button>
      <div class="redeem-grid" style="grid-template-columns:1fr;gap:5px;margin-top:6px">
        <button class="b-gray" id="btnRedeem" style="margin:0;padding:7px 6px;font-size:11.5px;background:#eff6ff;color:#1d4ed8;border:1px solid #bfdbfe">🪙 10分换20分钟</button>
        <button class="b-gray" id="btnRedeem40" style="margin:0;padding:7px 6px;font-size:11.5px;background:#f5f3ff;color:#6d28d9;border:1px solid #ddd6fe">🪙 20分换40分钟</button>
      </div>
    </div>
  </div>
  <div class="card" style="padding:20px 24px;justify-content:flex-start;overflow-y:auto" id="quizStageCard">
    <div id="quizLockedMask" style="text-align:center;padding:8px 12px;max-width:920px;width:100%;margin:auto">
      <div style="font-size:44px;margin-bottom:4px">🎯</div>
      <h2 style="margin:0 0 6px;font-size:26px;font-weight:900;color:#0f172a">智学中心 · 闯关答题与单元考试</h2>
      <p style="font-size:13.5px;color:#64748b;line-height:1.65;max-width:580px;margin:0 auto 14px">点击下方大按钮一键开始今日五科打卡（按年级自动出题），答对通关即放烟花开放电脑！</p>
      <div style="margin:0 auto 14px">
        <button type="button" onclick="window.__quickStartCheckin()" style="width:auto;margin:0;padding:13px 34px;border-radius:999px;background:linear-gradient(135deg,#2563eb,#4f46e5);color:#fff;font-size:16px;font-weight:900;box-shadow:0 12px 28px rgba(37,99,235,.32)">🚀 一键开始今日五科打卡（通关开放电脑）</button>
      </div>
      <div id="zxStreakBar" style="display:flex;justify-content:center;gap:6px;flex-wrap:wrap;margin:0 auto 14px"></div>
      <div class="zx-feat-4">
        ${remotePolicy.allow_wechat_checkin ? `<button type="button" onclick="window.__openAuthorizedApp('wechat_checkin')" style="margin:0;padding:16px 14px;border-radius:18px;background:#fff;color:#0f172a;border:1.5px solid #bbf7d0;box-shadow:0 8px 22px rgba(15,23,42,.06);display:flex;flex-direction:column;gap:6px;text-align:left">
          <div style="width:44px;height:44px;border-radius:13px;background:#dcfce7;display:flex;align-items:center;justify-content:center;font-size:22px">💬</div>
          <div style="font-size:15px;font-weight:900;color:#065f46">微信 / 小程序打卡</div>
          <div style="font-size:11.5px;color:#64748b;line-height:1.45;font-weight:600">不进桌面直达老师接龙 · 限时 ${remotePolicy.wechat_time_limit_min} 分钟</div>
          <div style="margin-top:auto;padding-top:6px;font-size:12px;font-weight:800;color:#059669">进入打卡 →</div>
        </button>` : ''}
        ${remotePolicy.allow_online_class ? `<button type="button" onclick="window.__openAuthorizedApp('online_class')" style="margin:0;padding:16px 14px;border-radius:18px;background:#fff;color:#0f172a;border:1.5px solid #bfdbfe;box-shadow:0 8px 22px rgba(15,23,42,.06);display:flex;flex-direction:column;gap:6px;text-align:left">
          <div style="width:44px;height:44px;border-radius:13px;background:#dbeafe;display:flex;align-items:center;justify-content:center;font-size:22px">🎓</div>
          <div style="font-size:15px;font-weight:900;color:#1e3a8a">网课专属沙盒</div>
          <div style="font-size:11.5px;color:#64748b;line-height:1.45;font-weight:600">仅放行钉钉/腾讯会议/希沃 · ${remotePolicy.online_class_time_limit_min} 分钟</div>
          <div style="margin-top:auto;padding-top:6px;font-size:12px;font-weight:800;color:#2563eb">进入网课 →</div>
        </button>` : ''}
        <button type="button" onclick="window.__guardFaceThen('今日作业清单', window.__openTasksModal)" style="margin:0;padding:16px 14px;border-radius:18px;background:#fff;color:#0f172a;border:1.5px solid #fde68a;box-shadow:0 8px 22px rgba(15,23,42,.06);display:flex;flex-direction:column;gap:6px;text-align:left">
          <div style="width:44px;height:44px;border-radius:13px;background:#fef3c7;display:flex;align-items:center;justify-content:center;font-size:22px">📋</div>
          <div style="font-size:15px;font-weight:900;color:#92400e">今日作业清单</div>
          <div style="font-size:11.5px;color:#64748b;line-height:1.45;font-weight:600">书面作业拍照/勾选完成即解锁电脑</div>
          <div style="margin-top:auto;padding-top:6px;font-size:12px;font-weight:800;color:#d97706">查看作业 →</div>
        </button>
        <button type="button" onclick="window.__guardFaceThen('番茄专注自习钟', window.__openPomoModal)" style="margin:0;padding:16px 14px;border-radius:18px;background:#fff;color:#0f172a;border:1.5px solid #fbcfe8;box-shadow:0 8px 22px rgba(15,23,42,.06);display:flex;flex-direction:column;gap:6px;text-align:left">
          <div style="width:44px;height:44px;border-radius:13px;background:#fce7f3;display:flex;align-items:center;justify-content:center;font-size:22px">🍅</div>
          <div style="font-size:15px;font-weight:900;color:#9d174d">番茄专注自习钟</div>
          <div style="font-size:11.5px;color:#64748b;line-height:1.45;font-weight:600">写作业专注倒计时 + 白噪音赢积分</div>
          <div style="margin-top:auto;padding-top:6px;font-size:12px;font-weight:800;color:#db2777">开始专注 →</div>
        </button>
      </div>
      <div id="zxAuthAppsPanel" style="display:block;background:#fff;border:1.5px solid #e2e8f0;border-radius:20px;padding:16px 18px;margin:0 auto;box-shadow:0 10px 28px rgba(15,23,42,.06)">
        <div style="font-size:13px;font-weight:900;color:#1e293b;margin-bottom:12px;text-align:left">✨ 家长授权限时专区（自动实时同步家长后台授权 · 刷脸核验后进入 · 超时自动锁回）</div>
        <div id="zxAuthAppsGrid" style="display:grid;grid-template-columns:repeat(auto-fill,minmax(152px,1fr));gap:11px">
          ${remotePolicy.allow_learning !== false ? `<button type="button" onclick="window.__openAuthorizedApp('lockquiz')" style="margin:0;padding:13px 10px;border-radius:16px;background:linear-gradient(180deg,#eef2ff,#e0e7ff);color:#3730a3;border:1.5px solid #a5b4fc;display:flex;flex-direction:column;align-items:center;gap:5px"><div style="font-size:28px">📖</div><div style="font-size:13.5px;font-weight:900">智能学习中心 & 电子书</div><div style="font-size:10.5px;font-weight:800;padding:2px 9px;border-radius:999px;background:rgba(79,70,229,.15)">打卡·错题·电子书 →</div></button>` : ''}
          ${remotePolicy.allow_duolingo ? `<button type="button" onclick="window.__openAuthorizedApp('duolingo')" style="margin:0;padding:13px 10px;border-radius:16px;background:linear-gradient(180deg,#f0fdf4,#d7ffb8);color:#378300;border:2px solid #58cc02;display:flex;flex-direction:column;align-items:center;gap:5px;box-shadow:0 4px 0 #46a302"><div style="width:34px;height:34px;border-radius:10px;background:#ddf4ff;display:flex;align-items:center;justify-content:center"><svg viewBox="0 0 120 120" width="28" height="28"><path d="M26 54 C24 28 40 17 55 24 Q60 27 65 24 C80 17 96 28 94 54 C95 85 80 102 60 102 C40 102 25 85 26 54 Z" fill="#58cc02"/><ellipse cx="44" cy="49" rx="14" ry="15" fill="#fff"/><ellipse cx="76" cy="49" rx="14" ry="15" fill="#fff"/><ellipse cx="46" cy="46" rx="8.5" ry="10" fill="#1e3a42"/><ellipse cx="74" cy="46" rx="8.5" ry="10" fill="#1e3a42"/><circle cx="49" cy="42" r="3" fill="#fff"/><circle cx="77" cy="42" r="3" fill="#fff"/><path d="M51 62 Q60 54 69 62 Q65 74 60 75 Q55 74 51 62 Z" fill="#ffb020"/></svg></div><div style="font-size:13.5px;font-weight:900">知序多邻国英语</div><div style="font-size:10.5px;font-weight:800;padding:2px 9px;border-radius:999px;background:rgba(88,204,2,.20)">闯关·口语·考试 →</div></button>` : ''}
          ${remotePolicy.allow_science_lab ? `<button type="button" onclick="window.__openAuthorizedApp('science_lab')" style="margin:0;padding:13px 10px;border-radius:16px;background:linear-gradient(180deg,#f0f9ff,#dbeafe);color:#0369a1;border:1.5px solid #7dd3fc;display:flex;flex-direction:column;align-items:center;gap:5px"><div style="font-size:28px">🧪</div><div style="font-size:13.5px;font-weight:900">3D 科学实验台</div><div style="font-size:10.5px;font-weight:800;padding:2px 9px;border-radius:999px;background:rgba(14,165,233,.18)">百拼·冰壶·STEM →</div></button>` : ''}
          ${remotePolicy.allow_pets ? `<button type="button" onclick="window.__openAuthorizedApp('pets')" style="margin:0;padding:13px 10px;border-radius:16px;background:linear-gradient(180deg,#fffbeb,#fef3c7);color:#92400e;border:1.5px solid #fcd34d;display:flex;flex-direction:column;align-items:center;gap:5px"><div style="font-size:28px">🐾</div><div style="font-size:13.5px;font-weight:900">AI 萌宠乐园</div><div style="font-size:10.5px;font-weight:700;padding:2px 9px;border-radius:999px;background:rgba(245,158,11,.18)">限时 ${remotePolicy.pet_time_limit_min} 分钟 →</div></button>` : ''}
          ${remotePolicy.allow_quiet_book ? `<button type="button" onclick="window.__openAuthorizedApp('quiet_book')" style="margin:0;padding:13px 10px;border-radius:16px;background:linear-gradient(180deg,#fdf2f8,#fce7f3);color:#9d174d;border:1.5px solid #f9a8d4;display:flex;flex-direction:column;align-items:center;gap:5px"><div style="font-size:28px">📚</div><div style="font-size:13.5px;font-weight:900">3D 立体安静书</div><div style="font-size:10.5px;font-weight:700;padding:2px 9px;border-radius:999px;background:rgba(236,72,153,.15)">限时 ${remotePolicy.pet_time_limit_min} 分钟 →</div></button>` : ''}
          ${remotePolicy.allow_perler_beads ? `<button type="button" onclick="window.__openAuthorizedApp('perler_beads')" style="margin:0;padding:13px 10px;border-radius:16px;background:linear-gradient(180deg,#fff7ed,#ffedd5);color:#c2410c;border:1.5px solid #fdba74;display:flex;flex-direction:column;align-items:center;gap:5px"><div style="font-size:28px">🧩</div><div style="font-size:13.5px;font-weight:900">3D 立体拼豆</div><div style="font-size:10.5px;font-weight:700;padding:2px 9px;border-radius:999px;background:rgba(249,115,22,.16)">限时 ${remotePolicy.pet_time_limit_min} 分钟 →</div></button>` : ''}
          ${remotePolicy.allow_beatbox ? `<button type="button" onclick="window.__openAuthorizedApp('beatbox')" style="margin:0;padding:13px 10px;border-radius:16px;background:linear-gradient(180deg,#f5f3ff,#ede9fe);color:#6d28d9;border:1.5px solid #c4b5fd;display:flex;flex-direction:column;align-items:center;gap:5px"><div style="font-size:28px">🎵</div><div style="font-size:13.5px;font-weight:900">萌宠节奏盒子</div><div style="font-size:10.5px;font-weight:700;padding:2px 9px;border-radius:999px;background:rgba(139,92,246,.16)">限时 ${remotePolicy.pet_time_limit_min} 分钟 →</div></button>` : ''}
          ${remotePolicy.allow_guka_squishy ? `<button type="button" onclick="window.__openAuthorizedApp('guka_squishy')" style="margin:0;padding:13px 10px;border-radius:16px;background:linear-gradient(180deg,#fdf2f8,#fce7f3);color:#be185d;border:1.5px solid #f472b6;display:flex;flex-direction:column;align-items:center;gap:5px"><div style="font-size:28px">🍡</div><div style="font-size:13.5px;font-weight:900">咕卡与捏捏乐</div><div style="font-size:10.5px;font-weight:700;padding:2px 9px;border-radius:999px;background:rgba(236,72,153,.16)">限时 ${remotePolicy.pet_time_limit_min} 分钟 →</div></button>` : ''}
          ${remotePolicy.allow_story_book ? `<button type="button" onclick="window.__openAuthorizedApp('story_book')" style="margin:0;padding:13px 10px;border-radius:16px;background:linear-gradient(180deg,#eef2ff,#e0e7ff);color:#4338ca;border:1.5px solid #a5b4fc;display:flex;flex-direction:column;align-items:center;gap:5px"><div style="font-size:28px">📖</div><div style="font-size:13.5px;font-weight:900">AI 魔法绘本</div><div style="font-size:10.5px;font-weight:700;padding:2px 9px;border-radius:999px;background:rgba(99,102,241,.16)">限时 ${remotePolicy.pet_time_limit_min} 分钟 →</div></button>` : ''}
          ${remotePolicy.allow_dream_town ? `<button type="button" onclick="window.__openAuthorizedApp('dream_town')" style="margin:0;padding:13px 10px;border-radius:16px;background:linear-gradient(180deg,#fefce8,#fef08a);color:#a16207;border:1.5px solid #facc15;display:flex;flex-direction:column;align-items:center;gap:5px"><div style="font-size:28px">🏪</div><div style="font-size:13.5px;font-weight:900">梦想小镇财商</div><div style="font-size:10.5px;font-weight:700;padding:2px 9px;border-radius:999px;background:rgba(234,179,8,.20)">限时 ${remotePolicy.pet_time_limit_min} 分钟 →</div></button>` : ''}
          ${remotePolicy.allow_ai_apps ? `<button type="button" onclick="window.__openAuthorizedApp('ai_apps')" style="margin:0;padding:13px 10px;border-radius:16px;background:linear-gradient(180deg,#eff6ff,#dbeafe);color:#1e40af;border:1.5px solid #93c5fd;display:flex;flex-direction:column;align-items:center;gap:5px"><div style="font-size:28px">🚀</div><div style="font-size:13.5px;font-weight:900">AI 教师应用广场</div><div style="font-size:10.5px;font-weight:700;padding:2px 9px;border-radius:999px;background:rgba(37,99,235,.15)">限时 ${remotePolicy.ai_apps_time_limit_min} 分钟 →</div></button>` : ''}
          ${remotePolicy.xiaodou_enabled ? `<button type="button" onclick="window.__openAuthorizedApp('xiaodou')" style="margin:0;padding:13px 10px;border-radius:16px;background:linear-gradient(180deg,#ecfdf5,#d1fae5);color:#065f46;border:1.5px solid #6ee7b7;display:flex;flex-direction:column;align-items:center;gap:5px"><div style="font-size:28px">🎙</div><div style="font-size:13.5px;font-weight:900">知序小豆辅导</div><div style="font-size:10.5px;font-weight:700;padding:2px 9px;border-radius:999px;background:rgba(16,185,129,.18)">限时 ${remotePolicy.xiaodou_time_limit_min} 分钟 →</div></button>` : ''}
        </div>
      </div>
    </div>
    <div id="quizPlayBox" style="display:none;flex-direction:column;height:100%">
      <div style="height:8px;border-radius:999px;background:#e2e8f0;overflow:hidden;margin-bottom:10px"><div id="qProgBar" style="width:0%;height:100%;background:linear-gradient(90deg,#2563eb,#10b981);transition:width .35s ease"></div></div>
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;padding-bottom:10px;border-bottom:1px solid #efe9dc;gap:8px;flex-wrap:wrap">
        <div><strong id="qStuBadge" style="font-size:16px;color:#1d4ed8"></strong> <span id="qProgText" style="font-size:13px;color:#64748b;margin-left:8px"></span> <span id="qComboTag" style="display:none;margin-left:8px;background:linear-gradient(135deg,#f59e0b,#ef4444);color:#fff;padding:2px 10px;border-radius:999px;font-size:11.5px;font-weight:900">🔥 2连对</span></div>
        <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
          <span id="qReviewTag" style="display:none;background:#fee2e2;color:#b91c1c;padding:4px 10px;border-radius:999px;font-size:11.5px;font-weight:800">🔁 错题重练</span>
          <span id="qSubTag" style="background:#eff6ff;color:#1d4ed8;padding:4px 12px;border-radius:999px;font-size:12px;font-weight:800">数学</span>
          <button type="button" id="btnReadAloud" onclick="window.__startReadAloudQuiz()" style="width:auto;margin:0;padding:5px 11px;border-radius:999px;background:#ecfdf5;color:#047857;border:1px solid #6ee7b7;font-size:12px">🎤 语音朗读闯关</button>
          <button type="button" id="btnUnitExam" onclick="window.__openUnitExamModal()" style="width:auto;margin:0;padding:5px 11px;border-radius:999px;background:#eef2ff;color:#4338ca;border:1px solid #c7d2fe;font-size:12px">📝 单元/期中/期末考</button>
          <button type="button" id="btnWrongBook" onclick="window.__openWrongBook()" style="width:auto;margin:0;padding:5px 11px;border-radius:999px;background:#fef2f2;color:#b91c1c;border:1px solid #fecaca;font-size:12px">📕 错题汇总</button>
          <button type="button" onclick="window.__restartQuiz()" style="width:auto;margin:0;padding:5px 11px;border-radius:999px;background:#fef3c7;color:#b45309;font-size:12px">↻ 重新出题</button>
          <button type="button" onclick="window.__returnToLockHome()" style="width:auto;margin:0;padding:5px 11px;border-radius:999px;background:#f1f5f9;color:#334155;font-size:12px">↩ 返回重选</button>
        </div>
      </div>
      <div id="qQuestionText" style="font-size:23px;font-weight:900;color:#0f172a;padding:18px 18px;background:#fff;border:1.5px solid #e2e8f0;border-radius:18px;margin-bottom:12px;line-height:1.5"></div>
      <div id="qAudioBar" style="display:none;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:12px;padding:10px 14px;border-radius:14px;background:#eff6ff;border:1px solid #bfdbfe">
        <span style="font-size:13px;font-weight:800;color:#1e40af">🎧 可爱童声听写：</span>
        <button type="button" onclick="window.__playDictation(1.0)" style="width:auto;margin:0;padding:7px 14px;border-radius:999px;background:#2563eb;color:#fff;font-size:12.5px">🔊 重复听（正常）</button>
        <button type="button" onclick="window.__playDictation(0.65)" style="width:auto;margin:0;padding:7px 14px;border-radius:999px;background:#0891b2;color:#fff;font-size:12.5px">🐢 放慢听（慢速清晰）</button>
      </div>
      <div id="qReadBar" style="display:none;flex-direction:column;gap:10px;margin-bottom:12px;padding:14px 16px;border-radius:16px;background:linear-gradient(135deg,#f0fdf4,#ecfeff);border:1.5px solid #6ee7b7">
        <div id="qReadPhonetic" style="font-size:15px;font-weight:800;color:#0369a1;letter-spacing:.5px"></div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
          <button type="button" onclick="window.__playReadDemo(1.0)" style="width:auto;margin:0;padding:8px 15px;border-radius:999px;background:#2563eb;color:#fff;font-size:13px">🔊 可爱老师示范读</button>
          <button type="button" onclick="window.__playReadDemo(0.65)" style="width:auto;margin:0;padding:8px 15px;border-radius:999px;background:#0891b2;color:#fff;font-size:13px">🐢 慢速逐字教读</button>
          <button type="button" id="btnReadMic" onclick="window.__doReadAloudMic()" style="width:auto;margin:0;padding:9px 20px;border-radius:999px;background:linear-gradient(135deg,#059669,#10b981);color:#fff;font-size:13.5px;box-shadow:0 6px 16px rgba(16,185,129,.28)">🎤 按下开始朗读（AI 判准）</button>
        </div>
        <div id="qReadCoachBox" style="display:none;padding:10px 13px;border-radius:12px;background:#fff7ed;border:1.5px dashed #f97316;color:#9a3412;font-size:13.5px;line-height:1.65;font-weight:800"></div>
      </div>
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:10px;flex-wrap:wrap">
        <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
          <button type="button" id="btnShowHint" onclick="window.__toggleHintBox()" style="width:auto;margin:0;padding:6px 14px;border-radius:999px;background:#fffbeb;color:#b45309;border:1px solid #fcd34d;font-size:12.5px">💡 没思路？看引导提示</button>
          <button type="button" id="btnScratchpad" onclick="window.__toggleScratchpad()" style="width:auto;margin:0;padding:6px 14px;border-radius:999px;background:#eff6ff;color:#1d4ed8;border:1px solid #93c5fd;font-size:12.5px">✏️ 电子草稿纸</button>
        </div>
        <span id="qGuardPill" style="padding:4px 11px;border-radius:999px;background:#f0fdf4;color:#15803d;border:1px solid #bbf7d0;font-size:12px;font-weight:800">🛡️ 认真读题模式</span>
      </div>
      <div id="qHintBox" style="display:none;margin-bottom:12px;padding:11px 14px;border-radius:14px;background:#fffbeb;border:1.5px dashed #f59e0b;color:#92400e;font-size:13.5px;line-height:1.65;font-weight:700"></div>
      <div id="qOptsGrid" style="display:grid;grid-template-columns:1fr 1fr;gap:12px"></div>
      <div id="qNextWrap" style="display:none;margin-top:12px;text-align:center">
        <button type="button" id="btnNextAfterWrong" onclick="window.__advanceAfterWrong()" style="width:auto;margin:0;padding:10px 26px;border-radius:999px;background:linear-gradient(135deg,#2563eb,#4f46e5);color:#fff;font-size:14.5px;font-weight:900;box-shadow:0 8px 18px rgba(37,99,235,.28)">✅ 我看懂解析了，继续下一题 →</button>
      </div>
      <div id="qFeedback" style="margin-top:14px;font-size:14px;font-weight:800;min-height:24px;text-align:center"></div>
    </div>
  </div>
</div>
<!-- 电子草稿纸 / 竖式演算板弹窗 -->
<div id="zxScratchModal" style="display:none;position:fixed;inset:0;z-index:9980;background:rgba(15,23,42,.52);backdrop-filter:blur(4px);align-items:center;justify-content:center;padding:16px">
  <div style="width:min(760px,96vw);background:#fffdf7;border-radius:24px;border:2px solid #cbd5e1;padding:16px;box-shadow:0 24px 60px rgba(15,23,42,.35)">
    <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:10px;flex-wrap:wrap">
      <strong style="font-size:15.5px;color:#1e293b">✏️ 电子草稿纸（列竖式 / 验算专用）</strong>
      <div style="display:flex;align-items:center;gap:6px">
        <button type="button" onclick="window.__scratchColor('#1d4ed8')" style="width:26px;height:26px;margin:0;padding:0;border-radius:50%;background:#1d4ed8;border:2px solid #fff;box-shadow:0 0 0 1.5px #94a3b8" title="蓝笔"></button>
        <button type="button" onclick="window.__scratchColor('#dc2626')" style="width:26px;height:26px;margin:0;padding:0;border-radius:50%;background:#dc2626;border:2px solid #fff;box-shadow:0 0 0 1.5px #94a3b8" title="红笔"></button>
        <button type="button" onclick="window.__scratchColor('#0f172a')" style="width:26px;height:26px;margin:0;padding:0;border-radius:50%;background:#0f172a;border:2px solid #fff;box-shadow:0 0 0 1.5px #94a3b8" title="黑笔"></button>
        <button type="button" onclick="window.__scratchClear()" style="width:auto;margin:0;padding:5px 12px;border-radius:999px;background:#fef3c7;color:#92400e;font-size:12px">🧹 清空</button>
        <button type="button" onclick="window.__toggleScratchpad(false)" style="width:auto;margin:0;padding:5px 12px;border-radius:999px;background:#e2e8f0;color:#334155;font-size:12px">✕ 收起</button>
      </div>
    </div>
    <canvas id="zxScratchCanvas" width="720" height="360" style="width:100%;height:340px;background:#fff;background-image:linear-gradient(#f1f5f9 1px,transparent 1px),linear-gradient(90deg,#f1f5f9 1px,transparent 1px);background-size:24px 24px;border:1.5px solid #cbd5e1;border-radius:14px;cursor:crosshair;touch-action:none;display:block"></canvas>
  </div>
</div>
<!-- 单元测 / 期中 / 期末考试选择弹窗 -->
<div id="zxExamModal" style="display:none;position:fixed;inset:0;z-index:9997;background:rgba(15,23,42,.72);align-items:center;justify-content:center;padding:18px">
  <div style="width:min(620px,94vw);background:#fff;border-radius:24px;padding:22px;box-shadow:0 24px 60px rgba(0,0,0,.4)">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">
      <h3 style="margin:0;font-size:18px;font-weight:900">📝 单元考试 / 期中考试 / 期末考试</h3>
      <button type="button" onclick="document.getElementById('zxExamModal').style.display='none'" style="width:auto;margin:0;padding:6px 14px;border-radius:999px;background:#f1f5f9;color:#334155;font-size:12.5px">关闭</button>
    </div>
    <div style="font-size:12.5px;color:#64748b;margin-bottom:12px">自动严格匹配当前同学的年级，考完自动批改，答错的题目自动加入错题本下次重练！</div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:14px">
      <div>
        <div style="font-size:12px;font-weight:800;color:#334155;margin-bottom:4px">考试范围</div>
        <select id="zxExamTypeSel" style="width:100%;padding:9px 10px;border-radius:12px;border:1.5px solid #cbd5e1;font-size:13.5px;font-weight:700">
          <option value="unit1">第 1 单元测试</option>
          <option value="unit2">第 2 单元测试</option>
          <option value="unit3">第 3 单元测试</option>
          <option value="unit4">第 4 单元测试</option>
          <option value="unit5">第 5 单元测试</option>
          <option value="unit6">第 6 单元测试</option>
          <option value="unit7">第 7 单元测试</option>
          <option value="unit8">第 8 单元测试</option>
          <option value="midterm">📘 期中综合考试（1–4单元）</option>
          <option value="final">🏆 期末模拟大考（全册综合）</option>
        </select>
      </div>
      <div>
        <div style="font-size:12px;font-weight:800;color:#334155;margin-bottom:4px">考试学科</div>
        <select id="zxExamSubSel" style="width:100%;padding:9px 10px;border-radius:12px;border:1.5px solid #cbd5e1;font-size:13.5px;font-weight:700">
          <option value="全科综合">全科综合</option>
          <option value="数学">数学</option>
          <option value="语文">语文</option>
          <option value="英语">英语</option>
          <option value="地理">地理</option>
          <option value="科学">科学</option>
        </select>
      </div>
    </div>
    <button type="button" onclick="window.__startUnitExam()" style="width:100%;margin:0;padding:12px;border-radius:14px;background:linear-gradient(135deg,#4f46e5,#2563eb);color:#fff;font-size:15px;font-weight:900">🚀 立即开始本场考试</button>
  </div>
</div>
<!-- 错题汇总本弹窗 -->
<div id="zxWrongModal" style="display:none;position:fixed;inset:0;z-index:9997;background:rgba(15,23,42,.72);align-items:center;justify-content:center;padding:18px">
  <div style="width:min(660px,94vw);max-height:82vh;background:#fff;border-radius:24px;padding:22px;display:flex;flex-direction:column;box-shadow:0 24px 60px rgba(0,0,0,.4)">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
      <h3 style="margin:0;font-size:18px;font-weight:900">📕 我的错题汇总本（答错的题下次自动重出）</h3>
      <div style="display:flex;gap:8px">
        <button type="button" onclick="window.__practiceWrongOnly()" style="width:auto;margin:0;padding:6px 14px;border-radius:999px;background:#2563eb;color:#fff;font-size:12.5px">🎯 专练错题</button>
        <button type="button" onclick="document.getElementById('zxWrongModal').style.display='none'" style="width:auto;margin:0;padding:6px 14px;border-radius:999px;background:#f1f5f9;color:#334155;font-size:12.5px">关闭</button>
      </div>
    </div>
    <div id="zxWrongList" style="overflow-y:auto;flex:1;display:flex;flex-direction:column;gap:10px;padding-right:4px"></div>
  </div>
</div>
<!-- 全功能触屏软键盘（支持 拼音 / 英语大小写 / 数字与符号，自动跟随任意输入框，z-index 高于所有弹窗） -->
<div id="zxVkb" style="display:none;position:fixed;left:50%;bottom:12px;transform:translateX(-50%);z-index:10050;width:min(760px,96vw);background:rgba(15,23,42,.97);padding:12px 14px 14px;border-radius:20px;box-shadow:0 20px 50px rgba(0,0,0,.55);border:1.5px solid rgba(148,163,184,.35);user-select:none">
  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px">
    <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap">
      <span style="color:#94a3b8;font-size:12px;font-weight:800">⌨ 全功能软键盘</span>
      <button type="button" id="zxVkbModePy" onmousedown="event.preventDefault()" onclick="window.__vkbSetMode('py')" style="width:auto;margin:0;padding:4px 12px;border-radius:999px;background:#2563eb;color:#fff;font-size:12px">🀄 拼音</button>
      <button type="button" id="zxVkbModeEn" onmousedown="event.preventDefault()" onclick="window.__vkbSetMode('en')" style="width:auto;margin:0;padding:4px 12px;border-radius:999px;background:#334155;color:#e2e8f0;font-size:12px">🔤 英语(abc/ABC)</button>
      <button type="button" id="zxVkbModeNum" onmousedown="event.preventDefault()" onclick="window.__vkbSetMode('num')" style="width:auto;margin:0;padding:4px 12px;border-radius:999px;background:#334155;color:#e2e8f0;font-size:12px">🔢 数字/符号</button>
    </div>
    <button type="button" onmousedown="event.preventDefault()" onclick="window.__toggleVkb(false)" style="width:auto;margin:0;padding:4px 12px;background:#475569;color:#fff;font-size:12px;border-radius:999px">✕ 收起</button>
  </div>
  <div id="zxVkbPyBar" style="display:none;align-items:center;gap:6px;background:#1e293b;border:1px solid #334155;border-radius:12px;padding:6px 10px;margin-bottom:8px;min-height:38px;overflow-x:auto">
    <span id="zxVkbPyBuf" style="color:#38bdf8;font-weight:900;font-size:14px;padding-right:8px;border-right:1px solid #334155;white-space:nowrap"></span>
    <div id="zxVkbPyCands" style="display:flex;gap:5px;flex-wrap:nowrap;align-items:center"></div>
  </div>
  <div id="zxVkbKeys" style="display:flex;flex-direction:column;gap:6px"></div>
</div>
<!-- 隐形家长解锁弹窗（仅连点左上角 Logo 5 次或按 Ctrl+Alt+Shift+P 唤出，孩子界面完全隐藏） -->
<div id="zxQrModal" style="display:none;position:fixed;inset:0;z-index:9998;background:rgba(15,23,42,.78);align-items:center;justify-content:center;padding:18px">
  <div style="width:min(420px,92vw);background:#fff;border-radius:24px;padding:22px 24px;text-align:center;box-shadow:0 24px 60px rgba(0,0,0,.45)">
    <h3 style="margin:0 0 6px;font-size:18px;font-weight:900">🔐 家长隐形解锁通道</h3>
    <div id="zxQrHint" style="font-size:12.5px;color:#64748b;margin-bottom:10px">家长用手机微信/知序 APP 扫描下方二维码，点击确认即可 2 秒内自动解锁！</div>
    <div id="zxQrBoxWrap" onclick="const im=document.getElementById('zxQrImg');const z=im.dataset.zoom==='1';im.dataset.zoom=z?'0':'1';im.style.width=z?'230px':'min(420px,74vmin)';im.style.height=z?'230px':'min(420px,74vmin)';" title="点击放大 / 缩小二维码" style="background:#f8fafc;border:1.5px solid #e2e8f0;border-radius:18px;padding:12px;display:inline-block;margin-bottom:10px;cursor:zoom-in">
      <img id="zxQrImg" src="" alt="家长扫码解锁" style="width:230px;height:230px;object-fit:contain;display:block;image-rendering:pixelated;transition:width .2s,height .2s">
      <div style="font-size:11.5px;color:#2563eb;font-weight:800;margin-top:6px">🔍 点击二维码可放大 / 缩小</div>
    </div>
    <div class="pin-row" style="margin-top:4px;padding-top:12px;border-top:1px dashed #e2e8f0">
      <input id="pinInp" type="password" placeholder="请输入家长安全密码" onfocus="window.__toggleVkb(true)" onkeydown="if(event.key==='Enter')document.getElementById('btnPin').click()">
      <button class="b-gray" style="width:auto;margin:0;padding:9px 14px;background:#1e293b;color:#fff" id="btnPin">密码解锁</button>
    </div>
    <div style="margin-top:12px"><button type="button" onclick="window.__closeQrUnlock()" style="width:auto;margin:0;padding:8px 24px;border-radius:999px;background:#f1f5f9;color:#334155">关闭</button></div>
  </div>
</div>
<!-- 今日作业清单拍照打卡弹窗 -->
<div id="zxTasksModal" style="display:none;position:fixed;inset:0;z-index:10006;background:rgba(15,23,42,.75);align-items:center;justify-content:center;padding:18px">
  <div style="width:min(660px,95vw);max-height:84vh;background:#fffdf9;border-radius:24px;padding:20px 22px;display:flex;flex-direction:column;box-shadow:0 24px 64px rgba(0,0,0,.45)">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
      <strong style="font-size:18px;color:#0f172a">📋 今日作业清单（逐项拍照/勾选完成即解锁）</strong>
      <button type="button" onclick="document.getElementById('zxTasksModal').style.display='none'" style="width:auto;margin:0;padding:6px 14px;border-radius:999px;background:#f1f5f9;color:#334155;font-size:12.5px">✕ 关闭</button>
    </div>
    <div style="font-size:12.5px;color:#64748b;margin-bottom:10px">点击「📸 拍照完成」自动用摄像头拍下书面作业传给家长审阅，全部完成后自动放烟花解锁电脑！</div>
    <div id="zxTasksList" style="overflow-y:auto;flex:1;display:flex;flex-direction:column;gap:9px"></div>
  </div>
</div>
<!-- 番茄专注自习钟弹窗 -->
<div id="zxPomoModal" style="display:none;position:fixed;inset:0;z-index:10006;background:rgba(15,23,42,.78);align-items:center;justify-content:center;padding:18px">
  <div style="width:min(440px,94vw);background:#fffdf9;border-radius:26px;padding:24px;text-align:center;box-shadow:0 24px 64px rgba(0,0,0,.45)">
    <div style="font-size:42px;margin-bottom:4px">🍅</div>
    <h3 style="margin:0 0 6px;font-size:20px;font-weight:900">番茄专注自习钟</h3>
    <div style="font-size:12.5px;color:#64748b;margin-bottom:12px">写书面作业时开启专注倒计时，坚持完成奖励 +10 积分 & 宠物玩具！</div>
    <div id="zxPomoClock" style="font-size:56px;font-weight:900;color:#e11d48;font-variant-numeric:tabular-nums;margin:8px 0 14px">25:00</div>
    <div style="display:flex;justify-content:center;gap:8px;margin-bottom:12px;flex-wrap:wrap">
      <button type="button" onclick="window.__startPomo(15)" style="width:auto;margin:0;padding:8px 16px;border-radius:999px;background:#f59e0b;color:#fff;font-size:13px">▶ 15 分钟专注</button>
      <button type="button" onclick="window.__startPomo(25)" style="width:auto;margin:0;padding:8px 16px;border-radius:999px;background:#e11d48;color:#fff;font-size:13px">▶ 25 分钟专注</button>
      <button type="button" id="zxPomoNoiseBtn" onclick="window.__togglePomoNoise()" style="width:auto;margin:0;padding:8px 14px;border-radius:999px;background:#f1f5f9;color:#334155;font-size:12.5px">🌧 白噪音：关</button>
    </div>
    <div><button type="button" onclick="window.__closePomoModal()" style="width:auto;margin:0;padding:7px 22px;border-radius:999px;background:#f1f5f9;color:#334155;font-size:12.5px">收起返回</button></div>
  </div>
</div>
<!-- 锁屏内置：中英双语使用手册 & 语音英语跟读弹窗（不离锁屏、孩子随时看怎么玩） -->
<div id="zxManualModal" style="display:none;position:fixed;inset:0;z-index:10005;background:rgba(15,23,42,.75);align-items:center;justify-content:center;padding:18px">
  <div style="width:min(760px,95vw);max-height:86vh;background:#fffdf9;border-radius:24px;padding:20px 22px;display:flex;flex-direction:column;box-shadow:0 24px 64px rgba(0,0,0,.45)">
    <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:12px;flex-wrap:wrap">
      <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap">
        <strong style="font-size:18px;color:#0f172a">📖 打卡助手双语手册 & 英语跟读</strong>
        <button type="button" id="zxManTabGuide" onclick="window.__switchManualTab('guide')" style="width:auto;margin:0;padding:5px 13px;border-radius:999px;background:#2563eb;color:#fff;font-size:12.5px">🎮 怎么玩（中英）</button>
        <button type="button" id="zxManTabRead" onclick="window.__switchManualTab('read')" style="width:auto;margin:0;padding:5px 13px;border-radius:999px;background:#f1f5f9;color:#334155;font-size:12.5px">🎙 语音英语跟读</button>
      </div>
      <button type="button" onclick="window.__closeManualModal()" style="width:auto;margin:0;padding:6px 14px;border-radius:999px;background:#f1f5f9;color:#334155;font-size:12.5px">✕ 关闭</button>
    </div>
    <div id="zxManGuidePane" style="overflow-y:auto;flex:1;display:flex;flex-direction:column;gap:10px;padding-right:4px">
      <div style="background:#eff6ff;border:1px solid #bfdbfe;border-radius:14px;padding:12px 14px;font-size:13px;line-height:1.7">
        <strong style="color:#1d4ed8">① 选名字 & 本人刷脸 / Select Name & Face Verify</strong><br>
        在左侧点击（或下拉选择）自己的名字，正视左下角摄像头完成本人核验（他人不能代替刷脸哦）。<br>
        <span style="color:#1e40af">Select your name on the left and look at the camera to verify your identity.</span>
      </div>
      <div style="background:#f0fdf4;border:1px solid #bbf7d0;border-radius:14px;padding:12px 14px;font-size:13px;line-height:1.7">
        <strong style="color:#15803d">② 闯关答题、单元考或微信打卡 / Quiz, Unit Exams & WeChat Check-in</strong><br>
        • 核验通过即刻按你的年级出题（数学/语文/英语/地理/科学），还可点「📝 单元/期中/期末考」挑战试卷。<br>
        • 不懂可以点「💡 思路提示」看引导，语/英听写可无限次点「🔊 重复听 / 🐢 放慢听」。<br>
        • 需要交老师微信接龙作业？点首页绿色「💬 微信/小程序老师打卡」刷脸即可直达，完成后点顶部「✅ 完成打卡并锁回」。<br>
        <span style="color:#166534">Complete grade-locked quizzes, unit exams, or WeChat check-in with Socratic hints & slow dictation!</span>
      </div>
      <div style="background:#fffbeb;border:1px solid #fde68a;border-radius:14px;padding:12px 14px;font-size:13px;line-height:1.7">
        <strong style="color:#b45309">③ 赢烟花、积分与宠物玩具 / Fireworks, Points & Pet Toys</strong><br>
        通关或打卡完成会绽放全屏庆祝烟花，获得积分和宠物玩具盲盒奖励，并自动开放电脑 20 分钟！点击「↩ 返回重选」还能刷脸进入家长授权的 AI 萌宠、应用广场与知序小豆。<br>
        <span style="color:#92400e">Pass to unlock fullscreen fireworks, bonus points, Pet Toy rewards, and 20 minutes of computer time!</span>
      </div>
    </div>
    <div id="zxManReadPane" style="display:none;overflow-y:auto;flex:1;flex-direction:column;gap:9px;padding-right:4px"></div>
  </div>
</div>
<!-- 全屏庆祝烟花画布 & 答题/打卡完成奖励弹窗 -->
<canvas id="zxFireworksCanvas" style="display:none;position:fixed;inset:0;z-index:10010;pointer-events:none;width:100vw;height:100vh"></canvas>
<div id="zxCelebrateModal" style="display:none;position:fixed;inset:0;z-index:10011;background:rgba(15,23,42,.55);align-items:center;justify-content:center;padding:18px">
  <div style="width:min(480px,92vw);background:linear-gradient(180deg,#ffffff,#fffbeb);border:2px solid #fde68a;border-radius:28px;padding:26px 24px;text-align:center;box-shadow:0 24px 64px rgba(0,0,0,.38)">
    <div id="zxCelIcon" style="font-size:58px;line-height:1.1;margin-bottom:8px">🎆</div>
    <h2 id="zxCelTitle" style="margin:0 0 8px;font-size:24px;font-weight:900;color:#0f172a">🎉 打卡完成！太棒啦！</h2>
    <p id="zxCelSub" style="margin:0 0 16px;font-size:14px;color:#475569;line-height:1.65;font-weight:700"></p>
    <div id="zxCelRewards" style="display:flex;justify-content:center;gap:10px;flex-wrap:wrap;margin-bottom:16px"></div>
    <button type="button" onclick="window.__closeCelebration()" style="width:auto;margin:0;padding:10px 28px;border-radius:999px;background:linear-gradient(135deg,#f59e0b,#ea580c);color:#fff;font-size:14px;font-weight:900">✨ 太开心啦！收下奖励</button>
  </div>
</div>
<!-- 家长管理 · 孩子档案 & 正面人脸录入 & 管理员免人脸测试面板 -->
<div id="zxParentHubModal" style="display:none;position:fixed;inset:0;z-index:10020;background:rgba(15,23,42,.72);align-items:center;justify-content:center;padding:16px">
  <div style="width:min(680px,95vw);max-height:90vh;overflow-y:auto;background:#fff;border-radius:24px;padding:22px 24px;box-shadow:0 28px 70px rgba(0,0,0,.45)">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">
      <strong style="font-size:18px;color:#0f172a">⚙ 家长管理 · 孩子姓名、人脸录入 &amp; 管理员测试通道</strong>
      <button type="button" onclick="window.__closeParentHub()" style="width:auto;margin:0;padding:6px 14px;border-radius:999px;background:#f1f5f9;color:#334155;font-size:12.5px">✕ 关闭</button>
    </div>
    <div id="zxHubPinGate" style="background:#f8fafc;border:1.5px solid #e2e8f0;border-radius:16px;padding:18px;text-align:center">
      <div style="font-size:14px;font-weight:800;color:#1e293b;margin-bottom:10px">🔐 请输入家长管理密码，或用手机/知序 APP 扫码进入（支持后台修改密码）</div>
      <div style="display:flex;gap:8px;max-width:360px;margin:0 auto">
        <input id="zxHubPinInp" type="password" placeholder="请输入家长管理密码" onfocus="window.__toggleVkb(true)" onkeydown="if(event.key==='Enter')window.__verifyHubPin()" style="flex:1;padding:10px 14px;border:1.5px solid #cbd5e1;border-radius:12px;font-size:15px;outline:none">
        <button type="button" onclick="window.__verifyHubPin()" style="width:auto;margin:0;padding:10px 20px;border-radius:12px;background:#2563eb;color:#fff;font-size:14px">验证进入</button>
      </div>
      <div id="zxHubPinErr" style="font-size:12px;color:#dc2626;margin-top:8px;min-height:16px"></div>
      <div style="margin-top:12px;padding-top:12px;border-top:1px dashed #cbd5e1;display:flex;flex-direction:column;align-items:center;gap:6px">
        <div style="font-size:12.5px;font-weight:800;color:#0369a1">📱 家长手机 / 知序 APP 扫一扫直接验证进入</div>
        <div style="background:#fff;padding:8px;border-radius:14px;border:1.5px solid #bae6fd;min-width:146px;min-height:146px;display:flex;align-items:center;justify-content:center">
          <img id="zxHubQrImg" src="" alt="家长扫码验证" style="width:136px;height:136px;object-fit:contain;display:none">
          <span id="zxHubQrHint" style="font-size:11.5px;color:#64748b">正在生成扫码二维码…</span>
        </div>
      </div>
    </div>
    <div id="zxHubBody" style="display:none">
      <!-- 管理员免人脸测试区 & 修改家长密码 -->
      <div style="background:linear-gradient(135deg,#fffbeb,#fef3c7);border:1.5px solid #fcd34d;border-radius:16px;padding:14px 16px;margin-bottom:14px">
        <div style="font-size:14px;font-weight:900;color:#92400e;margin-bottom:8px">🛠 管理员免人脸登入测试通道 &amp; 密码管理</div>
        <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center">
          <button type="button" onclick="window.__adminBypassOnce()" style="width:auto;margin:0;padding:9px 18px;border-radius:12px;background:#d97706;color:#fff;font-size:13px">⚡ 本次免人脸直接进入测试</button>
          <button type="button" id="zxHubBypassToggleBtn" onclick="window.__toggleAdminBypassPersist()" style="width:auto;margin:0;padding:9px 18px;border-radius:12px;background:#fff;color:#92400e;border:1.5px solid #f59e0b;font-size:13px">🔓 开启持续免刷脸测试模式</button>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-top:10px;padding-top:10px;border-top:1px dashed #fcd34d">
          <input id="zxHubNewPin" type="password" placeholder="设置新家长密码（4-20位，同步云端后台）" onfocus="window.__toggleVkb(true)" style="flex:1;min-width:180px;padding:7px 12px;border:1.5px solid #f59e0b;border-radius:10px;font-size:12.5px;outline:none;background:#fff">
          <button type="button" onclick="window.__hubChangePin()" style="width:auto;margin:0;padding:7px 14px;border-radius:10px;background:#0f172a;color:#fff;font-size:12.5px">🔑 更新密码</button>
        </div>
      </div>

      <!-- 添加/编辑孩子 -->
      <div style="background:#f8fafc;border:1.5px solid #e2e8f0;border-radius:16px;padding:14px 16px;margin-bottom:14px">
        <div style="font-size:14px;font-weight:900;color:#1e293b;margin-bottom:8px">🧒 添加或修改孩子姓名（将立即显示在锁屏左上角）</div>
        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <input id="zxHubChildName" placeholder="输入孩子真实姓名（如：小明）" style="flex:1;min-width:160px;padding:9px 12px;border:1.5px solid #cbd5e1;border-radius:10px;font-size:13.5px;outline:none">
          <select id="zxHubChildGrade" style="padding:9px 12px;border:1.5px solid #cbd5e1;border-radius:10px;font-size:13.5px;background:#fff">
            <option value="0">幼儿园</option><option value="1">1年级</option><option value="2">2年级</option>
            <option value="3" selected>3年级</option><option value="4">4年级</option><option value="5">5年级</option>
            <option value="6">6年级</option><option value="7">7年级</option><option value="8">8年级</option><option value="9">9年级</option>
          </select>
          <button type="button" onclick="window.__hubAddChild()" style="width:auto;margin:0;padding:9px 18px;border-radius:10px;background:#2563eb;color:#fff;font-size:13px">➕ 保存孩子</button>
        </div>
      </div>

      <!-- 孩子列表与现场人脸录入 -->
      <div style="background:#fff;border:1.5px solid #e2e8f0;border-radius:16px;padding:14px 16px;margin-bottom:14px">
        <div style="font-size:14px;font-weight:900;color:#1e293b;margin-bottom:8px">📷 孩子列表 &amp; 正面人脸档案录入</div>
        <div id="zxHubMemberList" style="display:flex;flex-direction:column;gap:8px"></div>
      </div>

      <!-- 现场人脸采集预览区 -->
      <div id="zxHubEnrollBox" style="display:none;background:#0f172a;color:#fff;border-radius:16px;padding:14px;text-align:center">
        <div id="zxHubEnrollTitle" style="font-size:14px;font-weight:900;margin-bottom:8px;color:#38bdf8">📷 正在为孩子录入正面人脸…</div>
        <div style="position:relative;width:320px;height:220px;margin:0 auto 10px;border-radius:14px;overflow:hidden;background:#020617">
          <video id="zxEnrollVid" autoplay playsinline muted style="width:100%;height:100%;object-fit:cover"></video>
          <canvas id="zxEnrollOverlay" style="position:absolute;inset:0;width:100%;height:100%;pointer-events:none"></canvas>
        </div>
        <div id="zxHubEnrollStatus" style="font-size:12.5px;color:#e2e8f0;margin-bottom:10px;min-height:20px">请让孩子正视摄像头，出现绿色人脸框后自动采集 3 帧…</div>
        <div style="display:flex;gap:8px;justify-content:center">
          <button type="button" onclick="window.__hubStopEnroll()" style="width:auto;margin:0;padding:7px 18px;border-radius:999px;background:#334155;color:#fff;font-size:12.5px">取消录入</button>
        </div>
      </div>
    </div>
  </div>
</div>
<!-- 未人脸核验拦截提示弹窗（点击中间任意应用先引导刷脸，避免孩子重复盲点） -->
<div id="zxNeedFaceModal" style="display:none;position:fixed;inset:0;z-index:10018;background:rgba(15,23,42,.62);backdrop-filter:blur(4px);align-items:center;justify-content:center;padding:16px">
  <div style="width:min(420px,92vw);background:#fff;border-radius:26px;padding:24px 26px;text-align:center;box-shadow:0 24px 60px rgba(0,0,0,.38);border:2px solid #fed7aa">
    <div style="font-size:48px;line-height:1.1;margin-bottom:8px">📷</div>
    <h3 style="margin:0 0 8px;font-size:19px;font-weight:900;color:#0f172a">请先完成正面人脸核验</h3>
    <p id="zxNeedFaceText" style="margin:0 0 18px;font-size:13.5px;color:#475569;line-height:1.65;font-weight:700">为了确认是本人学习并精准记录积分，请先在左侧选择你的名字并正视摄像头完成人脸核验，通过后将自动进入应用！</p>
    <div style="display:flex;gap:10px;justify-content:center">
      <button type="button" onclick="window.__confirmNeedFaceGo()" style="width:auto;margin:0;padding:10px 22px;border-radius:999px;background:linear-gradient(135deg,#f97316,#ea580c);color:#fff;font-size:14px;font-weight:900">📷 立即刷脸核验</button>
      <button type="button" onclick="document.getElementById('zxNeedFaceModal').style.display='none'" style="width:auto;margin:0;padding:10px 18px;border-radius:999px;background:#f1f5f9;color:#334155;font-size:13.5px;font-weight:800">知道了</button>
    </div>
  </div>
</div>
<!-- 两段式护眼省电休眠屏：5分钟小憩提示 → 累计7分钟自动纯黑屏+硬件息屏省电 -->
<div id="zxSleepOverlay" style="display:none;position:fixed;inset:0;z-index:10000;background:linear-gradient(155deg,#dbeafe 0%,#ede9fe 48%,#fef3c7 100%);color:#1e293b;align-items:center;justify-content:center;flex-direction:column;text-align:center;cursor:pointer;padding:24px;transition:background .6s ease" onclick="window.__wakeFromIdle()">
  <div id="zxSleepCard" style="max-width:520px;width:92%;background:rgba(255,255,255,.88);backdrop-filter:blur(16px);border:2px solid rgba(255,255,255,.95);border-radius:36px;padding:38px 32px;box-shadow:0 28px 64px rgba(59,130,246,.18)">
    <div style="font-size:62px;line-height:1.1;margin-bottom:10px">🌤️🐾</div>
    <div id="zxSleepClk" style="font-size:44px;font-weight:900;color:#2563eb;font-variant-numeric:tabular-nums;letter-spacing:2px;margin-bottom:8px">--:--:--</div>
    <div style="font-size:21px;font-weight:900;color:#0f172a;margin-bottom:8px">眼睛休息小憩时间 · 摄像头已安全休眠</div>
    <div id="zxSleepSub" style="font-size:13.5px;color:#64748b;line-height:1.7;margin-bottom:20px">已 5 分钟没有操作电脑，小豆已经帮你关掉摄像头保护隐私与视力啦～<br>再无操作 2 分钟将自动黑屏息屏节约用电！</div>
    <div style="display:inline-block;padding:11px 28px;border-radius:999px;background:linear-gradient(135deg,#38bdf8,#6366f1);color:#fff;font-size:14.5px;font-weight:900;box-shadow:0 10px 24px rgba(59,130,246,.32)">✨ 轻触屏幕任意位置唤醒继续打卡</div>
  </div>
</div>
<script>
const BASE_URL=${JSON.stringify(baseUrl)};
const DEV_KEY=${JSON.stringify(lockCfg.deviceKey || '')};
const REQUIRE_FACE=${requireFace ? 'true' : 'false'};
const EYE_SHIELD_ON=${eyeShieldOn ? 'true' : 'false'};
const PARENT_PIN=${JSON.stringify(String(lockCfg.parentPin || '8888'))};
let ADMIN_FACE_BYPASS=false;
let ALL_MEMBERS=[];
const tick=()=>{const ts=new Date().toLocaleTimeString('zh-CN',{hour12:false});const c1=document.getElementById('clk');if(c1)c1.textContent=ts;const c2=document.getElementById('zxSleepClk');if(c2)c2.textContent=ts;};
tick();setInterval(tick,1000);

${loadDesktopSrc('vkb.js')}

// 2. 两段式护眼省电：5 分钟无操作进入小憩护眼屏；累计 7 分钟自动纯黑屏 + 硬件息屏省电
let lastActivityTs=Date.now();
let isSleeping=false;
let isDeepBlackout=false;
let curStream=null;
function stopCamQuiet(){
  if(typeof _verifyLoopTimer!=='undefined' && _verifyLoopTimer){ clearInterval(_verifyLoopTimer); _verifyLoopTimer=null; }
  if(curStream){ try{ curStream.getTracks().forEach(t=>t.stop()); }catch(_){} curStream=null; }
  const v=document.getElementById('vid'); if(v) v.srcObject=null;
}
['mousemove','mousedown','keydown','touchstart','click'].forEach(ev=>window.addEventListener(ev,()=>{
  lastActivityTs=Date.now();
  if(isDeepBlackout){ window.__wakeFromIdle(); }
},true));
setInterval(()=>{
  const idleMs = Date.now() - lastActivityTs;
  const ov = document.getElementById('zxSleepOverlay');
  const card = document.getElementById('zxSleepCard');
  if(!isSleeping && idleMs >= 5*60*1000){
    isSleeping=true;
    isDeepBlackout=false;
    stopCamQuiet();
    if(ov){ ov.style.background='linear-gradient(155deg,#dbeafe 0%,#ede9fe 48%,#fef3c7 100%)'; ov.style.display='flex'; }
    if(card) card.style.display='block';
  } else if(isSleeping && !isDeepBlackout && idleMs >= 7*60*1000){
    isDeepBlackout=true;
    if(ov) ov.style.background='#000000';
    if(card) card.style.display='none';
    location.hash='#__zx_lock=sleep-monitor&_t='+Date.now();
  }
}, 5000);
window.__wakeFromIdle=()=>{
  isSleeping=false;
  isDeepBlackout=false;
  lastActivityTs=Date.now();
  const ov = document.getElementById('zxSleepOverlay');
  const card = document.getElementById('zxSleepCard');
  if(ov){ ov.style.background='linear-gradient(155deg,#dbeafe 0%,#ede9fe 48%,#fef3c7 100%)'; ov.style.display='none'; }
  if(card) card.style.display='block';
};

// 3. 学生姓名选择 → 人脸核验匹配 → 智学中心系统出题打卡
let selectedMember=null;
let faceOk=false;
let quizList=[], quizIdx=0, quizCorrect=0, quizPassScore=80;
let quizWrongItems=[], quizCorrectQs=[];
let curDictText='', curDictLang='zh-CN';

let _cuteAudioEl = null;
async function playCuteVoice(text, lang, rate){
  const t = String(text || '').trim();
  if(!t) return;
  const spd = Number(rate || 1.0);
  try{ if(_cuteAudioEl){ _cuteAudioEl.pause(); _cuteAudioEl = null; } }catch(_){}
  try{ if(window.speechSynthesis) window.speechSynthesis.cancel(); }catch(_){}
  if(DEV_KEY && BASE_URL){
    try{
      const voice = (lang && String(lang).startsWith('en')) ? 'en-US-JennyNeural' : 'zh-CN-XiaoshuangNeural';
      const r = await fetch(BASE_URL + '/api/zhixu/ai-assistant/tts', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Device-Key': DEV_KEY },
        body: JSON.stringify({ device_token: DEV_KEY, text: t, voice_override: voice })
      });
      if(r.ok && (r.headers.get('content-type') || '').includes('audio')){
        const blob = await r.blob();
        const url = URL.createObjectURL(blob);
        const a = new Audio(url);
        a.playbackRate = Math.max(0.55, Math.min(1.3, spd));
        _cuteAudioEl = a;
        a.onended = () => { try{ URL.revokeObjectURL(url); }catch(_){} };
        await a.play();
        return;
      }
    }catch(_){}
  }
  try{
    if('speechSynthesis' in window){
      const u = new SpeechSynthesisUtterance(t);
      u.lang = lang || 'zh-CN';
      u.rate = spd;
      u.pitch = 1.24;
      window.speechSynthesis.speak(u);
    }
  }catch(_){}
}
window.__playDictation=(rate)=>{
  if(!curDictText) return;
  playCuteVoice(curDictText, curDictLang || 'zh-CN', rate || 1.0);
};
window.__playReadDemo=(rate)=>{
  const item = quizList[quizIdx];
  if(!item || !item.read_target) return;
  playCuteVoice(item.read_target, item.read_lang || 'zh-CN', rate || 1.0);
};
window.__startReadAloudQuiz=async()=>{
  if(!selectedMember) return;
  document.getElementById('qFeedback').textContent='🎤 正在为你准备专属中英朗读闯关题…';
  try{
    const r=await fetch(BASE_URL+'/api/lockquiz/read-quiz-start',{
      method:'POST',
      headers:{'Content-Type':'application/json',...(DEV_KEY?{'X-Device-Key':DEV_KEY}:{})},
      body:JSON.stringify({device_token:DEV_KEY,grade:selectedMember.grade})
    });
    const d=await r.json();
    if(d&&d.ok&&Array.isArray(d.questions)&&d.questions.length){
      quizList=d.questions; quizIdx=0; quizCorrect=0; quizPassScore=80;
      quizWrongItems=[]; quizCorrectQs=[];
      document.getElementById('qStuBadge').textContent='🎤 '+selectedMember.name+' · 语音朗读闯关（'+d.grade_label+'）';
      renderCurQuestion();
      return;
    }
  }catch(_){}
  document.getElementById('qFeedback').textContent='⚠ 朗读题加载失败，请检查网络重试';
};
window.__doReadAloudMic=()=>{
  const item=quizList[quizIdx];
  if(!item||!item.read_target) return;
  const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
  const btn=document.getElementById('btnReadMic');
  const coach=document.getElementById('qReadCoachBox');
  const fb=document.getElementById('qFeedback');
  if(!SR){
    if(coach){ coach.style.display='block'; coach.textContent='💡 语音识别接口未就绪，请先点「🔊 可爱老师示范读」大声跟读练习！'; }
    return;
  }
  const rec=new SR();
  rec.lang=item.read_lang||'zh-CN';
  rec.interimResults=false;
  rec.maxAlternatives=1;
  btn.disabled=true; btn.textContent='🎙 正在认真听你读，请大声朗读…';
  fb.style.color='#0284c7'; fb.textContent='🎧 请对着麦克风清晰朗读上方句子…';
  rec.onresult=async(ev)=>{
    const spoken=String((ev.results&&ev.results[0]&&ev.results[0][0]&&ev.results[0][0].transcript)||'').trim();
    try{
      const r=await fetch(BASE_URL+'/api/lockquiz/read-eval',{
        method:'POST',
        headers:{'Content-Type':'application/json',...(DEV_KEY?{'X-Device-Key':DEV_KEY}:{})},
        body:JSON.stringify({device_token:DEV_KEY,target:item.read_target,spoken,lang:item.read_lang,read_guide:item.read_guide})
      });
      const d=await r.json();
      if(d&&d.ok&&d.passed){
        quizCorrect++;
        playQuizSfx('correct');
        if(coach){ coach.style.display='block'; coach.style.background='#f0fdf4'; coach.style.borderColor='#16a34a'; coach.style.color='#15803d'; coach.textContent='🌟 '+(d.coaching_text||'读得太标准啦！')+'（识别内容：「'+spoken+'」）'; }
        fb.style.color='#15803d'; fb.textContent='🎉 朗读准确通过（'+d.score+'分）！太棒啦！';
        playCuteVoice(d.coaching_text||'哇塞，读得太标准啦！真棒！', 'zh-CN', 1.05);
        setTimeout(()=>{ quizIdx++; renderCurQuestion(); }, 2200);
      }else{
        playQuizSfx('wrong');
        const msg=(d&&d.coaching_text)||('差一点点哦，跟着老师慢速再读一遍：'+(item.read_guide||''));
        if(coach){ coach.style.display='block'; coach.style.background='#fff7ed'; coach.style.borderColor='#f97316'; coach.style.color='#9a3412'; coach.innerHTML='🗣 <strong>老师教你这样读：</strong>'+String(msg).replace(/</g,'&lt;')+'<div style="margin-top:4px;font-size:12px;color:#64748b">刚才识别到：「'+String(spoken).replace(/</g,'&lt;')+'」· 听完示范后点击上方绿色按钮再读一次哦！</div>'; }
        fb.style.color='#dc2626'; fb.textContent='💡 读音还不够准确，听可爱老师慢速示范后再读一次吧！';
        playCuteVoice(msg, 'zh-CN', 0.96);
        setTimeout(()=>{ playCuteVoice(item.read_target, item.read_lang||'zh-CN', 0.68); }, 3800);
      }
    }catch(_){ fb.textContent='⚠ 评测请求失败，请重试'; }
  };
  rec.onerror=()=>{ fb.style.color='#dc2626'; fb.textContent='⚠ 没听到声音哦，请检查麦克风权限后再试一次！'; };
  rec.onend=()=>{ btn.disabled=false; btn.textContent='🎤 按下开始朗读（AI 判准）'; };
  try{ rec.start(); }catch(_){ btn.disabled=false; btn.textContent='🎤 按下开始朗读（AI 判准）'; }
};
window.__toggleHintBox=()=>{
  const hb=document.getElementById('qHintBox');
  if(!hb) return;
  hb.style.display=(hb.style.display==='none'?'block':'none');
};
window.__openWrongBook=async()=>{
  if(!selectedMember||!DEV_KEY) return;
  const m=document.getElementById('zxWrongModal'), box=document.getElementById('zxWrongList');
  if(!m||!box) return;
  m.style.display='flex';
  box.innerHTML='<div style="text-align:center;color:#64748b;padding:24px">正在加载错题汇总本…</div>';
  try{
    const r=await fetch(BASE_URL+'/api/lockquiz/lock-wrong-book?device_token='+encodeURIComponent(DEV_KEY)+'&member='+encodeURIComponent(selectedMember.name));
    const d=await r.json();
    const items=(d&&d.ok&&Array.isArray(d.items))?d.items:[];
    if(!items.length){
      box.innerHTML='<div style="text-align:center;color:#059669;padding:32px;font-weight:800">🎉 太棒啦！目前还没有错题，继续保持全对记录！</div>';
      return;
    }
    box.innerHTML=items.slice().reverse().map(w=>
      '<div style="padding:12px 14px;border-radius:14px;border:1px solid '+(w.mastered?'#bbf7d0;background:#f0fdf4':'#fecaca;background:#fff7f7')+'">'
      +'<div style="display:flex;justify-content:space-between;font-size:12px;margin-bottom:4px"><strong style="color:#1e293b">['+(w.subject||'综合')+']</strong>'
      +'<span style="font-weight:800;color:'+(w.mastered?'#15803d':'#dc2626')+'">'+(w.mastered?'✅ 已掌握':'🔁 待重练（错 '+(w.wrong_times||1)+' 次）')+'</span></div>'
      +'<div style="font-size:14px;font-weight:800;color:#0f172a;margin-bottom:4px">'+String(w.q||'').replace(/</g,'&lt;')+'</div>'
      +(w.hint?'<div style="font-size:12.5px;color:#92400e">'+String(w.hint).replace(/</g,'&lt;')+'</div>':'')
      +'</div>'
    ).join('');
  }catch(_){ box.innerHTML='<div style="text-align:center;color:#dc2626;padding:24px">加载失败，请重试</div>'; }
};
window.__practiceWrongOnly=()=>{
  document.getElementById('zxWrongModal').style.display='none';
  startSystemQuiz(true);
};

let pendingAuthorizedApp = null;
let quizCombo = 0;
window.__lockToast = (txt) => {
  const el = document.getElementById('zxLockToast');
  if (!el) return;
  el.textContent = txt;
  el.style.opacity = '1';
  el.style.transform = 'translateY(0)';
  clearTimeout(window._zxLockToastT);
  window._zxLockToastT = setTimeout(() => { el.style.opacity = '0'; el.style.transform = 'translateY(-8px)'; }, 2600);
};
window.__quickStartCheckin = () => {
  if (!selectedMember) {
    const firstBtn = document.querySelector('#memberGrid button');
    if (firstBtn) { firstBtn.click(); return; }
    const sel = document.getElementById('memberSelect');
    if (sel && sel.options.length > 1) { sel.selectedIndex = 1; sel.dispatchEvent(new Event('change')); return; }
    window.__lockToast('请先在左侧选择你的名字');
    return;
  }
  if (faceOk || ADMIN_FACE_BYPASS) { faceOk = true; startSystemQuiz(); return; }
  if (!REQUIRE_FACE) { faceOk = true; startSystemQuiz(); return; }
  window.__lockToast('📷 正在启动正面人脸核验，通过后立即出题…');
  startCam();
};
const APP_LABEL_MAP = { lockquiz: '📖 智能学习中心 & 电子书', pets: 'AI 萌宠乐园', duolingo: '🦉 知序多邻国英语闯关', science_lab: '🧪 3D 科学实验台', quiet_book: '📚 3D 立体安静书馆', perler_beads: '🧩 3D 立体拼豆工坊', beatbox: '🎵 萌宠节奏盒子', guka_squishy: '🍡 奶油胶咕卡与捏捏乐', story_book: '📖 AI 魔法冒险绘本', dream_town: '🏪 梦想小镇财商', ai_apps: 'AI 教师应用广场', xiaodou: '知序小豆辅导', wechat_checkin: '微信/小程序老师打卡', online_class: '网课专属沙盒' };

// 实时从服务端同步家长后台勾选的授权应用，无需重启锁屏，秒级同步显示/隐藏！
async function zxRefreshAuthorizedApps(){
  if (!DEV_KEY || !BASE_URL) return;
  try {
    const r = await fetch(BASE_URL + '/api/lockquiz/remote-control?device_token=' + encodeURIComponent(DEV_KEY), { signal: AbortSignal.timeout(4500) });
    const d = await r.json();
    if (!d || !d.ok) return;
    _zxUpdateConnPill(true);
    const grid = document.getElementById('zxAuthAppsGrid');
    const panel = document.getElementById('zxAuthAppsPanel');
    if (!grid || !panel) return;
    const petMin = Number(d.pet_time_limit_min || 15);
    const aiMin = Number(d.ai_apps_time_limit_min || 20);
    const xdMin = Number(d.xiaodou_time_limit_min || 30);
    const defs = [
      { on: d.allow_learning !== false, key: 'lockquiz', ico: '📖', title: '智能学习中心 & 电子书', sub: '打卡·错题·电子书 →', bg: 'linear-gradient(180deg,#eef2ff,#e0e7ff)', col: '#3730a3', brd: '#a5b4fc', pill: 'rgba(79,70,229,.15)' },
      { on: !!d.allow_duolingo, key: 'duolingo', ico: '🦉', title: '知序多邻国英语', sub: '闯关·口语·考试 →', bg: 'linear-gradient(180deg,#f0fdf4,#d7ffb8)', col: '#378300', brd: '#58cc02', pill: 'rgba(88,204,2,.20)' },
      { on: !!d.allow_science_lab, key: 'science_lab', ico: '🧪', title: '3D 科学实验台', sub: '百拼·冰壶·STEM →', bg: 'linear-gradient(180deg,#f0f9ff,#dbeafe)', col: '#0369a1', brd: '#7dd3fc', pill: 'rgba(14,165,233,.18)' },
      { on: !!d.allow_pets, key: 'pets', ico: '🐾', title: 'AI 萌宠乐园', sub: '限时 ' + petMin + ' 分钟 →', bg: 'linear-gradient(180deg,#fffbeb,#fef3c7)', col: '#92400e', brd: '#fcd34d', pill: 'rgba(245,158,11,.18)' },
      { on: !!d.allow_quiet_book, key: 'quiet_book', ico: '📚', title: '3D 立体安静书', sub: '限时 ' + petMin + ' 分钟 →', bg: 'linear-gradient(180deg,#fdf2f8,#fce7f3)', col: '#9d174d', brd: '#f9a8d4', pill: 'rgba(236,72,153,.15)' },
      { on: !!d.allow_perler_beads, key: 'perler_beads', ico: '🧩', title: '3D 立体拼豆', sub: '限时 ' + petMin + ' 分钟 →', bg: 'linear-gradient(180deg,#fff7ed,#ffedd5)', col: '#c2410c', brd: '#fdba74', pill: 'rgba(249,115,22,.16)' },
      { on: !!d.allow_beatbox, key: 'beatbox', ico: '🎵', title: '萌宠节奏盒子', sub: '限时 ' + petMin + ' 分钟 →', bg: 'linear-gradient(180deg,#f5f3ff,#ede9fe)', col: '#6d28d9', brd: '#c4b5fd', pill: 'rgba(139,92,246,.16)' },
      { on: !!d.allow_guka_squishy, key: 'guka_squishy', ico: '🍡', title: '咕卡与捏捏乐', sub: '限时 ' + petMin + ' 分钟 →', bg: 'linear-gradient(180deg,#fdf2f8,#fce7f3)', col: '#be185d', brd: '#f472b6', pill: 'rgba(236,72,153,.16)' },
      { on: !!d.allow_story_book, key: 'story_book', ico: '📖', title: 'AI 魔法绘本', sub: '限时 ' + petMin + ' 分钟 →', bg: 'linear-gradient(180deg,#eef2ff,#e0e7ff)', col: '#4338ca', brd: '#a5b4fc', pill: 'rgba(99,102,241,.16)' },
      { on: !!d.allow_dream_town, key: 'dream_town', ico: '🏪', title: '梦想小镇财商', sub: '限时 ' + petMin + ' 分钟 →', bg: 'linear-gradient(180deg,#fefce8,#fef08a)', col: '#a16207', brd: '#facc15', pill: 'rgba(234,179,8,.20)' },
      { on: !!d.allow_ai_apps, key: 'ai_apps', ico: '🚀', title: 'AI 教师应用广场', sub: '限时 ' + aiMin + ' 分钟 →', bg: 'linear-gradient(180deg,#eff6ff,#dbeafe)', col: '#1e40af', brd: '#93c5fd', pill: 'rgba(37,99,235,.15)' },
      { on: !!d.xiaodou_enabled, key: 'xiaodou', ico: '🎙', title: '知序小豆辅导', sub: '限时 ' + xdMin + ' 分钟 →', bg: 'linear-gradient(180deg,#ecfdf5,#d1fae5)', col: '#065f46', brd: '#6ee7b7', pill: 'rgba(16,185,129,.18)' }
    ].filter(x => x.on);
    panel.style.display = defs.length ? 'block' : 'none';
    grid.innerHTML = defs.map(it =>
      '<button type="button" data-app="' + it.key + '" onclick="window.__openAuthorizedApp(this.dataset.app)" style="margin:0;padding:13px 10px;border-radius:16px;background:' + it.bg + ';color:' + it.col + ';border:1.5px solid ' + it.brd + ';display:flex;flex-direction:column;align-items:center;gap:5px">'
      + '<div style="font-size:28px">' + it.ico + '</div>'
      + '<div style="font-size:13.5px;font-weight:900">' + it.title + '</div>'
      + '<div style="font-size:10.5px;font-weight:800;padding:2px 9px;border-radius:999px;background:' + it.pill + '">' + it.sub + '</div>'
      + '</button>'
    ).join('');
  } catch (_) {}
}
setTimeout(zxRefreshAuthorizedApps, 450);
setInterval(zxRefreshAuthorizedApps, 12000);

function onMemberPicked(m, triggerCam){
  selectedMember=m; faceOk=false;
  document.getElementById('step0Pill').style.background='#dcfce7';
  document.getElementById('step0Pill').style.color='#15803d';
  document.getElementById('step0Pill').textContent='① '+m.name;
  if(ADMIN_FACE_BYPASS || !REQUIRE_FACE){
    faceOk=true;
    document.getElementById('step1Pill').style.background='#dcfce7';
    document.getElementById('step1Pill').style.color='#15803d';
    document.getElementById('step1Pill').textContent=ADMIN_FACE_BYPASS?'② 免刷脸测试':'② 免核验';
    const fm=document.getElementById('faceMsg');
    if(fm){ fm.textContent=ADMIN_FACE_BYPASS?'🛠 管理员免人脸测试模式已开启，可直接进入学习或应用！':'✅ 已免刷脸核验，可直接开始打卡！'; fm.style.color='#047857'; }
    if(triggerCam && !pendingAuthorizedApp){ startSystemQuiz(); }
    return;
  }
  document.getElementById('step1Pill').style.background='#fef3c7';
  document.getElementById('step1Pill').style.color='#b45309';
  document.getElementById('step1Pill').textContent='② 待核验';
  if(triggerCam){
    window.__lockToast('📷 已选择「'+m.name+'」，正在自动启动正面人脸识别，请正视镜头…');
    startCam();
  }
}

// 右上角合并智能音量控制（不弹出 Windows 左侧丑黑条，直接在右侧丝滑调节 0-100% 与静音）
let _zxVolVal = 50, _zxVolMuted = false, _zxVolSendT = null;
function _zxSyncVolUi(){
  const pill = document.getElementById('zxVolPillBtn');
  const title = document.getElementById('zxVolTitle');
  const slider = document.getElementById('zxVolSlider');
  const mbtn = document.getElementById('zxVolMuteBtn');
  const ico = (_zxVolMuted || _zxVolVal <= 0) ? '🔇' : (_zxVolVal < 40 ? '🔉' : '🔊');
  if (pill) pill.textContent = _zxVolMuted ? '🔇 静音' : (ico + ' ' + _zxVolVal + '%');
  if (title) title.textContent = _zxVolMuted ? '🔇 系统已静音' : (ico + ' 系统音量 ' + _zxVolVal + '%');
  if (slider) slider.value = String(_zxVolVal);
  if (mbtn) mbtn.textContent = _zxVolMuted ? '🔊 取消静音' : '🔇 静音';
}
function _zxPushVolNative(){
  clearTimeout(_zxVolSendT);
  _zxVolSendT = setTimeout(() => {
    location.hash = '#__zx_lock=vol-set?v=' + _zxVolVal + '&m=' + (_zxVolMuted ? '1' : '0') + '&_t=' + Date.now();
  }, 60);
}
window.__toggleVolPanel = (ev) => {
  if (ev) ev.stopPropagation();
  const pop = document.getElementById('zxVolPopover');
  if (!pop) return;
  pop.style.display = pop.style.display === 'block' ? 'none' : 'block';
  _zxSyncVolUi();
};
window.__setVolSlider = (v) => {
  _zxVolVal = Math.max(0, Math.min(100, Number(v) || 0));
  if (_zxVolVal > 0) _zxVolMuted = false;
  _zxSyncVolUi();
  _zxPushVolNative();
};
window.__stepVol = (delta) => {
  window.__setVolSlider(_zxVolVal + delta);
};
window.__toggleVolMute = () => {
  _zxVolMuted = !_zxVolMuted;
  _zxSyncVolUi();
  _zxPushVolNative();
};
document.addEventListener('click', (e) => {
  const pop = document.getElementById('zxVolPopover');
  const btn = document.getElementById('zxVolPillBtn');
  if (pop && pop.style.display === 'block' && !pop.contains(e.target) && e.target !== btn) pop.style.display = 'none';
});

// 顶部「已联网配对 / 离线守护」实时状态同步
function _zxUpdateConnPill(onlineOk, devName){
  const pill = document.getElementById('zxConnStatusPill');
  if (!pill || !DEV_KEY) return;
  const dn = devName || pill.dataset.devName || '';
  if (dn) pill.dataset.devName = dn;
  if (onlineOk) {
    pill.style.background = 'rgba(16,185,129,.24)';
    pill.style.borderColor = 'rgba(52,211,153,.5)';
    pill.style.color = '#6ee7b7';
    pill.textContent = '🟢 已联网配对' + (dn ? (' · ' + dn) : '');
  } else {
    pill.style.background = 'rgba(245,158,11,.24)';
    pill.style.borderColor = 'rgba(251,191,36,.5)';
    pill.style.color = '#fde68a';
    pill.textContent = '🟡 已配对（离线守护中）' + (dn ? (' · ' + dn) : '');
  }
}
window.addEventListener('online', () => _zxUpdateConnPill(true));
window.addEventListener('offline', () => _zxUpdateConnPill(false));

let _pendingModalCb = null;
function _zxShowNeedFacePopup(appLabel){
  const m = document.getElementById('zxNeedFaceModal');
  const t = document.getElementById('zxNeedFaceText');
  if (t) t.textContent = '进入「' + appLabel + '」前，请先完成本人正面人脸核验（验证通过后将自动打开应用并记录学习积分）！';
  if (m) m.style.display = 'flex';
}
window.__confirmNeedFaceGo = () => {
  const m = document.getElementById('zxNeedFaceModal');
  if (m) m.style.display = 'none';
  if (!selectedMember) {
    const firstBtn = document.querySelector('#memberGrid button');
    if (firstBtn) { firstBtn.click(); return; }
    const sel = document.getElementById('memberSelect');
    if (sel && sel.options.length > 1) { sel.selectedIndex = 1; sel.dispatchEvent(new Event('change')); return; }
  }
  startCam();
};
window.__guardFaceThen = (label, fn) => {
  if (faceOk || ADMIN_FACE_BYPASS || !REQUIRE_FACE) {
    if (typeof fn === 'function') fn();
    return;
  }
  _pendingModalCb = fn;
  _zxShowNeedFacePopup(label);
};

window.__openAuthorizedApp=(appKey)=>{
  const appName=APP_LABEL_MAP[appKey]||'学习专区';
  const msg=document.getElementById('faceMsg');
  if(!selectedMember || !faceOk){
    if(ADMIN_FACE_BYPASS || !REQUIRE_FACE){
      if(!selectedMember && ALL_MEMBERS.length) selectedMember = ALL_MEMBERS[0];
      faceOk = true;
    } else {
      pendingAuthorizedApp=appKey;
      if(msg){ msg.textContent='🔐 进入「'+appName+'」前，请先完成正面人脸核验！'; msg.style.color='#b45309'; }
      _zxShowNeedFacePopup(appName);
      return;
    }
  }
  pendingAuthorizedApp=null;
  location.hash='#__zx_lock=open-timed-app?app='+encodeURIComponent(appKey)+'&member='+encodeURIComponent(selectedMember ? selectedMember.name : '')+'&_t='+Date.now();
};

// 离线打卡缓存与联网自动同步队列引擎（断网可照常人脸核验+答题打卡+作业+番茄钟，联网自动补传同步）
const ZX_OFFLINE_Q_KEY = 'zhixu_offline_sync_queue_v1';
const ZX_OFFLINE_MEM_KEY = 'zhixu_offline_members_v1';
const ZX_OFFLINE_FACE_KEY = 'zhixu_offline_faces_v1';
function zxGetOfflineQueue(){
  try{ const a=JSON.parse(localStorage.getItem(ZX_OFFLINE_Q_KEY)||'[]'); return Array.isArray(a)?a:[]; }catch(_){ return []; }
}
function zxEnqueueOfflineSync(pathUrl, payload){
  try{
    const q=zxGetOfflineQueue();
    q.push({ path: pathUrl, payload, ts: Date.now() });
    localStorage.setItem(ZX_OFFLINE_Q_KEY, JSON.stringify(q.slice(-100)));
  }catch(_){}
}
async function zxFlushOfflineSyncQueue(){
  if(!DEV_KEY || !navigator.onLine) return;
  const q=zxGetOfflineQueue();
  if(!q.length) return;
  const remain=[];
  let synced=0;
  for(const item of q){
    try{
      const r=await fetch(BASE_URL + item.path, {
        method:'POST',
        headers:{'Content-Type':'application/json','X-Device-Key':DEV_KEY},
        body:JSON.stringify(item.payload || {})
      });
      if(r.ok){ synced++; } else { remain.push(item); }
    }catch(_){ remain.push(item); }
  }
  try{ localStorage.setItem(ZX_OFFLINE_Q_KEY, JSON.stringify(remain)); }catch(_){}
  if(synced > 0){
    const fm=document.getElementById('faceMsg');
    if(fm){ fm.style.color='#047857'; fm.textContent='☁ 网络已恢复！'+synced+' 条离线打卡记录已自动同步至云端（积分与错题本已更新）'; }
    try{ refreshStreakAndTasks(); }catch(_){}
  }
}
window.addEventListener('online', () => { setTimeout(zxFlushOfflineSyncQueue, 1200); });
setInterval(zxFlushOfflineSyncQueue, 25000);
setTimeout(zxFlushOfflineSyncQueue, 2000);

function zxCosSim(v1, v2){
  if(!Array.isArray(v1)||!Array.isArray(v2)||v1.length!==v2.length||!v1.length) return 0;
  let dot=0,n1=0,n2=0;
  for(let i=0;i<v1.length;i++){ dot+=v1[i]*v2[i]; n1+=v1[i]*v1[i]; n2+=v2[i]*v2[i]; }
  return (n1>1e-9&&n2>1e-9)?(dot/(Math.sqrt(n1)*Math.sqrt(n2))):0;
}

async function loadMembers(){
  const grid=document.getElementById('memberGrid');
  let list=[{name:'小同学',grade:3,grade_label:'3年级',count:5,pass_score:80,has_face:false}];
  try{
    const cached=JSON.parse(localStorage.getItem(ZX_OFFLINE_MEM_KEY)||'[]');
    if(Array.isArray(cached)&&cached.length) list=cached;
  }catch(_){}
  if(DEV_KEY){
    try{
      const r=await fetch(BASE_URL+'/api/lockquiz/lock-members?device_token='+encodeURIComponent(DEV_KEY), { signal: AbortSignal.timeout(4000) });
      const d=await r.json();
      if(d&&d.ok){
        _zxUpdateConnPill(true, d.device_name || '');
        ADMIN_FACE_BYPASS = Boolean(d.admin_face_bypass || d.face_skip);
        if(Array.isArray(d.members)&&d.members.length){
          list=d.members;
          try{ localStorage.setItem(ZX_OFFLINE_MEM_KEY, JSON.stringify(list)); }catch(_){}
        }
      }
    }catch(_){ _zxUpdateConnPill(false); }
  }
  ALL_MEMBERS = list;
  renderHubMemberList();
  updateHubBypassBtn();
  grid.innerHTML='';
  // 2 人及以下直接卡片展示；超过 2 人自动切换下拉选择框，避免左侧栏拥挤
  if(list.length > 2){
    const sel=document.createElement('select');
    sel.id='memberSelect';
    sel.style.cssText='width:100%;padding:8px 10px;border-radius:12px;border:1.5px solid #cbd5e1;background:#fff;color:#0f172a;font-size:13px;font-weight:800;outline:none';
    const opt0=document.createElement('option');
    opt0.value=''; opt0.textContent='👇 下拉选择同学姓名（共 '+list.length+' 人）';
    sel.appendChild(opt0);
    list.forEach((m, idx)=>{
      const gLabel = m.grade_label || (Number(m.grade) === 0 ? '幼儿园' : (m.grade + '年级'));
      const o=document.createElement('option');
      o.value=String(idx);
      o.textContent=(Number(m.grade) === 0 ? '👶 ' : '👦 ')+m.name+'（'+gLabel+'）'+(m.has_face?' ✅已录脸':' ⚠未录脸');
      sel.appendChild(o);
    });
    sel.onchange=()=>{
      if(sel.value==='') return;
      const m=list[Number(sel.value)];
      if(m) onMemberPicked(m, true);
    };
    grid.appendChild(sel);
    return;
  }
  list.forEach(m=>{
    const b=document.createElement('button');
    b.type='button';
    const gLabel = m.grade_label || (Number(m.grade) === 0 ? '幼儿园' : (m.grade + '年级'));
    const ptsTag = typeof m.points === 'number' ? (' · 🪙' + m.points + '分') : '';
    const faceTag = m.has_face ? ' · ✅已录脸' : ' · ⚠未录脸';
    b.textContent=(Number(m.grade) === 0 ? '👶 ' : '👦 ')+m.name+'（'+gLabel+'）'+ptsTag+faceTag;
    b.style.cssText='width:100%;margin:0;padding:7px 10px;border-radius:12px;background:#f1f5f9;color:#1e293b;font-size:12px;font-weight:800;border:2px solid transparent;text-align:left';
    b.onclick=()=>{
      Array.from(grid.children).forEach(x=>{x.style.background='#f1f5f9';x.style.color='#1e293b';x.style.borderColor='transparent';});
      b.style.background='#eff6ff';b.style.color='#1d4ed8';b.style.borderColor='#2563eb';
      onMemberPicked(m, true);
    };
    grid.appendChild(b);
  });
  // 若仅 1 位同学且已开启管理员免刷脸测试，自动高亮选中
  if(list.length===1 && ADMIN_FACE_BYPASS && grid.children[0]){
    grid.children[0].style.background='#eff6ff';
    grid.children[0].style.color='#1d4ed8';
    grid.children[0].style.borderColor='#2563eb';
    onMemberPicked(list[0], false);
  }
}

${loadDesktopSrc('face_v2.js')}

${loadDesktopSrc('parent_hub.js')}

${loadDesktopSrc('quiz_engine.js')}

// 隐形家长应急接口：连续快速点击左上角品牌标题 5 次自动唤出扫码解锁/密码输入
let zxStealthClicks=0, zxStealthTimer=null;
document.getElementById('zxStealthBrand').onclick=()=>{
  zxStealthClicks++;
  clearTimeout(zxStealthTimer);
  zxStealthTimer=setTimeout(()=>{ zxStealthClicks=0; }, 3500);
  if(zxStealthClicks>=5){
    zxStealthClicks=0;
    window.__openQrUnlock();
  }
};
window.addEventListener('keydown',(e)=>{
  if(e.ctrlKey&&e.altKey&&e.shiftKey&&(e.key==='P'||e.key==='p')){
    e.preventDefault();
    window.__openQrUnlock();
  }
});

document.getElementById('btnFace').onclick=startCam;
async function zxDoRedeemTime(reqMin, reqCost){
  if(!DEV_KEY){ window.__redeemMsg('请先在家长端完成设备配对，才能使用积分兑换电脑时长', true); return; }
  const mn = selectedMember ? selectedMember.name : (ALL_MEMBERS[0] ? ALL_MEMBERS[0].name : '');
  try{
    const r = await fetch(BASE_URL + '/api/lockquiz/redeem-pc-time', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Device-Key': DEV_KEY },
      body: JSON.stringify({ device_token: DEV_KEY, minutes: reqMin, cost: reqCost, member: mn })
    });
    const d = await r.json().catch(() => ({}));
    if(r.ok && d && d.ok){
      window.__redeemMsg('🎉 兑换成功！正在开放电脑 ' + (d.minutes || reqMin) + ' 分钟，到时间自动锁屏…', false);
      location.hash = '#__zx_lock=redeem-ok?min=' + encodeURIComponent(d.minutes || reqMin) + '&cost=' + encodeURIComponent(reqCost) + '&_t=' + Date.now();
    }else{
      window.__redeemMsg((d && d.error) || ('当前积分不足（需要 ' + reqCost + ' 积分），请先完成学习打卡赚取积分后再兑换！'), true);
    }
  }catch(_){
    window.__redeemMsg('连接服务器失败，请检查网络后重试', true);
  }
}
document.getElementById('btnRedeem').onclick=()=>{ zxDoRedeemTime(20, 10); };
document.getElementById('btnRedeem40').onclick=()=>{ zxDoRedeemTime(40, 20); };
window.addEventListener('touchmove', (e) => { if (e.touches && e.touches.length > 1) e.preventDefault(); }, { passive: false });
window.addEventListener('contextmenu', (e) => e.preventDefault());
window.__redeemMsg=(txt,isErr)=>{
  const m=document.getElementById('faceMsg');
  if(m){ m.textContent=txt; m.style.color=isErr?'#b91c1c':'#047857'; }
  window.__lockToast((isErr?'⚠️ ':'🎉 ')+txt);
  if(isErr){ try{ playCuteVoice(txt, 'zh-CN', 1.0); }catch(_){} }
};
document.getElementById('btnPin').onclick=()=>{
  const pin=document.getElementById('pinInp').value.trim();
  location.hash='#__zx_lock=unlock?pin='+encodeURIComponent(pin)+'&_t='+Date.now();
};
window.__pinErr=()=>{document.getElementById('faceMsg').textContent='家长安全密码不正确，请联系家长输入';document.getElementById('faceMsg').style.color='#b91c1c';window.__lockToast('🔒 家长密码不正确，请联系家长输入');};
</script></body></html>`;
  return html;
}
module.exports = { buildLockScreenHtml };
