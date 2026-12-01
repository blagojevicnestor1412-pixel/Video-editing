"""Frame-accurate compositor for the 9:16 edit: card layout, grade, kinetic type, motion graphics.
Usage: python3 render.py [start_sec end_sec]  -> writes frames to video_only.mp4 (or preview stills)"""
import numpy as np, cv2, subprocess, math, sys, os
from PIL import Image, ImageDraw, ImageFont
from design import *

W, H = 1080, 1920
NF = int(round(TOTAL * FPS))
SRC = open('edl.py').read().split("SRC='")[1].split("'")[0]
FD = '/usr/share/fonts/opentype/inter/'
F_BLACK, F_XB, F_BOLD, F_SEMI, F_MED = (FD + f'InterDisplay-{s}.otf' for s in ('Black', 'ExtraBold', 'Bold', 'SemiBold', 'Medium'))
F_SERIF = '/home/user/Video-editing/assets/fonts/InstrumentSerif-Italic.ttf'
THEME = os.environ.get('THEME', 'gold')
TH = dict(
  gold=dict(acc=(242, 196, 109), bg1=(12, 13, 16), bg2=(6, 7, 9), bgc=(14, 14, 16), blobw=(242, 170, 90), blobc=(90, 140, 220),
            lutw=[[8, 34, 130, 212, 236], [10, 34, 125, 204, 226], [14, 34, 116, 190, 210]], spark=(255, 230, 180), leak=(255, 170, 80), satw=1.06),
  teal=dict(acc=(86, 226, 210), bg1=(9, 14, 24), bg2=(4, 6, 12), bgc=(10, 18, 28), blobw=(60, 200, 200), blobc=(130, 90, 230),
            lutw=[[6, 30, 122, 206, 232], [14, 38, 128, 210, 236], [20, 44, 132, 214, 242]], spark=(200, 255, 248), leak=(110, 210, 255), satw=0.92))[THEME]
ACC = TH['acc']
GOLD = np.array(ACC, np.float32)
WHITE = np.array([255, 255, 255], np.float32)
RED = np.array([255, 92, 92], np.float32)
rng = np.random.default_rng(3)

# ---------------------------------------------------------------- easing
clamp = lambda x, a=0.0, b=1.0: max(a, min(b, x))
def eo3(p): p = clamp(p); return 1 - (1 - p) ** 3
def ei3(p): p = clamp(p); return p ** 3
def eio(p): p = clamp(p); return 3 * p * p - 2 * p ** 3
def eoexp(p): p = clamp(p); return 1 - 2 ** (-10 * p) if p < 1 else 1
def eoback(p, s=1.6): p = clamp(p); p -= 1; return p * p * ((s + 1) * p + s) + 1
def win(t, a, b, fi=0.2, fo=0.2):
    if t < a or t > b: return 0.0
    return min(eo3((t - a) / fi) if fi else 1, eo3((b - t) / fo) if fo else 1)
lerp = lambda a, b, p: a + (b - a) * p

# ---------------------------------------------------------------- compositing helpers
def paste(dst, spr, x, y, alpha=1.0, add=False):
    """spr: float32 HxWx4 (rgb 0..255, a 0..1). x,y top-left."""
    if alpha <= 0.003: return
    h, w = spr.shape[:2]; x, y = int(round(x)), int(round(y))
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x0 >= x1 or y0 >= y1: return
    s = spr[y0 - y:y1 - y, x0 - x:x1 - x]; a = s[..., 3:4] * alpha; roi = dst[y0:y1, x0:x1]
    if add: roi += s[..., :3] * a
    else: roi *= (1 - a); roi += s[..., :3] * a
def pastec(dst, spr, cx, cy, alpha=1.0, scale=1.0, add=False, rot=0.0):
    if alpha <= 0.003 or scale <= 0.01: return
    if scale != 1.0 or rot:
        h, w = spr.shape[:2]
        if rot:
            M = cv2.getRotationMatrix2D((w / 2, h / 2), rot, scale)
            c, s = abs(M[0, 0]), abs(M[0, 1]); nw, nh = int(w * c + h * s) + 2, int(w * s + h * c) + 2
            M[0, 2] += nw / 2 - w / 2; M[1, 2] += nh / 2 - h / 2
            spr = cv2.warpAffine(spr, M, (nw, nh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        else:
            spr = cv2.resize(spr, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_LINEAR)
    h, w = spr.shape[:2]; paste(dst, spr, cx - w / 2, cy - h / 2, alpha, add)
def pil2spr(im): a = np.asarray(im, np.float32); a[..., 3] /= 255.0; return a
def glow_of(spr, rad, color, k=1.0):
    pad = rad * 2; h, w = spr.shape[:2]
    a = np.zeros((h + 2 * pad, w + 2 * pad), np.float32); a[pad:pad + h, pad:pad + w] = spr[..., 3]
    a = cv2.GaussianBlur(a, (0, 0), rad) * k
    g = np.zeros(a.shape + (4,), np.float32); g[..., :3] = color; g[..., 3] = np.clip(a, 0, 1); return g, pad

_fonts = {}
def font(path, size):
    k = (path, size)
    if k not in _fonts: _fonts[k] = ImageFont.truetype(path, size)
    return _fonts[k]
_tcache = {}
def text_spr(txt, path, size, color=(255, 255, 255), track=0, ss=1):
    """Text sprite with baseline info. returns (spr, ascent)."""
    k = (txt, path, size, tuple(color), track)
    if k in _tcache: return _tcache[k]
    f = font(path, size); asc, desc = f.getmetrics()
    if track:
        widths = [f.getlength(ch) + track for ch in txt]; tw = int(sum(widths) - track) + 8
    else: tw = int(f.getlength(txt)) + 8
    pad = int(size * 0.25)
    im = Image.new('RGBA', (tw + 2 * pad, asc + desc + 2 * pad), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    if track:
        x = pad
        for ch, wd in zip(txt, widths): d.text((x, pad), ch, font=f, fill=tuple(color) + (255,)); x += wd
    else: d.text((pad, pad), txt, font=f, fill=tuple(color) + (255,))
    r = (pil2spr(im), asc + pad); _tcache[k] = r; return r

def rrect_mask(w, h, r, ss=2):
    im = Image.new('L', (w * ss, h * ss), 0); ImageDraw.Draw(im).rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], r * ss, fill=255)
    return np.asarray(im.resize((w, h), Image.LANCZOS), np.float32) / 255.0
def glass_panel(w, h, r=26, fill=(18, 20, 24), alpha=0.82, border=0.16):
    m = rrect_mask(w, h, r); inner = rrect_mask(w - 4, h - 4, r - 2)
    edge = m.copy(); edge[2:-2, 2:-2] -= inner; edge = np.clip(edge, 0, 1)
    spr = np.zeros((h, w, 4), np.float32); spr[..., :3] = fill
    # subtle top highlight gradient
    grad = np.linspace(1.25, 0.9, h)[:, None, None]; spr[..., :3] *= grad
    spr[..., :3] = spr[..., :3] * (1 - edge[..., None] * border * 3) + 255 * edge[..., None] * border * 3 * 0.5
    spr[..., 3] = m * alpha + edge * border; return np.clip(spr, 0, 255)
def shadow_paste(dst, w, h, x, y, r=30, blur=36, strength=0.55, dy=26):
    m = rrect_mask(max(w // 4, 2), max(h // 4, 2), max(r // 4, 1))
    pad = blur // 2; big = np.zeros((m.shape[0] + 2 * pad, m.shape[1] + 2 * pad), np.float32); big[pad:-pad, pad:-pad] = m
    big = cv2.GaussianBlur(big, (0, 0), blur / 4); big = cv2.resize(big, (big.shape[1] * 4, big.shape[0] * 4))
    spr = np.zeros(big.shape + (4,), np.float32); spr[..., 3] = big * strength
    paste(dst, spr, x - pad * 4, y - pad * 4 + dy)

# ---------------------------------------------------------------- background
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
BG = np.zeros((H, W, 3), np.float32)
grad = (yy / H)[..., None]; BG[:] = np.array(TH['bg1']) * (1 - grad) + np.array(TH['bg2']) * grad
rad = np.sqrt(((xx - 540) / 700) ** 2 + ((yy - 860) / 900) ** 2)[..., None]
BG += np.array(TH['bgc']) * np.clip(1 - rad, 0, 1) ** 2
VIG = np.clip(1.08 - 0.42 * np.sqrt(((xx - 540) / 620) ** 2 + ((yy - 900) / 1100) ** 2) ** 2.2, 0.55, 1)[..., None].astype(np.float32)
GRID = np.zeros((H + 60, W + 60), np.float32)
for gy in range(0, H + 60, 54):
    for gx in range(0, W + 60, 54): cv2.circle(GRID, (gx, gy), 2, 1.0, -1, cv2.LINE_AA)
GRAIN = [cv2.resize(rng.normal(0, 1, (H // 2, W // 2)).astype(np.float32), (W, H))[..., None] for _ in range(6)]

def section_at(t):
    s = SECTIONS[0][0]
    for n, a in SECTIONS:
        if t >= a: s = n
    return s

def draw_bg(t, grade_mix, camx, camy):
    c = BG.copy()
    # moving light blobs (low-res)
    lw, lh = W // 8, H // 8; ly, lx = np.mgrid[0:lh, 0:lw].astype(np.float32)
    warm = np.array(TH['blobw'], np.float32); cool = np.array(TH['blobc'], np.float32)
    b1 = (int(lw * (0.25 + 0.12 * math.sin(t * 0.31))), int(lh * (0.22 + 0.06 * math.cos(t * 0.27))))
    b2 = (int(lw * (0.78 + 0.1 * math.cos(t * 0.23))), int(lh * (0.78 + 0.05 * math.sin(t * 0.35))))
    g1 = np.exp(-(((lx - b1[0]) ** 2 + (ly - b1[1]) ** 2) / (2 * (lw * 0.33) ** 2)))[..., None]
    g2 = np.exp(-(((lx - b2[0]) ** 2 + (ly - b2[1]) ** 2) / (2 * (lw * 0.38) ** 2)))[..., None]
    col1 = warm * (1 - grade_mix) + cool * grade_mix
    blobs = g1 * col1 * 0.085 + g2 * cool * (0.05 + 0.05 * grade_mix)
    c += cv2.resize(blobs, (W, H), interpolation=cv2.INTER_CUBIC)
    # parallax dot grid
    ox = (-camx * 0.35) % 54; oy = (t * 9 - camy * 0.35) % 54
    M = np.float32([[1, 0, -ox], [0, 1, -oy]])
    g = cv2.warpAffine(GRID, M, (W, H))
    fade = np.clip(1.2 - rad[..., 0] * 1.0, 0, 1)
    c += (g * fade * 13)[..., None]
    return c

# ---------------------------------------------------------------- grade
def curve(pts_x, pts_y): return np.clip(np.interp(np.arange(256), pts_x, pts_y), 0, 255).astype(np.uint8)
X = [0, 40, 128, 205, 255]
LUT_WARM = np.dstack([curve(X, v) for v in TH['lutw']])
LUT_COOL = np.dstack([curve(X, [6, 28, 108, 188, 210]), curve(X, [8, 30, 112, 194, 216]), curve(X, [12, 34, 118, 200, 224])])
_vig = {}
def card_vig(w, h):
    k = (w // 8, h // 8)
    if k not in _vig:
        y, x = np.mgrid[0:k[1], 0:k[0]].astype(np.float32)
        v = np.clip(1.06 - 0.38 * (((x - k[0] / 2) / (k[0] / 2)) ** 2 + ((y - k[1] * 0.45) / (k[1] / 2)) ** 2), 0.6, 1)
        _vig[k] = v
    return cv2.resize(_vig[k], (w, h))[..., None]
def grade(img, mix, sat_w=TH['satw'], sat_c=0.42):
    a = cv2.LUT(img, LUT_WARM).astype(np.float32)
    if mix > 0.001:
        b = cv2.LUT(img, LUT_COOL).astype(np.float32); a = a * (1 - mix) + b * mix
    s = sat_w * (1 - mix) + sat_c * mix
    g = a.mean(axis=2, keepdims=True); a = g + (a - g) * s
    return a

# ---------------------------------------------------------------- shots / camera plan
P_RECT = (540, 860, 960, 1080)     # cx, cy, w, h
L_RECT = (540, 830, 1000, 563)
def wbeg(cid, txt, n=0): return w(cid, txt, n)['o0']
SEGS = []
for c in CLIPS:
    for s in c['segs']:
        SEGS.append(dict(clip=c['id'], sec=c['section'], o0=s['o0'], o1=s['o1'], src0=s['s0'], layout=s['layout'], cx=s['cx'], cy=s['cy'], zoom=1.0, keys=None))
def split(cid, at, **kw):
    for i, s in enumerate(SEGS):
        if s['clip'] == cid and s['o0'] < at < s['o1']:
            n = dict(s); n['o0'] = at; n['src0'] = s['src0'] + (at - s['o0']); n.update(kw); s['o1'] = at; SEGS.insert(i + 1, n); return
def setp(cid, idx=0, **kw): [s for s in SEGS if s['clip'] == cid][idx].update(kw)
# hand-tuned camera decisions
setp('hook', 0, keys=[(0, 1.0, 640, 360), (1.80, 1.0, 640, 360), (2.30, 1.62, 1000, 300)])
setp('c6', 0, layout='tight', cx=1040, cy=230, zoom=720 / 600)
split('c9', wbeg('c9', 'what') - 0.05, layout='tight', cx=1010, cy=255, zoom=720 / 560)
split('c17', wbeg('c17', 'do') - 0.05, layout='tight', cx=1000, cy=235, zoom=720 / 560)
setp('c18', 1, zoom=1.4, cy=240)
setp('c18', 0, zoom=1.5, cy=235)
setp('c20', 0, zoom=1.0, cx=600)
setp('c21', 0, keys=[(0, 1.0, 640, 380), (3.1, 1.12, 700, 360)])
# alternate punch-in on consecutive close-ups
prev = None
for s in SEGS:
    if s['layout'] == 'mcu' and s['zoom'] == 1.0 and s['clip'] != 'c20':
        if prev is not None and prev['layout'] == 'mcu' and prev['sec'] == s['sec'] and prev['zoom'] < 1.08: s['zoom'] = 1.15
    prev = s
PUNCH = [(EV['homework'], 0.10), (EV['died'], 0.07), (EV['life'], 0.09), (EV['everybody'], 0.08), (EV['successful'], 0.07)]

def seg_at(t):
    for s in SEGS:
        if s['o0'] - 1e-6 <= t < s['o1']: return s
    return SEGS[-1]
def rect_of(s): return L_RECT if s['layout'] == 'wide' else P_RECT

# ---------------------------------------------------------------- source frame readers
class Reader:
    def __init__(self): self.cid = None; self.p = None; self.idx = -1; self.frame = None
    def get(self, clipd, k):
        if clipd['id'] != self.cid:
            if self.p: self.p.kill()
            d = clipd['b'] - clipd['a']
            self.p = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-ss', f"{clipd['a']:.3f}", '-i', SRC, '-t', f'{d + 0.2:.3f}',
                                       '-r', str(FPS), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE, bufsize=10 ** 8)
            self.cid = clipd['id']; self.idx = -1; self.frame = None
        while self.idx < k:
            raw = self.p.stdout.read(1280 * 720 * 3)
            if len(raw) < 1280 * 720 * 3: break
            self.frame = np.frombuffer(raw, np.uint8).reshape(720, 1280, 3); self.idx += 1
        return self.frame
RD = Reader()
def still(src_t):
    cap = cv2.VideoCapture(SRC); cap.set(cv2.CAP_PROP_POS_MSEC, src_t * 1000); ok, f = cap.read(); return cv2.cvtColor(f, cv2.COLOR_BGR2RGB)

def card_content(t, s, cw, ch):
    c = next(x for x in CLIPS if x['id'] == s['clip'])
    k = int(round((t - c['o0']) * FPS)); fr = RD.get(c, k)
    asp = cw / ch
    if s['keys']:
        kt = t - c['o0']; ks = s['keys']
        z, cx, cy = ks[-1][1:]
        for (t0, z0, x0, y0), (t1, z1, x1, y1) in zip(ks[:-1], ks[1:]):
            if t0 <= kt < t1:
                p = eio((kt - t0) / (t1 - t0)); z, cx, cy = lerp(z0, z1, p), lerp(x0, x1, p), lerp(y0, y1, p); break
        if kt < ks[0][0]: z, cx, cy = ks[0][1:]
        center_mode = True
    else:
        z = s['zoom'] * (1 + 0.022 * (t - s['o0'])); cx, cy = s['cx'], s['cy']; center_mode = s['layout'] == 'wide'
        if s['layout'] == 'wide': cx, cy = 640, 360
        for pt, pz in PUNCH:
            if s['o0'] <= pt <= t < s['o1']: z *= 1 + pz * eo3((t - pt) / 0.08)
    sh = 720 / z; sw = sh * asp
    if sw > 1280: sw = 1280; sh = sw / asp
    x0 = clamp(cx - sw / 2, 0, 1280 - sw)
    y0 = clamp(cy - sh / 2 if center_mode else cy - 0.40 * sh, 0, 720 - sh)
    M = np.float32([[cw / sw, 0, -x0 * cw / sw], [0, ch / sh, -y0 * ch / sh]])
    img = cv2.warpAffine(fr, M, (cw, ch), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    if cw / sw > 1.6:  # light sharpen on heavy upscales
        bl = cv2.GaussianBlur(img, (0, 0), 1.4); img = cv2.addWeighted(img, 1.45, bl, -0.45, 0)
    return img

# ---------------------------------------------------------------- card draw (with 3D tilt)
_masks = {}
def card_mask(w, h):
    k = (w, h)
    if k not in _masks:
        m = rrect_mask(w, h, 34); inner = rrect_mask(w - 4, h - 4, 32); e = m.copy(); e[2:-2, 2:-2] -= inner
        _masks[k] = (m, np.clip(e, 0, 1))
        if len(_masks) > 40: _masks.pop(next(iter(_masks)))
    return _masks[k]
def draw_card(dst, img, cx, cy, scale=1.0, rotx=0.0, blur=0, alpha=1.0, dim=1.0):
    h, w = img.shape[:2]; m, e = card_mask(w, h)
    spr = np.empty((h, w, 4), np.float32); spr[..., :3] = img * dim; spr[..., 3] = m * alpha
    spr[..., :3] += e[..., None] * 60 * dim  # hairline border
    if blur > 1: spr = cv2.blur(spr, (1, int(blur)))
    a = math.radians(rotx); f = 2200.0
    pts = []
    for (x, y) in [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]:
        x *= scale; y *= scale; yr = y * math.cos(a); z = y * math.sin(a)
        pts.append((cx + x * f / (f + z), cy + yr * f / (f + z)))
    pts = np.float32(pts); bx0, by0 = np.floor(pts.min(0)).astype(int); bx1, by1 = np.ceil(pts.max(0)).astype(int)
    shadow_paste(dst, int(bx1 - bx0), int(by1 - by0), bx0, by0, strength=0.6 * alpha)
    Mp = cv2.getPerspectiveTransform(np.float32([[0, 0], [w, 0], [w, h], [0, h]]), pts - np.float32([bx0, by0]))
    out = cv2.warpPerspective(spr, Mp, (int(bx1 - bx0), int(by1 - by0)), flags=cv2.INTER_LINEAR)
    paste(dst, out, bx0, by0)

# ---------------------------------------------------------------- captions
def clean(t): return t.replace(',', '').replace('.', '').replace('!', '').strip()
PH = []; cur = []
for i, wd in enumerate(WORDS):
    txt = clean(wd['w'])
    if not txt: continue
    if cur:
        prv = cur[-1]; chars = sum(len(c['t']) + 1 for c in cur)
        if (wd['o0'] - prv['o1'] > 0.42 or prv['raw'][-1:] in '.?!' or chars + len(txt) > 17 or len(cur) >= 3 or wd['clip'] != prv['clip']):
            PH.append(cur); cur = []
    cur.append(dict(t=txt, raw=wd['w'], o0=wd['o0'], o1=wd['o1'], clip=wd['clip']))
if cur: PH.append(cur)
for i, p in enumerate(PH):
    p_end = p[-1]['o1'] + 0.45
    if i + 1 < len(PH): p_end = min(p_end, PH[i + 1][0]['o0'] - 0.02)
    for x in p: x['pend'] = p_end
def kw_style(txt):
    k = txt.lower().strip('?')
    for key, st in KEYWORDS.items():
        if st and k.startswith(key): return st
    return None
CAP_Y = 1585
def caption_hidden(t):
    if t < clip('c1')['o0'] + 0.02: return True
    if EV['be_yourself'] - 0.45 <= t < EV['be_yourself'] + 1.35: return True
    if t >= EV['end']: return True
    return False
def draw_captions(dst, t):
    if caption_hidden(t): return
    ph = next((p for p in PH if p[0]['o0'] - 0.05 <= t < p[0]['pend']), None)
    if not ph: return
    items = []
    for x in ph:
        st = kw_style(x['t']);
        if x['clip'] == 'hook': continue
        if st == 'serif': spr, asc = text_spr(x['t'].lower(), F_SERIF, 96, tuple(int(v) for v in GOLD))
        elif st == 'strike': spr, asc = text_spr(x['t'], F_BOLD, 70, (150, 150, 150))
        else: spr, asc = text_spr(x['t'], F_BOLD, 70, (255, 255, 255))
        items.append((x, st, spr, asc))
    if not items: return
    pads = [int(s.shape[0] - a) for _, _, s, a in items]
    widths = [s.shape[1] - 2 * int((s.shape[0] - 0) * 0) for _, _, s, _ in items]
    gap = -14; total = sum(s.shape[1] for _, _, s, _ in items) + gap * (len(items) - 1)
    sc = min(1.0, 1000 / total); x = 540 - total * sc / 2
    for (wd, st, spr, asc) in items:
        ww = spr.shape[1] * sc
        if t >= wd['o0'] - 0.04:
            p = (t - wd['o0'] + 0.04) / 0.16
            s = sc * (0.78 + 0.22 * eoback(p)); a = eo3(p * 1.4); dy = (1 - eo3(p)) * 22
            cx = x + ww / 2; cy = CAP_Y - asc * sc + spr.shape[0] * sc / 2 + dy
            if st == 'serif':
                g, pad = glow_of(spr, 14, GOLD, 0.55); pastec(dst, g, cx, cy, a * 0.55, s, add=False)
            sh = spr.copy(); sh[..., :3] = 0; sh[..., 3] = cv2.GaussianBlur(sh[..., 3], (0, 0), 6) * 0.7
            pastec(dst, sh, cx, cy + 6, a, s)
            pastec(dst, spr, cx, cy, a, s)
            if st == 'strike':
                q = eo3((t - wd['o0'] - 0.12) / 0.22)
                if q > 0:
                    y = int(CAP_Y - asc * sc * 0.36 + dy); x0 = int(x + 10 * sc); x1 = int(x0 + (ww - 20 * sc) * q)
                    cv2.line(dst, (x0, y), (x1, y), tuple(float(v) for v in RED), 7, cv2.LINE_AA)
        x += ww + gap * sc

# ---------------------------------------------------------------- motion-graphics elements
def chip(dst, t):
    for num, label, a, b in CHIPS:
        if not (a <= t < b): continue
        ta = t - a - 0.12
        if ta < 0: return
        al = min(1, ta / 0.15) * clamp((b - 0.12 - t) / 0.12)
        n, na = text_spr(num, F_SEMI, 30, tuple(int(v) for v in GOLD), track=2)
        nchar = int(clamp(ta / 0.4) * len(label) + 0.999)
        l, la = text_spr(label[:max(nchar, 1)], F_SEMI, 30, (235, 235, 235), track=6)
        full, _ = text_spr(label, F_SEMI, 30, (235, 235, 235), track=6)
        pw = int(n.shape[1] + full.shape[1] + 40); ph = 72
        reveal = eo3(ta / 0.3); vw = max(ph, int(pw * reveal))
        panel = glass_panel(vw, ph, 36, alpha=0.6, border=0.18)
        x0 = 540 - pw / 2; y0 = 150
        paste(dst, panel, x0, y0, al)
        if reveal > 0.5:
            paste(dst, n, x0 + 6, y0 + ph / 2 - na + 11 + 0, al)
            dx = x0 + n.shape[1] + 6; cv2.line(dst, (int(dx), y0 + 22), (int(dx), y0 + 50), (90, 90, 90), 2, cv2.LINE_AA)
            paste(dst, l, dx + 2, y0 + ph / 2 - la + 11, al)
        return

def progress(dst, t):
    p = clamp(t / EV['end']); x1 = int(W * p)
    dst[0:5, :x1] = dst[0:5, :x1] * 0.3 + GOLD * 0.7

ICON = {}
def notif(title, sub, icon):
    k = (title, sub)
    if k in ICON: return ICON[k]
    w, h = 760, 150; p = glass_panel(w, h, 30, alpha=0.86, border=0.2)
    im = Image.new('RGBA', (w * 2, h * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([40, 44, 40 + 212, 44 + 212], 40, fill=ACC + (255,))
    if icon == 'book':
        d.rounded_rectangle([96, 100, 196, 200], 10, outline=(20, 20, 24, 255), width=10); d.line([146, 100, 146, 200], fill=(20, 20, 24, 255), width=9)
    d.text((292, 52), title, font=font(F_BOLD, 66), fill=(255, 255, 255, 255))
    d.text((292, 150), sub, font=font(F_MED, 46), fill=(170, 172, 178, 255))
    d.text((w * 2 - 120, 56), 'now', font=font(F_MED, 38), fill=(140, 140, 146, 255))
    o = pil2spr(im.resize((w, h), Image.LANCZOS)); a = o[..., 3:4]
    p[..., :3] = p[..., :3] * (1 - a) + o[..., :3] * a; p[..., 3] = np.maximum(p[..., 3], o[..., 3])
    ICON[k] = p; return p
def homework(dst, t):
    c = clip('c2'); t0 = EV['homework'] - 0.1
    if not (t0 <= t < c['o1']): return
    items = [('Homework', '3 assignments due tomorrow'), ('Spelling test', 'Friday · 20 words'), ('Reading log', 'Sign & return')]
    for i, (a, b) in enumerate(items):
        ti = t - t0 - i * 0.28
        if ti < 0: continue
        p = eoback(ti / 0.32, 1.3); out = clamp((c['o1'] - t) / 0.12)
        spr = notif(a, b, 'book'); y = 900 + i * 165 + math.sin(t * 2 + i) * 3
        x = lerp(-800, 160, p)
        pastec(dst, spr, x + 380, y + 75, clamp(ti / 0.15) * out, 0.96 + 0.04 * clamp(p))

def ability_graph(dst, t):
    t0 = EV['not_able'] + 0.15; c4 = clip('c4')
    if not (t0 <= t < c4['o1']): return
    al = clamp((t - t0) / 0.2) * clamp((c4['o1'] - t) / 0.15)
    w, h = 470, 290; S = 2
    im = Image.new('RGBA', (w * S, h * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.text((36 * S, 26 * S), 'PHYSICAL ABILITY', font=font(F_SEMI, 22 * S), fill=(170, 170, 176, 255))
    gx0, gy0, gx1, gy1 = 40, 80, 430, 240
    d.line([gx0 * S, gy1 * S, gx1 * S, gy1 * S], fill=(80, 80, 86, 255), width=2 * S)
    for i in range(1, 4): d.line([gx0 * S, (gy1 - i * 40) * S, gx1 * S, (gy1 - i * 40) * S], fill=(45, 46, 50, 255), width=1 * S)
    p = eio((t - t0 - 0.2) / 2.3)
    pts = []
    for i in range(0, 101):
        u = i / 100
        if u > p: break
        v = math.sin(min(u / 0.45, 1) * math.pi / 2) ** 1.2 if u < 0.45 else 1 - 0.75 * ((u - 0.45) / 0.55) ** 1.6
        pts.append(((gx0 + u * (gx1 - gx0)) * S, (gy1 - 10 - v * 140) * S))
    if len(pts) > 1:
        d.line(pts, fill=ACC + (255,), width=5 * S, joint='curve')
        ex, ey = pts[-1]; d.ellipse([ex - 9 * S, ey - 9 * S, ex + 9 * S, ey + 9 * S], fill=(255, 255, 255, 255))
    d.text((gx0 * S, (gy1 + 12) * S), 'YOUNG', font=font(F_SEMI, 18 * S), fill=(130, 130, 136, 255))
    d.text(((gx1 - 44) * S, (gy1 + 12) * S), 'NOW', font=font(F_SEMI, 18 * S), fill=(130, 130, 136, 255))
    o = pil2spr(im.resize((w, h), Image.LANCZOS))
    panel = glass_panel(w, h + 20, 28, alpha=0.84)
    y = 1130 + (1 - eo3((t - t0) / 0.35)) * 40 + math.sin(t * 1.7) * 3
    pastec(dst, panel, 400, y + 90, al, 1.3)
    g, pad = glow_of(o, 8, GOLD, 0.6); pastec(dst, g, 400, y + 80, al * 0.5, 1.3, add=True)
    pastec(dst, o, 400, y + 80, al, 1.3)

def chevrons(dst, t):
    c5 = clip('c5'); t0 = EV['bend'] - 0.05
    if not (t0 <= t < c5['o1']): return
    al = clamp((c5['o1'] - t) / 0.15)
    for i in range(3):
        ph = ((t - t0) * 1.6 - i * 0.22)
        if ph < 0: continue
        ph %= 1.0; a = math.sin(ph * math.pi) * al; y = 1210 + ph * 120 + i * 0
        pts = np.array([[540 - 46, y], [540, y + 34], [540 + 46, y]], np.int32)
        cv2.polylines(dst, [pts], False, tuple(float(v * a + 0) for v in GOLD), 7, cv2.LINE_AA)

def still_can(dst, t):
    t0 = EV['still'] - 0.05; c6 = clip('c6')
    if not (t0 <= t < c6['o1']): return
    p = eoback((t - t0) / 0.3, 2.0); al = clamp((t - t0) / 0.1) * clamp((c6['o1'] - t) / 0.12)
    w, h = 400, 96; panel = glass_panel(w, h, 48, fill=(24, 26, 22), alpha=0.9, border=0.25)
    S = 3; im = Image.new('RGBA', (w * S, h * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse([24 * S, 18 * S, 84 * S, 78 * S], fill=ACC + (255,))
    q = clamp((t - t0 - 0.15) / 0.25)
    pa, pb, pc = (38, 49), (50, 61), (72, 36)
    if q > 0:
        mid = (pa[0] + (pb[0] - pa[0]) * min(q * 2, 1), pa[1] + (pb[1] - pa[1]) * min(q * 2, 1))
        d.line([pa[0] * S, pa[1] * S, mid[0] * S, mid[1] * S], fill=(20, 20, 24, 255), width=7 * S)
        if q > 0.5:
            e = (pb[0] + (pc[0] - pb[0]) * (q - 0.5) * 2, pb[1] + (pc[1] - pb[1]) * (q - 0.5) * 2)
            d.line([pb[0] * S, pb[1] * S, e[0] * S, e[1] * S], fill=(20, 20, 24, 255), width=7 * S)
    d.text((106 * S, 24 * S), 'STILL CAN', font=font(F_XB, 40 * S), fill=(255, 255, 255, 255))
    o = pil2spr(im.resize((w, h), Image.LANCZOS)); a = o[..., 3:4]
    panel[..., :3] = panel[..., :3] * (1 - a) + o[..., :3] * a; panel[..., 3] = np.maximum(panel[..., 3], o[..., 3])
    pastec(dst, panel, 540, 1270, al, 0.6 + 0.4 * p)

def time_ring(dst, t):
    t0 = EV['time1'] - 0.7; c = clip('c7')
    if not (t0 <= t < c['o1']): return
    al = clamp((t - t0) / 0.2) * clamp((c['o1'] - t) / 0.15)
    S = 2; R = 96; sz = 260
    im = Image.new('RGBA', (sz * S, sz * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    cx = cy = sz // 2
    d.ellipse([(cx - R - 22) * S, (cy - R - 22) * S, (cx + R + 22) * S, (cy + R + 22) * S], fill=(16, 18, 22, 215), outline=(255, 255, 255, 40), width=2 * S)
    d.arc([(cx - R) * S, (cy - R) * S, (cx + R) * S, (cy + R) * S], 0, 360, fill=(60, 60, 66, 255), width=10 * S)
    p = eio((t - t0 - 0.15) / 1.6)
    if p > 0: d.arc([(cx - R) * S, (cy - R) * S, (cx + R) * S, (cy + R) * S], -90, -90 + 360 * p, fill=ACC + (255,), width=10 * S)
    for i in range(12):
        ang = math.radians(i * 30); r0, r1 = R - 26, R - 18
        d.line([(cx + r0 * math.cos(ang)) * S, (cy + r0 * math.sin(ang)) * S, (cx + r1 * math.cos(ang)) * S, (cy + r1 * math.sin(ang)) * S], fill=(120, 120, 126, 255), width=2 * S)
    f1 = font(F_SEMI, 20 * S); f2 = font(F_BLACK, 46 * S)
    d.text((cx * S, (cy - 16) * S), 'MORE', font=f1, fill=(170, 170, 176, 255), anchor='mm')
    d.text((cx * S, (cy + 18) * S), 'TIME', font=f2, fill=(255, 255, 255, 255), anchor='mm')
    o = pil2spr(im.resize((sz, sz), Image.LANCZOS))
    s = 0.7 + 0.3 * eoback((t - t0) / 0.35)
    pastec(dst, o, 850, 1220 + math.sin(t * 1.6) * 4, al, s)

SPARK = None
def spark_spr():
    global SPARK
    if SPARK is None:
        n = 64; y, x = np.mgrid[-n:n, -n:n].astype(np.float32) / n
        a = np.exp(-(np.abs(x) * 9 + np.abs(y) * 120)) + np.exp(-(np.abs(y) * 9 + np.abs(x) * 120)) + np.exp(-(x * x + y * y) * 40) * 0.9
        SPARK = np.zeros((2 * n, 2 * n, 4), np.float32); SPARK[..., :3] = TH['spark']; SPARK[..., 3] = np.clip(a, 0, 1)
    return SPARK
SPK = [(rng.uniform(140, 940), rng.uniform(380, 1660), rng.uniform(0, 0.8), rng.uniform(0.25, 0.7), rng.uniform(-90, -40)) for _ in range(26)]
def sparkles(dst, t, t0, t1, n=26, area=None):
    if not (t0 <= t < t1 + 1.0): return
    for i, (x, y, d0, s, vy) in enumerate(SPK[:n]):
        tt = t - t0 - d0
        if tt < 0 or tt > 1.4: continue
        a = math.sin(clamp(tt / 1.4) * math.pi); pastec(dst, spark_spr(), x, y + vy * tt, a * 0.9, s * (0.6 + 0.4 * a), add=True)

BEATS = [EV['love'] + k * 0.85 for k in range(8)]
def ecg(dst, t):
    t0 = EV['love'] - 0.6; t1 = clip('c10')['o1']
    if not (t0 <= t < t1): return
    al = clamp((t - t0) / 0.3) * clamp((t1 - t) / 0.3)
    flat = clamp((t - EV['passed'] - 0.1) / 0.35)
    span = 2.4; x0, x1, yb = 110, 970, 1300
    pts = []
    for i in range(240):
        u = i / 239; tm = t - span * (1 - u)
        v = 0.0
        for b in BEATS:
            dt = tm - b
            if -0.02 < dt < 0.22 and b < EV['passed'] + 0.15:
                v += (math.exp(-((dt - 0.03) / 0.018) ** 2) * 1.0 - math.exp(-((dt - 0.07) / 0.02) ** 2) * 0.45 + math.exp(-((dt - 0.17) / 0.035) ** 2) * 0.22)
        pts.append((x0 + u * (x1 - x0), yb - v * 110))
    col = GOLD * (1 - flat) + np.array([200, 200, 205], np.float32) * flat
    lay = np.zeros((300, W, 4), np.float32); oy = yb - 200
    p = np.array([[x, y - oy] for x, y in pts], np.int32)
    lmask = np.zeros((300, W), np.float32); cv2.polylines(lmask, [p], False, 1.0, 4, cv2.LINE_AA)
    fadex = np.clip(np.linspace(0, 1.6, W), 0, 1)[None, :]
    lmask *= fadex
    glow = cv2.GaussianBlur(lmask, (0, 0), 9) * 1.4
    lay[..., :3] = col; lay[..., 3] = np.clip(glow * 0.6, 0, 1); paste(dst, lay, 0, oy, al, add=True)
    lay[..., 3] = lmask; paste(dst, lay, 0, oy, al)
    hx, hy = pts[-1]; dot, _ = glow_of(np.dstack([np.zeros((14, 14, 3)), np.ones((14, 14, 1))]).astype(np.float32), 10, col, 1.2)
    pastec(dst, dot, hx, hy, al, add=True); cv2.circle(dst, (int(hx), int(hy)), 7, (255, 255, 255), -1, cv2.LINE_AA)

POLA = []
def polaroids_init():
    for src_t, x, y, rot, depth in [(17.0, 150, 420, -9, 0), (219.2, 940, 520, 7, 1), (21.6, 170, 1270, 6, 1), (95.0, 920, 1210, -6, 0)]:
        f = still(src_t); f = cv2.LUT(f, LUT_WARM).astype(np.float32)
        g = f.mean(2, keepdims=True); f = g + (f - g) * 0.7; f = f * np.array([1.05, 0.98, 0.86])
        hh, ww = 720, 1280; crop = f[:, 280:1000] if src_t != 219.2 else f[:, 0:1280:2][:, :, :]
        crop = cv2.resize(np.clip(crop, 0, 255).astype(np.float32), (230, 230 if src_t != 219.2 else 170))
        fw, fh = crop.shape[1] + 24, crop.shape[0] + 70
        spr = np.zeros((fh, fw, 4), np.float32); spr[..., :3] = [240, 236, 228]; spr[..., 3] = 1
        spr[12:12 + crop.shape[0], 12:12 + crop.shape[1], :3] = crop
        if depth == 0: spr[..., :3] = cv2.GaussianBlur(spr[..., :3], (0, 0), 2.2)
        POLA.append(dict(spr=spr, x=x, y=y, rot=rot, depth=depth))
def polaroids(dst, t, layer):
    t0 = EV['memories'] - 0.35; t1 = clip('c17')['o0']
    if not (t0 <= t < t1): return
    if not POLA: polaroids_init()
    for i, p in enumerate(POLA):
        if p['depth'] != layer: continue
        tt = t - t0 - i * 0.18
        if tt < 0: continue
        a = clamp(tt / 0.4) * clamp((t1 - 0.05 - t) / 0.2) * (0.75 if layer == 0 else 1)
        sp = 14 if layer == 0 else 26
        y = p['y'] + (1 - eo3(tt / 0.8)) * 160 - tt * sp; rot = p['rot'] + math.sin(t * 0.8 + i) * 1.5
        s = (0.9 if layer == 0 else 1.0) * (0.85 + 0.15 * eo3(tt / 0.6))
        sh = p['spr'].copy(); sh[..., :3] = 0; sh[..., 3] = 0.5
        pastec(dst, sh, p['x'] + 10, y + 18, a * 0.6, s, rot=rot)
        pastec(dst, p['spr'], p['x'], y, a, s, rot=rot)

def ripples(dst, t):
    for k in range(3):
        t0 = EV['everybody'] + k * 0.35; tt = t - t0
        if not (0 <= tt < 1.6): continue
        r = 60 + eo3(tt / 1.6) * 760; a = (1 - tt / 1.6) ** 1.5 * 0.55
        lay = np.zeros((H, W), np.float32); cv2.circle(lay, (540, 860), int(r), 1.0, 3, cv2.LINE_AA)
        g = cv2.GaussianBlur(lay, (0, 0), 8)
        dst += (lay * a * 0.8 + g * a * 2.2)[..., None] * GOLD / 255 * 255 * 0.5

def light_leak(dst, t):
    t0 = EV['hug'] - 0.1
    if not (t0 <= t < t0 + 1.8): return
    p = (t - t0) / 1.8; a = math.sin(p * math.pi) * 0.5
    cx = lerp(150, 950, eio(p)); cy = lerp(420, 900, p)
    lw, lh = W // 8, H // 8; ly, lx = np.mgrid[0:lh, 0:lw].astype(np.float32)
    g = np.exp(-(((lx - cx / 8) ** 2) / (2 * 40 ** 2) + ((ly - cy / 8) ** 2) / (2 * 60 ** 2)))[..., None] * np.array(TH['leak'])
    dst += cv2.resize(g.astype(np.float32), (W, H)) * a

def bars(dst, t):
    t0 = EV['successful'] - 0.35; c = clip('c20')
    if not (t0 <= t < c['o1']): return
    al = clamp((t - t0) / 0.15) * clamp((c['o1'] - t) / 0.12)
    w, h = 380, 250; panel = glass_panel(w, h, 26, alpha=0.86)
    vals = [0.22, 0.36, 0.48, 0.7, 0.95]
    for i, v in enumerate(vals):
        p = eoback((t - t0 - i * 0.08) / 0.35, 1.2); bh = max(0, v * 160 * p)
        x0 = 36 + i * 64; y1 = h - 30
        cv2.rectangle(panel, (x0, int(y1 - bh)), (x0 + 40, y1), (ACC[0] * (0.55 + 0.45 * i / 4), ACC[1] * (0.6 + 0.4 * i / 4), ACC[2] * (0.7 + 0.3 * i / 4), 1.0), -1, cv2.LINE_AA)
    q = clamp((t - t0 - 0.35) / 0.4)
    if q > 0:
        pts = [(56 + i * 64, int(h - 30 - v * 160 - 16)) for i, v in enumerate(vals)]
        n = 1 + int(q * (len(pts) - 1)); cv2.polylines(panel, [np.array(pts[:n + 1][:len(pts)], np.int32)], False, (255, 255, 255, 1.0), 3, cv2.LINE_AA)
    pastec(dst, panel, 790, 1215 + math.sin(t * 1.5) * 3, al, 0.8 + 0.2 * eoback((t - t0) / 0.3))

# --------------------------------------------------------------- headline moments
def hook_text(dst, t):
    if t >= clip('title')['o0'] + 0.05: return
    out = clamp((clip('title')['o0'] - t) / 0.12)
    words = [x for x in WORDS if x['clip'] == 'hook']
    l1 = [x for x in words if x['o0'] < EV['rich_hook']]
    y = 300
    s, asc = text_spr("You don't have to be", F_XB, 74, (255, 255, 255))
    p = eo3((t - 0.05) / 0.3); pastec(dst, s, 540, y + (1 - p) * 30, p * out)
    if t >= EV['rich_hook'] - 0.05:
        p = (t - EV['rich_hook'] + 0.05) / 0.25
        r, _ = text_spr('rich', F_SERIF, 210, (210, 210, 210)); sc = 0.7 + 0.3 * eoback(p)
        pastec(dst, r, 540, 420, eo3(p) * out, sc)
        q = eo3((t - EV['rich_hook'] - 0.12) / 0.2)
        if q > 0: cv2.line(dst, (540 - 190, 438), (int(540 - 190 + 380 * q), 438), tuple(float(v) for v in RED), 10, cv2.LINE_AA)
    if t >= EV['happy_hook'] - 0.35:
        p = (t - EV['happy_hook'] + 0.35) / 0.3
        s2, _ = text_spr('to be', F_XB, 74, (255, 255, 255)); pastec(dst, s2, 540, 1210 + (1 - eo3(p)) * 30, eo3(p) * out)
    if t >= EV['happy_hook'] - 0.04:
        p = (t - EV['happy_hook'] + 0.04) / 0.28
        hp, _ = text_spr('happy.', F_SERIF, 230, tuple(int(v) for v in GOLD)); g, _ = glow_of(hp, 26, GOLD, 0.9)
        sc = 0.75 + 0.25 * eoback(p); pastec(dst, g, 540, 1370, eo3(p) * 0.6 * out, sc, add=True); pastec(dst, hp, 540, 1370, eo3(p) * out, sc)

def title_text(dst, t):
    c = clip('title'); t0 = c['o0']
    if not (t0 <= t < c['o1'] + 0.02): return
    tt = t - t0; out = clamp((c['o1'] - t) / 0.12)
    n = int(round(57 * eoexp(clamp(tt / 0.85)))); s, _ = text_spr(f'{n}', F_BLACK, 300, (255, 255, 255))
    g, _ = glow_of(s, 30, GOLD, 0.5)
    sc = 0.85 + 0.15 * eo3(tt / 0.4); pastec(dst, g, 540, 300, 0.5 * out, sc, add=True); pastec(dst, s, 540, 300, clamp(tt / 0.12) * out, sc)
    if tt > 0.75:
        p = eo3((tt - 0.75) / 0.3); s2, _ = text_spr('YEARS APART', F_SEMI, 46, tuple(int(v) for v in GOLD), track=16)
        pastec(dst, s2, 540, 470 + (1 - p) * 20, p * out)
    # floating name tags anchored to people in the two-shot
    for i, (lab, x, ta) in enumerate([('THE BOY', 270, 0.95), ('THE MAN', 840, 1.1)]):
        if tt < ta - 0.1: continue
        p = eoback((tt - ta + 0.1) / 0.3, 1.4); spr, _ = text_spr(lab, F_SEMI, 26, (255, 255, 255), track=4)
        pw = spr.shape[1] + 14; pnl = glass_panel(pw, 54, 27, alpha=0.75)
        y = 600 + (1 - p) * 20
        pastec(dst, pnl, x, y, clamp(p) * out, 0.8 + 0.2 * p); pastec(dst, spr, x, y + 3, clamp(p) * out, 0.8 + 0.2 * p)
        cv2.line(dst, (x, int(y + 28)), (x, int(y + 28 + 70 * clamp(p))), tuple(float(v) * clamp(p) * out for v in ACC), 2, cv2.LINE_AA)
    if tt > 0.4:
        p = eo3((tt - 0.4) / 0.4); s3, _ = text_spr('a boy and a man talk about life', F_SERIF, 62, (225, 225, 225))
        pastec(dst, s3, 540, 1240 + (1 - p) * 16, p * out)

def be_yourself(dst, t):
    t0 = EV['be_yourself'] - 0.45; t1 = EV['be_yourself'] + 1.35
    if not (t0 <= t < t1): return
    out = clamp((t1 - t) / 0.18)
    p = (t - t0) / 0.25
    s, _ = text_spr('BE', F_BLACK, 250, (255, 255, 255)); pastec(dst, s, 540, 700, eo3(p) * out, 0.8 + 0.2 * eoback(p))
    if t >= EV['be_yourself'] - 0.05:
        q = (t - EV['be_yourself'] + 0.05) / 0.3
        y, _ = text_spr('yourself.', F_SERIF, 250, tuple(int(v) for v in GOLD)); g, _ = glow_of(y, 30, GOLD, 0.8)
        sc = 0.8 + 0.2 * eoback(q); pastec(dst, g, 540, 920, eo3(q) * 0.6 * out, sc, add=True); pastec(dst, y, 540, 920, eo3(q) * out, sc)
def be_dim(t):
    t0 = EV['be_yourself'] - 0.45; t1 = EV['be_yourself'] + 1.35
    if not (t0 - 0.01 <= t < t1 + 0.3): return 1.0, 1.0
    p = eio((t - t0) / 0.3) * clamp((t1 + 0.3 - t) / 0.3)
    return 1 - 0.62 * p, 1 - 0.14 * p

def end_card(dst, t):
    t0 = EV['end']
    if t < t0 - 0.1: return
    tt = t - t0; fo = clamp((TOTAL - t) / 0.6)
    p = eo3((tt - 0.15) / 0.4); s, _ = text_spr('57 YEARS APART', F_BLACK, 92, (255, 255, 255), track=2)
    pastec(dst, s, 540, 840 + (1 - p) * 30, p * fo)
    q = eo3((tt - 0.55) / 0.45); s2, _ = text_spr('keep life going.', F_SERIF, 120, tuple(int(v) for v in GOLD)); g, _ = glow_of(s2, 22, GOLD, 0.7)
    pastec(dst, g, 540, 990 + (1 - q) * 24, q * 0.5 * fo, add=True); pastec(dst, s2, 540, 990 + (1 - q) * 24, q * fo)
    r = eo3((tt - 0.4) / 0.6); cv2.line(dst, (int(540 - 160 * r), 905), (int(540 + 160 * r), 905), tuple(float(v) * 0.6 * fo for v in ACC), 2, cv2.LINE_AA)

# --------------------------------------------------------------- per-frame
def grade_mix_at(t):
    a = EV['passed'] + 0.05; b = clip('c14')['o0']
    if t < a: return 0.0
    if t < b: return eio((t - a) / 0.9)
    return 1 - eio((t - b) / 0.7)

def card_state(t):
    """position/scale/tilt/blur for transitions."""
    s = seg_at(t); rc = rect_of(s)
    # morph between layouts when shot changes rect
    i = SEGS.index(s)
    if i > 0 and rect_of(SEGS[i - 1]) != rc and SEGS[i - 1]['sec'] == s['sec']:
        p = eio((t - s['o0']) / 0.26); pr = rect_of(SEGS[i - 1]); rc = tuple(lerp(a, b, p) for a, b in zip(pr, rc))
    if s['sec'] == 'title' and i > 0:
        pass
    cx, cy, cw, ch = rc; scale = 1.0; rotx = 0.0; blur = 0; alpha = 1.0; dy = 0
    if t < 0.45:  # opening slam
        p = eoexp(t / 0.45); scale = lerp(1.22, 1.0, p); blur = (1 - p) * 30; alpha = clamp(t / 0.12)
    for tb in WHIPS:
        if tb - 0.2 <= t < tb:
            p = ei3((t - tb + 0.2) / 0.2); dy = -300 * p; rotx = 14 * p; blur = 70 * p; scale = 1 - 0.05 * p
        elif tb <= t < tb + 0.34:
            p = eo3((t - tb) / 0.34); dy = 340 * (1 - p); rotx = -16 * (1 - p); blur = 60 * (1 - p) ** 2; scale = 1 - 0.05 * (1 - p)
    if t >= EV['end']:
        p = eio((t - EV['end']) / 0.6); scale *= 1 - 0.12 * p; alpha *= 1 - p; dy -= 40 * p
    return s, int(round(cw)), int(round(ch)), cx, cy + dy, scale, rotx, blur, alpha

def render(i):
    t = i / FPS
    gm = grade_mix_at(t)
    camx = math.sin(t * 0.45) * 7; camy = math.cos(t * 0.37) * 6
    dst = draw_bg(t, gm, camx, camy)
    if t < 0.15: dst *= t / 0.15
    s, cw, ch, cx, cy, sc, rx, bl, al = card_state(t)
    polaroids(dst, t, 0)
    if al > 0.003:
        img = card_content(t, s, cw, ch)
        img = grade(img, gm) * card_vig(cw, ch)
        dimv, dims = be_dim(t)
        draw_card(dst, img, cx + camx, cy + camy, sc * dims, rx, bl, al, dimv)
    polaroids(dst, t, 1)
    # graphics
    hook_text(dst, t); title_text(dst, t)
    homework(dst, t); ability_graph(dst, t); chevrons(dst, t); still_can(dst, t); time_ring(dst, t)
    sparkles(dst, t, EV['imagination'] - 0.1, EV['imagination'] + 0.4); sparkles(dst, t, EV['happy_hook'], EV['happy_hook'] + 0.3, 12)
    sparkles(dst, t, EV['happy1'], EV['happy1'] + 0.3, 14)
    ecg(dst, t); ripples(dst, t); light_leak(dst, t); bars(dst, t)
    be_yourself(dst, t)
    chip(dst, t); draw_captions(dst, t); end_card(dst, t)
    # finishing: vignette, grain, progress
    dst *= VIG
    dst += GRAIN[i % 6] * 5.5
    progress(dst, t)
    if t > TOTAL - 0.5: dst *= clamp((TOTAL - t) / 0.5)
    return np.clip(dst, 0, 255).astype(np.uint8)

if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'stills':
        PV=os.environ.get('PV','preview'); os.makedirs(PV, exist_ok=True)
        for ts in sys.argv[2:]:
            tt = float(ts); fr = render(int(round(tt * FPS)))
            Image.fromarray(fr).resize((540, 960), Image.LANCZOS).save(f'{PV}/s_{tt:06.2f}.jpg', quality=88)
        sys.exit()
    a, b = (int(float(sys.argv[1]) * FPS), int(float(sys.argv[2]) * FPS)) if len(sys.argv) > 2 else (0, NF)
    out = sys.argv[3] if len(sys.argv) > 3 else 'video_only.mp4'
    enc = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                            '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    import time; st = time.time()
    for i in range(a, b):
        enc.stdin.write(render(i).tobytes())
        if i % 100 == 0: print(f'frame {i}/{b} {time.time() - st:.0f}s', flush=True)
    enc.stdin.close(); enc.wait(); print('done', time.time() - st)
