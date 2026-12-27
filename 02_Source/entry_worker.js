// Only two version-pinned HTML shells. Leave requests for resources, URLs
// with a query string, and every other page to the browser.
const entries=__ENTRIES__;
self.addEventListener('install',event=>event.waitUntil(self.skipWaiting()));
self.addEventListener('activate',event=>event.waitUntil(self.clients.claim()));
self.addEventListener('fetch',event=>{
  const request=event.request;
  if(request.mode!=='navigate'||request.method!=='GET')return;
  const url=new URL(request.url);
  url.hash='';
  if(url.search||!url.href.startsWith(self.registration.scope))return;
  const path=url.href.slice(self.registration.scope.length).replace(/(^|\/)index\.html$/,'$1');
  if(!Object.hasOwn(entries,path))return;
  event.respondWith(new Response(entries[path],{
    headers:{'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store'}
  }));
});
