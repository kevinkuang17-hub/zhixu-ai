const { app, BrowserWindow, shell, dialog, Menu, session, Tray, powerMonitor, Notification, net } = require('electron');
const { autoUpdater } = require('electron-updater');
const { execFile, spawn } = require('child_process');
const http = require('http');
const path = require('path');
const fs = require('fs');
const os = require('os');
const crypto = require('crypto');
const { showImmediateUpdateShieldWin, launchUpdateProtectionShield } = require('./src/updater_shield');
const { setWindowsTaskbarHidden, turnOffMonitor, setUserSwitchLogoffBlocked, setLockGuardianState: _kioskSetLockGuardianState, syncLockWatchdogState, openTouchKeyboard, adjustSystemVolume, setSystemVolumeExact } = require('./src/kiosk_guard');
function setLockGuardianState(active) { lockActive = !!active; _kioskSetLockGuardianState(active); }
const { buildLockScreenHtml } = require('./src/lockscreen_tpl');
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

function startTimedUnlock(minutes, reason, opts = {}) {
  const keepTaskbarLocked = Boolean(opts && opts.keepTaskbarLocked);
  if (eyeRestTimer) { clearInterval(eyeRestTimer); eyeRestTimer = null; }
  if (remotePolicy.eye_rest_202020_enabled) {
    eyeRestTimer = setInterval(() => { showEyeRest202020Window(); }, 20 * 60 * 1000);
  }
  const mins = Math.max(1, Math.min(240, Number(minutes) || 20));
  unlockExpiresAt = Date.now() + mins * 60 * 1000;
  // 仅完整开放电脑（打卡通关 / 积分兑换 / 家长解锁）持久化会话；仅刷脸进学习应用绝不持久化免锁状态！
  if (!keepTaskbarLocked) {
    saveUnlockSession(unlockExpiresAt);
  }
  unlockWarnedTwoMin = false;
  closeLockScreenSafely({ keepTaskbarLocked });
  if (keepTaskbarLocked) {
    // 未打卡通关/未兑换积分：保持任务栏隐藏锁死 + 学习空间全屏 Kiosk 安全壳，禁止切出桌面或打开其它软件！
    setWindowsTaskbarHidden(true);
    if (win && !win.isDestroyed()) {
      try { win.setKiosk(true); } catch (_) {}
      try { win.setFullScreen(true); } catch (_) {}
    }
  } else {
    if (win && !win.isDestroyed()) {
      try { win.setKiosk(false); } catch (_) {}
    }
  }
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
        win.webContents.executeJavaScript("try{if('speechSynthesis' in window){window.speechSynthesis.cancel();var u=new SpeechSynthesisUtterance('还有不到2分钟就要自动锁屏啦，请及时保存正在学习的资料哦！');u.lang='zh-CN';u.rate=1.02;window.speechSynthesis.speak(u);}}catch(_){}").catch(() => {});
      } catch (_) {}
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

let manualLockedAt = 0;
function dispatchDesktopToolAction(act, params) {
  const a = String(act || '').toLowerCase();
  if (a === 'lock') {
    // 主动点击「返回锁屏打卡 / 进入锁屏」：彻底清除剩余开放倒计时并隐藏主窗，绝不弹回原先页面！
    manualLockedAt = Date.now();
    unlockExpiresAt = 0;
    clearUnlockSession();
    closeUnlockCountdownHud();
    if (unlockCountdownTimer) { clearInterval(unlockCountdownTimer); unlockCountdownTimer = null; }
    if (win && !win.isDestroyed()) {
      try { win.setKiosk(false); } catch (_) {}
      try { win.setFullScreen(false); } catch (_) {}
      try { win.hide(); } catch (_) {}
    }
    reportLockStateToServer(true);
    createLockScreenWindow('已主动返回专注打卡锁屏');
  }
  else if (a === 'home') {
    if (win && !win.isDestroyed()) {
      const c = readConfig();
      const baseUrl = validBaseUrl(c.serverUrl) ? c.serverUrl.replace(/\/$/, '') : DEFAULT_URL;
      win.loadURL(desktopHomeUrl(baseUrl)).catch(() => {});
    }
  }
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
      const finalName = devName || (c.lockQuiz && c.lockQuiz.deviceName) || ('设备#' + devId);
      saveConfig({ ...c, lockQuiz: { ...(c.lockQuiz || {}), deviceId: devId || (c.lockQuiz && c.lockQuiz.deviceId) || 0, deviceKey: devKey, deviceName: finalName } });
      startRemoteControlPoller();
      if (win && !win.isDestroyed()) {
        win.setTitle(`${PRODUCT_NAME} · V${PRODUCT_VERSION} · 🟢 已配对 · ${finalName}`);
        win.webContents.executeJavaScript('window.__zxPcBound=true;').catch(() => {});
        const baseUrl = validBaseUrl(c.serverUrl) ? c.serverUrl.replace(/\/$/, '') : DEFAULT_URL;
        setTimeout(() => {
          if (win && !win.isDestroyed()) {
            win.loadURL(baseUrl + '/desktop/bound?device_token=' + encodeURIComponent(devKey)).catch(() => {});
          }
        }, 450);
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
  const initLockCfg = (readConfig().lockQuiz) || {};
  const initPairTag = initLockCfg.deviceKey ? ('🟢 已配对 · ' + (initLockCfg.deviceName || '学习电脑')) : '⚪ 未配对';
  win = new BrowserWindow({
    width: 1440, height: 920, minWidth: 1024, minHeight: 680,
    title: `${PRODUCT_NAME} · V${PRODUCT_VERSION} · ${initPairTag}`,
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
  // 标识原生桌面客户端 UA，服务端据此严格隔离「仅限电脑端 App 打开」
  try {
    const baseUa = win.webContents.getUserAgent() || '';
    if (!baseUa.includes('ZhixuDesktopApp/')) {
      win.webContents.setUserAgent(`${baseUa} ZhixuDesktopApp/${PRODUCT_VERSION}`);
    }
  } catch (_) {}
  // 已配对孩子学习电脑启动后自动全屏沉浸（覆盖底部任务栏不留空边），未配对则最大化
  try {
    if (initLockCfg.deviceKey) {
      win.setFullScreen(true);
    } else {
      win.maximize();
    }
  } catch (_) {}
  win.webContents.on('did-finish-load', () => {
    const isBound = Boolean((readConfig().lockQuiz || {}).deviceKey);
    win.webContents.executeJavaScript(`window.__zxPcBound=${isBound ? 'true' : 'false'};`).catch(() => {});
    // 已配对孩子电脑进入任意子应用时，自动注入统一「返回学习空间 / 返回锁屏打卡」悬浮导航条，绝不困在网页版里
    if (isBound) {
      const curUrl = String(win.webContents.getURL() || '');
      if (!curUrl.includes('/desktop/bound') && !curUrl.includes('/login') && !curUrl.startsWith('data:')) {
        win.webContents.executeJavaScript(`(function(){
          if(document.getElementById('zxChildTopbar')||document.getElementById('zxPcFloatingNav')) return;
          var bar=document.createElement('div');
          bar.id='zxPcFloatingNav';
          bar.style.cssText='position:fixed;left:14px;bottom:14px;z-index:2147483000;display:flex;align-items:center;gap:8px;padding:7px 12px;border-radius:999px;background:rgba(15,23,42,.88);backdrop-filter:blur(12px);border:1px solid rgba(255,255,255,.18);box-shadow:0 12px 30px rgba(15,23,42,.32);font-family:"Microsoft YaHei","PingFang SC",sans-serif';
          bar.innerHTML='<button type="button" onclick="location.hash=\\'#__zx_cmd=home&t=\\'+Date.now()" style="border:0;border-radius:999px;padding:6px 14px;background:linear-gradient(135deg,#3b82f6,#06b6d4);color:#fff;font-size:12.5px;font-weight:800;cursor:pointer">🏠 返回学习空间</button>'
            +'<button type="button" onclick="location.hash=\\'#__zx_cmd=lock&t=\\'+Date.now()" style="border:1px solid rgba(255,255,255,.28);border-radius:999px;padding:6px 12px;background:rgba(255,255,255,.12);color:#fff;font-size:12px;font-weight:800;cursor:pointer">🔒 返回锁屏打卡</button>';
          document.body.appendChild(bar);
        })();`).catch(() => {});
      }
    }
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
    const isBound = Boolean((readConfig().lockQuiz || {}).deviceKey);
    if (isBound) {
      // 已配对孩子电脑严禁跳出到外部浏览器（Chrome/Edge），站内链接直接在学习空间窗口内打开
      try {
        const tUrl = new URL(target);
        const baseHost = new URL(validBaseUrl(readConfig().serverUrl) ? readConfig().serverUrl : DEFAULT_URL).host;
        if (tUrl.host === baseHost && win && !win.isDestroyed()) {
          win.loadURL(target).catch(() => {});
        }
      } catch (_) {}
      return { action: 'deny' };
    }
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
function pendingUpdateCheckPath() {
  return path.join(app.getPath('userData'), 'pending_update_check.json');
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
  // 写入升级核验凭证：重启后自动核验版本号是否真的更新，防止静默安装被杀软拦截后无限循环下载！
  try {
    fs.mkdirSync(path.dirname(pendingUpdateCheckPath()), { recursive: true });
    fs.writeFileSync(pendingUpdateCheckPath(), JSON.stringify({
      targetVer, fromVer: PRODUCT_VERSION, installerPath: hasDirect ? directInstallerPath : '', ts: Date.now()
    }), { mode: 0o600 });
  } catch (_) {}
  // 0 毫秒立即弹出 Electron 全屏更新保护屏 + 拉起独立 .ps1 与纯 .cmd 双保险升级器，确保更新全程无空窗、100% 自动重启！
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
  // 仅当正在微信/网课沙盒中时才暂缓；其余场景下载完 100% 自动倒计时 5 秒静默安装并自动重启，无需任何人工点击！
  if (wechatSandboxActive) {
    inPageUpdState = {
      phase: 'ready', ver, pct: 100, notes: notes || [],
      title: '⏳ 新版本已就绪（退出网课/打卡后自动重启升级）',
      desc: `知序 AI V${ver} 已下载完成，当前正在沙盒中不打断使用，退出后自动开启保护屏安装并重启。`,
      leftMeta: '100% · 待沙盒结束',
      rightMeta: '自动无感升级'
    };
    pushInPageUpdateOverlay();
    idleUpdateWaitTimer = setInterval(() => {
      if (!wechatSandboxActive) {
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
      title: '🛡 升级包已就绪 · 即将全自动安装并重启',
      desc: `知序 AI V${ver} 将在 ${sec} 秒后自动开启全屏保护屏静默安装并自动重启恢复，无需人工点击…`,
      leftMeta: '100% · 自动重启升级',
      rightMeta: `${sec}s 后自动执行`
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
                mirrors: [`${baseUrl}/downloads/windows`, `https://gh-proxy.com/${ghRaw}`, `https://ghproxy.net/${ghRaw}`, ghRaw]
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

  // 启动后自检上次自动更新是否真正升上去了：成功则清临时包；若被杀软/UAC 拦截未升上去，则熔断防死循环并直接拉起可视化安装向导自愈！
  try {
    const chkPath = pendingUpdateCheckPath();
    if (fs.existsSync(chkPath)) {
      const rec = JSON.parse(fs.readFileSync(chkPath, 'utf8') || '{}');
      try { fs.unlinkSync(chkPath); } catch (_) {}
      if (rec.targetVer && compareSemverStr(PRODUCT_VERSION, rec.targetVer) >= 0) {
        if (rec.installerPath && fs.existsSync(rec.installerPath)) {
          try { fs.unlinkSync(rec.installerPath); } catch (_) {}
        }
      } else if (rec.targetVer && (Date.now() - Number(rec.ts || 0)) < 15 * 60 * 1000) {
        // 静默覆写失败：暂停 4 小时自动下载防止死循环，并直接拉起已下载好的安装包（带 UAC 提权）一次搞定！
        const cNow = readConfig();
        saveConfig({ ...cNow, lastAutoUpdateCheckTs: Date.now() });
        if (rec.installerPath && fs.existsSync(rec.installerPath)) {
          setTimeout(() => {
            try { shell.openPath(rec.installerPath); } catch (_) {}
          }, 2500);
        }
      }
    }
  } catch (_) {}

  const check = () => {
    // 非手动点击「检查更新」时，4 小时内仅静默检查一次，避免每次打开 APP 都反复弹窗更新
    if (!manualUpdateCheck) {
      const cfgNow = readConfig();
      const lastTs = Number(cfgNow.lastAutoUpdateCheckTs || 0);
      if (lastTs && (Date.now() - lastTs) < 4 * 60 * 60 * 1000) return;
      try { saveConfig({ ...cfgNow, lastAutoUpdateCheckTs: Date.now() }); } catch (_) {}
    }
    return autoUpdater.checkForUpdates().catch((error) => {
      console.error('[Zhixu AI updater] check failed, invoking direct fallback', error);
      runDirectFallbackUpdate('check-failed').catch(() => {});
    });
  };
  setTimeout(check, 6000);
  const timer = setInterval(check, 4 * 60 * 60 * 1000);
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

function closeLockScreenSafely(opts = {}) {
  const keepTaskbarLocked = Boolean(opts && opts.keepTaskbarLocked);
  if (keepTaskbarLocked) {
    // 仅关闭锁屏遮罩切换到授权学习壳：保留 lock_state.json 让底层 Win键/Alt+Tab 键盘钩子与任务栏隐藏继续生效！
    lockActive = false;
    setWindowsTaskbarHidden(true);
  } else {
    setLockGuardianState(false);
    reportLockStateToServer(false);
  }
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
  const html = buildLockScreenHtml({ PRODUCT_VERSION, eyeShieldOn, reasonSafe, remotePolicy, baseUrl, lockCfg, requireFace, hasCustomPin, loadDesktopSrc });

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
    let blurDebounceTimer = null;
    lockWin.on('blur', () => {
      if (!lockActive || wechatSandboxActive || !lockWin || lockWin.isDestroyed()) return;
      if (blurDebounceTimer) clearTimeout(blurDebounceTimer);
      blurDebounceTimer = setTimeout(() => {
        blurDebounceTimer = null;
        if (lockActive && !wechatSandboxActive && lockWin && !lockWin.isDestroyed() && !lockWin.isFocused()) {
          try { lockWin.moveTop(); lockWin.focus(); } catch (_) {}
        }
      }, 180);
    });
    if (lockFocusGuard) clearInterval(lockFocusGuard);
    lockFocusGuard = setInterval(() => {
      if (lockActive && !wechatSandboxActive && lockWin && !lockWin.isDestroyed() && !lockWin.isFocused()) {
        try { lockWin.moveTop(); lockWin.focus(); } catch (_) {}
      }
    }, 1500);
    const handleLockAction = (hostname, searchParams) => {
      const u = { hostname, searchParams };
      if (u.hostname === 'keyboard') { openTouchKeyboard(); return; }
      if (u.hostname === 'sync-now') {
        startRemoteControlPoller();
        if (lockWin && !lockWin.isDestroyed()) {
          lockWin.webContents.executeJavaScript("window.__syncKidsFromServer && window.__syncKidsFromServer(); window.__lockToast && window.__lockToast('✅ 已向家长后台发起实时同步');").catch(() => {});
        }
        return;
      }
      if (u.hostname === 'check-update') { triggerManualUpdateCheck(); return; }
      if (u.hostname === 'install-update') { executePendingUpdateInstall(); return; }
      if (u.hostname === 'dismiss-update') { cancelAutoInstallCountdown(); inPageUpdState = null; pushInPageUpdateOverlay(); return; }
      if (u.hostname === 'vol-up') { adjustSystemVolume('up'); return; }
      if (u.hostname === 'vol-down') { adjustSystemVolume('down'); return; }
      if (u.hostname === 'vol-mute') { adjustSystemVolume('mute'); return; }
      if (u.hostname === 'vol-set') {
        const vRaw = u.searchParams.get('v');
        const mRaw = u.searchParams.get('m');
        const pct = vRaw !== null && vRaw !== '' ? Math.max(0, Math.min(100, Number(vRaw))) : undefined;
        const muted = mRaw === '1' ? true : (mRaw === '0' ? false : undefined);
        setSystemVolumeExact(pct, muted);
        return;
      }
      if (u.hostname === 'sleep-monitor') { turnOffMonitor(); return; }
      if (u.hostname === 'quiz-passed') {
        const policyMins = Math.max(5, Math.min(180, Number(remotePolicy.quiz_unlock_minutes || 30)));
        const reqMin = Number(u.searchParams.get('min'));
        const finalMins = reqMin > 0 ? Math.min(policyMins, reqMin) : policyMins;
        startTimedUnlock(finalMins, `人脸核验 + 智学中心答题通关（家长设定开放 ${finalMins} 分钟）`);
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
          startTimedUnlock(mins, `${memberName} · AI 萌宠乐园限时使用`, { keepTaskbarLocked: true });
          openInApp('/zhixu/class-pets' + tokQs);
          return;
        }
        if (which === 'duolingo') {
          if (!remotePolicy.allow_duolingo) return;
          const mins = Math.max(10, Math.min(180, Number(remotePolicy.xiaodou_time_limit_min || 30)));
          activeAppUsage = { member: memberName, app: 'duolingo', appName: '知序多邻国英语闯关', startedAt: Date.now(), startedIso: nowIso, limitMin: mins };
          startTimedUnlock(mins, `${memberName} · 🦉 知序多邻国英语闯关`, { keepTaskbarLocked: true });
          openInApp('/zhixu/duolingo' + (tokQs ? (tokQs + '&pc_mode=1') : '?pc_mode=1'));
          return;
        }
        if (which === 'lockquiz') {
          if (remotePolicy.allow_learning === false) return;
          const mins = Math.max(10, Math.min(180, Number(remotePolicy.xiaodou_time_limit_min || 30)));
          activeAppUsage = { member: memberName, app: 'lockquiz', appName: '智能学习中心 & 电子书', startedAt: Date.now(), startedIso: nowIso, limitMin: mins };
          startTimedUnlock(mins, `${memberName} · 📖 智能学习中心 & 电子书`, { keepTaskbarLocked: true });
          openInApp('/lockquiz' + (tokQs ? (tokQs + '&pc_mode=1') : '?pc_mode=1'));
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
          startTimedUnlock(mins, `${memberName} · ${cfg.name}限时使用`, { keepTaskbarLocked: true });
          openInApp(cfg.url + (tokQs ? (tokQs + '&pc_mode=1') : '?pc_mode=1'));
          return;
        }
        if (which === 'ai_apps') {
          if (!remotePolicy.allow_ai_apps) return;
          const mins = Math.max(5, Math.min(180, Number(remotePolicy.ai_apps_time_limit_min || 20)));
          activeAppUsage = { member: memberName, app: 'ai_apps', appName: 'AI 教师应用广场', startedAt: Date.now(), startedIso: nowIso, limitMin: mins };
          startTimedUnlock(mins, `${memberName} · AI 教师应用广场限时使用`, { keepTaskbarLocked: true });
          openInApp('/zhixu/ai-apps' + tokQs);
          return;
        }
        if (which === 'xiaodou') {
          if (!remotePolicy.xiaodou_enabled) return;
          const mins = Math.max(5, Math.min(180, Number(remotePolicy.xiaodou_time_limit_min || 30)));
          activeAppUsage = { member: memberName, app: 'xiaodou', appName: '知序小豆辅导', startedAt: Date.now(), startedIso: nowIso, limitMin: mins };
          startTimedUnlock(mins, `${memberName} · 知序小豆限时辅导`, { keepTaskbarLocked: true });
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
              const policyMins = Math.max(5, Math.min(180, Number(remotePolicy.quiz_unlock_minutes || 30)));
              startTimedUnlock(policyMins, `人脸核验 + 答题打卡通过，按家长设定开放 ${policyMins} 分钟`);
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
        const policyMinsFallback = Math.max(5, Math.min(180, Number(remotePolicy.quiz_unlock_minutes || 30)));
        startTimedUnlock(policyMinsFallback, `打卡通过，按家长设定开放 ${policyMinsFallback} 分钟`);
        return;
      }
      if (u.hostname === 'redeem-ok') {
        const minsGranted = Math.max(5, Math.min(120, Number(u.searchParams.get('min') || 20)));
        startTimedUnlock(minsGranted, `积分兑换成功（开放 ${minsGranted} 分钟，到时自动锁屏）`);
        try { if (win && !win.isDestroyed()) win.minimize(); } catch (_) {}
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
        const reqMember = (u.searchParams.get('member') || '').trim();
        const fetchFn = (net && typeof net.fetch === 'function') ? net.fetch.bind(net) : fetch;
        fetchFn(bUrl + '/api/lockquiz/redeem-pc-time', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-Device-Key': lcfg.deviceKey },
          body: JSON.stringify({ device_token: lcfg.deviceKey, minutes: reqMin, cost: reqCost, member: reqMember })
        }).then(r => r.json()).then(d => {
          if (d && d.ok) {
            const minsGranted = Number(d.minutes || reqMin) || 20;
            startTimedUnlock(minsGranted, `积分兑换成功（开放 ${minsGranted} 分钟，到时自动锁屏）`);
            // 兑换成功后立刻将主窗口最小化并释放桌面，让孩子马上正常使用电脑，同时右上角悬浮倒计时到期自动锁回
            try { if (win && !win.isDestroyed()) win.minimize(); } catch (_) {}
          } else if (lockWin && !lockWin.isDestroyed()) {
            const errTxt = (d && d.error) || `当前积分不足（需要 ${reqCost} 积分），请先完成学习打卡赚取积分后再兑换！`;
            lockWin.webContents.executeJavaScript(`window.__redeemMsg(${JSON.stringify(errTxt)}, true);`).catch(() => {});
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
    if (cfg.lockQuiz && cfg.lockQuiz.deviceKey) {
      try { win.setFullScreen(true); } catch (_) {}
    }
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
  unlockExpiresAt = 0;
  clearUnlockSession();
  closeUnlockCountdownHud();
  try { closeCastMediaViewer(); } catch (_) {}
  setLockGuardianState(true);
  try { setUserSwitchLogoffBlocked(true); } catch (_) {}
  if (remoteLockWin && !remoteLockWin.isDestroyed()) {
    remoteLockWin.setAlwaysOnTop(true, 'screen-saver');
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
      setLockGuardianState(false);
      setWindowsTaskbarHidden(false);
      reportLockStateToServer(false);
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
let gameGuardEnabled = true;
let eyeCareEnabled = true;
let eyeCareTimer = null;
let videoGuardKeywords = 'bilibili,哔哩哔哩,抖音,douyin,快手,kuaishou,爱奇艺,iqiyi,腾讯视频,优酷,youku,芒果tv,youtube,西瓜视频,虎牙,斗鱼,小红书,potplayer,vlc,qqlive,qyclient,电影,电视剧,直播';
const GAME_GUARD_KEYWORDS = [
  'steam', 'wegame', 'tgp_daemon', 'epicgames', 'minecraft', 'roblox', 'yuanshen', 'genshin', 'starrail',
  'leagueclient', 'riotclient', 'valorant', 'csgo', 'cs2', 'crossfire', 'dnf', 'pubg', 'tslgame',
  'miniworld', '迷你世界', '蛋仔派对', '4399', '7k7k', 'poki', 'dnplayer', '雷电模拟器', 'mumu',
  'nemuplayer', 'bluestacks', 'nox', 'qqgame', '游戏大厅', '英雄联盟', '原神', '崩坏', '我的世界',
  '植物大战僵尸', 'pvz', '和平精英', '王者荣耀', '无畏契约', '穿越火线', '绝地求生', '赛尔号',
  '洛克王国', '奥比岛', '摩尔庄园', '网易云游戏', '腾讯先锋', '小游戏', 'steamwebhelper', 'logoff', 'tsdiscon', 'netplwiz', 'lusrmgr', '切换用户'
];
const BROWSER_PROC_NAMES = new Set(['msedge', 'chrome', 'firefox', '360se', '360chrome', 'qqbrowser', 'sogouexplorer', 'brave', 'opera']);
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
    if (videoWatcherBusy || (!videoGuardEnabled && !gameGuardEnabled)) return;
    if ((lockWin && !lockWin.isDestroyed()) || (remoteLockWin && !remoteLockWin.isDestroyed())) return;
    const cfg = readConfig();
    const lockCfg = cfg.lockQuiz || {};
    if (!lockCfg.deviceKey) return; // Only active on paired child computers
    const videoKwList = videoGuardEnabled
      ? String(videoGuardKeywords || '').split(/[,，\n]+/).map(s => s.trim().toLowerCase()).filter(s => s.length >= 2)
      : [];
    const gameKwList = gameGuardEnabled ? GAME_GUARD_KEYWORDS : [];
    if (!videoKwList.length && !gameKwList.length) return;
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
        const procLow = proc.toLowerCase();
        const lower = (proc + ' ' + title).toLowerCase();
        // Never trigger on Zhixu AI itself
        if (lower.includes('zhixu') || lower.includes('知序') || procLow === 'electron') continue;
        const gameHit = gameKwList.find(k => lower.includes(k));
        const videoHit = !gameHit ? videoKwList.find(k => lower.includes(k)) : null;
        const hit = gameHit || videoHit;
        if (hit) {
          const safeProc = proc.replace(/[^a-zA-Z0-9._-]/g, '');
          try {
            if (gameHit && safeProc && !BROWSER_PROC_NAMES.has(procLow)) {
              // 独立游戏/模拟器客户端：直接强制终止进程，绝不允许后台偷偷运行！
              execFile('powershell.exe', ['-NoProfile', '-WindowStyle', 'Hidden', '-Command', `Stop-Process -Name '${safeProc}' -Force -ErrorAction SilentlyContinue`], { windowsHide: true }, () => {});
            } else {
              // 浏览器网页游戏/视频：暂停媒体并最小化窗口，防止抢焦点闪屏
              const minCmd = `Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public class ZxMin { [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c); [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, UIntPtr dwExtraInfo); }'; [ZxMin]::keybd_event(0xB3,0,0,[UIntPtr]::Zero); [ZxMin]::keybd_event(0xB3,0,2,[UIntPtr]::Zero); Get-Process -Name '${safeProc}' -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | ForEach-Object { [ZxMin]::ShowWindow($_.MainWindowHandle, 6) | Out-Null }`;
              execFile('powershell.exe', ['-NoProfile', '-WindowStyle', 'Hidden', '-Command', minCmd], { windowsHide: true }, () => {});
            }
          } catch (_) {}
          const reason = gameHit
            ? `⛔ 检测到禁止运行的游戏/非常规娱乐程序「${title.slice(0, 40)}」（进程：${proc}），已自动拦截关闭并通知家长！`
            : `检测到打开了视频/娱乐内容「${title.slice(0, 40)}」（进程：${proc}，命中规则：${hit}）`;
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
  videoWatcherTimer = setInterval(scan, 3000);
  if (videoWatcherTimer && typeof videoWatcherTimer.unref === 'function') videoWatcherTimer.unref();
}

let castMediaWin = null;
let lastCastSeq = -1;
function closeCastMediaViewer() {
  if (castMediaWin && !castMediaWin.isDestroyed()) {
    try { castMediaWin.destroy(); } catch (_) {}
  }
  castMediaWin = null;
}
function openCastMediaViewer(cast, baseUrl) {
  closeCastMediaViewer();
  if (!cast || !Array.isArray(cast.items) || !cast.items.length) return;
  const endAtMs = Number(cast.expires_at || 0) * 1000;
  if (endAtMs > 0 && endAtMs <= Date.now()) return;
  const items = cast.items.map(it => ({
    url: /^https?:\/\//i.test(String(it.url || '')) ? String(it.url) : (baseUrl.replace(/\/$/, '') + String(it.url || '')),
    kind: String(it.kind || 'image'),
    name: String(it.name || '资料')
  }));
  const titleSafe = String(cast.title || '家长推送学习资料').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  castMediaWin = new BrowserWindow({
    width: 1280, height: 820,
    fullscreen: true,
    frame: false,
    alwaysOnTop: true,
    backgroundColor: '#0b1220',
    webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true }
  });
  castMediaWin.setAlwaysOnTop(true, 'screen-saver');
  const html = `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>${titleSafe}</title>
<style>
*{box-sizing:border-box;margin:0;padding:0;font-family:"Microsoft YaHei","PingFang SC",sans-serif}
html,body{width:100%;height:100%;overflow:hidden;background:#0b1220;color:#f8fafc;display:flex;flex-direction:column}
.bar{height:58px;padding:0 18px;background:rgba(15,23,42,.96);border-bottom:1px solid #1e293b;display:flex;align-items:center;justify-content:space-between;gap:10px;flex-shrink:0}
.grp{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.pill{padding:5px 12px;border-radius:999px;font-size:12.5px;font-weight:800;background:#1e293b;color:#e2e8f0;border:1px solid #334155}
.pill.timer{background:#fef3c7;color:#b45309;border-color:#fcd34d;font-variant-numeric:tabular-nums}
button{border:1px solid #334155;background:#1e293b;color:#f8fafc;border-radius:999px;padding:6px 13px;font-size:12.5px;font-weight:800;cursor:pointer;transition:all .15s}
button:hover{background:#2563eb;border-color:#3b82f6}
button.danger{background:#dc2626;border-color:#ef4444}
.stage{flex:1;position:relative;overflow:auto;display:flex;align-items:center;justify-content:center;padding:18px;background:radial-gradient(circle at 50% 45%,#172033,#0b1220)}
.stage img{max-width:92%;max-height:92%;border-radius:14px;box-shadow:0 20px 60px rgba(0,0,0,.55);transition:transform .16s ease;transform-origin:center center}
.stage iframe{width:92%;height:96%;border:0;border-radius:14px;background:#fff;box-shadow:0 20px 60px rgba(0,0,0,.55);transform-origin:top center;transition:transform .16s ease}
.stage video{max-width:92%;max-height:92%;border-radius:14px;background:#000;box-shadow:0 20px 60px rgba(0,0,0,.55)}
.foot{height:40px;background:rgba(15,23,42,.92);border-top:1px solid #1e293b;display:flex;align-items:center;justify-content:center;gap:18px;font-size:12px;color:#94a3b8;flex-shrink:0}
</style></head><body>
<div class="bar">
  <div class="grp">
    <strong style="font-size:15px;color:#38bdf8">📺 ${titleSafe}</strong>
    <span class="pill" id="pgBadge">第 1 / ${items.length} 页</span>
    <span class="pill timer" id="tmBadge">⏱️ 计算中…</span>
  </div>
  <div class="grp">
    <button type="button" onclick="step(-1)">⬆ 上一页</button>
    <button type="button" onclick="step(1)">⬇ 下一页</button>
    <button type="button" onclick="zoom(-0.2)">🔍- 缩小</button>
    <span class="pill" id="zmBadge">100%</span>
    <button type="button" onclick="zoom(0.2)">🔍+ 放大</button>
    <button type="button" onclick="resetView()">100% 复原</button>
    <button type="button" onclick="rotate90()">↻ 旋转</button>
    <button type="button" id="vidSpdBtn" style="display:none" onclick="cycleSpeed()">⏩ 1.0×</button>
    <button type="button" id="vidMuteBtn" style="display:none" onclick="toggleMute()">🔊 声音</button>
    <button type="button" class="danger" onclick="closeMe()">✕ 结束展示</button>
  </div>
</div>
<div class="stage" id="stage"></div>
<div class="foot"><span id="fnTxt"></span><span>快捷键：↑/↓/←/→ 上下翻页 · +/- 放大缩小 · 滚轮缩放 · Esc 结束</span></div>
<script>
const ITEMS = ${JSON.stringify(items)};
const END_AT = ${endAtMs};
let idx = 0, scale = 1, rot = 0;
function render(){
  const it = ITEMS[idx]; if(!it) return;
  document.getElementById('pgBadge').textContent = '第 ' + (idx+1) + ' / ' + ITEMS.length + ' 页';
  document.getElementById('fnTxt').textContent = '📄 ' + it.name;
  document.getElementById('zmBadge').textContent = Math.round(scale * 100) + '%';
  const st = document.getElementById('stage');
  const sb = document.getElementById('vidSpdBtn'), mb = document.getElementById('vidMuteBtn');
  if(sb) sb.style.display = it.kind === 'video' ? 'inline-block' : 'none';
  if(mb) mb.style.display = it.kind === 'video' ? 'inline-block' : 'none';
  if(it.kind === 'video'){
    st.innerHTML = '<video id="mVid" src="' + it.url + '" controls autoplay playsinline></video>';
  } else if(it.kind === 'pdf'){
    st.innerHTML = '<iframe id="mPdf" src="' + it.url + '#toolbar=1&navpanes=0" style="transform:scale(' + scale + ')"></iframe>';
  } else {
    st.innerHTML = '<img id="mImg" src="' + it.url + '" alt="作业展示" style="transform:scale(' + scale + ') rotate(' + rot + 'deg)">';
  }
}
function applyXform(){
  document.getElementById('zmBadge').textContent = Math.round(scale * 100) + '%';
  const im = document.getElementById('mImg');
  if(im) im.style.transform = 'scale(' + scale + ') rotate(' + rot + 'deg)';
  const pf = document.getElementById('mPdf');
  if(pf) pf.style.transform = 'scale(' + scale + ')';
}
function step(d){ idx = (idx + d + ITEMS.length) % ITEMS.length; scale = 1; rot = 0; render(); }
function zoom(d){ scale = Math.max(0.5, Math.min(3.0, Number((scale + d).toFixed(2)))); applyXform(); }
function resetView(){ scale = 1; rot = 0; applyXform(); }
function rotate90(){ rot = (rot + 90) % 360; applyXform(); }
const SPEEDS = [0.75, 1.0, 1.25, 1.5]; let spdIdx = 1;
function cycleSpeed(){
  spdIdx = (spdIdx + 1) % SPEEDS.length;
  const v = document.getElementById('mVid'); if(v) v.playbackRate = SPEEDS[spdIdx];
  const b = document.getElementById('vidSpdBtn'); if(b) b.textContent = '⏩ ' + SPEEDS[spdIdx].toFixed(2).replace(/0$/,'') + '×';
}
function toggleMute(){
  const v = document.getElementById('mVid'); if(!v) return;
  v.muted = !v.muted;
  const b = document.getElementById('vidMuteBtn'); if(b) b.textContent = v.muted ? '🔇 已静音' : '🔊 声音';
}
function closeMe(){ location.hash = '#__zx_cast=close&_t=' + Date.now(); }
window.addEventListener('wheel', e => { if(e.ctrlKey || document.getElementById('mImg')){ e.preventDefault(); zoom(e.deltaY < 0 ? 0.15 : -0.15); } }, { passive: false });
window.addEventListener('keydown', e => {
  if(e.key === 'ArrowRight' || e.key === 'ArrowDown' || e.key === 'PageDown') step(1);
  else if(e.key === 'ArrowLeft' || e.key === 'ArrowUp' || e.key === 'PageUp') step(-1);
  else if(e.key === '+' || e.key === '=') zoom(0.2);
  else if(e.key === '-') zoom(-0.2);
  else if(e.key === '0') resetView();
  else if(e.key === 'Escape') closeMe();
});
function tickTimer(){
  if(!END_AT){ document.getElementById('tmBadge').textContent = '⏱️ 持续展示'; return; }
  const left = Math.max(0, Math.floor((END_AT - Date.now()) / 1000));
  const mm = String(Math.floor(left / 60)).padStart(2, '0');
  const ss = String(left % 60).padStart(2, '0');
  document.getElementById('tmBadge').textContent = '⏱️ 剩余展示 ' + mm + ':' + ss;
  if(left <= 0) closeMe();
}
render(); tickTimer(); setInterval(tickTimer, 1000);
</script></body></html>`;
  castMediaWin.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(html)).catch(() => {});
  castMediaWin.webContents.on('did-navigate-in-page', (_ev, target) => {
    if (String(target || '').includes('#__zx_cast=close')) closeCastMediaViewer();
  });
  castMediaWin.on('closed', () => { castMediaWin = null; });
}

let lastStudyLockSeq = -1;
let lastUnlockNowSeq = -1;
let lastForceLockAt = -1;
let lastOpenNowAt = -1;
let lastPauseActive = false;
let lastAppPermSig = '';
function startRemoteControlPoller() {
  if (remoteControlTimer) { clearInterval(remoteControlTimer); remoteControlTimer = null; }
  const poll = async () => {
    const cfg = readConfig();
    const lockCfg = cfg.lockQuiz || {};
    if (!lockCfg.deviceKey) return;
    const baseUrl = validBaseUrl(cfg.serverUrl) ? cfg.serverUrl.replace(/\/$/, '') : DEFAULT_URL;
    try {
      const curAppLabel = (activeAppUsage && activeAppUsage.appName)
        ? activeAppUsage.appName
        : ((lockWin && !lockWin.isDestroyed()) ? '' : ((win && !win.isDestroyed() && win.isVisible()) ? '专属学习空间' : ''));
      const pollUrl = baseUrl + '/api/lockquiz/remote-control?client_ver=' + encodeURIComponent(PRODUCT_VERSION)
        + (curAppLabel ? ('&active_app=' + encodeURIComponent(curAppLabel)) : '');
      const resp = await fetch(pollUrl, {
        method: 'GET',
        headers: { 'X-Device-Key': lockCfg.deviceKey, 'Accept': 'application/json' },
        signal: AbortSignal.timeout(8000),
      });
      if (resp.status === 401) {
        // 家长已在网页端解除配对或作废密钥：电脑端立即自动解绑、解除锁屏并恢复任务栏，不再孤立锁死！
        const cNow = readConfig();
        const oldLk = cNow.lockQuiz || {};
        saveConfig({ ...cNow, lockQuiz: { ...oldLk, deviceId: 0, deviceKey: '', deviceName: '' } });
        lockActive = false;
        clearUnlockSession();
        closeUnlockCountdownHud();
        try { syncLockWatchdogState(false); } catch (_) {}
        try { setWindowsTaskbarHidden(false); } catch (_) {}
        try { setUserSwitchLogoffBlocked(false); } catch (_) {}
        if (lockWin && !lockWin.isDestroyed()) { try { lockWin.destroy(); } catch (_) {} lockWin = null; }
        if (remoteLockWin && !remoteLockWin.isDestroyed()) { try { remoteLockWin.destroy(); } catch (_) {} remoteLockWin = null; }
        if (win && !win.isDestroyed()) {
          win.setTitle(`${PRODUCT_NAME} · V${PRODUCT_VERSION} · ⚪ 未配对`);
          win.show();
          win.loadURL(baseUrl + '/login').catch(() => {});
        }
        return;
      }
      if (!resp.ok) return;
      const data = await resp.json();
      if (!data || !data.ok) return;
      if (typeof data.video_guard_enabled === 'boolean') videoGuardEnabled = data.video_guard_enabled;
      if (typeof data.game_guard_enabled === 'boolean') {
        gameGuardEnabled = data.game_guard_enabled;
        remotePolicy.game_guard_enabled = data.game_guard_enabled;
      }
      if (typeof data.quiz_unlock_minutes === 'number' && data.quiz_unlock_minutes >= 5) {
        remotePolicy.quiz_unlock_minutes = Math.max(5, Math.min(180, Number(data.quiz_unlock_minutes)));
      }
      if (typeof data.eye_care_enabled === 'boolean') {
        eyeCareEnabled = data.eye_care_enabled;
        remotePolicy.eye_care_enabled = data.eye_care_enabled;
        applyEyeCareOverlayToWindow(win, eyeCareEnabled);
      }
      if (typeof data.allow_pets === 'boolean') remotePolicy.allow_pets = data.allow_pets;
      if (typeof data.allow_duolingo === 'boolean') remotePolicy.allow_duolingo = data.allow_duolingo;
      if (typeof data.allow_science_lab === 'boolean') remotePolicy.allow_science_lab = data.allow_science_lab;
      if (typeof data.allow_quiet_book === 'boolean') remotePolicy.allow_quiet_book = data.allow_quiet_book;
      if (typeof data.allow_perler_beads === 'boolean') remotePolicy.allow_perler_beads = data.allow_perler_beads;
      if (typeof data.allow_beatbox === 'boolean') remotePolicy.allow_beatbox = data.allow_beatbox;
      if (typeof data.allow_guka_squishy === 'boolean') remotePolicy.allow_guka_squishy = data.allow_guka_squishy;
      if (typeof data.allow_story_book === 'boolean') remotePolicy.allow_story_book = data.allow_story_book;
      if (typeof data.allow_dream_town === 'boolean') remotePolicy.allow_dream_town = data.allow_dream_town;
      if (typeof data.allow_ai_apps === 'boolean') remotePolicy.allow_ai_apps = data.allow_ai_apps;
      if (typeof data.allow_wechat_checkin === 'boolean') remotePolicy.allow_wechat_checkin = data.allow_wechat_checkin;
      if (typeof data.allow_online_class === 'boolean') remotePolicy.allow_online_class = data.allow_online_class;
      if (typeof data.allow_screen_tools === 'boolean') remotePolicy.allow_screen_tools = data.allow_screen_tools;
      if (typeof data.eye_rest_202020_enabled === 'boolean') remotePolicy.eye_rest_202020_enabled = data.eye_rest_202020_enabled;
      if (typeof data.bedtime_lock_enabled === 'boolean') remotePolicy.bedtime_lock_enabled = data.bedtime_lock_enabled;
      if (data.bedtime_start) remotePolicy.bedtime_start = String(data.bedtime_start);
      if (data.bedtime_end) remotePolicy.bedtime_end = String(data.bedtime_end);
      if (typeof data.xiaodou_enabled === 'boolean') remotePolicy.xiaodou_enabled = data.xiaodou_enabled;
      if (typeof data.xiaodou_homework_only === 'boolean') remotePolicy.xiaodou_homework_only = data.xiaodou_homework_only;
      if (typeof data.allow_learning === 'boolean') remotePolicy.allow_learning = data.allow_learning;
      // 检测家长在网页版/手机 App 修改应用授权开关，5 秒内自动热刷新电脑端专属学习空间
      try {
        const permSig = JSON.stringify([
          remotePolicy.xiaodou_enabled, remotePolicy.xiaodou_homework_only,
          remotePolicy.allow_learning, remotePolicy.allow_pets, remotePolicy.allow_duolingo,
          remotePolicy.allow_science_lab, remotePolicy.allow_quiet_book, remotePolicy.allow_perler_beads,
          remotePolicy.allow_beatbox, remotePolicy.allow_guka_squishy, remotePolicy.allow_story_book,
          remotePolicy.allow_dream_town, remotePolicy.allow_ai_apps, remotePolicy.allow_wechat_checkin,
          remotePolicy.allow_online_class, remotePolicy.allow_screen_tools
        ]);
        if (lastAppPermSig && permSig !== lastAppPermSig) {
          if (win && !win.isDestroyed()) {
            const curU = String(win.webContents.getURL() || '');
            if (curU.includes('/desktop/bound')) {
              win.webContents.reloadIgnoringCache();
            }
          }
        }
        lastAppPermSig = permSig;
      } catch (_) {}
      if (data.pet_time_limit_min) remotePolicy.pet_time_limit_min = Number(data.pet_time_limit_min);
      if (data.ai_apps_time_limit_min) remotePolicy.ai_apps_time_limit_min = Number(data.ai_apps_time_limit_min);
      if (data.xiaodou_time_limit_min) remotePolicy.xiaodou_time_limit_min = Number(data.xiaodou_time_limit_min);
      if (data.wechat_time_limit_min) remotePolicy.wechat_time_limit_min = Number(data.wechat_time_limit_min);
      if (data.online_class_time_limit_min) remotePolicy.online_class_time_limit_min = Number(data.online_class_time_limit_min);
      // 夜间就寝自动硬锁（睡眠守护）
      if (remotePolicy.bedtime_lock_enabled && isInBedtimeWindow(remotePolicy.bedtime_start, remotePolicy.bedtime_end)) {
        createRemoteDisabledWindow(`🌙 已进入夜间睡眠守护时段（${remotePolicy.bedtime_start}–${remotePolicy.bedtime_end}），请早点休息保护视力！`);
        return;
      }
      if (typeof data.video_guard_keywords === 'string' && data.video_guard_keywords.trim()) {
        videoGuardKeywords = data.video_guard_keywords.trim();
      }
      // 家长远程投屏（相册作业图片 / PDF 文档 / 视频）：自动全屏展示并支持倒计时/翻页/缩放
      if (data.cast_media && typeof data.cast_media === 'object') {
        const cm = data.cast_media;
        const cSeq = Number(cm.cast_seq || 0);
        if (lastCastSeq < 0) {
          lastCastSeq = cSeq;
          if (cm.active && Number(cm.expires_at || 0) * 1000 > Date.now() + 3000) {
            openCastMediaViewer(cm, baseUrl);
          }
        } else if (cSeq > lastCastSeq) {
          lastCastSeq = cSeq;
          if (cm.active && Number(cm.expires_at || 0) * 1000 > Date.now() + 2000) {
            openCastMediaViewer(cm, baseUrl);
          } else {
            closeCastMediaViewer();
          }
        }
      }
      const sSeq = Number(data.study_lock_seq || 0);
      const uSeq = Number(data.unlock_now_seq || 0);
      const fAt = Number(data.force_lock_at || 0);
      const oAt = Number(data.open_now_at || 0);
      const overrideUntilSec = Number(data.remote_override_until || 0);
      const pauseActive = Boolean(data.pause_active);
      const faceSkip = Boolean(data.face_skip_active);
      // 1. 家长「立即锁定」或「停用整台电脑」：最高优先级，隐藏任务栏 + 全屏硬锁（答题也解不开）
      if (data.hard_lock_active === true || data.computer_enabled === false) {
        createRemoteDisabledWindow(data.lock_message);
        return;
      } else if (remoteLockWin && !remoteLockWin.isDestroyed()) {
        setLockGuardianState(false);
        setWindowsTaskbarHidden(false);
        remoteLockWin.destroy();
        remoteLockWin = null;
      }
      // 2. 家长「立即开放」/「临时开放 N 分钟」/「今天暂停」：精准同步时长与状态（新序列号 uSeq 无视本地时钟偏差强制放行）
      const applyParentOpen = (forceFromSeq = false) => {
        if (!forceFromSeq && manualLockedAt > 0 && oAt > 0 && (oAt * 1000) < manualLockedAt) {
          return;
        }
        manualLockedAt = 0;
        const nowMs = Date.now();
        const endToday = new Date();
        endToday.setHours(23, 59, 59, 999);
        const overrideMs = overrideUntilSec > 0 ? overrideUntilSec * 1000 : 0;
        if (overrideMs > nowMs + 15000 && (endToday.getTime() - overrideMs) > 5 * 60 * 1000) {
          // 家长下发了「临时开放 N 分钟」：启动精确倒计时悬浮条，到期自动锁回！
          const remMin = Math.max(1, Math.ceil((overrideMs - nowMs) / 60000));
          startTimedUnlock(remMin, '家长远程临时开放电脑');
          return;
        }
        // 未指定短时限时开放时，仅开放 60 分钟（或到当日截止），避免把历史开放记录永久绕过开机锁屏
        unlockExpiresAt = Math.min(endToday.getTime(), nowMs + 60 * 60 * 1000);
        saveUnlockSession(unlockExpiresAt);
        closeLockScreenSafely();
      };
      if (pauseActive && !lastPauseActive) {
        lastPauseActive = true;
        const endToday = new Date();
        endToday.setHours(23, 59, 59, 999);
        unlockExpiresAt = endToday.getTime();
        saveUnlockSession(unlockExpiresAt);
        if (lockWin && !lockWin.isDestroyed()) closeLockScreenSafely();
      } else if (!pauseActive) {
        lastPauseActive = false;
      }
      if (lastOpenNowAt < 0) {
        // 首次启动仅记录服务端历史开放时间戳，绝不因历史开放记录把刚进入的锁屏自动弹掉！
        // 仅当存在「当前仍在生效的限时开放窗口」或「30秒内刚刚下发的新开放指令」时才放行。
        lastOpenNowAt = oAt;
        const nowMs0 = Date.now();
        const overrideMs0 = overrideUntilSec > 0 ? overrideUntilSec * 1000 : 0;
        const isFreshOpen = oAt > 0 && oAt >= fAt && oAt >= Number(data.hard_lock_at || 0) && ((nowMs0 / 1000) - oAt) < 30;
        const hasActiveTimedWindow = overrideMs0 > nowMs0 + 15000 && ((overrideMs0 - nowMs0) <= 4 * 60 * 60 * 1000);
        if (isFreshOpen || hasActiveTimedWindow) applyParentOpen();
      } else if (oAt > lastOpenNowAt) {
        lastOpenNowAt = oAt;
        applyParentOpen();
      }
      if (lastUnlockNowSeq < 0) lastUnlockNowSeq = uSeq;
      else if (uSeq > lastUnlockNowSeq) {
        lastUnlockNowSeq = uSeq;
        applyParentOpen(true);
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

let lastUnlockedSinceTs = Date.now();
function scheduleAutoLock() {
  if (autoLockTimer) { clearInterval(autoLockTimer); autoLockTimer = null; }
  const lockCfg = (readConfig().lockQuiz) || {};
  const isPaired = Boolean(lockCfg.deviceKey);
  const rawMins = Number(lockCfg.intervalMin);
  // 已配对孩子电脑默认每 20 分钟自动复锁（除非家长显式设为 -1 关闭）；每 15 秒巡检一次防止休眠/计时漂移漏锁
  const mins = (Number.isFinite(rawMins) && rawMins >= 5 && rawMins <= 240)
    ? rawMins
    : (isPaired && rawMins !== -1 ? 20 : 0);
  if (mins >= 5 && mins <= 240) {
    lastUnlockedSinceTs = Date.now();
    autoLockTimer = setInterval(() => {
      if (isInstallingUpdate) return;
      if (lockWin && !lockWin.isDestroyed()) { lastUnlockedSinceTs = Date.now(); return; }
      const activeUntil = Math.max(unlockExpiresAt, getPersistedUnlockUntil());
      if (activeUntil > Date.now()) { lastUnlockedSinceTs = Date.now(); return; }
      if (activeUntil > 0 && activeUntil <= Date.now()) {
        unlockExpiresAt = 0;
        clearUnlockSession();
        createLockScreenWindow('开放使用时长已结束，已自动锁屏，请完成学习打卡！');
        return;
      }
      if ((Date.now() - lastUnlockedSinceTs) >= mins * 60 * 1000) {
        lastUnlockedSinceTs = Date.now();
        createLockScreenWindow(`已连续使用 ${mins} 分钟，已自动进入专注学习打卡锁屏！`);
      }
    }, 15 * 1000);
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
    // 已配对孩子电脑自动注册 Windows 开机自启（带 --reenter-lock），并禁止孩子切换系统用户/注销/Win+L 绕过管控
    try {
      if (process.platform === 'win32' && cfg.lockQuiz && cfg.lockQuiz.deviceKey) {
        setUserSwitchLogoffBlocked(true);
        if (app.isPackaged && cfg.lockQuiz.autoLaunch !== false) {
          app.setLoginItemSettings({ openAtLogin: true, args: ['--reenter-lock'] });
        }
      }
    } catch (_) {}
    scheduleAutoLock();
    const activeUntil = Math.max(unlockExpiresAt, getPersistedUnlockUntil());
    if (activeUntil > Date.now() && !process.argv.includes('--reenter-lock')) {
      const remainMin = Math.ceil((activeUntil - Date.now()) / 60000);
      if (remainMin > 0 && remainMin <= 240) {
        unlockExpiresAt = activeUntil;
        startTimedUnlock(remainMin, '恢复剩余开放时长');
        return;
      }
      // 超过 4 小时的历史残留会话（例如旧版写入到 23:59:59 的记录）直接清理并正常锁屏
      clearUnlockSession();
    }
    const shouldReenterLock = process.argv.includes('--reenter-lock') || fs.existsSync(lockStatePath());
    const pairedAutoLock = Boolean(cfg.lockQuiz && cfg.lockQuiz.deviceKey && cfg.lockQuiz.lockOnStart !== false);
    if ((cfg.lockQuiz && cfg.lockQuiz.lockOnStart) || pairedAutoLock || shouldReenterLock) createLockScreenWindow();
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
    const errDetail = (error && error.message) ? ('\n\n错误详情：' + String(error.message).slice(0, 200)) : '';
    dialog.showErrorBox(readConfig().locale === 'en' ? 'Zhixu AI failed to start' : '知序 AI 启动失败', (readConfig().locale === 'en' ? 'The desktop app could not start. Reinstall the latest version.' : '客户端无法正常启动。请重新安装最新版；如果问题持续，请联系管理员并提供以下错误：') + errDetail);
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
        createRemoteDisabledWindow(`🌙 已进入夜间睡眠守护时段（${remotePolicy.bedtime_start}–${remotePolicy.bedtime_end}），请早点休息保护视力！`);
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
  if (!isInstallingUpdate) {
    setWindowsTaskbarHidden(false);
    if (appIsQuitting) setUserSwitchLogoffBlocked(false);
  }
});
app.on('window-all-closed', () => {
  const lcfg = (readConfig().lockQuiz) || {};
  if (!appIsQuitting && lcfg.deviceKey) return;
  if (!isInstallingUpdate) setWindowsTaskbarHidden(false);
  if (process.platform !== 'darwin') app.quit();
});
