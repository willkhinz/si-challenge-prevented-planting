# Site checks

Browser tests for the website (seven pages since Dec 4: `index.html` the overview, `deeper` the Dive deeper page, `story`, `model`, `results`, `beyond`,
`specs.html`; the deck and the print version). They drive a real Chrome through
Playwright, so run them with the system `python3` (which has Playwright), not the project `.venv`. Serve the site first:

```bash
python3 -m http.server 8780 --bind 127.0.0.1 --directory site
```

Every script writes its screenshots and reports into this folder (`shots/`, `*.png`, `*.json`, `*.pdf`, all ignored by git).
Sizes: `d` is a 1440x900 desktop, `m` a 390x844 phone; `audit.py` also takes any `WxH`.

**Which page:** the main checks open `PAGE` (default `index.html`, see `pagecfg.py`; only the overview plays the opening):
`PAGE=results.html python3 audit.py d`. `python3 each.py audit.py d` runs a check on every page (`TAIL=n` lines each).
Page-aware: audit, wk_audit, a11y, nojs, headshape, wk_headshape, orphans, layout, tips, shifts, tabs, printpdf, anchors.
`controls.py` opens results.html, then beyond.html for the flood-year tabs; `sitenumbers.py` reads every page.
The rest (opening, opening map, slow network, Back button ...) are about the overview and still open `index.html`.

| Script | What it checks |
|---|---|
| `audit.py d\|m\|WxH` | Walks the story a screen at a time: text that never appeared, anything wider than the screen, broken images, console errors, any file answering with an error. `SITE_BASE=http://localhost:8790/site/` checks the upload folder (serve `dist/` on 8790) |
| `wk_audit.cjs d\|m` | The same walk in WebKit (Safari's engine), through the Node Playwright of ~/Nasa_spaceapps/Final_Project_SARs (read only): `node wk_audit.cjs d` |
| `a11y.py d\|m` | Heading order, image alt text, names of buttons/links/controls, duplicate ids, focusable things hidden from screen readers, WCAG text contrast |
| `nogl.py` | The page with WebGL off: the 3D scenes must give way to their still pictures |
| `nojs.py d\|m` | The page with JavaScript off: every part of the story still readable (only the screen-reader summary and phone-only figures may be hidden) |
| `story.py` | The opening plays on every load and reload, and the old page addresses land on their chapter |
| `anchors.py` | Every in-page link on `PAGE` (footnotes, chevron links, buttons) glides to its target and leaves it just below the top nav; the page doesn't grow under the reader |
| `pageback.py` | Moving between pages keeps the place: chapter page -> nav link -> Back, and reload, land where the reader was; overview -> Dive deeper card -> Back replays the opening and lands at the card; overview reload starts at the top |
| `links.py [static]` | Every link between the pages names a page and an id which exist (static, no browser); then old one-page addresses (`index.html#results`) and `how.html` / `compare.html` arrive on the right page and chapter |
| `tabs.py` | Keyboard walk: every stop on screen with a focus ring |
| `perf.py d\|m speed label dpr cpu` | Frame times while scrolling the whole story, per chapter, and which scripts were busy |
| `droptrace.py d\|m speed dpr label` | Frames Chrome itself reports as dropped, per chapter |
| `mapsok.py` | Both maps draw their data (screenshots of the opening flight and the county prisms) |
| `tileretry.py` | Drops the first request for six satellite tiles: they must load on the retry, with no uncaught errors |
| `controls.py d\|m` | Drives every control by tap/drag (phone) or mouse and keyboard: 3D and map switches, comparison knob, frames switch, county list sort/filter/rows, number tables, Compare pickers, region tabs |
| `wk_controls.cjs` | Screenshots the menus, pickers, frames switch and region tabs in Chrome and WebKit at 1440 and 390 wide (`shots/ctl_*`), to compare how Safari draws them |
| `dropwhy.py m speed dpr from_y to_y` | Traces a stretch of scrolling and lists what the browser was busy with around each dropped frame |
| `orphans.py d\|m\|WxH [motion]` | Text blocks whose last line is a single word (with `motion`, headlines split into word masks as most visitors see them) |
| `wk_headshape.cjs WxH` | The same headline check in WebKit (Safari's engine): `node wk_headshape.cjs 390x844` |
| `headshape.py WxH` | Every big headline's lines at that size, flagging any line that is a single word |
| `layout.py d\|m\|WxH` | Each section's eyebrow, headline and lead paragraph: shared edges and the same gaps everywhere |
| `tips.py [WxH ...]` | Hovers every chart with a tooltip (dots, heat-map cells, a sweep across the plot) at 360, 390 and 1440 wide and fails if a tooltip reaches past 8 px from a screen edge (`PPkeep` in site.js slides them back in; Dec 4 the heat-map tip ran 40 px off a phone) |
| `cssparse.py` | Every top-level rule in `site/css/site.css` is one Chrome keeps: a stray brace silently drops the next rule (Dec 4: a leftover `}` from the removed rail dropped `.sec{padding}`, so every section lost its padding) |
| `sitenumbers.py` | Every number on the page looked up in the fact sheet, lab notebook and README; lists the ones written nowhere else |
| `weight.py d\|m` | What the first screen downloads, largest first |
| `printpdf.py` | Print / save as PDF, before and after scrolling (`print_fresh.pdf`, `print_scrolled.pdf`) |
| `deckshot.py` | Every slide of `site/deck.html`, errors, broken images, overflowing slides |
| `deckkeys.cjs` | The deck's controls in Chrome and WebKit: arrows, Home/End, N notes, O overview, Escape, end buttons, opening on `#9`: `node deckkeys.cjs` |
| `deck_orphans.py` | One-word last lines on every slide of the deck |
| `legend.py` | The opening flight's colour legend never covers its caption, at 11 window sizes (iPad, phones sideways, laptops) |
| `splashperf.py d\|m cpu dpr` | Frame times of the opening while the page loads behind it, per phase, with the long tasks and their scripts |
| `splashtrace.py d\|m cpu dpr` | The same opening at the compositor level: frames Chrome reports as dropped, per phase |
| `shifts.py d\|m` | Layout shifts (content jumping) while loading and while reading, with the elements that moved |
| `rotate.py [WxH WxH]` | Turning a phone mid-page (390x844 -> 844x390 -> back) at 11 stops, or resizing a window (e.g. `1440x900 1024x900`): the thing on the reading line stays on screen and turning back lands on the same pixel |
| `wk_rotate.cjs` | The same phone turn in WebKit (Safari's engine), which has no place-keeping of its own |
| `backnav.py d\|m` | Leaving the page by a link (from the opening map and from Results) and coming back with Back: the opening plays again, then lands where the reader was; smooth scrolling still answers; no errors |
| `wk_backnav.cjs d\|m` | The same in WebKit (Safari's engine) |
| `slownet.py d\|m [slow4g\|fast3g] [waterfall]` | The page on a throttled connection with an empty cache: when the opening lets the reader in, what the opening map shows 2-20 s later (no swap from the stand-in to 3D), bytes, errors; `waterfall` lists every download over 20 kB. Run it against `gzserve.py` (`SITE_BASE=http://localhost:8791/`) for real-host compression |
| `gzserve.py [port]` | Serves `site/` with gzip like a real host (default port 8791), for timing checks |
| `pills.py [WxH] [tag]` | Screenshots of the toggles, labels and maps (opening map, 3D county map, 2D map, Compare, studio) at a Chromebook-size 1366x768 by default: `shots/pills_<tag>_<W>_<spot>.png` |
| `states.py` | Every kind of link and button at rest, on hover and with keyboard focus, grouped so the odd ones out show |
| `offline.py d\|m [tiles]` | The page with jsDelivr (three.js, Lenis) and Google Fonts blocked, as on a strict school network (`tiles` also blocks the satellite imagery): opening still lifts, still pictures replace 3D, nothing hidden, no errors |
| `sheet.py out cols scale files...` | Contact sheet of screenshots |

The chapter-rail checks (`rail.py`, `railsweep.py`, `wk_railsweep.cjs`, `railroom.py`) moved to `old/` on Dec 4, when Will had the top bar and the chapter rail removed.
