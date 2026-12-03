"""Find NISAR GCOV granules through NASA's Common Metadata Repository (CMR).

Searching needs no login. Each result carries the acquisition time, track/frame,
direction (ascending/descending), size, download URL, and footprint polygon.
"""
from __future__ import annotations

import re

import pandas as pd
import requests
from shapely.geometry import Polygon

CMR = "https://cmr.earthdata.nasa.gov/search"
GCOV_SHORT_NAME = "NISAR_L2_GCOV_PROVISIONAL_V1"

# NISAR_L2_PR_GCOV_<cycle>_<track>_<A|D>_<frame>_<mode>_<pol>_...
_NAME = re.compile(r"GCOV_(?P<cycle>\d{3})_(?P<track>\d{3})_(?P<dir>[AD])_(?P<frame>\d{3})_(?P<mode>\w{4})_(?P<pol>\w{4})")


def _collection_id(short_name: str) -> str:
    r = requests.get(f"{CMR}/collections.json", params={"short_name": short_name}, timeout=60)
    r.raise_for_status()
    return r.json()["feed"]["entry"][0]["id"]


def _footprint(entry) -> Polygon | None:
    polys = entry.get("polygons")
    if not polys:
        return None
    nums = [float(v) for v in polys[0][0].split()]
    # CMR polygons are "lat lon lat lon ..."
    return Polygon([(nums[i + 1], nums[i]) for i in range(0, len(nums), 2)])


def search_gcov(bbox, start, end, short_name=GCOV_SHORT_NAME, page_size=500) -> pd.DataFrame:
    """bbox = (west, south, east, north); start/end ISO strings."""
    cid = _collection_id(short_name)
    rows, page = [], 1
    while True:
        r = requests.get(
            f"{CMR}/granules.json",
            params={
                "collection_concept_id": cid,
                "bounding_box": ",".join(map(str, bbox)),
                "temporal": f"{start},{end}",
                "page_size": page_size,
                "page_num": page,
                "sort_key": "start_date",
            },
            timeout=120,
        )
        r.raise_for_status()
        entries = r.json()["feed"]["entry"]
        if not entries:
            break
        for e in entries:
            name = e.get("producer_granule_id") or e["title"]
            m = _NAME.search(name)
            links = [l["href"] for l in e.get("links", []) if l.get("href", "").endswith(".h5")]
            https = next((l for l in links if l.startswith("https")), None)
            rows.append(
                {
                    "granule": name,
                    "start": pd.Timestamp(e["time_start"]),
                    "size_mb": float(e.get("granule_size", "nan") or "nan"),
                    "https": https,
                    "footprint": _footprint(e),
                    **({k: m.group(k) for k in ("cycle", "track", "dir", "frame", "mode", "pol")} if m else {}),
                }
            )
        if len(entries) < page_size:
            break
        page += 1
    df = pd.DataFrame(rows).drop_duplicates("granule")
    df["date"] = df["start"].dt.tz_localize(None).dt.normalize() if df["start"].dt.tz is not None else df["start"].dt.normalize()
    return df.sort_values("start").reset_index(drop=True)
