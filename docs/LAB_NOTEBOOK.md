# Lab Notebook

A dated record of what was done, why, and what happened. It's written so Will can explain
every choice to judges, and it feeds the "Process and Learning" section of the write-up.

---

## 2026-12-02: Project chosen and scoped

**Decision:** Detect prevented-planting (PP) fields with NISAR L-band radar, NW Ohio, 2026 season.

**Why this problem**
- National scale: 19.6M PP acres and about $4.2B in PP indemnities in 2019 (CRS R46180).
- Radar fits it: wet planting seasons are cloudy, and radar sees through clouds.
- Official truth data exists: FSA publishes county-level prevented-planted acres every year.

**Why NW Ohio 2026**
- The spring was wet; Ohio planting stalled in May 2026 (Brownfield Ag News).
- Final planting dates: corn June 5, soybeans June 20 (Brownfield). A field that is still bare
  or flooded after those dates is a likely PP field.
- NISAR coverage check (NASA CMR, GCOV provisional, NW Ohio box -84.8,40.6,-83.0,41.7):
  Mar 3, Apr 6, May 10, **Jun 29, Jul 15** granules. The decisive months are well covered.

**Prior work found (sets the novelty bar)**
- Lawal et al. 2021 (Remote Sensing 13:2430): Sentinel-1 (C-band) + Landsat flood likelihood
  intersected with CDL fallow pixels, South Dakota 2019, county totals within 10% of FSA.
- 2025 SAR study of prevented rice sowing in coastal India (crop insurance use).
- Commercial: PlanetWatchers, Agrograph (closed, paid), plus patent US10062119B2.
- **Gap:** no published study using NISAR L-band for U.S. prevented planting; no open,
  field-level, free tool.

**Plan for the Dec 23 entry:** NISAR only; threshold baseline, then gradient-boosted classifier;
check against FSA county totals plus a blind hand-labeled sample.
**Plan for the research paper (Jan–Mar 2027):** add Sentinel-1 C-band and compare L vs C.

**Constraint noted:** local disk ~23 GB free, so NISAR files are read in pieces over the
network (or cropped then deleted). Nothing large is kept.

---

## 2026-12-02 (evening): Study area changed from Ohio to the James River valley (ND/SD)

**What happened:** Pulled the official FSA 2026 crop-acreage file (as of Nov 5, 2026). It has
a "Prevented Acres" column for every county and crop, which confirms we have real ground truth.
But **Ohio's 2026 prevented planting was tiny**: the worst county (Huron) lost about 3% of its corn
and soy, and most counties lost under 1%. The wet May caught up.

**Where 2026 PP actually happened (corn + soy, FSA):**
- North Dakota (454k ac) and South Dakota (212k ac). These are wet-season losses in the James River valley.
- Colorado and the Nebraska panhandle also had a lot of PP, but that's from drought or irrigation-water
  shortage, which is a different cause. Excluded to keep one clear story (too wet to plant).
- For scale: 2026 national PP across all crops = 3.48M acres; 2019 = 19.8M acres.

**New study area:** 12 counties fully inside NISAR track 033 ascending, frame 025. All 18 NISAR
acquisitions from Mar 12 to Oct 14, 2026 cover them, about every 12 days, always from the same
viewing geometry.

| County | FSA corn+soy PP acres | PP share |
|---|---|---|
| Dickey ND | 51,755 | 12.8% |
| LaMoure ND | 50,340 | 9.2% |
| Sargent ND | 44,030 | 11.8% |
| Barnes ND | 40,323 | 7.2% |
| Stutsman ND | 35,976 | 5.0% |
| Griggs ND | 10,552 | 4.6% |
| McPherson SD | 6,512 | 3.5% |
| McIntosh ND | 5,371 | 2.4% |
| Emmons ND | 3,528 | 1.1% |
| Logan ND | 2,691 | 1.4% |
| Kidder ND | 2,515 | 1.4% |
| Campbell SD | 1,829 | 1.1% |

All-crop PP in these counties: **271,851 acres** (corn 197k, soy 58k, wheat 6k, sunflower 4k, canola 3k).
Having both high-PP and low-PP counties gives a gradient to test against.

**Why this is better than Ohio anyway:** it has more PP, a single NISAR track with 18 dates, and big
uniform fields. Final planting dates there: corn May 25–31, soybeans June 10 (DTN), plus about 25 days
of late planting. So **any cropland field with no crop canopy by mid-July was not planted.**

**NISAR files are about 6.8 GB each** (36,000 x 36,000 pixels at 10 m, UTM 14N, gzip chunks of 512x512).
We stream only the chunks over the counties and compute per-field averages as we go.
Measured speed is about 4 chunks/s per connection, so several dates run in parallel.

**Field boundaries:** USDA NASS Crop Sequence Boundaries 2018–2025 (released Mar 27, 2026).
These are field-like polygons with the Cropland Data Layer crop for each year 2018–2025.
They're public domain.

**Labels plan:** clear-sky Sentinel-2 NDVI (greenness) per field from July to September, used to
create *reference* labels for confident cases only (clearly planted vs. clearly never green).
The radar model learns from those, and is then checked against FSA county totals, which come
from farmer reports rather than satellites. That makes FSA an independent check.
Clear Sentinel-2 days with under 10% cloud: Jul 16, 18, 31; Aug 2, 6, 7, 22, 27; Sep 4, 13.

---

## 2026-12-02 (night): Fields, pipeline design, radar streaming

**Fields:** 205,399 CSB polygons fall in the 12 counties. Kept **82,615 actively farmed fields
(4.07M acres)**. A field was kept if it was annual cropland (or fallow/idle cropland) in at least 7 of
the 8 years 2018–2025, grew a real annual crop in at least 5 of those years, and is at least 10 acres.
- Why: pasture, hay, wetlands and CRP grass are "unplanted" every year. Leaving them in would swamp the signal.
- 2025 crop mix: soybeans 1.91M ac, corn 1.54M, spring wheat 0.31M, then sunflower, dry beans, oats, canola.
- Coverage check: FSA reports about 3.85M ac of corn+soy planted plus 0.26M PP in these counties.
  The field set covers most of the annual cropland.
- Interesting: 25,380 of these fields were mapped "fallow/idle" in 2020 (another wet year in ND) and
  5,665 in 2019. Some fields flood again and again. That's recorded as an optional "history" feature,
  tested separately so the main model is radar-only.

**Pipeline redesign (decoupling):** the radar step now saves a 20 m image for each date (HH and HV,
linear power, float16). Per-field statistics are computed afterwards. Sentinel-2 NDVI is loaded onto
**the exact same 20 m grid**, so radar and optical pixels line up 1:1.
- Benefits: we can redo fields or labels without re-streaming about 50 GB from NASA, and later try
  pixel-level models for the paper.

**Streaming speed:** 6 parallel workers at about 8 MB/s each (network-bound, low CPU).

**Validation design (decided before seeing any results):**
1. Field level: Sentinel-2 reference labels for confident cases only:
   - planted: max clear NDVI Jul–Aug ≥ 0.65
   - unplanted: max NDVI Jun 15–Jul 31 ≤ 0.35, max NDVI in Aug ≤ 0.45, and at least 3 clear looks
   - Scored with **leave-one-county-out** cross-validation, so every score is on a county the model never saw.
2. County level: predicted unplanted acres vs **FSA prevented-planted acres** (farmer-reported).
3. Baselines to beat: (a) a no-learning rule, "HV grew less than 3 dB" means unplanted;
   (b) field history only (past fallow years).
4. "How early could we know?": refit using only radar dates up to Jun 20, Jul 1, Jul 12, Jul 25,
   Aug 16, Aug 28.
5. Planned: a blind hand-labeled sample by Will (stratified, about 150 fields) to check both the
   reference labels and the radar model.

---

## 2026-12-02 (late night): Data in, first labels failed, the "behind the neighbors" insight, results

**Data acquired**
- NISAR: all 18 dates streamed (Mar 12 – Oct 14), 20 m images on one identical grid (12,032 x 13,568 px),
  97.3% valid pixels over the counties. About 60 GB read from NASA, 5.9 GB kept.
- Sentinel-2: 54 days (May 16 – Sep 29) on the *same* 20 m grid. Very clear days: Jun 30 (96% of fields
  clear), Jul 13 (92%), Jul 18 (95%), Aug 2 (88%), Aug 7 (95%), Aug 27 (99%), Sep 8 (93%).
- **Bug found and fixed:** the Sentinel-2 metadata says to subtract a 1000 offset, but this catalog's files
  already had it removed. Subtracting again made every pixel negative, so 99.9% were masked. Caught by
  checking the actual values (vegetation red reflectance of about 334 is only possible without the offset).
  Fix: decide from the data, not the metadata.

**Attempt 1 failed: "never green all summer" labels**
- Only 223 fields (7,744 ac) never greened up, against 271,851 FSA PP acres. 79,185 fields reached NDVI 0.65 or more.
- **Finding:** in the 2026 James River valley, PP fields do NOT stay bare. Most green up later from
  **cover crops or weeds**. Some PP is also partial-field.
- Worse: county shares of "low NDVI in July/Aug" correlated **negatively** with FSA PP (r ≈ −0.9),
  even within corn/soy fields. Absolute greenness tracks **regional moisture and crop mix**: the wet east
  (high PP) is lush everywhere, and the drier west has stressed crops plus wheat harvested in late July.
- Lesson: absolute thresholds are confounded. Compare each field to its neighbors.

**Attempt 2 (the insight): "behind the neighbors at the end of the planting window"**
- Compare each field's NDVI to the median of corn/soy-rotation fields in its 10 km cell, on the same day.
- On **June 30** (just after the soybean final date, June 10, plus late planting) a field planted on time
  has emerged like its neighbors. A PP field (bare, flooded, or freshly seeded to a cover crop) is behind.
- Label "unplanted" if NDVI is ≥ 0.25 below neighbors on Jun 30 AND ≥ 0.15 below in mid-July
  (Jul 13/18). Label "planted" if within 0.10 and 0.05. Otherwise ambiguous.
- Scope: corn/soybean rotation fields (corn or soy in both 2024 and 2025): 56,300 fields, 2.93M ac.
  These carry about 94% of FSA PP acres (corn 197k + soy 58k of 272k).
- **These optical labels match FSA at county level: r = 0.90** (4.3% of acres vs FSA 5.1%).
- Radar works the same way: "HV 3 dB below neighbors in July" alone gives r = 0.76 (no ML).
- Planting-window flooding (dark HH) did NOT work. Standing water seems patchy or gone by the radar dates.

**Model v2 (trained only on clear-cut cases, class-weighted):** field-level F1 0.90, PR-AUC 0.96
(leave-one-county-out). But it **overestimated** county shares (19% vs 5%) because the 21k in-between
fields weren't in training and got pushed to "unplanted."

**Model v3 (final): train on ALL rotation fields with optical data, no re-weighting**
- y = met the "behind" rule (3,092 of 53,335 fields, 5.8%). Radar-only XGBoost, 107 features
  (raw and neighbor-relative HV/HH per date and season).
- **County level (every county predicted by a model trained on the other 11):**
  - **r = 0.90 vs FSA corn+soy PP share** (bootstrap 95% CI 0.69–0.98; Spearman 0.88)
  - in acres: predicted 185k vs FSA 255k (r = 0.96, mean abs. error 7,300 ac/county). The model
    **undercounts by about 27%**, which fits partial-field PP that a whole-field model can't see.
  - seeds: r = 0.904 ± 0.004
- Field level (all fields, harder): ROC-AUC 0.95, PR-AUC 0.56, F1 0.49 at 0.5 (precision 0.67, recall 0.38).
- Baselines: radar rule r = 0.76 (county); field history only ROC-AUC 0.59 (nearly useless).
- **How early (field level, v2 setup):** with radar only up to Jun 29, F1 0.81 and PR-AUC 0.90; up to Jul 11,
  F1 0.86. FSA's first 2026 acreage file was released **August 12**, and CDL comes early the next year.
- Most important features: HV relative to neighbors on **Jul 22** and the July mean, then May 23 HV/HH
  (relative). Mid-July is when planted canopies pull ahead of PP fields.

**Honesty notes (go in the write-up)**
- The Jun 30 threshold (−0.25) was chosen after seeing county comparisons, so there's mild selection.
  Sensitivity across 15 threshold pairs: radar r = 0.76–0.91 for thresholds −0.20 to −0.35. Only the
  loosest (−0.15) drops to 0.53–0.77, because it starts flagging ordinary late-planted fields.
- n = 12 counties, so the CI is wide.
- The optical labels are a proxy, not field-level truth. FSA field-level data is confidential.
  CDL 2026 (expected early 2027) will give a field-level "fallow/idle" check for the paper and regionals.
- NISAR data is "provisional" (calibrated, not fully validated).

---

## 2026-12-02 (late night, cont.): Early detection, pixel model, blind labeling tool

**County-level "how early?" (v3, radar dates up to each cutoff, out-of-county):**
| radar data through | # dates | county r vs FSA | Spearman |
|---|---|---|---|
| May 31 | 7 | 0.79 | 0.82 |
| Jun 17 | 9 | 0.79 | 0.85 |
| Jun 29 | 10 | 0.86 | 0.91 |
| Jul 11 | 11 | 0.88 | 0.87 |
| Oct 31 (all) | 18 | 0.90 | 0.86 |
- Why so early? On **May 23** (mid planting window), fields that later went unplanted were about +4 dB
  brighter in HV and +3.5 dB brighter in HH than their neighbors. At L-band that is waterlogged or
  ponded soil. So radar saw the *cause* (soaked fields) before the outcome (no crop).
- Caveat: labels come from this season's optical data. A real-time system needs labels from a past year
  or another region (next step: transfer across years).
- FSA's first 2026 acreage file was released Aug 12, 2026.

**Pixel-level model (20 m, same labels per pixel), to catch partial-field PP:**
- 26.3M corn/soy-rotation pixels; 9.1% of pixels are "behind" (vs 5.8% of whole fields). Partial
  fields are real.
- County share **r = 0.94 (Spearman 0.94)** vs FSA. Pixel F1 0.42, ROC-AUC 0.92 (out-of-county).
- But acres are **over**estimated: 357k predicted vs 255k FSA. The pixel labels also count wet patches
  inside fields that were planted (later drowned crop, which FSA counts as planted or failed, not PP).
- **Field-level undercounts (185k), pixel-level overcounts (357k), FSA = 255k.** Report both as a range.
  Field-level is better for "which fields to review"; pixel-level is better for ranking counties.

**Blind labeling tool:** 150 corn/soy fields, stratified by model score (the labeler doesn't see it),
true-color Sentinel-2 with neighbors on Jun 30 / Jul 18 / Aug 7 / Aug 27. Run it with
`python3 -m http.server 8765 --directory outputs/labeling`, then export the JSON and run
`scripts/15_score_blind_labels.py`. **Will must do the labeling himself** (it's the independent human check).

---

## 2026-12-03: Expanding to more satellites and more counties

**Goal:** (1) test which other free satellite data helps, and (2) grow the validation from 12 to ~100 counties.

**Data inventory (NASA CMR, ND/SD Apr–Sep 2026):** NISAR GCOV 433 granules, NISAR GUNW interferograms 434,
NISAR SME2 soil moisture 432, OPERA RTC-S1 (Sentinel-1 C-band) 9,940 bursts, OPERA DSWx surface water
(HLS 7,732 / S1 3,318), HLS optical 7,676, SMAP.

**More NISAR frames:** for most tracks, NISAR's regular science acquisitions here began in mid/late June 2026
(only tracks 033A and 099D have spring data). Test on the original counties: starting radar on Jun 16 gives
county r 0.87, from Jun 28 r 0.88, and July onward r 0.89 (Spearman 0.95). Late-June start is fine for
end-of-season mapping; spring data is only needed for *early warning*.
→ 12 more frames selected, 93 new counties (ND, SD, western MN), ~240k more corn/soy rotation fields,
with PP shares from 0% to 16% (Marshall SD 16%, Ramsey ND 12.8%, Nelson, Towner, Ransom, Edmunds ...).
New features are *date-independent* (seasonal windows plant/late/jul/aug/sep, all relative to 10 km neighbors),
so one model can learn across frames with different dates and orbits.

**Sentinel-1 C-band (OPERA RTC-S1):** two orbits (T136, T034) fully cover the original counties,
13–14 dates each. Download blocked: ASF returns "EULA Acceptance Failure". **Will must approve the ASF
data-access app on his Earthdata profile** (accepting terms is the account owner's decision).

**Surface water (OPERA DSWx, HLS optical + S1 radar):** water inside fields is rare (field mean 0.1–2%).
Field-level AUC 0.50–0.53 (useless). Spring water from DSWx-HLS does track county wetness (r 0.73), but
not which fields. **Finding: visible standing water explains little. Prevented fields were waterlogged,
not visibly flooded,** and L-band backscatter senses waterlogging directly.

**NISAR soil moisture (L3 SME2, 200 m, 16 dates for track 033A):** PP-labeled fields were *wetter than
their neighbors* on **May 23 (AUC 0.76) and Jun 4 (AUC 0.71)**. This is an independent NASA product
confirming the mechanism. (Later dates flip sign, likely because the retrieval reacts to crop canopy.)

**Sensor comparison, original 12 counties (same v3 labels, out-of-county):**
| features | county r (full) | Spearman | field PR-AUC | county r (data through Jun 30) | Spearman |
|---|---|---|---|---|---|
| L-band backscatter | 0.90 | 0.86 | 0.56 | 0.86 | 0.91 |
| NISAR soil moisture | 0.94 | 0.98 | 0.41 | 0.90 | 0.97 |
| L + soil moisture | 0.93 | 0.94 | 0.57 | 0.86 | 0.95 |
| L + SM + water | 0.94 | 0.94 | 0.57 | 0.88 | 0.96 |
| surface water only | −0.29 | −0.12 | 0.06 | −0.35 | −0.20 |
- Soil moisture is excellent for **county totals** but too coarse (200 m) for **field maps**. Backscatter
  is best for field maps. Combined gives both.
- With 12 counties these differences aren't significant. The expansion decides.

**Interferometric coherence (NISAR GUNW, 20 m, 18 twelve-day pairs, track 033A):** Idea: planting
and tillage scramble the surface (coherence drops), so a field that skipped planting should show a
different coherence history than its neighbors. Result: neighbor-relative coherence, AUC per pair
(>0.5 = PP fields *more* coherent; <0.5 = *less* coherent):
| pair | AUC | PP minus planted |
|---|---|---|
| Apr 29 → May 11 | **0.81** | +0.20 (PP fields untouched while neighbors were tilled/planted) |
| May 23 → Jun 4 | 0.30 | −0.12 |
| Jun 28 → Jul 10 | 0.71 | +0.09 (planted canopies growing fast = decorrelating) |
| Jul 10 → Jul 22 | 0.19 | −0.10 |
| Jul 22 → Oct 14 (5 pairs) | 0.17–0.39 | −0.04 to −0.19 (weeds/cover crops/mowing on PP land vs. mature/harvested crops) |
- This is a **direct radar signature of the planting operation** (the Apr 29–May 11 pair), not just
  wetness. It is the third independent mechanism alongside backscatter (wet soil) and soil moisture.

Sensor comparison with coherence added (same test):
| features | county r (full) | Spearman | field ROC / PR-AUC | county r (through Jun 30) | Spearman |
|---|---|---|---|---|---|
| coherence only | **0.96** | 0.97 | 0.91 / 0.45 | 0.79 | 0.85 |
| L + coherence | 0.93 | 0.91 | **0.955 / 0.59** | **0.89** | 0.94 |
| SM + coherence | **0.97** | **0.99** | 0.93 / 0.50 | **0.90** | 0.92 |
| L + SM + W + coherence | 0.95 | 0.97 | **0.955 / 0.60** | 0.89 | 0.95 |
- Best field map so far: L + SM + W + COH (PR-AUC 0.60 vs 0.56 for L alone). Best county totals:
  SM + COH (r 0.97, Spearman 0.99). Still only 12 counties; the expansion will test this properly.

**Sentinel-1:** Will approved the ASF app on 2026-12-02; access test returns data. Download running.

**fig8 (signal timeline, `scripts/27_signal_timeline.py`):** field-level AUC of each neighbor-relative
NISAR signal on every date. What it shows:
- **HV backscatter already separates the future-PP fields in late March–April (AUC 0.78–0.80)**, before
  planting even starts. Those fields were wetter than their neighbors from the start of the season.
  Caveat to check: early-spring frozen ground/snowmelt could affect this. Next, test whether a model
  that only uses data through Apr 30 predicts county PP share (a "pre-season risk" map).
- Planting window: coherence peaks (Apr 29→May 11, 0.81), then HV and soil moisture peak (May 23, 0.86/0.76).
- After July, every signal flips below 0.5 (PP fields lower than planted neighbors), because planted
  fields grow a canopy. The interpretation (weeds or cover crop vs. crop canopy) is a hypothesis.

**Pre-season test (data through Apr 30 / May 15 only; `scripts/24_sensor_comparison.py` horizons):**
| features | county r (thru Apr 30) | Spearman | county r (thru May 15) | Spearman | field ROC-AUC (Apr 30) |
|---|---|---|---|---|---|
| L-band | 0.77 | 0.76 | 0.79 | 0.78 | 0.77 |
| soil moisture | 0.91 | 0.97 | 0.90 | 0.97 | 0.66 |
| coherence | 0.81 | 0.85 | 0.73 | 0.81 | 0.71 |
| SM + COH | 0.89 | 0.97 | 0.87 | 0.95 | 0.73 |
**Caution, checked with a no-model baseline:** the plain county-average soil moisture correlates with
FSA PP share at r +0.89 on Apr 5, then **−0.68 on Apr 17**, +0.68 on Apr 29 (probably snowmelt/frozen-ground
differences between the north and south of the frame). So with only 12 counties, the pre-season county
result is mostly "which counties are wetter", and single dates are unstable. Field-level separation in
April is real but modest (AUC 0.66–0.77). **Claim for the paper:** a pre-season *risk signal* exists,
but it is not validated. It needs more counties with spring data (frame 099D064 has some) and more years.

## 2026-12-03 (overnight): NISAR L-band vs Sentinel-1 C-band

**Data:** OPERA RTC-S1, tracks 034 + 136, 27 dates (Apr 14 – Oct 13), 30 m resampled to our 20 m grid.
Each orbit covers 63–73% of the area, together 100% of fields (12+ dates per field). ASF access worked
after Will approved the app.

**Out-of-county results, 12 counties** (`sensor_comparison.csv`, fig9):
| horizon | county r L | county r C | county r L+C | field PR-AUC L | field PR-AUC C |
|---|---|---|---|---|---|
| full season | **0.90** | 0.85 | 0.83 | 0.56 | **0.66** |
| through Jun 30 | **0.86** | 0.73 | 0.86 | 0.41 | 0.25 |
| through May 15 | **0.79** | 0.68 | 0.76 | 0.21 | 0.18 |
| through Apr 30 | **0.77** | 0.56 | 0.71 | 0.19 | 0.12 |

**Why does C win on fields but lose on counties? Circularity check.** C-band VH on Jul 2 separates the
labels almost perfectly (AUC 0.02, i.e. 0.98 inverted), because C-band, like optical NDVI, mostly sees
green leaves, and the labels are made from NDVI Jun 26–Jul 22. Re-running with all dates inside the
label window removed:
| | county r | field PR-AUC |
|---|---|---|
| C, no label-window dates | 0.77 (was 0.85) | 0.42 (was 0.66) |
| L, no label-window dates | **0.91** (was 0.90) | 0.43 (was 0.56) |
**Finding:** C-band's field advantage comes from re-measuring the label. Against the *independent*
truth (FSA), L-band is better at every horizon, and its county skill doesn't depend on those dates.
Physics: L-band (24 cm) penetrates canopy and senses soil wetness and stalk structure, while C-band (5.6 cm)
mostly sees leaves. In Aug–Sep, C-band VH is *higher* on PP fields (AUC 0.72–0.84): weeds and cover crops
are leafy at C-band scale while the planted crop senesces. L-band keeps seeing PP fields as lower all season.
**Useful side result:** C-band VH around Jul 1 is a cloud-free way to produce the training labels.

## 2026-12-03 (overnight): The expansion breaks the labels, and why

**First multi-region run (5 of 13 frames, 43 counties):** radar still reproduces the optical labels
(field ROC-AUC 0.93), but county agreement with FSA collapses: r ≈ 0 for every feature set, and
**the optical labels themselves only reach r = 0.17**. The problem is the labels, not the radar.
- Label share by region vs FSA: original 4.5% vs 5.1% (r 0.81); 070D066 8.8% vs 1.7%; 105A025 8.9% vs 2.8%;
  171D066 7.7% vs 1.6% (Clark SD 13.5% labeled vs FSA 2.5%; Beadle 12.2% vs 1.2%; Clay and Norman MN about 10% vs 0%).
- **Cause 1, crop mix:** the label compares each field with the median of *all* corn+soy neighbors. On Jun 30,
  soybeans are far behind corn, more so further north. Fields expected to be soybeans (alternating
  rotation) were labeled "behind" 11.6% of the time vs corn 3.3%. Comparing within the same expected crop
  fixes the rate (2.6% / 6.2%) but not the county correlation (r 0.16).
- **Cause 2, "behind" ≠ "not planted":** late planting, replanting, hail and drought also delay canopy. In the
  wet James River valley these were mostly PP; in SD (Clark, Beadle, Spink) mostly not.
- In the original region, behind fields green up by August (median max NDVI 0.81): cover crops and weeds look
  like crops to optical sensors. L-band keeps them below neighbors through Sep–Oct (AUC 0.15–0.25), so radar
  may separate them where optical can't.
**Lesson for the paper:** a label rule tuned in one region did not transfer. Good thing we tested on
~100 counties before claiming anything.
**Next:** (1) Aug–Sep Sentinel-2 for the new regions; (2) learn from FSA county proportions directly
("learning from label proportions") with county-held-out validation, with the optical labels as an auxiliary signal.

**Learning from label proportions (LLP), `src/ppdetect/llp.py`, `scripts/29_llp.py`.** Instead of field labels,
train on what we actually trust: FSA's county share. The model gives every field a probability; a county's
predicted share is the acre-weighted mean; the loss compares that with FSA's share (binomial loss, a custom
XGBoost objective). Held-out counties' FSA numbers are never used. First try diverged (predicted 0 acres):
the Newton step per field was huge because each field's own curvature is tiny. Fixed with a per-field share
of the county curvature, so when all fields in a county agree the step is exactly the logit shift that moves
the county to its target.

Results, 43 counties / 5 frames (radar-only features, no coordinates):
| model | county r, 10-fold (95% CI) | Spearman | MAE (share pts) | acres r | leave-one-frame-out r |
|---|---|---|---|---|---|
| optical-label model (old method) | −0.07 | −0.14 | 5.6 | 0.08 | −0.27 |
| **LLP (FSA county totals only)** | **0.71 (0.56–0.86)** | **0.81** | **2.0** | **0.84** | **0.55** |
| LLP + optical labels (λ 0.02 / 0.05 / 0.2) | 0.71 / 0.70 / 0.50 | | | | 0.55 / 0.53 / 0.30 |
| spatial baseline (IDW of neighbor counties' FSA) | 0.61 | 0.75 | 2.5 | 0.63 | 0.38 |
| frame-mean baseline | 0.06 | | | | −0.40 |
- LLP beats the geography-only baseline, and on frames it never saw (0.55 vs 0.38), so it uses the radar.
- Optical labels don't help once county totals are used.
- Choice made *before* the full ~100-county run: plain LLP (λ = 0) is the main method, because it is the
  simplest and doesn't depend on the label rule that failed to transfer.

**But does LLP find the right *fields*?** Check in regions where optical labels exist (LLP never saw them),
`llp_field_check.csv`. Field ROC-AUC vs "behind" labels:
| model | 033A025 | 070D066 | 105A025 | 105A026 | 171D066 | county r (10-fold) | LOFO r |
|---|---|---|---|---|---|---|---|
| LLP, all features | 0.42 | 0.50 | 0.49 | 0.46 | 0.51 | **0.71** | **0.55** |
| LLP + optical 0.05 | 0.73 | 0.78 | 0.77 | 0.62 | 0.86 | 0.70 | 0.53 |
| LLP, neighbor-relative features only | 0.50 | 0.39 | 0.38 | 0.48 | 0.42 | 0.21 | −0.12 |
| LLP relative + optical 0.05 | 0.81 | 0.87 | 0.77 | 0.73 | 0.88 | 0.18 | −0.18 |
**Finding: a trade-off.** Across 43 counties the county-level signal lives in the *absolute* wetness of
the landscape, not in which fields stand out from neighbors. Top LLP features by gain: absolute NISAR soil moisture in July (30%),
HH in August (9%), spring surface-water fraction from DSWx-HLS (8%), HH−HV in the planting window (8%),
planting-window coherence (6%). LLP is therefore a **county estimator** whose field map is not meaningful.
The anomaly-based field map worked in the original wet region (r 0.90 there) but its labels don't transfer.
Product design that follows from this: **county estimate from LLP + within-county field ranking from the
relative/anomaly model** (fields flagged for review, counted only up to the county estimate).

**Can late-season optical rescue the labels?** Downloaded Sentinel-2 Jul 25 – Sep 30 for the 4 new regions and
tested "behind AND still behind / never green in Aug–Sep" rules (43 counties, label share vs FSA):
behind only r 0.18; + still behind early Aug (rel < −0.1) r 0.41 but Spearman 0.14 (one county drives it);
+ late Aug r 0.16–0.30; + early Sep r ≈ 0; + max late NDVI < 0.6–0.75 r 0.12–0.27. **No.** Optical greenness
can't tell a weedy or cover-cropped PP field from a late-planted crop. Confirms the move to county-proportion training.

## 2026-12-03 (early morning): Full expansion: 97 counties, 13 NISAR frames, 293,513 corn/soy fields

All 12 new frames processed (radar 9 dates each, Jun 19 – Oct 14; Sentinel-2 label windows; NISAR soil
moisture; OPERA water; NISAR coherence). Frame 027D064 got no usable Sentinel-2 labels (clouds), which only
matters for the optical-label method. FSA total corn+soy PP in these counties: 555,126 acres.

County-grouped 10-fold (`multiregion_results.csv`, `llp_results.csv`, fig10):
| method | county r (95% CI) | Spearman | MAE (share pts) | acres r | predicted total | leave-one-frame-out r |
|---|---|---|---|---|---|---|
| optical-label model, best feature set | 0.20–0.21 | 0.38–0.44 | 5.2 | 0.33 | 1.6M (3× too high) | 0.00 |
| optical labels themselves (teacher) | 0.28 | 0.45 | | | | |
| **LLP (radar + SM + coherence + water, FSA county totals)** | **0.77 (0.61–0.90)** | 0.86 | **1.07** | **0.89** | **530k** | 0.48 |
| LLP + optical 0.05 | 0.77 | 0.86 | 1.23 | 0.88 | 582k | 0.41 |
| LLP, relative features only | 0.56 | 0.77 | 1.47 | 0.78 | 538k | 0.14 |
| spatial baseline (IDW of other counties' FSA) | 0.76 (0.69–0.84) | 0.89 | 1.39 | 0.81 | 544k | 0.49 |
| frame-mean baseline | 0.49 | 0.65 | 1.59 | 0.67 | | −0.55 |
| average of LLP and spatial | 0.80 | 0.90 | 1.21 | 0.89 | | |

**Reading it honestly:**
- The optical-label method that worked in 12 counties (r 0.90) **does not scale** (r 0.21). Reported as a
  negative result with its cause (see above).
- LLP ties the geography baseline on correlation and beats it on error (1.07 vs 1.39 pts) and on acres (0.89 vs 0.81).
  The baseline squeezes every county into 0–5% and can't find the extreme counties; LLP spans the real range (fig10).
- The geography baseline is **not available in practice**: it needs neighbors' same-year FSA numbers, which are
  released at the same moment as the county's own. LLP needs only satellite data at prediction time (once trained).
- Both miss the same counties (error correlation 0.82), especially Marshall SD (FSA 16.0%; LLP 2.8%, spatial 4.4%).
- Hybrid field flags (`hybrid_flags_check.csv`): in the original region, 35% of flagged fields carry the
  optical label and 43% of labeled fields are flagged. Elsewhere the labels themselves are unreliable, so this can't be scored.
- Untested: training on one year and predicting the next (only one NISAR season exists so far).

**New satellite: NASA SMAP L4 soil moisture** (`scripts/31_smap.py`; 9 km, daily, model + satellite assimilation;
root zone, surface, and root-zone *percentile vs. that location's own climatology*). Every frame gets
planting-window wetness, which 12 of 13 NISAR frames lack. 61 days (Apr 1 – Jul 31, every 2nd day), 296,744 fields, 2,923 SMAP cells.
| model (97 counties) | county r (10-fold) | Spearman | MAE | LOFO r |
|---|---|---|---|---|
| LLP, NISAR + OPERA (as before) | 0.77 | 0.86 | 1.07 | 0.48 |
| LLP + SMAP | 0.75 | 0.87 | 1.06 | 0.38 |
| SMAP only | 0.70 | 0.85 | 1.14 | 0.36 |
- SMAP alone is a strong county predictor. NISAR adds a bit on top (0.77 vs 0.70), but adding SMAP to NISAR doesn't help.
- **Marshall SD (FSA 16%) is missed by every input** (LLP 2.8%, SMAP 2.1%). Its PP is mostly corn (28k of 34k ac).
  Not a coverage problem: all fields have data. Unexplained outlier, to look into (local flooding? reporting?).

**How early, at 97 counties?** (`scripts/32_llp_early.py`, `llp_early.csv`; LLP, county 10-fold, only data whose window has ended)
| data through | NISAR+OPERA+SMAP | NISAR+OPERA | SMAP only |
|---|---|---|---|
| Jun 10 | r 0.70 / ρ 0.80 | 0.55 / 0.15 (only 1 frame has spring data) | **0.73 / 0.79** |
| Jul 5 | 0.78 / 0.88 | **0.79 / 0.89, MAE 1.01 pts** | 0.73 / 0.83 |
| Jul 28 | 0.75 / 0.87 | 0.77 / 0.88 | 0.70 / 0.85 |
| Oct 14 (all) | 0.75 / 0.87 | 0.77 / 0.86 | 0.70 / 0.85 |
- The county signal is complete by **Jul 5**, five weeks before FSA's first release (Aug 12). SMAP gives r 0.73 by **Jun 10**.
- **Caveat:** these models learn from *other counties' 2026* FSA totals, which don't exist in July. This shows *when
  the signal exists*. A real early-warning system must learn from **past years**, which is tested next with SMAP
  (archive since 2015) + FSA county data 2015–2025 (downloaded; ND/SD/MN corn+soy PP ranges from 92k ac in 2021
  to 5.7M ac in 2019).

## 2026-12-03 (morning): A real forecast test: learn from past years only

Real early warning can't use same-year FSA numbers. So: NASA SMAP L4 soil moisture for **all 206 counties of
ND/SD/MN, 2015–2026** (`scripts/33_smap_counties.py`; Apr–Jul, every 4th day; root zone, root-zone percentile vs.
climatology, surface) + FSA final county acreage for every year (`scripts/01`; corn+soy PP in the 3 states ranges
from 92k ac in 2021 to 5.7M in 2019). `scripts/34_forecast_multiyear.py`: for each test year, train **only on earlier years**.

**Yearly totals (fig11A), data through Jul 5:** forecast vs FSA, 2019–2026, r **0.91**, mean miss 0.62M ac
(2019: 5.2M vs 5.7M; 2020: 3.1 vs 4.5; 2021: 0.3 vs 0.1; 2022: 4.3 vs 2.8; 2026: 0.47 vs 0.68).
History baseline (average of past years): r −0.87 (always a year behind). Through Jun 10: r 0.48 (2019 missed:
the wetness that stopped planting came later in June).

**Which counties (fig11B), mean over 2019–2025:** SMAP + history r 0.42–0.45 vs history 0.38 and last year 0.37;
MAE 4.4 vs 5.8 / 7.6 share pts. Strong in wet years (2020: 0.70 vs 0.15; 2022: 0.64 vs 0.30), weak in dry
years (2021: −0.06; 2024: 0.31). 2026: 0.50 (history 0.58).

**Same-year NISAR model vs. last year's FSA (97 study counties, 2026):** last year's share alone gets r 0.77 (MAE 1.04),
the same as LLP (0.77 / 1.07). But they carry different information: partial r(LLP, FSA | last year) = **0.42,
p = 1.5e-5**; average of the two: **r 0.82, MAE 0.92 pts**. The satellite adds real information beyond persistence.

**What this means for the paper:**
1. *Is this a big PP year, and roughly how big?* SMAP + past FSA answers it by early July, a month before FSA (fig11A).
2. *Which counties?* Same-year NISAR (LLP) r 0.77, or 0.82 combined with last year's data. Past-years-only forecasting
   of the county pattern is modest (r ~0.45) and is the main open problem: it needs NISAR history (only 2026 exists).
3. *Which fields?* Validated only in the original 12-county region.

## 2026-12-03 (day): More satellites for the multi-year forecast: VIIRS greenness (negative result)
> ⚠ Some numbers in this entry were corrected in the **Dec 3 audit** at the end of this notebook.

Rule added (Will): keep ≥ 50 GB free on the Mac (`src/ppdetect/diskguard.py`, WORKING_AGREEMENT item 5).
Project uses 83 GB; 161 GB free.

**VIIRS VNP13A1** (NASA/NOAA, 500 m NDVI, 16-day composites starting Jun 10 – Jul 12; `scripts/36_viirs_counties.py`).
For each cropland pixel (pixel center inside a CSB field; 1.21M pixels, 206 counties) NDVI minus that pixel's own
2015–2026 median → county mean anomaly and share of pixels ≥ 0.2 below normal. (First run hung for 6 h on a remote
HDF5 read with no timeout; rewrote as whole-file downloads with timeouts. Tile h12v04 has none of our cropland.)

Yearly mean anomaly (composite Jun 26): 2019 −0.06 (flood year), but also 2017 −0.06, 2021 −0.08 and 2024 −0.07
(**droughts**). Added "SMAP + VIIRS + history" to the past-years-only forecast (composites only after they exist):

| mean 2019–2025 | county r (Jul 5) | r (Jul 31) |
|---|---|---|
| SMAP + history | **0.42** | **0.42** |
| SMAP + VIIRS + history | 0.37 | 0.39 |

**VIIRS hurts**, worst in 2019 (county r 0.19 vs 0.46; total 2.4M vs FSA 5.7M ac, SMAP + history 5.2M). Why: in the
training years before 2019 the biggest low-greenness year was the **2017 drought**, when almost nothing went
unplanted, so the model learned "browner than normal ≠ prevented planting." At 500 m and county scale, greenness can't
tell *dry crops* from *no crops*. Radar and soil moisture can, because wet bare soil and dry stressed canopy look opposite.
Lesson for the paper: optical greenness is a confounded signal; it needs a wetness signal to interpret it. VIIRS is
kept out of the final forecast.

### Marshall County, SD (FSA 16%, every model ~2–4%): explained (mostly)
> ⚠ Some numbers in this entry were corrected in the **Dec 3 audit** at the end of this notebook.
- **Chronic PP county** (prairie-pothole country, NE South Dakota): corn+soy PP share 30% (2019), 47% (2020), 32% (2022),
  10–13% (2023–24), 1% (2021, 2025). So 2026's 16% is normal *for Marshall*; the "history" baseline (mean ~13%) gets it,
  "last year" (1.3%) and every satellite model don't.
- **No early radar:** frame 105A025's first NISAR date is **Jun 21** (first coherence pair Jun 21→Jul 3), after spring
  ponding, when planting is already decided. Sentinel-1 saw Marshall in the planting window only **1.5 times** on average
  vs 7–9 times for most neighbors (edge of the orbits).
- **Optical water did see it:** HLS spring water fraction per field: Marshall **0.016** (highest in the frame; others 0.001–0.005);
  share of fields with any water pixel 5.1% (others 0.9–2.9%).
- But ponds covered <2% of field area while FSA PP was 16%: in pothole country a pond blocks access to much more of a field
  than its own area (and FSA allows PP on parts of fields). Field-average features undercount this.
- Ideas: a "pond-adjacent area" feature (cropland within ~100 m of spring water); a county history prior (the forecast's
  "SMAP + history" already does this).

### Same-year NISAR (LLP) + county history: which prior works best? (97 counties, 2026)
| estimate | county r | MAE (pts) | total (FSA 555k ac) |
|---|---|---|---|
| LLP (satellite) | 0.77 | 1.07 | 530k |
| last year's FSA share | 0.77 | 1.04 | 322k |
| median share 2015–2025 | 0.78 | 1.14 | 450k |
| mean share 2015–2025 | 0.69 | 3.04 | 1,292k (inflated by 2019–20) |
| (LLP + last year)/2 | 0.82 | 0.92 | 426k |
| **(LLP + median history)/2** | **0.84** | 0.99 | 490k |
| (LLP + last + median)/3 | 0.84 | 0.92 | 434k |
Median beats mean because a county's "normal" year is better described without the two disaster years. The
satellite carries most of the *total* (priors underestimate 2026's total); priors fix the county *pattern*.
Note: equal-weight averages, no fitting (a 10-fold fitted stack gives r 0.82, not better).

## 2026-12-03 (afternoon): Satellite rainfall (NASA GPM IMERG) helps pick the counties
> ⚠ Some numbers in this entry were corrected in the **Dec 3 audit** at the end of this notebook.

`scripts/37_imerg_counties.py`: IMERG **Late Run** daily rainfall (0.1°, out ~14 h after each day, so a forecaster
really could have used it; the Final Run lags ~3.5 months and doesn't exist yet for 2026). OPeNDAP subset of just our
3-state box (~40 KB/day; 244 days × 12 years). County totals: previous fall (Sep–Nov), Mar, Apr, May 1–20,
May 21–Jun 10, Jun 11–Jul 5, Jul 6–31, plus heavy-rain days (≥ 25 mm) Apr 1–Jun 10. Sanity: fall 2019 = 284 mm
(about twice normal), which set up 2020's prevented planting.
(Needed approving "NASA GESDISC DATA ARCHIVE" in Earthdata, done under Will's standing permission.)

Past-years-only forecast, mean over test years 2019–2025, ~195 counties:
| model | county r (Jun 10 / Jul 5 / Jul 31) | MAE pts (Jul 5) | yearly totals r (Jul 5) |
|---|---|---|---|
| history (mean of past years) | 0.38 | 5.8 | — |
| SMAP + history | 0.45 / 0.42 / 0.42 | 4.4 | **0.91** |
| SMAP + rain + history | **0.48 / 0.47 / 0.48** | 4.5 | 0.61 |
| rain + history (no SMAP) | 0.21 | 7.2 | −0.23 |
| **combined: rain-model pattern × SMAP total** | **0.48 / 0.47 / 0.48** | **3.9** | **0.91** |

- Rainfall improves *which counties* (2019: 0.46 → 0.66; 2023: 0.36 → 0.59; 2022: 0.64 → 0.71) but by itself
  is weak, and adding it makes the *yearly total* worse (with only 4–10 training years, raw rain amounts push the
  whole-year level around). So the two models do different jobs: SMAP + history sets the size of the year,
  the rain model distributes it across counties. Pearson r doesn't change when you rescale, so the combined
  model keeps the rain model's county r and the SMAP model's totals, and has the lowest error (MAE 3.9).
- Still fails in **2021** (drought year, only 92k ac PP: almost nothing to find) and is behind the history baseline
  in 2025–2026 (small PP years).
- fig11 updated: panel A totals = combined, panel B = combined vs SMAP-only vs history.

### Snowpack (NOAA SNODAS) does not help
`scripts/40_snodas_counties.py`: snow water equivalent on Mar 1 / Mar 15 / Apr 1, county means (1 km). Big-snow springs
stand out (Mar 15 mean: 2019 115 mm, 2023 91 mm; 2024 0.3 mm). Adding it to the rain model: county r (Jul 5) 0.47 → 0.44,
combined MAE 3.9 → 4.1. Likely because SMAP's April soil moisture already records snowmelt once it soaks in, and with 4–10
training years each extra input adds noise. Kept out of the forecast. (Negative result, worth one line in the paper.)

## 2026-12-03 (evening): Does the radar method work in a flood year? Sentinel-1, 2019 (region 171D066, 10 SD counties)
> ⚠ Some numbers in this entry were corrected in the **Dec 3 audit** at the end of this notebook.

NISAR only exists for 2026, so we tested the same field-vs-neighbors radar method on **Sentinel-1 C-band in 2019**, the
record prevented-planting year (`scripts/38_s1_past_year.py`, `scripts/39_s1_2019_test.py`). OPERA RTC-S1 has been
reprocessed back to 2017; 33 dates (tracks 034 + 136, Apr–Oct 2019). Images were reduced to per-field stats on the fly
and never stored (≈0 GB disk).

**Independent field truth for a past year:** USDA's Cropland Data Layer (CDL) 2019 marks fields that grew corn/soy in
2018 but nothing in 2019 as class 61 "fallow/idle cropland". In this region 36% of those fields were fallow/idle, and the
CDL fallow share per county matches FSA's PP share almost perfectly: **county r = 0.989**. So for past years we have
field-level labels from a source that has nothing to do with radar or with our optical rule.

Leave-one-county-out (train on 9 counties, predict the 10th), 36,686 fields with CDL truth:
| features | field AUC | county r vs FSA | county MAE (pts) |
|---|---|---|---|
| neighbor-relative only (12) | 0.948 | **0.879** | 4.9 |
| absolute dB only (17) | 0.949 | 0.827 | 5.4 |
| all (29) | **0.957** | 0.852 | 5.2 |
Best single features: lowest summer VH relative to neighbors (AUC 0.85), September VH (0.83), August VH (0.82):
unplanted fields stay low in cross-pol backscatter all summer (no canopy), exactly the NISAR result.

**Worry answered:** in 2019 more than a third of fields in a 10 km cell were unplanted, so the "neighbor median" is
partly made of unplanted fields. The relative features still work and give the best county estimates; the median is
still pulled toward planted fields as long as fewer than half are unplanted (true here except locally).
Caveat: trained with *same-year* labels from other counties. Next: train on 2019 → predict **2020** (19% PP here, 9–25%
by county) to test transfer across years.

### Across years: train on 2019 → predict 2020, and the reverse (Sentinel-1, 171D066; `scripts/41_s1_cross_year.py`)
> ⚠ Some numbers in this entry were corrected in the **Dec 3 audit** at the end of this notebook.
2020: 41,806 fields, CDL fallow 17.8%; FSA corn+soy PP 18.8% (counties 9–25%, a narrow range).
Fields for year Y: CDL Y−1 ∈ {corn, soy, fallow}. Model fit on one year, applied unchanged to the other. Compared with a
same-year leave-one-county-out model (needs that year's labels). "EM" = prior-shift correction (Saerens et al. 2002):
the new year's unplanted rate is re-estimated from the model's own predictions, then each field's odds are rescaled.

| direction | features | field AUC | county r vs FSA | MAE pts | predicted / FSA share |
|---|---|---|---|---|---|
| 2019 → 2020 | all, no correction | 0.956 | 0.24 | 5.3 | 22.1% / 18.8% |
| 2019 → 2020 | all + EM | 0.956 | 0.41 | 4.6 | 15.6% / 18.8% |
| 2019 → 2020 | absolute + EM | 0.955 | **0.50** | **3.8** | **18.5% / 18.8%** |
| 2019 → 2020 | neighbor-relative + EM | 0.927 | 0.01 | 6.3 | 23.4% / 18.8% |
| 2020 same-year LOCO | all | 0.977 | 0.56 | 4.3 | 14.6% / 18.8% |
| 2020 → 2019 | all + EM | 0.928 | **0.90** | 4.7 | **35.3% / 34.4%** |
| 2020 → 2019 | absolute + EM | 0.919 | 0.92 | 8.1 | 39.9% / 34.4% |
| 2019 same-year LOCO | all | 0.956 | 0.85 | 5.2 | 33.9% / 34.4% |

Findings:
1. **Field ranking transfers across years** (AUC 0.92–0.96 trained on the *other* year vs 0.95–0.98 same-year).
2. **The county level needs the rate corrected**: a model trained in a 36% year over-predicts a 19% year (and vice versa).
   EM prior-shift fixes most of it with *no labels from the new year* (2019: 35.3% vs 34.4%; 2020 absolute: 18.5% vs 18.8%).
3. **Neighbor-relative features don't transfer across years** (r ≈ 0 for 2019 → 2020), though they're best within a year.
   In a flood year the 10 km "neighbors" are partly unplanted themselves, so "X dB below neighbors" means a different
   thing than in a normal year. Absolute backscatter (with EM) transfers better. Good in-year features ≠ good across years.
4. 2020's county pattern is harder (r 0.41–0.56 even same-year) because counties only range 9–25%; 2019's range is 18–57%.
5. Side note: CDL fallow (by acres, fields that were corn/soy/fallow the year before) undercounts FSA PP by ~9 points in
   **both** years (2019: 25.7% vs 34.4%; 2020: 9.9% vs 18.8%), though county r is 0.99 / 0.93. Not cover crops (oats,
   rye, wheat together < 5%). More likely partial-field PP (FSA counts the unplantable *part* of a field; CDL labels whole
   30 m pixels by their dominant cover) and weedy unplanted ground mapped as the neighbor crop. CDL fallow is a very good
   *pattern* label, not a complete *count*; this is also why EM-corrected radar shares land closer to FSA than CDL does.
**Why this matters for NISAR:** the method can be trained on past years' public USDA maps and reused in a new year
without new labels; only the overall rate needs re-estimating. That's the path to a 2026 NISAR field map without
waiting for CDL 2026 (Feb 2027). Fig 12.

### Past years → 2026: a near-zero year is the hard case (Sentinel-1, 171D066)
2026 here: FSA corn+soy PP **2.2%** (counties 0–5.4%). Model trained on 2019 + 2020 CDL labels, applied to 2026 S1 (27 dates,
S1A + S1C). No 2026 CDL yet (out Feb 2027), so only county scores.

| 2026, 10 SD counties | county r | MAE pts | predicted share |
|---|---|---|---|
| NISAR LLP (same-year; trained on *other counties'* 2026 FSA) | **0.83** | 1.1 | 1.4% |
| spatial baseline (needs same-year FSA nearby) | 0.97 | 0.8 | 1.7% |
| S1 2019+2020 → 2026, labels corn/soy vs fallow, all + EM | 0.16 | 3.7 | 5.0% |
| S1 2019+2020 → 2026, **all crops = planted**, all, uncorrected | **0.70** | 5.2 | 6.8% |
| same, classify & count | 0.25 | 1.6 | 2.5% |
| same, + EM | 0.56 | 1.6 | 0.0% (EM collapses) |

- With labels "fallow vs corn/soy", a model trained in flood years flags ~3% of acres as unplanted in a dry year
  (false alarms swamp a 2% signal). Not explained by fallow history (fields fallow in 2025: p 0.18, but only 61 fields).
- Counting **all planted crops** (wheat, oats, sunflower, …) as "planted" in the training labels fixes much of the
  *pattern*: 2026 county r 0.45 → 0.70; also 2019 → 2020: county r with EM 0.41 → 0.72; 2020 same-year LOCO 0.56 → 0.83.
  The model had never seen what a small-grain field looks like in July–Sept (harvested early, low cross-pol), so it
  called them unplanted.
- The **overall rate** is the weak point of past-year transfer: EM prior-shift is unstable at the extremes (2026 → 0%;
  2019 → 2020 all-crops → 4.7% vs 18.8%), and classify & count under-estimates big years.
- **Design conclusion (same as the forecast):** radar is best at the *pattern* (which counties, which fields); the
  *level* should come from a source built for it (SMAP + rain forecast, or same-year NISAR LLP / FSA).
- To do (Feb 2027): when CDL 2026 is released, score 2026 fields and check which crops the false alarms were.

### Replication in a second region: 070D067 (Turner, Yankton, Hutchinson, Bon Homme, Clay SD)
> ⚠ Some numbers in this entry were corrected in the **Dec 3 audit** at the end of this notebook.
Same scripts, 63 (2019) and 58 (2020) Sentinel-1 dates. 2019: 54.6% PP (43–69% by county), 2020: 4.6%.
| test | features | field AUC | county r | predicted / FSA share |
|---|---|---|---|---|
| 2019 leave-one-county-out | neighbor-relative | 0.977 | 0.98 | MAE 2.2 pts |
| 2019 leave-one-county-out | all | 0.986 | 0.97 | MAE 2.8 pts |
| 2019 → 2020 | all + EM | 0.980 | 0.91 | 2.6% / 4.6% (uncorrected 14.2%) |
| 2019 → 2020 | absolute + EM | 0.976 | 0.93 | 4.1% / 4.6% |
| 2020 → 2019 | all + EM | 0.947 | 0.95 | 41.2% / 54.6% (uncorrected 21.7%) |
CDL fallow vs FSA county r: 0.994 (2019), 0.952 (2020).

**What replicates across both regions:** (1) flood-year field AUC 0.95–0.99 vs CDL; (2) field ranking transfers across
years (AUC 0.92–0.98); (3) county pattern transfers when the year has real spread (r 0.90–0.95 in 3 of 4 cross-year
tests; the exception is 171D066 2020, counties 9–25%); (4) EM prior-shift moves the level most of the way but not all
the way for extreme shifts (3% ↔ 55%).
**What does not replicate:** "neighbor-relative features don't transfer across years" was true in 171D066 (r ≈ 0) but
not here (r 0.83–0.89). Downgrade it to "less reliable across years than absolute + relative together". Default
recommendation: **all features + EM**.

### A complete estimate with no labels from the estimated year (`scripts/43_two_stage_no_labels.py`)
> ⚠ Some numbers in this entry were corrected in the **Dec 3 audit** at the end of this notebook.
Pattern = Sentinel-1 model trained on another year's CDL (all crops = planted), applied unchanged. Level = past-years-only
forecast (SMAP + IMERG + earlier FSA, data through Jul 31) summed over the same counties. 5 region-years, 40 county-years.
(For 2019 the radar model comes from 2020, a later year; 2020 and 2026 use only earlier years.)

| county r / MAE pts | 070D067 2019 (55%) | 070D067 2020 (5%) | 171D066 2019 (34%) | 171D066 2020 (19%) | 171D066 2026 (2%) | pooled |
|---|---|---|---|---|---|---|
| history | 0.32 / 49.4 | 0.86 / 8.9 | 0.43 / 34.9 | −0.08 / 9.0 | 0.15 / 5.5 | −0.57 / 19.6 |
| forecast alone | −0.19 / 32.2 | 0.92 / 1.9 | 0.61 / 18.7 | 0.19 / 5.3 | 0.39 / 1.1 | 0.80 / 10.5 |
| radar + EM | **0.96 / 12.7** | 0.60 / 4.3 | 0.93 / **4.7** | 0.72 / 12.8 | 0.56 / 1.6 | 0.94 / **6.9** |
| radar pattern × forecast level | 0.91 / 32.8 | **0.94 / 1.7** | 0.94 / 17.0 | 0.43 / **4.3** | 0.70 / 1.4 | 0.86 / 10.0 |
| radar pattern × avg(forecast, EM) level | 0.91 / 22.8 | 0.94 / 3.0 | 0.94 / 8.1 | 0.43 / 6.8 | 0.70 / 1.5 | **0.95** / 7.3 |

- **The two level sources fail in opposite situations.** Radar + EM nails big years (171D066 2019: 33.0% vs 34.4%)
  but collapses toward 0% in small years (EM is unstable when the rate is near 0). The forecast is right in small years
  but far too low *locally* in 2019 (17.5% vs 34.4%; 20.7% vs 54.6%): its 3-state total was right, but these SD
  counties were the extreme tail, and with 4 training years it can't predict 55%.
- **Radar gives the county pattern** in every year with real spread (r 0.91–0.94); the weak cases are years where
  counties barely differ (171D066 2020: 9–25%).
- All methods under-predict the pooled level (13–14% vs 21%): extremes are the hard part.
- Averaging the two levels is a reasonable hedge (pooled r 0.95, MAE 7.3) but with 5 region-years it's exploratory, not
  a tuned method. Honest summary for the paper: *with no same-year labels, radar trained on past USDA maps gets the
  pattern; getting the level right in extreme years is the open problem.*
- Added **070D067 2026** (54 S1 dates; FSA PP = **0%** in all 5 counties): uncorrected radar flags 5.2% of acres (the
  false-alarm floor); EM-corrected 0.0% and the forecast 0.1%, both right. No pattern to score (all zeros).
  Pooled over 6 region-years / 45 county-years: radar + EM r 0.94, MAE 6.1; pattern × avg level r 0.95, MAE 6.5;
  forecast alone r 0.83, MAE 9.4; history r −0.54, MAE 18.2.

## 2026-12-03 (night): Dec 3 audit: everything from today re-checked

Will asked for a full check of the day's work. What was checked, what was wrong, what changed.

**Bugs / leaks fixed**
| # | problem | fix | effect on results |
|---|---|---|---|
| 1 | Forecast (step 34) used the **test year's** corn+soy acreage (`base`, from the same FSA report as the answer) to turn shares into acres, to weight the two-stage rescaling and to pick counties | use each county's **previous-year** base (`base_known`); the true base only for FSA's own total | yearly totals r 0.91 → **0.88 ± 0.03** (5 seeds); 2019 forecast 5.2M → **4.9M** (FSA 5.7M); county pattern unchanged (0.47 → 0.48) |
| 2 | EM prior-shift (step 41): training prior per field, but the new-year prior was acre-weighted (inconsistent with Saerens et al.) | both per field; clip probabilities | 171D066 2019→2020: 15.6% → **19.0%** (FSA 18.8%), r 0.41 → 0.32; 2020→2019: 35.3% → **37.9%** (34.4%); 070D067 2019→2020: 2.6% → **3.8%** (4.6%); pooled no-label radar+EM r 0.94, MAE 6.1 → **5.5** |
| 3 | Steps 39/41 named output tables by year only, so region 070D067 **overwrote** 171D066's tables and fig12 silently showed the wrong region | region in every filename (`s1_<region>_…`, `s1_cross_<region>_…`); fig12 = 171D066, `figS_s1_070D067.png` = 2nd region; all runs redone | numbers in the notes were right (they came from screen output at the time); 2019 results reproduce exactly |
| 4 | Step 43 weighted by test-year acres too | `base_known` for every weighting step | pooled table above |

**Number corrections (reading errors, no code bug)**
- Marshall County corn+soy PP share: 28% (2019), 45% (2020), 29% (2022), 9–13% (2023–24), mean 2015–25 **12%**, median 2.8%
  (notes had 30/47/32%, ~13%). "Sentinel-1 saw it 1.5 times" = valid looks of the OPERA **DSWx-S1** water product.
- CDL vs FSA 2019 in 171D066: the 34% was a share of **fields**; by **acres** CDL fallow is 25.7% vs FSA 34.4% (the ~9-point
  undercount noted later). County r 0.989 is acre-based and stands.
- With fix 2, "absolute + EM gives 18.5% vs 18.8%" no longer holds (now 23.6%); "all + EM" gives 19.0%.

**Seed check (new):** forecast re-run with 5 XGBoost seeds (`forecast_seed_check.csv`). Over ~195 counties results are
stable: 2019–2025 mean county r sd ≤ 0.02, per-year r sd ≤ 0.04. Jul 5: combined r 0.477 ± 0.002, MAE 3.88 ± 0.05;
SMAP + history 0.417; + snow 0.434; + VIIRS 0.379; history 0.382. So rain helps, snow and VIIRS don't, robustly.
But r over one 5–10-county region-year is fragile (171D066 2019 forecast r moved 0.61 → 0.31 just from row order).

**Verified correct (no change):** refactored field-stats code reproduces saved stats exactly (64,754 fields, max diff 0);
IMERG grid orientation (east and south wetter, as expected); SNODAS grid vs file header (≤0.0004°, units mm); VIIRS QA
handling; earlier headline numbers (LLP r 0.773, MAE 1.07, 530k vs 555k; Jul 5 r 0.79; Jun 10 SMAP 0.73) match tables;
Earthdata token not in any project file or git history; no temp files left; 160 GB free.

**Known minor caveats (not fixed, stated):** VIIRS "normal" is a median over all 12 years incl. the test year (could
only flatter VIIRS; it still lost). CSB field polygons and the cropland filter use CDL 2018–2025, which includes the
estimated year, but the filter counts fallow years like crop years, so inclusion doesn't depend on being planted.
For 2019 the radar model is trained on 2020 (a later year). LLP drops to r 0.48 when a whole NISAR frame is held out
(now in Limitations).

### Audit pass 2 (same night): data integrity, reproducibility, statistics
**Data integrity (all OK):** IMERG cubes have no fill values, NaNs or negatives (max cell-day 189 mm; a fill-value guard was
added anyway). An independent re-count of county rain (polygon test instead of rasterizing) matches the table (Cass 128.3 vs
128.3 mm; Marshall 162.4 vs 162.4; Hennepin 108.2 vs 109.0, boundary approximation). All 120 VIIRS pixel files load with the
right length, including those from the run that hung; cloudy composites (up to 76% missing) are handled by the 50-pixel
minimum. SNODAS table complete, 0–228 mm. No NaNs in the no-label table.

**Reproducibility gap fixed:** four results quoted in the notes had come from interactive one-off commands. They are now in
`scripts/45_extra_analyses.py` with tables: `llp_history_blend.csv`, `marshall_history.csv`, `cdl_vs_fsa_level.csv`,
`nisar_vs_s1_2026_171D066.csv`. All reproduce the quoted numbers. README pointed at a script name that doesn't exist
(`01_fsa_prevented_planting.py` → `01_fsa_download.py`); every other script/file named in the docs exists.

**New finding from C:** the CDL-vs-FSA undercount is **region-specific**: 9 points in 171D066 (25.7% vs 34.4% in 2019,
9.9% vs 18.8% in 2020) but only 2–3 in 070D067 (52.6% vs 54.6%; 1.8% vs 4.6%). "~9 points in both years" was too general.

**Statistics: claims softened where the evidence is weaker than the wording**
- *Rain helps pick counties:* vs SMAP + history, +0.06 r and −0.46 MAE on average, better in 5 of 7 test years, but paired
  t-test p = 0.25 (r) / 0.14 (MAE). **Promising, not significant** with 7 years. (Forecast vs county history on error IS
  significant: 3.9 vs 5.8 pts, 6 of 7 years, p = 0.03.)
- *VIIRS hurts:* worse in 5 of 7 years, p = 0.36 → "doesn't help". Snow: no gain (3 of 7 years better, p = 0.67).
- *Median history beats last year as LLP's partner:* both blends beat LLP alone (bootstrap r gain +0.07 [0.02, 0.13] and
  +0.05 [0.01, 0.10]) but median vs last year is not distinguishable (+0.02 [−0.01, +0.06]).
- *Small-n correlations now carry 95% CIs:* 2019 flood-year county r 0.88 (n 10) [0.56, 0.97]; 070D067 r 0.98 (n 5)
  [0.72, 1.00]; forecast yearly totals r 0.88 (n 8) [0.48, 0.98]; 2026 NISAR LLP in 171D066 r 0.83 [0.42, 0.96];
  171D066 2019→2020 cross-year r 0.32 [−0.38, 0.79] (not significant). LLP on 97 counties r 0.77: use the table's bootstrap
  CI [0.61, 0.90] (`llp_results.csv`), not the Fisher formula's [0.68, 0.84] (corrected in pass 3).
- *Pooled r in fig 13 is mostly about each year's level:* replacing every county by its region-year mean already gives
  pooled r 0.89 for radar + EM. The pattern score is r **within** each region-year with spread (5 groups): radar + EM 0.78,
  radar × averaged level 0.78, forecast 0.38, history 0.34. fig13 now prints both numbers; captions/fact sheet updated.

### Audit pass 3 (same night): side effects, doc consistency, older numbers
- **Code:** every script and module compiles and imports. Consumers of changed code checked: field-stats callers (steps 08,
  20, 21) use the same interface; the multi-region model (25) builds tables without Sentinel-1, so the new per-year S1
  folders don't affect it. Fixed a latent mismatch: `build_region_table(with_s1=True)` only looked for the old folder name
  and would have skipped `s1stats_2026`.
- **Older numbers spot-checked against tables, all match:** L vs C at four horizons (0.90/0.86/0.79/0.77 vs 0.85/0.73/0.68/0.56),
  NISAR soil moisture 0.94, coherence 0.96, SM + coherence 0.97, all-NISAR 0.95 / PR-AUC 0.60, DSWx −0.29, pre-season SM 0.91,
  field model r 0.90 [0.69, 0.98], 185k vs 255k ac, seeds 0.904 ± 0.004, early warning 0.79/0.86/0.88, pixel model 0.94 / 357k.
- **Selective statement fixed:** "label thresholds −0.20 to −0.35: r 0.76–0.91" left out the loosest threshold tested
  (−0.15), where r falls to 0.53–0.77. Now stated, and the limitation no longer says simply "robust".
- **Wording that overstated:** fig 12 caption ("agrees almost perfectly" → pattern r 0.99 but ~9 points fewer acres);
  fig 13 caption ("gets the year's level" → roughly right in big years, too low in small ones); a limitation from pass 1
  recommended pooled numbers, contradicting the pass-2 finding (fixed); PDF outline still said "VIIRS hurts" (fixed);
  fact sheet item 12 still had the old SMAP + history r 0.45 (now 0.42–0.46, 5-seed means).
- **CI inconsistency:** pass 2 quoted LLP r 0.77 with a Fisher CI [0.68, 0.84]; the results table's bootstrap CI is
  [0.61, 0.90]. The bootstrap is the one to use (fact sheet already had it).
- **README:** heading said "12 counties" over results that now span 3 states and 12 years; fig 13 wasn't mentioned. Fixed.
- **FSA release:** 2019 and 2015–2025 use final January releases; 2026 uses Nov 5 data. Added a pre-deadline step: rerun
  the 2026 validations when FSA's December update posts (~Dec 10), with the exact steps, to the PDF outline.
- **Git:** 164 tracked files, largest 3 MB; data/ and logs/ ignored; no token anywhere.

## 2026-12-03 (afternoon): Third Sentinel-1 region, 105A024 (16 MN + 8 SD counties)
Same scripts (38 → 39, 41, 42, 43), Sentinel-1 tracks 063 + 136: 33 (2019), 32 (2020) and 27 (2026) date/track combos,
per-field stats only (≈0 GB). Bigger than the first two regions together: 24 counties, 91,684 fields with CDL truth in 2019.
FSA corn+soy PP: 2019 **16.7%** (counties 4–38%), 2020 **1.3%** (0–11%), 2026 **0.1%** (0–1%). So this region adds a
moderate flood year, not another extreme one, and mostly Minnesota counties.

| test | features | field AUC | county r | MAE pts | predicted / FSA |
|---|---|---|---|---|---|
| 2019 leave-one-county-out | neighbor-relative | 0.984 | 0.95 | 3.3 | |
| 2019 leave-one-county-out | all | 0.989 | 0.96 | 2.9 | |
| 2019 → 2020, corn/soy vs fallow labels | all + EM | 0.983 | 0.63 | 5.4 | 6.4% / 1.3% |
| 2019 → 2020, **all crops = planted** | all + EM | 0.970 | **0.85** | **1.2** | 0.4% / 1.3% |
| 2020 → 2019, corn/soy vs fallow labels | all + EM | 0.955 | 0.94 | 4.3 | 13.1% / 16.7% (uncorrected 5.6%) |
| 2020 → 2019, all crops = planted | all + EM | 0.951 | 0.94 | 5.6 | 11.7% / 16.7% |
| 2019 + 2020 → 2026, all crops = planted | all + EM | – | (0.70) | 0.2 | 0.0% / 0.1% |
CDL fallow vs FSA county r: 0.985 (2019), 0.90 (2020). By acres CDL fallow is 14.1% vs FSA 16.7% (2019) and 0.5% vs
1.3% (2020): a 1–3 point undercount like 070D067, not the 9 points of 171D066 (`cdl_vs_fsa_level.csv`).
Figure: `figS_s1_105A024.png` (step 42 now names only the counties farthest from the 1:1 line when there are more than 12,
and its caption names the states from the FIPS codes; it said "South Dakota" for every region).

**What replicates (now 3 regions, 39 counties; 171D066 / 070D067 / 105A024):** flood-year field AUC 0.95–0.96 / 0.98–0.99 /
0.98–0.99 and county r 0.85–0.88 / 0.97–0.98 / 0.95–0.96 (leave-one-county-out, neighbor-relative or all features); field
ranking transfers across years (AUC 0.95–0.98 here); the county pattern transfers *into* the flood year (2020 → 2019 r 0.94
here, 0.91 and 0.95 elsewhere); EM moves the level most of the way, but in 2 of 3 regions it stays short of the flood
year (13.1% vs 16.7% here; 41% vs 55% in 070D067; 171D066 overshoots slightly, 37.9% vs 34.4%).

**Why corn/soy-vs-fallow labels over-flag a dry year, now with evidence:** 2019 → 2020 over-predicts three SD counties
(Grant 19% vs FSA 3%, Codington 19% vs 11%, Deuel 16% vs 2%). Of the acres flagged unplanted there, **45% grew small
grains in 2020** (spring wheat 32%, oats 11%, rye and winter wheat 2%) and only 16% were actually fallow (CDL 2020;
`s1_false_alarm_crops_105A024.csv`, step 45 E). In the other 21 counties small grains are 23% of flagged acres and early-harvest
vegetables (dry beans, sweet corn, peas) another 14%. Small grains are cut in July, so they look unplanted to the late-summer
radar. Labelling every planted crop as "planted" fixes it (r 0.63 → 0.85, level 6.4% → 0.4%). This confirms the
171D066 guess ("the model had never seen a small-grain field in July–Sept") with field truth instead of a hunch.

**2026 here is a non-test for pattern:** county shares 0–1% (sd 0.3 pts). Every method gets the level (0.0–0.6% vs 0.1%);
the r values (0.6–0.8) come from three SD counties at ~1% and are not counted as a pattern score. Steps 44 and 45 now use
one rule for this: score a region-year's pattern only if FSA county shares vary (sd > 1 point). 070D067 2026 (0–0.13%)
and 105A024 2026 fall below it; `nisar_vs_s1_2026_<region>.csv` is written only for 171D066.

**No-label comparison (step 43, fig 13) with the third region:** 9 region-years, 117 county-years, 7 with spread.
| r / MAE pts | 105A024 2019 (17%) | 105A024 2020 (1.3%) | 105A024 2026 (0.1%) | pooled (117) | within a year (7 groups) |
|---|---|---|---|---|---|
| history | 0.28 / 17.4 | 0.35 / 2.9 | 0.53 / 2.0 | −0.15 / 11.6 | 0.33 |
| forecast alone | 0.07 / 8.3 | **0.95** / 1.2 | 0.74 / 0.2 | 0.80 / 5.7 | 0.42 |
| radar + EM | 0.94 / 5.6 | 0.85 / 1.2 | 0.70 / 0.2 | 0.95 / 3.5 | **0.81** |
| radar pattern × forecast level | 0.95 / **2.9** | 0.62 / 1.6 | 0.68 / 0.2 | 0.89 / 4.4 | |
| radar pattern × avg(forecast, EM) level | 0.95 / 3.8 | 0.62 / 1.4 | 0.68 / 0.1 | **0.96 / 3.4** | 0.78 |
- **105A024 2019 is the case the two-stage design was built for:** the forecast's level was about right (the region was
  not the extreme tail), radar supplied the pattern, and the product beat both parts (14.6% vs 16.7%, MAE 2.9).
- The forecast alone picked 2020's pattern here (r 0.95): the high counties were SD counties with a PP history.
- Earlier conclusions hold: radar gives the within-year pattern (0.81 vs 0.42 forecast, 0.33 history); the level in
  extreme years is the open problem.
- **Careful with the pooled MAE:** 5.5 → 3.5 is mostly composition. 105A024 adds 72 county-years, mostly low-share years
  where every method's error is small. It is not an improvement of the method.
