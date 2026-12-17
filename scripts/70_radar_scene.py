"""Step 70: builds the photoreal "Why radar" scene for the story page in Blender (Cycles) and saves it to
models/radar/radar_scene.blend; with --preview it also renders the four views (c = 0, 1, 2, 3) to models/radar/preview/.

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python-exit-code 1 \\
        -P scripts/70_radar_scene.py -- --preview 960 540 64

The scene and its materials: scripts/radar_scene/ (build.py, corn.py, mats.py, state.py, common.py). Textures and sky:
Poly Haven, CC0 (models/radar/ph/CREDITS.md). Step 71 renders the scroll frames from the saved scene, step 72 makes
them web frames; steps 73 and 74 render and encode the loops the page plays while the reader holds on a view."""
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "radar_scene"))

import bpy  # noqa: E402

import build  # noqa: E402
import state  # noqa: E402

ROOT = HERE.parent
OUT = ROOT / "models/radar"
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

t0 = time.time()
info = build.build()
print("BUILT", info, f"{time.time() - t0:.1f}s", flush=True)
for n in state.NAMES:
    print("END", n, tuple(round(v, 3) for v in bpy.data.objects[f"beam_{n}"]["end"]))
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "radar_scene.blend"))

if "--preview" in argv:
    i = argv.index("--preview")
    w, h, spp = int(argv[i + 1]), int(argv[i + 2]), int(argv[i + 3])
    only = [float(x) for x in argv[i + 4].split(",")] if len(argv) > i + 4 and not argv[i + 4].startswith("--") else [0, 1, 2, 3]
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.cycles.samples = spp
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 92
    (OUT / "preview").mkdir(parents=True, exist_ok=True)
    for c in only:
        state.set_state(c)
        sc.render.filepath = str(OUT / "preview" / f"c{c:.2f}.jpg")
        t1 = time.time()
        bpy.ops.render.render(write_still=True)
        print("RENDER", c, f"{time.time() - t1:.1f}s", state.project(c), flush=True)
