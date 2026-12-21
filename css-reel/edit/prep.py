"""Decode the source, deband + grade it at 16 bit and store every frame as a 4:4:4 JPEG
(4K for the final render, 540x960 for previews) so the compositor can read frames in any order.

usage: python3 prep.py VIDEO CUBE OUTDIR FIRST LAST
"""
import os, subprocess, sys
import cv2
import numpy as np

V, CUBE, OUT, A, B = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5])
W, H = 2160, 3840
for d in ("full", "prev"):
    os.makedirs(f"{OUT}/{d}", exist_ok=True)
vf = ("scale=in_color_matrix=bt709:in_range=tv:out_range=pc:flags=accurate_rnd+full_chroma_int,format=gbrp16le,"
      "deband=1thr=0.006:2thr=0.006:3thr=0.006:range=22:blur=1,"
      f"lut3d={CUBE}:interp=tetrahedral")
p = subprocess.Popen(["ffmpeg", "-v", "error", "-threads", "2", "-ss", f"{max(A / 50 - 0.004, 0):.4f}", "-i", V, "-an", "-vf", vf,
                      "-frames:v", str(B - A), "-f", "rawvideo", "-pix_fmt", "bgr48le", "-"], stdout=subprocess.PIPE)
rng = np.random.default_rng(A)
dith = rng.integers(-128, 128, (H + 64, W + 64, 1), dtype=np.int16) + rng.integers(-128, 128, (H + 64, W + 64, 1), dtype=np.int16)
for n in range(A, B):
    b = p.stdout.read(W * H * 6)
    if len(b) < W * H * 6:
        break
    f = np.frombuffer(b, np.uint16).reshape(H, W, 3)
    cv2.imwrite(f"{OUT}/prev/{n:05d}.jpg", (cv2.resize(f, (W // 4, H // 4), interpolation=cv2.INTER_AREA) >> 8).astype(np.uint8),
                [cv2.IMWRITE_JPEG_QUALITY, 95])
    oy, ox = rng.integers(0, 64, 2)
    g = np.clip((f.astype(np.int32) + 128 + dith[oy:oy + H, ox:ox + W]) >> 8, 0, 255).astype(np.uint8)
    cv2.imwrite(f"{OUT}/full/{n:05d}.jpg", g, [cv2.IMWRITE_JPEG_QUALITY, 97, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444])
print("ok", A, B)
