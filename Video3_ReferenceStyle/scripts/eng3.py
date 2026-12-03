import json, math, os
import numpy as np, cv2, skia
W, H = 1080, 1920
FPS = 24000 / 1001
SFPS = 30000 / 1001
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)

RED = (227, 36, 27); RED_D = (150, 14, 10); WHITE = (246, 244, 240); INK = (8, 8, 9); PAPER = (236, 235, 232)
FD = '/usr/share/fonts/opentype/inter/'
TF = {
    'anton': skia.Typeface.MakeFromFile('fonts/Anton-Regular.ttf'),
    'serif': skia.Typeface.MakeFromFile('fonts/DMSerifDisplay-Regular.ttf'),
    'serif_i': skia.Typeface.MakeFromFile('fonts/DMSerifDisplay-Italic.ttf'),
    'light': skia.Typeface.MakeFromFile(FD + 'InterDisplay-Light.otf'),
    'reg': skia.Typeface.MakeFromFile(FD + 'InterDisplay-Regular.otf'),
    'med': skia.Typeface.MakeFromFile(FD + 'InterDisplay-Medium.otf'),
    'sb': skia.Typeface.MakeFromFile(FD + 'InterDisplay-SemiBold.otf'),
    'black': skia.Typeface.MakeFromFile(FD + 'InterDisplay-Black.otf'),
    'black_i': skia.Typeface.MakeFromFile(FD + 'InterDisplay-BlackItalic.otf'),
    'xb_i': skia.Typeface.MakeFromFile(FD + 'InterDisplay-ExtraBoldItalic.otf'),
}
_fc = {}
def font(name, size):
    k = (name, round(size, 1))
    if k not in _fc:
        f = skia.Font(TF[name], size); f.setSubpixel(True); f.setEdging(skia.Font.Edging.kAntiAlias); _fc[k] = f
    return _fc[k]

def cl(x, a=0.0, b=1.0): return max(a, min(b, x))
def prog(t, a, b): return cl((t - a) / (b - a)) if b != a else float(t >= a)
def eo_expo(x): return 1 if x >= 1 else 1 - 2 ** (-10 * x)
def ei_expo(x): return 0 if x <= 0 else 2 ** (10 * x - 10)
def eo_cubic(x): return 1 - (1 - x) ** 3
def eio_cubic(x): return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2
def eo_quint(x): return 1 - (1 - x) ** 5
def eio_quint(x): return 16 * x ** 5 if x < .5 else 1 - (-2 * x + 2) ** 5 / 2
def eo_back(x, s=1.6): x = x - 1; return 1 + (s + 1) * x ** 3 + s * x ** 2
def lerp(a, b, x): return a + (b - a) * x
def col(c, a=1.0): return skia.Color4f(c[0] / 255, c[1] / 255, c[2] / 255, cl(a))
def ci(c, a=1.0): return skia.Color(int(c[0]), int(c[1]), int(c[2]), int(round(cl(a) * 255)))
def spring(x, k=7.0, z=0.42):
    """damped spring 0->1 overshoot (x in seconds-normalized units)"""
    if x <= 0: return 0.0
    return 1 - math.exp(-z * k * x) * math.cos(k * math.sqrt(1 - z * z) * x)

# ---------------- media ----------------
F = np.load('src_frames.npy', mmap_mode='r')
M = np.load('mattes_hr.npy', mmap_mode='r')
EDL = json.load(open('edl.json'))
NSRC = F.shape[0]
CUTS = [16.95, 18.92, 21.19, 24.86, 35.57, 40.51, 44.48, 47.45, 55.62]

def seg_at(t):
    for s in EDL:
        if s['out_in'] - 1e-6 <= t < s['out_out'] - 1e-6: return s
    return EDL[-1]
def src_time(t):
    s = seg_at(t); st = s['src_in'] + (t - s['out_in'])
    st = min(st, s['src_out'] - 0.5 / SFPS)
    for c in CUTS:
        if s['src_in'] < c < s['src_out']:
            if c > s['src_out'] - 0.25 and st >= c: st = c - 1.5 / SFPS
            if c < s['src_in'] + 0.25 and st < c: st = c + 0.5 / SFPS
    return st
def src_index(t): return int(cl(round(src_time(t) * SFPS), 0, NSRC - 1))
def cam_b(t): return sum(c <= src_time(t) for c in CUTS) % 2 == 1

# ---- red-noir grade: magenta/pink neon -> deep red, everything else -> neutral mono ----
def _curve(x, c=0.55, lift=0.03, gain=0.97):
    s = x * x * (3 - 2 * x); y = lerp(x, s, c); return lift + y * (gain - lift)
LUTC = (np.clip(_curve(np.linspace(0, 1, 256)) * 255, 0, 255)).astype(np.uint8)
LUTBW = (np.clip(_curve(np.linspace(0, 1, 256) ** 1.08, 0.95, 0.0, 1.0) * 255, 0, 255)).astype(np.uint8)
SHARP = np.array([[0, -0.3, 0], [-0.3, 2.2, -0.3], [0, -0.3, 0]], np.float32)
NATURAL = True   # original footage colours (only a gentle contrast curve)
LUTN = (np.clip(_curve(np.linspace(0, 1, 256), 0.18, 0.012, 0.99) * 255, 0, 255)).astype(np.uint8)
_gc = {}
def graded(idx, mode='noir'):
    k = (idx, mode)
    if k in _gc: return _gc[k]
    fr = np.asarray(F[idx])  # RGB
    if NATURAL:
        out = cv2.LUT(fr, LUTN)
        out = cv2.filter2D(out, -1, SHARP)
        if len(_gc) > 8: _gc.clear()
        _gc[k] = out
        return out
    if mode == 'bw':
        l = cv2.cvtColor(fr, cv2.COLOR_RGB2GRAY)
        l = cv2.LUT(l, LUTBW)
        out = np.repeat(l[..., None], 3, 2)
    else:
        hsv = cv2.cvtColor(fr, cv2.COLOR_RGB2HSV_FULL).astype(np.float32)
        h = hsv[..., 0] * 360 / 256; s = hsv[..., 1] / 255; v = hsv[..., 2] / 255
        # hue weight: magenta..red..orange (290..380)
        dh = ((h - 335 + 180) % 360) - 180
        hw = np.clip(1 - (np.abs(dh) - 30) / 25, 0, 1)
        sw = np.clip((s - 0.30) / 0.3, 0, 1)
        m = hw * sw
        l = cv2.cvtColor(fr, cv2.COLOR_RGB2GRAY)
        l = cv2.LUT(l, LUTC).astype(np.float32) / 255
        lm = np.clip(l * 0.92, 0, 1)
        gray = np.stack([lm * 0.99, lm * 0.99, lm * 1.0], -1)
        redv = np.clip(v * 0.82, 0, 1) ** 1.25
        red = np.stack([redv * 0.95, redv * 0.13, redv * 0.10], -1)
        mt = np.asarray(M[idx]).astype(np.float32) / 255
        if mt.max() > 0.5:
            mt = cv2.GaussianBlur(cv2.dilate(mt, np.ones((5, 5), np.uint8)), (0, 0), 2.5)
            m = np.maximum(m * 0.92, 0.80) * (1 - mt)      # whole set goes red, person stays mono
        else:
            m = m * 0.92
        redv = np.clip(l * 1.05, 0, 1) ** 1.1
        red = np.stack([np.clip(redv * 1.05 + 0.03, 0, 1), redv * 0.14, redv * 0.11], -1)
        out = gray * (1 - m[..., None]) + red * m[..., None]
        out = np.clip(out * 255, 0, 255).astype(np.uint8)
    out = cv2.filter2D(out, -1, SHARP)
    if len(_gc) > 8: _gc.clear()
    _gc[k] = out
    return out

# head anchors (source px) per camera
HEAD_A = (668, 140); HEAD_B = (620, 175)
def spk_matrix(scale, anchor, out):
    k = scale * H / 720
    return np.array([[k, 0, out[0] - k * anchor[0]], [0, k, out[1] - k * anchor[1]]], np.float32)
def fit_out(scale, anchor, out):
    """clamp out-position so the source covers the whole canvas"""
    k = scale * H / 720
    ox = cl(out[0], W - k * (1280 - anchor[0]), k * anchor[0])
    oy = cl(out[1], H - k * (720 - anchor[1]), k * anchor[1])
    return ox, oy

def speaker(t, scale=1.0, head_out=(540, 560), mode="noir", blur=0.0, matte=False, anchor=None, drift=1.0, fit=True):
    idx = src_index(t)
    img = graded(idx, mode)
    if anchor is None: anchor = HEAD_B if cam_b(t) else HEAD_A
    dx = (3.0 * math.sin(t * 0.9) + 1.6 * math.sin(t * 2.3 + 1)) * drift
    dy = (2.2 * math.sin(t * 0.7 + 2) + 1.2 * math.sin(t * 1.9)) * drift
    o = (head_out[0] + dx, head_out[1] + dy)
    if fit: o = fit_out(scale, anchor, o)
    Mx = spk_matrix(scale, anchor, o)
    fr = cv2.warpAffine(img, Mx, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32) / 255
    if blur > 0.3:
        sm = cv2.resize(fr, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        sm = cv2.GaussianBlur(sm, (0, 0), blur / 4)
        fr = cv2.resize(sm, (W, H), interpolation=cv2.INTER_LINEAR)
    mt = None
    if matte:
        mt = cv2.warpAffine(np.asarray(M[idx]), Mx, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        mt = cv2.GaussianBlur(mt, (0, 0), 1.2).astype(np.float32) / 255
    return fr, mt

# ---------------- skia ----------------
class Layer:
    def __init__(self):
        self.a = np.zeros((H, W, 4), np.uint8); self.s = skia.Surface(self.a); self.c = self.s.getCanvas()
    def clear(self): self.c.clear(skia.ColorTRANSPARENT)
    def get(self): return self.a.astype(np.float32) / 255

def paint(c, a=1.0, blur=0.0, stroke=0.0, cap=True):
    p = skia.Paint(AntiAlias=True); p.setColor4f(col(c, a))
    if stroke > 0:
        p.setStyle(skia.Paint.kStroke_Style); p.setStrokeWidth(stroke)
        if cap: p.setStrokeCap(skia.Paint.kRound_Cap); p.setStrokeJoin(skia.Paint.kRound_Join)
    if blur > 0.25: p.setImageFilter(skia.ImageFilters.Blur(blur, blur))
    return p
def text_w(s, f, track=0.0):
    if track == 0: return f.measureText(s)
    return sum(f.measureText(ch) + track for ch in s) - track
def draw_text(cv, s, x, y, f, c, a=1.0, track=0.0, align='l', blur=0.0, p=None):
    if a <= 0.003: return 0
    w = text_w(s, f, track)
    if align == 'c': x -= w / 2
    elif align == 'r': x -= w
    p = p or paint(c, a, blur)
    if track == 0: cv.drawString(s, x, y, f, p)
    else:
        for ch in s: cv.drawString(ch, x, y, f, p); x += f.measureText(ch) + track
    return w
def trim_path(path, p0, p1):
    lens = []; pm = skia.PathMeasure(path, False)
    while True:
        lens.append(pm.getLength())
        if not pm.nextContour(): break
    tot = sum(lens) or 1; a0, a1 = p0 * tot, p1 * tot
    d = skia.Path(); pm = skia.PathMeasure(path, False); acc = 0
    for L in lens:
        s0, s1 = max(a0 - acc, 0), min(a1 - acc, L)
        if s1 > s0: tmp = skia.Path(); pm.getSegment(s0, s1, tmp, True); d.addPath(tmp)
        acc += L; pm.nextContour()
    return d
def rrect(cv, x, y, w, h, r, c, a, stroke=0.0, blur=0.0):
    cv.drawRRect(skia.RRect.MakeRectXY(skia.Rect(x, y, x + w, y + h), r, r), paint(c, a, blur, stroke))

def over(base, L):
    a = L[..., 3:4]; return L[..., :3] * a + base * (1 - a)

rng = np.random.default_rng(11)
GRAIN = []
for i in range(8):
    g = rng.normal(0, 1, (H // 2, W // 2)).astype(np.float32); g = cv2.GaussianBlur(g, (0, 0), 0.7)
    GRAIN.append(cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR)[..., None])
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (1 - 0.42 * np.clip(((xx / W - 0.5) ** 2 * 1.6 + (yy / H - 0.48) ** 2 * 1.2) * 2.4, 0, 1) ** 1.5)[..., None]
