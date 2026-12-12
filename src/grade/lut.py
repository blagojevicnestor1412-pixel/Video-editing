"""Bake the LUT-reproducible part of the grade into a .cube 3D LUT.

    python3 lut.py OUT.cube --look C [--size 65] [--verify SRC]

Input domain : S-Log3 / S-Gamut3.Cine, code values normalised 0..1
               (CV/1023, i.e. what Resolve / Premiere feed a LUT for a
               data-levels S-Log3 clip; same convention as Sony's LUTs)
Output       : Rec.709 primaries, BT.1886 gamma 2.4, 0..1 full range

Baked (per-pixel, global): IDT, exposure, white balance, primary contrast
and saturation, shadow/highlight tone, all OkLCh secondaries (hue/lum/sat
curves, foliage separation, density), colour wheels, tone scale, highlight
desaturation, gamut compression.

NOT baked (spatial / temporal - needs the Python pipeline or node work in
the grading app): temporal + chroma NR, light / depth / foreground masks,
local contrast, halation, bloom, vignette, grain.

A shaper is unnecessary: the input is already log encoded, which spreads the
grid points evenly in stops.
"""
import argparse, os, numpy as np
import colorsci as cs
from grade import Global, load_cfg, HERE

F32 = np.float32


def bake(cfg, n):
    G = Global(cfg)
    v = np.linspace(0, 1, n, dtype=F32)
    b, g, r = np.meshgrid(v, v, v, indexing='ij')          # R varies fastest
    cv = np.stack([r, g, b], -1).reshape(-1, 1, 3)
    x = cs.mat(cs.slog3_decode(cv), cs.M_SG3C_AP1 if cfg['idt']['gamut'] == 'S-Gamut3.Cine' else cs.M_SG3_AP1)
    out = cs.drt(G(x), cfg['odt'])
    return np.clip(out.reshape(-1, 3), 0, 1)


def write_cube(path, lut, n, title):
    with open(path, 'w') as f:
        f.write(f'TITLE "{title}"\n')
        f.write('# Input : S-Log3 / S-Gamut3.Cine (CV/1023)\n# Output: Rec.709 gamma 2.4\n')
        f.write('# Global stages only (no NR / local masks / halation / bloom / vignette / grain)\n')
        f.write(f'LUT_3D_SIZE {n}\nDOMAIN_MIN 0.0 0.0 0.0\nDOMAIN_MAX 1.0 1.0 1.0\n')
        for p in lut:
            f.write(f'{p[0]:.6f} {p[1]:.6f} {p[2]:.6f}\n')


def apply_lut(lut, n, rgb):
    """Trilinear lookup (for verification)."""
    L = lut.reshape(n, n, n, 3)                             # [b, g, r]
    p = np.clip(rgb, 0, 1) * (n - 1)
    i0 = np.minimum(p.astype(int), n - 2); f = p - i0
    out = 0
    for db in (0, 1):
        for dg in (0, 1):
            for dr in (0, 1):
                w = ((f[..., 0] if dr else 1 - f[..., 0]) * (f[..., 1] if dg else 1 - f[..., 1])
                     * (f[..., 2] if db else 1 - f[..., 2]))
                out = out + w[..., None] * L[i0[..., 2] + db, i0[..., 1] + dg, i0[..., 0] + dr]
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('out'); ap.add_argument('--look', default='C')
    ap.add_argument('--config', default=os.path.join(HERE, 'config.json'))
    ap.add_argument('--size', type=int, default=65)
    ap.add_argument('--verify', default=None)
    a = ap.parse_args()
    cfg = load_cfg(a.config, a.look)
    lut = bake(cfg, a.size)
    write_cube(a.out, lut, a.size, f'Golden Olive Forest - look {a.look}')
    print('wrote', a.out)
    if a.verify:
        from io_utils import read_yuv
        G = Global(cfg)
        for i, Y, U, V in read_yuv(a.verify, frames=[250]):
            cv = cs.legal_to_cv(cs.ycbcr_to_rgb_legal(Y, U, V))
            ref = cs.drt(G(cs.mat(cs.slog3_decode(cv), cs.M_SG3C_AP1)), cfg['odt'])
            got = apply_lut(lut, a.size, cv)
            d = np.abs(ref - got) * 255
            print(f'frame {i}: LUT vs pipeline (global part), 8-bit code diff mean {d.mean():.3f}, '
                  f'p99 {np.percentile(d, 99):.3f}, max {d.max():.2f}')
            break
