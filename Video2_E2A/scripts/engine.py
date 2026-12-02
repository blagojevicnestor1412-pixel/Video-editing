import json, math, sys, os, subprocess
import numpy as np, cv2, skia

W, H = 1920, 1080
FPS = 30000 / 1001
T_TOTAL = 28.70
HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)

# ---------------- palette / type ----------------
INK = (11, 11, 12)
BONE = (237, 232, 223)
GOLD = (222, 170, 102)
MUTE = (150, 146, 138)
FD = '/usr/share/fonts/opentype/inter/'
TF = {
    'serif': skia.Typeface.MakeFromFile('fonts/InstrumentSerif-Regular.ttf'),
    'serif_i': skia.Typeface.MakeFromFile('fonts/InstrumentSerif-Italic.ttf'),
    'sans': skia.Typeface.MakeFromFile(FD + 'InterDisplay-Medium.otf'),
    'sans_sb': skia.Typeface.MakeFromFile(FD + 'InterDisplay-SemiBold.otf'),
    'sans_l': skia.Typeface.MakeFromFile(FD + 'InterDisplay-Light.otf'),
    'mono': skia.Typeface.MakeFromFile('/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Medium.ttf'),
}
_fc = {}
def font(name, size):
    k = (name, round(size, 1))
    if k not in _fc:
        f = skia.Font(TF[name], size)
        f.setSubpixel(True); f.setEdging(skia.Font.Edging.kSubpixelAntiAlias if False else skia.Font.Edging.kAntiAlias)
        _fc[k] = f
    return _fc[k]

# ---------------- easing ----------------
def cl(x, a=0.0, b=1.0): return max(a, min(b, x))
def prog(t, a, b): return cl((t - a) / (b - a)) if b != a else float(t >= a)
def eo_expo(x): return 1 if x >= 1 else 1 - 2 ** (-10 * x)
def ei_expo(x): return 0 if x <= 0 else 2 ** (10 * x - 10)
def eo_cubic(x): return 1 - (1 - x) ** 3
def eio_cubic(x): return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2
def eo_quint(x): return 1 - (1 - x) ** 5
def eio_quint(x): return 16 * x ** 5 if x < .5 else 1 - (-2 * x + 2) ** 5 / 2
def eo_back(x, s=1.2): x = x - 1; return 1 + (s + 1) * x ** 3 + s * x ** 2
def lerp(a, b, x): return a + (b - a) * x
def inout(t, a, b, fi=0.25, fo=0.25, ein=eo_expo, eout=ei_expo):
    """1 while inside [a,b], animated in over fi and out over fo"""
    if t < a or t > b: return 0.0
    i = ein(prog(t, a, a + fi)) if fi > 0 else 1
    o = 1 - eout(prog(t, b - fo, b)) if fo > 0 else 1
    return min(i, o)

def col(c, a=1.0):
    return skia.Color4f(c[0] / 255, c[1] / 255, c[2] / 255, cl(a))
def ci(c, a=1.0):
    return skia.Color(int(c[0]), int(c[1]), int(c[2]), int(round(cl(a) * 255)))

# ---------------- media ----------------
F = np.load('src_frames.npy', mmap_mode='r')
M = np.load('mattes.npy', mmap_mode='r')
EDL = json.load(open('edl.json'))
NSRC = F.shape[0]

def src_index(t):
    for s in EDL:
        if s['out_in'] - 1e-6 <= t < s['out_out'] + 1e-6:
            st = s['src_in'] + (t - s['out_in'])
            for c in CUTS:  # never flash the other camera for a few frames at a segment edge
                if s['src_in'] < c < s['src_out']:
                    if c > s['src_out'] - 0.2 and st >= c: st = c - 1.5 / FPS
                    if c < s['src_in'] + 0.2 and st < c: st = c + 0.5 / FPS
            return int(cl(round(st * FPS), 0, NSRC - 1))
    s = EDL[-1]
    st = s['src_out'] + (t - s['out_out'])  # end card: keep running footage
    return int(cl(round(st * FPS), 0, NSRC - 1))

# grade LUT (applied at source res)
def build_lut():
    x = np.linspace(0, 1, 256)
    s = x * x * (3 - 2 * x)
    y = lerp(x, s, 0.42)                 # filmic contrast
    y = 0.022 + y * 0.958                 # lifted blacks, rolled highlights
    r = y + 0.020 * (y ** 2) - 0.012 * (1 - y) ** 3
    g = y + 0.006 * (y ** 2) - 0.002 * (1 - y) ** 3
    b = y - 0.014 * (y ** 2) + 0.016 * (1 - y) ** 3
    return [np.clip(c * 255, 0, 255).astype(np.uint8) for c in (r, g, b)]
LUT = build_lut()
SAT = 0.80
CUTS = [16.95, 18.92, 21.19, 24.86, 35.57, 40.51, 44.48, 47.45, 55.62]

_gcache = {}
def graded(idx):
    if idx in _gcache: return _gcache[idx]
    fr = np.asarray(F[idx])
    out = np.empty_like(fr)
    for c in range(3): out[..., c] = cv2.LUT(fr[..., c], LUT[c])
    # saturation 0.9, protect skin by mild hue-independent desat
    f = out.astype(np.float32)
    l = f @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    f = l[..., None] + (f - l[..., None]) * SAT
    out = np.clip(f, 0, 255).astype(np.uint8)
    out = cv2.filter2D(out, -1, np.array([[0, -0.25, 0], [-0.25, 2.0, -0.25], [0, -0.25, 0]], np.float32))  # mild sharpen
    if len(_gcache) > 6: _gcache.clear()
    _gcache[idx] = out
    return out

def spk_matrix(scale, anchor=(0.5, 0.5), out=(960, 540), src_w=1280, src_h=720):
    # map src px -> out px ; base fill = 1.5x for 1280
    k = scale * W / src_w
    ax, ay = anchor[0] * src_w, anchor[1] * src_h
    return np.array([[k, 0, out[0] - k * ax], [0, k, out[1] - k * ay]], np.float32)

def speaker(t, scale, anchor=(0.5, 0.5), out=(960, 540), blur=0.0, matte=False):
    idx = src_index(t)
    img = graded(idx)
    # handheld micro drift
    dx = 2.2 * math.sin(t * 0.9) + 1.3 * math.sin(t * 2.3 + 1)
    dy = 1.6 * math.sin(t * 0.7 + 2) + 1.0 * math.sin(t * 1.9)
    o = (out[0] + dx * scale, out[1] + dy * scale)
    Mx = spk_matrix(scale, anchor, o)
    fr = cv2.warpAffine(img, Mx, (W, H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
    fr = fr.astype(np.float32) / 255
    if blur > 0.3:
        sm = cv2.resize(fr, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        sm = cv2.GaussianBlur(sm, (0, 0), blur / 4)
        fr = cv2.resize(sm, (W, H), interpolation=cv2.INTER_LINEAR)
    mt = None
    if matte:
        Mm = spk_matrix(scale, anchor, o, 640, 360)
        mt = cv2.warpAffine(np.asarray(M[idx]), Mm, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        mt = cv2.GaussianBlur(mt, (0, 0), 1.6).astype(np.float32) / 255
    return fr, mt

# ---------------- skia layer helpers ----------------
class Layer:
    def __init__(self):
        self.a = np.zeros((H, W, 4), np.uint8)
        self.s = skia.Surface(self.a)
        self.c = self.s.getCanvas()
        self.used = False
    def clear(self):
        self.c.clear(skia.ColorTRANSPARENT); self.used = False
    def get(self):
        return self.a.astype(np.float32) / 255

def paint(c, a=1.0, blur=0.0, stroke=0.0, cap=True):
    p = skia.Paint(AntiAlias=True)
    p.setColor4f(col(c, a))
    if stroke > 0:
        p.setStyle(skia.Paint.kStroke_Style); p.setStrokeWidth(stroke)
        if cap: p.setStrokeCap(skia.Paint.kRound_Cap)
    if blur > 0.25:
        p.setImageFilter(skia.ImageFilters.Blur(blur, blur))
    return p

def text_w(s, f, track=0.0):
    if track == 0: return f.measureText(s)
    return sum(f.measureText(ch) + track for ch in s) - track

def draw_text(cv, s, x, y, f, c, a=1.0, track=0.0, align='l', blur=0.0):
    if a <= 0.003: return
    w = text_w(s, f, track)
    if align == 'c': x -= w / 2
    elif align == 'r': x -= w
    p = paint(c, a, blur)
    if track == 0:
        cv.drawString(s, x, y, f, p)
    else:
        for ch in s:
            cv.drawString(ch, x, y, f, p); x += f.measureText(ch) + track
    return w

def reveal_text(cv, s, x, y, f, c, p, a=1.0, align='l', track=0.0, stagger=0.06, rise=None, blur_in=False):
    """per-character masked rise reveal; p in [0,1+]"""
    w = text_w(s, f, track)
    if align == 'c': x -= w / 2
    elif align == 'r': x -= w
    rise = rise if rise is not None else f.getSize() * 0.9
    n = max(1, len(s))
    span = 1 + stagger * (n - 1)
    cx = x
    for i, ch in enumerate(s):
        cw = f.measureText(ch)
        q = eo_expo(cl((p * span - stagger * i)))
        if q > 0.001:
            cv.save()
            cv.clipRect(skia.Rect(cx - 4 - track, y - f.getSize() * 1.15, cx + cw + 4 + track, y + f.getSize() * 0.32))
            bl = (1 - q) * 6 if blur_in else 0
            cv.drawString(ch, cx, y + (1 - q) * rise, f, paint(c, a * (0.25 + 0.75 * q) if blur_in else a, bl))
            cv.restore()
        cx += cw + track
    return w

def line(cv, x0, y0, x1, y1, c, a, w=2.0, p=1.0, from_center=False):
    if p <= 0 or a <= 0: return
    if from_center:
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        x0, y0, x1, y1 = lerp(mx, x0, p), lerp(my, y0, p), lerp(mx, x1, p), lerp(my, y1, p)
    else:
        x1, y1 = lerp(x0, x1, p), lerp(y0, y1, p)
    cv.drawLine(x0, y0, x1, y1, paint(c, a, stroke=w))

def trim_path(path, p0, p1):
    # progress spread across ALL contours in order
    lens = []; pm = skia.PathMeasure(path, False)
    while True:
        lens.append(pm.getLength())
        if not pm.nextContour(): break
    tot = sum(lens) or 1; a0, a1 = p0 * tot, p1 * tot
    d = skia.Path(); pm = skia.PathMeasure(path, False); acc = 0
    for L in lens:
        s0, s1 = max(a0 - acc, 0), min(a1 - acc, L)
        if s1 > s0:
            tmp = skia.Path(); pm.getSegment(s0, s1, tmp, True); d.addPath(tmp)
        acc += L
        pm.nextContour()
    return d

def rrect(cv, x, y, w, h, r, c, a, stroke=0.0, blur=0.0):
    cv.drawRRect(skia.RRect.MakeRectXY(skia.Rect(x, y, x + w, y + h), r, r), paint(c, a, blur, stroke))

def glass_card(cv, x, y, w, h, a, hl=0.0):
    # shadow
    rrect(cv, x + 10, y + 26, w, h, 26, (0, 0, 0), 0.55 * a, blur=28)
    # body
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(x, y), skia.Point(x, y + h)],
                [ci((34, 33, 32), 0.92 * a), ci((20, 20, 20), 0.94 * a)]))
    cv.drawRRect(skia.RRect.MakeRectXY(skia.Rect(x, y, x + w, y + h), 26, 26), p)
    # border (top-lit)
    p2 = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.5)
    bc = tuple(int(lerp(a_, b_, hl)) for a_, b_ in zip((90, 88, 84), GOLD))
    p2.setShader(skia.GradientShader.MakeLinear([skia.Point(x, y), skia.Point(x, y + h)],
                 [ci(bc, (0.55 + 0.45 * hl) * a), ci(bc, 0.12 * a)]))
    cv.drawRRect(skia.RRect.MakeRectXY(skia.Rect(x + .75, y + .75, x + w - .75, y + h - .75), 25, 25), p2)

# ---------------- background plates ----------------
def ink_bg(t, glow=(0.5, 0.45), glow_a=0.10):
    yy, xx = np.mgrid[0:H:4, 0:W:4].astype(np.float32)
    d = np.sqrt(((xx / W - glow[0]) * 1.4) ** 2 + ((yy / H - glow[1])) ** 2)
    g = np.exp(-d * d / 0.18) * glow_a
    base = np.array(INK, np.float32) / 255
    warm = np.array((60, 46, 32), np.float32) / 255
    img = base[None, None] + g[..., None] * warm[None, None] * 4
    return cv2.resize(img, (W, H), interpolation=cv2.INTER_LINEAR)

_ink_cache = {}
def ink(glow=(0.5, 0.45), glow_a=0.10):
    k = (glow, glow_a)
    if k not in _ink_cache: _ink_cache[k] = ink_bg(0, glow, glow_a)
    return _ink_cache[k].copy()

rng = np.random.default_rng(7)
PART = [dict(x=rng.uniform(0, W), y=rng.uniform(0, H), r=rng.uniform(0.8, 3.2), z=rng.uniform(0.2, 1.0),
             a=rng.uniform(0.03, 0.11), ph=rng.uniform(0, 6.28)) for _ in range(26)]
def particles(cv, t, a=1.0, drift=(14, -9), par=(0, 0)):
    for p in PART:
        x = (p['x'] + drift[0] * t * p['z'] + par[0] * p['z']) % W
        y = (p['y'] + drift[1] * t * p['z'] + 6 * math.sin(t * 0.6 + p['ph']) + par[1] * p['z']) % H
        fl = 0.7 + 0.3 * math.sin(t * 1.7 + p['ph'])
        cv.drawCircle(x, y, p['r'] * (0.6 + p['z']), paint((255, 236, 205), p['a'] * a * fl, blur=0.8 + p['r'] * (1.6 - p['z'])))

# grain & vignette
GRAIN = []
for i in range(10):
    g = rng.normal(0, 1, (H // 2, W // 2)).astype(np.float32)
    g = cv2.GaussianBlur(g, (0, 0), 0.6)
    GRAIN.append(cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR))
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = 1 - 0.38 * np.clip(((xx / W - 0.5) ** 2 * 1.1 + (yy / H - 0.5) ** 2 * 1.5) * 2.2, 0, 1) ** 1.6
VIG = VIG[..., None]

def over(base, L):
    a = L[..., 3:4]
    return L[..., :3] * a + base * (1 - a)

# ---------------- captions ----------------
WO = json.load(open('words_out.json'))
def words_between(a, b):
    return [w for w in WO if a - 0.02 <= w['s'] < b]

CAPTION_CHUNKS = [
    # (start, end, [(word, emphasis)])
    (9.48, 10.15, 'significa que'),
    (17.45, 18.45, 'que você quer ajudar|as pessoas'),
    (18.45, 19.66, 'a ter *melhores *resultados,'),
    (19.66, 20.20, '*melhor *desempenho,'),
    (23.62, 24.27, 'No fim das contas,'),
    (24.27, 24.90, 'o que você quer fazer'),
    (24.90, 25.62, 'é *ajudar as pessoas'),
    (25.62, 25.98, 'a terem uma melhor'),
]
def caption_words(spec, a, b):
    toks = spec.replace('|', ' ').split()
    ws = [w for w in WO if a - 0.05 <= w['s'] < b + 0.05]
    out = []
    j = 0
    for tk in toks:
        emph = tk.startswith('*'); tk = tk.lstrip('*')
        t0 = a
        for k in range(j, len(ws)):
            if ws[k]['w'].lower().strip('.,') == tk.lower().strip('.,'):
                t0 = ws[k]['s']; j = k + 1; break
        out.append((tk, emph, t0))
    return out
CAPS = [(a, b, caption_words(s, a, b)) for a, b, s in CAPTION_CHUNKS]

def draw_captions(cv, t, cx=960, y=930, size=50):
    for a, b, ws in CAPS:
        if not (a <= t < b): continue
        fs = font('sans_sb', size); fe = font('serif_i', size * 1.28)
        gap = size * 0.28
        widths = [(fe if e else fs).measureText(w) for w, e, _ in ws]
        total = sum(widths) + gap * (len(ws) - 1)
        x = cx - total / 2
        out_a = 1 - eo_cubic(prog(t, b - 0.06, b))
        for (w, e, t0), wd in zip(ws, widths):
            q = eo_expo(prog(t, t0 - 0.05, t0 + 0.16))
            f = fe if e else fs
            if q > 0:
                c = GOLD if e else BONE
                # soft shadow for legibility
                cv.drawString(w, x, y + (1 - q) * 14 + 3, f, paint((0, 0, 0), 0.55 * q * out_a, blur=7))
                cv.drawString(w, x, y + (1 - q) * 14, f, paint(c, q * out_a))
            x += wd + gap

# ---------------- icons ----------------
def icon_person(cv, x, y, s, c, a, stroke=2.4):
    cv.drawCircle(x, y - s * 0.32, s * 0.2, paint(c, a, stroke=stroke))
    p = skia.Path(); p.addArc(skia.Rect(x - s * 0.36, y + s * 0.02, x + s * 0.36, y + s * 0.72), 180, 180)
    cv.drawPath(p, paint(c, a, stroke=stroke))

def icon_brief(cv, x, y, s, c, a, p=1.0):
    pa = skia.Path()
    pa.addRoundRect(skia.Rect(x - s * .5, y - s * .28, x + s * .5, y + s * .38), s * .08, s * .08)
    cv.drawPath(trim_path(pa, 0, p), paint(c, a, stroke=2.6))
    hb = skia.Path(); hb.moveTo(x - s * .16, y - s * .28); hb.lineTo(x - s * .16, y - s * .42); hb.lineTo(x + s * .16, y - s * .42); hb.lineTo(x + s * .16, y - s * .28)
    cv.drawPath(trim_path(hb, 0, p), paint(c, a, stroke=2.6))
    line(cv, x - s * .5, y + s * .02, x + s * .5, y + s * .02, c, a * .8, 2.0, p)

def icon_pulse(cv, x, y, s, c, a, p=1.0, t=0.0):
    pa = skia.Path(); pts = [(-.55, 0), (-.25, 0), (-.15, -.1), (-.05, .32), (.06, -.45), (.16, .12), (.24, 0), (.55, 0)]
    pa.moveTo(x + pts[0][0] * s, y + pts[0][1] * s)
    for px, py in pts[1:]: pa.lineTo(x + px * s, y + py * s)
    cv.drawPath(trim_path(pa, 0, p), paint(c, a, stroke=2.8))
    if p >= 1:
        q = (t * 0.9) % 1.0
        seg = trim_path(pa, max(0, q - 0.18), q)
        cv.drawPath(seg, paint(GOLD, a, stroke=3.4, blur=0))
        cv.drawPath(seg, paint(GOLD, a * .6, stroke=7, blur=5))

def icon_rings(cv, x, y, s, c, a, p=1.0):
    for dx in (-s * .17, s * .17):
        pa = skia.Path(); pa.addCircle(x + dx, y, s * .3)
        cv.drawPath(trim_path(pa, 0, p), paint(c, a, stroke=2.6))

# ---------------- iso block ----------------
def iso_block(cv, cx, cy, w, d, h, top_c, a, label=None, lab_c=BONE, fsz=30, glow=0.0):
    # isometric: x axis to the right-down, z axis left-down
    ix, iy = math.cos(math.radians(30)), math.sin(math.radians(30))
    def P(x, z, yv): return (cx + (x - z) * ix, cy + (x + z) * iy - yv)
    A = P(-w/2, -d/2, h); B = P(w/2, -d/2, h); C = P(w/2, d/2, h); D = P(-w/2, d/2, h)
    B0 = P(w/2, -d/2, 0); C0 = P(w/2, d/2, 0); D0 = P(-w/2, d/2, 0)
    def poly(pts, c, al, st=0):
        pa = skia.Path(); pa.moveTo(*pts[0])
        for q in pts[1:]: pa.lineTo(*q)
        pa.close(); cv.drawPath(pa, paint(c, al, stroke=st))
    if glow > 0:
        poly([A, B, B0, C0, D0, D], GOLD, 0.35 * glow * a, 0)
        cv.drawPath(skia.Path(), paint(GOLD, 0))
    shade = lambda c, k: tuple(int(v * k) for v in c)
    poly([D, C, C0, D0], shade(top_c, 0.42), a)       # front-left face
    poly([C, B, B0, C0], shade(top_c, 0.62), a)       # front-right face
    poly([A, B, C, D], top_c, a)                      # top
    for e in ([A, B, C, D, A],):
        pa = skia.Path(); pa.moveTo(*e[0]); [pa.lineTo(*q) for q in e[1:]]
        cv.drawPath(pa, paint((255, 255, 255), 0.22 * a, stroke=1.2))
    if label:
        f = font('sans_sb', fsz)
        # label on front-left face (skewed)
        cv.save()
        m = skia.Matrix()
        m.setAll(ix, -0 , 0, iy, 1, 0, 0, 0, 1)
        lx, ly = P(-w/2, d/2, h*0.5)
        cv.translate(lx, ly)
        cv.concat(skia.Matrix.MakeAll(ix, 0, 0, -iy, 1, 0, 0, 0, 1))
        cv.drawString(label, w * 0.10, f.getSize() * 0.35, f, paint(lab_c, a))
        cv.restore()

# ============================================================
#                        SCENES
