const CACHE = "switch-prezzi-v47";
const ASSET_BASE = ["./", "./index.html", "./style.css", "./app.js", "./manifest.webmanifest"];
const ASSET_EXTRA = [
  "./vendor/barcode-detector-polyfill.min.js",
  "./vendor/zxing_reader.wasm",
  "./vendor/icona-192.png",
  "./vendor/icona-512.png",
];

self.addEventListener("install", (e) => {
  e.waitUntil(
    caches
      .open(CACHE)
      .then(async (cache) => {
        await cache.addAll(ASSET_BASE);
        // Asset pesanti o accessori (WASM, icone) in best-effort: una rete instabile
        // non impedisce l'installazione del service worker ne' la cache offline di base.
        await Promise.allSettled(ASSET_EXTRA.map((url) => cache.add(url)));
      })
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches
      .keys()
      .then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET") return;
  const url = new URL(e.request.url);
  // Origini esterne (es. copertine Nintendo) lasciate alla rete senza inquinare la cache locale.
  if (url.origin !== self.location.origin) return;

  const eNavigazione =
    e.request.mode === "navigate" ||
    url.pathname.endsWith("/") ||
    url.pathname.endsWith("/index.html");

  if (eNavigazione) {
    // Network-first per HTML: online serve sempre l'ultimo deploy su GitHub Pages,
    // offline ripiega sulla copia salvata in cache.
    e.respondWith(
      fetch(e.request)
        .then((risposta) => {
          if (risposta && risposta.ok) {
            const copia = risposta.clone();
            caches.open(CACHE).then((c) => c.put(e.request, copia)).catch(() => {});
          }
          return risposta;
        })
        .catch(() =>
          caches
            .match(e.request, { ignoreSearch: true })
            .then((r) => r || caches.match("./index.html") || caches.match("./")),
        ),
    );
    return;
  }

  // Cache-first per asset statici (invalidati automaticamente dall'hash CACHE a ogni build).
  e.respondWith(
    caches.match(e.request, { ignoreSearch: true }).then((trovato) => {
      if (trovato) return trovato;
      return fetch(e.request).then((risposta) => {
        if (risposta && risposta.ok) {
          const copia = risposta.clone();
          caches.open(CACHE).then((c) => c.put(e.request, copia)).catch(() => {});
        }
        return risposta;
      });
    }),
  );
});
