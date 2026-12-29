"""
The airlock, 3.4 by 3.5 m, doors in both ends. Left (game -x): the suit side, a donning bench with boots under it, helmets
and gloves on shelves, umbilicals, brush and dust wand. Right (+x): the pressure side, gas bottles and manifold, equalisation
valve, vent pump and the repress panel. Between them a grated dust channel, over it lamps, ducts and the air-shower rails.

Each side is built in one wall frame W with x = 0 at the middle of the room (x = v - L/2 on the left, L/2 - v on the
right), y = height, z = distance from the wall. Ribs stand at x = -1.45, 0 and 1.45, so each side has two bays of 1.3 m.
"""
RIB_V, RIB_D = 0.30, 0.07


# ------------------------------------------------------------------ shapes this room needs
def cbox(name, material, size, W, at, rot=(0, 0, 0), c=0.004):
    """A box with one plain chamfer: a third of the triangles of fbox, for small things."""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if c: bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(c, min(size) * 0.45), segments=1, affect="EDGES")
    from mathutils import Euler
    o = mesh_obj(bm, name, [material]); o.matrix_world = W @ Matrix.Translation(at) @ Euler(rot).to_matrix().to_4x4(); return o

def label(W, body, x, y, z, size, material=None, align="CENTER", fit=None):
    """As the kit's label, but only the front face and with fewer points in the curves."""
    c = bpy.data.curves.new("Label", "FONT"); c.body = body; c.size = size; c.resolution_u = 1 if size < 0.016 else 2; c.align_x = align; c.align_y = "CENTER"
    t = bpy.data.objects.new("Label", c); scene.collection.objects.link(t); bpy.context.view_layer.update()
    if fit and t.dimensions.x > fit: c.size *= fit / t.dimensions.x; bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(t, do_unlink=True)
    bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me); bm.normal_update(); back = [p for p in bm.faces if p.normal.z < 0]
    if back and len(back) < len(bm.faces): bmesh.ops.delete(bm, geom=back, context="FACES")
    elif back: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    o = mesh_obj(bm, "Label", [material or PLASTIC]); o.matrix_world = W @ Matrix.Translation((x, y, z + 0.0006)); return o

def placard(W, x, y, body, w=0.22, h=0.05, z=0.0, plate_=None, ink=None, size=None):
    return [cbox("Placard", plate_ or GREY, (w, h, 0.004), W, (x, y, z + 0.002), c=0), label(W, body, x, y, z + 0.0045, size or h * 0.55, ink or PLASTIC, fit=w * 0.86)]

def spline(pts, i, n):
    """n points of the smooth curve through pts, from pts[i] towards pts[i + 1]."""
    p0, p1, p2, p3 = pts[max(0, i - 1)], pts[i], pts[i + 1], pts[min(len(pts) - 1, i + 2)]
    return [0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3) for t in (k / n for k in range(n))]

def tube(name, material, F, pts, radii, sides=8, dense=5):
    """A round tube along a smooth curve through pts, its radius following radii (a number or one per point)."""
    pts = [Vector(p) for p in pts]; n = len(pts); radii = [radii] * n if isinstance(radii, (int, float)) else radii; line = []
    for i in range(n - 1): line += [(q, radii[i] + (radii[i + 1] - radii[i]) * k / dense) for k, q in enumerate(spline(pts, i, dense))]
    line.append((pts[-1], radii[-1]))
    bm = bmesh.new(); rows = []; side = None
    for i, (q, r) in enumerate(line):
        t = (line[min(len(line) - 1, i + 1)][0] - line[max(0, i - 1)][0]).normalized(); side = side or t.orthogonal().normalized()
        side = (side - t * side.dot(t)).normalized(); up = t.cross(side); rows.append([bm.verts.new(q + (side * math.cos(2 * math.pi * k / sides) + up * math.sin(2 * math.pi * k / sides)) * r) for k in range(sides)])
    return skinned(bm, rows, name, material, F)

def skinned(bm, rows, name, material, F, caps=True):
    n = len(rows[0])
    for a, b in zip(rows, rows[1:]):
        for k in range(n): bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    if caps: bm.faces.new(rows[0]); bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); o = mesh_obj(bm, name, [material]); o.matrix_world = F; return o

def loft(name, material, F, rings, seg=18, power=2.6):
    """Stacked level outlines (y, half width, back, front): rounded boxes in x and z at height y. For boots and gloves."""
    bm = bmesh.new(); rows = []
    for y, hw, z0, z1 in rings:
        row = []
        for k in range(seg):
            a = 2 * math.pi * k / seg; c, s = math.cos(a), math.sin(a)
            row.append(bm.verts.new((hw * math.copysign(abs(c) ** (2 / power), c), y, (z0 + z1) / 2 + (z1 - z0) / 2 * math.copysign(abs(s) ** (2 / power), s))))
        rows.append(row)
    return skinned(bm, rows, name, material, F)

def pad(name, material, F, at, size, sag=0.0, seed=1, p=3.6, cuts=5):
    """Something soft: a rounded block, slightly uneven. size is (x, y, z) in F."""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=2.0); bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=cuts, use_grid_fill=True)
    for v in bm.verts:
        q = v.co.copy(); k = (abs(q.x) ** p + abs(q.y) ** p + abs(q.z) ** p) ** (-1 / p); q *= k * 1.02
        w = mnoise.noise(Vector((q.x * 1.7 + seed * 5.1, q.y * 1.3, q.z * 1.7 + seed))); v.co = Vector((q.x * size[0] / 2, q.y * size[1] / 2 * (1 + 0.22 * w) - sag * q.x * q.x, q.z * size[2] / 2 * (1 + 0.05 * w)))
    o = mesh_obj(bm, name, [material]); o.matrix_world = F @ Matrix.Translation(at); return o


# ------------------------------------------------------------------ suit parts
def helmet(F, stripe, number):
    """An EVA helmet standing on its neck ring at the origin of F (y up, z = the way it faces), 0.36 m tall."""
    R = Vector((0.150, 0.158, 0.172)); C = Vector((0, 0.215, 0))
    def at(az, el, k=1.0): return C + Vector((R.x * math.sin(az) * math.cos(el), R.y * math.sin(el), R.z * math.cos(az) * math.cos(el))) * k
    bm = bmesh.new(); rows = [[bm.verts.new(at(2 * math.pi * i / 28, math.radians(-52 + 140 * j / 13))) for i in range(28)] for j in range(14)]
    skinned(bm, rows, "Helmet dome", PANEL, F)
    A0, E0, AW, EW = 0.0, math.radians(6), math.radians(74), math.radians(41); seg = 36
    def edge(i, q, k):
        t = 2 * math.pi * i / seg; c, s = math.cos(t), math.sin(t); return at(A0 + q * AW * math.copysign(abs(c) ** 0.72, c), E0 + q * EW * math.copysign(abs(s) ** 0.72, s), k)
    bm = bmesh.new(); rows = [[bm.verts.new(edge(i, q, 1.012 + 0.055 * (1 - q * q))) for i in range(seg)] for q in (1.0, 0.86, 0.66, 0.42, 0.16)]
    skinned(bm, rows, "Helmet visor", DISPLAY, F)
    for q, k, r, m in ((1.0, 1.012, 0.0085, PLASTIC), (1.10, 1.004, 0.0065, BRUSHED)):
        path = []
        for i in range(seg):
            p = edge(i, q, k); t = (edge((i + 1) % seg, q, k) - edge((i - 1) % seg, q, k)).normalized(); up = (p - C).normalized(); path.append((p, t.cross(up).normalized(), up))
        sweep("Helmet visor rim", m, F, [(r * math.cos(2 * math.pi * k_ / 5), r * math.sin(2 * math.pi * k_ / 5)) for k_ in range(5)], path, closed=True)
    # A raised spine over the crown, with the crew colour on it.
    for hw, k0, k1, m, a0, a1 in ((0.021, 0.99, 1.055, PANEL, 58, 196), (0.013, 1.0, 1.068, stripe, 64, 188)):
        bm = bmesh.new(); rows = []
        for j in range(13):
            a = math.radians(a0 + (a1 - a0) * j / 12); lift = k1 if 0 < j < 12 else k0; p = lambda x, k: C + Vector((x, R.y * math.sin(a) * k, R.z * math.cos(a) * k))
            rows.append([bm.verts.new(p(-hw * 1.35, k0)), bm.verts.new(p(-hw, lift)), bm.verts.new(p(hw, lift)), bm.verts.new(p(hw * 1.35, k0))])
        skinned(bm, rows, "Helmet spine", m, F)
    V = F @ Matrix.Rotation(-math.pi / 2, 4, "X")
    turn(V, "Helmet neck", BRUSHED, [(0.105, 0.0), (0.128, 0.0), (0.134, 0.006), (0.134, 0.020), (0.127, 0.024), (0.127, 0.032), (0.140, 0.036), (0.140, 0.052), (0.132, 0.058), (0.126, 0.084), (0.10, 0.10)], seg=32)
    turn(V, "Helmet seal", PLASTIC, [(0.1285, 0.0235), (0.1315, 0.0245), (0.1315, 0.0315), (0.1285, 0.0325)], seg=32)
    for s in (-1, 1):      # visor pivots, and a lamp pod on each side
        fcyl("Helmet pivot", PLASTIC, F, 0.030, 0.016, (s * 0.151, 0.222, -0.012), "x", 18); fcyl("Helmet pivot cap", BRUSHED, F, 0.015, 0.006, (s * 0.161, 0.222, -0.012), "x", 6)
        cbox("Helmet lamp pod", GREY, (0.034, 0.042, 0.075), F, (s * 0.139, 0.305, 0.022), rot=(-0.12, s * 0.10, s * -0.62), c=0.009)
        fcyl("Helmet lamp", PLASTIC, F, 0.0155, 0.010, (s * 0.143, 0.309, 0.061), "z", 12); fcyl("Helmet lamp lens", BRUSHED, F, 0.011, 0.004, (s * 0.143, 0.309, 0.067), "z", 12)
        cbox("Helmet neck latch", RAIL if s > 0 else BRUSHED, (0.012, 0.022, 0.05), F, (s * 0.143, 0.044, 0.02), c=0.003)
    label(F, number, 0, 0.040, 0.1405, 0.013, PLASTIC)

def boot(F, material, side):
    """An overboot, toe towards +z, heel at 0."""
    loft("Boot sole", PLASTIC, F, [(0.0, 0.050, 0.004, 0.296), (0.004, 0.056, -0.002, 0.306), (0.026, 0.058, -0.006, 0.312), (0.030, 0.054, -0.002, 0.306)], 14)
    for k in range(6): cbox("Boot tread", PLASTIC, (0.121, 0.014, 0.020), F, (0, 0.012, 0.03 + k * 0.049), c=0)
    loft("Boot upper", material, F, [(0.028, 0.053, 0.0, 0.303), (0.055, 0.055, -0.002, 0.306), (0.078, 0.053, 0.0, 0.292), (0.097, 0.050, 0.002, 0.262), (0.115, 0.049, 0.004, 0.215), (0.138, 0.050, 0.004, 0.172), (0.170, 0.052, 0.0, 0.150), (0.205, 0.056, -0.006, 0.144), (0.236, 0.058, -0.010, 0.146), (0.245, 0.054, -0.006, 0.141)], 16)
    loft("Boot cuff", CLOTH_SLATE, F, [(0.232, 0.061, -0.013, 0.150), (0.236, 0.064, -0.016, 0.153), (0.256, 0.064, -0.016, 0.153), (0.262, 0.060, -0.012, 0.148), (0.262, 0.050, -0.002, 0.138), (0.240, 0.048, 0.0, 0.136)], 16)
    loft("Boot toe cap", GREY, F, [(0.029, 0.0555, 0.225, 0.309), (0.055, 0.0565, 0.225, 0.3105), (0.074, 0.054, 0.225, 0.2985), (0.080, 0.045, 0.23, 0.285)], 16)
    for y, z0, z1, hw in ((0.133, 0.0, 0.186, 0.053), (0.190, -0.007, 0.152, 0.058)):
        loft("Boot strap", PLASTIC, F, [(y, hw - 0.002, z0 + 0.002, z1 - 0.004), (y + 0.003, hw, z0, z1), (y + 0.019, hw + 0.001, z0 - 0.001, z1 - 0.004), (y + 0.022, hw - 0.001, z0 + 0.001, z1 - 0.008)], 14)
        cbox("Boot buckle", BRUSHED, (0.007, 0.028, 0.036), F, (side * (hw + 0.002), y + 0.011, (z0 + z1) / 2 + 0.01), c=0.002)

def glove(F, side, stripe):
    """A pressure glove standing on its cuff ring at the origin of F, fingers up, palm towards the wall."""
    V = F @ Matrix.Rotation(-math.pi / 2, 4, "X")
    turn(V, "Glove ring", BRUSHED, [(0.030, 0), (0.050, 0), (0.053, 0.004), (0.053, 0.014), (0.047, 0.017), (0.047, 0.022), (0.055, 0.025), (0.055, 0.036), (0.046, 0.040)], seg=16)
    loft("Glove gauntlet", QUILT, F, [(0.036, 0.047, -0.046, 0.046), (0.052, 0.050, -0.048, 0.048), (0.066, 0.045, -0.042, 0.042), (0.080, 0.048, -0.044, 0.043), (0.094, 0.042, -0.036, 0.036), (0.108, 0.040, -0.030, 0.031)], 18, 2.2)
    loft("Glove stripe", stripe, F, [(0.0745, 0.047, -0.0435, 0.0430), (0.077, 0.0495, -0.0455, 0.0450), (0.083, 0.0492, -0.045, 0.0445), (0.0855, 0.0465, -0.042, 0.0415)], 18, 2.2)
    loft("Glove palm", CLOTH_SLATE, F, [(0.104, 0.039, -0.028, 0.028), (0.122, 0.044, -0.026, 0.027), (0.150, 0.050, -0.022, 0.026), (0.176, 0.052, -0.020, 0.025), (0.192, 0.050, -0.016, 0.020)], 18, 2.8)
    pad("Glove back plate", GREY, F, (0, 0.158, 0.024), (0.074, 0.044, 0.016), p=4, cuts=3)
    for k, (h, lean) in enumerate(((0.064, 0.10), (0.076, 0.03), (0.071, -0.04), (0.054, -0.13))):
        x = side * (0.037 - 0.0245 * k); r = 0.0126 if k < 3 else 0.0112; e = side * lean
        p = lambda q, bend: (x + e * h * q, 0.182 + h * q, 0.004 - bend)
        tube("Glove finger", CLOTH_SLATE, F, [p(0, 0), p(0.30, 0.0), p(0.62, 0.006), p(0.80, 0.013)], [r, r * 1.02, r * 0.97, r * 0.92], 8, 2)
        tube("Glove fingertip", PLASTIC, F, [p(0.74, 0.010), p(0.80, 0.013), p(0.98, 0.021), p(1.06, 0.026), p(1.09, 0.028)], [r * 0.95, r * 1.06, r * 0.98, r * 0.66, r * 0.2], 8, 1)
    tube("Glove thumb", CLOTH_SLATE, F, [(side * 0.030, 0.118, 0.004), (side * 0.054, 0.140, 0.010), (side * 0.069, 0.164, 0.014), (side * 0.075, 0.182, 0.014)], [0.016, 0.0165, 0.0145, 0.0135], 8, 2)
    tube("Glove fingertip", PLASTIC, F, [(side * 0.0735, 0.176, 0.014), (side * 0.076, 0.186, 0.014), (side * 0.078, 0.200, 0.012), (side * 0.0785, 0.206, 0.011)], [0.0135, 0.0145, 0.0115, 0.003], 8, 2)

def coil(W, x, y, z, r, loops, material, seed, drop=1.18):
    """An umbilical hung up in loops, its two connectors dangling."""
    rd = random.Random(seed); pts = [(x - r * 0.72, y - r * 1.95, z + 0.026), (x - r * 0.95, y - r * 1.2, z + 0.022)]
    for k in range(loops * 10):
        a = math.pi - 2 * math.pi * k / 10; q = k / 10 / loops; j = r * (1 + 0.05 * math.sin(k * 0.63 + seed)); pts.append((x + math.cos(a) * j, y + math.sin(a) * j * drop + (0.010 * math.sin(k * 0.37) if math.sin(a) < 0 else 0), z + (q - 0.5) * 0.075 + rd.uniform(-0.004, 0.004)))
    pts += [(x - r * 0.62, y - r * 1.25, z + 0.045), (x - r * 0.42, y - r * 1.72, z + 0.045)]
    tube("Umbilical", material, W, pts, 0.0125, 6, 3)
    for p, q in ((pts[0], pts[1]), (pts[-1], pts[-2])):
        d = (Vector(p) - Vector(q)).normalized(); p = Vector(p)
        tube("Umbilical plug", BRUSHED, W, [p - d * 0.012, p + d * 0.004, p + d * 0.005, p + d * 0.034, p + d * 0.035, p + d * 0.052], [0.014, 0.015, 0.0185, 0.0185, 0.0145, 0.0145], 10, 1)
    for a in (0.5, -0.45): cbox("Umbilical tie", CLOTH_SLATE, (0.030, 0.020, 0.112), W, (x + math.cos(a * math.pi) * r, y + math.sin(a * math.pi) * r * drop, z), rot=(0, 0, a * math.pi + math.pi / 2), c=0.005)

def hook(W, x, y, reach=0.10):
    fbox("Hook plate", BRUSHED, (0.034, 0.07, 0.008), W, (x, y, 0.004), bevel=0.002)
    pipe("Hook", BRUSHED, W, [(x, y + 0.012, 0.004), (x, y + 0.012, reach), (x, y + 0.045, reach + 0.012)], 0.007, 8)


# ------------------------------------------------------------------ the shell's lining
def lining(f, w, L, spring, apex):
    fbox("Deck base", RUBBER, (2 * w, L, 0.04), f, (0, L / 2, -0.050))
    # Deck plates with fine seams, either side of a grated dust channel.
    vs = [0.0, 0.46, 1.32, 2.18, L - 0.46, L]
    for i, (a, b) in enumerate(zip(vs, vs[1:])):
        whole = i in (0, 4); cols = [(-w, -1.02), (-1.02, 0.0), (0.0, 1.02), (1.02, w)] if whole else [(-w, -1.02), (-1.02, -0.17), (0.17, 1.02), (1.02, w)]
        for u0, u1 in cols:
            fbox("Deck plate", DECK, (u1 - u0 - 0.007, b - a - 0.007, 0.026), f, ((u0 + u1) / 2, (a + b) / 2, -0.013), bevel=0.0025)
            if abs(u0 + u1) < 2.1:
                for p in (u0 + 0.05, u1 - 0.05):
                    for q in (a + 0.05, b - 0.05): fcyl("Deck screw", BRUSHED, f, 0.010, 0.003, (p, q, 0.0005), "z", 6)
    a, b = vs[1], vs[4]
    fbox("Dust channel", PLASTIC, (0.335, b - a, 0.012), f, (0, (a + b) / 2, -0.028), bevel=0.002)
    for s in (-1, 1): fbox("Grille edge", BRUSHED, (0.016, b - a - 0.008, 0.028), f, (s * 0.158, (a + b) / 2, -0.012), bevel=0.003)
    n = 52
    for k in range(n): fbox("Grille bar", BRUSHED, (0.302, 0.011, 0.018), f, (0, a + (b - a) * (k + 0.5) / n, -0.010))
    for s in (-1, 1): fbox("Grille runner", BRUSHED, (0.010, b - a - 0.01, 0.012), f, (s * 0.075, (a + b) / 2, -0.017))
    # Worn chevrons by the doors: some shortened, one or two scuffed away.
    rd = random.Random(5)
    for v, hub in ((0.335, True), (L - 0.335, False)):
        for k in range(17):
            u = -1.0 + k * 0.118; d = 0.105 * rd.choice((1, 1, 1, 0.86, 0.7)); du = 0.06 * rd.choice((1, 1, 0.9))
            if rd.random() < 0.10: continue
            slab_quad(f, (u, v + rd.uniform(-1, 1) * (0.105 - d) / 2), du, d, 0.045, 0.0022, HAZARD)
        for s in (-1, 1): slab_quad(f, (-1.0, v + s * 0.066), 2.0, 0.006, 0, 0.0022, HAZARD)
    label(f, "STAND CLEAR", -0.60, L - 0.56, 0.0016, 0.058, HAZARD); label(f @ Matrix.Translation((0.60, 0.56, 0.0016)) @ Matrix.Rotation(math.pi, 4, "Z"), "STAND CLEAR", 0, 0, 0, 0.058, HAZARD)
    for v in (RIB_V, L / 2, L - RIB_V): rib_arch(f, v, w, spring, apex, depth=RIB_D, width=0.15, holes=False)
    # Ceiling: perforated sheets on the shoulders, plain panels above.
    for a, b in ((RIB_V + 0.085, L / 2 - 0.085), (L / 2 + 0.085, L - RIB_V - 0.085)):
        for lo, hi, m, t in ((0.264, 0.345, PERF, 0.022), (0.350, 0.458, PANEL, 0.03)):
            for s0, s1 in ((lo, hi), (1 - hi, 1 - lo)): skin("Ceiling panel", m, f, w, spring, apex, a, b, s0, s1, thick=t, inward=True, chamfer=0.012)

def overhead(f, w, L, spring, apex):
    """The lamp tray, two ducts, cables and the air-shower rails, all hung from the ribs."""
    z = apex - RIB_D - 0.012; v0, v1 = 0.20, L - 0.20
    fbox("Lamp tray", GREY, (0.50, v1 - v0, 0.022), f, (0, L / 2, z - 0.012), bevel=0.005)
    for s in (-1, 1):
        fbox("Lamp tray lip", GREY, (0.014, v1 - v0, 0.05), f, (s * 0.252, L / 2, z - 0.030), bevel=0.004)
        for a, b in ((0.42, L / 2 - 0.06), (L / 2 + 0.06, L - 0.42)): strip_light(f, (s * 0.155, a, z - 0.042), (s * 0.155, b, z - 0.042), 0.085)
    for m in (L / 2 - 0.62, L / 2 + 0.62): louvre(f @ Matrix.Translation((0, m, z - 0.024)) @ Matrix.Rotation(math.pi, 4, "X"), 0, 0, 0.17, 0.72, 16, z=0.0, name="Return air")
    fcyl("Smoke head", PANEL, f, 0.05, 0.026, (0, L / 2, z - 0.036), "z", 20, 0.062, 0.004); fcyl("Smoke lamp", D_GREEN, f, 0.006, 0.004, (0.028, L / 2, z - 0.050), "z", 8)
    for s in (-1, 1):
        u = s * 0.80; zd = 2.745; R = 0.078
        fcyl("Air duct", HULL2, f, R, L - 0.02, (u, L / 2, zd), "y", 20)
        for v in (RIB_V, L / 2, L - RIB_V):
            fring("Duct strap", BRUSHED, f, R + 0.003, 0.006, (u, v, zd), "y", 20, 4); fbox("Duct hanger", BRUSHED, (0.035, 0.03, 0.10), f, (u, v, zd + R + 0.03), bevel=0.003)
        for v in (0.92, L - 0.92):
            fring("Duct joint", GREY, f, R + 0.002, 0.009, (u, v + 0.29, zd), "y", 20, 5)
            D = f @ Matrix.Translation((u, v, zd)) @ Matrix.Rotation(s * 0.55, 4, "Y"); fbox("Diffuser neck", GREY, (0.10, 0.26, 0.05), D, (0, 0, -R - 0.004), bevel=0.006)
            louvre(D @ Matrix.Translation((0, 0, -R - 0.028)) @ Matrix.Rotation(math.pi, 4, "X") @ Matrix.Rotation(math.pi / 2, 4, "Z"), 0, 0, 0.30, 0.13, 4, name="Diffuser")
        for k, m in enumerate((PLASTIC, CABLE_BLUE if s < 0 else CABLE_RED, PLASTIC)): pipe("Ceiling cable", m, f, [(s * (0.955 + 0.024 * k), 0.02, 2.772 - 0.008 * k), (s * (0.955 + 0.024 * k), L - 0.02, 2.772 - 0.008 * k)], 0.0095, 7)
        for v in (RIB_V, L / 2, L - RIB_V): fbox("Cable clamp", GREY, (0.085, 0.035, 0.10), f, (s * 0.98, v, 2.802), rot=(0, s * 0.3, 0), bevel=0.004)
        # Air shower: a rail along the shoulder, fed from the duct, nozzles aimed at the middle of the floor.
        u, zr = s * (w - RIB_D - 0.052), 2.235; r = 0.027; a, b = 0.20, L - 0.20
        fcyl("Air rail", BRUSHED, f, r, b - a, (u, L / 2, zr), "y", 14)
        for v in (a, b): fcyl("Air rail cap", OCHRE, f, r + 0.004, 0.03, (u, v, zr), "y", 14, None, 0.005)
        for v in (RIB_V, L / 2, L - RIB_V):
            fbox("Rail bracket", METAL, (0.05, 0.06, 0.09), f, (s * (w - RIB_D - 0.018), v, zr), bevel=0.005); fring("Rail clamp", METAL, f, r + 0.003, 0.007, (u, v, zr), "y", 14, 5)
        for k in range(6):
            v = 0.58 + (L - 1.16) * k / 5; N = f @ Matrix.Translation((u, v, zr)) @ Matrix.Rotation(-s * math.radians(118), 4, "Y")
            fcyl("Nozzle collar", BRUSHED, f, r + 0.006, 0.030, (u, v, zr), "y", 12)
            turn(N, "Air nozzle", BRUSHED, [(0.012, 0.016), (0.012, 0.034), (0.018, 0.036), (0.018, 0.050), (0.013, 0.052), (0.013, 0.058), (0.023, 0.082), (0.023, 0.090), (0.018, 0.090), (0.008, 0.070)], seg=8)
        v = L / 2 + s * 0.17
        tube("Air feed", PLASTIC, f, [(s * 0.80, v, zd + 0.02), (s * 0.93, v, zd - 0.03), (s * 1.18, v, 2.62), (s * 1.47, v, 2.47), (u, v, 2.33), (u, v, zr + 0.01)], 0.021, 10, 5)
        fring("Feed collar", OCHRE, f, 0.024, 0.006, (u, v, zr + 0.045), "z", 14, 6)


# ------------------------------------------------------------------ the suit side
def suit_side(f, w, L):
    W = side_wall(f, w, -1, L / 2); T = Matrix.Rotation(-math.pi / 2, 4, "X")      # W @ T: x right, y towards the wall, z up
    top = 0.445; front = 0.50
    # The bench: boards on panels, cubbies under it, two cushions with a timber step between them.
    fbox("Bench body", GREY, (2.58, 0.345, 0.02), W, (0, 0.250, 0.100), bevel=0.004); fbox("Bench floor", GREY, (2.62, 0.03, front - 0.12), W, (0, 0.075, 0.305), bevel=0.006)
    fbox("Bench plinth", PLASTIC, (2.56, 0.058, front - 0.20), W, (0, 0.030, 0.275), bevel=0.004)
    for x in (-1.30, -0.36, 0.40, 1.30): fbox("Bench side", PANEL, (0.034, top - 0.03, front - 0.105), W, (x, (top + 0.004) / 2 , 0.095 + (front - 0.105) / 2), bevel=0.007)
    fbox("Bench top", GREY, (2.66, 0.028, front - 0.075), W, (0, top - 0.014, 0.075 + (front - 0.075) / 2), bevel=0.006)
    fbox("Bench edge", SLAT, (2.66, 0.050, 0.022), W, (0, top - 0.010, front + 0.009), bevel=0.007)
    for a, b in ((-1.372, -0.078), (0.078, 1.372)): fbox("Bench infill", GREY, (b - a, 0.028, 0.085), W, ((a + b) / 2, top - 0.0165, 0.044), bevel=0.004)
    for x0, x1 in ((-1.31, -0.20), (0.20, 1.31)):
        fbox("Cushion base", CLOTH_SLATE, (x1 - x0, 0.034, 0.395), W, ((x0 + x1) / 2, top + 0.018, 0.297), bevel=0.013)
        quilt(W @ Matrix.Translation(((x0 + x1) / 2, top + 0.030, 0.297)) @ T, 0, 0, x1 - x0 - 0.01, 0.385, 5, 2, CLOTH_SLATE, 0.036, 0.010, "Cushion")
    for k in range(6): fbox("Step slat", TIMBER, (0.056, 0.024, 0.392), W, (-0.16 + 0.064 * k, top + 0.013, 0.297), bevel=0.005)
    strip_light(W, (-1.24, top - 0.052, 0.455), (-0.40, top - 0.052, 0.455), 0.045, up=(0, 1, 0)); strip_light(W, (0.46, top - 0.052, 0.455), (1.24, top - 0.052, 0.455), 0.045, up=(0, 1, 0))
    for x, m, d in ((-1.13, HULL2, 0.02), (-0.97, HULL2, 0.0), (-0.74, CLOTH_SAND, 0.03), (-0.58, CLOTH_SAND, 0.012)):
        boot(W @ Matrix.Translation((x, 0.0905, 0.135 + d)) @ Matrix.Rotation(0.05 if x in (-1.13, -0.74) else -0.06, 4, "Y"), m, -1 if x in (-1.13, -0.74) else 1)
    D = W @ Matrix.Translation((0, 0, front - 0.055))
    hatch(D, 0.02, 0.247, 0.68, 0.30, "LINERS", z=0.0)
    for k in (0, 1): boot(W @ Matrix.Translation((0.545 + 0.155 * k, 0.0905, 0.14)) @ Matrix.Rotation(0.04 - 0.1 * k, 4, "Y"), CLOTH_SLATE, 2 * k - 1)
    stow_bag(W, 1.02, 0.215, 0.40, 0.245, 0.30, CLOTH_SAND, tag="WIPES", z=0.14)
    # Wall linings: quilted backrests, timber behind the shelves.
    A, B = (-1.372, -0.078), (0.078, 1.372)
    quilt(W, -0.725, 0.835, 1.284, 0.71, 4, 2, QUILT, 0.055)
    quilt(W, 0.60, 0.665, 1.03, 0.37, 4, 1, QUILT, 0.055)
    plate(W, 1.248, 0.665, 0.236, 0.37, GREY, 0.02)
    fbox("Peg board", PERF, (1.284, 0.60, 0.014), W, (0.725, 1.160, 0.007), bevel=0.003)
    fbox("Rail board", PANEL, (1.284, 0.255, 0.02), W, (-0.725, 1.327, 0.010), bevel=0.006)
    for x in (-0.725, 0.725):
        slats(W, x, 1.755, 1.284, 0.53, 21); fbox("Shelf", TIMBER, (1.284, 0.028, 0.33), W, (x, 1.475, 0.17), bevel=0.006); fbox("Shelf lip", BRUSHED, (1.284, 0.052, 0.010), W, (x, 1.484, 0.341), bevel=0.003)
        for q in (-0.50, 0.50):
            fbox("Shelf bracket", BRUSHED, (0.022, 0.016, 0.27), W, (x + q, 1.452, 0.15), bevel=0.003); fbox("Shelf bracket", BRUSHED, (0.022, 0.13, 0.014), W, (x + q, 1.396, 0.024), bevel=0.003); pipe("Shelf stay", BRUSHED, W, [(x + q, 1.345, 0.028), (x + q, 1.449, 0.20)], 0.007, 6)
        strip_light(W, (x - 0.46, 1.447, 0.285), (x + 0.46, 1.447, 0.285), 0.055, up=(0, 1, 0))
        fbox("Canopy", PANEL, (1.284, 0.036, 0.27), W, (x, 2.050, 0.135), bevel=0.010); strip_light(W, (x - 0.60, 2.014, 0.225), (x + 0.60, 2.014, 0.225), 0.055, up=(0, 1, 0))
        fbox("Canopy line", I_OCHRE, (1.20, 0.012, 0.006), W, (x, 2.050, 0.271), bevel=0.002)
    placard(W, -0.725, 2.105, "SUIT UP: BOOTS  GLOVES  HELMET  CHECK", 0.62, 0.05, 0.0, PANEL)
    handrail(W @ Matrix.Translation((0, 0, 0.018)), -1.23, 1.285, -0.22, 1.285, 0.065)
    # Helmets in padded cradles.
    for x, turn_, m, n in ((-1.07, 0.32, I_OCHRE, "EVA 1"), (-0.42, -0.26, CLOTH_SLATE, "EVA 2")):
        fbox("Cradle", GREY, (0.29, 0.012, 0.28), W, (x, 1.495, 0.190), bevel=0.004)
        for k in range(3):
            a = 2 * math.pi * k / 3 + turn_ + math.pi / 3; C = W @ Matrix.Translation((x, 1.5, 0.208)) @ Matrix.Rotation(a, 4, "Y"); fbox("Cradle pad", PLASTIC, (0.05, 0.040, 0.016), C, (0, 0.019, 0.1335), bevel=0.005)
        helmet(W @ Matrix.Translation((x, 1.501, 0.208)) @ Matrix.Rotation(turn_, 4, "Y") @ Matrix.Scale(0.9, 4), m, n)
        placard(W, x, 1.484, n, 0.10, 0.034, 0.346, PANEL)
    pad("Visor cloth", CLOTH_SAND, W, (-0.745, 1.512, 0.20), (0.17, 0.046, 0.15), seed=4, cuts=3); pad("Visor cloth", QUILT, W, (-0.75, 1.546, 0.19), (0.155, 0.034, 0.13), seed=9, cuts=3)
    # Gloves on drying posts; a folded coverall.
    fbox("Dryer", PLASTIC, (0.62, 0.030, 0.16), W, (0.43, 1.504, 0.165), bevel=0.007); fbox("Dryer line", D_AMBER, (0.05, 0.005, 0.003), W, (0.17, 1.504, 0.246), bevel=0.0005)
    for x, s, m in ((0.205, 1, I_OCHRE), (0.355, -1, I_OCHRE), (0.515, 1, CLOTH_SLATE), (0.665, -1, CLOTH_SLATE)):
        glove(W @ Matrix.Translation((x, 1.519, 0.165)) @ Matrix.Rotation(0.12 * s, 4, "Y"), -s, m)
    for k, (m, h, dx) in enumerate(((CLOTH_ORANGE, 0.062, 0), (CLOTH_ORANGE, 0.055, 0.008), (QUILT, 0.044, -0.006))): pad("Folded coverall", m, W, (1.06 + dx, 1.522 + 0.050 * k, 0.175), (0.40 - 0.02 * k, h, 0.27 - 0.012 * k), seed=k + 2, p=4.0, cuts=4)
    fbox("Coverall band", PLASTIC, (0.028, 0.172, 0.282), W, (0.965, 1.572, 0.175), bevel=0.012); placard(W, 1.10, 1.548, "CREW 1", 0.09, 0.03, 0.3145, PANEL)
    # Hooks: two umbilicals, a brush, and the dust wand on its hose.
    fbox("Hook rail", BRUSHED, (1.02, 0.045, 0.012), W, (0.60, 1.335, 0.020), bevel=0.004); R = W @ Matrix.Translation((0, 0, 0.026))
    for x, m, s in ((0.30, CABLE_BLUE, 1), (0.66, HULL2, 2)): hook(R, x, 1.320, 0.115); coil(W, x, 1.180, 0.095, 0.133, 5 - s, m, s)
    hook(R, 0.95, 1.330, 0.05); loft("Brush handle", SLAT, W @ Matrix.Translation((0.95, 0, 0)), [(1.085, 0.014, 0.050, 0.072), (1.16, 0.017, 0.048, 0.074), (1.25, 0.013, 0.052, 0.071), (1.315, 0.017, 0.050, 0.073), (1.325, 0.013, 0.053, 0.070)], 12)
    fring("Brush loop", CLOTH_SLATE, W, 0.018, 0.0035, (0.95, 1.338, 0.0615), "z", 14, 5)
    fbox("Brush head", SLAT, (0.155, 0.040, 0.044), W, (0.95, 1.075, 0.061), bevel=0.008)
    for k in range(9): cbox("Bristles", PLASTIC, (0.0155, 0.062, 0.036), W, (0.95 - 0.066 + 0.0165 * k, 1.028, 0.061), rot=(0, 0, (k - 4) * 0.02), c=0.002)
    for y in (1.03, 1.235): fbox("Wand clip", PLASTIC, (0.055, 0.035, 0.040), W, (1.225, y, 0.030), bevel=0.006)
    tube("Dust wand", BRUSHED, W, [(1.225, 0.96, 0.066), (1.225, 1.12, 0.066), (1.225, 1.262, 0.066)], 0.0155, 12, 1); tube("Wand grip", PLASTIC, W, [(1.225, 1.045, 0.066), (1.225, 1.06, 0.066), (1.225, 1.20, 0.066), (1.225, 1.215, 0.066)], [0.018, 0.0215, 0.0205, 0.018], 12, 2)
    loft("Wand nozzle", PLASTIC, W @ Matrix.Translation((1.225, 0, 0)), [(1.255, 0.018, 0.048, 0.084), (1.285, 0.030, 0.051, 0.081), (1.325, 0.062, 0.056, 0.076), (1.345, 0.062, 0.057, 0.075)], 16); fbox("Wand trigger", I_OCHRE, (0.014, 0.045, 0.014), W, (1.225, 1.165, 0.088), bevel=0.004)
    line = [Vector(p) for p in ((1.225, 0.965, 0.066), (1.222, 0.90, 0.070), (1.17, 0.79, 0.105), (1.05, 0.735, 0.120), (1.02, 0.65, 0.115), (1.10, 0.575, 0.100), (1.20, 0.590, 0.085), (1.248, 0.625, 0.058), (1.248, 0.655, 0.020))]
    fine = [q for i in range(len(line) - 1) for q in spline(line, i, 9)] + [line[-1]]; tube("Wand hose", PLASTIC, W, fine, [0.0150 if k % 2 else 0.0195 for k in range(len(fine))], 7, 1)
    fcyl("Hose port", BRUSHED, W, 0.036, 0.022, (1.248, 0.665, 0.030), "z", 20, None, 0.004); placard(W, 1.095, 1.255, "DUST VAC", 0.12, 0.034, 0.014, GREY)
    placard(W, 0.795, 0.905, "UMBILICALS", 0.16, 0.036, 0.014, GREY)
    # A holding rail up the middle rib.
    handrail(W @ Matrix.Translation((0, 0, RIB_D)), 0, 0.62, 0, 1.40, 0.06)


# ------------------------------------------------------------------ the pressure side
def guarded(P, x, y, title, lamp, cap):
    """A palm button in a guard ring, under a hinged clear cover."""
    fbox("Button plate", PANEL, (0.150, 0.150, 0.008), P, (x, y, 0.004), bevel=0.003); fasteners(P, x, y, 0.150, 0.150, 0.010, 0.016, r=0.006)
    fcyl("Button light", lamp, P, 0.046, 0.008, (x, y, 0.011), "z", 26); fring("Button guard", BRUSHED, P, 0.051, 0.007, (x, y, 0.018), "z", 26, 8); fcyl("Button cap", cap, P, 0.036, 0.024, (x, y, 0.022), "z", 24, None, 0.006)
    C = P @ Matrix.Translation((x, y + 0.070, 0.014)) @ Matrix.Rotation(-0.62, 4, "X"); fbox("Button cover", CLEAR, (0.132, 0.120, 0.004), C, (0, -0.062, 0.030), bevel=0.0015)
    for s in (-1, 1): cbox("Button cover side", CLEAR, (0.003, 0.118, 0.028), C, (s * 0.0645, -0.062, 0.015), c=0)
    fcyl("Button hinge", BRUSHED, P, 0.006, 0.136, (x, y + 0.070, 0.014), "x", 8); placard(P, x, y - 0.096, title, 0.150, 0.030, 0.0, PANEL)

def pressure_side(f, w, L):
    W = side_wall(f, w, 1, L / 2); at = lambda x, z: (w - z, L / 2 - x, 0)
    # ---- near the outer door: gas bottles, manifold, equalisation valve
    isogrid(W, -0.725, 0.925, 1.284, 1.02, 0.215); plate(W, -0.725, 1.735, 1.284, 0.56, PANEL, 0.022)
    plate(W, -0.725, 0.31, 1.284, 0.17, GREY, 0.022, bolts=False)
    fbox("Drum plinth", GREY, (0.90, 0.090, 0.32), W, (-0.92, 0.045, 0.19), bevel=0.012); fbox("Plinth edge", I_OCHRE, (0.86, 0.018, 0.006), W, (-0.92, 0.060, 0.351), bevel=0.002)
    zc = 0.205
    for x, m, body, t in ((-1.21, CABLE_BLUE, PANEL, "OXYGEN"), (-0.925, CABLE_BLUE, PANEL, "OXYGEN"), (-0.64, I_OCHRE, HULL2, "NITROGEN")):
        u, v, _ = at(x, zc); got = bottle(f, u, v, 0.088, 0.122, 1.10, body, m); got[0].name = "Drum gas"      # solid
        fbox("Gas label", PANEL if body is not PANEL else GREY, (0.075, 0.20, 0.010), W, (x, 0.60, zc + 0.1205), bevel=0.001); V = W @ Matrix.Translation((x, 0.60, zc + 0.1262)) @ Matrix.Rotation(math.pi / 2, 4, "Z"); label(V, t, 0, 0.012, 0, 0.026, PLASTIC, fit=0.18); label(V, "200 bar", 0, -0.020, 0, 0.018, PLASTIC)
        for y in (0.36, 0.98):
            turn(f, "Gas clamp", BRUSHED, [(0.120, -0.004), (0.1265, -0.004), (0.1265, 0.026), (0.120, 0.026)], (u, v, y), 26); fbox("Clamp buckle", PLASTIC, (0.05, 0.045, 0.018), W, (x, y + 0.011, zc + 0.131), bevel=0.004); fbox("Clamp foot", BRUSHED, (0.06, 0.05, 0.060), W, (x, y + 0.011, 0.054), bevel=0.004)
        # Copper pigtail up to the manifold, a hand valve and a dial for each bottle.
        pipe("Pigtail", COPPER, W, [(x, 1.232, zc + 0.012), (x, 1.232, zc + 0.062), (x + 0.066, 1.232, zc + 0.062), (x + 0.066, 1.33, zc + 0.04), (x, 1.40, 0.135), (x, 1.51, 0.135)], 0.0085, 8)
        fcyl("Pigtail nut", BRUSHED, W, 0.015, 0.026, (x, 1.475, 0.135), "y", 6); fcyl("Manifold tee", BRUSHED, W, 0.030, 0.075, (x, 1.52, 0.135), "x", 14, None, 0.004)
        valve(W @ Matrix.Translation((0, 0, 0.150)), x, 1.52, 0.044, 0.052, m if m is not CABLE_BLUE else CABLE_BLUE)
        fcyl("Gauge stem", BRUSHED, W, 0.009, 0.12, (x, 1.60, 0.135), "y", 8); fbox("Gauge block", BRUSHED, (0.05, 0.05, 0.03), W, (x, 1.675, 0.128), bevel=0.004); gauge(W, x, 1.675, 0.060, 0.143, {-1.21: 0.72, -0.925: 0.44, -0.64: 0.83}[x])
        placard(W, x, 1.785, {-1.21: "O2 A", -0.925: "O2 B", -0.64: "N2"}[x], 0.10, 0.032, 0.022, GREY)
    pipe("Manifold", BRUSHED, W, [(-1.335, 1.52, 0.135), (-0.29, 1.52, 0.135)], 0.021, 14); fcyl("Manifold cap", BRUSHED, W, 0.029, 0.03, (-1.335, 1.52, 0.135), "x", 6)
    for x in (-1.07, -0.78): fbox("Manifold bracket", GREY, (0.03, 0.052, 0.140), W, (x, 1.52, 0.090), bevel=0.005)
    # The riser: outside air on one side, cabin air on the other, and a big wheel between.
    x = -0.29; z = 0.135
    pipe("Equalisation pipe", HULL2, W, [(x, 0.03, z), (x, 2.02, z), (x, 2.02, 0.0)], 0.036, 16); fcyl("Pipe foot", BRUSHED, W, 0.062, 0.022, (x, 0.0125, z), "y", 18, None, 0.004)
    for y in (0.42, 0.95, 1.42, 1.60):
        fcyl("Pipe flange", BRUSHED, W, 0.058, 0.024, (x, y, z), "y", 18, None, 0.003)
        for k in range(6): a = 2 * math.pi * k / 6; fcyl("Flange bolt", PLASTIC, W, 0.006, 0.036, (x + math.cos(a) * 0.048, y, z + math.sin(a) * 0.048), "y", 6)
    fcyl("Pipe flange", BRUSHED, W, 0.055, 0.014, (x, 2.02, 0.029), "z", 18, None, 0.003)
    for y in (0.24, 1.86): fbox("Pipe clamp", GREY, (0.10, 0.035, 0.120), W, (x, y, 0.078), bevel=0.006)
    turn(W @ Matrix.Translation((x, 1.18, z)), "Valve body", HULL2, [(0, -0.052), (0.050, -0.046), (0.066, -0.018), (0.066, 0.018), (0.050, 0.044), (0.030, 0.056), (0.030, 0.070), (0, 0.070)], seg=22)
    valve(W @ Matrix.Translation((0, 0, z + 0.05)), x, 1.18, 0.112, 0.085, RAIL); placard(W @ Matrix.Translation((0, 0, z + 0.034)), x, 0.80, "EQUALISE", 0.13, 0.036, 0.0, PANEL); placard(W @ Matrix.Translation((0, 0, z + 0.034)), x, 0.755, "OPEN SLOWLY", 0.13, 0.026, 0.0, HAZARD)
    gauge(W @ Matrix.Translation((0, 0, z + 0.030)), x, 1.72, 0.062, 0.006, 0.55)
    # ---- near the hub: the vent pump's cabinet and the repress panel over it
    c = 0.725; d = 0.44
    fbox("Case pump cabinet", GREY, (1.27, 0.76, d - 0.095), W, (c, 0.45, 0.085 + (d - 0.095) / 2), bevel=0.012); fbox("Case pump plinth", PLASTIC, (1.21, 0.066, d - 0.17), W, (c, 0.034, 0.09 + (d - 0.17) / 2), bevel=0.004)
    fbox("Case pump top", BRUSHED, (1.30, 0.026, d - 0.06), W, (c, 0.843, 0.075 + (d - 0.06) / 2), bevel=0.007); fbox("Counter edge", I_OCHRE, (1.24, 0.010, 0.006), W, (c, 0.843, 0.0225 + d), bevel=0.002)
    fbox("Counter upstand", BRUSHED, (1.284, 0.10, 0.07), W, (c, 0.878, 0.037), bevel=0.004)
    P = W @ Matrix.Translation((0, 0, d - 0.011)); louvre(P, 0.355, 0.60, 0.44, 0.36, 9, PANEL); hatch(P, 0.965, 0.47, 0.62, 0.62, "VENT PUMP", hinge=1)
    placard(P, 0.355, 0.365, "PUMP INTAKE: KEEP CLEAR", 0.40, 0.040, 0.0, HAZARD); gauge(P, 0.225, 0.215, 0.052, 0.0, 0.34); fcyl("Drain port", BRUSHED, P, 0.030, 0.045, (0.40, 0.215, 0.022), "z", 18, None, 0.004); fcyl("Drain cap", I_OCHRE, P, 0.024, 0.018, (0.40, 0.215, 0.050), "z", 8, None, 0.003); placard(P, 0.51, 0.215, "DRAIN", 0.09, 0.03)
    # Left out on the counter: a seal kit in its tray, and a roll of tape.
    N = W @ Matrix.Translation((0.40, 0.857, 0.265)) @ Matrix.Rotation(0.16, 4, "Y")
    fbox("Kit box", I_OCHRE, (0.24, 0.062, 0.15), N, (0, 0.031, 0), bevel=0.010); fbox("Kit lid", GREY, (0.246, 0.024, 0.156), N, (0, 0.074, 0), bevel=0.007); pipe("Kit handle", PLASTIC, N, [(-0.045, 0.042, 0.074), (-0.045, 0.042, 0.098), (0.045, 0.042, 0.098), (0.045, 0.042, 0.074)], 0.006, 6); label(N, "SEAL KIT", -0.082, 0.024, 0.0757, 0.013, PLASTIC)
    turn(f, "Tape roll", CLOTH_SLATE, [(0.030, 0), (0.052, 0), (0.052, 0.045), (0.030, 0.045), (0.030, 0)], (w - 0.27, L / 2 - 0.66, 0.8565), 20)
    plate(W, c, 1.50, 1.284, 1.08, PANEL, 0.022, bolts=False)
    fbox("Panel box", GREY, (1.12, 0.84, 0.115), W, (c, 1.43, 0.0785), bevel=0.014); fbox("Panel face", PLASTIC, (1.075, 0.795, 0.010), W, (c, 1.43, 0.1385), bevel=0.003)
    Q = W @ Matrix.Translation((c, 1.43, 0.1437))
    # Three engraved plates on the dark face, with gaps between: read-outs, commands, breakers.
    for x, y, a, b in ((-0.165, 0.198, 0.72, 0.375), (0.368, 0.198, 0.315, 0.375), (-0.165, -0.198, 0.72, 0.375), (0.368, -0.198, 0.315, 0.375)): fbox("Panel plate", GREY, (a, b, 0.006), Q, (x, y, 0.003), bevel=0.002); fasteners(Q, x, y, a, b, 0.008, 0.017, r=0.006)
    K = Q @ Matrix.Translation((0, 0, 0.006))
    display(K, -0.265, 0.198, 0.46, 0.30, "CHAMBER kPa", "graph", seed=11); display(K, 0.092, 0.235, 0.165, 0.225, "SUITS", "bars", seed=5)
    for k, m in enumerate((D_GREEN, D_GREEN, D_AMBER)): cbox("Status lamp", m, (0.036, 0.018, 0.008), K, (0.042 + k * 0.05, 0.085, 0.004), c=0.002)
    label(K, "CHAMBER", 0.368, 0.363, 0.0005, 0.018, PANEL); gauge(K, 0.300, 0.262, 0.066, 0.0, 0.62); gauge(K, 0.440, 0.262, 0.066, 0.0, 0.30); label(K, "INSIDE", 0.300, 0.180, 0.0005, 0.014, PANEL); label(K, "OUTSIDE", 0.440, 0.180, 0.0005, 0.014, PANEL)
    for k in range(4):
        x = 0.258 + k * 0.073; fcyl("Toggle nut", BRUSHED, K, 0.013, 0.008, (x, 0.098, 0.004), "z", 6); tube("Toggle", BRUSHED, K, [(x, 0.098, 0.006), (x, 0.098 + (0.012 if k != 2 else -0.012), 0.034)], [0.004, 0.0062], 8, 1); label(K, ("FAN", "HEAT", "LAMP", "COMM")[k], x, 0.062, 0.0005, 0.0125, PANEL)
        for s in (-1, 1): cbox("Toggle guard", BRUSHED, (0.004, 0.044, 0.030), K, (x + s * 0.023, 0.098, 0.015), c=0.0015)
    guarded(K, -0.425, -0.185, "REPRESS", D_GREEN, PANEL); guarded(K, -0.235, -0.185, "DEPRESS", D_AMBER, I_OCHRE)
    label(K, "CHAMBER COMMAND", -0.515, -0.050, 0.0005, 0.020, PANEL, "LEFT"); fbox("Command line", PANEL, (0.69, 0.002, 0.0008), K, (-0.165, -0.066, 0.0004))
    # A rotary mode switch with its marks.
    x, y = 0.030, -0.185
    fcyl("Mode ring", BRUSHED, K, 0.056, 0.008, (x, y, 0.004), "z", 28, None, 0.002); fcyl("Mode knob", PLASTIC, K, 0.038, 0.030, (x, y, 0.022), "z", 10, 0.034, 0.003); fbox("Mode grip", PLASTIC, (0.018, 0.076, 0.018), K, (x, y, 0.040), rot=(0, 0, -0.75), bevel=0.004); cbox("Mode mark", D_WHITE, (0.004, 0.022, 0.001), K, (x + 0.017, y + 0.018, 0.0495), rot=(0, 0, -0.75), c=0)
    for a, t in ((2.35, "MAN"), (0.79, "AUTO")): label(K, t, x + math.cos(a) * 0.080, y + math.sin(a) * 0.080, 0.0005, 0.015, PANEL)
    label(K, "MODE", x, y - 0.078, 0.0005, 0.016, PANEL)
    fring("Stop guard", RAIL, K, 0.036, 0.006, (0.140, -0.225, 0.016), "z", 24, 6); fcyl("Stop stem", BRUSHED, K, 0.018, 0.030, (0.140, -0.225, 0.015), "z", 14); fcyl("Stop button", RED, K, 0.030, 0.018, (0.140, -0.225, 0.038), "z", 22, None, 0.006); label(K, "ABORT", 0.140, -0.170, 0.0005, 0.018, PANEL)
    # The checklist under two clips, and a pencil on a string.
    X, Y = 0.368, -0.205
    fbox("Checklist board", PLASTIC, (0.255, 0.330, 0.006), K, (X, Y, 0.004), bevel=0.002); fbox("Checklist", PANEL, (0.235, 0.300, 0.002), K, (X, Y - 0.006, 0.0090), bevel=0.0005); label(K, "EVA CHECKLIST", X - 0.105, Y + 0.122, 0.0106, 0.019, PLASTIC, "LEFT")
    for k, t in enumerate(("Boots locked", "Gloves locked", "Helmet locked", "Suit at 30 kPa", "Oxygen above 90%", "Radio check", "Inner door shut", "Depress")):
        yk = Y + 0.088 - k * 0.0275; cbox("Checklist box", PLASTIC, (0.011, 0.011, 0.0008), K, (X - 0.098, yk, 0.0104), c=0); cbox("Checklist tick", PANEL if k > 4 else I_OCHRE, (0.0078, 0.0078, 0.0008), K, (X - 0.098, yk, 0.0112), c=0); label(K, t, X - 0.082, yk, 0.0106, 0.0145, PLASTIC, "LEFT")
    for s in (-1, 1): fbox("Checklist clip", BRUSHED, (0.035, 0.022, 0.008), K, (X + s * 0.07, Y + 0.155, 0.012), bevel=0.002)
    # Lamp hood over the panel, conduits up to the ceiling.
    fbox("Panel hood", GREY, (1.12, 0.026, 0.215), W, (c, 1.868, 0.130), bevel=0.007); strip_light(W, (c - 0.50, 1.842, 0.200), (c + 0.50, 1.842, 0.200), 0.05, up=(0, 1, 0))
    for k, (x, m) in enumerate(((0.42, PLASTIC), (0.455, CABLE_BLUE), (0.49, PLASTIC), (0.525, CABLE_RED))): pipe("Panel cable", m, W, [(x, 1.875, 0.06), (x, 2.085, 0.06), (x, 2.085, 0.022)], 0.0105, 7)
    fbox("Cable gland", PLASTIC, (0.17, 0.055, 0.014), W, (0.4725, 2.085, 0.029), bevel=0.004); fbox("Cable tie", GREY, (0.155, 0.018, 0.052), W, (0.4725, 1.975, 0.048), bevel=0.003)
    louvre(W, 0.98, 1.963, 0.56, 0.13, 4, GREY, 0.022, "Relief vent")
    handrail(W @ Matrix.Translation((0, 0, RIB_D)), 0, 0.95, 0, 1.62, 0.06)


# ------------------------------------------------------------------ the two ends, beside the doors
def caged_lamp(E, x, y, lamp):
    fcyl("Lamp base", METAL, E, 0.056, 0.026, (x, y, 0.013), "z", 18, 0.050); turn(E, "Lamp dome", lamp, [(0.034, 0.024), (0.034, 0.058), (0.027, 0.078), (0.013, 0.089), (0, 0.091)], (x, y, 0), 16)
    fring("Lamp cage", BRUSHED, E, 0.045, 0.0035, (x, y, 0.055), "z", 20, 5)
    for k in range(3):
        a = math.pi * k / 3 + 0.2; c, s = math.cos(a), math.sin(a); tube("Lamp cage", BRUSHED, E, [(x - 0.046 * c, y - 0.046 * s, 0.022), (x - 0.046 * c, y - 0.046 * s, 0.062), (x - 0.030 * c, y - 0.030 * s, 0.092), (x, y, 0.103), (x + 0.030 * c, y + 0.030 * s, 0.092), (x + 0.046 * c, y + 0.046 * s, 0.062), (x + 0.046 * c, y + 0.046 * s, 0.022)], 0.0032, 4, 1)

def ends(f, w, L):
    for which in (0, 1):
        E = end_face(f, L, which)
        for s in (-1, 1):
            x = s * 1.462; wd = 0.36
            fbox("Corner kick", METAL, (wd, 0.10, 0.018), E, (x, 0.055, 0.009), bevel=0.004); plate(E, x, 0.545, wd, 0.86, PANEL, 0.022); caged_lamp(E, x, 2.27, AMBER if which else D_GREEN)
            right = s > 0
            if right:      # the door's own control
                plate(E, x, 1.55, wd, 1.11, PANEL, 0.022); B = E @ Matrix.Translation((0, 0, 0.022))
                fbox("Door box", GREY, (0.22, 0.38, 0.055), B, (x, 1.42, 0.0275), bevel=0.010); G = B @ Matrix.Translation((0, 0, 0.055))
                display(G, x, 1.525, 0.185, 0.115, "OUTER" if which else "INNER", "list", seed=3 + which)
                for q, m, t in ((-0.048, D_GREEN, "OPEN"), (0.048, D_AMBER, "SHUT")): fcyl("Door button rim", BRUSHED, G, 0.029, 0.008, (x + q, 1.395, 0.004), "z", 18, 0.027); fcyl("Door button", PANEL, G, 0.021, 0.014, (x + q, 1.395, 0.009), "z", 16, 0.018); fcyl("Door button lamp", m, G, 0.007, 0.002, (x + q, 1.395, 0.0168), "z", 10); label(G, t, x + q, 1.350, 0.0005, 0.016, PANEL)
                pipe("Door cable", PLASTIC, B, [(x, 1.60, 0.022), (x, 1.98, 0.022), (x, 1.98, 0.0)], 0.010, 8); fbox("Cable tie", GREY, (0.04, 0.02, 0.034), B, (x, 1.80, 0.017), bevel=0.003); fcyl("Cable gland", PLASTIC, B, 0.018, 0.012, (x, 1.98, 0.006), "z", 12)
                placard(B, x, 1.155, "MARS" if which else "TO BASE", 0.20, 0.045, 0.0, GREY)
            elif which == 0:
                plate(E, x, 1.55, wd, 1.11, PANEL, 0.022); extinguisher(E, x, 1.42, 0.022); placard(E, x, 1.80, "FIRE", 0.14, 0.05, 0.022, RED, PANEL)
            else:
                plate(E, x, 1.55, wd, 1.11, PANEL, 0.022, bolts=False); hatch(E, x, 1.50, 0.31, 0.40, None, RED, 0.022); placard(E, x, 1.80, "SPARE AIR MASKS", 0.28, 0.045, 0.022, RED, PANEL)


def slim(objects):
    """Spend triangles where they show: a bevel on a part under 2 cm thick and lettering's sides and back are never seen."""
    for o in objects:
        if o.type != "MESH": continue
        me = o.data
        if o.name.startswith("Label"):
            bm = bmesh.new(); bm.from_mesh(me); bm.normal_update(); bmesh.ops.delete(bm, geom=[p for p in bm.faces if p.normal.z < 0.5], context="FACES"); bm.to_mesh(me); bm.free()
        elif len(me.vertices) == 32 and len(me.polygons) in (30, 34):        # a box from box(): 30 faces, bevelled in two steps
            hi = [max(v.co[i] for v in me.vertices) for i in range(3)]; size = [2 * h for h in hi]
            if min(size) > 0.046: continue
            plain = min(size) < 0.0201 and not (min(size) > 0.0101 and max(size) > 0.35)
            bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
            if not plain: bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(0.005, min(size) * 0.2), segments=1, affect="EDGES")
            bm.to_mesh(me); bm.free()
        elif o.name.startswith(("Fastener", "Deck screw", "Gauge face", "Gauge hub")):      # nobody sees the underside
            bm = bmesh.new(); bm.from_mesh(me); bm.normal_update(); bmesh.ops.delete(bm, geom=[p for p in bm.faces if p.normal.z < -0.5], context="FACES"); bm.to_mesh(me); bm.free()

def build(f, w, L, spring, apex, labels):
    before = set(current.objects)
    lining(f, w, L, spring, apex); overhead(f, w, L, spring, apex); suit_side(f, w, L); pressure_side(f, w, L); ends(f, w, L); slim([o for o in current.objects if o not in before])
