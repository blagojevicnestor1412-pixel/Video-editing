"""Render the Smoothcomp pop-up as 16-bit RGBA PNG frames (straight alpha).

Usage: python3 render.py OUT_DIR [frame ...]

Look development notes
- The mark is drawn from an exact signed-distance field, so edges stay
  crisp at 2160 px and get correct analytic anti-aliasing.
- Motion blur is real temporal sampling: every frame averages many
  sub-frames across a 180-degree shutter, centred on the frame time (as After
  Effects does with shutter phase -90). The sample count adapts to how far the
  edges travel, so the fast entry and exit frames get up to 128 samples.
- The bloom is a four-level pyramid (tight white halo -> wide cool-blue
  scatter), computed in linear light, then encoded for display-space
  compositing, because Premiere blends in display space by default. Over black, the clip
  reproduces the designed additive glow exactly.
- The mark itself sits on top of its glow, slightly below full white, so the
  light sweep and the impact pulse can push it to a clean, hot 100% white.
"""
import os
import sys

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import timing as T  # noqa: E402
from geometry import EXTENT, sd_mark  # noqa: E402

W = H = 2160
CX, CY = W / 2.0, H / 2.0
MARK_PX = 1000.0                      # width of the mark at 100 % scale
K = MARK_PX / (2 * EXTENT)            # canvas px per source unit
SHUTTER = 0.5                         # 180 degrees
MAX_SAMPLES = 128

# Compute window for the shape (largest scale is 108 %, plus lift)
R = int(MARK_PX / 2 * 1.08 + 60)
X0, X1, Y0, Y1 = int(CX - R), int(CX + R), int(CY - R), int(CY + R)
GY, GX = np.mgrid[Y0:Y1, X0:X1].astype(np.float32) + 0.5

# Look
CORE_DISPLAY = 0.95                   # resting brightness of the mark (display)
BLOOM = [                              # (sigma px, weight, linear tint)
    (3.5, 0.30, (1.00, 1.00, 1.00)),
    (13.0, 0.18, (0.92, 0.96, 1.00)),
    (38.0, 0.090, (0.74, 0.86, 1.00)),
    (105.0, 0.050, (0.58, 0.76, 1.00)),
]
SWEEP_ANGLE = np.deg2rad(24.0)        # band leans like "/" and travels left -> right
SWEEP_DIR = (np.cos(SWEEP_ANGLE), np.sin(SWEEP_ANGLE))
FILL_DISPLAY = np.array([0.90, 0.95, 1.0], np.float32)  # colour under zero alpha


def srgb_encode(x):
    x = np.clip(x, 0.0, None)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def srgb_decode(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


CORE_LIN = float(srgb_decode(CORE_DISPLAY))


def mark_local(S, lift):
    s = K * S
    px = (GX - CX) / s
    py = (GY - CY - lift * MARK_PX) / s
    return px, py, s


def coverage(S, lift):
    px, py, s = mark_local(S, lift)
    d = sd_mark(px, py) * s                       # distance in canvas px
    return np.clip(0.5 - d, 0.0, 1.0).astype(np.float32), px, py


def sweep_field(px, py, t):
    """Light band intensity on the mark surface at time t (0..~1.2)."""
    if not T.sweep_active(t):
        return None
    c = T.sweep_pos(t)
    env = T.smoothstep(T.SWEEP_T0 - 0.05, T.SWEEP_T0 + 0.12, t) * \
        (1 - T.smoothstep(T.SWEEP_T1 - 0.14, T.SWEEP_T1 + 0.05, t))
    s = (px * SWEEP_DIR[0] + py * SWEEP_DIR[1]) / EXTENT
    d = s - c
    band = 1.00 * np.exp(-0.5 * (d / 0.065) ** 2) + 0.35 * np.exp(-0.5 * (d / 0.22) ** 2)
    return (env * band).astype(np.float32)


def gaussian(img, sigma):
    if sigma < 6:
        return cv2.GaussianBlur(img, (0, 0), sigma, borderType=cv2.BORDER_CONSTANT)
    f = int(min(8, 2 ** np.floor(np.log2(sigma / 3.0))))
    small = cv2.resize(img, (W // f, H // f), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), sigma / f, borderType=cv2.BORDER_CONSTANT)
    big = cv2.resize(small, (W, H), interpolation=cv2.INTER_CUBIC)
    return np.clip(big, 0.0, None)


def shutter_times(t):
    ta = t - SHUTTER / 2 / T.FPS
    tb = t + SHUTTER / 2 / T.FPS

    def S(x):
        return T.scale(max(x, 0.0))

    def L(x):
        return T.lift(max(x, 0.0))

    travel = abs(S(tb) - S(ta)) * MARK_PX / 2 + abs(L(tb) - L(ta)) * MARK_PX
    n = int(np.clip(np.ceil(travel / 0.6), 1, MAX_SAMPLES))
    if abs(T.core_opacity(max(tb, 0)) - T.core_opacity(max(ta, 0))) > 0.02:
        n = max(n, 8)
    if n == 1:
        return np.array([t])
    return ta + (tb - ta) * (np.arange(n) + 0.5) / n


def render(f):
    t = f / T.FPS
    times = shutter_times(t)

    a_core = np.zeros(GX.shape, np.float32)     # coverage x opacity
    a_glow = np.zeros(GX.shape, np.float32)
    sweep = np.zeros(GX.shape, np.float32)      # sweep light on the surface
    for ti in times:
        tc = max(ti, 0.0)
        cov, px, py = coverage(T.scale(tc), T.lift(tc))
        a_core += cov * T.core_opacity(tc) if ti >= 0 else 0.0
        a_glow += cov * T.glow_opacity(tc) if ti >= 0 else 0.0
        if len(times) == 1:
            # mark is static: still give the moving light band its own blur
            sub = t + SHUTTER / T.FPS * (np.arange(7) / 6 - 0.5)
            acc = None
            for ts in sub:
                fld = sweep_field(px, py, ts)
                if fld is not None:
                    acc = fld if acc is None else acc + fld
            if acc is not None:
                sweep += cov * acc / len(sub)
        else:
            fld = sweep_field(px, py, tc)
            if fld is not None:
                sweep += cov * fld
    n = len(times)
    a_core /= n
    a_glow /= n
    sweep /= n

    fl = T.flash(t)
    # --- light emitted by the mark (linear), feeds the bloom
    emit_c = np.zeros((H, W), np.float32)
    emit_c[Y0:Y1, X0:X1] = a_glow * (CORE_LIN + 0.35 * fl) + 2.2 * sweep * a_glow
    gain = T.glow_gain(t)
    spread = T.bloom_spread(t)
    glow = np.zeros((H, W, 3), np.float32)
    for sigma, w, tint in BLOOM:
        b = gaussian(emit_c, sigma * spread) * (w * gain)
        glow += b[..., None] * np.array(tint, np.float32)

    # --- glow layer in display space (straight colour + alpha)
    glow_d = np.clip(srgb_encode(glow), 0.0, 1.0).astype(np.float32)
    a_g = glow_d.max(axis=2)

    # --- the mark on top: neutral white, pushed to full white by pulse/sweep
    core_lin = np.full(GX.shape, CORE_LIN, np.float32) + 0.20 * fl + 1.2 * sweep
    core_d = np.clip(srgb_encode(core_lin), 0.0, 1.0).astype(np.float32)
    A = np.zeros((H, W), np.float32)
    A[Y0:Y1, X0:X1] = a_core
    CD = np.zeros((H, W), np.float32)
    CD[Y0:Y1, X0:X1] = core_d

    alpha = A + (1 - A) * a_g
    prem = A[..., None] * CD[..., None] + (1 - A)[..., None] * glow_d
    safe = np.maximum(alpha, 1e-6)[..., None]
    color = np.where(alpha[..., None] > 1e-5, prem / safe, FILL_DISPLAY)
    color = np.clip(color, 0.0, 1.0)
    alpha = np.clip(alpha, 0.0, 1.0)
    alpha[alpha < 0.5 / 65535] = 0.0
    return color, alpha, len(times)


def write_png(path, color, alpha):
    rgba = np.dstack([color, alpha])
    out = np.round(rgba * 65535).astype(np.uint16)
    cv2.imwrite(path, cv2.cvtColor(out, cv2.COLOR_RGBA2BGRA), [cv2.IMWRITE_PNG_COMPRESSION, 1])


def job(args):
    f, out_dir = args
    cv2.setNumThreads(1)
    color, alpha, n = render(f)
    write_png(os.path.join(out_dir, f"frame_{f:04d}.png"), color, alpha)
    return f, n


if __name__ == "__main__":
    from multiprocessing import Pool
    out_dir = sys.argv[1]
    os.makedirs(out_dir, exist_ok=True)
    frames = [int(x) for x in sys.argv[2:]] or list(range(T.N_FRAMES))
    with Pool(4) as pool:
        for f, n in pool.imap_unordered(job, [(f, out_dir) for f in frames]):
            print(f"frame {f:3d}  {n:3d} motion-blur samples", flush=True)
