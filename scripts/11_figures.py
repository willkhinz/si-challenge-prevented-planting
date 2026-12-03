"""Step 11: figures for the write-up and video (final model v3).

fig1_study_area.png        counties shaded by FSA corn+soy PP share, NISAR coverage
fig2_signatures.png        radar HV/HH (relative to neighbors) and NDVI: behind vs normal fields
fig3_county_validation.png out-of-county predicted vs FSA PP acres, with shares inset
fig4_time_to_detect.png    field-level PR-AUC vs latest radar date used
fig5_map_prob.png          P(unplanted) for every corn/soy rotation field
fig6_radar_change.png      NISAR color composite zoom over a high-PP area
fig7_pipeline.png          simple pipeline diagram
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
from matplotlib.patches import FancyBboxPatch

from ppdetect.extract import load_image
from ppdetect.features import load_radar_long, load_s2_long
from ppdetect.labels_v2 import cell_of, relative_ndvi

PROC = ROOT / "data" / "processed"
TAB = ROOT / "outputs" / "tables"
FIG = ROOT / "outputs" / "figures"
FIG.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 150,
                     "savefig.dpi": 200})
C_PL, C_UN = "#2e7d32", "#c62828"

counties = gpd.read_file(PROC / "study_counties.gpkg").to_crs(32614)
fg = gpd.read_file(PROC / "fields.gpkg").to_crs(32614).set_index("field_id")
pred = pd.read_parquet(PROC / "field_predictions_v3.parquet")
cv = pd.read_csv(TAB / "county_validation_v3.csv", dtype={"fips": str})
rob = json.load(open(TAB / "robustness_v3.json"))
counties = counties.merge(cv[["fips", "fsa_share"]], on="fips", how="left")

# ---- fig1 study area
fig, ax = plt.subplots(figsize=(7, 6))
counties.plot(ax=ax, column="fsa_share", cmap="Reds", edgecolor="k", lw=0.6, legend=True, vmin=0,
              legend_kwds={"label": "FSA 2026 prevented-planting share (corn+soy)", "shrink": 0.6})
gpd.read_file(PROC / "nisar_033A025_common_footprint.gpkg").boundary.plot(ax=ax, color="#1565c0", lw=1.5, ls="--")
for _, r in counties.iterrows():
    c = r.geometry.representative_point()
    ax.annotate(f"{r.NAME}\n{r.fsa_share:.1%}", (c.x, c.y), ha="center", fontsize=7)
b = counties.total_bounds
ax.set_xlim(b[0] - 20000, b[2] + 20000); ax.set_ylim(b[1] - 20000, b[3] + 20000)
ax.set_axis_off()
ax.set_title("Study area: 12 James River valley counties (ND/SD)\nblue dashed = NISAR track 033A frame 025 (18 dates, Mar 12 - Oct 14 2026)", fontsize=9)
fig.savefig(FIG / "fig1_study_area.png", bbox_inches="tight"); plt.close(fig)

# ---- fig2 signatures (relative to neighbors)
cen = pd.DataFrame({"x": fg.geometry.centroid.x, "y": fg.geometry.centroid.y})
cell = cell_of(cen)
rot_ids = pred.index
lab = pred.label
radar = load_radar_long()
radar = radar[radar.field_id.isin(rot_ids)].join(cell, on="field_id")
for col in ("hv_db", "hh_db"):
    radar[col + "_rel"] = radar[col] - radar.groupby(["date", "cell"])[col].transform("median")
s2 = load_s2_long()
good_days = s2[s2.clear].groupby("date").size()
good_days = good_days.index[good_days >= 0.2 * s2.field_id.nunique()]  # skip mostly-cloudy days
d = relative_ndvi(s2[s2.clear & s2.field_id.isin(rot_ids) & s2.date.isin(good_days)], cell, rot_ids)
fig, axs = plt.subplots(1, 3, figsize=(13, 3.6))
groups = (("planted on time", lab.index[lab == "planted"], C_PL), ("behind neighbors (likely PP)", lab.index[lab == "unplanted"], C_UN))
for name, ids, color in groups:
    for ax, var in zip(axs[:2], ("hv_db_rel", "hh_db_rel")):
        g = radar[radar.field_id.isin(ids)].groupby("date")[var]
        m = g.median()
        ax.plot(m.index, m.values, "-o", ms=3, color=color, label=name)
        ax.fill_between(m.index, g.quantile(0.25).values, g.quantile(0.75).values, color=color, alpha=0.15)
    g = d[d.field_id.isin(ids)].groupby("date").ndvi_rel
    m = g.median()
    axs[2].plot(m.index, m.values, ".-", ms=3, color=color, label=name)
    axs[2].fill_between(m.index, g.quantile(0.25).values, g.quantile(0.75).values, color=color, alpha=0.15)
for ax, t in zip(axs, ("NISAR HV vs neighbors (dB): crop canopy", "NISAR HH vs neighbors (dB): soil / water", "Sentinel-2 NDVI vs neighbors")):
    ax.set_title(t, fontsize=9); ax.axhline(0, color="0.6", lw=0.6)
    ax.axvspan(pd.Timestamp("2026-05-25"), pd.Timestamp("2026-07-05"), color="0.85", alpha=0.5, lw=0)
    ax.tick_params(axis="x", rotation=30)
axs[2].legend(frameon=False, fontsize=8, loc="lower right")
for ax in axs:
    ax.text(pd.Timestamp("2026-06-15"), ax.get_ylim()[0], "planting\ndeadlines", ha="center", va="bottom", fontsize=7, color="0.35")
axs[0].annotate("May 23: soaked fields\nlight up (wet soil)", (pd.Timestamp("2026-05-23"), 3.9), xytext=(pd.Timestamp("2026-07-20"), 4.3),
                fontsize=7, arrowprops=dict(arrowstyle="->", color="0.3"))
fig.suptitle("Fields that never got planted fall behind their neighbors, and radar sees it (median and middle 50%)", fontsize=10)
fig.savefig(FIG / "fig2_signatures.png", bbox_inches="tight"); plt.close(fig)

# ---- fig3 county validation
fig, ax = plt.subplots(figsize=(5.2, 5))
x, y = cv["Prevented Acres"] / 1000, cv.pred_pp_acres_prob / 1000
ax.scatter(x, y, s=45, color="#1565c0", zorder=3)
for _, r in cv.iterrows():
    ax.annotate(r["county"], (r["Prevented Acres"] / 1000, r["pred_pp_acres_prob"] / 1000), fontsize=7, xytext=(3, 3), textcoords="offset points")
mx = max(x.max(), y.max()) * 1.1
ax.plot([0, mx], [0, mx], "k--", lw=0.8, label="1:1 (perfect)")
ra = rob["acres_prob"]
ax.set_xlabel("FSA prevented-planted acres, corn+soy 2026 (thousands)\n(farmer-reported, released months later)")
ax.set_ylabel("Radar-predicted unplanted acres (thousands)")
ax.set_title(f"Each county predicted by a model that never saw it\nshare r = {rob['bootstrap_r_prob']['r']:.2f} "
             f"(95% CI {rob['bootstrap_r_prob']['ci95'][0]:.2f}-{rob['bootstrap_r_prob']['ci95'][1]:.2f}), acres r = {ra['r_acres']:.2f}", fontsize=9)
ax.legend(frameon=False, loc="upper left")
fig.savefig(FIG / "fig3_county_validation.png", bbox_inches="tight"); plt.close(fig)

# ---- fig4 time to detect
t2 = pd.read_csv(TAB / "time_to_detect_v2.csv")
t3 = pd.read_csv(TAB / "time_to_detect_v3.csv")
tc = pd.read_csv(TAB / "time_to_detect_county_v3.csv")
fig, ax = plt.subplots(figsize=(6.5, 3.6))
for t, col, lbl, mk in ((tc, "county_r", "county totals vs FSA (r)", "-D"), (t2, "f1", "clear-cut fields (F1)", "-o"),
                        (t3, "pr_auc", "all fields (PR-AUC)", "-s")):
    xx = pd.to_datetime(t.cutoff).clip(upper=pd.Timestamp("2026-10-14"))
    ax.plot(xx, t[col], mk, label=lbl, ms=4)
ax.axvline(pd.Timestamp("2026-07-05"), color="0.5", ls=":", lw=1)
ax.text(pd.Timestamp("2026-07-06"), 0.05, "end of late-\nplanting period", fontsize=7)
ax.axvline(pd.Timestamp("2026-08-12"), color="#6a1b9a", ls=":", lw=1)
ax.text(pd.Timestamp("2026-08-13"), 0.05, "FSA's first\n2026 data", fontsize=7, color="#6a1b9a")
ax.set_ylim(0, 1.02); ax.set_ylabel("score on held-out counties"); ax.legend(frameon=False, fontsize=8)
ax.set_title("How early can radar tell? (using only radar dates up to each cutoff)", fontsize=10)
ax.tick_params(axis="x", rotation=30)
fig.savefig(FIG / "fig4_time_to_detect.png", bbox_inches="tight"); plt.close(fig)

# ---- fig5 probability map
f = fg.join(pred[["p_unplanted_loco"]], how="inner")
fig, ax = plt.subplots(figsize=(9, 8))
fg.drop(index=f.index).plot(ax=ax, color="0.88", lw=0)
f.plot(ax=ax, column="p_unplanted_loco", cmap="RdYlGn_r", vmin=0, vmax=0.6, lw=0, legend=True,
       legend_kwds={"label": "P(not planted in 2026), radar only, out-of-county", "shrink": 0.6})
counties.boundary.plot(ax=ax, color="k", lw=0.5)
ax.set_axis_off(); ax.set_title("Radar-only prediction for 56,000 corn/soybean fields (grey = other cropland)", fontsize=10)
fig.savefig(FIG / "fig5_map_prob.png", bbox_inches="tight"); plt.close(fig)

# ---- fig6 radar composite zoom (20 x 20 km in the highest-PP county)
imgs = {p.name[:8]: p for p in sorted((ROOT / "data/interim/preview").glob("*_033A025.npz"))}
hh_m, _, tr, _ = load_image(imgs["20260523"])
_, hv_jun, _, _ = load_image(imgs["20260616"])
_, hv_jul, _, _ = load_image(imgs["20260722"])
top = cv.sort_values("fsa_share", ascending=False).iloc[0]
topg = counties[counties.fips == top.fips].geometry.iloc[0]
sub = f[f.fips == top.fips]
hot = sub.sort_values("p_unplanted_loco", ascending=False).head(300).geometry.centroid
cx, cy = np.median(hot.x), np.median(hot.y)
half = 10000
c0, c1 = int((cx - half - tr.c) / tr.a), int((cx + half - tr.c) / tr.a)
r0, r1 = int((tr.f - (cy + half)) / -tr.e), int((tr.f - (cy - half)) / -tr.e)
def db(a): return 10 * np.log10(np.clip(a, 1e-5, None))
def st(a, lo, hi): return np.clip((a - lo) / (hi - lo), 0, 1)
rgb = np.nan_to_num(np.dstack([st(db(hv_jul[r0:r1, c0:c1]), -27, -13), st(db(hv_jun[r0:r1, c0:c1]), -27, -13), st(db(hh_m[r0:r1, c0:c1]), -22, -6)]))
ext = (tr.c + c0 * tr.a, tr.c + c1 * tr.a, tr.f + r1 * tr.e, tr.f + r0 * tr.e)
fig, axs = plt.subplots(1, 2, figsize=(12, 6))
axs[0].imshow(rgb, extent=ext)
axs[0].set_title("NISAR L-band: red = HV Jul 22, green = HV Jun 16, blue = HH May 23\nred/orange = canopy grew by late July; dark/blue = bare or wet", fontsize=8)
inwin = f.cx[ext[0]:ext[1], ext[2]:ext[3]]
fg.cx[ext[0]:ext[1], ext[2]:ext[3]].plot(ax=axs[1], color="0.9", lw=0)
inwin.plot(ax=axs[1], column="p_unplanted_loco", cmap="RdYlGn_r", vmin=0, vmax=0.6, lw=0.1, edgecolor="0.5")
axs[1].set_xlim(ext[0], ext[1]); axs[1].set_ylim(ext[2], ext[3])
axs[1].set_title("Model: probability each field was never planted", fontsize=8)
for a in axs:
    a.set_axis_off()
fig.suptitle(f"20 x 20 km close-up, {top['county']} County ND (FSA: {top.fsa_share:.1%} of corn+soy acres prevented)", fontsize=10)
fig.savefig(FIG / "fig6_radar_change.png", bbox_inches="tight"); plt.close(fig)

# ---- fig7 pipeline diagram
steps = ["NISAR L-band radar\n18 dates, 7 GB files\n(stream only needed chunks)", "20 m images on one grid\n+ Sentinel-2 NDVI\n(same grid)",
         "82,615 USDA field outlines\n(56,300 corn/soy rotation)", "Per-field time series\n'vs. my 10 km neighbors'",
         "Optical labels on clear days\n(behind neighbors on Jun 30\n& mid-July)", "Radar-only XGBoost\n107 features\n(no clouds needed)",
         "Checked on counties it never saw\nvs FSA farmer reports\nr = 0.90"]
fig, ax = plt.subplots(figsize=(14, 2.6))
ax.set_xlim(0, len(steps)); ax.set_ylim(0, 1); ax.set_axis_off()
for i, s in enumerate(steps):
    ax.add_patch(FancyBboxPatch((i + 0.05, 0.15), 0.85, 0.7, boxstyle="round,pad=0.02", fc="#e3f2fd" if i != 4 else "#fff3e0", ec="#1565c0"))
    ax.text(i + 0.475, 0.5, s, ha="center", va="center", fontsize=8)
    if i < len(steps) - 1:
        ax.annotate("", (i + 1.05, 0.5), (i + 0.92, 0.5), arrowprops=dict(arrowstyle="->", color="#1565c0"))
fig.savefig(FIG / "fig7_pipeline.png", bbox_inches="tight"); plt.close(fig)
print("figures written to", FIG)
