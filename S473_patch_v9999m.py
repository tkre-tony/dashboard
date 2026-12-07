#!/usr/bin/env python3
"""S473 v9.9.99m — Latest caveats (C&I) show the MP2025 zone (B1 / B2 / Commercial …) under the Type pill,
table and list view. Zones come from the new RPC pa_ci_zones (S473_ci_zones_rpc_runbook.sql) for the postal
codes on screen; without the RPC nothing renders (safe in either order). Residential views unchanged.
TARGET: ROOT index.html. Base md5 ce6d80da96d7."""
import hashlib, re, subprocess, sys, tempfile, os
P = sys.argv[1] if len(sys.argv) > 1 else 'index.html'
s = open(P, encoding='utf-8').read()
assert hashlib.md5(s.encode()).hexdigest()[:12] == 'ce6d80da96d7', 'base md5 mismatch'
def rep(old, new):
    global s
    assert s.count(old) == 1, ('anchor count', s.count(old), old[:70]); s = s.replace(old, new)

# 1) loader + chip, next to umxLoad
rep("async function umxLoad(items){",
"""/* v9.9.99m (S473): MP2025 zoning chip for C&I caveats, looked up per postal code */
const ZN_BY_PC={}; let ZN_BUSY=false;
function znPc(c){ return (c&&c.pc)?String(c.pc).trim().padStart(6,'0'):''; }
function znChip(c){
  if(typeof isRes==='function'&&isRes(fSeg)) return '';
  const z=ZN_BY_PC[znPc(c)]; if(!z||!z.z) return '';
  const g=z.g?(z.g==='EVA'?'GPR evaluated':z.g==='SDP'?'GPR per detailed plan':'GPR '+z.g):'';
  return '<div style="margin-top:3px"><span class="znchip" title="URA Master Plan 2025 zoning'+(g?' \\u00b7 '+esc(g):'')+'">'+esc(z.m?'B1 & B2':z.z)+'</span></div>';
}
async function znLoad(items){
  if(ZN_BUSY||(typeof isRes==='function'&&isRes(fSeg))) return;
  const need=[...new Set((items||[]).map(x=>znPc(x.c)).filter(k=>k&&!(k in ZN_BY_PC)))].slice(0,500); if(!need.length) return;
  ZN_BUSY=true; const seq=cavSeq; let got=false;
  try{
    const r=await fetch(SUPA_REST+'/rpc/pa_ci_zones',{method:'POST',
      headers:{'Content-Type':'application/json','apikey':SUPA_ANON,'Authorization':'Bearer '+SUPA_ANON},
      body:JSON.stringify({p_postals:need})});
    const j=r.ok?await r.json():{};
    need.forEach(k=>{ const v=j&&j[k]; ZN_BY_PC[k]=v||null; if(v) got=true; });
  }catch(e){ need.forEach(k=>{ ZN_BY_PC[k]=null; }); }
  ZN_BUSY=false;
  if(got&&seq===cavSeq) renderCaveats();
}
async function umxLoad(items){""")

# 2) trigger after each render
rep("  umxLoad(items.slice(0,CAV_RENDER_CAP));   // v9.9.91",
    "  umxLoad(items.slice(0,CAV_RENDER_CAP));   // v9.9.91\n  znLoad(items.slice(0,CAV_RENDER_CAP));    // v9.9.99m")

# 3) table view: chip under the Type pill
_a = "`<td><span class=\"tpill\" style=\"background:${col}22;color:${col}\">${dispType(c.t)}</span></td>`+"
_i = s.index("function caveatTableHTML(items){"); _j = s.index(_a, _i)
assert _j < s.index("function cavDetailHTML(c){"), 'pill not in caveatTableHTML'
s = s[:_j] + _a.replace("</span></td>", "</span>${znChip(c)}</td>") + s[_j+len(_a):]

# 4) list view: chip after the type pill
rep("        <span class=\"pill\" style=\"background:${col}22;color:${col}\">${c.t}</span>\n",
    "        <span class=\"pill\" style=\"background:${col}22;color:${col}\">${c.t}</span>${znChip(c).replace('<div style=\"margin-top:3px\">','').replace('</div>','')}\n")

for i, m in enumerate(re.finditer(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', s, re.S)):
    body = m.group(1)
    if not body.strip() or 'application/ld+json' in m.group(0)[:120]: continue
    f = tempfile.NamedTemporaryFile('w', suffix='.js', delete=False); f.write(body); f.close()
    r = subprocess.run(['node', '--check', f.name], capture_output=True, text=True); os.unlink(f.name)
    assert r.returncode == 0, ('script', i, r.stderr[:400])
open(P, 'w', encoding='utf-8').write(s)
print('OK', P, hashlib.md5(s.encode()).hexdigest()[:12])
