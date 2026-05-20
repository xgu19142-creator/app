// Finance Analyzer Service Worker
// 策略：
//   API 请求 → network-first（数据要最新）
//   静态资源 → cache-first（加速加载，支持离线访问已缓存页面）

const CACHE_NAME = "finance-v1";

// 预缓存：安装时强制拉取这些资源
const PRECACHE_URLS = ["/"];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(PRECACHE_URLS)),
  );
  // 立即激活，不等待旧 SW 过期
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  // 删除旧版本缓存
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k))),
      ),
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;

  const url = new URL(request.url);

  // API 请求：network-first，离线时返回缓存（如有）
  if (url.pathname.startsWith("/api/")) {
    event.respondWith(
      fetch(request)
        .then((res) => {
          // 只缓存成功的 GET 响应
          if (res.ok) {
            const clone = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, clone));
          }
          return res;
        })
        .catch(() => caches.match(request)),
    );
    return;
  }

  // 静态资源：cache-first，未命中时从网络拉取并缓存
  event.respondWith(
    caches.match(request).then(
      (cached) =>
        cached ??
        fetch(request).then((res) => {
          if (res.ok) {
            const clone = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, clone));
          }
          return res;
        }),
    ),
  );
});
