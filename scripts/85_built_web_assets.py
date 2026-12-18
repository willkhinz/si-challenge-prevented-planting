"""Step 85: the How it's built page's renders, made ready for the web (site_arbiter/assets/built/).

  data/interim/built/frames/f###.png + tags.json  (scripts/built_scene/stack.py)  ->  assets/built/stack/f###.webp + tags.json
  data/interim/built/ahead.png + ahead.json        (scripts/built_scene/ahead.py)  ->  assets/built/ahead.webp + ahead.json
Checks every frame is there and none is blank before writing.
"""
import json
import pathlib
import shutil

import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "data/interim/built"
DST = ROOT / "site_arbiter/assets/built"
(DST / "stack").mkdir(parents=True, exist_ok=True)

tags = json.loads((SRC / "frames/tags.json").read_text())
n = tags["n"]
total = 0
for k in range(n):
    src = SRC / f"frames/f{k:03d}.png"
    assert src.exists(), f"frame {k} missing: render scripts/built_scene/stack.py first"
    im = Image.open(src).convert("RGB")
    assert im.size == (tags["w"], tags["h"]), (k, im.size)
    a = np.asarray(im)
    assert a.max() > 40, f"frame {k} is blank"
    out = DST / f"stack/f{k:03d}.webp"
    im.save(out, "WEBP", quality=74, method=6)
    total += out.stat().st_size
assert len(tags["layers"]) == 5 and all(len(L["at"]) == n for L in tags["layers"])
(DST / "stack/tags.json").write_text(json.dumps(tags, separators=(",", ":")))
print(f"stack: {n} frames, {total / 1e6:.1f} MB")

im = Image.open(SRC / "ahead.png").convert("RGB")
im.save(DST / "ahead.webp", "WEBP", quality=84, method=6)
shutil.copyfile(SRC / "ahead.json", DST / "ahead.json")
print("ahead:", im.size, (DST / "ahead.webp").stat().st_size // 1024, "kB")
