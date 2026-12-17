"""Step 65: data for the overview's new opening (site_v2/assets/intro/), the scene after the U-N-S-O-W-N splash (Will, Dec 16:
"we want something way more impressive for that first intro page ... keep it the same content on that first page").

Everything in the scene is the project's own data, placed in one flat frame of kilometres centred on the Dickey County window
(x east, z south; UTM zone 14N offsets, which over a few hundred km stay within a fraction of a percent of true distances):
  - radar_frame.webp: the whole NISAR frame 033A025 in the same two colours and stretch as step 48 (green = leaf echo HV on
    Jul 22, -27..-13 dB; blue = soil echo HH on May 23, -22..-6 dB), averaged from 20 m to ~133 m pixels in the stretched
    (dB) values, the way a GPU shrinks the 20 m window picture, so the two meet without a seam; alpha = where the frame has data.
  - radar_mid.webp: the 64 x 64 km around the window at 40 m, same colours, for the descent.
  - scene.json: the window (step 48's 20 x 20 km, read back from site_v2/assets/map/dickey.json), the frame outline, state
    borders (Census cartographic boundaries), the 12 counties of the frame with the out-of-county model's estimate
    (pred_share_prob, county_validation_v3.csv: Dickey 8.4%, the highest of the 12) and FSA's share.
  - noise.webp: 512 x 512 tileable noise (made here, no download) for the clouds the scene draws: R, A smooth multi-scale
    noise, G, B cellular noise for cumulus.
The fields themselves come from site_v2/assets/terrain.json (step 48).

Run with the project's environment:  .venv/bin/python scripts/65_intro_assets.py
"""
import json
import pathlib

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from PIL import Image
from pyproj import Transformer
from scipy.spatial import cKDTree

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "site_v2/assets/intro"
OUT.mkdir(parents=True, exist_ok=True)
PRE = ROOT / "data/interim/preview"
ll2utm = Transformer.from_crs(4326, 32614, always_xy=True)

# ---- the window (step 48) and the scene origin -------------------------------------------------------------------------
W = json.load(open(ROOT / "site_v2/assets/map/dickey.json"))
tl, tr, br, bl = [ll2utm.transform(*c) for c in W["corners"]]
wx0, wx1 = (tl[0] + bl[0]) / 2, (tr[0] + br[0]) / 2
wy1, wy0 = (tl[1] + tr[1]) / 2, (bl[1] + br[1]) / 2
E0, N0 = (wx0 + wx1) / 2, (wy0 + wy1) / 2
km = lambda x, y: (round((x - E0) / 1000, 3), round((N0 - y) / 1000, 3))     # UTM metres -> scene km (x east, z south)

# ---- the frame picture ---------------------------------------------------------------------------------------------------
z = np.load(PRE / "20260722_033A025.npz")
fx0, fy0, res = float(z["x0"]), float(z["y0"]), float(z["res"])
rows, cols = z["hv"].shape


def stretched(a, lo, hi):
    """dB stretch at full resolution, NaN kept (float32, one band at a time to keep memory down)"""
    a = a.astype(np.float32)
    with np.errstate(invalid="ignore", divide="ignore"):
        a = 10 * np.log10(np.clip(a, 1e-5, None))
    return np.clip((a - lo) / (hi - lo), 0, 1)


def shrink(a, size):
    """box-average a float array with NaNs to `size` (w, h), ignoring the NaNs; returns values and the valid share"""
    m = np.isfinite(a)
    v = np.where(m, a, 0).astype(np.float32)
    V = np.asarray(Image.fromarray(v, "F").resize(size, Image.BOX))
    M = np.asarray(Image.fromarray(m.astype(np.float32), "F").resize(size, Image.BOX))
    return np.where(M > 1e-3, V / np.maximum(M, 1e-3), 0), M


TW = 2048
TH = round(rows * TW / cols)
# a sharper picture of the 64 x 64 km around the window (40 m pixels), for the dive towards it
MK = 32000
mc0, mc1 = int((E0 - MK - fx0) / res), int((E0 + MK - fx0) / res)
mr0, mr1 = int((fy0 - (N0 + MK)) / res), int((fy0 - (N0 - MK)) / res)
MS = (mc1 - mc0) // 2
hv = z["hv"]
sG = stretched(hv, -27, -13)
G, mG = shrink(sG, (TW, TH))
mid_G, mmG = shrink(sG[mr0:mr1, mc0:mc1], (MS, MS))
del hv, z, sG
hh = np.load(PRE / "20260523_033A025.npz")["hh"]
sB = stretched(hh, -22, -6)
B, mB = shrink(sB, (TW, TH))
mid_B, mmB = shrink(sB[mr0:mr1, mc0:mc1], (MS, MS))
del hh, sB
mid_a = np.clip((np.minimum(mmG, mmB) - .35) / .3, 0, 1)
Image.fromarray((np.dstack([np.zeros_like(mid_G), mid_G, mid_B, mid_a]) * 255).round().astype(np.uint8), "RGBA").save(OUT / "radar_mid.webp", quality=80, method=6)
mid_box = [round((fx0 + mc0 * res - E0) / 1000, 3), round((fx0 + mc1 * res - E0) / 1000, 3), round((N0 - (fy0 - mr0 * res)) / 1000, 3), round((N0 - (fy0 - mr1 * res)) / 1000, 3)]
print(f"radar_mid.webp {MS}x{MS}, {(OUT / 'radar_mid.webp').stat().st_size / 1e3:.0f} kB, box km {mid_box}")
alpha = np.clip((np.minimum(mG, mB) - .35) / .3, 0, 1)
rgba = np.dstack([np.zeros_like(G), G, B, alpha])
Image.fromarray((rgba * 255).round().astype(np.uint8), "RGBA").save(OUT / "radar_frame.webp", quality=84, method=6)
fb = [round((fx0 - E0) / 1000, 3), round((fx0 + cols * res - E0) / 1000, 3), round((N0 - fy0) / 1000, 3), round((N0 - (fy0 - rows * res)) / 1000, 3)]
print(f"radar_frame.webp {TW}x{TH}, {(OUT / 'radar_frame.webp').stat().st_size / 1e3:.0f} kB, {cols * res / 1000 / TW * 1000:.0f} m pixels; frame box km {fb}")

# ---- outlines ------------------------------------------------------------------------------------------------------------
frames = json.load(open(ROOT / "site_v2/assets/map/frames.geojson"))
fr = next(f for f in frames["features"] if f["properties"]["frame"] == "033A025")
fgeom = shapely.geometry.shape(fr["geometry"])
fpoly = max(getattr(fgeom, "geoms", [fgeom]), key=lambda g: g.area)
frame_ring = [v for x, y in fpoly.exterior.coords[:-1] for v in km(*ll2utm.transform(x, y))]

C = gpd.read_file("zip://" + str(ROOT / "data/raw/census/cb_2024_us_county_500k.zip")).to_crs(32614)
ST = {"38": "North Dakota", "46": "South Dakota", "27": "Minnesota", "30": "Montana", "56": "Wyoming", "31": "Nebraska", "19": "Iowa", "55": "Wisconsin"}
states = C[C.STATEFP.isin(list(ST))].dissolve("STATEFP")
borders = shapely.line_merge(shapely.unary_union([g.boundary for g in states.geometry]).simplify(400))
lines = [[v for x, y in ln.coords for v in km(x, y)] for ln in getattr(borders, "geoms", [borders])]
labels = {}
for fp, nm in ST.items():
    p = states.loc[fp].geometry.representative_point() if fp not in ("38", "46", "27") else states.loc[fp].geometry.centroid
    labels[nm] = km(p.x, p.y)

cv = pd.read_csv(ROOT / "outputs/tables/county_validation_v3.csv", dtype={"fips": str}).set_index("fips")
twelve = C[C.GEOID.isin(cv.index)]
counties = []
for _, r in twelve.iterrows():
    g = r.geometry.simplify(150)
    polys = getattr(g, "geoms", [g])
    rings = [[v for x, y in p.exterior.coords[:-1] for v in km(x, y)] for p in polys]
    c = g.centroid
    counties.append({"fips": r.GEOID, "name": r.NAME, "est": round(float(cv.loc[r.GEOID, "pred_share_prob"]), 4),
                     "fsa": round(float(cv.loc[r.GEOID, "fsa_share"]), 4), "c": km(c.x, c.y), "rings": rings})
counties.sort(key=lambda c: -c["est"])
assert counties[0]["name"] == "Dickey" and round(counties[0]["est"], 3) == .084, counties[0]

S = {"note": "km, x east, z south, origin = centre of the 20 x 20 km Dickey County window (step 48); UTM 14N offsets",
     "origin_utm": [round(E0, 1), round(N0, 1)],
     "win": [round((wx0 - E0) / 1000, 3), round((wx1 - E0) / 1000, 3), round((N0 - wy1) / 1000, 3), round((N0 - wy0) / 1000, 3)],
     "frame_box": fb, "mid_box": mid_box, "frame": frame_ring, "states": lines, "labels": labels, "counties": counties}
json.dump(S, open(OUT / "scene.json", "w"), separators=(",", ":"))
print(f"scene.json {(OUT / 'scene.json').stat().st_size / 1e3:.0f} kB: {len(lines)} border lines, {len(counties)} counties "
      f"(top: {counties[0]['name']} {counties[0]['est']:.3f}, {counties[1]['name']} {counties[1]['est']:.3f}); window {S['win']}")

# ---- tileable noise for the clouds ---------------------------------------------------------------------------------------
rng = np.random.default_rng(65)
N = 512


def spectral(beta, lo=1):
    f = np.fft.fftfreq(N) * N
    k = np.sqrt(f[:, None] ** 2 + f[None, :] ** 2)
    amp = np.where(k >= lo, np.power(np.maximum(k, 1), -beta / 2), 0)
    ph = np.fft.fft2(rng.standard_normal((N, N)))
    a = np.real(np.fft.ifft2(ph * amp))
    return (a - a.min()) / (a.max() - a.min())


def worley(cells):
    pts = rng.random((cells * cells, 2)) * N
    t = cKDTree(pts, boxsize=N)
    yy, xx = np.mgrid[0:N, 0:N] + .5
    d, _ = t.query(np.c_[xx.ravel(), yy.ravel()] % N, k=1)
    d = d.reshape(N, N) / (N / cells)
    return 1 - np.clip(d / d.max(), 0, 1)


R_ = spectral(2.6, 2)
G_ = worley(10) ** 1.6
B_ = worley(28) ** 1.4
A_ = spectral(1.7, 6)
Image.fromarray((np.dstack([R_, G_, B_, A_]) * 255).round().astype(np.uint8), "RGBA").save(OUT / "noise.webp", quality=92, alpha_quality=92, method=6)
print(f"noise.webp {(OUT / 'noise.webp').stat().st_size / 1e3:.0f} kB")
