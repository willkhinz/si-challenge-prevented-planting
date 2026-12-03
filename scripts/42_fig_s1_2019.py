"""Step 42 (fig12): the radar method in the 2019 flood year (Sentinel-1). usage: 42_fig_s1_2019.py [region]
fig12 = region 171D066 (10 SD counties); other regions are saved as figS_s1_<region>.png (supplement).
A: county share of corn+soy fields predicted unplanted (leave-one-county-out, neighbor-relative radar features)
   vs FSA prevented-planting share; USDA CDL 2019 fallow share shown as the independent reference.
B, C: cross-year: trained on one year, applied to the other unchanged (all features; unplanted rate re-estimated
   from the predictions with EM prior-shift correction, Saerens et al. 2002).
"""
import pathlib
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from scipy import stats

ROOT = pathlib.Path(__file__).resolve().parents[1]
TAG = sys.argv[1] if len(sys.argv) > 1 else "171D066"
TAB = ROOT / "outputs/tables"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
panels = [("A  2019, leave-one-county-out", pd.read_csv(TAB / f"s1_{TAG}_2019_counties.csv"), "neighbor-relative")]
for a_, b_ in ((2019, 2020), (2020, 2019)):
    X = TAB / f"s1_cross_{TAG}_{a_}_to_{b_}_counties.csv"
    if X.exists():
        panels.append((f"{'BC'[len(panels) - 1]}  Trained on {a_}, applied to {b_} (no {b_} labels)", pd.read_csv(X),
                       "all | cross-year + EM prior shift"))
fig, axes = plt.subplots(1, len(panels), figsize=(5.2 * len(panels), 5), squeeze=False)
for ax, (title, C, col) in zip(axes[0], panels):
    lim = max(C.fsa_share.max(), C[col].max(), C.cdl_share.max()) * 1.1
    ax.plot([0, lim], [0, lim], color="#bbb", lw=1, zorder=0)
    ax.scatter(C.fsa_share, C[col], s=60, color="#257de0", edgecolor="white", lw=2, zorder=3,
               label=f"Sentinel-1 radar model (r {stats.pearsonr(C.fsa_share, C[col])[0]:.2f})")
    ax.scatter(C.fsa_share, C.cdl_share, s=40, marker="s", color="#888888", edgecolor="white", lw=2, zorder=2,
               label=f"USDA cropland map, fallow share (r {stats.pearsonr(C.fsa_share, C.cdl_share)[0]:.2f})")
    # up to 12 counties: name them all; more than that: name up to 8 of those farthest from the 1:1 line,
    # skipping a dot that sits within 5% of the axis of a name already placed (names would pile up)
    err = (C[col] - C.fsa_share).abs()
    show, placed = (C.index, None) if len(C) <= 12 else (err.sort_values(ascending=False).index, [])
    for i in show:
        r = C.loc[i]
        if placed is not None:
            if len(placed) == 8 or any(abs(r.fsa_share - x) < 0.05 * lim and abs(r[col] - y) < 0.05 * lim for x, y in placed):
                continue
            placed.append((r.fsa_share, r[col]))
        right = r.fsa_share > 0.8 * lim  # near the right edge: put the name on the left of the dot
        ax.annotate(r["name"], (r.fsa_share, r[col]), xytext=(-5 if right else 5, 3), textcoords="offset points",
                    ha="right" if right else "left", fontsize=7.5, color="#444")
    ax.set_xlim(0, lim)
    ax.set_ylim(0, lim)
    ax.set_xlabel("FSA prevented-planting share (corn + soy)")
    ax.set_ylabel("Estimated unplanted share")
    ax.legend(frameon=False, fontsize=8.5, loc="best")
    ax.set_title(title, loc="left", fontsize=10, weight="bold")
    ax.grid(color="#eee")
    ax.set_axisbelow(True)
fig.tight_layout()
STATES = {"46": "South Dakota", "27": "Minnesota", "38": "North Dakota"}
C0 = panels[0][1]
fp = C0[C0.columns[0]].astype(str).str.zfill(5).str[:2]
states = " or ".join(STATES.get(k, k) for k in sorted(fp.unique(), key=lambda k: -(fp == k).sum()))
named = "" if len(C0) <= 12 else " Only some of the counties farthest from the 1:1 line are named."
fig.text(0.01, -0.06, f"Each dot is a {states} county (region {TAG}, {len(C0)} counties).{named} Radar: OPERA RTC-S1 (Sentinel-1 C-band) field backscatter; "
         "A uses only features relative to the median of fields in the same 10 km cell, B and C use relative + absolute.\n"
         "Models are trained on USDA Cropland Data Layer fallow/idle labels. B, C: the new year's unplanted rate is re-estimated "
         "from the model's own predictions (EM prior-shift correction, Saerens et al. 2002).", fontsize=8, color="#555")
out = "fig12_s1_flood_year.png" if TAG == "171D066" else f"figS_s1_{TAG}.png"
fig.savefig(ROOT / "outputs/figures" / out, dpi=200, bbox_inches="tight")
