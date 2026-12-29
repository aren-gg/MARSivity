"""
The three crops (lettuce, tomato, watermelon), the picked crops held in the hand, and the soil of a plot.

How they are made
  Phyllotaxis   leaves leave the stem one golden angle (137.5 degrees) apart, as in real plants.
  Leaf blades   real geometry, not cards: a midrib curve that droops, a cupped cross-section, and a margin that is
                ruffled (lettuce), toothed (tomato) or deeply lobed (watermelon). Tomato leaves are compound.
  Vertex data   colour = the surface colour (linear). UV0 = across and along the leaf, from which Mars/Plant draws the
                veins. UV1 = baked ambient occlusion, and how freely that point moves in the air.
  Normals       leaned towards "outward from the plant" (normal transfer), so a crown shades as one soft shape.

Each crop has three stage children (Bud, Unripe, Ripe) that the game switches between. Origin: the soil surface.
Materials are named "Leaf #...", "Fruit #..." or "Rind #..."; the game makes Mars/Plant materials from them.
Used by garden_assets.py.
"""
import bpy, bmesh, math, random
from mathutils import Vector, Matrix, noise
from mathutils.bvhtree import BVHTree

GOLDEN = math.radians(137.508)


def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return Vector([x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c])


def mix(a, b, t): return a + (b - a) * max(0.0, min(1.0, t))
def step(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)


class Grown:
    """A mesh being grown: points with colour, leaf coordinates and looseness, in three material slots."""
    SLOTS = ("Leaf #5FA341", "Fruit #E0362A", "Rind #2E6B2A")

    def __init__(self, seed):
        self.v, self.c, self.uv, self.flex, self.f, self.m = [], [], [], [], [], []
        self.rnd = random.Random(seed)

    def grid(self, rows, slot=0, wrap=False):
        """rows: lists of (position, colour, uv, flex); joined into quads."""
        base = len(self.v); n = len(rows[0])
        for row in rows:
            for p, c, uv, fl in row: self.v.append(Vector(p)); self.c.append(c); self.uv.append(uv); self.flex.append(fl)
        for j in range(len(rows) - 1):
            for i in range(n if wrap else n - 1):
                a, b = base + j * n + i, base + j * n + (i + 1) % n
                self.f.append((a, b, b + n, a + n)); self.m.append(slot)

    def tube(self, pts, r0, r1, c0, c1, flex0=0.0, flex1=0.0, sides=7, slot=0):
        rows = []; up = Vector((0.3, 0.2, 1)).normalized(); k = len(pts) - 1
        for j, p in enumerate(pts):
            d = (pts[min(k, j + 1)] - pts[max(0, j - 1)]).normalized(); a = d.cross(up)
            if a.length < 0.1: a = d.cross(Vector((1, 0, 0)))
            a.normalize(); b = d.cross(a); t = j / k; r = r0 + (r1 - r0) * t; row = []
            for i in range(sides):
                q = 2 * math.pi * i / sides; row.append((p + (a * math.cos(q) + b * math.sin(q)) * r, mix(c0, c1, t), (0.5, -1), flex0 + (flex1 - flex0) * t))
            rows.append(row)
        self.grid(rows, slot, wrap=True)

    def blade(self, at, yaw, pitch, length, width, outline, colour, droop=0.8, cup=0.25, ruffle=0.0, waves=5, roll=0.0, n=12, m=6, flex=1.0, flex0=0.0):
        """A leaf from `at`, leaving at yaw and pitch, its midrib bending down by `droop` radians along its length.
        outline(t) gives the half width (0..1) along it, colour(t, s) the colour; s runs -1..1 across."""
        rows = []; p = Vector(at); phase = self.rnd.uniform(0, 6.3); out = Vector((math.cos(yaw), math.sin(yaw), 0)); side0 = Vector((-math.sin(yaw), math.cos(yaw), 0))
        for j in range(n + 1):
            t = j / n; e = pitch - droop * t ** 1.4
            ahead = out * math.cos(e) + Vector((0, 0, math.sin(e))); normal = side0.cross(ahead) * -1
            r = Matrix.Rotation(roll * t, 3, ahead); side = r @ side0; normal = r @ normal
            if normal.dot(side.cross(ahead)) < 0: normal = -normal
            half = width * 0.5 * outline(t); row = []
            for i in range(m + 1):
                s = i / m * 2 - 1; edge = abs(s)
                lift = cup * half * edge ** 1.7 + ruffle * edge ** 2.2 * step(0.08, 0.5, t) * math.sin(t * waves * 6.283 + phase + (1.7 if s > 0 else 0)) * (0.7 + 0.5 * math.sin(t * waves * 2.9 + phase * 2 + s))
                row.append((p + side * (s * half) + normal * lift, colour(t, s), (i / m, t), flex0 + flex * t * t * (0.6 + 0.4 * edge)))
            rows.append(row)
            if j < n: p = p + ahead * (length / n)
        self.grid(rows)
        return p

    def fruit(self, centre, radius, c_top, c_low, squash=0.86, ribs=5, rib=0.045, tilt=(0, 0), seg=20, rings=12, flex=0.0):
        rows = []; turn = Matrix.Rotation(tilt[0], 3, "X") @ Matrix.Rotation(tilt[1], 3, "Y")
        for j in range(rings + 1):
            a = math.pi * j / rings; top = max(0.0, math.cos(a)); row = []
            for i in range(seg):
                q = 2 * math.pi * i / seg; r = radius * (1 + rib * math.cos(q * ribs) * top * math.sin(a) * 2)
                z = math.cos(a) * squash * radius - 0.30 * radius * math.exp(-(math.sin(a) / 0.28) ** 2) * (top > 0.2)
                row.append((Vector(centre) + turn @ Vector((math.cos(q) * math.sin(a) * r, math.sin(q) * math.sin(a) * r, z)), mix(c_low, c_top, step(0.25, 1.0, top)), (i / seg, j / rings), flex))
            rows.append(row)
        self.grid(rows[::-1], 1, wrap=True)
        return turn

    def bake(self, name, parent, centre_height=0.2, outward=0.35, ground=True, rays=26):
        me = bpy.data.meshes.new(name); me.from_pydata([v[:] for v in self.v], [], self.f)
        used = sorted(set(self.m))
        for s in used:
            mt = bpy.data.materials.get(self.SLOTS[s]) or bpy.data.materials.new(self.SLOTS[s]); me.materials.append(mt)
        for p, s in zip(me.polygons, self.m): p.material_index = used.index(s); p.use_smooth = True
        me.update(); tree = BVHTree.FromPolygons([v[:] for v in self.v], self.f); rnd = random.Random(3)
        dirs = [Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized() for _ in range(rays)]
        open_, normals = [], []; normal = [v.normal.copy() for v in me.vertices]; slot_of = {}
        for p, s in zip(self.f, self.m):
            for i in p: slot_of[i] = s
        for i, v in enumerate(self.v):
            hit = 0.0; leaf = slot_of.get(i, 0) == 0
            for d in dirs:
                if not leaf and d.dot(normal[i]) < 0: d = -d       # a leaf is lit from both sides
                d = Vector((d.x, d.y, abs(d.z) * 0.9 + 0.1 * d.z)) if leaf else d
                h = tree.ray_cast(v + d * 0.006, d, 0.35)
                if h[0] is not None: hit += 1 - 0.6 * h[3] / 0.35
                elif ground and d.z < 0 and v.z / -d.z < 0.35: hit += 0.7
            open_.append(max(0.06, 1 - hit / rays) ** 0.9)
            out = (v - Vector((0, 0, centre_height * 0.4))); n = normal[i]
            if leaf and out.length > 1e-4:
                out.normalize(); n = (n * (1 - outward) + out * outward * max(-1.0, min(1.0, n.dot(out) * 2.5))).normalized()     # no sudden flip where a leaf is edge-on
            normals.append(n)
        a = me.uv_layers.new(name="UVMap"); b = me.uv_layers.new(name="Shade"); col = me.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="CORNER")
        for l in me.loops:
            i = l.vertex_index; a.data[l.index].uv = self.uv[i]; b.data[l.index].uv = (open_[i], min(1.0, self.flex[i])); col.data[l.index].color = (*[max(0.0, min(1.0, x)) for x in self.c[i]], 1)
        # A tube's seam wraps its u coordinate back to 0: give the last strip its own end.
        for p in me.polygons:
            us = [a.data[k].uv.x for k in p.loop_indices]
            if self.m[p.index] > 0 and max(us) - min(us) > 0.5:
                for k in p.loop_indices:
                    if a.data[k].uv.x < 0.5: a.data[k].uv.x += 1
        me.normals_split_custom_set_from_vertices([n[:] for n in normals])
        o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.parent = parent
        return o


def group(name, parent=None):
    o = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(o); o.parent = parent
    return o


# ------------------------------------------------------------------ lettuce ('Outredgeous' red romaine, NASA's first space salad, crossed with a green leaf)
RIB, HEART, GREEN, DEEP, BRONZE = lin("E4EDC0"), lin("C3DE7E"), lin("7DB843"), lin("4C8F30"), lin("7A2430")


def head(g, count, size, base=(0, 0, 0), red=1.0, tight=1.0):
    outline = lambda t: (0.20 + 0.95 * step(0.0, 0.62, t)) * max(0.0, 1 - t ** 7) ** 0.5
    for i in range(count):
        k = i / max(1, count - 1)                 # 0 the oldest leaf, outside; 1 the youngest, in the heart
        j = g.rnd.uniform(-1, 1); yaw = i * GOLDEN + j * 0.12
        pitch = 0.42 + 1.02 * k ** 0.8 * tight + j * 0.05; ln = size * (1.0 - 0.52 * k ** 1.2) * (1 + 0.07 * j)
        body = mix(mix(DEEP, GREEN, k * 1.6), HEART, step(0.45, 1.0, k)); blush = red * (1 - step(0.35, 0.85, k)) * g.rnd.uniform(0.65, 1.0)

        def colour(t, s, body=body, blush=blush):
            c = mix(RIB, body, step(0.05, 0.55, t) * 0.75 + 0.25 * step(0.0, 0.5, abs(s)))
            return mix(c, BRONZE, blush * step(0.72, 1.12, t ** 2 * 0.72 + abs(s) ** 3 * 0.48 * step(0.2, 0.7, t)))
        r = 0.012 + 0.012 * (1 - k)
        g.blade(Vector(base) + Vector((math.cos(yaw) * r, math.sin(yaw) * r, 0.006 + 0.03 * k * size / 0.26)), yaw, pitch, ln, ln * 0.96, outline, colour,
                droop=0.75 * (1 - k) - 0.55 * k * tight, cup=0.32 + 0.25 * k, ruffle=ln * 0.062 * (1 - 0.45 * k), waves=2.2 + g.rnd.random() * 0.8, roll=j * 0.18, n=22, m=12, flex=0.5 * (1 - k))


def lettuce():
    root = group("Lettuce")
    g = Grown(1); head(g, 6, 0.10, red=0.2); g.bake("Bud", root, 0.05)
    g = Grown(2); head(g, 14, 0.19, red=0.7); g.bake("Unripe", root, 0.1)
    g = Grown(3); head(g, 30, 0.285, red=1.0); g.bake("Ripe", root, 0.15)
    return root


# ------------------------------------------------------------------ tomato (a dwarf vine tied to a cane)
T_LEAF, T_PALE, T_STEM, T_HAIR = lin("2F6B2A"), lin("6B9B3F"), lin("5F8A3C"), lin("86A85A")
RIPE, TURNING, GREENF, GREENTOP = lin("C9140B"), lin("E0671C"), lin("8DB352"), lin("5E8F3A")
SUNNY = lin("F4C81E")


def tooth(t):     # a pointed leaflet with a toothed, slightly lobed edge
    return (math.sin(math.pi * min(1, t ** 0.72)) ** 0.8) * (1 + 0.17 * (1 - 2 * abs((t * 4.5) % 1 - 0.5)) - 0.08) + 0.015


def compound(g, at, yaw, pitch, length, pairs=3, flex0=0.1, young=0.0):
    """A pinnate tomato leaf: a drooping stalk with pairs of leaflets, tiny ones between, and one at the tip."""
    out = Vector((math.cos(yaw), math.sin(yaw), 0)); side = Vector((-math.sin(yaw), math.cos(yaw), 0)); pts = [Vector(at)]; angs = []
    n = 8
    for j in range(n):
        e = pitch - 1.15 * ((j + 1) / n) ** 1.3; angs.append(e); pts.append(pts[-1] + (out * math.cos(e) + Vector((0, 0, math.sin(e)))) * (length * 0.72 / n))
    g.tube(pts, length * 0.016 + 0.0012, 0.0012, T_STEM, T_HAIR, flex0, flex0 + 0.35, sides=5)
    colour = lambda t, s: mix(mix(T_LEAF, T_PALE, young + 0.25 * g_r), T_PALE, 0.35 * (1 - step(0, 0.4, t)))
    def leaflet(t, turn, size):
        global g_r; g_r = g.rnd.random()
        k = min(n - 1, int(t * n)); p = pts[k].lerp(pts[k + 1], t * n - k); fl = flex0 + 0.35 * t
        g.blade(p, yaw + turn + g.rnd.uniform(-0.12, 0.12), angs[k] * 0.55 + g.rnd.uniform(-0.12, 0.12), size, size * 0.62, tooth, colour, droop=0.95, cup=-0.18, ruffle=size * 0.035, waves=3, roll=g.rnd.uniform(-0.3, 0.3), n=9, m=4, flex=0.45, flex0=fl)
    for k in range(pairs):
        t = 0.34 + 0.56 * k / max(1, pairs - 1) * (0.92); size = length * (0.36 + 0.05 * k)
        for s in (-1, 1):
            leaflet(t + s * 0.02, s * 1.15, size)
            if k < pairs - 1: leaflet(t + 0.13, s * 1.3, size * 0.32)
    leaflet(0.985, 0.0, length * 0.48)
g_r = 0.0


def calyx(g, at, turn, r, flex):
    at = at + turn @ Vector((0, 0, r * 0.20))      # out of the dimple, over the shoulder
    for i in range(5):
        a = i * 2 * math.pi / 5
        d = turn @ Vector((math.cos(a), math.sin(a), 0.0)); yaw = math.atan2(d.y, d.x)
        g.blade(at, yaw, 0.40 + d.z, r * 1.0, r * 0.34, lambda t: math.sin(math.pi * min(1, t * 0.85 + 0.12)), lambda t, s: mix(T_STEM, T_LEAF, t), droop=1.25, cup=0.2, n=6, m=2, flex=0.05, flex0=flex)


def truss(g, at, yaw, colours, r):
    """A truss: fruit hanging in two ranks from an arching stalk, ripening from the stem outwards."""
    out = Vector((math.cos(yaw), math.sin(yaw), 0)); side = Vector((-out.y, out.x, 0)); pts = [Vector(at)]; n = 7; L = 0.035 + 0.027 * len(colours)
    for j in range(n):
        e = 0.35 - 1.75 * ((j + 1) / n); pts.append(pts[-1] + (out * math.cos(e) + Vector((0, 0, math.sin(e)))) * (L / n))
    g.tube(pts, 0.0035, 0.002, T_STEM, T_HAIR, 0.1, 0.25, sides=6)
    for i, c in enumerate(colours):
        t = 0.32 + 0.66 * i / max(1, len(colours) - 1); k = min(n - 1, int(t * n)); p = pts[k].lerp(pts[k + 1], t * n - k); s = 1 if i % 2 else -1
        size = r * g.rnd.uniform(0.9, 1.08) * (1 - 0.10 * i / len(colours)); end = p + side * s * size * 0.80 + out * size * 0.35 + Vector((0, 0, -0.012))
        tilt = (s * 0.35 * -out.x + g.rnd.uniform(-.1, .1), s * 0.35 * out.y + g.rnd.uniform(-.1, .1)); top, low = c
        turn = Matrix.Rotation(tilt[0], 3, "X") @ Matrix.Rotation(tilt[1], 3, "Y"); centre = end - turn @ Vector((0, 0, size * 0.62))
        g.tube([p, p.lerp(end, 0.5) + Vector((0, 0, 0.007)), end], 0.0022, 0.0026, T_STEM, T_STEM, 0.2, 0.22, sides=5)
        g.fruit(centre, size, top, low, tilt=tilt, flex=0.22); calyx(g, end + turn @ Vector((0, 0, 0.001)), turn, size, 0.22)


def tomato_vine(g, height, nodes, trusses, leaf, flowers=0):
    stem = []; N = 16
    for j in range(N + 1):
        t = j / N; stem.append(Vector((math.sin(t * 9) * 0.010 + 0.004 * math.sin(t * 23), math.cos(t * 7) * 0.009 - 0.009, t * height)))
    at = lambda z: stem[min(N - 1, int(z / height * N))].lerp(stem[min(N, int(z / height * N) + 1)], z / height * N % 1)
    g.tube(stem, 0.0105, 0.004, T_STEM, T_HAIR, 0, 0.12, sides=9)
    cane = lin("B58E5A")
    if height > 0.4:
        g.tube([Vector((0.026, 0.012, z)) for z in (0, 0.3, 0.6, height + 0.09)], 0.0055, 0.0045, cane, mix(cane, lin("8A6A40"), 0.6), 0, 0, sides=7)
        for z in (0.22, 0.45, 0.68):     # soft ties
            if z < height:
                a, b = at(z), Vector((0.026, 0.012, z)); c = (a + b) / 2; g.tube([c + Vector((math.cos(q) * 0.024, math.sin(q) * 0.017, 0)) for q in [k * 6.2832 / 10 for k in range(11)]], 0.0016, 0.0016, lin("3C6FA8"), lin("3C6FA8"), sides=4)
    for i in range(nodes):
        k = i / (nodes - 1); z = height * (0.13 + 0.83 * k); yaw = i * GOLDEN; size = leaf * (0.72 + 0.6 * math.sin(math.pi * min(1, 0.18 + k * 0.80))) * (1 - 0.30 * k)
        compound(g, at(z), yaw, 0.55 + 0.45 * k, size, 3 if size > 0.13 else 2, flex0=0.05 + 0.1 * k, young=0.55 * k ** 2)
    for i, (z, yaw, colours, r) in enumerate(trusses): truss(g, at(z), yaw, colours, r)
    for i in range(flowers):
        p = at(height * (0.80 + 0.05 * i)); a = 1.0 + i * 2.0; tip = p + Vector((math.cos(a) * 0.055, math.sin(a) * 0.055, 0.018)); g.tube([p, p.lerp(tip, 0.6) + Vector((0, 0, 0.01)), tip], 0.0018, 0.0014, T_STEM, T_HAIR, 0.1, 0.25, sides=4)
        for q in range(6): g.blade(tip, a + q * 6.283 / 6, 0.1, 0.017, 0.007, lambda t: math.sin(math.pi * min(1, t * 0.85 + 0.12)), lambda t, s: SUNNY, droop=0.9, n=3, m=2, flex=0.05, flex0=0.25)


def tomato():
    root = group("Tomato")
    g = Grown(11); tomato_vine(g, 0.12, 4, [], 0.085)
    for a in (0.4, 0.4 + math.pi): g.blade((0, 0, 0.045), a, 0.35, 0.042, 0.016, lambda t: math.sin(math.pi * min(1, t * 0.9 + 0.08)) ** 0.7, lambda t, s: T_PALE, droop=0.5, n=5, m=4, flex=0.2)
    g.bake("Bud", root, 0.09)
    green = (GREENTOP, GREENF)
    g = Grown(12); tomato_vine(g, 0.74, 12, [(0.27, 0.9, [green] * 4, 0.024), (0.43, 3.5, [green] * 4, 0.021), (0.57, 5.6, [green] * 3, 0.016)], 0.23, flowers=3); g.bake("Unripe", root, 0.45)
    ripe, turn, half = (lin("B8180C"), RIPE), (TURNING, RIPE), (GREENTOP, TURNING)
    g = Grown(13); tomato_vine(g, 0.86, 15, [(0.27, 0.9, [ripe] * 5, 0.036), (0.45, 3.5, [ripe, ripe, ripe, turn, turn], 0.035), (0.62, 5.6, [ripe, ripe, turn, half], 0.031), (0.75, 2.2, [turn, half, green], 0.025)], 0.245); g.bake("Ripe", root, 0.5)
    return root


# ------------------------------------------------------------------ watermelon (a vine trailing on the soil)
W_LEAF, W_PALE, W_STEM = lin("3F7A3C"), lin("8FB37C"), lin("7FA35A")


def lobes(t):     # three rounded lobes each side with deep bays between them
    return step(0, 0.05, t) * (0.26 + 0.86 * abs(math.sin(math.pi * (t * 2.9 + 0.12))) ** 0.75 * (1 - 0.50 * t)) * max(0.0, 1 - t ** 9) ** 0.5


def melon_leaf(g, at, yaw, rise, size):
    tip = Vector(at) + Vector((math.cos(yaw) * rise * 0.5, math.sin(yaw) * rise * 0.5, rise)); g.tube([Vector(at), Vector(at).lerp(tip, 0.55) + Vector((0, 0, rise * 0.12)), tip], 0.0035, 0.0025, W_STEM, W_PALE, 0, 0.25, sides=5)
    tint = g.rnd.uniform(0, 0.35)
    g.blade(tip, yaw, 0.35, size, size * 0.95, lobes, lambda t, s: mix(mix(W_LEAF, W_PALE, tint * 0.5), W_PALE, 0.65 * (1 - step(0.0, 0.10, abs(s))) + 0.25 * (1 - step(0, 0.3, t))), droop=0.85, cup=0.12, ruffle=size * 0.05, waves=2.9, roll=g.rnd.uniform(-.25, .25), n=24, m=6, flex=0.4, flex0=0.25)


def vine(g, yaw, length, leaves, leaf, curl=0.8):
    pts = [Vector((0, 0, 0.012))]; a = yaw
    for j in range(14):
        a += curl * 0.12 * math.sin(j * 0.9 + yaw) + curl * 0.05; pts.append(pts[-1] + Vector((math.cos(a), math.sin(a), 0)) * (length / 14)); pts[-1].z = 0.012 + 0.010 * abs(math.sin(j * 1.3))
    g.tube(pts, 0.0058, 0.003, W_STEM, W_PALE, sides=7)
    for i in range(leaves):
        t = (i + 0.6) / leaves; k = int(t * 13); s = 1 if i % 2 else -1; melon_leaf(g, pts[k], yaw + s * 1.05 + curl * 0.6 * t, 0.10 * (1 - 0.45 * t) + g.rnd.uniform(0, 0.02), leaf * (1 - 0.35 * t))
    # A tendril, coiled like a spring, near the tip.
    b = pts[11]; d = Vector((math.cos(a + 0.9), math.sin(a + 0.9), 0.5)).normalized(); u = d.cross(Vector((0, 0, 1))).normalized(); w = d.cross(u)
    g.tube([b + d * (0.012 + 0.055 * k / 22) + (u * math.cos(k * 0.95) + w * math.sin(k * 0.95)) * 0.006 * min(1, k / 5) for k in range(23)], 0.0013, 0.0008, W_PALE, W_PALE, 0.1, 0.3, sides=4)


def melon(g, centre, size, yaw, young=0.0, seg=36, rings=24):
    """The rind's stripes are drawn by the shader from UV0 (round, along); colour carries the pale patch it lay on."""
    turn = Matrix.Rotation(yaw, 3, "Z"); rows = []; patch = lin("E3D592")
    for j in range(rings + 1):
        a = math.pi * j / rings; row = []
        for i in range(seg):
            q = 2 * math.pi * i / seg; d = Vector((-math.cos(a), math.sin(a) * math.cos(q), math.sin(a) * math.sin(q))); bump = 1 + 0.012 * math.cos(q * 10) * math.sin(a)
            c = mix(Vector((1, 1, 1)), patch * 1.6, 0.85 * step(0.62, 0.95, -d.z)); row.append((Vector(centre) + turn @ Vector((d.x * size[0], d.y * size[1] * bump, d.z * size[2] * bump)), c, (i / seg, j / rings), 0))
        rows.append(row)
    g.grid(rows, 2, wrap=True)
    end = Vector(centre) + turn @ Vector((size[0] * 0.985, 0, 0)); d = turn @ Vector((1, 0, 0)); g.tube([end - d * 0.004, end + d * 0.022 + Vector((0, 0, 0.008)), end + d * 0.040 + Vector((0, 0, 0.024)), end + d * 0.040 + turn @ Vector((0, 0.022, 0.030))], 0.0058, 0.0035, W_STEM, lin("8B8A4A"), sides=7)


def watermelon():
    root = group("Watermelon")
    g = Grown(21); g.tube([Vector((0, 0, 0)), Vector((0.002, 0, 0.03)), Vector((0, 0.002, 0.05))], 0.004, 0.0032, W_PALE, W_STEM, sides=6)
    for a in (0.2, 0.2 + math.pi): g.blade((0, 0, 0.048), a, 0.45, 0.052, 0.034, lambda t: math.sin(math.pi * min(1, t * 0.92 + 0.05)) ** 0.6, lambda t, s: mix(W_LEAF, W_PALE, 0.35), droop=0.6, n=7, m=4, flex=0.25)
    melon_leaf(g, (0, 0, 0.045), 1.7, 0.045, 0.075); melon_leaf(g, (0, 0, 0.045), 4.6, 0.03, 0.05); g.bake("Bud", root, 0.06)
    g = Grown(22)
    for yaw, ln, n in ((0.4, 0.36, 5), (2.5, 0.34, 5), (4.5, 0.30, 4)): vine(g, yaw, ln, n, 0.155)
    melon(g, (0.02, -0.17, 0.062), (0.082, 0.062, 0.060), 0.5, seg=28, rings=18)
    for a in (1.2, 3.3):          # flowers: five yellow petals each
        c = Vector((math.cos(a) * 0.2, math.sin(a) * 0.2, 0.075)); g.tube([Vector((c.x, c.y, 0.012)), c], 0.002, 0.002, W_STEM, W_PALE, sides=4)
        for q in range(5): g.blade(c, a + q * 6.283 / 5, 0.55, 0.024, 0.019, lambda t: math.sin(math.pi * min(1, t * 0.8 + 0.15)), lambda t, s: SUNNY, droop=0.7, n=4, m=2, flex=0.1, flex0=0.1)
    g.bake("Unripe", root, 0.1)
    g = Grown(23)
    for yaw, ln, n in ((0.6, 0.40, 6), (2.3, 0.40, 6), (3.9, 0.36, 5), (5.4, 0.30, 4)): vine(g, yaw, ln, n, 0.17)
    melon(g, (0.03, -0.13, 0.150), (0.225, 0.160, 0.152), 0.25); g.bake("Ripe", root, 0.12)
    return root


def crop_items():
    """The picked crops, held in the hand (origin at their middle)."""
    out = {}
    root = group("LettuceItem"); g = Grown(31); head(g, 26, 0.165, base=(0, 0, -0.06), tight=1.12); g.bake("Lettuce", root, 0.0, ground=False); out["LettuceItem"] = root
    root = group("TomatoItem"); g = Grown(32); t = g.fruit((0, 0, 0), 0.046, lin("B8180C"), RIPE, seg=32, rings=20); calyx(g, Vector((0, 0, 0.026)), Matrix.Identity(3), 0.044, 0); g.tube([Vector((0, 0, 0.026)), Vector((0.002, 0, 0.040)), Vector((0.006, 0, 0.050))], 0.0028, 0.0032, T_STEM, T_HAIR, sides=6); g.bake("Tomato", root, 0.0, ground=False); out["TomatoItem"] = root
    root = group("WatermelonItem"); g = Grown(33); melon(g, (0, 0, 0), (0.15, 0.105, 0.100), 0, seg=44, rings=28); g.bake("Melon", root, 0.0, ground=False); out["WatermelonItem"] = root
    return out


def shade(me, open_):
    """Baked light for Mars/Surface: u is how open to the light each point is, v (worn edges) stays 0."""
    uv = me.uv_layers.new(name="UVMap")
    for l in me.loops: uv.data[l.index].uv = (open_(me.vertices[l.vertex_index].co), 0)


def soil():
    """One plot of growing mix, 0.82 x 1.22 m: raked into low ridges, crumbly, with clay pebbles and a drip line."""
    root = group("PlotSoil"); bm = bmesh.new(); nx, ny = 30, 44; W, D = 0.82, 1.22; vs = []
    for j in range(ny + 1):
        for i in range(nx + 1):
            x, y = (i / nx - 0.5) * W, (j / ny - 0.5) * D; p = Vector((x, y, 0)); edge = min(W / 2 - abs(x), D / 2 - abs(y))
            z = 0.010 * math.sin(x * 52) * step(0, 0.08, edge) + 0.016 * noise.noise(p * 9) + 0.011 * noise.noise(p * 31) + 0.012 * max(0, noise.noise(p * 63 + Vector((5, 1, 0)))) + 0.022 * math.exp(-(p.length / 0.13) ** 2) + 0.004
            vs.append(bm.verts.new((x, y, mix(-0.012, z, step(-0.01, 0.05, edge)))))
    for j in range(ny):
        for i in range(nx): bm.faces.new((vs[j * (nx + 1) + i], vs[j * (nx + 1) + i + 1], vs[(j + 1) * (nx + 1) + i + 1], vs[(j + 1) * (nx + 1) + i]))
    me = bpy.data.meshes.new("Soil"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("Soil", me); bpy.context.scene.collection.objects.link(o); o.parent = root
    me.materials.append(bpy.data.materials.get("Soil #4A3226") or bpy.data.materials.new("Soil #4A3226"))
    shade(me, lambda p: 0.35 + 0.65 * step(0, 0.07, min(W / 2 - abs(p.x), D / 2 - abs(p.y))))
    for p in me.polygons: p.use_smooth = True
    rnd = random.Random(8); bm = bmesh.new()
    for _ in range(22):
        x, y = rnd.uniform(-0.38, 0.38), rnd.uniform(-0.57, 0.57); r = rnd.uniform(0.004, 0.010)
        got = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r)["verts"]; m = Matrix.Diagonal((rnd.uniform(.8, 1.2), rnd.uniform(.8, 1.2), rnd.uniform(.6, .9)))
        for v in got: v.co = m @ v.co + Vector((x, y, 0.010 * math.sin(x * 52) + 0.016 * noise.noise(Vector((x, y, 0)) * 9) + 0.010))
    me = bpy.data.meshes.new("Pebbles"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("Pebbles", me); bpy.context.scene.collection.objects.link(o); o.parent = root; me.materials.append(bpy.data.materials.get("Clay #8A6A57") or bpy.data.materials.new("Clay #8A6A57"))
    shade(me, lambda p: 1.0)
    for p in me.polygons: p.use_smooth = True
    return root
