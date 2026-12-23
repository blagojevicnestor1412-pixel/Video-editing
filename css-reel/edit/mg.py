"""Motion-graphics toolkit: easing, HarfBuzz-shaped type as vector paths, extruded 3D letters, and every
graphic in the edit. Design space is 1080x1920; the canvas is pre-scaled so it renders at any resolution."""
import math, os
import numpy as np
import skia
import uharfbuzz as hb
from timeline import E, Q, b

HERE = os.path.dirname(os.path.abspath(__file__))
SAGE, SAGE_HI, SAGE_LO, INK, DEEP, BONE = "#A1B788", "#D3E2BC", "#7F9766", "#1D251B", "#0E130E", "#F4F6EF"


# ------------------------------------------------------------------ easing
def u01(t, a, d): return min(max((t - a) / d, 0.0), 1.0)
def oexpo(u): return 1 - 2 ** (-10 * u) if u < 1 else 1.0
def iexpo(u): return 2 ** (10 * u - 10) if u > 0 else 0.0
def ocubic(u): return 1 - (1 - u) ** 3
def icubic(u): return u ** 3
def oquint(u): return 1 - (1 - u) ** 5
def io(u): return 4 * u ** 3 if u < .5 else 1 - (-2 * u + 2) ** 3 / 2
def oback(u, s=1.9): return 1 + (s + 1) * (u - 1) ** 3 + s * (u - 1) ** 2
def spring(t, f=3.4, z=.38):
    """0 -> 1 damped spring; t in seconds after release"""
    if t <= 0: return 0.0
    w = 2 * math.pi * f; wd = w * math.sqrt(1 - z * z)
    return 1 - math.exp(-z * w * t) * (math.cos(wd * t) + z * w / wd * math.sin(wd * t))
def lerp(a, c, u): return a + (c - a) * u


# ------------------------------------------------------------------ colour / paint
def rgb(h, a=1.0):
    h = h.lstrip("#"); return skia.Color4f(int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a)
def mix(h1, h2, u):
    p = [int(h1[i:i + 2], 16) for i in (1, 3, 5)]; q = [int(h2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02X%02X%02X" % tuple(int(round(min(max(lerp(x, y, u), 0), 255))) for x, y in zip(p, q))
def fill(h, a=1.0, blur=0):
    p = skia.Paint(AntiAlias=True, Color4f=rgb(h, a))
    if blur: p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    return p
def line(h, w, a=1.0, cap=skia.Paint.kRound_Cap, blur=0):
    p = fill(h, a, blur); p.setStyle(skia.Paint.kStroke_Style); p.setStrokeWidth(w); p.setStrokeCap(cap); p.setStrokeJoin(skia.Paint.kRound_Join); return p
def grad(p0, p1, stops):
    return skia.GradientShader.MakeLinear([skia.Point(*p0), skia.Point(*p1)], [rgb(c, a).toColor() for _, c, a in stops], [s for s, _, _ in stops])
def mat(H):
    H = np.asarray(H, float); return skia.Matrix.MakeAll(*[float(x) for x in (H / H[2, 2]).reshape(-1)])


# ------------------------------------------------------------------ type
class Type:
    def __init__(s, path):
        s.tf = skia.Typeface.MakeFromFile(path); d = hb.Blob.from_file_path(path); s.hb = hb.Font(hb.Face(d)); s.upem = s.hb.face.upem; s.cache = {}
        s.unit = skia.Font(s.tf, 1000); s.unit.setHinting(skia.FontHinting.kNone); s.unit.setSubpixel(True)
        r = s.unit.getPath(s.tf.unicharToGlyph(ord("H"))).computeTightBounds(); s.cap = r.height() / 1000
    def glyphs(s, text, size, track=0.0):
        """[(char, path at origin baseline, x offset, advance)], total width"""
        k = (text, size, track)
        if k not in s.cache:
            buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties(); hb.shape(s.hb, buf, {"kern": True, "liga": False})
            x, out = 0.0, []
            for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
                p = s.unit.getPath(info.codepoint) or skia.Path(); m = skia.Matrix(); m.setScale(size / 1000, size / 1000); q = skia.Path(); p.transform(m, q)
                adv = pos.x_advance / s.upem * size + track * size
                out.append((text[info.cluster], q, x + pos.x_offset / s.upem * size, adv)); x += adv
            s.cache[k] = (out, x - track * size)
        return s.cache[k]
    def path(s, text, size, track=0.0, align=0.0):
        gs, w = s.glyphs(text, size, track); P = skia.Path()
        for _, p, x, _ in gs: P.addPath(p, x - w * align, 0)
        return P, w
    def draw(s, c, text, x, y, size, paint, track=0.0, align=0.0):
        P, w = s.path(text, size, track, align); c.save(); c.translate(x, y); c.drawPath(P, paint); c.restore(); return w


I = "/usr/share/fonts/opentype/inter/"
ANTON, XB, SB = Type(HERE + "/fonts/Anton-Regular.ttf"), Type(HERE + "/../fonts/InterDisplay-ExtraBold.ttf"), Type(I + "InterDisplay-SemiBold.otf")


# ------------------------------------------------------------------ extruded 3D letters mounted on a wall
F, PX, PY = 1700.0, 540.0, 960.0
def rot(rx, ry, rz):
    a, d, g = (math.radians(v) for v in (rx, ry, rz))
    X = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Y = np.array([[math.cos(d), 0, math.sin(d)], [0, 1, 0], [-math.sin(d), 0, math.cos(d)]])
    Z = np.array([[math.cos(g), -math.sin(g), 0], [math.sin(g), math.cos(g), 0], [0, 0, 1]])
    return Z @ Y @ X
def plane(R, z, X, Y, Z):
    t = R[:, 2] * z + np.array([X - PX, Y - PY, Z + F]); K = np.array([[F, 0, PX], [0, F, PY], [0, 0, 1.0]])
    return K @ np.stack([R[:, 0], R[:, 1], t], 1)


def letter(c, path, X, Y, h, depth=52, rx=0, ry=0, rz=0, dz=0, a=1.0, face=(SAGE_HI, SAGE, SAGE_LO), side=("#141B13", "#4E6140"), sweep=None, shadow=.5, scale=1.0, ink="#0B0F0A", edge="#FFFFFF"):
    """path is centred on its own middle; dz lifts it off the wall towards the camera"""
    if a <= 0 or abs(rx) > 88 or abs(ry) > 88: return
    R = rot(rx, ry, rz) * 1.0; R = R @ np.diag([scale, scale, 1])
    if shadow > 0:
        c.save(); k = 1 + dz / 260; c.concat(mat(plane(R, 0, X + 12 + dz * .22, Y + 20 + dz * .42, 0)))
        c.drawPath(path, fill(ink, shadow * a / k, 9 + dz * .10)); c.restore()
        if dz < 40:                                                       # contact shadow
            c.save(); c.concat(mat(plane(R, 0, X + 3, Y + 5, 0))); c.drawPath(path, fill(ink, .45 * a, 3.5)); c.restore()
    n = max(int(depth / 2.2), 2)
    for i in range(n):
        u = i / n; c.save(); c.concat(mat(plane(R, depth / 2 - depth * u, X, Y, -depth / 2 - dz)))
        c.drawPath(path, fill(mix(side[0], side[1], u ** 1.4), a)); c.restore()
    c.save(); c.concat(mat(plane(R, -depth / 2, X, Y, -depth / 2 - dz)))
    lit = 1 + .55 * math.sin(math.radians(-rx)) + .25 * math.sin(math.radians(ry))
    cols = [mix("#000000", f, min(lit, 1)) if lit < 1 else mix(f, "#FFFFFF", min(lit - 1, .8)) for f in face]
    p = skia.Paint(AntiAlias=True); p.setShader(grad((0, -h / 2), (0, h / 2), [(0, cols[0], a), (.45, cols[1], a), (1, cols[2], a)])); c.drawPath(path, p)
    c.save(); c.clipPath(path, skia.ClipOp.kIntersect, True)
    c.save(); c.translate(1.6, 2.2); q = line(edge, 3.0, .55 * a, blur=.8); q.setBlendMode(skia.BlendMode.kSrcOver); c.drawPath(path, q); c.restore()
    c.save(); c.translate(-1.4, -2.0); c.drawPath(path, line(side[0], 2.6, .30 * a, blur=.8)); c.restore()
    if sweep is not None:
        s = sweep - X; q = skia.Paint(AntiAlias=True)
        q.setShader(grad((s - 110, -40), (s + 110, 40), [(0, "#FFFFFF", 0), (.42, "#FFFFFF", .10 * a), (.5, "#FFFFFF", .92 * a), (.58, "#FFFFFF", .10 * a), (1, "#FFFFFF", 0)])); c.drawPath(path, q)
    c.restore(); c.restore()


def layout(font, text, size, cx, cy, track=.012):
    """centred letter cells: (char, centred path, x, y, height)"""
    gs, w = font.glyphs(text, size, track); out = []; cap = font.cap * size
    for ch, p, x, adv in gs:
        r = p.computeTightBounds()
        if r.width() <= 0: continue
        mx = (r.left() + r.right()) / 2; q = skia.Path(); p.offset(-mx, cap / 2, q); out.append((ch, q, cx - w / 2 + x + mx, cy, cap))
    return out
def fit(font, text, width, track=.012): return 100 * width / font.glyphs(text, 100, track)[1]


# ------------------------------------------------------------------ 1. wall sign: 500 EUR -> 20.02.
S500 = layout(ANTON, "500€", 392, 566, 292); SDAT = layout(ANTON, "20.02.", fit(ANTON, "20.02.", 846), 566, 286)
DIG = {d: layout(ANTON, d, 392, 0, 0)[0][1] for d in "0123456789"}
def sign_money(c, t):
    if t < E["sign"] - 1e-6 or t > E["broll"] + .1: return
    f0 = E["flip"]
    for i, (ch, p, x, y, h) in enumerate(S500):
        lock = E["five"][i]; out = u01(t, f0 - .20 + i * .035, .15)
        if out >= 1: continue
        rx = 90 * icubic(out)
        if t < lock:                                                      # reel: digits tumble, slowing into the lock
            v = (lock - t) * 15; k = int(v); fr = v - k; rx = -(fr * 150 - 75) * min(1, (lock - t) / .06 + .4)
            if ch != "€": p = DIG[str((int(ch) + k * 3 + 1) % 10)] if k > 0 or fr > .5 else p
            dz = 60 + 180 * ocubic(min((lock - t) / .35, 1)); q = t - E["sign"] - i * .022; a = u01(q, -.005, .05)                    # rolls down into place while it spins
            letter(c, p, x, y - 300 * (1 - oexpo(u01(q, 0, .24))), h, rx=rx, dz=dz, a=a)
        else:
            s = spring(t - lock, 4.2, .33); sw = lerp(-100, 1300, u01(t, E["five"][3] + .12, .42)) if t > E["five"][3] + .1 else None
            letter(c, p, x, y, h, rx=rx + (1 - s) * 26, dz=max(0, (1 - s) * 70), sweep=sw)
    for i, (ch, p, x, y, h) in enumerate(SDAT):
        t0 = f0 - .13 + i * .030
        if t <= t0: continue
        s = spring(t - t0, 3.6, .40); rx = -88 * (1 - s); sw = lerp(-100, 1300, u01(t, f0 + .42, .5)) if t > f0 + .4 else None
        letter(c, p, x, y, h, rx=max(min(rx, 87), -87), dz=max(0, (1 - s) * 40), sweep=sw)


# ------------------------------------------------------------------ 2. freeze-frame intro (behind the cut-out)
N1, N2 = fit(ANTON, "ALEKSA", 380), fit(ANTON, "MIŠELJIĆ", 960)
def intro_text(c, t):
    q = t - E["freeze"]; ex = icubic(u01(t, E["release"] - .13, .13)); z = 1 + .035 * q
    c.save(); c.translate(540, 420); c.scale(z, z); c.translate(-540, -420)
    for i, (ch, p, x, y, h) in enumerate(layout(ANTON, "MIŠELJIĆ", N2, 540, 420, .01)):
        s = spring(q - .02 - i * .018, 3.6, .46); c.save(); c.translate(x, y + (1 - s) * 420 - ex * 700); c.drawPath(p, fill(BONE)); c.restore()
    w = 0; u = oexpo(u01(q, .10, .3)); c.save(); c.clipRect(skia.Rect.MakeLTRB(40, 40, 60 + 460 * u, 262)); c.translate(-ex * 600, 0)
    ANTON.draw(c, "ALEKSA", 62, 216, 128, fill(SAGE), .02); c.restore(); c.restore()


# ------------------------------------------------------------------ 3. paint on the mats (perspective quad, tracked floor)
VP, Y0, Y1 = (571, 100), 1286, 1680
def floor_quad():
    k = (Y0 - VP[1]) / (Y1 - VP[1]); L, R = 62, 948
    src = np.float64([[0, 0], [1000, 0], [1000, 620], [0, 620]]); dst = np.float64([[VP[0] + (L - VP[0]) * k, Y0], [VP[0] + (R - VP[0]) * k, Y0], [R, Y1], [L, Y1]])
    A = []; B = []
    for (x, y), (X, Y) in zip(src, dst): A += [[x, y, 1, 0, 0, 0, -X * x, -X * y], [0, 0, 0, x, y, 1, -Y * x, -Y * y]]; B += [X, Y]
    return np.append(np.linalg.solve(np.array(A), np.array(B)), 1).reshape(3, 3)
QUAD = floor_quad()
def stencil(c, text, x, y, w, h, u, col, lift=0):
    """text stretched into a w x h box, wiped in like a roller stroke"""
    if u <= 0: return
    P, tw = ANTON.path(text, 100, .02); r = P.computeTightBounds(); m = skia.Matrix(); m.setScale(w / r.width(), h / r.height()); m.preTranslate(-r.left(), -r.top()); q = skia.Path(); P.transform(m, q)
    c.save(); c.translate(x, y); e = lerp(-140, w + 60, u); wipe = skia.Path(); wipe.moveTo(-60, -40); n = 90
    for i in range(n + 1): v = i / n; wipe.lineTo(e + 26 * math.sin(v * 9 + w) + 15 * math.sin(v * 23 + 1) + 7 * math.sin(v * 61) + 4 * math.sin(v * 133), -40 + (h + 80) * v)
    wipe.lineTo(-60, h + 40); wipe.close(); c.clipPath(wipe, skia.ClipOp.kIntersect, True); c.drawPath(q, fill(col, .94)); c.restore()
def floor_team(c, t):
    out = 1 - u01(t, E["floor2"] - .20, .16)
    if out <= 0: return
    c.save(); 
    if out < 1: c.clipRect(skia.Rect.MakeLTRB(1000 * (1 - out) ** .7, -50, 1100, 700))
    a, m, z = E["floor1"]; d = .20
    stencil(c, "THUNDER", 0, 0, 1000, 296, io(u01(t, a - .03, d)), BONE); stencil(c, "TOP", 0, 330, 420, 290, io(u01(t, m - .03, .15)), SAGE_HI); stencil(c, "TEAM", 470, 330, 530, 290, io(u01(t, z - .03, .16)), SAGE_HI); c.restore()
def floor_pro(c, t):
    s = spring(t - E["floor2"] + .06, 4, .5)
    if s <= 0: return
    c.save(); c.translate(500, 310); c.scale(lerp(1.5, 1, s), lerp(1.5, 1, s)); c.translate(-500, -310); stencil(c, "PRO", 105, 0, 850, 620, min(1, (t - E["floor2"] + .06) / .05) * 1.0, BONE); c.restore()


# ------------------------------------------------------------------ 4. weight ruler
def ruler_value(t): return 91 * (1 - (1 - u01(t, E["ruler_run"], E["kilo"] - E["ruler_run"])) ** 2.2)
def ruler(c, t):
    i = E["ruler_in"]; o = E["ruler_out"]
    if not i <= t <= o + .2: return
    u = oexpo(u01(t, i, .32)); x = iexpo(u01(t, o - .06, .16)); v = ruler_value(t); hit = t - E["kilo"]; cx, y = 540, 1548
    c.save(); c.translate(0, (1 - u) * 160 + x * 220); lay = c.saveLayer(None, skia.Paint(Alphaf=u * (1 - x)))
    c.save(); c.clipRect(skia.Rect.MakeLTRB(cx - 430 * u, y - 60, cx + 430 * u, y + 90)); gap = 26.0
    for k in range(int(v) - 19, int(v) + 20):
        if k < 0: continue
        X = cx + (k - v) * gap; f = max(0, 1 - abs(X - cx) / 430) ** .8; big = k % 10 == 0; mid = k % 5 == 0; near = max(0, 1 - abs(k - v) / 2.2) * (1 if hit < 0 else 1)
        h = (62 if big else 42 if mid else 26) + 26 * near; c.drawLine(X, y - h / 2, X, y + h / 2, line(mix(BONE, SAGE, near), 4.5 if big else 3.2, f))
        if big: SB.draw(c, str(k), X, y + 72, 28, fill(BONE, f * .85), align=.5)
    c.restore()
    pop = 1 + (.20 * math.exp(-hit * 9) * math.cos(hit * 26) if hit >= 0 else 0); n = str(int(round(v)))
    tri = skia.Path(); tri.moveTo(cx - 15, y - 76); tri.lineTo(cx + 15, y - 76); tri.lineTo(cx, y - 54); tri.close(); c.drawPath(tri, fill(SAGE))
    g1, w1 = ANTON.glyphs(n, 250, .01); m = oback(u01(t, E["kilo"] - .02, .22), 2.4) if hit > -.02 else 0; w2 = SB.glyphs("KG", 74, .04)[1]; tot = w1 + 24 + w2 + 92 * m
    c.save(); c.translate(cx, y - 204); c.scale(pop, pop); x0 = -tot / 2
    if m > 0: c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x0 + 2, -13, 64 * min(m, 1.2), 26), 4, 4), fill(SAGE))
    col = mix(BONE, SAGE_HI, max(0, 1 - hit * 3) if hit >= 0 else 0)
    c.save(); c.translate(x0 + 92 * m, 100); c.drawPath(ANTON.path(n, 250, .01)[0], fill("#000000", .35, 10)); c.drawPath(ANTON.path(n, 250, .01)[0], fill(col)); c.restore()
    SB.draw(c, "KG", x0 + 92 * m + w1 + 24, 100, 74, fill(SAGE), .04); c.restore(); c.restore(); c.restore()


# ------------------------------------------------------------------ 5. shirt-logo focus (drawn in shirt space) and the GRAND PRIX sign
def logo_focus(c, t, x0, y0, x1, y1):
    q = t - E["zoom_in"]; u = oexpo(u01(q, -.02, .22)); o = u01(q, .30, .12); a = u * (1 - o); g = 26 + 30 * (1 - u); s = 34; L, T, R, B = x0 - g, y0 - g, x1 + g, y1 + g
    if a <= 0: return
    for X, Y, dx, dy in ((L, T, 1, 1), (R, T, -1, 1), (L, B, 1, -1), (R, B, -1, -1)):
        p = skia.Path(); p.moveTo(X + dx * s, Y); p.lineTo(X, Y); p.lineTo(X, Y + dy * s); c.drawPath(p, line(SAGE, 4.2, a, skia.Paint.kSquare_Cap))
SGP = layout(ANTON, "GRAND PRIX", fit(ANTON, "GRAND PRIX", 868), 560, 262); 
def sign_gp(c, t, out):
    for i, (ch, p, x, y, h) in enumerate(SGP):
        g = i < 5; t0 = (E["grand"] if g else E["prix"]) - .10 + (i if g else i - 5) * .018
        if t < t0: continue
        s = spring(t - t0, 3.8, .42); side = -1 if g else 1; sw = lerp(-200, 1400, u01(t, E["prix"] + .30, .55)) if t > E["prix"] + .3 else None
        letter(c, p, x + side * (1 - s) * 260, y, h, depth=64, ry=side * (1 - s) * 70, rx=(1 - s) * -20, dz=max((1 - s) * 520, 0), a=min(1, (t - t0) / .05), sweep=sw)


# ------------------------------------------------------------------ 6. POENI gets cut
PO = layout(ANTON, "POENI", fit(ANTON, "POENI", 800), 540, 560)
def points_cut(c, t):
    q = t - E["insert"]; k = t - E["cut2"]; P = skia.Path(); s = oback(u01(q, 0, .20), 2.2)
    for _, p, x, y, h in PO: P.addPath(p, x, y)
    h = PO[0][4]; A, B = (40, 560 + 150), (1040, 560 - 190)
    if k < 0:
        c.save(); c.translate(540, 560); c.scale(lerp(1.35, 1, s), lerp(1.35, 1, s)); c.translate(-540, -560); c.drawPath(P, fill("#000000", .4 * u01(q, 0, .08), 16)); c.drawPath(P, fill(BONE, u01(q, 0, .06))); c.restore()
    else:
        for sgn in (-1, 1):
            half = skia.Path(); half.moveTo(A[0] - 400, A[1] + 136); half.lineTo(B[0] + 400, B[1] - 136); half.lineTo(B[0] + 400, B[1] + sgn * 2400); half.lineTo(A[0] - 400, A[1] + sgn * 2400); half.close()
            c.save(); d = oquint(u01(k, 0, .30)); fall = 9000 * max(0, k - .05) ** 2; c.translate(540 + sgn * 46 * d, 560 + sgn * 40 * d + fall * (1 if sgn > 0 else .55)); c.rotate(sgn * (3 * d + 60 * max(0, k - .06) ** 1.5)); c.translate(-540, -560)
            c.clipPath(half, skia.ClipOp.kIntersect, True); c.drawPath(P, fill(BONE, 1 - u01(k, .15, .10))); c.restore()
        cut_line(c, A, B, k)
        u = oexpo(u01(k, .10, .24)); a = u01(k, .10, .07)
        c.save(); c.translate(540, 560 + 60 * (1 - u)); ANTON.draw(c, "SAMO", 0, -26, 186, fill(BONE, a), .02, .5); ANTON.draw(c, "PREDAJA", 0, 190, 186, fill(SAGE_HI, a), .02, .5); c.restore()
def cut_line(c, A, B, k, w=14):
    """white-hot blade: shoots across, then thins out"""
    if not 0 <= k + .03 <= .24: return
    A, B = np.array(A, float), np.array(B, float); D = B - A; A, B = A - D * .5, B + D * .5; e = oexpo(u01(k, -.03, .09)); s = icubic(u01(k, .04, .16)); p0, p1 = A + (B - A) * s, A + (B - A) * e; W = w * (1 - u01(k, .03, .19))
    n = np.array([-D[1], D[0]]) / np.hypot(*D); m = p0 + (p1 - p0) * .6
    for ww, col, al, bl in ((W * 5, SAGE, .38, 30), (W * 1.6, SAGE_HI, .8, 5), (W, "#FFFFFF", 1, 0)):
        p = skia.Path(); p.moveTo(*p0); p.lineTo(*(m + n * ww / 2)); p.lineTo(*p1); p.lineTo(*(m - n * ww / 2)); p.close(); c.drawPath(p, fill(col, al, bl))


# ------------------------------------------------------------------ 7. round robin: he becomes one node of the graph
RC, RR_, RH = (540, 590), 338, 172
NODES = [(RC[0] + RR_ * math.sin(k * math.pi / 3), RC[1] - RR_ * math.cos(k * math.pi / 3)) for k in range(6)]; NODES[0] = (540, 296)
ORDER = [(0, k) for k in (1, 5, 2, 4, 3)]; REST = [(i, j) for i in range(1, 6) for j in range(i + 1, 6)]
def rr_token(t):
    """(cx, cy, radius, 0..1 openness) of the live-video circle"""
    u = io(u01(t, E["rr_in"], E["rr"] - E["rr_in"] + .04)); o = io(u01(t, E["rr_out"] - .30, .32)); k = u * (1 - o); return k
def rr_bg(c, t):
    c.drawRect(skia.Rect.MakeWH(1080, 1920), fill(DEEP)); p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeRadial(skia.Point(540, 640), 1150, [rgb("#33402D").toColor(), rgb("#1A2218").toColor(), rgb(DEEP).toColor()], [0, .5, 1])); c.drawRect(skia.Rect.MakeWH(1080, 1920), p)
    z = 1.04 + .05 * (t - E["rr"]); c.save(); c.translate(540, 640); c.scale(z, z); c.rotate(-4); W, H = 270, 540          # tatami seams
    for i in range(-4, 5): c.drawLine(i * W, -1500, i * W, 1700, line("#000000", 3, .30)); c.drawLine(i * W + 2.5, -1500, i * W + 2.5, 1700, line(SAGE, 1.4, .10))
    for i in range(-4, 4):
        for j in range(-4, 4): y = j * H + (H / 2 if i % 2 else 0); c.drawLine(i * W, y, (i + 1) * W, y, line("#000000", 3, .30)); c.drawLine(i * W, y + 2.5, (i + 1) * W, y + 2.5, line(SAGE, 1.4, .10))
    c.restore()
def fighter(c, x, y, r, s, lit):
    if s <= 0: return
    c.save(); c.translate(x, y); c.scale(s, s); c.drawCircle(0, 6, r + 4, fill("#000000", .45, 12)); col = mix("#3A4934", SAGE, lit); c.drawCircle(0, 0, r, fill(col)); c.save(); p = skia.Path(); p.addCircle(0, 0, r); c.clipPath(p, skia.ClipOp.kIntersect, True)
    ink = mix("#8FA47A", INK, lit); c.drawCircle(0, -r * .16, r * .34, fill(ink)); c.drawOval(skia.Rect.MakeLTRB(-r * .72, r * .30, r * .72, r * 1.7), fill(ink)); c.restore()
    c.drawCircle(0, 0, r - 2.5, line(mix(SAGE_LO, "#FFFFFF", lit * .8), 5)); c.restore()
def edge(c, p, q, u, w, col, a, r0=0, r1=0, spark=False):
    if u <= 0: return
    p, q = np.array(p), np.array(q); d = (q - p) / np.hypot(*(q - p)); p = p + d * r0; q = q - d * r1; e = p + (q - p) * u
    c.drawLine(*p, *e, line("#000000", w + 6, .25 * a, blur=5)); c.drawLine(*p, *e, line(col, w, a))
    if spark and u < 1: c.drawCircle(*e, w * 1.5, fill("#FFFFFF", a)); c.drawCircle(*e, w * 3.6, fill(SAGE_HI, .6 * a, 9))
def rr_graph(c, t):
    k = t - E["rr"]; out = iexpo(u01(t, E["rr_out"] - .30, .24)); 
    if out >= 1: return
    c.save(); z = 1 + out * 1.6; c.translate(NODES[0][0], NODES[0][1]); c.scale(z, z); c.translate(-NODES[0][0], -NODES[0][1]); c.saveLayer(None, skia.Paint(Alphaf=1 - out)); lit = [0] * 6
    ring = oexpo(u01(k, -.02, .5)); pr = line(SAGE, 2.4, .35); pr.setPathEffect(skia.DashPathEffect.Make([10, 12], 0)); c.drawArc(skia.Rect.MakeLTRB(RC[0] - RR_, RC[1] - RR_, RC[0] + RR_, RC[1] + RR_), -90, 360 * ring, False, pr)
    rv = u01(k, .50, .95)
    if 0 < rv < 1:
        an = -90 + 400 * io(rv); al = math.sin(math.pi * rv) ** .5
        for g in range(26): c.drawArc(skia.Rect.MakeLTRB(RC[0] - RR_, RC[1] - RR_, RC[0] + RR_, RC[1] + RR_), an - 3.2 * (g + 1), 3.6, False, line(SAGE_HI, 9 * (1 - g / 27), al * (1 - g / 26) ** 1.6, skia.Paint.kButt_Cap))
        hx, hy = RC[0] + RR_ * math.cos(math.radians(an)), RC[1] + RR_ * math.sin(math.radians(an)); c.drawCircle(hx, hy, 26, fill(SAGE_HI, .55 * al, 11)); c.drawCircle(hx, hy, 9, fill("#FFFFFF", al))
        for i in range(1, 6): lit[i] = .85 * math.exp(-(((an + 90) - i * 60) / 26) ** 2) + .85 * math.exp(-(((an + 90) - 360 - i * 60) / 26) ** 2)
    for i, (a, d) in enumerate(REST):
        u = oquint(u01(t, E["all"] + i * .038, .20)); edge(c, NODES[a], NODES[d], u, 5, SAGE, .8, 60, 60)
    for i, (a, d) in enumerate(ORDER):
        t0 = E["edges"] + i * .095; u = oquint(u01(t, t0, .16)); lit[d] = max(lit[d], ocubic(u01(t, t0 + .06, .12))); edge(c, NODES[a], NODES[d], u, 11, BONE, 1, RH, 60, True)
        kk = t - t0 - .07
        if 0 < kk < .4: c.drawCircle(*NODES[d], 62 + 90 * ocubic(kk / .4), line(SAGE_HI, 7 * (1 - kk / .4), 1 - kk / .4))
    for i in range(1, 6):
        s = spring(k - .05 - (i - 1) * .075, 3.6, .40); x, y = NODES[i]; w = 5 * math.sin(t * 2.1 + i); fighter(c, x, y + w * .5, 62, s * (1 + .12 * math.sin(math.pi * min(lit[i], 1))), lit[i])
    u = oexpo(u01(k, .30, .35)); s = u01(t, E["edges"] - .22, .16)                 # label, then the fight tally
    if s < 1:
        c.save(); c.clipRect(skia.Rect.MakeLTRB(0, 1262, 1080, 1400)); ANTON.draw(c, "SVAKO SA SVAKIM", 540, 1382 + 130 * (1 - u) - 150 * icubic(s), 122, fill(BONE), .02, .5); c.restore()
    for i in range(5):
        v = oexpo(u01(t, E["edges"] + .07 + i * .095, .16))
        if v <= 0: continue
        if i < 4: X = 540 - 111 + i * 74; c.drawLine(X, 1280, X - 6, 1280 + 190 * v, line(BONE, 24, 1, skia.Paint.kButt_Cap))
        else: c.drawLine(350, 1440, 350 + 380 * v, 1440 - 128 * v, line(SAGE, 26, 1, skia.Paint.kButt_Cap))
    c.restore(); c.restore()


# ------------------------------------------------------------------ 8. ticket
def ticket_path(w, h, r=26, notch=30, sx=0.70):
    p = skia.Path(); p.addRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-w / 2, -h / 2, w, h), r, r)); q = skia.Path(); X = -w / 2 + w * sx
    q.addCircle(X, -h / 2, notch); q.addCircle(X, h / 2, notch); return skia.Op(p, q, skia.PathOp.kDifference_PathOp)
def mini_tickets(c, t, front):
    k = t - E["stamp"]
    if k < 0: return
    r = np.random.default_rng(11)
    for i in range(34):
        x, v, sz, ph, w1, w2, d = r.uniform(-60, 1140), r.uniform(1300, 2300), r.uniform(.7, 1.45), r.uniform(0, 6), r.uniform(5, 11), r.uniform(2, 5), r.uniform(0, .16)
        if (i % 4 == 0) != front: continue
        if front: sz *= 1.7; v *= 1.5; x = -40 if i % 8 == 0 else 1110
        q = k - d; y = -90 + v * q * (1 - .35 * min(q, 1))
        if q < 0 or y > 2100: continue
        c.save(); c.translate(x + 46 * math.sin(ph + 4 * q), y); c.concat(mat(rot(math.degrees(w1 * q + ph) % 360, 30 * math.sin(ph), math.degrees(w2 * q + ph)) * np.array([[1, 1, 0], [1, 1, 0], [.0008, .0008, 0]]) + np.diag([0, 0, 1.0])))
        c.scale(sz, sz); bl = 7 if front else 0; col = mix(SAGE_LO, SAGE_HI, .5 + .5 * math.sin(w1 * q + ph)); c.drawPath(ticket_path(104, 48, 6, 6), fill(col, 1, bl)); c.restore()
def ticket(c, t):
    k = t - E["ticket"]
    if k < -.30 or t > 17.95: return
    s = spring(k + .27, 2.5, .46); hit = t - E["stamp"]; tear = u01(t, 17.60, .26); w, h = 800, 300; imp = 1 + (-.07 * math.exp(-hit * 13) * math.cos(hit * 34) if hit >= 0 else 0)
    for part in ((0, 1) if tear > 0 else (2,)):
        c.save(); R = rot((1 - s) * 200, (1 - s) * -120 + 5 * math.sin(t * 2.2), -5 + (1 - s) * 50 + (part == 0) * -10 * icubic(tear) + (part == 1) * 28 * icubic(tear))
        X, Y = 540 + (1 - s) * 760 + (-900 * iexpo(tear) if part == 0 else 760 * iexpo(tear) if part == 1 else 0), 1424 + (1 - s) * (520 if s < 1 else 60) + (260 * iexpo(tear) if part == 1 else 0)
        c.concat(mat(plane(R @ np.diag([imp, imp, 1]), 0, X, Y, -(1 - s) * 200)))
        if part < 2: X0 = -w / 2 + w * .70; c.clipRect(skia.Rect.MakeLTRB(-w, -h, X0, h) if part == 0 else skia.Rect.MakeLTRB(X0, -h, w, h), skia.ClipOp.kIntersect, True)
        P = ticket_path(w, h); c.save(); c.translate(10, 26); c.drawPath(P, fill("#000000", .5, 24)); c.restore()
        p = skia.Paint(AntiAlias=True); p.setShader(grad((-w / 2, -h / 2), (w / 2, h / 2), [(0, "#C9DAB0", 1), (.5, SAGE, 1), (1, "#8BA370", 1)])); c.drawPath(P, p); c.drawPath(P, line("#FFFFFF", 2, .35))
        X0 = -w / 2 + w * .70; dp = line(INK, 4, .75, skia.Paint.kButt_Cap); dp.setPathEffect(skia.DashPathEffect.Make([13, 11], 0)); c.drawLine(X0, -h / 2 + 42, X0, h / 2 - 42, dp)
        SB.draw(c, "ULAZNICA", -w / 2 + 48, -h / 2 + 66, 30, fill(INK, .85), .16); ANTON.draw(c, "GRAND PRIX", -w / 2 + 46, 54, 112, fill(INK), .01); SB.draw(c, "20.02.   HALA SLODES", -w / 2 + 48, 112, 32, fill(INK, .9), .03)
        r = np.random.default_rng(3); y = -h / 2 + 44
        while y < h / 2 - 46: q = float(r.choice([4, 7, 11])); c.drawRect(skia.Rect.MakeXYWH(w / 2 - 64, y, 34, q), fill(INK, .9)); y += q + float(r.choice([5, 8]))
        if hit > -.10:                                                   # rubber stamp: comes from the lens, slams, leaves ink
            v = icubic(u01(hit, -.10, .10)); z = lerp(2.3, 1, v); a = u01(hit, -.10, .05); cx = X0 + 158; c.save(); c.translate(cx, 34 + 190 * (1 - v)); c.rotate(-13); c.scale(z, z); c.saveLayer(None, skia.Paint(Alphaf=a))
            c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-104, -78, 208, 156), 18, 18), fill(INK)); c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-94, -68, 188, 136), 12, 12), line(BONE, 4)); ANTON.draw(c, "0 €", 0, 46, 124, fill(BONE), .02, .5); c.restore(); c.restore()
        if tear == 0 and k > .1: 
            c.save(); c.clipPath(P, skia.ClipOp.kIntersect, True); sx = lerp(-900, 900, u01(k, .20, .5)); q = skia.Paint(AntiAlias=True); q.setShader(grad((sx - 90, -30), (sx + 90, 30), [(0, "#FFFFFF", 0), (.5, "#FFFFFF", .55), (1, "#FFFFFF", 0)])); c.drawRect(skia.Rect.MakeLTRB(-w, -h, w, h), q); c.restore()
        c.restore()


# ------------------------------------------------------------------ 9. sign-up: search bar -> result -> tapped
URL = "smoothcomp.com"
def search(c, t):
    k = t - E["search"]
    if k < 0 or t > E["search_out"] + .2: return
    s = spring(k, 3.2, .52); o = iexpo(u01(t, E["search_out"] - .02, .18)); g = oback(u01(t, 18.60, .26), 1.3) if t > 18.6 else 0; W, H = 840, 112; ck = t - E["check"]; pr = t - E["click"]
    c.save(); c.translate(540, 1312 + (1 - s) * 260 + 40 * o); c.scale(lerp(.86, 1, s) * (1 - .25 * o), lerp(.86, 1, s) * (1 - .25 * o)); c.saveLayer(None, skia.Paint(Alphaf=min(1, k / .06) * (1 - o)))
    full = H + 172 * g; R = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-W / 2, -H / 2, W, full), 44, 44); c.save(); c.translate(0, 22); c.drawRRect(R, fill("#000000", .5, 26)); c.restore(); c.drawRRect(R, fill(BONE))
    c.drawCircle(-W / 2 + 62, -4, 17, line(INK, 6)); c.drawLine(-W / 2 + 75, 10, -W / 2 + 88, 23, line(INK, 7))
    n = int(round(len(URL) * u01(t, E["type"][0], E["type"][1] - E["type"][0]))); w = SB.draw(c, URL[:n], -W / 2 + 116, 18, 52, fill(INK), .0) if n else 0
    if t < 18.66 and (t * 2.4) % 1 < .62: c.drawRect(skia.Rect.MakeXYWH(-W / 2 + 122 + w, -30, 5, 60), fill(SAGE_LO))
    if g > 0:
        c.save(); c.clipRect(skia.Rect.MakeXYWH(-W / 2, H / 2 - 4, W, max(172 * g, 0))); c.drawLine(-W / 2 + 40, H / 2, W / 2 - 40, H / 2, line(INK, 2, .14)); XB.draw(c, "CSS Grand Prix", -W / 2 + 48, H / 2 + 80, 50, fill(INK), -.01); SB.draw(c, "20.02.  ·  Hala Slodes", -W / 2 + 50, H / 2 + 128, 32, fill(INK, .62))
        pz = 1 - .09 * math.sin(math.pi * u01(pr, 0, .16)); done = ocubic(u01(ck, 0, .12)); c.save(); c.translate(W / 2 - 160, H / 2 + 88); c.scale(pz, pz); bt = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-122, -42, 244, 84), 42, 42); c.drawRRect(bt, fill(mix(INK, SAGE, done)))
        if done < 1: SB.draw(c, "Prijavi se", 0, 13, 38, fill(BONE, 1 - done), 0, .5)
        if ck > 0:
            v = oexpo(u01(ck, .03, .26)); p = skia.Path(); p.moveTo(-24, 0); p.lineTo(-7, 18); p.lineTo(26, -18); m = skia.PathMeasure(p, False); q = skia.Path(); m.getSegment(0, m.getLength() * v, q, True); c.drawPath(q, line(INK, 10))
            z = u01(ck, 0, .35); c.drawRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(-122 - 34 * z, -42 - 34 * z, 244 + 68 * z, 84 + 68 * z), 42 + 34 * z, 42 + 34 * z), line(SAGE, 7 * (1 - z), 1 - z))
        c.restore(); c.restore()
        m = io(u01(t, 18.62, .20)); X, Y = lerp(520, W / 2 - 118, m), lerp(420, H / 2 + 98, m); z = 1 - .12 * math.sin(math.pi * u01(pr, -.02, .16)); c.save(); c.translate(X, Y); c.scale(1.5 * z, 1.5 * z); p = skia.Path()
        for i, (x, y) in enumerate(((0, 0), (0, 44), (11, 34), (19, 52), (28, 48), (20, 31), (34, 31))): p.lineTo(x, y) if i else p.moveTo(x, y)
        p.close(); c.save(); c.translate(3, 6); c.drawPath(p, fill("#000000", .4, 5)); c.restore(); c.drawPath(p, fill("#FFFFFF")); c.drawPath(p, line(INK, 3)); c.restore()
    c.restore(); c.restore()


# ------------------------------------------------------------------ 10. final wall sign: 20.02. -> SL(pin)DES
SD2 = layout(ANTON, "20.02.", 372, 556, 292); SSL = layout(ANTON, "SLODES", fit(ANTON, "SLODES", 850), 556, 306)
def pin_path(h):
    r = h * .33; p = skia.Path(); a = 38; cy = -h / 2 + r; p.arcTo(skia.Rect.MakeLTRB(-r, cy - r, r, cy + r), 180 - a, 180 + 2 * a, True); p.quadTo(r * .55, h * .22, 0, h / 2); p.quadTo(-r * .55, h * .22, -r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))); p.close()
    q = skia.Path(); q.addCircle(0, cy, r * .44); return skia.Op(p, q, skia.PathOp.kDifference_PathOp)
def sign_final(c, t):
    f = E["hall"] - .36
    for i, (ch, p, x, y, h) in enumerate(SD2):
        t0 = E["date"] - .16 + i * .028; o = u01(t, f - .08 + i * .022, .13)
        if t < t0 or o >= 1: continue
        s = spring(t - t0, 3.6, .40); sw = lerp(-100, 1300, u01(t, E["date"] + .32, .5)) if t > E["date"] + .3 else None
        letter(c, p, x, y, h, rx=max(min(-88 * (1 - s) + 88 * icubic(o), 87), -87), dz=max((1 - s) * 60, 0), sweep=sw)
    for i, (ch, p, x, y, h) in enumerate(SSL):
        if ch == "O":
            t0 = E["pin"]; land = E["hall"]
            if t < t0: continue
            u = u01(t, t0, land - t0); k = t - land; drop = (1 - u * u) * 760; sq = 1 - (.16 * math.exp(-k * 9) * math.cos(k * 30) if k > 0 else 0); bounce = abs(math.sin(k * 11)) * 60 * math.exp(-k * 7) if k > 0 else 0
            if k > 0:
                for j in range(2):
                    q = u01(k, j * .12, .5)
                    if 0 < q < 1: c.drawOval(skia.Rect.MakeLTRB(x - 60 - 300 * ocubic(q), y + h * .5 - 14 - 70 * ocubic(q), x + 60 + 300 * ocubic(q), y + h * .5 + 14 + 70 * ocubic(q)), line(SAGE_LO, 9 * (1 - q), 1 - q))
            letter(c, pin_path(h * 1.16), x, y - h * .08 - drop - bounce, h, depth=52, dz=drop * .2 + bounce * .3, scale=sq, face=("#FFFFFF", BONE, "#CBD8BA"), side=("#1A2218", "#6E845A")); continue
        t0 = f + i * .030
        if t < t0: continue
        s = spring(t - t0, 3.6, .40); j = max(0, t - E["hall"]); wob = 9 * math.exp(-j * 7) * math.sin(j * 32 + i) if t > E["hall"] else 0
        letter(c, p, x, y, h, rx=max(min(-88 * (1 - s), 87), -87), rz=wob * .4, dz=max((1 - s) * 40, 0) + abs(wob) * 2)
    k = t - E["hall"] + .10
    if k > 0:
        s = spring(k, 3.4, .45)
        for ch, p, x, y, h in layout(ANTON, "HALA", 104, 236, 128): letter(c, p, x, y, h, depth=24, rx=-88 * (1 - s) if s < 1.9 else 0, shadow=.35, face=("#4B5C41", "#35432E", "#263021"), side=("#0C100B", "#1A2117"))


# ------------------------------------------------------------------ 11. closing board
def board(c, t):
    k = t - E["card"]
    rows = (("CSS GRAND PRIX", 86, 268, .00, 28), ("20.02.", 232, 464, .06, 46), ("HALA SLODES", 112, 654, .12, 28))
    for j, (tx, size, y, d, dep) in enumerate(rows):
        gs, w = ANTON.glyphs(tx, size, .012)
        for i, (ch, p, x, yy, h) in enumerate(layout(ANTON, tx, size, 64 + w / 2, y)):
            s = spring(k - d - i * .012, 3.4, .44)
            if s <= 0: continue
            dark = j == 0; sw = lerp(-200, 1100, u01(k, .52, .5)) if k > .5 else None
            letter(c, p, x, yy, h, depth=dep, rx=max(-88 * (1 - s), -87), dz=max((1 - s) * 60, 0), sweep=sw, face=("#4B5C41", "#35432E", "#263021") if dark else (SAGE_HI, SAGE, SAGE_LO), side=("#0C100B", "#1A2117") if dark else ("#141B13", "#4E6140"), shadow=.4)
    u = oexpo(u01(k, .26, .34))
    if u > 0:
        w = SB.glyphs("smoothcomp.com", 44)[1] + 176; c.save(); c.translate(62, 746 + 30 * (1 - u)); c.saveLayer(None, skia.Paint(Alphaf=u)); r = skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(0, 0, w * lerp(.7, 1, u), 84), 42, 42); c.save(); c.translate(0, 10); c.drawRRect(r, fill("#000000", .35, 12)); c.restore(); c.drawRRect(r, fill(BONE))
        c.drawCircle(46, 40, 13, line(INK, 5)); c.drawLine(56, 51, 66, 61, line(INK, 6)); SB.draw(c, "smoothcomp.com", 92, 57, 44, fill(INK)); c.restore(); c.restore()
