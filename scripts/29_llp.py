"""Step 29: learn from FSA county proportions (LLP) vs. learn from optical labels, across all ready regions.

Validation: county-grouped 10-fold (held-out counties' FSA numbers are never used) and leave-one-frame-out.
Models
  optical   : XGBoost on optical 'behind neighbors' labels (the method so far)
  LLP       : county proportions only
  LLP+opt   : county proportions + lam * optical labels
Baselines (no satellite data)
  spatial   : inverse-distance-weighted FSA share of training counties (is it just geography?)
  frame mean: mean FSA share of training counties in the same NISAR frame
Features: NISAR L-band + soil moisture + coherence + water (harmonized windows). No coordinates.
Output: outputs/tables/llp_results.csv, outputs/tables/llp_county_predictions.csv
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.model_selection import GroupKFold

from ppdetect.fsa import load_county_crop
from ppdetect.llp import fit_llp, predict_llp
from ppdetect.models import xgb_model

PROC, TAB = ROOT / "data/processed", ROOT / "outputs/tables"
tabs = sorted(PROC.glob("table_*.parquet"))
T = pd.concat([pd.read_parquet(p) for p in tabs])
T = T[T.filter(like="L_hv_db").notna().any(axis=1)]
fsa = load_county_crop(2026)
cs = fsa[fsa.fips.isin(T.fips.unique()) & fsa.Crop.isin(["CORN", "SOYBEANS"])].groupby("fips")[["Prevented Acres", "Planted Acres"]].sum()
cs["f"] = cs["Prevented Acres"] / (cs["Prevented Acres"] + cs["Planted Acres"])
T = T[T.fips.isin(cs.index)]
print("regions", T.region.nunique(), "counties", T.fips.nunique(), "fields", len(T), flush=True)

cty = gpd.read_file(f"zip://{ROOT}/data/raw/census/cb_2024_us_county_500k.zip")
cty["fips"] = cty.STATEFP + cty.COUNTYFP
cen = cty.set_index("fips").to_crs(5070).geometry.centroid
cen = pd.DataFrame({"x": cen.x, "y": cen.y}).reindex(cs.index)
frame_of = T.groupby("fips").region.agg(lambda s: s.value_counts().index[0])

feat = [c for c in T.columns if c.startswith(("L_", "sm", "coh", "s1_water", "hls_water"))]
counties = cs.index.to_numpy()
FOLDS = 10
LLP_VARIANTS = [("LLP", 0.0), ("LLP+opt 0.02", 0.02), ("LLP+opt 0.05", 0.05), ("LLP+opt 0.2", 0.2)]
rng = np.random.default_rng(0)
perm = rng.permutation(len(counties))
fold_of = pd.Series(perm % FOLDS, index=counties)


def county_share(df, p):
    return df.assign(p=p).groupby("fips").apply(lambda d: (d.acres * d.p).sum() / d.acres.sum())


def summarize(name, pred_share):
    j = cs.join(pred_share.rename("s"), how="inner").dropna()
    boots = [stats.pearsonr(*j.iloc[i][["f", "s"]].T.values)[0] for i in (rng.integers(0, len(j), len(j)) for _ in range(1000))]
    row = {"model": name, "n": len(j), "r": stats.pearsonr(j.f, j.s)[0], "r_lo": np.nanpercentile(boots, 2.5),
           "r_hi": np.nanpercentile(boots, 97.5), "spearman": stats.spearmanr(j.f, j.s)[0],
           "mae_share_pts": 100 * (j.f - j.s).abs().mean(),
           "r_acres": stats.pearsonr(j["Prevented Acres"], j.s * (j["Prevented Acres"] + j["Planted Acres"]))[0],
           "pred_total": (j.s * (j["Prevented Acres"] + j["Planted Acres"])).sum(), "fsa_total": j["Prevented Acres"].sum()}
    print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in row.items()}, flush=True)
    return row


def run(split_name, test_sets):
    """test_sets: list of arrays of held-out county fips."""
    preds = {k: pd.Series(np.nan, index=cs.index) for k in ["optical"] + [n for n, _ in LLP_VARIANTS] + ["spatial", "frame mean"]}
    for test in test_sets:
        trc = np.setdiff1d(counties, test)
        tr, te = T[T.fips.isin(trc)], T[T.fips.isin(test)]
        lab = tr[tr.y.notna()]
        m = xgb_model()
        m.fit(lab[feat], lab.y)
        preds["optical"][test] = county_share(te, m.predict_proba(te[feat])[:, 1]).reindex(test).values
        for name, lam in LLP_VARIANTS:
            b = fit_llp(tr[feat], tr.fips, tr.acres, cs.f, tr.y if lam else None, lam=lam)
            preds[name][test] = county_share(te, predict_llp(b, te[feat])).reindex(test).values
        # baselines from training counties' FSA numbers
        for c in test:
            d = np.hypot(cen.loc[trc].x - cen.loc[c].x, cen.loc[trc].y - cen.loc[c].y)
            wgt = 1 / np.maximum(d, 1000) ** 2
            preds["spatial"][c] = np.sum(wgt * cs.f.loc[trc]) / np.sum(wgt)
            same = [k for k in trc if frame_of.get(k) == frame_of.get(c)]
            preds["frame mean"][c] = cs.f.loc[same].mean() if same else cs.f.loc[trc].mean()
    rows = [dict(summarize(f"{k} | {split_name}", v), split=split_name) for k, v in preds.items()]
    return rows, preds


rows, preds = run("county 10-fold", [fold_of.index[fold_of == k].to_numpy() for k in range(FOLDS)])
out = pd.DataFrame(rows)
pd.DataFrame(preds).join(cs).join(frame_of.rename("frame")).to_csv(TAB / "llp_county_predictions.csv")
r2, _ = run("leave-one-frame-out", [frame_of.index[frame_of == g].intersection(counties).to_numpy() for g in frame_of.unique()])
out = pd.concat([out, pd.DataFrame(r2)])
out.to_csv(TAB / "llp_results.csv", index=False)
print(out.drop(columns=["split"]).round(3).to_string(index=False))
