"""Puts the built "Why radar" scene in its state for one story position c, from 0 to 3, so every frame is a pure function
of c: c = 0 is the opening view, c = 1, 2, 3 the views for Sentinel-2, Sentinel-1 and NISAR (the cards' steps). Between
two whole numbers the camera glides from one view to the next, and the next satellite's beam comes down near the end of the
glide. Also projects the label points for the page (the labels are HTML, laid over the picture)."""
import math

import bmesh
import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Vector

import corn

NAMES = ("s2", "s1", "nisar")
# Time, for the loops the page plays while the reader holds on a view (step 73): t in seconds, 0 <= t < LOOP_T. Every
# motion is periodic over LOOP_T and is zero at t = 0, so a loop starts on its scroll frame and wraps without a seam.
LOOP_T = 4.0
RAIN_V = 5.0                    # m/s: the rain falls its own height (20 m) once per loop, so it wraps without a seam too
RAIN_SLANT = (.14, .03)         # and falls along its streaks (build.py tilts them with the wind)
WAVE_N = {"s1": 8, "nisar": 2}                # wave crests passing per loop (the waves travel down their beams)
SWAY = (math.radians(4.0), math.radians(1.4))  # the plants lean with the gusts (one and two gusts per loop): a storm,
                                                # so up to about 8 degrees, the tops moving some 25 cm
FLUTTER = .05                                   # leaf tips bob up and down by about this much (m), twice a second
SHIFT_X = -.12                 # the subject sits right of the cards on wide screens (at about 62% of the width)
HIT_W = {"s2": 9000.0, "s1": 220.0, "nisar": 110.0}
ECHO = {"s1": (9.0, .55), "nisar": (9.0, .8)}     # how far up the echo is drawn (m) and how far to the side of the wave


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * x * (x * (6 * x - 15) + 10)


def _end(n):
    return Vector(bpy.data.objects[f"beam_{n}"]["end"])


def _start(n):
    return Vector(bpy.data.objects[f"beam_{n}"]["start"])


def keys():
    """target, distance, heading (deg, 0 = from the front), height angle (deg), lens (mm)"""
    s1, ni = _end("s1"), _end("nisar")
    return [
        ((0.0, 0.0, 6.6), 56.0, 0.0, 8.0, 40.0),
        ((0.0, 0.0, 14.6), 44.0, -10.0, 24.0, 40.0),
        ((s1.x, s1.y, s1.z - .25), 13.0, -30.0, 14.0, 40.0),
        ((ni.x, ni.y - .5, .6), 7.2, 3.0, 3.5, 34.0),
    ]


FSTOP = [16.0, 11.0, 4.5, 3.5]


def fstop_at(c):
    k = min(int(math.floor(c)), 2)
    f = ease(c - k)
    return FSTOP[k] + (FSTOP[k + 1] - FSTOP[k]) * f


def camera_at(c):
    K = keys()
    k = min(int(math.floor(c)), 2)
    f = ease(c - k)
    a, b = K[k], K[k + 1]
    tgt = Vector(a[0]).lerp(Vector(b[0]), f)
    dist, az, el, lens = (a[i] + (b[i] - a[i]) * f for i in range(1, 5))
    az, el = math.radians(az), math.radians(el)
    loc = tgt + Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * dist
    return loc, tgt, lens


def along(n, z):
    a, b = _start(n), _end(n)
    return a.lerp(b, (a.z - z) / (a.z - b.z))


def anchors():
    s2 = _end("s2")
    return {
        # the satellites' names sit beside their beams, clear of the waves
        "s2": along("s2", s2.z + 3.6) + Vector((2.3, 0, 0)),
        "blocked": s2 + Vector((2.2, 0, .6)),
        "s1": along("s1", 3.4) + Vector((-.9, 0, 0)),
        "bounce": _end("s1"),
        "nisar": along("nisar", 2.1) + Vector((.8, 0, 0)),
        "reach": _end("nisar"),
        "planted_l": Vector((-10.0, -6.05, -.42)),
        "wet": Vector((0.0, -6.05, -.42)),
        "planted_r": Vector((10.0, -6.05, -.42)),
    }


WAVE = {"s1": .15, "nisar": .3}       # how far the wave line swings to each side (m)
THICK = .0011                          # its radius per metre of distance from the camera, so it keeps one width on screen


def build_wave(n, grow, phase, cam_loc, echo=False):
    ob = bpy.data.objects.get(f"{'echo' if echo else 'wave'}_{n}")
    if ob is None:
        return
    old = ob.data
    me = bpy.data.meshes.new(ob.name)
    if grow > 0:
        a, b = _start(n), _end(n)
        L = (b - a).length
        ax = (b - a) / L
        side = ax.cross(Vector((0, -1, 0))).normalized()       # it swings in the plane which faces the front
        lam = bpy.data.objects[f"beam_{n}"]["lam"]
        A = WAVE[n]
        pts, radii = [], []
        step = lam / 22
        if echo:                                                # from where it lands back up toward the satellite
            up, Lg, o = -ax, grow * ECHO[n][0], b + side * ECHO[n][1]
        else:
            up, Lg, o = ax, grow * L, a
        s = 0.0
        while s <= Lg:
            amp = A * (min(1.0, s / 1.2) if echo else min(1.0, s / 6.0))
            p = o + up * s + side * (amp * math.sin(2 * math.pi * (s + phase) / lam))
            pts.append(p)
            radii.append(max(.004, THICK * (p - cam_loc).length) * (.7 if echo else 1.0))
            s += step
        if len(pts) > 2:
            bm = bmesh.new()
            corn._tube(bm, pts, radii, sides=6)
            bm.to_mesh(me)
            bm.free()
            me.shade_smooth()
    me.materials.append(bpy.data.materials[ob["mat"]])
    ob.data = me
    bpy.data.meshes.remove(old)


_CORN = {}


def _corn_rest():
    """The plants' rest pose, read once (the saved scene is at rest): each plant's rotation, and for each of the 14 plant
    shapes its vertices, how free each one is to move (leaves, more toward their tips; never the stalk) and its phase."""
    if _CORN:
        return _CORN
    _CORN["obs"] = [(ob, ob.rotation_euler.to_matrix(), ob.location.x, ob.location.y)
                    for ob in bpy.data.objects if ob.type == "MESH" and ob.data.name.startswith("corn_v")]
    meshes = {}
    for me in bpy.data.meshes:
        if not me.name.startswith("corn_v"):
            continue
        n = len(me.vertices)
        co = np.empty(n * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        mi = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("material_index", mi)
        ls = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("loop_start", ls)
        lt = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("loop_total", lt)
        lv = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", lv)
        leaf = np.zeros(n, bool)
        for k in np.nonzero((mi == 0) | (mi == 3))[0]:
            leaf[lv[ls[k]:ls[k] + lt[k]]] = True
        r = np.hypot(co[:, 0], co[:, 1])
        w = np.clip((r - .035) / .55, 0, 1) ** 1.4 * leaf
        ph = 3.0 * np.arctan2(co[:, 1], co[:, 0]) + 2.3 * co[:, 2]
        meshes[me.name] = (me, co, w.astype(np.float32), ph.astype(np.float32))
    _CORN["meshes"] = meshes
    return _CORN


def wind(t):
    """Gusts sweep across the fields (+x, about 12 m apart) and lean the plants over; the leaves bob on their own."""
    C = _corn_rest()
    w0 = 2 * math.pi * t / LOOP_T
    for ob, R0, x, y in C["obs"]:
        ph = -2 * math.pi * x / 12.0 + .35 * math.sin(y * 1.7)
        ay = SWAY[0] * (math.sin(w0 + ph) - math.sin(ph)) + SWAY[1] * (math.sin(2 * w0 + 1.7 * ph) - math.sin(1.7 * ph))
        ax = .35 * SWAY[0] * (math.sin(w0 + ph + 1.3) - math.sin(ph + 1.3))
        ob.rotation_euler = (Euler((ax, ay, 0.0)).to_matrix() @ R0).to_euler()
    wf = 2 * math.pi * 2.0 * t                                   # two bobs a second: 8 per 4 s loop
    for me, co, w, ph in C["meshes"].values():
        new = co.copy()
        new[:, 2] += FLUTTER * w * (np.sin(wf + ph) - np.sin(ph))
        new[:, 0] += .4 * FLUTTER * w * (np.sin(wf / 2 + 1.7 * ph) - np.sin(1.7 * ph))
        me.vertices.foreach_set("co", new.reshape(-1))
        me.update()


def _rain_stack(ob):
    """A second copy of the rain on top of the first, so the rain can fall a whole height per loop and the window between
    the ground and the cloud's base (the only place its material shows it) stays full the whole way down. The copy sits
    where the first one will be one loop later, and is out of sight at t = 0, so the scroll frames are unchanged."""
    if ob.get("stacked"):
        return
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    d = bmesh.ops.duplicate(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:])
    bmesh.ops.translate(bm, verts=[v for v in d["geom"] if isinstance(v, bmesh.types.BMVert)],
                        vec=(-20.0 * RAIN_SLANT[0], -20.0 * RAIN_SLANT[1], 20.0))
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    ob["stacked"] = 1


def set_state(c, t=0.0):
    """The scene at story position c, t seconds into its loop (t = 0: the scroll frame)."""
    sc = bpy.context.scene
    cam = sc.camera
    loc, tgt, lens = camera_at(c)
    cam.location = loc
    cam.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    # a photographer's depth of field: deep on the wide views, shallow up close
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = (tgt - loc).length
    cam.data.dof.aperture_fstop = fstop_at(c)
    cam.data.shift_x = SHIFT_X
    for k, n in enumerate(NAMES):
        ob = bpy.data.objects[f"beam_{n}"]
        g = ease((c - (k + .62)) / .3)
        # the step's own beam is brightest; earlier ones dim while the camera moves on
        gain = 1.0 if c <= k + 1 else .45 + .55 * (1 - ease((c - (k + 1)) / .6))
        nt = ob.data.materials[0].node_tree
        nt.nodes["grow"].outputs[0].default_value = g
        nt.nodes["gain"].outputs[0].default_value = gain
        nt.nodes["phase"].outputs[0].default_value = c * 24 * ob["lam"] * .2
        ob.hide_render = g <= 0.0
        travel = t * ob["lam"] * WAVE_N.get(n, 0) / LOOP_T
        build_wave(n, g, -c * 24 * ob["lam"] * .2 - travel, loc)
        build_wave(n, ease((c - (k + .9)) / .1), -c * 24 * ob["lam"] * .2 - travel, loc, echo=True)
        hit = bpy.data.objects[f"hit_{n}"]
        hit.data.energy = HIT_W[n] * ease((c - (k + .86)) / .08) * gain
        hit.hide_render = hit.data.energy <= 0
    rain = bpy.data.objects.get("rain")
    if rain:
        _rain_stack(rain)
        s = (t * RAIN_V) % 20.0
        rain.location = (s * RAIN_SLANT[0], s * RAIN_SLANT[1], -((c * 24 * .37) % 10.0) - s)
    w = bpy.data.materials.get("water")
    if w:
        w.node_tree.nodes["ripple_phase"].outputs[0].default_value = c * 24 * 1.7 + t * 2 * math.pi * 3.0
    cd = bpy.data.node_groups.get("cloud_density")
    if cd and "cloud_t" in cd.nodes:
        cd.nodes["cloud_t"].outputs[0].default_value = (t / LOOP_T) % 1.0
    wind(t)
    bpy.context.view_layer.update()


def project(c):
    """Every label point on the picture for this c: [x, y] from the top left, as shares of the width and height, or
    None when it is behind the camera."""
    sc = bpy.context.scene
    out = {}
    for name, p in anchors().items():
        v = world_to_camera_view(sc, sc.camera, p)
        out[name] = None if v.z <= 0 else [round(v.x, 4), round(1 - v.y, 4)]
    return out
