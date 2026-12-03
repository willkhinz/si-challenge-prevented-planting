"""Step 33: SMAP L4 soil moisture per county, every year 2015-2026 (Apr 1 - Jul 31, every 4th day), for all
counties in ND, SD and MN. Feeds a county model that is trained on PAST years' FSA data and tested on a held-out
year, which is how a real early-warning system would have to work.
County value = mean over the 9 km SMAP cells whose centers fall inside the county.
Output: data/processed/smap_county/<year>.parquet (index fips, columns '<var>_<yyyymmdd>'); resumable.
"""
import pathlib
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd
import numpy as np
import pandas as pd
import requests

from ppdetect.nisar_read import open_remote

VARS = ["sm_rootzone", "sm_rootzone_pctl", "sm_surface"]
BOX = (-104.5, 42.3, -89.4, 49.5)
OUT = ROOT / "data/processed/smap_county"
OUT.mkdir(parents=True, exist_ok=True)

cty = gpd.read_file(f"zip://{ROOT}/data/raw/census/cb_2024_us_county_500k.zip")
cty = cty[cty.STATEFP.isin(["38", "46", "27"])]
cty["fips"] = cty.STATEFP + cty.COUNTYFP


def granules(year):
    e = []
    for a, b in ((f"{year}-04-01", f"{year}-05-31"), (f"{year}-06-01", f"{year}-07-31")):
        e += requests.get("https://cmr.earthdata.nasa.gov/search/granules.json",
                          params={"short_name": "SPL4SMGP", "temporal": f"{a}T00:00:00Z,{b}T23:59:59Z", "page_size": 2000,
                                  "bounding_box": ",".join(map(str, BOX))}, timeout=120).json()["feed"]["entry"]
    u = {}
    for x in e:
        if "T163000" in x["title"]:
            d = x["title"].split("_gph_")[1][:8]
            u[d] = [l["href"] for l in x["links"] if l["href"].startswith("https") and l["href"].endswith(".h5")][0]
    return u


grid = None
for year in range(2015, 2027):
    out = OUT / f"{year}.parquet"
    if out.exists():
        continue
    urls = granules(year)
    days = sorted(urls)[::4]
    print(year, len(urls), "days available; sampling", len(days), flush=True)
    if not days:
        continue
    if grid is None:
        h = open_remote(urls[days[0]])
        lat, lon = h["cell_lat"][:, 0], h["cell_lon"][0, :]
        r0, r1 = np.searchsorted(-lat, [-BOX[3], -BOX[1]])
        c0, c1 = np.searchsorted(lon, [BOX[0], BOX[2]])
        LA, LO = np.meshgrid(lat[r0:r1], lon[c0:c1], indexing="ij")
        pts = gpd.GeoDataFrame({"i": np.arange(LA.size)}, geometry=gpd.points_from_xy(LO.ravel(), LA.ravel()), crs=4326)
        j = gpd.sjoin(pts, cty[["fips", "geometry"]].to_crs(4326), predicate="within")
        cell_idx, cell_fips = j.i.to_numpy(), j.fips.to_numpy()
        codes, uniq = pd.factorize(cell_fips)
        grid = (r0, r1, c0, c1)
        print("cells in counties:", len(cell_idx), "counties:", len(uniq), flush=True)

    def one(d):
        for attempt in range(4):
            try:
                hh = open_remote(urls[d])
                res = {}
                for v in VARS:
                    w = hh[f"Geophysical_Data/{v}"][grid[0]:grid[1], grid[2]:grid[3]].astype(np.float32).ravel()[cell_idx]
                    w[w < 0] = np.nan
                    ok = np.isfinite(w)
                    s = np.bincount(codes[ok], w[ok], minlength=len(uniq))
                    n = np.bincount(codes[ok], minlength=len(uniq))
                    with np.errstate(all="ignore"):
                        res[f"{v}_{d}"] = s / n
                return res
            except Exception as err:
                print(d, "retry", repr(err)[:120], flush=True)
                time.sleep(15 * (attempt + 1))
        return {}

    cols = {}
    with ThreadPoolExecutor(3) as ex:
        for res in ex.map(one, days):
            cols.update(res)
    df = pd.DataFrame(cols, index=pd.Index(uniq, name="fips"))
    df.to_parquet(out)
    print(year, "saved", df.shape, flush=True)
print("ALL_SMAP_COUNTY_DONE", flush=True)
