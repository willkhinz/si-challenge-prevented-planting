"""Per-field Sentinel-2 NDVI time series (optical "greenness"), used to build reference labels.

Optical imagery can't see through clouds, which is the whole point of using radar. But by
mid/late summer there are enough clear days to tell whether a field ever grew a crop canopy.
We use those clear days to label fields, then train the radar model to recognize the same
fields *without* optical data, and we check the radar model against FSA county totals
(which come from farmer reports, not satellites).

Data: Sentinel-2 L2A cloud-optimized GeoTIFFs on AWS, via the Element 84 Earth Search STAC API.
"""
from __future__ import annotations

import pathlib

import numpy as np
import pandas as pd
import pystac_client
from odc.stac import load as stac_load
from rasterio import features
from rasterio.transform import from_origin

ROOT = pathlib.Path(__file__).resolve().parents[2]
STAC = "https://earth-search.aws.element84.com/v1"
# Scene Classification Layer values we treat as clear land/water observations
SCL_CLEAR = {4, 5, 6}  # vegetation, not-vegetated (bare), water


def search_items(bbox_ll, start, end, max_cloud=60):
    cat = pystac_client.Client.open(STAC)
    s = cat.search(
        collections=["sentinel-2-l2a"],
        bbox=bbox_ll,
        datetime=f"{start}/{end}",
        query={"eo:cloud_cover": {"lt": max_cloud}},
    )
    return list(s.items())


def field_ndvi_for_date(items, fields_utm, bounds_utm, epsg=32614, res=20):
    """Load one day's items (same date, possibly several tiles), mosaic, and average NDVI per field.

    Returns DataFrame field_id, n_clear, n_total, ndvi (mean over clear pixels).
    """
    xmin, ymin, xmax, ymax = bounds_utm
    ds = stac_load(
        items,
        bands=["red", "nir", "scl"],
        crs=f"EPSG:{epsg}",
        resolution=res,
        bbox=None,
        x=(xmin, xmax),
        y=(ymin, ymax),
        groupby="solar_day",
        resampling={"scl": "nearest", "*": "average"},
        fail_on_error=False,
    )
    red = ds.red.isel(time=0).values.astype(np.float32)
    nir = ds.nir.isel(time=0).values.astype(np.float32)
    scl = ds.scl.isel(time=0).values
    tr = ds.odc.geobox.transform
    ids = features.rasterize(
        zip(fields_utm.geometry, fields_utm.field_id),
        out_shape=red.shape,
        transform=tr,
        fill=0,
        dtype="int32",
    )
    # Earth Search L2A (processing baseline >= 4.0) is already offset-corrected via raster scale/offset
    # metadata applied by odc-stac only when requested; values here are DN (reflectance * 1e4, +1000 offset
    # for newer baselines). NDVI is insensitive to a common scale but not to an additive offset, so
    # subtract the offset explicitly when present.
    offset = effective_offset(items[0], red)
    red = red + offset
    nir = nir + offset
    with np.errstate(all="ignore"):
        ndvi = (nir - red) / (nir + red)
    clear = np.isin(scl, list(SCL_CLEAR)) & np.isfinite(ndvi) & (red > 0) & (nir > 0)
    nf = int(fields_utm.field_id.max()) + 1
    inside = ids > 0
    n_total = np.bincount(ids[inside], minlength=nf)
    sel = clear & inside
    n_clear = np.bincount(ids[sel], minlength=nf)
    s = np.bincount(ids[sel], ndvi[sel].astype(np.float64), minlength=nf)
    keep = n_total > 0
    with np.errstate(all="ignore"):
        return pd.DataFrame(
            {
                "field_id": np.arange(nf)[keep],
                "n_total": n_total[keep],
                "n_clear": n_clear[keep],
                "ndvi": (s / n_clear)[keep],
            }
        )


def effective_offset(item, red_dn: np.ndarray) -> float:
    """The STAC metadata advertises a -1000 DN offset for processing baseline >= 04.00, but some
    catalogs serve data with the offset already removed. Decide from the data: with the offset
    still present, valid land pixels can't be below 1000 DN (a 1st percentile far below 1000 means
    it's already removed)."""
    off = _boa_offset(item)
    v = red_dn[(red_dn > 0)]
    if off != 0 and v.size and np.percentile(v, 1) < 900:
        return 0.0
    return off


def _boa_offset(item) -> float:
    """Return the additive BOA offset (in DN) for this item, e.g. -1000 for baseline >= 04.00."""
    try:
        rb = item.assets["red"].extra_fields.get("raster:bands", [{}])[0]
        off, scale = rb.get("offset", 0.0), rb.get("scale", 1.0)
        return float(off) / float(scale) if scale else 0.0
    except Exception:
        return 0.0


def ndvi_image(items, shape, transform, epsg=32614):
    """Mosaic one day's items onto a given grid (e.g. the NISAR 20 m grid) and return NDVI
    as float32 with NaN where the pixel is cloudy/shadowed/missing."""
    from odc.geo.geobox import GeoBox

    gbox = GeoBox(shape, transform, f"EPSG:{epsg}")
    ds = stac_load(
        items,
        bands=["red", "nir", "scl"],
        geobox=gbox,
        groupby="solar_day",
        resampling={"scl": "nearest", "*": "average"},
        fail_on_error=False,
    )
    red = ds.red.isel(time=0).values.astype(np.float32)
    nir = ds.nir.isel(time=0).values.astype(np.float32)
    scl = ds.scl.isel(time=0).values
    offset = effective_offset(items[0], red)
    red, nir = red + offset, nir + offset
    with np.errstate(all="ignore"):
        ndvi = (nir - red) / (nir + red)
    clear = np.isin(scl, list(SCL_CLEAR)) & (red > 0) & (nir > 0)
    ndvi[~clear] = np.nan
    return ndvi
