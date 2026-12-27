const CACHE = "rembly-shell-v1";
const SHELL = ["/en", "/fr", "/offline", "/icon.svg", "/manifest.webmanifest"];
const PUBLIC_NAVIGATION = new Set(["/", "/en", "/fr", "/offline", "/en/sign-in", "/fr/sign-in"]);

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((key) => key !== CACHE).map((key) => caches.delete(key)))),
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET" || new URL(event.request.url).origin !== self.location.origin) {
    return;
  }

  if (event.request.mode === "navigate") {
    const path = new URL(event.request.url).pathname;
    if (!PUBLIC_NAVIGATION.has(path)) {
      return;
    }
    event.respondWith(
      fetch(event.request)
        .then((response) => {
          const copy = response.clone();
          void caches.open(CACHE).then((cache) => cache.put(event.request, copy));
          return response;
        })
        .catch(async () => (await caches.match(event.request)) || (await caches.match("/offline"))),
    );
  }
});
