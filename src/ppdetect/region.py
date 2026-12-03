"""A 'region' = the counties assigned to one NISAR track/frame. Each region has its own grid
(the NISAR frame's UTM grid), fields, radar images, and Sentinel-2 images on that grid.

Layout: data/regions/<tag>/{counties.gpkg, fields.gpkg, field_ids.npy, preview/, s2img/, fieldstats/, s2/}
The original study area is region "033A025" (files kept where they were; see LEGACY below).
"""
from __future__ import annotations

import pathlib
from dataclasses import dataclass

import geopandas as gpd
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
REG = ROOT / "data" / "regions"


@dataclass
class Region:
    tag: str  # e.g. "105A026"

    @property
    def track(self):
        return self.tag[:3]

    @property
    def dir(self):
        return self.tag[3]

    @property
    def frame(self):
        return self.tag[4:]

    @property
    def path(self) -> pathlib.Path:
        if self.tag == "033A025":  # legacy original layout
            return ROOT / "data"
        p = REG / self.tag
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def counties_file(self):
        return ROOT / "data/processed/study_counties.gpkg" if self.tag == "033A025" else self.path / "counties.gpkg"

    @property
    def fields_file(self):
        return ROOT / "data/processed/fields.gpkg" if self.tag == "033A025" else self.path / "fields.gpkg"

    @property
    def interim(self):
        return ROOT / "data/interim" if self.tag == "033A025" else self.path

    @property
    def preview_dir(self):
        d = self.interim / "preview"
        d.mkdir(parents=True, exist_ok=True)
        return d

    @property
    def s2img_dir(self):
        d = self.interim / "s2img"
        d.mkdir(parents=True, exist_ok=True)
        return d

    @property
    def fieldstats_dir(self):
        d = self.interim / "fieldstats"
        d.mkdir(parents=True, exist_ok=True)
        return d

    @property
    def s2_dir(self):
        d = self.interim / "s2"
        d.mkdir(parents=True, exist_ok=True)
        return d

    @property
    def ids_file(self):
        return self.interim / ("field_ids_20m.npy" if self.tag == "033A025" else "field_ids.npy")

    def images(self):
        return sorted(self.preview_dir.glob(f"*_{self.tag}.npz"))

    def counties(self) -> gpd.GeoDataFrame:
        return gpd.read_file(self.counties_file)

    def fields(self, **kw) -> gpd.GeoDataFrame:
        return gpd.read_file(self.fields_file, **kw)


def load_radar_long_region(r: Region) -> pd.DataFrame:
    import re

    frames = []
    for p in sorted(r.fieldstats_dir.glob(f"*_{r.tag}.parquet")):
        d = pd.to_datetime(re.match(r"(\d{8})", p.name).group(1))
        df = pd.read_parquet(p)
        df["date"] = d
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def load_s2_long_region(r: Region) -> pd.DataFrame:
    frames = []
    for p in sorted(r.s2_dir.glob("*.parquet")):
        df = pd.read_parquet(p)
        df["date"] = pd.to_datetime(p.stem)
        frames.append(df)
    s2 = pd.concat(frames, ignore_index=True)
    s2["clear"] = s2.n_clear >= 0.8 * s2.n_total
    return s2
