# Seeing the Fields That Never Got Planted

**Detecting prevented-planting cropland from NISAR L-band radar**
Presidential SI Challenge 2027, High School Trailblazer Track (solo entry)

## The problem
When fields are too wet to plant by the insurance "final planting date," farmers file
*prevented planting* claims. In 2019, flooding left a record 19.6 million acres unplanted and
those claims paid about $4.2 billion. Checking claims is slow and manual. Wet springs are also
cloudy, so optical satellites often can't see the fields when it matters.

## The idea
Radar sees through clouds and responds strongly to standing water, bare soil, and crop
canopy. NISAR (NASA-ISRO, launched 2025) is the first free L-band radar mission with
frequent repeat coverage over U.S. farmland. This project asks:

> Can NISAR L-band time series identify cropland fields that were never planted in the
> 2026 season (James River valley, ND/SD), and do the detections add up to the official FSA
> county prevented-planting totals?

## Results so far
First study area (2026 season, 12 James River valley counties, ND/SD), then 97 counties, then all of ND/SD/MN 2015–2026.
- 56,300 corn/soybean fields, 18 NISAR dates, radar-only model, every county tested by a model that never saw it.
- **County prevented-planting share vs. FSA farmer reports: r = 0.90** (field model; 95% CI 0.69–0.98) and
  **r = 0.94** (pixel model). FSA's 255k acres fall between the field model's 185k and the pixel model's 357k.
- **Early warning:** r = 0.79 using radar only through May 31; r = 0.88 by July 11. FSA's first data came Aug 12.
- Key discovery: prevented fields don't stay bare (cover crops and weeds). They're **behind their neighbors**
  at the end of the planting window, and radar sees soaked soil during planting.
- **More NISAR products help** (same out-of-county test): adding NISAR soil moisture and 12-day InSAR
  coherence raises county agreement to **r = 0.95–0.97** and the field map's PR-AUC from 0.56 to 0.60.
  Coherence catches the planting operation itself (fields left untouched while neighbors were planted).
  Visible standing water (OPERA DSWx) does *not* identify the fields (r = −0.29). See `outputs/figures/fig8_signal_timeline.png`.
- **Scaling test, 97 counties / 13 NISAR frames / 293k fields:** the optical-label method does *not* transfer
  (county r 0.21; "behind neighbors" also catches late planting and soybeans). Training directly on FSA county
  totals ("learning from label proportions", `scripts/29_llp.py`) gives **r 0.77, error 1.1 share points,
  530k predicted vs 555k FSA acres** on held-out counties. That matches a geography baseline that would need
  same-year FSA data (r 0.76) and beats it on error. See `outputs/figures/fig10_multiregion_validation.png`.
- **Forecast from past years only** (SMAP + FSA 2015–2025, all 206 ND/SD/MN counties): predicted yearly PP totals
  track FSA with r 0.88 across 2019–2026 using data through Jul 5 (2019: 4.9M predicted vs 5.7M actual). Adding NASA
  GPM IMERG satellite rainfall helps pick *which counties* on average (r 0.42 → 0.48; error 4.3 → 3.9 share points; better in
  5 of 7 test years, but with 7 years that is not statistically significant, p = 0.25). VIIRS greenness and SNODAS snowpack
  do not help (greenness can't tell drought from unplanted land). See `fig11`.
- **Flood-year test with Sentinel-1 (2019, before NISAR existed)**: against USDA's independent 2019 fallow map, the
  field-vs-neighbors radar method scores field AUC 0.95 and county r 0.88 vs FSA (10 counties; 95% CI 0.56–0.97), replicated in
  two more regions (5 SD counties: AUC 0.98, r 0.97; 24 MN/SD counties: AUC 0.99, r 0.96). A model trained on one year ranks
  fields in another year almost as well (AUC 0.91–0.98); the overall rate needs re-estimating (2020 → 2019: 37.9%
  predicted vs 34.4% FSA). In a near-zero year (2026 here, 2.2%) past-year models over-flag, so radar supplies the
  pattern and soil moisture / same-year NISAR supplies the level. See `fig12`.
- **No labels from the estimated year** (117 SD/MN county-years, `fig13`): a radar model trained on a *different* year's USDA
  map ranks counties within a year at r 0.81 on average, vs 0.42 for the soil-moisture/rain forecast and 0.33 for county
  history. Training labels must count every planted crop as "planted": small grains, cut in July, otherwise look unplanted. Getting the year's overall *level* right in extreme years is the open problem.
See `docs/FACT_SHEET.md` for every number and `docs/LAB_NOTEBOOK.md` for how we got there.

## Repo layout
| Path | What |
|---|---|
| `src/ppdetect/` | library code (data access, features, models, validation) |
| `scripts/` | numbered pipeline steps you run in order |
| `data/` | downloaded and derived data (git-ignored, re-creatable) |
| `outputs/figures`, `outputs/tables` | results that go in the write-up |
| `docs/LAB_NOTEBOOK.md` | dated log of every decision and result, in plain English |
| `docs/` | data notes, PDF outline, fact sheet, video plan |

## Running it
```bash
uv sync                    # install the environment
uv run python scripts/01_fsa_download.py
# ... see docs/LAB_NOTEBOOK.md for the full sequence. Newer steps:
# 33 SMAP counties, 34 multi-year forecast (SEED=n for the seed check), 36 VIIRS, 37 IMERG rain, 40 SNODAS snow,
# 38 Sentinel-1 for a past year, 39 flood-year test, 41 cross-year test, 43 no-label estimate, 45 small analyses,
# 35/42/44 figures 11-13 (42 <region> for each Sentinel-1 region; 41 takes --train 2019,2020 for two years),
# 46 website assets (site/assets/: figures, data.js, atlas.js; site/archive/v3.html), 48 3D scene data (terrain.json,
# terrain_radar.jpg: the Dickey County window's fields and radar), 47 build the website
# (site/index, how, results, compare, specs .html from site/src/ + shared css/site.css, js/; edit site/src/, not the
# built pages). Slides for the video: site/deck.html. Review board: site/review.html. Earlier drafts: site/archive/
```

NISAR access needs a free NASA Earthdata login (token in `~/.earthdata_token`). Downloads stop themselves if the
Mac would drop below 50 GB free (`src/ppdetect/diskguard.py`).

## Tools used
Code and analysis were developed with help from Claude (Anthropic), an SI coding assistant.
All data sources are public; see `docs/DATA_SOURCES.md`.
