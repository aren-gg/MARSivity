"""Maps for the crew rover (Mars/Rover shader): python3 rover_textures.py
rover_decals.png    printed labels, rgb and cover; rover_decals.txt says where each one lies (u0 v0 u1 v1)
rover_crinkle.png   normal of crinkled insulation foil (rgb) and its height (a); a tile is 0.4 m
rover_weave.png     the tyre's woven wire: normal (rg), height (b), cover (a: 0 is a hole); a tile is 40 mm, 4 wires each way"""
import numpy as np, os
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "../../My project/Assets/Resources/Rover"); os.makedirs(OUT, exist_ok=True)
FONT = os.path.join(HERE, "../../My project/Assets/Resources/Fonts")
def font(px, heavy=True):
    import glob
    own = sorted(glob.glob(os.path.join(HERE, "../../My project/Assets/**/*.[ot]tf"), recursive=True)); pick = [f for f in own if ("Bold" in f) == heavy] or own
    for f in pick + ["/System/Library/Fonts/Helvetica.ttc"]:
        try: return ImageFont.truetype(f, px)
        except OSError: pass

# --- labels
N = 1024; im = Image.new("RGBA", (N, N), (60, 60, 62, 0)); d = ImageDraw.Draw(im); where = {}
INK, ORANGE, WHITE, YELLOW, RED = (46, 48, 52, 255), (206, 82, 38, 255), (232, 228, 218, 255), (226, 170, 42, 255), (176, 34, 30, 255)
def put(name, x, y, w, h): where[name] = (x / N, 1 - (y + h) / N, (x + w) / N, 1 - y / N)
def text(s, x, y, px, fill=INK, heavy=True, name=None, pad=6):
    f = font(px, heavy); b = d.textbbox((0, 0), s, font=f); d.text((x + pad - b[0], y + pad - b[1]), s, font=f, fill=fill); w, h = b[2] - b[0] + 2 * pad, b[3] - b[1] + 2 * pad
    if name: put(name, x, y, w, h)
    return w, h
text("MR-01", 8, 8, 200, name="MR01"); text("CREW ROVER  /  2 CREW  /  72 H", 8, 190, 40, name="CREW"); text("NO STEP", 8, 250, 44, RED, name="NOSTEP")
d.rounded_rectangle((8, 310, 300, 370), 8, fill=ORANGE); text("RESCUE", 14, 314, 46, WHITE); d.polygon([(232, 356), (282, 356), (257, 322)], fill=WHITE); put("RESCUE", 6, 308, 296, 64)
d.rounded_rectangle((320, 310, 640, 370), 4, outline=INK, width=4); text("PRESSURE HATCH", 326, 322, 28); put("PRESS", 318, 308, 324, 64)
text("SUITPORT 1", 8, 390, 44, name="PORT1"); text("SUITPORT 2", 320, 390, 44, name="PORT2")
d.polygon([(66, 460), (126, 566), (6, 566)], fill=YELLOW); d.polygon([(66, 474), (114, 560), (18, 560)], outline=INK, width=5); d.polygon([(72, 490), (50, 530), (66, 530), (58, 554), (84, 520), (68, 520)], fill=INK)
text("HIGH VOLTAGE", 140, 470, 40); text("400 V DC   ISOLATE BEFORE SERVICE", 140, 520, 22, heavy=False); put("VOLT", 0, 454, 540, 118)
d.ellipse((700, 300, 960, 560), fill=INK); d.ellipse((712, 312, 948, 548), fill=(30, 34, 44, 255)); d.pieslice((730, 372, 930, 572), 180, 360, fill=ORANGE); d.arc((742, 330, 918, 506), 200, 340, fill=WHITE, width=5)
d.polygon([(830, 330), (842, 366), (830, 358), (818, 366)], fill=WHITE); [d.ellipse((x, y, x + 5, y + 5), fill=WHITE) for x, y in ((770, 380), (884, 372), (800, 352), (866, 346))]; d.ellipse((706, 306, 954, 554), outline=WHITE, width=5); put("PATCH", 696, 296, 268, 268)
for k in range(-2, 14): d.polygon([(8 + k * 48, 640), (32 + k * 48, 640), (64 + k * 48, 584), (40 + k * 48, 584)], fill=INK if k % 1 == 0 else YELLOW)
mask = Image.new("L", (N, N), 0); ImageDraw.Draw(mask).rectangle((8, 584, 520, 640), fill=255); hz = Image.new("RGBA", (N, N), YELLOW); hd = ImageDraw.Draw(hz)
for k in range(-2, 14): hd.polygon([(8 + k * 48, 640), (32 + k * 48, 640), (64 + k * 48, 584), (40 + k * 48, 584)], fill=INK)
im.paste((0, 0, 0, 0), (0, 576, 700, 660)); im.paste(hz, (0, 0), mask); put("HAZARD", 8, 584, 512, 56)
d.ellipse((560, 590, 610, 640), outline=INK, width=6); d.line((585, 596, 585, 634), fill=INK, width=5); d.line((566, 615, 604, 615), fill=INK, width=5); text("LIFT", 616, 596, 34); put("LIFT", 554, 584, 160, 62)
for k in range(16):
    x = 24 + k * 60; d.ellipse((x - 11, 689, x + 11, 711), fill=(70, 72, 76, 230)); d.ellipse((x - 8, 692, x + 8, 708), fill=(150, 150, 150, 255)); d.line((x - 5, 700, x + 5, 700), fill=(60, 60, 60, 255), width=3)
put("RIVETS", 0, 684, 970, 32)
rng = np.random.default_rng(3); a = np.asarray(im).copy(); f = np.fft.fft2(rng.normal(size=(N, N))); k = np.fft.fftfreq(N) * N; q = np.hypot(k[:, None], k[None]); q[0, 0] = 1
n = np.real(np.fft.ifft2(f * (q > 6) * (q < 220) / q)); n /= n.std(); a[..., 3] = (a[..., 3] * np.clip(1.9 - np.clip(n, 0, 9) * 0.75, 0, 1)).astype(np.uint8)     # paint worn thin in places
rgb = a[..., :3].astype(float); solid = np.asarray(im)[..., 3] > 0
for _ in range(6):                                                                                  # colour runs on past the edge, so no dark fringe
    s = sum(np.roll(np.where(solid[..., None], rgb, 0), r, (0, 1)) for r in ((1, 0), (-1, 0), (0, 1), (0, -1))); c = sum(np.roll(solid, r, (0, 1)).astype(int) for r in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    new = ~solid & (c > 0); rgb[new] = s[new] / c[new][:, None]; solid |= new
a[..., :3] = rgb; Image.fromarray(a).save(os.path.join(OUT, "rover_decals.png")); open(os.path.join(HERE, "rover_decals.txt"), "w").write("".join("%s %.5f %.5f %.5f %.5f\n" % (n_, *r) for n_, r in where.items()))

def normal(h, metres, depth):
    m = h.shape[0]; s = depth / (metres / m) / 2; v = np.stack([-(np.roll(h, -1, 1) - np.roll(h, 1, 1)) * s, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * s, np.ones_like(h)], -1); return v / np.linalg.norm(v, axis=-1, keepdims=True)
def save(name, *ch): Image.fromarray((np.clip(np.stack(ch, -1), 0, 1) * 255 + .5).astype(np.uint8)).save(os.path.join(OUT, name))
# --- foil: flat facets with sharp folds between them, two sizes (tiling Voronoi, each cell its own tilt)
m = 1024; y, x = np.mgrid[0:m, 0:m] / m; h = np.zeros((m, m))
for cells, amp, seed in ((60, 1.0, 1), (260, .42, 2), (900, .16, 3)):
    r = np.random.default_rng(seed); best = np.full((m, m), 9.0); tilt = np.zeros((m, m))
    for px, py, tx, ty in zip(r.random(cells), r.random(cells), r.normal(size=cells), r.normal(size=cells)):
        dx, dy = (x - px + .5) % 1 - .5, (y - py + .5) % 1 - .5; e = dx * dx * r.uniform(.5, 2) + dy * dy; w = e < best; best = np.where(w, e, best); tilt = np.where(w, tx * dx + ty * dy, tilt)
    h += amp * (tilt * .8 + np.sqrt(best) * 1.3)
h = (h - h.min()) / (h.max() - h.min()); v = normal(h, .4, .045) * .5 + .5; save("rover_crinkle.png", v[..., 0], v[..., 1], v[..., 2], h)
# --- woven wire
m = 256; T = 4; y, x = np.mgrid[0:m, 0:m] / m * T; ix, iy = np.floor(x).astype(int), np.floor(y).astype(int); fx, fy = x - ix - .5, y - iy - .5; up = np.where((ix + iy) % 2 == 0, 1, -1); r = .24
A = np.sqrt(np.clip(1 - (fx / r) ** 2, 0, 1)); B = np.sqrt(np.clip(1 - (fy / r) ** 2, 0, 1)); za = A * .5 + .5 * np.cos(fy * np.pi) * up; zb = B * .5 - .5 * np.cos(fx * np.pi) * up
za = np.where(A > 0, za, -9); zb = np.where(B > 0, zb, -9); z = np.maximum(za, zb); hole = z < -5; onA = za >= zb
nx = np.where(onA, fx / r, 0); ny = np.where(onA, 0, fy / r); z = np.where(hole, 0, (z + 1) / 2); save("rover_weave.png", np.where(hole, .5, nx * .5 + .5), np.where(hole, .5, .5 - ny * .5), z, 1.0 - hole)
print(where)
