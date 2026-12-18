# Unsown: seeing the fields that never got planted

**Live site:** https://unsown-arbiter.hinzwilliam52.workers.dev  ·  **Live demo:** [simulate.html#play](https://unsown-arbiter.hinzwilliam52.workers.dev/simulate.html#play)  ·  **How it's built:** [built.html](https://unsown-arbiter.hinzwilliam52.workers.dev/built.html)

Built for **Arbiter Hacks V1** (General track).

Unsown estimates how much of each county's corn and soybean land was never planted ("prevented planting"), from NISAR, NASA and ISRO's new L-band radar satellite. Wet springs are cloudy, so camera satellites miss the weeks that matter; NISAR's 24 cm waves see through clouds. The model gives every field a chance that it was never planted, then adds the fields up into one number per county.

## What it does
- One estimate per county from radar alone, checked against the acres farmers reported to the USDA Farm Service Agency (FSA).
- A live demo that runs in the browser: change the threshold or pick a preset (a flood year, Dickey County) and every chart redraws.
- A ten-page site that explains the data, the model and its limits in plain language, with 3D scenes rendered in Blender.

## How it's built
Numbered Python scripts, run in order on one laptop, take NISAR's radar from NASA's servers to one number per county. Every chart on the site is drawn from the result tables they write.

| Step | What happens |
|---|---|
| Download | 18 NISAR passes, Mar 12 to Oct 14, 2026, read in chunks over the internet with earthaccess and h5py: a leaf echo (HV) and a soil echo (HH) on each. About 6 GB kept. |
| Fields | USDA NASS Crop Sequence Boundaries give the outline of every farmed field, so the radar is averaged field by field. |
| Neighbors | Each echo is also compared with the median field of its 10 km square. 70% of what the model learned comes from those comparisons. |
| Examples | On a clear Sentinel-2 photo from Jun 30, fields far less green than their neighbors became the examples of "unplanted": 3,092 of 53,335 fields. The model itself only ever sees radar. |
| Model | XGBoost: 400 trees, depth 5, learning rate 0.05, 107 radar inputs. |
| County | Field chances are added up per county and compared with FSA's numbers. |

## How it was checked
Every score is on counties the model never saw.
- **0.90** correlation with FSA's county numbers, first 12 counties (likely range 0.69 to 0.98).
- **0.77** across 97 counties in three states, with whole groups of counties held out (0.61 to 0.90).
- **0.86** with radar only up to Jun 29, first 12 counties.

Where it falls short:
- Holding out a whole NISAR image area drops the 97-county correlation from 0.77 to 0.48.
- Last year's FSA shares alone also reach 0.77; combined with the radar estimate, 0.82 to 0.84.
- It gets the pattern right but counts too few acres: 185k vs 255k in the first 12 counties.
- Uncertainty: 95% bootstrap intervals and 5 random seeds.

## What's next
- Check against FSA's final 2026 numbers (January 2027) and USDA's 2026 crop map (early 2027).
- Run it during the season: an estimate could be made around Jul 20, weeks before FSA's first release on Aug 12, but in 2026 the spring NISAR files were only produced on Aug 10.
- More NISAR seasons: one so far, and NASA still labels 2026 NISAR data "provisional".
- Get the level right in extreme years.

## Built with
- **Languages:** Python 3.12 (uv), HTML, CSS, JavaScript
- **Satellite data:** earthaccess, h5py, pystac-client, odc-stac; NASA Earthdata, Copernicus
- **Maps and analysis:** rasterio, geopandas, shapely, pyproj, xarray, numpy, pandas, scipy, scikit-learn, XGBoost, matplotlib
- **Site:** MapLibre GL JS over Esri World Imagery, Three.js, Blender (Cycles) with Poly Haven textures, Lenis, Playwright, ffmpeg
- **Hosting:** Cloudflare Workers
- **AI assistants:** Claude Code (Anthropic), Gemini in Google Antigravity, OpenCode

## Repo layout
| Path | What |
|---|---|
| `src/ppdetect/` | library code (data access, features, models, validation) |
| `scripts/` | numbered pipeline steps, run in order |
| `scripts/80`–`87` | this site: build (80), publish (81), the How it's built chapter's assets (82–85, Blender scenes in `scripts/built_scene/`), demo video (86–87) |
| `site_arbiter/` | the website (edit `site_arbiter/src/`, then run steps 80 and 81) |
| `outputs/figures`, `outputs/tables` | result tables and figures the site is drawn from |
| `docs/` | data notes, fact sheet and a dated lab notebook of every decision |
| `tools/arbiter/` | smoke test and live file check for the site |
| `data/` | downloaded and derived data (git-ignored, re-creatable) |

## Running it
```bash
uv sync                                       # install the environment
uv run python scripts/01_fsa_download.py      # then the numbered steps in order; see docs/LAB_NOTEBOOK.md
uv run python scripts/80_build_site_arbiter.py
uv run python scripts/81_publish_site_arbiter.py   # writes dist/site_arbiter/, the folder that is deployed
```
NISAR access needs a free NASA Earthdata login. All data sources are public; see `docs/DATA_SOURCES.md`.

NISAR data courtesy of NASA/JPL-Caltech and ISRO.
