"""Step 16: plan the expanded study area.

For every NISAR GCOV track/frame over ND, SD, and western MN with >= 7 dates from mid-June to Sep 30
(covering late June/early July, late July, and August), find counties fully inside
the common footprint. Assign each county to the frame with the most dates. Keep counties with
>= 50k acres of corn+soy (planted + PP). Report the new counties and their FSA PP share.
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd
import pandas as pd

from ppdetect.fsa import county_pp
from ppdetect.nisar_search import search_gcov

PROC = ROOT / "data" / "processed"
inv = search_gcov((-104.1, 43.0, -95.3, 49.0), "2026-03-01T00:00:00Z", "2026-10-31T23:59:59Z")
inv = gpd.GeoDataFrame(inv, geometry="footprint", crs=4326)
inv.to_file(PROC / "nisar_gcov_ndsdmn_2026.gpkg", driver="GPKG")
print(len(inv), "granules")

counties = gpd.read_file(f"zip://{ROOT}/data/raw/census/cb_2024_us_county_500k.zip")
counties = counties[counties.STATEFP.isin(["38", "46", "27"])].to_crs(32614)
counties["fips"] = counties.STATEFP + counties.COUNTYFP
fsa = county_pp(2026)
counties = counties.merge(fsa[["fips", "pp_ac", "planted_ac", "pp_share"]], on="fips", how="left")
counties = counties[(counties.pp_ac.fillna(0) + counties.planted_ac.fillna(0)) >= 50000]

season = inv[(inv.date >= "2026-04-01") & (inv.date <= "2026-09-30")]
rows = []
for (t, d, f), g in season.groupby(["track", "dir", "frame"]):
    g = g.drop_duplicates("date")
    has = lambda a, b: ((g.date >= a) & (g.date <= b)).any()
    gs = g[(g.date >= "2026-06-15")]
    # late-June start is enough for end-of-season mapping (tested: county r 0.88-0.89 using Jul+ only)
    if len(gs) < 7 or not (has("2026-06-15", "2026-07-15") and has("2026-07-16", "2026-08-10") and has("2026-08-11", "2026-09-10")):
        continue
    fp = g.to_crs(32614).geometry.iloc[0]
    for geom in g.to_crs(32614).geometry.iloc[1:]:
        fp = fp.intersection(geom)
    fp = fp.buffer(-2000)
    cov = counties.geometry.intersection(fp).area / counties.geometry.area
    for fips in counties.fips[cov >= 0.98]:
        rows.append({"fips": fips, "track": t, "dir": d, "frame": f, "n_dates": len(g)})
cand = pd.DataFrame(rows)
best = cand.sort_values("n_dates", ascending=False).drop_duplicates("fips")
done = set(gpd.read_file(PROC / "study_counties.gpkg").fips)
best["already"] = best.fips.isin(done)
best = best.merge(counties[["fips", "NAME", "STUSPS", "pp_ac", "planted_ac", "pp_share"]], on="fips")
print(best.groupby(["track", "dir", "frame", "n_dates"]).agg(n=("fips", "size"), new=("already", lambda s: (~s).sum()),
      pp=("pp_ac", "sum")).sort_values("new", ascending=False).to_string())
best.to_csv(PROC / "expansion_candidates.csv", index=False)
new = best[~best.already]
print(f"\n{len(new)} new counties, corn+soy PP {new.pp_ac.sum():,.0f} ac; PP share range {new.pp_share.min():.3f}-{new.pp_share.max():.3f}")
print(new.sort_values("pp_ac", ascending=False).head(40)[["NAME", "STUSPS", "track", "dir", "frame", "n_dates", "pp_ac", "pp_share"]].to_string(index=False))
