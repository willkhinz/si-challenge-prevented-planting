"""Step 89: the Arbiter Hacks demo video, v2 (plan: ~/SI/arbiter/v2_plan.md) -> ~/SI/arbiter/demo_v2.mp4.

  0:00  the opening, kept from v1 (the site's splash and 3D flight; v1 footage, framed as in v1)
        the Blender film, full screen: B1-B5 (scripts/film_scene/world.py, one 60 s take) and B6 (county.py)
        "How it's built" to the end card, kept from v1 (framed), with a short hold on the road of days

The film's labels are drawn here, at the points Blender wrote for every frame (anchors.json). Captions show the
voiceover script's lines, so the video reads with the sound off and Will can read along when he records. No sound yet:
--voice DIR (one file per line ID) is for later.

    python3 scripts/89_demo_v2.py [out.mp4] [--no-labels] [--no-captions] [--until SECONDS]
"""
import bisect
import json
import pathlib
import subprocess
import sys

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = pathlib.Path(__file__).resolve().parents[1]
V1 = ROOT / "data/interim/arbiter_video"                  # v1 screen footage (step 86)
FILM = ROOT / "data/interim/arbiter_video_v2/film"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
flags = [a for a in sys.argv[1:] if a.startswith("--")]
OUT = pathlib.Path(args[0]) if args else pathlib.Path.home() / "SI/arbiter/demo_v2.mp4"
UNTIL = float(sys.argv[sys.argv.index("--until") + 1]) if "--until" in sys.argv else None
FPS, W, H = 30, 1920, 1080
FW, FH, FX, FY = 1728, 972, 96, 16                         # v1's framing of screen footage
BAND_Y = FY + FH

# ---------------------------------------------------------------- v1 footage and its scene markers
frames = json.loads((V1 / "frames.json").read_text())
T0 = frames[0][0]
ts = [t - T0 for t, _ in frames]
M = {m["name"]: m["t"] - T0 for m in json.loads((V1 / "markers.json").read_text())}
V1_START = M["landing"] + 0.5                              # v1's time 0
v1 = lambda s: V1_START + s                                # v1 video time -> footage clock

# ---------------------------------------------------------------- the v2 timeline: (start, end, kind, source start)
A_END = 36.55
WORLD_LEN, COUNTY_LEN = 60.0, 10.0
segs = []
t = 0.0


def seg(kind, length, src=0.0, hold=0.0):
    global t
    segs.append({"a": t, "b": t + length + hold, "kind": kind, "src": src, "len": length})
    t += length + hold
    return segs[-1]


S_A = seg("v1", A_END, 0.0)
S_W = seg("world", WORLD_LEN)
S_C6 = seg("county", COUNTY_LEN)
S_C = seg("v1", 97.35 - 88.4, 88.4)
S_D = seg("v1", 126.88 - 97.35, 97.35)
S_E = seg("v1", 136.70 - 126.88, 126.88)
S_F = seg("v1", 142.71 - 136.70, 136.70)
S_G = seg("v1", 151.13 - 142.71, 142.71, hold=2.0)
S_H = seg("card", 5.7)
TOTAL = t
print(f"v2 runs {TOTAL:.2f} s ({int(TOTAL // 60)}:{TOTAL % 60:04.1f})")

# ---------------------------------------------------------------- the script (caption = what Will says)
wa, ca = S_W["a"], S_C6["a"]
dcard = lambda v1_t: S_D["a"] + (v1_t - 97.35)
SCRIPT = [
    (0.0, 8.3, "I'm Will, and this is Unsown. It estimates how much farmland was too wet to plant, using radar from space."),
    (8.3, 17.2, "This is real radar from NISAR, NASA and ISRO's new satellite, over twelve counties in North and South Dakota."),
    (17.2, 23.4, "Dickey County: green is crops in July, deep blue is ground still soaked in May."),
    (23.4, 30.1, "Fields rise by their chance of never being planted; the model never saw this county's answers."),
    (30.1, A_END, "Farmers reported 12.8 percent unplanted. The model estimated 8.4."),
    (wa + 0.3, wa + 8.0, "So how does it work? Take one field. NISAR passed over it eighteen times, March to October."),
    (wa + 8.0, wa + 21.0, "Each pass gives a leaf echo and a soil echo, compared with the fields around it. "
                          "Seventy percent of what the model learned comes from those comparisons."),
    (wa + 21.0, wa + 30.0, "A clear photo from June 30 taught it, with 3,092 examples of unplanted fields."),
    (wa + 30.0, wa + 48.0, "The model is 400 small decision trees, each asking up to five yes-or-no questions. "
                           "In tree one, this field's July leaf echo is four decibels below its neighbors', and its answers nudge its chance up."),
    (wa + 48.0, wa + 60.0, "After all 400 trees, its chance is 98 percent. A field planted on time ends near zero; a hard one, near half."),
    (ca + 0.3, ca + COUNTY_LEN, "Adding up every field's chance, acre by acre, gives one share for the county: 8.4 percent for Dickey."),
    (S_C["a"], S_C["b"], "Here's how it's built. NISAR makes the estimate; a camera satellite and field maps teach it; farmers' reports check it."),
    (dcard(97.6), dcard(103.2), "This is the real pipeline on one 10 kilometer square: eighteen radar passes from NASA,"),
    (dcard(103.2), dcard(107.0), "averaged over each field's outline,"),
    (dcard(107.0), dcard(111.8), "then compared with the typical field around it."),
    (dcard(111.8), dcard(116.3), "Purple fields are the photo examples which teach it."),
    (dcard(116.3), dcard(121.8), "Then the trees give every field a chance; brighter blue is likelier."),
    (dcard(121.8), S_D["b"], "And the chances add up to one share per county."),
    (S_E["a"], S_E["b"], "Every score is on counties it never saw: 0.90 correlation on the first twelve, 0.77 across 97."),
    (S_F["a"], S_F["b"], "Built with Python, XGBoost, Blender and Three.js, on Cloudflare."),
    (S_G["a"], S_G["b"], "It still counts too few acres. Next, I'll check it against FSA's final numbers in January, and run it during the season."),
    (S_H["a"], S_H["b"], "Try the live demo at the link on screen. Thanks for watching."),
]


# ---------------------------------------------------------------- type
def font(size, weight="Semibold"):
    f = ImageFont.truetype("/System/Library/Fonts/SFNS.ttf", size)
    try:
        f.set_variation_by_name(weight)
    except Exception:
        pass
    return f


CAP = font(31, "Medium")
TITLE, SUB, BIG = font(30, "Semibold"), font(23, "Regular"), font(46, "Semibold")
WHITE, GREY, BLUE = (245, 245, 247), (161, 161, 166), (41, 151, 255)


def wrap(text, f, width):
    words, lines, cur = text.split(), [], ""
    for w_ in words:
        t_ = (cur + " " + w_).strip()
        if f.getlength(t_) > width and cur:
            lines.append(cur)
            cur = w_
        else:
            cur = t_
    lines.append(cur)
    return lines


def chunks(a, b, text):
    """Split a long line into caption-sized pieces (at sentence breaks, then commas), timed by their length."""
    parts, cur = [], ""
    for s_ in text.replace("; ", ";| ").replace(". ", ".| ").replace(": ", ":| ").split("| "):
        if cur and len(cur) + len(s_) > 115:
            parts.append(cur)
            cur = s_
        else:
            cur = (cur + " " + s_).strip()
    parts.append(cur)
    tot = sum(len(p) for p in parts)
    out, t_ = [], a
    for p in parts:
        d = (b - a) * len(p) / tot
        out.append((t_, t_ + d, p))
        t_ += d
    return out


CAPS = [c for a, b, txt in SCRIPT for c in chunks(a, b, txt)]
CAP_STARTS = [c[0] for c in CAPS]


def caption_layer(text):
    lines = wrap(text, CAP, 1640)
    im = Image.new("RGBA", (W, H - BAND_Y), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    lh = 38
    y = (im.height - lh * len(lines)) / 2 - 2
    for ln in lines:
        d.text(((W - CAP.getlength(ln)) / 2, y), ln, font=CAP, fill=WHITE + (255,))
        y += lh
    return im


cap_cache = {}


def draw_caption(fr, T):
    """The caption for time T; neighbours never overlap (each fades out before the next fades in)."""
    i = bisect.bisect_right(CAP_STARTS, T) - 1
    if i < 0:
        return
    a, b, txt = CAPS[i]
    if T > b:
        return
    al = min(1.0, (T - a) / 0.18, (b - T) / 0.18)
    if al <= 0:
        return
    if txt not in cap_cache:
        cap_cache[txt] = caption_layer(txt)
    layer = cap_cache[txt]
    if al < 1:
        layer = layer.copy()
        layer.putalpha(layer.getchannel("A").point(lambda v: int(v * al)))
    fr.paste(layer, (0, BAND_Y), layer)


# ---------------------------------------------------------------- framing of the v1 footage (as v1)
mask = Image.new("L", (FW, FH), 0)
ImageDraw.Draw(mask).rounded_rectangle((0, 0, FW - 1, FH - 1), radius=22, fill=255)
edge = Image.new("RGBA", (FW + 2, FH + 2), (0, 0, 0, 0))
ImageDraw.Draw(edge).rounded_rectangle((0, 0, FW + 1, FH + 1), radius=23, outline=(255, 255, 255, 34), width=1)
v1_cache = {}


def v1_frame(clock):
    i = max(0, bisect.bisect_right(ts, clock) - 1)
    if i not in v1_cache:
        v1_cache.clear()
        im = Image.open(V1 / "frames" / frames[i][1]).convert("RGB").resize((FW, FH), Image.LANCZOS)
        fr = Image.new("RGB", (W, H), (0, 0, 0))
        fr.paste(im, (FX, FY), mask)
        fr.paste(edge, (FX - 1, FY - 1), edge)
        v1_cache[i] = fr
    return v1_cache[i].copy()


# ---------------------------------------------------------------- the film and its labels
anchors = {}


def anc(kind):
    """The label anchors Blender wrote for a film part (pixels at the render's size, which must be the video's)."""
    if kind not in anchors:
        a = json.loads((FILM / kind / "anchors.json").read_text())
        assert (a["w"], a["h"]) == (W, H), f"{kind} anchors are for {a['w']}x{a['h']}"
        anchors[kind] = a
    return anchors[kind]


shade = Image.new("RGBA", (W, 240), (0, 0, 0, 0))
for y in range(240):                                       # darker toward the bottom, under the captions
    a = int(200 * (y / 239) ** 1.6)
    ImageDraw.Draw(shade).line([(0, y), (W, y)], fill=(0, 0, 0, a))


def film_frame(kind, f):
    a = anc(kind)["a"]
    n = len(a[next(iter(a))]) - 1
    return Image.open(FILM / kind / f"f{min(f, n):04d}.png").convert("RGB")


def tag(d, sd, x, y, title, sub, al, big=False, side=None, lift=0, pill=False):
    """A label like the site's: a dot at the point, a short line (up by `lift` px first, if any), the title and a grey
    line under it (on a dark pill if asked, for busy backgrounds). sd draws the same text in black on the shadow
    layer."""
    if al <= 0.01:
        return
    tf = BIG if big else TITLE
    wt = max(tf.getlength(title) if title else 0, SUB.getlength(sub) if sub else 0)
    side = side or ("l" if x + 40 + wt > W - 60 else "r")
    y0, y = y, y - lift
    x1 = x + 34 if side == "r" else x - 34
    tx = x1 + 10 if side == "r" else x1 - 10 - wt
    ty = y - (tf.size * 0.62 if title else 0) - (14 if sub and title else 0)
    hgt = (tf.size * 1.18 if title else 0) + (SUB.size * 1.25 if sub else 0)
    # fade out near the top edge and the caption band instead of being cut by them
    al *= max(0.0, min(1.0, (ty - 8) / 28, (BAND_Y - 8 - (ty + hgt)) / 28))
    if al <= 0.01:
        return
    a8 = int(255 * al)
    d.ellipse((x - 5, y0 - 5, x + 5, y0 + 5), fill=WHITE + (a8,))
    if lift:
        d.line([(x, y0), (x, y)], fill=WHITE + (int(150 * al),), width=2)
    d.line([(x, y), (x1, y)], fill=WHITE + (int(150 * al),), width=2)
    if pill:
        d.rounded_rectangle((tx - 14, ty - 8, tx + wt + 14, ty + hgt + 6), radius=14, fill=(0, 0, 0, int(190 * al)))
    if title:
        sd.text((tx, ty), title, font=tf, fill=(0, 0, 0, int(220 * al)))
        d.text((tx, ty), title, font=tf, fill=WHITE + (a8,))
        ty += tf.size * 1.18
    if sub:
        sd.text((tx, ty), sub, font=SUB, fill=(0, 0, 0, int(220 * al)))
        d.text((tx, ty), sub, font=SUB, fill=GREY + (a8,))


def centred(d, sd, x, y, lines, al):
    """Lines of text centred on x from y down, on one dark pill (for labels over the busy forest and mosaic)."""
    if al <= 0.01:
        return
    hs = [fnt.size * (1.12 if fnt is BIG else 1.25) for _, fnt, _ in lines]
    wt = max(fnt.getlength(t_) for t_, fnt, _ in lines)
    d.rounded_rectangle((x - wt / 2 - 16, y - 6, x + wt / 2 + 16, y + sum(hs) + 4), radius=16, fill=(0, 0, 0, int(190 * al)))
    yy = y
    for (t_, fnt, col), h in zip(lines, hs):
        tx = x - fnt.getlength(t_) / 2
        sd.text((tx, yy), t_, font=fnt, fill=(0, 0, 0, int(220 * al)))
        d.text((tx, yy), t_, font=fnt, fill=col + (int(255 * al),))
        yy += h


def draw_labels(fr, kind, f):
    A = anc(kind)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))     # a soft dark halo under every label's text
    sd = ImageDraw.Draw(shadow)
    L = A.get("labels", {})
    for name, rows in A["a"].items():
        if f >= len(rows) or rows[f] is None:
            continue
        x, y, al = rows[f]
        if not (-50 < x < W + 50 and -50 < y < H + 50):
            continue
        title, sub = L.get(name, {}).get("t", ""), L.get(name, {}).get("s", "")
        if name == "pass":
            k = sum(1 for tp in A["passes"]["t"] if tp <= f / FPS) - 1
            if k < 0:
                continue
            title, sub = A["passes"]["d"][k], f"pass {k + 1} of 18"
        if name.startswith("pct_"):                         # the gauge's number, centred above its ring, on a pill
            v = A["values"][name][f]
            title, sub = (f"{v:.0f}%" if v >= 1 else "under 1%" if v > 0.05 else "0%"), "chance never planted"
            centred(d, sd, x, y - 44, [(title, BIG, WHITE), (sub, SUB, GREY)], al)
            continue
        if name.startswith("orb_"):
            centred(d, sd, x, y - 18, [(title, TITLE, WHITE)], al)
            continue
        opt = L.get(name, {})
        if opt.get("center"):                              # a line of text under something, with no pointer
            centred(d, sd, x, y, [(t_, fnt, col) for t_, fnt, col in ((title, TITLE, WHITE), (sub, SUB, GREY)) if t_], al)
            continue
        side, lift = opt.get("side"), opt.get("lift", 0)
        wt = max(TITLE.getlength(title), SUB.getlength(sub))
        if (side == "r" and x + 44 + wt > W - 40) or (side == "l" and x - 44 - wt < 40):
            continue                                        # a label which must sit on one side of its point, but can't yet
        tag(d, sd, x, y, title, sub, al, side=side, lift=lift, pill=opt.get("pill", True))
    if kind == "world":
        tv = A["values"]["tree"][f]
        t_ = f / FPS
        if 51.6 <= t_ <= 60.0:
            al = min(1.0, (t_ - 51.6) / 0.4)
            msg = f"Tree {max(1, tv)} of 400" if t_ < 58.2 else "All 400 trees asked"
            sd.text((96, 64), msg, font=TITLE, fill=(0, 0, 0, int(220 * al)))
            d.text((96, 64), msg, font=TITLE, fill=WHITE + (int(255 * al),))
    # an honest note where the layout is drawn rather than mapped
    t_ = f / FPS
    note_on = (kind == "world" and t_ >= 8.6) or kind == "county"
    if note_on:                                             # on a dark pill, so it reads over the forest too
        msg = "Real values, illustrated layout"
        nx = W - 96 - SUB.getlength(msg)
        d.rounded_rectangle((nx - 14, 58, W - 82, 98), radius=20, fill=(0, 0, 0, 150))
        d.text((nx, 64), msg, font=SUB, fill=GREY + (220,))
    if shadow.getbbox():
        shadow = shadow.filter(ImageFilter.GaussianBlur(5))
        fr.paste(shadow, (0, 0), shadow)
    fr.paste(lay, (0, 0), lay)


# ---------------------------------------------------------------- the end card (as v1)
def end_card():
    im = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(im)
    s, g, x0, y0 = 46, 12, W / 2 - 3 * 46 / 2 - 12, 300
    for i in range(3):
        for j in range(3):
            x, y = x0 + j * (s + g), y0 + i * (s + g)
            if (i, j) == (1, 1):
                d.rounded_rectangle((x + 6, y + 6, x + s - 6, y + s - 6), radius=8, outline=(0, 113, 227), width=4)
            else:
                d.rounded_rectangle((x, y, x + s, y + s), radius=11, fill=(245, 245, 247))
    for text, f, col, y in (("Unsown", font(96, "Semibold"), (245, 245, 247), 500),
                            ("Seeing the fields that never got planted.", font(40, "Medium"), (161, 161, 166), 625),
                            ("unsown-arbiter.hinzwilliam52.workers.dev", font(36, "Medium"), (41, 151, 255), 712),
                            ("Built for Arbiter Hacks V1", font(28, "Medium"), (134, 134, 139), 800),
                            ("NISAR data courtesy of NASA/JPL-Caltech and ISRO", font(22, "Regular"), (99, 99, 102), 940)):
        d.text(((W - f.getlength(text)) / 2, y), text, font=f, fill=col)
    return im


CARD = end_card()


# ---------------------------------------------------------------- one frame of v2 at time T
def base(T):
    for sgm in segs:
        if sgm["a"] <= T < sgm["b"] or sgm is segs[-1]:
            break
    u = T - sgm["a"]
    if sgm["kind"] == "v1":
        return v1_frame(v1(sgm["src"] + min(u, sgm["len"] - 1 / FPS))), sgm
    if sgm["kind"] in ("world", "county"):
        f = int(round(u * FPS))
        fr = film_frame(sgm["kind"], f)
        if "--no-labels" not in flags:
            draw_labels(fr, sgm["kind"], f)
        fr.paste(shade, (0, H - 240), shade)
        return fr, sgm
    return CARD.copy(), sgm


def compose(T):
    fr, sgm = base(T)
    # joins: the opening dissolves into the film; the film's two parts and the screen footage meet through black
    if abs(T - S_W["a"]) < 0.45:
        k = (T - (S_W["a"] - 0.45)) / 0.9
        other, _ = base(S_W["a"] - 0.02) if T >= S_W["a"] else base(S_W["a"] + 0.02)
        a_, b_ = (other, fr) if T >= S_W["a"] else (fr, other)
        fr = Image.blend(a_, b_, max(0.0, min(1.0, k)))
    for join in (S_C6["a"], S_C["a"]):
        if abs(T - join) < 0.3:
            fr = Image.blend(Image.new("RGB", (W, H)), fr, min(1.0, abs(T - join) / 0.3))
    if S_H["a"] <= T < S_H["a"] + 0.7:                     # into the end card
        last, _ = base(S_H["a"] - 0.02)
        fr = Image.blend(last, CARD, (T - S_H["a"]) / 0.7)
    if T < 0.5:
        fr = Image.blend(Image.new("RGB", (W, H)), fr, T / 0.5)
    if "--no-captions" not in flags:
        draw_caption(fr, T)
    return fr


if __name__ == "__main__":
    end = min(TOTAL, UNTIL) if UNTIL else TOTAL
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-vf", "setparams=range=tv:color_primaries=bt709:color_trc=iec61966-2-1:colorspace=bt709",
           "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(OUT)]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(round(end * FPS))
    for k in range(n):
        enc.stdin.write(compose(k / FPS).tobytes())
        if k % 300 == 0:
            print(f"  {k / FPS:6.1f} s", flush=True)
    enc.stdin.close()
    enc.wait()
    print("wrote", OUT, f"{n / FPS:.1f} s, {OUT.stat().st_size / 1e6:.1f} MB")
