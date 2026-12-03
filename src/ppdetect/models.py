"""Baseline rule and machine-learning models for 'was this field planted in 2026?'.

Evaluation is always *spatial*: we hold out whole counties (leave-one-county-out), so the
model is tested on places it never saw. Random splits would leak information between
neighboring fields and inflate scores.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.metrics import (
    average_precision_score,
    balanced_accuracy_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)


def baseline_rule(feats: pd.DataFrame, growth_thresh: float = 3.0) -> pd.Series:
    """Simplest possible detector: a planted crop canopy should raise HV by several dB between
    spring and mid-summer. Score = how far below the threshold the HV growth stays."""
    return -(feats["hv_growth"] - growth_thresh)


def xgb_model(scale_pos_weight: float = 1.0, seed: int = 0) -> xgb.XGBClassifier:
    return xgb.XGBClassifier(
        n_estimators=400,
        max_depth=5,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_weight=5,
        reg_lambda=1.0,
        scale_pos_weight=scale_pos_weight,
        eval_metric="aucpr",
        tree_method="hist",
        random_state=seed,
        n_jobs=-1,
    )


def metrics(y_true, score, thresh=0.5) -> dict:
    y_true = np.asarray(y_true).astype(int)
    pred = (np.asarray(score) >= thresh).astype(int)
    out = {
        "n": len(y_true),
        "pos": int(y_true.sum()),
        "precision": precision_score(y_true, pred, zero_division=0),
        "recall": recall_score(y_true, pred, zero_division=0),
        "f1": f1_score(y_true, pred, zero_division=0),
        "balanced_acc": balanced_accuracy_score(y_true, pred),
    }
    if 0 < y_true.sum() < len(y_true):
        out["roc_auc"] = roc_auc_score(y_true, score)
        out["pr_auc"] = average_precision_score(y_true, score)
    return out


def leave_one_county_out(X: pd.DataFrame, y: pd.Series, groups: pd.Series, seed=0, balance=True):
    """Returns out-of-fold probabilities for every labeled field."""
    oof = pd.Series(np.nan, index=X.index)
    for g in sorted(groups.unique()):
        te = groups == g
        tr = ~te
        pos = y[tr].sum()
        spw = (len(y[tr]) - pos) / max(pos, 1) if balance else 1.0
        m = xgb_model(scale_pos_weight=spw, seed=seed)
        m.fit(X[tr], y[tr])
        oof[te] = m.predict_proba(X[te])[:, 1]
    return oof
