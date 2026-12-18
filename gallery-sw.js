// Only cache the gallery landing page. Never intercept games, videos or catalog requests.
const home = new URL('./', self.location.href).href
const cacheName = 'lh-lyy-films-home-v1'
async function refresh(cache, request) {
  const response = await fetch(request)
  if (response.status === 200 && !response.redirected &&
      response.headers.get('Content-Type')?.startsWith('text/html')) {
    await cache.put(home, response.clone()).catch(() => {})
  }
  return response
}
self.addEventListener('install', event => {
  event.waitUntil(caches.open(cacheName)
    .then(cache => refresh(cache, new Request(home, {cache: 'force-cache'})))
    .catch(() => {}))
})
self.addEventListener('fetch', event => {
  const req = event.request
  if (req.method !== 'GET' || req.mode !== 'navigate' || req.url !== home) return
  const opened = caches.open(cacheName)
  const fresh = opened.then(cache => refresh(cache,req), () => fetch(req))
  event.waitUntil(fresh.catch(() => {}))
  event.respondWith((async () => {
    if (req.cache === 'reload' || req.cache === 'no-cache') return fresh
    const hit = await opened.then(cache => cache.match(home)).catch(() => null)
    if (hit && Date.now() - Date.parse(hit.headers.get('date')) < 86400000) return hit
    return fresh
  })())
})
