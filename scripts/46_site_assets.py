"""Step 46: rebuild the website drafts' assets from the result tables and figures (site/assets/, site/v3.html).

  - web-sized copies of outputs/figures/fig*.png (max 1800 px wide; fig7 is left out, the drafts draw their own pipeline)
  - radar_dickey.jpg / prob_dickey.png: the two 20 x 20 km panels of fig6, recoloured for the website (which uses no
    red): the radar in two colours, green = HV Jul 22 (leafy crops) and blue = HH May 23 (wet ground), like step 48's
    terrain_radar.jpg; the probability on the site's blue scale (light = unlikely, dark = likely never planted)
  - data.json for the interactive draft (v3): forecast by year, 97-county NISAR results, L- vs C-band, no-label counties
  - data.js: the same data as window.PP_DATA, plus NISAR pass dates and the early-season tables (for the current drafts)
  - atlas.js: window.PP_ATLAS, simplified county outlines of ND, SD and MN (Albers, SVG path strings) with the 2026 NISAR
    and 2019 Sentinel-1 county results, NISAR frame outlines and state outlines (for the map draft)
  - site/archive/v3.html = site/archive/v3.src.html with data.json inlined (an earlier draft; works as a single file)
Run after any step that changes these tables or figures.
"""
import glob
import json
import os
import pathlib

import geopandas as gpd
import pandas as pd
import shapely
import matplotlib
import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
os.chdir(ROOT)
OUT = "site/assets/"
os.makedirs(OUT, exist_ok=True)

im = Image.open("outputs/figures/fig6_radar_change.png").convert("RGB")
# radar panel: fig6 has red = HV Jul 22, green = HV Jun 16, blue = HH May 23; keep July (as green) and May (blue)
rad = np.asarray(im.crop((20, 180, 865, 1025)))
Image.fromarray(np.dstack([np.zeros_like(rad[..., 0]), rad[..., 0], rad[..., 2]])).save(OUT + "radar_dickey.jpg", quality=86, optimize=True)
# probability panel: every pixel on fig6's RdYlGn_r scale moves to the same place on the site's blue scale (results.js RAMP)
prob = np.asarray(im.crop((1035, 180, 1880, 1025))).astype(np.float32)
ts = np.linspace(0, 1, 64); ref = np.array([matplotlib.colormaps["RdYlGn_r"](t)[:3] for t in ts]) * 255
RAMP = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
rc = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in RAMP], np.float32)
blue = np.stack([np.interp(ts, np.linspace(0, 1, len(RAMP)), rc[:, k]) for k in range(3)], 1)
px = prob.reshape(-1, 3); d = ((px[:, None, :] - ref[None]) ** 2).sum(-1); j = d.argmin(1)
on = np.sqrt(d[np.arange(len(j)), j]) < 40                      # only colours on the scale (not white, grey, outlines)
px[on] = blue[j[on]]
# edge pixels are a mix of a scale colour, fig6's green field outline O and white: solve the mix, swap in the blue
# colour and a slate outline, so no red or green fringe survives (Will, Dec 4: no red anywhere)
O, O2, W = np.array([79, 128, 105], np.float32), np.array([90, 105, 125], np.float32), np.full(3, 255, np.float32)
rest = np.where(~on & (px.max(1) - px.min(1) > 20))[0]
if len(rest):
    q = px[rest] - W                                                   # (n, 3)
    A = np.stack([ref - W, np.broadcast_to(O - W, ref.shape)], -1)      # (64, 3, 2): columns for the scale colour and the outline
    best = np.full(len(rest), np.inf); out = px[rest].copy()
    for k in range(len(ref)):
        ab = np.clip(np.linalg.lstsq(A[k], q.T, rcond=None)[0].T, 0, 1)  # (n, 2) shares of scale colour and outline
        s = ab.sum(1, keepdims=True); ab = np.where(s > 1, ab / s, ab)
        res = ((q - ab @ A[k].T) ** 2).sum(1); m = res < best
        best[m] = res[m]; out[m] = W + ab[m, :1] * (blue[k] - W) + ab[m, 1:] * (O2 - W)
    px[rest] = out
Image.fromarray(px.reshape(prob.shape).round().astype(np.uint8)).save(OUT + "prob_dickey.png", optimize=True)
for f in sorted(glob.glob("outputs/figures/fig*.png")):
    n = os.path.basename(f)
    if n.startswith("fig7"):
        continue
    g = Image.open(f).convert("RGB")
    w, h = g.size
    s = min(1.0, 1800 / w)
    if s < 1:
        g = g.resize((int(w * s), int(h * s)), Image.LANCZOS)
    g.quantize(colors=256, method=Image.Quantize.MEDIANCUT).save(OUT + n, optimize=True)

D = {}
R = pd.read_csv("outputs/tables/forecast_multiyear.csv")
A = R[R.counties == "all"]
c = A[(A.model == "combined (rain pattern, SMAP total)") & (A.cutoff == "Jul 5")].set_index("test_year")
s = A[(A.model == "SMAP + history") & (A.cutoff == "Jul 5")].set_index("test_year")
h = A[A.model == "history (mean of past years)"].set_index("test_year")
# Yearly totals: the mean of the five seeds (seed 0 + seeds/1-4), as the papers and site text quote (2019: 4.6M).
_runs = [R] + [pd.read_csv(f"outputs/tables/seeds/forecast_multiyear_seed{i}.csv") for i in range(1, 5)]
tot = pd.concat([r[(r.counties == "all") & (r.model == "combined (rain pattern, SMAP total)") & (r.cutoff == "Jul 5")]
                 .set_index("test_year").pred_total for r in _runs], axis=1).mean(axis=1)
D["forecast"] = [{"year": int(y), "fsa": round(c.fsa_total[y] / 1e6, 3), "forecast": round(tot[y] / 1e6, 3),
                  "history": round(h.pred_total[y] / 1e6, 3), "r_forecast": round(c.r[y], 3), "r_smap": round(s.r[y], 3),
                  "r_history": round(h.r[y], 3)} for y in c.index]
P = pd.read_csv("outputs/tables/llp_county_predictions.csv", dtype={"fips": str})
cty = gpd.read_file("zip://data/raw/census/cb_2024_us_county_500k.zip", ignore_geometry=True)
cty["fips"] = cty.STATEFP + cty.COUNTYFP
P = P.merge(cty[["fips", "NAME", "STUSPS"]], on="fips", how="left")
P["acres"] = P["Prevented Acres"] + P["Planted Acres"]
D["counties"] = [{"name": f"{n} {st}", "fsa": round(f, 4), "nisar": round(l, 4), "spatial": round(sp, 4), "optical": round(o, 4),
                  "acres": int(a), "frame": fr}
                 for n, st, f, l, sp, o, a, fr in zip(P.NAME, P.STUSPS, P.f, P.LLP, P.spatial, P.optical, P.acres, P.frame)]
# L- vs C-band county r at four horizons (fig 9; checked against its table in audit pass 3)
D["lvc"] = [{"h": "Full season", "L": 0.904, "C": 0.854}, {"h": "Through Jun 30", "L": 0.860, "C": 0.730},
            {"h": "Through May 15", "L": 0.787, "C": 0.677}, {"h": "Through Apr 30", "L": 0.770, "C": 0.557}]
# full precision: rounding near-zero years to 4 decimals broke the correlations in v3's table
C = pd.read_csv("outputs/tables/two_stage_counties.csv")
D["nolabel"] = [{"region": r, "year": int(y), "fsa": float(f), "radar": float(e), "forecast": float(fc), "history": float(hi)}
                for r, y, f, e, fc, hi in zip(C.region, C.year, C.fsa, C.radar_em, C.forecast, C.history)]
json.dump(D, open(OUT + "data.json", "w"), separators=(",", ":"))

src = open("site/archive/v3.src.html").read()
assert "__DATA__" in src
open("site/archive/v3.html", "w").write(src.replace("__DATA__", open(OUT + "data.json").read()))

# --- data.js: everything above plus the season timeline, for the current drafts ---
T = pd.read_csv("outputs/tables/l_vs_c_timeline.csv")
D["passes"] = T[T.sensor.str.startswith("NISAR")].date.tolist()
D["lvc_timeline"] = [{"sensor": a, "date": b, "auc": round(c, 3)} for a, b, c in zip(T.sensor, T.date, T.auc)]
E = pd.read_csv("outputs/tables/time_to_detect_county_v3.csv")
D["early12"] = [{"cutoff": a, "n": int(b), "r": round(c, 3)} for a, b, c in zip(E.cutoff, E.n_dates, E.county_r)]
E = pd.read_csv("outputs/tables/llp_early.csv")
E = E[E.inputs == "NISAR+OPERA"]
D["early97"] = [{"cutoff": a, "r": round(b, 3), "acres": int(c)} for a, b, c in zip(E.cutoff, E.r, E.pred_total)]
open(OUT + "data.js", "w").write("window.PP_DATA=" + json.dumps(D, separators=(",", ":")) + ";\n")

# --- atlas.js: county outlines + results for the map draft ---
G = gpd.read_file("zip://data/raw/census/cb_2024_us_county_500k.zip")
G["fips"] = G.STATEFP + G.COUNTYFP
G = G[G.STATEFP.isin(["38", "46", "27"])].to_crs(5070)
G["geometry"] = shapely.coverage_simplify(G.geometry.values, 1000)  # shared borders stay shared
x0, y0, x1, y1 = G.total_bounds
k = 1000 / (x1 - x0)
H = round((y1 - y0) * k)


def path(geom):
    polys = getattr(geom, "geoms", [geom])
    out = []
    for p in polys:
        for ring in [p.exterior, *p.interiors]:
            xy = [f"{(x - x0) * k:.1f},{(y1 - y) * k:.1f}" for x, y in ring.coords[:-1]]
            out.append("M" + "L".join(xy) + "Z")
    return "".join(out)


s19 = {}
for tag in ("171D066", "070D067", "105A024"):
    Q = pd.read_csv(f"outputs/tables/s1_{tag}_2019_counties.csv", dtype={"fips": str})
    for f, fs, rr, cd in zip(Q.fips, Q.fsa_share, Q["neighbor-relative"], Q.cdl_share):
        s19[f] = {"fsa": round(fs, 4), "radar": round(rr, 4), "cdl": round(cd, 4), "region": tag}
n26 = {f: {"fsa": round(a, 4), "nisar": round(b, 4), "acres": int(c), "frame": fr}
       for f, a, b, c, fr in zip(P.fips, P.f, P.LLP, P.acres, P.frame)}
A = {"w": 1000, "h": H, "counties": [], "frames": [], "states": []}
for f, nm, st, g in zip(G.fips, G.NAME, G.STUSPS, G.geometry):
    c = {"fips": f, "name": nm, "st": st, "d": path(g)}
    if f in n26:
        c["n26"] = n26[f]
    if f in s19:
        c["s19"] = s19[f]
    A["counties"].append(c)
F = G[G.fips.isin(n26)].copy()
F["frame"] = F.fips.map(lambda f: n26[f]["frame"])
for fr, g in F.dissolve("frame").geometry.items():
    A["frames"].append({"id": fr, "d": path(g)})
for st, g in G.dissolve("STUSPS").geometry.items():
    A["states"].append({"st": st, "d": path(g)})
open(OUT + "atlas.js", "w").write("window.PP_ATLAS=" + json.dumps(A, separators=(",", ":")) + ";\n")
print("atlas.js", os.path.getsize(OUT + "atlas.js"), "bytes;", len(A["counties"]), "counties,", sum("n26" in c for c in A["counties"]),
      "with NISAR 2026,", sum("s19" in c for c in A["counties"]), "with Sentinel-1 2019;", len(A["frames"]), "frames; height", H)
print("data.json", os.path.getsize(OUT + "data.json"), "bytes; counties", len(D["counties"]), "; no-label county-years",
      len(D["nolabel"]), "; missing names", int(P.NAME.isna().sum()))
