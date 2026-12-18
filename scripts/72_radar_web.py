"""Step 72: the web frames of the "Why radar" scene, from models/radar/frames (step 71), into site_v2/assets/radar/ (or --out DIR):
d/f000.webp ... the frames for wide screens (the 4 resting key views at 1600 x 900, transition frames at 1280 x 720);
m/f000.webp ... their right 76% for phones (800 / 640 px wide; the subject sits at 62% of the width, in the middle of that
crop); frames.json: how many frames, their size, the phone crop and every label's point on every frame (from step 71), for
js/radar.js. Keeps the loops' entry step 74 adds.

    .venv/bin/python scripts/72_radar_web.py [--out DIR]
"""
import argparse
import json
import pathlib

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
FR = ROOT / "models/radar/frames"
ap = argparse.ArgumentParser()
ap.add_argument("--out", type=pathlib.Path, default=ROOT / "site_v2/assets/radar")
OUT = ap.parse_args().out
C0, QD_KEY, QD_MID, MW_KEY, MW_MID, QM_KEY, QM_MID = .24, 74, 62, 800, 640, 72, 62

meta = json.loads((FR / "anchors.json").read_text())
n, per, W, H = meta["n"], meta["per"], meta["w"], meta["h"]
for d in ("d", "m"):
    (OUT / d).mkdir(parents=True, exist_ok=True)
tot = {"d": 0, "m": 0}
for j in range(n):
    im = Image.open(FR / f"f{j:03d}.png").convert("RGB")
    assert im.size == (W, H), (j, im.size)
    fd, fm = OUT / "d" / f"f{j:03d}.webp", OUT / "m" / f"f{j:03d}.webp"
    key = (j % per == 0)
    (im if key else im.resize((1280, 720), Image.LANCZOS)).save(fd, "WEBP", quality=QD_KEY if key else QD_MID, method=6)
    x0 = round(C0 * W)
    mw = MW_KEY if key else MW_MID
    im.crop((x0, 0, W, H)).resize((mw, round(mw * H / (W - x0))), Image.LANCZOS).save(
        fm, "WEBP", quality=QM_KEY if key else QM_MID, method=6)
    tot["d"] += fd.stat().st_size
    tot["m"] += fm.stat().st_size
meta["crop"] = [C0, 1.0]
old = OUT / "frames.json"
if old.exists() and "loops" in json.loads(old.read_text()):   # step 74 adds the loops; keep them
    meta["loops"] = json.loads(old.read_text())["loops"]
(OUT / "frames.json").write_text(json.dumps(meta, separators=(",", ":")))
print(f"{n} frames -> {OUT}; wide {tot['d'] / 1e6:.2f} MB ({tot['d'] / n / 1e3:.0f} KB avg), "
      f"phone {tot['m'] / 1e6:.2f} MB ({tot['m'] / n / 1e3:.0f} KB avg)")
