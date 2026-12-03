"""Step 26: NISAR GUNW interferometric coherence (20 m, 12-day pairs) per field, for a region.

Coherence (0-1) measures how similar the ground's radar 'fingerprint' stays between two passes
12 days apart. Tillage, planting, and fast crop growth scramble it (low coherence); an untouched
bare field or stable stubble stays coherent (high). A field that was never planted skips the
planting operation, so its coherence history differs from its neighbors'.

usage: uv run python scripts/26_coherence.py 033A025 [--workers 3]
Output: <region>/coh/<secondary-date>_<tag>.npz (coh float16 on region grid), <region>/coh_fields.parquet
"""
import argparse
import os
import pathlib
import re
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import pandas as pd
import requests
from affine import Affine
from rasterio.enums import Resampling
from rasterio.warp import reproject

from ppdetect.extract import load_image
from ppdetect.region import Region

CMR = "https://cmr.earthdata.nasa.gov/search"
G = "/science/LSAR/GUNW/grids/frequencyA/wrappedInterferogram"


def one(url, out_path, shape, transform, epsg):
    from ppdetect.nisar_read import open_remote

    if pathlib.Path(out_path).exists():
        return out_path, "exists"
    h = open_remote(url)
    g = h[G]
    xs, ys = g["xCoordinates"][:], g["yCoordinates"][:]
    src_epsg = int(np.asarray(g["projection"]).item()) if "projection" in g else int(h["/science/LSAR/GUNW/grids/frequencyA/unwrappedInterferogram/projection"][()])
    dx, dy = xs[1] - xs[0], ys[1] - ys[0]
    # window of the target grid's bounds (same UTM zone expected; if not, the reproject handles it)
    H, W = shape
    xmin, xmax = transform.c, transform.c + W * transform.a
    ymax, ymin = transform.f, transform.f + H * transform.e
    c0 = max(0, int((xmin - xs[0]) / dx) - 2)
    c1 = min(len(xs), int((xmax - xs[0]) / dx) + 2)
    r0 = max(0, int((ys[0] - ymax) / -dy) - 2)
    r1 = min(len(ys), int((ys[0] - ymin) / -dy) + 2)
    coh = g["HH/coherenceMagnitude"][r0:r1, c0:c1].astype(np.float32)
    coh[(coh <= 0) | (coh > 1)] = np.nan
    src_tr = Affine(dx, 0, xs[c0] - dx / 2, 0, dy, ys[r0] - dy / 2)
    dst = np.full(shape, np.nan, np.float32)
    reproject(coh, dst, src_transform=src_tr, src_crs=f"EPSG:{src_epsg}", dst_transform=transform, dst_crs=f"EPSG:{epsg}",
              resampling=Resampling.bilinear, src_nodata=np.nan, dst_nodata=np.nan)
    tmp = str(out_path).replace(".npz", f".tmp{os.getpid()}.npz")
    np.savez_compressed(tmp, coh=dst.astype(np.float16))
    os.replace(tmp, out_path)
    return out_path, f"valid {np.isfinite(dst).mean():.0%}, median {np.nanmedian(dst):.2f}"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("tag")
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    r = Region(a.tag)
    hh, _, transform, epsg = load_image(r.images()[0])
    od = r.interim / "coh"
    od.mkdir(exist_ok=True)
    bbox = ",".join(map(str, r.counties().to_crs(4326).total_bounds))
    e = requests.get(f"{CMR}/granules.json", params={"collection_concept_id": "C2854335566-ASF", "bounding_box": bbox,
                     "temporal": "2026-03-01T00:00:00Z,2026-10-31T23:59:59Z", "page_size": 500}, timeout=60).json()["feed"]["entry"]
    e = [x for x in e if f"_{r.track}_{r.dir}_{r.frame}_" in x["title"]]
    jobs = []
    for x in e:
        url = [l["href"] for l in x["links"] if l["href"].startswith("https") and l["href"].endswith(".h5") and "QA" not in l["href"]][0]
        dates = re.findall(r"_(\d{8})T\d{6}", x["title"])
        ref, sec = dates[0], dates[2] if len(dates) > 2 else dates[-1]
        jobs.append((url, str(od / f"{sec}_{ref}_{r.tag}.npz")))
    print(len(jobs), "pairs", flush=True)
    with ProcessPoolExecutor(a.workers) as ex:
        futs = [ex.submit(one, u, p, hh.shape, transform, epsg) for u, p in jobs]
        for f in as_completed(futs):
            try:
                p, msg = f.result()
                print(pathlib.Path(p).name, msg, flush=True)
            except Exception as err:
                print("FAILED", repr(err)[:200], flush=True)
    ids = np.load(r.ids_file)
    nf = int(ids.max()) + 1
    inside = ids > 0
    cols = {}
    for p in sorted(od.glob(f"*_{r.tag}.npz")):
        if ".tmp" in p.name:
            continue
        c = np.load(p)["coh"].astype(np.float32)
        ok = inside & np.isfinite(c)
        n = np.bincount(ids[ok], minlength=nf)
        s = np.bincount(ids[ok], c[ok].astype(np.float64), minlength=nf)
        with np.errstate(all="ignore"):
            cols[p.name[:17]] = s / n  # "<sec>_<ref>"
    df = pd.DataFrame(cols).iloc[1:]
    df.index.name = "field_id"
    df.to_parquet(r.interim / "coh_fields.parquet")
    print("coherence field stats:", df.shape, flush=True)
