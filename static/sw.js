// 知序 AI · 移动 App Service Worker
// - HTML 页面：Network-First（确保网页端更新立即同步到 Android & iOS）
// - 静态资源（JS/CSS/SVG/PNG/音频/字体）：Stale-While-Revalidate（弱网秒开 + 后台静默更新）
const CACHE_NAME = 'zhixu-mobile-shell-v4';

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

  // HTML 导航始终 Network-First，保证网页端功能更新实时同步
  if (event.request.mode === 'navigate') {
    event.respondWith(
      fetch(event.request).catch(() => caches.match(event.request))
    );
    return;
  }

  // 静态资源 Stale-While-Revalidate：秒开缓存，同时后台拉取最新版
  if (url.pathname.startsWith('/static/')) {
    event.respondWith(
      caches.open(CACHE_NAME).then((cache) =>
        cache.match(event.request).then((cached) => {
          const netFetch = fetch(event.request).then((resp) => {
            if (resp && resp.status === 200) {
              cache.put(event.request, resp.clone()).catch(() => {});
            }
            return resp;
          }).catch(() => cached);
          return cached || netFetch;
        })
      )
    );
  }
});
