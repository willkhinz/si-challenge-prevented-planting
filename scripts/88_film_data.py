"""Step 88: the numbers behind the demo video's Blender film (scripts/film_scene/), so every tree, leaf and field in it
is the real model's.

Rebuilds Dickey County's field model exactly as step 54 does (trained on the other 11 counties; checked against step
9c's saved probabilities), then writes data/interim/arbiter_video_v2/film_data.json:

  - dates: the 18 NISAR passes
  - inputs: the 107 inputs, each with its family and its share of what step 9c's final model learned (the site's
    "Inside the model" shares; leafR + soilR + summaryR = the 70% from comparisons with neighbors)
  - trees: the real shape of all 400 trees (every question node and leaf, with the leaf values)
  - examples: the site's three Dickey fields (same picks as step 54): echo vs neighbors on every pass, the leaf each
    lands in for every one of the 400 trees, their path through tree 1, and their chance after 1..400 trees
  - dickey: every Dickey field's chance and acres; their acre-weighted average is the county estimate (8.4%)

    uv run python scripts/88_film_data.py
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd
import numpy as np
import pandas as pd
import xgboost as xgb

from ppdetect.features import load_radar_long, load_s2_long, radar_features
from ppdetect.labels_v2 import cell_of, labels_v2
from ppdetect.models import xgb_model

PROC = ROOT / "data/processed"
OUT = ROOT / "data/interim/arbiter_video_v2"
OUT.mkdir(parents=True, exist_ok=True)
HELD = "38021"   # Dickey County, ND

# ---------------------------------------------------------------- the same inputs and model as steps 9c and 54
fg = gpd.read_file(PROC / "fields.gpkg").to_crs(32614).set_index("field_id")
cen = pd.DataFrame({"x": fg.geometry.centroid.x, "y": fg.geometry.centroid.y})
fields = pd.DataFrame(fg.drop(columns="geometry"))
rot_ids = fields.index[fields.crop2025.isin([1, 5]) & fields.crop2024.isin([1, 5])]
cell = cell_of(cen)
s2 = load_s2_long()
lab = labels_v2(s2[s2.clear], cell, rot_ids)
radar = load_radar_long()
radar = radar[radar.field_id.isin(rot_ids)].join(cell, on="field_id")
for col in ("hv_db", "hh_db"):
    radar[col + "_rel"] = radar[col] - radar.groupby(["date", "cell"])[col].transform("median")


def rel_feats(long):
    F = radar_features(long.drop(columns=["hv_db_rel", "hh_db_rel", "cell"]), cutoff=None)
    W = {"spring": ("2026-04-01", "2026-05-31"), "june": ("2026-06-01", "2026-06-30"), "jul": ("2026-07-01", "2026-07-31"),
         "aug": ("2026-08-01", "2026-08-31"), "sep": ("2026-09-01", "2026-09-30")}
    for name, (a, b) in W.items():
        m = (long.date >= a) & (long.date <= b)
        if m.any():
            g = long[m].groupby("field_id")
            F[f"hvR_{name}"] = g.hv_db_rel.mean()
            F[f"hhR_{name}"] = g.hh_db_rel.mean()
    for v in ("hv_db_rel", "hh_db_rel"):
        wide = long.pivot_table(index="field_id", columns="date", values=v)
        wide.columns = [f"{v[:2]}R_{c:%m%d}" for c in wide.columns]
        F = F.join(wide)
    return F


F = rel_feats(radar)
F = F[F.n_px >= 20]
cols = [c for c in F.columns if c != "n_px"]
D = F.join(fields[["fips", "NAME", "acres"]]).join(lab)
L = D[D.rel_jun30.notna() & D.rel_jul.notna()].copy()
L["y"] = (L.label == "unplanted").astype(int)
tr = L[L.fips != HELD]
m = xgb_model(scale_pos_weight=1.0)
m.fit(tr[cols], tr.y)
te = D[D.fips == HELD]
p = pd.Series(m.predict_proba(te[cols])[:, 1], index=te.index)
saved = pd.read_parquet(PROC / "field_predictions_v3.parquet").loc[te.index, "p_unplanted_loco"]
diff = float((p - saved).abs().max())
assert diff < 1e-4, f"the rebuilt model does not match step 9c ({diff})"
share = float((te.acres * p).sum() / te.acres.sum())
print(f"Dickey: {len(te):,} fields, rebuilt model matches step 9c (max diff {diff:.1e}), estimate {share:.4f}")

B = m.get_booster()
T = B.trees_to_dataframe()
n_trees = int(T.Tree.nunique())

# ---------------------------------------------------------------- plain names (step 54's)
MON = {"01": "Jan", "02": "Feb", "03": "Mar", "04": "Apr", "05": "May", "06": "Jun", "07": "Jul", "08": "Aug", "09": "Sep", "10": "Oct"}
WIN = {"spring": "Apr–May", "june": "June", "jul": "July", "aug": "August", "sep": "September"}
day = lambda mmdd: f"{MON[mmdd[:2]]} {int(mmdd[2:])}"


def describe(c):
    if c[:4] in ("hvR_", "hhR_"):
        kind = "Leaf echo" if c[1] == "v" else "Soil echo"
        k = c[4:]
        if k.isdigit():
            return ("leafR" if c[1] == "v" else "soilR"), f"{kind} vs neighbors, {day(k)}"
        return "summaryR", f"{kind} vs neighbors, {WIN[k]} average"
    if c[:3] in ("hv_", "hh_") and c[3:].isdigit():
        kind = "Leaf echo" if c[1] == "v" else "Soil echo"
        return ("leaf" if c[1] == "v" else "soil"), f"{kind}, {day(c[3:])}"
    names = {"hv_db": "Leaf echo", "hh_db": "Soil echo", "hhhv_db": "Soil minus leaf echo", "hh_min": "Lowest soil echo"}
    for k, v in names.items():
        for w, wn in WIN.items():
            if c == f"{k}_{w}":
                return "summary", f"{v}, {wn} average" if k != "hh_min" else f"{v}, {wn}"
    other = {"hv_peak_jul_sep": "Highest leaf echo, Jul–Sep", "hv_growth": "Leaf-echo growth, spring to summer",
             "hv_temporal_sd": "How much the leaf echo changes", "hh_temporal_sd": "How much the soil echo changes",
             "speckle_sd_mean": "Speckle inside the field"}
    return "summary", other[c]


fam_of = {c: describe(c) for c in cols}
FINAL = xgb.Booster()
FINAL.load_model(str(PROC / "xgb_radar_v3.json"))   # step 9c's final model: where the site's input shares come from
gain = pd.Series(FINAL.get_score(importance_type="total_gain")).reindex(cols).fillna(0)
gshare = gain / gain.sum()
nb = float(gshare[[c for c in cols if fam_of[c][0] in ("leafR", "soilR", "summaryR")]].sum())
print(f"inputs {len(cols)}, share from comparisons with neighbors {nb:.4f}")
inputs = [{"name": fam_of[c][1], "fam": fam_of[c][0], "share": round(float(gshare[c]), 5)} for c in cols]

# ---------------------------------------------------------------- the 400 trees, node by node
num = lambda s: int(str(s).split("-")[1])
trees = []
for k, t in T.groupby("Tree", sort=True):
    nodes = {}
    for r in t.itertuples():
        i = num(r.ID)
        if r.Feature == "Leaf":
            nodes[i] = {"v": round(float(r.Gain), 5)}
        else:
            nodes[i] = {"q": fam_of[r.Feature][1], "fam": fam_of[r.Feature][0], "lt": round(float(r.Split), 3),
                        "y": num(r.Yes), "n": num(r.No), "m": num(r.Missing)}
    trees.append(nodes)
leaves = [sum(1 for v in t.values() if "v" in v) for t in trees]
print(f"trees {len(trees)}: leaves per tree min {min(leaves)}, max {max(leaves)}, total {sum(leaves)}")

# ---------------------------------------------------------------- the site's three example fields (step 54's picks)
full = te[cols].notna().sum(axis=1) >= len(cols) - 2
c = te[full].assign(p=p[full])
c = c[c.acres.between(60, 200)]
dates = sorted({c_[3:] for c_ in cols if c_[:3] == "hv_" and c_[3:].isdigit()})
pick = {
    "unplanted": c[(c.label == "unplanted")].sort_values("p", ascending=False).index[0],
    "planted": c[(c.label == "planted") & (c.p < .03)].assign(
        d=lambda d: d[[f"hvR_{x}" for x in dates]].abs().mean(axis=1)).sort_values("d").index[0],
    "hard": c.assign(d=lambda d: (d.p - .5).abs()).sort_values("d").index[0],
}
TITLE = {"unplanted": "Likely never planted", "planted": "Planted on time", "hard": "A hard one"}
dm = xgb.DMatrix(te.loc[list(pick.values()), cols])
leaf_ids = B.predict(dm, pred_leaf=True).astype(int)                       # (3, 400): the leaf each field lands in
curve = np.array([B.predict(dm, iteration_range=(0, k)) for k in range(1, n_trees + 1)])   # (400, 3)


def path(row, tree=0):
    t = trees[tree]
    node, ids, steps = 0, [0], []
    while "v" not in t[node]:
        n = t[node]
        col = [c_ for c_ in cols if fam_of[c_][1] == n["q"]][0]
        v = row[col]
        if pd.isna(v):
            nxt, ans = n["m"], "no data"
        else:
            nxt, ans = (n["y"], "yes") if v < n["lt"] else (n["n"], "no")
        steps.append({"q": n["q"], "lt": n["lt"], "v": None if pd.isna(v) else round(float(v), 2), "a": ans})
        node = nxt
        ids.append(node)
    return ids, steps, t[node]["v"]


examples = []
for k, (key, fid) in enumerate(pick.items()):
    row = te.loc[fid]
    ids, steps, leafv = path(row)
    assert ids[-1] == leaf_ids[k, 0], "tree-1 path disagrees with xgboost"
    examples.append({"key": key, "title": TITLE[key], "acres": round(float(row.acres)), "p": round(float(p[fid]), 4),
                     "leafR": [None if pd.isna(row.get("hvR_" + d)) else round(float(row["hvR_" + d]), 2) for d in dates],
                     "soilR": [None if pd.isna(row.get("hhR_" + d)) else round(float(row["hhR_" + d]), 2) for d in dates],
                     "path1": ids, "steps1": steps, "leaf1": leafv, "leaves": leaf_ids[k].tolist(),
                     "curve": [round(float(x), 4) for x in curve[:, k]]})
    print(f"{key:9s}: {row.acres:.0f} ac, p {p[fid]:.4f}, tree-1 path {ids} leaf {leafv:+.4f}, after 400 trees {curve[-1, k]:.4f}")

cfg = json.loads(B.save_config())
base = float(str(cfg["learner"]["learner_model_param"]["base_score"]).strip("[]"))
out = {"dates": [f"2026-{d[:2]}-{d[2:]}" for d in dates], "base": round(base, 4), "inputs": inputs,
       "neighbors_share": round(nb, 4), "trees": trees, "examples": examples,
       "dickey": {"p": [round(float(x), 4) for x in p.values], "acres": [round(float(x), 1) for x in te.acres.values],
                  "share": round(share, 4)}}
(OUT / "film_data.json").write_text(json.dumps(out, separators=(",", ":")))
print("wrote", OUT / "film_data.json", f"{(OUT / 'film_data.json').stat().st_size / 1e6:.1f} MB")
