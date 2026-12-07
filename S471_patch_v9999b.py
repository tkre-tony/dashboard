#!/usr/bin/env python3
"""S471 v9.9.99b - ROOT index.html: the open project page gets its own address.
Clicking a project (chip, Recently viewed, map pin, ?project= link) now shows
/?project=NAME&seg=..&d=.. in the address bar and sets the tab title.
Refresh or share that address -> the same project page opens. Back -> map, URL restored.
Base md5 07eb5e6c5a3d...  Usage: python3 S471_patch_v9999b.py path/to/index.html"""
import sys, hashlib
p = sys.argv[1] if len(sys.argv) > 1 else 'index.html'
s = open(p, encoding='utf-8').read()
md5 = lambda t: hashlib.md5(t.encode('utf-8')).hexdigest()
assert md5(s).startswith('07eb5e6c5a3d'), 'base md5 mismatch: ' + md5(s)[:12]

def rep(old, new):
    global s
    assert s.count(old) == 1, ('anchor count', s.count(old), old[:80])
    s = s.replace(old, new)

# 1. helpers + push the project address when the full page opens
rep("""function openBuildingFull(){ if(!CUR_PIN) return; BF_OPEN=true; BF_PAGE=0; BF_LIST='cav'; BF_DU=null;
  try{ if(!(history.state&&history.state.paBF)){ history.pushState({paBF:1},''); BF_PUSHED=true; } }catch(e){}""",
"""const PA_TITLE0=document.title;   /* v9.9.99b: the open project page has its own address */
function paBaseUrl(){ try{ const q=new URLSearchParams(location.search||''); ['project','seg','d','go'].forEach(k=>q.delete(k)); const t=q.toString(); return location.pathname+(t?'?'+t:'')+location.hash; }catch(e){ return location.pathname; } }
function paProjUrl(p){ try{ if(!p||!p.n) return null;
  const sg=(p.res&&isRes(fSeg))?fSeg:'ci', di=p.di!=null?(parseInt(String(p.di).replace(/\\D/g,''),10)||null):null;
  return location.pathname+'?project='+encodeURIComponent(p.n)+'&seg='+sg+(di?'&d='+di:''); }catch(e){ return null; } }
function paProjTitle(p){ try{ document.title=(p&&p.n)?String(p.n).toLowerCase().replace(/(^|[\\s(\\-\\/])([a-z])/g,(m,a,b)=>a+b.toUpperCase())+' | PropertyAtlas':PA_TITLE0; }catch(e){} }
function openBuildingFull(){ if(!CUR_PIN) return; BF_OPEN=true; BF_PAGE=0; BF_LIST='cav'; BF_DU=null;
  try{ const u=paProjUrl(CUR_PIN); if(!(history.state&&history.state.paBF)){ history.pushState({paBF:1},'',u||location.href); BF_PUSHED=true; } else if(u) history.replaceState(history.state,'',u); }catch(e){}
  paProjTitle(CUR_PIN);""")

# 2. close: clear a stale address too, restore the title
rep("""      else if(history.state&&history.state.paBF) history.replaceState(null,''); }catch(e){} }""",
"""      else if(history.state&&history.state.paBF) history.replaceState(null,'',paBaseUrl()); }catch(e){} }   /* v9.9.99b: and its address */""")
rep("""  PA_DIVE_UNTIL=0; BF_OPEN=false; document.getElementById('detailFull').classList.remove('show'); document.documentElement.classList.remove('pa-bf-open');
  if(paMob()) closeDetail(); }""",
"""  PA_DIVE_UNTIL=0; BF_OPEN=false; document.getElementById('detailFull').classList.remove('show'); document.documentElement.classList.remove('pa-bf-open');
  paProjTitle(null);   /* v9.9.99b */
  if(paMob()) closeDetail(); }""")

# 3. Forward button lands on a project entry: title back
rep("""if(!BF_OPEN&&CUR_PIN){ BF_OPEN=true; document.getElementById('detailFull').classList.add('show'); document.documentElement.classList.add('pa-bf-open'); renderBuildingFull(); } return; }""",
"""if(!BF_OPEN&&CUR_PIN){ BF_OPEN=true; document.getElementById('detailFull').classList.add('show'); document.documentElement.classList.add('pa-bf-open'); renderBuildingFull(); paProjTitle(CUR_PIN); } return; }""")

# 4. ?project= arrival: the landing entry becomes the plain map, the page push adds the project address on top
rep("""  const sg=q.get('seg'), d=parseInt(q.get('d')||'',10)||null, go=(q.get('go')||'').toLowerCase();
  setTimeout(()=>{""",
"""  const sg=q.get('seg'), d=parseInt(q.get('d')||'',10)||null, go=(q.get('go')||'').toLowerCase();
  try{ history.replaceState(null,'',paBaseUrl()); }catch(e){}   /* v9.9.99b: Back from the page goes to the map */
  setTimeout(()=>{""")

open(p, 'w', encoding='utf-8').write(s)
print('patched ->', md5(s)[:12])
