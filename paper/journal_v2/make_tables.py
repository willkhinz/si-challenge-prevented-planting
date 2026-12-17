"""Write the journal paper's result tables (sections/tab_*.tex) straight from outputs/tables/, so no number is copied
by hand. Run from anywhere:  ~/SI/.venv/bin/python ~/SI/paper/journal/make_tables.py
Also writes outputs/tables/no_label_within_year.csv (the within-region-year pattern scores of Section 4.10, computed
here from two_stage_counties.csv with the same rule as scripts/44: region-years whose FSA county shares have sd > 1 pt).
"""
import json
import pathlib

import numpy as np
import pandas as pd
from scipy import stats

ROOT = pathlib.Path(__file__).resolve().parents[2]
TAB = ROOT / "outputs" / "tables"
OUT = pathlib.Path(__file__).resolve().parent / "sections"


def f2(x):
    return f"{x:.2f}".replace("-", "$-$")


def pct(x, d=1):
    return f"{100 * x:.{d}f}"


def write(name, body):
    (OUT / name).write_text(body)
    print("wrote", OUT / name)


# ---------------------------------------------------------------- Table: the 12 core counties
c = pd.read_csv(TAB / "county_validation_v3.csv", dtype={"fips": str})
px = pd.read_csv(TAB / "county_validation_pixel_v3.csv", dtype={"fips": str}).set_index("fips")
c = c.rename(columns={"Prevented Acres": "pp_acres"}).join(px[["pred_share", "pred_pp_acres"]].rename(columns={"pred_share": "px_share", "pred_pp_acres": "px_acres"}),
           on="fips").sort_values("fsa_share", ascending=False)
st = {"38": "ND", "46": "SD"}
rows = []
for r in c.itertuples():
    rows.append(f"{r.county}, {st[r.fips[:2]]} & {r.pp_acres:,.0f} & {pct(r.fsa_share)} & {pct(r.optical_label_share)} & "
                f"{pct(r.pred_share_prob)} & {pct(r.px_share)} & {r.pred_pp_acres_prob:,.0f} & {r.px_acres:,.0f} \\\\")
tot = (f"Total & {c['pp_acres'].sum():,.0f} & {pct(c['pp_acres'].sum() / (c['pp_acres'] + c['Planted Acres']).sum())}"
       f" & & & & {c.pred_pp_acres_prob.sum():,.0f} & {c.px_acres.sum():,.0f} \\\\")
r_lab = stats.pearsonr(c.fsa_share, c.optical_label_share)[0]
r_f = stats.pearsonr(c.fsa_share, c.pred_share_prob)[0]
r_p = stats.pearsonr(c.fsa_share, c.px_share)[0]
write("tab_counties.tex", r"""\begin{table}[!htb]
\centering
\small
\caption{The 12 core counties, 2026. FSA: corn and soybean acres reported as prevented and their share of the corn and
soybean base (Eq.~\ref{eq:fsashare}). Labels: acre share of modeled rotation fields behind their neighbors (Eq.~\ref{eq:label}), over all modeled rotation acres in the county. Field and pixel model: estimated share (Eq.~\ref{eq:share}), each county estimated by
a model trained on the other 11; and that share times FSA's corn and soybean base. Sorted by FSA share.}
\label{tab:counties}
\begin{tabular}{@{}lrrrrrrr@{}}
\toprule
 & \multicolumn{2}{c}{FSA} & \multicolumn{3}{c}{Share (\%)} & \multicolumn{2}{c}{Estimated acres} \\
\cmidrule(lr){2-3}\cmidrule(lr){4-6}\cmidrule(l){7-8}
County & Acres & Share (\%) & Labels & Field & Pixel & Field & Pixel \\
\midrule
""" + "\n".join(rows) + "\n\\midrule\n" + tot + f"""
\\midrule
\\multicolumn{{3}}{{@{{}}l}}{{Correlation with the FSA share}} & {f2(r_lab)} & {f2(r_f)} & {f2(r_p)} & & \\\\
\\bottomrule
\\end{{tabular}}
\\end{{table}}
""")

# ---------------------------------------------------------------- Table: accuracy in the core area
res = json.load(open(TAB / "results_v3.json"))
rob = json.load(open(TAB / "robustness_v3.json"))
pix = json.load(open(TAB / "results_pixel_v3.json"))
m = res["radar_xgb_loco"]; h = res["history_only_loco"]; ru = res["rule_hvR_jul_lt_-3"]; rh = res["radar_history_xgb_loco"]
pl = pix["pixel_loco"]
write("tab_core.tex", r"""\begin{table}[!htb]
\centering
\small
\caption{Accuracy in the 12 core counties, leave one county out. County: Pearson $r$ and Spearman $\rho$ between
estimated and FSA shares. Field (pixel) metrics: against the optical labels, for the 53,335 labeled fields (pixel model: a sample of 720,000 labeled pixels); precision, recall and F1 at a probability of 0.5. The chance level of PR-AUC is the share
of labeled positives (0.058 for fields).}
\label{tab:core}
\begin{tabular}{@{}lrrrrrrr@{}}
\toprule
Method & County $r$ & $\rho$ & ROC-AUC & PR-AUC & Precision & Recall & F1 \\
\midrule
""" + f"""Field model (107 inputs) & {f2(res['county_pred_share_prob']['pearson_r'])} & {f2(res['county_pred_share_prob']['spearman'])} & {f2(m['roc_auc'])} & {f2(m['pr_auc'])} & {f2(m['precision'])} & {f2(m['recall'])} & {f2(m['f1'])} \\\\
Field model + history & & & {f2(rh['roc_auc'])} & {f2(rh['pr_auc'])} & {f2(rh['precision'])} & {f2(rh['recall'])} & {f2(rh['f1'])} \\\\
Pixel model (92 inputs) & {f2(pix['county_share_r'])} & {f2(pix['county_share_spearman'])} & {f2(pl['roc_auc'])} & {f2(pl['pr_auc'])} & {f2(pl['precision'])} & {f2(pl['recall'])} & {f2(pl['f1'])} \\\\
Rule: July relative HV $< -3$~dB & {f2(res['county_rule_share']['pearson_r'])} & {f2(res['county_rule_share']['spearman'])} & {f2(ru['roc_auc'])} & {f2(ru['pr_auc'])} & {f2(ru['precision'])} & {f2(ru['recall'])} & {f2(ru['f1'])} \\\\
Field history only & & & {f2(h['roc_auc'])} & {f2(h['pr_auc'])} & & & \\\\
Optical labels themselves & {f2(res['county_optical_label_share']['pearson_r'])} & {f2(res['county_optical_label_share']['spearman'])} & & & & & \\\\
\\bottomrule
\\end{{tabular}}
\\end{{table}}
""".replace("{{tabular}}", "{tabular}").replace("{{table}}", "{table}"))

# ---------------------------------------------------------------- Table: how early (county) + data latency
t = pd.read_csv(TAB / "time_to_detect_county_v3.csv")
lat = pd.read_csv(TAB / "nisar_033A025_production_dates.csv", parse_dates=["pass_date", "production_date"])
rows = []
for r in t.itertuples():
    d = pd.Timestamp(r.cutoff)
    used = lat[lat.pass_date <= d]
    ready = used.production_date.max()
    rows.append(f"{d:%B} {d.day} & {r.n_dates} & {f2(r.county_r)} & {f2(r.spearman)} & {ready:%B} {ready.day} \\\\")
write("tab_timing.tex", r"""\begin{table}[!htb]
\centering
\small
\caption{How early the radar reproduces the county pattern: leave-one-county-out models refit with NISAR dates up to
each cut-off (97-input variant; same labels). Last column: the date by which every NISAR file used had been produced
in 2026, from NASA's catalog.}
\label{tab:timing}
\begin{tabular}{@{}lrrrl@{}}
\toprule
Radar data through & Dates & County $r$ & Spearman $\rho$ & All files produced by \\
\midrule
""" + "\n".join(rows) + r"""
\bottomrule
\end{tabular}
\end{table}
""")

# ---------------------------------------------------------------- Table: products and wavelengths (core area)
sc = pd.read_csv(TAB / "sensor_comparison.csv")
names = {"L": "NISAR L-band backscatter (L)", "SM": "NISAR soil moisture (SM)", "COH": "NISAR 12-day coherence (COH)",
         "W": "OPERA surface water (W)", "L+SM": "L + SM", "L+COH": "L + COH", "SM+COH": "SM + COH",
         "L+SM+W+COH": "L + SM + W + COH", "C": "Sentinel-1 C-band (C)", "L+C": "L + C"}
rows = []
for k, nm in names.items():
    a = sc[(sc.features == k) & (sc.horizon == "full season")].iloc[0]
    b = sc[(sc.features == k) & (sc.horizon == "through Jun 30")]
    b = b.iloc[0] if len(b) else None
    rows.append(f"{nm} & {a.n_features} & {f2(a.county_r)} & {f2(a.county_spearman)} & {f2(a.field_roc_auc)} & "
                f"{f2(a.field_pr_auc)} & {f2(b.county_r) if b is not None else ''} \\\\")
nl = pd.read_csv(TAB / "l_vs_c_no_label_window.csv")
for r in nl[nl.dates == "label-window dates removed"].itertuples():
    nm = "L, dates June 26 -- July 22 removed" if r.sensor.startswith("NISAR") else "C, dates June 26 -- July 22 removed"
    rows.append(f"{nm} & {r.n_features} & {f2(r.county_r)} & {f2(r.county_spearman)} & {f2(r.field_roc_auc)} & {f2(r.field_pr_auc)} & \\\\")
write("tab_products.tex", r"""\begin{table}[!htb]
\centering
\small
\caption{Input sets compared on the 12 core counties with the same labels and the same leave-one-county-out test.
County $r$, $\rho$: agreement with FSA shares. Field ROC-AUC and PR-AUC: against the optical labels. Last column:
county $r$ using data up to June 30 only. With 12 counties, differences of a few hundredths could easily be due to chance (no significance test was run).}
\label{tab:products}
\begin{tabular}{@{}lrrrrrr@{}}
\toprule
 & & \multicolumn{4}{c}{Full season} & To June 30 \\
\cmidrule(lr){3-6}\cmidrule(l){7-7}
Inputs & Number & County $r$ & $\rho$ & ROC-AUC & PR-AUC & County $r$ \\
\midrule
""" + "\n".join(rows[:-2]) + "\n\\midrule\n" + "\n".join(rows[-2:]) + r"""
\bottomrule
\end{tabular}
\end{table}
""")

# ---------------------------------------------------------------- Table: 97 counties
ll = pd.read_csv(TAB / "llp_results.csv")
hb = pd.read_csv(TAB / "llp_history_blend.csv").set_index("estimate")
lab = {"optical": "Field model on optical labels", "LLP": "LLP (NISAR + OPERA)",
       "LLP+SMAP": "LLP with SMAP added", "SMAP only": "LLP on SMAP only", "spatial": "Spatial baseline",
       "frame mean": "Frame-mean baseline"}
rows = []
for k, nm in lab.items():
    a = ll[ll.model == f"{k} | county 10-fold"].iloc[0]
    b = ll[ll.model == f"{k} | leave-one-frame-out"].iloc[0]
    rows.append(f"{nm} & {f2(a.r)} ({f2(a.r_lo)}--{f2(a.r_hi)}) & {f2(a.spearman)} & {a.mae_share_pts:.2f} & "
                f"{a.pred_total / 1e3:,.0f} & {f2(b.r)} \\\\")
for k, nm in [("last year", "FSA share in 2025"), ("median 2015-25", "Median FSA share 2015--2025"),
              ("(LLP + last)/2", "Mean of LLP and 2025 share"), ("(LLP + median)/2", "Mean of LLP and median share")]:
    a = hb.loc[k]
    rows.append(f"{nm} & {f2(a.county_r)} & & {a.mae_pts:.2f} & {a.pred_acres / 1e3:,.0f} & \\\\")
fsa_tot = ll.fsa_total.iloc[0]
write("tab_scale.tex", r"""\begin{table}[!htb]
\centering
\small
\caption{97 counties in 13 NISAR frames, 2026. County-grouped ten-fold cross-validation: each county estimated without
its own FSA numbers (bootstrap 95\% interval in brackets). MAE: mean absolute error in percentage points of share.
Acres: estimated shares times FSA's corn and soybean base, summed (FSA: """ + f"{fsa_tot / 1e3:,.0f}" + r""" thousand).
Acres (k): thousands. Frame out: correlation when a whole frame is held out. The LLP models and the two geographic baselines above the line use other counties'
2026 FSA numbers; the rows below the line use earlier years' FSA numbers and need no 2026 FSA data, except through LLP.}
\label{tab:scale}
\begin{tabular}{@{}lrrrrr@{}}
\toprule
Estimate & County $r$ & $\rho$ & MAE & Acres (k) & Frame out $r$ \\
\midrule
""" + "\n".join(rows[:6]) + "\n\\midrule\n" + "\n".join(rows[6:]) + r"""
\bottomrule
\end{tabular}
\end{table}
""")

# ---------------------------------------------------------------- Table: Sentinel-1, flood year and across years
reg_name = {"171D066": "171D066 (10 SD)", "070D067": "070D067 (5 SD)", "105A024": "105A024 (16 MN, 8 SD)"}
rows = []
for reg in ["171D066", "070D067", "105A024"]:
    mo = pd.read_csv(TAB / f"s1_{reg}_2019_models.csv").set_index("features")
    rows.append(f"{reg_name[reg]} & {f2(mo.loc['neighbor-relative', 'field_auc'])} & {f2(mo.loc['neighbor-relative', 'county_r_vs_fsa'])} & "
                f"{f2(mo.loc['all', 'field_auc'])} & {f2(mo.loc['all', 'county_r_vs_fsa'])} & {mo.loc['all', 'county_mae_pts_vs_fsa']:.1f} \\\\")
write("tab_s1_2019.tex", r"""\begin{table}[!htb]
\centering
\small
\caption{Sentinel-1 in the 2019 flood year, leave one county out. Field ROC-AUC against the CDL (fallow/idle versus corn
or soybeans); county $r$ and MAE (percentage points) against FSA shares. ``Relative'': the 12 inputs relative to the
10~km neighbors; ``all'': all 29 inputs.}
\label{tab:s1_2019}
\begin{tabular}{@{}lrrrrr@{}}
\toprule
 & \multicolumn{2}{c}{Relative inputs} & \multicolumn{3}{c}{All inputs} \\
\cmidrule(lr){2-3}\cmidrule(l){4-6}
Region (counties) & ROC-AUC & County $r$ & ROC-AUC & County $r$ & MAE \\
\midrule
""" + "\n".join(rows) + r"""
\bottomrule
\end{tabular}
\end{table}
""")

rows = []
for reg in ["171D066", "070D067", "105A024"]:
    for tr, te in [("2019", "2020"), ("2020", "2019")]:
        for allc in (False, True):
            f = TAB / f"s1_cross_{reg}_{tr}_to_{te}{'_allcrops' if allc else ''}.csv"
            d = pd.read_csv(f).set_index(["features", "training"])
            raw = d.loc[("all", "cross-year")]
            em = d.loc[("all", "cross-year + EM prior shift")]
            same = d.loc[("all", "same-year LOCO")]
            rows.append(f"{reg} & {tr}$\\to${te} & {'all crops' if allc else 'corn, soy'} & {f2(em.field_auc)} & "
                        f"{f2(same.field_auc)} & {f2(raw.county_r)} & {f2(em.county_r)} & {pct(raw.pred_share_total)} & "
                        f"{pct(em.pred_share_total)} & {pct(em.fsa_share_total)} \\\\")
write("tab_s1_cross.tex", r"""\begin{table}[!htb]
\centering
\small
\caption{Sentinel-1 across years: a model trained on one year's CDL labels (all 29 inputs) applied unchanged to the
other year. ``Planted'' class in training: corn and soybeans only, or every planted crop. ROC-AUC: field ranking against
the test year's CDL, for the transferred model and for a model trained inside the test year (leave one county out).
County $r$ against FSA shares and the regional share of corn and soybean acres estimated unplanted (\%), without and
with the EM prior-shift correction.}
\label{tab:s1_cross}
\begin{tabular}{@{}lllrrrrrrr@{}}
\toprule
 & & & \multicolumn{2}{c}{ROC-AUC} & \multicolumn{2}{c}{County $r$} & \multicolumn{3}{c}{Regional share (\%)} \\
\cmidrule(lr){4-5}\cmidrule(lr){6-7}\cmidrule(l){8-10}
Region & Years & Planted class & Transfer & Same year & Raw & EM & Raw & EM & FSA \\
\midrule
""" + "\n".join(rows) + r"""
\bottomrule
\end{tabular}
\end{table}
""")

# ---------------------------------------------------------------- Table: no labels from the estimated year
tc = pd.read_csv(TAB / "two_stage_counties.csv", dtype={"fips": str})
meth = {"history": "County history (mean of earlier years)", "forecast": "Forecast (SMAP + rain + history)",
        "radar_em": "Sentinel-1 pattern, EM level", "two_stage": "Sentinel-1 pattern, forecast level",
        "two_stage_avg_level": "Sentinel-1 pattern, mean of forecast and EM levels"}
within = []
for (reg, yr), g in tc.groupby(["region", "year"]):
    if g.fsa.std() * 100 > 1:
        within.append({"region": reg, "year": yr, "n": len(g), **{m_: stats.pearsonr(g.fsa, g[m_])[0] for m_ in meth}})
W = pd.DataFrame(within)
W.to_csv(TAB / "no_label_within_year.csv", index=False)
# how much of the pooled r is just each region-year's level: replace every county by its region-year mean
lvl = {m_: stats.pearsonr(tc.fsa, tc.groupby(["region", "year"])[m_].transform("mean"))[0] for m_ in meth}
pd.Series(lvl, name="pooled_r_of_region_year_means").to_csv(TAB / "no_label_pooled_level_only.csv")
ts = pd.read_csv(TAB / "two_stage_summary.csv")
pool = ts[ts.region == "pooled"].set_index("method")
rows = []
for k, nm in meth.items():
    rows.append(f"{nm} & {f2(W[k].mean())} ({f2(W[k].min())} to {f2(W[k].max())}) & {f2(pool.loc[k, 'r'])} & {pool.loc[k, 'mae_pts']:.1f} \\\\")
write("tab_nolabel.tex", r"""\begin{table}[!htb]
\centering
\small
\caption{Estimates with no ground data from the estimated year: 3 Sentinel-1 regions $\times$ 2019, 2020 and 2026
(117 county-years). Within a region-year: mean (range) of the county correlation with FSA over the """ + f"{len(W)}" +
r""" region-years whose county shares vary (standard deviation above 1 point). Pooled: correlation and MAE (percentage
points) over all 117 county-years, which mostly reward getting each year's level right.}
\label{tab:nolabel}
\begin{tabular}{@{}lrrr@{}}
\toprule
 & Within a region-year & \multicolumn{2}{c}{Pooled} \\
\cmidrule(l){3-4}
Estimate & mean $r$ (range) & $r$ & MAE \\
\midrule
""" + "\n".join(rows) + r"""
\bottomrule
\end{tabular}
\end{table}
""")
print(W.round(3).to_string(index=False))

# ---------------------------------------------------------------- Appendix: the 13 NISAR frames of the 97-county run
l = pd.read_csv(TAB / "llp_county_predictions.csv", dtype=str)
l = l.rename(columns={l.columns[0]: "fips"})
stn = {"38": "ND", "46": "SD", "27": "MN"}
rows = []
for fr, g in sorted(l.groupby("frame"), key=lambda kv: (-len(kv[1]), kv[0])):
    sts = g.fips.str[:2].map(stn).value_counts()
    if fr == "033A025":
        dates = sorted(pd.to_datetime(p.name[:8]) for p in (ROOT / "data/interim/preview").glob("*_033A025.npz"))
    else:
        dates = sorted(pd.to_datetime(p.name[:8]) for p in (ROOT / "data/regions" / fr / "preview").glob("*.npz"))
    rows.append(f"{fr} & {len(g)} & {', '.join(f'{k} {v}' for k, v in sts.items())} & {len(dates)} & "
                f"{dates[0]:%b} {dates[0].day} -- {dates[-1]:%b} {dates[-1].day} \\\\")
write("tab_frames.tex", r"""\begin{table}[!htb]
\centering
\small
\caption{The 13 NISAR frames of the 97-county run (tag: track, A/D for ascending or descending, frame), the counties
assigned to each, and the 2026 NISAR acquisitions used.}
\label{tab:frames}
\begin{tabular}{@{}lrlrl@{}}
\toprule
Frame & Counties & States & Dates & First -- last \\
\midrule
""" + "\n".join(rows) + r"""
\midrule
Total & """ + f"{len(l)}" + r""" & & & \\
\bottomrule
\end{tabular}
\end{table}
""")

# ---------------------------------------------------------------- Appendix: core-frame acquisitions and production dates
lat = pd.read_csv(TAB / "nisar_033A025_production_dates.csv", parse_dates=["pass_date", "production_date"])
rows = [f"{r.pass_date:%B} {r.pass_date.day} & {r.production_date:%B} {r.production_date.day} & {r.days_after_pass} \\\\"
        for r in lat.itertuples()]
write("tab_acq.tex", r"""\begin{table}[!htb]
\centering
\small
\caption{NISAR acquisitions of the core frame (033A025) in 2026 and the production date of each provisional GCOV file
in NASA's catalog.}
\label{tab:acq}
\begin{tabular}{@{}llr@{}}
\toprule
Acquired & Produced & Days later \\
\midrule
""" + "\n".join(rows) + r"""
\bottomrule
\end{tabular}
\end{table}
""")
