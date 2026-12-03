"""Step 21: Sentinel-1 C-band images for a region, on the region's 20 m NISAR grid, then per-field stats.

usage: uv run python scripts/21_sentinel1.py 033A025 --tracks 136,034 [--threads 3]
Output: <region>/s1/<date>_T<track>.npz (vv, vh linear float16) and <region>/s1stats/<date>_T<track>.parquet
Field stats use the same columns as NISAR (hh_* <- VV, hv_* <- VH) so the feature code can be reused.
"""
import argparse
import os
import pathlib
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np

from ppdetect.extract import load_image
from ppdetect.region import Region
from ppdetect.sentinel1 import date_image, search_rtc

ap = argparse.ArgumentParser()
ap.add_argument("tag")
ap.add_argument("--tracks", default="136,034")
ap.add_argument("--threads", type=int, default=3)
a = ap.parse_args()
r = Region(a.tag)
out = r.interim / "s1"
out.mkdir(parents=True, exist_ok=True)
sout = r.interim / "s1stats"
sout.mkdir(parents=True, exist_ok=True)

hh, _, transform, epsg = load_image(r.images()[0])
shape = hh.shape
bbox = tuple(r.counties().to_crs(4326).total_bounds)
df = search_rtc(bbox, "2026-04-01T00:00:00Z", "2026-10-15T23:59:59Z")
df = df[df.track.isin(a.tracks.split(","))]
jobs = [(d, t, g) for (d, t), g in df.groupby(["date", "track"])]
print(len(jobs), "date/track combos", flush=True)


def run(job):
    d, t, g = job
    p = out / f"{d.replace('-', '')}_T{t}.npz"
    if p.exists():
        return
    try:
        vv, vh = date_image(g, shape, transform, epsg)
        tmp = p.with_suffix(f".tmp{os.getpid()}.npz")
        np.savez_compressed(tmp, hh=vv.astype(np.float16), hv=vh.astype(np.float16), x0=transform.c, y0=transform.f,
                            res=transform.a, epsg=epsg)
        os.replace(tmp, p)
        print(d, t, f"{len(g)} bursts, valid {np.isfinite(vh).mean():.0%}", flush=True)
    except Exception as e:
        print(d, t, "FAILED", repr(e)[:200], flush=True)


with ThreadPoolExecutor(a.threads) as ex:
    list(ex.map(run, jobs))

from ppdetect.extract import fieldstats_from_image

ids = np.load(r.ids_file)
for p in sorted(out.glob("*.npz")):
    if ".tmp" in p.name:
        continue
    q = sout / (p.stem + ".parquet")
    if not q.exists():
        fieldstats_from_image(p, ids).to_parquet(q, index=False)
print("S1 field stats:", len(list(sout.glob("*.parquet"))), flush=True)
