"""Step 27 (fig8): WHEN does each NISAR signal tell prevented fields apart from planted ones?

For every date (or 12-day pair), the field-level ROC-AUC of the neighbor-relative value against the v3
labels (original 12 counties). AUC 0.5 = no information; above = PP fields higher than neighbors,
below = PP fields lower. Panel B: county-level agreement with FSA for each feature set (sensor_comparison.csv).
Output: outputs/figures/fig8_signal_timeline.png, outputs/tables/signal_timeline.csv
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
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


def auc_by_column(wide):
    """wide: field_id x date. Relative to the 10 km cell median, then AUC per column."""
    w = wide.loc[wide.index.isin(pred.index)]
    rel = w.sub(w.join(cell).groupby("cell").transform("median"), axis=0)
    rel = rel.reindex(lab.index)
    return {c: roc_auc_score(y[rel[c].notna()], rel[c].dropna()) for c in rel.columns if rel[c].notna().sum() > 1000}


rows = []
long = load_radar_long_region(r)
long = long[long.n >= 20]
hv = long.pivot_table(index="field_id", columns="date", values="hv_db")
for d, a in auc_by_column(hv).items():
    rows.append({"signal": "L-band HV backscatter", "date": d, "auc": a})
sm = pd.read_parquet(r.interim / "sm_fields.parquet")
sm.columns = pd.to_datetime(sm.columns)
for d, a in auc_by_column(sm).items():
    rows.append({"signal": "Soil moisture (NISAR L3)", "date": d, "auc": a})
coh = pd.read_parquet(r.interim / "coh_fields.parquet")
for k, a in auc_by_column(coh).items():
    t2, t1 = pd.Timestamp(k[:8]), pd.Timestamp(k[9:17])
    rows.append({"signal": "12-day coherence (NISAR InSAR)", "date": t1 + (t2 - t1) / 2, "auc": a, "pair": f"{t1:%m-%d}->{t2:%m-%d}"})
S = pd.DataFrame(rows).sort_values(["signal", "date"])
S.to_csv(TAB / "signal_timeline.csv", index=False)

COL = {"L-band HV backscatter": "#257de0", "Soil moisture (NISAR L3)": "#f47230", "12-day coherence (NISAR InSAR)": "#00b894"}
MK = {"L-band HV backscatter": "o", "Soil moisture (NISAR L3)": "s", "12-day coherence (NISAR InSAR)": "D"}
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
fig, (ax, bx) = plt.subplots(1, 2, figsize=(13, 4.8), gridspec_kw={"width_ratios": [2.1, 1]})
ax.axvspan(pd.Timestamp("2026-05-01"), pd.Timestamp("2026-06-10"), color="#000", alpha=0.05, lw=0)
ax.text(pd.Timestamp("2026-05-21"), 0.97, "planting window", ha="center", va="top", color="#555", fontsize=9)
ax.axhline(0.5, color="#888", lw=1, ls=(0, (4, 3)))
ax.text(pd.Timestamp("2026-10-20"), 0.515, "no information", color="#666", fontsize=8.5, ha="right")
for s, d in S.groupby("signal"):
    ax.plot(d.date, d.auc, color=COL[s], lw=2, marker=MK[s], ms=6, mec="white", mew=1, label=s)
ax.set_ylim(0.0, 1.0)
ax.set_ylabel("Field-level ROC-AUC\n(>0.5: PP higher than neighbors; <0.5: lower)")
ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
ax.grid(axis="y", color="#e6e6e6", lw=0.8)
ax.set_axisbelow(True)
ax.text(0.0, 1.06, "A  When each NISAR signal separates prevented fields from planted",
        transform=ax.transAxes, fontsize=10, weight="bold")
ax.legend(loc="lower left", frameon=False, fontsize=9)
c = S[S.signal.str.startswith("12-day")].set_index("pair").auc
for pair, txt in (("04-29->05-11", "untouched while\nneighbors planted"), ("07-22->08-15", "weeds / cover crop\nvs. crop canopy")):
    if pair in c.index:
        row = S[(S.get("pair") == pair)].iloc[0]
        ax.annotate(txt, (row.date, row.auc), xytext=(12, 10) if row.auc > 0.5 else (20, -40), textcoords="offset points",
                    fontsize=8.5, color="#333", arrowprops=dict(arrowstyle="-", color="#999", lw=0.8))

sc = pd.read_csv(TAB / "sensor_comparison.csv")
sc = sc[(sc.horizon == "full season") & (sc.features != "W")].sort_values("county_r")
bx.barh(sc.features, sc.county_r, color="#257de0", height=0.6)
for i, v in enumerate(sc.county_r):
    bx.text(v - 0.01, i, f"{v:.2f}", va="center", ha="right", color="white", fontsize=8.5)
bx.set_xlim(0.5, 1.0)
bx.set_xlabel("County r vs FSA prevented-planting share")
bx.grid(axis="x", color="#e6e6e6", lw=0.8)
bx.set_axisbelow(True)
bx.text(0.0, 1.06, "B  County agreement by input (12 counties)", transform=bx.transAxes, fontsize=10, weight="bold")
fig.text(0.01, -0.02, "L = NISAR L-band backscatter, SM = NISAR soil moisture, COH = NISAR 12-day coherence, W = OPERA surface water. "
         "Surface water alone (r = -0.29) not shown. All values out-of-county.", fontsize=8, color="#555")
fig.tight_layout()
fig.savefig(FIG / "fig8_signal_timeline.png", dpi=200, bbox_inches="tight")
print(S.groupby("signal").auc.agg(["min", "max", "count"]))
