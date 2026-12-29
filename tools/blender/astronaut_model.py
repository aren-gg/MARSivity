"""
The astronaut's shape, v7: a close-fitting soft suit in two tones that follows the body, with separate hard gear
strapped over it: a helmet of bolted plates over a dark liner, a thruster pack, a chest rig, cuffs, thigh straps,
knee and shin guards and heavy boots. Every hard piece is a closed, bevelled solid with a real gap to its neighbour,
which is what makes it read as equipment and not as paint. astronaut_suit.py runs this file and calls model().
"""

def plate(S, P, m, w, h=0.012, nu=12, nv=12, soft=0.10, rnd=0.12, ridge_=0.0):
    """A curved, bevelled plate. P(u, v, height) gives the surface it lies on, u and v from 0 to 1."""
    def steps(n):
        a = [0.0, 0.0, soft * 0.35, soft]; mid = [soft + (1 - 2 * soft) * i / n for i in range(1, n)]
        return a + mid + [1 - soft, 1 - soft * 0.35, 1.0, 1.0], [-0.35, 0.55, 0.9, 1.0] + [1.0] * (n - 1) + [1.0, 0.9, 0.55, -0.35]
    us, hu = steps(nu); vs, hv = steps(nv); bm = bmesh.new(); g = []
    for u, a in zip(us, hu):
        row = []
        for v, b in zip(vs, hv):
            x, y = 2 * u - 1, 2 * v - 1       # corners drawn in a little
            x, y = x * (1 - rnd * y ** 6 * abs(x) ** 3), y * (1 - rnd * x ** 6 * abs(y) ** 3)
            k = min(a, b); row.append(bm.verts.new(P((x + 1) / 2, (y + 1) / 2, h * k + (ridge_ * max(0, 1 - abs(x) * 3.0) if k >= 1 else 0))))
        g.append(row)
    for i in range(len(us) - 1):
        for j in range(len(vs) - 1): bm.faces.new((g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1]))
    rim = [r[0] for r in g] + g[-1][1:] + [r[-1] for r in g[::-1]][1:] + g[0][::-1][1:-1]
    bm.faces.new(rim[::-1])                   # the hidden back, so that it is a closed solid
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    S.solid(bm, m, w)


def lathe(S, prof, at, axis, m, w, n=28, ribs=None):
    """A turned part: (radius, distance along the axis) pairs."""
    F = frame_z(V(), V(axis)); rings = []
    for r, z in prof: rings.append([V(at) + F @ V((r * math.cos(q) * (ribs(i) if ribs else 1), r * math.sin(q) * (ribs(i) if ribs else 1), z)) for i, q in enumerate([2 * math.pi * i / n for i in range(n)])])
    S.grid(rings, [w] * len(rings), m, True, True)


def curve(pts, per=10):
    P = [V(p) for p in pts]; out = []
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = P[max(0, i - 1)], P[i], P[i + 1], P[min(len(P) - 1, i + 2)]
        for k in range(per):
            t = k / per; out.append(0.5 * ((2 * p1) + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3))
    return out + [P[-1]]


def tube(S, pts, r, m, w, n=10, rib=0.10, every=2, per=12, flat=1.0, up=None):
    path = curve(pts, per); rings = []; ws = []
    for i, p in enumerate(path):
        d = (path[min(i + 1, len(path) - 1)] - path[max(0, i - 1)]).normalized(); F = frame_z(V(), d)
        if up is not None: y = (V(up(p)) - d * V(up(p)).dot(d)).normalized(); F = Matrix((d.cross(y) * -1, y, d)).transposed().to_4x4()
        k = r * (1 + rib * (1 if i % (2 * every) < every else 0)); end = 1
        rings.append([p + F @ V((k * end * math.cos(2 * math.pi * j / n), k * end * flat * math.sin(2 * math.pi * j / n), 0)) for j in range(n)]); ws.append(w(p) if callable(w) else w)
    S.grid(rings, ws, m, True, True)


def ribbon(S, pts, side, wide, thick, m, w, per=8):
    """Flat webbing along a path; side(p) is the direction of its width."""
    path = curve(pts, per); rings, ws = [], []
    for i, p in enumerate(path):
        d = (path[min(i + 1, len(path) - 1)] - path[max(0, i - 1)]).normalized(); x = V(side(p)); x = (x - d * x.dot(d)).normalized(); y = d.cross(x)
        a, b = wide / 2, thick / 2
        rings.append([p + x * (cx * a) + y * (cy * b) for cx, cy in ((-1, -0.4), (-0.94, -1), (0.94, -1), (1, -0.4), (1, 0.4), (0.94, 1), (-0.94, 1), (-1, 0.4))]); ws.append(w(p) if callable(w) else w)
    S.grid(rings, ws, m, True, True)


def bolt(S, at, axis, r, m, w):
    a = V(axis).normalized(); lathe(S, [(r, -0.004), (r, 0.0015), (r * 0.8, 0.003)], at, a, m, w, 10)


def buckle(S, at, normal, along, size, m, w):
    z = V(normal).normalized(); x = (V(along) - z * V(along).dot(z)).normalized(); y = z.cross(x); R = Matrix((x, y, z)).transposed().to_4x4()
    S.solid(rbox((size[0], size[1], 0.010), at, 0.003, 2, R), m, w)
    S.solid(rbox((size[0] * 0.55, size[1] * 0.42, 0.006), V(at) + z * 0.006, 0.002, 1, R), STRAP, w)


def model(arm, J):
    global STRAP
    WHITE, UNDER, SHELL, JOINT = mat("Suit", "DEDAD0", 0.72), mat("Under", "2B2C31", 0.85), mat("Pack", "D9D5CB", 0.5), mat("Joint", "8A867E", 0.85)
    METAL, ORANGE, GLOVE, BOOT = mat("Trim", "3B3F46", 0.35, 0.8), mat("Accent", "E8582B", 0.5), mat("Glove", "2A2C31", 0.6), mat("Boot", "34363C", 0.7)
    SCREEN, RED, LAMP = mat("Screen", "0E141C", 0.15, 0.2, "5FD4FF", 2), mat("Flag Red", "B4232A", 0.6), mat("Lamp", "000000", 0.4, 0, "FFF1D6", 10)
    STRAP, BRONZE, NOZZLE, HOSE = mat("Strap", "3A342E", 0.8), mat("Bronze", "7A6650", 0.4, 0.8), mat("Nozzle", "6D625F", 0.3, 0.9), mat("Hose", "5A2F28", 0.6)
    AMBER, GREEN, LRED, LBLUE = mat("Amber Light", "000000", 0.4, 0, "FFC23A", 6), mat("Helmet Screen", "0A1C16", 0.2, 0, "79F0C0", 3), mat("Red Light", "300505", 0.3, 0, "FF4A38", 2), mat("Blue Light", "05102A", 0.3, 0, "4A9CFF", 2)
    S = Suit(); CH = {"spine_03": 1.0}; HD = {"Head": 1.0}; PL = {"pelvis": 1.0}
    def spine(z):
        a, b, c = smooth(1.06, 1.17, z), smooth(1.17, 1.30, z), smooth(0.96, 1.07, z)
        return {"spine_03": b + 1e-4, "spine_02": a * (1 - b), "spine_01": c * (1 - a) * (1 - b), "pelvis": (1 - c) * (1 - a) * (1 - b)}
    # ---------------- the body under it all
    TORSO = [(0.940, .158, .114, -.046), (0.985, .150, .112, -.047), (1.05, .141, .104, -.047), (1.12, .143, .106, -.047), (1.20, .160, .116, -.047), (1.29, .179, .124, -.046), (1.36, .185, .122, -.043),
             (1.42, .172, .110, -.038), (1.46, .140, .098, -.032), (1.495, .110, .091, -.026), (1.535, .102, .092, -.020)]
    HIPS = [(1.005, .149, .111, -.047), (0.95, .166, .122, -.044), (0.90, .178, .134, -.040), (0.85, .172, .134, -.040), (0.81, .128, .112, -.044), (0.785, .07, .08, -.048), (0.772, .02, .03, -.050)]
    def T(q, z, h=0.0, src=None, power=2.45):
        """A point on the torso: q 0 at the front, turning to the wearer's left."""
        hx, hy, cy = table(sorted(src or TORSO), z); c, s = math.sin(q), -math.cos(q); e = 2 / power
        return V((math.copysign(abs(c) ** e, c) * (hx + h), cy + math.copysign(abs(s) ** e, s) * (hy + h), z))
    def crumple(q, z): return 0.0035 * math.sin(z * 95 + 1.5 * math.sin(2 * q)) * math.exp(-((z - 1.09) / 0.06) ** 2) + 0.0016 * math.sin(z * 60 + 3 * q)
    qs = [2 * math.pi * i / 64 for i in range(64)]
    zs = [lerp(0.950, 1.535, k / 58) for k in range(59)]
    S.grid([[T(q, z, crumple(q, z)) for q in qs] for z in zs], [spine(z) for z in zs], UNDER)
    zs = [lerp(0.982, 0.772, k / 26) for k in range(27)]
    S.grid([[T(q, z, 0.002 * math.sin(z * 90 + 4 * q), HIPS) for q in qs] for z in zs], [PL] * 27, WHITE, cap1=True)

    def panel(q0, q1, z0, z1, m, h, src=None, w=None, **k):
        plate(S, lambda u, v, a: T(lerp(q0, q1, u), lerp(z0, z1, v), a, src), m, w or (lambda p: spine(p.z)), h, **k)
    rad = math.radians
    for s in (-1, 1):
        a = lambda d: rad(d) * s
        panel(a(5), a(62), 1.235, 1.425, WHITE, 0.012, soft=0.12, rnd=0.16)                # breast
        panel(a(68), a(112), 1.10, 1.30, JOINT, 0.006, soft=0.10)                          # ribbed sides
        for k in range(4): panel(a(72), a(108), 1.118 + k * 0.044, 1.140 + k * 0.044, UNDER, 0.011, nu=8, nv=3, soft=0.18)
        panel(a(118), a(176), 1.24, 1.43, WHITE, 0.010, soft=0.12)                         # shoulder blades
        for k in range(3): panel(a(4), a(56), 1.055 + k * 0.057, 1.104 + k * 0.057, JOINT, 0.008, nu=10, nv=4, soft=0.16)      # belly bands
    # ---------------- belt and hips
    belt = lambda z0, z1, h, m: S.grid([[T(q, z, a, HIPS) for q in qs] for z, a in ((z0, -.004), (z0, h * .7), (z0 + .004, h), (z1 - .004, h), (z1, h * .7), (z1, -.004))], [PL] * 6, m)
    belt(0.945, 0.990, 0.013, STRAP); belt(0.952, 0.957, 0.016, BRONZE); belt(0.978, 0.983, 0.016, BRONZE)
    S.solid(rbox((0.074, 0.022, 0.054), T(0, 0.967, 0.018, HIPS), 0.006, 2), METAL, PL); S.solid(rbox((0.044, 0.010, 0.030), T(0, 0.967, 0.030, HIPS), 0.003, 2), BRONZE, PL)
    for q, wd in ((34, .070), (-34, .070), (62, .055), (-62, .055), (128, .078), (-128, .078)):
        c = T(rad(q), 0.948, 0.034, HIPS); n_ = (c - V((0, -0.045, 0.948))).normalized(); R = Matrix((V((0, 0, 1)).cross(n_) * -1, -n_, V((0, 0, 1)))).transposed().to_4x4()
        S.solid(rbox((wd, 0.040, 0.078), c, 0.009, 3, R), JOINT if abs(q) != 62 else SHELL, PL); S.solid(rbox((wd + 0.005, 0.045, 0.026), c + V((0, 0, 0.029)), 0.007, 2, R), STRAP, PL)
        S.solid(rbox((0.016, 0.008, 0.012), c + n_ * 0.024 + V((0, 0, 0.018)), 0.002, 1, R), BRONZE, PL)
    # dark yoke pointing down between the hips, behind and in front
    for back in (0, 1):
        def yoke(u, v, h, b=back):
            z = lerp(0.838 if b else 0.850, 0.950, v); half = rad(lerp(5, 62, v ** 1.15)); return T((math.pi if b else 0) + (2 * u - 1) * half, z, h, HIPS)
        plate(S, yoke, UNDER, PL, 0.005, nu=16, nv=10, soft=0.05, rnd=0.0)

    for s, L in ((1, "_l"), (-1, "_r")):
        j = lambda n: J[n + L]
        # ---------------- arms: white outside, dark inside, with a raised seam between
        up, el, wr = j("upperarm"), j("lowerarm"), j("hand"); fx = (wr - el).normalized(); ax = (el - up).normalized(); under = s * math.pi / 2
        ARM = [(-0.62, 0.062), (-0.40, 0.074), (-0.15, 0.078), (0.08, 0.075), (0.35, 0.067), (0.65, 0.062), (0.95, 0.057), (1.12, 0.059), (1.35, 0.061), (1.65, 0.052), (1.9, 0.043), (2.0, 0.042)]
        AR = {"upperarm" + L: 1.0}; FA = {"lowerarm" + L: 1.0}
        def aw(t):
            k = smooth(0.80, 1.20, t); r = smooth(-0.50, -0.02, t); c = smooth(-0.62, -0.30, t)
            return {"upperarm" + L: (1 - k) * r + 1e-4, "lowerarm" + L: k + 1e-4, "clavicle" + L: (1 - r) * c + 1e-4, "spine_03": (1 - r) * (1 - c) + 1e-4}
        fa = folds(3 + s, 1.0, 0.26, 0.0075, 0.0022)
        def arm_shape(t, q):
            c = math.cos(q - under); front = math.cos(q)
            m_ = 0.007 * math.exp(-((t - 0.5) / 0.24) ** 2) * (max(0, front) ** 2 + 0.8 * max(0, -front) ** 2) - 0.010 * max(0, c) * math.exp(-((t - 0.0) / 0.4) ** 2)      # upper arm, hollow armpit
            m_ += 0.008 * math.exp(-((t - 1.32) / 0.2) ** 2) * max(0, front) + 0.006 * math.exp(-((t - 1.0) / 0.10) ** 2) * max(0, -front)                                  # forearm, elbow
            seam = 0.0022 * math.exp(-((abs(math.atan2(math.sin(q - under), math.cos(q - under))) - rad(52)) / 0.07) ** 2)
            return m_ + fa(t, q) * smooth(-0.3, 0.1, t) * smooth(2.0, 1.8, t) + seam
        inner = lambda i, n: abs(math.atan2(math.sin(2 * math.pi * (i + .5) / n - under), math.cos(2 * math.pi * (i + .5) / n - under))) < rad(52)
        arad = lambda t: table(ARM, t)[0]
        N_ = 40
        limb(S, up, el, wr, arad, (lambda k, i: UNDER if inner(i, N_) else WHITE), aw, n=N_, rows=104, start=-0.62, end=2.0, fold=arm_shape, cap0=True)
        def on_arm(t, q, h):       # q measured from the outside of the hanging arm, forward positive
            p = up.lerp(el, t) if t <= 1 else el.lerp(wr, t - 1); d = ax if t <= 1 else fx; r = arad(t) + h
            return p + V((0, -1, 0)) * (r * math.sin(q)) + (V((0, 0, 1)) - d * d.z).normalized() * (r * math.cos(q))
        def cuff(t0, t1, h, m, seg=lambda: None, fold=None, n=36):
            e = 0.012
            limb(S, up, el, wr, lambda t: arad(t) + (h if t0 + e * .5 < t < t1 - e * .5 else (h * .7 if t0 + 1e-6 < t < t1 - 1e-6 else -0.004)), m, aw, n=n, rows=max(6, int((t1 - t0) / e * 2)), start=t0, end=t1, fold=fold)
        # shoulder: a dark padded yoke in ribs that slide over each other as the arm lifts
        SH = lambda t: {"upperarm" + L: smooth(-0.55, 0.02, t) + 1e-3, "clavicle" + L: 1 - smooth(-0.55, 0.02, t) + 1e-3}
        for k in range(6):
            t = -0.46 + k * 0.105; half = 60 - 1.3 * (k - 3) ** 2
            plate(S, lambda u, v, h, t=t, half=half: on_arm(t + 0.098 * v, rad(lerp(-half, half, u)), h + 0.003 + 0.006 * math.sin(math.pi * (k + v) / 6)), UNDER, SH(t + 0.05), 0.013, nu=16, nv=4, soft=0.20, rnd=0.10)
        plate(S, lambda u, v, h: on_arm(lerp(-0.30, 0.02, v), rad(lerp(-17, 17, u)), h + 0.018), SHELL, SH(-0.14), 0.008, nu=8, nv=8, rnd=0.25)
        for t0 in (0.27, 0.385):       # the wearer's own colour, edged in dark webbing
            cuff(t0, t0 + 0.080, 0.0045, STRAP, fold=arm_shape, n=N_); cuff(t0 + 0.012, t0 + 0.068, 0.0062, ORANGE, fold=arm_shape, n=N_)
        cuff(1.935, 1.975, 0.010, ORANGE)
        # two bronze cuffs on the forearm, joined by a rail, with a round latch
        cuff(1.40, 1.50, 0.013, BRONZE); cuff(1.425, 1.475, 0.016, METAL); cuff(1.74, 1.90, 0.015, BRONZE); cuff(1.79, 1.85, 0.0185, METAL)
        for q in (-35, 35): plate(S, lambda u, v, h, q=q: on_arm(lerp(1.47, 1.77, v), rad(q + lerp(-9, 9, u)), h + 0.004), METAL, FA, 0.009, nu=4, nv=6)
        lathe(S, [(0.021, -0.006), (0.021, 0.004), (0.018, 0.007), (0.012, 0.007), (0.011, 0.004), (0.006, 0.004)], on_arm(1.82, rad(78), 0.016), on_arm(1.82, rad(78), 1) - on_arm(1.82, rad(78), 0), METAL, FA, 24)
        if s < 0:      # wrist computer
            c = on_arm(1.62, rad(14), 0.020); nrm = (on_arm(1.62, rad(14), 1) - on_arm(1.62, rad(14), 0)).normalized(); R = Matrix((fx, nrm.cross(fx), nrm)).transposed().to_4x4()
            S.solid(rbox((0.080, 0.064, 0.020), c, 0.007, 3, R), METAL, FA); S.solid(rbox((0.058, 0.044, 0.004), c + nrm * 0.0115, 0.002, 1, R), SCREEN, FA)
            for k in range(3): S.solid(rbox((0.008, 0.010, 0.006), c + nrm * 0.010 + fx * (-0.020 + k * 0.020) + nrm.cross(fx) * 0.034, 0.002, 1, R), BRONZE, FA)
        else:          # mission patch
            plate(S, lambda u, v, h: on_arm(lerp(0.53, 0.66, v), rad(lerp(-30, 30, u)), h + 0.003), RED, AR, 0.004, nu=8, nv=4)
        # ---------------- glove: thin and dark, with hard knuckles
        H = {"hand" + L: 1.0}; rows = []
        for x, hy, hz, cy, cz in ((-0.012, 0.036, 0.036, 0, 0), (0.0, 0.037, 0.035, 0, 0), (0.02, 0.038, 0.031, 0, 0), (0.045, 0.045, 0.027, -0.002, -0.002), (0.075, 0.049, 0.024, -0.002, -0.004), (0.098, 0.048, 0.020, -0.001, -0.005), (0.108, 0.043, 0.013, -0.001, -0.005)):
            rows.append([wr + V((s * x, cy + math.copysign(abs(math.cos(q)) ** 0.75, math.cos(q)) * hy, cz + math.copysign(abs(math.sin(q)) ** 0.75, math.sin(q)) * hz)) for q in [2 * math.pi * i / 24 for i in range(24)]])
        S.grid(rows, [H] * len(rows), GLOVE, cap1=True)
        plate(S, lambda u, v, h: wr + V((s * lerp(0.022, 0.088, v), lerp(-0.034, 0.034, u) - 0.001, 0.0225 + h - 0.004 * (2 * u - 1) ** 2 + 0.004 * (1 - v))), SHELL, H, 0.008, nu=8, nv=6, rnd=0.2)
        for k in "abcde":
            a, b = J["digit_%s1%s" % (k, L)], J["digit_%s2%s" % (k, L)]; tip = arm.data.bones["digit_%s2%s" % (k, L)].tail_local
            r = {"a": 0.0128, "b": 0.0132, "c": 0.0128, "d": 0.0115, "e": 0.0148}[k]; d1, d2 = "digit_%s1%s" % (k, L), "digit_%s2%s" % (k, L)
            prof = [(-0.25, 0.75), (0, 1.04), (0.5, 0.95), (0.92, 0.98), (1.0, 1.05), (1.1, 0.97), (1.55, 0.92), (1.85, 0.78), (1.97, 0.5), (2.02, 0.2)]
            limb(S, a, b, tip, lambda t, r=r: r * table(prof, t)[0], GLOVE, lambda t, d1=d1, d2=d2: {"hand" + L: 1 - smooth(-0.25, 0.12, t) + 1e-4, d1: smooth(-0.25, 0.12, t) * (1 - smooth(0.85, 1.15, t)) + 1e-4, d2: smooth(0.85, 1.15, t)}, n=12, rows=22, start=-0.25, end=2.02, cap1=True)
            if k != "e": S.solid(rbox((0.021, 0.018, 0.007), a + V((s * 0.016, 0, 0.0125)), 0.003, 2), SHELL, {d1: 1.0})
        # ---------------- legs
        hip, kn, an = j("thigh"), j("calf"), j("foot"); outer = -s * math.pi / 2; TH, CA = {"thigh" + L: 1.0}, {"calf" + L: 1.0}
        LEG = [(-0.30, 0.060), (-0.20, 0.086), (-0.05, 0.100), (0.10, 0.104), (0.30, 0.098), (0.60, 0.083), (0.88, 0.069), (1.0, 0.067), (1.15, 0.064), (1.40, 0.066), (1.65, 0.058), (1.88, 0.050), (2.0, 0.050)]
        lrad = lambda t: table(LEG, t)[0]
        def lw(t):
            k = smooth(0.84, 1.16, t); r = smooth(-0.30, 0.02, t); return {"thigh" + L: (1 - k) * r + 1e-4, "calf" + L: k + 1e-4, "pelvis": (1 - r) + 1e-4}
        fl = folds(9 + s, 1.0, 0.18, 0.0085, 0.0026)
        def leg_shape(t, q):
            f, o = math.cos(q), math.cos(q - outer)
            m_ = 0.010 * math.exp(-((t - 0.40) / 0.30) ** 2) * max(0, f) + 0.012 * math.exp(-((t - 0.05) / 0.22) ** 2) * max(0, -f) + 0.018 * math.exp(-((t - 1.33) / 0.20) ** 2) * max(0, -f) ** 1.5
            m_ += -0.006 * math.exp(-((t - 1.02) / 0.10) ** 2) * max(0, -f)
            seam = 0.0022 * (math.exp(-((abs(math.atan2(math.sin(q - outer), math.cos(q - outer))) - rad(40)) / 0.06) ** 2))
            return m_ + fl(t, q) * smooth(-0.1, 0.15, t) * smooth(2.0, 1.8, t) + seam
        side = lambda i, n: abs(math.atan2(math.sin(2 * math.pi * (i + .5) / n - outer), math.cos(2 * math.pi * (i + .5) / n - outer))) < rad(40)
        N2 = 45; tt = lambda k: lerp(-0.30, 2.0, k / 116)
        limb(S, hip, kn, an, lrad, (lambda k, i: UNDER if (0.90 < tt(k) < 1.10 and math.cos(2 * math.pi * (i + .5) / N2) < 0.2) else (JOINT if side(i, N2) and tt(k) < 0.62 else WHITE)), lw, n=N2, rows=116, start=-0.30, end=2.0, fold=leg_shape, cap0=True, wide=0.99)
        def on_leg(t, q, h):       # q from the front, outward positive
            p = hip.lerp(kn, t) if t <= 1 else kn.lerp(an, t - 1); r = lrad(t) + h; a = q * -s
            return p + V((0, -1, 0)) * ((r + max(0, 0.010 * math.exp(-((t - 0.40) / 0.30) ** 2) * math.cos(a))) * math.cos(a)) + V((-1, 0, 0)) * (r * math.sin(a))
        out_ = lambda t, q: on_leg(t, q, 1) - on_leg(t, q, 0)
        def loop(t0, t1, h, m):
            limb(S, hip, kn, an, lambda t: lrad(t) + (h if t0 + .006 < t < t1 - .006 else (h * .7 if t0 + 1e-6 < t < t1 - 1e-6 else -.004)), m, lw, n=N2, rows=max(8, int((t1 - t0) / .006)), start=t0, end=t1, fold=leg_shape, wide=0.99)
        # two webbing straps round the thigh, a holster plate between them on the outside
        loop(0.36, 0.425, 0.006, STRAP); loop(0.50, 0.565, 0.006, STRAP)
        for t in (0.393, 0.533): buckle(S, on_leg(t, rad(38), 0.015), out_(t, rad(38)), (0, 0, 1), (0.026, 0.034), BRONZE, TH)
        plate(S, lambda u, v, h: on_leg(lerp(0.30, 0.62, v), rad(lerp(62, 118, u)), h + 0.008), SHELL if s < 0 else JOINT, TH, 0.020, nu=10, nv=10, soft=0.13, rnd=0.2)
        plate(S, lambda u, v, h: on_leg(lerp(0.33, 0.42, v), rad(lerp(66, 114, u)), h + 0.026), METAL, TH, 0.006, nu=8, nv=4)
        ribbon(S, [T(rad(72) * s, 0.955, 0.012, HIPS), on_leg(0.10, rad(84), 0.012), on_leg(0.32, rad(88), 0.020)], lambda p: (0, 1, 0), 0.034, 0.005, STRAP, lambda p: {"thigh" + L: smooth(0.95, 0.86, p.z) + 1e-3, "pelvis": 1 - smooth(0.95, 0.86, p.z) + 1e-3})
        loop(0.72, 0.765, 0.004, ORANGE)                     # wardrobe colour above the knee
        # knee: a cap that rides over the joint, a hinge each side, and a long shin guard
        KN = {"calf" + L: 0.55, "thigh" + L: 0.45}
        plate(S, lambda u, v, h: on_leg(lerp(0.845, 1.10, v), rad(lerp(-58, 58, u)), h + 0.010 + 0.020 * math.sin(math.pi * v) ** 0.7), SHELL, KN, 0.014, nu=14, nv=12, soft=0.10, rnd=0.30, ridge_=0.004)
        plate(S, lambda u, v, h: on_leg(lerp(0.93, 1.02, v), rad(lerp(-24, 24, u)), h + 0.045), METAL, KN, 0.007, nu=8, nv=5, rnd=0.25)
        for q in (-82, 82): lathe(S, [(0.021, -0.010), (0.021, 0.006), (0.017, 0.010), (0.009, 0.010), (0.008, 0.007)], on_leg(0.985, rad(q), 0.004), out_(0.985, rad(q)), BRONZE, KN, 22)
        plate(S, lambda u, v, h: on_leg(lerp(1.15, 1.80, v), rad(lerp(-66, 66, u) * lerp(1.0, 0.92, v)), h + 0.010 + 0.022 * smooth(0.55, 1.0, v)), SHELL, CA, 0.013, nu=16, nv=16, soft=0.07, rnd=0.20, ridge_=0.006)
        for q in (-50, 50):
            for t in (1.20, 1.60): bolt(S, on_leg(t, rad(q), 0.025), out_(t, rad(q)), 0.006, BRONZE, CA)
        loop(1.42, 1.485, 0.006, STRAP); loop(1.60, 1.70, 0.004, STRAP); loop(1.614, 1.686, 0.0055, ORANGE)
        # ---------------- boot
        FT, BL = "foot" + L, "ball" + L
        rows, ws = [], []
        for z, r in ((0.262, 0.052), (0.262, 0.068), (0.255, 0.075), (0.243, 0.076), (0.238, 0.071), (0.234, 0.076), (0.214, 0.077), (0.209, 0.072), (0.205, 0.077), (0.184, 0.078), (0.179, 0.073), (0.175, 0.077), (0.152, 0.077), (0.147, 0.072), (0.135, 0.073), (0.110, 0.071), (0.085, 0.066)):
            rows.append([V((an.x, an.y + 0.002, z)) + V((r * math.cos(q), r * 1.06 * math.sin(q), 0)) for q in [2 * math.pi * i / 32 for i in range(32)]]); k = smooth(0.225, 0.14, z); ws.append({FT: k + 1e-3, "calf" + L: 1 - k + 1e-3})
        S.grid(rows, ws, JOINT)
        by = J[BL].y
        def bw(y): k = smooth(by + 0.028, by - 0.028, y); return {FT: 1 - k + 1e-4, BL: k + 1e-4}
        heel, toe = an.y + 0.090, by - 0.098
        FOOT = [(0.0, 0.034, 0.058), (0.03, 0.053, 0.090), (0.12, 0.063, 0.122), (0.30, 0.064, 0.132), (0.46, 0.062, 0.118), (0.62, 0.066, 0.098), (0.78, 0.068, 0.086), (0.90, 0.062, 0.074), (0.97, 0.047, 0.058), (1.0, 0.028, 0.042)]
        def section(y, hx, top, z0, cx, n=28):
            return [V((cx + math.copysign(abs(math.cos(q)) ** 0.8, math.cos(q)) * hx, y, z0 + (top - z0) * (0.5 + 0.5 * math.copysign(abs(math.sin(q)) ** 0.7, math.sin(q))))) for q in [2 * math.pi * i / n for i in range(n)]]
        rows, ws, sr = [], [], []
        for i in range(41):
            u = i / 40; hx, top = table(FOOT, u); y = lerp(heel, toe, u); cx = lerp(an.x, J[BL].x, smooth(0, 0.7, u))
            rows.append(section(y, hx, top, 0.026, cx)); ws.append(bw(y))
            sr.append(section(y + (0.006 if u < 0.5 else -0.006) * abs(2 * u - 1), hx + 0.008, 0.040 + 0.014 * smooth(0.82, 1, u) + 0.010 * smooth(0.12, 0, u), 0.0 + (0.007 if i % 4 < 2 else 0), cx))
        S.grid(rows, ws, BOOT, True, True); S.grid(sr, ws, METAL, True, True)
        def foot(u0, u1, a0, a1, h, m, fixed=None):       # armour laid over the boot, a: degrees from the top
            def P(u, v, k):
                t = lerp(u0, u1, v); hx, top = table(FOOT, t); a = rad(lerp(a0, a1, u)); y = lerp(heel, toe, t); cx = lerp(an.x, J[BL].x, smooth(0, 0.7, t)); mid_ = 0.026 + (top - 0.026) * 0.5; hz = (top - 0.026) * 0.5
                return V((cx + math.copysign(abs(math.sin(a)) ** 0.8, a) * (hx + k), y, mid_ + math.copysign(abs(math.cos(a)) ** 0.7, math.cos(a)) * (hz + k)))
            plate(S, P, m, fixed or (lambda p: bw(p.y)), h, nu=14, nv=8, soft=0.12, rnd=0.12)
        foot(0.575, 0.99, -104, 104, 0.009, SHELL); foot(0.25, 0.55, -100, 100, 0.009, SHELL); foot(0.01, 0.215, -104, 104, 0.009, SHELL); foot(0.36, 0.47, -96, 96, 0.016, STRAP)
        yb = lerp(heel, toe, 0.415); buckle(S, (an.x + s * 0.083, yb, 0.078), (s, 0, 0.15), (0, 1, 0), (0.026, 0.030), BRONZE, bw(yb))

    # ---------------- chest rig: webbing over the shoulders, a control unit, a tank valve
    for s in (-1, 1):
        q_ = lambda x, z, h, back=0: V((s * x, T(math.pi if back else 0, z).y + (1 if back else -1) * (h - 0.030 * (x / 0.17) ** 2.6), z))
        path = [q_(0.060, 1.215, .016), q_(0.085, 1.30, .020), q_(0.100, 1.38, .020), V((s * 0.108, -0.108, 1.452)), V((s * 0.110, -0.040, 1.503)), V((s * 0.108, 0.030, 1.470)), q_(0.100, 1.38, .022, 1), q_(0.09, 1.28, .020, 1)]
        ribbon(S, path, lambda p: (1, 0, 0), 0.046, 0.007, STRAP, CH, 10); ribbon(S, [p + V((0, -0.004 if p.y < -0.04 else 0.004, 0.003 if p.z > 1.45 else 0)) for p in path], lambda p: (1, 0, 0), 0.016, 0.006, JOINT, CH, 10)
        buckle(S, q_(0.094, 1.350, .029), (0, -1, 0.1), (0, 0, 1), (0.030, 0.054), BRONZE, CH)
        ribbon(S, [T(rad(18) * s, 1.215, .016), T(rad(60) * s, 1.205, .016), T(rad(95) * s, 1.215, .016), T(rad(140) * s, 1.24, .016)], lambda p: (0, 0, 1), 0.032, 0.006, STRAP, CH)
        S.solid(rbox((0.050, 0.030, 0.062), q_(0.118, 1.262, .026), 0.008, 3, Matrix.Rotation(s * 0.42, 4, "Z")), JOINT, CH); S.solid(rbox((0.052, 0.033, 0.018), q_(0.118, 1.284, .027), 0.005, 2, Matrix.Rotation(s * 0.42, 4, "Z")), STRAP, CH)
    fy = T(0, 1.25).y; z = 1.262
    S.solid(rbox((0.150, 0.046, 0.112), (0, fy - 0.022, z), 0.014, 3), SHELL, CH); S.solid(rbox((0.128, 0.012, 0.092), (0, fy - 0.045, z), 0.006, 2), METAL, CH)
    S.solid(rbox((0.066, 0.006, 0.040), (-0.024, fy - 0.052, z + 0.018), 0.002, 1), SCREEN, CH); S.solid(rbox((0.006, 0.006, 0.040), (0.018, fy - 0.052, z + 0.018), 0.002, 1), AMBER, CH)
    lathe(S, [(0.017, 0), (0.017, 0.010), (0.013, 0.014), (0.013, 0.018), (0.009, 0.019)], (0.042, fy - 0.050, z + 0.018), (0, -1, 0), BRONZE, CH, 20)
    for k in range(5): S.solid(rbox((0.012, 0.008, 0.014), (-0.048 + k * 0.024, fy - 0.053, z - 0.024), 0.003, 2), ORANGE if k == 0 else JOINT, CH)
    for x, y in ((-.056, .038), (.056, .038), (-.056, -.038), (.056, -.038)): bolt(S, (x, fy - 0.051, z + y), (0, -1, 0), 0.004, BRONZE, CH)
    for s in (-1, 1): tube(S, [(s * 0.060, fy - 0.020, 1.225), (s * 0.098, fy - 0.026, 1.180), T(rad(62) * s, 1.165, .022), T(rad(100) * s, 1.18, .020), (s * 0.135, 0.085, 1.21), (s * 0.115, 0.13, 1.235)], 0.0105, HOSE if s > 0 else METAL, CH, rib=0.16, every=1)

    # ---------------- thruster pack
    by = T(math.pi, 1.3).y; B = by + 0.100
    S.solid(rbox((0.250, 0.034, 0.350), (0, by + 0.024, 1.295), 0.012, 3), METAL, CH)
    S.solid(rbox((0.138, 0.128, 0.372), (0, B, 1.300), 0.020, 4), SHELL, CH)
    yb = B + 0.064
    for x in (-0.043, 0.043): S.solid(rbox((0.018, 0.018, 0.300), (x, yb + 0.005, 1.305), 0.005, 2), SHELL, CH)
    for z_ in (1.150, 1.460): S.solid(rbox((0.104, 0.018, 0.022), (0, yb + 0.005, z_), 0.005, 2), SHELL, CH)
    S.solid(rbox((0.070, 0.010, 0.290), (0, yb + 0.000, 1.305), 0.002, 1), mat("Boot", "34363C", 0.7), CH)
    for k in range(9): S.solid(rbox((0.060, 0.008, 0.007), (0, yb + 0.005, 1.180 + k * 0.022), 0.002, 1), METAL, CH)
    S.solid(rbox((0.040, 0.008, 0.010), (0, yb + 0.007, 1.425), 0.002, 1), AMBER, CH)
    for x in (-0.043, 0.043):
        for z_ in (1.18, 1.305, 1.43): bolt(S, (x, yb + 0.014, z_), (0, 1, 0), 0.004, BRONZE, CH)
    lathe(S, [(0.040, 0), (0.044, 0.008), (0.044, 0.022), (0.036, 0.034), (0.022, 0.040)], (0, B - 0.004, 1.480), (0, 0, 1), NOZZLE, CH, 26); lathe(S, [(0.030, 0), (0.030, 0.014)], (0, B - 0.004, 1.476), (0, 0, 1), METAL, CH, 26)
    for s in (-1, 1):
        x = s * 0.122
        S.solid(rbox((0.094, 0.104, 0.236), (x, B - 0.010, 1.325), 0.014, 3), SHELL, CH); S.solid(rbox((0.100, 0.110, 0.020), (x, B - 0.010, 1.372), 0.005, 2), METAL, CH)
        S.solid(rbox((0.050, 0.010, 0.128), (x, yb - 0.021, 1.290), 0.004, 2), METAL, CH)
        lathe(S, [(0.008, 0), (0.0095, 0.004), (0.0095, 0.100), (0.008, 0.104)], (x - 0.010, yb - 0.014, 1.238), (0, 0, 1), LRED if s > 0 else LBLUE, CH, 14)
        lathe(S, [(0.007, 0), (0.007, 0.104)], (x + 0.012, yb - 0.014, 1.238), (0, 0, 1), BRONZE, CH, 12)
        for z_ in (1.240, 1.338): S.solid(rbox((0.052, 0.022, 0.012), (x, yb - 0.014, z_), 0.003, 2), SHELL, CH)
        S.solid(rbox((0.044, 0.010, 0.032), (x, yb - 0.017, 1.405), 0.003, 2), JOINT, CH)
        for k in range(3): S.solid(rbox((0.034, 0.006, 0.004), (x, yb - 0.011, 1.396 + k * 0.009), 0.001, 1), METAL, CH)
        # stub wing with an attitude jet at its tip
        R = Matrix.Rotation(-s * rad(32), 4, "Y")
        S.solid(rbox((0.110, 0.040, 0.074), (s * 0.205, B - 0.012, 1.400), 0.009, 3, R), SHELL, CH); S.solid(rbox((0.070, 0.046, 0.026), (s * 0.200, B - 0.012, 1.398), 0.005, 2, R), METAL, CH)
        S.solid(rbox((0.030, 0.050, 0.060), (s * 0.170, B - 0.012, 1.368), 0.006, 2, R), JOINT, CH)
        lathe(S, [(0.006, -0.088), (0.013, -0.080), (0.016, -0.055), (0.018, -0.050), (0.018, 0.045), (0.015, 0.050), (0.013, 0.082), (0.007, 0.094)], (s * 0.258, B - 0.012, 1.440), (0, 0, 1), SHELL, CH, 18)
        for z_ in (1.405, 1.470): S.ring((s * 0.258, B - 0.012, z_), (0, 0, 1), 0.018, 0.003, BRONZE, CH)
        # side engine: turned bulb and a pleated skirt
        lathe(S, [(0.026, 0.0), (0.030, -0.012), (0.044, -0.022), (0.049, -0.045), (0.049, -0.075), (0.045, -0.092), (0.040, -0.098)], (x, B - 0.004, 1.215), (0, 0, 1), NOZZLE, CH, 28)
        lathe(S, [(0.038, 0.0), (0.040, -0.004), (0.046, -0.028), (0.043, -0.030), (0.034, -0.012), (0.004, -0.008)], (x, B - 0.004, 1.120), (0, 0, 1), BRONZE, CH, 36, ribs=lambda i: 1.0 if i % 2 else 0.94)
        S.ring((x, B - 0.004, 1.196), (0, 0, 1), 0.037, 0.004, METAL, CH)
        tube(S, [(s * 0.030, yb - 0.010, 1.130), (s * 0.052, yb + 0.022, 1.075), (s * 0.090, yb + 0.022, 1.045), (s * 0.128, yb + 0.002, 1.075), (x + s * 0.010, yb - 0.022, 1.145)], 0.0095, METAL, CH, rib=0.28, every=1, per=7)
    # the main bell
    lathe(S, [(0.040, 0.012), (0.044, 0.0), (0.044, -0.016), (0.030, -0.026), (0.028, -0.036), (0.040, -0.056), (0.056, -0.086), (0.067, -0.122), (0.070, -0.146), (0.066, -0.146), (0.052, -0.088), (0.034, -0.054), (0.010, -0.040)], (0, B + 0.006, 1.112), (0, 0, 1), NOZZLE, CH, 40)
    S.ring((0, B + 0.006, 0.969), (0, 0, 1), 0.070, 0.0045, BRONZE, CH); S.ring((0, B + 0.006, 1.074), (0, 0, 1), 0.031, 0.006, METAL, CH)

    # ---------------- neck ring and helmet
    hc, HX, HY, HZ = V((0, NECK.y - 0.004, 1.705)), 0.166, 0.192, 0.184
    prof = [(0.108, NECK.z - 0.035), (0.106, NECK.z + 0.01), (0.100, NECK.z + 0.04), (0.092, NECK.z + 0.07)]
    circ = [2 * math.pi * i / 36 for i in range(36)]
    S.grid([[V((r * math.cos(q), NECK.y + r * math.sin(q), z)) for q in circ] for r, z in prof], [CH, CH, {"spine_03": 0.5, "Head": 0.5}, HD], UNDER)
    lathe(S, [(0.112, -0.022), (0.128, -0.018), (0.134, -0.008), (0.134, 0.004), (0.126, 0.012), (0.110, 0.013)], (0, NECK.y, NECK.z), (0, 0, 1), METAL, CH, 48); S.ring((0, NECK.y, NECK.z + 0.022), (0, 0, 1), 0.121, 0.0075, BRONZE, {"spine_03": 0.5, "Head": 0.5})
    for k in range(10): a = 2 * math.pi * (k + .5) / 10; bolt(S, (0.134 * math.cos(a), NECK.y + 0.134 * math.sin(a), NECK.z - 0.002), (math.cos(a), math.sin(a), 0), 0.005, BRONZE, CH)
    def on(az, el_, h=0.0):
        back = 1 + 0.07 * max(0, -math.cos(az)) * math.cos(el_); d = V((HX * math.sin(az) * math.cos(el_), -HY * back * math.cos(az) * math.cos(el_), HZ * math.sin(el_)))
        return hc + d * (1 + h / d.length)
    HS = mat("Helmet Shell", "E2DED4", 0.45); low = rad(-54)
    S.grid([[on(q, lerp(low, math.pi / 2 - 0.02, k / 24), -0.004) for q in [2 * math.pi * i / 48 for i in range(48)]] for k in range(25)], [HD] * 25, METAL, cap0=True, cap1=True)
    def shellp(a0, a1, e0, e1, h=0.012, m=None, top=None, **k):
        for s in (-1, 1): plate(S, lambda u, v, x, s=s: on(rad(lerp(a0, a1, u)) * s, rad(lerp(e0, lerp(e1, e1 if top is None else top, u), v)), x), m or HS, HD, h, **k)
    shellp(80, 116, -46, 40, soft=0.08, rnd=0.10); shellp(119, 164, -50, 40, soft=0.06, rnd=0.10)            # cheeks and back quarters
    shellp(20, 88, 48, 72, h=0.014, soft=0.08, rnd=0.14); shellp(92, 158, 43, 72, h=0.012, soft=0.08, rnd=0.12)      # crown
    shellp(52, 78, -52, -40, h=0.013, nu=8, nv=4)                                                           # jaw
    # the visor and its frame
    def rim(q, k):
        c, s_ = math.cos(q), math.sin(q); f = lambda x: math.copysign(abs(x) ** 0.60, x)
        return rad(74) * f(c) * k, rad(3) + rad(40 if s_ > 0 else 37) * f(s_) * k
    Q = [2 * math.pi * i / 72 for i in range(72)]
    S.grid([[on(*rim(q, max(k, 0.001)), 0.013 * (1 - k ** 5)) for q in Q] for k in (0, 0.15, 0.3, 0.45, 0.6, 0.72, 0.83, 0.91, 0.97, 1.0)], [HD] * 10, mat("Visor", "C99A3A", 0.12, 1.0))
    S.grid([[on(*rim(q, k), h) for q in Q] for k, h in ((0.965, -0.004), (0.965, 0.012), (0.985, 0.017), (1.035, 0.017), (1.055, 0.012), (1.06, -0.004))], [HD] * 6, METAL)
    S.grid([[on(*rim(q, k), h) for q in Q] for k, h in ((1.065, -0.002), (1.07, 0.010), (1.085, 0.012), (1.10, 0.010), (1.105, -0.002))], [HD] * 5, HS)
    # the ridge over the crown: a fat channel from the brow to the nape, banded
    arc = [on(0, rad(e_), 0.010) for e_ in range(50, 90, 8)] + [on(math.pi, rad(e_), 0.010) for e_ in range(88, -34, -10)]
    radial = lambda p: (p - hc)
    tube(S, arc, 0.027, HS, HD, n=18, rib=0, per=6, flat=0.80, up=radial)
    path = curve(arc, 6)
    for k in (4, len(path) // 3, 2 * len(path) // 3, len(path) - 5):
        d = (path[k + 1] - path[k - 1]).normalized(); y = radial(path[k]); y = (y - d * y.dot(d)).normalized(); x = y.cross(d)
        ring = lambda o, r: [path[k] + d * o + x * (r * math.cos(q)) + y * (r * 0.80 * math.sin(q)) for q in [2 * math.pi * i / 22 for i in range(22)]]
        S.grid([ring(-.009, .026), ring(-.008, .0295), ring(.008, .0295), ring(.009, .026)], [HD] * 4, ORANGE if k == 4 else METAL)
    for s in (-1, 1):
        for e_ in (14, -5, -24):       # three round vents on each back quarter
            c = on(s * rad(143), rad(e_), 0.011); n_ = on(s * rad(143), rad(e_), 1) - on(s * rad(143), rad(e_), 0)
            lathe(S, [(0.0175, -0.004), (0.0175, 0.002), (0.0155, 0.004), (0.0135, 0.003), (0.013, -0.001), (0.002, -0.001)], c, n_, METAL, HD, 22)
            F_ = frame_z(V(), n_.normalized())
            for k in (-1, 0, 1): S.solid(rbox((0.022 - abs(k) * 0.004, 0.0024, 0.003), c + F_ @ V((0, k * 0.0065, 0.001)), 0.0006, 1, F_), JOINT, HD)
        for a_, e_ in ((84, 34), (112, 34), (84, -38), (112, -40), (124, 34), (124, -43)): bolt(S, on(s * rad(a_), rad(e_), 0.012), on(s * rad(a_), rad(e_), 1) - hc, 0.0042, BRONZE, HD)
        # lamp pods at the temples
        c = on(s * rad(70), rad(43), 0.024); M_ = Matrix.Rotation(s * rad(14), 4, "Z") @ Matrix.Rotation(s * rad(20), 4, "Y")
        S.solid(rbox((0.036, 0.078, 0.034), c, 0.011, 3, M_), HS, HD); S.solid(rbox((0.038, 0.020, 0.036), c + (M_ @ V((0, -0.034, 0))), 0.008, 3, M_), METAL, HD)
        lathe(S, [(0.013, 0), (0.013, 0.004), (0.010, 0.006)], c + (M_ @ V((0, -0.044, 0))), M_ @ V((0, -1, 0)), LAMP, HD, 18)
        # breathing hoses from the jaw back to the neck ring
        tube(S, [on(s * rad(34), rad(-46), 0.004), on(s * rad(44), rad(-50), 0.030), V((s * 0.128, -0.100, 1.548)), V((s * 0.134, -0.050, 1.522))], 0.0150, HOSE, {"Head": 0.5, "spine_03": 0.5}, n=14, rib=0.13, every=1, per=7)
        S.solid(rbox((0.034, 0.030, 0.026), on(s * rad(33), rad(-45), 0.004), 0.008, 3, Matrix.Rotation(s * rad(33), 4, "Z")), METAL, HD)
    plate(S, lambda u, v, h: on(rad(lerp(-24, 24, u)), rad(lerp(-55, -42, v)), h + 0.003), HS, HD, 0.014, nu=10, nv=5, rnd=0.2)
    for k in range(3): S.solid(rbox((0.038, 0.010, 0.0035), on(0, rad(-51 + k * 3.2), 0.018), 0.001, 1), METAL, HD)
    # right ear: a display that faces back, so whoever follows can read it. Left ear: comms, with an aerial
    c = on(rad(-97), rad(6), 0.026); S.solid(rbox((0.050, 0.070, 0.096), c, 0.010, 3), HS, HD); S.solid(rbox((0.054, 0.018, 0.100), c + V((0, 0.024, 0)), 0.006, 2), METAL, HD)
    S.solid(rbox((0.036, 0.006, 0.048), c + V((0, 0.034, 0.012)), 0.002, 1), GREEN, HD); S.solid(rbox((0.016, 0.006, 0.007), c + V((-0.008, 0.034, -0.032)), 0.002, 1), AMBER, HD)
    S.solid(rbox((0.006, 0.044, 0.060), c + V((-0.026, -0.010, 0)), 0.002, 1), METAL, HD); S.solid(rbox((0.030, 0.030, 0.034), c + V((0.004, 0.008, -0.058)), 0.008, 3), METAL, HD)
    tube(S, [c + V((0.0, 0.010, -0.070)), V((-0.150, 0.020, 1.575)), V((-0.128, 0.050, 1.535))], 0.0065, METAL, {"Head": 0.5, "spine_03": 0.5}, rib=0.2, every=1)
    c = on(rad(97), rad(4), 0.012)
    lathe(S, [(0.040, -0.012), (0.040, 0.006), (0.034, 0.012), (0.026, 0.012), (0.024, 0.007), (0.010, 0.007), (0.009, 0.014), (0.005, 0.015)], c, (1, 0.1, 0), METAL, HD, 32); S.ring(c + V((0.010, 0, 0)), (1, 0.1, 0), 0.030, 0.003, BRONZE, HD)
    lathe(S, [(0.007, 0), (0.007, 0.030), (0.0032, 0.034), (0.0026, 0.120), (0.004, 0.122), (0.004, 0.128)], c + V((0.012, 0.028, 0.010)), (0.05, 0.25, 1), METAL, HD, 10)
    return S.build(arm)
