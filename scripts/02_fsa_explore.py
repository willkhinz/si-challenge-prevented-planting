"""Step 2: where did prevented planting (PP) happen in 2026? Ranks states and counties."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
import pandas as pd

from ppdetect.fsa import county_pp, load_county_crop

OUT = pathlib.Path(__file__).resolve().parents[1] / "outputs" / "tables"
OUT.mkdir(parents=True, exist_ok=True)
PROC = pathlib.Path(__file__).resolve().parents[1] / "data" / "processed"
PROC.mkdir(parents=True, exist_ok=True)

for year in (2026, 2019):
    allc = load_county_crop(year)
    nat = allc["Prevented Acres"].sum()
    print(f"\n=== {year}: national prevented acres (all crops) = {nat:,.0f}")
    by_state = allc.groupby("State")["Prevented Acres"].sum().sort_values(ascending=False)
    print(by_state.head(12).map("{:,.0f}".format).to_string())

    cs = county_pp(year)
    cs.to_csv(PROC / f"fsa_county_cornsoy_pp_{year}.csv", index=False)
    print(f"\n{year} corn+soy PP by state (top 10):")
    st = cs.groupby("State")[["pp_ac", "planted_ac"]].sum()
    st["pp_share"] = st.pp_ac / (st.pp_ac + st.planted_ac)
    print(st.sort_values("pp_ac", ascending=False).head(10).to_string(float_format="{:,.3f}".format))
    top = cs.sort_values("pp_ac", ascending=False).head(25)
    print(f"\n{year} top 25 counties, corn+soy PP acres:")
    print(top[["State", "County", "fips", "pp_ac", "planted_ac", "pp_share"]].to_string(index=False, float_format="{:,.3f}".format))
    top.to_csv(OUT / f"top_pp_counties_{year}.csv", index=False)

oh = county_pp(2026).query("State == 'Ohio'").sort_values("pp_ac", ascending=False)
oh.to_csv(OUT / "ohio_pp_2026.csv", index=False)
print("\nOhio 2026 counties by corn+soy PP:")
print(oh.head(20)[["County", "fips", "pp_ac", "planted_ac", "pp_share"]].to_string(index=False, float_format="{:,.3f}".format))
