"""Reference labels, version 2: "behind the neighbors at the end of the planting window".

Lesson from v1 (documented in the lab notebook): in the 2026 James River valley, prevented-planting
fields do NOT stay bare all summer. Most green up from cover crops or weeds, so "never green"
captured only ~3% of FSA's PP acres. Absolute greenness also tracks regional moisture (wet east =
lush everything), which made county comparisons go the wrong way.

What does work is *relative timing*. On June 30, just after the corn and soybean final planting
dates, a field that was planted on time has emerged like its neighbors. A prevented field
(bare, flooded, or just reseeded to a cover crop) is clearly behind. We compare each field to
the median of the corn/soy-rotation fields in its own 10 km cell on the same clear day.

Scope: fields in corn/soybean rotation (corn or soy in both 2024 and 2025). These carry ~94% of
FSA's PP acres in the study counties (corn 197k + soy 58k of 272k).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# thresholds fixed here, sensitivity reported separately (see LAB_NOTEBOOK)
BEHIND_JUN30 = -0.25  # NDVI below the cell median on Jun 30
BEHIND_JUL = -0.15  # still behind in mid-July (Jul 13 / Jul 18)
NORMAL_JUN30 = -0.10
NORMAL_JUL = -0.05


def cell_of(centroids: pd.DataFrame, cell_m=10000) -> pd.Series:
    return ((centroids.x // cell_m).astype(int).astype(str) + "_" + (centroids.y // cell_m).astype(int).astype(str)).rename("cell")


def relative_ndvi(s2_clear: pd.DataFrame, cell: pd.Series, ref_ids) -> pd.DataFrame:
    """NDVI minus the median NDVI of reference fields (rotation fields) in the same cell and day."""
    d = s2_clear.join(cell, on="field_id")
    ref = d[d.field_id.isin(ref_ids)].groupby(["date", "cell"]).ndvi.median().rename("cell_med")
    d = d.join(ref, on=["date", "cell"])
    d["ndvi_rel"] = d.ndvi - d.cell_med
    return d


def labels_v2(s2_clear: pd.DataFrame, cell: pd.Series, rotation_ids) -> pd.DataFrame:
    d = relative_ndvi(s2_clear[s2_clear.field_id.isin(rotation_ids)], cell, rotation_ids)

    def w(a, b):
        m = (d.date >= a) & (d.date <= b)
        return d[m].groupby("field_id").ndvi_rel.mean()

    out = pd.DataFrame({"rel_jun30": w("2026-06-29", "2026-07-01"), "rel_jul": w("2026-07-12", "2026-07-19")})
    lab = pd.Series(pd.NA, index=out.index, dtype="object")
    behind = (out.rel_jun30 < BEHIND_JUN30) & (out.rel_jul < BEHIND_JUL)
    normal = (out.rel_jun30 > NORMAL_JUN30) & (out.rel_jul > NORMAL_JUL)
    lab[behind] = "unplanted"
    lab[normal] = "planted"
    out["label"] = lab
    return out
