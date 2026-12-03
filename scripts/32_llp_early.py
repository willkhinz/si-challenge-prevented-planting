"""Step 32: how early can the county estimate be made? LLP (county-proportion training) on 97 counties,
using only features whose data window ends by each cutoff. County-grouped 10-fold, same folds as step 29.
FSA's first 2026 acreage release was Aug 12.
Output: outputs/tables/llp_early.csv
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import pandas as pd
from scipy import stats

from ppdetect.llp import fit_llp, predict_llp
from ppdetect.multiregion import load_tables

T, cs = load_tables()
counties = cs.index.to_numpy()
fold_of = pd.Series(np.random.default_rng(0).permutation(len(counties)) % 10, index=counties)

# which seasonal windows are complete by each cutoff
NISAR_W = {"Jun 10": ["plant"], "Jul 5": ["plant", "late"], "Jul 28": ["plant", "late", "jul"],
           "Oct 14 (full)": ["plant", "late", "jul", "aug", "sep"]}
SMAP_W = {"Jun 10": ["apr", "may1", "may2"], "Jul 5": ["apr", "may1", "may2", "jun"],
          "Jul 28": ["apr", "may1", "may2", "jun", "jul"], "Oct 14 (full)": ["apr", "may1", "may2", "jun", "jul"]}
WATER = {"Jun 10": [], "Jul 5": ["spring", "planting"], "Jul 28": ["spring", "planting"], "Oct 14 (full)": ["spring", "planting", "summer"]}


def cols_for(cut, use_nisar=True, use_smap=True):
    cols = []
    if use_nisar:
        cols += [c for c in T.columns if c.startswith(("L_", "sm", "coh")) and not c.startswith("smap_") and c.rsplit("_", 1)[-1] in NISAR_W[cut]]
        if cut == "Oct 14 (full)":
            cols += [c for c in T.columns if c in ("L_hv_growth", "L_hvrel_summer_min", "L_hvrel_summer_max", "L_hv_sd", "coh_rel_postjul_mean")]
        cols += [c for c in T.columns if c.startswith(("s1_water", "hls_water")) and any(w in c for w in WATER[cut])]
    if use_smap:
        cols += [c for c in T.columns if c.startswith("smap_") and c.rsplit("_", 1)[-1] in SMAP_W[cut]]
    return cols


def evaluate(cols):
    pred = pd.Series(np.nan, index=cs.index)
    for k in range(10):
        test = fold_of.index[fold_of == k]
        tr, te = T[~T.fips.isin(test)], T[T.fips.isin(test)]
        b = fit_llp(tr[cols], tr.fips, tr.acres, cs.f)
        sh = te.assign(p=predict_llp(b, te[cols])).groupby("fips").apply(lambda d: (d.acres * d.p).sum() / d.acres.sum())
        pred[sh.index] = sh.values
    j = cs.join(pred.rename("s")).dropna()
    return {"r": stats.pearsonr(j.f, j.s)[0], "spearman": stats.spearmanr(j.f, j.s)[0], "mae_pts": 100 * (j.f - j.s).abs().mean(),
            "pred_total": float((j.s * (j["Prevented Acres"] + j["Planted Acres"])).sum())}


rows = []
for cut in NISAR_W:
    for name, kw in (("NISAR+OPERA+SMAP", {}), ("NISAR+OPERA", {"use_smap": False}), ("SMAP", {"use_nisar": False})):
        cols = cols_for(cut, **kw)
        row = {"cutoff": cut, "inputs": name, "n_features": len(cols), **evaluate(cols)}
        print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in row.items()}, flush=True)
        rows.append(row)
out = pd.DataFrame(rows)
out.to_csv(ROOT / "outputs/tables/llp_early.csv", index=False)
print(out.round(3).to_string(index=False))
