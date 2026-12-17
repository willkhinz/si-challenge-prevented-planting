# Journal manuscript (full scientific paper)

`main.tex` is the full-length research article, written by Claude at Will's request on Dec 9, 2026 ("rewrite the paper
in much more detail ... this is going to be actually published ... This needs to be a full scientific publication").
It is separate from the competition PDF (`../main.tex`), which has to stay within 10 pages + a title page with the
SI Challenge's section names and is unchanged.

Structure: Abstract, Introduction, Study areas and data, Methods, Results, Discussion (with Limitations and
Responsible use), Conclusions, Data and code availability, Use of AI tools, Author contributions, Acknowledgements,
Funding, Competing interests, References, Appendix (frames, acquisition dates, glossary). No journal is chosen yet;
when one is, apply its rules (length, section order and names, reference style, figure format, AI and authorship
policy). Most journals do not allow an AI as an author, so Claude is credited in "Use of AI tools", not on the author
line.

## Where the numbers come from
- Tables 3--10 and the appendix tables are written by `make_tables.py` straight from `outputs/tables/` (no number
  copied by hand). It also writes `outputs/tables/no_label_within_year.csv` and `no_label_pooled_level_only.csv`.
- Numbers in the text come from `outputs/tables/` via `docs/FACT_SHEET.md` and `docs/LAB_NOTEBOOK.md`.
- Figures: `make_figures_journal.py` draws the study-area map, the workflow diagram and five result figures at print
  width from the same tables; the other figures are the print versions in `../figs/` (from `../make_figures.py`) and
  two images from `site/assets/`.

## Build and checks
```bash
cd ~/SI && .venv/bin/python paper/journal/make_tables.py && .venv/bin/python paper/journal/make_figures_journal.py
cd ~/SI/paper/journal && tectonic main.tex
(echo '\begin{document}'; cat sections/0[0-7]_*.tex) > /tmp/alltext.tex && \
  python3 ~/.claude/skills/verified-research-paper/scripts/checknumbers.py /tmp/alltext.tex ../../docs/FACT_SHEET.md ../../docs/LAB_NOTEBOOK.md ../../README.md
```
On Dec 9: 34 pages; the number check lists only 60,000 (the pixel-sampling cap in scripts/12b), 0.058 (= 3,092 /
53,335) and a table width.

## What only Will can write (blue brackets)
Name, affiliation and e-mail; submission date; repository address and archived DOI; his own account in "Use of AI
tools"; author contributions; acknowledgements of people who helped; funding; competing interests.

## Not yet done
- Independent verification: no verifier agents have checked this manuscript (the competition PDF had 19 runs).
- The blind labeling check (scripts/15) is not in the paper yet.
- FSA's December 2026 and final data: every 2026 result uses the November 5 data.
