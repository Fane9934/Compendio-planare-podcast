// Sempre dalla rete; la copia salvata serve solo se sei senza connessione. L'audio non viene toccato.
const CACHE = "compendio-1";
self.addEventListener("fetch", e => {
  const url = new URL(e.request.url);
  if(e.request.method !== "GET" || url.origin !== location.origin || url.pathname.includes("/audio/")) return;
  e.respondWith(fetch(e.request).then(r => {
    if(r.ok){ const copia = r.clone(); e.waitUntil(caches.open(CACHE).then(c => c.put(e.request, copia))); }
    return r;
  }).catch(() => caches.match(e.request).then(r => r || Response.error())));
});
