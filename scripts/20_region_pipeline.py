"""Step 20: build one expansion region end to end (except modeling).

usage: uv run python scripts/20_region_pipeline.py 105A026 [--workers 6] [--steps counties,fields,radar,stats,s2,s2stats]

counties : counties assigned to this frame in data/processed/expansion_candidates.csv (not already studied)
fields   : CSB fields in those counties, same cropland rules as the original study (05b)
radar    : stream every 2026 NISAR GCOV date of this frame (Jun 15 - Oct 15) to 20 m images
stats    : per-field radar statistics
s2       : Sentinel-2 NDVI images on this frame's 20 m grid, clear-ish days Jun 24 - Jul 24 (label windows)
s2stats  : per-field NDVI
"""
import argparse
import os
import pathlib
import sys
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd
import numpy as np
import pandas as pd

from ppdetect.region import Region

PROC = ROOT / "data" / "processed"
CSB_ZIP = ROOT / "data/raw/csb/NationalCSB_2018-2025_rev23.zip"
ANNUAL = set(range(1, 7)) | {10, 11, 12, 13, 14} | set(range(21, 36)) | {38, 39} | set(range(41, 58)) \
    | {205, 206, 207, 208, 209, 213, 214, 216, 219, 221, 222, 224} | set(range(225, 255))
ANNUAL -= {36, 37}
YEARS = [f"CDL{y}" for y in range(2018, 2026)]


def utm_epsg(lon):
    return 32600 + int((lon + 180) // 6) + 1


def step_counties(r: Region):
    cand = pd.read_csv(PROC / "expansion_candidates.csv", dtype={"fips": str})
    sel = cand[(cand.track.astype(str).str.zfill(3) == r.track) & (cand.dir == r.dir) & (cand.frame.astype(str).str.zfill(3) == r.frame) & (~cand.already)]
    c = gpd.read_file(f"zip://{ROOT}/data/raw/census/cb_2024_us_county_500k.zip")
    c["fips"] = c.STATEFP + c.COUNTYFP
    c = c[c.fips.isin(sel.fips)].merge(sel[["fips", "pp_ac", "planted_ac", "pp_share"]], on="fips")
    c.to_file(r.counties_file, driver="GPKG")
    print(r.tag, "counties:", ", ".join(c.NAME + " " + c.STUSPS), flush=True)


def step_fields(r: Region):
    import pyogrio

    src = f"/vsizip/{CSB_ZIP}/CSB1825.gdb"
    layer = pyogrio.list_layers(src)[0][0]
    crs = pyogrio.read_info(src, layer=layer)["crs"]
    c = r.counties()
    epsg = utm_epsg(c.to_crs(4326).union_all().centroid.x)
    bbox = tuple(c.to_crs(crs).total_bounds)
    df = pyogrio.read_dataframe(src, layer=layer, bbox=bbox).to_crs(epsg)
    c = c.to_crs(epsg)
    df = df[df.geometry.centroid.within(c.union_all())].copy()
    cdl = df[YEARS].apply(pd.to_numeric, errors="coerce").fillna(0).astype(int)
    df["n_crop_years"] = cdl.isin(ANNUAL).sum(axis=1)
    df["n_fallow_years"] = cdl.eq(61).sum(axis=1)
    df["fallow_2019"], df["fallow_2020"] = cdl["CDL2019"].eq(61), cdl["CDL2020"].eq(61)
    df["crop2025"], df["crop2024"] = cdl["CDL2025"], cdl["CDL2024"]
    df["acres"] = df.geometry.area / 4046.8564224
    keep = ((df.n_crop_years + df.n_fallow_years) >= 7) & (df.n_crop_years >= 5) & (df.acres >= 10)
    f = gpd.sjoin(df[keep], c[["fips", "NAME", "geometry"]], predicate="within", how="inner").drop(columns="index_right")
    f = f.reset_index(drop=True)
    f["field_id"] = np.arange(1, len(f) + 1, dtype=np.int32)
    cols = ["field_id", "CSBID", "fips", "NAME", "acres", "n_crop_years", "n_fallow_years", "fallow_2019", "fallow_2020",
            "crop2024", "crop2025"] + YEARS + ["geometry"]
    f[cols].to_file(r.fields_file, driver="GPKG")
    print(r.tag, f"fields: {len(f):,} ({f.acres.sum():,.0f} ac); rotation corn/soy: {(f.crop2025.isin([1, 5]) & f.crop2024.isin([1, 5])).sum():,}", flush=True)


_aoi = _bounds = None


def _init(counties_file, epsg):
    global _aoi, _bounds
    c = gpd.read_file(counties_file).to_crs(epsg)
    _aoi = c.union_all().buffer(200)
    _bounds = _aoi.bounds


def _stream(url, tag, out_dir):
    from ppdetect.extract import extract_granule

    for attempt in range(4):
        try:
            extract_granule(url, tag, None, _aoi, _bounds, out_dir=out_dir, log=lambda m: print(m, flush=True))
            return tag, "ok"
        except Exception as e:
            print(f"{tag}: attempt {attempt + 1} failed: {e!r}"[:300], flush=True)
            time.sleep(20 * (attempt + 1))
    return tag, "FAILED"


def step_radar(r: Region, workers: int):
    inv = gpd.read_file(PROC / "nisar_gcov_ndsdmn_2026.gpkg")
    g = inv[(inv.track == r.track) & (inv.dir == r.dir) & (inv.frame == r.frame)]
    g = g[(g.date >= "2026-06-15") & (g.date <= "2026-10-15")].sort_values("start").drop_duplicates("date", keep="last")
    # the AOI must be in the granule grid's own CRS: read it from the first file
    from ppdetect.nisar_read import grid_info, open_remote

    epsg = grid_info(open_remote(g.https.iloc[0])).epsg
    jobs = [(row.https, f"{row.date:%Y%m%d}_{r.tag}") for row in g.itertuples()]
    print(r.tag, len(jobs), "radar dates:", ", ".join(t[:8][4:] for _, t in jobs), flush=True)
    with ProcessPoolExecutor(workers, initializer=_init, initargs=(str(r.counties_file), epsg)) as ex:
        futs = [ex.submit(_stream, u, t, str(r.interim)) for u, t in jobs]
        for f in as_completed(futs):
            print("done", *f.result(), flush=True)


def step_stats(r: Region):
    from ppdetect.extract import fieldstats_from_image, load_image, rasterize_fields

    imgs = r.images()
    hh, _, transform, epsg = load_image(imgs[0])
    if r.ids_file.exists():
        ids = np.load(r.ids_file)
    else:
        ids = rasterize_fields(r.fields(columns=["field_id"]).to_crs(epsg), hh.shape, transform)
        np.save(r.ids_file, ids)
    for p in imgs:
        out = r.fieldstats_dir / (p.stem + ".parquet")
        if out.exists():
            continue
        _, _, tr, _ = load_image(p)
        if not np.allclose(tuple(tr), tuple(transform)):
            print("grid mismatch, skipping", p.name, flush=True)
            continue
        fieldstats_from_image(p, ids).to_parquet(out, index=False)
    print(r.tag, "field stats:", len(list(r.fieldstats_dir.glob("*.parquet"))), "dates", flush=True)


def step_s2(r: Region, threads=6, start="2026-06-24", end="2026-07-24"):
    from ppdetect.extract import load_image
    from ppdetect.sentinel2 import ndvi_image, search_items

    hh, _, transform, epsg = load_image(r.images()[0])
    shape = hh.shape
    bbox_ll = tuple(r.counties().to_crs(4326).total_bounds)
    items = search_items(bbox_ll, start, end, max_cloud=60)  # default: label windows only
    by_day = defaultdict(list)
    for it in items:
        by_day[it.datetime.date()].append(it)
    days = [(d, its) for d, its in sorted(by_day.items()) if sum(i.properties["eo:cloud_cover"] for i in its) / len(its) < 35]
    print(r.tag, len(days), "S2 days", flush=True)

    def run(day):
        d, its = day
        p = r.s2img_dir / f"{d:%Y%m%d}.npz"
        if p.exists():
            return
        for attempt in range(3):
            try:
                nd = ndvi_image(its, shape, transform, epsg)
                tmp = p.with_suffix(f".tmp{os.getpid()}.npz")
                np.savez_compressed(tmp, ndvi=nd.astype(np.float16), x0=transform.c, y0=transform.f, res=transform.a, epsg=epsg)
                os.replace(tmp, p)
                print(r.tag, "S2", d, f"clear {np.isfinite(nd).mean():.0%}", flush=True)
                return
            except Exception as e:
                print(r.tag, "S2", d, "retry", repr(e)[:150], flush=True)
                time.sleep(10)

    with ThreadPoolExecutor(threads) as ex:
        list(ex.map(run, days))


def step_s2stats(r: Region):
    ids = np.load(r.ids_file)
    nf = int(ids.max()) + 1
    inside = ids > 0
    n_total = np.bincount(ids[inside], minlength=nf)
    keep = n_total > 0
    for p in sorted(r.s2img_dir.glob("*.npz")):
        if ".tmp" in p.name:
            continue
        out = r.s2_dir / (p.stem + ".parquet")
        if out.exists():
            continue
        nd = np.load(p)["ndvi"].astype(np.float32)
        ok = inside & np.isfinite(nd)
        n_clear = np.bincount(ids[ok], minlength=nf)
        s = np.bincount(ids[ok], nd[ok].astype(np.float64), minlength=nf)
        with np.errstate(all="ignore"):
            pd.DataFrame({"field_id": np.arange(nf)[keep], "n_total": n_total[keep], "n_clear": n_clear[keep],
                          "ndvi": (s / n_clear)[keep]}).to_parquet(out, index=False)
    print(r.tag, "S2 field stats done", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("tag")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--steps", default="counties,fields,radar,stats,s2,s2stats")
    ap.add_argument("--s2-start", default="2026-06-24")
    ap.add_argument("--s2-end", default="2026-07-24")
    ap.add_argument("--s2-threads", type=int, default=6)
    a = ap.parse_args()
    r = Region(a.tag)
    for step in a.steps.split(","):
        t = time.time()
        {"counties": lambda: step_counties(r), "fields": lambda: step_fields(r), "radar": lambda: step_radar(r, a.workers),
         "stats": lambda: step_stats(r), "s2": lambda: step_s2(r, a.s2_threads, a.s2_start, a.s2_end), "s2stats": lambda: step_s2stats(r)}[step]()
        print(f"[{r.tag}] {step} finished in {time.time() - t:.0f}s", flush=True)
