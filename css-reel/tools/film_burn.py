"""Film burn / light leak / camera flash overlay, rebuilt from the reference transition.

Reference (25 fps, measured per frame on a 6 x 8 colour grid):
  6.16 s  left half flooded with orange light (254,153..195,69..85), burnt red-brown edge
          (116,46,21) at ~55 % of the width, right half untouched
  6.20 s  cut; whole frame blown out, red channel clipped everywhere, pale yellow on the left
          (253,253,123) to orange on the right (253,165,75), blotchy burn texture, dust specks,
          next shot only faintly visible
  6.24 s  mostly yellow with orange blotches, a little brighter
  6.28 s  almost uniform pale yellow / near white (254,254,150..175)
  6.32 s  clean picture

Mapped 1:1 onto the edit at 50 fps (cut between frame 72 and 73 = 1.46 s):
  f71 1.42 s  leak enters from the left (~30 %)        f75 1.50 s  yellow + orange blotches
  f72 1.44 s  leak covers ~58 %, burnt edge            f76 1.52 s  paler
  f73 1.46 s  CUT + main flash: full blow-out          f77 1.54 s  peak, near white
  f74 1.48 s  blown out, burn texture, scene faint     f78/f79     light falls off fast
                                                       f80 1.60 s  gone (clip ends)
The overlay is drawn for Normal blend mode with straight alpha, so it works on any track
without blend-mode settings; Opacity on the clip scales the whole effect (intensity).
Analog texture: film grain, dust specks, faint vertical scratches, organic burn blotches.

usage: python3 film_burn.py OUT.mov [--preview DIR]
"""
import argparse
import os
import subprocess

import cv2
import numpy as np

W, H, FPS = 2160, 3840, 50
rng = np.random.default_rng(20250220)


def fractal(shape, scale, octaves=4, seed=0):
    """Smooth fractal noise in [0,1], feature size ~ scale (fraction of width)."""
    g = np.random.default_rng(seed)
    h, w = shape
    acc = np.zeros(shape, np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        cells = max(2, int(round(1.0 / (scale / 2 ** o))))
        small = g.random((max(2, int(cells * h / w)) + 1, cells + 1)).astype(np.float32)
        acc += amp * cv2.resize(small, (w, h), interpolation=cv2.INTER_CUBIC)
        tot += amp
        amp *= 0.5
    acc /= tot
    acc -= acc.min()
    acc /= max(1e-6, acc.max())
    return acc


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


YX = np.mgrid[0:H, 0:W].astype(np.float32)
XN = YX[1] / W
YN = YX[0] / H

# colour palette from the reference (sRGB 0..1)
ORANGE = np.array([254, 154, 68], np.float32) / 255
ORANGE_LOW = np.array([253, 194, 86], np.float32) / 255
YELLOW = np.array([254, 252, 124], np.float32) / 255
PALE = np.array([255, 254, 148], np.float32) / 255
DEEP = np.array([250, 150, 72], np.float32) / 255
BURNT = np.array([128, 44, 18], np.float32) / 255
WARM_FADE = np.array([255, 196, 120], np.float32) / 255


def grain(seed, amt):
    g = np.random.default_rng(seed).normal(0, 1, (H // 2, W // 2)).astype(np.float32)
    g = cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR)
    return g * amt


def dust(seed, n, size_px=(4, 18)):
    """Specks: returns (alpha mask, brightness sign map)."""
    g = np.random.default_rng(seed)
    m = np.zeros((H, W), np.float32)
    for _ in range(n):
        x, y = g.integers(0, W), g.integers(0, H)
        r = g.uniform(*size_px) / 2
        ax = r * g.uniform(0.6, 1.6)
        cv2.ellipse(m, (int(x), int(y)), (max(1, int(ax)), max(1, int(r))), float(g.uniform(0, 180)),
                    0, 360, float(g.uniform(0.5, 1.0)), -1, cv2.LINE_AA)
    return cv2.GaussianBlur(m, (0, 0), 1.2)


def scratches(seed, n):
    g = np.random.default_rng(seed)
    m = np.zeros((H, W), np.float32)
    for _ in range(n):
        x = g.uniform(0.05, 0.95) * W
        y0, y1 = sorted(g.uniform(0, 1, 2) * H)
        if y1 - y0 < 0.25 * H:
            y1 = min(H, y0 + 0.25 * H)
        drift = g.uniform(-25, 25)
        cv2.line(m, (int(x), int(y0)), (int(x + drift), int(y1)), float(g.uniform(0.25, 0.6)),
                 int(g.integers(2, 5)), cv2.LINE_AA)
    return cv2.GaussianBlur(m, (0, 0), 1.0)


def leak_frame(cover, seed):
    """Light entering from the left; cover = position of the burnt edge (fraction of width)."""
    n = fractal((H, W), 0.5, 3, seed)
    edge = cover + (n - 0.5) * 0.10 + 0.04 * np.sin(YN * 6.0 + seed)
    d = (edge - XN)                       # >0 inside the light
    inside = smoothstep(-0.005, 0.06, d)
    band = np.exp(-((d - 0.0) / 0.045) ** 2)          # burnt edge band
    vert = smoothstep(0.15, 0.75, YN)[..., None]
    col = ORANGE * (1 - vert) + ORANGE_LOW * vert
    col = col * inside[..., None] + BURNT * (1 - inside[..., None])
    hot = smoothstep(0.25, 0.0, XN)[..., None] * 0.35   # hotter (more yellow) at the source
    col = col * (1 - hot) + YELLOW * hot
    alpha = np.clip(inside * 0.97 + band * 0.55 * (1 - inside), 0, 1)
    return col, alpha


def burn_frame(seed, brightness, scene_vis):
    """Full-frame blow-out. brightness 0..1 moves the palette from yellow/orange to pale/white."""
    big = fractal((H, W), 0.55, 4, seed)
    mid = fractal((H, W), 0.18, 3, seed + 7)
    blot = smoothstep(0.42, 0.62, 0.65 * big + 0.35 * mid)          # orange blotches
    lr = smoothstep(0.30, 1.0, XN + 0.15 * (big - 0.5))              # orange towards the right
    orange_amt = np.clip(0.85 * lr + 0.30 * blot * (1 - lr), 0, 1) * (1 - brightness) ** 1.6
    col = YELLOW[None, None] * (1 - orange_amt[..., None]) + DEEP * orange_amt[..., None]
    col = col * (1 - brightness * 0.85) + PALE * (brightness * 0.85)
    alpha = 1.0 - scene_vis * (0.3 + 1.4 * mid)                       # scene shows through blotchily
    return col, np.clip(alpha, 0, 1)


FRAMES = [
    # frame, kind, params
    (71, "leak", dict(cover=0.30)),
    (72, "leak", dict(cover=0.58)),
    (73, "burn", dict(brightness=0.00, scene_vis=0.02)),
    (74, "burn", dict(brightness=0.20, scene_vis=0.04)),
    (75, "burn", dict(brightness=0.40, scene_vis=0.04)),
    (76, "burn", dict(brightness=0.65, scene_vis=0.02)),
    (77, "burn", dict(brightness=0.98, scene_vis=0.015)),
    (78, "fade", dict(level=0.38, warm=0.6)),
    (79, "fade", dict(level=0.10, warm=0.8)),
]


def build():
    out = []
    prev = None
    for i, (f, kind, p) in enumerate(FRAMES):
        seed = 100 + i
        if kind == "leak":
            col, a = leak_frame(p["cover"], seed)
        elif kind == "burn":
            col, a = burn_frame(seed // 2, p["brightness"], p["scene_vis"])  # texture drifts slowly
            sp = dust(seed, 70)
            col = col * (1 - sp[..., None] * 0.65) + BURNT * (sp[..., None] * 0.65)
            sc = scratches(seed, 5)
            col = np.clip(col + sc[..., None] * 0.08, 0, 1)
            a = np.clip(a + sp * 0.05, 0, 1)
        else:  # fade: the light falls off; warmer as it dies, so it reads as light, not an olive tint
            col, a = prev
            col = col * (1 - p["warm"]) + WARM_FADE * p["warm"]
            a = a * p["level"]
        gr = grain(seed + 50, 0.022 if kind != "fade" else 0.012)
        col = np.clip(col + gr[..., None], 0, 1)
        if kind != "fade":
            prev = (col.copy(), a.copy())
        out.append((f, col.astype(np.float32), a.astype(np.float32)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--preview", default=None)
    a = ap.parse_args()
    frames = build()
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba64le", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-",
           "-vf", "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuva444p10le",
           "-c:v", "prores_ks", "-profile:v", "4444", "-alpha_bits", "16", "-qscale:v", "4",
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
           "-timecode", "00:00:01:21", "-metadata", "title=CSS Reel - Film Burn / Camera Flash",
           a.out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f, col, al in frames:
        rgba = np.concatenate([col, al[..., None]], -1)
        p.stdin.write((rgba * 65535 + 0.5).astype(np.uint16).tobytes())
        if a.preview:
            os.makedirs(a.preview, exist_ok=True)
            np.save(os.path.join(a.preview, f"burn_{f}.npy"),
                    cv2.resize(rgba, (W // 4, H // 4), interpolation=cv2.INTER_AREA))
    p.stdin.close()
    p.wait()
    print("wrote", a.out, "frames", [f for f, _, _ in frames], "rc", p.returncode)


if __name__ == "__main__":
    main()
