"""
One leaf of the sliding doors (every sliding door in the base uses it twice: the second is the same mesh turned half round).
Local frame: x along the slide, -0.5..0.5, meeting edge at +x; z 0..2.4; y through the door, at most 0.09 each way.
The seal on the meeting edge is stepped: its y > 0 half reaches 12 mm past x = 0.5 and its y < 0 half stops 16 mm short, so
two leaves, one turned half round, close into each other.
"""
def rrect(cx, cz, w, h, r, n=4):
    """A rounded rectangle, 4 (n + 1) points, anticlockwise from the right-hand side."""
    out = []; r = max(r, 0.0005)
    for q, (a, b) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for k in range(n + 1): t = math.pi / 2 * (q + k / n); out.append((cx + a * (w / 2 - r) + r * math.cos(t), cz + b * (h / 2 - r) + r * math.sin(t)))
    return out

def loft(name, material, F, loops, closed=False, caps=(True, True)):
    """Skin over loops of points [(points (x, z), y)]; closed joins the last to the first (a frame with a real hole)."""
    bm = bmesh.new(); rows = [[bm.verts.new((x, y, z)) for x, z in pts] for pts, y in loops]; n = len(rows[0])
    for a, b in list(zip(rows, rows[1:])) + ([(rows[-1], rows[0])] if closed else []):
        for i in range(n): bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    if not closed:
        if caps[0]: bm.faces.new(rows[0][::-1])
        if caps[1]: bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); o = mesh_obj(bm, name, [material]); o.matrix_world = F; return o

def label(W, body, x, y, z, size, material=None, align="CENTER", fit=None):
    """The kit's label as one flat face per letter: a tenth of the triangles (there are many doors)."""
    c = bpy.data.curves.new("Label", "FONT"); c.body = body; c.size = size; c.resolution_u = 2; c.fill_mode = "FRONT"; c.align_x = align; c.align_y = "CENTER"
    t = bpy.data.objects.new("Label", c); scene.collection.objects.link(t); bpy.context.view_layer.update()
    if fit and t.dimensions.x > fit: c.size *= fit / t.dimensions.x; bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(t, do_unlink=True)
    bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me); bm.normal_update()
    if bm.faces and sum(q.normal.z for q in bm.faces) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    o = mesh_obj(bm, "Label", [material or PLASTIC]); o.matrix_world = W @ Matrix.Translation((x, y, z)); return o

def sticker(W, x, y, body, w, h, z, plate_, ink): fbox("Placard", plate_, (w, h, 0.002), W, (x, y, z + 0.001)); label(W, body, x, y, z + 0.0032, h * 0.6, ink, fit=w * 0.88)

def build():
    I = Matrix.Identity(4); H = 2.4; Z0 = 0.012
    X0, X1 = -0.5, 0.468                                   # the metal; the seal carries on to the meeting edge
    win = (0.02, 1.70, 0.27, 0.98); WR = 0.08              # the window: middle x z, width, height
    pull = (0.392, 1.30, 0.082, 0.34)
    # ---- frame: dark metal, with the window cut right through and a well for the pull on each side
    c = ((X0 + X1) / 2, (Z0 + H) / 2, X1 - X0, H - Z0); e = 0.006; T = 0.046
    ow = lambda g: rrect(c[0], c[1], c[2] - 2 * g, c[3] - 2 * g, 0.012 - g * 0.5)
    iw = lambda g: rrect(win[0], win[1], win[2] + 2 * g, win[3] + 2 * g, WR + g)
    loft("Door core", METAL, I, [(ow(e), -T), (ow(0), -T + e), (ow(0), T - e), (ow(e), T), (iw(0), T), (iw(0), -T)], closed=True)
    # ---- the pane in its rubber channel
    fbox("Door pane", CLEAR, (win[2] + 0.02, 0.012, win[3] + 0.02), I, win[:1] + (0,) + win[1:2], bevel=0.002)
    for s in (-1, 1): loft("Pane rubber", RUBBER, I, [(iw(0.001), s * 0.0065), (iw(-0.012), s * 0.0065), (iw(-0.012), s * 0.014), (iw(0.001), s * 0.022)], closed=True)
    # ---- meeting edge: stepped rubber, chamfered so the halves find each other
    seal = [(0.462, -0.040), (0.476, -0.040), (0.484, -0.032), (0.484, -0.002), (0.489, 0.003), (0.506, 0.003), (0.512, 0.009), (0.512, 0.026), (0.503, 0.040), (0.462, 0.040)]
    bm = bmesh.new(); lo = [bm.verts.new((x, y, Z0)) for x, y in seal]; hi = [bm.verts.new((x, y, H - 0.004)) for x, y in seal]; n = len(seal)
    for i in range(n): bm.faces.new((lo[i], lo[(i + 1) % n], hi[(i + 1) % n], hi[i]))
    bm.faces.new(lo[::-1]); bm.faces.new(hi); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); mesh_obj(bm, "Meeting seal", [RUBBER])
    fbox("Door sweep", RUBBER, (X1 - X0 - 0.02, 0.05, 0.02), I, (c[0], 0, Z0 + 0.003), bevel=0.003)
    for s in (-1, 1):
        # W: x right as you look at this face, y up, z out of it, from the core's own surface
        W = Matrix.Translation((0, s * T, 0)) @ wall(I, (0, 0, 0), (0, s, 0)); fx = -s
        F = I if s > 0 else Matrix.Scale(-1, 4, (0, 1, 0)); y0, y1 = T - 0.002, T + 0.020
        def pressed(name, m, x, z, w, h, r=0.022, top=y1, field=None, hole=None):
            """A panel with a rolled edge, and either a pressed field or a hole with a rolled edge of its own."""
            R = lambda g: rrect(x, z, w - 2 * g, h - 2 * g, max(0.004, r - g)); loops = [(R(0), y0), (R(0), top - 0.008), (R(0.003), top - 0.002), (R(0.010), top)]
            if hole: P = lambda g: rrect(hole[0], hole[1], hole[2] + 2 * g, hole[3] + 2 * g, hole[4] + g); return flat(name, m, loops + [(P(0.008), top), (P(0.002), top - 0.002), (P(0), top - 0.008), (P(0), y0)], True)
            if field: loops += [(R(field), top), (R(field + 0.012), top - 0.013), (R(field + 0.03), top - 0.013), (R(field + 0.042), top - 0.001)]
            return flat(name, m, loops, False)
        def flat(name, m, loops, closed):
            o = loft(name, m, I, [(p, s * y) for p, y in loops], closed); return o
        # ---- skins: a scuffed kick plate, the lower panel, the window panel, and a stile down the meeting side
        pressed("Kick plate", BRUSHED, -0.0035, 0.165, 0.913, 0.25, 0.014, T + 0.012)
        for q in range(5):
            for z in (0.062, 0.268): fcyl("Kick rivet", BRUSHED, W, 0.0075, 0.005, (fx * (-0.43 + q * 0.21325), z, 0.013), "z", 8, 0.005)
        pressed("Door panel", PANEL, -0.075, 0.655, 0.77, 0.67, field=0.055)
        for q in range(3): Y = lambda g, z=0.50 + q * 0.155: rrect(-0.075, z, 0.52 - 2 * g, 0.062 - 2 * g, 0.03 - g, 2); flat("Door swage", PANEL, [(Y(0), T + 0.005), (Y(0.008), T + 0.017), (Y(0.018), T + 0.021)], False)
        pressed("Door panel", PANEL, -0.075, 1.71, 0.77, 1.25, hole=(win[0], win[1], win[2] + 0.10, win[3] + 0.10, WR + 0.05))
        pressed("Door stile", GREY, 0.392, 1.325, 0.122, 2.02, 0.016, hole=pull + (0.03,))
        # ---- window: a bolted ring standing in the panel's opening
        w2 = lambda g: rrect(win[0], win[1], win[2] + 2 * g, win[3] + 2 * g, WR + g)
        flat("Window ring", BRUSHED, [(w2(0.044), T - 0.002), (w2(0.044), T + 0.024), (w2(0.040), T + 0.028), (w2(0.010), T + 0.028), (w2(-0.004), T + 0.014), (w2(-0.004), T - 0.012)], True)
        bolts = [(a * (win[2] / 2 + 0.025), z) for a in (-1, 1) for z in (-0.40, -0.24, -0.08, 0.08, 0.24, 0.40)] + [(a * 0.045, b * (win[3] / 2 + 0.025)) for a in (-1, 1) for b in (-1, 1)]
        for x, z in bolts: fcyl("Window bolt", METAL, W, 0.009, 0.006, (fx * (win[0] + x), win[1] + z, 0.0305), "z", 6)
        # ---- the pull: a dark well in the stile with a bar across it
        fbox("Pull well", PLASTIC, (pull[2] + 0.006, pull[3] + 0.006, 0.004), W, (fx * pull[0], pull[1], 0.0015), bevel=0.0001)
        pipe("Pull bar", BRUSHED, W, [(fx * pull[0], pull[1] - 0.158, 0.012), (fx * pull[0], pull[1] - 0.12, 0.024), (fx * pull[0], pull[1] + 0.12, 0.024), (fx * pull[0], pull[1] + 0.158, 0.012)], 0.0095, 8)
        # ---- amber line in a dark channel between the panels
        fbox("Guide channel", PLASTIC, (0.77, 0.052, 0.008), W, (fx * -0.075, 1.0375, 0.003), bevel=0.002); fbox("Guide line", AMBER, (0.72, 0.012, 0.006), W, (fx * -0.075, 1.0375, 0.008), bevel=0.002)
        # ---- small print
        out_ = 0.0205; sticker(W, fx * -0.29, 1.27, "PRESSURE DOOR", 0.2, 0.034, out_, I_ORANGE, PANEL); sticker(W, fx * -0.29, 1.226, "MAX 101 kPa", 0.2, 0.034, out_, GREY, PLASTIC)
        label(W, "KEEP CLEAR", fx * 0.392, 1.075, out_, 0.018, PLASTIC); label(W, "PULL", fx * 0.392, 1.515, out_, 0.024, PLASTIC)
        fbox("Placard", HAZARD, (0.085, 0.008, 0.002), W, (fx * 0.392, 1.055, out_), bevel=0.0004)
        label(W, "SLIDES >" if fx < 0 else "< SLIDES", fx * -0.29, 2.26, out_, 0.022, GREY)
        for x in (-0.435, 0.285):
            for z in (0.345, 0.965, 1.11, 2.31): fcyl("Fastener", BRUSHED, W, 0.0085, 0.004, (fx * x, z, 0.0215), "z", 8)
        for z in (0.36, 0.75, 1.62, 1.95, 2.29): fcyl("Fastener", BRUSHED, W, 0.0085, 0.004, (fx * 0.392, z, 0.0215), "z", 8)
