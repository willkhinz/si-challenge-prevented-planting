"""Step 9c (v3): train on ALL rotation fields with optical data (y = met the behind-neighbors rule),
no class re-weighting, so predictions stay calibrated for in-between fields. Otherwise as 9b: v2 labels ("behind neighbors at end of planting window") + radar-only model.

Scope: corn/soybean rotation fields. Validation:
  - field level: leave-one-county-out (LOCO) against v2 optical labels
  - county level: predicted unplanted share of rotation-field acres vs FSA corn+soy PP share,
    every county predicted by a model trained only on the other 11 counties
  - baselines: (a) radar rule "HV 3 dB below neighbors in July", (b) field history (fallow years)
  - time-to-detect: radar dates only up to each cutoff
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
from sklearn.metrics import roc_auc_score

from ppdetect.features import load_radar_long, load_s2_long, radar_features
from ppdetect.fsa import load_county_crop
from ppdetect.labels_v2 import cell_of, labels_v2
from ppdetect.models import leave_one_county_out, metrics, xgb_model

PROC = ROOT / "data" / "processed"
TAB = ROOT / "outputs" / "tables"

fg = gpd.read_file(PROC / "fields.gpkg").to_crs(32614).set_index("field_id")
cen = pd.DataFrame({"x": fg.geometry.centroid.x, "y": fg.geometry.centroid.y})
fields = pd.DataFrame(fg.drop(columns="geometry"))
rot_ids = fields.index[fields.crop2025.isin([1, 5]) & fields.crop2024.isin([1, 5])]
cell = cell_of(cen)
print("rotation fields:", len(rot_ids), f"({fields.loc[rot_ids].acres.sum():,.0f} ac)")

# ---- labels
s2 = load_s2_long()
lab = labels_v2(s2[s2.clear], cell, rot_ids)
print(lab.label.value_counts(dropna=False))

# ---- radar features, relative to rotation fields in the same cell
radar = load_radar_long()
radar = radar[radar.field_id.isin(rot_ids)].join(cell, on="field_id")
for col in ("hv_db", "hh_db"):
    radar[col + "_rel"] = radar[col] - radar.groupby(["date", "cell"])[col].transform("median")


def rel_feats(long, cutoff=None):
    if cutoff:
        long = long[long.date <= cutoff]
    F = radar_features(long.drop(columns=["hv_db_rel", "hh_db_rel", "cell"]), cutoff=None)
    W = {"spring": ("2026-04-01", "2026-05-31"), "june": ("2026-06-01", "2026-06-30"), "jul": ("2026-07-01", "2026-07-31"),
         "aug": ("2026-08-01", "2026-08-31"), "sep": ("2026-09-01", "2026-09-30")}
    for name, (a, b) in W.items():
        m = (long.date >= a) & (long.date <= b)
        if m.any():
            g = long[m].groupby("field_id")
            F[f"hvR_{name}"] = g.hv_db_rel.mean()
            F[f"hhR_{name}"] = g.hh_db_rel.mean()
    for v in ("hv_db_rel", "hh_db_rel"):
        wide = long.pivot_table(index="field_id", columns="date", values=v)
        wide.columns = [f"{v[:2]}R_{c:%m%d}" for c in wide.columns]
        F = F.join(wide)
    return F


F = rel_feats(radar)
F = F[F.n_px >= 20]
feat_cols = [c for c in F.columns if c != "n_px"]
HIST = ["n_fallow_years", "fallow_2019", "fallow_2020"]
D = F.join(fields[["fips", "NAME", "acres"] + HIST]).join(lab)
L = D[D.rel_jun30.notna() & D.rel_jul.notna()].copy()
L["y"] = (L.label == "unplanted").astype(int)  # everything not clearly behind counts as 0
print(f"labeled: {len(L):,} ({L.y.sum():,} unplanted, {L.y.mean():.1%}); features: {len(feat_cols)}")

res = {}
# baseline (a): radar rule
res["rule_hvR_jul_lt_-3"] = metrics(L.y, (L.hvR_jul < -3).astype(float)) | {"roc_auc": roc_auc_score(L.y, -L.hvR_jul.fillna(0))}
# baseline (b): history only
oof_hist = leave_one_county_out(L[HIST], L.y, L.fips, balance=False)
res["history_only_loco"] = metrics(L.y, oof_hist)
# main: radar-only XGBoost
oof = leave_one_county_out(L[feat_cols], L.y, L.fips, balance=False)
res["radar_xgb_loco"] = metrics(L.y, oof)
# ablation: radar + history
oof_rh = leave_one_county_out(L[feat_cols + HIST], L.y, L.fips, balance=False)
res["radar_history_xgb_loco"] = metrics(L.y, oof_rh)

# ---- county level vs FSA (corn+soy PP), out-of-county predictions on ALL rotation fields
fsa = load_county_crop(2026)
cs = fsa[fsa.fips.isin(D.fips.unique()) & fsa.Crop.isin(["CORN", "SOYBEANS"])].groupby("fips")[["Prevented Acres", "Planted Acres"]].sum()
cs["fsa_share"] = cs["Prevented Acres"] / (cs["Prevented Acres"] + cs["Planted Acres"])
rows = []
pred_all = pd.Series(np.nan, index=D.index)
for g in sorted(D.fips.unique()):
    tr = L[L.fips != g]
    m = xgb_model(scale_pos_weight=1.0)
    m.fit(tr[feat_cols], tr.y)
    te = D[D.fips == g]
    p = m.predict_proba(te[feat_cols])[:, 1]
    pred_all[te.index] = p
    lab_share = (te.acres * (te.label == "unplanted")).sum() / te.acres.sum()
    rows.append({"fips": g, "county": te.NAME.iloc[0], "rot_acres": te.acres.sum(),
                 "pred_share": (te.acres * (p >= 0.5)).sum() / te.acres.sum(),
                 "pred_share_prob": (te.acres * p).sum() / te.acres.sum(),
                 "rule_share": (te.acres * (te.hvR_jul < -3)).sum() / te.acres.sum(),
                 "optical_label_share": lab_share})
ce = pd.DataFrame(rows).merge(cs, left_on="fips", right_index=True)
ce["pred_pp_acres"] = ce.pred_share * (ce["Planted Acres"] + ce["Prevented Acres"])  # scale share to the county's corn+soy base
ce.to_csv(TAB / "county_validation_v3.csv", index=False)
for col in ("pred_share", "pred_share_prob", "rule_share", "optical_label_share"):
    r, p = stats.pearsonr(ce.fsa_share, ce[col])
    rho, prho = stats.spearmanr(ce.fsa_share, ce[col])
    res[f"county_{col}"] = {"pearson_r": r, "p": p, "spearman": rho, "p_spearman": prho, "mean_share": ce[col].mean(),
                            "fsa_mean_share": ce.fsa_share.mean()}
res["county_pred_vs_fsa_acres"] = {"pred_total": ce.pred_pp_acres.sum(), "fsa_total": ce["Prevented Acres"].sum(),
                                   "mae": float((ce.pred_pp_acres - ce["Prevented Acres"]).abs().mean())}

# ---- time to detect (field-level LOCO PR-AUC + county r)
early = []
for cut in ["2026-06-05", "2026-06-17", "2026-06-29", "2026-07-11", "2026-07-23", "2026-08-16", "2026-10-31"]:
    Fc = rel_feats(radar, cutoff=cut)
    cols = [c for c in Fc.columns if c != "n_px"]
    Lc = L[["y", "fips", "acres"]].join(Fc[cols], how="inner")
    o = leave_one_county_out(Lc[cols], Lc.y, Lc.fips, balance=False)
    early.append({"cutoff": cut, "n_dates": int(radar[radar.date <= cut].date.nunique()), **metrics(Lc.y, o)})
    print("cutoff", cut, {k: round(v, 3) for k, v in early[-1].items() if isinstance(v, float)}, flush=True)
pd.DataFrame(early).to_csv(TAB / "time_to_detect_v3.csv", index=False)

# ---- final model + outputs
m = xgb_model(scale_pos_weight=1.0)
m.fit(L[feat_cols], L.y)
D["p_unplanted_loco"] = pred_all
D["p_unplanted_final"] = m.predict_proba(D[feat_cols])[:, 1]
D[["fips", "NAME", "acres", "label", "rel_jun30", "rel_jul", "p_unplanted_loco", "p_unplanted_final"]].to_parquet(PROC / "field_predictions_v3.parquet")
L.assign(p_oof=oof)[["fips", "NAME", "acres", "y", "p_oof"]].to_parquet(PROC / "labeled_oof_v3.parquet")
imp = pd.Series(m.feature_importances_, index=feat_cols).sort_values(ascending=False)
imp.to_csv(TAB / "feature_importance_v3.csv")
m.save_model(str(PROC / "xgb_radar_v3.json"))
json.dump(res, open(TAB / "results_v3.json", "w"), indent=2, default=float)
for k, v in res.items():
    print(k, {kk: (round(vv, 3) if isinstance(vv, float) else vv) for kk, vv in v.items()})
print(ce[["county", "fsa_share", "pred_share", "pred_share_prob", "rule_share", "optical_label_share", "Prevented Acres", "pred_pp_acres"]].round(3).to_string(index=False))
print(imp.head(15).round(3).to_string())
