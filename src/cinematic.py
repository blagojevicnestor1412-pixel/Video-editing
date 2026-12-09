"""
Cinematic intro: a re-imagined cut of source/intro_1.mp4 on its own soundtrack.

Structure (output seconds, beat grid from render.py):
  0.00  cold open   - flash-forward into the scramble in slow motion, freeze
  1.62  rewind      - the whole day runs backwards (smeared reverse) to the street
  2.39  arrival     - 2.39:1 letterbox, airy grade, captions living in the bars
  5.49  walk-out    - silhouette under the rig: light rays, anamorphic streaks, haze
 10.14  "60"        - giant numerals behind the athlete (BiRefNet matte)
 12.46  black beat  - one beat of nothing before the drop
 12.85  drop        - bars snap open, back into the moment from the cold open
 22.91  victory     - isolation + name behind him (render.victory)
 24.85  end card    - music stops, title on black

Usage: python3 cinematic.py OUT.mp4 [--width 3840] [--start S --end E]
                              [--frames t1,t2] [--audio mix.wav]
"""
import argparse, os, subprocess, sys, math
import numpy as np
import cv2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render as R
import cinematic_sound as CS
from render import (beat, BEAT, FPS, SRC, CROP_W, CROP_H, CROP_X, CROP_Y, SRC_W, SRC_H,
                    clamp01, ease_out, ease_in_out, ease_out_expo, TextCache, BigTitle,
                    FONT_ANTON, FONT_OSWALD, FONT_MONO, VIC_RAISE_OUT, interp, Mattes)

DUR = 25.8
SCR = '/tmp/claude-0/s/478637036063/scratchpad'
END_T = beat(64)                       # 24.851: the music stops
DROP = beat(33)                        # 12.846

def ease_in(x):
    x = clamp01(x); return x * x * x

# ------------------------------------------------------------ frame store
class Store:
    """All source frames, cropped (burned-in text removed) and scaled to the
    output size, in a uint8 memmap: random access for reverse/freeze/reorder."""
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.n = int(round(R.DUR * FPS))
        fn = f'{SCR}/store_{W}x{H}.u8'
        if not os.path.exists(fn) or os.path.getsize(fn) != self.n * W * H:
            vf = (f'crop={CROP_W:.2f}:{CROP_H:.2f}:{CROP_X:.2f}:{CROP_Y:.2f},'
                  f'scale={W}:{H}:flags=lanczos')
            tmp = fn + '.part'
            with open(tmp, 'wb') as out:
                subprocess.run(['ffmpeg', '-v', 'error', '-i', SRC, '-vf', vf, '-frames:v', str(self.n),
                                '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], stdout=out, check=True)
            os.replace(tmp, fn)
        self.mm = np.memmap(fn, np.uint8, 'r', shape=(self.n, H, W))
        dup = np.load(f'{SCR}/cin/dup.npy')[:self.n]
        # unique-content frames: slow motion interpolates between these only
        self.U = np.array([i for i in range(self.n) if not dup[i]])
    def raw(self, i):
        i = int(min(max(i, 0), self.n - 1))
        return self.mm[i].astype(np.float32) / 255.0
    def at(self, s, extras=None, hi=None, snap=False):
        """Frame at fractional source frame position s (flow-interpolated
        between unique frames). extras(i) -> list of planes warped alike.
        hi: last frame of the shot (never read or blend across a cut).
        snap: nearest frame, no in-betweens (for the original's strobe)."""
        if hi is not None:
            s = min(s, hi)
        if snap:
            i = int(round(s)) if hi is None else min(int(round(s)), hi)
            return self.raw(i), (extras(i) if extras else None)
        U = self.U
        j = int(np.searchsorted(U, s, side='right')) - 1
        j = min(max(j, 0), len(U) - 1)
        a = U[j]
        if j + 1 >= len(U):
            return self.raw(a), (extras(a) if extras else None)
        b = U[j + 1]
        if hi is not None and b > hi:
            return self.raw(a), (extras(a) if extras else None)
        fr = float((s - a) / (b - a))
        if fr < 0.1 or b - a > 6:      # long hold = a real freeze in the source
            return self.raw(a), (extras(a) if extras else None)
        if fr > 0.9:
            return self.raw(b), (extras(b) if extras else None)
        A, B = self.raw(a), self.raw(b)
        if extras:
            ea, eb = extras(a), extras(b)
            f, ex = interp(A, B, fr, list(zip(ea, eb)))
            return f, ex
        f, _ = interp(A, B, fr)
        return f, None

# --------------------------------------------------------------- timeline
# clip: (o0, o1, kind, params)
#  shot:   src=(s0, s1) seconds, ramp=(v0, v1, p0, p1) or None,
#          cam=(scale0, scale1, dx, dy) drift over the clip (fractions of W/H),
#          grade key
def b(n):
    return beat(n)

CLIPS = [
    (0.0, b(0), 'black', {}),
    # cold open: the scramble, slow, then frozen
    (b(0), b(3), 'shot', dict(src=(22.26, 22.62), cam=(1.03, 1.07, 0.0, 0.013), grade='cold')),
    (b(3), b(4), 'freeze', dict(src=22.62, cam=(1.07, 1.09, 0.0, 0.013), grade='cold')),
    (b(4), b(6), 'rewind', dict(src=(22.62, 0.02), cam=(1.09, 1.04, 0.0, 0.0), grade='cold')),
    # arrival
    (b(6), b(8), 'shot', dict(src=(0.02, 0.30), cam=(1.04, 1.08, 0.0, -0.01), grade='air')),
    (b(8), b(9), 'shot', dict(src=(1.70, 2.10), cam=(1.03, 1.06, 0.01, 0.0), grade='air')),
    (b(9), b(11), 'shot', dict(src=(2.20, 2.74), cam=(1.04, 1.12, 0.0, -0.02), grade='air')),
    (b(11), b(13), 'shot', dict(src=(3.30, 4.10), cam=(1.02, 1.06, 0.0, 0.0), grade='air')),
    (b(13), b(14), 'shot', dict(src=(4.62, 5.02), cam=(1.04, 1.06, 0.0, 0.0), grade='air')),
    # walk-out
    (b(14), b(17), 'shot', dict(src=(5.44, 6.68), cam=(1.0, 1.06, 0.0, 0.0), grade='rig', lights=1.0, snap=(272, 300), soften_white=True)),
    (b(17), b(19), 'shot', dict(src=(6.70, 7.44), cam=(1.02, 1.07, 0.0, 0.0), grade='rig', lights=0.6, ev=1.45)),
    (b(19), b(21), 'shot', dict(src=(7.70, 8.22), cam=(1.00, 1.05, -0.01, 0.0), grade='rig', lights=1.0)),
    (b(21), b(23), 'shot', dict(src=(8.24, 8.86), cam=(1.02, 1.06, 0.0, 0.0), grade='rig', lights=0.5)),
    (b(23), b(25), 'shot', dict(src=(8.90, 9.94), cam=(1.04, 1.12, 0.0, -0.01), grade='rig', lights=0.3)),
    (b(25), b(28), 'shot', dict(src=(9.96, 10.34), cam=(1.0, 1.06, 0.0, 0.0), grade='rig', lights=0.3)),
    # build
    (b(28), b(31), 'shot', dict(src=(10.98, 12.06), cam=(1.04, 1.08, 0.0, 0.0), grade='rig', lights=0.4)),
    (b(31), b(32), 'shot', dict(src=(12.10, 12.40), ramp=(1.0, 0.5, 0.2, 1.0), cam=(1.05, 1.12, 0.0, 0.0), grade='rig')),
    (b(32), b(33), 'black', {}),
    # the drop: back to the cold-open moment, now in full width
    (b(33), b(36), 'shot', dict(src=(12.74, 13.80), ramp=(0.35, 1.5, 0.30, 0.65), cam=(1.10, 1.02, 0.0, 0.0), grade='fight')),
    (b(36), b(38), 'shot', dict(src=(14.18, 14.94), cam=(1.0, 1.04, 0.0, 0.0), grade='fight')),
    (b(38), b(41), 'shot', dict(src=(14.96, 15.86), cam=(1.0, 1.05, 0.0, 0.0), grade='fight')),
    (b(41), b(43), 'shot', dict(src=(15.86, 16.12), cam=(1.06, 1.14, 0.0, 0.0), grade='fight')),
    (b(43), b(45), 'shot', dict(src=(17.24, 18.00), cam=(1.0, 1.03, 0.0, 0.0), grade='fight')),
    (b(45), b(48), 'shot', dict(src=(18.42, 19.48), cam=(1.0, 1.04, 0.0, 0.0), grade='fight')),
    (b(48), b(51), 'shot', dict(src=(19.50, 20.40), ramp=(1.2, 0.6, 0.4, 1.0), cam=(1.0, 1.05, 0.0, 0.0), grade='fight')),
    (b(51), b(53), 'shot', dict(src=(20.42, 20.90), cam=(1.0, 1.03, 0.0, 0.0), grade='fight')),
    (b(53), b(56), 'shot', dict(src=(20.92, 21.68), cam=(1.0, 1.10, 0.0, 0.0), grade='fight')),
    # victory (times match render.victory)
    (b(56), 22.357, 'vic', dict(src=(21.70, 22.30), grade='fight')),
    (22.357, VIC_RAISE_OUT, 'vic', dict(src=(22.30, 22.60), ramp=(1.0, 0.45, 0.0, 1.0), grade='fight')),
    (VIC_RAISE_OUT, END_T, 'vic', dict(src=(22.60, 23.40), ramp=(0.6, 0.42, 0.0, 0.4), grade='fight')),
    (END_T, DUR + 0.1, 'end', {}),
]

# first frame of every shot in the source (detected hard cuts)
CUTF = [15, 38, 62, 84, 109, 137, 210, 227, 272, 335, 385, 412, 444, 498, 549, 604, 635,
        709, 748, 862, 921, 975, 1021, 1046, 1085]

def shot_hi(s0):
    """Last source frame of the shot that contains source time s0."""
    f = s0 * FPS + 0.5
    nxt = [c for c in CUTF if c > f]
    return (nxt[0] - 1) if nxt else int(R.DUR * FPS) - 1

def clip_at(t):
    for c in CLIPS:
        if c[0] - 1e-9 <= t < c[1]:
            return c
    return CLIPS[-1]

def src_pos(c, u):
    """Clip + local fraction -> source position in frames."""
    p = c[3]
    s0, s1 = p['src']
    return (s0 + (s1 - s0) * R._ramp_F(u, p.get('ramp'))) * FPS

# ------------------------------------------------------------------ grade
GRADES = {   # contrast, lift, gain, gamma
    'cold':  (0.42, 0.000, 1.04, 1.00),
    'air':   (0.18, 0.030, 1.00, 0.94),
    'rig':   (0.34, 0.004, 1.02, 1.06),
    'fight': (0.32, 0.006, 1.03, 1.00),
}
class Look:
    def __init__(self, W, H):
        self.W, self.H = W, H
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / math.sqrt(2)
        self.vig = (1 - 0.30 * r ** 2.0).astype(np.float32)
        rng = np.random.default_rng(11)
        self.grain = []
        for i in range(8):
            g = rng.standard_normal((H // 2, W // 2)).astype(np.float32)
            g = cv2.GaussianBlur(g, (0, 0), 0.7)
            self.grain.append(cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR))
        self.x = np.linspace(0, 1, 1024, dtype=np.float32)
        self.luts = {}
        # split tone: cool ink-blue shadows, warm silver highlights
        self.sh = np.array([0.80, 0.97, 1.22], np.float32)     # multipliers (B,G,R order handled at out)
        self.hi = np.array([1.035, 1.0, 0.95], np.float32)
    def lut(self, key):
        if key not in self.luts:
            c, lift, gain, gam = GRADES[key]
            x = self.x
            y = x ** gam
            s = y * y * (3 - 2 * y)
            y = y + c * (s - y)
            y = lift + y * (gain - lift)
            self.luts[key] = np.clip(y, 0, 1.2).astype(np.float32)
        return self.luts[key]
    def tone(self, f, key):
        idx = np.clip(f * 1023, 0, 1023).astype(np.int32)
        return self.lut(key)[idx] * self.vig
    def to_rgb(self, f):
        """gray -> RGB with split toning (returns R,G,B planes stacked)."""
        w = np.clip(f, 0, 1)
        ws = (1 - w) ** 2 * 0.55          # shadow weight
        wh = w ** 2 * 0.6                  # highlight weight
        out = np.empty(f.shape + (3,), np.float32)
        # R, G, B
        for ch, (ms, mh) in enumerate(zip((0.86, 0.97, 1.16), (1.04, 1.0, 0.93))):
            out[..., ch] = f * (1 + ws * (ms - 1) + wh * (mh - 1))
        return out
    def grain_add(self, rgb, k, amt=0.018):
        g = self.grain[k % len(self.grain)]
        if k % 2:
            g = g[::-1, ::-1]
        l = rgb[..., 1]
        rgb += (g * amt * (0.35 + 2.6 * l * (1 - l)))[..., None]
        return rgb

# ------------------------------------------------------------ light fx
class Lights:
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.sw, self.sh = W // 4, H // 4
        rng = np.random.default_rng(5)
        # haze texture: fractal noise, 2x wide so it can drift
        n = np.zeros((self.sh, self.sw * 2), np.float32)
        for o, amp in ((8, 1.0), (16, 0.5), (32, 0.25)):
            g = rng.standard_normal((max(2, self.sh // o * 2), max(2, self.sw * 2 // o * 2))).astype(np.float32)
            n += amp * cv2.resize(g, (self.sw * 2, self.sh), interpolation=cv2.INTER_CUBIC)
        n = (n - n.min()) / (n.max() - n.min())
        self.haze = cv2.GaussianBlur(n, (0, 0), 6)
        yy = np.linspace(0, 1, self.sh, dtype=np.float32)[:, None]
        self.haze_mask = (1.0 - yy) ** 1.3          # denser up in the rig
    def apply(self, rgb, f, t, strength, flash=0.0):
        """Rays + anamorphic streaks + haze from the image's own lights."""
        if strength <= 0.01 and flash <= 0.01:
            return rgb
        sw, sh = self.sw, self.sh
        small = cv2.resize(f, (sw, sh), interpolation=cv2.INTER_AREA)
        hot = np.clip((small - 0.80) / 0.20, 0, 1) ** 1.5
        add = np.zeros((sh, sw, 3), np.float32)
        if hot.max() > 0.05:
            # anamorphic streak: very wide horizontal blur, cool tint
            st = cv2.GaussianBlur(hot, (0, 0), sigmaX=sw * 0.09, sigmaY=0.6)
            st2 = cv2.GaussianBlur(hot, (0, 0), sigmaX=sw * 0.025, sigmaY=0.8)
            st = st * 9.0 + st2 * 2.5
            add += st[..., None] * np.array([0.55, 0.80, 1.0], np.float32) * 0.36
            # volumetric rays: radial (zoom) blur around the brightest light
            ys, xs = np.nonzero(hot > 0.5 * hot.max())
            wts = hot[ys, xs]
            cx, cy = (xs * wts).sum() / wts.sum(), (ys * wts).sum() / wts.sum()
            acc = np.zeros_like(hot)
            for i, s in enumerate(np.linspace(1.0, 1.9, 14)):
                M = np.float32([[s, 0, cx * (1 - s)], [0, s, cy * (1 - s)]])
                acc += cv2.warpAffine(hot, M, (sw, sh), flags=cv2.INTER_LINEAR) * (1 - i / 14)
            acc = cv2.GaussianBlur(acc / 7.0, (0, 0), 2.0)
            add += acc[..., None] * np.array([1.0, 0.95, 0.85], np.float32) * 0.42
            # soft bloom
            bl = cv2.GaussianBlur(hot, (0, 0), sw * 0.012)
            add += bl[..., None] * np.array([1.0, 0.93, 0.82], np.float32) * 0.5
        # haze: drifting, lit from above, thicker where the image is dark
        off = int((t * 6.0) % sw)
        hz = self.haze[:, off:off + sw] * self.haze_mask
        hz = hz * (1 - np.clip(small * 1.6, 0, 1))
        add += hz[..., None] * np.array([0.85, 0.92, 1.0], np.float32) * 0.07
        add *= strength
        if flash > 0:
            add += (cv2.GaussianBlur(np.clip(small - 0.3, 0, 1), (0, 0), 8)[..., None] * flash * 1.2)
        rgb += cv2.resize(add, (self.W, self.H), interpolation=cv2.INTER_LINEAR)
        return rgb

# ------------------------------------------------------------ typography
class Type:
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.u = W / 3840.0
        self.tc = TextCache(self.u)
        u = self.u
        self.bar = int(round((H - W / 2.39) / 2))
        # giant "60" behind the athlete
        from PIL import ImageFont, Image, ImageDraw
        size = int(1250 * u)
        f = ImageFont.truetype(FONT_ANTON, size)
        txt = '60'
        bb = f.getbbox(txt)
        pad = int(30 * u)
        w, h = bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad
        st = max(2, int(round(8 * u)))
        im = Image.new('L', (w, h), 0); ImageDraw.Draw(im).text((pad - bb[0], pad - bb[1]), txt, font=f, fill=255)
        ol = Image.new('L', (w, h), 0); ImageDraw.Draw(ol).text((pad - bb[0], pad - bb[1]), txt, font=f, fill=255,
                                                                  stroke_width=st, stroke_fill=255)
        fa = np.asarray(im, np.float32) / 255; oa = np.asarray(ol, np.float32) / 255
        inner = cv2.erode(fa, np.ones((st + 1, st + 1), np.uint8))
        self.sixty_fill, self.sixty_ring = fa, np.clip(oa - inner, 0, 1)
        self.sixty_xy = ((W - w) / 2 - 40 * u, H * 0.50 - h / 2)
        # finale name, letters land together on the hit (stagger of 1/8 beat)
        self.big = BigTitle(W, H, 'ANDREJ VELANAC', VIC_RAISE_OUT, gap=(0.528, 0.165))

    # small caption in a letterbox bar: characters resolve left to right
    def caption(self, rgb, text, t, t0, t1, side='left', bar='bottom', size=56, track=0.28, op=0.95,
                typed=None):
        if not (t0 - 0.01 <= t < t1 + 0.4):
            return
        u = self.u
        a, pad, asc = self.tc.get(text, FONT_MONO, size * u, track)
        n = len(text)
        h, w = a.shape
        x = 150 * u if side == 'left' else self.W - 150 * u - w
        yc = (self.H - self.bar / 2) if bar == 'bottom' else self.bar / 2
        y = yc - h / 2
        # reveal mask: left-to-right wipe in, right-to-left wipe out
        pin = ease_out((t - t0) / 0.45) if typed is None else 1.0
        pout = 1 - ease_in((t - t1) / 0.35)
        vis = min(pin, pout)
        if vis <= 0:
            return
        if typed is not None:
            # typewriter: characters land on the keyboard clicks (mono font,
            # so every character has the same advance)
            from PIL import ImageFont
            fnt = ImageFont.truetype(FONT_MONO, max(4, int(round(size * u))))
            adv = fnt.getlength('M') + track * size * u
            k = sum(1 for tt in typed if tt <= t + 1e-6)
            if k == 0:
                return
            xc = pad + k * adv - track * size * u * 0.5
            cols = (np.arange(w)[None, :] < xc).astype(np.float32)
            if t >= t1:
                cols *= np.clip((np.linspace(0, 1, w)[None, :] * -1 + pout * 1.15) / 0.15, 0, 1)
        else:
            cols = np.clip((np.linspace(0, 1, w)[None, :] * -1 + vis * 1.15) / 0.15, 0, 1).astype(np.float32)
        comp(rgb, a * cols, x - pad, y, (0.93, 0.92, 0.90), op)

    def sixty(self, rgb, t, t0, matte):
        """Hollow 60 behind the athlete, with a fill flash on arrival."""
        p = ease_out_expo((t - t0) / 0.5)
        if p <= 0:
            return
        sc = 1.06 - 0.06 * p
        ring, fill = self.sixty_ring, self.sixty_fill
        h, w = ring.shape
        if abs(sc - 1) > 1e-3:
            M = cv2.getRotationMatrix2D((w / 2, h / 2), 0, sc)
            ring = cv2.warpAffine(ring, M, (w, h)); fill = cv2.warpAffine(fill, M, (w, h))
        x, y = self.sixty_xy
        lay_r = np.zeros(rgb.shape[:2], np.float32); lay_f = np.zeros_like(lay_r)
        R.blit(lay_r, ring, x, y, 1.0, 1.0)
        R.blit(lay_f, fill, x, y, 1.0, 1.0)
        flash = 0.10 + 0.45 * max(0.0, 1 - (t - t0) / 0.30)
        occ = 1 - matte
        a_r = lay_r * p * 0.85 * occ
        a_f = lay_f * p * flash * occ
        col = np.array([0.95, 0.94, 0.92], np.float32)
        rgb += (col - rgb) * a_f[..., None]
        rgb += (col - rgb) * a_r[..., None]

def comp(rgb, alpha, x, y, color, opacity=1.0):
    H, W = rgb.shape[:2]
    h, w = alpha.shape
    x = int(round(x)); y = int(round(y))
    x0, y0 = max(0, x), max(0, y); x1, y1 = min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    a = alpha[y0 - y:y1 - y, x0 - x:x1 - x, None] * opacity
    reg = rgb[y0:y1, x0:x1]
    reg += (np.array(color, np.float32) - reg) * a

# ------------------------------------------------------ "60" shot matte
class Matte60:
    X0, X1 = 800, 2800
    def __init__(self, d, W, H):
        self.d, self.W, self.H = d, W, H; self.c = {}
    def get(self, n):
        n = int(min(max(n, 496), 524))
        if n in self.c:
            return self.c[n]
        from PIL import Image
        full = np.zeros((SRC_H, SRC_W), np.float32)
        fn = os.path.join(self.d, f'm{n:05d}.png')
        if os.path.exists(fn):
            full[:, self.X0:self.X1] = np.asarray(Image.open(fn), np.float32) / 255
        x0, y0 = int(round(CROP_X)), int(round(CROP_Y))
        crop = full[y0:y0 + int(round(CROP_H)), x0:x0 + int(round(CROP_W))]
        m = cv2.resize(crop, (self.W, self.H), interpolation=cv2.INTER_AREA)
        m = np.clip((m - 0.08) / 0.84, 0, 1)
        self.c = {n: m}
        return m

def soften_white(f, W):
    """The strobe's pure-white silhouette: feather its edge, take it off
    paper-white and let a little of the blur show (looks less like a cut-out)."""
    m8 = (f > 0.93).astype(np.uint8)
    if m8.mean() < 0.01:
        return f
    # only the figure (one big region), never the rig lamps
    n, lab, st, _ = cv2.connectedComponentsWithStats(m8, 8)
    big = [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] > 0.005 * f.size]
    if not big:
        return f
    m = np.isin(lab, big).astype(np.float32)
    u = W / 3840
    sm = cv2.GaussianBlur(m, (0, 0), 14 * u + 1)
    blur = cv2.GaussianBlur(f, (0, 0), 22 * u + 1)
    soft = blur * 0.84
    return f * (1 - sm) + soft * sm

# ----------------------------------------------------------------- camera
def camera(f, scale, dx, dy, W, H, extra=None):
    if abs(scale - 1) < 1e-4 and abs(dx) < 1e-4 and abs(dy) < 1e-4:
        return f, extra
    M = np.float32([[scale, 0, (1 - scale) * W / 2 + dx * W], [0, scale, (1 - scale) * H * 0.45 + dy * H]])
    g = cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    if extra is not None:
        extra = cv2.warpAffine(extra, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    return g, extra

PUNCH = [(b(0), 0.05), (b(14), 0.03), (DROP, 0.06), (b(43), 0.025), (b(48), 0.02), (b(53), 0.02)]
def punch_scale(t):
    s = 1.0
    for h, amt in PUNCH:
        if h <= t < h + 0.5:
            s += amt * (1 - ease_out((t - h) / 0.5))
    return s

FLASH = [(b(0), 0.9, 0.25), (b(3), 0.6, 0.12), (DROP, 0.55, 0.22),
         (b(43), 0.35, 0.10), (b(53), 0.25, 0.10)]
def flash_amt(t):
    a = 0.0
    for h, amt, d in FLASH:
        if h <= t < h + d:
            a = max(a, amt * (1 - (t - h) / d) ** 2)
    return a

def bars_h(t, full):
    """Letterbox bar height: the flash-forward is full frame (the fight's
    world), bars close in while the day rewinds, 2.39:1 until the drop,
    then snap open."""
    if t < b(4):
        return 0.0
    if t < b(6):
        return full * ease_in_out((t - b(4)) / (b(6) - b(4)))
    if t < DROP:
        return full
    return full * (1 - ease_out_expo((t - DROP) / 0.22))

# ----------------------------------------------------- editable layers
class Layers:
    """Export for an NLE: footage per timeline clip (graded, effects baked)
    and every graphic as its own alpha clip. Alpha is recovered exactly by
    drawing each graphic over black and over white."""
    def __init__(self, d, W, H, ty, look):
        import json
        self.d, self.W, self.H, self.ty, self.look = d, W, H, ty, look
        os.makedirs(os.path.join(d, 'media'), exist_ok=True)
        self.open = {}; self.items = []; self.json = json
        cap = ty.caption
        typed = [(text, t0, off, side, t1) for (text, t0, off), side, t1 in
                 zip(CS.TYPED, ('right', 'left'), (b(14) - 0.12, b(23) - 0.1))]
        def tcap(i):
            text, t0, off, side, t1 = typed[i]
            return (t0 - 0.01, t1 + 0.4,
                    lambda C, t: cap(C, text, t, t0, t1, side, typed=CS.char_times(text, t0, off)))
        self.gfx = [
            ('V3', 'letterbox', b(4), DROP + 0.25, self.bars),
            ('V4', 'caption_BEOGRAD', b(6) + 0.14, b(9) + 0.25,
             lambda C, t: cap(C, 'BEOGRAD', t, b(6) + 0.15, b(9) - 0.15, 'left')),
            ('V5', 'caption_ADCC_SERBIAN_NATIONALS_2026', *tcap(0)),
            ('V5', 'caption_ANDREJ_VELANAC', *tcap(1)),
            ('V4', 'caption_NO-GI_60KG', b(17) + 0.04, b(23) + 0.3,
             lambda C, t: cap(C, 'NO-GI  /  -60 KG', t, b(17) + 0.05, b(23) - 0.1, 'right')),
            ('V6', 'end_card', END_T, DUR + 1, lambda C, t: end_card(C, t, ty)),
        ]

    def bars(self, C, t):
        bi = int(round(bars_h(t, self.ty.bar)))
        if bi > 0:
            C[:bi] = 0; C[self.H - bi:] = 0

    def _w(self, name, track, k, alpha):
        if name not in self.open:
            ext = 'mov' if alpha else 'mp4'
            fn = f'{track}_{len(self.items):02d}_{name}.{ext}'
            cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba' if alpha else 'rgb24',
                   '-s', f'{self.W}x{self.H}', '-r', str(FPS), '-i', '-']
            if alpha:
                cmd += ['-c:v', 'qtrle', '-pix_fmt', 'argb']
            else:
                cmd += ['-c:v', 'libx264', '-preset', 'slow', '-crf', '14', '-g', '25', '-pix_fmt', 'yuv420p',
                        '-profile:v', 'high', '-color_primaries', 'bt709', '-color_trc', 'bt709',
                        '-colorspace', 'bt709', '-movflags', '+faststart']
            cmd += [os.path.join(self.d, 'media', fn)]
            it = dict(name=name, track=track, file=fn, start=k, frames=0)
            self.items.append(it)
            self.open[name] = (subprocess.Popen(cmd, stdin=subprocess.PIPE), it)
        p, it = self.open[name]
        it['frames'] += 1
        return p

    def _close(self, name):
        p, _ = self.open.pop(name)
        p.stdin.close(); p.wait()

    def frame(self, k, t, c, rgb, sink, key):
        o0, o1, kind, prm = c
        seg = f'clip_{CLIPS.index(c):02d}'
        for n in [n for n in self.open if n.startswith('clip_') and n != seg]:
            self._close(n)
        if kind not in ('black', 'end'):
            name = f'{seg}'
            o = (np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8)
            self._w(name, 'V1', k, False).stdin.write(o.tobytes())
        # the name behind the athlete (victory), pre-occluded by his matte
        if sink and 'ring' in sink:
            ring, fill, ms = sink['ring'], sink['fill'], sink['ms']
            cb = fill + (0.92 - fill) * ring
            cw = 1 + (0.92 - 1) * ring
            a = np.clip(1 - (cw - cb), 0, 1)
            g = np.where(a > 1e-4, cb / np.maximum(a, 1e-4), 0)
            col = self.look.to_rgb(self.look.tone(g, key))
            self._rgba('V2', 'title_ANDREJ_VELANAC', k, col, a * (1 - ms))
        elif 'title_ANDREJ_VELANAC' in self.open and t >= END_T:
            self._close('title_ANDREJ_VELANAC')
        for track, name, ta, tb, fn in self.gfx:
            if ta <= t < tb:
                cb = np.zeros((self.H, self.W, 3), np.float32); fn(cb, t)
                cw = np.ones((self.H, self.W, 3), np.float32); fn(cw, t)
                a = np.clip(1 - (cw - cb).mean(-1), 0, 1)
                col = cb / np.maximum(a, 1e-4)[..., None]
                self._rgba(track, name, k, col, a)
            elif name in self.open:
                self._close(name)

    def _rgba(self, track, name, k, col, a):
        o = np.empty((self.H, self.W, 4), np.uint8)
        o[..., :3] = (np.clip(col, 0, 1) * 255 + 0.5).astype(np.uint8)
        o[..., 3] = (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
        o[..., :3][o[..., 3] == 0] = 0
        self._w(name, track, k, True).stdin.write(o.tobytes())

    def close(self):
        for n in list(self.open):
            self._close(n)
        with open(os.path.join(self.d, 'layers.json'), 'w') as fh:
            self.json.dump(dict(fps=FPS, width=self.W, height=self.H, frames=int(round(DUR * FPS)),
                                items=self.items), fh, indent=1)

# ------------------------------------------------------------------- main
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
    ap.add_argument('--mattes', default=f'{SCR}/mattes')
    ap.add_argument('--mattes60', default=f'{SCR}/mattes60')
    ap.add_argument('--layers', default=None, help='export editable layers to this folder')
    args = ap.parse_args()

    W = args.width; H = int(round(W * 9 / 16 / 2)) * 2
    store = Store(W, H)
    look = Look(W, H); lights = Lights(W, H); ty = Type(W, H)
    vm = Mattes(args.mattes, W, H); m60 = Matte60(args.mattes60, W, H)
    k0 = int(round(args.start * FPS)); k1 = int(round(args.end * FPS))
    dump = set()
    if args.frames:
        dump = {int(round(float(x) * FPS)) for x in args.frames.split(',')}
    enc = None
    lay = Layers(args.layers, W, H, ty, look) if args.layers else None
    if not args.frames and not lay:
        cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
               '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-']
        if args.audio:
            cmd += ['-ss', f'{args.start:.4f}', '-t', f'{(k1 - k0) / FPS:.4f}', '-i', args.audio,
                    '-map', '0:v', '-map', '1:a', '-c:a', 'aac', '-b:a', '320k']
        cmd += ['-c:v', 'libx264', '-preset', args.preset, '-crf', str(args.crf),
                '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-tune', 'film',
                '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
                '-movflags', '+faststart', args.out]
        enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    lum = np.load(f'{SCR}/lum.npy')
    for k in range(k0, k1):
        if dump and k not in dump:
            continue
        t = k / FPS
        c = clip_at(t)
        o0, o1, kind, p = c
        u = (t - o0) / (o1 - o0)
        key = p.get('grade', 'fight')
        matte = None
        if kind in ('black', 'end'):
            f = np.zeros((H, W), np.float32)
        elif kind == 'freeze':
            f = store.raw(int(round(p['src'] * FPS)))
        elif kind == 'rewind':
            # reverse through the day: average the frames swept during this
            # output frame (motion smear), speed follows an ease-in-out
            s0, s1 = p['src']
            pa = s0 + (s1 - s0) * ease_in_out(u)
            pb = s0 + (s1 - s0) * ease_in_out(u + 1.0 / (FPS * (o1 - o0)))
            fa, fb = sorted((pa * FPS, pb * FPS))
            idx = np.unique(np.linspace(fa, fb, max(2, min(24, int(fb - fa) + 1))).round().astype(int))
            f = np.mean([store.raw(i) for i in idx], axis=0)
        else:
            s = src_pos(c, u)
            if kind == 'vic':
                fr, ex = store.at(s, extras=lambda i: list(vm.get(i)))
                matte = tuple(ex)
                g = R.fade_comp_gain(s, lum)
                if g != 1.0:
                    fr = fr * g
                f = fr
            else:
                hi = shot_hi(p['src'][0])
                sn = p.get('snap')
                snap = bool(sn) and sn[0] <= s <= sn[1]
                f, _ = store.at(s, hi=hi, snap=snap)
                if p.get('soften_white'):
                    f = soften_white(f, W)
        if p.get('ev'):
            f = f * p['ev']
        if kind == 'freeze':
            # the frozen frame turns into a print: harder contrast, a touch
            # darker at the edges, while the camera keeps creeping in
            m = f.mean()
            f = np.clip((f - m) * 1.35 + m * 0.92, 0, 1)
        # camera
        cam = p.get('cam')
        sc = punch_scale(t)
        if cam:
            s0c, s1c, dx, dy = cam
            e = ease_in_out(u) * 0.6 + u * 0.4
            sc *= s0c + (s1c - s0c) * e
            dxx, dyy = dx * e, dy * e
        else:
            dxx = dyy = 0.0
        if kind == 'rewind':
            # tape-like vertical jitter that grows with speed
            spd = math.sin(math.pi * u)
            dyy += 0.004 * spd * math.sin(k * 2.3)
        if kind not in ('black', 'end') and not isinstance(matte, tuple):
            f, matte = camera(f, sc, dxx, dyy, W, H, matte)
        elif isinstance(matte, tuple) and abs(sc - 1) > 1e-4:
            f, _ = camera(f, sc, 0, 0, W, H)
            matte = tuple(camera(mm, sc, 0, 0, W, H)[0] for mm in matte)
        # victory comp works in gray and draws the name itself
        if kind == 'vic':
            sink = {} if lay else None
            f = R.victory(f, matte, t, W, H, ty.big, vm.rim_line(int(src_pos(c, u))), sink=sink)
        # grade
        if kind not in ('black', 'end'):
            f = look.tone(f, key)
        rgb = look.to_rgb(f)
        lt = p.get('lights', 0.0)
        fl = flash_amt(t)
        if kind == 'rewind':
            # light smear + a cool chroma split while it races back
            spd = math.sin(math.pi * u)
            sh = int(round(6 * W / 3840 * spd))
            if sh:
                rgb[..., 0] = np.roll(rgb[..., 0], sh, axis=1)
                rgb[..., 2] = np.roll(rgb[..., 2], -sh, axis=1)
            rgb *= 1 + 0.25 * spd * (0.5 + 0.5 * math.sin(k * 1.7))
        if p.get('soften_white'):
            # the original's white silhouette frames: keep the rig lights from
            # turning the whole figure into glare
            lt *= float(np.clip(1 - (f > 0.9).mean() * 25, 0.15, 1))
        if lt > 0 or fl > 0:
            rgb = lights.apply(rgb, f, t, lt, fl if kind != 'vic' else 0.0)
        if p.get('sixty'):
            ty.sixty(rgb, t, b(26), matte)
        rgb = look.grain_add(rgb, k)
        # global flashes (exposure)
        if fl > 0 and kind not in ('black',):
            rgb += (1.0 - rgb) * (fl * 0.45)
        if lay:
            lay.frame(k, t, c, rgb, sink if kind == 'vic' else None, key)
            if k % 50 == 0:
                print(f'frame {k} t={t:.2f} {kind}', flush=True)
            continue
        # letterbox
        bh = bars_h(t, ty.bar)
        if t >= END_T:
            bh = 0
        if bh > 0.5:
            bi = int(round(bh))
            rgb[:bi] = 0; rgb[H - bi:] = 0
        # captions inside the bars
        ty.caption(rgb, 'BEOGRAD', t, b(6) + 0.15, b(9) - 0.15, 'left')
        for (text, t0, off), side, t1 in zip(CS.TYPED, ('right', 'left'), (b(14) - 0.12, b(23) - 0.1)):
            ty.caption(rgb, text, t, t0, t1, side, typed=CS.char_times(text, t0, off))
        ty.caption(rgb, 'NO-GI  /  -60 KG', t, b(17) + 0.05, b(23) - 0.1, 'right')
        if t >= END_T:
            end_card(rgb, t, ty)
        # head/tail
        if t < 0.04:
            rgb *= 0
        o = (np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8)
        if k in dump:
            cv2.imwrite(os.path.join(os.path.dirname(args.out) or '.', f'frame_{t:06.2f}.png'), o[..., ::-1])
        if enc:
            enc.stdin.write(o.tobytes())
        if k % 50 == 0:
            print(f'frame {k} t={t:.2f} {kind}', flush=True)
    if enc:
        enc.stdin.close(); enc.wait()
    if lay:
        lay.close()

def end_card(rgb, t, ty):
    u = ty.u; W, H = ty.W, ty.H
    t0 = END_T + 0.10
    p = ease_out((t - t0) / 0.5)
    out = 1 - ease_in_out((t - (DUR - 0.45)) / 0.4)
    if p <= 0 or out <= 0:
        return
    # tracking opens up slowly while it sits
    tr = 0.30 + 0.10 * clamp01((t - t0) / 1.0)
    a, pad, asc = ty.tc.get('ADCC SERBIAN NATIONALS', FONT_OSWALD, 118 * u, round(tr, 3))
    h, w = a.shape
    comp(rgb, a, (W - w) / 2, H / 2 - h + 8 * u, (0.94, 0.93, 0.91), p * out)
    lw = 760 * u * ease_out_expo((t - t0) / 0.6)
    y = H / 2 + 40 * u
    ln = rgb[int(y):int(y + max(1, 2 * u)), int(W / 2 - lw / 2):int(W / 2 + lw / 2)]
    ln += (0.85 - ln) * out
    a2, pad2, _ = ty.tc.get('2026', FONT_MONO, 48 * u, 0.6)
    p2 = ease_out((t - t0 - 0.25) / 0.5)
    comp(rgb, a2, (W - a2.shape[1]) / 2, y + 44 * u, (0.75, 0.75, 0.75), p2 * out * 0.9)

if __name__ == '__main__':
    main()
