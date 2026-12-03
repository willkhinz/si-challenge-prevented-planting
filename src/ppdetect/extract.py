"""Turn one NISAR GCOV granule into per-field backscatter statistics + a coarse preview image.

Why per-field: a field is the unit a farmer plants (or doesn't) and the unit an insurance
claim is about. Averaging ~hundreds of 10 m pixels per field also beats down radar speckle.

Output per granule (one date):
  data/interim/fieldstats/<date>_<track><dir><frame>.parquet
      field_id, n, hh_lin, hv_lin, hh_db, hv_db, hv_db_sd     (means over valid 10 m pixels)
  data/interim/preview/<date>_<track><dir><frame>.npz
      20 m mean HH and HV (linear, float16), for maps, figures and pixel-level models
"""
from __future__ import annotations

import pathlib
import time

import geopandas as gpd
import numpy as np
import pandas as pd
from affine import Affine
from rasterio import features
from shapely.geometry import box

from .nisar_read import GRID, grid_info, open_remote

ROOT = pathlib.Path(__file__).resolve().parents[2]
PREVIEW_FACTOR = 2  # 10 m -> 20 m (disk is no longer tight)
STRIP = 512  # rows per strip = HDF5 chunk height


def _valid(hh, hv, mask):
    ok = np.isfinite(hh) & np.isfinite(hv) & (hh > 0) & (hv > 0)
    if mask is not None:
        ok &= (mask > 0) & (mask < 255)  # 0 = partially focused, 255 = outside swath
    return ok


def extract_granule(url: str, tag: str, fields: gpd.GeoDataFrame | None, aoi, bounds, out_dir=None, log=print):
    """fields: GeoDataFrame in the granule CRS with integer column 'field_id' (1..N), or None to
    only save the 20 m image (per-field stats can then be computed later from the image).
    aoi: shapely geometry (granule CRS) of the study area; bounds: (xmin, ymin, xmax, ymax)."""
    out_dir = pathlib.Path(out_dir or ROOT / "data" / "interim")
    (out_dir / "fieldstats").mkdir(parents=True, exist_ok=True)
    (out_dir / "preview").mkdir(parents=True, exist_ok=True)
    fs_path = out_dir / "fieldstats" / f"{tag}.parquet"
    pv_path = out_dir / "preview" / f"{tag}.npz"
    done = pv_path if fields is None else fs_path
    if done.exists():
        log(f"{tag}: exists, skipping")
        return done

    t0 = time.time()
    h5 = open_remote(url)
    gi = grid_info(h5)
    g = h5[GRID]
    xmin, ymin, xmax, ymax = bounds
    # snap the window to chunk boundaries so every read touches whole chunks
    c0 = max(0, int((xmin - gi.x[0]) / gi.dx) // STRIP * STRIP)
    c1 = min(len(gi.x), (int((xmax - gi.x[0]) / gi.dx) // STRIP + 1) * STRIP)
    r0 = max(0, int((gi.y[0] - ymax) / -gi.dy) // STRIP * STRIP)
    r1 = min(len(gi.y), (int((gi.y[0] - ymin) / -gi.dy) // STRIP + 1) * STRIP)

    nf = int(fields.field_id.max()) + 1 if fields is not None else 1
    acc = {k: np.zeros(nf) for k in ("n", "hh_lin", "hv_lin", "hh_db", "hv_db", "hv_db2")}
    pr_h = (r1 - r0) // PREVIEW_FACTOR
    pr_w = (c1 - c0) // PREVIEW_FACTOR
    prev_hh = np.full((pr_h, pr_w), np.nan, np.float32)
    prev_hv = np.full((pr_h, pr_w), np.nan, np.float32)

    sidx = fields.sindex if fields is not None else None
    half = gi.dx / 2
    for rs in range(r0, r1, STRIP):
        re = min(rs + STRIP, r1)
        y_top = gi.y[rs] + abs(gi.dy) / 2  # top edge of the strip (y decreases downward)
        y_bot = gi.y[re - 1] - abs(gi.dy) / 2
        # only read the columns where the AOI actually is in this strip
        strip_geom = box(gi.x[c0] - half, y_bot, gi.x[c1 - 1] + half, y_top).intersection(aoi)
        if strip_geom.is_empty:
            continue
        sx0, _, sx1, _ = strip_geom.bounds
        cs = max(c0, int((sx0 - gi.x[0]) / gi.dx) // STRIP * STRIP)
        ce = min(c1, (int((sx1 - gi.x[0]) / gi.dx) // STRIP + 1) * STRIP)
        hh = g["HHHH"][rs:re, cs:ce]
        hv = g["HVHV"][rs:re, cs:ce]
        mask = g["mask"][rs:re, cs:ce] if "mask" in g else None
        ok = _valid(hh, hv, mask)

        # preview (block means of linear power)
        pr0 = (rs - r0) // PREVIEW_FACTOR
        pc0 = (cs - c0) // PREVIEW_FACTOR
        bh = (re - rs) // PREVIEW_FACTOR
        bw = (ce - cs) // PREVIEW_FACTOR
        if bh and bw:
            sub_ok = ok[: bh * PREVIEW_FACTOR, : bw * PREVIEW_FACTOR]
            for arr, prev in ((hh, prev_hh), (hv, prev_hv)):
                a = np.where(sub_ok, arr[: bh * PREVIEW_FACTOR, : bw * PREVIEW_FACTOR], np.nan)
                a = a.reshape(bh, PREVIEW_FACTOR, bw, PREVIEW_FACTOR)
                with np.errstate(all="ignore"):
                    prev[pr0 : pr0 + bh, pc0 : pc0 + bw] = np.nanmean(a, axis=(1, 3))

        if fields is None:
            continue
        # rasterize the fields that touch this strip onto the strip grid
        x_left = gi.x[cs] - half
        transform = Affine(gi.dx, 0, x_left, 0, gi.dy, y_top)
        cand = fields.iloc[list(sidx.intersection((x_left, y_bot, gi.x[ce - 1] + half, y_top)))]
        if cand.empty:
            continue
        ids = features.rasterize(
            zip(cand.geometry, cand.field_id), out_shape=hh.shape, transform=transform, fill=0, dtype="int32"
        )
        sel = ok & (ids > 0)
        if not sel.any():
            continue
        fid = ids[sel]
        hh_s, hv_s = hh[sel].astype(np.float64), hv[sel].astype(np.float64)
        hh_d, hv_d = 10 * np.log10(hh_s), 10 * np.log10(hv_s)
        acc["n"] += np.bincount(fid, minlength=nf)
        acc["hh_lin"] += np.bincount(fid, hh_s, minlength=nf)
        acc["hv_lin"] += np.bincount(fid, hv_s, minlength=nf)
        acc["hh_db"] += np.bincount(fid, hh_d, minlength=nf)
        acc["hv_db"] += np.bincount(fid, hv_d, minlength=nf)
        acc["hv_db2"] += np.bincount(fid, hv_d**2, minlength=nf)

    np.savez_compressed(
        pv_path,
        hh=prev_hh.astype(np.float16),
        hv=prev_hv.astype(np.float16),
        x0=gi.x[c0] - half,
        y0=gi.y[r0] + abs(gi.dy) / 2,
        res=gi.dx * PREVIEW_FACTOR,
        epsg=gi.epsg,
    )
    if fields is None:
        log(f"{tag}: image saved, {time.time() - t0:.0f}s")
        return pv_path
    n = acc["n"]
    keep = n > 0
    with np.errstate(all="ignore"):
        df = pd.DataFrame(
            {
                "field_id": np.arange(nf)[keep],
                "n": n[keep].astype(np.int32),
                "hh_lin": (acc["hh_lin"] / n)[keep],
                "hv_lin": (acc["hv_lin"] / n)[keep],
                "hh_db": (acc["hh_db"] / n)[keep],
                "hv_db": (acc["hv_db"] / n)[keep],
                "hv_db_sd": np.sqrt(np.maximum(acc["hv_db2"] / n - (acc["hv_db"] / n) ** 2, 0))[keep],
            }
        )
    df.to_parquet(fs_path, index=False)
    log(f"{tag}: {len(df)} fields, {time.time() - t0:.0f}s")
    return fs_path


def load_image(npz_path):
    """Return (hh, hv, transform, epsg) for a saved 20 m image (linear power, float32)."""
    z = np.load(npz_path)
    res = float(z["res"])
    transform = Affine(res, 0, float(z["x0"]), 0, -res, float(z["y0"]))
    return z["hh"].astype(np.float32), z["hv"].astype(np.float32), transform, int(z["epsg"])


def rasterize_fields(fields: gpd.GeoDataFrame, shape, transform) -> np.ndarray:
    """Field-id raster (0 = no field). Uses pixel-center rule, so edge pixels that mix a field
    with a road or ditch are mostly excluded. A 1-pixel inward buffer trims mixed edges further."""
    g = fields.copy()
    g["geometry"] = g.geometry.buffer(-abs(transform.a) / 2)
    g = g[~g.geometry.is_empty]
    return features.rasterize(zip(g.geometry, g.field_id), out_shape=shape, transform=transform, fill=0, dtype="int32")


def fieldstats_from_image(npz_path, ids: np.ndarray) -> pd.DataFrame:
    hh, hv, _, _ = load_image(npz_path)
    return fieldstats_from_arrays(hh, hv, ids)


def fieldstats_from_arrays(hh: np.ndarray, hv: np.ndarray, ids: np.ndarray) -> pd.DataFrame:
    ok = np.isfinite(hh) & np.isfinite(hv) & (hh > 0) & (hv > 0) & (ids > 0)
    fid = ids[ok]
    nf = int(ids.max()) + 1
    hh_s, hv_s = hh[ok].astype(np.float64), hv[ok].astype(np.float64)
    hh_d, hv_d = 10 * np.log10(hh_s), 10 * np.log10(hv_s)
    n = np.bincount(fid, minlength=nf).astype(float)
    sums = {k: np.bincount(fid, v, minlength=nf) for k, v in
            {"hh_lin": hh_s, "hv_lin": hv_s, "hh_db": hh_d, "hv_db": hv_d, "hv_db2": hv_d**2}.items()}
    keep = n > 0
    with np.errstate(all="ignore"):
        return pd.DataFrame(
            {
                "field_id": np.arange(nf)[keep],
                "n": n[keep].astype(np.int32),
                "hh_lin": (sums["hh_lin"] / n)[keep],
                "hv_lin": (sums["hv_lin"] / n)[keep],
                "hh_db": (sums["hh_db"] / n)[keep],
                "hv_db": (sums["hv_db"] / n)[keep],
                "hv_db_sd": np.sqrt(np.maximum(sums["hv_db2"] / n - (sums["hv_db"] / n) ** 2, 0))[keep],
            }
        )
