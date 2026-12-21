"""Grade for the flat source: levels + filmic S-curve + gentle split tone, written as a 65^3 .cube.

The clip sits between 24 and 113 (of 255), so the grade first expands that range, then shapes it.
usage: python3 grade.py OUT.cube
"""
import sys
import numpy as np

BLACK, WHITE = 0.0885, 0.4420          # measured code values of the darkest shirt folds / the clipped wall


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def grade(rgb):
    x = (np.asarray(rgb, np.float64) - BLACK) / (WHITE - BLACK)
    x = np.clip(x, 0, 1.35)
    # filmic: toe keeps the black shirt detailed, shoulder keeps the wall under paper white
    lum = x @ np.array([0.2126, 0.7152, 0.0722])
    def curve(v):
        v = np.maximum(v, 0)
        s = 0.90 * v ** 0.98
        s = s + 0.10 * np.sin(2 * np.pi * np.clip(v, 0, 1)) * -0.62      # S around the middle
        return np.clip(s + 0.012, 0, 0.955)
    y = curve(x)
    l2 = y @ np.array([0.2126, 0.7152, 0.0722])
    sat = 1.06
    y = l2[..., None] + (y - l2[..., None]) * sat
    sh = (1 - smoothstep(0.05, 0.45, l2))[..., None]                     # shadows: a breath of the gym green
    hi = smoothstep(0.55, 0.95, l2)[..., None]                           # highlights: neutral-warm
    y = y + sh * np.array([-0.006, 0.004, -0.003]) + hi * np.array([0.006, 0.002, -0.010])
    return np.clip(y, 0, 1)


def write_cube(path, n=65):
    g = np.linspace(0, 1, n)
    b, gg, r = np.meshgrid(g, g, g, indexing="ij")
    out = grade(np.stack([r, gg, b], -1).reshape(-1, 3))
    with open(path, "w") as f:
        f.write(f'TITLE "Titl Prompt grade"\nLUT_3D_SIZE {n}\n')
        for v in out:
            f.write("%.6f %.6f %.6f\n" % tuple(v))


if __name__ == "__main__":
    write_cube(sys.argv[1])
