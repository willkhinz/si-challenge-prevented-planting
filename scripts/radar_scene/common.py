"""Scene set-up shared by the build and the tests: render settings (Cycles on the Mac's GPU) and the world light."""
import pathlib

import bpy

ROOT = pathlib.Path(__file__).resolve().parents[2]
PH = ROOT / "models/radar/ph"


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def gpu():
    """Cycles on the Mac's GPU (Metal). Preferences aren't saved in the .blend, so every run calls this."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    bpy.context.scene.cycles.device = "GPU"


def cycles(samples=64, w=960, h=540, denoise=True, vol_bounces=2):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    gpu()
    sc.cycles.samples = samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = .015
    sc.cycles.use_denoising = denoise
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.max_bounces = 10
    sc.cycles.diffuse_bounces = 3
    sc.cycles.glossy_bounces = 4
    sc.cycles.transmission_bounces = 10
    sc.cycles.transparent_max_bounces = 48
    sc.cycles.volume_bounces = vol_bounces
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.cycles.blur_glossy = 1.0
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_depth = "16"
    return sc


def world(hdri_strength=.9, rot=0.0, bg=(0, 0, 0), below=1.0):
    """Light from Poly Haven's farmland_overcast sky; the camera sees black (the page is black)."""
    w = bpy.data.worlds.new("world")
    bpy.context.scene.world = w
    nt = w.node_tree
    N, L = nt.nodes, nt.links
    for n in list(N):
        N.remove(n)
    out = N.new("ShaderNodeOutputWorld")
    env = N.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(PH / "farmland_overcast/farmland_overcast_2k.hdr"), check_existing=True)
    tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, 0, rot)
    L.new(tc.outputs["Generated"], mp.inputs["Vector"])
    L.new(mp.outputs["Vector"], env.inputs["Vector"])
    b1 = N.new("ShaderNodeBackground")
    # the ground under the slab is dark soil, not the sky picture's bright field: light from below the horizon is weaker
    sz = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Generated"], sz.inputs["Vector"])
    mr = N.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = -.05, .15
    mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = below * hdri_strength, hdri_strength
    L.new(sz.outputs["Z"], mr.inputs["Value"])
    L.new(mr.outputs[0], b1.inputs["Strength"])
    L.new(env.outputs["Color"], b1.inputs["Color"])
    b2 = N.new("ShaderNodeBackground")
    b2.inputs["Color"].default_value = (*bg, 1)
    lp = N.new("ShaderNodeLightPath")
    mx = N.new("ShaderNodeMixShader")
    L.new(lp.outputs["Is Camera Ray"], mx.inputs["Fac"])
    L.new(b1.outputs[0], mx.inputs[1])
    L.new(b2.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], out.inputs["Surface"])
    return w


def bloom(threshold=1.0, strength=.4, size=.6):
    """A soft lens glow around the brightest things (the beams and where they land), as a camera would show it."""
    sc = bpy.context.scene
    ng = bpy.data.node_groups.new("comp", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    N, L = ng.nodes, ng.links
    rl = N.new("CompositorNodeRLayers")
    g = N.new("CompositorNodeGlare")
    for key, vals in (("Type", ("BLOOM", "Bloom")), ("Quality", ("HIGH", "High"))):
        for v in vals:
            try:
                g.inputs[key].default_value = v
                break
            except (TypeError, ValueError):
                pass
    g.inputs["Threshold"].default_value = threshold
    g.inputs["Strength"].default_value = strength
    g.inputs["Size"].default_value = size
    out = N.new("NodeGroupOutput")
    L.new(rl.outputs["Image"], g.inputs["Image"])
    L.new(g.outputs["Image"], out.inputs[0])
    sc.compositing_node_group = ng
    sc.render.use_compositing = True
    return g


def link(ob, coll=None):
    (coll or bpy.context.scene.collection).objects.link(ob)
    return ob


def camera(loc, look, lens=50, name="cam"):
    from mathutils import Vector
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = .05
    cd.clip_end = 2000
    cam = link(bpy.data.objects.new(name, cd))
    cam.location = loc
    d = Vector(look) - Vector(loc)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam
    return cam


def sun(rot_deg=(50, 0, 40), strength=3.0, color=(1, .93, .82), angle=2.0):
    import math
    ld = bpy.data.lights.new("sun", "SUN")
    ld.energy = strength
    ld.color = color
    ld.angle = math.radians(angle)
    s = link(bpy.data.objects.new("sun", ld))
    s.rotation_euler = [math.radians(a) for a in rot_deg]
    return s
