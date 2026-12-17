"""Step 74: the web videos of the "Why radar" loops (step 73), into site_v2/assets/radar/:
- d/loop0.mp4 ... loop3.mp4: the whole view (1280 x 720), for wide screens;
- m/loop0.mp4 ...: its right 76% scaled to 800 wide, for phones (the same crop as the phone frames, step 72).

The videos are H.264 with no sound, 24 frames a second, 4 s each; js/radar.js plays the view's loop while the reader holds
on it. They are tagged sRGB: Chrome and Safari then show them exactly like the still frames (measured within 1 level out
of 255). Tagged BT.709, or untagged, both browsers on a Mac show the mid-tones about 9 levels brighter, which would flash
as the loop fades in over its still. Adds the videos' size and crop to frames.json.

    python3 scripts/74_radar_loops_web.py [--src DIR]     (system python3: it has imageio_ffmpeg, whose ffmpeg has libx264)
"""
import json
import pathlib
import subprocess
import sys

import imageio_ffmpeg

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = pathlib.Path(sys.argv[sys.argv.index("--src") + 1]) if "--src" in sys.argv else ROOT / "models/radar/loops"
OUT = ROOT / "site_v2/assets/radar"
FF = imageio_ffmpeg.get_ffmpeg_exe()
FPS, W, H, N = 24, 1280, 720, 96
COLOR = ("scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
         "setparams=range=tv:color_primaries=bt709:color_trc=iec61966-2-1:colorspace=bt709")
ENC = ["-c:v", "libx264", "-preset", "slow", "-movflags", "+faststart", "-an", "-g", "48"]

meta = json.loads((OUT / "frames.json").read_text())
x0 = int(round(meta["crop"][0] * W / 2) * 2)           # where the phone crop starts (even, for the encoder)
sizes = []
for h in range(4):
    frames = sorted((SRC / f"h{h}").glob("f*.png"))
    assert len(frames) == N, (h, len(frames))
    src = ["-framerate", str(FPS), "-i", str(SRC / f"h{h}" / "f%03d.png")]
    d, m = OUT / "d" / f"loop{h}.mp4", OUT / "m" / f"loop{h}.mp4"
    subprocess.run([FF, "-y", "-loglevel", "error", *src, "-vf", f"scale={W}:{H},{COLOR}", *ENC, "-crf", "25", str(d)],
                   check=True)
    subprocess.run([FF, "-y", "-loglevel", "error", *src, "-vf", f"scale={W}:{H},crop={W - x0}:{H}:{x0}:0,scale=800:-2,{COLOR}",
                    *ENC, "-crf", "26", str(m)], check=True)
    sizes.append((d.stat().st_size, m.stat().st_size))
meta["loops"] = {"n": 4, "fps": FPS, "seconds": N / FPS, "w": W, "h": H, "crop": x0 / W}
(OUT / "frames.json").write_text(json.dumps(meta, separators=(",", ":")))
print("loops: wide " + ", ".join(f"{a / 1e6:.1f} MB" for a, _ in sizes) + "; phone " + ", ".join(f"{b / 1e6:.1f} MB" for _, b in sizes))
