const { app, BrowserWindow, shell, dialog, Menu, session, Tray, powerMonitor, Notification } = require('electron');
const { autoUpdater } = require('electron-updater');
const { execFile, spawn } = require('child_process');
const http = require('http');
const path = require('path');
const fs = require('fs');
const os = require('os');
const crypto = require('crypto');
const { showImmediateUpdateShieldWin, launchUpdateProtectionShield } = require('./src/updater_shield');
const { setWindowsTaskbarHidden, syncLockWatchdogState, openTouchKeyboard, adjustSystemVolume } = require('./src/kiosk_guard');
function loadDesktopSrc(fileName) { try { return fs.readFileSync(path.join(__dirname, 'src', fileName), 'utf8'); } catch (_) { return ''; } }

const DEFAULT_PRODUCT_NAME = '知序 AI';
const BRAND_CONFIG_PATH = path.join(__dirname, 'brand-config.json');
function cleanBrandName(value) {
  if (typeof value !== 'string') return '';
  const name = value.trim();
  if (name.length < 2 || name.length > 40 || /[\x00-\x1f<>"']/.test(name)) return '';
  return name;
}
let PRODUCT_NAME = DEFAULT_PRODUCT_NAME;
try {
  const localBrand = JSON.parse(fs.readFileSync(BRAND_CONFIG_PATH, 'utf8'));
  PRODUCT_NAME = cleanBrandName(localBrand.name) || DEFAULT_PRODUCT_NAME;
} catch (_) {}
const PRODUCT_VERSION = app.getVersion();
const DEFAULT_URL = process.env.ZHIXU_URL || 'https://portal.aikstar.com';
const TERMS_VERSION = '2026-12-01';
const PRIVACY_VERSION = '2026-12-01';
const TERMS_URL = 'https://portal.aikstar.com/legal/terms';
const PRIVACY_URL = 'https://portal.aikstar.com/legal/privacy';
const ICON_PNG = path.join(__dirname, 'build', 'icon.png');
const WINDOW_ICON = process.platform === 'win32' ? path.join(__dirname, 'build', 'icon.ico') : ICON_PNG;

let win = null;
let tray = null;
let appIsQuitting = false;
let lockWin = null;
let lockConfigWin = null;
let autoLockTimer = null;
let lockServer = null;
let lockFocusGuard = null;
let lockActive = false;
let unlockExpiresAt = 0;
let unlockCountdownTimer = null;
let unlockWarnedTwoMin = false;
let unlockHudWin = null;

function closeUnlockCountdownHud() {
  if (unlockHudWin && !unlockHudWin.isDestroyed()) {
    try { unlockHudWin.destroy(); } catch (_) {}
  }
  unlockHudWin = null;
}

function unlockSessionPath() {
  return path.join(app.getPath('userData'), 'unlock_session.json');
}
function saveUnlockSession(expiresAtMs) {
  try {
    fs.mkdirSync(path.dirname(unlockSessionPath()), { recursive: true });
    fs.writeFileSync(unlockSessionPath(), JSON.stringify({ expiresAt: Number(expiresAtMs || 0) }), { mode: 0o600 });
  } catch (_) {}
}
function getPersistedUnlockUntil() {
  try {
    const p = unlockSessionPath();
    if (!fs.existsSync(p)) return 0;
    const d = JSON.parse(fs.readFileSync(p, 'utf8'));
    return Number(d && d.expiresAt) || 0;
  } catch (_) { return 0; }
}
function clearUnlockSession() {
  unlockExpiresAt = 0;
  try { fs.unlinkSync(unlockSessionPath()); } catch (_) {}
}

function showUnlockCountdownHud(endAtMs) {
  closeUnlockCountdownHud();
  try {
    const { width: scrW, height: scrH } = screen.getPrimaryDisplay().workAreaSize;
    unlockHudWin = new BrowserWindow({
      width: 214,
      height: 46,
      x: Math.max(0, scrW - 230),
      y: Math.max(0, scrH - 60),
      frame: false,
      transparent: true,
      alwaysOnTop: true,
      resizable: false,
      closable: false,
      minimizable: false,
      maximizable: false,
      skipTaskbar: true,
      focusable: false,
      webPreferences: { contextIsolation: true, nodeIntegration: false }
    });
    unlockHudWin.setAlwaysOnTop(true, 'screen-saver');
    unlockHudWin.on('close', (e) => { if (!appIsQuitting && unlockExpiresAt > Date.now()) e.preventDefault(); });
    const hudHtml = `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>
      html,body{margin:0;padding:0;background:transparent;font-family:"Microsoft YaHei",sans-serif;overflow:hidden;user-select:none}
      .hud{display:flex;align-items:center;justify-content:space-between;gap:8px;height:42px;padding:0 14px;border-radius:999px;background:rgba(15,23,42,.90);color:#f8fafc;border:1.5px solid rgba(56,189,248,.55);box-shadow:0 8px 24px rgba(0,0,0,.32);-webkit-app-region:drag}
      .hud.warn{border-color:#f59e0b;background:rgba(120,53,15,.94)}
      .hud.crit{border-color:#ef4444;background:rgba(127,29,29,.95)}
      .lbl{font-size:12px;font-weight:800;color:#cbd5e1}
      .tm{font-size:17px;font-weight:900;color:#38bdf8;font-variant-numeric:tabular-nums;letter-spacing:.5px}
      .hud.warn .tm{color:#fcd34d}.hud.crit .tm{color:#fca5a5}
    </style></head><body><div class="hud" id="h"><span class="lbl">⏱ 电脑剩余</span><span class="tm" id="t">--:--</span></div><script>
      const END=${endAtMs};
      function u(){
        const s=Math.max(0,Math.ceil((END-Date.now())/1000));
        const m=String(Math.floor(s/60)).padStart(2,'0'), r=String(s%60).padStart(2,'0');
        document.getElementById('t').textContent=m+':'+r;
        const h=document.getElementById('h');
        h.className='hud'+(s<=30?' crit':(s<=120?' warn':''));
      }
      u(); setInterval(u,1000);
    </script></body></html>`;
    unlockHudWin.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(hudHtml));
  } catch (_) {}
}

let remotePolicy = {
  allow_pets: true,
  allow_ai_apps: false,
  allow_wechat_checkin: true,
  allow_online_class: true,
  xiaodou_enabled: true,
  allow_learning: true,
  pet_time_limit_min: 15,
  ai_apps_time_limit_min: 20,
  xiaodou_time_limit_min: 30,
  wechat_time_limit_min: 10,
  online_class_time_limit_min: 45,
  eye_care_enabled: true,
  eye_rest_202020_enabled: true,
  bedtime_lock_enabled: false,
  bedtime_start: '21:30',
  bedtime_end: '07:00'
};

let eyeRestTimer = null;
let eyeRestWin = null;
function showEyeRest202020Window() {
  if (lockActive || !remotePolicy.eye_rest_202020_enabled) return;
  if (eyeRestWin && !eyeRestWin.isDestroyed()) return;
  try {
    eyeRestWin = new BrowserWindow({
      fullscreen: true,
      alwaysOnTop: true,
      frame: false,
      skipTaskbar: true,
      transparent: true,
      webPreferences: { contextIsolation: true, nodeIntegration: false }
    });
    eyeRestWin.setAlwaysOnTop(true, 'screen-saver');
    const html = `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>
      html,body{margin:0;height:100%;display:flex;align-items:center;justify-content:center;background:rgba(6,78,59,.88);color:#ecfdf5;font-family:"Microsoft YaHei",sans-serif;user-select:none;text-align:center}
      .box{max-width:520px;padding:34px 38px;border-radius:28px;background:rgba(255,255,255,.10);border:1.5px solid rgba(167,243,208,.45);box-shadow:0 24px 60px rgba(0,0,0,.35)}
      .sec{font-size:64px;font-weight:900;color:#6ee7b7;margin:10px 0;font-variant-numeric:tabular-nums}
    </style></head><body><div class="box">
      <div style="font-size:52px">🌿👀</div>
      <h2 style="margin:8px 0 6px;font-size:24px">20-20-20 护眼远眺休息时间</h2>
      <p style="margin:0;font-size:15px;opacity:.92;line-height:1.7">你已经连续使用电脑 20 分钟啦！<br>请抬头向 6 米外远处绿色景物眺望 20 秒，放松眼睛与颈椎～</p>
      <div class="sec" id="s">20</div>
      <div style="font-size:13px;opacity:.8">倒计时结束后自动恢复使用</div>
    </div><script>
      let n=20; const el=document.getElementById('s');
      const t=setInterval(()=>{ n--; el.textContent=n; if(n<=0){ clearInterval(t); window.close(); } }, 1000);
    </script></body></html>`;
    eyeRestWin.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(html));
    eyeRestWin.on('closed', () => { eyeRestWin = null; });
    setTimeout(() => { if (eyeRestWin && !eyeRestWin.isDestroyed()) { try { eyeRestWin.destroy(); } catch (_) {} eyeRestWin = null; } }, 22000);
  } catch (_) {}
}

function isInBedtimeWindow(startStr, endStr) {
  try {
    const [sh, sm] = String(startStr || '21:30').split(':').map(Number);
    const [eh, em] = String(endStr || '07:00').split(':').map(Number);
    if (isNaN(sh) || isNaN(eh)) return false;
    const now = new Date();
    const cur = now.getHours() * 60 + now.getMinutes();
    const s = sh * 60 + (sm || 0);
    const e = eh * 60 + (em || 0);
    return s > e ? (cur >= s || cur < e) : (cur >= s && cur < e);
  } catch (_) { return false; }
}

let wechatSandboxActive = false;
let wechatSandboxGuard = null;
let wechatCountdownTimer = null;
let wechatDockWin = null;

function findAndLaunchWechatWindows() {
  if (process.platform !== 'win32') return;
  const ps = [
    "$ErrorActionPreference='SilentlyContinue'",
    "$running = Get-Process -Name WeChat,Weixin | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1",
    "Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public class WxWin { [DllImport(\"user32.dll\")] public static extern bool ShowWindow(IntPtr h, int n); [DllImport(\"user32.dll\")] public static extern bool SetForegroundWindow(IntPtr h); }'",
    "if ($running) { [WxWin]::ShowWindow($running.MainWindowHandle, 9) | Out-Null; [WxWin]::SetForegroundWindow($running.MainWindowHandle) | Out-Null; exit 0 }",
    "$paths = @(",
    "  (Get-ItemProperty -Path 'HKCU:\\Software\\Tencent\\WeChat' -Name InstallPath).InstallPath + '\\WeChat.exe',",
    "  (Get-ItemProperty -Path 'HKCU:\\Software\\Tencent\\Weixin' -Name InstallPath).InstallPath + '\\Weixin.exe',",
    "  'C:\\Program Files\\Tencent\\WeChat\\WeChat.exe',",
    "  'C:\\Program Files (x86)\\Tencent\\WeChat\\WeChat.exe',",
    "  'C:\\Program Files\\Tencent\\Weixin\\Weixin.exe',",
    "  'D:\\Program Files\\Tencent\\WeChat\\WeChat.exe',",
    "  'D:\\Program Files (x86)\\Tencent\\WeChat\\WeChat.exe',",
    "  'D:\\Program Files\\Tencent\\Weixin\\Weixin.exe'",
    ")",
    "foreach ($p in $paths) { if ($p -and (Test-Path $p)) { Start-Process -FilePath $p; exit 0 } }",
    "exit 1"
  ].join('\n');
  try {
    execFile('powershell.exe', ['-NoProfile', '-WindowStyle', 'Hidden', '-Command', ps], { windowsHide: true }, () => {});
  } catch (_) {}
}

function enforceWechatOnlyForeground() {
  if (process.platform !== 'win32' || !wechatSandboxActive) return;
  const ps = [
    "$ErrorActionPreference='SilentlyContinue'",
    "Add-Type -TypeDefinition 'using System; using System.Text; using System.Runtime.InteropServices; public class WxGuard { [DllImport(\"user32.dll\")] public static extern IntPtr GetForegroundWindow(); [DllImport(\"user32.dll\")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid); [DllImport(\"user32.dll\")] public static extern bool ShowWindow(IntPtr h, int n); [DllImport(\"user32.dll\")] public static extern int GetClassName(IntPtr h, StringBuilder sb, int max); [DllImport(\"user32.dll\")] public static extern bool SetForegroundWindow(IntPtr h); }'",
    "$h = [WxGuard]::GetForegroundWindow()",
    "if ($h -eq [IntPtr]::Zero) { exit 0 }",
    "[uint32]$pidVal = 0",
    "[WxGuard]::GetWindowThreadProcessId($h, [ref]$pidVal) | Out-Null",
    "$proc = Get-Process -Id $pidVal",
    "$pname = if ($proc) { $proc.ProcessName.ToLower() } else { '' }",
    "$sb = New-Object System.Text.StringBuilder 128",
    "[WxGuard]::GetClassName($h, $sb, 128) | Out-Null",
    "$cls = $sb.ToString()",
    "$allow = @('wechat','wechatappex','weixin','weixinappex','wechatplayer','wechatbrowser','electron','zhixu','zhixuai','zhixu-ai','ctfmon','textinputhost','applicationframehost')",
    "$isFileDlg = ($pname -eq 'explorer' -and $cls -eq '#32770')",
    "$ok = $isFileDlg -or ($allow -contains $pname) -or ($pname -like 'zhixu*') -or ($pname -like 'wechat*') -or ($pname -like 'weixin*')",
    "if (-not $ok) {",
    "  [WxGuard]::ShowWindow($h, 6) | Out-Null",
    "  $wx = Get-Process -Name WeChat,Weixin,WeChatAppEx,WeixinAppEx | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1",
    "  if ($wx) { [WxGuard]::ShowWindow($wx.MainWindowHandle, 9) | Out-Null; [WxGuard]::SetForegroundWindow($wx.MainWindowHandle) | Out-Null }",
    "}"
  ].join('\n');
  try {
    execFile('powershell.exe', ['-NoProfile', '-WindowStyle', 'Hidden', '-Command', ps], { windowsHide: true }, () => {});
  } catch (_) {}
}

function stopWechatCheckinSandbox() {
  wechatSandboxActive = false;
  if (wechatSandboxGuard) { clearInterval(wechatSandboxGuard); wechatSandboxGuard = null; }
  if (wechatCountdownTimer) { clearInterval(wechatCountdownTimer); wechatCountdownTimer = null; }
  if (wechatDockWin && !wechatDockWin.isDestroyed()) {
    try { wechatDockWin.destroy(); } catch (_) {}
  }
  wechatDockWin = null;
  flushActiveAppUsage();
  // 立即把微信窗口最小化，不留在锁屏之上
  if (process.platform === 'win32') {
    const ps = "$ErrorActionPreference='SilentlyContinue'; Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public class WxMin { [DllImport(\"user32.dll\")] public static extern bool ShowWindow(IntPtr h, int n); }'; Get-Process -Name WeChat,Weixin,WeChatAppEx,WeixinAppEx | Where-Object { $_.MainWindowHandle -ne 0 } | ForEach-Object { [WxMin]::ShowWindow($_.MainWindowHandle, 6) | Out-Null }";
    try { execFile('powershell.exe', ['-NoProfile', '-WindowStyle', 'Hidden', '-Command', ps], { windowsHide: true }, () => {}); } catch (_) {}
  }
  if (lockWin && !lockWin.isDestroyed()) {
    lockWin.setAlwaysOnTop(true, 'screen-saver');
    lockWin.setKiosk(true);
    lockWin.focus();
    lockWin.webContents.executeJavaScript("window.__showCelebration && window.__showCelebration({passed:true,title:'🎉 微信打卡完成！太棒啦！',sub:'老师布置的微信/小程序打卡已完成，继续保持、再接再厉！',points:10,toy:'🎀 星空蝴蝶结',autoHideMs:3600})").catch(() => {});
  }
}

function startWechatCheckinSandbox(memberName, mins) {
  const limitMin = Math.max(3, Math.min(60, Number(mins) || 10));
  const nowIso = new Date().toISOString().slice(0, 19).replace('T', ' ');
  activeAppUsage = { member: memberName || '已核验同学', app: 'wechat_checkin', appName: '微信/小程序打卡', startedAt: Date.now(), startedIso: nowIso, limitMin };
  wechatSandboxActive = true;
  // 保持 Windows 任务栏持续隐藏 + 保持锁屏全屏垫底（孩子绝不可进入桌面！）
  setWindowsTaskbarHidden(true);
  if (lockWin && !lockWin.isDestroyed()) {
    lockWin.setKiosk(false);
    lockWin.setAlwaysOnTop(false);
    lockWin.setFullScreen(true);
  }
  findAndLaunchWechatWindows();
  // 顶部置顶迷你悬浮条：显示倒计时 + 一键完成打卡并锁回
  if (wechatDockWin && !wechatDockWin.isDestroyed()) {
    try { wechatDockWin.destroy(); } catch (_) {}
  }
  const { width: scrW } = screen.getPrimaryDisplay().bounds;
  wechatDockWin = new BrowserWindow({
    width: 540,
    height: 48,
    x: Math.max(0, Math.round((scrW - 540) / 2)),
    y: 8,
    frame: false,
    alwaysOnTop: true,
    resizable: false,
    movable: true,
    skipTaskbar: true,
    transparent: true,
    webPreferences: { contextIsolation: true, nodeIntegration: false }
  });
  wechatDockWin.setAlwaysOnTop(true, 'screen-saver');
  const endAt = Date.now() + limitMin * 60 * 1000;
  const dockHtml = `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>
    html,body{margin:0;padding:0;background:transparent;font-family:"Microsoft YaHei",sans-serif;overflow:hidden;user-select:none}
    .pill{display:flex;align-items:center;justify-content:space-between;gap:10px;background:rgba(15,23,42,.93);color:#fff;padding:7px 14px;border-radius:999px;border:1.5px solid rgba(52,211,153,.55);box-shadow:0 8px 24px rgba(0,0,0,.35);-webkit-app-region:drag}
    .txt{font-size:12.5px;font-weight:800;white-space:nowrap}
    .clk{color:#34d399;font-variant-numeric:tabular-nums;margin-left:4px}
    .btn{-webkit-app-region:no-drag;border:0;border-radius:999px;padding:6px 14px;background:linear-gradient(135deg,#059669,#10b981);color:#fff;font-size:12px;font-weight:900;cursor:pointer;white-space:nowrap}
  </style></head><body><div class="pill">
    <div class="txt">💬 微信打卡模式（${String(memberName || '').replace(/</g, '&lt;')}）· 仅允许微信/小程序 <span class="clk" id="cd">--:--</span></div>
    <button class="btn" onclick="location.hash='#__zx_wx=done&_t='+Date.now()">✅ 完成打卡并锁回</button>
  </div><script>
    const END=${endAt};
    function t(){ const s=Math.max(0,Math.ceil((END-Date.now())/1000)); const m=String(Math.floor(s/60)).padStart(2,'0'); const r=String(s%60).padStart(2,'0'); document.getElementById('cd').textContent=m+':'+r; if(s<=0) location.hash='#__zx_wx=done&_t='+Date.now(); }
    t(); setInterval(t, 1000);
  </script></body></html>`;
  wechatDockWin.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(dockHtml));
  wechatDockWin.webContents.on('did-navigate-in-page', (_ev, url) => {
    if (String(url || '').includes('#__zx_wx=done')) stopWechatCheckinSandbox();
  });
  if (wechatSandboxGuard) clearInterval(wechatSandboxGuard);
  wechatSandboxGuard = setInterval(enforceWechatOnlyForeground, 1200);
  if (wechatCountdownTimer) clearTimeout(wechatCountdownTimer);
  wechatCountdownTimer = setTimeout(() => { stopWechatCheckinSandbox(); }, limitMin * 60 * 1000 + 1500);
}

function applyEyeCareOverlayToWindow(targetWin, enabled) {
  if (!targetWin || targetWin.isDestroyed()) return;
  const js = `(function(on){
    var el=document.getElementById('__zxEyeCareShield');
    if(!on){ if(el) el.remove(); return; }
    if(!el){
      el=document.createElement('div');
      el.id='__zxEyeCareShield';
      el.style.cssText='position:fixed;inset:0;z-index:2147483640;pointer-events:none;background:rgba(255,204,102,0.13);mix-blend-mode:multiply';
      document.documentElement.appendChild(el);
    }
  })(${enabled ? 'true' : 'false'});`;
  targetWin.webContents.executeJavaScript(js).catch(() => {});
}

let activeAppUsage = null;
function flushActiveAppUsage() {
  if (!activeAppUsage) return;
  const rec = activeAppUsage;
  activeAppUsage = null;
  try {
    const lcfg = (readConfig().lockQuiz) || {};
    if (!lcfg.deviceKey) return;
    const bUrl = validBaseUrl(readConfig().serverUrl) ? readConfig().serverUrl.replace(/\/$/, '') : DEFAULT_URL;
    const durSec = Math.max(1, Math.round((Date.now() - rec.startedAt) / 1000));
    fetch(bUrl + '/api/lockquiz/app-usage-log', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Device-Key': lcfg.deviceKey },
      body: JSON.stringify({
        device_token: lcfg.deviceKey,
        member: rec.member,
        app: rec.app,
        app_name: rec.appName,
        started_at: rec.startedIso,
        duration_sec: durSec,
        limit_min: rec.limitMin,
        verified_by_face: true,
      }),
      signal: AbortSignal.timeout(5000),
    }).catch(() => {});
  } catch (_) {}
}

function startOnlineClassSandbox(memberName, mins) {
  const limitMin = Math.max(10, Math.min(180, Number(mins) || 45));
  const nowIso = new Date().toISOString().slice(0, 19).replace('T', ' ');
  activeAppUsage = { member: memberName || '已核验同学', app: 'online_class', appName: '网课专属沙盒', startedAt: Date.now(), startedIso: nowIso, limitMin };
  wechatSandboxActive = true;
  setWindowsTaskbarHidden(true);
  if (lockWin && !lockWin.isDestroyed()) {
    lockWin.setKiosk(false);
    lockWin.setAlwaysOnTop(false);
    lockWin.setFullScreen(true);
  }
  if (process.platform === 'win32') {
    const ps = [
      "$ErrorActionPreference='SilentlyContinue'",
      "$paths=@('C:\\Program Files (x86)\\DingDing\\DingtalkLauncher.exe','C:\\Program Files\\Tencent\\WeMeet\\wemeetapp.exe','C:\\Program Files (x86)\\Tencent\\WeMeet\\wemeetapp.exe','C:\\Program Files (x86)\\Seewo\\EasiNote5\\swenlauncher\\swenlauncher.exe')",
      "foreach($p in $paths){ if(Test-Path $p){ Start-Process -FilePath $p; break } }"
    ].join('\n');
    try { execFile('powershell.exe', ['-NoProfile', '-WindowStyle', 'Hidden', '-Command', ps], { windowsHide: true }, () => {}); } catch (_) {}
  }
  if (wechatDockWin && !wechatDockWin.isDestroyed()) { try { wechatDockWin.destroy(); } catch (_) {} }
  const { width: scrW } = screen.getPrimaryDisplay().bounds;
  wechatDockWin = new BrowserWindow({
    width: 560, height: 48, x: Math.max(0, Math.round((scrW - 560) / 2)), y: 8,
    frame: false, alwaysOnTop: true, resizable: false, movable: true, skipTaskbar: true, transparent: true,
    webPreferences: { contextIsolation: true, nodeIntegration: false }
  });
  wechatDockWin.setAlwaysOnTop(true, 'screen-saver');
  const endAt = Date.now() + limitMin * 60 * 1000;
  const dockHtml = `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>
    html,body{margin:0;padding:0;background:transparent;font-family:"Microsoft YaHei",sans-serif;overflow:hidden;user-select:none}
    .pill{display:flex;align-items:center;justify-content:space-between;gap:10px;background:rgba(15,23,42,.93);color:#fff;padding:7px 14px;border-radius:999px;border:1.5px solid rgba(96,165,250,.6);box-shadow:0 8px 24px rgba(0,0,0,.35);-webkit-app-region:drag}
    .txt{font-size:12.5px;font-weight:800;white-space:nowrap}.clk{color:#60a5fa;font-variant-numeric:tabular-nums;margin-left:4px}
    .btn{-webkit-app-region:no-drag;border:0;border-radius:999px;padding:6px 14px;background:linear-gradient(135deg,#2563eb,#4f46e5);color:#fff;font-size:12px;font-weight:900;cursor:pointer;white-space:nowrap}
  </style></head><body><div class="pill">
    <div class="txt">🎓 网课专注模式（${String(memberName || '').replace(/</g, '&lt;')}）· 仅允许钉钉/腾讯会议/希沃 <span class="clk" id="cd">--:--</span></div>
    <button class="btn" onclick="location.hash='#__zx_wx=done&_t='+Date.now()">✅ 下课并锁回</button>
  </div><script>
    const END=${endAt};
    function t(){ const s=Math.max(0,Math.ceil((END-Date.now())/1000)); const m=String(Math.floor(s/60)).padStart(2,'0'); const r=String(s%60).padStart(2,'0'); document.getElementById('cd').textContent=m+':'+r; if(s<=0) location.hash='#__zx_wx=done&_t='+Date.now(); }
    t(); setInterval(t, 1000);
  </script></body></html>`;
  wechatDockWin.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(dockHtml));
  wechatDockWin.webContents.on('did-navigate-in-page', (_ev, url) => {
    if (String(url || '').includes('#__zx_wx=done')) stopWechatCheckinSandbox();
  });
  if (wechatSandboxGuard) clearInterval(wechatSandboxGuard);
  wechatSandboxGuard = setInterval(() => {
    if (process.platform !== 'win32' || !wechatSandboxActive) return;
    const ps = [
      "$ErrorActionPreference='SilentlyContinue'",
      "Add-Type -TypeDefinition 'using System; using System.Text; using System.Runtime.InteropServices; public class OcGuard { [DllImport(\"user32.dll\")] public static extern IntPtr GetForegroundWindow(); [DllImport(\"user32.dll\")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid); [DllImport(\"user32.dll\")] public static extern bool ShowWindow(IntPtr h, int n); [DllImport(\"user32.dll\")] public static extern int GetClassName(IntPtr h, StringBuilder sb, int max); }'",
      "$h=[OcGuard]::GetForegroundWindow(); if($h -eq [IntPtr]::Zero){exit 0}",
      "[uint32]$p=0; [OcGuard]::GetWindowThreadProcessId($h,[ref]$p)|Out-Null",
      "$proc=Get-Process -Id $p; $pn=if($proc){$proc.ProcessName.ToLower()}else{''}",
      "$sb=New-Object System.Text.StringBuilder 128; [OcGuard]::GetClassName($h,$sb,128)|Out-Null; $cls=$sb.ToString()",
      "$ok=($pn -eq 'explorer' -and $cls -eq '#32770') -or ($pn -like 'dingtalk*') -or ($pn -like 'wemeet*') -or ($pn -like 'easinote*') -or ($pn -like 'seewo*') -or ($pn -like 'classin*') -or ($pn -like 'zoom*') -or ($pn -like 'lark*') -or ($pn -like 'zhixu*') -or ($pn -eq 'electron') -or ($pn -eq 'ctfmon') -or ($pn -eq 'textinputhost')",
      "if(-not $ok){ [OcGuard]::ShowWindow($h, 6)|Out-Null }"
    ].join('\n');
    try { execFile('powershell.exe', ['-NoProfile', '-WindowStyle', 'Hidden', '-Command', ps], { windowsHide: true }, () => {}); } catch (_) {}
  }, 1200);
  if (wechatCountdownTimer) clearTimeout(wechatCountdownTimer);
  wechatCountdownTimer = setTimeout(() => { stopWechatCheckinSandbox(); }, limitMin * 60 * 1000 + 1500);
}

function startTimedUnlock(minutes, reason) {
  if (eyeRestTimer) { clearInterval(eyeRestTimer); eyeRestTimer = null; }
  if (remotePolicy.eye_rest_202020_enabled) {
    eyeRestTimer = setInterval(() => { showEyeRest202020Window(); }, 20 * 60 * 1000);
  }
  const mins = Math.max(1, Math.min(240, Number(minutes) || 20));
  unlockExpiresAt = Date.now() + mins * 60 * 1000;
  saveUnlockSession(unlockExpiresAt);
  unlockWarnedTwoMin = false;
  closeLockScreenSafely();
  showUnlockCountdownHud(unlockExpiresAt);
  if (unlockCountdownTimer) { clearInterval(unlockCountdownTimer); unlockCountdownTimer = null; }
  if (tray) {
    try { tray.setToolTip(`${PRODUCT_NAME} · 剩余使用时间 ${mins} 分钟`); } catch (_) {}
  }
  unlockCountdownTimer = setInterval(() => {
    const leftMs = unlockExpiresAt - Date.now();
    if (leftMs <= 0) {
      clearInterval(unlockCountdownTimer);
      unlockCountdownTimer = null;
      clearUnlockSession();
      closeUnlockCountdownHud();
      if (tray) { try { tray.setToolTip(`${PRODUCT_NAME} V${PRODUCT_VERSION} · 学习锁屏守护中`); } catch (_) {} }
      flushActiveAppUsage();
      createLockScreenWindow(`本次 ${mins} 分钟电脑使用时长已结束，请重新完成打卡或用积分兑换使用时间`);
      return;
    }
    const leftMin = Math.ceil(leftMs / 60000);
    if (tray) {
      try { tray.setToolTip(`${PRODUCT_NAME} · 剩余电脑使用时间 ${leftMin} 分钟`); } catch (_) {}
    }
    if (!unlockWarnedTwoMin && leftMs <= 2 * 60 * 1000 && win && !win.isDestroyed()) {
      unlockWarnedTwoMin = true;
      try {
        if (Notification && Notification.isSupported()) {
          new Notification({ title: '⏰ 还有 2 分钟就要自动锁屏啦', body: '请提前保存正在做的作业或文档，准备休息一下眼睛哦！' }).show();
        }
      } catch (_) {}
      dialog.showMessageBox(win, {
        type: 'info',
        title: PRODUCT_NAME + ' 使用时长提醒',
        message: '⏰ 本次电脑使用时间还剩不到 2 分钟',
        detail: '请及时保存正在学习的资料，时间到后将自动锁回学习打卡页面。',
        buttons: ['知道了'],
        noLink: true
      }).catch(() => {});
    }
  }, 5000);
  if (unlockCountdownTimer && typeof unlockCountdownTimer.unref === 'function') unlockCountdownTimer.unref();
}

function dispatchDesktopToolAction(act, params) {
  const a = String(act || '').toLowerCase();
  if (a === 'lock') createLockScreenWindow();
  else if (a === 'lock-cfg') createLockConfigWindow();
  else if (a === 'auto-pair') {
    const code = (params && params.get('code') || '').trim();
    if (code) autoPairWithCode(code);
  }
  else if (a === 'save-pair') {
    const devId = Number((params && params.get('device_id')) || 0);
    const devKey = String((params && params.get('key')) || '').trim();
    const devName = String((params && params.get('name')) || '').trim();
    if (devKey) {
      const c = readConfig();
      saveConfig({ ...c, lockQuiz: { ...(c.lockQuiz || {}), deviceId: devId || (c.lockQuiz && c.lockQuiz.deviceId) || 0, deviceKey: devKey, deviceName: devName || (c.lockQuiz && c.lockQuiz.deviceName) || '' } });
      startRemoteControlPoller();
      if (win && !win.isDestroyed()) {
        win.webContents.executeJavaScript('window.__zxPcBound=true;').catch(() => {});
      }
    }
  }
  else if (a === 'keyboard') openTouchKeyboard();
  else if (a === 'vol-up') adjustSystemVolume('up');
  else if (a === 'vol-down') adjustSystemVolume('down');
  else if (a === 'vol-mute') adjustSystemVolume('mute');
  else if (a === 'check-update') triggerManualUpdateCheck();
  else if (a === 'install-update') {
    executePendingUpdateInstall();
  }
  else if (a === 'dismiss-update') {
    cancelAutoInstallCountdown();
    inPageUpdState = null;
    pushInPageUpdateOverlay();
  }
  else if (a === 'timed-unlock') startTimedUnlock(Number(params && params.get('min')) || 20, '积分兑换');
  else if (a === 'xiaodou') openXiaodou((params && params.get('mode')) || 'homework');
  else if (a === 'about') {
    dialog.showMessageBox(win || undefined, {
      type: 'info',
      title: '关于 ' + PRODUCT_NAME,
      message: `${PRODUCT_NAME} V${PRODUCT_VERSION}`,
      detail: `版权所有 © 2026 ${PRODUCT_NAME}\n协议版本：${TERMS_VERSION}\n官网地址：${DEFAULT_URL}`
    }).catch(() => {});
  }
}

function lockStatePath() {
  return path.join(app.getPath('userData'), 'lock_state.json');
}

// Windows 任务栏隐藏、防切屏键盘钩子、看门狗、音量与系统软键盘已拆分至 desktop/src/kiosk_guard.js

function grantMediaPermissions(ses) {
  if (!ses || ses._zhixuMediaGranted) return;
  ses._zhixuMediaGranted = true;
  const allowed = new Set(['media', 'audioCapture', 'videoCapture', 'microphone', 'camera', 'speaker-selection', 'fullscreen', 'notifications', 'mediaKeySystem']);
  try {
    ses.setPermissionRequestHandler((_wc, permission, callback) => {
      callback(allowed.has(permission));
    });
    ses.setPermissionCheckHandler((_wc, permission) => {
      return allowed.has(permission);
    });
    if (typeof ses.setDevicePermissionHandler === 'function') {
      ses.setDevicePermissionHandler(() => true);
    }
  } catch (_) {}
}

function hashPin(pin) {
  return crypto.createHash('sha256').update('zhixu-lock:' + String(pin || '')).digest('hex');
}

app.setName(PRODUCT_NAME);
// 允许无手势自动播放语音/听写/音效，并放行麦克风与多摄像头采集
try {
  app.commandLine.appendSwitch('autoplay-policy', 'no-user-gesture-required');
  app.commandLine.appendSwitch('enable-speech-dispatcher');
} catch (_) {}
if (process.platform === 'win32') app.setAppUserModelId('cc.zhixu.ai');
try {
  if (!app.isDefaultProtocolClient('zhixuai')) {
    app.setAsDefaultProtocolClient('zhixuai');
  }
} catch (_) {}

function configPath() {
  return path.join(app.getPath('userData'), 'config.json');
}
function readConfig() {
  try { return JSON.parse(fs.readFileSync(configPath(), 'utf8')); }
  catch (_) { return {}; }
}
function saveConfig(data) {
  fs.mkdirSync(path.dirname(configPath()), { recursive: true });
  fs.writeFileSync(configPath(), JSON.stringify(data, null, 2), { mode: 0o600 });
}
function validTheme(value) {
  return ['blue', 'eye', 'dark', 'system'].includes(value) ? value : 'blue';
}
function validBaseUrl(value) {
  try {
    const u = new URL(value);
    return (u.protocol === 'https:' ||
      (u.protocol === 'http:' && ['localhost', '127.0.0.1'].includes(u.hostname))) &&
      !u.username && !u.password;
  } catch (_) { return false; }
}
function consentIsCurrent(cfg) {
  return cfg.acceptedTermsVersion === TERMS_VERSION &&
    cfg.acceptedPrivacyVersion === PRIVACY_VERSION &&
    Boolean(cfg.consentAcceptedAt);
}

async function syncBrandFromServer(baseUrl) {
  if (!validBaseUrl(baseUrl) || typeof fetch !== 'function') return;
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 5000);
  try {
    const response = await fetch(baseUrl.replace(/\/$/, '') + '/api/v1/brand', {
      method: 'GET',
      headers: { Accept: 'application/json' },
      cache: 'no-store',
      signal: controller.signal
    });
    if (!response.ok) return;
    const payload = await response.json();
    const nextName = cleanBrandName(payload && payload.name);
    if (!nextName || nextName === PRODUCT_NAME) return;
    PRODUCT_NAME = nextName;
    app.setName(PRODUCT_NAME);
// 允许无手势自动播放语音/听写/音效，并放行麦克风与多摄像头采集
try {
  app.commandLine.appendSwitch('autoplay-policy', 'no-user-gesture-required');
  app.commandLine.appendSwitch('enable-speech-dispatcher');
} catch (_) {}
    if (win && !win.isDestroyed()) win.setTitle(`${PRODUCT_NAME} · V${PRODUCT_VERSION}`);
    // Keep the stable app ID so changing the visible brand does not break in-place upgrades.
    if (process.platform === 'win32') app.setAppUserModelId('cc.zhixu.ai');
  } catch (error) {
    console.warn('[Zhixu AI brand sync]', error && error.message ? error.message : 'unavailable');
  } finally {
    clearTimeout(timeout);
  }
}
const DESKTOP_SESSION_PARTITION = 'persist:zhixu-ai-desktop';

function desktopHomeUrl(baseUrl) {
  try {
    const target = new URL(baseUrl);
    const lockCfg = (readConfig().lockQuiz) || {};
    if (lockCfg.deviceKey) {
      target.pathname = '/desktop/bound';
      target.search = '?device_token=' + encodeURIComponent(lockCfg.deviceKey);
      target.hash = '';
      return target.toString();
    }
    if (target.pathname === '/' || target.pathname === '') {
      target.pathname = '/desktop';
      target.search = '';
      target.hash = '';
    }
    return target.toString();
  } catch (_) {
    return baseUrl;
  }
}

function buildDesktopMenu() {
  // Desktop top menu bar permanently removed per product UX requirement.
  try { Menu.setApplicationMenu(null); } catch (_) {}
}

function attachInAppDownloadHandler(targetWin) {
  const ses = targetWin.webContents.session;
  if (ses._zhixuDownloadAttached) return;
  ses._zhixuDownloadAttached = true;
  ses.on('will-download', (_event, item) => {
    const fileName = item.getFilename() || 'zhixu-download';
    item.on('updated', (_e, state) => {
      if (state === 'progressing' && !targetWin.isDestroyed()) {
        const total = item.getTotalBytes();
        if (total > 0) targetWin.setProgressBar(Math.min(1, item.getReceivedBytes() / total));
      }
    });
    item.once('done', (_e, state) => {
      if (!targetWin.isDestroyed()) targetWin.setProgressBar(-1);
      if (state === 'completed') {
        const savedPath = item.getSavePath();
        dialog.showMessageBox(targetWin.isDestroyed() ? undefined : targetWin, {
          type: 'info',
          title: '下载完成',
          message: `${fileName} 已下载完成`,
          detail: savedPath ? `保存位置：${savedPath}` : '',
          buttons: ['打开所在文件夹', '好的'],
          defaultId: 0,
          cancelId: 1,
          noLink: true
        }).then((res) => {
          if (res.response === 0 && savedPath) shell.showItemInFolder(savedPath);
        }).catch(() => {});
      }
    });
  });
}

function createMainWindow(url, locale = 'zh', theme = 'blue') {
  theme = validTheme(theme);
  const windowIcon = fs.existsSync(WINDOW_ICON) ? WINDOW_ICON : undefined;
  win = new BrowserWindow({
    width: 1440, height: 920, minWidth: 1024, minHeight: 680,
    title: `${PRODUCT_NAME} · V${PRODUCT_VERSION}`,
    ...(windowIcon ? { icon: windowIcon } : {}),
    backgroundColor: '#fdfbf7',
    autoHideMenuBar: true,
    webPreferences: {
      partition: DESKTOP_SESSION_PARTITION,
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      preload: path.join(__dirname, 'preload.js')
    }
  });
  try { Menu.setApplicationMenu(null); } catch (_) {}
  try { win.removeMenu(); } catch (_) {}
  win.setMenuBarVisibility(false);
  // 启动后自动最大化，防止窗口缩在桌面中间露出桌面图标与其它软件
  try { win.maximize(); } catch (_) {}
  win.webContents.on('did-finish-load', () => {
    const isBound = Boolean((readConfig().lockQuiz || {}).deviceKey);
    win.webContents.executeJavaScript(`window.__zxPcBound=${isBound ? 'true' : 'false'};`).catch(() => {});
    applyEyeCareOverlayToWindow(win, eyeCareEnabled);
    if (inPageUpdState) pushInPageUpdateOverlay();
  });
  grantMediaPermissions(win.webContents.session);
  attachInAppDownloadHandler(win);
  // Handle in-page hash commands (#__zx_cmd=keyboard|vol-up|vol-down|lock|check-update|about)
  // Using hash commands avoids Windows "Get an app to open this link" OS protocol popups completely!
  win.webContents.on('did-navigate-in-page', (_event, target) => {
    try {
      const idx = target.indexOf('#__zx_cmd=');
      if (idx < 0) return;
      const raw = target.slice(idx + '#__zx_cmd='.length);
      const sepIdx = raw.search(/[?&]/);
      const act = sepIdx >= 0 ? raw.slice(0, sepIdx) : raw;
      const params = sepIdx >= 0 ? new URLSearchParams(raw.slice(sepIdx + 1)) : new URLSearchParams();
      dispatchDesktopToolAction(act, params);
      win.webContents.executeJavaScript("history.replaceState(null,'',location.pathname+location.search);").catch(() => {});
    } catch (_) {}
  });
  win.webContents.on('will-navigate', (event, target) => {
    if (!target.startsWith('zhixu-tool://') && !target.startsWith('zhixuai://')) return;
    event.preventDefault();
    try {
      const u = new URL(target);
      dispatchDesktopToolAction(u.hostname, u.searchParams);
    } catch (_) {}
  });
  const cookies = win.webContents.session.cookies;
  Promise.all([
    cookies.set({ url, name: 'zhixu_locale', value: locale === 'en' ? 'en' : 'zh', path: '/', secure: url.startsWith('https://'), sameSite: 'lax' }),
    cookies.get({ url, name: 'zhixu_theme' }),
    cookies.get({ url, name: 'zhixu_theme_updated' })
  ]).then(async ([, themeCookies, updatedCookies]) => {
    const cfg = readConfig();
    const cookieTheme = validTheme(themeCookies[0] && themeCookies[0].value);
    const cookieUpdatedAt = Number(updatedCookies[0] && updatedCookies[0].value) || 0;
    const configUpdatedAt = Number(cfg.themeUpdatedAt) || 0;
    const selectedTheme = cookieUpdatedAt > configUpdatedAt ? cookieTheme : theme;
    const updatedAt = Math.max(cookieUpdatedAt, configUpdatedAt) || Date.now();
    const themeCookieExpiry = Math.floor(Date.now() / 1000) + 31536000;
    saveConfig({ ...cfg, theme: selectedTheme, themeUpdatedAt: updatedAt });
    await Promise.all([
      cookies.set({ url, name: 'zhixu_theme', value: selectedTheme, path: '/', expirationDate: themeCookieExpiry, secure: url.startsWith('https://'), sameSite: 'lax' }),
      cookies.set({ url, name: 'zhixu_theme_updated', value: String(updatedAt), path: '/', expirationDate: themeCookieExpiry, secure: url.startsWith('https://'), sameSite: 'lax' })
    ]);
    if (win && !win.isDestroyed()) win.loadURL(desktopHomeUrl(url));
  }).catch((error) => {
    console.warn('[Zhixu AI preference cookies]', error && error.message ? error.message : 'unavailable');
    if (win && !win.isDestroyed()) win.loadURL(desktopHomeUrl(url));
  });
  win.webContents.setWindowOpenHandler(({ url: target }) => {
    if (target.startsWith('https://')) shell.openExternal(target);
    return { action: 'deny' };
  });
  // Friendly branded offline page with 5s auto-reconnect instead of blank error page
  win.webContents.on('did-fail-load', (_event, errorCode, errorDesc, validatedURL, isMainFrame) => {
    if (!isMainFrame || errorCode === -3 || !validatedURL || validatedURL.startsWith('data:')) return;
    const retryTarget = validatedURL.startsWith('http') ? validatedURL : desktopHomeUrl(url);
    const offlineHtml = `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>${PRODUCT_NAME} · 正在重连</title>
<style>body{margin:0;height:100vh;display:flex;align-items:center;justify-content:center;background:#f3f6fb;font:15px "Microsoft YaHei",sans-serif;color:#0f172a;text-align:center}
.box{max-width:440px;background:#fff;border:1px solid #dbeafe;border-radius:24px;padding:38px 32px;box-shadow:0 16px 42px rgba(37,99,235,.08)}
h2{margin:12px 0 8px;font-size:20px}p{margin:0 0 18px;color:#64748b;font-size:13.5px;line-height:1.7}
button{border:0;border-radius:999px;background:#2563eb;color:#fff;padding:10px 24px;font-weight:800;font-size:14px;cursor:pointer}</style></head>
<body><div class="box"><div style="font-size:48px">🌐</div><h2>网络连接暂时中断</h2>
<p>无法连接到 ${PRODUCT_NAME} 云端（${String(errorDesc || errorCode).replace(/</g, '')}），系统将在 <strong id="sec">5</strong> 秒后自动为您重连…</p>
<button onclick="location.href=${JSON.stringify(retryTarget)}">🔄 立即重连</button></div>
<script>let s=5;setInterval(()=>{s--;const el=document.getElementById('sec');if(el)el.textContent=Math.max(0,s);if(s<=0)location.href=${JSON.stringify(retryTarget)};},1000);</script></body></html>`;
    if (win && !win.isDestroyed()) {
      win.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(offlineHtml));
    }
  });
  // 前台窗口点 X 关闭时始终最小化隐藏到后台常驻运行，确保远程管控、心跳过滤与防沉迷 24 小时持续在线不掉线！
  win.on('close', (e) => {
    if (!appIsQuitting) {
      e.preventDefault();
      win.hide();
    }
  });
  win.on('closed', () => { win = null; });
  createSystemTray(url);
}

function createSystemTray(baseUrl) {
  if (tray || !fs.existsSync(WINDOW_ICON)) return;
  try {
    tray = new Tray(WINDOW_ICON);
    tray.setToolTip(`${PRODUCT_NAME} V${PRODUCT_VERSION} · 后台守护运行中（关闭窗口不离线）`);
    const menu = Menu.buildFromTemplate([
      { label: `🏠 打开 ${PRODUCT_NAME}`, click: () => { if (win && !win.isDestroyed()) { win.show(); win.focus(); } else { openApplication().catch(() => {}); } } },
      { label: '🔒 立即进入学习锁屏', click: () => createLockScreenWindow() },
      { label: '⌨ 呼出触屏软键盘', click: () => openTouchKeyboard() },
      { label: '🔄 检查并同步更新', click: () => triggerManualUpdateCheck() },
      { type: 'separator' },
      {
        label: '🚪 退出客户端（需家长授权）',
        click: () => {
          const lcfg = (readConfig().lockQuiz) || {};
          if (lcfg.deviceKey) {
            dialog.showMessageBox(win || undefined, {
              type: 'info',
              title: '守护运行中',
              message: '本机已绑定家长守护，禁止直接退出后台服务',
              detail: '前台窗口可随时关闭，后台将持续保持在线守护。如需彻底退出或解绑，请家长在「电脑绑定与远程管控」页面解绑本机，或在锁屏通过隐形入口验证退出。'
            }).catch(() => {});
            return;
          }
          appIsQuitting = true;
          setLockGuardianState(false);
          app.quit();
        }
      }
    ]);
    tray.setContextMenu(menu);
    tray.on('click', () => {
      if (win && !win.isDestroyed()) {
        if (win.isVisible()) win.focus();
        else { win.show(); win.focus(); }
      }
    });
  } catch (_) {
    tray = null;
  }
}
function createConsentWindow(locale = 'zh') {
  locale = locale === 'en' ? 'en' : 'zh';
  const theme = validTheme(readConfig().theme);
  // Missing optional branding assets must never prevent the app from starting.
  let logo = '';
  try {
    if (fs.existsSync(ICON_PNG)) logo = fs.readFileSync(ICON_PNG).toString('base64');
  } catch (error) {
    console.warn('[Zhixu AI startup] optional logo unavailable:', error && error.message ? error.message : 'read failed');
  }
  const logoMarkup = logo ? `<img src="data:image/png;base64,${logo}" alt="知序 AI Logo">` : '<div class="brand-fallback" aria-hidden="true">知</div>';
  const html = `<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>欢迎使用知序 AI</title>
<style>
:root{--page-bg:#fdfbf7;--card-bg:#fffdf8;--ink:#1e293b;--muted:#64748b;--line:#efe9dc;--notice-bg:#fff7ed;--notice-line:#fed7aa;--primary:#0f9d7a}
:root[data-consent-theme="eye"]{--page-bg:#f4f8f2;--card-bg:#fbfdf9;--ink:#29392e;--muted:#526657;--line:#dce6d7;--notice-bg:#ecfdf5;--notice-line:#bbf7d0;--primary:#0f9d7a}
:root[data-consent-theme="dark"]{--page-bg:#111827;--card-bg:#1f2937;--ink:#e5edf7;--muted:#bac7d8;--line:#334155;--notice-bg:#172b45;--notice-line:#29496d;--primary:#10b981}
*{box-sizing:border-box}body{margin:0;background:var(--page-bg);background-image:radial-gradient(rgba(180,165,140,.24) 1.15px,transparent 1.15px);background-size:22px 22px;font:15px "PingFang SC","Microsoft YaHei UI",-apple-system,BlinkMacSystemFont,sans-serif;color:var(--ink);padding:28px}
main{max-width:700px;margin:0 auto;background:var(--card-bg);border:1px solid var(--line);border-radius:24px;padding:30px;box-shadow:0 14px 40px rgba(120,100,70,.08)}
.brand{display:flex;align-items:center;gap:14px;margin-bottom:20px;flex-wrap:wrap}.locale,.theme{margin-left:auto;font-size:12px;color:var(--muted);white-space:nowrap}.locale select,.theme select{border:1px solid var(--line);border-radius:8px;padding:7px;background:var(--card-bg);color:var(--ink)}.brand img,.brand-fallback{width:62px;height:62px}.brand-fallback{display:grid;place-items:center;border-radius:16px;background:var(--primary);color:#fff;font-size:30px;font-weight:800}.brand h1{font-size:25px;margin:0}.sub{color:var(--muted);margin-top:4px}
h2{font-size:18px;margin:22px 0 8px}.intro{color:var(--muted);line-height:1.75}
.notice{background:var(--notice-bg);border:1px solid var(--notice-line);border-radius:12px;padding:13px 15px;line-height:1.7;margin:16px 0}
.checks{display:grid;gap:13px;margin:20px 0}.check{display:flex;align-items:flex-start;gap:10px;line-height:1.65}.check input{margin-top:5px;width:17px;height:17px;accent-color:var(--primary);flex:none}
a{color:var(--primary);text-decoration:none}a:hover{text-decoration:underline}
.actions{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-top:22px}.version{font-size:12px;color:var(--muted)}
button{border:0;border-radius:10px;padding:12px 24px;background:var(--primary);color:white;font-weight:600;font-size:15px;cursor:pointer}
button:disabled{background:#a8b7d2;cursor:not-allowed}.foot{font-size:12px;color:var(--muted);margin-top:17px;line-height:1.6}
</style></head><body><main>
<div class="brand">${logoMarkup}<div><h1>知序 AI</h1><div class="sub" id="subtitle">家庭学习管理平台 · 桌面客户端</div></div><label class="locale">Language <select id="language"><option value="zh">简体中文</option><option value="en">English</option></select></label><label class="theme">主题 Theme <select id="theme"><option value="blue">经典蓝 / Classic blue</option><option value="eye">护眼绿 / Eye comfort</option><option value="dark">深色模式 / Dark</option><option value="system">跟随系统 / System</option></select></label></div>
<h2 id="welcome">欢迎使用知序 AI</h2>
<p class="intro" id="intro">桌面客户端与知序 AI 网页版使用同一账号和在线数据。首次使用前，请阅读并确认以下协议与隐私事项。</p>
<div class="notice"><b id="privacyTitle">儿童隐私说明</b><br><span id="privacyText">孩子照片仅用于家长或监护人主动使用的家庭学习管理功能，不用于广告、公开展示或出售。照片可能保存在系统部署的存储及必要的数据备份中。启用第三方 AI 或云服务时，应以系统公布的隐私政策及专项告知为准。</span></div>
<div class="checks">
<label class="check"><input id="terms" type="checkbox"><span id="termsText">我已阅读并同意 <a href="${TERMS_URL}" target="_blank">《用户协议》</a></span></label>
<label class="check"><input id="privacy" type="checkbox"><span id="privacyConsentText">我已阅读并同意 <a href="${PRIVACY_URL}" target="_blank">《隐私政策》</a>，并知悉儿童照片及个人信息的处理说明。</span></label>
</div>
<div class="actions"><span class="version">知序 AI V${PRODUCT_VERSION} · 协议版本 ${TERMS_VERSION}</span><button id="continue" disabled>同意并继续</button></div>
<div class="foot" id="foot">如不同意以上协议，请关闭本程序。你也可以随时在登录页面重新查阅协议。首次启动确认保存在当前桌面用户配置中；登录后仍需按网页端要求完成账号协议确认。</div>
</main><script>
const t=document.getElementById('terms'),p=document.getElementById('privacy'),b=document.getElementById('continue'),language=document.getElementById('language'),theme=document.getElementById('theme');
const copy={
en:{subtitle:'Family Learning Platform · Desktop Client',welcome:'Welcome to Zhixu AI',intro:'The desktop app and web version share the same account and online data. Please review and accept the following agreements before first use.',privacyTitle:'Children’s privacy',privacyText:'Children’s photos are used only for family learning features actively initiated by a parent or guardian. They are not used for advertising, public display, or sale. Photos may be stored on the deployed system and in necessary backups. Any third-party AI or cloud processing must follow the published privacy notice.',termsLead:'I have read and agree to the ',termsLink:'Terms of Service',privacyLead:'I have read and agree to the ',privacyLink:'Privacy Policy',privacyTail:' and understand how children’s photos and personal information are handled.',continue:'Agree and continue',foot:'If you do not agree, close this application. You can review the agreements again from the sign-in page. This confirmation is stored for the current desktop user; the web app may require a separate account-level confirmation.'},
zh:{subtitle:'家庭学习管理平台 · 桌面客户端',welcome:'欢迎使用知序 AI',intro:'桌面客户端与知序 AI 网页版使用同一账号和在线数据。首次使用前，请阅读并确认以下协议与隐私事项。',privacyTitle:'儿童隐私说明',privacyText:'孩子照片仅用于家长或监护人主动使用的家庭学习管理功能，不用于广告、公开展示或出售。照片可能保存在系统部署的存储及必要的数据备份中。启用第三方 AI 或云服务时，应以系统公布的隐私政策及专项告知为准。',termsLead:'我已阅读并同意 ',termsLink:'《用户协议》',privacyLead:'我已阅读并同意 ',privacyLink:'《隐私政策》',privacyTail:'，并知悉儿童照片及个人信息的处理说明。',continue:'同意并继续',foot:'如不同意以上协议，请关闭本程序。你也可以随时在登录页面重新查阅协议。首次启动确认保存在当前桌面用户配置中；登录后仍需按网页端要求完成账号协议确认。'}
};
function applyLocale(value){
 const x=copy[value==='en'?'en':'zh'];
 document.documentElement.lang=value==='en'?'en':'zh-CN';
 ['subtitle','welcome','intro','privacyTitle','privacyText','foot'].forEach(k=>{document.getElementById(k).textContent=x[k]});
 document.getElementById('termsText').firstChild.textContent=x.termsLead;
 document.querySelector('#termsText a').textContent=x.termsLink;
 document.getElementById('privacyConsentText').firstChild.textContent=x.privacyLead;
 document.querySelector('#privacyConsentText a').textContent=x.privacyLink;
 document.getElementById('privacyConsentText').lastChild.textContent=x.privacyTail;
 b.textContent=x.continue;
}
language.value='${locale}';
applyLocale(language.value);
function applyTheme(value){
 const mode=['blue','eye','dark','system'].includes(value)?value:'blue';
 const prefersDark=window.matchMedia&&window.matchMedia('(prefers-color-scheme: dark)').matches;
 const effective=mode==='system'?(prefersDark?'dark':'blue'):mode;
 document.documentElement.setAttribute('data-consent-theme',effective);
}
theme.value='${theme}';applyTheme(theme.value);
theme.addEventListener('change',()=>location.href='zhixu-consent://theme?mode='+encodeURIComponent(theme.value));
if(window.matchMedia){const mq=window.matchMedia('(prefers-color-scheme: dark)');const onChange=()=>{if(theme.value==='system')applyTheme('system')};if(mq.addEventListener)mq.addEventListener('change',onChange);else if(mq.addListener)mq.addListener(onChange)}
language.addEventListener('change',()=>location.href='zhixu-consent://locale?lang='+encodeURIComponent(language.value));
function update(){b.disabled=!(t.checked&&p.checked)}
t.addEventListener('change',update);p.addEventListener('change',update);
b.addEventListener('click',()=>{if(t.checked&&p.checked)location.href='zhixu-consent://accept?terms=1&privacy=1&lang='+encodeURIComponent(language.value)});
</script></body></html>`;
  const consentWindow = new BrowserWindow({
    width: 780, height: 760, minWidth: 700, minHeight: 680,
    resizable: true, title: `${PRODUCT_NAME} · ${locale === 'en' ? 'First-use confirmation' : '首次使用确认'}`,
    ...(fs.existsSync(WINDOW_ICON) ? { icon: WINDOW_ICON } : {}), autoHideMenuBar: true,
    webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true }
  });
  win = consentWindow;
  consentWindow.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(html));
  consentWindow.webContents.setWindowOpenHandler(({ url: target }) => {
    if (target === TERMS_URL || target === PRIVACY_URL) shell.openExternal(target);
    return { action: 'deny' };
  });
  consentWindow.webContents.on('will-navigate', (event, target) => {
    if (!target.startsWith('zhixu-consent://')) return;
    event.preventDefault();
    if (target.startsWith('zhixu-consent://theme')) {
      try {
        const selected = new URL(target).searchParams.get('mode');
        if (['blue', 'eye', 'dark', 'system'].includes(selected)) {
          const cfg = readConfig();
          const updatedAt = Date.now();
          saveConfig({ ...cfg, theme: selected, themeUpdatedAt: updatedAt });
          consentWindow.webContents.executeJavaScript("theme.value='" + selected + "'; applyTheme('" + selected + "');").catch(() => {});
        }
      } catch (_) {}
      return;
    }
    if (target.startsWith('zhixu-consent://locale')) {
      try {
        const selected = new URL(target).searchParams.get('lang');
        if (selected === 'en' || selected === 'zh') {
          const cfg = readConfig();
          saveConfig({ ...cfg, locale: selected });
          consentWindow.webContents.executeJavaScript("language.value='" + selected + "'; applyLocale('" + selected + "');").catch(() => {});
        }
      } catch (_) {}
      return;
    }
    if (!target.startsWith('zhixu-consent://accept')) return;
    let accepted = false;
    try {
      const u = new URL(target);
      accepted = u.searchParams.get('terms') === '1' && u.searchParams.get('privacy') === '1';
      var acceptedLocale = u.searchParams.get('lang') === 'en' ? 'en' : 'zh';
    } catch (_) {}
    if (!accepted) return;
    const cfg = readConfig();
    saveConfig({
      ...cfg,
      locale: acceptedLocale || locale,
      theme: validTheme(cfg.theme || theme),
      themeUpdatedAt: Number(cfg.themeUpdatedAt) || Date.now(),
      acceptedTermsVersion: TERMS_VERSION,
      acceptedPrivacyVersion: PRIVACY_VERSION,
      consentAcceptedAt: new Date().toISOString(),
      serverUrl: validBaseUrl(cfg.serverUrl) ? cfg.serverUrl.replace(/\/$/, '') : DEFAULT_URL
    });
    const serverUrl = validBaseUrl(cfg.serverUrl) ? cfg.serverUrl.replace(/\/$/, '') : DEFAULT_URL;
    win = null;
    consentWindow.close();
    const acceptedConfig = readConfig();
    createMainWindow(serverUrl, acceptedConfig.locale || locale, acceptedConfig.theme || theme);
  });
  consentWindow.on('closed', () => {
    if (win === consentWindow) win = null;
    if (!consentIsCurrent(readConfig())) app.quit();
  });
}

let updateWin = null;
let lastPromptedVersion = '';
let manualUpdateCheck = false;

function openUpdateProgressWindow(version) {
  if (updateWin && !updateWin.isDestroyed()) {
    updateWin.show();
    updateWin.focus();
    return;
  }
  const html = `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>知序 AI · 自动同步更新</title>
<style>
*{box-sizing:border-box}body{margin:0;height:100vh;background:#f8fbff;font:14px "Microsoft YaHei","PingFang SC",sans-serif;color:#0f172a;display:flex;align-items:center;justify-content:center;padding:18px}
.card{width:100%;background:#fff;border:1px solid #dbeafe;border-radius:18px;padding:20px 22px;box-shadow:0 10px 28px rgba(37,99,235,.08)}
.head{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px}
.title{font-size:16px;font-weight:900;color:#172554}
.ver{font-size:12px;font-weight:800;color:#1d4ed8;background:#eff6ff;padding:3px 9px;border-radius:999px}
.status{font-size:13px;color:#475569;margin-bottom:10px;min-height:20px}
.bar-bg{width:100%;height:12px;background:#e2e8f0;border-radius:999px;overflow:hidden}
.bar-fill{width:2%;height:100%;background:linear-gradient(90deg,#2563eb,#06b6d4);border-radius:999px;transition:width .25s ease}
.meta{display:flex;justify-content:space-between;font-size:12px;color:#64748b;margin-top:7px;font-variant-numeric:tabular-nums}
.btns{display:flex;gap:8px;justify-content:flex-end;margin-top:16px}
button{border:0;border-radius:10px;padding:8px 16px;font-size:13px;font-weight:800;cursor:pointer}
.b-sec{background:#f1f5f9;color:#475569}.b-pri{background:#2563eb;color:#fff;display:none}
</style></head><body><div class="card">
  <div class="head"><span class="title">🚀 正在同步知序 AI 新版本</span><span class="ver">V${PRODUCT_VERSION} → V${version}</span></div>
  <div class="status" id="st">正在连接官方更新服务器，准备自动下载…</div>
  <div class="bar-bg"><div class="bar-fill" id="fill"></div></div>
  <div class="meta"><span id="pct">0%</span><span id="spd">等待传输…</span></div>
  <div class="btns">
    <button class="b-sec" onclick="location.hash='#__zx_upd=hide&t='+Date.now()">后台继续下载</button>
    <button class="b-pri" id="btnInstall" onclick="location.hash='#__zx_upd=install&t='+Date.now()">🚀 立即重启并完成安装</button>
  </div>
</div><script>
window.__updProgress=(pct,transferredMB,totalMB,speedMB)=>{
  document.getElementById('fill').style.width=pct+'%';
  document.getElementById('pct').textContent=pct+'%（'+transferredMB+' / '+totalMB+' MB）';
  document.getElementById('spd').textContent=speedMB+' MB/s';
  document.getElementById('st').textContent='正在后台自动下载新版本，无需前往网页手动下载…';
};
window.__updReady=(v)=>{
  document.getElementById('fill').style.width='100%';
  document.getElementById('pct').textContent='100% · 下载完成';
  document.getElementById('spd').textContent='校验通过';
  document.getElementById('st').textContent='✅ 新版本 V'+v+' 已就绪！点击下方按钮立即重启升级。';
  document.getElementById('btnInstall').style.display='inline-block';
};
window.__updErr=(msg)=>{
  document.getElementById('st').textContent='⚠ 更新下载中断：'+msg;
  document.getElementById('st').style.color='#b91c1c';
};
</script></body></html>`;
  updateWin = new BrowserWindow({
    width: 470, height: 245, resizable: false, minimizable: false, maximizable: false,
    parent: (win && !win.isDestroyed()) ? win : undefined,
    title: `${PRODUCT_NAME} · 自动更新`,
    ...(fs.existsSync(WINDOW_ICON) ? { icon: WINDOW_ICON } : {}),
    autoHideMenuBar: true,
    webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true }
  });
  if (process.platform !== 'darwin') {
    try { updateWin.removeMenu(); } catch (_) {}
    updateWin.setMenuBarVisibility(false);
  }
  updateWin.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(html));
  const handleUpdAction = (act) => {
    if (act === 'hide' && updateWin && !updateWin.isDestroyed()) {
      updateWin.hide();
    } else if (act === 'install') {
      setLockGuardianState(false);
      autoUpdater.quitAndInstall(false, true);
    }
  };
  updateWin.webContents.on('did-navigate-in-page', (_event, target) => {
    const idx = target.indexOf('#__zx_upd=');
    if (idx < 0) return;
    const act = target.slice(idx + '#__zx_upd='.length).split('&')[0];
    handleUpdAction(act);
  });
  updateWin.webContents.on('will-navigate', (event, target) => {
    if (!target.startsWith('zhixu-upd://')) return;
    event.preventDefault();
    handleUpdAction(new URL(target).hostname);
  });
  updateWin.on('closed', () => { updateWin = null; });
}

let inPageUpdState = null;
function pushInPageUpdateOverlay() {
  const targets = [win, lockWin].filter(w => w && !w.isDestroyed());
  if (!targets.length) return;
  const st = inPageUpdState;
  if (!st) {
    targets.forEach(w => { w.webContents.executeJavaScript("var e=document.getElementById('__zxAppUpdBar');if(e)e.remove();").catch(() => {}); });
    return;
  }
  const js = `(function(s){
    var el=document.getElementById('__zxAppUpdBar');
    if(!el){
      el=document.createElement('div');
      el.id='__zxAppUpdBar';
      el.style.cssText='position:fixed;right:20px;bottom:20px;z-index:99999;width:360px;max-width:92vw;background:rgba(15,23,42,.95);backdrop-filter:blur(10px);color:#fff;border:1px solid rgba(96,165,250,.45);border-radius:16px;padding:14px 16px;box-shadow:0 16px 42px rgba(15,23,42,.38);font-family:"PingFang SC","Microsoft YaHei UI",sans-serif';
      document.body.appendChild(el);
    }
    var pct=Math.max(0,Math.min(100,Number(s.pct||0)));
    var btnHtml='';
    if(s.phase==='ready'){
      btnHtml='<div style="display:flex;gap:8px;justify-content:flex-end;margin-top:10px">'
        +'<button type="button" onclick="location.hash=\\'#__zx_cmd=dismiss-update&t=\\'+Date.now()" style="border:0;border-radius:9px;padding:6px 12px;font-size:12px;font-weight:700;background:rgba(255,255,255,.12);color:#cbd5e1;cursor:pointer">稍后</button>'
        +'<button type="button" onclick="location.hash=\\'#__zx_cmd=install-update&t=\\'+Date.now()" style="border:0;border-radius:9px;padding:6px 14px;font-size:12px;font-weight:800;background:linear-gradient(90deg,#2563eb,#06b6d4);color:#fff;cursor:pointer">🚀 立即重启安装</button></div>';
    }else if(s.phase==='error'){
      btnHtml='<div style="display:flex;gap:8px;justify-content:flex-end;margin-top:10px;flex-wrap:wrap">'
        +'<button type="button" onclick="location.hash=\\'#__zx_cmd=dismiss-update&t=\\'+Date.now()" style="border:0;border-radius:9px;padding:5px 11px;font-size:12px;background:rgba(255,255,255,.12);color:#cbd5e1;cursor:pointer">关闭</button>'
        +'<a href="'+(s.dlUrl||'/downloads/windows')+'" style="text-decoration:none;border-radius:9px;padding:5px 12px;font-size:12px;font-weight:700;background:#f59e0b;color:#0f172a">⬇ 直接下载安装包</a>'
        +'<button type="button" onclick="location.hash=\\'#__zx_cmd=check-update&t=\\'+Date.now()" style="border:0;border-radius:9px;padding:5px 12px;font-size:12px;font-weight:700;background:#2563eb;color:#fff;cursor:pointer">重试</button></div>';
    }
    var notesHtml = (Array.isArray(s.notes) && s.notes.length)
      ? '<div style="margin-top:8px;padding:7px 9px;border-radius:10px;background:rgba(255,255,255,.07);font-size:11.5px;color:#e2e8f0;line-height:1.55">✨ ' + s.notes.slice(0,2).map(function(x){return String(x).replace(/</g,'&lt;');}).join('<br>✨ ') + '</div>'
      : '';
    el.innerHTML='<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:6px">'
      +'<span style="font-size:13.5px;font-weight:800">'+s.title+'</span>'
      +'<span style="font-size:11px;color:#93c5fd;font-weight:700">'+(s.ver?'V'+s.ver:'')+'</span></div>'
      +'<div style="font-size:12px;color:#cbd5e1;margin-bottom:8px">'+s.desc+'</div>'
      +'<div style="height:8px;background:rgba(255,255,255,.14);border-radius:999px;overflow:hidden">'
      +'<div style="height:100%;width:'+pct+'%;background:linear-gradient(90deg,#3b82f6,#06b6d4);border-radius:999px;transition:width .25s ease"></div></div>'
      +'<div style="display:flex;justify-content:space-between;font-size:11px;color:#94a3b8;margin-top:5px"><span>'+s.leftMeta+'</span><span>'+s.rightMeta+'</span></div>'
      +notesHtml+btnHtml;
  })(${JSON.stringify(st)});`;
  targets.forEach(w => { w.webContents.executeJavaScript(js).catch(() => {}); });
}

function triggerManualUpdateCheck() {
  if (!app.isPackaged || process.platform !== 'win32') {
    inPageUpdState = {
      phase: 'latest', ver: PRODUCT_VERSION, pct: 100,
      title: '✅ 当前客户端版本信息',
      desc: `当前版本 V${PRODUCT_VERSION}，可前往下载中心获取最新安装包。`,
      leftMeta: '100%', rightMeta: '已检查'
    };
    pushInPageUpdateOverlay();
    setTimeout(() => { inPageUpdState = null; pushInPageUpdateOverlay(); }, 4000);
    return;
  }
  manualUpdateCheck = true;
  lastPromptedVersion = '';
  inPageUpdState = {
    phase: 'checking', ver: PRODUCT_VERSION, pct: 12,
    title: '🔄 正在同步检测知序 AI 新版本',
    desc: '正在连接官方统一更新接口并清理旧页面缓存…',
    leftMeta: '检测中…', rightMeta: '请稍候'
  };
  pushInPageUpdateOverlay();
  if (win && !win.isDestroyed()) {
    win.webContents.session.clearCache().catch(() => {});
  }
  autoUpdater.checkForUpdates().catch(() => {
    manualUpdateCheck = false;
    inPageUpdState = {
      phase: 'latest', ver: PRODUCT_VERSION, pct: 100,
      title: '✅ 已是最新版本',
      desc: `当前已是最新版 V${PRODUCT_VERSION}，网页缓存已同步刷新。`,
      leftMeta: '100%', rightMeta: '无需升级'
    };
    pushInPageUpdateOverlay();
    setTimeout(() => { inPageUpdState = null; pushInPageUpdateOverlay(); }, 3500);
  });
}

let directInstallerPath = '';
let autoInstallTimer = null;
let idleUpdateWaitTimer = null;
let directFallbackBusy = false;
let isInstallingUpdate = false;

function cancelAutoInstallCountdown() {
  if (autoInstallTimer) {
    clearInterval(autoInstallTimer);
    autoInstallTimer = null;
  }
  if (idleUpdateWaitTimer) {
    clearInterval(idleUpdateWaitTimer);
    idleUpdateWaitTimer = null;
  }
}

function postUpdateRestorePath() {
  return path.join(app.getPath('userData'), 'post_update_restore.json');
}

// 全屏更新保护屏模块已拆分至 desktop/src/updater_shield.js

function executePendingUpdateInstall() {
  cancelAutoInstallCountdown();
  const wasLockedBeforeUpdate = Boolean(lockActive || (lockWin && !lockWin.isDestroyed()) || (remoteLockWin && !remoteLockWin.isDestroyed()));
  try {
    fs.mkdirSync(path.dirname(postUpdateRestorePath()), { recursive: true });
    fs.writeFileSync(postUpdateRestorePath(), JSON.stringify({ wasLocked: wasLockedBeforeUpdate, ts: Date.now() }), { mode: 0o600 });
  } catch (_) {}
  isInstallingUpdate = true;
  appIsQuitting = true;
  const targetVer = (inPageUpdState && inPageUpdState.ver) || '';
  const hasDirect = Boolean(directInstallerPath && fs.existsSync(directInstallerPath));
  // 0 毫秒立即弹出 Electron 全屏更新保护屏 + 拉起独立 .ps1 系统级更新保护屏，确保更新全程无空窗、100% 自动重启！
  showImmediateUpdateShieldWin(targetVer, setWindowsTaskbarHidden);
  launchUpdateProtectionShield(targetVer, hasDirect ? directInstallerPath : '', wasLockedBeforeUpdate);
  lockActive = false;
  try { fs.unlinkSync(lockStatePath()); } catch (_) {}
  if (lockWin && !lockWin.isDestroyed()) { try { lockWin.destroy(); } catch (_) {} lockWin = null; }
  if (remoteLockWin && !remoteLockWin.isDestroyed()) { try { remoteLockWin.destroy(); } catch (_) {} remoteLockWin = null; }
  if (tray) { try { tray.destroy(); } catch (_) {} tray = null; }
  if (hasDirect) {
    setTimeout(() => app.exit(0), 1200);
    return;
  }
  try {
    setTimeout(() => { autoUpdater.quitAndInstall(true, true); }, 1100);
  } catch (e) {
    console.error('[Zhixu AI updater] quitAndInstall failed', e);
    setTimeout(() => app.exit(0), 1200);
  }
}

function startAutoInstallCountdown(ver, notes) {
  cancelAutoInstallCountdown();
  // 若非手动点更新，空闲 30 秒无人操作（且不在微信/网课沙盒中）即自动拉起保护屏静默升级并重启
  const isBusyNow = () => {
    try {
      const idleSec = (powerMonitor && typeof powerMonitor.getSystemIdleTime === 'function') ? powerMonitor.getSystemIdleTime() : 0;
      return wechatSandboxActive || idleSec < 30;
    } catch (_) { return false; }
  };
  if (!manualUpdateCheck && isBusyNow()) {
    inPageUpdState = {
      phase: 'ready', ver, pct: 100, notes: notes || [],
      title: '⏳ 新版本已下载就绪（空闲 30s 自动升级）',
      desc: `知序 AI V${ver} 已下载完成，空闲 30 秒后将自动开启全屏更新保护屏静默安装并自动重启。`,
      leftMeta: '100% · 等待空闲',
      rightMeta: '30s 空闲自动升'
    };
    pushInPageUpdateOverlay();
    idleUpdateWaitTimer = setInterval(() => {
      if (!isBusyNow()) {
        clearInterval(idleUpdateWaitTimer);
        idleUpdateWaitTimer = null;
        startAutoInstallCountdown(ver, notes);
      }
    }, 5000);
    return;
  }
  let sec = 5;
  const push = () => {
    inPageUpdState = {
      phase: 'ready', ver, pct: 100, notes: notes || [],
      title: '🛡 即将开启更新保护屏升级',
      desc: `知序 AI V${ver} 将在 ${sec} 秒后开启全屏保护屏静默升级，升级完成自动恢复…`,
      leftMeta: '100% · 保护屏升级',
      rightMeta: `${sec}s 后升级`
    };
    pushInPageUpdateOverlay();
  };
  push();
  autoInstallTimer = setInterval(() => {
    sec -= 1;
    if (sec <= 0) {
      executePendingUpdateInstall();
      return;
    }
    push();
  }, 1000);
}

function compareSemverStr(a, b) {
  const pa = String(a || '0').replace(/^v/i, '').split('.').map(n => parseInt(n, 10) || 0);
  const pb = String(b || '0').replace(/^v/i, '').split('.').map(n => parseInt(n, 10) || 0);
  for (let i = 0; i < Math.max(pa.length, pb.length); i++) {
    const da = pa[i] || 0, db = pb[i] || 0;
    if (da > db) return 1;
    if (da < db) return -1;
  }
  return 0;
}

async function runDirectFallbackUpdate(reason) {
  if (directFallbackBusy) return;
  directFallbackBusy = true;
  const baseUrl = validBaseUrl(readConfig().serverUrl) ? readConfig().serverUrl.replace(/\/$/, '') : DEFAULT_URL;
  try {
    let manifest = null;
    for (let attempt = 1; attempt <= 3; attempt++) {
      try {
        const resp = await fetch(`${baseUrl}/api/client/release-manifest?platform=windows&_t=${Date.now()}`, { cache: 'no-store', signal: AbortSignal.timeout(8000) });
        if (resp.ok) { manifest = await resp.json(); break; }
      } catch (_) {}
      await new Promise(r => setTimeout(r, attempt * 1200));
    }
    // 兜底：若 manifest 接口临时波动，自动解析 latest.yml 获取最新版本号与安装包路径
    if (!manifest || !manifest.ok || !manifest.version) {
      try {
        const ymlResp = await fetch(`${baseUrl}/downloads/desktop/win/latest.yml?_t=${Date.now()}`, { cache: 'no-store', signal: AbortSignal.timeout(8000) });
        if (ymlResp.ok) {
          const ymlText = await ymlResp.text();
          const mVer = ymlText.match(/^version:\s*([^\s\r\n]+)/m);
          const mPath = ymlText.match(/^path:\s*([^\s\r\n]+)/m);
          if (mVer && mVer[1]) {
            const v = mVer[1].trim().replace(/^v/i, '');
            const fname = (mPath && mPath[1]) ? mPath[1].trim() : `ZhixuAI-Setup-${v}-x64.exe`;
            const ghRaw = `https://github.com/kevinkuang17-hub/zhixu-ai/releases/download/v${v}/${fname}`;
            manifest = {
              ok: true, version: v, changelog: [],
              target: {
                download_url: `${baseUrl}/downloads/windows`,
                mirrors: [`https://ghfast.top/${ghRaw}`, `https://gh-proxy.com/${ghRaw}`, `https://ghproxy.net/${ghRaw}`, `${baseUrl}/downloads/windows`]
              }
            };
          }
        }
      } catch (_) {}
    }
    if (!manifest || !manifest.ok || !manifest.version) {
      throw new Error('无法拉取官方更新清单，请检查网络连接');
    }
    const targetVer = String(manifest.version);
    if (compareSemverStr(targetVer, PRODUCT_VERSION) <= 0) {
      if (manualUpdateCheck) {
        manualUpdateCheck = false;
        inPageUpdState = {
          phase: 'latest', ver: PRODUCT_VERSION, pct: 100,
          title: '✅ 当前已是最新版本',
          desc: `版本 V${PRODUCT_VERSION} 已是最新，页面缓存已同步刷新。`,
          leftMeta: '100%', rightMeta: '已是最新'
        };
        pushInPageUpdateOverlay();
        setTimeout(() => { inPageUpdState = null; pushInPageUpdateOverlay(); }, 3500);
      }
      return;
    }
    const dlPath = (manifest.target && manifest.target.download_url) || '/downloads/windows';
    const originUrl = /^https?:\/\//i.test(dlPath) ? dlPath : (baseUrl + dlPath);
    const mirrorList = (manifest.target && Array.isArray(manifest.target.mirrors) && manifest.target.mirrors.length)
      ? manifest.target.mirrors
      : [originUrl];
    // 自动优选最快的可用加速镜像（国内镜像优先，失效自动秒切源站）
    let dlUrl = originUrl;
    for (const cand of mirrorList) {
      try {
        const probe = await fetch(cand, { method: 'HEAD', redirect: 'follow', signal: AbortSignal.timeout(4500) });
        if (probe.ok && Number(probe.headers.get('content-length') || 0) > 5 * 1024 * 1024) {
          dlUrl = cand;
          break;
        }
      } catch (_) {}
    }
    inPageUpdState = {
      phase: 'downloading', ver: targetVer, pct: 6, notes: manifest.changelog || [],
      title: '🚀 自动切换高速直连通道升级',
      desc: `正在自动下载知序 AI V${targetVer} 完整安装包（断点自愈通道）…`,
      leftMeta: '连接中…', rightMeta: '高速通道'
    };
    pushInPageUpdateOverlay();
    const outFile = path.join(app.getPath('temp'), `ZhixuAI-AutoUpdate-${targetVer}.exe`);
    // 清理历史残留的旧版安装包，始终跨版本直跳最新完整版（A -> E 一步到位，绝不逐版升级）
    try {
      const tmpDir = app.getPath('temp');
      fs.readdirSync(tmpDir).forEach((fn) => {
        if (/^ZhixuAI-AutoUpdate-.*\.exe$/i.test(fn) && fn !== path.basename(outFile)) {
          try { fs.unlinkSync(path.join(tmpDir, fn)); } catch (_) {}
        }
      });
    } catch (_) {}
    const t0 = Date.now();
    let received = 0;
    let lastPush = 0;
    const reportProg = (totalBytes) => {
      const now = Date.now();
      if (now - lastPush < 260) return;
      lastPush = now;
      const pct = totalBytes > 0 ? Math.min(99, Math.round((received / totalBytes) * 100)) : Math.min(95, 10 + Math.round(received / 1048576));
      const spd = (received / 1048576 / Math.max(0.2, (now - t0) / 1000)).toFixed(1);
      if (win && !win.isDestroyed()) win.setProgressBar(pct / 100);
      inPageUpdState = {
        phase: 'downloading', ver: targetVer, pct, notes: manifest.changelog || [],
        title: '🚀 6 线程极速通道同步新版本',
        desc: '多线程并行加速下载中，完成后将在空闲时开启保护屏升级…',
        leftMeta: `${pct}%（${(received / 1048576).toFixed(1)}${totalBytes ? ' / ' + (totalBytes / 1048576).toFixed(1) : ''} MB）`,
        rightMeta: `${spd} MB/s`
      };
      pushInPageUpdateOverlay();
    };

    // 优先探测是否支持 Range 多线程分片加速（6 线程并行下载，提速 4–6 倍）
    let parallelOk = false;
    try {
      const headResp = await fetch(dlUrl, { method: 'HEAD', redirect: 'follow' });
      const totalHead = Number(headResp.headers.get('content-length') || 0);
      const acceptRanges = String(headResp.headers.get('accept-ranges') || '').toLowerCase();
      if (headResp.ok && totalHead > 4 * 1024 * 1024 && acceptRanges !== 'none') {
        const CONC = 6;
        const chunkSz = Math.ceil(totalHead / CONC);
        const fd = fs.openSync(outFile, 'w');
        try {
          await Promise.all(Array.from({ length: CONC }, async (_, idx) => {
            const start = idx * chunkSz;
            const end = Math.min(totalHead - 1, start + chunkSz - 1);
            if (start > end) return;
            const r = await fetch(dlUrl, { headers: { Range: `bytes=${start}-${end}` }, redirect: 'follow' });
            if (r.status !== 206 || !r.body) throw new Error('range_not_206');
            const rd = r.body.getReader();
            let pos = start;
            while (true) {
              const { value, done } = await rd.read();
              if (done) break;
              if (value) {
                const buf = Buffer.from(value);
                fs.writeSync(fd, buf, 0, buf.length, pos);
                pos += buf.length;
                received += buf.length;
                reportProg(totalHead);
              }
            }
          }));
          parallelOk = true;
        } finally {
          try { fs.closeSync(fd); } catch (_) {}
        }
      }
    } catch (_) {
      parallelOk = false;
      received = 0;
    }

    if (!parallelOk) {
      const fallbackUrls = Array.from(new Set([dlUrl, ...mirrorList, originUrl]));
      let singleOk = false;
      let lastErr = null;
      for (const tryUrl of fallbackUrls) {
        try {
          received = 0;
          const dlResp = await fetch(tryUrl, { redirect: 'follow', signal: AbortSignal.timeout(180000) });
          if (!dlResp.ok || !dlResp.body) throw new Error(`HTTP ${dlResp.status}`);
          const total = Number(dlResp.headers.get('content-length') || 0);
          const ws = fs.createWriteStream(outFile);
          const reader = dlResp.body.getReader();
          while (true) {
            const { value, done } = await reader.read();
            if (done) break;
            if (value) {
              ws.write(Buffer.from(value));
              received += value.byteLength;
              reportProg(total);
            }
          }
          await new Promise((resolve, reject) => { ws.on('finish', resolve); ws.on('error', reject); ws.end(); });
          const stCheck = fs.statSync(outFile);
          if (stCheck && stCheck.size >= 5 * 1024 * 1024) { singleOk = true; break; }
        } catch (errTry) {
          lastErr = errTry;
        }
      }
      if (!singleOk) throw new Error(`所有镜像与源站下载均失败 (${lastErr ? lastErr.message : 'network'})`);
    }
    const stat = fs.statSync(outFile);
    if (!stat || stat.size < 5 * 1024 * 1024) throw new Error('安装包不完整，将在稍后自动重试');
    directInstallerPath = outFile;
    if (win && !win.isDestroyed()) {
      win.setProgressBar(-1);
      win.setTitle(`${PRODUCT_NAME} · V${PRODUCT_VERSION}`);
    }
    startAutoInstallCountdown(targetVer, manifest.changelog || []);
  } catch (err) {
    console.error('[Zhixu AI updater] direct fallback failed:', err, 'origin:', reason);
    if (win && !win.isDestroyed()) {
      win.setProgressBar(-1);
      win.setTitle(`${PRODUCT_NAME} · V${PRODUCT_VERSION}`);
    }
    inPageUpdState = {
      phase: 'error', ver: PRODUCT_VERSION, pct: 0,
      title: '⚠ 网络波动，1 分钟后将自动重试更新',
      desc: (err && err.message) ? String(err.message).slice(0, 70) : '网络连接异常',
      leftMeta: '自动重试中', rightMeta: '也可点右侧下载'
    };
    pushInPageUpdateOverlay();
    setTimeout(() => { directFallbackBusy = false; runDirectFallbackUpdate('retry'); }, 60 * 1000);
    return;
  }
  directFallbackBusy = false;
}

function configureAutoUpdates() {
  // Only the packaged Windows build has a published generic update feed.
  if (!app.isPackaged || process.platform !== 'win32') return;

  autoUpdater.autoDownload = false;
  autoUpdater.autoInstallOnAppQuit = true;
  autoUpdater.allowDowngrade = false;
  try { autoUpdater.disableDifferentialDownload = true; } catch (_) {}
  try { autoUpdater.verifyUpdateCodeSignature = false; } catch (_) {}

  let downloadingVer = '';
  autoUpdater.on('error', (error) => {
    console.error('[Zhixu AI updater] primary channel error, switching to direct fallback:', error);
    const msg = (error && error.message) ? String(error.message).slice(0, 70) : '主通道异常';
    // 不再直接报错放弃！自动无感切换高速直连安装包下载与静默升级通道
    runDirectFallbackUpdate(msg).catch(() => {});
  });

  autoUpdater.on('update-not-available', () => {
    if (manualUpdateCheck) {
      manualUpdateCheck = false;
      inPageUpdState = {
        phase: 'latest', ver: PRODUCT_VERSION, pct: 100,
        title: '✅ 当前已是最新版本',
        desc: `版本 V${PRODUCT_VERSION} 无需升级，已为您同步最新页面缓存。`,
        leftMeta: '100%', rightMeta: '已是最新'
      };
      pushInPageUpdateOverlay();
      setTimeout(() => { inPageUpdState = null; pushInPageUpdateOverlay(); }, 3500);
    }
  });

  autoUpdater.on('update-available', (info) => {
    downloadingVer = info && info.version ? String(info.version) : '';
    manualUpdateCheck = false;
    if (!downloadingVer || downloadingVer === PRODUCT_VERSION) return;
    if (lastPromptedVersion === downloadingVer) return;
    lastPromptedVersion = downloadingVer;
    // 直接启用 6 线程分片并行加速通道下载，彻底告别单线程 0.2 MB/s 龟速
    runDirectFallbackUpdate('parallel-6x').catch(() => {
      try { autoUpdater.downloadUpdate().catch(() => {}); } catch (_) {}
    });
  });

  autoUpdater.on('download-progress', (progress) => {
    const pct = Math.max(0, Math.min(100, Math.round(progress.percent || 0)));
    const trMB = ((progress.transferred || 0) / 1048576).toFixed(1);
    const totMB = ((progress.total || 0) / 1048576).toFixed(1);
    const spdMB = ((progress.bytesPerSecond || 0) / 1048576).toFixed(1);
    if (win && !win.isDestroyed()) {
      win.setProgressBar(pct / 100);
      win.setTitle(`${PRODUCT_NAME} · 正在同步更新 V${downloadingVer} (${pct}%)`);
    }
    inPageUpdState = {
      phase: 'downloading', ver: downloadingVer, pct,
      title: '🚀 正在同步知序 AI 新版本',
      desc: `正在自动下载安装包，完成后一键重启生效（无需手动去网页下载）`,
      leftMeta: `${pct}%（${trMB} / ${totMB} MB）`,
      rightMeta: `${spdMB} MB/s`
    };
    pushInPageUpdateOverlay();
  });

  autoUpdater.on('update-downloaded', (info) => {
    const ver = (info && info.version) ? String(info.version) : downloadingVer;
    if (win && !win.isDestroyed()) {
      win.setProgressBar(-1);
      win.setTitle(`${PRODUCT_NAME} · V${PRODUCT_VERSION}`);
    }
    directInstallerPath = '';
    startAutoInstallCountdown(ver, []);
  });

  const check = () => autoUpdater.checkForUpdates().catch((error) => {
    console.error('[Zhixu AI updater] check failed, invoking direct fallback', error);
    runDirectFallbackUpdate('check-failed').catch(() => {});
  });
  setTimeout(check, 2500);
  const timer = setInterval(check, 15 * 60 * 1000);
  if (timer && typeof timer.unref === 'function') timer.unref();
}

let lastServerReleaseKey = '';
let lastNotifiedNonWinVer = '';
function startLiveSyncWatcher() {
  const plat = process.platform === 'win32' ? 'windows' : (process.platform === 'darwin' ? 'macos' : 'linux');
  const poll = async () => {
    const cfg = readConfig();
    const origin = validBaseUrl(cfg.serverUrl) ? cfg.serverUrl.replace(/\/$/, '') : DEFAULT_URL;
    const ctrl = new AbortController();
    const to = setTimeout(() => ctrl.abort(), 5000);
    try {
      const apiUrl = `${origin}/api/client/release-manifest?platform=${plat}&current_version=${encodeURIComponent(PRODUCT_VERSION)}&_t=${Date.now()}`;
      const res = await fetch(apiUrl, {
        headers: { Accept: 'application/json', 'Cache-Control': 'no-cache' },
        signal: ctrl.signal
      });
      if (!res.ok) return;
      const data = await res.json();
      const nextKey = String((data && data.release_key) || (data && data.version) || '');
      if (!nextKey) return;
      if (!lastServerReleaseKey) {
        lastServerReleaseKey = nextKey;
      } else if (nextKey !== lastServerReleaseKey) {
        lastServerReleaseKey = nextKey;
        // Silently refresh web cache without popping up duplicate overlapping dialogs!
        if (win && !win.isDestroyed()) {
          await win.webContents.session.clearCache().catch(() => {});
        }
      }
      // Unified multi-platform binary update coordination:
      if (data && data.has_update && data.version && data.version !== PRODUCT_VERSION) {
        if (process.platform === 'win32' && app.isPackaged) {
          if (lastPromptedVersion !== String(data.version)) {
            autoUpdater.checkForUpdates().catch(() => {});
          }
        } else if (data.target && data.target.download_url && lastNotifiedNonWinVer !== String(data.version)) {
          lastNotifiedNonWinVer = String(data.version);
          inPageUpdState = {
            phase: 'error', ver: String(data.version), pct: 100,
            dlUrl: data.target.download_url,
            title: `🚀 发现全平台统一新版 V${data.version}`,
            desc: 'macOS / Linux 新版安装包已同步发布，点击下方「直接下载安装包」即可一键升级。',
            leftMeta: '全端同步发布', rightMeta: plat.toUpperCase()
          };
          pushInPageUpdateOverlay();
        }
      }
    } catch (_) {
    } finally {
      clearTimeout(to);
    }
  };
  setTimeout(poll, 5000);
  const t = setInterval(poll, 60 * 1000);
  if (t && typeof t.unref === 'function') t.unref();
}

async function autoPairWithCode(code) {
  const baseUrl = validBaseUrl(readConfig().serverUrl) ? readConfig().serverUrl.replace(/\/$/, '') : DEFAULT_URL;
  const showToast = (msg, ok) => {
    if (!win || win.isDestroyed()) return;
    const js = `(function(m,ok){
      var t=document.getElementById('__zxBindToast');
      if(t)t.remove();
      t=document.createElement('div');
      t.id='__zxBindToast';
      t.style.cssText='position:fixed;left:50%;top:18px;transform:translateX(-50%);z-index:99999;padding:11px 20px;border-radius:999px;font-size:13.5px;font-weight:800;color:#fff;box-shadow:0 12px 32px rgba(15,23,42,.32);background:'+(ok?'linear-gradient(90deg,#059669,#10b981)':'#dc2626');
      t.textContent=m;
      document.body.appendChild(t);
      setTimeout(function(){if(t)t.remove();},4500);
    })(${JSON.stringify(msg)},${ok ? 'true' : 'false'});`;
    win.webContents.executeJavaScript(js).catch(() => {});
  };
  try {
    const resp = await fetch(baseUrl + '/api/lockquiz/pair', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ code, hostname: os.hostname(), client_version: PRODUCT_VERSION })
    });
    const data = await resp.json();
    if (!resp.ok || !data.ok) {
      showToast('⚠ 绑定失败：' + ((data && data.error) || '配对码无效'), false);
      return;
    }
    const c = readConfig();
    saveConfig({ ...c, lockQuiz: { ...(c.lockQuiz || {}), deviceId: data.device_id, deviceKey: data.key, deviceName: data.name || '' } });
    startRemoteControlPoller();
    if (win && !win.isDestroyed()) {
      win.webContents.executeJavaScript('window.__zxPcBound=true;').catch(() => {});
    }
    showToast(`🎉 当前电脑已成功绑定为「${data.name || '学习电脑'}」！支持 5 秒远程锁屏与打卡控制`, true);
  } catch (err) {
    showToast('⚠ 绑定连接异常：' + (err && err.message ? err.message : '网络错误'), false);
  }
}

function createLockConfigWindow() {
  if (lockConfigWin && !lockConfigWin.isDestroyed()) { lockConfigWin.focus(); return; }
  const cfg = readConfig();
  const lockCfg = cfg.lockQuiz || {};
  const html = `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>孩子学习锁屏与设备配对</title>
<style>
body{margin:0;background:#fdfbf7;background-image:radial-gradient(#e6e0d4 1.15px,transparent 1.15px);background-size:22px 22px;font:14px "PingFang SC","Microsoft YaHei UI",sans-serif;color:#1e293b;padding:20px}
.box{max-width:560px;margin:0 auto;background:#fffdf8;border:1px solid #efe9dc;border-radius:20px;padding:22px;box-shadow:0 10px 28px rgba(120,100,70,.08)}
h2{margin:0 0 6px;font-size:19px}p.sub{margin:0 0 16px;color:#64748b;font-size:12.5px}
label{display:block;font-weight:700;font-size:12.5px;margin:12px 0 5px}
input[type=text],input[type=password],input[type=number]{width:100%;padding:9px 12px;border:1px solid #e4ddd0;border-radius:10px;font-size:13.5px;box-sizing:border-box}
.row{display:flex;gap:8px;align-items:center}
.chk{display:flex;align-items:center;gap:8px;font-weight:600;margin-top:10px;cursor:pointer}
button{border:0;border-radius:10px;padding:9px 16px;font-weight:700;cursor:pointer;font-size:13px}
.btn-p{background:#0f9d7a;color:#fff}.btn-w{background:#f97316;color:#fff}.btn-l{background:#f1ece2;color:#334155}
.msg{margin-top:12px;padding:9px 12px;border-radius:10px;background:#ecfdf5;color:#047857;font-size:12.5px;display:none}
.msg.err{background:#fef2f2;color:#b91c1c}
</style></head><body><div class="box">
<h2>🔒 孩子学习自动锁屏与设备配对</h2>
<p class="sub">家长配置后，电脑可按计划进入学习锁屏，孩子完成摄像头人脸核验与线上答题打卡即可自动解锁并升级宠物。</p>
<label>1. 绑定设备（输入网页端「智能学习中心」生成的 8 位配对码）</label>
<div class="row"><input id="pairCode" type="text" placeholder="8 位配对码，例如 ABCD1234" maxlength="10"><button class="btn-p" id="btnPair">配对</button></div>
<div style="font-size:12px;color:#64748b;margin-top:4px" id="pairStatus">${lockCfg.deviceId ? '✅ 已配对设备：' + (lockCfg.deviceName || ('设备#' + lockCfg.deviceId)) : '⚪ 尚未配对（也可直接配置线上打卡链接使用）'}</div>
<label>2. 孩子线上打卡页链接（留空则默认进入电脑端学习首页）</label>
<input id="checkinUrl" type="text" placeholder="https://portal.aikstar.com/lq/q/..." value="${String(lockCfg.checkinUrl || '').replace(/"/g, '&quot;')}">
<label>3. 家长安全退出密码（锁屏时随时可用此密码安全退出，默认 123456）</label>
<input id="parentPin" type="password" placeholder="${lockCfg.pinHash ? '已设置密码（留空保持不变）' : '输入 4~12 位家长解锁密码'}">
<label>4. 自动锁屏提醒间隔（分钟，0 表示仅手动/开机锁屏）</label>
<input id="intervalMin" type="number" min="0" max="240" value="${Number(lockCfg.intervalMin || 0)}">
<label class="chk"><input id="lockOnStart" type="checkbox" ${lockCfg.lockOnStart ? 'checked' : ''}> 启动客户端时自动进入学习锁屏</label>
<label class="chk"><input id="requireFace" type="checkbox" ${lockCfg.requireFace !== false ? 'checked' : ''}> 打卡前启用摄像头人脸核验</label>
<label class="chk"><input id="autoLaunch" type="checkbox" ${lockCfg.autoLaunch ? 'checked' : ''}> Windows 开机自动启动知序 AI 学习助手</label>
<div class="row" style="margin-top:18px;justify-content:flex-end">
  <button class="btn-w" id="btnTestLock">🔒 立即测试锁屏</button>
  <button class="btn-p" id="btnSave">💾 保存设置</button>
</div>
<div class="msg" id="msg"></div>
</div><script>
const show=(t,e)=>{const m=document.getElementById('msg');m.textContent=t;m.className='msg'+(e?' err':'');m.style.display='block';};
window.__lockReply=(ok,txt,devName)=>{if(devName)document.getElementById('pairStatus').textContent='✅ 已配对设备：'+devName;show(txt,!ok);};
document.getElementById('btnPair').onclick=()=>{
  const code=document.getElementById('pairCode').value.trim();
  if(!code)return show('请输入 8 位配对码',true);
  location.hash='#__zx_lockcfg=pair?code='+encodeURIComponent(code)+'&_t='+Date.now();
};
document.getElementById('btnSave').onclick=()=>{
  const p=new URLSearchParams({
    checkinUrl:document.getElementById('checkinUrl').value.trim(),
    parentPin:document.getElementById('parentPin').value.trim(),
    intervalMin:String(Number(document.getElementById('intervalMin').value||0)),
    lockOnStart:document.getElementById('lockOnStart').checked?'1':'0',
    requireFace:document.getElementById('requireFace').checked?'1':'0',
    autoLaunch:document.getElementById('autoLaunch').checked?'1':'0',
    _t:String(Date.now())
  });
  location.hash='#__zx_lockcfg=save?'+p.toString();
};
document.getElementById('btnTestLock').onclick=()=>{location.hash='#__zx_lockcfg=enter?_t='+Date.now();};
</script></body></html>`;
  lockConfigWin = new BrowserWindow({
    width: 640, height: 680, resizable: true,
    title: `${PRODUCT_NAME} · 锁屏与配对设置`,
    ...(fs.existsSync(WINDOW_ICON) ? { icon: WINDOW_ICON } : {}),
    autoHideMenuBar: true,
    webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true }
  });
  if (process.platform !== 'darwin') {
    try { lockConfigWin.removeMenu(); } catch (_) {}
    lockConfigWin.setMenuBarVisibility(false);
  }
  lockConfigWin.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(html));
  const handleLockCfg = async (hostname, searchParams) => {
    const u = { hostname, searchParams };
    const reply = (ok, txt, devName) => {
      if (lockConfigWin && !lockConfigWin.isDestroyed()) {
        lockConfigWin.webContents.executeJavaScript(
          `window.__lockReply(${JSON.stringify(ok)}, ${JSON.stringify(txt)}, ${JSON.stringify(devName || '')});`
        ).catch(() => {});
      }
    };
    if (u.hostname === 'enter') { createLockScreenWindow(); return; }
    if (u.hostname === 'pair') {
      const code = (u.searchParams.get('code') || '').trim();
      const baseUrl = validBaseUrl(readConfig().serverUrl) ? readConfig().serverUrl.replace(/\/$/, '') : DEFAULT_URL;
      try {
        const resp = await fetch(baseUrl + '/api/lockquiz/pair', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ code, hostname: os.hostname(), client_version: PRODUCT_VERSION })
        });
        const data = await resp.json();
        if (!resp.ok || !data.ok) return reply(false, (data && data.error) || '配对失败');
        const c = readConfig();
        saveConfig({ ...c, lockQuiz: { ...(c.lockQuiz || {}), deviceId: data.device_id, deviceKey: data.key, deviceName: data.name || '' } });
        startRemoteControlPoller();
        reply(true, '设备配对成功！已连接家长远程管控，下次打开客户端将自动免登录进入学习空间。', data.name || ('设备#' + data.device_id));
        if (win && !win.isDestroyed()) {
          win.loadURL(baseUrl + '/desktop/bound?device_token=' + encodeURIComponent(data.key));
        }
      } catch (err) {
        reply(false, '连接服务器失败：' + (err && err.message ? err.message : '网络异常'));
      }
      return;
    }
    if (u.hostname === 'save') {
      const c = readConfig();
      const prev = c.lockQuiz || {};
      const rawUrl = (u.searchParams.get('checkinUrl') || '').trim();
      const next = {
        ...prev,
        checkinUrl: rawUrl === '' ? '' : (validBaseUrl(rawUrl) ? rawUrl : (prev.checkinUrl || '')),
        intervalMin: Math.max(0, Math.min(240, Number(u.searchParams.get('intervalMin') || 0))),
        lockOnStart: u.searchParams.get('lockOnStart') === '1',
        requireFace: u.searchParams.get('requireFace') !== '0',
        autoLaunch: u.searchParams.get('autoLaunch') === '1',
      };
      const pin = (u.searchParams.get('parentPin') || '').trim();
      if (pin.length >= 4) next.pinHash = hashPin(pin);
      saveConfig({ ...c, lockQuiz: next });
      try { if (process.platform === 'win32' && app.isPackaged) app.setLoginItemSettings({ openAtLogin: next.autoLaunch }); } catch (_) {}
      scheduleAutoLock();
      reply(true, '设置已保存并立即生效！');
    }
  };
  lockConfigWin.webContents.on('did-navigate-in-page', (_event, target) => {
    const idx = target.indexOf('#__zx_lockcfg=');
    if (idx < 0) return;
    const raw = target.slice(idx + '#__zx_lockcfg='.length);
    const qIdx = raw.indexOf('?');
    const host = qIdx >= 0 ? raw.slice(0, qIdx) : raw;
    const params = qIdx >= 0 ? new URLSearchParams(raw.slice(qIdx + 1)) : new URLSearchParams();
    handleLockCfg(host, params).catch(() => {});
  });
  lockConfigWin.webContents.on('will-navigate', (event, target) => {
    if (!target.startsWith('zhixu-lock://')) return;
    event.preventDefault();
    const u = new URL(target);
    handleLockCfg(u.hostname, u.searchParams).catch(() => {});
  });
  lockConfigWin.on('closed', () => { lockConfigWin = null; });
}

function reportLockStateToServer(isLocked) {
  try {
    const cfg = readConfig();
    const lcfg = cfg.lockQuiz || {};
    if (!lcfg.deviceKey) return;
    const baseUrl = validBaseUrl(cfg.serverUrl) ? cfg.serverUrl.replace(/\/$/, '') : DEFAULT_URL;
    fetch(`${baseUrl}/api/lockquiz/lock-state-sync`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Device-Key': lcfg.deviceKey },
      body: JSON.stringify({ device_token: lcfg.deviceKey, locked: !!isLocked, client_ver: PRODUCT_VERSION }),
      signal: AbortSignal.timeout(5000)
    }).catch(() => {});
  } catch (_) {}
}

function closeLockScreenSafely() {
  setLockGuardianState(false);
  reportLockStateToServer(false);
  if (lockFocusGuard) { clearInterval(lockFocusGuard); lockFocusGuard = null; }
  if (lockWin && !lockWin.isDestroyed()) {
    try { lockWin.setKiosk(false); } catch (_) {}
    try { lockWin.setClosable(true); } catch (_) {}
    lockWin.destroy();
  }
  lockWin = null;
  if (lockServer) { try { lockServer.close(); } catch (_) {} lockServer = null; }
}

function createLockScreenWindow(triggerReason = '', opts = {}) {
  clearUnlockSession();
  closeUnlockCountdownHud();
  flushActiveAppUsage();
  if (lockWin && !lockWin.isDestroyed()) { lockWin.focus(); return; }
  const cfg = readConfig();
  const lockCfg = cfg.lockQuiz || {};
  const hasCustomPin = Boolean(lockCfg.pinHash);
  const baseUrl = validBaseUrl(cfg.serverUrl) ? cfg.serverUrl.replace(/\/$/, '') : DEFAULT_URL;
  const defaultStudyUrl = lockCfg.deviceKey
    ? (baseUrl + '/desktop/bound?device_token=' + encodeURIComponent(lockCfg.deviceKey))
    : (baseUrl + '/lockquiz');
  const checkinUrl = validBaseUrl(lockCfg.checkinUrl) ? lockCfg.checkinUrl : defaultStudyUrl;
  const requireFace = (typeof opts.requireFace === 'boolean') ? opts.requireFace : (lockCfg.requireFace !== false);
  const reasonSafe = String(triggerReason || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const eyeShieldOn = remotePolicy.eye_care_enabled !== false;
  const html = `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>知序 AI · 学习打卡锁屏</title>
<style>
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{margin:0;height:100vh;width:100vw;overflow:hidden;overscroll-behavior:none;touch-action:manipulation;user-select:none;-webkit-user-select:none;background:linear-gradient(145deg,#0f172a 0%,#1e293b 45%,#0f172a 100%);font:15px "PingFang SC","Microsoft YaHei UI",sans-serif;color:#1e293b;display:flex;flex-direction:column}
.bar{display:flex;justify-content:space-between;align-items:center;padding:12px 26px;background:rgba(15,23,42,.88);border-bottom:1px solid rgba(148,163,184,.2);color:#fff;gap:12px;flex-shrink:0}
.tools{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.tbtn{border:1px solid rgba(148,163,184,.32);background:rgba(255,255,255,.1);color:#fff;border-radius:12px;padding:7px 14px;font-size:13px;font-weight:700;cursor:pointer;width:auto;margin:0}
.tbtn:hover,.tbtn:active{background:#2563eb;border-color:#60a5fa}
.clock{font-size:22px;font-weight:900;color:#38bdf8;font-variant-numeric:tabular-nums;margin-left:8px}
.main{flex:1;min-height:0;display:grid;grid-template-columns:238px 1fr;gap:16px;padding:14px 20px 18px;max-width:100%;width:100%;margin:0 auto;transition:grid-template-columns .22s ease}
.main.quiz-active{grid-template-columns:192px 1fr}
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
</style></head><body>
<div class="bar">
  <div id="zxStealthBrand" style="cursor:default"><div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap"><strong>🐾 知序 AI 电脑学习助手 · 专注打卡锁屏</strong><span style="padding:2px 9px;border-radius:999px;background:rgba(56,189,248,.22);border:1px solid rgba(56,189,248,.45);color:#7dd3fc;font-size:11.5px;font-weight:800">V${PRODUCT_VERSION}</span></div><div style="font-size:12px;color:#94a3b8">防误关 & 任务栏锁定守护已开启 · 选名字 → 刷脸核验 → 智学中心五科闯关解锁（支持键盘 1-4 / A-D 极速作答）</div></div>
  <div class="tools">
    <button class="tbtn" onclick="window.__openParentHub()" style="background:rgba(245,158,11,.34);border-color:#fbbf24;color:#fef3c7">⚙ 家长管理·人脸录入</button>
    <button class="tbtn" id="btnEyeToggle" onclick="window.__toggleEyeShield();window.__lockToast('🌿 已切换护眼滤镜模式')" style="background:rgba(16,185,129,.28);border-color:#34d399">${eyeShieldOn ? '👁 护眼已开' : '👁 护眼已关'}</button>
    <button class="tbtn" onclick="window.__openManualModal()" style="background:rgba(59,130,246,.28);border-color:#60a5fa">📖 手册·英语跟读</button>
    <button class="tbtn" onclick="window.__lockToast('🔄 正在检查最新版本…');location.hash='#__zx_lock=check-update&_t='+Date.now()" style="background:rgba(139,92,246,.28);border-color:#a78bfa">🔄 检查更新</button>
    <button class="tbtn" onclick="window.__toggleVkb();window.__lockToast('⌨ 已切换屏幕软键盘')">⌨ 软键盘</button>
    <button class="tbtn" onclick="window.__lockToast('🔉 音量已调低');location.hash='#__zx_lock=vol-down&_t='+Date.now()">🔉 音量-</button>
    <button class="tbtn" onclick="window.__lockToast('🔊 音量已调高');location.hash='#__zx_lock=vol-up&_t='+Date.now()">🔊 音量+</button>
    <button class="tbtn" onclick="window.__lockToast('🔇 已切换静音状态');location.hash='#__zx_lock=vol-mute&_t='+Date.now()">🔇 静音</button>
    <span class="clock" id="clk">--:--:--</span>
  </div>
</div>
<div id="zxLockToast" style="position:fixed;top:68px;left:50%;transform:translateX(-50%) translateY(-80px);z-index:9995;background:rgba(15,23,42,.92);color:#fef3c7;border:1px solid rgba(251,191,36,.5);border-radius:999px;padding:8px 20px;font-size:13px;font-weight:800;box-shadow:0 12px 30px rgba(0,0,0,.35);transition:transform .25s ease;pointer-events:none"></div>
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
      <button class="b-gray" type="button" onclick="window.__openParentHub('bypass')" style="margin-top:5px;padding:6px 8px;font-size:11px;background:#fef3c7;color:#92400e;border:1px solid #fde68a">🛠 管理员免人脸测试通道</button>
      <div class="redeem-grid" style="grid-template-columns:1fr;gap:5px;margin-top:6px">
        <button class="b-gray" id="btnRedeem" style="margin:0;padding:7px 6px;font-size:11.5px;background:#eff6ff;color:#1d4ed8;border:1px solid #bfdbfe">🪙 10分换20分钟</button>
        <button class="b-gray" id="btnRedeem40" style="margin:0;padding:7px 6px;font-size:11.5px;background:#f5f3ff;color:#6d28d9;border:1px solid #ddd6fe">🪙 20分换40分钟</button>
      </div>
    </div>
  </div>
  <div class="card" style="padding:22px 26px;justify-content:center" id="quizStageCard">
    <div id="quizLockedMask" style="text-align:center;padding:12px 16px;max-width:860px;width:100%;margin:0 auto">
      <div style="font-size:44px;margin-bottom:4px">🎯</div>
      <h2 style="margin:0 0 6px;font-size:26px;font-weight:900;color:#0f172a">智学中心 · 闯关答题与单元考试</h2>
      <p style="font-size:13.5px;color:#64748b;line-height:1.65;max-width:580px;margin:0 auto 14px">点击下方大按钮一键开始今日五科打卡（按年级自动出题），答对通关即放烟花开放电脑！</p>
      <div style="margin:0 auto 14px">
        <button type="button" onclick="window.__quickStartCheckin()" style="width:auto;margin:0;padding:13px 34px;border-radius:999px;background:linear-gradient(135deg,#2563eb,#4f46e5);color:#fff;font-size:16px;font-weight:900;box-shadow:0 12px 28px rgba(37,99,235,.32)">🚀 一键开始今日五科打卡（通关开放电脑）</button>
      </div>
      <div id="zxStreakBar" style="display:flex;justify-content:center;gap:6px;flex-wrap:wrap;margin:0 auto 16px"></div>
      <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:0 auto 18px;text-align:left">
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
        <button type="button" onclick="window.__openTasksModal()" style="margin:0;padding:16px 14px;border-radius:18px;background:#fff;color:#0f172a;border:1.5px solid #fde68a;box-shadow:0 8px 22px rgba(15,23,42,.06);display:flex;flex-direction:column;gap:6px;text-align:left">
          <div style="width:44px;height:44px;border-radius:13px;background:#fef3c7;display:flex;align-items:center;justify-content:center;font-size:22px">📋</div>
          <div style="font-size:15px;font-weight:900;color:#92400e">今日作业清单</div>
          <div style="font-size:11.5px;color:#64748b;line-height:1.45;font-weight:600">书面作业拍照/勾选完成即解锁电脑</div>
          <div style="margin-top:auto;padding-top:6px;font-size:12px;font-weight:800;color:#d97706">查看作业 →</div>
        </button>
        <button type="button" onclick="window.__openPomoModal()" style="margin:0;padding:16px 14px;border-radius:18px;background:#fff;color:#0f172a;border:1.5px solid #fbcfe8;box-shadow:0 8px 22px rgba(15,23,42,.06);display:flex;flex-direction:column;gap:6px;text-align:left">
          <div style="width:44px;height:44px;border-radius:13px;background:#fce7f3;display:flex;align-items:center;justify-content:center;font-size:22px">🍅</div>
          <div style="font-size:15px;font-weight:900;color:#9d174d">番茄专注自习钟</div>
          <div style="font-size:11.5px;color:#64748b;line-height:1.45;font-weight:600">写作业专注倒计时 + 白噪音赢积分</div>
          <div style="margin-top:auto;padding-top:6px;font-size:12px;font-weight:800;color:#db2777">开始专注 →</div>
        </button>
      </div>
      <div id="zxAuthAppsPanel" style="display:none;background:#fff;border:1.5px solid #e2e8f0;border-radius:20px;padding:18px 20px;margin:0 auto;box-shadow:0 10px 28px rgba(15,23,42,.06)">
        <div style="font-size:13px;font-weight:900;color:#1e293b;margin-bottom:12px;text-align:left">✨ 家长授权限时专区（仅显示家长已勾选授权的 APP · 未授权自动隐藏 · 超时自动锁回）</div>
        <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:12px">
          ${remotePolicy.allow_duolingo ? `<button type="button" onclick="window.__openAuthorizedApp('duolingo')" style="margin:0;padding:14px 10px;border-radius:16px;background:linear-gradient(180deg,#f0fdf4,#d7ffb8);color:#378300;border:2px solid #58cc02;display:flex;flex-direction:column;align-items:center;gap:5px;box-shadow:0 4px 0 #46a302"><div style="font-size:30px">🦉</div><div style="font-size:14px;font-weight:900">知序多邻国英语</div><div style="font-size:11px;font-weight:800;padding:2px 9px;border-radius:999px;background:rgba(88,204,2,.20)">闯关·口语·考试 →</div></button>` : ''}
          ${remotePolicy.allow_science_lab ? `<button type="button" onclick="window.__openAuthorizedApp('science_lab')" style="margin:0;padding:14px 10px;border-radius:16px;background:linear-gradient(180deg,#f0f9ff,#dbeafe);color:#0369a1;border:1.5px solid #7dd3fc;display:flex;flex-direction:column;align-items:center;gap:5px"><div style="font-size:30px">🧪</div><div style="font-size:14px;font-weight:900">3D 科学实验台</div><div style="font-size:11px;font-weight:800;padding:2px 9px;border-radius:999px;background:rgba(14,165,233,.18)">百拼·冰壶·STEM →</div></button>` : ''}
          ${remotePolicy.allow_pets ? `<button type="button" onclick="window.__openAuthorizedApp('pets')" style="margin:0;padding:14px 10px;border-radius:16px;background:linear-gradient(180deg,#fffbeb,#fef3c7);color:#92400e;border:1.5px solid #fcd34d;display:flex;flex-direction:column;align-items:center;gap:5px"><div style="font-size:30px">🐾</div><div style="font-size:14px;font-weight:900">AI 萌宠乐园</div><div style="font-size:11px;font-weight:700;padding:2px 9px;border-radius:999px;background:rgba(245,158,11,.18)">限时 ${remotePolicy.pet_time_limit_min} 分钟 →</div></button>` : ''}
          ${remotePolicy.allow_quiet_book ? `<button type="button" onclick="window.__openAuthorizedApp('quiet_book')" style="margin:0;padding:14px 10px;border-radius:16px;background:linear-gradient(180deg,#fdf2f8,#fce7f3);color:#9d174d;border:1.5px solid #f9a8d4;display:flex;flex-direction:column;align-items:center;gap:5px"><div style="font-size:30px">📚</div><div style="font-size:14px;font-weight:900">3D 立体安静书</div><div style="font-size:11px;font-weight:700;padding:2px 9px;border-radius:999px;background:rgba(236,72,153,.15)">限时 ${remotePolicy.pet_time_limit_min} 分钟 →</div></button>` : ''}
          ${remotePolicy.allow_perler_beads ? `<button type="button" onclick="window.__openAuthorizedApp('perler_beads')" style="margin:0;padding:14px 10px;border-radius:16px;background:linear-gradient(180deg,#fff7ed,#ffedd5);color:#c2410c;border:1.5px solid #fdba74;display:flex;flex-direction:column;align-items:center;gap:5px"><div style="font-size:30px">🧩</div><div style="font-size:14px;font-weight:900">3D 立体拼豆</div><div style="font-size:11px;font-weight:700;padding:2px 9px;border-radius:999px;background:rgba(249,115,22,.16)">限时 ${remotePolicy.pet_time_limit_min} 分钟 →</div></button>` : ''}
          ${remotePolicy.allow_beatbox ? `<button type="button" onclick="window.__openAuthorizedApp('beatbox')" style="margin:0;padding:14px 10px;border-radius:16px;background:linear-gradient(180deg,#f5f3ff,#ede9fe);color:#6d28d9;border:1.5px solid #c4b5fd;display:flex;flex-direction:column;align-items:center;gap:5px"><div style="font-size:30px">🎵</div><div style="font-size:14px;font-weight:900">萌宠节奏盒子</div><div style="font-size:11px;font-weight:700;padding:2px 9px;border-radius:999px;background:rgba(139,92,246,.16)">限时 ${remotePolicy.pet_time_limit_min} 分钟 →</div></button>` : ''}
          ${remotePolicy.allow_guka_squishy ? `<button type="button" onclick="window.__openAuthorizedApp('guka_squishy')" style="margin:0;padding:14px 10px;border-radius:16px;background:linear-gradient(180deg,#fdf2f8,#fce7f3);color:#be185d;border:1.5px solid #f472b6;display:flex;flex-direction:column;align-items:center;gap:5px"><div style="font-size:30px">🍡</div><div style="font-size:14px;font-weight:900">咕卡与捏捏乐</div><div style="font-size:11px;font-weight:700;padding:2px 9px;border-radius:999px;background:rgba(236,72,153,.16)">限时 ${remotePolicy.pet_time_limit_min} 分钟 →</div></button>` : ''}
          ${remotePolicy.allow_story_book ? `<button type="button" onclick="window.__openAuthorizedApp('story_book')" style="margin:0;padding:14px 10px;border-radius:16px;background:linear-gradient(180deg,#eef2ff,#e0e7ff);color:#4338ca;border:1.5px solid #a5b4fc;display:flex;flex-direction:column;align-items:center;gap:5px"><div style="font-size:30px">📖</div><div style="font-size:14px;font-weight:900">AI 魔法绘本</div><div style="font-size:11px;font-weight:700;padding:2px 9px;border-radius:999px;background:rgba(99,102,241,.16)">限时 ${remotePolicy.pet_time_limit_min} 分钟 →</div></button>` : ''}
          ${remotePolicy.allow_dream_town ? `<button type="button" onclick="window.__openAuthorizedApp('dream_town')" style="margin:0;padding:14px 10px;border-radius:16px;background:linear-gradient(180deg,#fefce8,#fef08a);color:#a16207;border:1.5px solid #facc15;display:flex;flex-direction:column;align-items:center;gap:5px"><div style="font-size:30px">🏪</div><div style="font-size:14px;font-weight:900">梦想小镇财商</div><div style="font-size:11px;font-weight:700;padding:2px 9px;border-radius:999px;background:rgba(234,179,8,.20)">限时 ${remotePolicy.pet_time_limit_min} 分钟 →</div></button>` : ''}
          ${remotePolicy.allow_ai_apps ? `<button type="button" onclick="window.__openAuthorizedApp('ai_apps')" style="margin:0;padding:14px 10px;border-radius:16px;background:linear-gradient(180deg,#eff6ff,#dbeafe);color:#1e40af;border:1.5px solid #93c5fd;display:flex;flex-direction:column;align-items:center;gap:5px"><div style="font-size:30px">🚀</div><div style="font-size:14px;font-weight:900">AI 教师应用广场</div><div style="font-size:11px;font-weight:700;padding:2px 9px;border-radius:999px;background:rgba(37,99,235,.15)">限时 ${remotePolicy.ai_apps_time_limit_min} 分钟 →</div></button>` : ''}
          ${remotePolicy.xiaodou_enabled ? `<button type="button" onclick="window.__openAuthorizedApp('xiaodou')" style="margin:0;padding:14px 10px;border-radius:16px;background:linear-gradient(180deg,#ecfdf5,#d1fae5);color:#065f46;border:1.5px solid #6ee7b7;display:flex;flex-direction:column;align-items:center;gap:5px"><div style="font-size:30px">🎙</div><div style="font-size:14px;font-weight:900">知序小豆辅导</div><div style="font-size:11px;font-weight:700;padding:2px 9px;border-radius:999px;background:rgba(16,185,129,.18)">限时 ${remotePolicy.xiaodou_time_limit_min} 分钟 →</div></button>` : ''}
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
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:10px">
        <button type="button" id="btnShowHint" onclick="window.__toggleHintBox()" style="width:auto;margin:0;padding:6px 14px;border-radius:999px;background:#fffbeb;color:#b45309;border:1px solid #fcd34d;font-size:12.5px">💡 没思路？看引导提示（不直接给答案）</button>
      </div>
      <div id="qHintBox" style="display:none;margin-bottom:12px;padding:11px 14px;border-radius:14px;background:#fffbeb;border:1.5px dashed #f59e0b;color:#92400e;font-size:13.5px;line-height:1.65;font-weight:700"></div>
      <div id="qOptsGrid" style="display:grid;grid-template-columns:1fr 1fr;gap:12px"></div>
      <div id="qFeedback" style="margin-top:14px;font-size:14px;font-weight:800;min-height:24px;text-align:center"></div>
    </div>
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
    <div style="background:#f8fafc;border-radius:16px;padding:12px;display:inline-block;margin-bottom:12px">
      <img id="zxQrImg" src="" alt="家长扫码解锁" style="width:180px;height:180px;object-fit:contain;display:block">
    </div>
    <div class="pin-row" style="margin-top:4px;padding-top:12px;border-top:1px dashed #e2e8f0">
      <input id="pinInp" type="password" placeholder="家长安全退出密码${hasCustomPin ? '' : '（默认123456）'}" onfocus="window.__toggleVkb(true)">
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
      <div style="font-size:14px;font-weight:800;color:#1e293b;margin-bottom:10px">🔐 请输入家长管理密码（默认 8888）以管理孩子档案、录入人脸或开启免刷脸测试</div>
      <div style="display:flex;gap:8px;max-width:360px;margin:0 auto">
        <input id="zxHubPinInp" type="password" placeholder="输入家长密码（默认 8888）" style="flex:1;padding:10px 14px;border:1.5px solid #cbd5e1;border-radius:12px;font-size:15px;outline:none">
        <button type="button" onclick="window.__verifyHubPin()" style="width:auto;margin:0;padding:10px 20px;border-radius:12px;background:#2563eb;color:#fff;font-size:14px">验证进入</button>
      </div>
      <div id="zxHubPinErr" style="font-size:12px;color:#dc2626;margin-top:8px;min-height:16px"></div>
    </div>
    <div id="zxHubBody" style="display:none">
      <!-- 管理员免人脸测试区 -->
      <div style="background:linear-gradient(135deg,#fffbeb,#fef3c7);border:1.5px solid #fcd34d;border-radius:16px;padding:14px 16px;margin-bottom:14px">
        <div style="font-size:14px;font-weight:900;color:#92400e;margin-bottom:8px">🛠 管理员免人脸登入测试通道</div>
        <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center">
          <button type="button" onclick="window.__adminBypassOnce()" style="width:auto;margin:0;padding:9px 18px;border-radius:12px;background:#d97706;color:#fff;font-size:13px">⚡ 本次免人脸直接进入测试</button>
          <button type="button" id="zxHubBypassToggleBtn" onclick="window.__toggleAdminBypassPersist()" style="width:auto;margin:0;padding:9px 18px;border-radius:12px;background:#fff;color:#92400e;border:1.5px solid #f59e0b;font-size:13px">🔓 开启持续免刷脸测试模式</button>
        </div>
        <div style="font-size:11.5px;color:#78350f;margin-top:6px">开启后可直接点击应用和答题测试，无需刷脸；测试完成后点击关闭即可恢复严格正面人脸核验。</div>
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
<!-- 5 分钟无操作休眠覆盖层 -->
<div id="zxSleepOverlay" style="display:none;position:fixed;inset:0;z-index:10000;background:#020617;color:#94a3b8;align-items:center;justify-content:center;flex-direction:column;text-align:center;cursor:pointer" onclick="window.__wakeFromIdle()">
  <div style="font-size:56px;margin-bottom:10px">🌙</div>
  <div style="font-size:20px;font-weight:900;color:#e2e8f0;margin-bottom:6px">已 5 分钟无操作 · 摄像头与屏幕已自动休眠</div>
  <div style="font-size:13.5px">轻触屏幕任意位置即可唤醒继续人脸核验与打卡</div>
</div>
<script>
const BASE_URL=${JSON.stringify(baseUrl)};
const DEV_KEY=${JSON.stringify(lockCfg.deviceKey || '')};
const REQUIRE_FACE=${requireFace ? 'true' : 'false'};
const PARENT_PIN=${JSON.stringify(String(lockCfg.parentPin || '8888'))};
let ADMIN_FACE_BYPASS=false;
let ALL_MEMBERS=[];
const tick=()=>{document.getElementById('clk').textContent=new Date().toLocaleTimeString('zh-CN',{hour12:false});};
tick();setInterval(tick,1000);

${loadDesktopSrc('vkb.js')}

// 2. 5 分钟无操作自动关闭摄像头并熄屏
let lastActivityTs=Date.now();
let isSleeping=false;
let curStream=null;
function stopCamQuiet(){
  if(typeof _verifyLoopTimer!=='undefined' && _verifyLoopTimer){ clearInterval(_verifyLoopTimer); _verifyLoopTimer=null; }
  if(curStream){ try{ curStream.getTracks().forEach(t=>t.stop()); }catch(_){} curStream=null; }
  const v=document.getElementById('vid'); if(v) v.srcObject=null;
}
['mousemove','mousedown','keydown','touchstart','click'].forEach(ev=>window.addEventListener(ev,()=>{ lastActivityTs=Date.now(); },true));
setInterval(()=>{
  if(!isSleeping && (Date.now()-lastActivityTs) >= 5*60*1000){
    isSleeping=true;
    stopCamQuiet();
    document.getElementById('zxSleepOverlay').style.display='flex';
    location.hash='#__zx_lock=sleep-monitor&_t='+Date.now();
  }
}, 5000);
window.__wakeFromIdle=()=>{
  isSleeping=false;
  lastActivityTs=Date.now();
  document.getElementById('zxSleepOverlay').style.display='none';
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
  el.style.transform = 'translateX(-50%) translateY(0)';
  clearTimeout(window._zxLockToastT);
  window._zxLockToastT = setTimeout(() => { el.style.transform = 'translateX(-50%) translateY(-80px)'; }, 2200);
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
const APP_LABEL_MAP = { pets: 'AI 萌宠乐园', duolingo: '🦉 知序多邻国英语闯关', science_lab: '🧪 3D 科学实验台', quiet_book: '📚 3D 立体安静书馆', perler_beads: '🧩 3D 立体拼豆工坊', beatbox: '🎵 萌宠节奏盒子', guka_squishy: '🍡 奶油胶咕卡与捏捏乐', story_book: '📖 AI 魔法冒险绘本', dream_town: '🏪 梦想小镇财商', ai_apps: 'AI 教师应用广场', xiaodou: '知序小豆辅导', wechat_checkin: '微信/小程序老师打卡', online_class: '网课专属沙盒' };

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
  if(triggerCam){ startCam(); }
}

window.__openAuthorizedApp=(appKey)=>{
  const appName=APP_LABEL_MAP[appKey]||'学习专区';
  const msg=document.getElementById('faceMsg');
  if(!selectedMember){
    pendingAuthorizedApp=appKey;
    if(msg){ msg.textContent='🔐 进入「'+appName+'」前，请先在左侧选择你的名字，再完成本人人脸核验（用于统计使用时长）！'; msg.style.color='#b45309'; }
    return;
  }
  if(!faceOk){
    pendingAuthorizedApp=appKey;
    if(msg){ msg.textContent='🔐 正在为「'+selectedMember.name+'」启动人脸核验，核验通过后进入「'+appName+'」并开始计时…'; msg.style.color='#0284c7'; }
    startCam();
    return;
  }
  pendingAuthorizedApp=null;
  location.hash='#__zx_lock=open-timed-app?app='+encodeURIComponent(appKey)+'&member='+encodeURIComponent(selectedMember.name)+'&_t='+Date.now();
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
        ADMIN_FACE_BYPASS = Boolean(d.admin_face_bypass || d.face_skip);
        if(Array.isArray(d.members)&&d.members.length){
          list=d.members;
          try{ localStorage.setItem(ZX_OFFLINE_MEM_KEY, JSON.stringify(list)); }catch(_){}
        }
      }
    }catch(_){}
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
    const faceTag = m.has_face ? ' · ✅已录脸' : ' · ⚠未录脸';
    b.textContent=(Number(m.grade) === 0 ? '👶 ' : '👦 ')+m.name+'（'+gLabel+'）'+faceTag;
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
document.getElementById('btnRedeem').onclick=()=>{ location.hash='#__zx_lock=redeem-time?min=20&cost=10&_t='+Date.now(); };
document.getElementById('btnRedeem40').onclick=()=>{ location.hash='#__zx_lock=redeem-time?min=40&cost=20&_t='+Date.now(); };
window.addEventListener('touchmove', (e) => { if (e.touches && e.touches.length > 1) e.preventDefault(); }, { passive: false });
window.addEventListener('contextmenu', (e) => e.preventDefault());
window.__redeemMsg=(txt,isErr)=>{
  const m=document.getElementById('faceMsg');
  m.textContent=txt;
  m.style.color=isErr?'#b91c1c':'#047857';
};
document.getElementById('btnPin').onclick=()=>{
  const pin=document.getElementById('pinInp').value.trim();
  location.hash='#__zx_lock=unlock?pin='+encodeURIComponent(pin)+'&_t='+Date.now();
};
window.__pinErr=()=>{document.getElementById('faceMsg').textContent='家长密码不正确（未修改时默认 123456）';document.getElementById('faceMsg').style.color='#b91c1c';};
</script></body></html>`;

  const launchLockWithUrl = (lockUrl) => {
    setLockGuardianState(true);
    lockWin = new BrowserWindow({
      fullscreen: true,
      alwaysOnTop: true,
      kiosk: true,
      frame: false,
      closable: false,
      minimizable: false,
      maximizable: false,
      skipTaskbar: true,
      title: `${PRODUCT_NAME} · 学习打卡锁屏`,
      ...(fs.existsSync(WINDOW_ICON) ? { icon: WINDOW_ICON } : {}),
      webPreferences: {
        partition: DESKTOP_SESSION_PARTITION,
        contextIsolation: true,
        nodeIntegration: false,
        sandbox: true
      }
    });
    lockWin.setAlwaysOnTop(true, 'screen-saver');
    grantMediaPermissions(lockWin.webContents.session);
    lockWin.loadURL(lockUrl);
    lockWin.webContents.on('before-input-event', (event, input) => {
      const k = String(input.key || '').toLowerCase();
      if (input.meta || k === 'meta' || k === 'super' ||
          (input.alt && ['f4', 'tab', 'escape'].includes(k)) ||
          (input.control && ['w', 'q', 'r', 'escape'].includes(k)) ||
          (input.control && input.shift && ['i', 'escape'].includes(k)) ||
          k === 'f11' || k === 'f12') {
        event.preventDefault();
      }
    });
    lockWin.on('close', (e) => { if (lockActive) e.preventDefault(); });
    lockWin.on('blur', () => {
      if (lockActive && !wechatSandboxActive && lockWin && !lockWin.isDestroyed()) {
        lockWin.setAlwaysOnTop(true, 'screen-saver');
        lockWin.setKiosk(true);
        lockWin.focus();
      }
    });
    if (lockFocusGuard) clearInterval(lockFocusGuard);
    lockFocusGuard = setInterval(() => {
      if (lockActive && !wechatSandboxActive && lockWin && !lockWin.isDestroyed()) {
        lockWin.setAlwaysOnTop(true, 'screen-saver');
        if (!lockWin.isFocused()) lockWin.focus();
      }
    }, 500);
    const handleLockAction = (hostname, searchParams) => {
      const u = { hostname, searchParams };
      if (u.hostname === 'keyboard') { openTouchKeyboard(); return; }
      if (u.hostname === 'check-update') { triggerManualUpdateCheck(); return; }
      if (u.hostname === 'install-update') { executePendingUpdateInstall(); return; }
      if (u.hostname === 'dismiss-update') { cancelAutoInstallCountdown(); inPageUpdState = null; pushInPageUpdateOverlay(); return; }
      if (u.hostname === 'vol-up') { adjustSystemVolume('up'); return; }
      if (u.hostname === 'vol-down') { adjustSystemVolume('down'); return; }
      if (u.hostname === 'vol-mute') { adjustSystemVolume('mute'); return; }
      if (u.hostname === 'sleep-monitor') { turnOffMonitor(); return; }
      if (u.hostname === 'quiz-passed') {
        startTimedUnlock(Number(u.searchParams.get('min')) || 20, '人脸核验 + 智学中心答题通关');
        return;
      }
      if (u.hostname === 'open-timed-app') {
        const which = String(u.searchParams.get('app') || '').trim();
        const memberName = String(u.searchParams.get('member') || '已核验同学').trim();
        const lcfg = (readConfig().lockQuiz) || {};
        const tokQs = lcfg.deviceKey ? ('?device_token=' + encodeURIComponent(lcfg.deviceKey)) : '';
        const nowIso = new Date().toISOString().slice(0, 19).replace('T', ' ');
        if (which === 'wechat_checkin') {
          if (!remotePolicy.allow_wechat_checkin) return;
          const mins = Math.max(3, Math.min(60, Number(remotePolicy.wechat_time_limit_min || 10)));
          startWechatCheckinSandbox(memberName, mins);
          return;
        }
        if (which === 'online_class') {
          if (!remotePolicy.allow_online_class) return;
          const mins = Math.max(10, Math.min(180, Number(remotePolicy.online_class_time_limit_min || 45)));
          startOnlineClassSandbox(memberName, mins);
          return;
        }
        if (which === 'pets') {
          if (!remotePolicy.allow_pets) return;
          const mins = Math.max(5, Math.min(180, Number(remotePolicy.pet_time_limit_min || 15)));
          activeAppUsage = { member: memberName, app: 'pets', appName: 'AI 萌宠乐园', startedAt: Date.now(), startedIso: nowIso, limitMin: mins };
          startTimedUnlock(mins, `${memberName} · AI 萌宠乐园限时使用`);
          openInApp('/zhixu/class-pets' + tokQs);
          return;
        }
        if (which === 'duolingo') {
          if (!remotePolicy.allow_duolingo) return;
          const mins = Math.max(10, Math.min(180, Number(remotePolicy.xiaodou_time_limit_min || 30)));
          activeAppUsage = { member: memberName, app: 'duolingo', appName: '知序多邻国英语闯关', startedAt: Date.now(), startedIso: nowIso, limitMin: mins };
          startTimedUnlock(mins, `${memberName} · 🦉 知序多邻国英语闯关`);
          openInApp('/zhixu/duolingo' + (tokQs ? (tokQs + '&pc_mode=1') : '?pc_mode=1'));
          return;
        }
        const CREATIVE_ROUTES = {
          science_lab: { flag: 'allow_science_lab', url: '/zhixu/science-lab', name: '3D 科学实验台' },
          quiet_book: { flag: 'allow_quiet_book', url: '/zhixu/quiet-book', name: '3D 立体安静书馆' },
          perler_beads: { flag: 'allow_perler_beads', url: '/zhixu/perler-beads', name: '3D 立体拼豆工坊' },
          beatbox: { flag: 'allow_beatbox', url: '/zhixu/beatbox', name: '萌宠节奏盒子' },
          guka_squishy: { flag: 'allow_guka_squishy', url: '/zhixu/guka-squishy', name: '奶油胶咕卡与捏捏乐' },
          story_book: { flag: 'allow_story_book', url: '/zhixu/story-book', name: 'AI 魔法冒险绘本' },
          dream_town: { flag: 'allow_dream_town', url: '/zhixu/dream-town', name: '梦想小镇财商' }
        };
        if (CREATIVE_ROUTES[which]) {
          const cfg = CREATIVE_ROUTES[which];
          if (!remotePolicy[cfg.flag]) return;
          const mins = Math.max(5, Math.min(180, Number(remotePolicy.pet_time_limit_min || 20)));
          activeAppUsage = { member: memberName, app: which, appName: cfg.name, startedAt: Date.now(), startedIso: nowIso, limitMin: mins };
          startTimedUnlock(mins, `${memberName} · ${cfg.name}限时使用`);
          openInApp(cfg.url + (tokQs ? (tokQs + '&pc_mode=1') : '?pc_mode=1'));
          return;
        }
        if (which === 'ai_apps') {
          if (!remotePolicy.allow_ai_apps) return;
          const mins = Math.max(5, Math.min(180, Number(remotePolicy.ai_apps_time_limit_min || 20)));
          activeAppUsage = { member: memberName, app: 'ai_apps', appName: 'AI 教师应用广场', startedAt: Date.now(), startedIso: nowIso, limitMin: mins };
          startTimedUnlock(mins, `${memberName} · AI 教师应用广场限时使用`);
          openInApp('/zhixu/ai-apps' + tokQs);
          return;
        }
        if (which === 'xiaodou') {
          if (!remotePolicy.xiaodou_enabled) return;
          const mins = Math.max(5, Math.min(180, Number(remotePolicy.xiaodou_time_limit_min || 30)));
          activeAppUsage = { member: memberName, app: 'xiaodou', appName: '知序小豆辅导', startedAt: Date.now(), startedIso: nowIso, limitMin: mins };
          startTimedUnlock(mins, `${memberName} · 知序小豆限时辅导`);
          openXiaodou('homework');
          return;
        }
        return;
      }
      if (u.hostname === 'checkin-done') {
        const lcfg = (readConfig().lockQuiz) || {};
        if (lcfg.deviceKey) {
          const bUrl = validBaseUrl(readConfig().serverUrl) ? readConfig().serverUrl.replace(/\/$/, '') : DEFAULT_URL;
          fetch(bUrl + '/api/lockquiz/checkin-today-status', {
            method: 'GET',
            headers: { 'X-Device-Key': lcfg.deviceKey, 'Accept': 'application/json' },
            signal: AbortSignal.timeout(6000)
          }).then(r => r.json()).then(d => {
            if (d && d.ok && d.passed_today) {
              startTimedUnlock(20, '人脸核验 + 答题打卡通过，奖励开放 20 分钟');
            } else if (lockWin && !lockWin.isDestroyed()) {
              lockWin.webContents.executeJavaScript("window.__redeemMsg('请先在右侧完成今天的线上答题/每日打卡，完成后再点击开放电脑！', true);").catch(() => {});
            }
          }).catch(() => {
            if (lockWin && !lockWin.isDestroyed()) {
              lockWin.webContents.executeJavaScript("window.__redeemMsg('无法校验今日打卡状态，请检查网络或请家长输入密码解锁', true);").catch(() => {});
            }
          });
          return;
        }
        startTimedUnlock(20, '打卡通过奖励 20 分钟');
        return;
      }
      if (u.hostname === 'redeem-time') {
        const lcfg = (readConfig().lockQuiz) || {};
        if (!lcfg.deviceKey) {
          if (lockWin && !lockWin.isDestroyed()) {
            lockWin.webContents.executeJavaScript("window.__redeemMsg('请先在家长端完成设备配对，才能使用积分兑换电脑时长', true);").catch(() => {});
          }
          return;
        }
        const bUrl = validBaseUrl(readConfig().serverUrl) ? readConfig().serverUrl.replace(/\/$/, '') : DEFAULT_URL;
        const reqMin = Math.max(5, Math.min(120, Number(u.searchParams.get('min') || 20)));
        const reqCost = Math.max(1, Math.min(200, Number(u.searchParams.get('cost') || 10)));
        fetch(bUrl + '/api/lockquiz/redeem-pc-time', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-Device-Key': lcfg.deviceKey },
          body: JSON.stringify({ device_token: lcfg.deviceKey, minutes: reqMin, cost: reqCost })
        }).then(r => r.json()).then(d => {
          if (d && d.ok) {
            startTimedUnlock(d.minutes || reqMin, '积分兑换电脑使用时间');
          } else if (lockWin && !lockWin.isDestroyed()) {
            lockWin.webContents.executeJavaScript(`window.__redeemMsg(${JSON.stringify((d && d.error) || '积分不足，先完成打卡赚积分吧！')}, true);`).catch(() => {});
          }
        }).catch(() => {
          if (lockWin && !lockWin.isDestroyed()) {
            lockWin.webContents.executeJavaScript("window.__redeemMsg('连接服务器失败，请检查网络后重试', true);").catch(() => {});
          }
        });
        return;
      }
      if (u.hostname === 'unlock') {
        const pin = (u.searchParams.get('pin') || '').trim();
        const expected = ((readConfig().lockQuiz) || {}).pinHash || hashPin('123456');
        if (hashPin(pin) === expected) {
          closeLockScreenSafely();
        } else if (lockWin && !lockWin.isDestroyed()) {
          lockWin.webContents.executeJavaScript('window.__pinErr();').catch(() => {});
        }
      }
    };
    lockWin.webContents.on('did-navigate-in-page', (_event, target) => {
      const cmdIdx = target.indexOf('#__zx_cmd=');
      if (cmdIdx >= 0) {
        const cRaw = target.slice(cmdIdx + '#__zx_cmd='.length).split(/[?&]/)[0];
        if (cRaw === 'install-update') { executePendingUpdateInstall(); return; }
        if (cRaw === 'dismiss-update') { cancelAutoInstallCountdown(); inPageUpdState = null; pushInPageUpdateOverlay(); return; }
        if (cRaw === 'check-update') { triggerManualUpdateCheck(); return; }
      }
      const idx = target.indexOf('#__zx_lock=');
      if (idx < 0) return;
      const raw = target.slice(idx + '#__zx_lock='.length);
      const qIdx = raw.indexOf('?');
      const host = (qIdx >= 0 ? raw.slice(0, qIdx) : raw).split('&')[0];
      const params = qIdx >= 0 ? new URLSearchParams(raw.slice(qIdx + 1)) : new URLSearchParams();
      handleLockAction(host, params);
    });
    lockWin.webContents.on('will-navigate', (event, target) => {
      if (!target.startsWith('zhixu-lock://')) return;
      event.preventDefault();
      const u = new URL(target);
      handleLockAction(u.hostname, u.searchParams);
    });
    lockWin.on('closed', () => { lockWin = null; });
  };

  // Serve lock screen on localhost (Secure Context!) so WebRTC camera getUserMedia always works
  try {
    if (lockServer) { try { lockServer.close(); } catch (_) {} lockServer = null; }
    lockServer = http.createServer((_req, res) => {
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' });
      res.end(html);
    });
    lockServer.listen(0, '127.0.0.1', () => {
      const addr = lockServer.address();
      launchLockWithUrl(`http://127.0.0.1:${addr.port}/lock`);
    });
  } catch (_) {
    launchLockWithUrl('data:text/html;charset=utf-8,' + encodeURIComponent(html));
  }
}

let remoteLockWin = null;
let remoteControlTimer = null;

function openInApp(subPath) {
  const cfg = readConfig();
  const origin = validBaseUrl(cfg.serverUrl) ? cfg.serverUrl.replace(/\/$/, '') : DEFAULT_URL;
  if (win && !win.isDestroyed()) {
    win.show();
    win.focus();
    win.loadURL(origin + subPath);
  }
}

function openXiaodou(mode) {
  const lockCfg = (readConfig().lockQuiz) || {};
  const m = mode || 'homework';
  const qs = lockCfg.deviceKey ? `?mode=${encodeURIComponent(m)}&device_token=${encodeURIComponent(lockCfg.deviceKey)}` : `?mode=${encodeURIComponent(m)}`;
  openInApp('/zhixu/ai-assistant' + qs);
}

function createRemoteDisabledWindow(lockMessage) {
  if (remoteLockWin && !remoteLockWin.isDestroyed()) {
    remoteLockWin.focus();
    return;
  }
  const msgSafe = String(lockMessage || '家长已在后台暂时关闭本电脑的使用，请先休息一下或联系家长重新开启。')
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const html = `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>
body{margin:0;height:100vh;display:flex;align-items:center;justify-content:center;background:radial-gradient(circle at 50% 30%,#1e293b,#0f172a 75%);color:#fff;font-family:"Microsoft YaHei",sans-serif;text-align:center}
.box{max-width:540px;padding:42px 36px;border-radius:26px;background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.16);backdrop-filter:blur(12px)}
h1{font-size:28px;margin:12px 0 10px}p{font-size:15px;line-height:1.7;color:#cbd5e1;margin:0 0 22px}
.row{display:flex;gap:8px;justify-content:center}input{padding:10px 14px;border-radius:10px;border:1px solid rgba(255,255,255,.25);background:rgba(15,23,42,.6);color:#fff;font-size:14px;width:180px;outline:none}
button{padding:10px 18px;border-radius:10px;border:none;background:#3b82f6;color:#fff;font-size:14px;font-weight:700;cursor:pointer}
#err{margin-top:10px;color:#fca5a5;font-size:13px;min-height:18px}
</style></head><body><div class="box">
<div style="font-size:58px">🔒</div>
<h1>家长已暂停本电脑使用</h1>
<p>${msgSafe}</p>
<div class="row"><input id="pin" type="password" placeholder="家长应急 PIN 码"><button id="btn">验证解锁</button></div>
<div id="err"></div>
</div><script>
window.__rpinErr=()=>{document.getElementById('err').textContent='PIN 码不正确（未设置时默认 123456）';};
document.getElementById('btn').onclick=()=>{location.hash='#__zx_rlock=pin?v='+encodeURIComponent(document.getElementById('pin').value)+'&_t='+Date.now();};
</script></body></html>`;
  setWindowsTaskbarHidden(true);
  remoteLockWin = new BrowserWindow({
    fullscreen: true, kiosk: true, alwaysOnTop: true, frame: false, closable: false,
    minimizable: false, maximizable: false, skipTaskbar: true,
    webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true }
  });
  remoteLockWin.setAlwaysOnTop(true, 'screen-saver');
  remoteLockWin.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(html));
  const handleRemotePin = (pin) => {
    const lockCfg = (readConfig().lockQuiz) || {};
    const expected = lockCfg.pinHash || hashPin('123456');
    if (hashPin(pin) === expected || (!lockCfg.pinHash && pin === '1234')) {
      setWindowsTaskbarHidden(false);
      if (remoteLockWin && !remoteLockWin.isDestroyed()) remoteLockWin.destroy();
      remoteLockWin = null;
    } else if (remoteLockWin && !remoteLockWin.isDestroyed()) {
      remoteLockWin.webContents.executeJavaScript('window.__rpinErr();').catch(() => {});
    }
  };
  remoteLockWin.webContents.on('did-navigate-in-page', (_event, target) => {
    const idx = target.indexOf('#__zx_rlock=pin?');
    if (idx < 0) return;
    const params = new URLSearchParams(target.slice(idx + '#__zx_rlock=pin?'.length));
    handleRemotePin((params.get('v') || '').trim());
  });
  remoteLockWin.webContents.on('will-navigate', (event, target) => {
    if (!target.startsWith('zhixu-remotelock://')) return;
    event.preventDefault();
    const u = new URL(target);
    if (u.hostname === 'pin') handleRemotePin((u.searchParams.get('v') || '').trim());
  });
  remoteLockWin.on('closed', () => { remoteLockWin = null; });
}

let videoGuardEnabled = true;
let eyeCareEnabled = true;
let eyeCareTimer = null;
let videoGuardKeywords = 'bilibili,哔哩哔哩,抖音,douyin,快手,kuaishou,爱奇艺,iqiyi,腾讯视频,优酷,youku,芒果tv,youtube,西瓜视频,虎牙,斗鱼,小红书,potplayer,vlc,qqlive,qyclient,电影,电视剧,直播';
let videoWatcherTimer = null;
let videoWatcherBusy = false;

function startEyeCareReminder() {
  if (eyeCareTimer) { clearInterval(eyeCareTimer); eyeCareTimer = null; }
  eyeCareTimer = setInterval(() => {
    if (!eyeCareEnabled) return;
    const lockCfg = (readConfig().lockQuiz) || {};
    if (!lockCfg.deviceKey) return;
    if ((lockWin && !lockWin.isDestroyed()) || (remoteLockWin && !remoteLockWin.isDestroyed())) return;
    dialog.showMessageBox((win && !win.isDestroyed()) ? win : undefined, {
      type: 'info',
      title: PRODUCT_NAME + ' · 科学护眼提醒',
      message: '👀 已经专注学习 25 分钟啦，让眼睛休息 20 秒吧！',
      detail: '抬头看看 6 米外的窗外风景或绿色植物，眨眨眼睛、伸个懒腰，保护明亮大眼睛！',
      buttons: ['好的，我休息一下'],
      noLink: true
    }).catch(() => {});
  }, 25 * 60 * 1000);
  if (eyeCareTimer && typeof eyeCareTimer.unref === 'function') eyeCareTimer.unref();
}

function startVideoActivityWatcher() {
  if (process.platform !== 'win32') return;
  if (videoWatcherTimer) { clearInterval(videoWatcherTimer); videoWatcherTimer = null; }
  const psCmd = "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; Get-Process | Where-Object { $_.MainWindowTitle -and $_.MainWindowTitle.Trim().Length -gt 0 } | ForEach-Object { ($_.ProcessName + '|' + $_.MainWindowTitle) }";
  const scan = () => {
    if (videoWatcherBusy || !videoGuardEnabled) return;
    if ((lockWin && !lockWin.isDestroyed()) || (remoteLockWin && !remoteLockWin.isDestroyed())) return;
    const cfg = readConfig();
    const lockCfg = cfg.lockQuiz || {};
    if (!lockCfg.deviceKey) return; // Only active on paired child computers
    const kwList = String(videoGuardKeywords || '').split(/[,，\n]+/).map(s => s.trim().toLowerCase()).filter(s => s.length >= 2);
    if (!kwList.length) return;
    videoWatcherBusy = true;
    execFile('powershell.exe', ['-NoProfile', '-WindowStyle', 'Hidden', '-Command', psCmd], { windowsHide: true, timeout: 3500 }, (err, stdout) => {
      videoWatcherBusy = false;
      if (err || !stdout) return;
      const lines = String(stdout).split(/\r?\n/).map(s => s.trim()).filter(Boolean);
      for (const line of lines) {
        const sep = line.indexOf('|');
        if (sep < 0) continue;
        const proc = line.slice(0, sep).trim();
        const title = line.slice(sep + 1).trim();
        const lower = (proc + ' ' + title).toLowerCase();
        // Never trigger on Zhixu AI itself
        if (lower.includes('zhixu') || lower.includes('知序') || proc.toLowerCase() === 'electron') continue;
        const hit = kwList.find(k => lower.includes(k));
        if (hit) {
          const reason = `检测到打开了视频/娱乐内容「${title.slice(0, 40)}」（进程：${proc}，命中规则：${hit}）`;
          createLockScreenWindow(reason);
          // Notify parent console asynchronously
          const baseUrl = validBaseUrl(cfg.serverUrl) ? cfg.serverUrl.replace(/\/$/, '') : DEFAULT_URL;
          fetch(baseUrl + '/api/lockquiz/remote-control/alert', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-Device-Key': lockCfg.deviceKey },
            body: JSON.stringify({ reason, device_token: lockCfg.deviceKey })
          }).catch(() => {});
          break;
        }
      }
    });
  };
  videoWatcherTimer = setInterval(scan, 4000);
  if (videoWatcherTimer && typeof videoWatcherTimer.unref === 'function') videoWatcherTimer.unref();
}

let lastStudyLockSeq = -1;
let lastUnlockNowSeq = -1;
let lastForceLockAt = -1;
let lastOpenNowAt = -1;
function startRemoteControlPoller() {
  if (remoteControlTimer) { clearInterval(remoteControlTimer); remoteControlTimer = null; }
  const poll = async () => {
    const cfg = readConfig();
    const lockCfg = cfg.lockQuiz || {};
    if (!lockCfg.deviceKey) return;
    const baseUrl = validBaseUrl(cfg.serverUrl) ? cfg.serverUrl.replace(/\/$/, '') : DEFAULT_URL;
    try {
      const resp = await fetch(baseUrl + '/api/lockquiz/remote-control?client_ver=' + encodeURIComponent(PRODUCT_VERSION), {
        method: 'GET',
        headers: { 'X-Device-Key': lockCfg.deviceKey, 'Accept': 'application/json' },
        signal: AbortSignal.timeout(8000),
      });
      if (!resp.ok) return;
      const data = await resp.json();
      if (!data || !data.ok) return;
      if (typeof data.video_guard_enabled === 'boolean') videoGuardEnabled = data.video_guard_enabled;
      if (typeof data.eye_care_enabled === 'boolean') {
        eyeCareEnabled = data.eye_care_enabled;
        remotePolicy.eye_care_enabled = data.eye_care_enabled;
        applyEyeCareOverlayToWindow(win, eyeCareEnabled);
      }
      if (typeof data.allow_pets === 'boolean') remotePolicy.allow_pets = data.allow_pets;
      if (typeof data.allow_ai_apps === 'boolean') remotePolicy.allow_ai_apps = data.allow_ai_apps;
      if (typeof data.allow_wechat_checkin === 'boolean') remotePolicy.allow_wechat_checkin = data.allow_wechat_checkin;
      if (typeof data.allow_online_class === 'boolean') remotePolicy.allow_online_class = data.allow_online_class;
      if (typeof data.eye_rest_202020_enabled === 'boolean') remotePolicy.eye_rest_202020_enabled = data.eye_rest_202020_enabled;
      if (typeof data.bedtime_lock_enabled === 'boolean') remotePolicy.bedtime_lock_enabled = data.bedtime_lock_enabled;
      if (data.bedtime_start) remotePolicy.bedtime_start = String(data.bedtime_start);
      if (data.bedtime_end) remotePolicy.bedtime_end = String(data.bedtime_end);
      if (typeof data.xiaodou_enabled === 'boolean') remotePolicy.xiaodou_enabled = data.xiaodou_enabled;
      if (typeof data.allow_learning === 'boolean') remotePolicy.allow_learning = data.allow_learning;
      if (data.pet_time_limit_min) remotePolicy.pet_time_limit_min = Number(data.pet_time_limit_min);
      if (data.ai_apps_time_limit_min) remotePolicy.ai_apps_time_limit_min = Number(data.ai_apps_time_limit_min);
      if (data.xiaodou_time_limit_min) remotePolicy.xiaodou_time_limit_min = Number(data.xiaodou_time_limit_min);
      if (data.wechat_time_limit_min) remotePolicy.wechat_time_limit_min = Number(data.wechat_time_limit_min);
      if (data.online_class_time_limit_min) remotePolicy.online_class_time_limit_min = Number(data.online_class_time_limit_min);
      // 夜间就寝自动硬锁（睡眠守护）
      if (remotePolicy.bedtime_lock_enabled && isInBedtimeWindow(remotePolicy.bedtime_start, remotePolicy.bedtime_end)) {
        enforceHardDisableLock(`🌙 已进入夜间睡眠守护时段（${remotePolicy.bedtime_start}–${remotePolicy.bedtime_end}），请早点休息保护视力！`);
        return;
      }
      if (typeof data.video_guard_keywords === 'string' && data.video_guard_keywords.trim()) {
        videoGuardKeywords = data.video_guard_keywords.trim();
      }
      const sSeq = Number(data.study_lock_seq || 0);
      const uSeq = Number(data.unlock_now_seq || 0);
      const fAt = Number(data.force_lock_at || 0);
      const oAt = Number(data.open_now_at || 0);
      const faceSkip = Boolean(data.face_skip_active);
      // 1. 家长「立即锁定」或「停用整台电脑」：最高优先级，隐藏任务栏 + 全屏硬锁（答题也解不开）
      if (data.hard_lock_active === true || data.computer_enabled === false) {
        createRemoteDisabledWindow(data.lock_message);
        return;
      } else if (remoteLockWin && !remoteLockWin.isDestroyed()) {
        setWindowsTaskbarHidden(false);
        remoteLockWin.destroy();
        remoteLockWin = null;
      }
      // 2. 家长「立即开放」/「恢复正常」：立刻关闭锁屏、恢复任务栏、记录今日开放凭证且保持后台常驻不关闭 APP
      const saveParentOpenUntilTonight = () => {
        const endToday = new Date();
        endToday.setHours(23, 59, 59, 999);
        unlockExpiresAt = endToday.getTime();
        saveUnlockSession(unlockExpiresAt);
      };
      if (lastOpenNowAt < 0) {
        lastOpenNowAt = oAt;
        if (oAt > 0 && oAt >= fAt && oAt >= Number(data.hard_lock_at || 0)) saveParentOpenUntilTonight();
      } else if (oAt > lastOpenNowAt) {
        lastOpenNowAt = oAt;
        saveParentOpenUntilTonight();
        closeLockScreenSafely();
      }
      if (lastUnlockNowSeq < 0) lastUnlockNowSeq = uSeq;
      else if (uSeq > lastUnlockNowSeq) {
        lastUnlockNowSeq = uSeq;
        saveParentOpenUntilTonight();
        closeLockScreenSafely();
      }
      // 3. 家长「现在来一轮题」或「一键远程锁屏学习」：隐藏任务栏 + 全屏摄像头人脸识别 + 答题打卡锁屏
      const nowSec = Date.now() / 1000;
      if (lastForceLockAt < 0) {
        lastForceLockAt = fAt;
        if (fAt > 0 && fAt > oAt && (nowSec - fAt) < 600) {
          createLockScreenWindow('家长已要求现在完成摄像头人脸核验与答题打卡', { requireFace: !faceSkip });
        }
      } else if (fAt > lastForceLockAt && fAt > oAt) {
        lastForceLockAt = fAt;
        createLockScreenWindow('家长已要求现在完成摄像头人脸核验与答题打卡', { requireFace: !faceSkip });
      }
      if (lastStudyLockSeq < 0) lastStudyLockSeq = sSeq;
      else if (sSeq > lastStudyLockSeq) {
        lastStudyLockSeq = sSeq;
        createLockScreenWindow('家长已远程下发专注学习锁屏指令', { requireFace: !faceSkip });
      }
    } catch (_) {}
  };
  poll();
  remoteControlTimer = setInterval(poll, 5 * 1000);
  if (remoteControlTimer && typeof remoteControlTimer.unref === 'function') remoteControlTimer.unref();
}

function scheduleAutoLock() {
  if (autoLockTimer) { clearInterval(autoLockTimer); autoLockTimer = null; }
  const lockCfg = (readConfig().lockQuiz) || {};
  const mins = Number(lockCfg.intervalMin || 0);
  if (mins >= 5 && mins <= 240) {
    autoLockTimer = setInterval(() => {
      const activeUntil = Math.max(unlockExpiresAt, getPersistedUnlockUntil());
      if (activeUntil > Date.now()) return;
      if (!lockWin || lockWin.isDestroyed()) createLockScreenWindow();
    }, mins * 60 * 1000);
    if (autoLockTimer && typeof autoLockTimer.unref === 'function') autoLockTimer.unref();
  }
}

async function openApplication() {
  const cfg = readConfig();
  const url = validBaseUrl(cfg.serverUrl) ? cfg.serverUrl.replace(/\/$/, '') : DEFAULT_URL;
  await syncBrandFromServer(url);
  const locale = cfg.locale === 'en' || cfg.locale === 'zh' ? cfg.locale : (/^en(?:-|$)/i.test(app.getLocale()) ? 'en' : 'zh');
  if (!consentIsCurrent(cfg)) createConsentWindow(locale);
  else {
    createMainWindow(url, locale, cfg.theme);
    scheduleAutoLock();
    const activeUntil = Math.max(unlockExpiresAt, getPersistedUnlockUntil());
    if (activeUntil > Date.now() && !process.argv.includes('--reenter-lock')) {
      unlockExpiresAt = activeUntil;
      const remainMin = Math.ceil((activeUntil - Date.now()) / 60000);
      if (remainMin > 0 && remainMin <= 240) {
        startTimedUnlock(remainMin, '恢复剩余开放时长');
      }
      return;
    }
    const shouldReenterLock = process.argv.includes('--reenter-lock') || fs.existsSync(lockStatePath());
    if ((cfg.lockQuiz && cfg.lockQuiz.lockOnStart) || shouldReenterLock) createLockScreenWindow();
  }
}
app.whenReady().then(async () => {
  if (process.platform !== 'darwin') {
    try { Menu.setApplicationMenu(null); } catch (_) {}
  }
  grantMediaPermissions(session.defaultSession);
  grantMediaPermissions(session.fromPartition(DESKTOP_SESSION_PARTITION));
  try {
    await openApplication();
  } catch (error) {
    console.error('[Zhixu AI startup failure]', error);
    dialog.showErrorBox(readConfig().locale === 'en' ? 'Zhixu AI failed to start' : '知序 AI 启动失败', readConfig().locale === 'en' ? 'The desktop app could not start. Reinstall the latest version. If the problem continues, contact your administrator and provide the startup log.' : '客户端无法正常启动。请重新安装最新版；如果问题持续，请联系管理员并提供启动日志。');
    app.quit();
    return;
  }
  configureAutoUpdates();
  startLiveSyncWatcher();
  startRemoteControlPoller();
  startVideoActivityWatcher();
  startEyeCareReminder();
  // 升级重启后自动恢复升级前的锁屏状态（若升级前正处于锁屏或携带 --reenter-lock，立刻无缝恢复锁屏！）
  try {
    let shouldRestoreLock = process.argv.includes('--reenter-lock');
    const rp = postUpdateRestorePath();
    if (fs.existsSync(rp)) {
      const rdata = JSON.parse(fs.readFileSync(rp, 'utf8'));
      try { fs.unlinkSync(rp); } catch (_) {}
      if (rdata && rdata.wasLocked && (Date.now() - Number(rdata.ts || 0)) < 15 * 60 * 1000) {
        shouldRestoreLock = true;
      }
    }
    if (shouldRestoreLock) {
      setTimeout(() => createLockScreenWindow('客户端已自动升级至最新版 V' + PRODUCT_VERSION + '，已恢复专注学习锁屏'), 600);
    }
  } catch (_) {}
  // 防休眠/合盖绕过锁屏守卫：系统从睡眠或锁屏唤醒时立即复查任务栏与硬锁状态
  try {
    const onWakeGuard = () => {
      if (remotePolicy.bedtime_lock_enabled && isInBedtimeWindow(remotePolicy.bedtime_start, remotePolicy.bedtime_end)) {
        enforceHardDisableLock(`🌙 已进入夜间睡眠守护时段（${remotePolicy.bedtime_start}–${remotePolicy.bedtime_end}），请早点休息保护视力！`);
        return;
      }
      if (lockActive && !wechatSandboxActive) {
        setWindowsTaskbarHidden(true);
        if (lockWin && !lockWin.isDestroyed()) {
          lockWin.setAlwaysOnTop(true, 'screen-saver');
          lockWin.setKiosk(true);
          lockWin.focus();
        }
      } else if (unlockExpiresAt > 0 && Date.now() >= unlockExpiresAt) {
        unlockExpiresAt = 0;
        createLockScreenWindow('电脑休眠唤醒后使用时长已结束，请重新完成打卡！');
      }
    };
    powerMonitor.on('resume', onWakeGuard);
    powerMonitor.on('unlock-screen', onWakeGuard);
  } catch (_) {}
  const brandTimer = setInterval(() => {
    const cfg = readConfig();
    const url = validBaseUrl(cfg.serverUrl) ? cfg.serverUrl.replace(/\/$/, '') : DEFAULT_URL;
    syncBrandFromServer(url);
  }, 5 * 60 * 1000);
  if (brandTimer && typeof brandTimer.unref === 'function') brandTimer.unref();
  app.on('activate', () => {
    if (!BrowserWindow.getAllWindows().length) openApplication();
  });
});
app.on('will-quit', () => {
  if (!isInstallingUpdate) setWindowsTaskbarHidden(false);
});
app.on('window-all-closed', () => {
  const lcfg = (readConfig().lockQuiz) || {};
  if (!appIsQuitting && lcfg.deviceKey) return;
  if (!isInstallingUpdate) setWindowsTaskbarHidden(false);
  if (process.platform !== 'darwin') app.quit();
});
