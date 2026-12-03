# PDF outline: Trailblazer Track (High School)

Rules: one PDF, ≤ 30 MB, **10 pages + title page**, 12-pt font or larger. Required sections are in the order below.
Cite every SI tool used, for the project and for preparing the submission.
Will writes the final text in his own words. This outline supplies structure, numbers, and figures.
Numbers in [brackets] get filled from `outputs/tables/` once the pipeline finishes.

Scoring guide (Trailblazer, 100 pts) → where each section earns points:
Research Supporting Novelty 15 (tiebreak #1) · Challenge Definition & National Relevance 10 ·
SI Solution 20 (tiebreak #2) · Process & Learning 15 · Use & Validation of SI Concepts 20 · Safety 10 · Video 10

---

## 1. Title page
- Title: *Seeing the Fields That Never Got Planted: Detecting Prevented-Planting Cropland with NISAR L-band Radar*
- Will Hinz, grade [__], [school]; Team Leader: [teacher name], [school]
- Video link (no password): [__]

## 2. Summary (1 page max)
- Goal: an open, field-level tool that uses free NISAR radar to find cropland that was never planted, so
  prevented-planting claims can be checked faster and more fairly.
- Who's affected: farmers waiting on payments, crop-insurance adjusters, FSA county offices, taxpayers
  (2019: 19.6M acres, about $4.2B in PP indemnities).
- How SI helps: radar sees through the clouds of wet springs; a machine-learning model (gradient-boosted
  trees) learns the radar "signature" of a field that never grew a crop.
- Methods/tools: NISAR L2 GCOV (HH, HV), USDA Crop Sequence Boundaries (82,615 fields), Sentinel-2 NDVI
  reference labels, XGBoost, leave-one-county-out validation, FSA county totals as independent truth.
- Use: county map + per-field "please review" flags (not accusations).
- What I learned about responsible SI: labels can be wrong (my first labels missed 97% of PP), so validate against independent
  data; spatial leakage; don't over-claim; privacy of farm-level outputs.

## 3. The Objective (national challenge)
- PP is the largest single cause of crop-insurance payouts in wet years: 2019 PP indemnities were over $4.2B
  (CRS R46180). Corn PP was about 34% of all corn indemnities (farmdoc).
- Verification is manual and slow. Claims depend on adjusters and farmer reports. FSA data arrives months
  later (2026 data released Aug through Dec).
- 2026: 3.48M PP acres nationally; ND worst (619k). The study counties: 271,851 PP acres.
- Who benefits: farmers (faster, fairer payouts), RMA/insurers (targeted review), FSA, researchers.

## 4. The Solution
- Pipeline diagram: NISAR → stream only needed chunks → 20 m images → per-field radar time series →
  features (HV canopy growth, HH flooding, seasonal means) → model → field probability → county totals.
- Why radar and why L-band: canopy volume scattering (HV), soil moisture/water (HH), cloud-independent.
  L-band penetrates deeper into the canopy than C-band.
- Why this is better than alternatives: optical needs clear skies; FSA/CDL arrive months later; commercial
  tools are closed and paid.
- Three independent NISAR signals tell the same story (fig 8): backscatter (wet soil and canopy),
  soil moisture (L3 product), and InSAR coherence (whether the field was disturbed by planting).
  Combining them gives county r 0.95–0.97. Visible flood water (OPERA DSWx) does not help, which is itself a finding.
- Creativity: cross-sensor label transfer (optical teaches radar), engineering around 6.8 GB files by streaming
  only needed chunks, grid-aligned multi-sensor stack.
- **Scaling up changed the method (the most important part of the story):**
  - Stage 1 (12 counties): optical "behind its neighbors" labels → radar model: county r 0.90.
  - Stage 2 (97 counties, 13 NISAR frames, 293k fields): the same labels fail (r 0.21). They also catch
    late-planted fields and soybeans, which look the same as unplanted fields to optical sensors (fig 10A).
  - Stage 3: train on what we trust, FSA's county totals ("learning from label proportions", a custom
    XGBoost loss): r 0.77, 1.1 share-point error, 530k predicted vs 555k FSA acres (fig 10B). That ties a
    geography baseline that would need same-year FSA data and beats it on error.
  - Early: county signal complete by Jul 5 (r 0.79), five weeks before FSA's first release; SMAP gives r 0.73 by Jun 10.
  - Stage 4: forecast from past years only (SMAP soil moisture + IMERG satellite rainfall + FSA 2015–2025):
    region total r 0.88 by Jul 5; county pattern r 0.48 (history 0.38), error 3.9 vs 5.8 pts (fig 11; error gain vs history
    significant, p = 0.03; rain's extra gain is promising but not significant with 7 test years).
    Negative results worth stating: VIIRS greenness doesn't help (drought looks like no crops), snowpack adds nothing.
  - Stage 5: does the radar method work in a flood year? Sentinel-1 2019 (NISAR didn't exist): field AUC 0.95
    against USDA's independent 2019 fallow map, county r 0.88 vs FSA, neighbor comparison still works with
    a third of fields unplanted. Replicated in 2 more regions (5 SD counties: AUC 0.98, r 0.97; 24 MN/SD counties: AUC 0.99, r 0.96).
  - Stage 6: no labels from the estimated year (fig 13): radar trained on a *different* year's public USDA crop map ranks
    fields in a new year almost as well (AUC 0.91–0.98) and tracks the county pattern (r 0.81 within region-years vs 0.42
    for the forecast; pooled r 0.95 over 117 county-years, mostly from getting each year's level right). Training labels
    must count all crops as planted (45% of false alarms in the worst counties were small grains, harvested in July). Open problem: the overall level in extreme years (the forecast is too low, EM too low in small years).
- Product that follows from the evidence: county estimate (LLP) + within-county ranked "review" list of fields.

## 5. Safety
- Farm-level outputs are sensitive. Publish only county-level maps publicly. Field flags are "review"
  suggestions, never proof of fraud. Report the false-positive rate (field level: precision 0.67, so about 1 in 3 flags is wrong; that's why flags are for review only).
- Data: all public; CSB polygons are not ownership parcels and have no personal info. No personal data collected.
- Earthdata token kept outside the repo; no credentials in code.
- Physical safety: none (no fieldwork); [if any farmer/agent interviews: consent].

## 6. Research Supporting the Novel Approach
- Lawal et al. 2021 (Remote Sensing 13:2430): Sentinel-1 C-band + Landsat flood mapping ∩ CDL fallow,
  South Dakota 2019, **county-level** totals within 10% of FSA; relies on CDL, which publishes months later.
- 2025 SAR study of prevented rice sowing in coastal India (insurance).
- Commercial: PlanetWatchers, Agrograph (closed, paid); patent US10062119B2.
- **Our differences:** (1) first use of **NISAR L-band** for U.S. PP (no published study found, as of Dec 2026);
  (2) field-level, open-source, free; (3) independent of CDL/FSA at run time: county r = 0.79 with radar through May 31 and 0.88 by Jul 11, vs FSA's first release Aug 12;
  (4) explicit out-of-county validation.

## 7. Learning Achievements (solo)
- What I learned: SAR physics (HH/HV, speckle, dB), HDF5 remote reads, geospatial grids/projections,
  labeling strategy, spatial cross-validation, honest evaluation.
- Challenges: Ohio pivot after reading FSA data; 6.8 GB files vs. a full disk (streaming); the Sentinel-2 double-offset
  bug; the failed "never green" labels and the negative correlation (moisture confound); the overestimating v2 model.
- How the Team Leader helped: [__].
- How I verified SI outputs: blind hand-labeled sample (results from `15_score_blind_labels.py`); county check r = 0.90 (CI 0.69–0.98);
  checked SI-written code by reading and testing each step (see LAB_NOTEBOOK).
- Accuracy: county r = 0.90 (field model) / 0.94 (pixel model); acres 185k / 357k vs FSA 255k; field ROC-AUC 0.95, PR-AUC 0.56; clear-cut fields F1 0.90.

## 8. Next Steps (3 more weeks / regionals)
- Sentinel-1 C-band vs NISAR L-band: done (L-band ahead at every horizon; fig 9).
- ~100-county validation: done (fig 10).
- Marshall County SD: explained (chronic pothole flooding before NISAR's first Jun 21 image; partial-field ponds).
- Pre-season risk map from April soil moisture (signal seen, needs more counties and years).
- Test with a crop-insurance agent or FSA county office (target-audience feedback, required for regionals).
- Web map (county view public, field view gated).
- **Before Dec 18:** FSA should post a December update (~Dec 10). Download it, point `FSA_FILES[2026]` in
  `src/ppdetect/fsa.py` at it, and rerun steps 29, 32, 34, 41/43 (2026 runs), 45 and the figure scripts; update numbers.
- 2019 with C-band: done (Stage 5). Next: train on past years' USDA fallow maps → apply to 2026; other states.

## 9. References and Acknowledgements
- Data: NASA/ISRO NISAR (ASF DAAC), NASA SMAP L4, NASA GPM IMERG (GES DISC), OPERA RTC-S1 & DSWx, NASA/NOAA VIIRS VNP13A1,
  NOAA SNODAS (NSIDC), USDA NASS Cropland Data Layer, USDA FSA crop acreage, USDA NASS CSB, ESA Copernicus Sentinel-2 (AWS/Element 84), Census TIGER.
- Papers: Lawal et al. 2021; CRS R46180; others.
- SI tools: Claude (Anthropic) used for coding, data pipeline, and analysis assistance; [any other].
- Software: Python, xgboost, geopandas, rasterio, h5py, earthaccess, odc-stac.
