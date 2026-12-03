"""Load FSA county crop-acreage spreadsheets into tidy tables."""
from __future__ import annotations

import pathlib

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
FSA_FILES = {
    2026: ROOT / "data/raw/fsa/fsa_2026_nov10/2026_fsa_acres_web_110526.xlsx",
    2019: ROOT / "data/raw/fsa/fsa_2019_jan2020/2019_fsa_acres_web_010220.xlsx",
}
for _y in range(2015, 2026):  # final (January) releases downloaded by step 01
    _f = sorted((ROOT / f"data/raw/fsa/fsa_{_y}_final").glob("*.xls*"))
    if _y not in FSA_FILES and _f:
        FSA_FILES[_y] = _f[0]

NUM_COLS = ["Planted Acres", "Volunteer Acres", "Failed Acres", "Prevented Acres", "Not Planted Acres"]


def load_county_crop(year: int) -> pd.DataFrame:
    """One row per county x crop x type x use x irrigation, as published by FSA."""
    f = FSA_FILES[year]
    raw = pd.read_excel(f, sheet_name="county_data", header=None, dtype=str)
    # header row is the first row whose first cell is "State Code"
    hdr = raw.index[raw.iloc[:, 0].str.strip().eq("State Code")][0]
    df = raw.iloc[hdr + 1 :].copy()
    df.columns = [str(c).strip() for c in raw.iloc[hdr]]
    df = df.dropna(subset=["State Code"])
    for c in NUM_COLS:
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
    df["fips"] = df["State Code"].str.zfill(2) + df["County Code"].str.zfill(3)
    df["Crop"] = df["Crop"].str.strip().str.upper()
    df["year"] = year
    return df


def county_pp(year: int, crops=("CORN", "SOYBEANS")) -> pd.DataFrame:
    """County totals of planted and prevented acres for the chosen crops."""
    df = load_county_crop(year)
    sub = df[df["Crop"].isin(crops)]
    g = (
        sub.groupby(["fips", "State", "County"], as_index=False)[["Planted Acres", "Prevented Acres", "Failed Acres"]]
        .sum()
        .rename(columns={"Planted Acres": "planted_ac", "Prevented Acres": "pp_ac", "Failed Acres": "failed_ac"})
    )
    g["pp_share"] = g["pp_ac"] / (g["planted_ac"] + g["pp_ac"]).where(lambda s: s > 0)
    g["year"] = year
    return g
