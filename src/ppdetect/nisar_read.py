"""Read small windows of NISAR GCOV files over HTTPS without downloading whole granules.

NISAR GCOV granules are ~7 GB. We only need two layers (HHHH and HVHV backscatter, plus the
validity mask) over our study counties, so we open the HDF5 file remotely and read just the
chunks that overlap our area.
"""
from __future__ import annotations

import os
import pathlib
from dataclasses import dataclass

import earthaccess
import fsspec
import h5py
import numpy as np

GRID = "/science/LSAR/GCOV/grids/frequencyA"
TOKEN_FILE = pathlib.Path.home() / ".earthdata_token"

_session = None


def _https_fs():
    """Authenticated fsspec HTTPS filesystem for NASA Earthdata (token from ~/.earthdata_token)."""
    global _session
    if _session is None:
        if "EARTHDATA_TOKEN" not in os.environ and TOKEN_FILE.exists():
            os.environ["EARTHDATA_TOKEN"] = TOKEN_FILE.read_text().strip()
        earthaccess.login(strategy="environment")
        _session = earthaccess.get_fsspec_https_session()
    return _session


@dataclass
class GridInfo:
    epsg: int
    x: np.ndarray  # pixel-center x coordinates (m)
    y: np.ndarray  # pixel-center y coordinates (m), usually decreasing
    dx: float
    dy: float


def open_remote(url: str, block_size: int = 8 * 2**20):
    fs = _https_fs()
    f = fs.open(url, mode="rb", block_size=block_size, cache_type="blockcache")
    return h5py.File(f, "r")


def grid_info(h5: h5py.File) -> GridInfo:
    g = h5[GRID]
    x = g["xCoordinates"][:]
    y = g["yCoordinates"][:]
    epsg = int(np.asarray(g["projection"]).item()) if g["projection"].shape == () else int(g["projection"][()])
    return GridInfo(epsg=epsg, x=x, y=y, dx=float(x[1] - x[0]), dy=float(y[1] - y[0]))


def window_for_bounds(gi: GridInfo, xmin, ymin, xmax, ymax):
    """Row/col slices covering a projected bounding box (in the granule's EPSG)."""
    cols = np.where((gi.x >= xmin) & (gi.x <= xmax))[0]
    rows = np.where((gi.y >= ymin) & (gi.y <= ymax))[0]
    if len(cols) == 0 or len(rows) == 0:
        return None
    return slice(rows.min(), rows.max() + 1), slice(cols.min(), cols.max() + 1)


def read_window(h5: h5py.File, rows: slice, cols: slice, layers=("HHHH", "HVHV", "mask")):
    g = h5[GRID]
    return {name: g[name][rows, cols] for name in layers if name in g}
