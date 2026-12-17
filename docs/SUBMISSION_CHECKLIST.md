# Before submitting: what only Will can do (updated Dec 10, 2026)

Presidential SI Challenge 2027, **High School Trailblazer Track**. Requirements:
https://orise.orau.gov/si-challenge/complete-the-challenge/requirements.html

## Deadlines
- [ ] **Dec 18, 2026, 5 pm ET: team registration.** Your Team Leader registers the team; you cannot register yourself.
- [ ] **Dec 23, 2026, 5 pm ET: project PDF and video link**, submitted in the registration portal.

## 1. Project PDF (`paper/main.pdf`, built from `paper/main.tex`)
Ready by Claude on Dec 10: every correction from the journal paper's review carried over, numbers checked against the
result tables, 10 pages + title page, 12-pt text, 1.6 MB (limit 30 MB), the required Trailblazer sections in order,
and the website link on the title page. What is yours:
- [ ] Fill the blue brackets: your name, grade and school; your Team Leader's name and school or group; the video link
      (title page); the blind-check result (Learning Achievements); how your Team Leader helped; your Team Leader's
      name in the thanks; and your own account of what you did yourself (Use of SI tools). The AI disclosure is
      mandatory: an entry without an honest one is disqualified.
- [ ] Read every line until you can explain it; judges may ask. Change any wording to your own.
- [ ] The two new Next Steps bullets ("For the regional round", "What a working tool needs") are Claude's draft
      answers to questions the rules ask; keep, change or replace them.
- [ ] The 10 pages are full. Anything longer than a bracket needs an equal cut (Claude can help).
- [ ] Rebuild after editing: `cd ~/SI/paper && tectonic main.tex`; check `pdfinfo main.pdf` says 11 pages; then search
      the PDF for `[` (none should be left) and turn the blue colour off (the `\todo` line near the top of `main.tex`).
- [ ] Decision: "12-point (or larger) font" — all text and captions are 12 pt; labels *inside* the figures print smaller
      (about 7–10 pt). If you read the rule as covering figure text too, say so and the figures can be redrawn larger.

## 2. Video (plan in `docs/VIDEO_PLAN.md`)
Ready: 14 stills (`docs/video/stills/`), website screen recordings (`docs/video/broll/`), and a silent 3:55 rough cut on
the plan's timing (`docs/video/animatic.mp4`). What is yours (the rules say the subject and content must be yours):
- [ ] Put your name on the title still (`[Your name]` in `scripts/56_video_stills.py`, then
      `.venv/bin/python scripts/56_video_stills.py` and `python3 scripts/58_video_animatic.py`).
- [ ] Write what you will say from the plan's key points, in your own words; include one or two insights that are not
      in the PDF (the plan suggests some).
- [ ] Record yourself (horizontal), add your narration over the visuals, keep it under 3:55, export 1080p MP4 under
      300 MB.
- [ ] Upload (YouTube unlisted, or Google Drive with "anyone with the link"), test the link in a private window on two
      devices, and put it on the PDF title page.

## 3. Website (https://unsown.hinzwilliam52.workers.dev)
Live since Dec 9 (Cloudflare Worker `unsown`), and linked from the PDF title page. **The corrections are done locally
(Dec 10, see `docs/WEBSITE_CORRECTIONS.md`), but the live site still shows the old "ready by July 5, five weeks before
FSA" until it is published again.** Also:
- New on Dec 10: an eighth page, **Every county** (`counties.html`, nav "Counties"), linked from the Dive deeper hub,
  Results (hero, first 12, map card, Marshall), The story, Inside the model, Beyond 2026 and Tech Specs. For any of the 97
  counties: FSA vs every model's estimate, the radar by pass, soil moisture, rain and snow, every field on a map with
  its chance, and the county's past years. Data: `scripts/59_county_explorer.py` (reads the result tables back and
  checks its totals against them; about 16 MB of field files, loaded one county at a time). Look through a few counties
  yourself before publishing.
- [ ] Publish the corrected site: `SITE_URL=https://unsown.hinzwilliam52.workers.dev/ .venv/bin/python scripts/52_publish_site.py`,
      then upload `dist/site/` to the Worker `unsown` (needs your Cloudflare login).
- [x] Your name on the live site (Dec 17, at your request: "Will Hinz" in `site_v2/src/_foot.html` and `site_v2/deck.html`,
      and as the author of the journal paper the site links, `paper/journal_v2/main.tex`). Still yours in that paper: school,
      e-mail, submission date, your own-words AI-use and contribution statements, acknowledgements, funding, competing interests.
- [ ] The code link decision (`site_v2/src/specs.html`).
- [ ] The AI-use paragraph in your own words (`site/src/specs.html`).
- [ ] Whether the address may contain your email's user name (see `docs/WEBSITE_CORRECTIONS.md`, section 6).

## 4. Work only you can do
- [ ] **The blind labeling** (not done yet): 150 corn and soybean fields, the model's score hidden. Start the tool with
      `python3 -m http.server 8765 --directory outputs/labeling`, open http://localhost:8765, label every field, export
      the JSON, then score it with `.venv/bin/python scripts/15_score_blind_labels.py path/to/blind_labels.json`. Put the
      result in the PDF's bracket under "How we checked the results".
- [x] AI tools named (Dec 10): the PDF, the journal paper and the website's AI-use section name Claude (Opus 5.5,
      Sonnet 5.5, Haiku 5.5), the OpenCode reviewer model (subq-savant-1.4-free) and Gemini 4 Hydrogen in Google
      Antigravity. Your Antigravity history shows Gemini: commented on a draft (Dec 5), directed the OpenCode reviewers and
      fixed the longer paper (Dec 9–10), put the website on Cloudflare and linked the paper from it (Dec 9–10). It also
      made a model report PDF for your Drive and a renamed copy of the paper in Downloads, neither part of the
      submission. If you used any other AI tool, add it.
- [ ] The blind labeling must be your own judgment. On Dec 8 Gemini was asked to do it but was blocked and labeled
      nothing, so no labels exist yet; do it yourself and don't hand it to any AI tool.

## The longer journal paper (not part of the Challenge submission)
`paper/journal_v2/main.pdf` (35 pages), reviewed and corrected through Dec 9–10 (`paper/journal_v2/verification/LOG.md`).
Its own brackets (name, own-role statement, repository, acknowledgements, funding, competing interests) and the choice
of journal are yours.

**Deployed Dec 15, 2026:** corrected site plus Every county page, Worker version `faefaf85`. Deploy command: `wrangler deploy -c <config> --profile personal` (profile `personal` = hinzwilliam52@gmail.com, account a6e248fc…; the `default` profile is hinzwill52@gmail.com / LearnHaus and cannot reach `unsown`). Assets config: dist/site copy, html_handling none, not_found_handling 404-page, `_redirects` `/ /index.html 200`.

**Simulation page (Dec 15):** `simulate.html` (nav: Simulation; hub: Chapter 5) runs the school report's simple-rule simulation in the browser with adjustable settings. Built locally into `dist/site/`, Deployed Dec 15 (Worker version `91dc8306`). Data: `scripts/60_sim_assets.py` -> `site/assets/sim/data.js`; engine `site/js/simcore.js`; page `site/js/simulate.js`. Numbers: docs/FACT_SHEET.md (Simulation page).

