"""
The shared kit for the insides of the base. outpost_modules.py loads it into its own namespace, so every room file
(interiors/<room>.py) can use everything here and every helper there (fbox, fcyl, fring, pipe, sweep, skin, ftext...).

WALL FRAMES. Almost everything here is built on a "wall frame" W, a Matrix with x = right as you look at the wall,
y = up, z = out of the wall into the room. wall(f, loc, facing) makes one. `fbox(name, material, (w, h, d), W, (x, y, z))`
and `fcyl(..., W, r, depth, loc, axis)` work directly in it (loc is the middle of the box).
For the round hub: build things flat in Matrix.Identity(4) as if it were W, then round_wall(objects, angle) wraps them
onto the drum.

Names matter: an object whose name contains one of outpost_modules.SOLID_KEYS stops the player; anything else is
walk-through. Materials are a contract with Scripts/Base/OutpostModules.cs: use only those listed there and here.
"""
# ------------------------------------------------------------------ materials
TIMBER = mat("Int Timber", "A67B50", 0.55)                # oiled wood, grain along game x (level boards)
SLAT = mat("Int Slat", "A67B50", 0.55)                    # the same wood, grain upright
QUILT = mat("Int Quilt", "D3CCBF", 0.95)                  # pale padded cloth (Nomex/beta cloth)
CLOTH_ORANGE = mat("Int Cloth Orange", "B4512B", 0.95); CLOTH_TEAL = mat("Int Cloth Teal", "2F6B70", 0.95)
CLOTH_SLATE = mat("Int Cloth Slate", "3C4552", 0.95); CLOTH_SAND = mat("Int Cloth Sand", "B0966C", 0.95)
PERF = mat("Int Perforated", "D6D1C7", 0.6)               # acoustic sheet: small holes drawn by the shader
GREY = mat("Int Panel Grey", "8D9094", 0.5)
FLOOR = mat("Int Floor", "8F8B84", 0.45)                  # pale poured resin floor
PLASTIC = mat("Int Plastic", "24272D", 0.5)               # dark plastic, plain rubber, cable
BRUSHED = mat("Int Brushed", "A9AFB6", 0.32, 0.9)         # brushed steel / aluminium
COPPER = mat("Int Copper", "B4693C", 0.35, 0.9)
RAIL = mat("Int Handrail", "D9A421", 0.45)                # yellow, only for things you hold
CABLE_BLUE = mat("Int Cable Blue", "2D5F8C", 0.55); CABLE_RED = mat("Int Cable Red", "A03A2C", 0.55)
CLEAR = mat("Int Clear", "BFD6DE", 0.05, 0.0, alpha=0.25) # see-through cover
WATER = mat("Int Water", "123A55", 0.1, 0.0, emit="2E8FD6", strength=0.6)
DISPLAY = mat("Int Display", "05090C", 0.12)              # a screen's black glass
D_CYAN = mat("Int Display Cyan", "000000", 0.4, emit="49C6DC", strength=1.6); D_GREEN = mat("Int Display Green", "000000", 0.4, emit="6CCB7A", strength=1.4)
D_AMBER = mat("Int Display Amber", "000000", 0.4, emit="F0AE48", strength=1.6); D_WHITE = mat("Int Display White", "000000", 0.4, emit="D9E6EA", strength=1.4)
D_DIM = mat("Int Display Dim", "000000", 0.4, emit="1B4650", strength=1.0)
COOL = mat("Int Light Cool", "000000", 0.4, emit="E4F1FF", strength=8)

# ------------------------------------------------------------------ frames
def wall(f, loc, facing):
    """A wall frame at loc (in frame f), looking along facing (a unit vector in f)."""
    n = Vector(facing).normalized(); up = Vector((0, 0, 1)); right = up.cross(n)
    return f @ Matrix.Translation(loc) @ Matrix((right, up, n)).transposed().to_4x4()

def side_wall(f, w, side, v):
    """The wall frame on a vaulted module's side wall (side -1 or 1) at v along it, floor level, on the wall's face."""
    return wall(f, (side * w, v, 0), (-side, 0, 0))

def end_face(f, L, which):
    """The wall frame on an end wall's inner face: which 0 (v = 0) or 1 (v = L)."""
    return wall(f, (0, 0.0 if which == 0 else L, 0), (0, 1 if which == 0 else -1, 0))

def round_wall(objects, angle, R=None, every=0.16):
    """Wrap things built flat in Matrix.Identity(4) (x right, y up, z into the room) onto a drum of radius R round the
    hub's axis; x = 0 lands at `angle`. Long pieces are cut into short lengths first so that they really curve."""
    R = R or HUB_R_IN; bpy.context.view_layer.update()
    for o in objects:
        bm = bmesh.new(); bm.from_mesh(o.data); bm.transform(o.matrix_world); xs = [v.co.x for v in bm.verts]
        n = int((max(xs) - min(xs)) / every)
        for k in range(1, n + 1):
            bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), plane_co=(min(xs) + (max(xs) - min(xs)) * k / (n + 1), 0, 0), plane_no=(1, 0, 0))
        for v in bm.verts:
            a = angle - v.co.x / R; r = R - v.co.z; v.co = Vector((r * math.cos(a), r * math.sin(a), v.co.y))
        bm.to_mesh(o.data); bm.free(); o.matrix_world = Matrix.Identity(4)
    return objects

# ------------------------------------------------------------------ surfaces
def quilt(W, x, y, w, h, nx, ny, material=None, depth=0.045, border=0.014, name="Quilted panel"):
    """A padded panel, stitched into nx by ny pillows, on a thin backing. (x, y) is its middle."""
    material = material or QUILT; s = 5; bm = bmesh.new(); g = []
    for j in range(ny * s + 1):
        row = []
        for i in range(nx * s + 1):
            a, b = i / s, j / s; p = (abs(math.sin(math.pi * a)) * abs(math.sin(math.pi * b))) ** 0.42
            row.append(bm.verts.new((x - w / 2 + border + (w - 2 * border) * i / (nx * s), y - h / 2 + border + (h - 2 * border) * j / (ny * s), 0.012 + (depth - 0.012) * p)))
        g.append(row)
    for j in range(ny * s):
        for i in range(nx * s): bm.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i]))
    out = [mesh_obj(bm, name, [material])]; out[0].matrix_world = W
    out.append(fbox(name + " back", material, (w, h, 0.014), W, (x, y, 0.007), bevel=0.004))
    return out

def fasteners(W, x, y, w, h, z, inset=0.045, middle=False, r=0.011):
    """Quarter-turn fasteners in the corners of a panel (and half way along, with middle)."""
    out = []; us = [-1, 1] + ([0] if middle else [])
    for a in us:
        for b in (-1, 1):
            c = (x + a * (w / 2 - inset), y + b * (h / 2 - inset), z)
            out.append(fcyl("Fastener", BRUSHED, W, r, 0.006, c, "z", 10)); out.append(fbox("Fastener slot", PLASTIC, (r * 1.5, 0.0028, 0.002), W, (c[0], c[1], z + 0.0035), rot=(0, 0, 0.6 * a + 0.3 * b), bevel=0.0001))
    return out

def plate(W, x, y, w, h, material=None, depth=0.03, z=0.0, bolts=True, tray=False, name="Panel"):
    """A pressed panel with a rolled edge; tray=True presses a shallow field into the middle of it."""
    material = material or PANEL; out = [fbox(name, material, (w, h, depth), W, (x, y, z + depth / 2), bevel=min(0.012, depth * 0.45))]
    if tray:
        m = 0.075; bm = bmesh.new(); rows = []
        for ins, d in ((0, 0.0), (0.012, 0.007), (0.024, 0.009)):
            a, b = w / 2 - m - ins, h / 2 - m - ins; rows.append([bm.verts.new((x + p * a, y + q * b, z + depth + d)) for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        for lo, hi in zip(rows, rows[1:]):
            for k in range(4): bm.faces.new((lo[k], lo[(k + 1) % 4], hi[(k + 1) % 4], hi[k]))
        bm.faces.new(rows[-1]); o = mesh_obj(bm, name + " field", [material]); o.matrix_world = W; out.append(o)
    if bolts: out += fasteners(W, x, y, w, h, z + depth + 0.002, middle=w > 1.1)
    return out

def louvre(W, x, y, w, h, n=6, material=None, z=0.0, name="Vent"):
    """An air grille: a frame, a dark inside and slanted blades."""
    material = material or GREY; t = 0.022; out = [fbox(name + " inside", PLASTIC, (w - t, h - t, 0.006), W, (x, y, z + 0.003), bevel=0.0001)]
    for a, b, c, d in ((0, 1, w, t), (0, -1, w, t), (1, 0, t, h), (-1, 0, t, h)): out.append(fbox(name + " frame", material, (c, d, 0.028), W, (x + a * (w - t) / 2, y + b * (h - t) / 2, z + 0.014), bevel=0.005))
    for k in range(n): out.append(fbox(name + " blade", material, (w - 2 * t, (h - 2 * t) / n * 0.95, 0.004), W, (x, y - h / 2 + t + (h - 2 * t) * (k + 0.5) / n, z + 0.014), rot=(-0.7, 0, 0), bevel=0.0001))
    return out

def isogrid(W, x, y, w, h, cell=0.16, material=None, z=0.0, depth=0.022, name="Isogrid"):
    """Machined aluminium with a triangular net of ribs, as on spacecraft walls."""
    material = material or BRUSHED; out = [fbox(name, material, (w, h, 0.008), W, (x, y, z + 0.004), bevel=0.002)]; row = cell * 0.866
    for a, b, c, d in ((0, 1, w, 0.02), (0, -1, w, 0.02), (1, 0, 0.02, h), (-1, 0, 0.02, h)): out.append(fbox(name + " edge", material, (c, d, depth + 0.004), W, (x + a * (w - 0.02) / 2, y + b * (h - 0.02) / 2, z + depth / 2), bevel=0.004))
    def rib(p, q):      # clip to the panel, then lay a bar
        t0, t1 = 0.0, 1.0; d = q - p
        for k, lim in ((0, w / 2 - 0.01), (1, h / 2 - 0.01)):
            for s in (-1, 1):
                den = s * d[k]; num = lim - s * p[k]
                if abs(den) < 1e-9:
                    if num < 0: return
                elif den > 0: t1 = min(t1, num / den)
                else: t0 = max(t0, num / den)
        if t1 - t0 < 1e-3: return
        a, b = p + d * t0, p + d * t1; m = (a + b) / 2; e = b - a
        out.append(fbox(name + " rib", material, (e.length, 0.007, depth), W, (x + m.x, y + m.y, z + depth / 2), rot=(0, 0, math.atan2(e.y, e.x)), bevel=0.0001))
    n = int(h / row / 2) + 1
    for k in range(-n, n + 1): rib(Vector((-w, k * row)), Vector((w, k * row)))
    m_ = int((w + h) / cell / 2) + 2
    for s in (-1, 1):
        for k in range(-m_, m_ + 1): c = k * cell; t = h; rib(Vector((c - s * t * 0.57735, -t)), Vector((c + s * t * 0.57735, t)))
    return out

def slats(W, x, y, w, h, n=None, material=None, z=0.0, depth=0.028, gap=0.35, name="Slat"):
    """Upright timber battens over a dark felt backing."""
    n = n or max(3, round(w / 0.062)); p = w / n; out = [fbox(name + " felt", CLOTH_SLATE, (w, h, 0.012), W, (x, y, z + 0.006), bevel=0.002)]
    for k in range(n): out.append(fbox(name, material or SLAT, (p * (1 - gap), h, depth), W, (x - w / 2 + (k + 0.5) * p, y, z + 0.012 + depth / 2), bevel=0.005))
    return out

# ------------------------------------------------------------------ fittings
def label(W, body, x, y, z, size, material=None, align="CENTER", fit=None):
    """Flat printed lettering on a wall frame (thin and light: use it freely for placards)."""
    c = bpy.data.curves.new("Label", "FONT"); c.body = body; c.size = size; c.extrude = 0.0006; c.resolution_u = 3; c.align_x = align; c.align_y = "CENTER"
    t = bpy.data.objects.new("Label", c); scene.collection.objects.link(t); bpy.context.view_layer.update()
    if fit and t.dimensions.x > fit: c.size *= fit / t.dimensions.x; bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(t, do_unlink=True)
    bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me); bm.normal_update()
    bmesh.ops.delete(bm, geom=[q for q in bm.faces if q.normal.z < 0.5], context="FACES")      # only the front is ever seen
    o = mesh_obj(bm, "Label", [material or PLASTIC]); o.matrix_world = W @ Matrix.Translation((x, y, z)); return o

def placard(W, x, y, body, w=0.22, h=0.05, z=0.0, plate_=None, ink=None, size=None):
    return [fbox("Placard", plate_ or GREY, (w, h, 0.004), W, (x, y, z + 0.002), bevel=0.001), label(W, body, x, y, z + 0.0045, size or h * 0.55, ink or PLASTIC, fit=w * 0.86)]

def handrail(W, x0, y0, x1, y1, out_=0.07, r=0.0135, material=None):
    """A grab rail between two feet, each with its base plate and screws."""
    a, b = Vector((x0, y0, 0)), Vector((x1, y1, 0)); m = material or RAIL; o_ = Vector((0, 0, out_)); res = [pipe("Handrail", m, W, [a, a + o_, b + o_, b], r, 10)]
    for p in (a, b): res += [fbox("Handrail foot", BRUSHED, (0.05, 0.05, 0.012), W, (p.x, p.y, 0.006), bevel=0.004), fcyl("Handrail boss", BRUSHED, W, r * 1.5, 0.02, (p.x, p.y, 0.018), "z", 14)]
    return res

def latch(W, x, y, z=0.0, material=None):
    """A flush paddle latch."""
    return [fbox("Latch cup", PLASTIC, (0.11, 0.06, 0.006), W, (x, y, z + 0.003), bevel=0.002), fbox("Latch", material or BRUSHED, (0.085, 0.032, 0.012), W, (x, y + 0.004, z + 0.012), rot=(0.18, 0, 0), bevel=0.004)]

def hatch(W, x, y, w, h, title=None, material=None, z=0.0, hinge=-1):
    """An access door: seal, door leaf with a pressed field, two hinges, a latch and a placard."""
    out = [fbox("Hatch seal", PLASTIC, (w + 0.02, h + 0.02, 0.012), W, (x, y, z + 0.006), bevel=0.004)] + plate(W, x, y, w, h, material, 0.026, z + 0.008, bolts=False, tray=min(w, h) > 0.3, name="Hatch")
    for s in (-1, 1): out.append(fcyl("Hatch hinge", BRUSHED, W, 0.011, 0.07, (x + hinge * (w / 2 + 0.004), y + s * h * 0.32, z + 0.03), "y", 12))
    out += latch(W, x - hinge * (w / 2 - 0.085), y, z + 0.034 + (0.009 if min(w, h) > 0.3 else 0))
    if title: out += placard(W, x + hinge * (w / 2 - min(0.13, w * 0.3)), y + h / 2 - 0.045, title, min(0.2, w * 0.5), 0.04, z + 0.034)
    return out

def stow_bag(W, x, y, w, h, d, material=None, strap=None, tag=None, z=0.0):
    """A soft cargo bag: bulging cloth, two straps with buckles, a carry loop and a tag."""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=5, use_grid_fill=True)
    for v in bm.verts:
        p = v.co * 2; q = Vector((abs(p.x), abs(p.y), abs(p.z)))
        k = lambda a, b: 0.86 + 0.14 * (1 - a ** 4) ** 0.5 * (1 - b ** 4) ** 0.5 if a < 1 and b < 1 else 0.86
        v.co = Vector((p.x * w / 2 * k(q.y, q.z), p.y * h / 2 * k(q.x, q.z), p.z * d / 2 * k(q.x, q.y)))
    o = mesh_obj(bm, "Bag", [material or CLOTH_SAND]); o.matrix_world = W @ Matrix.Translation((x, y, z + d / 2)); out = [o]; s = strap or CLOTH_SLATE
    for a in (-0.27, 0.27):
        out.append(fbox("Bag strap", s, (0.035, h * 1.01, d * 1.01), W, (x + a * w, y, z + d / 2), bevel=0.02)); out.append(fbox("Bag buckle", PLASTIC, (0.05, 0.035, 0.012), W, (x + a * w, y + h * 0.12, z + d * 1.0 + 0.008), bevel=0.004))
    out.append(pipe("Bag loop", s, W, [(x - 0.07, y + h * 0.40, z + d * 0.92), (x - 0.06, y + h * 0.42, z + d + 0.05), (x + 0.06, y + h * 0.42, z + d + 0.05), (x + 0.07, y + h * 0.40, z + d * 0.92)], 0.008, 6))
    if tag: out += placard(W, x, y - h * 0.18, tag, min(0.16, w * 0.4), 0.05, z + d * 0.985, PANEL)
    return out

def gauge(W, x, y, r=0.06, z=0.0, value=0.6, title=None):
    """A round dial with a rim, ticks and a needle."""
    out = [fcyl("Gauge", BRUSHED, W, r, 0.035, (x, y, z + 0.0175), "z", 28, None, 0.005), fcyl("Gauge face", PANEL, W, r * 0.84, 0.004, (x, y, z + 0.036), "z", 28)]
    for k in range(9):
        a = math.radians(225 - 270 * k / 8); out.append(fbox("Gauge tick", CABLE_RED if k > 6 else PLASTIC, (r * 0.16, r * 0.035, 0.001), W, (x + math.cos(a) * r * 0.68, y + math.sin(a) * r * 0.68, z + 0.0387), rot=(0, 0, a), bevel=0.0001))
    a = math.radians(225 - 270 * value); out.append(fbox("Gauge needle", PLASTIC, (r * 0.62, r * 0.05, 0.002), W, (x + math.cos(a) * r * 0.24, y + math.sin(a) * r * 0.24, z + 0.040), rot=(0, 0, a), bevel=0.0001)); out.append(fcyl("Gauge hub", PLASTIC, W, r * 0.10, 0.006, (x, y, z + 0.041), "z", 12))
    if title: out += placard(W, x, y - r - 0.03, title, r * 2, 0.032, z)
    return out

def valve(W, x, y, r=0.055, z=0.05, material=None):
    """A hand wheel on its stem."""
    m = material or CABLE_RED; out = [fcyl("Valve stem", BRUSHED, W, r * 0.16, z + 0.01, (x, y, z / 2), "z", 12), fring("Valve wheel", m, W, r, r * 0.15, (x, y, z), "z", 24, 8), fcyl("Valve hub", m, W, r * 0.26, 0.016, (x, y, z), "z", 14)]
    for k in range(5): a = 2 * math.pi * k / 5; out.append(fbox("Valve spoke", m, (r, r * 0.17, r * 0.12), W, (x + math.cos(a) * r / 2, y + math.sin(a) * r / 2, z), rot=(0, 0, a), bevel=0.0001))
    return out

def bottle(F, x, y, z, r=0.11, h=0.75, material=None, band=None, title=None):
    """A gas cylinder standing up in a z-up frame F (not a wall frame): foot ring, rounded shoulder, collar, valve."""
    prof = [(0, 0), (r * 0.86, 0), (r, r * 0.18), (r, h - r * 0.95), (r * 0.93, h - r * 0.62), (r * 0.70, h - r * 0.28), (r * 0.36, h - r * 0.08), (r * 0.30, h), (0, h)]
    out = [turn(F, "Gas bottle", material or PANEL, prof, (x, y, z), 26)]
    if band: out.append(turn(F, "Gas band", band, [(r * 1.004, h * 0.62), (r * 1.004, h * 0.72)], (x, y, z), 26))
    out += [fcyl("Gas valve", COPPER, F, r * 0.2, 0.06, (x, y, z + h + 0.03), "z", 12), fcyl("Gas knob", CABLE_RED, F, r * 0.3, 0.022, (x, y, z + h + 0.07), "z", 14, None, 0.004)]
    return out

def turn(F, name, material, profile, loc=(0, 0, 0), seg=28):
    """A lathe: spin (radius, height) points round z in frame F, at loc."""
    bm = bmesh.new(); rows = [[bm.verts.new((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)] if r > 1e-6 else [bm.verts.new((0, 0, z))] for r, z in profile]
    for a, b in zip(rows, rows[1:]):
        for i in range(seg):
            q = [a[i % len(a)], a[(i + 1) % len(a)], b[(i + 1) % len(b)], b[i % len(b)]]; q = [v for k, v in enumerate(q) if v not in q[:k]]
            if len(q) > 2: bm.faces.new(q)
    o = mesh_obj(bm, name, [material]); o.matrix_world = F @ Matrix.Translation(loc); return o

def extinguisher(W, x, y, z=0.0):
    """A fire extinguisher on its bracket, (x, y) = its middle."""
    F = W @ Matrix.Translation((x, y - 0.22, z + 0.09)) @ Matrix.Rotation(-math.pi / 2, 4, "X"); r = 0.062
    out = [turn(F, "Extinguisher", RED, [(0, 0), (r * 0.9, 0), (r, 0.012), (r, 0.33), (r * 0.8, 0.37), (r * 0.35, 0.395), (r * 0.32, 0.42), (0, 0.42)], (0, 0, 0), 24), fcyl("Extinguisher band", PANEL, F, r + 0.001, 0.09, (0, 0, 0.2), "z", 24), fcyl("Extinguisher head", BRUSHED, F, 0.02, 0.05, (0, 0, 0.43), "z", 12)]
    out += [fbox("Extinguisher lever", PLASTIC, (0.022, 0.12, 0.012), F, (0, -0.03, 0.465), rot=(0.25, 0, 0), bevel=0.004), pipe("Extinguisher hose", PLASTIC, F, [(0, 0, 0.44), (0.09, 0, 0.44), (0.095, 0, 0.2), (0.07, 0, 0.1)], 0.009, 8)]
    for k in (0.08, 0.3): out.append(fring("Extinguisher clamp", BRUSHED, F, r + 0.003, 0.005, (0, 0, k), "z", 24, 6))
    out.append(fbox("Extinguisher back", PLASTIC, (0.08, 0.36, 0.03), W, (x, y, z + 0.015), bevel=0.006)); return out

def cables(F, pts, colours=None, gap=0.026, r=0.010, across=(0, 0, 1), clamp=0.7, name="Cable"):
    """A flat run of cables side by side along pts, tied down every `clamp` metres."""
    colours = colours or (PLASTIC, CABLE_BLUE, PLASTIC, CABLE_RED); n = len(colours); d = Vector(across); pts = [Vector(p) for p in pts]; out = []
    for k, m in enumerate(colours): out.append(pipe(name, m, F, [p + d * gap * (k - (n - 1) / 2) for p in pts], r, 7))
    for a, b in zip(pts, pts[1:]):
        t = (b - a); q = int(t.length / clamp); e = t.normalized(); s = Vector([abs(e[i]) * 0.022 + abs(d[i]) * (n * gap + 0.012) + (0 if abs(e[i]) + abs(d[i]) > 0.1 else 2 * r + 0.012) for i in range(3)])
        for i in range(q): out.append(fbox(name + " clamp", GREY, tuple(s), F, tuple(a + t * (i + 0.5) / q), bevel=0.003))
    return out

def display(W, x, y, w, h, title="", kind="graph", z=0.0, seed=1, frame=None, tilt=0.0):
    """A working screen: slim frame, black glass, header, and a page of `kind`: graph, bars, rings, list or map."""
    rd = random.Random(seed); V = W @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(tilt, 4, "X"); d = 0.028; t = d + 0.0022
    out = [fbox("Display frame", frame or PLASTIC, (w, h, d), V, (0, 0, d / 2), bevel=0.008), fbox("Display glass", DISPLAY, (w - 0.022, h - 0.022, 0.003), V, (0, 0, d + 0.0005), bevel=0.0005)]
    a, b = w / 2 - 0.035, h / 2 - 0.035; u = min(w, h)
    def bar(m, cx, cy, sx, sy): out.append(fbox("Display mark", m, (sx, sy, 0.0008), V, (cx, cy, t), bevel=0.0001))
    if title: out.append(label(V, title, -a, b - u * 0.03, t, u * 0.085, D_WHITE, "LEFT"))
    bar(D_CYAN, 0, b - u * 0.095, 2 * a, u * 0.006); out.append(label(V, "%02d:%02d" % (rd.randint(6, 21), rd.randint(0, 59)), a, b - u * 0.03, t, u * 0.06, D_CYAN, "RIGHT")); top = b - u * 0.15; H = top + b
    if kind == "graph":
        for k in range(5): bar(D_DIM, 0, -b + H * k / 4, 2 * a, u * 0.003)
        for m, base in ((D_CYAN, 0.62), (D_AMBER, 0.3)):
            n = 14; ys = []; q = base
            for k in range(n + 1): q = min(0.95, max(0.06, q + rd.uniform(-0.12, 0.12))); ys.append(q)
            for k in range(n):
                p0, p1 = Vector((-a + 2 * a * k / n, -b + H * ys[k])), Vector((-a + 2 * a * (k + 1) / n, -b + H * ys[k + 1])); e = p1 - p0
                out.append(fbox("Display mark", m, (e.length + u * 0.008, u * 0.013, 0.0008), V, ((p0.x + p1.x) / 2, (p0.y + p1.y) / 2, t), rot=(0, 0, math.atan2(e.y, e.x)), bevel=0.0001))
    elif kind == "bars":
        n = max(5, int(w / u * 6))
        for k in range(n):
            q = rd.uniform(0.35, 0.95); bw = 2 * a / n
            for j in range(12): bar((D_AMBER if q < 0.42 else D_CYAN) if j / 12 < q else D_DIM, -a + bw * (k + 0.5), -b + H * (j + 0.5) / 12, bw * 0.62, H / 12 * 0.62)
    elif kind == "rings":
        n = max(1, round(2 * a / H)); R = min(H * 0.42, a / n * 0.86)
        for k in range(n):
            cx, cy, q = -a + 2 * a * (k + 0.5) / n, -b + H * 0.5, rd.uniform(0.55, 0.95)
            for j in range(32):
                an = math.pi / 2 - 2 * math.pi * j / 32; out.append(fbox("Display mark", (D_CYAN if k % 3 else D_GREEN) if j / 32 < q else D_DIM, (R * 0.16, R * 0.11, 0.0008), V, (cx + math.cos(an) * R, cy + math.sin(an) * R, t), rot=(0, 0, an), bevel=0.0001))
            out.append(label(V, "%d%%" % (q * 100), cx, cy, t, R * 0.5, D_WHITE))
    elif kind == "list":
        n = max(4, int(H / u * 9))
        for k in range(n):
            cy = -b + H * (n - 0.5 - k) / n; bar(D_GREEN if rd.random() > 0.2 else D_AMBER, -a + u * 0.02, cy, u * 0.03, u * 0.03); bar(D_WHITE if k % 3 == 0 else D_CYAN, -a + u * 0.06 + a * rd.uniform(0.35, 0.6) / 2, cy, a * rd.uniform(0.4, 0.62), u * 0.016); bar(D_DIM, a * 0.62, cy, a * 0.6, u * 0.016)
    elif kind == "map":      # contour lines round a crater, and a route
        for c in range(6):
            r = H * (0.10 + 0.075 * c); n = 34; pr = [Vector((math.cos(2 * math.pi * k / n) * r * (1.35 + 0.18 * math.sin(3 * 2 * math.pi * k / n + c * 0.5)), -b + H * 0.5 + math.sin(2 * math.pi * k / n) * r * (1 + 0.12 * math.cos(2 * 2 * math.pi * k / n + c)))) for k in range(n)]
            for k in range(n):
                e = pr[(k + 1) % n] - pr[k]; m = (pr[k] + pr[(k + 1) % n]) / 2
                if abs(m.x) < a and -b < m.y < top: out.append(fbox("Display mark", D_CYAN if c % 3 == 0 else D_DIM, (e.length * 1.04, u * 0.006, 0.0008), V, (m.x, m.y, t), rot=(0, 0, math.atan2(e.y, e.x)), bevel=0.0001))
        for k in range(9): bar(D_AMBER, -a * 0.7 + a * 0.13 * k, -b + H * (0.25 + 0.055 * k + 0.05 * math.sin(k)), u * 0.02, u * 0.012)
    return out

def strip_light(F, a, b, w=0.07, material=None, up=(0, 0, 1), housing=None):
    """A lit strip in an aluminium channel with end caps, from a to b in F; `up` points away from the lit face."""
    a, b, up = Vector(a), Vector(b), Vector(up); t = (b - a).normalized(); s = t.cross(up).normalized(); up = s.cross(t).normalized(); L_ = (b - a).length
    V = F @ Matrix.Translation((a + b) / 2) @ Matrix((t, s, up)).transposed().to_4x4()
    out = [fbox("Strip lamp", material or WARM, (L_ - 0.05, w * 0.62, 0.012), V, (0, 0, -0.012), bevel=0.004)]
    for k in (-1, 1): out += [fbox("Strip housing", housing or GREY, (L_, w * 0.19, 0.04), V, (0, k * w * 0.405, 0.0), bevel=0.005), fbox("Strip cap", PLASTIC, (0.016, w * 1.04, 0.044), V, (k * L_ / 2, 0, 0.0), bevel=0.004)]
    out.append(fbox("Strip back", housing or GREY, (L_, w, 0.014), V, (0, 0, 0.014), bevel=0.004)); return out

def rib_arch(f, v, w, spring, apex, material=None, depth=0.10, width=0.15, holes=True, name="Rib"):
    """A structural rib round a vault: an I-section (two flanges and a web) on bolted feet, with lightening holes."""
    m = material or METAL; prof = arch(w - 0.002, spring, apex - 0.002, steps=30)
    pts = [Vector((w - 0.002, v, 0.0)), Vector((w - 0.002, v, spring))] + [Vector((u, v, z)) for u, z in prof[1:-1]] + [Vector((-w + 0.002, v, spring)), Vector((-w + 0.002, v, 0.0))]; path = []
    for i, p in enumerate(pts):
        a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]; t = (b - a).normalized(); side = Vector((0, 1, 0)); path.append((p, side, t.cross(side).normalized()))
    h, d, e = width / 2, depth, 0.012
    out = [sweep(name, m, f, [(-h, 0), (h, 0), (h, e), (e, e * 1.6), (e, d - e * 1.6), (h * 0.72, d - e), (h * 0.72, d), (-h * 0.72, d), (-h * 0.72, d - e), (-e, d - e * 1.6), (-e, e * 1.6), (-h, e)], path)]
    for s in (-1, 1):
        out.append(fbox(name + " foot", m, (d + 0.03, width + 0.05, 0.022), f, (s * (w - d / 2 - 0.004), v, 0.011), bevel=0.005))
        for q in (-1, 1): out.append(fcyl(name + " bolt", BRUSHED, f, 0.012, 0.014, (s * (w - d - 0.004), v + q * (h + 0.006), 0.028), "z", 6))
        if holes:
            for k in range(int((spring - 0.5) / 0.3)): out.append(fcyl(name + " hole", PLASTIC, f, d * 0.23, 2 * e + 0.004, (s * (w - d / 2), v, 0.42 + k * 0.3), "y", 14))
    return out

def crate_case(F, x, y, z, w=0.6, d=0.4, h=0.32, material=None, title="", yaw=0.0):
    """A hard equipment case standing on z in a z-up frame F, front towards -y: ribbed shell, seam, latches, handle, corners."""
    V = F @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, "Z"); m = material or GREY
    out = [fbox("Case body", m, (w, d, h * 0.6), V, (0, 0, h * 0.30), bevel=0.02), fbox("Case lid", m, (w, d, h * 0.38), V, (0, 0, h * 0.81), bevel=0.02), fbox("Case seam", PLASTIC, (w - 0.012, d - 0.012, h * 0.04), V, (0, 0, h * 0.61), bevel=0.0001)]
    for k in (-0.34, 0.34): out += [fbox("Case rib", m, (0.045, d + 0.012, h * 0.96), V, (k * w, 0, h * 0.5), bevel=0.008), fbox("Case latch", BRUSHED, (0.045, 0.014, 0.07), V, (k * w * 0.55, -d / 2 - 0.006, h * 0.62), bevel=0.004)]
    for a in (-1, 1):
        for b in (-1, 1):
            for c in (0.045, h - 0.045): out.append(fbox("Case corner", PLASTIC, (0.05, 0.05, 0.05), V, (a * (w / 2 - 0.018), b * (d / 2 - 0.018), c), bevel=0.012))
    out.append(pipe("Case handle", PLASTIC, V, [(-0.07, -d / 2, h * 0.36), (-0.07, -d / 2 - 0.035, h * 0.36), (0.07, -d / 2 - 0.035, h * 0.36), (0.07, -d / 2, h * 0.36)], 0.009, 8))
    if title: Wf = wall(V, (0, -d / 2 - 0.0005, 0), (0, -1, 0)); out += placard(Wf, 0, h * 0.19, title, min(0.2, w * 0.4), 0.045, 0.0, PANEL)
    return out
