"""Tiny 2.5D/3D compositing engine: perspective camera, textured quads, phone model, DOF, easing."""
import math, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
from timing import W, H

ROOT = '/home/user/Video-editing/kupimotor/'
F_UNB = ROOT + 'assets/fonts/Unbounded.ttf'
FD = '/usr/share/fonts/opentype/inter/'
F_IB, F_IXB, F_IS, F_IM = FD + 'InterDisplay-Bold.otf', FD + 'InterDisplay-ExtraBold.otf', FD + 'InterDisplay-SemiBold.otf', FD + 'InterDisplay-Medium.otf'
BLUE = (0, 137, 255)

# ------------------------------------------------------------------ easing
def clamp(x, a=0.0, b=1.0): return a if x < a else b if x > b else x
def lin(t, a, b): return clamp((t - a) / (b - a)) if b > a else float(t >= a)
def eo3(p): p = clamp(p); return 1 - (1 - p) ** 3
def ei3(p): p = clamp(p); return p ** 3
def eio(p): p = clamp(p); return 4 * p ** 3 if p < .5 else 1 - (-2 * p + 2) ** 3 / 2
def eoexp(p): p = clamp(p); return 1.0 if p >= 1 else 1 - 2 ** (-10 * p)
def eioexp(p):
    p = clamp(p)
    if p in (0, 1): return p
    return 2 ** (20 * p - 10) / 2 if p < .5 else (2 - 2 ** (-20 * p + 10)) / 2
def eoback(p, s=1.4): p = clamp(p) - 1; return p * p * ((s + 1) * p + s) + 1
def mix(a, b, p): return a + (b - a) * p
def mixv(a, b, p): return tuple(x + (y - x) * p for x, y in zip(a, b))

# ------------------------------------------------------------------ camera
class Cam:
    def __init__(self, pos=(0, 0, -1500), yaw=0, pitch=0, roll=0, f=1500):
        self.pos = np.array(pos, float); self.f = f
        self.R = rot(pitch, yaw, roll)   # camera orientation
    def to_cam(self, p): return (np.asarray(p, float) - self.pos) @ self.R   # R columns = cam axes
    def project(self, pc):
        z = pc[..., 2]
        return np.stack([W / 2 + self.f * pc[..., 0] / z, H / 2 + self.f * pc[..., 1] / z], -1), z

def rot(rx, ry, rz):
    a, b, c = map(math.radians, (rx, ry, rz))
    Rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    Rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return Ry @ Rx @ Rz

# ------------------------------------------------------------------ textures
class Tex:
    """RGBA float32 texture (rgb 0..255 premult-free, a 0..1) with blur mips for depth of field."""
    def __init__(self, rgba):
        self.levels = {0: rgba.astype(np.float32)}
        self.h, self.w = rgba.shape[:2]
    def level(self, sigma):
        k = int(round(min(sigma, 24) / 2)) * 2
        if k <= 0: return self.levels[0]
        if k not in self.levels:
            base = self.levels[0]; pad = int(k * 2)
            p = cv2.copyMakeBorder(base, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
            a = p[..., 3:4]; rgb = p[..., :3] * a
            rgb = cv2.GaussianBlur(rgb, (0, 0), k); a2 = cv2.GaussianBlur(p[..., 3], (0, 0), k)[..., None]
            out = np.concatenate([rgb / np.maximum(a2, 1e-4), a2], -1)[pad:-pad, pad:-pad]
            self.levels[k] = out.astype(np.float32)
        return self.levels[k]

def pil_rgba(im): a = np.asarray(im.convert('RGBA'), np.float32); a[..., 3] /= 255; return a
def load_rgba(path, size=None):
    im = Image.open(path).convert('RGBA')
    if size: im = im.resize(size, Image.LANCZOS)
    return pil_rgba(im)
def rrect_mask(w, h, r, ss=3):
    im = Image.new('L', (w * ss, h * ss), 0); ImageDraw.Draw(im).rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], r * ss, fill=255)
    return np.asarray(im.resize((w, h), Image.LANCZOS), np.float32) / 255

_fonts = {}
def font(path, size, var=None):
    k = (path, size, var)
    if k not in _fonts:
        f = ImageFont.truetype(path, size)
        if var: f.set_variation_by_name(var)
        _fonts[k] = f
    return _fonts[k]
_txt = {}
def text_rgba(txt, path, size, color=(255, 255, 255), var=None, track=0, pad=None):
    k = (txt, path, size, tuple(color), var, track)
    if k in _txt: return _txt[k]
    f = font(path, size, var); asc, desc = f.getmetrics(); pad = pad if pad is not None else int(size * .3)
    widths = [f.getlength(c) + track for c in txt]; tw = int(sum(widths) - track if txt else 0) + 4
    im = Image.new('RGBA', (tw + 2 * pad, asc + desc + 2 * pad), (0, 0, 0, 0)); d = ImageDraw.Draw(im); x = pad
    if track:
        for c, wd in zip(txt, widths): d.text((x, pad), c, font=f, fill=tuple(color) + (255,)); x += wd
    else: d.text((pad, pad), txt, font=f, fill=tuple(color) + (255,))
    r = pil_rgba(im); _txt[k] = r; return r

# ------------------------------------------------------------------ 2D compositing
def paste(dst, spr, x, y, alpha=1.0, add=False):
    if alpha <= 0.002: return
    h, w = spr.shape[:2]; x, y = int(round(x)), int(round(y))
    DH, DW = dst.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, DW), min(y + h, DH)
    if x0 >= x1 or y0 >= y1: return
    s = spr[y0 - y:y1 - y, x0 - x:x1 - x]; a = s[..., 3:4] * alpha; roi = dst[y0:y1, x0:x1]
    if roi.shape[2] == 4:   # compositing onto an RGBA sprite
        rgb = roi[..., :3]; rgb *= 1 - a; rgb += s[..., :3] * a; roi[..., 3:4] = np.maximum(roi[..., 3:4], a); return
    if add: roi += s[..., :3] * a
    else: roi *= 1 - a; roi += s[..., :3] * a
def pastec(dst, spr, cx, cy, alpha=1.0, scale=1.0, add=False):
    if alpha <= 0.002 or scale <= 0.01: return
    if abs(scale - 1) > 1e-3: spr = cv2.resize(spr, (max(1, int(spr.shape[1] * scale)), max(1, int(spr.shape[0] * scale))), interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR)
    paste(dst, spr, cx - spr.shape[1] / 2, cy - spr.shape[0] / 2, alpha, add)
def glow(spr, sigma, color, k=1.0):
    pad = int(sigma * 2.5); a = cv2.copyMakeBorder(spr[..., 3], pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
    a = cv2.GaussianBlur(a, (0, 0), sigma) * k; out = np.zeros(a.shape + (4,), np.float32); out[..., :3] = color; out[..., 3] = np.clip(a, 0, 1); return out

# ------------------------------------------------------------------ 3D quad
def draw_quad(dst, cam, tex, center, size, rotd=(0, 0, 0), alpha=1.0, focus=None, dof=0.0, shade=True, add=False, flipy=False, extra_blur=0.0):
    """Render a textured quad of world size (w,h) at center with rotation (deg). Returns screen quad."""
    w, h = size; R = rot(*rotd)
    loc = np.array([[-w / 2, -h / 2, 0], [w / 2, -h / 2, 0], [w / 2, h / 2, 0], [-w / 2, h / 2, 0]], float)
    if flipy: loc = loc[[3, 2, 1, 0]]
    world = loc @ R.T + np.asarray(center, float)
    pc = cam.to_cam(world)
    if (pc[:, 2] < 60).any(): return None
    pts, z = cam.project(pc)
    if alpha <= 0.002: return pts
    sig = extra_blur
    if focus is not None: sig += dof * abs(float(z.mean()) - focus) / 100.0
    src = tex.level(sig)
    th, tw = src.shape[:2]
    bx0, by0 = np.floor(pts.min(0)).astype(int) - 2; bx1, by1 = np.ceil(pts.max(0)).astype(int) + 2
    cx0, cy0, cx1, cy1 = max(bx0, 0), max(by0, 0), min(bx1, W), min(by1, H)
    if cx0 >= cx1 or cy0 >= cy1: return pts
    M = cv2.getPerspectiveTransform(np.float32([[0, 0], [tw, 0], [tw, th], [0, th]]), (pts - [cx0, cy0]).astype(np.float32))
    out = cv2.warpPerspective(src, M, (cx1 - cx0, cy1 - cy0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    if shade:
        n = R @ np.array([0, 0, -1.0]); v = cam.pos - np.asarray(center, float); v /= np.linalg.norm(v) + 1e-9
        out[..., :3] *= 0.80 + 0.20 * max(0.0, float(n @ v))
    a = out[..., 3:4] * alpha; roi = dst[cy0:cy1, cx0:cx1]
    if add: roi += out[..., :3] * a
    else: roi *= 1 - a; roi += out[..., :3] * a
    return pts

# ------------------------------------------------------------------ phone model
PW, PH, PR, BZ = 600, 1240, 86, 20          # body size, corner radius, bezel
SW, SH = PW - 2 * BZ, PH - 2 * BZ
_phone_cache = {}
def phone_parts():
    if 'body' in _phone_cache: return _phone_cache
    m = rrect_mask(PW, PH, PR); inner = rrect_mask(PW - 6, PH - 6, PR - 3)
    rim = np.clip(m - np.pad(inner, 3), 0, 1)
    body = np.zeros((PH, PW, 4), np.float32); body[..., :3] = (10, 11, 13); body[..., 3] = m
    body[..., :3] += rim[..., None] * np.array([70, 78, 92])          # titanium rim highlight
    _phone_cache['body'] = body
    _phone_cache['smask'] = rrect_mask(SW, SH, PR - BZ)
    side = np.zeros((PH, PW, 4), np.float32); side[..., 3] = m
    g = np.linspace(1, 0.35, PH)[:, None]; side[..., :3] = (np.array([58, 64, 74]) * g[..., None])
    _phone_cache['side'] = Tex(side)
    back = np.zeros((PH, PW, 4), np.float32); back[..., 3] = m; back[..., :3] = (22, 24, 28)
    yy, xx = np.mgrid[0:PH, 0:PW]; back[..., :3] += (np.clip(1 - np.hypot(xx - PW * .3, yy - PH * .2) / 900, 0, 1) * 26)[..., None]
    cb = rrect_mask(250, 250, 70); back[60:310, 50:300, :3] = back[60:310, 50:300, :3] * (1 - cb[..., None] * .6) + 8 * cb[..., None]
    for cx, cy in ((120, 130), (230, 130), (120, 240)):
        cv2.circle(back, (cx, cy), 44, (6, 6, 8, 1), -1, cv2.LINE_AA); cv2.circle(back, (cx, cy), 46, (60, 64, 72, 1), 3, cv2.LINE_AA)
    _phone_cache['back'] = Tex(back)
    return _phone_cache

_screen_cache = {}
def screen_img(key, path, statusbar=False):
    """Fit a real app screenshot / screen recording frame into the phone screen (cover)."""
    if key in _screen_cache: return _screen_cache[key]
    im = Image.open(path).convert('RGB'); top = 64 if statusbar else 0
    s = SW / im.width; nh = int(im.height * s); im = im.resize((SW, nh), Image.LANCZOS)
    can = Image.new('RGB', (SW, SH), (12, 12, 14))
    if nh >= SH - top: can.paste(im.crop((0, (nh - (SH - top)) // 2, SW, (nh - (SH - top)) // 2 + SH - top)), (0, top))
    else: can.paste(im, (0, top + (SH - top - nh) // 2))
    arr = np.asarray(can, np.float32)
    if statusbar:   # neutral status area with dynamic island (no invented time/info)
        arr[:top] = (12, 12, 14)
        cv2.rectangle(arr, (SW // 2 - 62, 16), (SW // 2 + 62, 50), (0, 0, 0), -1); cv2.circle(arr, (SW // 2 - 62 + 17, 33), 17, (0, 0, 0), -1, cv2.LINE_AA); cv2.circle(arr, (SW // 2 + 62 - 17, 33), 17, (0, 0, 0), -1, cv2.LINE_AA)
    _screen_cache[key] = arr; return arr

def phone_front(screen_rgb, screen_overlay=None, glare=0.0):
    P = phone_parts(); f = P['body'].copy()
    sc = screen_rgb if screen_overlay is None else screen_overlay(screen_rgb.copy())
    sm = P['smask'][..., None]
    reg = f[BZ:BZ + SH, BZ:BZ + SW]; reg[..., :3] = reg[..., :3] * (1 - sm) + sc * sm
    if glare:  # diagonal glass reflection band
        yy, xx = np.mgrid[0:SH, 0:SW].astype(np.float32)
        band = np.exp(-((xx * 0.55 + yy * 0.45 - glare) / 140) ** 2) * 0.10
        reg[..., :3] += (band * sm[..., 0])[..., None] * 255
    return f

def draw_phone(dst, cam, front_rgba, center, rotd, scale=1.0, alpha=1.0, focus=None, dof=0.0, depth=34, shadow=True, extra_blur=0.0):
    P = phone_parts(); R = rot(*rotd); n = R @ np.array([0, 0, 1.0])
    w, h = PW * scale, PH * scale; c = np.asarray(center, float)
    facing = float((cam.pos - c) @ (R @ np.array([0, 0, -1.0]))) > 0
    if shadow and alpha > 0.01:
        pc = cam.to_cam(c + np.array([0, 60 * scale, 140 * scale]))
        if pc[2] > 60:
            (sx, sy), z = cam.project(pc[None])[0][0], pc[2]
            k = cam.f / z * scale; sh = np.zeros((int(H / 4), int(W / 4)), np.float32)
            cv2.ellipse(sh, (int(sx / 4), int(sy / 4)), (max(1, int(PW * .55 * k / 4)), max(1, int(PH * .5 * k / 4))), 0, 0, 360, 1.0, -1)
            sh = cv2.GaussianBlur(sh, (0, 0), 18 * k + 2); sh = cv2.resize(sh, (W, H))
            dst *= (1 - 0.55 * alpha * sh)[..., None]
    layers = 7
    order = range(layers, 0, -1) if facing else range(1, layers + 1)
    for i in order:
        off = n * (depth * scale * i / layers)
        draw_quad(dst, cam, P['side'], c + off, (w, h), rotd, alpha, focus, dof, shade=False, extra_blur=extra_blur)
    if facing:
        draw_quad(dst, cam, Tex(front_rgba), c, (w, h), rotd, alpha, focus, dof, extra_blur=extra_blur)
    else:
        draw_quad(dst, cam, P['back'], c + n * depth * scale, (w, h), (rotd[0], rotd[1] + 180, -rotd[2]), alpha, focus, dof, extra_blur=extra_blur)

def screen_to_world(center, rotd, scale, u, v):
    """Screen-space (u,v in 0..1 of the phone screen) -> world point on phone front."""
    R = rot(*rotd); x = (-SW / 2 + u * SW) * scale; y = (-SH / 2 + v * SH) * scale
    return np.asarray(center, float) + R @ np.array([x, y, 0.0])
