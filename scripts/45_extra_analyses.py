"""Step 45: small analyses quoted in the notes, saved as one reproducible script (they were first run interactively).

  A  llp_history_blend.csv      : same-year NISAR county estimate (LLP) blended with county history priors, 97 counties, 2026
  B  marshall_history.csv       : Marshall County SD corn+soy PP share 2015-2026 (the county every model misses)
  C  cdl_vs_fsa_level.csv       : USDA CDL fallow/idle share vs FSA PP share by ACRES, per S1 test region and year
  D  nisar_vs_s1_2026_171D066.csv : 2026 county estimates in region 171D066: NISAR LLP vs Sentinel-1 trained on 2019+2020
Every number is printed with the table it comes from.
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy import stats

from ppdetect.fsa import load_county_crop

TAB = ROOT / "outputs/tables"
pd.set_option("display.width", 200)


def shares(year):
    f = load_county_crop(year)
    cs = f[f.Crop.isin(["CORN", "SOYBEANS"])].groupby("fips")[["Prevented Acres", "Planted Acres"]].sum()
    return cs["Prevented Acres"] / cs.sum(axis=1), cs


# A) LLP + history priors
P = pd.read_csv(TAB / "llp_county_predictions.csv", dtype={"fips": str}).set_index("fips")
S = pd.DataFrame({y: shares(y)[0] for y in range(2015, 2026)})
P["last"] = S[2025].reindex(P.index)
P["hist_mean"] = S.mean(axis=1).reindex(P.index)
P["hist_median"] = S.median(axis=1).reindex(P.index)
base = P["Prevented Acres"] + P["Planted Acres"]
est = {"LLP (satellite)": P.LLP, "last year": P["last"], "median 2015-25": P.hist_median, "mean 2015-25": P.hist_mean,
       "(LLP + last)/2": (P.LLP + P["last"]) / 2, "(LLP + median)/2": (P.LLP + P.hist_median) / 2,
       "(LLP + last + median)/3": (P.LLP + P["last"] + P.hist_median) / 3}
A = pd.DataFrame([{"estimate": k, "county_r": stats.pearsonr(v, P.f)[0], "mae_pts": 100 * (v - P.f).abs().mean(),
                   "pred_acres": float((v * base).sum()), "fsa_acres": float(P["Prevented Acres"].sum())} for k, v in est.items()])
A.to_csv(TAB / "llp_history_blend.csv", index=False)
print("A", A.round(3).to_string(index=False), sep="\n")

# B) Marshall County SD
B = pd.DataFrame({"year": range(2015, 2027), "pp_share": [shares(y)[0].get("46091", np.nan) for y in range(2015, 2027)]})
B.to_csv(TAB / "marshall_history.csv", index=False)
h = B[B.year < 2026].pp_share
print("B", B.round(3).T.to_string(), f"mean 2015-25 {h.mean():.3f}, median {h.median():.3f}", sep="\n")

# C) CDL fallow vs FSA PP, by acres (fields that were corn/soy/fallow the year before)
rows = []
for tag in ("171D066", "070D067"):
    f = gpd.read_file(ROOT / f"data/regions/{tag}/fields.gpkg", ignore_geometry=True)
    for y in (2019, 2020):
        c = f[[f"CDL{y - 1}", f"CDL{y}"]].apply(pd.to_numeric, errors="coerce")
        m = c[f"CDL{y - 1}"].isin([1, 5, 61])
        cdl = float(np.average(c.loc[m, f"CDL{y}"] == 61, weights=f.acres[m]))
        s, cs = shares(y)
        fps = f.fips.unique()
        fsa = float(cs.reindex(fps)["Prevented Acres"].sum() / cs.reindex(fps).sum().sum())
        rows.append({"region": tag, "year": y, "cdl_fallow_acres_share": cdl, "fsa_pp_share": fsa,
                     "cdl_fallow_field_share": float((c.loc[m, f"CDL{y}"] == 61).mean())})
C = pd.DataFrame(rows)
C.to_csv(TAB / "cdl_vs_fsa_level.csv", index=False)
print("C", C.round(3).to_string(index=False), sep="\n")

# D) 2026, region 171D066: NISAR LLP vs Sentinel-1 trained on past years
X = pd.read_csv(TAB / "s1_cross_171D066_2019+2020_to_2026_allcrops_counties.csv", dtype={"Unnamed: 0": str}).set_index("Unnamed: 0")
Q = P.reindex(X.index)
b = Q["Prevented Acres"] + Q["Planted Acres"]
est = {"NISAR LLP (same year, other counties' FSA)": Q.LLP, "spatial baseline (needs same-year FSA)": Q.spatial,
       "S1 2019+2020 all crops, uncorrected": X["all | cross-year"], "S1 2019+2020 all crops, EM": X["all | cross-year + EM prior shift"],
       "S1 2019+2020 all crops, classify & count": X["all | cross-year, classify & count"]}
D = pd.DataFrame([{"estimate": k, "county_r": stats.pearsonr(v, X.fsa_share)[0], "mae_pts": 100 * (v - X.fsa_share).abs().mean(),
                   "pred_share": float(np.average(v, weights=b)), "fsa_share": float(np.average(X.fsa_share, weights=b))} for k, v in est.items()])
D.to_csv(TAB / "nisar_vs_s1_2026_171D066.csv", index=False)
print("D", D.round(3).to_string(index=False), sep="\n")
