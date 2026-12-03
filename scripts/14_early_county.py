"""Step 14: county-level 'how early?' - refit the v3 model with radar dates only up to each cutoff
and compare out-of-county predicted shares with FSA. Uses the same labels as v3 (labels come from
Jun 30 / mid-July optical, so this asks how early RADAR could reproduce them)."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy import stats

from ppdetect.features import load_radar_long, radar_features
from ppdetect.fsa import load_county_crop
from ppdetect.labels_v2 import cell_of
from ppdetect.models import xgb_model

PROC = ROOT / "data" / "processed"
TAB = ROOT / "outputs" / "tables"
pred = pd.read_parquet(PROC / "field_predictions_v3.parquet")
fg = gpd.read_file(PROC / "fields.gpkg").to_crs(32614).set_index("field_id")
cen = pd.DataFrame({"x": fg.geometry.centroid.x, "y": fg.geometry.centroid.y})
cell = cell_of(cen)
rot_ids = pred.index
radar = load_radar_long()
radar = radar[radar.field_id.isin(rot_ids)].join(cell, on="field_id")
for col in ("hv_db", "hh_db"):
    radar[col + "_rel"] = radar[col] - radar.groupby(["date", "cell"])[col].transform("median")
fsa = load_county_crop(2026)
cs = fsa[fsa.fips.isin(pred.fips.unique()) & fsa.Crop.isin(["CORN", "SOYBEANS"])].groupby("fips")[["Prevented Acres", "Planted Acres"]].sum()
cs["fsa_share"] = cs["Prevented Acres"] / (cs["Prevented Acres"] + cs["Planted Acres"])


def feats(cut):
    long = radar[radar.date <= cut]
    F = radar_features(long.drop(columns=["hv_db_rel", "hh_db_rel", "cell"]))
    for v in ("hv_db_rel", "hh_db_rel"):
        wide = long.pivot_table(index="field_id", columns="date", values=v)
        wide.columns = [f"{v[:2]}R_{c:%m%d}" for c in wide.columns]
        F = F.join(wide)
    return F[F.n_px >= 20].drop(columns="n_px")


rows = []
for cut in ["2026-05-31", "2026-06-17", "2026-06-29", "2026-07-11", "2026-07-23", "2026-08-16", "2026-10-31"]:
    F = feats(cut)
    D = F.join(pred[["fips", "acres", "rel_jun30", "rel_jul", "label"]])
    L = D[D.rel_jun30.notna() & D.rel_jul.notna()]
    y = (L.label == "unplanted").astype(int)
    shares = {}
    for g in sorted(D.fips.unique()):
        m = xgb_model()
        m.fit(L[L.fips != g][F.columns], y[L.fips != g])
        te = D[D.fips == g]
        shares[g] = (te.acres * m.predict_proba(te[F.columns])[:, 1]).sum() / te.acres.sum()
    j = cs.join(pd.Series(shares, name="s"))
    r = stats.pearsonr(j.fsa_share, j.s)[0]
    rows.append({"cutoff": cut, "n_dates": int(radar[radar.date <= cut].date.nunique()), "county_r": r,
                 "spearman": stats.spearmanr(j.fsa_share, j.s)[0], "mean_share": j.s.mean(), "fsa_mean_share": j.fsa_share.mean()})
    print(rows[-1], flush=True)
pd.DataFrame(rows).to_csv(TAB / "time_to_detect_county_v3.csv", index=False)
