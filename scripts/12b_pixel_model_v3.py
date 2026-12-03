"""Step 12b: pixel-level (20 m) version of the v3 model, to capture PARTIAL-field prevented planting.

Labels per pixel (same rule as fields): NDVI at least 0.25 below the median of corn/soy-rotation
pixels in the same 10 km tile on Jun 30, AND at least 0.15 below in mid-July (Jul 13/18 mean).
Features per pixel: 3x3-smoothed HV/HH dB per date and tile-relative versions (from step pixel table).
Calibrated training (natural prevalence, no re-weighting), leave-one-county-out.
County acres = sum of probabilities x pixel area over rotation-field pixels.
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

from ppdetect.fsa import load_county_crop
from ppdetect.models import metrics, xgb_model
from ppdetect.pixels import PIXEL_ACRES, PX_DIR, load_columns

PROC = ROOT / "data" / "processed"
TAB = ROOT / "outputs" / "tables"
INT = ROOT / "data" / "interim"
rng = np.random.default_rng(3)

flat = np.load(PX_DIR / "flat_index.npy")
fid = np.load(PX_DIR / "field_id.npy")
fields = gpd.read_file(PROC / "fields.gpkg", ignore_geometry=True).set_index("field_id")
rot = fields.crop2025.isin([1, 5]) & fields.crop2024.isin([1, 5])
is_rot = rot.reindex(fid).fillna(False).values
px_fips = fields.fips.reindex(fid).values
shape = np.load(INT / "field_ids_20m.npy", mmap_mode="r").shape
rows_, cols_ = np.unravel_index(flat, shape)
tile = (rows_ // 500) * 1000 + (cols_ // 500)  # 10 km tiles


def rel_ndvi(dates):
    vals = []
    for d in dates:
        nd = np.load(INT / "s2img" / f"2026{d}.npz")["ndvi"].ravel()[flat].astype(np.float32)
        vals.append(nd)
    nd = np.nanmean(np.vstack(vals), axis=0) if len(vals) > 1 else vals[0]
    ref = is_rot & np.isfinite(nd)
    med = pd.Series(nd[ref]).groupby(tile[ref]).median()
    return nd - med.reindex(tile).values


r_jun = rel_ndvi(["0630"])
r_jul = rel_ndvi(["0713", "0718"])
has = is_rot & np.isfinite(r_jun) & np.isfinite(r_jul)
y_all = ((r_jun < -0.25) & (r_jul < -0.15)).astype(np.int8)
print(f"rotation pixels {is_rot.sum():,}; with optical labels {has.sum():,}; behind share {y_all[has].mean():.3f}", flush=True)

feat_cols = sorted(p.stem for p in PX_DIR.glob("hv_*.npy")) + sorted(p.stem for p in PX_DIR.glob("hvrel_*.npy")) + \
    sorted(p.stem for p in PX_DIR.glob("hh_*.npy")) + sorted(p.stem for p in PX_DIR.glob("hhrel_*.npy"))


def add_windows(X):
    W = {"spring": ("0401", "0531"), "june": ("0601", "0630"), "jul": ("0701", "0731"), "aug": ("0801", "0831"), "sep": ("0901", "0930")}
    for pre in ("hv", "hvrel", "hh", "hhrel"):
        for name, (a, b) in W.items():
            cs = [c for c in feat_cols if c.startswith(pre + "_") and a <= c.split("_")[1] <= b]
            if cs:
                X[f"{pre}_m_{name}"] = X[cs].mean(axis=1)
    return X


# training sample: up to 60k labeled pixels per county, natural prevalence
samp = []
for g in np.unique(px_fips[has]):
    li = np.flatnonzero(has & (px_fips == g))
    samp.append(rng.choice(li, min(len(li), 60000), replace=False))
samp = np.sort(np.concatenate(samp))
Xs = add_windows(load_columns(feat_cols, samp))
ys = y_all[samp]
gs = px_fips[samp]
cols = list(Xs.columns)
print("train sample", len(samp), "pos share", ys.mean().round(3), "features", len(cols), flush=True)

fsa = load_county_crop(2026)
cs = fsa[fsa.fips.isin(np.unique(px_fips[is_rot])) & fsa.Crop.isin(["CORN", "SOYBEANS"])].groupby("fips")[["Prevented Acres", "Planted Acres"]].sum()
cs["fsa_share"] = cs["Prevented Acres"] / (cs["Prevented Acres"] + cs["Planted Acres"])

rows, oofs = [], []
for g in sorted(np.unique(gs)):
    tr = gs != g
    m = xgb_model()
    m.fit(Xs[tr], ys[tr])
    oofs.append(pd.DataFrame({"fips": g, "y": ys[~tr], "p": m.predict_proba(Xs[~tr])[:, 1]}))
    allpx = np.flatnonzero(is_rot & (px_fips == g))
    p = np.zeros(allpx.size, np.float32)
    for s in range(0, allpx.size, 1_500_000):
        Xc = add_windows(load_columns(feat_cols, allpx[s : s + 1_500_000]))
        p[s : s + 1_500_000] = m.predict_proba(Xc[cols])[:, 1]
    np.save(PX_DIR / f"pred_v3_{g}.npy", p)
    lab_share = y_all[allpx][has[allpx]].mean()
    rows.append({"fips": g, "county": fields[fields.fips == g].NAME.iloc[0], "rot_px": allpx.size,
                 "pred_share": float(p.mean()), "label_share": float(lab_share),
                 "pred_acres_rot": float(p.sum() * PIXEL_ACRES)})
    print(rows[-1], flush=True)

ce = pd.DataFrame(rows).merge(cs, left_on="fips", right_index=True)
ce["pred_pp_acres"] = ce.pred_share * (ce["Planted Acres"] + ce["Prevented Acres"])
ce.to_csv(TAB / "county_validation_pixel_v3.csv", index=False)
oof = pd.concat(oofs)
res = {
    "pixel_loco": metrics(oof.y, oof.p),
    "county_share_r": stats.pearsonr(ce.fsa_share, ce.pred_share)[0],
    "county_share_spearman": stats.spearmanr(ce.fsa_share, ce.pred_share)[0],
    "pixel_label_share_r": stats.pearsonr(ce.fsa_share, ce.label_share)[0],
    "mean_pred_share": ce.pred_share.mean(), "mean_label_share": ce.label_share.mean(), "mean_fsa_share": ce.fsa_share.mean(),
    "acres_r": stats.pearsonr(ce["Prevented Acres"], ce.pred_pp_acres)[0],
    "pred_total_acres": ce.pred_pp_acres.sum(), "fsa_total_acres": ce["Prevented Acres"].sum(),
    "mae_acres": float((ce.pred_pp_acres - ce["Prevented Acres"]).abs().mean()),
}
json.dump(res, open(TAB / "results_pixel_v3.json", "w"), indent=2, default=float)
print(json.dumps(res, indent=1, default=float))
print(ce[["county", "fsa_share", "label_share", "pred_share", "Prevented Acres", "pred_pp_acres"]].round(3).to_string(index=False))
