/* Smart Dustbin PWA Service Worker.
 *
 * Security & reliability rules:
 * - Cache static app shell assets only.
 * - NEVER cache /api/* responses (prevents showing stale device state as live).
 * - NEVER queue offline control commands.
 */

const CACHE_NAME = "smartdustbin-shell-v2";
const STATIC_ASSETS = [
  "./",
  "./index.html",
  "./css/style.css",
  "./js/api.js",
  "./js/websocket.js",
  "./js/charts.js",
  "./js/app.js",
  "./manifest.json",
  "./assets/icons/icon-192.png",
  "./assets/icons/icon-512.png"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(STATIC_ASSETS))
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((key) => key !== CACHE_NAME)
          .map((key) => caches.delete(key))
      )
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;

  const url = new URL(req.url);

  // Never cache API endpoints or WebSocket upgrades
  if (url.pathname.startsWith("/api/") || url.pathname.startsWith("/ws/")) {
    return;
  }

  // Same-origin static assets: network-first fallback to cache for fresh updates
  if (url.origin === self.location.origin) {
    event.respondWith(
      fetch(req)
        .then((res) => {
          if (res && res.status === 200 && res.type === "basic") {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(req, copy));
          }
          return res;
        })
        .catch(() =>
          caches.match(req).then((cached) => {
            if (cached) return cached;
            if (req.mode === "navigate") return caches.match("./index.html");
            return new Response("Offline", { status: 503, statusText: "Offline" });
          })
        )
    );
  }
});
