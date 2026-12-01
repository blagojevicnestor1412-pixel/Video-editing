"""Pravi standardizovane placeholder kadrove iz YouTube thumbnail-a kanala 10thplanetbelgrade.
Shorts thumbnail-i sadrze vertikalni kadar u sredini (pillarbox) -> isecamo 9:16.
Rezultat: assets/clips/clip_XX.png (+ clips.json sa orijentacijom).
Kada ubacis prave klipove, stavi assets/clips/clip_XX.mp4 sa istim brojem - make_demos.py
i build_portfolio.py ih koriste umesto slike."""
import json, os
from PIL import Image, ImageFilter, ImageEnhance
from config import A

SRC = A("clips_src")
OUT = A("clips")
os.makedirs(OUT, exist_ok=True)

# (fajl, orijentacija, opis)
CLIPS = [
    ("thumb_w_HE5BzDaUc.jpg", "h", "Grappling Industries - mec na tatamiju"),
    ("thumb_8Q9M2RPlPS0.jpg", "v", "Short - takmicenje, rezultat"),
    ("thumb_Bzr8tD9tvyQ.jpg", "v", "Short - nocni vlog"),
    ("thumb_FbY5iOccZiY.jpg", "v", "Short - intervju"),
    ("thumb_WctCHZ8fL_E.jpg", "v", "Short - CJEPAJ TO"),
    ("thumb_-P0fVWUNKvM.jpg", "h", "Vlog - ADCC Serbia"),
    ("thumb_YtZmjIHQifI.jpg", "h", "Vlog - VIN Challenge"),
    ("thumb_lohzesa56Aw.jpg", "v", "Short - najava vloga"),
]

meta = []
for i, (fn, o, desc) in enumerate(CLIPS, 1):
    im = Image.open(os.path.join(SRC, fn)).convert("RGB")
    w, h = im.size
    if fn == "thumb_YtZmjIHQifI.jpg":          # 640x480 sa crnim trakama
        im = im.crop((0, 60, 640, 420)); w, h = im.size
    if o == "v":
        cw = int(h * 9 / 16)
        x0 = (w - cw) // 2
        im = im.crop((x0, 0, x0 + cw, h)).resize((1080, 1920), Image.LANCZOS)
    else:
        im = im.resize((1920, 1080), Image.LANCZOS)
    im = im.filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2))
    name = "clip_%02d" % i
    im.save(os.path.join(OUT, name + ".png"))
    meta.append(dict(name=name, orient=o, desc=desc, source="youtube.com/@10thplanetbelgrade (thumbnail)"))
json.dump(meta, open(os.path.join(OUT, "clips.json"), "w"), indent=1, ensure_ascii=False)
print("ok", len(meta))
