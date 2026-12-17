# Journal manuscript v2 (continuous multi-agent verification copy)

Separate v2 copy of `paper/journal/`, created Dec 9, 2026 so `paper/journal/` remains untouched while v2 is iteratively audited and refined.

## Verification & update loop
- OpenCode main agent (`ses_da285731affeyWgdIgjhhhts5v`, `opencode/subq-savant-1.4-free`) runs continuous multi-subagent verification rounds against `/Users/whinz/SI/paper/journal_v2/` and writes consolidated round findings to `paper/journal_v2/verification/findings_log.md`.
- Every ~45 minutes, fixes verified against raw tables and scripts are applied here, `make_tables.py`, `make_figures_journal.py`, `verify_stats.py`, and `tectonic main.tex` are re-run, and the OpenCode loop continues on the updated `journal_v2/`.

## Build and checks
```bash
cd ~/SI && .venv/bin/python paper/journal_v2/make_tables.py && .venv/bin/python paper/journal_v2/make_figures_journal.py && .venv/bin/python paper/journal_v2/verify_stats.py
cd ~/SI/paper/journal_v2 && tectonic main.tex
```
