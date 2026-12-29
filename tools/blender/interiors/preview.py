"""
Look at a room without Unity, or export it.
  blender -b --factory-startup --python-exit-code 3 --python interiors/preview.py -- <Pieces> <outdir> "name x y z tx ty tz fov" ...
Pieces: Hub, Storage, Utilities, Greenhouse, Airlock, Tunnel0..3 (comma separated). Views are in GAME coordinates (y up),
the camera's place and what it looks at. Env: QUICK=1 skips the baked shade; MARS_ASSETS=<dir> also exports the pieces there.
Lamps are roughly where the game puts them. The game's own shader adds cloth weave, wood grain, deck bars and wear on top.
"""
import bpy, sys, os, math, re
from mathutils import Vector
args = sys.argv[sys.argv.index("--") + 1:]; only, out, views = args[0], args[1], args[2:]
os.environ["MARS_PIECES"] = only; HERE = os.path.dirname(os.path.abspath(__file__)); path = os.path.join(HERE, "..", "outpost_modules.py"); src = open(path).read()
if "Hub" not in only.split(","):       # the hub's shell is slow to cut
    a = src.index("# ------------------------------------------------------------------ hub (MARSHA"); b = src.index("# ------------------------------------------------------------------ preview props"); src = src[:a] + "\n" * src[a:b].count("\n") + src[b:]
if not os.environ.get("MARS_ASSETS"): src = src.replace('m.solver = "EXACT"', 'm.solver = "MANIFOLD"')      # quick, good enough to look at
ns = {"__name__": "__main__", "__file__": path}
exec(compile(src, path, "exec"), ns); scene = bpy.context.scene; names = only.split(",")
if not os.environ.get("MARS_ASSETS"):      # the outside of the hub only slows a look at the inside
    for o in list(ns["pieces"]["Hub"].objects) if "Hub" in names else []:
        if o.name.startswith(("Hull", "Strut", "Walkway", "Deck rail", "Rail post", "Deck lamp", "Ribbon", "Window ribbon", "Buttress", "Solar", "Mast", "Dish", "Soil bank")): bpy.data.objects.remove(o, do_unlink=True)
for o in list(ns["pieces"].get("PreviewProps", bpy.data.collections.new("none")).objects): bpy.data.objects.remove(o, do_unlink=True)
tris = {n: sum(len(p.vertices) - 2 for o in ns["pieces"][n].all_objects if o.type == "MESH" for p in o.data.polygons) for n in names}; print("TRIANGLES", tris)
if os.environ.get("MARS_ASSETS"): print("EXPORTED", ns["export_all"]())
elif not os.environ.get("QUICK"):      # bake as the export does, without writing files
    real = bpy.ops.export_scene.fbx; ns["EXPORT"] = out; code = src[src.index("def export_all():"):src.index('if globals().get("EXPORT_NOW")')].replace("bpy.ops.export_scene.fbx(", "dict("); exec(compile(code, "bake", "exec"), ns); ns["export_all"]()
baked = not os.environ.get("QUICK")
for m in bpy.data.materials:
    if not m.node_tree: continue
    b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is None: continue
    e = b.inputs["Emission Strength"].default_value
    if e > 2: b.inputs["Emission Strength"].default_value = 2.2
    if not baked or e > 0 or b.inputs["Alpha"].default_value < 1: continue
    nt = m.node_tree; u = nt.nodes.new("ShaderNodeUVMap"); sp = nt.nodes.new("ShaderNodeSeparateXYZ"); mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; c = b.inputs["Base Color"].default_value
    nt.links.new(u.outputs[0], sp.inputs[0]); nt.links.new(sp.outputs[0], mx.inputs[0]); mx.inputs[6].default_value = (c[0] * .22, c[1] * .2, c[2] * .19, 1); mx.inputs[7].default_value = c; nt.links.new(mx.outputs[2], b.inputs["Base Color"])
LAMPS = {"Hub": [(0, 4.6, 0, 420)] + [(3.4 * math.cos(a), 2.6, 3.4 * math.sin(a), 60) for a in (0.785, 2.356, 3.927, 5.498)], "Storage": [(-14, 2.5, 0, 90), (-9.5, 2.5, 0, 90)], "Utilities": [(10, 4.4, 0, 260), (14.5, 4.4, 0, 260), (19, 4.4, 0, 260)],
         "Greenhouse": [(0, 2.8, -15.5, 90), (0, 2.8, -9.5, 90)], "Airlock": [(0, 2.3, 15, 90)], "Tunnel0": [(-6.3, 2.3, 0, 40)], "Tunnel1": [(6.3, 2.3, 0, 40)], "Tunnel2": [(0, 2.3, -6.0, 40)], "Tunnel3": [(0, 2.3, 7.3, 40), (0, 2.3, 10.8, 40)]}
for n in names:
    for x, y, z, p in LAMPS.get(n, []):
        l = bpy.data.objects.new("lamp", bpy.data.lights.new("lamp", "POINT")); l.data.energy = p; l.data.shadow_soft_size = 0.5; l.data.use_shadow = p > 80; l.data.color = (1, .93, .84); l.location = (x, z, y); scene.collection.objects.link(l)
bg = next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (.32, .31, .32, 1); bg.inputs[1].default_value = 0.55
for o in bpy.data.objects:
    if o.type == "LIGHT" and o.data.type == "SUN": o.data.energy = 0
scene.render.resolution_x, scene.render.resolution_y = 1200, 700; cam = scene.camera; cam.data.sensor_fit = "VERTICAL"; cam.data.clip_start = 0.02; os.makedirs(out, exist_ok=True)
for v in views:
    q = v.split(); x, y, z, a, b, c, fov = map(float, q[1:]); p = Vector((x, z, y)); d = Vector((a, c, b)) - p
    cam.matrix_world = __import__("mathutils").Matrix.Translation(p) @ d.to_track_quat("-Z", "Y").to_matrix().to_4x4(); cam.data.angle = math.radians(fov)
    scene.render.filepath = os.path.join(out, q[0] + ".png"); bpy.ops.render.render(write_still=True)
