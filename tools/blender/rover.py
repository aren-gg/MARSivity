"""
The crew rover, v2. An original design: a pressurised cabin on a ladder frame, two suits hung on the back
wall (suitports), woven metal tyres with grousers, and double wishbones with coil-overs that really move.

Like the astronaut's suit, every hard piece is a closed, bevelled solid with a gap to its neighbour. Each moving
part is its own object, drawn at its own pivot; the game places and moves them (MarsRoverModel.cs, MarsRover.cs).
Vertex colours: r open sky (ambient occlusion), g outer edges (wear), b inner corners (where dirt collects).
Metres. Blender x right, y forward, z up; the origin is on the ground between the wheels.

    blender -b --factory-startup -P rover.py [-- preview_dir]
"""
import bpy, bmesh, math, os, sys, random
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__))
_n = "astronaut_suit.py"; __file__ = os.path.join(HERE, _n)
exec(compile(open(__file__).read().split('if __name__ == "__main__":')[0], __file__, "exec"))       # Suit, limb, loft, plate, lathe, tube, bolt ...
exec(compile(open(os.path.join(HERE, "astronaut_model.py")).read().split("def model(")[0], "astronaut_model.py", "exec"))
OUT = os.path.join(HERE, "../../My project/Assets/Resources/Rover")
W = {}                                          # no skin weights here

R, HALF, BASE, TRACK = 0.62, 0.25, 3.5, 2.9     # wheel radius, half its width, axle to axle, wheel to wheel
LOW_IN, LOW_OUT = (0.52, 0.60), (1.15, -0.15)   # lower wishbone: chassis pivot (x, z), ball joint (x, z from the axle)
UP_IN, UP_OUT = (0.60, 0.88), (1.13, 0.20)      # upper wishbone
COIL_ON_ARM, COIL_TOP = 0.66, (0.70, 1.10)      # share of the lower arm where the coil-over stands, its top mount
TIE_IN, TIE_OUT = (0.50, 0.66, 0.26), (1.13, 0.02, 0.26)


def materials():
    g = globals()
    for k, a in dict(PAINT=("Paint", "DAD6CC", .4), ACCENT=("Accent", "D9562C", .45), DARK=("Dark", "33373D", .5, .3), ALLOY=("Alloy", "A9ABAC", .3, .9), STEEL=("Steel", "4A4D52", .4, .85),
                     FOIL=("Foil", "C08A3C", .25, 1), CLOTH=("Cloth", "CFCABD", .9), BLUR=("Blur", "8C8C8C", .6), RUBBER=("Rubber", "202125", .8), TREAD=("Tread", "8C8A86", .4, .9), MESH=("Mesh", "77777A", .4, .9),
                     SOLAR=("Solar", "101A3C", .15, .4), RADIATOR=("Radiator", "E9E9E6", .35), LAMP=("Lamp", "FFFFFF", .3, 0, "FFF3DC", 6), TAIL=("Tail Lamp", "400806", .3, 0, "FF3A26", 2),
                     AMBER=("Amber", "402004", .3, 0, "FFB03A", 2), SCREEN=("Screen", "0B141A", .2, 0, "63D2F2", 1.5), INSIDE=("Interior", "8F8B82", .7), SEAT=("Seat", "4A3A30", .8), CABIN=("Cabin Light", "FFFFFF", .5, 0, "FFE2B8", 2),
                     VISOR=("Visor", "9A7038", .08, 1), GLASS=("Glass", "20282C", .05), LENS=("Lens", "20282C", .03, .5), DECAL=("Decal", "FFFFFF", .6)).items(): g[k] = mat(*a)


# ------------------------------------------------------------------ one object from many solids
def finish(S, name, reach=0.7, rays=26, rough_ao=True):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in S.v], [], S.f)
    for m in S.mats: me.materials.append(m)
    for p, k in zip(me.polygons, S.m): p.material_index = k; p.use_smooth = True
    layer = me.uv_layers.new(name="UVMap"); k = 0
    for t in S.uv:
        for c in t: layer.data[k].uv = c; k += 1
    solid = bmesh.new(); solid.from_mesh(me); flat = getattr(S, "flat", set())
    solid.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(solid, faces=[f for f in solid.faces if f.index not in flat]); solid.to_mesh(me); solid.free()
    me.set_sharp_from_angle(angle=math.radians(35))
    bvh = BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons if me.materials[p.material_index].name not in ("Glass", "Lens", "Decal", "Blur")])
    rnd = random.Random(4); dirs = [V((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized() for _ in range(rays)]
    near = [V() for _ in me.vertices]; cnt = [0] * len(me.vertices); link = [[] for _ in me.vertices]
    for e in me.edges:
        a, b = e.vertices; d = (me.vertices[b].co - me.vertices[a].co).normalized(); near[a] += d; near[b] -= d; cnt[a] += 1; cnt[b] += 1; link[a].append(b); link[b].append(a)
    out = []
    for i, v in enumerate(me.vertices):
        n = v.normal; o = v.co + n * 0.006; hit = tot = 0.0
        for d in dirs:
            k = d.dot(n)
            if k < 0: d = -d; k = -k
            h = bvh.ray_cast(o, d, reach); tot += k
            if h[0] is not None: hit += k * (1 - h[3] / reach) ** 0.5
        bend = near[i].dot(n) / max(1, cnt[i]) * 3.2
        out.append([0.12 + 0.88 * max(0.0, 1 - hit / max(tot, 1e-5)), max(0.0, min(1.0, -bend)), max(0.0, min(1.0, bend))])
    for _ in range(6):
        now = [o[0] for o in out]
        for i, l in enumerate(link):
            if l: out[i][0] = 0.4 * now[i] + 0.6 * sum(now[j] for j in l) / len(l)
    col = me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="POINT")
    for i, o in enumerate(out): col.data[i].color_srgb = (o[0], o[1], o[2], 1)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    print("PART %-12s %6d verts %6d tris" % (name, len(me.vertices), sum(len(p.vertices) - 2 for p in me.polygons)))
    return ob


def simpler(ob, name, smallest, ratio):
    """A lighter copy for further off: small loose pieces go, the rest is thinned."""
    me = ob.data.copy(); me.name = name; bm = bmesh.new(); bm.from_mesh(me); seen = set(); drop = []
    for v in bm.verts:
        if v in seen: continue
        pile, isle = [v], []; seen.add(v)
        while pile:
            a = pile.pop(); isle.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b not in seen: seen.add(b); pile.append(b)
        lo = [min(a.co[k] for a in isle) for k in range(3)]; hi = [max(a.co[k] for a in isle) for k in range(3)]
        if (V(hi) - V(lo)).length < smallest: drop += isle
    bmesh.ops.delete(bm, geom=drop, context="VERTS"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    d = o.modifiers.new("d", "DECIMATE"); d.ratio = ratio; d.use_collapse_triangulate = True
    bpy.context.view_layer.update(); low = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); o.modifiers.clear(); o.data = low; low.name = name
    print("PART %-12s %6d tris" % (name, sum(len(p.vertices) - 2 for p in low.polygons)))
    return o


# ------------------------------------------------------------------ small helpers
def box(S, size, at, m, b=0.012, rot=None, seg=2): S.solid(rbox(size, at, b, seg, rot.to_4x4() if rot else None), m, W)
def hoop(S, prof, at, axis, m, n=48):
    """A turned ring: the profile closes on itself, so the middle stays open."""
    F = frame_z(V(), V(axis)); S.grid([[V(at) + F @ V((r * math.cos(q), r * math.sin(q), z)) for q in [2 * math.pi * i / n for i in range(n)]] for r, z in prof + prof[:1]], [W] * (len(prof) + 1), m)
def rod(S, a, b, r, m, n=14, end=0.12):
    a, b = V(a), V(b); L = (b - a).length; e = min(r * 0.35, L * 0.2); lathe(S, [(r - e, 0), (r, e), (r, L - e), (r - e, L)], a, b - a, m, W, n)
def pipe(S, pts, r, m, n=10, per=8): tube(S, pts, r, m, W, n=n, rib=0, per=per)
def screws(S, pts, axis, r=0.008, m=None):
    for p in pts: bolt(S, p, axis, r, m or STEEL, W)
def mirror(f):
    for s in (-1, 1): f(s)
def quads(S, P, nu, nv, m, uv=(0, 0, 1, 1), flip=False):
    """An open skin (glass, decals): faces keep the side they are drawn on."""
    if not hasattr(S, "flat"): S.flat = set()
    s, base = S.slot(m), len(S.v)
    for i in range(nu + 1):
        for j in range(nv + 1): S.v.append(V(P(i / nu, j / nv))); S.w.append(W)
    for i in range(nu):
        for j in range(nv):
            q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            if flip: q = q[::-1]
            S.flat.add(len(S.f)); S.f.append(tuple(base + a * (nv + 1) + b for a, b in q)); S.m.append(s)
            S.uv.append(tuple((uv[0] + (uv[2] - uv[0]) * a / nu, uv[1] + (uv[3] - uv[1]) * b / nv) for a, b in q))

ATLAS = {}
for line in open(os.path.join(HERE, "rover_decals.txt")):
    a = line.split(); ATLAS[a[0]] = tuple(float(x) for x in a[1:])
def decal(S, name, at, right, up, high, on=None):
    """A printed label. right and up span it as you read it; on(point) lays it on a curved surface."""
    u0, v0, u1, v1 = ATLAS[name]; right, up = V(right).normalized(), V(up).normalized(); wide = high * (u1 - u0) / (v1 - v0); n = right.cross(up)
    def P(u, v):
        p = V(at) + right * ((u - 0.5) * wide) + up * ((v - 0.5) * high)
        return (on(p) if on else p) + n * 0.0025
    quads(S, P, 8 if on else 1, 4 if on else 1, DECAL, (u0, v0, u1, v1))


# ------------------------------------------------------------------ the cabin's shape
ROWS = [(0.0, -2.12, 1.08, 2.24, 0.98), (0.10, -2.05, 1.01, 2.32, 1.06), (0.80, -1.35, 0.98, 2.36, 1.12), (2.40, 0.25, 0.98, 2.38, 1.13), (3.35, 1.16, 0.98, 2.35, 1.11),
        (3.62, 1.40, 0.98, 2.26, 1.09), (4.70, 2.30, 1.00, 1.66, 0.98), (4.95, 2.50, 1.05, 1.51, 0.92), (5.10, 2.60, 1.13, 1.41, 0.84), (5.20, 2.63, 1.21, 1.33, 0.74)]
def hermite(rows, x):
    x = max(rows[0][0], min(rows[-1][0], x)); i = max(0, min(len(rows) - 2, next((k for k in range(len(rows) - 1) if x <= rows[k + 1][0]), 0)))
    def slope(k, c):
        if k in (0, len(rows) - 1): return 0 if False else (rows[min(k + 1, len(rows) - 1)][c] - rows[max(k - 1, 0)][c]) / (rows[min(k + 1, len(rows) - 1)][0] - rows[max(k - 1, 0)][0])
        a = (rows[k][c] - rows[k - 1][c]) / (rows[k][0] - rows[k - 1][0]); b = (rows[k + 1][c] - rows[k][c]) / (rows[k + 1][0] - rows[k][0])
        return 0 if a * b <= 0 else 2 * a * b / (a + b)
    a, b = rows[i], rows[i + 1]; h = b[0] - a[0]; t = (x - a[0]) / h
    return [(2 * t ** 3 - 3 * t * t + 1) * a[c] + (t ** 3 - 2 * t * t + t) * h * slope(i, c) + (-2 * t ** 3 + 3 * t * t) * b[c] + (t ** 3 - t * t) * h * slope(i + 1, c) for c in range(1, len(a))]
def hull(s, q):
    """A point on the cabin: s runs back to front, q degrees round it (0 right side, 90 roof, 180 left, 270 belly)."""
    y, b, t, w = hermite(ROWS, s); a = math.radians(q); c, z = math.cos(a), math.sin(a); mid = lerp(b, t, 0.46)
    n = 3.9 if z > 0 else 2.7
    k = lambda x: math.copysign(abs(x) ** (2 / n), x)
    return V((w * k(c), y, mid + (t - mid) * k(z) if z > 0 else mid + (mid - b) * k(z)))
def skin(s, q, h=0.0):
    p = hull(s, q)
    if h == 0: return p
    e = 0.02; ds = hull(min(5.2, s + e), q) - hull(max(0, s - e), q); dq = hull(s, q + 0.7) - hull(s, q - 0.7); n = ds.cross(dq)
    return p + n.normalized() * h
def on_side(sx):
    """Lays a point on the cabin's side by searching for its height there."""
    def f(p):
        s = min((abs(hull(k / 40, 0).y - p.y), k / 40) for k in range(0, 200))[1]; best = min((abs(hull(s, q * 0.5).z - p.z), q * 0.5) for q in range(-90, 100))[1]
        h = skin(s, best if sx > 0 else 180 - best, 0.017); return V((h.x, p.y, p.z))
    return f

def panel(S, s0, s1, q0, q1, m, h=0.014, gap=0.006, n=12, nv=12, rnd=0.05, soft=0.06):
    ls = max(0.05, (hull(s1, (q0 + q1) / 2) - hull(s0, (q0 + q1) / 2)).length); lq = max(0.05, sum((hull((s0 + s1) / 2, lerp(q0, q1, (k + 1) / 8)) - hull((s0 + s1) / 2, lerp(q0, q1, k / 8))).length for k in range(8)))
    a, b = gap / ls, gap / lq
    plate(S, lambda u, v, k: skin(lerp(s0, s1, a + u * (1 - 2 * a)), lerp(q0, q1, b + v * (1 - 2 * b)), k), m, W, h, n, nv, soft, rnd)

def window(S, G, s0, s1, q0, q1, m, rim=0.05, h=0.022, rnd=0.09, lean=0.0):
    """A pane in a frame, filling one cell of the panel layout."""
    ls = (hull(s1, (q0 + q1) / 2) - hull(s0, (q0 + q1) / 2)).length; lq = sum((hull((s0 + s1) / 2, lerp(q0, q1, (k + 1) / 8)) - hull((s0 + s1) / 2, lerp(q0, q1, k / 8))).length for k in range(8))
    def ring(d, k):
        a, b, r = ls / 2 - d, lq / 2 - d, max(0.012, rnd - d); out = []
        side = [((a, -b + r), (a, b - r)), ((a - r, b), (-a + r, b)), ((-a, b - r), (-a, -b + r)), ((-a + r, -b), (a - r, -b))]
        for i, (p0, p1) in enumerate(side):
            for j in range(9): out.append((lerp(p0[0], p1[0], j / 8), lerp(p0[1], p1[1], j / 8)))
            c = (p1[0] - (r if i == 0 else 0) + (r if i == 2 else 0), p1[1] - (r if i == 1 else 0) + (r if i == 3 else 0))
            for j in range(1, 5): q = math.radians(90 * i + 18 * j); out.append((c[0] + r * math.cos(q), c[1] + r * math.sin(q)))
        return [skin(lerp(s0, s1, 0.5 + x / ls), lerp(q0, q1, 0.5 + y / lq), k) for x, y in out]
    rows = [ring(0.006, -0.02), ring(0.006, h * 0.6), ring(0.012, h), ring(rim * 0.62, h), ring(rim * 0.80, h * 0.65), ring(rim, h * 0.3), ring(rim, -0.045)]
    S.grid(rows, [W] * len(rows), m)
    S.grid([ring(rim - 0.004, 0.0), ring(rim - 0.004, 0.006), ring(rim + 0.010, 0.006), ring(rim + 0.010, -0.004)], [W] * 4, RUBBER)      # the seal
    a, b = (rim - 0.004) / ls, (rim - 0.004) / lq
    def pane(u, v):
        x, y = 2 * u - 1, 2 * v - 1; k = 0.10; x, y = x * (1 - k * y ** 6 * abs(x) ** 3), y * (1 - k * x ** 6 * abs(y) ** 3)
        return skin(lerp(s0, s1, a + (x + 1) / 2 * (1 - 2 * a)), lerp(q0, q1, b + (y + 1) / 2 * (1 - 2 * b)), -0.002)
    quads(G, pane, 10, 10, GLASS, (0, 0, ls, lq))
    p = ring(rim * 0.36, h); mid = V(sum(p, V()) / len(p)); up = (p[1] - p[0]).cross(mid - p[0]).normalized()
    screws(S, p[4::13], up if up.dot(mid - V((0, mid.y, 1.6))) > 0 else -up, 0.007, STEEL)


# ------------------------------------------------------------------ a suited figure (hung on a suitport, or at the wheel)
def figure(S, M, seated):
    """Local: x its left-right, y ahead of it, z up, the hips at the origin."""
    def T(*p): return M @ V(p)
    def egg(c, r, m, n=20, k=10):
        rings = [[T(c[0] + r[0] * math.sin(a) * math.cos(q), c[1] + r[1] * math.sin(a) * math.sin(q), c[2] + r[2] * math.cos(a)) for q in [2 * math.pi * i / n for i in range(n)]] for a in [math.pi * (j + 0.5) / k for j in range(k)]]
        S.grid(rings, [W] * k, m, True, True)
    def cuffs(a, b, r, m, at):
        for t in at: p = a.lerp(b, t); S.ring(p, b - a, r, r * 0.16, m, W)
    rings = []
    for z, w, d, y in ((-0.13, .10, .08, 0), (-0.08, .165, .125, 0), (0.02, .185, .14, 0), (0.12, .175, .135, 0), (0.28, .205, .155, .01), (0.42, .225, .16, .005), (0.50, .19, .14, 0), (0.56, .11, .10, 0)):
        rings.append([T(math.copysign(abs(math.cos(q)) ** .8, math.cos(q)) * w, y + math.copysign(abs(math.sin(q)) ** .8, math.sin(q)) * d, z) for q in [2 * math.pi * i / 28 for i in range(28)]])
    S.grid(rings, [W] * len(rings), CLOTH, True, True)
    ax = (M.to_3x3() @ V((0, 0, 1)))
    S.ring(T(0, 0, 0.02), ax, 0.175, 0.018, DARK, W); S.ring(T(0, 0, .565), ax, 0.135, 0.022, ALLOY, W)
    egg((0, 0.005, 0.70), (0.155, 0.165, 0.165), PAINT)
    n = 14; quadsM = [[T(0.158 * math.sin(a) * math.sin(b) * 1.0, 0.005 + 0.176 * math.cos(a) * math.sin(b), 0.70 + 0.150 * math.cos(b)) for b in [math.radians(lerp(48, 118, j / 8)) for j in range(9)]] for a in [math.radians(lerp(-68, 68, i / n)) for i in range(n + 1)]]
    bm = bmesh.new(); vv = [[bm.verts.new(p) for p in r] for r in quadsM]
    for i in range(n):
        for j in range(8): bm.faces.new((vv[i][j], vv[i + 1][j], vv[i + 1][j + 1], vv[i][j + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=-0.008); S.solid(bm, VISOR, W)
    box_ = lambda size, at, m, b=0.02: S.solid(rbox(size, (0, 0, 0), b, 3, None), m, W) if False else S.solid(_moved(rbox(size, at, b, 3), M), m, W)
    box_((0.22, 0.07, 0.15), (0, 0.175, 0.30), DARK); box_((0.09, 0.03, 0.04), (0.0, 0.215, 0.33), ACCENT, 0.008); box_((0.38, 0.20, 0.52), (0, -0.24, 0.30), PAINT, 0.04)
    for s in (-1, 1):
        sh, hip = T(s * 0.235, 0, 0.44), T(s * 0.095, 0, -0.06)
        if seated: el, ha, kn, an = T(s * 0.30, 0.14, 0.20), T(s * 0.17, 0.40, 0.24), T(s * 0.13, 0.42, -0.02), T(s * 0.13, 0.52, -0.42)
        else: el, ha, kn, an = T(s * 0.36, 0.05, 0.17), T(s * 0.33, 0.22, -0.04), T(s * 0.13, 0.13, -0.38), T(s * 0.12, 0.02, -0.72)
        fold = lambda t, q: 0.005 * math.sin(t * 34) * math.exp(-((t - 1) / 0.35) ** 2)
        limb(S, sh, el, ha, lambda t: table([(0, .085), (.6, .068), (1, .066), (2, .050)], t)[0], CLOTH, lambda t: W, 16, 34, 0, 1.98, fold, True, True)
        limb(S, hip, kn, an, lambda t: table([(0, .105), (.6, .088), (1, .082), (2, .068)], t)[0], CLOTH, lambda t: W, 18, 36, 0, 1.98, fold, True, True)
        cuffs(sh, el, 0.078, ACCENT if s > 0 else DARK, (0.42,)); cuffs(el, ha, 0.056, ALLOY, (0.88,)); cuffs(kn, an, 0.075, DARK, (0.80,)); cuffs(hip, kn, 0.093, ACCENT, (0.45,))
        g = M.inverted() @ ha; egg((g.x, g.y + (0.03 if seated else 0.01), g.z - (0 if seated else 0.05)), (0.045, 0.06, 0.06), RUBBER, 12, 7)
        a = M.inverted() @ an; box_((0.115, 0.29, 0.10), (a.x, a.y + 0.055, a.z - 0.07), DARK, 0.035); box_((0.125, 0.30, 0.03), (a.x, a.y + 0.055, a.z - 0.125), RUBBER, 0.01)
        k = M.inverted() @ kn; egg((k.x, k.y + 0.05, k.z + 0.01), (0.062, 0.05, 0.075), DARK, 14, 7)
def _moved(bm, M): bmesh.ops.transform(bm, matrix=M, verts=bm.verts); return bm


# ------------------------------------------------------------------ the sprung body
def body():
    S, G = Suit(), Suit()
    # --- pressure shell: dark underneath, seen only in the gaps; the window cells are left open
    ss = sorted({0, .10, .45, .80, 1.15, 1.62, 2.0, 2.44, 2.85, 3.25, 3.36, 3.45, 3.62, 3.9, 4.2, 4.5, 4.62, 4.72, 4.85, 4.95, 5.03, 5.10, 5.15, 5.20}); qs = sorted({*range(0, 360, 10), 7, 47, 53, 87, 93, 127, 133, 173, 48, 132, -0 + 356, 184})
    cells = [(3.45, 4.62, 53, 87), (3.45, 4.62, 93, 127), (3.45, 4.62, 7, 47), (3.45, 4.62, 133, 173), (2.44, 3.25, 10, 47), (2.44, 3.25, 133, 170), (0.80, 1.15, 10, 47)]
    cells = cells[:6]
    open_ = lambda s, q: any(a < s < b and c < q < d for a, b, c, d in cells)
    for off, m in ((-0.004, DARK), (-0.05, INSIDE)):
        i0 = S.slot(m); base = len(S.v); keep = [s for s in ss if m is DARK or 0.1 <= s <= 5.10]
        for s in keep:
            for q in qs: S.v.append(skin(s, q, off)); S.w.append(W)
        n = len(qs)
        if not hasattr(S, "flat"): S.flat = set()
        for i in range(len(keep) - 1):
            for j in range(n):
                k = (j + 1) % n; q1 = qs[k] if k else 360
                if open_((keep[i] + keep[i + 1]) / 2, (qs[j] + q1) / 2): continue
                f = (base + i * n + j, base + (i + 1) * n + j, base + (i + 1) * n + k, base + i * n + k); f = f[::-1] if m is INSIDE else f
                S.flat.add(len(S.f)); S.f.append(f); S.m.append(i0); S.uv.append(tuple((S.v[x].y, S.v[x].z + S.v[x].x) for x in f))
        for i, back in ((0, True), (len(keep) - 1, False)):
            c = len(S.v); S.v.append(sum((S.v[base + i * n + j] for j in range(n)), V()) / n); S.w.append(W)
            for j in range(n):
                f = (c, base + i * n + j, base + i * n + (j + 1) % n); f = f if back != (m is INSIDE) else f[::-1]
                f = f if m is DARK else f; S.flat.add(len(S.f)); S.f.append(f if back else f); S.m.append(i0); S.uv.append(tuple((S.v[x].x, S.v[x].z) for x in f))
    # --- outer panels. Roof in three strips, sides in cells, belly plain foil
    for a, b in ((0.10, 1.00), (1.00, 2.40), (2.40, 3.40)):
        panel(S, a, b, 60, 120, PAINT, n=14, nv=14)
        for q0, q1 in ((33, 60), (120, 147)): panel(S, a, b, q0, q1, PAINT, n=14)
    def side(f):          # f turns a right-hand angle into this side's
        P = lambda a, b, q0, q1, m, **k: panel(S, a, b, *sorted((f(q0), f(q1))), m, **k)
        P(0.10, 0.62, -6, 33, PAINT); P(0.62, 1.62, 7, 33, PAINT); P(0.62, 1.62, -6, 7, ACCENT, h=0.018)
        P(1.62, 2.40, -6, 33, PAINT)
        P(0.10, 1.00, -34, -6, PAINT); P(1.00, 2.40, -34, -6, DARK, h=0.010); P(0.10, 2.40, -62, -34, FOIL, h=0.02, n=20, soft=0.02)
        window(S, G, 2.44, 3.25, *sorted((f(10), f(47))), DARK, rim=0.06)
        P(2.40, 3.34, -30, 9, PAINT, h=0.02); P(2.40, 3.34, 47, 60, PAINT) if False else None
        P(3.36, 4.62, -20, 7, ACCENT, h=0.016); P(3.36, 4.62, -44, -20, PAINT); P(2.40, 4.62, -66, -44, FOIL, h=0.02, n=20, soft=0.02); P(2.40, 3.34, -44, -30, DARK, h=0.01)
        window(S, G, 3.45, 4.62, *sorted((f(7), f(47))), DARK, rim=0.055); window(S, G, 3.45, 4.62, *sorted((f(53), f(87))), DARK, rim=0.05)
        P(3.36, 4.62, 47.4, 52.6, PAINT, h=0.026, n=16, nv=3, rnd=0)
        for a, b in ((-42, 0), (0, 45), (45, 89.6)): P(4.64, 5.03, a, b, PAINT if a else DARK, n=8)
        P(3.37, 3.44, 8, 89.6, DARK, h=0.02, n=3, nv=16, rnd=0)
    side(lambda q: q); side(lambda q: 180 - q)
    panel(S, 3.45, 4.62, 87.3, 92.7, PAINT, h=0.03, n=16, nv=3, rnd=0)
    # nose cap and its camera window
    plate(S, lambda u, v, k: V((lerp(-.62, .62, u), 2.625 + k - 0.05 * abs(2 * u - 1) ** 3, lerp(1.17, 1.37, v))), DARK, W, 0.03, 12, 6, 0.08, 0.1)
    # --- hatches on both sides
    def hatch(s):
        f = (lambda q: q) if s > 0 else (lambda q: 180 - q)
        for q in (-24, 4): p = skin(2.46, f(q), 0.03); rod(S, p - V((0, 0, .05)), p + V((0, 0, .05)), 0.016, STEEL)
        a, b = skin(3.22, f(-20), 0.025), skin(3.22, f(2), 0.025); out = V((s * 0.05, 0, 0)); pipe(S, [a, a + out, b + out, b], 0.010, ACCENT)
        a, b = skin(3.40, f(-14), 0.02), skin(3.40, f(34), 0.02); out = V((s * 0.06, 0, 0)); pipe(S, [a, a + out, a.lerp(b, .5) + out * 1.2, b + out, b], 0.012, ALLOY)      # grab rail
        a, b = skin(2.30, f(0), 0.02), skin(2.30, f(30), 0.02); pipe(S, [a, a + out, b + out, b], 0.012, ALLOY)
        for y0, y1, z in ((-1.72, -.55, 1.52),): a, b = V((s * 1.13, y0, z)), V((s * 1.13, y1, z)); pipe(S, [a, a + out, b + out, b], 0.011, ALLOY)
    mirror(hatch)
    # --- roof: radiator aft, solar cells forward, light bar, spine with cable tray
    for s in (-1, 1):
        for y0, y1 in ((-1.78, -1.10), (-1.05, -0.37)):
            tilt = Matrix.Rotation(s * math.radians(6), 3, "Y"); c = V((s * 0.45, (y0 + y1) / 2, 2.455))
            box(S, (0.70, y1 - y0, 0.022), c, RADIATOR, 0.008, None)
            for k in range(13): box(S, (0.66, 0.012, 0.026), c + V((0, (k - 6) * (y1 - y0 - .06) / 12, 0.020)), RADIATOR, 0.003, None, 1)
            for dx in (-.33, .33):
                for dy in (-.28, .28): rod(S, (c.x + dx, c.y + dy, 2.32), (c.x + dx, c.y + dy, 2.45), 0.012, STEEL, 8)
        c = V((s * 0.46, 0.34, 2.46)); box(S, (0.80, 1.16, 0.030), c, DARK, 0.008)
        for i in range(3):
            for j in range(4): box(S, (0.245, 0.268, 0.008), c + V(((i - 1) * 0.256, (j - 1.5) * 0.279, 0.017)), SOLAR, 0.003, None, 1)
        for dy in (-.5, .5): rod(S, (c.x, c.y + dy, 2.32), (c.x, c.y + dy, 2.45), 0.014, STEEL, 8)
        pipe(S, [(s * .84, -1.8, 2.33), (s * .845, -1.76, 2.41), (s * .85, -1.0, 2.43), (s * .85, .2, 2.44), (s * .84, .88, 2.41), (s * .84, .92, 2.33)], 0.014, ALLOY)      # roof rails
    box(S, (0.12, 2.5, 0.05), (0, -0.55, 2.40), DARK, 0.015)
    for k in range(6): box(S, (0.15, 0.03, 0.06), (0, -1.7 + k * 0.46, 2.40), STEEL, 0.006)
    box(S, (1.62, 0.13, 0.12), (0, 1.13, 2.47), DARK, 0.035, None, 3)
    for k in range(6): lamp(S, G, V((-.62 + k * .248, 1.226, 2.47)), V((0, 1, -0.06)), 0.050, 0.03)
    for s in (-1, 1): box(S, (0.05, .16, .12), (s * .72, 1.10, 2.39), STEEL, 0.01); box(S, (0.10, 0.05, 0.03), (s * 0.93, 1.02, 2.33), AMBER, 0.01)
    # mast post and dish post, blade antenna, GPS-like pucks
    lathe(S, [(.075, 0), (.08, .01), (.08, .03), (.05, .045), (.036, .06), (.034, .30), (.045, .305), (.045, .335)], (0, 0.86, 2.41), (0, 0, 1), ALLOY, W, 24)
    lathe(S, [(.06, 0), (.06, .03), (.03, .045), (.028, .16), (.04, .165), (.04, .19)], (.62, -1.95, 2.34), (0, 0, 1), ALLOY, W, 20)
    lathe(S, [(.07, 0), (.075, .015), (.06, .035), (.02, .042)], (-.30, -1.95, 2.35), (0, 0, 1), PAINT, W, 20)
    # --- aft bulkhead with two suitports
    plate(S, lambda u, v, k: V((lerp(-.93, .93, u), -2.10 - k, lerp(1.12, 2.24, v))), PAINT, W, 0.04, 14, 12, 0.04, 0.10)
    for s in (-1, 1):
        x, z = s * 0.46, 1.80
        def port(d, k, h): return [V((x + (0.27 - d) * math.copysign(abs(math.cos(q)) ** .55, math.cos(q)), -2.13 - k, z - .02 + (0.40 - d) * math.copysign(abs(math.sin(q)) ** .55, math.sin(q)))) for q in [2 * math.pi * i / 40 for i in range(40)]]
        rows = [port(0, 0, 0), port(0, .03, 0), port(.012, .042, 0), port(.035, .042, 0), port(.045, .03, 0), port(.045, .0, 0)]; S.grid(rows, [W] * 6, ACCENT)
        rows = [port(.045, -.01, 0), port(.05, .05, 0), port(.06, .075, 0), port(.075, .05, 0), port(.09, -.01, 0)]; S.grid(rows, [W] * 5, RUBBER)
        figure(S, Matrix.Translation((x, -2.45, 1.50)) @ Matrix.Rotation(math.pi, 4, "Z"), False)
        pipe(S, [(x + s * .30, -2.13, 1.36), (x + s * .34, -2.26, 1.40), (x + s * .27, -2.36, 1.62), (x + s * .15, -2.33, 1.80)], 0.013, ACCENT if s > 0 else RUBBER)
        box(S, (.10, .05, .15), (x + s * .36, -2.15, 1.34), DARK, .01); box(S, (.05, .01, .03), (x + s * .36, -2.18, 1.37), SCREEN, .003)
        pipe(S, [(s * .93, -2.12, 2.18), (s * .95, -2.40, 2.20), (s * .95, -2.62, 2.10), (s * .93, -2.66, 1.5), (s * .90, -2.68, .84)], 0.017, ALLOY)
        decal(S, "PORT1" if s < 0 else "PORT2", (x, -2.142, 2.225 - .02), (1, 0, 0), (0, 0, 1), .05)
    pipe(S, [(-.95, -2.62, 2.10), (0, -2.66, 2.12), (.95, -2.62, 2.10)], 0.015, ALLOY)
    box(S, (.10, .06, 1.0), (0, -2.14, 1.70), DARK, .015); box(S, (.05, .012, .5), (0, -2.176, 1.85), CABIN, .004)
    # awning over the suits keeps dust off their helmets
    plate(S, lambda u, v, k: V((lerp(-1.0, 1.0, u), lerp(-2.08, -2.72, v), 2.60 - .10 * v + k - .05 * (2 * u - 1) ** 2)), PAINT, W, 0.022, 14, 8, 0.05, 0.08)
    for s in (-1, 1): rod(S, (s * .8, -2.12, 2.30), (s * .8, -2.20, 2.56), .013, STEEL, 8); rod(S, (s * .93, -2.55, 2.16), (s * .88, -2.60, 2.50), .013, STEEL, 8)
    # --- rear porch
    box(S, (1.86, .80, .05), (0, -2.62, .74), DARK, .012)
    for k in range(9): box(S, (1.76, .022, .014), (0, -2.94 + k * .08, .770), STEEL, .004, None, 1)
    box(S, (1.90, .07, .15), (0, -3.05, .74), DARK, .02)
    for s in (-1, 1):
        box(S, (.34, .025, .05), (s * .68, -3.09, .765), TAIL, .008); box(S, (.09, .025, .05), (s * .44, -3.09, .765), AMBER, .008)
        for z in (.36, .53): box(S, (.34, .16, .025), (s * .42, -3.06, z), ALLOY, .008)
        for dx in (-.16, .16): rod(S, (s * .42 + dx, -3.06, .34), (s * .42 + dx, -3.04, .72), .012, ALLOY, 8)
        lathe(S, [(.03, 0), (.03, .03), (.022, .034), (.022, .02)], (s * .14, -3.08, .74), (0, -1, 0), STEEL, W, 16); G_lens(G, (s * .14, -3.105, .74), (0, -1, 0), .021)
    pipe(S, [(-.05, -3.08, .66), (-.05, -3.17, .66), (.05, -3.17, .66), (.05, -3.08, .66)], .016, ACCENT)
    # --- ladder frame, skid plate, foil tub, side pods
    for s in (-1, 1):
        box(S, (.10, 5.35, .17), (s * .44, -.10, .78), DARK, .014)
        for k in range(16): bolt(S, (s * .492, -2.6 + k * .33, .82), (s, 0, 0), .010, ALLOY, W)
        for y in (BASE / 2, -BASE / 2):
            box(S, (.13, .62, .11), (s * .52, y, .62), STEEL, .02); box(S, (.12, .52, .10), (s * .59, y, .88), STEEL, .02); box(S, (.13, .16, .14), (s * COIL_TOP[0], y, COIL_TOP[1] + .02), STEEL, .025)
            for dy in (-.26, .26): rod(S, (s * .50, y + dy * .92 - .05, LOW_IN[1]), (s * .50, y + dy * .92 + .05, LOW_IN[1]), .032, ALLOY)
    for y in (-2.45, -1.75, -.95, 0, .95, 1.75, 2.45): box(S, (.86, .10, .13), (0, y, .77), DARK, .014)
    box(S, (.98, 4.5, .025), (0, -.05, .585), ALLOY, .008); plate(S, lambda u, v, k: V((lerp(-.49, .49, u), 2.18 + .42 * v, .575 + .20 * v ** 1.6 - k)), ALLOY, W, .014, 8, 8, .06, .05)
    foil_box(S, V((0, -.2, .93)), (1.18, 4.3, .13), 3)
    for y in (-1.75, 1.75): box(S, (.50, .44, .16), (0, y, .69), STEEL, .03); lathe(S, [(.05, -.24), (.09, -.23), (.09, .23), (.05, .24)], (0, y, .72), (1, 0, 0), ALLOY, W, 20)
    for s in (-1, 1):
        box(S, (.46, .86, .36), (s * .86, .47, .76), PAINT, .03, None, 3); box(S, (.40, .80, .02), (s * .86, .47, .948), DARK, .006)
        plate(S, lambda u, v, k: V((s * (1.090 + k), lerp(.10, .84, u), lerp(.62, .90, v))), ACCENT if s > 0 else PAINT, W, .012, 10, 8, .08, .06)
        for y in (.22, .72): box(S, (.02, .05, .07), (s * 1.108, y, .885), STEEL, .006)
        screws(S, [(s * 1.102, y, z) for y in (.16, .47, .78) for z in (.655,)], (s, 0, 0), .009)
        if s < 0:
            foil_box(S, V((-.86, -.47, .76)), (.46, .86, .36), 5); [box(S, (.48, .03, .38), (-.86, y, .76), STEEL, .008) for y in (-.78, -.47, -.16)]
        else:
            for y in (-.73, -.47, -.21):
                bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=22, v_segments=14, radius=.135); bmesh.ops.translate(bm, vec=V((.93, y, .79)), verts=bm.verts); S.solid(bm, ALLOY if y != -.47 else FOIL, W)
                S.ring((.93, y, .79), (0, 0, 1), .138, .010, STEEL, W); lathe(S, [(.03, 0), (.03, .03), (.018, .035), (.018, .06)], (.93, y, .92), (0, 0, 1), STEEL, W, 12)
            box(S, (.42, .84, .05), (.88, -.47, .64), DARK, .012); pipe(S, [(1.09, -.88, .66), (1.10, -.86, .84), (1.10, -.47, .87), (1.10, -.08, .84), (1.09, -.06, .66)], .013, ALLOY)
            pipe(S, [(.93, -.73, .975), (.86, -.6, .99), (.93, -.47, .975), (.86, -.34, .99), (.93, -.21, .975), (.80, 0, .96), (.70, .1, .95)], .009, ALLOY)
        box(S, (.20, 1.78, .03), (s * 1.10, 0, .545), ALLOY, .008)                         # sill to step on
        for k in range(11): box(S, (.17, .03, .012), (s * 1.10, -.8 + k * .16, .564), STEEL, .003, None, 1)
        for y in (-.85, 0, .85): rod(S, (s * .50, y, .70), (s * 1.04, y, .55), .018, STEEL, 10)
        for k, y0 in enumerate((-1.2, 1.2)): pipe(S, [(s * .52, y0, .90), (s * .60, y0 * 1.12, .98), (s * .66, y0 * 1.3, 1.00), (s * .60, y0 * 1.5, .97)], .013, RUBBER)
    # --- front: work deck, headlights, winch, cameras, folded arm
    box(S, (1.30, .50, .045), (0, 2.78, .80), DARK, .012); box(S, (1.44, .09, .15), (0, 3.04, .80), DARK, .025, None, 3)
    for k in range(5): box(S, (1.2, .02, .012), (0, 2.62 + k * .075, .828), STEEL, .003, None, 1)
    pipe(S, [(-.70, 2.98, .82), (-.72, 3.05, .87), (-.66, 3.07, .915), (-.30, 3.09, .925), (.30, 3.09, .925), (.66, 3.07, .915), (.72, 3.05, .87), (.70, 2.98, .82)], .021, ALLOY, 12)
    for s in (-1, 1):
        box(S, (.40, .24, .19), (s * .60, 2.60, 1.00), DARK, .05, None, 3)
        for dx in (-.09, .09): lamp(S, G, V((s * .60 + dx, 2.775, 1.01)), V((0, 1, -.03)), .072, .05)
        box(S, (.36, .018, .018), (s * .60, 2.726, .918), LAMP, .005); box(S, (.05, .16, .03), (s * .815, 2.62, 1.0), AMBER, .008)
        lathe(S, [(.034, 0), (.034, .04), (.024, .044), (.024, .026)], (s * .13, 2.655, 1.27), (0, 1, 0), STEEL, W, 18); G_lens(G, (s * .13, 2.692, 1.27), (0, 1, 0), .023)
        pipe(S, [(s * .40, 3.08, .74), (s * .40, 3.15, .74), (s * .48, 3.15, .74), (s * .48, 3.08, .74)], .014, ACCENT)
        decal(S, "HAZARD", (s * .52, 3.087, .80), (-1, 0, 0), (0, 0, 1), .07)
    lathe(S, [(.055, -.12), (.055, -.105), (.035, -.10), (.035, .10), (.055, .105), (.055, .12)], (0, 2.86, .895), (1, 0, 0), STEEL, W, 20)
    arm(S, G)
    # --- cabin inside
    box(S, (1.52, 2.75, .04), (0, .78, 1.14), INSIDE, .01); box(S, (1.80, .05, .96), (0, -.62, 1.70), INSIDE, .02)
    box(S, (.66, .03, .92), (0, -.585, 1.68), DARK, .03); box(S, (.46, .02, .30), (0, -.565, 1.86), INSIDE, .03)
    for s in (-1, 1):
        for z in (1.36, 1.72, 2.04): box(S, (.34, .30, .30), (s * .70, -.42, z), INSIDE, .025); box(S, (.10, .015, .02), (s * .70, -.265, z), STEEL, .004)
        x = s * .43
        box(S, (.50, .48, .11), (x, .98, 1.36), SEAT, .04, None, 3); box(S, (.48, .12, .66), (x, .74, 1.70), SEAT, .04, Matrix.Rotation(math.radians(8), 3, "X"), 3) if False else S.solid(_moved(rbox((.48, .12, .64), (0, 0, 0), .045, 3), Matrix.Translation((x, .72, 1.68)) @ Matrix.Rotation(math.radians(10), 4, "X")), SEAT, W)
        box(S, (.26, .10, .15), (x, .655, 2.06), SEAT, .04, None, 3); box(S, (.30, .34, .18), (x, .98, 1.23), DARK, .02)
        for dx in (-.27, .27): box(S, (.05, .34, .04), (x + dx, .95, 1.52), DARK, .015)
        for dx in (-.10, .10): pipe(S, [(x + dx, .74, 2.0), (x + dx, .80, 1.80), (x + dx * .6, .86, 1.50)], .012, ACCENT)
        S.solid(_moved(rbox((.40, .03, .22), (0, 0, 0), .012, 2), Matrix.Translation((x, 1.86, 1.52)) @ Matrix.Rotation(math.radians(-24), 4, "X")), DARK, W)
        S.solid(_moved(rbox((.36, .008, .18), (0, -.017, 0), .004, 1), Matrix.Translation((x, 1.86, 1.52)) @ Matrix.Rotation(math.radians(-24), 4, "X")), SCREEN, W)
        box(S, (.02, 1.6, .02), (s * .55, .3, 2.285), CABIN, .004)
    box(S, (1.66, .46, .14), (0, 2.02, 1.38), DARK, .05, None, 3); box(S, (1.2, .24, .20), (0, 2.02, 1.25), INSIDE, .04)
    S.solid(_moved(rbox((.30, .03, .16), (0, 0, 0), .012, 2), Matrix.Translation((0, 1.82, 1.50)) @ Matrix.Rotation(math.radians(-28), 4, "X")), SCREEN, W)
    box(S, (.20, .70, .20), (0, 1.32, 1.26), DARK, .03); rod(S, (0, 1.36, 1.36), (0, 1.38, 1.48), .012, ALLOY); box(S, (.045, .045, .07), (0, 1.385, 1.50), RUBBER, .015)
    rod(S, (-.43, 1.80, 1.44), (-.43, 1.60, 1.52), .018, STEEL)       # the steering column; the yoke on its end is its own part
    box(S, (.62, .30, .05), (0, 1.02, 2.27), DARK, .015)
    for i in range(6): box(S, (.05, .05, .012), (-.2 + .08 * i, 1.02, 2.243), AMBER if i % 3 == 0 else SCREEN, .003)
    # --- printing
    for s in (-1, 1):
        r = (0, s, 0); on = on_side(s); D = lambda n, y, z, h: decal(S, n, (s * 1.1, y, z), r, (0, 0, 1), h, on)
        D("MR01", -1.03, 1.775, .205); D("MISSION", -1.05, 1.60, .055) if False else None; D("PATCH", -.17, 1.86, .26); D("RESCUE", .60, 1.43, .062); D("NOSTEP", 1.95, 1.40, .038); D("PRESS", .62, 1.29, .05)
        D("CREW", -1.03, 1.61, .046); D("LIFT", -1.80, 1.40, .06)
        for y in (-1.9, -.45): D("RIVETS", y, 1.985, .028)
    decal(S, "VOLT", (1.105, .47, .79), (0, 1, 0), (0, 0, 1), .10); decal(S, "VOLT", (-1.105, .47, .79), (0, -1, 0), (0, 0, 1), .10)
    decal(S, "MR01", (0, -3.088, .70) if False else (0, -2.735, 2.52), (1, 0, 0), (0, .2, 1), .07) if False else None
    return S, G


def yoke():
    """The driver's yoke. Origin where it meets the column, (-.43, 1.60, 1.52); it turns about the column's line."""
    S = Suit(); a = V((0, -.20, .08)).normalized()
    pipe(S, [(-.17, -.03, .08), (-.18, -.015, -.02), (-.10, -.005, -.06), (.10, -.005, -.06), (.18, -.015, -.02), (.17, -.03, .08)], .016, RUBBER)
    rod(S, a * -.012, a * .022, .034, DARK, 20)
    for s in (-1, 1): rod(S, a * .005 + V((s * .012, 0, -.01)), V((s * .055, -.005, -.058)), .009, STEEL, 10)
    return S


def lamp(S, G, at, axis, r, deep):
    """A reflector bowl with a hot core, a bezel and a clear lens over it."""
    a = axis.normalized(); hoop(S, [(r * 1.14, -deep), (r * 1.18, -.002), (r * 1.12, .010), (r * 1.0, .010), (r * .98, -.004), (r * 1.0, -deep)], at, a, STEEL, 24)
    hoop(S, [(r * .98, -.004), (r * .86, -deep * .35), (r * .60, -deep * .72), (r * .30, -deep * .9), (.004, -deep * .92), (.004, -deep * 1.02), (r * .99, -deep * 1.02)], at, a, ALLOY, 24)
    lathe(S, [(r * .30, -deep * .92), (r * .30, -deep * .6), (r * .18, -deep * .5), (.002, -deep * .48)], at, a, LAMP, W, 14); G_lens(G, at + a * .001, a, r * 1.0, .35)
def G_lens(G, at, axis, r, dome=0.25):
    F = frame_z(V(), V(axis)); quads(G, lambda u, v: V(at) + F @ V((r * v * math.cos(2 * math.pi * u), r * v * math.sin(2 * math.pi * u), r * dome * (1 - v * v))), 20, 4, LENS, (0, 0, 1, 1), True)

def foil_box(S, c, size, seed):
    """Crinkled insulation: a soft box whose faces are pulled in and out."""
    from mathutils import noise
    bm = rbox(size, (0, 0, 0), min(size) * .22, 3); bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > .15], cuts=5, use_grid_fill=True); bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    for v in bm.verts: v.co += v.co.normalized() * .010 * noise.noise(v.co * 9 + V((seed, 0, 0)))
    bmesh.ops.translate(bm, vec=c, verts=bm.verts); S.solid(bm, FOIL, W)

def arm(S, G):
    """The sampling arm, folded across the front deck: turntable, two links, a turret of three tools."""
    z = .84; a, b, c = V((-.42, 2.84, 1.0)), V((.40, 2.90, 1.0)), V((-.12, 2.99, .965))
    lathe(S, [(.085, 0), (.09, .012), (.09, .05), (.07, .06), (.07, .10)], (a.x, a.y, z - .01), (0, 0, 1), DARK, W, 24)
    for p, r, w in ((a, .062, .14), (b, .052, .17), (c, .042, .10)): lathe(S, [(r * .8, -w / 2), (r, -w / 2 + .01), (r, w / 2 - .01), (r * .8, w / 2)], p, (0, 1, 0), ALLOY, W, 22); lathe(S, [(r * .5, w / 2), (r * .5, w / 2 + .008), (.004, w / 2 + .010)], p, (0, 1, 0), ACCENT, W, 16)
    box(S, (.70, .055, .075), (a + b) / 2 + V((0, -.02, 0)), PAINT, .018, None, 3); d = (c - b); L = d.length
    S.solid(_moved(rbox((L - .06, .05, .06), (0, 0, 0), .015, 3), Matrix.Translation((b + c) / 2 + V((0, .015, 0))) @ Matrix.Rotation(math.atan2(d.y, d.x), 4, "Z")), PAINT, W)
    pipe(S, [a + V((.05, -.04, .06)), a + V((.25, -.03, .075)), b + V((-.12, -.03, .065)), b + V((.02, .02, .075)), b + V((-.10, .06, .055)), c + V((.10, .04, .05))], .008, RUBBER)
    t = c + V((-.13, 0, 0)); rod(S, c, t, .026, STEEL); lathe(S, [(.05, -.03), (.06, -.022), (.06, .022), (.05, .03)], t, (1, 0, 0), DARK, W, 20)
    for k, (m, r, h) in enumerate(((ALLOY, .024, .085), (ACCENT, .030, .055), (STEEL, .018, .10))):
        q = math.radians(60 + 120 * k); d = V((0, math.cos(q), math.sin(q))); lathe(S, [(r, 0), (r, h * .7), (r * .7, h * .75), (r * .7, h)], t + d * .055, d, m, W, 16)


# ------------------------------------------------------------------ parts that move, each drawn at its own pivot, for the right-hand side
def mast_head():
    S, G = Suit(), Suit()
    lathe(S, [(.045, 0), (.055, .008), (.055, .035), (.03, .045), (.03, .08)], (0, 0, 0), (0, 0, 1), ACCENT, W, 24); box(S, (.34, .13, .13), (0, 0, .145), PAINT, .03, None, 3); box(S, (.30, .02, .10), (0, .066, .145), DARK, .012)
    for x, r in ((-.115, .030), (.115, .030), (-.03, .017), (.035, .021)): lathe(S, [(r, 0), (r, .03), (r * .8, .034), (r * .8, .015), (.003, .012)], (x, .07, .145), (0, 1, 0), DARK, W, 20); G_lens(G, (x, .097, .145), (0, 1, 0), r * .8, .4)
    box(S, (.36, .16, .012), (0, .012, .217), PAINT, .004); lathe(S, [(.012, 0), (.012, .05), (.02, .055), (.02, .07)], (.13, -.02, .22), (0, 0, 1), DARK, W, 10)
    return S, G
def dish():
    S = Suit(); n = 36; prof = [(.004, .0), (.08, .012), (.16, .046), (.235, .10), (.243, .104), (.235, .112), (.16, .058), (.08, .024), (.004, .012)]; R_ = Matrix.Rotation(math.radians(-50), 4, "X")
    lathe(S, [(r, z + .06) for r, z in prof], (0, 0, .04), R_ @ V((0, 0, 1)), PAINT, W, n)
    ax = R_ @ V((0, 0, 1)); f = V((0, 0, .04)) + ax * .22; lathe(S, [(.02, 0), (.026, .01), (.018, .035)], f, ax, ALLOY, W, 14); lathe(S, [(.035, 0), (.04, .02), (.02, .055)], (0, 0, .04), ax, STEEL, W, 16)
    for k in range(3): q = 2.094 * k; F = frame_z(V(), ax); rod(S, V((0, 0, .04)) + F @ V((.19 * math.cos(q), .19 * math.sin(q), .135)), f, .005, ALLOY, 6)
    lathe(S, [(.03, 0), (.035, .01), (.03, .05)], (0, 0, 0), (0, 0, 1), DARK, W, 16)
    return S
def whip():
    S = Suit(); lathe(S, [(.022, 0), (.024, .01), (.024, .05), (.012, .07)], (0, 0, 0), (0, 0, 1), DARK, W, 12); lathe(S, [(.0065, .06), (.0045, .45), (.003, .86), (.007, .862), (.007, .88), (.003, .885)], (0, 0, 0), (0, 0, 1), RUBBER, W, 7)
    for k in range(9): S.ring((0, 0, .075 + k * .008), (0, 0, 1), .010, .0025, ALLOY, W) if k % 2 == 0 else None
    return S

def wishbone(length, spread, thick, mount):
    """An A arm: two legs from the chassis pivots (y +-spread) to one ball joint at x = length."""
    S = Suit()
    for s in (-1, 1):
        a, b = V((0, s * spread, 0)), V((length - .05, s * .035, 0)); d = b - a; L = d.length; F = Matrix.Translation(a) @ Matrix.Rotation(math.atan2(d.y, d.x), 4, "Z")
        rings = []
        for k in range(9):
            t = k / 8; w, h = thick * lerp(.62, .5, t), thick * lerp(.95, .7, t)
            rings.append([F @ V((t * L, w * math.copysign(abs(math.cos(q)) ** .5, math.cos(q)), h * math.copysign(abs(math.sin(q)) ** .5, math.sin(q)))) for q in [2 * math.pi * (i + .5) / 16 for i in range(16)]])
        S.grid(rings, [W] * 9, ALLOY, True, True)
        rod(S, (0, s * spread - .045, 0), (0, s * spread + .045, 0), thick * 1.15, STEEL); rod(S, (0, s * spread - .052, 0), (0, s * spread + .052, 0), thick * .5, ALLOY)
    if mount: k = COIL_ON_ARM * length; box(S, (.075, spread * 2 * (1 - COIL_ON_ARM) + .05, .035), (k, 0, .0), ALLOY, .012); [box(S, (.05, .016, .075), (k, s * .042, .035), STEEL, .008) for s in (-1, 1)]; rod(S, (k, -.055, .045), (k, .055, .045), .013, ALLOY)
    else: box(S, (.05, spread * 1.05, .022), (length * .45, 0, 0), ALLOY, .008)
    lathe(S, [(.030, -.035), (.038, -.02), (.038, .02), (.030, .035)], (length, 0, 0), (0, 0, 1), STEEL, W, 18); S.ring((length, 0, .036), (0, 0, 1), .022, .010, RUBBER, W); box(S, (.09, .075, .036), (length - .05, 0, 0), ALLOY, .012)
    return S
def damper():       # the lower half: stands on the arm, points up z
    S = Suit(); lathe(S, [(.022, -.02), (.026, .0), (.026, .02), (.034, .035), (.034, .30), (.030, .31), (.018, .312)], (0, 0, 0), (0, 0, 1), DARK, W, 20); lathe(S, [(.034, .075), (.066, .078), (.066, .092), (.036, .10)], (0, 0, 0), (0, 0, 1), ALLOY, W, 24)
    rod(S, (.055, 0, .13), (.055, 0, .28), .017, ACCENT); return S
def piston():       # the upper half: hangs from the top mount, points down z
    S = Suit(); rod(S, (0, 0, 0), (0, 0, -.36), .013, ALLOY, 14); lathe(S, [(.022, .02), (.030, .0), (.066, -.022), (.066, -.036), (.024, -.044)], (0, 0, 0), (0, 0, 1), ALLOY, W, 24)
    lathe(S, [(.026, -.05), (.030, -.06), (.022, -.075), (.028, -.09), (.018, -.105)], (0, 0, 0), (0, 0, 1), RUBBER, W, 16); return S
def spring():       # one metre-free unit: turns from z 0 to 1, squeezed by the game; the wire keeps its thickness sideways
    S = Suit(); turns, n = 6.2, 150; rings = []; L = .34
    for i in range(n + 1):
        t = i / n; q = 2 * math.pi * turns * t; ease = min(1, t * 8, (1 - t) * 8); c = V((.054 * math.cos(q), .054 * math.sin(q), t * L)); out = V((math.cos(q), math.sin(q), 0)); rings.append([c + out * (.0085 * math.cos(p)) + V((0, 0, .0085 * math.sin(p))) for p in [2 * math.pi * k / 8 for k in range(8)]])
    S.grid(rings, [W] * len(rings), ACCENT, True, True); return S
def tie():
    S = Suit(); L = (V((TIE_OUT[0], 0, R + TIE_OUT[1])) - V((TIE_IN[0], 0, TIE_IN[2] if False else TIE_IN[1]))).length; rod(S, (0, 0, 0), (L, 0, 0), .014, ALLOY, 12)
    for x in (0, L): lathe(S, [(.018, -.022), (.024, -.012), (.024, .012), (.018, .022)], (x, 0, 0), (0, 0, 1), STEEL, W, 14)
    box(S, (.12, .03, .03), (L * .5, 0, 0), STEEL, .008); return S, L

def knuckle():
    """What steers but does not spin: hub motor, brake, ball-joint lugs and the mudguard. Origin at the wheel's centre."""
    S = Suit(); x = -TRACK / 2
    lathe(S, [(.06, -.30), (.13, -.295), (.155, -.28), (.155, -.10), (.14, -.085), (.05, -.08)], (0, 0, 0), (1, 0, 0), DARK, W, 36)
    for k in range(18): q = 2 * math.pi * k / 18; S.solid(_moved(rbox((.15, .010, .028), (-.19, 0, .162), .003, 1), Matrix.Rotation(q, 4, "X")), DARK, W)
    lathe(S, [(.075, -.325), (.08, -.32), (.08, -.295), (.03, -.294)], (0, 0, 0), (1, 0, 0), ALLOY, W, 28); lathe(S, [(.19, -.065), (.195, -.06), (.195, -.05), (.19, -.045)], (0, 0, 0), (1, 0, 0), STEEL, W, 48)
    for (ox, oz) in (LOW_OUT, UP_OUT): px = ox + x; z = oz; box(S, (.07, .09, .07), (px + .012, 0, z * .92), STEEL, .018); rod(S, (px, 0, z - .045), (px, 0, z + .045), .016, ALLOY, 10); box(S, (.055, .08, abs(z) * .55), (px + .03, 0, z * .62), STEEL, .015)
    a, b = V((-.27, .08, 0)), V((TIE_OUT[0] + x, TIE_OUT[2], TIE_OUT[1])); rod(S, a, b, .020, STEEL)
    pipe(S, [(-.30, -.06, .05), (-.40, -.12, .10), (-.52, -.14, .22), (-.62, -.10, .28)], .013, ACCENT); pipe(S, [(-.30, -.08, .02), (-.40, -.16, .06), (-.54, -.18, .19), (-.62, -.14, .27)], .010, RUBBER)
    rf = R + .075
    def guard(u, v, k): q = math.radians(lerp(-62, 62, u)); xx = lerp(-.265, .275, v); r = rf - .035 * abs(2 * v - 1) ** 4 + k; return V((xx, r * math.sin(q), r * math.cos(q)))
    plate(S, guard, PAINT, W, .014, 26, 10, .04, .05); plate(S, lambda u, v, k: guard(u, v, 0) * (1) - V((0, 0, 0)) - V((0, math.sin(math.radians(lerp(-60, 60, u))), math.cos(math.radians(lerp(-60, 60, u))))) * (.009 + k), DARK, W, .010, 24, 6, .03, .05)
    plate(S, lambda u, v, k: guard(lerp(.40, .60, u), lerp(.12, .88, v), .013 + k), ACCENT, W, .006, 8, 8, .08, .06)
    for s in (-1, 1):
        q = math.radians(s * 50); pipe(S, [(-.27, s * .05, .13), (-.315, s * .22, .30), (-.30, (rf - .02) * math.sin(q), (rf - .02) * math.cos(q)), (-.10, rf * math.sin(q) * .985, rf * math.cos(q) * .985)], .013, STEEL)
        plate(S, lambda u, v, k: V((lerp(-.25, .26, u), s * (rf * math.sin(math.radians(60)) + .015 * v + k), rf * math.cos(math.radians(60)) - .16 * v)), RUBBER, W, .006, 8, 6, .05, .06)      # mud flap
        screws(S, [guard(.5 + s * .42, v, .014) for v in (.15, .85)], (0, math.sin(q), math.cos(q)), .008)
    return S

CROWN = [(-.250, .395), (-.262, .440), (-.262, .490), (-.248, .535), (-.222, .568), (-.180, .589), (-.120, .600), (-.060, .605), (0, .606)]; CROWN = CROWN + [(-x, r) for x, r in CROWN[-2::-1]]
def crown(v):
    v = max(0, min(len(CROWN) - 1.0001, v)); i = int(v); return V((lerp(CROWN[i][0], CROWN[i + 1][0], v - i), lerp(CROWN[i][1], CROWN[i + 1][1], v - i), 0))
def wheel():
    S = Suit(); n = 96; length = [0]
    for a, b in zip(CROWN, CROWN[1:]): length.append(length[-1] + math.dist(a, b))
    S.flat = set(); s0 = S.slot(MESH); base = len(S.v); m = len(CROWN); round_ = 2 * math.pi * R
    for i in range(n + 1):
        q = 2 * math.pi * i / n
        for x, r in CROWN: S.v.append(V((x, r * math.sin(q), r * math.cos(q)))); S.w.append(W)
    for i in range(n):
        for j in range(m - 1): q = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)][::-1]; S.flat.add(len(S.f)); S.f.append(tuple(base + a * m + b for a, b in q)); S.m.append(s0); S.uv.append(tuple((a / n * round_, length[b]) for a, b in q))
    # inside the mesh: a stiff inner hoop and its ribs, so the tyre does not look empty
    hoop(S, [(.47, -.17), (.485, -.165), (.49, -.10), (.49, .10), (.485, .165), (.47, .17), (.46, .10), (.46, -.10)], (0, 0, 0), (1, 0, 0), STEEL, 64)
    for k in range(32): S.solid(_moved(rbox((.30, .014, .055), (0, 0, .52), .004, 1), Matrix.Rotation(2 * math.pi * (k + .5) / 32, 4, "X")), STEEL, W)
    # grousers: curved, swept bars that wrap onto the shoulders, riveted through the mesh
    bars = 30
    for k in range(bars):
        for s in (-1, 1):
            q0 = 2 * math.pi * (k + (.5 if s > 0 else 0)) / bars; rings = []
            for i in range(15):
                t = i / 14; v = 8 + s * lerp(-.5, 6.35, t); p = crown(v); e = .05; T_ = (crown(v + e) - crown(v - e)).normalized() * 1.0; nx = V((-T_.y, T_.x, 0)); nx = -nx if nx.y < 0 and abs(nx.y) > abs(nx.x) else nx
                nx = nx if nx.dot(p) > 0 else -nx; hi = .026 * min(1, .45 + t * 5, (1 - t) * 5 + .35); wd = lerp(.017, .013, t); q = q0 + (.20 * t ** 1.4 - .05) ; ring = []
                for c, h in ((-1, -.006), (-.95, hi * .7), (-.55, hi), (.55, hi), (.95, hi * .7), (1, -.006)): b = p + nx * h; a_ = q + c * wd / R; ring.append(V((b.x, b.y * math.sin(a_), b.y * math.cos(a_))))
                rings.append(ring)
            S.grid(rings, [W] * 15, TREAD, True, True)
    # rim: bead rings, a barrel, ten curved flexure spokes, a turned hub cap
    for s in (-1, 1):
        hoop(S, [(.375, s * .205), (.372, s * .25), (.385, s * .268), (.415, s * .268), (.425, s * .255), (.42, s * .235), (.40, s * .205)], (0, 0, 0), (1, 0, 0), ALLOY, 72)
        for k in range(24): q = 2 * math.pi * k / 24; bolt(S, (s * .268, .400 * math.sin(q), .400 * math.cos(q)), (s, 0, 0), .009, STEEL, W)
    hoop(S, [(.378, -.21), (.385, -.20), (.385, .20), (.378, .21), (.368, .20), (.368, -.20)], (0, 0, 0), (1, 0, 0), DARK, 64)
    for k in range(10):
        q0 = 2 * math.pi * k / 10
        for s in (-1, 1):
            rings = []
            for i in range(12):
                t = i / 11; r = lerp(.115, .374, t); q = q0 + s * .23 * math.sin(math.pi * t * .5) ** 1.2; xx = lerp(.150, .205, t ** 1.5) - .03 * math.sin(math.pi * t); w, h = lerp(.017, .012, t), .026; c = V((xx, r * math.sin(q), r * math.cos(q))); tan = V((0, math.cos(q), -math.sin(q)))
                rings.append([c + tan * (w * a) + V((h * b, 0, 0)) for a, b in ((-1, -.8), (-.7, -1), (.7, -1), (1, -.8), (1, .8), (.7, 1), (-.7, 1), (-1, .8))])
            S.grid(rings, [W] * 12, ALLOY, True, True)
    lathe(S, [(.02, -.04), (.13, -.038), (.135, -.02), (.135, .17), (.125, .185), (.10, .19), (.098, .205), (.085, .215), (.055, .218), (.052, .235), (.035, .243), (.004, .245)], (0, 0, 0), (1, 0, 0), ALLOY, W, 56)
    hoop(S, [(.132, .125), (.142, .128), (.142, .150), (.132, .153)], (0, 0, 0), (1, 0, 0), ACCENT, 56)
    for k in range(8): q = 2 * math.pi * k / 8; bolt(S, (.189, .112 * math.sin(q), .112 * math.cos(q)), (1, 0, 0), .010, STEEL, W)
    return S


def make():
    N["wipe"](); materials(); parts = []
    def add(name, S, **k): o = finish(S, name, **k); parts.append(o); return o
    S, G = body(); b = add("Body", S, reach=.8); add("Glass", G, rays=1)
    parts.append(simpler(b, "Body_1", .05, .30)); parts.append(simpler(b, "Body_2", .16, .06))
    S, G = mast_head(); add("Mast", S, reach=.3); add("MastGlass", G, rays=1)
    add("Yoke", yoke(), reach=.15); add("Dish", dish(), reach=.3); add("Whip", whip(), reach=.2, rays=8)
    L1 = math.hypot(LOW_OUT[0] - LOW_IN[0], R + LOW_OUT[1] - LOW_IN[1]); L2 = math.hypot(UP_OUT[0] - UP_IN[0], R + UP_OUT[1] - UP_IN[1])
    add("LowerArm", wishbone(L1, .24, .030, True), reach=.3); add("UpperArm", wishbone(L2, .20, .022, False), reach=.3); add("Damper", damper(), reach=.2); add("Piston", piston(), reach=.2); add("Spring", spring(), reach=.1, rays=12)
    T_, L3 = tie(); add("TieRod", T_, reach=.2)
    w = add("Knuckle", knuckle(), reach=.4); parts.append(simpler(w, "Knuckle_1", .06, .25))
    w = add("Wheel", wheel(), reach=.35); parts.append(simpler(w, "Wheel_1", .05, .28)); parts.append(simpler(w, "Wheel_2", .30, .10))
    S = Suit(); quads(S, lambda u, v: V((.236, lerp(.120, .376, v) * math.sin(-2 * math.pi * u), lerp(.120, .376, v) * math.cos(2 * math.pi * u))), 48, 1, BLUR, (0, 0, 1, 1)); add("WheelBlur", S, rays=1)      # the spokes run together at speed
    S = Suit(); figure(S, Matrix.Translation((-.43, .92, 1.50)) @ Matrix.Rotation(math.radians(6), 4, "X"), True); add("Driver", S, reach=.4)
    print("LENGTHS lower %.4f upper %.4f tie %.4f" % (L1, L2, L3))
    return parts

def export(parts):
    os.makedirs(OUT, exist_ok=True); bpy.ops.object.select_all(action="DESELECT")
    for o in parts: o.select_set(True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "Rover.fbx"), use_selection=True, object_types={"MESH"}, apply_scale_options="FBX_SCALE_UNITS", axis_forward="-Z", axis_up="Y", mesh_smooth_type="FACE", use_tspace=False, bake_anim=False)

def assemble(parts):
    """Puts every part where the game would, for a preview."""
    P = {o.name: o for o in parts}
    def put(name, M): o = bpy.data.objects.new("x", P[name].data); bpy.context.scene.collection.objects.link(o); o.matrix_world = M
    def aim(a, b): d = (b - a).normalized(); y = V((0, 1, 0)); z = d.cross(y).normalized(); return Matrix.Translation(a) @ Matrix((d, z.cross(d), z)).transposed().to_4x4()
    for s in (-1, 1):
        for y in (-BASE / 2, BASE / 2):
            M = Matrix.Translation((0, y, 0)) @ (Matrix.Rotation(math.pi, 4, "Z") if s < 0 else Matrix()); c = V((TRACK / 2, 0, R)); K = Matrix.Translation(c) @ (Matrix.Rotation(math.radians(-18 * s), 4, "Z") if y > 0 and False else Matrix())
            put("Wheel", M @ K); put("Knuckle", M @ K)
            a, b = V((LOW_IN[0], 0, LOW_IN[1])), V((LOW_OUT[0], 0, R + LOW_OUT[1])); put("LowerArm", M @ aim(a, b)); foot = a.lerp(b, COIL_ON_ARM) + V((0, 0, .045))
            put("UpperArm", M @ aim(V((UP_IN[0], 0, UP_IN[1])), V((UP_OUT[0], 0, R + UP_OUT[1])))); top = V((COIL_TOP[0], 0, COIL_TOP[1])); F = frame_z(V(), top - foot); put("Damper", M @ Matrix.Translation(foot) @ F); put("Piston", M @ Matrix.Translation(top) @ F)
            put("Spring", M @ Matrix.Translation(foot) @ F @ Matrix.Translation((0, 0, .09)) @ Matrix.Diagonal((1, 1, ((top - foot).length - .125) / .34, 1))); put("TieRod", M @ aim(V((TIE_IN[0], TIE_IN[2], TIE_IN[1])), V((TIE_OUT[0], TIE_OUT[2], R + TIE_OUT[1]))))
    put("Mast", Matrix.Translation((0, .86, 2.745))); put("MastGlass", Matrix.Translation((0, .86, 2.745))); put("Dish", Matrix.Translation((.62, -1.95, 2.53))); put("Yoke", Matrix.Translation((-.43, 1.60, 1.52))); put("Whip", Matrix.Translation((-.72, -1.98, 2.33)))
    for n in list(P):
        if n not in ("Body", "Glass", "Driver"): P[n].hide_render = True

def preview(parts, folder, only=None):
    assemble(parts); sc = bpy.context.scene; sc.render.engine = "BLENDER_EEVEE"; sc.eevee.taa_render_samples = 12; w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; b = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); b.inputs[0].default_value = (.42, .34, .30, 1); b.inputs[1].default_value = .7
    img = bpy.data.images.load(os.path.join(OUT, "rover_decals.png")); nt = DECAL.node_tree; t = nt.nodes.new("ShaderNodeTexImage"); t.image = img; bs = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"); nt.links.new(t.outputs[0], bs.inputs["Base Color"]); nt.links.new(t.outputs[1], bs.inputs["Alpha"])
    for m, a in ((GLASS, .35), (LENS, .25)): next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Alpha"].default_value = a; m.surface_render_method = "BLENDED"
    for rot, e, c in (((52, 0, 40), 3.6, (1, .86, .72)), ((60, 0, -140), 1.2, (.8, .85, 1))): d = bpy.data.lights.new("s", "SUN"); d.energy = e; d.color = c; d.angle = .03; o = bpy.data.objects.new("s", d); sc.collection.objects.link(o); o.rotation_euler = [math.radians(x) for x in rot]
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=40); g = N["obj"]("ground", bm, mat("Ground", "8A4A30", .95)); cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam; os.makedirs(folder, exist_ok=True)
    views = {"a_front": ((4.6, 6.2, 2.3), (0, .1, 1.25), 42), "b_side": ((9.5, 0, 1.7), (0, 0, 1.35), 50), "c_rear": ((-4.4, -6.4, 2.6), (0, -.2, 1.3), 42), "d_wheel": ((2.9, 3.1, 1.05), (1.2, 1.7, .75), 40), "e_cabin": ((2.0, 4.3, 2.4), (0, 1.5, 1.7), 45), "f_ports": ((.9, -5.6, 1.9), (0, -2.3, 1.55), 45), "g_top": ((2.5, 1.5, 6.0), (0, -.2, 2.2), 45), "h_under": ((1.0, 4.6, .55), (.8, 1.7, .75), 45), "i_nose": ((-1.4, 5.0, 1.5), (0, 2.6, 1.0), 50)}
    for n, (p, t, lens) in views.items():
        if only and n[0] not in only: continue
        cam.location = p; cam.rotation_euler = (V(t) - V(p)).to_track_quat("-Z", "Y").to_euler(); cam.data.lens = lens; sc.render.resolution_x, sc.render.resolution_y = 960, 600; sc.render.filepath = os.path.join(folder, n + ".png"); bpy.ops.render.render(write_still=True)

if __name__ == "__main__":
    parts = make(); args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--no-export" not in args: export(parts)
    if args and not args[0].startswith("--"): preview(parts, args[0], args[1] if len(args) > 1 and not args[1].startswith("--") else None)
