"""Lift the original DIARA logo off its textured green background without
redrawing it: per-pixel alpha from the brightness above the local background
(the logo is gold, the paper is dark emerald), colour un-premultiplied
against that background. Geometry and proportions stay exactly as supplied."""
import sys, numpy as np, cv2
src, out = sys.argv[1], sys.argv[2]
im = cv2.imread(src).astype(np.float32) / 255
lum = im @ np.array([0.0722, 0.7152, 0.2126], np.float32)
# local background: median of dark pixels, blurred (paper texture)
mask = (lum < 0.22).astype(np.float32)
k = (0, 0)
bg = cv2.GaussianBlur(im * mask[..., None], k, 25) / (cv2.GaussianBlur(mask, k, 25)[..., None] + 1e-6)
bgl = bg @ np.array([0.0722, 0.7152, 0.2126], np.float32)
# a gold pixel at full coverage is ~0.55+ above the paper
a = np.clip((lum - bgl - 0.035) / 0.50, 0, 1)
a = np.where(a > 0.985, 1.0, a).astype(np.float32)
col = np.clip((im - (1 - a[..., None]) * bg) / np.maximum(a[..., None], 1e-3), 0, 1)
# fully covered pixels keep their original colour exactly
col = np.where(a[..., None] >= 1, im, col)
strong = (a > 0.4).astype(np.uint8)
n, lab, st, _ = cv2.connectedComponentsWithStats(strong, 8)
keep = np.isin(lab, [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] >= 40])
strong = keep.astype(np.uint8)
a = a * cv2.dilate(strong, np.ones((9, 9), np.uint8))   # drop paper specks
ys, xs = np.where(strong > 0)
pad = 16
H, W = a.shape
y0, y1 = max(ys.min() - pad, 0), min(ys.max() + pad, H - 1)
x0, x1 = max(xs.min() - pad, 0), min(xs.max() + pad, W - 1)
print('residual alpha on paper (p99):', float(np.percentile(a[:300, :300], 99)))
rgba = np.dstack([col, a])[y0:y1 + 1, x0:x1 + 1]
cv2.imwrite(out, (rgba * 255 + 0.5).astype(np.uint8))
print('logo', rgba.shape[1], 'x', rgba.shape[0])
