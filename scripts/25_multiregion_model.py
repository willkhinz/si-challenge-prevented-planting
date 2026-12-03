"""Step 25: one model across all regions (13 NISAR frames, ~100 counties in ND/SD/MN).

Tests
 A. County-grouped 10-fold CV: each county predicted by a model that never saw it.
 B. Leave-one-frame-out: hold out a whole NISAR frame (different orbit, dates, geometry).
 C. Feature sets: L (NISAR backscatter), SM (NISAR soil moisture), W (surface water), and combos.
 D. Baselines: optical-label share itself; field-history-only model.
County metrics vs FSA corn+soy prevented-planting share: Pearson r (with bootstrap CI), Spearman, MAE (acres).
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.model_selection import GroupKFold

from ppdetect.fsa import load_county_crop
from ppdetect.harmonized import build_region_table
from ppdetect.models import metrics, xgb_model
from ppdetect.region import Region

PROC = ROOT / "data" / "processed"
TAB = ROOT / "outputs" / "tables"
REGIONS = ["033A025", "105A025", "105A026", "171D066", "070D066", "105A024", "134A024", "171D064", "070D067",
           "099D064", "027D064", "134A025", "134A026"]
rng = np.random.default_rng(5)

tables = []
for tag in REGIONS:
    r = Region(tag)
    if not r.ids_file.exists() or not list(r.s2_dir.glob("*.parquet")):
        print("skip (not ready):", tag)
        continue
    p = PROC / f"table_{tag}.parquet"
    T = build_region_table(r)
    T.to_parquet(p)
    tables.append(T)
    print(tag, T.shape, "labeled", int(T.y.notna().sum()), "pos", int((T.y == 1).sum()), flush=True)
T = pd.concat(tables)
T = T[T.filter(like="L_hv_db").notna().any(axis=1)]
print("ALL", T.shape, "counties", T.fips.nunique())

fsa = load_county_crop(2026)
cs = fsa[fsa.fips.isin(T.fips.unique()) & fsa.Crop.isin(["CORN", "SOYBEANS"])].groupby("fips")[["Prevented Acres", "Planted Acres"]].sum()
cs["fsa_share"] = cs["Prevented Acres"] / (cs["Prevented Acres"] + cs["Planted Acres"])
cs["base_ac"] = cs["Prevented Acres"] + cs["Planted Acres"]

L_cols = [c for c in T.columns if c.startswith("L_")]
SM_cols = [c for c in T.columns if c.startswith("sm")]
W_cols = [c for c in T.columns if c.startswith(("s1_water", "hls_water"))]
COH_cols = [c for c in T.columns if c.startswith("coh")]
H_cols = ["n_fallow_years", "fallow_2019", "fallow_2020"]
SETS = {"L": L_cols, "SM": SM_cols, "L+SM": L_cols + SM_cols, "L+SM+W": L_cols + SM_cols + W_cols, "history": H_cols}
if COH_cols:
    SETS.update({"COH": COH_cols, "L+COH": L_cols + COH_cols, "SM+COH": SM_cols + COH_cols,
                 "L+SM+W+COH": L_cols + SM_cols + W_cols + COH_cols})
FINAL = "L+SM+W+COH" if COH_cols else "L+SM+W"


def county_eval(pred, tag):
    sh = T.assign(p=pred).groupby("fips").apply(lambda d: (d.acres * d.p).sum() / d.acres.sum()).rename("s")
    j = cs.join(sh, how="inner")
    j["pred_ac"] = j.s * j.base_ac
    boots = []
    for _ in range(2000):
        i = rng.integers(0, len(j), len(j))
        boots.append(stats.pearsonr(j.fsa_share.iloc[i], j.s.iloc[i])[0])
    return j, {"model": tag, "n_counties": len(j), "r": stats.pearsonr(j.fsa_share, j.s)[0],
               "r_ci95": [float(np.nanpercentile(boots, 2.5)), float(np.nanpercentile(boots, 97.5))],
               "spearman": stats.spearmanr(j.fsa_share, j.s)[0], "r_acres": stats.pearsonr(j["Prevented Acres"], j.pred_ac)[0],
               "pred_total_ac": j.pred_ac.sum(), "fsa_total_ac": j["Prevented Acres"].sum(),
               "mae_ac": float((j.pred_ac - j["Prevented Acres"]).abs().mean())}


Lab = T[T.y.notna()]
res, county_tables = [], {}

# A. county-grouped 10-fold
gkf = GroupKFold(n_splits=10)
for name, cols in SETS.items():
    pred = pd.Series(np.nan, index=T.index)
    oof = pd.Series(np.nan, index=Lab.index)
    for tr_idx, te_idx in gkf.split(Lab, Lab.y, Lab.fips):
        tr = Lab.iloc[tr_idx]
        test_counties = Lab.iloc[te_idx].fips.unique()
        m = xgb_model()
        m.fit(tr[cols], tr.y)
        te_all = T[T.fips.isin(test_counties)]
        pred[te_all.index] = m.predict_proba(te_all[cols])[:, 1]
        oof[Lab.index[te_idx]] = m.predict_proba(Lab.iloc[te_idx][cols])[:, 1]
    j, row = county_eval(pred, f"{name} | county 10-fold")
    row.update({f"field_{k}": v for k, v in metrics(Lab.y, oof).items() if k in ("roc_auc", "pr_auc", "f1", "precision", "recall")})
    res.append(row)
    county_tables[name] = j
    if name == FINAL:
        T["p_final_cv"] = pred
    print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in row.items()}, flush=True)

# B. leave-one-frame-out (best feature set + L only)
for name in ("L", FINAL):
    cols = SETS[name]
    pred = pd.Series(np.nan, index=T.index)
    for reg in T.region.unique():
        tr = Lab[Lab.region != reg]
        m = xgb_model()
        m.fit(tr[cols], tr.y)
        te = T[T.region == reg]
        pred[te.index] = m.predict_proba(te[cols])[:, 1]
    j, row = county_eval(pred, f"{name} | leave-one-frame-out")
    res.append(row)
    print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in row.items()}, flush=True)

# D. optical label share itself (the 'teacher')
lab_share = Lab.groupby("fips").apply(lambda d: (d.acres * d.y).sum() / d.acres.sum()).rename("s")
jj = cs.join(lab_share, how="inner")
res.append({"model": "optical labels (teacher)", "n_counties": len(jj), "r": stats.pearsonr(jj.fsa_share, jj.s)[0],
            "spearman": stats.spearmanr(jj.fsa_share, jj.s)[0]})

out = pd.DataFrame(res)
out.to_csv(TAB / "multiregion_results.csv", index=False)
county_tables[FINAL].join(T.groupby("fips").NAME.first()).to_csv(TAB / "multiregion_county_validation.csv")
T[["region", "fips", "NAME", "acres", "y", "p_final_cv"]].to_parquet(PROC / "multiregion_predictions.parquet")
print(out.round(3).to_string(index=False))
