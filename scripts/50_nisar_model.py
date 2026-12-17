"""Step 50: build the NISAR observatory in Blender, export it for the website and render stills of it.

Modelled at real scale (1 unit = 1 m) from NASA/JPL's published diagrams and figures (science.nasa.gov/mission/nisar,
jpl.nasa.gov/press-kits/nisar): ISRO's I-3K bus, NASA's octagonal radar instrument structure with the L- and S-band
feed aperture on top (2 rows of 12 L-band and 2 rows of 24 S-band elements), two solar wings of three panels, the
~9 m deployable boom with its hinges and GPS antenna, and the ~12 m "snare drum" reflector: a perimeter truss of 24
bays, front and rear cable nets, tension ties and a gold mesh surface. Everything is procedural: no downloaded models,
and the textures (crinkled gold blankets, solar cells, radiator mirrors) are generated here.

Axes (Blender, Z up): X runs along the instrument structure (bus at the origin), Y along the solar wings, Z up towards
the reflector; Earth is -Z. glTF export turns this into three.js axes (x, z, -y).

Run with Blender 5.2:
  blender -b --factory-startup --python-exit-code 1 -P scripts/50_nisar_model.py -- [--render review,studio,space] [--samples 96]
          [--no-export] [--no-meshopt]
Writes models/nisar.blend, models/tex/*.png, models/renders/*.png, site/assets/nisar.glb (and with --render studio,
site/assets/nisar_studio.webp, the still shown where WebGL is off).
"""
import json
import math
import pathlib
import struct
import sys
import time

import bmesh
import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector, geometry

ARGV = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def arg(name, default=None):
    if name in ARGV:
        i = ARGV.index(name)
        return ARGV[i + 1] if i + 1 < len(ARGV) and not ARGV[i + 1].startswith('--') else True
    return default


ROOT = pathlib.Path(__file__).resolve().parents[1]
MODELS, GLB = ROOT / 'models', ROOT / 'site/assets/nisar.glb'
TEX, RENDERS = MODELS / 'tex', MODELS / 'renders'
for d in (MODELS, TEX, RENDERS):
    d.mkdir(parents=True, exist_ok=True)
V, rad = Vector, math.radians
T0 = time.time()

# ---------------------------------------------------------------- clean scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.cameras, bpy.data.lights, bpy.data.curves):
    for x in list(coll):
        coll.remove(x)


# ---------------------------------------------------------------- textures (all generated)
def fnoise(n, beta, seed):
    """tileable fractal noise: white noise shaped by 1/f^beta in the frequency domain (periodic by construction)"""
    rng = np.random.default_rng(seed)
    F = np.fft.fft2(rng.standard_normal((n, n)))
    f = np.hypot(*np.meshgrid(np.fft.fftfreq(n), np.fft.fftfreq(n)))
    f[0, 0] = 1
    F = F / f ** beta
    F[0, 0] = 0
    h = np.real(np.fft.ifft2(F))
    return (h - h.mean()) / h.std()


def save_img(name, rgb, srgb=True):
    h, w = rgb.shape[:2]
    px = np.concatenate([np.clip(rgb, 0, 1).astype(np.float32), np.ones((h, w, 1), np.float32)], 2)
    img = bpy.data.images.new(name, w, h)
    img.colorspace_settings.name = 'sRGB' if srgb else 'Non-Color'
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw = str(TEX / f'{name}.png')
    img.file_format = 'PNG'
    img.save()
    return img


def mli_textures(n=512):
    """multi-layer insulation: gold foil blankets, crinkled into sharp creases at two scales"""
    r1 = np.clip(1 - np.abs(fnoise(n, 1.15, 1)), 0, 1) ** 2
    r2 = np.clip(1 - np.abs(fnoise(n, 1.5, 2)), 0, 1) ** 3
    h = .55 * r1 + .35 * r2 + .05 * fnoise(n, .7, 3) + .3 * fnoise(n, 2.4, 4)
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2
    k = .42 / np.std(np.hypot(dx, dy))
    nm = np.dstack([-dx * k, -dy * k, np.ones_like(h)])
    nm /= np.linalg.norm(nm, axis=2, keepdims=True)
    t = np.clip(.5 + (h - h.mean()) / (4.4 * h.std()), 0, 1)[..., None]
    tint = (1 + .05 * fnoise(n, 2.5, 5))[..., None]
    lo, hi = np.array([.60, .42, .14]), np.array([.97, .82, .47])           # sRGB
    gold = (lo + (hi - lo) * t) * tint
    blo, bhi = np.array([.36, .25, .12]), np.array([.72, .55, .30])         # older, browner blankets
    return save_img('T_MLI_Gold', gold), save_img('T_MLI_Bronze', (blo + (bhi - blo) * t) * tint), save_img('T_MLI_Normal', nm * .5 + .5, False)


def osr_texture(n=512, t=8):
    """radiators: a grid of small optical solar reflector mirrors, each a slightly different tint"""
    p = n // t
    yy, xx = np.mgrid[0:n, 0:n]
    tile = np.random.default_rng(7).normal(0, 1, (t, t))[yy // p, xx // p]
    col = np.dstack([.86 + .025 * tile, .875 + .025 * tile, .90 + .03 * tile])
    col[((xx % p) < 2) | ((yy % p) < 2)] = [.52, .53, .56]
    return save_img('T_Radiator', col)


def solar_texture(W=1024, H=1024, cols=24, rows=30):
    """solar panel front: 24 x 30 cells with clipped corners, busbars, string gaps and an aluminium border"""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    b = .014
    u, v = (xx / W - b) / (1 - 2 * b), (yy / H - b) / (1 - 2 * b)
    cu, cv = u * cols, v * rows
    fu, fv = cu % 1, cv % 1
    ci, cj = np.floor(cu).astype(int), np.floor(cv).astype(int)
    rng = np.random.default_rng(11)
    var = rng.normal(0, 1, (rows + 2, cols + 2))[np.clip(cj, 0, rows), np.clip(ci, 0, cols)]
    sheen = .5 + .5 * (u * .6 + v * .4)
    cell = np.dstack([.055 + .012 * var + .03 * sheen, .095 + .014 * var + .035 * sheen, .22 + .025 * var + .05 * sheen])
    gap = (fu < .045) | (fu > .955) | (fv < .05) | (fv > .95) | (np.minimum(fu, 1 - fu) + np.minimum(fv, 1 - fv) < .14)
    gap |= (ci % 6 == 5) & (fu > .9)
    bus = (np.abs(fu - .33) < .012) | (np.abs(fu - .67) < .012)
    col = cell.copy()
    col[bus] = [.24, .28, .38]
    col[gap] = [.20, .22, .27]
    col[(u < 0) | (u > 1) | (v < 0) | (v > 1)] = [.66, .67, .70]
    return save_img('T_Solar_Cells', col)


def lin(r, g, b):
    """sRGB 0-255 -> linear, for Principled colours"""
    f = lambda c: (c / 255 / 12.92) if c / 255 <= .04045 else ((c / 255 + .055) / 1.055) ** 2.4
    return f(r), f(g), f(b)


def mat(name, base=(1, 1, 1), metallic=0., rough=.5, tex=None, normal=None, nstr=1., alpha=1., cull=True):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    P = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    P.inputs['Base Color'].default_value = (*base, 1)
    P.inputs['Metallic'].default_value = metallic
    P.inputs['Roughness'].default_value = rough
    if tex:
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = tex
        nt.links.new(t.outputs['Color'], P.inputs['Base Color'])
    if normal:
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = normal
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nm.inputs['Strength'].default_value = nstr
        nt.links.new(t.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], P.inputs['Normal'])
    if alpha < 1:
        P.inputs['Alpha'].default_value = alpha
        try:
            m.surface_render_method = 'BLENDED'
        except (AttributeError, TypeError):
            m.blend_method = 'BLEND'
    m.use_backface_culling = cull
    m.diffuse_color = (*base, alpha)
    return m


# ---------------------------------------------------------------- geometry helpers
def M4(c, R=None, s=(1, 1, 1)):
    return Matrix.Translation(V(c)) @ (R or Matrix.Identity(3)).to_4x4() @ Matrix.Diagonal((*s, 1))


def basis(x, z):
    """rotation with local x along x and local z along z (x is made perpendicular to z)"""
    z = V(z).normalized()
    x = (V(x) - V(x).dot(z) * z).normalized()
    return Matrix((x, z.cross(x), z)).transposed()


def frame_z(axis):
    z = V(axis).normalized()
    ref = V((0, 0, 1)) if abs(z.z) < .95 else V((1, 0, 0))
    return basis(ref.cross(z), z)


class Parts:
    """geometry collected per material, so the model exports as one mesh (one draw call) per material"""

    def __init__(self):
        self.bms = {}
        self.lines = bmesh.new()

    def add(self, m, t, tile=.8, smooth_axis=None, keep_uv=False):
        t.normal_update()
        uvl = t.loops.layers.uv.active or t.loops.layers.uv.new('UVMap')
        if not keep_uv:     # box projection in world metres, so blanket creases keep one size everywhere
            for f in t.faces:
                n = f.normal
                ax = max(range(3), key=lambda i: abs(n[i]))
                i, j = ((1, 2), (0, 2), (0, 1))[ax]
                for lp in f.loops:
                    lp[uvl].uv = (lp.vert.co[i] / tile, lp.vert.co[j] / tile)
        if smooth_axis is not None:
            for f in t.faces:
                f.smooth = abs(f.normal.dot(smooth_axis)) < .5
        if m not in self.bms:
            d = bmesh.new()
            d.loops.layers.uv.new('UVMap')
            self.bms[m] = d
        d = self.bms[m]
        duv = d.loops.layers.uv.active
        vm = {v: d.verts.new(v.co) for v in t.verts}
        for f in t.faces:
            nf = d.faces.new([vm[v] for v in f.verts])
            nf.smooth = f.smooth
            for a, b in zip(f.loops, nf.loops):
                b[duv].uv = a[uvl].uv
        t.free()

    def line(self, a, b):
        L = self.lines
        L.edges.new((L.verts.new(a), L.verts.new(b)))


P = Parts()


def box(m, c, s, R=None, bevel=0., tile=.8):
    t = bmesh.new()
    bmesh.ops.create_cube(t, size=1., matrix=M4(c, R, s))
    if bevel:
        bmesh.ops.bevel(t, geom=list(t.edges), offset=bevel, offset_type='OFFSET', segments=2, profile=.5,
                        affect='EDGES', clamp_overlap=True)
    P.add(m, t, tile=tile)


def cyl(m, a, b, r, r2=None, seg=12, smooth=True, roll=0., tile=.8):
    a, b = V(a), V(b)
    ax = b - a
    t = bmesh.new()
    R = frame_z(ax) @ Matrix.Rotation(roll, 3, 'Z')
    bmesh.ops.create_cone(t, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=r if r2 is None else r2,
                          depth=ax.length, matrix=M4((a + b) / 2, R))
    P.add(m, t, tile=tile, smooth_axis=ax.normalized() if smooth else None)


def prism8(m, a, b, apothem, tile=.8):
    """octagonal prism with flat faces up, down and to the sides"""
    cyl(m, a, b, apothem / math.cos(rad(22.5)), seg=8, smooth=False, roll=rad(22.5), tile=tile)


def beam(m, a, b, w, trim=0., up=None):
    a, b = V(a), V(b)
    ax = (b - a).normalized()
    R = basis(up if up is not None else frame_z(ax).col[0], ax)
    box(m, (a + b) / 2, (w, w, (b - a).length - 2 * trim), R)


def surface(m, verts, faces, uvs=None, normal=None, smooth=False):
    t = bmesh.new()
    uvl = t.loops.layers.uv.new('UVMap')
    vs = [t.verts.new(V(p)) for p in verts]
    for fi, f in enumerate(faces):
        f = list(f)
        if normal is not None:
            a, b, c = (V(verts[k]) for k in f[:3])
            if (b - a).cross(c - a).dot(normal) < 0:
                f = f[::-1]
        nf = t.faces.new([vs[k] for k in f])
        nf.smooth = smooth
        if uvs:
            for lp, k in zip(nf.loops, f):
                lp[uvl].uv = uvs[k]
    P.add(m, t, keep_uv=bool(uvs))


def dish(m, c, axis, R, depth, rings=6, seg=32):
    """paraboloid dish, concave along +axis"""
    Rm = frame_z(axis)
    verts, faces = [V(c)], []
    for k in range(1, rings + 1):
        r = R * k / rings
        for s in range(seg):
            a = 2 * math.pi * s / seg
            verts.append(V(c) + Rm @ V((r * math.cos(a), r * math.sin(a), depth * (r / R) ** 2)))
    for s in range(seg):
        faces.append((0, 1 + s, 1 + (s + 1) % seg))
    for k in range(1, rings):
        o0, o1 = 1 + (k - 1) * seg, 1 + k * seg
        for s in range(seg):
            faces.append((o0 + s, o1 + s, o1 + (s + 1) % seg, o0 + (s + 1) % seg))
    surface(m, verts, faces, smooth=True)


# ---------------------------------------------------------------- the observatory
def build():
    gold_c, bronze_c, mli_n = mli_textures()
    M = {
        'gold': mat('M_MLI_Gold', metallic=1., rough=.3, tex=gold_c, normal=mli_n, nstr=.9),
        'bronze': mat('M_MLI_Bronze', metallic=1., rough=.36, tex=bronze_c, normal=mli_n, nstr=.9),
        'osr': mat('M_Radiator', metallic=.35, rough=.16, tex=osr_texture()),
        'graphite': mat('M_Graphite', lin(40, 42, 46), .25, .5),
        'alu': mat('M_Aluminium', lin(198, 200, 204), 1., .3),
        'fit': mat('M_Fitting', lin(196, 160, 92), 1., .3),
        'white': mat('M_White', lin(236, 236, 232), 0., .45),
        'whited': mat('M_White_Dish', lin(236, 236, 232), 0., .45, cull=False),
        'black': mat('M_Black', lin(18, 18, 20), 0., .55),
        'cells': mat('M_Solar_Cells', metallic=.3, rough=.24, tex=solar_texture(), cull=False),
        'back': mat('M_Solar_Back', lin(50, 52, 56), .15, .6),
        'plate': mat('M_Feed_Plate', lin(56, 58, 62), .2, .5),
        'lpatch': mat('M_Feed_L', lin(226, 220, 203), 0., .5),
        'spatch': mat('M_Feed_S', lin(242, 242, 240), 0., .4),
        'truss': mat('M_Truss', lin(52, 54, 58), .35, .42),
        'mesh': mat('M_Reflector_Mesh', lin(200, 148, 52), .55, .34, alpha=.46, cull=False),
        'net': mat('M_Net', lin(176, 180, 188), .5, .4),
    }

    # --- spacecraft bus (ISRO I-3K): gold blankets, radiators on the sides that carry the wings, launch adapter
    hx, hy, hz = .95, .875, .95
    box('gold', (0, 0, 0), (2 * hx, 2 * hy, 2 * hz), bevel=.035)
    for s in (1, -1):
        for z in (.5, -.5):
            box('osr', (0, s * (hy + .009), z), (1.56, .014, .68), tile=.64)
        box('alu', (0, s * (hy + .06), 0), (.26, .12, .2), bevel=.012)                       # wing drive
        cyl('alu', (0, s * (hy + .12), 0), (0, s * (hy + .42), 0), .055)
    for p, q in (((0, .1, hz + .004), (1.75, .03, .012)), ((-.25, 0, hz + .004), (.03, 1.6, .012)),
                 ((-hx - .004, -.8, .1), (.012, .03, 1.5))):
        box('gold', p, q)                                                                     # blanket seams
    cyl('alu', (-hx, 0, 0), (-hx - .11, 0, 0), .66, seg=48)                                   # launch adapter ring
    cyl('graphite', (-hx - .11, 0, 0), (-hx - .13, 0, 0), .56, seg=48)
    for k in range(12):
        a = 2 * math.pi * k / 12
        box('alu', (-hx - .12, .61 * math.cos(a), .61 * math.sin(a)), (.03, .05, .05))
    for s in (1, -1):                                                                          # star trackers
        base = V((-.5, s * .42, hz))
        d = V((-.45, s * .35, 1)).normalized()
        cyl('black', base, base + d * .17, .065)
        cyl('black', base + d * .17, base + d * .38, .072, r2=.12)
        box('gold', base + V((0, 0, .03)), (.22, .22, .06))
    cyl('white', (.5, .55, hz), (.5, .55, hz + .3), .034)                                     # TT&C antennas
    cyl('white', (.5, .55, hz + .3), (.5, .55, hz + .33), .05)
    cyl('white', (-.5, .5, -hz), (-.5, .5, -hz - .3), .034)
    for x in (.62, -.62):                                                                      # thrusters
        for y in (.6, -.6):
            cyl('alu', (x, y, -hz), (x * 1.04, y * 1.04, -hz - .13), .03, r2=.058)
    box('fit', (-.1, -.45, -hz - .03), (.2, .2, .06))                                          # sun sensor
    box('white', (.3, 0, -hz - .02), (.5, .3, .04), bevel=.01)                                 # downlink antenna panel

    # --- radar instrument structure (NASA): octagonal, frames every bay, radiators, S-band electronics at the end
    X0, X1, AP, ZC = hx, 4.75, .82, -.05
    prism8('gold', (X0, 0, ZC), (X1, 0, ZC), AP)
    frames = np.linspace(X0 + .03, X1 - .03, 5)
    for x in frames:
        prism8('bronze', (x - .03, 0, ZC), (x + .03, 0, ZC), AP + .035)
    for x0, x1 in zip(frames[:-1], frames[1:]):
        xm, L = (x0 + x1) / 2, (x1 - x0) - .16
        for s in (1, -1):
            box('osr', (xm, s * (AP + .009), ZC), (L, .014, .52), tile=.64)
            nrm = V((0, s * math.cos(rad(45)), -math.sin(rad(45))))
            box('osr', V((xm, 0, ZC)) + nrm * (AP + .009), (L, .5, .014), basis((1, 0, 0), nrm), tile=.64)
            nrm = V((0, s * math.cos(rad(45)), math.sin(rad(45))))
            box('bronze', V((xm, 0, ZC)) + nrm * (AP + .03), (L * .8, .34, .05), basis((1, 0, 0), nrm), bevel=.01)
    # feed RF aperture on top, tilted 12 degrees towards the reflector: L-band 2 x 12, S-band 2 x 24 elements
    Rf = Matrix.Rotation(rad(-12), 3, 'X')
    Fc = V((2.85, .12, ZC + AP + .16))
    loc = lambda x, y, z: Fc + Rf @ V((x, y, z))
    box('plate', Fc, (3.62, 1.08, .05), Rf, bevel=.008)
    box('alu', loc(0, 0, -.035), (3.66, 1.12, .02), Rf)
    for x in (-1.6, 0, 1.6):
        for y in (-.38, .38):
            cyl('alu', (2.85 + x, y, ZC + AP), loc(x, y - .12, -.03), .022, seg=8)
    for k in range(12):
        for y in (-.32, -.06):
            box('lpatch', loc((k - 5.5) * .285, y, .04), (.215, .215, .03), Rf, bevel=.006)
    for k in range(24):
        for y in (.2, .37):
            box('spatch', loc((k - 11.5) * .1425, y, .036), (.108, .108, .022), Rf)
    box('alu', loc(0, .085, .032), (3.5, .02, .014), Rf)
    # S-band SAR electronics at the far end
    box('bronze', (X1 + .2, 0, ZC), (.42, 1.25, 1.12), bevel=.025)
    box('gold', (X1 + .52, -.26, ZC + .22), (.26, .52, .44), bevel=.02)
    box('gold', (X1 + .48, .3, ZC - .28), (.2, .46, .36), bevel=.02)
    box('osr', (X1 + .67, -.26, ZC + .22), (.014, .44, .36), tile=.64)
    cyl('alu', (X1 + .4, .35, ZC + .28), (X1 + .7, .35, ZC + .28), .06)
    cyl('alu', (X1 + .42, -.45, ZC - .32), (X1 + .62, -.45, ZC - .32), .045)
    # Ka-band high-rate downlink antenna on its deployable lattice mast, hanging below the structure
    H = V((3.45, .32, ZC - AP - .02))
    d = V((.12, .3, -1)).normalized()
    Lm = 1.55
    side = d.cross(V((0, 1, 0))).normalized() * .09
    box('fit', H + V((0, 0, .02)), (.3, .26, .08))
    for o in (side, -side):
        cyl('white', H + o, H + o + d * Lm, .016, seg=6)
    for k in range(10):
        a, b = (side, -side) if k % 2 == 0 else (-side, side)
        cyl('white', H + a + d * (Lm * k / 10), H + b + d * (Lm * (k + 1) / 10), .008, seg=5)
    G = H + d * (Lm + .06)
    cyl('alu', G - d * .08, G + d * .06, .05)
    ax = V((.35, .1, -1)).normalized()
    dish('whited', G + ax * .08, -ax, .32, .075)
    cyl('alu', G + ax * .08, G + ax * .3, .012, seg=6)
    cyl('alu', G + ax * .3, G + ax * .36, .035, r2=.02)

    # --- solar wings (ISRO): three panels each, turned 40 degrees on their drives towards the Sun
    th = rad(-40)
    pn = V((math.sin(th), 0, math.cos(th)))          # panel normal
    pa = V((math.cos(th), 0, -math.sin(th)))         # across the panel (2.2 m)
    inner, pw, ph, gap = 1.85, 1.75, 2.2, .06
    for s in (1, -1):
        root = V((0, s * (hy + .42), 0))
        bar = V((0, s * inner, 0))
        for k in (-1, 1):
            cyl('graphite', root, bar + pa * (k * .85), .028, seg=8)
        cyl('graphite', bar - pa * 1.0, bar + pa * 1.0, .032, seg=8)
        box('alu', root, (.12, .1, .12))
        for i in range(3):
            yc = s * (inner + .06 + i * (pw + gap) + pw / 2)
            c = V((0, yc, 0))
            box('back', c - pn * .0175, (ph, pw, .035), basis(pa, pn))
            cs = [c + pa * a * ph / 2 + V((0, b * pw / 2, 0)) + pn * .0005 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            uvs = [((b + 1) / 2 if s > 0 else (1 - b) / 2, (a + 1) / 2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            surface('cells', cs, [(0, 1, 2, 3)], uvs=uvs, normal=pn)
            if i:
                for a in (-.7, .7):
                    box('alu', c + pa * a - V((0, s * (pw / 2 + gap / 2), 0)) - pn * .02, (.12, .1, .05), basis(pa, pn))

    # --- boom: shoulder on the bus, elbow, wrist, ~9 m in all; harness along it; GPS antenna on top
    S = V((.62, -.25, hz + .2))
    Rb = V((.35, -.65, 10.0))
    E = S.lerp(Rb, .34) + V((.1, -.06, 0))
    W = S.lerp(Rb, .8) + V((.04, -.03, 0))
    box('fit', (.62, -.25, hz + .08), (.38, .38, .16), bevel=.02)
    cyl('alu', (.62, -.47, hz + .2), (.62, -.03, hz + .2), .075)
    pts = [S, E, W, Rb]
    for a, b in zip(pts, pts[1:]):
        ax = (b - a).normalized()
        beam('graphite', a, b, .2, trim=.12, up=V((1, 0, 0)))
        off = basis(V((1, 0, 0)), ax).col[1] * .14
        cyl('black', a + off + ax * .15, b + off - ax * .15, .015, seg=6)
        n_b = int((b - a).length / 1.3)
        for k in range(1, n_b):
            box('gold', a.lerp(b, k / n_b), (.25, .25, .07), basis(V((1, 0, 0)), ax))
    for p in (E, W):
        box('fit', p, (.32, .32, .3), basis(V((1, 0, 0)), (Rb - S)), bevel=.02)
        cyl('alu', p - V((0, .24, 0)), p + V((0, .24, 0)), .08)
        box('gold', p + V((.2, 0, 0)), (.1, .3, .4), bevel=.015)
    up = (Rb - W).normalized()
    box('fit', Rb, (.3, .3, .3), basis(V((1, 0, 0)), up), bevel=.02)
    cyl('alu', Rb + up * .15, Rb + up * 1.3, .024, seg=8)                                       # GPS antenna, above the drum
    cyl('white', Rb + up * 1.3, Rb + up * 1.36, .11, seg=24)
    cyl('white', Rb + up * 1.36, Rb + up * 1.41, .07, r2=.02, seg=24)

    # --- reflector: 12 m perimeter truss of 24 bays, 1.6 m deep, tilted 18 degrees; attached at the wrist
    NB, RAD, HD = 24, 6.0, 1.6
    n = Matrix.Rotation(rad(18), 3, 'X') @ V((0, 0, 1))
    dv = V((.72, .69, 0))
    u = (dv - dv.dot(n) * n).normalized()
    e2 = n.cross(u)
    B0 = Rb + .3 * u - (HD / 2) * n
    C = B0 + RAD * u
    ang = [math.pi + 2 * math.pi * i / NB for i in range(NB)]
    Bt = [C + RAD * (math.cos(a) * u + math.sin(a) * e2) for a in ang]
    Tp = [b + HD * n for b in Bt]
    beam('graphite', Rb, B0 + n * (HD / 2) - u * .05, .14, up=n)
    box('fit', B0 + n * (HD / 2) + u * .02, (.16, .16, .3), basis(u, n))
    for i in range(NB):
        j = (i + 1) % NB
        cyl('truss', Tp[i], Tp[j], .032, seg=8)
        cyl('truss', Bt[i], Bt[j], .032, seg=8)
        cyl('truss', Tp[i], Bt[i], .028, seg=8)
        a, b = (Tp[i], Bt[j]) if i % 2 == 0 else (Bt[i], Tp[j])
        cyl('truss', a, b, .016, seg=6)
        radial = (Bt[i] - C).normalized()
        for p in (Tp[i], Bt[i]):
            box('alu', p, (.1, .09, .11), basis(radial, n), bevel=.012)
    # front net (carries the gold mesh, facing the feed) and rear net, joined by tension ties
    a = .8
    pts2 = [V((RAD * math.cos(t), RAD * math.sin(t))) for t in ang]
    for k in range(-9, 10):
        for j in range(-9, 10):
            p = V((j * a + (k % 2) * a / 2, k * a * math.sqrt(3) / 2))
            if p.length < RAD - .5:
                pts2.append(p)
    co, edges, faces = geometry.delaunay_2d_cdt(pts2, [], [], 0, 1e-6)[:3]
    sagF, sagR = .55, .45
    front = [C + p.x * u + p.y * e2 + sagF * (1 - (p.length / RAD) ** 2) * n for p in co]
    rear = [C + p.x * u + p.y * e2 + (HD - sagR * (1 - (p.length / RAD) ** 2)) * n for p in co]
    surface('mesh', front, faces, normal=-n)
    for e0, e1 in edges:
        P.line(front[e0], front[e1])
        P.line(rear[e0], rear[e1])
    for k, p in enumerate(co):
        if p.length < RAD - .1:
            P.line(front[k], rear[k])

    # --- objects: one per material, plus the net lines
    col = bpy.data.collections.new('NISAR')
    bpy.context.scene.collection.children.link(col)
    for key, bm in P.bms.items():
        me = bpy.data.meshes.new('NISAR_' + key)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new('NISAR_' + key, me)
        ob.data.materials.append(M[key])
        col.objects.link(ob)
    me = bpy.data.meshes.new('NISAR_net')
    P.lines.to_mesh(me)
    me.materials.append(M['net'])
    col.objects.link(bpy.data.objects.new('NISAR_net', me))
    return col, M, dict(C=C, n=n, u=u, feed=Fc)


col, MATS, GEOM = build()
bpy.context.view_layer.update()
stats = {o.name: (len(o.data.polygons), len(o.data.edges)) for o in col.objects}
tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in col.objects)
pts = [o.matrix_world @ V(c) for o in col.objects for c in o.bound_box]
lo = V((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
hi = V((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
print(json.dumps({'objects': len(col.objects), 'tris': tris, 'net_lines': stats['NISAR_net'][1],
                  'bbox_lo': [round(x, 2) for x in lo], 'bbox_hi': [round(x, 2) for x in hi],
                  'build_s': round(time.time() - T0, 1)}))


# ---------------------------------------------------------------- export for the web
def glb_summary(path):
    with open(path, 'rb') as f:
        f.read(12)
        ln, _ = struct.unpack('<II', f.read(8))
        js = json.loads(f.read(ln))
    return {'bytes': path.stat().st_size, 'meshes': len(js.get('meshes', [])), 'materials': len(js.get('materials', [])),
            'images': len(js.get('images', [])), 'ext': js.get('extensionsUsed', []),
            'blend': [m['name'] for m in js.get('materials', []) if m.get('alphaMode') == 'BLEND'],
            'modes': sorted({p.get('mode', 4) for m in js.get('meshes', []) for p in m['primitives']})}


if not arg('--no-export'):
    lc = bpy.context.view_layer.layer_collection.children['NISAR']
    bpy.context.view_layer.active_layer_collection = lc
    kw = dict(filepath=str(GLB), export_format='GLB', use_active_collection=True, export_apply=True, export_yup=True,
              export_texcoords=True, export_normals=True, export_materials='EXPORT', export_image_format='WEBP',
              export_image_quality=82, use_mesh_edges=True, export_cameras=False, export_lights=False)
    if not arg('--no-meshopt'):           # three.js decodes it with MeshoptDecoder; roughly halves the file
        kw['export_meshopt_compression_enable'] = True
    bpy.ops.export_scene.gltf(**kw)
    print(json.dumps({'glb': glb_summary(GLB)}))


# ---------------------------------------------------------------- stills (Cycles)
def net_curves():
    """lines do not render in Cycles: give the net real (thin) wires for stills only"""
    src = bpy.data.objects['NISAR_net'].data
    cu = bpy.data.curves.new('net_wires', 'CURVE')
    cu.dimensions = '3D'
    cu.bevel_depth = .0025
    cu.bevel_resolution = 1
    for e in src.edges:
        sp = cu.splines.new('POLY')
        sp.points.add(1)
        for k, vi in enumerate(e.vertices):
            sp.points[k].co = (*src.vertices[vi].co, 1)
    ob = bpy.data.objects.new('net_wires', cu)
    ob.data.materials.append(MATS['net'])
    rc = bpy.data.collections.new('RenderOnly')
    bpy.context.scene.collection.children.link(rc)
    rc.objects.link(ob)
    return rc


def setup_cycles(samples):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    try:
        pr = bpy.context.preferences.addons['cycles'].preferences
        pr.compute_device_type = 'METAL'
        pr.get_devices()
        for dv in pr.devices:
            dv.use = True
        sc.cycles.device = 'GPU'
    except Exception as e:     # noqa: BLE001
        print('GPU off:', e)
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.view_settings.view_transform = 'AgX'
    try:
        sc.view_settings.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass


def world(hdri, strength, bg, bg_strength=1.):
    w = bpy.data.worlds.get('W') or bpy.data.worlds.new('W')
    bpy.context.scene.world = w
    nt = w.node_tree
    nt.nodes.clear()
    env = nt.nodes.new('ShaderNodeTexEnvironment')
    env.image = bpy.data.images.load(str(pathlib.Path(bpy.utils.system_resource('DATAFILES', path='studiolights/world')) / f'{hdri}.exr'))
    b1 = nt.nodes.new('ShaderNodeBackground')
    b1.inputs['Strength'].default_value = strength
    b2 = nt.nodes.new('ShaderNodeBackground')
    b2.inputs['Color'].default_value = (*bg, 1)
    b2.inputs['Strength'].default_value = bg_strength
    lp = nt.nodes.new('ShaderNodeLightPath')
    mx = nt.nodes.new('ShaderNodeMixShader')
    out = nt.nodes.new('ShaderNodeOutputWorld')
    nt.links.new(env.outputs['Color'], b1.inputs['Color'])
    nt.links.new(lp.outputs['Is Camera Ray'], mx.inputs[0])
    nt.links.new(b1.outputs[0], mx.inputs[1])
    nt.links.new(b2.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs['Surface'])


def light(name, kind, loc, energy, size=1., color=(1, 1, 1), target=None):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    ld.color = color
    if kind == 'AREA':
        ld.size = size
    if kind == 'SUN':
        ld.angle = rad(.6)
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    tgt = V(target if target is not None else (lo + hi) / 2)
    ob.rotation_euler = (tgt - V(loc)).to_track_quat('-Z', 'Y').to_euler()
    return ob


def camera(direction, lens=50, pad=1.05, target=None, up_bias=0.):
    cd = bpy.data.cameras.get('Cam') or bpy.data.cameras.new('Cam')
    cd.lens = lens
    cd.clip_end = 500
    ob = bpy.data.objects.get('Cam') or bpy.data.objects.new('Cam', cd)
    if ob.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(ob)
    bpy.context.scene.camera = ob
    ctr = V(target) if target is not None else (lo + hi) / 2
    r = (hi - lo).length / 2
    fov = 2 * math.atan(18 / lens)                           # 36 mm sensor, height-limited for landscape frames
    sc = bpy.context.scene.render
    fov_v = 2 * math.atan(math.tan(fov / 2) * sc.resolution_y / sc.resolution_x)
    dist = r / math.sin(min(fov, fov_v) / 2) * pad
    ob.location = ctr + V(direction).normalized() * dist + V((0, 0, up_bias))
    ob.rotation_euler = (ctr - ob.location).to_track_quat('-Z', 'Y').to_euler()
    return ob


def crop_to_model(cam, margin=.025):
    """render only the part of the frame the observatory covers (plus a small margin)"""
    sc = bpy.context.scene
    bpy.context.view_layer.update()
    xs, ys = [], []
    for o in col.objects:
        mw = o.matrix_world
        for v in o.data.vertices:
            q = world_to_camera_view(sc, cam, mw @ v.co)
            xs.append(q.x)
            ys.append(q.y)
    r = sc.render
    r.use_border, r.use_crop_to_border = True, True
    r.border_min_x, r.border_max_x = max(0., min(xs) - margin), min(1., max(xs) + margin)
    r.border_min_y, r.border_max_y = max(0., min(ys) - margin), min(1., max(ys) + margin)
    print(json.dumps({'crop_px': [round((r.border_max_x - r.border_min_x) * r.resolution_x), round((r.border_max_y - r.border_min_y) * r.resolution_y)]}))


def render(path, w, h, transparent=False, fmt='PNG'):
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.render.film_transparent = transparent
    sc.render.image_settings.file_format = fmt
    sc.render.image_settings.color_mode = 'RGBA' if transparent else 'RGB'
    if fmt == 'WEBP':
        sc.render.image_settings.quality = 86
    sc.render.filepath = str(path)
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print(json.dumps({'render': str(path), 's': round(time.time() - t, 1)}))


views = [v for v in str(arg('--render', '')).split(',') if v]
if views:
    net_curves()
    setup_cycles(int(arg('--samples', 96)))
    for o in bpy.context.scene.objects:
        if o.name == 'NISAR_net':
            o.hide_render = True
    sunlight = light('Sun', 'SUN', (-30, -40, 40), 4.2, color=(1, .97, .92))
    if 'review' in views:
        world('interior', .9, (.17, .18, .2))
        for nm, dvec, res in (('rv_three_quarter', (-1, -1.1, .55), (1500, 1000)), ('rv_side', (0, -1, .08), (1500, 1000)),
                              ('rv_front', (1, -.15, .1), (1500, 1000)), ('rv_below', (.4, -.6, -1), (1200, 1200)),
                              ('rv_top', (.15, -.2, 1), (1200, 1200))):
            bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = res
            camera(dvec, lens=50)
            render(RENDERS / f'{nm}.png', *res)
        # close-ups of the spacecraft body and the reflector rim
        bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = 1500, 1000
        cam = camera((-1, -1.2, .5), lens=50, target=(1.9, 0, .3))
        cam.location = V((1.9, 0, .3)) + V((-1, -1.2, .6)).normalized() * 11
        cam.rotation_euler = (V((1.9, 0, .3)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
        render(RENDERS / 'rv_body.png', 1500, 1000)
        tgt = GEOM['C'] - GEOM['u'] * 6 + GEOM['n'] * .8
        cam.location = tgt + V((-1, -1.4, -.2)).normalized() * 6
        cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler()
        render(RENDERS / 'rv_rim.png', 1500, 1000)
    if 'studio' in views:
        world('interior', .7, (1, 1, 1), 0.)
        light('Key', 'AREA', (-14, -22, 22), 9000, size=12)
        light('Rim', 'AREA', (16, 20, 6), 4000, size=10, color=(.9, .94, 1))
        sunlight.data.energy = 2.2
        bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = 2000, 1500
        cam = camera((-1, -1.2, .78), lens=60, pad=1.0)
        crop_to_model(cam)          # the still is shown with object-fit: contain, so empty margins would only shrink it
        render(RENDERS / 'studio.png', 2000, 1500, transparent=True)
        render(ROOT / 'site/assets/nisar_studio.webp', 2000, 1500, transparent=True, fmt='WEBP')
        bpy.context.scene.render.use_border = False
    if 'space' in views:
        world('night', .25, (0, 0, 0), 0.)
        sunlight.data.energy = 5.
        light('EarthGlow', 'AREA', (4, 2, -30), 30000, size=40, color=(.45, .62, 1))
        bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = 1920, 1080
        camera((-1, -.85, .55), lens=45, pad=.92)
        render(RENDERS / 'space.png', 1920, 1080)

bpy.ops.file.pack_all()
bpy.context.preferences.filepaths.save_version = 0      # no nisar.blend1 backups
bpy.ops.wm.save_as_mainfile(filepath=str(MODELS / 'nisar.blend'))
print(json.dumps({'done_s': round(time.time() - T0, 1)}))
