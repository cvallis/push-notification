// Bump CACHE when the cached file list changes. Pages are network-first, so a new deploy
// shows up on the next load; the cache is only the offline fallback.
const CACHE='pn-v4';
const FILES=['./','./index.html','./config.js','./manifest.webmanifest','./fonts/press-start-2p.woff2','./fonts/vt323.woff2','./icons/icon-192.png','./icons/icon-512.png'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(CACHE).then(c=>c.addAll(FILES)));self.skipWaiting()});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{
  if(e.request.method!=='GET')return;
  const url=new URL(e.request.url);
  if(url.origin!==location.origin)return;
  const page=e.request.mode==='navigate'||/\/(index\.html)?$/.test(url.pathname)||url.pathname.endsWith('config.js');
  if(page){
    // Network first: newest game when online, saved copy when offline
    e.respondWith(fetch(e.request,{cache:'no-cache'}).then(r=>{if(r.ok){const c=r.clone();caches.open(CACHE).then(k=>k.put(e.request,c))}return r}).catch(()=>caches.match(e.request).then(r=>r||caches.match('./index.html'))));
    return;
  }
  // Fonts, icons, voice data: cache first, refresh in the background
  e.respondWith(caches.match(e.request).then(hit=>{const net=fetch(e.request).then(r=>{if(r.ok){const c=r.clone();caches.open(CACHE).then(k=>k.put(e.request,c))}return r}).catch(()=>hit);return hit||net}));
});
