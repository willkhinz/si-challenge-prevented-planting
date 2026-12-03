"""Step 41: train on one year, predict a different year (Sentinel-1, one region). The honest test of whether a radar
model learned in a past flood year can be reused in a later year with no new labels.

usage: uv run python scripts/41_s1_cross_year.py 171D066 --train 2019 --test 2020
Fields for year Y: CSB fields whose CDL in Y-1 was corn, soybeans or fallow/idle (1, 5, 61).
Field truth for Y: CDL Y class 61 = not planted (1), CDL Y corn/soy = planted (0), else left out of field scores.
County truth: FSA final corn+soy PP share in Y. County estimate = acre-weighted mean probability over all fields.
Compared with a same-year model (leave-one-county-out inside the test year), which needs that year's labels.
Output: outputs/tables/s1_cross_<region>_<train>_to_<test>[_allcrops].csv (+ _counties.csv),
        data/processed/s1_field_pred_<region>_<train>_to_<test>[_allcrops].parquet
"""
import argparse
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

ap = argparse.ArgumentParser()
ap.add_argument("tag")
ap.add_argument("--train", default="2019")
ap.add_argument("--test", type=int, default=2020)
ap.add_argument("--neg-all-crops", action="store_true", help="any planted crop in CDL Y counts as planted (not only corn/soy)")
a = ap.parse_args()
r = Region(a.tag)
FG = r.fields()
FG = FG.to_crs(FG.estimate_utm_crs())


def table(year):
    have = f"CDL{year}" in FG.columns  # CDL for the newest year comes out the following February
    cdl = FG[[f"CDL{year - 1}"] + ([f"CDL{year}"] if have else [])].apply(pd.to_numeric, errors="coerce")
    keep = cdl[f"CDL{year - 1}"].isin([1, 5, 61]).to_numpy()
    fg = FG[keep].set_index("field_id")
    now = cdl[f"CDL{year}"].to_numpy()[keep] if have else np.full(keep.sum(), -1)
    planted = ((now >= 1) & (now <= 60) & (now != 61)) | (now >= 200) if a.neg_all_crops else np.isin(now, [1, 5])
    y = pd.Series(np.where(now == 61, 1.0, np.where(planted, 0.0, np.nan)), index=fg.index)
    cell = cell_of(pd.DataFrame({"x": fg.geometry.centroid.x, "y": fg.geometry.centroid.y}, index=fg.index))
    F = radar_harmonized(r, cell, "s1", year)
    F.columns = [c[2:] for c in F.columns]  # drop "C_"
    return F.join(fg[["fips", "NAME", "acres"]], how="inner").join(y.rename("y"))


train_years = [int(x) for x in a.train.split(",")]
TR = pd.concat([table(y) for y in train_years])
TE = table(a.test)
print(f"train {train_years}: {len(TR):,} fields ({TR.y.mean():.1%} fallow); test {a.test}: {len(TE):,} ({TE.y.mean():.1%})", flush=True)
LAB = bool(TE.y.notna().any())  # does the test year have CDL labels?
feat = [c for c in TR.columns if c not in ("fips", "NAME", "acres", "y") and c in TE.columns]
sets = {"neighbor-relative": [c for c in feat if "rel" in c], "absolute": [c for c in feat if "rel" not in c], "all": feat}
fsa = load_county_crop(a.test)
cs = fsa[fsa.Crop.isin(["CORN", "SOYBEANS"])].groupby("fips")[["Prevented Acres", "Planted Acres"]].sum()
fsa_share = (cs["Prevented Acres"] / cs.sum(axis=1))


def model():
    return xgb.XGBClassifier(n_estimators=300, max_depth=4, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8,
                             reg_lambda=5.0, n_jobs=6, eval_metric="logloss")


rows, C = [], pd.DataFrame(index=sorted(TE.fips.unique()))
ok = TE.y.notna()
for name, cols in sets.items():
    # (a) cross-year: fit on the training year(s), apply unchanged
    m = model().fit(TR.loc[TR.y.notna(), cols], TR.y[TR.y.notna()])
    p_cross = pd.Series(m.predict_proba(TE[cols])[:, 1], index=TE.index)
    # (b) same-year reference: leave-one-county-out inside the test year (needs that year's labels)
    p_same = pd.Series(np.nan, index=TE.index)
    for f in (C.index if LAB else []):
        tr = TE[(TE.fips != f) & ok]
        p_same[TE.fips == f] = model().fit(tr[cols], tr.y).predict_proba(TE.loc[TE.fips == f, cols])[:, 1]
    # (c) cross-year + prior-shift correction (Saerens et al. 2002): re-estimate the test year's unplanted rate from
    #     the model's own predictions with EM, then rescale each field's odds. Uses no test-year labels.
    #     Priors are per field (unweighted), matching how the classifier was trained; acres are used only for county shares.
    pi_tr = float(TR.y[TR.y.notna()].mean())
    pi = pi_tr
    pc = p_cross.clip(1e-6, 1 - 1e-6)
    for _ in range(200):
        odds = pc / (1 - pc) * (pi / (1 - pi)) / (pi_tr / (1 - pi_tr))
        p_em = odds / (1 + odds)
        pi_new = float(min(max(p_em.mean(), 1e-6), 1 - 1e-6))
        if abs(pi_new - pi) < 1e-5:
            break
        pi = pi_new
    # (d) classify and count: share of acres with p > 0.5
    p_cc = (p_cross > 0.5).astype(float)
    if name == "all":
        TE.assign(p_cross=p_cross, p_em=p_em)[["fips", "acres", "p_cross", "p_em"]].to_parquet(
            ROOT / f"data/processed/s1_field_pred_{a.tag}_{a.train.replace(',', '+')}_to_{a.test}{'_allcrops' if a.neg_all_crops else ''}.parquet")
    kinds = [("cross-year", p_cross), ("cross-year + EM prior shift", p_em), ("cross-year, classify & count", p_cc)]
    for kind, p in kinds + ([("same-year LOCO", p_same)] if LAB else []):
        share = TE.assign(p=p).groupby("fips").apply(lambda g: np.average(g.p, weights=g.acres), include_groups=False)
        C[f"{name} | {kind}"] = share
        f_ = fsa_share.reindex(share.index)
        cdl_ = TE.groupby("fips").apply(lambda g: np.average(g.y == 1, weights=g.acres), include_groups=False).reindex(share.index)
        rows.append({"features": name, "training": kind, "field_auc": roc_auc_score(TE.y[ok], p[ok]) if LAB else np.nan,
                     "county_r": stats.pearsonr(share, f_)[0], "county_r_vs_cdl": stats.pearsonr(share, cdl_)[0] if LAB else np.nan, "county_mae_pts": 100 * (share - f_).abs().mean(),
                     "pred_share_total": float(np.average(share, weights=TE.groupby("fips").acres.sum().reindex(share.index))),
                     "fsa_share_total": float(cs["Prevented Acres"].reindex(share.index).sum() / cs.reindex(share.index).sum().sum())})
C["cdl_share"] = TE.groupby("fips").apply(lambda g: np.average(g.y == 1, weights=g.acres), include_groups=False)
C["fsa_share"] = fsa_share.reindex(C.index)
C["name"] = TE.groupby("fips").NAME.first()
R = pd.DataFrame(rows)
tag = f"{a.train.replace(',', '+')}_to_{a.test}" + ("_allcrops" if a.neg_all_crops else "")
R.to_csv(ROOT / f"outputs/tables/s1_cross_{a.tag}_{tag}.csv", index=False)
C.to_csv(ROOT / f"outputs/tables/s1_cross_{a.tag}_{tag}_counties.csv")
pd.set_option("display.width", 200)
print(R.round(3).to_string(index=False))
if LAB:
    print("CDL vs FSA county r:", round(stats.pearsonr(C.cdl_share, C.fsa_share)[0], 3))
print(C.round(3).to_string())
