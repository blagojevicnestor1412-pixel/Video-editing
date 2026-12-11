"""
BJJ promo re-edit renderer.

Takes the original edit (source/intro_1.mp4), and:
  * removes the burned-in corner text with a top-anchored 1.11x punch-in
  * re-times every shot so each cut lands on the beat grid of the soundtrack
    (with eased speed ramps on key moments)
  * adds a restrained motion-graphics layer (event slate, engage bar,
    technique cards, rotation diagram)
  * builds the victory moment: athlete isolation (BiRefNet mattes), background
    darkening, rim light, impact punch, and full-screen hollow typography
    behind the athlete
  * grades, adds grain, mixes subtle sound design, encodes MP4

Usage: python3 render.py OUT.mp4 [--width 3840] [--start S --end E]
"""
import argparse, os, subprocess, sys, math
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'source', 'intro_1.mp4')
FONT_ANTON = os.path.join(ROOT, 'assets', 'fonts', 'Anton-Regular.ttf')
FONT_OSWALD = os.path.join(ROOT, 'assets', 'fonts', 'Oswald-Medium.ttf')
FONT_MONO = '/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Medium.ttf'
if not os.path.exists(FONT_MONO):
    FONT_MONO = '/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Regular.ttf'

FPS = 50
SRC_W, SRC_H = 3840, 2160
DUR = 25.8
NFRAMES = int(round(DUR * FPS))

# crop that removes the burned-in "U NASTAVKU..." (text top edge is y=1965)
CROP_S = 1.11
CROP_W = SRC_W / CROP_S
CROP_H = SRC_H / CROP_S
CROP_X = (SRC_W - CROP_W) / 2
CROP_Y = 4.0

# ---------------------------------------------------------------- music grid
BEAT = 0.387238566268408          # 155 BPM-ish grid fitted to librosa beats
PHASE = 0.06722896174863652
def beat(n):
    return PHASE + BEAT * n

# ------------------------------------------------------------- time mapping
# (out_start, out_end, src_start, src_end, ramp)
# ramp=None -> constant speed. ramp=(v0, v1, p0, p1): relative speed v0 until
# fraction p0, eases to v1 by p1 (then normalised to fit the segment).
CUTS = [  # (output time on beat, source cut time)
    (0.000, 0.00), (0.279, 0.30), (0.842, 0.76), (1.229, 1.24), (1.616, 1.68),
    (2.197, 2.18), (2.778, 2.74), (4.520, 4.54), (5.489, 5.44), (6.650, 6.70),
    (7.618, 7.70), (8.199, 8.24), (8.974, 8.88), (9.942, 9.96), (10.910, 10.98),
    (12.072, 12.08), (12.846, 12.70), (14.201, 14.18), (14.976, 14.96),
    (17.299, 17.24), (18.251, 18.42), (19.429, 19.50), (20.201, 20.42),
    (20.782, 20.92), (21.757, 21.70),
]
RAMPS = {
    # pre-drop hand fight: settle into a slight slow-down into the drop
    12.072: (1.15, 0.70, 0.35, 1.0),
    # drop: the scramble lands in slow motion, then snaps back up to speed
    12.846: (0.45, 1.45, 0.22, 0.55),
    # silhouette accent
    5.489: (0.6, 1.2, 0.15, 0.5),
}
INTRO_END = 2.197                 # cut to the ADCC SERBIAN NATIONALS poster
VIC_RAISE_OUT = beat(59)          # 22.914 : impact, arm at the top
SEGMENTS = []
for i in range(len(CUTS) - 1):
    (o0, s0), (o1, s1) = CUTS[i], CUTS[i + 1]
    SEGMENTS.append((o0, o1, s0, s1, RAMPS.get(o0)))
# victory: normal speed -> eased slow motion as the hand goes up -> hold
SEGMENTS += [
    (21.757, 22.357, 21.70, 22.30, None),
    (22.357, VIC_RAISE_OUT, 22.30, 22.60, (1.0, 0.45, 0.0, 1.0)),
    (VIC_RAISE_OUT, 25.40, 22.60, 23.70, (0.6, 0.42, 0.0, 0.4)),
    (25.40, DUR + 0.04, 23.70, 23.72, None),
]

def _ramp_F(u, ramp):
    if ramp is None:
        return u
    v0, v1, p0, p1 = ramp
    # integrate speed profile numerically (cached grid)
    key = ramp
    if key not in _ramp_F.cache:
        g = np.linspace(0, 1, 2001)
        x = np.clip((g - p0) / max(p1 - p0, 1e-6), 0, 1)
        s = x * x * (3 - 2 * x)
        v = v0 + (v1 - v0) * s
        F = np.concatenate([[0], np.cumsum((v[1:] + v[:-1]) / 2 * np.diff(g))])
        _ramp_F.cache[key] = (g, F / F[-1])
    g, F = _ramp_F.cache[key]
    return float(np.interp(u, g, F))
_ramp_F.cache = {}

def src_time(t):
    """Output time -> (source time, segment lower/upper source frame bounds)."""
    for o0, o1, s0, s1, r in SEGMENTS:
        if o0 - 1e-9 <= t < o1:
            u = (t - o0) / (o1 - o0)
            st = s0 + (s1 - s0) * _ramp_F(u, r)
            lo = int(round(s0 * FPS))
            hi = int(round(s1 * FPS)) - 1
            return st, lo, max(lo, hi)
    return 23.72, 1186, 1186

def frame_plan(k):
    """Output frame k -> (frame a, frame b, frac) in source frames."""
    t = k / FPS
    # cut points are snapped to the nearest output frame
    st, lo, hi = src_time(t + 0.5 / FPS - 1e-6) if False else src_time(t)
    f = st * FPS
    f = min(max(f, lo), hi)
    a = int(math.floor(f)); frac = f - a
    if a >= hi:
        return hi, hi, 0.0
    if frac < 0.12:
        return a, a, 0.0
    if frac > 0.88:
        return a + 1, a + 1, 0.0
    return a, a + 1, frac

# --------------------------------------------------------------- easing
def clamp01(x):
    return max(0.0, min(1.0, x))
def ease_out(x):
    x = clamp01(x); return 1 - (1 - x) ** 3
def ease_in_out(x):
    x = clamp01(x); return x * x * (3 - 2 * x)
def ease_out_expo(x):
    x = clamp01(x); return 1 - 2 ** (-10 * x) if x < 1 else 1.0
def window(t, a, b, fin=0.12, fout=0.12):
    """0..1 envelope: fades in after a, out before b."""
    if t < a or t > b:
        return 0.0
    return min(ease_out((t - a) / fin), ease_in_out((b - t) / fout))

# ------------------------------------------------------------ text layers
class TextCache:
    def __init__(self, u):
        self.u = u; self.c = {}
    def get(self, text, font, size, tracking=0.0, stroke=0):
        key = (text, font, size, tracking, stroke)
        if key in self.c:
            return self.c[key]
        f = ImageFont.truetype(font, max(4, int(round(size))))
        # per-char layout with tracking
        widths = [f.getlength(ch) for ch in text]
        tr = tracking * size
        total = sum(widths) + tr * (len(text) - 1)
        asc, desc = f.getmetrics()
        pad = int(stroke * 2 + 4)
        W = int(math.ceil(total)) + 2 * pad; H = asc + desc + 2 * pad
        im = Image.new('L', (W, H), 0); d = ImageDraw.Draw(im)
        x = pad
        for ch, w in zip(text, widths):
            d.text((x, pad), ch, font=f, fill=255)
            x += w + tr
        a = np.asarray(im, np.float32) / 255.0
        self.c[key] = (a, pad, asc)
        return self.c[key]

def blit(frame, alpha, x, y, value=1.0, opacity=1.0):
    """Composite a 0..1 alpha mask of `value` brightness at (x, y)."""
    if opacity <= 0.002:
        return
    H, W = frame.shape
    h, w = alpha.shape
    x = int(round(x)); y = int(round(y))
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0:
        return
    a = alpha[y0 - y:y1 - y, x0 - x:x1 - x] * opacity
    reg = frame[y0:y1, x0:x1]
    reg += (value - reg) * a

def hline(frame, x0, x1, y, th, opacity=1.0, value=1.0):
    H, W = frame.shape
    xa, xb = int(round(min(x0, x1))), int(round(max(x0, x1)))
    ya, yb = int(round(y - th / 2)), int(round(y + th / 2)) + 1
    xa, xb, ya, yb = max(0, xa), min(W, xb), max(0, ya), min(H, yb)
    if xb > xa and yb > ya and opacity > 0:
        reg = frame[ya:yb, xa:xb]; reg += (value - reg) * opacity

# ---------------------------------------------------------- the big title
class BigTitle:
    """Full-screen hollow title in Anton (the original's face).

    Letters land on a quarter-beat stagger from t0; dots (if any) land at
    dot_times; the whole title cuts out at t_end (if given)."""
    def __init__(self, W, H, text, t0, dot_times=(), t_end=None, gap=None, erase=None):
        # gap=(centre, width) as fractions of W: widen the word space so the
        # athlete can stand in it without covering letters
        self.W, self.H = W, H
        self.TEXT = text; self.t0 = t0
        self.dot_times = list(dot_times); self.t_end = t_end
        # erase=(t_start, step): characters leave right-to-left, like backspace
        self.erase = erase
        target_w = 0.94 * W
        size = 100
        f = ImageFont.truetype(FONT_ANTON, size)
        w = f.getlength(self.TEXT)
        if gap:
            w -= f.getlength(' ')
            target_w = 0.89 * W - gap[1] * W
        size = int(size * target_w / w)
        f = ImageFont.truetype(FONT_ANTON, size)
        self.size = size
        stroke = max(2, int(round(W / 3840 * 7)))
        ink = f.getbbox(self.TEXT)               # centre the visible ink
        x = (W - (ink[2] - ink[0])) / 2 - ink[0]
        space = f.getlength(' ')
        if gap:
            w1 = f.getlength(text.split(' ')[0])
            space = gap[1] * W
            w2 = f.getlength(text.split(' ')[1])
            x = (W - (w1 + space + w2)) / 2 + (gap[0] - 0.5) * W  # balanced margins, shifted
        bbox = f.getbbox(''.join(c for c in text if c.isalpha()))
        cap_h = bbox[3] - bbox[1]
        # cap block vertically centred a little below middle
        y_top = 0.53 * H - cap_h / 2 - bbox[1]
        self.letters = []
        for i, ch in enumerate(self.TEXT):
            adv = f.getlength(ch)
            if ch != ' ':
                pad = stroke * 3 + 4
                lw = int(math.ceil(adv)) + 2 * pad
                lh = int(math.ceil(f.getmetrics()[0] + f.getmetrics()[1])) + 2 * pad
                fill = Image.new('L', (lw, lh), 0)
                ImageDraw.Draw(fill).text((pad, pad), ch, font=f, fill=255)
                outer = Image.new('L', (lw, lh), 0)
                ImageDraw.Draw(outer).text((pad, pad), ch, font=f, fill=255,
                                           stroke_width=stroke, stroke_fill=255)
                fa = np.asarray(fill, np.float32) / 255
                oa = np.asarray(outer, np.float32) / 255
                # centred outline: half outside, half inside the glyph
                inner = cv2.erode(fa, np.ones((stroke + 1, stroke + 1), np.uint8))
                ring = np.clip(oa - inner, 0, 1)
                self.letters.append(dict(ch=ch, x=x - pad, y=y_top - pad,
                                         fill=fa, ring=ring, idx=len(self.letters)))
            x += space if ch == ' ' else adv
        self.cap_top = y_top + bbox[1]; self.cap_h = cap_h

    def render(self, t, layer_ring, layer_fill):
        """Accumulate letter alphas into two full-frame float layers."""
        if self.t_end is not None and t >= self.t_end:
            return
        out = 1.0
        if self.t_end is not None:
            out = ease_in_out((self.t_end - t) / 0.08)
        n_let = 0; n_dot = 0
        for L in self.letters:
            ch = L['ch']
            if ch == '.':
                t0 = self.dot_times[min(n_dot, len(self.dot_times) - 1)]; n_dot += 1
            else:
                t0 = self.t0 + n_let * BEAT / 4          # quarter-beat stagger
                n_let += 1
            p = (t - t0) / 0.16
            if p <= 0:
                continue
            a = ease_out(p) * out
            if self.erase:
                n_ch = len(self.letters)
                td = self.erase[0] + (n_ch - 1 - L['idx']) * self.erase[1]
                q = (t - td) / 0.06
                if q >= 1:
                    continue
                if q > 0:
                    a *= 1 - q * q
            sc = 1.0 + 0.08 * (1 - ease_out_expo((t - t0) / 0.35))
            ring, fill = L['ring'], L['fill']
            if abs(sc - 1) > 1e-3:
                h, w = ring.shape
                M = cv2.getRotationMatrix2D((w / 2, h / 2), 0, sc)
                ring = cv2.warpAffine(ring, M, (w, h), flags=cv2.INTER_LINEAR)
                fill = cv2.warpAffine(fill, M, (w, h), flags=cv2.INTER_LINEAR)
            # brief flash of the fill as each letter lands, settles at 10%
            flash = 0.10 + 0.35 * max(0.0, 1 - (t - t0) / 0.22)
            blit(layer_ring, ring, L['x'], L['y'], 1.0, a)
            blit(layer_fill, fill, L['x'], L['y'], 1.0, a * flash)

# ------------------------------------------------------------ graphics
class Graphics:
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.u = W / 3840.0
        self.tc = TextCache(self.u)
        # finale: athlete's name behind him, from the hit
        self.big = BigTitle(W, H, 'ANDREJ VELANAC', VIC_RAISE_OUT,
                            gap=(0.528, 0.165))
        # opening: the teaser line over the intro, cut on the poster shot
        self.intro = BigTitle(W, H, 'U NASTAVKU...', beat(0),
                              dot_times=[beat(2) + BEAT / 2 * i for i in (1, 2, 3)],
                              t_end=INTRO_END,
                              erase=(1.58, 0.048))
        self.th = max(1.0, 3 * self.u)      # hairline

    # --- top-left event slate on the walk-out ---------------------------
    def slate(self, f, t, parts=('line', 'title', 'sub')):
        a0, a1 = 6.650, 9.729
        if not (a0 <= t <= a1 + 0.3):
            return
        u = self.u * 1.6          # whole slate scaled up 1.6x
        x = 160 * self.u; y = 420 * self.u
        def ease_in(v):
            v = clamp01(v); return v ** 3
        # exits mirror the entrances, in reverse order, landing on the cut:
        # subline drops away, title sinks back under the line, line retracts
        sub_out = 1 - ease_in((t - beat(24)) / 0.30)
        ttl_out = 1 - ease_in((t - (beat(24) + BEAT / 2)) / 0.30)
        ln_out = 1 - ease_in((t - beat(25)) / 0.21)
        # line grows on the first beat (and shrinks back the same way)
        lp = min(ease_out_expo((t - a0) / 0.35), ln_out)
        if lp > 0.001 and 'line' in parts:
            hline(f, x, x + 720 * u * lp, y, self.th * 1.6, 0.9)
        # title slides up out of the line on the next beat
        tt = beat(17)          # 6.650 -> 7.03
        p_in = ease_out((t - tt) / 0.30)
        p = min(p_in, ttl_out)
        if p > 0 and 'title' in parts:
            a, pad, asc = self.tc.get('ADCC SERBIAN NATIONALS  -60KG', FONT_OSWALD, 92 * u, 0.06)
            dy = (1 - p) * 60 * u
            # clip to area above the line (mask reveal)
            h = a.shape[0]
            vis = int(max(0, min(h, h - dy)))
            if vis > 0:
                # fades in on entry; leaves by motion + mask only (no fade)
                blit(f, a[:vis], x - pad, y - 24 * u - h + dy, 1.0, 0.95 * p_in)
        ts = beat(18)
        p2 = ease_out((t - ts) / 0.30)
        if p2 > 0 and sub_out > 0 and 'sub' in parts:
            a, pad, asc = self.tc.get('NO-GI SUBMISSION GRAPPLING  /  2026', FONT_MONO, 34 * u, 0.12)
            ys = y + 26 * u - (1 - p2) * 20 * u
            h = a.shape[0]
            # exit: slides back down, clipped at its own bottom edge
            dys = (1 - sub_out) * h
            vis = int(max(0, min(h, h - dys)))
            if vis > 0:
                blit(f, a[:vis], x - pad, ys + dys, 1.0, 0.75 * p2)

    # --- engage bar before the drop ---------------------------------------
    def engage(self, f, t):
        a0, a1 = 12.072, 12.846
        if not (a0 <= t < a1 + 0.12):
            return
        u = self.u
        cx = self.W / 2; y = self.H - 170 * u; half = 520 * u
        o = ease_out((t - a0) / 0.15)
        if t >= a1:
            o *= 1 - (t - a1) / 0.12
        # track
        hline(f, cx - half, cx + half, y, self.th, 0.28 * o)
        # stepped fill on the beats/half beats into the drop
        # stepped fill on the half-beats into the drop (snaps, no tween)
        steps = [a0, beat(31) + BEAT / 2, beat(32), beat(32) + BEAT / 2, a1]
        levels = [0.12, 0.34, 0.58, 0.80, 1.0]
        n = max(i for i, s in enumerate(steps) if t >= s - 1e-6)
        fill = levels[n]
        hline(f, cx - half * fill, cx + half * fill, y, self.th * 2, 0.95 * o)
        a, pad, asc = self.tc.get('ENGAGE', FONT_MONO, 34 * u, 0.5)
        blit(f, a, cx - (a.shape[1]) / 2, y - 80 * u, 1.0, 0.85 * o)

    # --- technique cards (bottom-left, where the original text lived) -----
    CARDS = [
        # (in, out, index, term, sub)
        (12.846, 14.150, '01', 'SCRAMBLE', 'TRANSITION / ROTATION'),
        (14.976, 17.250, '02', 'GUARD PASSING', 'LEGS CLEARED / CHEST TO CHEST'),
        (17.299, 20.150, '03', 'TOP PRESSURE', 'HIPS LOW / WEIGHT FORWARD'),
        (20.782, 21.700, '04', 'HEAD & ARM CONTROL', 'TIGHT / SHOULDER PRESSURE'),
    ]
    def cards(self, f, t):
        u = self.u
        for (a0, a1, idx, term, sub) in self.CARDS:
            if not (a0 <= t <= a1 + 0.02):
                continue
            x = 160 * u; y = self.H - 400 * u
            out = ease_in_out((a1 - t) / 0.14)
            lp = ease_out_expo((t - a0) / 0.30)
            hline(f, x, x + 560 * u * lp, y, self.th, 0.85 * out)
            # index ticks: 4 small marks, active one bright
            for i in range(4):
                tx = x + i * 34 * u
                op = (0.95 if i == int(idx) - 1 else 0.3) * out * lp
                hline(f, tx, tx + 22 * u, y - 40 * u, self.th * 2, op)
            p = ease_out((t - a0 - BEAT / 4) / 0.30)
            a, pad, asc = self.tc.get(f'{idx}', FONT_MONO, 34 * u, 0.1)
            blit(f, a, x + 160 * u - pad, y - 62 * u, 1.0, 0.7 * out * p)
            a, pad, asc = self.tc.get(term, FONT_OSWALD, 112 * u, 0.04)
            dy = (1 - p) * 50 * u
            blit(f, a, x - pad, y + 22 * u + dy, 1.0, 0.96 * out * p)
            p2 = ease_out((t - a0 - BEAT / 2) / 0.30)
            a2, pad2, _ = self.tc.get(sub, FONT_MONO, 30 * u, 0.14)
            blit(f, a2, x - pad2, y + 22 * u + a.shape[0] - 10 * u, 1.0, 0.62 * out * p2)

    # --- rotation arc diagram over the drop scramble -----------------------
    def arc(self, f, t):
        a0, a1 = 12.846, 13.95
        if not (a0 <= t <= a1):
            return
        W, H, u = self.W, self.H, self.u
        draw = ease_out((t - a0) / 0.55)
        out = ease_in_out((a1 - t) / 0.25)
        cx, cy = 0.54 * W, 0.47 * H
        rx, ry = 0.25 * W, 0.36 * H
        # clockwise from left (190deg) over the top to the right (-10deg)
        ang0, ang1 = math.radians(200), math.radians(-15)
        n = 90
        pts = []
        for i in range(int(n * draw) + 1):
            a = ang0 + (ang1 - ang0) * i / n
            pts.append((cx + rx * math.cos(a), cy - ry * math.sin(a)))
        if len(pts) < 2:
            return
        layer = np.zeros((H, W), np.float32)
        th = max(1, int(round(4 * u)))
        # dashed path
        P = np.array(pts, np.int32)
        for i in range(len(P) - 1):
            if (i // 3) % 2 == 0:
                cv2.line(layer, tuple(P[i]), tuple(P[i + 1]), 1.0, th, cv2.LINE_AA)
        # arrow head at the moving end
        if len(pts) > 3:
            (x1, y1), (x0, y0) = pts[-1], pts[-3]
            ang = math.atan2(y1 - y0, x1 - x0); L = 40 * u
            for s in (-1, 1):
                a = ang + math.pi + s * 0.45
                cv2.line(layer, (int(x1), int(y1)),
                         (int(x1 + L * math.cos(a)), int(y1 + L * math.sin(a))), 1.0, th, cv2.LINE_AA)
        # centre crosshair + degree label
        cr = 18 * u
        cv2.line(layer, (int(cx - cr), int(cy)), (int(cx + cr), int(cy)), 1.0, max(1, th // 2), cv2.LINE_AA)
        cv2.line(layer, (int(cx), int(cy - cr)), (int(cx), int(cy + cr)), 1.0, max(1, th // 2), cv2.LINE_AA)
        deg = int(round(215 * draw))
        a, pad, asc = self.tc.get(f'{deg:03d}°', FONT_MONO, 34 * u, 0.1)
        blit(layer, a, pts[-1][0] + 30 * u, pts[-1][1] - 60 * u, 1.0, 1.0)
        f += (1.0 - f) * layer * (0.8 * out)

    def draw(self, f, t):
        self.slate(f, t)


# --------------------------------------------------------------- frames
class Source:
    """Sequential decoder of the cropped source at output resolution."""
    def __init__(self, W, H, start_frame=0):
        self.W, self.H = W, H
        vf = (f'crop={CROP_W:.2f}:{CROP_H:.2f}:{CROP_X:.2f}:{CROP_Y:.2f},'
              f'scale={W}:{H}:flags=lanczos')
        ss = start_frame / FPS
        self.p = subprocess.Popen(['ffmpeg', '-v', 'error', '-ss', f'{ss:.4f}', '-i', SRC,
                                   '-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'gray', '-'],
                                  stdout=subprocess.PIPE, bufsize=W * H * 4)
        self.next = start_frame; self.cache = {}
    def get(self, n):
        while self.next <= n:
            buf = self.p.stdout.read(self.W * self.H)
            if len(buf) < self.W * self.H:
                buf = None
            if buf is None:
                fr = self.cache[max(self.cache)] if self.cache else np.zeros((self.H, self.W), np.float32)
            else:
                fr = np.frombuffer(buf, np.uint8).reshape(self.H, self.W).astype(np.float32) / 255
            self.cache[self.next] = fr; self.next += 1
            for k in list(self.cache):
                if k < n - 3:
                    del self.cache[k]
        return self.cache[n]

class Mattes:
    X0, X1 = 1100, 3700
    def __init__(self, d, W, H):
        self.d, self.W, self.H = d, W, H; self.c = {}
        # feather out the referee left of the athlete. The original pushes in
        # at the end, so the athlete drifts left: the cut line follows his
        # torso edge per frame instead of sitting at a fixed x.
        self.xs = np.arange(SRC_W, dtype=np.float32)
        edges = {}
        for n in range(1108, 1187):
            fn = os.path.join(d, f'm{n:05d}.png')
            if not os.path.exists(fn):
                continue
            m = np.asarray(Image.open(fn)) > 128
            xs = [np.nonzero(m[y])[0] for y in (1100, 1200, 1300)]
            xs = [c.min() + self.X0 for c in xs if len(c)]
            if xs:
                edges[n] = float(min(xs))
        ks = sorted(edges)
        raw = np.array([edges[k] for k in ks]) if ks else np.array([1600.0])
        # robust smoothing: running median then mean (no frame-to-frame jitter)
        med = np.array([np.median(raw[max(0, i - 3):i + 4]) for i in range(len(raw))])
        sm = np.array([med[max(0, i - 2):i + 3].mean() for i in range(len(med))])
        self.edge = dict(zip(ks, sm))
        # title band rows (source space): per row, the body's left silhouette
        # in each frame, with single-frame dropouts (edge jumping right of both neighbours)
        # clamped back. The matte
        # model drops the torso side in single frames; the clamped edge is
        # used to fill those dropouts so the title never shows through him.
        self.r0 = int(CROP_Y + 0.33 * CROP_H); self.r1 = int(CROP_Y + 0.75 * CROP_H)
        raw_l = {}
        for n in ks:
            m = np.asarray(Image.open(os.path.join(d, f'm{n:05d}.png')))[self.r0:self.r1] > 38
            anyx = m.any(1)
            raw_l[n] = np.where(anyx, m.argmax(1), 10 ** 6).astype(np.int64)
        self.left = {}
        for n in ks:
            nb = [raw_l[k] for k in (n - 1, n + 1) if k in raw_l]
            self.left[n] = np.minimum(raw_l[n], np.max(np.stack(nb), 0)) if nb else raw_l[n]
    def edge_x(self, n):
        n = int(min(max(n, 1108), 1186))
        if n in self.edge:
            return self.edge[n]
        ks = sorted(self.edge)
        return self.edge[min(ks, key=lambda k: abs(k - n))] if ks else 1600.0
    def get(self, n):
        n = int(min(max(n, 1108), 1186))
        if n in self.c:
            return self.c[n]
        cur = np.zeros((SRC_H, SRC_W), np.float32)
        mx = np.zeros((SRC_H, SRC_W), np.float32)
        # current matte + temporal max over neighbours (catches limbs the
        # model drops in motion-blurred frames; used only at partial weight)
        for nn in (n - 1, n, n + 1):
            fn = os.path.join(self.d, f'm{min(max(nn, 1108), 1186):05d}.png')
            if os.path.exists(fn):
                m = np.asarray(Image.open(fn), np.float32) / 255
                np.maximum(mx[:, self.X0:self.X1], m, out=mx[:, self.X0:self.X1])
                if nn == n:
                    cur[:, self.X0:self.X1] = m
                    if n in self.left:
                        sub = cur[self.r0:self.r1, self.X0:self.X1]
                        L = self.left[n]; S = (sub > 0.85).argmax(1)
                        has = (sub > 0.85).any(1)
                        for r in np.nonzero(has & (L < 10 ** 5))[0]:
                            l = int(L[r]); s0 = int(S[r])
                            if 0 < s0 - l <= 320:
                                sub[r, l:s0] = np.maximum(sub[r, l:s0], 0.97)
        x0, y0 = int(round(CROP_X)), int(round(CROP_Y))
        e = self.edge_x(n)
        # before the hit the referee's torso is in the matte: cut it just left
        # of the athlete. After it, only his arm is: feather that near the
        # crop edge so the athlete's hips are never touched as he drifts left.
        w = clamp01((n - 1122) / 12.0)
        lo = (1 - w) * (e - 260) + w * self.X0
        xramp = np.clip((self.xs - lo) / 200, 0, 1)
        out = []
        for full in (cur, mx):
            full *= xramp[None, :]
            crop = full[y0:y0 + int(round(CROP_H)), x0:x0 + int(round(CROP_W))]
            m = cv2.resize(crop, (self.W, self.H), interpolation=cv2.INTER_AREA)
            out.append(np.clip((m - 0.08) / 0.84, 0, 1))
        if len(self.c) > 6:
            self.c.pop(min(self.c))
        self.c[n] = tuple(out)
        return self.c[n]
    def rim_line(self, n):
        """src x where the rim light may start (just left of the torso)."""
        return self.edge_x(n) - 90

FLOW = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
def interp(A, B, t, extras=()):
    """Flow-based in-between of A,B (+ extra planes warped identically)."""
    H, W = A.shape
    sw = 960; sh = int(round(H * sw / W))
    a8 = cv2.resize((A * 255).astype(np.uint8), (sw, sh), interpolation=cv2.INTER_AREA)
    b8 = cv2.resize((B * 255).astype(np.uint8), (sw, sh), interpolation=cv2.INTER_AREA)
    fab = FLOW.calc(a8, b8, None); fba = FLOW.calc(b8, a8, None)
    sx = W / sw
    fab = cv2.resize(fab, (W, H)) * sx; fba = cv2.resize(fba, (W, H)) * sx
    gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    ma = (gx - t * fab[..., 0], gy - t * fab[..., 1])
    mb = (gx - (1 - t) * fba[..., 0], gy - (1 - t) * fba[..., 1])
    def mix(pa, pb):
        wa = cv2.remap(pa, ma[0], ma[1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        wb = cv2.remap(pb, mb[0], mb[1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        return wa * (1 - t) + wb * t
    return mix(A, B), [mix(ea, eb) for ea, eb in extras]

# ------------------------------------------------------------------ look
class Look:
    def __init__(self, W, H, seed=7):
        self.W, self.H = W, H
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / math.sqrt(2)
        self.vig = (1 - 0.22 * r ** 2.2).astype(np.float32)
        rng = np.random.default_rng(seed)
        gh, gw = H // 2, W // 2
        self.grain = []
        for i in range(6):
            g = rng.standard_normal((gh, gw)).astype(np.float32)
            g = cv2.GaussianBlur(g, (0, 0), 0.6)
            self.grain.append(cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR))
        self.rng = rng
        self.lut = self._curve()
    def _curve(self):
        x = np.linspace(0, 1, 1024, dtype=np.float32)
        s = x * x * (3 - 2 * x)
        y = x + 0.30 * (s - x)                 # gentle S
        y = 0.010 + y * 0.982                  # tiny black lift / roll-off
        return y.astype(np.float32)
    def apply(self, f, k, grain_amt=0.016):
        idx = np.clip(f * 1023, 0, 1023).astype(np.int32)
        f = self.lut[idx]
        f *= self.vig
        g = self.grain[k % len(self.grain)]
        if k % 2:
            g = g[::-1, ::-1]
        # grain strongest in mid-tones
        f += g * grain_amt * (0.35 + 2.6 * f * (1 - f))
        return f

def punch(f, t):
    """Zoom punch envelope on big hits."""
    hits = [(5.489, 0.025), (12.846, 0.035), (14.582, 0.018), (18.646, 0.018)]
    s = 1.0
    for h, amt in hits:
        if h <= t < h + 0.45:
            s += amt * (1 - ease_out((t - h) / 0.45))
    if s <= 1.0005:
        return f, 1.0
    H, W = f.shape
    M = cv2.getRotationMatrix2D((W / 2, H * 0.45), 0, s)
    return cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE), s

# ------------------------------------------------------------ victory fx
def fade_comp_gain(srcf, lum):
    # the original edit starts fading out at ~23.0s; neutralise it
    ref = 56.5
    l = lum[min(int(srcf), len(lum) - 1)]
    return float(np.clip(ref / max(l, 1), 1.0, 1.45)) if srcf > 1140 else 1.0

def fill_soft_edges(m, y0, y1, maxw):
    """In rows y0:y1, make the half-detected bands at the body's left and
    right silhouette solid: the matte model sometimes returns 0.3-0.7 alpha
    over the torso's side for a few frames, which let the title show through."""
    band = m[y0:y1]
    W = band.shape[1]
    lo = band > 0.15; hi = band > 0.85
    xs = np.arange(W)
    for r in range(band.shape[0]):
        lr, hr = lo[r], hi[r]
        if not hr.any():
            continue
        l = int(np.argmax(lr)); s0 = int(np.argmax(hr))
        if 0 < s0 - l <= maxw:
            band[r, l:s0] = np.maximum(band[r, l:s0], 0.97)
        rr = W - 1 - int(np.argmax(lr[::-1])); s1 = W - 1 - int(np.argmax(hr[::-1]))
        if 0 < rr - s1 <= maxw:
            band[r, s1 + 1:rr + 1] = np.maximum(band[r, s1 + 1:rr + 1], 0.97)
    return m


def victory(f, mm, t, W, H, big, rim_x=1560.0, sink=None):
    """f: graded-before frame, m: athlete matte (output space).
    sink: dict that receives the name layer (ring, fill, athlete matte)
    instead of drawing it, for exporting it as its own layer."""
    t_dim0 = 22.357
    if t < t_dim0:
        return f
    # gentle build while the arm travels (motion blur defeats any matte),
    # the full isolation snaps in on the hit when the arm is at the top
    k = 0.40 * ease_in_out((t - t_dim0) / (VIC_RAISE_OUT - t_dim0))
    if t >= VIC_RAISE_OUT:
        k = 0.40 + 0.60 * ease_out((t - VIC_RAISE_OUT) / 0.22)
    hit = max(0.0, 1 - (t - VIC_RAISE_OUT) / 0.30) if t >= VIC_RAISE_OUT else 0.0
    after = t >= VIC_RAISE_OUT
    u = W / 3840
    m, mx = mm
    if after:
        pad = int(0.04 * H)
        y0 = max(0, int(big.cap_top) - pad); y1 = min(H, int(big.cap_top + big.cap_h) + pad)
        m = fill_soft_edges(m.copy(), y0, y1, int(0.06 * W))
    # composite matte: current frame, plus a partial weight of the temporal
    # max so blurred limbs are not cut, without hard ghost shapes
    # the temporal max only helps while limbs are blurred (raise + swing);
    # once he holds the pose it is retired so edges stay crisp and stable
    w_mx = 0.35 * (1 - ease_in_out((t - 23.75) / 0.35))
    ms = cv2.GaussianBlur(np.maximum(m, w_mx * mx) if w_mx > 0.005 else m,
                          (0, 0), 1.2 * u + 0.5)
    # background: darken + slight defocus, with a soft light behind the athlete
    small = cv2.resize(f, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), 2.0)
    blur = cv2.resize(small, (W, H), interpolation=cv2.INTER_LINEAR)
    bg = f + (blur - f) * (0.55 * k)
    bg = bg * (1 - 0.62 * k)
    # light behind athlete (centre from the matte)
    ys, xs = np.nonzero(m[::8, ::8] > 0.5)
    if len(xs):
        cx, cy = xs.mean() * 8, ys.mean() * 8 - 0.12 * H
    else:
        cx, cy = 0.62 * W, 0.4 * H
    if not hasattr(victory, 'yy') or victory.yy.shape != (H, W):
        victory.yy, victory.xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d2 = ((victory.xx - cx) / (0.30 * W)) ** 2 + ((victory.yy - cy) / (0.55 * H)) ** 2
    glow = np.exp(-d2).astype(np.float32)
    bg = bg + glow * (0.05 * k + 0.04 * hit)
    out = bg
    # typography behind the athlete
    if after:
        ring = np.zeros((H, W), np.float32); fill = np.zeros((H, W), np.float32)
        big.render(t, ring, fill)
        if sink is not None:
            sink.update(ring=ring, fill=fill, ms=ms)
        else:
            out = out + (1 - out) * fill
            out = out + (0.92 - out) * ring
    # athlete in front (keeps his own exposure, tiny lift)
    ath = f * (1.0 + 0.05 * k) + 0.05 * hit * f
    out = out * (1 - ms) + ath * ms
    # rim light / outline: thin bright edge outside the matte, plus glow
    if k > 0.01:
        mb = (m > 0.5).astype(np.uint8)
        rr = max(1, int(round(5 * u)))
        dil = cv2.dilate(mb, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * rr + 1, 2 * rr + 1)))
        edge = (dil - mb).astype(np.float32)
        edge = cv2.GaussianBlur(edge, (0, 0), 0.9 * u + 0.4)
        glowe = cv2.GaussianBlur(edge, (0, 0), 18 * u + 1)
        # outline draws on top-down during the raise, full on the hit
        reveal = ease_in_out((t - 22.45) / 0.45)
        if reveal < 1:
            yl = reveal * H * 1.1
            grad = np.clip((yl - victory.yy) / (0.08 * H), 0, 1)
            edge *= grad; glowe *= grad
        # no rim where the referee is feathered out (avoids a straight edge)
        xs = CROP_X + (np.arange(W, dtype=np.float32) + 0.5) * CROP_W / W
        rimw = np.clip((xs - rim_x) / 160, 0, 1)[None, :]
        edge *= rimw; glowe *= rimw
        e_op = 0.32 + 0.30 * hit
        out = out + (1 - out) * edge * e_op * k
        out = out + glowe * (0.10 + 0.22 * hit) * k
    # impact flash (exposure bloom, not a white frame)
    if hit > 0:
        out = out + (1 - out) * 0.08 * hit ** 2
    return out

def intro_title(f, t, title):
    """Opening hollow title over the intro shots (no athlete to isolate)."""
    H, W = f.shape
    ring = np.zeros((H, W), np.float32); fill = np.zeros((H, W), np.float32)
    title.render(t, ring, fill)
    # a touch of dimming so the hairline letters read on bright daylight shots
    dim = 0.22 * ease_out(t / 0.15) * ease_in_out((INTRO_END - t) / 0.08)
    f = f * (1 - dim)
    f = f + (1 - f) * fill
    return f + (0.92 - f) * ring

# ----------------------------------------------------- editable layers
class Layers:
    """Export for Premiere: footage per cut (grade, slow motion, victory
    isolation and zoom punches baked) and every graphic as its own alpha
    clip. Alpha is recovered exactly by drawing a graphic over black and
    over white; title colours are passed through the same grade curve."""
    TRACKS = {'V1': 'Kadrovi', 'V2': 'Zatamnjenje uvoda', 'V3': 'U NASTAVKU...',
              'V4': 'ANDREJ VELANAC', 'V5': 'Natpis - linija', 'V6': 'Natpis - ADCC',
              'V7': 'Natpis - podnaslov', 'V8': 'Fade (crno)'}
    def __init__(self, d, W, H, look, gfx):
        self.d, self.W, self.H, self.look, self.gfx = d, W, H, look, gfx
        os.makedirs(os.path.join(d, 'media'), exist_ok=True)
        self.open = {}; self.items = []
        self.slate_parts = [('V5', 'natpis_linija', 'line'), ('V6', 'natpis_ADCC_SERBIAN_NATIONALS', 'title'),
                            ('V7', 'natpis_NO-GI_2026', 'sub')]

    def _w(self, name, track, k, alpha):
        if name not in self.open:
            ext = 'mov' if alpha else 'mp4'
            fn = f'{track}_{len(self.items):02d}_{name}.{ext}'
            cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgba' if alpha else 'gray',
                   '-s', f'{self.W}x{self.H}', '-r', str(FPS), '-i', '-']
            if alpha:
                cmd += ['-c:v', 'qtrle', '-pix_fmt', 'argb']
            else:
                cmd += ['-c:v', 'libx264', '-preset', 'slow', '-crf', '14', '-g', '25', '-pix_fmt', 'yuv420p',
                        '-profile:v', 'high', '-tune', 'grain', '-color_primaries', 'bt709',
                        '-color_trc', 'bt709', '-colorspace', 'bt709', '-movflags', '+faststart']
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

    def _rgba(self, track, name, k, col, a):
        o = np.empty((self.H, self.W, 4), np.uint8)
        c = (np.clip(col, 0, 1) * 255 + 0.5).astype(np.uint8)
        o[..., 0] = c; o[..., 1] = c; o[..., 2] = c
        o[..., 3] = (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
        o[..., :3][o[..., 3] == 0] = 0
        self._w(name, track, k, True).stdin.write(o.tobytes())

    def _keep(self, k, live):
        for n in [n for n in self.open if n not in live]:
            self._close(n)

    def _title(self, ring, fill):
        cb = fill + (0.92 - fill) * ring
        cw = 1 + (0.92 - 1) * ring
        a = np.clip(1 - (cw - cb), 0, 1)
        g = np.where(a > 1e-4, cb / np.maximum(a, 1e-4), 0)
        col = self.look.lut[np.clip(g * 1023, 0, 1023).astype(np.int32)] * self.look.vig
        return col, a

    def frame(self, k, t, foot, sink, fade):
        live = set()
        seg = next(i for i, S in enumerate(SEGMENTS) if S[0] - 1e-9 <= t < S[1])
        name = f'kadar_{seg + 1:02d}'; live.add(name)
        self._keep(k, live | {n for n in self.open if not n.startswith('kadar_')})
        self._w(name, 'V1', k, False).stdin.write((np.clip(foot, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
        H, W = self.H, self.W
        if t < INTRO_END:
            dim = 0.22 * ease_out(t / 0.15) * ease_in_out((INTRO_END - t) / 0.08)
            live.add('zatamnjenje')
            self._rgba('V2', 'zatamnjenje', k, np.zeros((H, W), np.float32), np.full((H, W), dim, np.float32))
            ring = np.zeros((H, W), np.float32); fill = np.zeros((H, W), np.float32)
            self.gfx.intro.render(t, ring, fill)
            if ring.max() > 0 or 'U_NASTAVKU' in self.open:
                col, a = self._title(ring, fill)
                live.add('U_NASTAVKU'); self._rgba('V3', 'U_NASTAVKU', k, col, a)
        if sink and 'ring' in sink:
            col, a = self._title(sink['ring'], sink['fill'])
            live.add('ANDREJ_VELANAC'); self._rgba('V4', 'ANDREJ_VELANAC', k, col, a * (1 - sink['ms']))
        if 6.650 <= t <= 9.729 + 0.3:
            for track, nm, part in self.slate_parts:
                cb = np.zeros((H, W), np.float32); self.gfx.slate(cb, t, (part,))
                cw = np.ones((H, W), np.float32); self.gfx.slate(cw, t, (part,))
                a = np.clip(1 - (cw - cb), 0, 1)
                if a.max() > 0 or nm in self.open:
                    col = cb / np.maximum(a, 1e-4)
                    live.add(nm); self._rgba(track, nm, k, col, a)
        if fade < 1:
            nm = 'fade_pocetak' if t < 1 else 'fade_kraj'
            live.add(nm)
            self._rgba('V8', nm, k, np.zeros((H, W), np.float32), np.full((H, W), 1 - fade, np.float32))
        self._keep(k, live)

    def close(self, audio_items=()):
        import json
        for n in list(self.open):
            self._close(n)
        with open(os.path.join(self.d, 'layers.json'), 'w') as fh:
            json.dump(dict(fps=FPS, width=self.W, height=self.H, frames=NFRAMES,
                           tracks=self.TRACKS, items=self.items, audio=list(audio_items)), fh, indent=1)

# ----------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--width', type=int, default=3840)
    ap.add_argument('--start', type=float, default=0.0)
    ap.add_argument('--end', type=float, default=DUR)
    ap.add_argument('--mattes', default='/tmp/claude-0/s/478637036063/scratchpad/mattes')
    ap.add_argument('--lum', default='/tmp/claude-0/s/478637036063/scratchpad/lum.npy')
    ap.add_argument('--crf', type=int, default=16)
    ap.add_argument('--preset', default='medium')
    ap.add_argument('--audio', default=None)
    ap.add_argument('--frames', default=None, help='dump PNGs at these comma-separated times')
    ap.add_argument('--layers', default=None, help='export editable layers for Premiere to this folder')
    args = ap.parse_args()

    W = args.width; H = int(round(W * 9 / 16 / 2)) * 2
    k0 = int(round(args.start * FPS)); k1 = int(round(args.end * FPS))
    plans = [frame_plan(k) for k in range(k0, k1)]
    first_src = min(p[0] for p in plans)
    src = Source(W, H, first_src)
    mattes = Mattes(args.mattes, W, H)
    look = Look(W, H)
    gfx = Graphics(W, H)
    lum = np.load(args.lum)
    dump = set()
    if args.frames:
        dump = {int(round(float(x) * FPS)) for x in args.frames.split(',')}
    lay = Layers(args.layers, W, H, look, gfx) if args.layers else None
    enc = None
    if not args.frames and not lay:
        cmd = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'gray',
               '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-']
        if args.audio:
            cmd += ['-ss', f'{args.start:.4f}', '-t', f'{(k1 - k0) / FPS:.4f}', '-i', args.audio,
                    '-map', '0:v', '-map', '1:a', '-c:a', 'aac', '-b:a', '320k']
        cmd += ['-c:v', 'libx264', '-preset', args.preset, '-crf', str(args.crf),
                '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-tune', 'grain',
                '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
                '-movflags', '+faststart', args.out]
        enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for j, k in enumerate(range(k0, k1)):
        t = k / FPS
        a, b, fr = plans[j]
        vic = t >= 22.357 - 1e-9 and a >= 1100
        A = src.get(a)
        if fr > 0:
            B = src.get(b)
            extras = list(zip(mattes.get(a), mattes.get(b))) if vic else []
            f, ex = interp(A, B, fr, extras)
            m = (ex[0], ex[1]) if vic else None
        else:
            f = A.copy(); m = mattes.get(a) if vic else None
        sf = a + fr
        g = fade_comp_gain(sf, lum)
        if g != 1.0:
            f = f * g
        sink = {} if lay else None
        if vic:
            rim_x = (1 - fr) * mattes.rim_line(a) + fr * mattes.rim_line(b if fr > 0 else a)
            f = victory(f, m, t, W, H, gfx.big, rim_x, sink=sink)
        if t < INTRO_END and not lay:
            f = intro_title(f, t, gfx.intro)
        f, _ = punch(f, t)
        f = look.apply(f, k)
        fade = 1.0
        # final fade to black (music tail)
        if t > 25.0:
            fade *= 1 - ease_in_out((t - 25.0) / 0.65)
        # head-in from black over the first 3 frames
        if t < 0.06:
            fade *= ease_out(t / 0.06)
        if lay:
            lay.frame(k, t, f, sink, fade)
            if j % 50 == 0:
                print(f'frame {k} t={t:.2f}', flush=True)
            continue
        gfx.draw(f, t)
        f *= fade
        o = (np.clip(f, 0, 1) * 255 + 0.5).astype(np.uint8)
        if k in dump and m is not None and os.environ.get('DBG_MATTE'):
            Image.fromarray((np.clip(m[0], 0, 1) * 255).astype(np.uint8)).save(os.path.join(os.path.dirname(args.out) or '.', f'matte_{t:06.2f}.png'))
        if k in dump:
            Image.fromarray(o).save(os.path.join(os.path.dirname(args.out) or '.', f'frame_{t:06.2f}.png'))
        if enc:
            enc.stdin.write(o.tobytes())
        if j % 50 == 0:
            print(f'frame {k} t={t:.2f} src={a}+{fr:.2f}', flush=True)
    if enc:
        enc.stdin.close(); enc.wait()
    if lay:
        import json
        ap_ = os.path.join(args.layers, 'media', 'audio.json')
        lay.close(json.load(open(ap_)) if os.path.exists(ap_) else ())
    src.p.kill()

if __name__ == '__main__':
    main()
