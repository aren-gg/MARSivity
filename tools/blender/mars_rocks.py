"""
The rocks scattered over Mars: eight sculpted basalt shapes, each at three levels of detail, and their textures.

    blender -b --factory-startup -P tools/blender/mars_rocks.py          (two minutes or so)

Writes to Assets/Resources/Rocks:
    MarsRocks.fbx     "<shape>_<level>" meshes, about 1 m across. The ground is at height 0; every rock reaches below
                      it, so it stays buried on uneven ground. MarsRockBuilder copies these into the terrain's tiles.
    rock_normal.png   which way the fine surface faces, in the rock's own axes (Unity's: x, up, z), one square per shape
    rock_mask.png     R how open to the sky, G worn edge (light) or crevice (dark), B gas-bubble holes
    rock_grain.png    repeating close-up stone: RG slope, B tone, A holes

Every rock is one outline distance for each direction from its middle, so a texture square is simply all directions
laid out flat (straight up in the centre). The levels of detail share it: the meshes carry no texture layout, only
the point (uv, uv2.x) whose direction the shader looks up. Rock.shader's RockSquare must match square_to_dir here.
"""
import bpy, bmesh, os, sys
import numpy as np
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else ROOT + "/My project/Assets/Resources/Rocks"
SQUARE, ACROSS, DOWN = 1024, 4, 2
RIM = 0.966          # sin(150 deg / 2): the square's edge circle looks 150 degrees away from straight up
LEVELS = (1200, 260, 84)   # triangles


# ------------------------------------------------------------------ noise
def hash3(i, seed):
    """Three even random numbers for each whole-number cell."""
    x, y, z = (i[..., k].astype(np.int64).astype(np.uint64) for k in range(3))
    h = x * np.uint64(0x9E3779B97F4A7C15) ^ y * np.uint64(0xC2B2AE3D27D4EB4F) ^ z * np.uint64(0x165667B19E3779F9) ^ np.uint64(seed * 7919 + 13)
    out = []
    for _ in range(3):
        h = (h ^ (h >> np.uint64(31))) * np.uint64(0xBF58476D1CE4E5B9)
        h = h ^ (h >> np.uint64(29))
        out.append((h & np.uint64(0xFFFFFF)).astype(np.float64) / 0xFFFFFF)
    return np.stack(out, -1)


def noise(p, seed=0):
    """Smooth gradient noise, about -1..1."""
    i = np.floor(p); f = p - i; w = f * f * f * (f * (f * 6 - 15) + 10); total = 0
    for c in np.ndindex(2, 2, 2):
        g = hash3(i + c, seed) * 2 - 1
        total = total + (g * (f - c)).sum(-1) * np.prod(np.where(c, w, 1 - w), -1)
    return total * 1.6


def fbm(p, octaves, seed=0, gain=0.5):
    return sum(noise(p * 2.03 ** k, seed + k) * gain ** k for k in range(octaves))


def cells(p, seed):
    """Distance to the nearest and second nearest scattered point, and the nearest one's random number."""
    i = np.floor(p); f1 = np.full(p.shape[:-1], 9.0); f2 = f1.copy(); own = np.zeros_like(f1)
    for c in np.ndindex(3, 3, 3):
        cell = i + c - 1; h = hash3(cell, seed); d = np.linalg.norm(cell + h - p, axis=-1); near = d < f1
        f2 = np.where(near, f1, np.minimum(f2, d)); own = np.where(near, h[..., 0] * 7.13 % 1, own); f1 = np.where(near, d, f1)
    return f1, f2, own


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ shapes
# name: size (across, along, up), how many broken faces, how rounded the edges are, bubbles, bedding steps, wind grooves, sunk
SHAPES = (
    ("boulder",   (0.54, 0.46, 0.46), 15, 0.030, 0.4, 0.0, 0.0, 0.30, 11),
    ("block",     (0.50, 0.42, 0.42), 9,  0.018, 0.0, 0.5, 0.0, 0.34, 23),
    ("slab",      (0.62, 0.46, 0.24), 11, 0.020, 0.0, 1.0, 0.0, 0.42, 37),
    ("ventifact", (0.52, 0.34, 0.50), 7,  0.022, 0.0, 0.0, 1.0, 0.36, 41),
    ("vesicular", (0.50, 0.46, 0.38), 14, 0.055, 1.0, 0.0, 0.0, 0.34, 53),
    ("shard",     (0.44, 0.30, 0.54), 8,  0.014, 0.0, 0.3, 0.2, 0.38, 67),
    ("cobble",    (0.50, 0.42, 0.34), 18, 0.070, 0.3, 0.0, 0.3, 0.36, 79),
    ("rubble",    (0.56, 0.50, 0.32), 12, 0.022, 0.2, 0.4, 0.0, 0.40, 97),
)


def foot(z):
    """Widening below a rock's middle, so its sides go down into the soil and do not curve back in under it."""
    down = np.clip(-z, 0, 0.75); return (1 + 0.15 * down) / np.sqrt(1 - down * down)


class Rock:
    def __init__(self, name, size, faces, soft, bubbles, beds, wind, sunk, seed):
        self.name, self.size, self.soft, self.bubbles, self.beds, self.wind, self.sunk, self.seed = name, np.array(size), soft, bubbles, beds, wind, sunk, seed
        rng = np.random.default_rng(seed)
        n = []
        while len(n) < faces:     # broken faces all round, no two nearly the same way
            v = rng.normal(size=3); v /= np.linalg.norm(v)
            if all(v @ o < 0.80 for o in n): n.append(v)
            elif rng.random() < 0.02: n.append(v)
        self.n = np.array(n + [(0, 0, -1.0)]); self.d = np.append(rng.uniform(0.70, 0.98, faces), 0.9)
        self.tilt = np.array([rng.uniform(-.25, .25), rng.uniform(-.25, .25), 1.0])

    def radius(self, u, fine=True):
        """How far the surface is from the middle, for directions u in the rock's stretched (round) space."""
        s = self.seed
        # The middle of each broken face bows and the line between two faces wanders, as real breaks do.
        warp = np.stack([noise(u * 1.7 + 9.1 * k, s + 50 + k) for k in range(3)], -1)
        v = u + warp * 0.10
        away = np.maximum(v @ self.n.T, 1e-3); reach = self.d / away
        k = 1 / self.soft
        low = reach.min(-1, keepdims=True)
        r = low[..., 0] - np.log(np.exp(-k * np.minimum(reach - low, 5)).sum(-1)) / k   # smallest wins, softly at the edges
        r = np.minimum(r, 1.12 + 0.05 * warp[..., 0])
        r = r * (1 + 0.055 * noise(u * 2.3, s))
        p = u * r[..., None]
        order = np.sort(reach, -1); edge = np.exp(-((order[..., 1] - order[..., 0]) / 0.10) ** 2)   # 1 along edges
        # Chips knocked off the edges.
        chip = step(0.05, 0.55, noise(p * 4.2, s + 3)) * edge
        r = r - 0.055 * chip
        if self.beds:              # layers that broke back by different amounts
            h = (p @ self.tilt) * 6.5 + 0.35 * noise(p * 1.5, s + 5); i = np.floor(h); f = h - i
            back = lambda a: hash3(np.stack([a, a * 0, a * 0], -1), s)[..., 0]
            ledge = back(i) + (back(i + 1) - back(i)) * step(0.80, 1.0, f)
            r = r - self.beds * 0.085 * ledge * step(1.0, 0.4, np.abs(u[..., 2]))
        if self.wind:              # shallow grooves the sand cut, all along one way
            q = np.stack([p[..., 0] * 1.1, p[..., 1] * 7.0, p[..., 2] * 5.0], -1)
            r = r - self.wind * 0.030 * (1 - np.abs(noise(q, s + 7))) ** 2 * step(-0.1, 0.4, noise(p * 1.3, s + 8) + 0.3)
        r = r + 0.020 * fbm(p * 5, 3, s + 9)
        if not fine: return r
        # Cracks: hairlines, nearly straight, on a small part of the surface.
        a, b, _ = cells(p * 1.25 + 0.10 * np.stack([noise(p * 6 + 5 * k, s + 60 + k) for k in range(3)], -1), s + 11)
        wide = 0.013 * step(0.02, 0.40, noise(p * 1.4, s + 12)) + 1e-4
        r = r - 0.9 * wide * np.exp(-((b - a) / wide) ** 2)
        r = r + 0.0105 * fbm(p * 17, 4, s + 13, 0.62)
        pits = np.zeros_like(r)
        if self.bubbles:
            for scale, deep in ((9, .030), (19, .015), (37, .008)):
                f1, _, own = cells(p * scale, s + 14 + scale)
                width = 0.16 + 0.26 * own; hole = np.clip(1 - (f1 / width) ** 2, 0, 1) * (own > 0.35 - 0.25 * self.bubbles)
                patch = step(-0.35, 0.2, noise(p * 1.9, s + 15) + (self.bubbles - 0.6))
                pits = np.maximum(pits, np.sqrt(hole) * patch); r = r - deep * self.bubbles ** .5 * np.sqrt(hole) * patch
        self.pits = pits
        return r

    def points(self, u, fine=True):
        p = u * self.radius(u, fine)[..., None]
        p[..., :2] *= foot(p[..., 2:]); return p * self.size

    def lift(self): return self.size[2] * 0.9 * (1 - self.sunk * 1.35)     # height of the middle above the ground


def square_to_dir(n):
    c = (np.arange(n) + 0.5) / n * 2 - 1; x, y = np.meshgrid(c, c)      # row 0 is v = 0
    m = np.hypot(x, y); half = np.arcsin(np.clip(m * RIM, 0, 0.99999)); flat = np.sin(2 * half) / np.maximum(m, 1e-9)
    return np.stack([x * flat, y * flat, np.cos(2 * half)], -1)


def blur(a, r):
    for axis in (0, 1):
        pad = np.pad(a, [(r + 1, r) if k == axis else (0, 0) for k in (0, 1)], mode="edge"); c = np.cumsum(pad, axis)
        n = a.shape[axis]
        a = (np.take(c, range(2 * r + 1, 2 * r + 1 + n), axis) - np.take(c, range(0, n), axis)) / (2 * r + 1)
    return a


def bake(rock):
    u = square_to_dir(SQUARE); p, pits = np.empty_like(u), np.empty(u.shape[:2])
    for i in range(0, SQUARE, 16):       # in strips that fit the processor's cache: many times quicker than all at once
        p[i:i + 16] = rock.points(u[i:i + 16]); pits[i:i + 16] = rock.pits
    du, dv = np.gradient(p, axis=1), np.gradient(p, axis=0)
    n = np.cross(du, dv); n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-12); n *= np.sign((n * u).sum(-1, keepdims=True) + 1e-9)
    # Hollow or proud: the surface against its own surroundings, over three widths.
    open_, worn = np.ones(p.shape[:2]), np.zeros(p.shape[:2])
    for r, weight in ((4, .5), (14, .9), (44, .8)):
        mean = np.stack([blur(blur(p[..., k], r), r) for k in range(3)], -1); proud = ((p - mean) * n).sum(-1) / (r * 0.0032)
        open_ *= np.exp(-weight * 1.5 * np.clip(-proud, 0, 2)); worn += weight * np.clip(proud, -1, 1)
    mask = np.stack([np.clip(open_, 0, 1), np.clip(0.5 + worn * 0.55, 0, 1), pits], -1)
    return n[..., (0, 2, 1)] * 0.5 + 0.5, mask                          # Blender's up is z, Unity's y


# ------------------------------------------------------------------ repeating grain
def grain(n=1024, seed=5):
    """Fine-grained basalt, 1 m a tile. Noise on a doughnut in 3D would warp it, so the lattice itself wraps."""
    rng = np.random.default_rng(seed); f = np.fft.fftfreq(n) * n; f = np.hypot(f[None], f[:, None])
    def band(lo, hi, fall):
        amp = np.where((f >= lo) & (f <= hi), 1 / np.maximum(f, 1) ** fall, 0)
        a = np.real(np.fft.ifft2(amp * np.exp(2j * np.pi * rng.random((n, n))))); return a / a.std()
    broad, mid, fine = band(3, 14, 1.0), band(12, 90, 1.1), band(70, 420, 0.9)
    y, x = np.mgrid[0:n, 0:n] / n
    holes = np.zeros((n, n)); chips = np.zeros((n, n))
    for count, keep, target in ((26, .30, "holes"), (60, .42, "holes"), (15, 1, "chips")):
        pts, own = rng.random((count, count, 2)), rng.random((count, count)); gx, gy = x * count, y * count; best, second, tag = np.full((n, n), 9.), np.full((n, n), 9.), np.zeros((n, n))
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                cx, cy = np.floor(gx).astype(int) + dx, np.floor(gy).astype(int) + dy; q = pts[cy % count, cx % count]
                d = np.hypot(cx + q[..., 0] - gx + 0.05 * mid, cy + q[..., 1] - gy + 0.05 * broad); near = d < best
                second = np.where(near, best, np.minimum(second, d)); tag = np.where(near, own[cy % count, cx % count], tag); best = np.where(near, d, best)
        if target == "holes": holes = np.maximum(holes, np.sqrt(np.clip(1 - (best / (0.14 + 0.5 * tag * keep)) ** 2, 0, 1)) * (tag < keep))
        else: chips = tag * step(0, 0.25, second - best)               # shallow breaks, each at its own height
    height = 0.0016 * mid + 0.00085 * fine + 0.0022 * chips - 0.0042 * holes
    gx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * n / 2; gy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * n / 2
    tone = np.clip(0.5 + 0.09 * broad + 0.07 * mid + 0.10 * fine * (fine > 1.1) - 0.05 * fine * (fine < -1.2), 0, 1)
    return np.stack([np.clip(0.5 - gx * 0.5, 0, 1), np.clip(0.5 - gy * 0.5, 0, 1), tone, holes], -1)


def save(path, a):
    h, w = a.shape[:2]; img = bpy.data.images.new("out", w, h, alpha=a.shape[2] == 4, float_buffer=False); img.colorspace_settings.name = "Non-Color"
    img.alpha_mode = "CHANNEL_PACKED"
    if a.shape[2] == 3: a = np.concatenate([a, np.ones((h, w, 1))], -1)
    img.pixels.foreach_set(a.astype(np.float32).ravel()); img.filepath_raw = path; img.file_format = "PNG"; img.save(); bpy.data.images.remove(img)


# ------------------------------------------------------------------ meshes
def mesh(rock, level, parent, material):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1)
    me = bpy.data.meshes.new("full"); bm.to_mesh(me); bm.free()
    u = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", u); u = u.reshape(-1, 3).astype(float); u /= np.linalg.norm(u, axis=1, keepdims=True)
    me.vertices.foreach_set("co", rock.points(u, fine=False).astype(np.float32).ravel()); me.update()
    o = bpy.data.objects.new("%s_%d" % (rock.name, level), me); bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new("fewer", "DECIMATE"); m.ratio = LEVELS[level] / len(me.polygons)
    low = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); o.modifiers.clear(); o.data = low; low.name = o.name
    bm = bmesh.new(); bm.from_mesh(low)
    # Nobody sees the underside: drop what is well under the ground.
    under = [f for f in bm.faces if max(v.co.z for v in f.verts) < -rock.lift() - 0.16]
    bmesh.ops.delete(bm, geom=under, context="FACES")
    a, b = bm.loops.layers.uv.new("round xy"), bm.loops.layers.uv.new("round z")
    for f in bm.faces:
        f.smooth = True
        for l in f.loops:
            q = np.array(l.vert.co) / rock.size; q[:2] /= foot(q[2]); l[a].uv = q[:2]; l[b].uv = (q[2], 0)
    bmesh.ops.translate(bm, vec=(0, 0, rock.lift()), verts=bm.verts); bmesh.ops.triangulate(bm, faces=bm.faces); bm.to_mesh(low); bm.free()
    low.materials.clear(); low.materials.append(material); o.parent = parent
    print("ROCK", o.name, "tris", len(low.polygons), "size", [round(v, 2) for v in o.dimensions], "ground at", round(-min(v.co.z for v in low.vertices), 2))


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True); os.makedirs(OUT, exist_ok=True)
    root = bpy.data.objects.new("MarsRocks", None); bpy.context.scene.collection.objects.link(root); material = bpy.data.materials.new("Rock")
    normals, masks = (np.zeros((SQUARE * DOWN, SQUARE * ACROSS, 3)) for _ in range(2))
    with ThreadPoolExecutor(4) as pool: baked = list(pool.map(lambda shape: bake(Rock(*shape)), SHAPES))
    for i, shape in enumerate(SHAPES):
        rock = Rock(*shape); row, col = divmod(i, ACROSS); at = np.s_[row * SQUARE:(row + 1) * SQUARE, col * SQUARE:(col + 1) * SQUARE]
        normals[at], masks[at] = baked[i]
        for level in range(len(LEVELS)): mesh(rock, level, root, material)
    save(OUT + "/rock_normal.png", normals); save(OUT + "/rock_mask.png", masks); save(OUT + "/rock_grain.png", grain())
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.fbx(filepath=OUT + "/MarsRocks.fbx", use_selection=True, object_types={"MESH", "EMPTY"}, apply_scale_options="FBX_SCALE_UNITS",
                             axis_forward="-Z", axis_up="Y", bake_space_transform=True, mesh_smooth_type="OFF", add_leaf_bones=False)


if __name__ == "__main__": main()
