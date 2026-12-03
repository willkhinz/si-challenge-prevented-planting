"""Step 28 (fig9): NISAR L-band vs Sentinel-1 C-band, original 12 counties.

A: field-level ROC-AUC of neighbor-relative cross-pol backscatter (L: HV, C: VH) on each date (v3 labels).
B: out-of-county county r and field PR-AUC for L, C, L+C at each horizon (from sensor_comparison.csv).
Note: the labels come from optical greenness Jun 26-Jul 22. C-band VH responds strongly to green canopy,
so C-band dates inside that window partly re-measure the label (shaded).
Output: outputs/figures/fig9_l_vs_c.png, outputs/tables/l_vs_c_timeline.csv
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from ppdetect.labels_v2 import cell_of
from ppdetect.region import Region, load_radar_long_region

PROC, TAB, FIG = ROOT / "data/processed", ROOT / "outputs/tables", ROOT / "outputs/figures"
r = Region("033A025")
pred = pd.read_parquet(PROC / "field_predictions_v3.parquet")
lab = pred[pred.label.notna()]
y = (lab.label == "unplanted").astype(int)
fg = gpd.read_file(PROC / "fields.gpkg").to_crs(32614).set_index("field_id")
cell = cell_of(pd.DataFrame({"x": fg.geometry.centroid.x, "y": fg.geometry.centroid.y}))


def auc_long(long, col):
    out = {}
    long = long[long.field_id.isin(pred.index) & (long.n >= 20)].join(cell, on="field_id")
    long["rel"] = long[col] - long.groupby(["date", "cell"])[col].transform("median")
    for d, g in long.groupby("date"):
        rel = g.set_index("field_id").rel.reindex(lab.index)
        ok = rel.notna()
        if ok.sum() > 1000:
            out[d] = roc_auc_score(y[ok], rel[ok])
    return out


rows = [{"sensor": "NISAR L-band HV", "date": d, "auc": a} for d, a in auc_long(load_radar_long_region(r), "hv_db").items()]
frames = []
for p in sorted((r.interim / "s1stats").glob("*.parquet")):
    df = pd.read_parquet(p)
    df["date"] = pd.to_datetime(re.match(r"(\d{8})", p.name).group(1))
    frames.append(df)
rows += [{"sensor": "Sentinel-1 C-band VH", "date": d, "auc": a} for d, a in auc_long(pd.concat(frames), "hv_db").items()]
S = pd.DataFrame(rows).sort_values(["sensor", "date"])
S.to_csv(TAB / "l_vs_c_timeline.csv", index=False)

COL = {"NISAR L-band HV": "#257de0", "Sentinel-1 C-band VH": "#f47230"}
MK = {"NISAR L-band HV": "o", "Sentinel-1 C-band VH": "s"}
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
fig, (ax, bx) = plt.subplots(1, 2, figsize=(13, 4.8), gridspec_kw={"width_ratios": [2.1, 1]})
ax.axvspan(pd.Timestamp("2026-05-01"), pd.Timestamp("2026-06-10"), color="#000", alpha=0.05, lw=0)
ax.text(pd.Timestamp("2026-05-21"), 0.98, "planting window", ha="center", va="top", color="#555", fontsize=9)
ax.axvspan(pd.Timestamp("2026-06-26"), pd.Timestamp("2026-07-22"), color="#f2a600", alpha=0.12, lw=0)
ax.text(pd.Timestamp("2026-07-09"), 0.98, "optical label\nwindow", ha="center", va="top", color="#7a5a00", fontsize=9)
ax.axhline(0.5, color="#888", lw=1, ls=(0, (4, 3)))
for s, d in S.groupby("sensor"):
    ax.plot(d.date, d.auc, color=COL[s], lw=2, marker=MK[s], ms=6, mec="white", mew=1, label=s)
ax.set_ylim(0, 1)
ax.set_ylabel("Field-level ROC-AUC\n(>0.5: PP higher than neighbors; <0.5: lower)")
ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
ax.grid(axis="y", color="#e6e6e6", lw=0.8)
ax.set_axisbelow(True)
ax.legend(loc="lower left", frameon=False, fontsize=9)
ax.text(0, 1.06, "A  Cross-pol backscatter vs. neighbors, each date", transform=ax.transAxes, fontsize=10, weight="bold")

sc = pd.read_csv(TAB / "sensor_comparison.csv")
H = ["full season", "through Jun 30", "through May 15", "pre-season (through Apr 30)"]
HL = ["full\nseason", "thru\nJun 30", "thru\nMay 15", "thru\nApr 30"]
sets = [("L", "#257de0"), ("C", "#f47230"), ("L+C", "#00b894")]
x = np.arange(len(H))
w = 0.26
for i, (name, colr) in enumerate(sets):
    v = [sc[(sc.features == name) & (sc.horizon == h)].county_r.squeeze() if ((sc.features == name) & (sc.horizon == h)).any() else np.nan for h in H]
    bx.bar(x + (i - 1) * w, v, w * 0.9, color=colr, label=name)
    for xi, vi in zip(x + (i - 1) * w, v):
        if np.isfinite(vi):
            bx.text(xi, vi + 0.01, f"{vi:.2f}", ha="center", fontsize=7.5, color="#333")
bx.set_xticks(x, HL)
bx.set_ylim(0.4, 1.0)
bx.set_ylabel("County r vs FSA PP share")
bx.legend(frameon=False, fontsize=9, ncol=3, loc="upper right", bbox_to_anchor=(1, 1.0))
bx.grid(axis="y", color="#e6e6e6", lw=0.8)
bx.set_axisbelow(True)
bx.text(0, 1.06, "B  County agreement, out-of-county", transform=bx.transAxes, fontsize=10, weight="bold")
fig.tight_layout()
fig.savefig(FIG / "fig9_l_vs_c.png", dpi=200, bbox_inches="tight")
print(S.pivot_table(index="date", columns="sensor", values="auc").round(2).to_string())
