"""
The astronaut's first-person arms. The suit's shape is in astronaut_model.py; this file holds the skeleton and the
mesh builder, and cuts the sleeves and gloves out of the whole suit. The rover (rover.py) borrows the builder.

    blender -b --factory-startup -P astronaut_suit.py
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


# ------------------------------------------------------------------ export
def use(o, a):
    o.animation_data_create(); o.animation_data.action = a
    if a is not None and len(getattr(a, "slots", [])): o.animation_data.action_slot = a.slots[0]

def rx(a): return Matrix.Rotation(a, 3, "X")

def clear_pose(arm):
    for pb in arm.pose.bones: pb.location = (0, 0, 0); pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0)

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


if __name__ == "__main__":
    N["wipe"]()
    arm, J = armature()
    export_arms(arm, model(arm, J))
