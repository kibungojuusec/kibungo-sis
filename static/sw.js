const CACHE_NAME = 'school-sis-v2';
const STATIC_ASSETS = ['/static/manifest.json', '/static/pwa_init.js', '/static/english_polisher.js', '/static/pwa-icon-192.png'];
self.addEventListener('install', e => { e.waitUntil(caches.open(CACHE_NAME).then(c => c.addAll(STATIC_ASSETS)).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE_NAME).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  const url = new URL(e.request.url);
  if (url.pathname.startsWith('/static/')) {
    e.respondWith(caches.match(e.request).then(cached => cached || fetch(e.request).then(res => { if (res && res.status === 200) { const cp = res.clone(); caches.open(CACHE_NAME).then(c => c.put(e.request, cp)); } return res; })));
    return;
  }
  e.respondWith(fetch(e.request).then(res => { if (res && res.status === 200 && res.type === 'basic') { const cp = res.clone(); caches.open(CACHE_NAME).then(c => c.put(e.request, cp)); } return res; }).catch(() => caches.match(e.request)));
});
