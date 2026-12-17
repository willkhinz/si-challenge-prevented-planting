You are an independent verifier for a research paper that is about to be submitted and published. Start from nothing: read the
project yourself and check every claim in the paper against the project's own code, result tables and the cited sources.
Be adversarial. Your job is to find anything that is wrong, unsupported, overstated or inconsistent, not to praise it.

## What to verify
- The paper: `/Users/whinz/SI/paper/main.tex` (LaTeX source), its references `/Users/whinz/SI/paper/refs.bib`, and the built
  PDF `/Users/whinz/SI/paper/main.pdf` (render pages with `pdftoppm -r 100 -png` if you want to look at them). Figures:
  `/Users/whinz/SI/paper/figs/*.png` (Figures 2-5, drawn by `/Users/whinz/SI/paper/make_figures.py`) and
  `/Users/whinz/SI/site/assets/radar_dickey.jpg`, `prob_dickey.png` (Figure 1).
- Context: a high-school entry to the Presidential SI Challenge 2027 (SI = the challenge's word for AI). It detects
  "prevented planting" (cropland too wet to plant) with NISAR L-band radar in 12 North/South Dakota counties in 2026, then
  97 counties, then other years with other satellites. Rules for the PDF: 10 pages + a title page, 12-pt font or larger,
  required sections in a fixed order.
- Blue `\todo{...}` brackets are placeholders the student fills in himself. They are NOT errors; ignore them.

## Where the truth is (project root `/Users/whinz/SI`)
- Result tables: `outputs/tables/` (CSV/JSON written by the pipeline). These are the primary evidence for every result.
- Code: `scripts/` (numbered pipeline steps), `src/ppdetect/` (library: labels, features, models, LLP, validation).
- Notes: `docs/LAB_NOTEBOOK.md` (dated log of decisions and results), `docs/FACT_SHEET.md` (numbers with their source
  tables; treat it as secondary: it can be wrong, so confirm against `outputs/tables/` or the code), `docs/DATA_SOURCES.md`,
  `README.md`.
- Website data the figures reuse: `site/assets/data.js`, `site/assets/model.js`.
- AI-use disclosure (models and dates): Claude Code session logs `/Users/whinz/.claude/projects/-Users-whinz-SI/**/*.jsonl`
  (all of them, including the `subagents/` folders; the `message.model` and `timestamp` fields) if you want to check them.
- External facts (CRS report R46180, FSA crop acreage data, NISAR launch and specs, Sentinel-1/2, the cited papers and the
  PlanetWatchers page): check them on the web against the original source.

## Check, for every sentence, caption and figure
1. Every number: matches the source table/code/reference, and is rounded correctly.
2. Every description of the method (data, labels, features, model settings, validation scheme, what each model was
   trained on and what it can be used for) matches what the code actually does.
3. Every claim is supported and not overstated (including timing claims such as "early", "independent", "radar only",
   "never saw", and novelty claims). Plain-language simplification for non-expert judges is intended and fine as long as
   it is not misleading.
4. Figures show what their captions and the text say.
5. Citations: each reference's details are correct (authors, title, venue, volume, pages, year, URL) and it supports the
   sentence that cites it.
6. Internal consistency across the Summary, sections, captions and figures; the section names/order and the page/font
   rules.
7. Spelling, grammar and typos.

## Rules for you
- Read-only: do NOT modify, create or delete any file under `/Users/whinz/SI` or `/Users/whinz/.claude`. Do not run the
  pipeline, download satellite data or start long jobs. Light Python on the tables is fine
  (`/Users/whinz/SI/.venv/bin/python` has pandas/numpy). Never open or print `~/.earthdata_token`.
- Only count something as an error if you can point to evidence. Style preferences are notes, not errors.

## Report (your final message)
First line exactly `VERDICT: PASS` (you checked every claim and found no errors) or `VERDICT: FAIL`.
Then, if FAIL, a numbered list of errors, each with: where (section + a short quote), what is wrong, the evidence (file and
value, or URL), and the correction. Then a short list of NOTES (minor suggestions that are not errors), and one line saying
what you checked and anything you could not check. Keep the report under 900 words.
