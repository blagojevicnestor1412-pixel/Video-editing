"""Animation curves. All times in seconds; the clip starts at t = 0.

Keyframe plan (as briefed):
  0.00-0.25  entry      scale 65% -> 108%, opacity up, glow intensifies
  0.25-0.45  settle     108% -> 100%, short light pulse
  0.45-1.60  hold       stable, slow breathing glow, one light sweep
  1.60-1.85  exit       scale down, fade out, light dims last
"""
import numpy as np

FPS = 25
N_FRAMES = 47            # 0 .. 1.84 s; the clip is 1.88 s long
T_IN, T_PEAK, T_SETTLE, T_OUT, T_END = 0.0, 0.25, 0.45, 1.60, 1.85


class Bezier:
    """CSS/After Effects style cubic-bezier easing: (0,0) (x1,y1) (x2,y2) (1,1)."""

    def __init__(self, x1, y1, x2, y2):
        self.c = (x1, y1, x2, y2)

    @staticmethod
    def _b(a, b, s):
        return 3 * a * s * (1 - s) ** 2 + 3 * b * s * s * (1 - s) + s ** 3

    def __call__(self, u):
        x1, y1, x2, y2 = self.c
        u = np.clip(np.asarray(u, dtype=np.float64), 0.0, 1.0)
        lo, hi = np.zeros_like(u), np.ones_like(u)
        for _ in range(60):                       # bisection: monotonic in x
            mid = (lo + hi) / 2
            m = self._b(x1, x2, mid) < u
            lo, hi = np.where(m, mid, lo), np.where(m, hi, mid)
        return self._b(y1, y2, (lo + hi) / 2)


E_IN = Bezier(0.15, 0.62, 0.30, 1.00)       # fast launch, long cushioned arrival at 108%
E_SETTLE = Bezier(0.38, 0.00, 0.22, 1.00)   # smooth release, natural ease-out into 100%
E_OUT = Bezier(0.50, -0.22, 0.86, 0.38)     # tiny anticipation, then accelerating exit
E_SWEEP = Bezier(0.33, 0.00, 0.40, 1.00)


def seg(t, a, b):
    return np.clip((t - a) / (b - a), 0.0, 1.0)


def smoothstep(e0, e1, x):
    u = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return u * u * (3 - 2 * u)


def scale(t):
    if t < T_PEAK:
        return 0.65 + 0.43 * float(E_IN(seg(t, T_IN, T_PEAK)))
    if t < T_SETTLE:
        return 1.08 - 0.08 * float(E_SETTLE(seg(t, T_PEAK, T_SETTLE)))
    if t < T_OUT:
        return 1.0
    return 1.0 - 0.30 * float(E_OUT(seg(t, T_OUT, T_END)))


def lift(t):
    """Vertical offset in units of the mark's width (positive = down)."""
    if t < T_PEAK:
        return 0.028 * (1 - float(E_IN(seg(t, T_IN, T_PEAK))))
    if t < T_OUT:
        return 0.0
    return 0.012 * float(E_OUT(seg(t, T_OUT, T_END)))


def core_opacity(t):
    if t < T_OUT:
        u = seg(t, 0.0, 0.15)
        return float(1 - (1 - u) ** 2.4)
    u = seg(t, T_OUT, 1.84)
    return float(1 - u ** 1.55)


def flash(t):
    """Short light pulse peaking on the impact frame."""
    rise = smoothstep(0.12, T_PEAK, t)
    return float(rise * np.exp(-max(t - T_PEAK, 0.0) / 0.075))


def glow_gain(t):
    """Overall bloom energy (1.0 = resting level)."""
    if t < T_PEAK:
        g = 0.55 + 0.75 * smoothstep(0.0, T_PEAK, t)
    elif t < T_OUT:
        g = 1.0 + 0.30 * float(1 - E_SETTLE(seg(t, T_PEAK, T_SETTLE)))
        # one slow breath across the hold
        g += 0.07 * (1 - np.cos(2 * np.pi * seg(t, T_SETTLE, 1.58))) / 2
    else:
        g = 1.0
    g += 0.55 * flash(t)
    if t >= T_OUT:
        g *= float(1 - seg(t, T_OUT, T_END) ** 1.25)   # light dims gradually, last
    return g


def glow_opacity(t):
    if t < T_OUT:
        return core_opacity(t)
    return 1.0


def bloom_spread(t):
    """Glow radius multiplier: wider while the mark is arriving."""
    return 1.0 + 0.35 * (1 - smoothstep(0.0, 0.40, t)) + 0.12 * flash(t)


SWEEP_T0, SWEEP_T1 = 0.58, 1.38


def sweep_pos(t):
    """Band centre along the sweep axis, in mark half-widths (-1.7 .. 1.7)."""
    return -1.7 + 3.4 * float(E_SWEEP(seg(t, SWEEP_T0, SWEEP_T1)))


def sweep_active(t):
    return SWEEP_T0 - 0.05 <= t <= SWEEP_T1 + 0.05


if __name__ == "__main__":
    print(" f     t   scale   lift  opac  glow  flash spread")
    for f in range(N_FRAMES):
        t = f / FPS
        print(f"{f:2d} {t:5.2f}  {scale(t)*100:6.2f}% {lift(t):6.4f} {core_opacity(t):5.3f} "
              f"{glow_gain(t):5.3f} {flash(t):5.3f} {bloom_spread(t):5.3f}")
