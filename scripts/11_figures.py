"""Step 11: figures for the write-up and video.

fig1_study_area.png        counties shaded by FSA PP share, NISAR footprint, inset location
fig2_signatures.png        mean radar (HV, HH) and NDVI time series: planted vs unplanted fields
fig3_county_validation.png predicted unplanted acres vs FSA prevented-planted acres (out-of-county)
fig4_time_to_detect.png    field-level PR-AUC vs latest radar date used
fig5_map_prob.png          map of P(unplanted) for every field, with zoom inset
fig6_radar_change.png      radar color composite (Jun vs Aug HV) over a high-PP area
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ppdetect.extract import load_image
from ppdetect.features import load_radar_long, load_s2_long

PROC = ROOT / "data" / "processed"
TAB = ROOT / "outputs" / "tables"
FIG = ROOT / "outputs" / "figures"
FIG.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 150})
C_PL, C_UN = "#2e7d32", "#c62828"

counties = gpd.read_file(PROC / "study_counties.gpkg").to_crs(32614)
fields = gpd.read_file(PROC / "fields.gpkg").to_crs(32614).set_index("field_id")
pred = pd.read_parquet(PROC / "field_predictions.parquet")

# ---- fig1 study area
fig, ax = plt.subplots(figsize=(7, 6))
counties.plot(ax=ax, column="pp_share", cmap="Reds", edgecolor="k", lw=0.6, legend=True,
              legend_kwds={"label": "FSA 2026 prevented-planting share (corn+soy)", "shrink": 0.6})
fp = gpd.read_file(PROC / "nisar_033A025_common_footprint.gpkg")
fp.boundary.plot(ax=ax, color="#1565c0", lw=1.5, ls="--")
for _, r in counties.iterrows():
    c = r.geometry.representative_point()
    ax.annotate(f"{r.NAME}\n{r.pp_share:.0%}", (c.x, c.y), ha="center", fontsize=7)
b = counties.total_bounds
ax.set_xlim(b[0] - 20000, b[2] + 20000); ax.set_ylim(b[1] - 20000, b[3] + 20000)
ax.set_axis_off(); ax.set_title("Study area: 12 James River valley counties (ND/SD)\nblue dashed = NISAR track 033A frame 025 coverage")
fig.savefig(FIG / "fig1_study_area.png", bbox_inches="tight"); plt.close(fig)

# ---- fig2 signatures
radar = load_radar_long()
lab = pd.read_parquet(PROC / "labeled_oof.parquet")
s2 = load_s2_long()
fig, axs = plt.subplots(1, 3, figsize=(13, 3.6))
for name, col, color in (("planted", "planted", C_PL), ("never planted", "unplanted", C_UN)):
    ids = lab.index[lab.label == col]
    r = radar[radar.field_id.isin(ids)].groupby("date")
    for ax, var in zip(axs[:2], ("hv_db", "hh_db")):
        m, q1, q3 = r[var].median(), r[var].quantile(0.25), r[var].quantile(0.75)
        ax.plot(m.index, m.values, "-o", ms=3, color=color, label=name)
        ax.fill_between(m.index, q1.values, q3.values, color=color, alpha=0.15)
    o = s2[s2.clear & s2.field_id.isin(ids)].groupby("date").ndvi
    m = o.median()
    axs[2].plot(m.index, m.values, ".-", ms=3, color=color, label=name)
    axs[2].fill_between(m.index, o.quantile(0.25).values, o.quantile(0.75).values, color=color, alpha=0.15)
for ax, t in zip(axs, ("NISAR HV (cross-pol) dB: canopy volume", "NISAR HH (co-pol) dB: soil moisture / water", "Sentinel-2 NDVI (clear days)")):
    ax.set_title(t, fontsize=9); ax.axvspan(pd.Timestamp("2026-05-25"), pd.Timestamp("2026-07-05"), color="0.85", alpha=0.5, lw=0)
    ax.tick_params(axis="x", rotation=30)
axs[0].legend(frameon=False)
axs[0].text(pd.Timestamp("2026-05-27"), axs[0].get_ylim()[1], "final + late\nplanting window", va="top", fontsize=7)
fig.suptitle("What planted and never-planted fields look like to radar and optical satellites (median, IQR)", fontsize=10)
fig.savefig(FIG / "fig2_signatures.png", bbox_inches="tight"); plt.close(fig)

# ---- fig3 county validation
cv = pd.read_csv(TAB / "county_validation.csv")
res = json.load(open(TAB / "results_summary.json"))
sub = cv[cv.model == "radar"]
fig, ax = plt.subplots(figsize=(5, 5))
ax.scatter(sub["Prevented Acres"] / 1000, sub.pred_unplanted_ac / 1000, s=40, color="#1565c0")
for _, r in sub.iterrows():
    ax.annotate(r["county"], (r["Prevented Acres"] / 1000, r["pred_unplanted_ac"] / 1000),
                fontsize=7, xytext=(3, 3), textcoords="offset points")
mx = max(sub["Prevented Acres"].max(), sub.pred_unplanted_ac.max()) / 1000 * 1.1
ax.plot([0, mx], [0, mx], "k--", lw=0.8, label="1:1")
rr = res["county_radar"]
ax.set_xlabel("FSA prevented-planted acres, 2026 (thousand, farmer-reported)")
ax.set_ylabel("Radar-predicted unplanted acres (thousand)")
ax.set_title(f"County check (each county predicted by a model\nthat never saw it): r = {rr['pearson_r_acres']:.2f}", fontsize=10)
ax.legend(frameon=False)
fig.savefig(FIG / "fig3_county_validation.png", bbox_inches="tight"); plt.close(fig)

# ---- fig4 time to detect
tt = pd.read_csv(TAB / "time_to_detect.csv")
fig, ax = plt.subplots(figsize=(6, 3.5))
x = pd.to_datetime(tt.cutoff).clip(upper=pd.Timestamp("2026-10-15"))
ax.plot(x, tt.pr_auc, "-o", label="PR-AUC (unplanted)")
ax.plot(x, tt.roc_auc, "-s", label="ROC-AUC")
ax.axvline(pd.Timestamp("2026-07-05"), color="0.5", ls=":", lw=1)
ax.text(pd.Timestamp("2026-07-06"), 0.05, "end of late-\nplanting period", fontsize=7)
ax.set_ylim(0, 1.02); ax.set_ylabel("score (held-out counties)"); ax.legend(frameon=False)
ax.set_title("How early can radar tell? (only radar dates up to each cutoff)", fontsize=10)
ax.tick_params(axis="x", rotation=30)
fig.savefig(FIG / "fig4_time_to_detect.png", bbox_inches="tight"); plt.close(fig)

# ---- fig5 probability map
f = fields.join(pred[["p_unplanted"]], how="inner")
fig, ax = plt.subplots(figsize=(9, 8))
counties.boundary.plot(ax=ax, color="k", lw=0.5)
f.plot(ax=ax, column="p_unplanted", cmap="RdYlGn_r", vmin=0, vmax=1, lw=0, legend=True,
       legend_kwds={"label": "P(field not planted in 2026)", "shrink": 0.6})
ax.set_axis_off(); ax.set_title("Radar-only prediction for 82,000+ fields")
fig.savefig(FIG / "fig5_map_prob.png", bbox_inches="tight", dpi=200); plt.close(fig)

# ---- fig6 radar change composite over the highest-PP county
imgs = sorted((ROOT / "data/interim/preview").glob("*_033A025.npz"))
def pick(prefix):
    return [p for p in imgs if p.name.startswith(prefix)][0]
hh_j, hv_j, tr, _ = load_image(pick("202606"))
_, hv_a, _, _ = load_image(pick("202608"))
top = counties.sort_values("pp_share", ascending=False).iloc[0]
xmin, ymin, xmax, ymax = top.geometry.bounds
c0, r0 = int((xmin - tr.c) / tr.a), int((tr.f - ymax) / -tr.e)
c1, r1 = int((xmax - tr.c) / tr.a), int((tr.f - ymin) / -tr.e)
def db(a): return 10 * np.log10(np.clip(a, 1e-5, None))
def st(a, lo, hi): return np.clip((a - lo) / (hi - lo), 0, 1)
rgb = np.dstack([st(db(hv_a[r0:r1, c0:c1]), -28, -14), st(db(hv_j[r0:r1, c0:c1]), -28, -14), st(db(hh_j[r0:r1, c0:c1]), -20, -4)])
rgb = np.nan_to_num(rgb)
fig, ax = plt.subplots(figsize=(8, 7))
ax.imshow(rgb, extent=(tr.c + c0 * tr.a, tr.c + c1 * tr.a, tr.f + r1 * tr.e, tr.f + r0 * tr.e))
counties[counties.fips == top.fips].boundary.plot(ax=ax, color="w", lw=0.8)
ax.set_axis_off()
ax.set_title(f"{top.NAME} County, NISAR L-band: red = HV August, green = HV June, blue = HH June\n"
             "red/orange = canopy grew (planted); dark/blue = no canopy (unplanted or water)", fontsize=9)
fig.savefig(FIG / "fig6_radar_change.png", bbox_inches="tight", dpi=200); plt.close(fig)
print("figures written to", FIG)
