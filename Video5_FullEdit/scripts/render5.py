import json, math, os, sys, subprocess
import numpy as np, cv2, skia
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)

W, H = 1080, 1920            # canvas
CW, CH = 1280, 720           # design space
K = 1.5
OW, OH = int(CW * K), int(CH * K)  # 1920x1080 output
FPS = 30000 / 1001
EDL = json.load(open('edl.json'))
T_END = EDL[-1]['out_out']
T_TOTAL = T_END + 0.85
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
def ss(x): x = cl(x); return x * x * (3 - 2 * x)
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
SEGLOCK = None   # during a dissolve: keep reading one EDL segment past its edges (real handles)
def src_time(t):
    if SEGLOCK is not None:
        s = SEGLOCK; st = s['src_in'] + (t - s['out_in'])
        lo = max([0.0] + [c for c in CUTS if c <= s['src_in'] + 0.01]); hi = min([NSRC / FPS] + [c for c in CUTS if c >= s['src_out'] - 0.01])
        return cl(st, lo + 0.5 / FPS, hi - 1.5 / FPS)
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
    dx = (1.2 * math.sin(t * 0.5) + 0.4 * math.sin(t * 1.1 + 1)) * drift
    dy = (0.9 * math.sin(t * 0.4 + 2) + 0.3 * math.sin(t * 0.9)) * drift
    ox, oy = head_out[0] + dx, head_out[1] + dy
    ox = cl(ox, CW - scale * (1280 - hx), scale * hx); oy = cl(oy, CH - scale * (720 - hy), scale * hy)
    M = K * np.array([[scale, 0, ox - scale * hx], [0, scale, oy - scale * hy]], np.float32)
    return cv2.warpAffine(img, M, (OW, OH), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE).astype(np.float32) / 255

# ---------------- static assets ----------------
def make_navy():
    L = Layer(OW, OH); cv = L.c; cv.scale(K, K)
    cv.drawRect(skia.Rect(0, 0, CW, CH), rad(CW * 0.55, CH * 0.38, CW * 0.75, [NAVY0, (16, 19, 42), NAVY1], [0, 0.5, 1]))
    cv.drawCircle(CW * 0.85, CH * 0.15, 260, paint((90, 60, 140), 0.18, blur=90))
    cv.drawCircle(CW * 0.12, CH * 0.9, 240, paint((40, 70, 140), 0.16, blur=90))
    return L.get()[..., :3]
NAVY = make_navy()
SIDE = np.clip((np.arange(OW, dtype=np.float32) - OW * 0.42) / (OW * 0.5), 0, 1)[None, :, None] ** 1.4  # right-side scrim
SIDE_L = SIDE[:, ::-1]

rng = np.random.default_rng(5)
GRAIN = [cv2.resize(cv2.GaussianBlur(rng.normal(0, 1, (OH // 2, OW // 2)).astype(np.float32), (0, 0), 0.7), (OW, OH))[..., None] for _ in range(6)]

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


# source-time -> output-time mapping (so every cue is written against the speech)
def S(src):
    for s in EDL:
        if s['src_in'] - 0.06 <= src <= s['src_out'] + 0.06: return s['out_in'] + (src - s['src_in'])
    for s in EDL:
        if s['src_in'] > src: return s['out_in']
    return T_END

# ---------------- extra icons ----------------
def ic_heart(cv, x, y, s, c, a):
    pa = skia.Path(); pa.moveTo(x, y + s * .42)
    pa.cubicTo(x - s * .75, y - s * .05, x - s * .4, y - s * .62, x, y - s * .22)
    pa.cubicTo(x + s * .4, y - s * .62, x + s * .75, y - s * .05, x, y + s * .42); cv.drawPath(pa, paint(c, a))
def ic_up(cv, x, y, s, c, a):
    pa = skia.Path(); pa.moveTo(x - s * .5, y + s * .35); pa.lineTo(x - s * .12, y - s * .02); pa.lineTo(x + s * .08, y + s * .15); pa.lineTo(x + s * .45, y - s * .3)
    cv.drawPath(pa, paint(c, a, stroke=s * .1))
    ah = skia.Path(); ah.moveTo(x + s * .18, y - s * .32); ah.lineTo(x + s * .48, y - s * .34); ah.lineTo(x + s * .46, y - s * .05); cv.drawPath(ah, paint(c, a, stroke=s * .1))

def talk(t, s, head, side='r'):
    img = shot(t, s, head)
    return img * (1 - 0.55 * (SIDE if side == 'r' else SIDE_L))

# ============================================================
#              SCENES  (all cue times written in SOURCE time via S())
# ============================================================
def e_months(t, cv):
    img = talk(t, 1.08 + 0.025 * ss(prog(t, 0, S(2.2))), (430, 210))
    block(cv, t, [('OVER THE LAST', 'k', S(0.94)), ('12 MONTHS', 'Y', S(1.38))], 1210, 230, 'r')
    return img

def e_boxes(t, cv):
    img = NAVY.copy()
    slots = [(820, 620), (952, 620), (1084, 620), (886, 506), (1018, 506), (952, 392)]
    floor_shadow(cv, 952, 660, 520, 60, 0.55 * prog(t, S(2.3), S(2.6)))
    for i, (x, y) in enumerate(slots):
        t0 = S(2.36) + i * 0.13; q = prog(t, t0, t0 + 0.5)
        if q <= 0: continue
        yy = y - 180 * (1 - eo_back(q, 1.4)) if q < 1 else y
        box3d(cv, x, yy, 76, min(1, q * 3))
    q = prog(t, S(3.28), S(3.28) + 0.65)
    if q > 0:
        n = int(round(12000 * eo_cubic(q)))
        cv.save(); scl(cv, 952, 120, 0.7 + 0.3 * spring(prog(t, S(3.28), S(3.28) + .7) * 1.3))
        text(cv, f'{n:,}', 952, 140, font('black', 112), YEL, eo_expo(cl(q * 5)), align='c', tr=-3); cv.restore()
        text(cv, 'PHYSICAL PRODUCTS', 952, 182, font('xb', 22), WHITE, eo_expo(prog(t, S(4.14), S(4.4))) * 0.85, align='c', tr=2)
    block(cv, t, [("I'VE PURCHASED MORE THAN", 'k', S(2.30)), ('12,000', 'h', S(3.28)), ('PRODUCTS', 'h', S(4.62)), ('FROM EBAY.COM', 'b', S(5.26))], 70, 210, 'l')
    return img

def e_flip(t, cv):
    img = NAVY.copy()
    xs = [230, 520, 810]; y = 250; w, h = 230, 250
    for i, (lab, ic, sub, t0) in enumerate([('BUY', ic_cart, 'EBAY', S(6.44)), ('RESELL', ic_box, 'AMAZON', S(7.10)), ('PROFIT', ic_cash, '', S(7.95))]):
        q = prog(t, t0, t0 + 0.6); qm = prog(t, t0 + 0.3, t0 + 0.7)
        card(cv, xs[i] - w / 2 + 150, y, w, h, lab, ic, 'v', q, qm)
        if sub and q > 0: text(cv, 'ON ' + sub, xs[i] + 150, y + h + 44, font('xb', 22), WHITE, eo_expo(prog(t, t0 + .2, t0 + .5)) * .8, align='c', tr=2)
    for i, t0 in enumerate([S(7.0), S(7.85)]):
        p = eio_cubic(prog(t, t0, t0 + 0.3))
        if p > 0:
            x0 = xs[i] + 150 + w / 2 + 12; x1 = xs[i + 1] + 150 - w / 2 - 12
            pa = skia.Path(); pa.moveTo(x0, y + h / 2); pa.lineTo(x1, y + h / 2); cv.drawPath(trim_path(pa, p), paint(WHITE, 0.7, stroke=4))
            if p > 0.95:
                ah = skia.Path(); ah.moveTo(x1 - 12, y + h / 2 - 11); ah.lineTo(x1, y + h / 2); ah.lineTo(x1 - 12, y + h / 2 + 11); cv.drawPath(ah, paint(WHITE, 0.7, stroke=4))
    block(cv, t, [("THAT I'VE THEN", 'k', S(6.50)), ('RESOLD ON AMAZON', 'h', S(7.10))], 70, 70, 'l', 0.9)
    return img

def e_six(t, cv):
    img = talk(t, 1.10 + 0.025 * ss(prog(t, S(8.0), S(10.6))), (420, 220))
    block(cv, t, [('FOR MORE THAN', 'k', S(8.12)), ('SIX FIGURES', 'h', S(8.74)), ('IN PURE', 'k', S(9.46)), ('PROFIT.', 'y', S(10.02))], 1200, 200, 'r')
    for i in range(3):
        t0 = S(9.08) + i * 0.12; q = eo_back(prog(t, t0, t0 + 0.45), 1.5)
        if q > 0: coin(cv, 1080 - i * 86, 640 - 60 * q + 4 * math.sin(t * 3 + i), 34, t * 4 + i, min(1, q * 2))
    return img

def e_best(t, cv):
    img = talk(t, 1.14 + 0.02 * ss(prog(t, S(10.7), S(11.8))), (560, 240))
    block(cv, t, [('AND THE', 'k', S(10.82)), ('BEST PART IS,', 'y', S(11.06))], 1200, 250, 'r')
    return img

def e_home(t, cv):
    img = NAVY.copy()
    if t < S(13.55):
        q = eo_back(prog(t, S(12.04), S(12.04) + 0.55), 1.2); cy = 470 + 60 * (1 - q)
        cv.save(); scl(cv, 860, 470, 0.7 + 0.3 * q)
        island(cv, 860, cy, 330, 120, min(1, q * 2)); house(cv, 900, cy - 10, 95, min(1, q * 2))
        laptop(cv, 700, cy + 30, 70, eo_expo(prog(t, S(12.5), S(12.75)))); cv.restore()
        block(cv, t, [("I'VE DONE IT ALL", 'k', S(12.10)), ('FROM HOME,', 'h', S(12.74))], 70, 230, 'l', 1.05, out=S(13.55))
    else:
        w, h = 250, 280
        card(cv, 330, 180, w, h, 'PAJAMAS', ic_moon, 'v', prog(t, S(13.62), S(13.62) + .6), prog(t, S(14.30), S(14.30) + .4))
        card(cv, 700, 180, w, h, 'SUNDAY BEST', ic_tie, 'v', prog(t, S(15.14), S(15.14) + .6), prog(t, S(16.44), S(16.44) + .4))
        text(cv, 'SOMETIMES IN MY...', 640, 590, font('xb', 22), WHITE, eo_expo(prog(t, S(13.62), S(13.9))) * 0.85, align='c', tr=2)
    return img

def e_choice(t, cv):
    img = shot(t, 1.0 + 0.025 * ss(prog(t, S(17.0), S(19.0))), (660, 260)) * (1 - 0.6 * SIDE_L)
    block(cv, t, [('THE POINT IS,', 'k', S(17.14)), ('THE CHOICE', 'h', S(17.82)), ('WAS MINE.', 'y', S(18.22))], 70, 380, 'l')
    return img

def e_dream(t, cv):
    img = talk(t, 1.10 + 0.025 * ss(prog(t, S(19.0), S(21.0))), (420, 220))
    block(cv, t, [('SOUNDS LIKE A', 'k', S(19.22)), ('DREAM', 'h', S(19.80)), ('COME TRUE,', 'y', S(19.94)), ('RIGHT?', 'k', S(20.48))], 1200, 200, 'r')
    return img

def e_forme(t, cv):
    img = shot(t, 1.0 + 0.02 * ss(prog(t, S(21.3), S(22.6))), (640, 260)) * (1 - 0.55 * SIDE_L)
    block(cv, t, [('WELL,', 'k', S(21.48)), ('FOR ME', 'h', S(21.66)), ('IT WAS.', 'y', S(22.02))], 70, 430, 'l')
    return img

def e_however(t, cv):
    img = shot(t, 1.02 + 0.03 * ss(prog(t, S(22.5), S(23.3))), (600, 260)) * (1 - 0.55 * SIDE_L)
    block(cv, t, [('HOWEVER,', 'r', S(22.62))], 70, 520, 'l', 1.25)
    return img

def e_sun(t, cv):
    img = NAVY.copy()
    q = eo_back(prog(t, S(25.36), S(25.36) + .5), 1.4)
    if q > 0:
        rainbow(cv, 900, 520, 300, eio_cubic(prog(t, S(25.5), S(26.2))), 0.95)
        sun(cv, 1060, 230 + 80 * (1 - q), 70); cloud(cv, 720, 470, 70, min(1, q * 2)); cloud(cv, 1090, 480, 60, min(1, q * 2))
    k = eio_cubic(prog(t, S(26.2), S(27.2)))
    if k > 0:
        cv.drawRect(skia.Rect(0, 0, CW, CH), paint((5, 6, 14), 0.45 * k))
        cloud(cv, lerp(1450, 960, k), 250, 110, k, dark=True); cloud(cv, lerp(1500, 1120, k), 330, 85, k, dark=True)
        for i in range(14):
            rx = 880 + (i * 37) % 300 + 40 * math.sin(i); ry = 340 + ((t * 900 + i * 73) % 260)
            cv.drawLine(rx, ry, rx - 8, ry + 26, paint((150, 180, 230), 0.7 * k, stroke=3))
    block(cv, t, [('GROWING TO THIS LEVEL', 'k', S(25.46)), ("HASN'T BEEN ALL", 'h', S(26.18)), ('SUNSHINE', 'y', S(27.00)), ('& RAINBOWS.', 'y', S(27.72))], 70, 190, 'l')
    return img

def e_grat(t, cv):
    img = NAVY.copy()
    w, h = 225, 255; xs = [420, 680, 940]
    for i, (lab, ic, t0) in enumerate([('GRATIFYING', ic_heart, S(30.34)), ('LUCRATIVE', ic_cash, S(30.96)), ('LIFE-CHANGING', ic_up, S(32.26))]):
        card(cv, xs[i] - w / 2, 300, w, h, lab, ic, 'v', prog(t, t0, t0 + .6), prog(t, t0 + .3, t0 + .7))
    block(cv, t, [('WHILE THE BUSINESS', 'k', S(28.30)), ('HAS BEEN', 'h', S(29.32)), ('EXTREMELY', 'y', S(29.88))], 70, 60, 'l', 0.95)
    return img

ROAD = [(140, 640), (330, 560), (520, 610), (700, 470), (880, 520), (1060, 350), (1180, 250)]
def road_path():
    pa = skia.Path(); pa.moveTo(*ROAD[0])
    for i in range(1, len(ROAD)):
        x0, y0 = ROAD[i - 1]; x1, y1 = ROAD[i]; mx = (x0 + x1) / 2
        pa.cubicTo(mx, y0, mx, y1, x1, y1)
    return pa
RP = road_path()
def e_obst(t, cv):
    if t >= S(38.30):  # "was driving me absolutely nuts" -> talking head
        sh = 7 * math.sin(t * 55) * prog(t, S(40.02), S(40.1)) * (1 - prog(t, S(40.1), S(40.45)))
        img = shot(t, 1.0 + 0.03 * ss(prog(t, S(38.2), S(40.5))), (640 + sh, 260)) * (1 - 0.55 * SIDE_L)
        block(cv, t, [('WAS DRIVING ME', 'k', S(38.34)), ('ABSOLUTELY', 'h', S(39.38)), ('NUTS.', 'r', S(40.02))], 70, 380, 'l', 1.1)
        return img
    img = NAVY.copy()
    p = eio_cubic(prog(t, S(33.6), S(34.4)))
    cv.drawPath(trim_path(RP, p), paint((0, 0, 0), 0.5, stroke=34, blur=8))
    cv.drawPath(trim_path(RP, p), paint((70, 78, 110), 1, stroke=28))
    dash = paint(WHITE, 0.6, stroke=4); dash.setPathEffect(skia.DashPathEffect.Make([18, 16], -t * 60))
    cv.drawPath(trim_path(RP, p), dash)
    # start / end pins
    for (x, y), lab, t0, c in [(ROAD[0], 'EBAY', S(37.30), BLUE), (ROAD[-1], 'AMAZON', S(37.70), YEL)]:
        q = eo_back(prog(t, S(33.7) if lab == 'EBAY' else S(34.3), (S(33.7) if lab == 'EBAY' else S(34.3)) + .4))
        if q > 0:
            hl = eo_expo(prog(t, t0, t0 + .25))
            cv.save(); scl(cv, x, y, q * (1 + 0.15 * hl * (1 - prog(t, t0 + .25, t0 + .6))))
            cv.drawCircle(x, y, 26, paint(c, 1)); cv.drawCircle(x, y, 10, paint(NAVY1, 1))
            text(cv, lab, x, y - 40, font('black', 26), c if hl > 0.5 else WHITE, 1, align='c', tr=1); cv.restore()
    # hurdles pop along the road
    pm = skia.PathMeasure(RP, False); L = pm.getLength()
    hur = [(0.18, S(34.14)), (0.33, S(34.54)), (0.48, S(34.90)), (0.62, S(35.38)), (0.76, S(35.98)), (0.88, S(36.34))]
    stop = 0.0
    for f_, t0 in hur:
        q = prog(t, t0, t0 + .45)
        if q <= 0: continue
        pos, tan = pm.getPosTan(L * f_)
        x, y = pos.x(), pos.y()
        s = spring(q * 1.3, 10, 0.4)
        cv.save(); scl(cv, x, y - 10, max(0.01, s))
        cv.drawRRect(rr(x - 34, y - 44, 68, 40, 8), lin(0, y - 44, 0, y, [(250, 92, 84), (200, 40, 40)]))
        for k in range(3): cv.drawRect(skia.Rect(x - 30 + k * 22, y - 44, x - 20 + k * 22, y - 4), paint(WHITE, 0.85))
        cv.drawLine(x - 28, y - 4, x - 28, y + 14, paint((200, 200, 210), 1, stroke=5)); cv.drawLine(x + 28, y - 4, x + 28, y + 14, paint((200, 200, 210), 1, stroke=5))
        cv.restore()
    # runner dot that keeps getting stopped by hurdles
    prog_r = cl((t - S(34.0)) / (S(37.9) - S(34.0)))
    fr = 0.0
    for f_, t0 in hur:
        if t < t0 + 0.6: fr = min(f_ - 0.04, prog_r * 0.95); break
    else: fr = prog_r * 0.95
    if t > S(34.0) and p >= 1:
        pos, _ = pm.getPosTan(L * max(fr, 0.01)); hop = abs(math.sin(t * 9)) * 8
        cv.drawCircle(pos.x(), pos.y() + 6, 13, paint((0, 0, 0), 0.4, blur=4))
        cv.drawCircle(pos.x(), pos.y() - 14 - hop, 16, rad(pos.x() - 5, pos.y() - 20 - hop, 22, [(255, 255, 255), (200, 210, 230)]))
    block(cv, t, [('THE AMOUNT OF', 'k', S(33.48)), ('OBSTACLES', 'r', S(34.14)), ('I ENCOUNTERED EVERY DAY', 'k', S(34.90))], 70, 70, 'l')
    return img

ORDER = [(820, 650), (952, 650), (1084, 650), (886, 536), (1018, 536), (952, 422), (820, 422), (1084, 422), (886, 308), (1018, 308), (952, 194)]
def e_items(t, cv):
    img = NAVY.copy()
    floor_shadow(cv, 940, 660, 560, 60, 0.55)
    for i, (x, y) in enumerate(ORDER):
        t0 = S(41.10) + i * 0.22; q = prog(t, t0, t0 + 0.45)
        if q <= 0: continue
        yy = y - 220 * (1 - eo_back(q, 1.3)) if q < 1 else y
        box3d(cv, x, yy, 66, min(1, q * 3))
    block(cv, t, [('THE MORE ITEMS', 'h', S(41.10)), ("I'D PURCHASE", 'k', S(41.78)), ('ON EBAY', 'b', S(42.50)), ('TO GROW MY AMAZON BUSINESS', 'k', S(43.10))], 70, 230, 'l')
    return img

def e_issues(t, cv):
    img = NAVY.copy()
    sh = 4 * math.sin(t * 60) * prog(t, S(45.1), S(45.3)) * (1 - prog(t, S(45.7), S(46.6)))
    floor_shadow(cv, 940, 660, 560, 60, 0.55)
    for i, (x, y) in enumerate(ORDER): box3d(cv, x + sh * (1 + i % 3), y, 66, 0.55)
    for lab, t0, x, y in [('LATE', S(45.16), 820, 210), ('MISSING', S(45.40), 1080, 300), ('DAMAGED', S(45.62), 860, 430), ('RETURNS', S(45.96), 1100, 540), ('WRONG ITEM', S(46.16), 880, 620)]:
        warn_tag(cv, x, y, 250 if len(lab) < 9 else 300, lab, prog(t, t0, t0 + 0.5))
    block(cv, t, [('THE MORE', 'k', S(44.62)), ('ISSUES', 'r', S(45.16)), ("I'D ENCOUNTER.", 'h', S(46.16))], 70, 230, 'l')
    return img

def e_guess(t, cv):
    img = shot(t, 1.04 + 0.03 * ss(prog(t, S(46.8), S(47.6))), (600, 260)) * (1 - 0.55 * SIDE_L)
    block(cv, t, [('AND', 'k', S(46.90)), ('GUESS WHAT?', 'h', S(47.10))], 70, 470, 'l')
    return img

def e_fault(t, cv):
    t1 = S(48.20)
    shk = 2.5 * math.exp(-max(t - t1, 0) * 10) * math.sin((t - t1) * 70) if t > t1 else 0
    img = talk(t, 1.10 + 0.025 * ss(prog(t, S(47.7), S(49.6))), (420 + shk, 220))
    block(cv, t, [('IT WAS', 'k', S(47.84))], 1200, 160, 'r')
    q = prog(t, t1, t1 + 0.45)
    if q > 0:
        n = int(round(100 * eo_cubic(q)))
        cv.save(); scl(cv, 1200, 300, 0.7 + 0.3 * spring(prog(t, t1, t1 + .7) * 1.3))
        text(cv, f'{n}%', 1200, 330, font('black', 150), YEL, eo_expo(cl(q * 5)), align='r', tr=-4); cv.restore()
    block(cv, t, [('MY FAULT.', 'r', S(48.92))], 1200, 360, 'r')
    return img

def e_nosys(t, cv):
    if t >= S(51.15):   # "...to handle the various nuances to this specific E2A flipping model."
        img = talk(t, 1.10 + 0.03 * ss(prog(t, S(51.1), S(55.3))), (430, 220))
        block(cv, t, [('TO HANDLE THE VARIOUS', 'k', S(51.20)), ('NUANCES', 'h', S(52.32)), ('OF THIS SPECIFIC', 'k', S(52.80)), ('E2A FLIPPING', 'b', S(53.82)), ('MODEL.', 'b', S(54.88))], 1200, 160, 'r')
        q = eo_back(prog(t, S(53.9), S(54.3)))
        if q > 0:  # tiny ebay -> amazon chip
            cv.save(); scl(cv, 1020, 600, q)
            cv.drawRRect(rr(850, 570, 350, 62, 31), paint((10, 12, 28), 0.85))
            text(cv, 'EBAY', 905, 612, font('black', 26), BLUE, 1, align='c'); text(cv, 'AMAZON', 1120, 612, font('black', 26), YEL, 1, align='c')
            pa = skia.Path(); pa.moveTo(965, 601); pa.lineTo(1040, 601); cv.drawPath(trim_path(pa, eo_cubic(prog(t, S(54.1), S(54.5)))), paint(WHITE, 0.8, stroke=4))
            cv.restore()
        return img
    img = NAVY.copy()
    q = eo_back(prog(t, S(49.86), S(49.86) + .5), 1.3)
    if q > 0:
        x, y, w, h = 790, 110 + 60 * (1 - q), 360, 470; a = min(1, q * 2)
        cv.drawRRect(rr(x + 8, y + 24, w, h, 22), paint((0, 0, 0), 0.5 * a, blur=22))
        cv.drawRRect(rr(x, y, w, h, 22), lin(x, y, x, y + h, [(252, 250, 246), (226, 222, 214)], a=a))
        cv.drawRRect(rr(x + w / 2 - 70, y - 22, 140, 50, 12), lin(0, y - 22, 0, y + 28, [(120, 124, 140), (80, 84, 100)], a=a))
        text(cv, 'SYSTEM', x + 40, y + 80, font('black', 34), (30, 30, 34), a)
        for i, (lab, ic) in enumerate([('TRACKING', ic_truck), ('DELIVERY', ic_box), ('RETURNS', ic_cart)]):
            yy = y + 150 + i * 100
            cv.drawRRect(rr(x + 40, yy - 30, 50, 50, 10), paint((60, 60, 70), a, stroke=4))
            text(cv, lab, x + 112, yy + 8, font('xb', 30), (60, 60, 66), a)
            qx = prog(t, S(50.60) + i * 0.12, S(50.60) + .32 + i * 0.12)
            if qx > 0:
                pa = skia.Path(); cx, cy = x + 65, yy - 5
                pa.moveTo(cx - 16, cy - 16); pa.lineTo(cx + 16, cy + 16); pa.moveTo(cx + 16, cy - 16); pa.lineTo(cx - 16, cy + 16)
                cv.drawPath(trim_path(pa, eo_cubic(qx)), paint(RED, a, stroke=7))
    block(cv, t, [('I LITERALLY HAD', 'k', S(49.84)), ('NO SYSTEM', 'r', S(50.60))], 70, 270, 'l', 1.15)
    return img

ROUTE = skia.Path(); ROUTE.moveTo(560, 560); ROUTE.cubicTo(700, 380, 900, 640, 1080, 470)
def e_track(t, cv):
    img = NAVY.copy()
    qa = eo_back(prog(t, S(55.66), S(55.66) + .5))
    # warehouse pile (left) and house (right)
    if qa > 0:
        cv.save(); scl(cv, 820, 520, 0.7 + 0.3 * qa)
        floor_shadow(cv, 540, 600, 260, 44, 0.5)
        box3d(cv, 505, 600, 50); box3d(cv, 592, 600, 50); box3d(cv, 548, 524, 50)
        p = eio_cubic(prog(t, S(56.4), S(57.2)))
        dash = paint(WHITE, 0.55, stroke=5); dash.setPathEffect(skia.DashPathEffect.Make([16, 14], -t * 50))
        cv.drawPath(trim_path(ROUTE, p), dash)
        house(cv, 1110, 500, 70)
        cv.restore()
    # truck drives, stalls halfway with a question mark
    pm = skia.PathMeasure(ROUTE, False); L = pm.getLength()
    tp = 0.55 * eio_cubic(prog(t, S(56.8), S(58.4)))
    if t > S(56.8):
        pos, tan = pm.getPosTan(L * max(tp, 0.01)); x, y = pos.x(), pos.y()
        cv.save(); scl(cv, 820, 520, 0.7 + 0.3 * qa)
        bob = 2 * math.sin(t * 20) * (1 - prog(t, S(58.2), S(58.5)))
        cv.drawOval(skia.Rect(x - 60, y + 8, x + 60, y + 26), paint((0, 0, 0), 0.45, blur=6))
        cv.drawRRect(rr(x - 62, y - 70 + bob, 82, 64, 8), lin(0, y - 70, 0, y, [(250, 250, 248), (210, 214, 222)]))
        cv.drawRRect(rr(x + 20, y - 50 + bob, 44, 44, 8), lin(0, y - 50, 0, y, [(92, 190, 250), (60, 140, 220)]))
        cv.drawRect(skia.Rect(x + 30, y - 44 + bob, x + 56, y - 28 + bob), paint((220, 240, 255), 0.9))
        for wx in (x - 40, x + 40): cv.drawCircle(wx, y - 2, 13, paint((30, 32, 40), 1)); cv.drawCircle(wx, y - 2, 5, paint((160, 164, 176), 1))
        cv.restore()
        qq = prog(t, S(58.66), S(58.66) + .5)
        if qq > 0:
            sx, sy = 820 + (x - 820) * (0.7 + 0.3 * qa), 520 + (y - 520) * (0.7 + 0.3 * qa)
            s = spring(qq * 1.3, 10, 0.4); cv.save(); scl(cv, sx, sy - 140, s)
            cv.drawCircle(sx, sy - 140, 44, paint(YEL, 1)); text(cv, '?', sx, sy - 120, font('black', 60), NAVY1, 1, align='c'); cv.restore()
    # status card
    q2 = prog(t, S(59.30), S(59.30) + .5)
    if q2 > 0:
        s = 0.6 + 0.4 * spring(q2 * 1.3); cv.save(); scl(cv, 1010, 150, s)
        cv.drawRRect(rr(840, 110, 340, 84, 18), paint((0, 0, 0), 0.5, blur=14))
        cv.drawRRect(rr(840, 100, 340, 84, 18), lin(0, 100, 0, 184, [(252, 250, 246), (226, 222, 214)]))
        text(cv, 'DELIVERY STATUS', 866, 134, font('xb', 20), (90, 90, 96), 1, tr=2)
        blink = 0.55 + 0.45 * abs(math.sin(t * 5))
        cv.drawCircle(874, 160, 8, paint(RED, blink)); text(cv, 'UNKNOWN', 892, 170, font('black', 30), RED, 1)
        cv.restore()
    if t < S(58.10):
        block(cv, t, [('I HAD NO SYSTEM', 'k', S(55.70)), ('TO TRACK', 'h', S(56.80)), ('MY EBAY PURCHASES', 'b', S(57.16))], 70, 120, 'l', 1.0, out=S(58.10))
    else:
        block(cv, t, [('TO KNOW IF THEY WERE', 'k', S(58.14)), ('ACTUALLY DELIVERED', 'h', S(58.66)), ('SUCCESSFULLY?', 'y', S(60.20))], 70, 120, 'l', 1.0)
    return img

SCENES = [(S(0.75), e_months), (S(2.28), e_boxes), (S(6.42), e_flip), (S(8.08), e_six), (S(10.77), e_best), (S(12.01), e_home),
          (S(17.10), e_choice), (S(19.11), e_dream), (S(21.46), e_forme), (S(22.53), e_however), (S(25.33), e_sun),
          (S(28.29), e_grat), (S(33.38), e_obst), (S(41.04), e_items), (S(44.52), e_issues), (S(46.85), e_guess),
          (S(47.76), e_fault), (S(49.82), e_nosys), (S(55.63), e_track)]
SCENES[0] = (0.0, e_months)
BOUNDS = [a for a, _ in SCENES[1:]] + [S(38.30), S(13.55), S(51.15)]

CL = Layer(OW, OH)
def render_scene(fn, t, lock=None):
    global SEGLOCK
    SEGLOCK = lock
    CL.clear(); cv = CL.c; cv.save(); cv.scale(K, K)
    img = fn(t, cv); cv.restore(); SEGLOCK = None
    return over(img, CL.get())

def fn_at(t):
    fn = SCENES[0][1]
    for a, f_ in SCENES:
        if t >= a - 1e-6: fn = f_
    return fn

XD = 0.22   # dissolve length (s), centred on the cut, using real footage handles on both sides
EDGES = [s['out_in'] for s in EDL[1:]]
def edl_pair(b):
    k = min(range(len(EDGES)), key=lambda i: abs(EDGES[i] - b))
    if abs(EDGES[k] - b) < 0.06: return EDL[k], EDL[k + 1]
    return None, None
INTERNAL = [S(38.30), S(13.55), S(51.15)]
_frozen = {}
def edited(t, fi):
    img = None
    for k in range(1, len(SCENES)):
        b = SCENES[k][0]
        if abs(t - b) < XD / 2:
            A, B = edl_pair(b)
            w = ss((t - (b - XD / 2)) / XD)
            ia = render_scene(SCENES[k - 1][1], t, A); ib = render_scene(SCENES[k][1], t, B)
            img = ia * (1 - w) + ib * w; break
    if img is None:
        for b in INTERNAL:
            if 0 <= t - b < XD:
                if b not in _frozen: _frozen[b] = render_scene(fn_at(b - 1 / FPS), b - 1 / FPS)
                w = ss((t - b) / XD); img = _frozen[b] * (1 - w) + render_scene(fn_at(t), t) * w; break
    if img is None: img = render_scene(fn_at(t), t)
    return np.clip(img + GRAIN[fi % len(GRAIN)] * 0.016, 0, 1)

def frame(t, fi):
    img = edited(t, fi)
    if t < 0.12: img = img * eo_cubic(prog(t, 0, 0.12))
    if t > T_TOTAL - 0.3: img = img * (1 - eo_cubic(prog(t, T_TOTAL - 0.3, T_TOTAL)))
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)

if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'still':
        out = os.environ.get('SD', 'stills'); os.makedirs(out, exist_ok=True)
        for ts in sys.argv[2:]:
            t = float(ts); cv2.imwrite(f'{out}/f_{t:05.2f}.jpg', cv2.cvtColor(frame(t, int(t * FPS)), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 88])
    elif mode == 'seg':
        n0, n1, outp = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
        pr = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{OW}x{OH}', '-r', '30000/1001',
                               '-i', '-', '-c:v', 'libx264', '-crf', '12', '-preset', 'medium', '-pix_fmt', 'yuv420p', outp], stdin=subprocess.PIPE)
        for n in range(n0, n1): pr.stdin.write(frame(n / FPS, n).tobytes())
        pr.stdin.close(); pr.wait(); print('ok', outp)
