"""Step 6: Sentinel-2 NDVI images on the NISAR 20 m grid, for clear-ish days May 15 - Sep 30 2026.

Output: data/interim/s2img/<date>.npz  (ndvi float16, NaN = cloud/shadow/missing)
Needs one NISAR image to exist (it defines the grid).
"""
import os
import pathlib
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd
import numpy as np

from ppdetect.extract import load_image
from ppdetect.sentinel2 import ndvi_image, search_items

PROC = ROOT / "data" / "processed"
OUT = ROOT / "data" / "interim" / "s2img"
OUT.mkdir(parents=True, exist_ok=True)

ref = sorted((ROOT / "data/interim/preview").glob("*_033A025.npz"))[0]
hh, _, transform, epsg = load_image(ref)
shape = hh.shape
print("grid", shape, transform, epsg, flush=True)

counties = gpd.read_file(PROC / "study_counties.gpkg")
bbox_ll = tuple(counties.to_crs(4326).total_bounds)
items = search_items(bbox_ll, "2026-05-15", "2026-09-30", max_cloud=60)
by_day = defaultdict(list)
for it in items:
    by_day[it.datetime.date()].append(it)
days = []
for d, its in sorted(by_day.items()):
    cc = sum(i.properties["eo:cloud_cover"] for i in its) / len(its)
    if cc < 35:
        days.append((d, its, cc))
if "--reverse" in sys.argv:
    days = days[::-1]
print(len(days), "candidate days", flush=True)


def run(day):
    d, its, cc = day
    p = OUT / f"{d:%Y%m%d}.npz"
    if p.exists():
        return d, "exists"
    t = time.time()
    err = ""
    for attempt in range(3):
        try:
            ndvi = ndvi_image(its, shape, transform, epsg)
            tmp = p.with_suffix(f".tmp{os.getpid()}.npz")
            np.savez_compressed(tmp, ndvi=ndvi.astype(np.float16), x0=transform.c, y0=transform.f, res=transform.a, epsg=epsg)
            os.replace(tmp, p)  # atomic, so two workers never leave a half-written file
            return d, f"{len(its)} tiles, scene cloud {cc:.0f}%, clear px {np.isfinite(ndvi).mean():.0%}, {time.time() - t:.0f}s"
        except Exception as e:
            err = repr(e)[:300]
            time.sleep(10)
    return d, "FAILED " + err


with ThreadPoolExecutor(3) as ex:
    for d, msg in ex.map(run, days):
        print(d, msg, flush=True)
