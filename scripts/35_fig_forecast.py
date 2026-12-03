"""Step 35 (fig11): forecasting prevented planting from PAST years only (SMAP + IMERG rain + FSA history).
A: total corn+soy PP acres in ND+SD+MN per year: FSA vs. forecast made with data through Jul 5 vs. history baseline.
B: county-level r per test year: combined forecast (rain-model pattern scaled to the SMAP total) vs. SMAP + history vs. history."""
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
R = pd.read_csv(ROOT / "outputs/tables/forecast_multiyear.csv")
R = R[R.counties == "all"]
yrs = sorted(R.test_year.unique())
fc = R[(R.model == "combined (rain pattern, SMAP total)") & (R.cutoff == "Jul 5")].set_index("test_year")
sm = R[(R.model == "SMAP + history") & (R.cutoff == "Jul 5")].set_index("test_year")
hi = R[R.model == "history (mean of past years)"].set_index("test_year")
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
fig, (ax, bx) = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw={"width_ratios": [1.4, 1]})
x = np.arange(len(yrs))
w = 0.27
for i, (lab, vals, col) in enumerate([("FSA reported (truth)", fc.fsa_total, "#444444"),
                                      ("Forecast: satellite data through Jul 5 + history", fc.pred_total, "#257de0"),
                                      ("Baseline: average of past years", hi.pred_total, "#f47230")]):
    ax.bar(x + (i - 1) * w, vals.reindex(yrs) / 1e6, w * 0.9, color=col, label=lab)
ax.set_xticks(x, [str(y) for y in yrs])
ax.set_ylabel("Corn + soybean PP acres, ND+SD+MN (millions)")
ax.legend(frameon=False, fontsize=9)
ax.grid(axis="y", color="#eee")
ax.set_axisbelow(True)
ax.set_title("A  Total prevented planting: forecast from past years only", loc="left", fontsize=10, weight="bold")
fr = fc.r.reindex(yrs)
hr = hi.r.reindex(yrs)
bx.plot(yrs, fr, color="#257de0", marker="o", lw=2, label="Forecast (SMAP + rain + history)")
bx.plot(yrs, sm.r.reindex(yrs), color="#257de0", marker="o", lw=1.2, ls="--", alpha=0.6, label="SMAP + history (no rain)")
bx.plot(yrs, hr, color="#f47230", marker="s", lw=2, label="History baseline")
bx.axhline(0, color="#888", lw=0.8)
bx.set_ylim(-0.2, 1)
bx.set_ylabel("County r vs FSA (about 195 counties)")
bx.legend(frameon=False, fontsize=9, loc="upper right")
bx.grid(axis="y", color="#eee")
bx.set_axisbelow(True)
bx.set_title("B  Which counties: correlation per year", loc="left", fontsize=10, weight="bold")
fig.text(0.01, -0.03, "Each year is predicted by a model trained only on earlier years (FSA final county data 2015 onward + NASA SMAP L4 "
         "soil moisture + NASA GPM IMERG Late-Run rainfall).\nForecast uses data available by Jul 5; FSA's first release comes in August. Region total from SMAP + history; "
         "county pattern from the model with rainfall, scaled to that total.", fontsize=8, color="#555")
fig.tight_layout()
fig.savefig(ROOT / "outputs/figures/fig11_forecast_multiyear.png", dpi=200, bbox_inches="tight")
