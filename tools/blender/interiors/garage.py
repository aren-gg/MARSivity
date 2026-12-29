"""
The garage: a working vehicle bay round the rover's parking place.

Frame f: u across, v from the hub door (0) to the roll-up door (L), z up. Looking in from the hub, u < 0 is on the left.
Side walls are divided by ribs into eight bays; each bay has a frame W (x right as you look at the wall, y up, z out of
it, x = 0 in the middle). Everything standing on the floor keeps to z < 1.2 (|u| > 4.3), so the walkway stays clear.
  left  : fire point | compressor | workbench | workbench | tool chest | wheels | wheel, jacks | drums
  right : brush station | shelves | shelves | charger | plain wall | gas bottles | fluids | cases
"""
RIB_D = 0.16                                   # how far the ribs stand off the wall

# ------------------------------------------------------------------ light-weight parts (a kit fbox is 108 triangles)
def B(name, m, size, F, at, rot=(0, 0, 0), c=None):
    """A box with a one-step chamfer (44 triangles); c=0 leaves it plain (12)."""
    from mathutils import Euler
    c = (min(0.012, min(size) * 0.22) if min(size) > 0.02 else 0) if c is None else min(c, min(size) * 0.45) if c > 0.0031 else 0; bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if c: bmesh.ops.bevel(bm, geom=list(bm.edges), offset=c, segments=1, affect="EDGES")
    o = mesh_obj(bm, name, [m]); o.matrix_world = F @ Matrix.Translation(at) @ Euler(rot).to_matrix().to_4x4(); return o

def fcyl(name, material, frame, radius, depth, loc, axis="z", verts=24, r2=None, bevel=0.0):
    """As in outpost_modules, with a one-step bevel."""
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=radius, radius2=radius if r2 is None else r2, depth=depth)
    if bevel: bmesh.ops.bevel(bm, geom=[e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > 1], offset=bevel, segments=1, affect="EDGES")
    o = mesh_obj(bm, name, [material]); o.matrix_world = frame @ Matrix.Translation(loc) @ {"z": Matrix(), "x": Matrix.Rotation(math.pi / 2, 4, "Y"), "y": Matrix.Rotation(math.pi / 2, 4, "X")}[axis]; return o

def tube(name, m, F, pts, r, sides=5):
    """A pipe through closely spaced points, with no rounding added."""
    pts = [Vector(p) for p in pts]; path = []; side = None
    for i, q in enumerate(pts):
        t = (pts[min(len(pts) - 1, i + 1)] - pts[max(0, i - 1)]).normalized(); side = side or t.orthogonal(); side = (side - t * side.dot(t)).normalized(); path.append((q, side, t.cross(side)))
    return sweep(name, m, F, [(r * math.cos(2 * math.pi * k / sides), r * math.sin(2 * math.pi * k / sides)) for k in range(sides)], path)

def prism(name, m, F, pts, z0, z1, c=0.0, at=(0, 0), rot=0.0):
    """A flat outline (x, y) given thickness from z0 to z1, with an optional chamfer."""
    bm = bmesh.new(); a = [bm.verts.new((x, y, z0)) for x, y in pts]; b = [bm.verts.new((x, y, z1)) for x, y in pts]; n = len(pts)
    bm.faces.new(a[::-1]); top = bm.faces.new(b)
    for k in range(n): bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    if c: bmesh.ops.bevel(bm, geom=list(top.edges), offset=c, segments=1, affect="EDGES")
    bmesh.ops.triangulate(bm, faces=[q for q in bm.faces if len(q.verts) > 4]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = mesh_obj(bm, name, [m]); o.matrix_world = F @ Matrix.Translation((at[0], at[1], 0)) @ Matrix.Rotation(rot, 4, "Z"); return o

def lean(objs):
    """Swap the kit's tiny bevelled boxes (screen marks, slots, ribs, blades) for plain ones, and keep only the front of its lettering."""
    for o in objs:
        if o.name.startswith(("Label", "Display mark")) and len(o.data.polygons) != 1:
            bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update(); top = max(v.co.z for v in bm.verts) - 1e-5
            if o.name.startswith("Display mark") or min(v.co.z for v in bm.verts) < top - 1e-4: bmesh.ops.delete(bm, geom=[q for q in bm.faces if q.normal.z < 0.9 or q.calc_center_median().z < top], context="FACES"); bm.to_mesh(o.data)
            bm.free()
        if o.name.startswith(("Placard", "Bag buckle", "Case latch", "Fastener slot", "Isogrid rib", "Gauge tick", "Gauge needle", "Valve spoke", "Slat", "Vent blade", "Case corner", "Case rib")) or " blade" in o.name:
            c = [Vector(v.co) for v in o.data.vertices]; lo = Vector([min(v[k] for v in c) for k in range(3)]); hi = Vector([max(v[k] for v in c) for k in range(3)])
            bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
            for v in bm.verts: v.co = Vector([(lo[k] + hi[k]) / 2 + v.co[k] * (hi[k] - lo[k]) for k in range(3)])
            bm.to_mesh(o.data); bm.free()
    return objs

def flat(name, m, W, pts, z, at=(0, 0), rot=0.0):
    """A flat painted or punched shape facing out of W."""
    bm = bmesh.new(); q = bm.faces.new([bm.verts.new((x, y, z)) for x, y in pts]); bm.normal_update()
    if q.normal.z < 0: q.normal_flip()
    bmesh.ops.triangulate(bm, faces=[q]) if len(pts) > 4 else None
    o = mesh_obj(bm, name, [m]); o.matrix_world = W @ Matrix.Translation((at[0], at[1], 0)) @ Matrix.Rotation(rot, 4, "Z"); return o

def quilt(W, x, y, w, h, nx, ny, material=None, depth=0.045, border=0.014, name="Quilted panel"):
    """The kit's padded panel with one step fewer per pillow."""
    m = material or QUILT; s = 4; bm = bmesh.new(); at = lambda i: abs(math.sin(math.pi * i / s)) ** 0.6; g = [[bm.verts.new((x - w / 2 + border + (w - 2 * border) * i / (nx * s), y - h / 2 + border + (h - 2 * border) * j / (ny * s), 0.012 + (depth - 0.012) * at(i) * at(j))) for i in range(nx * s + 1)] for j in range(ny * s + 1)]
    for j in range(ny * s):
        for i in range(nx * s):      # diagonals mirrored, so that every pillow is shaded evenly
            q = (g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]); q = q if (i % s < s / 2) == (j % s < s / 2) else q[1:] + q[:1]; bm.faces.new((q[0], q[1], q[2])); bm.faces.new((q[0], q[2], q[3]))
    mesh_obj(bm, name, [m]).matrix_world = W; B(name + " back", m, (w, h, 0.014), W, (x, y, 0.007), c=0)

def screws(W, x, y, w, h, z, inset=0.045, mid=False):
    for a in ((-1, 0, 1) if mid else (-1, 1)):
        for b in (-1, 1):
            c = (x + a * (w / 2 - inset), y + b * (h / 2 - inset)); flat("Fastener", BRUSHED, W, disc(0.012, 8), z + 0.0022, c); flat("Fastener slot", PLASTIC, W, [(-.008, -.0015), (.008, -.0015), (.008, .0015), (-.008, .0015)], z + 0.0044, c, 0.7 * a + b)

def label(W, body, x, y, z, size, material=None, align="CENTER", fit=None):
    """The kit's lettering, but only its front face and with fewer points in the curves."""
    c = bpy.data.curves.new("Label", "FONT"); c.body = body; c.size = size; c.resolution_u = 1 if size < 0.022 else 2 if size < 0.2 else 4 if size < 0.5 else 12; c.align_x = align; c.align_y = "CENTER"
    t = bpy.data.objects.new("Label", c); scene.collection.objects.link(t); bpy.context.view_layer.update()
    if fit and t.dimensions.x > fit: c.size *= fit / t.dimensions.x; bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(t, do_unlink=True)
    bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me); bm.normal_update()
    for q in bm.faces:
        if q.normal.z < 0: q.normal_flip()
    o = mesh_obj(bm, "Label", [material or PLASTIC]); o.matrix_world = W @ Matrix.Translation((x, y, z + 0.0006)); return o

kit_bag = stow_bag
def stow_bag(W, x, y, w, h, d, material=None, strap=None, tag=None, z=0.0):
    """The kit's bag, with straps that follow its bulge instead of sinking into it."""
    for o in kit_bag(W, x, y, w, h, d, material, strap, tag, z):
        if o.name.startswith("Bag strap"): bpy.data.objects.remove(o, do_unlink=True)
    c4 = lambda a: max(0, 1 - min(1, abs(a)) ** 4) ** 0.5; e = 0.005; side = [(-1 + k / 2, 1) for k in range(4)] + [(1, 1 - k / 2) for k in range(4)] + [(1 - k / 2, -1) for k in range(4)] + [(-1, -1 + k / 2) for k in range(4)]
    for a in (-0.27, 0.27):
        bm = bmesh.new(); rows = []
        for py, pz in side:       # the same bulge as the bag's own points
            q = abs(a * 2); Y = py * h / 2 * (0.86 + 0.14 * c4(q) * c4(pz)); Z = pz * d / 2 * (0.86 + 0.14 * c4(q) * c4(py)); n = Vector((py if abs(py) == 1 else 0, pz if abs(pz) == 1 else 0)).normalized() * e
            rows.append([bm.verts.new((x + a * w + dx, y + Y + n.x * k, z + d / 2 + Z + n.y * k)) for dx, k in ((-0.017, -1), (-0.017, 1), (0.017, 1), (0.017, -1))])
        for p, q in zip(rows, rows[1:] + rows[:1]):
            for j in range(3): bm.faces.new((p[j], p[j + 1], q[j + 1], q[j]))
        bmesh.ops.triangulate(bm, faces=bm.faces); bm.normal_update()
        if sum((f_.calc_center_median() - Vector((x + a * w, y, z + d / 2))).dot(f_.normal) for f_ in bm.faces) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
        mesh_obj(bm, "Bag strap", [strap or CLOTH_SLATE]).matrix_world = W

def bend(o, W, x, z, r):
    """Wrap a flat label round an upright drum of radius r whose axis is at x, z in W."""
    q = W.inverted() @ o.matrix_world; back = q.inverted()
    for v in o.data.vertices: p = q @ v.co; a = (p.x - x) / r; v.co = back @ Vector((x + r * math.sin(a), p.y, z + r * math.cos(a)))
    o.name = "Wrapped text"; return o      # not "Label": lean() keeps only the flat front of those

def unseen(f, L):
    """Drop the faces nobody can ever see (backs against walls, insides of joints, tops of things overhead): about a third of
    what modelling with whole boxes costs. A face stays if it looks out into open space towards any eye point, or if one sees it."""
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update(); vs, ps = [], []; objs = [o for o in current.objects if o.type == "MESH"]
    for o in objs:
        if o.data.materials and o.data.materials[0] == CLEAR: continue      # one sees through glass
        m = o.matrix_world; b = len(vs); vs.extend(m @ v.co for v in o.data.vertices); ps.extend(tuple(b + i for i in p.vertices) for p in o.data.polygons)
    tree = BVHTree.FromPolygons(vs, ps); rd = random.Random(4); eyes = []
    for k in range(150): eyes.append(f @ Vector((rd.uniform(-4.6, 4.6), 0.4 + (L - 0.8) * (k + rd.random()) / 150, (0.8, 1.7, 1.7, 2.6)[k % 4])))
    for k in range(10): eyes.append(f @ Vector((rd.uniform(-0.8, 0.8), rd.uniform(-4, 0), 1.7))); eyes.append(f @ Vector((rd.uniform(-5, 5), L + rd.uniform(0.5, 9), rd.choice((1.7, 2.4)))))
    rim = [f @ Vector((u, v, z)) for u in (-4.7, 0, 4.7) for v in (0.3, L * 0.3, L * 0.7, L - 0.2) for z in (0.6, 2.75)] + [f @ Vector((0, v, z)) for v in (-4, L + 9) for z in (0.6, 2.75)]
    rays = [Vector((rd.gauss(0, 1), rd.gauss(0, 1), rd.gauss(0, 1))).normalized() for _ in range(14)]; dropped = 0
    for o in objs:
        if any(k in o.name for k in (" shell", " end", "Portal", "Sign", "Threshold", "Hazard")): continue
        m = o.matrix_world; me = o.data; bm = bmesh.new(); bm.from_mesh(me); bm.verts.index_update(); bad = []; world = [m @ v.co for v in bm.verts]; flip = m.determinant() < 0; hint = 0
        for q in bm.faces:
            c = [world[v.index] for v in q.verts]; n = Vector()
            for i in range(1, len(c) - 1): n += (c[i] - c[0]).cross(c[i + 1] - c[0])
            if n.length < 1e-12: bad.append(q); continue
            n.normalize(); n = -n if flip else n; mid = sum(c, Vector()) / len(c)
            if not any((e - mid).dot(n) > 0 for e in rim): bad.append(q); continue
            p = mid + n * 0.0012; ok = False
            for d in rays:
                d = d if d.dot(n) > 0 else -d
                if tree.ray_cast(p, d, 0.5)[0] is None: ok = True; break
            for t in ([mid] + [mid.lerp(x, 0.8) for x in c[:4]] if not ok else ()):
                t = t + n * 0.0012
                if tree.ray_cast(t, n, 0.004)[0] is not None: continue
                for i in [hint] + list(range(len(eyes))):
                    e = eyes[i] - t; d = e.length
                    if e.dot(n) > 0.01 * d and tree.ray_cast(t, e / d, d)[0] is None: ok = True; hint = i; break
                if ok: break
            if not ok: bad.append(q)
        dropped += sum(len(q.verts) - 2 for q in bad); bmesh.ops.delete(bm, geom=bad, context="FACES"); bm.to_mesh(me); bm.free()
        if not me.polygons: bpy.data.objects.remove(o, do_unlink=True)
    print("UNSEEN", dropped)

def sheet(W, x, y, w, h, m=None, d=0.03, z=0.0, tray=False, bolts=True, mid=False, name="Panel"):
    """A wall panel: chamfered sheet, optional pressed field, quarter-turn screws."""
    m = m or PANEL; B(name, m, (w, h, d), W, (x, y, z + d / 2), c=0.01)
    if tray: k = 0.08; prism(name + " field", m, W, [(x - w / 2 + k, y - h / 2 + k), (x + w / 2 - k, y - h / 2 + k), (x + w / 2 - k, y + h / 2 - k), (x - w / 2 + k, y + h / 2 - k)], z + d - 0.002, z + d + 0.009, 0.008)
    if bolts: screws(W, x, y, w, h, z + d, 0.04, mid)

def lamp_strip(F, a, b, w=0.06, m=None, dark=False):
    """A lit strip facing down in a shallow channel, from a to b (level, along x of F)."""
    a, b = Vector(a), Vector(b); c = (a + b) / 2; n = abs(b.x - a.x)
    B("Strip housing", METAL if dark else GREY, (n, 0.034, w), F, (c.x, c.y + 0.012, c.z), c=0.006); B("Strip lamp", m or WARM, (n - 0.05, 0.012, w * 0.58), F, (c.x, c.y - 0.007, c.z), c=0)
    for s in (-1, 1): B("Strip cap", PLASTIC, (0.014, 0.042, w + 0.006), F, (c.x + s * n / 2, c.y + 0.010, c.z), c=0)

def ibeam(name, m, F, a, b, h, w, up=(0, 0, 1), t=0.016):
    a, b, up = Vector(a), Vector(b), Vector(up); s = (b - a).normalized().cross(up).normalized(); p, q = w / 2, h / 2
    return sweep(name, m, F, [(-p, -q), (p, -q), (p, -q + t), (t / 2, -q + t * 1.8), (t / 2, q - t * 1.8), (p, q - t), (p, q), (-p, q), (-p, q - t), (-t / 2, q - t * 1.8), (-t / 2, -q + t * 1.8), (-p, -q + t)], [(a, s, up), (b, s, up)])

def stand(W, x=0.0, z=0.0):
    """A z-up frame at x along the wall, z out of it, front (-y) to the room."""
    return W @ Matrix(((1, 0, 0, x), (0, 0, 1, 0), (0, -1, 0, z), (0, 0, 0, 1)))

def valve(W, x, y, r=0.055, z=0.05, material=None):
    """The kit's hand wheel with fewer sides."""
    m = material or CABLE_RED; fcyl("Valve stem", BRUSHED, W, r * 0.16, z + 0.01, (x, y, z / 2), "z", 8); fring("Valve wheel", m, W, r, r * 0.15, (x, y, z), "z", 16, 5); fcyl("Valve hub", m, W, r * 0.26, 0.016, (x, y, z), "z", 10)
    for k in range(5): a = 2 * math.pi * k / 5; B("Valve spoke", m, (r, r * 0.17, r * 0.12), W, (x + math.cos(a) * r / 2, y + math.sin(a) * r / 2, z), (0, 0, a), 0)
    return []

def note(W, x, y, body, w=0.22, h=0.05, z=0.0, plate_=None, ink=None, size=None):
    B("Placard", plate_ or PANEL, (w, h, 0.004), W, (x, y, z + 0.002), c=0); label(W, body, x, y, z + 0.0046, size or h * 0.5, ink or PLASTIC, fit=w * 0.86)

def screen(W, x, y, w, h, title, kind, z=0.0, seed=1, tilt=0.0): return lean(display(W, x, y, w, h, title, kind, z, seed, tilt=tilt))

def disc(r, n=12, a0=0.0, a1=2 * math.pi, c=(0, 0)): return [(c[0] + r * math.cos(a0 + (a1 - a0) * k / n), c[1] + r * math.sin(a0 + (a1 - a0) * k / n)) for k in range(n if a1 - a0 > 6.28 else n + 1)]

# ------------------------------------------------------------------ the room itself
def deck(f, w, L):
    """Sealed resin plates with a drain down the middle, paint, dust prints from the wheels."""
    B("Deck base", RUBBER, (2 * w, L, 0.04), f, (0, L / 2, -0.052), c=0)
    ue = [(-5.44, -3.52), (-3.50, -1.86), (-1.84, -0.17), (0.17, 1.84), (1.86, 3.50), (3.52, 5.44)]; vs = bays(L); vs[0], vs[-1] = 0.0, L
    for a, b in zip(vs, vs[1:]):
        for p, q in ue: B("Floor plate", FLOOR, (q - p, b - a - 0.016, 0.03), f, ((p + q) / 2, (a + b) / 2, -0.015), c=0.004)
    # drain: a steel channel, cross bars flush with the floor
    B("Drain bed", PLASTIC, (0.33, L - 0.1, 0.006), f, (0, L / 2, -0.028), c=0)
    for s in (-1, 1): B("Drain edge", BRUSHED, (0.022, L - 0.06, 0.026), f, (s * 0.154, L / 2, -0.014), c=0.003)
    for k in range(int((L - 0.3) / 0.078)): B("Drain bar", BRUSHED if k % 21 else METAL, (0.28, 0.034 if k % 21 else 0.05, 0.016), f, (0, 0.18 + k * 0.078, -0.011), c=0)
    paint = lambda n, m, su, sv, u, v, rot=0.0, z=0.003: flat(n, m, f, [(-su / 2, -sv / 2), (su / 2, -sv / 2), (su / 2, sv / 2), (-su / 2, sv / 2)], z, (u, v), rot)
    # the parking place: corner brackets, side lines and a centre mark
    v0, v1, hw = 4.25, 10.55, 2.15
    for s in (-1, 1):
        paint("Bay line", HAZARD, 0.09, v1 - v0, s * hw, (v0 + v1) / 2)
        for v in (v0, v1): paint("Bay line", HAZARD, 0.75, 0.09, s * (hw - 0.42), v)
        for k in range(12): paint("Walkway dash", PANEL, 0.06, 0.62, s * 3.42, 0.95 + k * 1.06)
        paint("Toe line", HAZARD, 0.05, L - 1.0, s * 4.24, L / 2)
        # low rubber stops the front tyres roll onto (10 mm), with a yellow nose
        B("Wheel stop", RUBBER, (0.62, 0.22, 0.010), f, (s * 1.45, 9.62, 0.005), c=0.004)
        for k in range(4): slab_quad(f, (s * 1.45 - 0.27 + k * 0.15, 9.62), 0.06, 0.16, 0.03, 0.0125, HAZARD)
    for k in range(4):        # chevrons pointing out of the door
        for s in (-1, 1): flat("Way out chevron", HAZARD, f, [(0.0, 0.0), (0.0, 0.10), (s * 0.42, -0.24), (s * 0.42, -0.34)], 0.0035, (s * 0.2, 11.35 + k * 0.42))
    for k in range(17):       # keep-clear hatching at the big door
        u = -2.5 + k * 0.3; slab_quad(f, (u, L - 0.42), 0.13, 0.20, 0.12, 0.003, HAZARD)
    label(f, "ROVER 1", -1.05, 3.90, 0.003, 0.34, HAZARD)
    for s in (-1, 1): label(f @ Matrix.Translation((s * 3.83, 2.35 if s < 0 else 11.4, 0)) @ Matrix.Rotation(0 if s < 0 else math.pi, 4, "Z"), "WALKWAY", 0, 0, 0.003, 0.13, PANEL)
    # tyre marks: worn-on dark strips, and red dust printed by the grousers
    rd = random.Random(5)
    for s in (-1, 1):
        for o_ in (-0.13, 0.02, 0.15):
            v = 5.2
            while v < L - 0.2:
                n = rd.uniform(0.5, 1.5); n = min(n, L - 0.1 - v); paint("Tyre mark", DECK, 0.028 + rd.random() * 0.022, n, s * 1.45 + o_ + rd.uniform(-0.012, 0.012), v + n / 2, rd.uniform(-0.006, 0.006), 0.0025); v += n + rd.uniform(0.15, 0.9)
        for k in range(int((L - 9.9) / 0.13)):
            v = L - 0.12 - k * 0.13; fade = k * 0.13 / (L - 9.9)
            if rd.random() < fade * 0.75: continue
            for t in (-1, 1):
                q = 0.20 * (1 - 0.6 * fade * rd.random()); flat("Dust print", BANK, f, [(0.01, 0), (0.01 + q, 0.05), (0.01 + q, 0.085), (0.01, 0.035)] if t > 0 else [(-0.01, 0.035), (-0.01 - q, 0.085), (-0.01 - q, 0.05), (-0.01, 0)], 0.0055, (s * 1.45, v))

def rib(f, v, w, spring, apex, d=RIB_D, h=0.075, e=0.013):
    """A structural rib: an I-section round the vault on bolted feet (the kit's, with fewer steps)."""
    pts = [Vector((w - 0.002, v, 0.0)), Vector((w - 0.002, v, spring))] + [Vector((u, v, z)) for u, z in arch(w - 0.002, spring, apex - 0.002, steps=22)[1:-1]] + [Vector((-w + 0.002, v, spring)), Vector((-w + 0.002, v, 0.0))]; path = []
    for i, p in enumerate(pts): t = (pts[min(len(pts) - 1, i + 1)] - pts[max(0, i - 1)]).normalized(); side = Vector((0, 1, 0)); path.append((p, side, t.cross(side).normalized()))
    sweep("Rib", METAL, f, [(-h, 0), (h, 0), (h, e), (e, e * 1.6), (e, d - e * 1.6), (h * 0.72, d - e), (h * 0.72, d), (-h * 0.72, d), (-h * 0.72, d - e), (-e, d - e * 1.6), (-e, e * 1.6), (-h, e)], path)
    for s in (-1, 1):
        B("Rib foot", METAL, (d + 0.03, 0.20, 0.022), f, (s * (w - d / 2 - 0.004), v, 0.011), c=0.005)
        for q in (-1, 1): fcyl("Rib bolt", BRUSHED, f, 0.012, 0.014, (s * (w - d - 0.004), v + q * (h + 0.006), 0.028), "z", 6)

def structure(f, w, L, spring, apex):
    """Ribs, vault lining, ducts, cable ladder and lamps."""
    vs = bays(L)
    for v in vs:
        rib(f, v, w, spring, apex)
        for s in (-1, 1):
            for k in range(7):
                for q in (-1, 1): flat("Rib hole", PLASTIC, f @ Matrix.Translation((s * (w - RIB_D / 2), v, 1.42 + k * 0.28)) @ Matrix.Rotation(-q * math.pi / 2, 4, "X"), disc(0.034, 8, 0.39, 0.39 + 2 * math.pi), 0.0145)
    z0 = 3.5; ht = lambda u: arch_height(w, spring, apex, u)
    for i, (a, b) in enumerate(zip(vs, vs[1:])):
        a, b = a + 0.085, b - 0.085; m = (a + b) / 2
        for s in (0, 1):
            put = lambda mat_, p, q, va, vb, th, ch, n="Vault panel": skin(n, mat_, f, w, spring, apex, va, vb, p if s == 0 else 1 - q, q if s == 0 else 1 - p, z0=z0, thick=th, chamfer=ch, inward=True)
            # padded blankets on the haunch (rows of pillows), then a hard panel, then sound-absorbing sheet by the crown
            for r in range(3):
                for c in range(3): put(QUILT, 0.045 + r * 0.072, 0.045 + (r + 1) * 0.072 - 0.002, a + (b - a) * c / 3 + 0.004, a + (b - a) * (c + 1) / 3 - 0.004, 0.045, 0.034, "Vault blanket")
            put(PANEL, 0.268, 0.355, a, b, 0.03, 0.012); put(PERF, 0.360, 0.462, a, b, 0.026, 0.01)
        # ceiling lamps: a bell on a rod, two to a bay in every other bay
        if i in (1, 3, 5, 7):
            for s in (-1, 1):
                u = s * 1.62; top = ht(u) - 0.03; zl = 4.80
                turn(f, "Lamp bell", METAL, [(0.205, 0.0), (0.285, -0.055), (0.293, -0.05), (0.215, 0.03), (0.17, 0.16), (0.10, 0.20), (0.0, 0.20)], (u, m, zl), 22); turn(f, "Lamp shade", PANEL, [(0.0, -0.001), (0.204, -0.001), (0.283, -0.054)], (u, m, zl), 22)
                fcyl("High bay lamp", WARM, f, 0.19, 0.02, (u, m, zl - 0.014), "z", 22); fring("Lamp guard", BRUSHED, f, 0.24, 0.006, (u, m, zl - 0.045), "z", 14, 3)
                fcyl("Lamp gear", GREY, f, 0.085, 0.14, (u, m, zl + 0.27), "z", 14, None, 0.01); fcyl("Lamp rod", BRUSHED, f, 0.012, top - zl - 0.32, (u, m, (top + zl + 0.32) / 2), "z", 8); fcyl("Lamp rose", GREY, f, 0.06, 0.03, (u, m, top - 0.01), "z", 14)
        # air ducts with collars, hangers and a grille in each other bay
    for s in (-1, 1):
        u, R = s * 2.98, 0.21; zc = ht(u) - 0.36 
        fcyl("Air duct", HULL2, f, R, L - 0.06, (u, L / 2, zc), "y", 20)
        for v in vs: fring("Duct collar", METAL, f, R + 0.006, 0.02, (u, v, zc), "y", 16, 3); B("Duct hanger", METAL, (0.03, 0.05, 0.17), f, (u, v, zc + R + 0.05), c=0)
        for k, (a, b) in enumerate(zip(vs, vs[1:])):
            m = (a + b) / 2
            if k % 2 == (0 if s < 0 else 1):
                B("Duct spout", GREY, (0.24, 0.52, 0.10), f, (u, m, zc - R - 0.005)); B("Duct mouth", PLASTIC, (0.20, 0.48, 0.006), f, (u, m, zc - R - 0.056), c=0)
                for q in range(6): B("Duct blade", GREY, (0.20, 0.035, 0.004), f, (u, m - 0.2 + q * 0.08, zc - R - 0.062), (0.6, 0, 0), 0)
    # crown: a cable ladder with a load of cables, hung from the ribs
    z = apex - 0.30
    for s in (-1, 1): B("Ladder side", BRUSHED, (0.02, L - 0.1, 0.07), f, (s * 0.24, L / 2, z), c=0.004)
    for k in range(int(L / 0.36)): B("Ladder rung", BRUSHED, (0.46, 0.03, 0.016), f, (0, 0.2 + k * 0.36, z - 0.015), c=0)
    for k, (m, r) in enumerate(((PLASTIC, .024), (PLASTIC, .024), (CABLE_BLUE, .014), (GREY, .018), (CABLE_RED, .012), (PLASTIC, .02), (PLASTIC, .013))): pipe("Cable", m, f, [(-0.17 + k * 0.055, 0.03, z + 0.002 + r)] + [(-0.17 + k * 0.055 + 0.008 * math.sin(k * 2.1 + q), L * q / 4, z + 0.002 + r) for q in range(1, 4)] + [(-0.17 + k * 0.055, L - 0.03, z + 0.002 + r)], r, 5)
    for v in vs:
        for s in (-1, 1): fcyl("Ladder rod", METAL, f, 0.008, 0.26, (s * 0.24, v, z + 0.12), "z", 6)

def side_bays(f, w, L):
    """What every bay of a side wall shares: kick plate with a lamp, service rail, wire tray and lamp above."""
    vs = bays(L); out = {}
    for s in (-1, 1):
        for i in range(8):
            W = side_wall(f, w, s, (vs[i] + vs[i + 1]) / 2); out[s, i] = W; g = 1.48
            B("Kick plate", METAL, (g, 0.15, 0.05), W, (0, 0.085, 0.025)); B("Kick groove", PLASTIC, (g, 0.03, 0.02), W, (0, 0.175, 0.012), c=0)
            B("Service rail", BRUSHED, (g, 0.075, 0.022), W, (0, 1.150, 0.031), c=0.005); B("Rail stripe", I_ORANGE, (g, 0.028, 0.026), W, (0, 1.093, 0.017), c=0.004); B("Rail back", GREY, (g, 0.13, 0.018), W, (0, 1.14, 0.010), c=0)
            for k in range(5): flat("Rail socket", PLASTIC, W, disc(0.013, 8), 0.0432, (-0.64 + k * 0.32, 1.150))
            sheet(W, 0, 3.12, g, 0.70, PERF, 0.026, mid=False, name="High panel")
            lamp_strip(W, (-0.66, 2.745, 0.33), (0.66, 2.745, 0.33), 0.07)
        # wire tray on brackets, above head height; the strip lamps hang under its brackets
        W = side_wall(f, w, s, L / 2); q = L / 2 - 0.1
        for z in (0.17, 0.38): B("Tray side", BRUSHED, (2 * q, 0.07, 0.012), W, (0, 2.86, z), c=0)
        B("Tray floor", GREY, (2 * q, 0.008, 0.2), W, (0, 2.83, 0.275), c=0)
        for k, (m, r) in enumerate(((PLASTIC, .022), (CABLE_BLUE, .013), (PLASTIC, .016), (CABLE_RED, .011), (GREY, .018))): pipe("Cable", m, W, [(-q, 2.836 + r, 0.205 + k * 0.036)] + [(-q + 2 * q * j / 4, 2.836 + r + 0.004 * (j % 2), 0.205 + k * 0.036 + 0.006 * math.sin(j * 1.7 + k)) for j in range(1, 4)] + [(q, 2.836 + r, 0.205 + k * 0.036)], r, 5)
        for v in vs:
            x = (v - L / 2) * (1 if s < 0 else -1); B("Tray arm", METAL, (0.05, 0.05, 0.26), W, (x, 2.80, 0.27), c=0.006)
            prism("Tray gusset", METAL, W @ Matrix.Translation((x, 0, 0)) @ Matrix.Rotation(-math.pi / 2, 4, "Y"), [(0.15, 2.78), (0.36, 2.78), (0.15, 2.60)], -0.008, 0.008)
        for i in range(8):        # lamp hangers from the tray floor
            c = (vs[i] + vs[i + 1]) / 2 - L / 2; c *= 1 if s < 0 else -1
            for d in (-0.5, 0.5): B("Lamp hanger", METAL, (0.03, 0.06, 0.03), W, (c + d, 2.80, 0.33), c=0)
    return out

def lower(W, kind=0):
    """The hard-wearing lower wall, y 0.2 to 1.06."""
    y, h = 0.632, 0.86
    if kind == 0: sheet(W, 0, y, 1.47, h, tray=True, mid=True)
    elif kind == 1: sheet(W, -0.37, y, 0.73, h, tray=True); sheet(W, 0.37, y, 0.73, h, tray=True)
    elif kind == 2: sheet(W, -0.25, y, 0.97, h, tray=True); sheet(W, 0.49, y, 0.49, h, bolts=True); lean(louvre(W, 0.49, y + 0.05, 0.36, 0.5, 9, z=0.028))
    elif kind == 3:
        sheet(W, 0, y, 1.47, h, mid=True); lean(hatch(W, -0.33, y, 0.6, 0.62, "WATER", z=0.028)); lean(hatch(W, 0.36, y, 0.6, 0.62, "AIR RETURN", z=0.028, hinge=1))

def upper(W, kind, y=1.985, h=1.49):
    """The middle wall, y 1.24 to 2.73: soft, ribbed, holed or full of services."""
    g = 1.47
    if kind == "quilt": quilt(W, 0, y, g, h, 4, 4, depth=0.055)
    elif kind == "iso": sheet(W, 0, y, g, h, GREY, 0.014, bolts=False); lean(isogrid(W, 0, y, g - 0.03, h - 0.03, 0.21, z=0.013))
    elif kind == "perf":
        sheet(W, -0.37, y, 0.73, h, PERF); sheet(W, 0.37, y, 0.73, h, PERF)
    elif kind == "plain": sheet(W, 0, y, g, h, PANEL, tray=True, mid=True)

def end_walls(f, w, L, spring, apex):
    """Lining of the two end walls, and what hangs on them. x of the frame is -u at the hub door, u at the big door."""
    for which, near, far in ((0, 1.36, 5.30), (1, 2.84, 5.30)):
        W = end_face(f, L, which); n = 3 if which == 0 else 2; d = (far - near) / n
        for s in (-1, 1):
            m = s * (near + far) / 2; B("Kick plate", METAL, (far - near, 0.15, 0.05), W, (m, 0.085, 0.025)); B("Rail back", GREY, (far - near, 0.13, 0.018), W, (m, 1.14, 0.010), c=0); B("Service rail", BRUSHED, (far - near, 0.075, 0.022), W, (m, 1.150, 0.031), c=0.005); B("Rail stripe", I_ORANGE, (far - near, 0.028, 0.026), W, (m, 1.093, 0.017), c=0.004)
            for k in range(n): sheet(W, s * (near + (k + 0.5) * d), 0.632, d - 0.014, 0.86, tray=True)
        # the lunette over everything: upright boards cut to the vault
        e = -far; N = 10 if which == 0 else 8
        for k in range(N):
            a, b = -far + 2 * far * k / N + 0.008, -far + 2 * far * (k + 1) / N - 0.008; lo = 2.80
            hw = 1.0 if which == 0 else 2.80
            if which == 0 and abs((a + b) / 2) < 1.1: lo = 3.06
            if which == 1 and abs((a + b) / 2) < hw: lo = 4.26 if abs((a + b) / 2) < 1.4 else 3.84
            top = lambda x: arch_height(w, spring, apex, min(abs(x), w - 0.01)) - 0.19
            pts = [(a, lo), (b, lo)] + [(b + (a - b) * t / 5, top(b + (a - b) * t / 5)) for t in range(6)]
            if min(p[1] for p in pts[2:]) > lo + 0.1: prism("High board", PERF if k % 3 else PANEL, W, pts, 0.004, 0.03, 0.008)
    # --- hub end: numeral on one side, lockers on the other
    W = end_face(f, L, 0)
    sheet(W, -4.0, 2.0, 2.60, 1.50, PANEL, tray=False, mid=True); numeral(W, -4.0, 2.0, 0.030, 1.05); label(W, "ROVER BAY", -4.93, 1.40, 0.0308, 0.085, PLASTIC, "LEFT"); label(W, "KEEP WALKWAYS CLEAR", -3.07, 1.40, 0.0308, 0.055, PLASTIC, "RIGHT")
    sheet(W, -2.02, 2.0, 1.28, 1.50, GREY, 0.014, bolts=False); lean(isogrid(W, -2.02, 2.0, 1.26, 1.48, 0.21, z=0.013))
    B("Status mount", METAL, (0.5, 0.3, 0.05), W, (-2.02, 2.06, 0.05)); screen(W, -2.02, 2.06, 0.74, 0.46, "ROVER 1", "rings", 0.075, 4); note(W, -2.02, 1.74, "BATTERY   AIR   WATER", 0.56, 0.05, 0.036)
    for k, x in enumerate((2.02,)): quilt(W, x, 2.0, 1.28, 1.50, 4, 4, depth=0.055)
    B("Hook board", SLAT, (1.0, 0.14, 0.03), W, (2.02, 1.98, 0.070), c=0.008)
    for k in range(4): x = 1.66 + k * 0.24; pipe("Coat hook", BRUSHED, W, [(x, 1.98, 0.08), (x, 1.96, 0.15), (x, 2.02, 0.16)], 0.007, 6)
    gloves(W, 1.66, 1.95, 0.15); vest(W, 2.14, 1.98, 0.14)
    shift_board(W, 3.49); lockers(W, 4.32, 5.26)
    # --- big door end
    W = end_face(f, L, 1)
    sheet(W, -4.07, 2.0, 2.42, 1.50, PANEL, mid=True); numeral(W, -4.07, 2.0, 0.030, 1.05); label(W, "GARAGE DOOR", -4.94, 1.40, 0.0308, 0.075, PLASTIC, "LEFT")
    sheet(W, 3.46, 2.0, 1.20, 1.50, PANEL, mid=False); quilt(W, 4.70, 2.0, 1.20, 1.50, 4, 4, depth=0.055); door_control(W, 3.50)
    lean(gauge(W, 4.45, 2.15, 0.10, 0.056, 0.45, "OUTSIDE")); lean(gauge(W, 4.90, 2.15, 0.10, 0.056, 0.62, "INSIDE"))

def numeral(W, x, y, z, size):
    """The room's number, painted big, with a stencil gap and a fine line under it."""
    o = label(W, "03", x, y + 0.08, z + 0.0008, size, I_ORANGE); B("Numeral line", I_ORANGE, (1.9, 0.014, 0.0015), W, (x, y - 0.42, z + 0.001), c=0); return o

def door_control(W, x):
    B("Door box", GREY, (0.52, 0.74, 0.12), W, (x, 1.86, 0.09), c=0.015); B("Door box lid", PANEL, (0.48, 0.70, 0.016), W, (x, 1.86, 0.156), c=0.006); V = W @ Matrix.Translation((x, 1.86, 0.164))
    screen(V, 0, 0.17, 0.38, 0.26, "BIG DOOR", "list", 0.0, 9)
    for k, (m, t) in enumerate(((D_GREEN, "OPEN"), (D_AMBER, "STOP"), (D_WHITE, "CLOSE"))):
        c = -0.14 + k * 0.14; fcyl("Button ring", BRUSHED, V, 0.040, 0.018, (c, -0.10, 0.009), "z", 16); fcyl("Button", m, V, 0.026, 0.026, (c, -0.10, 0.014), "z", 14); note(V, c, -0.165, t, 0.10, 0.03, 0.0)
    note(V, 0, -0.27, "CHECK SEALS BEFORE OPENING", 0.40, 0.045, 0.0, HAZARD)
    for k in (-1, 0, 1): pipe("Conduit", GREY, W, [(x + k * 0.1, 2.23, 0.08), (x + k * 0.1, 2.75, 0.08)], 0.014, 8)
    for s in (-1, 1): B("Conduit clip", METAL, (0.30, 0.03, 0.045), W, (x, 2.48 + s * 0.14, 0.055), c=0.004)

def gloves(W, x, y, z):
    for s in (-1, 1): F = W @ Matrix.Translation((x + s * 0.035, y, z)) @ Matrix.Rotation(s * 0.1, 4, "Z"); prism("Glove", CLOTH_ORANGE if s < 0 else CLOTH_SLATE, F, [(-0.045, 0), (0.045, 0), (0.05, -0.15), (0.075, -0.19), (0.065, -0.24), (0.045, -0.21), (0.04, -0.31), (-0.04, -0.31), (-0.05, -0.16)], 0.0, 0.028, 0.009)

def vest(W, x, y, z):
    """A work apron with a bib and pockets on one of the hooks."""
    prism("Apron", CLOTH_SAND, W, [(x - 0.11, y - 0.02), (x + 0.11, y - 0.02), (x + 0.15, y - 0.24), (x + 0.24, y - 0.32), (x + 0.23, y - 0.70), (x - 0.23, y - 0.70), (x - 0.24, y - 0.32), (x - 0.15, y - 0.24)], z - 0.045, z - 0.018, 0.01)
    for s in (-1, 1): B("Apron pocket", CLOTH_SAND, (0.17, 0.16, 0.016), W, (x + s * 0.10, y - 0.50, z - 0.012), c=0.005); pipe("Apron strap", CLOTH_SLATE, W, [(x + s * 0.09, y - 0.03, z - 0.02), (x + s * 0.02, y + 0.03, z + 0.015)], 0.008, 6)

def shift_board(W, x):
    """A pin board with the week's papers and a key cabinet, all flat on the wall: the rover may back up as far as this."""
    sheet(W, x, 2.0, 1.56, 1.50, PANEL, mid=True); V = W @ Matrix.Translation((x - 0.24, 2.06, 0.030))
    B("Pin board", CLOTH_SLATE, (0.90, 0.92, 0.014), V, (0, 0, 0.007), c=0)
    for s in (-1, 1): B("Pin frame", TIMBER, (0.96, 0.03, 0.026), V, (0, s * 0.475, 0.013), c=0.004); B("Pin frame", SLAT, (0.03, 0.92, 0.026), V, (s * 0.465, 0, 0.013), c=0.004)
    for a, b, w_, h_, t, q, n in ((-0.26, 0.22, 0.30, 0.40, "SHIFTS", 0.01, 7), (0.10, 0.27, 0.28, 0.22, "TYRE CHECK", -0.03, 3), (0.33, 0.12, 0.17, 0.24, "DUST", 0.04, 3), (0.12, -0.12, 0.40, 0.28, "BAY PLAN", 0.0, 0), (-0.27, -0.25, 0.24, 0.32, "TORQUES", -0.02, 6)):
        P = V @ Matrix.Translation((a, b, 0.0165)) @ Matrix.Rotation(q, 4, "Z"); flat("Paper", PANEL, P, [(-w_ / 2, -h_ / 2), (w_ / 2, -h_ / 2), (w_ / 2, h_ / 2), (-w_ / 2, h_ / 2)], 0); fcyl("Pin", I_ORANGE, P, 0.008, 0.010, (0, h_ / 2 - 0.016, 0.005), "z", 8); label(P, t, 0, h_ / 2 - 0.050, 0.0015, 0.026, PLASTIC, fit=w_ * 0.8)
        for k in range(n):
            y = h_ / 2 - 0.085 - k * (h_ - 0.11) / n; bar = lambda c, m, l: flat("Paper line", m, P, [(c - l / 2, y - 0.004), (c + l / 2, y - 0.004), (c + l / 2, y + 0.004), (c - l / 2, y + 0.004)], 0.0022)
            bar(-w_ * 0.28, GREY, w_ * 0.24); bar(w_ * (0.10 + 0.05 * (k % 3)), I_ORANGE if k == 2 else GREY, w_ * (0.30 + 0.09 * (k % 2)))
        if not n:         # the bay in outline (gaps for the doors), with the rover in it
            for c, d, m, u, v in ((0, 0.075, GREY, 0.32, 0.008), (0, -0.075, GREY, 0.32, 0.008), (-0.156, 0.045, GREY, 0.008, 0.052), (-0.156, -0.045, GREY, 0.008, 0.052), (0.156, 0.06, GREY, 0.008, 0.022), (0.156, -0.06, GREY, 0.008, 0.022), (0.03, 0, I_ORANGE, 0.12, 0.05)): flat("Paper plan", m, P, [(c - u / 2, d - 0.03 - v / 2), (c + u / 2, d - 0.03 - v / 2), (c + u / 2, d - 0.03 + v / 2), (c - u / 2, d - 0.03 + v / 2)], 0.0022)
    V = W @ Matrix.Translation((x + 0.51, 2.18, 0.030)); B("Key box", GREY, (0.34, 0.44, 0.07), V, (0, 0, 0.035), c=0.010); B("Key box door", PANEL, (0.31, 0.41, 0.014), V, (0, 0, 0.078), c=0.005); label(V, "KEYS", 0, 0.11, 0.0852, 0.06, I_ORANGE); fcyl("Key box lock", BRUSHED, V, 0.014, 0.012, (0.11, -0.02, 0.090), "z", 10); note(V, 0, -0.13, "SIGN OUT", 0.20, 0.04, 0.085)
    lean(gauge(W, x + 0.51, 1.64, 0.085, 0.032, 0.4, "BAY AIR"))

def lockers(W, x0, x1):
    """Two tall lockers standing on a plinth in the corner of the hub end wall."""
    n = 2; p = (x1 - x0) / n; m = (x0 + x1) / 2; d0, d = 0.075, 0.36
    B("Bench locker", GREY, (x1 - x0, 2.42, d), W, (m, 1.29, d0 + d / 2), c=0.012); B("Locker plinth", PLASTIC, (x1 - x0 - 0.06, 0.08, d - 0.05), W, (m, 0.045, d0 + d / 2 - 0.02), c=0)
    for k in range(n):
        x = x0 + (k + 0.5) * p; z = d0 + d; B("Locker door", PANEL, (p - 0.022, 2.30, 0.022), W, (x, 1.30, z + 0.011), c=0.007)
        for q in range(5):
            for y in (2.16, 0.36): B("Locker slot", PLASTIC, (p * 0.52, 0.010, 0.003), W, (x, y + q * 0.034, z + 0.0225), c=0)
        B("Locker pull", BRUSHED, (0.026, 0.20, 0.026), W, (x + p * 0.36, 1.25, z + 0.034), c=0.006); B("Locker stripe", I_ORANGE if k == 1 else GREY, (p - 0.022, 0.05, 0.002), W, (x, 1.86, z + 0.0235), c=0)
        note(W, x - 0.04, 1.75, ("SUIT TOOLS", "GLOVES")[k], 0.26, 0.055, z + 0.022)
        for y in (0.5, 2.05): fcyl("Locker hinge", BRUSHED, W, 0.009, 0.07, (x - p / 2 + 0.013, y, z + 0.018), "y", 8)
    stow_bag(W @ Matrix.Translation((x0 + 0.30, 2.66, 0.10)), 0, 0, 0.54, 0.32, 0.30, CLOTH_SAND)

# ------------------------------------------------------------------ left wall
def fire_point(W):
    B("Fire board", RED, (0.98, 1.12, 0.022), W, (0, 1.90, 0.060), c=0.008); label(W, "FIRE POINT", 0, 2.36, 0.0718, 0.115, PANEL)
    for x in (-0.31, 0.0): extinguisher(W, x, 1.82, 0.071)
    for x, t in ((-0.31, "ELECTRICAL"), (0.0, "GENERAL")): note(W, x, 1.48, t, 0.25, 0.06, 0.071)
    B("Blanket box", RED, (0.24, 0.34, 0.12), W, (0.32, 1.99, 0.13), c=0.014); note(W, 0.32, 2.05, "FIRE BLANKET", 0.19, 0.05, 0.19)
    for s in (-1, 1): B("Blanket tape", PLASTIC, (0.022, 0.09, 0.008), W, (0.32 + s * 0.05, 1.79, 0.13), c=0)
    B("Alarm box", RED, (0.13, 0.13, 0.05), W, (0.32, 1.60, 0.095), c=0.008); fcyl("Alarm button", PANEL, W, 0.032, 0.014, (0.32, 1.60, 0.124), "z", 14); note(W, 0.32, 1.48, "PRESS HARD", 0.18, 0.04, 0.071)

def compressor(W):
    """Horizontal receiver, twin-cylinder pump with a belt guard, motor, gauges, wall-mounted regulator and hose reel."""
    y, z, r = 0.44, 0.62, 0.235
    turn(W @ Matrix.Translation((-0.56, y, z)) @ Matrix.Rotation(math.pi / 2, 4, "Y"), "Drum receiver", I_ORANGE, [(0, 0), (r * 0.55, 0.012), (r * 0.88, 0.05), (r, 0.12), (r, 1.0), (r * 0.88, 1.07), (r * 0.55, 1.108), (0, 1.12)], (0, 0, 0), 24)
    for x in (-0.40, 0.40):
        fring("Receiver seam", I_ORANGE, W, r + 0.001, 0.006, (x, y, z), "x", 24, 5)
        for q in (-1, 1): B("Receiver leg", METAL, (0.07, 0.25, 0.035), W, (x, 0.135, z + q * 0.15), (q * -0.22, 0, 0)); B("Receiver foot", RUBBER, (0.10, 0.03, 0.08), W, (x, 0.016, z + q * 0.18))
    B("Pump bed", METAL, (0.98, 0.022, 0.26), W, (0, y + r + 0.012, z)); top = y + r + 0.024
    fcyl("Motor", GREY, W, 0.10, 0.30, (0.26, top + 0.12, z - 0.01), "x", 18, None, 0.015)
    for k in range(7): fring("Motor fin", GREY, W, 0.101, 0.006, (0.15 + k * 0.036, top + 0.12, z - 0.01), "x", 16, 4)
    B("Motor foot", METAL, (0.2, 0.04, 0.2), W, (0.26, top + 0.02, z)); B("Motor box", PLASTIC, (0.12, 0.07, 0.08), W, (0.27, top + 0.24, z)); fcyl("Motor cowl", PLASTIC, W, 0.105, 0.04, (0.425, top + 0.12, z - 0.01), "x", 18, 0.09)
    B("Pump body", METAL, (0.20, 0.17, 0.18), W, (-0.23, top + 0.085, z), c=0.02)
    for q in (-1, 1):
        C = W @ Matrix.Translation((-0.23, top + 0.15, z)) @ Matrix.Rotation(q * 0.55, 4, "X"); fcyl("Pump barrel", BRUSHED, C, 0.05, 0.18, (0, 0.10, 0), "y", 12)
        for k in range(6): fcyl("Pump fin", BRUSHED, C, 0.073, 0.007, (0, 0.05 + k * 0.024, 0), "y", 14)
        B("Pump head", METAL, (0.13, 0.04, 0.12), C, (0, 0.205, 0)); pipe("Pump pipe", COPPER, C, [(0.05, 0.21, 0), (0.12, 0.21, 0), (0.12, 0.02, -q * 0.03)], 0.010, 7)
    fcyl("Belt guard", GREY, W, 0.17, 0.05, (-0.03, top + 0.18, z), "x", 24, None, 0.012); fcyl("Belt guard mesh", PERF, W, 0.135, 0.004, (-0.0025, top + 0.18, z), "x", 24); fcyl("Belt hub", ORANGE, W, 0.03, 0.012, (0.003, top + 0.18, z), "x", 12)
    note(stand(W, 0.0, z + r) @ Matrix.Rotation(math.pi / 2, 4, "X"), 0, y, "AIR  9 bar", 0.34, 0.085, 0.004)
    V = W @ Matrix.Translation((0.02, 0, 0)); sheet(V, 0.18, 1.46, 0.98, 0.34, GREY, 0.03, 0.044)
    for k, (t, q) in enumerate((("TANK", 0.7), ("LINE", 0.5))): lean(gauge(V, -0.12 + k * 0.22, 1.48, 0.075, 0.074, q, t))
    lean(valve(V @ Matrix.Translation((0, 0, 0.074)), 0.34, 1.48, 0.06, 0.06, GREY)); note(V, 0.53, 1.55, "AIR SUPPLY", 0.2, 0.05, 0.074)
    pipe("Air line", COPPER, W, [(0.46, 0.50, z - 0.16), (0.60, 0.50, 0.30), (0.60, 0.50, 0.10), (0.60, 1.30, 0.10)], 0.012, 8)
    hose_reel(W, 0.10, 2.15, 0.27, I_ORANGE, PLASTIC, "AIR")

def hose_reel(W, x, y, R, side, hose, title, z0=0.045):
    """A sprung reel on a wall bracket: two flanges, wound hose, a loose tail through a guide with a nozzle."""
    B("Reel plate", METAL, (0.30, 0.36, 0.014), W, (x, y, z0 + 0.007)); screws(W, x, y, 0.30, 0.36, z0 + 0.014, 0.035)
    fcyl("Reel axle", BRUSHED, W, 0.03, 0.26, (x, y, z0 + 0.13), "z", 12); c = z0 + 0.17
    for k, r_ in ((-1, 0.012), (1, 0.012)): fcyl("Reel flange", side, W, R, 0.010, (x, y, c + k * 0.085), "z", 28); fring("Reel rim", side, W, R, r_, (x, y, c + k * 0.085), "z", 22, 4)
    for a in range(5): q = 2 * math.pi * a / 5 + 0.3; fcyl("Reel hole", PLASTIC, W, R * 0.17, 0.004, (x + math.cos(q) * R * 0.62, y + math.sin(q) * R * 0.62, c + 0.0905), "z", 12)
    fcyl("Reel cap", BRUSHED, W, R * 0.24, 0.02, (x, y, c + 0.098), "z", 16, None, 0.005)
    for k in range(5): fring("Reel hose", hose, W, R * 0.86, 0.0165, (x, y, c - 0.066 + k * 0.033), "z", 16, 4)
    note(W, x, y, title, R * 0.42, 0.045, c + 0.108)
    q = x + R * 0.86; pipe("Reel tail", hose, W, [(q, y, c), (q, y - R * 0.9, c), (q - 0.02, y - R * 1.35, c), (q + 0.015, y - R * 1.75, c)], 0.0165, 8); B("Reel guide", METAL, (0.09, 0.03, 0.20), W, (q, y - R * 1.02, c - 0.08), c=0.006)
    fcyl("Hose nozzle", BRUSHED, W, 0.024, 0.09, (q + 0.02, y - R * 1.75 - 0.03, c), "y", 10); fcyl("Hose tip", COPPER, W, 0.012, 0.05, (q + 0.02, y - R * 1.75 - 0.09, c), "y", 8)

def shadow(W, pts, at=(0, 0), rot=0.0): flat("Tool shadow", CLOTH_SLATE, W, pts, 0.0022, at, rot)
def peg(W, x, y): fcyl("Peg", BRUSHED, W, 0.0045, 0.055, (x, y, 0.0275), "z", 6)

def spanner(W, x, y, l, m=None):
    """A combination spanner hanging by its ring: ring, waisted shank, open jaw."""
    m = m or BRUSHED; r = l * 0.085; z = 0.02
    fring("Spanner ring", m, W, r, r * 0.36, (x, y, z), "z", 14, 5); s = l * 0.032
    prism("Spanner", m, W, [(x - s, y - r), (x + s, y - r), (x + s * 0.8, y - l * 0.5), (x + s, y - l + r * 1.6), (x - s, y - l + r * 1.6), (x - s * 0.8, y - l * 0.5)], z - 0.005, z + 0.005, 0.002)
    j = r * 1.45; prism("Spanner jaw", m, W, [(-j * 0.45, j * 0.9), (j * 0.45, j * 0.9), (j, j * 0.2), (j * 0.95, -j * 0.75), (j * 0.5, -j), (j * 0.42, -j * 0.1), (-j * 0.42, -j * 0.1), (-j * 0.5, -j), (-j * 0.95, -j * 0.75), (-j, j * 0.2)], z - 0.006, z + 0.006, 0.002, at=(x, y - l + r), rot=0.26)
    k = r * 1.75; shadow(W, [(x - k, y + k), (x + k, y + k), (x + k, y - k), (x + s * 2.2, y - k * 1.2), (x + s * 2.2, y - l + k * 1.3), (x + k * 1.1, y - l + k * 0.8), (x + k * 1.1, y - l - k * 0.3), (x - k * 1.1, y - l - k * 0.3), (x - k * 1.1, y - l + k * 0.8), (x - s * 2.2, y - l + k * 1.3), (x - s * 2.2, y - k * 1.2), (x - k, y - k)]); peg(W, x, y + r * 0.6)

def hammer(W, x, y, l, kind=0):
    """y is the top of the head. 0: claw, 1: soft-faced mallet, 2: ball pein."""
    z = 0.032; h = l * 0.11
    prism("Hammer handle", SLAT, W, [(x - 0.011, y - h * 0.6), (x + 0.011, y - h * 0.6), (x + 0.013, y - l * 0.5), (x + 0.019, y - l * 0.75), (x + 0.015, y - l), (x - 0.015, y - l), (x - 0.019, y - l * 0.75), (x - 0.013, y - l * 0.5)], z - 0.010, z + 0.010, 0.005)
    if kind == 0:
        prism("Hammer head", METAL, W, [(x - 0.075, y - h * 0.85), (x - 0.075, y - h * 0.1), (x - 0.055, y - h * 0.1), (x - 0.045, y - h * 0.25), (x - 0.02, y), (x + 0.02, y), (x + 0.07, y - h * 0.35), (x + 0.10, y - h * 1.05), (x + 0.05, y - h * 0.75), (x + 0.02, y - h), (x - 0.02, y - h), (x - 0.045, y - h * 0.7), (x - 0.055, y - h * 0.85)], z - 0.014, z + 0.014, 0.004)
    elif kind == 1:
        fcyl("Mallet head", METAL, W, h * 0.5, 0.09, (x, y - h * 0.5, z), "x", 14)
        for s in (-1, 1): fcyl("Mallet face", I_ORANGE, W, h * 0.56, 0.035, (x + s * 0.062, y - h * 0.5, z), "x", 14, None, 0.006)
    else: B("Hammer head", BRUSHED, (0.05, h, 0.034), W, (x, y - h * 0.5, z), c=0.006); fcyl("Hammer face", BRUSHED, W, h * 0.42, 0.045, (x - 0.045, y - h * 0.5, z), "x", 12); fcyl("Hammer ball", BRUSHED, W, h * 0.40, 0.04, (x + 0.044, y - h * 0.5, z), "x", 12, h * 0.16)
    e = 0.012; a = 0.10 + e; shadow(W, [(x - a, y + e), (x + a + 0.012, y + e), (x + a + 0.012, y - h - e), (x + 0.03, y - h - e), (x + 0.032, y - l - e), (x - 0.032, y - l - e), (x - 0.03, y - h - e), (x - a, y - h - e)])
    for s in (-1, 1): peg(W, x + s * 0.027, y - h * 1.1 - 0.004)

def driver_rack(W, x, y, n=6):
    B("Driver rack", TIMBER, (n * 0.058 + 0.03, 0.022, 0.07), W, (x, y, 0.036), c=0.004); shadow(W, [(x - n * 0.029 - 0.02, y + 0.13), (x + n * 0.029 + 0.02, y + 0.13), (x + n * 0.029 + 0.02, y - 0.17), (x - n * 0.029 - 0.02, y - 0.17)])
    for k in range(n):
        c = x + (k - (n - 1) / 2) * 0.058; l = 0.15 - 0.014 * k; m = (I_ORANGE, PLASTIC)[k % 2]; turn(stand(W, c, 0.042), "Driver grip", m, [(0, 0), (0.010, 0.0), (0.014, 0.02), (0.012, 0.035), (0.0155, 0.055), (0.0155, 0.085), (0.010, 0.10), (0, 0.102)], (0, 0, y + 0.012), 9); fcyl("Driver blade", BRUSHED, W, 0.004, l, (c, y - 0.01 - l / 2, 0.042), "y", 6)

def clamp(W, x, y, l):
    """An F-clamp hanging by its fixed jaw."""
    z = 0.030; B("Clamp bar", BRUSHED, (0.022, l, 0.008), W, (x, y - l / 2, z), c=0.002)
    prism("Clamp jaw", METAL, W, [(x - 0.018, y + 0.012), (x + 0.10, y + 0.004), (x + 0.115, y - 0.022), (x + 0.085, y - 0.030), (x + 0.015, y - 0.032), (x - 0.018, y - 0.03)], z - 0.011, z + 0.011, 0.004); q = y - l * 0.60
    prism("Clamp slide", I_ORANGE, W, [(x - 0.022, q + 0.035), (x + 0.02, q + 0.02), (x + 0.115, q + 0.012), (x + 0.115, q - 0.018), (x + 0.02, q - 0.035), (x - 0.022, q - 0.03)], z - 0.012, z + 0.012, 0.004)
    fcyl("Clamp screw", BRUSHED, W, 0.007, 0.15, (x + 0.095, q - 0.005, z), "y", 7); fcyl("Clamp pad", METAL, W, 0.016, 0.01, (x + 0.095, q + 0.072, z), "y", 10); fcyl("Clamp grip", SLAT, W, 0.016, 0.10, (x + 0.095, q - 0.125, z), "y", 9, 0.012)
    shadow(W, [(x - 0.035, y + 0.026), (x + 0.13, y + 0.018), (x + 0.13, y - 0.05), (x + 0.035, y - 0.05), (x + 0.035, q + 0.09), (x + 0.13, q + 0.09), (x + 0.13, q - 0.19), (x + 0.065, q - 0.19), (x + 0.035, y - l - 0.012), (x - 0.035, y - l - 0.012)]); peg(W, x + 0.03, y - 0.037)

def torque_wrench(W, x, y, l, rot=0.0):
    V = W @ Matrix.Translation((x, y, 0)) @ Matrix.Rotation(rot, 4, "Z"); z = 0.034
    fcyl("Torque tube", BRUSHED, V, 0.011, l * 0.62, (l * 0.43, 0, z), "x", 10); fcyl("Torque grip", PLASTIC, V, 0.017, l * 0.26, (l * 0.87, 0, z), "x", 10, None, 0.004); fcyl("Torque scale", I_ORANGE, V, 0.0185, 0.035, (l * 0.72, 0, z), "x", 10)
    fcyl("Torque head", METAL, V, 0.032, 0.026, (l * 0.055, 0, z), "z", 16, None, 0.005); B("Torque neck", METAL, (0.06, 0.03, 0.018), V, (l * 0.12, 0, z), c=0.004); B("Torque drive", BRUSHED, (0.018, 0.018, 0.02), V, (l * 0.055, 0, z + 0.02), c=0)
    shadow(V, [(-0.005, 0.045), (l * 0.12, 0.045), (l * 0.16, 0.026), (l * 1.02, 0.03), (l * 1.02, -0.03), (l * 0.16, -0.026), (l * 0.12, -0.045), (-0.005, -0.045)][::-1])
    for q in (0.3, 0.68): peg(V, l * q, -0.018)

def pliers(W, x, y, m):
    z = 0.024
    for s in (-1, 1):
        prism("Plier jaw", BRUSHED, W, [(x + s * 0.002, y), (x + s * 0.010, y), (x + s * 0.020, y - 0.05), (x + s * 0.002, y - 0.065)][::s], z - 0.006, z + 0.006, 0.002)
        prism("Plier grip", m, W, [(x + s * 0.003, y - 0.075), (x + s * 0.017, y - 0.068), (x + s * 0.034, y - 0.12), (x + s * 0.030, y - 0.20), (x + s * 0.018, y - 0.20), (x + s * 0.020, y - 0.12)][::s], z - 0.007, z + 0.007, 0.003)
    fcyl("Plier rivet", METAL, W, 0.013, 0.017, (x, y - 0.062, z), "z", 12); shadow(W, [(x - 0.018, y + 0.01), (x + 0.018, y + 0.01), (x + 0.046, y - 0.12), (x + 0.042, y - 0.215), (x - 0.042, y - 0.215), (x - 0.046, y - 0.12)]); peg(W, x, y - 0.088)

def hacksaw(W, x, y):
    z = 0.026; pipe("Saw frame", METAL, W, [(x - 0.15, y - 0.09, z), (x - 0.15, y, z), (x + 0.13, y, z), (x + 0.13, y - 0.09, z)], 0.007, 6); B("Saw blade", BRUSHED, (0.29, 0.013, 0.0025), W, (x - 0.01, y - 0.088, z), c=0)
    prism("Saw grip", I_ORANGE, W, [(x + 0.125, y + 0.005), (x + 0.155, y + 0.01), (x + 0.195, y - 0.09), (x + 0.175, y - 0.115), (x + 0.15, y - 0.10), (x + 0.12, y - 0.10)], z - 0.012, z + 0.012, 0.004)
    shadow(W, [(x - 0.165, y + 0.018), (x + 0.165, y + 0.02), (x + 0.212, y - 0.09), (x + 0.18, y - 0.13), (x - 0.165, y - 0.108)][::-1])
    for q in (-0.07, 0.07): peg(W, x + q, y - 0.012)

def pegboards(W1, W2):
    """Two holed boards over the bench, one either side of the rib."""
    for i, W in enumerate((W1, W2)):
        B("Board frame", METAL, (1.47, 1.44, 0.03), W, (0, 1.985, 0.030), c=0.006); B("Tool board", PERF, (1.42, 1.39, 0.012), W, (0, 1.985, 0.0485), c=0.003); V = W @ Matrix.Translation((0, 0, 0.0555))
        if i == 0:
            for k in range(8): spanner(V, -0.62 + k * 0.088 + 0.0009 * k * k, 2.56, 0.40 - k * 0.030)
            note(V, -0.36, 2.635, "SPANNERS 8-32", 0.24, 0.036)
            for k, l in enumerate((0.33, 0.30, 0.28)): hammer(V, 0.24 + k * 0.205, 2.55, l, k)
            note(V, 0.44, 2.635, "HAMMERS", 0.17, 0.036)
            torque_wrench(V, -0.63, 1.985, 0.62); torque_wrench(V, -0.63, 1.865, 0.46); note(V, -0.52, 2.055, "TORQUE", 0.14, 0.034)
            driver_rack(V, 0.42, 2.01, 7); hacksaw(V, 0.38, 1.70)
            for k, m in enumerate((I_ORANGE, PLASTIC, CABLE_BLUE, I_ORANGE)): pliers(V, -0.57 + k * 0.125, 1.735, m)
            # sockets on a rail
            B("Socket rail", METAL, (0.30, 0.022, 0.012), V, (0.0, 1.62, 0.006), c=0.003)
            for k in range(7): r = 0.022 - k * 0.0017; fcyl("Socket", BRUSHED, V, r, 0.045, (-0.125 + k * 0.042, 1.62, 0.034), "z", 10, None, 0.003); fcyl("Socket bore", PLASTIC, V, r * 0.6, 0.002, (-0.125 + k * 0.042, 1.62, 0.057), "z", 6)
        else:
            for k, l in enumerate((0.52, 0.46, 0.40, 0.36)): clamp(V, -0.62 + k * 0.165, 2.57, l)
            note(V, -0.36, 2.635, "CLAMPS", 0.15, 0.036)
            bins(V, 0.36, 2.42, 4, 3)
            for k, m in enumerate((CABLE_RED, HAZARD, PLASTIC, PANEL)):       # tape rolls on a rod
                fring("Tape roll", m, V, 0.043, 0.014, (-0.56 + k * 0.047, 1.80, 0.066), "x", 16, 6)
            pipe("Tape rod", BRUSHED, V, [(-0.62, 1.80 + 0.024, 0.0), (-0.62, 1.80 + 0.024, 0.066), (-0.34, 1.80 + 0.024, 0.066), (-0.34, 1.80 + 0.024, 0.0)], 0.006, 6)
            tube("Lead coil", CABLE_BLUE, V, [(-0.12 + (0.085 + 0.004 * (k % 3)) * math.sin(k * 0.35), 1.77 + (0.10 + 0.003 * (k % 4)) * math.cos(k * 0.35), 0.02 + 0.0008 * k) for k in range(56)], 0.007, 4); peg(V, -0.12, 1.858)
            screen(V, 0.36, 1.70, 0.52, 0.34, "JOB 14: FRONT HUB", "list", 0.03, 21); B("Screen arm", METAL, (0.12, 0.12, 0.03), V, (0.36, 1.70, 0.015))

def bins(V, x, y, nx, ny, w=0.145, h=0.105, d=0.15):
    """Open-fronted parts bins hung on a louvred strip, some with nuts and washers in them."""
    rd = random.Random(3)
    for j in range(ny):
        yy = y - j * (h + 0.055); B("Bin strip", METAL, (nx * (w + 0.008), 0.05, 0.008), V, (x, yy + h * 0.38, 0.004), c=0.002)
        for i in range(nx):
            xx = x + (i - (nx - 1) / 2) * (w + 0.008); m = (GREY, I_ORANGE, GREY, PANEL)[(i + j * 3) % 4]; t = 0.004; S_ = V @ Matrix.Translation((xx, yy, 0.008)) @ Matrix.Rotation(-math.pi / 2, 4, "Y"); side = [(0, -h / 2), (d * 0.82, -h / 2), (d, -h * 0.05), (d * 0.55, h / 2), (0, h / 2)]
            for s in (-1, 1): prism("Bin side", m, S_, side, s * (w / 2 - t / 2) - t / 2, s * (w / 2 - t / 2) + t / 2)
            B("Bin floor", m, (w, t, d * 0.82), V, (xx, yy - h / 2 + t / 2, 0.008 + d * 0.41), c=0); B("Bin lip", m, (w, h * 0.46, t), V, (xx, yy - h * 0.27, 0.008 + d * 0.90), (0.42, 0, 0), 0); B("Bin back", m, (w, h, t), V, (xx, yy, 0.010), c=0)
            B("Bin tag", PANEL, (w * 0.5, 0.022, 0.002), V, (xx, yy - h * 0.26, 0.008 + d * 0.90 + 0.004), (0.42, 0, 0), 0); B("Bin fill", (BRUSHED, METAL, COPPER)[rd.randint(0, 2)], (w - 0.012, 0.03, d * 0.72), V, (xx, yy - h * 0.18, 0.008 + d * 0.40), (0.12, 0, 0), 0)
            for q in range(3): fcyl("Bin nut", BRUSHED, V, 0.013, 0.012, (xx + rd.uniform(-0.05, 0.05), yy - h * 0.18 + 0.022, 0.03 + rd.uniform(0.02, 0.07)), "y", 6)

def workbench(Wm):
    """A machinist's bench 3.1 m long across two bays. Wm is the frame at the rib between them."""
    g, z0, D = 3.10, 0.20, 0.78; zc = z0 + D / 2; H = 0.93
    for k in range(5): B("Bench board", TIMBER, (g, 0.056, D / 5 - 0.0015), Wm, (0, H - 0.028, z0 + (k + 0.5) * D / 5), c=0.004)      # laminated top
    B("Bench apron", METAL, (g - 0.06, 0.05, D - 0.08), Wm, (0, H - 0.083, zc - 0.01), c=0.005); B("Bench upstand", TIMBER, (g, 0.09, 0.022), Wm, (0, H + 0.045, z0 + 0.011), c=0.004)
    front = z0 + D - 0.045
    for x, n in ((-1.12, 4), (0.42, 3)):         # two drawer pedestals
        B("Bench body", GREY, (0.78, 0.74, D - 0.12), Wm, (x, 0.475, zc - 0.03), c=0.01); B("Bench plinth", PLASTIC, (0.72, 0.10, D - 0.2), Wm, (x, 0.052, zc - 0.04), c=0); hs = (0.12, 0.15, 0.19, 0.26) if n == 4 else (0.15, 0.24, 0.33); y = 0.838
        for k, h in enumerate(hs):
            y -= h; B("Drawer front", PANEL, (0.75, h - 0.012, 0.022), Wm, (x, y + h / 2, front - 0.028), c=0.006); B("Drawer pull", BRUSHED, (0.52, 0.018, 0.026), Wm, (x, y + h - 0.030, front - 0.010), c=0.005)
            note(Wm, x - 0.22, y + h * 0.5 - 0.02, (("TAPS AND DIES", "MEASURING", "BEARINGS", "SEALS"), ("ELECTRICAL", "DRILL", "HEAVY TOOLS"))[0 if n == 4 else 1][k], 0.18, 0.034, front - 0.0165)
    for x in (-0.06 - 0.30, 1.50): 
        if x > 0: B("Bench leg", METAL, (0.06, 0.85, 0.06), Wm, (x, 0.425, front - 0.06)); B("Bench leg", METAL, (0.06, 0.85, 0.06), Wm, (x, 0.425, z0 + 0.05))
    B("Bench shelf", METAL, (0.66, 0.03, D - 0.16), Wm, (1.16, 0.22, zc - 0.03)); crate_case(stand(Wm, 1.14, zc - 0.02), 0, 0, 0.236, 0.56, 0.40, 0.30, CLOTH_SLATE, "WINCH KIT")
    B("Bench stretcher", METAL, (0.76, 0.05, 0.03), Wm, (-0.35, 0.52, z0 + 0.03)); fcyl("Waste bin", PLASTIC, Wm, 0.15, 0.40, (-0.35, 0.212, z0 + 0.30), "y", 18, 0.17); fring("Waste bin lip", BRUSHED, Wm, 0.168, 0.008, (-0.35, 0.412, z0 + 0.30), "y", 18, 5)
    # --- on the bench
    vice(Wm @ Matrix.Translation((-0.35, H, z0 + D - 0.16)))
    B("Cutting mat", CLOTH_SLATE, (0.62, 0.006, 0.42), Wm, (-1.10, H + 0.003, z0 + 0.50), c=0.002)
    # a wheel hub in pieces on the mat
    F = stand(Wm, -1.22, z0 + 0.52); turn(F, "Hub part", BRUSHED, [(0, 0), (0.11, 0), (0.11, 0.022), (0.07, 0.03), (0.06, 0.07), (0.035, 0.075), (0.03, 0.03), (0, 0.03)], (0, 0, H + 0.0065), 20)
    for k in range(6): a = math.pi * k / 3; fcyl("Hub stud", COPPER, F, 0.007, 0.04, (0.088 * math.cos(a), 0.088 * math.sin(a), H + 0.045), "z", 6)
    fring("Bearing", BRUSHED, F, 0.045, 0.013, (0.24, -0.03, H + 0.0195), "z", 18, 8); fring("Bearing seal", PLASTIC, F, 0.03, 0.005, (0.24, 0.11, H + 0.0115), "z", 16, 6)
    for k in range(4): fcyl("Loose bolt", BRUSHED, F, 0.011, 0.014, (0.33, -0.10 + k * 0.035, H + 0.013), "z", 6)
    spanner_flat = Wm @ Matrix.Translation((-0.80, H - 0.013, z0 + 0.42)) @ Matrix.Rotation(-math.pi / 2, 4, "X") @ Matrix.Rotation(0.5, 4, "Z"); s = 0.007
    prism("Spanner", BRUSHED, spanner_flat, [(-s, 0.1), (s, 0.1), (s, -0.1), (-s, -0.1)], 0.014, 0.023, 0.002); fring("Spanner ring", BRUSHED, spanner_flat, 0.017, 0.006, (0, 0.112, 0.0195), "z", 12, 5)
    for k, (r, h, m) in enumerate(((0.036, 0.15, HAZARD), (0.032, 0.19, GREY), (0.04, 0.12, CABLE_BLUE))): c = (0.10 + k * 0.10, z0 + 0.10); turn(stand(Wm, *c), "Can", m, [(0, 0), (r, 0), (r, h), (r * 0.5, h + 0.02), (r * 0.3, h + 0.05), (0, h + 0.05)], (0, 0, H + 0.001), 14); fcyl("Can label", PANEL, Wm, r + 0.001, h * 0.45, (c[0], H + h * 0.5, c[1]), "y", 14)
    fcyl("Cloth roll", QUILT, Wm, 0.055, 0.22, (0.50, H + 0.057, z0 + 0.12), "x", 16, None, 0.01); fcyl("Cloth core", CLOTH_SAND, Wm, 0.018, 0.224, (0.50, H + 0.057, z0 + 0.12), "x", 10)
    drill(Wm @ Matrix.Translation((0.86, H, z0 + 0.20)))
    crate_case(stand(Wm, 1.30, z0 + 0.36), 0, 0, H + 0.001, 0.34, 0.24, 0.17, I_ORANGE, "TORQUE", -0.12)
    B("Tablet", PLASTIC, (0.26, 0.19, 0.010), Wm, (0.42, H + 0.012, z0 + 0.50), (-math.pi / 2, 0, 0.25)); B("Tablet glass", D_DIM, (0.23, 0.16, 0.002), Wm, (0.42, H + 0.0182, z0 + 0.50), (-math.pi / 2, 0, 0.25), 0)
    # task lamp: base, two arms with springs, a cone head over the mat
    p = [Vector((-0.66, H, z0 + 0.12)), Vector((-0.74, H + 0.36, z0 + 0.16)), Vector((-0.98, H + 0.56, z0 + 0.40))]; fcyl("Task lamp base", METAL, Wm, 0.08, 0.022, (p[0].x, H + 0.011, p[0].z), "y", 18, None, 0.005)
    for a, b in zip(p, p[1:]):
        for s in (-1, 1): pipe("Task lamp arm", BRUSHED, Wm, [a + Vector((0, 0.02, s * 0.014)), b + Vector((0, 0, s * 0.014))], 0.006, 6)
        fcyl("Task lamp knuckle", I_ORANGE, Wm, 0.018, 0.045, b, "z", 12)
    C = Wm @ Matrix.Translation(p[2] + Vector((-0.02, -0.03, 0.03))) @ Matrix.Rotation(math.pi / 2 + 0.35, 4, "X") @ Matrix.Rotation(-0.25, 4, "Y"); turn(C, "Task lamp head", I_ORANGE, [(0, -0.05), (0.028, -0.05), (0.034, 0.0), (0.085, 0.09), (0.080, 0.09), (0.030, 0.004), (0, 0.004)], (0, 0, 0), 18); fcyl("Task lamp bulb", WARM, C, 0.055, 0.008, (0, 0, 0.062), "z", 14)

def vice(F):
    """A bench vice at the front edge: swivel base, fixed jaw with anvil, sliding jaw, screw and bar. y up, z to the user."""
    fcyl("Vice base", METAL, F, 0.095, 0.03, (0, 0.015, 0), "y", 20, None, 0.006); fcyl("Vice neck", METAL, F, 0.06, 0.05, (0, 0.055, 0), "y", 16); B("Vice anvil", METAL, (0.09, 0.05, 0.10), F, (0, 0.125, -0.07), c=0.012)
    P = F @ Matrix.Rotation(-math.pi / 2, 4, "Y")       # side outline (x' = z out, y' = y)
    prism("Vice back jaw", CABLE_BLUE, P, [(-0.07, 0.07), (0.035, 0.07), (0.035, 0.205), (-0.005, 0.205), (-0.02, 0.15), (-0.07, 0.14)], -0.065, 0.065, 0.01); B("Vice slide", BRUSHED, (0.06, 0.05, 0.20), F, (0, 0.10, 0.10), c=0.006)
    prism("Vice front jaw", CABLE_BLUE, P, [(0.085, 0.07), (0.165, 0.07), (0.165, 0.125), (0.125, 0.205), (0.085, 0.205)], -0.065, 0.065, 0.01)
    for z in (0.039, 0.081): B("Vice plate", BRUSHED, (0.15, 0.045, 0.008), F, (0, 0.185, z), c=0.002)
    fcyl("Vice screw", BRUSHED, F, 0.014, 0.12, (0, 0.10, 0.215), "z", 10); fcyl("Vice boss", BRUSHED, F, 0.024, 0.035, (0, 0.10, 0.262), "z", 12); C = F @ Matrix.Translation((0, 0.10, 0.265)) @ Matrix.Rotation(0.5, 4, "Z"); fcyl("Vice bar", BRUSHED, C, 0.008, 0.24, (0, 0.03, 0), "y", 8)
    for y in (-0.09, 0.15): fcyl("Vice knob", BRUSHED, C, 0.014, 0.018, (0, y, 0), "y", 10)

def drill(F):
    """A cordless drill standing on its battery."""
    B("Drill battery", PLASTIC, (0.085, 0.055, 0.13), F, (0, 0.028, 0), c=0.01); P = F @ Matrix.Rotation(-math.pi / 2, 4, "Y"); prism("Drill grip", PLASTIC, P, [(-0.035, 0.05), (0.02, 0.05), (0.03, 0.16), (-0.025, 0.16)], -0.018, 0.018, 0.006)
    prism("Drill body", I_ORANGE, P, [(-0.075, 0.155), (0.075, 0.155), (0.085, 0.20), (0.07, 0.228), (-0.07, 0.228), (-0.085, 0.20)], -0.032, 0.032, 0.01); fcyl("Drill chuck", METAL, F, 0.027, 0.06, (0, 0.192, 0.112), "z", 12, 0.016); fcyl("Drill bit", BRUSHED, F, 0.004, 0.09, (0, 0.192, 0.185), "z", 6)

def tool_chest(W):
    """Roller chest with a top box, on castors, and a few things left on it."""
    x, D, z0 = 0.0, 0.50, 0.21; zc = z0 + D / 2; w = 1.12
    B("Bench chest", I_ORANGE, (w, 0.84, D), W, (x, 0.58, zc), c=0.014); B("Chest base", PLASTIC, (w - 0.04, 0.05, D - 0.04), W, (x, 0.145, zc), c=0.006); y = 0.985; f_ = z0 + D
    for k, h in enumerate((0.10, 0.10, 0.14, 0.18, 0.27)):
        y -= h + 0.006; B("Chest drawer", I_ORANGE, (w - 0.08, h, 0.020), W, (x, y + h / 2, f_ + 0.010), c=0.006); B("Chest pull", BRUSHED, (w - 0.10, 0.020, 0.020), W, (x, y + h - 0.014, f_ + 0.024), c=0.006); note(W, x - 0.40, y + h * 0.42, ("SOCKETS", "HEX KEYS", "PULLERS", "GREASE", "HYDRAULIC")[k], 0.16, 0.034, f_ + 0.020)
    fcyl("Chest lock", BRUSHED, W, 0.012, 0.01, (x + 0.48, 0.99, f_ + 0.002), "z", 10)
    for a in (-1, 1):
        for q in (-1, 1): fcyl("Castor", RUBBER, W, 0.055, 0.035, (a * 0.46, 0.056, zc + q * 0.17), "x", 16, None, 0.006); B("Castor fork", BRUSHED, (0.055, 0.05, 0.05), W, (a * 0.46, 0.105, zc + q * 0.17), c=0.004)
    pipe("Chest handle", BRUSHED, W, [(-w / 2, 0.88, zc - 0.13), (-w / 2 - 0.06, 0.88, zc - 0.13), (-w / 2 - 0.06, 0.88, zc + 0.13), (-w / 2, 0.88, zc + 0.13)], 0.012, 8)
    B("Bench chest top", RUBBER, (w, 0.012, D), W, (x, 1.008, zc), c=0.003)
    tb = 0.36; B("Bench top box", I_ORANGE, (0.92, 0.36, tb), W, (0.06, 1.20, z0 + tb / 2 + 0.02), c=0.012); y = 1.335
    for k in range(3): y -= 0.088; B("Chest drawer", I_ORANGE, (0.86, 0.082, 0.016), W, (0.06, y + 0.041, z0 + tb + 0.028), c=0.005); B("Chest pull", BRUSHED, (0.84, 0.016, 0.016), W, (0.06, y + 0.068, z0 + tb + 0.039), c=0.004)
    pipe("Chest handle", BRUSHED, W, [(-0.12, 1.38, z0 + 0.2), (-0.12, 1.43, z0 + 0.2), (0.24, 1.43, z0 + 0.2), (0.24, 1.38, z0 + 0.2)], 0.010, 8)
    fcyl("Grease gun", BRUSHED, W, 0.028, 0.26, (-0.44 + 0.02, 1.044, f_ - 0.09), "x", 12)
    # service panel above: breakers and a small screen
    sheet(W, 0, 1.985, 1.47, 1.49, PANEL, mid=True); B("Breaker box", GREY, (0.56, 0.72, 0.09), W, (-0.34, 2.05, 0.075), c=0.012); B("Breaker well", PLASTIC, (0.46, 0.50, 0.004), W, (-0.34, 2.02, 0.1215), c=0)
    for r in range(3):
        for k in range(8): B("Breaker", PANEL if (r, k) != (1, 5) else D_AMBER, (0.040, 0.085, 0.022), W, (-0.52 + k * 0.052, 2.17 - r * 0.15, 0.133), c=0.003); B("Breaker toggle", PLASTIC, (0.018, 0.026, 0.02), W, (-0.52 + k * 0.052, 2.17 - r * 0.15 + (0.015 if (r, k) != (1, 5) else -0.015), 0.150), c=0)
    note(W, -0.34, 2.355, "CRANE  LIGHTS  AIR", 0.40, 0.045, 0.120); screen(W, 0.36, 2.10, 0.52, 0.40, "POWER", "bars", 0.030, 12)
    for k in range(4): x_ = 0.18 + k * 0.12; B("Socket plate", GREY, (0.10, 0.12, 0.014), W, (x_, 1.66, 0.037), c=0.004); fcyl("Socket mouth", PLASTIC, W, 0.032, 0.012, (x_, 1.655, 0.047), "z", 14); B("Socket flap", I_ORANGE if k == 0 else METAL, (0.07, 0.014, 0.022), W, (x_, 1.70, 0.052), c=0.003)
    for k in range(3): pipe("Conduit", GREY, W, [(-0.46 + k * 0.12, 2.41, 0.075), (-0.46 + k * 0.12, 2.84, 0.075)], 0.014, 8)

# ------------------------------------------------------------------ the spare wheels
TYRE = [(-.235, .395), (-.250, .46), (-.238, .535), (-.19, .582), (-.10, .602), (0, .607), (.10, .602), (.19, .582), (.238, .535), (.250, .46), (.235, .395)]
def tyre_at(t):
    """Point (across, radius) at t (0..1) over the tyre's section."""
    q = max(0, min(0.9999, t)) * (len(TYRE) - 1); i = int(q); a, b = TYRE[i], TYRE[i + 1]; k = q - i; return a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k

def wheel(F, seed=0):
    """The rover's tyre: a springy sheet of crossed wires with steel bars across it, on a spoked rim. F: axle along z, z to the room."""
    n = 40; bm = bmesh.new(); prof = [(x * 0.97, r - 0.012) for x, r in TYRE] + [(0.20, 0.38), (-0.20, 0.38)]; g = [[bm.verts.new((r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), x)) for x, r in prof] for i in range(n)]
    for i in range(n):
        for j in range(len(prof)): bm.faces.new((g[i][j], g[(i + 1) % n][j], g[(i + 1) % n][(j + 1) % len(prof)], g[i][(j + 1) % len(prof)]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); o = mesh_obj(bm, "Spare tyre", [PLASTIC]); o.matrix_world = F
    # wires both ways: flat-topped ribbons lying on the section
    bm = bmesh.new(); N, M = 36, 9
    for d in (-1, 1):
        for k in range(N):
            rows = []
            for i in range(M + 1):
                t = i / M; x, r = tyre_at(t); a = 2 * math.pi * k / N + d * 0.34 * (t - 0.5) * 2; lift = 0.004 * (1 if (i + (d > 0)) % 2 else -1); w_ = 0.0085
                rows.append([bm.verts.new(((r + lift - 0.002) * math.cos(a + e / r), (r + lift - 0.002) * math.sin(a + e / r), x)) for e in (-w_, w_)])
            for p, q in zip(rows, rows[1:]): bm.faces.new((p[0], p[1], q[1], q[0]))
    bm.normal_update()
    for q in bm.faces:       # face away from the tyre's core ring
        c = q.calc_center_median(); a = math.atan2(c.y, c.x); core = Vector((0.49 * math.cos(a), 0.49 * math.sin(a), 0))
        if q.normal.dot(c - core) < 0: q.normal_flip()
    mesh_obj(bm, "Tyre weave", [BRUSHED]).matrix_world = F
    # grousers: swept bars from the middle over each shoulder
    bm = bmesh.new(); bars = 26
    for k in range(bars):
        for s in (-1, 1):
            rows = []
            for i in range(7):
                t = i / 6; x, r = tyre_at(0.5 + s * (0.02 + 0.40 * t)); a = 2 * math.pi * (k + (0.5 if s > 0 else 0)) / bars + 0.20 * t ** 1.4; hi = 0.020 * min(1, 0.5 + t * 4, (1 - t) * 4 + 0.35); wd = 0.014 / 0.6
                nx = (0.0 if t < 0.55 else (t - 0.55) * 1.9 * s); rows.append([bm.verts.new(((r + h * hi) * math.cos(a + e * wd), (r + h * hi) * math.sin(a + e * wd), x + nx * hi * h)) for e, h in ((-1.2, -0.2), (-0.8, 1), (0.8, 1), (1.2, -0.2))])
            for p, q in zip(rows, rows[1:]):
                for j in range(3): bm.faces.new((p[j], p[j + 1], q[j + 1], q[j]) if s < 0 else (p[j], q[j], q[j + 1], p[j + 1]))
            for e, flip in ((rows[0], 0), (rows[-1], 1)): bm.faces.new(e if (flip == 0) == (s > 0) else e[::-1])
    mesh_obj(bm, "Tyre bar", [STEEL]).matrix_world = F
    turn(F, "Wheel rim", BRUSHED, [(0.420, 0.225), (0.428, 0.250), (0.415, 0.266), (0.385, 0.262), (0.375, 0.20), (0.345, 0.10)], (0, 0, 0), 32); turn(F, "Wheel barrel", PLASTIC, [(0.372, 0.21), (0.345, 0.06), (0.0, 0.06)], (0, 0, 0), 32)
    for k in range(10):       # curved spokes
        q0 = 2 * math.pi * k / 10
        pts = [(0.10 + 0.27 * i / 4, q0 + 0.23 * math.sin(math.pi * i / 8) ** 1.2) for i in range(5)]; hw = 0.017
        prism("Wheel spoke", BRUSHED, F, [(r * math.cos(a) + hw * math.sin(a), r * math.sin(a) - hw * math.cos(a)) for r, a in pts] + [(r * math.cos(a) - hw * math.sin(a), r * math.sin(a) + hw * math.cos(a)) for r, a in pts[::-1]], 0.13, 0.185)
    turn(F, "Wheel cap", GREY, [(0.13, 0.06), (0.135, 0.19), (0.10, 0.205), (0.055, 0.222), (0.05, 0.24), (0, 0.24)], (0, 0, 0), 20); fring("Wheel band", I_ORANGE, F, 0.135, 0.008, (0, 0, 0.17), "z", 20, 5)
    for k in range(8): a = 2 * math.pi * k / 8; fcyl("Wheel nut", METAL, F, 0.013, 0.014, (0.112 * math.cos(a), 0.112 * math.sin(a), 0.208), "z", 6)

def tyre_rack(W1, W2):
    """Spare wheels on stub axles: one low in each bay and one above, on a frame of square tube fixed to the floor and wall."""
    for W, ys in ((W1, (0.70, 1.98)), (W2, (0.70,))):
        H = 2.68 if len(ys) > 1 else 1.40
        for s in (-1, 1): B("Rack post", METAL, (0.07, H, 0.07), W, (s * 0.24, H / 2, 0.10)); B("Rack foot", METAL, (0.12, 0.016, 0.52), W, (s * 0.24, 0.010, 0.30)); pipe("Rack brace", METAL, W, [(s * 0.24, 0.03, 0.54), (s * 0.24, 0.30, 0.13)], 0.02, 6)
        for y in ys:
            B("Rack bar", METAL, (0.55, 0.09, 0.05), W, (0, y, 0.145)); fcyl("Rack axle", BRUSHED, W, 0.05, 0.30, (0, y, 0.30), "z", 14); wheel(W @ Matrix.Translation((0, y, 0.46)) @ Matrix.Rotation(0.13 * y, 4, "Z"), int(y * 10))
        B("Rack head", METAL, (0.62, 0.07, 0.07), W, (0, H, 0.10))
    note(W1, 0, 2.60, "SPARE WHEELS", 0.34, 0.07, 0.137, HAZARD)

def jacks(W):
    """Above the single wheel: a rack of slings and a screen. Beside it on the floor, axle stands."""
    quilt(W, 0, 2.18, 1.47, 1.08, 4, 3, depth=0.055); B("Sling rail", TIMBER, (1.20, 0.11, 0.03), W, (0, 2.42, 0.070), c=0.008)
    for k, (m, l) in enumerate(((HAZARD, 0.62), (HAZARD, 0.58), (CLOTH_ORANGE, 0.70), (CLOTH_SLATE, 0.50), (CLOTH_ORANGE, 0.66))):
        x = -0.48 + k * 0.24; fcyl("Sling peg", BRUSHED, W, 0.011, 0.12, (x, 2.42, 0.14), "z", 8)
        for s in (-1, 1): prism("Sling", m, W @ Matrix.Translation((0, 0, 0.10 + (s + 1) * 0.014)), [(x - 0.008, 2.435), (x + 0.008, 2.435), (x + s * 0.045 + 0.024, 2.42 - l * 0.5), (x + s * 0.03 + 0.022, 2.42 - l), (x + s * 0.02 - 0.022, 2.42 - l), (x + s * 0.045 - 0.024, 2.42 - l * 0.5)], 0.0, 0.008)
    note(W, 0, 2.56, "LIFTING SLINGS  2 T", 0.42, 0.06, 0.057)

def axle_stand(F, x, y, h=0.42):
    """F z-up."""
    for a in (-1, 1):
        for b in (-1, 1): pipe("Stand leg", I_ORANGE, F, [(x + a * 0.13, y + b * 0.13, 0.02), (x + a * 0.032, y + b * 0.032, h * 0.75)], 0.014, 6); B("Stand foot", METAL, (0.06, 0.06, 0.012), F, (x + a * 0.13, y + b * 0.13, 0.007), c=0)
        B("Stand tie", I_ORANGE, (0.21, 0.016, 0.03), F, (x, y + a * 0.098, 0.12), c=0); B("Stand tie", I_ORANGE, (0.016, 0.21, 0.03), F, (x + a * 0.098, y, 0.12), c=0)
    fcyl("Stand sleeve", I_ORANGE, F, 0.042, 0.10, (x, y, h * 0.78), "z", 12); fcyl("Stand post", BRUSHED, F, 0.026, h * 0.5, (x, y, h * 0.86), "z", 12); prism("Stand saddle", METAL, F @ Matrix.Translation((x, y + 0.035, h * 1.1)) @ Matrix.Rotation(math.pi / 2, 4, "X"), [(-0.075, 0), (0.075, 0), (0.09, 0.05), (0.06, 0.05), (0.045, 0.022), (-0.045, 0.022), (-0.06, 0.05), (-0.09, 0.05)], 0, 0.07, 0.004)

def drums(W):
    """Two drums on a spill tray, a hand pump in one; above them the bag of absorbent pads."""
    stow_bag(W @ Matrix.Translation((0, 0, 0.03)), -0.36, 1.98, 0.46, 0.42, 0.17, CLOTH_ORANGE, tag="SPILL KIT"); note(W, -0.36, 2.29, "OIL ON THE FLOOR: USE THE PADS", 0.46, 0.05, 0.029, HAZARD)
    B("Bench tray", HAZARD, (1.36, 0.12, 0.72), W, (0, 0.065, 0.58), c=0.015); B("Spill grate", METAL, (1.26, 0.010, 0.62), W, (0, 0.128, 0.58), c=0)
    F = stand(W)
    for x, m, t in ((-0.33, CABLE_BLUE, "COOLANT"), (0.33, PANEL, "HYDRAULIC OIL")):
        r = 0.285; h = 0.88; pr = [(0, 0.01), (r - 0.02, 0.01), (r, 0.0), (r, 0.02)]
        for z in (0.29, 0.58): pr += [(r - 0.004, z - 0.03), (r + 0.012, z), (r - 0.004, z + 0.03)]
        pr += [(r - 0.004, h - 0.03), (r + 0.008, h - 0.015), (r + 0.006, h), (r - 0.014, h), (r - 0.018, h - 0.02), (0, h - 0.02)]; turn(F, "Drum", m, pr, (x, -0.58, 0.135), 26)
        fcyl("Bung", BRUSHED, F, 0.034, 0.022, (x + 0.15, -0.62, 0.135 + h - 0.012), "z", 12)
        # a label that follows the drum
        bm = bmesh.new(); rows = [[bm.verts.new((x + (r + 0.0015) * math.sin(a), 0.135 + 0.435 + q, 0.58 + (r + 0.0015) * math.cos(a))) for q in (-0.085, 0.085)] for a in [-0.52 + 1.04 * k / 6 for k in range(7)]]
        for a, b in zip(rows, rows[1:]): bm.faces.new((a[0], b[0], b[1], a[1]))
        mesh_obj(bm, "Drum label", [HAZARD if m is PANEL else PANEL]).matrix_world = W; bend(label(W, t, x, 0.585, 0.58 + r + 0.003, 0.05, PLASTIC, fit=0.23), W, x, 0.58, r + 0.0035)
    top = 0.135 + 0.86; fcyl("Hand pump", BRUSHED, F, 0.022, 0.36, (-0.42, -0.50, top + 0.18), "z", 12); fcyl("Hand pump head", METAL, F, 0.05, 0.07, (-0.42, -0.50, top + 0.38), "z", 14, None, 0.008); pipe("Pump spout", PLASTIC, F, [(-0.42, -0.50, top + 0.37), (-0.42, -0.72, top + 0.40), (-0.42, -0.80, top + 0.25)], 0.013, 8); pipe("Pump crank", BRUSHED, F, [(-0.36, -0.50, top + 0.38), (-0.32, -0.50, top + 0.38), (-0.32, -0.50, top + 0.54)], 0.008, 6); fcyl("Pump knob", SLAT, F, 0.017, 0.09, (-0.28, -0.50, top + 0.54), "x", 10)

# ------------------------------------------------------------------ right wall
def brush_station(W):
    """Where dust comes off before one goes into the hub: brushes, a vacuum with a hose, a bristle mat."""
    sheet(W, 0, 1.985, 1.47, 1.49, PANEL, mid=True); label(W, "BRUSH DOWN BEFORE GOING IN", 0, 2.60, 0.0308, 0.065, PLASTIC, fit=1.2)
    B("Brush rail", TIMBER, (0.66, 0.10, 0.028), W, (-0.30, 2.42, 0.044), c=0.008)
    for k, l in enumerate((0.46, 0.46, 0.30)):
        x = -0.53 + k * 0.23; fcyl("Brush peg", BRUSHED, W, 0.008, 0.07, (x, 2.41, 0.085), "z", 7); prism("Brush handle", SLAT, W, [(x - 0.013, 2.445), (x + 0.013, 2.445), (x + 0.017, 2.445 - l * 0.6), (x + 0.04, 2.445 - l * 0.68), (x + 0.04, 2.445 - l), (x - 0.04, 2.445 - l), (x - 0.04, 2.445 - l * 0.68), (x - 0.017, 2.445 - l * 0.6)], 0.066, 0.088, 0.006); B("Brush hair", CLOTH_SAND if k != 1 else PLASTIC, (0.07, l * 0.29, 0.045), W, (x, 2.445 - l * 0.84, 0.108), c=0.004)
    # vacuum: wall canister with filter window
    F = stand(W, 0.42, 0.22); turn(F, "Vacuum can", GREY, [(0, 0), (0.13, 0), (0.15, 0.02), (0.15, 0.50), (0.16, 0.505), (0.16, 0.54), (0.15, 0.545), (0.14, 0.62), (0.09, 0.67), (0, 0.68)], (0, 0, 1.52), 22); fring("Vacuum band", I_ORANGE, F, 0.151, 0.008, (0, 0, 1.60), "z", 22, 5); fcyl("Vacuum glass", CLEAR, F, 0.153, 0.14, (0, 0, 1.80), "z", 22); fcyl("Vacuum dust", BANK, F, 0.1515, 0.05, (0, 0, 1.755), "z", 22)
    for y in (1.62, 2.0): B("Vacuum strap", METAL, (0.34, 0.03, 0.05), W, (0.42, y, 0.055), c=0.004)
    pts = [(0.42, 1.56, 0.36), (0.42, 1.48, 0.44)] + [(0.10 + 0.32 * math.cos(q), 1.33 - 0.62 * math.sin(q), 0.34 + 0.03 * math.sin(q * 2)) for q in (0.3, 0.8, 1.3, 1.8, 2.3, 2.8)] + [(-0.22, 1.50, 0.12), (-0.22, 1.74, 0.10)]; pipe("Vacuum hose", PLASTIC, W, pts, 0.026, 9)
    path = [Vector(p) for p in pts]
    for a, b in zip(path, path[1:]):
        n = int((b - a).length / 0.05)
        for k in range(n): d = (b - a).normalized(); Q = W @ Matrix.Translation(a + (b - a) * (k + 0.5) / n) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4(); fcyl("Hose ring", GREY, Q, 0.030, 0.010, (0, 0, 0), "z", 6)
    B("Nozzle clip", METAL, (0.09, 0.05, 0.07), W, (-0.22, 1.70, 0.065), c=0.006); prism("Vacuum nozzle", GREY, W, [(-0.25, 1.72), (-0.19, 1.72), (-0.185, 1.80), (-0.13, 1.86), (-0.13, 1.89), (-0.31, 1.89), (-0.31, 1.86), (-0.255, 1.80)], 0.075, 0.125, 0.01)
    B("Bristle mat", RUBBER, (1.2, 0.010, 0.75), W, (0, 0.005, 0.72), c=0.004)
    for k in range(11): B("Mat strip", CLOTH_SAND, (1.10, 0.004, 0.028), W, (0, 0.0105, 0.41 + k * 0.062), c=0)
    handrail(W @ Matrix.Translation((0, 0, 0.03)), 0.66, 1.42, 0.66, 2.10, 0.07)

def shelving(W1, W2, Wm):
    """A 3.1 m bay of heavy shelving: posts, beams, decks, and the things people keep."""
    g, z0, D = 3.10, 0.20, 0.56; zc = z0 + D / 2; ys = (0.14, 0.80, 1.42, 2.02); F = stand(Wm, 0, zc); rd = random.Random(8)
    for x in (-g / 2 + 0.03, 0.0, g / 2 - 0.03):
        for z in (z0 + 0.03, z0 + D - 0.03):
            B("Bench post", METAL, (0.05, 2.46, 0.05), Wm, (x, 1.235, z), c=0.006); B("Post foot", METAL, (0.10, 0.012, 0.09), Wm, (x, 0.007, z), c=0)
        for k in range(4): y = 0.35 + k * 0.6; pipe("Shelf lattice", METAL, Wm, [(x, y, z0 + 0.03), (x, y + 0.3 * (1 if k % 2 else -1), z0 + D - 0.03)], 0.010, 5)
    for y in ys:
        B("Bench shelf", GREY, (g - 0.04, 0.022, D - 0.04), Wm, (0, y, zc), c=0.003)
        for z in (z0 + 0.012, z0 + D - 0.012): B("Shelf beam", I_ORANGE if z > zc else METAL, (g, 0.075, 0.024), Wm, (0, y - 0.012, z), c=0.004)
    for y in ys[1:]: lamp_strip(Wm, (-1.45, y - 0.036, z0 + D - 0.055), (-0.05, y - 0.036, z0 + D - 0.055), 0.04, WARM); lamp_strip(Wm, (0.05, y - 0.036, z0 + D - 0.055), (1.45, y - 0.036, z0 + D - 0.055), 0.04, WARM)
    for k, (x, y, t) in enumerate(((-0.75, 0.80, "RECOVERY, SHOCKS"), (0.75, 0.80, "SPRINGS, BEARINGS"), (-0.75, 1.42, "SEALS AND FILTERS"), (0.75, 1.42, "CABLE"), (-0.75, 2.02, "SAMPLE BAGS"), (0.75, 2.02, "TOW GEAR"))): note(Wm, x, y - 0.012, t, 0.30, 0.05, z0 + D)
    s = lambda y: y + 0.0115
    # bottom: big cases and a small drum
    crate_case(F, -1.12, -0.01, s(0.14), 0.74, 0.46, 0.44, GREY, "FRONT AXLE"); crate_case(F, -0.36, 0.0, s(0.14), 0.62, 0.44, 0.36, CLOTH_SLATE, "WINCH"); crate_case(F, 0.46, -0.01, s(0.14), 0.80, 0.46, 0.40, PANEL, "WHEEL MOTOR")
    turn(F, "Drum small", GREY, [(0, 0), (0.17, 0), (0.17, 0.15), (0.182, 0.16), (0.17, 0.17), (0.17, 0.32), (0.182, 0.33), (0.17, 0.34), (0.17, 0.48), (0.15, 0.48), (0.15, 0.465), (0, 0.465)], (1.22, 0, s(0.14)), 20); bend(label(Wm, "GREASE", 1.22, 0.40, zc + 0.1715, 0.05, PLASTIC), Wm, 1.22, zc, 0.1715)
    # second: bags, a coil-over, cases
    P = Wm @ Matrix.Translation((0, 0, z0 + 0.06)); stow_bag(P, -1.15, s(0.80) + 0.17, 0.62, 0.34, 0.40, CLOTH_SAND, tag="RECOVERY"); crate_case(F, -0.42, 0, s(0.80), 0.60, 0.40, 0.26, I_ORANGE, "SHOCKS")
    for k in range(2):         # two coil-over springs lying in cradles
        zz = zc + 0.10 - k * 0.17; tube("Coil spring", I_ORANGE, Wm, [(0.20 + 0.0102 * q, s(0.80) + 0.075 + 0.058 * math.cos(q * 0.9), zz + 0.058 * math.sin(q * 0.9)) for q in range(48)], 0.009, 5); fcyl("Damper", BRUSHED, Wm, 0.028, 0.60, (0.44, s(0.80) + 0.075, zz), "x", 12)
        for q in (0.15, 0.73): B("Cradle", TIMBER, (0.03, 0.05, 0.12), Wm, (q, s(0.80) + 0.026, zz), c=0.004)
    crate_case(F, 1.17, 0, s(0.80), 0.58, 0.42, 0.30, GREY, "BEARINGS"); crate_case(F, 1.17, 0.02, s(0.80) + 0.301, 0.40, 0.30, 0.15, PANEL, "SHIMS")
    # third: open bins, filters, cable spools
    for k in range(5):
        x = -1.33 + k * 0.265; m = (GREY, GREY, I_ORANGE, GREY, PANEL)[k]; y = s(1.42); B("Tote", m, (0.24, 0.17, 0.40), Wm, (x, y + 0.086, zc), c=0.012); B("Tote lip", m, (0.255, 0.022, 0.42), Wm, (x, y + 0.165, zc), c=0.005); B("Tote well", PLASTIC, (0.215, 0.004, 0.375), Wm, (x, y + 0.1775, zc), c=0); note(Wm, x, y + 0.09, ("O-RINGS", "GASKETS", "VALVES", "FILTERS", "FUSES")[k], 0.14, 0.045, zc + 0.20)
        for q in range(2): fcyl("Filter", (QUILT, BRUSHED)[k % 2], Wm, 0.045, 0.10, (x - 0.05 + q * 0.10, y + 0.215, zc + 0.08 - 0.12 * (q * k % 2)), "y", 12)
    for k, (m, r) in enumerate(((CABLE_BLUE, 0.15), (PLASTIC, 0.17), (COPPER, 0.13), (CABLE_RED, 0.15))):
        x = 0.26 + k * 0.36; y = s(1.42) + r + 0.02
        for q in (-1, 1): fcyl("Spool cheek", SLAT, Wm, r + 0.02, 0.014, (x + q * 0.09, y, zc + 0.05), "x", 16)
        for q in range(5): fring("Spool wire", m, Wm, r - 0.025, 0.017, (x - 0.066 + q * 0.033, y, zc + 0.05), "x", 14, 4)
        fcyl("Spool bore", PLASTIC, Wm, 0.03, 0.20, (x, y, zc + 0.05), "x", 10)
    # top: soft bags and a long roll
    stow_bag(P, -1.10, s(2.02) + 0.16, 0.70, 0.32, 0.40, CLOTH_ORANGE, tag="SAMPLES"); stow_bag(P, -0.38, s(2.02) + 0.14, 0.60, 0.28, 0.38, CLOTH_SLATE, CLOTH_SAND, "SAMPLES"); fcyl("Sheet roll", QUILT, Wm, 0.105, 1.05, (0.75, s(2.02) + 0.106, zc + 0.10), "x", 18, None, 0.015)
    for x in (0.45, 1.05): fcyl("Roll strap", CLOTH_SLATE, Wm, 0.1075, 0.035, (x, s(2.02) + 0.106, zc + 0.10), "x", 18)
    tube("Tow rope", CLOTH_SAND, Wm, [(0.55 + 0.012 * q + 0.10 * math.cos(q * 0.8), s(2.02) + 0.03, zc - 0.13 + 0.09 * math.sin(q * 0.8)) for q in range(24)], 0.014, 5)

def charger(W):
    """The rover's charging cabinet: screen, plug in its holster, thick cable looped over an arm, and a spare reel above."""
    x, w_, D, z0, H = -0.22, 0.84, 0.46, 0.09, 1.96; f_ = z0 + D
    B("Bench charger body", PANEL, (w_, H - 0.10, D), W, (x, 0.10 + (H - 0.10) / 2, z0 + D / 2), c=0.022); B("Charger foot", PLASTIC, (w_ - 0.06, 0.10, D - 0.05), W, (x, 0.052, z0 + D / 2 - 0.01), c=0)
    B("Charger cheek", GREY, (w_ - 0.06, 0.96, 0.014), W, (x, 0.66, f_ + 0.007), c=0.006); B("Charger face", METAL, (w_ - 0.06, 0.64, 0.016), W, (x, 1.52, f_ + 0.008), c=0.008); B("Charger stripe", I_ORANGE, (w_ + 0.004, 0.05, D + 0.004), W, (x, 1.925, z0 + D / 2), c=0.004)
    screen(W, x, 1.62, 0.56, 0.36, "CHARGING  ROVER 1", "rings", f_ + 0.016, 6)
    for k in range(10): B("Charge mark", D_GREEN if k < 8 else D_DIM, (0.046, 0.022, 0.006), W, (x - 0.234 + k * 0.052, 1.37, f_ + 0.019), c=0)
    fcyl("Stop button base", HAZARD, W, 0.045, 0.012, (x - 0.24, 1.27, f_ + 0.02), "z", 16); fcyl("Stop button", RED, W, 0.028, 0.035, (x - 0.24, 1.27, f_ + 0.036), "z", 14, None, 0.006); note(W, x + 0.10, 1.27, "PLUG IN, THEN PRESS START", 0.40, 0.045, f_ + 0.016)
    lean(louvre(W, x, 0.36, 0.60, 0.28, 8, z=f_ + 0.012)); label(W, "480 V", x - 0.16, 0.72, f_ + 0.0150, 0.12, I_ORANGE); prism("Volt sign", HAZARD, W, [(x + 0.13, 0.64), (x + 0.33, 0.64), (x + 0.23, 0.81)], f_ + 0.014, f_ + 0.017); prism("Volt bolt", PLASTIC, W, [(x + 0.238, 0.775), (x + 0.205, 0.708), (x + 0.232, 0.712), (x + 0.222, 0.655), (x + 0.257, 0.725), (x + 0.230, 0.722)], f_ + 0.0175, f_ + 0.019)
    # holster and plug, on the side of the cabinet nearest the bay's middle
    px = x + 0.14; B("Plug holster", PLASTIC, (0.17, 0.19, 0.09), W, (px + 0.12, 1.02, f_ + 0.055), c=0.014); P = W @ Matrix.Translation((px + 0.12, 1.06, f_ + 0.10)) @ Matrix.Rotation(-0.35, 4, "X")
    fcyl("Plug collar", BRUSHED, P, 0.062, 0.05, (0, 0, 0.02), "z", 18, None, 0.006); fcyl("Plug body", PLASTIC, P, 0.056, 0.13, (0, 0, 0.10), "z", 18, 0.040); fring("Plug band", I_ORANGE, P, 0.053, 0.008, (0, 0, 0.065), "z", 18, 6)
    prism("Plug handle", PLASTIC, P @ Matrix.Rotation(-math.pi / 2, 4, "Y"), [(0.15, -0.03), (0.24, -0.05), (0.26, 0.03), (0.17, 0.09), (0.06, 0.085), (0.06, 0.06), (0.15, 0.055), (0.20, 0.02), (0.15, 0.02)], -0.018, 0.018, 0.006)
    # the cable: from the plug down, up over the arm in loops, back into the cabinet's side
    ax, ay, az = 0.50, 1.72, 0.34; B("Hook plate", METAL, (0.16, 0.26, 0.016), W, (ax, ay, 0.05)); screws(W, ax, ay, 0.16, 0.26, 0.058, 0.03); pipe("Cable arm", BRUSHED, W, [(ax, ay, 0.05), (ax, ay, 0.46), (ax, ay + 0.10, 0.50)], 0.022, 9); fcyl("Arm saddle", PLASTIC, W, 0.075, 0.24, (ax, ay - 0.045, az), "z", 16, None, 0.01)
    start = W.inverted() @ (P @ Vector((0, -0.045, 0.25))); pts = [tuple(start), (start.x + 0.02, start.y - 0.16, start.z + 0.04), (start.x + 0.12, 0.42, start.z - 0.02), (ax - 0.06, 0.55, 0.52)]
    for k in range(3):
        z = 0.42 - k * 0.075; h = 0.66 + 0.09 * (k % 2); r = 0.155 + 0.012 * k
        pts += [(ax - 0.105, ay - 0.30, z), (ax - 0.07, ay + 0.012, z), (ax + 0.07, ay + 0.012, z - 0.01), (ax + r, ay - 0.35, z - 0.02), (ax + r * 0.9, ay - h - 0.20, z - 0.03), (ax, ay - h - 0.36, z - 0.04), (ax - r * 0.9, ay - h - 0.18, z - 0.05)]
    pts += [(ax - 0.12, 0.62, 0.20), (x + w_ / 2 - 0.02, 0.40, 0.22)]; pipe("Charge cable", PLASTIC, W, pts, 0.024, 7); fcyl("Cable gland", BRUSHED, W, 0.040, 0.04, (x + w_ / 2 + 0.015, 0.40, 0.22), "x", 14)
    quilt(W, 0, 2.36, 1.47, 0.74, 4, 2, depth=0.05); sheet(W, 0, 1.61, 1.47, 0.74, PANEL)
    for k in range(3): pipe("Conduit", GREY, W, [(x - 0.25 + k * 0.10, 1.95, 0.16), (x - 0.25 + k * 0.10, 2.84, 0.16)], 0.018, 8)
    for y in (2.2, 2.6): B("Conduit clip", METAL, (0.32, 0.03, 0.135), W, (x - 0.15, y, 0.10), c=0.004)

def bottle_rack(W):
    """Tall gas bottles chained in a rack, with a manifold above."""
    F = stand(W, 0, 0.34); B("Bench rack base", METAL, (1.30, 0.06, 0.44), W, (0, 0.032, 0.34), c=0.01)
    for k, (m, t) in enumerate(((CABLE_BLUE, "OXYGEN"), (GREY, "NITROGEN"), (GREY, "NITROGEN"), (I_ORANGE, "ARGON"))):
        x = -0.48 + k * 0.32; bottle(F, x, 0, 0.064, 0.125, 1.28, PANEL, m); note(W, x, 0.60, t, 0.15, 0.05, 0.34 + 0.1255)
        pipe("Bottle lead", COPPER, W, [(x, 1.40, 0.36), (x, 1.52, 0.30), (x, 1.60, 0.12)], 0.008, 7); fcyl("Regulator", BRUSHED, W, 0.035, 0.04, (x, 1.60, 0.115), "z", 14)
    for y in (0.50 - 0.05, 1.05):
        B("Bench rack bar", METAL, (1.34, 0.05, 0.03), W, (0, y, 0.50), c=0.006)
        for s in (-1, 1): B("Rack side", METAL, (0.03, 0.05, 0.42), W, (s * 0.655, y, 0.30), c=0.006)
    for s in (-1, 1): B("Bench rack post", METAL, (0.05, 1.20, 0.05), W, (s * 0.655, 0.60, 0.12))
    sheet(W, 0, 1.985, 1.47, 1.49, PANEL, tray=False, mid=True); B("Manifold", BRUSHED, (1.16, 0.07, 0.07), W, (0, 1.78, 0.085), c=0.008)
    for k in range(4): x = -0.48 + k * 0.32; fcyl("Manifold tail", COPPER, W, 0.010, 0.15, (x, 1.69, 0.10), "y", 8); lean(valve(W @ Matrix.Translation((0, 0, 0.11)), x, 1.78, 0.045, 0.045, (CABLE_BLUE, GREY, GREY, I_ORANGE)[k]))
    for k, (t, q) in enumerate((("OXYGEN", 0.72), ("NITROGEN", 0.6), ("ARGON", 0.35))): lean(gauge(W, -0.42 + k * 0.42, 2.18, 0.10, 0.032, q, t)); pipe("Gauge line", COPPER, W, [(-0.42 + k * 0.42, 1.80, 0.07), (-0.42 + k * 0.42, 2.10, 0.045)], 0.008, 6)
    note(W, 0, 2.50, "GAS SUPPLY:  CLOSE VALVES AFTER USE", 0.90, 0.07, 0.030, HAZARD)

def plain_wall(W):
    """A calm bay: quilt, a long handrail, the bay's letter."""
    upper(W, "quilt"); B("Name board", PANEL, (0.84, 0.30, 0.02), W, (0, 2.12, 0.062), c=0.008); label(W, "ROVER 1", 0, 2.17, 0.0728, 0.115, I_ORANGE); label(W, "PARK NOSE TO DOOR.  CHOCK WHEELS.", 0, 2.045, 0.0728, 0.036, PLASTIC)
    handrail(W @ Matrix.Translation((0, 0, 0.042)), -0.60, 1.15, 0.60, 1.15, 0.08)

def fluids(W):
    """Hose reels for water and coolant over a pump cabinet."""
    sheet(W, 0, 1.985, 1.47, 1.49, GREY, 0.014, bolts=False); lean(isogrid(W, 0, 1.985, 1.44, 1.46, 0.21, z=0.013)); hose_reel(W, -0.36, 2.20, 0.26, GREY, CABLE_BLUE, "WATER", 0.036); hose_reel(W, 0.34, 2.20, 0.26, GREY, PLASTIC, "COOLANT", 0.036)
    B("Bench pump box", PANEL, (1.10, 0.86, 0.40), W, (0, 0.53, 0.28), c=0.018); B("Pump foot", PLASTIC, (1.04, 0.09, 0.36), W, (0, 0.05, 0.27), c=0); sheet(W, -0.27, 0.50, 0.50, 0.66, PANEL, 0.016, 0.48, tray=True); lean(louvre(W, 0.28, 0.42, 0.46, 0.46, 9, z=0.48)); note(W, 0.28, 0.76, "WASH WATER IS RECYCLED", 0.40, 0.05, 0.48)
    lean(valve(stand(W, -0.30, 0.28) @ Matrix.Translation((0, 0, 0.961)), 0, 0, 0.075, 0.09, CABLE_BLUE)); fcyl("Filter bowl", CLEAR, W, 0.06, 0.20, (0.10, 1.06, 0.26), "y", 16); fcyl("Filter water", WATER, W, 0.045, 0.12, (0.10, 1.022, 0.26), "y", 12); fcyl("Filter cap", GREY, W, 0.066, 0.04, (0.10, 1.18, 0.26), "y", 16, None, 0.006)
    pipe("Water pipe", COPPER, W, [(0.10, 1.19, 0.26), (0.10, 1.32, 0.26), (0.10, 1.32, 0.08), (0.10, 1.85, 0.07)], 0.012, 8)
    F = stand(W, 0.36, 0.30); turn(F, "Bucket", PLASTIC, [(0, 0), (0.095, 0), (0.12, 0.20), (0.127, 0.20), (0.127, 0.215), (0.112, 0.215), (0.09, 0.02), (0, 0.02)], (0, 0, 0.961), 18); B("Sponge", HAZARD, (0.10, 0.045, 0.07), W, (0.34, 1.17, 0.31), (0.3, 0.4, 0.2), 0.01)

def case_stack(W):
    """Field cases by the big door, ready to load."""
    F = stand(W, 0, 0.52); crate_case(F, -0.32, 0, 0.0, 0.70, 0.52, 0.44, GREY, "FIELD KIT A"); crate_case(F, -0.30, 0.03, 0.441, 0.66, 0.46, 0.34, I_ORANGE, "SEISMIC", 0.05); crate_case(F, 0.40, 0.02, 0.0, 0.58, 0.50, 0.38, CLOTH_SLATE, "SAMPLE TUBES", -0.04)
    stow_bag(W @ Matrix.Translation((0, 0, 0.30)), 0.40, 0.381 + 0.16, 0.52, 0.32, 0.40, CLOTH_SAND, tag="TENT")
    upper(W, "perf"); V = W @ Matrix.Translation((0, 0, 0.03)); B("Map board", TIMBER, (0.96, 0.70, 0.02), V, (0, 2.08, 0.010), c=0.006); screen(V, 0, 2.08, 0.88, 0.62, "ROUTES", "map", 0.02, 17)
    note(V, 0, 1.64, "LOAD LIST: FIELD KIT, TUBES, TENT, WATER", 0.70, 0.05, 0.0)

# ------------------------------------------------------------------ overhead crane
def crane(f, w, L):
    vs = bays(L); ur, zr = w - 0.52, 3.83
    for s in (-1, 1):
        ibeam("Runway", GREY, f, (s * ur, 0.12, zr), (s * ur, L - 0.14, zr), 0.24, 0.13); B("Runway rail", BRUSHED, (0.045, L - 0.4, 0.03), f, (s * ur, L / 2, zr + 0.134), c=0.004)
        for v in vs:      # a bracket welded to each rib
            B("Runway seat", METAL, (0.60, 0.12, 0.022), f, (s * (w - 0.37), v, zr - 0.131), c=0.005); prism("Runway gusset", METAL, f @ Matrix.Translation((s * w, v, 0)) @ Matrix.Rotation(math.pi / 2, 4, "X"), [(-s * 0.13, zr - 0.142), (-s * 0.64, zr - 0.142), (-s * 0.60, zr - 0.19), (-s * 0.13, zr - 0.58)][::-s], -0.009, 0.009)
        for v in (0.24, L - 0.42): B("Buffer", RUBBER, (0.10, 0.08, 0.10), f, (s * ur, v, zr + 0.19)); B("Buffer plate", HAZARD, (0.13, 0.02, 0.14), f, (s * ur, v + (-0.05 if v < 1 else 0.05), zr + 0.19), c=0.003)
    cv, zb = L * 0.80, 4.22      # by the big door, out of the way of the driving camera
    ibeam("Bridge girder", I_ORANGE, f, (-ur + 0.02, cv, zb), (ur - 0.02, cv, zb), 0.34, 0.20, t=0.022)
    for k in range(11):
        u = -4.4 + k * 0.88
        for s in (-1, 1): B("Bridge stiffener", I_ORANGE, (0.012, 0.085, 0.28), f, (u, cv + s * 0.052, zb), c=0)
    for s in (-1, 1):
        B("Bridge truck", I_ORANGE, (0.17, 1.05, 0.19), f, (s * ur, cv, zr + 0.28), c=0.02)
        for q in (-0.38, 0.38): fcyl("Truck roller", BRUSHED, f, 0.072, 0.07, (s * ur, cv + q, zr + 0.215), "x", 18, None, 0.006); fcyl("Truck hub", METAL, f, 0.03, 0.19, (s * ur, cv + q, zr + 0.235), "x", 10)
        for q in (-0.55, 0.55): B("Truck buffer", RUBBER, (0.09, 0.05, 0.09), f, (s * ur, cv + q, zr + 0.28))
        fcyl("Truck motor", GREY, f, 0.055, 0.20, (s * (ur - 0.17), cv + 0.30, zr + 0.28), "x", 14, None, 0.008)
        for face in (-1, 1): label(wall(f, (s * 2.20, cv + face * 0.013, zb), (0, face, 0)), "2 T", 0, 0, 0, 0.17, PANEL)
    tu = 1.55; zf = zb - 0.17      # trolley hangs on the bottom flange
    for face in (-1, 1):
        prism("Trolley plate", METAL, f @ Matrix.Translation((tu, cv + face * 0.135, 0)) @ Matrix.Rotation(math.pi / 2, 4, "X"), [(-0.20, zf + 0.13), (0.20, zf + 0.13), (0.20, zf + 0.0), (0.10, zf - 0.12), (-0.10, zf - 0.12), (-0.20, zf + 0.0)], -0.010, 0.010, 0.003)
        for q in (-0.12, 0.12): fcyl("Trolley roller", BRUSHED, f, 0.045, 0.05, (tu + q, cv + face * 0.095, zf + 0.068), "y", 14); fcyl("Trolley nut", BRUSHED, f, 0.018, 0.02, (tu + q, cv + face * 0.153, zf + 0.068), "y", 6)
    fcyl("Trolley bolt", BRUSHED, f, 0.018, 0.33, (tu, cv, zf - 0.075), "y", 10); fcyl("Hoist body", I_ORANGE, f, 0.115, 0.30, (tu - 0.02, cv, zf - 0.20), "x", 20, None, 0.014); fcyl("Hoist motor", METAL, f, 0.10, 0.17, (tu + 0.215, cv, zf - 0.20), "x", 20, None, 0.012)
    for k in range(5): fring("Hoist fin", METAL, f, 0.100, 0.006, (tu + 0.16 + k * 0.027, cv, zf - 0.20), "x", 18, 4)
    fcyl("Hoist gear", GREY, f, 0.10, 0.08, (tu - 0.21, cv, zf - 0.20), "x", 20, None, 0.012); B("Hoist lug", METAL, (0.06, 0.06, 0.05), f, (tu, cv, zf - 0.09))
    z = zf - 0.325; n = 0         # chain, then the hook block; its lowest point is 3.33 m
    while z > 3.60:
        Q = f @ Matrix.Translation((tu, cv, z)) @ Matrix.Rotation(math.pi / 2 * (n % 2), 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Scale(1.45, 4, (0, 1, 0)); fring("Chain link", BRUSHED, Q, 0.014, 0.0045, (0, 0, 0), "z", 10, 5); z -= 0.030; n += 1
    B("Hook block", HAZARD, (0.10, 0.07, 0.10), f, (tu, cv, 3.565), c=0.018); fcyl("Hook shank", BRUSHED, f, 0.016, 0.04, (tu, cv, 3.50), "z", 10)
    tube("Hook", METAL, f, [(tu, cv, 3.50), (tu + 0.004, cv, 3.475)] + [(tu + 0.052 * math.sin(a), cv, 3.41 + 0.058 * math.cos(a)) for a in (0.5, 1.1, 1.7, 2.3, 2.9, 3.5, 4.1, 4.6)], 0.016, 8); 
    B("Chain bag", CLOTH_SLATE, (0.17, 0.15, 0.20), f, (tu - 0.33, cv, zf - 0.30), c=0.03); B("Chain bag arm", METAL, (0.20, 0.03, 0.02), f, (tu - 0.27, cv, zf - 0.19))
    # festoon: the flat cable that feeds the trolley hangs in loops under a wire beside the girder
    for k in range(7):
        u0 = -4.30 + k * 0.72; u1 = u0 + 0.72; y = cv - 0.17; B("Festoon car", BRUSHED, (0.06, 0.09, 0.03), f, (u0, cv - 0.135, zb - 0.135), c=0); pipe("Festoon", PLASTIC, f, [(u0, y, zb - 0.14), (u0 + 0.12, y, zb - 0.30), (u0 + 0.36, y, zb - 0.38), (u1 - 0.12, y, zb - 0.30), (u1, y, zb - 0.14)], 0.011, 4)

# ------------------------------------------------------------------ the whole room
def build(f, w, L, spring, apex, labels):
    deck(f, w, L); structure(f, w, L, spring, apex); W = side_bays(f, w, L); vs = bays(L); mid = lambda s, i: side_wall(f, w, s, vs[i])      # at a rib
    for (s, i), low, up in (((-1, 0), 1, "plain"), ((-1, 1), 0, "perf"), ((-1, 2), 1, None), ((-1, 3), 1, None), ((-1, 4), 0, None), ((-1, 5), 0, "iso"), ((-1, 6), 1, None), ((-1, 7), 0, "perf"),
                            ((1, 0), 2, None), ((1, 1), 0, "perf"), ((1, 2), 0, "perf"), ((1, 3), 1, None), ((1, 4), 3, None), ((1, 5), 0, None), ((1, 6), 1, None), ((1, 7), 2, None)):
        lower(W[s, i], low)
        if up: upper(W[s, i], up)
    fire_point(W[-1, 0]); compressor(W[-1, 1]); pegboards(W[-1, 2], W[-1, 3]); workbench(mid(-1, 3)); tool_chest(W[-1, 4]); tyre_rack(W[-1, 5], W[-1, 6]); jacks(W[-1, 6]); drums(W[-1, 7])
    S = stand(W[-1, 6], 0, 0)
    for x, y in ((0.80, -0.38), (0.80, -0.78)): axle_stand(S, x, y)
    brush_station(W[1, 0]); shelving(W[1, 1], W[1, 2], mid(1, 2)); charger(W[1, 3]); plain_wall(W[1, 4]); bottle_rack(W[1, 5]); fluids(W[1, 6]); case_stack(W[1, 7])
    end_walls(f, w, L, spring, apex); crane(f, w, L)
    lean(list(current.objects))
    if not os.environ.get("QUICK"): unseen(f, L)
