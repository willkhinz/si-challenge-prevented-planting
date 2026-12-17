"""Step 69: the six chapter pictures on site_v2's Dive deeper page (deeper.html), each drawn from the project's own data.

Will, Dec 17: "all sections need to be unique. That means no 3d model reuse, no visuals reuse, nothing." The hub cards used to
show pictures from elsewhere on the site (the overview's radar picture, the model page's 3D still, a Results chart, and
screenshots of the county and simulation pages), so each chapter gets a picture of its own here, one which no page shows:

  story.webp     Jun 28, 2026, when both satellites passed: one 25 km piece of North Dakota, its left half as the
                 Sentinel-2 camera saw it (green-ness, NDVI; white where clouds and their shadows hid the ground, the NaN
                 of data/interim/s2img inside the camera's tiles) and its right half as NISAR saw it (leaf echo, HV, from
                 data/interim/preview)
  model.webp     every split the 400 trees make on the two inputs they use most (xgb_radar_v3: hvR_0722 and hvR_0523, the
                 leaf echo against the neighbors on Jul 22 and May 23): one line per split, brighter for bigger gains
  results.webp   all 97 counties, FSA's share against the "learning from county totals" estimate (llp_county_predictions:
                 LLP, correlation 0.77), one tooth of a comb each
  counties.webp  the 97 counties' own outlines side by side at one scale, shaded by the share FSA reported unplanted
  simulate.webp  the simulation's real fields (assets/sim/data.js) mixed from 0% to 90% unplanted: as the share grows, the
                 area's median slides down and the neighbor rule's 3 dB cut slides with it
  beyond.webp    FSA's corn and soybean acres not planted in ND, SD and MN each year 2015-2026, as the rings of a tree:
                 each ring's width is that year's acres

    .venv/bin/python scripts/69_hub_art.py            # all six
    .venv/bin/python scripts/69_hub_art.py story beyond
"""
import json
import pathlib
import sys
import zipfile

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.patheffects
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Circle, Polygon
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
OUT = ROOT / "site_v2/assets/hub"
OUT.mkdir(parents=True, exist_ok=True)
W, H = 1120, 1000                      # every picture the same size, so the cards line up
CARD = "#1d1d1f"                       # the card behind the pictures (css/dark.css --card)
INK, GREY, DIM = "#f5f5f7", "#a1a1a6", "#636366"
BLUE, CYAN, PURPLE = "#2997ff", "#64d2ff", "#bf5af2"
FONT = ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"]
plt.rcParams.update({"font.family": FONT, "font.size": 25})
STATES = {"38": "ND", "46": "SD", "27": "MN"}
facts = {}


def canvas():
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100)
    fig.patch.set_alpha(0)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(H, 0)                  # pixel coordinates, y down
    ax.axis("off")
    ax.patch.set_alpha(0)
    return fig, ax


def save(fig_or_img, name, q=88):
    if isinstance(fig_or_img, Image.Image):
        im = fig_or_img
    else:
        png = OUT / f"{name}.png"
        fig_or_img.savefig(png, dpi=100, transparent=True)
        plt.close(fig_or_img)
        im = Image.open(png)
        im.load()
        png.unlink()
    im.save(OUT / f"{name}.webp", quality=q, method=6)
    print(name, im.size, (OUT / f"{name}.webp").stat().st_size // 1024, "kB")


def rgb(c):
    return np.array(matplotlib.colors.to_rgb(c))


def mix(a, b, t):
    return tuple(rgb(a) + (rgb(b) - rgb(a)) * float(np.clip(t, 0, 1)))


def county_shapes():
    z = ROOT / "data/raw/census/cb_2024_us_county_500k.zip"
    shp = [n for n in zipfile.ZipFile(z).namelist() if n.endswith(".shp")][0]
    g = gpd.read_file(f"zip://{z}!{shp}")
    g = g[g.STATEFP.isin(STATES)].copy()
    g["fips"] = g.STATEFP + g.COUNTYFP
    return g.set_index("fips")


def llp():
    d = pd.read_csv(ROOT / "outputs/tables/llp_county_predictions.csv", dtype={"fips": str})
    d["fips"] = d.fips.str.zfill(5)
    assert len(d) == 97 and abs(np.corrcoef(d.f, d.LLP)[0, 1] - .773) < .001   # the Results page's 0.77
    return d


# ---------------------------------------------------------------- 1. the story: camera and radar on one day
def story(cy=5600, cx=4800, name="story"):
    """Jun 28: both satellites passed; the camera's picture has holes where clouds were, the radar's has none."""
    hh, hw = 558, 625                                   # half the crop: 1116 x 1250 px of 20 m = 22 x 25 km
    s2 = np.load(ROOT / "data/interim/s2img/20260628.npz")
    rd = np.load(ROOT / "data/interim/preview/20260628_033A025.npz")
    assert float(s2["x0"]) == float(rd["x0"]) and float(s2["y0"]) == float(rd["y0"]) and float(s2["res"]) == 20
    win = np.s_[cy - hh:cy + hh, cx - hw:cx + hw]
    nd = s2["ndvi"][win].astype(np.float32)
    hv = rd["hv"][win].astype(np.float64)
    cloud = np.isnan(nd)
    # the crop must lie inside the camera's tiles: NaN there is cloud or shadow, not "no picture" (a straight tile edge)
    edge = np.isnan(s2["ndvi"][cy - hh - 40:cy + hh + 40:40, cx - hw - 40:cx + hw + 40:40].astype(np.float32))
    assert not edge.all(axis=0).any() and not edge.all(axis=1).any(), "crop touches a camera tile edge"
    # camera: green-ness in grey, lakes black; clouds soft white (the mask, feathered by 1.5 px)
    g = np.clip((np.nan_to_num(nd, nan=.5) + .05) / .95, 0, 1) ** 1.15
    cam = np.stack([g * 205 + 14] * 3, -1)
    soft = ndimage.gaussian_filter(cloud.astype(np.float32), 1.5)[..., None]
    cam = cam * (1 - soft) + np.array([224, 226, 231]) * soft
    # radar: leaf echo in dB, 3 x 3 smoothed like the pipeline's pixels, on a black -> blue -> white ramp
    db = 10 * np.log10(np.maximum(ndimage.uniform_filter(hv, 3), 1e-6))
    lo, hi = np.nanpercentile(db, [2, 99.5])
    t = np.clip((db - lo) / (hi - lo), 0, 1) ** .8
    ramp = np.array([[2, 4, 10], [10, 46, 108], [41, 151, 255], [222, 240, 255]], float)
    xs = np.linspace(0, 1, len(ramp))
    rad = np.stack([np.interp(t, xs, ramp[:, k]) for k in range(3)], -1)
    full = np.concatenate([cam[:, :hw], rad[:, hw:]], 1)
    im = Image.fromarray(full.astype(np.uint8)).resize((W, H), Image.LANCZOS).convert("RGBA")
    # the seam and the words
    d = ImageDraw.Draw(im)
    mid = W // 2
    d.rectangle([mid - 1, 0, mid + 1, H], fill=(245, 245, 247, 255))
    f = lambda s, w="Medium": ImageFont.truetype("/System/Library/Fonts/HelveticaNeue.ttc", s, index={"Medium": 10, "Bold": 1, "Regular": 0}[w])
    def tag(x, y, text, anchor):
        bb = d.textbbox((x, y), text, font=f(27), anchor=anchor)
        pad = 12
        box = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(box).rounded_rectangle([bb[0] - pad, bb[1] - pad + 1, bb[2] + pad, bb[3] + pad + 1], 20, fill=(0, 0, 0, 150))
        im.alpha_composite(box)
        ImageDraw.Draw(im).text((x, y), text, font=f(27), fill=(245, 245, 247, 255), anchor=anchor)
    tag(44, 44, "Camera", "lt")
    tag(W - 44, 44, "Radar", "rt")
    tag(mid, H - 44, "Jun 28, 2026 · one 25 km piece of North Dakota", "mb")
    facts["story"] = dict(cloud_left=round(float(cloud[:, :hw].mean()), 3), utm_centre=[367520 + cx * 20, 5284240 - cy * 20],
                          db_range=[round(float(lo), 1), round(float(hi), 1)])
    save(im.convert("RGB"), name, q=86)


# ---------------------------------------------------------------- 2. inside the model: its answer, cut by straight lines
def model(NX=280, NY=250, NF=300):
    """The final model's average chance over 300 real labeled fields (each kept as it is, only its two most-used inputs
    changed: the leaf echo against the neighbors on Jul 22, across, and on May 23, up), with a faint line for every
    question the 400 trees ask about those two inputs. Every question is a straight cut, so the answer comes in steps."""
    import xgboost as xgb
    src = (ROOT / "scripts/54_model_assets.py").read_text()
    ns = {"__file__": str(ROOT / "scripts/54_model_assets.py")}
    exec(compile(src[:src.index("tr = L[L.fips != HELD]")], "54_model_assets.py (inputs only)", "exec"), ns)   # step 54's inputs, unchanged
    L = ns["L"]
    B = xgb.Booster()
    B.load_model(str(ROOT / "data/processed/xgb_radar_v3.json"))
    cols = list(B.feature_names)
    assert sorted(cols) == sorted(ns["cols"])
    gain = B.get_score(importance_type="total_gain")
    assert set(sorted(gain, key=gain.get)[-2:]) == {"hvR_0722", "hvR_0523"}
    X0, X1, Y0, Y1 = -6.0, 7.0, -4.5, 8.5           # dB against the neighbors: 98% of the labeled fields, and every split
    gx, gy = np.linspace(X0, X1, NX), np.linspace(Y1, Y0, NY)
    S = L.sample(NF, random_state=7)
    pr = np.zeros((NY, NX))
    GX, GY = np.meshgrid(gx, gy)
    for i in range(0, NF, 25):                       # 25 fields at a time keeps memory small
        part = S.iloc[i:i + 25]
        X = pd.DataFrame(np.repeat(part[cols].values, NX * NY, 0), columns=cols)
        X["hvR_0722"] = np.tile(GX.ravel(), len(part))
        X["hvR_0523"] = np.tile(GY.ravel(), len(part))
        pr += B.predict(xgb.DMatrix(X)).reshape(len(part), NY, NX).sum(0)
    pr /= NF
    m = json.load(open(ROOT / "data/processed/xgb_radar_v3.json"))
    names = m["learner"]["feature_names"]
    fx, fy = names.index("hvR_0722"), names.index("hvR_0523")
    splits = {fx: [], fy: []}
    for t in m["learner"]["gradient_booster"]["model"]["trees"]:
        for i, (f, c, lc) in enumerate(zip(t["split_indices"], t["split_conditions"], t["loss_changes"])):
            if t["left_children"][i] != -1 and f in splits:
                splits[f].append((c, lc))
    for f, (a_, b_) in ((fx, (X0, X1)), (fy, (Y0, Y1))):
        c = np.array(splits[f])[:, 0]
        assert c.min() > a_ and c.max() < b_
    qx, qy = L.hvR_0722.quantile([.01, .99]).values, L.hvR_0523.quantile([.01, .99]).values
    top = float(pr.max())
    facts["model"] = dict(fields=len(L), sample=NF, p_min=round(float(pr.min()), 4), p_max=round(top, 4),
                          n_jul22=len(splits[fx]), n_may23=len(splits[fy]),
                          share_jul22=round(gain["hvR_0722"] / sum(gain.values()) * 100, 1),
                          share_may23=round(gain["hvR_0523"] / sum(gain.values()) * 100, 1),
                          fields_98=[[round(float(v), 2) for v in qx], [round(float(v), 2) for v in qy]])
    Lp, Rp, Tp, Bp = 96, W - 36, 36, H - 104
    ramp = [(0, "#060608"), (.3, "#0a2a5c"), (.62, BLUE), (.85, CYAN), (1, "#eef8ff")]
    cm = matplotlib.colors.LinearSegmentedColormap.from_list("unsown", ramp)
    fig, ax = canvas()
    ax.imshow(pr, extent=[Lp, Rp, Bp, Tp], cmap=cm, vmin=0, vmax=top, interpolation="nearest", aspect="auto", zorder=1)
    px = lambda v: Lp + (v - X0) / (X1 - X0) * (Rp - Lp)
    py = lambda v: Bp - (v - Y0) / (Y1 - Y0) * (Bp - Tp)
    gmax = max(lc for f in splits for _, lc in splits[f])
    for f in (fy, fx):
        for c, lc in splits[f]:
            a = .05 + .3 * (lc / gmax) ** .5
            if f == fx:
                ax.plot([px(c)] * 2, [Tp, Bp], color="white", alpha=a, lw=1.1, zorder=2)
            else:
                ax.plot([Lp, Rp], [py(c)] * 2, color="white", alpha=a, lw=1.1, zorder=2)
    ax.text(px(-5.6), py(7.5), "Soaked in May,\nbehind in July", color="#0b0b0d", fontsize=25, va="top", ha="left",
            weight="bold", linespacing=1.15, zorder=4)
    # a field just like its neighbors on both passes sits at 0, 0
    ax.plot([px(0)] * 2, [py(0) - 13, py(0) + 13], color=INK, lw=2.2, zorder=4)
    ax.plot([px(0) - 13, px(0) + 13], [py(0)] * 2, color=INK, lw=2.2, zorder=4)
    ax.text(px(0) + 24, py(0) + 8, "like its neighbors", color=INK, fontsize=23, va="top", ha="left", zorder=4)
    ax.text(Lp, Bp + 46, "Leaf echo against the neighbors, Jul 22", color=INK, fontsize=25, va="center")
    ax.text(Lp - 42, Bp, "May 23", color=INK, fontsize=25, va="bottom", ha="center", rotation=90)
    save(fig, "model")


# ---------------------------------------------------------------- 3. results: 97 counties, one tooth each
def results():
    d = llp().sort_values(["f", "LLP"]).reset_index(drop=True)
    L, R, T, B = 120, W - 40, 150, H - 130
    top = .17
    assert d.f.max() < top and d.LLP.max() < top
    x = np.linspace(L, R, len(d))
    py = lambda v: B - v / top * (B - T)
    fig, ax = canvas()
    for v in (0, .05, .10, .15):
        ax.plot([L - 20, R + 10], [py(v)] * 2, color=(1, 1, 1, .09 if v else .2), lw=1.5)
        ax.text(L - 34, py(v), f"{v:.0%}", color=GREY, fontsize=23, ha="right", va="center")
    for xi, f, e in zip(x, d.f, d.LLP):
        ax.plot([xi, xi], [py(f), py(e)], color=(1, 1, 1, .34), lw=3, solid_capstyle="round")
    ax.scatter(x, py(d.f), s=64, color=INK, zorder=3, linewidths=0)
    ax.scatter(x, py(d.LLP), s=64, color=BLUE, zorder=4, linewidths=0)
    ax.scatter([L + 8], [62], s=110, color=INK, linewidths=0)
    ax.text(L + 30, 62, "FSA's share", color=INK, fontsize=25, va="center")
    ax.scatter([L + 268], [62], s=110, color=BLUE, linewidths=0)
    ax.text(L + 290, 62, "the estimate", color=INK, fontsize=25, va="center")
    ax.text((L + R) / 2, B + 62, "97 counties, from least to most unplanted", color=GREY, fontsize=24, ha="center", va="center")
    facts["results"] = dict(n=len(d), r=round(float(np.corrcoef(d.f, d.LLP)[0, 1]), 3), max_f=round(float(d.f.max()), 4),
                            max_est=round(float(d.LLP.max()), 4))
    save(fig, "results")


# ---------------------------------------------------------------- 4. every county: 97 names
def counties():
    """The 97 counties as one block of type, from the hardest hit (the share FSA reported) to the least: the higher the
    share, the brighter the blue. Each name carries its state, since some repeat (Grant, Marshall, Clay, Renville)."""
    d = llp()
    g = county_shapes()
    d["name"] = d.fips.map(g.NAME)
    d["st"] = d.fips.str[:2].map(STATES)
    assert d.name.notna().all()
    d = d.sort_values(["f", "name"], ascending=[False, True]).reset_index(drop=True)
    fmax = d.f.max()
    HN = "/System/Library/Fonts/HelveticaNeue.ttc"
    x0, x1, top = 40, W - 40, 40
    for size in range(34, 24, -1):
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dr = ImageDraw.Draw(im)
        F = {w: ImageFont.truetype(HN, size, index={"Medium": 10, "Regular": 0}[w]) for w in ("Medium", "Regular")}
        FS = ImageFont.truetype(HN, round(size * .58), index=10)
        gap, sp = size * 1.05, size * .2               # between items; between a name and its state
        lh = round(size * 1.42)
        wid = lambda it: dr.textlength(it[0], font=F[it[1]]) + sp + dr.textlength(it[3], font=FS)
        lines, cur = [], []
        for i, r in d.iterrows():
            t = (r.f / fmax) ** .5
            col = mix("#4a4a4f", BLUE, t / .7) if t < .7 else mix(BLUE, CYAN, (t - .7) / .3)
            it = (r["name"], "Medium" if i < 12 else "Regular", tuple(int(c * 255) for c in col) + (255,), r.st)
            if cur and sum(map(wid, cur + [it])) + gap * len(cur) > x1 - x0:
                lines.append(cur)
                cur = []
            cur.append(it)
        lines.append(cur)
        if top + lh * len(lines) <= H - 24:
            break
    y = top
    for k, ln in enumerate(lines):
        # every full line justified, so the block has straight edges on both sides
        free = (x1 - x0) - sum(map(wid, ln))
        g_ = free / (len(ln) - 1) if k < len(lines) - 1 and len(ln) > 1 else gap
        x = x0
        for j, it in enumerate(ln):
            name, w, col, st = it
            dr.text((x, y), name, font=F[w], fill=col)
            x += dr.textlength(name, font=F[w]) + sp
            dr.text((x, y + size * .36), st, font=FS, fill=col[:3] + (150,))
            x += dr.textlength(st, font=FS)
            if j < len(ln) - 1:
                dr.text((x + g_ / 2, y + size * .58), "·", font=F["Regular"], fill=(99, 99, 102, 255), anchor="mm")
                x += g_
        y += lh
    facts["counties"] = dict(n=len(d), lines=len(lines), size=size, top=[f"{a} {b}" for a, b in zip(d.name[:5], d.st[:5])],
                             max_f=round(float(fmax), 4), bottom=y)
    save(im, "counties")


# ---------------------------------------------------------------- 5. simulation: the cut slides with the median
def simulate(T=3.0):
    s = (ROOT / "site_v2/assets/sim/data.js").read_text()
    D = json.loads(s[s.index("=") + 1:].rstrip().rstrip(";"))
    hv = np.array(D["f"]["hv"]) / 1000
    u = np.array(D["f"]["u"], bool)
    med = np.median(hv[~u])
    N, U = hv[~u] - med, hv[u] - med                    # simcore.js: every field relative to the normal fields' median
    xs = np.linspace(-9, 9, 721)
    dx = xs[1] - xs[0]

    def dens(v):
        h, _ = np.histogram(v, bins=np.r_[xs - dx / 2, xs[-1] + dx / 2])
        h = ndimage.gaussian_filter1d(h.astype(float), .32 / dx)
        return h / (h.sum() * dx)
    fN, fU = dens(N), dens(U)
    shares = np.round(np.arange(0, .91, .1), 2)
    L, R, T0, gap = 130, W - 40, 262, 74
    px = lambda v: L + (v - xs[0]) / (xs[-1] - xs[0]) * (R - L)
    peak = max(((1 - p) * fN + p * fU).max() for p in shares)
    hs = 170 / peak
    fig, ax = canvas()
    rows = []
    for k, p in enumerate(shares):
        base = T0 + k * gap
        mixd = (1 - p) * fN + p * fU
        cdf = np.cumsum(mixd) * dx
        m = np.interp(.5, cdf, xs)                      # the area's median field
        cut = m - T                                     # the neighbor rule flags fields more than 3 dB below it
        flagged = float(np.interp(cut, xs, cdf))
        rows.append(dict(share=float(p), median=round(float(m), 2), flagged=round(flagged, 3)))
        yN = base - mixd * hs
        ax.fill_between(px(xs), base, yN, color=CARD, lw=0, zorder=2 * k)
        ax.fill_between(px(xs), base, base - p * fU * hs, color=PURPLE, alpha=.5, lw=0, zorder=2 * k)
        left = xs <= cut
        ax.fill_between(px(xs[left]), base, yN[left], color=BLUE, alpha=.62, lw=0, zorder=2 * k)
        ax.plot(px(xs), yN, color=INK, lw=2, alpha=.9, zorder=2 * k + 1)
        ax.plot([px(cut)] * 2, [base + 6, base - np.interp(cut, xs, mixd) * hs - 10], color=CYAN, lw=2.4, zorder=2 * k + 1)
        ax.text(L - 22, base - 6, f"{p:.0%}", color=GREY, fontsize=23, ha="right", va="bottom", zorder=40)
    ax.fill_between([L - 70, L - 40], [34, 34], [58, 58], color=PURPLE, alpha=.75, lw=0)
    ax.text(L - 28, 46, "truly unplanted", color=INK, fontsize=24, va="center")
    ax.fill_between([L + 212, L + 242], [34, 34], [58, 58], color=BLUE, alpha=.8, lw=0)
    ax.text(L + 254, 46, "flagged by the 3 dB rule", color=INK, fontsize=24, va="center")
    ax.text((L + R) / 2, H - 30, "Share of an area's fields unplanted, from a normal year to a flood year", color=GREY,
            fontsize=23, ha="center", va="center")
    facts["simulate"] = rows
    save(fig, "simulate")


# ---------------------------------------------------------------- 6. beyond 2026: a tree's rings
def beyond():
    from ppdetect.fsa import county_pp
    years = list(range(2015, 2027))
    ac = []
    for y in years:
        g = county_pp(y)
        ac.append(float(g[g.fips.str[:2].isin(STATES)].pp_ac.sum()))
    ac = np.array(ac)
    facts["beyond"] = {y: round(a) for y, a in zip(years, ac)}
    cx, cy, r0, R = W / 2, H / 2 + 18, 16, 452
    edges = r0 + np.r_[0, np.cumsum(ac)] / ac.sum() * (R - r0)   # each ring as wide as its year's acres
    th = np.linspace(0, 2 * np.pi, 721)
    shape = lambda a: 1 + .04 * np.sin(a + .6) + .018 * np.sin(2 * a + 1.9) + .01 * np.sin(5 * a + .3)   # one shape for every ring
    wob = shape(th)

    def ring(r):
        return np.c_[cx + r * wob * np.cos(th), cy - r * wob * np.sin(th)]
    fig, ax = canvas()
    amax = ac.max()
    for k in range(len(years) - 1, -1, -1):                       # outer first, each inner disc on top
        col = mix("#202023", BLUE, .9 * (ac[k] / amax) ** .7)
        ax.add_patch(Polygon(ring(edges[k + 1]), closed=True, facecolor=col, edgecolor=(1, 1, 1, .42), lw=1.4))
    ax.add_patch(Polygon(ring(edges[0]), closed=True, facecolor="#3a3a3c", edgecolor=(1, 1, 1, .42), lw=1.4))
    # the years, straight up from the centre, in every ring wide enough to hold one
    up = shape(np.pi / 2)
    lab = lambda r, t, **k: ax.text(cx, cy - r * up, t, ha="center", va="center", **k)
    lab((edges[0] + edges[4]) / 2, "2015–18", color=INK, fontsize=19,
        path_effects=[matplotlib.patheffects.withStroke(linewidth=4, foreground="#1d1d1f")])
    for k, y in enumerate(years):
        w = edges[k + 1] - edges[k]
        if y < 2019 or w < 26:
            continue
        t = f"{y}" + (f" · {ac[k] / 1e6:.1f} million acres" if ac[k] == amax else "")
        lab((edges[k] + edges[k + 1]) / 2, t, color=INK, fontsize=27 if ac[k] == amax else 23, weight="bold" if ac[k] == amax else "normal")
    lab(edges[-1] + 30, "2026", color=GREY, fontsize=23)
    save(fig, "beyond")


if __name__ == "__main__":
    for n in sys.argv[1:] or ["story", "model", "results", "counties", "simulate", "beyond"]:
        globals()[n]()
    print(json.dumps(facts, indent=1, default=str))
