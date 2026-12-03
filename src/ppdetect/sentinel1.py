"""Sentinel-1 C-band radar (OPERA RTC-S1: terrain-corrected gamma0 backscatter, 30 m bursts).

For each acquisition date of one relative orbit, download the VV/VH burst GeoTIFFs, warp them onto
the region's 20 m NISAR grid (average where bursts overlap), save like the NISAR images, delete raws.
C-band (5.5 cm) vs NISAR's L-band (24 cm): C-band interacts mostly with leaves and the top of the
canopy; L-band reaches stems and soil. Comparing them on identical fields is the paper's core question.
"""
from __future__ import annotations

import pathlib
import re
import shutil
import tempfile

import numpy as np
import pandas as pd
import rasterio
import requests
from rasterio.enums import Resampling
from rasterio.warp import reproject

from .nisar_read import TOKEN_FILE

CMR = "https://cmr.earthdata.nasa.gov/search"
RTC_CID = "C2777436413-ASF"


def search_rtc(bbox, start, end) -> pd.DataFrame:
    rows, page = [], 1
    while True:
        r = requests.get(f"{CMR}/granules.json", params={"collection_concept_id": RTC_CID, "bounding_box": ",".join(map(str, bbox)),
                         "temporal": f"{start},{end}", "page_size": 2000, "page_num": page}, timeout=120).json()["feed"]["entry"]
        rows += r
        if len(r) < 2000:
            break
        page += 1
    out = []
    for e in rows:
        t = e["title"]
        links = [l["href"] for l in e["links"] if l["href"].startswith("https") and l["href"].endswith((".tif",))]
        out.append({"title": t, "track": re.search(r"_T(\d{3})-", t).group(1), "burst": re.search(r"_T(\d{3}-\d+-IW\d)", t).group(1),
                    "date": e["time_start"][:10], "vv": next((l for l in links if l.endswith("_VV.tif")), None),
                    "vh": next((l for l in links if l.endswith("_VH.tif")), None),
                    "mask": next((l for l in links if l.endswith("_mask.tif")), None)})
    return pd.DataFrame(out)


def _session():
    """earthaccess handles the Earthdata login and the redirect to signed S3 URLs (a plain
    Authorization header gets forwarded to S3 and rejected with 403)."""
    import os

    import earthaccess

    if "EARTHDATA_TOKEN" not in os.environ:
        os.environ["EARTHDATA_TOKEN"] = TOKEN_FILE.read_text().strip()
    earthaccess.login(strategy="environment")
    return earthaccess.get_requests_https_session()


def _download(s, url, dest):
    with s.get(url, stream=True, timeout=300) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)


def date_image(rows: pd.DataFrame, shape, transform, epsg):
    """Mosaic one date's bursts (VV, VH, linear power) onto the target grid."""
    s = _session()
    acc = {k: np.zeros(shape, np.float64) for k in ("vv", "vh")}
    cnt = np.zeros(shape, np.float32)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="s1_"))
    try:
        for r in rows.itertuples():
            bands = {}
            for k in ("vv", "vh", "mask"):
                url = getattr(r, k)
                if url is None:
                    continue
                p = tmp / pathlib.Path(url).name
                _download(s, url, p)
                with rasterio.open(p) as src:
                    dst = np.full(shape, np.nan, np.float32)
                    reproject(rasterio.band(src, 1), dst, dst_transform=transform, dst_crs=f"EPSG:{epsg}",
                              resampling=Resampling.nearest if k == "mask" else Resampling.bilinear,
                              src_nodata=src.nodata, dst_nodata=np.nan)
                    bands[k] = dst
                p.unlink()
            ok = np.isfinite(bands["vv"]) & np.isfinite(bands["vh"]) & (bands["vv"] > 0) & (bands["vh"] > 0)
            if "mask" in bands:  # OPERA mask: 0 = valid; nonzero = shadow/layover/invalid
                ok &= np.nan_to_num(bands["mask"], nan=1) == 0
            for k in ("vv", "vh"):
                acc[k][ok] += bands[k][ok]
            cnt[ok] += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    with np.errstate(all="ignore"):
        vv = (acc["vv"] / cnt).astype(np.float32)
        vh = (acc["vh"] / cnt).astype(np.float32)
    vv[cnt == 0] = np.nan
    vh[cnt == 0] = np.nan
    return vv, vh
