"""Step 44 (fig13): estimating county prevented planting with NO labels from the year being estimated.
Each dot is one county-year (2 SD regions x 2019 / 2020 / 2026, 45 county-years). x = FSA share, y = estimate.
Panels: county history (mean of earlier years) | past-years-only forecast (SMAP + IMERG + FSA history) |
Sentinel-1 radar model trained on another year's USDA CDL map, unplanted rate re-estimated by EM |
radar pattern scaled to the average of the forecast and EM levels.
"""
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

ROOT = pathlib.Path(__file__).resolve().parents[1]
C = pd.read_csv(ROOT / "outputs/tables/two_stage_counties.csv")
YC = {2019: "#257de0", 2020: "#f47230", 2026: "#00b894"}
RM = {"171D066": "o", "070D067": "s"}
P = [("history", "A  County history\n(mean of earlier years)"),
     ("forecast", "B  Forecast from past years\n(SMAP + IMERG rain + FSA history)"),
     ("radar_em", "C  Sentinel-1 trained on another year's\nUSDA map, rate re-estimated (EM)"),
     ("two_stage_avg_level", "D  Radar pattern, level = average of\nforecast and EM")]
plt.rcParams.update({"font.size": 9.5, "axes.spines.top": False, "axes.spines.right": False})
fig, axes = plt.subplots(1, 4, figsize=(17, 4.7), sharex=True, sharey=True)
lim = 0.75
for ax, (col, title) in zip(axes, P):
    ax.plot([0, lim], [0, lim], color="#bbb", lw=1, zorder=0)
    for (reg, yr), d in C.groupby(["region", "year"]):
        ax.scatter(d.fsa, d[col].clip(upper=lim), s=42, marker=RM[reg], color=YC[yr], edgecolor="white", lw=1.5, zorder=3)
    r = np.corrcoef(C.fsa, C[col])[0, 1]
    mae = 100 * (C[col] - C.fsa).abs().mean()
    ax.text(0.03, 0.97, f"r {r:.2f}\nerror {mae:.1f} share pts", transform=ax.transAxes, va="top", fontsize=9.5)
    ax.set_title(title, loc="left", fontsize=9.5, weight="bold")
    ax.set_xlim(-0.02, lim)
    ax.set_ylim(-0.02, lim)
    ax.set_xlabel("FSA prevented-planting share")
    ax.grid(color="#eee")
    ax.set_axisbelow(True)
axes[0].set_ylabel("Estimated share (no labels from that year)")
h = [Line2D([], [], marker="o", ls="", color=c, markeredgecolor="white", markersize=8, label=str(y)) for y, c in YC.items()]
h += [Line2D([], [], marker=m, ls="", color="#666", markeredgecolor="white", markersize=8, label=f"region {k}") for k, m in RM.items()]
axes[-1].legend(handles=h, frameon=False, fontsize=8.5, loc="lower right")
fig.tight_layout()
fig.text(0.01, -0.05, "Each dot is a South Dakota county in one year (45 county-years). Nothing from the estimated year's FSA or USDA "
         "data is used. For 2019 the radar model is trained on 2020; for 2020 on 2019; for 2026 on 2019 + 2020.", fontsize=8, color="#555")
fig.savefig(ROOT / "outputs/figures/fig13_no_labels.png", dpi=200, bbox_inches="tight")
