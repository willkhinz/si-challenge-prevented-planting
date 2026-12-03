"""Step 10: build a blind labeling page for a human check of the labels and the model.

Sampling (fixed seed): corn/soy rotation fields, stratified by the model's out-of-county
probability so both classes are well represented (the labeler never sees the probability):
     p < 0.05 : 40   0.05-0.20 : 40   0.20-0.50 : 35   p >= 0.50 : 35
  Strata sizes are saved so precision/recall can be re-weighted to the full population.

The page shows true-color Sentinel-2 chips for several summer dates with the field outlined.
It does NOT show the model's prediction or the NDVI value (blind). Labels are saved in the
browser and exported as JSON.
Output: outputs/labeling/index.html + chips/*.png + sample.csv
"""
import base64
import io
import json
import pathlib
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from odc.geo.geobox import GeoBox
from odc.stac import load as stac_load
from rasterio.transform import from_origin

from ppdetect.features import load_s2_long
from ppdetect.sentinel2 import effective_offset, search_items

PROC = ROOT / "data" / "processed"
OUT = ROOT / "outputs" / "labeling"
(OUT / "chips").mkdir(parents=True, exist_ok=True)
SEED = 20261202
STRATA = [(-1, 0.05, 40), (0.05, 0.20, 40), (0.20, 0.50, 35), (0.50, 2, 35)]
CHIP_DATES = ["2026-06-30", "2026-07-1", "2026-08-0", "2026-08-2"]  # prefixes, best clear day picked

fields = gpd.read_file(PROC / "fields.gpkg")[["field_id", "NAME", "acres", "geometry"]].set_index("field_id")
pred = pd.read_parquet(PROC / "field_predictions_v3.parquet")
pool = pred[["p_unplanted_loco"]].dropna().join(fields[["NAME", "acres"]], how="inner").rename(columns={"p_unplanted_loco": "score"})
rng = np.random.default_rng(SEED)
rows = []
for lo, hi, n in STRATA:
    s = pool[(pool.score >= lo) & (pool.score < hi)]
    pick = rng.choice(s.index.values, size=min(n, len(s)), replace=False)
    for fid in pick:
        rows.append({"field_id": int(fid), "stratum": f"{lo}-{hi}", "stratum_size": len(s), "n_sampled": min(n, len(s))})
sample = pd.DataFrame(rows).sample(frac=1, random_state=SEED).reset_index(drop=True)  # shuffle order
sample["order"] = np.arange(1, len(sample) + 1)
sample.to_csv(OUT / "sample.csv", index=False)
print(len(sample), "fields sampled")

# clear days per month from the S2 field stats: choose days with the most clear fields
s2 = load_s2_long()
day_quality = s2[s2.clear].groupby("date").size().sort_values(ascending=False)
chosen = []
for pref in CHIP_DATES:
    cands = [d for d in day_quality.index if f"{d:%Y-%m-%d}".startswith(pref)]
    if cands:
        chosen.append(max(cands, key=lambda d: day_quality[d]))
chosen = sorted(set(chosen))
print("chip dates:", [f"{d:%m-%d}" for d in chosen])

counties = gpd.read_file(PROC / "study_counties.gpkg")
bbox_ll = tuple(counties.to_crs(4326).total_bounds)
items_by_day = {}
for d in chosen:
    its = search_items(bbox_ll, f"{d:%Y-%m-%d}", f"{d:%Y-%m-%d}T23:59:59", max_cloud=80)
    items_by_day[d] = its

geoms = fields.loc[sample.field_id].to_crs(32614)


def chip(fid, d):
    g = geoms.loc[fid].geometry
    xmin, ymin, xmax, ymax = g.buffer(500).bounds  # show neighbors for comparison
    size = max(xmax - xmin, ymax - ymin)
    cx, cy = (xmin + xmax) / 2, (ymin + ymax) / 2
    res = 10
    n = int(np.ceil(size / res))
    tr = from_origin(cx - n * res / 2, cy + n * res / 2, res, res)
    gbox = GeoBox((n, n), tr, "EPSG:32614")
    its = items_by_day[d]
    ds = stac_load(its, bands=["red", "green", "blue"], geobox=gbox, groupby="solar_day", fail_on_error=False)
    off = effective_offset(its[0], ds["red"].isel(time=0).values)
    rgb = np.stack([ds[b].isel(time=0).values.astype(np.float32) + off for b in ("red", "green", "blue")], -1) / 10000
    rgb = np.clip(rgb / 0.25, 0, 1) ** (1 / 1.3)
    fig, ax = plt.subplots(figsize=(2.6, 2.6), dpi=90)
    ax.imshow(rgb, extent=(tr.c, tr.c + n * res, tr.f - n * res, tr.f))
    xs, ys = (g.exterior.xy if g.geom_type == "Polygon" else max(g.geoms, key=lambda p: p.area).exterior.xy)
    ax.plot(xs, ys, color="yellow", lw=1.2)
    ax.set_axis_off()
    ax.set_title(f"{d:%b %d}", fontsize=9)
    name = f"chips/{fid}_{d:%m%d}.png"
    fig.savefig(OUT / name, format="png", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
    return name


jobs = [(int(f), d) for f in sample.field_id for d in chosen]
with ThreadPoolExecutor(8) as ex:
    imgs = list(ex.map(lambda a: chip(*a), jobs))
chips = {}
for (f, d), im in zip(jobs, imgs):
    chips.setdefault(f, []).append(im)

cards = []
for r in sample.itertuples():
    imgs_html = "".join(f'<img src="{b}" loading="lazy">' for b in chips[r.field_id])
    cards.append(f"""
<div class="card" id="c{r.order}" data-fid="{r.field_id}">
  <div class="hdr">#{r.order} / {len(sample)} &nbsp; field {r.field_id} &nbsp; ({fields.loc[r.field_id, 'acres']:.0f} ac, {fields.loc[r.field_id, 'NAME']} Co.)</div>
  <div class="imgs">{imgs_html}</div>
  <div class="btns">
    <button onclick="setLab({r.order},{r.field_id},'planted')">P = planted crop</button>
    <button onclick="setLab({r.order},{r.field_id},'not_planted')">N = never planted</button>
    <button onclick="setLab({r.order},{r.field_id},'unsure')">U = unsure</button>
    <span class="cur" id="l{r.order}"></span>
  </div>
</div>""")

html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Blind field labeling</title>
<style>
body{{font-family:-apple-system,Segoe UI,sans-serif;margin:20px;background:#fafafa}}
.card{{background:#fff;border:1px solid #ddd;border-radius:8px;padding:10px;margin:12px 0}}
.card.done{{border-color:#4a4}} .hdr{{font-weight:600;margin-bottom:6px}}
.imgs img{{margin-right:4px}} .btns button{{margin-right:6px;padding:6px 10px;font-size:14px}}
.cur{{margin-left:10px;font-weight:700}} #bar{{position:sticky;top:0;background:#fff;padding:8px;border-bottom:1px solid #ccc;z-index:9}}
</style></head><body>
<div id="bar"><b>Blind labeling</b>: was a corn/soybean crop planted on time in the yellow outline?
Compare it to the <b>neighboring fields</b> on each date. On-time crops are green like their neighbors by Jun 30 / mid-July.
"Never planted" = bare, wet, or water when neighbors are green in late June/July (it may turn green later in August from a cover crop or weeds, which still counts as NOT planted).
If only part of the field is behind, judge the majority. Use <b>unsure</b> freely. Keys: P / N / U label the card in view.
&nbsp; <span id="prog"></span> &nbsp; <button onclick="exportLabels()">Export labels (JSON)</button></div>
{''.join(cards)}
<script>
const KEY='pp_blind_labels_v1'; let labs=JSON.parse(localStorage.getItem(KEY)||'{{}}');
function render(){{let n=0; document.querySelectorAll('.card').forEach(c=>{{const o=c.id.slice(1); const l=labs[o];
 document.getElementById('l'+o).textContent=l?l.label:''; c.classList.toggle('done',!!l); if(l)n++;}});
 document.getElementById('prog').textContent=n+' / {len(sample)} labeled';}}
function setLab(o,f,l){{labs[o]={{field_id:f,label:l,t:new Date().toISOString()}}; localStorage.setItem(KEY,JSON.stringify(labs)); render();
 const nx=document.getElementById('c'+(o+1)); if(nx) nx.scrollIntoView({{behavior:'smooth',block:'start'}});}}
function exportLabels(){{const a=document.createElement('a'); a.href=URL.createObjectURL(new Blob([JSON.stringify(labs,null,1)],{{type:'application/json'}}));
 a.download='blind_labels.json'; a.click();}}
document.addEventListener('keydown',e=>{{const k=e.key.toLowerCase(); const m={{p:'planted',n:'not_planted',u:'unsure'}}[k]; if(!m)return;
 let best=null,bd=1e9; document.querySelectorAll('.card').forEach(c=>{{const d=Math.abs(c.getBoundingClientRect().top-60); if(d<bd){{bd=d;best=c;}}}});
 if(best) setLab(+best.id.slice(1), +best.dataset.fid, m);}});
render();
</script></body></html>"""
(OUT / "index.html").write_text(html)
print("wrote", OUT / "index.html")
