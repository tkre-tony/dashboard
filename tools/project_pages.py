#!/usr/bin/env python3
# PropertyAtlas — static project pages for search, styled as the app's project page (S471, 7 Dec 2026; v3; v4 S472 C&I; v4.2 S473 month-only pre-Sep 1995 dates;
# v4.3 S473 nearest MRT measured to the nearest station exit, from PA_MRT_EXITS in index.html v9.9.99k;
# v4.4 S480 brochure pages lead with site plan / floor plans / e-brochure; new launches say New Sale Prices, Units Sold;
# v4.5 S480 names with @ keep their capitals (8@BT); a residential project keeps its live slug when a brochure arrives (8@BT stays /project/8-at-bt/); brochure
#      images always load from /assets/proj/<brochure dir>/, which can differ from the slug).
#
#   python3 tools/project_pages.py <stats_batch1.csv> [<stats_batch2.csv> ...] [--dry]
#
# v4 (S472): also takes C&I CSVs (claude/S472_ci_project_seo_stats.sql, column seg = 'ci') -> one page per C&I building,
#     /project/commercial-industrial/ index, seg 'ci' in slugs.json. Residential and C&I CSVs can be given together or
#     apart: a family with no CSV this run keeps its live pages, slugs.json entries and sitemap lines untouched.
#
# v3: a page for EVERY condo / apartment / EC project with 5+ caveats (claude/S471_project_seo_stats_v3.sql,
#     one CSV per batch), not only brochure projects. Brochure projects keep their About, gallery and site plan.
# Reads from the live root index.html (via node): PA_PROJ_DESC, PA_PROJ_GAL, BFX_IC, PA_MRT, PA_SCHOOLS and the app's <style> blocks.
# Writes:
#   project/pa-app.css         the app's own CSS (same classes as the live project page) + a few static-page overrides
#   project/<slug>/index.html  one page per project, in the app's markup
#   project/index.html         index of all project pages, by district
#   project/slugs.json         short names for the app's ?p=<slug> address: {slug: [project_name, seg, district]}
#   sitemap.xml                /project/ URLs replaced in place; every other URL kept as-is
# Every page goes through tools/html_balance_check.js before anything is written. Unit numbers are masked (#ff-XX).
# No app JS: buttons are plain links into the live app (/?p=<slug>[&seg=ec]&go=..), which opens the full page.
import csv, html, json, os, re, subprocess, sys, datetime
csv.field_size_limit(1 << 30)   # v4.1: the C&I cv column holds every caveat of a building

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://propertyatlas.sg'
GA = 'G-Z2Z6HM2P8M'
esc = lambda s: html.escape(str(s if s is not None else ''), quote=True)

def from_app():
    js = r"""
const s=require('fs').readFileSync(process.argv[1],'utf8');
const g=n=>{const k='const '+n+'=';const i=s.indexOf(k);if(i<0)throw new Error('missing '+n);
  const j=s.indexOf('\n};',i)+3;return (new Function('return ('+s.slice(i+k.length,j-1)+');'))();};
const D=g('PA_PROJ_DESC'),G=g('PA_PROJ_GAL'),out={};
for(const k of Object.keys(D)){const x=G[k]||{};
  out[k]={d:D[k].d,specs:D[k].specs||[],src:D[k].src||'',dir:x.dir||null,cr:x.cr||'',im:x.im||[],tabs:x.tabs||{}};}
const bi=s.indexOf('const BFX_IC='), bj=s.indexOf('};',bi)+1;
const ic=(new Function('return ('+s.slice(bi+13,bj)+');'))();
const css=[...s.matchAll(/<style[^>]*>([\s\S]*?)<\/style>/g)].map(m=>m[1]).filter(c=>c.length>100&&c.indexOf('${')<0);
const arr=k=>{const i=s.indexOf(k);if(i<0)throw new Error('missing '+k);const a=s.indexOf('[',i);let d=0,j=a;
  for(;j<s.length;j++){const ch=s[j];if(ch==='[')d++;else if(ch===']'){d--;if(!d)break;}}return JSON.parse(s.slice(a,j+1));};
const mrt=arr('const MRT_ROWS='), sch=arr('var PA_SCHOOLS=');
const ek='const PA_MRT_EXITS=', ei=s.indexOf(ek), ex=ei<0?{}:JSON.parse(s.slice(ei+ek.length, s.indexOf(';',ei)));
process.stdout.write(JSON.stringify({P:out,ic,css,mrt,sch,ex}));"""
    r = subprocess.run(['node', '-e', js, os.path.join(ROOT, 'index.html')], capture_output=True, text=True)
    if r.returncode: sys.exit('FATAL: could not read the app objects from index.html: ' + r.stderr[:300])
    return json.loads(r.stdout)

SMALL = {'AT', 'OF', 'THE', 'AND'}; KEEP = {'PLQ'}
def title(n):
    return ' '.join(x if x in KEEP or '@' in x else (x.lower() if x in SMALL and i else x.capitalize()) for i, x in enumerate(n.split()))
def tc(s): return re.sub(r"\b([A-Z])([A-Z']*)\b", lambda m: m.group(1) + m.group(2).lower(), s or '')

GAL_K = {'ai': 'Artist’s impression', 'ph': 'Photograph in the brochure', 'pl': 'From the brochure'}
TYPE_COLORS = {'Condominium': '#C2185B', 'Apartment': '#E57399', 'Executive Condominium': '#00897B'}
PT_DISP = {'Executive Condominium': 'Exec Condo'}
num = lambda v: None if v in (None, '', 'null') else float(v)
def ival(v): return int(float(v)) if num(v) is not None else 0
def money(v):  # bfMoney
    v = num(v) or 0; a = abs(v); s = '−' if v < 0 else ''
    return s + (f'S${a/1e9:.2f}B' if a >= 1e9 else f'S${a/1e6:.1f}M' if a >= 1e6 else f'S${round(a/1e3):,}K')
def sd(s):  # fmtSD: 07 Mar 2025; v4.2 (S473): a 1st-of-month date before Sep 1995 is month-only in REALIS -> 'Jan 1995'
    if not s: return '—'
    d = datetime.date.fromisoformat(str(s)[:10])
    if d.day == 1 and d < datetime.date(1995, 9, 1): return f'{d:%b %Y}'
    return f'{d.day:02d} {d:%b %Y}'
def seg(ptype): return 'ec' if (ptype or '').lower().startswith('executive') else 'nonlanded'

OVERRIDES = """
/* static project pages (S471): the app's project page, outside the app */
html,body{overflow-x:clip}
.detailfull.pa-static{position:static;display:block;overflow:visible;min-height:calc(100vh - 84px);width:auto;max-width:none}
.pa-static .bf-top{top:84px}
@media(max-width:760px){.detailfull.pa-static{position:static;width:auto}.pa-static .bf-top{top:44px}}
a.bucket,a.lens-tab,a.bf-back,a.bfx-t,.cta-bar a,.pa-mnav-item{text-decoration:none}
a.bfx-t{color:inherit}
.cta-bar a{font:600 13px/1 system-ui,-apple-system,"Segoe UI",sans-serif;border-radius:999px;padding:9px 14px;border:1px solid var(--bdr);background:#fff;color:var(--navy);white-space:nowrap}
.cta-bar a:hover{border-color:var(--navy)}
.cta-bar a.cta-main{background:var(--gold);border-color:var(--gold);color:#fff}
.cta-bar a.cta-bro{border:none;background:none;color:var(--g1);text-decoration:underline;padding:9px 4px}
.pa-static .bf-tb a,.pa-static .bf-note a{color:var(--g1)}
.pa-static .bf-plan img{max-width:100%;height:auto;border:1px solid var(--bdr);border-radius:10px;background:#fff}
.pa-static .pa-asof{font-size:12px;color:var(--mut);margin:26px 0 0;line-height:1.5}
.pa-static .pa-proj{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:8px}
.pa-static .pa-proj a{display:block;background:#fff;border:1px solid var(--bdr);border-radius:10px;padding:10px 12px;color:var(--navy);font-weight:600;text-decoration:none}
.pa-static .pa-proj a small{display:block;color:var(--mut);font-weight:400}
.pa-static .pa-proj a:hover{border-color:var(--gold)}
.pa-static .bf-top{flex-wrap:wrap}
.pa-static .pa-dsum{flex-basis:100%;margin:6px 0 0;font-size:13px;line-height:1.45;color:var(--mut)}
.pa-static .pa-dsum a{color:var(--g1);font-weight:600}
.pa-static .pa-dnav{flex-basis:100%;display:flex;flex-wrap:wrap;gap:6px;padding-top:8px}
.pa-static .pa-dnav a{font:600 12px/1 system-ui,-apple-system,"Segoe UI",sans-serif;padding:5px 8px;border-radius:6px;background:var(--bg2,#f1ece0);color:var(--navy);text-decoration:none}
.pa-static .pa-dnav a:hover{background:var(--gold);color:#fff}
.pa-static .bf-sec[id^="d"]{scroll-margin-top:260px}
@media(max-width:760px){.pa-static .pa-dsum{display:none}.pa-static .pa-dnav{flex-wrap:nowrap;overflow-x:auto;padding-bottom:4px}.pa-static .bf-sec[id^="d"]{scroll-margin-top:250px}}
"""

def gal_a_rules(css):  # duplicate '.bf-gal button' / '.cta-bar button' rules for <a>
    out = []
    for m in re.finditer(r'([^{}]+)\{([^{}]*)\}', css):
        sel = m.group(1).strip()
        if '.bf-gal button' in sel and '@' not in sel:
            out.append(sel.replace('.bf-gal button', '.bf-gal a') + '{' + m.group(2) + '}')
    return '\n'.join(out)

def page_head(t_, desc, canon, image, ld):
    return ('<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        f'<title>{esc(t_)}</title>\n<meta name="description" content="{esc(desc)}">\n'
        '<meta name="robots" content="index,follow,max-image-preview:large">\n'
        f'<link rel="canonical" href="{canon}">\n<meta property="og:type" content="website">\n'
        '<meta property="og:site_name" content="PropertyAtlas">\n'
        f'<meta property="og:title" content="{esc(t_)}">\n<meta property="og:description" content="{esc(desc)}">\n'
        f'<meta property="og:url" content="{canon}">\n' + (f'<meta property="og:image" content="{image}">\n' if image else '') +
        '<meta name="twitter:card" content="summary_large_image">\n'
        '<link rel="icon" href="/favicon.ico" sizes="any">\n<link rel="icon" type="image/svg+xml" href="/favicon.svg">\n'
        '<link rel="apple-touch-icon" href="/images/apple-touch-icon.png">\n'
        '<link rel="stylesheet" href="/project/pa-app.css">\n'
        f'<script async src="https://www.googletagmanager.com/gtag/js?id={GA}"></script>\n'
        f'<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}gtag("js",new Date());gtag("config","{GA}");</script>\n'
        + ''.join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>\n' for x in ld) +
        '</head>\n<body>\n')

def chrome():  # the app's top bar, mobile menu and lens bar, as links
    return ('<div class="topbar">\n  <div class="logo">P</div>\n  <a class="brand" href="/" style="text-decoration:none">Property<i>Atlas</i></a>\n'
        '  <div class="buckets">\n    <a href="/" class="bucket on">Market</a>\n    <a href="/" class="bucket">Entities</a>\n'
        '    <a href="/newsroom/" class="bucket">Newsroom</a>\n    <a href="/listings/" class="bucket">Listings</a>\n  </div>\n'
        '  <div class="pagenav">\n    <a href="/?tour=1" class="pa-tour-link" title="Replay the site tour"><span class="pa-tour-long">Take the tour</span><span class="pa-tour-short">Tour</span></a>\n'
        '    <a href="/project/" title="Every project page: condo, EC, commercial and industrial">Projects</a>\n'
        '    <a href="/terms.html">Terms</a>\n    <a href="/privacy.html">Privacy</a>\n    <a href="/about.html" class="hi">About</a>\n    <a href="/">Sign in</a>\n  </div>\n'
        '  <button class="pa-mnav-btn" id="pa-mnav-btn" type="button" aria-label="Open navigation menu" aria-expanded="false" aria-controls="pa-mnav-drawer"'
        ' onclick="var d=document.getElementById(\'pa-mnav-drawer\'),o=d.hasAttribute(\'hidden\');if(o){d.removeAttribute(\'hidden\');d.classList.add(\'open\');}else{d.setAttribute(\'hidden\',\'\');d.classList.remove(\'open\');}this.setAttribute(\'aria-expanded\',o?\'true\':\'false\');">'
        '<span class="pa-mnav-icon" aria-hidden="true">☰</span><span class="pa-mnav-label">Menu</span><span class="pa-mnav-chev" aria-hidden="true">▾</span></button>\n</div>\n'
        '<div class="pa-mnav-drawer" id="pa-mnav-drawer" hidden>\n  <a href="/" class="pa-mnav-item on">Market</a>\n  <a href="/" class="pa-mnav-item">Entities</a>\n'
        '  <a href="/newsroom/" class="pa-mnav-item">Newsroom</a>\n  <a href="/listings/" class="pa-mnav-item">Listings</a>\n  <div class="pa-mnav-sep"></div>\n'
        '  <a href="/?tour=1" class="pa-mnav-item pa-mnav-sub">Take the tour</a>\n  <a href="/project/" class="pa-mnav-item pa-mnav-sub">Projects</a>\n'
        '  <a href="/about.html" class="pa-mnav-item pa-mnav-sub">About</a>\n'
        '  <a href="/terms.html" class="pa-mnav-item pa-mnav-sub">Terms</a>\n  <a href="/privacy.html" class="pa-mnav-item pa-mnav-sub">Privacy</a>\n'
        '  <a href="/" class="pa-mnav-item pa-mnav-sub">Sign in</a>\n</div>\n'
        '<div class="lensbar">\n  <a class="lens-tab on" href="/">Latest caveats</a>\n  <a class="lens-tab" href="/">Directory</a>\n'
        '  <a class="lens-tab" href="/">Market pulse</a>\n  <a class="lens-tab" href="/">Market analysis</a>\n'
        '  <a class="lens-tab" href="/?rec=1">Records<span class="lens-new">NEW</span></a>\n  <a class="lens-tab" href="/?dw=1">Deal Watch<span class="lens-new">NEW</span></a>\n  <div class="spacer"></div>\n</div>\n')

GAL_JS = ('<script>function galScroll(b,d){var e=b.parentNode.querySelector(".bf-gal");'
          'if(e)e.scrollBy({left:d*e.clientWidth*0.8,behavior:"smooth"});}</script>\n')

import math
def dist_m(a, b, c, d):  # bfDistM
    R = 6371000; r = math.pi / 180; x = (c - a) * r; y = (d - b) * r
    h = math.sin(x / 2) ** 2 + math.cos(a * r) * math.cos(c * r) * math.sin(y / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))
def mrt_d(la, ln, r):  # bfMrtNear (v9.9.99k): distance to the station's nearest exit; r[4] = [[exit, lng, lat], ...]
    m, ex = dist_m(la, ln, r[2], r[1]), None
    for e in (r[4] if len(r) > 4 else []):
        d = dist_m(la, ln, e[2], e[1])
        if ex is None or d < m: m, ex = d, e[0]
    return m, ex
def fmt_m(m): return f'{round(m / 10) * 10:,.0f} m' if m < 1000 else f'{m / 1000:.1f} km'   # bfFmtM

def slugify(n):
    s = (n or '').lower().replace('&', ' and ').replace('@', ' at ').replace("'", '').replace('’', '')
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-') or 'project'

def page(R, P, others, asof, IC, MRT, SCH):
    """R = stats row (+ slug, di, seg); P = brochure object or None."""
    name = R['project_name']; S = R; slug = R['slug']; di = R['di']
    nm = title(name); canon = f'{SITE}/project/{slug}/'; bro = P is not None
    adir = (P.get('dir') or slug) if P else slug   # v4.5: brochure images live under the brochure's dir
    cav = ival(S.get('caveats'))
    units = ival(S.get('bro_units')) if bro and ival(S.get('bro_units')) else ival(S.get('ut'))
    ptype = S.get('ptype') or 'Condominium'; hcol = TYPE_COLORS.get(ptype, '#888888')
    mix = json.loads(S['mix']) if bro and S.get('mix') else []
    yrs = json.loads(S['yrs']) if S.get('yrs') else []
    lat = json.loads(S['latest']) if S.get('latest') else []
    hi = json.loads(S['hi']) if S.get('hi') else None; lo = json.loads(S['lo']) if S.get('lo') else None
    los = [m['lo'] for m in mix if m.get('lo')]; his = [m['hi'] for m in mix if m.get('hi')]
    sts = []
    for x in (S.get('addrs') or '').split(' · '):
        st = tc(re.sub(r'^[0-9]+[A-Z]?(\s*[,/&-]\s*[0-9]+[A-Z]?)*\s+', '', x.strip()))
        if st and st not in sts: sts.append(st)
    blocks = sorted({b for b in (re.match(r'^(\d+[A-Z]?)\s', x.strip()) for x in (S.get('addrs') or '').split(' · ')) if b for b in [b.group(1)]},
                    key=lambda b: (int(re.sub(r'\D', '', b) or 0), b))
    deep = '/?p=' + slug + ('&seg=ec' if R['seg'] == 'ec' else '')   # v3: the app's short address (v9.9.99d)
    dg = lambda go: deep + f'&go={go}'
    img = f'{SITE}/assets/proj/{adir}/{P["im"][0][0]}.jpg' if bro and P['im'] else None
    psf12 = num(S.get('psf12')); n12 = ival(S.get('n12'))
    street = ' / '.join(sts[:2])
    ptl = PT_DISP.get(ptype, ptype)
    # v4.4 (S480, Tony 12 Dec 2026): people search "<project> site plan / floor plan / brochure / e-brochure", so brochure pages lead with
    #   those words; a new launch with no resales yet says "New Sale Prices, Units Sold" instead of "Resale Gains".
    has_site = bool(bro and (P.get('tabs') or {}).get('site'))
    new_only = bool(cav) and ival(S.get('n_resale')) == 0 and ival(S.get('n_new')) == cav
    dpart = (f' (D{di:02d})' if R['name_n'] > 1 and di else '')
    if bro:
        t_ = f'{nm} ' + ('Site Plan, Floor Plans' if has_site else 'Floor Plans') + ' & E-Brochure Unit Mix | PropertyAtlas'
    elif new_only:
        t_ = f'{nm}{dpart}: {cav:,} New Sale Prices, Units Sold & Psf | PropertyAtlas'
    else:
        t_ = f'{nm}{dpart}: {cav:,} Caveat Prices, Resale Gains & Psf | PropertyAtlas'
    if bro:
        desc = (f'{nm} ' + ('site plan, floor plans' if has_site else 'floor plans') + ' and unit mix from the developer’s e-brochure, with every URA caveat price. ' +
                (f'{units:,}-unit ' if units else '') + f'{ptype.lower()}, {street}' + (f' (D{di:02d})' if di else '') + f'. {cav:,} caveats since {sd(S.get("first_sale"))}' +
                (f'; median S${psf12:,.0f} psf in the last 12 months' if psf12 else '') + '.')
    else:
        desc = (f'{nm}, {street}' + (f' (D{di:02d})' if di else '') + ': ' + (f'{units:,}-unit ' if units else '') + f'{ptype.lower()}. {cav:,} caveats since {sd(S.get("first_sale"))}' +
                (f'; median S${psf12:,.0f} psf in the last 12 months' if psf12 else '') +
                ('. Developer sales by month, prices and psf.' if new_only else '. Price history, highest and lowest psf, latest caveats.'))
    if len(desc) > 165: desc = desc[:162].rsplit(' ', 1)[0] + '…'
    ldp = {'@context': 'https://schema.org', '@type': 'ApartmentComplex', 'name': nm, 'url': canon,
           'address': {'@type': 'PostalAddress', 'streetAddress': street, 'addressLocality': 'Singapore', 'addressCountry': 'SG'}}
    if bro: ldp['description'] = P['d'][:500]
    if units: ldp['numberOfAccommodationUnits'] = units
    if num(S.get('lat')) and num(S.get('lng')): ldp['geo'] = {'@type': 'GeoCoordinates', 'latitude': num(S['lat']), 'longitude': num(S['lng'])}
    if img: ldp['image'] = img
    ld = [ldp, {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
              {'@type': 'ListItem', 'position': 1, 'name': 'PropertyAtlas', 'item': SITE + '/'},
              {'@type': 'ListItem', 'position': 2, 'name': 'Projects', 'item': SITE + '/project/'},
              {'@type': 'ListItem', 'position': 3, 'name': nm, 'item': canon}]}]
    H = [page_head(t_, desc, canon, img, ld), chrome(), '<div class="detailfull show pa-static">\n']
    badges = (f'<span class="badge" style="background:{hcol}22;color:{hcol}">{esc(ptype)}</span>' +
              (f'<span class="badge">{esc(tc(S["region"]))}</span>' if S.get('region') else '') +
              (f'<span class="badge">{esc(tc(S["parea"]))}</span>' if S.get('parea') else '') +
              (f'<span class="badge dist">D{di}</span>' if di else ''))
    H.append(f'<div class="bf-top"><a class="bf-back" href="/">‹ Back to map</a>\n    <div class="bf-title"><h1 style="margin:0;font-family:var(--serif);font-size:20px;line-height:1.1">{esc(name)}</h1>\n'
             f'      <div class="badges">{badges}</div>\n    </div><div class="cta-bar"><a class="cta-main" href="{esc(dg("value"))}">What’s my unit worth?</a>'
             f'<a href="{esc(dg("sell"))}">Sell</a><a href="{esc(dg("buy"))}">Buy</a><a href="{esc(dg("lease"))}">Lease</a>'
             f'<a class="cta-bro" href="{esc(deep)}">Open the live project page</a></div></div>\n<div class="bf-body">\n')
    if bro:
        sp = ''.join(f'<span><b>{esc(a)}</b>{esc(b)}</span>' for a, b in P['specs'])
        H.append(f'<div class="bf-sec bf-about"><div class="bf-h">About this project <span class="bf-cnt">PropertyAtlas summary · facts from the {esc(P["src"])}</span></div>'
                 f'<p class="bf-about-p">{esc(P["d"])}</p>' + (f'<div class="bf-specs">{sp}</div>' if sp else '') + '</div>\n')
        if P['im']:
            b = f'/assets/proj/{adir}/'; sl = len(P['im']) > 5
            H.append(f'<div class="bf-sec"><div class="bf-h">Gallery <span class="bf-cnt">{len(P["im"])} images · courtesy of the developer</span></div><div class="bf-galw">' +
                     ('<button type="button" class="bf-gal-ar l" aria-label="Previous images" onclick="galScroll(this,-1)">‹</button>'
                      '<button type="button" class="bf-gal-ar r" aria-label="More images" onclick="galScroll(this,1)">›</button>' if sl else '') +
                     f'<div class="bf-gal{" sl" if sl else ""}">' +
                     ''.join(f'<a class="{"pl" if x[2] == "pl" else ""}" href="{b}{x[0]}.jpg" aria-label="{esc(x[1])}"><img src="{b}{x[0]}_t.jpg" alt="{esc(nm)}: {esc(x[1])}" loading="lazy" decoding="async"'
                             + (f' style="object-position:{esc(x[3])}"' if len(x) > 3 and x[3] else '') +
                             f'/><span class="cap">{esc(x[1])}<small>{GAL_K.get(x[2], "")}</small></span></a>' for x in P['im']) +
                     f'</div></div><p class="bf-gal-cr">Images: {esc(P["cr"])}. Artist’s impressions are not representations of fact.</p></div>\n')
    # Good to know (bfGoodHTML)
    T = []
    def gk(ok, big, lbl, tip):
        T.append(f'<div class="gk{" ok" if ok is True else " no" if ok is False else ""}" title="{esc(tip)}"><b><span class="gk-i" aria-hidden="true">'
                 f'{"✓" if ok is True else "✕" if ok is False else "•"}</span>{big}</b><small>{esc(lbl)}</small></div>')
    la, ln = num(S.get('lat')), num(S.get('lng')); near_mrt = None
    if la and ln:
        ms = sorted(((*mrt_d(la, ln, r), r) for r in MRT), key=lambda x: x[0])
        if ms and ms[0][0] <= 5000:
            m, ex, r = ms[0]; near_mrt = (r[0], m, ex)
            gk(m <= 1000, '&lt; 500 m' if m <= 500 else '&lt; 1 km' if m <= 1000 else fmt_m(m), f'{r[0]} MRT' + (f' · Exit {ex}' if ex else ''),
               f'Straight-line distance from the project centre to the nearest exit of {r[0]} MRT' + (f' (Exit {ex})' if ex else '') + f', {r[3]}: {fmt_m(m)}. Walking distance is longer.')
        else:
            gk(False, '&gt; 5 km', 'No MRT nearby', 'No MRT or LRT station within 5 km (straight line).')
        ps = [x for x in SCH if 'P' in (x[1] or '') and dist_m(la, ln, x[3], x[2]) <= 1000]
        gk(bool(ps), str(len(ps)) if ps else 'None', 'Primary school' + ('' if len(ps) == 1 else 's') + ' within 1 km',
           ('Within 1 km of the project centre (straight line): ' + ', '.join(x[0] for x in ps) + '. P1 registration measures from each home address, so check the school’s own list.')
           if ps else 'No MOE primary school within 1 km of the project centre (straight line).')
    if units:
        gk(None, 'Mega' if units >= 1000 else 'Large' if units >= 500 else 'Mid-sized' if units >= 100 else 'Boutique', f'{units:,} units',
           'Total units: 1,000+ mega, 500–999 large, 100–499 mid-sized, under 100 boutique.')
    cd = S.get('cd') or ''; ym = re.search(r'(19|20)\d{2}', cd); today = datetime.date.fromisoformat(str(asof)[:10])
    if ym:
        yr = int(ym.group(0)); full = re.match(r'^\d{4}-\d{2}-\d{2}', cd)
        dt = datetime.date.fromisoformat(cd[:10]) if full else datetime.date(yr, 12, 31)
        if dt > today: gk(True, 'New', f'Completes {yr}', f'Expected completion {sd(cd[:10]) if full else cd} (URA REALIS project directory).')
        else:
            age = int((today - dt).days / 365.25)
            gk(age < 10, '&lt; 1 yr' if age < 1 else '&lt; 5 yrs' if age < 5 else '&lt; 10 yrs' if age < 10 else f'{age} yrs', f'Since completion ({yr})',
               f'Completed {sd(cd[:10]) if full else cd} (URA REALIS project directory).')
    elif cav and ival(S.get('n_new')) == cav:
        gk(True, 'New launch', f'All {cav:,} caveats are New Sale', 'Every caveat so far is a developer sale; the URA directory has no completion date yet.')
    else:
        m = re.search(r'from\s+(?:\d{1,2}/\d{1,2}/)?((?:19|20)\d{2})', S.get('tenure') or '', re.I)
        if m: gk(None, m.group(1), 'Lease start', f'The lease began in {m.group(1)}; completion date not in the URA directory.')
    gk(None, f'{n12:,}', 'Caveat' + ('' if n12 == 1 else 's') + ' in the last 12 months', 'URA caveats lodged in the last 12 months.')
    npr, ng = ival(S.get('n_pairs')), ival(S.get('n_gain'))
    if npr >= 5:
        pc = round(ng / npr * 100)
        gk(pc >= 50, f'{pc}%', f'Resales at a gain · {npr:,}', f'{ng:,} of {npr:,} resales sold above the same unit’s previous caveat price (price only, before costs and stamp duties).')
    if len(T) >= 2:
        H.append('<div class="bf-sec"><div class="bf-h">Good to know <span class="bf-cnt">PropertyAtlas, from URA caveats, LTA stations and MOE schools · hover for details</span></div>'
                 f'<div class="bf-gk">{"".join(T)}</div></div>\n')
    # Explore this project (bfExploreHTML)
    X = []
    def tile(ic, ttl, d, n='', hot=False, go=''):
        X.append(f'<a class="bfx-t{" hot" if hot else ""}" href="{esc(dg(go) if go else deep)}">{IC[ic]}<span><b>{ttl}</b><small>{d}</small>' + (f'<i>{n}</i>' if n else '') + '</span></a>')
    r12, r36, nres = ival(S.get('n_resale12')), ival(S.get('n_resale36')), ival(S.get('n_resale'))
    if r36 >= 5: tile('est', 'What’s my unit worth?', 'Instant estimate from resales in this project', f'{r12} resale{"" if r12 == 1 else "s"} in 12 months' if r12 else f'{r36} resales in 3 years', True, 'value')
    else: tile('est', 'What’s my unit worth?', (f'Only {nres} resale{"" if nres == 1 else "s"}' if nres else 'No resales yet') + ', so no PA estimate yet. We need at least 5. Talk to us instead', '', False, 'value')
    tile('dist', 'Distribution Chart', 'Every unit, floor by floor, and which have sold', go='dist')
    tabs = (P or {}).get('tabs') or {}
    if tabs.get('site') or tabs.get('dchart'):
        tile('plan', 'Site Plan &amp; Floor Plans' if tabs.get('site') else 'Floor Plans', 'Tap a stack to open its floor plan', go='site' if tabs.get('site') else '')
    if ival(S.get('n_new')): tile('dev', 'Developer Sales', 'Units sold each month and the median psf', go='dev')
    tile('ppr', 'Prices &amp; Peers', 'By bedroom and size, against the district and the nearest projects', go='ppr')
    tile('cav', 'Every Caveat', 'Each sale with price, psf and gain or loss', f'{cav:,} caveat{"" if cav == 1 else "s"}' + (f' · {nres:,} resales' if nres else ''), go='cav')
    if la and ln: tile('loc', 'Location', 'On the map, with MRT stations and schools nearby', go='loc')
    H.append(f'<div class="bf-sec"><div class="bf-h">Explore this project</div><div class="bfx">{"".join(X)}</div></div>\n')
    # Overview (bfOverviewHTML)
    O = []
    def ov(k, v):
        if v not in (None, ''): O.append(f'<div><span class="k">{k}</span><span class="v">{v}</span></div>')
    ov('Street', esc(' · '.join(sts[:2])) + (f' <small>+{len(sts) - 2}</small>' if len(sts) > 2 else ''))
    if bro:
        dev = re.split(r' sales brochure', P['src'])[0].strip() if 'sales brochure' in P['src'] else ''
        ov('Developer', esc(dev))
    ov('Property type', esc(ptl))
    if units: ov('Total units', f'{units:,} <small>{"with floor plans in the brochure" if bro and ival(S.get("bro_units")) else "URA REALIS project directory"}</small>')
    ov('Tenure', esc(S.get('tenure')))
    if cd: ov('Completion', esc(sd(cd[:10]) if re.match(r'^\d{4}-\d{2}-\d{2}', cd) else cd))
    ov('Unit sizes', f'{min(los):,} – {max(his):,} sqft' if los else None)
    if near_mrt: ov('Nearest MRT', f'{esc(near_mrt[0])}' + (f' Exit {esc(near_mrt[2])}' if near_mrt[2] else '') + f' <small>{fmt_m(near_mrt[1])} straight line to the nearest exit</small>')
    ov('Postal sector', esc(S.get('psector')))
    if cav: ov('Caveats', f'{cav:,} <small>{sd(S.get("first_sale"))} – {sd(S.get("last_sale"))}</small>')
    sale = [(ival(S.get('n_new')), 'New Sale'), (ival(S.get('n_sub')), 'Sub Sale'), (nres, 'Resale')]
    ov('Caveats by sale type', ' · '.join(f'{n:,} {l}' for n, l in sale if n))
    if psf12: ov('Median psf, last 12 months', f'S${psf12:,.0f} <small>{n12:,} caveat{"" if n12 == 1 else "s"}</small>')
    nos = len(blocks) > 1
    def where(c):
        a = c['a']; u = re.search(r'#\S+', a); b = re.match(r'^(\d+[A-Z]?)\s', a)
        return (f'Blk {b.group(1)} ' if nos and b else '') + (u.group(0) if u else tc(a))
    if hi and lo and cav > 1:
        ov('Highest psf', f'S${hi["psf"]:,.0f} <small>{esc(where(hi))} · {(hi["sf"] or 0):,.0f} sqft · {sd(hi["d"])}</small>')
        ov('Lowest psf', f'S${lo["psf"]:,.0f} <small>{esc(where(lo))} · {(lo["sf"] or 0):,.0f} sqft · {sd(lo["d"])}</small>')
    H.append('<div class="bf-sec"><div class="bf-h">Overview <span class="bf-cnt">' + ('From URA caveats and the developer’s sales brochure' if bro else 'From URA caveats and the URA REALIS project directory') + '</span></div>'
             f'<div class="bf-ov">{"".join(O)}</div></div>\n')
    K = [(money(S.get('total_value')), 'Total transacted'), (f'{cav:,}', 'Caveats'), (sd(S.get('first_sale')), 'First caveat'), (sd(S.get('last_sale')), 'Latest caveat')]
    K.append((f'{nres:,}', 'Resale caveats') if nres else ('—', 'No resales yet'))
    if npr >= 5: K.append((f'{round(ng / npr * 100)}%', 'Resales at a gain'))
    H.append('<div class="bf-sec"><div class="bf-h">Transaction stats <span class="bf-cnt">URA caveats · price only, before costs and stamp duties</span></div>'
             f'<div class="bf-kpi">{"".join(f"<div><b>{a}</b><small>{b}</small></div>" for a, b in K)}</div></div>\n')
    boxes = []
    if mix and units:
        rows = ''.join(f'<tr><td>{esc(m["t"])}</td><td class="n">{m["n"]:,}</td><td class="n">{100 * m["n"] / units:.1f}%</td><td class="n">'
                       + ('—' if not m.get('lo') else (f'{m["lo"]:,.0f}' if m['lo'] == m['hi'] else f'{m["lo"]:,.0f} – {m["hi"]:,.0f}')) + '</td></tr>' for m in mix)
        boxes.append(f'<div class="bf-box"><h4>{esc(nm)} unit mix <span style="font-weight:400;color:var(--mut)">· from the developer’s e-brochure</span></h4>'
                     '<table class="bf-tb"><thead><tr><th>Type</th>'
                     f'<th class="n">Units</th><th class="n">Share</th><th class="n">Size (sq ft)</th></tr></thead><tbody>{rows}</tbody></table></div>')
    if yrs:
        rows = ''.join(f'<tr><td>{y["y"]}</td><td class="n">{y["n"]:,}</td><td class="n">S${(y["m"] or 0):,.0f}</td></tr>' for y in yrs)
        boxes.append('<div class="bf-box"><h4>Median psf by year <span style="font-weight:400;color:var(--mut)">· URA caveats</span></h4><table class="bf-tb"><thead><tr><th>Year</th>'
                     f'<th class="n">Caveats</th><th class="n">Median psf</th></tr></thead><tbody>{rows}</tbody></table></div>')
    if boxes:
        H.append(f'<div class="bf-sec"><div class="bf-h">{"Units and prices" if mix else "Prices by year"} <span class="bf-cnt">{"brochure unit mix · " if mix else ""}URA caveats</span></div><div class="{"bf-two" if len(boxes) > 1 else ""}">{"".join(boxes)}</div></div>\n')
    if lat:
        col = hcol
        rows = ''.join(f'<tr><td class="mono nowrap">{sd(c["d"])}</td><td class="mono">{"D" + str(di) if di else "—"}</td><td class="proj">{esc(name)}</td>'
                       f'<td class="addr">{esc(c["a"])}</td><td class="sub">{esc(c["s"])}</td><td><span class="tpill" style="background:{col}22;color:{col}">{esc(ptl)}</span></td>'
                       f'<td class="mono num">S${(c["p"] or 0):,.0f}</td><td class="mono num">{(c["sf"] or 0):,.0f}</td><td class="mono num">S${(c["psf"] or 0):,.0f}</td></tr>' for c in lat)
        H.append(f'<div class="bf-sec"><div class="bf-h">Latest caveats <span class="bf-cnt">{len(lat)} of {cav:,} · unit numbers masked · <a href="{esc(dg("cav"))}">all caveats on the live page</a></span></div>'
                 '<div class="bf-tablewrap"><table class="mptbl"><thead><tr><th>Date</th><th>Dist.</th><th>Project</th><th>Address</th><th>Sale Type</th><th>Type</th>'
                 f'<th class="num">Price</th><th class="num">Area</th><th class="num">PSF</th></tr></thead><tbody>{rows}</tbody></table></div></div>\n')
    site = tabs.get('site')
    if bro and site:
        H.append(f'<div class="bf-sec"><h2 class="bf-h">{esc(nm)} site plan <span class="bf-cnt">From the developer’s e-brochure · {esc(P["cr"])}</span></h2>'
                 f'<figure class="bf-plan" style="margin:0"><a href="/assets/proj/{adir}/{site[0]}.jpg"><img src="/assets/proj/{adir}/{site[0]}.jpg" alt="{esc(nm)} site plan" loading="lazy"></a>'
                 f'<figcaption>{esc(site[1])} · the numbered facilities and tappable stacks are on the <a href="{esc(dg("site"))}">live project page</a></figcaption></figure></div>\n')
    if bro:   # v4.4: floor plans and the brochure's unit distribution chart, each under a "<project> ..." heading
        H.append(f'<div class="bf-sec"><h2 class="bf-h">{esc(nm)} floor plans <span class="bf-cnt">From the developer’s e-brochure</span></h2>'
                 f'<p class="bf-about-p">The floor plan of every unit type in {esc(nm)}, cropped from the developer’s e-brochure, is on the live project page: '
                 f'tap a unit in the <a href="{esc(dg("dist"))}">Distribution Chart</a>' + (f' or a stack on the <a href="{esc(dg("site"))}">site plan</a>' if site else '') +
                 '. Floor plans are free for signed-in members.</p></div>\n')
        dch = tabs.get('dchart')
        if dch:
            H.append(f'<div class="bf-sec"><h2 class="bf-h">{esc(nm)} unit distribution chart <span class="bf-cnt">From the developer’s e-brochure</span></h2>'
                     f'<figure class="bf-plan" style="margin:0"><a href="/assets/proj/{adir}/{dch[0]}.jpg"><img src="/assets/proj/{adir}/{dch[0]}.jpg" alt="{esc(nm)} unit distribution chart" loading="lazy"></a>'
                     f'<figcaption>{esc(dch[1])} · tap any unit on the <a href="{esc(dg("dist"))}">live project page</a> to open its floor plan</figcaption></figure></div>\n')
    if others:
        H.append('<div class="bf-sec"><div class="bf-h">Nearby project pages <span class="bf-cnt"><a href="/project/">all projects</a></span></div><div class="pa-proj">' +
                 ''.join(f'<a href="/project/{o["slug"]}/">{esc(title(o["project_name"]))}<small>' + (f'D{o["di"]:02d} · ' if o.get('di') else '') +
                         (f'{o["units"]:,} units' if o['units'] else f'{o["cav"]:,} caveats') + '</small></a>' for o in others) + '</div></div>\n')
    H.append(f'<p class="pa-asof">Data as of {sd(asof)}: URA caveats lodged to that date, aborted caveats excluded' +
             ('; project facts from the developer’s sales brochure' if bro else '; total units and completion from the URA REALIS project directory') +
             '. Figures are for information only and are not a valuation. © PropertyAtlas</p>\n</div>\n</div>\n' + (GAL_JS if bro and P['im'] and len(P['im']) > 5 else '') + '</body>\n</html>\n')
    return ''.join(H)

def index_page(rows, asof):
    canon = f'{SITE}/project/'
    t_ = 'Singapore Condo, Apartment & EC Project Pages: Caveat Prices & Resale Gains | PropertyAtlas'
    desc = f'{len(rows):,} Singapore condo, apartment and EC projects with URA caveat prices, resale gains and price history, updated with each caveat release.'
    ld = [{'@context': 'https://schema.org', '@type': 'CollectionPage', 'name': t_, 'url': canon, 'description': desc}]
    by = {}
    for r in sorted(rows, key=lambda r: (r['di'] or 99, r['project_name'])): by.setdefault(r['di'] or 0, []).append(r)
    secs = ''.join(f'<div class="bf-sec"><div class="bf-h">{"District " + str(d) if d else "District not stated"} <span class="bf-cnt">{len(v):,} project{"" if len(v) == 1 else "s"}</span></div><div class="pa-proj">' +
                   ''.join(f'<a href="/project/{r["slug"]}/">{esc(title(r["project_name"]))}<small>{esc(PT_DISP.get(r["ptype"], r["ptype"]))} · {r["cav"]:,} caveats'
                           + (f' · S${int(r["psf12"]):,} psf' if r['psf12'] else '') + '</small></a>' for r in v) + '</div></div>\n' for d, v in by.items())
    nav = ''.join(f'<a href="#d{d}">D{d}</a>' for d in by if d)
    secs = re.sub(r'<div class="bf-sec"><div class="bf-h">District (\d+) ', r'<div class="bf-sec" id="d\1"><div class="bf-h">District \1 ', secs)
    return (page_head(t_, desc, canon, None, ld) + chrome() + '<div class="detailfull show pa-static">\n'
            '<div class="bf-top"><a class="bf-back" href="/">‹ Back to map</a><div class="bf-title"><h1 style="margin:0;font-family:var(--serif);font-size:20px;line-height:1.1">Project pages</h1>'
            f'<div class="badges"><span class="badge">{len(rows):,} projects</span><span class="badge">Condo · Apartment · EC</span></div></div>'
            + RES_SUM + f'<div class="pa-dnav">{nav}</div></div>\n<div class="bf-body">\n'
            '<div class="bf-sec bf-about"><div class="bf-h">About these pages</div><p class="bf-about-p">Every Singapore condominium, apartment and executive condominium project with five or more URA caveats on PropertyAtlas: '
            'caveat prices, resale gains, price history and the nearest MRT. Projects with the developer’s sales brochure also carry the unit mix, gallery and brochure facts. '
            'Each page links to the live project page on the map, with every caveat and the distribution chart.</p>' + CI_LINK + '</div>\n' + secs +
            f'<p class="pa-asof">Data as of {sd(asof)}. URA caveats; URA REALIS project directory; developers’ sales brochures. © PropertyAtlas</p>\n</div>\n</div>\n</body>\n</html>\n')


# ---------------------------------------------------------------------------------------------------------------
# v4 (S472): C&I building pages — claude/S472_ci_project_seo_stats.sql (rows carry seg = 'ci')
# ---------------------------------------------------------------------------------------------------------------
CI_DISP = {'Multiple-user Factory': 'Multi-User Factory', 'Single-user Factory': 'Single-User Factory', 'Shop House': 'Shophouse'}
CI_COLORS = {'Office': '#0000CD', 'Retail': '#0000CD', 'Shophouse': '#B5683E'}   # every industrial type: #7030A0 (app TYPE_COLORS)
CI_NOUN = {'Office': 'office', 'Retail': 'retail', 'Multi-User Factory': 'multiple-user factory', 'Single-User Factory': 'single-user factory',
           'Warehouse': 'warehouse', 'Business Park': 'business park', 'Shophouse': 'shophouse'}
CI_INDEX = 'commercial-industrial'          # /project/commercial-industrial/ (reserved: never a building slug)
def ci_t(t): return CI_DISP.get(t, t or '—')
def ci_col(t): t = ci_t(t); return CI_COLORS.get(t, '#7030A0')
def ci_kind(t): t = ci_t(t); return 'commercial' if t in ('Office', 'Retail', 'Shophouse') else 'industrial'
CI_UP = {'AMK', 'ICB', 'UIC', 'UOB', 'CSI', 'AZ', 'II', 'III', 'IV', 'UB', 'YS'}
def ptitle(x):  # the app's pinsTitle() (v9.9.99h): People's not People'S; GB, GSH, KB, AMK, II in capitals
    s = str(x or '').lower()
    def f(m):
        w, i = m.group(0), m.start()
        if i and s[i - 1] == "'" and len(w) == 1: return w
        if w.upper() in CI_UP or (2 <= len(w) <= 4 and not re.search('[aeiouy]', w)): return w.upper()
        return w[:1].upper() + w[1:]
    return re.sub(r'[^\W\d_]+', f, s)
def lease(tenure, today):
    """-> (label, end_year or None, years_left or None, freehold?)"""
    t = (tenure or '').strip()
    if not t: return ('', None, None, False)
    if re.match(r'freehold', t, re.I): return ('Freehold', None, None, True)
    m = re.match(r'(\d+)\s*yrs?\s*(?:lease\s*)?from\s*(?:(\d{1,2})/(\d{1,2})/)?(\d{4})', t, re.I)
    if not m: return (t, None, None, False)
    term, y = int(m.group(1)), int(m.group(4))
    if term >= 900: return (t, None, None, True)
    end = y + term; left = end - today.year - (1 if m.group(2) and (int(m.group(3)), int(m.group(2))) < (today.month, today.day) else 0)   # whole years left, as the app counts
    return (t, end, max(left, 0), False)
def ci_where(c, nos=False):
    a = c.get('a') or ''; u = ival(c.get('u'))
    return re.sub(r'#(\w+)-Xx\b', r'#\1-XX', tc(a)) + (f' ({u} units)' if u > 1 else '')
def qd(s):  # '2026Q3' -> '3Q 2026'; a date -> 'as at 30 Sep 2026'
    m = re.fullmatch(r'(\d{4})\s*-?Q([1-4])', str(s or '').strip(), re.I)
    if m: return f'{m.group(2)}Q {m.group(1)}'
    try: return 'as at ' + sd(s)
    except Exception: return str(s or '')
def ym(s):  # '2026-10-01' -> 'Oct 2026'
    try: d = datetime.date.fromisoformat(str(s)[:10]); return f'{d:%b %Y}'
    except Exception: return str(s or '')

def page_ci(R, others, asof, IC, MRT):
    name = R['project_name']; S = R; slug = R['slug']; di = R['di']
    nm = ptitle(name); canon = f'{SITE}/project/{slug}/'
    today = datetime.date.fromisoformat(str(asof)[:10])
    cav = R['cav']; pt = ci_t(S.get('ptype')); hcol = ci_col(pt); kind = ci_kind(pt)
    ns, nl, nmu = ival(S.get('n_strata')), ival(S.get('n_land')), ival(S.get('n_multi'))
    strata = ns >= nl
    yrs = json.loads(S['yrs']) if S.get('yrs') else []
    lat = json.loads(S['latest']) if S.get('latest') else []
    hi = json.loads(S['hi']) if S.get('hi') else None; lo = json.loads(S['lo']) if S.get('lo') else None
    qhi = json.loads(S['qhi']) if S.get('qhi') else None
    street = tc(S.get('street') or '') or tc(re.sub(r'^[0-9]+[A-Z]?(\s*[,/&-]\s*[0-9]+[A-Z]?)*\s+', '', (S.get('addrs') or '').split(' · ')[0]))
    sts = []
    for x in (S.get('addrs') or '').split(' · '):
        st = tc(re.sub(r'^[0-9]+[A-Z]?(\s*[,/&-]\s*[0-9]+[A-Z]?)*\s+', '', x.strip()))
        if st and st not in sts: sts.append(st)
    if street and street not in sts: sts.insert(0, street)
    deep = '/?p=' + slug + '&seg=ci'; dg = lambda go: deep + f'&go={go}'
    psf12, n12, npsf12 = num(S.get('psf12')), ival(S.get('n12')), ival(S.get('n_psf12'))
    psf36, lpsf = num(S.get('psf36')), num(S.get('land_psf'))
    ten, end, left, fh = lease(S.get('tenure'), today)
    lots = ival(S.get('lots')); gm = S.get('gm_rating') or ''
    noun = CI_NOUN.get(pt, pt.lower())
    where = (tc(S['parea']) + ', ' if S.get('parea') else '') + (f'D{di:02d}' if di else 'Singapore')
    # title ~60 chars: name first, then the searched words
    t_ = f'{nm}' + (f' (D{di:02d})' if R['name_n'] > 1 and di else '') + f': {pt} Caveat Prices, Psf & Resale Gains | PropertyAtlas'
    desc = (f'{nm}, {street} ({where}): ' + ('strata ' if strata else 'whole-building ') + f'{noun}' +
            (', freehold' if fh else f', {left} yrs left on the lease' if left is not None else '') +
            f'. {cav:,} URA caveats since {ym(S.get("first_sale"))}' +
            (f'; median S${psf12:,.0f} psf in the last 12 months' if psf12 and npsf12 >= 3 else '') + '. Latest caveats, highest and lowest psf, resale gains.')
    if len(desc) > 165: desc = desc[:162].rsplit(' ', 1)[0] + '…'
    ldp = {'@context': 'https://schema.org', '@type': 'Place', 'name': nm, 'url': canon, 'description': desc,
           'address': {'@type': 'PostalAddress', 'streetAddress': street, 'addressLocality': 'Singapore', 'addressCountry': 'SG'}}
    if S.get('postal'): ldp['address']['postalCode'] = S['postal']
    la, ln = num(S.get('lat')), num(S.get('lng'))
    if la and ln: ldp['geo'] = {'@type': 'GeoCoordinates', 'latitude': la, 'longitude': ln}
    ld = [ldp, {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
              {'@type': 'ListItem', 'position': 1, 'name': 'PropertyAtlas', 'item': SITE + '/'},
              {'@type': 'ListItem', 'position': 2, 'name': 'Commercial & industrial', 'item': f'{SITE}/project/{CI_INDEX}/'},
              {'@type': 'ListItem', 'position': 3, 'name': nm, 'item': canon}]}]
    H = [page_head(t_, desc, canon, None, ld), chrome(), '<div class="detailfull show pa-static">\n']
    badges = (f'<span class="badge" style="background:{hcol}22;color:{hcol}">{esc(pt)}</span>' +
              (f'<span class="badge">{esc(tc(S["region"]).replace(" Region", ""))}</span>' if S.get('region') else '') +
              (f'<span class="badge">{esc(tc(S["parea"]))}</span>' if S.get('parea') else '') +
              (f'<span class="badge dist">D{di}</span>' if di else ''))
    H.append(f'<div class="bf-top"><a class="bf-back" href="/">‹ Back to map</a>\n    <div class="bf-title"><h1 style="margin:0;font-family:var(--serif);font-size:20px;line-height:1.1">{esc(nm)}</h1>\n'
             f'      <div class="badges">{badges}</div>\n    </div><div class="cta-bar"><a class="cta-main" href="{esc(dg("value"))}">What’s my unit worth?</a>'
             f'<a href="{esc(dg("sell"))}">Sell</a><a href="{esc(dg("buy"))}">Buy</a><a href="{esc(dg("lease"))}">Lease</a>'
             f'<a class="cta-bro" href="{esc(deep)}">Open the live building page</a></div></div>\n<div class="bf-body">\n')
    # About: a PropertyAtlas summary written only from the data on this page
    near_mrt = None
    if la and ln:
        ms = sorted(((*mrt_d(la, ln, r), r) for r in MRT), key=lambda x: x[0])
        if ms and ms[0][0] <= 5000: near_mrt = (ms[0][2][0], ms[0][0], ms[0][1], ms[0][2][3])
    ab = [f'{nm} is a {"strata " if strata else ""}{noun} {"development" if strata else "property"} on {street}' + (f' in {tc(S["parea"])}' if S.get('parea') else '') + (f' (District {di})' if di else '') +
          ('' if not ten else ', on freehold land' if fh else f', on a {ten.split(" from")[0].replace("yrs", "year").replace("yr", "year")} lease ending {end} ({left} years left)' if end else f', tenure {ten}') + '.']
    if (S.get('types') or '').count('·'):
        ab.append('Its caveats cover ' + ', '.join(f'{ci_t(" ".join(x.split()[:-1])).lower()} ({x.split()[-1]})' for x in S['types'].split(' · ')) + '.')
    ab.append(f'URA has recorded {cav:,} caveat{"" if cav == 1 else "s"} here since {ym(S.get("first_sale"))}' + (f', {n12:,} of them in the last 12 months' if n12 else ', none in the last 12 months') +
              (f'; strata units sold for a median S${psf12:,.0f} psf over that year' if psf12 and npsf12 >= 3 else f'; the median over the last three years is S${psf36:,.0f} psf' if psf36 else '') + '.')
    if lots: ab.append(f'The BCA strata register lists {lots:,} strata unit{"" if lots == 1 else "s"}' + (f', managed by {tc(S["agent"])}' if S.get('agent') and not S['agent'].startswith('Self') else ' (self-managed by the MCST)' if (S.get('agent') or '').startswith('Self') else '') + '.')
    if gm: ab.append(f'It holds a BCA Green Mark {esc(gm)} award' + (f' ({S["gm_year"]})' if S.get('gm_year') else '') + '.')
    if near_mrt: ab.append(f'The nearest MRT station is {near_mrt[0]}, about {fmt_m(near_mrt[1])} in a straight line to its nearest exit' + (f' (Exit {near_mrt[2]})' if near_mrt[2] else '') + '.')
    H.append('<div class="bf-sec bf-about"><div class="bf-h">About this building <span class="bf-cnt">PropertyAtlas summary · from URA caveats, BCA registers and LTA stations</span></div>'
             f'<p class="bf-about-p">{esc(" ".join(ab))}</p></div>\n')
    # Good to know
    T = []
    def gk(ok, big, lbl, tip):
        T.append(f'<div class="gk{" ok" if ok is True else " no" if ok is False else ""}" title="{esc(tip)}"><b><span class="gk-i" aria-hidden="true">'
                 f'{"✓" if ok is True else "✕" if ok is False else "•"}</span>{big}</b><small>{esc(lbl)}</small></div>')
    if la and ln:
        if near_mrt:
            m = near_mrt[1]
            gk(m <= 1000, '&lt; 500 m' if m <= 500 else '&lt; 1 km' if m <= 1000 else fmt_m(m), f'{near_mrt[0]} MRT' + (f' · Exit {near_mrt[2]}' if near_mrt[2] else ''),
               f'Straight-line distance from the building to the nearest exit of {near_mrt[0]} MRT' + (f' (Exit {near_mrt[2]})' if near_mrt[2] else '') + f', {near_mrt[3]}: {fmt_m(m)}. Walking distance is longer.')
        else: gk(False, '&gt; 5 km', 'No MRT nearby', 'No MRT or LRT station within 5 km (straight line).')
    if fh: gk(True, 'Freehold', 'Tenure', ten)
    elif end:
        gk(True if left >= 30 else False if left < 15 else None, f'{left} yrs', f'Lease left · ends {end}',
           f'{ten}: the lease ends in {end}. Banks and buyers price industrial and commercial leases by the years left.')
    gk(None, f'{n12:,}', 'Caveat' + ('' if n12 == 1 else 's') + ' in the last 12 months', 'URA caveats lodged in the last 12 months.')
    npr, ng = ival(S.get('n_pairs')), ival(S.get('n_gain'))
    if npr >= 5:
        pc = round(ng / npr * 100)
        gk(pc >= 50, f'{pc}%', f'Resales at a gain · {npr:,}', f'{ng:,} of {npr:,} resales sold above the same unit’s previous caveat price (price only, before costs and stamp duties).')
    if lots: gk(None, f'{lots:,}', 'Strata units (BCA)', 'Strata lots in the BCA MCST register for this development.')
    if gm: gk(True, esc(gm), 'Green Mark', f'BCA Green Mark {gm}' + (f', awarded {S["gm_year"]}' if S.get('gm_year') else '') + (f' ({S["gm_version"]})' if S.get('gm_version') else '') + '.')
    if len(T) >= 2:
        H.append('<div class="bf-sec"><div class="bf-h">Good to know <span class="bf-cnt">PropertyAtlas, from URA caveats, BCA registers and LTA stations · hover for details</span></div>'
                 f'<div class="bf-gk">{"".join(T)}</div></div>\n')
    # Explore
    X = []
    def tile(ic, ttl, d, n='', hot=False, go=''):
        X.append(f'<a class="bfx-t{" hot" if hot else ""}" href="{esc(dg(go) if go else deep)}">{IC[ic]}<span><b>{ttl}</b><small>{d}</small>' + (f'<i>{n}</i>' if n else '') + '</span></a>')
    tile('cav', 'Every Caveat', 'Each sale with price, psf and the previous price where we have it', f'{cav:,} caveat{"" if cav == 1 else "s"}', True, 'cav')
    tile('est', 'What’s my unit worth?', 'Ask us for a view on your unit, from the caveats here and nearby', '', False, 'value')
    if la and ln: tile('loc', 'Location', 'On the map, with MRT stations nearby', go='loc')
    H.append(f'<div class="bf-sec"><div class="bf-h">Explore this building</div><div class="bfx">{"".join(X)}</div></div>\n')
    # Overview
    O = []
    def ov(k, v):
        if v not in (None, ''): O.append(f'<div><span class="k">{k}</span><span class="v">{v}</span></div>')
    ov('Street', esc(' · '.join(sts[:2])) + (f' <small>+{len(sts) - 2}</small>' if len(sts) > 2 else ''))
    ov('Property type', esc(pt) + (f' <small>{esc(" · ".join(ci_t(" ".join(x.split()[:-1])) + " " + x.split()[-1] for x in S["types"].split(" · ")))} caveats</small>' if (S.get('types') or '').count('·') else ''))
    ov('Title', ('Strata units' if strata else 'Whole building (land)') + (f' <small>{ns:,} strata · {nl:,} land caveats</small>' if ns and nl else ''))
    if ten: ov('Tenure', esc(ten) + (f' <small>ends {end} · {left} yrs left</small>' if end else ''))
    if lots: ov('Strata units', f'{lots:,} <small>BCA MCST register</small>')
    if S.get('agent'): ov('Managing agent', esc(tc(S['agent'])) + (' <small>BCA register</small>'))
    if gm: ov('Green Mark', esc(gm) + (f' <small>{esc(S.get("gm_version") or "")}{" · " if S.get("gm_version") else ""}{S.get("gm_year") or ""}</small>'))
    if near_mrt: ov('Nearest MRT', f'{esc(near_mrt[0])}' + (f' Exit {esc(near_mrt[2])}' if near_mrt[2] else '') + f' <small>{fmt_m(near_mrt[1])} straight line to the nearest exit</small>')
    ov('Postal sector', esc(S.get('psector')))
    ov('Caveats', f'{cav:,} <small>{sd(S.get("first_sale"))} – {sd(S.get("last_sale"))}</small>')
    sale = [(ival(S.get('n_new')), 'New Sale'), (ival(S.get('n_sub')), 'Sub Sale'), (ival(S.get('n_resale')), 'Resale')]
    ov('Caveats by sale type', ' · '.join(f'{n:,} {l}' for n, l in sale if n))
    if strata and ival(S.get('sf_lo')): ov('Unit sizes in caveats', f'{ival(S["sf_lo"]):,} – {ival(S["sf_hi"]):,} sqft')
    if psf12 and npsf12: ov('Median psf, last 12 months', f'S${psf12:,.0f} <small>{npsf12:,} strata caveat{"" if npsf12 == 1 else "s"}</small>')
    if hi and lo and ns > 1:
        ov('Highest psf', f'S${hi["psf"]:,.0f} <small>{esc(ci_where(hi))} · {(hi["sf"] or 0):,.0f} sqft · {sd(hi["d"])}</small>')
        ov('Lowest psf', f'S${lo["psf"]:,.0f} <small>{esc(ci_where(lo))} · {(lo["sf"] or 0):,.0f} sqft · {sd(lo["d"])}</small>')
    if qhi and cav > 1: ov('Highest price', f'{money(qhi["p"])} <small>{esc(ci_where(qhi))} · {sd(qhi["d"])}</small>')
    if lpsf and nl: ov('Land psf, median', f'S${lpsf:,.0f} <small>{nl:,} land caveat{"" if nl == 1 else "s"} · land area basis, not comparable with strata psf</small>')
    H.append('<div class="bf-sec"><div class="bf-h">Overview <span class="bf-cnt">From URA caveats and BCA registers · psf on strata caveats unless marked land</span></div>'
             f'<div class="bf-ov">{"".join(O)}</div></div>\n')
    K = [(money(S.get('total_value')), 'Total transacted'), (f'{cav:,}', 'Caveats'), (sd(S.get('first_sale')), 'First caveat'), (sd(S.get('last_sale')), 'Latest caveat')]
    nres = ival(S.get('n_resale')); K.append((f'{nres:,}', 'Resale caveats') if nres else ('—', 'No resales yet'))
    if npr >= 5:
        K.append((f'{round(ng / npr * 100)}%', 'Resales at a gain'))
        if S.get('gain_med'): K.append((f'{"+" if num(S["gain_med"]) > 0 else ""}{num(S["gain_med"]):.0f}%', 'Median gain on resale'))
        if num(S.get('hold_med')) and num(S['hold_med']) > 0: K.append((f'{num(S["hold_med"]):.1f} yrs', 'Median holding period'))
    if R.get('_stats'): H.append(R['_stats'] + '\n')   # v4.1: the app's own block (KPIs, holding period, entry price)
    if R.get('_vol'): H.append('<div class="bf-sec"><div class="bf-h">Transaction Volume <span class="bf-cnt">URA caveats per month · '
                               f'<a href="{esc(dg("cav"))}">annual view and periods on the live page</a></span></div>' + R['_vol'] + '</div>\n')
    if not R.get('_stats'): H.append('<div class="bf-sec"><div class="bf-h">Transaction stats <span class="bf-cnt">URA caveats · price only, before costs and stamp duties' +
             (f' · {ival(S["n_lease"]):,} lease-extension resale{"" if ival(S["n_lease"]) == 1 else "s"} left out of the gains (new lease, not like-for-like)' if ival(S.get('n_lease')) else '') + '</span></div>'
             f'<div class="bf-kpi">{"".join(f"<div><b>{a}</b><small>{b}</small></div>" for a, b in K)}</div></div>\n')
    # Rents and market around the building (official series, by street and district)
    RT = []
    if num(S.get('st_rent')): RT.append((f'S${num(S["st_rent"]):,.2f}', f'Median {S["rs"]} rent on {tc(S["street"])}, psf pm', f'URA REALIS rental contracts, {ym(S["st_month"])} · {ival(S["st_leases"]):,} lease{"" if ival(S["st_leases"]) == 1 else "s"}'))
    if num(S.get('di_rent')): RT.append((f'S${num(S["di_rent"]):,.2f}', f'Median {S["rs"]} rent in D{di:02d}, psf pm' if di else f'Median {S["rs"]} rent in the district, psf pm', f'URA REALIS rental contracts, {ym(S["di_month"])} · {ival(S["di_leases"]):,} leases'))
    if num(S.get('jtc_psm')): RT.append((f'S${num(S["jtc_psm"]) / 10.7639:,.2f}', f'Median industrial rent on {tc(S["street"])}, psf pm', f'JTC J-Space, {qd(S["jtc_q"]).replace("as at ", "")} · S${num(S["jtc_psm"]):,.2f} psm pm'))
    if num(S.get('vac')): RT.append((f'{num(S["vac"]):.1f}%', f'Private {S["rs"]} vacancy in D{di:02d}' if di else f'Private {S["rs"]} vacancy', f'URA, {qd(S["vac_asat"])}'))
    rent0 = num(S.get('st_rent')) or num(S.get('di_rent')) or (num(S.get('jtc_psm')) / 10.7639 if num(S.get('jtc_psm')) else None)
    if rent0 and psf12 and npsf12 >= 3 and strata:
        RT.append((f'{rent0 * 12 / psf12 * 100:.1f}%', 'Indicative gross yield', f'Median rent above × 12 ÷ this building’s median psf in the last 12 months (S${psf12:,.0f}). Street or district rent, not this building’s own.'))
    if RT:
        H.append('<div class="bf-sec"><div class="bf-h">Rents around this building <span class="bf-cnt">official rents by street and district · URA and JTC publish none by building</span></div>'
                 '<div class="bf-kpi">' + ''.join(f'<div title="{esc(t)}"><b>{a}</b><small>{esc(b)}<br><span style="opacity:.75">{esc(t)}</span></small></div>' for a, b, t in RT) + '</div></div>\n')
    if yrs:
        hm = any(y.get('m') for y in yrs)   # land-only buildings: no strata psf column
        rows = ''.join(f'<tr><td>{y["y"]}</td><td class="n">{y["n"]:,}</td>' + ('<td class="n">' + (f'S${y["m"]:,.0f}' if y.get('m') else '—') + '</td>' if hm else '') + f'<td class="n">{money(y.get("v"))}</td></tr>' for y in yrs)
        H.append('<div class="bf-sec"><div class="bf-h">' + ('Prices by year <span class="bf-cnt">URA caveats · median psf on strata caveats</span>' if hm else 'Caveats by year <span class="bf-cnt">URA caveats · land sales, so no strata psf</span>') + '</div>'
                 '<div class="bf-box"><table class="bf-tb"><thead><tr><th>Year</th><th class="n">Caveats</th>' + ('<th class="n">Median psf</th>' if hm else '') + '<th class="n">Value</th></tr></thead>'
                 f'<tbody>{rows}</tbody></table></div></div>\n')
    if lat:
        rows = ''.join(f'<tr><td class="mono nowrap">{sd(c["d"])}</td><td class="mono">{"D" + str(di) if di else "—"}</td><td class="proj">{esc(nm)}</td>'
                       f'<td class="addr">{esc(ci_where(c))}</td><td class="sub">{esc(c["s"])}</td><td><span class="tpill" style="background:{ci_col(c["t"])}22;color:{ci_col(c["t"])}">{esc(ci_t(c["t"]))}</span></td>'
                       f'<td class="sub">{esc(c.get("toa") or "—")}</td><td class="mono num">S${(c["p"] or 0):,.0f}</td><td class="mono num">{(c["sf"] or 0):,.0f}</td>'
                       f'<td class="mono num">' + (f'S${c["psf"]:,.0f}' if c.get('psf') else '—') + ('<small> land</small>' if c.get('toa') == 'Land' else '') + '</td></tr>' for c in lat)
        H.append(f'<div class="bf-sec"><div class="bf-h">Latest caveats <span class="bf-cnt">{len(lat)} of {cav:,} · unit numbers masked · <a href="{esc(dg("cav"))}">all caveats on the live page</a></span></div>'
                 '<div class="bf-tablewrap"><table class="mptbl"><thead><tr><th>Date</th><th>Dist.</th><th>Project</th><th>Address</th><th>Sale Type</th><th>Type</th><th>Area Type</th>'
                 f'<th class="num">Price</th><th class="num">Area</th><th class="num">PSF</th></tr></thead><tbody>{rows}</tbody></table></div></div>\n')
    if others:
        H.append(f'<div class="bf-sec"><div class="bf-h">Nearby building pages <span class="bf-cnt"><a href="/project/{CI_INDEX}/">all commercial &amp; industrial</a></span></div><div class="pa-proj">' +
                 ''.join(f'<a href="/project/{o["slug"]}/">{esc(ptitle(o["project_name"]))}<small>{esc(ci_t(o.get("ptype")))} · ' + (f'D{o["di"]:02d} · ' if o.get('di') else '') +
                         f'{o["cav"]:,} caveats</small></a>' for o in others) + '</div></div>\n')
    H.append(f'<p class="pa-asof">Data as of {sd(asof)}: URA caveats lodged to that date, aborted caveats excluded; strata units and managing agent from the BCA MCST register; '
             'Green Mark from the BCA register; rents from URA REALIS and JTC. Figures are for information only and are not a valuation. © PropertyAtlas</p>\n</div>\n</div>\n</body>\n</html>\n')
    return ''.join(H)

def index_ci(rows, asof):
    canon = f'{SITE}/project/{CI_INDEX}/'
    t_ = 'Singapore Commercial & Industrial Buildings: Caveat Prices & Psf | PropertyAtlas'
    desc = f'{len(rows):,} Singapore office, retail, factory, warehouse and business park buildings with URA caveat prices, psf, resale gains and lease left, updated with each caveat release.'
    ld = [{'@context': 'https://schema.org', '@type': 'CollectionPage', 'name': t_, 'url': canon, 'description': desc}]
    by = {}
    for r in sorted(rows, key=lambda r: (r['di'] or 99, r['project_name'])): by.setdefault(r['di'] or 0, []).append(r)
    cnt = {}
    for r in rows: k = ci_t(r.get('ptype')); cnt[k] = cnt.get(k, 0) + 1
    secs = ''.join(f'<div class="bf-sec" id="d{d}"><div class="bf-h">{"District " + str(d) if d else "District not stated"} <span class="bf-cnt">{len(v):,} building{"" if len(v) == 1 else "s"}</span></div><div class="pa-proj">' +
                   ''.join(f'<a href="/project/{r["slug"]}/">{esc(ptitle(r["project_name"]))}<small>{esc(ci_t(r.get("ptype")))} · {r["cav"]:,} caveats'
                           + (f' · S${int(r["psf12"]):,} psf' if r['psf12'] and ival(r.get('n_psf12')) >= 3 else '') + '</small></a>' for r in v) + '</div></div>\n' for d, v in by.items())
    nav = ''.join(f'<a href="#d{d}">D{d}</a>' for d in by if d)
    return (page_head(t_, desc, canon, None, ld) + chrome() + '<div class="detailfull show pa-static">\n'
            '<div class="bf-top"><a class="bf-back" href="/">‹ Back to map</a><div class="bf-title"><h1 style="margin:0;font-family:var(--serif);font-size:20px;line-height:1.1">Commercial &amp; industrial buildings</h1>'
            f'<div class="badges"><span class="badge">{len(rows):,} buildings</span>' + ''.join(f'<span class="badge">{esc(k)} {v:,}</span>' for k, v in sorted(cnt.items(), key=lambda x: -x[1])) + '</div></div>'
            + CI_SUM + f'<div class="pa-dnav">{nav}</div></div>\n<div class="bf-body">\n'
            '<div class="bf-sec bf-about"><div class="bf-h">About these pages</div><p class="bf-about-p">Every named Singapore office, retail, factory, warehouse and business park building with five or more URA caveats on PropertyAtlas: '
            'caveat prices, strata psf (land psf kept apart), resale gains, the years left on the lease, the BCA strata register and Green Mark, and official rents for the street. '
            'Each page links to the live building page on the map, with every caveat. Shophouses are listed by street on the map. <a href="/project/">Condo, apartment and EC project pages</a></p></div>\n' + secs +
            f'<p class="pa-asof">Data as of {sd(asof)}. URA caveats; BCA MCST and Green Mark registers; URA REALIS and JTC rents. © PropertyAtlas</p>\n</div>\n</div>\n</body>\n</html>\n')

RES_SUM = ('<p class="pa-dsum">Every condo, apartment and EC project with 5+ URA caveats · caveat prices, resale gains, price history, nearest MRT · '
           '<a href="/project/commercial-industrial/">Commercial &amp; industrial buildings →</a></p>')
CI_SUM = ('<p class="pa-dsum">Every named office, retail, factory, warehouse and business park building with 5+ URA caveats · caveat prices, '
          'resale gains, lease left, official rents · <a href="/project/">Condo, apartment and EC projects →</a></p>')
CI_LINK = ('<!--pa-ci-link--><p class="bf-about-p" style="margin-top:8px"><b><a href="/project/' + CI_INDEX + '/">Commercial &amp; industrial building pages →</a></b> '
           'offices, retail, factories, warehouses and business parks.</p>')

def app_sections(cis):
    """v4.1 (S472): the live page's own stats block and volume chart, from tools/app_sections.js (needs acorn)."""
    todo = [r for r in cis if r.get('cv')]
    if not todo: return
    K = ['id', 'sale_date', 'transacted_price', 'unit_price_psf', 'area_sqft', 'address', 'type_of_sale', 'type_of_area', 'property_type', 'tenure']
    inp, outp = '/tmp/_pp_app_in.jsonl', '/tmp/_pp_app_out.jsonl'
    with open(inp, 'w', encoding='utf-8') as f:
        for i, r in enumerate(todo):
            rows = [dict(zip(K, x), project_name=r['project_name'], postal_district=r['di']) for x in json.loads(r['cv'])]
            pv = {k: {'buy_date': v[0], 'buy_price': v[1]} for k, v in json.loads(r['pv']).items()} if r.get('pv') else {}
            f.write(json.dumps({'k': i, 'res': False, 'rows': rows, 'pairs': pv}) + '\n')
    x = subprocess.run(['node', os.path.join(ROOT, 'tools/app_sections.js'), os.path.join(ROOT, 'index.html'), inp, outp], capture_output=True, text=True)
    if x.returncode: sys.exit('FATAL: tools/app_sections.js failed: ' + x.stderr[-600:])
    for line in open(outp, encoding='utf-8'):
        o = json.loads(line); r = todo[o['k']]; r['_stats'] = o['stats'] or ''; r['_vol'] = o['vol'] or ''
    print(x.stderr.strip())

def main():
    a = [x for x in sys.argv[1:] if not x.startswith('--')]; dry = '--dry' in sys.argv
    if not a: sys.exit('usage: project_pages.py <stats_batch*.csv> ... [--dry]   (residential and/or C&I CSVs; a family not given is kept as live)')
    A = from_app(); J, IC = A['P'], A['ic']
    MRT = [r[:4] + [A.get('ex', {}).get(r[0], [])] for r in A['mrt'] if r[1] is not None and r[2] is not None]; SCH = [x for x in A['sch'] if x[2] is not None and x[3] is not None]
    css = '\n'.join(A['css']); css_out = '/* PropertyAtlas app CSS, copied from index.html by tools/project_pages.py — do not edit by hand */\n' + css + '\n' + gal_a_rules(css) + '\n' + OVERRIDES
    rows, cis, seen = [], [], set()
    for f in a:
        for r in csv.DictReader(open(f, encoding='utf-8-sig')):
            r = {k: ('' if v == 'null' else v) for k, v in r.items()}
            isci = r.get('seg') == 'ci'
            key = (isci, r['project_name'], ival(r.get('di')))
            if key in seen: continue
            seen.add(key); (cis if isci else rows).append(r)
    asof = max((r['asof'] for r in rows + cis if r.get('asof')), default=str(datetime.date.today()))
    NA = lambda n: re.fullmatch(r'(N\.?\s*A\.?|NIL|NONE|-+|\.+)', n.strip(), re.I)   # URA 'N.A.' = no project name
    for r in rows:
        r['di'] = ival(r.get('di')) or None; r['name_n'] = ival(r.get('name_n')) or 1
        r['seg'] = seg(r.get('ptype')); r['cav'] = ival(r.get('caveats')); r['psf12'] = num(r.get('psf12'))
    for r in cis:
        r['di'] = ival(r.get('di')) or None; r['name_n'] = ival(r.get('name_n')) or 1
        r['seg'] = 'ci'; r['cav'] = ival(r.get('caveats')); r['psf12'] = num(r.get('psf12'))
    rows = [r for r in rows if r['cav'] >= 5 and not NA(r['project_name'])]
    cis = [r for r in cis if r['cav'] >= 5 and not NA(r['project_name']) and 'CONSERVATION AREA' not in r['project_name'].upper()
           and ci_t(r.get('ptype')) != 'Shophouse']
    # the live slugs.json: a family with no CSV this run keeps its live slugs, pages and sitemap lines
    sj = os.path.join(ROOT, 'project/slugs.json')
    old = json.load(open(sj, encoding='utf-8')) if os.path.exists(sj) else {}
    keep_res = {k: v for k, v in old.items() if v[1] != 'ci'} if not rows else {}
    keep_ci = {k: v for k, v in old.items() if v[1] == 'ci'} if not cis else {}
    if not rows and not keep_res: sys.exit('no residential CSV and no live slugs.json to keep them from')
    # brochure: the row with the brochure's name (latest caveats if the name is in two districts)
    bro = {}
    for k, P in J.items():
        if not P['dir']: continue
        c = [r for r in rows if r['project_name'] == k]
        if c: bro[id(max(c, key=lambda r: r.get('last_sale') or ''))] = P
    # short names. Residential first (unchanged from v3, so live URLs never move): brochure dir; else the name;
    # same name in two districts adds -d<district>. Then C&I: the name; -d<district> likewise; a name a condo
    # already uses gets -commercial / -industrial. 'commercial-industrial' is the C&I index.
    used = {CI_INDEX: None}
    for k in keep_res: used[k] = None
    oldres = {(v[0], v[2]): k for k, v in old.items() if v[1] != 'ci'}   # v4.5: a live residential slug never moves
    for r in sorted(rows, key=lambda r: (id(r) not in bro, r['project_name'], r['di'] or 0)):
        P = bro.get(id(r))
        s = oldres.get((r['project_name'], r['di'])) or (P['dir'] if P else slugify(r['project_name']) + (f'-d{r["di"]}' if r['name_n'] > 1 and r['di'] else ''))
        base, i = s, 2
        while s in used: s = f'{base}-{i}'; i += 1
        used[s] = r; r['slug'] = s
    for k in keep_ci: used[k] = None
    oldci = {(v[0], v[2]): k for k, v in old.items() if v[1] == 'ci'}   # a C&I building keeps its live slug
    for r in sorted(cis, key=lambda r: (r['project_name'], r['di'] or 0)):
        s = oldci.get((r['project_name'], r['di']))
        if not s or s in used:
            s = slugify(r['project_name']) + (f'-d{r["di"]}' if r['name_n'] > 1 and r['di'] else '')
            if s in used: s += '-' + ci_kind(r.get('ptype'))
        base, i = s, 2
        while s in used: s = f'{base}-{i}'; i += 1
        used[s] = r; r['slug'] = s
    for r in rows:
        P = bro.get(id(r))
        r['units'] = (ival(r.get('bro_units')) if P and ival(r.get('bro_units')) else 0) or ival(r.get('ut'))
    app_sections(cis)
    def nearest(r, pool):
        la, ln = num(r.get('lat')), num(r.get('lng'))
        if la and ln:
            return sorted((o for o in pool if o is not r and num(o.get('lat')) and num(o.get('lng'))),
                          key=lambda o: dist_m(la, ln, num(o['lat']), num(o['lng'])))[:8]
        return [o for o in pool if o['di'] == r['di'] and o is not r][:8]
    pages = {}
    for r in rows: pages[f'project/{r["slug"]}/index.html'] = page(r, bro.get(id(r)), nearest(r, rows), asof, IC, MRT, SCH)
    for r in cis: pages[f'project/{r["slug"]}/index.html'] = page_ci(r, nearest(r, cis), asof, IC, MRT)
    if rows: pages['project/index.html'] = index_page(rows, asof)
    else:   # keep the live residential index: add the C&I link once, district bar into the sticky header, current top bar
        ip = os.path.join(ROOT, 'project/index.html'); ix0 = ix = open(ip, encoding='utf-8').read()
        k = '<div class="badges" style="flex-wrap:wrap;gap:6px;margin-top:10px">'
        if '<!--pa-ci-link-->' not in ix and cis:
            assert ix.count(k) == 1, 'project/index.html: anchor for the C&I link not found once'
            ix = ix.replace(k, CI_LINK + k)
        m = re.search(re.escape(k) + r'(.*?)</div>', ix)
        if m and 'pa-dnav' not in ix:
            nav = re.sub(r'<a class="badge" style="text-decoration:none" (href="#d\d+")>', r'<a \1>', m.group(1))
            ix = ix.replace(m.group(0), '', 1)
            t = 'Condo · Apartment · EC</span></div></div></div>'
            assert ix.count(t) == 1, 'project/index.html: header anchor not found once'
            ix = ix.replace(t, 'Condo · Apartment · EC</span></div></div>' + f'<div class="pa-dnav">{nav}</div></div>')
        if 'pa-dsum' not in ix and '<div class="pa-dnav">' in ix:
            ix = ix.replace('<div class="pa-dnav">', RES_SUM + '<div class="pa-dnav">', 1)
        a, b = ix.find('<div class="topbar">'), ix.find('<div class="detailfull show pa-static">')
        if 0 <= a < b: ix = ix[:a] + chrome() + ix[b:]
        if ix != ix0: pages['project/index.html'] = ix
    if cis: pages[f'project/{CI_INDEX}/index.html'] = index_ci(cis, asof)
    tmp = '/tmp/_pp_gate.html'; bad = 0
    for p, body in pages.items():
        open(tmp, 'w', encoding='utf-8').write(body)
        r = subprocess.run(['node', os.path.join(ROOT, 'tools/html_balance_check.js'), tmp], capture_output=True, text=True)
        if r.returncode or 'CLEAN' not in r.stdout: bad += 1; print('[FAIL]', p, r.stdout[-300:])
        if '\r' in body or '${' in body or re.search(r'#\d+[A-Z]?-(?!XX)[0-9A-Z]+', re.sub(r'<script type="application/ld\+json">.*?</script>', '', body)):
            bad += 1; print('[FAIL] CR, template text or an unmasked unit number in', p)
    if bad: sys.exit(f'{bad} page(s) failed the gate; nothing written')
    slugs = {**keep_res, **keep_ci, **{r['slug']: [r['project_name'], r['seg'], r['di']] for r in rows + cis}}
    slugs = dict(sorted(slugs.items()))
    sm_path = os.path.join(ROOT, 'sitemap.xml'); sm = open(sm_path, encoding='utf-8').read()
    urls = re.findall(r'<url>[\s\S]*?</url>', sm)
    keep = [u for u in urls if '/project/' not in u]
    kept = [u.strip() for u in urls if (m := re.search(r'/project/([^/<]+)/</loc>', u)) and (m.group(1) in keep_res or m.group(1) in keep_ci)]
    lm = lambda r: (r.get('last_sale') or asof)[:10]
    proj = ([f'<url><loc>{SITE}/project/</loc><lastmod>{asof}</lastmod><changefreq>weekly</changefreq><priority>0.8</priority></url>'] +
            [f'<url><loc>{SITE}/project/{CI_INDEX}/</loc><lastmod>{asof}</lastmod><changefreq>weekly</changefreq><priority>0.8</priority></url>'
             if cis or keep_ci else ''] +
            [f'<url><loc>{SITE}/project/{r["slug"]}/</loc><lastmod>{lm(r)}</lastmod><changefreq>weekly</changefreq><priority>{"0.7" if id(r) in bro or r["seg"] == "ci" else "0.6"}</priority></url>'
             for r in rows + cis] + kept)
    proj = [u for u in proj if u]
    proj = proj[:2] + sorted(proj[2:], key=lambda u: re.search(r'/project/([^/<]+)/', u).group(1)) if cis or keep_ci else proj[:1] + sorted(proj[1:], key=lambda u: re.search(r'/project/([^/<]+)/', u).group(1))
    new_sm = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
              ''.join('  ' + u.strip() + '\n' for u in keep[:5]) + ''.join('  ' + u + '\n' for u in proj) +
              ''.join('  ' + u.strip() + '\n' for u in keep[5:]) + '</urlset>\n')
    if not dry:
        os.makedirs(os.path.join(ROOT, 'project'), exist_ok=True)
        open(os.path.join(ROOT, 'project/pa-app.css'), 'w', encoding='utf-8', newline='\n').write(css_out)
        for p, body in pages.items():
            fp = os.path.join(ROOT, p); os.makedirs(os.path.dirname(fp), exist_ok=True)
            open(fp, 'w', encoding='utf-8', newline='\n').write(body)
        open(sj, 'w', encoding='utf-8', newline='\n').write(json.dumps(slugs, ensure_ascii=False, separators=(',', ':')))
        open(sm_path, 'w', encoding='utf-8', newline='\n').write(new_sm)
    print(f'residential: {len(rows):,} pages ({len(bro)} brochure)' + (f' · kept live {len(keep_res):,}' if keep_res else '') +
          f' · C&I: {len(cis):,} pages' + (f' · kept live {len(keep_ci):,}' if keep_ci else '') +
          f' · files written {len(pages):,} · slugs.json {len(slugs):,} · sitemap urls {len(keep)} kept + {len(proj)} project' + (' · DRY' if dry else ''))

if __name__ == '__main__':
    main()
