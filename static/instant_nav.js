(function(){
var bar=document.createElement('div');bar.id='tsmsTopBar';bar.style.cssText='position:fixed;top:0;left:0;height:3.5px;width:0;background:linear-gradient(90deg,#facc15,#22c55e,#38bdf8);z-index:999999;transition:width .2s ease;';document.addEventListener('DOMContentLoaded',function(){document.body.appendChild(bar);});
document.addEventListener('click',function(e){var a=e.target.closest('a[href]');if(a&&a.getAttribute('href')&&a.getAttribute('href').startsWith('/')&&!a.target)bar.style.width='82%';});
window.addEventListener('pageshow',function(){bar.style.width='0';});})();
