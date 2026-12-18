"""Step 87: the Arbiter Hacks demo video (~/SI/arbiter/demo.mp4): record.mjs's footage, resampled to 30 fps, set in a frame with captions underneath, plus an end card.
Captions are timed from the scene markers and use only what the site itself says. No sound.
    node scripts/86_demo_record.mjs && python3 scripts/87_demo_assemble.py [out.mp4]
"""
import bisect
import json
import pathlib
import subprocess
import sys

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = pathlib.Path(__file__).resolve().parents[1] / "data/interim/arbiter_video"     # step 86's footage
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path.home() / "SI/arbiter/demo.mp4"
OUT.parent.mkdir(parents=True, exist_ok=True)
FPS, W, H = 30, 1920, 1080
FW, FH, FX, FY = 1728, 972, 96, 16          # the footage, 90% size, rounded, with the caption band under it (y 988-1080)
BAND = (FY + FH, H)
frames = json.loads((HERE / "frames.json").read_text())
marks = {m["name"]: m["t"] for m in json.loads((HERE / "markers.json").read_text())}
T0 = frames[0][0]
ts = [t - T0 for t, _ in frames]
M = {k: v - T0 for k, v in marks.items()}


def font(size, weight="Semibold"):
    for path in ("/System/Library/Fonts/SFNS.ttf", "/System/Library/Fonts/HelveticaNeue.ttc"):
        try:
            f = ImageFont.truetype(path, size)
            try:
                f.set_variation_by_name(weight)
            except Exception:
                pass
            return f
        except OSError:
            continue
    return ImageFont.load_default()


CAP = font(31, "Medium")
# (from marker, offset, to marker, offset, text): every fact is on the site
CAPTIONS = [
    ("landing", 0.6, "landing", 8.4, "Unsown estimates how much farmland was too wet to plant, using radar from NASA and ISRO’s new NISAR satellite."),
    # the flight scrolls linearly over 27 s; the site's own captions change at .34, .57 and .82 of it (9.2, 15.4, 22.1 s)
    ("flyover", 0.0, "flyover", 8.9, "Scroll to fly in: real NISAR radar over 12 counties in North and South Dakota, 2026."),
    ("flyover", 8.9, "flyover", 15.1, "Dickey County, ND. Green: crops on Jul 22. Deep blue: ground still soaked on May 23, where no crop grew."),
    ("flyover", 15.1, "flyover", 21.8, "Each field rises by the chance it was never planted, from a model which never saw this county’s answers."),
    ("flyover", 21.8, "back", 0.2, "Farmers reported 12.8% of Dickey County’s corn and soybean acres unplanted. The radar model estimated 8.4%."),
    ("back", 0.2, "demo", 0.4, "Try the live demo."),
    ("demo", 0.4, "demo", 6.6, "The live demo runs in your browser, on the real fields of 12 counties."),
    ("demo", 6.6, "demo", 13.8, "Flag a field when its July radar echo is well below its neighbors’. Change the threshold: every chart redraws."),
    ("demo", 13.8, "counties", 0.2, "Starting points: a flood year with 50% unplanted, or Dickey County’s own fields."),
    ("counties", 0.4, "built", 0.2, "Every one of 97 counties, field by field. Here: Sargent County, North Dakota."),
    ("built", 0.4, "stack", 0.2, "How it’s built: NISAR makes the estimate. Other data teach it, check it and test it."),
    ("stack", 0.2, "stack", 14.5, "The pipeline on one real 10 km square: 18 radar passes, field outlines, each field against its neighbors, photo examples."),
    ("stack", 14.5, "check", 0.2, "400 decision trees (XGBoost) give each field a chance. The chances add up to one number per county."),
    ("check", 0.4, "tools", 0.2, "Checked on counties it never saw: a correlation of 0.90 on the first 12 counties, 0.77 across 97."),
    ("tools", 0.2, "next", 0.2, "Built with Python, XGBoost, NASA Earthdata, Blender, Three.js, MapLibre and Cloudflare Workers."),
    ("next", 0.2, "end", 0.6, "What’s next: FSA’s final numbers in January 2027, more NISAR seasons, and running it during the season."),
]
START = M["landing"] + 0.5
END = M["end"] + 0.6
CARD, FADE = 5.0, 0.7


def caption_img(text):
    """The caption as an RGBA strip for the band: one or two centred lines."""
    words, lines, cur = text.split(), [], ""
    for w_ in words:
        t = (cur + " " + w_).strip()
        if CAP.getlength(t) > 1640 and cur:
            lines.append(cur); cur = w_
        else:
            cur = t
    lines.append(cur)
    im = Image.new("RGBA", (W, BAND[1] - BAND[0]), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    lh = 38
    y = (im.height - lh * len(lines)) / 2 - 2
    for ln in lines:
        d.text(((W - CAP.getlength(ln)) / 2, y), ln, font=CAP, fill=(245, 245, 247, 255))
        y += lh
    return im


caps = [(M[a] + oa, M[b] + ob, caption_img(t)) for a, oa, b, ob, t in CAPTIONS]
mask = Image.new("L", (FW, FH), 0)
ImageDraw.Draw(mask).rounded_rectangle((0, 0, FW - 1, FH - 1), radius=22, fill=255)
edge = Image.new("RGBA", (FW + 2, FH + 2), (0, 0, 0, 0))
ImageDraw.Draw(edge).rounded_rectangle((0, 0, FW + 1, FH + 1), radius=23, outline=(255, 255, 255, 34), width=1)


def end_card():
    im = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(im)
    # the site's mark: eight squares around an outlined centre one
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
                            ("NISAR data courtesy of NASA/JPL-Caltech and ISRO", font(22, "Regular"), (99, 99, 102), 980)):
        d.text(((W - f.getlength(text)) / 2, y), text, font=f, fill=col)
    return im


CARD_IM = end_card()
ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
cmd = [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
       "-vf", "setparams=range=tv:color_primaries=bt709:color_trc=iec61966-2-1:colorspace=bt709",
       "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(OUT)]
enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
cache = {}
n_out = int(round((END - START + FADE + CARD) * FPS))
for k in range(n_out):
    T = START + k / FPS
    if T <= END + FADE:
        i = max(0, bisect.bisect_right(ts, min(T, END)) - 1)
        if i not in cache:
            cache.clear()
            cache[i] = Image.open(HERE / "frames" / frames[i][1]).convert("RGB").resize((FW, FH), Image.LANCZOS)
        fr = Image.new("RGB", (W, H), (0, 0, 0))
        fr.paste(cache[i], (FX, FY), mask)
        fr.paste(edge, (FX - 1, FY - 1), edge)
        for a, b, im in caps:
            if a - 0.3 <= T <= b + 0.3:
                al = min(1, (T - (a - 0.3)) / 0.3, ((b + 0.3) - T) / 0.3)
                if al > 0:
                    layer = im.copy()
                    layer.putalpha(layer.getchannel("A").point(lambda v: int(v * al)))
                    fr.paste(layer, (0, BAND[0]), layer)
        if T < START + 0.5:                                            # fade in from black
            fr = Image.blend(Image.new("RGB", (W, H)), fr, (T - START) / 0.5)
        if T > END:                                                    # into the end card
            fr = Image.blend(fr, CARD_IM, min(1, (T - END) / FADE))
    else:
        fr = CARD_IM
    enc.stdin.write(fr.tobytes())
enc.stdin.close()
enc.wait()
print("wrote", OUT, f"{n_out / FPS:.1f} s, {OUT.stat().st_size / 1e6:.1f} MB")
