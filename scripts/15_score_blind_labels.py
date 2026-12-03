"""Step 15: score the human blind labels against (a) the optical reference labels and (b) the radar model.

usage: uv run python scripts/15_score_blind_labels.py path/to/blind_labels.json

Because the sample was stratified by model score, every estimate is re-weighted by
(stratum size / number sampled) so it represents all corn/soy rotation fields.
'unsure' answers are reported but excluded from accuracy numbers.
"""
import json
import pathlib
import sys

import numpy as np
import pandas as pd
from sklearn.metrics import cohen_kappa_score

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
OUT = ROOT / "outputs" / "labeling"
TAB = ROOT / "outputs" / "tables"

labs = json.load(open(sys.argv[1]))
h = pd.DataFrame([{"field_id": v["field_id"], "human": v["label"]} for v in labs.values()])
sample = pd.read_csv(OUT / "sample.csv")
pred = pd.read_parquet(PROC / "field_predictions_v3.parquet")
df = sample.merge(h, on="field_id", how="left").set_index("field_id").join(pred[["p_unplanted_loco", "label"]])
df["w"] = df.stratum_size / df.n_sampled
print("answered:", df.human.notna().sum(), "of", len(df), "| unsure:", (df.human == "unsure").sum())

d = df[df.human.isin(["planted", "not_planted"])].copy()
d["y_h"] = (d.human == "not_planted").astype(int)
d["y_model"] = (d.p_unplanted_loco >= 0.5).astype(int)
d["y_opt"] = (d.label == "unplanted").astype(int)


def wstats(y, yhat, w):
    tp = (w * (y == 1) * (yhat == 1)).sum()
    fp = (w * (y == 0) * (yhat == 1)).sum()
    fn = (w * (y == 1) * (yhat == 0)).sum()
    tn = (w * (y == 0) * (yhat == 0)).sum()
    return {"precision": tp / max(tp + fp, 1e-9), "recall": tp / max(tp + fn, 1e-9),
            "accuracy": (tp + tn) / (tp + fp + fn + tn), "weighted_n": float(w.sum())}


res = {
    "n_scored": int(len(d)),
    "human_not_planted_share_weighted": float((d.w * d.y_h).sum() / d.w.sum()),
    "model_vs_human": wstats(d.y_h, d.y_model, d.w),
    "optical_label_vs_human": wstats(d.y_h, d.y_opt, d.w),
    "kappa_human_vs_optical_unweighted": float(cohen_kappa_score(d.y_h, d.y_opt)),
    "kappa_human_vs_model_unweighted": float(cohen_kappa_score(d.y_h, d.y_model)),
    "by_stratum": d.groupby("stratum").apply(lambda s: pd.Series({"n": len(s), "human_not_planted": s.y_h.mean()})).to_dict(),
}
json.dump(res, open(TAB / "blind_label_scores.json", "w"), indent=2, default=float)
print(json.dumps(res, indent=1, default=float))
