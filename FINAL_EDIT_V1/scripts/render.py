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

_gcache = {}
def graded(idx):
    if idx in _gcache: return _gcache[idx]
    fr = np.asarray(F[idx])
    out = np.empty_like(fr)
    for c in range(3): out[..., c] = cv2.LUT(fr[..., c], LUT[c])
    # saturation 0.9, protect skin by mild hue-independent desat
    f = out.astype(np.float32)
    l = f @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    f = l[..., None] + (f - l[..., None]) * 0.88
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
    pm = skia.PathMeasure(path, False)
    L = pm.getLength(); d = skia.Path()
    pm.getSegment(L * p0, L * p1, d, True)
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
# ============================================================
# Key times (output timeline)
T_TITLE = 1.87; T_ABOUT = 3.17; T_NAME = 6.74; T_HERE = 8.54; T_CUR = 10.15
T_UI = 11.34; T_TELL = 14.48; T_NET = 15.68; T_RES = 17.42; T_PIL = 20.25
T_FIN = 23.62; T_END = 26.86

def frame(t, L_behind, L_fg):
    L_behind.clear(); L_fg.clear()
    cb, cf = L_behind.c, L_fg.c
    base = None; matte = None
    post_vig = 1.0
    zoom_post = None

    # ---------------- HOOK ----------------
    if t < T_TITLE:
        sc = lerp(1.30, 1.38, eio_cubic(prog(t, 0, T_TITLE)))
        sc += 0.10 * ei_expo(prog(t, T_TITLE - 0.16, T_TITLE))  # accelerate into cut
        base, matte = speaker(t, sc, (0.49, 0.30), (960, 395), matte=True)
        # behind subject: giant serif
        p = prog(t, 1.38, 1.80)
        if p > 0:
            f = font('serif_i', 330)
            a = eo_cubic(p)
            s = lerp(1.12, 1.0, eo_expo(p))
            cb.save(); cb.translate(960, 700); cb.scale(s, s)
            draw_text(cb, 'em comum', 0, 0, f, BONE, 0.95 * a, align='c', blur=(1 - eo_expo(p)) * 10)
            cb.restore()
        # small kicker above, word by word
        kick = [('ISSO', 0.05), ('ME', 0.27), ('DIZ', 0.43), ('QUE', 0.57), ('TEMOS', 0.79), ('ALGO', 1.21)]
        f = font('mono', 24)
        x = 150
        for wd, t0 in kick:
            q = eo_expo(prog(t, t0 - 0.03, t0 + 0.12))
            draw_text(cb, wd, x, 452 + (1 - q) * 10, f, GOLD if wd == 'ALGO' else BONE, q * 0.9, track=6)
            x += text_w(wd + ' ', f, 6) + 6
        # fade from black
        fb = 1 - eo_cubic(prog(t, 0, 0.22))
        if fb > 0: rrect(cf, -10, -10, W + 20, H + 20, 0, (0, 0, 0), fb)

    # ---------------- TITLE ----------------
    elif t < T_ABOUT:
        lt = t - T_TITLE
        base = ink((0.5, 0.5), 0.16)
        particles(cf, t, 0.9)
        zs = lerp(1.07, 1.0, eo_quint(prog(lt, 0, 1.2)))
        out_p = ei_expo(prog(t, T_ABOUT - 0.22, T_ABOUT))
        cf.save(); cf.translate(960, 540); cf.scale(zs * (1 + out_p * 1.6), zs * (1 + out_p * 1.6)); cf.translate(-960, -540)
        al = 1 - out_p
        f = font('serif', 250)
        # "Masterclass" reveal
        reveal_text(cf, 'Masterclass', 960, 610, f, BONE, prog(lt, 0.02, 0.75), a=al, align='c', stagger=0.05)
        # hairlines from center
        lp = eo_expo(prog(lt, 0.10, 0.9))
        line(cf, 560, 690, 1360, 690, MUTE, 0.6 * al, 1.2, lp, from_center=True)
        line(cf, 760, 372, 1160, 372, MUTE, 0.4 * al, 1.2, lp, from_center=True)
        # labels
        q = eo_expo(prog(lt, 0.35, 0.8))
        draw_text(cf, 'EP. 01', 560, 352, font('mono', 22), GOLD, q * al, track=5)
        draw_text(cf, 'MASTERCLASS DE COACHING', 1360, 352, font('mono', 22), MUTE, q * al, track=5, align='r')
        draw_text(cf, 'Como construir uma prática de sucesso', 960, 750, font('sans_l', 34), BONE, eo_expo(prog(lt, 0.5, 1.0)) * 0.85 * al, track=1, align='c')
        # light streak across on "Masterclass" (2.49)
        sp = prog(t, 2.45, 2.95)
        if 0 < sp < 1:
            x = lerp(300, 1650, eio_cubic(sp))
            cf.save(); cf.clipRect(skia.Rect(500, 380, 1420, 650))
            pp = skia.Paint(AntiAlias=True)
            pp.setShader(skia.GradientShader.MakeLinear([skia.Point(x - 120, 0), skia.Point(x + 120, 0)],
                         [ci((255, 230, 190), 0), ci((255, 230, 190), 0.22), ci((255, 230, 190), 0)], [0, 0.5, 1]))
            pp.setBlendMode(skia.BlendMode.kPlus)
            cf.drawRect(skia.Rect(x - 120, 380, x + 120, 650), pp); cf.restore()
        cf.restore()
        # speaker revealed behind the zoom-through
        if out_p > 0:
            sp_img, _ = speaker(t, 1.26, (0.5, 0.42), (700, 470), blur=(1 - out_p) * 30)
            base = base * (1 - out_p) + sp_img * out_p

    # ---------------- ABOUT (speaker left, iso stack right) ----------------
    elif t < T_NAME:
        lt = t - T_ABOUT
        sc = lerp(1.26, 1.14, eo_quint(prog(lt, 0, 0.9)))
        base, _ = speaker(t, sc, (0.5, 0.42), (lerp(700, 640, eo_quint(prog(lt, 0, 0.9))), 470))
        # right-side darkening for legibility
        grad = np.clip((np.arange(W, dtype=np.float32) - 980) / 600, 0, 1) ** 1.3 * 0.62
        base = base * (1 - grad[None, :, None])
        par = (lt * -6, 0)
        # caption under speaker for the first half
        draw_captions_spec(cf, t, [(3.20, 4.56, 'Esta Masterclass é|sobre como')], cx=640, y=960)
        # heading
        q = eo_expo(prog(t, 4.50, 4.85))
        draw_text(cf, 'COMO CONSTRUIR', 1430 + par[0], 238, font('mono', 24), GOLD, q, track=7, align='c')
        line(cf, 1280 + par[0], 262, 1580 + par[0], 262, MUTE, 0.5 * q, 1.2, q, from_center=True)
        # blocks drop in: words -> blocks
        blocks = [(5.05, 'uma prática', (58, 56, 54)), (5.79, 'de coaching', (72, 69, 65)), (6.32, 'de sucesso', GOLD)]
        bw, bd, bh = 270, 270, 80
        cx0, cy0 = 1390 + par[0] * 1.4, 740
        # floor shadow
        cf.drawOval(skia.Rect(cx0 - 280, cy0 + 100, cx0 + 280, cy0 + 200), paint((0, 0, 0), 0.5 * eo_expo(prog(t, 4.9, 5.2)), blur=30))
        for i, (t0, lab, c) in enumerate(blocks):
            p = prog(t, t0 - 0.12, t0 + 0.30)
            if p <= 0: continue
            drop = (1 - eo_back(p, 1.6)) * -260
            a = eo_cubic(cl(p * 3))
            y = cy0 - i * (bh + 6) + drop
            glow = (1 - prog(t, t0 + 0.1, t0 + 0.7)) * (1 if i == 2 else 0.4)
            iso_block(cf, cx0, y, bw, bd, bh, c, a, None, glow=glow)
            # flat label with leader line
            lq = eo_expo(prog(t, t0 + 0.05, t0 + 0.4))
            ly = y - bh * 0.5 + 10
            line(cf, cx0 + bw * 0.866 + 14, ly, cx0 + bw * 0.866 + 64, ly, GOLD if i == 2 else MUTE, 0.8 * lq, 1.2, lq)
            draw_text(cf, lab.upper(), cx0 + bw * 0.866 + 76, ly + 8, font('mono', 20), GOLD if i == 2 else BONE, lq, track=4)

    # ---------------- NAME (lower third) ----------------
    elif t < T_HERE:
        lt = t - T_NAME
        base, _ = speaker(t, lerp(1.17, 1.21, prog(lt, 0, 1.8)), (0.49, 0.36), (1000, 470))
        a_in = prog(t, 6.92, 7.40); a_out = ei_expo(prog(t, 8.30, 8.52))
        x0, y0 = 160, 820
        # scrim
        sg = np.clip((np.arange(H, dtype=np.float32) - 600) / 480, 0, 1) ** 1.5 * 0.55 * (1 - a_out) * eo_cubic(cl(a_in * 2))
        base = base * (1 - sg[:, None, None])
        lp = eo_expo(prog(t, 6.90, 7.50))
        cf.save(); cf.translate(-a_out * 60, 0)
        line(cf, x0, y0 + 26, x0 + 520, y0 + 26, GOLD, (1 - a_out), 2.0, lp)
        cf.save(); cf.clipRect(skia.Rect(x0 - 10, y0 - 140, x0 + 900, y0 + 22))
        q = eo_expo(prog(t, 7.02, 7.55))
        draw_text(cf, 'Eric Edmonds', x0, y0 + (1 - q) * 120, font('serif', 112), BONE, 1 - a_out)
        cf.restore()
        cf.save(); cf.clipRect(skia.Rect(x0 - 10, y0 + 30, x0 + 900, y0 + 100))
        q2 = eo_expo(prog(t, 7.78, 8.15))
        draw_text(cf, 'SEU ANFITRIÃO  ·  MASTERCLASS', x0, y0 + 78 - (1 - q2) * 50, font('mono', 24), MUTE, 1 - a_out, track=5)
        cf.restore()
        cf.drawCircle(x0 + 532, y0 + 26, 5 * lp, paint(GOLD, 1 - a_out))
        cf.restore()

    # ---------------- HERE / NOW (text behind) ----------------
    elif t < T_CUR:
        lt = t - T_HERE
        sc = lerp(1.0, 1.05, eio_cubic(prog(lt, 0, 1.6)))
        base, matte = speaker(t, sc, (0.5, 0.5), (960, 540), matte=True)
        base = base * 0.92
        fa = font('serif_i', 300)
        for wd, t0, x, y in (('aqui.', 8.98, 470, 560), ('agora.', 9.18, 1450, 560)):
            p = prog(t, t0 - 0.06, t0 + 0.35)
            if p > 0:
                cb.save(); s = lerp(1.15, 1, eo_expo(p)); cb.translate(x, y); cb.scale(s, s)
                draw_text(cb, wd, 0, 0, fa, BONE, eo_cubic(p), align='c', blur=(1 - eo_expo(p)) * 14)
                cb.restore()
        # live chip top-left
        q = eo_expo(prog(t, 9.10, 9.40))
        if q > 0:
            rrect(cf, 120, 110 - (1 - q) * 20, 300, 56, 28, (18, 18, 18), 0.78 * q)
            rrect(cf, 120, 110 - (1 - q) * 20, 300, 56, 28, (90, 88, 84), 0.6 * q, stroke=1.2)
            pul = 0.5 + 0.5 * math.sin(t * 9)
            cf.drawCircle(152, 138 - (1 - q) * 20, 7, paint((233, 84, 64), q))
            cf.drawCircle(152, 138 - (1 - q) * 20, 7 + 8 * pul, paint((233, 84, 64), q * 0.25 * (1 - pul)))
            secs = 9 + int((t - 9.1) * 1)  # live-ish timecode
            draw_text(cf, 'AGORA  00:%02d:%02d' % (int(t), int(t * 29.97) % 30), 176, 147 - (1 - q) * 20, font('mono', 22), BONE, q, track=2)
        draw_captions(cf, t, y=965)
        # wipe-out hairline into next scene
        wp = prog(t, T_CUR - 0.20, T_CUR)
        if wp > 0:
            x = lerp(-20, W + 20, eio_cubic(wp))
            ink_img = ink((0.5, 0.42), 0.12)
            mask = (np.arange(W) < x).astype(np.float32)[None, :, None]
            base = base * (1 - mask) + ink_img * mask
            if matte is not None: matte = matte * (1 - mask[..., 0])
            line(cf, x, 0, x, H, GOLD, 0.9, 2.0)

    # ---------------- CURIOUS / INTRIGUED ----------------
    elif t < T_UI:
        lt = t - T_CUR
        base = ink((0.5, 0.42), 0.12)
        particles(cf, t, 0.7)
        out_p = eio_cubic(prog(t, T_UI - 0.28, T_UI + 0.02))
        cf.save(); cf.translate(0, -out_p * 260)
        al = 1 - out_p
        p1 = prog(t, 10.14, 10.60)
        up = eo_expo(prog(t, 10.70, 11.05))
        f = font('serif_i', 210)
        reveal_text(cf, 'curioso', 960, 560 - up * 130, f, BONE, p1, a=al * (1 - 0.6 * up), align='c', stagger=0.06)
        q = eo_expo(prog(t, 10.62, 10.80))
        draw_text(cf, '— OU —', 960, 600 - up * 40, font('mono', 26), GOLD, q * al * (1 - up * 0.2), track=8, align='c')
        reveal_text(cf, 'intrigado', 960, 760, f, GOLD, prog(t, 10.78, 11.20), a=al, align='c', stagger=0.05)
        # small UI marks
        draw_text(cf, '01 / ESTADO DE ESPÍRITO', 120, 120, font('mono', 20), MUTE, eo_expo(prog(lt, 0.1, 0.5)) * al, track=4)
        draw_text(cf, '?', 1800, 120, font('mono', 20), GOLD, eo_expo(prog(lt, 0.1, 0.5)) * al, align='r')
        cf.restore()
        # cards plate crossfades in
        if out_p > 0:
            bl, _ = speaker(t, 1.1, (0.5, 0.5), (960, 540), blur=34)
            base = base * (1 - out_p) + (bl * 0.42) * out_p

    # ---------------- UI CARDS: expand vs start ----------------
    elif t < T_TELL:
        lt = t - T_UI
        rack = eo_cubic(prog(t, T_TELL - 0.25, T_TELL))
        bl, _ = speaker(t, 1.1, (0.5, 0.5), (960, 540), blur=34 * (1 - rack))
        base = bl * lerp(0.42, 1.0, rack)
        al = 1 - rack
        cam = lt * 10  # slow lateral dolly; cards parallax
        particles(cf, t, 0.6 * al, par=(-cam * 2, 0))
        # header
        q = eo_expo(prog(t, 11.36, 11.8))
        draw_text(cf, 'SUA PRÁTICA DE COACHING', 960 - cam * 0.5, 170, font('mono', 24), MUTE, q * al, track=7, align='c')
        hiA = inout(t, 11.86, 13.62, 0.25, 0.3, eo_cubic, eo_cubic)
        hiB = eo_cubic(prog(t, 13.80, 14.10))
        for k, (x, t0, title, sub) in enumerate(((330, 11.62, 'Expandir', 'PRÁTICA EXISTENTE'), (1010, 13.55, 'Começar', 'DO ZERO'))):
            p = prog(t, t0, t0 + 0.55)
            if p <= 0: continue
            e = eo_expo(p)
            depth = 1.0 if k == 0 else 1.25
            cx = x - cam * depth
            cy = 300 + (1 - e) * 120
            hl = hiA if k == 0 else hiB
            dim = 1 - 0.45 * (hiB if k == 0 else 0)
            a = e * al * dim
            sc = 1 + 0.03 * hl
            cf.save(); cf.translate(cx + 290, cy + 230); cf.scale(sc, sc); cf.translate(-(cx + 290), -(cy + 230))
            glass_card(cf, cx, cy, 580, 470, a, hl)
            draw_text(cf, sub, cx + 44, cy + 66, font('mono', 20), GOLD if hl > 0.5 else MUTE, a, track=4)
            draw_text(cf, title, cx + 40, cy + 160, font('serif', 104), BONE, a)
            if k == 0:
                # growth chart
                gx, gy, gw, gh = cx + 44, cy + 220, 492, 200
                for i in range(5):
                    line(cf, gx, gy + gh * i / 4, gx + gw, gy + gh * i / 4, (255, 255, 255), 0.06 * a, 1)
                pts = [(0, .82), (.14, .76), (.28, .70), (.42, .72), (.56, .52), (.70, .44), (.84, .26), (1, .08)]
                pa = skia.Path(); pa.moveTo(gx, gy + gh * pts[0][1])
                for px, py in pts[1:]: pa.lineTo(gx + gw * px, gy + gh * py)
                cp = eio_cubic(prog(t, 11.86, 12.9))
                seg = trim_path(pa, 0, max(0.001, cp))
                # area fill
                if cp > 0.02:
                    fill = skia.Path(seg); last = pa.getPoint(0)
                    pm = skia.PathMeasure(pa, False); pos, _tan = pm.getPosTan(pm.getLength() * cp)
                    fill.lineTo(pos.x(), gy + gh); fill.lineTo(gx, gy + gh); fill.close()
                    pp = skia.Paint(AntiAlias=True)
                    pp.setShader(skia.GradientShader.MakeLinear([skia.Point(0, gy), skia.Point(0, gy + gh)], [ci(GOLD, 0.28 * a), ci(GOLD, 0)]))
                    cf.drawPath(fill, pp)
                    cf.drawPath(seg, paint(GOLD, a, stroke=3.2))
                    cf.drawCircle(pos.x(), pos.y(), 7, paint(GOLD, a))
                    cf.drawCircle(pos.x(), pos.y(), 16, paint(GOLD, 0.25 * a, blur=6))
            else:
                # 0 -> 1 progress ring
                rcx, rcy, R = cx + 290, cy + 330, 92
                cf.drawCircle(rcx, rcy, R, paint((255, 255, 255), 0.08 * a, stroke=10))
                rp = eio_cubic(prog(t, 13.85, 14.45))
                if rp > 0:
                    arc = skia.Path(); arc.addArc(skia.Rect(rcx - R, rcy - R, rcx + R, rcy + R), -90, 359.9 * rp)
                    cf.drawPath(arc, paint(GOLD, a, stroke=10))
                n = '0 → 1' if rp < 0.98 else '1'
                draw_text(cf, '0 → 1', rcx, rcy + 18, font('mono', 44), BONE, a, align='c')
            cf.restore()

    # ---------------- TELLS ME (tight punch) ----------------
    elif t < T_NET:
        lt = t - T_TELL
        sc = lerp(1.40, 1.46, prog(lt, 0, 1.2))
        base, _ = speaker(t, sc, (0.49, 0.30), (960, 400))
        post_vig = 0.75
        # rack focus in
        rk = 1 - eo_cubic(prog(lt, 0, 0.22))
        if rk > 0.01:
            b2, _ = speaker(t, sc, (0.49, 0.30), (960, 400), blur=30 * rk)
            base = b2
        f = font('sans_sb', 64); fe = font('serif_i', 96)
        ws = [('E', 14.49, 0), ('isso', 14.81, 0), ('me', 15.01, 0), ('diz', 15.19, 0), ('algo.', 15.41, 1)]
        widths = [(fe if e else f).measureText(w) for w, _, e in ws]
        tot = sum(widths) + 20 * (len(ws) - 1); x = 960 - tot / 2
        for (w, t0, e), wd in zip(ws, widths):
            q = eo_expo(prog(t, t0 - 0.04, t0 + 0.14))
            ff = fe if e else f
            cf.drawString(w, x, 930 + (1 - q) * 18 + 3, ff, paint((0, 0, 0), 0.6 * q, blur=8))
            cf.drawString(w, x, 930 + (1 - q) * 18, ff, paint(GOLD if e else BONE, q))
            x += wd + 20

    # ---------------- NETWORK: help people ----------------
    elif t < T_RES:
        lt = t - T_NET
        base = ink((0.5, 0.5), 0.14)
        push = eio_quint(prog(t, T_RES - 0.24, T_RES))
        cf.save(); cf.translate(-push * W, 0)
        zs = lerp(1.0, 1.06, prog(lt, 0, 1.7))
        cf.translate(960, 560); cf.scale(zs, zs); cf.translate(-960, -560)
        particles(cf, t, 0.6)
        cx, cy = 960, 590
        q = eo_expo(prog(lt, 0.0, 0.3))
        draw_text(cf, 'O QUE TEMOS EM COMUM', 960, 150, font('mono', 24), GOLD, q, track=7, align='c')
        hp = prog(t, 16.42, 16.95)
        reveal_text(cf, 'ajudar pessoas.', 960, 290, font('serif', 128), BONE, hp, align='c', stagger=0.035)
        # rings
        ring1 = [(i / 6) * 2 * math.pi - math.pi / 2 for i in range(6)]
        ring2 = [((i + 0.5) / 10) * 2 * math.pi - math.pi / 2 for i in range(10)]
        for R, angs, t0, sz in ((210, ring1, 16.45, 50), (360, ring2, 16.95, 40)):
            for j, an in enumerate(angs):
                p = prog(t, t0 + j * 0.035, t0 + j * 0.035 + 0.4)
                if p <= 0: continue
                e = eo_expo(p)
                x = cx + math.cos(an) * R * lerp(0.6, 1, e); y = cy + math.sin(an) * R * 0.62 * lerp(0.6, 1, e)
                line(cf, cx, cy, x, y, GOLD if R < 300 else MUTE, 0.35 * e, 1.4, e)
                cf.drawCircle(x, y, sz * 0.72, paint((24, 23, 22), 0.95 * e))
                cf.drawCircle(x, y, sz * 0.72, paint((110, 106, 100), 0.6 * e, stroke=1.4))
                icon_person(cf, x, y + 3, sz * 0.8, BONE, e, 2.0)
        # pulse rings from center
        for k in range(3):
            pr = ((t - 16.45) * 0.8 - k * 0.33)
            if 0 < pr < 1:
                cf.drawCircle(cx, cy, 60 + pr * 380, paint(GOLD, 0.25 * (1 - pr), stroke=1.5))
        # center node 'você'
        cq = eo_back(prog(lt, 0.05, 0.45), 1.8)
        cf.drawCircle(cx, cy, 74 * cq, paint(GOLD, 0.25, blur=22))
        cf.drawCircle(cx, cy, 64 * cq, paint(GOLD, 1))
        draw_text(cf, 'você', cx, cy + 14, font('serif_i', 52 * max(cq, 0.01)), INK, cl(cq), align='c')
        cf.restore()
        if push > 0:
            sp_img, _ = speaker(t, 1.12, (0.5, 0.45), (1240 + W * (1 - push), 500))
            m = (np.arange(W) > (W * (1 - push))).astype(np.float32)[None, :, None]
            base = base * (1 - m) + sp_img * m

    # ---------------- RESULTS (speaker right, graph left) ----------------
    elif t < T_PIL:
        lt = t - T_RES
        base, _ = speaker(t, lerp(1.12, 1.16, prog(lt, 0, 2.8)), (0.5, 0.45), (1240, 500))
        grad = np.clip((940 - np.arange(W, dtype=np.float32)) / 700, 0, 1) ** 1.2 * 0.7
        base = base * (1 - grad[None, :, None])
        out_r = eo_cubic(prog(t, T_PIL - 0.25, T_PIL))
        if out_r > 0:
            b2, _ = speaker(t, 1.16, (0.5, 0.45), (1240, 500), blur=34 * out_r)
            b2 = b2 * (1 - grad[None, :, None])
            base = b2 * lerp(1, 0.42, out_r)
        al = 1 - out_r
        gx, gy, gw, gh = 140, 330, 640, 420
        q = eo_expo(prog(lt, 0.05, 0.4))
        draw_text(cf, 'RESULTADOS', gx, gy - 60, font('mono', 22), MUTE, q * al, track=6)
        for i in range(6):
            line(cf, gx, gy + gh * i / 5, gx + gw, gy + gh * i / 5, (255, 255, 255), 0.07 * q * al, 1, q)
        for i in range(7):
            line(cf, gx + gw * i / 6, gy + gh + 8, gx + gw * i / 6, gy + gh + 16, (255, 255, 255), 0.25 * q * al, 1)
        # baseline series (grey) and improved series (gold)
        base_pts = [(0, .78), (.17, .74), (.33, .76), (.5, .70), (.67, .71), (.83, .66), (1, .64)]
        up_pts = [(0, .78), (.17, .70), (.33, .62), (.5, .50), (.67, .38), (.83, .24), (1, .10)]
        def mk(pts):
            pa = skia.Path(); pa.moveTo(gx + gw * pts[0][0], gy + gh * pts[0][1])
            for i in range(1, len(pts)):
                x0, y0 = gx + gw * pts[i-1][0], gy + gh * pts[i-1][1]; x1, y1 = gx + gw * pts[i][0], gy + gh * pts[i][1]
                pa.cubicTo((x0 + x1) / 2, y0, (x0 + x1) / 2, y1, x1, y1)
            return pa
        p1 = eio_cubic(prog(t, 17.55, 18.6))
        if p1 > 0: cf.drawPath(trim_path(mk(base_pts), 0, p1), paint(MUTE, 0.7 * al, stroke=2.4))
        p2 = eio_cubic(prog(t, 18.55, 19.35))
        if p2 > 0:
            up = mk(up_pts)
            seg = trim_path(up, 0, p2)
            pm = skia.PathMeasure(up, False); pos, _ = pm.getPosTan(pm.getLength() * p2)
            fill = skia.Path(seg); fill.lineTo(pos.x(), gy + gh); fill.lineTo(gx, gy + gh); fill.close()
            pp = skia.Paint(AntiAlias=True)
            pp.setShader(skia.GradientShader.MakeLinear([skia.Point(0, gy), skia.Point(0, gy + gh)], [ci(GOLD, 0.30 * al), ci(GOLD, 0)]))
            cf.drawPath(fill, pp)
            cf.drawPath(seg, paint(GOLD, 0.5 * al, stroke=9, blur=6))
            cf.drawPath(seg, paint(GOLD, al, stroke=3.4))
            cf.drawCircle(pos.x(), pos.y(), 8, paint(BONE, al))
        # labels on the dot
        lq = eo_expo(prog(t, 19.08, 19.4))
        if lq > 0:
            px, py = gx + gw, gy + gh * .10
            rrect(cf, px - 250, py - 96 - (1 - lq) * 14, 250, 62, 31, (22, 22, 22), 0.9 * lq * al)
            rrect(cf, px - 250, py - 96 - (1 - lq) * 14, 250, 62, 31, GOLD, 0.7 * lq * al, stroke=1.4)
            draw_text(cf, 'resultados', px - 125, py - 54 - (1 - lq) * 14, font('serif_i', 40), BONE, lq * al, align='c')
        dq = eo_expo(prog(t, 19.75, 20.05))
        if dq > 0:
            px, py = gx + gw * .67, gy + gh * .38
            rrect(cf, px - 300, py + 30 + (1 - dq) * 14, 270, 62, 31, (22, 22, 22), 0.9 * dq * al)
            rrect(cf, px - 300, py + 30 + (1 - dq) * 14, 270, 62, 31, (120, 116, 110), 0.7 * dq * al, stroke=1.4)
            draw_text(cf, 'desempenho', px - 165, py + 72 + (1 - dq) * 14, font('serif_i', 40), BONE, dq * al, align='c')
        draw_captions(cf, t, cx=1240, y=975, size=46)

    # ---------------- PILLARS ----------------
    elif t < T_FIN:
        lt = t - T_PIL
        bl, _ = speaker(t, 1.16, (0.5, 0.45), (1240, 500), blur=34)
        grad = np.clip((940 - np.arange(W, dtype=np.float32)) / 700, 0, 1) ** 1.2 * 0.7
        base = bl * (1 - grad[None, :, None]) * 0.42
        cam = lt * 8
        particles(cf, t, 0.6, par=(-cam * 2, 0))
        q = eo_expo(prog(lt, 0.0, 0.4))
        draw_text(cf, 'TALVEZ EM SEUS…', 960 - cam * .4, 190, font('mono', 24), MUTE, q, track=7, align='c')
        cards = [(20.30, 20.68, 'negócios', 'brief', None), (20.40, 21.70, 'saúde', 'pulse', 'condicionamento físico'),
                 (20.50, 23.18, 'relacionamentos', 'rings', None)]
        cw, ch, gap = 500, 560, 40
        x0 = 960 - (3 * cw + 2 * gap) / 2
        act_idx = 0 if t < 21.62 else (1 if t < 23.10 else 2)
        for i, (t0, ta, lab, ic, sub) in enumerate(cards):
            p = prog(t, t0, t0 + 0.6)
            if p <= 0: continue
            e = eo_expo(p)
            on = eo_cubic(prog(t, ta - 0.08, ta + 0.25))
            act = on * (1 if i == act_idx else 0) + (0.0 if i == act_idx else 0)
            was = on * (0 if i == act_idx else 1)
            depth = 1 + i * 0.12
            cx = x0 + i * (cw + gap) - cam * depth
            cy = 290 + (1 - e) * 140 - act * 22
            a = e * (1 - 0.35 * was)
            glass_card(cf, cx, cy, cw, ch, a, act)
            draw_text(cf, '0%d' % (i + 1), cx + 40, cy + 64, font('mono', 22), GOLD if act > .5 else MUTE, a, track=3)
            ix, iy = cx + cw / 2, cy + 240
            cf.drawCircle(ix, iy, 92, paint(GOLD, 0.10 * a * (0.3 + act)))
            cf.drawCircle(ix, iy, 92, paint(GOLD if act > .5 else (110, 106, 100), (0.35 + 0.5 * act) * a, stroke=1.4))
            ip = eio_cubic(prog(t, t0 + 0.15, t0 + 0.8))
            icc = BONE
            if ic == 'brief': icon_brief(cf, ix, iy, 96, icc, a, ip)
            elif ic == 'pulse': icon_pulse(cf, ix, iy, 120, icc, a, ip, t if act > 0.5 else 0.0)
            else: icon_rings(cf, ix, iy, 120, icc, a, ip)
            f = font('serif', 74 if len(lab) < 12 else 62)
            draw_text(cf, lab, ix, cy + 440, f, BONE, a, align='c')
            if sub:
                sq = eo_expo(prog(t, 22.08, 22.4))
                draw_text(cf, sub.upper(), ix, cy + 495, font('mono', 18), GOLD, a * sq, track=3, align='c')

    # ---------------- FINALE ----------------
    elif t < T_END:
        lt = t - T_FIN
        sc = lerp(1.02, 1.16, eio_cubic(prog(lt, 0, T_END - T_FIN)))
        rf = eio_quint(prog(t, 25.55, 26.05))
        base, matte = speaker(t, sc, (0.49, 0.36), (lerp(960, 1290, rf), 470), matte=True)
        p = prog(t, 25.95, 26.50)
        if p > 0:
            f = font('serif', 240)
            s = lerp(1.08, 1.0, eo_expo(p))
            cb.save(); cb.translate(150, 520); cb.scale(s, s)
            draw_text(cb, 'qualidade', 0, 0, f, BONE, eo_cubic(p), blur=(1 - eo_expo(p)) * 10)
            cb.restore()
            p2 = prog(t, 26.33, 26.80)
            cb.save(); s2 = lerp(1.08, 1.0, eo_expo(p2)); cb.translate(150, 740); cb.scale(s2, s2)
            draw_text(cb, 'de vida.', 0, 0, font('serif_i', 240), GOLD, eo_cubic(p2), blur=(1 - eo_expo(p2)) * 10)
            cb.restore()
            cb.save()
            draw_text(cb, 'NO FIM DAS CONTAS', 156, 330, font('mono', 22), MUTE, eo_expo(p), track=7)
            cb.restore()
            # warm light leak
            lk = inout(t, 25.95, 26.86, 0.3, 0.6, eo_cubic, eo_cubic)
            pp = skia.Paint(AntiAlias=True)
            pp.setShader(skia.GradientShader.MakeRadial(skia.Point(1750, 60), 1100, [ci((255, 170, 90), 0.10 * lk), ci((255, 170, 90), 0)]))
            pp.setBlendMode(skia.BlendMode.kPlus)
            cf.drawRect(skia.Rect(0, 0, W, H), pp)
        draw_captions(cf, t, cx=lerp(960, 1290, rf), y=985)

    # ---------------- END CARD ----------------
    else:
        lt = t - T_END
        sp_img, _ = speaker(t, 1.22, (0.49, 0.36), (960, 470), blur=34 * eo_cubic(prog(lt, 0, 0.5)))
        dk = eo_cubic(prog(lt, 0, 0.5))
        base = sp_img * lerp(1, 0.28, dk)
        q = prog(lt, 0.15, 0.8)
        draw_text(cf, 'MASTERCLASS  ·  EP. 01', 960, 400, font('mono', 22), GOLD, eo_expo(q), track=7, align='c')
        reveal_text(cf, 'Como construir uma prática', 960, 520, font('serif', 96), BONE, prog(lt, 0.25, 0.9), align='c', stagger=0.015)
        reveal_text(cf, 'de coaching de sucesso.', 960, 625, font('serif_i', 96), BONE, prog(lt, 0.38, 1.05), align='c', stagger=0.015)
        line(cf, 860, 690, 1060, 690, GOLD, 0.9, 1.6, eo_expo(prog(lt, 0.6, 1.1)), from_center=True)
        draw_text(cf, 'com Eric Edmonds', 960, 745, font('sans_l', 30), MUTE, eo_expo(prog(lt, 0.75, 1.2)), align='c', track=1)
        particles(cf, t, 0.6)
        fo = ei_expo(prog(t, T_TOTAL - 0.55, T_TOTAL))
        if fo > 0: rrect(cf, -10, -10, W + 20, H + 20, 0, (0, 0, 0), fo)

    # --------------- composite ---------------
    img = base
    Lb = L_behind.get()
    if Lb[..., 3].max() > 0:
        if matte is not None:
            Lb[..., 3] *= (1 - matte)
        img = over(img, Lb)
    Lf = L_fg.get()
    img = over(img, Lf)
    # post: halation glow on highlights, vignette, grain
    hi = np.clip(img - 0.72, 0, 1)
    if hi.max() > 0.01:
        sm = cv2.resize(hi, (W // 8, H // 8), interpolation=cv2.INTER_AREA)
        sm = cv2.GaussianBlur(sm, (0, 0), 5)
        img = img + cv2.resize(sm, (W, H)) * np.array([0.32, 0.24, 0.17], np.float32)
    v = VIG if post_vig == 1.0 else 1 - (1 - VIG) * (1 / post_vig)
    img = img * v
    g = GRAIN[int(t * FPS) % len(GRAIN)]
    lum = img.mean(axis=2, keepdims=True)
    img = img + g[..., None] * 0.022 * (0.35 + 0.65 * np.clip(1 - np.abs(lum - 0.45) * 1.6, 0, 1))
    return np.clip(img * 255 + 0.5, 0, 255).astype(np.uint8)

def draw_captions_spec(cv, t, specs, cx, y, size=48):
    for a, b, s in specs:
        if a <= t < b:
            global CAPS
            saved = CAPS
            CAPS = [(a, b, caption_words(s, a, b))]
            draw_captions(cv, t, cx=cx, y=y, size=size)
            CAPS = saved

# ---------------- driver ----------------
if __name__ == '__main__':
    mode = sys.argv[1]
    Lb, Lf = Layer(), Layer()
    if mode == 'still':
        for ts in sys.argv[2:]:
            t = float(ts)
            img = frame(t, Lb, Lf)
            cv2.imwrite(os.environ.get('SD','stills')+'/%06.2f.jpg' % t, cv2.cvtColor(img, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 88])
    elif mode == 'seg':
        n0, n1, outp = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
        p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H),
                              '-r', '30000/1001', '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '10',
                              '-pix_fmt', 'yuv444p', outp], stdin=subprocess.PIPE)
        for n in range(n0, n1):
            img = frame(n / FPS, Lb, Lf)
            p.stdin.write(img.tobytes())
            if n % 30 == 0: print(outp, n, flush=True)
        p.stdin.close(); p.wait()
