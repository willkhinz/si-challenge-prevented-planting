"""Step 12: pixel-level (20 m) model and county acreage validation.

1. Extract radar features for every cropland pixel (smoothed 3x3, plus neighbor-relative).
2. Per-pixel Sentinel-2 reference labels (same rules as field level).
3. Leave-one-county-out: train on a balanced sample of labeled pixels from 11 counties,
   predict EVERY cropland pixel in the 12th, sum unplanted pixels -> acres.
4. Compare to FSA prevented-planted acres.
"""
import json
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy import stats

from ppdetect.fsa import load_county_crop
from ppdetect.models import metrics, xgb_model
from ppdetect.pixels import PIXEL_ACRES, PX_DIR, build_pixel_labels, build_pixel_table, load_columns

PROC = ROOT / "data" / "processed"
TAB = ROOT / "outputs" / "tables"
INT = ROOT / "data" / "interim"
rng = np.random.default_rng(7)

ids = np.load(INT / "field_ids_20m.npy")
if not (PX_DIR / "flat_index.npy").exists():
    t = time.time()
    build_pixel_table(ids)
    print(f"pixel table built in {time.time() - t:.0f}s", flush=True)
lab = build_pixel_labels(ids)
fid = np.load(PX_DIR / "field_id.npy")
fields = gpd.read_file(PROC / "fields.gpkg", ignore_geometry=True).set_index("field_id")
fips_of_field = fields.fips
px_fips = fips_of_field.reindex(fid).values
print("cropland pixels:", fid.size, " labeled planted:", int((lab == 0).sum()), " unplanted:", int((lab == 1).sum()), flush=True)

feat_cols = sorted(p.stem for p in PX_DIR.glob("hv*_*.npy")) + sorted(p.stem for p in PX_DIR.glob("hh*_*.npy"))
print(len(feat_cols), "features", flush=True)


def add_windows(X):
    """Seasonal means of the per-date columns (more robust than single dates)."""
    W = {"spring": ("0401", "0531"), "june": ("0601", "0630"), "jul": ("0701", "0731"), "aug": ("0801", "0831"), "sep": ("0901", "0930")}
    for pre in ("hv", "hvrel", "hh", "hhrel"):
        for name, (a, b) in W.items():
            cs = [c for c in X.columns if c.startswith(pre + "_") and a <= c.split("_")[1] <= b]
            if cs:
                X[f"{pre}_m_{name}"] = X[cs].mean(axis=1)
    X["hv_growth"] = X[[c for c in X.columns if c.startswith("hv_") and "0701" <= c.split("_")[1] <= "0915"]].max(axis=1) - \
        X[[c for c in X.columns if c.startswith("hv_") and "0401" <= c.split("_")[1] <= "0615"]].min(axis=1)
    return X


# balanced training sample per county
labeled = np.flatnonzero(lab >= 0)
samp = []
for g in np.unique(px_fips[labeled]):
    li = labeled[px_fips[labeled] == g]
    pos, neg = li[lab[li] == 1], li[lab[li] == 0]
    samp.append(rng.choice(pos, min(len(pos), 40000), replace=False))
    samp.append(rng.choice(neg, min(len(neg), 40000), replace=False))
samp = np.sort(np.concatenate(samp))
Xs = add_windows(load_columns(feat_cols, samp))
ys = (lab[samp] == 1).astype(int)
gs = px_fips[samp]
cols = list(Xs.columns)
print("training sample", len(samp), "pos", ys.sum(), flush=True)

fsa = load_county_crop(2026)
fsa_cty = fsa[fsa.fips.isin(np.unique(px_fips))].groupby("fips")[["Prevented Acres", "Planted Acres"]].sum()

rows, oof_all = [], []
for g in sorted(np.unique(gs)):
    tr = gs != g
    m = xgb_model(scale_pos_weight=(tr.sum() - ys[tr].sum()) / max(ys[tr].sum(), 1))
    m.fit(Xs[tr], ys[tr])
    # field-pixel metrics on held-out labeled sample
    p_te = m.predict_proba(Xs[~tr])[:, 1]
    oof_all.append(pd.DataFrame({"fips": g, "y": ys[~tr], "p": p_te}))
    # predict every cropland pixel in county g (in chunks)
    allpx = np.flatnonzero(px_fips == g)
    pred = np.zeros(allpx.size, np.float32)
    for s in range(0, allpx.size, 2_000_000):
        Xc = add_windows(load_columns(feat_cols, allpx[s : s + 2_000_000]))
        pred[s : s + 2_000_000] = m.predict_proba(Xc[cols])[:, 1]
    np.save(PX_DIR / f"pred_{g}.npy", pred)
    rows.append({"fips": g, "county": fields[fields.fips == g].NAME.iloc[0], "n_px": allpx.size,
                 "pred_unplanted_ac": float((pred >= 0.5).sum() * PIXEL_ACRES),
                 "pred_unplanted_ac_p": float(pred.sum() * PIXEL_ACRES),
                 "cropland_ac": allpx.size * PIXEL_ACRES})
    print(rows[-1], flush=True)

ce = pd.DataFrame(rows).merge(fsa_cty, left_on="fips", right_index=True)
ce["fsa_share"] = ce["Prevented Acres"] / (ce["Planted Acres"] + ce["Prevented Acres"])
ce["pred_share"] = ce.pred_unplanted_ac / ce.cropland_ac
ce.to_csv(TAB / "county_validation_pixel.csv", index=False)
oof = pd.concat(oof_all)
res = {
    "pixel_loco": metrics(oof.y, oof.p),
    "county_pixel": {
        "pearson_r_acres": stats.pearsonr(ce["Prevented Acres"], ce.pred_unplanted_ac)[0],
        "spearman_acres": stats.spearmanr(ce["Prevented Acres"], ce.pred_unplanted_ac)[0],
        "pearson_r_share": stats.pearsonr(ce.fsa_share, ce.pred_share)[0],
        "total_pred_ac": ce.pred_unplanted_ac.sum(), "total_fsa_pp_ac": ce["Prevented Acres"].sum(),
        "mae_ac": float((ce.pred_unplanted_ac - ce["Prevented Acres"]).abs().mean()),
    },
}
json.dump(res, open(TAB / "results_pixel.json", "w"), indent=2, default=float)
print(json.dumps(res, indent=1, default=float))
print(ce[["county", "Prevented Acres", "pred_unplanted_ac", "pred_unplanted_ac_p", "fsa_share", "pred_share"]].round(3).to_string(index=False))
