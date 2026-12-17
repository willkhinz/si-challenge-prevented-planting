"""Step 53: plain-language versions of the three website charts (Will, Dec 4: no red, and judges are assumed to know nothing).

The paper figures (fig2, fig8, fig13 in outputs/figures) stay as they are. This step redraws the same numbers for the site:
plain titles, no acronyms on the chart itself, site colours (blue, green, purple; never red), and two layouts each:
a wide one for laptops and a stacked one for phones (served with <picture>).

  site/assets/site_signatures[_m].png   fig2: fields behind their neighbors, radar echo and greenness through the season
  site/assets/site_signals[_m].png      fig8: when each NISAR measurement tells unplanted fields apart, and county match by mix
  site/assets/site_no_labels[_m].png    fig13: estimating a year with nothing from that year

Inputs: outputs/tables/signal_timeline.csv, sensor_comparison.csv, two_stage_counties.csv; fig2's series are computed once
from the field tables (as in step 11) and cached in outputs/tables/site_signatures.csv. Pass --fresh to recompute them.
"""
import io
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter
from PIL import Image

PROC, TAB, OUT = ROOT / "data/processed", ROOT / "outputs/tables", ROOT / "site/assets"
INK, GREY, GRID = "#1d1d1f", "#6e6e73", "#e3e3e8"
BLUE, GREEN, PURPLE = "#0071e3", "#248a3d", "#8944ab"


def style(fs):
    plt.rcParams.update({"font.family": ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"], "font.size": fs,
                         "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#c7c7cc",
                         "axes.labelcolor": GREY, "xtick.color": GREY, "ytick.color": GREY, "text.color": INK,
                         "axes.titleweight": "bold", "axes.titlesize": fs * 1.08, "axes.titlelocation": "left",
                         "axes.titlepad": fs * 1.1, "legend.frameon": False})


def save(fig, name):
    fig.savefig(OUT / name, dpi=150, bbox_inches="tight", pad_inches=0.12, transparent=True)
    plt.close(fig)
    print("wrote", name)


# ---------------------------------------------------------------- fig2: behind the neighbors
def signature_series():
    cache = TAB / "site_signatures.csv"
    if cache.exists() and "--fresh" not in sys.argv:
        return pd.read_csv(cache, parse_dates=["date"])
    import geopandas as gpd
    from ppdetect.features import load_radar_long, load_s2_long
    from ppdetect.labels_v2 import cell_of, relative_ndvi
    pred = pd.read_parquet(PROC / "field_predictions_v3.parquet")
    fg = gpd.read_file(PROC / "fields.gpkg").to_crs(32614).set_index("field_id")
    cell = cell_of(pd.DataFrame({"x": fg.geometry.centroid.x, "y": fg.geometry.centroid.y}))
    ids, lab = pred.index, pred.label
    radar = load_radar_long()
    radar = radar[radar.field_id.isin(ids)].join(cell, on="field_id")
    radar["v"] = radar.hv_db - radar.groupby(["date", "cell"]).hv_db.transform("median")
    s2 = load_s2_long()
    good = s2[s2.clear].groupby("date").size()
    good = good.index[good >= 0.2 * s2.field_id.nunique()]
    nd = relative_ndvi(s2[s2.clear & s2.field_id.isin(ids) & s2.date.isin(good)], cell, ids).rename(columns={"ndvi_rel": "v"})
    rows = []
    for grp in ("planted", "unplanted"):
        f = lab.index[lab == grp]
        for sig, d in (("radar", radar), ("ndvi", nd)):
            g = d[d.field_id.isin(f)].groupby("date").v
            rows.append(pd.DataFrame({"group": grp, "signal": sig, "median": g.median(), "q25": g.quantile(.25), "q75": g.quantile(.75)}))
    S = pd.concat(rows).reset_index()
    S.to_csv(cache, index=False)
    return S


def draw_signatures(axs, S, fs):
    for ax, sig, title, ylab in ((axs[0], "radar", "Radar echo, compared with neighbors", "Difference from neighbors (dB)"),
                                 (axs[1], "ndvi", "Greenness, compared with neighbors", "Difference from neighbors")):
        ax.axvspan(pd.Timestamp("2026-05-25"), pd.Timestamp("2026-07-05"), color="#000", alpha=.045, lw=0)
        ax.axhline(0, color="#aeaeb2", lw=1)
        for grp, c in (("planted", GREEN), ("unplanted", BLUE)):
            d = S[(S.signal == sig) & (S.group == grp)].sort_values("date")
            ax.fill_between(d.date, d.q25, d.q75, color=c, alpha=.13, lw=0)
            ax.plot(d.date, d["median"], color=c, lw=2.6, marker="o", ms=fs * .3, mec="white", mew=.8)
        ax.set_title(title)
        ax.set_ylabel(ylab)
        ax.xaxis.set_major_locator(mdates.MonthLocator(bymonthday=1))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
        ax.grid(axis="y", color=GRID, lw=.8)
        ax.set_axisbelow(True)
        lo, hi = ax.get_ylim()
        ax.text(pd.Timestamp("2026-06-14"), hi, "planting\ndeadlines", ha="center", va="top", color=GREY, fontsize=fs * .8)
    R = S[(S.signal == "radar") & (S.group == "unplanted")].set_index("date")["median"]
    p = R.idxmax()
    axs[0].annotate("May 23: soaked soil\nechoes back strongly", (p, R[p]), xytext=(pd.Timestamp("2026-07-12"), R[p] * .98),
                    va="center", fontsize=fs * .85, arrowprops=dict(arrowstyle="-", color="#8e8e93", lw=.9))
    axs[0].text(pd.Timestamp("2026-08-20"), -3.3, "Less crop all summer", ha="center", va="top",
                fontsize=fs * .85, color=BLUE)
    N = S[(S.signal == "ndvi") & (S.group == "unplanted")].set_index("date")["median"]
    q = N.idxmin()
    axs[1].annotate("Mid-July: far less green", (q, N[q]), xytext=(pd.Timestamp("2026-07-30"), N[q] + .01), va="center",
                    fontsize=fs * .85, arrowprops=dict(arrowstyle="-", color="#8e8e93", lw=.9))
    axs[1].text(pd.Timestamp("2026-08-26"), .17, "Caught up\nin August", ha="center", va="top", fontsize=fs * .85, color=BLUE)


def signatures():
    S = signature_series()
    h = [Line2D([], [], color=GREEN, lw=2.6, label="Planted on time"),
         Line2D([], [], color=BLUE, lw=2.6, label="Behind its neighbors (likely never planted)")]
    for name, fs, size, rows in (("site_signatures.png", 13.5, (10.6, 4.5), False), ("site_signatures_m.png", 15, (5.6, 10.2), True)):
        style(fs)
        fig, axs = plt.subplots(2 if rows else 1, 1 if rows else 2, figsize=size)
        draw_signatures(axs, S, fs)
        fig.legend(handles=h, loc="lower center", ncol=1 if rows else 2, bbox_to_anchor=(.5, 1.0), fontsize=fs * .95,
                   handlelength=1.6, columnspacing=2.2)
        fig.tight_layout(h_pad=2.2, w_pad=3)
        save(fig, name)


# ---------------------------------------------------------------- fig8: which measurements, and when
NAMES = {"L": "Radar echo", "SM": "Soil moisture", "COH": "Ground change", "W": "Standing water"}
COMBO = {"L+SM+W+COH": "All four", "L+SM+W": "Echo + moisture + water", "L+SM": "Echo + moisture", "L+COH": "Echo + ground change",
         "L+W": "Echo + water", "SM+COH": "Moisture + ground change"}
SIG = {"L-band HV backscatter": ("Radar echo", BLUE, "o"), "Soil moisture (NISAR L3)": ("Soil moisture", PURPLE, "s"),
       "12-day coherence (NISAR InSAR)": ("Ground change between passes", GREEN, "D")}


def draw_signal_lines(ax, S, fs, short=False):
    ax.axvspan(pd.Timestamp("2026-05-01"), pd.Timestamp("2026-06-10"), color="#000", alpha=.045, lw=0)
    ax.text(pd.Timestamp("2026-05-21"), .015, "planting\nwindow", ha="center", va="bottom", color=GREY, fontsize=fs * .8)
    ax.axhline(.5, color="#aeaeb2", lw=1, ls=(0, (4, 3)))
    for s, (lab, c, m) in SIG.items():
        d = S[S.signal == s]
        ax.plot(d.date, d.auc, color=c, lw=2.4, marker=m, ms=fs * .42, mec="white", mew=1, label=lab)
    ax.set_ylim(0, 1)
    ax.set_yticks([0, .25, .5, .75, 1])
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonthday=1))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    ax.grid(axis="y", color=GRID, lw=.8)
    ax.set_axisbelow(True)
    ax.set_ylabel("Unplanted vs neighbors (AUC)" if short else "Score (AUC)")
    x1 = ax.get_xlim()[1]
    for y, t in (((.93, "higher ↑"), (.5, "same"), (.07, "lower ↓")) if short else
                 ((.93, "Unplanted fields\nhigher ↑"), (.5, "No difference"), (.07, "Unplanted fields\nlower ↓"))):
        ax.text(x1, y, "  " + t.replace("\n", "\n  "), va="center", ha="left", color=GREY, fontsize=fs * .8, clip_on=False)
    c = S[S.signal.str.startswith("12-day")].set_index("pair")
    for pair, txt, xy in (("04-29->05-11", "Ground untouched while\nneighbors were planted", (pd.Timestamp("2026-03-04"), .985)),
                          ("07-22->08-15", "Weeds vs real crops", (pd.Timestamp("2026-07-16"), .05))):
        if pair in c.index:
            ax.annotate(txt, (c.loc[pair, "date"], c.loc[pair, "auc"]), xytext=xy, va="top", fontsize=fs * .82,
                        arrowprops=dict(arrowstyle="-", color="#8e8e93", lw=.8))
    ax.set_title("When each NISAR measurement\ntells unplanted fields apart" if short else "When each NISAR measurement tells unplanted fields apart")


def draw_signal_bars(bx, sc, fs):
    lab = [COMBO.get(f, NAMES.get(f, f)) for f in sc.features]
    bx.barh(lab, sc.county_r, color=["#0e3d7e" if f == "L+SM+W+COH" else BLUE for f in sc.features], height=.62)
    for i, v in enumerate(sc.county_r):
        bx.text(v - .008, i, f"{v:.2f}", va="center", ha="right", color="white", fontsize=fs * .82, weight="bold")
    bx.set_xlim(.5, 1)
    bx.set_xticks([.5, .6, .7, .8, .9, 1])
    bx.set_xlabel("Match with FSA, county by county (1.0 = perfect)")
    bx.grid(axis="x", color=GRID, lw=.8)
    bx.set_axisbelow(True)
    bx.tick_params(axis="y", length=0, labelcolor=INK)
    bx.set_title("Which mix matches FSA best")


def signals():
    S = pd.read_csv(TAB / "signal_timeline.csv", parse_dates=["date"])
    sc = pd.read_csv(TAB / "sensor_comparison.csv")
    sc = sc[(sc.horizon == "full season") & sc.features.isin(list(NAMES) + list(COMBO)) & (sc.features != "W")].sort_values("county_r")
    for name, fs, rows in (("site_signals.png", 13.5, False), ("site_signals_m.png", 15, True)):
        style(fs)
        if rows:   # phones: two separate charts stacked, so the bar labels don't squeeze the line chart
            f1, ax = plt.subplots(figsize=(5.2, 5.6))
            f2, bx = plt.subplots(figsize=(5.2, 5.0))
            f2.subplots_adjust(left=.5, right=.97)
            parts = ((f1, ax), (f2, bx))
        else:
            fig, (ax, bx) = plt.subplots(1, 2, figsize=(11.2, 4.8), gridspec_kw={"width_ratios": [1.7, 1]})
        draw_signal_lines(ax, S, fs, short=rows)
        ax.legend(loc="upper center", bbox_to_anchor=(.5, -.1 if rows else -.09), ncol=1 if rows else 3, fontsize=fs * .9,
                  handlelength=1.6, columnspacing=1.6)
        draw_signal_bars(bx, sc, fs)
        if not rows:
            fig.tight_layout(h_pad=3, w_pad=3.5)
            save(fig, name)
            continue
        ims = []
        for f, _ in parts:
            b = io.BytesIO()
            f.savefig(b, dpi=150, bbox_inches="tight", pad_inches=.12, transparent=True)
            plt.close(f)
            ims.append(Image.open(b).convert("RGBA"))
        w, gap = max(i.width for i in ims), 60
        out = Image.new("RGBA", (w, sum(i.height for i in ims) + gap), (0, 0, 0, 0))
        out.paste(ims[0], (0, 0))
        out.paste(ims[1], (0, ims[0].height + gap))
        out.save(OUT / name, optimize=True)
        print("wrote", name)


# ---------------------------------------------------------------- fig13: no data from the year being estimated
YC = {2019: BLUE, 2020: PURPLE, 2026: GREEN}
RM = {"171D066": ("o", "10 SD counties"), "070D067": ("s", "5 SD counties"), "105A024": ("^", "24 MN + SD counties")}
P = [("history", "Each county's past average"), ("forecast", "Forecast from soil moisture and rain"),
     ("radar_em", "Radar, trained on another year")]


def no_labels():
    C = pd.read_csv(TAB / "two_stage_counties.csv")
    lim, spread = .75, .01
    pct = FuncFormatter(lambda v, _: f"{round(v * 100, 1):g}%")
    h = [Line2D([], [], marker="o", ls="", color=c, mec="white", ms=9, label=str(y)) for y, c in YC.items()]
    h += [Line2D([], [], marker=m, ls="", color="#8e8e93", mec="white", ms=9, label=t) for m, t in RM.values()]
    for name, fs, rows in (("site_no_labels.png", 13.5, False), ("site_no_labels_m.png", 15, True)):
        style(fs)
        fig, axes = plt.subplots(3 if rows else 1, 1 if rows else 3, figsize=(5.6, 15.4) if rows else (11.4, 4.6))
        for ax, (col, title) in zip(axes, P):
            ax.plot([0, lim], [0, lim], color="#c7c7cc", lw=1.2, zorder=0)
            ax.text(.665, .655, "perfect estimate", rotation=45, rotation_mode="anchor", ha="center", va="top", color=GREY,
                    fontsize=fs * .78, transform_rotates_text=True)
            for (reg, yr), d in C.groupby(["region", "year"]):
                ax.scatter(d.fsa, d[col].clip(upper=lim), s=fs * 4, marker=RM[reg][0], color=YC[yr], edgecolor="white", lw=1.3, zorder=3)
            rw = np.mean([np.corrcoef(g.fsa, g[col])[0, 1] for _, g in C.groupby(["region", "year"])
                          if g.fsa.std() > spread and g[col].std() > 0])
            ax.text(.04, .96, f"Ranking counties\nwithin a year: {rw:.2f}", transform=ax.transAxes, va="top", fontsize=fs * .95, weight="bold")
            ax.set_title(title)
            ax.set_xlim(-.02, lim)
            ax.set_ylim(-.02, lim)
            ax.xaxis.set_major_formatter(pct)
            ax.yaxis.set_major_formatter(pct)
            ax.set_xlabel("Share reported to FSA")
            ax.grid(color=GRID, lw=.8)
            ax.set_axisbelow(True)
            ax.set_aspect("equal")
            if rows or ax is axes[0]:
                ax.set_ylabel("Estimated share")
        fig.legend(handles=h, loc="lower center", bbox_to_anchor=(.5, 1.0), ncol=3 if rows else 6, fontsize=fs * .9,
                   handletextpad=.3, columnspacing=1.4)
        fig.tight_layout(h_pad=2.5, w_pad=2.5)
        save(fig, name)


# ---------------------------------------------------------------- fig3: the first 12 counties, each one hidden
LABEL_AT = {"Dickey": (0, 12, "center"), "LaMoure": (0, -13, "center"), "Sargent": (-9, 0, "right"), "Barnes": (0, 12, "center"),
            "Stutsman": (9, -4, "left"), "Griggs": (9, 2, "left"), "McPherson": (-9, 0, "right"), "McIntosh": (9, -4, "left"),
            "Kidder": (-3, 12, "right"), "Logan": (3, 12, "left"), "Emmons": (9, -7, "left"), "Campbell": (9, 5, "left")}


def subtitle(ax, text, fs):
    """Numbers for a panel, on a line between its title and the plot, so they never sit on top of a dot."""
    ax.set_title(ax.get_title(loc="left"), pad=fs * 2.5)
    ax.text(0, 1.025, text, transform=ax.transAxes, ha="left", va="bottom", fontsize=fs * .9, color=INK)


def county_check():
    cv = pd.read_csv(TAB / "county_validation_v3.csv")
    x, y = cv.fsa_share * 100, cv.pred_share_prob * 100
    r = np.corrcoef(x, y)[0, 1]
    style(13.5)
    fig, ax = plt.subplots(figsize=(6.4, 6.1))
    lim = 14
    ax.plot([0, lim], [0, lim], color="#c7c7cc", lw=1.2, zorder=0)
    ax.text(lim * .86, lim * .86, "perfect estimate", rotation=45, rotation_mode="anchor", ha="center", va="top", color=GREY,
            fontsize=13.5 * .78, transform_rotates_text=True)
    ax.scatter(x, y, s=70, color=BLUE, edgecolor="white", lw=1.5, zorder=3)
    for xi, yi, n in zip(x, y, cv.county):
        dx, dy, ha = LABEL_AT.get(n, (8, 0, "left"))
        ax.annotate(n, (xi, yi), xytext=(dx, dy), textcoords="offset points", ha=ha, va="center", fontsize=13.5 * .78, color="#3a3a3c")
    pct = FuncFormatter(lambda v, _: f"{v:g}%")
    ax.xaxis.set_major_formatter(pct)
    ax.yaxis.set_major_formatter(pct)
    ax.set_xlim(-.3, lim)
    ax.set_ylim(-.3, lim)
    ax.set_xticks(range(0, lim + 1, 2))
    ax.set_yticks(range(0, lim + 1, 2))
    ax.set_aspect("equal")
    ax.grid(color=GRID, lw=.8)
    ax.set_axisbelow(True)
    ax.set_xlabel("Share reported to FSA (corn and soybean acres)")
    ax.set_ylabel("Radar estimate, county never seen")
    ax.set_title("Each county estimated by a model which never saw it")
    subtitle(ax, f"Correlation {r:.2f} (likely range 0.69–0.98)", 13.5)
    fig.tight_layout()
    save(fig, "site_county_check.png")


# ---------------------------------------------------------------- fig10: 97 counties, three ways
def three_ways():
    d = pd.read_csv(TAB / "llp_county_predictions.csv")
    P3 = [("optical", "Taught by camera-made examples"), ("LLP", "Learning from county totals"),
          ("spatial", "Neighbors' FSA numbers*")]
    lim = 18
    pct = FuncFormatter(lambda v, _: f"{v:g}%")
    for name, fs, rows in (("site_97_counties.png", 13.5, False), ("site_97_counties_m.png", 15, True)):
        style(fs)
        fig, axes = plt.subplots(3 if rows else 1, 1 if rows else 3, figsize=(5.6, 15.4) if rows else (11.4, 4.7))
        for ax, (col, title) in zip(axes, P3):
            xs, ys = d.f * 100, d[col] * 100
            r = np.corrcoef(xs, ys)[0, 1]
            miss = (ys - xs).abs().mean()
            ax.plot([0, lim], [0, lim], color="#c7c7cc", lw=1.2, zorder=0)
            ax.scatter(xs, ys.clip(upper=lim), s=fs * 2.6, color=BLUE, edgecolor="white", lw=.9, alpha=.85, zorder=3)
            ax.set_title(title)
            subtitle(ax, f"Correlation {r:.2f} · average miss {miss:.1f} points", fs)
            ax.set_xlim(-.4, lim)
            ax.set_ylim(-.4, lim)
            ax.set_xticks([0, 5, 10, 15])
            ax.set_yticks([0, 5, 10, 15])
            ax.set_aspect("equal")
            ax.xaxis.set_major_formatter(pct)
            ax.yaxis.set_major_formatter(pct)
            ax.set_xlabel("Share reported to FSA")
            ax.grid(color=GRID, lw=.8)
            ax.set_axisbelow(True)
            if rows or ax is axes[0]:
                ax.set_ylabel("Estimated share")
        fig.tight_layout(h_pad=2.5, w_pad=2.5)
        fig.text(.01, -.02 if not rows else -.008, "*Not available in real time: it needs the same year's FSA report.", fontsize=fs * .78, color=GREY)
        save(fig, name)


# ---------------------------------------------------------------- fig12 / figS: the 2019 flood year, three regions
def flood_years():
    for tag in ("171D066", "070D067", "105A024"):
        panels = [("2019, each county hidden", pd.read_csv(TAB / f"s1_{tag}_2019_counties.csv"), "neighbor-relative")]
        for a_, b_ in ((2019, 2020), (2020, 2019)):
            f = TAB / f"s1_cross_{tag}_{a_}_to_{b_}_counties.csv"
            if f.exists():
                panels.append((f"Learned in {a_}, used in {b_}", pd.read_csv(f), "all | cross-year + EM prior shift"))
        h = [Line2D([], [], marker="o", ls="", color=BLUE, mec="white", ms=10, label="Radar estimate"),
             Line2D([], [], marker="s", ls="", color="#8e8e93", mec="white", ms=9, label="USDA crop map (the answer key)")]
        for suffix, fs, rows in (("", 13.5, False), ("_m", 15, True)):
            style(fs)
            n = len(panels)
            fig, axes = plt.subplots(n if rows else 1, 1 if rows else n, figsize=(5.6, 5.1 * n) if rows else (3.85 * n, 4.7), squeeze=False)
            axes = axes[:, 0] if rows else axes[0]
            for ax, (title, C, col) in zip(axes, panels):
                xs, ys, cd = C.fsa_share * 100, C[col] * 100, C.cdl_share * 100
                lim = max(xs.max(), ys.max(), cd.max()) * 1.1
                ax.plot([0, lim], [0, lim], color="#c7c7cc", lw=1.2, zorder=0)
                ax.scatter(xs, cd, s=fs * 3, marker="s", color="#8e8e93", edgecolor="white", lw=1.2, zorder=2)
                ax.scatter(xs, ys, s=fs * 4.4, color=BLUE, edgecolor="white", lw=1.4, zorder=3)
                r, rc = np.corrcoef(xs, ys)[0, 1], np.corrcoef(xs, cd)[0, 1]
                ax.set_title(title)
                subtitle(ax, f"Correlation: radar {r:.2f} · crop map {rc:.2f}", fs)
                ax.set_xlim(0, lim)
                ax.set_ylim(0, lim)
                ax.set_aspect("equal")
                ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}%"))
                ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}%"))
                ax.set_xlabel("Share reported to FSA")
                ax.grid(color=GRID, lw=.8)
                ax.set_axisbelow(True)
                if rows or ax is axes[0]:
                    ax.set_ylabel("Estimated share")
            fig.legend(handles=h, loc="lower center", bbox_to_anchor=(.5, 1.0), ncol=1 if rows else 2, fontsize=fs * .92,
                       handletextpad=.3, columnspacing=2)
            fig.tight_layout(h_pad=2.5, w_pad=2.5)
            save(fig, f"site_flood_{tag}{suffix}.png")


# ---------------------------------------------------------------- deck only: timing (fig4) and the yearly forecast (fig11 A)
def site_data():
    import json
    t = (ROOT / "site/assets/data.js").read_text()
    return json.loads(t[t.index("{"):t.rindex("}") + 1])


def timing():
    D = site_data()
    e12 = pd.DataFrame(D["early12"]).assign(date=lambda d: pd.to_datetime(d.cutoff))
    mon = {"Jun": 6, "Jul": 7, "Oct": 10}
    e97 = pd.DataFrame(D["early97"]).assign(date=lambda d: [pd.Timestamp(2026, mon[c.split()[0]], int(c.split()[1])) for c in d.cutoff])
    style(14)
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.axvline(pd.Timestamp("2026-08-12"), color=INK, lw=1, ls=(0, (3, 4)))
    ax.text(pd.Timestamp("2026-08-14"), .42, "FSA's first\nnumbers, Aug 12", fontsize=14 * .82, color=INK, va="bottom")
    for d, c, lab in ((e12, BLUE, "12 counties"), (e97, PURPLE, "97 counties")):
        ax.plot(d.date, d.r, color=c, lw=2.8, marker="o", ms=7, mec="white", mew=1.2)
        ax.text(d.date.iloc[-1] + pd.Timedelta(days=4), d.r.iloc[-1], lab, color=c, va="center", fontsize=14 * .9, weight="bold")
    j5 = e97[e97.cutoff == "Jul 5"].iloc[0]
    ax.annotate(f"Jul 5: {j5.r:.2f}", (j5.date, j5.r), xytext=(14, -30), textcoords="offset points", ha="left", fontsize=14 * .85,
                arrowprops=dict(arrowstyle="-", color="#8e8e93", lw=.8))
    ax.set_ylim(.4, 1)
    ax.set_xlim(pd.Timestamp("2026-05-20"), pd.Timestamp("2026-11-20"))
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonthday=1))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    ax.set_xlabel("Radar used up to this date")
    ax.set_ylabel("Correlation with FSA")
    ax.grid(axis="y", color=GRID, lw=.8)
    ax.set_axisbelow(True)
    ax.set_title("How good the county estimate is, by date")
    fig.tight_layout()
    save(fig, "site_timing.png")


def forecast():
    F = pd.DataFrame(site_data()["forecast"])
    style(14)
    fig, ax = plt.subplots(figsize=(10, 4.8))
    x, w = np.arange(len(F)), .27
    for k, (col, c, lab) in enumerate((("fsa", INK, "Reported to FSA"), ("forecast", BLUE, "Forecast, data up to Jul 5"),
                                       ("history", "#aeaeb2", "Average of past years"))):
        ax.bar(x + (k - 1) * w, F[col], w * .92, color=c, label=lab)
    ax.set_xticks(x, F.year)
    ax.tick_params(axis="x", length=0, labelcolor=INK)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}M" if v else "0"))
    ax.set_ylabel("Unplanted corn and soybean acres")
    ax.grid(axis="y", color=GRID, lw=.8)
    ax.set_axisbelow(True)
    ax.legend(loc="upper right", fontsize=14 * .88)
    ax.set_title("North Dakota, South Dakota and Minnesota: each year forecast from earlier years only")
    fig.tight_layout()
    save(fig, "site_forecast.png")


# ---------------------------------------------------------------- the model (paper fig 3; website chapter "Inside the model")
def model_figure():
    import json
    t = (ROOT / "site/assets/model.js").read_text()
    M = json.loads(t[t.index("{"):t.rindex("}") + 1])
    d = pd.to_datetime(M["dates"])
    E = {e["key"]: e for e in M["examples"]}
    style(13)
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(13.2, 4.4), gridspec_kw={"width_ratios": [1, 1.15, 1]})
    for x in (pd.Timestamp("2026-05-23"), pd.Timestamp("2026-07-22")):
        a.axvspan(x - pd.Timedelta(days=4), x + pd.Timedelta(days=4), color=BLUE, alpha=.08, lw=0)
    a.axhline(0, color="#aeaeb2", lw=1, ls=(0, (4, 3)))
    u = E["unplanted"]
    a.plot(d, u["leafR"], color=GREEN, lw=2.4, marker="o", ms=4, label="Leaf echo")
    a.plot(d, u["soilR"], color=BLUE, lw=2.4, marker="o", ms=4, label="Soil echo")
    a.text(d[-1], .35, "the neighbors", ha="right", va="bottom", color=GREY, fontsize=13 * .78)
    a.set_title("1  What it sees")
    subtitle(a, f"One field, {u['acres']} acres, vs the typical field nearby (dB)", 13)
    a.legend(loc="lower left", fontsize=13 * .8, handlelength=1.4)
    a.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[4, 6, 8, 10]))
    a.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    a.grid(axis="y", color=GRID, lw=.8)
    a.set_axisbelow(True)
    lr, sr = np.array(M["grid"]["leafR"]) * 100, np.array(M["grid"]["soilR"]) * 100
    off = pd.Timedelta(days=2.6)
    b.bar(d - off, lr, 5, color=GREEN, label="Leaf echo vs neighbors")      # on a date axis, like panel 1
    b.bar(d + off, sr, 5, color=BLUE, label="Soil echo vs neighbors")
    for j in (6, 11):
        b.text(d[j] - off, lr[j] + .5, f"{d[j]:%b} {d[j].day}", ha="center", va="bottom", fontsize=13 * .8, color=INK, weight="bold")
    b.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[4, 6, 8, 10]))
    b.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    b.set_ylim(0, 27)
    b.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}%"))
    b.set_title("2  What the 400 trees ask about most")
    subtitle(b, "Share of what the model learned, by pass", 13)
    b.legend(loc="upper left", fontsize=13 * .8, handlelength=1.2)
    b.grid(axis="y", color=GRID, lw=.8)
    b.set_axisbelow(True)
    for k, lab in (("unplanted", "likely never planted"), ("hard", "a hard one"), ("planted", "planted on time")):
        e = E[k]
        xs, ys = [0] + [q[0] for q in e["curve"]], [M["base"]] + [q[1] for q in e["curve"]]
        c.plot(xs, np.array(ys) * 100, color=BLUE, lw=2.2)
        c.text(408, ys[-1] * 100, f"{lab}\n{'under 1' if ys[-1] < .01 else round(ys[-1] * 100)}%", va="center", fontsize=13 * .78, color=INK)
    c.axhline(50, color="#aeaeb2", lw=1, ls=(0, (4, 3)))
    c.text(6, M["base"] * 100 + 3, f"start {M['base'] * 100:.1f}%", fontsize=13 * .78, color=GREY)
    c.set_xlim(0, 400)
    c.set_ylim(-2, 102)
    c.set_xticks([0, 100, 200, 300, 400])
    c.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}%"))
    c.set_xlabel("Trees added")
    c.set_title("3  The votes add up")
    subtitle(c, "Chance of never planted, three fields", 13)
    c.grid(axis="y", color=GRID, lw=.8)
    c.set_axisbelow(True)
    fig.tight_layout(w_pad=3)
    save(fig, "site_model.png")


def sync_sizes():
    """Keep the width/height attributes in site/src/index.html equal to the new files, so nothing jumps while they load."""
    import re
    src = ROOT / "site/src/index.html"
    h = src.read_text()
    for f in sorted(OUT.glob("site_*.png")):
        w, ht = Image.open(f).size
        h, n = re.subn(rf'((?:src|srcset)="assets/{f.name}"[^>]*?)width="\d+" height="\d+"', rf'\g<1>width="{w}" height="{ht}"', h)
        print(f"{f.name} {w}x{ht} ({n} tag)")
    src.write_text(h)


if __name__ == "__main__":
    signatures()
    signals()
    no_labels()
    county_check()
    three_ways()
    flood_years()
    timing()
    forecast()
    model_figure()
    sync_sizes()
