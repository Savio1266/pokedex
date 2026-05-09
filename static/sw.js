const CACHE_NAME = 'minha-pokedex-tcg-v2-premium';
const STATIC_ASSETS = [
  '/',
  '/colecoes',
  '/minhas-cartas',
  '/wishlist',
  '/album',
  '/perfil',
  '/scanner',
  '/offline.html',
  '/manifest.webmanifest',
  '/static/offline_app.js',
  '/static/offline_login.js',
  '/static/pro_mobile.css',
  '/static/pro_mobile.js',
  '/static/pokemon_experience.css',
  '/static/pokemon_experience.js',
  '/static/icon-192.png',
  '/static/icon-512.png'
];

self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(CACHE_NAME).then(cache => cache.addAll(STATIC_ASSETS.map(url => new Request(url, {cache: 'reload'}))).catch(() => null))
  );
  self.skipWaiting();
});

self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE_NAME).map(k => caches.delete(k))))
  );
  self.clients.claim();
});

function isPokemonApi(url) {
  return url.hostname === 'api.pokemontcg.io' || url.hostname === 'api.tcgdex.net';
}

self.addEventListener('fetch', event => {
  const req = event.request;
  const url = new URL(req.url);

  if (req.method !== 'GET') return;

  if (req.mode === 'navigate') {
    event.respondWith(
      fetch(req).then(resp => {
        const clone = resp.clone();
        caches.open(CACHE_NAME).then(cache => cache.put(req, clone));
        return resp;
      }).catch(async () => {
        const cachedExact = await caches.match(req);
        if (cachedExact) return cachedExact;
        const cachedPath = await caches.match(url.pathname);
        if (cachedPath) return cachedPath;
        return caches.match('/offline.html');
      })
    );
    return;
  }

  if (url.origin === location.origin || isPokemonApi(url)) {
    event.respondWith(
      caches.open(CACHE_NAME).then(async cache => {
        try {
          const fresh = await fetch(req);
          cache.put(req, fresh.clone());
          return fresh;
        } catch (e) {
          const cached = await cache.match(req);
          if (cached) return cached;
          throw e;
        }
      })
    );
  }
});
