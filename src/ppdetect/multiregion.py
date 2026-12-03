"""Shared loader for the multi-region (13-frame) tables, FSA county targets, and SMAP window features."""
from __future__ import annotations

import pathlib

import pandas as pd

from .fsa import load_county_crop

ROOT = pathlib.Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
SMAP_WIN = {"apr": ("20260401", "20260430"), "may1": ("20260501", "20260520"), "may2": ("20260521", "20260610"),
            "jun": ("20260611", "20260705"), "jul": ("20260706", "20260731")}


def load_tables(with_smap=True):
    T = pd.concat([pd.read_parquet(p) for p in sorted(PROC.glob("table_*.parquet"))])
    T = T[T.filter(like="L_hv_db").notna().any(axis=1)]
    fsa = load_county_crop(2026)
    cs = fsa[fsa.fips.isin(T.fips.unique()) & fsa.Crop.isin(["CORN", "SOYBEANS"])].groupby("fips")[
        ["Prevented Acres", "Planted Acres"]].sum()
    cs["f"] = cs["Prevented Acres"] / (cs["Prevented Acres"] + cs["Planted Acres"])
    T = T[T.fips.isin(cs.index)]
    if with_smap and (PROC / "smap_fields.parquet").exists():
        S = pd.read_parquet(PROC / "smap_fields.parquet")
        W = {}
        for v in ("sm_rootzone_pctl", "sm_rootzone", "sm_surface"):
            for w, (a, b) in SMAP_WIN.items():
                cols = [c for c in S.columns if c.startswith(v + "_2") and a <= c[-8:] <= b]
                W[f"smap_{v}_{w}"] = S[cols].mean(axis=1)
        T = T.join(pd.DataFrame(W))
    return T, cs
