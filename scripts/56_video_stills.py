"""Step 56: 1920x1080 stills for the 4-minute video (docs/VIDEO_PLAN.md), one per scene, in the website's colours
(Apple greys, blue and purple; no red). Every number on a card is one the project PDF states (paper/main.tex), checked
against outputs/tables/. The figures are the paper's own (paper/figs/, site/assets/). Writes docs/video/stills/*.png.

    .venv/bin/python scripts/56_video_stills.py
"""
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/video/stills"
OUT.mkdir(parents=True, exist_ok=True)
FIG, SITE = ROOT / "paper/figs", ROOT / "site/assets"

INK, GREY, OFF, BLUE, PURPLE, LIGHT = "#1d1d1f", "#6e6e73", "#f5f5f7", "#0071e3", "#bf5af2", "#64d2ff"
plt.rcParams.update({"font.family": ["Helvetica Neue", "Helvetica", "Arial"], "text.color": INK})
W, H, DPI = 19.2, 10.8, 100


def canvas(dark=False):
    fig = plt.figure(figsize=(W, H), dpi=DPI)
    fig.patch.set_facecolor("#000000" if dark else "#ffffff")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1920); ax.set_ylim(1080, 0); ax.axis("off")
    return fig, ax


def eyebrow(ax, text, y=150, color=BLUE):
    ax.text(140, y, text.upper(), fontsize=22, color=color, weight="bold")


def title(ax, text, y=235, size=52, color=INK):
    ax.text(140, y, text, fontsize=size, weight="bold", color=color, va="top", linespacing=1.1)


def body(ax, text, x=140, y=420, size=30, color=GREY, **kw):
    ax.text(x, y, text, fontsize=size, color=color, va="top", linespacing=1.45, **kw)


def picture(fig, path, box, crop=None):
    """box = (left, bottom, width, height) in figure fractions; keeps the picture's aspect ratio."""
    im = Image.open(path).convert("RGB")
    if crop:
        im = im.crop(crop)
    a = fig.add_axes(box); a.imshow(im); a.axis("off"); a.set_anchor("C")


def source(ax, text, dark=False):
    ax.text(140, 1030, text, fontsize=16, color="#86868b" if dark else GREY)


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", dpi=DPI)
    plt.close(fig)
    print("wrote", name)


# 00 title
fig, ax = canvas(dark=True)
ax.text(960, 420, "Seeing the fields that never got planted", fontsize=64, weight="bold", color="white", ha="center")
ax.text(960, 510, "Detecting prevented planting with NISAR L-band radar", fontsize=34, color="#86868b", ha="center")
ax.text(960, 640, "[Your name]  ·  Presidential SI Challenge 2027  ·  Trailblazer Track", fontsize=26, color=LIGHT, ha="center")
save(fig, "00_title")

# 01 the problem
fig, ax = canvas()
eyebrow(ax, "The problem")
title(ax, "Some springs are too wet to plant.")
ax.text(140, 440, "19.6 million", fontsize=96, weight="bold", color=BLUE, va="top")
body(ax, "acres reported prevented\nfrom planting in 2019, a record", y=590, size=32)
ax.text(1040, 440, "$4.2 billion", fontsize=96, weight="bold", color=PURPLE, va="top")
body(ax, "in prevented-planting\ninsurance claims", x=1040, y=590, size=32)
body(ax, "In 2026: 3.48 million acres nationwide; North Dakota hit hardest (618,767 acres).", y=800, size=30, color=INK)
source(ax, "Sources: Congressional Research Service R46180 (2020); USDA FSA crop acreage data, 2026.")
save(fig, "01_problem")

# 02 how it is counted today: a timeline
fig, ax = canvas()
eyebrow(ax, "How it is counted today")
title(ax, "Counted from farmers' reports, months later.")
y = 640
ax.plot([200, 1720], [y, y], color="#d2d2d7", lw=6, solid_capstyle="round")
for x, top, bot, c in [(260, "May–June", "Final planting dates", BLUE),
                       (900, "August 12, 2026", "FSA's first county numbers\n(from farmer reports)", PURPLE),
                       (1600, "Early next year", "USDA's crop map\n(fallow and idle fields)", GREY)]:
    ax.plot([x], [y], "o", ms=26, color=c)
    ax.text(x, y - 60, top, fontsize=32, weight="bold", ha="center", color=c)
    ax.text(x, y + 60, bot, fontsize=26, ha="center", va="top", color=INK, linespacing=1.3)
body(ax, "Until then, no public count from physical measurements shows how big a bad year is, or where.", y=880, size=28)
save(fig, "02_counted_today")

# 03 NISAR
fig, ax = canvas(dark=True)
eyebrow(ax, "The satellite", color="#2997ff")
title(ax, "NISAR: NASA and ISRO's\nnew radar satellite", color="white")
body(ax, "Launched July 30, 2025\n\nL-band radar: 24 cm waves reach\nstems and soil\n\nSees through clouds, day and night\n\nSame fields about every 12 days,\nfree data",
     y=450, size=25, color="#d2d2d7")
picture(fig, SITE / "nisar_studio.webp", (0.55, 0.05, 0.4, 0.9))
source(ax, "Picture: the project website's 3D NISAR model. Facts: NASA NISAR mission pages.", dark=True)
save(fig, "03_nisar")

# 04 first try failed
fig, ax = canvas()
eyebrow(ax, "First try: it failed")
title(ax, "\"Never turned green\" found almost nothing.")
ax.add_patch(FancyBboxPatch((140, 520), 1640, 90, boxstyle="round,pad=0,rounding_size=20", color=OFF))
ax.add_patch(FancyBboxPatch((140, 520), 1640 * 7744 / 271851, 90, boxstyle="round,pad=0,rounding_size=8", color=BLUE))
ax.text(140, 500, "Fields that stayed bare all summer: 223 fields, 7,744 acres (about 3%)", fontsize=28, color=BLUE, weight="bold")
ax.text(140, 650, "Acres reported prevented in the 12 counties: 271,851", fontsize=28, color=GREY)
body(ax, "Unplanted fields turn green later, from weeds and cover crops.\nAnd low greenness pointed the wrong way: it was lowest in the drier counties.",
     y=780, size=30, color=INK)
save(fig, "04_first_try")

# 05 the fix: compare with the neighbors
fig, ax = canvas()
eyebrow(ax, "The fix")
title(ax, "Compare every field with its neighbors.")
picture(fig, FIG / "paper_signatures.png", (0.07, 0.08, 0.86, 0.62))
save(fig, "05_neighbors")

# 06 what the radar sees in Dickey County
fig, ax = canvas(dark=True)
eyebrow(ax, "Dickey County, North Dakota", color="#2997ff")
title(ax, "What the radar sees", color="white")
picture(fig, SITE / "radar_dickey.jpg", (0.07, 0.15, 0.4, 0.53))
picture(fig, SITE / "prob_dickey.png", (0.53, 0.15, 0.4, 0.53))
ax.text(520, 960, "Radar: green = leafy crop on July 22,\nblue = wet ground on May 23", fontsize=24, color="#d2d2d7", ha="center", va="top")
ax.text(1400, 960, "Model: chance each field was never planted\n(darker = higher)", fontsize=24, color="#d2d2d7", ha="center", va="top")
save(fig, "06_dickey")

# 07 inside the model
fig, ax = canvas()
eyebrow(ax, "The model")
title(ax, "400 small decision trees, radar only.")
picture(fig, FIG / "paper_model.png", (0.06, 0.08, 0.88, 0.62))
save(fig, "07_model")

# 08 the check
fig, ax = canvas()
eyebrow(ax, "The check")
title(ax, "Each county checked by a model that never saw it.", size=46)
picture(fig, FIG / "paper_county_check.png", (0.06, 0.05, 0.42, 0.62))
picture(fig, FIG / "paper_timing.png", (0.52, 0.05, 0.42, 0.62))
save(fig, "08_county_check")

# 09 the big number, and its timing caveat
fig, ax = canvas()
eyebrow(ax, "Result, 12 counties")
ax.text(140, 260, "0.90", fontsize=170, weight="bold", color=BLUE, va="top")
body(ax, "correlation with FSA's county shares\n(1 = perfect, 0 = no relation; 95% range 0.69–0.98)", y=520, size=30)
ax.text(1000, 260, "0.86", fontsize=170, weight="bold", color=PURPLE, va="top")
body(ax, "using radar only up to June 29", x=1000, y=520, size=30)
body(ax, "The signal is there by late June. But in 2026 the spring radar files were only produced on August 10,\n"
         "so an early estimate needs NISAR data delivered within days, as it was from late June on.", y=760, size=27, color=INK)
save(fig, "09_result")

# 10 scaling to 97 counties
fig, ax = canvas()
eyebrow(ax, "Scaling up: 97 counties, 13 NISAR areas")
title(ax, "The labels failed; learning from county totals worked.", size=46)
picture(fig, FIG / "paper_97_counties.png", (0.06, 0.1, 0.88, 0.6))
body(ax, "0.21 with the photo labels  ·  0.77 learning from other counties' totals (same as last year's numbers; 0.82 combined)",
     y=1000, size=24, color=INK)
save(fig, "10_scale_97")

# 11 other years: the 2019 flood with Sentinel-1
fig, ax = canvas()
eyebrow(ax, "Beyond one season")
title(ax, "The 2019 flood year, with Sentinel-1 radar")
picture(fig, SITE / "site_flood_171D066.png", (0.08, 0.1, 0.84, 0.6))
body(ax, "10 South Dakota counties: field ranking 0.95, county correlation 0.88.", y=1000, size=26, color=INK)
save(fig, "11_flood_2019")

# 12 safety
fig, ax = canvas(dark=True)
eyebrow(ax, "Using it responsibly", color="#2997ff")
title(ax, "A flag means \"look again\", never \"guilty\".", color="white")
body(ax, "One in three flagged fields did not carry the label (precision 0.67).\n\n"
         "It can miss: Marshall County, SD reported 16% but the county model estimated 2.8%.\n\n"
         "Only county-level maps should be public; field lists stay with people who handle claims.",
     y=450, size=32, color="#d2d2d7")
save(fig, "12_safety")

# 13 next steps
fig, ax = canvas()
eyebrow(ax, "Next")
title(ax, "What comes next")
body(ax, "Check every field against USDA's 2026 crop map when it comes out in early 2027\n\n"
         "Train on 2026, test on NISAR's second season (2027) with no new labels\n\n"
         "Ask crop-insurance agents and FSA county offices what they would need to trust it",
     y=450, size=34, color=INK)
save(fig, "13_next")
