// Caches the app shell and static assets only. API responses are never cached.
const C='shell-v1';
self.addEventListener('install',e=>e.waitUntil(caches.open(C).then(c=>c.add('/'))));
self.addEventListener('fetch',e=>{const r=e.request,u=new URL(r.url);
if(r.method!=='GET'||u.origin!==location.origin||u.pathname.startsWith('/api'))return;
e.respondWith(fetch(r).then(res=>{if(res.ok){const x=res.clone();caches.open(C).then(c=>c.put(r,x))}return res})
.catch(async()=>(await caches.match(r))||(r.mode==='navigate'?await caches.match('/'):undefined)||Response.error()))});
