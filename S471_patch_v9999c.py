#!/usr/bin/env python3
"""S471 v9.9.99c - ROOT index.html: short project address + canonical.
Brochure projects (with a /project/<dir>/ page) now show  /?p=<dir>  (EC adds &seg=ec)
instead of /?project=NAME&seg=..&d=..; ?p= links open the full project page.
While such a page is open, <link rel=canonical> points to /project/<dir>/; restored on close.
Other projects keep the ?project= address. Old ?project= links still work.
Base md5 92dfb8afee86...  Usage: python3 S471_patch_v9999c.py path/to/index.html"""
import sys, hashlib
p = sys.argv[1] if len(sys.argv) > 1 else 'index.html'
s = open(p, encoding='utf-8').read()
md5 = lambda t: hashlib.md5(t.encode('utf-8')).hexdigest()
assert md5(s).startswith('92dfb8afee86'), 'base md5 mismatch: ' + md5(s)[:12]

def rep(old, new):
    global s
    assert s.count(old) == 1, ('anchor count', s.count(old), old[:80])
    s = s.replace(old, new)

# 1. base url also drops p
rep("""['project','seg','d','go'].forEach(k=>q.delete(k));""",
    """['project','p','seg','d','go'].forEach(k=>q.delete(k));""")

# 2. short address for brochure projects + slug helpers + canonical
rep("""function paProjUrl(p){ try{ if(!p||!p.n) return null;
  const sg=(p.res&&isRes(fSeg))?fSeg:'ci', di=p.di!=null?(parseInt(String(p.di).replace(/\\D/g,''),10)||null):null;
  return location.pathname+'?project='+encodeURIComponent(p.n)+'&seg='+sg+(di?'&d='+di:''); }catch(e){ return null; } }""",
"""function paSlugOf(n){ try{ const g=PA_PROJ_GAL[n]; return (g&&g.dir)||null; }catch(e){ return null; } }   /* v9.9.99c: /project/<dir>/ short name */
function paSlugName(sl){ sl=String(sl||'').toLowerCase().trim(); if(!sl) return ''; try{ const k=Object.keys(PA_PROJ_GAL).find(k=>PA_PROJ_GAL[k].dir===sl); if(k) return k; }catch(e){} return sl.replace(/-/g,' '); }
function paProjUrl(p){ try{ if(!p||!p.n) return null;
  const sg=(p.res&&isRes(fSeg))?fSeg:'ci', di=p.di!=null?(parseInt(String(p.di).replace(/\\D/g,''),10)||null):null;
  const sl=(sg==='nonlanded'||sg==='ec')?paSlugOf(p.n):null;
  if(sl) return location.pathname+'?p='+sl+(sg==='ec'?'&seg=ec':'');   /* v9.9.99c */
  return location.pathname+'?project='+encodeURIComponent(p.n)+'&seg='+sg+(di?'&d='+di:''); }catch(e){ return null; } }
let PA_CANON0=null;
function paCanon(p){ try{ const l=document.querySelector('link[rel="canonical"]'); if(!l) return; if(PA_CANON0===null) PA_CANON0=l.getAttribute('href');
  const sl=(p&&p.n&&p.res)?paSlugOf(p.n):null; l.setAttribute('href', sl?'https://propertyatlas.sg/project/'+sl+'/':PA_CANON0); }catch(e){} }""")

rep("""function paProjTitle(p){ try{ document.title=""",
    """function paProjTitle(p){ paCanon(p); try{ document.title=""")

# 3. opening screen reads ?p= too
rep("""(function(){ try{ const n=(new URLSearchParams(location.search).get('project')||'').trim(); if(!n||!document.body) return;""",
    """(function(){ try{ const _q=new URLSearchParams(location.search), n=(_q.get('project')||(_q.get('p')||'').replace(/-/g,' ')).trim(); if(!n||!document.body) return;""")

# 4. arrival handler accepts ?p=
rep("""window.addEventListener('load',()=>{ try{ const q=new URLSearchParams(location.search), n=(q.get('project')||'').toUpperCase().trim(); if(!n) return;""",
    """window.addEventListener('load',()=>{ try{ const q=new URLSearchParams(location.search), n=(q.get('project')||paSlugName(q.get('p'))||'').toUpperCase().trim(); if(!n) return;""")

open(p, 'w', encoding='utf-8').write(s)
print('patched ->', md5(s)[:12])
