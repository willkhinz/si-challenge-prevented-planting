"""The layer stack on the How it's built page (site_arbiter/built.html, "Pipeline"): one real 10 km square of Sargent
County, ND, built up one pipeline step at a time as the reader scrolls. Blender 5.2, Cycles on the Mac's GPU.

  state 0-1  the 18 NISAR passes arrive one by one, Mar 12 at the bottom to Oct 14 on top (a flip-book of the season)
  state 1-2  the USDA field outlines land on the deck
  state 2-3  each field against its neighbors (July leaf echo minus the square's median field)
  state 3-4  the Sentinel-2 photo of Jun 30 with the examples of "unplanted"
  state 4-5  the chance each field was never planted, from the model which never saw Sargent County
  state 5-6  the stack settles into one block and the camera looks down on the answer
The pictures on the layers are scripts/83_built_stack_layers.py's (data/interim/built). Frames are rendered evenly over
states 0-6; js/built.js maps the scroll onto them. Also writes, for every frame, where each layer's name goes (tags.json).

  Blender -b --factory-startup --python-exit-code 1 -P scripts/built_scene/stack.py -- [--n 109] [--w 1080 --h 1000]
          [--samples 32] [--only 0,40,108] [--out DIR]
"""
import json
import math
import pathlib
import sys

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "radar_scene"))
import common  # noqa: E402

ROOT = HERE.parents[1]
TEX = ROOT / "data/interim/built"
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opt = {argv[i].lstrip("-"): argv[i + 1] for i in range(0, len(argv) - 1, 2)}
N = int(opt.get("n", 109))
W, H = int(opt.get("w", 1080)), int(opt.get("h", 1000))
SAMPLES = int(opt.get("samples", 32))
ONLY = [int(x) for x in opt["only"].split(",")] if "only" in opt else None
OUT = pathlib.Path(opt.get("out", TEX / "frames"))
OUT.mkdir(parents=True, exist_ok=True)
STATES = 6.0

common.reset()
sc = common.cycles(samples=SAMPLES, w=W, h=H)
sc.view_settings.view_transform = "Standard"          # the layers' colours are the site's own: no tone curve
sc.view_settings.look = "None"
sc.render.image_settings.color_depth = "8"
sc.cycles.max_bounces = 4

# ---------- the world: black, like the page; two soft lights for the edges and a little sheen ----------
w = bpy.data.worlds.new("world")
sc.world = w
bg = w.node_tree.nodes.get("Background") or w.node_tree.nodes.new("ShaderNodeBackground")
bg.inputs["Color"].default_value = (0, 0, 0, 1)
bg.inputs["Strength"].default_value = 0.0


def area(name, loc, size, energy, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.size = size
    ld.energy = energy
    ld.color = color
    ob = bpy.data.objects.new(name, ld)
    sc.collection.objects.link(ob)
    ob.location = loc
    d = Vector((0, 0, 0.6)) - Vector(loc)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return ob


area("key", (-3.0, -4.0, 6.0), 5.0, 900)
area("rim", (3.5, 5.0, 2.5), 4.0, 500, (0.85, 0.92, 1.0))


# ---------- materials ----------
def top_mat(name, img, interp="Linear"):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    Nn, L = nt.nodes, nt.links
    for n in list(Nn):
        Nn.remove(n)
    out = Nn.new("ShaderNodeOutputMaterial")
    tx = Nn.new("ShaderNodeTexImage")
    tx.image = bpy.data.images.load(str(img), check_existing=True)
    tx.interpolation = interp
    tx.extension = "EXTEND"
    em = Nn.new("ShaderNodeEmission")
    pr = Nn.new("ShaderNodeBsdfPrincipled")
    pr.inputs["Roughness"].default_value = 0.42
    mx = Nn.new("ShaderNodeMixShader")
    mx.inputs["Fac"].default_value = 0.2                 # mostly the picture's own colour, a little light on top
    tr = Nn.new("ShaderNodeBsdfTransparent")
    fade = Nn.new("ShaderNodeMixShader")
    L.new(tx.outputs["Color"], em.inputs["Color"])
    L.new(tx.outputs["Color"], pr.inputs["Base Color"])
    L.new(em.outputs[0], mx.inputs[1])
    L.new(pr.outputs[0], mx.inputs[2])
    L.new(tr.outputs[0], fade.inputs[1])
    L.new(mx.outputs[0], fade.inputs[2])
    L.new(fade.outputs[0], out.inputs["Surface"])
    m.blend_method = "HASHED" if hasattr(m, "blend_method") else None
    return m, em, fade


def edge_mat(name):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    Nn, L = nt.nodes, nt.links
    for n in list(Nn):
        Nn.remove(n)
    out = Nn.new("ShaderNodeOutputMaterial")
    pr = Nn.new("ShaderNodeBsdfPrincipled")
    pr.inputs["Base Color"].default_value = (0.055, 0.055, 0.06, 1)
    pr.inputs["Roughness"].default_value = 0.28
    tr = Nn.new("ShaderNodeBsdfTransparent")
    fade = Nn.new("ShaderNodeMixShader")
    L.new(tr.outputs[0], fade.inputs[1])
    L.new(pr.outputs[0], fade.inputs[2])
    L.new(fade.outputs[0], out.inputs["Surface"])
    return m, fade


# ---------- the layers: a 2 x 2 slab (10 km), the picture on top ----------
def slab(name, img, thick, interp="Linear"):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * 2.0, v.co.y * 2.0, (v.co.z + 0.5) * thick - thick))   # top face at z = 0
    uv = bm.loops.layers.uv.new("UV")
    for f in bm.faces:
        top = f.normal.z > 0.5
        f.material_index = 0 if top else 1
        for lp in f.loops:
            lp[uv].uv = ((lp.vert.co.x + 1) / 2, (lp.vert.co.y + 1) / 2) if top else (0, 0)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    mt, em, f1 = top_mat(name + "_top", img, interp)
    me_, f2 = edge_mat(name + "_edge")
    me.materials.append(mt)
    me.materials.append(me_)
    bv = ob.modifiers.new("bevel", "BEVEL")
    bv.width = min(0.004, thick * 0.3)
    bv.segments = 2
    bv.limit_method = "ANGLE"
    bv.material = 1                                # the rounded edges are edge, not picture
    return {"ob": ob, "em": em, "fade": [f1, f2]}


DATES = ["Mar 12", "Mar 24", "Apr 5", "Apr 17", "Apr 29", "May 11", "May 23", "Jun 4", "Jun 16", "Jun 28", "Jul 10", "Jul 22",
         "Aug 15", "Aug 27", "Sep 8", "Sep 20", "Oct 2", "Oct 14"]
SHEET, DZ = 0.006, 0.0185                          # radar sheets and their spacing: the deck is about 0.33 tall
sheets = [slab(f"radar_{i:02d}", TEX / f"radar_{i:02d}.png", SHEET) for i in range(18)]
DECK = 18 * DZ
LAYERS = [("fields", "Field outlines", "USDA field boundaries"),
          ("nbr", "Against the neighbors", "July leaf echo, this square"),
          ("labels", "Photo examples", "Sentinel-2, Jun 30"),
          ("chance", "Chance never planted", "model which never saw Sargent")]
GAP = 0.30
layers = [slab(k, TEX / f"{k}.png", 0.022) for k, _, _ in LAYERS]


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def out_cubic(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def setv(s, alpha, dim):
    for f in s["fade"]:
        f.inputs["Fac"].default_value = alpha
    s["em"].inputs["Strength"].default_value = dim
    s["ob"].hide_render = alpha <= 0.001


cam_d = bpy.data.cameras.new("cam")
cam_d.lens = 70
cam_d.sensor_width = 36
cam = bpy.data.objects.new("cam", cam_d)
sc.collection.objects.link(cam)
sc.camera = cam


def lerp(a, b, t):
    return a + (b - a) * t


def apply(s):
    """Put every layer and the camera where state s (0-6) has them; returns the height of the top of the stack."""
    settle = ease(s - 5.0)                         # 5-6: the stack closes up
    # the deck: sheet i arrives over its own short stretch of states 0-1, falling a little and fading in
    for i, sh in enumerate(sheets):
        a = out_cubic((s - i / 18 * 0.94 + 0.1) / 0.1)   # the first pass is there from the start
        z = i * DZ * lerp(1, 0.55, settle) + (1 - a) * 0.45
        sh["ob"].location = (0, 0, z)
        newest = min(17, int(s * 18 / 0.94)) if s < 1 else 17
        setv(sh, a, 1.0 if (s < 1 and i == newest) or (s >= 1 and i == 17 and s < 1.2) else 0.78)
    deck = DECK * lerp(1, 0.55, settle)
    top = deck
    for k, ly in enumerate(layers):
        a = out_cubic((s - (k + 1)) / 0.85)        # layer k lands over states k+1 .. k+1.85
        zt = deck + GAP * lerp(1, 0.12, settle) * (k + 1)
        z = zt + (1 - a) * 0.7
        ly["ob"].location = (0, 0, z)
        cur = (k + 1) <= s < (k + 2) or (k == 3 and s >= 4)
        setv(ly, a, 1.0 if cur else 0.72)
        if a > 0:
            top = max(top, zt)
    # the camera: three-quarter view which pulls back as the stack grows, then looks down on the answer at the end
    h = top
    az = math.radians(lerp(-38, -30, min(1, s / 5)) + 8 * settle)
    el = math.radians(lerp(lerp(29, 32, min(1, s / 5)), 58, settle))
    dist = lerp(lerp(5.5, 8.2, ease(s / 4.6)), 6.9, settle)
    tgt = Vector((0, 0, lerp(h * 0.5, h * 0.62, settle) - 0.02))
    pos = tgt + dist * Vector((math.sin(az) * math.cos(el) * -1, -math.cos(az) * math.cos(el), math.sin(el)))
    cam.location = pos
    cam.rotation_euler = (tgt - pos).to_track_quat("-Z", "Y").to_euler()
    return top


def tag_pos(ob, z):
    """Screen point (pixels) beside the layer's right-hand corner, at the layer's own height."""
    bpy.context.view_layer.update()
    best = None
    for x, y in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
        p = world_to_camera_view(sc, cam, Vector((x * 2.0 / 2 * 1.0, y * 1.0, z)))
        if best is None or p.x > best.x:
            best = p
    return [round(best.x * W + 14, 1), round((1 - best.y) * H, 1)]


frames = range(N) if ONLY is None else ONLY
tags = {"n": N, "w": W, "h": H, "f": "f#.webp", "steps": 5, "states": STATES,
        "layers": [{"name": "NISAR leaf echo", "sub": "18 passes, Mar 12 – Oct 14", "at": [], "d": []}] +
                  [{"name": n, "sub": sub, "at": []} for _, n, sub in LAYERS]}
for k in range(N):
    s = k / (N - 1) * STATES
    apply(s)
    deck_top = sheets[-1]["ob"].location.z
    newest = min(17, int(s * 18 / 0.94)) if s < 1 else 17
    vis0 = 1 if s < 5.2 else 0
    tags["layers"][0]["at"].append(tag_pos(sheets[newest]["ob"], sheets[newest]["ob"].location.z) + [vis0])
    tags["layers"][0]["d"].append(DATES[newest] if s < 1 else "")
    for j, ly in enumerate(layers):
        a = out_cubic((s - (j + 1)) / 0.85)
        vis = 1 if a > 0.5 and (s < 5.2 or j == 3) else 0
        tags["layers"][j + 1]["at"].append(tag_pos(ly["ob"], ly["ob"].location.z) + [vis])
    if k in frames:
        sc.render.filepath = str(OUT / f"f{k:03d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"frame {k:3d}  state {s:4.2f}", flush=True)
(OUT / "tags.json").write_text(json.dumps(tags, separators=(",", ":")))
print("done:", len(list(frames)), "frames ->", OUT)
