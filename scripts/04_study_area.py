"""Step 4: choose study counties.

Rule: counties in ND/SD fully (>=98%) inside the footprint of NISAR track 033 ascending,
frame 025 (18 acquisitions, Mar 12 - Oct 14 2026), with meaningful corn/soy acreage.
Keeping every such county (low and high PP alike) gives a gradient for validation.
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd
import pandas as pd
from shapely.ops import unary_union

PROC = ROOT / "data" / "processed"
counties = gpd.read_file(f"zip://{ROOT}/data/raw/census/cb_2024_us_county_500k.zip")
counties = counties[counties.STATEFP.isin(["38", "46"])].to_crs(32614)
counties["fips"] = counties.STATEFP + counties.COUNTYFP

nis = gpd.read_file(PROC / "nisar_gcov_james_2026.gpkg")
tr = nis[(nis.track == "033") & (nis.dir == "A") & (nis.frame == "025")].to_crs(32614)
# use the intersection of all footprints so every date covers the county
fp = tr.geometry.iloc[0]
for geom in tr.geometry.iloc[1:]:
    fp = fp.intersection(geom)
fp = fp.buffer(-2000)  # 2 km safety margin from swath edges

counties["coverage"] = counties.geometry.intersection(fp).area / counties.geometry.area
fsa = pd.read_csv(PROC / "fsa_county_cornsoy_pp_2026.csv", dtype={"fips": str})
fsa_all = None
sel = counties[counties.coverage >= 0.98].merge(fsa, on="fips", how="left")
sel = sel[sel.planted_ac.fillna(0) + sel.pp_ac.fillna(0) > 20000]
sel = sel.sort_values("pp_ac", ascending=False)
print(sel[["fips", "NAME", "STUSPS", "coverage", "pp_ac", "planted_ac", "pp_share"]].to_string(index=False, float_format="{:,.3f}".format))
print(len(sel), "counties; area km2", round(sel.geometry.area.sum() / 1e6))
print("total corn+soy PP acres", round(sel.pp_ac.sum()), " planted", round(sel.planted_ac.sum()))
sel[["fips", "NAME", "STUSPS", "coverage", "pp_ac", "planted_ac", "pp_share", "geometry"]].to_file(PROC / "study_counties.gpkg", driver="GPKG")
gpd.GeoDataFrame(geometry=[fp], crs=32614).to_file(PROC / "nisar_033A025_common_footprint.gpkg", driver="GPKG")
print("study bounds (UTM14N):", [round(v) for v in sel.total_bounds])
