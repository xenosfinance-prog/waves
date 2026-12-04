// XenosFinance Service Worker v1.0
// Caches shell pages for offline access, sempre fetch live per prezzi e news

// 2026-10-07: v3 — nuovo logo XE. Le icone sono cache-first: senza cambiare
// nome alla cache, chi aveva già il sito/PWA continuava a vedere il vecchio logo XF.
// 2026-10-14: v4 — svuota le cache vecchie (migliaia di copie di trades.json
// "?t=..." accumulate dal portfolio, una ogni minuto per ogni visitatore).
const CACHE_NAME = 'xenos-v8';  // 2026-12-04: /live-setups eliminata → /technical-summary
// prima:  // 2026-10-28: v7 — /trading-signals → /live-setups
const SHELL_URLS = [
  '/',
  '/dashboard',
  '/technical-summary',
  '/elliottwave',
  '/calendar',
  '/XenosBlog',
  '/xenoswaves_charts',
  '/favicon.ico',
  '/favicon-192.png',
  '/favicon-32.png',
];

// Install — pre-cache shell
self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(CACHE_NAME).then(cache => {
      return cache.addAll(SHELL_URLS).catch(err => {
        console.warn('SW: some shell URLs failed to cache', err);
      });
    })
  );
  self.skipWaiting();
});

// Activate — clean old caches
self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys().then(keys =>
      Promise.all(keys.filter(k => k !== CACHE_NAME).map(k => caches.delete(k)))
    )
  );
  self.clients.claim();
});

// Fetch strategy:
// - API calls (Worker, Yahoo, Finnhub) → always network, never cache
// - HTML pages → network first, fallback to cache
// - Static assets (fonts, icons) → cache first
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);

  // FIX 2026-10-14: grafici del portfolio vuoti finché non si ricaricava.
  // Il SW intercettava anche le richieste ad ALTRI domini (Chart.js da
  // cdnjs, trades.json da GitHub) e le rifaceva con fetch() dal proprio
  // contesto: lì vale la CSP di sw.js (header _headers), il cui connect-src
  // non include cdnjs → Chart.js bloccato → nessun grafico. Ora il SW gestisce
  // solo le risorse del sito stesso; tutto il resto va diretto in rete dal
  // browser, con la CSP della pagina (che permette cdnjs/jsdelivr/unpkg).
  if (url.origin !== self.location.origin) return;

  // Never cache API/Worker calls
  if (
    url.hostname.includes('workers.dev') ||
    url.hostname.includes('tradingview') ||
    url.hostname.includes('telegram') ||
    url.hostname.includes('finnhub') ||
    url.hostname.includes('yahoo') ||
    url.hostname.includes('frankfurter') ||
    url.hostname.includes('coingecko') ||
    url.hostname.includes('googleapis') ||
    url.hostname.includes('gstatic.com') ||
    event.request.method !== 'GET'
  ) {
    return; // let browser handle normally
  }

  // HTML pages — network first, fallback to cache
  if (event.request.headers.get('accept')?.includes('text/html')) {
    event.respondWith(
      fetch(event.request)
        .then(response => {
          const clone = response.clone();
          caches.open(CACHE_NAME).then(cache => cache.put(event.request, clone));
          return response;
        })
        .catch(() => caches.match(event.request))
    );
    return;
  }

  // 2026-11-04: dati generati dal bot (/data/*.json, es. energy_calendar.json) —
  // network first: con cache-first la dashboard mostrerebbe un calendario vecchio
  if (url.pathname.startsWith('/data/')) {
    event.respondWith(
      fetch(event.request)
        .then(response => {
          if (response.ok) {
            const clone = response.clone();
            caches.open(CACHE_NAME).then(cache => cache.put(url.pathname, clone));
          }
          return response;
        })
        .catch(() => caches.match(url.pathname))
    );
    return;
  }

  // JS files — network first, fallback to cache
  // (prevents stale cached scripts from hiding newly deployed fixes/translations)
  if (url.pathname.endsWith('.js')) {
    event.respondWith(
      fetch(event.request)
        .then(response => {
          if (response.ok) {
            const clone = response.clone();
            caches.open(CACHE_NAME).then(cache => cache.put(event.request, clone));
          }
          return response;
        })
        .catch(() => caches.match(event.request))
    );
    return;
  }

  // Static assets — cache first
  event.respondWith(
    caches.match(event.request).then(cached => {
      if (cached) return cached;
      return fetch(event.request).then(response => {
        if (response.ok) {
          const clone = response.clone();
          caches.open(CACHE_NAME).then(cache => cache.put(event.request, clone));
        }
        return response;
      });
    })
  );
});
