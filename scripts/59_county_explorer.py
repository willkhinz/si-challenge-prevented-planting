"""Step 59: the data behind the county explorer (site/counties.html).

Will, Dec 10: "build out like an actual interactive page ... where you can go and look at the individual counties and
the model estimates versus the actual data, and then see the inputs, outputs, and everything."

Nothing is re-modelled here: every number is read back from what earlier steps wrote.
  estimates, 97 counties  outputs/tables/llp_county_predictions.csv (step 29; each county held out, 10 folds by county)
  estimates, 12 counties  outputs/tables/county_validation_v3.csv, county_validation_pixel_v3.csv (steps 9c, 12b)
  2019 flood year         site/assets/atlas.js (step 46, from the Sentinel-1 tables of steps 39-41)
  FSA by year             data/raw/fsa/ (the files step 01 downloaded), corn + soybeans, prevented / (planted + prevented)
  history blend           (county model + median FSA share 2015-2025) / 2, as step 45 (llp_history_blend.csv)
  forecast                outputs/tables/forecast_county_preds.csv (step 34; data to Jul 5, "combined" model, one run)
  rain, snow              data/processed/imerg_county.parquet (step 37), snodas_county.parquet (step 40)
  soil moisture           data/processed/smap_fields.parquet (step 31): county median of the fields' root-zone percentile
  fields                  data/processed/llp_field_predictions.parquet (step 29; chance from a model that never saw the
                          county's FSA total), field_predictions_v3.parquet (step 9c; 12 counties), field outlines
  radar by pass           data/interim/fieldstats, data/regions/*/fieldstats (steps 8, 20): field median echo per pass
Writes site/assets/cx/index.js (window.PP_CX, one record per county; checked against the published totals below) and
site/assets/cx/<fips>.json (that county's field outlines, chances and radar by pass, fetched when a county is opened).
"""
import json
import pathlib
import sys

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy import stats

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ppdetect.fsa import load_county_crop  # noqa: E402

TAB, PROC, OUT = ROOT / "outputs/tables", ROOT / "data/processed", ROOT / "site/assets/cx"
OUT.mkdir(parents=True, exist_ok=True)
r3 = lambda v, k=4: None if v is None or (isinstance(v, float) and not np.isfinite(v)) else round(float(v), k)

# ---------------------------------------------------------------- county estimates
P = pd.read_csv(TAB / "llp_county_predictions.csv", dtype={"fips": str}).set_index("fips")
base = P["Prevented Acres"] + P["Planted Acres"]


def shares(year):
    f = load_county_crop(year)
    cs = f[f.Crop.isin(["CORN", "SOYBEANS"])].groupby("fips")[["Prevented Acres", "Planted Acres"]].sum()
    return cs["Prevented Acres"] / cs.sum(axis=1)


S = pd.DataFrame({y: shares(y) for y in range(2015, 2027)})
P["last"] = S[2025].reindex(P.index)
P["hist_median"] = S[list(range(2015, 2026))].median(axis=1).reindex(P.index)
P["blend"] = (P.LLP + P.hist_median) / 2
assert np.allclose(S[2026].reindex(P.index), P.f, atol=1e-9), "2026 FSA shares differ from step 29's"

V = pd.read_csv(TAB / "county_validation_v3.csv", dtype={"fips": str}).set_index("fips")
PX = pd.read_csv(TAB / "county_validation_pixel_v3.csv", dtype={"fips": str}).set_index("fips")
atlas_t = (ROOT / "site/assets/atlas.js").read_text()
ATL = {c["fips"]: c for c in json.loads(atlas_t[atlas_t.index("{"):atlas_t.rindex("}") + 1])["counties"]}

F = pd.read_csv(TAB / "forecast_county_preds.csv", dtype={"fips": str})
FC = F[F.cutoff == "Jul 5"].pivot(index="fips", columns="year", values="combined_(rain_pattern,_SMAP_total)")

R = pd.read_parquet(PROC / "imerg_county.parquet")
RW = ["rain_mar", "rain_apr", "rain_may1", "rain_may2", "rain_jun", "rain_jul"]
R26, Rpast = R[R.year == 2026].set_index("fips"), R[R.year.between(2015, 2025)].groupby("fips")[RW].mean()
N = pd.read_parquet(PROC / "snodas_county.parquet")
NW = ["swe_mar01", "swe_mar15", "swe_apr01"]
N26, Npast = N[N.year == 2026].set_index("fips"), N[N.year.between(2015, 2025)].groupby("fips")[NW].mean()

# ---------------------------------------------------------------- fields
L = pd.read_parquet(PROC / "llp_field_predictions.parquet")
FV = pd.read_parquet(PROC / "field_predictions_v3.parquet")
FV.index = "033A025_" + FV.index.astype(str)
SM = pd.read_parquet(PROC / "smap_fields.parquet", columns=None)
smc = sorted(c for c in SM.columns if c.startswith("sm_rootzone_pctl_2"))
SM = SM[smc]
SMc = SM.join(L[["fips"]], how="inner").groupby("fips")[smc].median()
SM_DATES = [f"{c[-8:-4]}-{c[-4:-2]}-{c[-2:]}" for c in smc]

main_region = L.groupby("fips").region.agg(lambda s: s.value_counts().index[0])
BINS = [0, .02, .05, .1, .2, .5, 1.0001]


def stats_fields(g, col):
    p, a = g[col].to_numpy(), g.acres.to_numpy()
    h = np.histogram(p, bins=BINS, weights=a)[0]
    return {"n": int(len(g)), "acres": round(float(a.sum())), "exp": round(float((a * p).sum())),
            "share": r3((a * p).sum() / a.sum(), 6), "over50": int((p > .5).sum()),
            "hist": [round(float(v)) for v in h]}


# ---------------------------------------------------------------- one record per county
rank = lambda s: s.rank(ascending=False, method="min").astype(int)
rk_f, rk_e = rank(P.f), rank(P.LLP)
recs = []
for fips, row in P.iterrows():
    a = ATL[fips]
    g = L[L.fips == fips]
    est = {"LLP": row.LLP, "BLEND": row.blend, "SMAPLLP": row["LLP+SMAP"], "SMAP": row["SMAP only"],
           "GEO": row.spatial, "LAST": row["last"], "OPT": row.optical}
    if fips in V.index:
        est |= {"L": V.loc[fips, "pred_share_prob"], "PX": PX.loc[fips, "pred_share"],
                "RULE": V.loc[fips, "rule_share"], "LAB": V.loc[fips, "optical_label_share"]}
    rec = {"fips": fips, "name": a["name"], "st": a["st"], "frame": main_region[fips],
           "frames": sorted(g.region.unique().tolist()), "in12": fips in V.index,
           "base": round(float(base[fips])), "fsa": r3(row.f, 6), "fsa_ac": round(float(row["Prevented Acres"])),
           "est": {k: r3(v, 6) for k, v in est.items()}, "rank_fsa": int(rk_f[fips]), "rank_est": int(rk_e[fips]),
           "hist": [r3(S.at[fips, y]) if fips in S.index else None for y in range(2015, 2027)],
           "fc": [r3(FC.at[fips, y]) if fips in FC.index and y in FC.columns else None for y in range(2019, 2027)],
           "fields": stats_fields(g, "p_LLP")}
    if fips in V.index:
        gv = g.join(FV[["p_unplanted_loco", "label"]], how="inner")
        rec["fields12"] = stats_fields(gv, "p_unplanted_loco")
        rec["fields12"]["labeled"] = int((gv.label == "unplanted").sum())
    if "s19" in a:
        rec["y2019"] = {k: a["s19"][k] for k in ("fsa", "radar", "cdl", "region")}
    if fips in R26.index:
        rec["rain"] = {"y26": [r3(R26.at[fips, w], 1) for w in RW], "past": [r3(Rpast.at[fips, w], 1) for w in RW]}
    if fips in N26.index:
        rec["snow"] = {"y26": [r3(N26.at[fips, w], 1) for w in NW], "past": [r3(Npast.at[fips, w], 1) for w in NW]}
    if fips in SMc.index:
        rec["smap"] = [r3(v, 3) for v in SMc.loc[fips]]
    recs.append(rec)

# ---------------------------------------------------------------- checks against the published numbers
E = pd.DataFrame([{**{"fips": r["fips"], "fsa": r["fsa"], "base": r["base"]}, **r["est"]} for r in recs]).set_index("fips")
chk = {"LLP": (.77, 529837), "BLEND": (.84, 489731), "GEO": (.76, 544178), "SMAP": (.70, 490660), "LAST": (.77, 321504), "OPT": (.21, 1658315)}
for k, (r_pub, ac_pub) in chk.items():
    r_, ac = stats.pearsonr(E.fsa, E[k])[0], (E[k] * E.base).sum()
    assert abs(r_ - r_pub) < .006 and abs(ac - ac_pub) / ac_pub < .002, (k, r_, ac)
E12 = E[E.L.notna()]
assert abs(stats.pearsonr(E12.fsa, E12.L)[0] - .902) < .001 and abs((E12.L * E12.base).sum() - 185432) < 50

# ---------------------------------------------------------------- per-county field outlines and radar by pass
cty = gpd.read_file(f"zip://{ROOT}/data/raw/census/cb_2024_us_county_500k.zip")
cty["fips"] = cty.STATEFP + cty.COUNTYFP
cty = cty[cty.fips.isin(P.index)].to_crs(5070).set_index("fips")
Q, TOL = 25.0, 50.0                          # 25 m steps, outlines simplified by 50 m: finer than a screen pixel at county scale


def ring(coords, x0, y0):
    q = np.round((np.asarray(coords)[:-1] - [x0, y0]) / Q).astype(np.int64)
    q = q[np.r_[True, (np.diff(q, axis=0) != 0).any(axis=1)]]
    return np.vstack([q[:1], np.diff(q, axis=0)]).ravel().tolist() if len(q) >= 3 else []


def outer(geom):
    if geom is None or geom.is_empty:
        return None
    return max(geom.geoms, key=lambda p: p.area) if geom.geom_type == "MultiPolygon" else geom


geoms = {}
for reg in sorted(L.region.unique()):
    src = PROC / "fields.gpkg" if reg == "033A025" else ROOT / f"data/regions/{reg}/fields.gpkg"
    g = gpd.read_file(src, columns=["field_id"])
    g.index = reg + "_" + g.field_id.astype(str)
    g = g[g.index.isin(L.index)].to_crs(5070)
    g["geometry"] = g.geometry.simplify(TOL)
    geoms.update(g.geometry.to_dict())
    print("outlines", reg, len(g), flush=True)


def passes(reg):
    d = ROOT / "data/interim/fieldstats" if reg == "033A025" else ROOT / f"data/regions/{reg}/fieldstats"
    return sorted(d.glob(f"*_{reg}.parquet"))


RADAR = {}
for reg in sorted(main_region.unique()):
    for f in passes(reg):
        s = pd.read_parquet(f, columns=["field_id", "hh_db", "hv_db"])
        s.index = reg + "_" + s.field_id.astype(str)
        RADAR.setdefault(reg, []).append((f.name[:8], s[["hh_db", "hv_db"]]))

sizes = []
for rec in recs:
    fips = rec["fips"]
    g = L[L.fips == fips].copy()
    if rec["in12"]:
        g = g.join(FV[["p_unplanted_loco", "label"]])
    cg = outer(cty.at[fips, "geometry"].simplify(100))
    x0, y0, x1, y1 = cg.bounds
    outl, keep = [], []
    for k in g.index:
        geo = outer(geoms.get(k))
        rg = ring(geo.exterior.coords, x0, y0) if geo is not None else []
        if rg:
            outl.append(rg)
            keep.append(k)
    g = g.loc[keep]
    out = {"fips": fips, "w": round((x1 - x0) / Q), "h": round((y1 - y0) / Q), "q": Q, "county": ring(cg.exterior.coords, x0, y0),
           "f": outl, "p": np.round(g.p_LLP.to_numpy() * 1000).astype(int).tolist(),
           "a": np.round(g.acres.to_numpy()).astype(int).tolist()}
    if rec["in12"]:
        out["p12"] = np.round(g.p_unplanted_loco.fillna(-.001).to_numpy() * 1000).astype(int).tolist()
        out["lab"] = g.label.map({"unplanted": 1, "planted": 0}).fillna(-1).astype(int).tolist()   # photo examples (step 9c)
    # radar by pass in the county's main NISAR area: the 10% of fields the county model rated most likely unplanted vs the rest
    gm = g[g.region == rec["frame"]]
    top = gm.p_LLP >= gm.p_LLP.quantile(.9)
    dates, tv, rv, th, rh = [], [], [], [], []
    for d, s in RADAR.get(rec["frame"], []):
        j = s.reindex(gm.index)
        if j.hv_db.notna().sum() < 20:
            continue
        dates.append(f"{d[:4]}-{d[4:6]}-{d[6:]}")
        tv.append(r3(j.hv_db[top].median(), 2)); rv.append(r3(j.hv_db[~top].median(), 2))
        th.append(r3(j.hh_db[top].median(), 2)); rh.append(r3(j.hh_db[~top].median(), 2))
    out["radar"] = {"dates": dates, "n_top": int(top.sum()), "n_rest": int((~top).sum()),
                    "hv": [tv, rv], "hh": [th, rh]}
    rec["passes"] = dates
    rec["mapped"] = len(keep)
    t = json.dumps(out, separators=(",", ":"))
    (OUT / f"{fips}.json").write_text(t)
    sizes.append(len(t))

(OUT / "index.js").write_text("/* written by scripts/59_county_explorer.py: one record per county; see that file for sources */\n"
                              "window.PP_CX=" + json.dumps({"bins": BINS[:-1] + [1], "sm_dates": SM_DATES, "counties": recs},
                                                           separators=(",", ":")) + ";\n")
print(f"{len(recs)} counties; field files {sum(sizes) / 1e6:.1f} MB (largest {max(sizes) / 1e3:.0f} kB); "
      f"index {(OUT / 'index.js').stat().st_size / 1e3:.0f} kB")

# ---------------------------------------------------------------- the picture on the Dive deeper card (site_counties.png)
import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402

j = json.loads((OUT / "38021.json").read_text())
dec = lambda d: np.cumsum(np.asarray(d, float).reshape(-1, 2), axis=0)
CH, CUT = ["#dbe9fb", "#9dc8f7", "#6aabf1", "#338ced", "#1757ac", "#0e3d7e"], [.02, .05, .1, .2, .5]   # as js/counties.js
polys, cols = [], []
for i in np.argsort(j["p"]):
    polys.append(dec(j["f"][i])); cols.append(CH[int(np.searchsorted(CUT, j["p"][i] / 1000, side="right"))])
fig, ax = plt.subplots(figsize=(j["w"] / 200, j["h"] / 200), dpi=150)
ax.add_collection(PolyCollection(polys, facecolors=cols, edgecolors="none"))
cty_ring = dec(j["county"])
ax.plot(*np.vstack([cty_ring, cty_ring[:1]]).T, color="#1d1d1f", lw=1.4)
ax.set_xlim(-10, j["w"] + 10); ax.set_ylim(-10, j["h"] + 10); ax.set_aspect("equal"); ax.axis("off")
fig.savefig(ROOT / "site/assets/site_counties.png", dpi=150, bbox_inches="tight", pad_inches=.05, transparent=True)
print("wrote site/assets/site_counties.png")
