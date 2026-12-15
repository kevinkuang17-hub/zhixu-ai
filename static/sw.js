// 知序 AI · 移动 App Service Worker（Network-First 策略：确保网页端更新立即同步到 Android & iOS）
const CACHE_NAME = 'zhixu-mobile-shell-v2';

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
  // Network-First：始终优先拉取服务器最新网页与静态资源，断网时回退缓存
  if (event.request.mode === 'navigate' || url.pathname.startsWith('/static/')) {
    event.respondWith(
      fetch(event.request)
        .then((resp) => {
          if (resp && resp.status === 200 && url.pathname.startsWith('/static/')) {
            const copy = resp.clone();
            caches.open(CACHE_NAME).then((c) => c.put(event.request, copy)).catch(() => {});
          }
          return resp;
        })
        .catch(() => caches.match(event.request))
    );
  }
});
