"""Step 49: GeoJSON for the website's MapLibre maps (site/assets/map/).

  - counties.geojson: every county of North Dakota, South Dakota and Minnesota (Census 2024 cartographic boundaries,
    simplified 400 m with shared borders kept shared), longitude/latitude, with the same results as atlas.js:
    t26/f26/e26/frame = in the 2026 NISAR test / FSA share / NISAR estimate / NISAR frame,
    t19/f19/e19 = in the 2019 Sentinel-1 flood-year test / FSA share / radar estimate
  - frames.geojson: the 2026 test counties grouped by NISAR frame (the frame outlines drawn on the maps)
  - states.geojson: the three state outlines, as lines
Run after step 46 (it reads the results back out of site/assets/atlas.js, so the two can never disagree).
"""
import json
import pathlib

import geopandas as gpd
import shapely

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "site/assets/map"
OUT.mkdir(parents=True, exist_ok=True)
A = json.loads((ROOT / "site/assets/atlas.js").read_text().split("=", 1)[1].rstrip().rstrip(";"))
R = {c["fips"]: c for c in A["counties"]}

G = gpd.read_file(ROOT / "data/raw/census/cb_2024_us_county_500k.zip")
G["fips"] = G.STATEFP + G.COUNTYFP
G = G[G.STATEFP.isin(["38", "46", "27"])].to_crs(5070)
G["geometry"] = shapely.coverage_simplify(G.geometry.values, 400)


def props(f):
    c, o = R[f], {}
    a, b = c.get("n26"), c.get("s19")
    o.update(fips=f, name=c["name"], st=c["st"], t26=int(bool(a)), t19=int(bool(b)))
    o.update(f26=a["fsa"] if a else 0, e26=a["nisar"] if a else 0, frame=a["frame"] if a else "")
    o.update(f19=b["fsa"] if b else 0, e19=b["radar"] if b else 0)
    return o


P = gpd.GeoDataFrame([props(f) for f in G.fips], geometry=G.geometry.values, crs=5070)
fr = P[P.t26 == 1].dissolve("frame").reset_index()[["frame", "geometry"]]
stt = G.dissolve("STUSPS").reset_index()[["STUSPS", "geometry"]]
stt["geometry"] = stt.boundary
for name, df in (("counties", P), ("frames", fr), ("states", stt)):
    df = df.to_crs(4326)
    df["geometry"] = shapely.set_precision(df.geometry.values, 1e-5)
    df.to_file(OUT / f"{name}.geojson", driver="GeoJSON", COORDINATE_PRECISION=5)
    print(name, len(df), "features,", round((OUT / f"{name}.geojson").stat().st_size / 1e3), "kB")
print("bounds", [round(v, 3) for v in P.to_crs(4326).total_bounds])
