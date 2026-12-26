""""A Axope" on the new clip itself: its shots, its zooms, its length and its sound; signs and captions are those of axope.py and axope_seq.py, the ending is the one of version A (closing_stay).
Kosta stands in the same frames as in the old copy, so mattes and wall tracking are reused; where the clip is zoomed, they get the same zoom.
In the zoomed shots the picture is set lower (LOW), so the top of his head stays where the cut finds it and the signs keep their room; the wall that comes in above is the same wall, from the wider old copy.

usage: AXOPE_DIR=... CLIP4K=... python3 render_new.py WORK --frames 40,190 --sheet out.png [--hd|--uhd]
       AXOPE_DIR=... CLIP4K=... python3 render_new.py WORK --hd|--uhd --range 0 110 --out p.mp4     (prints "F frame graphic caption")"""
import sys
import cv2
import numpy as np
import render as R
import render_axope as B
from axope_seq import E, FPS
import axope as X
N = 1344                                                                     # 26.88 s; the last 30 frames are black, his music and the closing noise run over them
LOW = [(160, 202, 1.2, -44, 142), (846, 887, 1.2, 0, 98), (1182, 1237, 1.2, 0, 90), (1237, 1281, 1.3, 0, 150)]     # first, after last, zoom of the clip, picture moved by x, y (1080x1920 units)
CUTAWAY = [(254, 359), (887, 1141), (1314, N)]                                # cups, sparring, black: nobody to stand in front of a sign
TITLE_END = 410


class Cut(B.Cut):
    def clip(s, f): return super().clip(min(f, 1313))
    def low(s, f): return next((q for q in LOW if q[0] <= f < q[1]), None)
    def zoom(s, f):
        q = s.low(f); z, x, y = (q[2], q[3], q[4]) if q else (1, 0, 0); return np.array([[z, 0, 540 * (1 - z) + x], [0, z, 960 * (1 - z) + y], [0, 0, 1.0]])
    def plate(s, f):
        h = s.clip4.get(f); q = s.low(f)
        if not q: return h
        x, y = 2 * q[3], 2 * q[4]; A = (np.diag([2, 2, 1.0]) @ s.zoom(f) @ B.S4)[:2]; A[:, 2] += A[:, :2] @ [.5, .5] - .5; w = cv2.warpAffine(s.soft4(f), A, (2160, 3840), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        c = h[8:248:4, max(0, -x) + 8:2160 - max(0, x) - 8:4].astype(np.float32).mean((0, 1)) - w[y + 8:y + 248:4, max(0, x) + 8:2160 - max(0, -x) - 8:4].astype(np.float32).mean((0, 1))      # both copies in the same grey
        o = np.clip(w.astype(np.float32) + c, 0, 255); t = o[y:, max(0, x):2160 + min(0, x)]; r = h[:3840 - y, max(0, -x):2160 - max(0, x)]; m = np.clip((np.arange(r.shape[0]) - 4) / 120, 0, 1)[:, None] * np.ones((1, r.shape[1])); e = np.arange(r.shape[1])
        if x < 0: m = np.minimum(m, np.clip((r.shape[1] - 5 - e) / 60, 0, 1))
        if x > 0: m = np.minimum(m, np.clip((e - 4) / 60, 0, 1))
        m = (m * m * (3 - 2 * m)).astype(np.float32)[..., None]; t[:] = t * (1 - m) + r * m; return (o + .5).astype(np.uint8)
    def shake(s, t): return np.eye(3)                                        # the ending is the calm one of version A
    def cam(s, i, t): return np.eye(3)
    def graphic(s, i, f):
        t = f / FPS
        if f >= 1314: return None
        if f < TITLE_END + 6 and E["next_in"] <= t <= E["end1"]: return X.sign_next, 0, 960
        if 814 <= f < 887: return X.ruler, 0, 960
        if 887 <= f < 1182:
            if t < E["cats"]: return None
            if f >= 1141: return X.cats, 0, 960
            return (lambda c, q: (s.shade(c, q), X.cats(c, q, True))), 0, 960
        if f >= 1182: Z = s.zoom(f); A = Z @ s.track("s7", min(f, 1296)) @ np.linalg.inv(Z); return (lambda c, q: (c.concat(R.g.mat(A)), X.closing_stay(c, q, A[0, 0]))), 0, 1100
    def shade(s, c, t):
        """over the sparring the top of the picture sinks a little, so light letters stand off the bright mat"""
        a = .34 * X.ease(t, E["cats"], .35); c.drawRect(X.skia.Rect.MakeWH(1080, 900), X.skia.Paint(Shader=X.skia.GradientShader.MakeLinear([(0, 0), (0, 900)], [X.skia.Color4f(.03, .09, .17, a * k).toColor() for k in (1, .92, .45, 0)], [0, .5, .75, 1])))
    def mask4(s, f, P, C, y0, y1):
        if any(a <= f < z for a, z in CUTAWAY): return np.zeros((y1 - y0, R.W), np.float32)
        return super().mask4(f, P, C @ s.zoom(f), y0, y1)


if __name__ == "__main__": B.Cut = Cut; B.N = N; B.main()
