# Fact sheet: every number for the write-up, with where it came from

All results are out-of-county (each county predicted by a model trained on the other 11) unless noted.
Source files are in `outputs/tables/`.

## Problem and context
| Fact | Value | Source |
|---|---|---|
| 2019 record PP acres (US) | 19.6M | CRS R46180 |
| 2019 PP indemnities | about $4.2B | CRS R46180; FSA |
| 2026 PP acres, US, all crops | 3,480,888 | FSA crop acreage, as of Nov 5, 2026 (`02_fsa_explore.py`) |
| 2026 worst state | North Dakota, 618,767 ac | same |
| Study counties PP, all crops | 271,851 ac | same |
| Study counties PP, corn+soy | 255,420 ac (corn 197k, soy 58k) | same |
| FSA first 2026 data release | Aug 12, 2026 | FSA Crop Acreage Data page (2026 schedule: Aug 12, Sep 11, Oct 9, Nov 10, Dec 10; no January date listed yet, though the 2025 crop year had a Jan 12, 2026 file) |
| Final planting dates ND/SD | corn May 25–31, soybeans Jun 10 | DTN (2025 article); confirm with RMA 2026 |

## Data
| Item | Value |
|---|---|
| NISAR acquisitions used | 18 (Mar 12 – Oct 14, 2026), track 033 ascending, frame 025, every ~12 days |
| NISAR file size | core-frame files 6.6–7.5 GB each (median 7.3; "about 7 GB"); about 6 GB kept in all (6.19 GB of grids and field statistics). The old "about 60 GB read" has no record outside the notebook (Dec 10) |
| Grid | 20 m, 12,032 x 13,568 px, UTM 14N; 97.3% valid over counties |
| Sentinel-2 days | 54 (May 16 – Sep 29); clearest: Jun 30, Jul 13, Jul 18, Aug 7, Aug 27, Sep 8 |
| Fields (USDA CSB 2018–2025) | 205,399 polygons, 82,615 farmed fields (4.07M ac); 56,300 corn/soy rotation (2.93M ac) |
| Labeled rotation fields (v3) | 53,335 with clear optical data; 3,092 "behind neighbors" (5.8%) |

## Key findings
1. **"Never green" fails.** Only 223 fields (7,744 ac) never greened up, against 271,851 FSA PP acres.
   PP fields green up later (cover crops, weeds).
2. **Absolute greenness is confounded** by regional moisture and crop mix: county correlation with FSA
   was −0.82 (rotation fields; −0.75 across all cropland fields). Corrected Dec 10 from "about −0.9".
3. **"Behind the neighbors at the end of the planting window" works.** Optical labels vs FSA county share:
   r = 0.90 (`results_v3.json`, county_optical_label_share).
4. **Radar alone reproduces it (field model v3):**
   - county share r = **0.90** (95% CI 0.69–0.98; Spearman 0.88) (`robustness_v3.json`)
   - acres: predicted 185k vs FSA 255k; r = 0.96; mean abs. error 7,300 ac per county. Acres = each county's estimated
     share x its FSA corn+soy base (planted + prevented) from the same 2026 report (`13_robustness.py`); the same for the
     pixel model (357k) and the 97-county totals (1.66M, 530k, 322k). Using the scored fields' own acres instead: 128k. The photo labels themselves mark
     4.3% of each county's corn/soy acres on average vs FSA's 5.1% (`results_v3.json`, county_optical_label_share
     mean_share 0.0427 vs fsa_mean_share 0.0513), so part of the undercount is inherited from the labels
   - seeds: 0.904 ± 0.004; label thresholds −0.20 to −0.35: r = 0.76–0.91; at the loosest threshold tested (−0.15),
     r falls to 0.53–0.77 (`label_threshold_sensitivity.csv`)
   - field level (all rotation fields): ROC-AUC 0.95, PR-AUC 0.56, precision 0.67, recall 0.38 at 0.5
   - clear-cut fields only (v2): F1 0.90, PR-AUC 0.96
5. **Pixel model (partial fields):** county share r = **0.94** (Spearman 0.94); acres 357k vs 255k
   (overcounts). Field model undercounts. FSA falls between them. (`results_pixel_v3.json`)
6. **Early warning:** county r = 0.79 with radar through May 31; 0.86 by Jun 29; 0.88 by Jul 11
   (`time_to_detect_county_v3.csv`). Data delivery (step 55, `nisar_033A025_production_dates.csv`, NASA CMR ProductionDateTime): this
   frame's 2026 passes Mar 12 - Jun 16 were all produced on Aug 10, 2026; from Jun 28 on, 2-12 days after each pass. So
   in 2026 itself the early estimate was not possible; the ~3-week lead assumes delivery within days. With this year's labels
   (photos to Jul 19) the earliest estimate is about Jul 20; the 97-county July 5 number (0.79) uses other counties' same-year
   FSA totals, so it is not an early warning. Say "the signal is there by late June", never "ready by Jul 5" (Dec 10). On May 23, future-PP fields were about +4 dB (HV) and +3.5 dB (HH)
   brighter than their neighbors: radar saw the soaked soil.
7. **Baselines:** simple radar rule (HV 3 dB below neighbors in July): county r = 0.76. Field history
   alone (past fallow years): ROC-AUC 0.59.
8. **Most important radar features:** HV relative to neighbors on Jul 22 and in July overall; HV and HH
   relative on May 23 (`feature_importance_v3.csv`).

8b. **The model's design** (`model_design.json`, step 54; step 9c's settings): XGBoost, **400 trees**, up to **5** questions
   deep, learning rate 0.05, 80% row and column sampling; **107** radar inputs per field (leaf/HV and soil/HH echo on 18
   passes, raw and vs neighbors = 72; 35 month averages and season summaries). Final 12-county model, share of total gain:
   leaf echo vs neighbors Jul 22 **19.5%**, May 23 **14.4%**, July average 5.5%, soil echo vs neighbors Jul 10 5.1%; inputs
   compared with the neighbors **70%** of the total. Dickey County's model (other 11 counties): 46,351 training fields,
   2,303 examples of unplanted; starting chance 5.0%; 6,988 Dickey fields, acre-weighted estimate 8.4% (FSA 12.75%);
   rebuilt exactly (max difference 0 from step 9c). Website examples: fields 56222 (68 ac, 98%), 23359 (69 ac, <1%),
   22469 (156 ac, 50%).
   3D view on the model page (`site/assets/model3d.js`, step 54): of the 6,988 Dickey fields, **514** have a chance
   above 50%: **399** on the camera's unplanted list, **2** on its planted list, **113** the camera couldn't call. Of the
   **789** fields on the unplanted list, 399 are above 50%.
9. **Other satellite data, same out-of-county test** (`sensor_comparison.csv`, `signal_timeline.csv`):
   - NISAR L3 soil moisture alone: county r 0.94 (Spearman 0.98), but field PR-AUC only 0.41 (200 m is too coarse).
   - NISAR 12-day InSAR coherence alone: county r 0.96; Apr 29→May 11 pair separates PP fields with AUC 0.81
     (they stayed untouched while neighbors were planted).
   - All NISAR combined (L + SM + water + coherence): county r 0.95 (Spearman 0.97), field ROC-AUC 0.955, PR-AUC 0.60.
   - SM + coherence: county r 0.97 (Spearman 0.99).
   - OPERA surface water (DSWx): no help (county r −0.28; field AUC ~0.5). PP fields were waterlogged, not ponded.
   - Pre-season (data through Apr 30): soil moisture r 0.91 but unstable date to date (the plain county
     average flips from +0.89 to −0.68 between Apr 5 and Apr 17): a risk signal, not validated.
   - 12 counties only: these differences were not tested for significance and may be due to chance. The ~100-county expansion is the test.

10. **L-band (NISAR) vs C-band (Sentinel-1)** (`sensor_comparison.csv`, `l_vs_c_timeline.csv`, fig 9):
   county r vs FSA, L vs C: full season 0.90 vs 0.85; through Jun 30 0.86 vs 0.73; through May 15 0.79 vs 0.68;
   through Apr 30 0.77 vs 0.56 (Pearson). By Spearman the two are close and C is slightly higher at three of four horizons
   (0.88 vs 0.86 full; 0.87 vs 0.91 Jun 30; 0.80 vs 0.78 May 15; 0.78 vs 0.76 Apr 30): say "higher correlation", not "better at every
   horizon" (Dec 10). C has the higher field PR-AUC (0.66 vs 0.56), but only because C-band VH on Jul 2
   nearly copies the optical label (AUC 0.98 inverted). With label-window dates removed: C county r 0.77 /
   PR-AUC 0.42; L county r 0.91 / PR-AUC 0.43 (re-run Dec 4 as a table: `l_vs_c_no_label_window.csv`, step 24b,
   radar dates Jun 26 - Jul 22 removed: L 0.912 / 0.430, C 0.773 / 0.423; with all dates L 0.904, C 0.854).

11. **Scaling to 97 counties / 13 frames / 293,513 fields** (`llp_results.csv`, `multiregion_results.csv`, fig 10):
   - Optical-label model: county r 0.21, predicted 1.66M acres vs FSA 555k. **Doesn't transfer.**
   - LLP (learned from other counties' FSA totals): r **0.77** (CI 0.61–0.90), Spearman 0.86, MAE 1.07 share
     points, acres r 0.89, 530k vs 555k acres. Leave-one-frame-out r 0.48.
   - Geography baseline (neighbors' same-year FSA): r 0.76, Spearman 0.89, MAE 1.39, acres r 0.81. Not available in real time.
   - Top LLP inputs: July soil moisture (absolute), August HH, spring DSWx water fraction, planting-window HH−HV and coherence.
   - LLP's field map is not meaningful (field AUC ≈ 0.5 vs labels): it's a county estimator.

12. **Forecast from past years only** (`forecast_multiyear.csv`, fig 11): SMAP L4 + FSA 2015–2025, 206 counties with data;
   scored on the 193–195 per year with at least 5,000 corn+soy acres (column n).
   Yearly totals, data through Jul 5: r 0.88 ± 0.03 over 5 seeds (8 years: 95% CI 0.48–0.98; 2019: 4.6M vs 5.7M, the five-seed mean; 4.9M is seed 0 only, as drawn in the journal's fig 11; the site chart and slide 13 draw the five-seed mean);
   history baseline r −0.85. Forecast vs history, county error: 3.9 vs 5.8 pts, better in 6 of 7 years (paired t p = 0.03).
   (Acres use each county's *previous-year* corn+soy base, since this year's base comes from the same FSA report.)
   SMAP + history county pattern 2019–2025: r 0.42 (Jul 5) to 0.46 (Jun 10), 5-seed means (vs history 0.38). Same-year NISAR LLP + last year's FSA: r 0.82, MAE 0.92 pts
   (partial r of LLP given last year 0.42, p = 1.5e-5). LLP + county median share 2015–2025: **r 0.84**, MAE 0.99 (`llp_history_blend.csv`). Both blends beat LLP alone (bootstrap
   r gain +0.07 [0.02, 0.13] and +0.05 [0.01, 0.10]); median vs last year is not distinguishable.
   **+ NASA GPM IMERG rainfall** (Late Run, `imerg_county.parquet`): county pattern 2019–2025 r **0.48** (Jul 5, 5-seed mean ± 0.002;
   2019: 0.66); combined two-stage forecast (rain-model pattern scaled to SMAP total): MAE **3.9** pts (SMAP + history 4.3,
   history 5.8), yearly totals still r 0.88. Seed check: `forecast_seed_check.csv`. **Caution:** vs SMAP + history the rain
   model is better in 5 of 7 test years (+0.06 r, −0.46 MAE) but not significant with 7 years (p = 0.25 / 0.14).
13. **VIIRS greenness doesn't help** (negative result): county r 0.38 vs 0.42 without (5 seeds; worse in 5 of 7 years, p = 0.36);
   2019 total 1.9M vs 5.7M. Low greenness
   happens in droughts (2017, 2021, 2024) too, so greenness alone can't tell "dry crops" from "no crops".
   Snowpack (NOAA SNODAS) also adds nothing (county r 0.48 -> 0.43): SMAP soil moisture already sees the meltwater.
14. **Marshall County, SD** (FSA 16%; main 97-county model (LLP) 2.8%, neighbor baseline 4.4%, SMAP 2.1%, forecasts 1-6%,
   but the camera-label model 11.1%; `llp_county_predictions.csv`, `forecast_2026_counties.csv`; so not "every model 2-4%"): chronic PP county (28/45/29% in 2019/20/22; long-run mean 12%); its NISAR frame starts
   Jun 21 (after spring ponding); Sentinel-1 water maps (OPERA DSWx-S1) had ~1.5 valid looks in the planting window; optical water shows the most
   spring ponding in the frame (1.6% of field area vs 0.1–0.5%).

15. **Flood year 2019 with Sentinel-1** (`s1_171D066_2019_*.csv`, fig 12A; region 171D066, 10 SD counties, 36,686 fields):
   USDA CDL 2019 fallow share vs FSA PP share, county r **0.989** (independent field truth). Leave-one-county-out radar:
   field AUC **0.95–0.96**, county r **0.88** (neighbor-relative; 10 counties, 95% CI 0.56–0.97). Neighbor comparison still works with 36% unplanted.
   Replicated in two more regions: 070D067 (5 SD counties, 55% PP) AUC 0.98–0.99, r 0.97–0.98; **105A024** (16 MN + 8 SD
   counties, 91,684 fields, 17% PP) AUC 0.98–0.99, r **0.95–0.96** (CDL vs FSA r 0.985; `s1_105A024_2019_*.csv`, figS_s1_105A024).
16. **Across years** (`s1_cross_<region>_*.csv`, fig 12B–C, figS_s1_070D067): train on one year, apply to the other with
   no new labels: field AUC 0.91–0.98. With EM prior-shift correction (all features), 171D066: 2020→2019 county r 0.91,
   37.9% vs FSA 34.4%; 2019→2020 r 0.32, 19.0% vs 18.8% (counties only span 9–25%). **Replicated in region 070D067**
   (5 SD counties, 2019 PP 55%): flood-year field AUC 0.98–0.99, county r 0.97; 2019→2020 r 0.91 (3.8% vs FSA 4.6%);
   2020→2019 r 0.95 (41% vs 55%: EM helps but under-corrects extreme shifts). **Third region 105A024:** 2020→2019 r 0.94
   (13.1% vs 16.7%); 2019→2020 r 0.63 (6.4% vs 1.3%) with corn/soy-vs-fallow labels, **r 0.85 (0.4% vs 1.3%) with all crops
   as "planted"**. Why: 45% of the acres falsely flagged in the three worst counties grew small grains in 2020 (cut in July,
   so they look unplanted to late-summer radar; `s1_false_alarm_crops_105A024.csv`). Neighbor-relative transfer: poor in
   171D066, fine in 070D067 and 105A024 (use all features).
17. **Past years → 2026 (near-zero year, FSA 2.2%)** (`s1_cross_171D066_2019+2020_to_2026*.csv`): S1 model trained on 2019+2020
   with all crops as "planted": county r 0.70 (vs 0.45 with corn/soy-only labels), but the overall rate is off
   (6.8% uncorrected; EM collapses to 0%). Same counties, NISAR LLP: r 0.83, 1.4%. Radar gives the pattern; the level
   needs another source. Regions 070D067 and 105A024 have FSA 2026 near 0% (0–0.1% and 0–1%): every method gets the level
   (0.0–0.6%), and there is no pattern to score (county sd < 1 point).

18. **No labels from the estimated year** (`two_stage_*.csv`, fig 13; 117 county-years in SD/MN, 2019/2020/2026, 3 regions):
   county history r −0.15 (error 11.6 pts); past-years forecast r 0.80 (5.7); Sentinel-1 trained on another year's USDA map
   + EM rate r **0.95 (3.5)**; radar pattern × average level r 0.96 (3.4). EM is best in big years, the forecast in small ones;
   in 105A024 2019, where the forecast's level was about right, radar pattern × forecast level was best (14.6% vs 16.7%, error 2.9).
   **Caution:** pooled r mostly rewards getting each year's level right, and the pooled error dropped from 5.5 to 3.5 mostly
   because the third region adds 72 low-share county-years. The fair *pattern* number is r within each region-year (7 with
   spread, sd > 1 pt): radar + EM **0.81** on average, forecast 0.42, history 0.33.

## Figure captions (draft; rewrite in your own words)
- **Fig 1:** Study area, 12 counties shaded by FSA 2026 corn+soy PP share; dashed line = NISAR coverage.
- **Fig 2:** Median radar and optical values relative to 10 km neighbors for on-time vs behind fields.
  Soaked fields light up on May 23. Behind fields stay 2–3 dB darker in HV all summer and are about
  0.4 NDVI behind by mid-July (median −0.39 on Jul 11; −0.29 on Jun 30, the label date), then catch up in August
  (cover crops and weeds). Corrected Dec 4: this line said "0.4 on Jun 30", a misreading of fig2 (outputs/tables/site_signatures.csv).
- **Fig 3:** County validation: predicted vs FSA PP acres; each county predicted by a model that never saw it.
- **Fig 4:** How early radar can tell, at county and field level, vs. FSA's first data release.
- **Fig 5:** Map of P(not planted) for 56,000 corn/soy fields.
- **Fig 6:** 20 x 20 km close-up in Dickey County: NISAR color composite and model probabilities.
- **Fig 7:** Pipeline diagram.
- **Fig 8:** (A) For each date, how well each NISAR signal (backscatter, soil moisture, coherence)
  separates PP fields from planted neighbors. (B) County agreement with FSA for each combination of inputs.
- **Fig 9:** NISAR L-band vs Sentinel-1 C-band. (A) Cross-pol backscatter vs neighbors on each date. C-band
  nearly copies the optical label in early July, then flips (weeds and cover crops look leafy). (B) County
  agreement with FSA at four horizons: L-band is ahead at every one.
- **Fig 10:** 97 held-out counties: predicted vs FSA PP share for the optical-label method, LLP, and the
  geography baseline.
- **Fig 11:** Forecasting from past years only. (A) Yearly PP totals in ND+SD+MN: FSA vs a forecast made with
  data through Jul 5 vs the average of past years. (B) County-level correlation per year.

**Fig 12 (draft caption).** Does the radar method work in a flood year, and can a model trained in one year be reused
in another? Sentinel-1 radar (NISAR didn't exist in 2019) in 10 South Dakota counties. A: 2019, each county predicted by a
model that never saw it, vs FSA (r 0.88); USDA's crop map (grey) follows FSA's county pattern almost perfectly (r 0.99,
though it counts about 9 points less here), which is why we can use it as field-level truth for the pattern. B, C: trained on one year, applied to the other with no new labels; the unplanted rate is
re-estimated from the model's own predictions.

**Fig 13 (draft caption).** Can we estimate prevented planting for a year without any of that year's ground data? Each dot
is a South Dakota or Minnesota county in 2019, 2020 or 2026. Looking only at a county's past (A) fails, because the years that matter are
the unusual ones. A forecast from soil moisture and rainfall (B) gets small years right but can't reach the extreme 2019
counties. A radar model trained on a different year's USDA crop map (C) gets the level roughly right in big years (too low
in small ones) and, within a year, picks out which counties are hit hardest (r 0.81 inside a region-year vs 0.42 for the forecast and 0.33 for history; on each panel).

## Limitations (say these out loud; judges respect it)
- Flood-year and cross-year radar tests cover 3 regions in SD and MN (39 counties) and 3 years; Sentinel-1 C-band, not NISAR.
  2026 is near 0% in two of the three regions, so the near-zero-year *pattern* is tested in only one (171D066).
- With no same-year labels, the overall *level* in extreme years is not solved (forecast too low in 2019; EM too low in small years).
- USDA's fallow map undercounts FSA by 1–9 points by acres (9 in region 171D066, 2–3 in 070D067, 1–3 in 105A024; `cdl_vs_fsa_level.csv`),
  so it's a pattern label, not an exact count.
- Labels are an optical proxy, not field-level truth. Field-level FSA data is confidential.
  CDL 2026 (early 2027) gives a field-level fallow/idle check.
- 1 season. Field-level method validated only in the original 12 counties; county method on 97.
- The field-label rule did not transfer to new regions (late planting and crop mix look the same to optical).
- NISAR data used is from the "provisional" collection (NISAR_L2_GCOV_PROVISIONAL_V1). NASA released validated data on
  Nov 6, 2026, but it covers L-band passes from Oct 21, 2026 on (science.nasa.gov/mission/nisar), so the study passes
  (Mar 12 - Oct 14) exist only as provisional data for now.
- The label threshold was informed by county data; the result holds for thresholds −0.20 to −0.35 (r 0.76–0.91) but
  weakens at −0.15 (r 0.53–0.77).
- Transfer across years is tested only with Sentinel-1 C-band in 3 regions (NISAR has one season so far).
- The NISAR county model (LLP) drops from r 0.77 to 0.48 when a whole NISAR frame is held out: part of its skill comes
  from neighboring counties imaged on the same dates.
- Correlations over 5–10 counties are fragile: the same forecast's r for one 10-county region-year moved from 0.61 to 0.31
  after a re-run. Over ~195 counties it is stable (5 seeds: per-year r sd ≤ 0.04). Quote many-county numbers, or within-year
  numbers averaged over several region-years; pooled numbers across years mostly measure the yearly level.
- The multi-year forecast has only 7 test years (2019–2025) trained on 4–10 years; rainfall's gain is not significant yet.
- 2026 FSA numbers are the Nov 5 data (released Nov 10); FSA updates monthly and finalizes in January 2027.

## Simulation page (simulate.html, Dec 15, 2026)
Source: school_report/sim_school.py (tests A, B); the page repeats them in the browser (site/js/simcore.js) on the fields in
site/assets/sim/data.js (scripts/60_sim_assets.py). At the default settings (T = 3 dB, all 12 counties, 110 fields per area):
- 54,412 of the 54,414 scored fields in the 12 counties have a July radar echo and are used (the other two count only in the
  rule's acre totals); 381 real 10 km areas give the cell-to-cell offsets; 110 fields is the real median per area.
- Real-data rule, T = 3 dB: pattern match r 0.76 (0.759), 212,013 acres flagged vs 255,422 FSA reported. The report's table gives
  212,034 acres; the 21-acre difference is the page storing each echo to 0.001 dB.
- False-alarm floor 5% (5.3% in the report, 4.8-5.1% across browser runs); the neighbor rule's average estimate falls more than
  5 points below the truth at about 10% of acres truly unplanted (11.5% of fields set unplanted), Dickey's own fields about 15% of acres (17% set).
- 2026 FSA shares of the 12 counties: 1.1% to 12.8%. 2019 flood: Hutchinson County, SD, 69% (site: counties page).
