"""Draw the two figures new to the journal paper, at the size they print (6.5 in text width):
  figs/journal_study_area.pdf  study areas: 12 core counties + frame 033A025; 97-county expansion + Sentinel-1 regions
  figs/journal_workflow.pdf    workflow diagram of the core-area method
Data: Census county outlines (data/raw/census), FSA shares (outputs/tables), NISAR footprints (data/processed).
usage: ~/SI/.venv/bin/python ~/SI/paper/journal/make_figures_journal.py
"""
import pathlib

import geopandas as gpd
import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
from scipy import stats
import matplotlib.dates
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

matplotlib.use("Agg")
ROOT = pathlib.Path(__file__).resolve().parents[2]
TAB = ROOT / "outputs" / "tables"
OUT = pathlib.Path(__file__).resolve().parent / "figs"
OUT.mkdir(exist_ok=True)
W = 6.5
plt.rcParams.update({"font.size": 8.5, "font.family": "DejaVu Sans", "axes.linewidth": 0.6,
                     "pdf.fonttype": 42, "ps.fonttype": 42})

# ------------------------------------------------------------------------------------------------ study areas
cty = gpd.read_file(f"zip://{ROOT}/data/raw/census/cb_2024_us_county_500k.zip")
cty["fips"] = cty.STATEFP + cty.COUNTYFP
cty = cty[cty.STATEFP.isin(["38", "46", "27"])].to_crs(5070)
states = cty.dissolve("STATEFP")
l = pd.read_csv(TAB / "llp_county_predictions.csv", dtype={0: str})
l = l.rename(columns={l.columns[0]: "fips"})
l["fips"] = l.fips.astype(str).str.zfill(5)
core = pd.read_csv(TAB / "county_validation_v3.csv", dtype={"fips": str})
g97 = cty.merge(l[["fips", "f", "frame"]], on="fips")
gcore = cty.merge(core[["fips", "county", "fsa_share"]], on="fips")
inv = gpd.read_file(ROOT / "data/processed/nisar_gcov_james_2026.gpkg")
fr = inv[(inv.track == "033") & (inv.dir == "A") & (inv.frame == "025")].to_crs(5070).union_all().convex_hull
regions = {k: g97[g97.frame == k].dissolve() for k in ("171D066", "070D067", "105A024")}

cmap = plt.get_cmap("Blues")
vmax = 0.16
fig, (a1, a2) = plt.subplots(1, 2, figsize=(W, 3.35), gridspec_kw={"width_ratios": [1, 1.25]})
for ax in (a1, a2):
    ax.set_axis_off()
gcore.plot(ax=a1, column="fsa_share", cmap=cmap, vmin=0, vmax=vmax, edgecolor="#555555", linewidth=0.5)
gpd.GeoSeries([fr], crs=5070).boundary.plot(ax=a1, color="#333333", linewidth=0.9, linestyle="--")
for r in gcore.itertuples():
    p = r.geometry.representative_point()
    dx, dy = 0, 0
    if r.county == "Campbell":
        dx, dy = -2500, -1500
    elif r.county == "McPherson":
        dx, dy = 3500, -2500
    dark = r.fsa_share > 0.08
    a1.text(p.x + dx, p.y + dy, f"{r.county}\n{100 * r.fsa_share:.1f}%", ha="center", va="center", fontsize=6.1,
            color="white" if dark else "#111111")
b = gcore.total_bounds
pad = 25000
a1.set_xlim(b[0] - pad, b[2] + pad)
a1.set_ylim(b[1] - pad, b[3] + pad)
states.boundary.plot(ax=a1, color="#888888", linewidth=0.6)
a1.set_title("12 core counties, frame 033A025", fontsize=8.5)

states.plot(ax=a2, color="#f2f2f2", edgecolor="#888888", linewidth=0.6)
g97.plot(ax=a2, column="f", cmap=cmap, vmin=0, vmax=vmax, edgecolor="#9a9a9a", linewidth=0.25)
gcore.dissolve().boundary.plot(ax=a2, color="#111111", linewidth=0.9)
styles = {"171D066": ("#e08a00", "-"), "070D067": ("#7a3fb0", "-"), "105A024": ("#1a8a3a", "-")}
for k, rg in regions.items():
    c, ls = styles[k]
    rg.boundary.plot(ax=a2, color=c, linewidth=1.4, linestyle=ls)
for k, (x, y) in {"171D066": (0.14, 0.32), "070D067": (0.62, 0.06), "105A024": (0.67, 0.30)}.items():
    a2.text(x, y, k, transform=a2.transAxes, color=styles[k][0], fontsize=7.5, fontweight="bold")
a2.text(0.33, 0.62, "core", transform=a2.transAxes, fontsize=7.5, fontweight="bold")
for st, (x, y) in {"38": (0.10, 0.93), "46": (0.10, 0.10), "27": (0.88, 0.93)}.items():
    a2.text(x, y, {"38": "North Dakota", "46": "South Dakota", "27": "Minnesota"}[st], transform=a2.transAxes,
            fontsize=7, color="#555555")
a2.set_title("97-county expansion and Sentinel-1 regions", fontsize=8.5)
sm = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(0, 100 * vmax))
cb = fig.colorbar(sm, ax=[a1, a2], orientation="horizontal", fraction=0.045, pad=0.02, aspect=40)
cb.set_label("Corn and soybean acres reported to FSA as prevented in 2026 (%)", fontsize=8)
cb.ax.tick_params(labelsize=7.5)
fig.savefig(OUT / "journal_study_area.pdf", bbox_inches="tight", pad_inches=0.03)
plt.close(fig)
print("wrote", OUT / "journal_study_area.pdf")

# ------------------------------------------------------------------------------------------------ workflow
fig, ax = plt.subplots(figsize=(W, 2.3))
ax.set_xlim(0, 100)
ax.set_ylim(0, 36)
ax.set_axis_off()


def box(x, y, w, h, text, fc="#eaf2fb", ec="#2f6db3", ls="-"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.0", fc=fc, ec=ec, lw=0.9,
                                linestyle=ls))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=6.5, linespacing=1.3)


def arrow(x0, y0, x1, y1, ls="-", rad=0.0):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=8, lw=0.9, color="#333333",
                                 linestyle=ls, connectionstyle=f"arc3,rad={rad}"))


BW, BH, TOP, BOT = 18.4, 11.0, 23.0, 3.0
xs = [0.3, 20.3, 40.3, 60.3, 80.3]
top = ["NISAR GCOV\n18 dates\nHH and HV, 10 m", "20 m images\n(2$\\times$2 mean of\nlinear power)",
       "Field means (dB)\n56,300 rotation\nfields", "Minus the median\nof rotation fields\nin the 10 km cell",
       "XGBoost\n107 radar inputs\n400 trees"]
for x, t in zip(xs, top):
    box(x, TOP, BW, BH, t)
for a, b_ in zip(xs[:-1], xs[1:]):
    arrow(a + BW + 0.5, TOP + BH / 2, b_ - 0.5, TOP + BH / 2)
bot = [("Sentinel-2 NDVI\nclear days\n(labels only)", "#fff6e5", "#c77c00", "--"),
       ("Behind the neighbors\nin late June and\nmid-July: label $y_i$", "#fff6e5", "#c77c00", "--"),
       ("Probability $p_i$ for\nevery field of the\nheld-out county", "#eaf2fb", "#2f6db3", "-"),
       ("County share:\nacre-weighted\nmean of $p_i$", "#eaf2fb", "#2f6db3", "-"),
       ("Compare with\nFSA county share\n(evaluation only)", "#eeeeee", "#555555", "-")]
for x, (t, fc, ec, ls) in zip(xs, bot):
    box(x, BOT, BW, BH, t, fc, ec, ls)
arrow(xs[0] + BW + 0.5, BOT + BH / 2, xs[1] - 0.5, BOT + BH / 2, ls="--")
arrow(xs[1] + BW / 2, BOT + BH + 0.5, xs[4] + 2.0, TOP - 0.5, ls="--", rad=-0.12)
ax.text(14.0, 18.0, "train on the\nother 11 counties", fontsize=6.3, color="#c77c00", ha="center", va="center")
arrow(xs[4] + BW / 2, TOP - 0.5, xs[2] + BW - 2, BOT + BH + 0.5, rad=0.0)
arrow(xs[2] + BW + 0.5, BOT + BH / 2, xs[3] - 0.5, BOT + BH / 2)
arrow(xs[3] + BW + 0.5, BOT + BH / 2, xs[4] - 0.5, BOT + BH / 2)
fig.savefig(OUT / "journal_workflow.pdf", bbox_inches="tight", pad_inches=0.02)
plt.close(fig)
print("wrote", OUT / "journal_workflow.pdf")

# ================================================================================================ redrawn result figures
# Same tables as the notebook figures (scripts 27, 28, 35, 42, 44), drawn at print width so their text stays legible.
BLUE, ORANGE, GREEN, PURPLE, GREY = "#0072B2", "#E69F00", "#009E73", "#8E44AD", "#777777"


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(alpha=0.25, lw=0.5)
    ax.tick_params(labelsize=7.5)


def panel(ax, letter, title):
    ax.set_title(f"{letter}  {title}", fontsize=8.5, loc="left")


def one_to_one(ax, lim):
    ax.plot([0, lim], [0, lim], color=GREY, lw=0.7, ls="--")
    ax.set_xlim(0, lim)
    ax.set_ylim(0, lim)


# ---- signal timeline (replaces fig8)
st = pd.read_csv(TAB / "signal_timeline.csv", parse_dates=["date"])
sc = pd.read_csv(TAB / "sensor_comparison.csv")
fig, (a, b) = plt.subplots(1, 2, figsize=(W, 2.6), gridspec_kw={"width_ratios": [1.65, 1]})
for name, col, lab in [("L-band HV backscatter", BLUE, "HV backscatter"), ("Soil moisture (NISAR L3)", ORANGE, "Soil moisture"),
                       ("12-day coherence (NISAR InSAR)", GREEN, "12-day coherence")]:
    d = st[st.signal == name].sort_values("date")
    a.plot(d.date, d.auc, "o-", color=col, ms=2.8, lw=1.1, label=lab)
a.axhline(0.5, color=GREY, lw=0.7, ls="--")
a.axvspan(pd.Timestamp("2026-05-15"), pd.Timestamp("2026-06-10"), color="#dddddd", alpha=0.6, lw=0)
a.text(pd.Timestamp("2026-05-16"), 0.99, "planting\nwindow", fontsize=6.3, va="top")
a.set_ylim(0, 1)
a.set_ylabel("Field ROC-AUC vs. labels", fontsize=8)
a.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b"))
a.legend(fontsize=6.8, frameon=False, loc="lower left")
a.text(0.99, 0.97, "above 0.5: labeled fields higher\nbelow 0.5: lower", transform=a.transAxes, fontsize=6.3, ha="right", va="top", color=GREY)
style(a)
panel(a, "A", "Relative NISAR measurements, by date")
sets = ["L", "SM", "COH", "SM+COH", "L+SM", "L+COH", "L+SM+W+COH"]
d = sc[(sc.horizon == "full season") & sc.features.isin(sets)].set_index("features").loc[sets]
b.barh(range(len(sets)), d.county_r, color=BLUE, height=0.6)
for i, v in enumerate(d.county_r):
    b.text(v + 0.005, i, f"{v:.2f}", va="center", fontsize=6.8)
b.set_yticks(range(len(sets)))
b.set_yticklabels([s.replace("+", " + ") for s in sets], fontsize=7)
b.set_xlim(0.8, 1.0)
b.invert_yaxis()
b.set_xlabel("County r with FSA", fontsize=8)
style(b)
panel(b, "B", "County agreement, 12 counties")
fig.tight_layout()
fig.savefig(OUT / "journal_signal_timeline.pdf", bbox_inches="tight", pad_inches=0.03)
plt.close(fig)

# ---- L-band vs C-band (replaces fig9)
lc = pd.read_csv(TAB / "l_vs_c_timeline.csv", parse_dates=["date"])
fig, (a, b) = plt.subplots(1, 2, figsize=(W, 2.6), gridspec_kw={"width_ratios": [1.65, 1]})
for s_, col, lab in [("NISAR L-band HV", BLUE, "NISAR L-band HV"), ("Sentinel-1 C-band VH", ORANGE, "Sentinel-1 C-band VH")]:
    d = lc[lc.sensor == s_].sort_values("date")
    a.plot(d.date, d.auc, "o-", color=col, ms=2.8, lw=1.1, label=lab)
a.axhline(0.5, color=GREY, lw=0.7, ls="--")
a.axvspan(pd.Timestamp("2026-06-26"), pd.Timestamp("2026-07-22"), color="#f6e3b4", alpha=0.7, lw=0)
a.text(pd.Timestamp("2026-06-27"), 0.97, "optical\nlabel\nwindow", fontsize=6.3, va="top")
a.set_ylim(0, 1)
a.set_ylabel("Field ROC-AUC vs. labels", fontsize=8)
a.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b"))
a.legend(fontsize=6.8, frameon=False, loc="lower left")
style(a)
panel(a, "A", "Relative cross-polarized backscatter")
hz = [("full season", "Full\nseason"), ("through Jun 30", "To\nJun 30"), ("through May 15", "To\nMay 15"),
      ("pre-season (through Apr 30)", "To\nApr 30")]
x = range(len(hz))
for k, (f_, col, off) in enumerate([("L", BLUE, -0.27), ("C", ORANGE, 0.0), ("L+C", GREEN, 0.27)]):
    v = [sc[(sc.features == f_) & (sc.horizon == h)].county_r.iloc[0] for h, _ in hz]
    b.bar([i + off for i in x], v, width=0.26, color=col, label=f_.replace("+", " + "))
b.set_xticks(list(x))
b.set_xticklabels([t for _, t in hz], fontsize=7)
b.set_ylim(0.4, 1.0)
b.set_ylabel("County r with FSA", fontsize=8)
b.legend(fontsize=6.8, frameon=False, ncol=3, loc="upper right")
style(b)
panel(b, "B", "County agreement by horizon")
fig.tight_layout()
fig.savefig(OUT / "journal_l_vs_c.pdf", bbox_inches="tight", pad_inches=0.03)
plt.close(fig)

# ---- forecast from past years (replaces fig11); seed 0, data through July 5
fm = pd.read_csv(TAB / "forecast_multiyear.csv")
fm = fm[fm.counties == "all"]
comb = fm[(fm.model == "combined (rain pattern, SMAP total)") & (fm.cutoff == "Jul 5")].set_index("test_year")
smh = fm[(fm.model == "SMAP + history") & (fm.cutoff == "Jul 5")].set_index("test_year")
his = fm[fm.model == "history (mean of past years)"].set_index("test_year")
yrs = sorted(comb.index)
fig, (a, b) = plt.subplots(1, 2, figsize=(W, 2.6))
xx = range(len(yrs))
a.bar([i - 0.27 for i in xx], [comb.loc[y, "fsa_total"] / 1e6 for y in yrs], 0.26, color="#333333", label="FSA reported")
a.bar(list(xx), [comb.loc[y, "pred_total"] / 1e6 for y in yrs], 0.26, color=BLUE, label="Forecast (data to Jul 5)")
a.bar([i + 0.27 for i in xx], [his.loc[y, "pred_total"] / 1e6 for y in yrs], 0.26, color=ORANGE, label="Mean of past years")
a.set_xticks(list(xx))
a.set_xticklabels([str(y) for y in yrs], fontsize=7)
a.set_ylabel("Prevented acres (millions)", fontsize=8)
a.legend(fontsize=6.8, frameon=False)
style(a)
panel(a, "A", "Corn and soybean, ND + SD + MN")
yr2 = [y for y in yrs if y < 2026]
for df_, col, lab, mk in [(comb, BLUE, "Combined forecast", "o"), (smh, GREEN, "SMAP + history", "s"), (his, ORANGE, "History", "^")]:
    b.plot(yr2, [df_.loc[y, "r"] for y in yr2], marker=mk, color=col, lw=1.1, ms=3.5, label=lab)
b.axhline(0, color=GREY, lw=0.7)
b.set_ylabel("County r with FSA", fontsize=8)
b.set_xticks(yr2)
b.tick_params(axis="x", labelsize=7)
b.legend(fontsize=6.8, frameon=False)
style(b)
panel(b, "B", "Which counties, per test year")
fig.tight_layout()
fig.savefig(OUT / "journal_forecast.pdf", bbox_inches="tight", pad_inches=0.03)
plt.close(fig)

# ---- Sentinel-1 flood year and cross-year, region 171D066 (replaces fig12)
s19 = pd.read_csv(TAB / "s1_171D066_2019_counties.csv")
c1 = pd.read_csv(TAB / "s1_cross_171D066_2019_to_2020_counties.csv")
c2 = pd.read_csv(TAB / "s1_cross_171D066_2020_to_2019_counties.csv")
fig, axs = plt.subplots(1, 3, figsize=(W, 2.45))
spec = [(s19, "neighbor-relative", "A", "2019, county held out", 0.6),
        (c1, "all | cross-year + EM prior shift", "B", "Trained 2019, applied to 2020", 0.3),
        (c2, "all | cross-year + EM prior shift", "C", "Trained 2020, applied to 2019", 0.7)]
for ax, (d, col, L_, t, lim) in zip(axs, spec):
    one_to_one(ax, lim)
    ax.scatter(d.fsa_share, d[col], s=14, color=BLUE, label="Sentinel-1 model", zorder=3)
    ax.scatter(d.fsa_share, d.cdl_share, s=12, color=GREY, marker="s", label="CDL fallow share", zorder=2)
    r = stats.pearsonr(d.fsa_share, d[col])[0]
    ax.text(0.04, 0.93, f"model r = {r:.2f}", transform=ax.transAxes, fontsize=7)
    style(ax)
    panel(ax, L_, t)
    ax.set_xlabel("FSA prevented share", fontsize=7.5)
axs[0].set_ylabel("Estimated share", fontsize=8)
axs[0].legend(fontsize=6.3, frameon=False, loc="lower right")
fig.tight_layout()
fig.savefig(OUT / "journal_s1.pdf", bbox_inches="tight", pad_inches=0.03)
plt.close(fig)

# ---- no labels from the estimated year (replaces fig13)
tcn = pd.read_csv(TAB / "two_stage_counties.csv")
wy = pd.read_csv(TAB / "no_label_within_year.csv")
cols = {"070D067": PURPLE, "105A024": GREEN, "171D066": ORANGE}
mks = {2019: "o", 2020: "s", 2026: "^"}
spec = [("history", "A", "County history"), ("forecast", "B", "Forecast (SMAP, rain)"),
        ("radar_em", "C", "S1 pattern, EM level"), ("two_stage_avg_level", "D", "S1 pattern, mean level")]
fig, axs = plt.subplots(1, 4, figsize=(W, 2.15), sharey=True)
for ax, (m_, L_, t) in zip(axs, spec):
    one_to_one(ax, 0.7)
    for (reg, yr), g in tcn.groupby(["region", "year"]):
        ax.scatter(g.fsa, g[m_], s=9, color=cols[reg], marker=mks[yr], lw=0, alpha=0.85)
    pr = stats.pearsonr(tcn.fsa, tcn[m_])[0]
    ax.text(0.04, 0.92, f"pooled r {pr:.2f}\nwithin year {wy[m_].mean():.2f}", transform=ax.transAxes, fontsize=6.3,
            va="top")
    style(ax)
    panel(ax, L_, t)
    ax.set_xlabel("FSA share", fontsize=7.5)
    ax.title.set_fontsize(7.5)
axs[0].set_ylabel("Estimated share", fontsize=8)
from matplotlib.lines import Line2D
hand = [Line2D([], [], color=c, marker="o", lw=0, ms=4, label=k) for k, c in cols.items()] + \
       [Line2D([], [], color="#444444", marker=m, lw=0, ms=4, label=str(y)) for y, m in mks.items()]
fig.legend(handles=hand, loc="lower center", ncol=6, fontsize=6.8, frameon=False, bbox_to_anchor=(0.5, -0.06))
fig.tight_layout(rect=(0, 0.06, 1, 1))
fig.savefig(OUT / "journal_no_labels.pdf", bbox_inches="tight", pad_inches=0.03)
plt.close(fig)
print("wrote the five redrawn result figures")
