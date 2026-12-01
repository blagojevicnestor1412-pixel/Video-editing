"""Zajednicka podesavanja za ceo PERSONAL PORTFOLIO projekat.
Izmeni IME / TITULU / KONTAKT ovde i ponovo pokreni make_typo.py + finish.sh."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = lambda *p: os.path.join(ROOT, "assets", *p)
B = lambda *p: os.path.join(ROOT, "build", *p)

# ---------- tekst (latinica) ----------
NAME = "NESTOR BLAGOJEVIĆ"
TITLE = "VIDEO EDITOR & CONTENT CREATOR"
CONTACT_1 = "@tvoj.instagram"          # <- izmeni
CONTACT_2 = "tvoj@email.com"           # <- izmeni

# ---------- format ----------
FPS = 30
W, H = 2160, 3840            # finalni izlaz
RW, RH = 1080, 1920          # 3D render (upscale x2 u finalu)
DUR = 28.0
NF = int(DUR * FPS)          # 840

def f(t):  # sekunde -> frejm (0-based)
    return int(round(t * FPS))

# ---------- voice-over: (raw_start, raw_end, timeline_start) ----------
VO_SRC = A("voice", "voiceover_original.m4a")
VO_SEGS = [
    (0.60, 5.55, 0.40),    # Mogao bih ... pokazem
    (5.60, 9.80, 5.60),    # Imam 16 godina ... kroz video
    (10.70, 16.32, 10.70), # Od dinamicnih ... paznju
    (16.32, 20.62, 19.40), # Jer dobra montaza ... prica
    (20.62, 22.40, 25.10), # A ovo je tek pocetak
]

def vo_time(raw):
    """raw vreme reci iz snimka -> vreme na timeline-u"""
    for rs, re_, ts in VO_SEGS:
        if rs - 0.05 <= raw <= re_ + 0.05:
            return raw - rs + ts
    raise ValueError(raw)

# kljucni trenuci (timeline sekunde)
T = dict(
    hook=0.0, editing=vo_time(3.24), pokazem=vo_time(4.60),
    godina=vo_time(5.88), jiujitsu=vo_time(7.12), kreativnost=vo_time(8.16), video=vo_time(9.48),
    reels=vo_time(11.58), cinematic=vo_time(12.24), obicne=vo_time(13.50), pretvaram=vo_time(14.10),
    privlaci=vo_time(15.08), jer=vo_time(16.40), umetnost=vo_time(19.06), pricanja=vo_time(19.62),
    price=vo_time(20.08), price_end=vo_time(20.54), a=vo_time(20.70), pocetak=vo_time(21.22),
    pocetak_end=vo_time(21.84),
)

# ---------- scene (frejmovi) ----------
S1 = (0, 160)
S2 = (160, 318)
S3_3D = (300, 408)       # 3D radni prostor do ulaska u monitor
DEMO = dict(             # 2D demonstracije preko celog ekrana (V2)
    grade=(405, 452), track=(452, 494), speed=(494, 534), mask=(534, 556))
S4 = (540, 752)
S5 = (750, NF)
RENDER_RANGES = [(0, 412), (528, NF)]   # sta Blender renderuje (ostalo pokriva V2)
