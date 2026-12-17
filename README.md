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
| `docs/` | data notes, PDF outline, fact sheet, video plan; `docs/SUBMISSION_CHECKLIST.md` lists what Will still fills in before submitting |
| `site/` | the website (built from `site/src/` by step 47) and the video slide deck |
| `tools/sitecheck/` | browser checks for the website: glitches, Safari, accessibility, smoothness, print (see its README) |

## Running it
```bash
uv sync                    # install the environment
uv run python scripts/01_fsa_download.py
# ... see docs/LAB_NOTEBOOK.md for the full sequence. Newer steps:
# 33 SMAP counties, 34 multi-year forecast (SEED=n for the seed check), 36 VIIRS, 37 IMERG rain, 40 SNODAS snow,
# 38 Sentinel-1 for a past year, 39 flood-year test, 41 cross-year test, 43 no-label estimate, 45 small analyses,
# 35/42/44 figures 11-13 (42 <region> for each Sentinel-1 region; 41 takes --train 2019,2020 for two years),
# 46 website assets (site/assets/: figures, data.js, atlas.js; site/archive/v3.html), 48 3D scene data (terrain.json,
# terrain_radar.jpg: the Dickey County window's fields and radar; map/dickey.json: its lon/lat corners), 49 map data
# (site/assets/map/: counties, frames, states as lon/lat GeoJSON for the MapLibre maps), 50 the NISAR 3D model (run
# in Blender 5.2: blender -b --factory-startup -P scripts/50_nisar_model.py -- --render review,studio,space; real size
# from NASA/JPL diagrams, procedural textures; writes site/assets/nisar.glb (meshopt), site/assets/nisar_studio.webp,
# models/nisar.blend and Cycles stills in models/renders/), 47 build the website: seven pages (Dec 4), a short overview
# (index.html: the opening flight, In short, one full-screen Dive deeper button; no nav bar), the Dive deeper page
# (deeper.html: a card per chapter) and story, model, results, beyond and specs.html, each with the top nav, from site/src/<page>.html + _head/_splash/_nav/_foot/_footnotes + shared
# css/site.css, js/ (edit site/src/, not the built pages); a link to an id on another page is pointed at that page, and
# how.html / compare.html redirect to their chapters. Earlier versions: site/archive/overview-cards-dec4/ (the overview with chapter cards), site/archive/onepage-dec4/ (one long page),
# site/archive/multipage/ (the first five pages). Slides for the video: site/deck.html. Review board: site/review.html. Earlier drafts: site/archive/
# 52 the folder to upload (dist/site/: only what the public site uses; run after 47, with the same SITE_URL).
# 53 plain-language website charts (site/assets/site_signatures|signals|no_labels[_m].png: fig2, fig8 and fig13 redrawn
# with plain titles and site colours, a laptop and a phone layout each; run before 47; the paper figures are untouched).
# 54 data for the website's "Inside the model" chapter (site/assets/model.js): rebuilds Dickey County's field model
# exactly (checked against step 9c), three real example fields, their path through tree 1 and their chance after each of
# the 400 trees, and the final model's input shares (outputs/tables/model_design.json); run before 53 (site_model.png).
# It also writes site/assets/model3d.js for the model page's 3D view: every Dickey field's May 23 and Jul 22 leaf echo
# vs neighbors, its chance, camera label and acres, and the walk-through field's cuts in tree 1. The view's still
# pictures (site/assets/model3d_still[_m].jpg, shown without WebGL, with reduced motion and in print) are screenshots of
# it with the captions hidden.
# 51 the link-preview card for chat apps and social sites (site/assets/share.jpg, 1200x630, from the step 50 render)
# and the iPhone/iPad home-screen icon (site/assets/icon-180.png;
# needs Playwright: python3 scripts/51_share_card.py). Once the site has a home, build with SITE_URL=https://.../ so the
# preview image gets the full address that Facebook, X and LinkedIn need. The page also prints / saves as a clean PDF
# (the "print / save as PDF" @media print block in site/css/site.css).
# Name: Unsown (mark: a 3x3 grid of fields with the middle one empty). Look: Apple product page (type, nav, copy, +
# sheets, compare, specs) in Apple colours only (white, #f5f5f7, black), with sunday.ai's opening splash (pictograms
# turn into U-N-S-O-W-N; it plays on every load and reload, and the visitor scrolls to lift it) and visuals (inset
# night cards that widen, closing curtain; no top bar, no chapter rail and no red since Dec 4), plus thepitch.pt-style scroll motion (Lenis,
# word-mask headlines, odometer digits, self-drawing rules, media wipes, statement fill, ribbons, closing marquee).
# Skills: ~/.claude/skills/sunday-ai-design and ~/.claude/skills/thepitch-motion. Motion code: end of site/js/site.js
# and the MOTION block in site/css/site.css; all of it is off under reduced motion. Earlier versions: site/archive/
# sunday-blend/ (sunday colours) and site/archive/apple-3d/ (pure Apple 3D).
# 3D maps: MapLibre GL JS 6.18 (vendored in site/js/vendor/maplibre, BSD-3, the same library as the NASA Space Apps
# project) over Esri World Imagery; site/js/3d/mapkit.js sets it up, hero.js is the opening flight (the Blender NISAR as a
# Three.js custom layer, real radar image pinned to its corners, fields as fill-extrusions), counties.js the Results prisms.
```

NISAR access needs a free NASA Earthdata login (token in `~/.earthdata_token`). Downloads stop themselves if the
Mac would drop below 50 GB free (`src/ppdetect/diskguard.py`).

## Tools used
Code and analysis were developed with help from Claude (Anthropic), an SI coding assistant.
All data sources are public; see `docs/DATA_SOURCES.md`.
