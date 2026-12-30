"""Turns the opening's shots (OpeningPanelCamera, taken in the real game) into the textures the opening moves.

    python3 tools/art/make_opening_panels.py <folder of shots> [name ...]

For each shot it writes to My project/Assets/Resources/Opening:
    <name>_far.png   the picture without its foreground; alpha is nearness (split distance / distance)
    <name>_near.png  the foreground; alpha is where it covers
    <name>_near_depth.png  how near the foreground is, small and soft (nearest distance / distance)
and panels.json with the numbers the shader needs. Needs numpy and Pillow.
"""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

OUT = Path(__file__).resolve().parents[2] / "My project/Assets/Resources/Opening"


def raw(path, w, h):
    return np.fromfile(path, dtype=np.float32).reshape(h, w)[::-1]          # Unity's rows run upwards


def shrink(a):          # 2x2 mean
    h, w = a.shape[0] // 2 * 2, a.shape[1] // 2 * 2
    a = a[:h, :w]
    return (a[0::2, 0::2] + a[1::2, 0::2] + a[0::2, 1::2] + a[1::2, 1::2]) / 4


def spread(values, weight, rounds):
    """Fills where there is no weight from what is nearest, coarse to fine."""
    if min(weight.shape) <= 2 or rounds == 0:
        m = (values * weight[..., None]).sum((0, 1)) / max(weight.sum(), 1e-6)
        return np.where(weight[..., None] > 0.5, values, m)
    h, w = weight.shape
    ph, pw = h % 2, w % 2
    v = np.pad(values * weight[..., None], ((0, ph), (0, pw), (0, 0)), mode="edge")
    k = np.pad(weight, ((0, ph), (0, pw)), mode="edge")
    vs = np.stack([shrink(v[..., c]) for c in range(v.shape[2])], -1); ks = shrink(k)
    low = spread(vs / np.maximum(ks, 1e-4)[..., None], np.minimum(ks * 4, 1), rounds - 1)
    up = low.repeat(2, 0).repeat(2, 1)[:h, :w]
    return values * weight[..., None] + up * (1 - weight[..., None])


def eased(depth, wide, soft):
    """Nearness grown past every outline and then smoothed, so the slope from near to far lies in what is behind and the
    outline itself moves in one piece. With a cliff right on the outline the moving panel shows it several times over."""
    p = np.pad(depth, wide, mode="edge")
    for _ in range(wide):
        p[1:-1] = np.maximum(np.maximum(p[:-2], p[2:]), p[1:-1]); p[:, 1:-1] = np.maximum(np.maximum(p[:, :-2], p[:, 2:]), p[:, 1:-1])
    p = p[wide:-wide, wide:-wide]
    reach = soft * 3; k = np.exp(-0.5 * (np.arange(-reach, reach + 1) / soft) ** 2); k /= k.sum()
    p = np.pad(p, reach, mode="edge")
    p = sum(w * p[i:p.shape[0] - 2 * reach + i] for i, w in enumerate(k))
    return sum(w * p[:, i:p.shape[1] - 2 * reach + i] for i, w in enumerate(k))


def picture(rgb, alpha, path):
    a = np.dstack([np.clip(rgb, 0, 1), np.clip(alpha, 0, 1)])
    Image.fromarray((a * 255 + 0.5).astype(np.uint8), "RGBA").save(path)


def main():
    shots = Path(sys.argv[1]); only = sys.argv[2:]
    OUT.mkdir(parents=True, exist_ok=True)
    table = OUT / "panels.json"
    panels = {p["name"]: p for p in json.loads(table.read_text())["panels"]} if table.exists() else {}
    for note in sorted(shots.glob("*.txt")):
        name = note.stem
        if name == "done" or (only and name not in only):
            continue
        fov, split, w, h = note.read_text().split()
        fov, split, w, h = float(fov), float(split), int(w), int(h)
        W, H = w * 2, h * 2
        every = np.asarray(Image.open(shots / f"{name}_all.png").convert("RGB"), np.float32) / 255
        far = np.asarray(Image.open(shots / f"{name}_far.png").convert("RGB"), np.float32) / 255
        near_d, far_d = raw(shots / f"{name}_all_near.raw", W, H), raw(shots / f"{name}_far_near.raw", W, H)
        cover = np.clip((near_d * split - 0.90) / 0.05, 0, 1)                   # nearer than the split, and a little beyond: the two overlap
        # Far: colour and nearness.
        far = np.stack([shrink(far[..., c]) for c in range(3)], -1)
        picture(far, eased(shrink(np.clip(far_d * split, 0, 1)), 10, 5), OUT / f"{name}_far.png")
        # Near: colour bled outwards so its edges carry no background.
        solid = (cover > 0.02).astype(np.float32)
        nearest = float(np.percentile(near_d[solid > 0], 99.5)) if solid.sum() > 50 else 1 / split
        bled = spread(np.dstack([every, near_d / nearest]), solid, 9)
        alpha = shrink(cover)
        picture(np.stack([shrink(bled[..., c]) for c in range(3)], -1), alpha, OUT / f"{name}_near.png")
        d = eased(shrink(shrink(shrink(np.clip(bled[..., 3], 0, 1)))), 3, 2)
        d = Image.fromarray((d * 255 + 0.5).astype(np.uint8), "L")
        d.save(OUT / f"{name}_near_depth.png")
        panels[name] = dict(name=name, view=fov, split=split, nearest=round(1 / nearest, 3), width=w, height=h)
        print(name, "split", split, "nearest", round(1 / nearest, 2), "m, foreground covers", round(float(alpha.mean()) * 100), "%")
    table.write_text(json.dumps({"panels": [panels[k] for k in sorted(panels)]}, indent=1) + "\n")


main()
