"""Step 39: does the radar method work in a big prevented-planting year? Sentinel-1, 2019, region 171D066.

Fields: CSB fields that grew corn or soybeans in 2018 (CDL 2018 = 1 or 5).
Field truth (independent of radar): USDA Cropland Data Layer 2019 class 61 'fallow/idle cropland' = not planted;
  CDL 2019 corn or soybeans = planted. Other 2019 classes are left out of field scores (kept in county totals).
County truth: FSA 2019 final corn+soy prevented-planting share.

Tests
  1. single features: AUC of each C-band window feature (absolute dB and neighbor-relative) vs CDL truth
  2. models, leave-one-county-out (10 counties): XGBoost on (a) neighbor-relative only, (b) absolute only, (c) all
     -> field AUC, and county share (acre-weighted mean probability) vs FSA
Output: outputs/tables/s1_<region>_<year>_feature_auc.csv, _models.csv, _counties.csv
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import pandas as pd
import xgboost as xgb
from scipy import stats
from sklearn.metrics import roc_auc_score

from ppdetect.fsa import load_county_crop
from ppdetect.harmonized import radar_harmonized
from ppdetect.labels_v2 import cell_of
from ppdetect.region import Region

TAG = sys.argv[1] if len(sys.argv) > 1 else "171D066"
YEAR = int(sys.argv[2]) if len(sys.argv) > 2 else 2019
TAB = ROOT / "outputs/tables"
r = Region(TAG)
fg = r.fields()
fg = fg.to_crs(fg.estimate_utm_crs())
cdl = fg[[f"CDL{YEAR - 1}", f"CDL{YEAR}"]].apply(pd.to_numeric, errors="coerce")
fg = fg[cdl[f"CDL{YEAR - 1}"].isin([1, 5])].set_index("field_id")
now = cdl.loc[cdl[f"CDL{YEAR - 1}"].isin([1, 5]), f"CDL{YEAR}"].to_numpy()
y = pd.Series(np.where(now == 61, 1.0, np.where(np.isin(now, [1, 5]), 0.0, np.nan)), index=fg.index)
cell = cell_of(pd.DataFrame({"x": fg.geometry.centroid.x, "y": fg.geometry.centroid.y}, index=fg.index))
F = radar_harmonized(r, cell, "s1", YEAR)
T = F.join(fg[["fips", "NAME", "acres"]], how="inner").join(y.rename("y"))
print(f"{TAG} {YEAR}: {len(T):,} fields ({T.y.notna().sum():,} with CDL truth, {T.y.mean():.1%} fallow/idle)", flush=True)

# 1) single-feature AUCs
feat = [c for c in F.columns if c.startswith("C_")]
L = T[T.y.notna()]
rows = []
for c in feat:
    m = L[c].notna()
    if m.sum() < 500:
        continue
    a = roc_auc_score(L.y[m], L[c][m])
    rows.append({"feature": c, "auc": max(a, 1 - a), "direction": "higher=unplanted" if a > 0.5 else "lower=unplanted",
                 "kind": "neighbor-relative" if "rel" in c else "absolute", "n": int(m.sum())})
A = pd.DataFrame(rows).sort_values("auc", ascending=False)
A.to_csv(TAB / f"s1_{TAG}_{YEAR}_feature_auc.csv", index=False)
print(A.head(15).round(3).to_string(index=False), flush=True)

# 2) leave-one-county-out models
sets = {"neighbor-relative": [c for c in feat if "rel" in c], "absolute": [c for c in feat if "rel" not in c], "all": feat}
counties = sorted(T.fips.unique())
mrows, crow = [], {}
for name, cols in sets.items():
    p = pd.Series(np.nan, index=T.index)
    for f in counties:
        tr = T[(T.fips != f) & T.y.notna()]
        m = xgb.XGBClassifier(n_estimators=300, max_depth=4, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8,
                              reg_lambda=5.0, n_jobs=6, eval_metric="logloss")
        m.fit(tr[cols], tr.y)
        te = T.fips == f
        p[te] = m.predict_proba(T.loc[te, cols])[:, 1]
    ok = T.y.notna()
    T["p_" + name] = p
    crow[name] = T.groupby("fips").apply(lambda g: np.average(g["p_" + name], weights=g.acres), include_groups=False)
    mrows.append({"features": name, "field_auc": roc_auc_score(T.y[ok], p[ok]), "n_features": len(cols)})

fsa = load_county_crop(YEAR)
cs = fsa[fsa.Crop.isin(["CORN", "SOYBEANS"])].groupby("fips")[["Prevented Acres", "Planted Acres"]].sum()
C = pd.DataFrame(crow)
C["cdl_share"] = T.groupby("fips").apply(lambda g: np.average((g.y == 1), weights=g.acres), include_groups=False)
C["fsa_share"] = (cs["Prevented Acres"] / cs.sum(axis=1)).reindex(C.index)
C["name"] = T.groupby("fips").NAME.first()
C.to_csv(TAB / f"s1_{TAG}_{YEAR}_counties.csv")
for mr in mrows:
    mr["county_r_vs_fsa"] = stats.pearsonr(C[mr["features"]], C.fsa_share)[0]
    mr["county_mae_pts_vs_fsa"] = 100 * (C[mr["features"]] - C.fsa_share).abs().mean()
M = pd.DataFrame(mrows)
M.to_csv(TAB / f"s1_{TAG}_{YEAR}_models.csv", index=False)
print(M.round(3).to_string(index=False))
print("CDL fallow share vs FSA share, county r:", round(stats.pearsonr(C.cdl_share, C.fsa_share)[0], 3))
print(C.round(3).to_string())
