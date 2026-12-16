/* ============================================================================
 * 知序 AI 浏览器扩展 · 国家中小学智慧教育平台一键同步助手 (smartedu_helper.js)
 * - 仅在家长本人合法登录 *.smartedu.cn 时显示右下角悬浮胶囊
 * - 一键同步最新登录凭证（含自动续期令牌）到知序 AI 私有书库，无需手动拖书签
 * - 一键把当前课本或同步课堂视频页收入知序书库，彻底告别复制粘贴网址
 * ============================================================================ */
(function () {
  if (window.__zxSmartEduHelperInit) return;
  window.__zxSmartEduHelperInit = true;

  var DEFAULT_PORTAL = 'https://portal.aikstar.com';

  function readSmartEduAuth() {
    try {
      for (var i = 0; i < localStorage.length; i++) {
        var k = localStorage.key(i) || '';
        if (k.indexOf('ND_UC_AUTH') >= 0) {
          var raw = localStorage.getItem(k);
          if (!raw) continue;
          var parsed = JSON.parse(raw);
          if (parsed && parsed.value) {
            var inner = typeof parsed.value === 'string' ? JSON.parse(parsed.value) : parsed.value;
            if (inner && inner.access_token) return inner;
          }
          if (parsed && parsed.access_token) return parsed;
        }
      }
    } catch (_) {}
    return null;
  }

  function getPortalBase(cb) {
    try {
      if (chrome && chrome.storage && chrome.storage.local) {
        chrome.storage.local.get(['zhixuPortalUrl'], function (res) {
          var u = (res && res.zhixuPortalUrl) ? String(res.zhixuPortalUrl).replace(/\/$/, '') : DEFAULT_PORTAL;
          cb(u);
        });
        return;
      }
    } catch (_) {}
    cb(DEFAULT_PORTAL);
  }

  function mountWidget() {
    if (document.getElementById('zxSeExtWidget')) return;
    var box = document.createElement('div');
    box.id = 'zxSeExtWidget';
    box.style.cssText = 'position:fixed;right:18px;bottom:22px;z-index:2147483000;display:flex;flex-direction:column;gap:7px;padding:12px 14px;border-radius:18px;background:rgba(15,23,42,.92);backdrop-filter:blur(12px);color:#fff;font-family:"Microsoft YaHei","PingFang SC",sans-serif;box-shadow:0 16px 40px rgba(15,23,42,.36);border:1px solid rgba(56,189,248,.35);min-width:210px';
    box.innerHTML =
      '<div style="display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:13px;font-weight:900">'
      + '<span>📚 知序 AI · 智慧教育助手</span>'
      + '<button type="button" id="zxSeHideBtn" style="border:0;background:transparent;color:#94a3b8;cursor:pointer;font-size:13px" title="暂时收起">✕</button></div>'
      + '<div id="zxSeStatus" style="font-size:11.5px;color:#bae6fd;line-height:1.45">检测登录状态中…</div>'
      + '<button type="button" id="zxSeSyncCred" style="border:0;border-radius:999px;padding:7px 12px;background:linear-gradient(135deg,#10b981,#06b6d4);color:#fff;font-size:12.5px;font-weight:800;cursor:pointer">🔑 一键同步凭证（免书签）</button>'
      + '<button type="button" id="zxSeImportCur" style="border:0;border-radius:999px;padding:7px 12px;background:linear-gradient(135deg,#3b82f6,#6366f1);color:#fff;font-size:12.5px;font-weight:800;cursor:pointer">📥 一键收入当前课本/视频</button>';
    document.body.appendChild(box);

    var stEl = document.getElementById('zxSeStatus');
    var auth = readSmartEduAuth();
    stEl.textContent = auth
      ? '✅ 已检测到平台登录凭证，可一键同步到知序书库'
      : '请先在本页面登录智慧教育平台，再点一键同步';

    document.getElementById('zxSeHideBtn').onclick = function () { box.style.display = 'none'; };

    document.getElementById('zxSeSyncCred').onclick = function () {
      var curAuth = readSmartEduAuth();
      if (!curAuth) {
        stEl.textContent = '⚠️ 未检测到登录凭证，请先完成国家平台登录后再试';
        return;
      }
      getPortalBase(function (base) {
        var target = base + '/lockquiz/smartedu/cred#' + encodeURIComponent(JSON.stringify(curAuth));
        window.open(target, '_blank', 'noopener');
        stEl.textContent = '✅ 已打开知序 AI 自动保存最新凭证！';
      });
    };

    document.getElementById('zxSeImportCur').onclick = function () {
      var curUrl = location.href;
      getPortalBase(function (base) {
        var target = base + '/lockquiz/books?se_quick_url=' + encodeURIComponent(curUrl) + '#seQuickImport';
        window.open(target, '_blank', 'noopener');
        stEl.textContent = '🚀 已将当前课本/课程直传至知序教材目录！';
      });
    };
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mountWidget);
  else mountWidget();
})();
