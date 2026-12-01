"""2D pomocne funkcije: easing, kineticki tekst, upis ProRes 4444 (alfa) preko ffmpeg pipe-a."""
import subprocess, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from config import A, W, H, FPS

WHITE = (245, 247, 250)
BLUE = (64, 156, 255)
GREY = (160, 168, 180)

_fc = {}
def font(name, size):
    k = (name, size)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(A("fonts", name), size)
    return _fc[k]

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def ease_out(t): t = clamp(t); return 1 - (1 - t) ** 3
def ease_in(t): t = clamp(t); return t ** 3
def ease_out_expo(t): t = clamp(t); return 1.0 if t >= 1 else 1 - 2 ** (-10 * t)
def ease_io(t): t = clamp(t); return 4 * t ** 3 if t < .5 else 1 - (-2 * t + 2) ** 3 / 2
def lerp(a, b, t): return a + (b - a) * t

def text_sprite(text, fnt, tracking=0.0, colors=None, pad=None):
    """RGBA sprite sa razmakom slova (tracking u px). colors: lista boja po slovu ili None."""
    asc, desc = fnt.getmetrics()
    adv = [fnt.getlength(c) for c in text]
    tw = sum(adv) + tracking * (len(text) - 1)
    pad = pad if pad is not None else int(fnt.size * 0.5)
    im = Image.new("RGBA", (int(tw + 2 * pad), int(asc + desc + 2 * pad)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = pad
    for i, c in enumerate(text):
        col = (colors[i] if i < len(colors) else colors[-1]) if colors else WHITE
        d.text((x, pad), c, font=fnt, fill=(*col, 255))
        x += adv[i] + tracking
    return im

def place(frame, spr, cx, cy, alpha=1.0, blur=0.0, scale=1.0):
    """spr centriran na (cx, cy); alpha mnozi providnost"""
    if alpha <= 0.003:
        return
    if scale != 1.0:
        spr = spr.resize((max(1, int(spr.width * scale)), max(1, int(spr.height * scale))), Image.BICUBIC)
    if blur > 0.3:
        spr = spr.filter(ImageFilter.GaussianBlur(blur))
    if alpha < 0.999:
        a = spr.getchannel("A").point(lambda v: int(v * alpha))
        spr = spr.copy(); spr.putalpha(a)
    frame.alpha_composite(spr, (int(cx - spr.width / 2), int(cy - spr.height / 2)))

def shadow_of(spr, r=30, strength=0.55):
    sh = Image.new("RGBA", spr.size, (0, 0, 0, 0))
    a = spr.getchannel("A").point(lambda v: int(v * strength))
    sh.putalpha(a)
    return sh.filter(ImageFilter.GaussianBlur(r))

class ProResWriter:
    def __init__(self, path, w=W, h=H, alpha=True):
        pix = "yuva444p10le" if alpha else "yuv422p10le"
        prof = "4444" if alpha else "3"
        self.p = subprocess.Popen(
            ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", "%dx%d" % (w, h),
             "-r", str(FPS), "-i", "-", "-c:v", "prores_ks", "-profile:v", prof, "-pix_fmt", pix,
             "-vendor", "apl0", "-alpha_bits", "16" if alpha else "0", path], stdin=subprocess.PIPE)
    def write(self, im):
        self.p.stdin.write(im.convert("RGBA").tobytes())
    def close(self):
        self.p.stdin.close(); self.p.wait()
