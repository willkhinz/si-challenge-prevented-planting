"""Step 83: the pictures on the layers of the stack on the How it's built page (site_arbiter/built.html), one per pipeline step.

All of them are one real 10 km square of Sargent County, North Dakota: x 590-600 km, y 5090-5100 km in UTM zone 14N. That
is one of the model's own neighbor squares (src/ppdetect/features.py compares each field with the median field of its
10 km cell, cells at multiples of 10 km), so the "neighbors" layer is exactly what the model compared. Layers:
  radar_00..17   NISAR leaf echo (HV, dB) on each of the 18 passes, Mar 12 - Oct 14 (data/interim/preview)
  fields         USDA NASS Crop Sequence Boundaries: every farmed field (grey), 2026 corn and soybean fields (white)
  nbr            each corn and soybean field's July leaf echo minus its square's median field (table_033A025):
                 cyan the further below its neighbors, grey at or above them
  labels         Sentinel-2 greenness on Jun 30 (data/interim/s2img), and the fields picked as examples of "unplanted"
                 (field_predictions_v3: label), purple
  chance         the chance each field was never planted, from the model which never saw Sargent County
                 (p_unplanted_loco), in the Counties page's blue steps (<2, 2-5, 5-10, 10-20, 20-50, 50%+)
Writes PNGs to data/interim/built/ (scripts/built_scene/stack.py puts them on the layers). No numbers are shown.
"""
import pathlib

import geopandas as gpd
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data/interim/built"
OUT.mkdir(parents=True, exist_ok=True)
X0, Y1, SIDE = 590_000, 5_100_000, 10_000          # the square: x 590-600 km, y 5090-5100 km
GX0, GY0, RES = 367_520, 5_284_240, 20               # the 20 m grid every pass was put on (preview npz x0, y0, res)
R0, C0 = (GY0 - Y1) // RES, (X0 - GX0) // RES
NPX = SIDE // RES                                    # 500 x 500 grid squares
N = 2048                                             # texture size
SS = 2                                               # drawn at 2x, then shrunk, for smooth edges


def hexc(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))


BG = hexc("#0b0b0c")
CH = [hexc(c) for c in ("#1b2a3d", "#1d4775", "#1d64b8", "#0a84ff", "#3ea8ff", "#8fd8ff")]
BINS = [0.02, 0.05, 0.10, 0.20, 0.50]

# ---------- the radar: 18 passes, leaf echo in dB ----------
dates = sorted(p.name[:8] for p in (ROOT / "data/interim/preview").glob("*_033A025.npz"))
assert len(dates) == 18, dates
for i, d in enumerate(dates):
    z = np.load(ROOT / f"data/interim/preview/{d}_033A025.npz")
    assert int(z["x0"]) == GX0 and int(z["y0"]) == GY0 and int(z["res"]) == RES
    hv = z["hv"][R0:R0 + NPX, C0:C0 + NPX].astype("f4")
    db = 10 * np.log10(np.clip(hv, 1e-5, None))
    v = np.clip((db + 25) / 15, 0, 1) ** 0.95                 # -25 dB black ... -10 dB white
    rgb = np.stack([v * .90 + .03, v * .94 + .03, v * .98 + .04], -1)
    rgb[~np.isfinite(hv)] = .02
    Image.fromarray((np.clip(rgb, 0, 1) * 255).astype("u1")).resize((1024, 1024), Image.BICUBIC).save(OUT / f"radar_{i:02d}.png")
print("radar:", len(dates), "passes,", dates[0], "-", dates[-1])

# ---------- the fields in the square ----------
fields = gpd.read_file(ROOT / "data/processed/fields.gpkg", bbox=(X0, Y1 - SIDE, X0 + SIDE, Y1)).set_index("field_id")
pred = pd.read_parquet(ROOT / "data/processed/field_predictions_v3.parquet")
tab = pd.read_parquet(ROOT / "data/processed/table_033A025.parquet")
tab.index = tab.index.str.replace("033A025_", "").astype(int)
cs = fields.index.isin(pred.index)                   # 2026 corn and soybean fields (the 54,414 the model scored)
print("fields touching the square:", len(fields), "| corn and soybean:", int(cs.sum()))


def rings(geom):
    polys = getattr(geom, "geoms", [geom])
    for p in polys:
        yield [((x - X0) / SIDE * N * SS, (Y1 - y) / SIDE * N * SS) for x, y in p.exterior.coords], \
              [[((x - X0) / SIDE * N * SS, (Y1 - y) / SIDE * N * SS) for x, y in r.coords] for r in p.interiors]


def canvas(bg=BG, base=None):
    im = base.resize((N * SS, N * SS), Image.BICUBIC) if base is not None else Image.new("RGB", (N * SS, N * SS), bg)
    return im, ImageDraw.Draw(im)


def poly(dr, geom, fill=None, line=None, w=0, hole=BG):
    for ext, holes in rings(geom):
        if fill is not None:
            dr.polygon(ext, fill=fill)
            for h in holes:
                dr.polygon(h, fill=hole)
        if line is not None and w:
            dr.line(ext + [ext[0]], fill=line, width=w, joint="curve")


def save(im, name):
    im.resize((N, N), Image.LANCZOS).save(OUT / f"{name}.png")
    print("wrote", name)


# fields: every farmed field outlined in grey, the corn and soybean fields filled and outlined in white
im, dr = canvas()                                     # fills first, then every outline on top
for fid, g in fields[~cs].geometry.items():
    poly(dr, g, fill=hexc("#151517"))
for fid, g in fields[cs].geometry.items():
    poly(dr, g, fill=hexc("#232326"))
for fid, g in fields[~cs].geometry.items():
    poly(dr, g, line=hexc("#5a5a5e"), w=4)
for fid, g in fields[cs].geometry.items():
    poly(dr, g, line=hexc("#f5f5f7"), w=6)
save(im, "fields")

# neighbors: July leaf echo minus the square's median field, cyan below the neighbors
rel = tab["L_hv_db_rel_jul"]
im, dr = canvas()
for fid, g in fields[~cs].geometry.items():
    poly(dr, g, fill=hexc("#121214"))
n_rel = 0
for fid, g in fields[cs].geometry.items():
    r = rel.get(fid, np.nan)
    if not np.isfinite(r):
        poly(dr, g, fill=hexc("#1c1c1e"), line=BG, w=3)
        continue
    n_rel += 1
    t = float(np.clip(-r / 4.5, 0, 1)) ** 0.8                # 0 dB or above: grey; 4.5 dB or more below: full cyan
    poly(dr, g, fill=mix(hexc("#3a3a3c"), hexc("#64d2ff"), t), line=BG, w=3)
save(im, "nbr")
print("  fields with a July value:", n_rel)

# examples: Sentinel-2 greenness on Jun 30 (dark to green), the "unplanted" examples in purple
s2 = np.load(ROOT / "data/interim/s2img/20260630.npz")
assert int(s2["x0"]) == GX0 and int(s2["y0"]) == GY0 and int(s2["res"]) == RES
nd = s2["ndvi"][R0:R0 + NPX, C0:C0 + NPX].astype("f4")
t = np.clip((np.nan_to_num(nd, nan=0.1) - 0.1) / 0.8, 0, 1)[..., None]
lo, hi = np.array(hexc("#07110a"), "f4"), np.array(hexc("#30d158"), "f4") * 0.62
base = Image.fromarray(np.clip(lo + (hi - lo) * t ** 1.6, 0, 255).astype("u1"))
im, dr = canvas(base=base)
lab = pred["label"]
ex = [fid for fid in fields.index[cs] if lab.get(fid) == "unplanted"]
for fid in ex:
    poly(dr, fields.geometry[fid], fill=hexc("#bf5af2"), line=hexc("#f5f5f7"), w=5, hole=hexc("#bf5af2"))
save(im, "labels")
print("  examples of unplanted in the square:", len(ex))

# chance: the model which never saw Sargent County
p = pred["p_unplanted_loco"]
im, dr = canvas()
for fid, g in fields[~cs].geometry.items():
    poly(dr, g, fill=hexc("#121214"))
for fid, g in fields[cs].geometry.items():
    v = p.get(fid, np.nan)
    c = hexc("#1c1c1e") if not np.isfinite(v) else CH[int(np.searchsorted(BINS, v, side="right"))]
    poly(dr, g, fill=c, line=BG, w=3)
save(im, "chance")
