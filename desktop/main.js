const { app, BrowserWindow, shell, dialog, Menu } = require('electron');
const { autoUpdater } = require('electron-updater');
const path = require('path');
const fs = require('fs');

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

app.setName(PRODUCT_NAME);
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

function buildDesktopMenu(baseUrl) {
  const origin = validBaseUrl(baseUrl) ? baseUrl.replace(/\/$/, '') : DEFAULT_URL;
  const openInApp = (subPath) => {
    if (win && !win.isDestroyed()) win.loadURL(origin + subPath);
  };
  const template = [
    {
      label: PRODUCT_NAME,
      submenu: [
        { label: '返回桌面首页', click: () => openInApp('/desktop') },
        { label: '客户端下载中心', click: () => openInApp('/downloads') },
        { type: 'separator' },
        {
          label: '检查客户端更新',
          click: () => {
            if (!app.isPackaged || process.platform !== 'win32') {
              dialog.showMessageBox(win || undefined, {
                type: 'info',
                title: PRODUCT_NAME,
                message: `当前版本 V${PRODUCT_VERSION}`,
                detail: '可在「客户端下载中心」查看并下载最新官方安装包。'
              }).catch(() => {});
              return;
            }
            autoUpdater.checkForUpdates().catch(() => {
              dialog.showMessageBox(win || undefined, {
                type: 'info',
                title: PRODUCT_NAME,
                message: `当前版本 V${PRODUCT_VERSION}`,
                detail: '暂未检测到更新，您也可以在「客户端下载中心」手动下载最新安装包。'
              }).catch(() => {});
            });
          }
        },
        { type: 'separator' },
        { role: 'reload', label: '刷新页面' },
        { role: 'quit', label: '退出' }
      ]
    },
    {
      label: '协议与帮助',
      submenu: [
        { label: '《用户协议》', click: () => shell.openExternal(TERMS_URL) },
        { label: '《隐私政策》', click: () => shell.openExternal(PRIVACY_URL) },
        { type: 'separator' },
        {
          label: '关于 ' + PRODUCT_NAME,
          click: () => {
            dialog.showMessageBox(win || undefined, {
              type: 'info',
              title: '关于 ' + PRODUCT_NAME,
              message: `${PRODUCT_NAME} V${PRODUCT_VERSION}`,
              detail: `协议版本：${TERMS_VERSION}\n自定义协议：zhixuai://\n官方地址：${origin}`
            }).catch(() => {});
          }
        }
      ]
    }
  ];
  try {
    Menu.setApplicationMenu(Menu.buildFromTemplate(template));
  } catch (_) {}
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
    autoHideMenuBar: false,
    webPreferences: {
      partition: DESKTOP_SESSION_PARTITION,
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      preload: path.join(__dirname, 'preload.js')
    }
  });
  buildDesktopMenu(url);
  attachInAppDownloadHandler(win);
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
  win.on('closed', () => { win = null; });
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

function configureAutoUpdates() {
  // Only the packaged Windows build has a published generic update feed.
  if (!app.isPackaged || process.platform !== 'win32') return;

  autoUpdater.autoDownload = false;
  autoUpdater.autoInstallOnAppQuit = false;
  autoUpdater.allowDowngrade = false;

  let promptOpen = false;
  const english = () => readConfig().locale === 'en';
  autoUpdater.on('error', (error) => {
    console.error('[Zhixu AI updater]', error);
    if (win && !win.isDestroyed()) win.setProgressBar(-1);
  });

  autoUpdater.on('update-available', async (info) => {
    if (!win || win.isDestroyed() || promptOpen) return;
    promptOpen = true;
    try {
      const result = await dialog.showMessageBox(win, {
        type: 'info',
        title: english() ? 'Zhixu AI Update' : '知序 AI 更新',
        message: english() ? `A new Zhixu AI version is available: V${info.version}` : `发现知序 AI 新版本 V${info.version}`,
        detail: english() ? 'Install after download or choose to do it later.' : '下载完成后可以立即安装，也可以稍后安装。',
        buttons: english() ? ['Download update', 'Later'] : ['下载更新', '稍后'],
        defaultId: 0,
        cancelId: 1,
        noLink: true
      });
      if (result.response === 0) await autoUpdater.downloadUpdate();
    } catch (error) {
      console.error('[Zhixu AI updater]', error);
    } finally {
      promptOpen = false;
    }
  });

  autoUpdater.on('download-progress', (progress) => {
    if (win && !win.isDestroyed()) win.setProgressBar(Math.max(0, Math.min(1, progress.percent / 100)));
  });

  autoUpdater.on('update-downloaded', async (info) => {
    if (win && !win.isDestroyed()) win.setProgressBar(-1);
    if (!win || win.isDestroyed() || promptOpen) return;
    promptOpen = true;
    try {
      const result = await dialog.showMessageBox(win, {
        type: 'info',
        title: english() ? 'Zhixu AI update is ready' : '知序 AI 更新已就绪',
        message: english() ? `V${info.version} has been downloaded` : `V${info.version} 已下载完成`,
        detail: english() ? 'Restart now to install, or install automatically when you quit later.' : '现在重启安装，或稍后退出程序时自动安装。',
        buttons: english() ? ['Restart and install', 'Later'] : ['立即重启安装', '稍后安装'],
        defaultId: 0,
        cancelId: 1,
        noLink: true
      });
      if (result.response === 0) {
        autoUpdater.quitAndInstall(false, true);
      } else {
        autoUpdater.autoInstallOnAppQuit = true;
      }
    } catch (error) {
      console.error('[Zhixu AI updater]', error);
    } finally {
      promptOpen = false;
    }
  });

  const check = () => autoUpdater.checkForUpdates().catch((error) => {
    console.error('[Zhixu AI updater] check failed', error);
  });
  setTimeout(check, 15000);
  const timer = setInterval(check, 6 * 60 * 60 * 1000);
  if (timer && typeof timer.unref === 'function') timer.unref();
}

async function openApplication() {
  const cfg = readConfig();
  const url = validBaseUrl(cfg.serverUrl) ? cfg.serverUrl.replace(/\/$/, '') : DEFAULT_URL;
  await syncBrandFromServer(url);
  const locale = cfg.locale === 'en' || cfg.locale === 'zh' ? cfg.locale : (/^en(?:-|$)/i.test(app.getLocale()) ? 'en' : 'zh');
  if (!consentIsCurrent(cfg)) createConsentWindow(locale);
  else createMainWindow(url, locale, cfg.theme);
}
app.whenReady().then(async () => {
  try {
    await openApplication();
  } catch (error) {
    console.error('[Zhixu AI startup failure]', error);
    dialog.showErrorBox(readConfig().locale === 'en' ? 'Zhixu AI failed to start' : '知序 AI 启动失败', readConfig().locale === 'en' ? 'The desktop app could not start. Reinstall the latest version. If the problem continues, contact your administrator and provide the startup log.' : '客户端无法正常启动。请重新安装最新版；如果问题持续，请联系管理员并提供启动日志。');
    app.quit();
    return;
  }
  configureAutoUpdates();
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
app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit();
});
