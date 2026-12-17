"""Step 61: the data for the simulation page's card 4, the diagram of how the model is built (Will, Dec 16: "a clean diagram
showing the links between the model's parts ... features, split thresholds, branches and leaf values, plus feature importance").

Reads step 9c's final model (data/processed/xgb_radar_v3.json, trained on all 12 counties; it is only READ, never retrained or
changed) and writes site/assets/sim/tree.js (window.PP_TREE):
  - the first 3 levels of tree 1 of 400 in full (7 questions: input, threshold, branches), and for each of the 8 subtrees below
    them the real leaf values, in order (the tree is 5 levels deep, 55 boxes, 28 leaves)
  - how much each input is used by the whole model: its share of the total gain, top 8 and the rest
  - the starting score and the objective, to say how the 400 leaf values turn into a chance
Plain input names come from step 54's own describe(), so the page uses the same words as the model page.
"""
import json
import math
import pathlib
import re

import xgboost as xgb

ROOT = pathlib.Path(__file__).resolve().parents[1]
src = (ROOT / "scripts/54_model_assets.py").read_text()
ns = {}
exec(src[src.index("MON = {"):src.index("FINAL = xgb.Booster()")], ns)   # step 54's naming code, unchanged
describe = ns["describe"]

B = xgb.Booster()
B.load_model(str(ROOT / "data/processed/xgb_radar_v3.json"))
cfg = json.loads(B.save_config())
base = float(str(cfg["learner"]["learner_model_param"]["base_score"]).strip("[]"))
objective = cfg["learner"]["objective"]["name"]
T = B.trees_to_dataframe()
n_trees = int(T.Tree.nunique())
t0 = T[T.Tree == 0].set_index("ID")
cols = list(B.feature_names)
unit = lambda f: "" if re.search(r"sd|growth|speckle", f) else "dB"


def node(i, lvl):
    r = t0.loc[i]
    return {"id": i, "lvl": lvl, "f": r.Feature, "name": describe(r.Feature)[2], "t": round(float(r.Split), 2), "unit": unit(r.Feature),
            "gain": round(float(r.Gain), 1), "cover": round(float(r.Cover), 1), "yes": r.Yes, "no": r.No}


def leaves_below(i):
    r = t0.loc[i]
    if r.Feature == "Leaf":
        return [round(float(r.Gain), 3)], 0
    a, sa = leaves_below(r.Yes); b, sb = leaves_below(r.No)
    return a + b, 1 + sa + sb


nodes, stubs, frontier = [], [], ["0-0"]
for lvl in range(3):
    nxt = []
    for i in frontier:
        nodes.append(node(i, lvl)); nxt += [t0.loc[i].Yes, t0.loc[i].No]
    frontier = nxt
for k, i in enumerate(frontier):
    leaves, splits = leaves_below(i)
    stubs.append({"id": i, "parent": [n["id"] for n in nodes if n["lvl"] == 2][k // 2], "side": "yes" if k % 2 == 0 else "no",
                  "leaves": leaves, "splits": splits, "cover": round(float(t0.loc[i].Cover), 1)})

gain = B.get_score(importance_type="total_gain")
tot = sum(gain.values())
rank = sorted(gain.items(), key=lambda kv: -kv[1])
imp = [{"f": f, "name": describe(f)[2], "share": round(g / tot, 4)} for f, g in rank[:8]]
other_n = len(cols) - 8
out = {"trees": n_trees, "inputs": len(cols), "depth": 5, "base": round(base, 4), "objective": objective,
       "tree1": {"boxes": int(len(t0)), "leaves": int((t0.Feature == "Leaf").sum())},
       "importance": imp, "other_share": round(1 - sum(i["share"] for i in imp), 4), "other_n": other_n,
       "nodes": nodes, "stubs": stubs}
dest = ROOT / "site/assets/sim/tree.js"
dest.write_text("window.PP_TREE = " + json.dumps(out, separators=(",", ":")) + ";\n")
print(f"wrote {dest.relative_to(ROOT)}: {len(nodes)} questions, {len(stubs)} subtrees, {sum(len(s['leaves']) for s in stubs)} leaves, "
      f"top input {imp[0]['name']} {imp[0]['share']:.1%}, base {base:.4f}, {objective}")
for n in nodes: print(n["lvl"], n["id"], n["f"], "|", n["name"], n["t"], n["unit"])
for s in stubs: print(s["id"], s["parent"], s["side"], len(s["leaves"]), s["splits"], s["leaves"][:4])
