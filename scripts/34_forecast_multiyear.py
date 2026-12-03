"""Step 34: a real early-warning test. Learn from PAST years only, predict a year the model has never seen.

Data: every county in ND, SD, MN; years 2015-2026. Target: FSA corn+soy prevented-planting share (final January
release; Nov 10 release for 2026). Inputs: SMAP L4 soil moisture per county, windowed means of root-zone moisture,
root-zone percentile (vs. that place's climatology) and surface moisture, using only data through a cutoff date.

Validation
  forward  : for each test year Y >= 2019, train on years < Y only (what an agency could have done that June)
  2026     : train 2015-2025, predict 2026 (also scored on the 97 NISAR-study counties)
Baselines (no satellite data): the county's average PP share in the training years ("history"), and last year's share.
Model: XGBoost regression on the share, weighted by county corn+soy acres. County ids and year are NOT inputs.
Output: outputs/tables/forecast_multiyear.csv, forecast_2026_counties.csv, forecast_county_preds.csv (all test years)
"""
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import pandas as pd
import xgboost as xgb
from scipy import stats

from ppdetect.fsa import load_county_crop

SM = ROOT / "data/processed/smap_county"
TAB = ROOT / "outputs/tables"
SEED = int(os.environ.get("SEED", 0))  # seed-sensitivity check: SEED=1,2,... writes to outputs/tables/seeds/
OUT = TAB if SEED == 0 else TAB / "seeds"
OUT.mkdir(exist_ok=True)
WIN = {"apr": ("0401", "0430"), "may1": ("0501", "0520"), "may2": ("0521", "0610"), "jun": ("0611", "0705"), "jul": ("0706", "0731")}
CUT = {"Jun 10": ["apr", "may1", "may2"], "Jul 5": ["apr", "may1", "may2", "jun"], "Jul 31": list(WIN)}

rows = []
for p in sorted(SM.glob("*.parquet")):
    y = int(p.stem)
    S = pd.read_parquet(p)
    F = {}
    for v in ("sm_rootzone", "sm_rootzone_pctl", "sm_surface"):
        for w, (a, b) in WIN.items():
            c = [k for k in S.columns if k.startswith(v + "_2") and a <= k[-4:] <= b]
            F[f"{v}_{w}"] = S[c].mean(axis=1)
    F = pd.DataFrame(F)
    fsa = load_county_crop(y)
    cs = fsa[fsa.Crop.isin(["CORN", "SOYBEANS"])].groupby("fips")[["Prevented Acres", "Planted Acres"]].sum()
    cs["base"] = cs.sum(axis=1)
    cs["share"] = cs["Prevented Acres"] / cs.base
    rows.append(F.join(cs, how="inner").assign(year=y))
D = pd.concat(rows).reset_index()
VI = ROOT / "data/processed/viirs_county.parquet"
vi_cols = {}
if VI.exists():  # VIIRS greenness anomalies on cropland (step 36); composite start day -> available ~16 days later
    V = pd.read_parquet(VI)
    V["year"] = V.year.astype(int)
    D = D.merge(V, on=["fips", "year"], how="left")
    vi_cols = {"Jun 10": [], "Jul 5": [c for c in V.columns if c.endswith(("_161", "_169"))],
               "Jul 31": [c for c in V.columns if c.startswith("vi_")]}
RN = ROOT / "data/processed/imerg_county.parquet"
rain_cols = {}
if RN.exists():  # IMERG Late Run rainfall (step 37), windows ending before each cutoff
    D = D.merge(pd.read_parquet(RN), on=["fips", "year"], how="left")
    early = ["rain_fall", "rain_mar", "rain_apr", "rain_may1", "rain_may2", "rain_heavy_spring"]
    rain_cols = {"Jun 10": early, "Jul 5": early + ["rain_jun"], "Jul 31": early + ["rain_jun", "rain_jul"]}
SN = ROOT / "data/processed/snodas_county.parquet"
snow_cols = []
if SN.exists():  # NOAA SNODAS snow water equivalent Mar 1 / Mar 15 / Apr 1 (step 40): known before every cutoff
    D = D.merge(pd.read_parquet(SN), on=["fips", "year"], how="left")
    snow_cols = ["swe_mar01", "swe_mar15", "swe_apr01"]
# A July forecaster doesn't know this year's final corn+soy acreage (it comes from the same FSA report as the answer),
# so acres-weighting at forecast time uses the county's PREVIOUS-year base ("base_known"); the true base is only used
# to compute FSA's own total for scoring.
D = D.sort_values(["fips", "year"])
D["base_known"] = D.groupby("fips").base.shift(1)
D["base_known"] = D.base_known.fillna(D.groupby("fips").base.transform("median"))
D = D[D.base_known >= 5000]  # counties with meaningful corn+soy area (known in advance)
print("county-years:", len(D), "years:", sorted(D.year.unique()), flush=True)
study = set(pd.read_csv(TAB / "llp_county_predictions.csv", dtype=str).iloc[:, 0])


def fit_predict(tr, te, cols):
    m = xgb.XGBRegressor(n_estimators=400, max_depth=3, learning_rate=0.03, subsample=0.8, colsample_bytree=0.8,
                         min_child_weight=5, reg_lambda=5.0, objective="reg:squarederror", n_jobs=6, random_state=SEED)
    m.fit(tr[cols], tr.share, sample_weight=np.sqrt(tr.base))
    return np.clip(m.predict(te[cols]), 0, 1)


def score(te, pred, name, year, cut, subset="all"):
    t = te.assign(pred=pred)
    if subset == "study":
        t = t[t.fips.isin(study)]
    if len(t) < 5 or t.share.std() == 0:
        return None
    return {"model": name, "test_year": year, "cutoff": cut, "counties": subset, "n": len(t),
            "r": stats.pearsonr(t.share, t.pred)[0], "spearman": stats.spearmanr(t.share, t.pred)[0],
            "mae_pts": 100 * (t.share - t.pred).abs().mean(),
            "pred_total": float((t.pred * t.base_known).sum()), "fsa_total": float(t["Prevented Acres"].sum())}


res, keep = [], []
for Y in sorted(D.year.unique()):
    if Y < 2019:
        continue
    tr, te = D[D.year < Y], D[D.year == Y]
    hist = tr.groupby("fips").share.mean()
    last = D[D.year == Y - 1].set_index("fips").share
    # history for a training row = that county's mean share in the OTHER training years (no own-year leak)
    g = tr.groupby("fips").share
    n_ = tr.fips.map(g.count())
    loo = (tr.fips.map(g.sum()) - tr.share) / (n_ - 1).replace(0, np.nan)
    trh = tr.assign(hist_share=loo.fillna(tr.share.mean()))
    teh = te.assign(hist_share=te.fips.map(hist).fillna(hist.mean()))
    for subset in (["all", "study"] if Y == 2026 else ["all"]):
        res.append(score(te, te.fips.map(hist).fillna(hist.mean()).to_numpy(), "history (mean of past years)", Y, "-", subset))
        res.append(score(te, te.fips.map(last).fillna(hist.mean()).to_numpy(), "last year", Y, "-", subset))
        for cut, ws in CUT.items():
            sm = [c for c in D.columns if any(c.endswith("_" + w) for w in ws) and c.startswith("sm_")]
            rn, vi = rain_cols.get(cut, []), vi_cols.get(cut, [])
            sets = {"SMAP forecast": sm, "SMAP + history": sm + ["hist_share"]}
            if rn:
                sets["rain + history"] = rn + ["hist_share"]
                sets["SMAP + rain + history"] = sm + rn + ["hist_share"]
            if vi:
                sets["SMAP + VIIRS + history"] = sm + vi + ["hist_share"]
            if rn and snow_cols:
                sets["SMAP + rain + snow + history"] = sm + rn + snow_cols + ["hist_share"]
            if rn and vi:
                sets["SMAP + rain + VIIRS + history"] = sm + rn + vi + ["hist_share"]
            preds = {}
            for name, cols in sets.items():
                preds[name] = fit_predict(trh, teh, cols)
                res.append(score(te, preds[name], name, Y, cut, subset))
            if "SMAP + rain + history" in preds:
                # two-stage: county PATTERN from the rain model, region TOTAL from SMAP + history
                pat, tot = preds["SMAP + rain + history"], preds["SMAP + history"]
                k = (tot * te.base_known).sum() / max((pat * te.base_known).sum(), 1.0)
                preds["combined (rain pattern, SMAP total)"] = np.clip(pat * k, 0, 1)
                res.append(score(te, preds["combined (rain pattern, SMAP total)"], "combined (rain pattern, SMAP total)", Y, cut, subset))
            if "SMAP + rain + snow + history" in preds:
                pat = preds["SMAP + rain + snow + history"]
                k = (tot * te.base_known).sum() / max((pat * te.base_known).sum(), 1.0)
                preds["combined (rain+snow pattern, SMAP total)"] = np.clip(pat * k, 0, 1)
                res.append(score(te, preds["combined (rain+snow pattern, SMAP total)"], "combined (rain+snow pattern, SMAP total)", Y, cut, subset))
            if subset == "all":
                keep.append(te[["fips", "year", "share", "base", "base_known", "Prevented Acres"]].assign(
                    cutoff=cut, history=te.fips.map(hist).to_numpy(), **{k.replace(" ", "_"): v for k, v in preds.items()}))
R = pd.DataFrame([r for r in res if r])
R.to_csv(OUT / ("forecast_multiyear.csv" if SEED == 0 else f"forecast_multiyear_seed{SEED}.csv"), index=False)
if keep and SEED == 0:
    K = pd.concat(keep)
    K[K.year == 2026].to_csv(TAB / "forecast_2026_counties.csv", index=False)
    K.to_csv(TAB / "forecast_county_preds.csv", index=False)  # every forward test year (2019-2026)
pd.set_option("display.width", 200)
print(R.round(3).to_string(index=False))
s = R[(R.counties == "all") & (R.test_year < 2026)].groupby(["model", "cutoff"])[["r", "spearman", "mae_pts"]].mean()
print("\nmean over forward test years 2019-2025:\n", s.round(3).to_string())
