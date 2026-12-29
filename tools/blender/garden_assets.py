"""
Greenhouse art: the seed shop kiosk (for storage) and the three crops, plus their shop icons.

Exports to Assets/Resources/Garden: SeedKiosk.fbx, ToolShed.fbx, Lettuce.fbx, Tomato.fbx, Watermelon.fbx,
<Crop>Item.fbx (held in the hand) and Icons/<id>.png. Crops stand on their origin (the soil
surface) with three stage children (Bud, Unripe, Ripe) the game switches between. Every material is named
"<kind> #RRGGBB" (kind: Mat, Glow or Metal) and the game builds its own URP material from that.

Run inside Blender: exec(open(".../garden_assets.py").read()); build_all()
"""
import bpy, bmesh, math, os
from mathutils import Vector, Matrix

ROOT = "/Users/andrewhuangjin/Documents/code/nasa"
OUT = ROOT + "/My project/Assets/Resources/Garden"


def wipe():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
    for blk in (bpy.data.meshes, bpy.data.materials, bpy.data.curves, bpy.data.lights, bpy.data.cameras):
        for b in list(blk): blk.remove(b)


def mat(kind, hexrgb, rough=0.6):
    name = "%s #%s" % (kind, hexrgb)
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    c = [int(hexrgb[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    b.inputs["Base Color"].default_value = (*lin, 1)
    b.inputs["Roughness"].default_value = rough
    if kind == "Metal": b.inputs["Metallic"].default_value = 0.8
    if kind == "Glow":
        b.inputs["Emission Color"].default_value = (*lin, 1); b.inputs["Emission Strength"].default_value = 6
    return m


def obj(name, bm, m, parent=None, smooth=True):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(m)
    if smooth:
        for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    if parent: o.parent = parent
    return o


def empty(name, parent=None):
    o = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(o)
    if parent: o.parent = parent
    return o


def ellipsoid(r, loc, rot=(0, 0, 0), seg=16):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(6, seg // 2), radius=1)
    bmesh.ops.scale(bm, vec=Vector(r), verts=bm.verts)
    bmesh.ops.rotate(bm, matrix=Matrix.Rotation(rot[0], 3, "X") @ Matrix.Rotation(rot[1], 3, "Y") @ Matrix.Rotation(rot[2], 3, "Z"), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector(loc), verts=bm.verts)
    return bm


def rbox(size, loc, bevel=0.02):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if bevel: bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, min(size) * 0.45), segments=2, affect="EDGES", profile=0.5)
    bmesh.ops.translate(bm, vec=Vector(loc), verts=bm.verts)
    return bm


def cyl(r, h, loc, seg=12, rot=None):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=h)
    if rot: bmesh.ops.rotate(bm, matrix=rot, verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector(loc), verts=bm.verts)
    return bm


def leaf(length, width, loc, yaw, tilt):
    """A cupped leaf: a flattened, bent ellipsoid pointing outwards at yaw, tilted up by tilt."""
    bm = ellipsoid((length / 2, width / 2, 0.018), (length / 2, 0, 0), seg=12)
    for v in bm.verts:   # cup it upward along its length
        v.co.z += 0.35 * (v.co.x / length) ** 2 * length
    bmesh.ops.rotate(bm, matrix=Matrix.Rotation(-tilt, 3, "Y"), verts=bm.verts)
    bmesh.ops.rotate(bm, matrix=Matrix.Rotation(yaw, 3, "Z"), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector(loc), verts=bm.verts)
    return bm


# ------------------------------------------------------------------ crops
# Each crop has three stage children, shown one at a time by the game: "Bud" (a sprout), "Unripe"
# (the plant with green or small fruit) and "Ripe" (full grown, ready to pick). "<Crop>Item" is the
# picked crop held in the hand.
STEM = "6FA048"

def sprout(parent, leaf_hex, n, size, height):
    """Bud stage: a short stem with a few small leaves opening at its top."""
    obj("Stem", cyl(0.008, height, (0, 0, height / 2)), mat("Mat", STEM), parent)
    for i in range(n):
        obj("Leaf", leaf(size, size * 0.7, (0, 0, height), 2 * math.pi * i / n + 0.3, 0.55), mat("Mat", leaf_hex), parent)


def rosette(parent, rings, light, mid, heart):
    for ring, (n, ln, tilt, h) in enumerate(rings):
        for i in range(n):
            a = 2 * math.pi * i / n + ring * 0.4
            obj("Leaf", leaf(ln, ln * 0.75, (0, 0, h), a, tilt), mat("Mat", mid if ring == 0 else light), parent)
    if heart: obj("Heart", ellipsoid((heart, heart, heart), (0, 0, 0.14)), mat("Mat", light), parent)


def lettuce():
    root = empty("Lettuce")
    sprout(empty("Bud", root), "9BD068", 4, 0.09, 0.05)
    rosette(empty("Unripe", root), ((7, 0.17, 0.45, 0.03), (5, 0.12, 0.85, 0.06)), "7DB552", "4F8E37", 0)
    rosette(empty("Ripe", root), ((9, 0.26, 0.35, 0.03), (7, 0.2, 0.75, 0.07), (5, 0.13, 1.1, 0.12)), "9BD068", "5FA341", 0.07)
    return root


def tomato_plant(parent, fruit_hex, r):
    obj("Stake", cyl(0.012, 0.95, (0.12, 0, 0.475)), mat("Mat", "A8835A"), parent)
    obj("Stem", cyl(0.016, 0.82, (0, 0, 0.41)), mat("Mat", "4E7A33"), parent)
    for k in range(7):
        z = 0.15 + k * 0.1; a = k * 2.3
        obj("Leaf", leaf(0.2, 0.13, (0, 0, z), a, 0.25), mat("Mat", "3F8A3A"), parent)
        obj("Leaf", leaf(0.17, 0.11, (0, 0, z + 0.04), a + math.pi, 0.35), mat("Mat", "3F8A3A"), parent)
    for (x, y, z) in ((0.09, 0.05, 0.42), (-0.08, 0.07, 0.55), (0.07, -0.08, 0.66), (-0.06, -0.05, 0.32), (0.04, 0.09, 0.75)):
        obj("Tomato", ellipsoid((r, r, r * 0.87), (x, y, z)), mat("Mat", fruit_hex), parent)
        obj("Calyx", ellipsoid((0.025, 0.025, 0.008), (x, y, z + r * 0.85), seg=8), mat("Mat", "4E7A33"), parent)


def tomato():
    root = empty("Tomato")
    sprout(empty("Bud", root), "3F8A3A", 4, 0.08, 0.15)
    tomato_plant(empty("Unripe", root), "7FB24A", 0.038)
    tomato_plant(empty("Ripe", root), "E0362A", 0.055)
    return root


def melon(parent, size, centre, striped):
    bm = ellipsoid(size, centre, seg=32)
    me = bpy.data.meshes.new("Melon"); bm.to_mesh(me); bm.free()
    me.materials.append(mat("Mat", "2E6B2A" if striped else "A6CF7A")); me.materials.append(mat("Mat", "8CC266"))
    for p in me.polygons:
        ang = math.atan2(p.center.z - centre[2], p.center.y - centre[1])
        p.material_index = 1 if striped and int((ang + math.pi) / (2 * math.pi) * 16) % 2 else 0
        p.use_smooth = True
    o = bpy.data.objects.new("Melon", me); bpy.context.scene.collection.objects.link(o); o.parent = parent
    return o


def melon_vine(parent, n, size):
    for i in range(n):
        a = 2 * math.pi * i / n
        obj("Leaf", leaf(size, size * 0.83, (0.1 * math.cos(a), 0.1 * math.sin(a), 0.02), a, 0.15), mat("Mat", "3E8C3A"), parent)
    obj("Vine", cyl(0.012, 0.5, (0, 0, 0.02), rot=Matrix.Rotation(math.pi / 2, 3, "Y")), mat("Mat", "4E7A33"), parent)


def watermelon():
    root = empty("Watermelon")
    sprout(empty("Bud", root), "3E8C3A", 3, 0.1, 0.04)
    unripe = empty("Unripe", root)
    melon_vine(unripe, 6, 0.2)
    melon(unripe, (0.12, 0.08, 0.075), (0, -0.12, 0.08), False)
    obj("Flower", ellipsoid((0.03, 0.03, 0.012), (0.14, 0.08, 0.06), seg=8), mat("Mat", "F2D14B"), unripe)
    ripe = empty("Ripe", root)
    melon_vine(ripe, 8, 0.24)
    melon(ripe, (0.26, 0.17, 0.16), (0, -0.12, 0.15), True)
    obj("Stalk", cyl(0.01, 0.06, (0.27, -0.12, 0.17), rot=Matrix.Rotation(math.pi / 2, 3, "Y")), mat("Mat", "4E7A33"), ripe)
    return root


def crop_items():
    """The picked crops, held in the hand (origin at their middle)."""
    lettuce_item = empty("LettuceItem")
    for i in range(7):
        a = 2 * math.pi * i / 7
        obj("Leaf", leaf(0.09, 0.08, (0, 0, -0.03), a, 0.9), mat("Mat", "7DB552"), lettuce_item)
    obj("Heart", ellipsoid((0.065, 0.065, 0.06), (0, 0, 0.0)), mat("Mat", "9BD068"), lettuce_item)
    tomato_item = empty("TomatoItem")
    obj("Tomato", ellipsoid((0.045, 0.045, 0.04), (0, 0, 0)), mat("Mat", "E0362A"), tomato_item)
    obj("Calyx", ellipsoid((0.022, 0.022, 0.007), (0, 0, 0.038), seg=8), mat("Mat", "4E7A33"), tomato_item)
    melon_item = empty("WatermelonItem")
    melon(melon_item, (0.15, 0.1, 0.095), (0, 0, 0), True)
    return {"LettuceItem": lettuce_item, "TomatoItem": tomato_item, "WatermelonItem": melon_item}


# ------------------------------------------------------------------ kiosk
def kiosk():
    """Seed shop kiosk, 1.8 m wide, facing -Y (its customer side), origin on the floor at its centre."""
    root = empty("SeedKiosk")
    WHITE, GUN, PANEL = mat("Mat", "E4E1DA", 0.5), mat("Metal", "3A3D44", 0.35), mat("Mat", "2A2D34", 0.4)
    CYAN, AMBER, SCREEN = mat("Glow", "3FE0FF"), mat("Glow", "FFB547"), mat("Glow", "0F4C5C")
    obj("Counter", rbox((1.8, 0.7, 1.0), (0, 0, 0.5), 0.04), WHITE, root)
    obj("Counter top", rbox((1.9, 0.78, 0.06), (0, -0.02, 1.03), 0.02), GUN, root)
    obj("Kick", rbox((1.82, 0.72, 0.1), (0, 0, 0.05), 0.01), GUN, root)
    obj("Front stripe", rbox((1.7, 0.01, 0.03), (0, -0.355, 0.82), 0), CYAN, root)
    obj("Front stripe", rbox((1.7, 0.01, 0.02), (0, -0.355, 0.2), 0), AMBER, root)
    obj("Back panel", rbox((1.8, 0.14, 2.3), (0, 0.32, 1.15), 0.03), WHITE, root)
    obj("Display", rbox((1.5, 0.02, 0.9), (0, 0.245, 1.55), 0.01), PANEL, root)
    # seed packets on the display: three columns, one per crop colour
    for c, col in enumerate(("7CC456", "E0362A", "2E6B2A")):
        for r in range(3):
            x, z = -0.5 + c * 0.5, 1.25 + r * 0.27
            obj("Packet", rbox((0.16, 0.02, 0.22), (x - 0.09, 0.23, z), 0.01), mat("Mat", col), root)
            obj("Packet", rbox((0.16, 0.02, 0.22), (x + 0.09, 0.23, z), 0.01), mat("Mat", col), root)
    # angled till screen on the counter
    scr = rbox((0.5, 0.04, 0.32), (0, 0, 0), 0.01)
    bmesh.ops.rotate(scr, matrix=Matrix.Rotation(math.radians(-25), 3, "X"), verts=scr.verts)
    bmesh.ops.translate(scr, vec=Vector((0.45, 0.05, 1.25)), verts=scr.verts)
    obj("Till", scr, GUN, root)
    glass = rbox((0.44, 0.01, 0.26), (0, 0, 0), 0)
    bmesh.ops.rotate(glass, matrix=Matrix.Rotation(math.radians(-25), 3, "X"), verts=glass.verts)
    bmesh.ops.translate(glass, vec=Vector((0.45, 0.025, 1.25)), verts=glass.verts)
    obj("Till screen", glass, SCREEN, root)
    # produce crates on the counter
    for x, col in ((-0.6, "9BD068"), (-0.25, "E0362A")):
        obj("Crate", rbox((0.3, 0.3, 0.12), (x, -0.05, 1.12), 0.01), mat("Mat", "A8835A"), root)
        for k in range(4):
            obj("Produce", ellipsoid((0.055, 0.055, 0.05), (x - 0.07 + (k % 2) * 0.14, -0.12 + (k // 2) * 0.14, 1.2)), mat("Mat", col), root)
    # canopy with neon edge and sign
    obj("Post", rbox((0.08, 0.08, 2.5), (-0.88, -0.3, 1.25), 0.01), GUN, root)
    obj("Post", rbox((0.08, 0.08, 2.5), (0.88, -0.3, 1.25), 0.01), GUN, root)
    obj("Canopy", rbox((2.0, 0.95, 0.08), (0, -0.08, 2.52), 0.02), WHITE, root)
    for y in (-0.555, 0.395):
        obj("Canopy light", rbox((2.0, 0.02, 0.025), (0, y, 2.5), 0), CYAN, root)
    for x in (-1.0, 1.0):
        obj("Canopy light", rbox((0.02, 0.95, 0.025), (x, -0.08, 2.5), 0), CYAN, root)
    obj("Sign plate", rbox((1.1, 0.06, 0.3), (0, -0.56, 2.25), 0.02), PANEL, root)
    bpy.ops.object.text_add(location=(0, -0.595, 2.25)); t = bpy.context.object
    t.data.body = "SEEDS"; t.data.align_x = "CENTER"; t.data.align_y = "CENTER"; t.data.size = 0.2; t.data.extrude = 0.005
    t.rotation_euler = (math.radians(90), 0, 0); t.data.materials.append(AMBER); t.parent = root
    bpy.ops.object.select_all(action="DESELECT"); t.select_set(True); bpy.context.view_layer.objects.active = t
    bpy.ops.object.convert(target="MESH")
    return root


# ------------------------------------------------------------------ tool shed
def toolshed():
    """Tool shed for the greenhouse's far end: three labelled bays (sprayer, shovel hanging
    on two wall hooks in the middle, lamp), 3 m wide, facing -Y, origin on the floor."""
    root = empty("ToolShed")
    WHITE, GUN, PANEL = mat("Mat", "E4E1DA", 0.5), mat("Metal", "3A3D44", 0.35), mat("Mat", "2A2D34", 0.6)
    CYAN, AMBER = mat("Glow", "3FE0FF"), mat("Glow", "FFB547")
    # Dark slate bay backs, so the shed stands out from the pale greenhouse wall; a warm light strip
    # lights each bay from the top so the tools still read.
    obj("Pegboard", rbox((3.0, 0.06, 2.0), (0, 0.27, 1.3), 0.02), mat("Mat", "3E434C", 0.7), root)
    for x in (-1.0, 0.0, 1.0):
        obj("Bay light", rbox((0.84, 0.04, 0.025), (x, 0.2, 1.93), 0), mat("Glow", "FFE9CF"), root)
    obj("Frame", rbox((3.1, 0.12, 0.08), (0, 0.25, 2.32), 0.01), GUN, root)
    for x in (-1.52, -0.5, 0.5, 1.52):        # bay dividers
        obj("Divider", rbox((0.06, 0.5, 2.1), (x, 0.05, 1.25), 0.01), GUN, root)
    # One white cabinet per bay: shelf height for the sprayer and lamp, a low platform under the
    # hanging shovel (its blade clears it).
    for x, h in ((-1.0, 0.9), (0.0, 0.4), (1.0, 0.9)):
        obj("Cabinet", rbox((0.96, 0.5, h), (x, 0.03, h / 2), 0.03), WHITE, root)
        obj("Shelf", rbox((1.0, 0.56, 0.05), (x, 0.03, h + 0.025), 0.01), GUN, root)
        obj("Shelf light", rbox((0.92, 0.015, 0.02), (x, -0.255, h - 0.02), 0), CYAN, root)
    for x in (-0.12, 0.12):                   # two pegs the shovel hangs on, below its handle
        obj("Hook", cyl(0.012, 0.12, (x, 0.18, 1.62), rot=Matrix.Rotation(math.pi / 2, 3, "X")), GUN, root)
    obj("Awning", rbox((3.2, 0.75, 0.06), (0, -0.07, 2.42), 0.02), WHITE, root)
    obj("Awning light", rbox((3.2, 0.02, 0.025), (0, -0.445, 2.4), 0), CYAN, root)
    for x, label in ((-1.0, "SPRAYER"), (0.0, "SHOVEL"), (1.0, "LAMP")):
        obj("Bay plate", rbox((0.84, 0.03, 0.2), (x, 0.22, 2.08), 0.01), GUN, root)
        bpy.ops.object.text_add(location=(x, 0.2, 2.08)); t = bpy.context.object
        t.data.body = label; t.data.align_x = "CENTER"; t.data.align_y = "CENTER"; t.data.size = 0.11; t.data.extrude = 0.003
        t.rotation_euler = (math.radians(90), 0, 0); t.data.materials.append(AMBER); t.parent = root
        bpy.ops.object.select_all(action="DESELECT"); t.select_set(True); bpy.context.view_layer.objects.active = t
        bpy.ops.object.convert(target="MESH")
        if x != 0.0:   # shelf bays: an amber line where the tool sits
            obj("Bay outline", rbox((0.7, 0.01, 0.015), (x, 0.235, 1.0), 0), AMBER, root)
    return root


# ------------------------------------------------------------------ water pump
def water_pump():
    """The water station: a pump drawing melt water up from the ice below into a clear tank, with a
    tap where you fill up. 2.2 m wide, facing -Y, origin on the floor."""
    root = empty("WaterPump")
    GUN, WHITE, DARK = mat("Metal", "3A3D44", 0.35), mat("Mat", "E4E1DA", 0.5), mat("Mat", "2A2D34", 0.6)
    WATER, CYAN, AMBER = mat("Glow", "2E8FD6"), mat("Glow", "3FE0FF"), mat("Glow", "FFB547")
    obj("Base", rbox((2.2, 1.0, 0.15), (0, 0, 0.075), 0.02), GUN, root)
    obj("Wellhead", cyl(0.32, 0.5, (-0.65, 0.05, 0.4), seg=24), GUN, root)          # pipe down to the ice
    obj("Wellhead ring", cyl(0.36, 0.06, (-0.65, 0.05, 0.6), seg=24), AMBER, root)
    obj("Pump body", rbox((0.6, 0.6, 0.9), (-0.65, 0.05, 1.1), 0.04), WHITE, root)
    obj("Motor", cyl(0.2, 0.5, (-0.65, -0.2, 1.3), seg=20, rot=Matrix.Rotation(math.pi / 2, 3, "X")), DARK, root)
    obj("Pump light", rbox((0.5, 0.01, 0.04), (-0.65, -0.255, 0.8), 0), CYAN, root)
    obj("Riser", cyl(0.06, 1.2, (-0.25, 0.25, 1.6), seg=12, rot=Matrix.Rotation(math.pi / 2, 3, "Y")), GUN, root)
    obj("Tank", cyl(0.42, 1.6, (0.55, 0.1, 1.0), seg=32), WATER, root)            # the water itself, lit blue
    for z in (0.6, 1.0, 1.4):
        obj("Tank band", cyl(0.44, 0.05, (0.55, 0.1, z), seg=32), GUN, root)
    obj("Tank cap", cyl(0.45, 0.08, (0.55, 0.1, 1.84), seg=32), GUN, root)
    obj("Tank foot", cyl(0.45, 0.08, (0.55, 0.1, 0.2), seg=32), GUN, root)
    obj("Tap", rbox((0.14, 0.24, 0.1), (0.55, -0.4, 1.0), 0.02), GUN, root)
    obj("Tap spout", cyl(0.03, 0.12, (0.55, -0.5, 0.92), seg=10), GUN, root)
    obj("Drip tray", rbox((0.4, 0.3, 0.04), (0.55, -0.5, 0.45), 0.01), DARK, root)
    obj("Sign plate", rbox((1.0, 0.06, 0.28), (0, 0.42, 1.98), 0.02), DARK, root)   # low enough to clear the vault at 1.3x
    obj("Sign post", rbox((0.06, 0.06, 1.95), (-0.5, 0.42, 0.98), 0.01), GUN, root)
    obj("Sign post", rbox((0.06, 0.06, 1.95), (0.5, 0.42, 0.98), 0.01), GUN, root)
    bpy.ops.object.text_add(location=(0, 0.385, 1.98)); t = bpy.context.object
    t.data.body = "WATER"; t.data.align_x = "CENTER"; t.data.align_y = "CENTER"; t.data.size = 0.18; t.data.extrude = 0.004
    t.rotation_euler = (math.radians(90), 0, 0); t.data.materials.append(CYAN); t.parent = root
    bpy.ops.object.select_all(action="DESELECT"); t.select_set(True); bpy.context.view_layer.objects.active = t
    bpy.ops.object.convert(target="MESH")
    return root


def label(text, loc, size, m, parent, yaw=0.0):
    bpy.ops.object.text_add(location=loc); t = bpy.context.object
    t.data.body = text; t.data.align_x = "CENTER"; t.data.align_y = "CENTER"; t.data.size = size; t.data.extrude = 0.004
    t.rotation_euler = (math.radians(90), 0, yaw); t.data.materials.append(m); t.parent = parent
    bpy.ops.object.select_all(action="DESELECT"); t.select_set(True); bpy.context.view_layer.objects.active = t
    bpy.ops.object.convert(target="MESH")
    return t


def resources_decor():
    """Dressing for the resources wing around the (enlarged) seed kiosk and water pump: water reserve
    tanks piped from the pump, a sleep pod (the bunk), a supply rack, crate stacks, a work console under
    the far window and floor markings. Origin = the room's floor centre; X along the room (+X toward the
    hub door), Y across it, walls at about Y = +-3.95, far wall at X = -4.25."""
    import random
    rnd = random.Random(5)
    root = empty("ResourcesDecor")
    GUN, WHITE, DARK = mat("Metal", "3A3D44", 0.35), mat("Mat", "E4E1DA", 0.5), mat("Mat", "2A2D34", 0.6)
    WOOD, SACK, STEEL = mat("Mat", "A8835A"), mat("Mat", "8A6F4E", 0.9), mat("Metal", "8E949C", 0.3)
    WATER, CYAN, AMBER, SCREEN = mat("Glow", "2E8FD6"), mat("Glow", "3FE0FF"), mat("Glow", "FFB547"), mat("Glow", "0F4C5C")
    HAZ, RED = mat("Mat", "E2A21B", 0.5), mat("Mat", "B23A3A", 0.5)
    # Water reserve: two tall tanks in the south-west corner, piped from the pump along the wall.
    for k, x in enumerate((-3.55, -2.6)):
        y = -3.35
        obj("Reserve tank", cyl(0.42, 2.3, (x, y, 1.2), seg=32), WHITE, root)
        obj("Reserve level", rbox((0.06, 0.02, 1.5 - 0.35 * k), (x, y + 0.42, 0.35 + (1.5 - 0.35 * k) / 2), 0), WATER, root)
        for z in (0.1, 2.35):
            obj("Reserve band", cyl(0.44, 0.08, (x, y, z), seg=32), GUN, root)
    obj("Reserve pipe", cyl(0.06, 3.4, (-2.0, -3.75, 2.15), seg=12, rot=Matrix.Rotation(math.pi / 2, 3, "Y")), STEEL, root)
    obj("Reserve pipe light", rbox((3.4, 0.01, 0.02), (-2.0, -3.68, 2.05), 0), CYAN, root)
    label("WATER RESERVE", (-3.07, -2.92, 2.62), 0.16, CYAN, root, yaw=math.pi)   # faces into the room
    # Crew quarters (the bed) in the north-west corner: a capsule bunk open to the room, with a made
    # bed, a warm reading strip, a wall screen, a half-drawn curtain and a step.
    cx, cy = -3.05, 3.35
    BLANKET, SHEET, CLOTH = mat("Mat", "2F4B6B", 0.9), mat("Mat", "C9CED6", 0.9), mat("Mat", "596B7A", 0.9)
    WARM = mat("Glow", "FFE2B8")
    obj("Pod plinth", rbox((2.3, 1.1, 0.32), (cx, cy, 0.16), 0.03), GUN, root)
    obj("Pod back", rbox((2.3, 0.08, 1.3), (cx, cy + 0.51, 0.97), 0.03), WHITE, root)
    obj("Pod roof", rbox((2.4, 1.16, 0.1), (cx, cy - 0.01, 1.62), 0.05), WHITE, root)
    for sx in (-1, 1):
        obj("Pod end", rbox((0.1, 1.16, 1.36), (cx + sx * 1.15, cy - 0.01, 0.98), 0.04), WHITE, root)
    obj("Pod lip", rbox((2.4, 0.05, 0.06), (cx, cy - 0.6, 1.55), 0.01), GUN, root)
    obj("Pod sill light", rbox((2.2, 0.02, 0.025), (cx, cy - 0.56, 0.31), 0), AMBER, root)
    obj("Mattress", rbox((2.16, 0.98, 0.18), (cx, cy - 0.02, 0.41), 0.06), SHEET, root)
    obj("Blanket", rbox((1.45, 1.0, 0.06), (cx + 0.33, cy - 0.02, 0.52), 0.03), BLANKET, root)
    obj("Blanket fold", rbox((0.16, 1.0, 0.07), (cx - 0.36, cy - 0.02, 0.54), 0.03), SHEET, root)
    obj("Pillow", rbox((0.42, 0.72, 0.12), (cx - 0.76, cy + 0.05, 0.56), 0.05), WHITE, root)
    obj("Reading strip", rbox((1.9, 0.12, 0.02), (cx, cy + 0.1, 1.56), 0), WARM, root)
    obj("Pod screen", rbox((0.42, 0.02, 0.26), (cx - 0.55, cy + 0.46, 1.0), 0.01), SCREEN, root)
    obj("Pod screen line", rbox((0.3, 0.01, 0.02), (cx - 0.55, cy + 0.448, 0.93), 0), CYAN, root)
    for k in range(4):   # a half-drawn curtain gathered at the foot end
        obj("Curtain", rbox((0.1, 0.04, 1.12), (cx + 0.75 + k * 0.095, cy - 0.53 + (k % 2) * 0.04, 0.95), 0.02), CLOTH, root)
    obj("Curtain rail", rbox((2.2, 0.03, 0.03), (cx, cy - 0.55, 1.52), 0), GUN, root)
    obj("Pod step", rbox((0.7, 0.3, 0.12), (cx - 0.3, cy - 0.72, 0.06), 0.02), GUN, root)
    label("CREW-01", (cx, cy - 0.635, 1.55), 0.09, CYAN, root)
    label("REST", (cx - 0.3, cy - 0.875, 0.06), 0.07, AMBER, root)
    # Supply rack against the south wall, east of the pump: three shelves of crates, sacks and canisters.
    for x in (1.1, 3.6):
        obj("Rack post", rbox((0.05, 0.05, 2.2), (x, -3.85, 1.1), 0.01), GUN, root)
        obj("Rack post", rbox((0.05, 0.05, 2.2), (x, -3.25, 1.1), 0.01), GUN, root)
    for z in (0.15, 0.85, 1.55):
        obj("Rack shelf", rbox((2.55, 0.65, 0.04), (2.35, -3.55, z), 0.01), GUN, root)
        x = 1.3
        while x < 3.4:
            kind = rnd.random()
            if kind < 0.4:
                obj("Crate", rbox((0.42, 0.45, 0.32), (x + 0.21, -3.55, z + 0.18), 0.02), WOOD, root); x += 0.5
            elif kind < 0.7:
                obj("Seed sack", ellipsoid((0.22, 0.2, 0.17), (x + 0.22, -3.55, z + 0.18)), SACK, root); x += 0.48
            else:
                for j in range(2):
                    obj("Canister", cyl(0.09, 0.34, (x + 0.1 + j * 0.2, -3.5, z + 0.19), seg=14), WHITE if j else STEEL, root)
                    obj("Canister cap", cyl(0.095, 0.04, (x + 0.1 + j * 0.2, -3.5, z + 0.37), seg=14), AMBER if j else CYAN, root)
                x += 0.45
    # Crate stacks by the hub door and under the kiosk's flank.
    for (x, y, n) in ((3.55, 3.25, 3), (2.95, 3.35, 2), (-1.0, 3.4, 2)):
        for j in range(n):
            obj("Crate", rbox((0.55, 0.55, 0.42), (x, y, 0.21 + j * 0.43), 0.02), WOOD if j % 2 == 0 else GUN, root)
            obj("Crate stripe", rbox((0.56, 0.56, 0.05), (x, y, 0.3 + j * 0.43), 0.0), HAZ, root)
    # Work console under the far window: a floating desk on a gunmetal pedestal with a lit front edge,
    # a wrap-around set of three thin screens (the middle one shows the water reserves as bars), a lit
    # keyboard, a holo puck and a swivel chair. The operator sits at +X, facing the window (-X).
    DX = -3.75
    KEY, DIM, GLASS = mat("Glow", "1E7F8F"), mat("Glow", "0B2E36"), mat("Mat", "0E1A20", 0.1)
    obj("Console pedestal", rbox((0.36, 1.2, 0.74), (DX - 0.08, 0, 0.37), 0.04), GUN, root)
    obj("Console foot", rbox((0.6, 1.5, 0.06), (DX - 0.05, 0, 0.03), 0.02), GUN, root)
    obj("Console top", rbox((0.82, 1.9, 0.07), (DX, 0, 0.78), 0.03), WHITE, root)
    obj("Console edge light", rbox((0.02, 1.84, 0.02), (DX + 0.415, 0, 0.755), 0), CYAN, root)
    obj("Console under light", rbox((0.6, 1.7, 0.01), (DX - 0.02, 0, 0.74), 0), DIM, root)
    def screen(name, w, h, centre, yaw, tilt=-12):
        rot = Matrix.Rotation(math.radians(yaw), 3, "Z") @ Matrix.Rotation(math.radians(tilt), 3, "Y")
        for part, size, m, off in (("bezel", (0.03, w, h), GUN, 0.0), ("glass", (0.01, w - 0.05, h - 0.05), GLASS, 0.017)):
            bm = rbox(size, (off, 0, 0), 0.01)
            bmesh.ops.rotate(bm, matrix=rot, verts=bm.verts); bmesh.ops.translate(bm, vec=Vector(centre), verts=bm.verts)
            obj(name + " " + part, bm, m, root, smooth=False)
        return rot
    mid = (DX - 0.28, 0, 1.18)
    rot = screen("Main screen", 0.9, 0.5, mid, 0)
    def on_screen(name, size, uv, m, r=None, c=None):   # a glowing mark on a screen at (across, up) from its centre
        bm = rbox((0.006,) + size, (0.024, uv[0], uv[1]), 0)
        bmesh.ops.rotate(bm, matrix=r or rot, verts=bm.verts); bmesh.ops.translate(bm, vec=Vector(c or mid), verts=bm.verts)
        obj(name, bm, m, root, smooth=False)
    on_screen("Screen header", (0.7, 0.012), (0, 0.18), CYAN)
    for k, h in enumerate((0.22, 0.15, 0.27, 0.1)):   # reserve levels as bars
        on_screen("Screen bar", (0.09, h), (-0.24 + k * 0.16, -0.18 + h / 2), WATER if k != 3 else AMBER)
    for k in range(3):
        on_screen("Screen line", (0.16 - k * 0.04, 0.008), (0.3, 0.1 - k * 0.04), KEY)
    for sx in (-1, 1):
        c = (DX - 0.18, sx * 0.68, 1.14)
        r = screen("Side screen", 0.5, 0.4, c, sx * -28)
        on_screen("Side header", (0.36, 0.01), (0, 0.13), CYAN, r, c)
        for k in range(4):
            on_screen("Side line", (0.3 - (k % 2) * 0.1, 0.008), (-0.03 - (k % 2) * 0.05, 0.06 - k * 0.05), KEY, r, c)
        on_screen("Side dot", (0.05, 0.05), (0.14, -0.1), AMBER if sx > 0 else CYAN, r, c)
    obj("Screen stand", rbox((0.05, 0.12, 0.32), (DX - 0.33, 0, 0.94), 0.01), GUN, root)
    kb = rbox((0.22, 0.6, 0.02), (0, 0, 0), 0.008)
    bmesh.ops.rotate(kb, matrix=Matrix.Rotation(math.radians(6), 3, "Y"), verts=kb.verts)
    bmesh.ops.translate(kb, vec=Vector((DX + 0.2, 0, 0.83)), verts=kb.verts)
    obj("Keyboard", kb, GUN, root, smooth=False)
    for r in range(3):
        for c in range(10):
            obj("Key", rbox((0.04, 0.045, 0.006), (DX + 0.14 + r * 0.055, -0.25 + c * 0.055, 0.845 + r * 0.006), 0), KEY, root, smooth=False)
    obj("Holo puck", cyl(0.07, 0.03, (DX + 0.2, 0.62, 0.83), seg=24), GUN, root)
    obj("Holo ring", cyl(0.06, 0.006, (DX + 0.2, 0.62, 0.848), seg=24), CYAN, root)
    obj("Holo ring", cyl(0.035, 0.004, (DX + 0.2, 0.62, 0.98), seg=24), CYAN, root)
    # Swivel chair: star base, gas column, seat, curved back.
    CX, CY = -2.95, 0.15
    for k in range(5):
        a_ = k * 2 * math.pi / 5
        leg = rbox((0.3, 0.05, 0.04), (0.15, 0, 0), 0.015)
        bmesh.ops.rotate(leg, matrix=Matrix.Rotation(a_, 3, "Z"), verts=leg.verts)
        bmesh.ops.translate(leg, vec=Vector((CX, CY, 0.06)), verts=leg.verts)
        obj("Chair leg", leg, GUN, root, smooth=False)
        obj("Chair wheel", ellipsoid((0.03,) * 3, (CX + 0.29 * math.cos(a_), CY + 0.29 * math.sin(a_), 0.03), seg=8), DARK, root)
    obj("Chair column", cyl(0.035, 0.38, (CX, CY, 0.27), seg=12), STEEL, root)
    obj("Chair seat", rbox((0.48, 0.48, 0.09), (CX, CY, 0.49), 0.04), WHITE, root)
    obj("Chair cushion", rbox((0.42, 0.42, 0.04), (CX, CY, 0.55), 0.02), mat("Mat", "2F4B6B", 0.9), root)
    back = rbox((0.07, 0.44, 0.52), (0, 0, 0), 0.04)
    bmesh.ops.rotate(back, matrix=Matrix.Rotation(math.radians(15), 3, "Y"), verts=back.verts)   # reclined: 105 degrees to the seat
    bmesh.ops.translate(back, vec=Vector((CX + 0.3, CY, 0.82)), verts=back.verts)
    obj("Chair back", back, WHITE, root)
    obj("Chair back light", rbox((0.01, 0.3, 0.02), (CX + 0.38, CY, 1.02), 0), CYAN, root)
    # Floor markings: an amber walkway from the hub door, a cyan pad at the pump, an amber pad at the kiosk.
    for y in (-1.15, 1.15):
        obj("Walkway line", rbox((7.6, 0.05, 0.006), (0.3, y, 0.003), 0), HAZ, root)
    for (cx, cy, w, d, m) in ((-0.75, -1.95, 2.6, 0.9, CYAN), (1.15, 2.05, 2.2, 0.8, AMBER)):
        for (dx, dy, sx, sy) in ((0, -d / 2, w, 0.06), (0, d / 2, w, 0.06), (-w / 2, 0, 0.06, d), (w / 2, 0, 0.06, d)):
            obj("Floor pad", rbox((sx, sy, 0.006), (cx + dx, cy + dy, 0.004), 0), m, root)
    for k in range(5):   # hazard chevrons on the floor by the reserve tanks
        obj("Hazard", rbox((0.3, 0.08, 0.006), (-3.6 + k * 0.32, -2.65, 0.004), 0), HAZ, root)
    return root


def mars_rocks():
    """Five Mars rocks for the terrain scatter (MarsRockBuilder copies their shapes): faceted, wind-cut
    basalt in rust and dark tones, flat-bottomed so they sit in the dust. Each is a child, about 1 m across,
    origin at its base: Rock boulder, Rock slab, Rock ventifact, Rock pile, Rock pebble."""
    import random
    from mathutils import noise
    rnd = random.Random(4)
    root = empty("MarsRocks")
    RUST, DARK, DUST = mat("Mat", "8A4A36", 0.95), mat("Mat", "5A3226", 0.95), mat("Mat", "B5765A", 0.95)
    def rock(name, scale, cuts, m, seed, x):
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.5)
        for v in bm.verts:   # lumpy: low-frequency noise pushes the surface in and out
            v.co *= 1 + 0.35 * noise.noise(v.co * 2.6 + Vector((seed, seed * 0.7, 0)))
        for _ in range(cuts):   # wind- and frost-cut facets: slice off caps at random angles
            n = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.2, 1))).normalized()
            res = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=n * rnd.uniform(0.34, 0.46), plane_no=n, clear_outer=True)
            edges = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
            if edges: bmesh.ops.edgeloop_fill(bm, edges=edges)
        res = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, -0.18), plane_no=(0, 0, -1), clear_outer=True)
        edges = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
        if edges: bmesh.ops.edgeloop_fill(bm, edges=edges)
        bmesh.ops.translate(bm, vec=Vector((0, 0, 0.18)), verts=bm.verts)
        bmesh.ops.scale(bm, vec=Vector(scale), verts=bm.verts)
        o = obj(name, bm, m, root, smooth=False); o.location.x = x
        return o
    rock("Rock boulder", (1.0, 0.85, 0.8), 6, RUST, 1, 0)
    rock("Rock slab", (1.3, 0.9, 0.35), 4, DARK, 2, 1.6)
    rock("Rock ventifact", (0.7, 0.55, 1.1), 9, DARK, 3, 3.0)
    rock("Rock pile", (0.9, 0.9, 0.55), 5, RUST, 4, 4.3)
    rock("Rock pebble", (0.45, 0.4, 0.3), 3, DUST, 5, 5.3)
    return root


# ------------------------------------------------------------------ export and icons
def flatten(root):
    """Joins each child group's meshes into one mesh named after the group, directly under the root.
    The FBX exporter turns Z-up into Y-up only one level down, so deeper meshes came in on their side."""
    for group in [c for c in root.children if c.type == "EMPTY"]:
        meshes = [o for o in group.children_recursive if o.type == "MESH"]
        if not meshes: continue
        bpy.ops.object.select_all(action="DESELECT")
        for o in meshes: o.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        bpy.ops.object.join()
        joined = bpy.context.view_layer.objects.active
        mw = joined.matrix_world.copy(); joined.parent = root; joined.matrix_world = mw
        joined.name = joined.data.name = group.name.split(".")[0]
        for o in list(group.children_recursive): bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.objects.remove(group, do_unlink=True)


def join_all(root):
    """Joins every mesh under the root into one multi-material mesh (one renderer in the game, not hundreds)."""
    meshes = [o for o in root.children_recursive if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes: o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.join()
    j = bpy.context.view_layer.objects.active; j.name = j.data.name = root.name + " mesh"
    return j


def export(root, name):
    os.makedirs(OUT, exist_ok=True)
    flatten(root)
    bpy.ops.object.select_all(action="DESELECT")
    def walk(o):
        o.select_set(True)
        for c in o.children: walk(c)
    walk(root)
    bpy.context.view_layer.objects.active = root
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, object_types={"MESH", "EMPTY"},
                             
                             apply_scale_options="FBX_SCALE_UNITS", axis_forward="-Z", axis_up="Y",
                             bake_space_transform=True, mesh_smooth_type="FACE", add_leaf_bones=False)


def icon(root, path, size=256):
    """Renders the crop alone, three-quarter view, on a transparent background."""
    sc = bpy.context.scene
    def under(o):
        while o is not None:
            if o == root: return True
            o = o.parent
        return False
    for o in bpy.data.objects:
        o.hide_render = not (under(o) or o.type in ("LIGHT", "CAMERA"))
    pts = [o.matrix_world @ Vector(c) for o in bpy.data.objects if not o.hide_render and o.type == "MESH" for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    c, r = (lo + hi) / 2, (hi - lo).length / 2
    cam = bpy.data.objects.get("Icon camera") or bpy.data.objects.new("Icon camera", bpy.data.cameras.new("Icon camera"))
    if cam.name not in sc.collection.objects: sc.collection.objects.link(cam)
    cam.data.type = "ORTHO"; cam.data.ortho_scale = r * 2.15
    d = Vector((0.9, -1.4, 0.95)).normalized()
    cam.location = c + d * (r * 4); cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    for n, e, rot in (("Key", 4.0, (50, 0, 30)), ("Fill", 1.5, (60, 0, -120))):
        l = bpy.data.objects.get(n) or bpy.data.objects.new(n, bpy.data.lights.new(n, "SUN"))
        if l.name not in sc.collection.objects: sc.collection.objects.link(l)
        l.data.energy = e; l.rotation_euler = [math.radians(a) for a in rot]
    sc.camera = cam
    sc.render.film_transparent = True
    sc.render.resolution_x = sc.render.resolution_y = size
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    for o in bpy.data.objects: o.hide_render = False


def build_all():
    wipe()
    os.makedirs(OUT + "/Icons", exist_ok=True)
    crops = {"lettuce": lettuce(), "tomato": tomato(), "watermelon": watermelon()}
    for i, (cid, root) in enumerate(crops.items()):
        root.location.x = i * 1.2
    bpy.context.view_layer.update()
    for cid, root in crops.items():
        icon(next(c for c in root.children if c.name.startswith("Ripe")), OUT + "/Icons/" + cid + ".png")
    for cid, root in crops.items():
        x = root.location.x; root.location.x = 0; bpy.context.view_layer.update()
        export(root, cid.capitalize())
        root.location.x = x
    for name, item in crop_items().items():
        item.location.x = 6; bpy.context.view_layer.update()
        item.location.x = 0; bpy.context.view_layer.update()
        export(item, name)
        item.location.x = 6 + len(name) * 0.1
    for name, fn, x in (("WaterPump", water_pump, 16),):
        piece = fn(); bpy.context.view_layer.update()
        export(piece, name)
        piece.location.x = x
    for name, fn in (("ResourcesDecor", resources_decor),):
        piece = fn(); join_all(piece); bpy.context.view_layer.update()
        export(piece, name)
        piece.location.x = -8
    shed = toolshed(); bpy.context.view_layer.update()
    export(shed, "ToolShed")
    shed.location.x = 3.5
    k = kiosk(); k.location.x = -2.5
    bpy.context.view_layer.update()
    k.location.x = 0; bpy.context.view_layer.update()
    export(k, "SeedKiosk")
    k.location.x = -2.5
    return sorted(os.listdir(OUT))
