# Video plan (4:00 max): rewritten Dec 10, 2026

**Rules** (Trailblazer track): one video, **4 minutes at most** (judges stop watching at 4:00, and any credits count
toward the time), **300 MB at most**, shot **horizontally**, with a link that works **without a password**. Someone
else may film or edit it, but **you must be the subject and the content must be yours**. It should tell a story and
include **methods and insights that are not in the PDF**.

**What is ready in `docs/video/`:**
- `stills/`: 14 full-screen 1920×1080 pictures, one per scene below. Every number on them is a number the PDF states,
  checked against the result tables. Remake them with `.venv/bin/python scripts/56_video_stills.py`. The title card says
  `[Your name]`: put your name in that script (line with `[Your name]`) and run it again.
- `broll/`: screen recordings of the website (`overview`, `model`, `results`, `beyond`, 17 to 23 s each, 1920×1080),
  recorded from https://unsown.hinzwilliam52.workers.dev with `python3 scripts/57_video_broll.py`.
- `animatic.mp4`: the stills and b-roll strung together on the timing below, with no sound. Use it to rehearse, or
  as the base track: record your voice over it in any editor (iMovie works), and swap in shots of you.

**What you say is yours.** The right-hand column gives the facts each scene needs (all checked), not a script. Say them
in your own words. Read them aloud once against a timer before recording.

| Time | Scene | On screen | Key points (put them in your own words) |
|---|---|---|---|
| 0:00–0:15 | Hook | You on camera, then `00_title` | Some springs are too wet to plant. You built a way to see those fields from space. |
| 0:15–0:40 | The problem | `01_problem`, then `02_counted_today` | 2019: a record 19.6 million acres prevented from planting, more than $4.2 billion in claims. Today it is counted from farmers' reports; FSA's first county numbers came out August 12, 2026, and USDA's crop map only early the next year. |
| 0:40–1:00 | The satellite | `03_nisar`, then `broll/overview.mp4` | NISAR (NASA and ISRO, launched July 30, 2025): L-band radar with 24 cm waves that see through clouds and reach the soil, over the same fields about every 12 days, free. |
| 1:00–1:30 | The plot twist | `04_first_try`, then `05_neighbors` | Your first idea, fields that never turned green, found 223 fields (7,744 acres) against 271,851 reported: unplanted fields turn green later with weeds and cover crops. The fix: compare each field with its neighbors at the end of June. |
| 1:30–2:05 | What the radar sees | `06_dickey`, then `07_model` or `broll/model.mp4` | On May 23 the future unplanted fields echoed about 4 dB more than their neighbors (soaked soil); from July on they were darker, with no crop canopy. 400 small decision trees, radar only, give each field a chance it was never planted. |
| 2:05–2:45 | Does it work? | `08_county_check`, then `09_result` | Each county estimated by a model that never saw it: correlation 0.90 with FSA (1 is perfect). With radar only up to June 29: 0.86. Be honest about timing: in 2026 the spring radar files only came out on August 10, so an early estimate needs data delivered within days. |
| 2:45–3:15 | Scaling up and other years | `10_scale_97`, then `11_flood_2019` or `broll/beyond.mp4` | At 97 counties the photo labels failed (0.21); learning from other counties' totals reached 0.77, the same as last year's numbers, 0.82 combined. In the 2019 flood year, Sentinel-1 radar ranked fields at 0.95. |
| 3:15–3:40 | Responsibility | `12_safety` | A flag means a person should look, never that a claim is denied: one in three flagged fields was not labeled. It can miss (Marshall County: 16% reported, 2.8% estimated). Only county maps public. |
| 3:40–4:00 | Close | `13_next`, then you on camera | What is next (the 2026 crop map check, NISAR's second season, asking insurance agents and FSA offices). One sentence on what you learned about using AI responsibly, and that Claude helped you build it. |

**Insights that are not in the PDF** (the rules ask for some; pick one or two):
- The silent data bug: the Sentinel-2 files said to subtract an offset that had already been removed, which hid
  99.9% of the pixels until you checked the actual values.
- Walk through the website live (`broll/model.mp4` shows one Dickey County field going through the trees).
- The Marshall County mystery: why every model missed it (its NISAR area was first imaged on June 21, after the spring
  ponding, and small ponds can block much more of a field than their own area).
- Your blind check of 150 fields, once you have done it.

**Facts to avoid** (they were in the old plan and are wrong or overstated):
- "More than two months before FSA released any numbers": the spring passes were only produced on August 10, 2026.
- "Red where crops grew" on the radar picture: the picture has no red; green is leafy crop on July 22, blue is wet
  ground on May 23.
- "Next: add Sentinel-1 C-band": that comparison is already done (L-band had the higher correlation at all four dates;
  ranked by order alone the two were close).

**Recording.** Shoot horizontally; a quiet room; the microphone close (a phone headset is fine). Keep the total under
3:55 so nothing is cut. Export 1080p MP4; under 300 MB is easy at 4 minutes. **Upload:** YouTube (unlisted) or Google
Drive (anyone with the link can view). Open the link in a private window on two devices, then put it on the PDF's title
page (`paper/main.tex`, the `Video:` line) and rebuild the PDF.
