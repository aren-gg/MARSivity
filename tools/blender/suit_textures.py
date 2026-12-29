"""Tiling maps for the suit (Mars/Suit shader), all made from noise: python3 suit_textures.py
suit_cloth.png  normal of soft creases (rgb) and their height (a); a tile is 0.5 m
suit_weave.png  normal of the ripstop weave (rgb) and thread height (a); a tile is 24 mm
suit_wear.png   r smudges, g scratches, b specks, a stains; a tile is 0.4 m"""
import numpy as np, os
from PIL import Image
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../My project/Assets/Resources/Astronaut")
rng = np.random.default_rng(7)
def noise(n, lo, hi, slope=1.0, stretch=1.0, seed=0):
    """Tiling noise with features between n/hi and n/lo pixels; stretch > 1 draws it out along x."""
    r = np.random.default_rng(seed); f = np.fft.fft2(r.normal(size=(n, n))); k = np.fft.fftfreq(n) * n
    kx, ky = np.meshgrid(k * stretch, k); q = np.hypot(kx, ky); q[0, 0] = 1
    a = np.real(np.fft.ifft2(f * ((q >= lo) & (q <= hi)) / q ** slope)); a -= a.mean(); return a / a.std()
def unit(a): lo, hi = np.percentile(a, [0.5, 99.5]); return np.clip((a - lo) / (hi - lo), 0, 1)
def normal(h, metres, depth):
    n = h.shape[0]; s = depth / (metres / n) / 2
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * s; dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * s
    v = np.stack([-dx, dy, np.ones_like(h)], -1); return v / np.linalg.norm(v, axis=-1, keepdims=True)     # v goes up the picture
def save(name, *ch): Image.fromarray((np.clip(np.stack(ch, -1), 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUT, name))
def nsave(name, h, metres, depth): v = normal(h, metres, depth) * 0.5 + 0.5; save(name, v[..., 0], v[..., 1], v[..., 2], h)

n = 1024; warp = lambda a, dx, dy: a[(np.arange(n)[:, None] + dy.astype(int)) % n, (np.arange(n)[None] + dx.astype(int)) % n]
w1, w2 = noise(n, 1, 5, 1.6, seed=1) * 26, noise(n, 1, 5, 1.6, seed=2) * 26
crease = lambda s, lo, hi, st: 1 - np.abs(warp(noise(n, lo, hi, 1.2, st, s), w1, w2)).clip(0, 1.6) / 1.6
h = 0.55 * crease(3, 2, 9, 0.35) ** 2.5 + 0.30 * crease(4, 5, 22, 0.5) ** 3 + 0.12 * unit(noise(n, 10, 60, 1.2, seed=5)) + 0.25 * unit(noise(n, 1, 5, 1.5, seed=6))
k = np.fft.fftfreq(n) * n; blur = np.exp(-(k[:, None] ** 2 + k[None] ** 2) / (2 * 34 ** 2))     # cloth rolls over, it has no sharp edges
nsave("suit_cloth.png", unit(np.real(np.fft.ifft2(np.fft.fft2(h) * blur))), 0.5, 0.0036)

m = 512; T = 32; y, x = np.mgrid[0:m, 0:m] / m * T; ix, iy = np.floor(x).astype(int), np.floor(y).astype(int); fx, fy = x - ix - .5, y - iy - .5
over = (ix + iy) % 2 == 0
warpt = np.sqrt(np.clip(1 - (fx * 1.9) ** 2, 0, 1)) * (0.6 + 0.4 * np.cos(fy * np.pi) * np.where(over, 1, -1)); weft = np.sqrt(np.clip(1 - (fy * 1.9) ** 2, 0, 1)) * (0.6 + 0.4 * np.cos(fx * np.pi) * np.where(over, -1, 1))
t = np.maximum(warpt, weft); rip = ((ix % 8 == 0) | (iy % 8 == 0)); t = t * 0.7 + rip * 0.35 * np.maximum(np.cos(fx * np.pi) * (ix % 8 == 0), np.cos(fy * np.pi) * (iy % 8 == 0))
nsave("suit_weave.png", unit(t + 0.06 * noise(m, 20, 90, 0.5, seed=8)), 0.024, 0.00035)

sm = unit(noise(n, 1, 14, 1.5, seed=9)) * 0.6 + unit(noise(n, 6, 70, 1.1, seed=10)) * 0.4
img = np.zeros((n, n)); r = np.random.default_rng(11)
for _ in range(520):
    p = r.uniform(0, n, 2); a = r.normal(0.6, 0.7); l = r.exponential(46) + 6; k = np.arange(0, l, 0.5); c = r.uniform(-0.004, 0.004); a_ = a + c * k
    img[(p[0] + np.cumsum(np.sin(a_)) * .5).astype(int) % n, (p[1] + np.cumsum(np.cos(a_)) * .5).astype(int) % n] = r.uniform(.4, 1)
img = np.maximum(img, (np.roll(img, 1, 0) + np.roll(img, 1, 1)) * .3)
sp = unit(noise(n, 60, 250, 0.4, seed=12)) ** 2 * 0.6 + unit(noise(n, 14, 60, .8, seed=13)) * 0.4
save("suit_wear.png", unit(sm), img, unit(sp), unit(noise(n, 1, 24, 1.3, seed=14)))
