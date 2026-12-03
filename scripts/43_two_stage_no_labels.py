"""Step 43: a complete estimate with NO labels from the year being estimated.

  pattern (which counties / fields): Sentinel-1 model trained on a DIFFERENT year's USDA CDL labels (step 41, all crops =
           planted), applied unchanged -> county share = acre-weighted mean field probability
  level   (how much in total):       past-years-only forecast (step 34: SMAP soil moisture + IMERG rain + FSA history of
           EARLIER years), summed over the same counties
  estimate = pattern rescaled so the region total equals the forecast's total.

Compared, per region-year and pooled, with: forecast alone, radar pattern alone (uncorrected / EM-corrected), and the
county's history. Truth: FSA final corn+soy PP share.
Caveat: for 2019 the radar model is trained on 2020 (a later year); 2020 and 2026 use only earlier years' radar labels.
Output: outputs/tables/two_stage_counties.csv, two_stage_summary.csv
"""
import pathlib
import re

import numpy as np
import pandas as pd
from scipy import stats

ROOT = pathlib.Path(__file__).resolve().parents[1]
TAB = ROOT / "outputs/tables"
CUT = "Jul 31"  # radar uses the whole summer, so compare with the forecast made with data through Jul 31
RUNS = []  # every saved cross-year run with all-crops labels: s1_field_pred_<region>_<train>_to_<test>_allcrops.parquet
for f in sorted((ROOT / "data/processed").glob("s1_field_pred_*_to_*_allcrops.parquet")):
    m = re.match(r"s1_field_pred_(\w+?)_([\d+]+)_to_(\d{4})_allcrops", f.stem)
    RUNS.append((m.group(1), m.group(2), int(m.group(3))))
FC = pd.read_csv(TAB / "forecast_county_preds.csv", dtype={"fips": str})
FC = FC[FC.cutoff == CUT].set_index(["fips", "year"])
fc_col = "combined_(rain_pattern,_SMAP_total)"

rows = []
for tag, tr, y in RUNS:
    P = pd.read_parquet(ROOT / f"data/processed/s1_field_pred_{tag}_{tr}_to_{y}_allcrops.parquet")
    g = P.groupby("fips")
    pat = g.apply(lambda d: np.average(d.p_cross, weights=d.acres), include_groups=False)
    em = g.apply(lambda d: np.average(d.p_em, weights=d.acres), include_groups=False)
    f = FC.xs(y, level="year").reindex(pat.index)
    base = f.base  # FSA's true corn+soy acres: used only to score
    bk = f.base_known  # previous-year acres: what a forecaster knows, used for every weighting step
    level = (f[fc_col] * bk).sum() / bk.sum()
    two = pat * level / ((pat * bk).sum() / bk.sum())
    # exploratory: level = average of the forecast's level and the radar's own EM-corrected level
    lvl2 = 0.5 * (level + (em * bk).sum() / bk.sum())
    two_avg = pat * lvl2 / ((pat * bk).sum() / bk.sum())
    rows.append(pd.DataFrame({"region": tag, "year": y, "radar_trained_on": tr, "fsa": f.share, "base": base,
                              "two_stage": two.clip(0, 1), "two_stage_avg_level": two_avg.clip(0, 1), "forecast": f[fc_col], "radar_pattern": pat, "radar_em": em,
                              "history": f.history}))
C = pd.concat(rows)
C.to_csv(TAB / "two_stage_counties.csv")
methods = ["two_stage", "two_stage_avg_level", "forecast", "radar_pattern", "radar_em", "history"]
summ = []
for (tag, y), d in list(C.groupby(["region", "year"])) + [(("pooled", "all"), C)]:
    for m in methods:
        summ.append({"region": tag, "year": y, "method": m, "n": len(d), "r": stats.pearsonr(d[m], d.fsa)[0],
                     "mae_pts": 100 * (d[m] - d.fsa).abs().mean(),
                     "pred_share": np.average(d[m], weights=d.base), "fsa_share": np.average(d.fsa, weights=d.base)})
S = pd.DataFrame(summ)
S.to_csv(TAB / "two_stage_summary.csv", index=False)
pd.set_option("display.width", 200)
print(S.pivot_table(index=["region", "year"], columns="method", values="r").round(2).to_string())
print(S.pivot_table(index=["region", "year"], columns="method", values="mae_pts").round(1).to_string())
print(S[S.method.isin(["two_stage", "two_stage_avg_level", "radar_em"])][["region", "year", "method", "pred_share", "fsa_share"]].round(3).to_string(index=False))
