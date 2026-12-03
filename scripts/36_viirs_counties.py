"""Step 36: VIIRS vegetation index (VNP13A1, 500 m, 8-day composites of 16-day windows) on cropland, per county,
2015-2026, for the multi-year forecast (step 34).

Idea: an unplanted field is far less green in late June / mid July than the same pixel usually is.
For every cropland pixel we compare NDVI with that pixel's own 12-year median for the same composite date,
then summarise per county:
  vi_anom_<doy>   mean NDVI anomaly over cropland pixels
  vi_low_<doy>    share of cropland pixels at least 0.2 NDVI below their normal (a footprint of unplanted land)
Composites (start day-of-year): 161, 169, 177, 185, 193 (about Jun 10 - Jul 12 starts).
Cropland = pixel center inside a USDA Crop Sequence Boundaries field. Pixels with reliability > 1 are dropped.
Output: data/processed/viirs_county.parquet (fips x year), data/interim/viirs/ (pixel stacks, resumable)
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
from affine import Affine
from rasterio.features import rasterize

import h5py

from ppdetect.diskguard import require_free

TOKEN = (pathlib.Path.home() / ".earthdata_token").read_text().strip()

TILES = ["h10v04", "h11v04"]  # h12v04 holds none of our cropland
DOYS = [161, 169, 177, 185, 193]
YEARS = list(range(2015, 2027))
SINU = "+proj=sinu +lon_0=0 +x_0=0 +y_0=0 +R=6371007.181 +units=m +no_defs"
T_SIZE = 1111950.5197665
PX = T_SIZE / 2400
DS = "HDFEOS/GRIDS/VIIRS_Grid_16Day_VI_500m/Data Fields/"
IDIR = ROOT / "data/interim/viirs"
IDIR.mkdir(parents=True, exist_ok=True)
CSB_ZIP = ROOT / "data/raw/csb/NationalCSB_2018-2025_rev23.zip"


def tile_transform(t):
    h, v = int(t[1:3]), int(t[4:6])
    return Affine(PX, 0, -20015109.354 + h * T_SIZE, 0, -PX, 10007554.677 - v * T_SIZE)


# 1) pixel index: cropland pixels in ND/SD/MN counties, per tile
pix_file = IDIR / "pixels.parquet"
if not pix_file.exists():
    import pyogrio

    cty = gpd.read_file(f"zip://{ROOT}/data/raw/census/cb_2024_us_county_500k.zip")
    cty = cty[cty.STATEFP.isin(["38", "46", "27"])]
    cty["fips"] = cty.STATEFP + cty.COUNTYFP
    cty = cty.reset_index(drop=True)
    src = f"/vsizip/{CSB_ZIP}/CSB1825.gdb"
    layer = pyogrio.list_layers(src)[0][0]
    crs = pyogrio.read_info(src, layer=layer)["crs"]
    bbox = tuple(cty.to_crs(crs).total_bounds)
    t0 = time.time()
    csb = pyogrio.read_dataframe(src, layer=layer, bbox=bbox, columns=[])
    print("CSB polygons:", len(csb), f"{time.time() - t0:.0f}s", flush=True)
    csb = csb.to_crs(SINU)
    cs = cty.to_crs(SINU)
    parts = []
    for t in TILES:
        tr = tile_transform(t)
        crop = rasterize(((g, 1) for g in csb.geometry), out_shape=(2400, 2400), transform=tr, fill=0, dtype="uint8")
        cid = rasterize(((g, i + 1) for i, g in enumerate(cs.geometry)), out_shape=(2400, 2400), transform=tr, fill=0, dtype="int32")
        rr, cc = np.nonzero((crop == 1) & (cid > 0))
        parts.append(pd.DataFrame({"tile": t, "row": rr.astype(np.int16), "col": cc.astype(np.int16),
                                   "fips": cs.fips.to_numpy()[cid[rr, cc] - 1]}))
        print(t, "cropland pixels:", len(rr), flush=True)
    del csb
    pd.concat(parts, ignore_index=True).to_parquet(pix_file)
P = pd.read_parquet(pix_file)
print("pixels:", len(P), "counties:", P.fips.nunique(), flush=True)


# 2) stream NDVI for every (year, doy, tile)
def urls_for(year):
    e = requests.get("https://cmr.earthdata.nasa.gov/search/granules.json",
                     params={"short_name": "VNP13A1", "temporal": f"{year}-06-08T00:00:00Z,{year}-07-14T23:59:59Z",
                             "bounding_box": "-104.1,42.4,-89.4,49.4", "page_size": 200}, timeout=120).json()["feed"]["entry"]
    u = {}
    for x in e:
        parts = x["title"].split(".")
        doy, tile = int(parts[1][5:]), parts[2]
        if doy in DOYS and tile in TILES:
            u[(doy, tile)] = [l["href"] for l in x["links"] if l["href"].startswith("https") and l["href"].endswith(".h5")][0]
    return u


def one(year, doy, tile, url):
    out = IDIR / f"{year}_{doy}_{tile}.npy"
    if out.exists():
        return
    sel = P[P.tile == tile]
    tmp = IDIR / f"tmp_{year}_{doy}_{tile}.h5"
    for attempt in range(5):
        try:
            # whole-file download with timeouts (remote HDF5 reads could hang forever), read locally, delete
            with requests.get(url, headers={"Authorization": f"Bearer {TOKEN}"}, stream=True, timeout=(30, 120)) as rq:
                rq.raise_for_status()
                with open(tmp, "wb") as fh:
                    for chunk in rq.iter_content(8 * 2**20):
                        fh.write(chunk)
            with h5py.File(tmp, "r") as h:
                nd = h[DS + "500 m 16 days NDVI"][:].astype(np.float32)
                rel = h[DS + "500 m 16 days pixel reliability"][:]
            v = nd[sel.row, sel.col] * 1e-4
            v[(nd[sel.row, sel.col] < -10000) | (rel[sel.row, sel.col] > 1)] = np.nan
            np.save(out, v.astype(np.float16))
            return
        except Exception as err:
            print(year, doy, tile, "retry", type(err).__name__, flush=True)
            time.sleep(15 * (attempt + 1))
        finally:
            tmp.unlink(missing_ok=True)


require_free()
for year in YEARS:
    u = urls_for(year)
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(lambda k: one(year, k[0], k[1], u[k]), sorted(u)))
    print(year, "composites:", len(u), flush=True)

# 3) anomalies vs. each pixel's own multi-year median, then county summaries
rows = []
for doy in DOYS:
    for tile in TILES:
        sel = P[P.tile == tile]
        stack = np.full((len(YEARS), len(sel)), np.nan, np.float32)
        for i, y in enumerate(YEARS):
            f = IDIR / f"{y}_{doy}_{tile}.npy"
            if f.exists():
                stack[i] = np.load(f).astype(np.float32)
        clim = np.nanmedian(stack, axis=0)
        anom = stack - clim
        for i, y in enumerate(YEARS):
            df = pd.DataFrame({"fips": sel.fips.to_numpy(), "a": anom[i], "ok": np.isfinite(anom[i])})
            df["low"] = (df.a < -0.2).astype(float)
            df.loc[~df.ok, "low"] = np.nan
            g = df.groupby("fips").agg(a_sum=("a", "sum"), low_sum=("low", "sum"), n=("ok", "sum"))
            rows.append(g.assign(year=y, doy=doy).reset_index())
R = pd.concat(rows).groupby(["fips", "year", "doy"])[["a_sum", "low_sum", "n"]].sum().reset_index()
R = R[R.n >= 50]
R["vi_anom"] = R.a_sum / R.n
R["vi_low"] = R.low_sum / R.n
W = R.pivot_table(index=["fips", "year"], columns="doy", values=["vi_anom", "vi_low"])
W.columns = [f"{a}_{d}" for a, d in W.columns]
W.reset_index().to_parquet(ROOT / "data/processed/viirs_county.parquet")
print("saved", W.shape, flush=True)
