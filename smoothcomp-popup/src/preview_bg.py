"""Stand-in footage for the review MP4: dark scene (left) and bright scene (right)."""
import sys
import cv2
import numpy as np
H, W = 1080, 1920
y, x = np.mgrid[0:H, 0:W].astype(np.float32)
img = np.zeros((H, W, 3), np.float32)
left = x < 960
v = np.exp(-(((x - 480) / 700) ** 2 + ((y - 540) / 650) ** 2))
img[left] = (np.array([0.055, 0.06, 0.075]) + 0.07 * v[..., None])[left]
v2 = 0.82 + 0.25 * ((x - 960) / 960) - 0.10 * ((y / 1080) - 0.5)
img[~left] = (np.array([0.66, 0.60, 0.53]) * v2[..., None])[~left]
img = np.clip(img + np.random.default_rng(3).normal(0, 0.006, (H, W, 1)), 0, 1)
cv2.imwrite(sys.argv[1], cv2.cvtColor((img * 255).astype(np.uint8), cv2.COLOR_RGB2BGR))
