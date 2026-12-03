import sys, os, math, subprocess
import eng3 as E
from eng3 import *

T_END = 22.44
T_TOTAL = 22.94
NFR = int(round(T_TOTAL * FPS))

# ---------------- static plates ----------------
def make_paper():
    L = Layer(); cv = L.c
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeRadial(skia.Point(W * 0.5, H * 0.32), H * 0.9,
                [ci((246, 245, 243)), ci((226, 225, 222))]))
    cv.drawRect(skia.Rect(0, 0, W, H), p)
    g = 90; ox = (W % g) / 2
    for i in range(-1, W // g + 2):
        x = ox + i * g; cv.drawLine(x, 0, x, H, paint((180, 180, 178), 0.55, stroke=1.4, cap=False))
    for j in range(0, H // g + 2):
        y = j * g + 20; cv.drawLine(0, y, W, y, paint((180, 180, 178), 0.55, stroke=1.4, cap=False))
    # crop marks
    for (x, y, sx, sy) in [(70, 120, 1, 1), (W - 70, 120, -1, 1), (70, H - 160, 1, -1), (W - 70, H - 160, -1, -1)]:
        cv.drawLine(x, y, x + 46 * sx, y, paint((30, 30, 30), 0.9, stroke=3, cap=False))
        cv.drawLine(x, y, x, y + 46 * sy, paint((30, 30, 30), 0.9, stroke=3, cap=False))
    # barcode strip right edge
    r = np.random.default_rng(3); y = 300
    while y < 520:
        h = r.integers(2, 7); cv.drawRect(skia.Rect(W - 52, y, W - 30, y + h), paint((25, 25, 25), 0.85)); y += h + r.integers(2, 6)
    # vertical micro type left edge
    cv.save(); cv.translate(46, 520); cv.rotate(-90)
    draw_text(cv, 'RESELL  ·  LOG  ·  12MO', 0, 0, font('med', 20), (40, 40, 40), 0.75, track=4)
    cv.restore()
    return L.get()[..., :3]
PAPER_IMG = make_paper()

def make_fence():
    L = Layer(); cv = L.c
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeRadial(skia.Point(W * 0.5, H * 0.36), H * 0.75,
                [ci((92, 92, 94)), ci((34, 34, 36)), ci((10, 10, 11))], [0, 0.55, 1]))
    cv.drawRect(skia.Rect(0, 0, W, H), p)
    s = 74
    for k in range(-40, 40):
        # diagonal wires (two directions) slightly wavy
        pa = skia.Path(); pb = skia.Path()
        x0 = k * s
        pa.moveTo(x0, -20); pb.moveTo(x0, -20)
        for yy in range(0, H + 80, 37):
            wob = 5 if (yy // 37) % 2 else -5
            pa.lineTo(x0 + yy * 0.62 + wob, yy); pb.lineTo(x0 - yy * 0.62 + wob, yy)
        for P in (pa, pb):
            cv.drawPath(P, paint((0, 0, 0), 0.55, stroke=7, blur=3))
            cv.drawPath(P, paint((150, 150, 152), 0.80, stroke=3.2))
            cv.drawPath(P, paint((230, 230, 232), 0.35, stroke=1.0))
    img = L.get()[..., :3]
    img = cv2.GaussianBlur(img, (0, 0), 1.6)  # depth of field
    yy_, xx_ = np.mgrid[0:H, 0:W].astype(np.float32)
    spot = np.exp(-(((xx_ / W - 0.5) * 1.2) ** 2 + ((yy_ / H - 0.33)) ** 2) / 0.12)[..., None]
    return img * (0.35 + 0.75 * spot)
FENCE_IMG = make_fence()

def make_leak():
    yy_, xx_ = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx_ / W - 0.85) * 1.1) ** 2 + ((yy_ / H - 0.25) * 0.8) ** 2)
    a = np.clip(1.2 - d * 1.3, 0, 1)
    c0 = np.array([1.0, 0.86, 0.35]); c1 = np.array([1.0, 0.36, 0.05]); c2 = np.array([0.85, 0.06, 0.04])
    t = np.clip(d * 1.6, 0, 1)[..., None]
    img = np.where(t < 0.5, c0 * (1 - t * 2) + c1 * t * 2, c1 * (2 - t * 2) + c2 * (t * 2 - 1))
    return (img * (0.35 + 0.65 * a[..., None])).astype(np.float32)
LEAK = make_leak()
BOTTOM = np.clip((np.arange(H, dtype=np.float32) - 1080) / 620, 0, 1)[:, None, None] ** 1.3  # dark fade for cutouts

# ---------------- type helpers ----------------
STY = {'l': ('light', 64, WHITE, -1.2), 'r': ('serif', 82, RED, 0), 'w': ('serif', 82, WHITE, 0),
       'lk': ('light', 64, (25, 25, 25), -1.2)}
def words_line(cv, t, items, cx, y, size=1.0, out_t=None, shadow=True):
    """items: [(text, t0, style)]  -> per-word blur/rise reveal, centered"""
    fs = []
    for tx, t0, st in items:
        nm, sz, c, tr = STY[st]; fs.append((font(nm, sz * size), c, tr))
    gap = 18 * size
    ws = [text_w(tx, f, tr) for (tx, _, _), (f, c, tr) in zip(items, fs)]
    x = cx - (sum(ws) + gap * (len(ws) - 1)) / 2
    oa = 1.0 if out_t is None else 1 - eo_cubic(prog(t, out_t - 0.08, out_t))
    for (tx, t0, st), (f, c, tr), w in zip(items, fs, ws):
        q = eo_expo(prog(t, t0 - 0.05, t0 + 0.20))
        if q > 0.002 and oa > 0.002:
            yo = y + (1 - q) * 22 * size
            if shadow:
                draw_text(cv, tx, x, yo + 3, f, (0, 0, 0), 0.55 * q * oa, track=tr, blur=9)
            if st == 'r':
                draw_text(cv, tx, x, yo, f, RED, 0.45 * q * oa, track=tr, blur=14)
            draw_text(cv, tx, x, yo, f, c, q * oa, track=tr, blur=(1 - q) * 8)
        x += w + gap

def glow_text(cv, s, x, y, f, c, a, align='c', glow=1.0, track=0.0):
    if a <= 0.003: return
    draw_text(cv, s, x, y, f, c, 0.55 * a * glow, align=align, blur=30, track=track)
    draw_text(cv, s, x, y, f, c, 0.6 * a * glow, align=align, blur=10, track=track)
    # subtle top-light gradient fill
    w = text_w(s, f, track); x0 = x - w / 2 if align == 'c' else x
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, y - f.getSize() * 0.75), skia.Point(0, y)],
                [ci((255, 92, 76), a), ci(c, a)]))
    draw_text(cv, s, x0, y, f, c, a, track=track, p=p)

def pop_scale(cv, cx, cy, s):
    cv.translate(cx, cy); cv.scale(s, s); cv.translate(-cx, -cy)

def badge(cv, x, y, r, q, kind='x'):
    if q <= 0: return
    s = 0.2 + 0.8 * spring(q * 1.0, 9, 0.38)
    cv.save(); pop_scale(cv, x, y, s)
    cv.drawCircle(x, y + 4, r, paint((0, 0, 0), 0.45, blur=10))
    cv.drawCircle(x, y, r, paint(WHITE, 1))
    cv.drawCircle(x, y, r * 0.8, paint(RED, 1))
    pa = skia.Path()
    if kind == 'x':
        pa.moveTo(x - r * .32, y - r * .32); pa.lineTo(x + r * .32, y + r * .32)
        pa.moveTo(x + r * .32, y - r * .32); pa.lineTo(x - r * .32, y + r * .32)
    else:
        pa.moveTo(x - r * .35, y + r * .02); pa.lineTo(x - r * .08, y + r * .3); pa.lineTo(x + r * .4, y - r * .3)
    cv.drawPath(trim_path(pa, 0, eo_cubic(cl(q * 2.2))), paint(WHITE, 1, stroke=r * 0.17))
    cv.restore()

# ---------------- compositing helpers ----------------
def cutout(t, base, scale, head, mode='bw', dark=1.0, shadow=True):
    fr, mt = speaker(t, scale, head, mode, matte=True, fit=False)
    m = mt[..., None]
    if shadow:
        sh = cv2.GaussianBlur(np.roll(mt, (18, 10), (0, 1)), (0, 0), 16)[..., None]
        base = base * (1 - 0.35 * sh)
    return base * (1 - m) + fr * dark * m, mt

def behind(img, Lb, mt):
    Lb_ = Lb.get(); Lb_[..., 3] *= (1 - mt) if mt is not None else 1
    return over(img, Lb_)

# ---------------- icons ----------------
def icon_cart(cv, x, y, s, c, a):
    pa = skia.Path(); pa.moveTo(x - s * .55, y - s * .42); pa.lineTo(x - s * .38, y - s * .42); pa.lineTo(x - s * .22, y + s * .2)
    pa.lineTo(x + s * .42, y + s * .2); pa.lineTo(x + s * .52, y - s * .25); pa.lineTo(x - s * .32, y - s * .25)
    cv.drawPath(pa, paint(c, a, stroke=s * .1))
    cv.drawCircle(x - s * .14, y + s * .42, s * .08, paint(c, a)); cv.drawCircle(x + s * .34, y + s * .42, s * .08, paint(c, a))
def icon_box(cv, x, y, s, c, a):
    pa = skia.Path(); pts = [(0, -.5), (.48, -.25), (.48, .3), (0, .55), (-.48, .3), (-.48, -.25)]
    pa.moveTo(x + pts[0][0] * s, y + pts[0][1] * s)
    for px, py in pts[1:]: pa.lineTo(x + px * s, y + py * s)
    pa.close(); pa.moveTo(x - .48 * s, y - .25 * s); pa.lineTo(x, y); pa.lineTo(x + .48 * s, y - .25 * s); pa.moveTo(x, y); pa.lineTo(x, y + .55 * s)
    cv.drawPath(pa, paint(c, a, stroke=s * .09))
def icon_cash(cv, x, y, s, c, a):
    cv.drawCircle(x, y, s * .5, paint(c, a, stroke=s * .09))
    draw_text(cv, '$', x, y + s * .25, font('sb', s * .7), c, a, align='c')

def cursor(cv, x, y, a, press=0.0):
    s = 1.0 - 0.15 * press
    pts = [(0, 0), (0, 56), (14, 43), (24, 66), (34, 61), (24, 39), (43, 39)]
    pa = skia.Path(); pa.moveTo(x, y)
    for px, py in pts[1:]: pa.lineTo(x + px * s, y + py * s)
    pa.close()
    cv.drawPath(pa, paint((0, 0, 0), 0.45 * a, blur=6))
    cv.drawPath(pa, paint(WHITE, a)); cv.drawPath(pa, paint((10, 10, 10), a, stroke=3.2))

# ============================================================
#                         SCENES
# ============================================================
def sc_hook(t, Lb, Lf):
    # punch-in open + second punch on "12"
    s = 1.22 - 0.12 * eo_expo(prog(t, 0, 0.35)) + 0.06 * eo_expo(prog(t, 0.61, 0.75)) + 0.03 * prog(t, 0.7, 1.38)
    fr, mt = speaker(t, s, (540, 760), 'noir', matte=True)
    img = fr
    cv = Lb.c
    f = font('anton', 330)
    for word, t0, y in [('THE LAST', 0.04, 560)]:
        q = eo_expo(prog(t, t0, t0 + 0.26))
        if q <= 0: continue
        cv.save(); pop_scale(cv, 540, y - 150, 1.0 + 0.35 * (1 - q))
        draw_text(cv, word, 540, y, f, WHITE, q, align='c', blur=(1 - q) * 14, track=-4)
        cv.restore()
    img = behind(img * (1 - 0.25 * eo_cubic(prog(t, 0.0, 0.3))), Lb, mt)
    # front: small label + red serif 'months' with swoosh
    cv = Lf.c
    q = eo_expo(prog(t, 0.58, 0.78))
    if q > 0:
        cv.save(); pop_scale(cv, 540, 1290, 0.85 + 0.15 * spring(prog(t, 0.58, 1.1) * 1.6, 9, 0.45))
        f2 = font('serif', 205)
        draw_text(cv, '12 months', 540, 1360, f2, (0, 0, 0), 0.5 * q, align='c', blur=16)
        glow_text(cv, '12 months', 540, 1360, f2, RED, q, glow=0.7)
        cv.drawCircle(300, 1150, 12, paint(RED, q))
        draw_text(cv, 'over', 324, 1162, font('med', 40), WHITE, q, track=0)
        sw = skia.Path(); sw.moveTo(250, 1440); sw.cubicTo(430, 1520, 700, 1500, 860, 1390)
        pr = eo_cubic(prog(t, 0.70, 1.05))
        cv.drawPath(trim_path(sw, 0, pr), paint(WHITE, 0.95, stroke=10))
        if pr > 0.96:
            ah = skia.Path(); ah.moveTo(820, 1385); ah.lineTo(866, 1386); ah.lineTo(850, 1430)
            cv.drawPath(ah, paint(WHITE, 0.95, stroke=10))
        cv.restore()
    return img

NUMS = [f'{k:,}' for k in range(1000, 12001, 1000)]
def sc_count(t, Lb, Lf):
    lt = t - 1.38
    s = 1.12 + 0.06 * prog(t, 1.38, 5.26) + 0.05 * eo_back(prog(t, 2.35, 2.6))
    hy = 760
    if t >= 3.20: s += 0.22; hy = 700   # jump-zoom on 'physical products'
    img, mt = cutout(t, PAPER_IMG.copy(), s, (540, hy))
    img = img * (1 - 0.93 * BOTTOM)
    cv = Lf.c
    # pill slider
    q = spring(prog(t, 1.40, 2.2) * 1.4, 9, 0.5); qa = eo_expo(prog(t, 1.40, 1.6))
    if qa > 0:
        cx, cy, pw, ph = 540, 300, 820, 104
        cv.save(); pop_scale(cv, cx, cy, 0.6 + 0.4 * q)
        rrect(cv, cx - pw / 2 + 6, cy - ph / 2 + 14, pw, ph, ph / 2, (120, 0, 0), 0.45 * qa, blur=16)
        p = skia.Paint(AntiAlias=True)
        p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, cy - ph / 2), skia.Point(0, cy + ph / 2)],
                    [ci((246, 60, 48), qa), ci((198, 20, 14), qa)]))
        cv.drawRRect(skia.RRect.MakeRectXY(skia.Rect(cx - pw / 2, cy - ph / 2, cx + pw / 2, cy + ph / 2), ph / 2, ph / 2), p)
        rrect(cv, cx - pw / 2 + 2, cy - ph / 2 + 2, pw - 4, ph - 4, ph / 2, (255, 160, 150), 0.5 * qa, stroke=2)
        cv.save(); cv.clipRRect(skia.RRect.MakeRectXY(skia.Rect(cx - pw / 2 + 30, cy - ph / 2, cx + pw / 2 - 30, cy + ph / 2), 40, 40), doAntiAlias=True)
        pos = 11 * eio_cubic(prog(t, 1.45, 2.95))
        sp = 205
        for i, n in enumerate(NUMS):
            dx = (i - pos) * sp
            if abs(dx) > pw: continue
            k = cl(1 - abs(dx) / (sp * 2.3))
            f = font('sb' if abs(dx) < sp / 2 else 'med', 46 + 10 * cl(1 - abs(dx) / sp))
            draw_text(cv, n, cx + dx, cy + 17, f, WHITE, qa * (0.25 + 0.75 * k), align='c')
            if i < len(NUMS) - 1:
                cv.drawCircle(cx + dx + sp / 2, cy, 4, paint(WHITE, qa * 0.5 * k))
        cv.restore(); cv.restore()
        draw_text(cv, 'UNITS SOURCED  ·  LAST 12 MONTHS', 540, 400, font('sb', 24), (40, 40, 40), qa * 0.8, align='c', track=5)
    # captions
    if t < 3.18:
        words_line(cv, t, [("i've", 1.39, 'l'), ('purchased', 1.63, 'l'), ('more', 1.85, 'l'), ('than', 2.13, 'l')], 540, 1440, out_t=3.18)
        words_line(cv, t, [('12,000', 2.37, 'r'), ('products', 2.80, 'w')], 540, 1550, 1.25, out_t=3.18)
    else:
        words_line(cv, t, [('physical', 3.23, 'l'), ('products', 3.71, 'l'), ('from', 4.13, 'l')], 540, 1440)
        words_line(cv, t, [('eBay.com', 4.35, 'r')], 540, 1550, 1.25)
    return img

ROWS = [(icon_cart, 'buy on eBay'), (icon_box, 'resell on Amazon'), (icon_cash, 'keep the profit')]
def sc_list(t, Lb, Lf):
    s = 2.3 + 0.18 * prog(t, 5.26, 7.45)
    fr, _ = speaker(t, s, (600, 760), 'bw', anchor=(700, 175))
    img = fr * 0.62
    img = cv2.GaussianBlur(img, (0, 0), 2.2) if True else img
    img = img * (1 - 0.55 * BOTTOM)
    cv = Lf.c
    x0, y0, rh = 200, 1060, 104
    sel = 0 + eo_back(prog(t, 6.45, 6.75), 1.3) + eo_back(prog(t, 7.08, 7.36), 1.3)
    qs = eo_expo(prog(t, 5.30, 5.55))
    # selector pill
    if qs > 0:
        sy = y0 + sel * rh
        sw_ = 470 + 120 * cl(sel - 0) * (1 if sel < 1.5 else 0.6)
        rrect(cv, x0 - 40 + 4, sy - 46 + 12, sw_, 92, 46, (90, 0, 0), 0.6 * qs, blur=14)
        p = skia.Paint(AntiAlias=True)
        p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, sy - 46), skia.Point(0, sy + 46)], [ci((248, 64, 50), qs), ci((196, 18, 12), qs)]))
        cv.drawRRect(skia.RRect.MakeRectXY(skia.Rect(x0 - 40, sy - 46, x0 - 40 + sw_ * qs, sy + 46), 46, 46), p)
    for i, (ic, label) in enumerate(ROWS):
        q = eo_expo(prog(t, 5.30 + i * 0.07, 5.62 + i * 0.07))
        if q <= 0: continue
        on = cl(1 - abs(sel - i))
        a = q * (0.42 + 0.58 * on)
        y = y0 + i * rh + (1 - q) * 30
        ic(cv, x0 + 12, y, 44, WHITE, a)
        draw_text(cv, label, x0 + 62, y + 17, font('med' if on > 0.5 else 'light', 50), WHITE, a, track=-0.5)
    # header
    qh = eo_expo(prog(t, 5.30, 5.6))
    draw_text(cv, 'THE PLAYBOOK', x0 - 30, y0 - 110, font('sb', 26), RED, qh, track=6)
    cv.drawLine(x0 - 30, y0 - 92, x0 - 30 + 420 * eo_expo(prog(t, 5.35, 5.9)), y0 - 92, paint(WHITE, 0.35 * qh, stroke=2, cap=False))
    return img

def sc_six(t, Lb, Lf):
    s = 1.34 + 0.05 * prog(t, 7.45, 9.38) + 0.05 * eo_expo(prog(t, 7.57, 7.7))
    fr, mt = speaker(t, s, (540, 700), 'noir', matte=True)
    img = fr * (1 - 0.6 * BOTTOM)
    cv = Lf.c
    words_line(cv, t, [('for', 7.40, 'l'), ('more', 7.45, 'l'), ('than', 7.48, 'l')], 540, 1250)
    q = prog(t, 7.57, 8.05)
    if q > 0:
        v = int(round(100 * eo_cubic(q)))
        txt = f'${v}K' + ('+' if q >= 1 else '')
        sc = 0.75 + 0.25 * spring(prog(t, 7.57, 8.4) * 1.5, 10, 0.42)
        cv.save(); pop_scale(cv, 540, 1380, sc)
        f = font('black_i', 250)
        draw_text(cv, txt, 540, 1470, f, (0, 0, 0), 0.6, align='c', blur=20)
        glow_text(cv, txt, 540, 1470, f, RED, eo_expo(cl(q * 4)), glow=1.0, track=-6)
        cv.restore()
    words_line(cv, t, [('in', 8.29, 'l'), ('pure', 8.55, 'l'), ('profit.', 8.85, 'r')], 540, 1620, 1.05)
    return img

def dialog(cv, t, cx, cy, qa, qs, state, press, shake=0.0):
    if qa <= 0: return
    w, h = 820, 270
    cv.save(); cv.translate(shake, 0); pop_scale(cv, cx, cy, 0.8 + 0.2 * qs)
    x, y = cx - w / 2, cy - h / 2
    rrect(cv, x + 8, y + 26, w, h, 34, (110, 0, 0), 0.55 * qa, blur=26)
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeLinear([skia.Point(0, y), skia.Point(0, y + h)], [ci((250, 58, 46), qa), ci((200, 16, 12), qa)]))
    cv.drawRRect(skia.RRect.MakeRectXY(skia.Rect(x, y, x + w, y + h), 34, 34), p)
    rrect(cv, x + 2, y + 2, w - 4, h - 4, 32, (255, 170, 160), 0.55 * qa, stroke=2.5)
    if state == 'ask':
        draw_text(cv, 'Too good to be true?', x + 44, y + 74, font('sb', 46), WHITE, qa)
        draw_text(cv, 'This action may have side effects', x + 44, y + 120, font('reg', 32), WHITE, 0.82 * qa)
        bw_, bh = 350, 80; by = y + h - bh - 30
        cs = 1 - 0.07 * press
        cv.save(); pop_scale(cv, x + 44 + bw_ / 2, by + bh / 2, cs)
        rrect(cv, x + 44, by, bw_, bh, 40, WHITE, qa)
        draw_text(cv, 'Confirm', x + 44 + bw_ / 2, by + 52, font('sb', 34), (200, 18, 12), qa, align='c')
        cv.restore()
        rrect(cv, x + w - 44 - bw_, by, bw_, bh, 40, WHITE, 0.95 * qa, stroke=3)
        draw_text(cv, 'Cancel', x + w - 44 - bw_ / 2, by + 52, font('sb', 34), WHITE, qa, align='c')
    else:
        # warning state
        tx, ty = x + 80, y + 108
        tri = skia.Path(); tri.moveTo(tx, ty - 44); tri.lineTo(tx + 46, ty + 36); tri.lineTo(tx - 46, ty + 36); tri.close()
        cv.drawPath(tri, paint(WHITE, qa, stroke=7))
        draw_text(cv, '!', tx, ty + 26, font('black', 52), WHITE, qa, align='c')
        draw_text(cv, 'Not so fast.', x + 160, y + 96, font('sb', 50), WHITE, qa)
        draw_text(cv, 'It hasn\'t been all sunshine', x + 160, y + 144, font('reg', 32), WHITE, 0.85 * qa)
        rrect(cv, x + 44, y + h - 92, w - 88, 14, 7, (120, 0, 0), qa)
        rrect(cv, x + 44, y + h - 92, (w - 88) * eo_expo(prog(t, 11.2, 11.7)) * 0.86, 14, 7, WHITE, qa)
        draw_text(cv, 'ERR_UNEXPECTED_PROBLEMS', x + 44, y + h - 36, font('sb', 22), WHITE, 0.75 * qa, track=3)
    cv.restore()

def sc_dream(t, Lb, Lf):
    b = cam_b(t)
    if not b:
        s = 1.06 + 0.04 * prog(t, 9.38, 11.14)
        img, mt = cutout(t, PAPER_IMG.copy(), s, (520, 980))
    else:
        s = 1.02 + 0.03 * prog(t, 11.14, 11.8)
        img, mt = cutout(t, PAPER_IMG.copy(), s * 0.84, (700, 1000))
    img = img * (1 - 0.9 * BOTTOM)
    cv = Lf.c
    qa = eo_expo(prog(t, 9.42, 9.62)); qs = spring(prog(t, 9.42, 10.2) * 1.4, 10, 0.45)
    press = math.sin(math.pi * prog(t, 10.78, 10.98))
    if t < 11.14:
        dialog(cv, t, 540, 420, qa, qs, 'ask', press)
        # cursor path
        qc = eio_cubic(prog(t, 9.95, 10.70))
        if t > 9.9:
            cx = lerp(980, 300, qc) + 30 * math.sin(qc * math.pi); cy = lerp(1000, 485, qc)
            cursor(cv, cx, cy, eo_expo(prog(t, 9.9, 10.05)), press)
            if t > 10.8:
                rq = prog(t, 10.8, 11.1)
                cv.drawCircle(cx, cy, 20 + 70 * eo_cubic(rq), paint(WHITE, 0.8 * (1 - rq), stroke=4))
        words_line(cv, t, [('sounds', 9.49, 'l'), ('like', 9.73, 'l'), ('a', 9.93, 'l')], 540, 1490)
        words_line(cv, t, [('dream', 10.07, 'r'), ('come', 10.21, 'r'), ('true,', 10.47, 'r'), ('right?', 10.75, 'w')], 540, 1600, 1.1)
    else:
        lt = t - 11.14
        shake = 26 * math.exp(-lt * 9) * math.sin(lt * 70)
        dialog(cv, t, 540, 420, 1, 1, 'warn', 0, shake)
        q = eo_expo(prog(t, 11.2, 11.4))
        cv.save(); pop_scale(cv, 540, 1420, 0.8 + 0.2 * spring(prog(t, 11.2, 11.7) * 1.5, 10, 0.45))
        f = font('serif_i', 190)
        draw_text(cv, 'however,', 540, 1480, f, (0, 0, 0), 0.5 * q, align='c', blur=16)
        glow_text(cv, 'however,', 540, 1480, f, RED, q, glow=0.6)
        cv.restore()
    return img

def sc_sunshine(t, Lb, Lf):
    s = 1.38 + 0.08 * prog(t, 11.80, 14.76) + 0.05 * eo_expo(prog(t, 13.47, 13.6))
    fr, mt = speaker(t, s, (540, 700), 'noir', matte=True)
    img = fr * (1 - 0.6 * BOTTOM)
    cv = Lf.c
    if t < 12.62:
        words_line(cv, t, [('growing', 11.88, 'l'), ('to', 12.01, 'l'), ('this', 12.19, 'l'), ('level', 12.41, 'l')], 540, 1380, out_t=12.62)
    else:
        words_line(cv, t, [("hasn't", 12.65, 'l'), ('been', 12.97, 'l'), ('all', 13.19, 'l')], 540, 1270)
        q = eo_expo(prog(t, 13.42, 13.62))
        if q > 0:
            cv.save(); pop_scale(cv, 540, 1400, 0.82 + 0.18 * spring(prog(t, 13.42, 14.0) * 1.5, 10, 0.45))
            f = font('serif', 210)
            draw_text(cv, 'sunshine', 540, 1460, f, (0, 0, 0), 0.5 * q, align='c', blur=16)
            glow_text(cv, 'sunshine', 540, 1460, f, RED, q, glow=0.65)
            cv.restore()
        words_line(cv, t, [('and', 13.91, 'l'), ('rainbows', 14.19, 'l')], 500, 1600)
        badge(cv, 800, 1580, 44, prog(t, 14.22, 14.7), 'x')
    return img

FENCE_WORDS = [('the more', 14.78), ('items', 15.17), ('I would', 15.35), ('purchase', 15.71), ('on eBay', 15.97),
               ('the more', 16.62), ('issues', 17.20), ('I would', 17.66), ('encounter.', 18.20)]
def sc_fence(t, Lb, Lf):
    b = cam_b(t)
    base = FENCE_IMG.copy()
    if not b:
        s = 1.06 + 0.06 * prog(t, 14.76, 16.56)
        fr, mt = speaker(t, s, (540, 780), 'bw', matte=True, fit=False)
    else:
        s = 1.0 + 0.05 * prog(t, 16.56, 18.73) + 0.05 * eo_expo(prog(t, 17.2, 17.3))
        fr, mt = speaker(t, s * 0.82, (600, 900), 'bw', matte=True, fit=False)
    # giant outline word behind (issues)
    if b:
        cvb = Lb.c
        q = eo_expo(prog(t, 17.15, 17.45))
        if q > 0:
            f = font('anton', 300)
            cvb.save(); pop_scale(cvb, 540, 520, 1.3 - 0.3 * q)
            p = paint(RED, q, stroke=7); p.setStrokeJoin(skia.Paint.kMiter_Join)
            draw_text(cvb, 'ISSUES', 540, 640, f, RED, 0.5 * q, align='c', blur=18, p=None)
            draw_text(cvb, 'ISSUES', 540, 640, f, RED, q, align='c', p=p)
            cvb.restore()
        Lb_ = Lb.get()
        base = over(base, Lb_)
    m = mt[..., None]
    sh = cv2.GaussianBlur(np.roll(mt, (22, 14), (0, 1)), (0, 0), 20)[..., None]
    base = base * (1 - 0.5 * sh)
    img = base * (1 - m) + fr * 0.85 * m
    img = img * (1 - 0.8 * BOTTOM)
    cv = Lf.c
    cur = None
    for w, t0 in FENCE_WORDS:
        if t >= t0 - 0.03: cur = (w, t0)
    if cur and t < 18.73:
        w, t0 = cur
        q = eo_expo(prog(t, t0 - 0.03, t0 + 0.1))
        big = w in ('issues', 'items', 'purchase', 'encounter.')
        f = font('med', 118 if big else 96)
        cv.save(); pop_scale(cv, 540, 1180, 1.18 - 0.18 * q)
        glow_text(cv, w, 540, 1210, f, RED, q, glow=1.1, track=-2)
        cv.restore()
    return img

def sc_guess(t, Lb, Lf):
    s = 0.92 + 0.2 * eo_expo(prog(t, 18.73, 19.35))
    fr, _ = speaker(t, s, (680, 760), 'noir')
    img = fr * (1 - 0.6 * BOTTOM)
    cv = Lf.c
    words_line(cv, t, [('and', 18.75, 'l'), ('guess', 18.97, 'l')], 540, 1360)
    q = eo_expo(prog(t, 19.15, 19.3))
    if q > 0:
        f = font('serif_i', 200)
        cv.save(); pop_scale(cv, 540, 1450, 0.8 + 0.2 * q)
        glow_text(cv, 'what?', 540, 1520, f, RED, q, glow=0.6)
        cv.restore()
    return img

def sc_fault(t, Lb, Lf):
    sh = 14 * math.exp(-max(t - 19.79, 0) * 10) * math.sin((t - 19.79) * 80) if t > 19.79 else 0
    s = 1.12 + 0.05 * prog(t, 19.35, 21.06)
    fr, mt = speaker(t, s, (540 + sh, 760), 'noir', matte=True)
    img = fr * (1 - 0.6 * BOTTOM)
    cv = Lf.c
    words_line(cv, t, [('it', 19.43, 'l'), ('was', 19.53, 'l')], 540, 1240)
    q = prog(t, 19.76, 20.1)
    if q > 0:
        v = int(round(100 * eo_cubic(q)))
        cv.save(); pop_scale(cv, 540, 1380, 0.75 + 0.25 * spring(prog(t, 19.76, 20.4) * 1.5, 10, 0.42))
        f = font('black_i', 270)
        draw_text(cv, f'{v}%', 540, 1520, f, (0, 0, 0), 0.6, align='c', blur=20)
        glow_text(cv, f'{v}%', 540, 1520, f, RED, eo_expo(cl(q * 4)), track=-6)
        cv.restore()
    words_line(cv, t, [('my', 20.51, 'l'), ('fault.', 20.77, 'r')], 540, 1690, 1.2)
    return img

def sc_nosys(t, Lb, Lf):
    tt = min(t, T_END - 0.02)
    s = 1.36 + 0.10 * eo_cubic(prog(t, 21.06, 22.9))
    fr, mt = speaker(tt, s, (540, 720), 'noir', matte=True)
    img = fr
    if t > T_END and not E.NATURAL:  # freeze -> mono hold
        k = eo_cubic(prog(t, T_END, T_END + 0.15))
        l = (img @ np.array([0.3, 0.59, 0.11], np.float32))[..., None]
        img = img * (1 - k) + np.repeat(l, 3, 2) * (1 - 0.15 * k) * k
    img = img * (1 - 0.6 * BOTTOM)
    cv = Lf.c
    words_line(cv, t, [('i', 21.09, 'l'), ('literally', 21.29, 'l'), ('had', 21.61, 'l')], 540, 1300)
    q = eo_expo(prog(t, 21.82, 22.0))
    if q > 0:
        f = font('black_i', 200)
        cv.save(); pop_scale(cv, 540, 1450, 0.75 + 0.25 * spring(prog(t, 21.82, 22.4) * 1.5, 10, 0.42))
        draw_text(cv, 'NO', 540, 1500, f, (0, 0, 0), 0.5 * q, align='c', blur=18)
        glow_text(cv, 'NO', 540, 1500, f, RED, q, track=-4)
        cv.restore()
    q3 = eo_expo(prog(t, 22.10, 22.3))
    if q3 > 0:
        f = font('black_i', 150)
        cv.save(); pop_scale(cv, 540, 1620, 1.25 - 0.25 * q3)
        glow_text(cv, 'SYSTEM.', 540, 1680, f, RED, q3, track=-3)
        cv.restore()
    badge(cv, 900, 1380, 50, prog(t, T_END + 0.02, T_END + 0.5), 'x')
    return img

SCENES = [(0.0, 1.38, sc_hook), (1.38, 5.26, sc_count), (5.26, 7.45, sc_list), (7.45, 9.38, sc_six),
          (9.38, 11.80, sc_dream), (11.80, 14.76, sc_sunshine), (14.76, 18.73, sc_fence),
          (18.73, 19.35, sc_guess), (19.35, 21.06, sc_fault), (21.06, 99, sc_nosys)]

Lb, Lf = Layer(), Layer()
def frame(t, fi=0):
    Lb.clear(); Lf.clear()
    for a, b, fn in SCENES:
        if a - 1e-6 <= t < b - 1e-6: img = fn(t, Lb, Lf); break
    img = over(img, Lf.get())
    # light leak flash at 5.26, small at 14.76, white pop at 9.38
    for tc, amp, wd in [(5.26, 1.0, 0.10), (14.76, 0.55, 0.07), (1.38, 0.35, 0.05), (21.06, 0.3, 0.05)]:
        k = amp * math.exp(-((t - tc) / wd) ** 2)
        if k > 0.01: img = 1 - (1 - img) * (1 - LEAK * k)
    k = 0.85 * math.exp(-((t - 9.38) / 0.045) ** 2)
    if k > 0.01: img = img * (1 - k) + k
    # glitch slices at 11.14
    if 11.12 < t < 11.30:
        r = np.random.default_rng(int(t * 1000))
        for _ in range(7):
            y0 = int(r.integers(0, H - 80)); hh = int(r.integers(10, 80)); dx = int(r.integers(-60, 60))
            img[y0:y0 + hh] = np.roll(img[y0:y0 + hh], dx, 1)
        img[..., 0] = np.roll(img[..., 0], 8, 1)
    img = img * VIG + GRAIN[fi % len(GRAIN)] * 0.032
    if t > T_TOTAL - 0.22: img *= 1 - eo_cubic(prog(t, T_TOTAL - 0.22, T_TOTAL))
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)

if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'still':
        out = os.environ.get('SD', 'stills'); os.makedirs(out, exist_ok=True)
        for ts in sys.argv[2:]:
            t = float(ts); im = frame(t, int(t * FPS))
            cv2.imwrite(f'{out}/f_{t:05.2f}.jpg', cv2.cvtColor(im, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])
    elif mode == 'seg':
        n0, n1, outp = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
        pr = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', '24000/1001',
                               '-i', '-', '-c:v', 'libx264', '-crf', '10', '-preset', 'medium', '-pix_fmt', 'yuv444p', outp], stdin=subprocess.PIPE)
        for n in range(n0, n1):
            pr.stdin.write(frame(n / FPS, n).tobytes())
        pr.stdin.close(); pr.wait(); print('ok', outp)
