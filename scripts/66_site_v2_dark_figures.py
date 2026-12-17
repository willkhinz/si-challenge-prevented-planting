"""Step 66: dark versions of step 53's website charts, for site_v2 only (Will, Dec 16 night: the whole site dark, "like the
opening"). Runs step 53's own code with site_v2/assets as the output and its colours swapped for Apple's dark palette, so the
numbers and layouts are exactly step 53's. site/assets keeps the light originals; step 53's sync_sizes (which edits
site/src/index.html) is skipped (colours don't change the picture sizes).

    .venv/bin/python scripts/66_site_v2_dark_figures.py
"""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
src = (ROOT / "scripts/53_site_figures.py").read_text()

SWAP = [
    # where the pictures go
    ('ROOT / "site/assets"\n', 'ROOT / "site_v2/assets"\n'),
    # ink, grey, grid; then the chart colours: blue, green, purple (the brighter dark-mode versions)
    ('INK, GREY, GRID = "#1d1d1f", "#6e6e73", "#e3e3e8"', 'INK, GREY, GRID = "#f5f5f7", "#a1a1a6", "#2c2c2e"'),
    ('BLUE, GREEN, PURPLE = "#0071e3", "#248a3d", "#8944ab"', 'BLUE, GREEN, PURPLE = "#2997ff", "#30d158", "#bf5af2"'),
    ('"#c7c7cc"', '"#48484a"'),          # axes and the 1:1 lines
    ('"#aeaeb2"', '"#636366"'),          # zero and 50% lines, "average of past years"
    ('"#3a3a3c"', '"#d1d1d6"'),          # county names beside the dots
    ('"#0e3d7e"', '"#64d2ff"'),          # the highlighted bar (all four measurements)
    ('color="#000", alpha=.045', 'color="#fff", alpha=.06'),   # shaded spans
    ('mec="white"', 'mec="#1d1d1f"'),     # dot edges: the card colour, so dots stay apart
    ('edgecolor="white"', 'edgecolor="#1d1d1f"'),
    ('    sync_sizes()\n', '    pass\n'),
    # the highlighted bar is light blue now, so its number is dark (white on #64d2ff was 1.9:1)
    ('ha="right", color="white", fontsize=fs * .82',
     'ha="right", color="#1d1d1f" if list(sc.features)[i] == "L+SM+W+COH" else "white", fontsize=fs * .82'),
]
for a, b in SWAP:
    n = src.count(a)
    assert n >= 1, f"step 53 changed: {a!r} not found"
    src = src.replace(a, b)
assert 'OUT = ROOT / "data/processed", ROOT / "outputs/tables", ROOT / "site_v2/assets"' in src   # writes go to site_v2 only (reads of
# site/assets/data.js and model.js are the same numbers)

g = {"__name__": "__main__", "__file__": str(ROOT / "scripts/53_site_figures.py")}
exec(compile(src, "53_site_figures.py (dark, site_v2)", "exec"), g)
