/* MYXMEN Minimal Service Worker — caches static shell assets only; never caches live API mutations. */
const CACHE_NAME = "myxmen-shell-v1";
const SHELL_ASSETS = [
  "/",
  "/index.html",
  "/manifest.webmanifest",
  "/styles/app.css",
  "/assets/icon.svg",
  "/js/app.js",
  "/js/api.js",
  "/js/state.js",
  "/js/utils.js",
  "/js/components/modal.js",
  "/js/components/toast.js",
  "/js/views/command.js",
  "/js/views/projects.js",
  "/js/views/project_detail.js",
  "/js/views/approvals.js",
  "/js/views/meetings.js",
  "/js/views/organization.js",
  "/js/views/system.js"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(SHELL_ASSETS)).catch(() => {})
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (url.pathname.startsWith("/api/") || event.request.method !== "GET") {
    return;
  }
  event.respondWith(
    fetch(event.request)
      .then((response) => {
        const clone = response.clone();
        caches.open(CACHE_NAME).then((cache) => cache.put(event.request, clone)).catch(() => {});
        return response;
      })
      .catch(() => caches.match(event.request))
  );
});
