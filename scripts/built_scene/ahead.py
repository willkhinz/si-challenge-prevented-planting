"""What comes next, on the How it's built page (site_arbiter/built.html): the road from the 2026 season into the next one.
Blender 5.2, Cycles on the Mac's GPU. One still, plus where each date's label goes (ahead.json).

A road of days from Mar 1, 2026 to the end of the 2027 season. Every NISAR pass of 2026 (the 18 the project used, Mar 12 to
Oct 14) stands on it as a blue post; the 2027 season's passes, every 12 days as NISAR flies, are dim posts further on. The
dates are the ones the site already gives: the signal by Jun 29, an estimate possible around Jul 20, the spring NISAR files
produced only on Aug 10 (that wait is the purple stretch), FSA's first count on Aug 12, FSA's final 2026 numbers in January
2027 and USDA's 2026 crop map in early 2027. The months between seasons are drawn shorter (the page says so).

  Blender -b --factory-startup --python-exit-code 1 -P scripts/built_scene/ahead.py -- [--w 1800 --h 900] [--samples 64]
"""
import datetime as dt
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
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opt = {argv[i].lstrip("-"): argv[i + 1] for i in range(0, len(argv) - 1, 2)}
W, H = int(opt.get("w", 1800)), int(opt.get("h", 820))
OUT = pathlib.Path(opt.get("out", ROOT / "data/interim/built"))
OUT.mkdir(parents=True, exist_ok=True)

common.reset()
sc = common.cycles(samples=int(opt.get("samples", 64)), w=W, h=H)
sc.view_settings.view_transform = "Standard"
sc.view_settings.look = "None"
sc.render.image_settings.color_depth = "8"
w = bpy.data.worlds.new("world")
sc.world = w
bgn = w.node_tree.nodes.get("Background")
bgn.inputs["Color"].default_value = (0, 0, 0, 1)
bgn.inputs["Strength"].default_value = 0

D = dt.date
S1, S1E, S2, END = D(2026, 3, 1), D(2026, 11, 1), D(2027, 3, 1), D(2027, 11, 1)
OFF = 0.3                                                  # the months between seasons, drawn shorter


def units(d):
    if d < S1E:
        return (d - S1).days
    if d < S2:
        return (S1E - S1).days + OFF * (d - S1E).days
    return (S1E - S1).days + OFF * (S2 - S1E).days + (d - S2).days


U_END = units(END)
# the road's centre line: knots at dates, Catmull-Rom between them (x right, y away from the camera)
KN = [(D(2026, 3, 1), (-4.6, 1.9)), (D(2026, 4, 15), (-3.6, 3.3)), (D(2026, 6, 1), (-1.6, 4.3)), (D(2026, 7, 15), (1.3, 4.7)),
      (D(2026, 8, 25), (3.9, 5.3)), (D(2026, 10, 10), (5.4, 7.3)), (D(2027, 1, 15), (5.3, 10.6)), (D(2027, 4, 15), (3.0, 14.5)),
      (D(2027, 7, 1), (0.2, 19.5)), (D(2027, 11, 1), (-2.6, 26.0))]
KU = [units(d) for d, _ in KN]
KP = [Vector((x, y, 0)) for _, (x, y) in KN]


def at(u):
    u = min(max(u, 0), U_END)
    i = max(0, min(len(KU) - 2, next((k for k in range(len(KU) - 1) if KU[k + 1] >= u), len(KU) - 2)))
    t = (u - KU[i]) / (KU[i + 1] - KU[i])
    p0, p1, p2, p3 = KP[max(i - 1, 0)], KP[i], KP[i + 1], KP[min(i + 2, len(KP) - 1)]
    t2, t3 = t * t, t * t * t
    return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)


def tangent(u):
    a, b = at(u - 0.5), at(u + 0.5)
    return (b - a).normalized()


def side(u):
    t = tangent(u)
    return Vector((t.y, -t.x, 0))


# ---------- materials: emission and a little sheen; everything fades into the dark with distance ----------
def mat(name, color, strength=1.0, rough=0.4, base=None, fade=(14, 30)):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    N_, L = nt.nodes, nt.links
    for n in list(N_):
        N_.remove(n)
    out = N_.new("ShaderNodeOutputMaterial")
    em = N_.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1)
    em.inputs["Strength"].default_value = strength
    pr = N_.new("ShaderNodeBsdfPrincipled")
    pr.inputs["Base Color"].default_value = (*(base or color), 1)
    pr.inputs["Roughness"].default_value = rough
    add = N_.new("ShaderNodeAddShader")
    L.new(em.outputs[0], add.inputs[0])
    L.new(pr.outputs[0], add.inputs[1])
    cd = N_.new("ShaderNodeCameraData")
    mr = N_.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = fade
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 0.0, 0.92
    blk = N_.new("ShaderNodeEmission")
    blk.inputs["Color"].default_value = (0, 0, 0, 1)
    mx = N_.new("ShaderNodeMixShader")
    L.new(cd.outputs["View Distance"], mr.inputs["Value"])
    L.new(mr.outputs[0], mx.inputs["Fac"])
    L.new(add.outputs[0], mx.inputs[1])
    L.new(blk.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], out.inputs["Surface"])
    return m


def srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


M_ROAD = mat("road", srgb("#101012"), 0.0, 0.32, base=srgb("#141416"))
M_EDGE = mat("edge", srgb("#48484a"), 0.9, 0.5)
M_TICK = mat("tick", srgb("#3a3a3c"), 0.8, 0.5)
M_YEAR = mat("year", srgb("#86868b"), 1.0, 0.5)
M_POST = mat("post", srgb("#0a84ff"), 2.6, 0.4)
M_POSTB = mat("postb", srgb("#64d2ff"), 3.2, 0.4)
M_NEXT = mat("next", srgb("#8e8e93"), 1.1, 0.5, fade=(16, 40))
M_WAIT = mat("wait", srgb("#bf5af2"), 0.85, 0.7, base=srgb("#2a1236"))
M_MARK = mat("mark", srgb("#f5f5f7"), 2.2, 0.4)


def strip(name, u0, u1, off0, off1, z, m, step=0.6):
    """A flat band along the road between days u0 and u1, from off0 to off1 across it (road half-width = 1)."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    n = max(2, int((u1 - u0) / step) + 1)
    prev = None
    for i in range(n):
        u = u0 + (u1 - u0) * i / (n - 1)
        c, s = at(u), side(u)
        a = bm.verts.new(c + s * off0 * HALF + Vector((0, 0, z)))
        b = bm.verts.new(c + s * off1 * HALF + Vector((0, 0, z)))
        if prev:
            bm.faces.new((prev[0], prev[1], b, a))
        prev = (a, b)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    me.materials.append(m)
    return ob


def box(name, c, sx, sy, sz, m, rot=0.0):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    ob.location = c
    ob.scale = (sx, sy, sz)
    ob.rotation_euler = (0, 0, rot)
    me.materials.append(m)
    return ob


HALF = 0.34
strip("road", 0, U_END, -1, 1, 0, M_ROAD, step=0.5)
strip("edgeL", 0, U_END, -1.0, -0.94, 0.002, M_EDGE, step=0.5)
strip("edgeR", 0, U_END, 0.94, 1.0, 0.002, M_EDGE, step=0.5)
# months: a faint line across the road at each first of the month; the new year brighter
d = D(2026, 3, 1)
while d <= END:
    u = units(d)
    strip(f"m{d}", u - 0.35 if d.month != 1 else u - 0.6, u + 0.35 if d.month != 1 else u + 0.6, -0.94, 0.94, 0.003,
          M_YEAR if d.month == 1 else M_TICK, step=0.35)
    d = D(d.year + (d.month == 12), d.month % 12 + 1, 1)
# the wait for the data in 2026: from when an estimate could have been made (Jul 20) to the spring files (Aug 10)
strip("wait", units(D(2026, 7, 20)), units(D(2026, 8, 10)), -0.62, 0.62, 0.004, M_WAIT, step=0.4)

PASSES = [D(2026, 3, 12) + dt.timedelta(days=12 * k) for k in range(12)] + \
         [D(2026, 8, 15) + dt.timedelta(days=12 * k) for k in range(6)]          # the 18 passes the project used
assert len(PASSES) == 18 and PASSES[11] == D(2026, 7, 22) and PASSES[-1] == D(2026, 10, 14)
NEXT = []
d = D(2026, 10, 14)
while d < END:
    d += dt.timedelta(days=12)
    if S2 <= d < D(2027, 10, 31):
        NEXT.append(d)
for i, p in enumerate(PASSES):
    c = at(units(p))
    t = tangent(units(p))
    box(f"pass{i}", c + side(units(p)) * 0.0 + Vector((0, 0, 0.21)), 0.045, 0.045, 0.42, M_POSTB if p == D(2026, 6, 28) else M_POST,
        math.atan2(t.y, t.x))
for i, p in enumerate(NEXT):
    c = at(units(p))
    t = tangent(units(p))
    box(f"next{i}", c + Vector((0, 0, 0.17)), 0.04, 0.04, 0.34, M_NEXT, math.atan2(t.y, t.x))
# the dates on the page: a small white bar across the road at each
# (label, line under it, date, where the label sits: "up" above the road, "up2" higher up, "dn" below the road)
EVENTS = [("Jun 29", "the signal is there", D(2026, 6, 29), "up"),
          ("Jul 20", "an estimate could be made", D(2026, 7, 20), "up2"),
          ("Aug 10 · Aug 12", "spring radar files out · FSA’s first count", D(2026, 8, 11), "dn"),
          ("Early 2027", "FSA’s final 2026 numbers, then USDA’s crop map", D(2027, 1, 15), "up"),
          ("2027", "the next season", D(2027, 6, 1), "up")]
for name, _, d, _ in EVENTS[:4]:
    u = units(d)
    strip("ev" + name, u - 0.5, u + 0.5, -1.15, 1.15, 0.006, M_MARK, step=0.5)

# ---------- camera ----------
cam_d = bpy.data.cameras.new("cam")
cam_d.lens = 30
cam_d.sensor_width = 36
cam = bpy.data.objects.new("cam", cam_d)
sc.collection.objects.link(cam)
sc.camera = cam
cam.location = Vector((-0.9, -5.2, 4.9))
tgt = Vector((0.2, 9.4, 0))
cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
bpy.context.view_layer.update()

# a soft light for the road's sheen and the posts' sides
ld = bpy.data.lights.new("key", "AREA")
ld.size, ld.energy = 8, 900
lo = bpy.data.objects.new("key", ld)
sc.collection.objects.link(lo)
lo.location = (-2, 2, 7)
lo.rotation_euler = (Vector((1, 7, 0)) - lo.location).to_track_quat("-Z", "Y").to_euler()


def px(p):
    v = world_to_camera_view(sc, cam, p)
    return [round(v.x * 100, 2), round((1 - v.y) * 100, 2)]


pins = []
for name, sub, d, where in EVENTS:
    u = units(d)
    # above the road: the top of a post's height; below it: just past the road's near edge (side() points at the camera)
    p = at(u) + side(u) * HALF * 1.3 if where == "dn" else at(u) + Vector((0, 0, 0.5 if d.year == 2026 else 0.4))
    pins.append({"t": name, "s": sub, "at": px(p), "w": where})
pins.append({"t": "Mar 12", "s": "the first of 2026’s 18 passes", "at": px(at(units(PASSES[0])) + Vector((0, 0, 0.5))), "w": "up2"})
sc.render.filepath = str(OUT / "ahead.png")
bpy.ops.render.render(write_still=True)
(OUT / "ahead.json").write_text(json.dumps({"w": W, "h": H, "pins": pins}, ensure_ascii=False, indent=1))
print("ahead:", OUT / "ahead.png", len(pins), "pins")
for p in pins:
    print("  ", p["t"], p["at"])
