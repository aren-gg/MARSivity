"""
The four connecting tunnels: 0 to Resources, 1 to the Garage, 2 to the Greenhouse, 3 to the Airlock (the long one).
Everything is placed by s, the distance from the hub's end, so all four are laid out alike whichever way their frame runs.
The hub's round outer wall fills the first 0.65 m, so a flat bulkhead closes it off at HUB_FACE and the tunnel proper starts
there. Within 0.35 m of the module end nothing stands more than 2 cm off the walls (the sliding doors' leaves run there).
"""
HUB_FACE = 0.665
WAY = [("02", "RESOURCES", I_TEAL, CLOTH_TEAL), ("03", "GARAGE", I_ORANGE, CLOTH_ORANGE), ("04", "GREENHOUSE", I_OLIVE, CLOTH_SAND), ("05", "AIRLOCK", I_OCHRE, CLOTH_SAND)]

def label(W, body, x, y, z, size, material=None, align="CENTER", fit=None):
    """The kit's label as one flat face per letter, a tenth of the triangles."""
    c = bpy.data.curves.new("Label", "FONT"); c.body = body; c.size = size; c.resolution_u = 2 if size > 0.026 else 1; c.fill_mode = "FRONT"; c.align_x = align; c.align_y = "CENTER"
    t = bpy.data.objects.new("Label", c); scene.collection.objects.link(t); bpy.context.view_layer.update()
    if fit and t.dimensions.x > fit: c.size *= fit / t.dimensions.x; bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(t, do_unlink=True)
    bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me); bm.normal_update()
    if bm.faces and sum(q.normal.z for q in bm.faces) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    o = mesh_obj(bm, "Label", [material or PLASTIC]); o.matrix_world = W @ Matrix.Translation((x, y, z)); return o

def tag(W, x, y, body, w=0.2, h=0.045, z=0.0, plate_=None, ink=None, k=0.6):
    fbox("Placard", plate_ or GREY, (w, h, 0.004), W, (x, y, z + 0.002)); label(W, body, x, y, z + 0.0052, h * k, ink or PLASTIC, fit=w * 0.88)

def panel(W, x, y, w, h, material=None, depth=0.03, z=0.0, tray=False, name="Panel"):
    """The kit's pressed panel with plain 8-sided fasteners."""
    plate(W, x, y, w, h, material, depth, z, bolts=False, tray=tray, name=name)
    for a in ((-1, 0, 1) if w > 1.1 else (-1, 1)):
        for b in (-1, 1): fcyl("Fastener", BRUSHED, W, 0.010, 0.005, (x + a * (w / 2 - 0.04), y + b * (h / 2 - 0.04), z + depth + 0.0015), "z", 8)

def door(W, x, y, w, h, title, material=None, z=0.0):
    """The kit's access door with a light label."""
    hatch(W, x, y, w, h, None, material, z); tag(W, x - w / 2 + min(0.13, w * 0.3), y + h / 2 - 0.045, title, min(0.2, w * 0.5), 0.036, z + 0.034, PANEL)

def bag(W, x, y, w, h, d, material, strap, title, z):
    stow_bag(W, x, y, w, h, d, material, strap, None, z); tag(W, x, y - h * 0.18, title, min(0.16, w * 0.4), 0.045, z + d * 0.985, PANEL)

def bolt(F, loc, axis="z", r=0.010, h=0.008, m=None): fcyl("Bolt", m or BRUSHED, F, r, h, loc, axis, 6)

def merged(name, material, F, boxes):
    """Many plain boxes (middle, size) as one mesh of 12 triangles each: gratings, treads."""
    bm = bmesh.new()
    for c, d in boxes:
        v = [bm.verts.new((c[0] + a * d[0] / 2, c[1] + b * d[1] / 2, c[2] + e * d[2] / 2)) for a in (-1, 1) for b in (-1, 1) for e in (-1, 1)]
        for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)): bm.faces.new([v[i] for i in q])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); o = mesh_obj(bm, name, [material]); o.matrix_world = F; return o

def build(f, TW, L, TS, TA, index):
    num, title, ACC, CLOTH = WAY[index]; rnd = random.Random(index + 3); long_ = L > 3
    out_ = 1 if index in (1, 3) else -1                    # which way along v leads away from the hub
    V = lambda s: s if out_ > 0 else L - s
    END = L - 0.35                                         # beyond here: nothing more than 2 cm proud
    side_name = (-1, 1)
    # ------------------------------------------------------------ helpers that know this tunnel
    def path(inset=0.0, z0=0.0, steps=26, a=0.0, b=1.0):
        """Frames round the inside from the floor on one side to the other, inset from the wall; a..b picks part of it."""
        w = TW - inset; pts = [Vector((w, 0, z0)), Vector((w, 0, (z0 + TS) / 2)), Vector((w, 0, TS))] + [Vector((u, 0, z - inset)) if abs(u) < w * 0.96 else Vector((u, 0, z)) for u, z in arch(w, TS, TA, steps=steps)[1:-1]] + [Vector((-w, 0, TS)), Vector((-w, 0, (z0 + TS) / 2)), Vector((-w, 0, z0))]
        fr = []
        for i, p in enumerate(pts):
            t = (pts[min(len(pts) - 1, i + 1)] - pts[max(0, i - 1)]).normalized(); sd = Vector((0, 1, 0)); fr.append((p, sd, t.cross(sd).normalized()))
        return fr
    def hoop(name, m, s, sec, inset=0.0, z0=0.0, steps=26):
        v = Vector((0, V(s), 0)); return sweep(name, m, f, [(a * out_, b) for a, b in sec], [(p + v, sd, up) for p, sd, up in path(inset, z0, steps)])
    def band(name, m, s0, s1, d, inset=0.0, z0=0.0):
        h = (s1 - s0) / 2; c = min(0.006, d * 0.4); return hoop(name, m, (s0 + s1) / 2, [(-h, 0), (h, 0), (h, d - c), (h - c, d), (-h + c, d), (-h, d - c)], inset, z0)
    def bellows(s0, s1, pitch=0.075, amp=0.020, m=None, z0=0.0, every=0, accent=None):
        """The soft liner: folds of coated cloth right round the tunnel."""
        n = max(2, round((s1 - s0) / pitch)); p = path(0.004, z0, 22); prof = [(0, 0), (0.2, 0.72), (0.5, 1.0), (0.8, 0.72)]
        for k in range(n):
            bm = bmesh.new(); rows = []
            for a, b in prof + [(1, 0)]:
                v = V(s0 + (s1 - s0) * (k + a) / n); rows.append([bm.verts.new((q.x + up.x * amp * b, v, q.z + up.z * amp * b)) for q, _, up in p])
            for r0, r1 in zip(rows, rows[1:]):
                for i in range(len(p) - 1): bm.faces.new((r0[i], r0[i + 1], r1[i + 1], r1[i]))
            bm.normal_update(); q = bm.faces[0] if hasattr(bm.faces, "ensure_lookup_table") and not bm.faces.ensure_lookup_table() else None
            if q.normal.x > 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)      # the first face is on the +u wall and must look inward
            mesh_obj(bm, "Liner fold", [accent if every and k % every == every // 2 else (m or FABRIC)]).matrix_world = f
    def ring(s, width=0.12, depth=0.075, z0=0.0):
        """A structural ring: an I-section, with bolt heads round its face."""
        h, e = width / 2, 0.012; d = depth
        hoop("Ring", METAL, s, [(-h, 0.002), (h, 0.002), (h, e), (e, e * 1.5), (e, d - e * 1.5), (h * 0.8, d - e), (h * 0.8, d), (-h * 0.8, d), (-h * 0.8, d - e), (-e, d - e * 1.5), (-e, e * 1.5), (-h, e)], steps=20)
        for sd in (-1, 1):
            fbox("Ring foot", METAL, (d + 0.05, width + 0.03, 0.020), f, (sd * (TW - d / 2 - 0.02), V(s), 0.010), bevel=0.005)
            for q in (-1, 1): bolt(f, (sd * (TW - d - 0.022), V(s) + q * width * 0.36, 0.023), r=0.011)
            for z in (0.35, 0.95, 1.55, 2.15): bolt(f, (sd * (TW - d - 0.003), V(s) - out_ * 0.028, z), "x"); bolt(f, (sd * (TW - d - 0.003), V(s) + out_ * 0.028, z), "x")
    def W_(sd, s): return side_wall(f, TW, sd, V(s))
    def rx(sd): return -sd * out_                         # +1 where "right" on this wall leads away from the hub
    # ------------------------------------------------------------ ends: a flat pressure bulkhead round each doorway
    def bulkhead(s, face, name, m, no):
        """face +1 looks away from the hub. Backing, two jamb panels, a header with its name, an amber jamb line."""
        E = wall(f, (0, V(s), 0), (0, face * out_, 0)); HW = 1.0; w = TW - 0.004
        def sheet(nm, mat_, prof, z0, z1):            # a flat polygon pushed out of the wall, edge chamfered
            c = Vector((sum(p[0] for p in prof) / len(prof), sum(p[1] for p in prof) / len(prof))); bm = bmesh.new(); g = 0.004
            rows = [[bm.verts.new((x - math.copysign(k, x - c.x), y - math.copysign(k, y - c.y), z)) for x, y in prof] for k, z in ((0, z0), (0, z1 - g), (g, z1))]
            for a, b in zip(rows, rows[1:]):
                for i in range(len(prof)): bm.faces.new((a[i], a[(i + 1) % len(prof)], b[(i + 1) % len(prof)], b[i]))
            bm.faces.new(rows[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            if sum(q.normal.z * q.calc_area() for q in bm.faces) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
            mesh_obj(bm, nm, [mat_]).matrix_world = E
        # the arch over the door, split so that no polygon is hollow
        top = [p for p in arch(w, TS, TA - 0.004, steps=24)]
        sheet("Bulkhead", METAL, [(-w, 2.402), (w, 2.402)] + top[1:-1], 0.0, 0.007)
        for a in (-1, 1): sheet("Bulkhead", METAL, [(a * HW, 0.0), (a * w, 0.0), (a * w, 2.4), (a * HW, 2.4)], 0.0, 0.007)
        for a in (-1, 1):
            x0, x1 = a * 1.055, a * 1.40; sheet("Bulkhead panel", PANEL, [(x0, 0.30), (x1, 0.30), (x1, 1.36), (x0, 1.36)], 0.006, 0.016); sheet("Bulkhead panel", PANEL, [(x0, 1.38), (x1, 1.38), (x1, 2.30), (x0, 2.30)], 0.006, 0.016)
            sheet("Bulkhead kick", BRUSHED, [(x0, 0.03), (x1, 0.03), (x1, 0.28), (x0, 0.28)], 0.006, 0.013)
            for y in (0.34, 1.32, 1.42, 2.26):
                for x in (1.085, 1.37): fcyl("Fastener", BRUSHED, E, 0.009, 0.004, (a * x, y, 0.0175), "z", 8)
            fbox("Jamb light", AMBER, (0.010, 1.5, 0.006), E, (a * 1.026, 1.25, 0.010))
        head = [(x, y - 0.06) for x, y in arch(w - 0.10, TS + 0.03, TA - 0.03, steps=20) if y - 0.06 > 2.47]
        sheet("Bulkhead panel", PANEL, [(-head[0][0], 2.44), (head[0][0], 2.44)] + head, 0.006, 0.016)
        sheet("Name plate", m, [(-0.62, 2.53), (0.62, 2.53), (0.62, 2.76), (-0.62, 2.76)], 0.015, 0.019)
        label(E, no, -0.57, 2.645, 0.0195, 0.20, PANEL, "LEFT"); label(E, name, -0.27, 2.645, 0.0195, 0.13, PANEL, "LEFT", fit=0.84)
        for a in (-1, 1): fcyl("Fastener", BRUSHED, E, 0.009, 0.003, (a * 0.595, 2.74, 0.0182), "z", 8)
        return E
    HUBSIDE = bulkhead(HUB_FACE - 0.012, 1, "COMMAND", I_ORANGE, "01"); MODSIDE = bulkhead(L, -1, title, ACC, num)
    for E, no in ((HUBSIDE, "MATES WITH 01"), (MODSIDE, "MATES WITH " + num)):
        tag(E, 1.228, 2.20, "PRESSURE BULKHEAD", 0.24, 0.036, 0.0162, GREY); tag(E, 1.228, 2.155, no, 0.24, 0.036, 0.0162, PANEL, PLASTIC)
        tag(E, -1.228, 1.72, "CHECK GAUGE", 0.24, 0.05, 0.0162, HAZARD); label(E, "before opening by hand", -1.228, 1.675, 0.0168, 0.018, PLASTIC)
    # ------------------------------------------------------------ floor: plates on a spine, gratings over pipes at the sides
    U = 1.06; F0 = HUB_FACE - 0.16; mid = lambda a, b: (V(a) + V(b)) / 2
    fbox("Bilge", RUBBER, (2 * TW, L, 0.02), f, (0, L / 2, -0.135)); fbox("Deck spine", PLASTIC, (2 * U - 0.02, L, 0.09), f, (0, L / 2, -0.066), bevel=0.0)
    n = max(1, round((L - F0) / 0.85))
    for k in range(n):
        a, b = F0 + (L - F0) * k / n, F0 + (L - F0) * (k + 1) / n; ln = b - a - 0.008
        for sd in (-1, 1):
            fbox("Deck plate", DECK, (0.42, ln, 0.016), f, (sd * 0.835, mid(a, b), -0.008), bevel=0.003)
            for q in (-1, 1):
                fcyl("Deck screw", BRUSHED, f, 0.011, 0.002, (sd * 1.01, mid(a, b) + q * (ln / 2 - 0.04), 0.0005), "z", 8)
        fbox("Walkway", RUBBER, (1.236, ln, 0.014), f, (0, mid(a, b), -0.006), bevel=0.003)
        fbox("Lift ring well", BRUSHED, (0.07, 0.10, 0.002), f, (0.835, mid(a, b), 0.0008)); fbox("Lift ring", PLASTIC, (0.04, 0.07, 0.002), f, (0.835, mid(a, b), 0.0022))
    m_ = int((L - F0) / 0.055); merged("Walkway tread", PLASTIC, f, [((0, V(F0 + 0.03 + k * 0.055), 0.0025), (1.10, 0.022, 0.005)) for k in range(m_)])
    for sd in (-1, 1):
        fbox("Way line", ACC, (0.022, L - F0, 0.0025), f, (sd * 0.606, mid(F0, L), 0.0018)); fbox("Deck edge", BRUSHED, (0.02, L - F0, 0.10), f, (sd * (U + 0.002), mid(F0, L), -0.0535), bevel=0.003); fbox("Grate edge", BRUSHED, (0.02, L - F0, 0.035), f, (sd * (TW - 0.014), mid(F0, L), -0.021), bevel=0.003)
        g0, g1 = U + 0.012, TW - 0.024; gm, gw = (g0 + g1) / 2, g1 - g0; m_ = int((L - F0) / 0.055)
        merged("Grating", STEEL, f, [((sd * gm, V(F0 + 0.02 + k * 0.055), -0.014), (gw, 0.006, 0.022)) for k in range(m_)] + [((sd * (g0 + gw * q), mid(F0, L), -0.010), (0.006, L - F0, 0.010)) for q in (0.2, 0.4, 0.6, 0.8)])
        for u, r, m in ((1.15, 0.030, CABLE_BLUE if sd < 0 else COPPER), (1.25, 0.022, BRUSHED), (1.35, 0.034, PANEL if sd < 0 else GREY)): pipe("Bilge pipe", m, f, [(sd * u, 0.02, -0.082), (sd * u, L - 0.02, -0.082)], r, 8)
        for k in range(max(1, round((L - F0) / 0.8))): fbox("Pipe saddle", PLASTIC, (0.34, 0.04, 0.05), f, (sd * 1.25, V(F0 + 0.35 + k * 0.8), -0.10), bevel=0.0)
    # ------------------------------------------------------------ the module end: a flat bolted flange in the module's colour
    band("End flange", METAL, L - 0.17, L - 0.022, 0.012); band("Colour band", ACC, L - 0.135, L - 0.06, 0.004, 0.0115)
    for sd in (-1, 1):
        for z in (0.25, 0.65, 1.05, 1.45, 1.85, 2.25):
            for q in (0.153, 0.040): bolt(f, (sd * (TW - 0.0145), V(L - q), z), "x", 0.009, 0.007)
    # ------------------------------------------------------------ fittings shared by the tunnels
    def rails(sd, s0, s1, zs):
        """Two mounting rails across the soft liner, so that fittings hang on something hard."""
        W = W_(sd, (s0 + s1) / 2)
        for z in zs:
            fbox("Mounting rail", BRUSHED, (s1 - s0, 0.036, 0.022), W, (0, z, 0.033), bevel=0.004)
            for q in (-1, 1): fbox("Rail foot", METAL, (0.034, 0.056, 0.030), W, (q * ((s1 - s0) / 2 - 0.017), z, 0.029), bevel=0.004)
    RZ = 0.046                                             # the face of those rails, off the wall
    def wainscot(sd, s0, s1, top=0.98, z=0.026, kind="panel"):
        W = W_(sd, (s0 + s1) / 2); w = s1 - s0; y, h = (0.27 + top) / 2, top - 0.27
        if kind == "panel": panel(W, 0, y, w, h, PANEL, 0.022, z, tray=w > 0.45, name="Scuff panel")
        elif kind == "vent":       # the return-air grille beside a narrower panel
            q = 0.62; panel(W, (q + 0.012) / 2, y, w - q - 0.012, h, PANEL, 0.022, z, tray=True, name="Scuff panel"); fbox("Vent mount", METAL, (q, h, 0.022), W, (-(w - q) / 2, y, z - 0.004), bevel=0.0); louvre(W, -(w - q) / 2, y, q, h, 13, GREY, z + 0.006); tag(W, -(w - q) / 2, top - 0.011, "RETURN AIR", 0.16, 0.018, z + 0.034, PANEL)
        elif kind == "doors":
            fbox("Locker frame", METAL, (w, h, 0.020), W, (0, y, z), bevel=0.003); q = w / 2
            for k, t in enumerate(("FILTERS", "SPARE SEALS")): door(W, (k - 0.5) * q, y, q - 0.05, h - 0.06, t, PANEL, z + 0.006)
        elif kind == "ribbed":     # a stiffened aluminium sheet
            panel(W, 0, y, w, h, GREY, 0.016, z, name="Scuff panel")
            for k in range(9): fbox("Scuff rib", GREY, (0.05, h - 0.17, 0.014), W, ((k - 4) * w / 10, y, z + 0.018), bevel=0.006)
        fbox("Colour rail", ACC, (w, 0.045, 0.020), W, (0, top + 0.036, z + 0.010), bevel=0.005)
        fbox("Kick plate", BRUSHED, (w, 0.15, 0.014), W, (0, 0.105, z + 0.007), bevel=0.004); strip_light(f, (sd * (TW - z - 0.014), V(s0 + 0.02), 0.216), (sd * (TW - z - 0.014), V(s1 - 0.02), 0.216), 0.05)
    def mask_box(sd, s, y=1.55, w=0.30, h=0.40, z=RZ, d=0.10):
        """Emergency breathing masks behind a clear door."""
        W = W_(sd, s); t = 0.016; fbox("Mask box back", PANEL, (w, h, 0.012), W, (0, y, z + 0.006), bevel=0.003)
        for a, b, c, e in ((0, 1, w, t), (0, -1, w, t), (1, 0, t, h), (-1, 0, t, h)): fbox("Mask box side", RED, (c, e, d), W, (a * (w - t) / 2, y + b * (h - t) / 2, z + d / 2), bevel=0.004)
        for a in ((-1, 1) if w > 0.25 else (0,)):
            M = W @ Matrix.Translation((a * w * 0.22, y + 0.03, z + 0.03)); turn(M, "Mask cup", CLOTH_SLATE, [(0.050, 0.0), (0.054, 0.016), (0.042, 0.034), (0.024, 0.046), (0, 0.048)], (0, 0, 0), 14)
            fcyl("Mask filter", BRUSHED, M, 0.019, 0.022, (0, -0.012, 0.050), "z", 12); pipe("Mask hose", PLASTIC, W, [(a * w * 0.22, y - 0.01, z + 0.045), (a * w * 0.22, y - 0.10, z + 0.05), (a * w * 0.22 + 0.035, y - 0.16, z + 0.03), (a * w * 0.22 + 0.02, y - h / 2 + 0.02, z + 0.025)], 0.009, 7)
            pipe("Mask strap", CLOTH_ORANGE, W, [(a * w * 0.22 - 0.045, y + 0.03, z + 0.03), (a * w * 0.22, y + 0.12, z + 0.02), (a * w * 0.22 + 0.045, y + 0.03, z + 0.03)], 0.005, 5)
        fbox("Mask box cover", CLEAR, (w - 2 * t + 0.004, h - 2 * t + 0.004, 0.005), W, (0, y, z + d - 0.008), bevel=0.001)
        fbox("Mask box pull", RED, (0.07, 0.022, 0.016), W, (0, y - h / 2 + 0.034, z + d), bevel=0.005); tag(W, 0, y + h / 2 + 0.045, "AIR MASKS", w, 0.045, z, RED, PANEL, 0.62)
        if z > 0.03: fbox("Placard mount", GREY, (w, 0.045, z - 0.028), W, (0, y + h / 2 + 0.045, (z + 0.026) / 2), bevel=0.0)
        if w > 0.25: tag(W, 0, y + h / 2 - 0.045, "PULL COVER OFF", w * 0.7, 0.026, z + d - 0.005, PANEL, RED)
    def equal_panel(sd, s, y=1.55, w=0.44, h=0.56, z=RZ):
        """The equalisation valve: gauge, hand wheel, test port, all on one plate with its pipe to the deck below."""
        W = W_(sd, s); slim = w < 0.3; panel(W, 0, y, w, h, GREY, 0.018, z, name="Valve plate"); t = z + 0.018
        gx = -w * 0.23 if not slim else 0; r = 0.068 if not slim else 0.058
        gauge(W, gx, y + h * 0.22, r, t, 0.58); tag(W, gx, y + h * 0.22 - r - 0.026, "kPa", 0.09, 0.028, t, PANEL)
        vx, vy = (w * 0.20, y + h * 0.18) if not slim else (0, y - h * 0.20)
        fcyl("Valve body", BRUSHED, W, 0.032, 0.05, (vx, vy, t + 0.025), "z", 14, None, 0.005); valve(W, vx, vy, 0.062 if not slim else 0.055, t + 0.075, I_ORANGE)
        if not slim:
            tag(W, vx - 0.022, vy - 0.095, "EQUALISE", 0.13, 0.030, t, HAZARD); tag(W, -0.045, y - h / 2 + 0.05, "OPEN SLOWLY - WAIT FOR 0", 0.27, 0.032, t, PANEL)
            for q in range(3):
                x = -0.13 + q * 0.085; fcyl("Test port", COPPER, W, 0.014, 0.03, (x, y - h * 0.20, t + 0.015), "z", 10); fcyl("Port cap", (CABLE_BLUE, CABLE_RED, PLASTIC)[q], W, 0.018, 0.014, (x, y - h * 0.20, t + 0.034), "z", 10)
            pipe("Valve pipe", COPPER, W, [(vx - 0.03, vy, t + 0.024), (vx - 0.085, vy, t + 0.024), (gx + 0.066, vy, t + 0.024)], 0.010, 8)
        else: tag(W, 0, y - h / 2 + 0.035, "EQUALISE", w * 0.8, 0.026, t, HAZARD)
        x = vx if slim else vx + 0.045; pts = [(vx, vy - 0.02, t + 0.022), (vx + (0 if slim else 0.075), vy - 0.05, t + 0.022), (vx + (0 if slim else 0.075), 1.10, t + 0.022)]
        pipe("Valve pipe", COPPER, W, pts, 0.012, 8); fcyl("Pipe boss", BRUSHED, W, 0.022, 0.04, (pts[-1][0], 1.085, t + 0.012), "y", 10); fbox("Pipe block", METAL, (0.07, 0.05, t + 0.012), W, (pts[-1][0], 1.055, (t + 0.012) / 2 + 0.02), bevel=0.005)
    def wayboard(sd, s, w, y=2.17):
        """Which way is which: the module's number and name, with arrows, in its colour."""
        W = W_(sd, s); r = rx(sd); a, b = ("> " if r > 0 else "< "), ("< " if r > 0 else "> ")
        fbox("Way board mount", METAL, (w * 0.7, 0.06, RZ - 0.012), W, (0, y, 0.022), bevel=0.0); fbox("Way board", ACC, (w, 0.13, 0.012), W, (0, y, RZ), bevel=0.004); label(W, (title + " " + num + " >") if r > 0 else ("< " + num + " " + title), 0, y, RZ + 0.0068, 0.075, PANEL, fit=w * 0.9)
        fbox("Way board", METAL, (w, 0.055, 0.012), W, (0, y - 0.098, RZ), bevel=0.004); label(W, ("< 01 COMMAND") if r > 0 else ("COMMAND 01 >"), 0, y - 0.098, RZ + 0.0068, 0.032, PANEL, fit=w * 0.8)
        fbox("Way board mount", METAL, (w * 0.5, 0.03, RZ - 0.012), W, (0, y - 0.098, 0.022), bevel=0.0)
    def overhead(s0, s1, rings):
        """Pipes in one corner of the ceiling, cables in the other, on hangers; both turn into the shell at glands."""
        h = lambda u: arch_height(TW, TS, TA, u)
        for sd, items in ((-1, ((1.06, 0.030, BRUSHED), (1.15, 0.022, COPPER), (1.23, 0.026, CABLE_BLUE))), (1, None)):
            if items:
                for u, r, m in items:
                    z = h(1.23) - 0.115; pipe("Overhead pipe", m, f, [(sd * u, V(s0), z), (sd * u, V(s1), z), (sd * u, V(s1), h(u) - 0.004)], r, 10)
                    M = Matrix.Translation((sd * u, V(s1), h(u) - 0.022)); fcyl("Gland", METAL, f @ M, r + 0.022, 0.03, (0, 0, 0), "z", 12); fcyl("Gland", METAL, f, r + 0.02, 0.02, (sd * u, V(s0 + 0.01), z), "y", 12)
                    if u != 1.15: fcyl("Pipe band", ACC, f, r + 0.0015, 0.05, (sd * u, V(s0 + 0.13), z), "y", 10)
                zc, um = h(1.23) - 0.115, 1.145
            else:
                zc, um = h(1.23) - 0.105, 1.14; cols = (PLASTIC, CABLE_BLUE, PLASTIC, CABLE_RED, GREY, PLASTIC)
                fbox("Cable tray", GREY, (0.23, abs(s1 - s0) - 0.05, 0.008), f, (um, mid(s0, s1), zc - 0.020), bevel=0.002)
                for q in (-1, 1): fbox("Cable tray lip", GREY, (0.008, abs(s1 - s0) - 0.05, 0.034), f, (um + q * 0.115, mid(s0, s1), zc - 0.008), bevel=0.002)
                for k, m in enumerate(cols): u = um + (k - 2.5) * 0.033; pipe("Overhead cable", m, f, [(u, V(s0), zc), (u, V(s1), zc), (u, V(s1), h(u) - 0.004)], 0.0125, 7)
                fbox("Gland plate", METAL, (0.27, 0.07, 0.02), f, (um, V(s1), h(1.23) - 0.02 + 0.012), rot=(0, 0.42, 0), bevel=0.004)
            for s in rings:      # hangers from the structure above, with a bar under the run
                fbox("Hanger bar", METAL, (0.30, 0.030, 0.014), f, (sd * um, V(s), zc - 0.036), bevel=0.003)
                for u in (um - 0.135, um + 0.135): t = h(u) - 0.01; fbox("Hanger rod", BRUSHED, (0.014, 0.014, t - zc + 0.045), f, (sd * u, V(s), (t + zc - 0.045) / 2), bevel=0.0)
    def ceiling_light(s0, s1, us=(0.0,), w=0.11):
        for u in us:
            z = arch_height(TW, TS, TA, u) - 0.060; strip_light(f, (u, V(s0), z), (u, V(s1), z), w)
            for q in (0.18, 0.82): fbox("Lamp bracket", METAL, (0.05, 0.035, 0.05), f, (u, V(s0 + (s1 - s0) * q), z + 0.042), bevel=0.0)
    def hold(sd, s, z0, z1, off=0.02): W = W_(sd, s); handrail(W @ Matrix.Translation((0, 0, off)), 0, z0, 0, z1, 0.075)
    def hold_h(sd, s0, s1, z, off): W = W_(sd, (s0 + s1) / 2); w = (s1 - s0) / 2; handrail(W @ Matrix.Translation((0, 0, off)), -w, z, w, z, 0.075)

    if index == 2:
        # -------------------------------------------------------- the shortest: 0.55 m between the bulkheads
        band("Ring band", METAL, 0.672, 0.862, 0.016); bellows(0.866, L - 0.168, 0.045, 0.019, every=3, accent=I_OLIVE)
        s = 0.767; hoop("Ring lip", BRUSHED, 0.862, [(-0.012, 0), (0.008, 0), (0.008, 0.020), (-0.012, 0.026)], 0.002)
        for sd in (-1, 1):
            W = W_(sd, s); panel(W, 0, 0.62, 0.17, 0.70, PANEL, 0.020, 0.016, name="Scuff panel"); fbox("Colour rail", ACC, (0.17, 0.045, 0.020), W, (0, 1.006, 0.026), bevel=0.005); fbox("Kick plate", BRUSHED, (0.17, 0.15, 0.014), W, (0, 0.105, 0.023), bevel=0.004)
            strip_light(f, (sd * (TW - 0.035), V(0.69), 0.216), (sd * (TW - 0.035), V(0.85), 0.216), 0.05)
            fbox("Mount block", METAL, (0.12, 0.40, 0.034), W, (0, 1.56, 0.030), bevel=0.004)
            h_ = V(s - 0.055); pipe("Ring hose", COPPER if sd < 0 else CABLE_BLUE, f, [(sd * (TW - 0.045), h_, 1.89), (sd * (TW - 0.045), h_, 2.35), (sd * 1.36, h_, 2.62), (sd * 1.05, h_, 2.80), (sd * 0.62, h_, 2.90)], 0.015, 9); fbox("Hose union", METAL, (0.06, 0.055, 0.05), f, (sd * (TW - 0.040), h_, 1.885), bevel=0.006)
            fbox("Hose tip", METAL, (0.09, 0.07, 0.10), f, (sd * 0.60, h_, 2.935), bevel=0.008)
            for z in (1.95, 2.22): fbox("Hose clamp", GREY, (0.05, 0.030, 0.045), f, (sd * (TW - 0.036), h_, z), bevel=0.004)
        equal_panel(-1, s, 1.56, 0.17, 0.52); mask_box(1, s, 1.56, 0.18, 0.42)
        for sd in (-1, 1): tag(W_(sd, s + 0.030), 0, 2.085, "04 >" if rx(sd) > 0 else "< 04", 0.115, 0.075, 0.016, ACC, PANEL, 0.75)
        ceiling_light(0.69, 0.86, (0.0,), 0.13); louvre(W_(1, s), 0, 1.20, 0.16, 0.12, 4, GREY, 0.016)
        return

    if not long_:
        # -------------------------------------------------------- Resources and Garage: one ring, then the soft joint
        ring(0.735); a, b = 0.80, END - 0.005; c = (a + b) / 2; w = b - a
        bellows(a, L - 0.168, 0.062, 0.020, every=5, accent=CLOTH)
        gear, air = (-1, 1) if index == 0 else (1, -1)
        for sd in (-1, 1): wainscot(sd, a + 0.01, b); rails(sd, a, b, (1.36, 1.76)); wayboard(sd, c, w - 0.03)
        equal_panel(gear, c - 0.02 + (0.03 if index else 0), 1.56, 0.42, 0.52)
        mask_box(air, c + 0.095, 1.545, 0.30, 0.40); hold(air, c - 0.15, 1.36, 1.76, RZ)
        overhead(HUB_FACE, b - 0.05, (0.735, b - 0.20)); ceiling_light(0.80, b - 0.02, (0.0,), 0.13)
        return

    # ------------------------------------------------------------ the long one to the airlock
    RS = [0.735, 2.30, 3.86, 5.42, END - 0.075]; h = 0.062
    for s in RS: ring(s)
    span = [(p + h, q - h) for p, q in zip(RS, RS[1:])]
    bellows(END, L - 0.168, 0.06, 0.019, m=FABRIC)
    overhead(HUB_FACE, END - 0.24, [s for s in RS[:-1]] + [1.52, 3.08, 4.64, 6.1])
    for k, (a, b) in enumerate(span):      # ceiling: perforated panels either side of a lamp, or the soft joint
        if k != 1:
            for s0, s1 in ((0.252, 0.478), (0.522, 0.748)): skin("Ceiling panel", PERF, f, TW, TS, TA, min(V(a), V(b)) + 0.02, max(V(a), V(b)) - 0.02, s0, s1, off=-0.004, thick=0.024, chamfer=0.01, inward=True)
        ceiling_light(a + 0.12, b - 0.12, (0.0,), 0.13)
    # ---- bay 1: quilted wall and way board on the left; service panel and display on the right
    a, b = span[0]; c, w = (a + b) / 2, b - a
    for sd in (-1, 1): wainscot(sd, a + 0.01, b - 0.01, kind="panel" if sd < 0 else "vent")
    quilt(W_(-1, c), 0, 1.53, w - 0.03, 0.90, 5, 4, QUILT, 0.045); wayboard(-1, c, 0.80, 2.15); hold_h(-1, a + 0.22, b - 0.22, 1.12, 0.03)
    W = W_(1, c); hx = 0.34; fbox("Cable duct", GREY, (w - 0.04, 0.075, 0.05), W, (0, 2.045, 0.027), bevel=0.005); fbox("Cable duct seam", PLASTIC, (w - 0.06, 0.004, 0.002), W, (0, 2.045, 0.0525))
    for x, y in ((-0.50, 1.93), (-0.42, 1.93), (0.22, 1.90), (0.46, 1.90)): fcyl("Conduit", BRUSHED, W, 0.011, 2.03 - y, (x, (y + 2.03) / 2, 0.024), "y", 8)
    door(W, -hx, 1.52, 0.62, 0.84, "POWER", GREY, 0.004); panel(W, hx, 1.27, 0.64, 0.34, PANEL, 0.022, 0.004, name="Switch plate"); display(W, hx, 1.71, 0.60, 0.42, "TUNNEL AIR", "graph", 0.010, 7); fbox("Display mount", METAL, (0.5, 0.32, 0.012), W, (hx, 1.71, 0.006), bevel=0.0)
    for k in range(6):
        x = hx - 0.235 + k * 0.094; fbox("Breaker", PLASTIC, (0.045, 0.085, 0.022), W, (x, 1.30, 0.036), bevel=0.004); fbox("Breaker lever", (I_ORANGE if k == 4 else PANEL), (0.018, 0.034, 0.018), W, (x, 1.30 + (0.012 if k != 4 else -0.012), 0.050), bevel=0.003); tag(W, x, 1.232, ("FAN", "LIGHT", "HEAT", "DOOR", "SPARE", "COMMS")[k], 0.075, 0.022, 0.0262, PANEL, PLASTIC, 0.7)
        fbox("Lamp dot", D_GREEN if k != 4 else D_AMBER, (0.012, 0.012, 0.004), W, (x, 1.372, 0.028))
    # ---- bay 2: the soft joint, the whole way round; only webbing, handholds and the slack of the bond straps cross it
    a, b = span[1]; c, w = (a + b) / 2, b - a; bellows(a - 0.01, b + 0.01, 0.115, 0.042, every=5, accent=CLOTH_SLATE)
    for sd in (-1, 1):
        W = W_(sd, c)
        for z in (0.46, 1.62): 
            fbox("Webbing", CLOTH_SLATE, (w, 0.045, 0.005), W, (0, z, 0.0485), bevel=0.0); fbox("Webbing buckle", BRUSHED, (0.075, 0.062, 0.014), W, (0.22 * sd, z, 0.053), bevel=0.004)
            for q in (-1, 1): fbox("Webbing anchor", METAL, (0.05, 0.075, 0.058), W, (q * (w / 2 - 0.022), z, 0.029), bevel=0.005)
        rails_z = 1.12; fbox("Handhold beam", METAL, (w, 0.05, 0.024), W, (0, rails_z, 0.056), bevel=0.005); hold_h(sd, a + 0.16, b - 0.16, rails_z, 0.068)
        for q in (-1, 1): fbox("Beam foot", METAL, (0.05, 0.09, 0.066), W, (q * (w / 2 - 0.022), rails_z, 0.033), bevel=0.005)
        fbox("Placard mount", METAL, (0.26, 0.03, 0.05), W, (0, 1.90, 0.030), bevel=0.0); fbox("Placard mount", METAL, (0.26, 0.03, 0.05), W, (0, 1.80, 0.030), bevel=0.0)
        fbox("Joint board", PANEL, (0.42, 0.20, 0.006), W, (0, 1.85, 0.058), bevel=0.002); fbox("Joint board edge", HAZARD, (0.42, 0.045, 0.002), W, (0, 1.925, 0.0625)); label(W, "FLEXIBLE JOINT", 0, 1.925, 0.0645, 0.030, PLASTIC); label(W, "Do not hang or store", 0, 1.86, 0.0622, 0.026, PLASTIC); label(W, "anything on the liner", 0, 1.815, 0.0622, 0.026, PLASTIC)
        strip_light(f, (sd * (TW - 0.075), V(a + 0.05), 0.12), (sd * (TW - 0.075), V(b - 0.05), 0.12), 0.05)
        for q in (a + 0.10, c, b - 0.10): fbox("Lamp bracket", METAL, (0.06, 0.03, 0.02), f, (sd * (TW - 0.04), V(q), 0.142), bevel=0.0)
    # ---- bay 3: a bench with lockers under it and netted bags over it; masks, extinguisher and timber slats opposite
    a, b = span[2]; c, w = (a + b) / 2, b - a; W = W_(-1, c); D = 0.32
    fbox("Bench body", PANEL, (w - 0.02, 0.36, D), W, (0, 0.27, D / 2), bevel=0.010); fbox("Bench plinth", PLASTIC, (w - 0.05, 0.10, D - 0.05), W, (0, 0.05, (D - 0.05) / 2), bevel=0.0)
    fbox("Bench cushion", CLOTH_SLATE, (w - 0.03, 0.065, D + 0.01), W, (0, 0.485, (D + 0.01) / 2), bevel=0.024)
    for q in (-1, 0, 1): x = q * (w - 0.02) / 3; door(W, x, 0.27, (w - 0.02) / 3 - 0.05, 0.27, ("GLOVES", "BOOTS", "WIPES")[q + 1], PANEL, D - 0.004)
    strip_light(f, (-(TW - D + 0.035), V(a + 0.05), 0.075), (-(TW - D + 0.035), V(b - 0.05), 0.075), 0.045, up=(0, 0, 1))
    slats(W, 0, 0.86, w - 0.04, 0.62, 15, SLAT); shelf = 1.24
    fbox("Shelf", BRUSHED, (w - 0.02, 0.022, 0.30), W, (0, shelf, 0.15), bevel=0.005); fbox("Shelf edge", GREY, (w - 0.02, 0.045, 0.012), W, (0, shelf + 0.012, 0.303), bevel=0.004); strip_light(f, (-(TW - 0.20), V(a + 0.06), shelf - 0.036), (-(TW - 0.20), V(b - 0.06), shelf - 0.036), 0.055)
    for q in (-1, 1): fbox("Shelf bracket", METAL, (0.02, 0.10, 0.24), W, (q * (w / 2 - 0.05), shelf - 0.06, 0.12), bevel=0.004)
    panel(W, 0, 1.75, w - 0.03, 0.96, PANEL, 0.018, 0.002, name="Stowage back")
    for x, bw, bh, m, t in ((-0.43, 0.46, 0.36, CLOTH_SAND, "SPARE LINERS"), (0.07, 0.44, 0.30, CLOTH_SLATE, "TOOLS"), (0.48, 0.34, 0.40, CLOTH_ORANGE, "FIRST AID")): bag(W, x, shelf + 0.012 + bh / 2 + 0.01, bw, bh, 0.23, m, CLOTH_SLATE if m != CLOTH_SLATE else CLOTH_SAND, t, z=0.03)
    for y in (1.40, 1.55): pipe("Restraint cord", CLOTH_SAND, W, [(-w / 2 + 0.03, y, 0.03), (-w / 2 + 0.03, y, 0.325), (w / 2 - 0.03, y, 0.325), (w / 2 - 0.03, y, 0.03)], 0.006, 6)
    bag(W, -0.30, 1.98, 0.62, 0.24, 0.20, CLOTH_SAND, CLOTH_ORANGE, "SUIT LINERS", z=0.03); fbox("Cradle", BRUSHED, (0.66, 0.012, 0.22), W, (-0.30, 1.852, 0.12), bevel=0.003); fbox("Cradle lip", BRUSHED, (0.66, 0.035, 0.010), W, (-0.30, 1.862, 0.232), bevel=0.003); hold(-1, c + 0.36, 1.80, 2.12, 0.02)
    W = W_(1, c); wainscot(1, a + 0.01, b - 0.01, kind="doors"); panel(W, 0, 1.54, w - 0.03, 0.94, PANEL, 0.018, 0.002, name="Safety wall")
    slats(W, 0.42, 1.54, 0.44, 0.90, 7, SLAT, z=0.021); mask_box(1, c + 0.16, 1.62, 0.40, 0.46, 0.02, 0.11); extinguisher(W, 0.42, 1.52, 0.062); tag(W, 0.42, 1.92, "FIRE", 0.16, 0.06, 0.062, RED, PANEL)
    W = W_(1, c + 0.54); 
    F_ = W; panel(F_, 0, 1.55, 0.20, 0.62, GREY, 0.016, 0.021, name="Torch rack")
    for q in range(2):      # two hand lamps on clips
        y = 1.71 - q * 0.30; fcyl("Hand lamp", I_ORANGE, F_, 0.026, 0.15, (0, y, 0.075), "y", 12, None, 0.004); fcyl("Hand lamp head", PLASTIC, F_, 0.036, 0.05, (0, y + 0.095, 0.075), "y", 14, None, 0.005); fbox("Lamp clip", BRUSHED, (0.065, 0.025, 0.05), F_, (0, y - 0.03, 0.060), bevel=0.004)
    tag(F_, 0, 1.30, "HAND LAMPS", 0.17, 0.03, 0.037, PANEL)
    # ---- bay 4, by the airlock: valves and gas bottles on the left; checklist, hose reel and hooks on the right
    a, b = span[3]; c, w = (a + b) / 2, b - a
    W = W_(-1, c); wainscot(-1, a + 0.01, b - 0.01, kind="ribbed"); isogrid(W, 0, 1.56, w - 0.03, 0.98, 0.25, BRUSHED, 0.003, 0.018)
    for q, (nm, m) in enumerate((("OXYGEN", CABLE_BLUE), ("NITROGEN", GREY), ("VENT", I_ORANGE))):      # a manifold: three risers, each with gauge and valve
        x = -0.46 + q * 0.30; pipe("Riser", m if q else PANEL, W, [(x, 1.12, 0.075), (x, 2.02, 0.075)], 0.017, 10); gauge(W, x, 1.80, 0.062, 0.083, (0.62, 0.5, 0.2)[q]); fcyl("Valve body", BRUSHED, W, 0.034, 0.075, (x, 1.50, 0.075), "y", 12, None, 0.006); valve(W, x, 1.50, 0.058, 0.145, m)
        tag(W, x, 1.665, nm, 0.17, 0.038, 0.094, m if m != GREY else PANEL, PANEL if m != GREY else PLASTIC); fbox("Tag clip", METAL, (0.06, 0.03, 0.05), W, (x, 1.665, 0.069), bevel=0.0)
        for y in (1.14, 1.36, 2.0): fbox("Riser clamp", METAL, (0.075, 0.032, 0.085), W, (x, y, 0.052), bevel=0.005)
    pipe("Manifold", BRUSHED, W, [(-0.54, 2.02, 0.075), (0.62, 2.02, 0.075)], 0.024, 12); pipe("Manifold", BRUSHED, W, [(-0.54, 1.12, 0.075), (0.62, 1.12, 0.075)], 0.020, 12)
    for y, r in ((2.02, 0.024), (1.12, 0.020)):
        for x in (-0.545, 0.625): fcyl("Manifold cap", METAL, W, r + 0.012, 0.03, (x, y, 0.075), "x", 12)
        fbox("Riser clamp", METAL, (0.035, 0.075, 0.09), W, (0.50, y, 0.054), bevel=0.005)
    display(W, 0.43, 1.66, 0.30, 0.38, "AIRLOCK", "list", 0.028, 12); fbox("Display mount", METAL, (0.22, 0.30, 0.03), W, (0.43, 1.66, 0.018), bevel=0.0); tag(W, 0.43, 1.37, "EQUALISE BEFORE ENTRY", 0.30, 0.05, 0.026, HAZARD)
    W = W_(1, c); wainscot(1, a + 0.01, b - 0.01); quilt(W, 0, 1.54, w - 0.03, 0.96, 5, 4, CLOTH_SAND, 0.045)
    # the checklist board, on standoffs through the quilt
    x = 0.33; fbox("Board", PANEL, (0.52, 0.62, 0.012), W, (x, 1.66, 0.064), bevel=0.004)
    for p in (-1, 1):
        for q in (-1, 1): fcyl("Standoff", BRUSHED, W, 0.014, 0.066, (x + p * 0.225, 1.66 + q * 0.275, 0.040), "z", 10)
    fbox("Board head", ACC, (0.46, 0.075, 0.002), W, (x, 1.885, 0.071)); label(W, "BEFORE YOU GO OUT", x, 1.885, 0.0728, 0.036, PANEL, fit=0.42)
    for k, t in enumerate(("Suit sealed, gloves locked", "Air above 80 %", "Radio check", "Buddy check", "Tools tied on")):
        y = 1.80 - k * 0.075; fbox("Tick box", PLASTIC, (0.022, 0.022, 0.002), W, (x - 0.20, y, 0.071)); fbox("Tick box", PANEL, (0.015, 0.015, 0.002), W, (x - 0.20, y, 0.0722)); label(W, t, x - 0.17, y, 0.0705, 0.028, PLASTIC, "LEFT")
    # the hose reel: a drum of air hose, its end clipped up
    x, y = -0.34, 1.58; fbox("Reel plate", METAL, (0.40, 0.40, 0.014), W, (x, y, 0.052), bevel=0.005); fcyl("Reel hub", BRUSHED, W, 0.055, 0.15, (x, y, 0.13), "z", 18, None, 0.006)
    fcyl("Reel cheek", GREY, W, 0.185, 0.010, (x, y, 0.066), "z", 28); fring("Reel rim", GREY, W, 0.178, 0.008, (x, y, 0.198), "z", 28, 6)
    for k in range(5): an = 2 * math.pi * k / 5; fbox("Reel spoke", GREY, (0.13, 0.020, 0.008), W, (x + math.cos(an) * 0.115, y + math.sin(an) * 0.115, 0.198), rot=(0, 0, an), bevel=0.0)
    for r in (0.155, 0.128):
        for z in (0.090, 0.122, 0.154): fring("Hose turn", I_ORANGE, W, r, 0.0155, (x, y, z), "z", 22, 6)
    pipe("Hose tail", I_ORANGE, W, [(x + 0.155, y, 0.12), (x + 0.158, y - 0.22, 0.12), (x + 0.10, y - 0.36, 0.09), (x + 0.02, y - 0.30, 0.09), (x + 0.02, y - 0.235, 0.09)], 0.0115, 8); fcyl("Hose tip", BRUSHED, W, 0.016, 0.06, (x + 0.02, y - 0.215, 0.09), "y", 12); fbox("Hose clip", PLASTIC, (0.05, 0.03, 0.06), W, (x + 0.02, y - 0.20, 0.070), bevel=0.004)
    tag(W, x, y + 0.24, "SUIT AIR", 0.22, 0.05, 0.047, ACC, PANEL); hold_h(1, a + 0.16, b - 0.16, 1.12, 0.028)
