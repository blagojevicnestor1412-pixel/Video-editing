"""All scenes side by side on one picture (review board before the final render): python3 board.py WORK OUT.jpg"""
import sys
from multiprocessing import Pool
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
SC = [(100, "Obraćanje, čist kadar"), (190, "Prvi „sledeći put”"), (300, "Datum iza glave"), (402, "Datum, turnir, Beograd"), (548, "Kosta / VIN"), (620, "Trener / VIN Zemun"), (668, "Titlovi"),
      (786, "Titlovi umesto štampe"), (869, "Do 77 kg"), (1005, "„da brineš”"), (1132, "Kategorije"), (1205, "Dva prsta, 20.02."), (1277, "Hala Slodes"), (1304, "Dlan ispred natpisa")]
def cell(a):
    from render import Scene
    return cv2.cvtColor(Scene(a[0]).compose(a[1])[0], cv2.COLOR_BGR2RGB)
if __name__ == "__main__":
    with Pool(4) as p: T = p.map(cell, [(sys.argv[1], f) for f, _ in SC], chunksize=1)
    w, h, g, lab, C = 540, 960, 26, 92, 7; R = (len(SC) + C - 1) // C; im = Image.new("RGB", (C * (w + g) + g, R * (h + lab + g) + g), "#0E1822"); d = ImageDraw.Draw(im); F = "/usr/share/fonts/opentype/inter/InterDisplay-SemiBold.otf"; f1, f2 = ImageFont.truetype(F, 33), ImageFont.truetype(F, 26)
    for i, ((f, name), t) in enumerate(zip(SC, T)):
        x, y = g + (i % C) * (w + g), g + (i // C) * (h + lab + g); im.paste(Image.fromarray(t).resize((w, h), Image.LANCZOS), (x, y)); d.text((x + 2, y + h + 12), f"{i + 1}. {name}", font=f1, fill="#FFFFFF"); d.text((x + 2, y + h + 54), f"{f / 50:.2f} s", font=f2, fill="#78C2FF")
    im.save(sys.argv[2], quality=93); print(im.size)
