# Physics 2 presentation (about five minutes)

A separate page from the competition site (`../site`): its own folder, styles and scripts. Nothing here is linked from the
site, and the site does not read anything from this folder. Deployed Dec 16, 2026 as its own Cloudflare Worker, `fields-physics2`: https://fields-physics2.hinzwilliam52.workers.dev (version `194993fd`).

**Open it:** double-click `index.html` (works offline except for the web font, which falls back to the system font), or run
the `presentation` preview server in `.claude/launch.json` (http://localhost:8771). It is online (above); any static host would also work.

**Keys:** ← → / space = slides, N = speaker notes and a five-minute clock, F = full screen. Slides can be opened by address
(`index.html#model`). The notes show on the same screen, so close them (N) while mirroring to a projector.

| Slide | Target end | What it holds |
|---|---|---|
| 1 Title | 0:15 | field map of a simulated area; violet dots (the truly unplanted fields) fade in |
| 2 The question | 0:50 | what prevented planting is, how big it gets, the question |
| 3 The physics | 1:45 | L-band, decibels, wet-soil reflection, canopy scattering (HV), three schematics |
| 4 The solution | 2:35 | compare with neighbors, 400 trees, results with their limits |
| 5 The research | 3:15 | seven tests as a dot plot of county r (12 counties, 2019 flood year in three regions, 97 counties), what held, what failed, what is not claimed, sources |
| 6 The adjustable model | 4:30 | threshold, share unplanted, county, area size, runs, seed; one area / where it breaks / real counties |
| 7 Why this matters | 5:00 | four reasons, the honest limits |

**Files:** `index.html` (content and speaker notes), `present.css`, `deck.js` (slides, notes, clock, physics schematics),
`live.js` (the adjustable model), `simcore.js` and `sim-data.js` (copies of `site/js/simcore.js` and
`site/assets/sim/data.js`, the engine and the real 2026 fields from `scripts/60_sim_assets.py`). If those two are
regenerated, copy them over again.

**Numbers on the slides** come from `docs/FACT_SHEET.md`: 19.6 M acres and about $4.2 B (2019, CRS R46180); 3,480,888 acres
and 618,767 in North Dakota (FSA, Nov 5, 2026); county r 0.90 (field model), 0.76 (3 dB rule), 185k vs 255k acres; HV
about +4 dB (May 23) and 2 to 3 dB lower (July) for unplanted fields. The research slide (all out-of-county tests): r 0.90 with 95% CI 0.69 to 0.98 (fact 4), simple rule 0.76 (fact 7), 2019 Sentinel-1 flood year r 0.88 / 0.97 to 0.98 / 0.95 to 0.96 and field AUC 0.95 to 0.99 (fact 15), 97 counties r 0.21 photo-label and 0.77 learned from other counties, neighbors baseline 0.76, 1.66 M vs 555k acres (fact 11), "never green" 7,744 of 271,851 acres (fact 1). It is the only slide whose chart is plain HTML and CSS (no script): rows are `li` elements with `--v` (or `--lo`/`--hi`) set to the value. The July 20 estimate date and its delivery caveat are
from fact 6.

**Redeploy:** copy `index.html present.css deck.js live.js simcore.js sim-data.js` (not this README) into a staging folder with a
`wrangler.jsonc` (`name` fields-physics2, account `a6e248fc1f00032201046a6487308200`, `assets.directory` the staging folder), then
`env -u CLOUDFLARE_API_TOKEN npx wrangler deploy -c wrangler.jsonc --profile personal`. The competition Worker `unsown` is a separate project and is not touched.
