"""Step 46: rebuild the website drafts' assets from the result tables and figures (site/assets/, site/v3.html).

  - web-sized copies of outputs/figures/fig*.png (max 1800 px wide; fig7 is left out, the drafts draw their own pipeline)
  - radar_dickey.jpg / prob_dickey.png: the two 20 x 20 km panels of fig6
  - data.json for the interactive draft (v3): forecast by year, 97-county NISAR results, L- vs C-band, no-label counties
  - site/v3.html = site/v3.src.html with data.json inlined (so it works as a single file)
Run after any step that changes these tables or figures.
"""
import glob
import json
import os
import pathlib

import geopandas as gpd
import pandas as pd
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
os.chdir(ROOT)
OUT = "site/assets/"
os.makedirs(OUT, exist_ok=True)

im = Image.open("outputs/figures/fig6_radar_change.png").convert("RGB")
im.crop((20, 180, 865, 1025)).save(OUT + "radar_dickey.jpg", quality=86, optimize=True)
im.crop((1035, 180, 1880, 1025)).save(OUT + "prob_dickey.png", optimize=True)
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
D["forecast"] = [{"year": int(y), "fsa": round(c.fsa_total[y] / 1e6, 3), "forecast": round(c.pred_total[y] / 1e6, 3),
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

src = open("site/v3.src.html").read()
assert "__DATA__" in src
open("site/v3.html", "w").write(src.replace("__DATA__", open(OUT + "data.json").read()))
print("data.json", os.path.getsize(OUT + "data.json"), "bytes; counties", len(D["counties"]), "; no-label county-years",
      len(D["nolabel"]), "; missing names", int(P.NAME.isna().sum()))
