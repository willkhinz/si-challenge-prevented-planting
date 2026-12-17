"""A mid-season corn plant (about V12, before the tassel), built as a mesh to real proportions.

What makes it read as corn rather than grass or bamboo:
  - leaves in two ranks on opposite sides of the stalk, 13-15 of them, crowded near the base and further apart higher up;
  - each leaf a long ribbon (up to about a metre, 7-10 cm wide at its widest, so about 10-14 times as long as wide), narrower
    at the collar, widest around a third of the way out, tapering to a point;
  - the blade leaves the stalk at an angle and arches over: its tangent turns steadily downward along it, so the outer half
    hangs (the low and middle leaves) while the top few stand up around the whorl;
  - leaf length rising from short bottom leaves to the longest in the middle, then shorter again at the top; the lowest
    one or two leaves dying back (straw-coloured, shorter);
  - a stalk 2.5-3 cm thick at the base, wrapped in leaf sheaths, with short brace roots at the soil.
UVs: u along the leaf, v across it. A second UV map "info": u = the leaf's age (0 the oldest, 1 the youngest).

Used by scripts/70_radar_scene.py (run inside Blender)."""
import math
import random

import bmesh
import bpy
from mathutils import Vector

Z = Vector((0, 0, 1))


def _frame(t):
    a = Vector((1, 0, 0)) if abs(t.x) < .9 else Vector((0, 1, 0))
    b1 = t.cross(a).normalized()
    return b1, t.cross(b1).normalized()


def _interp(u, xs, ys):
    for i in range(len(xs) - 1):
        if u <= xs[i + 1]:
            f = (u - xs[i]) / (xs[i + 1] - xs[i])
            return ys[i] + (ys[i + 1] - ys[i]) * f
    return ys[-1]


def _leaf(bm, base, azimuth, length, halfw, rise, hang, twist, curl, age, rng, seg=34, cols=6):
    """One blade. rise: the angle above horizontal where it leaves the collar; hang: the angle below horizontal at its
    tip (negative: the tip still points up). curl: how far it curves sideways (radians over its length)."""
    uv = bm.loops.layers.uv["UVMap"]
    info = bm.loops.layers.uv["info"]
    wave_f = rng.uniform(10, 15)
    wave_a = rng.uniform(.003, .005)
    fold = rng.uniform(.06, .1)
    pts, tans, outs = [base.copy()], [], []
    p = base.copy()
    for i in range(seg + 1):
        u = i / seg
        th = rise - (rise + hang) * (u ** 1.12)
        az = azimuth + curl * u
        out = Vector((math.cos(az), math.sin(az), 0.0))
        d = out * math.cos(th) + Z * math.sin(th)
        tans.append(d)
        outs.append(out)
        if i < seg:
            p = p + d * (length / seg)
            pts.append(p.copy())
    rows = []
    for i in range(seg + 1):
        u = i / seg
        t = tans[i]
        side = Vector((-outs[i].y, outs[i].x, 0.0))
        n0 = side.cross(t).normalized()
        if n0.z < 0:
            n0 = -n0
        ang = twist * u
        sd = (side * math.cos(ang) + n0 * math.sin(ang)).normalized()
        nn = t.cross(sd).normalized()
        if nn.dot(n0) < 0:
            nn = -nn
        # narrower at the collar, full width from a quarter of the way out, then a taper over the last 40% to the point
        if u <= .25:
            w = halfw * (.6 + .4 * math.sin(.5 * math.pi * u / .25))
        elif u <= .6:
            w = halfw
        else:
            w = halfw * max(0.0, 1 - ((u - .6) / .4) ** 1.6)
        if i == seg:
            w = 0.0
        row = []
        for j in range(cols + 1):
            x = (j / cols - .5) * 2
            e = abs(x)
            off = sd * (x * w)
            off += nn * (fold * w * e * (1 - .6 * u))                                   # folded along the midrib
            off += nn * (wave_a * (e ** 3) * math.sin(wave_f * math.pi * u + x * 1.3) * max(0.0, 1 - 1.5 * u))   # wavy margins
            row.append(bm.verts.new(pts[i] + off))
        rows.append(row)
    faces = []
    for i in range(seg):
        for j in range(cols):
            f = bm.faces.new((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]))
            for loop, (ii, jj) in zip(f.loops, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))):
                loop[uv].uv = (ii / seg, jj / cols)
                loop[info].uv = (age, 0.0)
            faces.append(f)
    return faces


def _tube(bm, pts, radii, sides=8):
    uv = bm.loops.layers.uv.verify()
    rings = []
    for k, (p, r) in enumerate(zip(pts, radii)):
        t = (pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)]).normalized()
        b1, b2 = _frame(t)
        rings.append([bm.verts.new(p + (b1 * math.cos(2 * math.pi * s / sides) + b2 * math.sin(2 * math.pi * s / sides)) * r)
                      for s in range(sides)])
    faces = []
    for k in range(len(rings) - 1):
        for s in range(sides):
            f = bm.faces.new((rings[k][s], rings[k][(s + 1) % sides], rings[k + 1][(s + 1) % sides], rings[k + 1][s]))
            for loop, (kk, ss) in zip(f.loops, ((k, s), (k, s + 1), (k + 1, s + 1), (k + 1, s))):
                loop[uv].uv = (kk / (len(rings) - 1), ss / sides)
            faces.append(f)
    return faces


def make_corn(name, seed, height=None):
    """A new mesh object for one plant (not linked to a collection); origin at the base, z up. Returns (object, height of
    the canopy top). Material slots: 0 green leaf, 1 stalk and sheaths, 2 brace root, 3 dying leaf."""
    rng = random.Random(seed)
    H = height or rng.uniform(1.85, 2.15)          # to the top of the upper leaves
    Hc = H * rng.uniform(.58, .63)                  # the stalk, to the top collar; the youngest leaves stand above it
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")
    bm.loops.layers.uv.new("info")
    lean = Vector((rng.uniform(-.04, .04), rng.uniform(-.04, .04), 0))
    n = 20
    spine = [Vector((0, 0, Hc * k / n)) + lean * ((k / n) ** 2) * Hc for k in range(n + 1)]
    stalk = _tube(bm, spine, [(.0175 - .0075 * (k / n)) for k in range(n + 1)], sides=10)
    sheaths, leaves, dry, roots = [], [], [], []
    nr = rng.randint(4, 6)
    for r in range(nr):
        a = 2 * math.pi * r / nr + rng.uniform(-.35, .35)
        z0 = rng.uniform(.03, .06)
        dv = Vector((math.cos(a), math.sin(a), 0))
        rp = [Vector((0, 0, z0)) + dv * (.013 + .03 * (k / 6) ** .8) + Vector((0, 0, -(z0 + .015) * (k / 6) ** 1.3)) for k in range(7)]
        roots += _tube(bm, rp, [.0058 - .0018 * (k / 6) for k in range(7)], sides=7)
    nl = rng.randint(13, 15)
    az0 = rng.uniform(-.55, .55)
    Lmax = rng.uniform(.98, 1.1) * (H / 2.0)
    for k in range(nl):
        u = k / (nl - 1)
        h = .05 + (Hc - .05) * ((k + .4) / (nl - .6)) ** 1.45            # crowded near the base
        az = az0 + k * math.pi + rng.uniform(-.25, .25) + k * .04         # two ranks, opposite sides
        hn = .05 + (Hc - .05) * ((k + 1.4) / (nl - .6)) ** 1.45
        hn = min(hn, Hc + .08)
        sz = [Vector((0, 0, h + (hn - h) * j / 4)) + lean * (((h + (hn - h) * j / 4) / Hc) ** 2) * Hc for j in range(5)]
        sheaths += _tube(bm, sz, [.0188 - .0068 * min(1.0, h / Hc) + .0003 * j for j in range(5)], sides=10)
        length = Lmax * _interp(u, [0, .12, .3, .45, .62, .78, .9, 1], [.28, .5, .84, 1.0, .97, .82, .62, .46]) * rng.uniform(.93, 1.07)
        halfw = .048 * _interp(u, [0, .2, .45, .65, .85, 1], [.55, .76, 1.0, .95, .78, .6]) * rng.uniform(.92, 1.08)
        rise = math.radians(_interp(u, [0, .3, .6, .85, 1], [26, 34, 44, 56, 70]) + rng.uniform(-6, 6))
        hang = math.radians(_interp(u, [0, .3, .6, .85, 1], [64, 58, 47, 30, 8]) + rng.uniform(-9, 9))
        is_dry = k == 0 and rng.random() < .6
        if is_dry:                                    # the lowest leaf is dying back: shorter, narrower, hanging
            length *= rng.uniform(.75, .95)
            halfw *= .75
            hang += math.radians(10)
        base = sz[-1] + Vector((math.cos(az), math.sin(az), 0)) * .016
        fs = _leaf(bm, base, az, length, halfw, rise, hang, rng.uniform(-.35, .35), rng.uniform(-.3, .3), u, rng)
        (dry if is_dry else leaves).extend(fs)
    me = bpy.data.meshes.new(name)
    for group, idx in ((leaves, 0), (sheaths, 1), (stalk, 1), (roots, 2), (dry, 3)):
        for f in group:
            f.material_index = idx
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    return bpy.data.objects.new(name, me), H
