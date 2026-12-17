"""Puts the built "Why radar" scene in its state for one story position c, from 0 to 3, so every frame is a pure function
of c: c = 0 is the opening view, c = 1, 2, 3 the views for Sentinel-2, Sentinel-1 and NISAR (the cards' steps). Between
two whole numbers the camera glides from one view to the next, and the next satellite's beam comes down near the end of the
glide. Also projects the label points for the page (the labels are HTML, laid over the picture)."""
import math

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

import corn

NAMES = ("s2", "s1", "nisar")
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


def set_state(c):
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
        build_wave(n, g, -c * 24 * ob["lam"] * .2, loc)
        build_wave(n, ease((c - (k + .9)) / .1), -c * 24 * ob["lam"] * .2, loc, echo=True)
        hit = bpy.data.objects[f"hit_{n}"]
        hit.data.energy = HIT_W[n] * ease((c - (k + .86)) / .08) * gain
        hit.hide_render = hit.data.energy <= 0
    rain = bpy.data.objects.get("rain")
    if rain:
        rain.location.z = -((c * 24 * .37) % 10.0)
    w = bpy.data.materials.get("water")
    if w:
        w.node_tree.nodes["ripple_phase"].outputs[0].default_value = c * 24 * 1.7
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
