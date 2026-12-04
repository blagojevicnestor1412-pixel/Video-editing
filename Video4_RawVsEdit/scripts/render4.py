import json, math, os, sys, subprocess
import numpy as np, cv2, skia
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)

W, H = 1080, 1920            # canvas
CW, CH = 1280, 720           # edited-card design resolution
FPS = 30000 / 1001
EDL = json.load(open('edl.json'))
T_END = EDL[-1]['out_out']
T_TOTAL = T_END + 0.75
NFR = int(round(T_TOTAL * FPS))
F = np.load('src_frames.npy', mmap_mode='r'); NSRC = F.shape[0]
CUTS = [16.95, 18.92, 21.19, 24.86, 35.57, 40.51, 44.48, 47.45, 55.62]

# ---------------- palette / fonts ----------------
WHITE = (250, 250, 248); YEL = (247, 184, 64); BLUE = (92, 190, 250); RED = (238, 62, 58); GREEN = (46, 178, 92)
NAVY0 = (30, 36, 70); NAVY1 = (7, 9, 22); ORANGE = (232, 96, 52)
FD = '/usr/share/fonts/opentype/inter/'
TF = {'black': FD + 'InterDisplay-Black.otf', 'xb': FD + 'InterDisplay-ExtraBold.otf', 'bold': FD + 'InterDisplay-Bold.otf',
      'sb': FD + 'InterDisplay-SemiBold.otf', 'med': FD + 'InterDisplay-Medium.otf'}
TF = {k: skia.Typeface.MakeFromFile(v) for k, v in TF.items()}
_fc = {}
def font(n, s):
    k = (n, round(s, 1))
    if k not in _fc:
        f = skia.Font(TF[n], s); f.setSubpixel(True); f.setEdging(skia.Font.Edging.kAntiAlias); _fc[k] = f
    return _fc[k]

def cl(x, a=0.0, b=1.0): return max(a, min(b, x))
def prog(t, a, b): return cl((t - a) / (b - a)) if b != a else float(t >= a)
def eo_expo(x): return 1 if x >= 1 else 1 - 2 ** (-10 * x)
def eo_cubic(x): return 1 - (1 - x) ** 3
def eio_cubic(x): return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2
def eo_back(x, s=1.7): x = x - 1; return 1 + (s + 1) * x ** 3 + s * x ** 2
def lerp(a, b, x): return a + (b - a) * x
def spring(x, k=9.0, z=0.45):
    if x <= 0: return 0.0
    return 1 - math.exp(-z * k * x) * math.cos(k * math.sqrt(1 - z * z) * x)
def ci(c, a=1.0): return skia.Color(int(c[0]), int(c[1]), int(c[2]), int(round(cl(a) * 255)))
def paint(c, a=1.0, blur=0.0, stroke=0.0):
    p = skia.Paint(AntiAlias=True); p.setColor(ci(c, a))
    if stroke > 0: p.setStyle(skia.Paint.kStroke_Style); p.setStrokeWidth(stroke); p.setStrokeCap(skia.Paint.kRound_Cap); p.setStrokeJoin(skia.Paint.kRound_Join)
    if blur > 0.25: p.setImageFilter(skia.ImageFilters.Blur(blur, blur))
    return p
def lin(x0, y0, x1, y1, cols, pos=None, a=1.0):
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(x0, y0), skia.Point(x1, y1)], [ci(c, a) for c in cols], pos))
    return p
def rad(x, y, r, cols, pos=None, a=1.0):
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeRadial(skia.Point(x, y), r, [ci(c, a) for c in cols], pos))
    return p
def tw(s, f, tr=0.0): return f.measureText(s) + tr * max(len(s) - 1, 0)
def text(cv, s, x, y, f, c, a=1.0, align='l', tr=0.0, blur=0.0, p=None):
    if a <= 0.003: return 0
    w = tw(s, f, tr); x = x - w / 2 if align == 'c' else (x - w if align == 'r' else x)
    p = p or paint(c, a, blur)
    if tr == 0: cv.drawString(s, x, y, f, p)
    else:
        for ch in s: cv.drawString(ch, x, y, f, p); x += f.measureText(ch) + tr
    return w
def rr(x, y, w, h, r): return skia.RRect.MakeRectXY(skia.Rect(x, y, x + w, y + h), r, r)
def trim_path(path, p1):
    pm = skia.PathMeasure(path, False); d = skia.Path(); L = pm.getLength(); pm.getSegment(0, L * p1, d, True); return d
def scl(cv, cx, cy, s): cv.translate(cx, cy); cv.scale(s, s); cv.translate(-cx, -cy)

class Layer:
    def __init__(self, w, h):
        self.a = np.zeros((h, w, 4), np.uint8); self.s = skia.Surface(self.a); self.c = self.s.getCanvas()
    def clear(self): self.c.clear(skia.ColorTRANSPARENT)
    def get(self): return self.a.astype(np.float32) / 255
def over(base, L):
    a = L[..., 3:4]; return L[..., :3] * a + base * (1 - a)

# ---------------- source access ----------------
def seg_at(t):
    for s in EDL:
        if s['out_in'] - 1e-6 <= t < s['out_out'] - 1e-6: return s
    return EDL[-1]
def src_time(t):
    s = seg_at(t); st = s['src_in'] + (min(t, T_END - 0.5 / FPS) - s['out_in'])
    for c in CUTS:
        if s['src_in'] < c < s['src_out']:
            if c > s['src_out'] - 0.25 and st >= c: st = c - 1.5 / FPS
            if c < s['src_in'] + 0.25 and st < c: st = c + 0.5 / FPS
    return st
def src_idx(t): return int(cl(round(src_time(t) * FPS), 0, NSRC - 1))
def cam_b(t): return sum(c <= src_time(t) for c in CUTS) % 2 == 1

def _curve(x, c, lift, gain):
    s = x * x * (3 - 2 * x); y = lerp(x, s, c); return lift + y * (gain - lift)
LUT = np.clip(_curve(np.linspace(0, 1, 256), 0.22, 0.01, 0.99) * 255, 0, 255).astype(np.uint8)
SHARP = np.array([[0, -0.25, 0], [-0.25, 2.0, -0.25], [0, -0.25, 0]], np.float32)
def edited_src(idx):  # original colours: gentle contrast + sharpen only
    return cv2.filter2D(cv2.LUT(np.asarray(F[idx]), LUT), -1, SHARP)

HEAD_A = (668, 150); HEAD_B = (600, 190)
def shot(t, scale, head_out, drift=1.0):
    img = edited_src(src_idx(t))
    hx, hy = HEAD_B if cam_b(t) else HEAD_A
    dx = (2.4 * math.sin(t * 0.9) + 1.2 * math.sin(t * 2.3 + 1)) * drift
    dy = (1.8 * math.sin(t * 0.7 + 2) + 1.0 * math.sin(t * 1.9)) * drift
    ox, oy = head_out[0] + dx, head_out[1] + dy
    ox = cl(ox, CW - scale * (1280 - hx), scale * hx); oy = cl(oy, CH - scale * (720 - hy), scale * hy)
    M = np.array([[scale, 0, ox - scale * hx], [0, scale, oy - scale * hy]], np.float32)
    return cv2.warpAffine(img, M, (CW, CH), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32) / 255

# ---------------- static assets ----------------
def make_navy():
    L = Layer(CW, CH); cv = L.c
    cv.drawRect(skia.Rect(0, 0, CW, CH), rad(CW * 0.55, CH * 0.38, CW * 0.75, [NAVY0, (16, 19, 42), NAVY1], [0, 0.5, 1]))
    cv.drawCircle(CW * 0.85, CH * 0.15, 260, paint((90, 60, 140), 0.18, blur=90))
    cv.drawCircle(CW * 0.12, CH * 0.9, 240, paint((40, 70, 140), 0.16, blur=90))
    return L.get()[..., :3]
NAVY = make_navy()
SIDE = np.clip((np.arange(CW, dtype=np.float32) - CW * 0.42) / (CW * 0.5), 0, 1)[None, :, None] ** 1.4  # right-side scrim
SIDE_L = SIDE[:, ::-1]

def make_backdrop():
    yy, xx = np.mgrid[0:H // 4, 0:W // 4].astype(np.float32); yy *= 4; xx *= 4
    c0 = np.array([122, 170, 166], np.float32) / 255; c1 = np.array([52, 98, 98], np.float32) / 255
    g = np.clip(yy / H * 0.6 + 0.2 * np.sin(xx / W * 2.5), 0, 1)[..., None]
    img = c0 * (1 - g) + c1 * g
    return cv2.resize(img, (W, H), interpolation=cv2.INTER_LINEAR)
BACK = make_backdrop()
def shafts(t):
    L = Layer(W // 4, H // 4); cv = L.c
    for i, (x0, wd, sp, a) in enumerate([(-60, 70, 6, 0.48), (120, 50, -4, 0.36), (260, 90, 5, 0.42)]):
        x = x0 + sp * t; pa = skia.Path(); pa.moveTo(x, -20); pa.lineTo(x + wd, -20); pa.lineTo(x + wd - 180, H // 4 + 20); pa.lineTo(x - 180, H // 4 + 20); pa.close()
        cv.drawPath(pa, paint((10, 40, 42), a, blur=26))
    a = L.get()
    return cv2.resize(a, (W, H), interpolation=cv2.INTER_LINEAR)
rng = np.random.default_rng(5)
GRAIN = [cv2.resize(cv2.GaussianBlur(rng.normal(0, 1, (CH // 2, CW // 2)).astype(np.float32), (0, 0), 0.7), (CW, CH))[..., None] for _ in range(6)]

# ---------------- typography block (reference style) ----------------
# lines: (text, style, t0) styles: 'k' kicker small, 'h' headline, 'y'/'b'/'r' accent headline (underlined), 'kk' small after
def block(cv, t, lines, x, y, align='l', size=1.0, out=None):
    oa = 1.0 if out is None else 1 - eo_cubic(prog(t, out - 0.12, out))
    yy = y
    for s, st, t0 in lines:
        big = st in ('h', 'y', 'b', 'r', 'Y')
        fs = (112 if st == 'Y' else 64) * size if big else 27 * size
        f = font('black' if big else 'xb', fs)
        lh = fs * (0.98 if big else 1.25)
        yy += lh * (0.85 if big else 0.95)
        q = eo_expo(prog(t, t0 - 0.04, t0 + 0.30))
        if q > 0.002:
            c = {'h': WHITE, 'k': WHITE, 'y': YEL, 'Y': YEL, 'b': BLUE, 'r': RED}[st]
            tr = -1.6 * size if big else 0.3
            w = tw(s, f, tr)
            x0 = x - w if align == 'r' else x
            cv.save(); cv.clipRect(skia.Rect(x0 - 10, yy - fs * 1.05, x0 + w + 10, yy + fs * 0.32))
            yo = (1 - q) * fs * 1.05
            text(cv, s, x0, yy + yo + 3, f, (0, 0, 0), 0.35 * q * oa, tr=tr, blur=6)
            text(cv, s, x0, yy + yo, f, c, q * oa, tr=tr)
            cv.restore()
            if st in ('y', 'b', 'r', 'Y'):
                u = eo_expo(prog(t, t0 + 0.12, t0 + 0.45))
                uy = yy + fs * 0.12
                ux0, ux1 = (x0 + w - w * u, x0 + w) if align == 'r' else (x0, x0 + w * u)
                cv.drawRect(skia.Rect(ux0, uy, ux1, uy + max(3, fs * 0.06)), paint(c, oa))
        yy += lh * (0.15 if big else 0.30)

# ---------------- 2.5D illustration kit ----------------
def floor_shadow(cv, x, y, w, h, a=0.55):
    cv.drawOval(skia.Rect(x - w / 2, y - h / 2, x + w / 2, y + h / 2), paint((0, 0, 0), a, blur=h * 0.35))

def box3d(cv, x, y, s, a=1.0, tape=True, tint=(201, 150, 96)):
    """isometric cardboard box, (x,y)= bottom-centre"""
    ix, iy = 0.866 * s, 0.5 * s; hh = 0.95 * s
    top = [(x, y - hh - 2 * iy), (x + ix, y - hh - iy), (x, y - hh), (x - ix, y - hh - iy)]
    left = [(x - ix, y - hh - iy), (x, y - hh), (x, y), (x - ix, y - iy)]
    right = [(x, y - hh), (x + ix, y - hh - iy), (x + ix, y - iy), (x, y)]
    def poly(pts, p):
        pa = skia.Path(); pa.moveTo(*pts[0]); [pa.lineTo(*q) for q in pts[1:]]; pa.close(); cv.drawPath(pa, p)
    k = lambda c, m: tuple(min(255, int(v * m)) for v in c)
    poly(left, lin(x - ix, y - hh, x, y, [k(tint, 0.78), k(tint, 0.66)], a=a))
    poly(right, lin(x, y - hh, x + ix, y, [k(tint, 0.95), k(tint, 0.82)], a=a))
    poly(top, lin(x - ix, y - hh - 2 * iy, x + ix, y - hh, [k(tint, 1.22), k(tint, 1.08)], a=a))
    if tape:
        tp = [(x - ix * 0.5 + ix * 0.07, y - hh - iy * 1.5 - iy * 0.07), (x + ix * 0.5 + ix * 0.07, y - hh - iy * 0.5 - iy * 0.07 + 0),
              (x + ix * 0.5 - ix * 0.07, y - hh - iy * 0.5 + iy * 0.07), (x - ix * 0.5 - ix * 0.07, y - hh - iy * 1.5 + iy * 0.07)]
        poly(tp, paint((236, 214, 170), 0.85 * a))
    for e in (top,):
        pa = skia.Path(); pa.moveTo(*e[0]); [pa.lineTo(*q) for q in e[1:]]; pa.close()
        cv.drawPath(pa, paint((255, 240, 220), 0.35 * a, stroke=1.5))

def card(cv, x, y, w, h, label, icon, mark, q, qm, a=1.0):
    """white rounded card like the reference (icon + label + check/x)"""
    if q <= 0: return
    s = 0.6 + 0.4 * spring(q * 1.3); cv.save(); scl(cv, x + w / 2, y + h / 2, s)
    cv.drawRRect(rr(x + 6, y + 18, w, h, 16), paint((0, 0, 0), 0.5 * a * min(1, q * 2), blur=18))
    cv.drawRRect(rr(x, y, w, h, 16), lin(x, y, x, y + h, [(252, 250, 246), (226, 222, 214)], a=a * min(1, q * 2)))
    icon(cv, x + w / 2, y + h * 0.30, w * 0.36, RED, a * min(1, q * 2))
    text(cv, label, x + w / 2, y + h * 0.58, font('black', w * 0.105), (30, 30, 34), a * min(1, q * 2), align='c')
    if qm > 0:
        r = w * 0.13; cx, cy = x + w / 2, y + h * 0.78; sm = spring(qm * 1.2, 11, 0.4)
        cv.save(); scl(cv, cx, cy, sm)
        cv.drawCircle(cx, cy + 3, r, paint((0, 0, 0), 0.3, blur=5))
        cv.drawCircle(cx, cy, r, rad(cx - r * .3, cy - r * .3, r * 1.4, [tuple(min(255, v + 40) for v in (GREEN if mark == 'v' else RED)), GREEN if mark == 'v' else RED]))
        pa = skia.Path()
        if mark == 'v': pa.moveTo(cx - r * .4, cy); pa.lineTo(cx - r * .1, cy + r * .3); pa.lineTo(cx + r * .42, cy - r * .3)
        else: pa.moveTo(cx - r * .33, cy - r * .33); pa.lineTo(cx + r * .33, cy + r * .33); pa.moveTo(cx + r * .33, cy - r * .33); pa.lineTo(cx - r * .33, cy + r * .33)
        cv.drawPath(pa, paint(WHITE, 1, stroke=r * 0.2)); cv.restore()
    cv.restore()

def ic_cart(cv, x, y, s, c, a):
    pa = skia.Path(); pa.moveTo(x - s * .55, y - s * .42); pa.lineTo(x - s * .38, y - s * .42); pa.lineTo(x - s * .22, y + s * .2)
    pa.lineTo(x + s * .42, y + s * .2); pa.lineTo(x + s * .52, y - s * .25); pa.lineTo(x - s * .32, y - s * .25)
    cv.drawPath(pa, paint(c, a, stroke=s * .1)); cv.drawCircle(x - s * .14, y + s * .42, s * .09, paint(c, a)); cv.drawCircle(x + s * .34, y + s * .42, s * .09, paint(c, a))
def ic_box(cv, x, y, s, c, a):
    pa = skia.Path(); pts = [(0, -.5), (.48, -.25), (.48, .3), (0, .55), (-.48, .3), (-.48, -.25)]
    pa.moveTo(x + pts[0][0] * s, y + pts[0][1] * s); [pa.lineTo(x + px * s, y + py * s) for px, py in pts[1:]]; pa.close()
    pa.moveTo(x - .48 * s, y - .25 * s); pa.lineTo(x, y); pa.lineTo(x + .48 * s, y - .25 * s); pa.moveTo(x, y); pa.lineTo(x, y + .55 * s)
    cv.drawPath(pa, paint(c, a, stroke=s * .09))
def ic_cash(cv, x, y, s, c, a):
    cv.drawCircle(x, y, s * .5, paint(c, a, stroke=s * .09)); text(cv, '$', x, y + s * .25, font('black', s * .7), c, a, align='c')
def ic_moon(cv, x, y, s, c, a):
    pa = skia.Path(); pa.addCircle(x, y, s * .45); cut = skia.Path(); cut.addCircle(x + s * .25, y - s * .18, s * .38)
    cv.drawPath(skia.Op(pa, cut, skia.PathOp.kDifference_PathOp), paint(c, a))
def ic_tie(cv, x, y, s, c, a):
    pa = skia.Path(); pa.moveTo(x - s * .16, y - s * .5); pa.lineTo(x + s * .16, y - s * .5); pa.lineTo(x + s * .08, y - s * .3)
    pa.lineTo(x + s * .22, y + s * .38); pa.lineTo(x, y + s * .55); pa.lineTo(x - s * .22, y + s * .38); pa.lineTo(x - s * .08, y - s * .3); pa.close()
    cv.drawPath(pa, paint(c, a))
def ic_truck(cv, x, y, s, c, a):
    cv.drawRRect(rr(x - s * .55, y - s * .3, s * .65, s * .5, 4), paint(c, a, stroke=s * .08))
    pa = skia.Path(); pa.moveTo(x + s * .1, y - s * .12); pa.lineTo(x + s * .38, y - s * .12); pa.lineTo(x + s * .55, y + s * .05); pa.lineTo(x + s * .55, y + s * .2); pa.lineTo(x + s * .1, y + s * .2)
    cv.drawPath(pa, paint(c, a, stroke=s * .08))
    cv.drawCircle(x - s * .32, y + s * .3, s * .1, paint(c, a)); cv.drawCircle(x + s * .32, y + s * .3, s * .1, paint(c, a))

def coin(cv, x, y, r, spin, a=1.0):
    k = abs(math.cos(spin)); w = r * (0.18 + 0.82 * k)
    cv.drawOval(skia.Rect(x - w - r * .08, y - r, x + w + r * .08, y + r), paint((150, 96, 20), a))
    cv.drawOval(skia.Rect(x - w, y - r, x + w, y + r), rad(x - w * .3, y - r * .4, r * 1.6, [(255, 232, 140), (236, 176, 50), (176, 118, 24)], [0, .55, 1], a))
    cv.drawOval(skia.Rect(x - w * .75, y - r * .75, x + w * .75, y + r * .75), paint((150, 96, 20), 0.6 * a, stroke=r * 0.06))
    if k > 0.35:
        cv.save(); cv.translate(x, y); cv.scale(w / r, 1)
        text(cv, '$', 0, r * 0.36, font('black', r * 1.0), (140, 88, 18), a * 0.9, align='c'); cv.restore()

def house(cv, x, y, s, a=1.0):
    floor_shadow(cv, x, y + 4, s * 2.4, s * 0.5, 0.5 * a)
    wl = lin(x - s, y - s, x, y, [(150, 196, 232), (118, 164, 206)], a=a)
    cv.drawRect(skia.Rect(x - s, y - s * 1.0, x + s * 0.2, y), wl)
    cv.drawRect(skia.Rect(x + s * 0.2, y - s * 1.0, x + s * 1.0, y), lin(0, 0, 0, 1, [(96, 140, 186), (84, 124, 170)], a=a))
    roof = skia.Path(); roof.moveTo(x - s * 1.15, y - s * 0.95); roof.lineTo(x - s * 0.4, y - s * 1.75); roof.lineTo(x + s * 0.35, y - s * 0.95); roof.close()
    cv.drawPath(roof, lin(x, y - s * 1.7, x, y - s, [(240, 120, 96), (206, 84, 66)], a=a))
    r2 = skia.Path(); r2.moveTo(x - s * 0.4, y - s * 1.75); r2.lineTo(x + s * 0.75, y - s * 1.75); r2.lineTo(x + s * 1.15, y - s * 0.95); r2.lineTo(x + s * 0.35, y - s * 0.95); r2.close()
    cv.drawPath(r2, lin(0, 0, 0, 1, [(196, 80, 64), (170, 66, 54)], a=a))
    cv.drawRect(skia.Rect(x - s * .55, y - s * .55, x - s * .2, y), paint((236, 112, 70), a))
    cv.drawRect(skia.Rect(x - s * .05, y - s * .7, x + s * .15, y - s * .45), paint((250, 236, 170), a))
    cv.drawRect(skia.Rect(x + s * .45, y - s * .7, x + s * .75, y - s * .45), paint((250, 236, 170), 0.8 * a))

def island(cv, x, y, rx, ry, a=1.0):
    cv.drawOval(skia.Rect(x - rx, y - ry + 22, x + rx, y + ry + 22), paint((40, 110, 60), a))
    cv.drawOval(skia.Rect(x - rx * 1.05, y - ry * 0.7 + 60, x + rx * 1.05, y + ry * 1.3 + 60), paint((0, 0, 0), 0.4 * a, blur=30))
    cv.drawOval(skia.Rect(x - rx, y - ry, x + rx, y + ry), rad(x - rx * .2, y - ry * .5, rx * 1.2, [(138, 222, 140), (98, 190, 108)], a=a))

def laptop(cv, x, y, s, a=1.0, glow=0.0):
    sc = skia.Path(); sc.moveTo(x - s * .7, y - s * .05); sc.lineTo(x - s * .55, y - s * .9); sc.lineTo(x + s * .55, y - s * .9); sc.lineTo(x + s * .7, y - s * .05); sc.close()
    cv.drawPath(sc, paint((40, 44, 56), a))
    sc2 = skia.Path(); sc2.moveTo(x - s * .62, y - s * .12); sc2.lineTo(x - s * .5, y - s * .83); sc2.lineTo(x + s * .5, y - s * .83); sc2.lineTo(x + s * .62, y - s * .12); sc2.close()
    cv.drawPath(sc2, lin(0, y - s, 0, y, [(110, 190, 255), (60, 110, 220)], a=a))
    base = skia.Path(); base.moveTo(x - s * .85, y - s * .05); base.lineTo(x + s * .85, y - s * .05); base.lineTo(x + s * .95, y + s * .1); base.lineTo(x - s * .95, y + s * .1); base.close()
    cv.drawPath(base, lin(0, y, 0, y + s * .1, [(200, 204, 214), (150, 154, 166)], a=a))

def sun(cv, x, y, r, a=1.0):
    cv.drawCircle(x, y, r * 1.8, paint((255, 200, 80), 0.25 * a, blur=r * 0.8))
    cv.drawCircle(x, y, r, rad(x - r * .35, y - r * .35, r * 1.6, [(255, 240, 160), (252, 196, 60), (230, 140, 30)], [0, .6, 1], a))
def rainbow(cv, x, y, r, p, a=1.0):
    for i, c in enumerate([(240, 84, 80), (248, 160, 60), (250, 220, 90), (100, 200, 120), (90, 160, 240), (150, 110, 230)]):
        rr_ = r - i * r * 0.09; pa = skia.Path(); pa.addArc(skia.Rect(x - rr_, y - rr_, x + rr_, y + rr_), 180, 180 * p)
        cv.drawPath(pa, paint(c, a, stroke=r * 0.09))
def cloud(cv, x, y, s, a=1.0, dark=False):
    c0, c1 = ((88, 92, 112), (52, 56, 74)) if dark else ((255, 255, 255), (214, 222, 236))
    p = lin(x, y - s, x, y + s * .5, [c0, c1], a=a)
    cv.drawOval(skia.Rect(x - s * 1.3, y - s * .35 + s * .5, x + s * 1.3, y + s * .35 + s * .5), paint((0, 0, 0), 0.3 * a, blur=s * .3))
    for dx, dy, r in [(-0.7, 0.05, 0.5), (-0.15, -0.3, 0.68), (0.55, -0.05, 0.55), (0.0, 0.15, 0.6)]:
        cv.drawCircle(x + dx * s, y + dy * s, r * s, p)

def warn_tag(cv, x, y, w, label, q, a=1.0):
    if q <= 0: return
    s = 0.5 + 0.5 * spring(q * 1.3, 10, 0.42); h = w * 0.34
    cv.save(); scl(cv, x, y, s)
    cv.drawRRect(rr(x - w / 2 + 4, y - h / 2 + 12, w, h, 14), paint((0, 0, 0), 0.5 * a, blur=14))
    cv.drawRRect(rr(x - w / 2, y - h / 2, w, h, 14), lin(0, y - h / 2, 0, y + h / 2, [(250, 92, 84), (206, 40, 40)], a=a))
    cv.drawRRect(rr(x - w / 2 + 1.5, y - h / 2 + 1.5, w - 3, h - 3, 13), paint((255, 190, 180), 0.5 * a, stroke=2))
    tx = x - w / 2 + h * 0.55
    tri = skia.Path(); tri.moveTo(tx, y - h * .28); tri.lineTo(tx + h * .3, y + h * .24); tri.lineTo(tx - h * .3, y + h * .24); tri.close()
    cv.drawPath(tri, paint(WHITE, a, stroke=3.5)); text(cv, '!', tx, y + h * .17, font('black', h * .35), WHITE, a, align='c')
    text(cv, label, x - w / 2 + h * 1.05, y + h * 0.14, font('black', h * 0.38), WHITE, a)
    cv.restore()

def cursor_hand(cv, x, y, a): pass

# ============================================================
#                     EDITED-CARD SCENES  (1280x720)
# ============================================================
def talk(t, s, head, side='r'):
    img = shot(t, s, head)
    sc = SIDE if side == 'r' else SIDE_L
    return img * (1 - 0.55 * sc)

def e_months(t, cv):
    img = talk(t, 1.12 - 0.1 * eo_expo(prog(t, 0, 0.4)) + 0.05 * eo_expo(prog(t, 0.6, 0.75)), (430, 210))
    block(cv, t, [('OVER THE LAST', 'k', 0.15), ('12 MONTHS', 'Y', 0.60)], 1210, 230, 'r')
    return img

def e_boxes(t, cv):
    img = NAVY.copy()
    # pyramid of boxes popping in, counter
    slots = [(820, 620), (952, 620), (1084, 620), (886, 506), (1018, 506), (952, 392)]
    for i, (x, y) in enumerate(slots):
        t0 = 1.45 + i * 0.13
        q = prog(t, t0, t0 + 0.5)
        if q <= 0: continue
        yy = y - 180 * (1 - eo_back(q, 1.4)) if q < 1 else y
        if i == 0: floor_shadow(cv, 952, 660, 520, 60, 0.55)
        box3d(cv, x, yy, 76, min(1, q * 3))
    q = prog(t, 2.30, 2.95)
    if q > 0:
        n = int(round(12000 * eo_cubic(q)))
        cv.save(); scl(cv, 952, 150, 0.7 + 0.3 * spring(prog(t, 2.3, 3.0) * 1.3))
        text(cv, f'{n:,}', 952, 140, font('black', 112), YEL, eo_expo(cl(q * 5)), align='c', tr=-3)
        cv.restore()
        text(cv, 'PHYSICAL PRODUCTS', 952, 182, font('xb', 22), WHITE, eo_expo(prog(t, 3.2, 3.5)) * 0.85, align='c', tr=2)
    block(cv, t, [("I'VE PURCHASED MORE THAN", 'k', 1.40), ('12,000', 'h', 2.36), ('PRODUCTS', 'h', 3.70), ('FROM EBAY.COM', 'b', 4.34)], 70, 210, 'l')
    return img

def e_flip(t, cv):
    img = NAVY.copy()
    xs = [230, 520, 810]; y = 250; w, h = 230, 250
    labels = [('BUY', ic_cart, 'EBAY'), ('RESELL', ic_box, 'AMAZON'), ('PROFIT', ic_cash, '')]
    for i, (lab, ic, sub) in enumerate(labels):
        t0 = [5.26, 5.92, 6.92][i]
        q = prog(t, t0, t0 + 0.6); qm = prog(t, t0 + 0.3, t0 + 0.7)
        card(cv, xs[i] - w / 2 + 150, y, w, h, lab, ic, 'v', q, qm)
        if sub and q > 0:
            text(cv, 'ON ' + sub, xs[i] + 150, y + h + 44, font('xb', 22), WHITE, eo_expo(prog(t, t0 + .2, t0 + .5)) * .8, align='c', tr=2)
    # arrows between cards
    for i, t0 in enumerate([5.85, 6.85]):
        p = eio_cubic(prog(t, t0, t0 + 0.35))
        if p > 0:
            x0 = xs[i] + 150 + w / 2 + 12; x1 = xs[i + 1] + 150 - w / 2 - 12
            pa = skia.Path(); pa.moveTo(x0, y + h / 2); pa.lineTo(x1, y + h / 2)
            cv.drawPath(trim_path(pa, p), paint(WHITE, 0.7, stroke=4))
            if p > 0.95:
                ah = skia.Path(); ah.moveTo(x1 - 12, y + h / 2 - 11); ah.lineTo(x1, y + h / 2); ah.lineTo(x1 - 12, y + h / 2 + 11)
                cv.drawPath(ah, paint(WHITE, 0.7, stroke=4))
    block(cv, t, [("THAT I'VE THEN", 'k', 5.30), ('RESOLD ON AMAZON', 'h', 5.92)], 70, 70, 'l', 0.9)
    return img

def e_six(t, cv):
    img = talk(t, 1.18 + 0.04 * prog(t, 7.4, 9.34), (420, 220))
    block(cv, t, [('FOR MORE THAN', 'k', 7.40), ('SIX FIGURES', 'h', 7.56), ('IN PURE', 'k', 8.28), ('PROFIT.', 'y', 8.84)], 1200, 200, 'r')
    for i in range(3):
        t0 = 7.9 + i * 0.12
        q = eo_back(prog(t, t0, t0 + 0.45), 1.5)
        if q > 0:
            coin(cv, 1080 - i * 86, 640 - 60 * q + 4 * math.sin(t * 3 + i), 34, t * 4 + i, min(1, q * 2))
    return img

def e_best(t, cv):
    img = talk(t, 1.45 + 0.08 * prog(t, 9.34, 10.28), (560, 240), 'r')
    block(cv, t, [('AND THE', 'k', 9.40), ('BEST PART IS,', 'y', 9.64)], 1200, 250, 'r')
    return img

def e_home(t, cv):
    img = NAVY.copy()
    if t < 11.82:
        q = eo_back(prog(t, 10.30, 10.85), 1.2)
        cy = 470 + 60 * (1 - q)
        cv.save(); scl(cv, 860, 470, 0.7 + 0.3 * q)
        island(cv, 860, cy, 330, 120, min(1, q * 2))
        house(cv, 900, cy - 10, 95, min(1, q * 2))
        laptop(cv, 700, cy + 30, 70, eo_expo(prog(t, 10.75, 11.0)))
        cv.restore()
        block(cv, t, [("I'VE DONE IT ALL", 'k', 10.37), ('FROM HOME,', 'h', 11.01)], 70, 230, 'l', 1.05, out=11.82)
    else:
        w, h = 250, 280
        card(cv, 330, 180, w, h, 'PAJAMAS', ic_moon, 'v', prog(t, 11.89, 12.5), prog(t, 12.57, 12.95))
        card(cv, 700, 180, w, h, 'SUNDAY BEST', ic_tie, 'v', prog(t, 13.41, 14.0), prog(t, 14.71, 15.05))
        text(cv, 'SOMETIMES IN MY...', 640, 590, font('xb', 22), WHITE, eo_expo(prog(t, 11.9, 12.2)) * 0.85, align='c', tr=2)
    return img

def e_dream(t, cv):
    img = talk(t, 1.15 + 0.05 * prog(t, 15.15, 16.92), (420, 220))
    block(cv, t, [('SOUNDS LIKE A', 'k', 15.26), ('DREAM', 'h', 15.84), ('COME TRUE,', 'y', 15.98), ('RIGHT?', 'k', 16.52)], 1200, 200, 'r')
    return img

def e_however(t, cv):
    img = shot(t, 1.0 + 0.12 * eo_expo(prog(t, 16.92, 17.4)), (560, 260)) * (1 - 0.55 * SIDE_L)
    block(cv, t, [('HOWEVER,', 'r', 17.0)], 70, 520, 'l', 1.25)
    return img

def e_sun(t, cv):
    img = NAVY.copy()
    q = eo_back(prog(t, 17.60, 18.1), 1.4)
    if q > 0:
        rainbow(cv, 900, 520, 300, eio_cubic(prog(t, 17.75, 18.5)), 0.95)
        sun(cv, 1060, 230 + 80 * (1 - q), 70)
        cloud(cv, 720, 470, 70, min(1, q * 2))
        cloud(cv, 1090, 480, 60, min(1, q * 2))
    # storm rolls in on "hasn't been all sunshine and rainbows"
    k = eio_cubic(prog(t, 18.4, 19.4))
    if k > 0:
        cv.drawRect(skia.Rect(0, 0, CW, CH), paint((5, 6, 14), 0.45 * k))
        cloud(cv, lerp(1450, 960, k), 250, 110, k, dark=True)
        cloud(cv, lerp(1500, 1120, k), 330, 85, k, dark=True)
        for i in range(14):
            rx = 880 + (i * 37) % 300 + 40 * math.sin(i); ry = 340 + ((t * 900 + i * 73) % 260)
            cv.drawLine(rx, ry, rx - 8, ry + 26, paint((150, 180, 230), 0.7 * k, stroke=3))
    block(cv, t, [('GROWING TO THIS LEVEL', 'k', 17.71), ("HASN'T BEEN ALL", 'h', 18.43), ('SUNSHINE', 'y', 19.25), ('& RAINBOWS.', 'y', 19.97)], 70, 190, 'l')
    return img

def e_items(t, cv):
    img = NAVY.copy()
    # boxes keep stacking higher and higher
    k = 0
    floor_shadow(cv, 940, 660, 560, 60, 0.55)
    order = [(820, 650), (952, 650), (1084, 650), (886, 536), (1018, 536), (952, 422), (820, 422), (1084, 422), (886, 308), (1018, 308), (952, 194)]
    for i, (x, y) in enumerate(order):
        t0 = 20.58 + i * 0.13
        q = prog(t, t0, t0 + 0.45)
        if q <= 0: continue
        yy = y - 220 * (1 - eo_back(q, 1.3)) if q < 1 else y
        box3d(cv, x, yy, 66, min(1, q * 3))
    block(cv, t, [('THE MORE ITEMS', 'h', 20.59), ("I'D PURCHASE", 'k', 21.30), ('ON EBAY', 'b', 22.02)], 70, 230, 'l')
    return img

def e_issues(t, cv):
    img = NAVY.copy()
    # same stack, now shaking + warning tags pop
    sh = 4 * math.sin(t * 60) * prog(t, 22.9, 23.1) * (1 - prog(t, 23.5, 24.4))
    floor_shadow(cv, 940, 660, 560, 60, 0.55)
    order = [(820, 650), (952, 650), (1084, 650), (886, 536), (1018, 536), (952, 422), (820, 422), (1084, 422), (886, 308), (1018, 308), (952, 194)]
    for i, (x, y) in enumerate(order): box3d(cv, x + sh * (1 + i % 3), y, 66, 0.55)
    for i, (lab, t0, x, y) in enumerate([('LATE', 22.96, 820, 210), ('MISSING', 23.20, 1080, 300), ('DAMAGED', 23.45, 860, 430), ('RETURNS', 23.76, 1100, 540), ('WRONG ITEM', 23.96, 880, 620)]):
        warn_tag(cv, x, y, 250 if len(lab) < 9 else 300, lab, prog(t, t0, t0 + 0.5))
    block(cv, t, [('THE MORE', 'k', 22.42), ('ISSUES', 'r', 22.96), ("I'D ENCOUNTER.", 'h', 23.96)], 70, 230, 'l')
    return img

def e_guess(t, cv):
    img = shot(t, 1.05 + 0.2 * eo_expo(prog(t, 24.49, 25.09)), (600, 260)) * (1 - 0.55 * SIDE_L)
    block(cv, t, [('AND', 'k', 24.54), ('GUESS WHAT?', 'h', 24.74)], 70, 470, 'l')
    return img

def e_fault(t, cv):
    shk = 8 * math.exp(-max(t - 25.53, 0) * 10) * math.sin((t - 25.53) * 70) if t > 25.53 else 0
    img = talk(t, 1.2 + 0.05 * prog(t, 25.09, 26.79), (420 + shk, 220))
    q = prog(t, 25.50, 25.95)
    lines = [('IT WAS', 'k', 25.17)]
    block(cv, t, lines, 1200, 160, 'r')
    if q > 0:
        n = int(round(100 * eo_cubic(q)))
        cv.save(); scl(cv, 1200, 300, 0.7 + 0.3 * spring(prog(t, 25.5, 26.2) * 1.3))
        text(cv, f'{n}%', 1200, 330, font('black', 150), YEL, eo_expo(cl(q * 5)), align='r', tr=-4)
        cv.restore()
    block(cv, t, [('MY FAULT.', 'r', 26.25)], 1200, 360, 'r')
    return img

def e_nosys(t, cv):
    img = NAVY.copy()
    q = eo_back(prog(t, 26.80, 27.3), 1.3)
    if q > 0:
        x, y, w, h = 790, 110 + 60 * (1 - q), 360, 470
        a = min(1, q * 2)
        cv.drawRRect(rr(x + 8, y + 24, w, h, 22), paint((0, 0, 0), 0.5 * a, blur=22))
        cv.drawRRect(rr(x, y, w, h, 22), lin(x, y, x, y + h, [(252, 250, 246), (226, 222, 214)], a=a))
        cv.drawRRect(rr(x + w / 2 - 70, y - 22, 140, 50, 12), lin(0, y - 22, 0, y + 28, [(120, 124, 140), (80, 84, 100)], a=a))
        text(cv, 'SYSTEM', x + 40, y + 80, font('black', 34), (30, 30, 34), a)
        for i, (lab, ic) in enumerate([('TRACKING', ic_truck), ('DELIVERY', ic_box), ('RETURNS', ic_cart)]):
            yy = y + 150 + i * 100
            cv.drawRRect(rr(x + 40, yy - 30, 50, 50, 10), paint((60, 60, 70), a, stroke=4))
            text(cv, lab, x + 112, yy + 8, font('xb', 30), (60, 60, 66), a)
            qx = prog(t, 27.58 + i * 0.12, 27.9 + i * 0.12)
            if qx > 0:
                pa = skia.Path(); cx, cy = x + 65, yy - 5
                pa.moveTo(cx - 16, cy - 16); pa.lineTo(cx + 16, cy + 16); pa.moveTo(cx + 16, cy - 16); pa.lineTo(cx - 16, cy + 16)
                cv.drawPath(trim_path(pa, eo_cubic(qx)), paint(RED, a, stroke=7))
    block(cv, t, [('I LITERALLY HAD', 'k', 26.82), ('NO SYSTEM.', 'r', 27.58)], 70, 270, 'l', 1.15)
    return img

SCENES = [(0, 1.37, e_months), (1.37, 5.24, e_boxes), (5.24, 7.40, e_flip), (7.40, 9.34, e_six), (9.34, 10.28, e_best),
          (10.28, 15.15, e_home), (15.15, 16.92, e_dream), (16.92, 17.58, e_however), (17.58, 20.55, e_sun),
          (20.55, 22.32, e_items), (22.32, 24.49, e_issues), (24.49, 25.09, e_guess), (25.09, 26.79, e_fault), (26.79, 99, e_nosys)]
BOUNDS = [s[0] for s in SCENES[1:]]

CL = Layer(CW, CH)
def edited(t, fi):
    CL.clear()
    for a, b, fn in SCENES:
        if a - 1e-6 <= t < b - 1e-6: img = fn(t, CL.c); break
    img = over(img, CL.get())
    # transition: zoom-blur push in/out around scene boundaries
    for b in BOUNDS:
        d = t - b
        if -0.10 < d < 0.12:
            k = (1 - abs(d) / 0.12) if d >= 0 else (1 - abs(d) / 0.10)
            k = eo_cubic(cl(k))
            s = 1 + 0.06 * k
            M = cv2.getRotationMatrix2D((CW / 2, CH / 2), 0, s)
            img = cv2.warpAffine(img, M, (CW, CH), borderMode=cv2.BORDER_REFLECT)
            sm = cv2.GaussianBlur(cv2.resize(img, (CW // 4, CH // 4)), (0, 0), 3 * k + 0.01)
            img = img * (1 - 0.8 * k) + cv2.resize(sm, (CW, CH)) * 0.8 * k
    return np.clip(img + GRAIN[fi % len(GRAIN)] * 0.018, 0, 1)

# ============================================================
#                     CANVAS COMPOSITION
# ============================================================
RAW = (184, 460, 712, 400)      # x, y, w, h
ED = (99, 1054, 882, 496)
UI = Layer(W, H)
def round_mask(w, h, r):
    m = np.zeros((h, w), np.uint8); s = skia.Surface(np.zeros((h, w, 4), np.uint8))
    L = Layer(w, h); L.c.drawRRect(rr(0, 0, w, h, r), paint(WHITE, 1)); return L.get()[..., 3:4]
RMASK = round_mask(RAW[2], RAW[3], 18); EMASK = round_mask(ED[2], ED[3], 26)
SHADOWS = Layer(W, H)
for (x, y, w, h), r in [(RAW, 18), (ED, 26)]:
    SHADOWS.c.drawRRect(rr(x + 4, y + 22, w, h, r), paint((0, 0, 0), 0.45, blur=26))
SHADOW = SHADOWS.get()

def burst(cv, x, y, r, rot, a):
    cv.save(); cv.translate(x, y); cv.rotate(rot)
    for i in range(10):
        cv.save(); cv.rotate(i * 36)
        pa = skia.Path(); pa.moveTo(-r * 0.09, 0); pa.lineTo(0, -r); pa.lineTo(r * 0.09, 0); pa.close()
        cv.drawPath(pa, paint(ORANGE, a)); cv.restore()
    cv.drawCircle(0, 0, r * 0.18, paint(ORANGE, a)); cv.restore()

def pill(cv, cx, cy, s, fsz, padx, h, a=1.0):
    f = font('black', fsz); w = tw(s, f, 0.5) + padx * 2
    cv.drawRRect(rr(cx - w / 2, cy - h / 2, w, h, h / 2), paint((8, 8, 10), a))
    text(cv, s, cx, cy + fsz * 0.36, f, WHITE, a, align='c', tr=0.5)
    return w

def frame(t, fi):
    img = BACK.copy()
    img = over(img, shafts(t))
    img = over(img, SHADOW)
    # raw card: unedited source at the same moment
    x, y, w, h = RAW
    raw = cv2.resize(np.asarray(F[src_idx(t)]), (w, h), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    img[y:y + h, x:x + w] = raw * RMASK + img[y:y + h, x:x + w] * (1 - RMASK)
    x, y, w, h = ED
    ed = cv2.resize(edited(t, fi), (w, h), interpolation=cv2.INTER_AREA)
    img[y:y + h, x:x + w] = ed * EMASK + img[y:y + h, x:x + w] * (1 - EMASK)
    UI.clear(); cv = UI.c
    pill(cv, 540, 404, 'RAW FOOTAGE', 30, 28, 56)
    pw = pill(cv, 470, 983, 'FINAL EDIT', 46, 44, 92)
    burst(cv, 470 + pw / 2 + 70, 983, 52, t * 25, 1.0)
    img = over(img, UI.get())
    if t > T_TOTAL - 0.25: img = img * (1 - eo_cubic(prog(t, T_TOTAL - 0.25, T_TOTAL)))
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)

if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'still':
        out = os.environ.get('SD', 'stills'); os.makedirs(out, exist_ok=True)
        for ts in sys.argv[2:]:
            t = float(ts); cv2.imwrite(f'{out}/f_{t:05.2f}.jpg', cv2.cvtColor(frame(t, int(t * FPS)), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])
    elif mode == 'card':
        out = os.environ.get('SD', 'cards'); os.makedirs(out, exist_ok=True)
        for ts in sys.argv[2:]:
            t = float(ts); cv2.imwrite(f'{out}/c_{t:05.2f}.jpg', cv2.cvtColor((edited(t, 0) * 255).astype(np.uint8), cv2.COLOR_RGB2BGR))
    elif mode == 'seg':
        n0, n1, outp = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
        pr = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', '30000/1001',
                               '-i', '-', '-c:v', 'libx264', '-crf', '10', '-preset', 'medium', '-pix_fmt', 'yuv444p', outp], stdin=subprocess.PIPE)
        for n in range(n0, n1): pr.stdin.write(frame(n / FPS, n).tobytes())
        pr.stdin.close(); pr.wait(); print('ok', outp)
