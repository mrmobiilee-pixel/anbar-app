const V="anbar-v2";
const shell=["./","index.html","manifest.webmanifest","icon-180.png","icon-192.png","icon-512.png"];
const urls=new Set(shell.map(path=>new URL(path,self.registration.scope).href));

self.addEventListener("install",event=>{
  event.waitUntil(caches.open(V).then(cache=>cache.addAll(shell)).then(()=>self.skipWaiting()));
});
self.addEventListener("activate",event=>{
  event.waitUntil(caches.delete("anbar-v1").then(()=>self.clients.claim()));
});
self.addEventListener("fetch",event=>{
  const request=event.request,url=new URL(request.url);
  url.search="";
  if(request.method!=="GET"||!urls.has(url.href))return;
  event.respondWith((async()=>{
    const cache=await caches.open(V);
    let response;
    try{response=await fetch(request)}
    catch(err){
      const saved=await cache.match(url.href);
      if(saved)return saved;
      throw err;
    }
    if(response.ok&&!response.redirected&&!new URL(request.url).search){
      try{await cache.put(url.href,response.clone())}catch(err){/* Storage may be full. */}
    }
    return response;
  })());
});
