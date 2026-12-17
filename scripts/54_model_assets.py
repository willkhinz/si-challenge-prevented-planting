"""Step 54: data for the website's "Inside the model" chapter (Will, Dec 4: "talk about and visualize the model itself").

Rebuilds the field model exactly as step 9c does for one county, Dickey County ND (fips 38021): trained on the other
11 counties, so it is the model which made every Dickey number on the site (opening map, radar/answer wipe). Checks
that it reproduces step 9c's saved Dickey probabilities, then exports:

  - the model's design: number of inputs, trees, questions per tree, training fields and examples
  - how much each input is used, in step 9c's final model (all 12 counties, data/processed/xgb_radar_v3.json): each
    input's share of the total gain (how much its questions improved the model), grouped as per-pass leaf / soil echo,
    raw and compared with the neighbors, and the season summaries
  - three real Dickey fields (clearly unplanted, planted on time, and a hard one near 50%): their echo compared with the
    neighbors on every pass, their path through the first of the 400 trees, and their chance after 1, 2, ... 400 trees

Writes site/assets/model.js (window.PP_MODEL) and outputs/tables/model_design.json (numbers for the fact sheet).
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

PROC, TAB, OUT = ROOT / "data/processed", ROOT / "outputs/tables", ROOT / "site/assets"
HELD = "38021"   # Dickey County, ND

# ---------------------------------------------------------------- the same inputs as step 9c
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
print(f"Dickey fields {len(te):,}; max difference from step 9c's saved probabilities: {diff:.2e}")
assert diff < 1e-4, "the rebuilt model does not match step 9c"
share = float((te.acres * p).sum() / te.acres.sum())
print(f"Dickey estimate {share:.4f} (step 9c county_validation_v3: pred_share_prob)")

B = m.get_booster()
cfg = json.loads(B.save_config())
base = float(str(cfg["learner"]["learner_model_param"]["base_score"]).strip("[]"))   # the starting chance before any tree
T = B.trees_to_dataframe()
n_trees = int(T.Tree.nunique())
depth, rate = int(m.get_params()["max_depth"]), float(m.get_params()["learning_rate"])

# ---------------------------------------------------------------- plain names for the 107 inputs
MON = {"01": "Jan", "02": "Feb", "03": "Mar", "04": "Apr", "05": "May", "06": "Jun", "07": "Jul", "08": "Aug", "09": "Sep", "10": "Oct"}
WIN = {"spring": "Apr–May", "june": "June", "jul": "July", "aug": "August", "sep": "September"}
day = lambda mmdd: f"{MON[mmdd[:2]]} {int(mmdd[2:])}"


def describe(c):
    """(family, date or window, plain name). Families: per-pass leaf/soil echo, raw or vs neighbors; summaries."""
    if c[:4] in ("hvR_", "hhR_"):
        kind = "Leaf echo" if c[1] == "v" else "Soil echo"
        k = c[4:]
        if k.isdigit():
            return ("leafR" if c[1] == "v" else "soilR"), day(k), f"{kind} vs neighbors, {day(k)}"
        return "summaryR", WIN[k], f"{kind} vs neighbors, {WIN[k]} average"
    if c[:3] in ("hv_", "hh_") and c[3:].isdigit():
        kind = "Leaf echo" if c[1] == "v" else "Soil echo"
        return ("leaf" if c[1] == "v" else "soil"), day(c[3:]), f"{kind}, {day(c[3:])}"
    names = {"hv_db": "Leaf echo", "hh_db": "Soil echo", "hhhv_db": "Soil minus leaf echo", "hh_min": "Lowest soil echo"}
    for k, v in names.items():
        for w, wn in WIN.items():
            if c == f"{k}_{w}":
                return "summary", wn, f"{v}, {wn} average" if k != "hh_min" else f"{v}, {wn}"
    other = {"hv_peak_jul_sep": "Highest leaf echo, Jul–Sep", "hv_growth": "Leaf-echo growth, spring to summer",
             "hv_temporal_sd": "How much the leaf echo changes", "hh_temporal_sd": "How much the soil echo changes",
             "speckle_sd_mean": "Speckle inside the field"}
    return "summary", "", other[c]


FINAL = xgb.Booster()
FINAL.load_model(str(PROC / "xgb_radar_v3.json"))   # step 9c's final model, trained on all 12 counties: what the fact sheet describes
gain = pd.Series(FINAL.get_score(importance_type="total_gain")).reindex(cols).fillna(0)
gshare = gain / gain.sum()
dates = sorted({c[3:] for c in cols if c[:3] == "hv_" and c[3:].isdigit()})
fam_of = {c: describe(c) for c in cols}
grid = {f: [round(float(gshare.get(pre + d, 0)), 4) for d in dates]
        for f, pre in (("leafR", "hvR_"), ("soilR", "hhR_"), ("leaf", "hv_"), ("soil", "hh_"))}
fam_share = {f: round(float(gshare[[c for c in cols if fam_of[c][0] == f]].sum()), 4) for f in ("leafR", "soilR", "leaf", "soil", "summaryR", "summary")}
top = [{"name": fam_of[c][2], "share": round(float(gshare[c]), 4)} for c in gshare.sort_values(ascending=False).index[:8]]
neighbors_share = round(fam_share["leafR"] + fam_share["soilR"] + fam_share["summaryR"], 4)
print("top inputs:", [(t["name"], t["share"]) for t in top[:5]], "| compared with neighbors:", neighbors_share)

# ---------------------------------------------------------------- three real Dickey fields
full = te[cols].notna().sum(axis=1) >= len(cols) - 2      # nearly every input present
c = te[full].assign(p=p[full])
c = c[c.acres.between(60, 200)]
pick = {
    "unplanted": c[(c.label == "unplanted")].sort_values("p", ascending=False).index[0],
    # a typical planted field: low chance, and its echo stays close to its neighbors' all season
    "planted": c[(c.label == "planted") & (c.p < .03)].assign(
        d=lambda d: d[[f"hvR_{x}" for x in sorted({k[4:] for k in cols if k[:4] == "hvR_" and k[4:].isdigit()})]].abs().mean(axis=1)
    ).sort_values("d").index[0],
    "hard": c.assign(d=lambda d: (d.p - .5).abs()).sort_values("d").index[0],
}
TITLE = {"unplanted": "Likely never planted", "planted": "Planted on time", "hard": "A hard one"}
dm = xgb.DMatrix(te.loc[list(pick.values()), cols])
curve = np.array([B.predict(dm, iteration_range=(0, k)) for k in range(1, n_trees + 1)])   # (400, 3) chance after k trees
keep = sorted(set(list(range(1, 21)) + list(range(20, n_trees + 1, 5)) + [n_trees]))         # thin the line, keep the start


def path(row, tree=0):
    """The questions tree `tree` asks this field, the answers, and what the last box adds to the score."""
    t = T[T.Tree == tree].set_index("ID")
    node, steps = f"{tree}-0", []
    while t.loc[node, "Feature"] != "Leaf":
        n = t.loc[node]
        v = row[n.Feature]
        if pd.isna(v):
            nxt, ans = n.Missing, "no data"
        else:
            nxt, ans = (n.Yes, "yes") if v < n.Split else (n.No, "no")
        steps.append({"q": fam_of[n.Feature][2], "fam": fam_of[n.Feature][0], "lt": round(float(n.Split), 2),
                      "v": None if pd.isna(v) else round(float(v), 2), "a": ans})
        node = nxt
    return steps, round(float(t.loc[node, "Gain"]), 4)   # for a leaf, Gain holds the leaf value


ex = []
for k, (key, fid) in enumerate(pick.items()):
    row = te.loc[fid]
    steps, leaf = path(row)
    ex.append({"key": key, "title": TITLE[key], "acres": round(float(row.acres)), "label": row.label if isinstance(row.label, str) else None,
               "p": round(float(p[fid]), 4),
               "leafR": [None if pd.isna(row.get("hvR_" + d)) else round(float(row["hvR_" + d]), 2) for d in dates],
               "soilR": [None if pd.isna(row.get("hhR_" + d)) else round(float(row["hhR_" + d]), 2) for d in dates],
               "path": steps, "leaf": leaf,
               "curve": [[i, round(float(curve[i - 1, k]), 4)] for i in keep]})
    print(f"{key:9s} field {fid}: {row.acres:.0f} ac, label {row.label}, p {p[fid]:.3f}, tree-1 path {len(steps)} questions")

DATES = [f"2026-{d[:2]}-{d[2:]}" for d in dates]
M = {"trees": n_trees, "depth": depth, "inputs": len(cols), "rate": rate,
     "train_fields": int(len(tr)), "train_unplanted": int(tr.y.sum()), "counties_trained": int(tr.fips.nunique()),
     "held": "Dickey County, ND", "held_fields": int(len(te)), "held_share": round(share, 4), "base": round(base, 4),
     "dates": DATES, "grid": grid, "fam_share": fam_share, "neighbors_share": neighbors_share, "top": top, "examples": ex,
     "check_max_diff": diff}
(OUT / "model.js").write_text("window.PP_MODEL = " + json.dumps(M, separators=(",", ":")) + ";\n")

# ---------------------------------------------------------------- the 3D view (Will, Dec 4: "a fully immersive 3D graph ... of the model")
# every Dickey field as a dot: placed on the floor by the model's two strongest clues (leaf echo vs neighbors on May 23
# across, Jul 22 in depth), raised by the held-out model's chance, coloured by the camera label. Integers keep the file
# small: x, z in tenths of a dB, p in thousandths, acres whole.
X3, Z3 = "hvR_0523", "hvR_0722"
P3 = te[[X3, Z3, "acres", "label"]].assign(p=p).dropna(subset=[X3, Z3])
lab = P3.label.map({"unplanted": 1, "planted": 0}).fillna(-1).astype(int)
ex = M["examples"][0]; ex_id = pick["unplanted"]
axis = {X3: "x", Z3: "z"}
_, _ = path(te.loc[ex_id])
steps3 = []
t0 = T[T.Tree == 0].set_index("ID"); node = "0-0"
while t0.loc[node, "Feature"] != "Leaf":
    n = t0.loc[node]; v = te.loc[ex_id, n.Feature]
    nxt, ans = ((n.Missing, "no data") if pd.isna(v) else ((n.Yes, "yes") if v < n.Split else (n.No, "no")))
    steps3.append({"f": axis.get(n.Feature), "t": round(float(n.Split), 2), "a": ans, "q": fam_of[n.Feature][2]})
    node = nxt
hi = P3.p > .5
M3 = {"n": int(len(P3)), "xs": 100, "x": [int(round(v * 100)) for v in P3[X3]], "z": [int(round(v * 100)) for v in P3[Z3]],   # hundredths of a dB (tenths drew a lattice)
      "p": [int(round(v * 1000)) for v in P3.p], "a": [int(round(v)) for v in P3.acres], "l": lab.tolist(),
      "ex": {"i": int(P3.index.get_loc(ex_id)), "steps": steps3},
      "hi": int(hi.sum()), "hi_unpl": int((hi & (lab == 1)).sum()), "hi_lab": int((hi & (lab >= 0)).sum()),
      "unpl": int((lab == 1).sum()), "unpl_hi": int(((lab == 1) & hi).sum()),
      "q": {k: [round(float(P3[c].quantile(q)), 2) for q in (.01, .5, .99)] for k, c in (("x", X3), ("z", Z3))}}
(OUT / "model3d.js").write_text("window.PP_MODEL3D = " + json.dumps(M3, separators=(",", ":")) + ";\n")
print(f"3D view: {M3['n']:,} fields (dropped {len(te) - M3['n']} without both passes); above 50%: {M3['hi']} fields, "
      f"{M3['hi_unpl']} of them on the camera's unplanted list ({M3['hi_lab']} with any label); unplanted examples {M3['unpl']}, "
      f"{M3['unpl_hi']} above 50%; x range {M3['q']['x']}, z range {M3['q']['z']}; tree-1 steps {[(s['f'], s['t'], s['a']) for s in steps3]}")
json.dump({k: v for k, v in M.items() if k not in ("examples", "grid", "dates")}, open(TAB / "model_design.json", "w"), indent=2)
print("wrote site/assets/model.js", round((OUT / "model.js").stat().st_size / 1024, 1), "KB and outputs/tables/model_design.json")
