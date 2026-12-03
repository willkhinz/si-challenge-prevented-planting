"""OPERA DSWx surface-water maps (30 m) -> per-pixel water counts on a region's 20 m grid.

DSWx-HLS (from Landsat/Sentinel-2 optical; blocked by clouds) and DSWx-S1 (from Sentinel-1 radar;
works through clouds). WTR layer classes (both products):
  0 = not water, 1 = open water, 2 = partial surface water (HLS only), 252 = snow/ice,
  253 = cloud / cloud shadow, 254 = ocean masked, 255 = fill / no data.
For each window we count valid looks (0/1/2) and water looks (1/2) per pixel, then per field:
  water_frac = share of the field's pixel-looks that were water.
Physical idea: prevented planting happens because fields are waterlogged or ponded during the
planting window, so standing water seen from space in May-June is direct evidence.
"""
from __future__ import annotations

import pathlib
import re
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd
import rasterio
import requests
from rasterio.enums import Resampling
from rasterio.warp import reproject

CMR = "https://cmr.earthdata.nasa.gov/search"
CIDS = {"hls": "C2617126679-POCLOUD", "s1": "C2949811996-POCLOUD"}


def search_dswx(kind, bbox, start, end) -> pd.DataFrame:
    rows, page = [], 1
    while True:
        e = requests.get(f"{CMR}/granules.json", params={"collection_concept_id": CIDS[kind], "bounding_box": ",".join(map(str, bbox)),
                         "temporal": f"{start},{end}", "page_size": 2000, "page_num": page}, timeout=120).json()["feed"]["entry"]
        rows += e
        if len(e) < 2000:
            break
        page += 1
    out = []
    for g in rows:
        wtr = next((l["href"] for l in g["links"] if l["href"].startswith("https") and l["href"].endswith("_B01_WTR.tif")), None)
        if wtr:
            out.append({"title": g["title"], "date": g["time_start"][:10], "tile": re.search(r"_T(\w{5})_", g["title"]).group(1), "wtr": wtr})
    return pd.DataFrame(out)


def accumulate(df: pd.DataFrame, shape, transform, epsg, windows: dict, session, threads=8):
    """Returns {window: (n_valid uint16, n_water uint16)} on the target grid."""
    acc = {w: (np.zeros(shape, np.uint16), np.zeros(shape, np.uint16)) for w in windows}
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="dswx_"))

    def load(row):
        p = tmp / pathlib.Path(row.wtr).name
        for attempt in range(3):
            try:
                with session.get(row.wtr, timeout=120) as r:
                    r.raise_for_status()
                    p.write_bytes(r.content)
                break
            except Exception:
                if attempt == 2:
                    return row, None
        with rasterio.open(p) as src:
            dst = np.full(shape, 255, np.uint8)
            reproject(rasterio.band(src, 1), dst, dst_transform=transform, dst_crs=f"EPSG:{epsg}",
                      resampling=Resampling.nearest, src_nodata=255, dst_nodata=255)
        p.unlink()
        return row, dst

    try:
        with ThreadPoolExecutor(threads) as ex:
            for row, w in ex.map(load, df.itertuples()):
                if w is None:
                    continue
                valid = w <= 2
                water = (w == 1) | (w == 2)
                for name, (a, b) in windows.items():
                    if a <= row.date <= b:
                        acc[name][0][valid] += 1
                        acc[name][1][water] += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return acc


def field_water(acc, ids):
    nf = int(ids.max()) + 1
    inside = ids > 0
    out = {}
    for name, (nv, nw) in acc.items():
        sv = np.bincount(ids[inside], nv[inside].astype(np.float64), minlength=nf)
        sw = np.bincount(ids[inside], nw[inside].astype(np.float64), minlength=nf)
        anyw = np.bincount(ids[inside], (nw[inside] > 0).astype(np.float64), minlength=nf)
        npx = np.bincount(ids[inside], minlength=nf)
        with np.errstate(all="ignore"):
            out[f"water_frac_{name}"] = sw / sv
            out[f"water_anypx_{name}"] = anyw / npx  # share of field that was water at least once
            out[f"looks_{name}"] = sv / np.maximum(npx, 1)
    df = pd.DataFrame(out)
    df.index.name = "field_id"
    return df.iloc[1:]
