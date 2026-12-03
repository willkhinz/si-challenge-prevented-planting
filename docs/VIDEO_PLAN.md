# Video plan (4:00 max; judges stop at 4:00; any credits count toward the time)

Rules: one video, ≤ 300 MB, a link that works without a password, shot horizontally. Someone else can
film or edit, but **you** must be the subject and the content must be yours. It should tell a story and
include insights that aren't in the PDF. Scored 10 points: "clear, engaging, demonstrates feasibility and potential."

| Time | Scene | What's on screen | What you say (your words; key points only) |
|---|---|---|---|
| 0:00–0:25 | Hook | Drone/stock shot of a flooded field (CC0) → you on camera | In 2019, 19.6 million acres were too wet to plant, and insurance paid out about $4.2B. Checking those claims means someone has to look at each field, and rainy springs are exactly when satellites can't see through the clouds. |
| 0:25–0:55 | The idea | NISAR animation/photo (NASA public domain) → Fig 7 pipeline | NISAR is a brand-new NASA-ISRO radar satellite that sees through clouds every 12 days. Can an SI model use it to find the fields that never got planted? |
| 0:55–1:40 | The plot twist | Fig 2 NDVI panel, then the "never green" failure numbers | My first idea failed: only 7,700 of 272,000 acres stayed bare. Prevented fields turn green later from cover crops and weeds. And raw greenness told me how wet a county was, not what got planted. The fix: compare every field to its neighbors at the end of the planting window. |
| 1:40–2:30 | Radar sees it | Fig 6 composite, slow zoom; Fig 2 radar panels | Screen-record the radar composite. Point out red (crops grew) vs. dark (no canopy). Show May 23: soaked fields light up weeks before the deadline. |
| 2:30–3:15 | Proof | Fig 3 county scatter → Fig 4 | Each county was predicted by a model that never saw it, then checked against what farmers reported to FSA: r = 0.90. By the end of May it was already at r = 0.79, more than two months before FSA released any numbers. |
| 3:15–3:45 | Safety and next steps | Fig 5 map (county-level) | Field flags are for review, not accusations. Public maps stay at county level. Next: add Sentinel-1 C-band to compare, test with a crop-insurance agent, and expand to more states and years. |
| 3:45–4:00 | Close | You on camera | One sentence on what you learned about using SI responsibly. |

**Demo idea (feasibility):** screen-record running `scripts/09c_train_validate_v3.py` and the map popping
out, or open the labeling tool and show one field going brown → green.
**Upload:** YouTube (unlisted) or Google Drive (anyone with the link). Test the link in a private
window on two devices.
