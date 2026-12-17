"""Builds the "Why radar" scene in Blender (Cycles), to real scale in metres, z up, the viewer at -y:

  a slice of North Dakota farmland, 30 x 12 m and 3 m deep, cut out like a museum section: rain-wet corn (about V12,
  2.0-2.4 m) on the left and right, the middle field too wet to plant (bare mud, last year's stalks, standing water),
  soil horizons, roots and stones on the cut faces; a storm cloud over it, raining; and what comes down from the three
  satellites (which stay out of the picture, as on the page): Sentinel-2's light stops on the cloud top, Sentinel-1's
  short waves (5.6 cm, close crests) come through the cloud and stop on the leaf tops, NISAR's long waves (24 cm, crests
  4.3 times further apart) reach the stems and the soil.

Run by scripts/70_radar_scene.py. Poly Haven CC0 textures and sky: models/radar/ph (CREDITS.md)."""
import math
import random

import bmesh
import bpy
import numpy as np
from mathutils import Vector

import common
import corn
import mats

X0, X1, Y0, Y1, ZB = -15.0, 15.0, -6.0, 6.0, -3.0
FIELDS = [(-15.0, -5.0, "planted"), (-5.0, 5.0, "wet"), (5.0, 15.0, "planted")]
ROW, STEP = .76, .195
CLOUD_TOP0 = 17.7          # the cloud's top above the middle, where Sentinel-2's light stops
WATER = {"wet": -.012, "planted": -.04}


# ---------------------------------------------------------------- helpers
def coll(name):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def img_array(path):
    im = bpy.data.images.load(str(path), check_existing=True)
    im.colorspace_settings.name = "Non-Color"
    w, h = im.size
    px = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    return px.reshape(h, w, 4)[:, :, 0]


def sample(arr, u, v):
    """Bilinear lookup of a tiling image at u, v (any range; wraps)."""
    h, w = arr.shape
    x = (np.mod(u, 1.0) * w) - .5
    y = (np.mod(v, 1.0) * h) - .5
    x0 = np.floor(x).astype(int)
    y0 = np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    x0 %= w
    y0 %= h
    x1, y1 = (x0 + 1) % w, (y0 + 1) % h
    return (arr[y0, x0] * (1 - fx) * (1 - fy) + arr[y0, x1] * fx * (1 - fy) + arr[y1, x0] * (1 - fx) * fy + arr[y1, x1] * fx * fy)


def grid_mesh(name, P, uv):
    """A mesh from a (ny, nx, 3) grid of points with a (ny, nx, 2) grid of UVs."""
    ny, nx, _ = P.shape
    me = bpy.data.meshes.new(name)
    idx = np.arange(ny * nx).reshape(ny, nx)
    q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    me.vertices.add(ny * nx)
    me.vertices.foreach_set("co", P.reshape(-1).astype(np.float32))
    me.loops.add(q.size)
    me.loops.foreach_set("vertex_index", q.reshape(-1).astype(np.int32))
    me.polygons.add(len(q))
    me.polygons.foreach_set("loop_start", np.arange(0, q.size, 4, dtype=np.int32))
    me.update(calc_edges=True)
    lay = me.uv_layers.new(name="UVMap")
    lay.data.foreach_set("uv", uv.reshape(-1, 2)[q.reshape(-1)].reshape(-1).astype(np.float32))
    me.shade_smooth()
    me.validate()
    return me


def fbm2(x, y, seed, octaves=4, base=.35):
    """Smooth value noise (sum of rotated sines) for terrain swells; deterministic."""
    rng = random.Random(seed)
    z = np.zeros_like(x)
    amp, f = 1.0, base
    for _ in range(octaves):
        for _k in range(3):
            a = rng.uniform(0, math.pi)
            ph = rng.uniform(0, 6.3)
            z += amp * np.sin((x * math.cos(a) + y * math.sin(a)) * f * 2 * math.pi + ph) / 3
        amp *= .5
        f *= 2.1
    return z


def wall_warp(u, v):
    """The cut faces' bent tile coordinates (see mats.WALL2): the same function as mats.wall_warp_nodes."""
    wu = .45 * np.sin(.5 * u + .3 * v + .7) + .15 * np.sin(1.1 * u - .4 * v + 2.6)
    wv = .15 * np.sin(.7 * u + .9 * v + 1.9)
    return u + wu, v + wv


def wall_mask(u, v):
    """The blend between the cut faces' two soil-photo samples (mats.WALL2), from tile coordinates: the same function as
    mats.wall_mask_nodes, so the relief built into the faces follows their colour."""
    f = .32 * np.sin(1.9 * u + .7 * np.sin(.83 * u + 1.3) + .4 * v + 1.1) + .18 * np.sin(3.1 * u - 1.2 * v + .4)
    t = np.clip((f + .12) / .24, 0, 1)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- the fields
def field_height(X, Y, kind, tex):
    if kind == "planted":
        s = 1 / 1.6
        h = (sample(tex["farm"], X * s, Y * s) - .5) * .035
        # hilled rows along y, a furrow between each pair; rows sit at x0 + .38 + k * .76
        ph = np.mod(X - (np.floor((X + 15) / 10) * 10 - 15) - .38, ROW) / ROW
        h += .045 * (.5 + .5 * np.cos(2 * math.pi * ph)) - .045
        h += .012 * fbm2(X, Y, 3, 3, .3)
    else:
        s = 1 / 2.0
        h = (sample(tex["mud"], X * s, Y * s) - .5) * .03
        h += .045 * fbm2(X, Y, 7, 4, .22) - .012
        # last year's rows, faint
        h += .006 * np.cos(2 * math.pi * (X + .2) / ROW)
    # every edge of the slice (and of each field) comes back to the level of the cut, so the faces close neatly
    xa, xb = (np.floor((X + 15) / 10) * 10 - 15), (np.floor((X + 15) / 10) * 10 - 5)
    d = np.minimum.reduce([X - xa, xb - X, Y - Y0, Y1 - Y])
    fade = np.clip(d / .3, 0, 1) ** .7
    return h * fade


def build_fields(tex, C):
    out = {}
    for xa, xb, kind in FIELDS:
        nx, ny = int((xb - xa) / .025), int((Y1 - Y0) / .025)
        xs = np.linspace(xa + 1e-4, xb - 1e-4, nx + 1)
        ys = np.linspace(Y0, Y1, ny + 1)
        Xg, Yg = np.meshgrid(xs, ys)
        Z = field_height(Xg, Yg, kind, tex)
        P = np.stack([Xg, Yg, Z], -1)
        uv = np.stack([Xg / 1.6, Yg / 1.6], -1)
        me = grid_mesh(f"field_{kind}_{xa:+.0f}", P, uv)
        ob = common.link(bpy.data.objects.new(me.name, me), C)
        ob.data.materials.append(mats.soil_top("soil_planted", "farm_soil", (1 / 1.6,) * 3, .5, .65) if kind == "planted"
                                 else mats.soil_top("soil_wet", "brown_mud_02", (1 / 2.0,) * 3, .3, .18))
        out[(xa, kind)] = (xs, ys, Z)
        # the water standing in its low places
        wl = WATER[kind]
        bpy.ops.mesh.primitive_cube_add(size=1)
        w = bpy.context.object
        for c_ in w.users_collection:
            c_.objects.unlink(w)
        C.objects.link(w)
        w.name = f"water_{kind}_{xa:+.0f}"
        w.scale = ((xb - xa) - .3, (Y1 - Y0) - .3, .25)
        w.location = ((xa + xb) / 2, 0, wl - .125)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        w.data.materials.append(bpy.data.materials.get("water") or mats.water())
    return out


def height_at(F, x, y):
    for (xa, kind), (xs, ys, Z) in F.items():
        if xs[0] <= x <= xs[-1]:
            i = int(np.clip(np.searchsorted(ys, y), 1, len(ys) - 1))
            j = int(np.clip(np.searchsorted(xs, x), 1, len(xs) - 1))
            return float(Z[i, j])
    return 0.0


# ---------------------------------------------------------------- the cut faces
def build_body(tex, C):
    wall = tex["wall"]
    mat = mats.soil_profile()

    def face(name, a0, a1, axis, at, sgn):
        na, nz = int((a1 - a0) / .025), int((0 - ZB) / .025)
        A = np.linspace(a0, a1, na + 1)
        Zs = np.linspace(ZB, 0, nz + 1)
        Ag, Zg = np.meshgrid(A, Zs)
        u, v = Ag / 1.8, Zg / 1.8
        k, ou, ov = mats.WALL2
        m = wall_mask(u, v)
        bu, bv = wall_warp(u, v)
        d = sample(wall, bu, bv) * (1 - m) + sample(wall, k * bu + ou, k * bv + ov) * m - .5
        edge = np.clip(np.minimum.reduce([Ag - a0, a1 - Ag, Zg - ZB, -Zg]) / .2, 0, 1)
        off = sgn * (d * .05 + .012 * fbm2(Ag, Zg, 11, 3, .6)) * edge
        if axis == "x":            # a face across x at y = at
            P = np.stack([Ag, at + off, Zg], -1)
        else:                      # a face across y at x = at
            P = np.stack([at + off, Ag, Zg], -1)
        uv = np.stack([u, v], -1)
        if (axis == "x") != (sgn < 0):
            P, uv = P[:, ::-1], uv[:, ::-1]      # keep every face's normal pointing out
        me = grid_mesh(name, P, uv)
        ob = common.link(bpy.data.objects.new(name, me), C)
        ob.data.materials.append(mat)
        return ob
    face("cut_front", X0, X1, "x", Y0, -1)
    face("cut_back", X0, X1, "x", Y1, 1)
    face("cut_left", Y0, Y1, "y", X0, -1)
    face("cut_right", Y0, Y1, "y", X1, 1)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, ZB))
    b = bpy.context.object
    b.scale = (X1 - X0, Y1 - Y0, 1)
    b.rotation_euler[0] = math.pi
    for c_ in b.users_collection:
        c_.objects.unlink(b)
    C.objects.link(b)
    b.data.materials.append(mat)


def build_stones(C):
    rng = random.Random(5)
    mat = mats.stone()
    shapes = []
    for k in range(10):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
        r2 = random.Random(100 + k)
        sx, sy, sz = r2.uniform(.7, 1.2), r2.uniform(.6, 1.0), r2.uniform(.45, .8)
        for v in bm.verts:
            n = v.co.normalized()
            bump = 1 + .18 * math.sin(n.x * 5 + k) * math.cos(n.y * 4 - k) + .08 * math.sin(n.z * 11 + 2 * k)
            v.co = Vector((n.x * sx, n.y * sy, n.z * sz)) * bump
        me = bpy.data.meshes.new(f"stone{k}")
        bm.to_mesh(me)
        bm.free()
        me.shade_smooth()
        me.materials.append(mat)
        shapes.append(me)
    faces = [("x", Y0, -1, X0, X1), ("x", Y1, 1, X0, X1), ("y", X0, -1, Y0, Y1), ("y", X1, 1, Y0, Y1)]
    n = 0
    for axis, at, sgn, a0, a1 in faces:
        count = 520 if at == Y0 else 160
        for _ in range(count):
            z = -min(2.9, rng.expovariate(1 / 1.1) + .35)
            if z > -.45:
                continue
            a = rng.uniform(a0 + .1, a1 - .1)
            r = rng.uniform(.015, .05) * (1 + 1.6 * rng.random() ** 6) * (1 + .5 * (-z > 1.0))
            z = max(z, ZB + 1.3 * r + .01)                   # none pokes out below the slice
            ob = bpy.data.objects.new("stone", shapes[rng.randrange(len(shapes))])
            depth = r * rng.uniform(-.45, .15)              # set into the soil, about half showing
            ob.location = (a, at + sgn * depth, z) if axis == "x" else (at + sgn * depth, a, z)
            ob.rotation_euler = (rng.uniform(0, 6.3), rng.uniform(0, 6.3), rng.uniform(0, 6.3))
            ob.scale = (r, r, r)
            C.objects.link(ob)
            n += 1
    return n


def build_roots(plants_front, C):
    """Fine roots running down the front cut face below the first plant of each corn row."""
    rng = random.Random(9)
    bm = bmesh.new()
    for x in plants_front:
        for k in range(rng.randint(9, 14)):
            p = Vector((x + rng.uniform(-.05, .05), Y0 - .014, -.015))
            d = Vector((rng.uniform(-.6, .6), 0, -1)).normalized()
            length = rng.uniform(.35, 1.2)
            pts, r0 = [p.copy()], rng.uniform(.0012, .0022)
            steps = int(length / .03)
            for s in range(steps):
                d = (d + Vector((rng.uniform(-.35, .35), 0, rng.uniform(-.25, .1)))).normalized()
                if d.z > -.15:
                    d.z = -.15
                    d.normalize()
                p = p + d * .03
                p.y = Y0 - .014 - .004 * rng.random()
                pts.append(p.copy())
            radii = [r0 * (1 - .8 * i / len(pts)) + .0003 for i in range(len(pts))]
            corn._tube(bm, pts, radii, sides=5)
            # a side branch or two
            for _b in range(rng.randint(0, 2)):
                i0 = rng.randrange(2, max(3, len(pts) - 2))
                q = pts[i0].copy()
                dd = Vector((rng.choice((-1, 1)) * rng.uniform(.6, 1), 0, -.5)).normalized()
                bp = [q.copy()]
                for s in range(rng.randint(4, 10)):
                    dd = (dd + Vector((rng.uniform(-.3, .3), 0, rng.uniform(-.3, .05)))).normalized()
                    q = q + dd * .025
                    q.y = Y0 - .014
                    bp.append(q.copy())
                corn._tube(bm, bp, [radii[i0] * .6 * (1 - i / len(bp)) + .0002 for i in range(len(bp))], sides=4)
    me = bpy.data.meshes.new("roots")
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.materials.append(mats.fine_root())
    common.link(bpy.data.objects.new("roots", me), C)


# ---------------------------------------------------------------- crops and residue
def build_corn(F, C, variants=22):
    rng = random.Random(21)
    meshes = []
    for v in range(variants):
        ob, H = corn.make_corn(f"corn_v{v}", seed=500 + v)
        mats.corn_mats(ob)
        meshes.append(ob.data)
        bpy.data.objects.remove(ob)
    n, front = 0, []
    for xa, xb, kind in FIELDS:
        if kind != "planted":
            continue
        for k in range(13):
            x = xa + .38 + k * ROW
            y = Y0 + .16
            first = True
            while y < Y1 - .12:
                if rng.random() > .04:                        # a few gaps, as in any field
                    px, py = x + rng.uniform(-.03, .03), y + rng.uniform(-.035, .035)
                    ob = bpy.data.objects.new("corn", meshes[rng.randrange(variants)])
                    ob.location = (px, py, height_at(F, px, py) - .01)
                    # no two plants alike: each leans a little its own way, turns its own way (its leaves still mostly
                    # across the rows) and came up a little taller or shorter
                    ob.rotation_euler = (rng.uniform(-.06, .06), rng.uniform(-.06, .06), rng.choice((0.0, math.pi)) + rng.uniform(-.7, .7))
                    s = rng.uniform(.9, 1.08)
                    ob.scale = (s * rng.uniform(.9, 1.1), s * rng.uniform(.9, 1.1), s * rng.uniform(.95, 1.05))
                    C.objects.link(ob)
                    n += 1
                    if first:
                        front.append(px)
                        first = False
                y += STEP * rng.uniform(.85, 1.15)
    return n, front


def build_residue(F, C):
    """Last year's corn stalks, broken and flattened on the soaked field."""
    rng = random.Random(33)
    mat = mats.straw()
    bm = bmesh.new()
    for _ in range(420):
        x, y = rng.uniform(-4.8, 4.8), rng.uniform(Y0 + .3, Y1 - .3)
        L = rng.uniform(.15, .7)
        a = rng.uniform(0, math.pi) if rng.random() < .5 else (math.pi / 2 + rng.uniform(-.3, .3))
        d = Vector((math.cos(a), math.sin(a), 0))
        z = max(height_at(F, x, y), WATER["wet"] - .006) + .004
        pts = [Vector((x, y, z)) + d * (L * t / 5) + Vector((0, 0, .01 * math.sin(t))) for t in range(6)]
        r = rng.uniform(.006, .012)
        corn._tube(bm, pts, [r] * 6, sides=6)
    me = bpy.data.meshes.new("residue")
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.materials.append(mat)
    common.link(bpy.data.objects.new("residue", me), C)


# ---------------------------------------------------------------- weather
def build_rain(C, n=19500):
    """Rain streaks under the cloud, two layers' worth tall so each frame can slide them down (state.py). Evenly spread,
    over more than the slice: the loops carry them up to 2.8 m sideways as they fall along their slant. Its material
    shows only those over the slice."""
    rng = random.Random(41)
    bm = bmesh.new()
    wind = Vector((.14, .03, -1)).normalized()
    for _ in range(n):
        p = Vector((rng.uniform(X0 - 3.3, X1 + 3.3), rng.uniform(Y0 - .9, Y1 + .9), rng.uniform(0, 20)))
        L = rng.uniform(.28, .55)
        r = rng.uniform(.0016, .0028)
        a, b = p, p + wind * L
        corn._tube(bm, [a, b], [r, r * .7], sides=4)
    me = bpy.data.meshes.new("rain")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mats.rain(X1, Y0, Y1))
    ob = common.link(bpy.data.objects.new("rain", me), C)
    return ob


def _density_group(puffs):
    """The cloud's density as a field: a smooth union of puffs, warped, with cauliflower lumps (Voronoi cells, two sizes)
    and fine detail eaten out of its surface, sharpened so its edges are crisp, and cut flat underneath."""
    ng = bpy.data.node_groups.new("cloud_density", "GeometryNodeTree")
    ng.interface.new_socket("Density", in_out="OUTPUT", socket_type="NodeSocketFloat")
    N, L = ng.nodes, ng.links
    go = N.new("NodeGroupOutput")
    pos = N.new("GeometryNodeInputPosition").outputs["Position"]

    def vm(op, a, b=None, sc=None):
        n = N.new("ShaderNodeVectorMath")
        n.operation = op
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, tuple):
                n.inputs[i].default_value = x
            else:
                L.new(x, n.inputs[i])
        if sc is not None:
            n.inputs["Scale"].default_value = sc
        return n.outputs["Value"] if op == "LENGTH" else n.outputs["Vector"]

    def m(op, a, b=None, c=None, clamp=False):
        n = N.new("ShaderNodeMath")
        n.operation = op
        n.use_clamp = clamp
        for i, x in enumerate((a, b, c)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                L.new(x, n.inputs[i])
        return n.outputs[0]

    def noise(vec, scale, detail, rough=.5):
        n = N.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        L.new(vec, n.inputs["Vector"])
        return n

    def vor(vec, scale):
        n = N.new("ShaderNodeTexVoronoi")
        n.voronoi_dimensions = "3D"
        n.feature = "F1"
        n.inputs["Scale"].default_value = scale
        L.new(vec, n.inputs["Vector"])
        return n.outputs["Distance"]
    # time: a Value node ("cloud_t", 0-1 over one loop, state.py) moves each noise round a small circle that starts and
    # ends where it was, so the billows churn and the loop has no seam; at 0 the cloud is the one in the scroll frames
    tv = N.new("ShaderNodeValue")
    tv.name = "cloud_t"
    tv.outputs[0].default_value = 0.0
    th = m("MULTIPLY", tv.outputs[0], 2 * math.pi)

    def circ(R, k=1, ph=0.0):
        a = m("ADD", m("MULTIPLY", th, float(k)), ph)
        cx = m("MULTIPLY", m("SUBTRACT", m("COSINE", a), math.cos(ph)), R)
        cy = m("MULTIPLY", m("SUBTRACT", m("SINE", a), math.sin(ph)), R)
        cz = m("MULTIPLY", m("SUBTRACT", m("SINE", a), math.sin(ph)), R * .45)
        cb = N.new("ShaderNodeCombineXYZ")
        for i_, sk in enumerate((cx, cy, cz)):
            L.new(sk, cb.inputs[i_])
        return cb.outputs[0]
    wn = noise(vm("ADD", pos, circ(.65)), .2, 3.0)
    wp = vm("ADD", pos, vm("SCALE", vm("SUBTRACT", wn.outputs["Color"], (.5, .5, .5)), sc=2.4))
    dens = None
    for c, r in puffs:
        d = m("SUBTRACT", 1.0, vm("LENGTH", vm("DIVIDE", vm("SUBTRACT", wp, c), r)))
        dens = d if dens is None else m("SMOOTH_MAX", dens, d, .22)
    v = m("SUBTRACT", dens, m("MULTIPLY", vor(vm("ADD", wp, circ(.3, 1, 1.0)), .42), .36))
    v = m("SUBTRACT", v, m("MULTIPLY", vor(vm("ADD", wp, circ(.16, 1, 2.0)), 1.1), .17))
    v = m("SUBTRACT", v, m("MULTIPLY", m("SUBTRACT", noise(vm("ADD", wp, circ(.12, 2, .5)), 2.6, 4.0, .55).outputs["Fac"], .5), .22))
    v = m("MULTIPLY", m("ADD", v, .2), 9.0, clamp=True)
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(pos, sep.inputs["Vector"])
    base = m("MULTIPLY", m("SUBTRACT", sep.outputs["Z"], 10.05), 3.0, clamp=True)
    L.new(m("MULTIPLY", v, base), go.inputs[0])
    return ng


def _cloud_tree(name, dens_group, probe):
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    N.new("NodeGroupInput")
    go = N.new("NodeGroupOutput")
    g = N.new("GeometryNodeGroup")
    g.node_tree = dens_group
    vc = N.new("GeometryNodeVolumeCube")
    L.new(g.outputs[0], vc.inputs["Density"])
    vc.inputs["Min"].default_value = (-19.5, -10.5, 9.8)
    vc.inputs["Max"].default_value = (19.5, 10.5, 19.8)
    k = .5 if probe else 1.0
    vc.inputs["Resolution X"].default_value = int(390 * k)
    vc.inputs["Resolution Y"].default_value = int(210 * k)
    vc.inputs["Resolution Z"].default_value = int(100 * k)
    if probe:
        vm = N.new("GeometryNodeVolumeToMesh")
        vm.inputs["Threshold"].default_value = .35
        L.new(vc.outputs[0], vm.inputs["Volume"])
        L.new(vm.outputs[0], go.inputs[0])
    else:
        sm = N.new("GeometryNodeSetMaterial")
        L.new(vc.outputs[0], sm.inputs["Geometry"])
        sm.inputs["Material"].default_value = mats.cloud()
        L.new(sm.outputs[0], go.inputs[0])
    return ng


def build_cloud(C):
    """A storm cloud: a flat dark base and cauliflower towers, as a density grid (Geometry Nodes Volume Cube). A rough
    surface mesh of the same cloud ("cloud_probe", not rendered) lets the build find where Sentinel-2's light meets it."""
    rng = random.Random(55)
    puffs = [((0, 0, 11.6), (16.0, 7.6, 1.6))]           # the base deck
    puffs += [((0, .4, 14.2), (3.7, 3.5, 3.6))]          # the tower over the middle (its top: about CLOUD_TOP0)
    for _ in range(24):
        c = (rng.uniform(-13.5, 13.5), rng.uniform(-5.0, 5.0), rng.uniform(12.2, 14.0))
        r = rng.uniform(2.2, 4.0)
        if abs(c[0]) < 3.5 and abs(c[1]) < 3:
            continue
        puffs.append((c, (r * rng.uniform(1, 1.3), r, r * rng.uniform(.78, .95))))
    dg = _density_group(puffs)
    ob = common.link(bpy.data.objects.new("cloud", bpy.data.meshes.new("cloud_host")), C)
    ob.modifiers.new("cloud", "NODES").node_group = _cloud_tree("cloud_gn", dg, False)
    pr = common.link(bpy.data.objects.new("cloud_probe", bpy.data.meshes.new("cloud_probe_host")), C)
    pr.modifiers.new("probe", "NODES").node_group = _cloud_tree("cloud_probe_gn", dg, True)
    pr.hide_render = True
    # rain veils under the cloud: a faint, streaky haze
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 5.1))
    rv = bpy.context.object
    for c_ in rv.users_collection:
        c_.objects.unlink(rv)
    C.objects.link(rv)
    rv.name = "rain_veil"
    rv.scale = (31, 13, 9.8)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    rv.data.materials.append(mats.rain_veil())
    return ob, len(puffs)


# ---------------------------------------------------------------- what comes down from the satellites
LANE_X = 5 + .38 + 6.5 * ROW          # the lane between two rows of the right field which NISAR's waves come down into
BEAMS = [
    # name, from, aimed at, radius at the end, colour, crest spacing (m, drawn), crest strength
    ("s2", (1.5, 5.0, 52.0), (0.0, 0.0, CLOUD_TOP0 - .35), 2.0, (1.0, .95, .88), 2.6, 0.0),
    ("s1", (-30.0, -14.0, 46.0), (-10.2, -1.6, 0.0), .55, (.37, .6, .84), .32, 1.0),
    ("nisar", (30.0, -14.0, 46.0), (LANE_X, -4.3, 0.0), .62, (.16, .59, 1.0), .32 * 24 / 5.6, 1.0),
]


def first_hit(origin, target, want):
    """Where the line from origin toward target first meets an object whose name starts with one of `want`."""
    sc = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    o = Vector(origin)
    d = (Vector(target) - o).normalized()
    for _ in range(400):
        hit, loc, nor, idx, ob, mw = sc.ray_cast(dg, o, d)
        if not hit:
            return None
        if ob.name.startswith(want):
            return loc
        o = loc + d * 1e-3
    return None


def beam_object(name, p0, p1, r0, r1, sides=40):
    """A closed tube from p0 to p1 holding the beam's light (a volume); its axis is the object's local -z."""
    a, b = Vector(p0), Vector(p1)
    L = (b - a).length
    bm = bmesh.new()
    top = [bm.verts.new((math.cos(2 * math.pi * k / sides) * r0 * 1.03, math.sin(2 * math.pi * k / sides) * r0 * 1.03, 0)) for k in range(sides)]
    bot = [bm.verts.new((math.cos(2 * math.pi * k / sides) * r1 * 1.03, math.sin(2 * math.pi * k / sides) * r1 * 1.03, -L)) for k in range(sides)]
    for k in range(sides):
        bm.faces.new((top[k], bot[k], bot[(k + 1) % sides], top[(k + 1) % sides]))
    bm.faces.new(top)
    bm.faces.new(list(reversed(bot)))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.location = a
    ob.rotation_euler = (b - a).to_track_quat("-Z", "Y").to_euler()
    return ob, L


STRENGTH = {"s2": .5, "s1": 1.1, "nisar": .9}
WAVE_EM = {"s1": 3.2, "nisar": 4.0}


def build_beams(C):
    """The beams' ends are found in the built scene: Sentinel-2's light stops on the top of the cloud, Sentinel-1's waves
    on the leaf tops (the first leaf in their way, or the canopy's top if they slip through a gap), NISAR's on the soil."""
    bpy.context.view_layer.update()
    out = {}
    for name, p0, aim, rad, col, lam, crest in BEAMS:
        if name == "s2":
            end = first_hit(p0, aim, ("cloud_probe",)) or Vector(aim)
            end = Vector(end) + (Vector(p0) - Vector(end)).normalized() * .15
        elif name == "s1":
            end = first_hit(p0, aim, ("corn",))
            if end is None or end.z < 1.45:
                a, b = Vector(p0), Vector(aim)
                end = a.lerp(b, (a.z - 1.75) / (a.z - b.z))
        else:
            end = first_hit(p0, aim, ("field_",))
        end = Vector(end)
        r0, r1 = rad * .55, rad
        ob, L = beam_object(f"beam_{name}", p0, end, r0, r1)
        mat = mats.beam(f"beam_{name}", col, lam, 0.0, L, r0, r1)
        mat.node_tree.nodes["strength"].inputs[1].default_value = STRENGTH[name]
        ob.data.materials.append(mat)
        common.link(ob, C)
        ob["end"], ob["start"], ob["lam"] = tuple(end), tuple(p0), lam
        # where it lands: a light of its colour (off until it arrives)
        ld = bpy.data.lights.new(f"hit_{name}", "POINT")
        ld.color = col
        ld.energy = 0
        ld.shadow_soft_size = {"s2": 2.0, "s1": .25, "nisar": .12}[name]
        lo = common.link(bpy.data.objects.new(f"hit_{name}", ld), C)
        back = {"s2": 1.0, "s1": .3, "nisar": .22}[name]
        lo.location = end + (Vector(p0) - end).normalized() * back
        out[name] = (ob, lo, end)
        if name in WAVE_EM:
            # the wave itself: a glowing line which swings from side to side down the beam, its crests lam metres
            # apart (state.py rebuilds it for every frame, so it can move down and keep a steady width on the screen)
            wv = common.link(bpy.data.objects.new(f"wave_{name}", bpy.data.meshes.new(f"wave_{name}")), C)
            wm, wt, WN, WL = mats.new(f"wave_{name}")
            wo = mats.out_node(WN)
            em = WN.new("ShaderNodeEmission")
            em.inputs["Color"].default_value = (*col, 1)
            em.inputs["Strength"].default_value = WAVE_EM[name]
            WL.new(em.outputs[0], wo.inputs["Surface"])
            wv["mat"] = wm.name
            wm.use_fake_user = True                      # kept in the saved file while the line has no mesh yet
            wv.data.materials.append(wm)
            # its echo, going back up from where it lands and fading out (the radar listens for it)
            ec = common.link(bpy.data.objects.new(f"echo_{name}", bpy.data.meshes.new(f"echo_{name}")), C)
            em_, et, EN, EL = mats.new(f"echo_{name}")
            eo = mats.out_node(EN)
            e2 = EN.new("ShaderNodeEmission")
            e2.inputs["Color"].default_value = (*col, 1)
            uvn = EN.new("ShaderNodeUVMap")
            sp = EN.new("ShaderNodeSeparateXYZ")
            EL.new(uvn.outputs["UV"], sp.inputs["Vector"])
            fade = mats.math_node(EN, EL, "POWER", mats.math_node(EN, EL, "SUBTRACT", 1.0, sp.outputs["X"], clamp=True), 1.6)
            EL.new(mats.math_node(EN, EL, "MULTIPLY", fade, WAVE_EM[name] * .45), e2.inputs["Strength"])
            EL.new(e2.outputs[0], eo.inputs["Surface"])
            ec["mat"] = em_.name
            em_.use_fake_user = True
            ec.data.materials.append(em_)
            for o_ in (wv, ec):
                o_.visible_shadow = False
                o_.visible_diffuse = False
                o_.visible_transmission = False
                o_.visible_volume_scatter = False
            wv.visible_shadow = False
            wv.visible_diffuse = False
            wv.visible_transmission = False
            wv.visible_volume_scatter = False
    pr = bpy.data.objects.get("cloud_probe")
    if pr:
        ng = pr.modifiers[0].node_group
        bpy.data.objects.remove(pr)
        bpy.data.node_groups.remove(ng)
    return out


# ---------------------------------------------------------------- light
def build_light():
    common.world(hdri_strength=.45, rot=math.radians(110), below=.12)
    s = common.sun(strength=4.0, color=(1.0, .82, .62), angle=3.0)
    d = Vector((.62, -.55, -.42)).normalized()                 # low, from behind-left: rims the cloud and the corn
    s.rotation_euler = (-d).to_track_quat("Z", "Y").to_euler()
    ad = bpy.data.lights.new("front", "AREA")
    ad.shape = "DISK"
    ad.size = 14
    ad.energy = 9000
    ad.color = (.86, .9, 1.0)
    a = common.link(bpy.data.objects.new("front", ad))
    a.location = (-10, -30, 10)
    a.rotation_euler = (Vector((0, -6, -1)) - a.location).to_track_quat("-Z", "Y").to_euler()


def build():
    common.reset()
    common.cycles(vol_bounces=6)
    tex = {"farm": img_array(mats.PH / "farm_soil/farm_soil_disp_2k.jpg"),
           "mud": img_array(mats.PH / "brown_mud_02/brown_mud_02_disp_2k.jpg"),
           "wall": img_array(mats.PH / "excavated_soil_wall/excavated_soil_wall_disp_2k.jpg")}
    Cg, Cc, Cw, Cb = coll("ground"), coll("corn"), coll("weather"), coll("beams")
    F = build_fields(tex, Cg)
    build_body(tex, Cg)
    ns = build_stones(Cg)
    nc, front = build_corn(F, Cc)
    build_roots(front, Cg)
    build_residue(F, Cg)
    build_rain(Cw)
    cl, npuff = build_cloud(Cw)
    build_beams(Cb)
    build_light()
    cam = common.camera((0, -60, 9), (0, 0, 6), lens=40)
    common.bloom()
    return {"corn": nc, "stones": ns, "puffs": npuff}
