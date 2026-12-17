"""Step 63: data for the storytelling site (site_v2/, step 62) that the original site only shows as pictures.

  - site_v2/assets/v2/signatures.js (window.PP_SIG): the season of the "behind the neighbors" fields and the fields planted on
    time, compared with their neighbors: radar leaf echo (dB) on the 18 NISAR passes and greenness (NDVI) on the clear
    Sentinel-2 days. The same numbers as the site's picture site_signatures.png (outputs/tables/site_signatures.csv, written
    for step 53's figure); the storytelling page draws them as a chart that fills in as you scroll.
Nothing is recomputed: the table is only read and rounded.
"""
import csv
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
rows = list(csv.DictReader(open(ROOT / "outputs/tables/site_signatures.csv")))
out = {}
for r in rows:
    k = f"{r['group']}_{r['signal']}"
    out.setdefault(k, []).append([r["date"], round(float(r["median"]), 4), round(float(r["q25"]), 4), round(float(r["q75"]), 4)])
for v in out.values():
    v.sort()
dest = ROOT / "site_v2/assets/v2/signatures.js"
dest.parent.mkdir(parents=True, exist_ok=True)
dest.write_text("window.PP_SIG = " + json.dumps(out, separators=(",", ":")) + ";\n")
peak = max(out["unplanted_radar"], key=lambda x: x[1])
low = min(out["unplanted_ndvi"], key=lambda x: x[1])
print(f"wrote {dest.relative_to(ROOT)}: " + ", ".join(f"{k} {len(v)}" for k, v in out.items()))
print(f"radar peak of the behind fields: {peak[0]} {peak[1]:+.2f} dB; greenness low: {low[0]} {low[1]:+.3f}")
