"""Shot B6 of the demo video's film (Blender 5.2, Cycles on the Mac's GPU): every field adds up to the county.

All 6,988 corn and soybean fields of Dickey County, ND as a mosaic (each tile's area = the field's acres; the layout is
an illustration, not a map), each glowing purple by the real chance the model gave it (the model which never saw
Dickey). Light rises from every field in proportion to chance x acres and gathers into "8.4%": the acre-weighted
average of the chances, the county estimate on the site (farmers reported 12.8%).

  Blender -b --factory-startup --python-exit-code 1 -P scripts/film_scene/county.py -- [--test --at 1,4,8]
          [--from 0 --to 11] [--samples 80] [--out DIR] [--save]
"""
import json
import math
import pathlib
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import lib  # noqa: E402
from lib import (FPS, PURPLE, WHITE, Scalar, Spline, glow_keys, keys, lerp, lin, smooth, smoother, value_keys, win)  # noqa: E402

O = lib.opts()
TEST = "test" in O
W, H = (960, 540) if TEST else (1920, 1080)
W, H = int(O.get("w", W)), int(O.get("h", H))
SAMPLES = int(O.get("samples", 24 if TEST else 80))
T_END = 11.0
OUT = pathlib.Path(O.get("out", lib.DATA / ("film_test" if TEST else "film") / "county"))
D = lib.film_data()
P = D["dickey"]["p"]
A = D["dickey"]["acres"]
SHARE = sum(p * a for p, a in zip(P, A)) / sum(A)
assert abs(SHARE - 0.0842) < 0.0005, SHARE
rnd = lib.rng(21)

lib.reset()
sc = lib.setup(T_END, W, H, SAMPLES)
lib.compositor(mist_start=70, mist_depth=160, bloom=0.4, threshold=1.0, size=0.6)
lib.floor()
key_l = lib.area_light("key", (-30, -40, 40), (0, 0, 0), 30, 9000, (0.93, 0.96, 1.0))
key_l.visible_glossy = False
rim_l = lib.area_light("rim", (20, 60, 18), (0, 0, 2), 24, 9000, (0.75, 0.85, 1.0))
rim_l.visible_glossy = False         # its reflection in the black floor showed as a grey panel on the horizon

# ================================================================ the mosaic: 64 blocks of equal acres, squarified inside
NB = 8
CW, CD = 76.0, 64.0                                     # the county's footprint (m)
order = sorted(range(len(A)), key=lambda i: -A[i])
blocks, tot = [[] for _ in range(NB * NB)], [0.0] * (NB * NB)
for i in order:                                         # biggest first, into the emptiest block: equal totals
    b = min(range(NB * NB), key=lambda k: tot[k])
    blocks[b].append(i)
    tot[b] += A[i]


def squarify(vals, x, y, w, h):
    """Bruls et al. squarified treemap; vals sorted descending and summing to w*h. Returns rects in order."""
    out = []

    def worst(row, side):
        s = sum(row)
        return max(max(side * side * r / (s * s), (s * s) / (side * side * r)) for r in row)

    def place(row, x, y, w, h):
        s = sum(row)
        if w >= h:
            dw, yy = s / h, y
            for r in row:
                out.append((x, yy, dw, r / dw))
                yy += r / dw
            return x + dw, y, w - dw, h
        dh, xx = s / w, x
        for r in row:
            out.append((xx, y, r / dh, dh))
            xx += r / dh
        return x, y + dh, w, h - dh

    row, i = [], 0
    while i < len(vals):
        side = min(w, h)
        if not row or worst(row + [vals[i]], side) <= worst(row, side):
            row.append(vals[i])
            i += 1
        else:
            x, y, w, h = place(row, x, y, w, h)
            row = []
    if row:
        place(row, x, y, w, h)
    return out


ROAD = 0.55
bw, bd = CW / NB, CD / NB
tiles = []
for b, ids in enumerate(blocks):
    bx, by = -CW / 2 + (b % NB) * bw + ROAD / 2, -CD / 2 + (b // NB) * bd + ROAD / 2
    iw, ih = bw - ROAD, bd - ROAD
    ids = sorted(ids, key=lambda i: -A[i])
    k = iw * ih / sum(A[i] for i in ids)
    for i, (x, y, w, h) in zip(ids, squarify([A[i] * k for i in ids], bx, by, iw, ih)):
        tiles.append((i, x, y, w, h))
GAP = 0.05
bm = bmesh.new()
L_p, L_r = bm.faces.layers.float.new("p"), bm.faces.layers.float.new("r")
for i, x, y, w, h in tiles:
    x0, y0, x1, y1 = x + GAP, y + GAP, x + w - GAP, y + h - GAP
    if x1 - x0 < 0.02 or y1 - y0 < 0.02:
        continue
    hgt = 0.22 + 0.06 * rnd.random()
    vs = [bm.verts.new((xx, yy, z)) for z in (0.0, hgt) for (xx, yy) in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    rr = math.hypot((x0 + x1) / 2, (y0 + y1) / 2)
    for idx in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
        f = bm.faces.new([vs[j] for j in idx])
        f[L_p], f[L_r] = P[i], rr
me = bpy.data.meshes.new("mosaic")
bm.to_mesh(me)
bm.free()
mosaic = lib.link(bpy.data.objects.new("mosaic", me))
print(f"mosaic: {len(tiles)} fields in {NB * NB} blocks; acre-weighted chance {SHARE:.4f}")

# tiles: dark, then lit outward from the centre; purple light by the field's chance, which drains into the number
m, nt, out = lib.new_mat("mosaic")
Nn, Lk = nt.nodes, nt.links
ap = lib.attr(nt, "p", "GEOMETRY").outputs["Fac"]
ar = lib.attr(nt, "r", "GEOMETRY").outputs["Fac"]
pr = Nn.new("ShaderNodeBsdfPrincipled")
pr.inputs["Base Color"].default_value = lin("#1a2419")
pr.inputs["Roughness"].default_value = 0.7
R = value_keys(nt, "reveal", lambda t: lerp(6.0, 70.0, smoother(win(t, 0.0, 1.5))), 0, 1.6)
on = lib.math_node(nt, "DIVIDE", lib.math_node(nt, "SUBTRACT", R, ar), 5.0, clamp=True)
drain = value_keys(nt, "drain", lambda t: round(1 - 0.55 * smooth(win(t, 2.4, 7.0)), 4), 0, 7.2)
glow = lib.math_node(nt, "MULTIPLY", lib.math_node(nt, "MULTIPLY", lib.math_node(nt, "POWER", ap, 1.15), on), drain)
vp = Nn.new("ShaderNodeVectorMath")
vp.operation = "SCALE"
vp.inputs[0].default_value = lin(PURPLE)[:3]
Lk.new(lib.math_node(nt, "MULTIPLY", glow, 3.2), vp.inputs["Scale"])
Lk.new(vp.outputs[0], pr.inputs["Emission Color"])
pr.inputs["Emission Strength"].default_value = 1.0
black = Nn.new("ShaderNodeEmission")
black.inputs["Strength"].default_value = 0.0
Lk.new(lib.mix_shader(nt, on, black.outputs[0], pr.outputs[0]), out.inputs["Surface"])
me.materials.append(m)

# ================================================================ the number
NUM_C = Vector((0.0, 6.0, 15.0))
font = bpy.data.fonts.load("/System/Library/Fonts/SFNS.ttf", check_existing=True)


def text(name, body, size, extrude, bevel):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body, cu.font, cu.size = body, font, size
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.extrude, cu.bevel_depth, cu.bevel_resolution = extrude, bevel, 2
    cu.offset = 0.06
    ob = lib.link(bpy.data.objects.new(name, cu))
    ob.rotation_euler = (math.pi / 2, 0, 0)
    ob.location = NUM_C
    return ob


num = text("number", f"{SHARE * 100:.1f}%", 11.0, 0.45, 0.05)
num_m = lib.emit_mat("number", WHITE, 2.2)
num.data.materials.append(num_m)
glow_keys(num, lambda t: smooth(win(t, 6.0, 7.6)), 0, 7.7)

# where the light lands: points on the number's front face (sampled by area)
flat = text("number_flat", f"{SHARE * 100:.1f}%", 11.0, 0.0, 0.0)
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
ev = flat.evaluated_get(dg)
fm = ev.to_mesh()
fm.calc_loop_triangles()
mw = flat.matrix_world.copy()
tris = []
for lt in fm.loop_triangles:
    a, b, c = (mw @ fm.vertices[v].co for v in lt.vertices)
    tris.append((a, b, c, ((b - a).cross(c - a)).length / 2))
ev.to_mesh_clear()
bpy.data.objects.remove(flat)
area_tot = sum(t[3] for t in tris)
cum, acc = [], 0.0
for t in tris:
    acc += t[3]
    cum.append(acc)


def on_number():
    import bisect
    k = bisect.bisect_left(cum, rnd.random() * area_tot)
    a, b, c, _ = tris[min(k, len(tris) - 1)]
    u, v = rnd.random(), rnd.random()
    if u + v > 1:
        u, v = 1 - u, 1 - v
    return a + (b - a) * u + (c - a) * v + Vector((0, rnd.uniform(-0.25, 0.25), 0))


# ================================================================ light from every field, in proportion to chance x acres
NP = 26000
weight = [P[i] * A[i] for i, *_ in tiles]
per = NP / sum(weight)
rows = []
for (i, x, y, w, h), wt in zip(tiles, weight):
    n = int(wt * per)
    n += 1 if rnd.random() < wt * per - n else 0
    for _ in range(n):
        p0 = Vector((x + w * rnd.uniform(0.15, 0.85), y + h * rnd.uniform(0.15, 0.85), 0.32))
        d = math.hypot(x + w / 2, y + h / 2)
        t0 = 2.3 + 2.6 * rnd.random() + 0.012 * d
        rows.append({"p0": p0, "p1": on_number(), "t0": t0, "dur": 2.0 + 0.9 * rnd.random(), "arc": 3.0 + 4.0 * rnd.random(),
                     "r": 0.06, "ta": t0 - 0.35})
lib.particles("light", rows, lib.particle_mat("light", "#d6a6ff", 3.2))
print(f"light: {len(rows)} particles")

# ================================================================ camera
cam = lib.Camera(35.0)
cpos = Spline([(0.0, (0.0, -36.0, 40.0)), (4.0, (0.0, -56.0, 27.0)), (8.0, (0.0, -64.0, 18.5)), (T_END, (0.0, -66.0, 18.0))])
clook = Spline([(0.0, (0.0, 2.0, 0.0)), (4.0, (0.0, 6.0, 7.5)), (8.0, (0.0, 5.0, 11.5)), (T_END, (0.0, 5.0, 11.6))])
cam.shoot(cpos, clook, lambda t: 35.0, lambda t: 9.0, lambda t: Vector((0, 0, 2)).lerp(NUM_C, smooth(win(t, 2.0, 6.0))), 0.0, T_END)
print("keys made linear:", lib.linearize())

# ================================================================ labels
Anc = lib.Anchors()
labels = {}


def lab(name, title, sub, fn):
    labels[name] = {"t": title, "s": sub}
    Anc.add(name, fn)


fields_pt = lib.pick_anchor(cam, [Vector((x, y, 0.35)) for x in range(-36, 37, 3) for y in range(-30, 31, 3)],
                            1.2, 5.2, (0.08, 0.22, 0.42, 0.62), (0.2, 0.42))
assert fields_pt is not None, "no point of the mosaic stays on screen for its label"
print(f"labels: fields at {tuple(round(c, 1) for c in fields_pt)}")
lab("fields", "6,988 fields in Dickey County", "glowing by the chance each was never planted",
    lambda t: (fields_pt, smooth(win(t, 1.2, 1.8)) * (1 - smooth(win(t, 4.6, 5.2)))))
labels["fields"].update(side="r", pill=True)          # over the bright mosaic: on a dark pill
lab("flow", "Each field's chance × its acres", "", lambda t: (Vector((10.0, 0.0, 7.0)), smooth(win(t, 3.0, 3.6)) * (1 - smooth(win(t, 6.0, 6.6)))))
labels["flow"]["pill"] = True
lab("number", "of Dickey County's corn and soybean acres, estimated", "Farmers reported 12.8%",
    lambda t: (NUM_C + Vector((0, 0, -7.4)), smooth(win(t, 7.0, 7.6))))
labels["number"]["center"] = True                     # a line under the number, not a pointer to empty space
OUT.mkdir(parents=True, exist_ok=True)
anc = OUT / "anchors.json"
Anc.write(cam, anc, 0.0, T_END)
j = json.loads(anc.read_text())
j["labels"] = labels
anc.write_text(json.dumps(j, separators=(",", ":")))

if "save" in O:
    bpy.ops.wm.save_as_mainfile(filepath=str(lib.DATA / "county.blend"), copy=True)
if "at" in O:
    for t in [float(x) for x in O["at"].split(",")]:
        sc.frame_set(int(round(t * FPS)))
        sc.render.filepath = str(OUT / f"t{t:05.1f}.png")
        bpy.ops.render.render(write_still=True)
        print(f"rendered t={t}", flush=True)
elif "from" in O:
    lib.render(OUT, float(O["from"]), float(O.get("to", T_END)), step=int(O.get("step", 1)))
