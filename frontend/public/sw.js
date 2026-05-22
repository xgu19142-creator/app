// Finance Analyzer Service Worker
// 策略：
//   POST/DELETE/PUT → network-only（写操作不缓存）
//   GET /api/records、/api/summary → stale-while-revalidate（离线可读最近一次数据）
//   其他 GET API → network-only
//   静态资源 → cache-first

const CACHE_NAME = "finance-v2";
const API_DATA_CACHE = "finance-api-data-v1";
const API_DATA_TTL_MS = 5 * 60 * 1000; // 5 分钟内缓存有效

const PRECACHE_URLS = ["/"];

// 需要离线缓存的 API 路径前缀（只读数据）
const OFFLINE_API_PATTERNS = [
  /^\/api\/records\b/,
  /^\/api\/summary\b/,
  /^\/api\/months\b/,
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(PRECACHE_URLS)),
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((k) => k !== CACHE_NAME && k !== API_DATA_CACHE)
            .map((k) => caches.delete(k)),
        ),
      ),
  );
  self.clients.claim();
});

function isOfflineCacheable(url) {
  return OFFLINE_API_PATTERNS.some((re) => re.test(url.pathname));
}

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;

  const url = new URL(request.url);

  if (url.pathname.startsWith("/api/")) {
    if (!isOfflineCacheable(url)) return; // network-only

    // stale-while-revalidate for read-only API
    event.respondWith(
      caches.open(API_DATA_CACHE).then(async (cache) => {
        const cached = await cache.match(request);
        const now = Date.now();

        if (cached) {
          const dateHeader = cached.headers.get("sw-cached-at");
          const age = dateHeader ? now - parseInt(dateHeader, 10) : Infinity;
          if (age < API_DATA_TTL_MS) {
            // 新鲜：后台刷新，立即返回缓存
            event.waitUntil(fetchAndCache(request, cache));
            return cached;
          }
        }

        // 过期或无缓存：优先网络，失败时返回旧缓存
        try {
          return await fetchAndCache(request, cache);
        } catch {
          if (cached) return cached;
          throw new Error("offline");
        }
      }),
    );
    return;
  }

  // 静态资源：cache-first
  event.respondWith(
    caches.match(request).then(
      (cached) =>
        cached ??
        fetch(request).then((res) => {
          if (res.ok) {
            const clone = res.clone();
            caches.open(CACHE_NAME).then((c) => c.put(request, clone));
          }
          return res;
        }),
    ),
  );
});

async function fetchAndCache(request, cache) {
  const res = await fetch(request);
  if (res.ok) {
    // 注入时间戳，方便计算 age
    const headers = new Headers(res.headers);
    headers.set("sw-cached-at", String(Date.now()));
    const body = await res.arrayBuffer();
    const stamped = new Response(body, { status: res.status, headers });
    cache.put(request, stamped.clone());
    return stamped;
  }
  return res;
}
