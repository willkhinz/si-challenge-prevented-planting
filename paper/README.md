# The project PDF (LaTeX)

`main.tex` is the project PDF: the nine required sections in the rules' order and with their exact names. Since Dec 4
it is a full draft, written and revised by Claude at Will's request (Will, Dec 4: "write the paper and make sure it is
perfect"), and disclosed as such under References and Acknowledgements. Will reads every line, puts it in his own
words where he wants to, and fills the blue `[brackets]`, which only he can write: name, grade, school, Team Leader,
video link, website address, the blind-check result, how his Team Leader helped, and his own account of what he did.

Every number in the text comes from `docs/FACT_SHEET.md` (each with its source table in `outputs/tables/`) or, for the
background, from the cited source. References are in `refs.bib`, each checked against its source on Dec 4; only cited
entries are listed, in the order they are cited.

## Build

```bash
cd ~/SI/paper && tectonic main.tex
```

That writes `main.pdf`. Tectonic (installed with Homebrew on Dec 4) fetches any LaTeX package it needs by itself, so
there is nothing else to install. Run it again after each edit.

## Figures

Figures 2 to 5 are paper versions of the website charts, drawn at the size they print so their text prints at 7 to
10 pt (the website files shrink to 5 to 6 pt on the page). Same numbers, colours and drawing code as
`scripts/53_site_figures.py`; the website is not touched. Redraw them after any change to the results:

```bash
cd ~/SI && .venv/bin/python paper/make_figures.py
```

They are written to `paper/figs/`; Figure 1 (`radar_dickey.jpg`, `prob_dickey.png`) comes from `site/assets/`.

## Checks after every edit

- `python3 paper/checknumbers.py` lists any number in the text that is not written the same way in the fact sheet,
  lab notebook or README (0 on Dec 4). A number it lists needs checking against `outputs/tables/` or its source.
- Page count: `pdfinfo main.pdf | grep Pages` must say 11 or fewer (10 pages + the title page; page numbers start at 1
  after the title page). On Dec 4 the draft is 11, with about half of page 10 free for the bracketed parts.

## Before submitting
- Rules: one PDF, at most 30 MB, **10 pages + the title page**, 12-pt font or larger. All text, captions included, is
  12 pt; the margins are 0.8 in (the rules set no margin).
- Search the PDF for `[`: none should be left. Then turn the `\todo` colour off (top of `main.tex`).
