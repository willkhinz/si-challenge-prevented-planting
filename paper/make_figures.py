"""Paper versions of the website charts (Dec 4): the same numbers and colours as scripts/53_site_figures.py, drawn at the
size they print in the PDF, so their text prints at 7-10 pt instead of the 5-6 pt the website files shrink to.

  paper/figs/paper_signatures.png    Figure 2: fields behind their neighbors, radar echo and greenness (= site_signatures)
  paper/figs/paper_model.png         Figure 3: inside the model, one field, what the trees use, the votes (= site_model)
  paper/figs/paper_county_check.png  Figure 4 left: 12 counties, each estimated by a model which never saw it
  paper/figs/paper_timing.png        Figure 4 right: county match by how much radar was used
  paper/figs/paper_97_counties.png   Figure 5: 97 counties three ways (= site_97_counties)

The data loaders and the signature drawing are imported from step 53 (nothing on the website changes). The text width
of main.tex is 7.0 in (0.75 in margins), so a full-width figure is drawn 7.0 in wide and placed at \\linewidth.
Usage: ~/SI/.venv/bin/python paper/make_figures.py
"""
import importlib.util
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("site_figures", ROOT / "scripts/53_site_figures.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
plt, pd, np, mdates = m.plt, m.pd, m.np, m.mdates
FuncFormatter, Line2D = m.FuncFormatter, m.Line2D
BLUE, GREEN, PURPLE, INK, GREY, GRID = m.BLUE, m.GREEN, m.PURPLE, m.INK, m.GREY, m.GRID
OUT = ROOT / "paper/figs"
OUT.mkdir(exist_ok=True)
W = 7.0          # text width in inches
FS = 9.5         # base font size, as printed
PCT = FuncFormatter(lambda v, _: f"{v:g}%")


def save(fig, name):
    fig.savefig(OUT / name, dpi=300, bbox_inches="tight", pad_inches=0.04, facecolor="white")
    plt.close(fig)
    print("wrote", name)


def sub(ax, text, fs=FS):
    """A line of numbers between a panel's title and its plot (as on the website)."""
    ax.set_title(ax.get_title(loc="left"), pad=fs * 1.9)
    ax.text(0, 1.02, text, transform=ax.transAxes, ha="left", va="bottom", fontsize=fs * .85, color=INK)


def signatures():
    S = m.signature_series()
    m.style(FS)
    fig, axs = plt.subplots(1, 2, figsize=(W, 2.5))
    m.draw_signatures(axs, S, FS)
    for ax in axs:
        for ln in ax.get_lines():
            ln.set_linewidth(1.8)
        # the website shades May 25 - Jul 5 (through the late-planting period); the paper shades only the final
        # planting dates, May 25 (corn) to Jun 10 (soybeans), as its label says
        for patch in list(ax.patches):
            patch.remove()
        ax.axvspan(pd.Timestamp("2026-05-25"), pd.Timestamp("2026-06-10"), color="#000", alpha=.045, lw=0)
        for txt in ax.texts:
            if txt.get_text() == "planting\ndeadlines":
                txt.set_text("final\nplanting\ndates")
                txt.set_x(pd.Timestamp("2026-06-02"))
    h = [Line2D([], [], color=GREEN, lw=2, label="Planted on time"),
         Line2D([], [], color=BLUE, lw=2, label="Behind its neighbors (likely never planted)")]
    fig.tight_layout(w_pad=2)
    fig.legend(handles=h, loc="lower center", ncol=2, bbox_to_anchor=(.5, .99), fontsize=FS * .95, handlelength=1.6,
               columnspacing=2.2)
    save(fig, "paper_signatures.png")


def model_figure():
    t = (ROOT / "site/assets/model.js").read_text()
    M = json.loads(t[t.index("{"):t.rindex("}") + 1])
    d = pd.to_datetime(M["dates"])
    E = {e["key"]: e for e in M["examples"]}
    fs = FS * .95
    m.style(fs)
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(W, 2.3), gridspec_kw={"width_ratios": [1, 1.1, 1]})
    for x in (pd.Timestamp("2026-05-23"), pd.Timestamp("2026-07-22")):
        a.axvspan(x - pd.Timedelta(days=4), x + pd.Timedelta(days=4), color=BLUE, alpha=.08, lw=0)
    a.axhline(0, color="#aeaeb2", lw=.9, ls=(0, (4, 3)))
    u = E["unplanted"]
    a.plot(d, u["leafR"], color=GREEN, lw=1.7, marker="o", ms=2.6, label="Leaf echo")
    a.plot(d, u["soilR"], color=BLUE, lw=1.7, marker="o", ms=2.6, label="Soil echo")
    a.text(d[-1], .35, "the neighbors", ha="right", va="bottom", color=GREY, fontsize=fs * .8)
    a.set_title("1  What it sees")
    sub(a, f"One {u['acres']}-acre field vs nearby (dB)", fs)
    a.legend(loc="upper right", fontsize=fs * .8, handlelength=1.2, borderaxespad=.2)
    for ax in (a, b):
        ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[4, 6, 8, 10]))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
        ax.grid(axis="y", color=GRID, lw=.6)
        ax.set_axisbelow(True)
    lr, sr = np.array(M["grid"]["leafR"]) * 100, np.array(M["grid"]["soilR"]) * 100
    off = pd.Timedelta(days=2.6)
    b.bar(d - off, lr, 5, color=GREEN, label="Leaf echo vs neighbors")
    b.bar(d + off, sr, 5, color=BLUE, label="Soil echo vs neighbors")
    for j in (6, 11):
        b.text(d[j] - off, lr[j] + .5, f"{d[j]:%b} {d[j].day}", ha="center", va="bottom", fontsize=fs * .8, color=INK,
               weight="bold")
    b.set_ylim(0, 32)
    b.yaxis.set_major_formatter(PCT)
    b.set_title("2  What the trees use most")
    sub(b, "Share of what it learned, by pass", fs)
    b.legend(loc="upper left", fontsize=fs * .8, handlelength=1.0, borderaxespad=.2)
    for k, lab in (("unplanted", "never planted"), ("hard", "a hard one"), ("planted", "planted")):
        e = E[k]
        xs, ys = [0] + [q[0] for q in e["curve"]], [M["base"]] + [q[1] for q in e["curve"]]
        c.plot(xs, np.array(ys) * 100, color=BLUE, lw=1.6)
        val = "<1" if ys[-1] < .01 else str(round(ys[-1] * 100))
        c.text(412, ys[-1] * 100, f"{val}%\n{lab}", va="center", fontsize=fs * .8, color=INK, linespacing=1.0)
    c.axhline(50, color="#aeaeb2", lw=.9, ls=(0, (4, 3)))
    c.text(8, M["base"] * 100 + 4, f"start {M['base'] * 100:.0f}%", fontsize=fs * .8, color=GREY)
    c.set_xlim(0, 400)
    c.set_ylim(-2, 102)
    c.set_xticks([0, 200, 400])
    c.yaxis.set_major_formatter(PCT)
    c.set_xlabel("Trees added")
    c.set_title("3  The votes add up")
    sub(c, "Chance never planted, 3 fields", fs)
    c.grid(axis="y", color=GRID, lw=.6)
    c.set_axisbelow(True)
    fig.tight_layout(w_pad=1.2)
    save(fig, "paper_model.png")


# where each county's name sits, in points from its dot, at the paper's size (the website's spacing overlaps here)
LABEL_AT = {"Dickey": (0, 7, "center"), "Sargent": (-5, 0, "right"), "LaMoure": (5, -2, "left"),
            "Barnes": (0, 7, "center"), "Griggs": (0, 7, "center"), "Stutsman": (5, -2, "left"),
            "McPherson": (-5, 0, "right"), "McIntosh": (5, -3, "left"), "Kidder": (-2, 7, "right"),
            "Logan": (2, 7, "left"), "Campbell": (5, 3, "left"), "Emmons": (5, -5, "left")}


def county_check():
    cv = pd.read_csv(m.TAB / "county_validation_v3.csv")
    x, y = cv.fsa_share * 100, cv.pred_share_prob * 100
    r = np.corrcoef(x, y)[0, 1]
    fs = FS * .95
    m.style(fs)
    fig, ax = plt.subplots(figsize=(3.05, 3.0))
    lim = 14
    ax.plot([0, lim], [0, lim], color="#c7c7cc", lw=1, zorder=0)
    ax.text(lim * .84, lim * .84, "perfect estimate", rotation=45, rotation_mode="anchor", ha="center", va="top",
            color=GREY, fontsize=fs * .78, transform_rotates_text=True)
    ax.scatter(x, y, s=22, color=BLUE, edgecolor="white", lw=.8, zorder=3)
    for xi, yi, n in zip(x, y, cv.county):
        dx, dy, ha = LABEL_AT.get(n, (5, 0, "left"))
        ax.annotate(n, (xi, yi), xytext=(dx, dy), textcoords="offset points", ha=ha, va="center",
                    fontsize=fs * .74, color="#3a3a3c")
    ax.xaxis.set_major_formatter(PCT)
    ax.yaxis.set_major_formatter(PCT)
    ax.set_xlim(-.3, lim)
    ax.set_ylim(-.3, lim)
    ax.set_xticks(range(0, lim + 1, 4))
    ax.set_yticks(range(0, lim + 1, 4))
    ax.set_aspect("equal")
    ax.grid(color=GRID, lw=.6)
    ax.set_axisbelow(True)
    ax.set_xlabel("Share reported to FSA")
    ax.set_ylabel("Radar estimate")
    ax.set_title("12 counties, each never seen")
    sub(ax, f"Correlation {r:.2f} (likely range 0.69–0.98)", fs)
    fig.tight_layout()
    save(fig, "paper_county_check.png")


def timing():
    D = m.site_data()
    e12 = pd.DataFrame(D["early12"]).assign(date=lambda d: pd.to_datetime(d.cutoff))
    e12.loc[e12.cutoff == "2026-10-31", "date"] = pd.Timestamp("2026-10-14")   # "all passes": the last one was Oct 14
    mon = {"Jun": 6, "Jul": 7, "Oct": 10}
    e97 = pd.DataFrame(D["early97"]).assign(
        date=lambda d: [pd.Timestamp(2026, mon[c.split()[0]], int(c.split()[1])) for c in d.cutoff])
    fs = FS * .95
    m.style(fs)
    fig, ax = plt.subplots(figsize=(3.75, 3.0))
    ax.axvline(pd.Timestamp("2026-08-12"), color=INK, lw=.8, ls=(0, (3, 3)))
    ax.text(pd.Timestamp("2026-08-15"), .42, "FSA's first\nnumbers,\nAug 12", fontsize=fs * .8, color=INK, va="bottom")
    for d, c, lab in ((e12, BLUE, "12\ncounties"), (e97, PURPLE, "97\ncounties")):
        ax.plot(d.date, d.r, color=c, lw=1.8, marker="o", ms=3.6, mec="white", mew=.7)
        ax.text(d.date.iloc[-1] + pd.Timedelta(days=5), d.r.iloc[-1], lab, color=c, va="center", fontsize=fs * .8,
                weight="bold", linespacing=.95)
    j5 = e97[e97.cutoff == "Jul 5"].iloc[0]
    ax.annotate(f"Jul 5: {j5.r:.2f}", (j5.date, j5.r), xytext=(6, -22), textcoords="offset points", ha="left",
                fontsize=fs * .8, arrowprops=dict(arrowstyle="-", color="#8e8e93", lw=.7))
    ax.set_ylim(.4, 1)
    ax.set_xlim(pd.Timestamp("2026-05-20"), pd.Timestamp("2026-11-05"))
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[6, 7, 8, 9, 10, 11]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    ax.set_xlabel("Satellite data used up to this date")
    ax.set_ylabel("Correlation with FSA")
    ax.grid(axis="y", color=GRID, lw=.6)
    ax.set_axisbelow(True)
    ax.set_title("County match, by date")
    sub(ax, "Each county estimated by a model which never saw it", fs)
    fig.tight_layout()
    save(fig, "paper_timing.png")


def three_ways():
    d = pd.read_csv(m.TAB / "llp_county_predictions.csv")
    P3 = [("optical", "Taught by camera labels"), ("LLP", "Learning from county totals*"),
          ("spatial", "Neighbors' FSA numbers*")]
    lim = 19
    fs = FS * .95
    m.style(fs)
    fig, axes = plt.subplots(1, 3, figsize=(W, 2.6))
    for ax, (col, title) in zip(axes, P3):
        xs, ys = d.f * 100, d[col] * 100
        r = np.corrcoef(xs, ys)[0, 1]
        miss = (ys - xs).abs().mean()
        ax.plot([0, lim], [0, lim], color="#c7c7cc", lw=1, zorder=0)
        ax.scatter(xs, ys, s=13, color=BLUE, edgecolor="white", lw=.5, alpha=.85, zorder=3)
        ax.set_title(title)
        sub(ax, f"Correlation {r:.2f} · miss {miss:.1f} points", fs)
        ax.set_xlim(-.4, lim)
        ax.set_ylim(-.4, lim)
        ax.set_xticks([0, 5, 10, 15])
        ax.set_yticks([0, 5, 10, 15])
        ax.set_aspect("equal")
        ax.xaxis.set_major_formatter(PCT)
        ax.yaxis.set_major_formatter(PCT)
        ax.set_xlabel("Share reported to FSA")
        ax.grid(color=GRID, lw=.6)
        ax.set_axisbelow(True)
        if ax is axes[0]:
            ax.set_ylabel("Estimated share")
    fig.tight_layout(w_pad=1.5)
    fig.text(.01, -.03, "*Uses the same year's FSA report, so it is not available before that report comes out.", fontsize=fs * .8, color=GREY)
    save(fig, "paper_97_counties.png")


if __name__ == "__main__":
    signatures()
    model_figure()
    county_check()
    timing()
    three_ways()
