"""Step 45: small analyses quoted in the notes, saved as one reproducible script (they were first run interactively).

  A  llp_history_blend.csv      : same-year NISAR county estimate (LLP) blended with county history priors, 97 counties, 2026
  B  marshall_history.csv       : Marshall County SD corn+soy PP share 2015-2026 (the county every model misses)
  C  cdl_vs_fsa_level.csv       : USDA CDL fallow/idle share vs FSA PP share by ACRES, per S1 test region and year
  D  nisar_vs_s1_2026_<region>.csv : 2026 county estimates per S1 region: NISAR LLP vs Sentinel-1 trained on 2019+2020
       (only regions whose FSA 2026 county shares vary, sd > 1 point, the same rule as fig 13)
  E  s1_false_alarm_crops_105A024.csv : region 105A024, model trained on 2019 (corn/soy vs fallow labels) applied to 2020:
       what the fields it flagged as unplanted (EM probability > 0.5) actually grew in 2020 (USDA CDL), by acres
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
REGIONS = ("171D066", "070D067", "105A024")
for tag in REGIONS:
    if not (ROOT / f"data/regions/{tag}/s1stats_2019").exists():
        continue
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

# D) 2026, per region: NISAR LLP vs Sentinel-1 trained on past years
for tag in REGIONS:
    fx = TAB / f"s1_cross_{tag}_2019+2020_to_2026_allcrops_counties.csv"
    if not fx.exists():
        continue
    X = pd.read_csv(fx, dtype={"Unnamed: 0": str}).set_index("Unnamed: 0")
    if X.fsa_share.std() <= 0.01:
        print(f"D {tag}: FSA 2026 county shares {X.fsa_share.min():.4f}-{X.fsa_share.max():.4f} (sd {X.fsa_share.std():.4f}); "
              "too little spread to score a pattern")
        continue
    Q = P.reindex(X.index)
    ok = Q.LLP.notna()
    X, Q = X[ok], Q[ok]
    b = Q["Prevented Acres"] + Q["Planted Acres"]
    est = {"NISAR LLP (same year, other counties' FSA)": Q.LLP, "spatial baseline (needs same-year FSA)": Q.spatial,
           "S1 2019+2020 all crops, uncorrected": X["all | cross-year"], "S1 2019+2020 all crops, EM": X["all | cross-year + EM prior shift"],
           "S1 2019+2020 all crops, classify & count": X["all | cross-year, classify & count"]}
    D = pd.DataFrame([{"estimate": k, "n_counties": int(ok.sum()), "county_r": stats.pearsonr(v, X.fsa_share)[0],
                       "mae_pts": 100 * (v - X.fsa_share).abs().mean(), "pred_share": float(np.average(v, weights=b)),
                       "fsa_share": float(np.average(X.fsa_share, weights=b))} for k, v in est.items()])
    D.to_csv(TAB / f"nisar_vs_s1_2026_{tag}.csv", index=False)
    print(f"D {tag}", D.round(3).to_string(index=False), sep="\n")

# E) What were the 2020 false alarms? (105A024, trained on 2019 corn/soy-vs-fallow labels, EM-corrected)
CROP = {1: "corn", 5: "soybeans", 61: "fallow/idle", 23: "spring wheat", 24: "winter wheat", 28: "oats", 27: "rye",
        21: "barley", 36: "alfalfa", 37: "other hay", 42: "dry beans", 12: "sweet corn", 53: "peas", 6: "sunflower",
        176: "grass/pasture", 41: "sugarbeets"}
SMALL_GRAIN = {"spring wheat", "winter wheat", "oats", "rye", "barley"}
fp = ROOT / "data/processed/s1_field_pred_105A024_2019_to_2020.parquet"
if fp.exists():
    J = pd.read_parquet(fp).join(gpd.read_file(ROOT / "data/regions/105A024/fields.gpkg", ignore_geometry=True)
                                 .set_index("field_id")[["CDL2020"]], how="left")
    J["crop"] = pd.to_numeric(J.CDL2020, errors="coerce").map(lambda c: CROP.get(c, "other"))
    trio = ["46051", "46029", "46039"]  # Grant, Codington, Deuel SD: the three counties over-predicted in fig S
    rows = []
    for grp, g in (("Grant + Codington + Deuel SD", J[J.fips.isin(trio)]), ("other 21 counties", J[~J.fips.isin(trio)])):
        fl = g[g.p_em > 0.5]
        w = fl.groupby("crop").acres.sum() / fl.acres.sum()
        for crop, share in w.sort_values(ascending=False).items():
            rows.append({"group": grp, "fields": len(g), "flagged_acre_share": fl.acres.sum() / g.acres.sum(),
                         "crop_2020": crop, "share_of_flagged_acres": share, "small_grain": crop in SMALL_GRAIN})
    E = pd.DataFrame(rows)
    E.to_csv(TAB / "s1_false_alarm_crops_105A024.csv", index=False)
    print("E", E.groupby("group").head(8).round(3).to_string(index=False), sep="\n")
    print(E[E.small_grain].groupby("group").share_of_flagged_acres.sum().round(3).rename("small grains, share of flagged acres"))
