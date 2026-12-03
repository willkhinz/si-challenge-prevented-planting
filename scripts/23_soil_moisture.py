"""Step 23: NISAR L3 SME2 soil moisture (200 m, EASE-Grid 2.0) per field, for a region.

For every SME2 granule of the region's NISAR track/frame (Apr - Oct 2026): read soilMoisture
(m3/m3) remotely, warp (nearest) onto the region's 20 m grid, average per field.
Output: <region>/sm_fields.parquet (field_id x date), plus neighbor-relative versions are made later.
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import pandas as pd
import requests
from affine import Affine
from rasterio.enums import Resampling
from rasterio.warp import reproject

from ppdetect.extract import load_image
from ppdetect.nisar_read import open_remote
from ppdetect.region import Region

CMR = "https://cmr.earthdata.nasa.gov/search"
r = Region(sys.argv[1])
hh, _, transform, epsg = load_image(r.images()[0])
ids = np.load(r.ids_file)
nf = int(ids.max()) + 1
inside = ids > 0
bbox = ",".join(map(str, r.counties().to_crs(4326).total_bounds))
e = requests.get(f"{CMR}/granules.json", params={"collection_concept_id": "C2854344945-ASF", "bounding_box": bbox,
                 "temporal": "2026-04-01T00:00:00Z,2026-10-31T23:59:59Z", "page_size": 500}, timeout=60).json()["feed"]["entry"]
e = [x for x in e if f"_{r.track}_{r.dir}_{r.frame}_" in x["title"]]
print(len(e), "SME2 granules for", r.tag, flush=True)
cols = {}
for x in sorted(e, key=lambda x: x["time_start"]):
    d = x["time_start"][:10]
    url = [l["href"] for l in x["links"] if l["href"].startswith("https") and l["href"].endswith(".h5") and "QA" not in l["href"]][0]
    h = open_remote(url)
    g = h["science/LSAR/SME2/grids"]
    xs, ys = g["xCoordinates"][:], g["yCoordinates"][:]
    sm = g["soilMoisture"][:].astype(np.float32)
    sm[(sm < 0) | (sm > 0.7)] = np.nan
    src_tr = Affine(xs[1] - xs[0], 0, xs[0] - (xs[1] - xs[0]) / 2, 0, ys[1] - ys[0], ys[0] - (ys[1] - ys[0]) / 2)
    dst = np.full(hh.shape, np.nan, np.float32)
    reproject(sm, dst, src_transform=src_tr, src_crs="EPSG:6933", dst_transform=transform, dst_crs=f"EPSG:{epsg}",
              resampling=Resampling.nearest, src_nodata=np.nan, dst_nodata=np.nan)
    ok = inside & np.isfinite(dst)
    n = np.bincount(ids[ok], minlength=nf)
    s = np.bincount(ids[ok], dst[ok].astype(np.float64), minlength=nf)
    with np.errstate(all="ignore"):
        cols[d] = s / n
    print(d, f"valid fields {np.mean(n[1:] > 0):.0%}, median SM {np.nanmedian(cols[d][1:]):.3f}", flush=True)
out = pd.DataFrame(cols).iloc[1:]
out.index.name = "field_id"
out.to_parquet(r.interim / "sm_fields.parquet")
