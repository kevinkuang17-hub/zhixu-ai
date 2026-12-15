/* ============================================================================
 * 知序 AI · 原生移动 App 运行时外壳（Android & iOS 统一）
 * 1. 自动识别独立 App / iOS 描述文件 / Capacitor / 手机端并启用原生 App 布局
 * 2. 顶部原生导航栏 + 底部 5-Tab 导航 + 创意馆 8 应用抽屉 + 个人中心抽屉
 * 3. 严格禁止转发/分享/长按复制链接，站内链接不跳出外部浏览器
 * 4. 防泄密动态水印（带 MutationObserver 防移除保护）
 * 5. 网页端更新实时同步到 Android & iOS 手机端（/api/client/release-manifest）
 * ============================================================================ */
(function () {
  if (window.__zxMobileAppInit) return;
  window.__zxMobileAppInit = true;

  var qs = new URLSearchParams(location.search || '');
  if (qs.get('app_shell') === '1') {
    try { localStorage.setItem('zx_app_shell', '1'); } catch (e) {}
  } else if (qs.get('app_shell') === '0') {
    try { localStorage.removeItem('zx_app_shell'); } catch (e) {}
  }

  function isStandaloneApp() {
    try {
      if (localStorage.getItem('zx_app_shell') === '1') return true;
    } catch (e) {}
    if (window.navigator && window.navigator.standalone === true) return true;
    if (window.matchMedia && window.matchMedia('(display-mode: standalone)').matches) return true;
    var ua = navigator.userAgent || '';
    if (/ZhixuMobileApp|Capacitor/i.test(ua)) return true;
    return false;
  }

  function isMobileViewport() {
    var ua = navigator.userAgent || '';
    return window.innerWidth <= 900 || /iPhone|iPad|iPod|Android|Mobile/i.test(ua);
  }

  var inAppMode = isStandaloneApp() || isMobileViewport();
  // 排除 ?embed=1 嵌入弹窗
  if (qs.get('embed') === '1' || qs.get('embed') === 'true') inAppMode = false;

  if (!inAppMode) return;

  document.documentElement.classList.add('zx-mobile-app');

  /* ── 1. 严格禁止转发 / 分享 / 长按菜单 / 跳出外部浏览器 ── */
  try {
    Object.defineProperty(navigator, 'share', {
      configurable: true,
      value: function () { return Promise.reject(new Error('App 内已禁用转发分享')); }
    });
    Object.defineProperty(navigator, 'canShare', {
      configurable: true,
      value: function () { return false; }
    });
  } catch (e) {
    try { navigator.share = undefined; } catch (e2) {}
  }

  document.addEventListener('contextmenu', function (ev) {
    var tag = (ev.target && ev.target.tagName || '').toLowerCase();
    if (tag === 'input' || tag === 'textarea') return;
    ev.preventDefault();
  }, { passive: false });

  document.addEventListener('dragstart', function (ev) {
    var tag = (ev.target && ev.target.tagName || '').toLowerCase();
    if (tag === 'img' || tag === 'a') ev.preventDefault();
  });

  // 站内链接一律在 App 内部打开，不跳到 Safari/Chrome
  document.addEventListener('click', function (ev) {
    var a = ev.target && ev.target.closest ? ev.target.closest('a[href]') : null;
    if (!a || a.hasAttribute('download')) return;
    var href = a.getAttribute('href') || '';
    if (!href || href.charAt(0) === '#' || /^(javascript|mailto|tel):/i.test(href)) return;
    try {
      var u = new URL(href, location.href);
      if (u.origin === location.origin && a.target === '_blank') {
        a.removeAttribute('target');
      }
    } catch (e) {}
  }, true);

  /* ── 2. 动态防泄密水印（抗删除保护） ── */
  function buildWatermarkDataUrl() {
    var userLabel = (document.body && document.body.getAttribute('data-user-label')) || '知序会员';
    var d = new Date();
    var dateStr = d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
    var dark = document.documentElement.getAttribute('data-theme') === 'dark' || document.documentElement.classList.contains('dark');
    var color = dark ? 'rgba(241,245,249,0.065)' : 'rgba(15,23,42,0.055)';
    var text1 = '知序 AI · ' + userLabel;
    var text2 = dateStr + ' · 内部专用禁止转发';
    var svg = '<svg xmlns="http://www.w3.org/2000/svg" width="260" height="170" viewBox="0 0 260 170">'
      + '<g transform="rotate(-24 130 85)" fill="' + color + '" font-family="-apple-system,PingFang SC,Microsoft YaHei,sans-serif" text-anchor="middle">'
      + '<text x="130" y="76" font-size="13" font-weight="700">' + text1.replace(/[<>&"]/g, '') + '</text>'
      + '<text x="130" y="96" font-size="10" font-weight="600">' + text2 + '</text>'
      + '</g></svg>';
    return 'url("data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg) + '")';
  }

  function ensureWatermark() {
    if (!document.body) return;
    var wm = document.getElementById('zxAppWatermark');
    if (!wm) {
      wm = document.createElement('div');
      wm.id = 'zxAppWatermark';
      wm.setAttribute('aria-hidden', 'true');
      document.body.appendChild(wm);
    }
    wm.style.backgroundImage = buildWatermarkDataUrl();
    wm.style.display = 'block';
    wm.style.visibility = 'visible';
    wm.style.opacity = '1';
  }

  /* ── 3. 构建原生 App 顶栏 + 底部 5-Tab 导航 + 抽屉 ── */
  function currentTabKey() {
    var p = location.pathname || '/';
    if (p.indexOf('/apps/duolingo') === 0) return 'duolingo';
    if (p.indexOf('/apps/') === 0) return 'creative';
    if (p === '/apps' || p === '/apps/') return 'portal';
    if (p.indexOf('/security') === 0 || p.indexOf('/users') === 0 || p.indexOf('/downloads') === 0) return 'me';
    return 'study';
  }

  function pageTitleText() {
    var h1 = document.querySelector('.topbar h1');
    var t = h1 ? (h1.textContent || '').trim() : '';
    if (!t) t = (document.title || '知序 AI').split('·')[0].trim();
    return t || '知序 AI';
  }

  function mountNativeChrome() {
    if (!document.body || document.getElementById('zxAppHeader')) return;

    var tabKey = currentTabKey();
    var isHome = (location.pathname === '/apps' || location.pathname === '/apps/' || location.pathname === '/');
    var userLabel = document.body.getAttribute('data-user-label') || '知序会员';
    var isAdmin = document.body.getAttribute('data-is-admin') === 'true';

    // 顶部原生导航栏
    var header = document.createElement('header');
    header.id = 'zxAppHeader';
    header.className = 'zx-app-header';
    header.innerHTML =
      '<div class="zx-app-header-left">'
      + (isHome
        ? '<span class="zx-app-brand-pill"><img src="/static/zhixu-logo.svg" alt="知序 AI">知序 AI</span>'
        : '<button type="button" class="zx-app-icon-btn" id="zxAppBackBtn" aria-label="返回"><i class="bi bi-chevron-left"></i></button>')
      + '</div>'
      + '<div class="zx-app-header-title" id="zxAppHeaderTitle">' + pageTitleText().replace(/</g, '&lt;') + '</div>'
      + '<div class="zx-app-header-right">'
      + '<button type="button" class="zx-app-icon-btn" id="zxAppScanBtn" title="扫一扫授权电脑"><i class="bi bi-qr-code-scan"></i></button>'
      + '<a class="zx-app-icon-btn" href="/notices" title="消息提醒"><i class="bi bi-bell"></i></a>'
      + '</div>';
    document.body.appendChild(header);

    var backBtn = document.getElementById('zxAppBackBtn');
    if (backBtn) {
      backBtn.addEventListener('click', function () {
        if (history.length > 1) history.back();
        else location.href = '/apps';
      });
    }
    var scanBtn = document.getElementById('zxAppScanBtn');
    if (scanBtn) {
      scanBtn.addEventListener('click', function () {
        if (window.zxOpenQrScannerModal) window.zxOpenQrScannerModal();
        else location.href = '/apps';
      });
    }

    // 底部 5-Tab 导航
    var tabbar = document.createElement('nav');
    tabbar.id = 'zxAppTabbar';
    tabbar.className = 'zx-app-tabbar';
    tabbar.innerHTML =
      '<a class="zx-tab-item ' + (tabKey === 'portal' ? 'active' : '') + '" href="/apps"><span class="zx-tab-ico">🏠</span><span>门户</span></a>'
      + '<a class="zx-tab-item ' + (tabKey === 'study' ? 'active' : '') + '" href="/"><span class="zx-tab-ico">🎯</span><span>智学</span></a>'
      + '<a class="zx-tab-item ' + (tabKey === 'duolingo' ? 'active' : '') + '" href="/apps/duolingo-island"><span class="zx-tab-ico">🦉</span><span>多邻国</span></a>'
      + '<button type="button" class="zx-tab-item ' + (tabKey === 'creative' ? 'active' : '') + '" id="zxTabCreative"><span class="zx-tab-ico">🎨</span><span>创意馆</span></button>'
      + '<button type="button" class="zx-tab-item ' + (tabKey === 'me' ? 'active' : '') + '" id="zxTabMe"><span class="zx-tab-ico">👤</span><span>我的</span></button>';
    document.body.appendChild(tabbar);

    // 创意馆 8 大应用底部抽屉
    var creativeSheet = document.createElement('div');
    creativeSheet.id = 'zxCreativeSheet';
    creativeSheet.className = 'zx-sheet-backdrop';
    creativeSheet.innerHTML =
      '<div class="zx-sheet-panel">'
      + '<div class="zx-sheet-grab"></div>'
      + '<div class="zx-sheet-title"><span>✨ 知序 AI · 8 大王牌应用</span><button type="button" class="zx-app-icon-btn" data-close-sheet><i class="bi bi-x-lg"></i></button></div>'
      + '<div class="zx-app-grid-8">'
      + '<a class="zx-app-tile" href="/apps/duolingo-island"><span class="zx-tile-ico" style="background:linear-gradient(135deg,#22c55e,#16a34a)">🦉</span><span>多邻国</span></a>'
      + '<a class="zx-app-tile" href="/apps/quiet-book"><span class="zx-tile-ico" style="background:linear-gradient(135deg,#ec4899,#a855f7)">📖</span><span>安静书</span></a>'
      + '<a class="zx-app-tile" href="/apps/beatbox-studio"><span class="zx-tile-ico" style="background:linear-gradient(135deg,#6366f1,#8b5cf6)">🎵</span><span>节奏盒子</span></a>'
      + '<a class="zx-app-tile" href="/apps/perler-beads"><span class="zx-tile-ico" style="background:linear-gradient(135deg,#f97316,#f59e0b)">🧩</span><span>3D拼豆</span></a>'
      + '<a class="zx-app-tile" href="/apps/guka-squishy"><span class="zx-tile-ico" style="background:linear-gradient(135deg,#f472b6,#fb7185)">🎀</span><span>咕卡捏捏</span></a>'
      + '<a class="zx-app-tile" href="/apps/science-lab"><span class="zx-tile-ico" style="background:linear-gradient(135deg,#0ea5e9,#2563eb)">🔬</span><span>科学实验</span></a>'
      + '<a class="zx-app-tile" href="/apps/story-book"><span class="zx-tile-ico" style="background:linear-gradient(135deg,#8b5cf6,#ec4899)">🎨</span><span>魔法绘本</span></a>'
      + '<a class="zx-app-tile" href="/apps/dream-town"><span class="zx-tile-ico" style="background:linear-gradient(135deg,#10b981,#06b6d4)">🏙️</span><span>梦想小镇</span></a>'
      + '</div></div>';
    document.body.appendChild(creativeSheet);

    // 「我的」原生底部抽屉（无转发分享入口）
    var meSheet = document.createElement('div');
    meSheet.id = 'zxMeSheet';
    meSheet.className = 'zx-sheet-backdrop';
    meSheet.innerHTML =
      '<div class="zx-sheet-panel">'
      + '<div class="zx-sheet-grab"></div>'
      + '<div class="zx-sheet-title"><span>👤 ' + userLabel.replace(/</g, '&lt;') + (isAdmin ? ' · 管理员' : ' · 家长') + '</span><button type="button" class="zx-app-icon-btn" data-close-sheet><i class="bi bi-x-lg"></i></button></div>'
      + '<div class="zx-me-list">'
      + '<button type="button" class="zx-me-row" id="zxMeScan"><span>📷 扫一扫（授权电脑解锁/家长管理）</span><i class="bi bi-chevron-right text-secondary"></i></button>'
      + '<a class="zx-me-row" href="/security"><span>🛡️ 账号安全与个人设置</span><i class="bi bi-chevron-right text-secondary"></i></a>'
      + '<button type="button" class="zx-me-row" id="zxMeSync"><span>🔄 立即同步网页端最新版本</span><span id="zxMeVerTag" class="badge bg-primary-subtle text-primary rounded-pill">实时同步</span></button>'
      + '<button type="button" class="zx-me-row" id="zxMeDark"><span>🌙 切换深色 / 明亮外观</span><i class="bi bi-circle-half text-secondary"></i></button>'
      + '<a class="zx-me-row" href="/logout" style="color:#dc2626!important"><span>🚪 退出当前账号</span><i class="bi bi-box-arrow-right"></i></a>'
      + '</div></div>';
    document.body.appendChild(meSheet);

    function wireSheet(sheet) {
      sheet.addEventListener('click', function (ev) {
        if (ev.target === sheet || ev.target.closest('[data-close-sheet]')) {
          sheet.classList.remove('open');
        }
      });
    }
    wireSheet(creativeSheet);
    wireSheet(meSheet);

    document.getElementById('zxTabCreative').addEventListener('click', function () {
      meSheet.classList.remove('open');
      creativeSheet.classList.add('open');
    });
    document.getElementById('zxTabMe').addEventListener('click', function () {
      creativeSheet.classList.remove('open');
      meSheet.classList.add('open');
    });
    document.getElementById('zxMeScan').addEventListener('click', function () {
      meSheet.classList.remove('open');
      if (window.zxOpenQrScannerModal) window.zxOpenQrScannerModal();
    });
    document.getElementById('zxMeDark').addEventListener('click', function () {
      var cur = document.documentElement.getAttribute('data-theme');
      if (window.zhixuSetTheme) window.zhixuSetTheme(cur === 'dark' ? 'blue' : 'dark');
      setTimeout(ensureWatermark, 120);
    });
    document.getElementById('zxMeSync').addEventListener('click', function () {
      meSheet.classList.remove('open');
      checkWebSync(true);
    });

    // 同步更新提示条
    var toast = document.createElement('div');
    toast.id = 'zxLiveSyncToast';
    document.body.appendChild(toast);

    // 启动防泄密水印 & 防篡改观察器
    ensureWatermark();
    try {
      var obs = new MutationObserver(function () {
        var w = document.getElementById('zxAppWatermark');
        if (!w || w.style.display === 'none' || w.style.opacity === '0' || w.style.visibility === 'hidden') {
          ensureWatermark();
        }
      });
      obs.observe(document.body, { childList: true, attributes: true, subtree: false });
    } catch (e) {}
  }

  /* ── 4. 网页端更新实时同步到 Android & iOS 手机端 ── */
  function showSyncToast(msg, ms) {
    var el = document.getElementById('zxLiveSyncToast');
    if (!el) return;
    el.textContent = msg;
    el.style.display = 'block';
    if (ms) {
      setTimeout(function () { el.style.display = 'none'; }, ms);
    }
  }

  function clearCachesAndReload() {
    var tasks = [];
    if ('caches' in window && caches.keys) {
      tasks.push(caches.keys().then(function (keys) {
        return Promise.all(keys.map(function (k) { return caches.delete(k); }));
      }).catch(function () {}));
    }
    if ('serviceWorker' in navigator && navigator.serviceWorker.getRegistrations) {
      tasks.push(navigator.serviceWorker.getRegistrations().then(function (regs) {
        return Promise.all(regs.map(function (r) { return r.update().catch(function () {}); }));
      }).catch(function () {}));
    }
    Promise.all(tasks).finally(function () {
      location.reload();
    });
  }

  function checkWebSync(manual) {
    fetch('/api/client/release-manifest?platform=mobile&_t=' + Date.now(), { cache: 'no-store', credentials: 'same-origin' })
      .then(function (r) { return r.json(); })
      .then(function (d) {
        if (!d || !d.ok || !d.release_key) return;
        var tag = document.getElementById('zxMeVerTag');
        if (tag && d.version) tag.textContent = 'V' + d.version;
        var prev = '';
        try { prev = localStorage.getItem('zx_mobile_release_key') || ''; } catch (e) {}
        if (!prev) {
          try { localStorage.setItem('zx_mobile_release_key', d.release_key); } catch (e) {}
          if (manual) showSyncToast('✅ 已与网页端同步（V' + d.version + '）', 2200);
          return;
        }
        if (prev !== d.release_key) {
          try { localStorage.setItem('zx_mobile_release_key', d.release_key); } catch (e) {}
          showSyncToast('✨ 检测到网页端升级至 V' + d.version + '，正在同步手机端…');
          setTimeout(clearCachesAndReload, 700);
        } else if (manual) {
          showSyncToast('✅ 当前已是最新版本 V' + d.version + '（与网页端一致）', 2200);
        }
      })
      .catch(function () {
        if (manual) showSyncToast('⚠️ 同步检查暂不可用，请稍后重试', 2200);
      });
  }

  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('/static/sw.js').catch(function () {});
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () {
      mountNativeChrome();
      setTimeout(function () { checkWebSync(false); }, 1500);
    });
  } else {
    mountNativeChrome();
    setTimeout(function () { checkWebSync(false); }, 1500);
  }

  document.addEventListener('visibilitychange', function () {
    if (!document.hidden) checkWebSync(false);
  });
})();
