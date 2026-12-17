"""Step 71: renders the scroll frames of the "Why radar" scene from models/radar/radar_scene.blend (step 70): 73 frames,
c = 0, 1/24, ..., 3 (24 per step of the story), each a pure function of c (scripts/radar_scene/state.py), into
models/radar/frames/f000.png ..., and the label points for every frame into models/radar/frames/anchors.json. The four
key views (c = 0, 1, 2, 3) get more samples, since the page holds on them. Frames already on disk are kept (so a stopped
run can resume); --force renders them all again.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 \\
        -P scripts/71_radar_frames.py -- [--size 1600 900] [--spp 96 160] [--only 0,24] [--force]

Step 72 turns them into the web frames."""
import json
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "radar_scene"))

import bpy  # noqa: E402

import common  # noqa: E402
import state  # noqa: E402

ROOT = HERE.parent
FR = ROOT / "models/radar/frames"
N, PER = 73, 24
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, n, default):
    if name in argv:
        i = argv.index(name)
        return [argv[i + 1 + k] for k in range(n)]
    return default


W, H = (int(x) for x in arg("--size", 2, ["1600", "900"]))
SPP, SPP_KEY = (int(x) for x in arg("--spp", 2, ["96", "160"]))
only = [int(x) for x in arg("--only", 1, [""])[0].split(",") if x != ""]
force = "--force" in argv

bpy.ops.wm.open_mainfile(filepath=str(ROOT / "models/radar/radar_scene.blend"))
common.gpu()
sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_depth = "8"
sc.cycles.seed = 7
FR.mkdir(parents=True, exist_ok=True)
anchors = {}
t0 = time.time()
for j in range(N):
    c = j / PER
    state.set_state(c)
    anchors[j] = state.project(c)
    f = FR / f"f{j:03d}.png"
    if (only and j not in only) or (f.exists() and not force):
        continue
    sc.cycles.samples = SPP_KEY if j % PER == 0 else SPP
    sc.render.filepath = str(f)
    t1 = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"FRAME {j:03d} c={c:.3f} {time.time() - t1:.1f}s total {time.time() - t0:.0f}s", flush=True)
(FR / "anchors.json").write_text(json.dumps({"n": N, "per": PER, "w": W, "h": H, "shift_x": state.SHIFT_X,
                                             "frames": [anchors[j] for j in range(N)]}, separators=(",", ":")))
print("DONE", f"{time.time() - t0:.0f}s", flush=True)
