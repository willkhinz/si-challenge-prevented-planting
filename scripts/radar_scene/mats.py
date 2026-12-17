"""Materials for the "Why radar" render (Cycles): corn, the soils, water, rain, the cloud, the satellites' beams.
Textures are Poly Haven CC0 (models/radar/ph, see CREDITS.md there)."""
import pathlib

import bpy

PH = pathlib.Path(__file__).resolve().parents[2] / "models/radar/ph"


def _img(path, data=False):
    im = bpy.data.images.load(str(path), check_existing=True)
    if data:
        im.colorspace_settings.name = "Non-Color"
    return im


def new(name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    return m, nt, nt.nodes, nt.links


def out_node(N):
    o = N.new("ShaderNodeOutputMaterial")
    o.target = "CYCLES"
    return o


def principled(N, **kw):
    p = N.new("ShaderNodeBsdfPrincipled")
    for k, v in kw.items():
        p.inputs[k].default_value = v
    return p


def tex_set(N, L, name, scale, coords="UV", rot=0.0):
    """A Poly Haven set as nodes: returns (color socket, roughness socket, normal-map node, height socket)."""
    tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = scale
    mp.inputs["Rotation"].default_value = (0, 0, rot)
    L.new(tc.outputs[coords], mp.inputs["Vector"])
    nodes = {}
    for key, data in (("diff", False), ("rough", True), ("nor_gl", True), ("disp", True)):
        t = N.new("ShaderNodeTexImage")
        t.image = _img(PH / name / f"{name}_{key}_2k.jpg", data)
        t.interpolation = "Cubic" if key == "disp" else "Linear"
        L.new(mp.outputs["Vector"], t.inputs["Vector"])
        nodes[key] = t
    nm = N.new("ShaderNodeNormalMap")
    L.new(nodes["nor_gl"].outputs["Color"], nm.inputs["Color"])
    return nodes["diff"].outputs["Color"], nodes["rough"].outputs["Color"], nm, nodes["disp"].outputs["Color"]


# the cut faces' soil photo repeats every 1.8 m. Its coordinates are first bent a little, differently all along the wall
# (wall_warp_nodes here, build.wall_warp for the faces' relief: up to about 0.8 m sideways, so no two repeats sit the same
# distance apart); then it is sampled twice, the second time at WALL2 (scale, then u and v offsets, in tiles), and the two
# are blended by a slowly winding mask (wall_mask_nodes, build.wall_mask). No repeat lines up along the 30 m wall.
WALL2 = (.72, .37, .13)


def wall_warp_nodes(N, L, uv):
    """The bent tile coordinates, from (u, v): the same function as build.wall_warp. Returns a vector socket."""
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(uv, sep.inputs["Vector"])
    u, v = sep.outputs["X"], sep.outputs["Y"]
    lin = lambda a, b, c: math_node(N, L, "ADD", math_node(N, L, "ADD", math_node(N, L, "MULTIPLY", u, a), math_node(N, L, "MULTIPLY", v, b)), c)
    wu = math_node(N, L, "ADD", math_node(N, L, "MULTIPLY", math_node(N, L, "SINE", lin(.5, .3, .7)), .45),
                   math_node(N, L, "MULTIPLY", math_node(N, L, "SINE", lin(1.1, -.4, 2.6)), .15))
    wv = math_node(N, L, "MULTIPLY", math_node(N, L, "SINE", lin(.7, .9, 1.9)), .15)
    cmb = N.new("ShaderNodeCombineXYZ")
    L.new(math_node(N, L, "ADD", u, wu), cmb.inputs["X"])
    L.new(math_node(N, L, "ADD", v, wv), cmb.inputs["Y"])
    return cmb.outputs["Vector"]


def wall_mask_nodes(N, L, uv):
    """The blend between the two samples, from the face's tile coordinates (u, v): the same function as build.wall_mask."""
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(uv, sep.inputs["Vector"])
    u, v = sep.outputs["X"], sep.outputs["Y"]
    inner = math_node(N, L, "MULTIPLY", math_node(N, L, "SINE", math_node(N, L, "ADD", math_node(N, L, "MULTIPLY", u, .83), 1.3)), .7)
    a1 = math_node(N, L, "ADD", math_node(N, L, "ADD", math_node(N, L, "MULTIPLY", u, 1.9), inner),
                   math_node(N, L, "ADD", math_node(N, L, "MULTIPLY", v, .4), 1.1))
    a2 = math_node(N, L, "ADD", math_node(N, L, "SUBTRACT", math_node(N, L, "MULTIPLY", u, 3.1), math_node(N, L, "MULTIPLY", v, 1.2)), .4)
    f = math_node(N, L, "ADD", math_node(N, L, "MULTIPLY", math_node(N, L, "SINE", a1), .32),
                  math_node(N, L, "MULTIPLY", math_node(N, L, "SINE", a2), .18))
    mr = N.new("ShaderNodeMapRange")
    mr.interpolation_type = "SMOOTHSTEP"
    mr.inputs["From Min"].default_value = .38 - .5
    mr.inputs["From Max"].default_value = .62 - .5
    L.new(f, mr.inputs["Value"])
    return mr.outputs["Result"]


def tex_set_mixed(N, L, name):
    """tex_set for the cut faces, at the faces' UVs: two samples (the second at WALL2) blended by wall_mask_nodes.
    Returns (color socket, roughness socket, normal-map node)."""
    tc = N.new("ShaderNodeTexCoord")
    uv = tc.outputs["UV"]
    bent = wall_warp_nodes(N, L, uv)
    m2 = N.new("ShaderNodeMapping")
    m2.inputs["Scale"].default_value = (WALL2[0], WALL2[0], 1.0)
    m2.inputs["Location"].default_value = (WALL2[1], WALL2[2], 0.0)
    L.new(bent, m2.inputs["Vector"])
    mask = wall_mask_nodes(N, L, uv)
    out = {}
    for key, data in (("diff", False), ("rough", True), ("nor_gl", True)):
        pair = []
        for vec in (bent, m2.outputs["Vector"]):
            t = N.new("ShaderNodeTexImage")
            t.image = _img(PH / name / f"{name}_{key}_2k.jpg", data)
            t.interpolation = "Linear"
            L.new(vec, t.inputs["Vector"])
            pair.append(t.outputs["Color"])
        out[key] = mixrgb(N, L, pair[0], pair[1], mask)
    nm = N.new("ShaderNodeNormalMap")
    L.new(out["nor_gl"], nm.inputs["Color"])
    return out["diff"], out["rough"], nm


def math_node(N, L, op, a, b=None, clamp=False):
    m = N.new("ShaderNodeMath")
    m.operation = op
    m.use_clamp = clamp
    for i, x in enumerate((a, b)):
        if x is None:
            continue
        if isinstance(x, (int, float)):
            m.inputs[i].default_value = x
        else:
            L.new(x, m.inputs[i])
    return m.outputs[0]


def mixrgb(N, L, a, b, fac, mode="MIX"):
    m = N.new("ShaderNodeMix")
    m.data_type = "RGBA"
    m.blend_type = mode
    for sock, x in ((m.inputs[0], fac), (m.inputs[6], a), (m.inputs[7], b)):
        if isinstance(x, (int, float)):
            sock.default_value = x
        elif isinstance(x, tuple):
            sock.default_value = x
        else:
            L.new(x, sock)
    return m.outputs[2]


def hsv(N, L, col, h=.5, s=1.0, v=1.0):
    n = N.new("ShaderNodeHueSaturation")
    n.inputs["Hue"].default_value = h
    n.inputs["Saturation"].default_value = s
    n.inputs["Value"].default_value = v
    L.new(col, n.inputs["Color"])
    return n.outputs["Color"]


# ---------------------------------------------------------------- corn
def corn_leaf():
    """Corn leaf: deep green, satin-glossy and rain-wet on top, paler and greyer underneath, glowing yellow-green where the
    light comes through; long parallel veins, a pale midrib; old leaves darker with browning tips, young ones lighter."""
    m, nt, N, L = new("corn_leaf")
    o = out_node(N)
    uvm = N.new("ShaderNodeUVMap")
    uvm.uv_map = "UVMap"
    inf_uv = N.new("ShaderNodeUVMap")
    inf_uv.uv_map = "info"
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(uvm.outputs["UV"], sep.inputs["Vector"])
    sa = N.new("ShaderNodeSeparateXYZ")
    L.new(inf_uv.outputs["UV"], sa.inputs["Vector"])
    age = sa.outputs["X"]
    u, v = sep.outputs["X"], sep.outputs["Y"]
    vein = N.new("ShaderNodeTexWave")
    vein.wave_type = "BANDS"
    vein.bands_direction = "Y"
    vein.inputs["Scale"].default_value = 11.0
    vein.inputs["Distortion"].default_value = .8
    vein.inputs["Detail"].default_value = 1.0
    L.new(uvm.outputs["UV"], vein.inputs["Vector"])
    mid = math_node(N, L, "ABSOLUTE", math_node(N, L, "SUBTRACT", v, .5))
    rib = math_node(N, L, "MULTIPLY", math_node(N, L, "SUBTRACT", .05, mid), 40.0, clamp=True)
    inf = N.new("ShaderNodeObjectInfo")
    shade = math_node(N, L, "ADD", math_node(N, L, "MULTIPLY", age, .65), math_node(N, L, "MULTIPLY", inf.outputs["Random"], .35))
    ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.024, 0.062, 0.016, 1)
    ramp.color_ramp.elements[1].color = (0.058, 0.13, 0.026, 1)
    L.new(shade, ramp.inputs["Fac"])
    base = ramp.outputs["Color"]
    noise = N.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 4.0
    noise.inputs["Detail"].default_value = 6.0
    L.new(uvm.outputs["UV"], noise.inputs["Vector"])
    col = mixrgb(N, L, base, hsv(N, L, base, .51, 1.0, 1.2), math_node(N, L, "MULTIPLY", noise.outputs["Fac"], .8))
    col = mixrgb(N, L, col, hsv(N, L, col, .5, .95, .8), math_node(N, L, "MULTIPLY", vein.outputs["Fac"], .3))
    col = mixrgb(N, L, col, (0.2, 0.26, 0.09, 1), math_node(N, L, "MULTIPLY", rib, .55))
    # older leaves brown at the tip
    tip = math_node(N, L, "MULTIPLY", math_node(N, L, "SUBTRACT", u, .86), 9.0, clamp=True)
    tip = math_node(N, L, "MULTIPLY", tip, math_node(N, L, "SUBTRACT", 1.0, math_node(N, L, "MULTIPLY", age, 1.4), clamp=True))
    col = mixrgb(N, L, col, (0.2, 0.14, 0.05, 1), tip)
    geo = N.new("ShaderNodeNewGeometry")
    col = mixrgb(N, L, col, hsv(N, L, col, .5, .7, 1.35), math_node(N, L, "MULTIPLY", geo.outputs["Backfacing"], .8))
    p = principled(N, **{"Roughness": .45, "Specular IOR Level": .5, "Coat Weight": .2, "Coat Roughness": .08,
                         "Sheen Weight": .12, "Sheen Roughness": .4})
    L.new(col, p.inputs["Base Color"])
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .12
    L.new(vein.outputs["Fac"], bump.inputs["Height"])
    L.new(bump.outputs["Normal"], p.inputs["Normal"])
    tr = N.new("ShaderNodeBsdfTranslucent")
    L.new(hsv(N, L, col, .54, 1.15, 2.1), tr.inputs["Color"])
    mx = N.new("ShaderNodeMixShader")
    mx.inputs["Fac"].default_value = .3
    L.new(p.outputs[0], mx.inputs[1])
    L.new(tr.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], o.inputs["Surface"])
    return m


def corn_stalk():
    m, nt, N, L = new("corn_stalk")
    o = out_node(N)
    uv = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(uv.outputs["UV"], sep.inputs["Vector"])
    stripe = N.new("ShaderNodeTexWave")
    stripe.bands_direction = "Y"
    stripe.inputs["Scale"].default_value = 14
    L.new(uv.outputs["UV"], stripe.inputs["Vector"])
    col = mixrgb(N, L, (0.062, 0.1, 0.035, 1), (0.08, 0.125, 0.045, 1), sep.outputs["X"])
    col = mixrgb(N, L, col, hsv(N, L, col, .5, .7, 1.2), math_node(N, L, "MULTIPLY", stripe.outputs["Fac"], .25))
    p = principled(N, **{"Roughness": .5, "Coat Weight": .15, "Coat Roughness": .2})
    L.new(col, p.inputs["Base Color"])
    L.new(p.outputs[0], o.inputs["Surface"])
    return m


def corn_root():
    """Brace roots: pale yellow-green, flushed red-purple where the light reaches them."""
    m, nt, N, L = new("corn_root")
    o = out_node(N)
    uv = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(uv.outputs["UV"], sep.inputs["Vector"])
    col = mixrgb(N, L, (0.16, 0.06, 0.045, 1), (0.13, 0.15, 0.05, 1), sep.outputs["X"])
    p = principled(N, **{"Roughness": .45, "Coat Weight": .35, "Coat Roughness": .1})
    L.new(col, p.inputs["Base Color"])
    L.new(p.outputs[0], o.inputs["Surface"])
    return m


def corn_dry():
    """The lowest leaves, drying: straw and tan, green only near the stalk."""
    m, nt, N, L = new("corn_dry")
    o = out_node(N)
    uv = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(uv.outputs["UV"], sep.inputs["Vector"])
    noise = N.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 6
    noise.inputs["Detail"].default_value = 8
    L.new(uv.outputs["UV"], noise.inputs["Vector"])
    col = mixrgb(N, L, (0.1, 0.16, 0.04, 1), (0.34, 0.25, 0.1, 1), math_node(N, L, "MULTIPLY", sep.outputs["X"], 2.5, clamp=True))
    col = mixrgb(N, L, col, (0.2, 0.13, 0.06, 1), math_node(N, L, "MULTIPLY", noise.outputs["Fac"], .6))
    p = principled(N, **{"Roughness": .6, "Coat Weight": .25, "Coat Roughness": .15})
    L.new(col, p.inputs["Base Color"])
    tr = N.new("ShaderNodeBsdfTranslucent")
    L.new(col, tr.inputs["Color"])
    mx = N.new("ShaderNodeMixShader")
    mx.inputs["Fac"].default_value = .2
    L.new(p.outputs[0], mx.inputs[1])
    L.new(tr.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], o.inputs["Surface"])
    return m


_CORN = []


def corn_mats(ob):
    if not _CORN:
        _CORN.extend((corn_leaf(), corn_stalk(), corn_root(), corn_dry()))
    for mat in _CORN:
        ob.data.materials.append(mat)


# ---------------------------------------------------------------- ground
def soil_top(name="soil_top", tex="farm_soil", scale=(.45, .45, .45), dark=.55, wet=.6):
    """Tilled, rain-wet field soil (planted fields): darkened (the region's black soils), glossy where it is wettest."""
    m, nt, N, L = new(name)
    o = out_node(N)
    c, r, nm, h = tex_set(N, L, tex, scale, coords="Object")
    col = mixrgb(N, L, hsv(N, L, c, .5, .9, dark), (0.62, 0.5, 0.4, 1), 1.0, "MULTIPLY")
    p = principled(N)
    L.new(col, p.inputs["Base Color"])
    rough = math_node(N, L, "MULTIPLY", r, 1 - wet * .6)
    L.new(rough, p.inputs["Roughness"])
    nm.inputs["Strength"].default_value = 1.2
    L.new(nm.outputs["Normal"], p.inputs["Normal"])
    p.inputs["Coat Weight"].default_value = wet * .35
    p.inputs["Coat Roughness"].default_value = .12
    L.new(p.outputs[0], o.inputs["Surface"])
    return m


def soil_profile():
    """The cut faces: the region's soil profile (a black, organic topsoil about 30 cm deep; dark brown subsoil; olive-tan
    glacial till below about 90 cm), with wavy boundaries; under the soaked field it is darker and glistens with water."""
    m, nt, N, L = new("soil_profile")
    o = out_node(N)
    c, r, nm = tex_set_mixed(N, L, "excavated_soil_wall")
    geo = N.new("ShaderNodeNewGeometry")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["Position"], sep.inputs["Vector"])
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 1.3
    nz.inputs["Detail"].default_value = 5.0
    L.new(geo.outputs["Position"], nz.inputs["Vector"])
    zz = math_node(N, L, "ADD", sep.outputs["Z"], math_node(N, L, "MULTIPLY", math_node(N, L, "SUBTRACT", nz.outputs["Fac"], .5), .3))
    fac = math_node(N, L, "DIVIDE", math_node(N, L, "ADD", zz, 3.0), 3.0)
    ramp = N.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    stops = [(0.0, (0.26, 0.21, 0.13)), (0.64, (0.22, 0.175, 0.11)), (0.71, (0.085, 0.058, 0.036)),
             (0.875, (0.06, 0.042, 0.028)), (0.915, (0.022, 0.018, 0.014)), (1.0, (0.02, 0.016, 0.013))]
    cr.elements[0].position, cr.elements[0].color = stops[0][0], (*stops[0][1], 1)
    cr.elements[1].position, cr.elements[1].color = stops[-1][0], (*stops[-1][1], 1)
    for pos, col in stops[1:-1]:
        e = cr.elements.new(pos)
        e.color = (*col, 1)
    L.new(fac, ramp.inputs["Fac"])
    bw = N.new("ShaderNodeRGBToBW")
    L.new(c, bw.inputs["Color"])
    detail = math_node(N, L, "MINIMUM", math_node(N, L, "DIVIDE", bw.outputs["Val"], .3), 2.2)
    col = mixrgb(N, L, ramp.outputs["Color"], (1, 1, 1, 1), 1.0, "MULTIPLY")
    mixn = col.node
    L.new(detail, mixn.inputs[7])
    # wet: under the soaked field (|x| < 5), and a little everywhere in the top 30 cm after the rain
    ax = math_node(N, L, "ABSOLUTE", sep.outputs["X"])
    wet = math_node(N, L, "MULTIPLY", math_node(N, L, "SUBTRACT", 5.4, ax), 1.4, clamp=True)
    wet = math_node(N, L, "MULTIPLY", wet, math_node(N, L, "MULTIPLY", math_node(N, L, "ADD", zz, 1.6), 1.2, clamp=True))
    top = math_node(N, L, "MULTIPLY", math_node(N, L, "ADD", zz, .35), 3.0, clamp=True)
    wetall = math_node(N, L, "MAXIMUM", wet, math_node(N, L, "MULTIPLY", top, .3))
    col = mixrgb(N, L, col, hsv(N, L, col, .5, 1.1, .62), wet)
    p = principled(N)
    L.new(col, p.inputs["Base Color"])
    L.new(math_node(N, L, "MULTIPLY", r, math_node(N, L, "SUBTRACT", 1.0, math_node(N, L, "MULTIPLY", wetall, .62))), p.inputs["Roughness"])
    L.new(math_node(N, L, "MULTIPLY", wetall, .22), p.inputs["Coat Weight"])
    p.inputs["Coat Roughness"].default_value = .08
    nm.inputs["Strength"].default_value = 1.4
    L.new(nm.outputs["Normal"], p.inputs["Normal"])
    L.new(nm.outputs["Normal"], p.inputs["Coat Normal"])
    L.new(p.outputs[0], o.inputs["Surface"])
    return m


def stone():
    """Field stones from the glacial till: granite pinks, greys and dark basalt, one shade per stone."""
    m, nt, N, L = new("stone")
    o = out_node(N)
    inf = N.new("ShaderNodeObjectInfo")
    ramp = N.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "CONSTANT"
    cr.elements[0].color = (0.13, 0.11, 0.09, 1)
    cr.elements[1].position = .75
    cr.elements[1].color = (0.06, 0.06, 0.06, 1)
    for pos, col in ((.25, (0.17, 0.12, 0.1)), (.5, (0.14, 0.14, 0.13))):
        e = cr.elements.new(pos)
        e.color = (*col, 1)
    L.new(inf.outputs["Random"], ramp.inputs["Fac"])
    tc = N.new("ShaderNodeTexCoord")
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 22
    nz.inputs["Detail"].default_value = 8
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    vor = N.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 40
    L.new(tc.outputs["Object"], vor.inputs["Vector"])
    col = mixrgb(N, L, ramp.outputs["Color"], hsv(N, L, ramp.outputs["Color"], .5, .7, 1.3), math_node(N, L, "MULTIPLY", vor.outputs["Distance"], .6))
    col = mixrgb(N, L, col, (0.05, 0.04, 0.03, 1), math_node(N, L, "MULTIPLY", nz.outputs["Fac"], .5))
    p = principled(N, **{"Roughness": .62, "Coat Weight": .25, "Coat Roughness": .2})
    L.new(col, p.inputs["Base Color"])
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .4
    L.new(nz.outputs["Fac"], bump.inputs["Height"])
    L.new(bump.outputs["Normal"], p.inputs["Normal"])
    L.new(p.outputs[0], o.inputs["Surface"])
    return m


def fine_root():
    m, nt, N, L = new("fine_root")
    o = out_node(N)
    p = principled(N, **{"Base Color": (0.36, 0.29, 0.2, 1), "Roughness": .55, "Coat Weight": .2, "Coat Roughness": .2})
    L.new(p.outputs[0], o.inputs["Surface"])
    return m


def straw():
    """Last year's corn stalks, weathered grey-tan and darkened by the wet."""
    m, nt, N, L = new("straw")
    o = out_node(N)
    tc = N.new("ShaderNodeTexCoord")
    inf = N.new("ShaderNodeObjectInfo")
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 9
    nz.inputs["Detail"].default_value = 6
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    st = N.new("ShaderNodeTexWave")
    st.bands_direction = "X"
    st.inputs["Scale"].default_value = 60
    L.new(tc.outputs["UV"], st.inputs["Vector"])
    col = mixrgb(N, L, (0.2, 0.165, 0.11, 1), (0.1, 0.085, 0.06, 1), nz.outputs["Fac"])
    col = mixrgb(N, L, col, hsv(N, L, col, .5, .8, 1.3), math_node(N, L, "MULTIPLY", st.outputs["Fac"], .3))
    p = principled(N, **{"Roughness": .5, "Coat Weight": .3, "Coat Roughness": .15})
    L.new(col, p.inputs["Base Color"])
    L.new(p.outputs[0], o.inputs["Surface"])
    return m


def rain(x1=15.0, y0=-6.0, y1=6.0):
    """Rain streaks: thin and mostly clear; seen only between the ground and the cloud's base, and only over the slice
    (|x| < x1, y0 < y < y1), so none falls past its edges into the dark or in front of its cut faces."""
    m, nt, N, L = new("rain")
    o = out_node(N)
    geo = N.new("ShaderNodeNewGeometry")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["Position"], sep.inputs["Vector"])
    z = sep.outputs["Z"]
    mask = math_node(N, L, "MULTIPLY", math_node(N, L, "MULTIPLY", math_node(N, L, "SUBTRACT", 10.2, z), .8, clamp=True),
                     math_node(N, L, "MULTIPLY", math_node(N, L, "SUBTRACT", z, .02), 8.0, clamp=True))
    inx = math_node(N, L, "MULTIPLY", math_node(N, L, "SUBTRACT", x1 - .05, math_node(N, L, "ABSOLUTE", sep.outputs["X"])), 1 / .35, clamp=True)
    iny = math_node(N, L, "MULTIPLY",
                    math_node(N, L, "MULTIPLY", math_node(N, L, "SUBTRACT", sep.outputs["Y"], y0 + .05), 1 / .35, clamp=True),
                    math_node(N, L, "MULTIPLY", math_node(N, L, "SUBTRACT", y1 - .05, sep.outputs["Y"]), 1 / .35, clamp=True))
    mask = math_node(N, L, "MULTIPLY", mask, math_node(N, L, "MULTIPLY", inx, iny))
    g = principled(N, **{"Base Color": (0.9, 0.93, 1.0, 1), "Roughness": .08, "IOR": 1.333, "Transmission Weight": .85})
    tr = N.new("ShaderNodeBsdfTransparent")
    mx = N.new("ShaderNodeMixShader")
    L.new(math_node(N, L, "MULTIPLY", mask, .6), mx.inputs["Fac"])
    L.new(tr.outputs[0], mx.inputs[1])
    L.new(g.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], o.inputs["Surface"])
    return m


def cloud():
    """The storm cloud's water droplets: white, strongly forward-scattering; the grid's own density (Geometry Nodes)
    shapes it, so its base comes out dark and its sunlit tops bright."""
    m, nt, N, L = new("cloud")
    o = out_node(N)
    v = N.new("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = (0.93, 0.94, 0.96, 1)
    v.inputs["Density"].default_value = 7.0
    v.inputs["Anisotropy"].default_value = .62
    v.inputs["Density Attribute"].default_value = "density"
    v.name = "cloud_vol"
    L.new(v.outputs[0], o.inputs["Volume"])
    return m


def rain_veil():
    """Grey rain shafts hanging under the cloud: a thin haze, streaked up and down, thickest under the cloud's middle."""
    m, nt, N, L = new("rain_veil")
    o = out_node(N)
    geo = N.new("ShaderNodeNewGeometry")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(geo.outputs["Position"], sep.inputs["Vector"])
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 1.0, .06)
    mp.inputs["Rotation"].default_value = (0, .12, 0)
    L.new(geo.outputs["Position"], mp.inputs["Vector"])
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = .55
    nz.inputs["Detail"].default_value = 3.0
    L.new(mp.outputs["Vector"], nz.inputs["Vector"])
    streak = math_node(N, L, "MULTIPLY", math_node(N, L, "SUBTRACT", nz.outputs["Fac"], .38), 3.0, clamp=True)
    ax = math_node(N, L, "ABSOLUTE", sep.outputs["X"])
    core = math_node(N, L, "MULTIPLY", math_node(N, L, "SUBTRACT", 14.5, ax), .16, clamp=True)
    ay = math_node(N, L, "ABSOLUTE", sep.outputs["Y"])
    core = math_node(N, L, "MULTIPLY", core, math_node(N, L, "MULTIPLY", math_node(N, L, "SUBTRACT", 6.2, ay), .3, clamp=True))
    zf = math_node(N, L, "MULTIPLY", math_node(N, L, "SUBTRACT", 10.0, sep.outputs["Z"]), .5, clamp=True)
    d = math_node(N, L, "MULTIPLY", math_node(N, L, "MULTIPLY", streak, core), zf)
    v = N.new("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = (0.75, 0.79, 0.84, 1)
    v.inputs["Anisotropy"].default_value = .3
    v.name = "veil_vol"
    dm = math_node(N, L, "MULTIPLY", d, .01)
    dm.node.name = "veil_density"
    L.new(dm, v.inputs["Density"])
    L.new(v.outputs[0], o.inputs["Volume"])
    return m


def beam(name, col, lam, crest, length, r0, r1):
    """What comes down from a satellite, as a soft shaft of light of its own colour (a glowing volume, no surface), with
    wave crests lam metres apart moving down it. The beam's object has its axis along local -z, from 0 (the satellite's
    end) to -length. Per frame the scene sets the nodes 'grow' (how far down it has come, 0-1), 'phase' (metres the
    crests have moved) and 'gain'."""
    m, nt, N, L = new(name)
    o = out_node(N)
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Object"], sep.inputs["Vector"])
    grow, phase, gain = (N.new("ShaderNodeValue") for _ in range(3))
    grow.name, phase.name, gain.name = "grow", "phase", "gain"
    grow.outputs[0].default_value, phase.outputs[0].default_value, gain.outputs[0].default_value = 1.0, 0.0, 1.0
    s_ = math_node(N, L, "MULTIPLY", sep.outputs["Z"], -1.0)                  # metres from the satellite's end
    w = math_node(N, L, "DIVIDE", s_, length)
    R = math_node(N, L, "ADD", r0, math_node(N, L, "MULTIPLY", w, r1 - r0))
    rr = math_node(N, L, "DIVIDE", math_node(N, L, "SQRT", math_node(N, L, "ADD", math_node(N, L, "MULTIPLY", sep.outputs["X"], sep.outputs["X"]),
                                                                      math_node(N, L, "MULTIPLY", sep.outputs["Y"], sep.outputs["Y"]))), R)
    prof = math_node(N, L, "SUBTRACT", 1.0, math_node(N, L, "MULTIPLY", rr, rr), clamp=True)
    prof = math_node(N, L, "POWER", math_node(N, L, "MAXIMUM", prof, 1e-4), 2.4)
    shown = math_node(N, L, "MULTIPLY", math_node(N, L, "SUBTRACT", grow.outputs[0], w), 80.0, clamp=True)
    near = math_node(N, L, "SUBTRACT", 1.0, math_node(N, L, "MULTIPLY", math_node(N, L, "SUBTRACT", grow.outputs[0], w), 12.0, clamp=True))
    head = math_node(N, L, "MULTIPLY", near, math_node(N, L, "LESS_THAN", grow.outputs[0], .999))
    ph = math_node(N, L, "DIVIDE", math_node(N, L, "SUBTRACT", s_, phase.outputs[0]), lam)
    cs = math_node(N, L, "MULTIPLY", math_node(N, L, "COSINE", math_node(N, L, "MULTIPLY", ph, 6.283185)), .5)
    band = math_node(N, L, "POWER", math_node(N, L, "MAXIMUM", math_node(N, L, "ADD", cs, .5), 1e-4), 26.0)
    top = math_node(N, L, "MULTIPLY", w, 3.5, clamp=True)
    a = math_node(N, L, "ADD", .16 if crest else .45, math_node(N, L, "MULTIPLY", band, crest * 3.2))
    a = math_node(N, L, "ADD", a, math_node(N, L, "MULTIPLY", head, 1.5))
    a = math_node(N, L, "MULTIPLY", a, prof)
    a = math_node(N, L, "MULTIPLY", a, math_node(N, L, "MULTIPLY", shown, top))
    a = math_node(N, L, "MULTIPLY", a, gain.outputs[0])
    em = N.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*col, 1)
    em.name = "em"
    st = math_node(N, L, "MULTIPLY", a, 1.0)
    st.node.name = "strength"
    L.new(st, em.inputs["Strength"])
    L.new(em.outputs[0], o.inputs["Volume"])
    return m


def water():
    """Puddle water: clear, muddy brown in depth, with rings where rain hits (uRipple phase from the scene)."""
    m, nt, N, L = new("water")
    o = out_node(N)
    p = principled(N, **{"Base Color": (1, 1, 1, 1), "Roughness": .015, "IOR": 1.333, "Transmission Weight": 1.0})
    tc = N.new("ShaderNodeTexCoord")
    vor = N.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 5.0
    vor.voronoi_dimensions = "3D"
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1, 1, 0)
    L.new(tc.outputs["Object"], mp.inputs["Vector"])
    L.new(mp.outputs["Vector"], vor.inputs["Vector"])
    # rings: sin of the distance to each cell's point, fading out; the phase is driven per frame
    ph = N.new("ShaderNodeValue")
    ph.name = "ripple_phase"
    ph.outputs[0].default_value = 0.0
    d = vor.outputs["Distance"]
    ring = math_node(N, L, "SINE", math_node(N, L, "SUBTRACT", math_node(N, L, "MULTIPLY", d, 90.0), ph.outputs[0]))
    fade = math_node(N, L, "SUBTRACT", 1.0, math_node(N, L, "MULTIPLY", d, 5.0), clamp=True)
    h = math_node(N, L, "MULTIPLY", ring, fade)
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .25
    bump.inputs["Distance"].default_value = .002
    L.new(h, bump.inputs["Height"])
    L.new(bump.outputs["Normal"], p.inputs["Normal"])
    L.new(p.outputs[0], o.inputs["Surface"])
    va = N.new("ShaderNodeVolumeAbsorption")
    va.inputs["Color"].default_value = (0.42, 0.3, 0.17, 1)
    va.inputs["Density"].default_value = 22.0
    L.new(va.outputs[0], o.inputs["Volume"])
    return m
