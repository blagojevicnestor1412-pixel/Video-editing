"""Sequence B: the back shot (source frames 563..632) stretched to 91 frames by motion-compensated interpolation, with its mattes.
usage: python3 slow.py WORK   (reads WORK/fr, writes WORK/b2s and WORK/b2m)"""
import os, sys
from multiprocessing import Pool
import cv2
import numpy as np
import matte
cv2.setNumThreads(1); A, Z, N = 563, 632, 91; GY, GX = np.mgrid[0:1280, 0:720].astype(np.float32)


def one(a):
    K, i = a; p = A + (Z - A) * i / (N - 1); n = min(int(p), Z - 1); u = p - n; I, J = (cv2.imread(f"{K}/fr/{m:05d}.png") for m in (n, n + 1))
    if u < .02 or u > .98: o = I if u < .5 else J
    else:
        g, h = (cv2.cvtColor(x, cv2.COLOR_BGR2GRAY) for x in (I, J)); D = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM); D.setFinestScale(0)
        f, b = (cv2.GaussianBlur(D.calc(x, y, None), (0, 0), 2) for x, y in ((g, h), (h, g)))
        x, y = (cv2.remap(s, GX - v[..., 0] * w, GY - v[..., 1] * w, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32) for s, v, w in ((I, f, u), (J, b, 1 - u)))
        o = np.clip(x * (1 - u) + y * u + .5, 0, 255).astype(np.uint8)
    cv2.imwrite(f"{K}/b2s/{i:03d}.png", o); cv2.imwrite(f"{K}/b2m/{i:03d}.png", matte.matte(o, 9, int(round(p))))


if __name__ == "__main__":
    K = sys.argv[1]; [os.makedirs(f"{K}/{d}", exist_ok=True) for d in ("b2s", "b2m")]
    with Pool(4) as p: p.map(one, [(K, i) for i in range(N)])
