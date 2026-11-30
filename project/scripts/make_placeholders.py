"""Privremene, jasno oznacene zamene za originalne materijale (UI aplikacije,
logo, bedzevi prodavnica). Koriste se SAMO kada u assets/ nema pravih fajlova."""
import os
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "build", "placeholders")
os.makedirs(OUT, exist_ok=True)
FB = "/usr/share/fonts/truetype/montserrat/Montserrat-Bold.ttf"
FM = "/usr/share/fonts/truetype/montserrat/Montserrat-Medium.ttf"

def font(p, s): return ImageFont.truetype(p, s)

def ctext(d, y, txt, f, fill, W):
    w = d.textlength(txt, font=f)
    d.text(((W - w) / 2, y), txt, font=f, fill=fill)

# UI ekrani 1170x2532 – neutralan siv "wireframe" + natpis PLACEHOLDER
for i in range(1, 4):
    W, H = 1170, 2532
    im = Image.new("RGB", (W, H), (28, 29, 32))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 260], fill=(38, 40, 44))
    for r in range(5):
        y = 360 + r * 400
        d.rounded_rectangle([70, y, W - 70, y + 340], 36, fill=(44, 46, 51), outline=(70, 72, 78), width=3)
        d.rounded_rectangle([110, y + 40, 470, y + 300], 24, fill=(60, 62, 68))
        d.rounded_rectangle([510, y + 70, W - 130, y + 110], 12, fill=(70, 72, 78))
        d.rounded_rectangle([510, y + 150, W - 330, y + 185], 12, fill=(60, 62, 68))
    d.rectangle([0, H - 230, W, H], fill=(38, 40, 44))
    ctext(d, 1100, "PLACEHOLDER", font(FB, 120), (255, 140, 40), W)
    ctext(d, 1250, "Ubaci originalni ekran aplikacije", font(FM, 52), (230, 230, 230), W)
    ctext(d, 1320, "assets/app/0%d.png" % i, font(FM, 52), (230, 230, 230), W)
    im.save(os.path.join(OUT, "app_%d.png" % i))

# logo placeholder (providna pozadina)
W, H = 1400, 520
im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(im)
d.rounded_rectangle([10, 10, W - 10, H - 10], 40, outline=(255, 255, 255, 255), width=10)
ctext(d, 120, "[ LOGO PLACEHOLDER ]", font(FB, 96), (255, 255, 255, 255), W)
ctext(d, 290, "assets/logo/logo.png", font(FM, 64), (255, 160, 60, 255), W)
im.save(os.path.join(OUT, "logo.png"))

# bedzevi prodavnica – NISU zvanicni, samo oznake mesta
for name, label in (("badge_1_appstore", "App Store"), ("badge_2_googleplay", "Google Play")):
    W, H = 600, 180
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([4, 4, W - 4, H - 4], 30, fill=(0, 0, 0, 230), outline=(200, 200, 200, 255), width=4)
    ctext(d, 30, label, font(FB, 64), (255, 255, 255, 255), W)
    ctext(d, 112, "placeholder badge", font(FM, 30), (170, 170, 170, 255), W)
    im.save(os.path.join(OUT, name + ".png"))
print("ok", OUT)
