"""Step 38: Sentinel-1 C-band for a PAST year on a region's grid -> per-field stats only (images not kept).

Why: NISAR only exists for 2026. Sentinel-1 (OPERA RTC-S1, reprocessed back to 2017) lets us test the same
field-vs-neighbors radar method in a year with lots of prevented planting (2019), where USDA's Cropland Data
Layer gives an independent field-level answer (class 61 'fallow/idle' in 2019 on fields that grew corn/soy
in 2018) and FSA gives county totals.

usage: uv run python scripts/38_s1_past_year.py 171D066 --year 2019 [--tracks 034,136] [--threads 2]
Output: <region>/s1stats_<year>/<date>_T<track>.parquet (hh_* <- VV, hv_* <- VH, same columns as NISAR)
"""
import argparse
import pathlib
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np

from ppdetect.diskguard import require_free
from ppdetect.extract import fieldstats_from_arrays, load_image
from ppdetect.region import Region
from ppdetect.sentinel1 import date_image, search_rtc

ap = argparse.ArgumentParser()
ap.add_argument("tag")
ap.add_argument("--year", type=int, default=2019)
ap.add_argument("--tracks", default="034,136")
ap.add_argument("--threads", type=int, default=2)
a = ap.parse_args()
r = Region(a.tag)
sout = r.interim / f"s1stats_{a.year}"
sout.mkdir(parents=True, exist_ok=True)
hh, _, transform, epsg = load_image(r.images()[0])
shape = hh.shape
del hh
ids = np.load(r.ids_file)
bbox = tuple(r.counties().to_crs(4326).total_bounds)
df = search_rtc(bbox, f"{a.year}-04-01T00:00:00Z", f"{a.year}-10-15T23:59:59Z")
df = df[df.track.isin(a.tracks.split(","))]
jobs = [(d, t, g) for (d, t), g in df.groupby(["date", "track"])]
print(len(jobs), "date/track combos", flush=True)


def run(job):
    d, t, g = job
    q = sout / f"{d.replace('-', '')}_T{t}.parquet"
    if q.exists():
        return
    require_free()
    for attempt in range(3):
        try:
            vv, vh = date_image(g, shape, transform, epsg)
            fieldstats_from_arrays(vv, vh, ids).to_parquet(q, index=False)
            print(d, t, f"{len(g)} bursts, valid {np.isfinite(vh).mean():.0%}", flush=True)
            return
        except Exception as e:
            print(d, t, "retry", repr(e)[:150], flush=True)


with ThreadPoolExecutor(a.threads) as ex:
    list(ex.map(run, jobs))
print("S1 field stats:", len(list(sout.glob("*.parquet"))), flush=True)
