"""Step 5b: keep fields that are actively farmed cropland, and assign stable integer ids.

A field qualifies if, in the CDL history 2018-2025:
  - it was annual cropland (an annual crop, or "fallow/idle cropland") in >= 7 of 8 years,
  - it grew an actual annual crop in >= 5 of 8 years, and
  - it is at least 10 acres.
This drops pasture, hay, wetlands, and CRP grass, where "no crop in 2026" would be normal.
We also record how many past years each field was fallow/idle (CDL 61). In ND, wet years
leave prevented-planting fields mapped as fallow/idle, so this is a "chronically wet field" prior.
"""
import pathlib

import geopandas as gpd
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"

# CDL annual crop codes (row crops, small grains, oilseeds, pulses, vegetables, double crops)
ANNUAL = set(range(1, 7)) | {10, 11, 12, 13, 14} | set(range(21, 36)) | {38, 39} | set(range(41, 58)) \
    | {205, 206, 207, 208, 209, 213, 214, 216, 219, 221, 222, 224} | set(range(225, 255))
ANNUAL -= {36, 37}  # alfalfa, other hay (perennial)
FALLOW = 61
YEARS = [f"CDL{y}" for y in range(2018, 2026)]

CROP_NAMES = {1: "corn", 5: "soybeans", 6: "sunflower", 21: "barley", 23: "spring wheat", 24: "winter wheat",
              28: "oats", 31: "canola", 42: "dry beans", 61: "fallow/idle", 36: "alfalfa", 37: "other hay",
              176: "grass/pasture", 195: "herbaceous wetland", 111: "open water"}

df = gpd.read_file(PROC / "csb_study_raw.gpkg")
cdl = df[YEARS].apply(pd.to_numeric, errors="coerce").fillna(0).astype(int)
is_annual = cdl.isin(ANNUAL)
is_fallow = cdl.eq(FALLOW)
df["n_crop_years"] = is_annual.sum(axis=1)
df["n_fallow_years"] = is_fallow.sum(axis=1)
df["fallow_2019"] = is_fallow["CDL2019"]
df["fallow_2020"] = is_fallow["CDL2020"]
df["crop2025"] = cdl["CDL2025"]
df["crop2024"] = cdl["CDL2024"]
df["acres"] = df.geometry.area / 4046.8564224

keep = ((df.n_crop_years + df.n_fallow_years) >= 7) & (df.n_crop_years >= 5) & (df.acres >= 10)
f = df[keep].copy()
counties = gpd.read_file(PROC / "study_counties.gpkg").to_crs(32614)
f = gpd.sjoin(f, counties[["fips", "NAME", "geometry"]], predicate="within", how="inner").drop(columns="index_right")
f = f.reset_index(drop=True)
f["field_id"] = np.arange(1, len(f) + 1, dtype=np.int32)
cols = ["field_id", "CSBID", "fips", "NAME", "acres", "n_crop_years", "n_fallow_years", "fallow_2019",
        "fallow_2020", "crop2024", "crop2025"] + YEARS + ["geometry"]
f[cols].to_file(PROC / "fields.gpkg", driver="GPKG")

print(f"kept {len(f):,} of {len(df):,} polygons ({f.acres.sum():,.0f} acres)")
print(f.groupby("NAME").agg(fields=("field_id", "size"), acres=("acres", "sum"), mean_ac=("acres", "mean")).round(0).to_string())
print("\n2025 crop mix of kept fields (acres):")
print(f.groupby(f.crop2025.map(lambda c: CROP_NAMES.get(c, str(c)))).acres.sum().sort_values(ascending=False).head(10).round(0).to_string())
print("\nfields with >=1 fallow/idle year 2018-2025:", int((f.n_fallow_years > 0).sum()))
print("fallow in 2019 (record PP year):", int(f.fallow_2019.sum()), " in 2020:", int(f.fallow_2020.sum()))
