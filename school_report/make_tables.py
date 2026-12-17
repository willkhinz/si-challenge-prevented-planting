"""Writes the LaTeX tables of the school report from the simulation outputs (school_report/out/), so no number is typed by hand.
Run after sim_school.py:  cd ~/SI && .venv/bin/python school_report/make_tables.py"""
import json
import pathlib

import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"
F = json.loads((OUT / "facts.json").read_text())
pc = lambda v, d=1: f"{100 * v:.{d}f}\\%"
n = lambda v: f"{round(v):,}".replace(",", "{,}")

# A: threshold sweep on the real 12 counties
A = pd.read_csv(OUT / "A_rule_sweep.csv").set_index("T_dB")
rows = [0.5, 1.0, 2.0, 2.75, 3.0, 4.0, 5.0, 6.0]
t = ["\\begin{tabular}{@{}rrrrr@{}}\\toprule", "$T$ (dB) & County $r$ & Spearman $\\rho$ & Acres estimated & Average miss (pts)\\\\\\midrule"]
for T in rows:
    r = A.loc[T]
    t.append(f"{T:g} & {r.county_r:.2f} & {r.spearman:.2f} & {n(r.acres)} & {r.mae_pts:.1f}\\\\")
t.append("\\bottomrule\\end{tabular}")
(OUT / "tab_A.tex").write_text("\n".join(t))

# B: Monte Carlo at selected true shares, both calibrations
t = ["\\begin{tabular}{@{}r|rrr|rrr@{}}\\toprule",
     "True share & \\multicolumn{3}{c|}{All-county calibration} & \\multicolumn{3}{c}{Dickey calibration}\\\\",
     "$u$ & Neighbor rule & 5--95\\% band & Absolute rule & Neighbor rule & 5--95\\% band & Absolute rule\\\\\\midrule"]
sw = F["B"]["sweep"]
for u in ("0.0", "0.05", "0.1", "0.2", "0.3", "0.5", "0.7", "0.9"):
    a, d = sw["all 12 counties"]["at"][u], sw["Dickey County only"]["at"][u]
    t.append(f"{pc(a['truth'], 0) if u in ('0.0',) else pc(a['truth'])} & {pc(a['neighbor'])} & {pc(a['neighbor_5_95'][0], 0)}--{pc(a['neighbor_5_95'][1], 0)} & {pc(a['absolute'])} & "
             f"{pc(d['neighbor'])} & {pc(d['neighbor_5_95'][0], 0)}--{pc(d['neighbor_5_95'][1], 0)} & {pc(d['absolute'])}\\\\")
t.append("\\bottomrule\\end{tabular}")
(OUT / "tab_B.tex").write_text("\n".join(t))

# check against the real counties
c = pd.read_csv(OUT / "B_check_vs_real.csv", dtype={"fips": str})
names = {"38003": "Barnes", "38021": "Dickey", "38029": "Emmons", "38039": "Griggs", "38043": "Kidder", "38045": "LaMoure", "38047": "Logan",
         "38051": "McIntosh", "38081": "Sargent", "38093": "Stutsman", "46021": "Campbell", "46089": "McPherson"}
t = ["\\begin{tabular}{@{}lrrrr@{}}\\toprule", "County & Photo-unplanted share & Real rule & Simulated, own calibration & Simulated, pooled\\\\\\midrule"]
for _, r in c.iterrows():
    t.append(f"{names[r.fips]} & {pc(r.label_share)} & {pc(r.real_rule)} & {pc(r.sim_rule)} & {pc(r.sim_rule_pooled)}\\\\")
t.append("\\bottomrule\\end{tabular}")
(OUT / "tab_check.tex").write_text("\n".join(t))

# D: fields per cell
D = pd.read_csv(OUT / "D_ncell.csv")
t = ["\\begin{tabular}{@{}rrrr@{}}\\toprule", "Fields per cell & True share & Mean estimate & 5--95\\% band\\\\\\midrule"]
for _, r in D.iterrows():
    t.append(f"{int(r.fields_per_cell)} & {pc(r.u, 0)} & {pc(r['mean'])} & {pc(r.lo)}--{pc(r.hi)}\\\\")
t.append("\\bottomrule\\end{tabular}")
(OUT / "tab_D.tex").write_text("\n".join(t))
# T: the false-alarm floor and the break point for each threshold (all-county calibration)
S = pd.read_csv(OUT / "B_montecarlo_summary.csv")
t = ["\\begin{tabular}{@{}rrrr@{}}\\toprule", "$T$ (dB) & Flagged when nothing is unplanted & Flagged when 30\\% is unplanted & Breaks (under by $>5$ pts) at\\\\\\midrule"]
for T in (2.0, 3.0, 4.0):
    s_ = S[(S.pool == "all 12 counties") & (S.T_dB == T)].set_index("u")
    t.append(f"{T:g} & {pc(s_.loc[0.0, 'nb_mean'])} & {pc(s_.loc[0.3, 'nb_mean'])} & $u \\approx {pc(F['B']['break_by_T'][str(T)])}$\\\\")
t.append("\\bottomrule\\end{tabular}")
(OUT / "tab_T.tex").write_text("\n".join(t))
print("wrote tab_A, tab_B, tab_check, tab_D")
