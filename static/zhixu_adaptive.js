/* =====================================================================
 * 知序 AI 全终端自适应检测 + 3 客户端统一自动匹配升级引擎
 * 覆盖：iPhone / 安卓手机 / iPad 与安卓平板 / 折叠屏 / 横竖屏 / PC
 * 客户端：Desktop (Windows/macOS/Linux) · Android · iOS / Web PWA
 * ===================================================================== */
(function () {
  'use strict';

  function detectDeviceProfile() {
    var ua = navigator.userAgent || '';
    var w = window.innerWidth || document.documentElement.clientWidth || 1280;
    var h = window.innerHeight || document.documentElement.clientHeight || 800;
    var touch = ('ontouchstart' in window) || (navigator.maxTouchPoints > 0);
    var isElectron = !!(window.zhixuDesktop || /Electron/i.test(ua));
    var isIOS = /iPhone|iPod/i.test(ua);
    var isIPad = /iPad/i.test(ua) || (/Macintosh/i.test(ua) && navigator.maxTouchPoints > 1);
    var isAndroid = /Android/i.test(ua);
    var isFoldable = false;
    var aspect = Math.max(w, h) / Math.max(1, Math.min(w, h));
    // 折叠屏展开态通常宽在 580~900px 且接近正方形 (aspect <= 1.38) 且支持触控
    if (touch && !isElectron && w >= 580 && w <= 900 && aspect <= 1.38) {
      isFoldable = true;
    }

    var device = 'pc';
    if (isElectron) device = 'pc';
    else if (isFoldable) device = 'foldable';
    else if (isIPad || (isAndroid && !/Mobile/i.test(ua)) || (touch && Math.min(w, h) >= 700 && w <= 1280)) device = 'ipad';
    else if (isIOS) device = 'iphone';
    else if (isAndroid || (touch && w <= 640)) device = 'android';

    var orient = w >= h ? 'landscape' : 'portrait';
    var compactH = (h <= 500) ? '1' : '0';

    var clientPlatform = 'web';
    if (isElectron) {
      if (/Mac/i.test(ua)) clientPlatform = 'macos';
      else if (/Linux/i.test(ua)) clientPlatform = 'linux';
      else clientPlatform = 'windows';
    } else if (isIOS || isIPad) {
      clientPlatform = 'ios';
    } else if (isAndroid) {
      clientPlatform = 'android';
    } else if (/Windows/i.test(ua)) {
      clientPlatform = 'windows';
    } else if (/Mac/i.test(ua)) {
      clientPlatform = 'macos';
    } else if (/Linux/i.test(ua)) {
      clientPlatform = 'linux';
    }

    var html = document.documentElement;
    html.setAttribute('data-device', device);
    html.setAttribute('data-orient', orient);
    html.setAttribute('data-touch', touch ? '1' : '0');
    html.setAttribute('data-compact-h', compactH);
    html.setAttribute('data-client-platform', clientPlatform);

    window.__zxDeviceProfile = {
      device: device,
      orient: orient,
      touch: touch,
      isElectron: isElectron,
      isFoldable: isFoldable,
      clientPlatform: clientPlatform,
      width: w,
      height: h
    };
    return window.__zxDeviceProfile;
  }

  detectDeviceProfile();
  var _resizeTimer = null;
  function onViewportChange() {
    clearTimeout(_resizeTimer);
    _resizeTimer = setTimeout(detectDeviceProfile, 80);
  }
  window.addEventListener('resize', onViewportChange, { passive: true });
  window.addEventListener('orientationchange', onViewportChange, { passive: true });
  if (window.visualViewport) {
    window.visualViewport.addEventListener('resize', onViewportChange, { passive: true });
  }

  // ===== 3 客户端统一自动匹配同步升级（Web / iOS / Android 自动走统一 manifest；Electron 走原生 6 线程升级） =====
  function showUnifiedUpdateBar(manifest, prof) {
    if (document.getElementById('zxUnifiedUpdateBar')) return;
    var ver = manifest.version || '';
    var target = manifest.target || {};
    var plat = prof.clientPlatform;
    var notes = Array.isArray(manifest.changelog) ? manifest.changelog.slice(0, 2) : [];
    var actionLabel = '🔄 立即同步更新';
    var actionUrl = '';
    if (plat === 'android' && target.apk_url) {
      actionLabel = '📱 升级安卓新版 V' + ver;
      actionUrl = target.apk_url;
    } else if (plat === 'ios' && target.install_url && !window.matchMedia('(display-mode: standalone)').matches && !navigator.standalone) {
      actionLabel = '🍎 同步苹果新版 V' + ver;
    }

    var box = document.createElement('div');
    box.id = 'zxUnifiedUpdateBar';
    box.innerHTML =
      '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:6px">' +
        '<strong style="font-size:13.5px;color:#fde68a">✨ 发现全端新版本 V' + ver + '</strong>' +
        '<span style="font-size:11px;padding:2px 8px;border-radius:999px;background:rgba(255,255,255,.12);color:#cbd5e1">' + plat.toUpperCase() + '</span>' +
      '</div>' +
      '<div style="font-size:12px;color:#cbd5e1;line-height:1.5;margin-bottom:10px">' +
        (notes.length ? notes.map(function (n) { return '• ' + String(n).slice(0, 48); }).join('<br>') : '已自动匹配当前终端最新版本，点击立即刷新生效。') +
      '</div>' +
      '<div style="height:5px;border-radius:999px;background:rgba(255,255,255,.14);overflow:hidden;margin-bottom:10px"><div id="zxUniUpdProg" style="width:18%;height:100%;background:linear-gradient(90deg,#38bdf8,#f59e0b);transition:width .35s"></div></div>' +
      '<div style="display:flex;gap:8px;justify-content:flex-end">' +
        '<button type="button" id="zxUniUpdLater" style="border:1px solid rgba(255,255,255,.22);background:transparent;color:#cbd5e1;border-radius:999px;padding:5px 12px;font-size:12px;cursor:pointer">稍后</button>' +
        '<button type="button" id="zxUniUpdNow" style="border:0;background:linear-gradient(135deg,#2563eb,#0ea5e9);color:#fff;border-radius:999px;padding:5px 14px;font-size:12px;font-weight:800;cursor:pointer">' + actionLabel + '</button>' +
      '</div>';
    document.body.appendChild(box);

    document.getElementById('zxUniUpdLater').onclick = function () {
      try { sessionStorage.setItem('zx_upd_dismiss_' + manifest.release_key, '1'); } catch (_) {}
      box.remove();
    };
    document.getElementById('zxUniUpdNow').onclick = async function () {
      var bar = document.getElementById('zxUniUpdProg');
      if (bar) bar.style.width = '72%';
      try {
        localStorage.setItem('zx_client_release_key', manifest.release_key || ver);
        if ('caches' in window) {
          var keys = await caches.keys();
          await Promise.all(keys.map(function (k) { return caches.delete(k); }));
        }
        if (navigator.serviceWorker && navigator.serviceWorker.getRegistrations) {
          var regs = await navigator.serviceWorker.getRegistrations();
          await Promise.all(regs.map(function (r) { return r.update(); }));
        }
      } catch (_) {}
      if (bar) bar.style.width = '100%';
      setTimeout(function () {
        if (actionUrl) location.href = actionUrl;
        else location.reload();
      }, 360);
    };
  }

  async function checkUnifiedClientUpdate() {
    var prof = window.__zxDeviceProfile || detectDeviceProfile();
    if (prof.isElectron) return; // Electron 桌面端由 main.js 原生 6 线程多镜像引擎接管
    try {
      var r = await fetch('/api/client/release-manifest?platform=' + encodeURIComponent(prof.clientPlatform) + '&_t=' + Date.now(), { cache: 'no-store' });
      if (!r.ok) return;
      var d = await r.json();
      if (!d || !d.ok || !d.release_key) return;
      var lastKey = localStorage.getItem('zx_client_release_key') || '';
      if (!lastKey) {
        localStorage.setItem('zx_client_release_key', d.release_key);
        return;
      }
      if (lastKey !== d.release_key && sessionStorage.getItem('zx_upd_dismiss_' + d.release_key) !== '1') {
        showUnifiedUpdateBar(d, prof);
      }
    } catch (_) {}
  }

  window.zxCheckUnifiedClientUpdate = checkUnifiedClientUpdate;

  // ===== 大厂原生 App 底部毛玻璃导航栏 + 6 大创意工坊快捷抽屉 + 20分钟卡皮巴拉护眼提醒 =====
  function mountMobileSuperAppNav() {
    if (document.getElementById('zxMobileTabBar')) return;
    if (/\/login|\/register|\/lockquiz\/manual/i.test(location.pathname)) return;
    var p = location.pathname || '';
    var bar = document.createElement('nav');
    bar.id = 'zxMobileTabBar';
    bar.setAttribute('aria-label', '主导航');
    bar.innerHTML =
      '<a href="/portal" class="' + (p === '/' || p.indexOf('/portal') === 0 ? 'active' : '') + '"><span class="zx-tb-ico">🏠</span><span>首页</span></a>' +
      '<a href="/zhixu/quiet-book" class="' + (p.indexOf('/quiet-book') >= 0 ? 'active' : '') + '"><span class="zx-tb-ico">📚</span><span>安静书</span></a>' +
      '<a href="/lockquiz" class="' + (p.indexOf('/lockquiz') === 0 ? 'active' : '') + '"><span class="zx-tb-ico">🎯</span><span>智学</span></a>' +
      '<a href="/zhixu/class-pets" class="' + (p.indexOf('/class-pets') >= 0 ? 'active' : '') + '"><span class="zx-tb-ico">🐾</span><span>萌宠</span></a>' +
      '<button type="button" id="zxOpenCreativeDrawerBtn"><span class="zx-tb-ico">✨</span><span>创意乐园</span></button>';
    document.body.appendChild(bar);

    var mask = document.createElement('div');
    mask.id = 'zxCreativeDrawerMask';
    mask.innerHTML =
      '<div id="zxCreativeDrawer">' +
        '<div style="display:flex;justify-content:space-between;align-items:center">' +
          '<strong style="font-size:15.5px;color:#1e293b">✨ 知序 AI · 6 大创意互动乐园</strong>' +
          '<button type="button" id="zxCloseCreativeDrawerBtn" style="border:0;background:#f1f5f9;border-radius:999px;padding:4px 12px;font-size:12px;font-weight:800;color:#475569;cursor:pointer">关闭</button>' +
        '</div>' +
        '<div class="zx-cd-grid">' +
          '<a class="zx-cd-item" href="/zhixu/beatbox"><span style="font-size:28px">🎵</span><span>节奏盒子</span></a>' +
          '<a class="zx-cd-item" href="/zhixu/perler-beads"><span style="font-size:28px">🧩</span><span>3D 拼豆</span></a>' +
          '<a class="zx-cd-item" href="/zhixu/guka-squishy"><span style="font-size:28px">🍡</span><span>咕卡捏捏</span></a>' +
          '<a class="zx-cd-item" href="/zhixu/science-lab"><span style="font-size:28px">🧪</span><span>科学实验</span></a>' +
          '<a class="zx-cd-item" href="/zhixu/story-book"><span style="font-size:28px">📖</span><span>魔法绘本</span></a>' +
          '<a class="zx-cd-item" href="/zhixu/dream-town"><span style="font-size:28px">🏪</span><span>梦想小镇</span></a>' +
        '</div>' +
      '</div>';
    document.body.appendChild(mask);
    mask.addEventListener('click', function (e) { if (e.target === mask) mask.classList.remove('show'); });
    document.getElementById('zxCloseCreativeDrawerBtn').onclick = function () { mask.classList.remove('show'); };
    document.getElementById('zxOpenCreativeDrawerBtn').onclick = function () { mask.classList.add('show'); };
  }

  function startCreativeEyeCareGuard() {
    if (!/\/zhixu\/(quiet-book|beatbox|perler-beads|guka-squishy|science-lab|story-book|dream-town)/i.test(location.pathname)) return;
    setTimeout(function () {
      if (document.getElementById('zxEyeCareBanner')) return;
      var ov = document.createElement('div');
      ov.id = 'zxEyeCareBanner';
      ov.style.cssText = 'position:fixed;inset:0;z-index:2700;background:rgba(15,23,42,.68);backdrop-filter:blur(8px);display:flex;align-items:center;justify-content:center;padding:18px';
      ov.innerHTML =
        '<div style="max-width:420px;width:100%;background:#fffdf8;border:3px solid #86efac;border-radius:28px;padding:26px;text-align:center;box-shadow:0 24px 60px rgba(0,0,0,.35)">' +
          '<div style="font-size:62px">🦫</div>' +
          '<h3 style="font-size:20px;font-weight:900;color:#166534;margin:8px 0">20-20-20 护眼休息时间到！</h3>' +
          '<p style="font-size:14px;color:#475569;line-height:1.7">已经专注玩乐 20 分钟啦～ 跟着卡皮巴拉一起眨眨眼、看看窗外远处的绿色风景 20 秒，保护明亮小眼睛吧！</p>' +
          '<button type="button" id="zxEyeRestDoneBtn" style="margin-top:12px;border:0;border-radius:999px;padding:10px 26px;background:linear-gradient(135deg,#10b981,#059669);color:#fff;font-size:14px;font-weight:900;cursor:pointer">🌿 我已远眺休息好啦，继续玩！</button>' +
        '</div>';
      document.body.appendChild(ov);
      document.getElementById('zxEyeRestDoneBtn').onclick = function () { ov.remove(); };
    }, 20 * 60 * 1000);
  }

  function bootAll() {
    mountMobileSuperAppNav();
    startCreativeEyeCareGuard();
    setTimeout(checkUnifiedClientUpdate, 2500);
  }
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bootAll);
  } else {
    bootAll();
  }
  setInterval(checkUnifiedClientUpdate, 8 * 60 * 1000);
})();
