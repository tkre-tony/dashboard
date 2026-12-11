# S480 — gap buildings batch 1: office-cards layer carries a kind (Retail, Data centre, ...) instead of always "Office".
# Version comments: v9.9.99zzx. Base: live root after zzw (md5 63b552d953de...). Run: python3 S480_patch_root_gapbatch1.py index.html
import sys,hashlib
p=sys.argv[1]; s=open(p,encoding='utf-8').read()
assert hashlib.md5(s.encode()).hexdigest().startswith('63b552d953de'), 'base md5 mismatch'
R=[
 ("pn:r[8]||null,so:r[9]||null}; }); OF_READY=true;",
  "pn:r[8]||null,so:r[9]||null,k:r[10]||'Office'}; }); OF_READY=true;   /* v9.9.99zzx (S480): kind, e.g. Retail or Data centre */"),
 ("properties:{i:i,n:b.n,s:b.sm}}; }).filter(Boolean)",
  "properties:{i:i,n:b.n,s:b.sm,k:b.k||'Office'}}; }).filter(Boolean)"),
 ("SO_CUR={n:b.n,pc:b.pc,c:'Office'};","SO_CUR={n:b.n,pc:b.pc,c:b.k||'Office'};"),
 ("var kick=H.kicker||(of&&!p&&!so&&!r0?'Office · '+of.sm:'')",
  "var kick=H.kicker||(of&&!p&&!so&&!r0?(of.k||'Office')+' · '+of.sm:'')"),
 ("if(of&&!chips.length) chips.push('Office'); }","if(of&&!chips.length) chips.push(of.k||'Office'); }   /* v9.9.99zzx */"),
 ("name:b.n,sub:'Office · '+b.sm,","name:b.n,sub:(b.k||'Office')+' · '+b.sm,"),
 ("const badge=s.so?'Whole building':s.of?'Office':","const badge=s.so?'Whole building':s.of?((OF_BLD[s.oi]&&OF_BLD[s.oi].k)||'Office'):"),
 ("<span style=\"font-size:11px;color:#666\">Office · '+esc(f.properties.s)",
  "<span style=\"font-size:11px;color:#666\">'+esc(f.properties.k||'Office')+' · '+esc(f.properties.s)"),
]
for a,b in R:
    n=s.count(a); assert n==1,(n,a[:60]); s=s.replace(a,b)
open(p,'w',encoding='utf-8',newline='\n').write(s)
print('ok',hashlib.md5(s.encode()).hexdigest()[:12])
