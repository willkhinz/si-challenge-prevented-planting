# Consolidated Verification Findings — `paper/journal_v2/`

This log is maintained ONLY by the OpenCode main coordinator agent (`ses_da285731affeyWgdIgjhhhts5v`) and read every ~45 minutes to apply verified fixes to `/Users/whinz/SI/paper/journal_v2/`. Subagents must NOT read this file.

## Round 1 (baseline fixes applied to `journal_v2` at 2026-12-09 18:32 PST)
Fixes applied from Round 1 (10 OpenCode subagents on `paper/journal/`):
- `00_abstract.tex`: Clarified Sentinel-1 transfer ROC-AUC 0.91–0.98 is across 2019–2020 (not 2026).
- `01_introduction.tex`: Added Special Provisions to 7 CFR 457.8 late-planting note; clarified 2019–2026 forecast inputs (including tested VIIRS/SNODAS).
- `02_data.tex`: Replaced unbacked Ohio wet-May note with verified `ohio_pp_2026.csv` counts; fixed 206-county/2015–2026 input domain vs 193–195/2019–2026 forecast domain; clarified 17 of 18 coherence pairs are 12-day and 1 is 24-day (Jul 22–Aug 15); updated OPERA RTC-S1 archive to 2016; added Sep 8 (93%) to clearest S2 days; replaced unrecorded `99.9% masked`; clarified FSA independence applies to satellite inputs (not history); referenced `tab:data` and `tab:acq`.
- `03_methods.tex`: Replaced unrecorded 60 GB/5.9 GB with measured `6.19 GB` on disk; documented August NaN default in never-green rule; clarified Jun 29–Jul 1 and Jul 12–19 optical averaging windows; explained 56,300 -> 54,414 -> 53,335 breakdown; specified the 3 timeline signals (+ S1 VH); clarified same-track vs cross-track dates/orbits; changed coherence "after July" to "from July 29 onward"; corrected Newton step to first-order delta-method approximation; generalized provenance wording with `verify_stats.py`.
- `04_results.tex`, `make_tables.py`, `make_figures_journal.py`: Fixed Aug max NDVI <= 0.45 correlation (`-0.82`); fixed `4.3%` denominator (`all modeled rotation acres` in text & `tab:counties` caption); fixed C-band Aug–Sep AUC (`0.55--0.84` vs Sep `0.72--0.84`); updated crop-mix numbers (`11.3% vs 1.8%`, within-crop `1.8% vs 4.8%`, `r=0.39`) and 97-county LLP top gains (`31.9%, 15.8%, 12.8%, 5.2%`); fixed reversed `+0.05` / `+0.07` blend gain pairing; fixed `070D067` `0--0.13%` and `0.00--0.22%` near-zero level claim; updated workflow diagram label and `tab:scale` caption.
- `05_discussion.tex`, `06_backmatter.tex`: Clarified 93 counties with labels for `r=0.28`; added OPERA water to `tab:when` LLP row; replaced unpreserved 0.61 story and fixed 5-seed SD vs spread (`sd <= 0.04`, spread up to `0.10`); updated AI-use & provenance section honestly for `journal_v2`.

---
## Round 1 verifier 10 follow-up (References & appendix), checked against `journal_v2`
Items from the frozen `journal/` report that still exist verbatim in `journal_v2` (all minor):
1. ~~Clark/Beadle label shares~~ **RETRACTED - not stale.** Wave 3 re-checked: the label shares reproduce from `data/processed/multiregion_predictions.parquet` (Clark 46025: 14.2% by field count, 13.5% acre-weighted; Beadle 46005: 12.2%). The `11.3%` / `11.4%` values in `multiregion_county_validation.csv` and `llp_county_predictions.csv` are model-predicted shares, a different quantity. No change needed.
2. `02_data.tex:48`: "Each file is about 6.8 GB" - core-frame GCOV granules are 6.59-7.47 GB (mean ~7.2 GB).
3. `02_data.tex:5`: "three nested sets of counties" - four sets are then described (core, expansion, past-year regions, forecast domain).
4. `07_appendix.tex:21`: glossary "Leave one county out" describes the core-area test only; the 97-county LLP validation uses ten county folds.
5. `refs.bib`: `imerg` and `opera` @misc entries use access year 2026 while DataCite gives publication years 2023/2023/2024 (DOIs resolve); several DOI-bearing entries omit a `doi` field (style).
6. `04_results.tex:33`: "about 3.5 dB brighter in HH" on May 23 - no HH series is stored in any output table (HV +3.90 dB is in `site_signatures.csv`).
7. `04_results.tex:312`: LLP interval `0.42-0.96` is not stored in a table (`nisar_vs_s1_2026_171D066.csv` has r 0.83 and 1.4%).
8. `04_results.tex:231`: partial r 0.42 reproduces (0.424); recomputed p with 2025 shares is 1.6e-5 vs quoted 1.5e-5.

Already fixed in `journal_v2` (no action): never-green correlation (-0.9 -> -0.82), crop-mix numbers, LLP top gains, blend-gain pairing, near-zero level wording, 070D067 0-0.13% range.

## Wave 2 report (15 verifiers on `journal_v2`, 2026-12-09)
Pass counts: 10 PASS (scopes 1, 2, 5, 6, 7, 8, 9, 10, 12, 13), 5 FAIL (scopes 3, 4, 11, 14, 15).

### FAIL findings
1. **UNVERIFIABLE** - `02_data.tex:10-11`: "under 1% ... (and 20 of 25 northwestern counties)". 70 of 89 reproduces from `ohio_pp_2026.csv`, but no artifact defines the 25 northwestern counties; the documented NW Ohio box has 20 counties (19 under 1%), and any plausible 25-county NW rectangle gives 22-24. Correction: document the county list or drop the parenthetical.
2. **ERROR / MISLEADING** - `03_methods.tex:161`: "A county's unplanted acreage is the sum of pixel probabilities times the pixel area." `scripts/12b_pixel_model_v3.py:103` computes that sum (231,173 ac total), but the reported figure is `pred_share x FSA base` (`12b:107`) = 357,110 ac (`results_pixel_v3.json`, `tab_counties` caption). `04_results.tex:71-72` "estimated 357,110 acres, more than FSA reports" holds only for the base-scaled number (231,173 is below FSA's 255,420). Correction: describe the share as mean pixel probability and acreage as share x FSA base, or report the pixel-area sum and revise Results.
3. **MISLEADING** - `04_results.tex:16`: "(4.3% across the 53,335 fields with clear observations in both optical windows)". 4.3% is the unweighted mean of the 12 county shares; pooled acre-weighted over the 53,335 fields it is 5.05% (5.8% by count). Correction: "4.3% on average across counties" or "(5.0% pooled, acre-weighted)".
4. **ERROR** - `make_figures_journal.py:141-144,250-252` (Figure 11 panel C, page 25): `ylim(0, 0.6)` clips Beadle County at 0.6575 (`s1_cross_171D066_2020_to_2019_counties.csv`, `all | cross-year + EM prior shift`). Correction: raise to 0.7 or derive the limit from the data and rebuild.
5. **MISLEADING** - `04_results.tex:320-324` (Figure 11 caption): "counts about 9 points fewer acres". CDL - FSA per county is -3.4 to -12.5 points, mean -7.6, median -6.9 (`s1_171D066_2019_counties.csv`; pattern r 0.99). Correction: "about 8 points fewer on average, 3-13 across counties".
6. **MISLEADING** - `00_abstract.tex:6,13`: "independently and early ... 0.86 using radar acquired through June 29". Thresholds were chosen with FSA shares in view (`03_methods.tex:94-95,168-169`), and 0.86 was not available on June 29 (labels need Sentinel-2 through July 19; the 2026 spring files were produced August 10: `04_results.tex:144-148`, `tab_acq`). Correction: qualify both claims in the abstract.
7. **MISLEADING (minor)** - `01_introduction.tex:77-78`: "every result evaluated on counties, frames, regions or years the model did not see". Contradicted by the threshold exception and by the all-12-county feature-gain / Dickey probability panels (`04_results.tex:116-119,127-128`). Correction: add "except the one-time label threshold" or drop "every".
8. **MISLEADING (minor)** - `01_introduction.tex:26`: "The main independent, wall-to-wall map of U.S. cropland, the CDL". `05_discussion.tex:104-106` and `03_methods.tex:299-301` say CDL is partly trained on FSA reports. Correction: qualify "independent".

### Notes worth an opportunistic fix (non-errors)
- `04_results.tex:157` prints 0.955 where `tab_products.tex` prints 0.95 (both round correctly); `tab_counties` rounded rows do not add to printed totals (255,422 vs 255,420; 185,431 vs 185,432; 357,109 vs 357,110) - consider a rounding footnote.
- `main.tex:14` still gives the frozen v1 build path (`paper/journal`).
- `outputs/tables/feature_importance_v3.csv` disagrees with the prose (10.2/7.6/5.0/3.2, relative 59.3) while `data/processed/xgb_radar_v3.json` and `model_design.json` reproduce the prose (19.5/14.4/5.5/5.1, relative 70.1): the CSV is stale or differently normalized and should be regenerated.
- `02_data.tex:5` "three nested sets" (four are described); `:48` 6.8 GB is nominal (catalog median ~7.1); `:9` "all twelve lie inside" is loose (Barnes 99.0%).
- `03_methods.tex:301` "final" FSA share is the Nov 5 release for 2026; `:189` "monthly means" are seasonal-window means.
- `05_discussion.tex:54` "within days" (12 days for the June 28 pass); `:66` "Sentinel-2 to mid-July" (July 19); `:101-102` seed sd/spread exact only at the July 5 cutoff; `:15` weeds/cover crops stated as fact where Results say "plausible explanation".
- Figure 1: Campbell/McPherson labels overlap ~2.5 pt; matplotlib Type 3 fonts (many journals require Type 42); unused variable at `make_figures_journal.py:66`.
- Verification evidence: the journal verification record is a running pass 1, the Gemini run hit quota and produced nothing, and no successful later Gemini revision is evidenced.
- Still without a stored table (unverifiable): same-crop comparison (1.8%/4.8%, r 0.39), 43-county pilot AUC 0.93, lambda early run, "0.91 to 0.88", 3.5 dB HH, LLP interval 0.42-0.96, partial-correlation p (recomputed 1.63e-5 with df=94, paper 1.5e-5).

<!-- Coordinator: append Round 2, Round 3, ... findings below as each wave completes -->
