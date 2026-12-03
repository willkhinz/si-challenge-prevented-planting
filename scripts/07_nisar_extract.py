"""Step 7: stream every NISAR date (track 033 ascending, frame 025) and compute per-field stats.

Runs several dates in parallel processes; each process streams one ~7 GB granule but only
reads the chunks over our 12 counties. Safe to re-run: finished dates are skipped.

usage: uv run python scripts/07_nisar_extract.py [--workers 6] [--track 033 --dir A --frame 025]
"""
import argparse
import pathlib
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import geopandas as gpd

PROC = ROOT / "data" / "processed"

_fields = _aoi = _bounds = None


def _init(with_fields):
    global _fields, _aoi, _bounds
    _fields = gpd.read_file(PROC / "fields.gpkg", columns=["field_id"]).to_crs(32614) if with_fields else None
    counties = gpd.read_file(PROC / "study_counties.gpkg").to_crs(32614)
    _aoi = counties.union_all().buffer(200)
    _bounds = _aoi.bounds


def _run(url, tag):
    from ppdetect.extract import extract_granule

    for attempt in range(4):
        try:
            extract_granule(url, tag, _fields, _aoi, _bounds, log=lambda m: print(m, flush=True))
            return tag, "ok"
        except Exception as e:  # network hiccups on long streams: retry
            print(f"{tag}: attempt {attempt + 1} failed: {e!r}", flush=True)
            time.sleep(20 * (attempt + 1))
    return tag, "FAILED"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--track", default="033")
    ap.add_argument("--dir", default="A")
    ap.add_argument("--frame", default="025")
    ap.add_argument("--images-only", action="store_true", help="save 20 m images; skip per-field stats")
    a = ap.parse_args()
    inv = gpd.read_file(PROC / "nisar_gcov_james_2026.gpkg")
    g = inv[(inv.track == a.track) & (inv.dir == a.dir) & (inv.frame == a.frame)].sort_values("start")
    g = g.drop_duplicates("date", keep="last")
    jobs = [(r.https, f"{r.date:%Y%m%d}_{a.track}{a.dir}{a.frame}") for r in g.itertuples()]
    print(len(jobs), "dates to process", flush=True)
    with ProcessPoolExecutor(a.workers, initializer=_init, initargs=(not a.images_only,)) as ex:
        futs = [ex.submit(_run, u, t) for u, t in jobs]
        for f in as_completed(futs):
            print("done", *f.result(), flush=True)


if __name__ == "__main__":
    main()
