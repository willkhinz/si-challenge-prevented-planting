"""Reproduce and record all journal_v2 prose statistics not stored in a primary pipeline table.

Writes paper/journal_v2/verification/derived_stats.json so every derived prose statistic
in journal_v2 has a deterministic, runnable script behind it.
"""
import glob
import json
import pathlib
import sys

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy import stats

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
TAB = ROOT / "outputs" / "tables"
PROC = ROOT / "data" / "processed"
OUT = pathlib.Path(__file__).resolve().parent / "verification" / "derived_stats.json"
OUT.parent.mkdir(parents=True, exist_ok=True)

from ppdetect.features import load_s2_long, s2_reference_labels
from ppdetect.fsa import load_county_crop
from ppdetect.llp import fit_llp

res = {}

# 1. Core disk size kept for core frame
preview_bytes = sum(p.stat().st_size for p in (ROOT / "data/interim/preview").rglob("*") if p.is_file())
fs_bytes = sum(p.stat().st_size for p in (ROOT / "data/interim/fieldstats").rglob("*") if p.is_file())
res["core_kept_bytes"] = int(preview_bytes + fs_bytes)
res["core_kept_gb"] = round((preview_bytes + fs_bytes) / 1e9, 3)

# 2. Five-seed paired t-tests (2019-2025 Jul 5)
seed_files = [TAB / "forecast_multiyear.csv"] + sorted((TAB / "seeds").glob("forecast_multiyear_seed*.csv"))
cat = pd.concat([pd.read_csv(x) for x in seed_files])
m = cat[cat.counties == "all"].groupby(["model", "cutoff", "test_year"])[["r", "mae_pts"]].mean().reset_index()
m19_25 = m[m.test_year.between(2019, 2025)]
comb = m19_25[(m19_25.model == "combined (rain pattern, SMAP total)") & (m19_25.cutoff == "Jul 5")].sort_values("test_year")
smh = m19_25[(m19_25.model == "SMAP + history") & (m19_25.cutoff == "Jul 5")].sort_values("test_year")
his = m19_25[m19_25.model == "history (mean of past years)"].sort_values("test_year")
viirs = m19_25[(m19_25.model == "SMAP + VIIRS + history") & (m19_25.cutoff == "Jul 5")].sort_values("test_year")
res["forecast_paired_ttests_5seed"] = {
    "comb_vs_history_mae_p": float(stats.ttest_rel(comb.mae_pts, his.mae_pts)[1]),
    "comb_vs_smap_hist_r_p": float(stats.ttest_rel(comb.r, smh.r)[1]),
    "comb_vs_smap_hist_mae_p": float(stats.ttest_rel(comb.mae_pts, smh.mae_pts)[1]),
    "viirs_vs_smap_hist_r_p": float(stats.ttest_rel(viirs.r, smh.r)[1]),
}

# 3. Never-green / August low-NDVI county correlations
fg = gpd.read_file(PROC / "fields.gpkg", ignore_geometry=True).set_index("field_id")
cv = pd.read_csv(TAB / "county_validation_v3.csv", dtype={"fips": str}).set_index("fips")
sf = s2_reference_labels(load_s2_long()).join(fg[["fips", "acres", "crop2024", "crop2025"]], how="inner")
rot = sf[sf.crop2024.isin([1, 5]) & sf.crop2025.isin([1, 5])]
aug_rot = rot.groupby("fips").apply(lambda g: (g.acres * (g.ndvi_max_aug <= 0.45)).sum() / g.acres.sum())
aug_all = sf.groupby("fips").apply(lambda g: (g.acres * (g.ndvi_max_aug <= 0.45)).sum() / g.acres.sum())
res["aug_low_ndvi_corr"] = {
    "rotation_r": float(stats.pearsonr(aug_rot, cv.loc[aug_rot.index, "fsa_share"])[0]),
    "all_cropland_r": float(stats.pearsonr(aug_all, cv.loc[aug_all.index, "fsa_share"])[0]),
    "never_green_fields": int((sf.label == "unplanted").sum()),
    "never_green_acres": float(sf.loc[sf.label == "unplanted", "acres"].sum()),
}

# 4. Plain county-mean NISAR SM correlations (Apr 5, 17, 29)
sm = pd.read_parquet(ROOT / "data/interim/sm_fields.parquet")
fp = pd.read_parquet(PROC / "field_predictions_v3.parquet")
smj = sm.join(fp[["fips"]], how="inner")
res["plain_sm_county_r"] = {
    d: float(stats.pearsonr(smj.groupby("fips")[d].mean(), cv.loc[smj.groupby("fips")[d].mean().index, "fsa_share"])[0])
    for d in ("2026-04-05", "2026-04-17", "2026-04-29")
}

# 5. Marshall County water and S1 looks
wf = pd.read_parquet(ROOT / "data/regions/105A025/water_fields.parquet")
g105 = gpd.read_file(ROOT / "data/regions/105A025/fields.gpkg", ignore_geometry=True)[["field_id", "fips"]].set_index("field_id")
wfj = wf.join(g105, how="inner")
by_c = wfj.groupby("fips")[["hls_water_frac_spring", "s1_looks_planting"]].mean()
others = by_c.drop(index="46091")
res["marshall_46091"] = {
    "s1_looks_planting": float(by_c.loc["46091", "s1_looks_planting"]),
    "hls_water_frac_spring": float(by_c.loc["46091", "hls_water_frac_spring"]),
    "other_counties_hls_spring_min": float(others["hls_water_frac_spring"].min()),
    "other_counties_hls_spring_max": float(others["hls_water_frac_spring"].max()),
}

# 6. 97-county LLP top feature gains
tabs = sorted(PROC.glob("table_*.parquet"))
T = pd.concat([pd.read_parquet(p) for p in tabs])
T = T[T.filter(like="L_hv_db").notna().any(axis=1)]
fsa = load_county_crop(2026)
cs = fsa[fsa.fips.isin(T.fips.unique()) & fsa.Crop.isin(["CORN", "SOYBEANS"])].groupby("fips")[["Prevented Acres", "Planted Acres"]].sum()
cs["f"] = cs["Prevented Acres"] / (cs["Prevented Acres"] + cs["Planted Acres"])
T = T[T.fips.isin(cs.index)]
feat = [c for c in T.columns if c.startswith(("L_", "sm", "coh", "s1_water", "hls_water"))]
m97 = fit_llp(T[feat], T.fips, T.acres, cs.f)
tg97 = m97.get_score(importance_type="total_gain")
s97 = sum(tg97.values())
res["llp_97_top_total_gain"] = {k: round(v / s97, 4) for k, v in sorted(tg97.items(), key=lambda x: -x[1])[:10]}

# 7. May 23 HH and HV neighbor-relative medians on core 12 counties
from ppdetect.features import load_radar_long
from ppdetect.labels_v2 import cell_of
fg_utm = gpd.read_file(PROC / "fields.gpkg").to_crs(32614).set_index("field_id")
cen_utm = pd.DataFrame({"x": fg_utm.geometry.centroid.x, "y": fg_utm.geometry.centroid.y})
cell_core = cell_of(cen_utm)
rot_ids_core = fg.index[fg.crop2025.isin([1, 5]) & fg.crop2024.isin([1, 5])]
rad_may23 = load_radar_long()
rad_may23 = rad_may23[(rad_may23.date == "2026-05-23") & rad_may23.field_id.isin(rot_ids_core)].join(cell_core, on="field_id")
for col in ("hv_db", "hh_db"):
    rad_may23[col + "_rel"] = rad_may23[col] - rad_may23.groupby("cell")[col].transform("median")
r23 = rad_may23.set_index("field_id").join(fp[["label", "rel_jun30", "rel_jul"]], how="inner")
lab23 = r23[r23.rel_jun30.notna() & r23.rel_jul.notna()]
res["may23_relative_db"] = {
    "hv_unplanted_rel_med": float(lab23.loc[lab23.label == "unplanted", "hv_db_rel"].median()),
    "hv_planted_rel_med": float(lab23.loc[lab23.label != "unplanted", "hv_db_rel"].median()),
    "hh_unplanted_rel_med": float(lab23.loc[lab23.label == "unplanted", "hh_db_rel"].median()),
    "hh_planted_rel_med": float(lab23.loc[lab23.label != "unplanted", "hh_db_rel"].median()),
}

# 8. Pixel model totals (direct sum vs FSA-base rescaling) and 53,335 optical-window subset rates
px_v3 = pd.read_csv(TAB / "county_validation_pixel_v3.csv", dtype={"fips": str})
sub_53335 = fp[fp.rel_jun30.notna() & fp.rel_jul.notna()].copy()
sub_53335["y"] = (sub_53335.label == "unplanted").astype(int)
by_c53 = sub_53335.groupby("fips").apply(lambda d: (d.acres * d.y).sum() / d.acres.sum())
res["pixel_and_53335_rates"] = {
    "pixel_sum_rot_acres": float(px_v3["pred_acres_rot"].sum()),
    "pixel_fsa_base_scaled_acres": float(px_v3["pred_pp_acres"].sum()),
    "fsa_core12_acres": float(px_v3["Prevented Acres"].sum()),
    "optical_53335_n_fields": int(len(sub_53335)),
    "optical_53335_unweighted_county_mean": float(by_c53.mean()),
    "optical_53335_pooled_acre_weighted": float((sub_53335.acres * sub_53335.y).sum() / sub_53335.acres.sum()),
}

# 9. Partial correlation of 97-county LLP with FSA given 2025 FSA share (exact df = n - 3)
llp_c = pd.read_csv(TAB / "llp_county_predictions.csv", dtype={"fips": str}).set_index("fips")
f25 = load_county_crop(2025)
cs25 = f25[f25.Crop.isin(["CORN", "SOYBEANS"])].groupby("fips")[["Prevented Acres", "Planted Acres"]].sum()
s25 = (cs25["Prevented Acres"] / (cs25["Prevented Acres"] + cs25["Planted Acres"])).reindex(llp_c.index).fillna(0.0)
def _resid(y, x):
    b = np.polyfit(x, y, 1)
    return y - (b[0] * x + b[1])
ry = _resid(llp_c["f"].to_numpy(), s25.to_numpy())
rx = _resid(llp_c["LLP"].to_numpy(), s25.to_numpy())
pr_val = float(stats.pearsonr(rx, ry)[0])
n_p = len(llp_c)
t_stat = pr_val * np.sqrt((n_p - 3) / (1.0 - pr_val ** 2))
res["partial_corr_llp_given_2025"] = {
    "n": int(n_p),
    "df": int(n_p - 3),
    "partial_r": pr_val,
    "exact_p_df_n_minus_3": float(2.0 * stats.t.sf(abs(t_stat), df=n_p - 3)),
}

# 10. LLP vs S1 2026 on 171D066 (Fisher 95% CI, n=10)
nvs = pd.read_csv(TAB / "nisar_vs_s1_2026_171D066.csv")
r_171 = float(nvs.loc[nvs["estimate"].str.startswith("NISAR LLP"), "county_r"].iloc[0])
n_171 = int(nvs.loc[nvs["estimate"].str.startswith("NISAR LLP"), "n_counties"].iloc[0])
z_171 = np.arctanh(r_171)
se_171 = 1.0 / np.sqrt(n_171 - 3)
res["llp_171d066_fisher_ci"] = {
    "r": r_171,
    "n": n_171,
    "ci95_low": float(np.tanh(z_171 - 1.96 * se_171)),
    "ci95_high": float(np.tanh(z_171 + 1.96 * se_171)),
}

# 11. 97-county crop-mix imbalance & same-crop normalization (exact harmonized windows)
from ppdetect.harmonized import BEHIND_JUL, BEHIND_JUN30, region_fields
from ppdetect.region import Region, load_s2_long_region
T_idx = set(T.index)
same_parts, raw_parts = [], []
for reg in sorted(T.region.unique()):
    r = Region(reg)
    fg_reg_path = (PROC / "fields.gpkg") if reg == "033A025" else (ROOT / f"data/regions/{reg}/fields.gpkg")
    g_raw = gpd.read_file(fg_reg_path, ignore_geometry=True)[["field_id", "crop2025", "crop2024", "fips", "acres"]].set_index("field_id")
    meta_r, cell_r = region_fields(r)
    meta_r["crop2025"] = g_raw.loc[meta_r.index, "crop2025"]
    if reg == "033A025":
        s2_r = load_s2_long()
    else:
        s2_r = load_s2_long_region(r)
    if s2_r.empty:
        continue
    good = s2_r[s2_r.clear].groupby("date").size()
    good = good.index[good >= 0.2 * s2_r.field_id.nunique()]
    d = s2_r[s2_r.clear & s2_r.date.isin(good) & s2_r.field_id.isin(cell_r.index)].join(cell_r, on="field_id").join(meta_r[["crop2025", "fips", "acres"]], on="field_id")
    d["full_id"] = reg + "_" + d.field_id.astype(str)
    # neighbor medians over ALL rotation fields in the cell, as the label rule does (ppdetect.harmonized.labels_harmonized);
    # only then restrict to the modeled fields
    d["ndvi_rel_all"] = d.ndvi - d.groupby(["date", "cell"]).ndvi.transform("median")
    d["ndvi_rel_same"] = d.ndvi - d.groupby(["date", "cell", "crop2025"]).ndvi.transform("median")
    d = d[d.full_id.isin(T_idx)]
    if d.empty:
        continue
    def _w(col, a, b):
        m_ = (d.date >= a) & (d.date <= b)
        return d[m_].groupby("field_id")[col].mean()
    out_r = pd.DataFrame({
        "a_jun": _w("ndvi_rel_all", "2026-06-26", "2026-07-05"),
        "a_jul": _w("ndvi_rel_all", "2026-07-08", "2026-07-22"),
        "s_jun": _w("ndvi_rel_same", "2026-06-26", "2026-07-05"),
        "s_jul": _w("ndvi_rel_same", "2026-07-08", "2026-07-22"),
    }).join(meta_r[["crop2025", "fips", "acres"]])
    out_r = out_r.dropna(subset=["a_jun", "a_jul", "s_jun", "s_jul"])
    out_r["y_all"] = ((out_r.a_jun < BEHIND_JUN30) & (out_r.a_jul < BEHIND_JUL)).astype(int)
    out_r["y_same"] = ((out_r.s_jun < BEHIND_JUN30) & (out_r.s_jul < BEHIND_JUL)).astype(int)
    same_parts.append(out_r)
sc_df = pd.concat(same_parts)
sc_share = sc_df.groupby("fips").apply(lambda d_: (d_.acres * d_.y_same).sum() / d_.acres.sum())
sc_j = cs.join(sc_share.rename("s"), how="inner")
res["within_crop_labels_97"] = {
    "n_fields": int(len(sc_df)),
    "n_counties": int(len(sc_j)),
    "all_rot_exp_soy_rate": float(sc_df.loc[sc_df.crop2025 == 1, "y_all"].mean()),
    "all_rot_exp_corn_rate": float(sc_df.loc[sc_df.crop2025 == 5, "y_all"].mean()),
    "same_crop_exp_soy_rate": float(sc_df.loc[sc_df.crop2025 == 1, "y_same"].mean()),
    "same_crop_exp_corn_rate": float(sc_df.loc[sc_df.crop2025 == 5, "y_same"].mean()),
    "same_crop_county_r": float(stats.pearsonr(sc_j.f, sc_j.s)[0]),
}

# 12. CDL vs FSA per-county diffs in 171D066 2019, NISAR granule sizes, Barnes overlap, Forecast true-base vs known-base
s19_c = pd.read_csv(TAB / "s1_171D066_2019_counties.csv")
cdl_diffs = s19_c["cdl_share"] - s19_c["fsa_share"]
cdl_lvl = pd.read_csv(TAB / "cdl_vs_fsa_level.csv")
row_171 = cdl_lvl[(cdl_lvl.region == "171D066") & (cdl_lvl.year == 2019)].iloc[0]
gpkg_n = gpd.read_file(PROC / "nisar_gcov_james_2026.gpkg")
f25 = gpkg_n[(gpkg_n["track"].astype(int) == 33) & (gpkg_n["frame"].astype(int) == 25) & (gpkg_n["dir"] == "A")]
cty_g = gpd.read_file(PROC / "study_counties.gpkg")
u25 = f25.to_crs(cty_g.crs).geometry.union_all()
barnes_frac = float(cty_g.loc[cty_g.fips == "38003", "geometry"].iloc[0].intersection(u25).area / cty_g.loc[cty_g.fips == "38003", "geometry"].iloc[0].area)
fcp = pd.read_csv(TAB / "forecast_county_preds.csv")
j5 = fcp[fcp.cutoff == "Jul 5"]
col_comb = [c for c in j5.columns if "combined" in c and "snow" not in c][0]
yr_f = j5.groupby("year").apply(lambda d_: pd.Series({"fsa": d_["Prevented Acres"].sum(), "known": (d_[col_comb] * d_["base_known"]).sum(), "true": (d_[col_comb] * d_["base"]).sum()}))
res["misc_checks"] = {
    "cdl_171d066_2019_county_diff_min": float(cdl_diffs.min()),
    "cdl_171d066_2019_county_diff_max": float(cdl_diffs.max()),
    "cdl_171d066_2019_county_diff_mean": float(cdl_diffs.mean()),
    "cdl_171d066_2019_regional_diff": float(row_171.cdl_fallow_acres_share - row_171.fsa_pp_share),
    "nisar_all188_median_gb_dec": float(gpkg_n.size_mb.median() / 1000.0),
    "nisar_core18_min_gb_dec": float(f25.size_mb.min() / 1000.0),
    "nisar_core18_max_gb_dec": float(f25.size_mb.max() / 1000.0),
    "nisar_core18_median_gb_dec": float(f25.size_mb.median() / 1000.0),
    "barnes_38003_overlap_frac": barnes_frac,
    "forecast_seed0_r_true_base": float(stats.pearsonr(yr_f.fsa, yr_f.true)[0]),
    "forecast_seed0_r_known_base": float(stats.pearsonr(yr_f.fsa, yr_f.known)[0]),
}

OUT.write_text(json.dumps(res, indent=2) + "\n")
print("wrote", OUT)
