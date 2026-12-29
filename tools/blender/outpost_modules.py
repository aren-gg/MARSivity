"""
Marsivity outpost modules v4: a hub (reception) and three wings, built roomy.

Plan (game x right, game z forward):           Airlock - EXIT
                                                   |
                        Storage ------------- HUB (reception) ------------- Utilities
                                                   |
                                               Greenhouse
Doorways are 2 m wide and tunnels 3 m, so the astronaut never threads a needle.

Replaces outpost_shells.py (outer skins laid over the code-built rooms). Every module here is
a closed, manifold printed shell whose inner face IS the room's wall and ceiling, plus the
interior lining (deck, ribs, light coves, wainscot, wayfinding) and the exterior kit.
Doorways are built into the end walls (no booleans on open surfaces, which is what sealed the
tunnel mouths in v1).

Look: NASA printed habitats (MARSHA hub, Dune Alpha vaults) wearing pale pressed-metal hull panels, after the
paperback science fiction of the 1970s that No Man's Sky draws on: big smooth shapes, ONE bold colour per
module, giant numerals, round lit windows, chunky struts. Light comes from things that would be lamps: windows,
ceiling panels, door lights. Cyan = information, amber = caution, red only for danger.

Realism: every box is bevelled and its normals weighted by face size, so edges catch light and faces stay flat.
Ambient occlusion and edge sharpness are baked into the texture coordinates (u, v) and read by Mars/Surface,
which also draws the printed layers, cloth and deck texture.

Coordinates: Blender X = game x, Blender Y = game z, Blender Z = game y (up). Outpost-local
metres, floor at 0. The interior floor rectangles are the game's FloorRects unchanged, so the
code-built furniture, tools and room logic still fit.
"""
import bpy, bmesh, math, os
from mathutils import Vector, Matrix

ROOT = "/Users/andrewhuangjin/Documents/code/nasa"
EXPORT = os.environ.get("MARS_ASSETS", ROOT + "/My project/Assets") + "/Resources/OutpostModules"      # set MARS_ASSETS to try things out elsewhere
ONLY = [n for n in os.environ.get("MARS_PIECES", "").split(",") if n]      # e.g. "Hub,Tunnel0": bake and export just these
PREVIEW = ROOT + "/tools/blender/preview"
os.makedirs(PREVIEW, exist_ok=True)

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for block in (bpy.data.meshes, bpy.data.materials, bpy.data.curves, bpy.data.lights, bpy.data.cameras):
    for b in list(block):
        block.remove(b)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
scene = bpy.context.scene

# ------------------------------------------------------------------ materials (names = Unity contract)
def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)

def mat(name, hexrgb, rough=0.6, metal=0.0, emit=None, strength=0.0, alpha=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*srgb(hexrgb), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*srgb(emit), 1)
        b.inputs["Emission Strength"].default_value = strength
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        try: m.surface_render_method = "BLENDED"
        except Exception: pass
    return m

PRINT = mat("Shell Printed", "D8CFC2", 0.85)
PRINT_DARK = mat("Shell Printed Dark", "8C8278", 0.9)
PRINT_IN = mat("Int Printed", "CFC4B4", 0.9)            # printed wall left bare inside
PANEL = mat("Int Panel", "E9E6E0", 0.45)                 # composite wainscot / ceiling panels
METAL = mat("Shell Gunmetal", "3A3D44", 0.35, 0.8)
STEEL = mat("Shell Steel", "8E949C", 0.3, 0.9)
DECK = mat("Int Deck", "474B53", 0.5, 0.7)              # deck plates
RUBBER = mat("Int Rubber", "1A1B1F", 0.9)
HAZARD = mat("Int Hazard", "E2A21B", 0.5)
GLASS = mat("Shell Window", "0E141C", 0.05, 0.2, emit="FFC27A", strength=1.4)
GREEN_GLASS = mat("Shell Greenhouse Glass", "9FD8B4", 0.05, 0.0, emit="CFF5D8", strength=0.4, alpha=0.4)
DOME_GLASS = mat("Shell Dome Glass", "A8C8E0", 0.05, 0.0, emit="CFE6FF", strength=0.2, alpha=0.3)
SOLAR = mat("Shell Solar", "1C2A55", 0.2, 0.4)
CYAN = mat("Shell Light Cyan", "000000", 0.4, emit="3FE0FF", strength=14)
AMBER = mat("Shell Light Amber", "000000", 0.4, emit="FFB547", strength=12)
WARM = mat("Int Light Warm", "000000", 0.4, emit="FFE9CF", strength=10)
RED = mat("Shell Signal Red", "6E1E22", 0.5)
SOIL = mat("Int Soil", "3B2A22", 0.95)
SAND = mat("Preview Regolith", "A65F43", 0.95)
HULL = mat("Shell Hull", "E6DDCB", 0.5)
HULL2 = mat("Shell Hull Grey", "B9B2A6", 0.55)
ORANGE = mat("Shell Accent Orange", "C9561E", 0.5); TEAL = mat("Shell Accent Teal", "2C7C82", 0.5)
OCHRE = mat("Shell Accent Ochre", "D79A2B", 0.5); OLIVE = mat("Shell Accent Olive", "7C8A45", 0.5)
BANK = mat("Shell Regolith", "A65F43", 0.95)
FABRIC = mat("Int Fabric", "B8AA95", 0.95); WOOD = mat("Int Wood", "B78A5C", 0.6); LEAF = mat("Int Leaf", "5E8A3F", 0.8)
I_ORANGE = mat("Int Accent Orange", "C9561E", 0.6); I_TEAL = mat("Int Accent Teal", "2C7C82", 0.6)
I_OCHRE = mat("Int Accent Ochre", "D79A2B", 0.6); I_OLIVE = mat("Int Accent Olive", "7C8A45", 0.6)
SCREEN = mat("Int Screen", "06161B", 0.2, emit="3FB8C8", strength=1.5)
ACCENT = {"Storage": (TEAL, I_TEAL, "02"), "Utilities": (ORANGE, I_ORANGE, "03"), "Greenhouse": (OLIVE, I_OLIVE, "04"), "Airlock": (OCHRE, I_OCHRE, "05"), "Hub": (ORANGE, I_ORANGE, "01")}
PROP = mat("Preview Prop", "5B5F68", 0.5, 0.4)

pieces = {}
current = None

def piece(name):
    global current
    c = bpy.data.collections.new(name); scene.collection.children.link(c); pieces[name] = c
    current = c
    return c

def link(o):
    for c in list(o.users_collection):
        c.objects.unlink(o)
    current.objects.link(o)
    return o

def mesh_obj(bm, name, materials, smooth=False):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in materials:
        me.materials.append(m)
    if smooth:
        for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); current.objects.link(o)
    return o

def box(name, material, size, loc, rot=(0, 0, 0), bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    if not bevel and min(size) >= 0.035: bevel = min(0.02, min(size) * 0.22)      # nothing real has a perfectly sharp edge
    if bevel > 0.0005:      # anything finer cannot be seen
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES")
    o = mesh_obj(bm, name, [material])
    o.location = loc; o.rotation_euler = rot
    return o

def fbox(name, material, size, frame, loc, rot=(0, 0, 0), bevel=0.0):
    """A box in a module's local frame (rotates with the module)."""
    o = box(name, material, size, (0, 0, 0), bevel=bevel)
    from mathutils import Euler
    o.matrix_world = frame @ Matrix.Translation(loc) @ Euler(rot).to_matrix().to_4x4()
    return o

def cylinder(name, material, r, depth, loc, rot=(0, 0, 0), verts=32):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r, radius2=r, depth=depth)
    o = mesh_obj(bm, name, [material], smooth=True)
    o.location = loc; o.rotation_euler = rot
    return o

def text(body, material, size, loc, rot):
    curve = bpy.data.curves.new("Sign", "FONT"); curve.body = body
    curve.size = size; curve.extrude = 0.012; curve.align_x = "CENTER"; curve.align_y = "CENTER"
    o = bpy.data.objects.new("Sign " + body, curve); current.objects.link(o)
    o.data.materials.append(material); o.location = loc; o.rotation_euler = rot
    return o

def boolean(target, cutters, op="DIFFERENCE"):
    for c in cutters:
        m = target.modifiers.new("Cut", "BOOLEAN"); m.operation = op; m.object = c; m.solver = "EXACT"
    bpy.context.view_layer.objects.active = target
    for m in list(target.modifiers):
        if m.type == "BOOLEAN":
            with bpy.context.temp_override(object=target):
                bpy.ops.object.modifier_apply(modifier=m.name)
    for c in cutters:
        bpy.data.objects.remove(c, do_unlink=True)

def sweep(name, material, frame, section, path, closed=False):
    """Sweep a closed 2D section [(a, b)] along a path of (point, side, up) frames -> solid."""
    bm = bmesh.new()
    rings = []
    for p, side, up in path:
        rings.append([bm.verts.new(p + side * a + up * b) for a, b in section])
    n = len(section)
    for j in range(len(rings) - (0 if closed else 1)):
        r0, r1 = rings[j], rings[(j + 1) % len(rings)]
        for i in range(n):
            bm.faces.new((r0[i], r0[(i + 1) % n], r1[(i + 1) % n], r1[i]))
    if not closed:
        bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = mesh_obj(bm, name, [material])
    o.matrix_world = frame
    return o

def strip(name, material, frame, pts, w=0.05, h=0.03):
    """A thin lit strip along local points (z-up section)."""
    path = []
    for i, p in enumerate(pts):
        a = pts[max(0, i - 1)]; b = pts[min(len(pts) - 1, i + 1)]
        t = (b - a).normalized()
        up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((0, 1, 0))
        side = t.cross(up).normalized(); up = side.cross(t).normalized()
        path.append((p, side, up))
    sec = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
    return sweep(name, material, frame, sec, path)

# ------------------------------------------------------------------ module vault (local frame)
# Local frame: u across (-w..w), v along the vault (0..L), z up. Interior is |u| <= w, 0..L.
T_WALL = 0.38

def arch(w, spring, apex, n=2.4, steps=22):
    """Inner arch from (+w, spring) over the apex to (-w, spring)."""
    pts = []
    for i in range(steps + 1):
        t = math.pi * i / steps
        c, s = math.cos(t), math.sin(t)
        pts.append((w * math.copysign(abs(c) ** (2 / n), c), spring + (apex - spring) * abs(s) ** (2 / n)))
    return pts

def section(w, spring, apex, layer=0.12):
    """Inner and outer profile of the printed shell, same parameter per index (for quads).
    Walls carry printed layer beads (outside strongly, inside faintly)."""
    inner, outer = [], []
    walls = [i * layer for i in range(int(spring / layer) + 1)]
    right = [(w, z) for z in walls]
    top = arch(w, spring, apex)
    left = [(-w, z) for z in reversed(walls)]
    path = right + top[1:-1] + left
    for k, (u, z) in enumerate(path):
        wall = abs(abs(u) - w) < 1e-6
        bead = (0.03 if (k % 2 == 0) else 0.0) if wall else 0.0
        inner.append((u - math.copysign(0.006 if k % 2 == 0 and wall else 0.0, u), z))
        # outer: offset outward along the profile normal; walls batter in slightly with height
        if wall:
            lean = 0.06 * z / spring
            outer.append((u + math.copysign(T_WALL + bead - lean, u), z))
        else:
            dx, dz = u, (z - spring) * 1.4
            ln = math.hypot(dx, dz) or 1
            outer.append((u + dx / ln * (T_WALL - 0.06), z + dz / ln * (T_WALL - 0.06)))
    # foundation: drop both outer ends into the ground
    outer[0] = (outer[0][0], -0.3); outer[-1] = (outer[-1][0], -0.3)
    inner[0] = (inner[0][0], -0.3 + 0.0); inner[-1] = (inner[-1][0], -0.3)
    return inner, outer

def vault(name, material, frame, w, L, spring, apex, ext0=None):
    """Closed printed vault from v=-ext to L+ext (ext reaches over the end walls)."""
    inner, outer = section(w, spring, apex)
    ext = T_WALL
    bm = bmesh.new()
    def ring(v, prof):
        return [bm.verts.new((u, v, z)) for u, z in prof]
    e0 = ext if ext0 is None else ext0
    i0, o0 = ring(-e0, inner), ring(-e0, outer)
    i1, o1 = ring(L + ext, inner), ring(L + ext, outer)
    n = len(inner)
    for k in range(n - 1):
        bm.faces.new((i0[k], i1[k], i1[k + 1], i0[k + 1]))       # inner face
        bm.faces.new((o0[k], o0[k + 1], o1[k + 1], o1[k]))       # outer face
        bm.faces.new((i0[k], i0[k + 1], o0[k + 1], o0[k]))       # end rims
        bm.faces.new((i1[k], o1[k], o1[k + 1], i1[k + 1]))
    bm.faces.new((i0[0], o0[0], o1[0], i1[0]))                    # foundation soles
    bm.faces.new((i0[-1], i1[-1], o1[-1], o0[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = mesh_obj(bm, name, [material], smooth=False)
    o.matrix_world = frame
    return o, inner

def end_wall(name, material, frame, w, spring, apex, v0, v1, door=None, window=None):
    """Printed end wall filling the arch between v0 and v1, with a doorway / window cut."""
    prof = [(w + 0.01, -0.3)] + arch(w + 0.01, spring, apex + 0.01) + [(-w - 0.01, -0.3)]
    bm = bmesh.new()
    a = [bm.verts.new((u, v0, z)) for u, z in prof]
    b = [bm.verts.new((u, v1, z)) for u, z in prof]
    bm.faces.new(a); bm.faces.new(list(reversed(b)))
    n = len(prof)
    for k in range(n):
        bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = mesh_obj(bm, name, [material]); o.matrix_world = frame
    cutters = []
    if door:
        width, height = door
        c = fbox("cut", PRINT, (width, (v1 - v0) + 0.4, height + 0.31), frame, (0, (v0 + v1) / 2, (height - 0.31) / 2))
        cutters.append(c)
    if window:
        u, z0, z1, width = window
        c = fbox("cut", PRINT, (width, (v1 - v0) + 0.4, z1 - z0), frame, (u, (v0 + v1) / 2, (z0 + z1) / 2))
        cutters.append(c)
    if cutters:
        bpy.context.view_layer.update()
        boolean(o, cutters)
    return o

def portal(frame, v, facing, width=1.3, height=2.15, label=None, arrow=""):
    """A door surround: a deep chamfered frame, a lined reveal with a lamp in it, bolts, a grated threshold and a lit sign.
    `facing` points out of the room: 1 when the room is on the -v side. (The walls behind the round hub's frames curve in.)"""
    facing = -facing
    f = frame; hub = width == DOOR_W and current is pieces.get("Hub"); t = 0.12; near = 0.27 if hub else 0.13
    sec = [(-0.09, -t), (0.09, -t), (0.09, near - 0.02), (0.07, near), (-0.045, near), (-0.09, near - 0.045)]
    if facing < 0: sec = [(a, -b) for a, b in reversed(sec)]
    hw = width / 2 + 0.09; ch = 0.28
    pts = [Vector((hw, v, 0)), Vector((hw, v, height - ch + 0.09)), Vector((hw - ch, v, height + 0.09)),
           Vector((-hw + ch, v, height + 0.09)), Vector((-hw, v, height - ch + 0.09)), Vector((-hw, v, 0))]
    path = []
    for i, p in enumerate(pts):
        a = pts[max(0, i - 1)]; b = pts[min(len(pts) - 1, i + 1)]; tng = (b - a).normalized()
        side = Vector((0, 1, 0)); up = tng.cross(side).normalized(); path.append((p, up, side))
    o = sweep("Portal frame", METAL, f, sec, path)
    face = v + facing * near
    for s_ in (-1, 1):      # bolts, and a slim lamp down each jamb
        for z in (0.25, 0.75, 1.25, 1.75): fcyl("Portal bolt", BRUSHED, f, 0.013, 0.012, (s_ * (hw + 0.045), face, z), "y", 6)
        fbox("Portal light", AMBER, (0.014, 0.012, height - 0.85), f, (s_ * (hw - 0.02), face + facing * 0.001, height / 2 - 0.05), bevel=0.003)
    # The way through the wall is lined, with a slot where the sliding leaves run.
    deep, door = (1.02, 0.60) if hub else (T_WALL + 0.012, 0.195); inner = width / 2 - 0.012; top = height - 0.012
    for d0, d1 in ((0.0, door - 0.11), (door + 0.11, deep)):
        m, d = v - facing * (d0 + d1) / 2, d1 - d0
        for s_ in (-1, 1):
            fbox("Reveal lining", GREY, (0.024, d, 0.30), f, (s_ * (inner + 0.012), m, 0.15), bevel=0.003); fbox("Reveal lining", PANEL, (0.024, d, top - 0.31), f, (s_ * (inner + 0.012), m, 0.31 + (top - 0.31) / 2), bevel=0.003)
            for z in (0.45, 1.25, 2.05):
                if d > 0.2: fcyl("Reveal bolt", BRUSHED, f, 0.010, 0.006, (s_ * (inner - 0.001), m, z), "x", 8)
        fbox("Reveal lining", PANEL, (width - 0.024, d, 0.024), f, (0, m, top + 0.012), bevel=0.003)
    for q in (-1, 1):       # rubber lips either side of the slot
        for s_ in (-1, 1): fbox("Door lip", PLASTIC, (0.03, 0.014, top), f, (s_ * (inner + 0.010), v - facing * (door + q * 0.103), top / 2), bevel=0.004)
        fbox("Door lip", PLASTIC, (width - 0.03, 0.014, 0.03), f, (0, v - facing * (door + q * 0.103), top + 0.010), bevel=0.004)
    fbox("Threshold", METAL, (width, 0.40, 0.012), f, (0, v, 0.004), bevel=0.003)
    for k in range(-1, 2, 2):
        n = int(width / 0.16)
        for q in range(n): slab_quad(f, (-width / 2 + (q + 0.1) * width / n, v + k * 0.165), width / n * 0.5, 0.05, 0.03, 0.0105, HAZARD)
    if label:
        sv = v + facing * (near - 0.045); body = (arrow + " " + label).strip(); plate_ = max(1.3, 0.115 * len(body) + 0.3)
        fbox("Sign plate", METAL, (plate_, 0.07, 0.3), f, (0, sv, height + 0.42), bevel=0.02)
        ftext(body, CYAN, 0.155, f, (0, sv + facing * 0.036, height + 0.43), (0, facing, 0), fit=plate_ - 0.24)
        fbox("Sign underline", CYAN, (plate_ - 0.24, 0.004, 0.010), f, (0, sv + facing * 0.036, height + 0.315), bevel=0.001)
        for s_ in (-1, 1): fcyl("Sign bolt", BRUSHED, f, 0.012, 0.008, (s_ * (plate_ / 2 - 0.045), sv + facing * 0.037, height + 0.42), "y", 8)
    return o

def slab_quad(f, at, w, d, lean, z, material):
    """One slanted hazard mark lying on the floor."""
    x, y = at; bm = bmesh.new(); bm.faces.new([bm.verts.new((x + a, y + b, z)) for a, b in ((0, -d / 2), (w, -d / 2), (w + lean, d / 2), (lean, d / 2))])
    mesh_obj(bm, "Hazard mark", [material]).matrix_world = f

import random
from mathutils import noise as mnoise

def outline(w, spring, apex, z0, off, n=40):
    """Points (u, z) and outward normals over a vault, from z0 on the right wall over the top to z0 on the left."""
    pts = [(w, z0 + (spring - z0) * i / 6) for i in range(6)] + arch(w, spring, apex, steps=n) + [(-w, spring - (spring - z0) * i / 6) for i in range(1, 7)]
    out = []
    for i, (u, z) in enumerate(pts):
        a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]; t = Vector((b[0] - a[0], b[1] - a[1])).normalized()
        out.append(Vector((u, z)) + Vector((t.y, -t.x)) * off)
    d = [0.0]
    for i in range(1, len(out)): d.append(d[-1] + (out[i] - out[i - 1]).length)
    return out, d

def skin(name, material, frame, w, spring, apex, v0, v1, s0, s1, z0=0.0, off=0.0, thick=0.05, chamfer=0.022, inward=False):
    """A pressed panel lying on a vault: from v0 to v1 along it, and s0 to s1 (0..1) round its outline."""
    base, d = outline(w, spring, apex, z0, off); top, _ = outline(w, spring, apex, z0, off + (-thick if inward else thick)); total = d[-1]
    def at(line, s):
        q = max(0, min(1, s)) * total
        for i in range(1, len(d)):
            if q <= d[i]: k = (q - d[i - 1]) / max(d[i] - d[i - 1], 1e-6); return line[i - 1].lerp(line[i], k)
        return line[-1]
    n = max(1, int((s1 - s0) * total / 0.22)); c = chamfer / total
    bm = bmesh.new(); rows = []
    for line, ins in ((base, 0), (top, 1)):
        a, b = s0 + c * ins, s1 - c * ins; e = chamfer * ins
        rows.append([[bm.verts.new((q.x, v, q.y)) for v in (v0 + e, v1 - e)] for q in (at(line, a + (b - a) * i / n) for i in range(n + 1))])
    lo, hi = rows
    for i in range(n):
        bm.faces.new((hi[i][0], hi[i][1], hi[i + 1][1], hi[i + 1][0]))
        bm.faces.new((lo[i][0], hi[i][0], hi[i + 1][0], lo[i + 1][0])); bm.faces.new((lo[i][1], lo[i + 1][1], hi[i + 1][1], hi[i][1]))
    bm.faces.new((lo[0][0], lo[0][1], hi[0][1], hi[0][0])); bm.faces.new((lo[n][0], hi[n][0], hi[n][1], lo[n][1]))
    # Which way is out: the middle of the top face against the middle of the vault.
    mid = hi[n // 2][0].co; bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.normal_update()
    f0 = min(bm.faces, key=lambda f: (f.calc_center_median() - Vector((mid.x, (v0 + v1) / 2, mid.z))).length)
    away = Vector((mid.x, 0, mid.z - spring * 0.6)) * (-1 if inward else 1)
    if f0.normal.dot(away) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    o = mesh_obj(bm, name, [material]); o.matrix_world = frame; return o

def fcyl(name, material, frame, radius, depth, loc, axis="z", verts=24, r2=None, bevel=0.0):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=radius, radius2=radius if r2 is None else r2, depth=depth)
    if bevel: bmesh.ops.bevel(bm, geom=[e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > 1], offset=bevel, segments=2, affect="EDGES")
    o = mesh_obj(bm, name, [material])
    rot = {"z": Matrix(), "x": Matrix.Rotation(math.pi / 2, 4, "Y"), "y": Matrix.Rotation(math.pi / 2, 4, "X")}[axis]
    o.matrix_world = frame @ Matrix.Translation(loc) @ rot; return o

def fring(name, material, frame, R, r_, loc, axis="z", seg=32, sides=8):
    bm = bmesh.new(); rings = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        rings.append([bm.verts.new(((R + r_ * math.cos(2 * math.pi * k / sides)) * math.cos(a), (R + r_ * math.cos(2 * math.pi * k / sides)) * math.sin(a), r_ * math.sin(2 * math.pi * k / sides))) for k in range(sides)])
    for i in range(seg):
        for k in range(sides): bm.faces.new((rings[i][k], rings[(i + 1) % seg][k], rings[(i + 1) % seg][(k + 1) % sides], rings[i][(k + 1) % sides]))
    o = mesh_obj(bm, name, [material])
    rot = {"z": Matrix(), "x": Matrix.Rotation(math.pi / 2, 4, "Y"), "y": Matrix.Rotation(math.pi / 2, 4, "X")}[axis]
    o.matrix_world = frame @ Matrix.Translation(loc) @ rot; return o

def pipe(name, material, frame, pts, radius=0.05, sides=10):
    pts = [Vector(p) for p in pts]
    # round the corners
    path_ = [pts[0]]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        k = min(0.22, (b - a).length / 2.2, (c - b).length / 2.2); p0, p1 = b + (a - b).normalized() * k, b + (c - b).normalized() * k
        for i in range(5): t = i / 4; path_.append(p0 * (1 - t) ** 2 + b * 2 * t * (1 - t) + p1 * t * t)
    path_.append(pts[-1]); fr = []
    side = None
    for i, q in enumerate(path_):
        t = (path_[min(len(path_) - 1, i + 1)] - path_[max(0, i - 1)]).normalized()
        if side is None: side = t.orthogonal().normalized()
        side = (side - t * side.dot(t)).normalized(); fr.append((q, side, t.cross(side)))
    return sweep(name, material, frame, [(radius * math.cos(2 * math.pi * k / sides), radius * math.sin(2 * math.pi * k / sides)) for k in range(sides)], fr)

def ftext(body, material, size, frame, loc, face, fit=None):
    """Raised lettering on a wall, read from the side `face` points to (a unit vector in the frame)."""
    f = Vector(face); up = Vector((0, 0, 1)); right = up.cross(f)
    m = Matrix((right, up, f)).transposed().to_4x4(); t = text(body, material, size, (0, 0, 0), (0, 0, 0))
    t.matrix_world = frame @ Matrix.Translation(loc) @ m
    if fit:
        bpy.context.view_layer.update()
        if t.dimensions.x > fit: t.data.size *= fit / t.dimensions.x
    return t

def bank(frame, w, v0, v1, seed, height=0.75, reach=1.7, side=1):
    """Soil heaped against a wall: uneven, steepest at the wall, running out into the ground."""
    bm = bmesh.new(); nv = max(4, int((v1 - v0) / 0.45)); rows = []
    for i in range(nv + 1):
        v = v0 + (v1 - v0) * i / nv; end = min(1, min(i, nv - i) / 2.0 + 0.12)
        k = 0.65 + 0.55 * mnoise.noise(Vector((v * 0.45, seed * 7.3, 0))) + 0.18 * mnoise.noise(Vector((v * 1.7, seed * 3.1, 4)))
        rows.append([bm.verts.new((side * (w + reach * (0.75 + 0.5 * k) * q), v + 0.1 * mnoise.noise(Vector((v, q * 3, seed))), -0.42 + (height * k * end + 0.17) * (1 - q) ** 1.7 + 0.03 * mnoise.noise(Vector((v * 3, q * 5, seed)))))
                     for q in (0, 0.12, 0.28, 0.48, 0.72, 1.0)])
    for i in range(nv):
        for j in range(5): bm.faces.new((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.normal_update()
    if sum(f.normal.z for f in bm.faces) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    o = mesh_obj(bm, "Soil bank", [BANK]); o.matrix_world = frame; return o

INTERIORS = os.environ.get("MARS_ROOMS", ROOT + "/tools/blender/interiors")
exec(compile(open(INTERIORS + "/kit.py").read(), INTERIORS + "/kit.py", "exec"), globals())

def room(name):
    """The build function of interiors/<name>.py, run with everything in this file and the kit at hand."""
    path = INTERIORS + "/%s.py" % name; space = dict(globals()); exec(compile(open(path).read(), path, "exec"), space); return space["build"]

def bays(L):
    """Rib positions along a module, and the clear spans between them."""
    n = max(2, round(L / 1.7)); return [0.12 + (L - 0.24) * r / n for r in range(n + 1)]

def arch_height(w, spring, apex, u, n=2.4):
    return spring + (apex - spring) * max(0.0, 1 - abs(u / w) ** n) ** (1 / n)

def porthole(f, side, u, v, z, R=0.36):
    x = side * u
    fring("Window rim", METAL, f, R + 0.045, 0.06, (x, v, z), "x", 32, 10)
    fcyl("Window glass", GLASS, f, R + 0.02, 0.03, (x - side * 0.005, v, z), "x", 32)
    for k in range(8):
        a = 2 * math.pi * (k + 0.5) / 8; fcyl("Bolt", STEEL, f, 0.014, 0.03, (x + side * 0.055, v + math.cos(a) * (R + 0.045), z + math.sin(a) * (R + 0.045)), "x", 6)
    # A hood against the dust
    bm = bmesh.new(); rows = []
    for i in range(13):
        a = math.radians(18 + 144 * i / 12); c, s_ = math.cos(a), math.sin(a)
        rows.append([bm.verts.new((q, v + c * (R + d), z + s_ * (R + d))) for q, d in ((x - side * 0.02, 0.10), (x + side * 0.20, 0.13), (x + side * 0.20, 0.16), (x - side * 0.02, 0.15))])
    for i in range(12):
        for j in range(4): bm.faces.new((rows[i][j], rows[i][(j + 1) % 4], rows[i + 1][(j + 1) % 4], rows[i + 1][j]))
    bm.faces.new(rows[0]); bm.faces.new(rows[-1][::-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh_obj(bm, "Window hood", [HULL2]).matrix_world = f

def module_exterior(frame, w, L, spring, apex, name, side_label=None):
    f = frame; ow = w + T_WALL; oa = apex + T_WALL; accent, _, number = ACCENT[name]; glassy = name == "Greenhouse"; big = name == "Utilities"
    vs = bays(L + 0.5); vs = [v - 0.25 for v in vs]; n = len(vs) - 1; band = 1 if n > 3 else 0; rnd = random.Random(len(name) * 7)
    for i, (a, b) in enumerate(zip(vs, vs[1:])):
        a_, b_ = a + 0.10, b - 0.10; paint = accent if i == band else HULL
        cuts = (0.0, 0.16, 0.36, 0.64, 0.84, 1.0) if not glassy else (0.0, 0.17)
        for k, (s0, s1) in enumerate(zip(cuts, cuts[1:])):
            m = paint if paint is accent else (HULL2 if rnd.random() < 0.16 else HULL)
            skin("Hull panel", m, f, ow, spring, oa, a_, b_, s0 + 0.004, s1 - 0.004, z0=0.55, off=0.05, thick=0.05)
        if glassy: skin("Hull panel", paint if paint is accent else HULL, f, ow, spring, oa, a_, b_, 0.834, 0.996, z0=0.55, off=0.05, thick=0.05)
        if i == band and b - a > 0.8 and not glassy:   # a second, thin stripe beside the bold one
            skin("Hull stripe", accent, f, ow, spring, oa, b + 0.16, b + 0.30, 0.004, 0.996, z0=0.55, off=0.095, thick=0.012, chamfer=0.004)
        for side in (-1, 1):
            if i != band and not (big and i == n - 1) and (i + (side > 0)) % 2 == 0: porthole(f, side, ow + 0.12, (a + b) / 2, 1.62 if not big else 2.2, 0.36 if not big else 0.5)
    # Frames between the panels, each standing on a strut with a wide foot.
    prof = arch(ow + 0.06, spring, oa + 0.06, steps=36)
    for i, vv in enumerate(vs):
        pts = [Vector((ow + 0.06, vv, 0.2))] + [Vector((u, vv, z)) for u, z in prof] + [Vector((-ow - 0.06, vv, 0.2))]
        path = []
        for k, p in enumerate(pts):
            a = pts[max(0, k - 1)]; b = pts[min(len(pts) - 1, k + 1)]; t = (b - a).normalized(); sd = Vector((0, 1, 0)); path.append((p, sd, t.cross(sd).normalized()))
        sweep("Hull frame", METAL, f, [(-0.07, -0.02), (0.07, -0.02), (0.05, 0.075), (-0.05, 0.075)], path)
        for side in (-1, 1):
            if i % 2 and 0 < i < n: continue
            top, foot = 1.25 if not big else 2.0, 0.85 if not big else 1.15
            bm = bmesh.new(); th = 0.13
            ps = [(0.05, top + 0.25), (0.20, top + 0.12), (foot, -0.12), (foot - 0.20, -0.12), (0.05, top - 0.35)]
            A = [bm.verts.new((side * (ow + x), vv - th, z)) for x, z in ps]; B = [bm.verts.new((side * (ow + x), vv + th, z)) for x, z in ps]
            bm.faces.new(A); bm.faces.new(B[::-1])
            for q in range(5): bm.faces.new((A[q], A[(q + 1) % 5], B[(q + 1) % 5], B[q]))
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.02, segments=2, affect="EDGES")
            mesh_obj(bm, "Buttress", [HULL2]).matrix_world = f
            fcyl("Strut piston", STEEL, f, 0.05, 0.36, (side * (ow + foot - 0.12), vv, -0.12), "z", 14)
            fcyl("Strut foot", METAL, f, 0.30, 0.10, (side * (ow + foot - 0.12), vv, -0.24), "z", 20, 0.2, 0.012)
            fbox("Strut mark", OCHRE, (0.02, 0.18, 0.10), f, (side * (ow + foot * 0.62 + 0.10), vv, (top + 0.12) * 0.40), rot=(0, side * math.atan2(foot - 0.2, top + 0.24), 0), bevel=0.003)
    # Services along the foot of the wall.
    for side in (-1, 1):
        for k, (r_, m) in enumerate(((0.055, STEEL), (0.035, accent), (0.03, METAL))):
            pipe("Service pipe", m, f, [(side * (ow + 0.16 + 0.10 * (k % 2)), 0.3, 0.30 + k * 0.13), (side * (ow + 0.16 + 0.10 * (k % 2)), L - 0.3, 0.30 + k * 0.13)], r_, 10)
        for a, b in zip(vs, vs[1:]): fbox("Pipe clamp", METAL, (0.26, 0.05, 0.42), f, (side * (ow + 0.17), (a + b) / 2 + 0.3, 0.42), bevel=0.01)
        if not glassy or True: bank(f, ow + 0.05, 0.1, L - 0.1, w * 3 + side, 0.62 if not big else 0.8, 1.5, side)
    # Roof kit
    if not glassy:
        fbox("Roof walkway", METAL, (0.7, L - 0.3, 0.07), f, (0, L / 2, oa + 0.20)); 
        for v in vs[1:-1]: fbox("Walkway stand", STEEL, (0.5, 0.05, 0.14), f, (0, v, oa + 0.11))
    if name == "Storage":        # heat has to go somewhere: pale radiators stand edge-on to the ground
        for k in range(4):
            v = 1.1 + k * (L - 2.2) / 3
            for side in (-1, 1):
                rot = (0, side * math.radians(-32), 0); fbox("Radiator", HULL, (1.5, 1.25, 0.05), f, (side * 1.35, v, oa + 0.42), rot=rot, bevel=0.012)
                for q in range(6): fbox("Radiator fin", HULL2, (1.4, 0.018, 0.045), f, (side * 1.33, v - 0.5 + q * 0.2, oa + 0.465), rot=rot, bevel=0.0001)
                pipe("Radiator pipe", METAL, f, [(side * 0.75, v, oa + 0.02), (side * 0.75, v, oa + 0.13)], 0.03, 8)
    if big:
        for k in range(5):
            v = 1.4 + k * (L - 2.8) / 4
            for side in (-1, 1):
                rot = (0, side * math.radians(16), 0); fbox("Solar frame", STEEL, (2.0, 2.2, 0.04), f, (side * 1.75, v, oa + 0.17), rot=rot)
                for a in range(3):
                    for b in range(2): fbox("Solar cell", SOLAR, (0.58, 1.02, 0.02), f, (side * 1.75 + (a - 1) * 0.63 * math.cos(rot[1]), v - 0.53 + b * 1.06, oa + 0.20 - (a - 1) * 0.63 * math.sin(rot[1])), rot=rot, bevel=0.004)
        fbox("Air unit", HULL2, (1.3, 1.0, 0.6), f, (0, L * 0.5 + 0.0, oa + 0.52), bevel=0.05); fring("Air fan", METAL, f, 0.34, 0.03, (0, L * 0.5, oa + 0.83), "z", 28, 6)
    # Running lamps at the four corners, and the numeral.
    for v in (vs[0], vs[-1]):
        for side in (-1, 1): fbox("Corner lamp", AMBER, (0.05, 0.10, 0.05), f, (side * (ow + 0.16), v, spring - 0.05), bevel=0.012)
    b0, b1 = vs[band], vs[band + 1]; mid = (b0 + b1) / 2
    for side in (-1, 1):
        ftext(number, HULL, 1.25 if not big else 2.0, f, (side * (ow + 0.105), mid, 1.55 if not big else 2.35), (side, 0, 0), fit=b1 - b0 - 0.5)
        if side_label:
            lv = (vs[band + 1] + vs[band + 2]) / 2 if n > 3 else mid; z = spring - 0.05 if not big else 1.25
            fbox("Label plate", METAL, (0.035, vs[band + 2] - vs[band + 1] - 0.34 if n > 3 else 1.0, 0.26), f, (side * (ow + 0.115), lv, z)) 
            ftext(side_label, CYAN, 0.17, f, (side * (ow + 0.135), lv, z), (side, 0, 0), fit=1.1)
    # A heavy flange round each end.
    for vv in (-T_WALL - 0.06, L + T_WALL + 0.06):
        pts = [Vector((ow + 0.05, vv, -0.2))] + [Vector((u, vv, z)) for u, z in arch(ow + 0.05, spring, oa + 0.05, steps=36)] + [Vector((-ow - 0.05, vv, -0.2))]; path = []
        for k, p in enumerate(pts):
            a = pts[max(0, k - 1)]; b = pts[min(len(pts) - 1, k + 1)]; t = (b - a).normalized(); sd = Vector((0, 1, 0)); path.append((p, sd, t.cross(sd).normalized()))
        sweep("End flange", HULL2, f, [(-0.08, -0.24), (0.08, -0.24), (0.08, 0.06), (0.05, 0.09), (-0.05, 0.09), (-0.08, 0.06)], path)

def end_cladding(f, w, L, spring, apex, name, labels):
    """Hull panels on the outside of the end walls, cut to the arch, with the numeral on the coloured one."""
    accent, _, number = ACCENT[name]; ow = w + T_WALL - 0.12; oa = apex + T_WALL - 0.12
    for which, v, face in ((0, -T_WALL, -1), (1, L + T_WALL, 1)):
        if labels[which] == "COMMAND-01": continue       # a tunnel joins here
        clear = 1.25 if name == "Airlock" else (GARAGE_DOOR[0] / 2 + 0.72 if name == "Utilities" else (1.0 if name == "Storage" else 0.0)); low = {"Airlock": 2.75, "Utilities": 4.75, "Storage": 2.2, "Greenhouse": 0}[name]
        n = max(4, round(2 * ow / 1.25)); n += n % 2; step = 2 * ow / n; painted = n - 1 if name in ("Utilities", "Airlock") else (n // 2 if name == "Greenhouse" else 1)
        for i in range(n):
            u0, u1 = -ow + i * step + 0.025, -ow + (i + 1) * step - 0.025
            tops = [(u0 + (u1 - u0) * k / 6, arch_height(ow + 0.02, spring, oa, u0 + (u1 - u0) * k / 6) - 0.05) for k in range(7)]
            spans = [(0.5, None)]
            if u1 > -clear and u0 < clear:
                spans = [(low, None)] + ([(0.5, 0.86)] if name == "Storage" else [])
            for z0, z1 in spans:
                top = [(u, min(z, z1) if z1 else z) for u, z in tops]
                if max(z for _, z in top) - z0 < 0.25: continue
                quad = [(u0, z0), (u1, z0)] + [(u, max(z, z0 + 0.02)) for u, z in reversed(top)]
                bm = bmesh.new(); va, vb = v - face * 0.02, v + face * 0.055
                A = [bm.verts.new((u, va, z)) for u, z in quad]; B = [bm.verts.new((u, vb, z)) for u, z in quad]
                bm.faces.new(A); bm.faces.new(B[::-1]); m = len(quad)
                for k in range(m): bm.faces.new((A[k], A[(k + 1) % m], B[(k + 1) % m], B[k]))
                bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bmesh.ops.bevel(bm, geom=[e for e in bm.edges if e.calc_face_angle(0) > 0.6], offset=0.014, segments=2, affect="EDGES")
                mesh_obj(bm, "Hull panel", [accent if i == painted else (HULL2 if (i * 5 + n) % 4 == 0 else HULL)]).matrix_world = f
            if i == painted: ftext(number, HULL, 1.0, f, ((u0 + u1) / 2, v + face * 0.062, 1.7 if name != "Greenhouse" else 2.0), (0, face, 0), fit=u1 - u0 - 0.12)

def porch(f, w, L):
    """The front door outside: a canopy on struts, a lamp, a number, two suit ports to one side, rails down the ramp."""
    v = L + T_WALL; accent = OCHRE
    fbox("Canopy", HULL, (3.3, 1.25, 0.16), f, (0, v + 0.62, 2.86), rot=(math.radians(-5), 0, 0), bevel=0.05); fbox("Canopy edge", accent, (3.34, 0.07, 0.2), f, (0, v + 1.24, 2.80), rot=(math.radians(-5), 0, 0), bevel=0.02)
    fbox("Canopy lamp", WARM, (1.5, 0.22, 0.03), f, (0, v + 0.8, 2.765), rot=(math.radians(-5), 0, 0), bevel=0.008)
    for side in (-1, 1):
        pipe("Canopy strut", STEEL, f, [(side * 1.45, v + 0.05, 2.1), (side * 1.5, v + 0.95, 2.78)], 0.035)
        pipe("Ramp rail", STEEL, f, [(side * 1.72, v + 0.25, 0.0), (side * 1.72, v + 0.25, 0.98), (side * 1.72, v + 1.3, 0.98), (side * 1.72, v + 4.2, 0.74), (side * 1.72, v + 4.2, -0.3)], 0.028)
        pipe("Ramp rail", STEEL, f, [(side * 1.72, v + 0.25, 0.52), (side * 1.72, v + 1.3, 0.52), (side * 1.72, v + 4.2, 0.28)], 0.018)
        pipe("Ramp post", STEEL, f, [(side * 1.72, v + 2.0, -0.2), (side * 1.72, v + 2.0, 0.92)], 0.024)
    fbox("Boot grate", METAL, (1.9, 0.9, 0.03), f, (0, v + 0.65, 0.016))
    for k in range(8): fbox("Grating", RUBBER, (1.8, 0.03, 0.012), f, (0, v + 0.28 + k * 0.105, 0.036), bevel=0.0001)

def frame_for(rect, along_x):
    """Local frame whose v runs along the vault axis. Returns (frame, w, L)."""
    x0, z0, x1, z1 = rect
    if along_x:   # v along +x, u along -y (right-handed: u = v x z ... keep u = -Y)
        m = Matrix(((0, 1, 0, x0), (-1, 0, 0, (z0 + z1) / 2), (0, 0, 1, 0), (0, 0, 0, 1)))
        return m, (z1 - z0) / 2, x1 - x0
    m = Matrix(((1, 0, 0, (x0 + x1) / 2), (0, 1, 0, z0), (0, 0, 1, 0), (0, 0, 0, 1)))
    return m, (x1 - x0) / 2, z1 - z0

# ------------------------------------------------------------------ the plan
SPRING, APEX = 2.45, 3.55
DOOR_W, DOOR_H = 2.0, 2.4
GARAGE_DOOR = (5.0, 3.6)      # the hangar's outer door: the rover (3.45 m wide, 2.45 m tall) drives through
# name: rect, along_x, doors at v0 / v1 (label shown inside above it), extra
MODULES = {
    "Storage":    ((-16, -4, -7.5, 4), True, (None, "COMMAND-01"), "RESOURCES-02"),
    "Utilities":  ((7.5, -5.5, 21, 5.5), True, ("COMMAND-01", "GARAGE DOOR"), "GARAGE-03"),
    "Greenhouse": ((-3.5, -18, 3.5, -7), False, (None, "COMMAND-01"), "GREENHOUSE-04"),
    "Airlock":    ((-1.7, 13.25, 1.7, 16.75), False, ("COMMAND-01", "EXIT"), "AIRLOCK-05"),
}

def slab(name, material, frame, quad, v0, v1):
    """A flat prism from a (u, z) outline, between v0 and v1, in a module's frame (hazard stripes)."""
    bm = bmesh.new()
    a = [bm.verts.new((u, v0, z)) for u, z in quad]; b = [bm.verts.new((u, v1, z)) for u, z in quad]
    bm.faces.new(a); bm.faces.new(list(reversed(b)))
    for k in range(len(quad)):
        bm.faces.new((a[k], a[(k + 1) % len(quad)], b[(k + 1) % len(quad)], b[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = mesh_obj(bm, name, [material]); o.matrix_world = frame
    return o

def hangar(f, w, L):
    """The garage's grand door outside (a deep gunmetal portal with hazard-striped jambs, beacons, a
    light bar and a big GARAGE-03 sign) and the hangar floor inside (parking bay, charging pylon). The roll-up door itself is the game's (MarsWorldTasks)."""
    dw, dh = GARAGE_DOOR
    vo = L + T_WALL                     # outer face of the end wall
    jw, depth = 0.6, 0.7                # jamb width, how far the portal stands proud
    hw = dw / 2
    for side in (-1, 1):
        u = side * (hw + jw / 2)
        fbox("Hangar jamb", METAL, (jw, depth, dh + 0.9), f, (u, vo + depth / 2, (dh + 0.9) / 2), bevel=0.03)
        for k in range(9):   # diagonal amber and black chevrons on the jamb's face
            z = 0.15 + k * 0.42
            quad = [(u - jw / 2 + 0.04, z), (u + jw / 2 - 0.04, z + 0.2), (u + jw / 2 - 0.04, z + 0.4), (u - jw / 2 + 0.04, z + 0.2)]
            if side < 0: quad = [(2 * u - q[0], q[1]) for q in reversed(quad)]
            slab("Hangar chevron", HAZARD, f, quad, vo + depth, vo + depth + 0.015)
        fbox("Hangar beacon base", METAL, (0.3, 0.3, 0.12), f, (u, vo + depth / 2, dh + 0.96))
        cylinder_f = fbox("Hangar beacon", AMBER, (0.18, 0.18, 0.22), f, (u, vo + depth / 2, dh + 1.13), bevel=0.06)
        fbox("Hangar jamb light", AMBER, (0.03, 0.03, dh - 0.2), f, (side * (hw + 0.02), vo + depth - 0.05, dh / 2))
    fbox("Hangar header", ORANGE, (dw + 2 * jw + 0.4, depth + 0.1, 0.9), f, (0, vo + (depth + 0.1) / 2, dh + 0.45), bevel=0.03)
    fbox("Hangar light bar", WARM, (dw - 0.6, 0.06, 0.06), f, (0, vo + depth + 0.07, dh + 0.06))
    fbox("Hangar sign plate", RUBBER, (3.6, 0.04, 0.6), f, (0, vo + depth + 0.07, dh + 0.47))
    rot = f.to_euler(); rot.x += math.radians(90); rot.z += math.radians(180)
    text("GARAGE-03", AMBER, 0.46, f @ Vector((0, vo + depth + 0.1, dh + 0.47)), rot)
    for side in (-1, 1):   # amber guide lights out onto the apron
        for k in range(4):
            fbox("Apron light", AMBER, (0.25, 0.08, 0.02), f, (side * (hw - 0.2), vo + depth + 0.6 + k * 1.2, 0.01))

def build_module(name, rect, along_x, labels, tag):
    piece(name)
    f, w, L = frame_for(rect, along_x)
    spring, apex = SPRING, APEX
    if name == "Airlock": spring, apex = 2.3, 3.0
    if name == "Greenhouse": apex = 3.9
    if name == "Utilities": spring, apex = 3.6, 5.6   # the hangar: tall enough to feel like one
    shell, _ = vault(name + " shell", PRINT, f, w, L, spring, apex)
    shell.data.materials.append(PRINT_IN)
    # inner faces get the interior material: faces whose normal points to the axis
    inv = f.inverted()
    for p in shell.data.polygons:
        c = p.center
        if abs(c.x) < w + 0.02 and c.z > -0.25 and -0.05 < c.y < L + 0.05 and (abs(c.x) < w + 0.02):
            p.material_index = 1
    ends = []
    for which, (v0, v1) in enumerate(((-T_WALL, 0.0), (L, L + T_WALL))):
        lab = labels[which]
        door = (DOOR_W, DOOR_H) if lab else None
        if name == "Utilities" and which == 1: door = GARAGE_DOOR   # wide enough for the rover
        window = None
        if door is None and name != "Greenhouse":   # the greenhouse's back wall holds the tool shed
            window = (0.0, 1.0, 2.0, 1.6)
        ends.append(end_wall(name + " end", PRINT, f, w, spring, apex, v0, v1, door, window))
        if door:
            facing = -1 if which == 0 else 1
            vv = v0 if which == 0 else v1
            portal(f, 0.0 if which == 0 else L, facing, width=door[0], height=door[1], label=lab)
        if window:
            vv = (v0 + v1) / 2
            fbox("Window glass", GLASS, (1.6, 0.04, 1.0), f, (0, vv, 1.5))
            fbox("Window frame", METAL, (1.75, T_WALL + 0.06, 0.08), f, (0, vv, 0.98))
            fbox("Window frame", METAL, (1.75, T_WALL + 0.06, 0.08), f, (0, vv, 2.02))
    room({"Utilities": "garage"}.get(name, name.lower()))(f, w, L, spring, apex, labels)
    module_exterior(f, w, L, spring, apex, name, side_label=tag)
    end_cladding(f, w, L, spring, apex, name, labels)
    if name == "Greenhouse":
        # The vault above the springline is glass, held by printed arches outside.
        shell.data.materials.append(GREEN_GLASS)
        for p in shell.data.polygons:
            if p.center.z > spring + 0.15 and -0.05 < p.center.y < L + 0.05:
                p.material_index = 2
        nrib = int(L / 1.4)
        for r in range(nrib + 1):
            vv = 0.1 + (L - 0.2) * r / nrib
            prof = arch(w + T_WALL - 0.02, spring, apex + T_WALL - 0.02, steps=22)
            pts = [Vector((u, vv, z)) for u, z in prof]
            path = []
            for i, p_ in enumerate(pts):
                a_ = pts[max(0, i - 1)]; b_ = pts[min(len(pts) - 1, i + 1)]
                tng = (b_ - a_).normalized(); side_ = Vector((0, 1, 0)); out = tng.cross(side_).normalized()
                path.append((p_, side_, out))
            sweep("Glass arch", HULL, f, [(-0.08, 0.0), (0.08, 0.0), (0.08, 0.14), (-0.08, 0.14)], path)
    if name == "Utilities":
        hangar(f, w, L)
    if name == "Airlock":
        porch(f, w, L)
    return shell

for name, (rect, along_x, labels, tag) in MODULES.items():
    if not ONLY or name in ONLY: build_module(name, rect, along_x, labels, tag)

# ------------------------------------------------------------------ tunnels (manifold, flat floor)
TW, TS, TA = 1.5, 2.4, 3.0        # half width, springline, apex inside

def tunnel(i, along_x, a, b):
    piece("Tunnel%d" % i)
    lo, hi = min(a, b), max(a, b)
    if along_x:
        f = Matrix(((0, 1, 0, lo), (-1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
    else:
        f = Matrix(((1, 0, 0, 0), (0, 1, 0, lo), (0, 0, 1, 0), (0, 0, 0, 1)))
    L = hi - lo
    global T_WALL
    keep = T_WALL; T_WALL = 0.28
    o, _ = vault("Tunnel tube", PRINT, f, TW, L - 2 * 0.28, TS, TA)
    o.matrix_world = f @ Matrix.Translation((0, 0.28, 0))
    T_WALL = keep
    room("tunnel")(f, TW, L, TS, TA, i)
    # Outside: a flexible sleeve of rubber folds between two bolted collars.
    folds_ = max(4, int(L / 0.26))
    for r in range(folds_ + 1):
        vv = 0.30 + (L - 0.60) * r / folds_; end = r in (0, folds_)
        prof = arch(TW + 0.32, TS, TA + 0.3, steps=20)
        pts = [Vector((TW + 0.32, vv, -0.2))] + [Vector((u, vv, z)) for u, z in prof] + [Vector((-TW - 0.32, vv, -0.2))]; path = []
        for k, p in enumerate(pts):
            a_ = pts[max(0, k - 1)]; b_ = pts[min(len(pts) - 1, k + 1)]
            tng = (b_ - a_).normalized(); side_ = Vector((0, 1, 0)); path.append((p, side_, tng.cross(side_).normalized()))
        if end: sweep("Tunnel collar", HULL, f, [(-0.13, -0.05), (0.13, -0.05), (0.13, 0.12), (0.10, 0.15), (-0.10, 0.15), (-0.13, 0.12)], path)
        else: sweep("Tunnel sleeve", RUBBER if r % 4 else METAL, f, [(-0.13, -0.05), (0.13, -0.05), (0.05, 0.075), (-0.05, 0.075)], path)
    for side in (-1, 1): pipe("Service pipe", STEEL, f, [(side * (TW + 0.55), -0.1, 0.35), (side * (TW + 0.55), L + 0.1, 0.35)], 0.05, 10)

T_ = 0.38
HUB_R_IN = 5.2
TUNNELS = [
    (True, -7 - T_, -HUB_R_IN - 0.3), (True, -14.5 - T_, -12 - T_ + 0.76), (True, -22 - T_ + 0.76, -19.5 - T_),
    (True, HUB_R_IN + 0.3, 7 + T_), (True, 12 + T_, 14.5 - T_),
    (False, -7 + T_, -HUB_R_IN - 0.3), (False, HUB_R_IN + 0.3, 7 - T_),
]
TUNNELS = [  # wall outer face to wall outer face: storage, utilities, greenhouse, airlock
    (True, -7.5 + T_, -HUB_R_IN - 0.2), (True, HUB_R_IN + 0.2, 7.5 - T_),
    (False, -7 + T_, -HUB_R_IN - 0.2), (False, HUB_R_IN + 0.2, 13.25 - T_),
]
for i, (ax, a, b) in enumerate(TUNNELS):
    if not ONLY or "Tunnel%d" % i in ONLY: tunnel(i, ax, a, b)

if "DoorLeaf" in ONLY:      # the sliding doors' leaf, exported in a run of its own (it stands at the origin)
    piece("DoorLeaf"); room("door_leaf")()

# ------------------------------------------------------------------ hub (MARSHA double shell)
piece("Hub")
H_TOP, R_BASE, R_TOP = 9.2, 6.05, 2.3

def shell_radius(z):
    t = (z - 0.45) / (H_TOP - 0.45)
    return R_TOP + (R_BASE - R_TOP) * (1 - min(1, max(0, t)) ** 2.2) ** 0.5

IN_SPRING, IN_TOP, IN_R_TOP = 3.0, 8.7, 1.9
def inner_radius(z):
    if z <= IN_SPRING: return HUB_R_IN
    t = (z - IN_SPRING) / (IN_TOP - IN_SPRING)
    return IN_R_TOP + (HUB_R_IN - IN_R_TOP) * (1 - t ** 1.8) ** 0.5

def lathe_closed(name, outer, inner, materials, steps=160):
    """Closed solid of revolution from an outer profile (bottom->top) and inner (top->bottom)."""
    prof = outer + inner
    bm = bmesh.new()
    rings = [[bm.verts.new((r * math.cos(2 * math.pi * i / steps), r * math.sin(2 * math.pi * i / steps), z)) for r, z in prof]
             for i in range(steps)]
    n = len(prof)
    for i in range(steps):
        r0, r1 = rings[i], rings[(i + 1) % steps]
        for j in range(n):
            f = bm.faces.new((r0[j], r1[j], r1[(j + 1) % n], r0[(j + 1) % n]))
            f.material_index = 0 if j < len(outer) - 1 else 1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_obj(bm, name, materials, smooth=True)

outer = [(R_BASE + 0.04, -0.3)]
for i in range(73):
    z = 0.45 + i / 72 * (H_TOP - 0.45)
    outer.append((shell_radius(z) + (0.04 if i % 2 == 0 else 0.0), z))
inner = []
zs = [IN_TOP] + [IN_TOP - (IN_TOP - IN_SPRING) * k / 48 for k in range(1, 49)] + [IN_SPRING - k * 0.12 for k in range(1, int(IN_SPRING / 0.12) + 1)] + [-0.3]
for z in zs:
    bead = 0.012 if (len(inner) % 2 == 0 and 0.3 < z < IN_TOP - 0.3) else 0.0
    inner.append(((inner_radius(max(z, 0)) if z >= 0 else HUB_R_IN) + bead, z))
# close the oculus: the outer top meets the inner top through a ring
hub = lathe_closed("Hub shell", outer, inner, [PRINT, PRINT_IN])
# Four portals through the double wall (manifold now, so the cut is clean).
cut = []
for k in range(4):
    a = k * math.pi / 2
    c = box("cut", PRINT, (DOOR_W, 1.4, DOOR_H + 0.31), (math.cos(a) * 5.75, math.sin(a) * 5.75, (DOOR_H - 0.31) / 2), rot=(0, 0, a + math.pi / 2))
    cut.append(c)
bpy.context.view_layer.update()
boolean(hub, cut)
# A ring of 12 glass panels high in the dome, between the ribs, above the window ribbon.
WIN_Z0, WIN_Z1, WIN_W, WIN_N = 6.35, 8.1, 1.3, 12
cut = []
for k in range(WIN_N):
    a = k * 2 * math.pi / WIN_N
    cut.append(box("cut", PRINT, (WIN_W, 3.4, WIN_Z1 - WIN_Z0), (math.cos(a) * 4.6, math.sin(a) * 4.6, (WIN_Z0 + WIN_Z1) / 2), rot=(0, 0, a + math.pi / 2)))
bpy.context.view_layer.update()
boolean(hub, cut)
for k in range(WIN_N):
    a = k * 2 * math.pi / WIN_N
    bm = bmesh.new(); rows = []
    for i in range(9):
        z = WIN_Z0 - 0.1 + (WIN_Z1 - WIN_Z0 + 0.2) * i / 8
        r = shell_radius(z) - 0.06; h = (WIN_W / 2 + 0.12) / r
        rows.append([bm.verts.new((r * math.cos(a + h * j), r * math.sin(a + h * j), z)) for j in (-1, 0, 1)])
    for i in range(8):
        for j in range(2):
            bm.faces.new((rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]))
    mesh_obj(bm, "Dome glass", [DOME_GLASS], smooth=True)
    # Gunmetal border round each opening, outside and in, hugging the shell.
    rad, tan = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
    for R, off in ((shell_radius, 0.04), (inner_radius, -0.04)):
        at = lambda t, z: rad * ((R(z) + off) ** 2 - t * t) ** 0.5 + tan * t + Vector((0, 0, z))
        e, hw = 0.07, WIN_W / 2 + 0.07
        for t in (-hw, hw):
            strip("Dome window frame", METAL, Matrix.Identity(4), [at(t, WIN_Z0 - e + (WIN_Z1 - WIN_Z0 + 2 * e) * i / 8) for i in range(9)], 0.14, 0.07)
        for z in (WIN_Z0 - e, WIN_Z1 + e):
            strip("Dome window frame", METAL, Matrix.Identity(4), [at(-hw - e + 2 * (hw + e) * i / 6, z) for i in range(7)], 0.14, 0.07)

# Exterior kit kept from v1 (the part you liked): deck, window ribbon, light spines, halo, mast.
def ringmesh(name, material, R, r, z, seg=128):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=seg, minor_segments=8, location=(0, 0, z))
    o = bpy.context.object; o.name = name; o.data.materials.append(material)
    return link(o)

def lathe(profile, name, material, steps=160):
    bm = bmesh.new()
    rings_ = [[bm.verts.new((r * math.cos(2 * math.pi * i / steps), r * math.sin(2 * math.pi * i / steps), z)) for r, z in profile]
              for i in range(steps)]
    for i in range(steps):
        r0, r1 = rings_[i], rings_[(i + 1) % steps]
        for j in range(len(profile) - 1):
            bm.faces.new((r0[j], r1[j], r1[j + 1], r0[j + 1]))
    return mesh_obj(bm, name, [material], smooth=True)

DECK_Z = 4.8
R0 = shell_radius(DECK_Z)
lathe([(R0 - 0.1, DECK_Z), (R0 + 0.75, DECK_Z), (R0 + 0.75, DECK_Z + 0.1), (R0 - 0.1, DECK_Z + 0.1), (R0 - 0.1, DECK_Z)], "Walkway deck", METAL)
for k in range(12):
    a = math.radians(k * 30 + 15); box("Deck lamp", WARM, (0.10, 0.22, 0.05), (math.cos(a) * (R0 + 0.55), math.sin(a) * (R0 + 0.55), DECK_Z - 0.03), rot=(0, 0, a), bevel=0.012)
ringmesh("Deck rail", STEEL, R0 + 0.7, 0.035, DECK_Z + 1.0)
for k in range(28):
    a = math.radians(k * 360 / 28)
    cylinder("Rail post", STEEL, 0.025, 0.95, (math.cos(a) * (R0 + 0.7), math.sin(a) * (R0 + 0.7), DECK_Z + 0.55), verts=8)
def petal(name, material, a0, a1, z0, z1, off=0.06, thick=0.05, inside=False, steps=8):
    """A pressed panel on the dome between two angles and two heights."""
    R = inner_radius if inside else shell_radius; sg = -1 if inside else 1
    rows = []; bm = bmesh.new(); nz = max(2, int((z1 - z0) / 0.3))
    for o_, e in ((off, 0.0), (off + thick, 0.022)):
        grid = []
        for i in range(steps + 1):
            a = (a0 + e / 5) + (a1 - a0 - 2 * e / 5) * i / steps
            grid.append([bm.verts.new(((R(z) + sg * o_) * math.cos(a), (R(z) + sg * o_) * math.sin(a), z)) for z in [(z0 + e) + (z1 - z0 - 2 * e) * j / nz for j in range(nz + 1)]])
        rows.append(grid)
    lo, hi = rows
    for i in range(steps):
        for j in range(nz): bm.faces.new((hi[i][j], hi[i + 1][j], hi[i + 1][j + 1], hi[i][j + 1]))
        bm.faces.new((lo[i][0], lo[i + 1][0], hi[i + 1][0], hi[i][0])); bm.faces.new((hi[i][nz], hi[i + 1][nz], lo[i + 1][nz], lo[i][nz]))
    for j in range(nz): bm.faces.new((lo[0][j + 1], lo[0][j], hi[0][j], hi[0][j + 1])); bm.faces.new((lo[steps][j], lo[steps][j + 1], hi[steps][j + 1], hi[steps][j]))
    if inside: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    return mesh_obj(bm, name, [material])
rad = math.radians
for k in range(24):          # hull panels in two courses; the tunnels come in on the axes
    a0, a1 = rad(k * 15 + 0.6), rad(k * 15 + 14.4); mid = (k * 15 + 7.5) % 90; tunnel_ = mid < 22 or mid > 68
    m = ORANGE if k in (4, 16) else (HULL2 if k % 7 == 3 else HULL)
    if not tunnel_: petal("Hull panel", m, a0, a1, 0.55, 2.35)
    petal("Hull panel", m, a0, a1, 3.55 if tunnel_ else 2.42, 4.62)
petal_band = [petal("Hull stripe", ORANGE, rad(k * 15), rad(k * 15 + 15), 5.02, 5.36, 0.055, 0.03) for k in range(24)]
lathe([(shell_radius(5.45) + 0.05, 5.45), (shell_radius(6.1) + 0.05, 6.1)], "Window ribbon", GLASS)
for k in range(24):
    a = rad(k * 15); pts = [Vector((math.cos(a) * (shell_radius(z) + 0.07), math.sin(a) * (shell_radius(z) + 0.07), z)) for z in (5.42, 5.6, 5.8, 6.0, 6.14)]
    strip("Ribbon mullion", METAL, Matrix.Identity(4), pts, 0.09, 0.05)
ringmesh("Ribbon rim", METAL, shell_radius(5.42) + 0.06, 0.05, 5.42); ringmesh("Ribbon rim", METAL, shell_radius(6.15) + 0.06, 0.05, 6.15)
for k in range(8):           # struts and soil round the foot, between the tunnels
    a = rad(k * 45 + 22.5 + (8 if k % 2 else -8) + (0)); fr = Matrix.Rotation(a - math.pi / 2, 4, "Z")
    if min((math.degrees(a)) % 90, 90 - math.degrees(a) % 90) < 24: a = rad(45 * (k // 2 * 2 + 1) + (14 if k % 2 else -14)); fr = Matrix.Rotation(a - math.pi / 2, 4, "Z")
    bm = bmesh.new(); th = 0.15; ps = [(6.05, 1.75), (6.25, 1.6), (7.05, -0.12), (6.8, -0.12), (6.05, 1.0)]
    A = [bm.verts.new((-th, y, z)) for y, z in ps]; B = [bm.verts.new((th, y, z)) for y, z in ps]; bm.faces.new(A); bm.faces.new(B[::-1])
    for q in range(5): bm.faces.new((A[q], A[(q + 1) % 5], B[(q + 1) % 5], B[q]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.02, segments=2, affect="EDGES"); mesh_obj(bm, "Buttress", [HULL2]).matrix_world = fr
    fcyl("Strut piston", STEEL, fr, 0.055, 0.36, (0, 6.92, -0.12), "z", 14); fcyl("Strut foot", METAL, fr, 0.32, 0.10, (0, 6.92, -0.24), "z", 20, 0.2, 0.012)
for q in range(4):
    a = rad(45 + 90 * q); fr = Matrix.Rotation(a, 4, "Z")
    bank(fr @ Matrix.Translation((0.0, 0, 0)), 5.85, -2.6, 2.6, q + 11, 0.7, 1.6, 1)
lathe([(R_TOP + 0.02, H_TOP), (R_TOP + 0.25, H_TOP + 0.25), (R_TOP - 0.1, H_TOP + 0.35)], "Oculus lip", METAL)
cylinder("Oculus glass", GLASS, R_TOP + 0.05, 0.12, (0, 0, H_TOP + 0.05), verts=64)
lathe([(R_TOP + 0.6, H_TOP + 0.9), (R_TOP + 2.0, H_TOP + 0.75), (R_TOP + 2.0, H_TOP + 0.82), (R_TOP + 0.6, H_TOP + 0.97)], "Solar halo", SOLAR)
cylinder("Mast", METAL, 0.06, 2.4, (0.9, 0.3, H_TOP + 1.9), verts=12)
for k, h_ in enumerate((2.2, 2.6, 2.95)): box("Mast arm", STEEL, (0.9 - 0.2 * k, 0.03, 0.03), (0.9, 0.3, H_TOP + h_))
# A dish on the deck, looking for Earth.
dish = Matrix.Translation((-0.9, -0.5, H_TOP + 1.35)) @ Matrix.Rotation(math.radians(-38), 4, "Y") @ Matrix.Rotation(math.radians(24), 4, "X")
bm = bmesh.new(); rows = [[bm.verts.new((q * math.cos(2 * math.pi * i / 36), q * math.sin(2 * math.pi * i / 36), 0.42 * q * q + o_)) for i in range(36)] for q, o_ in [(0.04, 0), (0.25, 0), (0.5, 0), (0.75, 0), (0.95, 0), (0.97, -0.03), (0.75, -0.04), (0.5, -0.04), (0.25, -0.04), (0.04, -0.04)]]
for j in range(9):
    for i in range(36): bm.faces.new((rows[j][i], rows[j][(i + 1) % 36], rows[j + 1][(i + 1) % 36], rows[j + 1][i]))
mesh_obj(bm, "Dish", [HULL]).matrix_world = dish; fcyl("Dish horn", ORANGE, dish, 0.05, 0.14, (0, 0, 0.72), "z", 14)
for q in range(3):
    a = 2 * math.pi * q / 3; pipe("Dish leg", STEEL, dish, [(0.8 * math.cos(a), 0.8 * math.sin(a), 0.27), (0, 0, 0.68)], 0.012, 6)
pipe("Dish post", METAL, Matrix.Identity(4), [(-0.9, -0.5, H_TOP + 0.2), (-0.9, -0.5, H_TOP + 1.3)], 0.07)
for q in (60, 240):      # the numeral on the orange panels
    a = math.radians(q + 7.5); R_ = shell_radius(3.6) + 0.13; fr = Matrix.Translation((math.cos(a) * R_, math.sin(a) * R_, 0)) @ Matrix.Rotation(a - math.pi / 2, 4, "Z"); ftext("01", HULL, 0.95, fr, (0, 0.0, 3.6), (0, 1, 0), fit=1.25)

room("hub")()
DIRS = ["GARAGE-03", "AIRLOCK-05 / EXIT", "RESOURCES-02", "GREENHOUSE-04"]   # +x, +y(game +z), -x, -y
for k in range(4):
    a = k * math.pi / 2
    fr = Matrix.Translation((math.cos(a) * HUB_R_IN, math.sin(a) * HUB_R_IN, 0)) @ Matrix.Rotation(a - math.pi / 2, 4, "Z")
    portal(fr, 0.0, 1, width=DOOR_W, height=DOOR_H, label=DIRS[k], arrow="")

# ------------------------------------------------------------------ preview props (not exported)
piece("PreviewProps")
# Reception: one round console, the floor left clear.
cylinder("Console ring", PROP, 0.9, 0.9, (0, 0, 0.45), verts=48)
# Storage: seed shelves along both walls, tool rack, food lockers, bunk at the far end.
for side in (-1, 1):
    for k in range(3):
        box("Seed shelf", PANEL, (1.6, 0.5, 1.9), (-14.6 + k * 2.3, side * 3.6, 0.95))
box("Tool rack", PROP, (0.4, 2.4, 1.8), (-15.7, 0, 0.9))
box("Bunk", PROP, (2.0, 0.9, 0.5), (-9.0, -3.4, 0.25))
# Text and curve to mesh (for FBX).
bpy.ops.object.select_all(action="DESELECT")
conv = [o for o in scene.objects if o.type in ("CURVE", "FONT")]
for o in conv: o.select_set(True)
if conv:
    bpy.context.view_layer.objects.active = conv[0]
    bpy.ops.object.convert(target="MESH")

# Ground and light for previews.
piece("Preview")
g = box("Ground", SAND, (160, 160, 0.1), (0, 0, -0.35))
world = bpy.data.worlds.get("Mars dusk") or bpy.data.worlds.new("Mars dusk")
scene.world = world; world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Color"].default_value = (*srgb("7A5A6E"), 1); bg.inputs["Strength"].default_value = 0.5
sun_data = bpy.data.lights.new("Sun", "SUN"); sun_data.energy = 3.4; sun_data.color = srgb("FFD2AE"); sun_data.angle = math.radians(6)
sun = bpy.data.objects.new("Sun", sun_data); current.objects.link(sun); sun.rotation_euler = (math.radians(55), 0, math.radians(25))
cam_data = bpy.data.cameras.new("Camera"); cam = bpy.data.objects.new("Camera", cam_data); current.objects.link(cam); scene.camera = cam
print("built", {k: len(v.all_objects) for k, v in pieces.items()})


# ------------------------------------------------------------------ export
# Each piece becomes, for each zone(), two meshes: "<piece> <zone> solid" (printed shell, end walls, tunnel tube, fins,
# berms, door frames: Unity gives it a mesh collider) and "<piece> <zone> trim" (everything else).
SOLID_KEYS = (" shell", " end", "Tunnel tube", "Buttress", "Regolith berm", "Portal frame", "Oculus glass", "Dome glass", "Hangar jamb", "Hangar header", "Bench", "Planter tub", "Drum", "Spare tyre", "Case", "Bench top", "Bench body", "Ramp rail")

BIG = {"Shell Printed", "Int Printed", "Int Panel", "Int Fabric", "Int Deck", "Int Rubber", "Shell Hull", "Shell Hull Grey"}

def finish(o, rays):
    """Smooth, weighted normals; ambient occlusion in u and edge sharpness in v."""
    from mathutils.bvhtree import BVHTree
    me = o.data; names = [m.name for m in me.materials]
    bm = bmesh.new(); bm.from_mesh(me)
    for _ in range(4):        # light is stored at the corners, so big faces need some in the middle
        long_ = [e for e in bm.edges if e.calc_length() > 1.0 and any(names[f.material_index] in BIG and f.calc_area() > 0.25 for f in e.link_faces)]
        if not long_: break
        bmesh.ops.subdivide_edges(bm, edges=long_, cuts=1, use_grid_fill=True); bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4]); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(38))
    bpy.context.view_layer.objects.active = o
    m = o.modifiers.new("WN", "WEIGHTED_NORMAL"); m.keep_sharp = True; m.weight = 80; bpy.ops.object.modifier_apply(modifier="WN")
    me = o.data; near = [Vector() for _ in me.vertices]; cnt = [0] * len(me.vertices)
    for e in me.edges:
        a, b = e.vertices; d = (me.vertices[b].co - me.vertices[a].co).normalized(); near[a] += d; near[b] -= d; cnt[a] += 1; cnt[b] += 1
    lay = me.uv_layers.new(name="UVMap") if not me.uv_layers else me.uv_layers[0]; cache = {}
    slim = [False] * len(me.loops)       # the narrow faces along an edge: only those wear through
    for p in me.polygons:
        q = [me.vertices[i].co for i in p.vertices]; long_ = max((q[i] - q[i - 1]).length for i in range(len(q)))
        if p.area / max(long_, 1e-6) < 0.016:
            for i in p.loop_indices: slim[i] = True
    for L_ in me.loops:
        n = Vector(me.corner_normals[L_.index].vector); vi = L_.vertex_index; key = (vi, round(n.x * 4), round(n.y * 4), round(n.z * 4))
        if key not in cache:
            c = me.vertices[vi].co; at = c + n * 0.015; hit = tot = 0.0
            for d in rays:
                k = d.dot(n)
                if k < 0: d = -d; k = -k
                h = SCENE_BVH.ray_cast(at, d, 1.4); tot += k
                if h[0] is not None: hit += k * (1 - h[3] / 1.4)
            cache[key] = (max(0.0, 1 - hit / max(tot, 1e-5)), max(0.0, min(1.0, -near[vi].dot(me.vertices[vi].normal) / max(1, cnt[vi]) * 3)))
        lay.data[L_.index].uv = (cache[key][0], cache[key][1] if slim[L_.index] else 0.0)

SCENE_BVH = None
def scene_bvh():
    from mathutils.bvhtree import BVHTree
    vs, ps = [], []
    for name, coll in pieces.items():
        if name.startswith("Preview"): continue
        for o in coll.all_objects:
            if o.type != "MESH" or any(k in o.name for k in ("glass", "Glass", "Leaf", "Soil bank")): continue
            b = len(vs); m = o.matrix_world; vs.extend(m @ v.co for v in o.data.vertices); ps.extend(tuple(b + i for i in p.vertices) for p in o.data.polygons)
    return BVHTree.FromPolygons(vs, ps)

ZONED = ("Hub", "Storage", "Utilities", "Greenhouse", "Tunnel3")
def zone(name, pts):
    """Which part of its room a mesh belongs to ("" = spans several). The game lights each mesh with at most 8 lamps, so a
    whole room in one mesh makes lamps swap in and out as you turn; parts of about 5 m are each reached by few."""
    if name not in ZONED: return ""
    lo = [min(v[i] for v in pts) for i in range(3)]; hi = [max(v[i] for v in pts) for i in range(3)]
    if max(hi[0] - lo[0], hi[1] - lo[1]) > 5.5: return ""
    x, y, z = ((a + b) / 2 for a, b in zip(lo, hi))
    if name == "Hub": return "high" if z > 3.3 else "NE" if x > 0 and y > 0 else "NW" if y > 0 else "SW" if x < 0 else "SE"
    along, across = (y, x) if name in ("Greenhouse", "Tunnel3") else (x, y)
    return "%s%d" % ("" if name == "Tunnel3" else "L" if across < 0 else "R", int(abs(along) // 4.5))

def split_islands(name, o):
    """Small parts gathered into one long mesh are shared out by zone again. Returns [(zone, object)]."""
    m = o.matrix_world; whole = zone(name, [m @ Vector(c) for c in o.bound_box])
    if name not in ZONED or whole or len(o.data.polygons) < 40: return [(whole, o)]
    bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table(); seen = set(); where = {}
    for f in bm.faces:
        if f.index in seen: continue
        seen.add(f.index); island = [f]; todo = [f]
        while todo:
            for v in todo.pop().verts:
                for g in v.link_faces:
                    if g.index not in seen: seen.add(g.index); island.append(g); todo.append(g)
        z = zone(name, [m @ v.co for g in island for v in g.verts])
        for g in island: where[g.index] = z
    bm.free(); zones = sorted(set(where.values())); out = []
    if len(zones) == 1: return [(zones[0], o)]
    for z in zones:
        c = o.copy(); c.data = o.data.copy(); o.users_collection[0].objects.link(c); bm = bmesh.new(); bm.from_mesh(c.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if where[f.index] != z], context="FACES"); bm.to_mesh(c.data); bm.free(); out.append((z, c))
    bpy.data.objects.remove(o); return out

def export_all():
    global SCENE_BVH
    bpy.context.view_layer.update(); SCENE_BVH = scene_bvh()
    rl = random.Random(2); rays = [Vector((rl.gauss(0, 1), rl.gauss(0, 1), rl.gauss(0, 1))).normalized() for _ in range(18)]
    os.makedirs(EXPORT, exist_ok=True)
    for name, coll in pieces.items():
        if name.startswith("Preview") or (ONLY and name not in ONLY):
            continue
        objs = [o for o in coll.all_objects if o.type == "MESH"]
        groups = {}
        for o in objs:
            kind = "solid" if any(k in o.name for k in SOLID_KEYS) else "trim"
            for z, part in split_islands(name, o): groups.setdefault((z, kind), []).append(part)
        joined = []
        for kind, members in groups.items():
            if not members:
                continue
            bpy.ops.object.select_all(action="DESELECT")
            for o in members:
                o.select_set(True)
            bpy.context.view_layer.objects.active = members[0]
            bpy.ops.object.join()
            o = bpy.context.view_layer.objects.active
            o.name = o.data.name = " ".join(filter(None, (name, kind[0], kind[1])))
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            finish(o, rays); print(o.name, len(o.data.vertices), len(o.data.polygons)); joined.append(o)
        bpy.ops.object.select_all(action="DESELECT")
        for o in joined:
            o.select_set(True)
        bpy.context.view_layer.objects.active = joined[0]
        bpy.ops.export_scene.fbx(filepath=os.path.join(EXPORT, name + ".fbx"), use_selection=True,
                                 object_types={"MESH"}, use_mesh_modifiers=True,
                                 apply_scale_options="FBX_SCALE_UNITS", axis_forward="-Z", axis_up="Y",
                                 bake_space_transform=True, mesh_smooth_type="FACE", add_leaf_bones=False)
    return sorted(os.listdir(EXPORT))

if globals().get("EXPORT_NOW"):
    print(export_all())
