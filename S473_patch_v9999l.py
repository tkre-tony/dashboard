#!/usr/bin/env python3
"""S473 v9.9.99l — C&I building panel shows URA MP2025 zoning (B1 / B2 / Commercial …) and GPR.
Needs S473_ci_zoning_runbook.sql live (pa_ci_caveats returns zone, gpr, zone_mixed). Without it the
fields are absent and nothing renders (safe in either order). TARGET: ROOT index.html."""
import hashlib, re, subprocess, sys, tempfile, os
P = sys.argv[1] if len(sys.argv) > 1 else 'index.html'
BASE, NEW_EXPECT = 'bb74265b0d55', None
s = open(P, encoding='utf-8').read()
assert hashlib.md5(s.encode()).hexdigest()[:12] == BASE, 'base md5 mismatch'

def rep(old, new):
    global s
    assert s.count(old) == 1, ('anchor count', s.count(old), old[:60])
    s = s.replace(old, new)

# 1) rowToCaveat carries zoning
rep("nu:(r.number_of_units!=null?Number(r.number_of_units):null), note:r.side_note||'' };",
    "nu:(r.number_of_units!=null?Number(r.number_of_units):null), note:r.side_note||'',\n"
    "    zn:r.zone||'', gpr:(r.gpr!=null?String(r.gpr):''), znm:!!r.zone_mixed };   /* v9.9.99l MP2025 zoning */")

# 2) helpers
rep("function renderBldTxns(){",
    "function znGpr(g){ if(!g) return ''; if(g==='EVA') return 'GPR evaluated'; if(g==='SDP') return 'GPR per detailed plan'; if(g==='LND') return 'landed'; return 'GPR '+g; }\n"
    "function bldZoning(rows){ /* v9.9.99l: most common zone across the building's caveats */\n"
    "  const m={}; rows.forEach(c=>{ if(c.zn){ const k=c.zn+'|'+c.gpr; m[k]=(m[k]||0)+1; } });\n"
    "  const top=Object.keys(m).sort((a,b)=>m[b]-m[a])[0]; if(!top) return null;\n"
    "  const [zn,gpr]=top.split('|'); return {zn, gpr, mixed:rows.some(c=>c.znm)}; }\n"
    "function renderBldTxns(){")

# 3) header line + per-row chip when a caveat's plot differs from the building's
rep("  const show=rows.slice(0,BLD_SHOWN);\n  const body=show.map(c=>{",
    "  const show=rows.slice(0,BLD_SHOWN);\n  const bz=bldZoning(rows);\n  const body=show.map(c=>{")
rep("      <div class=\"l1\"><span>${c.sd}</span><span class=\"px\">${fmtPrice(c.pr)}</span></div>",
    "      <div class=\"l1\"><span>${c.sd}${(bz&&c.zn&&c.zn!==bz.zn)?` <span class=\"znchip\">${esc(c.zn)}</span>`:''}</span><span class=\"px\">${fmtPrice(c.pr)}</span></div>")
rep("  el.innerHTML=`<div class=\"panehd\">${rows.length.toLocaleString()} caveat${rows.length===1?'':'s'} \\u00b7 since 1995</div>${body}${more}`;",
    "  const zl=bz?`<div class=\"znline\" title=\"URA Master Plan 2025 (amended to 27 Nov 2026), by map point\">Zoning (MP2025): <span class=\"znchip\">${esc(bz.mixed?'B1 & B2':bz.zn)}</span>${znGpr(bz.gpr)?' \\u00b7 '+esc(znGpr(bz.gpr)):''}</div>`:'';\n"
    "  el.innerHTML=`<div class=\"panehd\">${rows.length.toLocaleString()} caveat${rows.length===1?'':'s'} \\u00b7 since 1995</div>${zl}${body}${more}`;")

# 4) styles (after the .txrow block)
rep(".txrow .l2{display:flex;justify-content:space-between;gap:6px;color:var(--mut);font-size:10px;margin-top:2px}",
    ".txrow .l2{display:flex;justify-content:space-between;gap:6px;color:var(--mut);font-size:10px;margin-top:2px}\n"
    ".znline{font-size:11px;color:var(--mut);padding:0 4px 7px}\n"
    ".znchip{display:inline-block;font-size:9.5px;font-weight:700;line-height:1;padding:2px 6px;border-radius:9px;"
    "background:rgba(82,201,138,.14);color:#1f7a4d;border:1px solid rgba(82,201,138,.45);vertical-align:1px}")

# node --check every inline script
for i, m in enumerate(re.finditer(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', s, re.S)):
    body = m.group(1)
    if not body.strip() or 'application/ld+json' in m.group(0)[:120]: continue
    f = tempfile.NamedTemporaryFile('w', suffix='.js', delete=False); f.write(body); f.close()
    r = subprocess.run(['node', '--check', f.name], capture_output=True, text=True); os.unlink(f.name)
    assert r.returncode == 0, ('script', i, r.stderr[:400])
open(P, 'w', encoding='utf-8').write(s)
print('OK', P, hashlib.md5(s.encode()).hexdigest()[:12])
