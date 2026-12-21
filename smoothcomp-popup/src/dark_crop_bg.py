"""Dark background of the preview's left panel, in full-resolution clip coordinates,
for the crop box [X0, X0+N) x [Y0, Y0+N) of the 2160 x 2160 clip."""
import sys
import cv2
import numpy as np
out, X0, N = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
s = 900 / 2160                        # the preview shows the clip at 900 px, at (30, 90)
y, x = np.mgrid[0:N, 0:N].astype(np.float32) + X0
px, py = 30 + x * s, 90 + y * s
v = np.exp(-(((px - 480) / 700) ** 2 + ((py - 540) / 650) ** 2))
img = np.array([0.055, 0.06, 0.075], np.float32) + 0.07 * v[..., None]
img = np.clip(img + np.random.default_rng(3).normal(0, 0.004, (N, N, 1)), 0, 1)
cv2.imwrite(out, cv2.cvtColor((img * 255).astype(np.uint8), cv2.COLOR_RGB2BGR))
