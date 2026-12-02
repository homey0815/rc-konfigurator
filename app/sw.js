// Service Worker: legt beim Installieren alle Dateien der App im Speicher ab -> danach offline.
// dateien.json und VERSION erzeugt app/baue.py; eine neue Version ersetzt den alten Speicher.
const VERSION = "__VERSION__";
const SPEICHER = `rckonfig-${VERSION}`;

self.addEventListener("install", (ev) => {
  ev.waitUntil((async () => {
    const liste = await (await fetch("dateien.json", { cache: "no-store" })).json();
    const c = await caches.open(SPEICHER);
    // in kleinen Gruppen laden, damit das Handy nicht 60 Anfragen gleichzeitig stellt
    for (let i = 0; i < liste.length; i += 6) {
      await c.addAll(liste.slice(i, i + 6));
    }
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (ev) => {
  ev.waitUntil((async () => {
    for (const k of await caches.keys()) if (k !== SPEICHER) await caches.delete(k);
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", (ev) => {
  if (ev.request.method !== "GET") return;
  ev.respondWith((async () => {
    const treffer = await caches.match(ev.request, { ignoreSearch: true });
    if (treffer) return treffer;
    return fetch(ev.request);
  })());
});
