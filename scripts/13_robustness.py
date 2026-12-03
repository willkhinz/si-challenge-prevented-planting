"""Step 13: robustness checks for the v3 county-level result.

1. Bootstrap 95% CI for the county correlation (resample counties).
2. Label-threshold sensitivity: re-make labels with a grid of "behind" thresholds, refit LOCO,
   recompute county r. The thresholds were picked after looking at county data, so this
   shows whether the result depends on that choice.
3. Seed variation.
4. Acre-level comparison using expected acres (sum of probabilities).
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

from ppdetect.features import load_radar_long, load_s2_long, radar_features
from ppdetect.fsa import load_county_crop
from ppdetect.labels_v2 import cell_of, relative_ndvi
from ppdetect.models import xgb_model

PROC = ROOT / "data" / "processed"
TAB = ROOT / "outputs" / "tables"
rng = np.random.default_rng(11)

ce = pd.read_csv(TAB / "county_validation_v3.csv", dtype={"fips": str})
out = {}

# 1. bootstrap CI on county r (prob-share estimator)
rs = []
for _ in range(5000):
    i = rng.integers(0, len(ce), len(ce))
    s = ce.iloc[i]
    if s.fsa_share.nunique() > 2:
        rs.append(stats.pearsonr(s.fsa_share, s.pred_share_prob)[0])
out["bootstrap_r_prob"] = {"r": stats.pearsonr(ce.fsa_share, ce.pred_share_prob)[0],
                           "ci95": [float(np.percentile(rs, 2.5)), float(np.percentile(rs, 97.5))]}
ce["pred_pp_acres_prob"] = ce.pred_share_prob * (ce["Planted Acres"] + ce["Prevented Acres"])
out["acres_prob"] = {"pred_total": ce.pred_pp_acres_prob.sum(), "fsa_total": ce["Prevented Acres"].sum(),
                     "mae": float((ce.pred_pp_acres_prob - ce["Prevented Acres"]).abs().mean()),
                     "r_acres": stats.pearsonr(ce["Prevented Acres"], ce.pred_pp_acres_prob)[0]}
ce.to_csv(TAB / "county_validation_v3.csv", index=False)
print(out)

# shared data for refits
fg = gpd.read_file(PROC / "fields.gpkg").to_crs(32614).set_index("field_id")
cen = pd.DataFrame({"x": fg.geometry.centroid.x, "y": fg.geometry.centroid.y})
fields = pd.DataFrame(fg.drop(columns="geometry"))
rot_ids = fields.index[fields.crop2025.isin([1, 5]) & fields.crop2024.isin([1, 5])]
cell = cell_of(cen)
s2 = load_s2_long()
d = relative_ndvi(s2[s2.clear & s2.field_id.isin(rot_ids)], cell, rot_ids)


def w(a, b):
    m = (d.date >= a) & (d.date <= b)
    return d[m].groupby("field_id").ndvi_rel.mean()


rel = pd.DataFrame({"rel_jun30": w("2026-06-29", "2026-07-01"), "rel_jul": w("2026-07-12", "2026-07-19")})
radar = load_radar_long()
radar = radar[radar.field_id.isin(rot_ids)].join(cell, on="field_id")
for col in ("hv_db", "hh_db"):
    radar[col + "_rel"] = radar[col] - radar.groupby(["date", "cell"])[col].transform("median")
F = radar_features(radar.drop(columns=["hv_db_rel", "hh_db_rel", "cell"]))
for v in ("hv_db_rel", "hh_db_rel"):
    wide = radar.pivot_table(index="field_id", columns="date", values=v)
    wide.columns = [f"{v[:2]}R_{c:%m%d}" for c in wide.columns]
    F = F.join(wide)
W = {"spring": ("2026-04-01", "2026-05-31"), "june": ("2026-06-01", "2026-06-30"), "jul": ("2026-07-01", "2026-07-31"),
     "aug": ("2026-08-01", "2026-08-31"), "sep": ("2026-09-01", "2026-09-30")}
for name, (a, b) in W.items():
    m = (radar.date >= a) & (radar.date <= b)
    g = radar[m].groupby("field_id")
    F[f"hvR_{name}"] = g.hv_db_rel.mean()
    F[f"hhR_{name}"] = g.hh_db_rel.mean()
F = F[F.n_px >= 20]
cols = [c for c in F.columns if c != "n_px"]
D = F.join(fields[["fips", "acres"]]).join(rel)
fsa = load_county_crop(2026)
cs = fsa[fsa.fips.isin(D.fips.unique()) & fsa.Crop.isin(["CORN", "SOYBEANS"])].groupby("fips")[["Prevented Acres", "Planted Acres"]].sum()
cs["fsa_share"] = cs["Prevented Acres"] / (cs["Prevented Acres"] + cs["Planted Acres"])


def county_r(t_jun, t_jul, seed=0):
    L = D[D.rel_jun30.notna() & D.rel_jul.notna()].copy()
    L["y"] = ((L.rel_jun30 < t_jun) & (L.rel_jul < t_jul)).astype(int)
    rows = []
    for g in sorted(D.fips.unique()):
        tr = L[L.fips != g]
        m = xgb_model(seed=seed)
        m.fit(tr[cols], tr.y)
        te = D[D.fips == g]
        p = m.predict_proba(te[cols])[:, 1]
        lab_share = (L[L.fips == g].acres * L[L.fips == g].y).sum() / L[L.fips == g].acres.sum()
        rows.append({"fips": g, "share": (te.acres * p).sum() / te.acres.sum(), "label_share": lab_share})
    r = pd.DataFrame(rows).set_index("fips").join(cs)
    return (stats.pearsonr(r.fsa_share, r.share)[0], stats.spearmanr(r.fsa_share, r.share)[0], r.share.mean(),
            stats.pearsonr(r.fsa_share, r.label_share)[0], r.label_share.mean())


sens = []
for tj in (-0.15, -0.20, -0.25, -0.30, -0.35):
    for tl in (-0.10, -0.15, -0.20):
        r, rho, ms, rl, ml = county_r(tj, tl)
        sens.append({"t_jun30": tj, "t_jul": tl, "radar_r": r, "radar_rho": rho, "radar_mean_share": ms,
                     "label_r": rl, "label_mean_share": ml})
        print(sens[-1], flush=True)
sens = pd.DataFrame(sens)
sens.to_csv(TAB / "label_threshold_sensitivity.csv", index=False)
out["threshold_sensitivity"] = {"radar_r_min": sens.radar_r.min(), "radar_r_median": sens.radar_r.median(),
                                "radar_r_max": sens.radar_r.max()}
seeds = [county_r(-0.25, -0.15, seed=s)[0] for s in range(5)]
out["seed_r"] = {"values": seeds, "mean": float(np.mean(seeds)), "sd": float(np.std(seeds))}
json.dump(out, open(TAB / "robustness_v3.json", "w"), indent=2, default=float)
print(json.dumps(out, indent=1, default=float))
