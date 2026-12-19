// 知序 AI · 移动 App 极速高可靠 Service Worker (v6)
// 核心原则：
// 1. 绝不向 event.respondWith 返回 undefined（根治更新/切后台/服务器重启时已安装 App 无法打开的问题）
// 2. HTML 页面 Network-First + 缓存兜底 + 502/503/断网自动重连页，服务端重启 2 秒自动恢复
// 3. 带版本号 (?v=...) 或 /static/vendor/ 静态资源 Cache-First 秒开（0ms 网络等待），其余静态资源 Stale-While-Revalidate
const CACHE_NAME = 'zhixu-mobile-shell-v6';

function buildReconnectResponse() {
  const html = '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
    + '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
    + '<title>知序 AI · 正在连接</title>'
    + '<style>body{margin:0;min-height:100dvh;display:flex;align-items:center;justify-content:center;background:linear-gradient(155deg,#eef2ff,#ecfeff);font-family:-apple-system,PingFang SC,sans-serif;padding:24px;text-align:center;color:#0f172a}'
    + '.card{max-width:360px;width:100%;background:#fff;border-radius:26px;padding:28px 22px;box-shadow:0 18px 46px rgba(79,70,229,.14)}'
    + 'h2{margin:10px 0 8px;font-size:19px;font-weight:900}p{margin:0 0 18px;font-size:13.5px;color:#64748b;line-height:1.65}'
    + 'button{border:0;border-radius:999px;padding:10px 26px;background:linear-gradient(135deg,#4f46e5,#06b6d4);color:#fff;font-size:14px;font-weight:800}</style></head>'
    + '<body><div class="card"><div style="font-size:44px">✨</div><h2>知序 AI 正在同步最新版本</h2>'
    + '<p>系统正在完成热更新或恢复网络连接，<strong>2 秒后自动进入</strong>，无需重新安装 App。</p>'
    + '<button onclick="location.reload()">立即重试</button></div>'
    + '<script>setTimeout(function(){location.reload();},2000);</script></body></html>';
  return new Response(html, {
    status: 200,
    headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' }
  });
}

self.addEventListener('install', (event) => {
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  if (event.request.method !== 'GET') return;
  const url = new URL(event.request.url);
  if (url.origin !== self.location.origin) return;

  // HTML 导航：Network-First；502/503/504 或断网时优先回退缓存，最后返回友好自动重连页（永不白屏卡死）
  if (event.request.mode === 'navigate') {
    event.respondWith(
      fetch(event.request)
        .then((resp) => {
          if (resp && resp.status >= 502 && resp.status <= 504) {
            return caches.match(event.request).then((c) => c || buildReconnectResponse());
          }
          if (resp && resp.status === 200 && url.pathname === '/mobile-app') {
            const copy = resp.clone();
            caches.open(CACHE_NAME).then((c) => c.put(event.request, copy)).catch(() => {});
          }
          return resp;
        })
        .catch(() => caches.match(event.request).then((c) => c || buildReconnectResponse()))
    );
    return;
  }

  // 静态资源：带版本号 (?v=) 或 vendor/icons 直接 Cache-First 秒开；其余 Stale-While-Revalidate
  if (url.pathname.startsWith('/static/')) {
    const isImmutable = url.search.indexOf('v=') >= 0 || url.pathname.startsWith('/static/vendor/') || url.pathname.startsWith('/static/icons/');
    event.respondWith(
      caches.open(CACHE_NAME).then((cache) =>
        cache.match(event.request).then((cached) => {
          if (cached && isImmutable) return cached;
          const netFetch = fetch(event.request).then((resp) => {
            if (resp && resp.status === 200) {
              cache.put(event.request, resp.clone()).catch(() => {});
            }
            return resp;
          }).catch(() => cached || new Response('', { status: 503 }));
          return cached || netFetch;
        })
      )
    );
  }
});
