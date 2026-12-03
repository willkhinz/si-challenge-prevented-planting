"""Step 40: snowpack (NOAA SNODAS snow water equivalent, 1 km) per county, 2015-2026, for the forecast (step 34).

Why: in the Red River Valley and eastern Dakotas, a big late-winter snowpack melting onto frozen or wet soil causes
spring flooding and prevented planting (2019, 2023). SNODAS combines satellite snow cover (and airborne / ground
observations) with a snow model; it is published daily, so it is available long before planting.

Dates: Mar 1, Mar 15, Apr 1 each year. County value = mean SWE (mm) over 1 km cells inside the county.
Masked SNODAS grid: 6935 x 3351, 30 arc-seconds, upper-left -124.733749, 52.874583 (2013-10 onward); SWE = product 1034,
int16 big-endian, mm (scale 1), -9999 = no data.
Output: data/processed/snodas_county.parquet (fips x year: swe_mar01, swe_mar15, swe_apr01)
"""
import gzip
import io
import pathlib
import sys
import tarfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd
import numpy as np
import pandas as pd
import requests
from affine import Affine
from rasterio.features import rasterize

from ppdetect.diskguard import require_free

NX, NY = 6935, 3351
TR = Affine(1 / 120, 0, -124.733749999998, 0, -1 / 120, 52.874583333332)
DATES = {"mar01": "0301", "mar15": "0315", "apr01": "0401"}
MON = {"03": "03_Mar", "04": "04_Apr"}

cty = gpd.read_file(f"zip://{ROOT}/data/raw/census/cb_2024_us_county_500k.zip")
cty = cty[cty.STATEFP.isin(["38", "46", "27"])].to_crs(4326).reset_index(drop=True)
cty["fips"] = cty.STATEFP + cty.COUNTYFP
# window covering the 3 states
x0, y0, x1, y1 = cty.total_bounds
c0, c1 = int((x0 - TR.c) / TR.a) - 1, int((x1 - TR.c) / TR.a) + 2
r0, r1 = int((TR.f - y1) / -TR.e) - 1, int((TR.f - y0) / -TR.e) + 2
wtr = TR * Affine.translation(c0, r0)
cid = rasterize(((g, i + 1) for i, g in enumerate(cty.geometry)), out_shape=(r1 - r0, c1 - c0), transform=wtr, fill=0, dtype="int32")
nc = len(cty) + 1
require_free()


def swe(year, mmdd):
    url = f"https://noaadata.apps.nsidc.org/NOAA/G02158/masked/{year}/{MON[mmdd[:2]]}/SNODAS_{year}{mmdd}.tar"
    for attempt in range(4):
        try:
            b = requests.get(url, timeout=(30, 300)).content
            with tarfile.open(fileobj=io.BytesIO(b)) as t:
                m = [x for x in t.getnames() if "1034" in x and x.endswith(".dat.gz")][0]
                raw = gzip.decompress(t.extractfile(m).read())
            a = np.frombuffer(raw, ">i2").reshape(NY, NX)[r0:r1, c0:c1].astype(np.float32)
            a[a < 0] = np.nan
            return a
        except Exception as err:
            print(year, mmdd, "retry", type(err).__name__, flush=True)
            time.sleep(10 * (attempt + 1))
    return None


rows = []
for y in range(2015, 2027):
    r = {"year": y}
    out = pd.DataFrame({"fips": cty.fips, "year": y})
    for k, mmdd in DATES.items():
        a = swe(y, mmdd)
        if a is None:
            out[f"swe_{k}"] = np.nan
            continue
        ok = np.isfinite(a) & (cid > 0)
        s = np.bincount(cid[ok], a[ok], minlength=nc)
        n = np.bincount(cid[ok], minlength=nc)
        with np.errstate(all="ignore"):
            out[f"swe_{k}"] = (s / n)[1:]
    rows.append(out)
    print(y, out[[c for c in out.columns if c.startswith("swe_")]].mean().round(1).to_dict(), flush=True)
pd.concat(rows, ignore_index=True).to_parquet(ROOT / "data/processed/snodas_county.parquet")
print("saved", flush=True)
