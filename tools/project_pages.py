#!/usr/bin/env python3
# PropertyAtlas — static project pages for search (S471, 7 Dec 2026).
#
#   python3 tools/project_pages.py <stats.csv> [--dry]
#
# Reads PA_PROJ_DESC / PA_PROJ_GAL from the live root index.html (via node), joins the caveat
# stats CSV (one row per project, from claude/S471_project_seo_stats.sql), and writes:
#   project/<dir>/index.html   one page per brochure project that has stats
#   project/index.html         index of all project pages, by district
#   sitemap.xml                /project/ URLs replaced in place; every other URL kept as-is
# Each page is checked with tools/html_balance_check.js before anything is written.
# Unit numbers are masked (#ff-XX), as in the newsroom. No app JS on these pages.
import csv, html, json, os, re, subprocess, sys, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://propertyatlas.sg'
GA = 'G-Z2Z6HM2P8M'
esc = lambda s: html.escape(str(s if s is not None else ''), quote=True)

def load_js_objects():
    js = r"""
const s=require('fs').readFileSync(process.argv[1],'utf8');
const g=n=>{const k='const '+n+'=';const i=s.indexOf(k);if(i<0)throw new Error('missing '+n);
  const j=s.indexOf('\n};',i)+3;return (new Function('return ('+s.slice(i+k.length,j-1)+');'))();};
const D=g('PA_PROJ_DESC'),G=g('PA_PROJ_GAL'),out={};
for(const k of Object.keys(D)){const x=G[k]||{};
  out[k]={d:D[k].d,specs:D[k].specs||[],src:D[k].src||'',dir:x.dir||null,cr:x.cr||'',im:x.im||[],tabs:x.tabs||{}};}
process.stdout.write(JSON.stringify(out));"""
    r = subprocess.run(['node', '-e', js, os.path.join(ROOT, 'index.html')], capture_output=True, text=True)
    if r.returncode: sys.exit('FATAL: could not read PA_PROJ_DESC/PA_PROJ_GAL: ' + r.stderr[:300])
    return json.loads(r.stdout)

SMALL = {'AT', 'OF', 'THE', 'AND'}
KEEP = {'PLQ'}
def title(n):
    w = n.split()
    out = []
    for i, x in enumerate(w):
        if x in KEEP: out.append(x)
        elif x in SMALL and i: out.append(x.lower())
        else: out.append(x.capitalize())
    return ' '.join(out)

GAL_K = {'ai': 'Artist’s impression', 'ph': 'Photograph in the brochure', 'pl': 'From the brochure'}
num = lambda v: None if v in (None, '') else float(v)
def money(v):
    v = num(v)
    if v is None: return '—'
    if v >= 1e9: return f'S${v/1e9:.2f}B'
    if v >= 1e6: return f'S${v/1e6:.2f}M'
    return f'S${v:,.0f}'
def d8(s):
    if not s: return '—'
    d = datetime.date.fromisoformat(str(s)[:10]); return f'{d.day} {d:%b %Y}'
def seg(ptype): return 'ec' if (ptype or '').lower().startswith('executive') else 'nonlanded'

CSS = """
:root{--navy:#0d1f3c;--blue:#1a4f9c;--bronze:#A67C3A;--bg:#FAF7F0;--srf:#FFFCF5;--srf2:#F5EFE0;--bdr:#E8DFC8;--txt:#111827;--mut:#6B5B3E}
*{box-sizing:border-box}html,body{margin:0;background:var(--bg);color:var(--txt);font-family:'DM Sans',system-ui,sans-serif;font-size:15px;line-height:1.55;-webkit-font-smoothing:antialiased}
a{color:var(--blue)}.top{background:var(--navy);color:#fff}.top .in{max-width:1100px;margin:0 auto;padding:12px 20px;display:flex;align-items:center;gap:22px;flex-wrap:wrap}
.logo{font-family:Georgia,serif;font-size:22px;font-weight:700;color:#fff;text-decoration:none}.logo span{color:#C9A264}.top nav a{color:#cfd8e6;text-decoration:none;margin-right:16px;font-size:14px}.top nav a:hover{color:#fff}
main{max-width:1100px;margin:0 auto;padding:18px 20px 40px}.crumb{font-size:13px;color:var(--mut)}.crumb a{color:var(--mut)}
h1{font-family:Georgia,serif;font-size:34px;line-height:1.15;margin:10px 0 6px;color:var(--navy)}.sub{color:var(--mut);margin:0 0 16px}
h2{font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--mut);margin:30px 0 10px}
.cta{display:flex;gap:16px;align-items:center;justify-content:space-between;flex-wrap:wrap;background:var(--srf);border:1px solid var(--bdr);border-left:4px solid var(--bronze);border-radius:10px;padding:14px 18px}
.cta a.btn{background:var(--blue);color:#fff;text-decoration:none;font-weight:600;padding:10px 18px;border-radius:8px;white-space:nowrap}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px}.tile{background:var(--srf);border:1px solid var(--bdr);border-radius:10px;padding:14px}
.tile b{display:block;font-size:22px;color:var(--navy)}.tile small{color:var(--mut);font-size:13px}
.about{background:var(--srf);border:1px solid var(--bdr);border-left:4px solid var(--bronze);border-radius:10px;padding:16px 20px;font-size:16px}
.src{font-size:12px;color:var(--mut);margin-top:6px}
.specs{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:10px}.spec{background:var(--srf);border:1px solid var(--bdr);border-radius:10px;padding:12px 14px}
.spec h3{margin:0 0 4px;font-size:12px;letter-spacing:.07em;text-transform:uppercase;color:var(--mut)}
table{width:100%;border-collapse:collapse;background:var(--srf);border:1px solid var(--bdr);border-radius:10px;overflow:hidden;font-size:14px}
th{background:var(--srf2);text-align:left;font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--mut);padding:9px 12px}
td{padding:9px 12px;border-top:1px solid var(--bdr)}td.r,th.r{text-align:right}.wrap{overflow-x:auto}
.gal{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:12px}.gal figure{margin:0;background:var(--srf);border:1px solid var(--bdr);border-radius:10px;overflow:hidden}
.gal img{width:100%;height:170px;object-fit:cover;display:block}.gal figcaption{padding:8px 12px;font-size:13px}.gal figcaption small{display:block;color:var(--mut)}
.plan img{max-width:100%;height:auto;border:1px solid var(--bdr);border-radius:10px;background:#fff}
.near{columns:2 260px;padding-left:18px}.foot{font-size:12px;color:var(--mut);border-top:1px solid var(--bdr);margin-top:34px;padding-top:12px}
@media(max-width:600px){h1{font-size:27px}}
"""

def head(title_, desc, canon, image, ld):
    return ('<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        f'<title>{esc(title_)}</title>\n<meta name="description" content="{esc(desc)}">\n'
        '<meta name="robots" content="index,follow,max-image-preview:large">\n'
        f'<link rel="canonical" href="{canon}">\n<meta property="og:type" content="website">\n'
        '<meta property="og:site_name" content="PropertyAtlas">\n'
        f'<meta property="og:title" content="{esc(title_)}">\n<meta property="og:description" content="{esc(desc)}">\n'
        f'<meta property="og:url" content="{canon}">\n' + (f'<meta property="og:image" content="{image}">\n' if image else '') +
        '<meta name="twitter:card" content="summary_large_image">\n'
        '<link rel="icon" href="/favicon.ico" sizes="any">\n<link rel="icon" type="image/svg+xml" href="/favicon.svg">\n'
        '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
        '<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">\n'
        f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA}"></script>\n'
        f'<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag("js",new Date());gtag("config","{GA}");</script>\n'
        + ''.join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>\n' for x in ld) +
        f'<style>{CSS}</style>\n</head>\n<body>\n'
        '<header class="top"><div class="in"><a class="logo" href="/">Property<span>Atlas</span></a>'
        '<nav><a href="/">Map</a><a href="/project/">Projects</a><a href="/newsroom/">Newsroom</a><a href="/listings/">Listings</a></nav></div></header>\n')

def page(name, P, S, others, asof):
    nm = title(name); slug = P['dir']; canon = f'{SITE}/project/{slug}/'
    di = int(float(S['di'])) if S.get('di') else None
    units = int(float(S['units'])); cav = int(float(S['caveats'] or 0))
    ptype = S.get('ptype') or 'Residential'
    mix = json.loads(S['mix']) if S.get('mix') else []
    yrs = json.loads(S['yrs']) if S.get('yrs') else []
    lat = json.loads(S['latest']) if S.get('latest') else []
    los = [m['lo'] for m in mix if m.get('lo')]; his = [m['hi'] for m in mix if m.get('hi')]
    size = f'{min(los):,}–{max(his):,} sq ft' if los else ''
    sts = []
    for x in (S.get('addrs') or '').split(' · '):
        st = re.sub(r'^[0-9]+[A-Z]? ', '', x.strip()).title()
        if st and st not in sts: sts.append(st)
    street = ' / '.join(sts)
    deep = '/?project=' + name.replace(' ', '%20') + f'&seg={seg(ptype)}' + (f'&d={di}' if di else '')
    img = f'{SITE}/assets/proj/{slug}/{P["im"][0][0]}.jpg' if P['im'] else None
    dist = f'District {di}' if di else ''
    t_ = f'{nm}: {units:,} Units, Caveat Prices & Unit Mix | PropertyAtlas'
    psf12 = num(S.get('psf12')); n12 = int(float(S.get('n12') or 0))
    desc = (f'{nm}, {street}' + (f' (D{di:02d})' if di else '') + f': {units:,}-unit {ptype.lower()}. '
            f'{cav:,} caveats since {d8(S.get("first_sale"))}' +
            (f'; median S${psf12:,.0f} psf in the last 12 months' if psf12 else '') + '. Unit mix, sizes and brochure facts.')
    if len(desc) > 165: desc = desc[:162].rsplit(' ', 1)[0] + '…'
    ld = [{'@context': 'https://schema.org', '@type': 'ApartmentComplex', 'name': nm, 'url': canon,
           'description': P['d'][:500], 'numberOfAccommodationUnits': units,
           'address': {'@type': 'PostalAddress', 'streetAddress': street, 'addressLocality': 'Singapore', 'addressCountry': 'SG'},
           **({'image': img} if img else {})},
          {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
              {'@type': 'ListItem', 'position': 1, 'name': 'PropertyAtlas', 'item': SITE + '/'},
              {'@type': 'ListItem', 'position': 2, 'name': 'Projects', 'item': SITE + '/project/'},
              {'@type': 'ListItem', 'position': 3, 'name': nm, 'item': canon}]}]
    h = [head(t_, desc, canon, img, ld), '<main>\n']
    h.append(f'<div class="crumb"><a href="/">PropertyAtlas</a> › <a href="/project/">Projects</a> › {esc(nm)}</div>\n')
    h.append(f'<h1>{esc(nm)}</h1>\n<p class="sub">{esc(" · ".join(x for x in [street, dist, ptype, f"{units:,} units", size] if x))}</p>\n')
    h.append(f'<div class="cta"><span>Every caveat, the unit-by-unit distribution chart, the site plan and floor plans are on the live project page.</span>'
             f'<a class="btn" href="{esc(deep)}">Open {esc(nm)} on the map</a></div>\n')
    h.append('<h2>Caveats at a glance</h2>\n<div class="tiles">')
    tiles = [(f'{cav:,}', f'caveats lodged, {d8(S.get("first_sale"))} to {d8(S.get("last_sale"))}'),
             (f'S${psf12:,.0f}' if psf12 else '—', f'median psf, last 12 months ({n12:,} caveats)' if n12 else 'no caveats in the last 12 months'),
             (f'S${num(S["psf_lo"]):,.0f}–{num(S["psf_hi"]):,.0f}' if S.get('psf_lo') else '—', 'psf range, all caveats'),
             (money(S.get('total_value')), 'total transacted'),
             (f'{int(float(S.get("n_new") or 0)):,} / {int(float(S.get("n_sub") or 0)):,} / {int(float(S.get("n_resale") or 0)):,}', 'new sale / sub sale / resale')]
    h.append(''.join(f'<div class="tile"><b>{esc(a)}</b><small>{esc(b)}</small></div>' for a, b in tiles) + '</div>\n')
    h.append(f'<h2>About {esc(nm)}</h2>\n<div class="about">{esc(P["d"])}<div class="src">PropertyAtlas summary · facts from the {esc(P["src"])}</div></div>\n')
    if P['specs']:
        h.append('<div class="specs" style="margin-top:10px">' + ''.join(f'<div class="spec"><h3>{esc(a)}</h3>{esc(b)}</div>' for a, b in P['specs']) + '</div>\n')
    if mix:
        h.append(f'<h2>Unit mix</h2>\n<div class="wrap"><table><thead><tr><th>Type</th><th class="r">Units</th><th class="r">Share</th><th class="r">Size (sq ft)</th></tr></thead><tbody>')
        for m in mix:
            sz = '' if not m.get('lo') else (f'{m["lo"]:,}' if m['lo'] == m['hi'] else f'{m["lo"]:,}–{m["hi"]:,}')
            h.append(f'<tr><td>{esc(m["t"])}</td><td class="r">{m["n"]:,}</td><td class="r">{100*m["n"]/units:.1f}%</td><td class="r">{sz}</td></tr>')
        h.append('</tbody></table></div><div class="src">From the developer’s sales brochure.</div>\n')
    if yrs:
        h.append('<h2>Median price per sq ft by year</h2>\n<div class="wrap"><table><thead><tr><th>Year</th><th class="r">Caveats</th><th class="r">Median psf</th></tr></thead><tbody>')
        h.append(''.join(f'<tr><td>{y["y"]}</td><td class="r">{y["n"]:,}</td><td class="r">S${y["m"]:,.0f}</td></tr>' for y in yrs))
        h.append('</tbody></table></div>\n')
    if lat:
        h.append('<h2>Latest caveats</h2>\n<div class="wrap"><table><thead><tr><th>Date</th><th>Address</th><th>Sale</th><th class="r">Area (sq ft)</th><th class="r">Price</th><th class="r">psf</th></tr></thead><tbody>')
        for c in lat:
            h.append(f'<tr><td>{esc(d8(c["d"]))}</td><td>{esc(c["a"])}</td><td>{esc(c["s"])}</td><td class="r">{(c["sf"] or 0):,.0f}</td>'
                     f'<td class="r">S${(c["p"] or 0):,.0f}</td><td class="r">S${(c["psf"] or 0):,.0f}</td></tr>')
        h.append('</tbody></table></div><div class="src">URA caveats; unit numbers masked. All caveats are on the <a href="' + esc(deep) + '">live project page</a>.</div>\n')
    if P['im']:
        b = f'/assets/proj/{slug}/'
        h.append(f'<h2>Gallery</h2>\n<div class="gal">')
        h.append(''.join(f'<figure><a href="{b}{f}.jpg"><img src="{b}{f}_t.jpg" alt="{esc(nm)}: {esc(c)}" loading="lazy" width="480" height="270"></a>'
                         f'<figcaption>{esc(c)}<small>{esc(GAL_K.get(k, ""))}</small></figcaption></figure>' for f, c, k, *_ in P["im"]))
        h.append(f'</div><div class="src">Images: {esc(P["cr"])}. Artist’s impressions are not representations of fact.</div>\n')
    site = (P['tabs'] or {}).get('site')
    if site:
        h.append(f'<h2>Site plan</h2>\n<div class="plan"><a href="/assets/proj/{slug}/{site[0]}.jpg"><img src="/assets/proj/{slug}/{site[0]}.jpg" alt="{esc(nm)} site plan" loading="lazy"></a>'
                 f'<div class="src">{esc(site[1])}. The numbered facility list is on the <a href="{esc(deep)}">live project page</a>.</div></div>\n')
    if others:
        h.append('<h2>Other project pages</h2>\n<ul class="near">' + ''.join(
            f'<li><a href="/project/{o["dir"]}/">{esc(title(o["name"]))}</a>' + (f' · D{o["di"]:02d}' if o.get('di') else '') + '</li>' for o in others) + '</ul>\n')
    h.append(f'<div class="foot">Data as of {esc(d8(asof))}: URA caveats (REALIS) lodged to that date; aborted caveats excluded. Project facts from the developer’s sales brochure. '
             'Figures are for information only and are not a valuation. © PropertyAtlas · <a href="/terms.html">Terms</a> · <a href="/privacy.html">Privacy</a></div>\n</main>\n</body>\n</html>\n')
    return ''.join(h)

def index_page(rows, asof):
    canon = f'{SITE}/project/'
    t_ = 'Singapore Condo Project Pages: Caveats, Unit Mix & Brochure Facts | PropertyAtlas'
    desc = f'{len(rows)} Singapore residential projects with URA caveat prices, unit mix and the developer’s brochure facts, updated with each caveat release.'
    ld = [{'@context': 'https://schema.org', '@type': 'CollectionPage', 'name': t_, 'url': canon, 'description': desc}]
    h = [head(t_, desc, canon, None, ld), '<main>\n<div class="crumb"><a href="/">PropertyAtlas</a> › Projects</div>\n',
         '<h1>Project pages</h1>\n<p class="sub">Residential projects with the developer’s brochure on PropertyAtlas: URA caveat prices, unit mix and brochure facts. Each page links to the live project page on the map.</p>\n',
         '<div class="wrap"><table><thead><tr><th>Project</th><th>District</th><th>Type</th><th class="r">Units</th><th class="r">Caveats</th><th class="r">Median psf, 12 months</th></tr></thead><tbody>']
    for r in sorted(rows, key=lambda r: (r['di'] or 99, r['name'])):
        h.append(f'<tr><td><a href="/project/{r["dir"]}/">{esc(title(r["name"]))}</a></td><td>{"D%02d" % r["di"] if r["di"] else ""}</td><td>{esc(r["ptype"])}</td>'
                 f'<td class="r">{r["units"]:,}</td><td class="r">{r["cav"]:,}</td><td class="r">{"S$%s" % format(int(r["psf12"]), ",") if r["psf12"] else "—"}</td></tr>')
    h.append(f'</tbody></table></div>\n<div class="foot">Data as of {esc(d8(asof))}. URA caveats (REALIS); developers’ sales brochures. © PropertyAtlas</div>\n</main>\n</body>\n</html>\n')
    return ''.join(h)

def main():
    a = [x for x in sys.argv[1:] if not x.startswith('--')]; dry = '--dry' in sys.argv
    if not a: sys.exit(__doc__ or 'usage: project_pages.py <stats.csv> [--dry]')
    J = load_js_objects()
    S = {r['project_name']: {k: ('' if v == 'null' else v) for k, v in r.items()} for r in csv.DictReader(open(a[0], encoding='utf-8-sig'))}
    asof = next((r['asof'] for r in S.values() if r.get('asof')), str(datetime.date.today()))
    rows, skipped = [], []
    for k, P in J.items():
        s = S.get(k)
        if not P['dir'] or not s or not s.get('caveats'): skipped.append(k); continue
        rows.append({'name': k, 'dir': P['dir'], 'di': int(float(s['di'])) if s.get('di') else None, 'units': int(float(s['units'])),
                     'cav': int(float(s['caveats'])), 'psf12': num(s.get('psf12')), 'ptype': s.get('ptype') or ''})
    pages = {}
    for r in rows:
        same = [o for o in rows if o['di'] == r['di'] and o['name'] != r['name']]
        rest = sorted([o for o in rows if o['di'] != r['di']], key=lambda o: abs((o['di'] or 99) - (r['di'] or 99)))
        pages[f'project/{r["dir"]}/index.html'] = page(r['name'], J[r['name']], S[r['name']], (same + rest)[:8], asof)
    pages['project/index.html'] = index_page(rows, asof)
    # gates: balance check on every page, before anything is written
    tmp = '/tmp/_pp_gate.html'; bad = 0
    for p, body in pages.items():
        open(tmp, 'w', encoding='utf-8').write(body)
        r = subprocess.run(['node', os.path.join(ROOT, 'tools/html_balance_check.js'), tmp], capture_output=True, text=True)
        if r.returncode or 'CLEAN' not in r.stdout: bad += 1; print('[FAIL]', p, r.stdout[-300:])
        if '\r' in body: bad += 1; print('[FAIL] CR in', p)
    if bad: sys.exit(f'{bad} page(s) failed the gate; nothing written')
    sm_path = os.path.join(ROOT, 'sitemap.xml'); sm = open(sm_path, encoding='utf-8').read()
    keep = [u for u in re.findall(r'<url>[\s\S]*?</url>', sm) if '/project/' not in u]
    proj = [f'<url><loc>{SITE}/project/</loc><lastmod>{asof}</lastmod><changefreq>weekly</changefreq><priority>0.8</priority></url>'] + \
           [f'<url><loc>{SITE}/project/{r["dir"]}/</loc><lastmod>{asof}</lastmod><changefreq>weekly</changefreq><priority>0.7</priority></url>' for r in sorted(rows, key=lambda r: r['dir'])]
    new_sm = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
              ''.join('  ' + u.strip() + '\n' for u in keep[:5]) + ''.join('  ' + u + '\n' for u in proj) +
              ''.join('  ' + u.strip() + '\n' for u in keep[5:]) + '</urlset>\n')
    if not dry:
        for p, body in pages.items():
            fp = os.path.join(ROOT, p); os.makedirs(os.path.dirname(fp), exist_ok=True)
            open(fp, 'w', encoding='utf-8', newline='\n').write(body)
        open(sm_path, 'w', encoding='utf-8', newline='\n').write(new_sm)
    print(f'pages {len(rows)} + index · sitemap urls {len(keep)} kept + {len(proj)} project · skipped (no stats): {skipped}' + (' · DRY' if dry else ''))

if __name__ == '__main__':
    main()
