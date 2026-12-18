"""Step 84: the How it's built card's picture on the Dive deeper page (site_arbiter/deeper.html), assets/hub/built.webp.

Drawn the way step 69 draws the other six chapter pictures (same size, card colour, type and palette), and shown nowhere
else (Will, Dec 17: no picture in two places). It is the build itself: every numbered script of the pipeline (scripts/NN_*.py),
in the order they run, one bar each, as tall as its code (lines which aren't blank), coloured by the part of the project it
belongs to: getting the data (01-08), the model and its checks (09-19), the tests beyond 2026 (20-45), and this site (46 on).
"""
import pathlib
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "site_arbiter/assets/hub"
W, H = 1120, 1000
INK, GREY, DIM = "#f5f5f7", "#a1a1a6", "#636366"
plt.rcParams.update({"font.family": ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"], "font.size": 25})
PARTS = [(1, 8, "Getting the data", "#64d2ff"), (9, 19, "The model and its checks", "#2997ff"),
         (20, 45, "Tests beyond 2026", "#bf5af2"), (46, 99, "This site", "#a1a1a6")]

scripts = sorted((p for p in (ROOT / "scripts").glob("[0-9][0-9]*_*.py")), key=lambda p: (int(p.name[:2]), p.name))
rows = []
for p in scripts:
    n = int(p.name[:2])
    loc = sum(1 for ln in p.read_text().splitlines() if ln.strip())
    part = next(k for k, (a, b, _, _) in enumerate(PARTS) if a <= n <= b)
    rows.append((p.name, n, loc, part))
print(len(rows), "scripts")

fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
fig.patch.set_alpha(0)
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, W)
ax.set_ylim(H, 0)
ax.axis("off")
ax.patch.set_alpha(0)

x0, x1, base, top = 56, W - 56, 760, 150
gap_part = 22                                            # a little space between the four parts
n = len(rows)
slot = (x1 - x0 - gap_part * (len(PARTS) - 1)) / n
bw = slot * 0.62
mx = max(r[2] for r in rows)
starts = {}
x = x0
for i, (name, num, loc, part) in enumerate(rows):
    if i and part != rows[i - 1][3]:
        x += gap_part
    h = (base - top) * (loc / mx) ** 0.75                # a gentle curve, so the short scripts still show
    col = PARTS[part][3]
    ax.add_patch(plt.Rectangle((x + (slot - bw) / 2, base - h), bw, h, color=col, lw=0))
    starts.setdefault(part, [x, x])[1] = x + slot
    x += slot
# the baseline and each part's name under its bars
ax.plot([x0, x1], [base + 10, base + 10], color=DIM, lw=1.5)
for k, (a, b) in starts.items():
    ax.plot([a + 2, b - 2], [base + 26, base + 26], color=PARTS[k][3], lw=3, solid_capstyle="round")
lab_y = [base + 64, base + 104]
for k, (a, b) in starts.items():
    ha = "left" if k < 3 else "right"
    xx = a + 2 if k < 3 else b - 2
    ax.text(xx, lab_y[k % 2], PARTS[k][2], color=PARTS[k][3] if k < 3 else INK, ha=ha, va="center", fontsize=24)
ax.text(x0, 70, "Every script, in the order it runs", color=INK, fontsize=29, va="center", fontweight="bold")
ax.text(x0, 112, "each bar as tall as its code", color=GREY, fontsize=24, va="center")

png = OUT / "built.png"
fig.savefig(png, dpi=100, transparent=True)
plt.close(fig)
im = Image.open(png)
im.load()
png.unlink()
im.save(OUT / "built.webp", quality=88, method=6)
print("built", im.size, (OUT / "built.webp").stat().st_size // 1024, "kB")
