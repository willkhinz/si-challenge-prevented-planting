"""Shared set-up for the demo video's Blender film (Blender 5.2, Cycles on the Mac's GPU).

world.py renders shots B1-B5 as one continuous take; county.py renders B6. This module has the render settings, the
black studio, the materials (all of them fade and glow per object, so one material serves many objects), keyframing,
camera moves, glowing particle flights (geometry nodes, timed by the scene clock) and the label anchors which
scripts/89_demo_v2.py draws text at.

Time is in seconds: frame = t * 30, frame 0 is t = 0.
"""
import json
import math
import pathlib
import random
import sys

import bpy
from mathutils import Quaternion, Vector

ROOT = pathlib.Path(__file__).resolve().parents[2]
DATA = ROOT / "data/interim/arbiter_video_v2"
FPS = 30


def opts():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    o, i = {}, 0
    while i < len(argv):
        k = argv[i].lstrip("-")
        if i + 1 < len(argv) and not argv[i + 1].startswith("--"):
            o[k] = argv[i + 1]
            i += 2
        else:
            o[k] = "1"
            i += 1
    return o


def film_data():
    return json.loads((DATA / "film_data.json").read_text())


# ---------------------------------------------------------------- colour (the site's Apple colours; never red)
def lin(h, k=1.0):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return (c[0] * k, c[1] * k, c[2] * k, 1.0)


BLUE, GREEN, CYAN, PURPLE, WHITE, GREY = "#2997ff", "#30d158", "#64d2ff", "#bf5af2", "#f5f5f7", "#8e8e93"


# ---------------------------------------------------------------- easing
def c01(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def smooth(x):
    x = c01(x)
    return x * x * (3 - 2 * x)


def smoother(x):
    x = c01(x)
    return x * x * x * (x * (6 * x - 15) + 10)


def out_cubic(x):
    x = c01(x)
    return 1 - (1 - x) ** 3


def in_cubic(x):
    x = c01(x)
    return x ** 3


def win(t, a, b):
    return c01((t - a) / (b - a)) if b > a else float(t >= a)


def lerp(a, b, u):
    return a + (b - a) * u


def vlerp(a, b, u):
    return Vector(a).lerp(Vector(b), u)


def pulse(t, t0, rise=0.08, decay=0.5):
    """0 before t0, up to 1 over `rise`, then back down over `decay` (a flash)."""
    if t < t0:
        return 0.0
    if t < t0 + rise:
        return smooth((t - t0) / rise)
    return math.exp(-(t - t0 - rise) / decay * 3.0)


class Spline:
    """Smooth path through timed keys (cubic Hermite, tangents from the neighbours; zero speed at both ends)."""

    def __init__(self, keys):
        self.k = [(float(t), Vector(v)) for t, v in keys]

    def __call__(self, t):
        k = self.k
        if t <= k[0][0]:
            return k[0][1].copy()
        if t >= k[-1][0]:
            return k[-1][1].copy()
        i = max(j for j in range(len(k) - 1) if k[j][0] <= t)
        (t0, p0), (t1, p1) = k[i], k[i + 1]
        dt = t1 - t0

        def tan(j):
            if j == 0 or j == len(k) - 1:
                return Vector((0, 0, 0))
            return (k[j + 1][1] - k[j - 1][1]) / (k[j + 1][0] - k[j - 1][0])

        m0, m1 = tan(i) * dt, tan(i + 1) * dt
        s = (t - t0) / dt
        h00, h10, h01, h11 = 2 * s ** 3 - 3 * s ** 2 + 1, s ** 3 - 2 * s ** 2 + s, -2 * s ** 3 + 3 * s ** 2, s ** 3 - s ** 2
        return h00 * p0 + h10 * m0 + h01 * p1 + h11 * m1


class Scalar(Spline):
    def __init__(self, keys):
        super().__init__([(t, (v, 0, 0)) for t, v in keys])

    def __call__(self, t):
        return super().__call__(t).x


# ---------------------------------------------------------------- scene
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"


def gpu():
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    bpy.context.scene.cycles.device = "GPU"


def setup(t_end, w=1920, h=1080, samples=128, blur=True):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    gpu()
    cy = sc.cycles
    cy.samples = samples
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.01
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    cy.denoising_use_gpu = True
    cy.max_bounces, cy.diffuse_bounces, cy.glossy_bounces = 8, 2, 4
    cy.transmission_bounces, cy.transparent_max_bounces, cy.volume_bounces = 8, 64, 0
    cy.caustics_reflective = cy.caustics_refractive = False
    cy.blur_glossy = 1.0
    sc.cycles_curves.shape = "THICK"
    sc.cycles_curves.subdivisions = 3
    sc.render.fps = FPS
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.resolution_percentage = 100
    sc.render.use_motion_blur = blur
    sc.render.motion_blur_shutter = 0.5
    sc.render.use_persistent_data = True
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "Standard"         # the site's colours as they are, no tone curve
    sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.color_depth = "8"
    sc.frame_start, sc.frame_end = 0, int(round(t_end * FPS))
    w_ = bpy.data.worlds.new("world")
    sc.world = w_
    bg = w_.node_tree.nodes.get("Background") or w_.node_tree.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0, 0, 0, 1)
    bg.inputs["Strength"].default_value = 0.0
    sc.view_layers[0].use_pass_mist = True
    return sc


def compositor(mist_start=40.0, mist_depth=160.0, bloom=0.5, threshold=0.9, size=0.6):
    """Far things fade into the black (mist), then a soft glow around the brightest things."""
    sc = bpy.context.scene
    ms = sc.world.mist_settings
    ms.start, ms.depth, ms.falloff = mist_start, mist_depth, "QUADRATIC"
    ng = bpy.data.node_groups.new("comp", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    N, L = ng.nodes, ng.links
    sc.compositing_node_group = ng
    sc.render.use_compositing = True
    rl = N.new("CompositorNodeRLayers")
    inv = N.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    L.new(rl.outputs["Mist"], inv.inputs[1])
    mul = N.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    L.new(rl.outputs["Image"], mul.inputs[6])
    L.new(inv.outputs[0], mul.inputs[7])
    g = N.new("CompositorNodeGlare")
    for key, vals in (("Type", ("BLOOM", "Bloom")), ("Quality", ("HIGH", "High"))):
        for v in vals:
            try:
                g.inputs[key].default_value = v
                break
            except (TypeError, ValueError):
                pass
    g.inputs["Threshold"].default_value = threshold
    g.inputs["Strength"].default_value = bloom
    g.inputs["Size"].default_value = size
    out = N.new("NodeGroupOutput")
    L.new(mul.outputs[2], g.inputs["Image"])
    L.new(g.outputs["Image"], out.inputs[0])
    return g


def link(ob, coll=None):
    (coll or bpy.context.scene.collection).objects.link(ob)
    return ob


def area_light(name, loc, look, size, energy, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.size, ld.energy, ld.color = size, energy, color
    ob = link(bpy.data.objects.new(name, ld))
    ob.location = loc
    ob.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    ob.visible_camera = False          # light the scene and show in reflections, but never as a panel in the picture
    return ob


# ---------------------------------------------------------------- keyframes
def key(owner, path, value, frame):
    if path.startswith('["'):
        owner[path[2:-2]] = value
    else:
        setattr(owner, path, value)
    owner.keyframe_insert(path, frame=frame)


def keys(owner, path, fn, t0, t1, step=1):
    """Key `path` on every frame from t0 to t1 with value fn(t); inside a run of equal values only its two ends are
    keyed (linear keys then hold the value exactly)."""
    f0, f1 = int(math.floor(t0 * FPS)), int(math.ceil(t1 * FPS))
    last, skipped = None, None
    for f in range(f0, f1 + 1, step):
        v = fn(f / FPS)
        vv = tuple(v) if hasattr(v, "__len__") else v
        if last is not None and vv == last and f != f1:
            skipped = (f, v)
            continue
        if skipped is not None:
            key(owner, path, skipped[1], skipped[0])
            skipped = None
        key(owner, path, v, f)
        last = vv


def linearize():
    """Every keyframe linear (the preference isn't honoured by keyframe_insert in 5.2): the scene clock in the
    materials must run at exactly one second per second, and per-frame keys must not overshoot."""
    n = 0
    for act in bpy.data.actions:
        for layer in act.layers:
            for strip in layer.strips:
                for cb in strip.channelbags:
                    for fc in cb.fcurves:
                        for kp in fc.keyframe_points:
                            kp.interpolation = "LINEAR"
                            n += 1
    return n


def value_keys(nt, name, fn, t0, t1):
    """A Value node in a material whose output follows fn(t) (keyed frame by frame)."""
    v = nt.nodes.new("ShaderNodeValue")
    v.name = v.label = name
    keys(v.outputs[0], "default_value", fn, t0, t1)
    return v.outputs[0]


def glow_keys(ob, fn, t0, t1, name="glow"):
    ob[name] = fn(t0)
    keys(ob, f'["{name}"]', lambda t: round(fn(t), 4), t0, t1)


def value_node_clock(nt, name="clock", t_end=120.0):
    """A Value node in a node tree which holds the scene time in seconds (keyed linearly, so it extrapolates)."""
    v = nt.nodes.new("ShaderNodeValue")
    v.name = v.label = name
    sock = v.outputs[0]
    sock.default_value = 0.0
    sock.keyframe_insert("default_value", frame=0)
    sock.default_value = t_end
    sock.keyframe_insert("default_value", frame=int(t_end * FPS))
    return sock


# ---------------------------------------------------------------- materials
def new_mat(name):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    return m, nt, nt.nodes.new("ShaderNodeOutputMaterial")


def attr(nt, name, kind="OBJECT"):
    a = nt.nodes.new("ShaderNodeAttribute")
    a.attribute_type, a.attribute_name = kind, name
    return a


def math_node(nt, op, a=None, b=None, clamp=False):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    n.use_clamp = clamp
    for i, x in enumerate((a, b)):
        if x is None:
            continue
        if isinstance(x, (int, float)):
            n.inputs[i].default_value = x
        else:
            nt.links.new(x, n.inputs[i])
    return n.outputs[0]


def mix_shader(nt, fac, a, b):
    mx = nt.nodes.new("ShaderNodeMixShader")
    if isinstance(fac, (int, float)):
        mx.inputs["Fac"].default_value = fac
    else:
        nt.links.new(fac, mx.inputs["Fac"])
    nt.links.new(a, mx.inputs[1])
    nt.links.new(b, mx.inputs[2])
    return mx.outputs[0]


def emit_mat(name, color, strength=4.0, prop="glow", fade_k=4.0):
    """Pure light. Brightness = strength x the object's `glow`; nearly see-through when glow is small."""
    m, nt, out = new_mat(name)
    g = attr(nt, prop).outputs["Fac"]
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = lin(color) if isinstance(color, str) else color
    nt.links.new(math_node(nt, "MULTIPLY", g, strength), em.inputs["Strength"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    nt.links.new(mix_shader(nt, math_node(nt, "MULTIPLY", g, fade_k, clamp=True), tr.outputs[0], em.outputs[0]),
                 out.inputs["Surface"])
    return m


def glass_mat(name, tint="#dfe9ff", rough=0.06, prop="alpha", emit=None, emit_k=0.0, ior=1.45):
    """Clear glass, faded in and out by the object's `alpha`; an optional faint inner light."""
    m, nt, out = new_mat(name)
    pr = nt.nodes.new("ShaderNodeBsdfPrincipled")
    pr.inputs["Base Color"].default_value = lin(tint)
    pr.inputs["Roughness"].default_value = rough
    pr.inputs["IOR"].default_value = ior
    pr.inputs["Transmission Weight"].default_value = 1.0
    if emit:
        pr.inputs["Emission Color"].default_value = lin(emit)
        pr.inputs["Emission Strength"].default_value = emit_k
    a = attr(nt, prop).outputs["Fac"]
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    nt.links.new(mix_shader(nt, a, tr.outputs[0], pr.outputs[0]), out.inputs["Surface"])
    return m


def solid_mat(name, color, rough=0.5, metal=0.0, prop=None):
    m, nt, out = new_mat(name)
    pr = nt.nodes.new("ShaderNodeBsdfPrincipled")
    pr.inputs["Base Color"].default_value = lin(color) if isinstance(color, str) else color
    pr.inputs["Roughness"].default_value = rough
    pr.inputs["Metallic"].default_value = metal
    if prop:
        a = attr(nt, prop).outputs["Fac"]
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        nt.links.new(mix_shader(nt, a, tr.outputs[0], pr.outputs[0]), out.inputs["Surface"])
    else:
        nt.links.new(pr.outputs[0], out.inputs["Surface"])
    return m, nt, pr


def floor(size=900.0, color=(0.004, 0.004, 0.0045, 1), rough=0.32):
    """The black studio floor: a dark, slightly glossy plane which keeps soft reflections of the lights in it."""
    import bmesh
    me = bpy.data.meshes.new("floor")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=size / 2)
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new("floor", me))
    m, nt, pr = solid_mat("floor", color, rough=rough)
    pr.inputs["Specular IOR Level"].default_value = 0.35
    me.materials.append(m)
    return ob


# ---------------------------------------------------------------- objects
def sphere(name, r, loc=(0, 0, 0), mat=None, seg=32):
    import bmesh
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=r)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me))
    ob.location = loc
    if mat:
        me.materials.append(mat)
    return ob


def torus(name, R, r, mat=None, seg=96, rseg=12):
    import bmesh
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    verts = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        row = []
        for j in range(rseg):
            b = 2 * math.pi * j / rseg
            row.append(bm.verts.new(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b))))
        verts.append(row)
    for i in range(seg):
        for j in range(rseg):
            f = bm.faces.new((verts[i][j], verts[(i + 1) % seg][j], verts[(i + 1) % seg][(j + 1) % rseg], verts[i][(j + 1) % rseg]))
            f.smooth = True
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me))
    if mat:
        me.materials.append(mat)
    return ob


def box(name, size, loc=(0, 0, 0), mat=None, bevel=0.0):
    import bmesh
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me))
    ob.location = loc
    if mat:
        me.materials.append(mat)
    if bevel:
        b = ob.modifiers.new("bevel", "BEVEL")
        b.width, b.segments, b.limit_method = bevel, 3, "ANGLE"
    return ob


def empty(name, loc=(0, 0, 0)):
    ob = link(bpy.data.objects.new(name, None))
    ob.location = loc
    return ob


def hair(name, strands, radius, mat, attrs_point=None, attrs_curve=None, kind="CATMULL_ROM"):
    """A Curves (hair) object: one strand per list of points; Cycles draws them as round tubes. attrs_* map an
    attribute name to a list of floats (per point, or per strand)."""
    cv = bpy.data.hair_curves.new(name)
    cv.add_curves([len(s) for s in strands])
    flat = [c for s in strands for p in s for c in p]
    cv.position_data.foreach_set("vector", flat)
    rad = cv.attributes.new("radius", "FLOAT", "POINT")
    rr = radius if isinstance(radius, list) else [radius] * len(cv.points)
    rad.data.foreach_set("value", rr)
    # per-strand values are stored on every point of the strand: Cycles' shaders read point attributes on hair
    per_pt = dict(attrs_point or {})
    for k, vals in (attrs_curve or {}).items():
        per_pt[k] = [v for v, s in zip(vals, strands) for _ in s]
    for k, vals in per_pt.items():
        a = cv.attributes.new(k, "FLOAT", "POINT")
        a.data.foreach_set("value", vals)
    cv.set_types(type=kind)
    cv.materials.append(mat)
    return link(bpy.data.objects.new(name, cv))


def tube_union(name, strands, mat, voxel=0.022, seg=18, sub=6):
    """One watertight mesh around many tubes, for glass: strands are lists of (point, radius, lvl); the tubes (Catmull-Rom
    through the points, as Cycles draws hair) and round caps at their ends are merged by a voxel remesh, so there are no
    seams inside the glass where branches meet. Every vertex gets `lvl` from the nearest strand sample."""
    import bmesh
    from mathutils import Matrix, kdtree
    bm = bmesh.new()
    samples = []
    for s in strands:
        P = [Vector(p) for p, _, _ in s]
        R = [r for _, r, _ in s]
        Lv = [lv for _, _, lv in s]
        ext = [P[0] + (P[0] - P[1])] + P + [P[-1] + (P[-1] - P[-2])]
        pts, rads, lvs = [], [], []
        for i in range(len(P) - 1):
            p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
            for k in range(sub):
                u = k / sub
                pts.append(0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u
                                  + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3))
                rads.append(R[i] + (R[i + 1] - R[i]) * u)
                lvs.append(Lv[i] + (Lv[i + 1] - Lv[i]) * u)
        pts.append(P[-1].copy())
        rads.append(R[-1])
        lvs.append(Lv[-1])
        samples += list(zip(pts, lvs))
        n = len(pts)
        T = [(pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized() for i in range(n)]
        nv = T[0].orthogonal().normalized()
        rings = []
        for i in range(n):
            if i:
                nv = (T[i - 1].rotation_difference(T[i]) @ nv).normalized()
            bv = T[i].cross(nv).normalized()
            rings.append([bm.verts.new(pts[i] + (nv * math.cos(a) + bv * math.sin(a)) * rads[i])
                          for a in (2 * math.pi * j / seg for j in range(seg))])
        for i in range(n - 1):
            for j in range(seg):
                bm.faces.new((rings[i][j], rings[i][(j + 1) % seg], rings[i + 1][(j + 1) % seg], rings[i + 1][j]))
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])
        for p, r in ((pts[0], rads[0]), (pts[-1], rads[-1])):
            bmesh.ops.create_icosphere(bm, subdivisions=3, radius=r, matrix=Matrix.Translation(p))
    me = bpy.data.meshes.new(name + "_src")
    bm.to_mesh(me)
    bm.free()
    src = link(bpy.data.objects.new(name + "_src", me))
    rm = src.modifiers.new("remesh", "REMESH")
    rm.mode, rm.voxel_size, rm.adaptivity = "VOXEL", voxel, 0.0
    rm.use_smooth_shade = True
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(src.evaluated_get(dg))
    bpy.data.objects.remove(src)
    bpy.data.meshes.remove(me)
    kd = kdtree.KDTree(len(samples))
    for i, (p, _) in enumerate(samples):
        kd.insert(p, i)
    kd.balance()
    nv_ = len(me2.vertices)
    co = [0.0] * (nv_ * 3)
    me2.vertices.foreach_get("co", co)
    lv = [samples[kd.find((co[3 * i], co[3 * i + 1], co[3 * i + 2]))[1]][1] for i in range(nv_)]
    a = me2.attributes.new("lvl", "FLOAT", "POINT")
    a.data.foreach_set("value", lv)
    me2.shade_smooth()
    me2.materials.append(mat)
    return link(bpy.data.objects.new(name, me2))


# ---------------------------------------------------------------- glowing particles timed by the scene clock
def flight_group(mat):
    """Geometry nodes: every vertex is a particle which waits at p0, flies to p1 (with an arc) from t0 over dur, then
    stays or fades out over `hold` seconds. Writes `u` (0..1 along the flight) and `vis` for the material. One group
    per material (turning a mesh into points drops its material, so the group sets it again)."""
    ng = bpy.data.node_groups.get("flight_" + mat.name)
    if ng:
        return ng
    ng = bpy.data.node_groups.new("flight_" + mat.name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    pts = N.new("GeometryNodeMeshToPoints")
    pts.mode = "VERTICES"
    L.new(gi.outputs[0], pts.inputs["Mesh"])
    clock = N.new("GeometryNodeInputSceneTime").outputs["Seconds"]

    def na(name, dt="FLOAT"):
        n = N.new("GeometryNodeInputNamedAttribute")
        n.data_type = dt
        n.inputs["Name"].default_value = name
        return n.outputs["Attribute"]

    def mth(op, a, b=None, clamp=False):
        n = N.new("ShaderNodeMath")
        n.operation = op
        n.use_clamp = clamp
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                L.new(x, n.inputs[i])
        return n.outputs[0]

    t0, dur, arc, r, hold, ta = na("t0"), na("dur"), na("arc"), na("r"), na("hold"), na("ta")
    u = mth("DIVIDE", mth("SUBTRACT", clock, t0), mth("MAXIMUM", dur, 0.001), clamp=True)
    mr = N.new("ShaderNodeMapRange")
    mr.interpolation_type = "SMOOTHERSTEP"
    L.new(u, mr.inputs["Value"])
    e = mr.outputs["Result"]
    mix = N.new("ShaderNodeMix")
    mix.data_type = "VECTOR"
    L.new(e, mix.inputs["Factor"])
    L.new(na("p0", "FLOAT_VECTOR"), mix.inputs[4])
    L.new(na("p1", "FLOAT_VECTOR"), mix.inputs[5])
    lift = mth("MULTIPLY", mth("MULTIPLY", e, mth("SUBTRACT", 1.0, e)), mth("MULTIPLY", arc, 4.0))
    cz = N.new("ShaderNodeCombineXYZ")
    L.new(lift, cz.inputs["Z"])
    add = N.new("ShaderNodeVectorMath")
    add.operation = "ADD"
    L.new(mix.outputs[1], add.inputs[0])
    L.new(cz.outputs[0], add.inputs[1])
    # seen: from `ta` (fading in over 0.4 s) or from the start of its flight (over the first 12% of it); then, if
    # hold >= 0, it fades out over `hold` seconds after landing
    shown = mth("MAXIMUM", mth("DIVIDE", mth("SUBTRACT", clock, ta), 0.4, clamp=True), mth("DIVIDE", u, 0.12, clamp=True))
    after_t = mth("SUBTRACT", clock, mth("ADD", t0, dur))
    fade = mth("SUBTRACT", 1.0, mth("DIVIDE", after_t, mth("MAXIMUM", hold, 0.001), clamp=True))
    keep = mth("LESS_THAN", hold, 0.0)
    fade = mth("MAXIMUM", fade, keep)
    vis = mth("MULTIPLY", shown, fade)
    sp = N.new("GeometryNodeSetPosition")
    L.new(pts.outputs[0], sp.inputs["Geometry"])
    L.new(add.outputs[0], sp.inputs["Position"])
    rad = N.new("GeometryNodeSetPointRadius")
    L.new(sp.outputs[0], rad.inputs["Points"])
    L.new(mth("MULTIPLY", r, vis), rad.inputs["Radius"])
    s1 = N.new("GeometryNodeStoreNamedAttribute")
    s1.data_type = "FLOAT"
    s1.inputs["Name"].default_value = "u"
    L.new(rad.outputs[0], s1.inputs["Geometry"])
    L.new(e, s1.inputs["Value"])
    s2 = N.new("GeometryNodeStoreNamedAttribute")
    s2.data_type = "FLOAT"
    s2.inputs["Name"].default_value = "vis"
    L.new(s1.outputs[0], s2.inputs["Geometry"])
    L.new(vis, s2.inputs["Value"])
    sm = N.new("GeometryNodeSetMaterial")
    sm.inputs["Material"].default_value = mat
    L.new(s2.outputs[0], sm.inputs["Geometry"])
    L.new(sm.outputs[0], go.inputs[0])
    return ng


def particles(name, rows, mat):
    """rows: dicts with p0, p1, t0, dur and optional arc, r, hold (-1 = stay), ta (when it appears at p0 before its
    flight; default never), plus any extra float attributes (e.g. "hue") for the material."""
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(rows))
    me.vertices.foreach_set("co", [c for r in rows for c in r["p0"]])
    for k, dt in (("p0", "FLOAT_VECTOR"), ("p1", "FLOAT_VECTOR")):
        a = me.attributes.new(k, dt, "POINT")
        a.data.foreach_set("vector", [c for r in rows for c in r[k]])
    extra = sorted({k for r in rows for k in r} - {"p0", "p1"})
    defaults = {"arc": 0.0, "r": 0.05, "hold": -1.0, "ta": 1e6}
    for k in sorted(set(extra) | set(defaults) | {"t0", "dur"}):
        a = me.attributes.new(k, "FLOAT", "POINT")
        a.data.foreach_set("value", [float(r.get(k, defaults.get(k, 0.0))) for r in rows])
    ob = link(bpy.data.objects.new(name, me))
    mod = ob.modifiers.new("flight", "NODES")
    mod.node_group = flight_group(mat)
    me.materials.append(mat)
    return ob


def particle_mat(name, color=None, strength=5.0, attr_color=None):
    """Glowing dots: brightness from the particle's `vis` (and optional per-dot `k`)."""
    m, nt, out = new_mat(name)
    vis = attr(nt, "vis", "GEOMETRY").outputs["Fac"]
    kk = attr(nt, "k", "GEOMETRY").outputs["Fac"]
    em = nt.nodes.new("ShaderNodeEmission")
    if attr_color:
        nt.links.new(attr(nt, attr_color, "GEOMETRY").outputs["Color"], em.inputs["Color"])
    else:
        em.inputs["Color"].default_value = lin(color)
    s = math_node(nt, "MULTIPLY", math_node(nt, "MULTIPLY", vis, strength), math_node(nt, "ADD", kk, 1.0))
    nt.links.new(s, em.inputs["Strength"])
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


# ---------------------------------------------------------------- camera and labels
class Camera:
    def __init__(self, lens=35.0, name="cam"):
        cd = bpy.data.cameras.new(name)
        cd.lens, cd.sensor_width, cd.sensor_fit = lens, 36.0, "HORIZONTAL"
        cd.clip_start, cd.clip_end = 0.05, 3000
        cd.dof.use_dof = True
        self.ob = link(bpy.data.objects.new(name, cd))
        self.ob.rotation_mode = "QUATERNION"
        self.focus = empty(name + "_focus")
        cd.dof.focus_object = self.focus
        bpy.context.scene.camera = self.ob
        self.pose = {}

    def shoot(self, pos, look, lens, fstop, focus, t0, t1):
        """pos, look, focus: functions of t -> Vector; lens, fstop: t -> float. Keys every frame."""
        last = None
        W, H = bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y
        for f in range(int(round(t0 * FPS)), int(round(t1 * FPS)) + 1):
            t = f / FPS
            p, l = Vector(pos(t)), Vector(look(t))
            q = (l - p).to_track_quat("-Z", "Y")
            if last is not None and last.dot(q) < 0:
                q.negate()
            last = q
            self.ob.location = p
            self.ob.rotation_quaternion = q
            self.ob.keyframe_insert("location", frame=f)
            self.ob.keyframe_insert("rotation_quaternion", frame=f)
            cd = self.ob.data
            cd.lens = lens(t)
            cd.keyframe_insert("lens", frame=f)
            cd.dof.aperture_fstop = fstop(t)
            cd.dof.keyframe_insert("aperture_fstop", frame=f)
            self.focus.location = Vector(focus(t))
            self.focus.keyframe_insert("location", frame=f)
            self.pose[f] = (p.copy(), q.copy(), lens(t))

    def project(self, f, pt):
        """Screen position in pixels (x right, y down) of world point pt at frame f, and whether it's in front."""
        W, H = bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y
        p, q, lens = self.pose[f]
        v = q.inverted() @ (Vector(pt) - p)
        if v.z >= -0.01:
            return None
        k = lens / 36.0
        x = 0.5 + (v.x / -v.z) * k
        y = 0.5 + (v.y / -v.z) * k * W / H
        return [round(x * W, 1), round((1 - y) * H, 1), round(-v.z, 2)]


def pick_anchor(cam, cands, t0, t1, box, aim):
    """The candidate world point whose picture position stays inside box (x0, y0, x1, y1, as fractions of the frame)
    from t0 to t1, nearest to aim on average (so a label pinned to it is on screen for all of its time); None if none."""
    W, H = bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y
    best, bs = None, 1e18
    for p in cands:
        tot = 0.0
        for f in range(int(t0 * FPS), int(t1 * FPS) + 1, 3):
            s = cam.project(f, p)
            if s is None or not (box[0] * W <= s[0] <= box[2] * W and box[1] * H <= s[1] <= box[3] * H):
                break
            tot += (s[0] - aim[0] * W) ** 2 + (s[1] - aim[1] * H) ** 2
        else:
            if tot < bs:
                best, bs = p, tot
    return best


class Anchors:
    """Label anchors per frame: name -> fn(t) giving (world point, opacity) or None."""

    def __init__(self):
        self.fns = {}

    def add(self, name, fn):
        self.fns[name] = fn

    def write(self, cam, path, t0, t1):
        out = {"fps": FPS, "w": bpy.context.scene.render.resolution_x, "h": bpy.context.scene.render.resolution_y,
               "f0": int(round(t0 * FPS)), "a": {}}
        for name, fn in self.fns.items():
            rows = []
            for f in range(int(round(t0 * FPS)), int(round(t1 * FPS)) + 1):
                r = fn(f / FPS)
                if r is None or r[1] <= 0.001:
                    rows.append(None)
                    continue
                s = cam.project(f, r[0])
                rows.append(None if s is None else s[:2] + [round(r[1], 3)])
            out["a"][name] = rows
        pathlib.Path(path).write_text(json.dumps(out, separators=(",", ":")))


def render(out_dir, t0, t1, step=1, test=False):
    sc = bpy.context.scene
    out_dir = pathlib.Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(out_dir / "f####")
    sc.frame_start, sc.frame_end, sc.frame_step = int(round(t0 * FPS)), int(round(t1 * FPS)), step
    bpy.ops.render.render(animation=True)


def rng(seed):
    return random.Random(seed)
