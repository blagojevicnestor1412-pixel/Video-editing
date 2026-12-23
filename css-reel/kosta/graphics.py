"""Every graphic of the Kosta reel. Design space 1080x1920. Same relief letters, ruler and SLODES sign as Aleksa's reel,
in the mat blue, and with calm eases: nothing bounces, nothing flashes."""
import math, os, sys
import numpy as np
import skia
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "edit"))
import mg
from mg import ANTON, SB, fill, fit, grad, layout, letter, lerp, line, mat, mix, ocubic, pin_path, u01
from tl import E

BLUE, DEEP, ICE, NAVY, WHITE = "#78C2FF", "#36638A", "#D9F1FF", "#0C2033", "#F3F8FC"
SIDE = (mix(DEEP, "#000000", .52), DEEP)
B_ = dict(face=(mix(BLUE, ICE, .45), BLUE, mix(BLUE, DEEP, .20)), side=SIDE, ink=NAVY, edge=ICE)
W_ = dict(face=("#FFFFFF", WHITE, "#D3E2EE"), side=SIDE, ink=NAVY, edge="#FFFFFF")
D_ = dict(face=("#4B81AD", DEEP, "#2A5072"), side=("#0E1F2E", "#1D3B55"), ink=NAVY, edge=BLUE)
def ss(u): return u * u * u * (u * (6 * u - 15) + 10)                       # smootherstep: soft start, soft stop
def ease(t, a, d): return ss(u01(t, a, d))
def soft(t, a, d): u = u01(t, a, d); return lerp(ss(u), ocubic(u), .55)      # leaves quickly, settles slowly


def fold(c, L, t, t0, d=.32, st=.016, out=None, dx=0, dy=0, depth=44, sweep=None, shadow=.45, od=.18, **pal):
    """letters tip out of the wall one after another; out: they tip back in"""
    for i, (ch, p, x, y, h) in enumerate(L):
        u = soft(t, t0 + i * st, d); o = 0 if out is None else ease(t, out + i * st * .35, od)
        if u <= 0 or o >= 1: continue
        letter(c, p, x + dx, y + dy + 16 * (1 - u) - 14 * o, h, depth=depth, rx=-74 * (1 - u) + 62 * o, dz=26 * (1 - u), a=min(1, u * 1.9) * (1 - o), sweep=sweep, shadow=shadow, **pal)
def bar(c, x0, x1, y, w=9, a=1.0):
    if x1 - x0 < 2 or a <= 0: return
    c.drawLine(x0 + 2, y + 9, x1 + 2, y + 9, line(NAVY, w, .45 * a, blur=6)); c.drawLine(x0, y, x1, y, line(BLUE, w * 2.2, .28 * a, blur=9)); c.drawLine(x0, y + 2, x1, y + 2, line(DEEP, w, a)); c.drawLine(x0, y - 1, x1, y - 1, line(BLUE, w * .8, a))


# ------------------------------------------------------------------ 1-3. SLEDECI PUT? -> 20.02. -> CSS GRAND PRIX / BEOGRAD, one sign that keeps rebuilding itself
YQ = 190; SQ = fit(ANTON, "SLEDEĆI PUT?", 948); LQ = layout(ANTON, "SLEDEĆI PUT?", SQ, 540, YQ); CQ = LQ[0][4]
WQ, WP = (ANTON.glyphs(s, SQ, .012)[1] for s in ("SLEDEĆI PUT?", "SLEDEĆI PUT")); SHIFT = (WQ - WP) / 2
YD = 190; SD = fit(ANTON, "20.02.", 724); LD = layout(ANTON, "20.02.", SD, 540, YD); CD = LD[0][4]
Y1, Y2 = 142, 282; KD = 78 / CD; LC = layout(ANTON, "CSS GRAND PRIX", fit(ANTON, "CSS GRAND PRIX", 930), 540, Y2)
WD = ANTON.glyphs("20.02.", SD * KD, .012)[1]; SB1 = 78 / ANTON.cap; WB = ANTON.glyphs("BEOGRAD", SB1, .012)[1]; GAP, PIN = 62, 62; TOT = WD + GAP + PIN + 12 + WB; XD = 540 - TOT / 2 + WD / 2; XP = 540 - TOT / 2 + WD + GAP + PIN / 2; LB = layout(ANTON, "BEOGRAD", SB1, 540 + TOT / 2 - WB / 2, Y1)
def sign_next(c, t):
    if t < E["next_in"] or t > E["end1"]: return
    v = ease(t, E["date"], .40); y0 = YQ + CQ / 2 + 34; yt = YD - CD / 2 - 40; yl = lerp(y0, yt, v)                    # the underline lifts the question away and pulls the date up behind it
    if v < 1:
        q = ease(t, E["q_out"], .34); c.save()
        if v > 0: c.clipRect(skia.Rect.MakeLTRB(-50, -300, 1130, yl - 6))
        for i, (ch, p, x, y, h) in enumerate(LQ):
            u = soft(t, E["next_in"] + i * .014, .34); o = q if ch == "?" else 0
            if u <= 0 or o >= 1: continue
            letter(c, p, x + (SHIFT * q if ch != "?" else 26 * q), y + 16 * (1 - u) + (yl - y0), h, depth=40, rx=-74 * (1 - u), ry=50 * o, dz=26 * (1 - u), a=min(1, u * 1.9) * (1 - o) * (1 - ease(t, E["date"] + .14, .22)), shadow=.45, **W_)
        c.restore()
    if v > 0:
        g = ease(t, E["row"], .38); o = ease(t, E["out1"], E["end1"] - E["out1"]); m = ease(t, E["city"], .34); z = lerp(1, KD, g); X = lerp(540, lerp(540, XD, m), g); Y = lerp(YD, Y1, g); c.save()
        if v < 1: c.clipRect(skia.Rect.MakeLTRB(-50, yl + 4, 1130, 900))
        c.translate(X, Y + (1 - v) * 34 - 14 * o); c.scale(z, z); c.translate(-540, -YD); sw = lerp(-200, 1400, u01(t, E["date"] + .42, .62)) if g == 0 and t > E["date"] + .42 else None
        for ch, p, x, y, h in LD: letter(c, p, x, y, h, depth=lerp(50, 30 / KD * .8, g), a=1 - o, rx=62 * o, sweep=sw, shadow=.45, **B_)
        c.restore()
    e = soft(t, E["line"], .42)
    if e > 0 and v < 1: w = lerp(WP / 2, 395, v); bar(c, 540 - w, 540 - w + 2 * w * e, yl, a=1 - ease(t, E["date"] + .26, .14))
    if t >= E["css"]:
        for a, b, t0 in ((0, 3, E["css"]), (3, 8, E["grand"]), (8, 12, E["prix"])): fold(c, LC[a:b], t, t0, .32, .016, E["out1"], depth=40, **W_)
    if t >= E["city"]:
        u = soft(t, E["city"] + .10, .30); o = ease(t, E["out1"], .18); letter(c, pin_path(96), XP, Y1 - 6 - 40 * (1 - u) - 14 * o, 96, depth=22, a=min(1, u * 1.8) * (1 - o), shadow=.4, **W_); fold(c, LB, t, E["city"] + .14, .28, .012, E["out1"], depth=24, **B_)


# ------------------------------------------------------------------ 4. KOSTA / VIN on the ceiling beam, then TRENER / VIN ZEMUN on the wall (planes given in the tracked 720p frame, x1.5)
def quad(w, h, pts):
    A, B = [], []
    for (x, y), (X, Y) in zip([(0, 0), (w, 0), (w, h), (0, h)], [(1.5 * a, 1.5 * b) for a, b in pts]): A += [[x, y, 1, 0, 0, 0, -X * x, -X * y], [0, 0, 0, x, y, 1, -Y * x, -Y * y]]; B += [X, Y]
    return np.append(np.linalg.solve(np.array(A, float), np.array(B, float)), 1).reshape(3, 3)
QK = quad(1000, 360, [(56, 112), (668, 46), (668, 282), (56, 306)])
KS = 312 / ANTON.cap; WK = ANTON.glyphs("KOSTA", KS, .02)[1]; LK = layout(ANTON, "KOSTA", KS, 24 + WK / 2, 176, .02); VS = 132 / ANTON.cap; LV = layout(ANTON, "VIN", VS, 30 + ANTON.glyphs("VIN", VS, .03)[1] / 2, 434, .03)
def rise(c, L, t, t0, y_mask, d=.34, st=.026, **pal):
    """Aleksa's name card: letters slide up out of a slot"""
    c.save(); c.clipRect(skia.Rect.MakeLTRB(-60, -400, 1100, y_mask))
    for i, (ch, p, x, y, h) in enumerate(L):
        u = soft(t, t0 + i * st, d)
        if u > 0: letter(c, p, x, y + (1 - u) * (h + 40), h, a=min(1, u * 3), **pal)
    c.restore()
def name(c, t):
    if t >= E["kosta"]: rise(c, LK, t, E["kosta"], 350, depth=26, shadow=.5, **W_)
    if t >= E["vin"]: rise(c, LV, t, E["vin"], 514, .28, .02, depth=16, shadow=.45, **B_)
QW = quad(1000, 330, [(30, 276), (700, 200), (700, 474), (30, 474)])
TS = 74 / ANTON.cap; ZS = 112 / ANTON.cap; XR = 352; wid = lambda w, k, tr: ANTON.glyphs(w, k, tr)[1]
LT = layout(ANTON, "TRENER", TS, XR - wid("TRENER", TS, .03) / 2, 92, .03); LV2 = layout(ANTON, "VIN", ZS, XR - wid("VIN", ZS, .02) / 2, 204, .02); LZ = layout(ANTON, "ZEMUN", ZS, 1004 - wid("ZEMUN", ZS, .02) / 2, 204, .02)
def trainer(c, t):
    for ch, p, x, y, h in LV2: letter(c, p, x, y, h, depth=16, shadow=.42, **W_)
    fold(c, LT, t, E["trener"], .30, .018, depth=11, shadow=.4, **B_); fold(c, LZ, t, E["zemun"], .32, .020, depth=16, shadow=.42, **W_)
QF = quad(1000, 420, [(14, 1010), (268, 930), (300, 1050), (30, 1150)])
def mat_print(c, t, t0=14.42):
    u = ease(t, t0, .4); w = skia.Path()
    for s, y, h, col in (("CSS", 0, 190, BLUE), ("GRAND PRIX", 224, 190, WHITE)):
        P, tw = ANTON.path(s, 100, .02); r = P.computeTightBounds(); k = h / r.height(); m = skia.Matrix(); m.setScale(min(k, 1000 / r.width()), k); m.preTranslate(-r.left(), -r.top()); q = skia.Path(); P.transform(m, q); c.save(); c.translate(0, y); c.drawPath(q, fill(col, .86 * u)); c.restore()


# ------------------------------------------------------------------ 5. DO 77 KG with Aleksa's ruler, on the wall above him
def ruler(c, t):
    if not E["ruler"] <= t < E["end3"]: return
    u = soft(t, E["ruler"], .34); o = ease(t, E["out3"], E["end3"] - E["out3"]); r = u01(t, E["run"], E["stop"] - E["run"]); v = lerp(62, 77, lerp(ss(r), ocubic(r), .5)); cx, y = 540, 388; c.save(); c.translate(0, 26 * (1 - u) - 14 * o); c.saveLayer(None, skia.Paint(Alphaf=u * (1 - o)))
    c.save(); hw = 420 * lerp(.55, 1, u); c.clipRect(skia.Rect.MakeLTRB(cx - hw, y - 60, cx + hw, y + 80)); gap = 27.0
    for k in range(int(v) - 18, int(v) + 20):
        X = cx + (k - v) * gap; f = max(0, 1 - abs(X - cx) / 420) ** .5; near = max(0, 1 - abs(k - v) / 2.2); h = (50 if k % 10 == 0 else 36 if k % 5 == 0 else 22) + 16 * near; lw = 6.5 if k % 10 == 0 else 4.8
        c.drawLine(X + 2, y - h / 2 + 5, X + 2, y + h / 2 + 5, line(NAVY, lw + 1, .75 * f, blur=3.5)); c.drawLine(X, y - h / 2, X, y + h / 2, line(mix("#FFFFFF", BLUE, near), lw, f))
    c.restore(); tri = skia.Path(); tri.moveTo(cx - 14, y - 56); tri.lineTo(cx + 14, y - 56); tri.lineTo(cx, y - 37); tri.close(); c.save(); c.translate(2, 5); c.drawPath(tri, fill(NAVY, .5, 3)); c.restore(); c.drawPath(tri, fill(BLUE)); c.restore()
    n = soft(t, E["num"], .26)
    if n > 0 and o < 1:
        q = round(t * 50) / 50; r1 = u01(q, E["run"], E["stop"] - E["run"]); s = str(int(round(lerp(62, 77, lerp(ss(r1), ocubic(r1), .5))))); a = min(1, n * 1.6) * (1 - o); yy = 206 + 18 * (1 - n) - 14 * o; hit = ease(t, E["stop"] - .06, .16); pal = {k: tuple(mix(x, z, hit) for x, z in zip(W_[k], B_[k])) if k in ("face", "side") else B_[k] for k in B_}; L = layout(ANTON, s, 224 / ANTON.cap, cx, yy, .01); L77 = layout(ANTON, "77", 224 / ANTON.cap, cx, yy, .01); half = ANTON.glyphs("77", 224 / ANTON.cap, .01)[1] / 2
        for j, (ch, p, x, y1, h) in enumerate(L): letter(c, p, L77[j][2], y1, h, depth=44, a=a, shadow=.45, **pal)
        k = 82 / ANTON.cap; base = yy + 112 - 41; w1 = ANTON.glyphs("DO", k, .02)[1]; w2 = ANTON.glyphs("KG", k, .02)[1]
        for w, x in (("DO", cx - half - 34 - w1 / 2), ("KG", cx + half + 34 + w2 / 2)):
            for ch, p, xx, y1, h in layout(ANTON, w, k, x, base, .02): letter(c, p, xx, y1, h, depth=20, a=a, shadow=.4, **W_)


# ------------------------------------------------------------------ 6. three categories, one travelling accent
CATS = ("YOUTH", "BEGINNER", "INTERMEDIATE"); CK = 92 / ANTON.cap; CW = ANTON.glyphs(CATS[2], CK, .02)[1]; CX0 = 540 - CW / 2 + 16; CY = (134, 254, 374); LCAT = [layout(ANTON, s, CK, CX0 + ANTON.glyphs(s, CK, .02)[1] / 2, y, .02) for s, y in zip(CATS, CY)]
def cats(c, t):
    if t < E["cats"]: return
    T = (E["youth"], E["beg"], E["inter"]); on = [ease(t, T[0] - .06, .18), ease(t, T[1] - .08, .22), ease(t, T[2] - .08, .22)]; act = (on[0] * (1 - on[1]), on[1] * (1 - on[2]), on[2]); o = ease(t, E["out4"], 23.66 - E["out4"])
    y = CY[0] + (CY[1] - CY[0]) * on[1] + (CY[2] - CY[1]) * on[2]; a = on[0] * (1 - o)
    if a > 0: x = CX0 - 34; h = 46; c.drawLine(x + 2, y - h + 7, x + 2, y + h + 7, line(NAVY, 10, .45 * a, blur=5)); c.drawLine(x, y - h, x, y + h, line(BLUE, 22, .30 * a, blur=10)); c.drawLine(x, y - h, x, y + h, line(BLUE, 10, a))
    for j, L in enumerate(LCAT):
        k = act[j]; pal = {q: tuple(mix(m, z, k) for m, z in zip(W_[q], B_[q])) if q in ("face", "side") else B_[q] for q in B_}
        if k * (1 - o) > .02:
            for ch, p, x, yy, h in L: c.save(); c.translate(x, yy - 14 * o); c.drawPath(p, line(BLUE, 16, .34 * k * (1 - o), blur=15)); c.restore()
        dim = lerp(1, .74 + .26 * k, on[0]); c.saveLayer(None, skia.Paint(Alphaf=dim)); fold(c, L, t, E["cats"] + j * .09, .30, .010, E["out4"] + (0 if j < 2 else .02), depth=18, shadow=.42, od=.14, **pal); c.restore()


# ------------------------------------------------------------------ 7. closing sign: 20.02. over HALA SL(pin)DES
FX, FY, FW = 742, 566, 612; LSL = layout(ANTON, "SLODES", fit(ANTON, "SLODES", FW), FX, FY); CS = LSL[0][4]; XL = FX - FW / 2
HS = 88 / ANTON.cap; LH = layout(ANTON, "HALA", HS, XL + ANTON.glyphs("HALA", HS, .012)[1] / 2 + 4, FY - CS / 2 - 74)
YB = 432; SBG = fit(ANTON, "20.02.", 900); LBG = layout(ANTON, "20.02.", SBG, 540, YB); KB = 92 / LBG[0][4]; XE = XL + 450 * KB + 2; YE = FY - CS / 2 - 74 - 44 - 78
def closing(c, t):
    if t < E["date2"]: return
    g = ease(t, E["shrink"], .46); z = lerp(1, KB, g); c.save(); c.translate(lerp(540, XE, g), lerp(YB, YE, g)); c.scale(z, z); c.translate(-540, -YB); sw = lerp(-200, 1400, u01(t, E["date2"] + .38, .5)) if g == 0 and t > E["date2"] + .38 else None
    fold(c, LBG, t, E["date2"], .30, .018, depth=lerp(54, 150, g), sweep=sw, **B_); c.restore()
    if t < E["hala"]: return
    fold(c, LH, t, E["hala"], .28, .016, depth=20, shadow=.4, **W_)
    for i, (ch, p, x, y, h) in enumerate(LSL):
        t0 = E["hala"] + .05 + i * .020
        if ch != "O": fold(c, [(ch, p, x, y, h)], t, t0, .32, 0, depth=46, sweep=lerp(300, 1300, u01(t, E["slodes"] + .20, .7)) if t > E["slodes"] + .2 else None, **B_); continue
        u = soft(t, t0 + .02, .34)
        if u <= 0: continue
        k = t - E["slodes"] - .04
        if 0 < k < .8: q = u01(k, 0, .8); r = ocubic(q); c.drawOval(skia.Rect.MakeLTRB(x - 40 - 150 * r, y + h * .5 - 8 - 34 * r, x + 40 + 150 * r, y + h * .5 + 8 + 34 * r), line(BLUE, 7 * (1 - q) + 1, .8 * (1 - q)))
        letter(c, pin_path(h * 1.16), x, y - h * .08 - 104 * (1 - u), h, depth=46, dz=40 * (1 - u), a=min(1, u * 1.6), shadow=.45, **W_)
