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
# NASA SMAP L4 (9 km, daily, all frames incl. the planting window): windowed means per field
SMAP_WIN = {"apr": ("20260401", "20260430"), "may1": ("20260501", "20260520"), "may2": ("20260521", "20260610"),
            "jun": ("20260611", "20260705"), "jul": ("20260706", "20260731")}
smap_feat = []
sp = PROC / "smap_fields.parquet"
if sp.exists():
    S = pd.read_parquet(sp)
    W = {}
    for v in ("sm_rootzone_pctl", "sm_rootzone", "sm_surface"):
        for w, (a, b) in SMAP_WIN.items():
            cols_ = [c for c in S.columns if c.startswith(v + "_2") and a <= c[-8:] <= b]
            W[f"smap_{v}_{w}"] = S[cols_].mean(axis=1)
    T = T.join(pd.DataFrame(W))
    smap_feat = list(W)
    print("SMAP features:", len(smap_feat), "coverage", round(float(T[smap_feat[0]].notna().mean()), 3), flush=True)
# neighbor-relative only: ~zero median in every 10 km cell, so county shares must come from flagging fields
feat_rel = [c for c in feat if "rel" in c]
FEATS = {"all": feat, "rel": feat_rel, "all+smap": feat + smap_feat, "smap": smap_feat}
counties = cs.index.to_numpy()
FOLDS = 10
LLP_VARIANTS = [("LLP", 0.0, "all"), ("LLP rel+opt 0.05", 0.05, "rel")]
if (PROC / "smap_fields.parquet").exists():
    LLP_VARIANTS += [("LLP+SMAP", 0.0, "all+smap"), ("SMAP only", 0.0, "smap")]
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


FIELD_OOF = {}


def run(split_name, test_sets):
    """test_sets: list of arrays of held-out county fips."""
    oof = {v[0]: pd.Series(np.nan, index=T.index) for v in LLP_VARIANTS}
    preds = {k: pd.Series(np.nan, index=cs.index) for k in ["optical"] + [v[0] for v in LLP_VARIANTS] + ["spatial", "frame mean"]}
    for test in test_sets:
        trc = np.setdiff1d(counties, test)
        tr, te = T[T.fips.isin(trc)], T[T.fips.isin(test)]
        lab = tr[tr.y.notna()]
        m = xgb_model()
        m.fit(lab[feat], lab.y)
        preds["optical"][test] = county_share(te, m.predict_proba(te[feat])[:, 1]).reindex(test).values
        for name, lam, fs in LLP_VARIANTS:
            b = fit_llp(tr[FEATS[fs]], tr.fips, tr.acres, cs.f, tr.y if lam else None, lam=lam)
            pf = predict_llp(b, te[FEATS[fs]])
            preds[name][test] = county_share(te, pf).reindex(test).values
            oof[name][te.index] = pf
        # baselines from training counties' FSA numbers
        for c in test:
            d = np.hypot(cen.loc[trc].x - cen.loc[c].x, cen.loc[trc].y - cen.loc[c].y)
            wgt = 1 / np.maximum(d, 1000) ** 2
            preds["spatial"][c] = np.sum(wgt * cs.f.loc[trc]) / np.sum(wgt)
            same = [k for k in trc if frame_of.get(k) == frame_of.get(c)]
            preds["frame mean"][c] = cs.f.loc[same].mean() if same else cs.f.loc[trc].mean()
    rows = [dict(summarize(f"{k} | {split_name}", v), split=split_name) for k, v in preds.items()]
    FIELD_OOF[split_name] = oof
    return rows, preds


rows, preds = run("county 10-fold", [fold_of.index[fold_of == k].to_numpy() for k in range(FOLDS)])
out = pd.DataFrame(rows)
pd.DataFrame(preds).join(cs).join(frame_of.rename("frame")).to_csv(TAB / "llp_county_predictions.csv")
r2, _ = run("leave-one-frame-out", [frame_of.index[frame_of == g].intersection(counties).to_numpy() for g in frame_of.unique()])
out = pd.concat([out, pd.DataFrame(r2)])
out.to_csv(TAB / "llp_results.csv", index=False)
# field-level sanity check where the optical labels are trustworthy (original region): LLP never saw field labels
from sklearn.metrics import average_precision_score, roc_auc_score
o = T[["region", "fips", "NAME", "acres", "y"]].copy()
for name, ser in FIELD_OOF["county 10-fold"].items():
    o["p_" + name.replace(" ", "_")] = ser
o.to_parquet(PROC / "llp_field_predictions.parquet")
fc = []
for name in FIELD_OOF["county 10-fold"]:
    col = "p_" + name.replace(" ", "_")
    for reg, g in o[o.y.notna()].groupby("region"):
        fc.append({"model": name, "region": reg, "roc_auc": roc_auc_score(g.y, g[col]), "pr_auc": average_precision_score(g.y, g[col]), "base": g.y.mean()})
fc = pd.DataFrame(fc)
fc.to_csv(TAB / "llp_field_check.csv", index=False)
print(fc.pivot_table(index="model", columns="region", values="roc_auc").round(3).to_string())

# Hybrid product: county total from LLP (all features); within each county, flag fields in order of the
# relative-feature ranker (LLP rel+opt) until flagged acres reach the LLP estimate. Score flags where labels are good.
o["flag"] = 0
for fips, g in o.groupby("fips"):
    target = (g.acres * g.p_LLP).sum()
    order = g.sort_values("p_LLP_rel+opt_0.05", ascending=False)
    k = int(np.searchsorted(order.acres.cumsum().to_numpy(), target)) + 1
    o.loc[order.index[:k], "flag"] = 1
o.to_parquet(PROC / "llp_field_predictions.parquet")
hy = []
for reg, g in o[o.y.notna()].groupby("region"):
    tp = ((g.flag == 1) & (g.y == 1)).sum()
    hy.append({"region": reg, "flagged": int(g.flag.sum()), "labeled_behind": int(g.y.sum()),
               "precision_vs_label": tp / max(g.flag.sum(), 1), "recall_vs_label": tp / max(g.y.sum(), 1)})
hy = pd.DataFrame(hy)
hy.to_csv(TAB / "hybrid_flags_check.csv", index=False)
print(hy.round(3).to_string(index=False))
print(out.drop(columns=["split"]).round(3).to_string(index=False))
