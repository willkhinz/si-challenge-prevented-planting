"""Step 11b (fig7): the pipeline diagram, on its own so it can be redrawn without rebuilding every figure.
(The first version's labels overflowed their boxes; labels are now wrapped to fit, checked in the Dec 3 audit.)"""
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

FIG = pathlib.Path(__file__).resolve().parents[1] / "outputs/figures"
steps = ["NISAR L-band\nradar, 18 dates\n(6.8 GB files:\nstream only the\nchunks needed)",
         "20 m images\non one grid\n+ Sentinel-2\nNDVI",
         "82,615 USDA\nfield outlines\n(56,300 corn/soy\nrotation)",
         "Per-field\ntime series\nvs. my 10 km\nneighbors",
         "Optical labels\non clear days:\nbehind neighbors\nJun 30, mid-July",
         "Radar-only\nXGBoost,\n107 features\n(no clouds\nneeded)",
         "Tested on\ncounties it\nnever saw, vs\nFSA reports:\nr = 0.90"]
fig, ax = plt.subplots(figsize=(14, 3.0))
ax.set_xlim(0, len(steps)); ax.set_ylim(0, 1); ax.set_axis_off()
for i, s in enumerate(steps):
    ax.add_patch(FancyBboxPatch((i + 0.06, 0.08), 0.82, 0.84, boxstyle="round,pad=0.02",
                                fc="#e3f2fd" if i != 4 else "#fff3e0", ec="#1565c0"))
    ax.text(i + 0.47, 0.5, s, ha="center", va="center", fontsize=9, linespacing=1.35)
    if i < len(steps) - 1:
        ax.annotate("", (i + 1.06, 0.5), (i + 0.9, 0.5), arrowprops=dict(arrowstyle="->", color="#1565c0", lw=1.5))
fig.savefig(FIG / "fig7_pipeline.png", bbox_inches="tight", dpi=160)
plt.close(fig)
print("wrote", FIG / "fig7_pipeline.png")
