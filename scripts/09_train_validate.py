"""Step 9: reference labels, baseline, radar classifier, and county-level validation against FSA.

Validation has two independent layers:
 1. Field level: Sentinel-2 reference labels (confident cases only), leave-one-county-out.
 2. County level: sum of predicted unplanted acres per county vs FSA prevented-planted acres
    (farmer-reported, not satellite-derived). Every county estimate comes from a model that
    never saw that county.

Also asks "how early could we know?" by refitting with only the radar dates up to each cutoff.
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy import stats

from ppdetect.features import (add_neighbor_relative, load_radar_long, load_s2_long, radar_features,
                               relative_features, s2_reference_labels)
from ppdetect.fsa import load_county_crop
from ppdetect.models import baseline_rule, leave_one_county_out, metrics, xgb_model

PROC = ROOT / "data" / "processed"
TAB = ROOT / "outputs" / "tables"
TAB.mkdir(parents=True, exist_ok=True)

fields_g = gpd.read_file(PROC / "fields.gpkg").to_crs(32614).set_index("field_id")
centroids = pd.DataFrame({"x": fields_g.geometry.centroid.x, "y": fields_g.geometry.centroid.y})
fields = pd.DataFrame(fields_g.drop(columns="geometry"))
radar = add_neighbor_relative(load_radar_long(), centroids)
dates = sorted(radar.date.unique())
print("radar dates:", [f"{pd.Timestamp(d):%m-%d}" for d in dates])

s2 = load_s2_long()
lab = s2_reference_labels(s2)
print("label counts:\n", lab.label.value_counts(dropna=False))

# --- features
F_all = radar_features(radar).join(relative_features(radar))
HIST = ["n_fallow_years", "fallow_2019", "fallow_2020"]
F_all = F_all.join(fields[["fips", "NAME", "acres"] + HIST])
F_all = F_all[F_all.n_px >= 20]  # need >= 20 clean 20 m pixels (~2 acres) for stable stats
radar_cols = [c for c in F_all.columns if c.startswith(("hv_", "hh_", "hhhv_", "speckle", "n_px", "hvrel_"))]
radar_cols = [c for c in radar_cols if c != "n_px"]

df = F_all.join(lab[["label", "ndvi_max_julaug"]])
L = df[df.label.notna()].copy()
L["y"] = (L.label == "unplanted").astype(int)
print(f"labeled fields: {len(L):,} ({L.y.sum():,} unplanted) of {len(df):,}")

results = {}

# --- baseline rule (no learning): HV growth below 3 dB => unplanted
b_score = baseline_rule(L)
results["baseline_hv_growth"] = metrics(L.y, (b_score > 0).astype(float), 0.5) | {
    "roc_auc": float(__import__("sklearn.metrics", fromlist=["roc_auc_score"]).roc_auc_score(L.y, b_score))}

# --- radar-only XGBoost, leave-one-county-out
oof = leave_one_county_out(L[radar_cols], L.y, L.fips)
results["xgb_radar_loco"] = metrics(L.y, oof)
# --- radar + field history prior (ablation)
oof_h = leave_one_county_out(L[radar_cols + HIST], L.y, L.fips)
results["xgb_radar_history_loco"] = metrics(L.y, oof_h)
# --- history only (does the past alone predict 2026?)
oof_ho = leave_one_county_out(L[HIST], L.y, L.fips)
results["xgb_history_only_loco"] = metrics(L.y, oof_ho)

per_county = []
for g, sub in L.assign(p=oof).groupby("NAME"):
    m = metrics(sub.y, sub.p)
    per_county.append({"county": g, **m})
pd.DataFrame(per_county).to_csv(TAB / "field_metrics_by_county.csv", index=False)

# --- county-level estimates: train on all other counties' labels, predict every field in the county
fsa = load_county_crop(2026)
fsa_cty = fsa[fsa.fips.isin(df.fips.unique())].groupby("fips")[["Prevented Acres", "Planted Acres"]].sum()


def county_estimates(cols, label):
    rows = []
    for g in sorted(df.fips.unique()):
        tr = L[L.fips != g]
        pos = tr.y.sum()
        m = xgb_model(scale_pos_weight=(len(tr) - pos) / max(pos, 1))
        m.fit(tr[cols], tr.y)
        te = df[df.fips == g]
        p = m.predict_proba(te[cols])[:, 1]
        rows.append({"fips": g, "county": te.NAME.iloc[0], "model": label,
                     "pred_unplanted_ac": float((te.acres * (p >= 0.5)).sum()),
                     "pred_unplanted_ac_prob": float((te.acres * p).sum()),
                     "field_acres": float(te.acres.sum())})
    return pd.DataFrame(rows)


ce = pd.concat([county_estimates(radar_cols, "radar"), county_estimates(radar_cols + HIST, "radar+history")])
ce = ce.merge(fsa_cty, left_on="fips", right_index=True)
ce["fsa_pp_share"] = ce["Prevented Acres"] / (ce["Planted Acres"] + ce["Prevented Acres"])
ce["pred_share"] = ce.pred_unplanted_ac / ce.field_acres
ce.to_csv(TAB / "county_validation.csv", index=False)
for mname, sub in ce.groupby("model"):
    r, pval = stats.pearsonr(sub["Prevented Acres"], sub.pred_unplanted_ac)
    rs, _ = stats.pearsonr(sub.fsa_pp_share, sub.pred_share)
    results[f"county_{mname}"] = {
        "pearson_r_acres": r, "p_value": pval, "pearson_r_share": rs,
        "total_pred_ac": sub.pred_unplanted_ac.sum(), "total_fsa_pp_ac": sub["Prevented Acres"].sum(),
        "mae_ac": float((sub.pred_unplanted_ac - sub["Prevented Acres"]).abs().mean()),
    }

# --- how early? refit with radar dates up to each cutoff (field-level LOCO PR-AUC)
early = []
for cut in ["2026-06-20", "2026-07-01", "2026-07-12", "2026-07-25", "2026-08-16", "2026-08-28", "2026-10-31"]:
    Fc = radar_features(radar, cutoff=cut).join(relative_features(radar, cutoff=cut))
    cols = [c for c in Fc.columns if c.startswith(("hv_", "hh_", "hhhv_", "speckle", "hvrel_"))]
    Lc = L[["y", "fips"]].join(Fc[cols], how="inner")
    o = leave_one_county_out(Lc[cols], Lc.y, Lc.fips)
    m = metrics(Lc.y, o)
    early.append({"cutoff": cut, "n_dates": int((radar.date <= cut).groupby(radar.date).any().sum()), **m})
    print("cutoff", cut, {k: round(v, 3) for k, v in m.items() if isinstance(v, float)})
pd.DataFrame(early).to_csv(TAB / "time_to_detect.csv", index=False)

# --- final model on all labels, predictions for every field (for maps)
pos = L.y.sum()
final = xgb_model(scale_pos_weight=(len(L) - pos) / max(pos, 1))
final.fit(L[radar_cols], L.y)
df["p_unplanted"] = final.predict_proba(df[radar_cols])[:, 1]
df[["fips", "NAME", "acres", "label", "p_unplanted"]].to_parquet(PROC / "field_predictions.parquet")
imp = pd.Series(final.feature_importances_, index=radar_cols).sort_values(ascending=False)
imp.head(25).to_csv(TAB / "feature_importance.csv")
final.save_model(str(PROC / "xgb_radar_final.json"))

L.assign(p_oof=oof)[["fips", "NAME", "acres", "label", "y", "p_oof", "ndvi_max_julaug"]].to_parquet(PROC / "labeled_oof.parquet")
json.dump(results, open(TAB / "results_summary.json", "w"), indent=2, default=float)
for k, v in results.items():
    print(k, {kk: (round(vv, 3) if isinstance(vv, float) else vv) for kk, vv in v.items()})
print(ce[ce.model == "radar"][["county", "Prevented Acres", "pred_unplanted_ac", "fsa_pp_share", "pred_share"]].round(3).to_string(index=False))
print("top features:\n", imp.head(12).round(3).to_string())
