"""Step 68: real data for the Story page's five pipeline steps in 3D (site_v2/js/3d/pipe3d.js; Will, Dec 17: "every section
needs to be entirely unique", so no step reuses the opening's Dickey County radar picture).

One 10 x 10 km square of the 20 m grid carries steps 2 to 4, chosen from the first 12 counties away from the opening's
20 x 20 km Dickey window: the square with the most corn and soybean fields whose leaf echo on May 23 stood at least 3 dB
above the typical field of the square (soaked ground), so the comparison in step 4 has something to show. The squares are
the model's own: 500 x 500 pixels of the grid (src/ppdetect/pixels.py, _tile_median_subtract).

  site_v2/assets/pipe/passes.webp  the square on all 18 passes (leaf echo, HV, dB -30..-5 as grey), 200 x 200 px each (50 m),
                                   6 across, 3 down, in date order
  site_v2/assets/pipe/pipe.json    kilometres in the site's frame (x east, z south, origin = the centre of the Dickey window,
                                   UTM 14N offsets, as assets/c3d/counties.json):
       dak      North and South Dakota's counties (outlines simplified to 500 m)
       twelve   the 12 test counties (name, state, outline)
       frame    the outline of NISAR frame 033A025
       tile     the square [x0, x1, z0, z1]; county it lies in; dates of the 18 passes
       pix      step 3: 120 x 120 pixels (2.4 km) around the centre field: May 23 leaf echo of each pixel (0-255 for -30..-5 dB)
                and which field it belongs to (0 = not a corn or soybean field), with each field's mean
       nbr      step 4: the whole square at 80 m (125 x 125): which field each cell belongs to, and each field's May 23 leaf
                echo minus the typical (median) field of the square, in tenths of a dB; the centre field

    .venv/bin/python scripts/68_pipeline_assets.py
"""
import base64
import io
import json
import pathlib

import geopandas as gpd
import numpy as np
import pandas as pd
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
INT, PROC = ROOT / "data/interim", ROOT / "data/processed"
OUT = ROOT / "site_v2/assets/pipe"
OUT.mkdir(parents=True, exist_ok=True)
S = json.load(open(ROOT / "site_v2/assets/intro/scene.json"))
E0, N0 = S["origin_utm"]
DATES = ["0312", "0324", "0405", "0417", "0429", "0511", "0523", "0604", "0616", "0628", "0710", "0722", "0815", "0827", "0908",
         "0920", "1002", "1014"]
TILE, NC = 500, 13568

z = np.load(INT / "preview/20260523_033A025.npz")
X0, Y0, RES = float(z["x0"]), float(z["y0"]), float(z["res"])
km = lambda col, row: (round((X0 + col * RES - E0) / 1000, 3), round((N0 - (Y0 - row * RES)) / 1000, 3))

# ---- fields: where each sits on the grid, its May 23 leaf echo, and that against the typical field of its square ----
fields = gpd.read_file(PROC / "fields.gpkg", ignore_geometry=True)[["field_id", "fips", "NAME"]].set_index("field_id")
fid = np.load(INT / "pixels/field_id.npy", mmap_mode="r")
flat = np.load(INT / "pixels/flat_index.npy", mmap_mode="r")
n = np.bincount(fid, minlength=fid.max() + 1).astype(np.float64)
rows = np.bincount(fid, weights=(flat // NC).astype(np.float64), minlength=n.size)
cols = np.bincount(fid, weights=(flat % NC).astype(np.float64), minlength=n.size)
fs = pd.read_parquet(INT / "fieldstats/20260523_033A025.parquet").set_index("field_id")
F = fields.join(fs[["hv_db"]], how="inner")
F = F[n[F.index] > 0]
F["r"], F["c"] = rows[F.index] / n[F.index], cols[F.index] / n[F.index]
F["tile"] = (F.r // TILE).astype(int) * 1000 + (F.c // TILE).astype(int)
F["rel"] = F.hv_db - F.groupby("tile").hv_db.transform("median")
F["px"] = n[F.index]
# the opening's Dickey window (20 x 20 km around the origin) is left out; a square has to be inside the test counties
x_km = (X0 + F.c * RES - E0) / 1000
z_km = (N0 - (Y0 - F.r * RES)) / 1000
F["dickey_win"] = (x_km.abs() < 16) & (z_km.abs() < 16)
T = F.groupby("tile").agg(nf=("rel", "size"), soaked=("rel", lambda v: int((v >= 3).sum())), dw=("dickey_win", "any"), fips=("fips", lambda v: v.mode()[0]))
T = T[(T.nf >= 150) & ~T.dw].sort_values("soaked", ascending=False)
print(T.head(6))
tile = int(T.index[0]); tr, tc = divmod(tile, 1000); r0, c0 = tr * TILE, tc * TILE
FT = F[F.tile == tile]
county = fields.loc[FT.index].NAME.mode()[0]
print(f"square {tile}: rows {r0}-{r0 + TILE}, cols {c0}-{c0 + TILE}, {len(FT)} fields, {int((FT.rel >= 3).sum())} soaked, mostly {county}")

# ---- step 2: the square on every pass ----
T2 = 200
atlas = Image.new("L", (6 * T2, 3 * T2))
for k, d in enumerate(DATES):
    hv = np.load(INT / f"preview/2026{d}_033A025.npz")["hv"][r0:r0 + TILE, c0:c0 + TILE].astype(np.float32)
    db = 10 * np.log10(np.clip(hv, 1e-5, None))
    g = np.clip((db + 30) / 25, 0, 1)
    im = Image.fromarray((g * 255).round().astype(np.uint8)).resize((T2, T2), Image.LANCZOS)   # 50 m, so 18 fit one picture
    atlas.paste(im, ((k % 6) * T2, (k // 6) * T2))
atlas.save(OUT / "passes.webp", quality=72, method=6)

ids = np.load(INT / "field_ids_20m.npy", mmap_mode="r")
hv23 = np.load(INT / "preview/20260523_033A025.npz")["hv"]

# ---- step 3: pixels around the centre field (a soaked one, near the middle of the square, a good size) ----
cand = FT[(FT.rel >= 3) & (FT.px >= 250)].copy()
cand["d"] = np.hypot(cand.r - (r0 + TILE / 2), cand.c - (c0 + TILE / 2))
cf = int(cand.sort_values("d").index[0]); cr, cc = int(round(F.loc[cf, "r"])), int(round(F.loc[cf, "c"]))
W = 120; pr0, pc0 = cr - W // 2, cc - W // 2
pid = np.asarray(ids[pr0:pr0 + W, pc0:pc0 + W]).copy()
pid[~np.isin(pid, F.index.values)] = 0                                     # corn and soybean fields of the 12 counties only
pdb = 10 * np.log10(np.clip(hv23[pr0:pr0 + W, pc0:pc0 + W].astype(np.float32), 1e-5, None))
q = lambda v: np.clip((v + 30) / 25 * 255, 0, 255).round().astype(np.uint8)
loc = {f: k + 1 for k, f in enumerate(sorted(set(pid.ravel()) - {0}))}
lid = np.vectorize(lambda f: loc.get(f, 0))(pid).astype(np.uint16)
means = [int(q(np.array(10 * np.log10(np.mean(10 ** (pdb[pid == f] / 10)))))) for f in sorted(loc)]   # mean of the power, in dB
enc = lambda a: base64.b64encode(np.ascontiguousarray(a).tobytes()).decode()
pix = {"w": W, "v": enc(q(pdb)), "f": enc(lid), "means": means, "centre": loc[cf], "origin": km(pc0, pr0), "px_km": RES / 1000}

# ---- step 4: the whole square at 80 m, each field's echo against the typical field ----
sid = np.asarray(ids[r0:r0 + TILE:4, c0:c0 + TILE:4]).copy()
sid[~np.isin(sid, FT.index.values)] = 0
loc4 = {f: k + 1 for k, f in enumerate(sorted(set(sid.ravel()) - {0}))}
lid4 = np.vectorize(lambda f: loc4.get(f, 0))(sid).astype(np.uint16)
rel4 = [int(round(float(FT.loc[f, "rel"]) * 10)) for f in sorted(loc4)]
nbr = {"w": TILE // 4, "f": enc(lid4), "rel": rel4, "centre": loc4.get(cf, 0), "origin": km(c0, r0), "cell_km": 4 * RES / 1000}

# ---- step 1 and 5: outlines (true outlines this time, not the results page's seamed pieces) ----
C = gpd.read_file("zip://" + str(ROOT / "data/raw/census/cb_2024_us_county_500k.zip")).to_crs(32614)
kmxy = lambda x, y: (round((x - E0) / 1000, 2), round((N0 - y) / 1000, 2))
def rings(g):
    out = []
    for p in sorted(getattr(g, "geoms", [g]), key=lambda q: -q.area):
        if p.area < 4e6 and out: continue
        out.append([v for x, y in p.exterior.coords[:-1] for v in kmxy(x, y)])
    return out
dak = [rings(r.geometry.simplify(500)) for _, r in C[C.STATEFP.isin(["38", "46"])].iterrows()]
twelve = [{"name": c["name"], "fips": c["fips"], "st": "SD" if c["fips"].startswith("46") else "ND", "rings": c["rings"]} for c in S["counties"]]
x0k, z0k = km(c0, r0); x1k, z1k = km(c0 + TILE, r0 + TILE)
D = {"note": "km, x east, z south, origin = centre of the Dickey County window (UTM 14N offsets), as assets/c3d/counties.json",
     "dak": [r for c in dak for r in c], "twelve": twelve, "frame": S["frame"],
     "tile": {"box": [x0k, x1k, z0k, z1k], "county": county, "fields": int(len(FT)), "soaked": int((FT.rel >= 3).sum()), "dates": ["2026-" + d[:2] + "-" + d[2:] for d in DATES]},
     "pix": pix, "nbr": nbr}
json.dump(D, open(OUT / "pipe.json", "w"), separators=(",", ":"))
print(f"pipe.json {(OUT / 'pipe.json').stat().st_size / 1e3:.0f} kB, passes.webp {(OUT / 'passes.webp').stat().st_size / 1e3:.0f} kB; "
      f"square box {D['tile']['box']}, centre field {cf} ({F.loc[cf, 'rel']:+.1f} dB, {int(F.loc[cf, 'px'])} px), step 3 has {len(loc)} fields, step 4 {len(loc4)}")
