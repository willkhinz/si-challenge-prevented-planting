"""Date-independent ('harmonized') features and labels, so one model can learn across NISAR frames
that were imaged on different dates and from different orbits.

Seasonal windows (2026):
  plant : May 15 - Jun 10   (planting window; only some frames have data -> NaN otherwise)
  late  : Jun 11 - Jul 05   (final dates + late planting)
  jul   : Jul 06 - Jul 28   (planted canopies pull ahead)
  aug   : Jul 29 - Aug 25
  sep   : Aug 26 - Sep 30
Everything is also expressed relative to the median of corn/soy-rotation fields in the same
10 km cell on the same date, which removes viewing-angle and weather differences between frames.
"""
from __future__ import annotations

import geopandas as gpd
import numpy as np
import pandas as pd

from .labels_v2 import BEHIND_JUL, BEHIND_JUN30, NORMAL_JUL, NORMAL_JUN30, cell_of
from .region import Region, load_radar_long_region, load_s2_long_region

WIN = {"plant": ("2026-05-15", "2026-06-10"), "late": ("2026-06-11", "2026-07-05"), "jul": ("2026-07-06", "2026-07-28"),
       "aug": ("2026-07-29", "2026-08-25"), "sep": ("2026-08-26", "2026-09-30")}


def region_fields(r: Region):
    fg = r.fields().to_crs(r.fields().estimate_utm_crs())
    rot = fg.crop2025.isin([1, 5]) & fg.crop2024.isin([1, 5])
    fg = fg[rot].set_index("field_id")
    cell = cell_of(pd.DataFrame({"x": fg.geometry.centroid.x, "y": fg.geometry.centroid.y}))
    meta = pd.DataFrame(fg.drop(columns="geometry"))[["fips", "NAME", "acres", "n_fallow_years", "fallow_2019", "fallow_2020"]]
    return meta, cell


def win_for(year: int = 2026):
    """The same seasonal windows in another year (for Sentinel-1 back-archive tests)."""
    return {w: (a.replace("2026", str(year)), b.replace("2026", str(year))) for w, (a, b) in WIN.items()}


def _windowed(long: pd.DataFrame, cols, prefix, year: int = 2026):
    out = {}
    for w, (a, b) in win_for(year).items():
        m = (long.date >= a) & (long.date <= b)
        if m.any():
            g = long[m].groupby("field_id")
            for c in cols:
                out[f"{prefix}{c}_{w}"] = g[c].mean()
    return pd.DataFrame(out)


def radar_harmonized(r: Region, cell: pd.Series, source="nisar", year: int = 2026) -> pd.DataFrame:
    if source == "nisar":
        long = load_radar_long_region(r)
        pre = "L_"
    else:  # sentinel-1 stats saved with same column names (hh<-VV, hv<-VH)
        import re
        d = r.interim / f"s1stats_{year}"
        if not d.exists():
            d = r.interim / "s1stats"  # original 2026 runs (scripts/21)
        frames = []
        for p in sorted(d.glob("*.parquet")):
            df = pd.read_parquet(p)
            df["date"] = pd.to_datetime(re.match(r"(\d{8})", p.name).group(1))
            frames.append(df)
        long = pd.concat(frames)
        pre = "C_"
    long = long[long.field_id.isin(cell.index) & (long.n >= 20)].join(cell, on="field_id")
    for c in ("hv_db", "hh_db"):
        long[c + "_rel"] = long[c] - long.groupby(["date", "cell"])[c].transform("median")
    long["hhhv"] = long.hh_db - long.hv_db
    F = _windowed(long, ["hv_db", "hh_db", "hv_db_rel", "hh_db_rel", "hhhv"], pre, year)
    early = long[long.date <= f"{year}-07-05"].groupby("field_id")
    summer = long[(long.date >= f"{year}-07-06") & (long.date <= f"{year}-09-15")].groupby("field_id")
    F[pre + "hv_growth"] = summer.hv_db.max() - early.hv_db.min()
    F[pre + "hvrel_summer_min"] = summer.hv_db_rel.min()
    F[pre + "hvrel_summer_max"] = summer.hv_db_rel.max()
    F[pre + "hv_sd"] = long.groupby("field_id").hv_db.std()
    return F


def sm_harmonized(r: Region, cell: pd.Series) -> pd.DataFrame | None:
    p = r.interim / "sm_fields.parquet"
    if not p.exists():
        return None
    sm = pd.read_parquet(p)
    sm.columns = pd.to_datetime(sm.columns)
    sm = sm.loc[sm.index.isin(cell.index)]
    long = sm.stack().rename("sm").reset_index().rename(columns={"level_1": "date"}).join(cell, on="field_id")
    long["sm_rel"] = long.sm - long.groupby(["date", "cell"]).sm.transform("median")
    return _windowed(long, ["sm", "sm_rel"], "")


def coh_harmonized(r: Region, cell: pd.Series) -> pd.DataFrame | None:
    """12-day interferometric coherence, raw and relative to the 10 km cell, averaged per window
    (a pair belongs to the window of its later acquisition)."""
    p = r.interim / "coh_fields.parquet"
    if not p.exists():
        return None
    c = pd.read_parquet(p)
    c = c.loc[c.index.isin(cell.index)]
    long = c.stack().rename("coh").reset_index().rename(columns={"level_1": "pair"})
    long["date"] = pd.to_datetime(long.pair.str[:8])
    long = long.join(cell, on="field_id")
    long["coh_rel"] = long.coh - long.groupby(["pair", "cell"]).coh.transform("median")
    F = _windowed(long, ["coh", "coh_rel"], "")
    late = long[long.date >= "2026-07-29"].groupby("field_id")
    F["coh_rel_postjul_mean"] = late.coh_rel.mean()
    return F


def water_harmonized(r: Region) -> pd.DataFrame | None:
    p = r.interim / "water_fields.parquet"
    if not p.exists():
        return None
    w = pd.read_parquet(p)
    return w[[c for c in w.columns if "looks" not in c]]


def labels_harmonized(r: Region, cell: pd.Series) -> pd.DataFrame:
    """Same rule as v2/v3, with windows instead of exact days:
    'end of planting' = clear looks Jun 26 - Jul 05; 'mid-July' = clear looks Jul 08 - Jul 22."""
    s2 = load_s2_long_region(r)
    good = s2[s2.clear].groupby("date").size()
    good = good.index[good >= 0.2 * s2.field_id.nunique()]
    d = s2[s2.clear & s2.date.isin(good) & s2.field_id.isin(cell.index)].join(cell, on="field_id")
    d["ndvi_rel"] = d.ndvi - d.groupby(["date", "cell"]).ndvi.transform("median")

    def w(a, b):
        m = (d.date >= a) & (d.date <= b)
        return d[m].groupby("field_id").ndvi_rel.mean()

    out = pd.DataFrame({"rel_jun30": w("2026-06-26", "2026-07-05"), "rel_jul": w("2026-07-08", "2026-07-22")})
    out["y"] = ((out.rel_jun30 < BEHIND_JUN30) & (out.rel_jul < BEHIND_JUL)).astype(float)
    out.loc[out.rel_jun30.isna() | out.rel_jul.isna(), "y"] = np.nan
    return out


def build_region_table(r: Region, with_s1=False) -> pd.DataFrame:
    meta, cell = region_fields(r)
    parts = [meta, radar_harmonized(r, cell)]
    sm = sm_harmonized(r, cell)
    if sm is not None:
        parts.append(sm)
    coh = coh_harmonized(r, cell)
    if coh is not None:
        parts.append(coh)
    w = water_harmonized(r)
    if w is not None:
        parts.append(w)
    if with_s1 and ((r.interim / "s1stats_2026").exists() or (r.interim / "s1stats").exists()):
        parts.append(radar_harmonized(r, cell, "s1"))
    T = parts[0]
    for p in parts[1:]:
        T = T.join(p, how="left")
    T = T.join(labels_harmonized(r, cell))
    T["region"] = r.tag
    T.index = r.tag + "_" + T.index.astype(str)
    return T
