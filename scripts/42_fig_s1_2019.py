"""Step 42 (fig12): the radar method in the 2019 flood year (Sentinel-1, region 171D066, 10 SD counties).
A: county share of corn+soy fields predicted unplanted (leave-one-county-out, neighbor-relative radar features)
   vs FSA prevented-planting share; USDA CDL 2019 fallow share shown as the independent reference.
B: if the cross-year table exists: same for a model trained on 2019 and applied to 2020 unchanged.
"""
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from scipy import stats

ROOT = pathlib.Path(__file__).resolve().parents[1]
TAB = ROOT / "outputs/tables"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
X = TAB / "s1_cross_2019_to_2020_counties.csv"
panels = [("A  2019 flood year: leave-one-county-out", pd.read_csv(TAB / "s1_2019_counties.csv"), "neighbor-relative")]
if X.exists():
    panels.append(("B  Trained on 2019, applied to 2020 unchanged", pd.read_csv(X), "neighbor-relative | cross-year"))
fig, axes = plt.subplots(1, len(panels), figsize=(5.6 * len(panels), 5), squeeze=False)
for ax, (title, C, col) in zip(axes[0], panels):
    lim = max(C.fsa_share.max(), C[col].max(), C.cdl_share.max()) * 1.1
    ax.plot([0, lim], [0, lim], color="#bbb", lw=1, zorder=0)
    ax.scatter(C.fsa_share, C[col], s=60, color="#257de0", edgecolor="white", lw=2, zorder=3,
               label=f"Sentinel-1 radar model (r {stats.pearsonr(C.fsa_share, C[col])[0]:.2f})")
    ax.scatter(C.fsa_share, C.cdl_share, s=40, marker="s", color="#888888", edgecolor="white", lw=2, zorder=2,
               label=f"USDA cropland map, fallow share (r {stats.pearsonr(C.fsa_share, C.cdl_share)[0]:.2f})")
    for _, r in C.iterrows():
        ax.annotate(r["name"], (r.fsa_share, r[col]), xytext=(5, 3), textcoords="offset points", fontsize=7.5, color="#444")
    ax.set_xlim(0, lim)
    ax.set_ylim(0, lim)
    ax.set_xlabel("FSA prevented-planting share (corn + soy)")
    ax.set_ylabel("Estimated unplanted share")
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    ax.set_title(title, loc="left", fontsize=10, weight="bold")
    ax.grid(color="#eee")
    ax.set_axisbelow(True)
fig.text(0.01, -0.03, "Each dot is a South Dakota county (region 171D066). Radar: OPERA RTC-S1 (Sentinel-1 C-band), field backscatter\n"
         "relative to the median of fields in the same 10 km cell; model trained on CDL fallow/idle labels.", fontsize=8, color="#555")
fig.tight_layout()
fig.savefig(ROOT / "outputs/figures/fig12_s1_flood_year.png", dpi=200, bbox_inches="tight")
