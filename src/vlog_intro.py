"""
Vlog intro v2: "TRACES" - a black-and-white cut of source/intro_1.mp4 on its
original music, built as one continuous movement with no plain cuts.

Arc (output seconds, beat grid from render.py):
  0.00  memory    - the morning, muffled (music as if in his headphones):
                    shirt, street, drive, the empty venue, the poster.
                    Luminance dissolves, motion-matched whips.
  4.0   match     - push through the poster's face-off into his real face
  5.49  the hit   - feet into the rig light: the sound opens, we are inside
  6-12  the walk  - arena, tension; whips follow the footage's own motion
 12.0   portal    - the original edit's white silhouette strobes, then
                    becomes a window: the fight is already running inside
                    him; we push through it on the drop
 12.85  fight     - speed ramps on real impact frames, chronophotography
                    (camera-compensated multi-exposure) on the scramble
 21.8   victory   - the raised arm leaves a trace; the name is cut out of
                    black and the footage lives inside the letters

Usage: python3 vlog_intro.py OUT.mp4 [--width 3840] [--start S --end E]
                               [--frames t1,t2] [--audio mix.wav]
"""
import argparse, os, subprocess, sys, math
import numpy as np
import cv2
from scipy.interpolate import PchipInterpolator

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render as R
from render import (beat, FPS, clamp01, ease_out, ease_in_out, ease_out_expo,
                    FONT_ANTON, FONT_OSWALD)
from cinematic import Store, SCR, Lights

DUR = 25.8
END_T = beat(64)          # 24.851 the music stops
DROP = beat(33)           # 12.846
HIT = beat(14)            # 5.49  the music's first big hit


def B(n):
    return beat(n)


def smooth(x):
    x = clamp01(x)
    return x * x * (3 - 2 * x)


def ease_in(x):
    x = clamp01(x)
    return x * x * x


def sstep(a, b, x):
    return smooth((x - a) / (b - a))


# hard cuts in the source (first frame of every shot)
CUTF = [0, 15, 38, 62, 84, 109, 137, 210, 227, 272, 335, 385, 412, 444, 498, 549, 604, 635,
        709, 748, 862, 921, 975, 1021, 1046, 1085, 1290]


def shot_bounds(sec):
    f = sec * FPS + 0.5
    lo = max(c for c in CUTF if c <= f)
    hi = min(c for c in CUTF if c > f) - 1
    return lo, hi


# ---------------------------------------------------------------- tracking
class Track:
    """Planar track of one shot: homography ref -> every frame (LK features,
    RANSAC), computed on the 960 store; used in fractions of the frame."""
    cache = {}

    def __init__(self, lo, hi, ref):
        key = (lo, hi, ref)
        if key in Track.cache:
            self.H = Track.cache[key]
            return
        mm = np.memmap(f'{SCR}/store_960x540.u8', np.uint8, 'r', shape=(int(R.DUR * FPS), 540, 960))
        g = lambda i: cv2.resize(mm[i], (480, 270), interpolation=cv2.INTER_AREA)
        H = {ref: np.eye(3)}
        for rng in (range(ref + 1, hi + 1), range(ref - 1, lo - 1, -1)):
            prev = ref
            for i in rng:
                a, b = g(prev), g(i)
                pts = cv2.goodFeaturesToTrack(a, 400, 0.01, 6)
                Hs = np.eye(3)
                if pts is not None and len(pts) >= 8:
                    nxt, st, _ = cv2.calcOpticalFlowPyrLK(a, b, pts, None, winSize=(21, 21), maxLevel=3)
                    ok = st.ravel() == 1
                    if ok.sum() >= 8:
                        M, inl = cv2.estimateAffinePartial2D(pts[ok], nxt[ok], method=cv2.RANSAC,
                                                             ransacReprojThreshold=1.5)
                        if M is not None:
                            Hs = np.vstack([M, [0, 0, 1]])
                H[i] = Hs @ H[prev]
                prev = i
        # to fraction coordinates
        S = np.diag([1 / 480, 1 / 270, 1.0]); Si = np.linalg.inv(S)
        self.H = {k: S @ v @ Si for k, v in H.items()}
        Track.cache[key] = self.H

    def map(self, k, p):
        k = int(round(k))
        k = min(max(k, min(self.H)), max(self.H))
        v = self.H[k] @ np.array([p[0], p[1], 1.0])
        return v[0] / v[2], v[1] / v[2]

    def between(self, ka, kb):
        """fraction-space transform taking frame ka onto frame kb."""
        ka = min(max(int(round(ka)), min(self.H)), max(self.H))
        kb = min(max(int(round(kb)), min(self.H)), max(self.H))
        return self.H[kb] @ np.linalg.inv(self.H[ka])


# ------------------------------------------------------------------ grade
GRADES = {   # contrast, lift, gain, gamma
    'mem':   (0.22, 0.030, 0.97, 0.96),   # morning: soft, lifted, like a memory
    'arena': (0.42, 0.000, 1.04, 1.06),
    'fight': (0.36, 0.004, 1.05, 1.00),
    'vic':   (0.40, 0.000, 1.04, 1.03),
}


class Look:
    def __init__(self, W, H):
        self.W, self.H = W, H
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / math.sqrt(2)
        self.vig = (1 - 0.32 * r ** 2.2).astype(np.float32)
        rng = np.random.default_rng(23)
        self.grain = []
        for i in range(8):
            g = rng.standard_normal((H // 2, W // 2)).astype(np.float32)
            g = cv2.GaussianBlur(g, (0, 0), 0.75)
            self.grain.append(cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR))
        self.x = np.linspace(0, 1, 1024, dtype=np.float32)
        self.luts = {}

    def lut(self, key):
        if key not in self.luts:
            c, lift, gain, gam = GRADES[key]
            y = self.x ** gam
            s = y * y * (3 - 2 * y)
            y = y + c * (s - y)
            y = lift + y * (gain - lift)
            self.luts[key] = np.clip(y, 0, 1.2).astype(np.float32)
        return self.luts[key]

    def tone(self, f, key):
        return self.lut(key)[np.clip(f * 1023, 0, 1023).astype(np.int32)]

    def post(self, f, k, grain=0.020, halation=1.0):
        W = self.W
        if halation > 0:
            small = cv2.resize(f, (W // 4, self.H // 4), interpolation=cv2.INTER_AREA)
            hot = np.clip(small - 0.72, 0, None)
            h = cv2.GaussianBlur(hot, (0, 0), W / 4 * 0.004) * 0.45 + \
                cv2.GaussianBlur(hot, (0, 0), W / 4 * 0.018) * 0.35
            f = f + cv2.resize(h, (W, self.H), interpolation=cv2.INTER_LINEAR) * halation
        f = f * self.vig
        g = self.grain[k % len(self.grain)]
        if k % 2:
            g = g[::-1, ::-1]
        return f + g * grain * (0.35 + 2.6 * np.clip(f, 0, 1) * (1 - np.clip(f, 0, 1)))


# ------------------------------------------------------------- utilities
def warp_sc(f, s, P, Q, W, H, border=cv2.BORDER_REFLECT, flags=cv2.INTER_LINEAR):
    """scale by s about P (fractions) and put P at Q (fractions)."""
    if abs(s - 1) < 1e-5 and abs(P[0] - Q[0]) < 1e-6 and abs(P[1] - Q[1]) < 1e-6:
        return f
    M = np.float32([[s, 0, Q[0] * W - s * P[0] * W], [0, s, Q[1] * H - s * P[1] * H]])
    return cv2.warpAffine(f, M, (W, H), flags=flags, borderMode=border)


def shift_avg(f, dx, dy, n):
    """average of n copies shifted along (dx, dy) (pixels, centred)."""
    h, w = f.shape
    acc = np.zeros_like(f)
    for i in range(n):
        a = (i / (n - 1) - 0.5) if n > 1 else 0.0
        M = np.float32([[1, 0, dx * a], [0, 1, dy * a]])
        acc += cv2.warpAffine(f, M, (w, h), borderMode=cv2.BORDER_REFLECT)
    return acc / n


def dir_blur(f, dx, dy):
    """motion blur along (dx, dy) full-res pixels, done at half resolution."""
    L = math.hypot(dx, dy)
    if L < 2:
        return f
    H, W = f.shape
    sm = cv2.resize(f, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    n = int(min(28, max(3, L / 2 / 5)))
    sm = shift_avg(sm, dx / 2, dy / 2, n)
    return cv2.resize(sm, (W, H), interpolation=cv2.INTER_LINEAR)


def radial_blur(f, P, amt):
    """zoom blur about P (fractions); amt = relative scale spread."""
    if amt < 0.004:
        return f
    H, W = f.shape
    sm = cv2.resize(f, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    n = int(min(20, max(3, amt * 60)))
    acc = np.zeros_like(sm)
    for i in range(n):
        s = 1 + amt * (i / (n - 1) - 0.5)
        acc += warp_sc(sm, s, P, P, W // 2, H // 2)
    return cv2.resize(acc / n, (W, H), interpolation=cv2.INTER_LINEAR)


# ------------------------------------------------------------------ clips
class Clip:
    """keys: [(output_t, source_s), ...] monotone; PCHIP between them, so a
    speed ramp is just a denser or sparser pair of keys.
    cam: [(u, scale, Px, Py, Qx, Qy)] keyframes (u in 0..1 over the clip)."""

    def __init__(self, name, keys, grade, cam=None, tin=None, fx=None, track=None):
        self.name = name
        self.keys = keys
        ts = np.array([k[0] for k in keys]); ss = np.array([k[1] for k in keys])
        self.o0, self.o1 = ts[0], ts[-1]
        self.fn = PchipInterpolator(ts, ss)
        self.lo, self.hi = shot_bounds((ss[0] + ss[-1]) / 2)
        self.grade = grade
        self.cam = cam or [(0, 1.0, .5, .5, .5, .5), (1, 1.0, .5, .5, .5, .5)]
        self.tin = tin or dict(type='cut')
        self.fx = fx or {}
        self.track = track

    def src(self, t):
        return float(self.fn(min(max(t, self.o0), self.o1))) * FPS

    def camera(self, t):
        u = clamp01((t - self.o0) / (self.o1 - self.o0))
        ks = self.cam
        for a, b in zip(ks, ks[1:]):
            if a[0] <= u <= b[0]:
                e = smooth((u - a[0]) / max(1e-6, b[0] - a[0]))
                return tuple(a[i] + (b[i] - a[i]) * e for i in range(1, 6))
        k = ks[-1] if u > ks[-1][0] else ks[0]
        return k[1:]


# -------------------------------------------------------------- timeline
# poster: points tracked on the poster (fractions of the frame at ref 110)
POSTER_TXT = (0.462, 0.655)     # "ADCC SERBIAN NATIONALS 2026"
POSTER_FACE = (0.375, 0.405)    # left fighter's eye line
FACE_B = (0.285, 0.410)         # Andrej's face in the next shot

CLIPS = [
    # ---- memory (muffled) -------------------------------------------
    Clip('shirt', [(0.0, 1.25), (B(3), 1.67)], 'mem',
         cam=[(0, 1.10, .5, .5, .5, .5), (1, 1.03, .5, .5, .5, .5)],
         tin=dict(type='fadein', d=0.55)),
    Clip('street', [(B(2), 0.03), (B(5), 0.29)], 'mem',
         cam=[(0, 1.00, .5, .5, .5, .5), (1, 1.07, .5, .45, .5, .5)],
         tin=dict(type='luma', soft=0.45)),
    Clip('drive', [(B(4.5), 0.31), (B(7), 0.74)], 'mem',
         cam=[(0, 1.05, .5, .5, .5, .5), (1, 1.05, .5, .5, .5, .5)],
         tin=dict(type='whip', d=(-1, 0), L=0.30)),
    Clip('floor', [(B(6.5), 1.69), (B(9.25), 2.17)], 'mem',
         cam=[(0, 1.08, .55, .55, .5, .5), (1, 1.0, .5, .5, .5, .5)],
         tin=dict(type='whip', d=(-1, 0), L=0.22)),
    Clip('poster', [(B(8.25), 2.19), (B(10.75), 2.73)], 'mem',
         cam='poster', track=(109, 136, 110),
         tin=dict(type='luma', soft=0.5)),
    Clip('face', [(B(10.1), 4.20), (B(12.25), 4.53)], 'mem',
         cam=[(0, 1.18, FACE_B[0], FACE_B[1], .5, .45), (1, 1.08, FACE_B[0], FACE_B[1], .42, .45)],
         tin=dict(type='zoom')),
    Clip('feet', [(B(11.75), 4.56), (B(14.25), 5.42)], 'mem',
         cam=[(0, 1.06, .5, .5, .5, .5), (1, 1.0, .5, .5, .5, .5)],
         tin=dict(type='whip', d=(0, 1), L=0.28)),
    # ---- the walk (sound opens on the hit) ----------------------------
    Clip('rig', [(B(13.75), 5.63), (B(18), 6.69)], 'arena',
         cam=[(0, 1.12, .5, .45, .5, .5), (1, 1.02, .5, .45, .5, .5)],
         tin=dict(type='light'), fx=dict(lights=0.8)),
    Clip('shoulder', [(B(17), 7.71), (B(20), 8.23)], 'arena',
         cam=[(0, 1.0, .5, .5, .5, .5), (1, 1.06, .6, .5, .6, .5)],
         tin=dict(type='luma', soft=0.4), fx=dict(lights=0.5)),
    Clip('behind', [(B(19), 6.71), (B(22), 7.69)], 'arena',
         cam=[(0, 1.04, .5, .5, .5, .5), (1, 1.10, .5, .45, .5, .5)],
         tin=dict(type='luma', soft=0.4)),
    Clip('wide', [(B(21.5), 8.25), (B(24), 8.87)], 'arena',
         cam=[(0, 1.10, .5, .5, .5, .5), (1, 1.02, .5, .5, .5, .5)],
         tin=dict(type='whip', d=(1, -0.3), L=0.22)),
    Clip('back', [(B(23.5), 9.97), (B(27), 10.97)], 'arena',
         cam=[(0, 1.02, .5, .5, .5, .5), (1, 1.10, .5, .4, .5, .45)],
         tin=dict(type='whip', d=(1, -0.4), L=0.26)),
    Clip('warmup', [(B(26), 11.0), (B(27.6), 11.42), (B(28.4), 11.56), (B(29), 12.07)], 'arena',
         cam=[(0, 1.04, .5, .5, .5, .5), (1, 1.0, .5, .5, .5, .5)],
         tin=dict(type='luma', soft=0.35)),
    Clip('handshake', [(B(28.5), 12.09), (B(31), 12.66)], 'arena',
         cam=[(0, 1.0, .5, .5, .5, .5), (1, 1.12, .5, .45, .5, .45)],
         tin=dict(type='whip', d=(-1, 0), L=0.24)),
    # ---- portal: the original strobe silhouette becomes a window ------
    # (the fight clip below starts here, seen only inside the silhouette)
    Clip('portal', [(B(31), 5.44), (DROP + 0.04, 5.62)], 'arena',
         tin=dict(type='portal')),
    # ---- fight --------------------------------------------------------
    Clip('takedown', [(B(31), 12.71), (DROP, 12.80), (DROP + 0.35, 12.92), (B(37.25), 14.16)], 'fight',
         tin=dict(type='under')),
    Clip('scramble', [(B(36.75), 15.38), (B(39.5), 16.00), (B(40.6), 16.20), (B(41.25), 16.42)], 'fight',
         cam=[(0, 1.04, .5, .5, .5, .5), (1, 1.10, .5, .5, .5, .5)],
         tin=dict(type='whip', d=(1, 0), L=0.24),
         fx=dict(chrono=dict(n=4, step=5, w=0.5, env=(B(37.2), B(39.0)), dark=False)), track=(748, 861, 800)),
    Clip('sweep', [(B(41), 17.26), (B(41.9), 17.38), (B(43.4), 17.56), (B(44.25), 18.02)], 'fight',
         cam=[(0, 1.10, .5, .5, .5, .5), (1, 1.02, .5, .5, .5, .5)],
         tin=dict(type='whip', d=(1, 0.2), L=0.20)),
    Clip('pass', [(B(44), 19.52), (B(45.2), 19.70), (B(46.4), 19.90), (B(47.25), 20.32)], 'fight',
         cam=[(0, 1.02, .5, .5, .5, .5), (1, 1.08, .5, .5, .5, .5)],
         tin=dict(type='whip', d=(-1, 0), L=0.20)),
    Clip('slam', [(B(47), 20.44), (B(48.3), 20.64), (B(49.2), 20.78), (B(50.25), 20.91)], 'fight',
         cam=[(0, 1.06, .5, .5, .5, .5), (1, 1.0, .5, .5, .5, .5)],
         tin=dict(type='whip', d=(0, 1), L=0.20)),
    Clip('control', [(B(50), 18.44), (B(51.1), 18.62), (B(52.2), 18.80), (B(53.75), 19.47)], 'fight',
         cam=[(0, 1.0, .5, .5, .5, .5), (1, 1.07, .5, .5, .5, .5)],
         tin=dict(type='whip', d=(1, 0), L=0.20)),
    Clip('choke', [(B(53), 20.94), (B(56.5), 21.68)], 'fight',
         cam=[(0, 1.02, .5, .5, .5, .5), (1, 1.14, .5, .45, .5, .45)],
         tin=dict(type='luma', soft=0.35)),
    # ---- victory ------------------------------------------------------
    Clip('victory', [(B(55.75), 21.72), (B(57.5), 22.10), (B(59), 22.62), (END_T, 23.30), (DUR, 23.30)], 'vic',
         cam=[(0, 1.10, .5, .45, .5, .45), (1, 1.0, .5, .45, .5, .45)],
         tin=dict(type='luma', soft=0.5),
         fx=dict(chrono=dict(n=4, step=5, w=0.42, env=(B(57.6), B(60.0)), dark=False)), track=(1085, 1289, 1130)),
]
CL = {c.name: c for c in CLIPS}


# ----------------------------------------------------------------- render
class Renderer:
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.store = Store(W, H)
        self.look = Look(W, H)
        self.lights = Lights(W, H)
        self.tracks = {}
        for c in CLIPS:
            if c.track:
                self.tracks[c.name] = Track(*c.track)
        self.title = Knockout(W, H)

    # -- one clip, graded, no global post
    def clip_frame(self, c, t):
        s = min(max(c.src(t), c.lo), c.hi)
        f, _ = self.store.at(s, hi=c.hi)
        if 'chrono' in c.fx:
            f = self.chrono(c, f, s, t)
        Pq = self.cam_of(c, t, s)
        f = warp_sc(f, Pq[0], Pq[1:3], Pq[3:5], self.W, self.H)
        lt = c.fx.get('lights', 0.0)
        if lt > 0:
            f = self.light_fx(f, t, lt)
        return self.look.tone(f, c.grade)

    def cam_of(self, c, t, s):
        if c.cam == 'poster':
            # reads the printed title, then drifts up to the face-off; the
            # targets are tracked on the poster so the moves stay locked
            tr = self.tracks[c.name]
            u = clamp01((t - c.o0) / (c.o1 - c.o0))
            txt = tr.map(s, POSTER_TXT); face = tr.map(s, POSTER_FACE)
            e = smooth((u - 0.25) / 0.45)
            P = (txt[0] + (face[0] - txt[0]) * e, txt[1] + (face[1] - txt[1]) * e)
            sc = 1.55 + 0.75 * ease_in_out(u)
            Q = (0.5, 0.5 + (0.45 - 0.5) * e)
            return (sc, P[0], P[1], Q[0], Q[1])
        return c.camera(t)

    def light_fx(self, f, t, strength):
        rgb = np.repeat(f[..., None], 3, axis=2)
        rgb = self.lights.apply(rgb, f, t, strength)
        return rgb.mean(axis=2)

    def chrono(self, c, f, s, t):
        """Multi-exposure of the last n moments, each re-aligned to the
        current frame by the shot's planar track (the camera's own motion is
        removed, only the bodies leave traces)."""
        p = c.fx['chrono']
        a, b = p['env']
        env = smooth((t - a) / 0.35) * (1 - smooth((t - (b - 0.35)) / 0.35))
        if env <= 0.01:
            return f
        tr = self.tracks[c.name]
        out = f.copy()
        W, H = self.W, self.H
        Sm = np.diag([W, H, 1.0]); Si = np.diag([1 / W, 1 / H, 1.0])
        dark = p.get('dark', True)
        for i in range(p['n'], 0, -1):
            se = s - i * p['step'] * (1 + 0.15 * i)
            if se < c.lo:
                continue
            e = self.store.raw(int(round(se)))
            Hm = Sm @ tr.between(se, s) @ Si
            e = cv2.warpPerspective(e, Hm, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            w = env * p.get('w', 0.62) * (0.72 ** (i - 1))
            # darker bodies over the white mat; brighter skin over the dark
            # arena for the victory (lighten) - each keeps the present on top
            ble = np.minimum(out, e) if dark else np.maximum(out, e)
            out = out + (ble - out) * w
        return out

    # -- transitions (frames already graded)
    def blend(self, A, B, cA, cB, t):
        p = clamp01((t - cB.o0) / (cA.o1 - cB.o0))
        ty = cB.tin['type']
        W, H = self.W, self.H
        if ty == 'luma':
            return self.luma(A, B, p, cB.tin.get('soft', 0.4))
        if ty == 'whip':
            dx, dy = cB.tin['d']
            n = math.hypot(dx, dy); dx, dy = dx / n, dy / n
            L = cB.tin.get('L', 0.25) * W
            if p < 0.5:
                e = ease_in(p / 0.5)
            else:
                e = 1 - ease_out((p - 0.5) / 0.5)
            off = L * 0.55 * e
            bl = L * e
            mix = sstep(0.40, 0.60, p)
            fa = dir_blur(warp_sc(A, 1, (.5, .5), (.5 + dx * off / W, .5 + dy * off / H), W, H), dx * bl, dy * bl) \
                if mix < 1 else None
            fb = dir_blur(warp_sc(B, 1, (.5, .5), (.5 - dx * off / W, .5 - dy * off / H), W, H), dx * bl, dy * bl) \
                if mix > 0 else None
            if fa is None:
                return fb
            if fb is None:
                return fa
            return fa * (1 - mix) + fb * mix
        if ty == 'light':
            ea = ease_in(clamp01(p / 0.55))
            eb = 1 - ease_out(clamp01((p - 0.45) / 0.55))
            mix = sstep(0.42, 0.58, p)
            def burn(f, e):
                if e < 0.003:
                    return f
                g = 1 - (1 - np.clip(f, 0, 1)) ** (1 + 14 * e)
                sm = cv2.resize(g, (W // 8, H // 8), interpolation=cv2.INTER_AREA)
                bloom = cv2.resize(cv2.GaussianBlur(sm, (0, 0), W / 8 * 0.03), (W, H))
                return g + (1 - g) * bloom * e * 0.9
            fa = burn(A, ea) if mix < 1 else 0
            fb = burn(B, eb) if mix > 0 else 0
            return fa * (1 - mix) + fb * mix
        if ty == 'zoom':
            # push through the poster's fighter into Andrej's face
            pa = self.poster_face_now(cA, t)
            za = 1 + 2.4 * ease_in(p)
            ra = 0.5 * ease_in(p)
            fa = radial_blur(warp_sc(A, za, pa, pa, W, H), pa, ra)
            # B arrives still moving forward, its face starting where A's was
            pb_nat = (0.5, 0.45)
            eb = ease_out(p)
            q = (pa[0] + (pb_nat[0] - pa[0]) * eb, pa[1] + (pb_nat[1] - pa[1]) * eb)
            zb = 1.9 - 0.9 * eb
            cam = cB.camera(t)
            fb = B
            # re-centre B so the face sits at q (B already has its camera)
            fb = warp_sc(fb, zb, cam[3:5], q, W, H)
            fb = radial_blur(fb, q, 0.45 * (1 - eb))
            mix = sstep(0.30, 0.62, p)
            return fa * (1 - mix) + fb * mix
        if ty == 'under':
            return B
        return B if p >= 0.5 else A

    def poster_face_now(self, c, t):
        """where the poster face sits in the output frame at time t."""
        s = min(max(c.src(t), c.lo), c.hi)
        sc, Px, Py, Qx, Qy = self.cam_of(c, t, s)
        fx, fy = self.tracks[c.name].map(s, POSTER_FACE)
        return (Qx + sc * (fx - Px), Qy + sc * (fy - Py))

    def luma(self, A, B, p, soft):
        """dissolve led by light: B's brights and A's darks go first."""
        W, H = self.W, self.H
        sa = cv2.resize(A, (W // 8, H // 8), interpolation=cv2.INTER_AREA)
        sb = cv2.resize(B, (W // 8, H // 8), interpolation=cv2.INTER_AREA)
        key = 0.65 * np.clip(sb, 0, 1) + 0.35 * (1 - np.clip(sa, 0, 1))
        key = cv2.GaussianBlur(key, (0, 0), 3)
        key = (key - key.min()) / (key.max() - key.min() + 1e-6)
        a = np.clip((p * (1 + soft) - (1 - key)) / soft, 0, 1)
        a = a * a * (3 - 2 * a)
        a = cv2.resize(a, (W, H), interpolation=cv2.INTER_LINEAR)
        return A + (B - A) * a

    # -- portal
    def portal(self, c, t, inside):
        """Silhouette frames of the original walk-out strobe: first they
        flicker (as in the original), then the white figure becomes a window
        on the fight; on the last beat we push through it."""
        W, H = self.W, self.H
        s = min(max(c.src(t), c.lo), c.hi)
        # the source strobe alternates white (even) / black (odd) figures
        k = min(int(s) // 2 * 2, 280)
        bg = self.store.raw(k)
        ph = t - c.o0
        step = int(ph / (B(1) / 4))
        if step < 4 and step % 2 == 1:
            # strobe: the original's black figure, untouched
            blk = self.store.raw(k + 1)
            return self.look.tone(blk, 'arena')
        m = (bg > 0.86).astype(np.uint8)
        n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
        big = [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] > 0.004 * W * H]
        m = np.isin(lab, big).astype(np.float32)
        ys, xs = np.nonzero(m[::8, ::8])
        cx, cy = (xs.mean() * 8 / W, ys.mean() * 8 / H) if len(xs) else (0.5, 0.5)
        # torso centre: a little above the centroid
        cy -= 0.05
        m = cv2.GaussianBlur(m, (0, 0), 1.2 * W / 3840 + 0.4)
        # push through on the last beat
        u = clamp01((t - (DROP - 0.42)) / 0.42)
        zs = 1 + 11 * ease_in(u) ** 1.2
        bgz = warp_sc(bg, zs, (cx, cy), (cx + (0.5 - cx) * ease_in(u), cy + (0.47 - cy) * ease_in(u)), W, H)
        mz = warp_sc(m, zs, (cx, cy), (cx + (0.5 - cx) * ease_in(u), cy + (0.47 - cy) * ease_in(u)), W, H,
                     border=cv2.BORDER_CONSTANT)
        bgt = self.look.tone(bgz, 'arena') * 0.78
        # flicker: the first beat alternates white figure / window like the
        # original strobe, then the window holds
        if step < 4:
            # strobe: white figure (slightly off paper-white)
            return bgt * (1 - mz) + 0.90 * mz
        # rim of light where the window meets the arena
        mb = (mz > 0.5).astype(np.uint8)
        rr = max(1, int(round(3 * W / 3840)))
        edge = cv2.dilate(mb, np.ones((2 * rr + 1, 2 * rr + 1), np.uint8)).astype(np.float32) - mb
        sm = cv2.resize(edge, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        glow = cv2.resize(cv2.GaussianBlur(sm, (0, 0), W / 4 * 0.006), (W, H))
        out = bgt * (1 - mz) + inside * mz
        out = out + (1 - out) * (edge * 0.55 + glow * 1.3) * (1 - u)
        if u > 0.7:
            out = out + (inside - out) * smooth((u - 0.7) / 0.3)
        return out

    def frame(self, t, k):
        act = [c for c in CLIPS if c.o0 - 1e-9 <= t < c.o1]
        W, H = self.W, self.H
        if 'portal' in [c.name for c in act]:
            ins = self.clip_frame(CL['takedown'], t)
            prev = [c for c in act if c.name == 'handshake']
            f = self.portal(CL['portal'], t, ins)
            if prev:
                cA = prev[0]; cB = CL['portal']
                p = clamp01((t - cB.o0) / (cA.o1 - cB.o0))
                f = self.luma(self.clip_frame(cA, t), f, p, 0.35)
            gkey = 'arena'
        else:
            act = [c for c in act if c.name != 'takedown' or t >= DROP]
            if not act:
                f = np.zeros((H, W), np.float32)
            elif len(act) == 1:
                c = act[0]
                f = self.clip_frame(c, t)
                if c.tin['type'] == 'fadein':
                    d = c.tin['d']
                    if t < d:
                        f = self.luma(np.zeros_like(f), f, smooth(t / d), 0.6)
            else:
                cA, cB = act[0], act[-1]
                f = self.blend(self.clip_frame(cA, t), self.clip_frame(cB, t), cA, cB, t)
        # victory: the name cut out of black
        if t >= self.title.t0:
            f = self.title.apply(f, t)
        grain = 0.024 if t < HIT else 0.018
        f = self.look.post(f, k, grain=grain)
        if t > DUR - 0.5:
            f = f * (1 - smooth((t - (DUR - 0.5)) / 0.45))
        return np.clip(f, 0, 1)


# --------------------------------------------------------------- the name
class Knockout:
    """VELANAC as a window: from b60 the frame darkens outside the letters,
    which pull back from very large (we start inside a letter) to rest;
    ANDREJ and the event line settle in, footage freezes when music stops."""

    def __init__(self, W, H):
        from PIL import Image, ImageDraw, ImageFont
        self.W, self.H = W, H
        self.t0 = B(60)
        u = W / 3840
        def text_mask(txt, font, size, track):
            f = ImageFont.truetype(font, int(size))
            adv = [f.getlength(ch) for ch in txt]
            tw = sum(adv) + track * size * (len(txt) - 1)
            bb = f.getbbox(txt)
            im = Image.new('L', (int(tw + 40), int(bb[3] + 40)), 0)
            d = ImageDraw.Draw(im); x = 20
            for ch, a in zip(txt, adv):
                d.text((x, 20), ch, font=f, fill=255); x += a + track * size
            a = np.asarray(im, np.float32) / 255
            ys, xs = np.nonzero(a > 0)
            return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        big = text_mask('VELANAC', FONT_ANTON, 900 * u, 0.02)
        sc = (0.80 * W) / big.shape[1]
        big = cv2.resize(big, (int(big.shape[1] * sc), int(big.shape[0] * sc)), interpolation=cv2.INTER_AREA)
        self.big = np.zeros((H, W), np.float32)
        y0 = int(H * 0.52 - big.shape[0] / 2); x0 = (W - big.shape[1]) // 2
        self.big[y0:y0 + big.shape[0], x0:x0 + big.shape[1]] = big
        self.big_box = (x0, y0, big.shape[1], big.shape[0])
        # point inside a letter to start from (centre of the second A's bowl-free stem)
        self.cpt = ((x0 + big.shape[1] * 0.5) / W, (y0 + big.shape[0] * 0.5) / H)
        sm = text_mask('ANDREJ', FONT_OSWALD, 120 * u, 0.55)
        self.small = sm
        self.small_xy = ((W - sm.shape[1]) // 2, y0 - sm.shape[0] - int(70 * u))
        ln = text_mask('ADCC SERBIAN NATIONALS  2026', FONT_OSWALD, 52 * u, 0.42)
        self.line = ln
        self.line_xy = ((W - ln.shape[1]) // 2, y0 + big.shape[0] + int(80 * u))
        # find a pixel inside a letter near the centre to fly out of
        cy = y0 + big.shape[0] // 2
        row = self.big[cy]
        xs = np.nonzero(row > 0.99)[0]
        xc = xs[np.argmin(np.abs(xs - W / 2))] if len(xs) else W // 2
        self.cpt = (xc / W, cy / H)

    def apply(self, f, t):
        W, H = self.W, self.H
        u = clamp01((t - self.t0) / (B(62.4) - self.t0))
        e = ease_out_expo(u) if u < 1 else 1.0
        # the letters pull back from 9x, around a point inside a stem
        s = 9.0 - 8.0 * (1 - (1 - u) ** 3)
        m = warp_sc(self.big, s, self.cpt, self.cpt, W, H, border=cv2.BORDER_CONSTANT)
        dark = smooth((t - self.t0) / 0.5)
        outside = f * (1 - 0.93 * dark)
        inside = f + (np.clip(0.30 + 0.85 * f, 0, 1) - f) * dark
        out = outside * (1 - m) + inside * m
        # thin light on the letter edges once they rest
        if u > 0.6:
            edge = np.abs(cv2.Laplacian(m, cv2.CV_32F, ksize=3))
            out = out + np.clip(edge, 0, 1) * 0.25 * smooth((u - 0.6) / 0.4)
        a1 = smooth((t - B(61.6)) / 0.6)
        if a1 > 0:
            x, y = self.small_xy
            h, w = self.small.shape
            dy = int((1 - a1) * 18 * W / 3840)
            reg = out[y + dy:y + dy + h, x:x + w]
            reg += (0.94 - reg) * self.small * a1
        a2 = smooth((t - B(62.6)) / 0.6)
        if a2 > 0:
            x, y = self.line_xy
            h, w = self.line.shape
            reg = out[y:y + h, x:x + w]
            reg += (0.72 - reg) * self.line * a2
        return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--width', type=int, default=3840)
    ap.add_argument('--start', type=float, default=0.0)
    ap.add_argument('--end', type=float, default=DUR)
    ap.add_argument('--crf', type=int, default=16)
    ap.add_argument('--preset', default='medium')
    ap.add_argument('--audio', default=None)
    ap.add_argument('--frames', default=None)
    args = ap.parse_args()
    W = args.width; H = int(round(W * 9 / 16 / 2)) * 2
    rd = Renderer(W, H)
    k0 = int(round(args.start * FPS)); k1 = int(round(args.end * FPS))
    dump = set()
    if args.frames:
        dump = {int(round(float(x) * FPS)) for x in args.frames.split(',')}
    enc = None
    if not dump:
        cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'gray',
               '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-']
        if args.audio:
            cmd += ['-ss', f'{args.start:.4f}', '-t', f'{(k1 - k0) / FPS:.4f}', '-i', args.audio,
                    '-map', '0:v', '-map', '1:a', '-c:a', 'aac', '-b:a', '320k']
        cmd += ['-c:v', 'libx264', '-preset', args.preset, '-crf', str(args.crf),
                '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-tune', 'film',
                '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
                '-movflags', '+faststart', args.out]
        enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for k in range(k0, k1):
        if dump and k not in dump:
            continue
        t = k / FPS
        f = rd.frame(t, k)
        o = (f * 255 + 0.5).astype(np.uint8)
        if k in dump:
            cv2.imwrite(os.path.join(os.path.dirname(args.out) or '.', f'frame_{t:06.2f}.png'), o)
        if enc:
            enc.stdin.write(o.tobytes())
        if k % 50 == 0:
            print(f'frame {k} t={t:.2f}', flush=True)
    if enc:
        enc.stdin.close(); enc.wait()


if __name__ == '__main__':
    main()
