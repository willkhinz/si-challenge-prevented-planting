import sys, pathlib, math, random
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import importlib, bpy
import common, corn, mats
for m in (common, corn, mats): importlib.reload(m)
mats._CORN.clear()
common.reset()
common.cycles(samples=128, w=1000, h=1000)
common.world(hdri_strength=1.0)
common.sun(rot_deg=(62, 0, 145), strength=2.5)
bpy.ops.mesh.primitive_grid_add(x_subdivisions=500, y_subdivisions=500, size=6)
g = bpy.context.object
g.data.materials.append(mats.soil_top())
tex = bpy.data.textures.new("disp", "IMAGE"); tex.image = bpy.data.images.load(str(mats.PH / "farm_soil/farm_soil_disp_2k.jpg"))
tex.image.colorspace_settings.name = "Non-Color"
dm = g.modifiers.new("d", "DISPLACE"); dm.texture = tex; dm.texture_coords = "OBJECT"; dm.strength = .05; dm.mid_level = .5
for poly in g.data.polygons: poly.use_smooth = True
plants = []
rng = random.Random(3)
for row in (-.76, 0, .76):
    for j in range(-6, 7):
        ob, H = corn.make_corn(f"corn{len(plants)}", seed=200 + len(plants))
        mats.corn_mats(ob)
        ob.location = (j * .19 + rng.uniform(-.03, .03), row + rng.uniform(-.03, .03), 0); ob.rotation_euler[2] = rng.uniform(-.4, .4)
        common.link(ob); plants.append(ob)
common.camera((3.4, -2.2, 1.45), (0, 0, 1.0), lens=38)
bpy.context.scene.render.filepath = sys.argv[sys.argv.index("--") + 1]
bpy.ops.render.render(write_still=True)
print("tris", sum(len(p.data.polygons) for p in plants), "plants", len(plants))
