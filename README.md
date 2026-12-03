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

> Can NISAR L-band time series identify cropland fields that were never planted in the wet
> 2026 season (NW Ohio), and do field-level detections add up to the official FSA
> county prevented-planting totals?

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
uv run python scripts/01_fsa_prevented_planting.py
# ... see docs/LAB_NOTEBOOK.md for the full sequence
```

NISAR access needs a free NASA Earthdata login saved in `~/.netrc`.

## Tools used
Code and analysis were developed with help from Claude (Anthropic), an SI coding assistant.
All data sources are public; see `docs/DATA_SOURCES.md`.
