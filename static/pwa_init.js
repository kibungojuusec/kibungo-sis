if(location.pathname!=='/' && location.pathname!=='/landing') return;
(function(){if(!document.querySelector('link[rel=manifest]')){var l=document.createElement('link');l.rel='manifest';l.href='/static/manifest.json';document.head.appendChild(l);}if('serviceWorker' in navigator){navigator.serviceWorker.register('/sw.js').catch(function(){});}var dp=null;window.addEventListener('beforeinstallprompt',function(e){e.preventDefault();dp=e;});function mkBtn(){if(document.getElementById('pwaInstallBtn')||window.matchMedia('(display-mode: standalone)').matches)return;var b=document.createElement('button');b.id='pwaInstallBtn';b.className='no-print';b.textContent='📲 Sakinisha App';b.style.cssText='position:fixed;bottom:14px;right:14px;z-index:99999;background:linear-gradient(135deg,#1e3a8a,#059669);color:#fff;border:2px solid #fff;padding:9px 15px;border-radius:999px;font-weight:bold;font-size:12px;cursor:pointer;box-shadow:0 6px 20px rgba(0,0,0,0.35);';b.onclick=function(){if(dp){dp.prompt();dp.userChoice.then(function(){dp=null;b.remove();});}else{alert('Kusakinisha SCHOOL-SIS kama App:\n1. Kwenye Chrome/Edge (Simu/Kompyuta): Bofya nukta 3 juu kulia (⋮) kisha chagua "Install App" au "Add to Home screen".\n2. Kwenye iPhone (Safari): Bofya alama ya Share (⬆️) chini kisha chagua "Add to Home Screen".');}};document.body.appendChild(b);}if(document.readyState==='loading'){document.addEventListener('DOMContentLoaded',mkBtn);}else{mkBtn();}})();
(function(){var seen={};function pf(u){if(!u||seen[u]||u.indexOf('logout')!==-1||u.indexOf('delete')!==-1)return;seen[u]=1;var l=document.createElement('link');l.rel='prefetch';l.href=u;document.head.appendChild(l);}document.addEventListener('mouseover',function(e){var a=e.target.closest('a[href]');if(a&&a.origin===location.origin)pf(a.href);});document.addEventListener('touchstart',function(e){var a=e.target.closest('a[href]');if(a&&a.origin===location.origin)pf(a.href);},{passive:true});})();
/* UNIVERSAL TABLE PAGINATION */
(function(){
  window.initUniversalTables = function initUniversalTables(){
    var curPath = window.location.pathname;
    if (/lesson|journal|logbook|log_book|teachers_activity/i.test(curPath)) return;
    var savedPath = sessionStorage.getItem('sis_pg_path');
    if (savedPath !== curPath) { sessionStorage.removeItem('sis_pg_size'); sessionStorage.setItem('sis_pg_path', curPath); }
    var skipIds = ['official-scheme-sheet','official-lp-sheet','official-jb-sheet','official-lb-sheet'];
    document.querySelectorAll('table').forEach(function(tbl){
      if (skipIds.indexOf(tbl.id) !== -1 || tbl.closest('.print-only') || tbl.dataset.paginated || tbl.classList.contains('no-page') || tbl.closest('td') || tbl.closest('[id^=lsubPane]') || tbl.closest('[id^=lsubPane]') || tbl.parentElement.closest('table')) return;
      var tbody = tbl.querySelector('tbody');
      if (!tbody) return;
      var rows = Array.prototype.slice.call(tbody.rows).filter(function(r){ return !(r.id && r.id.indexOf('det_')===0); });
      if (rows.length < 1) return;
      tbl.dataset.paginated = '1';
      var pageSize = parseInt(sessionStorage.getItem('sis_pg_size') || '30', 10);
      if ([30,50,100,150,300,500].indexOf(pageSize) === -1) pageSize = 30;
      var curPage = 1;
      var barTop = document.createElement('div');
      barTop.className = 'no-print';
      barTop.style.cssText = 'display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;background:#f8fafc;border:1px solid #cbd5e1;border-radius:10px;padding:8px 12px;margin:8px 0;font-family:Segoe UI,sans-serif;font-size:12px;';
      var barBot = barTop.cloneNode(false);
      var wrap = tbl;
      wrap.parentNode.insertBefore(barTop, wrap);
      wrap.parentNode.insertBefore(barBot, wrap.nextSibling);
      function render(){
        var total = rows.length;
        var totalPages = Math.max(1, Math.ceil(total / pageSize));
        if (curPage > totalPages) curPage = totalPages;
        if (curPage < 1) curPage = 1;
        var start = (curPage - 1) * pageSize;
        var end = start + pageSize;
        rows.forEach(function(r, i){ r.style.display = (i >= start && i < end) ? '' : 'none'; });
        var opts = [30,50,100,150,300,500].map(function(n){ return '<option value="'+n+'"'+(n===pageSize?' selected':'')+'>'+n+'</option>'; }).join('');
        var html = '<div style="display:flex;align-items:center;gap:6px;font-weight:700;color:#1e3a8a;"><span>Onyesha Safu:</span><select class="sis-pg-sel" style="padding:4px 8px;border-radius:6px;border:1px solid #94a3b8;font-weight:700;background:#fff;">'+opts+'</select><span style="color:#475569;font-weight:600;">(Jumla: '+total+')</span></div><div style="display:flex;align-items:center;gap:5px;flex-wrap:wrap;"><button type="button" data-nav="first" style="padding:5px 10px;border-radius:6px;border:1px solid #cbd5e1;background:'+(curPage===1?'#e2e8f0':'#1e3a8a')+';color:'+(curPage===1?'#64748b':'#fff')+';font-weight:700;cursor:pointer;">&#9198; Mwanzo</button><button type="button" data-nav="prev" style="padding:5px 10px;border-radius:6px;border:1px solid #cbd5e1;background:'+(curPage===1?'#e2e8f0':'#0284c7')+';color:'+(curPage===1?'#64748b':'#fff')+';font-weight:700;cursor:pointer;">&#9664; Back</button><span style="padding:4px 10px;background:#fff;border:1px solid #cbd5e1;border-radius:6px;font-weight:700;color:#0f172a;">Ukurasa '+curPage+' / '+totalPages+'</span><button type="button" data-nav="next" style="padding:5px 10px;border-radius:6px;border:1px solid #cbd5e1;background:'+(curPage===totalPages?'#e2e8f0':'#0284c7')+';color:'+(curPage===totalPages?'#64748b':'#fff')+';font-weight:700;cursor:pointer;">Next &#9654;</button><button type="button" data-nav="last" style="padding:5px 10px;border-radius:6px;border:1px solid #cbd5e1;background:'+(curPage===totalPages?'#e2e8f0':'#1e3a8a')+';color:'+(curPage===totalPages?'#64748b':'#fff')+';font-weight:700;cursor:pointer;">Mwisho &#9197;</button></div>';
        [barTop, barBot].forEach(function(b){
          b.innerHTML = html;
          b.querySelector('.sis-pg-sel').onchange = function(){ pageSize = parseInt(this.value, 10); sessionStorage.setItem('sis_pg_size', String(pageSize)); curPage = 1; render(); };
          b.querySelector('[data-nav=first]').onclick = function(){ curPage = 1; render(); };
          b.querySelector('[data-nav=prev]').onclick = function(){ if(curPage>1){ curPage--; render(); } };
          b.querySelector('[data-nav=next]').onclick = function(){ if(curPage<totalPages){ curPage++; render(); } };
          b.querySelector('[data-nav=last]').onclick = function(){ curPage = totalPages; render(); };
        });
      }
      render();
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initUniversalTables);
  else initUniversalTables();
})();
