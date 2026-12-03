"""Step 3: inventory NISAR GCOV granules over the James River valley study region (2026).

Saves a table of granules and a map of the best repeat tracks over the FSA counties.
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd
import pandas as pd

from ppdetect.nisar_search import search_gcov

BBOX = (-99.8, 45.4, -97.0, 47.8)  # James River valley, NE South Dakota + SE North Dakota
df = search_gcov(BBOX, "2026-03-01T00:00:00Z", "2026-10-31T23:59:59Z")
gdf = gpd.GeoDataFrame(df, geometry="footprint", crs="EPSG:4326")
out = ROOT / "data" / "processed"
out.mkdir(parents=True, exist_ok=True)
gdf.to_file(out / "nisar_gcov_james_2026.gpkg", driver="GPKG")
print(len(gdf), "granules; size MB median", gdf.size_mb.median(), "total GB", round(gdf.size_mb.sum() / 1024, 1))
print(gdf.groupby(["mode", "pol"]).size())

summary = (
    gdf.groupby(["track", "dir", "frame"])
    .agg(n=("granule", "size"), first=("date", "min"), last=("date", "max"), size_mb=("size_mb", "median"))
    .sort_values("n", ascending=False)
)
print(summary.head(15).to_string())
summary.to_csv(ROOT / "outputs" / "tables" / "nisar_tracks_james_2026.csv")

for (t, d, f), g in gdf.groupby(["track", "dir", "frame"]):
    if len(g) >= 15:
        print(f"\ntrack {t}{d} frame {f}: dates", ", ".join(g.date.dt.strftime("%m-%d")))
        print("  footprint bounds", [round(v, 2) for v in g.geometry.iloc[0].bounds])
