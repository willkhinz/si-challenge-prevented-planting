# Website: corrections (applied locally Dec 10, 2026; not yet published)

Will asked on Dec 10 to "correct everything to the current version". Everything in sections 1-4 below is now fixed in
`site/src/` and `site/deck.html`, the site was rebuilt (`scripts/47_build_site.py`) and checked (layout audit desktop and
phone: 0 issues on all 7 pages; numbers check: only the 5 long-standing flags; the changed slides looked at one by one).
The live site at https://unsown.hinzwilliam52.workers.dev still shows the old version until it is published again
(`scripts/52_publish_site.py` makes `dist/site/`, the folder to upload to the Cloudflare Worker `unsown`).
The pre-correction files are kept in `logs/site-src.bak-20261210/`.

## 1. "Ready by July 5, five weeks before FSA" (fixed)
Footer of every page, overview, Dive deeper, Results, Beyond, Tech Specs and the slides now say the radar signal is there
by late June (r 0.86 with radar to Jun 29), that an estimate needs this year's labels (photos to Jul 19, so about
Jul 20) and radar delivered within days, and that in 2026 the spring NISAR files were only produced on Aug 10. The
97-county Jul 5 number (0.79) is no longer called an early warning: it learns from other counties' FSA totals.

## 2. L-band "ahead at every point in the season" (fixed)
Now "had a higher correlation with FSA than C-band at every point tested", with the Spearman caveat (ranked by order
alone the two were close) on Results and in the fact sheet.

## 3. Numbers (fixed)
| Where | Was | Now |
|---|---|---|
| Beyond (twice), slide 13 | 2019 forecast 4.9M | **4.6M** (average of five runs) |
| Forecast chart (Dive deeper, Beyond, slide 13) | drew one run (2019: 4.85M) | draws the five-run average (2019: 4.63M), so bars and text agree (`scripts/46_site_assets.py` now writes the average; `site/assets/data.js` patched to match) |
| Beyond ("Raw greenness") | ≈ −0.9 | **−0.82** |
| Tech Specs, The story, slide 7 | "about 6.8 GB per file", "about 60 GB read", "5.9 GB kept" | "about 7 GB per file (6.6–7.5)", "about 6 GB kept" |
| Footnotes, Tech Specs | "not statistically significant" | "not tested for significance" |
| Overview (Dickey County caption) | — | "ranked it the hardest hit of the 12 counties, at 8.4%" (checked: rank 1 of 12) |

## 4. The paper the site links to (fixed)
`site/assets/paper.pdf` is now the current journal paper (`paper/journal_v2/main.pdf`, 35 pages).

## 5. Still yours
- `[Your name]` (`site/src/_foot.html`, `site/deck.html` title slide).
- `[Add a link if you publish the code]` (`site/src/specs.html`).
- The AI-use paragraph in your own words (`site/src/specs.html`).
- Publishing the corrected site (it needs your Cloudflare login).

## 6. Before publishing
The address `unsown.hinzwilliam52.workers.dev` contains your email's user name. If you would rather it did not, you can
change your workers.dev subdomain in the Cloudflare dashboard (under Workers & Pages), or add a custom domain; then update
the link in `paper/main.tex` and rebuild the PDF.
