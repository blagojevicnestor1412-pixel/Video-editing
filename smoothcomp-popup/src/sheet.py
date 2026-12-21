"""Review helper: composite rendered frames over dark and mid backgrounds."""
import sys, cv2, numpy as np

def load(path):
    im = cv2.imread(path, cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535
    rgba = cv2.cvtColor(im, cv2.COLOR_BGRA2RGBA)
    return rgba[..., :3], rgba[..., 3:]

def bg(kind, n):
    y, x = np.mgrid[0:n, 0:n] / n
    if kind == 'dark':
        base = np.array([0.07, 0.075, 0.09]) + 0.06 * (1 - y)[..., None]
    else:
        base = np.array([0.52, 0.45, 0.38]) * (0.75 + 0.35 * x)[..., None]
    return base.astype(np.float32)

out, frames, size = sys.argv[1], sys.argv[2:], 540
rows = []
for kind in ('dark', 'mid'):
    tiles = []
    for p in frames:
        c, a = load(p)
        comp = a * c + (1 - a) * bg(kind, c.shape[0])
        comp = cv2.resize(comp, (size, size), interpolation=cv2.INTER_AREA)
        comp = (np.clip(comp, 0, 1) * 255).astype(np.uint8)
        cv2.putText(comp, p.split('_')[-1][:4], (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 80), 2)
        tiles.append(comp)
    rows.append(np.hstack(tiles))
img = np.vstack(rows)
cv2.imwrite(out, cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
