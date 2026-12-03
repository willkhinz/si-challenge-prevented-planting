"""Pixel-level (20 m) radar features and optical reference labels inside cropland fields.

Why pixels as well as fields: in the Prairie Pothole region, prevented planting is often
*partial*: a farmer plants the dry part of a field and claims the drowned low spots. FSA
prevented-planted acres include those partial fields, so to add up to FSA totals we need to
detect unplanted *area*, not just whole unplanted fields.
"""
from __future__ import annotations

import pathlib
import re

import numpy as np
import pandas as pd
from scipy.ndimage import uniform_filter

from .extract import load_image

ROOT = pathlib.Path(__file__).resolve().parents[2]
INT = ROOT / "data" / "interim"
PX_DIR = INT / "pixels"
PIXEL_ACRES = 400 / 4046.8564224  # one 20 m pixel


def _smooth_db(lin: np.ndarray, size: int = 3) -> np.ndarray:
    """NaN-aware 3x3 mean of linear power (speckle reduction), returned in dB."""
    ok = np.isfinite(lin) & (lin > 0)
    a = np.where(ok, lin, 0).astype(np.float32)
    w = ok.astype(np.float32)
    s = uniform_filter(a, size)
    n = uniform_filter(w, size)
    with np.errstate(all="ignore"):
        out = 10 * np.log10(s / n)
    out[~ok] = np.nan
    return out


def _tile_median_subtract(img: np.ndarray, mask: np.ndarray, tile: int = 500) -> np.ndarray:
    """Subtract the median of cropland pixels in each tile x tile block (10 km at 20 m)."""
    out = np.full_like(img, np.nan)
    H, W = img.shape
    for r in range(0, H, tile):
        for c in range(0, W, tile):
            blk = img[r : r + tile, c : c + tile]
            m = mask[r : r + tile, c : c + tile] & np.isfinite(blk)
            if m.sum() > 200:
                out[r : r + tile, c : c + tile] = blk - np.median(blk[m])
    return out


def build_pixel_table(ids: np.ndarray, sample_every: int = 1):
    """Extract radar features for every cropland pixel (ids > 0). Saves column-wise .npy files
    under data/interim/pixels/ (float16) plus the pixel index and field id."""
    PX_DIR.mkdir(parents=True, exist_ok=True)
    mask = ids > 0
    if sample_every > 1:
        sub = np.zeros_like(mask)
        sub[::sample_every, ::sample_every] = True
        mask &= sub
    flat = np.flatnonzero(mask)
    np.save(PX_DIR / "flat_index.npy", flat)
    np.save(PX_DIR / "field_id.npy", ids.ravel()[flat].astype(np.int32))
    imgs = sorted((INT / "preview").glob("*_033A025.npz"))
    cols = []
    for p in imgs:
        d = re.match(r"(\d{8})", p.name).group(1)
        hh, hv, _, _ = load_image(p)
        for name, lin in (("hv", hv), ("hh", hh)):
            db = _smooth_db(lin)
            rel = _tile_median_subtract(db, mask | (ids > 0))
            np.save(PX_DIR / f"{name}_{d[4:]}.npy", db.ravel()[flat].astype(np.float16))
            np.save(PX_DIR / f"{name}rel_{d[4:]}.npy", rel.ravel()[flat].astype(np.float16))
            cols += [f"{name}_{d[4:]}", f"{name}rel_{d[4:]}"]
        print("pixels:", d, flush=True)
    return cols


def build_pixel_labels(ids: np.ndarray):
    """Per-pixel max clear NDVI in the label windows, from the grid-aligned S2 images."""
    flat = np.load(PX_DIR / "flat_index.npy")
    windows = {"julaug": ("0701", "0831"), "jun15_jul": ("0615", "0731"), "aug": ("0801", "0831")}
    mx = {k: np.full(flat.size, -np.inf, np.float32) for k in windows}
    nclear = np.zeros(flat.size, np.int16)
    for p in sorted((INT / "s2img").glob("*.npz")):
        md = p.stem[4:]
        nd = np.load(p)["ndvi"].ravel()[flat].astype(np.float32)
        ok = np.isfinite(nd)
        for k, (a, b) in windows.items():
            if a <= md <= b:
                mx[k][ok] = np.maximum(mx[k][ok], nd[ok])
        if "0615" <= md <= "0831":
            nclear += ok
    for k in mx:
        mx[k][~np.isfinite(mx[k])] = np.nan
        np.save(PX_DIR / f"ndvi_max_{k}.npy", mx[k])
    np.save(PX_DIR / "n_clear_summer.npy", nclear)
    planted = mx["julaug"] >= 0.65
    unpl = (mx["jun15_jul"] <= 0.35) & (np.nan_to_num(mx["aug"], nan=0) <= 0.45) & (nclear >= 3)
    lab = np.full(flat.size, -1, np.int8)  # -1 unlabeled, 0 planted, 1 unplanted
    lab[planted] = 0
    lab[unpl] = 1
    np.save(PX_DIR / "label.npy", lab)
    return lab


def load_columns(cols, rows=None) -> pd.DataFrame:
    data = {}
    for c in cols:
        a = np.load(PX_DIR / f"{c}.npy", mmap_mode="r")
        data[c] = (a[rows] if rows is not None else a[:]).astype(np.float32)
    return pd.DataFrame(data)
