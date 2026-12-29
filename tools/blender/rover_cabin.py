"""
The rover's cabin as the driver sees it: a car's interior, shown only in first person (RoverCockpit.cs). The outside
model (rover.py) keeps its own simple seats for looking in through the glass; while you drive, this one takes its place.
It is drawn to the same hull, so the walls, roof and nose are where the outside has them, but with one wide windscreen,
slim pillars and low sills, the way a car is cut for the person at the wheel.

Same axes and origin as rover.py. The eye, the wheel's hub and the two screens are the game's too: keep them in step.

    blender -b --factory-startup -P rover_cabin.py
"""
import os
_here = os.path.dirname(os.path.abspath(__file__)); _me = __file__; __file__ = os.path.join(_here, "rover.py")
exec(compile(open(__file__).read().split('\nif __name__ ==')[0], __file__, "exec"))
__file__ = _me

EYE, HUB, RAKE = V((-.43, .92, 2.02)), V((-.43, 1.42, 1.68)), math.radians(22)      # the wheel leans back by RAKE
CLUSTER, CLUSTER_TILT = V((-.43, 1.712, 1.678)), math.radians(-20)                          # centre of the glass, 0.31 x 0.115
MIDDLE, MIDDLE_TILT, MIDDLE_TURN = V((0, 1.700, 1.655)), math.radians(-16), math.radians(-9)   # 0.34 x 0.195, turned to the driver
SCREEN_WALL = (3.62, 4.66, 51, 129)
SIDE = (2.46, 4.46, 2, 45)
INNER = -0.06

def finishes():
    g = globals()
    for k, a in dict(SOFT=("Cab Soft", "2A2C30", .8), TRIM=("Cab Trim", "B4AEA3", .6), HIDE=("Cab Leather", "7C5036", .55), LINING=("Cab Lining", "C6C1B6", .9), CARPET=("Cab Carpet", "393A3D", .95),
                     GLOSS=("Cab Gloss", "0B0C0E", .1), SATIN=("Cab Satin", "B9BABB", .3, .9), STITCH=("Cab Stitch", "E0793A", .7), GLOW=("Cab Glow", "FFFFFF", .5, 0, "FFC58A", 2), DOME=("Cab Dome", "FFFFFF", .5, 0, "FFF4E2", 2),
                     REAR=("Cab Mirror", "E0E0E0", .02, 1), PANE=("Cab Glass", "20282C", .05), GRIP=("Cab Grip", "1D1E21", .6), SUIT=("Cab Suit", "DAD6CB", .9)).items(): g[k] = mat(*a)

def bx(S, size, at, m, b=.01, rx=0.0, rz=0.0, seg=3, ry=0.0):
    S.solid(_moved(rbox(size, (0, 0, 0), b, seg), Matrix.Translation(V(at)) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(rx, 4, "X") @ Matrix.Rotation(ry, 4, "Y")), m, W)

def outline(cell, d, k, rnd):
    """The edge of a window opening, d metres in from it and k metres off the hull, corners rounded."""
    s0, s1, q0, q1 = cell; sm, qm = (s0 + s1) / 2, (q0 + q1) / 2
    ls = (hull(s1, qm) - hull(s0, qm)).length; lq = sum((hull(sm, lerp(q0, q1, (i + 1) / 16)) - hull(sm, lerp(q0, q1, i / 16))).length for i in range(16))
    a, b, r = ls / 2 - d, lq / 2 - d, max(.012, rnd - d); out = []
    for i, (p0, p1, c) in enumerate((((a, -b + r), (a, b - r), (a - r, b - r)), ((a - r, b), (-a + r, b), (-a + r, b - r)), ((-a, b - r), (-a, -b + r), (-a + r, -b + r)), ((-a + r, -b), (a - r, -b), (a - r, -b + r)))):
        for j in range(24): out.append((lerp(p0[0], p1[0], j / 23), lerp(p0[1], p1[1], j / 23)))
        for j in range(1, 5): q = math.radians(90 * i + 18 * j); out.append((c[0] + r * math.cos(q), c[1] + r * math.sin(q)))
    return [skin(lerp(s0, s1, .5 + x / ls), lerp(q0, q1, .5 + y / lq), k) for x, y in out]

def frame(S, cell, m, wide=.035, rnd=.07):
    rows = [outline(cell, d, k, rnd) for d, k in ((0, -.074), (.006, -.066), (.006, .010), (-wide, .010), (-wide, -.070), (-wide + .008, -.078))]
    S.grid(rows + rows[:1], [W] * 7, m)
    rows = [outline(cell, d, k, rnd) for d, k in ((.004, -.030), (.016, -.026), (.016, -.012), (.004, -.008))]; S.grid(rows + rows[:1], [W] * 5, GRIP)       # the rubber the glass sits in

def shell(S):
    """Roof lining, walls and floor pan, seen from within; the windows are left open."""
    cells = [SCREEN_WALL, SIDE, (SIDE[0], SIDE[1], 180 - SIDE[3], 180 - SIDE[2])]
    ss = sorted({1.45, 1.8, 2.1, *[c for x in cells for c in x[:2]], *[2.6 + .2 * k for k in range(13)], 5.08}); qs = sorted({*range(0, 360, 6), *[int(c) for x in cells for c in x[2:]], 356, 332, 208, 184})
    S.flat = getattr(S, "flat", set()); n = len(qs); base = len(S.v)
    for s in ss:
        for q in qs: S.v.append(skin(s, q, INNER)); S.w.append(W)
    for i in range(len(ss) - 1):
        for j in range(n):
            k = (j + 1) % n; q1 = qs[k] if k else 360; sm, qm = (ss[i] + ss[i + 1]) / 2, (qs[j] + q1) / 2
            if any(a < sm < b and c < qm < d for a, b, c, d in cells): continue
            m = LINING if 45 < qm < 135 else TRIM if qm < 45 or 135 < qm < 184 or qm > 356 else SOFT
            f = (base + i * n + j, base + i * n + k, base + (i + 1) * n + k, base + (i + 1) * n + j)
            S.flat.add(len(S.f)); S.f.append(f); S.m.append(S.slot(m)); S.uv.append(tuple((S.v[x].y, S.v[x].z + S.v[x].x) for x in f))
    frame(S, SCREEN_WALL, SOFT, .03, .09)
    for c in cells[1:]: frame(S, c, SOFT, .03, .08)

def vent(S, at, w, h, rx, rz=0.0):
    M = Matrix.Translation(V(at)) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(rx, 4, "X"); put = lambda size, p, m, b=.004, r=0.0: S.solid(_moved(rbox(size, (0, 0, 0), b, 2), M @ Matrix.Translation(V(p)) @ Matrix.Rotation(r, 4, "X")), m, W)
    put((w, .012, h), (0, .012, 0), GLOSS)
    for s in (-1, 1): put((w + .012, .022, .006), (0, 0, s * h / 2), SATIN, .003); put((.006, .022, h), (s * w / 2, 0, 0), SATIN, .003)
    for i in range(4): put((w - .01, .016, .0035), (0, .001, (i - 1.5) * h / 4.2), GRIP, .001, .35)
    for i in range(3): put((.003, .010, h - .008), ((i - 1) * w / 4, .010, 0), GRIP, .001)
    put((.016, .012, .010), (0, -.008, 0), SATIN, .003)

def knob(S, at, axis, r, m=None):
    lathe(S, [(r * 1.12, 0), (r * 1.12, .004), (r, .005), (r * .94, .024), (r * .80, .027), (.001, .027)], at, axis, m or SATIN, W, 28); a = V(axis).normalized()
    lathe(S, [(r * .70, .0272), (r * .66, .0285), (.001, .0285)], at, a, GLOSS, W, 24)

def stitches(S, pts, side, gap=.011):
    path = curve(pts, 30); left = 0.0
    for a, b in zip(path, path[1:]):
        d = b - a; left += d.length
        if left >= gap: left = 0; x = d.normalized() * .0035; rod(S, a - x, a + x, .0009, STITCH, 5)

def dash(S):
    # one long moulding across the cabin: soft top, a leather band, a dark lower half
    prof = [(2.30, 1.590, 0), (2.10, 1.660, 0), (1.92, 1.690, 0), (1.80, 1.696, 0), (1.765, 1.690, 0), (1.748, 1.676, 0), (1.744, 1.660, 0), (1.752, 1.645, 1), (1.770, 1.600, 1), (1.778, 1.560, 1), (1.772, 1.548, 2), (1.748, 1.536, 2), (1.738, 1.515, 2), (1.740, 1.440, 2), (1.765, 1.380, 2), (1.840, 1.310, 2), (2.00, 1.270, 2), (2.30, 1.270, 2)]
    rows = []
    for i in range(41):
        x = lerp(-1.0, 1.0, i / 40); bow = .10 * abs(x) ** 3; lim = .965 if abs(x) > .96 else 1
        rows.append([V((x * lim, y - bow * (1 if y < 2 else .2), z - .02 * abs(x) ** 3)) for y, z, _ in prof])
    kinds = [k for _, _, k in prof]; S.grid(rows, [W] * len(rows), lambda j, i: (SOFT, HIDE, SOFT)[kinds[(i + 1) % len(prof)] if kinds[i] != kinds[(i + 1) % len(prof)] and i + 1 < len(prof) else kinds[i]])
    lip = lambda x, y, z: V((x, y - .10 * abs(x) ** 3, z - .02 * abs(x) ** 3))
    for a, b in ((-.94, -.66), (.20, .94)):
        stitches(S, [lip(lerp(a, b, t / 6), 1.746, 1.668) for t in range(7)], None)
        pipe(S, [lip(lerp(a, b, t / 6), 1.770, 1.553) for t in range(7)], .0045, SATIN, 8, 5); pipe(S, [lip(lerp(a, b, t / 6), 1.766, 1.5445) for t in range(7)], .0028, GLOW, 6, 5)
    # instrument hood and the cluster's black glass
    c = CLUSTER
    plate(S, lambda u, v, k: V((c.x - (.192 + k) * math.copysign(abs(math.cos(math.pi * u)) ** .45, math.cos(math.pi * u)), lerp(1.688 + .020 * abs(2 * u - 1) ** 2, 1.88, v), 1.664 + (.106 + k) * abs(math.sin(math.pi * u)) ** .45 - .02 * v)), SOFT, W, .012, 28, 6, .05, 0)
    bx(S, (.385, .04, .15), c + V((0, .035, -.01)), GRIP, .012, CLUSTER_TILT); bx(S, (.325, .012, .128), c + V((0, .0075, -.002)), GLOSS, .006, CLUSTER_TILT)
    # stalks and column shroud
    a = V((0, -math.cos(RAKE), math.sin(RAKE))); rod(S, HUB - a * .30, HUB - a * .035, .042, SOFT, 24); rod(S, HUB - a * .06, HUB - a * .030, .050, GRIP, 24)
    for s in (-1, 1): p = HUB - a * .055 + V((s * .04, 0, .008)); e = p + V((s * .125, -.012, .022)); rod(S, p, e, .0065, GRIP, 10); rod(S, e - V((s * .03, 0, .005)), e, .0095, GRIP, 12); rod(S, e - V((s * .012, 0, .002)), e + V((s * .003, 0, 0)), .0100, SATIN, 12)
    # middle: the big screen, vents, a row of knobs and switches
    m = MIDDLE; R3 = Matrix.Rotation(MIDDLE_TURN, 4, "Z") @ Matrix.Rotation(MIDDLE_TILT, 4, "X")
    S.solid(_moved(rbox((.362, .014, .217), (0, .008, 0), .010, 3), Matrix.Translation(m) @ R3), GLOSS, W); S.solid(_moved(rbox((.366, .008, .221), (0, .016, 0), .010, 3), Matrix.Translation(m) @ R3), SATIN, W)
    bx(S, (.10, .10, .10), m + V((0, .06, -.05)), GRIP, .02)
    for s in (-1, 1): vent(S, (s * .080, 1.733, 1.497), .140, .046, -.02)
    vent(S, (-.735, 1.703, 1.500), .135, .050, -.02, .14); vent(S, (.80, 1.690, 1.500), .135, .050, -.02, -.16); vent(S, (-.90, 1.66, 1.60), .0001, .0001, 0) if False else None
    bx(S, (.33, .016, .060), (0, 1.739, 1.420), GLOSS, .006, .08)
    for s in (-1, 1): knob(S, (s * .125, 1.732, 1.420), (0, -1, .08), .021)
    for i in range(5): bx(S, (.030, .008, .022), ((i - 2) * .037, 1.730, 1.421), GRIP if i != 2 else TAIL, .003, .08); bx(S, (.012, .002, .002), ((i - 2) * .037, 1.7255, 1.427), GLOW, .0005, .08)
    # glovebox, with its seam and latch
    plate(S, lambda u, v, k: V((lerp(.24, .74, u), 1.742 - k + .02 * (1 - v) - .10 * lerp(.24, .74, u) ** 3, lerp(1.350, 1.470, v))), SOFT, W, .010, 12, 8, .05, .08); bx(S, (.07, .010, .014), (.49, 1.722, 1.448), SATIN, .004)
    # speaker grilles by the windscreen, demister slot
    for i in range(12): bx(S, (1.30 - .02 * i, .004, .003), (0, 2.02 + i * .008, 1.677 - .0022 * i), GRIP, .001, -.25, 0, 1)
    # pedals and the footwell
    for x, w, h in ((-.36, .055, .15), (-.50, .085, .075)): bx(S, (w, .012, h), (x, 2.02, 1.245), SATIN, .004, -.5); rod(S, (x, 2.03, 1.27), (x, 2.12, 1.38), .008, GRIP, 8); [bx(S, (w * .8, .004, .006), (x, 2.012 + (k - 1) * .014 * (h / .15), 1.245 + (k - 1) * h * .28), GRIP, .001, -.5) for k in range(3)]

def wheel_():
    """The steering wheel. Origin at its hub; it turns about the column, which points at the driver's chest."""
    S = Suit(); a = V((0, -math.cos(RAKE), math.sin(RAKE))); u = V((0, math.sin(RAKE), math.cos(RAKE))); r = V((1, 0, 0)); at = lambda x, y, z: r * x + u * y + a * z
    n, k = 72, 14; rows = []
    for i in range(n):
        q = 2 * math.pi * i / n; c, s = math.cos(q), math.sin(q); R_ = .180 if s > -.80 else .144 / -s; fat = .0155 + .0025 * math.exp(-((abs(c) - .96) / .06) ** 2)      # a flat bottom, thumb rests at the grips
        rows.append([at(c * (R_ + fat * math.cos(b)), s * (R_ + fat * math.cos(b)), .022 + fat * 1.1 * math.sin(b)) for b in [2 * math.pi * j / k for j in range(k)]])
    S.grid(rows + rows[:1], [W] * (n + 1), lambda j, i: HIDE if min(abs(j - 0), abs(j - 72), abs(j - 36)) < 7 else STITCH if False else GRIP)
    for s in (-1, 1):
        pts = [at(s * t, -.004 - .010 * math.sin(math.pi * min(1, t / .17)), .012 + .010 * (t / .17)) for t in (.045, .09, .13, .168)]; ribbon(S, pts, lambda p: u, .040, .012, GRIP, W); ribbon(S, [p - u * .021 + a * .003 for p in pts], lambda p: u, .004, .010, SATIN, W)
        S.solid(_moved(rbox((.046, .012, .026), (0, 0, 0), .004, 2), Matrix.Translation(at(s * .098, -.012, .0215)) @ Matrix.Rotation(-RAKE, 4, "X")), GLOSS, W)
        for j in (-1, 1): S.solid(_moved(rbox((.012, .003, .003), (0, 0, 0), .001, 1), Matrix.Translation(at(s * .098 + j * .012, -.012, .0285)) @ Matrix.Rotation(-RAKE, 4, "X")), GLOW, W)
    ribbon(S, [at(0, y, z) for y, z in ((-.045, .012), (-.09, .015), (-.142, .022))], lambda p: r, .046, .012, SATIN, W)
    S.solid(_moved(rbox((.135, .034, .092), (0, 0, 0), .016, 4), Matrix.Translation(at(0, -.004, .012)) @ Matrix.Rotation(-RAKE, 4, "X")), SOFT, W)
    ring_ = [at(.017 * math.cos(q), -.004 + .017 * math.sin(q), .030) for q in [2 * math.pi * i / 25 for i in range(25)]]; pipe(S, ring_, .0018, SATIN, 6, 1); pipe(S, [at(-.009, -.011, .030), at(0, .004, .030), at(.009, -.011, .030)], .0016, STITCH, 6, 3)
    S.ring(at(0, .180, .022), r, .0172, .0016, STITCH, W); S.ring(at(.004, .180, .022), r, .0172, .0016, STITCH, W); S.ring(at(-.004, .180, .022), r, .0172, .0016, STITCH, W)
    return S

def console(S):
    # between the seats, rising to meet the dash
    prof = [(1.78, 1.40), (1.62, 1.385), (1.50, 1.365), (1.30, 1.355), (1.00, 1.355), (.62, 1.36)]
    plate(S, lambda u, v, k: V((lerp(-.115, .115, u), *(lambda t: (lerp(prof[min(int(t), 4)][0], prof[min(int(t), 4) + 1][0], t - min(int(t), 4)), lerp(prof[min(int(t), 4)][1], prof[min(int(t), 4) + 1][1], t - min(int(t), 4)) + k - .02 * abs(2 * u - 1) ** 4))(v * 5))), GLOSS, W, .010, 8, 24, .03, .04)
    for s in (-1, 1): bx(S, (.022, 1.16, .23), (s * .122, 1.20, 1.262), SOFT, .010); pipe(S, [(s * .122, y, z + .008) for y, z in prof], .0055, SATIN, 8, 4)
    # gear selector in its gaiter
    lathe(S, [(.040, 0), (.038, .006), (.030, .014), (.016, .040), (.011, .055)], (0, 1.47, 1.366), (0, -.10, 1), HIDE, W, 24); rod(S, (0, 1.465, 1.41), (0, 1.455, 1.47), .008, SATIN); bx(S, (.042, .058, .060), (0, 1.450, 1.492), GRIP, .018, .15); bx(S, (.026, .036, .003), (0, 1.445, 1.523), SATIN, .001, .15)
    for i in range(4): bx(S, (.010, .010, .002), (.062, 1.505 - i * .024, 1.377), GLOW if i == 2 else GRIP, .001)
    # handbrake, two cup holders with a flask, padded armrest
    bx(S, (.030, .10, .026), (-.055, 1.315, 1.375), GRIP, .008); rod(S, (-.055, 1.33, 1.385), (-.055, 1.19, 1.425), .011, GRIP, 14); rod(S, (-.055, 1.20, 1.422), (-.055, 1.183, 1.427), .008, SATIN, 12)
    for y in (1.085,): 
        for x in (-.050, .050): hoop(S, [(.036, -.05), (.036, .004), (.041, .006), (.043, 0), (.043, -.05)], (x, y, 1.365), (0, 0, 1), SATIN, 28); lathe(S, [(.036, 0), (.036, .002), (.001, .002)], (x, y, 1.325), (0, 0, 1), GRIP, W, 24)
    lathe(S, [(.028, 0), (.032, .004), (.033, .12), (.031, .13), (.024, .138), (.024, .150), (.026, .151), (.026, .175), (.022, .180), (.001, .180)], (.050, 1.085, 1.328), (0, 0, 1), SATIN, W, 28); S.ring((.050, 1.085, 1.41), (0, 0, 1), .0335, .003, STITCH, W)
    bx(S, (.205, .36, .075), (0, .80, 1.415), HIDE, .028, 0, 0, 4)
    for s in (-1, 1): stitches(S, [(s * .078, .97, 1.450), (s * .080, .80, 1.4535), (s * .078, .64, 1.450)], None)

def seat(S, x):
    M = Matrix.Translation((x, .74, 1.42)) @ Matrix.Rotation(math.radians(10), 4, "X")          # leaning back
    put = lambda size, p, m, b, ry=0.0, rx=0.0: S.solid(_moved(rbox(size, (0, 0, 0), b, 4), M @ Matrix.Translation(V(p)) @ Matrix.Rotation(ry, 4, "Y") @ Matrix.Rotation(rx, 4, "X")), m, W)
    bx(S, (.44, .40, .16), (x, .95, 1.26), GRIP, .02); [bx(S, (.035, .62, .03), (x + s * .17, .98, 1.175), STEEL, .006) for s in (-1, 1)]
    for i in range(3): bx(S, (.33, .152, .095), (x, .845 + i * .150, 1.375 + .008 * i), CARPET if i < 2 else HIDE, .030, .05)
    for s in (-1, 1): bx(S, (.090, .47, .125), (x + s * .205, .985, 1.385), HIDE, .040, .05, 0, 4); stitches(S, [(x + s * .176, .78, 1.436), (x + s * .176, .98, 1.446), (x + s * .176, 1.18, 1.452)], None)
    put((.40, .06, .60), (0, -.035, .31), GRIP, .03)
    for i in range(4): put((.31, .085, .137), (0, .020, .095 + i * .134), CARPET if i < 3 else HIDE, .028)
    for s in (-1, 1): put((.090, .130, .50), (s * .195, .035, .27), HIDE, .040); put((.13, .10, .16), (s * .165, .015, .555), HIDE, .040)
    for s in (-1, 1): rod(S, M @ V((s * .055, 0, .60)), M @ V((s * .055, .005, .72)), .007, SATIN, 10)
    put((.27, .095, .175), (0, .012, .775), HIDE, .040)
    o = 1 if x > 0 else -1; top = V((o * .96, .60, 2.02)); ribbon(S, [top, (o * .955, .60, 1.70), (o * .95, .62, 1.28)], lambda p: V((0, 1, 0)), .046, .0025, GRIP, W); bx(S, (.03, .06, .09), top, SOFT, .010)
    bx(S, (.026, .05, .09), (x - o * .245, .84, 1.44), GRIP, .008); bx(S, (.020, .036, .012), (x - o * .245, .84, 1.487), TAIL, .003)

def doors(S):
    def side(s):
        f = (lambda q: q) if s > 0 else (lambda q: 180 - q); X = lambda y, z, k=0.0: V((s * (min(1.045, abs(on_side(1)(V((1, y, z))).x) - .080) - k), y, z))
        panel_ = lambda a, b, c, d, m, h=.014: plate(S, lambda u, v, k: skin(lerp(a, b, u), f(lerp(c, d, v)), INNER - .002 - k), m, W, h, 22, 8, .03, .06)
        panel_(2.50, 4.30, -19, -1, HIDE); panel_(2.50, 4.30, -50, -20, SOFT, .018)
        stitches(S, [skin(lerp(2.58, 4.22, t / 8), f(-2.6), INNER - .0165) for t in range(9)], None)
        pipe(S, [skin(lerp(2.52, 4.28, t / 8), f(-19.5), INNER - .018) for t in range(9)], .0045, SATIN, 8, 5); pipe(S, [skin(lerp(2.52, 4.28, t / 8), f(-20.6), INNER - .017) for t in range(9)], .0028, GLOW, 6, 5)
        x = s * .962; bx(S, (.115, .60, .055), (x, 1.02, 1.545), HIDE, .024, .02, 0, 4); bx(S, (.075, .17, .012), (x - s * .006, 1.25, 1.580), GLOSS, .004, .04)
        for i in range(2):
            for j in range(2): bx(S, (.022, .032, .010), (x - s * .006 + (j - .5) * .030, 1.215 + i * .048, 1.590), GRIP, .003, .14)
        pipe(S, [(s * .985, 1.30, 1.66), (s * .955, 1.315, 1.665), (s * .950, 1.40, 1.665), (s * .985, 1.415, 1.66)], .008, SATIN, 10, 6)                   # the latch
        for i in range(9): bx(S, (.004, .15 - .006 * abs(i - 4) ** 1.5, .005), X(1.50, 1.28 + i * .013, .012), GRIP, .001, 0, 0, 1)
        pipe(S, [skin(2.75, f(47), INNER - .006), skin(2.80, f(46.5), INNER - .05), skin(3.05, f(46.5), INNER - .05), skin(3.10, f(47), INNER - .006)], .010, SOFT, 10, 6)     # grab handle over the door
        p0, p1 = skin(3.86, f(1), -.045), skin(3.72, f(46), -.045); rod(S, p0, p1, .013, SOFT, 14)                                                        # the quarter-light bar
    mirror(side)

def roof(S):
    z = lambda y: hull(min((abs(hull(k / 50, 90).y - y), k / 50) for k in range(50, 250))[1], 90).z + INNER
    for s in (-1, 1): bx(S, (.42, .15, .016), (s * .44, 1.26, z(1.26) - .020), TRIM, .008, -.20); bx(S, (.055, .06, .004), (s * .44, 1.22, z(1.22) - .032), GRIP, .001, -.18)
    bx(S, (.24, .30, .035), (0, 1.12, z(1.12) - .012), SOFT, .014, -.04); 
    for s in (-1, 1): bx(S, (.075, .055, .010), (s * .055, 1.04, z(1.04) - .030), DOME, .006, -.03)
    for i in range(4): bx(S, (.036, .026, .010), ((i - 1.5) * .046, 1.14, z(1.14) - .030), GRIP, .003, -.03); bx(S, (.012, .003, .002), ((i - 1.5) * .046, 1.135, z(1.14) - .036), GLOW, .0005)
    for s in (-1, 1): bx(S, (.012, 1.55, .008), (s * .62, .30, z(.3) - .012), DOME, .003)
    # the mirror on its stalk, turned to the driver
    rod(S, (0, 1.43, z(1.43) + .01), (-.005, 1.480, 2.125), .008, GRIP, 12); T_ = Matrix.Translation((-.01, 1.475, 2.095)) @ Matrix.Rotation(math.radians(-19), 4, "Z") @ Matrix.Rotation(math.radians(2), 4, "X")
    S.solid(_moved(rbox((.262, .030, .076), (0, .012, 0), .014, 4), T_), GRIP, W); S.solid(_moved(rbox((.246, .006, .062), (0, -.004, 0), .0028, 2), T_), REAR, W)

def back(S):
    bx(S, (2.3, .04, 1.40), (0, -.58, 1.76), TRIM, .012); bx(S, (.64, .03, .94), (0, -.555, 1.66), SOFT, .03); bx(S, (.42, .012, .26), (0, -.538, 1.90), GLOSS, .02); bx(S, (.03, .03, .16), (.24, -.53, 1.62), SATIN, .008)
    for s in (-1, 1):
        for z in (1.34, 1.70, 2.04): bx(S, (.36, .28, .32), (s * .70, -.42, z), TRIM, .022); bx(S, (.33, .010, .29), (s * .70, -.276, z), LINING, .012); bx(S, (.10, .014, .016), (s * .70, -.266, z + .10), SATIN, .004)
    bx(S, (1.50, 2.70, .03), (0, .82, 1.150), CARPET, .01)
    for s in (-1, 1): bx(S, (.44, .50, .012), (s * .43, 1.50, 1.170), GRIP, .005); [bx(S, (.38, .010, .005), (s * .43, 1.30 + i * .045, 1.178), SOFT, .002, 0, 0, 1) for i in range(10)]

def legs(S):
    """Your own lap: thighs on the seat, shins into the footwell, boots by the pedals."""
    for s in (-1, 1):
        hip, kn, an = V((-.43 + s * .085, .80, 1.535)), V((-.43 + s * .125, 1.285, 1.565)), V((-.43 + s * .105, 1.66, 1.265))
        limb(S, hip, kn, an, lambda t: table([(0, .100), (.6, .090), (1, .082), (2, .066)], t)[0], SUIT, lambda t: W, 20, 40, 0, 1.98, lambda t, q: .005 * math.sin(t * 34) * math.exp(-((t - 1) / .35) ** 2), True, True)
        S.ring(hip.lerp(kn, .62), kn - hip, .092, .008, ACCENT if s > 0 else SOFT, W); bx(S, (.118, .27, .10), (an.x, an.y + .075, an.z - .035), GRIP, .035, -.25)

def pane(S):
    s0, s1, q0, q1 = SCREEN_WALL; quads(S, lambda u, v: skin(lerp(s0, s1, u), lerp(q0, q1, v), -.02), 14, 20, PANE, (0, 0, 1.0, 1.6), True)

def wipers(S):
    for a, b in ((103, 74), (74, 60)):
        p, e = skin(4.70, a, .016), skin(4.60, b, .020); rod(S, p, e, .006, GRIP, 8); d = (e - p).normalized(); lathe(S, [(.014, 0), (.014, .012), (.008, .016)], p, skin(4.7, a, .1) - p, GRIP, W, 14)
        rod(S, skin(4.625, a - 4, .010), skin(4.585, b - 1.5, .010), .005, GRIP, 8)

def make_cabin():
    N["wipe"](); materials(); finishes(); S = Suit(); shell(S); dash(S); console(S); doors(S); roof(S); back(S); legs(S); wipers(S)
    for x in (-.43, .43): seat(S, x)
    G = Suit(); pane(G)
    return [soften(weave(finish(x, n, reach, 40))) for x, n, reach in ((S, "Cabin", .16), (wheel_(), "CabinWheel", .06))] + [finish(G, "CabinGlass", rays=1)]

def weave(o):
    """Cloth and hide are finer in here than the suits' heavy cloth, whose texture they share."""
    uv = o.data.uv_layers[0].data; fine = {"Cab Lining": 5, "Cab Carpet": 5, "Cab Leather": 3.5, "Cab Suit": 6}
    for p in o.data.polygons:
        k = fine.get(o.data.materials[p.material_index].name, 1)
        for i in p.loop_indices: uv[i].uv = uv[i].uv * k
    return o

def soften(o):
    """Light bounces about in a small bright room: corners are dim, never black."""
    col = o.data.color_attributes["Col"].data; low = {}
    for p in o.data.polygons:
        k = .90 if o.data.materials[p.material_index].name == "Cab Suit" else .60
        for v in p.vertices: low[v] = max(k, low.get(v, 0))
    for v, k in low.items(): r, g, b, a = col[v].color_srgb; col[v].color_srgb = (k + (1 - k) * r, g, b, a)
    return o

if __name__ == "__main__":
    parts = make_cabin(); bpy.ops.object.select_all(action="DESELECT")
    for o in parts: o.select_set(True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "Cockpit.fbx"), use_selection=True, object_types={"MESH"}, apply_scale_options="FBX_SCALE_UNITS", axis_forward="-Z", axis_up="Y", mesh_smooth_type="FACE", use_tspace=False, bake_anim=False)
