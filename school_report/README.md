# School version of the NISAR prevented-planting report (Dec 11, 2026)

Separate from the Presidential SI Challenge project. Nothing in `paper/`, `site/`, `scripts/`, `outputs/`, `docs/`, `src/` or `tools/` was changed
(checked by file fingerprints before and after). This folder only reads the project's data and result tables.

- `school_report.pdf` / `school_report.tex`: the report, five sections as in the school's Scientific Method Project rubric
  (1 Problem, 2 Research, 3 Scientific Variables to Model, 4 Experiment, 5 Validity of Conclusion of Model).
- `sim_school.py`: the simulation tests (A threshold sweep, B Monte Carlo normal-to-extreme, D fields per cell, plus plots of two earlier sweeps).
  Calibrations are adjustable: `--T`, `--ncell`, `--reps`, `--seed`. Run: `cd ~/SI && .venv/bin/python school_report/sim_school.py`
- `make_tables.py`: writes the report's tables from `out/` (no number typed by hand). Run after `sim_school.py`.
- `out/`: every simulation output (CSV, `facts.json`, LaTeX tables). `figs/`: figures (copies of three project figures plus the new ones).
- `refs.bib`: the references (copied from the journal paper's checked bibliography; only those the report cites).
- Rebuild: `cd school_report && tectonic school_report.tex`

Blue brackets in the PDF are Will's to fill in (name, course, own account of his work). The AI-use paragraph must be in his own words.
