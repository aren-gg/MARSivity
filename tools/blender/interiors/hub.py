"""
The hub: the round, domed middle of the base, a lounge and command space round the hologram of Mars.

The wall is four quarters between the doors, each two bays wide with a rib in the middle (angles from game x towards z):
  45 operations (standing desk, displays)   135 lounge (benches, books, photos)
  225 garden (planter wall, bench)          315 emergency (first aid, air, stowage, bench)
Quarters are built flat (x right, y up, z into the room, x = 0 at the middle rib) and wrapped onto the drum.
"""
I4 = Matrix.Identity(4); UPRIGHT = Matrix.Rotation(-math.pi / 2, 4, "X")      # a z-up frame inside the flat one: (x, -z, y)
X1 = 2.60          # half a quarter's width along the wall: stops short of the ribs beside the doors
CAP, TOP = 1.32, 2.68      # the cap rail over the wainscot, and the top of the wall panels


# ------------------------------------------------------------------ helpers
def lean_box(real):
    """box() at a fair price: no bevel where it cannot be seen (12 triangles, not 104; a screen mark 2), one cut on small edges (44)."""
    def box_(name, material, size, loc, rot=(0, 0, 0), bevel=0.0):
        if not 0 < bevel <= 0.0125 or (bevel > 0.0081 and material in (TIMBER, SLAT)): return real(name, material, size, loc, rot, bevel)
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
        if bevel > 0.0011: bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, min(size) * 0.45), segments=1, affect="EDGES")
        if name == "Display mark": bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < 0.5], context="FACES")
        o = mesh_obj(bm, name, [material]); o.location = loc; o.rotation_euler = rot; return o
    return box_

def lean_label(real):
    """label() with only the faces one can see: letters on a plate need no sides or backs."""
    def label_(*a, **k):
        o = real(*a, **k); bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update(); bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < 0.5], context="FACES")
        bmesh.ops.dissolve_limit(bm, angle_limit=0.42 if a[5] > 0.06 else 0.62, verts=bm.verts, edges=bm.edges); bmesh.ops.triangulate(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free(); return o
    return label_

def lamp_strip(*a, **k):
    """strip_light() builds its parts in a mirrored frame, which turns them inside out: turn them back."""
    out = strip_light(*a, **k)
    for o in out: bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.reverse_faces(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free()
    return out

def wrap(angle, make):
    """Run make() (flat pieces) and wrap what it made round the drum, x = 0 at `angle` (degrees)."""
    before = set(current.objects); make(); round_wall([o for o in current.objects if o not in before], math.radians(angle))

def rigid(angle, x, r):
    """A straight wall frame (for screens, which are flat) at arc length x along the wall of a quarter, r from the middle."""
    a = math.radians(angle) - x / HUB_R_IN; return wall(I4, (r * math.cos(a), r * math.sin(a), 0), (-math.cos(a), -math.sin(a), 0))

def spin(name, material, prof, steps=96, closed=True, up=True):
    """A lathe round the hub's axis with its faces the right way out (closed section, or an open skin facing up or down)."""
    bm = bmesh.new(); n = len(prof); rows = [[bm.verts.new((r * math.cos(2 * math.pi * i / steps), r * math.sin(2 * math.pi * i / steps), z)) for r, z in prof] for i in range(steps)]
    for i in range(steps):
        a, b = rows[i], rows[(i + 1) % steps]
        for j in range(n if closed else n - 1): bm.faces.new((a[j], b[j], b[(j + 1) % n], a[(j + 1) % n]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.normal_update()
    if not closed and (sum(f.normal.z * f.calc_area() for f in bm.faces) > 0) != up: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    return mesh_obj(bm, name, [material])

def sector(name, material, r0, r1, a0, a1, z0=-0.03, z1=0.0, e=0.005, step=3.75):
    """A floor plate between two radii and two angles (degrees), with a chamfered edge."""
    a0, a1 = math.radians(a0), math.radians(a1); n = max(1, round(math.degrees(a1 - a0) / step)); bm = bmesh.new(); lay = []
    for z, q in ((z0, 0), (z1 - e, 0), (z1, e)):
        lay.append([[bm.verts.new((r * math.cos(a), r * math.sin(a), z)) for r in (r0 + q, r1 - q)] for a in [a0 + q / r1 + (a1 - a0 - 2 * q / r1) * i / n for i in range(n + 1)]])
    top = lay[-1]
    for i in range(n): bm.faces.new((top[i][0], top[i][1], top[i + 1][1], top[i + 1][0]))
    for lo, hi in zip(lay, lay[1:]):
        for i in range(n):
            bm.faces.new((lo[i][1], lo[i + 1][1], hi[i + 1][1], hi[i][1])); bm.faces.new((lo[i][0], hi[i][0], hi[i + 1][0], lo[i + 1][0]))
        bm.faces.new((lo[0][0], lo[0][1], hi[0][1], hi[0][0])); bm.faces.new((lo[n][0], hi[n][0], hi[n][1], lo[n][1]))
    return mesh_obj(bm, name, [material])

def meridian(z, off=0.0):
    """A point (r, z) of the inner wall, moved `off` into the room along the surface's normal; and that normal."""
    d = 0.01; a, b = max(0.0, z - d), min(IN_TOP - 0.002, z + d); t = Vector((inner_radius(b) - inner_radius(a), b - a)).normalized(); n = Vector((-t.y, t.x))
    return Vector((inner_radius(z), z)) + n * off, n

def dome_panel(name, material, a0, a1, z0, z1, off=0.006, thick=0.028, e=0.012, nx=6, nz=None, pillows=None, s=3):
    """A pressed panel lying on the dome between two angles (degrees) and two heights; pillows=(nx, ny) makes it padded."""
    a0, a1 = math.radians(a0), math.radians(a1)
    if pillows: nx, nz = pillows[0] * s, pillows[1] * s
    nz = nz or max(2, round((z1 - z0) / 0.3)); bm = bmesh.new()
    def grid(o, q):
        return [[bm.verts.new((lambda p: (p.x * math.cos(a), p.x * math.sin(a), p.y))(meridian(z0 + q + (z1 - z0 - 2 * q) * j / nz, o(i, j))[0])) for j in range(nz + 1)]
                for i, a in enumerate(a0 + q / 5 + (a1 - a0 - 2 * q / 5) * i / nx for i in range(nx + 1))]
    puff = (lambda i, j: off + 0.012 + thick * (abs(math.sin(math.pi * i / s)) * abs(math.sin(math.pi * j / s))) ** 0.45) if pillows else (lambda i, j: off + thick)
    lo, hi = grid(lambda i, j: off, 0), grid(puff, e)
    for i in range(nx):
        for j in range(nz): bm.faces.new((hi[i][j], hi[i][j + 1], hi[i + 1][j + 1], hi[i + 1][j]))
        bm.faces.new((lo[i][0], hi[i][0], hi[i + 1][0], lo[i + 1][0])); bm.faces.new((hi[i][nz], lo[i][nz], lo[i + 1][nz], hi[i + 1][nz]))
    for j in range(nz): bm.faces.new((lo[0][j + 1], hi[0][j + 1], hi[0][j], lo[0][j])); bm.faces.new((lo[nx][j], hi[nx][j], hi[nx][j + 1], lo[nx][j + 1]))
    return mesh_obj(bm, name, [material])

def on_dome(a, z, off=0.0):
    """A wall frame on the dome at angle a (degrees) and height z: y up the slope, z out of the surface."""
    p, n = meridian(z, off); a = math.radians(a); r = Vector((math.cos(a), math.sin(a), 0)); N = r * n.x + Vector((0, 0, n.y)); X = Vector((math.sin(a), -math.cos(a), 0)); Y = N.cross(X)
    return Matrix.Translation(r * p.x + Vector((0, 0, p.y))) @ Matrix((X, Y, N)).transposed().to_4x4()

def meridian_bar(name, material, a, z0, z1, section, off=0.0, taper=None, n=14):
    """A bar up the wall and dome at angle a: `section` is (across, out of the wall); taper(z) scales it across."""
    zs = [z0] + ([IN_SPRING] if z0 < IN_SPRING < z1 else []); lo = zs[-1]; zs += [lo + (z1 - lo) * (1 - (1 - i / n) ** 1.5) for i in range(1, n + 1)]; a = math.radians(a)
    r_, t_ = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0)); bm = bmesh.new(); rows = []
    for z in zs:
        p, nn = meridian(z, off); N = r_ * nn.x + Vector((0, 0, nn.y)); P = r_ * p.x + Vector((0, 0, p.y)); k = taper(z) if taper else 1
        rows.append([bm.verts.new(P + t_ * u * k + N * v) for u, v in section])
    m = len(section)
    for A, B in zip(rows, rows[1:]):
        for i in range(m): bm.faces.new((A[i], A[(i + 1) % m], B[(i + 1) % m], B[i]))
    bm.faces.new(rows[0]); bm.faces.new(rows[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); return mesh_obj(bm, name, [material])

def loop_tube(name, material, W, pts, r=0.006, sides=3):
    """A thin tube along a closed flat loop of points (piping round a cushion)."""
    n = len(pts); nrm = (pts[1] - pts[0]).cross(pts[n // 2] - pts[0]).normalized(); path = []
    for i, p in enumerate(pts): t = (pts[(i + 1) % n] - pts[i - 1]).normalized(); path.append((p, nrm, t.cross(nrm)))
    return sweep(name, material, W, [(r * math.cos(2 * math.pi * k / sides), r * math.sin(2 * math.pi * k / sides)) for k in range(sides)], path, closed=True)

def cushion(x, y, z, w, h, d, material, trim, lean=0.0, back=False, puff=0.022, W=I4):
    """An upholstered cushion with soft corners, a crowned face and piping sewn into its edge. (x, y, z) is its middle."""
    H = Vector((w / 2, h / 2, d / 2)); r = min(w, h, d) * 0.42; g = (-1, -0.88, -0.42, 0.42, 0.88, 1); bm = bmesh.new(); ax = 2 if back else 1; M = W @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(lean, 4, "X")
    for k in range(3):
        for s in (-1, 1):
            if (k, s) == (ax, -1): continue          # the hidden underside
            i, j = (k + 1) % 3, (k + 2) % 3; rows = []
            for a in g:
                row = []
                for b in g:
                    q = Vector((0, 0, 0)); q[k] = s * H[k]; q[i] = a * H[i]; q[j] = b * H[j]; c = Vector([max(-(H[m] - r), min(H[m] - r, q[m])) for m in range(3)]); v = q - c
                    p = c + v.normalized() * r if v.length > 1e-6 else q
                    if p[ax] > 0: e = [q[m] / H[m] for m in range(3) if m != ax]; p[ax] += puff * (1 - e[0] ** 4) * (1 - e[1] ** 2)
                    row.append(bm.verts.new(p))
                rows.append(row)
            for m in range(5):
                for n in range(5): f = (rows[m][n], rows[m + 1][n], rows[m + 1][n + 1], rows[m][n + 1]); bm.faces.new(f if s > 0 else f[::-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4); o = mesh_obj(bm, "Cushion", [material]); o.matrix_world = M
    e = r * 0.28; other = 1 if back else 2; pts = []; A, B = H.x - e, H[other] - e; c = min(r, 0.045)
    for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for t in (0, 45, 90):
            an = math.radians(a0 + t); q = Vector((0, 0, 0)); q.x = sx * (A - c) + c * math.cos(an); q[other] = sy * (B - c) + c * math.sin(an); q[ax] = H[ax] - e; pts.append(q)
    loop_tube("Piping", trim, M, pts)

def strips(x0, x1, y0, y1, z=0.0, pitch=0.058, w=0.036, d=0.026, material=None):
    """The timber wainscot: battens with chamfered edges on dark felt."""
    fbox("Wainscot felt", CLOTH_SLATE, (x1 - x0, y1 - y0, 0.012), I4, ((x0 + x1) / 2, (y0 + y1) / 2, z + 0.006), bevel=0.0001); n = round((x1 - x0) / pitch); p = (x1 - x0) / n; c = 0.005
    bm = bmesh.new()
    for k in range(n):
        x = x0 + (k + 0.5) * p; sec = [(-w / 2, 0), (w / 2, 0), (w / 2, d - c), (w / 2 - c, d), (-w / 2 + c, d), (-w / 2, d - c)]; A, B = ([bm.verts.new((x + a, y, z + 0.012 + b)) for a, b in sec] for y in (y0 + 0.004, y1 - 0.004))
        for i in range(1, 6): bm.faces.new((A[i], B[i], B[(i + 1) % 6], A[(i + 1) % 6]))
        bm.faces.new(B[::-1]); bm.faces.new(A)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); mesh_obj(bm, "Wainscot", [material or SLAT])

def cap(x0, x1, d=0.085):
    """The timber cap rail over the wainscot, on a dark metal angle, with a lamp under its nose."""
    w, x = x1 - x0, (x0 + x1) / 2; fbox("Cap rail", TIMBER, (w, 0.03, d), I4, (x, CAP - 0.015, d / 2 + 0.002), bevel=0.007); fbox("Cap angle", METAL, (w - 0.02, 0.02, d - 0.03), I4, (x, CAP - 0.042, d / 2 - 0.012), bevel=0.003)
    fbox("Cap lamp", WARM, (w - 0.06, 0.006, 0.012), I4, (x, CAP - 0.0325, d - 0.018), bevel=0.0001)

def bench(x0, x1, n, cloth, trim, ends=(True, True), backs=True):
    """A built-in bench: recessed toe with a lamp, stowage drawers, a timber edge, separate seats and backs, timber ends."""
    w, x = x1 - x0, (x0 + x1) / 2; fbox("Bench toe", PLASTIC, (w - 0.04, 0.09, 0.42), I4, (x, 0.045, 0.25), bevel=0.0001)
    e0, e1 = x0 + 0.02 * ends[0], x1 - 0.02 * ends[1]      # what lies between the ends stops inside them
    fbox("Bench body", PANEL, (e1 - e0, 0.295, 0.50), I4, ((e0 + e1) / 2, 0.2375, 0.29), bevel=0.006); fbox("Toe lamp", WARM, (w - 0.10, 0.010, 0.014), I4, (x, 0.0835, 0.485), bevel=0.0001)
    fbox("Bench edge", TIMBER, (e1 - e0, 0.042, 0.585), I4, ((e0 + e1) / 2, 0.4075, 0.3075), bevel=0.008); p = w / n
    for k in range(n):       # drawers under the seat
        cx = x0 + (k + 0.5) * p; fbox("Drawer", PANEL, (p - 0.022, 0.235, 0.016), I4, (cx, 0.240, 0.549), bevel=0.005)
        fbox("Drawer pull", PLASTIC, (0.16, 0.026, 0.005), I4, (cx, 0.318, 0.5585), bevel=0.0001); fbox("Drawer lip", TIMBER, (0.15, 0.010, 0.014), I4, (cx, 0.333, 0.563), bevel=0.003)
    g = 0.055 if any(ends) else 0; a, b = x0 + (g if ends[0] else 0.004), x1 - (g if ends[1] else 0.004); p = (b - a) / n
    for k in range(n):
        cx = a + (k + 0.5) * p; cushion(cx, 0.485, 0.36, p - 0.012, 0.115, 0.50, cloth, trim)
        if backs: cushion(cx, 0.774, 0.125, p - 0.012, 0.42, 0.115, cloth, trim, lean=-0.10, back=True, puff=0.028)
    if backs: fbox("Seat gap", CLOTH_SLATE, (e1 - e0 - 0.02, 0.20, 0.022), I4, ((e0 + e1) / 2, 0.53, 0.052), bevel=0.0001)      # cloth behind the gap under the backs
    for on, e in zip(ends, (x0 + 0.022, x1 - 0.022)):
        if on: fbox("Bench end", SLAT, (0.044, 0.625, 0.60), I4, (e, 0.3225, 0.312), bevel=0.014); fbox("Bench foot", METAL, (0.050, 0.026, 0.57), I4, (e, 0.012, 0.310), bevel=0.004)

def mug(x, y, z, material, turn_=0.0):
    F = I4 @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(turn_, 4, "Y") @ UPRIGHT; r, h = 0.040, 0.092
    turn(F, "Mug", material, [(0, 0), (r * 0.85, 0), (r, 0.008), (r, h), (r - 0.005, h), (r - 0.007, 0.012), (0, 0.010)], seg=16); fcyl("Mug drink", SOIL, F, r - 0.007, 0.002, (0, 0, h - 0.022), "z", 12)
    pipe("Mug handle", material, F, [(r - 0.003, 0, 0.076), (r + 0.026, 0, 0.074), (r + 0.026, 0, 0.026), (r - 0.003, 0, 0.022)], 0.005, 4)

def books(x0, x1, y, z, rd, hmax=0.27):
    """A row of books standing on a shelf at y, spines at z."""
    x = x0; inks = (CLOTH_SLATE, CLOTH_ORANGE, PANEL, CLOTH_TEAL, CLOTH_SAND, CABLE_BLUE, QUILT, PLASTIC, I_OCHRE)
    while x < x1 - 0.05:
        t, h = rd.uniform(0.018, 0.046), rd.uniform(0.68, 1.0) * hmax; m = rd.choice(inks); d = rd.uniform(0.13, 0.17); lean = 0.16 if rd.random() < 0.08 else 0.0
        fbox("Book", m, (t, h, d), I4, (x + t / 2 + lean * h / 2, y + h / 2 * math.cos(lean) + t / 2 * math.sin(lean), z - d / 2), rot=(0, 0, -lean), bevel=0.003 if t > 0.03 else 0.0001)
        if not lean:
            for q in ((0.78, 0.03),): fbox("Book band", PANEL if m not in (PANEL, QUILT) else CLOTH_ORANGE, (t * 0.8, h * q[1] * 2, 0.001), I4, (x + t / 2, y + h * q[0], z + 0.0008), bevel=0.0001)
        x += t + 0.0025 + lean * h

def picture(x, y, w, h, scene_, z=0.02):
    """A framed picture hanging on two wires from the rail: a Mars landscape, a crew portrait, Earth, the base."""
    t = 0.022; fbox("Picture back", PLASTIC, (w - 0.01, h - 0.01, 0.012), I4, (x, y, z + 0.006), bevel=0.0001); m = 0.045; W_, H_ = w - 2 * (t + m), h - 2 * (t + m)
    for a, b, c, d in ((0, 1, w, t), (0, -1, w, t), (1, 0, t, h - 2 * t), (-1, 0, t, h - 2 * t)): fbox("Picture frame", TIMBER if b else SLAT, (c, d, 0.026), I4, (x + a * (w - t) / 2, y + b * (h - t) / 2, z + 0.013), bevel=0.004)
    fbox("Picture mount", QUILT, (w - 2 * t, h - 2 * t, 0.004), I4, (x, y, z + 0.015), bevel=0.0001); zf = z + 0.019
    def shape(material, pts, k):      # a flat shape in the picture, clipped to it; coordinates -1..1
        bm = bmesh.new(); vs = [bm.verts.new((x + max(-1, min(1, a)) * W_ / 2, y + max(-1, min(1, b)) * H_ / 2, zf + 0.0012 * k)) for a, b in pts]; f = bm.faces.new(vs); f.normal_update()
        if f.normal.z < 0: f.normal_flip()
        mesh_obj(bm, "Picture shape", [material])
    disc = lambda cx, cy, r: [(cx + r * math.cos(2 * math.pi * i / 22) * min(1, H_ / W_), cy + r * math.sin(2 * math.pi * i / 22) * min(1, W_ / H_)) for i in range(22)]
    sky = lambda m_: shape(m_, [(-1, -1), (1, -1), (1, 1), (-1, 1)], 0)
    if scene_ == "mars":
        sky(CLOTH_SAND); shape(PANEL, disc(0.45, 0.45, 0.13), 1); shape(COPPER, [(-1, -1), (1, -1), (1, 0.12), (0.7, 0.2), (0.45, 0.02), (0.1, 0.0), (-0.2, 0.30), (-0.45, 0.33), (-0.7, 0.05), (-1, 0.1)], 2); shape(CLOTH_ORANGE, [(-1, -1), (1, -1), (1, -0.35), (0.3, -0.2), (-0.4, -0.42), (-1, -0.25)], 3)
        shape(PANEL, [(0.2, -0.42), (0.52, -0.42), (0.50, -0.26), (0.42, -0.16), (0.30, -0.16), (0.22, -0.26)], 4)
    elif scene_ == "earth":
        sky(PLASTIC); shape(CABLE_BLUE, disc(0, -0.05, 0.62), 1); shape(I_OLIVE, [(-0.3, 0.32), (0.02, 0.36), (0.1, 0.1), (-0.12, -0.02), (-0.16, -0.32), (-0.3, -0.1), (-0.42, 0.12)], 2); shape(QUILT, [(0.02, -0.2), (0.36, -0.12), (0.44, -0.18), (0.2, -0.30)], 2)
        for a, b in ((-0.8, 0.7), (0.75, 0.55), (0.6, 0.85), (-0.7, -0.75), (0.85, -0.6)): shape(PANEL, disc(a, b, 0.022), 1)
    elif scene_ == "crew":
        sky(CLOTH_TEAL); n = 5
        for k in range(n):
            cx = -0.68 + 1.36 * k / (n - 1); up = 0.12 if k % 2 else -0.05; c = (CLOTH_ORANGE, PANEL, CLOTH_ORANGE, CLOTH_SLATE, CLOTH_ORANGE)[k]
            shape(c, [(cx - 0.21, -1), (cx + 0.21, -1), (cx + 0.19, up - 0.28), (cx + 0.09, up - 0.12), (cx - 0.09, up - 0.12), (cx - 0.19, up - 0.28)], 2 + k % 2 * -1); shape((TIMBER, COPPER, CLOTH_SAND, SOIL, TIMBER)[k], disc(cx, up + 0.12, 0.17), 2 + k % 2 * -1 + 0.4)
    elif scene_ == "launch":
        sky(CLOTH_SLATE); shape(CLOTH_ORANGE, [(-1, -1), (1, -1), (1, -0.72), (0.2, -0.6), (-0.3, -0.62), (-1, -0.75)], 1); shape(PANEL, [(-0.10, -0.3), (0.10, -0.3), (0.10, 0.45), (0.0, 0.75), (-0.10, 0.45)], 2); shape(I_OCHRE, [(-0.09, -0.32), (0.0, -0.75), (0.09, -0.32)], 2); shape(CLOTH_ORANGE, [(-0.10, 0.2), (0.10, 0.2), (0.10, 0.28), (-0.10, 0.28)], 3)
    for s in (-1, 1): pipe("Picture wire", BRUSHED, I4, [(x + s * w * 0.36, y + h / 2 - 0.01, z + 0.010), (x + s * w * 0.36, 2.555, 0.030)], 0.0016, 4)

def leaf(base, an, ln, wd, stem, droop, rd, fold=0.22, rows=7, material=None, el=78):
    """A broad leaf on its stalk: base point, direction round the plant, blade length and width; two-sided."""
    out_ = Vector((math.cos(an), 0, math.sin(an))); sd = Vector((-out_.z, 0, out_.x)); up = Vector((0, 1, 0)); el = math.radians(el); p = Vector(base); spine = [p.copy()]; seg = stem / 2
    for k in range(2): el -= droop * 0.20; p = p + (out_ * math.cos(el) + up * math.sin(el)) * seg; spine.append(p.copy())
    if stem > 0.05: sweep("Stalk", material or LEAF, I4, [(0.0045 * math.cos(q), 0.0045 * math.sin(q)) for q in (0, 2.09, 4.19)], [(q, sd, sd.cross((spine[min(2, i + 1)] - spine[max(0, i - 1)]).normalized())) for i, q in enumerate(spine)])
    across = (-1, -0.5, 0, 0.5, 1) if wd > 0.13 else (-1, 0, 1); bm = bmesh.new(); face = []; back = []; tw = rd.uniform(-0.25, 0.25)
    for i in range(rows + 1):
        t = i / rows; d = out_ * math.cos(el) + up * math.sin(el); n = sd.cross(d) * -1; w = wd / 2 * max(0.03, math.sin(math.pi * min(1, t * 1.02) ** 0.72) ** 0.85) if t < 0.99 else 0.002; s_ = (sd * math.cos(tw) + n * math.sin(tw)); n_ = s_.cross(d) * -1
        for lay, o in ((face, 0.0012), (back, -0.0012)): lay.append([bm.verts.new(p + s_ * w * a + n_ * (abs(a) * w * fold * (1 + 0.5 * math.sin(i * 2.2 + a)) + o)) for a in across])
        p = p + d * (ln / rows); el -= droop * (0.12 + 0.25 * t)
    for i in range(rows):
        for j in range(len(across) - 1): bm.faces.new((face[i][j], face[i][j + 1], face[i + 1][j + 1], face[i + 1][j])); bm.faces.new((back[i][j], back[i + 1][j], back[i + 1][j + 1], back[i][j + 1]))
    bm.normal_update()
    bm.faces.ensure_lookup_table()
    if bm.faces[0].normal.dot(face[0][1].co - back[0][1].co) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    for v in bm.verts:       # never through the wall or the panels on it
        if v.co.z < 0.06: v.co.z = 0.06 + (0.06 - v.co.z) * 0.15
    mesh_obj(bm, "Leaf", [material or LEAF])


def drop_hidden(objects):
    """Delete the faces nobody can see from the floor of the room (backs, undersides, ends behind trims): about half of
    them. Solid things keep all theirs, for the collider."""
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update(); vs, ps = [], []
    for o in current.objects:
        if o.type != "MESH" or any(k in o.name for k in ("glass", "cover", "Leaf")): continue
        b = len(vs); m = o.matrix_world; vs.extend(m @ v.co for v in o.data.vertices); ps.extend(tuple(b + i for i in p.vertices) for p in o.data.polygons)
    tree = BVHTree.FromPolygons(vs, ps)
    eyes = [Vector((r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z)) for r, step, hs in ((4.25, 15, (0.7, 1.7, 2.4)), (2.6, 30, (1.2, 1.8)), (0.6, 90, (1.7,))) for a in range(0, 360, step) for z in hs]
    for o in objects:
        if o.type != "MESH" or "Leaf" in o.name or any(k in o.name for k in ("Bench", "Planter tub", "Planter board", "Case", "deck base")): continue
        m = o.matrix_world; turn_ = m.to_3x3(); bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update(); gone = []
        for f in bm.faces:
            n = (turn_ @ f.normal).normalized(); c = m @ f.calc_center_median(); cs = [m @ v.co for v in f.verts]; size = max((q - c).length for q in cs); lift = 0.0008 if size < 0.02 else 0.004      # (quads are not quite flat)
            pts = [c] + [c.lerp(q, 0.9) for q in cs] + ([c.lerp(q, 0.5) for q in cs] + [c.lerp(q, 0.988) for q in cs] + [c.lerp((q + cs[i - 1]) / 2, t) for i, q in enumerate(cs) for t in (0.9, 0.985)] if size > 0.12 else []); seen = False
            for e in sorted((e for e in eyes if (e - c).dot(n) > 0.004), key=lambda e: (e - c).length):
                for q in pts:
                    q = q + n * lift; d = e - q; L_ = d.length
                    if tree.ray_cast(q, d / L_, L_)[0] is None: seen = True; break
                if seen: break
            if not seen: gone.append(f)
        if gone: bmesh.ops.delete(bm, geom=gone, context="FACES"); bm.to_mesh(o.data)
        empty = not bm.faces; bm.free()
        if empty: bpy.data.objects.remove(o, do_unlink=True)


# ------------------------------------------------------------------ floor
def floor():
    spin("Hub deck base", RUBBER, [(0, -0.06), (HUB_R_IN, -0.06), (HUB_R_IN, -0.034), (0, -0.034)])
    # Fitted plates: a dark tread ring round the projector, two courses of pale resin, and dark plates under the benches.
    for k in range(12): sector("Deck plate", DECK, 1.60, 2.22, k * 30 + 15.10, k * 30 + 44.90)
    lines = (I_ORANGE, I_OCHRE, I_TEAL, I_OLIVE); g = 0.045      # degrees of seam
    for k in range(12): sector("Floor plate", FLOOR, 2.30, 3.34, k * 30 + 15 + g * 1.5, k * 30 + 45 - g * 1.5)
    for k in range(24): sector("Floor plate", FLOOR, 3.348, 4.425, k * 15 + 7.5 + g, k * 15 + 22.5 - g)
    for k in range(24): sector("Deck plate", DECK, 4.535, 5.17, k * 15 + 7.5 + g, k * 15 + 22.5 - g, step=5)
    spin("Floor inlay", BRUSHED, [(2.228, -0.03), (2.228, 0.0015), (2.292, 0.0015), (2.292, -0.03)])
    # The grated channel round the edge: a dark trough, rings of bars and cross bars.
    for r0, r1 in ((4.432, 4.444), (4.516, 4.528)): spin("Channel edge", BRUSHED, [(r0, -0.03), (r0, 0.0), (r1, 0.0), (r1, -0.03)])
    for r in (4.458, 4.473, 4.488, 4.503): spin("Channel bar", STEEL, [(r - 0.0035, -0.012), (r - 0.0035, -0.001), (r + 0.0035, -0.001), (r + 0.0035, -0.012)], 72)
    for k in range(96): a = math.radians(k * 3.75); box("Channel cross bar", STEEL, (0.07, 0.006, 0.008), (4.480 * math.cos(a), 4.480 * math.sin(a), -0.008), rot=(0, 0, a), bevel=0.0001)
    # A guide line to each door in that wing's colour, between two hairlines, with a chevron and the wing's number.
    for k, m in enumerate(lines):
        F = Matrix.Rotation(k * math.pi / 2, 4, "Z")
        for a, b in ((2.31, 3.33), (3.36, 4.415)):
            fbox("Guide line", m, (b - a, 0.045, 0.006), F, ((a + b) / 2, 0, -0.0008), bevel=0.001)
            for s in (-1, 1): fbox("Guide hairline", BRUSHED, (b - a, 0.005, 0.006), F, ((a + b) / 2, s * 0.040, -0.0012), bevel=0.0001)
        for q in range(2):       # chevrons across the dark plates at the door
            for s in (-1, 1): fbox("Guide chevron", m, (0.17, 0.035, 0.006), F, (4.70 + q * 0.11, s * 0.052, -0.0008), rot=(0, 0, -s * 0.75), bevel=0.001)
        L_ = F @ Matrix.Translation((3.0, -0.20, 0)) @ Matrix.Rotation(-math.pi / 2, 4, "Z"); label(L_, ("03", "05", "02", "04")[k], 0, 0, 0.0016, 0.17, CLOTH_SLATE)
    for k in range(12):      # lifting points in the pale plates
        for r in (2.42, 3.22):
            for s in ((-1,) if r < 3 else (1,)): a = math.radians(k * 30 + 30 + s * 12.6); fcyl("Lifting point", BRUSHED, I4, 0.018, 0.006, (r * math.cos(a), r * math.sin(a), -0.0015), "z", 10)

def projector():
    """The hologram's projector, let into the floor so that you can walk over it (same design as before)."""
    spin("Projector rim", METAL, [(1.37, -0.03), (1.37, 0.004), (1.385, 0.012), (1.565, 0.012), (1.59, 0.0), (1.59, -0.03)])
    spin("Projector well", RUBBER, [(0.0, -0.018), (1.38, -0.018)], closed=False)
    for r in (0.42, 0.66, 0.90): spin("Projector ring", STEEL, [(r, -0.018), (r + 0.006, -0.006), (r + 0.035, -0.006), (r + 0.041, -0.018)], 48 if r < 0.8 else 64, closed=False)
    spin("Projector light", CYAN, [(1.335, -0.018), (1.338, -0.008), (1.352, -0.008), (1.355, -0.018)], closed=False)
    for k in range(24):
        a = 2 * math.pi * (k + 0.5) / 24; at = (1.14 * math.cos(a), 1.14 * math.sin(a)); fcyl("Lens seat", METAL, I4, 0.062, 0.016, (*at, -0.010), "z", 12); fcyl("Lens", CYAN, I4, 0.026, 0.020, (*at, -0.008), "z", 12)
        b = 2 * math.pi * k / 24; box("Projector vane", METAL, (0.16, 0.012, 0.008), (1.02 * math.cos(b), 1.02 * math.sin(b), -0.014), rot=(0, 0, b), bevel=0.0001)
    spin("Main lens seat", METAL, [(0.10, -0.018), (0.10, 0.006), (0.115, 0.012), (0.20, 0.012), (0.235, -0.004), (0.25, -0.018)], 48, closed=False); spin("Main lens", CYAN, [(0.0, 0.012), (0.05, 0.009), (0.10, 0.0)], 32, closed=False)
    for k in range(8):
        a = 2 * math.pi * k / 8 + 0.2; fcyl("Rim bolt", BRUSHED, I4, 0.014, 0.005, (1.475 * math.cos(a), 1.475 * math.sin(a), 0.0142), "z", 10)
        a = 2 * math.pi * k / 8 + 0.2 + math.pi / 8; box("Rim seam", PLASTIC, (0.17, 0.004, 0.002), (1.475 * math.cos(a), 1.475 * math.sin(a), 0.0122), rot=(0, 0, a), bevel=0.0001)


# ------------------------------------------------------------------ dome
def dome():
    # Ribs: a steel I-beam with a laminated timber face, bolted feet and splice plates, tapering between the windows.
    taper = lambda z: 1.0 if z < 5.2 else max(0.50, 1 - (z - 5.2) * 0.19); d = 0.115; h = 0.078
    ibeam = [(-h, 0.002), (h, 0.002), (h, 0.014), (0.012, 0.022), (0.012, d - 0.022), (h * 0.8, d - 0.014), (h * 0.8, d), (-h * 0.8, d), (-h * 0.8, d - 0.014), (-0.012, d - 0.022), (-0.012, 0.022), (-h, 0.014)]
    face = [(-0.046, d - 0.001), (0.046, d - 0.001), (0.042, d + 0.020), (-0.042, d + 0.020)]
    for k in range(12):
        a = k * 30 + 15; meridian_bar("Hub rib", METAL, a, 0.0, 8.34, ibeam, taper=taper)
        for z0, z1 in ((0.36, 2.93), (3.42, 5.02), (5.24, 8.10)): meridian_bar("Rib timber", SLAT, a, z0, z1, face, taper=taper, n=5 if z1 < 6 else 10)
        for z in (3.24, 5.13):      # splice plates
            W = on_dome(a, z, d); fbox("Splice plate", METAL, (0.118, 0.20 if z < 4 else 0.17, 0.012), W, (0, 0, 0.007), bevel=0.003)
            for u in (-1, 1):
                for v in (-1, 1): fcyl("Splice bolt", BRUSHED, W, 0.010, 0.010, (u * 0.036, v * 0.060, 0.017), "z", 6)
        W = rigid(a, 0, HUB_R_IN); fbox("Rib shoe", METAL, (0.20, 0.024, 0.17), W, (0, 0.012, 0.085), bevel=0.005); fbox("Rib shoe cheek", METAL, (0.115, 0.30, 0.014), W, (0, 0.17, d + 0.008), bevel=0.004)
        for u in (-1, 1):
            fcyl("Rib bolt", BRUSHED, W, 0.012, 0.014, (u * 0.082, 0.030, 0.145), "y", 6)
            for v in (0.09, 0.26): fcyl("Rib bolt", BRUSHED, W, 0.010, 0.010, (u * 0.036, v, d + 0.019), "z", 6)
    # Lining between the ribs, bottom to top: perforated sheet, orange band, padded or vented course, pressed sheet.
    for k in range(12):
        m = k * 30; hw = 13.95; door = k % 3 == 0
        for s in (-1, 1):
            a0, a1 = sorted((m + s * 0.12, m + s * hw)); dome_panel("Dome perforated", PERF, a0, a1, 3.27, 4.24, nx=4)
            for z in (3.34, 4.17):
                for q in (0.7, 13.35): fcyl("Dome fastener", BRUSHED, on_dome(m + s * q, z, 0.036), 0.011, 0.006, (0, 0, 0), "z", 6)
        dome_panel("Dome band", I_ORANGE, m - hw, m + hw, 4.275, 4.335, thick=0.022, e=0.005, nz=1)
        if door:       # above the doors: a supply air diffuser in a plain sheet
            for z0, z1, a0, a1 in ((4.37, 4.63, -hw, hw), (5.17, 5.42, -hw, hw), (4.65, 5.15, -hw, -6.1), (4.65, 5.15, 6.1, hw)): dome_panel("Dome sheet", PANEL, m + a0, m + a1, z0, z1, nx=6 if a1 - a0 > 15 else 3)
            W = on_dome(m, 4.90, 0.048); fbox("Diffuser box", GREY, (1.06, 0.51, 0.06), W, (0, 0, -0.031), bevel=0.006); louvre(W, 0, 0, 1.02, 0.47, 8, GREY); placard(W, 0, -0.205, "SUPPLY AIR", 0.16, 0.03, 0.029, PANEL)
        else: dome_panel("Dome quilt", QUILT, m - hw, m + hw, 4.37, 5.42, thick=0.045, pillows=(4, 3))
        taper_ = 13.75; dome_panel("Dome sheet", PANEL, m - taper_, m + taper_, 5.45, 6.13, nz=3)
        W = on_dome(m, 5.79, 0.034)
        for s in (-1, 1): fcyl("Dome fastener", BRUSHED, W, 0.011, 0.006, (s * 0.95, 0.0, 0.002), "z", 8)
    # The two rings that tie the ribs together, and the ceiling round the lamp.
    def ring_beam(name, material, z0, z1, off0, off1, steps=60):
        a, b, c, e = meridian(z0, off0)[0], meridian(z0, off1)[0], meridian(z1, off1)[0], meridian(z1, off0)[0]; return spin(name, material, [tuple(a), tuple(b), tuple(c), tuple(e)], steps)
    ring_beam("Compression ring", METAL, 8.27, 8.42, 0.0, 0.17); ring_beam("Compression ring face", BRUSHED, 8.315, 8.375, 0.168, 0.178)
    for k in range(12):
        for s in (-1, 1): W = on_dome(k * 30 + s * 9, 8.345, 0.17); fcyl("Ring bolt", STEEL, W, 0.014, 0.014, (0, 0, 0.012), "z", 6)
        dome_panel("Ceiling sheet", PANEL, k * 30 + 0.5, k * 30 + 29.5, 8.445, 8.655, off=0.02, thick=0.03, nz=3)

def windows():
    """Inside surrounds that follow the dome: a rounded frame, lined jambs, a timber sill and a blind, some part drawn."""
    for o in list(current.objects):      # the shell's own inner strips twist and step; these replace them
        if o.name.startswith("Dome window frame"):
            v = o.matrix_world @ o.data.vertices[0].co
            if Vector((v.x, v.y)).length < inner_radius(min(v.z, 8.6)) + 0.12: bpy.data.objects.remove(o, do_unlink=True)
    w, z0, z1 = WIN_W / 2, WIN_Z0, WIN_Z1
    for k in range(WIN_N):
        a = k * 2 * math.pi / WIN_N; rv, tv = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        def at(t, z, off=0.0):
            p, n = meridian(z, off); r = (max(0.01, p.x ** 2 - t * t)) ** 0.5; c = Vector((r, t)).normalized(); return rv * r + tv * t + Vector((0, 0, p.y)), rv * (c.x * n.x) + tv * (c.y * n.x) + Vector((0, 0, n.y))
        loop = []; c = 0.13
        for sx, sz, q in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
            for t in range(0, 91, 30): an = math.radians(q + t); loop.append((sx * (w - 0.02 - c) + c * math.cos(an), sz * ((z1 - z0) / 2 - 0.02 - c) + c * math.sin(an)))
        pts = []
        for (x_, y_), (x2, y2) in zip(loop, loop[1:] + loop[:1]):
            L_ = math.hypot(x2 - x_, y2 - y_); m = max(1, int(L_ / 0.45)); pts += [(x_ + (x2 - x_) * i / m, y_ + (y2 - y_) * i / m) for i in range(m)]
        n = len(pts); mid = (z0 + z1) / 2; path = []
        for i, (x_, y_) in enumerate(pts):
            p, N = at(x_, mid + y_); p1, p2 = at(pts[(i + 1) % n][0], mid + pts[(i + 1) % n][1])[0], at(pts[i - 1][0], mid + pts[i - 1][1])[0]; t = (p1 - p2).normalized(); path.append((p, t.cross(N).normalized(), N))
        e = path[0][1].dot(path[0][0] - at(0, mid)[0]); s = 1 if e > 0 else -1; sec = [(0.0, -0.05), (0.0, 0.030), (0.012, 0.045), (0.085, 0.045), (0.105, 0.030), (0.105, -0.01)]
        sweep("Window surround", GREY, I4, [(s * u, v) for u, v in sec], path, closed=True); sweep("Window seal", PLASTIC, I4, [(s * u, v) for u, v in ((-0.016, -0.04), (-0.016, 0.016), (0.004, 0.024), (0.004, -0.04))], path, closed=True)
        for i in (round(q * n / 8) % n for q in range(8)): p, side, N = path[i]; M = Matrix.Translation(p + side * s * 0.052 + N * 0.047) @ N.to_track_quat("Z", "Y").to_matrix().to_4x4(); fcyl("Window bolt", BRUSHED, M, 0.011, 0.008, (0, 0, 0), "z", 6)
        # Lining of the opening, from the frame out to the glass.
        def quad(name, m, ps):
            bm = bmesh.new(); f = bm.faces.new([bm.verts.new(p) for p in ps]); f.normal_update()
            if f.normal.dot(rv * 4.2 + Vector((0, 0, mid)) - f.calc_center_median()) < 0: f.normal_flip()
            mesh_obj(bm, name, [m])
        P = lambda r, t, z: rv * (r * r - t * t) ** 0.5 + tv * t + Vector((0, 0, z)); g = 0.006
        lin = lambda z: [(inner_radius(z) + 0.03, z), (shell_radius(z) - 0.09, z)]
        quad("Window sill", TIMBER, [P(lin(z0 + g)[j][0], t, z0 + g) for j, t in ((0, -w), (0, w), (1, w), (1, -w))]); quad("Window head", PANEL, [P(lin(z1 - g)[j][0], t, z1 - g) for j, t in ((0, -w), (0, w), (1, w), (1, -w))])
        for t in (-1, 1):
            for i in range(4): za, zb = z0 + (z1 - z0) * i / 4, z0 + (z1 - z0) * (i + 1) / 4; quad("Window jamb", PANEL, [P(lin(za)[0][0], t * (w - g), za), P(lin(za)[1][0], t * (w - g), za), P(lin(zb)[1][0], t * (w - g), zb), P(lin(zb)[0][0], t * (w - g), zb)])
        W = Matrix.Translation(rv * (inner_radius(z1) + 0.16) + Vector((0, 0, z1 - 0.075))) @ Matrix((tv * -1, Vector((0, 0, 1)), rv * -1)).transposed().to_4x4(); fcyl("Blind roller", GREY, W, 0.045, 2 * w - 0.03, (0, 0, 0), "x", 12)
        drop = (0, 0.35, 0, 0, 0.62, 0, 0.2, 0, 0, 0.45, 0, 0.3)[k]
        if drop: fbox("Blind", CLOTH_SAND, (2 * w - 0.10, drop, 0.006), W, (0, -drop / 2, -0.04), bevel=0.0001); fbox("Blind bar", BRUSHED, (2 * w - 0.08, 0.025, 0.018), W, (0, -drop - 0.01, -0.04), bevel=0.005)

def cove():
    """The light cove at the spring line: a shelf with a lamp in its underside, a timber lip, and a line of light behind it."""
    spin("Cove shelf", PANEL, [(5.21, 3.005), (5.105, 3.005), (5.105, 3.04), (5.065, 3.04), (5.065, 3.005), (4.935, 3.005), (4.925, 3.015), (4.925, 3.06), (5.21, 3.06)], 96)
    spin("Cove lamp", WARM, [(5.100, 3.012), (5.070, 3.012), (5.070, 3.03), (5.100, 3.03)], 96); spin("Cove lip", TIMBER, [(4.920, 3.000), (4.902, 3.006), (4.898, 3.014), (4.898, 3.112), (4.904, 3.120), (4.918, 3.120), (4.923, 3.112), (4.923, 3.006)], 96)
    spin("Cove line", WARM, [(5.21, 3.175), (5.172, 3.18), (5.172, 3.198), (5.21, 3.203)], 96)
    for k in range(12):
        for s in (-1, 1) if k % 3 else ():
            a = math.radians(k * 30 + s * 7); at = (5.0 * math.cos(a), 5.0 * math.sin(a)); fcyl("Downlight", METAL, I4, 0.042, 0.014, (*at, 3.0), "z", 12, 0.036); fcyl("Downlight lamp", WARM, I4, 0.028, 0.004, (*at, 2.9915), "z", 10)

def oculus():
    """The lamp at the top: twelve lit panes in a frame round a boss that holds the hologram's upper lens."""
    z = 8.655; spin("Oculus frame", METAL, [(1.62, z - 0.05), (1.66, z - 0.075), (1.92, z - 0.075), (1.99, z - 0.03), (1.99, z + 0.05), (1.62, z + 0.05)], 72); spin("Oculus back", PANEL, [(0, z + 0.03), (1.95, z + 0.03)], closed=False, up=False)
    for k in range(12):
        a0 = k * 30 + 15; r0, r1 = 0.74, 1.62; bm = bmesh.new(); lo = [[bm.verts.new((r * math.cos(a), r * math.sin(a), z)) for r in (r0, r1)] for a in [math.radians(a0 + 1.2 + 27.6 * i / 6) for i in range(7)]]
        for i in range(6): bm.faces.new((lo[i][0], lo[i + 1][0], lo[i + 1][1], lo[i][1]))
        bm.normal_update(); bm.faces.ensure_lookup_table()
        if bm.faces[0].normal.z > 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
        mesh_obj(bm, "Oculus pane", [WARM]); a = math.radians(a0); box("Oculus bar", METAL, (0.93, 0.05, 0.07), (1.18 * math.cos(a), 1.18 * math.sin(a), z - 0.022), rot=(0, 0, a), bevel=0.010)
        fcyl("Oculus bolt", BRUSHED, I4, 0.016, 0.012, (1.79 * math.cos(a), 1.79 * math.sin(a), z - 0.08), "z", 6)
    spin("Oculus ring", BRUSHED, [(1.17, z - 0.045), (1.17, z - 0.004), (1.20, z - 0.004), (1.20, z - 0.045)], 48)
    spin("Oculus boss", METAL, [(0, z - 0.10), (0.52, z - 0.10), (0.74, z - 0.06), (0.78, z - 0.02), (0.78, z + 0.03), (0, z + 0.03)], 48)
    spin("Oculus lens seat", BRUSHED, [(0.13, z - 0.10), (0.15, z - 0.135), (0.23, z - 0.135), (0.27, z - 0.10)], 40, closed=False, up=False); spin("Oculus lens", CYAN, [(0, z - 0.125), (0.14, z - 0.112)], 24, closed=False, up=False)
    for k in range(8): a = math.pi / 4 * k; fcyl("Boss vent", PLASTIC, I4, 0.03, 0.006, (0.41 * math.cos(a), 0.41 * math.sin(a), z - 0.101), "z", 10)


# ------------------------------------------------------------------ wall quarters
def service_band():
    """Above the panels in every bay: a service duct with an air slot and an access panel, under the cove."""
    for s in (-1, 1):
        x = s * (X1 + 0.10) / 2; w = X1 - 0.10; fbox("Service duct", PANEL, (w, 0.225, 0.085), I4, (x, 2.83, 0.043), bevel=0.012); fbox("Service seam", PLASTIC, (0.006, 0.225, 0.004), I4, (x - 0.52, 2.83, 0.0845), bevel=0.0001); fbox("Service seam", PLASTIC, (0.006, 0.225, 0.004), I4, (x + 0.52, 2.83, 0.0845), bevel=0.0001)
        louvre(I4, x, 2.83, 0.86, 0.13, 4, GREY, 0.084); fasteners(I4, x - 0.88, 2.83, 0.60, 0.19, 0.088, 0.04, r=0.009); fasteners(I4, x + 0.88, 2.83, 0.60, 0.19, 0.088, 0.04, r=0.009)

def wainscot(x0, x1, y0=0.012):
    strips(x0, x1, y0, CAP - 0.055); cap(x0, x1)

def quilts(x0, x1, y0=CAP + 0.03, y1=TOP, nx=5, ny=4, n=2, material=None):
    w = (x1 - x0) / n
    for k in range(n): quilt(I4, x0 + (k + 0.5) * w, (y0 + y1) / 2, w - 0.018, y1 - y0, max(1, nx // n), ny, material)

def lounge():
    service_band(); O, T = CLOTH_ORANGE, CLOTH_SLATE
    for s in (-1, 1): a, b = sorted((s * 0.10, s * X1)); wainscot(a, b)
    bench(-2.58, -0.36, 3, O, T, (True, False)); bench(0.36, 2.58, 3, O, T, (False, True))
    # The table between the benches: timber top, a shelf with books, a lamp, mugs and a game of draughts.
    fbox("Bench table side", SLAT, (0.040, 0.545, 0.44), I4, (-0.325, 0.2725, 0.36), bevel=0.008); fbox("Bench table side", SLAT, (0.040, 0.545, 0.44), I4, (0.325, 0.2725, 0.36), bevel=0.008); fbox("Bench table top", TIMBER, (0.71, 0.036, 0.485), I4, (0, 0.562, 0.365), bevel=0.011)
    fbox("Table shelf", TIMBER, (0.61, 0.022, 0.42), I4, (0, 0.24, 0.36), bevel=0.005); fbox("Table back", CLOTH_SLATE, (0.61, 0.50, 0.012), I4, (0, 0.29, 0.158), bevel=0.0001); fbox("Table toe", PLASTIC, (0.61, 0.07, 0.36), I4, (0, 0.035, 0.34), bevel=0.0001); fbox("Table deck", TIMBER, (0.61, 0.018, 0.40), I4, (0, 0.080, 0.36), bevel=0.004)
    rd = random.Random(4); books(-0.29, 0.02, 0.252, 0.52, rd, 0.24); fbox("Game box", CLOTH_TEAL, (0.20, 0.045, 0.24), I4, (0.17, 0.274, 0.42), bevel=0.005); fbox("Game box", CLOTH_SAND, (0.18, 0.040, 0.22), I4, (0.165, 0.317, 0.42), rot=(0, 0.12, 0), bevel=0.005)
    stow_bag(I4, 0.0, 0.158, 0.36, 0.13, 0.24, CLOTH_SAND, None, None, 0.30)
    F = Matrix.Translation((-0.19, 0.580, 0.25)) @ UPRIGHT; turn(F, "Lamp base", BRUSHED, [(0, 0), (0.055, 0), (0.058, 0.010), (0.012, 0.018), (0.008, 0.03), (0.008, 0.22), (0, 0.22)], seg=18); turn(F, "Lamp shade", QUILT, [(0.046, 0.328), (0.080, 0.18), (0.085, 0.18), (0.050, 0.33), (0.046, 0.328)], seg=24); turn(F, "Lamp glow", WARM, [(0, 0.19), (0.035, 0.20), (0.04, 0.24), (0.02, 0.28), (0, 0.285)], seg=14)
    mug(0.05, 0.580, 0.50, PANEL, 0.6); mug(0.25, 0.580, 0.42, CLOTH_ORANGE, 2.4); fbox("Tablet", PLASTIC, (0.17, 0.009, 0.24), I4, (0.20, 0.585, 0.245), rot=(0, 0.3, 0), bevel=0.003)
    # Left: a bookcase over the bench, with a hot drinks niche in it.
    x0, x1, y0, y1, d = -2.50, -0.22, 1.40, 2.62, 0.215; w = x1 - x0; xm = (x0 + x1) / 2; fbox("Shelf back", CLOTH_SLATE, (w - 0.02, y1 - y0 - 0.02, 0.012), I4, (xm, (y0 + y1) / 2, 0.010), bevel=0.0001)
    for y in (y0 + 0.016, y1 - 0.016): fbox("Shelf case", TIMBER, (w, 0.032, d), I4, (xm, y, d / 2 + 0.004), bevel=0.007)
    cols = (x0 + 0.014, x0 + 0.80, x0 + 1.56, x1 - 0.014)
    for x in cols: fbox("Shelf upright", SLAT, (0.028, y1 - y0 - 0.064, d - 0.008), I4, (x, (y0 + y1) / 2, d / 2 + 0.003), bevel=0.005)
    lv = (y0 + 0.032, y0 + 0.432, y0 + 0.822); shelf = lambda c, y: (fbox("Shelf board", TIMBER, (cols[c + 1] - cols[c] - 0.03, 0.022, d - 0.016), I4, ((cols[c] + cols[c + 1]) / 2, y - 0.011, d / 2), bevel=0.004), pipe("Shelf rail", BRUSHED, I4, [(cols[c] + 0.012, y + 0.055, d - 0.012), (cols[c + 1] - 0.012, y + 0.055, d - 0.012)], 0.005, 6))
    for c in range(3):
        for y in lv[1:]: shelf(c, y)
        pipe("Shelf rail", BRUSHED, I4, [(cols[c] + 0.012, lv[0] + 0.055, d - 0.012), (cols[c + 1] - 0.012, lv[0] + 0.055, d - 0.012)], 0.005, 6)
        lamp_strip(I4, (cols[c] + 0.05, y1 - 0.052, d - 0.05), (cols[c + 1] - 0.05, y1 - 0.052, d - 0.05), 0.045, up=(0, 1, 0)); 
    z = d - 0.045; rd = random.Random(11); a, b, c_, e = cols
    books(a + 0.03, a + 0.52, lv[0], z, rd); books(a + 0.03, b - 0.03, lv[1], z, rd); books(a + 0.30, b - 0.05, lv[2], z, rd, 0.25); books(b + 0.03, b + 0.42, lv[1], z, rd); books(b + 0.26, c_ - 0.03, lv[0], z, rd); books(b + 0.03, b + 0.30, lv[2], z, rd, 0.25)
    F = Matrix.Translation((a + 0.66, lv[0], 0.11)) @ UPRIGHT; turn(F, "Pot", COPPER, [(0, 0), (0.045, 0), (0.058, 0.09), (0.052, 0.09), (0.048, 0.075), (0, 0.075)], seg=18)
    for k in range(9): leaf((a + 0.66, lv[0] + 0.075, 0.115), k * 2.4 + 0.3, 0.13, 0.055, 0.03, 1.3, rd, rows=5)
    F = Matrix.Translation((a + 0.17, lv[2], 0.11)) @ UPRIGHT; turn(F, "Globe stand", BRUSHED, [(0, 0), (0.06, 0), (0.06, 0.008), (0.01, 0.016), (0.01, 0.05), (0, 0.05)], seg=18); turn(F, "Mars globe", CLOTH_ORANGE, [(0.082 * math.sin(math.pi * i / 10), 0.13 - 0.082 * math.cos(math.pi * i / 10)) for i in range(11)], seg=22); turn(F, "Mars globe cap", PANEL, [(0.083 * math.sin(math.pi * i / 10), 0.13 - 0.083 * math.cos(math.pi * i / 10)) for i in range(9, 11)], seg=22)
    fring("Globe ring", BRUSHED, F, 0.092, 0.003, (0, 0, 0.13), "y", 24, 5)
    F = Matrix.Translation((b + 0.60, lv[1], 0.11)) @ UPRIGHT      # a model rocket
    turn(F, "Model rocket", PANEL, [(0, 0.03), (0.016, 0.02), (0.026, 0.05), (0.026, 0.20), (0.018, 0.255), (0, 0.29)], seg=14); turn(F, "Model rocket band", CLOTH_ORANGE, [(0.0268, 0.15), (0.0268, 0.18)], seg=14); fcyl("Model stand", PLASTIC, F, 0.045, 0.014, (0, 0, 0.007), "z", 18)
    for k in range(3): fbox("Model fin", CLOTH_ORANGE, (0.045, 0.004, 0.055), F @ Matrix.Rotation(k * 2.094, 4, "Z"), (0.035, 0, 0.05), bevel=0.0001)
    stow_bag(I4, b + 0.52, lv[2] + 0.105, 0.36, 0.20, 0.15, CLOTH_TEAL, None, "CARDS", 0.03); fbox("Book", CLOTH_SAND, (0.22, 0.03, 0.15), I4, (b + 0.14, lv[0] + 0.016, 0.115), bevel=0.003); fbox("Book", CLOTH_TEAL, (0.19, 0.025, 0.14), I4, (b + 0.13, lv[0] + 0.044, 0.115), rot=(0, 0.1, 0), bevel=0.003)
    m = (c_ + e) / 2      # drinks: a boiler with a tap, mugs on hooks, jars
    fbox("Boiler", PANEL, (0.24, 0.30, 0.15), I4, (c_ + 0.17, lv[0] + 0.152, 0.10), bevel=0.018); fbox("Boiler face", PLASTIC, (0.17, 0.07, 0.006), I4, (c_ + 0.17, lv[0] + 0.245, 0.177), bevel=0.002); label(I4, "92 C", c_ + 0.15, lv[0] + 0.245, 0.1808, 0.034, D_AMBER); fcyl("Boiler light", D_GREEN, I4, 0.006, 0.003, (c_ + 0.235, lv[0] + 0.245, 0.181), "z", 8)
    pipe("Boiler tap", BRUSHED, I4, [(c_ + 0.17, lv[0] + 0.17, 0.17), (c_ + 0.17, lv[0] + 0.17, 0.205), (c_ + 0.17, lv[0] + 0.14, 0.207)], 0.008, 8); mug(c_ + 0.36, lv[0], 0.12, CLOTH_TEAL, 0.4)
    for k, mm in enumerate((CLOTH_ORANGE, PANEL, CLOTH_SLATE, CLOTH_SAND, PANEL)): mug(c_ + 0.10 + k * 0.125, lv[1], 0.13, mm, 0.5 + k * 0.9)
    for k, mm in enumerate((SOIL, COPPER, I_OLIVE, CLOTH_SAND)):
        F = Matrix.Translation((c_ + 0.10 + k * 0.115, lv[2], 0.12)) @ UPRIGHT; turn(F, "Jar", mm, [(0, 0), (0.042, 0), (0.044, 0.006), (0.044, 0.11), (0.036, 0.125), (0, 0.125)], seg=16); fcyl("Jar lid", BRUSHED, F, 0.040, 0.022, (0, 0, 0.136), "z", 16, None, 0.004); fbox("Jar label", PANEL, (0.045, 0.045, 0.002), I4, (c_ + 0.10 + k * 0.115, lv[2] + 0.06, 0.164), bevel=0.0001)
    fbox("Tea box", CLOTH_ORANGE, (0.10, 0.15, 0.12), I4, (e - 0.10, lv[2] + 0.076, 0.10), bevel=0.004); label(I4, "TEA", e - 0.10, lv[2] + 0.10, 0.1615, 0.032, PANEL)
    # Right: padded wall with the crew's pictures on a rail.
    quilts(0.12, X1 - 0.02, nx=6, ny=3, n=3); fbox("Picture rail", TIMBER, (2.42, 0.045, 0.040), I4, (1.35, 2.575, 0.055), bevel=0.008); 
    for x, y, w, h, s in ((0.52, 2.02, 0.56, 0.44, "mars"), (1.27, 2.03, 0.74, 0.52, "crew"), (1.92, 2.13, 0.36, 0.46, "launch"), (2.33, 1.98, 0.34, 0.40, "earth")): picture(x, y, w, h, s, 0.062)
    placard(I4, 1.27, 1.70, "CREW 05 / LANDING DAY", 0.34, 0.040, 0.058, BRUSHED); placard(I4, 0.52, 1.735, "ARSIA MONS", 0.20, 0.036, 0.058, BRUSHED)

def garden():
    service_band(); wainscot(0.10, X1); bench(0.30, 2.58, 3, CLOTH_SAND, CLOTH_SLATE, (True, True)); rd = random.Random(8)
    # Right of the rib: padded wall with the air and water board (its screens are flat: see screens()).
    quilts(0.12, 0.62, nx=1, ny=4, n=1); quilts(2.06, X1 - 0.02, nx=1, ny=4, n=1); plate(I4, 1.34, 2.015, 1.40, 1.31, GREY, 0.022)
    for k, (t, v) in enumerate((("HUB AIR", 0.62), ("RETURN", 0.48), ("LOOP", 0.70))): gauge(I4, 0.94 + k * 0.40, 1.52, 0.062, 0.022, v, t)
    # Left: the planter wall. A long timber-clad trough, a grow light on brackets, wires for the climbers, water at the end.
    x0, x1 = -2.56, -0.14; w, x = x1 - x0, (x0 + x1) / 2; fbox("Bench toe", PLASTIC, (w - 0.05, 0.08, 0.44), I4, (x, 0.04, 0.25), bevel=0.0001); fbox("Planter tub", PLASTIC, (w, 0.435, 0.50), I4, (x, 0.2975, 0.29), bevel=0.008)
    for q in range(5): fbox("Planter board", TIMBER, (w - 0.09, 0.084, 0.020), I4, (x, 0.128 + q * 0.092, 0.550), bevel=0.006)
    for q in (x0 + 0.02, x1 - 0.02, x - 0.40, x + 0.40): fbox("Planter strap", METAL, (0.045, 0.485, 0.034), I4, (q, 0.315, 0.553), bevel=0.006)
    for a, b, c, d in ((x, 0.585, w, 0.05), (x, 0.065, w, 0.05)): fbox("Planter rim", METAL, (c, 0.030, d), I4, (a, 0.555, b), bevel=0.007)
    for q in (x0 + 0.02, x1 - 0.02): fbox("Planter rim", METAL, (0.04, 0.030, 0.56), I4, (q, 0.555, 0.325), bevel=0.007)
    fbox("Toe lamp", WARM, (w - 0.12, 0.010, 0.014), I4, (x, 0.0745, 0.500), bevel=0.0001); bm = bmesh.new(); g = []
    for i in range(25): g.append([bm.verts.new((x0 + 0.03 + (w - 0.06) * i / 24, 0.538 + 0.014 * mnoise.noise(Vector((i * 0.9, j * 1.3, 2))), 0.06 + 0.51 * j / 6)) for j in range(7)])
    for i in range(24):
        for j in range(6): bm.faces.new((g[i][j], g[i][j + 1], g[i + 1][j + 1], g[i + 1][j]))
    mesh_obj(bm, "Planter soil", [SOIL]); plate(I4, x, 1.62, w, 2.10, PANEL, 0.020, bolts=False)
    for y in (0.72, 2.14):       # trellis: two rails and tight wires
        pipe("Trellis rail", BRUSHED, I4, [(x0 + 0.06, y, 0.075), (x1 - 0.06, y, 0.075)], 0.009, 8)
        for q in range(5): fcyl("Trellis stud", BRUSHED, I4, 0.007, 0.06, (x0 + 0.10 + q * (w - 0.20) / 4, y, 0.047), "z", 8)
    wires = [x0 + 0.16 + q * (w - 0.32) / 12 for q in range(13)]
    for q in wires: pipe("Trellis wire", STEEL, I4, [(q, 0.72, 0.078), (q, 2.14, 0.078)], 0.0022, 4)
    for y in (1.08, 1.44, 1.80): pipe("Trellis wire", STEEL, I4, [(x0 + 0.08, y, 0.074), (x1 - 0.08, y, 0.074)], 0.0022, 4)
    for q, top in ((wires[1], 1.95), (wires[4], 1.55), (wires[6], 2.08), (wires[9], 1.72), (wires[11], 2.10)):      # climbers
        n = int((top - 0.55) / 0.075); vine = [Vector((q + 0.055 * math.sin(i * 0.8 + q), 0.54 + (top - 0.54) * i / n, 0.088 + 0.012 * math.cos(i * 1.6))) for i in range(n + 1)]; pipe("Vine", LEAF, I4, vine[::3] + ([vine[-1]] if n % 3 else []), 0.004, 4)
        for i, p in enumerate(vine[1:]):
            for s in (0, 1) if i % 3 else (0,): leaf(p, (0.75 if (i + s) % 2 else 2.4) + rd.uniform(-0.3, 0.3), rd.uniform(0.12, 0.17) * (1.15 - 0.5 * i / n), rd.uniform(0.10, 0.125) * (1.15 - 0.5 * i / n), 0.035, 0.5, rd, 0.12, 4, el=-30)
    for cx, kind in ((-2.27, "lily"), (-1.88, "broad"), (-1.45, "lily"), (-1.02, "broad"), (-0.62, "lily"), (-0.33, "small")):
        n, ln, wd, st = {"lily": (12, 0.30, 0.115, 0.24), "broad": (9, 0.40, 0.22, 0.42), "small": (10, 0.22, 0.10, 0.14)}[kind]
        for i in range(n):
            an = i * 2.4 + cx; k = rd.uniform(0.75, 1.1) * (1 if math.sin(an) > -0.3 else 0.8); leaf((cx + 0.03 * math.cos(an), 0.54, 0.34 + 0.03 * math.sin(an)), an, ln * k, wd * k, st * rd.uniform(0.55, 1.35), rd.uniform(0.35, 1.05), rd, 0.28, 5 if kind == "broad" else 4)
        if kind == "lily":
            for i in range(2): leaf((cx, 0.54, 0.35), 1.2 + i * 1.3 + cx, 0.12, 0.065, 0.40 + 0.06 * i, 0.5, rd, 0.5, 5, QUILT)
    for cx in (-2.08, -1.66, -1.22, -0.80):      # low ones spilling over the front
        for i in range(7): leaf((cx + rd.uniform(-0.12, 0.12), 0.555, 0.46 + rd.uniform(-0.03, 0.03)), rd.uniform(0.5, 2.6), rd.uniform(0.10, 0.15), rd.uniform(0.06, 0.08), rd.uniform(0.05, 0.10), rd.uniform(2.2, 3.4), rd, 0.2, 4)
    for q in (x0 + 0.12, x, x1 - 0.12):        # the grow light over it
        pipe("Lamp arm", METAL, I4, [(q, 2.50, 0.02), (q, 2.50, 0.34)], 0.011, 8); fcyl("Lamp boss", BRUSHED, I4, 0.030, 0.014, (q, 2.50, 0.027), "z", 14); pipe("Lamp stay", METAL, I4, [(q, 2.34, 0.02), (q, 2.49, 0.24)], 0.006, 6)
    lamp_strip(I4, (x0 + 0.05, 2.468, 0.36), (x1 - 0.05, 2.468, 0.36), 0.12, COOL, (0, 1, 0), GREY)
    pipe("Water pipe", COPPER, I4, [(x1 - 0.10, 2.66, 0.045), (x1 - 0.10, 0.80, 0.045), (x1 - 0.10, 0.62, 0.10), (x1 - 0.10, 0.50, 0.12)], 0.011, 8); valve(Matrix.Translation((0, 0, 0.055)), x1 - 0.10, 1.30, 0.045, 0.045, CABLE_BLUE)
    for y in (0.95, 1.65, 2.25): fbox("Pipe clip", GREY, (0.05, 0.022, 0.05), I4, (x1 - 0.10, y, 0.040), bevel=0.004)
    pipe("Drip line", PLASTIC, I4, [(x1 - 0.10, 0.575, 0.12), (x0 + 0.08, 0.575, 0.12)], 0.007, 6); placard(I4, x0 + 0.24, 2.27, "HUB GARDEN", 0.24, 0.05, 0.020, I_OLIVE, PANEL); placard(I4, x, 0.312, "WATER BY HAND ON DAYS 2 AND 5", 0.66, 0.066, 0.561, PANEL)

def operations():
    service_band()
    for s in (-1, 1):
        a, b = sorted((s * 0.10, s * X1)); x = (a + b) / 2; fbox("Acoustic wall", CLOTH_SLATE, (b - a, 1.71, 0.030), I4, (x, 1.835, 0.015), bevel=0.008)
        for q in (-1, 0, 1): fbox("Acoustic seam", PLASTIC, (0.008, 1.64, 0.004), I4, (x + q * 0.62, 1.86, 0.030), bevel=0.0001)
        strips(a, b, 0.012, 0.90)
    # The desk: one curved timber top on three equipment cabinets, open to stand or perch between them.
    fbox("Bench desk top", TIMBER, (5.10, 0.040, 0.56), I4, (0, 0.965, 0.315), bevel=0.008); fbox("Bench desk edge", METAL, (5.06, 0.030, 0.52), I4, (0, 0.930, 0.310), bevel=0.005); fbox("Desk lamp", WARM, (4.96, 0.008, 0.014), I4, (0, 0.913, 0.52), bevel=0.0001)
    for x, w, kind in ((-2.14, 0.80, 0), (0, 0.84, 1), (2.14, 0.80, 2)):
        fbox("Bench console", GREY, (w, 0.83, 0.47), I4, (x, 0.50, 0.285), bevel=0.010); fbox("Console toe", PLASTIC, (w - 0.05, 0.085, 0.42), I4, (x, 0.0425, 0.27), bevel=0.0001); z = 0.520
        if kind == 0:
            hatch(I4, x, 0.72, w - 0.09, 0.32, "RADIO", PANEL, z); louvre(I4, x, 0.32, w - 0.09, 0.36, 9, GREY, z)
        elif kind == 1:       # a rack with drawn-out units
            for q, (h, m) in enumerate(((0.13, PANEL), (0.09, GREY), (0.13, PANEL), (0.09, GREY), (0.20, PANEL))):
                y = 0.86 - sum((0.13, 0.09, 0.13, 0.09, 0.20)[:q]) - h / 2 - q * 0.012; fbox("Rack unit", m, (w - 0.08, h, 0.024), I4, (x, y, z + 0.012), bevel=0.005)
                for s in (-1, 1): pipe("Rack handle", BRUSHED, I4, [(x + s * (w / 2 - 0.085), y - h * 0.3, z + 0.02), (x + s * (w / 2 - 0.085), y - h * 0.3, z + 0.055), (x + s * (w / 2 - 0.085), y + h * 0.3, z + 0.055), (x + s * (w / 2 - 0.085), y + h * 0.3, z + 0.02)], 0.007, 4)
                for j in range(7 if q % 2 else 4): fbox("Rack light", (D_GREEN, D_CYAN, D_GREEN, D_AMBER, D_GREEN, D_CYAN, D_DIM)[(j + q) % 7], (0.012, 0.006, 0.002), I4, (x - 0.16 + j * 0.028, y + h * 0.18, z + 0.0252), bevel=0.0001)
                if q % 2 == 0: fbox("Rack slot", PLASTIC, (0.20, 0.012, 0.002), I4, (x + 0.12, y - h * 0.1, z + 0.0245), bevel=0.0001); placard(I4, x + 0.13, y + h * 0.22, ("COMMS A", "", "STORE", "", "BATTERY")[q], 0.12, 0.028, z + 0.024, PANEL)
        else:
            for q in range(3): fbox("Desk drawer", PANEL, (w - 0.09, 0.235, 0.022), I4, (x, 0.775 - q * 0.247, z + 0.011), bevel=0.006); fbox("Drawer pull", PLASTIC, (0.18, 0.028, 0.006), I4, (x, 0.845 - q * 0.247, z + 0.024), bevel=0.0001); fbox("Drawer lip", BRUSHED, (0.17, 0.010, 0.014), I4, (x, 0.861 - q * 0.247, z + 0.027), bevel=0.003); placard(I4, x - 0.24, 0.72 - q * 0.247, ("CHARTS", "RADIOS", "SPARES")[q], 0.16, 0.044, z + 0.022, GREY)
    for x in (-1.08, 1.08):        # in the openings: a cable tray, and a perch stool pushed in
        fbox("Cable tray", METAL, (1.24, 0.012, 0.13), I4, (x, 0.845, 0.125), bevel=0.003); fbox("Cable tray lip", METAL, (1.24, 0.05, 0.008), I4, (x, 0.868, 0.19), bevel=0.002); cables(I4, [(x - 0.62, 0.865, 0.12), (x + 0.62, 0.865, 0.12)], across=(0, 0, 1), clamp=0.5)
        F = Matrix.Translation((x + 0.12, 0, 0.34)) @ UPRIGHT; turn(F, "Bench stool foot", METAL, [(0, 0), (0.19, 0), (0.195, 0.012), (0.17, 0.028), (0.03, 0.045), (0, 0.045)], seg=26); fcyl("Stool post", BRUSHED, F, 0.024, 0.52, (0, 0, 0.30), "z", 14); fring("Stool ring", BRUSHED, F, 0.13, 0.009, (0, 0, 0.24), "z", 24, 6)
        for k in range(3): pipe("Stool spoke", BRUSHED, F, [(0.02 * math.cos(k * 2.09), 0.02 * math.sin(k * 2.09), 0.24), (0.125 * math.cos(k * 2.09), 0.125 * math.sin(k * 2.09), 0.24)], 0.006, 6)
        turn(F, "Stool seat", CLOTH_ORANGE, [(0, 0.56), (0.13, 0.56), (0.165, 0.575), (0.172, 0.60), (0.160, 0.625), (0.10, 0.638), (0, 0.640)], seg=26); fring("Stool piping", CLOTH_SLATE, F, 0.170, 0.005, (0, 0, 0.602), "z", 28, 5)
    # On the desk: control panels, keyboards, a trackball, and what people leave there.
    for x, kind in ((-1.13, 0), (0.0, 1), (1.13, 0)):
        V = Matrix.Translation((x, 0.990, 0.40)) @ Matrix.Rotation(-math.pi / 2 + 0.13, 4, "X"); fbox("Keyboard", PLASTIC, (0.46, 0.16, 0.020), V, (0, 0, 0.004), bevel=0.006)
        for r in range(4):
            for c in range(14):
                if r == 3 and 3 < c < 10: continue
                fbox("Key", CLOTH_ORANGE if (r, c) == (0, 0) else GREY, (0.024, 0.026, 0.006), V, (-0.198 + c * 0.0305, 0.054 - r * 0.034, 0.0165), bevel=0.0001)
        fbox("Key", GREY, (0.175, 0.026, 0.006), V, (0, 0.054 - 3 * 0.034, 0.0165), bevel=0.0001)
        if kind:       # the middle seat: a sloped panel with guarded switches, sticks and dials
            for s in (-1, 1):
                V = Matrix.Translation((s * 0.50, 1.000, 0.36)) @ Matrix.Rotation(-math.pi / 2 + 0.34, 4, "X"); fbox("Control panel", METAL, (0.40, 0.26, 0.060), V, (0, 0, 0.0), bevel=0.010); fbox("Control field", GREY, (0.36, 0.22, 0.004), V, (0, 0, 0.031), bevel=0.001)
                for i in range(4):
                    for j in range(2): u, v = -0.13 + i * 0.05, 0.065 - j * 0.055; fcyl("Switch seat", BRUSHED, V, 0.010, 0.006, (u, v, 0.035), "z", 10); fbox("Switch", PLASTIC if (i + j) % 3 else RED, (0.007, 0.010, 0.024), V, (u, v, 0.046), rot=(0.4 if j else -0.4, 0, 0), bevel=0.002)
                for i in range(3): fcyl("Dial", PLASTIC, V, 0.017, 0.020, (-0.12 + i * 0.055, -0.065, 0.042), "z", 16, 0.014); fbox("Dial mark", PANEL, (0.003, 0.012, 0.001), V, (-0.12 + i * 0.055, -0.058, 0.0525), bevel=0.0001)
                fcyl("Stick boot", RUBBER, V, 0.040, 0.030, (0.115, 0.0, 0.046), "z", 18, 0.018); turn(V, "Stick", PLASTIC, [(0, 0.05), (0.010, 0.05), (0.010, 0.08), (0.018, 0.10), (0.020, 0.145), (0.012, 0.165), (0, 0.168)], (0.115, 0, 0), 14); placard(V, 0.0, 0.098, ("ROVER", "ANTENNA")[s > 0], 0.12, 0.020, 0.033, PANEL)
    mug(-0.86, 0.985, 0.30, PANEL, 0.2); mug(1.52, 0.985, 0.42, CLOTH_ORANGE, 1.2)
    fbox("Notebook", CLOTH_TEAL, (0.15, 0.014, 0.21), I4, (1.66, 0.993, 0.30), rot=(0, 0.25, 0), bevel=0.003); fbox("Pencil", I_OCHRE, (0.007, 0.007, 0.15), I4, (1.67, 1.004, 0.30), rot=(0, 0.6, 0), bevel=0.0001)
    for k, (x, m) in enumerate(((-2.32, 0), (-2.22, 1), (-2.12, 2))):     # radios in their charger
        if k == 0: fbox("Radio charger", PLASTIC, (0.34, 0.045, 0.11), I4, (-2.22, 1.007, 0.22), bevel=0.008)
        fbox("Radio", GREY if k != 1 else CLOTH_ORANGE, (0.056, 0.13, 0.034), I4, (x, 1.090, 0.22), rot=(-0.1, 0, 0), bevel=0.007); fcyl("Radio aerial", PLASTIC, I4, 0.006, 0.09, (x + 0.015, 1.195, 0.208), "y", 8); fbox("Radio screen", D_GREEN, (0.034, 0.020, 0.002), I4, (x, 1.108, 0.236), rot=(-0.1, 0, 0), bevel=0.0001)
    F = Matrix.Translation((2.28, 0.985, 0.25)) @ UPRIGHT; turn(F, "Lamp base", METAL, [(0, 0), (0.07, 0), (0.07, 0.016), (0.012, 0.024), (0, 0.024)], seg=20); pipe("Lamp arm", METAL, F, [(0, 0, 0.02), (0.03, 0.02, 0.26), (-0.14, -0.12, 0.40)], 0.007, 8)
    V = F @ Matrix.Translation((-0.15, -0.13, 0.385)) @ Matrix.Rotation(0.5, 4, "Y"); turn(V, "Lamp head", METAL, [(0.055, -0.045), (0.030, 0.02), (0.014, 0.035), (0, 0.035)], seg=18); turn(V, "Lamp glow", WARM, [(0, -0.036), (0.045, -0.034)], seg=16)
    # The rails the screens hang on, and the cables that feed them.
    for y in (1.60, 2.33):
        for s in (-1, 1):
            fbox("Screen rail", METAL, (2.10 if y < 2 else 1.74, 0.055, 0.028), I4, (s * (1.20 if y < 2 else 1.02), y, 0.085), bevel=0.006)
            for q in (0.30, 0.95, 1.60): fbox("Rail bracket", METAL, (0.05, 0.085, 0.050), I4, (s * q, y, 0.052), bevel=0.005)
    for s in (-1, 1): cables(I4, [(s * 0.20, 0.99, 0.045), (s * 0.20, 2.70, 0.045)], (PLASTIC, CABLE_BLUE, PLASTIC), across=(1, 0, 0), clamp=0.45)
    # Outer ends: the shift board with its cards, and the mission clock over the headset.
    fbox("Shift board", GREY, (0.50, 0.60, 0.016), I4, (-2.22, 2.17, 0.040), bevel=0.005); fbox("Shift field", PANEL, (0.46, 0.56, 0.003), I4, (-2.22, 2.17, 0.0495), bevel=0.0001); label(I4, "TODAY", -2.43, 2.405, 0.052, 0.042, PLASTIC, "LEFT")
    for i in range(3):
        for j in range(4):
            if (i, j) in ((2, 1), (1, 3), (2, 3)): continue
            fbox("Shift card", (CLOTH_SAND, I_OCHRE, CLOTH_TEAL, CLOTH_ORANGE, QUILT)[(i * 2 + j * 3) % 5], (0.115, 0.082, 0.002), I4, (-2.36 + i * 0.14, 2.31 - j * 0.105, 0.0525), rot=(0, 0, 0.05 * math.sin(i * 5 + j * 3)), bevel=0.0001); fbox("Shift line", PLASTIC, (0.075, 0.006, 0.001), I4, (-2.365 + i * 0.14, 2.325 - j * 0.105, 0.0540), bevel=0.0001)
    fbox("Clock", PLASTIC, (0.46, 0.20, 0.045), I4, (2.22, 2.33, 0.055), bevel=0.012); label(I4, "14:47:09", 2.22, 2.345, 0.0785, 0.080, D_AMBER, fit=0.38); label(I4, "MARS TIME, ARSIA", 2.22, 2.265, 0.0785, 0.024, D_CYAN)
    placard(I4, -2.30, 2.56, "OPERATIONS", 0.36, 0.070, 0.030, I_ORANGE, PANEL); fcyl("Headset hook", BRUSHED, I4, 0.007, 0.08, (2.42, 1.98, 0.065), "z", 8)
    V = Matrix.Translation((2.42, 1.90, 0.085)); pipe("Headset band", PLASTIC, V, [(-0.075, -0.02, 0), (-0.07, 0.07, 0), (0.07, 0.07, 0), (0.075, -0.02, 0)], 0.008, 8)
    for s in (-1, 1): fcyl("Headset cup", PLASTIC, V, 0.036, 0.030, (s * 0.075, -0.035, 0), "x", 16, None, 0.006); fcyl("Headset pad", CLOTH_SLATE, V, 0.032, 0.014, (s * 0.054, -0.035, 0), "x", 16)
    pipe("Headset lead", PLASTIC, V, [(0.075, -0.07, 0), (0.075, -0.28, -0.01), (0.03, -0.50, -0.02), (0.05, -0.86, 0.0)], 0.004, 5)

def screens():
    """Flat screens, hung straight (not bent round the drum) in front of their wall."""
    r = HUB_R_IN - 0.125
    def on(angle, x, y, w, h, title, kind, seed, tilt=0.06, back=0.0):
        W = rigid(angle, x, r - back); display(W, 0, y, w, h, title, kind, 0.022, seed, tilt=tilt); fbox("Screen mount", METAL, (0.20, 0.15, 0.10), W, (0, y, -0.026), bevel=0.012)
    on(45, 0.0, 1.545, 1.02, 0.62, "SITE MAP", "map", 5, back=0.02)
    for s in (-1, 1): on(45, s * 1.10, 1.545, 0.94, 0.56, ("POWER, LAST 24 H", "WEATHER")[s > 0], ("graph", "graph")[s > 0], 6 + s); on(45, s * 1.90, 1.545, 0.52, 0.50, ("DOORS", "ROVER")[s > 0], ("list", "rings")[s > 0], 20 + s)
    for x, w, t, k, q in ((-1.32, 0.78, "TANKS", "bars", 31), (-0.45, 0.80, "CREW ROTA", "list", 32), (0.45, 0.80, "BATTERIES", "rings", 34), (1.32, 0.78, "AIR", "bars", 37)): on(45, x, 2.28, w, 0.42, t, k, q, 0.20, 0.03)
    W = rigid(225, 1.34, HUB_R_IN - 0.045); display(W, 0, 2.18, 1.12, 0.60, "AIR AND WATER", "rings", 0.022, 12); fbox("Screen mount", METAL, (0.5, 0.3, 0.05), W, (0, 2.18, 0.0), bevel=0.01)

def emergency():
    service_band(); wainscot(0.10, X1); bench(0.30, 2.58, 3, CLOTH_SLATE, CLOTH_ORANGE, (True, True))
    # Right: open lockers over the bench with soft bags and a helmet, each strapped in.
    x0, x1, y0, y1, d = 0.24, 2.50, 1.40, 2.62, 0.30; w, xm = x1 - x0, (x0 + x1) / 2; ym = (y0 + y1) / 2; fbox("Locker back", GREY, (w - 0.02, y1 - y0 - 0.02, 0.012), I4, (xm, ym, 0.010), bevel=0.0001)
    for y in (y0 + 0.014, ym, y1 - 0.014): fbox("Locker board", PANEL, (w, 0.028, d), I4, (xm, y, d / 2 + 0.004), bevel=0.007)
    n = 4; cw = w / n
    for k in range(n + 1): fbox("Locker side", PANEL, (0.026, y1 - y0 - 0.05, d - 0.01), I4, (x0 + 0.013 + (w - 0.026) * k / n, ym, d / 2 + 0.003), bevel=0.005)
    what = (("bag", CLOTH_ORANGE, "RADIO KIT"), ("bag", CLOTH_SAND, "BLANKETS"), ("helmet",), ("bag", CLOTH_SAND, "WATER 6 L"), ("bag", CLOTH_SLATE, "TOOLS"), ("two",), ("bag", CLOTH_ORANGE, "TENT"), ("bag", CLOTH_TEAL, "FOOD 3 DAYS"))
    for k, it in enumerate(what):
        cx, cy = x0 + cw * (k % n + 0.5), (ym if k < n else y0) + 0.028 - (0.014 if k < n else 0); h = 0.52
        if it[0] == "bag": s = (0.44, 0.40, 0.47, 0.42)[k % 4]; stow_bag(I4, cx, cy + s / 2, cw - 0.07, s, 0.24, it[1], None, it[2], 0.03)
        elif it[0] == "two":
            for q, m in enumerate((CLOTH_SAND, CLOTH_ORANGE)): stow_bag(I4, cx, cy + 0.115 + q * 0.235, cw - 0.08, 0.225, 0.23, m, None, None, 0.03)
        else:
            F = Matrix.Translation((cx, cy, 0.165)) @ UPRIGHT; turn(F, "Helmet", PANEL, [(0.105, 0.0), (0.125, 0.02), (0.125, 0.05), (0.14, 0.09), (0.152, 0.17), (0.138, 0.25), (0.095, 0.31), (0.04, 0.336), (0, 0.34)], seg=26); fring("Helmet ring", BRUSHED, F, 0.122, 0.012, (0, 0, 0.018), "z", 28, 8)
            bm = bmesh.new(); g = [[bm.verts.new((rr * 1.03 * math.sin(a), -rr * 1.03 * math.cos(a), zz)) for rr, zz in ((0.135, 0.075), (0.146, 0.12), (0.152, 0.17), (0.146, 0.215), (0.132, 0.255))] for a in [math.radians(-68 + 136 * i / 12) for i in range(13)]]
            for i in range(12):
                for j in range(4): bm.faces.new((g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1]))
            o = mesh_obj(bm, "Helmet visor", [DISPLAY]); o.matrix_world = F; fbox("Helmet stripe", I_ORANGE, (0.03, 0.10, 0.004), F, (0, 0.03, 0.337), rot=(-0.15, 0, 0), bevel=0.001)
        fbox("Locker strap", CLOTH_SLATE, (cw - 0.03, 0.026, 0.004), I4, (cx, cy + 0.205, d + 0.004), bevel=0.001); fbox("Locker buckle", PLASTIC, (0.055, 0.042, 0.012), I4, (cx + 0.09, cy + 0.205, d + 0.008), bevel=0.004)
    # Left: a floor cabinet, and over it first aid, breathing air, the extinguisher and the way out.
    x0, x1 = -2.54, -0.16; w, x = x1 - x0, (x0 + x1) / 2; fbox("Console toe", PLASTIC, (w - 0.05, 0.085, 0.40), I4, (x, 0.0425, 0.25), bevel=0.0001); fbox("Bench body", PANEL, (w, 0.80, 0.44), I4, (x, 0.485, 0.265), bevel=0.010); fbox("Bench cabinet top", GREY, (w + 0.02, 0.032, 0.49), I4, (x, 0.902, 0.275), bevel=0.009)
    fbox("Toe lamp", WARM, (w - 0.12, 0.010, 0.014), I4, (x, 0.0795, 0.44), bevel=0.0001)
    for k, t in enumerate(("PRESSURE PATCHES", "THERMAL", "MASKS")): hatch(I4, x0 + w * (k + 0.5) / 3, 0.485, w / 3 - 0.05, 0.70, t, PANEL, 0.485, hinge=-1 if k < 2 else 1)
    fbox("Red line", RED, (w - 0.02, 0.026, 0.004), I4, (x, 0.872, 0.4865), bevel=0.001)
    crate_case(UPRIGHT, -2.17, -0.27, 0.918, 0.50, 0.34, 0.26, CLOTH_ORANGE, "TRAUMA KIT"); stow_bag(I4, -0.52, 1.048, 0.46, 0.26, 0.28, CLOTH_SAND, None, "BLANKETS", 0.12)
    plate(I4, x, 1.80, w, 1.72, PANEL, 0.022, bolts=False); fbox("Emergency header", RED, (w - 0.04, 0.10, 0.010), I4, (x, 2.605, 0.027), bevel=0.003); label(I4, "EMERGENCY", x0 + 0.10, 2.605, 0.0328, 0.068, PANEL, "LEFT"); label(I4, "ALARM: LIFT COVER, PUSH", x1 - 0.10, 2.605, 0.0328, 0.034, PANEL, "RIGHT")
    # first aid cabinet with its cross
    fbox("First aid box", PANEL, (0.66, 0.74, 0.11), I4, (-1.35, 2.09, 0.077), bevel=0.014); hatch(I4, -1.35, 2.09, 0.60, 0.68, None, PANEL, 0.131); 
    fbox("First aid field", I_OLIVE, (0.25, 0.25, 0.004), I4, (-1.37, 2.13, 0.1775), bevel=0.001)
    for a, b in ((0.17, 0.056), (0.056, 0.17)): fbox("First aid cross", PANEL, (a, b, 0.003), I4, (-1.37, 2.13, 0.1805 + (0.0008 if a > b else 0)), bevel=0.0001)
    label(I4, "FIRST AID", -1.37, 1.945, 0.1765, 0.052, PLASTIC)
    # breathing air: three small bottles in a cradle with a manifold and masks
    isogrid(I4, -2.17, 2.05, 0.68, 0.94, 0.17, BRUSHED, 0.022, 0.018)
    for k in range(3):
        cx = -2.37 + k * 0.20; bottle(UPRIGHT, cx, -0.135, 1.76, 0.070, 0.42, (PANEL, PANEL, PANEL)[k], CABLE_BLUE); pipe("Air hose", PLASTIC, I4, [(cx, 2.25, 0.135), (cx, 2.36, 0.135), (cx, 2.38, 0.062)], 0.007, 6)
        for y in (1.85, 2.08): fring("Bottle clamp", METAL, UPRIGHT, 0.073, 0.006, (cx, -0.135, y), "z", 16, 4)
    for y in (1.85, 2.08): fbox("Bottle cradle", METAL, (0.60, 0.040, 0.030), I4, (-2.17, y, 0.055), bevel=0.005)
    fbox("Bottle shelf", METAL, (0.62, 0.016, 0.17), I4, (-2.17, 1.750, 0.125), bevel=0.004); fbox("Air manifold", BRUSHED, (0.60, 0.05, 0.045), I4, (-2.17, 2.385, 0.060), bevel=0.008); placard(I4, -2.17, 2.475, "BREATHING AIR", 0.30, 0.045, 0.044, CABLE_BLUE, PANEL)
    # extinguisher, torch, alarm, way out
    fbox("Fire board", RED, (0.26, 0.64, 0.006), I4, (-0.80, 1.86, 0.025), bevel=0.002); extinguisher(I4, -0.80, 1.83, 0.028); label(I4, "FIRE", -0.80, 2.135, 0.0288, 0.050, PANEL)
    b = -0.40; fbox("Plan board", PLASTIC, (0.44, 0.50, 0.012), I4, (b, 2.24, 0.028), bevel=0.004); fbox("Plan sheet", PANEL, (0.41, 0.47, 0.003), I4, (b, 2.24, 0.0355), bevel=0.0001); label(I4, "WAY OUT", b, 2.44, 0.0375, 0.040, PLASTIC); py = 2.20
    fcyl("Plan hub", CLOTH_SAND, I4, 0.045, 0.002, (b, py, 0.0378), "z", 20)
    for dx, dy, u, v, m in ((0.125, 0, 0.12, 0.075, GREY), (-0.125, 0, 0.12, 0.075, GREY), (0, -0.13, 0.075, 0.13, GREY), (0, 0.105, 0.05, 0.06, I_OLIVE)): fbox("Plan room", m, (u, v, 0.002), I4, (b + dx, py + dy, 0.0378), bevel=0.0001)
    for dx, dy, u, v in ((0.055, 0, 0.03, 0.02), (-0.055, 0, 0.03, 0.02), (0, -0.055, 0.02, 0.03), (0, 0.06, 0.02, 0.04)): fbox("Plan tunnel", CLOTH_SAND, (u, v, 0.002), I4, (b + dx, py + dy, 0.0372), bevel=0.0001)
    fcyl("Plan mark", RED, I4, 0.010, 0.002, (b - 0.022, py - 0.018, 0.0392), "z", 12); label(I4, "YOU ARE", b - 0.12, py - 0.082, 0.0375, 0.028, RED); label(I4, "HERE", b - 0.12, py - 0.114, 0.0375, 0.028, RED)
    fbox("Alarm box", RED, (0.13, 0.13, 0.05), I4, (-0.40, 1.78, 0.047), bevel=0.010); fcyl("Alarm button", PANEL, I4, 0.032, 0.018, (-0.40, 1.78, 0.080), "z", 20, None, 0.004); fbox("Alarm cover", CLEAR, (0.11, 0.11, 0.030), I4, (-0.40, 1.78, 0.093), bevel=0.006); placard(I4, -0.40, 1.685, "ALARM", 0.13, 0.034, 0.022, PANEL)
    V = Matrix.Translation((-0.40, 1.44, 0.075)); fcyl("Torch", I_OCHRE, V, 0.022, 0.18, (0, 0, 0), "x", 14, None, 0.003); fcyl("Torch head", PLASTIC, V, 0.024, 0.05, (0.115, 0, 0), "x", 14, 0.034)
    for q in (-0.05, 0.05): fbox("Torch clip", METAL, (0.018, 0.060, 0.055), V, (q, 0, -0.026), bevel=0.004)
    V = Matrix.Translation((-1.36, 1.45, 0.110)); fcyl("Stretcher", CLOTH_ORANGE, V, 0.066, 0.86, (0, 0, 0), "x", 16, None, 0.012)
    for q in (-0.030, 0.030): fcyl("Stretcher pole", BRUSHED, V, 0.013, 1.02, (0, 0.030, q), "x", 8)
    for q in (-0.28, 0.28): fcyl("Stretcher strap", CLOTH_SLATE, V, 0.069, 0.045, (q, 0, 0), "x", 16); fbox("Stretcher hook", METAL, (0.030, 0.026, 0.150), V, (q * 1.35, -0.076, -0.012), bevel=0.005); fbox("Stretcher hook", METAL, (0.030, 0.05, 0.016), V, (q * 1.35, -0.060, 0.066), bevel=0.004); fbox("Stretcher plate", METAL, (0.060, 0.12, 0.010), V, (q * 1.35, -0.05, -0.083), bevel=0.003)
    placard(I4, -1.36, 1.29, "STRETCHER", 0.22, 0.040, 0.022, GREY)


def build():
    kit, here = fbox.__globals__, globals(); real = {"box": kit["box"], "label": kit["label"]}
    for space in (kit, here): space["box"], space["label"] = lean_box(real["box"]), lean_label(real["label"])
    before = set(current.objects)
    try:
        floor(); projector(); dome(); windows(); cove(); oculus()
        for angle, make in ((45, operations), (135, lounge), (225, garden), (315, emergency)): wrap(angle, make)
        screens(); drop_hidden([o for o in current.objects if o not in before])
        for o in current.objects:      # flush or far-off fixings need only their heads
            if o.type == "MESH" and o not in before and o.name.startswith(("Dome fastener", "Window bolt", "Lifting point", "Oculus bolt", "Rim bolt")):
                bm = bmesh.new(); bm.from_mesh(o.data)
                if bm.faces: big = max(bm.faces, key=lambda f: f.calc_area()); bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.dot(big.normal) < 0.9], context="FACES"); bm.to_mesh(o.data)
                bm.free()
    finally: kit.update(real)
