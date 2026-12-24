"""Sequence A, "krupna 3D tipografija": Archivo Black with shallow relief, held still on the wall behind Kosta.
Design space 1080x1920. V2 letter heights are noted next to every size; the goal is 1.20x, or the full frame width where that comes first.

AB is Archivo Black at its normal width, AX is the same weight in the family's own ExtraCondensed cut (nothing is stretched):
long words use AX so they can grow in height, short ones use AB."""
import os
import numpy as np
import skia
import graphics as g
from graphics import BLUE, B_, D_, NAVY, W_, bar, ease, quad, soft, ss
from mg import Type, fill, layout, letter, lerp, line, mix, ocubic, pin_path, u01
from tl import E
FD = os.path.dirname(os.path.abspath(__file__)) + "/fonts/"
AX, AB = Type(FD + "Archivo-ExtraCondensedBlack.ttf"), Type(FD + "ArchivoBlack-Regular.ttf")
TR = -.022                                                                  # tight, but the side walls of neighbours never touch
wid = lambda f, s, cap, tr=TR: f.glyphs(s, cap / f.cap, tr)[1]
cap_for = lambda f, s, w, tr=TR: 100 * w / wid(f, s, 100, tr)
lay = lambda f, s, cap, cx, cy, tr=TR: layout(f, s, cap / f.cap, cx, cy, tr)
left = lambda f, s, cap, x0, cy, tr=TR: lay(f, s, cap, x0 + wid(f, s, cap, tr) / 2, cy, tr)


def relief(c, p, x, y, h, a=1.0, glow=0, **k):
    if glow and a > .02: c.save(); c.translate(x, y); c.drawPath(p, line(BLUE, 20, glow * a, blur=18)); c.restore()
    letter(c, p, x, y, h, a=a, **k)
def fold(c, L, t, t0, d=.34, st=.016, out=None, depth=26, sweep=None, shadow=.5, od=.18, glow=0, **pal):
    """letters tip out of the wall one after another; out: they tip back in"""
    for i, (ch, p, x, y, h) in enumerate(L):
        u = soft(t, t0 + i * st, d); o = 0 if out is None else ease(t, out + i * st * .35, od)
        if u <= 0 or o >= 1: continue
        relief(c, p, x, y + 16 * (1 - u) - 14 * o, h, a=min(1, u * 1.9) * (1 - o), glow=glow * u, depth=depth, rx=-70 * (1 - u) + 58 * o, dz=26 * (1 - u), sweep=sweep, shadow=shadow, **pal)


# ------------------------------------------------------------------ 1-3. SLEDECI / PUT? -> 20.02. -> CSS GRAND PRIX + date, pin, BEOGRAD
C1 = 218; Y1 = 84 + C1 / 2; L1 = lay(AX, "SLEDEĆI", C1, 540, Y1); X1R = 540 + wid(AX, "SLEDEĆI", C1) / 2                       # V2: 180
C2Q = 138; WQ = wid(AX, "PUT?", C2Q); C2 = min(cap_for(AX, "PUT", WQ), 190); Y2 = 338; XQ = X1R + 24 - WQ / 2                     # row two stands free to the right of his head; PUT takes the room of the "?"
LQ = lay(AX, "PUT?", C2Q, XQ, Y2 + C2Q / 2); LP = lay(AX, "PUT", C2, XQ, Y2 + C2 / 2)
CD = cap_for(AX, "20.02.", 1034, -.03); YD = 52 + CD / 2; LD = lay(AX, "20.02.", CD, 540, YD, -.03)                             # V2: 298
CC = 196; YC = 38 + CC / 2; CG = cap_for(AX, "GRAND PRIX", 1026); YG = 38 + CC + 20 + CG / 2; LG = lay(AX, "GRAND PRIX", CG, 540, YG); XL = 540 - 513
LC = left(AX, "CSS", CC, XL, YC); CR = 89; KD = CR / CD; YR1, YR2 = 38 + CR / 2, 38 + CC - CR / 2; WB = wid(AX, "BEOGRAD", CR); XB = 1053 - WB; LB = left(AX, "BEOGRAD", CR, XB, YR2); PH = 112; XP = XB - 24 - PH * .33; XD = XP - PH * .33 + wid(AX, "20.02.", CR, -.03) / 2
def sign_next(c, t):
    if t < E["next_in"] or t > E["end1"]: return
    v = ease(t, E["date"], .42); y0 = Y2 + C2 + 34; yt = YD - CD / 2 - 40; yl = lerp(y0, yt, v)                               # the underline lifts the question away and leaves the date behind it
    if v < 1:
        q = ease(t, E["q_out"], .42); c.save()
        if v > 0: c.clipRect(skia.Rect.MakeLTRB(-50, -700, 1130, yl - 6))
        dy = yl - y0; f = 1 - ease(t, E["date"] + .14, .24)
        for i, (ch, p, x, y, h) in enumerate(L1):
            u = soft(t, E["next_in"] + i * .016, .34)
            if u > 0: relief(c, p, x, y + 16 * (1 - u) + dy, h, a=min(1, u * 1.9) * f, depth=26, rx=-70 * (1 - u), dz=26 * (1 - u), shadow=.5, **W_)
        for i, (ch, p, x, y, h) in enumerate(LQ):
            u = soft(t, 3.60 + i * .018, .32); z = 1
            if u <= 0: continue
            if ch == "?":
                if q < 1: relief(c, p, x + 40 * q, y + 14 * (1 - u) + dy, h, a=min(1, u * 1.9) * (1 - q) * f, depth=22, rx=-70 * (1 - u), ry=46 * q, dz=26 * (1 - u), shadow=.45, **B_)
                continue
            _, _, xb, yb, hb = LP[i]; z = lerp(1, hb / h, q); c.save(); c.translate(lerp(x, xb, q), lerp(y, yb, q) + 14 * (1 - u) + dy); c.scale(z, z); c.translate(-540, -y)
            relief(c, p, 540, y, h, a=min(1, u * 1.9) * f, depth=22, rx=-70 * (1 - u), dz=26 * (1 - u), shadow=.45, **W_); c.restore()
        c.restore()
    if v > 0:
        k = ease(t, E["row"], .40); o = ease(t, E["out1"], E["end1"] - E["out1"]); z = lerp(1, KD, k); c.save()
        if v < 1: c.clipRect(skia.Rect.MakeLTRB(-50, yl + 4, 1130, 900))
        c.translate(lerp(540, XD, k), lerp(YD, YR1, k) + (1 - v) * 34 - 14 * o); c.scale(z, z); c.translate(-540, -YD); sw = lerp(-200, 1400, u01(t, E["date"] + .42, .62)) if k == 0 and t > E["date"] + .42 else None
        for ch, p, x, y, h in LD: relief(c, p, x, y, h, a=1 - o, glow=.20, depth=lerp(30, 60, k), rx=58 * o, sweep=sw, shadow=.5, **B_)
        c.restore()
    e = soft(t, E["line"], .42); X0, X1 = XQ - WQ / 2, XQ + WQ / 2
    if e > 0 and v < 1: a0, a1 = lerp(X0, 60, v), lerp(X1, 1020, v); bar(c, a0, a0 + (a1 - a0) * e, yl, a=1 - ease(t, E["date"] + .26, .14))
    if t >= E["css"]: fold(c, LC, t, E["css"], .34, .024, E["out1"], depth=26, **W_); fold(c, LG[:5], t, E["grand"], .32, .016, E["out1"], depth=24, **W_); fold(c, LG[5:], t, E["prix"], .32, .016, E["out1"], depth=24, **W_)
    if t >= E["city"]:
        u = soft(t, E["city"], .32); o = ease(t, E["out1"], .18); relief(c, pin_path(PH), XP, YR2 - 6 - 40 * (1 - u) - 14 * o, PH, depth=18, a=min(1, u * 1.8) * (1 - o), shadow=.45, **W_); fold(c, LB, t, E["city"] + .05, .28, .012, E["out1"], depth=18, glow=.18, **B_)


# ------------------------------------------------------------------ 4. KOSTA / VIN on the ceiling beam, VIN ... ZEMUN on the wall
KC = cap_for(AX, "KOSTA", 1112, -.034); LK = left(AX, "KOSTA", KC, -70, 176, -.034); VC = 158; LV = left(AX, "VIN", VC, -62, 366 + VC / 2, 0)      # V2: 312 and 132
def name(c, t):
    if t >= E["kosta"]: g.rise(c, LK, t, E["kosta"], 356, depth=20, shadow=.5, **W_)
    if t >= E["vin"]: g.rise(c, LV, t, E["vin"], 366 + VC + 22, .28, .02, depth=14, shadow=.45, **B_)
ZC = 124; LV2 = left(AX, "VIN", ZC, 350 - wid(AX, "VIN", ZC, -.01), 196, -.01); LZ = left(AX, "ZEMUN", ZC, 1017 - wid(AX, "ZEMUN", ZC, -.045), 196, -.045)   # V2: 112
def trainer(c, t):
    for ch, p, x, y, h in LV2: relief(c, p, x, y, h, depth=14, shadow=.45, **W_)
    fold(c, LZ, t, E["zemun"], .34, .020, depth=14, shadow=.45, **W_)


# ------------------------------------------------------------------ 5. DO 77 KG
C7 = 269; Y7 = 58 + C7 / 2; CK = 98                                          # V2: 224 and 82
def ruler(c, t):
    if not E["ruler"] <= t < E["end3"]: return
    u = soft(t, E["ruler"], .34); o = ease(t, E["out3"], E["end3"] - E["out3"]); r = u01(t, E["run"], E["stop"] - E["run"]); v = lerp(62, 77, lerp(ss(r), ocubic(r), .5)); cx, y = 540, 416; c.save(); c.translate(0, 26 * (1 - u) - 14 * o); c.saveLayer(None, skia.Paint(Alphaf=u * (1 - o)))
    c.save(); hw = 490 * lerp(.55, 1, u); c.clipRect(skia.Rect.MakeLTRB(cx - hw, y - 60, cx + hw, y + 80)); gap = 31.0
    for k in range(int(v) - 18, int(v) + 20):
        X = cx + (k - v) * gap; f = max(0, 1 - abs(X - cx) / 490) ** .5; near = max(0, 1 - abs(k - v) / 2.2); h = (54 if k % 10 == 0 else 40 if k % 5 == 0 else 25) + 16 * near; lw = 8 if k % 10 == 0 else 5.8
        c.drawLine(X + 2, y - h / 2 + 5, X + 2, y + h / 2 + 5, line(NAVY, lw + 1, .75 * f, blur=3.5)); c.drawLine(X, y - h / 2, X, y + h / 2, line(mix("#FFFFFF", BLUE, near), lw, f))
    c.restore(); tri = skia.Path(); tri.moveTo(cx - 16, y - 62); tri.lineTo(cx + 16, y - 62); tri.lineTo(cx, y - 40); tri.close(); c.save(); c.translate(2, 5); c.drawPath(tri, fill(NAVY, .5, 3)); c.restore(); c.drawPath(tri, fill(BLUE)); c.restore()
    n = soft(t, E["num"], .26)
    if n > 0 and o < 1:
        q = round(t * 50) / 50; r1 = u01(q, E["run"], E["stop"] - E["run"]); s = str(int(round(lerp(62, 77, lerp(ss(r1), ocubic(r1), .5))))); a = min(1, n * 1.6) * (1 - o); yy = Y7 + 18 * (1 - n) - 14 * o; hit = ease(t, E["stop"] - .06, .16); pal = {k: tuple(mix(x, z, hit) for x, z in zip(W_[k], B_[k])) if k in ("face", "side") else B_[k] for k in B_}; L77 = lay(AB, "77", C7, cx, yy); half = wid(AB, "77", C7) / 2
        for j, (ch, p, x, y1, h) in enumerate(lay(AB, s, C7, cx, yy)): relief(c, p, L77[j][2], y1, h, a=a, glow=.24 * hit, depth=28, shadow=.5, **pal)
        base = yy + C7 / 2 - CK / 2
        for L in (left(AB, "DO", CK, cx - half - 26 - wid(AB, "DO", CK), base), left(AB, "KG", CK, cx + half + 26, base)):
            for ch, p, x, y1, h in L: relief(c, p, x, y1, h, a=a, depth=16, shadow=.45, **W_)


# ------------------------------------------------------------------ 6. three categories, one travelling accent
CT = 126; CX0 = 54; CY = tuple(44 + CT / 2 + i * (CT + 19) for i in range(3)); LCAT = [left(AX, s, CT, CX0, y, -.030) for s, y in zip(g.CATS, CY)]       # V2: 115
def cats(c, t):
    if t < E["cats"]: return
    T = (E["youth"], E["beg"], E["inter"]); on = [ease(t, T[0] - .06, .18), ease(t, T[1] - .08, .22), ease(t, T[2] - .08, .22)]; act = (on[0] * (1 - on[1]), on[1] * (1 - on[2]), on[2]); o = ease(t, E["out4"], 23.66 - E["out4"])
    y = CY[0] + (CY[1] - CY[0]) * on[1] + (CY[2] - CY[1]) * on[2]; a = on[0] * (1 - o)
    if a > 0: x = CX0 - 30; h = 60; c.drawLine(x + 2, y - h + 7, x + 2, y + h + 7, line(NAVY, 12, .45 * a, blur=5)); c.drawLine(x, y - h, x, y + h, line(BLUE, 24, .30 * a, blur=10)); c.drawLine(x, y - h, x, y + h, line(BLUE, 12, a))
    for j, L in enumerate(LCAT):
        k = act[j]; pal = {q: tuple(mix(m, z, k) for m, z in zip(W_[q], B_[q])) if q in ("face", "side") else B_[q] for q in B_}
        dim = lerp(1, .74 + .26 * k, on[0]); c.saveLayer(None, skia.Paint(Alphaf=dim)); fold(c, L, t, E["cats"] + j * .09, .30, .010, E["out4"] + (0 if j < 2 else .02), depth=16, shadow=.46, od=.14, glow=.36 * k, **pal); c.restore()


# ------------------------------------------------------------------ 7. closing sign: 20.02. and HALA over SL(pin)DES
SX = 26; TS = -.034; PW = .66 * 1.10; CS = 1018 / ((wid(AX, "SL", 100, TS) + wid(AX, "DES", 100, TS)) / 100 + PW + .10); YS = 200 + CS / 2
_a = SX + wid(AX, "SL", CS, TS) + .05 * CS; LSL = left(AX, "SL", CS, SX, YS, TS) + [("O", None, _a + PW * CS / 2, YS, CS)] + left(AX, "DES", CS, _a + PW * CS + .05 * CS, YS, TS); CH = 126; YH = 56 + CH / 2                     # V2: 231, HALA 106, date 88
WDS = wid(AX, "20.02.", CH, -.03); LH = left(AX, "HALA", CH, SX + WDS + 62, YH); CBG = cap_for(AX, "20.02.", 1016, -.03); YB = 410; LBG = lay(AX, "20.02.", CBG, 540, YB, -.03); KB = CH / CBG
def closing(c, t, zoom=1.0):
    """zoom: scale of the plate at t; the big date keeps its size while the reframe settles, so its ends stay in the picture"""
    if t < E["date2"]: return
    k = ease(t, E["shrink"], .46); z = lerp(1 / zoom, KB, k); c.save(); c.translate(lerp(540, SX + WDS / 2, k), lerp(YB, YH, k)); c.scale(z, z); c.translate(-540, -YB); sw = lerp(-200, 1400, u01(t, E["date2"] + .38, .5)) if k == 0 and t > E["date2"] + .38 else None
    fold(c, LBG, t, E["date2"], .32, .018, depth=lerp(32, 58, k), sweep=sw, glow=.20, **B_); c.restore()
    if t < E["hala"]: return
    fold(c, LH, t, E["hala"], .28, .016, depth=18, **W_)
    for i, (ch, p, x, y, h) in enumerate(LSL):
        t0 = E["hala"] + .05 + i * .020
        if ch != "O": fold(c, [(ch, p, x, y, h)], t, t0, .32, 0, depth=28, glow=.22, sweep=lerp(200, 1300, u01(t, E["slodes"] + .20, .7)) if t > E["slodes"] + .2 else None, **B_); continue
        u = soft(t, t0 + .02, .34)
        if u <= 0: continue
        k = t - E["slodes"] - .04
        if 0 < k < .8: q = u01(k, 0, .8); r = ocubic(q); c.drawOval(skia.Rect.MakeLTRB(x - 40 - 150 * r, y + h * .5 - 8 - 34 * r, x + 40 + 150 * r, y + h * .5 + 8 + 34 * r), line(BLUE, 7 * (1 - q) + 1, .8 * (1 - q)))
        relief(c, pin_path(h * 1.10), x, y - h * .05 - 104 * (1 - u), h, depth=28, dz=40 * (1 - u), a=min(1, u * 1.6), shadow=.5, **W_)


# ------------------------------------------------------------------ CSS GRAND PRIX printed on the mat (only while there is free mat)
QF = quad(1000, 640, [(74, 1030), (280, 988), (302, 1118), (72, 1170)])
def mat_print(c, t, t0=14.36):
    u = ease(t, t0, .30) * (1 - ease(t, 15.04, .22))
    if u <= 0: return
    for s, y, h, col in (("CSS", 0, 300, BLUE), ("GRAND PRIX", 340, 300, "#F3F8FC")):
        P, tw = AX.path(s, 100, -.01); r = P.computeTightBounds(); k = min(h / r.height(), 1000 / r.width()); m = skia.Matrix(); m.setScale(k, k); m.preTranslate(-r.left(), -r.top()); q = skia.Path(); P.transform(m, q); c.save(); c.translate(0, y); c.drawPath(q, fill(col, .88 * u)); c.restore()
SIZES = {"SLEDEĆI": (C1, 180), "PUT": (C2, 180), "20.02.": (CD, 298), "CSS": (CC, 147), "GRAND PRIX": (CG, 147), "BEOGRAD": (CR, 88), "KOSTA": (KC, 312), "VIN ZEMUN": (ZC, 112), "77": (C7, 224), "kategorije": (CT, 115), "SLODES": (CS, 231), "HALA": (CH, 106)}
if __name__ == "__main__": print({k: f"{a:.0f}/{b} = {a / b:.2f}x" for k, (a, b) in SIZES.items()})
