"""Step 73: the "Why radar" scene's live loops. While the reader holds on one of the four views (c = 0, 1, 2, 3), the page
plays a short loop of that view instead of a still: the corn leaning in gusts with its leaves bobbing, the rain falling,
the cloud churning, rings spreading on the puddles and, on the satellite views, the waves travelling down their beams.
Every motion is periodic over the loop and zero at its start (scripts/radar_scene/state.py), so frame 0 is the view's
scroll frame and the loop wraps without a seam.

Renders models/radar/loops/h<view>/f000.png ... (4 s at 24 frames a second) from models/radar/radar_scene.blend (step 70).
Frames already on disk are kept; --force renders them again. Step 74 makes the videos.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 \\
        -P scripts/73_radar_loops.py -- [--size 1280 720] [--spp 48] [--views 0,1,2,3] [--frames 0,24] [--force]
"""
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "radar_scene"))

import bpy  # noqa: E402

import common  # noqa: E402
import state  # noqa: E402

ROOT = HERE.parent
OUT = ROOT / "models/radar/loops"
FPS = 24
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, n, default):
    if name in argv:
        i = argv.index(name)
        return [argv[i + 1 + k] for k in range(n)]
    return default


W, H = (int(x) for x in arg("--size", 2, ["1280", "720"]))
SPP = int(arg("--spp", 1, ["48"])[0])
views = [int(x) for x in arg("--views", 1, ["0,1,2,3"])[0].split(",")]
only = [int(x) for x in arg("--frames", 1, [""])[0].split(",") if x != ""]
force = "--force" in argv
N = int(round(state.LOOP_T * FPS))

bpy.ops.wm.open_mainfile(filepath=str(ROOT / "models/radar/radar_scene.blend"))
common.gpu()
sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_depth = "8"
sc.render.use_persistent_data = True
sc.cycles.samples = SPP
sc.cycles.seed = 7
t0 = time.time()
for h in views:
    d = OUT / f"h{h}"
    d.mkdir(parents=True, exist_ok=True)
    for f in range(N):
        if (only and f not in only) or ((d / f"f{f:03d}.png").exists() and not force):
            continue
        state.set_state(float(h), f / FPS)
        sc.render.filepath = str(d / f"f{f:03d}.png")
        t1 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"LOOP {h} {f:03d} {time.time() - t1:.1f}s total {time.time() - t0:.0f}s", flush=True)
state.set_state(0.0, 0.0)
print("DONE", f"{time.time() - t0:.0f}s", flush=True)
