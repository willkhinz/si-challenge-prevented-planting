"""Shots B1-B5 of the demo video's film, as one continuous 60-second take (Blender 5.2, Cycles on the Mac's GPU).

  B1  0-8 s    One field, 18 passes: NISAR's 18 passes (real dates) land on the field "Likely never planted" (68 acres,
               Dickey County); each leaves a leaf-echo bead (green) and a soil-echo bead (blue) in two rows.
  B2  8-21 s   Against its neighbors: the camera pulls back over the neighbouring fields; their rows merge into the
               typical field nearby (cyan); the field's beads move to their real distance from it (dB). Then its 107
               inputs gather into an orb; the ones which compare it with its neighbors (cyan) are 70% of what the model
               learned (sizes from the real gain shares).
  B3  21-30 s  One photo teaches it: the Jun 30 photo sweeps the fields, the examples of "unplanted" glow purple, threads
               rise from the fields and the forest grows: the model's 400 real trees (their real shapes).
  B4  30-48 s  Tree 1 asks five questions: the orb climbs tree 1 along the field's real path (no, yes, no, yes, yes)
               and its leaf nudges the chance up.
  B5  48-60 s  400 trees: the trees are asked one after another; the leaf this field lands in lights up in each; three
               orbs (the site's three example fields) show their chance after every tree: 98%, 0% and 50%.

Numbers from scripts/88_film_data.py. Neighbouring fields, the forest's layout and the orb are illustrations; every value
shown (dates, dB, shares, tree shapes, paths, leaves, chances) is the model's own. Writes frames and anchors.json (where
scripts/89_demo_v2.py puts the labels).

  Blender -b --factory-startup --python-exit-code 1 -P scripts/film_scene/world.py -- [--test --at 0.5,3,7.5]
          [--from 0 --to 60] [--samples 128] [--w 1920 --h 1080] [--out DIR] [--save]
"""
import json
import math
import pathlib
import sys
from datetime import date

import bmesh
import bpy
from mathutils import Quaternion, Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import lib  # noqa: E402
from lib import (BLUE, CYAN, FPS, GREEN, GREY, PURPLE, WHITE, Scalar, Spline, c01, glow_keys, in_cubic, key, keys,  # noqa: E402
                 lerp, lin, out_cubic, pulse, smooth, smoother, value_keys, win)

O = lib.opts()
TEST = "test" in O
W, H = (960, 540) if TEST else (1920, 1080)
W, H = int(O.get("w", W)), int(O.get("h", H))
SAMPLES = int(O.get("samples", 24 if TEST else 128))
T_END = 60.0
OUT = pathlib.Path(O.get("out", lib.DATA / ("film_test" if TEST else "film") / "world"))
D = lib.film_data()
HERO = D["examples"][0]
EX = D["examples"]
assert HERO["key"] == "unplanted"
rnd = lib.rng(11)

lib.reset()
sc = lib.setup(T_END, W, H, SAMPLES)
lib.compositor(mist_start=55, mist_depth=190, bloom=0.35, threshold=1.0, size=0.6)
FLOOR = lib.floor()
KEY = lib.area_light("key", (-18, -6, 20), (0, 4, 0), 14, 5000, (0.93, 0.96, 1.0))
KEY.visible_glossy = False
RIM = lib.area_light("rim", (14, 34, 12), (0, 2, 1), 14, 12000, (0.72, 0.84, 1.0))
RIM.visible_transmission = False     # seen through tree 1's glass it clipped to white stripes; clear glass without it
FILL = lib.area_light("fill", (20, -10, 7), (0, 3, 1), 10, 800, (1.0, 0.97, 0.93))
for spec in [x for x in O.get("lightvis", "").split(",") if x]:     # (tests) e.g. rim:glossy:0
    nm_, ray_, on_ = spec.split(":")
    setattr({"key": KEY, "rim": RIM, "fill": FILL}[nm_], "visible_" + ray_, on_ == "1")

# ================================================================ time and the season's passes
DATES = [date.fromisoformat(d) for d in D["dates"]]
DAY = [(d - DATES[0]).days for d in DATES]                       # 0 .. 216
T_PASS = [1.0 + 5.4 * d / DAY[-1] for d in DAY]                  # B1: passes land in real date order
XS, ROWY, LEAFZ, SOILZ = 5.2, 5.2, 3.5, 2.1
XK = [-XS + 2 * XS * d / DAY[-1] for d in DAY]
vals = [abs(v) for v in HERO["leafR"] + HERO["soilR"] if v is not None]
DB = 0.55 / max(vals)                                            # metres per dB (largest gap = 0.55 m)
ORB_O = Vector((0.0, 1.2, 3.0))                                  # where the orb gathers, over the field


# ================================================================ fields: the hero field and its neighbours
def split(rect, depth):
    x0, y0, x1, y1 = rect
    w, h = x1 - x0, y1 - y0
    if depth == 0 or (w < 5 and h < 5) or (depth < 3 and rnd.random() < 0.22):
        return [rect]
    if w > h * 1.25 or (abs(w - h) < 1.5 and rnd.random() < 0.5):
        c = x0 + w * rnd.uniform(0.32, 0.68)
        return split((x0, y0, c, y1), depth - 1) + split((c, y0, x1, y1), depth - 1)
    c = y0 + h * rnd.uniform(0.32, 0.68)
    return split((x0, y0, x1, c), depth - 1) + split((x0, c, x1, y1), depth - 1)


rects = []
for i in range(-3, 4):
    for j in range(-2, 3):
        x0, y0 = -8 + i * 16, -8 + j * 16
        if (i, j) == (0, 0):
            for r in ((-8, -8, -3, 8), (3, -8, 8, 8), (-3, -8, 3, -2), (-3, 2, 3, 8)):
                rects += split(r, 2)
        else:
            rects += split((x0, y0, x0 + 16, y0 + 16), 3)
GAP = 0.25
tiles = []
bm = bmesh.new()
L_cx, L_cy, L_ex, L_tone = (bm.faces.layers.float.new(n) for n in ("cx", "cy", "ex", "tone"))
for (x0, y0, x1, y1) in rects:
    x0, y0, x1, y1 = x0 + GAP, y0 + GAP, x1 - GAP, y1 - GAP
    hgt = rnd.uniform(0.42, 0.6)
    ex = 1.0 if rnd.random() < 1 / 17 else 0.0
    tone = rnd.random()
    vs = [bm.verts.new((x, y, z)) for z in (0.0, hgt) for (x, y) in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    for idx in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
        f = bm.faces.new([vs[i] for i in idx])
        f[L_cx], f[L_cy], f[L_ex], f[L_tone] = (x0 + x1) / 2, (y0 + y1) / 2, ex, tone
    tiles.append({"c": Vector(((x0 + x1) / 2, (y0 + y1) / 2, hgt)), "ex": ex, "w": x1 - x0, "d": y1 - y0})
me = bpy.data.meshes.new("tiles")
bm.to_mesh(me)
bm.free()
tiles_ob = lib.link(bpy.data.objects.new("tiles", me))
bv = tiles_ob.modifiers.new("bevel", "BEVEL")
bv.width, bv.segments, bv.limit_method = 0.05, 2, "ANGLE"
print(f"fields: {len(tiles)} neighbours, {sum(t['ex'] for t in tiles):.0f} of them photo examples")

# the season, as Python keys: the Jun 30 photo sweeps across in B3
scan_x = lambda t: -300.0 if t < 21.7 else 300.0 if t > 24.7 else lerp(-46, 46, smoother(win(t, 21.8, 24.6)))   # a y position
reveal_r = lambda t: -20.0 if t < 8.6 else lerp(-6.0, 130.0, smoother(win(t, 8.6, 12.0)) ** 1.6)
ex_glow = lambda t: 0.0 if t < 21.8 else 1.0 - 0.55 * smooth(win(t, 28.0, 31.0))


def field_mat(name, hero=False):
    """Soil for unplanted fields, crop green for planted ones; the photo's white sweep, then the examples in purple."""
    m, nt, out = lib.new_mat(name)
    N, Lk = nt.nodes, nt.links
    a_cx = lib.attr(nt, "cx", "GEOMETRY").outputs["Fac"]
    a_ex = lib.attr(nt, "ex", "GEOMETRY").outputs["Fac"]
    a_tone = lib.attr(nt, "tone", "GEOMETRY").outputs["Fac"]
    a_cy = lib.attr(nt, "cy", "GEOMETRY").outputs["Fac"]
    if hero:
        a_cx, a_cy, a_ex, a_tone = 0.0, 0.0, 1.0, 0.4
    soil = N.new("ShaderNodeMix")
    soil.data_type = "RGBA"
    soil.inputs[6].default_value, soil.inputs[7].default_value = lin("#241c16"), lin("#3a2d22")
    crop = N.new("ShaderNodeMix")
    crop.data_type = "RGBA"
    crop.inputs[6].default_value, crop.inputs[7].default_value = lin(O.get("crop0", "#0c2414")), lin(O.get("crop1", "#1b4527"))
    for mx in (soil, crop):
        if isinstance(a_tone, float):
            mx.inputs["Factor"].default_value = a_tone
        else:
            Lk.new(a_tone, mx.inputs["Factor"])
    pick = N.new("ShaderNodeMix")
    pick.data_type = "RGBA"
    if isinstance(a_ex, float):
        pick.inputs["Factor"].default_value = a_ex
    else:
        Lk.new(a_ex, pick.inputs["Factor"])
    Lk.new(crop.outputs[2], pick.inputs[6])
    Lk.new(soil.outputs[2], pick.inputs[7])
    noise = N.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 5.0 if hero else 2.6
    noise.inputs["Detail"].default_value = 10.0
    noise.inputs["Roughness"].default_value = 0.62
    vary = N.new("ShaderNodeMix")
    vary.data_type = "RGBA"
    vary.blend_type = "MULTIPLY"
    vary.inputs["Factor"].default_value = 0.28
    Lk.new(pick.outputs[2], vary.inputs[6])
    Lk.new(noise.outputs["Color"], vary.inputs[7])
    pr = N.new("ShaderNodeBsdfPrincipled")
    Lk.new(vary.outputs[2], pr.inputs["Base Color"])
    pr.inputs["Roughness"].default_value = 0.82
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.65 if hero else 0.3
    Lk.new(noise.outputs["Fac"], bump.inputs["Height"])
    Lk.new(bump.outputs["Normal"], pr.inputs["Normal"])
    # emission: the sweep (white, a band around the scan line) and, once it has passed, the examples (purple)
    scan = value_keys(nt, "scan", scan_x, 0, T_END)
    exg = value_keys(nt, "exglow", ex_glow, 0, T_END)
    dx = lib.math_node(nt, "SUBTRACT", scan, a_cy)
    gpos = N.new("ShaderNodeNewGeometry")
    gsep = N.new("ShaderNodeSeparateXYZ")
    Lk.new(gpos.outputs["Position"], gsep.inputs[0])
    dpx = lib.math_node(nt, "SUBTRACT", scan, gsep.outputs["Y"])
    band = lib.math_node(nt, "POWER", lib.math_node(nt, "SUBTRACT", 1.0, lib.math_node(nt, "DIVIDE", lib.math_node(nt, "ABSOLUTE", dpx), 1.1), clamp=True), 2.0)
    passed = lib.math_node(nt, "MULTIPLY", dx, 0.7, clamp=True)
    purple = lib.math_node(nt, "MULTIPLY", lib.math_node(nt, "MULTIPLY", passed, a_ex), exg)
    vw = N.new("ShaderNodeVectorMath")
    vw.operation = "SCALE"
    vw.inputs[0].default_value = lin(WHITE)[:3]
    Lk.new(lib.math_node(nt, "MULTIPLY", band, 1.0), vw.inputs["Scale"])
    vp = N.new("ShaderNodeVectorMath")
    vp.operation = "SCALE"
    vp.inputs[0].default_value = lin(PURPLE)[:3]
    Lk.new(lib.math_node(nt, "MULTIPLY", purple, 0.7), vp.inputs["Scale"])
    add = N.new("ShaderNodeVectorMath")
    add.operation = "ADD"
    Lk.new(vw.outputs[0], add.inputs[0])
    Lk.new(vp.outputs[0], add.inputs[1])
    if hero:   # each pass lands on the hero field with a blue flash
        hit = value_keys(nt, "hit", lambda t: round(min(1.0, sum(pulse(t, tp, 0.04, 0.16) for tp in T_PASS)), 3), 0, 8.0)
        vh = N.new("ShaderNodeVectorMath")
        vh.operation = "SCALE"
        vh.inputs[0].default_value = lin(BLUE)[:3]
        Lk.new(lib.math_node(nt, "MULTIPLY", hit, 0.12), vh.inputs["Scale"])
        add2 = N.new("ShaderNodeVectorMath")
        add2.operation = "ADD"
        Lk.new(add.outputs[0], add2.inputs[0])
        Lk.new(vh.outputs[0], add2.inputs[1])
        add = add2
    Lk.new(add.outputs[0], pr.inputs["Emission Color"])
    pr.inputs["Emission Strength"].default_value = 1.0
    if hero:
        Lk.new(pr.outputs[0], out.inputs["Surface"])
        return m
    # B1 shows the one field alone: the neighbours are black until they light up outward from it in B2, with a faint
    # cyan edge where they come on
    vl = N.new("ShaderNodeCombineXYZ")
    Lk.new(a_cx, vl.inputs["X"])
    Lk.new(a_cy, vl.inputs["Y"])
    ln = N.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    Lk.new(vl.outputs[0], ln.inputs[0])
    R = value_keys(nt, "reveal", reveal_r, 0, 13.0)
    front = lib.math_node(nt, "SUBTRACT", R, ln.outputs["Value"])
    # far fields sink into the dark (no hard edge where the fields end)
    rim = N.new("ShaderNodeMapRange")
    rim.interpolation_type = "SMOOTHSTEP"
    rim.inputs["From Min"].default_value, rim.inputs["From Max"].default_value = 27.0, 47.0
    rim.inputs["To Min"].default_value, rim.inputs["To Max"].default_value = 1.0, 0.0
    Lk.new(ln.outputs["Value"], rim.inputs["Value"])
    on = lib.math_node(nt, "MULTIPLY", lib.math_node(nt, "DIVIDE", front, 5.0, clamp=True), rim.outputs["Result"])
    edge = N.new("ShaderNodeEmission")
    edge.inputs["Color"].default_value = lin(CYAN)
    edge_k = lib.math_node(nt, "MULTIPLY", lib.math_node(nt, "EXPONENT", lib.math_node(nt, "MULTIPLY", lib.math_node(nt, "ABSOLUTE", front), -0.9)), 0.9)
    Lk.new(lib.math_node(nt, "MULTIPLY", lib.math_node(nt, "MULTIPLY", edge_k, lib.math_node(nt, "LESS_THAN", R, 120.0)), rim.outputs["Result"]),
           edge.inputs["Strength"])
    black = N.new("ShaderNodeEmission")
    black.inputs["Strength"].default_value = 0.0
    shown = lib.mix_shader(nt, on, black.outputs[0], pr.outputs[0])
    add_sh = N.new("ShaderNodeAddShader")
    Lk.new(shown, add_sh.inputs[0])
    Lk.new(edge.outputs[0], add_sh.inputs[1])
    Lk.new(add_sh.outputs[0], out.inputs["Surface"])
    return m


me.materials.append(field_mat("fields"))
fm, fnt, fout = lib.new_mat("floor_reveal")
fpr = fnt.nodes.new("ShaderNodeBsdfPrincipled")
fpr.inputs["Base Color"].default_value = (0.004, 0.004, 0.0045, 1)
fpr.inputs["Roughness"].default_value = 0.32
fpr.inputs["Specular IOR Level"].default_value = 0.35
fgeo = fnt.nodes.new("ShaderNodeNewGeometry")
fsep = fnt.nodes.new("ShaderNodeSeparateXYZ")
fnt.links.new(fgeo.outputs["Position"], fsep.inputs[0])
fxy = fnt.nodes.new("ShaderNodeCombineXYZ")
fnt.links.new(fsep.outputs["X"], fxy.inputs["X"])
fnt.links.new(fsep.outputs["Y"], fxy.inputs["Y"])
fln = fnt.nodes.new("ShaderNodeVectorMath")
fln.operation = "LENGTH"
fnt.links.new(fxy.outputs[0], fln.inputs[0])
fon = lib.math_node(fnt, "DIVIDE", lib.math_node(fnt, "SUBTRACT", value_keys(fnt, "reveal", reveal_r, 0, 13.0), fln.outputs["Value"]), 8.0, clamp=True)
fbl = fnt.nodes.new("ShaderNodeEmission")
fbl.inputs["Strength"].default_value = 0.0
fnt.links.new(lib.mix_shader(fnt, fon, fbl.outputs[0], fpr.outputs[0]), fout.inputs["Surface"])
FLOOR.data.materials[0] = fm
HERO_F = lib.box("hero_field", (5.5, 3.5, 0.6), (0, 0, 0.3), field_mat("hero_field", hero=True), bevel=0.05)

frame_m = lib.emit_mat("hero_outline", WHITE, 1.0)
for nm, sz, lc in (("n", (5.62, 0.03, 0.03), (0, 1.81, 0.62)), ("s", (5.62, 0.03, 0.03), (0, -1.81, 0.62)),
                   ("e", (0.03, 3.62, 0.03), (2.81, 0, 0.62)), ("w", (0.03, 3.62, 0.03), (-2.81, 0, 0.62))):
    fo_ = lib.box("hero_outline_" + nm, sz, lc, frame_m)
    glow_keys(fo_, lambda t: smooth(win(t, 0.2, 1.0)) * (1 - 0.7 * smooth(win(t, 21.5, 23.5))), 0, 23.6)

# ================================================================ B1: the passes and the two rows of beads
ring_m = lib.emit_mat("ring", BLUE, 4.5)
leaf_m, soil_m = lib.emit_mat("bead_leaf", GREEN, 3.0), lib.emit_mat("bead_soil", BLUE, 3.0)
rings, beads, bars = [], {"leaf": [], "soil": []}, {"leaf": [], "soil": []}
for k, tp in enumerate(T_PASS):
    rg = lib.torus(f"pass_{k:02d}", 3.3, 0.03, ring_m)
    fall = lambda t, tp=tp: win(t, tp - 0.55, tp)
    keys(rg, "location", lambda t, tp=tp: (0, 0, lerp(7.8, 0.68, in_cubic(win(t, tp - 0.55, tp)))), tp - 0.6, tp + 0.05)
    keys(rg, "scale", lambda t, tp=tp: [1.25 - 0.25 * win(t, tp - 0.55, tp) + 0.55 * out_cubic(win(t, tp, tp + 0.7))] * 3,
         tp - 0.6, tp + 0.75)
    glow_keys(rg, lambda t, tp=tp: 0.0 if t < tp - 0.55 or t > tp + 0.75 else
              (smooth(win(t, tp - 0.55, tp - 0.4)) if t < tp else math.exp(-(t - tp) * 5.0)), 0, tp + 0.8)
    rings.append(rg)

vals_of = {"leaf": HERO["leafR"], "soil": HERO["soilR"]}
BASEZ = {"leaf": LEAFZ, "soil": SOILZ}


def bead_pos(kind, k, t):
    """Where bead k sits at time t: born on the field when pass k lands, flies to its slot, then (B2) moves to its real
    distance from the typical field."""
    tp = T_PASS[k]
    start = Vector((XK[k] * 0.12, 0.0, 0.75))
    slot = Vector((XK[k], ROWY, BASEZ[kind]))
    u = smoother(win(t, tp, tp + 0.8))
    p = start.lerp(slot, u) + Vector((0, 0, 1.4 * 4 * u * (1 - u)))
    v = vals_of[kind][k]
    if v is not None:
        p.z += DB * v * smoother(win(t, 13.0 + 0.035 * k, 14.1 + 0.035 * k))
    return p


def bead_glow(kind, k, t):
    tp = T_PASS[k]
    g = smooth(win(t, tp, tp + 0.12))
    if vals_of[kind][k] is None:
        g *= 1 - 0.6 * smooth(win(t, 12.9, 13.6))
    hl = kind == "leaf" and DATES[k].strftime("%m%d") in ("0523", "0722")
    g *= 1 + 1.4 * smooth(win(t, 14.6, 15.2)) * (1 - smooth(win(t, 16.3, 16.9))) if hl else 1
    return g * (1 - smooth(win(t, 16.8, 17.6)))


bar_m = {"leaf": lib.emit_mat("bar_leaf", GREEN, 1.8), "soil": lib.emit_mat("bar_soil", BLUE, 1.8)}
for kind in ("leaf", "soil"):
    for k in range(18):
        b = lib.sphere(f"bead_{kind}_{k:02d}", 0.15, mat=leaf_m if kind == "leaf" else soil_m, seg=24)
        keys(b, "location", lambda t, kind=kind, k=k: bead_pos(kind, k, t), T_PASS[k] - 0.02, 14.8)
        glow_keys(b, lambda t, kind=kind, k=k: bead_glow(kind, k, t), 0, 17.7)
        beads[kind].append(b)
        # the bar from the typical field's line up (or down) to the bead
        cyl = bpy.data.meshes.new(f"bar_{kind}_{k}")
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.03, radius2=0.03, depth=1.0)
        bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, 0.5))
        bm.to_mesh(cyl)
        bm.free()
        bo = lib.link(bpy.data.objects.new(f"bar_{kind}_{k:02d}", cyl))
        cyl.materials.append(bar_m[kind])
        bo.location = (XK[k], ROWY, BASEZ[kind])
        v = vals_of[kind][k]
        keys(bo, "scale", lambda t, v=v, k=k: (1, 1, max(1e-3, abs(DB * (v or 0) * smoother(win(t, 13.0 + 0.035 * k, 14.1 + 0.035 * k))))),
             12.9, 14.8)
        bo.rotation_euler = (math.pi if (v or 0) < 0 else 0.0, 0, 0)
        hl = kind == "leaf" and DATES[k].strftime("%m%d") in ("0523", "0722")
        glow_keys(bo, lambda t, hl=hl, v=v: 0.0 if v is None else smooth(win(t, 13.0, 13.5)) * (1 - smooth(win(t, 16.8, 17.6))) *
                  (1 + (2.2 * smooth(win(t, 14.6, 15.2)) * (1 - smooth(win(t, 16.3, 16.9))) if hl else 0)), 0, 17.7)

# the typical field nearby: one cyan line per row, formed from the neighbours' own rows
cyan_m = lib.emit_mat("typical", CYAN, 2.4)
lines = []
for kind in ("leaf", "soil"):
    cyl = bpy.data.meshes.new("typical_" + kind)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.035, radius2=0.035, depth=2 * XS + 0.6)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Quaternion((0, 1, 0), math.pi / 2).to_matrix())
    bm.to_mesh(cyl)
    bm.free()
    lo = lib.link(bpy.data.objects.new("typical_" + kind, cyl))
    cyl.materials.append(cyan_m)
    lo.location = (0, ROWY, BASEZ[kind])
    keys(lo, "scale", lambda t: (max(1e-3, smoother(win(t, 11.8, 12.9))), 1, 1), 11.7, 13.0)
    glow_keys(lo, lambda t: smooth(win(t, 11.8, 12.2)) * (1 - smooth(win(t, 16.9, 17.7))), 0, 17.8)
    lines.append(lo)

ghost = {"leaf": [], "soil": []}
nb = [t for t in tiles if t["c"].y < 20 and t["c"].length > 7][::1]
rnd.shuffle(nb)
for t_ in nb[:24]:
    ta = 9.2 + rnd.random() * 0.8
    t0 = 10.3 + rnd.random() * 0.5
    for kind in ("leaf", "soil"):
        for k in range(18):
            p0 = t_["c"] + Vector((XK[k] / (2 * XS) * t_["w"] * 0.8, 0, 1.1 + (0.5 if kind == "leaf" else 0.0)))
            p1 = Vector((XK[k] + rnd.uniform(-0.05, 0.05), ROWY, BASEZ[kind] + rnd.uniform(-0.06, 0.06)))
            ghost[kind].append({"p0": p0, "p1": p1, "ta": ta, "t0": t0 + rnd.random() * 0.25, "dur": 1.9 + rnd.random() * 0.4,
                                "arc": 2.0, "r": 0.06, "hold": 0.3})
lib.particles("ghost_leaf", ghost["leaf"], lib.particle_mat("ghost_leaf", GREEN, 1.2))
lib.particles("ghost_soil", ghost["soil"], lib.particle_mat("ghost_soil", BLUE, 1.2))

# ================================================================ the orb: the field's 107 inputs
ins = D["inputs"]
NB_FAM = ("leafR", "soilR", "summaryR")
tok_nb, tok_raw = lib.emit_mat("token_nb", CYAN, 1.5), lib.emit_mat("token_raw", O.get("tokraw", "#dfe8f7"), float(O.get("tokraw_k", 0.9)))
core_m = lib.emit_mat("orb_core", WHITE, 3.5)
shell_m = lib.glass_mat("orb_shell", "#e8f0ff", 0.04, ior=float(O.get("shell_ior", 1.2)))


def golden(n, r0, r1, seed):
    rr = lib.rng(seed)
    pts = []
    for i in range(n):
        y = 1 - 2 * (i + 0.5) / n
        rad = math.sqrt(1 - y * y)
        th = math.pi * (3 - math.sqrt(5)) * i
        pts.append(Vector((math.cos(th) * rad, y, math.sin(th) * rad)) * rr.uniform(r0, r1))
    return pts


def make_orb(name, seed, gather=False):
    orb = lib.empty(name)
    core = lib.sphere(name + "_core", 0.24, mat=core_m, seg=32)
    core.parent = orb
    shell = lib.sphere(name + "_shell", 0.95, mat=shell_m, seg=48)
    shell.parent = orb
    order = sorted(range(len(ins)), key=lambda i: -ins[i]["share"])
    rr = lib.rng(seed + 100)                     # each orb its own layout (the same 107 inputs, turned another way)
    turn = Quaternion(Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-1, 1))).normalized(), rr.uniform(0.8, 5.4))
    slots = [turn @ p for p in golden(len(ins), 0.5, 0.78, seed)]
    rr.shuffle(slots)
    toks = []
    for j, i in enumerate(order):
        s = 0.5 * ins[i]["share"] ** (1 / 3) + 0.03
        tk = lib.box(f"{name}_tok_{i:03d}", (s, s, s), mat=tok_nb if ins[i]["fam"] in NB_FAM else tok_raw, bevel=min(0.02, s * 0.2))
        tk.parent = orb
        tk.rotation_euler = (rnd.uniform(0, 3), rnd.uniform(0, 3), rnd.uniform(0, 3))
        toks.append((i, tk, slots[j]))
    return orb, core, shell, toks


orbA, coreA, shellA, toksA = make_orb("orbA", 3)
orbA.location = ORB_O
# each input flies from its row (per-pass ones from their bead, summaries from the lines) into the orb
for i, tk, slot in toksA:
    fam = ins[i]["fam"]
    name = ins[i]["name"]
    if fam in ("leaf", "leafR", "soil", "soilR"):
        kind = "leaf" if fam.startswith("leaf") else "soil"
        k = next((j for j, d in enumerate(DATES) if name.endswith(d.strftime("%b ") + str(d.day))), rnd.randrange(18))
        start = bead_pos(kind, k, 16.6) + Vector((rnd.uniform(-.1, .1), rnd.uniform(-.1, .1), rnd.uniform(-.1, .1)))
    else:
        start = Vector((rnd.uniform(-XS, XS), ROWY, rnd.choice([LEAFZ, SOILZ])))
    t0 = 16.6 + 1.0 * rnd.random()
    loc0, loc1 = start - ORB_O, slot
    keys(tk, "location", lambda t, a=loc0, b=loc1, t0=t0: a.lerp(b, smoother(win(t, t0, t0 + 1.25))) +
         Vector((0, 0, 0.9 * 4 * smoother(win(t, t0, t0 + 1.25)) * (1 - smoother(win(t, t0, t0 + 1.25))))), t0 - 0.05, t0 + 1.3)
    glow_keys(tk, lambda t, t0=t0: smooth(win(t, t0 - 0.1, t0 + 0.2)), 0, t0 + 0.3)
glow_keys(coreA, lambda t: smooth(win(t, 18.3, 19.2)), 0, 19.3)
coreA["alpha"] = 0.0
shellA["alpha"] = 0.0
keys(shellA, '["alpha"]', lambda t: round(smooth(win(t, 18.7, 19.7)), 4), 0, 19.8)

scan_m = lib.emit_mat("scan", "#eaf2ff", 3.2)
scan_bar = lib.box("scan_line", (112.0, 0.07, 0.05), (0, 0, 1.0), scan_m)
keys(scan_bar, "location", lambda t: (0.0, max(-60.0, min(60.0, scan_x(t))), 1.0), 21.7, 24.8)
glow_keys(scan_bar, lambda t: smooth(win(t, 21.8, 22.2)) * (1 - smooth(win(t, 24.2, 24.6))), 21.0, 24.7)

# ================================================================ trees: the model's real 400, as real trees
TREES = [{int(k): v for k, v in t.items()} for t in D["trees"]]
SPREAD = [40, 34, 30, 26, 22, 20, 18]


def tree_geom(nodes, base, scale, yaw, rr, jitter=0.06):
    """Lay a decision tree out as a tree: the trunk to the first question, then two branches at every question
    (yes / no), the split plane turning 90 degrees each level. Returns node positions, depths, parents and the
    root-to-leaf strands (points, level along the path: 0 at the ground, k at the k-th question, leaf = its depth + 1)."""
    P, Dd, dep, par = {0: base + Vector((0, 0, 3.2 * scale))}, {0: Vector((0, 0, 1))}, {0: 0}, {0: None}
    order = [0]
    for i in order:
        n = nodes[i]
        if "v" in n:
            continue
        d = dep[i]
        ax = Quaternion((0, 0, 1), yaw + d * math.pi / 2) @ Vector((1, 0, 0))
        ax = (ax - ax.project(Dd[i])).normalized()
        L = 2.7 * scale * 0.8 ** d
        for child, s in ((n["y"], -1), (n["n"], 1)):
            dv = Quaternion(ax, s * math.radians(SPREAD[d]) * rr.uniform(0.85, 1.15)) @ Dd[i]
            dv = (dv + Vector((0, 0, 0.28))).normalized()
            P[child], Dd[child], dep[child], par[child] = P[i] + dv * L, dv, d + 1, i
            order.append(child)

    def edge(a, b, da, lv0):
        """Points from a to b (excluding a), bending from direction da; level lv0 -> lv0 + 1."""
        ln = (b - a).length
        c = a + da * ln * 0.45
        out = []
        for s in (0.25, 0.5, 0.75, 1.0):
            q = (1 - s) ** 2 * a + 2 * (1 - s) * s * c + s * s * b
            out.append((q, lv0 + s))
        return out

    trunk = [(base + (P[0] - base) * s, s) for s in (0.0, 0.25, 0.5, 0.75, 1.0)]
    strands = []
    leaves = [i for i in P if "v" in nodes[i]]
    for lf in leaves:
        chain = [lf]
        while par[chain[-1]] is not None:
            chain.append(par[chain[-1]])
        chain = chain[::-1]
        pts = list(trunk)
        for a, b in zip(chain, chain[1:]):
            pts += edge(P[a], P[b], Dd[a], dep[a] + 1)
        top = pts[-1][1]
        jv = Quaternion((0, 0, 1), rr.uniform(0, 6.283)) @ Vector((1, 0, 0))
        jz = rr.uniform(-0.3, 0.3)
        out = [(p + (jv + Vector((0, 0, jz))) * jitter * scale * max(0.0, 1 - lv / top), lv) for p, lv in pts]
        strands.append((lf, out))
    edges = [(par[c], c) for c in P if par[c] is not None]
    return {"P": P, "dep": dep, "par": par, "D": Dd, "strands": strands, "edges": edges, "leaves": leaves,
            "trunk": trunk, "edge": edge}


def grow_mat(name, color, strength, grow_dur, flash=3.5, tip=2.5, dim=None, decay=2.6, trunk_soft=False):
    """Light along the strands, revealed from the ground up from each strand's `t0` (the scene clock in the material),
    a bright growing tip, and a flash at `tf` (when this tree is asked, in B5)."""
    m, nt, out = lib.new_mat(name)
    clock = lib.value_node_clock(nt, t_end=T_END)
    lvl = lib.attr(nt, "lvl", "GEOMETRY").outputs["Fac"]
    t0 = lib.attr(nt, "t0", "GEOMETRY").outputs["Fac"]
    tf = lib.attr(nt, "tf", "GEOMETRY").outputs["Fac"]
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.interpolation_type = "SMOOTHERSTEP"
    nt.links.new(lib.math_node(nt, "DIVIDE", lib.math_node(nt, "SUBTRACT", clock, t0), grow_dur), mr.inputs["Value"])
    grow = lib.math_node(nt, "MULTIPLY", mr.outputs["Result"], 6.4)
    mask = lib.math_node(nt, "LESS_THAN", lvl, grow)
    growing = lib.math_node(nt, "LESS_THAN", grow, 6.35)
    tipg = lib.math_node(nt, "MULTIPLY", lib.math_node(nt, "EXPONENT", lib.math_node(nt, "MULTIPLY", lib.math_node(nt, "SUBTRACT", grow, lvl), -5.0)), growing)
    since = lib.math_node(nt, "SUBTRACT", clock, tf)
    fl = lib.math_node(nt, "MULTIPLY", lib.math_node(nt, "EXPONENT", lib.math_node(nt, "MULTIPLY", lib.math_node(nt, "MAXIMUM", since, 0.0), -decay)),
                       lib.math_node(nt, "GREATER_THAN", since, 0.0))
    asked = lib.math_node(nt, "MULTIPLY", lib.math_node(nt, "GREATER_THAN", since, 0.0), 0.7)
    s = lib.math_node(nt, "ADD", lib.math_node(nt, "ADD", 1.0, lib.math_node(nt, "MULTIPLY", tipg, tip)),
                      lib.math_node(nt, "ADD", lib.math_node(nt, "MULTIPLY", fl, flash), asked))
    s = lib.math_node(nt, "MULTIPLY", s, lib.math_node(nt, "ADD", 0.3, lib.math_node(nt, "MULTIPLY", lvl, 0.7 / 1.6), clamp=True)) if trunk_soft else s
    s = lib.math_node(nt, "MULTIPLY", s, strength)
    if dim is not None:
        s = lib.math_node(nt, "MULTIPLY", s, value_keys(nt, "dim", dim, 0, T_END))
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = lin(color)
    nt.links.new(s, em.inputs["Strength"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    nt.links.new(lib.mix_shader(nt, mask, tr.outputs[0], em.outputs[0]), out.inputs["Surface"])
    return m


def glass_grow_mat(name, grow_dur, t0, fade=None):
    m, nt, out = lib.new_mat(name)
    clock = lib.value_node_clock(nt, t_end=T_END)
    lvl = lib.attr(nt, "lvl", "GEOMETRY").outputs["Fac"]
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.interpolation_type = "SMOOTHERSTEP"
    nt.links.new(lib.math_node(nt, "DIVIDE", lib.math_node(nt, "SUBTRACT", clock, t0), grow_dur), mr.inputs["Value"])
    mask = lib.math_node(nt, "LESS_THAN", lvl, lib.math_node(nt, "MULTIPLY", mr.outputs["Result"], 6.4))
    if fade is not None:
        mask = lib.math_node(nt, "MULTIPLY", mask, value_keys(nt, "fade", fade, 0, T_END))
    pr = nt.nodes.new("ShaderNodeBsdfPrincipled")
    pr.inputs["Base Color"].default_value = lin("#eaf2ff")
    pr.inputs["Roughness"].default_value = float(O.get("glass_rough", 0.1))
    pr.inputs["IOR"].default_value = float(O.get("glass_ior", 1.4))
    pr.inputs["Transmission Weight"].default_value = 1.0
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    nt.links.new(lib.mix_shader(nt, mask, tr.outputs[0], pr.outputs[0]), out.inputs["Surface"])
    return m


def leaf_mat(name, base=1.0, dim=None):
    """Leaves: purple when the leaf nudges the chance up, green when down; the leaf this field lands in flashes when
    its tree is asked (tf) and stays a little brighter."""
    m, nt, out = lib.new_mat(name)
    clock = lib.value_node_clock(nt, t_end=T_END)
    vis = lib.attr(nt, "vis", "GEOMETRY").outputs["Fac"]
    hue = lib.attr(nt, "hue", "GEOMETRY").outputs["Fac"]
    tf = lib.attr(nt, "tf", "GEOMETRY").outputs["Fac"]
    col = nt.nodes.new("ShaderNodeMix")
    col.data_type = "RGBA"
    nt.links.new(hue, col.inputs["Factor"])
    col.inputs[6].default_value, col.inputs[7].default_value = lin(GREEN), lin(PURPLE)
    since = lib.math_node(nt, "SUBTRACT", clock, tf)
    on = lib.math_node(nt, "GREATER_THAN", since, 0.0)
    fl = lib.math_node(nt, "MULTIPLY", lib.math_node(nt, "ADD", lib.math_node(nt, "EXPONENT", lib.math_node(nt, "MULTIPLY", lib.math_node(nt, "MAXIMUM", since, 0.0), -1.4)), 0.6), on)
    s = lib.math_node(nt, "MULTIPLY", lib.math_node(nt, "MULTIPLY", vis, base), lib.math_node(nt, "ADD", 1.0, lib.math_node(nt, "MULTIPLY", fl, 9.0)))
    if dim is not None:
        s = lib.math_node(nt, "MULTIPLY", s, value_keys(nt, "dim", dim, 0, T_END))
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(col.outputs[2], em.inputs["Color"])
    nt.links.new(s, em.inputs["Strength"])
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


# ---- the forest: trees 2..400 on a grid behind the fields, asked in order front to back in B5 (serpentine)
T_WAVE0, T_WAVE1 = 52.0, 58.0
tf_of = [T_WAVE0 + (T_WAVE1 - T_WAVE0) * k / 399 for k in range(400)]
HT = Vector((0.0, 13.0, 0.0))                                      # tree 1 (the hero tree)
HS = 1.75
forest_pts, forest_lvl, forest_rad, forest_t0, forest_tf = [], [], [], [], []
leaf_rows = []
slots = {}
for k in range(1, 400):
    s = k - 1
    r_, c_ = divmod(s, 20)
    if r_ % 2:
        c_ = 19 - c_
    base = Vector(((c_ - 9.5) * 8.0 + rnd.uniform(-1.2, 1.2), 28.0 + r_ * 8.0 + rnd.uniform(-1.2, 1.2), 0.0))
    sc_ = rnd.uniform(0.9, 1.1)
    g = tree_geom(TREES[k], base, sc_, rnd.uniform(0, 6.283), rnd, jitter=0.05)
    t0 = 24.3 + 3.8 * r_ / 19 + 0.5 * rnd.random()
    slots[k] = (base, sc_, t0)
    for lf, pts in g["strands"]:
        forest_pts.append([tuple(p) for p, _ in pts])
        forest_lvl += [lv for _, lv in pts]
        forest_rad += [0.032 * sc_ * 0.8 ** lv for _, lv in pts]
        forest_t0.append(t0)
        forest_tf.append(tf_of[k])
    hit = EX[0]["leaves"][k]
    for lf in g["leaves"]:
        v = TREES[k][lf]["v"]
        p = g["P"][lf]
        leaf_rows.append({"p0": p, "p1": p, "t0": t0 + 1.45 + 0.1 * g["dep"][lf], "dur": 0.35, "r": (0.065 + 0.16 * min(1, abs(v) / 0.4) ** 0.5) * sc_,
                          "hue": 1.0 if v > 0 else 0.0, "tf": tf_of[k] if lf == hit else 1e6})
forest = lib.hair("forest", forest_pts, forest_rad, grow_mat("forest", "#a8c7ff", 0.75, 1.9, flash=9.0, decay=1.4, dim=lambda t: 1.0 - 0.45 * smooth(win(t, 30.5, 32.5)) + 0.45 * smooth(win(t, 47.5, 50.0))),
                  attrs_point={"lvl": forest_lvl}, attrs_curve={"t0": forest_t0, "tf": forest_tf})
lib.particles("forest_leaves", leaf_rows, leaf_mat("forest_leaves", 0.75, dim=lambda t: round(1.0 - 0.78 * smooth(win(t, 30.0, 32.0)) + 0.38 * smooth(win(t, 47.5, 50.0)), 4)))
print(f"forest: {len(forest_pts)} strands, {sum(len(s) for s in forest_pts)} points, {len(leaf_rows)} leaves")

# ---- threads: from the fields (the examples most of all) up into tree 1 and the first row of trees
#      each is a comet: a short streak of light which flies from a field into a tree and climbs its trunk
th_pts, th_t0, th_hue, th_dur = [], [], [], []
src = [t_ for t_ in tiles if t_["ex"] and t_["c"].y > -20] * 5 + \
    rnd.sample([t_ for t_ in tiles if not t_["ex"] and abs(t_["c"].x) < 30 and -8 < t_["c"].y < 12], 22)
front = [slots[k][0] for k in range(1, 400) if (k - 1) // 20 == 0]
for t_ in src:
    a = t_["c"] + Vector((rnd.uniform(-0.3, 0.3) * t_["w"], rnd.uniform(-0.3, 0.3) * t_["d"], 0.04))
    tgt = Vector((0.0, 13.0, 0.0)) if rnd.random() < 0.55 else rnd.choice(front)
    b = tgt + Vector((rnd.uniform(-0.25, 0.25), rnd.uniform(-0.25, 0.25), 0.25))
    mid = (a + b) / 2 + Vector((0, 0, 1.6 + (a - b).length * 0.12))
    pts = [(1 - u) ** 2 * a + 2 * (1 - u) * u * mid + u * u * b for u in [i / 13 for i in range(14)]]
    pts += [b + Vector((0, 0, 1.6)), b + Vector((0, 0, 3.2))]
    th_pts.append([tuple(q) for q in pts])
    th_t0.append(23.9 + 3.0 * rnd.random())
    th_dur.append(1.3 + 0.6 * rnd.random())
    th_hue.append(t_["ex"])
TAIL = 0.28
tm, tnt, tout = lib.new_mat("threads")
tclock = lib.value_node_clock(tnt, t_end=T_END)
thi = tnt.nodes.new("ShaderNodeHairInfo")
tmr = tnt.nodes.new("ShaderNodeMapRange")
tmr.interpolation_type = "SMOOTHERSTEP"
tmr.inputs["To Max"].default_value = 1.0 + TAIL
tnt.links.new(lib.math_node(tnt, "DIVIDE", lib.math_node(tnt, "SUBTRACT", tclock, lib.attr(tnt, "t0", "GEOMETRY").outputs["Fac"]),
                            lib.attr(tnt, "dur", "GEOMETRY").outputs["Fac"]), tmr.inputs["Value"])
behind = lib.math_node(tnt, "SUBTRACT", tmr.outputs["Result"], thi.outputs["Intercept"])   # 0 at the head
tmask = lib.math_node(tnt, "MULTIPLY", lib.math_node(tnt, "GREATER_THAN", behind, 0.0), lib.math_node(tnt, "LESS_THAN", behind, TAIL))
tglow = lib.math_node(tnt, "EXPONENT", lib.math_node(tnt, "MULTIPLY", lib.math_node(tnt, "MAXIMUM", behind, 0.0), -7.0))
tcol = tnt.nodes.new("ShaderNodeMix")
tcol.data_type = "RGBA"
tnt.links.new(lib.attr(tnt, "hue", "GEOMETRY").outputs["Fac"], tcol.inputs["Factor"])
tcol.inputs[6].default_value, tcol.inputs[7].default_value = lin("#dbe6f5"), lin(PURPLE)
tem = tnt.nodes.new("ShaderNodeEmission")
tnt.links.new(tcol.outputs[2], tem.inputs["Color"])
tnt.links.new(lib.math_node(tnt, "MULTIPLY", tglow, 4.0), tem.inputs["Strength"])
ttr = tnt.nodes.new("ShaderNodeBsdfTransparent")
tnt.links.new(lib.mix_shader(tnt, tmask, ttr.outputs[0], tem.outputs[0]), tout.inputs["Surface"])
lib.hair("threads", th_pts, 0.02, tm, attrs_curve={"t0": th_t0, "hue": th_hue, "dur": th_dur})
print(f"comets: {len(th_pts)} ({sum(th_hue):.0f} from photo examples)")

# ---- tree 1, close up: glass branches around bundles of light, the field's path, its five gates
HG = tree_geom(TREES[0], HT, HS, 0.6, lib.rng(5), jitter=0.07)
HERO_T0 = 24.8
hero_pts = [[tuple(p) for p, _ in pts] for _, pts in HG["strands"]]
hero_lvl = [lv for _, pts in HG["strands"] for _, lv in pts]
hero_rad = [0.028 * HS * 0.82 ** lv for _, pts in HG["strands"] for _, lv in pts]
lib.hair("tree1", hero_pts, hero_rad, grow_mat("tree1", "#b9d4ff", 0.4, 3.6, flash=6.0, decay=1.4, trunk_soft=True, dim=lambda t: 1.0 - 0.6 * smooth(win(t, 31.2, 32.6)) + 0.3 * smooth(win(t, 46.0, 49.0))),
         attrs_point={"lvl": hero_lvl}, attrs_curve={"t0": [HERO_T0] * len(hero_pts), "tf": [tf_of[0]] * len(hero_pts)})
# glass: one seamless body around every branch, thick at the trunk and tapering without a step at each fork; it
# fades out before B5, where tree 1 is just the first of the 400
g_strands = [[(p, lerp(0.3 * HS, 0.22 * HS, lv), lv) for p, lv in HG["trunk"]]]
for a, b in HG["edges"]:
    d = HG["dep"][a]
    pts = [(HG["P"][a], d + 1.0)] + HG["edge"](HG["P"][a], HG["P"][b], HG["D"][a], d + 1)
    g_strands.append([(p, 0.22 * HS * 0.76 ** d * 0.76 ** (lv - d - 1), lv) for p, lv in pts])
glass_ob = lib.tube_union("tree1_glass", g_strands, glass_grow_mat("tree1_glass", 3.6, HERO_T0, fade=lambda t: round(1 - smooth(win(t, 47.4, 49.4)), 4)),
                          voxel=float(O.get("voxel", 0.022)))
print(f"tree 1 glass: {len(glass_ob.data.vertices)} vertices; tree 1 spans z {min(p.z for p in HG['P'].values()):.1f}-"
      f"{max(p.z for p in HG['P'].values()):.1f}, x {min(p.x for p in HG['P'].values()):.1f}-{max(p.x for p in HG['P'].values()):.1f}, "
      f"y {min(p.y for p in HG['P'].values()):.1f}-{max(p.y for p in HG['P'].values()):.1f}")
hero_leaves = []
for lf in HG["leaves"]:
    v = TREES[0][lf]["v"]
    p = HG["P"][lf]
    hit = lf == HERO["path1"][-1]
    hero_leaves.append({"p0": p, "p1": p, "t0": HERO_T0 + 3.0 + 0.12 * HG["dep"][lf], "dur": 0.4, "r": (0.1 + 0.22 * min(1, abs(v) / 0.45) ** 0.5) * HS * 0.4,
                        "hue": 1.0 if v > 0 else 0.0, "tf": 42.9 if hit else 1e6})
lib.particles("tree1_leaves", hero_leaves, leaf_mat("tree1_leaves", 1.1))

# the field's path through tree 1 (real: no, yes, no, yes, yes) and the orb's climb along it
path_ids = HERO["path1"]
lf_strand = next(pts for lf, pts in HG["strands"] if lf == path_ids[-1])
clean = [(HG["trunk"][i][0], HG["trunk"][i][1]) for i in range(5)]
for a, b in zip(path_ids, path_ids[1:]):
    clean += HG["edge"](HG["P"][a], HG["P"][b], HG["D"][a], HG["dep"][a] + 1)
PATH = clean                                                       # (point, level) from the ground to the leaf


def at_level(lv):
    lv = max(0.0, min(PATH[-1][1], lv))
    for (p0, l0), (p1, l1) in zip(PATH, PATH[1:]):
        if l0 <= lv <= l1:
            return p0.lerp(p1, (lv - l0) / max(1e-6, l1 - l0))
    return PATH[-1][0].copy()


# the climb: arrive at question k (level k), stay while it is asked, move on
Q_AT = [31.8, 34.0, 36.2, 38.4, 40.6]
Q_LEAVE = [q + 1.2 for q in Q_AT]
T_LEAF = 42.9
climb = Scalar([(29.9, 0.22), (Q_AT[0], 1.0), (Q_LEAVE[0], 1.0), (Q_AT[1], 2.0), (Q_LEAVE[1], 2.0), (Q_AT[2], 3.0),
                (Q_LEAVE[2], 3.0), (Q_AT[3], 4.0), (Q_LEAVE[3], 4.0), (Q_AT[4], 5.0), (Q_LEAVE[4], 5.0), (T_LEAF, PATH[-1][1])])


def prog(t):
    return 0.0 if t < 29.9 else climb(t)


path_m = lib.new_mat("path")
pm, pnt, pout = path_m
pr_ = value_keys(pnt, "prog", lambda t: round(prog(t), 4), 0, T_END)
plv = lib.attr(pnt, "lvl", "GEOMETRY").outputs["Fac"]
pmask = lib.math_node(pnt, "LESS_THAN", plv, pr_)
ptip = lib.math_node(pnt, "EXPONENT", lib.math_node(pnt, "MULTIPLY", lib.math_node(pnt, "SUBTRACT", pr_, plv), -4.0))
pem = pnt.nodes.new("ShaderNodeEmission")
pem.inputs["Color"].default_value = lin("#d6e8ff")
pfade = value_keys(pnt, "pfade", lambda t: round(1 - smooth(win(t, 47.0, 49.5)), 4), 46.5, 50.0)
pnt.links.new(lib.math_node(pnt, "MULTIPLY", lib.math_node(pnt, "MULTIPLY", lib.math_node(pnt, "ADD", 1.0, lib.math_node(pnt, "MULTIPLY", ptip, 2.0)), 5.0), pfade), pem.inputs["Strength"])
ptr = pnt.nodes.new("ShaderNodeBsdfTransparent")
# as it fades it turns see-through (dimmed light alone would leave an opaque black line)
pvis = lib.math_node(pnt, "MULTIPLY", pmask, lib.math_node(pnt, "MULTIPLY", pfade, 3.0, clamp=True))
pnt.links.new(lib.mix_shader(pnt, pvis, ptr.outputs[0], pem.outputs[0]), pout.inputs["Surface"])
lib.hair("tree1_path", [[tuple(p) for p, _ in PATH]], [0.06 * HS * 0.85 ** lv for _, lv in PATH], pm, attrs_point={"lvl": [lv for _, lv in PATH]})

gate_m = lib.emit_mat("gate", WHITE, 4.5)
gates = []
for k, nid in enumerate(path_ids[:-1]):
    p = HG["P"][nid]
    din = (p - HG["P"][HG["par"][nid]]).normalized() if HG["par"][nid] is not None else Vector((0, 0, 1))
    gt = lib.torus(f"gate_{k}", 0.95 * HS * 0.86 ** k, 0.022 * HS, gate_m)
    gt.location = p
    gt.rotation_mode = "QUATERNION"
    gt.rotation_quaternion = din.to_track_quat("Z", "Y")
    a = Q_AT[k]
    glow_keys(gt, lambda t, a=a, k=k: (smooth(win(t, a - 0.45, a - 0.05)) * (1 + 1.6 * pulse(t, a + 0.55, 0.06, 0.4)))
              * (1 - 0.9 * smooth(win(t, Q_LEAVE[k] + 0.2, Q_LEAVE[k] + 0.9))) * (1 - smooth(win(t, 47.0, 49.0))), 0, 49.1)
    gates.append(gt)

# ================================================================ the orb's journey, and two more orbs for B5
LINE = {"unplanted": Vector((-5.8, -6.0, 28.4)), "planted": Vector((0.0, -6.0, 28.4)), "hard": Vector((5.8, -6.0, 28.4))}
leaf_pt = at_level(PATH[-1][1])
to_tree = Spline([(21.6, ORB_O), (24.6, Vector((0.6, 4.6, 4.8))), (27.6, Vector((-0.4, 10.0, 3.0))), (29.9, at_level(0.22))])
to_line = Spline([(47.6, leaf_pt), (49.4, leaf_pt + Vector((-1.5, -4.0, 3.5))), (51.2, LINE["unplanted"])])


def orb_pos(t):
    if t < 21.6:
        return ORB_O.copy()
    if t < 29.9:
        return to_tree(t)
    if t < 47.6:
        return at_level(prog(t))
    return to_line(t)


keys(orbA, "location", orb_pos, 21.5, T_END)
spin = lambda t: 0.0 if t < 19.0 else 0.55 * (t - 19.0) - 0.55 * 0.5 * (1 - smooth(win(t, 19.0, 20.0))) * min(1.0, (t - 19.0))
keys(orbA, "rotation_euler", lambda t: (0.0, 0.0, spin(t)), 18.9, T_END)
# the climb leaves a short flash at each answer and at the leaf
keys(coreA, '["glow"]', lambda t: round(smooth(win(t, 18.3, 19.2)) * (1 + 0.8 * sum(pulse(t, q + 0.55, 0.06, 0.35) for q in Q_AT) + 1.5 * pulse(t, T_LEAF, 0.08, 0.6)), 4), 19.3, 48.0)

orbs = {"unplanted": orbA}
for key_, seed in (("planted", 7), ("hard", 9)):
    ob, core, shell, toks = make_orb("orb_" + key_, seed)
    ob.location = LINE[key_]
    keys(ob, "scale", lambda t: [max(1e-3, out_cubic(win(t, 50.0, 51.2)))] * 3, 49.9, 51.3)
    keys(ob, "rotation_euler", lambda t, o=seed: (0.0, 0.0, 0.55 * t + o), 49.9, T_END)
    glow_keys(core, lambda t: smooth(win(t, 50.2, 51.0)), 49.0, 51.1)
    shell["alpha"] = 0.0
    keys(shell, '["alpha"]', lambda t: round(smooth(win(t, 50.2, 51.2)), 4), 49.0, 51.3)
    for _, tk, slot in toks:
        tk.location = slot
        glow_keys(tk, lambda t: smooth(win(t, 50.0, 50.8)), 49.0, 50.9)
    orbs[key_] = ob

# chance gauges: a faint track and a purple arc filled to each field's chance after the trees asked so far
BASE = D["base"]


def chance(e, t):
    if t < T_WAVE0:
        return BASE
    kf = c01((t - T_WAVE0) / (T_WAVE1 - T_WAVE0)) * 400
    if kf < 1:
        return lerp(BASE, e["curve"][0], kf)
    i = min(399, int(kf))
    return lerp(e["curve"][i - 1], e["curve"][i], kf - i) if i < 400 and kf < 400 else e["curve"][-1]


track_m, fill_m = lib.emit_mat("gauge_track", GREY, 1.8), lib.emit_mat("gauge_fill", PURPLE, 3.0)
CAM_B5 = Vector((0.0, -21.0, 34.5))
for e in EX:
    c = LINE[e["key"]]
    face = (CAM_B5 - c).normalized()
    q = face.to_track_quat("Z", "Y")
    tr_ = lib.torus("track_" + e["key"], 1.55, 0.032, track_m, seg=128, rseg=8)
    tr_.location, tr_.rotation_mode, tr_.rotation_quaternion = c, "QUATERNION", q
    glow_keys(tr_, lambda t: smooth(win(t, 50.6, 51.4)), 49.0, 51.5)
    cu = bpy.data.curves.new("fill_" + e["key"], "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("POLY")
    n = 160
    sp.points.add(n - 1)
    for i in range(n):          # clockwise from 12 o'clock, as seen from the camera
        a = math.pi / 2 - 2 * math.pi * i / (n - 1)
        sp.points[i].co = (1.55 * math.cos(a), 1.55 * math.sin(a), 0.0, 1.0)
    cu.bevel_depth, cu.bevel_resolution = 0.07, 4
    cu.use_fill_caps = True
    fo = lib.link(bpy.data.objects.new("fill_" + e["key"], cu))
    cu.materials.append(fill_m)
    fo.location, fo.rotation_mode, fo.rotation_quaternion = c, "QUATERNION", q
    glow_keys(fo, lambda t: smooth(win(t, 50.6, 51.4)), 49.0, 51.5)
    keys(cu, "bevel_factor_end", lambda t, e=e: round(max(0.004, chance(e, t)), 5), 50.5, T_END)

# ================================================================ hide what isn't in the picture yet / any more
def shown(ob, t_on, t_off=None):
    ob.hide_render = True
    ob.keyframe_insert("hide_render", frame=0)
    ob.hide_render = False
    ob.keyframe_insert("hide_render", frame=max(1, int(t_on * FPS) - 1))
    if t_off is not None:
        ob.hide_render = True
        ob.keyframe_insert("hide_render", frame=int(t_off * FPS) + 1)


for ob in bpy.data.objects:
    n = ob.name
    if n.startswith(("pass_", "bead_", "bar_", "typical_")):
        shown(ob, 0.0, 17.8)
    elif n.startswith("ghost_"):
        shown(ob, 9.3, 13.0)
    elif n == "tree1_glass":
        shown(ob, 24.0, 49.5)
    elif n == "tree1_path":
        shown(ob, 24.0, 49.6)
    elif n.startswith(("forest", "tree1")):
        shown(ob, 24.0)
    elif n.startswith(("orb_planted", "orb_hard")):
        shown(ob, 49.8)
    elif n.startswith(("track_", "fill_")):
        shown(ob, 50.4)
    elif n.startswith("gate_"):
        shown(ob, 30.5, 49.2)
    elif n.startswith("scan_line"):
        shown(ob, 21.7, 24.8)
    elif n == "threads":
        shown(ob, 23.8, 29.4)

# ================================================================ the camera
cam = lib.Camera(35.0)
B1 = Spline([(0.0, (0.6, -7.2, 7.4)), (2.5, (-0.8, -9.6, 6.2)), (5.0, (-2.0, -12.0, 5.8)), (8.0, (-3.0, -13.6, 5.5))])
B1L = Spline([(0.0, (0.0, 0.4, 0.3)), (2.5, (0.0, 1.6, 1.0)), (5.0, (0.0, 2.6, 1.8)), (8.0, (0.0, 3.0, 2.1))])
B2 = Spline([(8.0, (-3.0, -13.6, 5.5)), (10.9, (-9.5, -25.0, 13.5)), (13.6, (-5.0, -15.6, 7.2)), (16.6, (-2.4, -13.6, 6.3)),
             (19.6, (-2.2, -7.6, 4.0)), (21.0, (-2.0, -7.0, 3.9))])
B2L = Spline([(8.0, (0.0, 3.0, 2.1)), (10.9, (0.0, 2.6, 1.0)), (13.6, (0.0, 3.4, 2.2)), (16.6, (0.0, 3.4, 2.3)), (19.6, (0.0, 1.5, 3.0)),
              (21.0, (0.0, 1.4, 3.05))])
# B3: over the fields for the photo, up to the whole of tree 1 as it grows, then down to the orb at its foot
B3 = Spline([(21.0, (-2.0, -7.0, 3.9)), (23.4, (-15.0, -30.0, 18.0)), (26.6, (-12.0, -26.0, 13.5)), (28.4, (-7.0, -4.5, 5.5)),
             (29.9, (-4.0, 4.6, 2.8))])
B3L = Spline([(21.0, (0.0, 1.4, 3.05)), (23.4, (0.0, 2.0, 0.0)), (26.6, (0.0, 14.0, 7.5)), (28.4, (0.0, 13.0, 5.0)), (29.9, (0.0, 13.0, 2.3))])


def b4_stop(lv, side=11.0, drop=-1.2):
    p = at_level(lv)
    rv = Vector((p.x - HT.x, p.y - HT.y, 0.0))
    dflt = Vector((-0.62, -0.78, 0.0))
    d = (dflt + rv.normalized() * min(1.0, rv.length / 2.5)).normalized() if rv.length > 1e-3 else dflt
    return p + d * side + Vector((0, 0, drop))


b4_keys = [(29.9, B3(29.9))]
b4_look = [(29.9, B3L(29.9))]
for k in range(5):
    b4_keys.append((Q_AT[k] + 0.3, b4_stop(k + 1.0)))
    b4_look.append((Q_AT[k] + 0.3, at_level(k + 1.0) + Vector((0, 0, 0.6))))
# after the leaf: pull back to the whole tree with the orb at its top, then rise with the orb to the line of three
b4_keys += [(T_LEAF + 0.4, b4_stop(PATH[-1][1], 11.5, -0.8)), (46.8, Vector((-15.5, -14.0, 16.5)))]
b4_look += [(T_LEAF + 0.4, leaf_pt), (46.8, Vector((0.0, 11.0, 13.2)))]
B4, B4L = Spline(b4_keys), Spline(b4_look)
B5 = Spline([(46.8, (-15.5, -14.0, 16.5)), (49.0, (-11.0, -19.0, 22.5)), (50.0, (-3.0, -18.5, 30.0)), (51.6, tuple(CAM_B5)),
             (60.0, (-1.0, -27.0, 34.0))])
B5L = Spline([(46.8, (0.0, 11.0, 13.2)), (49.0, (-1.0, 12.0, 15.0)), (50.0, (0.0, 30.0, 10.0)), (51.6, (0.0, 62.0, 5.0)),
              (60.0, (0.0, 64.0, 6.0))])


def seg(t, parts):
    for t1, f in parts:
        if t <= t1:
            return f(t)
    return parts[-1][1](t)


cpos = lambda t: seg(t, [(8.0, B1), (21.0, B2), (29.9, B3), (46.8, B4), (T_END, B5)])
clook = lambda t: seg(t, [(8.0, B1L), (21.0, B2L), (29.9, B3L), (46.8, B4L), (T_END, B5L)])
lens = Scalar([(0, 40), (8, 35), (13.4, 38), (16.6, 38), (19.6, 40), (23.4, 30), (26.6, 31), (28.4, 33), (29.9, 34), (32.0, 36), (44.0, 36),
               (46.8, 32), (49.0, 33), (50.0, 34), (51.6, 35), (60, 35)])
fstop = Scalar([(0, 2.4), (8, 3.2), (10.8, 5.6), (13.4, 4.0), (21, 4.0), (23.4, 8.0), (29.9, 3.2), (33, 3.6), (44, 3.6), (48, 6.0), (51.6, 8.0), (60, 8.0)])


def cfocus(t):
    if t < 4.0:
        return Vector((0.0, -0.8, 0.62)).lerp(Vector((0.0, 1.0, 0.8)), smooth(win(t, 2.0, 4.0)))
    if t < 21.0:
        return Vector((0.0, 1.0, 0.8)).lerp(Vector((0.0, ROWY, 2.8)), smooth(win(t, 4.0, 7.5))).lerp(ORB_O, smooth(win(t, 17.0, 19.0)))
    if t < 48.0:
        return orb_pos(t)
    return LINE["unplanted"].lerp(LINE["planted"], 0.5)


cam.shoot(cpos, clook, lens, fstop, cfocus, 0.0, T_END)
print("keys made linear:", lib.linearize())

# ================================================================ labels (scripts/89_demo_v2.py draws them)
A = lib.Anchors()
labels = {}


def lab(name, title, sub, fn):
    labels[name] = {"t": title, "s": sub}
    A.add(name, fn)


fmt = lambda d: d.strftime("%b ") + str(d.day)
# the rows are labelled at their far end (the beads fill in toward the label, never under it)
lab("row_leaf", "Leaf echo", "HV, every pass", lambda t: (Vector((XS + 0.55, ROWY, LEAFZ)), smooth(win(t, 1.6, 2.2)) * (1 - smooth(win(t, 9.0, 9.6)))))
lab("row_soil", "Soil echo", "HH, every pass", lambda t: (Vector((XS + 0.55, ROWY, SOILZ)), smooth(win(t, 1.8, 2.4)) * (1 - smooth(win(t, 9.0, 9.6)))))
labels["row_leaf"]["side"] = labels["row_soil"]["side"] = "r"
lab("pass", "", "", lambda t: (Vector((XK[min(17, max(0, sum(1 for tp in T_PASS if tp <= t) - 1))], ROWY, LEAFZ + 0.55)),
                               smooth(win(t, 1.0, 1.3)) * (1 - smooth(win(t, 7.0, 7.6)))))
lab("typical", "The typical field nearby", "its median, every pass", lambda t: (Vector((XS + 0.5, ROWY, LEAFZ)), smooth(win(t, 12.0, 12.6)) * (1 - smooth(win(t, 16.6, 17.2)))))
for k, d in enumerate(DATES):
    if d.strftime("%m%d") in ("0523", "0722"):
        v = HERO["leafR"][k]
        lab("leaf_" + d.strftime("%m%d"), f"{fmt(d)}: {v:+.1f} dB", "leaf echo vs the neighbors",
            lambda t, k=k: (bead_pos("leaf", k, max(t, 14.0)), smooth(win(t, 14.6, 15.2)) * (1 - smooth(win(t, 16.6, 17.2)))))
labels["leaf_0523"].update(side="l", lift=105)        # the dB callouts stand above the rows, clear of the beads
labels["leaf_0722"].update(side="r", lift=150)
lab("orb", "107 numbers about this field", "cyan: compared with its neighbors",
    lambda t: (ORB_O + Vector((1.1, 0, 0.3)), smooth(win(t, 19.0, 19.6)) * (1 - smooth(win(t, 21.2, 21.8)))))
labels["orb"]["side"] = "r"
lab("scan", "Jun 30 photo", "Sentinel-2", lambda t: (Vector((-16.0, scan_x(t), 1.8)), smooth(win(t, 21.9, 22.3)) * (1 - smooth(win(t, 24.1, 24.6)))))
labels["scan"].update(side="r", lift=52)               # the text above the bright line, not on it


def pick_anchor(cands, t0, t1, box, aim):
    return lib.pick_anchor(cam, cands, t0, t1, box, aim)


ex_pt = pick_anchor([t_["c"] + Vector((0, 0, 0.1)) for t_ in tiles if t_["ex"]], 23.6, 26.9, (0.05, 0.3, 0.6, 0.86), (0.3, 0.62))
assert ex_pt is not None, "no photo example stays on screen for its label"
lab("examples", "Examples of “unplanted”", "3,092 of 53,335 fields", lambda t: (ex_pt, smooth(win(t, 23.6, 24.2)) * (1 - smooth(win(t, 26.4, 27.0)))))
forest_pt = pick_anchor([Vector((x, y, z)) for x in range(-60, 61, 5) for y in range(32, 91, 6) for z in (9.0, 12.0, 15.0)],
                        26.4, 29.0, (0.25, 0.08, 0.42, 0.3), (0.34, 0.18))     # tree 1's crown fills the width at 27.6 s
assert forest_pt is not None, "no point of the forest stays clear for its label"
lab("forest", "400 trees", "grown from the examples", lambda t: (forest_pt, smooth(win(t, 26.4, 27.0)) * (1 - smooth(win(t, 29.0, 29.6)))))
labels["forest"]["side"] = "l"
print(f"labels: examples at {tuple(round(c, 1) for c in ex_pt)}, forest at {tuple(round(c, 1) for c in forest_pt)}")
for k, st in enumerate(HERO["steps1"]):
    nid = path_ids[k]
    tq = Q_AT[k] + 0.3                     # beside the orb, just outside its gate (to the camera's right)
    right = (clook(tq) - cpos(tq)).normalized().cross(Vector((0, 0, 1))).normalized()
    off = right * (0.95 * HS * 0.86 ** k + 0.45) + Vector((0, 0, 0.25))
    lab(f"q{k + 1}", st["q"], f"below {st['lt']:.1f} dB?   this field: {st['v']:.1f}  →  {st['a']}",
        lambda t, nid=nid, k=k, off=off: (HG["P"][nid] + off, smooth(win(t, Q_AT[k] - 0.2, Q_AT[k] + 0.1)) * (1 - smooth(win(t, Q_LEAVE[k] + 0.3, Q_LEAVE[k] + 0.7)))))
    labels[f"q{k + 1}"]["side"] = "r"
_r = (clook(T_LEAF + 0.4) - cpos(T_LEAF + 0.4)).normalized().cross(Vector((0, 0, 1))).normalized()
leaf_lab_pt = leaf_pt + _r * 1.35 + Vector((0, 0, 0.15))           # beside the orb at the leaf, not on it
lab("leaf", "Tree 1 nudges the chance up", "", lambda t: (leaf_lab_pt, smooth(win(t, T_LEAF + 0.2, T_LEAF + 0.6)) * (1 - smooth(win(t, 46.6, 47.4)))))
labels["leaf"]["side"] = "r"
for e in EX:
    lab("orb_" + e["key"], e["title"], "", lambda t, e=e: (LINE[e["key"]] + Vector((0, 0, -2.3)), smooth(win(t, 51.0, 51.6))))
    lab("pct_" + e["key"], "", "", lambda t, e=e: (LINE[e["key"]] + Vector((0, 0, 2.2)), smooth(win(t, 51.0, 51.6))))
OUT.mkdir(parents=True, exist_ok=True)
anc = OUT / "anchors.json"
A.write(cam, anc, 0.0, T_END)
j = json.loads(anc.read_text())
j["labels"] = labels
j["values"] = {"pct_" + e["key"]: [round(chance(e, f / FPS) * 100, 1) for f in range(int(T_END * FPS) + 1)] for e in EX}
j["passes"] = {"t": T_PASS, "d": [fmt(d) for d in DATES]}
j["values"]["tree"] = [int(c01((f / FPS - T_WAVE0) / (T_WAVE1 - T_WAVE0)) * 400) for f in range(int(T_END * FPS) + 1)]
anc.write_text(json.dumps(j, separators=(",", ":")))
print("anchors ->", anc)

# ================================================================ render
for nm in [x for x in O.get("hide", "").split(",") if x]:        # (for tests) leave named objects out
    for ob in bpy.data.objects:
        if ob.name.startswith(nm):
            if ob.animation_data:
                ob.animation_data_clear()
            ob.hide_render = True
if "save" in O:
    bpy.ops.wm.save_as_mainfile(filepath=str(lib.DATA / "world.blend"), copy=True)
if "at" in O:
    for t in [float(x) for x in O["at"].split(",")]:
        f = int(round(t * FPS))
        sc.frame_set(f)
        sc.render.filepath = str(OUT / f"t{t:05.1f}.png")
        bpy.ops.render.render(write_still=True)
        print(f"rendered t={t}", flush=True)
elif "from" in O:
    lib.render(OUT, float(O["from"]), float(O.get("to", T_END)), step=int(O.get("step", 1)))
