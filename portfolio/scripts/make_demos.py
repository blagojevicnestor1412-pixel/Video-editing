"""V2: demonstracije tehnika montaze preko celog ekrana (2160x3840, ProRes 4444).
Izvor: assets/clips/clip_XX.mp4 ako postoji (tvoj pravi klip), inace clip_XX.png (placeholder).
  D1 kolor korekcija (PRE/POSLE wipe)   D2 pracenje pokreta   D3 promena brzine   D4 maskiranje (alfa -> otkriva 3D)"""
import os, sys, json, subprocess, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from config import *
from lib2d import *
from grade import to_f, to_u8, flat, cinematic

OUT = B("layers"); os.makedirs(OUT, exist_ok=True)
CLIPS = []

def load_src(name, t=0.0):
    mp4 = A("clips", name + ".mp4")
    if os.path.exists(mp4):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.3f" % t, "-i", mp4, "-frames:v", "1",
                              "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True).stdout
        import io
        return Image.open(io.BytesIO(raw)).convert("RGB")
    return Image.open(A("clips", name + ".png")).convert("RGB")

def cover(src, scale=1.0, cx=0.5, cy=0.5, w=W, h=H):
    """cover-fit + zoom; (cx,cy) = centar u normalizovanim koord. izvora"""
    sw, sh = src.size
    base = max(w / sw, h / sh) * scale
    vw, vh = w / base, h / base
    x0 = clamp(cx * sw - vw / 2, 0, sw - vw); y0 = clamp(cy * sh - vh / 2, 0, sh - vh)
    im = src.transform((w, h), Image.EXTENT, (x0, y0, x0 + vw, y0 + vh), Image.BICUBIC)
    return im, (x0, y0, base)

def to_screen(geo, u, v, src):
    x0, y0, base = geo
    return ((u * src.size[0] - x0) * base, (v * src.size[1] - y0) * base)

def tc(fr):
    s = fr // FPS; return "00:00:%02d:%02d" % (s, fr % FPS)

def chrome(im, fr, a=1.0):
    d = ImageDraw.Draw(im)
    c = (255, 255, 255, int(110 * a)); L = 120; m = 90; th = 5
    for x, y, sx, sy in ((m, m, 1, 1), (W - m, m, -1, 1), (m, H - m, 1, -1), (W - m, H - m, -1, -1)):
        d.rectangle([min(x, x + sx * L), min(y, y + sy * th), max(x, x + sx * L), max(y, y + sy * th)], fill=c)
        d.rectangle([min(x, x + sx * th), min(y, y + sy * L), max(x, x + sx * th), max(y, y + sy * L)], fill=c)
    spr = text_sprite(tc(fr), font("Inter-SemiBold.ttf", 54), 4, [(235, 240, 248)])
    place(im, spr, W - 90 - spr.width / 2 + 30, 190, 0.85 * a)
    d.ellipse([W - 90 - spr.width + 40, 172, W - 90 - spr.width + 62, 194], fill=(255, 70, 70, int(230 * a)))

def demo(name, rng, desc, alpha=False):
    def deco(fn):
        s, e = rng
        path = os.path.join(OUT, name + ".mov")
        CLIPS.append(dict(track="V2", start=s, end=e, file=os.path.relpath(path, ROOT), desc=desc))
        if only and name not in only: return fn
        w = ProResWriter(path)
        for fr in range(s, e):
            im = fn(fr - s, e - s, fr)
            w.write(im)
        w.close(); print("ok", name, flush=True)
        return fn
    return deco
only = set(sys.argv[1:])

# ------------------------------------------------------------ D1 kolor korekcija
src1 = load_src("clip_05")
big = src1.resize((src1.width * 2, src1.height * 2), Image.LANCZOS)
G1 = Image.fromarray(to_u8(cinematic(to_f(big))))
F1 = Image.fromarray(to_u8(flat(to_f(big))))
@demo("D1_KOLOR_KOREKCIJA", DEMO["grade"], "Kolor korekcija PRE/POSLE (placeholder: clip_05)")
def _(t, d, fr):
    sc = lerp(1.04, 1.12, t / d)
    g, geo = cover(G1, sc, 0.5, 0.48); fl, _ = cover(F1, sc, 0.5, 0.48)
    p = ease_io((t - 8) / 26)
    xd = int(W * p)
    im = fl.copy()
    if xd > 0: im.paste(g.crop((0, 0, xd, H)), (0, 0))
    im = im.convert("RGBA")
    d_ = ImageDraw.Draw(im)
    if 0 < p < 1:
        glow = Image.new("RGBA", (80, H), (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
        gd.rectangle([30, 0, 50, H], fill=(120, 180, 255, 160)); glow = glow.filter(ImageFilter.GaussianBlur(14))
        im.alpha_composite(glow, (xd - 40, 0))
        d_.rectangle([xd - 4, 0, xd + 4, H], fill=(255, 255, 255, 255))
        cy = H * 0.5
        d_.ellipse([xd - 62, cy - 62, xd + 62, cy + 62], fill=(255, 255, 255, 255))
        for sgn in (-1, 1):
            d_.polygon([(xd + sgn * 14, cy - 18), (xd + sgn * 34, cy), (xd + sgn * 14, cy + 18)], fill=(20, 30, 45, 255))
    la = clamp((t - 4) / 6) * (1 - clamp((t - 40) / 6))
    for txt, x, vis in (("PRE", W - 330, xd < W - 420), ("POSLE", 330, xd > 420)):
        if vis:
            spr = text_sprite(txt, font("Inter-SemiBold.ttf", 64), 12, [(255, 255, 255)])
            pill = Image.new("RGBA", (spr.width + 20, 130), (0, 0, 0, 0))
            ImageDraw.Draw(pill).rounded_rectangle([0, 0, pill.width - 1, 129], 65, fill=(10, 14, 20, 170))
            place(im, pill, x, 3420, la); place(im, spr, x, 3420, la)
    chrome(im, fr)
    if t < 6:   # ulazak iz 3D monitora: blic
        wv = Image.new("RGBA", (W, H), (210, 230, 255, int(255 * (1 - t / 6) ** 2)))
        im.alpha_composite(wv)
    return im

# ------------------------------------------------------------ D2 pracenje pokreta
src2 = load_src("clip_02")
G2 = Image.fromarray(to_u8(cinematic(to_f(src2.resize((src2.width * 2, src2.height * 2), Image.LANCZOS)))))
TGT = (0.41, 0.40, 0.36, 0.27)   # centar u, v, sirina, visina (normalizovano)
trail = []
@demo("D2_PRACENJE_POKRETA", DEMO["track"], "Pracenje pokreta (placeholder: clip_02)")
def _(t, d, fr):
    sc = lerp(1.08, 1.30, ease_io(t / d)); cx = lerp(0.52, 0.44, ease_io(t / d)); cy = lerp(0.50, 0.46, ease_io(t / d))
    im, geo = cover(G2, sc, cx, cy); im = im.convert("RGBA")
    x0, y0 = to_screen(geo, TGT[0] - TGT[2] / 2, TGT[1] - TGT[3] / 2, G2)
    x1, y1 = to_screen(geo, TGT[0] + TGT[2] / 2, TGT[1] + TGT[3] / 2, G2)
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    lock = 10
    if t < lock:   # trazenje
        k = 1 - ease_out(t / lock)
        jx = math.sin(t * 2.3) * 120 * k; jy = math.cos(t * 1.7) * 90 * k
        s = 1 + 0.7 * k
        bx0, by0 = mx + jx - (mx - x0) * s, my + jy - (my - y0) * s
        bx1, by1 = mx + jx + (x1 - mx) * s, my + jy + (y1 - my) * s
        col = (255, 255, 255)
    else:
        bx0, by0, bx1, by1 = x0, y0, x1, y1; col = BLUE
    trail.append((mx, my)); del trail[:-10]
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d_ = ImageDraw.Draw(ov)
    L = 70; th = 7
    for (cx_, cy_, sx, sy) in ((bx0, by0, 1, 1), (bx1, by0, -1, 1), (bx0, by1, 1, -1), (bx1, by1, -1, -1)):
        d_.rectangle([min(cx_, cx_ + sx * L), min(cy_, cy_ + sy * th), max(cx_, cx_ + sx * L), max(cy_, cy_ + sy * th)], fill=(*col, 255))
        d_.rectangle([min(cx_, cx_ + sx * th), min(cy_, cy_ + sy * L), max(cx_, cx_ + sx * th), max(cy_, cy_ + sy * L)], fill=(*col, 255))
    if t >= lock:
        d_.rectangle([bx0, by0, bx1, by1], outline=(*BLUE, 90), width=3)
        for i, (px, py) in enumerate(trail):
            r = 4 + i * 0.8; d_.ellipse([px - r, py - r, px + r, py + r], fill=(*BLUE, int(60 + i * 18)))
    d_.line([mx - 40, my, mx + 40, my], fill=(*col, 230), width=4); d_.line([mx, my - 40, mx, my + 40], fill=(*col, 230), width=4)
    if lock <= t < lock + 6:   # blic na zakljucavanju
        r = 60 + (t - lock) * 70; a = int(200 * (1 - (t - lock) / 6))
        d_.ellipse([mx - r, my - r, mx + r, my + r], outline=(*BLUE, a), width=8)
    im.alpha_composite(ov)
    # tag koji prati subjekat
    ta = clamp((t - lock - 2) / 8)
    if ta > 0:
        e = ease_out_expo(ta)
        ax, ay = bx1 + 30, by0 + 40
        lx, ly = ax + 160 * e, ay - 120 * e
        d2 = ImageDraw.Draw(im)
        d2.line([ax, ay, lx, ly], fill=(255, 255, 255, int(220 * e)), width=4)
        spr = text_sprite("PAŽNJA", font("InterDisplay-Bold.otf", 92), 8, [(255, 255, 255)])
        bg = Image.new("RGBA", (spr.width + 10, 150), (0, 0, 0, 0))
        ImageDraw.Draw(bg).rounded_rectangle([0, 0, bg.width - 1, 149], 28, fill=(*BLUE, 235))
        px = min(lx + bg.width / 2, W - bg.width / 2 - 40)
        place(im, bg, px, ly, e); place(im, spr, px, ly, e)
        place(im, text_sprite("ZAKLJUČANO  ·  %d%%" % (min(99, 80 + t)), font("Inter-Medium.ttf", 46), 6, [(220, 230, 245)]),
              (bx0 + bx1) / 2, by1 + 70, e * 0.9)
    chrome(im, fr)
    return im

# ------------------------------------------------------------ D3 promena brzine
src3 = load_src("clip_03")
G3 = Image.fromarray(to_u8(cinematic(to_f(src3.resize((src3.width * 2, src3.height * 2), Image.LANCZOS)))))
def speed(t):
    if t < 8: return 1.0
    if t < 18: return lerp(1.0, 5.0, ease_io((t - 8) / 10))
    if t < 24: return 5.0
    if t < 30: return lerp(5.0, 0.2, ease_io((t - 24) / 6))
    return 0.2
d3 = DEMO["speed"][1] - DEMO["speed"][0]
ts = np.linspace(0, d3, 400); sp = np.array([speed(x) for x in ts])
cum = np.concatenate([[0], np.cumsum((sp[1:] + sp[:-1]) / 2 * np.diff(ts))]); cum /= cum[-1]
def prog(t): return float(np.interp(t, ts, cum))
@demo("D3_PROMENA_BRZINE", DEMO["speed"], "Promena brzine / speed ramp (placeholder: clip_03)")
def _(t, d, fr):
    def frame_at(p):
        return cover(G3, lerp(1.02, 1.55, p), lerp(0.5, 0.56, p), lerp(0.52, 0.40, p))[0]
    s = speed(t); p = prog(t)
    if s > 1.6:   # motion blur akumulacijom pod-frejmova
        n = 6; dp = prog(t + 0.5) - prog(t - 0.5) if t > 0 else 0.01
        acc = np.zeros((H, W, 3), np.float32)
        for i in range(n):
            acc += np.asarray(frame_at(clamp(p + dp * (i / (n - 1) - 0.5))), np.float32)
        im = Image.fromarray((acc / n).astype(np.uint8)).convert("RGBA")
    else:
        im = frame_at(p).convert("RGBA")
    # graf brzine
    px0, py0, px1, py1 = 180, 3040, W - 180, 3500
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dd = ImageDraw.Draw(ov)
    dd.rounded_rectangle([px0, py0, px1, py1], 40, fill=(8, 12, 18, 190), outline=(255, 255, 255, 40), width=3)
    gx0, gx1, gy0, gy1 = px0 + 70, px1 - 70, py0 + 150, py1 - 60
    pts = [(gx0 + (gx1 - gx0) * x / d, gy1 - (gy1 - gy0) * (speed(x) - 0.2) / 4.8) for x in np.linspace(0, d, 120)]
    dd.line([(gx0, gy1), (gx1, gy1)], fill=(255, 255, 255, 50), width=2)
    cut = int(len(pts) * clamp(t / d)) + 1
    dd.polygon(pts[:cut] + [(pts[cut - 1][0], gy1), (gx0, gy1)], fill=(*BLUE, 60))
    dd.line(pts, fill=(255, 255, 255, 70), width=5)
    dd.line(pts[:cut], fill=(*BLUE, 255), width=9)
    hx, hy = pts[cut - 1]
    dd.ellipse([hx - 18, hy - 18, hx + 18, hy + 18], fill=(255, 255, 255, 255))
    im.alpha_composite(ov)
    place(im, text_sprite("BRZINA", font("Inter-Medium.ttf", 48), 10, [(170, 180, 195)]), px0 + 190, py0 + 75)
    val = "%d%%" % int(round(s * 100))
    spr = text_sprite(val, font("InterDisplay-Bold.otf", 96), 2, [BLUE if s > 1.2 else (255, 255, 255)])
    place(im, spr, px1 - 70 - spr.width / 2 + 40, py0 + 80)
    chrome(im, fr)
    return im

# ------------------------------------------------------------ D4 maskiranje (alfa)
src4 = load_src("clip_04")
G4 = Image.fromarray(to_u8(cinematic(to_f(src4.resize((src4.width * 2, src4.height * 2), Image.LANCZOS)))))
@demo("D4_MASKIRANJE", (DEMO["mask"][0], DEMO["mask"][1]), "Maska koja otkriva 3D scenu (placeholder: clip_04)", alpha=True)
def _(t, d, fr):
    im, geo = cover(G4, lerp(1.05, 1.18, t / d), 0.5, 0.45); im = im.convert("RGBA")
    cx, cy = W * 0.5, H * 0.42
    R0 = math.hypot(W, H) * 0.62
    k = ease_io((t - 3) / (d - 5))
    rx, ry = R0 * (1 - k) * 0.82 + 2, R0 * (1 - k) * 1.0 + 2
    mask = Image.new("L", (W, H), 0); md = ImageDraw.Draw(mask)
    md.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(10))
    im.putalpha(mask)
    chrome(im, fr, 1 - k)
    # putanja maske sa tackama i rucicama
    if k > 0.02 and rx > 30:
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dd = ImageDraw.Draw(ov)
        dd.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=(*BLUE, 255), width=7)
        for i in range(8):
            a = i * math.pi / 4 + 0.3
            px, py = cx + rx * math.cos(a), cy + ry * math.sin(a)
            dd.rectangle([px - 16, py - 16, px + 16, py + 16], fill=(255, 255, 255, 255), outline=(*BLUE, 255), width=4)
            if i in (1, 5):
                tx, ty = -math.sin(a) * rx * 0.35, math.cos(a) * ry * 0.35
                dd.line([px - tx, py - ty, px + tx, py + ty], fill=(255, 255, 255, 200), width=4)
                for sx in (-1, 1):
                    dd.ellipse([px + sx * tx - 11, py + sx * ty - 11, px + sx * tx + 11, py + sx * ty + 11], fill=(*BLUE, 255))
        im.alpha_composite(ov)
    return im

json.dump(CLIPS, open(B("layers_demos.json"), "w"), indent=1, ensure_ascii=False)
print("demos done")
