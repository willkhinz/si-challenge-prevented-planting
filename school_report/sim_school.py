"""School version of the NISAR prevented-planting report: the simulation tests and figures (Dec 11, 2026).

Will asked for a separate school report fitted to his Scientific Method Project rubric, without changing the competition
project. This script only READS the project's data and result tables (data/processed, data/interim/fieldstats,
outputs/tables, data/raw/fsa) and writes only inside school_report/ (out/ and figs/).

Tests
  A  calibration sweep of the simple radar rule: a field counts as unplanted when its July leaf echo (HV) is more than
     T dB below the median of the corn/soybean fields in its 10 km cell (step 9c's rule, rebuilt exactly; T = 3 dB must
     give the published rule_share for every county). T from 0.5 to 6 dB.
  B  Monte Carlo scenarios, normal to extreme: 10 km cells built by resampling real 2026 fields (their July HV relative
     to the planted fields of their own cell, and their acres) with the unplanted share u set from 0% to 90%; each cell
     gets a cell offset drawn from the real cells. Two rules are scored on every simulated cell: the neighbor rule (A)
     and an absolute rule (HV more than T dB below the 2026 median of planted fields, no neighbors). 400 cells per u,
     T = 2, 3, 4 dB.
  C  existing sweeps re-plotted (label threshold, radar cutoff date) and the normal vs extreme results from the tables.
Run:  cd ~/SI && .venv/bin/python school_report/sim_school.py
"""
import json
import pathlib
import sys

import geopandas as gpd
import matplotlib
import numpy as np
import pandas as pd
from scipy import stats

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ppdetect.features import load_radar_long, radar_features  # noqa: E402
from ppdetect.fsa import load_county_crop  # noqa: E402
from ppdetect.labels_v2 import cell_of  # noqa: E402

import argparse  # noqa: E402

ap = argparse.ArgumentParser(description="school report simulation; every calibration below can be changed")
ap.add_argument("--reps", type=int, default=400, help="simulated cells per (pool, T, u)")
ap.add_argument("--ncell", type=int, default=0, help="fields per simulated 10 km cell (0 = the real median, 110)")
ap.add_argument("--T", type=float, nargs="+", default=[2.0, 3.0, 4.0], help="rule thresholds (dB below the cell median) for the Monte Carlo")
ap.add_argument("--seed", type=int, default=2026)
ARGS = ap.parse_args()
HERE = pathlib.Path(__file__).resolve().parent
OUT, FIG = HERE / "out", HERE / "figs"
OUT.mkdir(exist_ok=True)
FIG.mkdir(exist_ok=True)
PROC, TAB = ROOT / "data/processed", ROOT / "outputs/tables"
BLUE, PURPLE, INK, GREY, LIGHT = "#257de0", "#8944ab", "#1d1d1f", "#86868b", "#d2d2d7"
plt.rcParams.update({"font.family": "Helvetica Neue", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": GREY, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK})
facts = {}

# ---------------------------------------------------------------- the 12-county field table, as step 9c builds it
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
lab = pd.read_parquet(PROC / "field_predictions_v3.parquet")[["label"]]
D = D.join(lab)
fsa = load_county_crop(2026)
cs = fsa[fsa.fips.isin(D.fips.unique()) & fsa.Crop.isin(["CORN", "SOYBEANS"])].groupby("fips")[["Prevented Acres", "Planted Acres"]].sum()
cs["base"] = cs.sum(axis=1)
cs["f"] = cs["Prevented Acres"] / cs.base
V = pd.read_csv(TAB / "county_validation_v3.csv", dtype={"fips": str}).set_index("fips")


def rule_shares(T):
    return D.assign(r=D.hvR_jul < -T).groupby("fips").apply(lambda g: (g.acres * g.r).sum() / g.acres.sum(), include_groups=False)


chk = rule_shares(3.0)
assert np.allclose(chk.reindex(V.index), V.rule_share, atol=1e-12), "rule not rebuilt exactly"
facts["fields_12"] = len(D)

# ---------------------------------------------------------------- A: calibration sweep of the rule
rows = []
for T in np.round(np.arange(0.5, 6.01, 0.25), 2):
    s = rule_shares(T).reindex(cs.index)
    rows.append({"T_dB": T, "county_r": stats.pearsonr(cs.f, s)[0], "spearman": stats.spearmanr(cs.f, s)[0],
                 "mean_share": s.mean(), "acres": float((s * cs.base).sum()), "fsa_acres": float(cs["Prevented Acres"].sum()),
                 "mae_pts": 100 * float((s - cs.f).abs().mean())})
A = pd.DataFrame(rows)
A.to_csv(OUT / "A_rule_sweep.csv", index=False)
best = A.loc[A.county_r.idxmax()]
facts["A"] = {"r_at_3": round(float(A.loc[A.T_dB == 3, "county_r"].iloc[0]), 3), "best_T": float(best.T_dB),
              "best_r": round(float(best.county_r), 3), "acres_at_3": round(float(A.loc[A.T_dB == 3, "acres"].iloc[0])),
              "T_acres_match": float(A.loc[(A.acres - A.fsa_acres).abs().idxmin(), "T_dB"]),
              "fsa_acres": round(float(A.fsa_acres.iloc[0]))}

fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.7))
ax[0].plot(A.T_dB, A.county_r, color=BLUE, lw=2, marker="o", ms=3)
ax[0].axvline(3, color=GREY, ls=":", lw=1)
ax[0].set(xlabel="Threshold T (dB below neighbors)", ylabel="County correlation with FSA", ylim=(0, 1))
ax[0].set_title("Pattern", fontsize=10, loc="left")
ax[1].plot(A.T_dB, A.acres / 1e3, color=BLUE, lw=2, marker="o", ms=3, label="rule estimate")
ax[1].axhline(A.fsa_acres.iloc[0] / 1e3, color=INK, ls="--", lw=1.2, label="FSA reported")
ax[1].axvline(3, color=GREY, ls=":", lw=1)
ax[1].set(xlabel="Threshold T (dB below neighbors)", ylabel="Unplanted acres, 12 counties (k)")
ax[1].set_title("Level", fontsize=10, loc="left")
ax[1].legend(frameon=False, fontsize=8)
fig.tight_layout()
fig.savefig(FIG / "A_rule_sweep.pdf")
plt.close(fig)

# ---------------------------------------------------------------- B: Monte Carlo, normal to extreme
# Pools of real fields, each described by hvR_jul (its July leaf echo minus the median of its real 10 km cell, so
# regional differences are already removed). "Unplanted" = fields the Sentinel-2 photos showed behind their neighbors;
# "normal" = every other field (planted, or no clear photo): the labeled-planted subset alone is biased high.
U_pool = D[(D.label == "unplanted") & D.hvR_jul.notna()][["hvR_jul", "acres"]].to_numpy()
N_pool = D[(D.label != "unplanted") & D.hvR_jul.notna()][["hvR_jul", "acres"]].to_numpy()
n_med = float(np.median(N_pool[:, 0]))
call = D[D.hvR_jul.notna()].groupby("cell").hv_jul.agg(["median", "size"])
offs = (call[call["size"] >= 20]["median"] - call[call["size"] >= 20]["median"].median()).to_numpy()   # cell-to-cell differences in absolute echo
n_cell = ARGS.ncell or int(D.groupby("cell").size().median())
facts["B"] = {"n_cells": len(offs), "n_normal": len(N_pool), "n_unplanted": len(U_pool), "fields_per_cell": n_cell,
              "normal_median_hvR": round(n_med, 2), "unplanted_median_hvR": round(float(np.median(U_pool[:, 0])), 2),
              "normal_below_median_minus3": round(float((N_pool[:, 0] < n_med - 3).mean()), 4),
              "unplanted_below_median_minus3": round(float((U_pool[:, 0] < n_med - 3).mean()), 3),
              "offset_sd": round(float(offs.std()), 2), "offset_range": [round(float(offs.min()), 1), round(float(offs.max()), 1)]}


class Pools:
    """Calibration of the simulated cells: where the fields' July echo (vs their real cell's median) come from."""
    def __init__(self, d):
        self.U = d[(d.label == "unplanted") & d.hvR_jul.notna()][["hvR_jul", "acres"]].to_numpy()
        self.N = d[(d.label != "unplanted") & d.hvR_jul.notna()][["hvR_jul", "acres"]].to_numpy()
        self.med = float(np.median(self.N[:, 0]))

    def draw(self, rng, u, n):
        k = rng.binomial(n, u)
        x = np.vstack([self.U[rng.integers(0, len(self.U), k)], self.N[rng.integers(0, len(self.N), n - k)]])
        return k, x[:, 0] - self.med + rng.choice(offs), x[:, 1]

    def fire(self, T):    # share of fields the neighbor rule flags: normal ones, and unplanted ones
        return float((self.N[:, 0] < self.med - T).mean()), float((self.U[:, 0] < self.med - T).mean())


POOL = {"all 12 counties": Pools(D), "Dickey County only": Pools(D[D.fips == "38021"])}
facts["B"]["pools"] = {k: {"n_normal": len(v.N), "n_unplanted": len(v.U), "median_unplanted_hvR": round(float(np.median(v.U[:, 0])), 2),
                           "fire_normal_T3": round(v.fire(3)[0], 3), "fire_unplanted_T3": round(v.fire(3)[1], 3)} for k, v in POOL.items()}

rng = np.random.default_rng(ARGS.seed)
# calibration check: each real county, its own fields as the pool, its own photo-unplanted share; compare with the real rule
real = D[D.label.isin(["planted", "unplanted"])].groupby("fips").apply(lambda g: (g.acres * (g.label == "unplanted")).sum() / g.acres.sum(), include_groups=False)
sim_chk = []
for fp, u_real in real.items():
    pool = Pools(D[D.fips == fp])
    ests = [(lambda k, v, a: (a * (v - np.median(v) < -3)).sum() / a.sum())(*pool.draw(rng, u_real, n_cell)) for _ in range(300)]
    sim_chk.append({"fips": fp, "label_share": u_real, "sim_rule": float(np.mean(ests)), "real_rule": float(V.rule_share.get(fp, np.nan))})
sim_chk = pd.DataFrame(sim_chk)
sim_chk.to_csv(OUT / "B_check_vs_real.csv", index=False)
facts["B"]["check_r"] = round(float(stats.pearsonr(sim_chk.sim_rule, sim_chk.real_rule)[0]), 3)
facts["B"]["check_mae_pts"] = round(float(100 * (sim_chk.sim_rule - sim_chk.real_rule).abs().mean()), 2)
facts["B"]["check_mean_sim"] = round(float(sim_chk.sim_rule.mean()), 4)
facts["B"]["check_mean_real"] = round(float(sim_chk.real_rule.mean()), 4)
# the same check with ONE pooled calibration, to show why it must be per county
pp = POOL["all 12 counties"]
sim_chk["sim_rule_pooled"] = [float(np.mean([(lambda k, v, a: (a * (v - np.median(v) < -3)).sum() / a.sum())(*pp.draw(rng, u, n_cell) ) for _ in range(300)])) for u in sim_chk.label_share]
facts["B"]["check_pooled_r"] = round(float(stats.pearsonr(sim_chk.sim_rule_pooled, sim_chk.real_rule)[0]), 3)
sim_chk.to_csv(OUT / "B_check_vs_real.csv", index=False)

U = np.round(np.arange(0, 0.901, 0.05), 2)
rows = []
for pname, pool in POOL.items():
    for T in (ARGS.T if pname.startswith("all") else (3.0,)):
        for u in U:
            for rep in range(ARGS.reps):
                k, v, a = pool.draw(rng, u, n_cell)
                truth = a[:k].sum() / a.sum()
                rows.append({"pool": pname, "T_dB": T, "u": u, "rep": rep, "truth": truth,
                             "neighbor_rule": (a * (v - np.median(v) < -T)).sum() / a.sum(),
                             "absolute_rule": (a * (v < -T)).sum() / a.sum()})
B = pd.DataFrame(rows)
B.to_csv(OUT / "B_montecarlo_cells.csv.gz", index=False)
S = B.groupby(["pool", "T_dB", "u"]).agg(truth=("truth", "mean"), nb_mean=("neighbor_rule", "mean"), nb_lo=("neighbor_rule", lambda s: s.quantile(.05)),
                                         nb_hi=("neighbor_rule", lambda s: s.quantile(.95)), ab_mean=("absolute_rule", "mean"),
                                         ab_lo=("absolute_rule", lambda s: s.quantile(.05)), ab_hi=("absolute_rule", lambda s: s.quantile(.95))).reset_index()
S["nb_err"], S["ab_err"] = S.nb_mean - S.truth, S.ab_mean - S.truth
S.to_csv(OUT / "B_montecarlo_summary.csv", index=False)
facts["B"]["sweep"] = {}
for pname in POOL:
    s3 = S[(S.pool == pname) & (S.T_dB == 3)].set_index("u")
    big = s3.index[s3.nb_err.abs() > .05]            # first u at which the neighbor rule's average is more than 5 points off
    peak = float(s3.nb_mean.idxmax())
    # the rule's estimate stops rising: u at which it peaks, and the true share there
    facts["B"]["sweep"][pname] = {"peak_u": peak, "peak_est": round(float(s3.nb_mean.max()), 3), "peak_truth": round(float(s3.loc[peak, "truth"]), 3),
                                  "first_u_off_by_5pts": float(big.min()) if len(big) else None,
                                  "at": {str(u): {"truth": round(float(s3.loc[u, "truth"]), 3), "neighbor": round(float(s3.loc[u, "nb_mean"]), 3),
                                                  "neighbor_5_95": [round(float(s3.loc[u, "nb_lo"]), 3), round(float(s3.loc[u, "nb_hi"]), 3)],
                                                  "absolute": round(float(s3.loc[u, "ab_mean"]), 3),
                                                  "absolute_5_95": [round(float(s3.loc[u, "ab_lo"]), 3), round(float(s3.loc[u, "ab_hi"]), 3)]}
                                         for u in (0.0, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)}}

# ---- closed-form model of the neighbor rule: normal fields ~ N(0, sN^2), unplanted ~ N(d, sU^2) (d < 0, dB); the cell's median
# m(u) solves (1-u) Phi(m/sN) + u Phi((m-d)/sU) = 1/2; a field is flagged when it lies more than T below m(u):
#     E[s_hat](u) = (1-u) Phi((m - T)/sN) + u Phi((m - T - d)/sU)
from scipy.optimize import brentq  # noqa: E402
from scipy.stats import norm  # noqa: E402


def robust_sd(x):
    """Spread read from the LOWER half only (median minus the 15.9% quantile = one sigma of a bell curve): the rule reads only the
    low tail, and the real echo distributions have a thinner low tail than high tail, so an all-round spread overstates it."""
    return float(np.median(x) - np.quantile(x, .1587))


def closed_form(pool, T, uu):
    sN, sU, d = robust_sd(pool.N[:, 0]), robust_sd(pool.U[:, 0]), float(np.median(pool.U[:, 0]) - np.median(pool.N[:, 0]))
    out = []
    for u in uu:
        m = brentq(lambda m: (1 - u) * norm.cdf(m / sN) + u * norm.cdf((m - d) / sU) - .5, -40, 40)
        out.append((1 - u) * norm.cdf((m - T) / sN) + u * norm.cdf((m - T - d) / sU))
    return np.array(out), sN, sU, d


uu = np.linspace(0, .9, 91)
facts["B"]["closed_form"] = {}
CF = {}
for pname, pool in POOL.items():
    ce, sN, sU, d = closed_form(pool, 3.0, uu)
    CF[pname] = (uu, ce)
    s3 = S[(S.pool == pname) & (S.T_dB == 3)].set_index("u")
    simc = np.array([ce[int(round(u * 100))] for u in s3.index])
    facts["B"]["closed_form"][pname] = {"sigma_normal_dB": round(sN, 2), "sigma_unplanted_dB": round(sU, 2), "delta_dB": round(d, 2),
                                         "rmse_vs_simulation_pts": round(float(100 * np.sqrt(np.mean((simc - s3.nb_mean.to_numpy()) ** 2))), 2),
                                         "at_u0": round(float(ce[0]), 3), "at_u05": round(float(ce[5]), 3), "at_u50": round(float(ce[50]), 3), "at_u90": round(float(ce[90]), 3),
                                         "peak_u": round(float(uu[ce.argmax()]), 2), "peak": round(float(ce.max()), 3)}
# where the rule stops being usable: first u at which the mean estimate is more than 5 points BELOW the true share
facts["B"]["break_under5"] = {}
for pname in POOL:
    s3 = S[(S.pool == pname) & (S.T_dB == 3)].set_index("u")
    ge = np.interp(np.arange(0, .9001, .005), s3.index, (s3.truth - s3.nb_mean).to_numpy())
    cross = np.arange(0, .9001, .005)[ge > .05]
    tr = np.interp(np.arange(0, .9001, .005), s3.index, s3.truth.to_numpy())
    facts["B"]["break_under5"][pname] = {"u_set": round(float(cross.min()), 3) if len(cross) else None, "true_share_there": round(float(tr[ge > .05].min()), 3) if len(cross) else None}
for T in sorted(S.T_dB.unique()):
    s3 = S[(S.pool == "all 12 counties") & (S.T_dB == T)].set_index("u")
    ge = np.interp(np.arange(0, .9001, .005), s3.index, (s3.truth - s3.nb_mean).to_numpy())
    cross = np.arange(0, .9001, .005)[ge > .05]
    facts["B"].setdefault("break_by_T", {})[str(T)] = round(float(cross.min()), 3) if len(cross) else None
# the absolute rule: its mean error and its 5-95% width in a normal cell (u = 5%)
s5 = S[(S.pool == "all 12 counties") & (S.T_dB == 3) & (S.u == .05)].iloc[0]
facts["B"]["absolute_u05"] = {"mean": round(float(s5.ab_mean), 3), "band": [round(float(s5.ab_lo), 3), round(float(s5.ab_hi), 3)]}

fig, ax = plt.subplots(1, 3, figsize=(7.2, 2.9), sharey=True)
for a_, pname, key, ttl in ((ax[0], "all 12 counties", "nb", "Neighbor rule,\nall-county calibration"), (ax[1], "Dickey County only", "nb", "Neighbor rule,\nDickey calibration"),
                            (ax[2], "all 12 counties", "ab", "Absolute rule\n(fixed dB level)")):
    a_.plot([0, .9], [0, .9], color=INK, ls="--", lw=1, label="perfect")
    for T, c, lw in ((2.0, GREY, 1.2), (3.0, BLUE, 2.2), (4.0, PURPLE, 1.2)):
        s = S[(S.pool == pname) & (S.T_dB == T)]
        if not len(s):
            continue
        a_.plot(s.truth, s[key + "_mean"], color=c, lw=lw, label=f"T = {T:g} dB")
        if T == 3:
            a_.fill_between(s.truth, s[key + "_lo"], s[key + "_hi"], color=BLUE, alpha=.15, lw=0)
    if key == "nb":
        uu_, ce_ = CF[pname]
        a_.plot(uu_, ce_, color=INK, ls=":", lw=1.4, label="closed form")
    a_.axvspan(.5, .92, color="#f0f0f3", zorder=0)
    a_.set(xlabel="True unplanted share in the cell", xlim=(0, .92), ylim=(0, .92))
    a_.set_title(ttl, fontsize=9, loc="left")
ax[0].set_ylabel("Estimated share")
ax[0].text(.71, .45, "extreme", ha="center", fontsize=8, color=GREY)
ax[2].legend(frameon=False, fontsize=7, loc="upper left")
ax[0].legend(frameon=False, fontsize=7, loc="upper left")
fig.tight_layout()
fig.savefig(FIG / "B_montecarlo.pdf")
plt.close(fig)

# the calibration inputs of B: each field's July leaf echo minus its cell's median, normal vs unplanted examples
fig, ax = plt.subplots(figsize=(7.2, 2.4))
bins = np.arange(-12, 8.01, .5)
ax.hist(POOL["all 12 counties"].N[:, 0], bins=bins, density=True, color=LIGHT, label=f"all other fields ({len(POOL['all 12 counties'].N):,})")
ax.hist(POOL["all 12 counties"].U[:, 0], bins=bins, density=True, color=BLUE, alpha=.75, label=f"photo-unplanted fields ({len(POOL['all 12 counties'].U):,})")
ax.axvline(-3, color=INK, ls=":", lw=1)
ax.text(-3.2, ax.get_ylim()[1] * .9, "T = 3 dB", ha="right", fontsize=8)
ax.set(xlabel="July leaf echo (HV) minus the median of its 10 km cell (dB)", ylabel="Share of fields")
ax.legend(frameon=False, fontsize=8)
fig.tight_layout()
fig.savefig(FIG / "B_inputs.pdf")
plt.close(fig)

# ---------------------------------------------------------------- D: how many fields per cell (adjustable calibration)
rng_d = np.random.default_rng(ARGS.seed + 1)
rows = []
for nc in (20, 50, 110, 300, 1000):
    for u in (0.05, 0.30):
        est = []
        for _ in range(ARGS.reps):
            k, v, a_ = POOL["all 12 counties"].draw(rng_d, u, nc)
            est.append((a_ * (v - np.median(v) < -3)).sum() / a_.sum())
        rows.append({"fields_per_cell": nc, "u": u, "mean": float(np.mean(est)), "lo": float(np.quantile(est, .05)), "hi": float(np.quantile(est, .95))})
pd.DataFrame(rows).to_csv(OUT / "D_ncell.csv", index=False)

# ---------------------------------------------------------------- C: existing sweeps and normal vs extreme
L = pd.read_csv(TAB / "label_threshold_sensitivity.csv")
fig, ax = plt.subplots(figsize=(3.5, 2.7))
for tj, c in zip(sorted(L.t_jun30.unique(), reverse=True), [LIGHT, GREY, BLUE, PURPLE, INK]):
    s = L[L.t_jun30 == tj]
    ax.plot(-s.t_jul, s.radar_r, marker="o", ms=3, color=c, lw=1.6, label=f"{tj:g}")
ax.set(xlabel="July cut (NDVI below neighbors)", ylabel="County correlation with FSA", ylim=(.4, 1), xticks=[.1, .15, .2])
ax.legend(title="Jun 30 cut", frameon=False, fontsize=7, title_fontsize=7, ncol=2)
fig.tight_layout()
fig.savefig(FIG / "C_label_sweep.pdf")
plt.close(fig)

E = pd.read_csv(TAB / "time_to_detect_county_v3.csv", parse_dates=["cutoff"])
fig, ax = plt.subplots(figsize=(3.5, 2.7))
ax.plot(E.cutoff, E.county_r, color=BLUE, lw=2, marker="o", ms=4)
ax.axvline(pd.Timestamp("2026-08-12"), color=INK, ls="--", lw=1)
ax.text(pd.Timestamp("2026-08-14"), .62, "FSA first\nnumbers", fontsize=7)
ax.set(ylabel="County correlation with FSA", ylim=(.6, 1), xlabel="Radar used up to")
ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b"))
fig.tight_layout()
fig.savefig(FIG / "C_cutoff_sweep.pdf")
plt.close(fig)

reg = [("070D067", "5 SD counties, 2019"), ("171D066", "10 SD counties, 2019"), ("105A024", "24 MN+SD counties, 2019")]
NE = []
for r_, nm in reg:
    m = pd.read_csv(TAB / f"s1_{r_}_2019_models.csv").set_index("features")
    c = pd.read_csv(TAB / f"s1_{r_}_2019_counties.csv")
    NE.append({"region": r_, "name": nm, "auc_rel": m.loc["neighbor-relative", "field_auc"], "r_rel": m.loc["neighbor-relative", "county_r_vs_fsa"],
               "auc_all": m.loc["all", "field_auc"], "r_all": m.loc["all", "county_r_vs_fsa"], "cols": list(c.columns)})
facts["C"] = {"extreme_regions": [{k: (round(v, 3) if isinstance(v, float) else v) for k, v in d.items()} for d in NE]}
(OUT / "facts.json").write_text(json.dumps(facts, indent=1, default=float))
print(json.dumps(facts, indent=1, default=float))
