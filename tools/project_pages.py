#!/usr/bin/env python3
# PropertyAtlas — static project pages for search, styled as the app's project page (S471, 7 Dec 2026; v3).
#
#   python3 tools/project_pages.py <stats_batch1.csv> [<stats_batch2.csv> ...] [--dry]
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
process.stdout.write(JSON.stringify({P:out,ic,css,mrt,sch}));"""
    r = subprocess.run(['node', '-e', js, os.path.join(ROOT, 'index.html')], capture_output=True, text=True)
    if r.returncode: sys.exit('FATAL: could not read the app objects from index.html: ' + r.stderr[:300])
    return json.loads(r.stdout)

SMALL = {'AT', 'OF', 'THE', 'AND'}; KEEP = {'PLQ'}
def title(n):
    return ' '.join(x if x in KEEP else (x.lower() if x in SMALL and i else x.capitalize()) for i, x in enumerate(n.split()))
def tc(s): return re.sub(r"\b([A-Z])([A-Z']*)\b", lambda m: m.group(1) + m.group(2).lower(), s or '')

GAL_K = {'ai': 'Artist’s impression', 'ph': 'Photograph in the brochure', 'pl': 'From the brochure'}
TYPE_COLORS = {'Condominium': '#C2185B', 'Apartment': '#E57399', 'Executive Condominium': '#00897B'}
PT_DISP = {'Executive Condominium': 'Exec Condo'}
num = lambda v: None if v in (None, '', 'null') else float(v)
def ival(v): return int(float(v)) if num(v) is not None else 0
def money(v):  # bfMoney
    v = num(v) or 0; a = abs(v); s = '−' if v < 0 else ''
    return s + (f'S${a/1e9:.2f}B' if a >= 1e9 else f'S${a/1e6:.1f}M' if a >= 1e6 else f'S${round(a/1e3):,}K')
def sd(s):  # fmtSD: 07 Mar 2025
    if not s: return '—'
    d = datetime.date.fromisoformat(str(s)[:10]); return f'{d.day:02d} {d:%b %Y}'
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
        '    <a href="/terms.html">Terms</a>\n    <a href="/privacy.html">Privacy</a>\n    <a href="/about.html" class="hi">About</a>\n    <a href="/">Sign in</a>\n  </div>\n'
        '  <button class="pa-mnav-btn" id="pa-mnav-btn" type="button" aria-label="Open navigation menu" aria-expanded="false" aria-controls="pa-mnav-drawer"'
        ' onclick="var d=document.getElementById(\'pa-mnav-drawer\'),o=d.hasAttribute(\'hidden\');if(o){d.removeAttribute(\'hidden\');d.classList.add(\'open\');}else{d.setAttribute(\'hidden\',\'\');d.classList.remove(\'open\');}this.setAttribute(\'aria-expanded\',o?\'true\':\'false\');">'
        '<span class="pa-mnav-icon" aria-hidden="true">☰</span><span class="pa-mnav-label">Menu</span><span class="pa-mnav-chev" aria-hidden="true">▾</span></button>\n</div>\n'
        '<div class="pa-mnav-drawer" id="pa-mnav-drawer" hidden>\n  <a href="/" class="pa-mnav-item on">Market</a>\n  <a href="/" class="pa-mnav-item">Entities</a>\n'
        '  <a href="/newsroom/" class="pa-mnav-item">Newsroom</a>\n  <a href="/listings/" class="pa-mnav-item">Listings</a>\n  <div class="pa-mnav-sep"></div>\n'
        '  <a href="/?tour=1" class="pa-mnav-item pa-mnav-sub">Take the tour</a>\n  <a href="/about.html" class="pa-mnav-item pa-mnav-sub">About</a>\n'
        '  <a href="/terms.html" class="pa-mnav-item pa-mnav-sub">Terms</a>\n  <a href="/privacy.html" class="pa-mnav-item pa-mnav-sub">Privacy</a>\n'
        '  <a href="/" class="pa-mnav-item pa-mnav-sub">Sign in</a>\n</div>\n'
        '<div class="lensbar">\n  <a class="lens-tab on" href="/">Latest caveats</a>\n  <a class="lens-tab" href="/">Directory</a>\n'
        '  <a class="lens-tab" href="/">Market pulse</a>\n  <a class="lens-tab" href="/">Market analysis</a>\n'
        '  <a class="lens-tab" href="/?rec=1">Records</a>\n  <a class="lens-tab" href="/?dw=1">Deal Watch</a>\n  <div class="spacer"></div>\n</div>\n')

GAL_JS = ('<script>function galScroll(b,d){var e=b.parentNode.querySelector(".bf-gal");'
          'if(e)e.scrollBy({left:d*e.clientWidth*0.8,behavior:"smooth"});}</script>\n')

import math
def dist_m(a, b, c, d):  # bfDistM
    R = 6371000; r = math.pi / 180; x = (c - a) * r; y = (d - b) * r
    h = math.sin(x / 2) ** 2 + math.cos(a * r) * math.cos(c * r) * math.sin(y / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))
def fmt_m(m): return f'{round(m / 10) * 10:,.0f} m' if m < 1000 else f'{m / 1000:.1f} km'   # bfFmtM

def slugify(n):
    s = (n or '').lower().replace('&', ' and ').replace('@', ' at ').replace("'", '').replace('’', '')
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-') or 'project'

def page(R, P, others, asof, IC, MRT, SCH):
    """R = stats row (+ slug, di, seg); P = brochure object or None."""
    name = R['project_name']; S = R; slug = R['slug']; di = R['di']
    nm = title(name); canon = f'{SITE}/project/{slug}/'; bro = P is not None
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
    img = f'{SITE}/assets/proj/{slug}/{P["im"][0][0]}.jpg' if bro and P['im'] else None
    psf12 = num(S.get('psf12')); n12 = ival(S.get('n12'))
    street = ' / '.join(sts[:2])
    ptl = PT_DISP.get(ptype, ptype)
    if bro:
        t_ = f'{nm}: {units:,} Units, Caveat Prices & Unit Mix | PropertyAtlas'
    else:
        t_ = f'{nm}' + (f' (D{di:02d})' if R['name_n'] > 1 and di else '') + f': {cav:,} Caveat Prices, Resale Gains & Psf | PropertyAtlas'
    desc = (f'{nm}, {street}' + (f' (D{di:02d})' if di else '') + ': ' + (f'{units:,}-unit ' if units else '') + f'{ptype.lower()}. {cav:,} caveats since {sd(S.get("first_sale"))}' +
            (f'; median S${psf12:,.0f} psf in the last 12 months' if psf12 else '') + ('. Unit mix, sizes and brochure facts.' if bro else '. Price history, highest and lowest psf, latest caveats.'))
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
            b = f'/assets/proj/{slug}/'; sl = len(P['im']) > 5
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
        ms = sorted(((dist_m(la, ln, r[2], r[1]), r) for r in MRT), key=lambda x: x[0])
        if ms and ms[0][0] <= 5000:
            m, r = ms[0]; near_mrt = (r[0], m)
            gk(m <= 1000, '&lt; 500 m' if m <= 500 else '&lt; 1 km' if m <= 1000 else fmt_m(m), f'{r[0]} MRT',
               f'Straight-line distance from the project centre to {r[0]} MRT ({r[3]}): {fmt_m(m)}. Walking distance is longer.')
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
    if near_mrt: ov('Nearest MRT', f'{esc(near_mrt[0])} <small>{fmt_m(near_mrt[1])} straight line</small>')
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
        boxes.append('<div class="bf-box"><h4>Unit distribution <span style="font-weight:400;color:var(--mut)">· developer’s brochure</span></h4><table class="bf-tb"><thead><tr><th>Type</th>'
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
        H.append(f'<div class="bf-sec"><div class="bf-h">Site plan <span class="bf-cnt">From the developer’s sales brochure · {esc(P["cr"])}</span></div>'
                 f'<figure class="bf-plan" style="margin:0"><a href="/assets/proj/{slug}/{site[0]}.jpg"><img src="/assets/proj/{slug}/{site[0]}.jpg" alt="{esc(nm)} site plan" loading="lazy"></a>'
                 f'<figcaption>{esc(site[1])} · the numbered facilities and tappable stacks are on the <a href="{esc(dg("site"))}">live project page</a></figcaption></figure></div>\n')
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
    nav = ''.join(f'<a class="badge" style="text-decoration:none" href="#d{d}">D{d}</a>' for d in by if d)
    secs = re.sub(r'<div class="bf-sec"><div class="bf-h">District (\d+) ', r'<div class="bf-sec" id="d\1"><div class="bf-h">District \1 ', secs)
    return (page_head(t_, desc, canon, None, ld) + chrome() + '<div class="detailfull show pa-static">\n'
            '<div class="bf-top"><a class="bf-back" href="/">‹ Back to map</a><div class="bf-title"><h1 style="margin:0;font-family:var(--serif);font-size:20px;line-height:1.1">Project pages</h1>'
            f'<div class="badges"><span class="badge">{len(rows):,} projects</span><span class="badge">Condo · Apartment · EC</span></div></div></div>\n<div class="bf-body">\n'
            '<div class="bf-sec bf-about"><div class="bf-h">About these pages</div><p class="bf-about-p">Every Singapore condominium, apartment and executive condominium project with five or more URA caveats on PropertyAtlas: '
            'caveat prices, resale gains, price history and the nearest MRT. Projects with the developer’s sales brochure also carry the unit mix, gallery and brochure facts. '
            'Each page links to the live project page on the map, with every caveat and the distribution chart.</p>'
            f'<div class="badges" style="flex-wrap:wrap;gap:6px;margin-top:10px">{nav}</div></div>\n' + secs +
            f'<p class="pa-asof">Data as of {sd(asof)}. URA caveats; URA REALIS project directory; developers’ sales brochures. © PropertyAtlas</p>\n</div>\n</div>\n</body>\n</html>\n')

def main():
    a = [x for x in sys.argv[1:] if not x.startswith('--')]; dry = '--dry' in sys.argv
    if not a: sys.exit('usage: project_pages.py <stats_batch1.csv> [<stats_batch2.csv> ...] [--dry]')
    A = from_app(); J, IC = A['P'], A['ic']
    MRT = [r for r in A['mrt'] if r[1] is not None and r[2] is not None]; SCH = [x for x in A['sch'] if x[2] is not None and x[3] is not None]
    css = '\n'.join(A['css']); css_out = '/* PropertyAtlas app CSS, copied from index.html by tools/project_pages.py — do not edit by hand */\n' + css + '\n' + gal_a_rules(css) + '\n' + OVERRIDES
    rows, seen = [], set()
    for f in a:
        for r in csv.DictReader(open(f, encoding='utf-8-sig')):
            r = {k: ('' if v == 'null' else v) for k, v in r.items()}
            key = (r['project_name'], ival(r.get('di')))
            if key in seen: continue
            seen.add(key); rows.append(r)
    asof = max((r['asof'] for r in rows if r.get('asof')), default=str(datetime.date.today()))
    for r in rows:
        r['di'] = ival(r.get('di')) or None; r['name_n'] = ival(r.get('name_n')) or 1
        r['seg'] = seg(r.get('ptype')); r['cav'] = ival(r.get('caveats')); r['psf12'] = num(r.get('psf12'))
    rows = [r for r in rows if r['cav'] >= 5 and not re.fullmatch(r'(N\.?\s*A\.?|NIL|NONE|-+|\.+)', r['project_name'].strip(), re.I)]   # URA 'N.A.' = no project name
    # brochure: the row with the brochure's name (latest caveats if the name is in two districts)
    bro = {}
    for k, P in J.items():
        if not P['dir']: continue
        c = [r for r in rows if r['project_name'] == k]
        if c: bro[id(max(c, key=lambda r: r.get('last_sale') or ''))] = P
    # short names: brochure dir; else the name; same name in two districts adds -d<district>
    used = {}
    for r in sorted(rows, key=lambda r: (id(r) not in bro, r['project_name'], r['di'] or 0)):
        P = bro.get(id(r))
        s = P['dir'] if P else slugify(r['project_name']) + (f'-d{r["di"]}' if r['name_n'] > 1 and r['di'] else '')
        base, i = s, 2
        while s in used: s = f'{base}-{i}'; i += 1
        used[s] = r; r['slug'] = s
    for r in rows:
        P = bro.get(id(r))
        r['units'] = (ival(r.get('bro_units')) if P and ival(r.get('bro_units')) else 0) or ival(r.get('ut'))
    pages = {}
    for r in rows:
        la, ln = num(r.get('lat')), num(r.get('lng'))
        if la and ln:
            near = sorted((o for o in rows if o is not r and num(o.get('lat')) and num(o.get('lng'))),
                          key=lambda o: dist_m(la, ln, num(o['lat']), num(o['lng'])))[:8]
        else:
            near = [o for o in rows if o['di'] == r['di'] and o is not r][:8]
        pages[f'project/{r["slug"]}/index.html'] = page(r, bro.get(id(r)), near, asof, IC, MRT, SCH)
    pages['project/index.html'] = index_page(rows, asof)
    tmp = '/tmp/_pp_gate.html'; bad = 0
    for p, body in pages.items():
        open(tmp, 'w', encoding='utf-8').write(body)
        r = subprocess.run(['node', os.path.join(ROOT, 'tools/html_balance_check.js'), tmp], capture_output=True, text=True)
        if r.returncode or 'CLEAN' not in r.stdout: bad += 1; print('[FAIL]', p, r.stdout[-300:])
        if '\r' in body or '${' in body: bad += 1; print('[FAIL] CR or template text in', p)
    if bad: sys.exit(f'{bad} page(s) failed the gate; nothing written')
    slugs = {r['slug']: [r['project_name'], r['seg'], r['di']] for r in sorted(rows, key=lambda r: r['slug'])}
    sm_path = os.path.join(ROOT, 'sitemap.xml'); sm = open(sm_path, encoding='utf-8').read()
    keep = [u for u in re.findall(r'<url>[\s\S]*?</url>', sm) if '/project/' not in u]
    proj = [f'<url><loc>{SITE}/project/</loc><lastmod>{asof}</lastmod><changefreq>weekly</changefreq><priority>0.8</priority></url>'] + \
           [f'<url><loc>{SITE}/project/{r["slug"]}/</loc><lastmod>{(r.get("last_sale") or asof)[:10]}</lastmod><changefreq>weekly</changefreq><priority>{"0.7" if id(r) in bro else "0.6"}</priority></url>'
            for r in sorted(rows, key=lambda r: r['slug'])]
    new_sm = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
              ''.join('  ' + u.strip() + '\n' for u in keep[:5]) + ''.join('  ' + u + '\n' for u in proj) +
              ''.join('  ' + u.strip() + '\n' for u in keep[5:]) + '</urlset>\n')
    if not dry:
        os.makedirs(os.path.join(ROOT, 'project'), exist_ok=True)
        open(os.path.join(ROOT, 'project/pa-app.css'), 'w', encoding='utf-8', newline='\n').write(css_out)
        for p, body in pages.items():
            fp = os.path.join(ROOT, p); os.makedirs(os.path.dirname(fp), exist_ok=True)
            open(fp, 'w', encoding='utf-8', newline='\n').write(body)
        open(os.path.join(ROOT, 'project/slugs.json'), 'w', encoding='utf-8', newline='\n').write(json.dumps(slugs, ensure_ascii=False, separators=(',', ':')))
        open(sm_path, 'w', encoding='utf-8', newline='\n').write(new_sm)
    print(f'pages {len(rows):,} ({len(bro)} brochure) + index · slugs.json {len(slugs):,} · css {len(css_out):,} bytes · sitemap urls {len(keep)} kept + {len(proj)} project' + (' · DRY' if dry else ''))

if __name__ == '__main__':
    main()
