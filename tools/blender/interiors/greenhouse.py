"""
The greenhouse lining. v runs from the tool shed (0) to the hub door (L); the crop beds, grow lamps and shed are separate models.

How the room works, so that every pipe goes somewhere:
  nutrient tanks (door end, -u) -> three coloured lines over the door -> manifold along the +u wall -> drops to the bed
  water also goes up into the roof spine -> across to the two lamp rails -> misting nozzles over the crops
  CO2 bottles (door end, -u) -> copper line along the spine
  damp air condenses on the glass -> gutters -> down pipes -> condensate lines -> recovery tank / air handler at the shed end
  the air handler (shed end, -u) -> air pipe along the -u wall, blowing under the leaves
Small parts are gathered into one mesh per material (B, C, P, R, Q below): a chamfered box is 44 triangles, not kit's 108.
"""
BATCH = {}
def _put(m, W, vs, fs, inside=None):
    """Add a shape to the material's mesh. inside: a point all faces should look away from (convex shapes)."""
    bm = BATCH.setdefault(m.name, (m, bmesh.new()))[1]; vs = [Vector(v) for v in vs]; bv = [bm.verts.new(W @ v) for v in vs]
    for q in fs:
        if inside is not None:
            a, b, c = vs[q[0]], vs[q[1]], vs[q[2]]; n = (b - a).cross(c - a); mid = sum((vs[i] for i in q), Vector()) / len(q)
            if n.dot(mid - inside) < 0: q = q[::-1]
        bm.faces.new([bv[i] for i in q])

def flush():
    for name, (m, bm) in BATCH.items(): mesh_obj(bm, "Lining " + name, [m])
    BATCH.clear()

def _at(W, loc, rot):
    from mathutils import Euler
    M = W @ Matrix.Translation(loc); return M @ Euler(rot).to_matrix().to_4x4() if rot else M

def B(m, W, size, loc, rot=None, b=None):
    """A box with chamfered edges (plain, 12 triangles, where the chamfer would be too fine to see)."""
    h = [s / 2 for s in size]; b = min(0.007, min(size) * 0.22) if b is None else min(b, min(h) * 0.9); M = _at(W, loc, rot); S = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    if b < .0035: return _put(m, M, [(x * h[0], y * h[1], z * h[2]) for x, y, z in S], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], Vector())
    vs = []; idx = {}
    for s in S:
        for ax in range(3): idx[s, ax] = len(vs); vs.append(tuple(s[k] * (h[k] - (0 if k == ax else b)) for k in range(3)))
    fs = [tuple(idx[s, ax] for ax in range(3)) for s in S]
    for ax in range(3):
        o1, o2 = (ax + 1) % 3, (ax + 2) % 3
        def c(a, p, q): s = [0, 0, 0]; s[ax], s[o1], s[o2] = a, p, q; return tuple(s)
        for a in (-1, 1): fs.append(tuple(idx[c(a, p, q), ax] for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1))))
        for p in (-1, 1):
            for q in (-1, 1): fs.append((idx[c(-1, p, q), o1], idx[c(1, p, q), o1], idx[c(1, p, q), o2], idx[c(-1, p, q), o2]))
    _put(m, M, vs, fs, Vector())

AXES = {"z": Matrix(), "x": Matrix.Rotation(math.pi / 2, 4, "Y"), "y": Matrix.Rotation(-math.pi / 2, 4, "X")}      # axis y: up is +y
def C(m, W, r, d, loc, axis="z", n=0, r2=None, base=True):
    """A cylinder or cone, its middle at loc."""
    n = n or (8 if r < .02 else 10 if r < .03 else 12); r2 = r if r2 is None else r2; ring = [(math.cos(2 * math.pi * (k + .5) / n), math.sin(2 * math.pi * (k + .5) / n)) for k in range(n)]
    vs = [(r * c, r * s, -d / 2) for c, s in ring] + [(r2 * c, r2 * s, d / 2) for c, s in ring]
    _put(m, W @ Matrix.Translation(loc) @ AXES[axis].to_4x4(), vs, ([tuple(range(n))] if base else []) + [tuple(range(n, 2 * n))] + [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)], Vector())

def P(m, W, pts, r=0.01, n=6, bend=0.06, closed=False):
    """A tube along points, its corners rounded to at most `bend`."""
    pts = [Vector(p) for p in pts]; path = [pts[0]]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        k = min(bend, (b - a).length / 2.1, (c - b).length / 2.1); p0, p1 = b + (a - b).normalized() * k, b + (c - b).normalized() * k
        if (b - a).normalized().dot((c - b).normalized()) > 0.985: path.append(b); continue
        for i in range(4): t = i / 3; path.append(p0 * (1 - t) ** 2 + b * 2 * t * (1 - t) + p1 * t * t)
    path.append(pts[-1]); vs = []; fs = []; side = None
    for i, q in enumerate(path):
        t = (path[min(len(path) - 1, i + 1)] - path[max(0, i - 1)]).normalized(); side = t.orthogonal().normalized() if side is None else (side - t * side.dot(t)).normalized(); up = t.cross(side)
        vs += [q + side * r * math.cos(2 * math.pi * k / n) + up * r * math.sin(2 * math.pi * k / n) for k in range(n)]
        if i: fs += [((i - 1) * n + k, (i - 1) * n + (k + 1) % n, i * n + (k + 1) % n, i * n + k) for k in range(n)]
    e = (len(path) - 1) * n; _put(m, W, vs, fs + [tuple(range(n))[::-1], tuple(range(e, e + n))])

def R(m, W, rad, r, loc, axis="z", seg=20, n=6):
    """A ring."""
    vs = []; fs = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        vs += [((rad + r * math.cos(2 * math.pi * k / n)) * math.cos(a), (rad + r * math.cos(2 * math.pi * k / n)) * math.sin(a), r * math.sin(2 * math.pi * k / n)) for k in range(n)]
        fs += [(i * n + k, (i + 1) % seg * n + k, (i + 1) % seg * n + (k + 1) % n, i * n + (k + 1) % n) for k in range(n)]
    _put(m, W @ Matrix.Translation(loc) @ AXES[axis].to_4x4(), vs, fs)

def Q(m, W, x, y, w, h, z, turn_=0.0):
    """A flat mark lying on a wall frame."""
    c, s = math.cos(turn_), math.sin(turn_); _put(m, W, [(x + a * c - b * s, y + a * s + b * c, z) for a, b in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))], [(0, 1, 2, 3)])

def bolts(W, pts, r=0.009, d=0.007, m=None):
    for p in pts: C(m or BRUSHED, W, r, d, p, "z", 6, base=False)

def corners(x, y, w, h, z, inset=0.035, mid=False): return [(x + a * (w / 2 - inset), y + b * (h / 2 - inset), z) for a in ((-1, 0, 1) if mid else (-1, 1)) for b in (-1, 1)]

def label(W, body, x, y, z, size, material=None, align="CENTER", fit=None):
    """The kit's lettering as a flat sheet, coarser when small: a sixth of the triangles."""
    c = bpy.data.curves.new("Label", "FONT"); c.body = body; c.size = size; c.resolution_u = 1 if size < .022 else 2 if size < .05 else 3 if size < .2 else 8; c.align_x = align; c.align_y = "CENTER"
    t = bpy.data.objects.new("Label", c); scene.collection.objects.link(t); bpy.context.view_layer.update()
    if fit and t.dimensions.x > fit: c.size *= fit / t.dimensions.x; bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(t, do_unlink=True)
    bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me); bmesh.ops.dissolve_limit(bm, angle_limit=.09, verts=bm.verts, edges=bm.edges); o = mesh_obj(bm, "Label", [material or PLASTIC]); o.matrix_world = W @ Matrix.Translation((x, y, z + .0012)); return o

def quilt(W, x, y, w, h, nx, ny, material=None, depth=.050, trim=None):
    """The kit's padded panel, but every pillow is cut towards its own middle (no odd corners in the light), with stitched seams and a bound edge."""
    m = material or QUILT; cuts = (0, .07, .26, .5, .74, .93); e = .020; us = [i + c for i in range(nx) for c in cuts] + [nx]; vs_ = [j + c for j in range(ny) for c in cuts] + [ny]; nu = len(us); rd = random.Random(int(w * 100 + h * 10)); sag = [[rd.uniform(.88, 1.0) for _ in range(nx)] for _ in range(ny)]
    def lift(a, b):
        i, j = min(nx - 1, int(a)), min(ny - 1, int(b)); a, b = a - i, b - j; p = max(0, math.sin(math.pi * a) * math.sin(math.pi * b)); return .010 + (depth - .010) * sag[j][i] * p ** .5 * (1.06 - .16 * b)      # the filling settles
    vs = [(x - w / 2 + e + (w - 2 * e) * a / nx, y - h / 2 + e + (h - 2 * e) * b / ny, lift(a, b)) for b in vs_ for a in us]; fs = []
    for j in range(len(vs_) - 1):
        for i in range(nu - 1):
            a, b, c, d = j * nu + i, j * nu + i + 1, (j + 1) * nu + i + 1, (j + 1) * nu + i
            fs += [(a, b, c), (a, c, d)] if (i % 6 < 3) == (j % 6 < 3) else [(a, b, d), (b, c, d)]
    bm = bmesh.new(); bv = [bm.verts.new(q) for q in vs]; [bm.faces.new([bv[i] for i in q]) for q in fs]; o = mesh_obj(bm, "Quilted panel", [m]); o.matrix_world = W
    for a in (-1, 1): B(trim or m, W, (e * 1.5, h, .022), (x + a * (w / 2 - e * .75), y, .011), b=.006); B(trim or m, W, (w - 3 * e, e * 1.5, .022), (x, y + a * (h / 2 - e * .75), .011), b=.006)

# ------------------------------------------------------------------ small fittings (on a wall frame W)
def sheet(W, x, y, w, h, m=None, d=0.028, z=0.0, field=False, mid=False):
    """A panel with a raised field and screws."""
    B(m or PANEL, W, (w, h, d), (x, y, z + d / 2), b=0.007)
    if field: B(m or PANEL, W, (w - 0.15, h - 0.15, 0.012), (x, y, z + d + 0.004), b=0.0055)
    bolts(W, corners(x, y, w, h, z + d + 0.002, mid=mid))

def tag(W, x, y, body, w=0.16, z=0.0, h=0.036, m=None, ink=None): B(m or PANEL, W, (w, h, 0.004), (x, y, z + 0.002), b=0); label(W, body, x, y, z + 0.0046, h * 0.56, ink or PLASTIC, fit=w * 0.86)

def dial(W, x, y, r=0.05, z=0.0, value=0.6):
    C(BRUSHED, W, r, 0.03, (x, y, z + 0.015), n=16); C(PANEL, W, r * 0.86, 0.003, (x, y, z + 0.031), n=16)
    for k in range(9): a = math.radians(225 - 270 * k / 8); Q(CABLE_RED if k > 6 else PLASTIC, W, x + math.cos(a) * r * .68, y + math.sin(a) * r * .68, r * .2, r * .05, z + 0.0338, a)
    a = math.radians(225 - 270 * value); Q(PLASTIC, W, x + math.cos(a) * r * .22, y + math.sin(a) * r * .22, r * .7, r * .08, z + 0.0355, a); C(PLASTIC, W, r * .1, 0.006, (x, y, z + 0.035), n=8)

def wheel(W, x, y, z, r=0.04, m=None):
    """A valve's hand wheel, its stem standing on z=lower."""
    m = m or CABLE_RED; C(BRUSHED, W, 0.007, 0.05, (x, y, z - 0.025), n=8); R(m, W, r, r * .16, (x, y, z), seg=14, n=5); C(m, W, r * .3, 0.014, (x, y, z), n=8)
    for k in range(3): B(m, W, (r * 1.9, r * .2, r * .14), (x, y, z), (0, 0, math.pi * k / 3), b=0)

def grille(W, x, y, w, h, n, m=None, z=0.0, d=0.03):
    """Slanted blades in a frame over a dark duct."""
    m = m or GREY; t = 0.024; B(PLASTIC, W, (w - t, h - t, 0.006), (x, y, z + 0.004), b=0)
    for a in (-1, 1): B(m, W, (w, t, d), (x, y + a * (h - t) / 2, z + d / 2), b=0.005); B(m, W, (t, h - 2 * t, d), (x + a * (w - t) / 2, y, z + d / 2), b=0.005)
    p = (h - 2 * t) / n
    for k in range(n): B(m, W, (w - 2 * t, p * 0.92, 0.004), (x, y - h / 2 + t + p * (k + .5), z + d * 0.55), (-0.75, 0, 0), b=0)

def fan(W, x, y, r, z=0.0, m=None, blades=7, box=True):
    """An axial fan: square bezel, duct ring, pitched blades, motor and a wire guard on four stays."""
    m = m or GREY; q = 2 * r + 0.10
    if box: B(m, W, (q, q, 0.035), (x, y, z + 0.0175), b=0.008); bolts(W, corners(x, y, q, q, z + 0.037, 0.03))
    b = z + (0.036 if box else 0.0); C(PLASTIC, W, r, 0.004, (x, y, b + 0.002), n=28); R(PLASTIC, W, r + 0.010, 0.016, (x, y, b + 0.012), seg=22, n=5); R(m, W, r + 0.010, 0.010, (x, y, b + 0.050), seg=22, n=4)
    for k in range(4): a = math.pi / 4 + k * math.pi / 2; C(m, W, 0.008, 0.05, (x + math.cos(a) * (r + .01), y + math.sin(a) * (r + .01), b + 0.028), n=6)
    for k in range(blades):
        a = 2 * math.pi * k / blades; ca, sa = math.cos(a), math.sin(a); vs = []
        for rr, wide, pitch in ((r * .22, r * .20, 0.75), (r * .62, r * .30, 0.55), (r * .94, r * .34, 0.38)):
            for s in (-1, 1): t = s * wide * math.cos(pitch) + rr * 0.12; h = s * wide * 0.5 * math.sin(pitch); vs += [(x + ca * rr - sa * t, y + sa * rr + ca * t, b + 0.026 + h), (x + ca * rr - sa * t, y + sa * rr + ca * t, b + 0.030 + h)]
        fs = []
        for i in (0, 4): fs += [(i + 1, i + 5, i + 7, i + 3), (i, i + 2, i + 6, i + 4), (i, i + 4, i + 5, i + 1), (i + 2, i + 3, i + 7, i + 6)]
        _put(BRUSHED, W, vs, fs + [(8, 10, 11, 9)])
    C(PLASTIC, W, r * .24, 0.04, (x, y, b + 0.026), n=16, r2=r * .20)
    for k in (1, 2): R(BRUSHED, W, r * (0.20 + 0.33 * k), 0.0024, (x, y, b + 0.058), seg=10 + 4 * k, n=3)
    for k in range(6): B(BRUSHED, W, (2 * r + 0.03, 0.005, 0.004), (x, y, b + 0.0615), (0, 0, math.pi * k / 6 + .2), b=0)

def screen(W, x, y, w, h, title, kind="bars", seed=1, z=0.0):
    """A display: dark frame, black glass, and a page of flat marks."""
    rd = random.Random(seed); B(PLASTIC, W, (w, h, 0.03), (x, y, z + 0.015), b=0.006); Q(DISPLAY, W, x, y, w - 0.024, h - 0.024, z + 0.0312); t = z + 0.0326; a, b = w / 2 - 0.035, h / 2 - 0.03
    label(W, title, x - a, y + b - h * 0.035, t, h * 0.08, D_WHITE, "LEFT", fit=a * 1.5); Q(D_CYAN, W, x, y + b - h * .10, 2 * a, h * 0.007, t); top = b - h * 0.16; H = top + b
    if kind == "bars":
        n = 12
        for k in range(n):
            q = rd.uniform(.3, .98); bw = 2 * a / n
            for j in range(10): Q((D_AMBER if q < .42 else D_GREEN) if j / 10 < q else D_DIM, W, x - a + bw * (k + .5), y - b + H * (.12 + .88 * (j + .5) / 10), bw * .62, H * .06, t)
            Q(D_CYAN, W, x - a + bw * (k + .5), y - b + H * .03, bw * .4, H * .03, t)
    elif kind == "graph":
        for k in range(4): Q(D_DIM, W, x, y - b + H * k / 3, 2 * a, h * 0.004, t)
        for m, base in ((D_CYAN, .7), (D_GREEN, .45), (D_AMBER, .2)):
            q = base; last = None
            for k in range(15):
                q = min(.96, max(.05, q + rd.uniform(-.09, .09))); p = Vector((x - a + 2 * a * k / 14, y - b + H * q))
                if last: e = p - last; Q(m, W, (p.x + last.x) / 2, (p.y + last.y) / 2, e.length + .002, h * .014, t, math.atan2(e.y, e.x))
                last = p
    else:
        n = 6
        for k in range(n): cy = y - b + H * (n - .5 - k) / n; Q(D_GREEN if rd.random() > .25 else D_AMBER, W, x - a + h * .03, cy, h * .045, h * .045, t); Q(D_WHITE, W, x - a * .45, cy, a * rd.uniform(.5, .8), h * .025, t); Q(D_DIM, W, x + a * .5, cy, a * .9, h * .025, t); Q(D_CYAN, W, x + a * .05 + a * .2, cy, a * .4 * rd.uniform(.4, 1), h * .025, t + .0006)

def sensor(W, x, y, title="", z=0.0, up=2.44):
    """A sensor box with a slotted cover, a lamp and a cable up to the wireway behind the gutter."""
    B(PANEL, W, (0.13, 0.17, 0.045), (x, y, z + 0.0225), b=0.008); B(PLASTIC, W, (0.09, 0.07, 0.003), (x, y + .025, z + 0.0462), b=0)
    for k in range(4): B(PANEL, W, (0.092, 0.010, 0.006), (x, y - .001 + k * .0175, z + 0.0485), b=0)
    B(D_GREEN, W, (0.010, 0.010, 0.004), (x - .045, y - .058, z + 0.046), b=0)
    if title: label(W, title, x + .012, y - .058, z + .0462, .018, PLASTIC, fit=.085)
    C(PLASTIC, W, 0.012, 0.03, (x + .03, y + .098, z + 0.022), "y", 8); P(PLASTIC, W, [(x + .03, y + .10, z + .022), (x + .03, up, z + .022)], 0.006, 6)

def shield_probe(W, x, y):
    """A thermometer in its stack of white plates, on an arm."""
    P(BRUSHED, W, [(x, y, 0.0), (x, y, 0.13)], 0.009, 8); B(BRUSHED, W, (0.05, 0.05, 0.008), (x, y, 0.004)); C(PANEL, W, 0.012, 0.11, (x, y + .0, 0.13), "y", 8)
    for k in range(5): C(PANEL, W, 0.040, 0.007, (x, y - .044 + k * .022, 0.13), "y", 14, 0.032)

# ------------------------------------------------------------------ growing things and what goes with them
def leaf(W, p, d, size, rd, m=None):
    """One folded leaf from p, pointing along d, seen from both sides."""
    d = d.normalized(); s = d.cross(Vector((rd.uniform(-.3, .3), rd.uniform(-.2, .5), 1))).normalized(); n = s.cross(d); w = size * .36
    a, tip, mid = p, p + d * size - n * size * .16, p + d * size * .45 + n * size * .10; l, r = p + d * size * .42 + s * w, p + d * size * .42 - s * w
    e = n * 0.0012; _put(m or LEAF, W, [a, l, tip, r, mid], [(0, 4, 1), (1, 4, 2), (0, 3, 4), (4, 3, 2)]); _put(m or LEAF, W, [q - e for q in (a, l, tip, r, mid)], [(0, 1, 2), (0, 2, 3)])

def vine(W, x, y0, y1, seed, z=0.112, spread=0.10):
    """A climbing bean on a trellis wire: a winding stem with leaves on stalks."""
    rd = random.Random(seed); n = int((y1 - y0) / 0.075); pts = [Vector((x + .018 * math.sin(k * 1.5 + seed), y0 + (y1 - y0) * k / n, z + .014 * math.cos(k * 1.5 + seed))) for k in range(n + 1)]; P(LEAF, W, pts, 0.0042, 4)
    for k, p in enumerate(pts[1:]):
        for s in ((-1, 1) if rd.random() > .25 else (rd.choice((-1, 1)),)):
            small = 1 - .5 * k / n; q = p + Vector((s * rd.uniform(.35, 1) * spread, rd.uniform(-.01, .05), rd.uniform(-.02, .035))); P(LEAF, W, [p, q], 0.0018, 3)
            for j in range(3 if small > .6 else 2): leaf(W, q, Vector((s * rd.uniform(.1, 1), (-.7, .3, .9)[j] * rd.uniform(.4, 1), rd.uniform(.1, .7))), rd.uniform(.055, .085) * small + .012, rd)

def seed_tray(F, x, y, z, w, d, seed, tall=0.05, yaw=0.0):
    """A black cell tray of soil with sprouts, in a z-up frame."""
    rd = random.Random(seed); F = F @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, "Z"); h = 0.045
    B(SOIL, F, (w - .012, d - .012, h - .012), (0, 0, h / 2 - .004), b=0)
    for a in (-1, 1): B(PLASTIC, F, (w, .008, h), (0, a * (d / 2 - .004), h / 2), b=.002); B(PLASTIC, F, (.008, d - .016, h), (a * (w / 2 - .004), 0, h / 2), b=.002)
    nx, ny = max(2, int(w / .06)), max(2, int(d / .06))
    for i in range(1, nx): B(PLASTIC, F, (.004, d - .016, .006), (-w / 2 + w * i / nx, 0, h - .008), b=0)
    for i in range(nx):
        for j in range(ny):
            if rd.random() < .1: continue
            p = Vector((-w / 2 + w * (i + .5) / nx, -d / 2 + d * (j + .5) / ny, h - .012)); t = p + Vector((rd.uniform(-.008, .008), rd.uniform(-.008, .008), tall * rd.uniform(.6, 1.1))); P(LEAF, F, [p, t], .0016, 3); an = rd.uniform(0, 3)
            for k in range(3): leaf(F, t, Vector((math.cos(an + k * 2.1), math.sin(an + k * 2.1), .45)), tall * rd.uniform(.5, .8), rd)

def flask(F, x, y, z, r, h, m, cap=None, band=None):
    """A lab bottle standing in a z-up frame."""
    turn(F, "Flask", m, [(0, 0), (r * .9, 0), (r, r * .15), (r, h * .68), (r * .8, h * .8), (r * .42, h * .88), (r * .42, h * .93), (0, h * .93)], (x, y, z), 11); C(cap or PLASTIC, F, r * .5, h * .11, (x, y, z + h * .955), n=10)
    if band: turn(F, "Flask tag", band, [(r * 1.015, h * .22), (r * 1.015, h * .52)], (x, y, z), 11)

def shears(W, x, y, z):
    """Pruning shears hung by one handle, blades down."""
    for s in (-1, 1):
        P(I_OLIVE, W, [(x + s * .006, y - .10, z), (x + s * .024, y - .06, z), (x + s * .026, y, z), (x + s * .012, y + .04, z)], .0075, 6, .03); B(BRUSHED, W, (.013, .075, .004), (x + s * .004, y - .135, z + s * .002), (0, 0, s * .10), b=.001)
    C(BRUSHED, W, .009, .018, (x, y - .10, z), n=8)

def glove(W, x, y, z, m, flip=1):
    """A work glove hung by its cuff, fingers down."""
    B(m, W, (.075, .09, .026), (x, y - .10, z), b=.010); B(PLASTIC, W, (.082, .055, .030), (x, y - .035, z), b=.010)
    for k in range(4): B(m, W, (.017, (.062, .074, .07, .055)[k], .020), (x - .029 + k * .0193, y - .175 + (.006, 0, 0, .008)[k], z + .001), (0, 0, (k - 1.5) * .05), b=.006)
    B(m, W, (.018, .06, .02), (x + flip * .047, y - .11, z + .004), (0, 0, flip * .5), b=.006)

def pegs(W, x, y, n, step, z=0.0): B(SLAT, W, (n * step + .02, .05, .02), (x, y, z + .01), b=.005); [C(BRUSHED, W, .006, .055, (x + (k - (n - 1) / 2) * step, y, z + .045), n=8) for k in range(n)]

def bolt_down(F, x, y, w, d): bolts(F, [(x + a * w / 2, y + b * d / 2, .006) for a in (-1, 1) for b in (-1, 1)], .010, .010)

# ------------------------------------------------------------------ side wall bays: x -0.80..0.80, y 1.26..2.40, at most 0.19 deep
Y0, Y1 = 1.26, 2.40; YC, YH = (Y0 + Y1) / 2, Y1 - Y0
def zup(W): return W @ Matrix.Rotation(-math.pi / 2, 4, "X")     # a wall frame turned so that z is up, y into the wall

def shelf(W, x, y, w, d=0.165, lamp=True, hold=True):
    """A shelf on two brackets with a wooden lip and a lamp under it."""
    B(PANEL, W, (w, .018, d), (x, y - .009, d / 2 + .002), b=.004); B(SLAT, W, (w + .006, .045, .014), (x, y + .008, d + .007), b=.004)
    for s in (-1, 1): B(METAL, W, (.014, .11, .012), (x + s * (w / 2 - .09), y - .073, .006), b=0); B(METAL, W, (.012, .016, d - .03), (x + s * (w / 2 - .09), y - .026, d / 2 - .012), b=0); P(METAL, W, [(x + s * (w / 2 - .09), y - .115, .012), (x + s * (w / 2 - .09), y - .03, d * .7)], .005, 6)
    if lamp: B(GREY, W, (w - .26, .014, .035), (x, y - .025, d - .045), b=.004); B(WARM, W, (w - .30, .006, .020), (x, y - .034, d - .045), b=0)
    if hold: P(BRUSHED, W, [(x - w / 2 + .02, y, d - .01), (x - w / 2 + .02, y + .065, d - .01), (x + w / 2 - .02, y + .065, d - .01), (x + w / 2 - .02, y, d - .01)], .0035, 4, .02)

def bay_shelf(W, seed):
    sheet(W, 0, YC, 1.60, YH, PANEL, .022, mid=True); shelf(W, 0, 1.42, 1.50); shelf(W, 0, 1.92, 1.50); F = zup(W); y = lambda d: -d; rd = random.Random(seed)
    seed_tray(F, -.48, y(.085), 1.42, .44, .13, seed); seed_tray(F, .02, y(.085), 1.42, .40, .13, seed + 1, .085)
    for k, (m, bd) in enumerate(((PANEL, I_OLIVE), (PANEL, I_OCHRE), (CLEAR, None), (CLOTH_TEAL, PANEL))): flask(F, .34 + k * .105, y(.08), 1.42, .040, .19 - .02 * (k % 2), m, band=bd)
    for k in range(6):          # seed tins with coloured lids, one gap
        if k == 4: continue
        C(BRUSHED, F, .044, .10, (-.66 + k * .105, y(.085), 1.97), n=14); C((I_OLIVE, I_OCHRE, I_OLIVE, CABLE_BLUE, I_OLIVE, I_OLIVE)[k], F, .046, .018, (-.66 + k * .105, y(.085), 2.028), n=14); Q(PANEL, W, -.66 + k * .105, 1.965, .045, .035, .1302)
    seed_tray(F, .22, y(.085), 1.92, .40, .13, seed + 2, .07); B(CLOTH_SAND, F, (.22, .11, .11), (.58, y(.085), 1.975), b=.02); tag(W, .58, 1.975, "SEED 26", .12, .1405)
    tag(W, -.62, 2.30, "SEEDLINGS", .20, .022); sensor(W, .58, 2.24, "23 C", .022)

def bay_trellis(W, seed):
    """Upright battens behind stretched wires, and beans climbing them."""
    B(CLOTH_SLATE, W, (1.60, YH, .012), (0, YC, .006), b=.003); n = 22
    for k in range(n): B(SLAT, W, (.042, YH - .02, .022), (-.80 + 1.60 * (k + .5) / n, YC, .024), b=0)
    for y in (Y0 + .07, Y1 - .07):
        B(BRUSHED, W, (1.56, .022, .018), (0, y, .085), b=.004)
        for x in (-.74, 0, .74): C(BRUSHED, W, .008, .05, (x, y, .056), n=8); C(BRUSHED, W, .013, .008, (x, y, .097), n=6)
    xs = [-.56 + .28 * k for k in range(5)]
    for x in xs: P(BRUSHED, W, [(x, Y0 + .07, .085), (x, Y1 - .07, .085)], .0022, 4); C(BRUSHED, W, .006, .05, (x, Y1 - .12, .085), "y", 6)
    for y in (1.58, 1.83, 2.08): P(BRUSHED, W, [(-.74, y, .081), (.74, y, .081)], .0018, 4); [B(I_OLIVE, W, (.022, .014, .016), (x, y, .084), b=0) for x in xs]
    for s in (-1, 1): B(BRUSHED, W, (.018, YH - .10, .018), (s * .74, YC, .085), b=.004)
    B(PLASTIC, W, (1.36, .085, .11), (0, 1.318, .100), b=.012); B(SOIL, W, (1.33, .012, .085), (0, 1.360, .100), b=0); tag(W, -.50, 1.315, "CLIMBING BEANS", .24, .1552)       # the trough they grow in
    rd = random.Random(seed)
    for k, x in enumerate(xs): vine(W, x, 1.36, (2.26, 1.95, 2.32, 2.10, 1.70)[(k + seed) % 5], seed * 10 + k)

def bay_fan(W, seed):
    sheet(W, -.42, YC, .74, YH, PANEL, .024); sheet(W, .40, YC + .28, .78, YH - .56, PANEL, .024); fan(W, -.42, 1.88, .27, .024); tag(W, -.42, 1.38, "AIR CIRCULATION", .26, .024)
    grille(W, .40, 2.12, .64, .42, 9, GREY, .024); hatch(W, .40, 1.53, .72, .46, "FILTER"); P(PLASTIC, W, [(-.18, 2.21, .045), (-.02, 2.21, .045), (-.02, 2.44, .045)], .008, 6); C(PLASTIC, W, .016, .04, (-.10, 2.21, .045), "x", 8); B(D_GREEN, W, (.012, .012, .005), (-.68, 1.44, .026), b=0)

def bay_quilt(W, seed, wide=1.12):
    flip = 1 if seed == 1 else -1; x = -flip * (.80 - wide / 2); quilt(W, x, YC, wide, YH, 4, 4, QUILT if seed == 1 else CLOTH_SAND, trim=CLOTH_SAND if seed == 1 else CLOTH_SLATE); s = 1.60 - wide - .02; xs = flip * (.80 - s / 2)
    for a in (-1, 1):
        for k in range(3): C(I_OLIVE, W, .013, .010, (x + a * (wide / 2 - .015), Y0 + .05 + k * (YH - .10) / 2, .025), n=10)
    sheet(W, xs, 2.13, s, .54, GREY, .024); sheet(W, xs, 1.555, s, .59, PANEL, .024, field=True); sensor(W, xs - .09, 2.12, "CO2", .024); dial(W, xs + .10, 2.12, .05, .024, .55); tag(W, xs + .10, 2.03, "LEAF WALL", .12, .024, .028); tag(W, xs, 1.72, "INSULATION", .20, .0342, .032)

def bay_perf(W, seed):
    """Light-return wall: two perforated white sheets either side of a pleated mirror, throwing lamp light back under the leaves."""
    for s in (-1, 1):
        x = s * .545; B(PERF, W, (.50, YH, .022), (x, YC, .035), b=.006); B(METAL, W, (.44, YH - .10, .016), (x, YC, .012), b=.003); bolts(W, corners(x, YC, .50, YH, .047, .03)); bolts(W, [(x + a * .22, YC, .047) for a in (-1, 1)])
    n = 11; ys = [Y0 + YH * k / (2 * n) for k in range(2 * n + 1)]; vs = []
    for k, y in enumerate(ys): vs += [(-.27, y, .022 if k % 2 == 0 else .058), (.27, y, .022 if k % 2 == 0 else .058)]
    _put(BRUSHED, W, vs, [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(2 * n)])
    for s in (-1, 1): B(PANEL, W, (.022, YH, .062), (s * .278, YC, .033), b=.004)
    tag(W, -.62, 2.33, "LIGHT RETURN", .20, .0465)
    if seed % 2: shield_probe(W, .50, 1.62)

def bay_dosing(W, seed):
    """The nutrient board: water comes in, A, B and pH are metered into it through filters, and it leaves by the manifold below."""
    sheet(W, -.26, YC, 1.08, YH, GREY, .02, mid=True); z = .075
    P(BRUSHED, W, [(-.74, 2.27, z), (.20, 2.27, z)], .017, 10); [B(METAL, W, (.03, .05, .065), (x, 2.27, .052), b=.004) for x in (-.72, -.40, -.08, .18)]
    for k, (m, name, v) in enumerate(((CABLE_BLUE, "WATER", .62), (I_OLIVE, "FEED A", .48), (I_OCHRE, "FEED B", .40))):
        x = -.60 + k * .32; low = (1.17, 1.10, 1.03)[k]
        P(m, W, [(x, low, .135), (x, low, .168), (x, 1.28, .168), (x, 1.36, z), (x, 2.27, z)] if k else [(x, low, .135), (x, 1.30, .135), (x, 1.36, z), (x, 2.27, z)], .012, 8, .03); C(BRUSHED, W, .024, .035, (x, 2.27, z), n=8); C(BRUSHED, W, .021, .026, (x, low, .135), "y", 8)
        C(BRUSHED, W, .044, .035, (x, 1.80, z), "y", 14); C(CLEAR, W, .036, .13, (x, 1.715, z), "y", 14); C(m, W, .024, .10, (x, 1.715, z), "y", 10); C(BRUSHED, W, .030, .018, (x, 1.642, z), "y", 12)      # filter bowl
        B(BRUSHED, W, (.05, .065, .05), (x, 1.48, z), b=.008); wheel(W, x, 1.48, z + .062, .042, m); dial(W, x + .085, 2.06, .045, .02, v); P(BRUSHED, W, [(x, 1.98, z), (x + .085, 1.98, z - .02), (x + .085, 2.02, .04)], .005, 6, .02)
        tag(W, x + .10, 1.94, name, .11, .02, .030)
        for y in (1.40, 1.90, 2.17): B(METAL, W, (.05, .018, .062), (x, y, .050), b=0)
    sheet(W, .54, YC, .50, YH, PANEL, .024); screen(W, .54, 2.10, .42, .32, "NUTRIENTS", "list", seed, .024); B(PLASTIC, W, (.30, .20, .05), (.54, 1.73, .049), b=.008)
    for k in range(3): C((D_GREEN, D_GREEN, D_AMBER)[k], W, .009, .006, (.45 + k * .09, 1.79, .076), n=8); C(BRUSHED, W, .017, .02, (.45 + k * .09, 1.71, .084), n=10); B(PANEL, W, (.004, .026, .004), (.45 + k * .09, 1.71, .096), (0, 0, .5 - k * .4), b=0)
    P(PLASTIC, W, [(.54, 1.64, .05), (.54, 1.44, .05), (.20, 1.44, .05), (.20, 1.48, z), (.09, 1.48, z)], .007, 6, .04); tag(W, .54, 1.34, "DOSING CONTROL", .26, .024)
    P(CABLE_BLUE, W, [(-.74, 2.27, z), (-.785, 2.27, z), (-.785, 2.44, z)], .013, 8, .03)

def bay_status(W, seed):
    """By the door: what is growing, the logbook, gloves and shears."""
    sheet(W, 0, YC, 1.60, YH, PANEL, .022, mid=True); B(METAL, W, (.86, .56, .02), (-.30, 2.05, .032), b=.005); screen(W, -.30, 2.05, .82, .52, "CROP STATUS   24 PLOTS", "bars", seed, .042); screen(W, .42, 2.17, .40, .28, "AIR AND LIGHT", "graph", seed + 3, .022)
    tag(W, .42, 1.98, "HARVEST FRIDAY", .30, .022, .045, CLOTH_SAND); pegs(W, .47, 1.80, 5, .12, .022); [glove(W, .23 + k * .12, 1.795, .085 + .012 * k, CLOTH_SAND, 1 if k else -1) for k in (0, 1)]; shears(W, .59, 1.75, .085)
    P(I_OLIVE, W, [(.71 + .045 * math.sin(a / 2), 1.72 + .055 * math.cos(a / 2), .07 + .002 * a) for a in range(0, 26)], .004, 5)       # a coil of garden wire
    B(SLAT, W, (.46, .018, .16), (-.45, 1.50, .10), b=.004); B(METAL, W, (.42, .05, .014), (-.45, 1.47, .029), b=.003); B(CLOTH_TEAL, W, (.24, .026, .135), (-.50, 1.523, .10), b=.004); B(PANEL, W, (.225, .018, .125), (-.495, 1.524, .108), b=.001); label(zup(W), "LOG", -.50, -.10, 1.5366, .035, PANEL)
    P(PLASTIC, W, [(-.32, 1.515, .10), (-.27, 1.515, .13)], .005, 6); tag(W, -.45, 1.415, "LOGBOOK", .15, .022); P(PLASTIC, W, [(-.60, 2.32, .055), (-.60, 2.375, .055), (-.60, 2.375, .03), (-.60, 2.44, .03)], .007, 6, .02); B(HULL2, W, (.17, .30, .05), (.02, 1.52, .047), b=.010); B(PLASTIC, W, (.045, .20, .04), (-.03, 1.54, .088), b=.012); P(PLASTIC, W, [(-.03, 1.44, .09), (-.03, 1.33, .08), (.04, 1.33, .07), (.05, 1.385, .06)], .005, 6, .03); [B(PLASTIC, W, (.016, .016, .006), (.035 + a * .026, 1.58 - b * .028, .074), b=.002) for a in range(2) for b in range(4)]; tag(W, .02, 1.33, "INTERCOM", .10, .022, .026)

# ------------------------------------------------------------------ the room
def build(f, w, L, spring, apex, labels):
    vs = bays(L); inner = lambda u: arch_height(w, spring, apex, u)
    floor(f, w, L); structure(f, w, L, spring, apex, vs, inner); spine(f, L, vs, inner); walls(f, w, L, vs)
    shed_wall(f, w, L, spring, apex, inner); door_wall(f, w, L, spring, apex, inner); flush()

def on_arch(f, w, spring, apex, u, v):
    """A frame lying on the vault at u: x along the arch, y along the vault, z into the room."""
    h = lambda q: arch_height(w, spring, apex, q); e = .004; t = Vector((2 * e, 0, h(u + e) - h(u - e))).normalized(); y = Vector((0, 1, 0)); n = t.cross(y)
    if n.z > 0: y = -y; n = -n
    return f @ Matrix.Translation((u, v, h(u))) @ Matrix((t, y, n)).transposed().to_4x4()

def floor(f, w, L):
    """A grated walkway over a drain, pale resin planks beside it, deck under the beds."""
    B(RUBBER, f, (2 * w, L, .03), (0, L / 2, -.085), b=0); g = .40; n = 10; p = (L - .22) / n; rd = random.Random(4)
    for s in (-1, 1): B(BRUSHED, f, (.03, L - .20, .045), (s * (g + .018), L / 2, -.0235), b=.004)
    P(PLASTIC, f, [(-.18, .1, -.052), (-.18, L - .2, -.052)], .015, 6); P(CABLE_BLUE, f, [(.20, .1, -.054), (.20, L - .2, -.054)], .011, 6)       # drain and feed seen through the slots
    for k in range(n):
        a = .11 + k * p; m = 15; q = (p - .03) / m; B(METAL, f, (2 * g - .01, .026, .034), (0, a + .013, -.018), b=.003)
        for j in range(m): B(GREY, f, (2 * g - .012, q * .52, .030), (0, a + .03 + (j + .5) * q, -.0165), b=0)
        for x in (-g + .02, 0, g - .02): B(METAL, f, (.022, p - .03, .020), (x, a + p / 2, -.036), b=0)
    m = 8; q = (9.70 - 1.70) / m
    for s in (-1, 1):
        for k in range(m):      # beside the walkway
            c = 1.70 + (k + .5) * q; odd = (k * 3 + (s > 0) * 2) % 7 == 3; B(GREY if odd else FLOOR, f, (.875, q - .010, .034), (s * .879, c, -.017), b=.004)
            bolts(f, [(s * (.879 + a * .40), c + b * (q / 2 - .04), -.0005) for a in (-1, 1) for b in (-1, 1)], .010, .004)
            if odd:             # a lift-out drain cover
                B(PLASTIC, f, (.30, .30, .004), (s * .86, c, .0005), b=0)
                for j in range(7): B(BRUSHED, f, (.27, .020, .006), (s * .86, c - .12 + j * .04, .0045), b=.0015)
            if k % 2: B(AMBER, f, (.014, .16, .005), (s * 1.262, c, .001), b=0)
        for v0, v1, cut in ((.0, 1.69, 2), (9.71, L, 2)):       # the open floor at both ends
            for i in range(cut):
                x0, x1 = .442 + i * (w - .45) / cut, .442 + (i + 1) * (w - .45) / cut; B(FLOOR if (i + (s > 0)) % 2 or v0 else GREY, f, (x1 - x0 - .008, v1 - v0 - .008, .034), (s * (x0 + x1) / 2, (v0 + v1) / 2, -.017), b=.004)
        B(DECK, f, (w - 1.33, 8.0, .034), (s * (1.325 + w) / 2, 5.70, -.019), b=0); B(I_OLIVE, f, (.030, 7.98, .004), (s * .475, 5.70, .0010), b=0)
    F = f @ Matrix(((-1, 0, 0, 0), (0, -1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))       # lettering read on the way in
    label(F, "BED A", .88, -9.30, .0012, .15, I_OLIVE); label(F, "BED B", -.88, -9.30, .0012, .15, I_OLIVE)
    for a in (-1, 1): B(BRUSHED, f, (.22, .22, .006), (a * 2.3, 10.10, .001), b=.002); C(PLASTIC, f, .075, .004, (a * 2.3, 10.10, .0045), n=16); R(BRUSHED, f, .045, .004, (a * 2.3, 10.10, .006), seg=14, n=4)

def structure(f, w, L, spring, apex, vs, inner):
    """Ribs, glazing bars, purlins, shades and the lamp rails."""
    prof = arch(w - .004, spring, apex - .004, steps=22)
    for v in vs:
        rib_arch(f, v, w, spring, apex, holes=False)
        for u in (-2.75, -.95, .95, 2.75):      # bolted splices
            A = on_arch(f, w, spring, apex, u, v); B(METAL, A, (.26, .115, .010), (0, 0, .107), b=.003); bolts(A, [(a, b, .115) for a, b in ((-.09, -.036), (.09, .036))], .010, .008)
    for i, (a, b) in enumerate(zip(vs, vs[1:])):
        for q in (1 / 3, 2 / 3):                # slim glazing bars on the facets of the glass
            v = a + (b - a) * q; path = []
            for k, (u, z) in enumerate(prof):
                p0, p1 = prof[max(0, k - 1)], prof[min(22, k + 1)]; t = Vector((p1[0] - p0[0], 0, p1[1] - p0[1])).normalized(); side = Vector((0, 1, 0)); path.append((Vector((u, v, z)), side, t.cross(side).normalized()))
            sweep("Glazing bar", PANEL, f, [(-.024, 0), (.024, 0), (.010, .042), (-.010, .042)], path)
        m, d = (a + b) / 2, b - a - .03
        for k in (1, 4, 7, 15, 18, 21):         # purlins between the rib webs
            u, z = prof[k]; A = on_arch(f, w, spring, apex, u, m); B(METAL if k in (4, 18) else PANEL, A, (.042, d - .11, .036), (0, 0, .062 if k not in (1, 21) else .03), b=0)
            for s in (-1, 1): B(METAL, A, (.075, .05, .012), (0, s * (d / 2 - .075), .084 if k not in (1, 21) else .052), b=0)
        for s in (-1, 1):       # a roller shade over each bay's glass, a few drawn part of the way up
            u = 3.355; A = on_arch(f, w, spring, apex, s * u, m); z = .072; C(PANEL, A, .040, d - .20, (0, 0, z), "y", 12)
            for q in (-1, 1): B(METAL, A, (.105, .014, .125), (0, q * (d / 2 - .09), .058), b=0)
            C(PLASTIC, A, .022, .05, (0, d / 2 - .058, z), "y", 10)
            drawn = {(0, 1): .85, (2, -1): 1.05, (3, 1): .55, (5, -1): .75}.get((i, s), 0)
            if drawn:
                pts = [(3.355, inner(3.355))]; n = 14
                for k in range(1, n + 1): q = 3.355 - drawn * (k / n) ** 1.25; pts.append((q, inner(q)))
                vs_ = []
                for q, zz in pts: M = on_arch(f, w, spring, apex, s * q, m); c = f.inverted() @ (M @ Vector((0, 0, .100))); vs_ += [c + Vector((0, y, 0)) for y in (-d / 2 + .12, d / 2 - .12)]
                fs = [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(n)]; _put(FABRIC, f, vs_, fs); _put(FABRIC, f, [p + Vector((0, 0, .003)) for p in vs_], [q[::-1] for q in fs])
                M = on_arch(f, w, spring, apex, s * pts[-1][0], m); B(BRUSHED, M, (.028, d - .20, .020), (0, 0, .100), b=.005)
                for y in (-d / 2 + .13, d / 2 - .13): C(PLASTIC, M, .014, .055, (0, y, .073), n=8)      # clips on the glass
    for s in (-1, 1):       # the rail the grow lamps hang from, on rods from the ribs
        u = s * 2.3; B(BRUSHED, f, (.042, L - .30, .046), (u, L / 2, 3.325), b=.004); B(PLASTIC, f, (.018, L - .34, .004), (u, L / 2, 3.3005), b=0)
        for v in vs:
            top = inner(2.3) - .115
            for q in (-.06, .06): C(BRUSHED, f, .005, top - 3.345 + .02, (u + q, v, (top + 3.345) / 2 + .005), n=6)
            B(METAL, f, (.17, .045, .010), (u, v, 3.354), b=0); bolts(f, [(u + q, v, 3.363) for q in (-.06, .06)], .010, .008)
            B(METAL, f, (.17, .05, .010), (u, v, top - .005), (0, s * math.atan2(inner(2.2) - inner(2.4), .2), 0), b=0)
        B(GREY, f, (.13, .15, .10), (u, 9.66, 3.252), b=.008); B(D_GREEN, f, (.012, .012, .004), (u + .04, 9.61, 3.200), b=0); C(PLASTIC, f, .014, .03, (u, 9.63, 3.193), n=8)      # where the lamps are plugged in
        P(PLASTIC, f, [(u - s * .065, 9.62, 3.26), (u - s * .12, 9.45, 3.30), (u - s * .12, 9.22, 3.42), (s * 1.9, 9.20, inner(1.9) - .13), (s * 1.3, 9.20, inner(1.3) - .13), (s * .52, 9.20, inner(.5) - .12), (.42, 9.20, 3.70)]
          if s > 0 else [(u + .065, 9.62, 3.26), (u + .12, 9.45, 3.30), (u + .12, 9.22, 3.42), (-1.9, 9.20, inner(1.9) - .13), (-1.3, 9.20, inner(1.3) - .13), (-.5, 9.20, 3.80), (.36, 9.20, 3.80), (.42, 9.20, 3.71)], .008, 6)
        m = u + s * .055; P(CABLE_BLUE, f, [(m, .5, 3.318), (m, L - .6, 3.318)], .011, 8)       # misting line
        for k in range(9):
            v = .7 + k * 1.16; C(BRUSHED, f, .012, .022, (m, v, 3.303), n=6); C(I_OLIVE, f, .005, .018, (m, v, 3.284), n=6, r2=.010)
            if k % 3 == 1: B(PLASTIC, f, (.08, .016, .030), (u + s * .030, v + .10, 3.32), b=0)
        route = [(-.36, 7.41, 3.715), (-.36, 7.41, 3.80), (-.8, 7.41, inner(.8) - .115), (-1.4, 7.41, inner(1.4) - .125), (-1.9, 7.41, inner(1.9) - .13), (-2.30, 7.41, inner(2.3) - .16), (-2.355, 7.41, 3.318)] if s < 0 else \
                [(-.36, 7.41, 3.80), (.55, 7.41, 3.80), (.9, 7.41, inner(.9) - .115), (1.4, 7.41, inner(1.4) - .125), (1.9, 7.41, inner(1.9) - .13), (2.30, 7.41, inner(2.3) - .16), (2.355, 7.41, 3.318)]
        P(CABLE_BLUE, f, route, .010, 8)

def spine(f, L, vs, inner):
    """The service spine under the crown: lamps between two rails, a cable tray on one side, water and CO2 on the other."""
    for s in (-1, 1): B(METAL, f, (.034, L - .04, .070), (s * .225, L / 2, 3.745), b=.005); B(PANEL, f, (.006, L - .06, .030), (s * .2435, L / 2, 3.745), b=0)
    for v in vs:
        B(METAL, f, (1.10, .050, .012), (0, v, 3.789), b=.003); bolts(f, [(x, v, 3.7815) for x in (-.50, .52)], .010, .008)
        for x in (.32, .50): C(BRUSHED, f, .005, .11, (x, v, 3.735), n=6)
        B(METAL, f, (.24, .030, .010), (.41, v, 3.682), b=.003); B(METAL, f, (.15, .024, .10), (-.375, v, 3.737), b=.004)
    def lamp(a, b):         # two diffusers in a shallow trough, with end caps
        m, d = (a + b) / 2, b - a; B(GREY, f, (.41, d, .035), (0, m, 3.742), b=.006); B(PANEL, f, (.06, d - .02, .030), (0, m, 3.716), b=.008)
        for s in (-1, 1): B(WARM, f, (.105, d - .06, .012), (s * .100, m, 3.7185), b=0); B(PLASTIC, f, (.40, .018, .046), (0, m + s * d / 2, 3.728), b=0)
    D = lambda v: f @ Matrix(((1, 0, 0, 0), (0, -1, 0, v), (0, 0, -1, 3.715), (0, 0, 0, 1)))       # looking up
    for i, (a, b) in enumerate(zip(vs, vs[1:])):
        a += .06; b -= .06; m = (a + b) / 2
        if i in (1, 4): lamp(a, m - .34); lamp(m + .34, b); fan(D(m), 0, 0, .23, 0, METAL)
        elif i == 3: lamp(5.93, b)
        else: lamp(a, b)
    v = 5.70; B(METAL, f, (.41, .30, .030), (0, v, 3.735), b=.006); C(METAL, f, .075, .05, (0, v, 3.70), n=18, r2=.085); C(BRUSHED, f, .013, .97, (0, v, 3.20), n=10); C(PLASTIC, f, .050, .04, (0, v, 2.765), n=16, r2=.02)       # carries the slow ceiling fan that the game turns
    C(PLASTIC, f, .070, .10, (0, v, 2.70), n=18); C(BRUSHED, f, .072, .012, (0, v, 2.70), n=18); C(PLASTIC, f, .055, .045, (0, v, 2.625), n=16)
    for x in (.31, .51): B(BRUSHED, f, (.010, L - .10, .050), (x, L / 2, 3.710), b=0)
    for k in range(int(L / .30)): B(BRUSHED, f, (.20, .022, .008), (.41, .15 + k * .30, 3.691), b=0)
    for k, (m, r) in enumerate(((PLASTIC, .013), (CABLE_BLUE, .009), (PLASTIC, .010), (CABLE_RED, .009), (PLASTIC, .013))): P(m, f, [(.342 + k * .034, .08, 3.695 + r), (.342 + k * .034, L * .3, 3.695 + r), (.338 + k * .035, L * .6, 3.697 + r), (.342 + k * .034, L - .10, 3.695 + r)], r, 6)
    P(CABLE_BLUE, f, [(-.36, .4, 3.715), (-.36, L - .07, 3.715)], .014, 8); C(BRUSHED, f, .020, .03, (-.36, .4, 3.715), "y", 8); P(COPPER, f, [(-.42, .4, 3.715), (-.42, L - .07, 3.715)], .009, 8)
    for v in (1.0, 2.8, 4.6, 6.4, 8.2, 10.0): C(BRUSHED, f, .012, .035, (-.42, v, 3.698), n=8); C(COPPER, f, .004, .03, (-.42, v, 3.668), n=6, r2=.009)

def walls(f, w, L, vs):
    kinds = {(1, 0): (bay_fan, 1), (1, 1): (bay_perf, 2), (1, 2): (bay_dosing, 7), (1, 3): (bay_trellis, 3), (1, 4): (bay_quilt, 1), (1, 5): (bay_shelf, 11),
             (-1, 0): (bay_perf, 3), (-1, 1): (bay_trellis, 6), (-1, 2): (bay_shelf, 31), (-1, 3): (bay_quilt, 2), (-1, 4): (bay_fan, 4), (-1, 5): (bay_status, 5)}
    for s in (-1, 1):
        for i, (a, b) in enumerate(zip(vs, vs[1:])):
            W = side_wall(f, w, s, (a + b) / 2); d = b - a - .17
            B(PLASTIC, W, (d, .09, .020), (0, .045, .010), b=0); sheet(W, 0, .49, d, .76, PANEL, .026, field=i in (0, 5), mid=True); B(GREY, W, (d, .325, .012), (0, 1.055, .006), b=0); B(I_OLIVE, W, (d, .022, .030), (0, 1.236, .015), b=0)
            fn, seed = kinds[s, i]; fn(W, seed)
            B(PLASTIC, W, (d, .022, .012), (0, 2.425, .006), b=0)
            # Behind the gutter: a printed upstand, then the flashing that brings the drips off the glass into it.
            B(PANEL, W, (d, .26, .030), (0, 2.585, .018), b=0); B(BRUSHED, W, (d, .15, .005), (0, 2.655, .085), (math.radians(38), 0, 0), b=0)
            B(GREY, W, (d - .10, .020, .040), (0, 2.462, .135), b=0); B(WARM, W, (d - .14, .007, .024), (0, 2.450, .135), b=0)     # a lamp under the gutter that washes the wall
        # The gutter: an open channel in brackets on the ribs.
        x = lambda q: s * (w - q); o = .150
        sec = [(-.044, .0), (.044, .0), (.044, .080), (.036, .080), (.036, .008), (-.036, .008), (-.036, .080), (-.044, .080)]
        side = Vector((1, 0, 0)); sweep("Gutter", BRUSHED, f, sec, [(Vector((x(o), v, 2.476)), side, Vector((0, 0, 1))) for v in (.25, L - .20)])
        for v in vs[1:-1] + [.32, L - .28]: B(METAL, f, (.10, .035, .010), (x(o), v, 2.471), b=0); B(METAL, f, (.010, .035, .12), (x(o - .052), v, 2.515), b=0)
        # Down pipes on alternate ribs, into the condensate line along the wall.
        for v in (vs[1], vs[3], vs[5]):
            P(BRUSHED, f, [(x(o), v + .0, 2.470), (x(o), v, 2.36), (x(.122), v, 2.28), (x(.122), v, .95)], .013, 8); C(BRUSHED, f, .022, .03, (x(o), v, 2.458), n=10); C(BRUSHED, f, .020, .035, (x(.122), v, .975), n=8)
            for z in (1.34, 1.80, 2.20): B(METAL, f, (.030, .05, .016), (x(.110), v, z), b=0)
        P(HULL2, f, [(x(.122), .42, .94), (x(.122), 9.30, .94)], .019, 10); C(HULL2, f, .024, .03, (x(.122), 9.30, .94), "y", 10)
        if s > 0:       # nutrient manifold: comes round the corner from the door wall and ends at the last bay
            for k, (m, z) in enumerate(((I_OCHRE, 1.03), (I_OLIVE, 1.10), (CABLE_BLUE, 1.17))):
                P(m, f, [(3.02 + k * .045, L - .075, 3.02 + .045 * k), (3.02 + k * .045, L - .075, z), (x(.135), L - .075, z), (x(.135), .85, z)], .0145, 8, .05); C(BRUSHED, f, .022, .03, (x(.135), .93, z), "y", 8)
            B(METAL, f, (.055, .07, .20), (x(.135), 1.02, 1.10), b=.008); tag(side_wall(f, w, s, 1.02), 0, 1.10, "FLUSH", .055, .1635, .03)
            for i, v in enumerate((3.0, 5.2, 7.6)):     # a valved drop from each line down behind the bed
                z, m = ((1.03, I_OCHRE), (1.10, I_OLIVE), (1.17, CABLE_BLUE))[i]; q = (.135, .135, .135)[i]; C(BRUSHED, f, .023, .04, (x(q), v, z), "y", 8); W = side_wall(f, w, s, v); wheel(W, 0, z, .185, .030, m); P(m, W, [(0, z, .135), (.05, z - .03, .165), (.05, .93, .165), (.05, .86, .185)], .009, 6, .03)
        else:           # an air pipe with a row of outlets, fed by the air handler
            P(PERF, f, [(x(.145), .60, 1.10), (x(.145), 9.35, 1.10)], .043, 12); C(GREY, f, .047, .03, (x(.145), 9.35, 1.10), "y", 12)
            for k in range(21): C(PLASTIC, f, .010, .004, (x(.145 + .0425), .9 + k * .40, 1.10), "x", 6)
            for v in vs[1:-1]: C(GREY, f, .047, .035, (x(.145), v, 1.10), "y", 12)
            tag(side_wall(f, w, s, 4.62), 0, 1.19, "AIR UNDER LEAVES", .24, .0125, .030)
            P(CABLE_BLUE, f, [(-2.46, L - .063, 1.15), (-2.46, L - .063, 1.055), (x(.135), L - .063, 1.055), (x(.135), 10.05, 1.055), (x(.135), 9.95, 1.17), (x(.135), 9.55, 1.17), (x(.135), 9.55, .93), (-3.125, 9.55, .875)], .0125, 8, .05)
        if s > 0: P(CABLE_BLUE, f, [(x(.135), 9.55, 1.17), (x(.150), 9.55, .93), (3.125, 9.55, .875)], .0125, 8, .05); C(BRUSHED, f, .022, .04, (x(.135), 9.55, 1.17), "y", 8)
        wheel(side_wall(f, w, s, 9.55), 0, 1.06, .185, .032, CABLE_BLUE); B(BRUSHED, f, (.045, .045, .06), (x(.140), 9.55, 1.06), b=.007)
        for v in vs[1:-1]:      # one clamp block on each rib for all the lines
            if s > 0: B(METAL, f, (.022, .05, .23), (x(.111), v, 1.10), b=.003); [B(PLASTIC, f, (.040, .035, .014), (x(.135), v, z + .022), b=0) for z in (1.03, 1.10, 1.17)]
        for i, v in enumerate(vs[1:-1]): W = side_wall(f, w, s, v); tag(W, 0, 1.62, "%s%d" % ("B" if s > 0 else "A", i + 1), .062, .1345 if i % 2 == 0 else .100, .062, I_OLIVE, PANEL)       # on the down pipe where there is one

def arch_panel(f, v, face, u0, u1, z0, inner, m=None, z1=None, d=0.028, gap=0.012, cell=.20):
    """A flat panel on an end wall, its top cut to the arch (or at z1)."""
    n = max(4, math.ceil((u1 - u0) / cell)); us = [u0 + gap / 2 + (u1 - u0 - gap) * k / n for k in range(n + 1)]; top = [(u, min(inner(u) - .02, z1 or 9)) for u in us]; nr = max(2, math.ceil((max(z for _, z in top) - z0) / cell)); e = .007
    # The face is a grid, so that the baked shade runs smoothly over it; the edge follows the same points.
    grid = [[(u, z0 + (z - z0) * j / nr) for u, z in top] for j in range(nr + 1)]; idx = lambda j, i: j * (n + 1) + i
    rim = [(0, i) for i in range(n)] + [(j, n) for j in range(nr)] + [(nr, i) for i in range(n, 0, -1)] + [(j, 0) for j in range(nr, 0, -1)]
    pull = lambda j, i: (grid[j][i][0] + (e if i == 0 else -e if i == n else 0), v + face * d, grid[j][i][1] + (e if j == 0 else -e if j == nr else 0))
    vs = [pull(j, i) for j in range(nr + 1) for i in range(n + 1)]; m0 = len(vs); q = len(rim); vs += [(grid[j][i][0], v + face * (d - e), grid[j][i][1]) for j, i in rim] + [(grid[j][i][0], v + face * .004, grid[j][i][1]) for j, i in rim]
    fs = [(idx(j, i), idx(j, i + 1), idx(j + 1, i + 1), idx(j + 1, i)) for j in range(nr) for i in range(n)] + [(idx(*rim[k]), m0 + k, m0 + (k + 1) % q, idx(*rim[(k + 1) % q])) for k in range(q)] + [(m0 + k, m0 + q + k, m0 + q + (k + 1) % q, m0 + (k + 1) % q) for k in range(q)]
    if face > 0: fs = [x[::-1] for x in fs]
    _put(m or PANEL, f, vs, fs)
    W = wall(f, (0, v, 0), (0, face, 0)); s = -face; bolts(W, [(s * u, z, d + .002) for u, z in ((us[0] + .035, z0 + .035), (us[-1] - .035, z0 + .035), (us[0] + .035, top[0][1] - .06), (us[-1] - .035, top[-1][1] - .06))])

def arch_band(f, w, spring, apex, v, face, m, off=0.22, wide=0.05, low=2.6):
    """A thin colour band following the arch on an end wall."""
    path = []; pts = [(u, z) for u, z in arch(w - off, spring, apex - off, steps=30) if z > low]
    for k, (u, z) in enumerate(pts): a, b = pts[max(0, k - 1)], pts[min(len(pts) - 1, k + 1)]; t = Vector((b[0] - a[0], 0, b[1] - a[1])).normalized(); path.append((Vector((u, v + face * .034, z)), t.cross(Vector((0, 1, 0))), Vector((0, face, 0))))
    sweep("Arch band", m, f, [(-wide / 2, -.004), (wide / 2, -.004), (wide / 2, .004), (-wide / 2, .004)], path)

def shed_wall(f, w, L, spring, apex, inner):
    """Behind the tool shed: a big 04 over it, the air handler on the left hand, the condensate tank on the other."""
    e = 3.44
    for u0, u1, z0 in ((-e, -2.55, .95), (-2.55, -1.62, .95), (-1.62, -.55, 2.42), (-.55, .55, 2.42), (.55, 1.62, 2.42), (1.62, 2.55, .95), (2.55, e, .95)): arch_panel(f, 0, 1, u0, u1, z0, inner, cell=.12 if u0 == 1.62 else .20)
    for s in (-1, 1): arch_panel(f, 0, 1, *sorted((s * 1.62, s * e)), .10, inner, z1=.94, cell=.40); B(PLASTIC, f, (1.82, .02, .09), (s * 2.53, .012, .05), b=.003)
    arch_band(f, w, spring, apex, 0, 1, I_OLIVE); W = end_face(f, L, 0); label(W, "04", 0, 3.10, .030, .86, I_OLIVE); B(I_OLIVE, W, (2.9, .035, .006), (0, 2.60, .031), b=.001); label(W, "GREENHOUSE", -1.13, 2.70, .030, .075, PLASTIC); label(W, "2 BEDS   24 PLOTS", 1.10, 2.70, .030, .055, PLASTIC)
    grille(W, -1.30, 3.12, .62, .36, 8, GREY, .028); grille(W, 1.30, 3.12, .62, .36, 8, GREY, .028)
    # Air handler, -u corner (x = -u on this wall).
    x = 2.52; fbox("Bench body air handler", PANEL, (1.30, 1.62, .40), W, (x, .90, .235), bevel=.018); B(PLASTIC, W, (1.24, .09, .37), (x, .045, .22), b=.004)
    for q in (-1, 1): B(METAL, W, (.022, 1.63, .024), (x + q * .642, .90, .430), b=.004)
    grille(W, x - .31, .72, .56, 1.00, 16, GREY, .436); hatch(W, x + .32, .50, .56, .58, "FILTER", z=.436); fan(W, x + .32, 1.17, .22, .436); tag(W, x - .31, 1.33, "RETURN AIR", .22, .436); screen(W, x - .31, 1.50, .34, .20, "AIR 04", "graph", 8, .436)
    B(GREY, W, (.60, .20, .30), (x + .20, 1.81, .22), b=.012); B(METAL, W, (.64, .03, .34), (x + .20, 1.725, .22), b=.005); C(BRUSHED, W, .115, .10, (x + .20, 1.95, .22), "y", 20)       # plenum and flue up to the roof louvre
    P(BRUSHED, W, [(x + .20, 1.96, .22), (x + .20, 2.36, .22), (x + .20, 2.36, .03)], .10, 18, .16); R(METAL, W, .102, .012, (x + .20, 2.36, .034), seg=22); R(METAL, W, .102, .010, (x + .20, 2.05, .22), "y", 22)
    P(PERF, f, [(-3.12, .34, 1.72), (-3.12, .34, 1.95), (-3.355, .40, 1.95), (-3.355, .55, 1.60), (-3.355, .60, 1.10), (-3.355, .70, 1.10)], .043, 12, .12); C(GREY, f, .058, .03, (-3.12, .34, 1.73), n=14)
    P(HULL2, f, [(-3.378, .42, .94), (-3.378, .30, .94), (-3.16, .30, .94)], .019, 10, .05)
    # Condensate recovery, +u corner.
    F = f @ Matrix.Translation((2.72, .40, 0)); fbox("Bench plinth tank", GREY, (.96, .62, .10), F, (-.02, 0, .05), bevel=.012); r = .27
    turn(F, "Drum condensate", PANEL, [(0, .115), (r * .8, .115), (r, .16), (r, 1.16), (r * .93, 1.23), (r * .6, 1.29), (r * .3, 1.31), (0, 1.31)], (.12, 0, 0), 28); C(METAL, F, r * .84, .03, (.12, 0, .108), n=24); C(GREY, F, .085, .03, (.12, 0, 1.322), n=16); C(BRUSHED, F, .03, .05, (.12, 0, 1.35), n=10)
    for z in (.34, .98): R(BRUSHED, F, r + .002, .009, (.12, 0, z), seg=28, n=4); B(BRUSHED, F, (.05, .10, .035), (.12, -.30, z), b=.005)
    turn(F, "Tank band", I_OLIVE, [(r * 1.004, .80), (r * 1.004, .90)], (.12, 0, 0), 28); T = wall(F, (.12, r + .004, 0), (0, 1, 0)); label(T, "WATER", 0, .85, -.003, .07, PANEL, fit=.20)
    P(CLEAR, F, [(-.05, .235, .30), (-.05, .285, .30), (-.05, .285, 1.05), (-.05, .235, 1.05)], .012, 8, .03); C(WATER, F, .007, .42, (-.05, .285, .52), n=6); dial(T, .12, 1.06, .042, -.012, .7)
    B(PLASTIC, F, (.17, .26, .14), (-.34, .06, .20), b=.014); C(CABLE_BLUE, F, .062, .20, (-.34, .02, .33), "y", 16); C(BRUSHED, F, .066, .02, (-.34, .13, .33), "y", 16); [C(CABLE_BLUE, F, .070, .010, (-.34, -.06 + q * .03, .33), "y", 16) for q in range(6)]
    P(BRUSHED, F, [(-.10, .06, .22), (-.28, .06, .22)], .016, 8); P(CABLE_BLUE, F, [(-.34, .17, .33), (-.34, .24, .33), (-.34, .24, 1.50), (.40, .24, 1.50), (.645, .24, 1.50), (.645, .24, 1.17), (.645, .85, 1.17)], .0145, 8); wheel(wall(F, (-.34, .24, 0), (0, 1, 0)), 0, .90, .055, .035, CABLE_BLUE)
    P(HULL2, f, [(3.378, .42, .94), (3.378, .40, .94), (3.378, .40, 1.42), (2.95, .40, 1.42), (2.95, .40, 1.27)], .019, 10, .05)
    tag(W, -2.05, 1.50, "WATER RECOVERY", .30, .028, .05); quilt(W @ Matrix.Translation((0, 0, .028)), -2.09, 2.04, .80, .72, 3, 3, trim=CLOTH_SAND)

def door_wall(f, w, L, spring, apex, inner):
    """The hub door's wall: tanks and gas on one side, a potting bench with a tap on the other, the feed lines over the top."""
    W = end_face(f, L, 1); e = 3.44
    for u0, u1, z0 in ((-e, -2.30, .95), (-2.30, -1.21, .95), (-1.21, 0, 2.60), (0, 1.21, 2.60), (1.21, 2.30, .95), (2.30, e, .95)): arch_panel(f, L, -1, u0, u1, z0, inner, cell=.12 if abs(u0 + u1) > 3 else .20)
    for s in (-1, 1): arch_panel(f, L, -1, *sorted((s * 1.21, s * e)), .10, inner, z1=.94, cell=.40); B(PLASTIC, f, (2.20, .02, .09), (s * 2.32, L - .012, .05), b=.003)
    arch_band(f, w, spring, apex, L, -1, I_OLIVE)
    # Feed lines: from the tanks, over the door and away to the manifold.
    for k, m in enumerate((I_OCHRE, I_OLIVE, CABLE_BLUE)):
        z = 3.02 + .045 * k; u = -2.42 - .30 * (2 - k); P(m, f, [(u, L - .075, 1.36), (u, L - .075, z), (3.02 + k * .045, L - .075, z), (3.02 + k * .045, L - .075, z - .12)], .0145, 8, .05)
    for u in (-1.55, -.85, .85, 1.55, 2.35): B(METAL, W, (.030, .17, .055), (u, 3.065, .053), b=.004)
    for z in (1.45, 1.95, 2.55): B(METAL, W, (.17, .030, .055), (3.065, z, .053), b=.004)
    P(CABLE_BLUE, f, [(-1.0, L - .075, 3.11), (-1.0, L - .075, 3.40), (-.36, L - .075, 3.40), (-.36, L - .075, 3.715), (-.36, L - .12, 3.715)], .012, 8, .05); C(BRUSHED, f, .021, .04, (-1.0, L - .075, 3.11), "x", 8)
    # Power: down from the cable tray to the board.
    for k, m in enumerate((PLASTIC, PLASTIC, CABLE_BLUE, CABLE_RED)): P(m, f, [(.36 + k * .034, L - .11, 3.705), (.36 + k * .034, L - .042, 3.66), (.36 + k * .034, L - .042, 3.42 - .024 * (3 - k)), (1.52 + k * .026, L - .042, 3.42 - .024 * (3 - k)), (1.52 + k * .026, L - .042, 2.58)], .008, 6, .05)
    hatch(W, 1.56, 2.36, .40, .40, "POWER 04", GREY, .028); plan_board(W, 2.42, 2.13, .028)
    bench(f, W, L); supply(f, W, L)

def plan_board(W, x, y, z):
    """The planting plan: a white board in a wooden frame, a week to a column and a crop to a row, with magnets for what is due."""
    w, h = .84, .58; B(PANEL, W, (w, h, .014), (x, y, z + .007), b=.002); t = z + .0152; rd = random.Random(12)
    for a in (-1, 1): B(SLAT, W, (.026, h + .026, .026), (x + a * w / 2, y, z + .013), b=.004); B(SLAT, W, (w - .026, .026, .026), (x, y + a * h / 2, z + .013), b=.004)
    label(W, "PLANTING PLAN", x - w / 2 + .04, y + .225, t - .0012, .044, PLASTIC, "LEFT"); label(W, "WEEKS 27-34", x + w / 2 - .04, y + .225, t - .0012, .030, I_OLIVE, "RIGHT"); x0, y0, cw, rh = x - w / 2 + .21, y + .165, .072, .074
    for k in range(9): Q(GREY, W, x0 + k * cw, y0 - 2.5 * rh, .003, 5 * rh, t)
    for j in range(6): Q(GREY, W, x, y0 - j * rh, w - .08, .003, t + .0008)
    for j, (name, a, n, m) in enumerate((("LETTUCE", 0, 3, I_OLIVE), ("TOMATO", 1, 6, CABLE_RED), ("MELON", 2, 6, I_OCHRE), ("BEANS", 0, 5, CLOTH_TEAL), ("SEED", 5, 3, CLOTH_SAND))):
        cy = y0 - (j + .5) * rh; label(W, name, x - w / 2 + .04, cy, t - .0012, .026, PLASTIC, "LEFT"); Q(m, W, x0 + (a + n / 2) * cw, cy, n * cw - .012, .026, t + .0014); C(BRUSHED if j % 2 else PLASTIC, W, .011, .008, (x0 + (a + n - .3) * cw, cy, t + .005), n=10)
    B(BRUSHED, W, (.30, .006, .035), (x + .20, y - h / 2 - .008, z + .040), b=0); [C(m, W, .006, .11, (x + .13 + k * .13, y - h / 2 + .002, z + .044), "x", 8) for k, m in enumerate((I_OLIVE, PLASTIC))]       # pens on the ledge

def bench(f, W, L):
    """Potting bench and hand wash: u 1.42..3.36, 0.46 deep."""
    c, wd = 2.39, 1.92; V = W @ Matrix.Translation((c, 0, 0)); fbox("Bench body potting", PANEL, (wd, .76, .42), V, (0, .48, .24), bevel=.012); B(PLASTIC, V, (wd - .04, .10, .37), (0, .05, .225), b=.004)
    # Top in four pieces round the basin.
    bx, bw, bd = .42, .46, .27; zc = .275; top = lambda x0, x1, z0, z1: B(TIMBER, V, (x1 - x0, .040, z1 - z0), ((x0 + x1) / 2, .885, (z0 + z1) / 2), b=.005); a, b = bx - bw / 2, bx + bw / 2; z0, z1 = zc - bd / 2, zc + bd / 2
    top(-wd / 2 - .01, a, .030, .485); top(b, wd / 2 + .01, .030, .485); top(a, b, .030, z0); top(a, b, z1, .485)
    B(BRUSHED, V, (bw - .01, .006, bd - .01), (bx, .8665, zc), b=0); C(PLASTIC, V, .022, .006, (bx, .872, zc), "y", 12); R(BRUSHED, V, .024, .003, (bx, .873, zc), "y", 14, 4)
    for q in (-1, 1): B(BRUSHED, V, (.012, .046, bd + .024), (bx + q * bw / 2, .888, zc), b=.004); B(BRUSHED, V, (bw + .012, .046, .012), (bx, .888, zc + q * bd / 2), b=.004)
    P(BRUSHED, V, [(bx, .90, .085), (bx, 1.20, .085), (bx, 1.24, .15), (bx, 1.20, .25), (bx, 1.13, .255)], .011, 10, .08); C(BRUSHED, V, .024, .02, (bx, .912, .085), "y", 14)
    for q, m in ((-1, CABLE_BLUE), (1, CABLE_RED)): C(BRUSHED, V, .014, .05, (bx + q * .10, .93, .085), "y", 10); B(BRUSHED, V, (.055, .012, .016), (bx + q * .115, .96, .085), b=.004); C(m, V, .007, .004, (bx + q * .10, .968, .085), "y", 8)
    B(PANEL, V, (wd, .16, .014), (0, .985, .036), b=.004); tag(V, .17, 1.00, "HAND WASH", .18, .043)
    # Doors and drawers.
    z = .4505
    for k, (x, wide) in enumerate(((-.715, .46), (-.24, .46))):
        for j, (y, h) in enumerate(((.755, .17), (.555, .21), (.285, .31))): B(PANEL if (j + k) % 2 else HULL2, V, (wide, h - .010, .020), (x, y, z + .010), b=.006); P(BRUSHED, V, [(x - .08, y + h * .22, z + .018), (x - .08, y + h * .22, z + .040), (x + .08, y + h * .22, z + .040), (x + .08, y + h * .22, z + .018)], .006, 6, .015); tag(V, x - .165, y + h * .22, (("POTS", "SOIL", "TOOLS"), ("SEED", "TWINE", "SPARES"))[k][j], .085, z + .0205, .026)
    hatch(V, .50, .485, .88, .68, "WASTE WATER", z=z - .004)
    # On the bench: a potting tray, pots, a trowel, sprayer and soap.
    F = f @ Matrix(((1, 0, 0, c), (0, 1, 0, L), (0, 0, 1, .906), (0, 0, 0, 1)))
    for q in (-1, 1): B(BRUSHED, F, (.50, .010, .06), (-.62, -.27 + q * .14, .030), b=.003); B(BRUSHED, F, (.010, .27, .06), (-.62 + q * .245, -.27, .030), b=.003)
    B(BRUSHED, F, (.49, .28, .004), (-.62, -.27, .003), b=0); rd = random.Random(3); n = 9; g = [[(-.62 - .225 + .45 * i / n, -.27 - .125 + .25 * j / 6, .012 + .045 * math.exp(-((i / n - .38) ** 2 * 9 + (j / 6 - .5) ** 2 * 7)) + rd.uniform(-.003, .004)) for i in range(n + 1)] for j in range(7)]
    _put(SOIL, F, [p for r in g for p in r], [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(6) for i in range(n)])
    P(SLAT, F, [(-.50, -.32, .052), (-.44, -.42, .085)], .012, 8); B(BRUSHED, F, (.055, .12, .004), (-.545, -.245, .040), (.30, 0, .55), b=.001)
    for k, (x, y, r) in enumerate(((-.27, -.13, .055), (-.15, -.14, .055), (-.21, -.25, .048))):
        turn(F, "Pot", I_OCHRE if k < 2 else HULL2, [(0, .002), (r * .72, .002), (r * .95, r * 1.5), (r * 1.08, r * 1.5), (r * 1.08, r * 1.9), (r * .92, r * 1.9), (r * .88, r * 1.6), (0, r * 1.6)], (x, y, 0), 16)
        rd = random.Random(k + 5); base = Vector((x, y, r * 1.6)); t = base + Vector((0, 0, .08)); P(LEAF, F, [base, t], .003, 4)
        for q in range(9): a = q * 2.4; leaf(F, base + Vector((0, 0, .025 + .007 * q)), Vector((math.cos(a), math.sin(a), .55)), .085 - .004 * q, rd)
    flask(F, -.03, -.14, 0, .036, .20, CLEAR, I_OLIVE, PANEL); flask(F, .80, -.12, 0, .034, .17, PANEL, PLASTIC, I_OLIVE); flask(F, .88, -.14, 0, .030, .13, CLOTH_TEAL)
    # Shelf over the bench with a lamp under it, and things hung from it.
    S = V @ Matrix.Translation((0, 0, .028)); x = -.24; shelf(S, x, 1.50, 1.36, .20); G = zup(S); seed_tray(G, x - .46, -.10, 1.50, .36, .15, 41, .07); seed_tray(G, x - .06, -.10, 1.50, .32, .15, 42, .045)
    for k, m in enumerate((CLEAR, CLEAR, BRUSHED)): C(m, G, .042, .13, (x + .20 + k * .105, -.10, 1.565), n=14); C((I_OLIVE, I_OCHRE, PLASTIC)[k], G, .044, .02, (x + .20 + k * .105, -.10, 1.64), n=14)
    for k in range(2): C((CLOTH_SAND, SOIL)[k], G, .037, .07, (x + .20 + k * .105, -.10, 1.537), n=12)
    B(CLOTH_TEAL, G, (.028, .13, .17), (x + .53, -.10, 1.585), b=.004); B(CLOTH_SAND, G, (.034, .13, .19), (x + .565, -.10, 1.595), (0, .05, 0), b=.004); pegs(V, -.62, 1.27, 4, .13, .028); shears(V, -.685, 1.235, .085); glove(V, -.555, 1.262, .085, CLOTH_SAND); glove(V, -.43, 1.262, .090, CLOTH_SAND, -1)
    P(BRUSHED, V, [(.27, 1.30, .030), (.27, 1.30, .08), (.05, 1.30, .08), (.05, 1.30, .030)], .007, 8, .02); B(QUILT, V, (.17, .26, .022), (.16, 1.185, .080), b=.009); B(I_OLIVE, V, (.172, .022, .024), (.16, 1.085, .080), b=.004)

def supply(f, W, L):
    """Beside the door: controls and extinguisher, two CO2 bottles, then three nutrient tanks on a plinth with their pumps."""
    extinguisher(W, -1.42, 1.30, .028); B(METAL, W, (.17, .27, .035), (-1.42, 1.78, .046), b=.007); screen(W, -1.42, 1.82, .14, .12, "DOOR", "list", 4, .063); C(D_GREEN, W, .018, .010, (-1.42, 1.695, .067), n=14); R(BRUSHED, W, .022, .004, (-1.42, 1.695, .066), seg=16, n=4)
    F = f @ Matrix.Translation((0, L, 0)); fbox("Bench plinth", GREY, (1.78, .42, .12), F, (-2.47, -.24, .06), bevel=.012); B(HAZARD, F, (1.70, .004, .018), (-2.47, -.4515, .095), b=0)
    # Gas: strapped to a rail, regulators, copper up into the roof.
    for k, x in enumerate((-1.74, -1.99)):
        bottle(F, x, -.22, .12, .105, 1.05, PANEL, I_OLIVE)[0].name = "Drum gas bottle"; z = 1.20; C(BRUSHED, F, .024, .06, (x, -.265, z), "y", 10); dial(wall(F, (x, -.29, 0), (0, -1, 0)), .045, z + .035, .032, 0, .7 - .3 * k); dial(wall(F, (x, -.29, 0), (0, -1, 0)), -.045, z + .035, .032, 0, .4)
        P(COPPER, F, [(x, -.22, z), (x, -.10, z), (x, -.10, 1.42), (-1.865, -.10, 1.42)], .007, 8, .04)
        for z in (.45, .92): R(CLOTH_SLATE, F, .109, .006, (x, -.22, z), seg=20, n=3)
    for z in (.45, .92): B(METAL, F, (.47, .10, .045), (-1.865, -.080, z), b=.006)
    B(BRUSHED, F, (.05, .05, .07), (-1.865, -.10, 1.44), b=.007); P(COPPER, F, [(-1.865, -.10, 1.47), (-1.865, -.05, 1.56), (-1.865, -.05, 3.30), (-1.30, -.05, 3.46), (-.42, -.05, 3.52), (-.42, -.05, 3.715), (-.42, -.10, 3.715)], .008, 8); wheel(W, -1.865, 1.44, .165, .028); tag(W, -2.02, 1.60, "CO2", .14, .028, .06)
    # Tanks.
    for k, (m, name) in enumerate(((I_OCHRE, "FEED B"), (I_OLIVE, "FEED A"), (CABLE_BLUE, "WATER"))):
        x = -3.02 + .30 * k; r = .128; turn(F, "Drum feed tank", CLEAR, [(r * .99, .02), (r, .05), (r, .74), (r * .96, .76)], (x, -.23, .12), 20); h = (.46, .58, .66)[k]; turn(F, "Feed", m, [(0, .02), (r * .93, .02), (r * .95, .05), (r * .95, h), (0, h)], (x, -.23, .12), 18)
        C(METAL, F, r * 1.04, .035, (x, -.23, .1375), n=20); C(METAL, F, r * 1.04, .035, (x, -.23, .895), n=20); C(BRUSHED, F, .045, .025, (x - .04, -.23, .925), n=12)
        for a in (.8, 2.35, 3.93, 5.5): C(BRUSHED, F, .006, .74, (x + math.cos(a) * r * 1.02, -.23 + math.sin(a) * r * 1.02, .515), n=6)
        T = wall(F, (x, -.23 - r - .004, 0), (0, -1, 0)); tag(T, 0, .56, name, .13, 0, .045)
        for j in range(5): Q(PLASTIC, T, -.075, .28 + j * .10, .018, .004, .001)
        # The pump over each tank: suction from the lid, delivery up the wall.
        B(PLASTIC, W, (.20, .24, .07), (x, 1.24, .063), b=.012); C(m, W, .062, .035, (x, 1.21, .115), n=18); C(BRUSHED, W, .022, .012, (x, 1.21, .137), n=12); [C(BRUSHED, W, .012, .010, (x + math.cos(a) * .04, 1.21 + math.sin(a) * .04, .135), n=8) for a in (.5, 2.6, 4.7)]
        B(D_GREEN, W, (.010, .010, .004), (x - .07, 1.335, .099), b=0); P(m, F, [(x + .04, -.23, .91), (x + .04, -.23, 1.02), (x + .04, -.115, 1.06), (x + .04, -.115, 1.16)], .009, 8, .05)
    quilt(W @ Matrix.Translation((0, 0, .028)), -2.72, 2.12, .84, .96, 3, 3, depth=.028, trim=CLOTH_SAND); tag(W, -2.87, 1.50, "NUTRIENT STORE", .24, .028, .045)
