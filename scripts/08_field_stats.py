"""Step 8: per-field statistics from the saved 20 m images (radar every date, NDVI every S2 day).

Outputs
  data/interim/fieldstats/<date>_033A025.parquet   radar: n, hh/hv linear + dB means, hv speckle sd
  data/interim/s2/<date>.parquet                   optical: n_total, n_clear, ndvi
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd
import numpy as np
import pandas as pd

from ppdetect.extract import fieldstats_from_image, load_image, rasterize_fields

PROC = ROOT / "data" / "processed"
INT = ROOT / "data" / "interim"
(INT / "fieldstats").mkdir(parents=True, exist_ok=True)
(INT / "s2").mkdir(parents=True, exist_ok=True)

imgs = sorted((INT / "preview").glob("*_033A025.npz"))
hh, _, transform, epsg = load_image(imgs[0])
fields = gpd.read_file(PROC / "fields.gpkg", columns=["field_id"]).to_crs(epsg)
ids_path = INT / "field_ids_20m.npy"
if ids_path.exists():
    ids = np.load(ids_path)
else:
    ids = rasterize_fields(fields, hh.shape, transform)
    np.save(ids_path, ids)
print("field raster", ids.shape, "fields present:", len(np.unique(ids)) - 1, flush=True)

for p in imgs:
    out = INT / "fieldstats" / (p.stem + ".parquet")
    if out.exists():
        continue
    _, _, tr, _ = load_image(p)
    assert np.allclose(tuple(tr), tuple(transform)), f"grid mismatch in {p.name}"
    df = fieldstats_from_image(p, ids)
    df.to_parquet(out, index=False)
    print(p.stem, len(df), "fields; median HV dB", round(df.hv_db.median(), 1), flush=True)

nf = int(ids.max()) + 1
inside = ids > 0
n_total = np.bincount(ids[inside], minlength=nf)
for p in sorted((INT / "s2img").glob("*.npz")):
    out = INT / "s2" / (p.stem + ".parquet")
    if out.exists():
        continue
    z = np.load(p)
    ndvi = z["ndvi"].astype(np.float32)
    ok = inside & np.isfinite(ndvi)
    n_clear = np.bincount(ids[ok], minlength=nf)
    s = np.bincount(ids[ok], ndvi[ok].astype(np.float64), minlength=nf)
    keep = n_total > 0
    with np.errstate(all="ignore"):
        df = pd.DataFrame({"field_id": np.arange(nf)[keep], "n_total": n_total[keep], "n_clear": n_clear[keep],
                           "ndvi": (s / n_clear)[keep]})
    df.to_parquet(out, index=False)
    print("S2", p.stem, f"clear fields {(df.n_clear >= 0.8 * df.n_total).mean():.0%}", flush=True)
