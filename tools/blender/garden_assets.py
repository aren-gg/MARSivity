"""
Greenhouse and seed shop art. Exports to Assets/Resources/Garden: the seed shop (SeedKiosk), the resources wing's
furniture (ResourcesDecor), the planter beds (GardenBeds), a locked plot's lid (PlotLid), the tool shed, the water pump,
the hand tools (Tools/<id>), the crops and soil (garden_plants.py), and the crop and tool icons.

Hard surfaces are made mid-poly: every edge has a real bevel, and normals are weighted by face area, so flat faces stay flat
and edges catch the light without baked normal maps. bake() then stores ambient occlusion (u) and edge sharpness (v) in the
texture coordinates; Mars/Surface shades corners and rubs paint off edges with them, exactly as on the outpost's own walls.

Every material is named "<kind> #RRGGBB" and the game builds its own from that (MarsWorldTasks.Named). Kinds: Mat (painted),
Metal, Steel (bare), Wood (grain along x), Stave (upright grain), Cloth, Rubber, Plastic, Clay, Glow, Glass, Soil. "Own <kind>" is for things that get carried:
their surface pattern sticks to them, not to the room.

Run:  blender -b --python tools/blender/garden_assets.py -- [names...]     (no names: everything)
"""
import bpy, bmesh, math, os, random, sys
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = "/Users/andrewhuangjin/Documents/code/nasa"
ASSETS = os.environ.get("MARS_ASSETS", ROOT + "/My project/Assets")      # set MARS_ASSETS to try things out elsewhere
OUT = ASSETS + "/Resources/Garden"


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
    if kind.endswith(("Metal", "Steel")): b.inputs["Metallic"].default_value = 0.8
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



# ------------------------------------------------------------------ more shapes
FONT = None
def text(body, loc, size, m, parent, rot=(90, 0, 0), depth=0.003, align="CENTER"):
    """Raised lettering in the game's own typeface; by default it stands facing -Y."""
    global FONT
    if FONT is None: FONT = bpy.data.fonts.load(ROOT + "/My project/Assets/Resources/Fonts/ChakraPetch-SemiBold.ttf")
    c = bpy.data.curves.new("Text", "FONT"); c.body = body; c.font = FONT; c.size = size; c.extrude = depth; c.align_x = align; c.align_y = "CENTER"; c.resolution_u = 3
    t = bpy.data.objects.new("Text", c); bpy.context.scene.collection.objects.link(t); bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(t, do_unlink=True)
    me.materials.clear(); me.materials.append(m); me.transform(Matrix.Translation(loc) @ (Matrix.Rotation(math.radians(rot[2]), 4, "Z") @ Matrix.Rotation(math.radians(rot[1]), 4, "Y") @ Matrix.Rotation(math.radians(rot[0]), 4, "X")))
    o = bpy.data.objects.new("Text", me); bpy.context.scene.collection.objects.link(o); o.parent = parent
    return o


def turned(bm, rot, about=(0, 0, 0)):
    """Turns a shape about a point: degrees round X, then Y, then Z."""
    m = Matrix.Rotation(math.radians(rot[2]), 3, "Z") @ Matrix.Rotation(math.radians(rot[1]), 3, "Y") @ Matrix.Rotation(math.radians(rot[0]), 3, "X")
    bmesh.ops.rotate(bm, cent=Vector(about), matrix=m, verts=bm.verts); return bm


def lathe(profile, loc=(0, 0, 0), seg=28, axis="Z"):
    """Turns a (radius, height) outline round an axis."""
    bm = bmesh.new(); rows = []
    for r, h in profile:
        rows.append([bm.verts.new((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), h)) for i in range(seg)] if r > 1e-5 else [bm.verts.new((0, 0, h))])
    for a, b in zip(rows, rows[1:]):
        for i in range(seg):
            k = (i + 1) % seg; f = [a[i % len(a)], a[k % len(a)], b[k % len(b)], b[i % len(b)]]; f = [v for n, v in enumerate(f) if v not in f[:n]]
            if len(f) > 2: bm.faces.new(f)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if axis != "Z": bmesh.ops.rotate(bm, matrix=Matrix.Rotation(math.pi / 2, 3, "Y" if axis == "X" else "X"), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector(loc), verts=bm.verts); return bm


def pipe(pts, r, sides=10, closed=False):
    """A round bar along points."""
    pts = [Vector(p) for p in pts]; bm = bmesh.new(); rows = []; n = len(pts); up = None
    for i, p in enumerate(pts):
        d = ((pts[(i + 1) % n] if closed or i < n - 1 else p) - (pts[i - 1] if closed or i > 0 else p)).normalized()
        if up is None: up = d.cross(Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))).normalized()
        up = (up - d * up.dot(d)).normalized(); w = d.cross(up); rad = r[i] if isinstance(r, (list, tuple)) else r
        rows.append([bm.verts.new(p + (up * math.cos(2 * math.pi * k / sides) + w * math.sin(2 * math.pi * k / sides)) * rad) for k in range(sides)])
    for i in range(n if closed else n - 1):
        for k in range(sides): bm.faces.new((rows[i][k], rows[i][(k + 1) % sides], rows[(i + 1) % n][(k + 1) % sides], rows[(i + 1) % n][k]))
    if not closed: bm.faces.new(rows[0][::-1]); bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); return bm


def bend(a, corner, c, r=0.05, n=6):
    """Points of a pipe corner with a radius."""
    a, corner, c = Vector(a), Vector(corner), Vector(c); p, q = corner + (a - corner).normalized() * r, corner + (c - corner).normalized() * r
    return [a] + [(p * (1 - t) ** 2 + corner * 2 * t * (1 - t) + q * t * t) for t in [k / n for k in range(n + 1)]] + [c]


def bake(meshes, rays=16, reach=0.5, floor=True):
    """Weighted normals, then ambient occlusion in u and edge sharpness in v, for one joined mesh."""
    from mathutils.bvhtree import BVHTree
    o = meshes; me = o.data; bm = bmesh.new(); bm.from_mesh(me)
    for _ in range(3):      # shade is stored at corners, so long faces need some along their length
        long_ = [e for e in bm.edges if e.calc_length() > 0.55 and any(f.calc_area() > 0.03 for f in e.link_faces)]
        if not long_: break
        bmesh.ops.subdivide_edges(bm, edges=long_, cuts=1, use_grid_fill=True)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4]); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(40)); bpy.context.view_layer.objects.active = o
    m = o.modifiers.new("WN", "WEIGHTED_NORMAL"); m.keep_sharp = True; m.weight = 80
    with bpy.context.temp_override(object=o, active_object=o): bpy.ops.object.modifier_apply(modifier="WN")
    me = o.data; co = [v.co.copy() for v in me.vertices]; clear = {i for i, x in enumerate(me.materials) if x and x.name.startswith("Glass")}
    tree = BVHTree.FromPolygons(co, [tuple(p.vertices) for p in me.polygons if p.material_index not in clear]); rnd = random.Random(2)
    dirs = [Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized() for _ in range(rays)]
    near = [Vector() for _ in co]; cnt = [0] * len(co)
    for e in me.edges:
        a, b = e.vertices; d = (co[b] - co[a]).normalized(); near[a] += d; near[b] -= d; cnt[a] += 1; cnt[b] += 1
    lay = me.uv_layers[0] if me.uv_layers else me.uv_layers.new(name="UVMap"); slim = [False] * len(me.loops); cache = {}
    for p in me.polygons:
        q = [co[i] for i in p.vertices]
        if p.area / max(1e-6, max((q[i] - q[i - 1]).length for i in range(len(q)))) < 0.008:
            for i in p.loop_indices: slim[i] = True
    for l in me.loops:
        n = Vector(me.corner_normals[l.index].vector); i = l.vertex_index; key = (i, round(n.x * 3), round(n.y * 3), round(n.z * 3))
        if key not in cache:
            at = co[i] + n * 0.006; hit = tot = 0.0
            for d in dirs:
                k = d.dot(n)
                if k < 0: d = -d; k = -k
                h = tree.ray_cast(at, d, reach); tot += k
                if h[0] is not None: hit += k * (1 - h[3] / reach)
                elif floor and d.z < 0 and at.z / -d.z < reach: hit += k * (1 - max(0, at.z / -d.z) / reach)
            cache[key] = (max(0.0, 1 - hit / max(tot, 1e-5)), max(0.0, min(1.0, -near[i].dot(me.vertices[i].normal) / max(1, cnt[i]) * 3)))
        lay.data[l.index].uv = (cache[key][0], cache[key][1] if slim[l.index] else 0.0)


# ------------------------------------------------------------------ shared pieces
IVORY, SLATE, OLIVE, CREAM = "E1DACB", "31353C", "74823F", "EFE6D2"
def crate(root, x, y, z, w=0.55, d=0.45, h=0.36, shell="A9835A", yaw=0):
    """A moulded transit case: ribbed sides, corner blocks, lid lip, two latches and a recessed handle."""
    parts = []; S, DK, ST = mat("Mat", shell), mat("Rubber", "23262B"), mat("Steel", "9AA0A7")
    parts.append((rbox((w, d, h * 0.72), (0, 0, h * 0.37), 0.025), S)); parts.append((rbox((w * 1.02, d * 1.02, h * 0.22), (0, 0, h * 0.86), 0.025), S)); parts.append((rbox((w * 0.99, d * 0.99, 0.02), (0, 0, h * 0.74), 0.004), DK))
    for k in range(4): parts.append((rbox((0.03, d * 1.03, h * 0.58), (-w * 0.36 + k * w * 0.24, 0, h * 0.36), 0.008), S))
    for sx in (-1, 1):
        for sy in (-1, 1): parts.append((rbox((0.07, 0.07, h * 0.99), (sx * (w / 2 - 0.022), sy * (d / 2 - 0.022), h * 0.5), 0.014), DK))
        parts.append((rbox((0.06, 0.016, 0.075), (sx * w * 0.24, -d * 0.52, h * 0.74), 0.005), ST)); parts.append((rbox((0.045, 0.02, 0.02), (sx * w * 0.24, -d * 0.535, h * 0.70), 0.004), ST))
    parts.append((pipe(bend((-0.07, -d * 0.52, h * 0.50), (-0.07, -d * 0.57, h * 0.50), (0, -d * 0.57, h * 0.50), 0.018) + bend((0, -d * 0.57, h * 0.50), (0.07, -d * 0.57, h * 0.50), (0.07, -d * 0.52, h * 0.50), 0.018)[1:], 0.008), DK))
    parts.append((rbox((0.16, 0.008, 0.07), (0, -d * 0.503, h * 0.24), 0.002), mat("Mat", CREAM)))
    for bm, m in parts: obj("Crate", moved(turned(bm, (0, 0, yaw)), (x, y, z)), m, root)


def moved(bm, v): bmesh.ops.translate(bm, vec=Vector(v), verts=bm.verts); return bm


def plant_copy(kind, stage, root, at, size=1.0, yaw=0.0, keep=1.0):
    """A crop from garden_plants placed as goods or decoration (its own leaf materials and shading come along)."""
    key = (kind, stage)
    if key not in PLANTS:
        made = {"Lettuce": GP.lettuce, "Tomato": GP.tomato, "Watermelon": GP.watermelon}.get(kind)
        if made:
            for c in made().children: PLANTS[(kind, c.name.split(".")[0])] = c
        else:
            for n, r in GP.crop_items().items(): PLANTS[(n, "")] = r.children[0]
    if keep < 1 and (kind, stage, keep) not in PLANTS:      # small or crowded: fewer triangles
        thin = PLANTS[key].copy(); thin.data = thin.data.copy(); bpy.context.scene.collection.objects.link(thin); m = thin.modifiers.new("Thin", "DECIMATE"); m.ratio = keep; bpy.context.view_layer.objects.active = thin
        with bpy.context.temp_override(object=thin, active_object=thin): bpy.ops.object.modifier_apply(modifier="Thin")
        PLANTS[(kind, stage, keep)] = thin
    src = PLANTS[(kind, stage, keep) if keep < 1 else key]; o = bpy.data.objects.new("Grown", src.data.copy()); bpy.context.scene.collection.objects.link(o); o.data.transform(Matrix.Translation(at) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Scale(size, 4)); o.parent = root
    return o
PLANTS = {}
import garden_plants as GP


def packet(root, x, y, z, kind, yaw=0.0, tilt=-6.0, s=1.0, front=True):
    """A foil seed packet hanging from its peg: crimped top with a hole, coloured band, the crop's picture and its name."""
    band = {"lettuce": "5E9B3A", "tomato": "C4301F", "watermelon": "245F35"}[kind]; CARD = mat("Mat", "F1E7CF"); parts = []
    parts += [(rbox((0.150, 0.012, 0.205), (0, 0, 0), 0.005), CARD), (rbox((0.152, 0.005, 0.030), (0, 0, 0.112), 0.002), mat("Steel", "C9CDD2")), (rbox((0.151, 0.0135, 0.050), (0, 0, 0.066), 0.004), mat("Mat", band)), (rbox((0.151, 0.0135, 0.014), (0, 0, -0.091), 0.003), mat("Mat", band))]
    def disc(r, u, v, m, sx=1.0, sz=1.0, d=0.004, seg=18):
        bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r * 0.92, depth=d); bmesh.ops.rotate(bm, matrix=Matrix.Rotation(math.pi / 2, 3, "X"), verts=bm.verts); bmesh.ops.scale(bm, vec=(sx, 1, sz), verts=bm.verts); parts.append((moved(bm, (u, -0.0075, v)), mat("Mat", m)))
    if not front: pass      # packets behind the first show only their edges
    elif kind == "tomato":
        disc(0.034, 0.0, -0.022, "D8321F", 1.08, 0.95); disc(0.008, -0.012, -0.010, "F08A6E", d=0.006)
        for k in range(5): a = math.pi / 2 + k * 2 * math.pi / 5; disc(0.011, math.cos(a) * 0.011, 0.010 + math.sin(a) * 0.007, "3F7A2F", 0.95, 0.42, 0.007, 8)
    elif kind == "lettuce":
        for k in range(7): a = math.pi * (0.02 + 0.96 * k / 6); disc(0.021, math.cos(a) * 0.027, -0.034 + math.sin(a) * 0.027, "4F8E37" if k % 2 else "69A845", d=0.004 + 0.001 * (k % 2))
        disc(0.024, 0, -0.024, "9CCB5C", d=0.007); disc(0.012, 0, -0.026, "D3E79B", d=0.009)
    else:
        for r, c, d in ((0.046, "2C6B35", 0.004), (0.041, "DDE8B0", 0.005), (0.037, "E0473C", 0.006)):
            bm = bmesh.new(); vs = [bm.verts.new((r * math.cos(math.pi * k / 16), 0, -r * math.sin(math.pi * k / 16))) for k in range(17)]; f = bm.faces.new(vs); e = bmesh.ops.extrude_face_region(bm, geom=[f]); bmesh.ops.translate(bm, vec=(0, -d, 0), verts=[v for v in e["geom"] if isinstance(v, bmesh.types.BMVert)]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); parts.append((moved(bm, (0, -0.005, 0.006)), mat("Mat", c)))
        for u, v in ((-0.018, -0.010), (0.0, -0.016), (0.018, -0.010), (-0.009, -0.024), (0.010, -0.024)): disc(0.0026, u, v, "2A1B16", 0.8, 1.5, 0.010, 6)
    for bm, m in parts: obj("Packet", moved(turned(bmesh_scaled(bm, s), (tilt, 0, yaw)), (x, y, z)), m, root)
    if not front: return
    t = text(kind.upper(), (0, 0, 0), 0.026 if kind != "watermelon" else 0.021, mat("Mat", "FBF4E2"), root, depth=0.001); t.data.transform(Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.radians(tilt), 4, "X") @ Matrix.Scale(s, 4) @ Matrix.Translation((0, -0.0075, 0.066)))


def bmesh_scaled(bm, s): bmesh.ops.scale(bm, vec=(s, s, s), verts=bm.verts); return bm


# ------------------------------------------------------------------ the seed shop
def kiosk():
    """The seed shop, 2.5 m wide at true size, facing -Y (its customer side), origin on the floor at its centre. A shop
    front read in three layers: produce on the counter at hand height, packets on a slatwall at eye level, the sign and
    striped awning above. Warm lamps light the goods and leave the rest of the room cooler."""
    root = empty("SeedKiosk"); rnd = random.Random(4)
    WHITE, GUN, DARK, WOOD, DWOOD = mat("Mat", IVORY), mat("Metal", SLATE), mat("Mat", "2C3036"), mat("Wood", "B07F4C"), mat("Wood", "7B5433")
    STEEL, BRASS, GREEN, WARM, AMBER, RUB = mat("Steel", "A9AFB6"), mat("Steel", "C79A4B"), mat("Mat", "4E6B3A"), mat("Glow", "FFDDAA"), mat("Glow", "FFB547"), mat("Rubber", "1E2024")
    # Counter: a carcass with slatted timber front, recessed kick, thick butcher's-block top with a rounded nose.
    obj("Kick", rbox((2.28, 0.52, 0.10), (0, -0.18, 0.05), 0.01), RUB, root)
    obj("Carcass", rbox((2.36, 0.58, 0.82), (0, -0.18, 0.51), 0.015), GREEN, root)
    for k in range(31): obj("Slat", rbox((0.052, 0.022, 0.70), (-1.095 + k * 0.073, -0.477, 0.50), 0.007), mat("Stave", "B07F4C") if k % 7 else mat("Stave", "7B5433"), root)
    for z in (0.125, 0.885): obj("Front rail", rbox((2.36, 0.045, 0.05), (0, -0.475, z), 0.01), DWOOD, root)
    for sx in (-1, 1): obj("End panel", rbox((0.05, 0.62, 0.84), (sx * 1.19, -0.18, 0.51), 0.012), mat("Stave", "7B5433"), root)
    for k in range(7): obj("Top stave", rbox((2.48, 0.099, 0.055), (0, -0.485 + k * 0.1, 0.955), 0.010), WOOD if k % 2 else mat("Wood", "C39159"), root)
    obj("Under light", rbox((2.2, 0.012, 0.012), (0, -0.505, 0.918), 0), WARM, root)
    obj("Plaque", rbox((0.62, 0.02, 0.20), (0, -0.497, 0.60), 0.012), DARK, root); text("FRESH FROM DAY 1", (0, -0.509, 0.635), 0.052, mat("Mat", CREAM), root); text("GROWN ON MARS", (0, -0.509, 0.565), 0.040, AMBER, root)
    # Back wall: timber slatwall between two steel uprights, seed drawers below, jars on a shelf.
    obj("Back", rbox((2.44, 0.06, 2.26), (0, 0.56, 1.15), 0.01), DARK, root)
    for k in range(12): obj("Slatwall", rbox((2.32, 0.026, 0.070), (0, 0.522, 1.53 + k * 0.0765), 0.006), DWOOD, root)
    for x in (-1.21, -0.405, 0.405, 1.21): obj("Upright", rbox((0.045, 0.11, 2.30), (x, 0.51, 1.15), 0.008), GUN, root)
    for r in range(3):
        for c in range(9):
            x, z = -1.075 + c * 0.2688, 0.62 + r * 0.155 - 0.18; col = c // 3
            obj("Drawer", rbox((0.250, 0.05, 0.142), (x, 0.50, z + 0.02), 0.008), WHITE, root); obj("Cup pull", rbox((0.07, 0.022, 0.018), (x, 0.468, z + 0.012), 0.006), BRASS, root); obj("Card", rbox((0.075, 0.004, 0.034), (x, 0.474, z + 0.052), 0.001), mat("Mat", ("8CC65A", "E2573B", "3FA66B")[col]), root)
    for z, d in ((1.06, 0.26), (1.44, 0.20)): obj("Shelf", rbox((2.36, d, 0.032), (0, 0.55 - d / 2, z), 0.007), WOOD, root); obj("Shelf lip", rbox((2.36, 0.012, 0.045), (0, 0.55 - d, z + 0.008), 0.003), BRASS, root)
    obj("Shelf light", rbox((2.26, 0.02, 0.012), (0, 0.40, 1.418), 0), WARM, root)
    # Three goods, three bays: jars of loose seed under packets on pegs, one name card each.
    GLASS = mat("Glass", "DCEBE8")
    for b, (kind, seed, card) in enumerate((("lettuce", "CDBE95", "5E9B3A"), ("tomato", "D9A861", "C4301F"), ("watermelon", "5C3C29", "245F35"))):
        cx = (-0.807, 0.0, 0.807)[b]
        for j in range(3):
            x = cx - 0.23 + j * 0.23; h = (0.21, 0.25, 0.19)[(j + b) % 3]; fill = h * rnd.uniform(0.50, 0.78)
            obj("Jar", lathe([(0, 0.0), (0.068, 0.0), (0.078, 0.012), (0.078, h - 0.035), (0.060, h - 0.008), (0.060, h)], (x, 0.41, 1.078), 24), GLASS, root)
            obj("Seed", lathe([(0, 0.006), (0.064, 0.006), (0.073, 0.016), (0.073, fill), (0.045, fill + 0.012), (0, fill + 0.017)], (x, 0.41, 1.078), 20), mat("Clay", seed), root)
            for _ in range(20):
                a, r = rnd.uniform(0, 6.28), 0.064 * math.sqrt(rnd.random()); obj("Seed", moved(turned(ellipsoid((0.0085, 0.0055, 0.0035), (0, 0, 0), seg=6), (rnd.uniform(-30, 30), rnd.uniform(-30, 30), rnd.uniform(0, 180))), (x + r * math.cos(a), 0.41 + r * math.sin(a), 1.078 + fill + 0.017 - 0.2 * r)), mat("Clay", seed), root)
            obj("Lid", lathe([(0, 0.040), (0.018, 0.040), (0.022, 0.026), (0.066, 0.022), (0.068, 0), (0, 0)], (x, 0.41, 1.078 + h), 24), BRASS, root); obj("Tag", rbox((0.075, 0.004, 0.045), (x, 0.329, 1.078 + h * 0.42), 0.002), mat("Mat", CREAM), root); obj("Tag band", rbox((0.075, 0.005, 0.010), (x, 0.3285, 1.078 + h * 0.42 + 0.017), 0.001), mat("Mat", card), root)
        for r in range(2):
            for j in range(3):
                x = cx - 0.235 + j * 0.235; z = 1.665 + r * 0.315; obj("Peg", pipe([(x, 0.52, z + 0.122), (x, 0.36, z + 0.122), (x, 0.355, z + 0.135)], 0.0045, 6), STEEL, root)
                for q in range(3): packet(root, x + rnd.uniform(-.004, .004), 0.490 - q * 0.045, z, kind, rnd.uniform(-5, 5), -4 + rnd.uniform(-2, 2), front=q == 2)
        obj("Name card", rbox((0.62, 0.018, 0.085), (cx, 0.498, 2.235), 0.006), mat("Mat", card), root); text(kind.upper(), (cx, 0.487, 2.235), 0.060, mat("Mat", "FBF4E2"), root)
    # On the counter: slatted produce crates tipped to the customer, a bench scale, the till, a seedling.
    for x, kind, w in ((-0.86, "LettuceItem", 0.52), (-0.30, "TomatoItem", 0.46)):
        D, H, T = 0.38, 0.14, 0.014; pieces = [rbox((w, D, T), (0, 0, T / 2), 0.003)]
        for z in (0.045, 0.108):
            for sy in (-1, 1): pieces.append(rbox((w, T, 0.050), (0, sy * D / 2, z), 0.004))
            for sx in (-1, 1): pieces.append(rbox((T, D, 0.050), (sx * w / 2, 0, z), 0.004))
        for sx in (-1, 1):
            for sy in (-1, 1): pieces.append(rbox((0.024, 0.024, H), (sx * (w / 2 - 0.018), sy * (D / 2 - 0.018), H / 2), 0.004))
        for p in pieces: obj("Produce crate", moved(turned(p, (9, 0, 0)), (x, -0.26, 1.012)), mat("Wood", "C79D66"), root)
        obj("Riser", rbox((w * 0.9, 0.05, 0.055), (x, -0.10, 1.008), 0.005), DWOOD, root)
        obj("Price stem", pipe([(x + w * 0.36, -0.440, 1.02), (x + w * 0.36, -0.455, 1.215)], 0.0035, 6), STEEL, root); obj("Price card", moved(turned(rbox((0.13, 0.008, 0.085), (0, 0, 0), 0.004), (-10, 0, 0)), (x + w * 0.36, -0.462, 1.245)), DARK, root)
        t = text("15" if "Let" in kind else "45", (0, 0, 0), 0.065, AMBER, root, depth=0.001); t.data.transform(Matrix.Translation((x + w * 0.36, -0.4675, 1.245)) @ Matrix.Rotation(math.radians(-10), 4, "X"))
        if "Let" in kind:
            for i in range(5): plant_copy(kind, "", root, (x + (-0.155, 0.0, 0.155, -0.08, 0.085)[i], -0.31 + (0 if i < 3 else 0.15), 1.105 + (0 if i < 3 else 0.022)), 0.72, i * 1.9, keep=0.5)
        else:
            for i in range(19):
                r, c = divmod(i, 5) if i < 15 else (3, i - 15); up = i >= 15; plant_copy(kind, "", root, (x - 0.175 + c * 0.088 + (0.044 if up else 0) + rnd.uniform(-.004, .004), -0.375 + (r * 0.092 if not up else 0.12 + rnd.uniform(-.05, .05)), 1.068 + (r * 0.015 if not up else 0.075)), 0.92, i * 1.3, keep=0.4)
    plant_copy("WatermelonItem", "", root, (0.20, -0.20, 1.075), 0.90, 0.5)
    obj("Straw ring", moved(lathe([(0.075, 0.012), (0.095, 0.022), (0.112, 0.012), (0.095, 0.0), (0.075, 0.012)], seg=24), (0.20, -0.20, 0.984)), mat("Cloth", "CDAE6C"), root)
    X = 0.55; obj("Scale base", rbox((0.24, 0.26, 0.055), (X, -0.20, 1.012), 0.014), WHITE, root); obj("Scale stem", cyl(0.028, 0.03, (X, -0.18, 1.05), 16), STEEL, root); obj("Scale pan", lathe([(0, 0), (0.10, 0), (0.135, 0.022), (0.138, 0.022), (0.102, -0.005), (0, -0.005)], (X, -0.18, 1.068), 32), STEEL, root); obj("Scale display", moved(turned(rbox((0.13, 0.008, 0.036), (0, 0, 0), 0.003), (-20, 0, 0)), (X, -0.331, 1.014)), DARK, root)
    t = text("0.00 KG", (0, 0, 0), 0.026, AMBER, root, depth=0.001); t.data.transform(Matrix.Translation((X, -0.337, 1.014)) @ Matrix.Rotation(math.radians(-20), 4, "X"))
    # The till: a tablet on a post, turned to the customer, showing the three goods as bars.
    TX, TY, TZ = 0.93, -0.16, 1.22; turn = Matrix.Translation((TX, TY, TZ)) @ Matrix.Rotation(math.radians(-14), 4, "Z") @ Matrix.Rotation(math.radians(-24), 4, "X")
    obj("Till foot", lathe([(0, 0), (0.085, 0), (0.085, 0.010), (0.03, 0.018), (0, 0.018)], (TX, TY + 0.06, 0.984), 28), GUN, root); obj("Till post", pipe(bend((TX, TY + 0.06, 0.99), (TX, TY + 0.06, 1.18), (TX, TY + 0.01, 1.22), 0.03), 0.013), GUN, root)
    def on_till(bm, m): bm.transform(turn); obj("Till", bm, m, root)
    on_till(rbox((0.36, 0.026, 0.25), (0, 0, 0), 0.012), GUN); on_till(rbox((0.33, 0.006, 0.22), (0, -0.012, 0), 0.003), mat("Plastic", "0C1E25")); on_till(rbox((0.31, 0.003, 0.035), (0, -0.0155, 0.085), 0), mat("Glow", "1E7F8F"))
    for k, (c, w) in enumerate((("8CC65A", 0.17), ("E2573B", 0.23), ("3FA66B", 0.12))): on_till(rbox((w, 0.003, 0.022), (-0.09 + w / 2 - 0.05, -0.0155, 0.040 - k * 0.042), 0), mat("Glow", c)); on_till(rbox((0.022, 0.003, 0.022), (0.135, -0.0155, 0.040 - k * 0.042), 0), AMBER)
    t = text("SEED SHOP", (0, 0, 0), 0.026, mat("Mat", "EAF6F7"), root, depth=0.0008); t.data.transform(turn @ Matrix.Translation((0, -0.0175, 0.085)))
    # Posts, header with the sign, awning with a scalloped valance, two pendant lamps.
    for sx in (-1, 1):
        obj("Post", pipe([(sx * 1.17, -0.42, 0.98), (sx * 1.17, -0.42, 2.44)], 0.024, 14), GUN, root); obj("Post foot", lathe([(0, 0), (0.05, 0), (0.05, 0.012), (0.03, 0.03), (0, 0.03)], (sx * 1.17, -0.42, 0.983), 20), BRASS, root); obj("Top beam", rbox((0.05, 1.0, 0.06), (sx * 1.17, 0.05, 2.44), 0.008), GUN, root)
    n, front, back = 14, -0.66, 0.30
    for k in range(n):
        x0 = -1.25 + k * 2.5 / n; w = 2.5 / n; bm = bmesh.new(); rows = []
        for j in range(9):
            t = j / 8; y = front + (back - front) * t; z = 2.44 + 0.16 * math.sin(t * math.pi / 2) - 0.018 * math.sin(t * math.pi); rows.append((bm.verts.new((x0, y, z)), bm.verts.new((x0 + w, y, z))))
        for a, b in zip(rows, rows[1:]): bm.faces.new((a[0], a[1], b[1], b[0]))
        low = [bm.verts.new((x0 + w * q / 6, front - 0.004, 2.345 - 0.045 * math.sin(math.pi * q / 6))) for q in range(7)]; bm.faces.new([rows[0][1], rows[0][0]] + low)
        r = bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=0.006); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); obj("Awning", bm, mat("Cloth", "5B7A43" if k % 2 else CREAM), root)
    obj("Sign board", rbox((1.36, 0.045, 0.27), (0, -0.715, 2.52), 0.02), DWOOD, root); obj("Sign face", rbox((1.29, 0.02, 0.20), (0, -0.738, 2.52), 0.012), DARK, root); text("SEED SHOP", (0.0, -0.749, 2.515), 0.155, AMBER, root, depth=0.006)
    for sx in (-1, 1):
        obj("Sign bracket", pipe([(sx * 0.5, -0.69, 2.52), (sx * 0.5, -0.45, 2.50)], 0.012, 8), GUN, root)
        x = sx * 0.62; obj("Lamp cord", pipe([(x, -0.12, 2.56), (x, -0.12, 2.20)], 0.004, 6), RUB, root); obj("Lamp shade", lathe([(0.018, 0.13), (0.03, 0.12), (0.045, 0.085), (0.115, 0.012), (0.12, 0), (0.108, 0.006), (0.04, 0.078), (0.018, 0.10)], (x, -0.12, 2.08), 28), mat("Mat", "4E6B3A"), root); obj("Bulb", ellipsoid((0.036, 0.036, 0.042), (x, -0.12, 2.115), seg=14), mat("Glow", "FFE3B5"), root)
    return root


# ------------------------------------------------------------------ tool shed
def toolshed():
    """The garden's tool wall: three bays (sprayer, shovel on a cradle in the middle, lamp) on perforated board, 3 m wide,
    facing -Y, origin on the floor. The painted outlines ("shadow board") show where each tool goes back."""
    root = empty("ToolShed"); rnd = random.Random(9)
    WHITE, GUN, BOARD, HOLE, WOOD, STEEL = mat("Mat", IVORY), mat("Metal", SLATE), mat("Mat", "59624A"), mat("Rubber", "23271E"), mat("Wood", "B07F4C"), mat("Steel", "A9AFB6")
    AMBER, WARM = mat("Glow", "FFB547"), mat("Glow", "FFE9CF")
    obj("Backing", rbox((3.04, 0.010, 2.02), (0, 0.243, 1.32), 0.002), GUN, root)
    for x in (-1.01, 0.0, 1.01):
        low = 0.98 if x else 0.47; obj("Board", rbox((0.93, 0.02, 1.96 - low), (x, 0.232, (1.96 + low) / 2), 0.006), BOARD, root); holes = bmesh.new()
        for i in range(17):
            for j in range(int((1.92 - low) / 0.052)):
                px, pz = x - 0.416 + i * 0.052, low + 0.05 + j * 0.052; vs = [holes.verts.new((px + 0.0065 * math.cos(q * math.pi / 3), 0.2214, pz + 0.0065 * math.sin(q * math.pi / 3))) for q in range(6)]; holes.faces.new(vs)
        obj("Holes", holes, HOLE, root, smooth=False); obj("Bay light", rbox((0.84, 0.035, 0.018), (x, 0.19, 1.975), 0), WARM, root); obj("Light hood", rbox((0.90, 0.09, 0.025), (x, 0.205, 1.998), 0.006), GUN, root)
    for x in (-1.54, -0.505, 0.505, 1.54): obj("Upright", rbox((0.05, 0.50, 2.34), (x, 0.05, 1.17), 0.010), GUN, root)
    obj("Header", rbox((3.13, 0.10, 0.27), (0, -0.16, 2.205), 0.016), mat("Mat", "2C3036"), root); [obj("Header rail", rbox((3.15, 0.115, 0.022), (0, -0.16, z), 0.006), mat("Wood", "B07F4C"), root) for z in (2.072, 2.338)]; obj("Roof", rbox((3.16, 0.56, 0.04), (0, 0.03, 2.36), 0.01), GUN, root)
    for x, h in ((-1.02, 0.9), (0.0, 0.4), (1.02, 0.9)):
        w = 0.97; obj("Cabinet", rbox((w, 0.46, h - 0.08), (x, 0.05, (h + 0.08) / 2 - 0.02), 0.010), WHITE, root); obj("Kick", rbox((w, 0.42, 0.08), (x, 0.06, 0.04), 0.004), mat("Rubber", "1E2024"), root); obj("Worktop", rbox((w + 0.02, 0.53, 0.045), (x, 0.03, h + 0.025), 0.010), WOOD, root)
        rows = 3 if h > 0.5 else 1; dh = (h - 0.13) / rows
        for r in range(rows):
            z = 0.10 + dh * (r + 0.5); obj("Drawer", rbox((w - 0.05, 0.024, dh - 0.018), (x, -0.188, z), 0.008), mat("Mat", "D6CDB9") if (r + (x > 0)) % 2 else WHITE, root); obj("Pull", pipe([(x - 0.14, -0.20, z + dh * 0.22), (x - 0.14, -0.232, z + dh * 0.22), (x + 0.14, -0.232, z + dh * 0.22), (x + 0.14, -0.20, z + dh * 0.22)], 0.007, 8), STEEL, root); obj("Label", rbox((0.11, 0.004, 0.030), (x - 0.34, -0.2015, z + dh * 0.22), 0.001), mat("Mat", OLIVE), root)
    # The shovel hangs by the yoke of its handle in a two-pronged cradle.
    obj("Cradle plate", rbox((0.13, 0.014, 0.09), (0, 0.216, 1.70), 0.006), STEEL, root)
    for sx in (-1, 1): obj("Cradle prong", pipe([(sx * 0.034, 0.22, 1.690), (sx * 0.034, 0.135, 1.690), (sx * 0.034, 0.118, 1.715)], 0.0075, 10), mat("Rubber", "B5492A"), root)
    for x, label_ in ((-1.02, "SPRAYER"), (0.0, "SHOVEL"), (1.02, "LAMP")): text(label_, (x, -0.216, 2.205), 0.115, AMBER, root, depth=0.004)
    # Small things that make it somebody's shed: trowel and secateurs on hooks, coiled hose, pots, gloves, twine.
    x = -1.30; obj("Trowel", pipe([(x, 0.205, 1.70), (x, 0.205, 1.58)], [0.013, 0.011], 10), WOOD, root); obj("Trowel neck", pipe([(x, 0.205, 1.58), (x, 0.185, 1.55), (x, 0.202, 1.52)], 0.005, 8), STEEL, root)
    bm = bmesh.new(); g = []
    for j in range(7):
        t = j / 6; w = 0.032 * (1 - t ** 3) ** 0.5 + 0.0005; g.append([bm.verts.new((x + s * w, 0.202 + 0.010 * s * s, 1.525 - 0.13 * t)) for s in (-1, -.5, 0, .5, 1)])
    for a, b in zip(g, g[1:]):
        for i in range(4): bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=0.003); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); obj("Trowel blade", bm, STEEL, root)
    for k in range(5): obj("Hose", pipe([(1.24 + (0.115 + 0.006 * math.sin(k)) * math.cos(q * 0.2618), 0.206 - k * 0.018 , 1.60 + (0.115 + 0.006 * math.cos(k * 2)) * math.sin(q * 0.2618)) for q in range(24)], 0.0095, 8, True), mat("Rubber", "3E6B3A"), root)
    obj("Hose hook", pipe([(1.24, 0.22, 1.70), (1.24, 0.12, 1.70), (1.24, 0.11, 1.73)], 0.007, 8), STEEL, root)
    for i, (px, r, h) in enumerate(((-1.33, 0.062, 0.105), (-1.33, 0.060, 0.17), (1.31, 0.058, 0.10))): obj("Pot", lathe([(0, 0.004), (r * 0.68, 0.004), (r * 0.70, 0), (r * 0.92, 0.074), (r, 0.074), (r * 1.03, 0.098), (r * 0.93, 0.098), (r * 0.86, 0.074), (r * 0.62, 0.012), (0, 0.012)], (px, 0.10, 0.947 + (h - 0.105 if i == 1 else 0)), 28), mat("Clay", "B5603F"), root)
    plant_copy("Tomato", "Bud", root, (1.31, 0.10, 1.02), 0.9)
    obj("Twine", lathe([(0.012, 0), (0.036, 0), (0.040, 0.012), (0.040, 0.058), (0.036, 0.07), (0.012, 0.07), (0.012, 0)], (0.72, 0.14, 0.947), 20), mat("Cloth", "C9A86A"), root)
    return root


# ------------------------------------------------------------------ planter beds
CELL_X, CELL_Z, BED_TOP = 0.9, 1.3, 0.83
BED_COLS = ((-2.75, -1.85), (1.85, 2.75))
ROW_Z = [-15.55 + r * CELL_Z for r in range(6)]
def garden_beds():
    """Two raised planters of 12 plots, in the outpost's own coordinates (x = game x, y = game z). Each plot sits in a dished
    aluminium frame with a numbered tag, watered by a drip line, under a bar of red, blue and white grow LEDs."""
    root = empty("GardenBeds"); ALU, GUN, WHITE, BAND, RUB = mat("Steel", "B4B8BC"), mat("Metal", SLATE), mat("Mat", IVORY), mat("Mat", OLIVE), mat("Rubber", "1D1F22")
    TUBE, AMBER, DARK, BRASS = mat("Rubber", "2B2622"), mat("Glow", "FFB547"), mat("Mat", "2C3036"), mat("Steel", "C79A4B")
    for bed, cols in enumerate(BED_COLS):
        x0, x1, z0, z1 = cols[0] - CELL_X / 2, cols[1] + CELL_X / 2, ROW_Z[0] - CELL_Z / 2, ROW_Z[-1] + CELL_Z / 2; cx, cz, w, d = (x0 + x1) / 2, (z0 + z1) / 2, x1 - x0, z1 - z0; aisle = 1 if cx < 0 else -1; fx = cx + aisle * (w / 2 + 0.03)
        obj("Bed core", rbox((w - 0.02, d - 0.02, BED_TOP - 0.18), (cx, cz, 0.10 + (BED_TOP - 0.18) / 2), 0.01), GUN, root); obj("Bed kick", rbox((w - 0.10, d - 0.10, 0.10), (cx, cz, 0.05), 0.005), RUB, root); obj("Bed floor", rbox((w, d, 0.02), (cx, cz, BED_TOP - 0.05), 0), mat("Clay", "2C1F18"), root)
        for side in (-1, 1):         # long sides: pressed panels, one per plot, with a rolled skirt and a colour band
            sx = cx + side * (w / 2 + 0.012)
            for k in range(6):
                z = ROW_Z[k]; obj("Side panel", rbox((0.045, CELL_Z - 0.035, 0.50), (sx, z, 0.375), 0.016), WHITE, root); obj("Pressing", rbox((0.012, CELL_Z - 0.26, 0.26), (sx + side * 0.023, z, 0.36), 0.0055), WHITE, root); obj("Band", rbox((0.05, CELL_Z - 0.035, 0.07), (sx, z, 0.665), 0.012), BAND, root)
                for q in (-1, 1): obj("Fixing", moved(turned(cyl(0.011, 0.008, (0, 0, 0), 8), (0, 90, 0)), (sx + side * 0.025, z + q * (CELL_Z / 2 - 0.075), 0.57)), ALU, root)
        for side in (-1, 1): obj("End panel", rbox((w - 0.02, 0.045, 0.60), (cx, cz + side * (d / 2 + 0.012), 0.425), 0.016), WHITE, root); obj("End band", rbox((w - 0.02, 0.05, 0.07), (cx, cz + side * (d / 2 + 0.013), 0.665), 0.012), BAND, root)
        # The rim: a wide rounded sill you could lean on, with thinner rails between plots.
        for side in (-1, 1): obj("Sill", rbox((0.10, d + 0.13, 0.055), (cx + side * (w / 2 + 0.015), cz, BED_TOP + 0.003), 0.018), ALU, root); obj("Sill", rbox((w + 0.13, 0.10, 0.055), (cx, cz + side * (d / 2 + 0.015), BED_TOP + 0.003), 0.018), ALU, root)
        obj("Divider", rbox((0.030, d, 0.05), (cx, cz, BED_TOP), 0.008), ALU, root)
        for k in range(1, 6): obj("Divider", rbox((w, 0.030, 0.05), (cx, z0 + k * CELL_Z, BED_TOP), 0.008), ALU, root)
        for c, x in enumerate(cols):
            # Drip line down each column with an emitter on a stake at every plant, and a tag for every plot.
            lx = x + 0.17; obj("Drip line", pipe([(lx, z0 + 0.04, BED_TOP + 0.034), (lx, z1 - 0.04, BED_TOP + 0.034)], 0.0085, 8), TUBE, root)
            for r in range(6):
                z = ROW_Z[r]; obj("Emitter", cyl(0.014, 0.030, (lx, z, BED_TOP + 0.036), 10), mat("Plastic", "B5492A"), root); obj("Micro tube", pipe([(lx, z, BED_TOP + 0.045), (lx - 0.03, z + 0.01, BED_TOP + 0.075), (lx - 0.085, z + 0.015, BED_TOP + 0.060), (lx - 0.105, z + 0.015, BED_TOP + 0.020)], 0.0032, 6), TUBE, root); obj("Stake", rbox((0.008, 0.012, 0.07), (lx - 0.104, z + 0.015, BED_TOP + 0.03), 0.002), mat("Plastic", "B5492A"), root)
                n = bed * 12 + (5 - r) * 2 + c + 1; tz = z + 0.34; tx = x + aisle * 0.36
                obj("Tag stake", rbox((0.012, 0.012, 0.13), (tx, tz, BED_TOP + 0.055), 0.002), ALU, root); tag = Matrix.Translation((tx + aisle * 0.004, tz, BED_TOP + 0.145)) @ Matrix.Rotation(math.radians(90 * aisle), 4, "Z") @ Matrix.Rotation(math.radians(-28), 4, "X")
                bm = rbox((0.115, 0.008, 0.066), (0, 0, 0), 0.0035); bm.transform(tag); obj("Tag", bm, mat("Mat", CREAM), root); t = text("%02d" % n, (0, 0, 0), 0.048, DARK, root, depth=0.0008); t.data.transform(tag @ Matrix.Translation((0, -0.0045, 0)))
        # Water comes in at the door end: header pipe, valves, and a dosing panel on the aisle side.
        hz = z1 - 0.05; obj("Header pipe", pipe([(x0 + 0.08, hz, BED_TOP + 0.045), (x1 - 0.08, hz, BED_TOP + 0.045)], 0.016, 12), ALU, root)
        for x in cols: obj("Valve", rbox((0.035, 0.035, 0.035), (x + 0.17, hz, BED_TOP + 0.05), 0.006), BRASS, root); obj("Valve tap", rbox((0.055, 0.012, 0.010), (x + 0.17, hz, BED_TOP + 0.082), 0.003), mat("Plastic", "B5492A"), root)
        pz = ROW_Z[5] + 0.12; px = fx + aisle * 0.018; P = Matrix.Translation((px, pz, 0.37)) @ Matrix.Rotation(math.radians(90 * aisle), 4, "Z")
        def on(bm, m, P=P): bm.transform(P); obj("Dosing", bm, m, root)
        on(rbox((0.46, 0.035, 0.24), (0, 0, 0), 0.012), GUN); on(rbox((0.20, 0.006, 0.15), (-0.10, -0.019, 0.01), 0.003), mat("Plastic", "0C1E25"))
        for k, (c, h) in enumerate((("3FE0FF", 0.09), ("8CC65A", 0.065), ("FFB547", 0.045))): on(rbox((0.028, 0.004, h), (-0.155 + k * 0.052, -0.023, -0.045 + h / 2), 0), mat("Glow", c)); on(moved(turned(cyl(0.020, 0.018, (0, 0, 0), 16), (90, 0, 0)), (0.06 + k * 0.058, -0.022, 0.05)), mat("Plastic", ("2E8FD6", "4E8C3A", "D08A25")[k])); on(rbox((0.008, 0.006, 0.030), (0.06 + k * 0.058, -0.033, 0.05), 0.002), mat("Mat", CREAM))
        t = text("NUTRIENT MIX", (0, 0, 0), 0.026, mat("Mat", CREAM), root, depth=0.0008); t.data.transform(P @ Matrix.Translation((0.118, -0.0185, -0.05)))
        # Grow lights: an extruded heat sink with cooling fins, three rows of diodes, hung on wires.
        L = d - 0.24; H = 2.36; obj("Light body", rbox((0.24, L, 0.035), (cx, cz, H), 0.008), WHITE, root)
        for k in range(7): obj("Fin", rbox((0.006, L - 0.06, 0.045), (cx - 0.09 + k * 0.03, cz, H + 0.038), 0.0015), ALU, root)
        obj("Light tray", rbox((0.21, L - 0.03, 0.006), (cx, cz, H - 0.019), 0), mat("Mat", "D9D9DC"), root); n = int(L / 0.115); red, blue, white = mat("Glow", "FF5A78"), mat("Glow", "6C74FF"), mat("Glow", "FFE9F2")
        for k in range(n):
            for q in (-1, 0, 1): obj("Diode", rbox((0.034, 0.050, 0.008), (cx + q * 0.066, cz - L / 2 + 0.07 + k * (L - 0.14) / (n - 1), H - 0.024), 0.0), white if q == 0 else (red if (k + (q > 0)) % 3 else blue), root, smooth=False)
        for z in (z0 + 0.35, cz, z1 - 0.35):
            for q in (-1, 1): obj("Wire", pipe([(cx + q * 0.10, z, H + 0.02), (cx + q * 0.02, z, H + 0.34)], 0.0022, 5), ALU, root)
            obj("Hanger", pipe([(cx, z, H + 0.34), (cx, z, 3.30)], 0.006, 6), ALU, root); obj("Hanger block", rbox((0.06, 0.03, 0.02), (cx, z, H + 0.34), 0.004), GUN, root)
        obj("Power lead", pipe([(cx, z1 - 0.10, H + 0.03), (cx, z1 + 0.05, H + 0.16), (cx, z1 + 0.03, 3.2)], 0.008, 8), RUB, root)
    return root


def plot_lid():
    """What covers a plot you have not bought yet: a pressed composite hatch with a lock, 0.84 x 1.24 m."""
    root = empty("PlotLid"); W, ALU, GUN = mat("Mat", "CFC6B2"), mat("Steel", "B4B8BC"), mat("Metal", SLATE)
    obj("Lid", rbox((0.84, 1.24, 0.030), (0, 0, 0.026), 0.012), W, root)
    for sy in (-1, 1): obj("Pressing", rbox((0.66, 0.40, 0.016), (0, sy * 0.32, 0.042), 0.0075), W, root)
    for sx in (-1, 1):
        for sy in (-1, 1): obj("Corner bolt", cyl(0.014, 0.012, (sx * 0.375, sy * 0.575, 0.044), 8), ALU, root)
        obj("Edge stripe", rbox((0.020, 1.05, 0.004), (sx * 0.375, 0, 0.0425), 0), mat("Mat", OLIVE), root)
    obj("Lock plate", rbox((0.20, 0.13, 0.014), (0, 0, 0.046), 0.006), GUN, root); obj("Padlock", rbox((0.062, 0.050, 0.016), (0, -0.016, 0.058), 0.006), mat("Steel", "C79A4B"), root); obj("Shackle", pipe([(-0.020, 0.008, 0.060), (-0.020, 0.028, 0.060), (-0.012, 0.040, 0.060), (0.012, 0.040, 0.060), (0.020, 0.028, 0.060), (0.020, 0.008, 0.060)], 0.0048, 8), ALU, root); obj("Keyhole", cyl(0.007, 0.004, (0, -0.016, 0.0665), 10), mat("Rubber", "141518"), root)
    return root


# ------------------------------------------------------------------ hand tools (game model space: x mirrored, y = -blender y, height the same)
def shovel():
    """A round-point digging shovel: dished blade with a rolled step on each side, a frog up its back, a riveted socket, a
    composite shaft with a rubber sleeve, and a D-grip on a forged yoke. Blade tip at -0.34, grip bar at 0.925."""
    root = empty("regolith_shovel"); BLADE, SOCKET, SHAFT, RUB, ORANGE = mat("Own Steel", "AEB4BA"), mat("Own Metal", "565C64"), mat("Own Plastic", "E6E0D2"), mat("Own Rubber", "1F2125"), mat("Own Mat", "D8622B")
    TOP, TIP, HALF = -0.045, -0.34, 0.108; n, m = 22, 14; bm = bmesh.new(); rows = []
    for j in range(n + 1):
        t = j / n; z = TOP + (TIP - TOP) * t; w = HALF * (1 + 0.05 * math.sin(t * 3)) * (max(0.0, 1 - max(0, (t - 0.42) / 0.58) ** 2.1)) ** 0.62 + 0.0015; row = []
        for i in range(m + 1):
            s = i / m * 2 - 1; dish = 0.030 * (s * s) * (1 - 0.35 * t) ; frog = 0.016 * math.exp(-(s / 0.20) ** 2) * max(0, 1 - t / 0.62) ** 1.2; curve = -0.055 * t * t + 0.012 * t
            row.append(bm.verts.new((s * w, -(dish - curve * 1.0 + frog * -1.0) * 1.0 + 0.0, z)))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for i in range(m): bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=0.0032); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); obj("Blade", bm, BLADE, root)
    for sx in (-1, 1):      # the steps: rolled forward so a boot has something to push on
        obj("Step", pipe([(sx * 0.030, -0.004, TOP + 0.002), (sx * 0.070, -0.013, TOP + 0.002), (sx * 0.106, -0.028, TOP + 0.001)], [0.0065, 0.0075, 0.007], 10), BLADE, root)
        for k in range(4): obj("Tread", rbox((0.004, 0.014, 0.004), (sx * (0.045 + k * 0.015), -0.010 - k * 0.0045, TOP + 0.0095), 0.001), SOCKET, root)
    obj("Socket", pipe([(0, 0.012, -0.175), (0, 0.010, -0.12), (0, 0.002, -0.06), (0, 0, 0.0), (0, 0, 0.13)], [0.004, 0.013, 0.0185, 0.0195, 0.0205], 18), SOCKET, root); obj("Collar", lathe([(0.0205, 0), (0.0235, 0.003), (0.0235, 0.012), (0.0205, 0.015)], (0, 0, 0.118), 20), BLADE, root)
    for z in (0.045, 0.085): obj("Rivet", moved(turned(cyl(0.0055, 0.046, (0, 0, 0), 10), (90, 0, 0)), (0, 0, z)), BLADE, root)
    obj("Shaft", pipe([(0, 0, 0.10), (0, 0, 0.40), (0, 0, 0.80)], [0.0165, 0.0165, 0.0165], 18), SHAFT, root)
    for z, h in ((0.165, 0.030), (0.205, 0.010)): obj("Band", cyl(0.0172, h, (0, 0, z), 20), ORANGE, root)
    prof = [(0.0165, 0)]
    for k in range(13): prof += [(0.0212, 0.006 + k * 0.0145), (0.0212, 0.0145 + k * 0.0145), (0.0194, 0.0165 + k * 0.0145), (0.0194, 0.0185 + k * 0.0145)]
    obj("Sleeve", lathe(prof + [(0.0165, 0.202)], (0, 0, 0.460), 20), RUB, root)
    # D-grip: yoke arms swelling out of a ferrule, a bar across them with moulded finger ribs.
    obj("Yoke ferrule", lathe([(0.0165, 0), (0.0215, 0.004), (0.0225, 0.045), (0.018, 0.062)], (0, 0, 0.752), 20), SOCKET, root)
    for sx in (-1, 1): obj("Yoke", pipe([(sx * 0.004, 0, 0.795), (sx * 0.018, 0, 0.822), (sx * 0.048, 0, 0.858), (sx * 0.062, 0, 0.895), (sx * 0.063, 0, 0.932)], [0.012, 0.0125, 0.0105, 0.010, 0.0115], 12), SOCKET, root); obj("Yoke cap", ellipsoid((0.0125, 0.0135, 0.0135), (sx * 0.064, 0, 0.927), seg=14), SOCKET, root)
    bar = [(0.0125, -0.058)] + [(0.0155 + 0.0012 * math.cos(k * math.pi), -0.054 + k * 0.009) for k in range(13)] + [(0.0125, 0.058)]; obj("Grip bar", lathe(bar, (0, 0, 0.925), 18, "X"), RUB, root)
    return root


def sprayer():
    """A hydroponic pressure sprayer: ribbed tank with a sight window, pump handle on top, trigger lance with a rose. The
    spout points along +X; you carry it by the bar at 0.38."""
    root = empty("hydro_sprayer"); BODY, GUN, RUB, STEEL, ORANGE = mat("Own Mat", "7F9A4F"), mat("Own Metal", "565C64"), mat("Own Rubber", "1F2125"), mat("Own Steel", "B4B8BC"), mat("Own Plastic", "D8622B")
    prof = [(0, 0), (0.090, 0), (0.098, 0.010), (0.098, 0.028)] + [(0.094 + 0.004 * math.cos(k * math.pi), 0.040 + k * 0.012) for k in range(13)] + [(0.098, 0.205), (0.090, 0.238), (0.066, 0.262), (0.040, 0.272), (0.040, 0.288), (0, 0.288)]
    obj("Tank", lathe(prof, seg=36), BODY, root); obj("Foot", lathe([(0.085, 0), (0.103, 0.002), (0.103, 0.022), (0.097, 0.026)], seg=36), RUB, root); obj("Cap", lathe([(0.030, 0.0), (0.046, 0.0), (0.046, 0.022), (0.036, 0.030), (0, 0.030)], (0, 0, 0.282), 24), GUN, root)
    obj("Window frame", rbox((0.046, 0.012, 0.165), (0, -0.0955, 0.118), 0.005), GUN, root); obj("Water", rbox((0.026, 0.010, 0.100), (0, -0.0995, 0.095), 0.003), mat("Own Glow", "2E8FD6"), root); obj("Air", rbox((0.026, 0.0098, 0.040), (0, -0.0995, 0.166), 0.003), mat("Own Plastic", "17303A"), root)
    for k in range(5): obj("Mark", rbox((0.010, 0.003, 0.002), (0.018, -0.1022, 0.055 + k * 0.03), 0), mat("Own Mat", CREAM), root)
    for sx in (-1, 1): obj("Handle leg", pipe([(sx * 0.046, 0, 0.268), (sx * 0.064, 0, 0.300), (sx * 0.067, 0, 0.350), (sx * 0.060, 0, 0.380)], [0.0095, 0.010, 0.010, 0.012], 12), GUN, root)
    bar = [(0.012, -0.062)] + [(0.0162 + 0.0010 * math.cos(k * math.pi), -0.056 + k * 0.0093) for k in range(13)] + [(0.012, 0.062)]; obj("Handle", lathe(bar, (0, 0, 0.38), 18, "X"), RUB, root)
    obj("Outlet", moved(turned(cyl(0.018, 0.04, (0, 0, 0), 16), (0, 90, 0)), (0.100, 0, 0.060)), GUN, root); obj("Lance", pipe([(0.112, 0, 0.060), (0.140, 0, 0.066), (0.165, 0, 0.100), (0.205, 0, 0.180), (0.248, 0, 0.262), (0.275, 0, 0.286), (0.300, 0, 0.290)], [0.011, 0.011, 0.010, 0.009, 0.009, 0.009, 0.009], 12), STEEL, root); obj("Lance grip", pipe([(0.176, 0, 0.122), (0.206, 0, 0.182), (0.226, 0, 0.220)], 0.0135, 14), ORANGE, root)
    obj("Rose", moved(turned(lathe([(0.010, 0), (0.014, 0.010), (0.032, 0.036), (0.033, 0.044), (0.030, 0.047), (0, 0.050)], seg=24), (0, 96, 0)), (0.298, 0, 0.290)), GUN, root)
    for k in range(12): a = k * GP.GOLDEN; r = 0.0075 * math.sqrt(k + 0.5); obj("Rose hole", moved(turned(moved(cyl(0.0022, 0.0016, (0, 0, 0), 6), (r * math.cos(a), r * math.sin(a), 0.0502 - 0.1 * r)), (0, 96, 0)), (0.298, 0, 0.290)), RUB, root)
    return root


def lamp():
    """A work torch, lens at the top (0.31): knurled barrel, finned head to shed heat, crenellated bezel, switch on +X."""
    root = empty("work_lamp"); GUN, RUB, STEEL, ORANGE = mat("Own Metal", "565C64"), mat("Own Rubber", "1F2125"), mat("Own Steel", "B4B8BC"), mat("Own Plastic", "D8622B")
    obj("Barrel", lathe([(0, -0.02), (0.018, -0.02), (0.023, -0.014), (0.023, 0.002), (0.0205, 0.006), (0.0205, 0.178), (0.026, 0.192), (0.034, 0.212), (0.034, 0.218)], seg=28), GUN, root); prof = [(0.0205, 0)]
    for k in range(11): prof += [(0.0238, 0.004 + k * 0.0125), (0.0238, 0.0115 + k * 0.0125), (0.0222, 0.013 + k * 0.0125), (0.0222, 0.0155 + k * 0.0125)]
    obj("Grip", lathe(prof + [(0.0205, 0.144)], (0, 0, 0.022), 24), RUB, root); prof = []
    for k in range(5): prof += [(0.035, 0.0 + k * 0.011), (0.044, 0.002 + k * 0.011), (0.044, 0.006 + k * 0.011), (0.035, 0.008 + k * 0.011)]
    obj("Cooling fins", lathe(prof, (0, 0, 0.214), 32), GUN, root); obj("Bezel", lathe([(0.040, 0), (0.049, 0.004), (0.050, 0.030), (0.047, 0.036), (0.042, 0.036), (0.041, 0.026)], (0, 0, 0.268), 32), STEEL, root)
    for k in range(8): a = k * math.pi / 4; obj("Crown", turned(rbox((0.007, 0.016, 0.010), (0.0462, 0, 0.306), 0.002), (0, 0, math.degrees(a))), STEEL, root)
    obj("Reflector", lathe([(0, 0.268), (0.010, 0.268), (0.028, 0.280), (0.0405, 0.297)], seg=28), STEEL, root); obj("Lens", lathe([(0, 0.2975), (0.0408, 0.2965), (0.0408, 0.294), (0, 0.294)], seg=28), mat("Own Lens", "F3E3D2"), root)
    obj("Band", cyl(0.0236, 0.008, (0, 0, 0.176), 24), ORANGE, root); obj("Switch pad", rbox((0.010, 0.020, 0.040), (0.0225, 0, 0.150), 0.004), GUN, root); obj("Switch", ellipsoid((0.005, 0.007, 0.012), (0.028, 0, 0.152), seg=12), ORANGE, root)
    obj("Clip", pipe([(-0.023, 0, 0.160), (-0.036, 0, 0.158), (-0.036, 0, 0.050), (-0.029, 0, 0.040)], 0.003, 8), STEEL, root)
    return root


# ------------------------------------------------------------------ the resources room: shared parts
def putter(root, M=None):
    """put(shape, material) and say(words, ...) that place things built facing -Y through the matrix M."""
    M = M or Matrix()
    def put(bm, m, name="Part"): bm.transform(M); return obj(name, bm, m, root)
    def say(body, loc, size, m, depth=0.0, align="CENTER"): t = text(body, (loc[0], loc[1] - (0 if depth else 0.0008), loc[2]), size, m, root, (90, 0, 0), depth, align); t.data.transform(M); return t
    return put, say


def spot(x, y, z=0.0, yaw=0.0, tilt=0.0): return Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.radians(tilt), 4, "X")


def lean_box(size, loc, bevel=0.02):
    """rbox with a single cut on hair-thin edges, where a rounder one cannot be seen."""
    if bevel > 0.0065: return rbox(size, loc, bevel)
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if bevel > 0.0015: bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, min(size) * 0.45), segments=1, affect="EDGES", profile=0.5)
    return moved(bm, loc)


def flange(put, at, r, axis="Z", n=8, thick=0.022, m=None):
    """A bolted joint: two discs with a dark gasket between them, and a ring of bolts."""
    S = m or mat("Steel", "A9AFB6"); t = thick; c = Vector(at); seg = 24
    put(lathe([(0, -t), (r, -t), (r, -0.002), (0, -0.002)], c, seg, axis), S); put(lathe([(r * 0.94, -0.003), (r * 0.94, 0.003)], c, seg, axis), mat("Rubber", "23262B")); put(lathe([(0, 0.002), (r, 0.002), (r, t), (0, t)], c, seg, axis), S)
    for k in range(n):
        a = 2 * math.pi * (k + 0.5) / n; p, q, h = r * 0.80 * math.cos(a), r * 0.80 * math.sin(a), 2 * t + 0.022
        off, rot = {"Z": ((p, q, 0), None), "X": ((0, p, q), Matrix.Rotation(math.pi / 2, 3, "Y")), "Y": ((p, 0, q), Matrix.Rotation(math.pi / 2, 3, "X"))}[axis]; put(cyl(r * 0.085, h, c + Vector(off), 6, rot), mat("Metal", SLATE))


def hand_wheel(put, at, r, m):
    """A valve's hand wheel facing -Y on its stem; `at` is where the stem leaves the body."""
    x, y, z = at; c = Vector((x, y - r * 0.9, z)); put(pipe([at, c + Vector((0, -0.012, 0))], r * 0.14, 8), mat("Steel", "A9AFB6")); put(cyl(r * 0.26, 0.018, c, 12, Matrix.Rotation(math.pi / 2, 3, "X")), m)
    put(pipe([c + Vector((r * math.cos(k * math.pi / 10), 0, r * math.sin(k * math.pi / 10))) for k in range(20)], r * 0.13, 7, True), m)
    for k in range(5): a = 2 * math.pi * k / 5 + 0.3; put(pipe([c, c + Vector((r * math.cos(a), 0, r * math.sin(a)))], r * 0.08, 6), m)


def dial(put, at, r, value=0.6):
    """A pressure gauge facing -Y, `at` = the middle of its back."""
    INK = mat("Rubber", "23262B"); put(moved(turned(lathe([(0, 0), (r, 0), (r, 0.030), (r * 0.90, 0.036), (r * 0.86, 0.027)], (0, 0, 0), 24), (90, 0, 0)), at), mat("Steel", "A9AFB6"))
    put(moved(turned(cyl(r * 0.88, 0.004, (0, 0, 0.026), 24), (90, 0, 0)), at), mat("Mat", "F2EFE6"))
    for k in range(9): a = math.radians(225 - 270 * k / 8); put(moved(turned(rbox((r * 0.18, 0.0012, r * 0.045), (r * 0.68, -0.0288, 0), 0), (0, -math.degrees(a), 0)), at), mat("Mat", "A8392B") if k > 6 else INK)
    put(moved(turned(rbox((r * 0.66, 0.002, r * 0.05), (r * 0.26, -0.031, 0), 0), (0, -(225 - 270 * value), 0)), at), INK); put(moved(turned(cyl(r * 0.10, 0.006, (0, 0, 0.031), 10), (90, 0, 0)), at), INK)


def water_column(put, at, r, cuts, seg=36):
    """Water lit from above, seen through a tank's glass: deep at the foot, paler towards the lamp, bubbles, a bright surface."""
    x, y = at; lo, hi, n = (0x0B, 0x27, 0x31), (0x1E, 0x50, 0x5D), len(cuts) - 1      # each change of tone hides behind a steel band
    for k in range(n): t = k / max(1, n - 1); put(lathe([(r, cuts[k]), (r, cuts[k + 1])], (x, y, 0), seg), mat("Glow", "%02X%02X%02X" % tuple(round(a + (b - a) * t) for a, b in zip(lo, hi))))
    put(lathe([(0, cuts[-1]), (r - 0.012, cuts[-1]), (r, cuts[-1] + 0.005)], (x, y, 0), seg), mat("Glow", "3F7682"))


def jacket(put, at, r, z0, z1, nx, nz, m, puff=0.022):
    """A quilted insulating jacket round a tank, stitched into nx by nz pillows."""
    s, bm, rows = 3, bmesh.new(), []
    for j in range(nz * s + 1):
        b = j / s; row = []
        for i in range(nx * s):
            a = i / s; k = (abs(math.sin(math.pi * a)) * abs(math.sin(math.pi * b))) ** 0.45; q = r - puff + puff * k; an = 2 * math.pi * a / nx; row.append(bm.verts.new((at[0] + q * math.cos(an), at[1] + q * math.sin(an), z0 + (z1 - z0) * j / (nz * s))))
        rows.append(row)
    for lo, hi in zip(rows, rows[1:]):
        for i in range(nx * s): k = (i + 1) % (nx * s); bm.faces.new((lo[i], lo[k], hi[k], hi[i]))
    put(bm, m, "Jacket")


def cushion(size, e=0.35, seg=28, rows=12, crease=0.0, seed=0.0):
    """A stuffed shape: a rounded box that bulges in the middle, with creases if wanted."""
    from mathutils import noise
    p = lambda v, k: math.copysign(abs(v) ** k, v); bm = bmesh.new(); g = []
    for j in range(rows + 1):
        b = -math.pi / 2 + math.pi * j / rows; ring = []
        for i in range(seg):
            a = 2 * math.pi * i / seg; v = Vector((p(math.cos(b), 0.55) * p(math.cos(a), e), p(math.cos(b), 0.55) * p(math.sin(a), e), p(math.sin(b), 0.9)))
            if crease: v *= 1 + crease * noise.noise(Vector((v.x * 2.2 + seed, v.y * 2.2, v.z))) + crease * 0.6 * noise.noise(Vector((v.x * 6, v.y * 5 + seed, v.z * 2)))
            ring.append(bm.verts.new((v.x * size[0] / 2, v.y * size[1] / 2, v.z * size[2] / 2)))
        g.append(ring)
    for lo, hi in zip(g, g[1:]):
        for i in range(seg): k = (i + 1) % seg; bm.faces.new((lo[i], lo[k], hi[k], hi[i]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); return bm


# ------------------------------------------------------------------ water pump
def water_pump():
    """The melt-water plant: a wellhead over the borehole into the ice, a multi-stage pump, three filters in clear bowls
    and a sight tank with a tap where you fill up. 2.3 m wide on its skid, facing -Y, origin on the floor (drawn at 1.3x)."""
    root = empty("WaterPump"); put, say = putter(root); rbox = lean_box
    GUN, IVY, BACK, RUB, STEEL = mat("Metal", SLATE), mat("Mat", IVORY), mat("Mat", "5C6F73"), mat("Rubber", "23262B"), mat("Steel", "A9AFB6")
    TEAL, DARK, CARD, GLASS, BRASS, WRAP = mat("Mat", "2C7C82"), mat("Mat", "2C3036"), mat("Mat", CREAM), mat("Glass", "DCEBE8"), mat("Steel", "A08A5C"), mat("Cloth", "D9D3C6")
    RED, LIT, COOL = mat("Mat", "A8392B"), mat("Glow", "FFE9CF"), mat("Glow", "BFE3E6"); flat = Matrix.Rotation(math.pi / 2, 3, "X")
    # Skid: a welded frame on rubber feet with a drained grating deck.
    for y in (-0.485, 0.485): put(rbox((2.28, 0.05, 0.10), (0, y, 0.08), 0.008), GUN)
    for x in (-1.115, -0.28, 0.32, 1.115): put(rbox((0.05, 0.93, 0.085), (x, 0, 0.078), 0.006), GUN)
    for x in (-1.05, -0.35, 0.35, 1.05):
        for y in (-0.46, 0.46): put(cyl(0.045, 0.032, (x, y, 0.016), 14), RUB)
    put(rbox((2.20, 0.92, 0.008), (0, 0, 0.055), 0), RUB)
    for k in range(64): put(rbox((0.009, 0.93, 0.030), (-1.085 + k * 2.17 / 63, 0, 0.112), 0), STEEL)
    for y in (-0.30, 0, 0.30): put(rbox((2.18, 0.010, 0.022), (0, y, 0.110), 0), STEEL)
    for x in (-0.95, 0.95):
        for k in range(5): put(moved(turned(rbox((0.022, 0.003, 0.055), (0, 0, 0), 0), (0, 35, 0)), (x - 0.10 + k * 0.05, -0.5115, 0.08)), mat("Mat", "D9A421"))
    say("MELT WATER PLANT 1", (0, -0.5105, 0.08), 0.045, CARD)
    # Back frame: two uprights and three enamelled panels that carry the pipework.
    for x in (-1.10, 1.10): put(rbox((0.05, 0.05, 1.725), (x, 0.475, 0.9875), 0.007), GUN); put(rbox((0.11, 0.09, 0.014), (x, 0.468, 0.137), 0.004), GUN)
    for z in (0.22, 1.80): put(rbox((2.16, 0.035, 0.045), (0, 0.500, z), 0.005), GUN)
    for x in (-0.717, 0.0, 0.717):
        put(rbox((0.708, 0.018, 1.50), (x, 0.474, 1.01), 0.007), BACK)
        for a in (-1, 1):
            for z in (0.31, 1.01, 1.71): put(cyl(0.010, 0.008, (x + a * 0.325, 0.463, z), 8, flat), STEEL)
    # Wellhead: casing, bolted flanges, gate valve, heat tape against the cold, a cap with its gauge.
    X, Y = -0.86, 0.10
    put(lathe([(0.24, 0.128), (0.24, 0.150), (0.165, 0.158), (0.155, 0.18), (0.155, 0.44)], (X, Y, 0), 32), GUN); flange(put, (X, Y, 0.45), 0.215, n=12, thick=0.026)
    put(lathe([(0.085, 0.47), (0.085, 0.70)], (X, Y, 0), 24), STEEL); put(pipe([(X + 0.094 * math.cos(q * 0.36), Y + 0.094 * math.sin(q * 0.36), 0.485 + q * 0.00191) for q in range(98)], 0.0075, 6), mat("Rubber", "B5622F"))
    flange(put, (X, Y, 0.71), 0.145, n=8, thick=0.02)
    put(lathe([(0.075, 0.725), (0.082, 0.75), (0.118, 0.79), (0.125, 0.83), (0.118, 0.87), (0.082, 0.91), (0.075, 0.935)], (X, Y, 0), 28), TEAL); put(cyl(0.055, 0.07, (X, Y - 0.135, 0.83), 16, flat), TEAL); put(cyl(0.072, 0.016, (X, Y - 0.168, 0.83), 16, flat), STEEL); hand_wheel(put, (X, Y - 0.17, 0.83), 0.095, RED)
    flange(put, (X, Y, 0.945), 0.135, n=8, thick=0.02); put(lathe([(0.075, 0.96), (0.075, 1.20)], (X, Y, 0), 24), STEEL); put(lathe([(0.105, 1.20), (0.105, 1.225), (0.085, 1.25), (0.05, 1.268), (0.02, 1.272), (0.02, 1.30), (0, 1.30)], (X, Y, 0), 28), GUN)
    put(pipe([(X, Y, 1.29), (X, Y, 1.36)], 0.011, 8), BRASS); dial(put, (X, Y + 0.005, 1.42), 0.062, 0.35); put(rbox((0.03, 0.02, 0.03), (X, Y, 1.372), 0.004), BRASS)
    put(rbox((0.30, 0.008, 0.13), (X, 0.459, 1.60), 0.003), CARD); say("WELL 1", (X, 0.4540, 1.625), 0.045, RUB); say("ICE AT 42 M", (X, 0.4540, 1.572), 0.028, RUB)
    # Suction line in its jacket: from the tee down to the pump's foot.
    P, Q = -0.44, 0.08; line = bend((X + 0.07, Y, 1.08), (X + 0.205, Y, 1.08), (X + 0.205, Y, 0.7), 0.07) + bend((X + 0.205, Y, 0.60), (X + 0.205, Y, 0.255), (P - 0.10, Q, 0.255), 0.07)
    put(pipe(line, 0.042, 14), WRAP)
    for x, z, ax in ((X + 0.135, 1.08, "X"), (X + 0.205, 0.90, "Z"), (X + 0.205, 0.68, "Z"), (X + 0.205, 0.46, "Z")): put(lathe([(0.0435, -0.008), (0.0455, -0.008), (0.0455, 0.008), (0.0435, 0.008)], (x, Y, z), 16, ax), STEEL)
    # Multi-stage pump: cast foot, stacked stages held by tie rods, open coupling, finned motor.
    put(rbox((0.30, 0.30, 0.035), (P, Q, 0.147), 0.008), GUN); put(lathe([(0.125, 0.16), (0.130, 0.18), (0.130, 0.33), (0.112, 0.35), (0.09, 0.352)], (P, Q, 0), 32), TEAL)
    for sx in (-1, 1): flange(put, (P + sx * 0.142, Q, 0.255), 0.070, "X", 6, 0.012)
    prof = [(0.092, 0.35)]
    for k in range(8): z = 0.355 + k * 0.068; prof += [(0.092, z), (0.099, z + 0.006), (0.099, z + 0.054), (0.092, z + 0.060)]
    put(lathe(prof + [(0.092, 0.905)], (P, Q, 0), 32), STEEL)
    for k in range(6): a = math.pi * (k + 0.5) / 3; put(cyl(0.0075, 0.60, (P + 0.115 * math.cos(a), Q + 0.115 * math.sin(a), 0.63), 8), GUN)
    put(lathe([(0.09, 0.90), (0.130, 0.902), (0.130, 0.985), (0.115, 1.0), (0, 1.0)], (P, Q, 0), 32), TEAL)
    for k in range(6): a = math.pi * (k + 0.5) / 3; put(cyl(0.012, 0.016, (P + 0.115 * math.cos(a), Q + 0.115 * math.sin(a), 1.004), 6), STEEL)
    for k in range(4): a = math.pi * (k + 0.5) / 2; put(rbox((0.03, 0.03, 0.115), (P + 0.092 * math.cos(a), Q + 0.092 * math.sin(a), 1.052), 0.006), TEAL)
    put(cyl(0.022, 0.12, (P, Q, 1.05), 14), STEEL); put(cyl(0.040, 0.045, (P, Q, 1.052), 16), mat("Mat", "D9A421")); put(lathe([(0, 1.105), (0.125, 1.105), (0.128, 1.110), (0.128, 1.125), (0.10, 1.13)], (P, Q, 0), 32), TEAL)
    put(lathe([(0.098, 1.125), (0.098, 1.44)], (P, Q, 0), 32), TEAL)
    for k in range(30):
        a = 2 * math.pi * k / 30; put(moved(turned(rbox((0.036, 0.0055, 0.285), (0.113, 0, 1.285), 0), (0, 0, math.degrees(a))), (P, Q, 0)), TEAL)
    put(lathe([(0.10, 1.436), (0.134, 1.436), (0.136, 1.442), (0.134, 1.51), (0.118, 1.535), (0.112, 1.532), (0.112, 1.522), (0, 1.522)], (P, Q, 0), 32), GUN)
    for r in (0.025, 0.05, 0.075, 0.10): put(pipe([(P + r * math.cos(q * math.pi / 10), Q + r * math.sin(q * math.pi / 10), 1.534) for q in range(20)], 0.0028, 5, True), STEEL)
    for a in (0, 60, 120): put(moved(turned(rbox((0.22, 0.006, 0.004), (0, 0, 1.530), 0), (0, 0, a)), (P, Q, 0)), STEEL)
    put(rbox((0.13, 0.085, 0.115), (P, Q - 0.150, 1.31), 0.010), GUN); put(rbox((0.115, 0.008, 0.10), (P, Q - 0.196, 1.31), 0.004), GUN); put(rbox((0.075, 0.003, 0.045), (P, Q - 0.2015, 1.318), 0), STEEL); say("P1  2.2 KW", (P, Q - 0.2035, 1.318), 0.013, RUB)
    put(pipe(bend((P + 0.06, Q - 0.15, 1.285), (P + 0.155, Q - 0.15, 1.285), (P + 0.155, Q - 0.06, 1.10), 0.04) + bend((P + 0.17, Q + 0.05, 0.95), (P + 0.22, 0.38, 0.72), (-0.17, 0.40, 0.72), 0.06), 0.010, 8), RUB)
    # Discharge: check valve, gauge, isolating valve, then along the three filters.
    D = -0.225; flange(put, (P + 0.142, Q, 0.945), 0.062, "X", 6, 0.011)
    put(pipe(bend((P + 0.15, Q, 0.945), (D, Q, 0.945), (D, 0.24, 1.10), 0.05) + bend((D, 0.24, 1.14), (D, 0.24, 1.505), (-0.15, 0.24, 1.505), 0.05), 0.024, 12), STEEL)
    put(lathe([(0.028, 1.15), (0.040, 1.165), (0.040, 1.235), (0.028, 1.25)], (D, 0.24, 0), 18), BRASS); put(lathe([(0.030, 1.32), (0.036, 1.33), (0.036, 1.395), (0.030, 1.405)], (D, 0.24, 0), 18), BRASS); put(pipe([(D, 0.21, 1.362), (D, 0.165, 1.362), (D + 0.002, 0.155, 1.31)], 0.007, 8), RED)
    for i, (x, core, ink) in enumerate(((-0.115, "D8CBB0", "GRIT"), (0.045, "C9D3D3", "FINE"), (0.205, "2A2C30", "CARBON"))):
        put(lathe([(0, 1.545), (0.03, 1.545), (0.062, 1.535), (0.072, 1.52), (0.072, 1.455), (0, 1.455)], (x, 0.24, 0), 28), GUN); put(cyl(0.012, 0.018, (x, 0.24, 1.553), 6), RED); put(rbox((0.055, 0.20, 0.03), (x, 0.36, 1.50), 0.005), GUN)
        put(lathe([(0.074, 1.462), (0.078, 1.458), (0.078, 1.418), (0.070, 1.412), (0.064, 1.412)], (x, 0.24, 0), 28), GUN)
        for q in range(10): a = q * math.pi / 5; put(moved(turned(rbox((0.006, 0.010, 0.036), (0.079, 0, 1.438), 0), (0, 0, math.degrees(a))), (x, 0.24, 0)), GUN)
        put(lathe([(0.066, 1.415), (0.064, 1.10), (0.052, 1.066), (0.022, 1.050), (0, 1.050)], (x, 0.24, 0), 28), GLASS); put(lathe([(0.012, 1.035), (0.018, 1.040), (0.018, 1.056), (0, 1.056)], (x, 0.24, 0), 12), BRASS)
        bm = bmesh.new(); low, top = [], []      # the cartridge: folded paper
        for q in range(44): r = 0.046 if q % 2 else 0.036; a = 2 * math.pi * q / 44; low.append(bm.verts.new((x + r * math.cos(a), 0.24 + r * math.sin(a), 1.10))); top.append(bm.verts.new((x + r * math.cos(a), 0.24 + r * math.sin(a), 1.405)))
        for q in range(44): k = (q + 1) % 44; bm.faces.new((low[q], low[k], top[k], top[q]))
        put(bm, mat("Cloth", core)); [put(lathe([(0, z), (0.049, z), (0.049, z + 0.014), (0, z + 0.014)], (x, 0.24, 0), 24), IVY) for z in (1.088, 1.40)]
        put(rbox((0.105, 0.005, 0.040), (x, 0.4605, 1.00), 0.001), CARD); say(ink, (x, 0.4572, 1.00), 0.021, RUB)
        if i < 2: put(pipe([(x + 0.06, 0.24, 1.505), (x + 0.10, 0.24, 1.505)], 0.020, 12), STEEL)
    # Control cabinet under the filters.
    put(rbox((0.42, 0.15, 0.44), (0.045, 0.385, 0.68), 0.010), IVY); put(rbox((0.395, 0.012, 0.415), (0.045, 0.308, 0.68), 0.006), IVY); put(rbox((0.40, 0.004, 0.42), (0.045, 0.3155, 0.68), 0), RUB)
    put(rbox((0.20, 0.008, 0.115), (-0.02, 0.302, 0.795), 0.004), mat("Plastic", "0A1216")); say("4.1 BAR", (-0.105, 0.2972, 0.822), 0.026, COOL, 0, "LEFT"); say("FLOW 11 L/MIN", (-0.105, 0.2972, 0.788), 0.017, mat("Glow", "4FA3A8"), 0, "LEFT"); say("WATER 4 C", (-0.105, 0.2972, 0.763), 0.017, mat("Glow", "4FA3A8"), 0, "LEFT")
    dial(put, (0.165, 0.303, 0.795), 0.050, 0.62)
    for k, c in enumerate(("3F7F4A", "D9D3C6", "D9D3C6")): put(cyl(0.017, 0.014, (-0.09 + k * 0.06, 0.298, 0.665), 14, flat), GUN); put(cyl(0.012, 0.014, (-0.09 + k * 0.06, 0.290, 0.665), 14, flat), mat("Mat", c))
    put(cyl(0.030, 0.008, (0.165, 0.300, 0.665), 18, flat), mat("Mat", "D9A421")); put(cyl(0.022, 0.026, (0.165, 0.285, 0.665), 18, flat), RED)
    put(rbox((0.30, 0.004, 0.035), (0.02, 0.301, 0.575), 0.001), TEAL); say("PUMP CONTROL", (0.02, 0.2985, 0.575), 0.019, CARD)
    for z in (0.53, 0.83): put(cyl(0.008, 0.05, (0.253, 0.306, z), 8), STEEL)
    put(rbox((0.012, 0.018, 0.06), (-0.135, 0.297, 0.575 + 0.02), 0.003), GUN)
    # UV steriliser: a polished tube along the foot of the panel.
    put(lathe([(0, -0.20), (0.030, -0.20), (0.036, -0.19), (0.036, 0.19), (0.030, 0.20), (0, 0.20)], (0.05, 0.30, 0.30), 20, "X"), STEEL); [put(rbox((0.022, 0.18, 0.085), (0.05 + a * 0.12, 0.38, 0.30), 0.005), GUN) for a in (-1, 1)]; put(rbox((0.13, 0.004, 0.032), (0.05, 0.263, 0.30), 0.001), mat("Mat", "D9A421")); say("UV LAMP", (0.05, 0.2605, 0.30), 0.018, RUB)
    # Sight tank: clear wall between two bolted ends, steel bands and tie rods, lit from its cap.
    T, U, R = 0.70, 0.11, 0.345
    put(lathe([(R + 0.055, 0.128), (R + 0.055, 0.150), (R + 0.02, 0.162), (R + 0.02, 0.255), (R + 0.045, 0.262), (R + 0.045, 0.290), (R - 0.02, 0.292)], (T, U, 0), 44), GUN); put(lathe([(R - 0.02, 1.585), (R + 0.045, 1.585), (R + 0.048, 1.592), (R + 0.045, 1.620), (R + 0.005, 1.628), (R - 0.02, 1.68), (R - 0.12, 1.735), (0.10, 1.752), (0, 1.752)], (T, U, 0), 44), GUN)
    put(lathe([(R, 0.29), (R, 1.587)], (T, U, 0), 44), GLASS); water_column(put, (T, U), R - 0.014, (0.288, 0.58, 0.93, 1.28, 1.44), 40); put(lathe([(R - 0.018, 1.584), (R - 0.10, 1.574), (R - 0.10, 1.582)], (T, U, 0), 40), COOL)
    for z in (0.58, 0.93, 1.28):
        put(lathe([(R + 0.002, z - 0.018), (R + 0.009, z - 0.018), (R + 0.009, z + 0.018), (R + 0.002, z + 0.018)], (T, U, 0), 44), STEEL); put(moved(turned(rbox((0.016, 0.030, 0.045), (R + 0.020, 0, z), 0.004), (0, 0, -128)), (T, U, 0)), STEEL); put(moved(turned(rbox((0.016, 0.030, 0.045), (R + 0.020, 0, z), 0.004), (0, 0, -121)), (T, U, 0)), STEEL)
    for k in range(6):
        a = math.radians(30 + 60 * k); x, y = T + (R + 0.028) * math.cos(a), U + (R + 0.028) * math.sin(a); put(cyl(0.0095, 1.34, (x, y, 0.94), 10), STEEL)
        for z in (0.302, 1.632): put(cyl(0.018, 0.018, (x, y, z), 6), STEEL)
    rnd = random.Random(3)
    for _ in range(46): a, z = rnd.uniform(-2.9, -0.25), rnd.uniform(0.34, 1.40); r = rnd.uniform(0.0018, 0.0050); put(ellipsoid((r, r, r), (T + (R - 0.012) * math.cos(a), U + (R - 0.012) * math.sin(a), z), seg=6), COOL)
    put(moved(turned(rbox((0.006, 0.048, 1.10), (R + 0.013, 0, 0.93), 0.002), (0, 0, -57)), (T, U, 0)), CARD)      # how full it is
    for k in range(21):
        put(moved(turned(rbox((0.002, 0.026 if k % 5 == 0 else 0.014, 0.0035), (R + 0.0165, -0.011 if k % 5 == 0 else -0.017, 0.42 + k * 0.051), 0), (0, 0, -57)), (T, U, 0)), RUB)
        if k % 5 == 0: t = text(str(k * 10), (0.013, -0.0005, 0), 0.020, RUB, root, depth=0); t.data.transform(Matrix.Translation((T, U, 0.42 + k * 0.051)) @ Matrix.Rotation(math.radians(33), 4, "Z") @ Matrix.Translation((0, -R - 0.0168, 0)))
    # From the last filter over the top of the tank; and on to the reserve tanks along the wall.
    put(pipe(bend((0.265, 0.24, 1.505), (0.315, 0.24, 1.505), (0.315, 0.24, 1.7), 0.04) + bend((0.315, 0.24, 1.72), (0.315, 0.24, 1.84), (0.45, 0.20, 1.84), 0.05) + bend((0.60, 0.14, 1.84), (T, U, 1.84), (T, U, 1.76), 0.05), 0.022, 12), STEEL); flange(put, (T, U, 1.765), 0.055, n=6, thick=0.010)
    put(pipe([(T + 0.20, U + 0.10, 1.68), (T + 0.20, U + 0.10, 1.74)], 0.030, 12), STEEL); put(pipe(bend((T + 0.20, U + 0.10, 1.70), (T + 0.20, U + 0.10, 1.80), (T + 0.20, 0.40, 1.80), 0.05) + bend((T + 0.20, 0.36, 1.80), (T + 0.20, 0.40, 1.72), (1.10, 0.40, 1.62), 0.04) + [(1.150, 0.40, 1.60)], 0.024, 12), STEEL); flange(put, (1.135, 0.40, 1.60), 0.055, "X", 6, 0.010)
    # The tap: a head on two tubes, a swan neck with a lever, a grille to stand your bottle on.
    F = -0.36
    for a in (-1, 1): put(pipe([(T + a * 0.085, F, 0.12), (T + a * 0.085, F, 1.02)], 0.013, 10), STEEL); put(lathe([(0.03, 0.128), (0.03, 0.137), (0.014, 0.145)], (T + a * 0.085, F, 0), 14), STEEL)
    put(rbox((0.25, 0.085, 0.10), (T, F, 1.055), 0.018), IVY); put(rbox((0.235, 0.004, 0.028), (T, F - 0.0435, 1.028), 0.001), TEAL); say("DRINKING WATER", (T, F - 0.0460, 1.028), 0.018, CARD); put(cyl(0.006, 0.006, (T + 0.09, F - 0.0435, 1.075), 10, flat), mat("Glow", "7FCB8A"))
    put(pipe(bend((T, F - 0.03, 1.10), (T, F - 0.03, 1.21), (T, F - 0.09, 1.21), 0.045) + bend((T, F - 0.08, 1.21), (T, F - 0.125, 1.21), (T, F - 0.125, 1.10), 0.045)[1:], 0.013, 12), STEEL); put(cyl(0.017, 0.030, (T, F - 0.125, 1.095), 14), STEEL)
    put(cyl(0.020, 0.030, (T, F - 0.052, 1.070), 14, flat), STEEL); put(pipe([(T, F - 0.066, 1.070), (T + 0.022, F - 0.075, 1.085), (T + 0.075, F - 0.078, 1.105)], [0.008, 0.009, 0.011], 8), TEAL)
    put(rbox((0.34, 0.235, 0.010), (T, F - 0.055, 0.640), 0.003), STEEL)
    for a, b, c, d in ((0, 1, 0.34, 0.012), (0, -1, 0.34, 0.012), (1, 0, 0.012, 0.235), (-1, 0, 0.012, 0.235)): put(rbox((c, d, 0.040), (T + a * 0.164, F - 0.055 + b * 0.1115, 0.658), 0.003), STEEL)
    for k in range(17): put(rbox((0.007, 0.212, 0.006), (T - 0.148 + k * 0.0185, F - 0.055, 0.668), 0), GUN)
    put(pipe(bend((T, F + 0.02, 0.635), (T, F + 0.02, 0.45), (T - 0.03, F + 0.06, 0.13), 0.06), 0.010, 8), RUB)
    put(lathe([(0, 0), (0.034, 0), (0.038, 0.005), (0.038, 0.135), (0.030, 0.158), (0.020, 0.166), (0.020, 0.18)], (T, F - 0.115, 0.672), 24), STEEL); put(lathe([(0.0385, 0.045), (0.0390, 0.046), (0.0390, 0.105), (0.0385, 0.106)], (T, F - 0.115, 0.672), 24), TEAL)      # somebody's flask, filling
    put(lathe([(0, 0), (0.026, 0), (0.033, 0.075), (0.031, 0.075), (0.025, 0.004), (0, 0.004)], (T + 0.105, F - 0.06, 0.672), 20), IVY); put(lathe([(0, 0), (0.026, 0), (0.033, 0.075), (0.031, 0.075), (0.025, 0.004), (0, 0.004)], (T + 0.105, F - 0.06, 0.690), 20), TEAL)
    # Sign, with a hooded lamp that lights the plant below it.
    for x in (-0.42, 0.42): put(pipe([(x, 0.47, 1.80), (x, 0.47, 2.00)], 0.014, 10), GUN)
    put(rbox((1.10, 0.045, 0.23), (0, 0.415, 2.015), 0.014), GUN); put(rbox((1.05, 0.010, 0.185), (0, 0.391, 2.015), 0.005), DARK); say("WATER", (-0.10, 0.3850, 2.015), 0.135, mat("Mat", "F3EEE0"), 0.004)
    put(moved(turned(lathe([(0, -0.030), (0.020, -0.026), (0.032, -0.010), (0.033, 0.004), (0.024, 0.026), (0.010, 0.050), (0, 0.066)], seg=20), (0, 0, 0)), (0.27, 0.392, 2.003)), mat("Glow", "4FA3A8"))
    put(rbox((1.10, 0.13, 0.016), (0, 0.360, 1.895), 0.005), GUN); put(rbox((1.02, 0.035, 0.008), (0, 0.335, 1.885), 0), LIT)
    return root


def label(body, loc, size, m, parent, yaw=0.0):
    return text(body, loc, size, m, parent, (90, 0, math.degrees(yaw)), 0.003)


def seed_sack(root, x, y, z, rnd):
    """A filled jute sack standing on its base: bulging sides, gathered neck tied with twine, stencilled band."""
    prof = [(0, 0), (0.17, 0.0), (0.205, 0.05), (0.215, 0.13), (0.195, 0.23), (0.130, 0.31), (0.055, 0.345), (0.045, 0.36), (0.075, 0.40), (0.088, 0.43), (0.05, 0.425), (0, 0.40)]
    bm = lathe(prof, seg=30)
    for v in bm.verts:
        a = math.atan2(v.co.y, v.co.x); k = max(0, (v.co.z - 0.2) / 0.2); v.co.x *= 1 + 0.10 * k * math.cos(9 * a) + 0.03 * math.sin(3 * a + x); v.co.y *= 0.9 + 0.10 * k * math.cos(9 * a) + 0.03 * math.cos(2 * a + x)
    obj("Seed sack", moved(bm, (x, y, z)), mat("Cloth", "A58A5E"), root); obj("Sack twine", moved(lathe([(0.048, -0.008), (0.060, 0), (0.048, 0.008), (0.040, 0), (0.048, -0.008)], seg=18), (x, y, z + 0.352)), mat("Cloth", "D8C08A"), root)


def canister(root, x, y, z, body, light):
    """A nutrient bottle: rolled shoulders, neck ring, valve cap and a lit level band."""
    obj("Canister", lathe([(0, 0), (0.075, 0), (0.088, 0.012), (0.088, 0.255), (0.075, 0.295), (0.040, 0.315), (0.040, 0.335), (0, 0.335)], (x, y, z), 24), body, root)
    obj("Canister ring", lathe([(0.040, 0), (0.050, 0.004), (0.050, 0.020), (0.040, 0.024)], (x, y, z + 0.312), 20), mat("Steel", "A9AFB6"), root); obj("Canister valve", rbox((0.07, 0.016, 0.018), (x, y, z + 0.35), 0.005), mat("Rubber", "B5492A"), root); obj("Canister band", cyl(0.0888, 0.012, (x, y, z + 0.225), 24), light, root)


def seedling_rack(root, x, y):
    """Where the next crop is started: a propagation rack of cell trays under light bars, facing -Y, 1 m wide, 1.9 m high."""
    GUN, ALU, TRAY, DIRT = mat("Metal", SLATE), mat("Steel", "B4B8BC"), mat("Rubber", "23262B"), mat("Clay", "3A281D"); rnd = random.Random(8); W, D = 1.04, 0.46
    for sx in (-1, 1):
        for sy in (-1, 1): obj("Rack leg", rbox((0.035, 0.035, 1.88), (x + sx * W / 2, y + sy * D / 2, 0.97), 0.006), GUN, root); obj("Castor", cyl(0.032, 0.022, (x + sx * W / 2, y + sy * D / 2, 0.032), 16, rot=Matrix.Rotation(math.pi / 2, 3, "Y")), TRAY, root)
    for i, z in enumerate((0.38, 0.86, 1.34)):
        obj("Rack shelf", rbox((W, D, 0.024), (x, y, z), 0.006), ALU, root); obj("Rack lip", rbox((W, 0.012, 0.05), (x, y - D / 2 - 0.012, z + 0.012), 0.004), GUN, root)
        obj("Rack light", rbox((W - 0.12, 0.05, 0.022), (x, y, z + 0.445), 0.006), GUN, root); obj("Rack diode", rbox((W - 0.16, 0.03, 0.006), (x, y, z + 0.432), 0), mat("Glow", "FFDDEA"), root)
        for t in range(2):
            tx = x - 0.255 + t * 0.51; obj("Tray", rbox((0.47, 0.36, 0.045), (tx, y, z + 0.036), 0.008), TRAY, root)
            for c in range(4):
                for r in range(3):
                    px, py = tx - 0.168 + c * 0.112, y - 0.112 + r * 0.112; obj("Cell", rbox((0.094, 0.094, 0.012), (px, py, z + 0.058), 0.004), DIRT, root)
                    kind = ("Lettuce", "Tomato", "Lettuce")[i]
                    if rnd.random() < 0.88: plant_copy(kind, "Bud", root, (px, py, z + 0.062), rnd.uniform(0.62, 0.9), rnd.uniform(0, 6.28), keep=0.3)
    obj("Rack top", rbox((W + 0.05, D + 0.05, 0.03), (x, y, 1.915), 0.008), GUN, root); obj("Rack sign", rbox((0.50, 0.016, 0.075), (x, y - D / 2 - 0.028, 1.885), 0.004), mat("Mat", OLIVE), root); text("SEEDLINGS", (x, y - D / 2 - 0.037, 1.885), 0.05, mat("Mat", CREAM), root)


def reserve_tank(root, x, y, title, level):
    """An insulated reserve tank facing +Y: quilted jacket, webbing straps, a sight tube with its scale, valves on the dome."""
    put, say = putter(root, spot(x, y, 0, 180)); rbox = lean_box; GUN, STEEL, RUB, CARD, TEAL = mat("Metal", SLATE), mat("Steel", "A9AFB6"), mat("Rubber", "23262B"), mat("Mat", CREAM), mat("Mat", "2C7C82")
    for k in range(4):
        a = math.pi * (k + 0.5) / 2; px, py = 0.33 * math.cos(a), 0.33 * math.sin(a); put(rbox((0.055, 0.055, 0.22), (px, py, 0.125), 0.008), GUN); put(cyl(0.055, 0.018, (px, py, 0.010), 14), RUB)
    put(lathe([(0, 0.15), (0.20, 0.155), (0.36, 0.20), (0.405, 0.235), (0.405, 0.285), (0.385, 0.29)], seg=36), GUN); jacket(put, (0, 0), 0.402, 0.285, 1.955, 14, 7, mat("Cloth", "D9D3C6"))
    put(lathe([(0.385, 1.95), (0.405, 1.955), (0.405, 1.995), (0.385, 2.05), (0.30, 2.125), (0.17, 2.165), (0, 2.17)], seg=36), GUN); flange(put, (0, 0, 2.185), 0.13, n=8, thick=0.014); put(lathe([(0, 2.20), (0.05, 2.20), (0.05, 2.225), (0, 2.225)], seg=16), STEEL)
    for z in (0.5235, 1.0007, 1.4778):      # the webbing lies in the stitched grooves
        put(lathe([(0.397, z - 0.024), (0.407, z - 0.022), (0.407, z + 0.022), (0.397, z + 0.024)], seg=42), mat("Cloth", "35424A")); put(moved(turned(rbox((0.075, 0.018, 0.062), (0, -0.411, 0), 0.005), (0, 0, -38)), (0, 0, z)), STEEL); put(moved(turned(rbox((0.045, 0.008, 0.030), (0, -0.420, 0), 0.003), (0, 0, -38)), (0, 0, z)), RUB)
    sx = 0.13; board = -0.420
    put(rbox((0.105, 0.012, 1.50), (sx + 0.008, board, 1.12), 0.003), CARD)
    for z in (0.40, 1.84): put(rbox((0.050, 0.050, 0.05), (sx - 0.02, board - 0.020, z), 0.006), STEEL)
    put(pipe([(sx - 0.02, board - 0.026, 0.42), (sx - 0.02, board - 0.026, 1.82)], 0.0115, 10), mat("Glass", "DCEBE8")); put(pipe([(sx - 0.02, board - 0.026, 0.42), (sx - 0.02, board - 0.026, 0.42 + 1.40 * level)], 0.0085, 10), mat("Glow", "246474"))
    for k in range(29): put(rbox((0.026 if k % 4 == 0 else 0.014, 0.002, 0.0035), (sx + 0.022 if k % 4 == 0 else sx + 0.016, board - 0.0065, 0.42 + k * 0.05), 0), RUB)
    for k in range(1, 7, 2): say("%d" % (k * 80), (sx + 0.043, board - 0.0065, 0.42 + k * 0.2 + 0.018), 0.017, RUB)
    put(rbox((0.24, 0.010, 0.175), (-0.10, -0.4130, 1.245), 0.004), TEAL); say("RESERVE", (-0.10, -0.4188, 1.292), 0.034, CARD); say(title, (-0.10, -0.4188, 1.232), 0.075, CARD); say("560 L", (-0.10, -0.4188, 1.182), 0.022, CARD)
    put(pipe(bend((sx - 0.02, -0.40, 0.40), (sx - 0.02, -0.385, 0.24), (sx - 0.02, -0.25, 0.20), 0.03), 0.010, 8), STEEL)


def photo(put, x, y, z, w, h, sky, ground, frame, sun=None, lean=0.0):
    """A framed snapshot: a sky, a ridge line and perhaps a sun."""
    rbox = lean_box; p = lambda bm: moved(turned(bm, (0, lean, 0)), (x, y, z)); put(p(rbox((w, 0.010, h), (0, 0, 0), 0.003)), frame); put(p(rbox((w - 0.02, 0.003, h - 0.02), (0, -0.0055, 0), 0)), mat("Mat", "F2EFE6")); a, b = w / 2 - 0.018, h / 2 - 0.018
    put(p(rbox((2 * a, 0.002, 2 * b), (0, -0.0076, 0), 0)), mat("Mat", sky)); bm = bmesh.new(); top = [bm.verts.new((-a + 2 * a * k / 9, -0.0098, -b * 0.25 + b * 0.35 * math.sin(k * 1.7 + x * 9) * (0.4 + 0.6 * math.sin(k * 0.6)))) for k in range(10)]; bm.faces.new(top + [bm.verts.new((a, -0.0098, -b)), bm.verts.new((-a, -0.0098, -b))]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if sum(f.normal.y for f in bm.faces) > 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    put(p(bm), mat("Mat", ground))
    if sun: put(p(moved(turned(cyl(b * 0.24, 0.0015, (0, 0, 0), 12), (90, 0, 0)), (a * 0.4, -0.0092, b * 0.45))), mat("Mat", sun))


def berth(root):
    """The crew's bunk, built like a ship's cabin: a timber case with a rounded opening, quilted walls, drawers underneath."""
    from mathutils import noise
    put, say = putter(root, spot(-3.02, 3.385)); rbox = lean_box; rnd = random.Random(12)
    STAVE, WOOD, DWOOD, IVY, GUN, STEEL, RUB = mat("Stave", "B3966F"), mat("Wood", "B3966F"), mat("Wood", "826B50"), mat("Mat", IVORY), mat("Metal", SLATE), mat("Steel", "A9AFB6"), mat("Rubber", "23262B")
    QUILT, SHEET, WOOL, CARD, TEAL, LIT = mat("Cloth", "D9D3C6"), mat("Cloth", "E4E2DC"), mat("Cloth", "35686D"), mat("Mat", CREAM), mat("Mat", "2C7C82"), mat("Glow", "FFE3BE")
    # Case: recessed plinth, staved ends, a pale roof with a timber rim.
    put(rbox((2.18, 0.92, 0.09), (0, 0.03, 0.045), 0.005), RUB); put(rbox((2.22, 0.94, 0.30), (0, 0.035, 0.24), 0.006), DWOOD)
    for sx in (-1, 1):
        for k in range(6): put(rbox((0.045, 0.1635, 1.575), (sx * 1.130, -0.4165 + k * 0.1665, 0.878), 0.006), STAVE)
    put(rbox((2.30, 1.00, 0.030), (0, 0.005, 1.683), 0.008), IVY); put(rbox((2.21, 0.96, 0.020), (0, 0.01, 1.600), 0.004), IVY); put(rbox((2.21, 0.020, 1.20), (0, 0.495, 1.08), 0.003), IVY)
    # Three drawers with a finger slot, brass-lipped.
    for k in range(3):
        x = -0.725 + k * 0.725; put(rbox((0.705, 0.022, 0.235), (x, -0.453, 0.242), 0.006), WOOD); put(rbox((0.16, 0.006, 0.034), (x, -0.4655, 0.300), 0.002), RUB); put(rbox((0.17, 0.014, 0.007), (x, -0.470, 0.281), 0.002), STEEL); put(rbox((0.080, 0.003, 0.026), (x - 0.27, -0.465, 0.315), 0.001), CARD); say(("CLOTHES", "BOOTS", "SPARE")[k], (x - 0.27, -0.4672, 0.315), 0.013, RUB)
    # Face frame: one board with a rounded opening.
    X, Z0, Z1, C, H0, H1, HX = 1.153, 0.375, 1.698, 0.17, 0.485, 1.545, 1.045; bm = bmesh.new(); inner = []
    for cx, cz, a0 in ((HX - C, H1 - C, 0), (-HX + C, H1 - C, 90), (-HX + 0.06, H0 + 0.06, 180), (HX - 0.06, H0 + 0.06, 270)):
        rr = C if a0 < 180 else 0.06; inner += [(cx + rr * math.cos(math.radians(a0 + 90 * q / 8)), cz + rr * math.sin(math.radians(a0 + 90 * q / 8))) for q in range(9)]
    def outer(p):      # the same direction, out to the board's edge
        mx, mz = 0, (Z0 + Z1) / 2; dx, dz = p[0] - mx, p[1] - mz; t = min(X / abs(dx) if abs(dx) > 1e-6 else 9e9, ((Z1 - mz) / dz if dz > 0 else (Z0 - mz) / dz) if abs(dz) > 1e-6 else 9e9); return (mx + dx * t, mz + dz * t)
    pts = []
    for i, p in enumerate(inner): pts.append((p, outer(p)))
    cnr = [(X, Z1), (-X, Z1), (-X, Z0), (X, Z0)]; n = len(pts); rim = 0.007
    loops = []
    for y, ins in ((-0.478, 0), (-0.503, 0), (-0.510, rim)): loops.append([bm.verts.new((p[0] * (1 + ins / HX), y, p[1] + (ins if p[1] > 1 else -ins))) for p, o in pts])
    face = [bm.verts.new((o[0], -0.510, o[1])) for p, o in pts]; back = [bm.verts.new((o[0], -0.478, o[1])) for p, o in pts]
    for a, b in zip(loops, loops[1:]):
        for i in range(n): k = (i + 1) % n; bm.faces.new((a[i], a[k], b[k], b[i]))
    for i in range(n):
        k = (i + 1) % n; q = [loops[2][i], loops[2][k], face[k], face[i]]; o0, o1 = pts[i][1], pts[k][1]
        gap = next((c for c in cnr if abs(o0[0] - o1[0]) > 1e-4 and abs(o0[1] - o1[1]) > 1e-4 and (abs(c[0] - o0[0]) < 1e-4 or abs(c[1] - o0[1]) < 1e-4) and (abs(c[0] - o1[0]) < 1e-4 or abs(c[1] - o1[1]) < 1e-4)), None)
        if gap: v = bm.verts.new((gap[0], -0.510, gap[1])); w = bm.verts.new((gap[0], -0.478, gap[1])); bm.faces.new(q[:3] + [v] + q[3:]); bm.faces.new((face[i], v, w, back[i])); bm.faces.new((v, face[k], back[k], w))
        else: bm.faces.new(q); bm.faces.new((face[i], face[k], back[k], back[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); put(bm, WOOD)
    put(rbox((0.34, 0.006, 0.060), (-0.70, -0.5125, 1.622), 0.002), TEAL); say("CREW 01", (-0.70, -0.5160, 1.622), 0.038, CARD)
    for x in (-1.09, 1.09):
        for z in (0.43, 1.05, 1.64): put(cyl(0.009, 0.006, (x, -0.512, z), 8, Matrix.Rotation(math.pi / 2, 3, "X")), STEEL)
    # Inside: quilted back and ends, a lamp strip behind the head of the frame.
    def padded(M, w, h, nx, nz, d=0.030):
        s = 4; b = bmesh.new(); g = [[b.verts.new(M @ Vector((-w / 2 + w * i / (nx * s), -0.004 - d * (abs(math.sin(math.pi * i / s)) * abs(math.sin(math.pi * j / s))) ** 0.42, -h / 2 + h * j / (nz * s)))) for i in range(nx * s + 1)] for j in range(nz * s + 1)]
        for j in range(nz * s):
            for i in range(nx * s): b.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
        put(b, QUILT)
    padded(spot(0, 0.482, 1.045), 2.18, 1.06, 8, 4); padded(spot(-1.104, 0.0, 1.045, 90), 0.94, 1.06, 4, 4); padded(spot(1.104, 0.0, 1.045, -90), 0.94, 1.06, 4, 4)
    put(rbox((1.90, 0.030, 0.014), (0, -0.440, 1.581), 0), LIT); put(rbox((1.96, 0.012, 0.045), (0, -0.462, 1.568), 0.002), GUN)
    # Bed: mattress, a sheet, a rumpled wool blanket turned back at the head, a pillow that has been slept on.
    bm = rbox((2.17, 0.90, 0.145), (0, 0.0, 0.445), 0.045); slant = lambda v: v.co.x + 0.33 - 0.156 * (v.co.y + 0.468)      # > 0 under the blanket
    for d in (0.0, 0.05): bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(d - 0.33, -0.468, 0), plane_no=Vector((1, -0.156, 0)).normalized())
    for v in bm.verts:      # there the mattress sinks 15 mm and draws in, so that it never shows through
        if slant(v) > 0.04 and v.co.z > 0.45: v.co.z -= 0.015; v.co.y += 0.014 if v.co.y < -0.35 else 0
    put(bm, SHEET, "Mattress")
    def rumple(x, y): return 0.020 * noise.noise(Vector((x * 2.3, y * 3.1, 4))) + 0.050 * (0.32 - abs(noise.noise(Vector((x * 2.6 + y * 3.6, y * 2.0 - x * 1.9, 9))))) ** 3 * 12 + 0.030 * (0.30 - abs(noise.noise(Vector((x * 4.6 - y * 3.0, y * 4.4 + x * 1.2, 21))))) ** 3 * 14 + 0.007 * noise.noise(Vector((x * 11, y * 10, 2)))
    bm = bmesh.new(); g = []; nx, ny = 50, 27
    for i in range(nx + 1):
        row = []; s = i / nx
        for j in range(ny + 1):
            t = j / ny; edge = -0.36 + 0.13 * t + 0.03 * math.sin(t * 7); x = edge + (1.075 - edge) * s; y = -0.468 + 0.915 * t; z = 0.536 + max(-0.006, min(0.05, rumple(x, y))); fold = max(0, 1 - s / 0.10)
            z += 0.030 * math.sin(min(1, s / 0.05) * math.pi / 2) * fold + 0.004 * fold
            if t < 0.10: k = 1 - t / 0.10; z -= 0.058 * k ** 2.2; y -= 0.004 * math.sin(x * 16) * k
            if s < 0.155: z -= 0.013      # under the cuff
            if s == 0: z = 0.519
            row.append(bm.verts.new((x, y, z)))
        g.append(row)
    for a, b in zip(g, g[1:]):
        for j in range(ny): bm.faces.new((a[j], b[j], b[j + 1], a[j + 1]))
    from mathutils.bvhtree import BVHTree
    bm.normal_update(); lies = BVHTree.FromBMesh(bm); put(bm, WOOL, "Blanket")
    bm = bmesh.new(); g = []      # the sheet's cuff, laid on the blanket itself
    for i in range(12):
        row = []
        for j in range(2 * ny + 1):
            t = j / (2 * ny); edge = -0.36 + 0.13 * t + 0.03 * math.sin(t * 7); x = edge - 0.022 + 0.172 * i / 11; y = -0.466 + 0.911 * t; hit = lies.ray_cast(Vector((max(x, edge + 0.004), y, 2)), Vector((0, 0, -1)))[0]
            row.append(bm.verts.new((x, y - 0.010 * max(0, 1 - t / 0.13), 0.519 if i == 0 else (hit.z if hit else 0.536) + (0.012 if i < 11 else 0.008) + 0.012 * max(0, 1 - t / 0.13))))
        g.append(row)
    for a, b in zip(g, g[1:]):
        for j in range(2 * ny): bm.faces.new((a[j], b[j], b[j + 1], a[j + 1]))
    put(bm, SHEET, "Cuff")
    put(moved(turned(cushion((0.38, 0.66, 0.15), 0.45, 30, 12, 0.10, 3), (0, -6, 4)), (-0.82, 0.02, 0.575)), mat("Cloth", "E4E2DC")); put(moved(turned(cushion((0.30, 0.42, 0.11), 0.5, 28, 10, 0.10, 8), (0, -28, -9)), (-0.955, 0.13, 0.655)), mat("Cloth", "B9A47C"))
    # Shelf along the back with books, a mug, pictures; a net pocket at the feet; a reading lamp.
    put(rbox((1.50, 0.135, 0.022), (-0.18, 0.392, 1.135), 0.005), WOOD); put(rbox((1.50, 0.012, 0.045), (-0.18, 0.322, 1.150), 0.004), WOOD)
    for x in (-0.90, 0.54): put(rbox((0.018, 0.12, 0.055), (x, 0.395, 1.098), 0.004), STEEL)
    x = -0.62
    for k in range(11):
        w, h = rnd.uniform(0.016, 0.034), rnd.uniform(0.150, 0.205); lean = 13 if k == 10 else 0; c = ("8E4A32", "2F5F66", CREAM, "35424A", "D9A421", "59624A", CREAM, "8E4A32", "2C3036", "5C6F73", "8E4A32")[k]; x += w / 2 + (0.030 if lean else 0)
        put(moved(turned(rbox((w, 0.108, h), (0, 0, h / 2), 0.003), (0, lean, 0)), (x, 0.388, 1.147)), mat("Mat", c)); put(moved(turned(rbox((w + 0.001, 0.004, 0.010), (0, -0.0535, h * 0.80), 0), (0, lean, 0)), (x, 0.388, 1.147)), CARD); x += w / 2 + 0.0015
    put(moved(lathe([(0, 0), (0.030, 0), (0.034, 0.006), (0.036, 0.078), (0.033, 0.078), (0.031, 0.010), (0, 0.010)], seg=20), (0.03, 0.385, 1.147)), IVY); put(pipe([(0.064, 0.385, 1.205), (0.088, 0.385, 1.200), (0.088, 0.385, 1.172), (0.062, 0.385, 1.165)], 0.0045, 6), IVY)
    photo(put, 0.21, 0.395, 1.225, 0.15, 0.115, "7FA3B5", "59624A", DWOOD, "F2EFE6", lean=0); photo(put, 0.40, 0.400, 1.240, 0.12, 0.145, "D9A07C", "8E4A32", GUN, "F2EFE6")
    photo(put, -0.80, 0.436, 1.360, 0.16, 0.115, "7FA3B5", "5C6F73", CARD, None, 3); photo(put, 0.72, 0.436, 1.330, 0.13, 0.17, CREAM, "59624A", CARD, "A8392B", -2)
    for x0, x1, z0, z1 in ((0.05, 0.62, 0.74, 1.02),):      # net pocket
        put(pipe([(x0, 0.430, z1), (x0 + 0.03, 0.375, z1 - 0.005), ((x0 + x1) / 2, 0.350, z1 - 0.022), (x1 - 0.03, 0.375, z1 - 0.005), (x1, 0.430, z1)], 0.008, 8), mat("Cloth", "35424A"))
        def on_net(u, v): b = 1 - (2 * u - 1) ** 4; return Vector((x0 + (x1 - x0) * u, 0.436 - 0.080 * b * (0.55 + 0.45 * v), z0 + (z1 - z0) * v - 0.020 * b * v))
        for q in range(-6, 14):
            for s in (1, -1):
                run = [(u, v) for u, v in ((q / 14 + 0.5 * v if s > 0 else q / 14 + 0.5 - 0.5 * v, v) for v in [k / 7 for k in range(8)]) if 0 <= u <= 1]
                if len(run) > 1: put(pipe([on_net(*r) for r in run], 0.0016, 3), mat("Cloth", "35424A"))
        put(moved(turned(rbox((0.17, 0.014, 0.24), (0, 0, 0), 0.006), (0, 6, 0)), (0.22, 0.405, 0.875)), mat("Plastic", "1A2226")); put(moved(turned(cushion((0.20, 0.06, 0.13), 0.6, 20, 8, 0.10, 2), (0, 0, 0)), (0.46, 0.398, 0.825)), mat("Cloth", "B5622F"))
    L = Vector((-1.055, 0.30, 1.30)); put(cyl(0.032, 0.014, L, 16, Matrix.Rotation(math.pi / 2, 3, "Y")), GUN); put(pipe([L, L + Vector((0.05, 0, 0.01)), L + Vector((0.10, -0.03, 0.05)), L + Vector((0.15, -0.06, 0.05)), L + Vector((0.18, -0.08, 0.02))], 0.006, 8), GUN)
    put(moved(turned(lathe([(0.012, 0.05), (0.020, 0.045), (0.038, 0.0), (0.035, 0.0), (0.016, 0.040)], seg=20), (24, 24, 0)), L + Vector((0.195, -0.09, -0.025))), TEAL); put(moved(cushion((0.045, 0.045, 0.012), 1.0, 12, 6), L + Vector((0.203, -0.098, -0.020))), LIT)
    # Roof lining: thin battens and an air vent. Foot wall: a peg rail with a bag, a calendar and a drawing from home.
    for x in (-0.66, -0.22, 0.22, 0.66): put(rbox((0.034, 0.87, 0.012), (x, 0.035, 1.585), 0.003), WOOD)
    put(lathe([(0.075, 1.590), (0.075, 1.580), (0.066, 1.574), (0.050, 1.580)], (-0.44, 0.10, 0), 24), GUN); put(lathe([(0.030, 1.590), (0.030, 1.576), (0, 1.574)], (-0.44, 0.10, 0), 16), GUN)
    pin, tell = putter(root, spot(-3.02, 3.385) @ spot(1.0665, 0, 0, -90)); pin(rbox((0.80, 0.016, 0.055), (-0.04, 0, 1.075), 0.004), WOOD)
    for x in (-0.36, -0.20, -0.04): pin(pipe([(x, 0, 1.075), (x, -0.030, 1.077), (x, -0.050, 1.090)], [0.008, 0.007, 0.010], 8), WOOD)
    pin(moved(cushion((0.19, 0.070, 0.27), 0.6, 20, 10, 0.12, 5), (-0.20, -0.043, 0.865)), mat("Cloth", "5C6F73")); pin(pipe([(-0.215, -0.040, 0.985), (-0.202, -0.040, 1.090), (-0.185, -0.040, 0.985)], 0.004, 6), mat("Cloth", "B9A47C"))
    pin(rbox((0.235, 0.004, 0.27), (0.12, 0.0, 1.285), 0), CARD); pin(rbox((0.235, 0.002, 0.050), (0.12, -0.0035, 1.395), 0), TEAL); tell("PLAN", (0.12, -0.0050, 1.395), 0.030, CARD)
    for k in range(20): pin(rbox((0.030, 0.0015, 0.030), (0.036 + (k % 5) * 0.042, -0.0030, 1.340 - k // 5 * 0.044), 0), TEAL if k == 12 else mat("Mat", "CFC6B4"))
    photo(pin, -0.24, 0.0, 1.290, 0.21, 0.16, "7FA3B5", "59624A", WOOD, "D9A421", -3)
    # Outer end, towards the shop: the staves sit in a frame, with a vent, a notice and a towel on its rail.
    pin, tell = putter(root, spot(-3.02, 3.385) @ spot(1.1520, 0.0, 0, 90))
    for x in (-0.455, 0.455): pin(rbox((0.075, 0.020, 1.555), (x, -0.008, 0.880), 0.004), WOOD)
    for z, h in ((1.622, 0.075), (0.905, 0.060), (0.140, 0.075)): pin(rbox((0.833, 0.018, h), (0, -0.007, z), 0.004), WOOD)
    pin(rbox((0.34, 0.012, 0.150), (-0.19, -0.005, 1.480), 0.004), GUN); pin(rbox((0.31, 0.002, 0.120), (-0.19, -0.0120, 1.480), 0), RUB)
    for k in range(6): pin(moved(turned(rbox((0.31, 0.013, 0.003), (0, 0, 0), 0), (32, 0, 0)), (-0.19, -0.0165, 1.430 + k * 0.020)), STEEL)
    pin(rbox((0.30, 0.007, 0.150), (-0.19, -0.004, 1.290), 0.002), TEAL); tell("BUNK 1", (-0.19, -0.0080, 1.318), 0.052, CARD); tell("SHHH, CREW ASLEEP", (-0.19, -0.0080, 1.258), 0.024, CARD)
    for x in (0.03, 0.39): pin(rbox((0.022, 0.050, 0.030), (x, -0.024, 1.470), 0.004), GUN)
    pin(pipe([(0.03, -0.040, 1.470), (0.39, -0.040, 1.470)], 0.0075, 10), STEEL)
    bm = bmesh.new(); g = []      # the towel, folded over its rail
    for j, (y, z) in enumerate(((-0.022, 1.20), (-0.024, 1.35), (-0.030, 1.468), (-0.034, 1.479), (-0.040, 1.482), (-0.047, 1.479), (-0.051, 1.468), (-0.053, 1.33), (-0.054, 1.17), (-0.053, 1.05))): g.append([bm.verts.new((0.075 + 0.27 * i / 12, y + (0.004 * math.sin(i * 1.25 + 0.4) * min(1, abs(1.48 - z) * 5)), z)) for i in range(13)])
    for a, b in zip(g, g[1:]):
        for i in range(12): bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=0.004); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); pin(bm, QUILT, "Towel")
    for z in (1.10, 1.125): pin(rbox((0.262, 0.0015, 0.010), (0.21, -0.0605, z), 0), TEAL)
    # Curtain, gathered at the foot on its rail.
    put(pipe([(-1.09, -0.405, 1.520), (1.09, -0.405, 1.520)], 0.0085, 10), STEEL)
    bm = bmesh.new(); g = []; cols = 66
    for j in range(11):
        v = j / 10; row = []; pinch = 1 - 0.34 * math.exp(-((v - 0.42) / 0.17) ** 2)
        for i in range(cols + 1):
            u = i / cols; p = u * 9 * 2 * math.pi; x = 1.035 - 0.43 * (1 - u) * pinch + 0.010 * math.sin(p * 2 + v * 1.4); y = -0.405 + (0.030 + 0.010 * math.sin(u * 17)) * (0.55 + 0.6 * (1 - v)) * pinch * math.sin(p + 0.5 * math.sin(v * 3 + u * 5)); row.append(bm.verts.new((x, y, 0.590 + 0.915 * v + 0.006 * math.sin(p) * (1 - v))))
        g.append(row)
    for a, b in zip(g, g[1:]):
        for i in range(cols): bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=0.004); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); put(bm, mat("Cloth", "8FA3A0"), "Curtain")
    for k in range(9): put(pipe([(0.62 + k * 0.05, -0.405 + 0.014 * math.cos(q), 1.517 + 0.014 * math.sin(q)) for q in [m * math.pi / 5 for m in range(10)]], 0.0022, 5, True), STEEL)
    put(pipe([(0.70, -0.448, 0.955), (0.82, -0.455, 0.940), (0.95, -0.452, 0.945), (1.045, -0.42, 0.985)], 0.011, 8), mat("Cloth", "B9A47C"))


def screen_page(root, M, w, h, title, kind, seed=1):
    """A thin display facing -Y in the frame M: housing, black glass, one page of plain, dim figures."""
    rnd = random.Random(seed); put, _ = putter(root, M); rbox = lean_box; CY, WH, AM, DM = mat("Glow", "3E9AA6"), mat("Glow", "C6D2D3"), mat("Glow", "D9963E"), mat("Glow", "16343A")
    put(rbox((w, 0.022, h), (0, 0, 0), 0.007), mat("Metal", SLATE)); put(rbox((w * 0.55, 0.030, h * 0.55), (0, 0.020, 0), 0.010), mat("Metal", SLATE)); put(rbox((w - 0.014, 0.003, h - 0.014), (0, -0.0110, 0), 0), mat("Plastic", "0A1216"))
    def bar(x, z, a, b, m, t=0.0): put(moved(turned(rbox((a, 0.0008, b), (0, 0, 0), 0), (0, -t, 0)), (x, -0.0131, z)), m)
    def word(s, x, z, size, m, al="LEFT"): text(s, (x, -0.0140, z), size, m, root, depth=0, align=al).data.transform(M)
    a, b = w / 2 - 0.022, h / 2 - 0.022; word(title, -a, b - 0.006, 0.019, WH); word("LIVE", a, b - 0.006, 0.014, CY, "RIGHT"); bar(0, b - 0.023, 2 * a, 0.0016, CY)
    if kind == "tanks":      # the three vessels of this room, and the week's use
        for k, (n, q) in enumerate((("TANK", 0.86), ("RES A", 0.78), ("RES B", 0.52))):
            x = -a + 0.045 + k * 0.095; H = 2 * b - 0.085; z0 = -b + 0.024
            for z in (z0, z0 + H): bar(x, z, 0.062, 0.0018, CY)
            for s in (-1, 1): bar(x + s * 0.031, z0 + H / 2, 0.0018, H, CY)
            bar(x, z0 + H * q / 2 + 0.002, 0.052, H * q - 0.006, mat("Glow", "246474") if q > 0.6 else AM); word(n, x, -b + 0.008, 0.013, WH, "CENTER"); word("%d%%" % (q * 100), x, z0 + H * q + 0.013, 0.014, WH, "CENTER")
        x0 = -a + 0.31; W = a - x0
        for k in range(4): bar(x0 + W / 2, -b + 0.024 + k * 0.055, W, 0.0009, DM)
        for k in range(14): q = rnd.uniform(0.35, 0.95); bar(x0 + W * (k + 0.5) / 14, -b + 0.024 + 0.16 * q / 2, W / 14 * 0.55, 0.16 * q, CY if k != 9 else AM)
        word("LITRES A DAY", x0, -b + 0.008, 0.012, WH); word("DRINK 2.4  WASH 6.0  GARDEN 14.5", x0, b - 0.050, 0.0135, WH)
    elif kind == "chart":
        for k in range(5): bar(0, -b + 0.018 + (2 * b - 0.075) * k / 4, 2 * a, 0.0009, DM)
        for m, base in ((AM, 0.62), (CY, 0.36)):
            p = None; n = 18
            for k in range(n + 1):
                q = Vector((-a + 2 * a * k / n, -b + 0.018 + (2 * b - 0.075) * (base + 0.26 * math.sin(k * 0.62 + base * 3) + rnd.uniform(-0.03, 0.03))))
                if p: e = q - p; bar((p.x + q.x) / 2, (p.y + q.y) / 2, e.length + 0.001, 0.0024, m, -math.degrees(math.atan2(e.y, e.x)) * -1)
                p = q
        word("OUTSIDE  -61 C", -a, -b + 0.004, 0.0125, WH); word("INSIDE  21 C", a, -b + 0.004, 0.0125, WH, "RIGHT")
    else:
        for k, (s, m) in enumerate((("CHECK FILTER 3", CY), ("WATER LETTUCE", CY), ("SEAL WALK 14:00", AM), ("CALL HOME 19:30", CY), ("DUST THE PANELS", DM))):
            z = b - 0.048 - k * 0.039; bar(-a + 0.007, z, 0.012, 0.012, m); word(s, -a + 0.024, z, 0.0165, WH if m != DM else CY); bar(0, z - 0.019, 2 * a, 0.0008, DM)


def keycap(w, d, h, at):
    bm = rbox((w, d, h), (0, 0, 0), 0)
    for v in bm.verts:
        if v.co.z > 0: v.co.x -= math.copysign(0.0024, v.co.x); v.co.y = v.co.y * 0.76 + 0.001
    return moved(bm, at)


def work_desk(root):
    """The desk under the window, facing +X: planked top on a steel frame, drawers, three displays on one arm, lamp and clutter."""
    M = spot(-3.772, 0, 0, 90); put, say = putter(root, M); rbox = lean_box; rnd = random.Random(6)
    WOOD, GUN, STEEL, RUB, IVY, CARD, TEAL, DARK = mat("Wood", "B3966F"), mat("Metal", SLATE), mat("Steel", "A9AFB6"), mat("Rubber", "23262B"), mat("Mat", IVORY), mat("Mat", CREAM), mat("Mat", "2C7C82"), mat("Mat", "2C3036")
    N = 11
    for k in range(N): put(rbox((1.88 / N - 0.0015, 0.79, 0.034), (-0.94 + 1.88 * (k + 0.5) / N, 0.012, 0.775), 0.004), WOOD if k % 3 else mat("Wood", "A68A63"))
    put(rbox((1.89, 0.018, 0.040), (0, -0.394, 0.773), 0.006), GUN); put(rbox((1.78, 0.045, 0.050), (0, -0.34, 0.731), 0.006), GUN); put(rbox((1.78, 0.045, 0.050), (0, 0.36, 0.731), 0.006), GUN)
    # Left trestle; right pedestal of drawers; perforated back; cable tray, plugs and leads.
    for y in (-0.33, 0.34): put(rbox((0.045, 0.045, 0.70), (-0.86, y, 0.365), 0.006), GUN); put(cyl(0.026, 0.014, (-0.86, y, 0.009), 12), RUB)
    put(rbox((0.040, 0.64, 0.040), (-0.86, 0.005, 0.12), 0.006), GUN)
    put(rbox((0.40, 0.70, 0.62), (0.70, 0.005, 0.395), 0.008), IVY); put(rbox((0.37, 0.64, 0.075), (0.70, 0.015, 0.045), 0.003), RUB)
    for k, (z, h) in enumerate(((0.625, 0.135), (0.460, 0.175), (0.230, 0.265))):
        put(rbox((0.385, 0.020, h - 0.008), (0.70, -0.355, z), 0.006), IVY if k else TEAL); put(rbox((0.16, 0.022, 0.010), (0.70, -0.372, z + h / 2 - 0.028), 0.004), STEEL); put(rbox((0.07, 0.003, 0.024), (0.575, -0.3660, z + h / 2 - 0.035), 0), CARD)
    put(cyl(0.010, 0.006, (0.86, -0.366, 0.655), 10, Matrix.Rotation(math.pi / 2, 3, "X")), STEEL)
    put(rbox((1.32, 0.010, 0.36), (-0.18, 0.350, 0.52), 0.003), mat("Mat", "5C6F73"))
    for r in range(4):
        for c in range(19): put(rbox((0.036, 0.002, 0.008), (-0.80 + c * 0.0685, 0.3440, 0.42 + r * 0.065), 0), RUB)
    put(rbox((1.20, 0.10, 0.006), (-0.18, 0.285, 0.645), 0), GUN); [put(rbox((1.20, 0.006, 0.045), (-0.18, 0.285 + s * 0.05, 0.665), 0.001), GUN) for s in (-1, 1)]
    put(rbox((0.34, 0.055, 0.040), (0.05, 0.285, 0.670), 0.008), IVY)
    for k, c in enumerate(("23262B", "35424A", "23262B")): put(pipe([(-0.05 + k * 0.05, 0.28, 0.68), (-0.10 + k * 0.03, 0.25, 0.57 - k * 0.02), (-0.30 + k * 0.02, 0.27, 0.54 - k * 0.015), (-0.52, 0.29, 0.60), (-0.60 - k * 0.02, 0.30, 0.66)], 0.0055, 6), mat("Rubber", c))
    put(pipe([(-0.62, 0.30, 0.66), (-0.72, 0.31, 0.50), (-0.80, 0.33, 0.22), (-0.82, 0.38, 0.05)], 0.0075, 6), RUB)
    # Displays, low enough to leave the window free.
    put(rbox((0.11, 0.09, 0.012), (0, 0.33, 0.798), 0.004), GUN); put(pipe([(0, 0.33, 0.80), (0, 0.33, 1.09)], 0.017, 14), STEEL); put(pipe(bend((-0.60, 0.215, 1.010), (-0.34, 0.33, 1.010), (0, 0.33, 1.010), 0.08) + bend((0.02, 0.33, 1.010), (0.34, 0.33, 1.010), (0.60, 0.215, 1.010), 0.08), 0.013, 10), GUN); put(cyl(0.028, 0.045, (0, 0.33, 1.010), 16), GUN)
    put(rbox((0.05, 0.12, 0.05), (0, 0.27, 1.010), 0.008), GUN)
    screen_page(root, M @ spot(0, 0.195, 1.010, 0, -7), 0.70, 0.345, "WATER", "tanks", 2); screen_page(root, M @ spot(-0.625, 0.125, 0.995, 27, -7), 0.46, 0.300, "WEATHER", "chart", 5); screen_page(root, M @ spot(0.625, 0.125, 0.995, -27, -7), 0.46, 0.300, "TODAY", "list", 4)
    # Keyboard with its keys, mouse, notebook and pencil, tablet, mug, plant.
    K = spot(0.06, -0.225, 0.793, 0, 4); on = lambda bm, m: (bm.transform(K), put(bm, m)); on(rbox((0.45, 0.150, 0.014), (0, 0, 0.008), 0.005), GUN); key, soft, mark = mat("Rubber", "3A3F46"), mat("Rubber", "59636A"), TEAL
    for r in range(5):
        widths = ([1] * 13 + [1.9], [1.45] + [1] * 12 + [1.45], [1.75] + [1] * 11 + [2.15], [2.2] + [1] * 10 + [2.7], [1.3, 1.3, 1.3, 6.4, 1.3, 1.3, 1.0, 1.0])[r]; u = 0.430 / sum(widths); x = -0.215
        for q, wd in enumerate(widths): on(keycap(u * wd - 0.002, 0.0245, 0.0085, (x + u * wd / 2, 0.055 - r * 0.0268, 0.0190)), mark if (r, q) == (0, 0) else soft if wd != 1 else key); x += u * wd
    put(rbox((0.20, 0.17, 0.003), (0.415, -0.235, 0.7937), 0), DARK); put(moved(cushion((0.060, 0.102, 0.036), 0.8, 20, 8), (0.415, -0.23, 0.808)), IVY); put(rbox((0.005, 0.016, 0.006), (0.415, -0.262, 0.8245), 0.002), RUB)
    B = spot(0.70, -0.215, 0.793, -9); nb = lambda bm, m: (bm.transform(B), put(bm, m)); nb(rbox((0.150, 0.210, 0.003), (0, 0, 0.0015), 0.001), mat("Mat", "8E4A32")); nb(rbox((0.143, 0.203, 0.012), (0.001, 0, 0.009), 0.002), CARD); nb(rbox((0.150, 0.210, 0.003), (0, 0, 0.0165), 0.001), mat("Mat", "8E4A32")); nb(rbox((0.007, 0.212, 0.0195), (0.058, 0, 0.0092), 0.001), RUB); nb(pipe([(-0.03, -0.08, 0.0222), (0.01, 0.07, 0.0222)], 0.004, 6), mat("Mat", "D9A421"))
    B = spot(-0.62, -0.225, 0.793, 11); nb(rbox((0.150, 0.215, 0.004), (0, 0, 0.002), 0.001), DARK); nb(rbox((0.138, 0.196, 0.002), (0, -0.006, 0.0052), 0), CARD); nb(rbox((0.06, 0.018, 0.010), (0, 0.098, 0.008), 0.003), STEEL)
    for k in range(7): nb(rbox((0.080 - (k % 3) * 0.014, 0.0028, 0.0005), (0.010 - (k % 3) * 0.007, 0.060 - k * 0.020, 0.0066), 0), RUB); nb(rbox((0.007, 0.007, 0.0005), (-0.050, 0.060 - k * 0.020, 0.0066), 0), TEAL)
    x, y = -0.335, -0.195; put(lathe([(0, 0), (0.034, 0), (0.038, 0.006), (0.040, 0.092), (0.037, 0.093), (0.035, 0.010), (0, 0.010)], (x, y, 0.7925), 24), TEAL); put(cyl(0.0358, 0.002, (x, y, 0.868), 20), mat("Mat", "2C3036")); put(pipe(bend((x + 0.036, y, 0.866), (x + 0.070, y, 0.866), (x + 0.070, y, 0.838), 0.018) + bend((x + 0.070, y, 0.836), (x + 0.070, y, 0.815), (x + 0.034, y, 0.815), 0.018)[1:], 0.0052, 7), TEAL)
    x, y = -0.865, -0.01; put(lathe([(0, 0), (0.040, 0), (0.052, 0.078), (0.056, 0.080), (0.056, 0.092), (0.048, 0.092), (0.046, 0.074), (0, 0.074)], (x, y, 0.7925), 24), mat("Clay", "B5603F")); put(cyl(0.045, 0.006, (x, y, 0.868), 16), mat("Clay", "3A281D")); W = M @ Vector((x, y, 0.868)); plant_copy("Lettuce", "Bud", root, tuple(W), 0.95, 1.0, keep=0.3)
    # Lamp: weighted foot, two sprung arms, a shade over the notebook.
    x, y = 0.875, 0.22; put(lathe([(0, 0), (0.070, 0), (0.070, 0.014), (0.060, 0.022), (0.016, 0.026), (0.016, 0.045), (0, 0.045)], (x, y, 0.7925), 28), GUN); a, b, c = Vector((x, y, 0.835)), Vector((x + 0.005, y + 0.13, 1.17)), Vector((x - 0.035, y - 0.23, 1.30))
    for s in (-0.009, 0.009): d = Vector((s, 0, 0)); put(pipe([a + d, b + d], 0.0048, 8), STEEL); put(pipe([b + d, c + d], 0.0048, 8), STEEL)
    for p in (a, b, c): put(cyl(0.014, 0.036, p, 14, Matrix.Rotation(math.pi / 2, 3, "Y")), GUN)
    put(moved(turned(lathe([(0.016, 0.078), (0.026, 0.074), (0.034, 0.055), (0.068, 0.0), (0.065, 0.0), (0.030, 0.052), (0, 0.056)], seg=28), (-18, 14, 0)), c + Vector((-0.004, -0.030, -0.082))), TEAL); put(moved(cushion((0.052, 0.052, 0.05), 1.0, 14, 8), c + Vector((-0.005, -0.035, -0.062))), mat("Glow", "FFE3BE"))
    put(pipe([c, c + Vector((-0.004, -0.010, -0.03))], 0.012, 10), GUN)


def work_chair(root):
    """The console chair, turned to the desk: five-star base, sprung column, shaped seat, a curved mesh back on a spine."""
    put, say = putter(root, spot(-2.95, 0.15, 0, -90)); rbox = lean_box; GUN, STEEL, RUB, TEAL, NET = mat("Metal", SLATE), mat("Steel", "A9AFB6"), mat("Rubber", "23262B"), mat("Cloth", "35686D"), mat("Cloth", "35424A")
    for k in range(5):
        a = math.radians(18 + 72 * k); d = Vector((math.cos(a), math.sin(a), 0)); put(pipe([d * 0.03 + Vector((0, 0, 0.115)), d * 0.12 + Vector((0, 0, 0.108)), d * 0.285 + Vector((0, 0, 0.078))], [0.024, 0.021, 0.014], 10), STEEL); e = Vector((-d.y, d.x, 0)); p = d * 0.285
        put(cyl(0.008, 0.035, p + Vector((0, 0, 0.066)), 8), GUN); [put(moved(turned(cyl(0.028, 0.018, (0, 0, 0), 14, Matrix.Rotation(math.pi / 2, 3, "X")), (0, 0, math.degrees(a))), p + e * s * 0.015 + Vector((0, 0, 0.028))), RUB) for s in (-1, 1)]
    put(lathe([(0, 0.085), (0.040, 0.085), (0.044, 0.095), (0.044, 0.125), (0.034, 0.135), (0.030, 0.30), (0.030, 0.305), (0.019, 0.306), (0.019, 0.345), (0, 0.345)], seg=20), GUN)
    put, say = putter(root, spot(-2.95, 0.15, -0.080, -90))      # seat, back and arms sit low enough for feet flat on the floor
    put(rbox((0.20, 0.26, 0.045), (0, 0.02, 0.428), 0.012), GUN); put(pipe([(0.09, -0.02, 0.425), (0.24, -0.05, 0.420)], [0.006, 0.009], 8), RUB)
    put(rbox((0.44, 0.44, 0.018), (0, 0, 0.458), 0.008), GUN)
    bm = cushion((0.50, 0.49, 0.095), 0.42, 32, 12)      # dished, with a front edge that falls away
    for v in bm.verts:
        if v.co.z > 0: v.co.z += 0.016 * (v.co.x / 0.25) ** 2 - 0.012
        if v.co.y < -0.10: v.co.z -= 0.55 * (v.co.y + 0.10) ** 2 / 0.15
    put(moved(bm, (0, -0.005, 0.508)), TEAL)
    # Back: a sheet curved to the spine and round the sides, in a tube frame.
    def at(u, v): z = 0.60 + 0.50 * v; lean = 0.275 + 0.115 * v - 0.055 * math.sin(math.pi * min(1, v * 1.25)); half = 0.205 + 0.025 * math.sin(math.pi * v) - 0.03 * v * v; return Vector((u * half, lean - 0.050 * u * u, z))
    edge = []
    for k in range(40): a = 2 * math.pi * k / 40; f = lambda q, e: math.copysign(abs(q) ** e, q); edge.append((f(math.cos(a), 0.45), 0.5 + 0.5 * f(math.sin(a), 0.45)))
    put(pipe([at(*e) for e in edge], 0.0125, 8, True), GUN)
    bm = bmesh.new(); g = []
    for j in range(13):
        v = j / 12; lim = 1.0 if 0 < j < 12 else 0.80; g.append([bm.verts.new(at((-1 + 2 * i / 12) * lim, v)) for i in range(13)])
    for a, b in zip(g, g[1:]):
        for i in range(12): bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=0.006); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); put(bm, NET)
    for k in range(1, 12): v = k / 12; put(pipe([at(-0.94 + 1.88 * i / 6, v) + Vector((0, 0.007, 0)) for i in range(7)], 0.0028, 4), GUN)
    off = Vector((0, 0.030, 0)); spine = [Vector((0, 0.06, 0.425)), Vector((0, 0.22, 0.430)), Vector((0, 0.315, 0.49))] + [at(0, v) + off for v in (0.05, 0.25, 0.5, 0.68)]; put(pipe(spine, [0.020, 0.020, 0.019, 0.017, 0.015, 0.013, 0.012], 10), STEEL); put(ellipsoid((0.0125, 0.0125, 0.010), spine[-1], seg=10), STEEL)
    for s in (-1, 1): put(pipe([at(0, 0.55) + off, at(s * 0.45, 0.72) + off * 0.9, at(s * 0.93, 0.86) + off * 0.35], 0.009, 8), STEEL); put(pipe([at(0, 0.20) + off, at(s * 0.93, 0.13) + off * 0.35], 0.009, 8), STEEL)
    put(moved(turned(cushion((0.30, 0.035, 0.10), 0.5, 24, 10), (-4, 0, 0)), at(0, 0.27) + Vector((0, 0.020, 0))), TEAL)
    for s in (-1, 1):
        put(pipe(bend((s * 0.10, 0.03, 0.435), (s * 0.292, 0.03, 0.435), (s * 0.292, 0.03, 0.60), 0.05) + [(s * 0.292, 0.03, 0.665)], 0.013, 10), GUN); put(moved(cushion((0.075, 0.255, 0.034), 0.6, 18, 7), (s * 0.292, 0.005, 0.678)), RUB)


def resources_decor():
    """Dressing for the resources room around the seed kiosk and the water plant: insulated reserve tanks piped from the
    plant, the crew's berth, a supply rack, crate stacks, a propagation rack and the desk under the far window.
    Origin = the room's floor centre; X along the room (+X toward the hub door), Y across it, far wall at X = -4.25."""
    root = empty("ResourcesDecor"); rnd = random.Random(5); put, say = putter(root)
    GUN, WHITE, STEEL, CYAN, AMBER, PIPE = mat("Metal", "3A3D44", 0.35), mat("Mat", "E4E1DA", 0.5), mat("Metal", "8E949C", 0.3), mat("Glow", "3FE0FF"), mat("Glow", "FFB547"), mat("Steel", "A9AFB6")
    # Water reserve: two tanks in the south-west corner, filled from the plant along the wall.
    for x, title, level in ((-2.77, "A", 0.78), (-3.70, "B", 0.52)):
        reserve_tank(root, x, -3.42, title, level); put(pipe(bend((x, -3.42, 2.22), (x, -3.42, 2.315), (x, -3.60, 2.315), 0.06) + [(x, -3.70, 2.315)], 0.022, 12), PIPE); put(lathe([(0.026, -0.05), (0.036, -0.04), (0.036, 0.04), (0.026, 0.05)], (x, -3.56, 2.315), 16, "Y"), mat("Steel", "A08A5C")); hand_wheel(putter(root, spot(x, -3.56, 2.35, 0, -90))[0], (0, 0, 0), 0.042, mat("Mat", "A8392B"))
    put(pipe(bend((-2.24, -3.72, 2.08), (-2.32, -3.72, 2.08), (-2.32, -3.72, 2.2), 0.045) + bend((-2.32, -3.72, 2.23), (-2.32, -3.72, 2.315), (-2.6, -3.72, 2.315), 0.05) + [(-3.76, -3.72, 2.315)], 0.030, 12), PIPE)
    for x in (-3.22, -2.50): put(rbox((0.030, 0.17, 0.020), (x, -3.79, 2.275), 0.004), GUN); put(pipe([(x, -3.72 + 0.034 * math.cos(q * 0.6), 2.315 + 0.034 * math.sin(q * 0.6)) for q in range(11)], 0.004, 5), GUN)
    berth(root)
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
                crate(root, x + 0.24, -3.55, z + 0.02, 0.46, 0.45, 0.32, "A9835A" if kind < 0.2 else "6F7F55", yaw=180); x += 0.54
            elif kind < 0.7:
                seed_sack(root, x + 0.24, -3.55, z + 0.02, rnd); x += 0.52
            else:
                for j in range(2): canister(root, x + 0.1 + j * 0.2, -3.5, z + 0.02, WHITE if j else STEEL, AMBER if j else CYAN)
                x += 0.45
    # Crate stacks by the hub door and under the kiosk's flank.
    seedling_rack(root, 3.22, 3.52)
    for (x, y, n, yaw) in ((-1.0, 3.4, 2, -5),):
        for j in range(n): crate(root, x, y, j * 0.43, 0.55, 0.52, 0.42, "A9835A" if j % 2 == 0 else "6F7F55", yaw + j * 7)
    work_desk(root); work_chair(root)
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


def finish(root, floor=True, reach=0.5):
    """Hard parts become one baked mesh; growing things become a second one that keeps its own leaf coordinates."""
    for grown in (False, True):
        meshes = [o for o in root.children_recursive if o.type == "MESH" and o.name.startswith("Grown") == grown]
        if not meshes: continue
        bpy.ops.object.select_all(action="DESELECT")
        for o in meshes: o.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        if len(meshes) > 1: bpy.ops.object.join()
        j = bpy.context.view_layer.objects.active; j.name = j.data.name = root.name + (" plants" if grown else " mesh")
        if not grown: bake(j, floor=floor, reach=reach)
        print(root.name, j.name, "triangles", sum(len(p.vertices) - 2 for p in j.data.polygons), "materials", len(j.data.materials), flush=True)
    return root


def export(root, name):
    os.makedirs(os.path.dirname(os.path.join(OUT, name)), exist_ok=True)
    flatten(root)
    bpy.ops.object.select_all(action="DESELECT")
    def walk(o):
        o.select_set(True)
        for c in o.children: walk(c)
    walk(root)
    bpy.context.view_layer.objects.active = root
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, object_types={"MESH", "EMPTY"}, colors_type="LINEAR",
                             apply_scale_options="FBX_SCALE_UNITS", axis_forward="-Z", axis_up="Y",
                             bake_space_transform=True, mesh_smooth_type="FACE", add_leaf_bones=False)


def icon(root, path, size=256, roll=0.0, fill=2.0):
    """Renders one thing alone, three-quarter view, on a transparent background. roll: degrees it leans; fill: smaller is closer."""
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
    cam.data.type = "ORTHO"; cam.data.ortho_scale = r * fill
    d = Vector((0.9, -1.4, 0.95)).normalized()
    cam.location = c + d * (r * 4); cam.rotation_euler = ((-d).to_track_quat("-Z", "Y") @ Matrix.Rotation(math.radians(roll), 3, "Z").to_quaternion()).to_euler()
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


def show_colours():
    """For icons and previews: plants take their colour from the mesh, as they do in the game."""
    for m in bpy.data.materials:
        if m.name.split(" ")[0] not in ("Leaf", "Fruit", "Rind", "Soil"): continue
        m.use_nodes = True; nt = m.node_tree; b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"); b.inputs["Roughness"].default_value = 0.3 if m.name[0] in "FR" else 0.5
        if any(n.type == "VERTEX_COLOR" for n in nt.nodes): continue
        a = nt.nodes.new("ShaderNodeVertexColor"); a.layer_name = "Col"; nt.links.new(a.outputs[0], b.inputs["Base Color"])
        if m.name.startswith("Rind"):      # the stripes Mars/Plant draws in the game
            uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"; w = nt.nodes.new("ShaderNodeTexWave"); w.wave_type = "BANDS"; w.bands_direction = "X"; ramp = nt.nodes.new("ShaderNodeValToRGB")
            w.inputs["Scale"].default_value = 9 / 3.18; w.inputs["Distortion"].default_value = 3.2; w.inputs["Detail"].default_value = 3; w.inputs["Detail Scale"].default_value = 5
            ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.42, 0.58; ramp.color_ramp.elements[0].color = (0.018, 0.085, 0.022, 1); ramp.color_ramp.elements[1].color = (0.28, 0.43, 0.13, 1)
            nt.links.new(uv.outputs[0], w.inputs[0]); nt.links.new(w.outputs[0], ramp.inputs[0]); nt.links.new(ramp.outputs[0], b.inputs["Base Color"])


TOOL_ICONS = ASSETS + "/MarsTools/Resources/MarsTools/Icons/"
PROPS = {"SeedKiosk": kiosk, "ToolShed": toolshed, "GardenBeds": garden_beds, "PlotLid": plot_lid, "WaterPump": water_pump, "ResourcesDecor": resources_decor}
TOOLS = {"regolith_shovel": shovel, "hydro_sprayer": sprayer, "work_lamp": lamp}
CROPS = {"Lettuce": GP.lettuce, "Tomato": GP.tomato, "Watermelon": GP.watermelon}


def build(names):
    """Makes and exports the named models (all of them when there are no names), each in an empty scene."""
    want = lambda n: not names or n in names
    def fresh(): wipe(); PLANTS.clear()
    def own(root): return [o for o in bpy.data.objects if o is not root and o not in root.children_recursive]
    for name, fn in list(PROPS.items()) + list(TOOLS.items()):
        if not want(name): continue
        fresh(); root = fn(); root.name = name
        for o in own(root): bpy.data.objects.remove(o, do_unlink=True)      # the plants that copies were taken from
        tool = name in TOOLS; finish(root, floor=not tool, reach=0.12 if tool else 0.5); bpy.context.view_layer.update()
        if tool and os.path.isdir(TOOL_ICONS): icon(root, TOOL_ICONS + name + ".png", roll=40 if name != "hydro_sprayer" else 0, fill={"regolith_shovel": 1.6, "work_lamp": 1.85}.get(name, 1.9))
        export(root, "Tools/" + name if tool else name)
    for name, fn in CROPS.items():
        if not want(name): continue
        fresh(); root = fn(); show_colours(); bpy.context.view_layer.update()
        export(root, name)
    if want("Items"):
        fresh()
        items = GP.crop_items(); show_colours(); os.makedirs(OUT + "/Icons", exist_ok=True); bpy.context.view_layer.update()
        for name, root in items.items(): icon(root, OUT + "/Icons/" + name[:-4].lower() + ".png", fill=1.55); export(root, name)
    if want("PlotSoil"): fresh(); export(GP.soil(), "PlotSoil")


if __name__ == "__main__":
    build(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
