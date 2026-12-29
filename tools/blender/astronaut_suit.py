"""
Astronaut v7. The shape is in astronaut_model.py; this file holds the skeleton, the mesh builder and the motion.
Everything is one skinned mesh, so straps, plates and hoses can never drift off the suit.

The motion capture (CMU, see astronaut_mocap.py; its output is kept in source/Astronaut_Mocap_v1.fbx)
is re-baked here: each planted foot is pinned to a footprint that slides back at one constant speed,
heel first, then flat, then off the toe. The game reads that speed (stride.txt) to match the ground.

    blender -b --factory-startup -P astronaut_suit.py [-- preview_dir]      everything
    blender -b --factory-startup -P astronaut_suit.py -- --clips            the motion only
    blender -b --factory-startup -P astronaut_suit.py -- --arms             the first-person arms only
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix, Quaternion

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "../../My project/Assets/Resources/Astronaut")
N = {"__name__": "nasa"}
exec(open(os.path.join(HERE, "astronaut_nasa.py")).read(), N)     # helmet, materials and small helpers
mat, rbox, torus, frame_z, NECK = N["mat"], N["rbox"], N["torus"], N["frame_z"], N["NECK"]
V = Vector
CY = -0.049                                    # the plane the spine and hips lie in


def smooth(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)

def lerp(a, b, t): return a + (b - a) * t

def table(rows, x):
    """Smooth interpolation through rows of (x, value, value...)."""
    if x <= rows[0][0]: return rows[0][1:]
    for a, b in zip(rows, rows[1:]):
        if x <= b[0]:
            t = (x - a[0]) / (b[0] - a[0]); t = t * t * (3 - 2 * t)
            return tuple(lerp(p, q, t) for p, q in zip(a[1:], b[1:]))
    return rows[-1][1:]


# ------------------------------------------------------------------ skeleton
def joints():
    J = {"pelvis": V((0, CY, 0.97)), "spine_01": V((0, CY, 1.07)), "spine_02": V((0, CY, 1.19)), "spine_03": V((0, CY, 1.32)),
         "neck_01": NECK.copy(), "Head": NECK + V((0, 0, 0.07))}
    T = {"Head": NECK + V((0, 0, 0.3))}
    par = {"spine_01": "pelvis", "spine_02": "spine_01", "spine_03": "spine_02", "neck_01": "spine_03", "Head": "neck_01"}
    nxt = {"pelvis": "spine_01", "spine_01": "spine_02", "spine_02": "spine_03", "spine_03": "neck_01", "neck_01": "Head"}
    for s, L in ((1, "_l"), (-1, "_r")):
        J.update({"clavicle" + L: V((s * 0.05, CY, 1.42)), "upperarm" + L: V((s * 0.285, -0.055, 1.405)), "lowerarm" + L: V((s * 0.525, -0.066, 1.385)),
                  "hand" + L: V((s * 0.745, -0.076, 1.365)), "thigh" + L: V((s * 0.126, CY, 0.885)), "calf" + L: V((s * 0.138, CY - 0.012, 0.50)),
                  "foot" + L: V((s * 0.146, CY + 0.006, 0.125)), "ball" + L: V((s * 0.152, CY - 0.150, 0.035))})
        T["hand" + L] = V((s * 0.83, -0.08, 1.36)); T["ball" + L] = V((s * 0.152, CY - 0.235, 0.035))
        par.update({"clavicle" + L: "spine_03", "upperarm" + L: "clavicle" + L, "lowerarm" + L: "upperarm" + L, "hand" + L: "lowerarm" + L,
                    "thigh" + L: "pelvis", "calf" + L: "thigh" + L, "foot" + L: "calf" + L, "ball" + L: "foot" + L})
        nxt.update({"clavicle" + L: "upperarm" + L, "upperarm" + L: "lowerarm" + L, "lowerarm" + L: "hand" + L,
                    "thigh" + L: "calf" + L, "calf" + L: "foot" + L, "foot" + L: "ball" + L})
        wrist = J["hand" + L]
        for k in range(4):     # digit a..d = index..little; e = thumb
            root = wrist + V((s * (0.098 - (0.006 if k in (0, 3) else 0)), -0.036 + k * 0.024, -0.006)); ln = (0.043, 0.047, 0.044, 0.036)[k]
            a, b = "digit_%s1%s" % ("abcd"[k], L), "digit_%s2%s" % ("abcd"[k], L)
            J[a], J[b], T[b] = root, root + V((s * ln, 0, -0.002)), root + V((s * ln * 1.9, 0, -0.006))
            par[a], par[b], nxt[a] = "hand" + L, a, b
        root = wrist + V((s * 0.034, -0.040, -0.012)); d = V((s * 0.62, -0.72, -0.12)).normalized()
        a, b = "digit_e1" + L, "digit_e2" + L
        J[a], J[b], T[b] = root, root + d * 0.045, root + d * 0.085
        par[a], par[b], nxt[a] = "hand" + L, a, b
    return J, T, par, nxt


def armature():
    J, T, par, nxt = joints()
    ad = bpy.data.armatures.new("Armature"); o = bpy.data.objects.new("Armature", ad); bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o; o.select_set(True); bpy.ops.object.mode_set(mode="EDIT")
    for n in J:
        e = ad.edit_bones.new(n); e.head = J[n]; e.tail = T.get(n) or J[nxt[n]]
    for n, p in par.items(): ad.edit_bones[n].parent = ad.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    return o, J


# ------------------------------------------------------------------ one mesh, many parts
import random
from mathutils.bvhtree import BVHTree

def ridge(x): return 1 - abs(math.sin(math.pi * x))

def folds(seed, joint, spread, deep, shallow):
    """Cloth folds on a sleeve: long, slightly slanting creases, deep and close where the joint bends."""
    r_ = random.Random(seed); p = [r_.uniform(0, 6.28) for _ in range(6)]
    def f(t, q):
        near = math.exp(-((t - joint) / spread) ** 2)
        a = (0.5 + 0.5 * math.cos(2 * math.pi * (t * 6.5 + 0.40 * math.sin(q + p[0]) + 0.22 * math.sin(2 * q + p[1])))) ** 1.25
        b = (0.5 + 0.5 * math.cos(2 * math.pi * (t * 3.1 + 0.8 * math.sin(q + p[2]) + 0.3 * math.sin(3 * q + p[3])))) ** 2
        c = math.sin(q * 2 + t * 5 + p[4]) * math.sin(t * 8 + p[5])
        return near * deep * (a - 0.45) * (0.75 + 0.25 * math.cos(q + p[1])) + shallow * ((b - 0.3) + 0.6 * c) * (1 - 0.5 * near)
    return f

class Suit:
    def __init__(self): self.v, self.w, self.f, self.m, self.mats, self.uv = [], [], [], [], [], []
    def slot(self, m):
        if m not in self.mats: self.mats.append(m)
        return self.mats.index(m)
    def grid(self, rings, weights, m, cap0=False, cap1=False, flip=False):
        """Rings of points (all the same count) skinned with one weight dict per ring or per point."""
        pick = m if callable(m) else None; s, base, n = 0 if pick else self.slot(m), len(self.v), len(rings[0])      # m may choose by row and column
        for r, w in zip(rings, weights):
            for i, p in enumerate(r): self.v.append(p); self.w.append(w[i] if isinstance(w, list) else w)
        # u runs round, v along, both in metres, so cloth keeps its scale everywhere
        around = sum((V(rings[j][i]) - V(rings[j][i - 1])).length for j in range(len(rings)) for i in range(n)) / len(rings)
        mid = [sum((V(p) for p in r), V()) / n for r in rings]; along = [0.0]
        for j in range(1, len(rings)): along.append(along[-1] + max((mid[j] - mid[j - 1]).length, (V(rings[j][0]) - V(rings[j - 1][0])).length))
        def face(q, t):
            self.f.append(q[::-1] if flip else q); self.m.append(s); self.uv.append(t[::-1] if flip else t)
        for j in range(len(rings) - 1):
            for i in range(n):
                if pick: s = self.slot(pick(j, i))
                k = (i + 1) % n; a, b = i / n * around, (i + 1) / n * around
                face((base + j * n + i, base + j * n + k, base + (j + 1) * n + k, base + (j + 1) * n + i), ((a, along[j]), (b, along[j]), (b, along[j + 1]), (a, along[j + 1])))
        for cap, j in ((cap0, 0), (cap1, len(rings) - 1)):
            if cap:
                c = mid[j]; self.v.append(c); w = weights[j]; self.w.append(w[0] if isinstance(w, list) else w); ci = len(self.v) - 1
                for i in range(n):
                    k = (i + 1) % n; q = (ci, base + j * n + k, base + j * n + i); t = ((0, 0), (0.02, 0.05), (0, 0.05)); face(q if j == 0 else q[::-1], t if j == 0 else t[::-1])
    def solid(self, bm, m, w):
        s, base = self.slot(m), len(self.v)
        bm.verts.index_update()
        for v in bm.verts: self.v.append(v.co.copy()); self.w.append(w(v.co) if callable(w) else w)
        bm.normal_update()
        for f in bm.faces:
            self.f.append(tuple(base + v.index for v in f.verts)); self.m.append(s)
            k = max(range(3), key=lambda a: abs(f.normal[a])); a, b = [(1, 2), (0, 2), (0, 1)][k]
            self.uv.append(tuple((v.co[a], v.co[b]) for v in f.verts))
        bm.free()
    def ring(self, c, axis, R, r, m, w, squash=1.0):
        bm = torus(R, r, 28, 6); bmesh.ops.transform(bm, matrix=Matrix.Translation(V(c)) @ frame_z(V((0, 0, 0)), V(axis)), verts=bm.verts)
        self.solid(bm, m, w)
    def shade(self, me):
        """Vertex colour: r how open to the sky (ambient occlusion), g how sharp an outer edge (wear),
        b where dust sticks (boots, knees, seat, gloves), a 1."""
        bvh = BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
        rnd = random.Random(4); dirs = []
        while len(dirs) < 28:
            d = V((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized(); dirs.append(d)
        near = [V() for _ in me.vertices]; cnt = [0] * len(me.vertices)
        for e in me.edges:
            a, b = e.vertices; d = (me.vertices[b].co - me.vertices[a].co).normalized(); near[a] += d; near[b] -= d; cnt[a] += 1; cnt[b] += 1
        col = me.color_attributes.new("Col", "BYTE_COLOR", "POINT") if False else me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="POINT")
        out = []
        for i, v in enumerate(me.vertices):
            n = v.normal; o = v.co + n * 0.004; hit = tot = 0.0
            for d in dirs:
                k = d.dot(n)
                if k < 0: d = -d; k = -k
                h = bvh.ray_cast(o, d, 0.35); tot += k
                if h[0] is not None: hit += k * (1 - h[3] / 0.35) ** 0.6
            ao = 0.25 + 0.75 * max(0.0, 1 - hit / max(tot, 1e-5))
            edge = max(0.0, min(1.0, -near[i].dot(n) / max(1, cnt[i]) * 3.2))
            z, x, y = v.co.z, abs(v.co.x), v.co.y
            dirt = max(math.exp(-max(0, z - 0.06) / 0.14), 0.75 * math.exp(-((z - 0.47) / 0.11) ** 2) * smooth(-0.02, -0.12, y) if x < 0.3 else 0, 0.55 * smooth(0.72, 0.80, x) * (z > 1.1), 0.35 * math.exp(-((z - 0.84) / 0.08) ** 2) * smooth(0.02, 0.08, y))
            out.append([ao, edge, min(1, dirt)])
        link = [[] for _ in me.vertices]
        for e in me.edges: a, b = e.vertices; link[a].append(b); link[b].append(a)
        for _ in range(16):      # few rays leave speckle: share it with the neighbours
            now = [o[0] for o in out]
            for i, l in enumerate(link):
                if l: out[i][0] = 0.4 * now[i] + 0.6 * sum(now[j] for j in l) / len(l)
        for i, o in enumerate(out): col.data[i].color_srgb = (o[0], o[1], o[2], 1)
    def build(self, arm):
        me = bpy.data.meshes.new("Suit"); me.from_pydata([tuple(p) for p in self.v], [], self.f)
        for m in self.mats: me.materials.append(m)
        for p, k in zip(me.polygons, self.m): p.material_index = k; p.use_smooth = True
        layer = me.uv_layers.new(name="UVMap"); k = 0
        for t in self.uv:
            for c in t: layer.data[k].uv = c; k += 1
        bm = bmesh.new(); bm.from_mesh(me)
        # Outward faces: each closed island is oriented by itself.
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        me.set_sharp_from_angle(angle=math.radians(38))
        self.shade(me)
        o = bpy.data.objects.new("Suit", me); bpy.context.scene.collection.objects.link(o)
        g = {b.name: o.vertex_groups.new(name=b.name) for b in arm.data.bones}
        for i, w in enumerate(self.w):
            t = sum(w.values())
            for n, x in w.items():
                if x > 0.002: g[n].add([i], x / t, "REPLACE")
        o.parent = arm; o.modifiers.new("Armature", "ARMATURE").object = arm
        return o


def limb(S, a, b, c, radius, m, wfun, n=30, rows=60, start=0.0, end=1.0, fold=None, cap0=False, cap1=False, wide=1.0, off=0.0):
    """A sleeve from joint a over joint b to c. radius(t) with t 0..1..2 (b is 1); the path is rounded at b."""
    ab, bc = b - a, c - b
    rings, ws = [], []
    ref = V((0, -1, 0)) if abs(ab.normalized().y) < 0.8 else V((0, 0, 1))
    for j in range(rows + 1):
        t = lerp(start, end, j / rows)
        p = a + ab * t if t <= 1 else b + bc * (t - 1)
        k = smooth(0.8, 1.2, t); d = (ab.normalized().lerp(bc.normalized(), k)).normalized()
        if 0.8 < t < 1.2:      # round the corner
            u = (t - 0.8) / 0.4; p0, p2 = a + ab * 0.8, b + bc * 0.2; p = p0.lerp(b, u).lerp(b.lerp(p2, u), u)
        x = ref - d * ref.dot(d); x.normalize(); y = d.cross(x)
        ring = []
        for i in range(n):
            q = 2 * math.pi * i / n; r = radius(t) + off
            if fold: r += fold(t, q)
            ring.append(p + x * (r * math.cos(q)) + y * (r * wide * math.sin(q)))
        rings.append(ring); ws.append(wfun(t))
    S.grid(rings, ws, m, cap0, cap1)


def loft(S, rows, m, wfun, n=48, cap0=False, cap1=False, power=2.6, rib=None, off=0.0):
    """Stacked superellipse sections: rows of (z, half width, half depth, centre y)."""
    rings, ws = [], []
    for z, hx, hy, cy in rows:
        ring = []
        for i in range(n):
            q = 2 * math.pi * i / n; c, s = math.cos(q), math.sin(q); e = 2 / power
            ring.append(V((math.copysign(abs(c) ** e, c) * (hx + off), cy + math.copysign(abs(s) ** e, s) * (hy + off), z)))
        rings.append(ring); ws.append(wfun(z))
    S.grid(rings, ws, m, cap0, cap1)

def finely(rows, step):
    out, z = [], rows[0][0]; sgn = 1 if rows[-1][0] > z else -1
    k = int(abs(rows[-1][0] - z) / step)
    asc = rows if sgn > 0 else rows[::-1]
    for i in range(k + 1):
        x = lerp(rows[0][0], rows[-1][0], i / k); out.append((x,) + table(asc, x))
    return out


exec(open(os.path.join(HERE, "astronaut_model.py")).read())     # model(): the shape itself


# ------------------------------------------------------------------ motion
# clip: metres the planted foot slides back per cycle (None: leave the feet to the capture)
STRIDE = {"Walk": 1.42, "Run": 2.7, "Sprint": 3.4}
HEEL, BALLP = V((0, CY + 0.075, 0.0)), None

def use(o, a):
    o.animation_data_create(); o.animation_data.action = a
    if a is not None and len(getattr(a, "slots", [])): o.animation_data.action_slot = a.slots[0]

def rx(a): return Matrix.Rotation(a, 3, "X")

# How the body is carried over the footfalls. The saved capture had its arms and back all but frozen, so the upper body
# is performed here, in degrees either side of the middle, timed from the left boot landing at 0.
#   arm: shoulder swing, its middle (+ forward), elbow bend, extra bend as the arm comes forward, out from the body
#   hips / chest: twist against each other; lean: forward (the upright skeleton reads as about 4 back); list: hip dropping on the swinging side
#   nod: the trunk giving after each landing; step: each foot's distance from the midline, m; sway: hips moving over the standing foot, m; bob: share of the hips' rise kept
CARRY = {
    "Walk":   dict(arm=(26, 0, 27, 14, 20), hips=8, chest=12, lean=8, list=4.0, nod=1.6, step=0.105, sway=0.028, bob=0.8),
    "Run":    dict(arm=(38, -8, 78, 21, 22), hips=9, chest=18, lean=16, list=4.5, nod=2.4, step=0.085, sway=0.016, bob=0.9),
    "Sprint": dict(arm=(45, -8, 86, 23, 22), hips=9, chest=19, lean=24, list=4.5, nod=2.4, step=0.075, sway=0.010, bob=0.8),
}
TOE_OUT, KNEE_OUT = math.radians(10), math.radians(8)     # feet and knees turn a little outward, never in

def carry(clip, u, d, h):
    """One frame of the capture with the pelvis, back, head and arms performed over the stride (u 0..1)."""
    c = CARRY[clip]; d = dict(d); w = 2 * math.pi; r = math.radians
    rz, ry = lambda a: Matrix.Rotation(r(a), 3, "Z"), lambda a: Matrix.Rotation(r(a), 3, "Y")
    nod = c["nod"] * math.cos(2 * w * (u - 0.09))
    hips, chest = -c["hips"] * math.cos(w * u), c["chest"] * math.cos(w * (u - 0.03))      # the chest follows late
    roll = -c["list"] * math.sin(w * u)
    for b, k in (("pelvis", 0.0), ("spine_01", 0.35), ("spine_02", 0.7), ("spine_03", 1.0)):
        d[b] = rz(lerp(hips, chest, k)) @ rx(r(c["lean"] * lerp(0.6, 1.1, k) + nod * k)) @ ry(roll * lerp(1, -0.35, k))
    d["neck_01"] = rz(chest * 0.4) @ rx(r(c["lean"] * 0.55)); d["Head"] = rz(chest * 0.1) @ rx(r(c["lean"] * 0.2))
    amp, mid, elbow, more, out = c["arm"]
    for s, L in ((1, "_l"), (-1, "_r")):
        at = lambda late: -s * math.cos(w * (u - late))      # +1 with the arm furthest forward, opposite its own leg
        th = mid + amp * at(0.02); bend = elbow + more * at(0.07)        # the forearm trails the shoulder
        hang = rz(chest) @ rx(-r(th)) @ ry(-s * out) @ rz(-s * 16)
        d["clavicle" + L] = d["spine_03"] @ rz(-s * at(0.0) * 7)
        d["upperarm" + L] = hang @ ry(s * 90)
        d["lowerarm" + L] = hang @ rx(-r(bend)) @ ry(s * 90)
        d["hand" + L] = hang @ rx(-r(bend + 5 * at(0.12))) @ ry(s * 90)
    return d, V((c["sway"] * math.sin(w * u), h.y, h.z))

def rebake(arm):
    """Reads the first bake of the capture and writes clips for this skeleton with exact footfalls."""
    before = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=os.path.join(HERE, "source/Astronaut_Mocap_v1.fbx"))
    new = [o for o in bpy.data.objects if o not in before]; old = next(o for o in new if o.type == "ARMATURE")
    acts = {a.name.split("|")[-1]: a for a in bpy.data.actions}
    sc = bpy.context.scene; sc.render.fps = 30
    names = []
    def walk(b):
        names.append(b.name); [walk(c) for c in b.children]
    walk(arm.data.bones["pelvis"])
    rest = {n: arm.data.bones[n].matrix_local.copy() for n in names}
    MW = old.matrix_world.to_3x3().normalized()
    ro = {b.name: (MW @ b.matrix_local.to_3x3()).normalized() for b in old.data.bones}
    par = {n: arm.data.bones[n].parent.name if arm.data.bones[n].parent else None for n in names}
    info, made = {}, []
    for clip in ("Idle", "Walk", "Run", "Sprint", "Fall"):
        use(old, acts[clip]); f0, f1 = map(int, acts[clip].frame_range); n = f1 - f0
        D, H = [], []                       # rotation away from rest per bone, hips offset
        for f in range(f0, f1 + 1):
            sc.frame_set(f)
            D.append({b: (MW @ old.pose.bones[b].matrix.to_3x3()).normalized() @ ro[b].inverted() for b in ro})
            H.append(old.matrix_world @ old.pose.bones["pelvis"].head - V((0, CY, 0.97)))
        gait = clip in STRIDE
        if gait:                            # resample finely, the left foot landing at 0
            K = 96
            def at(u):
                x = (u % 1.0) * n; i = int(x) % n; t = x - int(x); k = (i + 1) % n
                d = {b: D[i][b].to_quaternion().slerp(D[k][b].to_quaternion() if D[i][b].to_quaternion().dot(D[k][b].to_quaternion()) >= 0 else -D[k][b].to_quaternion(), t).to_matrix() for b in D[0]}
                return d, H[i].lerp(H[k], t)
            def ankle(d, h, L):
                p = V((0, CY, 0.97)) + h + d["pelvis"] @ (rest["thigh" + L].translation - rest["pelvis"].translation)
                p = p + d["thigh" + L] @ (rest["calf" + L].translation - rest["thigh" + L].translation)
                return p + d["calf" + L] @ (rest["foot" + L].translation - rest["calf" + L].translation)
            raw = [at(i / K) for i in range(K)]
            def contact(L):
                """The stretch where the foot travels backwards near its lowest."""
                sole = []
                for d, h in raw:
                    a = ankle(d, h, L); R = d["foot" + L]
                    sole.append((min((a + R @ (V((a.x * 0, 0, 0)) + V((0, 0.075, -0.125)))).z, (a + R @ V((0, -0.156, -0.125))).z), a.y))
                lo = min(z for z, _ in sole); vy = [(sole[(i + 1) % K][1] - sole[i - 1][1]) / 2 * K for i in range(K)]
                on = [sole[i][0] < lo + {"Walk": 0.045, "Run": 0.055, "Sprint": 0.05}[clip] and vy[i] > 0.4 for i in range(K)]
                best = (0, 0)
                for i in range(K):
                    if on[i] and not on[i - 1]:
                        m = 0
                        while on[(i + m) % K] and m < K: m += 1
                        if m > best[1]: best = (i, m)
                return best
            cl, cr = contact("_l"), contact("_r")
            print(clip, "contact l", cl, "r", cr)
            duty = {"Walk": 0.60, "Run": 0.30, "Sprint": 0.26}[clip]
            # time-warp: left lands at 0, right at 0.5
            a, b = (cl[0] + cl[1] / 2) / K - duty / 2, (cr[0] + cr[1] / 2) / K - duty / 2
            gap = (b - a) % 1.0
            M = 48
            fr = [at(a + (u * 2 * gap if u < 0.5 else gap + (u * 2 - 1) * (1 - gap))) for u in [i / M for i in range(M)]]
        else:
            M = n; fr = [(D[i], H[i]) for i in range(n)]
        # ---- the legs: footprint targets
        ANK = {L: rest["foot" + L].translation for L in ("_l", "_r")}
        goal = {}
        if gait:
            S_ = STRIDE[clip]
            for k, L in enumerate(("_l", "_r")):
                pit = []; pos = []
                for d, h in fr:
                    y = d["foot" + L].col[1]; pit.append(math.atan2(-(d["foot" + L] @ V((0, -1, 0))).z, 1) * -1 if False else math.asin(max(-1, min(1, (d["foot" + L] @ V((0, -1, 0))).z)))); pos.append(ankle(d, h, L))
                ph = lambda i: (i / M - 0.5 * k) % 1.0
                side = math.copysign(CARRY[clip]["step"], ANK[L].x)
                mid = {"Walk": 0.02, "Run": -0.05, "Sprint": -0.08}[clip]       # the footprint's middle, forward of the hips
                strike, off = {"Walk": (18, -34), "Run": (4, -40), "Sprint": (-4, -42)}[clip]
                tgt = []
                for i in range(M):
                    u = ph(i) / duty
                    if u > 1.0: tgt.append(None); continue
                    # toe angle through the stance: heel strike, flat by a sixth, heel off from a half on
                    ang = math.radians(strike * (1 - smooth(0, 0.18, u)) + off * smooth(0.48 if clip == "Walk" else 0.4, 1.0, u) ** 1.25)
                    org = V((side, CY - (mid + S_ * duty / 2) + S_ * duty * u, 0))
                    piv = V((0, 0.080, 0)) if ang > 0 else V((0, -0.156, 0.012))
                    tgt.append((org + Matrix.Rotation(math.copysign(TOE_OUT, side), 3, "Z") @ (piv + rx(-ang) @ (V((0, 0.006, ANK[L].z)) - piv)), ang))
                last = max(i for i in range(M) if ph(i) / duty <= 1.0 and ph((i + 1) % M) / duty > 1.0 or False) if any(ph(i) / duty <= 1.0 and ph((i + 1) % M) / duty > 1.0 for i in range(M)) else 0
                first = next(i for i in range(M) if tgt[i] is not None and tgt[i - 1] is None)
                ce, cs = tgt[last][0] - pos[last], tgt[first][0] - pos[first]; ae, as_ = tgt[last][1] - pit[last], tgt[first][1] - pit[first]
                span = (first - last) % M; res = []
                for i in range(M):
                    if tgt[i] is not None: res.append(tgt[i]); continue
                    u = ((i - last) % M) / span; e = smooth(0, 1, u)
                    p = pos[i] + ce.lerp(cs, e); p.x = side * (1 + 0.45 * math.sin(math.pi * u)); an_ = pit[i] + lerp(ae, as_, e)
                    # the swinging boot clears the ground: neither heel nor toe below it
                    low = min((p + rx(-an_) @ (V((0, 0.080, -ANK[L].z)))).z, (p + rx(-an_) @ (V((0, -0.24, -ANK[L].z + 0.01)))).z)
                    p.z += max(0, 0.03 * math.sin(math.pi * u) - low)
                    res.append((p, an_))
                # settle the joins between stance and swing
                for _ in range(2):
                    r2 = list(res)
                    for i in range(M):
                        if tgt[i] is None:
                            a_, b_, c_ = res[i - 1], res[i], res[(i + 1) % M]; r2[i] = ((a_[0] + 2 * b_[0] + c_[0]) / 4, (a_[1] + 2 * b_[1] + c_[1]) / 4)
                    res = r2
                goal[L] = res
            info[clip] = (S_, duty)
            fr = [carry(clip, i / M, d, h) for i, (d, h) in enumerate(fr)]
        else:
            for L in ("_l", "_r"):
                if clip == "Idle":          # planted, square and a little apart
                    sx = 1 if L == "_l" else -1
                    goal[L] = [(V((ANK[L].x * 1.12, ANK[L].y + (-0.035 if sx > 0 else 0.045), ANK[L].z)), 0.0)] * M
        # ---- solve, letting the hips sink where a leg would not reach
        reach = {L: ((rest["calf" + L].translation - rest["thigh" + L].translation).length, (rest["foot" + L].translation - rest["calf" + L].translation).length) for L in ("_l", "_r")}
        zs = []
        for i, (d, h) in enumerate(fr):
            z = min(h.z, 0.02 if clip == "Walk" else 0.0) if goal else h.z
            for L in goal:
                hipj = lambda z_: V((0 if gait else h.x, CY, 0.97 + z_)) + V((h.x if gait else 0, h.y, 0)) + d["pelvis"] @ (rest["thigh" + L].translation - rest["pelvis"].translation)
                T_ = goal[L][i][0]; q = hipj(0); flat = math.hypot(T_.x - q.x, T_.y - q.y); full = (reach[L][0] + reach[L][1]) * 0.992
                stand = not gait or ((i / M - (0.5 if L == "_r" else 0)) % 1.0) <= info[clip][1]
                if stand and flat < full: z = min(z, T_.z + math.sqrt(full * full - flat * flat) - q.z)
            zs.append(z)
        if goal and gait:
            low = min(zs); zs = [low + (z - low) * CARRY[clip]["bob"] for z in zs]
            for _ in range(3): zs = [min(zs[i], (zs[i - 1] + 2 * zs[i] + zs[(i + 1) % M]) / 4) for i in range(M)]
        frames = []
        for i, (d, h) in enumerate(fr):
            P, basis = {}, {}
            up_ = Quaternion().slerp(d["pelvis"].to_quaternion(), 1.0).to_matrix()
            for b in names:
                if b.startswith("digit_"):
                    rot = P[par[b]].to_3x3() @ (rest[par[b]].inverted() @ rest[b]).to_3x3()
                elif b.startswith("ball_"):
                    L = b[-2:]; ang = goal[L][i][1] if goal else 0
                    rot = P[par[b]].to_3x3() @ (rest[par[b]].inverted() @ rest[b]).to_3x3()
                    if ang < 0: rot = Matrix.Rotation(max(ang, -math.radians(48)), 3, "X") @ rot if False else (P[par[b]].to_3x3() @ rest[par[b]].to_3x3().inverted()) @ rx(max(ang, -math.radians(48))) @ rest[b].to_3x3()
                elif b.startswith("hand_"):      # a pressurised glove stays nearly straight on the forearm
                    fa = d["lowerarm" + b[-2:]]; w_ = Quaternion().slerp((fa.inverted() @ d[b]).to_quaternion(), 0.15).to_matrix()
                    rot = fa @ w_ @ rest[b].to_3x3()
                else: rot = d.get(b, Matrix.Identity(3)) @ rest[b].to_3x3()
                if par[b] is None: pos = V((h.x, CY + h.y, 0.97 + zs[i]))
                else: pos = (P[par[b]] @ rest[par[b]].inverted() @ rest[b]).translation
                L = b[-2:]
                if goal and b[:-2] in ("thigh", "calf", "foot"):
                    T_, ang = goal[L][i]
                    out = 1 if L == "_l" else -1
                    if b.startswith("foot"): rot = Matrix.Rotation(out * TOE_OUT, 3, "Z") @ rx(-ang) @ rest[b].to_3x3()
                    else:
                        l1, l2 = reach[L]
                        if b.startswith("thigh"):
                            hp = pos; to = T_ - hp; dist = min(to.length, (l1 + l2) * 0.9985); dr = to.normalized()
                            fwd = V((out * math.tan(KNEE_OUT), -1, 0)); bend = (fwd - dr * fwd.dot(dr)).normalized()
                            al = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist); knee = hp + dr * al + bend * math.sqrt(max(0, l1 * l1 - al * al)); goal.setdefault("k" + L, {})[i] = (knee, hp + dr * dist)
                            aim, src = knee - hp, rest["calf" + L].translation - rest["thigh" + L].translation
                        else:
                            kn, an_ = goal["k" + L][i]; aim, src = an_ - kn, rest["foot" + L].translation - rest["calf" + L].translation
                        # keep the knee pointing ahead: build the frame from the bone and the forward axis
                        def fr3(x, o=0.0): y = x.normalized(); f = V((o, -1, 0)); f = (f - y * f.dot(y)).normalized(); return Matrix((y.cross(f), y, f)).transposed()
                        rot = fr3(aim, out * math.tan(KNEE_OUT)) @ fr3(src).inverted() @ rest[b].to_3x3()
                m4 = Matrix.Translation(pos) @ rot.to_4x4(); P[b] = m4
                B = rest[b].inverted() @ m4 if par[b] is None else (rest[par[b]].inverted() @ rest[b]).inverted() @ P[par[b]].inverted() @ m4
                basis[b] = (B.translation.copy(), B.to_quaternion())
            frames.append(basis)
        frames.append(frames[0])
        act = bpy.data.actions.new(clip + "_new"); act.use_fake_user = True; use(arm, act); prev = {}
        for f, basis in enumerate(frames):
            for b, (l, q) in basis.items():
                pb = arm.pose.bones[b]; pb.rotation_mode = "QUATERNION"
                if b in prev and prev[b].dot(q) < 0: q = -q
                prev[b] = q; pb.rotation_quaternion = q; pb.keyframe_insert("rotation_quaternion", frame=f)
                if par[b] is None: pb.location = l; pb.keyframe_insert("location", frame=f)
        made.append((clip, act)); print(clip, "frames", len(frames), "hips", round(min(zs), 3), round(max(zs), 3))
    use(arm, None)
    for o in new: bpy.data.objects.remove(o, do_unlink=True)
    for a in list(bpy.data.actions):
        if a not in [m for _, m in made]: bpy.data.actions.remove(a)
    for c, a in made: a.name = c
    return info


def clear_pose(arm):
    for pb in arm.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)

def export(arm, info, body=True):
    use(arm, None); clear_pose(arm); bpy.context.scene.frame_set(0)
    kw = dict(use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="-Z", axis_up="Y", add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X")
    bpy.ops.object.select_all(action="DESELECT"); arm.select_set(True); bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "Astronaut_Clips.fbx"), object_types={"ARMATURE"}, bake_anim=True, bake_anim_use_all_actions=True,
                             bake_anim_use_nla_strips=False, bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0, **kw)
    use(arm, None); clear_pose(arm)
    for o in arm.children: o.select_set(True)
    if body: bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "Astronaut.fbx"), object_types={"ARMATURE", "MESH"}, use_mesh_modifiers=True, mesh_smooth_type="FACE", bake_anim=False, **kw)
    open(os.path.join(OUT, "stride.txt"), "w").write("".join("%s %.3f %.4f\n" % (c, s, d) for c, (s, d) in info.items()))


def export_arms(arm, suit):
    """The first-person arms: the suit from the upper arm out, on the same skeleton. Turns the suit into them."""
    keep = {g.index for g in suit.vertex_groups if g.name.split("_")[0] in ("upperarm", "lowerarm", "hand", "digit")}
    mine = [abs(v.co.x) > 0.33 and sum(g.weight for g in v.groups if g.group in keep) > 0.5 for v in suit.data.vertices]
    bm = bmesh.new(); bm.from_mesh(suit.data); bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not mine[v.index]], context="VERTS")
    # The sleeve runs on up past the shoulder, so its open end stays behind the eyes when the arm is stretched out.
    ends = [e for e in bm.edges if e.is_boundary and all(abs(v.co.x) < 0.42 for v in e.verts)]
    uv = bm.loops.layers.uv.active; along = {}          # how the cloth's picture runs along each material's sleeve
    for f in {f for e in ends for f in e.link_faces}:
        a, b = max(((p, q) for p in f.loops for q in f.loops), key=lambda t: abs(t[0].vert.co.x) - abs(t[1].vert.co.x))
        along.setdefault(f.material_index, []).append((a[uv].uv - b[uv].uv) / max(1e-4, abs(a.vert.co.x) - abs(b.vert.co.x)))
    new = {g for g in bmesh.ops.extrude_edge_only(bm, edges=ends)["geom"] if isinstance(g, bmesh.types.BMVert)}
    for v in new:
        v.co.x -= math.copysign(0.40, v.co.x)
        for l in v.link_loops:
            d = sorted(along.get(l.face.material_index) or [V((0, 0)).to_2d()], key=lambda k: k.length); l[uv].uv -= d[len(d) // 2] * 0.40
    bm.to_mesh(suit.data); bm.free()
    use(arm, None); clear_pose(arm)
    bpy.ops.object.select_all(action="DESELECT"); suit.select_set(True); bpy.context.view_layer.objects.active = suit
    bpy.ops.object.material_slot_remove_unused(); arm.select_set(True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "Astronaut_Arms.fbx"), object_types={"ARMATURE", "MESH"}, use_mesh_modifiers=True, mesh_smooth_type="FACE", bake_anim=False,
                             use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="-Z", axis_up="Y", add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X")
    print("arms", sum(len(p.vertices) - 2 for p in suit.data.polygons), "tris", [m.name for m in suit.data.materials])


def preview(arm, folder):
    sc = bpy.context.scene; sc.render.engine = "BLENDER_WORKBENCH"; sh = sc.display.shading; sh.light = "STUDIO"; sh.color_type = "MATERIAL"; sh.show_cavity = True; sh.cavity_type = "BOTH"
    for m in bpy.data.materials:
        b = next((x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED"), None) if m.use_nodes else None
        if b: m.diffuse_color = b.inputs["Base Color"].default_value
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = "ORTHO"; cam.data.ortho_scale = 2.15
    sc.render.resolution_x, sc.render.resolution_y = 430, 620
    acts = {a.name: a for a in bpy.data.actions}; k = 0
    for name, t, at in (("Idle", 0, 30), ("Idle", 0, 150), ("Idle", 0, 90), ("Walk", 0, 70), ("Walk", .25, 70), ("Walk", .5, 30), ("Run", 0, 70), ("Run", .2, 70), ("Run", .4, 140), ("Sprint", .05, 70), ("Sprint", .3, 70), ("Fall", .5, 40)):
        use(arm, acts[name]); a, b = acts[name].frame_range; sc.frame_set(int(lerp(a, b, t)))
        e = V((0, 0, 0.97)); q = math.radians(at); cam.location = e + V((math.sin(q) * 5, -math.cos(q) * 5, 0.5)); cam.rotation_euler = (e - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "s%02d.png" % k); bpy.ops.render.render(write_still=True); k += 1


if __name__ == "__main__":
    N["wipe"]()
    arm, J = armature()
    if "--clips" in sys.argv:       # the motion only; the body file is left alone
        export(arm, rebake(arm), body=False); sys.exit()
    suit = model(arm, J)
    if "--arms" in sys.argv: export_arms(arm, suit); sys.exit()       # only the first-person arms
    print("suit", len(suit.data.vertices), "verts", sum(len(p.vertices) - 2 for p in suit.data.polygons), "tris", [m.name for m in suit.data.materials])
    info = rebake(arm); print(info); export(arm, info)
    if "--" in sys.argv: preview(arm, sys.argv[sys.argv.index("--") + 1])
    export_arms(arm, suit)
