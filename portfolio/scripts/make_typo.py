"""Tipografija kao zasebni klipovi sa alfa kanalom (ProRes 4444, 2160x3840).
Svaki element je poseban fajl -> u Premiere-u je na svom mestu na V3/V4/V5 i lako se menja.
Ime / titula / kontakt se menjaju u config.py, pa: python3 make_typo.py"""
import os, sys, json
from PIL import Image, ImageDraw
from config import *
from lib2d import *

OUT = B("layers"); os.makedirs(OUT, exist_ok=True)
FD_B = "InterDisplay-Bold.otf"; FD_SB = "InterDisplay-SemiBold.otf"; FD_BL = "InterDisplay-Black.otf"
F_M = "Inter-Medium.ttf"; F_SB = "Inter-SemiBold.ttf"; F_R = "Inter-Regular.ttf"

CLIPS = []   # (track, start, end, file, opis) -> za XML i finalni kompozit

def clip(track, name, start, end, desc):
    def deco(fn):
        path = os.path.join(OUT, name + ".mov")
        CLIPS.append(dict(track=track, start=start, end=end, file=os.path.relpath(path, ROOT), desc=desc))
        if only and name not in only:
            return fn
        w = ProResWriter(path)
        for fr in range(start, end):
            im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            fn(im, fr - start, end - start)
            w.write(im)
        w.close()
        print("ok", name, end - start, flush=True)
        return fn
    return deco

only = set(sys.argv[1:])

def apple_word(im, text, cx, cy, t, dur, fnt, colors=None, tin=12, tout=8, track_from=0.30, track_to=0.03,
               shadow=False, scale_from=1.0, underline=False):
    """ulaz: siroki razmak + blur -> ostro; izlaz: blur + fade"""
    e = ease_out_expo(t / tin)
    x = clamp((t - (dur - tout)) / tout)
    trk = lerp(track_from, track_to, e) * fnt.size
    spr = text_sprite(text, fnt, trk, colors)
    a = e * (1 - ease_in(x))
    bl = (1 - e) * 22 + ease_in(x) * 16
    sc = lerp(scale_from, 1.0, e)
    yo = (1 - e) * 40 - ease_in(x) * 40
    if shadow:
        place(im, shadow_of(spr, 40, 0.7), cx, cy + yo + 12, a * 0.9, 0, sc)
    place(im, spr, cx, cy + yo, a, bl, sc)
    if underline:
        u = ease_out(clamp((t - 6) / 14)) * (1 - ease_in(x))
        wln = int(spr.width * 0.42 * u)
        if wln > 2:
            d = ImageDraw.Draw(im)
            y = int(cy + fnt.size * 0.78)
            d.rounded_rectangle([cx - wln / 2, y, cx + wln / 2, y + 10], 5, fill=(*BLUE, int(255 * a)))

def cascade(im, text, cx, cy, t, dur, fnt, color=WHITE, stagger=1.2, tout=7, tracking=0.06):
    """kineticka tipografija: slova padaju jedno za drugim (stagger u frejmovima)"""
    adv = [fnt.getlength(c) for c in text]
    trk = tracking * fnt.size
    total = sum(adv) + trk * (len(text) - 1)
    x0 = cx - total / 2
    xo = clamp((t - (dur - tout)) / tout)
    for i, c in enumerate(text):
        tt = t - i * stagger
        e = ease_out_expo(tt / 10)
        if e <= 0: x0 += adv[i] + trk; continue
        spr = text_sprite(c, fnt, 0, [color])
        a = e * (1 - ease_in(xo))
        place(im, spr, x0 + adv[i] / 2, cy + (1 - e) * fnt.size * 0.6 - ease_in(xo) * 30, a, (1 - e) * 10)
        x0 += adv[i] + trk

# ---------------------------------------------------------------- S2: licnost
g = f(T["godina"]) - 3; j = f(T["jiujitsu"]) - 2; k = f(T["kreativnost"]) - 2
YB = 3020
@clip("V3", "T01_16_GODINA", g, j, "16 GODINA")
def _(im, t, d):
    s = "16 GODINA"
    apple_word(im, s, W / 2, YB, t, d, font(FD_B, 250), [BLUE, BLUE] + [WHITE] * 7, underline=True)

@clip("V3", "T02_DISCIPLINA", j, k, "DISCIPLINA")
def _(im, t, d):
    apple_word(im, "DISCIPLINA", W / 2, YB, t, d, font(FD_B, 250), underline=True)

@clip("V3", "T03_KREATIVNOST", k, 292, "KREATIVNOST")
def _(im, t, d):
    apple_word(im, "KREATIVNOST", W / 2, YB, t, d, font(FD_B, 236), underline=True, tout=10)

# ---------------------------------------------------------------- S3: formati + tehnike
r0 = f(T["reels"]) - 3; c0 = f(T["cinematic"]) - 2
@clip("V3", "T04_REELSOVI", r0, c0, "REELSOVI")
def _(im, t, d):
    cascade(im, "REELSOVI", W / 2, 600, t, d, font(FD_BL, 200), stagger=1.0, tout=5)

@clip("V3", "T05_CINEMATIC_VLOGOVI", c0, 402, "CINEMATIC VLOGOVI")
def _(im, t, d):
    cascade(im, "CINEMATIC", W / 2, 520, t, d, font(FD_BL, 190), stagger=1.0, tout=6)
    cascade(im, "VLOGOVI", W / 2, 740, t - 4, d - 4, font(FD_B, 150), color=BLUE, stagger=1.0, tout=6)

def tech(num, title):
    def fn(im, t, d):
        e = ease_out_expo(t / 12); x = clamp((t - (d - 6)) / 6)
        a = e * (1 - ease_in(x))
        # broj
        place(im, text_sprite(num, font(F_SB, 84), 6, [BLUE]), W / 2, 380 + (1 - e) * 30, a, (1 - e) * 8)
        # linija
        dd = ImageDraw.Draw(im); wl = int(220 * e * (1 - ease_in(x)))
        if wl > 2:
            dd.rectangle([W / 2 - wl / 2, 470, W / 2 + wl / 2, 476], fill=(*BLUE, int(255 * a)))
        cascade(im, title, W / 2, 600, t - 2, d - 2, font(FD_B, 128), stagger=0.8, tout=6, tracking=0.08)
    return fn

D = DEMO
clip("V3", "T06_KOLOR_KOREKCIJA", D["grade"][0] + 2, D["grade"][1], "01 KOLOR KOREKCIJA")(tech("01", "KOLOR KOREKCIJA"))
clip("V3", "T07_PRACENJE_POKRETA", D["track"][0], D["track"][1], "02 PRAĆENJE POKRETA")(tech("02", "PRAĆENJE POKRETA"))
clip("V3", "T08_PROMENA_BRZINE", D["speed"][0], D["speed"][1], "03 PROMENA BRZINE")(tech("03", "PROMENA BRZINE"))
clip("V3", "T09_MASKIRANJE", D["mask"][0], D["mask"][1] + 4, "04 MASKIRANJE")(tech("04", "MASKIRANJE"))
clip("V3", "T10_3D_TRANZICIJE", D["mask"][1] + 4, 600, "05 3D TRANZICIJE")(tech("05", "3D TRANZICIJE"))

# ---------------------------------------------------------------- S4: UMETNOST PRICANJA PRICE
u0, p0, q0 = f(T["umetnost"]) - 1, f(T["pricanja"]) - 1, f(T["price"]) - 1
END4 = 738
@clip("V3", "T11_UMETNOST_PRICANJA_PRICE", u0, END4, "UMETNOST PRIČANJA PRIČE")
def _(im, t, d):
    fr = u0 + t
    xo = clamp((fr - (END4 - 10)) / 10)
    for word, start, y, size, col in (("UMETNOST", u0, 1640, 255, WHITE), ("PRIČANJA", p0, 1930, 255, WHITE),
                                      ("PRIČE", q0, 2260, 360, BLUE)):
        tt = fr - start
        if tt < 0: continue
        e = ease_out_expo(tt / 7)
        fnt = font(FD_BL, size)
        spr = text_sprite(word, fnt, 0.04 * size, [col] * len(word))
        sc = lerp(1.35, 1.0, e) * lerp(1.0, 0.96, ease_in(xo))
        a = e * (1 - ease_in(xo))
        place(im, shadow_of(spr, 45, 0.8), W / 2, y + 14, a, 0, sc)
        place(im, spr, W / 2, y, a, (1 - e) * 18 + ease_in(xo) * 20, sc)

# ---------------------------------------------------------------- S5: ime, titula, kontakt
n0 = f(T["pocetak"]) + 2
@clip("V3", "T12_IME", n0, NF, "IME: " + NAME)
def _(im, t, d):
    apple_word(im, NAME, W / 2, 1330, t, d + 20, font(FD_SB, 156), tin=22, track_from=0.55, track_to=0.10, tout=1)

@clip("V4", "T13_TITULA", n0 + 12, NF, "TITULA: " + TITLE)
def _(im, t, d):
    cols = [BLUE if c == "&" else (205, 212, 222) for c in TITLE]
    apple_word(im, TITLE, W / 2, 1560, t, d + 20, font(F_M, 76), cols, tin=18, track_from=0.7, track_to=0.32, tout=1)

@clip("V5", "T14_KONTAKT", n0 + 26, NF, "KONTAKT (placeholder): %s | %s" % (CONTACT_1, CONTACT_2))
def _(im, t, d):
    e = ease_out_expo(t / 16)
    fnt = font(F_R, 68)
    s1 = text_sprite(CONTACT_1, fnt, 3, [(225, 230, 238)] * len(CONTACT_1))
    s2 = text_sprite(CONTACT_2, fnt, 3, [(225, 230, 238)] * len(CONTACT_2))
    gap = 90
    total = s1.width + s2.width + gap
    y = 1990 + (1 - e) * 30
    place(im, s1, W / 2 - total / 2 + s1.width / 2, y, e, (1 - e) * 10)
    place(im, s2, W / 2 + total / 2 - s2.width / 2, y, e, (1 - e) * 10)
    dd = ImageDraw.Draw(im)
    xm = W / 2 - total / 2 + s1.width + gap / 2 - 2
    dd.rectangle([xm, y - 34, xm + 4, y + 30], fill=(*BLUE, int(255 * e)))

json.dump(CLIPS, open(B("layers_typo.json"), "w"), indent=1, ensure_ascii=False)
print("typo done", len(CLIPS))
