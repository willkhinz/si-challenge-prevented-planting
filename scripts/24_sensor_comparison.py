"""Step 24: which satellite data helps? Same labels (v3), same leave-one-county-out test, different inputs.

Feature sets (original region 033A025, corn/soy rotation fields):
  L      NISAR L-band GCOV (HH/HV, raw + neighbor-relative)          [the v3 model]
  SM     NISAR SME2 soil moisture (raw + neighbor-relative)
  W      OPERA DSWx surface water (HLS + S1)
  COH    NISAR GUNW 12-day interferometric coherence (raw + neighbor-relative)
  C      Sentinel-1 C-band (VV/VH, raw + neighbor-relative)          [if downloaded]
  combos: L+SM, L+W, L+SM+W, L+COH, L+SM+W+COH, C, L+C, L+C+SM+W
Each at two time horizons: full season, and "early" (data through Jun 30).
Metrics: county r / Spearman vs FSA corn+soy PP share (out-of-county), field ROC-AUC / PR-AUC.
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

from ppdetect.features import radar_features
from ppdetect.fsa import load_county_crop
from ppdetect.labels_v2 import cell_of
from ppdetect.models import metrics, xgb_model
from ppdetect.region import Region, load_radar_long_region

PROC = ROOT / "data" / "processed"
TAB = ROOT / "outputs" / "tables"
r = Region("033A025")
pred = pd.read_parquet(PROC / "field_predictions_v3.parquet")
fg = gpd.read_file(PROC / "fields.gpkg").to_crs(32614).set_index("field_id")
cell = cell_of(pd.DataFrame({"x": fg.geometry.centroid.x, "y": fg.geometry.centroid.y}))
rot = pred.index


def radar_block(long, prefix, cutoff):
    long = long[long.field_id.isin(rot)].join(cell, on="field_id")
    if cutoff:
        long = long[long.date <= cutoff]
    for col in ("hv_db", "hh_db"):
        long[col + "_rel"] = long[col] - long.groupby(["date", "cell"])[col].transform("median")
    F = radar_features(long.drop(columns=["hv_db_rel", "hh_db_rel", "cell"]))
    for v in ("hv_db_rel", "hh_db_rel"):
        w = long.pivot_table(index="field_id", columns="date", values=v)
        w.columns = [f"{v[:2]}R_{c:%m%d}" for c in w.columns]
        F = F.join(w)
    F = F[F.n_px >= 20].drop(columns="n_px")
    return F.add_prefix(prefix)


def sm_block(cutoff):
    sm = pd.read_parquet(r.interim / "sm_fields.parquet")
    sm.columns = pd.to_datetime(sm.columns)
    if cutoff:
        sm = sm[[c for c in sm.columns if c <= pd.Timestamp(cutoff)]]
    s = sm.loc[sm.index.isin(rot)]
    rel = s.sub(s.join(cell).groupby("cell").transform("median"), axis=0)
    a = s.copy(); a.columns = [f"sm_{c:%m%d}" for c in s.columns]
    b = rel.copy(); b.columns = [f"smR_{c:%m%d}" for c in rel.columns]
    return a.join(b)


def water_block(cutoff):
    w = pd.read_parquet(r.interim / "water_fields.parquet")
    early = cutoff is not None and cutoff < "2026-05-31"
    keep = [c for c in w.columns if ("spring" in c or ("planting" in c and not early) or (cutoff is None and "summer" in c)) and "looks" not in c]
    return w[keep]


def coh_block(cutoff):
    p = r.interim / "coh_fields.parquet"
    if not p.exists():
        return None
    c = pd.read_parquet(p)
    c = c[sorted(c.columns)]
    if cutoff:  # a pair is usable once its second (later) acquisition exists
        c = c[[k for k in c.columns if pd.Timestamp(k[:8]) <= pd.Timestamp(cutoff)]]
    s = c.loc[c.index.isin(rot)]
    rel = s.sub(s.join(cell).groupby("cell").transform("median"), axis=0)
    a = s.copy(); a.columns = [f"coh_{k[4:8]}" for k in s.columns]
    b = rel.copy(); b.columns = [f"cohR_{k[4:8]}" for k in rel.columns]
    return a.join(b)


def load_s1(cutoff):
    d = r.interim / "s1stats"
    files = sorted(d.glob("*.parquet")) if d.exists() else []
    if not files:
        return None
    import re
    frames = []
    for p in files:
        df = pd.read_parquet(p)
        df["date"] = pd.to_datetime(re.match(r"(\d{8})", p.name).group(1))
        frames.append(df)
    return radar_block(pd.concat(frames), "C_", cutoff)


fsa = load_county_crop(2026)
cs = fsa[fsa.fips.isin(pred.fips.unique()) & fsa.Crop.isin(["CORN", "SOYBEANS"])].groupby("fips")[["Prevented Acres", "Planted Acres"]].sum()
cs["fsa_share"] = cs["Prevented Acres"] / (cs["Prevented Acres"] + cs["Planted Acres"])


def evaluate(F, name, horizon):
    D = F.join(pred[["fips", "acres", "rel_jun30", "rel_jul", "label"]], how="inner")
    L = D[D.rel_jun30.notna() & D.rel_jul.notna()]
    y = (L.label == "unplanted").astype(int)
    cols = list(F.columns)
    oof = pd.Series(np.nan, index=L.index)
    shares = {}
    for g in sorted(D.fips.unique()):
        m = xgb_model()
        m.fit(L[L.fips != g][cols], y[L.fips != g])
        oof[L.fips == g] = m.predict_proba(L[L.fips == g][cols])[:, 1]
        te = D[D.fips == g]
        shares[g] = (te.acres * m.predict_proba(te[cols])[:, 1]).sum() / te.acres.sum()
    j = cs.join(pd.Series(shares, name="s"))
    met = metrics(y, oof)
    row = {"features": name, "horizon": horizon, "n_features": len(cols), "county_r": stats.pearsonr(j.fsa_share, j.s)[0],
           "county_spearman": stats.spearmanr(j.fsa_share, j.s)[0], "mean_share": j.s.mean(),
           "field_roc_auc": met["roc_auc"], "field_pr_auc": met["pr_auc"], "field_f1": met["f1"]}
    print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in row.items()}, flush=True)
    return row


rows = []
for horizon, cut in (("full season", None), ("through Jun 30", "2026-06-30"), ("through May 15", "2026-05-15"),
                     ("pre-season (through Apr 30)", "2026-04-30")):
    Lb = radar_block(load_radar_long_region(r), "L_", cut)
    SM = sm_block(cut)
    W = water_block(cut)
    C = load_s1(cut)
    COH = coh_block(cut)
    sets = {"L": Lb, "SM": SM, "W": W, "L+SM": Lb.join(SM), "L+W": Lb.join(W), "L+SM+W": Lb.join(SM).join(W)}
    if COH is not None:
        sets.update({"COH": COH, "L+COH": Lb.join(COH), "SM+COH": SM.join(COH), "L+SM+W+COH": Lb.join(SM).join(W).join(COH)})
    if C is not None:
        sets.update({"C": C, "L+C": Lb.join(C), "L+C+SM+W": Lb.join(C).join(SM).join(W)})
    if cut and cut < "2026-05-31":  # water windows extend past these cutoffs, and water carries no signal: drop it
        sets = {k: v for k, v in sets.items() if "W" not in k.replace("COH", "")}
    for name, F in sets.items():
        rows.append(evaluate(F, name, horizon))
out = pd.DataFrame(rows)
out.to_csv(TAB / "sensor_comparison.csv", index=False)
print(out.round(3).to_string(index=False))
