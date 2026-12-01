"""Teksture za 3D radni prostor: graded verzije klipova, pravi skopovi (waveform,
vektorskop, histogram) izracunati iz kadra, talasni oblik voice-overa za audio traku."""
import os, json, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from config import A, B, VO_SRC
from grade import to_f, to_u8, flat, cinematic, luma

OUT = B("tex"); os.makedirs(OUT, exist_ok=True)
FONT = A("fonts", "Inter-Medium.ttf")
BLUE = (60, 150, 255)

clips = json.load(open(A("clips", "clips.json")))
for c in clips:
    im = Image.open(A("clips", c["name"] + ".png")).convert("RGB")
    a = to_f(im)
    Image.fromarray(to_u8(cinematic(a))).save(os.path.join(OUT, c["name"] + "_graded.png"))
    Image.fromarray(to_u8(flat(a))).save(os.path.join(OUT, c["name"] + "_flat.png"))

def panel(w, h):
    im = Image.new("RGBA", (w, h), (8, 10, 14, 255))
    return im, ImageDraw.Draw(im)

def label(d, txt, xy, size=34, fill=(150, 160, 175, 255)):
    d.text(xy, txt, font=ImageFont.truetype(FONT, size), fill=fill)

def scopes(name, graded):
    src = Image.open(os.path.join(OUT, name + ("_graded" if graded else "_flat") + ".png")).convert("RGB")
    a = to_f(src.resize((480, int(480 * src.size[1] / src.size[0]))))
    h, w = a.shape[:2]
    # waveform (luma po koloni)
    W, H = 1024, 640
    wf = np.zeros((H, W), np.float32)
    L = luma(a)
    xs = (np.arange(w) * (W - 1) / (w - 1)).astype(int)
    for y in range(h):
        ys = ((1 - L[y]) * (H - 1)).astype(int)
        np.add.at(wf, (ys, xs), 1)
    wf = np.clip(wf / (wf.max() * 0.08 + 1e-6), 0, 1) ** 0.6
    im, d = panel(W, H)
    arr = np.array(im).astype(np.float32)
    col = np.array([*BLUE, 255], np.float32)
    arr[..., :3] = arr[..., :3] * (1 - wf[..., None]) + col[:3] * wf[..., None]
    im = Image.fromarray(arr.astype(np.uint8)); d = ImageDraw.Draw(im)
    for g in range(1, 4):
        d.line([(0, g * H // 4), (W, g * H // 4)], fill=(40, 46, 58, 255), width=2)
    label(d, "TALASNI OBLIK", (24, 18))
    im.save(os.path.join(OUT, "scope_wave_%s.png" % ("post" if graded else "pre")))
    # vektorskop
    S = 640
    vs = np.zeros((S, S), np.float32)
    r, g, b = a[..., 0].ravel(), a[..., 1].ravel(), a[..., 2].ravel()
    Y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    cb = (b - Y) / 1.8556; cr = (r - Y) / 1.5748
    px = ((cb * 1.6 + 0.5) * (S - 1)).astype(int).clip(0, S - 1)
    py = ((0.5 - cr * 1.6) * (S - 1)).astype(int).clip(0, S - 1)
    np.add.at(vs, (py, px), 1)
    vs = np.clip(vs / (vs.max() * 0.05 + 1e-6), 0, 1) ** 0.5
    vs = np.array(Image.fromarray((vs * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))) / 255.0
    im, d = panel(S, S)
    d.ellipse([20, 20, S - 20, S - 20], outline=(40, 46, 58, 255), width=3)
    d.line([(S // 2, 20), (S // 2, S - 20)], fill=(30, 36, 46, 255), width=2)
    d.line([(20, S // 2), (S - 20, S // 2)], fill=(30, 36, 46, 255), width=2)
    arr = np.array(im).astype(np.float32)
    arr[..., :3] = arr[..., :3] * (1 - vs[..., None]) + np.array([230, 235, 245])[None, None] * vs[..., None]
    im = Image.fromarray(arr.astype(np.uint8)); d = ImageDraw.Draw(im)
    label(d, "VEKTORSKOP", (24, 18), 30)
    im.save(os.path.join(OUT, "scope_vec_%s.png" % ("post" if graded else "pre")))
    # histogram RGB
    W, H = 1024, 400
    im, d = panel(W, H)
    arr = np.array(im).astype(np.float32)
    for ch, colr in enumerate([(255, 70, 70), (70, 230, 120), (80, 140, 255)]):
        hist, _ = np.histogram(a[..., ch], bins=W, range=(0, 1))
        hist = hist / (hist.max() + 1e-6)
        hist = np.convolve(hist, np.ones(9) / 9, "same")
        for x in range(W):
            hh = int(hist[x] * (H - 70))
            arr[H - 10 - hh:H - 10, x, :3] += np.array(colr) * 0.45
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(im)
    label(d, "HISTOGRAM", (24, 18))
    im.save(os.path.join(OUT, "scope_hist_%s.png" % ("post" if graded else "pre")))

scopes("clip_01", True)
scopes("clip_01", False)

# talasni oblik voice-overa (audio traka na timeline-u)
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", VO_SRC, "-ac", "1", "-ar", "8000", "-f", "f32le", "-"],
                     capture_output=True).stdout
sig = np.frombuffer(raw, np.float32)
W, H = 2048, 160
env = np.array([np.abs(c).max() if len(c) else 0 for c in np.array_split(sig, W)])
env = env / (env.max() + 1e-6)
im = Image.new("RGBA", (W, H), (10, 22, 34, 255)); d = ImageDraw.Draw(im)
for x in range(W):
    hh = env[x] * (H * 0.45)
    d.line([(x, H / 2 - hh), (x, H / 2 + hh)], fill=(90, 200, 160, 255))
im.save(os.path.join(OUT, "vo_wave.png"))

# UI natpisi za 3D
def tag(txt, fn, w=512, h=96, size=44, fill=(200, 208, 220, 255)):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.text((8, (h - size) // 2 - 4), txt, font=ImageFont.truetype(A("fonts", "Inter-SemiBold.ttf"), size), fill=fill)
    im.save(os.path.join(OUT, fn))
for t in ["V1", "V2", "V3", "A1", "A2"]:
    tag(t, "tag_%s.png" % t, 128, 96)
tag("00:00:13:16", "tag_tc.png", 512, 96, 52, (230, 236, 245, 255))
tag("PREGLED", "tag_preview.png")
print("ok")
