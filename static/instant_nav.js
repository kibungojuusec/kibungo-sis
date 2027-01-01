(function(){
var bar=document.createElement('div');bar.id='tsmsTopBar';bar.style.cssText='position:fixed;top:0;left:0;height:3.5px;width:0;background:linear-gradient(90deg,#facc15,#22c55e,#38bdf8);z-index:999999;transition:width .25s ease;';document.addEventListener('DOMContentLoaded',function(){document.body.appendChild(bar);});
function startBar(){bar.style.width='78%';}
var pref={};document.addEventListener('mouseover',function(e){var a=e.target.closest('a[href]');if(!a)return;var h=a.getAttribute('href');if(h&&h.startsWith('/')&&!h.includes('logout')&&!pref[h]){pref[h]=1;var l=document.createElement('link');l.rel='prefetch';l.href=h;document.head.appendChild(l);}});
document.addEventListener('click',function(e){var a=e.target.closest('a[href]');if(a&&a.getAttribute('href')&&a.getAttribute('href').startsWith('/')&&!a.target)startBar();});
window.addEventListener('pageshow',function(){bar.style.width='0';});})();
