"""Build per-field radar features from the NISAR time series, and reference labels from Sentinel-2.

Radar intuition (L-band, ~24 cm wavelength):
- HV ("cross-pol") comes mostly from volume scattering in vegetation. A growing corn or soybean
  canopy pushes HV up by several dB from June to August. A field that was never planted stays
  low (bare soil) or rises only a little (weeds or a late cover crop).
- HH ("co-pol") responds strongly to soil moisture and roughness. Standing water is very
  smooth, so it reflects the radar away: very dark HH. Saturated soil is bright.
So the time series of HV tells us "did a crop canopy ever develop?", and HH early in the
season tells us "was it flooded or saturated during the planting window?"
"""
from __future__ import annotations

import pathlib
import re

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
FS_DIR = ROOT / "data" / "interim" / "fieldstats"
S2_DIR = ROOT / "data" / "interim" / "s2"


def load_radar_long(pattern="*_033A025.parquet") -> pd.DataFrame:
    frames = []
    for p in sorted(FS_DIR.glob(pattern)):
        d = pd.to_datetime(re.match(r"(\d{8})", p.name).group(1))
        df = pd.read_parquet(p)
        df["date"] = d
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def window_stat(long: pd.DataFrame, col: str, start: str, end: str, how: str) -> pd.Series:
    m = (long.date >= start) & (long.date <= end)
    return long[m].groupby("field_id")[col].agg(how)


def radar_features(long: pd.DataFrame, cutoff: str | None = None) -> pd.DataFrame:
    """One row per field. If cutoff is given, only acquisitions up to that date are used
    (to ask "how early could we have known?")."""
    if cutoff is not None:
        long = long[long.date <= cutoff]
    long = long.copy()
    long["hhhv_db"] = long.hh_db - long.hv_db  # co/cross ratio: high for bare/smooth, lower for canopy

    wide_hv = long.pivot_table(index="field_id", columns="date", values="hv_db")
    wide_hh = long.pivot_table(index="field_id", columns="date", values="hh_db")
    wide_hv.columns = [f"hv_{c:%m%d}" for c in wide_hv.columns]
    wide_hh.columns = [f"hh_{c:%m%d}" for c in wide_hh.columns]

    feats = pd.DataFrame(index=wide_hv.index)
    W = {  # seasonal windows
        "spring": ("2026-04-01", "2026-05-31"),  # planting window
        "june": ("2026-06-01", "2026-06-30"),  # end of planting / late planting
        "jul": ("2026-07-01", "2026-07-31"),
        "aug": ("2026-08-01", "2026-08-31"),
        "sep": ("2026-09-01", "2026-09-30"),
    }
    for name, (a, b) in W.items():
        for col in ("hv_db", "hh_db", "hhhv_db"):
            s = window_stat(long, col, a, b, "mean")
            if len(s):
                feats[f"{col}_{name}"] = s
        s = window_stat(long, "hh_db", a, b, "min")
        if len(s):
            feats[f"hh_min_{name}"] = s
    # canopy growth signals
    hv_peak = window_stat(long, "hv_db", "2026-07-01", "2026-09-15", "max")
    hv_base = window_stat(long, "hv_db", "2026-04-01", "2026-06-15", "min")
    if len(hv_peak) and len(hv_base):
        feats["hv_peak_jul_sep"] = hv_peak
        feats["hv_growth"] = hv_peak - hv_base
    feats["hv_temporal_sd"] = long.groupby("field_id").hv_db.std()
    feats["hh_temporal_sd"] = long.groupby("field_id").hh_db.std()
    feats["speckle_sd_mean"] = long.groupby("field_id").hv_db_sd.mean()
    feats["n_px"] = long.groupby("field_id").n.median()
    feats = feats.join(wide_hv).join(wide_hh)
    return feats


def load_s2_long() -> pd.DataFrame:
    frames = []
    for p in sorted(S2_DIR.glob("*.parquet")):
        df = pd.read_parquet(p)
        df["date"] = pd.to_datetime(p.stem)
        frames.append(df)
    s2 = pd.concat(frames, ignore_index=True)
    s2["clear"] = s2.n_clear >= 0.8 * s2.n_total
    return s2


def s2_reference_labels(s2: pd.DataFrame) -> pd.DataFrame:
    """Confident reference labels from clear-sky NDVI.

    planted   : clearly developed a crop canopy (max clear NDVI Jul 1 - Aug 31 >= 0.65)
    unplanted : never developed one by the end of the late-planting window and stayed
                low through August (max NDVI Jun 15 - Jul 31 <= 0.35 AND Aug 1 - Aug 31 <= 0.45),
                with >= 3 clear looks in Jun 15 - Aug 31
    everything else is left unlabeled (ambiguous: weedy, cover crop, late-planted, cloudy).
    """
    c = s2[s2.clear]

    def wmax(a, b):
        m = (c.date >= a) & (c.date <= b)
        return c[m].groupby("field_id").ndvi.max()

    def wcount(a, b):
        m = (c.date >= a) & (c.date <= b)
        return c[m].groupby("field_id").size()

    df = pd.DataFrame(
        {
            "ndvi_max_julaug": wmax("2026-07-01", "2026-08-31"),
            "ndvi_max_jun15_jul": wmax("2026-06-15", "2026-07-31"),
            "ndvi_max_aug": wmax("2026-08-01", "2026-08-31"),
            "n_clear_summer": wcount("2026-06-15", "2026-08-31"),
        }
    )
    df["n_clear_summer"] = df.n_clear_summer.fillna(0)
    lab = pd.Series(pd.NA, index=df.index, dtype="object")
    planted = df.ndvi_max_julaug >= 0.65
    unplanted = (df.ndvi_max_jun15_jul <= 0.35) & (df.ndvi_max_aug.fillna(0) <= 0.45) & (df.n_clear_summer >= 3)
    lab[planted] = "planted"
    lab[unplanted] = "unplanted"
    df["label"] = lab
    return df


def add_neighbor_relative(long: pd.DataFrame, centroids: pd.DataFrame, cell_m: float = 10000) -> pd.DataFrame:
    """Subtract, for every date, the median of all fields in the same cell_m x cell_m grid cell.

    Why: radar brightness depends on the viewing (incidence) angle, which changes across the
    240 km swath, and on weather on the acquisition day (rain brightens bare soil). Fields that
    are near each other share both. Since most fields are planted, 'darker than my neighbors
    in August' is a robust sign of no canopy, wherever the field sits in the swath.
    centroids: DataFrame indexed by field_id with columns x, y (meters).
    """
    cell = (centroids.x // cell_m).astype(int).astype(str) + "_" + (centroids.y // cell_m).astype(int).astype(str)
    long = long.join(cell.rename("cell"), on="field_id")
    for col in ("hv_db", "hh_db"):
        med = long.groupby(["date", "cell"])[col].transform("median")
        long[col + "_rel"] = long[col] - med
    return long.drop(columns="cell")


def relative_features(long_rel: pd.DataFrame, cutoff: str | None = None) -> pd.DataFrame:
    if cutoff is not None:
        long_rel = long_rel[long_rel.date <= cutoff]
    W = {"spring": ("2026-04-01", "2026-05-31"), "june": ("2026-06-01", "2026-06-30"),
         "jul": ("2026-07-01", "2026-07-31"), "aug": ("2026-08-01", "2026-08-31"), "sep": ("2026-09-01", "2026-09-30")}
    out = {}
    for name, (a, b) in W.items():
        m = (long_rel.date >= a) & (long_rel.date <= b)
        if m.any():
            g = long_rel[m].groupby("field_id")
            out[f"hv_rel_{name}"] = g.hv_db_rel.mean()
            out[f"hh_rel_{name}"] = g.hh_db_rel.mean()
    f = pd.DataFrame(out)
    m = (long_rel.date >= "2026-07-01") & (long_rel.date <= "2026-09-15")
    if m.any():
        f["hv_rel_summer_mean"] = long_rel[m].groupby("field_id").hv_db_rel.mean()
        f["hv_rel_summer_min"] = long_rel[m].groupby("field_id").hv_db_rel.min()
    wide = long_rel.pivot_table(index="field_id", columns="date", values="hv_db_rel")
    wide.columns = [f"hvrel_{c:%m%d}" for c in wide.columns]
    return f.join(wide)
