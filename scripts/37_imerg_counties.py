"""Step 37: NASA GPM IMERG satellite rainfall per county, 2015-2026, for the multi-year forecast (step 34).

Why: prevented planting is mostly a wet-spring story (rain that keeps machinery out of fields) and, in the
Dakotas, a wet previous fall that leaves soils saturated going into winter. SMAP soil moisture sees the
soil's state; rainfall adds how much water fell and when (heavy-rain days).

Product: IMERG Late Run daily (GPM_3IMERGDL v07, 0.1 deg, mm/day). The Late Run is out ~14 hours after each
day, so a forecaster could really have had it - the Final Run lags ~3.5 months. We use OPeNDAP to download
only our 3-state box (148 x 71 cells, ~40 KB/day).

Windows (rain total, mm): fall (prev Sep 1 - Nov 30), mar, apr, may1 (May 1-20), may2 (May 21 - Jun 10),
jun (Jun 11 - Jul 5), jul (Jul 6 - 31); plus heavy-rain days (>= 25 mm) Apr 1 - Jun 10 ("heavy_spring").
County value = mean over 0.1 deg cells touching the county.
Output: data/processed/imerg_county.parquet (fips x year), data/interim/imerg/<year>.npz (daily cubes)
"""
import datetime as dt
import pathlib
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd
import h5py
import numpy as np
import pandas as pd
import requests
from affine import Affine
from rasterio.features import rasterize

from ppdetect.diskguard import require_free

TOKEN = (pathlib.Path.home() / ".earthdata_token").read_text().strip()
LON0, LON1, LAT0, LAT1 = 759, 906, 1324, 1394  # 0.1 deg indices: lon -104.05..-89.35, lat 42.45..49.45
IDIR = ROOT / "data/interim/imerg"
IDIR.mkdir(parents=True, exist_ok=True)
YEARS = list(range(2015, 2027))
WIN = {"fall": ("p0901", "p1130"), "mar": ("0301", "0331"), "apr": ("0401", "0430"), "may1": ("0501", "0520"),
       "may2": ("0521", "0610"), "jun": ("0611", "0705"), "jul": ("0706", "0731")}


def days_for(year):
    d = [dt.date(year - 1, 9, 1) + dt.timedelta(i) for i in range(91)]  # prev Sep 1 - Nov 30
    d += [dt.date(year, 3, 1) + dt.timedelta(i) for i in range(153)]  # Mar 1 - Jul 31
    return d


def opendap_urls(year):
    u = {}
    for a, b in ((f"{year - 1}-09-01", f"{year - 1}-11-30"), (f"{year}-03-01", f"{year}-07-31")):
        e = requests.get("https://cmr.earthdata.nasa.gov/search/granules.json",
                         params={"short_name": "GPM_3IMERGDL", "version": "07", "temporal": f"{a}T00:00:00Z,{b}T23:59:59Z",
                                 "page_size": 200}, timeout=120).json()["feed"]["entry"]
        for x in e:
            d = dt.datetime.strptime(x["title"].split("3IMERG.")[1][:8], "%Y%m%d").date()
            u[d] = [l["href"] for l in x["links"] if "opendap" in l["href"]][0]
    return u


def fetch(url):
    ce = f"/precipitation[0][{LON0}:{LON1}][{LAT0}:{LAT1}]".replace("[", "%5B").replace("]", "%5D")
    for attempt in range(5):
        try:
            r = requests.get(url + ".dap.nc4?dap4.ce=" + ce, headers={"Authorization": f"Bearer {TOKEN}"}, timeout=(30, 120))
            r.raise_for_status()
            import io

            with h5py.File(io.BytesIO(r.content), "r") as h:
                a = h["precipitation"][0].astype(np.float32)  # (lon, lat), mm/day
                a[a < 0] = np.nan  # fill value is -9999.9 (none found in our box 2015-2026, checked in the Dec 3 audit)
                return a
        except Exception as err:
            print("retry", type(err).__name__, flush=True)
            time.sleep(10 * (attempt + 1))
    return None


require_free()
for y in YEARS:
    out = IDIR / f"{y}.npz"
    if out.exists():
        continue
    days = days_for(y)
    u = opendap_urls(y)
    with ThreadPoolExecutor(6) as ex:
        arrs = list(ex.map(lambda d: fetch(u[d]) if d in u else None, days))
    cube = np.full((len(days), LON1 - LON0 + 1, LAT1 - LAT0 + 1), np.nan, np.float32)
    for i, a in enumerate(arrs):
        if a is not None:
            cube[i] = a
    np.savez_compressed(out, p=cube, days=np.array([d.isoformat() for d in days]))
    print(y, "days:", len(days), "found:", sum(a is not None for a in arrs), flush=True)

# county masks on the 0.1 deg grid (cells touching the county)
cty = gpd.read_file(f"zip://{ROOT}/data/raw/census/cb_2024_us_county_500k.zip")
cty = cty[cty.STATEFP.isin(["38", "46", "27"])].to_crs(4326).reset_index(drop=True)
cty["fips"] = cty.STATEFP + cty.COUNTYFP
nlon, nlat = LON1 - LON0 + 1, LAT1 - LAT0 + 1
# raster rows = lat (south->north flipped to north-up), cols = lon
tr = Affine(0.1, 0, -180 + LON0 * 0.1, 0, -0.1, -90 + (LAT1 + 1) * 0.1)
masks = {}
for f, g in zip(cty.fips, cty.geometry):
    m = rasterize([(g, 1)], out_shape=(nlat, nlon), transform=tr, fill=0, all_touched=True, dtype="uint8").astype(bool)
    masks[f] = m[::-1].T  # -> (lon, lat) with lat increasing, matching the IMERG cube

rows = []
for y in YEARS:
    z = np.load(IDIR / f"{y}.npz")
    cube, days = z["p"], z["days"]
    key = np.array([("p" if d[:4] == str(y - 1) else "") + d[5:7] + d[8:10] for d in days])
    for f, m in masks.items():
        ts = np.nanmean(cube[:, m], axis=1)  # county-mean daily rain
        r = {"fips": f, "year": y}
        for w, (a, b) in WIN.items():
            sel = (key >= a) & (key <= b) & (np.char.str_len(key) == len(a))
            r[f"rain_{w}"] = float(np.nansum(ts[sel]))
        sp = (key >= "0401") & (key <= "0610") & (np.char.str_len(key) == 4)
        r["rain_heavy_spring"] = int((ts[sp] >= 25).sum())
        rows.append(r)
R = pd.DataFrame(rows)
R.to_parquet(ROOT / "data/processed/imerg_county.parquet")
print("saved", R.shape, flush=True)
print(R.groupby("year")[[c for c in R.columns if c.startswith("rain_")]].mean().round(0).to_string(), flush=True)
