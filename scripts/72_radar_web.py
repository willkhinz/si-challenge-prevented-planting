"""Step 72: the web frames of the "Why radar" scene, from models/radar/frames (step 71), into site_v2/assets/radar/:
d/f000.webp ... the whole frame for wide screens (1600 x 900); m/f000.webp ... its right 76% for phones (800 px wide; the
subject sits at 62% of the width, in the middle of that crop); frames.json: how many frames, their size, the phone crop
and every label's point on every frame (from step 71), for js/radar.js. Keeps the loops' entry step 74 adds.

    .venv/bin/python scripts/72_radar_web.py
"""
import json
import pathlib

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
FR = ROOT / "models/radar/frames"
OUT = ROOT / "site_v2/assets/radar"
C0, MW, QD, QM = .24, 800, 72, 70

meta = json.loads((FR / "anchors.json").read_text())
n, W, H = meta["n"], meta["w"], meta["h"]
for d in ("d", "m"):
    (OUT / d).mkdir(parents=True, exist_ok=True)
tot = {"d": 0, "m": 0}
for j in range(n):
    im = Image.open(FR / f"f{j:03d}.png").convert("RGB")
    assert im.size == (W, H), (j, im.size)
    fd, fm = OUT / "d" / f"f{j:03d}.webp", OUT / "m" / f"f{j:03d}.webp"
    im.save(fd, "WEBP", quality=QD, method=6)
    x0 = round(C0 * W)
    im.crop((x0, 0, W, H)).resize((MW, round(MW * H / (W - x0))), Image.LANCZOS).save(fm, "WEBP", quality=QM, method=6)
    tot["d"] += fd.stat().st_size
    tot["m"] += fm.stat().st_size
meta["crop"] = [C0, 1.0]
old = OUT / "frames.json"
if old.exists() and "loops" in json.loads(old.read_text()):   # step 74 adds the loops; keep them
    meta["loops"] = json.loads(old.read_text())["loops"]
(OUT / "frames.json").write_text(json.dumps(meta, separators=(",", ":")))
print(f"{n} frames; wide {tot['d'] / 1e6:.1f} MB ({tot['d'] / n / 1e3:.0f} KB each), phone {tot['m'] / 1e6:.1f} MB "
      f"({tot['m'] / n / 1e3:.0f} KB each)")
