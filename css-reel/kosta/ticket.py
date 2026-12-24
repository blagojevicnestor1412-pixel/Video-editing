"""Sequence B, "animirana ulaznica": everything is flat print on paper. The phrase "sledeci put" is only the outline of a ticket;
one slanted edge turns it into the printed ticket for 20.02. The same ticket gives a stub (77 KG), a window (categories) and the closing sign.
Design space 1080x1920. No rotation in depth, no relief: Barlow Condensed Black Italic, thin lines, a little paper grain."""
import os
import numpy as np
import skia
import graphics as g
from graphics import BLUE, NAVY, ease, quad, soft, ss
from mg import Type, fill, lerp, line, mix, ocubic, rgb, u01
from tl import E
BC = Type(os.path.dirname(os.path.abspath(__file__)) + "/fonts/BarlowCondensed-BlackItalic.ttf")
PAPER, WHITE, INK, SL = "#F6FAFD", "#FFFFFF", "#123150", .2126                # SL = tan 12 deg, the slant of the letters, of the edge and of the wipes
TR = -.022


# ------------------------------------------------------------------ paper, ink, cut shapes
def _grain():
    r = np.random.default_rng(20); n = 1024; f = np.zeros((n, n), np.float32); import cv2
    fine = cv2.GaussianBlur(r.normal(0, 1, (n, n)).astype(np.float32), (0, 0), .8); fib = cv2.GaussianBlur(r.normal(0, 1, (n, n)).astype(np.float32), (0, 0), sigmaX=9, sigmaY=.8); cloud = cv2.GaussianBlur(r.normal(0, 1, (n, n)).astype(np.float32), (0, 0), 26)
    f = .5 * fine / fine.std() + .55 * fib / fib.std() + .5 * cloud / cloud.std(); a = np.clip(f, -3, 3) / 3; out = []
    for sg, amt in ((a, 26), (-a, 34)):                                      # dark fibres on the paper; paper showing through the ink
        al = (np.clip(sg, 0, 1) * amt).astype(np.uint8); v = np.zeros((n, n, 4), np.uint8); v[..., 3] = al
        if amt == 34: v[..., :3] = al[..., None]
        im = skia.Image.fromarray(v, colorType=skia.kBGRA_8888_ColorType); sf = skia.Surface(n, n); sf.getCanvas().drawImage(im, 0, 0); out.append(sf.makeImageSnapshot())      # converted once: a raw array would be converted again at every draw
    return out
DARK, WORN = _grain()
def _paint(img): p = skia.Paint(AntiAlias=True); m = skia.Matrix(); m.setScale(.62, .62); p.setShader(img.makeShader(skia.TileMode.kRepeat, skia.TileMode.kRepeat, skia.SamplingOptions(skia.FilterMode.kLinear, skia.MipmapMode.kLinear), m)); return p
GRAIN = {id(i): _paint(i) for i in (DARK, WORN)}                             # kept and copied: setShader repacks the whole picture on every call
def grain(img, a): p = skia.Paint(GRAIN[id(img)]); p.setAlphaf(a); return p
def sheet(x0, y0, x1, y1, r=22, bites=(), br=19):
    """a ticket: rounded corners, half circles punched where it tears"""
    p = skia.Path(); p.addRoundRect(skia.Rect.MakeLTRB(x0, y0, x1, y1), r, r)
    for x, y in bites: q = skia.Path(); q.addCircle(x, y, br); p = skia.Op(p, q, skia.PathOp.kDifference_PathOp)
    return p
def paper(c, p, col=PAPER, a=1.0, shadow=.42):
    if shadow: c.save(); c.translate(7, 15); c.drawPath(p, fill(NAVY, shadow * a, 20)); c.restore(); c.save(); c.translate(1, 3); c.drawPath(p, fill(NAVY, .30 * a, 3)); c.restore()
    c.drawPath(p, fill(col, a)); c.drawPath(p, grain(DARK, a)); c.drawPath(p, line(mix(col, "#FFFFFF", .6), 2, .8 * a))
def dash(c, x0, y0, x1, y1, col=BLUE, w=4.5, on=13, off=13, a=1.0): p = line(col, w, a, skia.Paint.kButt_Cap); p.setPathEffect(skia.DashPathEffect.Make([on, off], 0)); c.drawLine(x0, y0, x1, y1, p)
wid = lambda s, cap, tr=TR: BC.glyphs(s, cap / BC.cap, tr)[1]
cap_for = lambda s, w, tr=TR: 100 * w / wid(s, 100, tr)
def word(c, s, cap, x, cy, col, a=1.0, al=0.0, tr=TR, off=.030, sh=.30, worn=True, blur=0):
    """flat print; off: hard second impression in navy, as a fraction of the letter height"""
    P, w = BC.path(s, cap / BC.cap, tr, al); c.save(); c.translate(x, cy + cap / 2)
    if sh: c.save(); c.translate(cap * off, cap * off * 1.15); c.drawPath(P, fill(NAVY, sh * a, blur)); c.restore()
    c.drawPath(P, fill(col, a))
    if worn: c.drawPath(P, grain(WORN, a))
    c.restore(); return w
def edge(c, x, y0, y1, a=1.0):
    """the travelling edge: white paper cut with a blue hairline and a short shadow ahead of it; x is taken at y = 300"""
    q = lambda y, d=0: (x + d - (y - 300) * SL, y); s = skia.Path(); s.moveTo(*q(y0)); s.lineTo(*q(y1)); s.lineTo(*q(y1, 46)); s.lineTo(*q(y0, 46)); s.close(); sp = skia.Paint(AntiAlias=True)
    sp.setShader(skia.GradientShader.MakeLinear([skia.Point(x, 300), skia.Point(x + 46, 300 + 46 * SL)], [rgb(NAVY, .42 * a).toColor(), rgb(NAVY, 0).toColor()])); c.drawPath(s, sp)
    c.drawLine(*q(y0), *q(y1), line("#FFFFFF", 13, a, skia.Paint.kButt_Cap)); c.drawLine(*q(y0, -8), *q(y1, -8), line(BLUE, 5, a, skia.Paint.kButt_Cap))
def side(x, left): p = skia.Path(); X = -400 if left else 1500; p.moveTo(x + 300 * SL + 200 * SL, -200); p.lineTo(X, -200); p.lineTo(X, 1500); p.lineTo(x - 1200 * SL, 1500); p.close(); return p


# ------------------------------------------------------------------ 1. outline ticket SLEDECI PUT? -> one edge -> printed ticket
TK = (24, 30, 1056, 628); TY = 506; TICKET = sheet(*TK, bites=((24, TY), (1056, TY)))
C1 = cap_for("SLEDEĆI", 912); Y1 = 100 + C1 / 2; X1 = 64; CQ = 122; XQ = 1026                                                          # V2: 180
CD = cap_for("20.02.", 968, -.03); YD = 58 + CD / 2                          # V2: 298
CC = 190; YC = 54 + CC / 2; CG = cap_for("GRAND PRIX", 976); YG = 54 + CC + 18 + CG / 2; CB = 88; YB1, YB2 = 54 + CB / 2, 54 + CC - CB / 2     # V2: 147, 147, 88
def outline(c, t):
    u = soft(t, E["next_in"], .62); m = skia.PathMeasure(TICKET, False); n = m.getLength(); c.drawPath(TICKET, fill(NAVY, .16 * ease(t, E["next_in"] + .1, .4)))
    s = skia.Path(); m.getSegment(0, n * u, s, True); c.save(); c.translate(3, 6); c.drawPath(s, line(NAVY, 9, .40, blur=6)); c.restore(); c.drawPath(s, line(BLUE, 8)); a = ease(t, 3.62, .30); dash(c, 56, TY, 56 + 968 * a, TY, BLUE, 4.5)
    for w, cap, x, y, al, t0 in (("SLEDEĆI", C1, X1, Y1, 0, E["next_in"]), ("PUT?", CQ, XQ, TY - 26 - CQ / 2, 1.0, 3.60)):
        v = soft(t, t0, .30)
        if v > 0: c.save(); c.clipPath(side(lerp(x - al * wid(w, cap) - 80, x + (1 - al) * wid(w, cap) + 90, v), True), skia.ClipOp.kIntersect, True); word(c, w, cap, x - 34 * (1 - v), y, WHITE, al=al, worn=False, sh=.55, off=.035, blur=1.2); c.restore()
def put(c, s, cap, A, B, k, col, z=1.0): cap0, x0, y0 = A; cap1, x1, y1 = B; q = lerp(cap0, cap1, k) / cap1; c.save(); c.translate(lerp(x0, x1, k), lerp(y0, y1, k)); c.scale(q, q); word(c, s, cap1, 0, 0, col); c.restore()
def printed(c, k):
    """k 0: the date leads; k 1: the competition leads. One continuous move between the two"""
    paper(c, TICKET); dash(c, 56, TY, 1024, TY)
    for i in range(7): y = TY + 24 + i * 15; c.drawLine(52, y, 1028, y, line(BLUE, 1.6, .6))
    put(c, "20.02.", CD, (CD, 56, YD), (CB, 56, YB1), k, BLUE); put(c, "BEOGRAD", CB, (62, 56, 447), (CB, 56, YB2), k, BLUE)
    put(c, "CSS", CC, (48, 1024 - wid("CSS", 48), 420), (CC, 1022 - wid("CSS", CC), YC), k, INK); put(c, "GRAND PRIX", CG, (48, 1024 - wid("GRAND PRIX", 48), 475), (CG, 52, YG), k, INK)
def sign_next(c, t):
    x = lerp(-120, 1260, ss(u01(t, 4.40, .84))); o = ease(t, 8.12, .40)
    if o >= 1: return
    c.save(); c.translate(0, -720 * o * o)
    if x < 1255: c.save(); c.clipPath(side(x, False), skia.ClipOp.kIntersect, True); outline(c, t); c.restore()
    if x > -115: c.save(); c.clipPath(side(x, True), skia.ClipOp.kIntersect, True); printed(c, ease(t, 6.20, .62)); c.restore()
    if -115 < x < 1255: edge(c, x, TK[1] - 26, TK[3] + 26)
    c.restore()


# ------------------------------------------------------------------ 2. KOSTA as a poster: his drop uncovers it, the leg that swings to the right takes it away
KA = -10; KC = cap_for("KOSTA", 1012, -.035); KY = 372                        # V2: 312 in the ceiling plane, about 281 on screen
def name(c, t):
    y = lerp(-250, 330, soft(t, 9.54, .46)); x = lerp(-820, 760, ss(u01(t, 10.46, .46))); a = 1 - ease(t, 10.84, .1)
    if t < 9.54 or a <= 0: return
    c.save(); c.translate(540, KY); c.rotate(KA); r = skia.Path(); r.addRect(skia.Rect.MakeLTRB(-900, -900, 900, y)); q = skia.Path(); q.moveTo(x + 600 * SL, -600); q.lineTo(1500, -600); q.lineTo(1500, 600); q.lineTo(x - 600 * SL, 600); q.close()
    c.save(); c.clipPath(r, skia.ClipOp.kIntersect, True); c.clipPath(q, skia.ClipOp.kIntersect, True)
    P, w = BC.path("KOSTA", KC / BC.cap, -.035, .5); c.translate(0, KC / 2)
    c.save(); c.translate(10, 20); c.drawPath(P, fill(NAVY, .50, 13)); c.restore(); c.save(); c.translate(11, 13); c.drawPath(P, fill(BLUE)); c.restore(); c.drawPath(P, fill(PAPER)); c.drawPath(P, grain(DARK, 1)); c.translate(0, -KC / 2)
    for d, h in ((KC / 2 + 34, 7), (KC / 2 + 50, 3)): c.drawLine(-760, d, 760, d, line(BLUE, h, 1, skia.Paint.kButt_Cap)); c.drawLine(-760, -d, 760, -d, line(BLUE, h, 1, skia.Paint.kButt_Cap))
    c.restore()
    if y < 320: c.drawLine(-760, y, 760, y, line("#FFFFFF", 9, 1, skia.Paint.kButt_Cap)); c.drawLine(-760, y - 6, 760, y - 6, line(BLUE, 4, 1, skia.Paint.kButt_Cap))
    c.restore()


# ------------------------------------------------------------------ 3. VIN ZEMUN: one printed line along the wall, first only drawn, filled when he says it
QW = g.QW; VC = 130; VY = 196                                                 # V2: 112
def club(c, t):
    e = soft(t, 11.06, .50); a, b = VY - VC / 2 - 26, VY + VC / 2 + 26
    for y, w in ((a, 6), (b, 6)): c.drawLine(3, y + 4, 3 + 1140 * e, y + 4, line(NAVY, w, .35, skia.Paint.kButt_Cap, blur=3)); c.drawLine(0, y, 1140 * e, y, line(BLUE, w, 1, skia.Paint.kButt_Cap))
    f = ss(u01(t, 12.08, .42))
    for s, x in (("VIN", 344 - wid("VIN", VC)), ("ZEMUN", 1003 - wid("ZEMUN", VC))):
        P, w = BC.path(s, VC / BC.cap, TR); c.save(); c.translate(x, VY + VC / 2); o = ease(t, 11.10 if s == "VIN" else 11.22, .34); c.drawPath(P, line(NAVY, 7, .30 * o, blur=3)); c.drawPath(P, line(WHITE, 5.5, o))
        c.clipPath(side(lerp(-140, 1140, f) - x, True), skia.ClipOp.kIntersect, True); c.save(); c.translate(6, 8); c.drawPath(P, fill(NAVY, .42, 3)); c.restore(); c.drawPath(P, fill(PAPER)); c.drawPath(P, grain(DARK, 1)); c.restore()


# ------------------------------------------------------------------ 4. CSS GRAND PRIX, small, printed on the free mat
QF = quad(1000, 640, [(72, 1046), (330, 992), (354, 1132), (68, 1200)])
def mat_print(c, t):
    u = ease(t, 14.38, .34) * (1 - ease(t, 15.50, .24))
    if u <= 0: return
    for s, y, col in (("CSS", 0, BLUE), ("GRAND PRIX", 344, PAPER)):
        P, _ = BC.path(s, 100, -.01); r = P.computeTightBounds(); k = min(300 / r.height(), 1000 / r.width()); m = skia.Matrix(); m.setScale(k, k); m.preTranslate(-r.left(), -r.top()); q = skia.Path(); P.transform(m, q); c.save(); c.translate(0, y); c.drawPath(q, fill(col, .90 * u)); c.restore()


# ------------------------------------------------------------------ 5. the stub torn off the ticket: DO / 77 KG
SX0, SX1, SY1 = 112, 968, 492; STUB = sheet(SX0, 26, SX1, SY1, 18, [(SX0, 26 + 233 / 6 * (2 * i + 1)) for i in range(6)], 15); C7 = 269; CDO = 98; X7 = 540 - wid("77 KG", C7) / 2 + 8     # V2: 224 and 82
def stub(c, t):
    if t < 16.32 or t > 17.76: return
    d = 1 - soft(t, 16.32, .44); o = ease(t, 17.40, .34); c.save(); c.translate(0, -620 * d - 620 * o * o); paper(c, STUB); word(c, "DO", CDO, X7 + 14, 58 + CDO / 2, INK)
    for i in range(6): y = 66 + i * 16; c.drawLine(X7 + wid("DO", CDO) + 52 - i * 3.4, y, 912 - i * 3.4, y, line(BLUE, 2.2, .75))
    p = soft(t, 16.58, .30)
    if p > 0: z = lerp(1.07, 1, p); cy = 180 + C7 / 2; c.save(); c.translate(540, cy); c.scale(z, z); c.translate(-540, -cy); word(c, "77 KG", C7, X7, cy, BLUE, a=min(1, p * 1.5), sh=.55, off=.026); c.restore()
    c.restore()


# ------------------------------------------------------------------ 6. one wide window, the categories roll through it
WN = (24, 40, 1056, 436); WC = 238; WINDOW = sheet(*WN, bites=((24, WC), (1056, WC)), br=22); INNER = (50, 64, 1030, 412); GAP = 318
ROLL = [("SVE KATEGORIJE", cap_for("SVE KATEGORIJE", 896)), ("YOUTH", 236), ("BEGINNER", cap_for("BEGINNER", 912)), ("INTERMEDIATE", cap_for("INTERMEDIATE", 928, -.030))]                       # V2: 115
def cats(c, t):
    if t < 20.88: return
    d = 1 - soft(t, 20.88, .36); o = ease(t, 23.42, .26); c.save(); c.translate(0, -560 * d - 560 * o * o); paper(c, WINDOW); r = skia.Path(); r.addRoundRect(skia.Rect.MakeLTRB(*INNER), 10, 10)
    q = sum(ss(u01(t, a, b)) for a, b in ((21.66, .40), (22.18, .30), (22.80, .34))); c.save(); c.clipPath(r, skia.ClipOp.kIntersect, True)
    for i, (s, cap) in enumerate(ROLL):
        y = WC + (i - q) * GAP; dash(c, 70, y + GAP / 2, 1010, y + GAP / 2, a=.9); k = max(0, 1 - abs(i - q) * 1.6); word(c, s, cap, 536 - 4 * (cap > 150), y, mix(mix(INK, PAPER, .55), INK, k), al=.5, tr=-.030 if i == 3 else TR)
    c.restore(); c.drawPath(r, line(BLUE, 4.5))
    for x, s in ((50, 1), (1030, -1)): p = skia.Path(); p.moveTo(x, WC - 17); p.lineTo(x + 20 * s, WC); p.lineTo(x, WC + 17); p.close(); c.drawPath(p, fill(BLUE))
    c.restore()


# ------------------------------------------------------------------ 7. the first ticket returns and opens into HALA SLODES
CS = cap_for("SLODES", 984, -.030); CH = 134; YH = 56 + CH / 2; YS = 56 + CH + 20 + CS / 2; CT = 124; XP = 612                         # V2: 231, 106, 88
def final(c):
    paper(c, TICKET); word(c, "HALA", CH, 58, YH, INK); dash(c, XP + 20, 48, XP - 8, 56 + CH + 8); word(c, "20.02.", CT, 1022, YH, BLUE, al=1.0, tr=-.03, sh=.40); word(c, "SLODES", CS, 50, YS, INK, tr=-.030)
    y = YS + CS / 2 + 24; dash(c, 56, y, 1024, y); cg = 74; word(c, "CSS GRAND PRIX", cg, 1022, y + 22 + cg / 2, BLUE, al=1.0, sh=.40)
def closing(c, t, zoom=1.0):
    d = 1 - soft(t, 23.62, .40); x = lerp(-120, 1260, ss(u01(t, 24.52, .66))); c.save(); c.translate(540, 330); c.scale(1 / zoom, 1 / zoom); c.translate(-540, -330 - 760 * d)
    if x < 1255: c.save(); c.clipPath(side(x, False), skia.ClipOp.kIntersect, True); printed(c, 0); c.restore()
    if x > -115: c.save(); c.clipPath(side(x, True), skia.ClipOp.kIntersect, True); final(c); c.restore()
    if -115 < x < 1255: edge(c, x, TK[1] - 26, TK[3] + 26)
    c.restore()
SIZES = {"SLEDEĆI": (C1, 180), "20.02.": (CD, 298), "CSS": (CC, 147), "GRAND PRIX": (CG, 147), "BEOGRAD": (CB, 88), "KOSTA": (KC, 281), "VIN ZEMUN": (VC, 112), "77": (C7, 224), "YOUTH": (236, 115), "BEGINNER": (ROLL[2][1], 115), "INTERMEDIATE": (ROLL[3][1], 115), "SLODES": (CS, 231), "HALA": (CH, 106)}
if __name__ == "__main__": print({k: f"{a:.0f}/{b} = {a / b:.2f}x" for k, (a, b) in SIZES.items()})
