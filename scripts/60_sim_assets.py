"""Step 60: the data behind the Simulation page (simulate.html; Will, Dec 15: "Build it as an interactive simulation linked on
the actual site that allows you to mess with the variables").

It reads what school_report/sim_school.py reads (the 12 counties' fields: July radar echo relative to the 10 km cell's median,
acres, and the Sentinel-2 photo label) and writes ONE file, site/assets/sim/data.js, which the page's script samples from in the
browser. Nothing is re-modelled here: the rule is step 9c's (T = 3 dB must give the published rule_share for every county, as
in sim_school.py), and the cell-to-cell offsets are the ones sim_school.py draws from.

    .venv/bin/python scripts/60_sim_assets.py
"""
import json
import pathlib
import sys

import geopandas as gpd
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ppdetect.features import load_radar_long, radar_features  # noqa: E402
from ppdetect.fsa import load_county_crop  # noqa: E402
from ppdetect.labels_v2 import cell_of  # noqa: E402

PROC, TAB = ROOT / "data/processed", ROOT / "outputs/tables"
OUT = ROOT / "site/assets/sim"
OUT.mkdir(parents=True, exist_ok=True)
ST = {"38": "ND", "46": "SD", "27": "MN"}

# ---- the 12-county field table, built exactly as school_report/sim_school.py (and step 9c) build it
fg = gpd.read_file(PROC / "fields.gpkg").to_crs(32614).set_index("field_id")
cen = pd.DataFrame({"x": fg.geometry.centroid.x, "y": fg.geometry.centroid.y})
fields = pd.DataFrame(fg.drop(columns="geometry"))
rot_ids = fields.index[fields.crop2025.isin([1, 5]) & fields.crop2024.isin([1, 5])]
cell = cell_of(cen)
radar = load_radar_long()
radar = radar[radar.field_id.isin(rot_ids)].join(cell, on="field_id")
radar["hv_db_rel"] = radar.hv_db - radar.groupby(["date", "cell"]).hv_db.transform("median")
jul = radar[(radar.date >= "2026-07-01") & (radar.date <= "2026-07-31")].groupby("field_id")
F = radar_features(radar.drop(columns=["hv_db_rel", "cell"]))[["n_px"]]
F["hvR_jul"], F["hv_jul"] = jul.hv_db_rel.mean(), jul.hv_db.mean()
F = F[F.n_px >= 20]
D = F.join(fields[["fips", "NAME", "acres"]]).join(cell)
D = D.join(pd.read_parquet(PROC / "field_predictions_v3.parquet")[["label"]])
D_all = D.copy()                      # the rule's denominator counts every scored field, also those without a July echo
D = D[D.hvR_jul.notna()].copy()

fsa = load_county_crop(2026)
cs = fsa[fsa.fips.isin(D.fips.unique()) & fsa.Crop.isin(["CORN", "SOYBEANS"])].groupby("fips")[["Prevented Acres", "Planted Acres"]].sum()
cs["base"] = cs.sum(axis=1)
cs["f"] = cs["Prevented Acres"] / cs.base
V = pd.read_csv(TAB / "county_validation_v3.csv", dtype={"fips": str}).set_index("fips")

# the published rule must come back exactly (same check as sim_school.py)
chk = D_all.assign(r=D.hvR_jul < -3).groupby("fips").apply(lambda g: (g.acres * g.r).sum() / g.acres.sum(), include_groups=False)
assert np.allclose(chk.reindex(V.index), V.rule_share, atol=1e-12), "rule not rebuilt exactly"

# cell-to-cell differences in the absolute echo (dB), the 381 real cells with >= 20 fields
call = D.groupby("cell").hv_jul.agg(["median", "size"])
call = call[call["size"] >= 20]
offs = (call["median"] - call["median"].median()).to_numpy()
n_cell = int(D.groupby("cell").size().median())

order = list(cs.sort_values("f", ascending=False).index)
idx = {f: i for i, f in enumerate(order)}
D = D.sort_values("fips", key=lambda s: s.map(idx), kind="stable")
counties = [{"fips": f, "name": str(D[D.fips == f].NAME.iloc[0]), "st": ST.get(f[:2], ""), "fsa": round(float(cs.f[f]), 5),
             "base": int(round(cs.base[f])), "fsaAcres": int(round(cs["Prevented Acres"][f])), "rule3": round(float(V.rule_share[f]), 5),
             "noEcho": int(round(D_all[(D_all.fips == f) & D_all.hvR_jul.isna()].acres.sum()))}
            for f in order]
data = {
    "counties": counties,
    "offs": [round(float(x), 2) for x in offs],
    "nCell": n_cell,
    "f": {"hv": [int(round(x * 1000)) for x in D.hvR_jul],       # thousandths of a dB below(-)/above(+) the field's own cell median
          "ac": [int(round(x)) for x in D.acres],                 # acres
          "cy": [idx[f] for f in D.fips],                         # county index into `counties`
          "u": [int(x == "unplanted") for x in D.label]},         # 1 = the photos showed it behind its neighbors
}
(OUT / "data.js").write_text("window.PP_SIM=" + json.dumps(data, separators=(",", ":")) + ";\n")
print("fields", len(D), "cells", len(offs), "fields/cell", n_cell, "bytes", (OUT / "data.js").stat().st_size)
