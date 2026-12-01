"""KupiMotor — „MA, SAMO GLEDAM.“  Scene choreography + frame renderer (60 fps, 1080x1920)."""
import math, os, sys, json, subprocess, numpy as np, cv2
from PIL import Image, ImageDraw
from engine import *
from timing import *

A = ROOT + 'assets/'
rng = np.random.default_rng(11)

# ================================================================== assets (all real / official)
SCR = {k: screen_img(k, A + f'ui/screen_{n}.png') for k, n in
       dict(feed='02', fav='07', kvad='04', oprema='05', usluge='06', form='09').items()}
SCR['listen'] = screen_img('listen', A + 'ui/rec_30.0.png', statusbar=True)
SCR['typed'] = screen_img('typed', A + 'ui/rec_35.6.png', statusbar=True)
SCR['aires'] = screen_img('aires', A + 'ui/rec_38.2.png', statusbar=True)

def card_tex(name):
    im = Image.open(A + f'ui/card_{name}.png').convert('RGB'); w, h = im.size; pad = 40
    arr = np.zeros((h + 2 * pad, w + 2 * pad, 4), np.float32)
    m = rrect_mask(w, h, 22)
    sh = np.zeros(arr.shape[:2], np.float32); sh[pad + 14:pad + 14 + h, pad:pad + w] = m; sh = cv2.GaussianBlur(sh, (0, 0), 14) * 0.55
    arr[..., 3] = sh
    reg = arr[pad:pad + h, pad:pad + w]; rgb = np.asarray(im, np.float32)
    reg[..., :3] = reg[..., :3] * (1 - m[..., None]) + rgb * m[..., None]; reg[..., 3] = np.maximum(reg[..., 3], m)
    return Tex(arr), (w + 2 * pad, h + 2 * pad)
CARDS = {n: card_tex(n) for n in ('ducati', 'bmw', 'yamaha', 'triumph', 'sym')}

def share_tex():
    im = Image.open(A + 'ui/share_row.png').convert('RGB').crop((90, 18, 960, 160)); w, h = im.size; pad = 26
    arr = np.zeros((h + 2 * pad, w + 2 * pad, 4), np.float32); m = rrect_mask(w, h, 40)
    sh = np.zeros(arr.shape[:2], np.float32); sh[pad + 10:pad + 10 + h, pad:pad + w] = m; arr[..., 3] = cv2.GaussianBlur(sh, (0, 0), 12) * .5
    reg = arr[pad:pad + h, pad:pad + w]; rgb = np.asarray(im, np.float32)
    reg[..., :3] = reg[..., :3] * (1 - m[..., None]) + rgb * m[..., None]; reg[..., 3] = np.maximum(reg[..., 3], m)
    return Tex(arr), (w + 2 * pad, h + 2 * pad)
SHARE = share_tex()

def logo_parts():
    im = np.asarray(Image.open(A + 'brand/kupimotor_logo_official.png').convert('RGBA'), np.float32); im[..., 3] /= 255
    h, w = im.shape[:2]; yy, xx = np.mgrid[0:h, 0:w]
    blue = (im[..., 2] > 150) & (im[..., 0] < 120)
    icon = blue & (yy < 58) & (xx > 360)
    parts = {}
    for k, m in (('icon', icon), ('kupi', blue & ~icon), ('motor', ~blue)):
        p = im.copy(); p[..., 3] *= m; parts[k] = p
    return parts, (w, h)
LOGO, LOGO_WH = logo_parts()
BADGES = [load_rgba(A + 'brand/appstore_badge_en.png'), load_rgba(A + 'brand/googleplay_badge_en.png')]
def trim(a):
    ys, xs = np.where(a[..., 3] > 0.02); return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
BADGES = [trim(b) for b in BADGES]

# VO envelope (drives the dictation waveform)
def vo_env():
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', ROOT + 'tts/vo_marcus.mp3', '-ac', '1', '-ar', '6000', '-f', 's16le', '-'], capture_output=True).stdout
    a = np.abs(np.frombuffer(raw, np.int16).astype(np.float32) / 32768); hop = 100
    e = np.array([a[i:i + hop].mean() for i in range(0, len(a), hop)]); return e / (e.max() + 1e-6), 6000 / hop
ENV, ENV_RATE = vo_env()
def env_at(t):
    i = int((t - VO_OFFSET) * ENV_RATE); return float(ENV[i]) if 0 <= i < len(ENV) else 0.0

# ================================================================== background
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
BG = np.zeros((H, W, 3), np.float32)
g = (yy / H)[..., None]; BG[:] = np.array([6, 8, 13]) * (1 - g) + np.array([3, 4, 8]) * g
VIG = np.clip(1.12 - 0.5 * (((xx - 540) / 700) ** 2 + ((yy - 960) / 1150) ** 2), 0.45, 1)[..., None]
GRAIN = [cv2.resize(rng.normal(0, 1, (H // 2, W // 2)).astype(np.float32), (W, H))[..., None] for _ in range(8)]
LW, LH = W // 8, H // 8; ly, lx = np.mgrid[0:LH, 0:LW].astype(np.float32)
def light(cx, cy, rx, ry, color, k):
    gm = np.exp(-(((lx - cx / 8) / (rx / 8)) ** 2 + ((ly - cy / 8) / (ry / 8)) ** 2))[..., None] * np.array(color, np.float32) * k
    return cv2.resize(gm.astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)

# ================================================================== hero type (extruded 3D)
_hero = {}
def hero_tex(txt, size, color=(255, 255, 255), var='Black'):
    k = (txt, size, color, var)
    if k not in _hero:
        f = text_rgba(txt, F_UNB, size, color, var=var)
        side = f.copy(); side[..., :3] = (0, 70, 150)
        _hero[k] = (Tex(f), Tex(side), (f.shape[1], f.shape[0]))
    return _hero[k]
def draw_hero(dst, cam, txt, size, center, rotd=(0, 0, 0), alpha=1.0, focus=None, dof=0.0, depth=26, color=(255, 255, 255), extra_blur=0.0, layers=6):
    ft, st, (w, h) = hero_tex(txt, size, color)
    n = rot(*rotd) @ np.array([0, 0, 1.0]); c = np.asarray(center, float)
    for i in range(layers, 0, -1):
        draw_quad(dst, cam, st, c + n * depth * i / layers, (w, h), rotd, alpha, focus, dof, shade=False, extra_blur=extra_blur)
    draw_quad(dst, cam, ft, c, (w, h), rotd, alpha, focus, dof, extra_blur=extra_blur)

# ================================================================== captions (top safe area)
CAP_Y = 262
def draw_caption(dst, t):
    for a, b, line in SUBS:
        if not (a - 0.05 <= t < b + 0.25): continue
        words = line.split(' '); n = len(words); out = clamp((b + 0.25 - t) / 0.2)
        sprs = []
        for i, wd in enumerate(words):
            key = wd.strip('.,?!')
            col = BLUE if key in KEYWORDS else (255, 255, 255)
            sprs.append(text_rgba(wd, F_IB, 52, col))
        # wrap into lines of max width 940
        lines, cur, cw = [], [], 0
        for i, s in enumerate(sprs):
            ww = s.shape[1] - 30
            if cur and cw + ww > 940: lines.append(cur); cur, cw = [], 0
            cur.append(i); cw += ww
        lines.append(cur)
        for li, idx in enumerate(lines):
            tot = sum(sprs[i].shape[1] - 30 for i in idx) + 12 * (len(idx) - 1); x = 540 - tot / 2
            for i in idx:
                wt = a + (b - a) * 0.92 * i / max(n, 1)
                p = eo3((t - wt) / 0.18)
                if p > 0:
                    s = sprs[i]; y = CAP_Y + li * 66 + (1 - p) * 18
                    sh = s.copy(); sh[..., :3] = 0; sh[..., 3] = cv2.GaussianBlur(sh[..., 3], (0, 0), 7) * .8
                    paste(dst, sh, x - 15, y - s.shape[0] / 2 + 4, p * out); paste(dst, s, x - 15, y - s.shape[0] / 2, p * out)
                x += sprs[i].shape[1] - 30 + 12
        return

# ================================================================== scene choreography
def phone_state(t):
    """returns dict(center, rot, scale, screen, alpha, glare)"""
    sc = 0.8; bob = math.sin(t * 1.3) * 8
    if t < S2:
        p = eoexp(lin(t, 1.45, 2.55))
        c = (0, mix(1650, 70, p) + bob * p, 0); r = (mix(24, 6, p), mix(-42, -15, p) + 6 * lin(t, 2.6, S2), mix(-6, 0, p))
        return dict(center=c, rot=r, scale=sc, screen='feed', alpha=1.0 if t > 1.4 else 0.0)
    if t < S3:
        back = eio(lin(t, S2, S2 + 0.5)); ret = eo3(lin(t, CUE['pet'] + 1.0, CUE['pet'] + 1.55))
        z = mix(0, 700, back); z = mix(z, 260, ret) if t > CUE['pet'] + 1.0 else z
        dim = 1 - 0.55 * back + 0.25 * ret
        hero = eio(lin(t, CUE['cenu'] - 0.35, CUE['cenu'] + 0.1)) * (1 - eio(lin(t, S3 - 0.5, S3)))
        z = mix(z, 520, hero * 0.7)
        out = eio(lin(t, S3 - 0.45, S3))
        z = mix(z, 120, out)
        return dict(center=(0, 40 + bob, z), rot=(4, mix(-10, 0, ret), 0), scale=sc, screen='fav', alpha=clamp(dim - 0.3 * hero + out * 0.6))
    if t < S4:
        spin = eioexp(lin(t, S3 - 0.05, S3 + 0.65))
        c = (0, mix(40, 60, spin) + bob, mix(120, 0, spin))
        r = (mix(4, 5, spin), -360 * spin + mix(0, -10, spin) + 3 * math.sin(t * .7), 0)
        scr = 'fav' if spin < 0.5 else 'form'
        if t >= CUE['izdiktiras'] - 0.25: scr = 'listen'
        if t >= CUE['opis'] + 0.55: scr = 'typed'
        if t >= CUE['sastavis'] + 0.1: scr = 'aires'
        lean = eio(lin(t, CUE['samo2'] - 0.2, CUE['samo2'] + 0.4)) * (1 - eio(lin(t, CUE['ai'] + 0.2, CUE['ai'] + 0.8)))
        c = (c[0], c[1] - 60 * lean, c[2])
        return dict(center=c, rot=r, scale=sc, screen=scr, alpha=1.0)
    return None

LINEUP = [('MOTORI', 'fav', 'motori'), ('KVADOVI', 'kvad', 'kvadovi'), ('OPREMA', 'oprema', 'oprema'), ('SERVISI', 'usluge', 'servisi')]
LX = [-800, -267, 267, 800]; LZ = 640

def cam_state(t):
    pos = [0.0, 0.0, -1500.0]; yaw = pitch = roll = 0.0
    if t < S2:
        pos[2] = mix(-1500, -1400, eio(lin(t, 0, 3.0))); yaw = mix(0.8, -1.5, eio(lin(t, 0, 3.5))); pitch = mix(-3, 0, eio(lin(t, 0.0, 2.6)))
    elif t < S3:
        k = (t - S2); yaw = math.sin(k * 0.6) * 3; pos[0] = math.sin(k * 0.5) * 40; pos[2] = -1450
    elif t < S4:
        pos[2] = -1460; yaw = math.sin(t * .5) * 1.5
    elif t < S5:
        cues = [CUE[x[2]] for x in LINEUP]
        x = mix(0, LX[0], eio(lin(t, S4, cues[0])))
        for i in range(1, 4): x = mix(x, LX[i], eioexp(lin(t, cues[i] - 0.33, cues[i] + 0.05)))
        x = mix(x, 0, eioexp(lin(t, CUE['sve'] - 0.3, CUE['sve'] + 0.35)))
        pos = [x * 0.82, 0, mix(-1500, -1550, lin(t, S4, S5))]; yaw = -x * 0.004
    else:
        k = eio(lin(t, S5, S5 + 0.9)); pos = [0, mix(0, -60, k), mix(-1550, -1500, k)]; pitch = mix(0, 1.5, k); yaw = math.sin(t * .4) * 1.2
    return Cam(pos, yaw, pitch, roll)

BLUR_WINDOWS = [(1.45, 2.5), (S2 - 0.05, S2 + 0.5), (CUE['pet'] + 0.9, CUE['pet'] + 1.6), (CUE['cenu'] - 0.4, CUE['cenu'] + 0.1),
                (CUE['posaljes'] + 0.3, CUE['posaljes'] + 0.8), (S3 - 0.5, S3 + 0.7), (S4 - 0.1, S4 + 0.45), (CUE['kvadovi'] - 0.4, CUE['servisi'] + 0.1),
                (CUE['sve'] - 0.35, CUE['sve'] + 0.45), (S5 - 0.1, S5 + 0.8), (CUE['kupimotor'], CUE['kupimotor'] + 0.5)]
def samples_at(t): return 3 if any(a <= t <= b for a, b in BLUR_WINDOWS) else 1

# ---------------------------------------------------------------- S1 hero words
def _s1_layout():
    sz = 124; g = 40
    wm = hero_tex('MA,', sz)[2][0] - 2 * int(sz * .3); ws = hero_tex('SAMO', sz)[2][0] - 2 * int(sz * .3)
    tot = wm + g + ws; xm = -tot / 2 + wm / 2; xs = tot / 2 - ws / 2
    return [('MA,', 'ma', (xm, -150)), ('SAMO', 'samo', (xs, -150)), ('GLEDAM.', 'gledam', (0, 60))]
S1_WORDS = _s1_layout()
def scene1_type(dst, cam, t, objs):
    if t >= S2: return
    push = eio(lin(t, 1.45, 2.6)); gone = eio(lin(t, 2.7, 3.15))
    for txt, cue, (x, y) in S1_WORDS:
        p = eoexp(lin(t, CUE[cue] - 0.12, CUE[cue] + 0.38))
        if p <= 0: continue
        size = 124 if txt != 'GLEDAM.' else 160
        z = mix(2200, 0, p); z = mix(z, 760, push) + 1400 * gone
        yy_ = mix(y, y - 880 + (40 if txt == 'GLEDAM.' else 0), push)
        al = clamp(p * 1.6) * (1 - gone)
        objs.append((float(cam.to_cam((x, yy_, z))[2]), lambda d, c, txt=txt, size=size, x=x, yy_=yy_, z=z, p=p, al=al:
                     draw_hero(d, c, txt, size, (x, yy_, z), (0, mix(30, 0, p) + 4 * push, 0), al, focus=1500, dof=1.4, depth=34)))

# ---------------------------------------------------------------- S2 "5 minuta kasnije" + cards
CARD_ORDER = ['ducati', 'bmw', 'yamaha', 'triumph', 'sym']
CARD_Y = [-40, -330, 280, -160, 330]
def card_pose(i, t):
    t0 = CUE['pet'] + 1.05; burst = eoexp(lin(t, t0 + i * 0.05, t0 + 0.75 + i * 0.05))
    th = math.radians(i * 72 + 28 * (t - t0) + 30)
    R, Rz, cz = 650, 420, 300
    orbit = np.array([R * math.sin(th), CARD_Y[i], cz - Rz * math.cos(th)])
    start = np.array([0, 40, 280.0])
    pos = start + (orbit - start) * burst
    rotd = (0, -math.degrees(th) * 0.35, 0); scale = mix(0.25, 0.95, burst)
    if CARD_ORDER[i] == 'ducati':
        h = eioexp(lin(t, CUE['cenu'] - 0.4, CUE['cenu'] + 0.05))
        pos = pos + (np.array([-10, 30, -380]) - pos) * h; rotd = mixv(rotd, (2, -6 + 3 * math.sin(t * .8), 0), h); scale = mix(scale, 1.02, h)
        sh = eioexp(lin(t, CUE['posaljes'] + 0.3, CUE['posaljes'] + 0.85))
        target = np.array([-150, 470, -380]); arc = np.array([0, -180 * math.sin(math.pi * sh), 0])
        pos = pos + (target - pos) * sh + arc; scale = mix(scale, 0.12, sh); rotd = mixv(rotd, (0, 0, -25), sh)
        return pos, rotd, scale, 1.0 - lin(t, CUE['posaljes'] + 0.8, CUE['posaljes'] + 0.86)
    focus_dim = eio(lin(t, CUE['cenu'] - 0.4, CUE['cenu'])) * 0.45
    clear = eio(lin(t, S3 - 0.55, S3 - 0.05))
    pos = pos + np.array([math.copysign(900, pos[0] if pos[0] else 1), 0, -200]) * clear
    return pos, rotd, scale, (1 - focus_dim) * (1 - clear) * burst
def scene2(dst, cam, t, objs, overlays):
    if not (S2 <= t < S3): return
    # "5 MINUTA KASNIJE"
    a0 = CUE['pet'] - 0.05
    if a0 <= t < a0 + 1.6:
        p = eoexp(lin(t, a0, a0 + 0.4)); q = ei3(lin(t, a0 + 1.0, a0 + 1.45))
        z = mix(900, -150, p) - 1100 * q; al = clamp(p * 1.5) * (1 - q)
        objs.append((float(cam.to_cam((0, 0, z))[2]), lambda d, c, z=z, al=al: draw_hero(d, c, '5', 520, (-10, -60, z), (0, 0, 0), al, focus=1500, dof=0.8, depth=40, layers=8)))
        objs.append((float(cam.to_cam((0, 0, z))[2]) - 1, lambda d, c, z=z, al=al: draw_hero(d, c, 'MINUTA KASNIJE', 78, (0, 250, z), (0, 0, 0), al, focus=1500, dof=0.8, depth=14, layers=4)))
        def ring(d, c, al=al, p=lin(t, a0 + 0.1, a0 + 0.95)):
            if al < 0.02: return
            cx, cy = W / 2, H / 2 - 60; lay = np.zeros((H, W), np.float32)
            cv2.ellipse(lay, (int(cx), int(cy)), (300, 300), -90, 0, 360 * eio(p), 1.0, 6, cv2.LINE_AA)
            gl = cv2.GaussianBlur(lay, (0, 0), 10)
            d += ((lay * 1.0 + gl * 1.6) * al)[..., None] * np.array(BLUE, np.float32) / 255 * 255 * 0.8
        overlays.append(ring)
    for i, n in enumerate(CARD_ORDER):
        if t < CUE['pet'] + 1.05: continue
        pos, rotd, scale, al = card_pose(i, t)
        tex, (w, h) = CARDS[n]
        zc = float(cam.to_cam(pos)[2])
        objs.append((zc, lambda d, c, tex=tex, w=w, h=h, pos=pos, rotd=rotd, scale=scale, al=al:
                     draw_quad(d, c, tex, pos, (w * scale, h * scale), rotd, al, focus=1080 if t > CUE['cenu'] - .3 else 1700, dof=1.0)))
    # share row
    s0 = CUE['kome'] + 0.1
    if s0 <= t < S3:
        p = eoback(lin(t, s0, s0 + 0.45), 1.2); out = eio(lin(t, S3 - 0.5, S3 - 0.1))
        tex, (w, h) = SHARE; pos = (cam.pos[0], mix(760, 470, p) + 500 * out, -380)
        pop = 1 + 0.08 * math.sin(math.pi * lin(t, CUE['posaljes'] + 0.8, CUE['posaljes'] + 1.05))
        objs.append((float(cam.to_cam(pos)[2]) - 5, lambda d, c, pos=pos, p=p, out=out, pop=pop:
                     draw_quad(d, c, tex, pos, (w * .62 * pop, h * .62 * pop), (0, 0, 0), clamp(p) * (1 - out))))
        sent = lin(t, CUE['posaljes'] + 0.88, CUE['posaljes'] + 1.2)
        if sent > 0:
            def chip(d, c, sent=sent, out=out):
                s = text_rgba('POSLATO', F_UNB, 34, (255, 255, 255), var='Bold', track=3)
                w2, h2 = s.shape[1] + 60, 84; pill = np.zeros((h2, w2, 4), np.float32); m = rrect_mask(w2, h2, 42)
                pill[..., :3] = BLUE; pill[..., 3] = m
                cv2.polylines(pill, [np.array([[36, 44], [48, 56], [70, 30]], np.int32)], False, (255, 255, 255, 1), 6, cv2.LINE_AA)
                paste(pill, s, 58, h2 / 2 - s.shape[0] / 2)
                pastec(d, glow(pill, 16, BLUE, .8), 540, 1300, eo3(sent) * .5 * (1 - out), add=True)
                pastec(d, pill, 540, 1300 + (1 - eo3(sent)) * 30, eo3(sent * 1.5) * (1 - out), 0.8 + 0.2 * eoback(sent))
            overlays.append(chip)
    # callouts (price & km) anchored to hero card
    hp = eio(lin(t, CUE['cenu'] - 0.2, CUE['cenu'] + 0.1)) * (1 - eio(lin(t, CUE['posaljes'] + 0.2, CUE['posaljes'] + 0.45)))
    if hp > 0.01:
        pos, rotd, scale, _ = card_pose(0, t); tex, (w, h) = CARDS['ducati']
        def anchor(u, v):
            R = rot(*rotd); lp = np.array([(-w / 2 + u * w) * scale, (-h / 2 + v * h) * scale, 0]); return cam.project(cam.to_cam(pos + R @ lp)[None])[0][0]
        def price(d, c, hp=hp, ax=anchor(0.5, 0.075)):
            p = lin(t, CUE['cenu'], CUE['cenu'] + 0.6); val = int(round(22800 * eo3(p) / 100) * 100)
            s = text_rgba(f'{val:,}'.replace(',', '.'), F_UNB, 112, (255, 255, 255), var='Black')
            e = text_rgba('EUR', F_UNB, 48, BLUE, var='Bold')
            x, y = 540 - (s.shape[1] + e.shape[1] - 60) / 2, 405
            g = glow(s, 22, BLUE, 0.6); paste(d, g, x - 55, y - s.shape[0] / 2 - 55, hp * .55, add=True)
            paste(d, s, x, y - s.shape[0] / 2 + (1 - eo3(p * 2)) * 24, hp); paste(d, e, x + s.shape[1] - 50, y - e.shape[0] / 2 + 14, hp * eo3(p * 2))
            cv2.line(d, (int(ax[0]), int(ax[1])), (int(ax[0]), int(y + 62)), tuple(float(v) * hp for v in BLUE), 3, cv2.LINE_AA)
            cv2.circle(d, (int(ax[0]), int(ax[1])), 8, tuple(float(v) * hp for v in BLUE), -1, cv2.LINE_AA)
        overlays.append(price)
        k0 = CUE['kilometara'] - 0.1
        if t >= k0:
            def km(d, c, hp=hp, ax=anchor(0.5, 0.93)):
                p = lin(t, k0, k0 + 0.7); v = int(round(6700 * eo3(p)))
                txt = f'{v:,}'.replace(',', '.')
                s = text_rgba(txt, F_UNB, 104, (255, 255, 255), var='Black'); e = text_rgba('km', F_UNB, 48, BLUE, var='Bold')
                x, y = 540 - (s.shape[1] + e.shape[1] - 60) / 2, 1500
                paste(d, glow(s, 22, BLUE, .6), x - 55, y - s.shape[0] / 2 - 55, hp * .5 * eo3(p * 3), add=True)
                paste(d, s, x, y - s.shape[0] / 2 + (1 - eo3(p * 2)) * 24, hp * eo3(p * 3)); paste(d, e, x + s.shape[1] - 50, y - e.shape[0] / 2 + 14, hp * eo3(p * 3))
                cv2.line(d, (int(ax[0]), int(ax[1])), (int(ax[0]), int(y - 62)), tuple(float(v_) * hp * eo3(p * 3) for v_ in BLUE), 3, cv2.LINE_AA)
                cv2.circle(d, (int(ax[0]), int(ax[1])), 8, tuple(float(v_) * hp * eo3(p * 3) for v_ in BLUE), -1, cv2.LINE_AA)
            overlays.append(km)

# ---------------------------------------------------------------- S3 dictation + AI
RAW = ['Kupljeno Yamahi prije godinu dana', 'ugrađena Kapović', 'dosta fabričke opreme', 'čuvanje kao malo dijete']
def chip_rgba(txt, fg=(235, 238, 245), bg=(28, 32, 40), size=34, border=(255, 255, 255, 0.14), fnt=F_IS):
    s = text_rgba(txt, fnt, size, fg); w2, h2 = s.shape[1] + 24, int(size * 2.0)
    pill = np.zeros((h2, w2, 4), np.float32); m = rrect_mask(w2, h2, h2 // 2); pill[..., :3] = bg; pill[..., 3] = m * 0.92
    cv2.rectangle(pill, (0, 0), (w2 - 1, h2 - 1), 0, 0)
    inner = rrect_mask(w2 - 4, h2 - 4, h2 // 2 - 2); e = np.clip(m - np.pad(inner, 2), 0, 1)
    pill[..., :3] += e[..., None] * 60; pill[..., 3] = np.maximum(pill[..., 3], e * border[3] * 4)
    paste(pill, s, 12, h2 / 2 - s.shape[0] / 2); return pill
def scene3(dst, cam, t, objs, overlays, ph):
    if not (S3 <= t < S4) or ph is None: return
    c, r, scl = ph['center'], ph['rot'], ph['scale']
    def sp(u, v): return cam.project(cam.to_cam(screen_to_world(c, r, scl, u, v))[None])[0][0]
    # waveform (driven by the actual VO envelope)
    w0, w1 = CUE['izdiktiras'] - 0.35, CUE['opis'] + 0.75
    if w0 <= t < w1:
        al = eo3(lin(t, w0, w0 + 0.3)) * (1 - eo3(lin(t, w1 - 0.3, w1)))
        def wave(d, cm, al=al):
            n = 46; bw = 13; gap = 7; tot = n * (bw + gap); x0 = 540 - tot / 2; yc = 1500
            lay = np.zeros((360, W, 4), np.float32)
            for i in range(n):
                tt = t - (abs(i - n / 2) / (n / 2)) * 0.35
                a = env_at(tt) ** 0.7 * (0.35 + 0.65 * math.exp(-((i - n / 2) / (n / 3)) ** 2))
                hh = 10 + a * 150; x = int(x0 + i * (bw + gap))
                cv2.rectangle(lay, (x, int(180 - hh)), (x + bw, int(180 + hh)), (0, 137, 255, 1.0), -1, cv2.LINE_AA)
            g = lay.copy(); g[..., 3] = cv2.GaussianBlur(lay[..., 3], (0, 0), 12)
            paste(d, g, 0, yc - 180, al * .7, add=True); paste(d, lay, 0, yc - 180, al)
        overlays.append(wave)
        # mic pulse at the real "Završite diktiranje" button
        if ph['screen'] == 'listen':
            bx, by = sp(0.28, 0.60)
            def pulse(d, cm, bx=bx, by=by):
                for k in range(3):
                    q = ((t - w0) * 1.2 - k * 0.33) % 1.0
                    cv2.circle(d, (int(bx), int(by)), int(20 + q * 90), tuple(float(v) * (1 - q) * .9 for v in BLUE), 3, cv2.LINE_AA)
            overlays.append(pulse)
        # raw dictated words float from waveform into the description field
        for i, txt in enumerate(RAW):
            ts = CUE['izdiktiras'] + 0.1 + i * 0.24; q = lin(t, ts, ts + 0.75)
            if 0 < q < 1:
                tx, ty = sp(0.5, 0.48)
                sx0 = 540 + (-260, 240, -200, 230)[i]; sy0 = 1470
                x = mix(sx0, tx, eio(q)); y = mix(sy0, ty, eio(q)) - math.sin(math.pi * q) * 120
                spr = chip_rgba(txt)
                def ch(d, cm, spr=spr, x=x, y=y, q=q): pastec(d, spr, x, y, clamp(q * 4) * (1 - ei3(q)), mix(1.0, 0.45, eio(q)))
                overlays.append(ch)
    # AI: tap + scan beam + word corrections
    a0 = CUE['ai'] - 0.05
    if a0 <= t < CUE['sastavis'] + 0.2:
        bx, by = sp(0.5, 0.83); q = lin(t, a0, a0 + 0.5)
        def tap(d, cm, bx=bx, by=by, q=q):
            if q < 1: cv2.circle(d, (int(bx), int(by)), int(18 + 70 * eo3(q)), tuple(float(v) * (1 - q) for v in (255, 255, 255)), 4, cv2.LINE_AA)
        overlays.append(tap)
    if a0 + 0.15 <= t < CUE['sastavis'] + 0.4:
        q = lin(t, a0 + 0.15, CUE['sastavis'] + 0.4)
        p0, p1 = sp(0, mix(-0.05, 1.05, eio(q)) - 0.04), sp(1, mix(-0.05, 1.05, eio(q)))
        def beam(d, cm, p0=p0, p1=p1, q=q):
            lay = np.zeros((H, W), np.float32); cv2.line(lay, (int(p0[0]), int(p0[1])), (int(p1[0]), int(p1[1])), 1.0, 5, cv2.LINE_AA)
            g = cv2.GaussianBlur(lay, (0, 0), 22); al = math.sin(math.pi * q)
            d += ((lay * .9 + g * 2.5) * al)[..., None] * np.array([90, 180, 255], np.float32) * .55
        overlays.append(beam)
    for i, (old, new, side, y0) in enumerate([('Kapović', 'Akrapovič', -1, 760), ('dijete', 'dete', 1, 1080)]):
        ts = CUE['ai'] + 0.05 + i * 0.25; te = CUE['oglas2'] + 0.9
        if ts <= t < te:
            q = lin(t, ts, ts + 0.8); out = eio(lin(t, te - 0.3, te)); x = 540 + side * 330 + side * (1 - eo3(lin(t, ts, ts + 0.4))) * 120
            def corr(d, cm, q=q, out=out, x=x, y0=y0, old=old, new=new):
                a = clamp(lin(t, ts, ts + 0.2)) * (1 - out)
                o = chip_rgba(old, fg=(160, 164, 175), bg=(30, 32, 38), size=46); n2 = chip_rgba(new, fg=(255, 255, 255), bg=BLUE, fnt=F_IB, size=46)
                sw = eio(lin(t, ts + 0.35, ts + 0.7))
                if sw < 1:
                    pastec(d, o, x, y0, a * (1 - sw), 1.0 - 0.15 * sw)
                    if sw > 0: cv2.line(d, (int(x - o.shape[1] / 2 + 14), int(y0)), (int(x - o.shape[1] / 2 + 14 + (o.shape[1] - 28) * min(1, sw * 2)), int(y0)), (230, 230, 235), 3, cv2.LINE_AA)
                if sw > 0:
                    pastec(d, glow(n2, 14, BLUE, .7), x, y0, a * sw * .6, 0.9 + 0.1 * eoback(sw), add=True)
                    pastec(d, n2, x, y0, a * sw, 0.85 + 0.15 * eoback(sw))
            overlays.append(corr)
    # result highlight + accept tap
    if CUE['sastavis'] + 0.1 <= t < S4 - 0.15:
        q = lin(t, CUE['sastavis'] + 0.15, CUE['sastavis'] + 0.55); out = eio(lin(t, S4 - 0.45, S4 - 0.15))
        pts = np.array([sp(0.03, 0.465), sp(0.97, 0.465), sp(0.97, 0.892), sp(0.03, 0.892)], np.int32)
        def hl(d, cm, pts=pts, q=q, out=out):
            lay = np.zeros((H, W), np.float32); cv2.polylines(lay, [pts], True, 1.0, 4, cv2.LINE_AA)
            g = cv2.GaussianBlur(lay, (0, 0), 16); al = eo3(q) * (1 - out)
            d += ((lay + g * 2.2) * al)[..., None] * np.array(BLUE, np.float32) * .9
        overlays.append(hl)
        ta = CUE['oglas2'] + 0.45; bx, by = sp(0.5, 0.762); q2 = lin(t, ta, ta + 0.45)
        if 0 < q2 < 1:
            overlays.append(lambda d, cm, bx=bx, by=by, q2=q2: cv2.circle(d, (int(bx), int(by)), int(16 + 70 * eo3(q2)), tuple(255.0 * (1 - q2) for _ in range(3)), 4, cv2.LINE_AA))

# ---------------------------------------------------------------- S4 categories
def scene4(dst, cam, t, objs, overlays):
    if not (S4 - 0.05 <= t < S5 + 0.6): return
    cues = [CUE[x[2]] for x in LINEUP]; conv = eioexp(lin(t, CUE['sve'] - 0.3, CUE['sve'] + 0.4))
    enter = eoexp(lin(t, S4 - 0.05, S4 + 0.45))
    for i, (label, scr, cue) in enumerate(LINEUP):
        act = eo3(lin(t, CUE[cue] - 0.1, CUE[cue] + 0.2)) * (1 - eo3(lin(t, (cues[i + 1] if i < 3 else CUE['sve']) - 0.1, (cues[i + 1] if i < 3 else CUE['sve']) + 0.2)))
        x = mix(0, LX[i], enter); z = mix(200, LZ, enter)
        x = mix(x, 0, conv); z = mix(z, 0 if i == 0 else 40 + 20 * i, conv)
        yv = math.sin(t * 1.2 + i) * 10 - 30 * act
        sc = 0.8 * (1 + 0.08 * act)
        dx = x - cam.pos[0]; ry = -math.degrees(math.atan2(dx, z - cam.pos[2])) * 0.55
        al = (0.45 + 0.55 * max(act, 1.0 if t < cues[0] - 0.1 and i == 0 else 0.0)) * (1 if i == 0 else 1 - lin(t, CUE['sve'] + 0.2, CUE['sve'] + 0.45))
        if t >= CUE['sve'] - 0.3: al = 1.0 if i == 0 else al
        if i == 0 and t >= S5 - 0.1: continue   # hand-off to the S5 hero phone
        ts = 'feed' if (i == 0 and t > CUE['sve']) else scr
        front = phone_front(SCR[ts], glare=600 + 600 * math.sin(t * .6 + i))
        zc = float(cam.to_cam((x, 40 + yv, z))[2])
        objs.append((zc, lambda d, c, front=front, x=x, yv=yv, z=z, ry=ry, sc=sc, al=al:
                     draw_phone(d, c, front, (x, 40 + yv, z), (4, ry, 0), sc, al, focus=2050 - 400 * conv, dof=0.6)))
        if act > 0.02:
            def lab(d, c, label=label, act=act, x=x, z=z, cue=cue):
                p = eoexp(lin(t, CUE[cue] - 0.1, CUE[cue] + 0.3))
                s = text_rgba(label, F_UNB, 112, (255, 255, 255), var='Black')
                pt = c.project(c.to_cam(np.array([x, -560, z]))[None])[0][0]
                pastec(d, glow(s, 20, BLUE, .6), pt[0], pt[1], act * .5, add=True)
                pastec(d, s, pt[0], pt[1] + (1 - p) * 40, act, 0.9 + 0.1 * p)
            overlays.append(lab)
    if CUE['sve'] - 0.05 <= t < S5 + 0.3:
        def sve(d, c):
            out = eio(lin(t, S5 - 0.1, S5 + 0.3))
            for li, (txt, y) in enumerate([('SVE NA JEDNOM', 330), ('MESTU.', 470)]):
                p = eoexp(lin(t, CUE['sve'] + li * 0.12, CUE['sve'] + 0.45 + li * 0.12))
                s = text_rgba(txt, F_UNB, 82 if li == 0 else 128, (255, 255, 255) if li == 0 else BLUE, var='Black')
                pastec(d, s, 540, y + (1 - p) * 50 - 80 * out, p * (1 - out), 0.92 + 0.08 * p)
        overlays.append(sve)

# ---------------------------------------------------------------- S5 brand reveal
FLOOR_Y = None
def scene5_phone(t):
    k = eioexp(lin(t, S5 - 0.1, S5 + 0.8))
    c = (0, mix(40, 330, k) + math.sin(t * 1.1) * 6, mix(0, 170, k))
    r = (mix(4, 6, k), mix(0, -14, k) + 10 * math.sin((t - S5) * 0.45), 0)
    return c, r, 0.8
def scene5_overlay(d, t):
    if t < CUE['kupimotor'] - 0.1: return
    lw, lh = LOGO_WH; sc = 660 / lw; cx, cy = 540, 335
    base_x, base_y = cx - lw * sc / 2, cy - lh * sc / 2
    k0 = CUE['kupimotor'] - 0.05
    pk = eoexp(lin(t, k0, k0 + 0.45)); pi_ = eoback(lin(t, k0 + 0.25, k0 + 0.7), 2.0); pm = eoexp(lin(t, k0 + 0.35, k0 + 0.8))
    def part(name, p, dy=0.0, wipe=False, rotd=0.0):
        a = LOGO[name]; a = cv2.resize(a, (int(lw * sc), int(lh * sc)), interpolation=cv2.INTER_AREA)
        if wipe:
            m = np.clip((np.arange(a.shape[1])[None, :] - (a.shape[1] * (p * 1.25 - 0.25))) / -60.0, 0, 1)
            a = a.copy(); a[..., 3] *= m
        if rotd:
            ys, xs = np.where(LOGO[name][..., 3] > .1); pcx, pcy = xs.mean() * sc, ys.mean() * sc
            M = cv2.getRotationMatrix2D((pcx, pcy), rotd, 1.0); a = cv2.warpAffine(a, M, (a.shape[1], a.shape[0]))
        paste(d, a, base_x, base_y + dy, 1.0 if wipe else clamp(p * 2))
    gl = eo3(lin(t, k0 + 0.3, k0 + 0.9)) * (0.6 + 0.15 * math.sin(t * 3))
    d += light(cx, cy + 10, 560, 200, BLUE, 0.20 * gl)
    part('kupi', pk, wipe=True)
    if pi_ > 0: part('icon', pi_, dy=(1 - pi_) * -70, rotd=(1 - pi_) * 140)
    if pm > 0:
        a = cv2.resize(LOGO['motor'], (int(lw * sc), int(lh * sc)), interpolation=cv2.INTER_AREA).copy()
        ys = np.arange(a.shape[0])[:, None]; cut = a.shape[0] * 0.52
        a[..., 3] *= (ys > cut); paste(d, a, base_x, base_y + (1 - pm) * 60, clamp(pm * 1.5))
    # CTA
    c0 = CUE['preuzmi'] - 0.05
    if t >= c0:
        p = eoback(lin(t, c0, c0 + 0.45), 1.3)
        s = text_rgba('PREUZMI KUPIMOTOR', F_UNB, 44, (255, 255, 255), var='Black', track=2)
        w2, h2 = s.shape[1] + 60, 112; pill = np.zeros((h2, w2, 4), np.float32); pill[..., :3] = BLUE; pill[..., 3] = rrect_mask(w2, h2, 56)
        paste(pill, s, 30, h2 / 2 - s.shape[0] / 2); shine = lin(t, c0 + 0.5, c0 + 1.3)
        if 0 < shine < 1:
            xs = np.arange(w2)[None, :]; band = np.exp(-((xs - shine * (w2 + 200) + 100) / 40) ** 2)
            pill[..., :3] += (band * 120)[..., None] * pill[..., 3:4]
        pastec(d, glow(pill, 26, BLUE, .7), 540, 640, clamp(p) * .55, add=True)
        pastec(d, pill, 540, 640 + (1 - clamp(p)) * 40, clamp(p * 2), 0.85 + 0.15 * p)
        for i, b in enumerate(BADGES):
            q = eo3(lin(t, c0 + 0.25 + i * 0.1, c0 + 0.7 + i * 0.1)); bh = 92; bs = bh / b.shape[0]
            pastec(d, b, 540 + (-1 if i == 0 else 1) * 175, 772 + (1 - q) * 40, q, bs)
    z0 = CUE['znamo'] - 0.05
    if t >= z0:
        p = eo3(lin(t, z0, z0 + 0.5))
        s = text_rgba('Znamo da ćeš samo da gledaš.', F_IB, 46, (225, 230, 240))
        pastec(d, s, 540, 522 + (1 - p) * 16, p)

# ================================================================== frame
def render_t(t):
    cam = cam_state(t)
    d = BG.copy()
    # brand light follows the hero object
    objs, overlays = [], []
    ph = phone_state(t) if t < S4 else None
    gl_x, gl_y = 540, 980
    if t >= S5:
        d += light(540, 1180, 700, 520, BLUE, 0.13)
        d += light(540, 380, 900, 420, (40, 90, 160), 0.10)
    else:
        d += light(gl_x, gl_y, 650, 760, BLUE, 0.16 + 0.04 * math.sin(t * .9))
    if t < 0.35: d *= eo3(t / 0.35)
    scene1_type(d, cam, t, objs)
    scene2(d, cam, t, objs, overlays)
    if ph is not None and ph['alpha'] > 0.01:
        front = phone_front(SCR[ph['screen']], glare=300 + 500 * math.sin(t * .5))
        zc = float(cam.to_cam(ph['center'])[2])
        objs.append((zc, lambda dd, c, front=front, ph=ph: draw_phone(dd, c, front, ph['center'], ph['rot'], ph['scale'], ph['alpha'], focus=1500, dof=0.25)))
    scene3(d, cam, t, objs, overlays, ph)
    scene4(d, cam, t, objs, overlays)
    if t >= S5 - 0.1 and t >= CUE['sve'] + 0.45:
        c, r, s = scene5_phone(t)
        front = phone_front(SCR['feed'], glare=400 + 500 * math.sin(t * .5))
        # reflection on glossy floor
        lay = np.zeros_like(d); draw_phone(lay, cam, front, c, r, s, 1.0, shadow=False)
        fy = int(cam.project(cam.to_cam(np.array([0, c[1] + PH * s / 2 + 8, c[2]]))[None])[0][0][1])
        if 0 < fy < H:
            hgt = min(H - fy, fy); refl = lay[fy - hgt:fy][::-1]
            fade = np.clip(1 - np.arange(hgt) / 380.0, 0, 1)[:, None, None] * 0.22
            d[fy:fy + hgt] += refl * fade
            fl = np.zeros((H, W, 3), np.float32); fl[fy:] = np.linspace(1, 0, H - fy)[:, None, None] * np.array([8, 14, 26])
            d += fl
        draw_phone(d, cam, front, c, r, s, 1.0, shadow=True)
    for z, fn in sorted(objs, key=lambda o: -o[0]): fn(d, cam)
    for fn in overlays: fn(d, cam)
    draw_caption(d, t)
    scene5_overlay(d, t)
    return d

def render(i):
    t = i / FPS; n = samples_at(t)
    if n == 1: d = render_t(t)
    else:
        d = sum(render_t(t + (k - (n - 1) / 2) / (FPS * n) * 0.9) for k in range(n)) / n
    d *= VIG; d += GRAIN[i % 8] * 3.2
    return np.clip(d, 0, 255).astype(np.uint8)

if __name__ == '__main__':
    if sys.argv[1] == 'stills':
        os.makedirs('stills', exist_ok=True)
        for ts in sys.argv[2:]:
            fr = render(int(round(float(ts) * FPS))); Image.fromarray(fr).resize((540, 960), Image.LANCZOS).save(f'stills/s_{float(ts):05.2f}.jpg', quality=90)
        sys.exit()
    a, b, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    enc = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                            '-c:v', 'libx264', '-preset', 'medium', '-crf', '14', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    for i in range(a, b): enc.stdin.write(render(i).tobytes())
    enc.stdin.close(); enc.wait()
