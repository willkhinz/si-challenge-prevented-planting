"""Step 30 (fig10): ~100-county validation. Out-of-county predicted vs FSA corn+soy PP share for
(A) the optical-label model, (B) LLP (trained on other counties' FSA totals), (C) the spatial baseline.
Reads outputs/tables/llp_county_predictions.csv (county 10-fold)."""
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from scipy import stats

ROOT = pathlib.Path(__file__).resolve().parents[1]
TAB, FIG = ROOT / "outputs/tables", ROOT / "outputs/figures"
d = pd.read_csv(TAB / "llp_county_predictions.csv", dtype=str)
d = d.rename(columns={d.columns[0]: "fips"}).set_index("fips")
for c in ["optical", "LLP", "spatial", "f"]:
    d[c] = d[c].astype(float) * 100
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
fig, axs = plt.subplots(1, 3, figsize=(13, 4.4), sharey=True)
panels = [("optical", "A  Optical 'behind neighbors' labels"), ("LLP", "B  LLP: learned from county totals"),
          ("spatial", "C  Baseline: neighbors' FSA (geography)")]
for ax, (c, title) in zip(axs, panels):
    r = stats.pearsonr(d.f, d[c])[0]
    rho = stats.spearmanr(d.f, d[c])[0]
    mae = (d.f - d[c]).abs().mean()
    ax.scatter(d[c], d.f, s=22, color="#257de0", alpha=0.75, edgecolor="white", linewidth=0.6)
    m = max(d.f.max(), 17)
    ax.plot([0, m], [0, m], color="#888", lw=1, ls=(0, (4, 3)))
    ax.set_xlim(0, max(m, d[c].max() * 1.05))
    ax.set_ylim(0, m)
    ax.set_xlabel("Predicted PP share (%), county held out")
    ax.set_title(title, loc="left", fontsize=10, weight="bold")
    ax.text(0.97, 0.05, f"r = {r:.2f}\nSpearman = {rho:.2f}\nMAE = {mae:.1f} pts", transform=ax.transAxes,
            ha="right", va="bottom", fontsize=9, color="#333")
    ax.grid(color="#eee", lw=0.8)
    ax.set_axisbelow(True)
axs[0].set_ylabel("FSA reported PP share (%)\ncorn + soybeans, 2026")
fig.text(0.01, -0.03, f"{len(d)} counties in ND, SD and MN, 13 NISAR frames. County-grouped 10-fold: a county's own FSA number is never used "
         "to predict it. Dashed line = perfect agreement.", fontsize=8, color="#555")
fig.tight_layout()
fig.savefig(FIG / "fig10_multiregion_validation.png", dpi=200, bbox_inches="tight")
