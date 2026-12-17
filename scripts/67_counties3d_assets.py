"""Step 67: the 3D county view on the Results page (site_v2). Dec 16 night it was drawn on the opening's curved Earth; Dec 17
(Will: "all sections need to be unique ... no 3d model reuse, no visuals reuse") it became a scale model on a table instead:
the three states cut like a puzzle map, one piece per county with a seam between them. So each county's outline is pulled in
by 0.8 km (a 1.6 km seam between neighbours), and the lines where the three states meet are written for the slab's top.

Frame: kilometres, x east, z south, origin = the centre of the 20 x 20 km Dickey County window (step 65's scene.json origin,
UTM 14N offsets), the site's one frame for its maps.

  site_v2/assets/c3d/counties.json
    counties  every county of North Dakota, South Dakota and Minnesota (206): its outline pulled in 0.8 km, simplified to
              300 m, 0.1 km steps (rings), with the numbers the page already shows (site_v2/assets/map/counties.geojson, from
              step 49): in the 2026 NISAR test (t26) and its FSA share (f26) and estimate (e26); in the 2019 Sentinel-1 test
              (t19, f19, e19)
    borders   the lines where North Dakota, South Dakota and Minnesota meet; labels for the three

    .venv/bin/python scripts/67_counties3d_assets.py
"""
import json
import pathlib

import geopandas as gpd
import shapely

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "site_v2/assets/c3d"
OUT.mkdir(parents=True, exist_ok=True)
S = json.load(open(ROOT / "site_v2/assets/intro/scene.json"))
E0, N0 = S["origin_utm"]
km = lambda x, y: (round((x - E0) / 1000, 1), round((N0 - y) / 1000, 1))

G = json.load(open(ROOT / "site_v2/assets/map/counties.geojson"))
P = {f["properties"]["fips"]: f["properties"] for f in G["features"]}
C = gpd.read_file("zip://" + str(ROOT / "data/raw/census/cb_2024_us_county_500k.zip")).to_crs(32614)
C = C[C.STATEFP.isin(["38", "46", "27"])]
assert len(C) == len(P) == 206, (len(C), len(P))

counties = []
for _, r in C.sort_values("GEOID").iterrows():
    p = P[r.GEOID]
    g = r.geometry.buffer(-800, join_style="mitre").simplify(300)      # the seam: 0.8 km in from every edge
    polys = sorted(getattr(g, "geoms", [g]), key=lambda q: -q.area)
    rings = []
    for q in polys:
        if q.area < 2e6 and rings:      # drop specks (islands under 2 km2) once the county has its main shape
            continue
        pts = [v for x, y in q.exterior.coords[:-1] for v in km(x, y)]
        rings.append(pts)
    c = r.geometry.representative_point()
    o = {"fips": r.GEOID, "name": p["name"], "st": p["st"], "c": km(c.x, c.y), "rings": rings}
    for k in ("t26", "f26", "e26", "t19", "f19", "e19"):
        o[k] = round(float(p[k]), 4) if k[0] != "t" else int(p[k])
    counties.append(o)

# where the three states meet (from the same county shapes, dissolved), as polylines for the top of the slab
ST = C.dissolve("STATEFP").geometry
borders = []
for a, b in (("38", "46"), ("38", "27"), ("46", "27")):
    m = shapely.line_merge(ST[a].boundary.intersection(ST[b].boundary))
    for ln in getattr(m, "geoms", [m]):
        if ln.length > 1000:
            borders.append([v for x, y in ln.simplify(300).coords for v in km(x, y)])
assert borders, "no shared state borders found"

t26 = [c for c in counties if c["t26"]]
t19 = [c for c in counties if c["t19"]]
assert len(t26) == 97 and len(t19) == 39, (len(t26), len(t19))
xs = [v for c in t26 + t19 for r in c["rings"] for v in r[0::2]]
zs = [v for c in t26 + t19 for r in c["rings"] for v in r[1::2]]
D = {"note": "km, x east, z south, origin = the opening's (scene.json): centre of the Dickey County window; UTM 14N offsets",
     "origin_utm": S["origin_utm"], "tested_box": [min(xs), max(xs), min(zs), max(zs)],
     "borders": borders, "labels": {k: S["labels"][k] for k in ("North Dakota", "South Dakota", "Minnesota")},
     "counties": counties}
json.dump(D, open(OUT / "counties.json", "w"), separators=(",", ":"))
top = max(t26, key=lambda c: c["f26"])
print(f"counties.json {(OUT / 'counties.json').stat().st_size / 1e3:.0f} kB: {len(counties)} counties, {len(t26)} in 2026, "
      f"{len(t19)} in 2019; {len(borders)} border lines; tested box {D['tested_box']}; highest 2026 FSA share {top['name']} {top['f26']}")
