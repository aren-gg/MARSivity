#!/usr/bin/env python3
"""Relief of the whole of Mars for the hologram in the hub.

Writes My project/Assets/Resources/Hologram/mars_topography.bytes in the layout of the MOLA grid
megt90n000cb.img (PDS, MGS-M-MOLA-5-MEGDR-L3): 1440 x 720 big-endian signed 16-bit metres, first row at 90 N,
first column at 0 E. That file can be copied over this one as it is, and the hologram then shows measured heights.

Without it, this draws the relief from the published positions, sizes and heights of the great landforms (IAU
gazetteer; the lowlands as the Borealis basin ellipse of Andrews-Hanna et al., Nature 453, 2008). Small craters and
roughness are random. It is a likeness, not a measurement.
"""
from pathlib import Path
import numpy as np

W, H, RADIUS = 1440, 720, 3389.5   # km
OUT = Path(__file__).resolve().parents[1] / "My project/Assets/Resources/Hologram/mars_topography.bytes"
rng = np.random.default_rng(4)

lat = np.radians(90 - (np.arange(H) + 0.5) / 4)[:, None]
lon = np.radians((np.arange(W) + 0.5) / 4)[None, :]
P = np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat) * np.ones_like(lon)], -1)


def at(la, lo):
    la, lo = np.radians(la), np.radians(lo)
    return np.array([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)])


def away(la, lo):
    """Great-circle distance in km."""
    return RADIUS * np.arccos(np.clip(P @ at(la, lo), -1, 1))


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def noise(p, seed):
    """Smooth value noise on the sphere, -1..1."""
    table = np.random.default_rng(seed).random((32, 32, 32)) * 2 - 1
    i = np.floor(p).astype(int); f = p - i; f = f * f * (3 - 2 * f)
    out = 0
    for x in (0, 1):
        for y in (0, 1):
            for z in (0, 1):
                w = (f[..., 0] if x else 1 - f[..., 0]) * (f[..., 1] if y else 1 - f[..., 1]) * (f[..., 2] if z else 1 - f[..., 2])
                out = out + w * table[(i[..., 0] + x) % 32, (i[..., 1] + y) % 32, (i[..., 2] + z) % 32]
    return out


def fractal(scale, octaves, seed):
    return sum(noise(P * scale * 2 ** o + 50, seed + o) * 0.5 ** o for o in range(octaves))


rough = fractal(6, 6, 10)
wander = fractal(4, 4, 30)

# Northern lowlands: an ellipse 10,600 x 8,500 km about 67 N, 208 E.
c = at(67, 208); east = np.cross([0, 0, 1], c); east /= np.linalg.norm(east); north = np.cross(c, east)
turn = np.radians(-30)
u, v = P @ east, P @ north
d = away(67, 208) / RADIUS; s = np.maximum(np.hypot(u, v), 1e-6)
u, v = u / s * d * RADIUS, v / s * d * RADIUS
a, b = u * np.cos(turn) + v * np.sin(turn), v * np.cos(turn) - u * np.sin(turn)
edge = np.hypot(a / 5300, b / 4250) + wander * 0.035
high = step(0.94, 1.08, edge)
h = -4300 + high * 5700
h -= 1700 * step(2300, 900, away(18, 15)) * high                       # Arabia Terra, half way down
h += rough * (180 + 620 * high)

# Tharsis and the volcanoes: name, latitude, east longitude, radius km, summit m, caldera km
h += 5200 * step(3300, 700, away(-3, 250)) + 1500 * step(1500, 300, away(0, 247))
h += 2600 * step(2000, 200, away(-22, 262)) * step(-50, 0, 90 - away(-22, 262) / 60)
h += 2800 * step(1300, 150, away(24, 150))
for la, lo, r, top, pit in ((18.65, 226.2, 320, 21230, 35), (11.92, 255.92, 240, 18225, 22), (1.48, 247.04, 200, 14058, 24),
                            (-8.26, 239.91, 235, 17761, 55), (40.47, 250.4, 900, 6800, 50), (25.02, 147.21, 230, 14126, 9),
                            (31.8, 150.2, 95, 4800, 8), (18.7, 150.5, 90, 4000, 10), (13.5, 269.3, 80, 8900, 14), (-1.9, 184.5, 210, 3000, 20)):
    q = away(la, lo) / r; inside = q < 1
    cone = h + (top - h) * np.clip(1 - q, 0, 1) ** 0.75
    if r == 320: cone = np.where(inside, np.maximum(cone, h + 5500 * step(1, 0.93, q)), cone)      # the scarp round Olympus Mons
    cone -= 2200 * step(pit * 1.25, pit * 0.8, away(la, lo))
    h = np.where(inside, np.maximum(cone, h), h)

# Great basins: radius km, floor m, rim m
for la, lo, r, floor, rim in ((-42.4, 70.5, 1150, -7300, 1300), (-49.7, 316.0, 640, -3000, 900), (12.9, 87.0, 720, -3900, 300),
                              (46.7, 117.5, 1650, -4900, 0), (28.4, 319.7, 750, -3900, 0), (50.0, 0.0, 1100, -4900, 0)):
    q = away(la, lo) * (1 + wander * 0.05) / r
    h = h + (floor + rough * 300 - h) * step(1.0, 0.62, q)
    h += rim * np.exp(-((q - 1.12) / 0.16) ** 2)

# Craters: named ones by position (radius km), then a scatter that thins out with size, most in the old highlands.
craters = [(-5.37, 137.81, 77), (-2.71, 343.23, 229), (-13.88, 55.58, 233), (23.35, 32.12, 204), (-14.48, 129.89, 150),
           (-40.5, 201.9, 150), (-48.77, 191.17, 147), (-1.9, 55.99, 146), (21.38, 60.83, 197), (-51.96, 278.6, 101),
           (-46.7, 141.1, 116), (-50.63, 329.0, 115), (13.28, 35.9, 171), (-55.4, 197.2, 100), (-29.2, 14.6, 100), (2.4, 9.3, 100), (18.4, 77.7, 24)]
for r in 13 * (1 - rng.random(5200)) ** (-1 / 2.0):
    p = rng.normal(size=3); p /= np.linalg.norm(p)
    craters.append((np.degrees(np.arcsin(p[2])), np.degrees(np.arctan2(p[1], p[0])) % 360, min(r, 95)))
named = 17
for k, (la, lo, r) in enumerate(craters):
    row, col = int((90 - la) * 4), int(lo * 4)
    if k >= named:
        j, i = min(max(row, 0), H - 1), col % W
        old = high[j, i] * (1 - step(1900, 1100, RADIUS * np.arccos(np.clip(at(la, lo) @ at(0, 247), -1, 1))))
        if rng.random() > 0.05 + 0.95 * old: continue
    reach = r * 1.7 / RADIUS * 180 / np.pi * 4
    y0, y1 = max(0, int(row - reach) - 1), min(H, int(row + reach) + 2)
    wide = min(W // 2, int(reach / max(0.03, np.cos(np.radians(min(89, abs(la) + reach / 4)))) + 2))
    cols = np.arange(col - wide, col + wide) % W
    patch = P[y0:y1][:, cols]
    q = RADIUS * np.arccos(np.clip(patch @ at(la, lo), -1, 1)) / r
    deep = 330 * r ** 0.42                                              # deeper with size, ever more slowly
    bowl = np.where(q < 1, -deep * (1 - step(0.55, 1.0, q)), 0) + 0.32 * deep * np.exp(-((q - 1.03) / 0.16) ** 2)
    if k == 0: bowl += 4600 * np.exp(-(q / 0.36) ** 2)                  # Gale has a mountain in the middle
    h[np.ix_(range(y0, y1), cols)] += bowl

# Valles Marineris and the channels that ran from it to the northern plain: points, width km, depth m
def trench(points, width, depth):
    global h
    best = np.full((H, W), 1e9)
    for (la0, lo0), (la1, lo1) in zip(points, points[1:]):
        A, B = at(la0, lo0), at(la1, lo1)
        n = np.cross(A, B); n /= np.linalg.norm(n)
        off = np.abs(np.arcsin(np.clip(P @ n, -1, 1))) * RADIUS
        along = (P @ np.cross(n, A) > 0) & (P @ np.cross(B, n) > 0) & (P @ (A + B) > 0)
        best = np.minimum(best, np.where(along, off, np.minimum(away(la0, lo0), away(la1, lo1))))
    h -= depth * step(width, width * 0.55, best * (1 + rough * 0.35))
trench([(-6.5, 262), (-7.5, 268)], 55, 2500)
trench([(-7.2, 273), (-8.6, 281), (-10.4, 287.5), (-12.6, 296), (-14, 302), (-13, 312)], 75, 6500)
trench([(-6.3, 282), (-6.3, 288)], 60, 5500); trench([(-1, 283.5), (-1, 288)], 60, 4500); trench([(-9.5, 285), (-10.4, 289.5)], 170, 6000)
trench([(-13, 312), (-8, 319), (2, 326), (12, 322), (20, 322)], 100, 2200); trench([(12, 301), (24, 292), (26, 304), (25, 312)], 90, 1700)

# Ice at the poles.
h += 3600 * step(560, 330, away(90, 0) * (1 + wander * 0.12)) + 3000 * step(700, 260, away(-87, 0) * (1 + wander * 0.2))

h = np.clip(h, -8200, 21230)
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_bytes(np.round(h).astype(">i2").tobytes())
print("heights", int(h.min()), int(h.max()), OUT.stat().st_size)
