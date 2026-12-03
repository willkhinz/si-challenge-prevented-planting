"""Step 22: OPERA DSWx surface water (HLS optical + S1 radar) per field, for a region.

usage: uv run python scripts/22_surface_water.py 033A025
Windows: spring (Apr 15 - May 20), planting (May 21 - Jun 25), summer (Jun 26 - Aug 15).
Output: <region>/water_fields.parquet and <region>/water_<kind>_<window>.npz (pixel counts, for maps)
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import pandas as pd

from ppdetect.extract import load_image
from ppdetect.region import Region
from ppdetect.sentinel1 import _session
from ppdetect.water import accumulate, field_water, search_dswx

r = Region(sys.argv[1])
hh, _, transform, epsg = load_image(r.images()[0])
ids = np.load(r.ids_file)
bbox = tuple(r.counties().to_crs(4326).total_bounds)
W = {"spring": ("2026-04-15", "2026-05-20"), "planting": ("2026-05-21", "2026-06-25"), "summer": ("2026-06-26", "2026-08-15")}
s = _session()
parts = []
for kind in ("s1", "hls"):
    df = search_dswx(kind, bbox, "2026-04-15T00:00:00Z", "2026-08-15T23:59:59Z")
    print(kind, len(df), "tiles x dates", flush=True)
    acc = accumulate(df, hh.shape, transform, epsg, W, s)
    for name, (nv, nw) in acc.items():
        np.savez_compressed(r.interim / f"water_{kind}_{name}.npz", n_valid=nv, n_water=nw)
    fw = field_water(acc, ids)
    fw.columns = [f"{kind}_{c}" for c in fw.columns]
    parts.append(fw)
    print(kind, fw.describe().T[["mean", "50%", "max"]].round(3).to_string(), flush=True)
out = pd.concat(parts, axis=1)
out.to_parquet(r.interim / "water_fields.parquet")
print("saved", len(out), "fields")
