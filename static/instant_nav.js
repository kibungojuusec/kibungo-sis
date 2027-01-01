(function(){
var cache={},pref={};
var bar=document.createElement('div');bar.id='tsmsTopBar';bar.style.cssText='position:fixed;top:0;left:0;height:3px;width:0;background:linear-gradient(90deg,#facc15,#22c55e,#38bdf8);z-index:999999;transition:width .2s ease;';document.body.appendChild(bar);
function swap(html,url,push){var mc=document.getElementById('mainContent');var doc=new DOMParser().parseFromString(html,'text/html');var nm=doc.getElementById('mainContent');if(!mc||!nm)return false;mc.innerHTML=nm.innerHTML;if(doc.title)document.title=doc.title;if(push)history.pushState({u:url},'',url);mc.querySelectorAll('script').forEach(function(o){var n=document.createElement('script');if(o.src)n.src=o.src;else n.textContent=o.textContent;o.replaceWith(n);});if(window.hideTsmsLoad)window.hideTsmsLoad();return true;}
function loadNet(url,push,show){if(show)bar.style.width='70%';return fetch(url,{credentials:'same-origin'}).then(function(r){if(!r.ok)throw 1;return r.text();}).then(function(html){cache[url]=html;if(show){swap(html,url,push);bar.style.width='100%';setTimeout(function(){bar.style.width='0';},180);}}).catch(function(){if(show)window.location.href=url;});}
function go(url,push){if(cache[url]){swap(cache[url],url,push);loadNet(url,false,false);return;}loadNet(url,push,true);}
function okLink(a){if(!a)return false;var h=a.getAttribute('href')||'';return h.startsWith('/')&&!h.startsWith('//')&&a.target!=='_blank'&&!h.includes('logout')&&!h.includes('download')&&!h.includes('print');}
document.addEventListener('mouseover',function(e){var a=e.target.closest('a');if(!okLink(a))return;var h=a.getAttribute('href');if(!cache[h]&&!pref[h]){pref[h]=1;loadNet(h,false,false);}});
document.addEventListener('click',function(e){var a=e.target.closest('a');if(!okLink(a))return;e.preventDefault();go(a.getAttribute('href'),true);});
document.addEventListener('submit',function(e){var fm=e.target;if(!fm||(fm.method||'GET').toUpperCase()!=='GET')return;e.preventDefault();var act=fm.getAttribute('action')||window.location.pathname;var qs=new URLSearchParams(new FormData(fm)).toString();go(act+(qs?'?'+qs:''),true);});
window.addEventListener('popstate',function(){go(window.location.href,false);});
})();
