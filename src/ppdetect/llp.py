"""Learning from label proportions (LLP): train a field-level model using county totals.

We know, for each training county c, the FSA share f_c of corn+soy acres that were prevented from planting,
but not which fields. The model outputs p_i for every field; the county's predicted share is the
acre-weighted mean s_c = sum_i w_i p_i (w_i = acres_i / county acres). Loss per county (scaled by n_c fields
so a county counts like its fields would):

    L_c = -n_c [ f_c log s_c + (1 - f_c) log(1 - s_c) ]

Optionally plus lam * (per-field logistic loss vs the optical "behind neighbors" label), which gives the
model field-level structure. Implemented as an XGBoost custom objective (gradient + Gauss-Newton Hessian
w.r.t. each field's logit), so NaN handling is the same as in our other models.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import xgboost as xgb

EPS = 1e-6


class LLPObjective:
    def __init__(self, county_idx: np.ndarray, w: np.ndarray, f_county: np.ndarray, n_county: np.ndarray,
                 y_opt: np.ndarray | None = None, lam: float = 0.0):
        self.ci, self.w, self.f, self.n = county_idx, w, f_county, n_county
        self.y = y_opt
        self.lam = lam

    def __call__(self, predt: np.ndarray, dtrain: xgb.DMatrix):
        p = 1.0 / (1.0 + np.exp(-predt))
        dp = p * (1 - p)
        s = np.bincount(self.ci, self.w * p, minlength=len(self.f))
        s = np.clip(s, EPS, 1 - EPS)
        dLds = self.n * (s - self.f) / (s * (1 - s))           # per county
        fisher = self.n / (s * (1 - s))                          # per county
        grad = dLds[self.ci] * self.w * dp
        # diagonal approximation: field i's share of the county curvature. If every field in a county has the
        # same p, the Newton step is the exact logit shift (s - f) / (s (1 - s)) that moves s to f.
        hess = fisher[self.ci] * self.w * dp ** 2 + 1e-6
        if self.lam > 0 and self.y is not None:
            m = ~np.isnan(self.y)
            grad[m] += self.lam * (p[m] - self.y[m])
            hess[m] += self.lam * dp[m]
        return grad, hess


def fit_llp(X: pd.DataFrame, county: pd.Series, acres: pd.Series, f_share: pd.Series, y_opt: pd.Series | None = None,
            lam: float = 0.0, rounds: int = 300, params: dict | None = None, base_share: float | None = None):
    """county: county id per row; f_share: FSA share indexed by county id."""
    codes, uniq = pd.factorize(county)
    a = acres.to_numpy(float)
    tot = np.bincount(codes, a)
    w = a / tot[codes]
    f = f_share.reindex(uniq).to_numpy(float)
    n = np.bincount(codes).astype(float)
    obj = LLPObjective(codes, w, f, n, None if y_opt is None else y_opt.to_numpy(float), lam)
    b = base_share if base_share is not None else float(np.average(f, weights=n))
    b0 = float(np.log(b / (1 - b)))
    p = {"max_depth": 4, "eta": 0.05, "subsample": 0.8, "colsample_bytree": 0.8, "min_child_weight": 1.0,
         "lambda": 5.0, "tree_method": "hist", "nthread": 6}
    p.update(params or {})
    d = xgb.DMatrix(X, missing=np.nan)
    d.set_base_margin(np.full(len(X), b0))  # start every field at the average share
    bst = xgb.train(p, d, num_boost_round=rounds, obj=obj)
    bst.set_attr(b0=str(b0))
    return bst


def predict_llp(booster, X: pd.DataFrame) -> np.ndarray:
    d = xgb.DMatrix(X, missing=np.nan)
    d.set_base_margin(np.full(len(X), float(booster.attr("b0"))))
    m = booster.predict(d, output_margin=True)
    return 1.0 / (1.0 + np.exp(-m))
