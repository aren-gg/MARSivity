"""
The resources room: lining, floor, ceiling and wall fittings. The furniture (water plant, reserve tanks, seed shop, berth,
desk, racks) is made in ../garden_assets.py and stands in front of these walls.

One datum runs round the room: a kick plate, hard panels up to 1.02 m, a teal cable duct at 1.08, quilted panels up to 2.33,
and a ledge at 2.40 whose hidden lamps wash the vault. Side walls are mostly behind furniture and stay simple; the two end
walls carry the detail. South is u > 0, the far window is v = 0, the hub door v = L.
"""
KICK, HARD, RAIL_Z, SOFT0, SOFT1, LEDGE = 0.11, 1.03, 1.08, 1.135, 2.335, 2.40


def floor_deck(f, w, L):
    fbox("Deck base", RUBBER, (2 * w, L, 0.04), f, (0, L / 2, -0.052))
    vs = [0.0] + bays(L)[1:-1] + [L]; us = [-3.70, -2.45, -1.20, 0.0, 1.20, 2.45, 3.70]
    for a, b in zip(vs, vs[1:]):
        for c, d in zip(us, us[1:]):      # the walkway down the middle is paler, laid in shorter boards with ribbed grip strips
            walk = abs(c + d) < 2; n = 2 if walk else 1
            for q in range(n):
                y0, y1 = a + (b - a) * q / n, a + (b - a) * (q + 1) / n; fbox("Floor panel", HULL2 if walk else FLOOR, (d - c - 0.007, y1 - y0 - 0.007, 0.03), f, ((c + d) / 2, (y0 + y1) / 2, -0.015), bevel=0.0035)
                if walk:
                    for g in range(4): fbox("Floor grip", GREY, (0.86, 0.008, 0.002), f, ((c + d) / 2, (y0 + y1) / 2 + (g - 2) * 0.026, 0.0004))
                    for i in (-1, 1):
                        for j in (-1, 1): fcyl("Floor screw", BRUSHED, f, 0.008, 0.002, ((c + d) / 2 + i * 0.54, (y0 + y1) / 2 + j * ((y1 - y0) / 2 - 0.05), 0.0004), "z", 6)
    # Every other panel over the pipe trench lifts: flush pull rings and screws.
    for k, (a, b) in enumerate(zip(vs, vs[1:])):
        for u in ((-1.82,) if k % 2 else (1.82,)):
            for s in (-1, 1): fcyl("Floor ring cup", PLASTIC, f, 0.030, 0.002, (u, (a + b) / 2 + s * ((b - a) / 2 - 0.10), 0.0005), "z", 14); fbox("Floor ring", BRUSHED, (0.034, 0.008, 0.002), f, (u, (a + b) / 2 + s * ((b - a) / 2 - 0.10), 0.0022))
            for p in (-1, 1):
                for s in (-1, 1): fcyl("Floor screw", BRUSHED, f, 0.009, 0.002, (u + p * 0.56, (a + b) / 2 + s * ((b - a) / 2 - 0.06), 0.0004), "z", 6)
    for side in (-1, 1):      # a drained gutter along each wall
        fbox("Gutter lip", BRUSHED, (0.012, L, 0.028), f, (side * 3.708, L / 2, -0.014))
        for k in range(int(L / 0.125)): fbox("Gutter bar", METAL, (0.25, 0.022, 0.018), f, (side * 3.845, 0.06 + k * 0.125, -0.012))
        fbox("Lane line", I_TEAL, (0.030, L - 1.9, 0.004), f, (side * 1.10, (L + 0.7) / 2, 0.0002))
    # In front of the water plant: a drain slot, and a marked place to stand.
    fbox("Drain", METAL, (0.09, 2.3, 0.004), f, (2.36, 3.5, 0.0002))
    for k in range(38): fbox("Drain slot", RUBBER, (0.060, 0.026, 0.002), f, (2.36, 2.40 + k * 0.0595, 0.0020))
    for u in (1.42, 2.22):
        for v in (2.42, 4.58):
            s, t = (1 if u < 2 else -1), (1 if v < 3 else -1); fbox("Floor mark", I_TEAL, (0.22, 0.030, 0.004), f, (u + s * 0.11, v, 0.0002)); fbox("Floor mark", I_TEAL, (0.030, 0.19, 0.004), f, (u, v + t * 0.11, 0.0002))
    G = f @ Matrix.Translation((1.66, 3.5, 0)) @ Matrix(((0, 1, 0, 0), (-1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))); label(G, "FILL YOUR FLASK HERE", 0, 0, 0.0015, 0.085, I_TEAL)


def padding(W, x, y, w, h, nx, ny, material=None, depth=0.048):
    """A quilted panel whose pillows roll softly into the seams (the kit's quilt creases when its pillows are this big)."""
    ts = (0.0, 0.10, 0.33, 0.67, 0.90, 1.0); hs = (0.0, 0.50, 0.93, 0.93, 0.50, 0.0); bm = bmesh.new(); g = []
    us = [(i + t, k) for i in range(nx) for t, k in zip(ts[:-1], hs)] + [(nx, 0.0)]; vs = [(j + t, k) for j in range(ny) for t, k in zip(ts[:-1], hs)] + [(ny, 0.0)]
    for b, kb in vs: g.append([bm.verts.new((x - w / 2 + 0.012 + (w - 0.024) * a / nx, y - h / 2 + 0.012 + (h - 0.024) * b / ny, 0.014 + (depth - 0.014) * ka * kb)) for a, ka in us])
    for p, q in zip(g, g[1:]):
        for i in range(len(p) - 1): bm.faces.new((p[i], p[i + 1], q[i + 1], q[i]))
    o = mesh_obj(bm, "Quilted panel", [material or QUILT]); o.matrix_world = W; fbox("Quilt back", material or QUILT, (w, h, 0.012), W, (x, y, 0.010))


def slim(first):
    """Drops what can never be seen from the parts made since `first`: hair-thin bevels, and the backs and sides of flat print."""
    for o in list(current.objects):
        if o in first or o.type != "MESH": continue
        flat = o.name.startswith(("Label", "Display mark", "Fastener slot", "Floor grip", "Notice line", "Drain slot")); thin = o.name.startswith(("Isogrid rib", "Vent blade", "Return grille blade", "Placard", "Vent inside", "Gauge", "Notice", "Strip back", "Strip cap"))
        if not flat and not thin: continue
        bm = bmesh.new(); bm.from_mesh(o.data)
        if not o.name.startswith("Label"): bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0045 if o.name.startswith("Strip") else 0.0016 if o.name.startswith("Placard") else 0.0004)
        if flat: bm.normal_update(); bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < 0.9], context="FACES")
        bm.to_mesh(o.data); bm.free()


def bay_lining(W, x0, x1, low="plate", high=(4, 3), soft=None):
    """One wall bay between two ribs, from x0 to x1 of the wall frame."""
    m, d = (x0 + x1) / 2, x1 - x0; H = HARD - KICK - 0.03; y = KICK + 0.02 + H / 2
    fbox("Wall felt", CLOTH_SLATE, (d, SOFT1, 0.010), W, (m, SOFT1 / 2 + 0.005, 0.006)); fbox("Kick", GREY, (d, KICK, 0.030), W, (m, KICK / 2, 0.018), bevel=0.0)
    if low == "plate": plate(W, m, y, d - 0.012, H, depth=0.028, z=0.012, tray=True)
    elif low == "two":
        for s in (-1, 1): plate(W, m + s * d / 4, y, d / 2 - 0.012, H, depth=0.028, z=0.012, tray=True)
    elif low == "iso": isogrid(W, m, y, d - 0.012, H, cell=0.24, z=0.012)
    fbox("Cable duct", I_TEAL, (d, 0.062, 0.050), W, (m, RAIL_Z, 0.032), bevel=0.008)
    if high: padding(W, m, (SOFT0 + SOFT1) / 2, d - 0.012, SOFT1 - SOFT0, high[0], high[1], soft)


def ledge(W, x0, x1):
    """The cove: a folded ledge with a lamp lying behind its lip."""
    m, d = (x0 + x1) / 2, x1 - x0
    fbox("Cove ledge", PANEL, (d, 0.022, 0.150), W, (m, LEDGE - 0.030, 0.078), bevel=0.006); fbox("Cove lip", PANEL, (d, 0.062, 0.014), W, (m, LEDGE - 0.008, 0.150), bevel=0.005)
    fbox("Cove light", WARM, (d - 0.10, 0.010, 0.030), W, (m, LEDGE - 0.010, 0.085))


def ceiling(f, w, L, spring, apex):
    vs = bays(L)
    for k, (a, b) in enumerate(zip(vs, vs[1:])):
        for s0, s1, m in ((0.188, 0.257, PANEL), (0.262, 0.352, PANEL), (0.357, 0.465, PERF)):
            for q in (0, 1): skin("Ceiling panel", m, f, w, spring, apex, a + 0.088, b - 0.088, s0 if not q else 1 - s1, s1 if not q else 1 - s0, thick=0.030, inward=True)
    # Spine: a slim service channel with a pair of lamps and an air slot between them.
    fbox("Spine", GREY, (0.80, L - 0.10, 0.050), f, (0, L / 2, apex - 0.035), bevel=0.012); fbox("Spine slot", PLASTIC, (0.15, L - 0.24, 0.006), f, (0, L / 2, apex - 0.0625))
    for k in range(int((L - 0.3) / 0.055)): fbox("Spine blade", PANEL, (0.15, 0.007, 0.022), f, (0, 0.17 + k * 0.055, apex - 0.072), rot=(0.5, 0, 0))
    for s in (-1, 1): fbox("Spine edge", PANEL, (0.018, L - 0.20, 0.034), f, (s * 0.085, L / 2, apex - 0.074), bevel=0.004)
    for k, (a, b) in enumerate(zip(vs, vs[1:])):
        for s in (-1, 1): strip_light(f, (s * 0.255, a + 0.13, apex - 0.078), (s * 0.255, b - 0.13, apex - 0.078), 0.13, WARM, housing=PANEL)
    for v in (vs[1], vs[3]): turn(f @ Matrix.Translation((0, v + 0.28, apex - 0.085)) @ Matrix.Rotation(math.pi, 4, "X"), "Smoke detector", PANEL, [(0.062, 0.0), (0.062, 0.012), (0.045, 0.030), (0.022, 0.036), (0, 0.036)], seg=20); fcyl("Smoke lamp", D_GREEN, f, 0.004, 0.003, (0.0, v + 0.28, apex - 0.122), "z", 8)
    # North side: a cloth air duct on straps, drawn in at every hoop.
    u, R = -2.02, 0.150; z = arch_height(w, spring, apex, abs(u) + R * 0.6) - R - 0.13; n = 10; prof = [(0, 0.10), (R * 0.9, 0.10)]
    for k in range(n):
        for q in range(1, 5): prof.append((R * (0.90 + 0.10 * math.sin(math.pi * q / 4) ** 0.6), 0.10 + (L - 0.20) * (k + q / 4) / n))
    F = f @ Matrix.Translation((u, 0, z)) @ Matrix.Rotation(-math.pi / 2, 4, "X"); turn(F, "Air duct", QUILT, prof + [(0, L - 0.10)], seg=20)
    for k in range(n + 1):
        v = 0.10 + (L - 0.20) * k / n; v = min(max(v, 0.13), L - 0.13); fring("Duct hoop", GREY, f, R * 0.915, 0.0075, (u, v, z), "y", 18, 4)
        if 0 < k < n:
            for s in (-1, 1): pipe("Duct strap", GREY, f, [(u + s * R * 0.80, v, z + R * 0.45), (u + s * R * 0.80, v, arch_height(w, spring, apex, abs(u + s * R * 0.8)) - 0.02)], 0.0045, 5)
        if k < n:
            for q in range(3): fbox("Duct nozzle", PLASTIC, (0.026, 0.10, 0.026), f, (u + 0.112, v + (L - 0.2) / n * (0.28 + 0.22 * q), z - 0.084), rot=(0, 0.72, 0))
    # South side: a ladder tray of cables and the water main from the plant to the hub.
    u = 2.02; z = arch_height(w, spring, apex, u + 0.20) - 0.20
    for s in (-1, 1): fbox("Tray side", GREY, (0.010, L - 0.24, 0.052), f, (u + s * 0.145, L / 2, z), bevel=0.002)
    for k in range(int((L - 0.4) / 0.26)): fbox("Tray rung", GREY, (0.29, 0.024, 0.008), f, (u, 0.24 + k * 0.26, z - 0.020))
    for k, (m, r, x) in enumerate(((PLASTIC, 0.015, -0.11), (CABLE_BLUE, 0.011, -0.075), (PLASTIC, 0.013, -0.043), (PLASTIC, 0.009, -0.012), (CABLE_RED, 0.010, 0.016), (PLASTIC, 0.016, 0.050), (GREY, 0.011, 0.085), (PLASTIC, 0.011, 0.114))):
        pipe("Cable", m, f, [(u + x + 0.008 * math.sin(k * 2.1 + q * 1.3), 0.12 + (L - 0.24) * q / 4, z - 0.014 + r + 0.003 * (q % 2)) for q in range(5)], r, 5)
    for v in vs[1:-1]:
        for s in (-1, 1): fbox("Tray hanger", GREY, (0.022, 0.03, arch_height(w, spring, apex, u + s * 0.165) - z + 0.01), f, (u + s * 0.163, v + 0.10, (arch_height(w, spring, apex, u + s * 0.165) + z - 0.03) / 2), bevel=0.003)
    for k, (m, r, x) in enumerate(((BRUSHED, 0.030, 0.265), (I_TEAL, 0.024, 0.345))):
        zz = z - 0.02 - k * 0.03; drop = 2.58 + k * 0.10; pipe("Water main", m, f, [(u + x, L - 0.02, zz), (u + x, drop, zz), (3.80, drop, 2.70), (3.905, drop, LEDGE + 0.03)], r, 12)
        for v in vs[1:-1]:
            if v > 3.4: fbox("Main clip", GREY, (0.012, 0.03, 0.13), f, (u + x, v + 0.10, zz + 0.065), bevel=0.002); fring("Main clamp", GREY, f, r + 0.004, 0.006, (u + x, v + 0.10, zz), "y", 14, 4)
        fcyl("Main flange", BRUSHED, f, r * 1.7, 0.016, (3.905, drop, LEDGE + 0.008), "z", 18); fcyl("Main flange", BRUSHED, f, r * 1.7, 0.016, (u + x, L - 0.036, zz), "y", 18)
    # Where the duct and the tray meet the end walls.
    for v in (0.066, L - 0.066): fcyl("Duct collar", GREY, f, 0.158, 0.080, (-2.02, v, arch_height(w, spring, apex, 2.02 + 0.09) - 0.28), "y", 24); fbox("Tray gland", GREY, (0.35, 0.095, 0.095), f, (u, v + (0.010 if v < 1 else -0.010), z + 0.004), bevel=0.006)


def gable(W, w, spring, apex, cuts, mats, over=0.0):
    """Lines the end wall above the ledge: panels from cut to cut whose tops follow the vault. `over`: raise the foot of a panel to clear a sign."""
    for (a, b), m, z0 in zip(zip(cuts, cuts[1:]), mats, over or [LEDGE + 0.055] * len(mats)):
        a, b = a + 0.005, b - 0.005; n = 5; bm = bmesh.new(); top = lambda x: max(z0 + 0.05, arch_height(w, spring, apex, x) - 0.022); rows = []
        for ins, z in ((0.0, 0.002), (0.0, 0.020), (0.008, 0.028)):
            xs = [a + ins + (b - a - 2 * ins) * i / n for i in range(n + 1)]; rows.append([bm.verts.new((x, z0 + ins, z)) for x in xs] + [bm.verts.new((x, top(x) - ins, z)) for x in reversed(xs)])
        k = len(rows[0])
        for p, q in zip(rows, rows[1:]):
            for i in range(k): bm.faces.new((p[i], p[(i + 1) % k], q[(i + 1) % k], q[i]))
        t = rows[-1]; mid = [bm.verts.new(((t[i].co.x + t[k - 1 - i].co.x) / 2, (t[i].co.y + t[k - 1 - i].co.y) / 2, t[i].co.z)) for i in range(n + 1)]
        for i in range(n): bm.faces.new((t[i], t[i + 1], mid[i + 1], mid[i])); bm.faces.new((mid[i], mid[i + 1], t[k - 2 - i], t[k - 1 - i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces); o = mesh_obj(bm, "Gable panel", [m]); o.matrix_world = W


# ------------------------------------------------------------------ things on the walls
def blades(F, at, n, reach, rise, seed, width=0.020):
    """A tuft of strap leaves growing from `at` in a z-up frame."""
    rd = random.Random(seed); bm = bmesh.new(); at = Vector(at)
    for k in range(n):
        a = 2 * math.pi * k / n + rd.uniform(-0.3, 0.3); r, h = reach * rd.uniform(0.55, 1.1), rise * rd.uniform(0.7, 1.15); d = Vector((math.cos(a), math.sin(a), 0)); e = Vector((-d.y, d.x, 0)); rows = []
        for q in range(5):
            t = q / 4; c = at + d * r * t ** 1.2 + Vector((0, 0, h * math.sin(min(1.0, t * 1.25) * math.pi * 0.62))); g = width * (0.45 + 1.1 * t) * (1 - t ** 3) + 0.0008
            rows.append((c - e * g, c + Vector((0, 0, -g * 0.35)), c + e * g))
        for lift, flip in ((0.0008, False), (-0.0008, True)):
            v = [[bm.verts.new(p + Vector((0, 0, lift))) for p in row] for row in rows]
            for x, y in zip(v, v[1:]):
                for i in range(2): q_ = (x[i], y[i], y[i + 1], x[i + 1]); bm.faces.new(q_[::-1] if not flip else q_)
    o = mesh_obj(bm, "Leaf tuft", [LEAF], True); o.matrix_world = F; return o


def snapshot(W, x, y, w, h, sky, ground, sun=None, tilt=0.0, z=0.0):
    """A pinned photograph: white border, sky, a ridge, a sun."""
    V = W @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(tilt, 4, "Z"); fbox("Photo", PANEL, (w, h, 0.002), V, (0, 0, 0.002)); a, b = w / 2 - 0.007, h / 2 - 0.007
    fbox("Photo sky", sky, (2 * a, 2 * b, 0.001), V, (0, 0, 0.0040)); bm = bmesh.new(); top = [bm.verts.new((a - 2 * a * k / 8, -b * 0.2 + b * 0.3 * math.sin(k * 1.9 + x * 7) * math.sin(k * 0.7 + 0.5), 0.0060)) for k in range(9)]; bm.faces.new(top + [bm.verts.new((-a, -b, 0.0060)), bm.verts.new((a, -b, 0.0060))]); o = mesh_obj(bm, "Photo land", [ground]); o.matrix_world = V
    if sun: fcyl("Photo sun", sun, V, b * 0.22, 0.001, (a * 0.4, b * 0.45, 0.0062), "z", 12)
    fcyl("Photo pin", I_TEAL, V, 0.006, 0.006, (0, h / 2 - 0.006, 0.006), "z", 8)


def book_row(W, x, y, n, seed, z=0.0):
    """Books and binders standing on a shelf whose top is at y; returns where the row ends."""
    rd = random.Random(seed); ms = [CLOTH_TEAL, CLOTH_SAND, CLOTH_SLATE, CLOTH_ORANGE, PANEL, GREY]
    for k in range(n):
        t, h = rd.uniform(0.018, 0.042), rd.uniform(0.17, 0.235); fbox("Book", ms[(k * 5 + seed) % 6], (t - 0.002, h, 0.125), W, (x + t / 2, y + h / 2, z + 0.075), bevel=0.003); fbox("Book band", PANEL if ms[(k * 5 + seed) % 6] is not PANEL else I_TEAL, (t - 0.004, 0.012, 0.001), W, (x + t / 2, y + h * 0.76, z + 0.1385)); x += t
    return x


def shelf(W, x, y, w, d, material=None, light=True):
    """A board on two folded brackets with a rail that keeps things on it, and a lamp under its front edge."""
    fbox("Shelf board", material or TIMBER, (w, 0.024, d), W, (x, y, d / 2 + 0.014), bevel=0.005)
    for s in (-1, 1): fbox("Shelf bracket", GREY, (0.020, 0.12, 0.012), W, (x + s * (w / 2 - 0.12), y - 0.070, 0.060), bevel=0.003); fbox("Shelf arm", GREY, (0.020, 0.018, d * 0.8), W, (x + s * (w / 2 - 0.12), y - 0.022, d * 0.4 + 0.05), bevel=0.003); pipe("Shelf post", BRUSHED, W, [(x + s * (w / 2 - 0.02), y + 0.010, d - 0.004), (x + s * (w / 2 - 0.02), y + 0.075, d - 0.004)], 0.005, 6)
    pipe("Shelf rail", BRUSHED, W, [(x - w / 2 + 0.02, y + 0.075, d - 0.004), (x + w / 2 - 0.02, y + 0.075, d - 0.004)], 0.005, 6)
    if light: strip_light(W, (x - w / 2 + 0.20, y - 0.030, d - 0.045), (x + w / 2 - 0.20, y - 0.030, d - 0.045), 0.040, WARM, up=(0, 1, 0))


def hanging_jacket(W, x, y, material, seed=0):
    """A work jacket on a hook: shoulders, two sleeves, a collar, folds."""
    from mathutils import noise
    fbox("Hook plate", BRUSHED, (0.035, 0.075, 0.008), W, (x, y + 0.02, 0.006), bevel=0.003); pipe("Hook", BRUSHED, W, [(x, y, 0.01), (x, y - 0.012, 0.055), (x, y + 0.018, 0.070)], 0.0055, 7)
    for name, cx, hw, top, low, th, sw in (("Coat body", 0, 0.185, -0.035, -0.66, 0.100, 0.0), ("Coat sleeve", -0.200, 0.055, -0.075, -0.60, 0.075, -0.035), ("Coat sleeve", 0.200, 0.055, -0.075, -0.63, 0.075, 0.030)):
        bm = bmesh.new(); g = []; nu, nv = 24 if hw > 0.1 else 12, 12
        for j in range(nv + 1):
            t = j / nv; shoulder = min(1, 0.42 + 1.9 * t) if hw > 0.1 else min(1, 0.6 + 2 * t); row = []
            for i in range(nu):
                a = 2 * math.pi * i / nu; c, s = math.cos(a), math.sin(a); fold = 0.013 * noise.noise(Vector((c * 2.5 + seed, t * 1.4 + cx * 9, s))) + 0.007 * math.sin(a * 5 + seed) * t
                px = cx * min(1, 0.58 + 1.5 * t) + sw * t + (hw * shoulder + fold) * math.copysign(abs(c) ** 0.8, c); row.append(bm.verts.new((x + px, y + top + (low - top) * t - 0.06 * abs(c) * (1 - t) ** 3, 0.018 + th / 2 + (th / 2 * (0.75 + 0.25 * t) + fold) * s)))
            g.append(row)
        for p, q in zip(g, g[1:]):
            for i in range(nu): k = (i + 1) % nu; bm.faces.new((p[i], q[i], q[k], p[k]))
        bm.faces.new(g[0]); bm.faces.new(g[-1][::-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.normal_update(); front = max(bm.faces, key=lambda q: q.calc_center_median().z)
        if front.normal.z < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
        o = mesh_obj(bm, name, [material]); o.matrix_world = W
    fring("Coat collar", material, W, 0.058, 0.017, (x, y - 0.040, 0.066), "y", 18, 8); fbox("Coat zip", PLASTIC, (0.007, 0.56, 0.004), W, (x, y - 0.35, 0.123)); fbox("Coat badge", PANEL, (0.065, 0.024, 0.004), W, (x + 0.085, y - 0.20, 0.120), bevel=0.001)


def west_wall(f, w, L, spring, apex):
    """The far wall: the window over the desk, shelves and plants towards the tanks, coats and pictures towards the berth."""
    W = end_face(f, L, 0)
    for x0, x1, low, high in ((-3.86, -2.90, "plate", (2, 3)), (-2.88, -1.99, "none", None), (-1.97, -1.09, "none", (2, 3)), (1.09, 1.97, "none", None), (1.99, 2.86, "none", (2, 3)), (2.88, 3.86, "plate", (2, 3))): bay_lining(W, x0, x1, low, high)
    H = HARD - KICK - 0.03; y = KICK + 0.02 + H / 2
    hatch(W, -2.435, y, 0.86, H - 0.02, "TANK VALVES", hinge=-1, z=0.012); louvre(W, -1.53, y + 0.22, 0.86, 0.42, 8, z=0.012, name="Vent"); plate(W, -1.53, y - 0.235, 0.86, 0.40, depth=0.028, z=0.012)
    hatch(W, 1.53, y, 0.86, H - 0.02, "LINEN", hinge=1, z=0.012)
    for k in range(3): plate(W, 2.425, KICK + 0.02 + H * (k + 0.5) / 3, 0.85, H / 3 - 0.012, depth=0.030, z=0.012, bolts=False, name="Locker"); latch(W, 2.425, KICK + 0.02 + H * (k + 0.5) / 3 + 0.05, 0.042); placard(W, 2.17, KICK + 0.02 + H * (k + 0.5) / 3 + 0.075, ("TOWELS", "SOAP", "MEDICINE")[k], 0.15, 0.036, 0.042, PANEL)
    # Under the window, behind the desk: plain panels and a duct that feeds the desk.
    bay = 2.16; fbox("Wall felt", CLOTH_SLATE, (bay, 0.86, 0.010), W, (0, 0.435, 0.006)); fbox("Kick", GREY, (bay, KICK, 0.030), W, (0, KICK / 2, 0.018), bevel=0.004)
    for s in (-1, 1): plate(W, s * 0.54, 0.485, 1.065, 0.70, depth=0.026, z=0.012, bolts=False)
    # Window surround, sill and a roller blind.
    for s in (-1, 1): fbox("Window jamb", PANEL, (0.175, 1.26, 0.062), W, (s * 0.985, 1.505, 0.033), bevel=0.012); fbox("Window gasket", PLASTIC, (0.018, 1.02, 0.020), W, (s * 0.889, 1.50, 0.014), bevel=0.004)
    fbox("Window sill", TIMBER, (2.16, 0.030, 0.115), W, (0, 0.905, 0.060), bevel=0.007); fbox("Window apron", PANEL, (1.76, 0.052, 0.030), W, (0, 0.946, 0.017), bevel=0.004); fbox("Window head", PANEL, (1.79, 0.10, 0.062), W, (0, 2.105, 0.033), bevel=0.012)
    for s in (-1, 1):
        for q in (1.0, 1.5, 2.0): fcyl("Window bolt", BRUSHED, W, 0.011, 0.007, (s * 0.985, q, 0.067), "z", 8)
        fbox("Blind end", PLASTIC, (0.018, 0.085, 0.080), W, (s * 0.90, 2.105, 0.105), bevel=0.006)
    fcyl("Blind roll", QUILT, W, 0.032, 1.78, (0, 2.105, 0.108), "x", 18); fbox("Blind cloth", QUILT, (1.70, 0.20, 0.003), W, (0, 1.985, 0.138)); fbox("Blind bar", BRUSHED, (1.72, 0.016, 0.012), W, (0, 1.880, 0.138), bevel=0.004); pipe("Blind cord", PLASTIC, W, [(0.86, 2.09, 0.142), (0.862, 1.70, 0.145), (0.86, 1.55, 0.142)], 0.0022, 5); fcyl("Blind bead", TIMBER, W, 0.009, 0.035, (0.86, 1.54, 0.142), "y", 10)
    plate(W, 0, 2.262, 2.14, 0.150, depth=0.028, z=0.006, bolts=False)
    # Towards the tanks: timber slats with two planted shelves.
    x = -2.435; slats(W, x, (SOFT0 + SOFT1) / 2, 0.875, SOFT1 - SOFT0, 12, z=0.012); V = W @ Matrix.Translation((0, 0, 0.050))
    for q, yy in enumerate((1.36, 1.83)):
        shelf(V, x, yy, 0.80, 0.20, light=True); Z = V @ Matrix.Rotation(-math.pi / 2, 4, "X")      # z-up frame on the wall: (x, -out, up)
        if q == 0: e = book_row(V, x - 0.35, yy + 0.012, 9, 3, 0.015); turn(Z, "Plant pot", CLOTH_SAND, [(0, 0), (0.042, 0), (0.055, 0.085), (0.049, 0.085), (0.046, 0.070), (0, 0.070)], (x + 0.25, -0.115, yy + 0.012), 20); blades(Z, (x + 0.25, -0.115, yy + 0.078), 13, 0.11, 0.17, 4)
        else:
            for j, (px, r, h, n) in enumerate(((-0.25, 0.060, 0.095, 15), (0.05, 0.048, 0.075, 11), (0.27, 0.055, 0.105, 14))): turn(Z, "Plant pot", (PANEL, CLOTH_TEAL, CLOTH_SAND)[j], [(0, 0), (r * 0.74, 0), (r, h), (r * 0.9, h), (r * 0.84, h * 0.82), (0, h * 0.82)], (x + px, -0.115, yy + 0.012), 20); blades(Z, (x + px, -0.115, yy + 0.010 + h * 0.86), n, (0.15, 0.09, 0.12)[j], (0.13, 0.17, 0.12)[j], 7 + j, 0.017)
    # Towards the berth: timber slats with a coat rail and photographs.
    x = 1.53; slats(W, x, (SOFT0 + SOFT1) / 2, 0.865, SOFT1 - SOFT0, 12, z=0.012); V = W @ Matrix.Translation((0, 0, 0.0525))
    fbox("Coat rail", TIMBER, (0.80, 0.075, 0.020), V, (x, 2.13, 0.010), bevel=0.005); hanging_jacket(V @ Matrix.Translation((0, 0, 0.018)), x - 0.13, 2.11, CLOTH_TEAL, 1)
    for px in (0.17, 0.31): fbox("Hook plate", BRUSHED, (0.030, 0.060, 0.006), V, (x + px, 2.13, 0.023), bevel=0.002); pipe("Hook", BRUSHED, V, [(x + px, 2.115, 0.024), (x + px, 2.105, 0.062), (x + px, 2.132, 0.074)], 0.005, 6)
    pipe("Cap band", CLOTH_SAND, V, [(x + 0.31, 2.11, 0.066), (x + 0.30, 2.00, 0.050), (x + 0.31, 1.93, 0.050), (x + 0.33, 2.00, 0.050), (x + 0.31, 2.11, 0.066)], 0.007, 6)
    snapshot(V, x + 0.29, 1.62, 0.15, 0.11, CABLE_BLUE, LEAF, PANEL, 0.05, 0.0); snapshot(V, x + 0.27, 1.45, 0.11, 0.15, CLOTH_SAND, CLOTH_ORANGE, None, -0.06, 0.0); snapshot(V, x + 0.29, 1.27, 0.15, 0.11, GREY, CLOTH_SLATE, CLOTH_SAND, 0.03, 0.0)
    handrail(W @ Matrix.Translation((0, 0, 0.052)), 2.73, 1.24, 2.73, 1.86)
    Q = W @ Matrix.Translation((0, 0, 0.050)); display(Q, 2.30, 1.80, 0.34, 0.25, "ROOM AIR", "bars", 0.0, 8); cables(Q, [(2.30, 1.93, 0.010), (2.30, 2.33, 0.010)], (PLASTIC, CABLE_BLUE), 0.022, 0.008, (1, 0, 0), 0.25); placard(Q, 2.30, 1.635, "CO2 LOW  21 C", 0.26, 0.040, 0.0, PANEL)
    ledge(W, -3.86, 3.86)
    gable(W, w, spring, apex, (-3.80, -2.60, -0.92, 0.92, 2.60, 3.80), (PANEL, PANEL, PERF, PANEL, PANEL))
    louvre(W, 0, 2.86, 1.30, 0.34, 7, PANEL, 0.030, "Return grille"); label(W, "RESOURCES 02", -1.76, 2.80, 0.0290, 0.17, I_TEAL)


def east_wall(f, w, L, spring, apex):
    """The wall round the hub door: door controls, fire point, notice board and soft stowage."""
    W = end_face(f, L, 1); H = HARD - KICK - 0.03; y = KICK + 0.02 + H / 2
    for x0, x1, low, high in ((1.33, 2.16, "none", (2, 3)), (2.18, 3.01, "none", None), (3.03, 3.86, "iso", (2, 3)), (-2.16, -1.33, "none", (2, 3)), (-3.01, -2.18, "none", None), (-3.86, -3.03, "plate", (2, 3))): bay_lining(W, x0, x1, low, high)
    hatch(W, 1.745, y, 0.81, H - 0.02, "SPARES", hinge=1, z=0.012); isogrid(W, 2.595, y, 0.815, H, cell=0.24, z=0.012); louvre(W, -2.595, y + 0.20, 0.81, 0.46, 9, z=0.012); plate(W, -2.595, y - 0.235, 0.81, 0.40, depth=0.028, z=0.012); hatch(W, -1.745, y, 0.81, H - 0.02, "POWER", hinge=-1, z=0.012)
    Q = W @ Matrix.Translation((0, 0, 0.050))
    # Right of the door: controls and a rail, then bags strapped to a slatted panel, by the supply rack.
    display(Q, 1.80, 1.62, 0.42, 0.29, "RESOURCES", "list", 0.0, 3); cables(Q, [(1.80, 1.765, 0.010), (1.80, 2.33, 0.010)], (PLASTIC, CABLE_BLUE, PLASTIC), 0.022, 0.008, (1, 0, 0), 0.3)
    fbox("Door control", GREY, (0.12, 0.20, 0.030), Q, (1.48, 1.30, 0.012), bevel=0.008); fbox("Door glass", DISPLAY, (0.088, 0.070, 0.003), Q, (1.48, 1.345, 0.0285)); label(Q, "OPEN", 1.48, 1.345, 0.0305, 0.024, D_GREEN)
    for k in range(2): fcyl("Door button", BRUSHED, Q, 0.018, 0.010, (1.48, 1.285 - k * 0.048, 0.030), "z", 16); fcyl("Door button cap", (I_TEAL, PLASTIC)[k], Q, 0.012, 0.008, (1.48, 1.285 - k * 0.048, 0.034), "z", 14)
    handrail(W @ Matrix.Translation((0, 0, 0.052)), 2.08, 1.24, 2.08, 1.90)
    slats(W, 2.595, (SOFT0 + SOFT1) / 2, 0.815, SOFT1 - SOFT0, 11, z=0.012); V = W @ Matrix.Translation((0, 0, 0.0525))
    for yy, hh in ((1.33, 0.30), (1.70, 0.32), (2.08, 0.30)): fbox("Lash strip", GREY, (0.80, 0.030, 0.008), V, (2.595, yy, 0.004), bevel=0.002)
    stow_bag(V, 2.595, 1.33, 0.60, 0.33, 0.22, CLOTH_SAND, tag="GLOVES", z=0.008); stow_bag(V, 2.45, 1.71, 0.36, 0.33, 0.19, CLOTH_TEAL, tag="FILTERS", z=0.008); stow_bag(V, 2.82, 1.70, 0.30, 0.29, 0.17, CLOTH_SLATE, CLOTH_SAND, "SEALS", z=0.008); stow_bag(V, 2.595, 2.08, 0.54, 0.30, 0.18, QUILT, tag="BLANKETS", z=0.008)
    # Left of the door: the fire point, then a pin board and the room's number.
    extinguisher(Q, -1.52, 1.56); placard(Q, -1.52, 1.89, "FIRE", 0.16, 0.055, 0.0, RED, PANEL, 0.036); handrail(W @ Matrix.Translation((0, 0, 0.052)), -2.06, 1.24, -2.06, 1.90)
    fbox("Phone body", GREY, (0.125, 0.235, 0.040), Q, (-1.82, 1.60, 0.020), bevel=0.010); fbox("Phone handset", PLASTIC, (0.045, 0.200, 0.034), Q, (-1.845, 1.60, 0.056), bevel=0.012)
    for r in range(4):
        for c in range(2): fbox("Phone key", PANEL, (0.013, 0.013, 0.005), Q, (-1.795 + c * 0.019, 1.565 + r * 0.022, 0.0415))
    pipe("Phone cord", PLASTIC, Q, [(-1.845, 1.505, 0.050), (-1.85, 1.42, 0.035), (-1.81, 1.39, 0.03), (-1.78, 1.43, 0.025), (-1.79, 1.49, 0.02)], 0.005, 6); placard(Q, -1.82, 1.755, "CALL HUB", 0.13, 0.036, 0.0, PANEL)
    x = -2.595; fbox("Pin board edge", TIMBER, (0.80, 0.66, 0.026), W, (x, 1.480, 0.024), bevel=0.006); fbox("Pin board", CLOTH_SAND, (0.755, 0.615, 0.004), W, (x, 1.480, 0.0385)); B = W @ Matrix.Translation((0, 0, 0.0400))
    snapshot(B, x - 0.25, 1.665, 0.18, 0.13, CABLE_BLUE, LEAF, PANEL, 0.05); snapshot(B, x - 0.03, 1.650, 0.13, 0.17, CLOTH_SAND, CLOTH_ORANGE, PANEL, -0.04); snapshot(B, x + 0.24, 1.665, 0.17, 0.12, GREY, CLOTH_TEAL, CLOTH_SAND, -0.05)
    for (px, py, pw, ph, t, head) in ((-0.23, 1.375, 0.21, 0.28, 0.03, "WATER ROTA"), (0.02, 1.385, 0.17, 0.23, -0.03, "SEED PRICES"), (0.245, 1.400, 0.17, 0.25, 0.04, "MEALS")):
        N = B @ Matrix.Translation((x + px, py, 0.0)) @ Matrix.Rotation(t, 4, "Z"); fbox("Notice", PANEL, (pw, ph, 0.002), N, (0, 0, 0.002)); label(N, head, 0, ph / 2 - 0.028, 0.0036, 0.020, I_TEAL, fit=pw * 0.85); fcyl("Notice pin", CABLE_RED, N, 0.006, 0.006, (0, ph / 2 - 0.008, 0.006), "z", 8)
        for k in range(int((ph - 0.07) / 0.018)): fbox("Notice line", GREY, (pw * (0.78 - 0.16 * (k * 7 % 3)), 0.0035, 0.0006), N, (-pw * 0.08 * (k * 7 % 3), ph / 2 - 0.055 - k * 0.018, 0.0036))
    plate(W, x, 2.080, 0.80, 0.49, I_TEAL, 0.030, 0.012); label(W, "02", x, 2.105, 0.0445, 0.30, PANEL); label(W, "RESOURCES", x, 1.915, 0.0445, 0.052, PANEL)
    ledge(W, 1.33, 3.86); ledge(W, -3.86, -1.33); q = LEDGE + 0.055; gable(W, w, spring, apex, (-3.80, -2.60, -1.33, 1.33, 2.60, 3.80), (PANEL, PANEL, PERF, PANEL, PANEL), (q, q, 3.02, q, q))


def side_walls(f, w, L):
    vs = bays(L); spans = [(a + 0.086, b - 0.086) for a, b in zip(vs, vs[1:])]
    N = side_wall(f, w, -1, 0); S = side_wall(f, w, 1, 0)      # along N, x = v; along S, x = -v
    for k, (a, b) in enumerate(spans):
        bay_lining(N, a, b, ("plate", "two", "two", "plate", "iso")[k], (4, 3)); bay_lining(S, -b, -a, ("plate", "plate", "plate", "iso", "two")[k], (4, 3)); ledge(N, a, b); ledge(S, -b, -a)
    Q = N @ Matrix.Translation((0, 0, 0.050))
    # Over the berth: a deep shelf of soft bags; a lamp, a plant and pictures on the bay beside it.
    a, b = spans[0]; m = (a + b) / 2; shelf(Q, m, 1.86, b - a - 0.06, 0.34); F = Q @ Matrix.Rotation(-math.pi / 2, 4, "X")
    stow_bag(Q, a + 0.27, 2.012, 0.40, 0.27, 0.27, CLOTH_SAND, tag="WINTER", z=0.03); stow_bag(Q, a + 0.70, 1.997, 0.36, 0.24, 0.25, CLOTH_TEAL, tag="LINEN", z=0.03)
    for q in range(3): fcyl("Rolled mat", (CLOTH_SLATE, QUILT, CLOTH_ORANGE)[q], Q, 0.060, 0.30, (b - 0.36 + (q % 2) * 0.125 - (0.062 if q == 2 else 0) + (0.125 if q == 2 else 0), 1.934 + (0.104 if q == 2 else 0), 0.18), "z", 18, None, 0.008)
    a, b = spans[1]; shelf(Q, a + 0.33, 1.86, 0.56, 0.24, light=False); e = book_row(Q, a + 0.09, 1.872, 6, 8, 0.02); turn(F, "Plant pot", PANEL, [(0, 0), (0.050, 0), (0.066, 0.10), (0.060, 0.10), (0.056, 0.082), (0, 0.082)], (a + 0.46, -0.135, 1.872), 22); blades(F, (a + 0.46, -0.135, 1.962), 17, 0.17, 0.14, 21, 0.019)
    display(Q, b - 0.36, 1.66, 0.40, 0.28, "GARDEN", "graph", 0.0, 6); cables(Q, [(b - 0.36, 1.80, 0.010), (b - 0.36, 2.33, 0.010)], (PLASTIC, CABLE_RED), 0.022, 0.008, (1, 0, 0), 0.3); handrail(N @ Matrix.Translation((0, 0, 0.052)), b - 0.72, 1.24, b - 0.12, 1.24)
    a, b = spans[2]; stow_bag(Q, a + 0.27, 1.62, 0.34, 0.30, 0.15, PANEL, GREY, z=0.0); fbox("First aid cross", CABLE_RED, (0.030, 0.090, 0.004), Q, (a + 0.27, 1.60, 0.149)); fbox("First aid cross", CABLE_RED, (0.090, 0.030, 0.005), Q, (a + 0.27, 1.60, 0.149)); placard(Q, a + 0.27, 1.83, "FIRST AID", 0.20, 0.045, 0.0, PANEL, I_TEAL)


def build(f, w, L, spring, apex, labels):
    first = set(current.objects); floor_deck(f, w, L); side_walls(f, w, L); west_wall(f, w, L, spring, apex); east_wall(f, w, L, spring, apex); ceiling(f, w, L, spring, apex)
    for v in bays(L): rib_arch(f, v, w, spring, apex, GREY, depth=0.095, width=0.13, holes=1 < v < 6)
    slim(first)
