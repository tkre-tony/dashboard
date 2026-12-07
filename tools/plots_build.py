# S473: per-cell plot outlines from URA MP2025 Land Use (amendment 27 Nov 2026) -> assets/plots/{cx}_{cy}.json
import json, math, os, sys, collections
from shapely.geometry import shape, mapping
from shapely.ops import transform
SRC = sys.argv[1]; OUT = sys.argv[2]; CELL = 0.01
d = json.load(open(SRC))
LUI = {n.upper(): i for i, (n, _) in enumerate(json.load(open('pa_lu.json')))}
os.makedirs(OUT, exist_ok=True)
cells = collections.defaultdict(list); skip = collections.Counter(); n = 0
r6 = lambda x, y, z=None: (round(x, 6), round(y, 6))
for f in d['features']:
    p = f['properties']; lu = (p.get('LU_DESC') or '').upper()
    if lu in ('ROAD', 'WATERBODY', 'LIGHT RAPID TRANSIT', 'MASS RAPID TRANSIT'): skip[lu] += 1; continue
    g = shape(f['geometry'])
    if g.is_empty: continue
    area = round(p.get('SHAPE.AREA') or g.area * 1.2306e10)
    g = transform(r6, g.simplify(0.000006, preserve_topology=True))
    polys = [g] if g.geom_type == 'Polygon' else list(getattr(g, 'geoms', []))
    rings = [[[list(c) for c in pl.exterior.coords]] + [[list(c) for c in h.coords] for h in pl.interiors] for pl in polys if pl.geom_type == 'Polygon']
    if not rings: continue
    if area > 400000: skip['over40ha'] += 1; continue
    gpr = str(p.get('GPR') or '').strip()
    rec = {'u': LUI.get(lu, -1), 'g': gpr, 'a': area, 'd': str(p.get('FMEL_UPD_D') or '')[:8], 'p': rings}
    minx, miny, maxx, maxy = g.bounds
    for cx in range(math.floor(minx / CELL), math.floor(maxx / CELL) + 1):
        for cy in range(math.floor(miny / CELL), math.floor(maxy / CELL) + 1):
            cells[(cx, cy)].append(rec)
    n += 1
tot = 0; big = 0
for (cx, cy), recs in cells.items():
    s = json.dumps(recs, separators=(',', ':')); tot += len(s); big = max(big, len(s))
    open(f'{OUT}/{cx}_{cy}.json', 'w').write(s)
print('plots', n, 'skipped', dict(skip), 'cells', len(cells), 'MB', round(tot / 1e6, 1), 'largest KB', big // 1000)
print('unmapped LU', collections.Counter(r['u'] for v in cells.values() for r in v)[-1])
