"""Step 48: data for the website's 3D scenes (site/assets/terrain.json, site/assets/terrain_radar.jpg, and for the MapLibre
maps site/assets/map/dickey.json, where that window sits in longitude/latitude).

The 20 x 20 km Dickey County window of fig 6 (same centre and colour stretch), exported without axes:
  - terrain_radar.jpg: the NISAR colour composite for the website, in two colours so it reads at a glance and uses no
    red: green = HV Jul 22 (leafy crops), blue = HH May 23 (wet ground); 20 m pixels. (Fig 6 in the report keeps the
    three-date composite: red = HV Jul 22, green = HV Jun 16, blue = HH May 23.)
  - terrain.json: every corn/soy field in the window (USDA Crop Sequence Boundaries, clipped, shrunk 12 m so
    neighbouring fields don't touch) in local km, with its out-of-county probability of never being planted;
    other cropland outlines; and where the window sits on the atlas map (site/assets/atlas.js units)
Run after step 11 (uses the same inputs) and step 46 (atlas units).
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from PIL import Image
from pyproj import Transformer

from ppdetect.extract import load_image

PROC, TAB, OUT = ROOT / "data/processed", ROOT / "outputs/tables", ROOT / "site/assets"
counties = gpd.read_file(PROC / "study_counties.gpkg").to_crs(32614)
fg = gpd.read_file(PROC / "fields.gpkg").to_crs(32614).set_index("field_id")
pred = pd.read_parquet(PROC / "field_predictions_v3.parquet")
cv = pd.read_csv(TAB / "county_validation_v3.csv", dtype={"fips": str})
f = fg.join(pred[["p_unplanted_loco"]], how="inner")

# same window as fig 6
imgs = {p.name[:8]: p for p in sorted((ROOT / "data/interim/preview").glob("*_033A025.npz"))}
hh_m, _, tr, _ = load_image(imgs["20260523"])
_, hv_jun, _, _ = load_image(imgs["20260616"])
_, hv_jul, _, _ = load_image(imgs["20260722"])
top = cv.sort_values("fsa_share", ascending=False).iloc[0]
sub = f[f.fips == top.fips]
hot = sub.sort_values("p_unplanted_loco", ascending=False).head(300).geometry.centroid
cx, cy = np.median(hot.x), np.median(hot.y)
half = 10000
c0, c1 = int((cx - half - tr.c) / tr.a), int((cx + half - tr.c) / tr.a)
r0, r1 = int((tr.f - (cy + half)) / -tr.e), int((tr.f - (cy - half)) / -tr.e)


def db(a): return 10 * np.log10(np.clip(a, 1e-5, None))
def st(a, lo, hi): return np.clip((a - lo) / (hi - lo), 0, 1)


jul, may = st(db(hv_jul[r0:r1, c0:c1]), -27, -13), st(db(hh_m[r0:r1, c0:c1]), -22, -6)
rgb = np.nan_to_num(np.dstack([np.zeros_like(jul), jul, may]))   # green = July canopy, blue = May wet ground
Image.fromarray((rgb * 255).round().astype(np.uint8)).save(OUT / "terrain_radar.jpg", quality=80, optimize=True)
x0, x1, y0, y1 = tr.c + c0 * tr.a, tr.c + c1 * tr.a, tr.f + r1 * tr.e, tr.f + r0 * tr.e
W, H = (x1 - x0) / 1000, (y1 - y0) / 1000
box = shapely.box(x0, y0, x1, y1)


def rings(g):
    out = []
    for p in getattr(g, "geoms", [g]):
        if p.geom_type != "Polygon" or p.area < 2000:
            continue
        for ring in [p.exterior, *p.interiors]:
            out.append([round(v, 2) for x, y in ring.coords[:-1] for v in ((x - x0) / 1000, (y1 - y) / 1000)])
    return out


def clip(gdf):
    g = gdf[gdf.intersects(box)].geometry.intersection(box).buffer(-12).simplify(10)
    return g[~g.is_empty]


F = clip(f)
fields = [{"p": round(float(f.p_unplanted_loco[i]), 3), "r": rings(g)} for i, g in F.items()]
fields = [x for x in fields if x["r"]]
O = clip(fg[~fg.index.isin(f.index)])
other = [r for g in O for r in [rings(g)] if r]

# where the window sits on the atlas map (same scaling as step 46)
G = gpd.read_file("zip://data/raw/census/cb_2024_us_county_500k.zip")
G = G[G.STATEFP.isin(["38", "46", "27"])].to_crs(5070)
G["geometry"] = shapely.coverage_simplify(G.geometry.values, 1000)
ax0, ay0, ax1, ay1 = G.total_bounds
k = 1000 / (ax1 - ax0)
t = Transformer.from_crs(32614, 5070, always_xy=True)
corners = [t.transform(x, y) for x, y in ((x0, y1), (x1, y1), (x1, y0), (x0, y0))]
atlas = [[round((X - ax0) * k, 2), round((ay1 - Y) * k, 2)] for X, Y in corners]

name = counties.loc[counties.fips == top.fips, "NAME"].iloc[0]
D = {"county": f"{name} County, ND", "fips": top.fips, "fsa_share": round(float(top.fsa_share), 4), "w_km": round(W, 3),
     "h_km": round(H, 3), "pmax_color": 0.6, "atlas_corners": atlas, "fields": fields, "other": other}
json.dump(D, open(OUT / "terrain.json", "w"), separators=(",", ":"))
# the same window for MapLibre: the radar image's four corners (TL, TR, BR, BL) in lon/lat; the map places the fields of
# terrain.json between them (UTM is so close to linear over 20 km that the error stays well under a metre)
(OUT / "map").mkdir(exist_ok=True)
ll = Transformer.from_crs(32614, 4326, always_xy=True)
corners_ll = [[round(v, 6) for v in ll.transform(x, y)] for x, y in ((x0, y1), (x1, y1), (x1, y0), (x0, y0))]
json.dump({"county": D["county"], "fips": top.fips, "fsa_share": D["fsa_share"], "corners": corners_ll, "pmax_color": 0.6,
           "fields": len(fields), "over50": int(sum(x["p"] > .5 for x in fields))}, open(OUT / "map/dickey.json", "w"), separators=(",", ":"))
p = np.array([x["p"] for x in fields])
print(f"{name}: {len(fields)} corn/soy fields ({(p > .5).sum()} with p > 0.5), {len(other)} other cropland rings; "
      f"window {W:.2f} x {H:.2f} km; terrain.json {(OUT / 'terrain.json').stat().st_size / 1e3:.0f} kB; atlas corners {atlas}")
