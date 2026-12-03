"""Step 5: cut USDA Crop Sequence Boundaries (CSB 2018-2025) to the study counties.

Each CSB polygon is a field-like unit with its Cropland Data Layer crop code for each year
2018-2025. We keep fields that were actively cropped (not grass/hay/fallow) in most years, so
"unplanted in 2026" means something unusual happened.
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd
import numpy as np
import pyogrio

ZIP = ROOT / "data/raw/csb/NationalCSB_2018-2025_rev23.zip"
SRC = f"/vsizip/{ZIP}/CSB1825.gdb"
PROC = ROOT / "data/processed"

print(pyogrio.list_layers(SRC))
layer = pyogrio.list_layers(SRC)[0][0]
info = pyogrio.read_info(SRC, layer=layer)
print("crs", info["crs"], "\nfields", list(info["fields"]), "\nn", info["features"])

counties = gpd.read_file(PROC / "study_counties.gpkg")
cty_native = counties.to_crs(info["crs"])
bbox = tuple(cty_native.total_bounds)
df = pyogrio.read_dataframe(SRC, layer=layer, bbox=bbox)
print("read", len(df), "polygons in bbox")
df = df.to_crs(32614)
df = df[df.geometry.centroid.within(counties.union_all())].copy()
print("inside counties:", len(df))
df.to_file(PROC / "csb_study_raw.gpkg", driver="GPKG")
