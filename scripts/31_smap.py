"""Step 31: NASA SMAP L4 soil moisture (9 km, model + satellite assimilation) at every field, Apr 1 - Jul 31 2026.

Why: 12 of 13 NISAR frames have no data before ~Jun 20, so most counties have no planting-window wetness
information. SMAP covers every day everywhere. Variables (one 3-hourly snapshot per sampled day, 16:30 UTC):
  sm_rootzone       root-zone (0-100 cm) volumetric soil moisture
  sm_rootzone_pctl  root-zone wetness as a percentile of that location's own climatology (wetter than normal?)
  sm_surface        top 5 cm
Output: data/processed/smap_fields.parquet (index '<region>_<field_id>', columns '<var>_<yyyymmdd>')
"""
import pathlib
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import pandas as pd
import requests

from ppdetect.region import Region

REGIONS = ["033A025", "105A025", "105A026", "171D066", "070D066", "105A024", "134A024", "171D064", "070D067",
           "099D064", "027D064", "134A025", "134A026"]
VARS = ["sm_rootzone", "sm_rootzone_pctl", "sm_surface"]
BOX = (-101.0, 42.5, -94.0, 49.5)  # lon0, lat0, lon1, lat1

# field centroids (lat/lon) for every corn/soy rotation field in every region
pts = []
for tag in REGIONS:
    r = Region(tag)
    f = r.fields(columns=["field_id", "crop2024", "crop2025"])
    f = f[f.crop2025.isin([1, 5]) & f.crop2024.isin([1, 5])]
    c = f.geometry.centroid.to_crs(4326)
    pts.append(pd.DataFrame({"key": tag + "_" + f.field_id.astype(str), "lat": c.y.values, "lon": c.x.values}))
P = pd.concat(pts).set_index("key")
print("fields:", len(P), flush=True)

e = []
for a, b in (("2026-04-01", "2026-05-31"), ("2026-06-01", "2026-07-31")):
    e += requests.get("https://cmr.earthdata.nasa.gov/search/granules.json",
                      params={"short_name": "SPL4SMGP", "temporal": f"{a}T00:00:00Z,{b}T23:59:59Z", "page_size": 2000,
                              "bounding_box": ",".join(map(str, BOX))}, timeout=120).json()["feed"]["entry"]
urls = {}
for x in e:
    if "T163000" in x["title"]:
        d = x["title"].split("_gph_")[1][:8]
        urls[d] = [l["href"] for l in x["links"] if l["href"].startswith("https") and l["href"].endswith(".h5")][0]
days = sorted(urls)[::2]
print(len(urls), "days available; sampling", len(days), flush=True)

from ppdetect.nisar_read import open_remote

h = open_remote(urls[days[0]])
lat = h["cell_lat"][:, 0]
lon = h["cell_lon"][0, :]
r0, r1 = np.searchsorted(-lat, [-BOX[3], -BOX[1]])
c0, c1 = np.searchsorted(lon, [BOX[0], BOX[2]])
# nearest 9 km cell for each field (EASE-2 rows/cols are 1-D in lat/lon)
ri = np.abs(lat[r0:r1][None, :] - P.lat.values[:, None]).argmin(1)
ci = np.abs(lon[c0:c1][None, :] - P.lon.values[:, None]).argmin(1)
print("distinct SMAP cells:", len(set(zip(ri, ci))), flush=True)


def one(d):
    for attempt in range(4):
        try:
            hh = open_remote(urls[d])
            out = {}
            for v in VARS:
                w = hh[f"Geophysical_Data/{v}"][r0:r1, c0:c1].astype(np.float32)
                w[w < 0] = np.nan
                out[f"{v}_{d}"] = w[ri, ci]
            return out
        except Exception as err:
            print(d, "retry", repr(err)[:120], flush=True)
            time.sleep(15 * (attempt + 1))
    return {}


cols = {}
with ThreadPoolExecutor(3) as ex:
    for i, res in enumerate(ex.map(one, days)):
        cols.update(res)
        if i % 10 == 0:
            print("done", i + 1, "/", len(days), flush=True)
S = pd.DataFrame(cols, index=P.index)
S.to_parquet(ROOT / "data/processed/smap_fields.parquet")
print("saved", S.shape, flush=True)
