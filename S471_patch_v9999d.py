#!/usr/bin/env python3
"""S471 v9.9.99d - ROOT index.html: short address + Google pointer for EVERY project page.
Reads /project/slugs.json (written by tools/project_pages.py v3; loaded only when a project page
opens or a ?p= link arrives) so every condo / apartment / EC with a /project/ page gets /?p=<slug>,
and <link rel=canonical> points to its /project/<slug>/ page. Same-name projects are told apart
by district. Falls back to the brochure list if slugs.json is missing.
Base md5 5c52d8f179d5...  Usage: python3 S471_patch_v9999d.py path/to/index.html"""
import sys, hashlib
p = sys.argv[1] if len(sys.argv) > 1 else 'index.html'
s = open(p, encoding='utf-8').read()
md5 = lambda t: hashlib.md5(t.encode('utf-8')).hexdigest()
assert md5(s).startswith('5c52d8f179d5'), 'base md5 mismatch: ' + md5(s)[:12]

def rep(old, new):
    global s
    assert s.count(old) == 1, ('anchor count', s.count(old), old[:80])
    s = s.replace(old, new)

# 1. slugs.json loader + district-aware lookup
rep("""function paSlugOf(n){ try{ const g=PA_PROJ_GAL[n]; return (g&&g.dir)||null; }catch(e){ return null; } }""",
"""let PA_SLUGS=null, PA_SLUG_N=null, PA_SLUGS_P=null;   /* v9.9.99d: /project/slugs.json {slug:[name,seg,district]} */
function paSlugsLoad(){ if(PA_SLUGS_P) return PA_SLUGS_P;
  PA_SLUGS_P=fetch('/project/slugs.json',{cache:'no-cache'}).then(r=>r.ok?r.json():null).then(j=>{ if(!j||typeof j!=='object') return;
    const N={}; Object.keys(j).forEach(k=>{ const x=j[k]; if(Array.isArray(x)&&x[0]) (N[x[0]]=N[x[0]]||[]).push([k,x[2]==null?null:Number(x[2])]); });
    PA_SLUGS=j; PA_SLUG_N=N; }).catch(()=>{});
  return PA_SLUGS_P; }
function paSlugOf(n,di){ try{ if(PA_SLUG_N){ const L=PA_SLUG_N[n]; if(L&&L.length){ const d=di==null?null:(parseInt(String(di).replace(/\\D/g,''),10)||null);
      const m=L.find(x=>x[1]===d); if(m) return m[0]; if(L.length===1) return L[0][0]; } }
    const g=PA_PROJ_GAL[n]; return (g&&g.dir)||null; }catch(e){ return null; } }""")

# 2. URL + canonical use the district
rep("""  const sl=(sg==='nonlanded'||sg==='ec')?paSlugOf(p.n):null;""",
    """  const sl=(sg==='nonlanded'||sg==='ec')?paSlugOf(p.n,di):null;""")
rep("""  const sl=(p&&p.n&&p.res)?paSlugOf(p.n):null;""",
    """  const sl=(p&&p.n&&p.res)?paSlugOf(p.n,p.di):null;""")

# 3. opening a page: once slugs.json is in, switch to the short address
rep("""  paProjTitle(CUR_PIN);   // v9.9.79d: Back closes this page; v9.9.98o: remember our own push""",
"""  paProjTitle(CUR_PIN);   // v9.9.79d: Back closes this page; v9.9.98o: remember our own push
  if(!PA_SLUGS&&CUR_PIN.res){ const pin=CUR_PIN; paSlugsLoad().then(()=>{ try{ if(!BF_OPEN||CUR_PIN!==pin||!(history.state&&history.state.paBF)) return;   /* v9.9.99d */
    const u=paProjUrl(pin); if(u) history.replaceState(history.state,'',u); paCanon(pin); }catch(e){} }); }""")

# 4. ?p= arrival resolves through slugs.json
rep("""window.addEventListener('load',()=>{ try{ const q=new URLSearchParams(location.search), n=(q.get('project')||paSlugName(q.get('p'))||'').toUpperCase().trim(); if(!n) return;   /* v9.9.98zzzz, v9.9.99a */
  const sg=q.get('seg'), d=parseInt(q.get('d')||'',10)||null, go=(q.get('go')||'').toLowerCase();
  try{ history.replaceState(null,'',paBaseUrl()); }catch(e){}   /* v9.9.99b: Back from the page goes to the map */
  setTimeout(()=>{ try{ paGoProj({n:n, s:['ci','landed','nonlanded','ec'].includes(sg)?sg:'nonlanded', d:d}); }catch(e){ paDeepDone(); return; } paDeepWait(go); },300); }catch(e){ paDeepDone(); } });""",
"""window.addEventListener('load',()=>{ try{ const q=new URLSearchParams(location.search), sp=(q.get('p')||'').toLowerCase().trim(), go=(q.get('go')||'').toLowerCase();   /* v9.9.98zzzz, v9.9.99a */
  if(!(q.get('project')||'').trim()&&!sp) return;
  try{ history.replaceState(null,'',paBaseUrl()); }catch(e){}   /* v9.9.99b: Back from the page goes to the map */
  const run=(n,sg,d)=>{ n=String(n||'').toUpperCase().trim(); if(!n){ paDeepDone(); return; }
    setTimeout(()=>{ try{ paGoProj({n:n, s:['ci','landed','nonlanded','ec'].includes(sg)?sg:'nonlanded', d:d}); }catch(e){ paDeepDone(); return; } paDeepWait(go); },300); };
  if((q.get('project')||'').trim()) return run(q.get('project'), q.get('seg'), parseInt(q.get('d')||'',10)||null);
  paSlugsLoad().then(()=>{ const x=PA_SLUGS&&PA_SLUGS[sp];   /* v9.9.99d: ?p=<slug> for every project page */
    if(x) run(x[0], q.get('seg')||x[1], x[2]==null?null:Number(x[2])); else run(paSlugName(sp), q.get('seg'), null); });
}catch(e){ paDeepDone(); } });""")

# 5. opening screen: no district suffix in the name
rep("""n=(_q.get('project')||(_q.get('p')||'').replace(/-/g,' ')).trim();""",
    """n=(_q.get('project')||(_q.get('p')||'').replace(/-d\\d{1,2}$/,'').replace(/-/g,' ')).trim();""")

open(p, 'w', encoding='utf-8').write(s)
print('patched ->', md5(s)[:12])
