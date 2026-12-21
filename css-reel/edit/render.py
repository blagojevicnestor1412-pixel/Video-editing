"""Compositor. Every output frame is built as three layers that add up to the final picture:
   plate (graded footage + camera + transitions)  <  gfx (alpha)  <  captions (alpha)

output is 1080x1920; --uhd gives 2160x3840, --prev 540x960
preview: python3 render.py WORK --prev --frames 40,55,70 --sheet out.png
range:   python3 render.py WORK --range 0 300 --out DIR [--prev]              [--layers]   (final / plate / gfx .mov chunks)
"""
import argparse, math, os, subprocess, sys
import cv2
import numpy as np
import skia
import mg
from mg import E, u01, oexpo, iexpo, ocubic, icubic, oquint, io, oback, spring, lerp
from timeline import AROLL, FPS, HERE, N, b
sys.path.insert(0, HERE + "/../tools")
from caption_renderer import CaptionRenderer, load_chunks

cv2.setNumThreads(1)
A3 = lambda M: np.vstack([M, [0, 0, 1.0]]) if np.shape(M) == (2, 3) else np.asarray(M, float)


def cammat(cx, cy, ox, oy, z, r=0.0):
    c, s = math.cos(math.radians(r)) * z, math.sin(math.radians(r)) * z
    return np.array([[c, -s, ox - c * cx + s * cy], [s, c, oy - s * cx - c * cy], [0, 0, 1.0]])


# ------------------------------------------------------------------ source mapping
def a_src(f):
    for a, z, o in AROLL:
        if a <= f < z: return min(f + o, 1238)
def pw(t, pts):
    return float(np.interp(t, [p[0] for p in pts], [p[1] for p in pts]))
HOOK = [(.72, 286), (E["slash"], 305), (E["slash"] + .30, 311)]
B1 = [(3.60, 330), (3.80, 341), (E["freeze"], 352), (E["release"], 352), (4.93, 362), (5.12, 385)]
B2 = [(5.12, 205), (5.60, 224), (6.30, 246), (6.77, 262), (7.12, 280), (7.48, 302)]
INS = [(E["insert"], 313), (E["cut2"], 324), (E["rr_in"] + .1, 330)]
def shot(t):
    f = int(round(t * FPS))
    if t < E["slash"] - 1e-6 and f >= 37: return "hook"
    if f < 37: return "open"
    if f < 181: return "sign"
    if t < E["freeze"] - 1e-6: return "b1"
    if t < E["release"] - 1e-6: return "freeze"
    if f < 256: return "b1x"
    if f < 373: return "b2"
    if f < 459: return "kilo"
    if t < E["insert"] - 1e-6: return "gp"
    if t < E["rr_in"] - 1e-6: return "ins"
    if f < 814: return "rr"
    if f < 892: return "ticket"
    if f < 965: return "search"
    if f < 1098: return "final"
    return "end"


HITS = [(E["slash"], 24, 1), (E["five"][0], 13, 2), (E["five"][2], 7, 3), (E["flip"], 13, 4), (E["freeze"], 10, 5), (E["floor1"][0], 9, 6), (E["floor1"][1], 9, 7), (E["floor1"][2], 11, 8),
        (E["floor2"], 17, 9), (E["kilo"], 18, 10), (E["grand"], 19, 11), (E["prix"], 21, 12), (E["cut2"], 16, 13), (E["rr_out"], 9, 14), (E["ticket"], 6, 15), (E["stamp"], 19, 16), (E["date"], 16, 17), (E["hall"], 19, 18), (E["bam"], 46, 19), (E["brutal"], 17, 20)]
JUMP = sorted([h[0] for h in HITS] + [2.0, E["insert"]])
def side(t, q):
    """keep a blur sample q on the same side of any hit or punch-in as the frame time t"""
    for j in JUMP:
        if q < j <= t: q = j
        elif t < j <= q: q = j - 1e-6
    return q
def shake(t):
    x = y = r = 0
    for t0, a, s in HITS:
        k = t - t0
        if 0 <= k < .55:
            e = a * math.exp(-k * 10.5); x += e * math.sin(2 * math.pi * 10.5 * k + s * 1.7); y += e * math.cos(2 * math.pi * 12.5 * k + s * 2.3); r += e * .028 * math.sin(2 * math.pi * 8 * k + s)
    return x, y, r


class Scene:
    def __init__(s, work, prev, k=1.0):
        s.work, s.prev = work, prev; s.k = .5 if prev else k; s.W, s.H = int(1080 * s.k), int(1920 * s.k); s.dir = f"{work}/frames/" + ("prev" if prev else "full")
        s.S, s.Si = np.diag([s.k, s.k, 1.0]), np.diag([1 / s.k, 1 / s.k, 1.0]); s.cache = {}
        tr = np.load(work + "/track.npz"); s.tr = {k: tr[k] for k in tr.files}; lg = np.load(work + "/logo.npy"); s.logo = lambda n: (np.interp(n, lg[:, 0], cv2.GaussianBlur(lg[:, 1:2], (1, 5), 0)[:, 0]), np.interp(n, lg[:, 0], cv2.GaussianBlur(lg[:, 2:3], (1, 5), 0)[:, 0]))
        v, ch = load_chunks(HERE + "/captions_edit.json"); s.caps = CaptionRenderer(ch, s.W, s.H, FPS, style={"red": (0xA1 / 255, 0xB7 / 255, 0x88 / 255)})
        yy, xx = np.mgrid[0:s.H, 0:s.W].astype(np.float32); d = np.hypot((xx / s.W - .5) * .85, (yy / s.H - .47)) / .62; s.vig = (1 - .20 * np.clip(d - .35, 0, 1) ** 1.6)[..., None].astype(np.float32); s.yy = yy[:, :1] / s.k; s.xx = xx / s.k; s.yfull = yy / s.k; del xx, yy
        r = np.random.default_rng(5); g = r.standard_normal((s.H + 128, s.W + 128)).astype(np.float32); g = cv2.GaussianBlur(g, (0, 0), .55 * s.k) if s.k > 1 else g; s.grain = (g / g.std() * 1.9)[..., None]
        s.shards = s.make_shards(); s.fz = None

    # -------------------------------------------------------------- footage access
    def img(s, n):
        n = int(n)
        if n not in s.cache:
            if len(s.cache) > 5: s.cache.pop(next(iter(s.cache)))
            i = cv2.imread(f"{s.dir}/{n:05d}.jpg"); s.cache[n] = i if i.shape[1] == s.W else cv2.resize(i, (s.W, s.H), interpolation=cv2.INTER_AREA)
        return s.cache[n]
    def big(s, n):
        """HD output still samples the 4K original, so punch-ins stay sharp (light prefilter against aliasing)"""
        if s.k != 1: return s.img(n)
        key = ("big", int(n))
        if key not in s.cache:
            if len(s.cache) > 5: s.cache.pop(next(iter(s.cache)))
            s.cache[key] = cv2.GaussianBlur(cv2.imread(f"{s.dir}/{int(n):05d}.jpg"), (0, 0), .62)
        return s.cache[key]
    def mat(s, n):
        m = cv2.imread(f"{s.work}/matte/{int(n):05d}.png", 0); o = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (43, 43))); g = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))
        o = np.minimum(m, cv2.dilate(o, np.ones((3, 3), np.uint8))); h = cv2.morphologyEx(m, cv2.MORPH_OPEN, g); y = np.clip((np.arange(m.shape[0], dtype=np.float32) - 820) / 60, 0, 1)[:, None]; hand = 1 if n > 1066 else 0
        w = np.maximum(y, hand); m = o * (1 - w) + h * w; m = cv2.GaussianBlur(m.astype(np.float32), (0, 0), .8); m = np.clip((m - 66) * (255 / 180), 0, 255).astype(np.uint8)      # wall slivers off the skull, edge pulled in by a hair
        return cv2.resize(m, (s.W, s.H), interpolation=cv2.INTER_CUBIC if s.k > 1 else cv2.INTER_AREA)
    def frac(s, x):
        """fractional source frame: dense optical flow in-between for the slow motion"""
        n = int(math.floor(x)); u = x - n
        if u < .06: return s.img(n)
        if u > .94: return s.img(n + 1)
        A, B = s.img(n), s.img(n + 1); key = ("flow", n)
        if key not in s.cache:
            q = lambda i: cv2.cvtColor(cv2.resize(i, (360, 640), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY); d = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM); a, c = q(A), q(B)
            s.cache[key] = (d.calc(a, c, None), d.calc(c, a, None))
        f, g = (cv2.resize(cv2.GaussianBlur(v, (0, 0), 1.5), (s.W, s.H), interpolation=cv2.INTER_LINEAR) * (s.W / 360) for v in s.cache[key]); X, Y = s.xx * s.k, s.yfull * s.k
        a = cv2.remap(A, X - f[..., 0] * u, Y - f[..., 1] * u, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); c = cv2.remap(B, X - g[..., 0] * (1 - u), Y - g[..., 1] * (1 - u), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        return cv2.addWeighted(a, 1 - u, c, u, 0)
    def warp(s, im, M, border=cv2.BORDER_REFLECT_101, soft=False):
        r = 1080 / im.shape[1]; return cv2.warpAffine(im, (s.S @ M @ np.diag([r, r, 1.0]))[:2], (s.W, s.H), flags=cv2.INTER_LINEAR if soft else cv2.INTER_CUBIC, borderMode=border)
    def moved(s, im, fn, t, soft=False):
        """warp with camera motion blur when the move is fast"""
        M0, M1 = fn(side(t, t - .5 / FPS)), fn(side(t, t + .5 / FPS)); c = np.array([[0, 0, 1], [1080, 0, 1], [0, 1920, 1], [1080, 1920, 1], [540, 960, 1.0]]).T; d = np.abs((M1 @ c - M0 @ c)[:2]).max()
        if d < 9: return s.warp(im, fn(t), soft=soft)
        n = int(min(max(d / (9 if s.prev else 7), 4), 14 if s.prev else 30)); acc = np.zeros((s.H, s.W, 3), np.float32)
        for i in range(n): acc += s.warp(im, fn(side(t, t + ((i + .5) / n - .5) / FPS * .9)), soft=True)
        return (acc / n + .5).astype(np.uint8)

    # -------------------------------------------------------------- camera (1080x1920 space, source -> output)
    def cam(s, t, name=None):
        name = name or shot(t); sx, sy, sr = shake(t)
        if name == "open":
            z = 1.02 + .30 * oexpo(u01(t, -.03, .34)) + .10 * ocubic(u01(t, .1, .62)) + .5 * icubic(u01(t, .60, .14)); hx = float(np.interp(t * FPS + 14, [14, 17, 20, 24, 28, 34], [330, 400, 445, 553, 600, 603])); p = (hx, 640, min(545, hx * z), 690, z)
        elif name == "sign":
            z = lerp(1.075, 1.115, u01(t, E["slash"], .9)) if t < 2.0 else lerp(1.19, 1.235, u01(t, 2.0, 1.4)) + .06 * math.exp(-max(t - 2.0, 0) * 14); z += .9 * icubic(u01(t, 3.46, .16)); y = 0 if t < 2 else 18
            p = (566, y, 540, 0 if t < 3.46 else -500 * icubic(u01(t, 3.46, .16)), z)
        elif name == "kilo": k = t - E["kilo"]; z = 1.03 + .035 * u01(t, 7.46, 1.3) + .7 * (1 - oexpo(u01(t, 7.44, .26))) + (.075 * math.exp(-k * 5) if k >= 0 else 0); p = (545, 700, 540, 700, z)
        elif name == "gp":
            n = t * FPS + 29; lx, ly = s.logo(n); u = io(u01(t, 9.17, .15)) if t < 9.5 else 1 - io(u01(t, 9.60, .27)); hi = (1.055, 566, 0, 540, 0); z = 1 / lerp(1 / (1.075 + .045 * u01(t, E["grand"], 1.4)), 1 / (2.34 + .14 * u01(t, 9.3, .35)), u); w = (z - 1.075) / (2.34 - 1.075); w = min(max(w, 0), 1)
            p = (lerp(566, lx, w), lerp(0, ly, w), 540, lerp(0, 760, w), z)
        elif name == "rr":
            n = t * FPS + 29; hx = 590; k = mg.rr_token(t)
            if t < E["rr_out"] - .4: z = lerp(1.0, .60, k)
            else: z = lerp(1.05 + .10 * u01(t, E["rr_out"], 1.25), .60, k)
            w = k; p = (hx if w > 0 else 560, 640, lerp(558, 540, w), lerp(640, 318, w), z)
        elif name == "ticket": p = (560, 640, 545, 640, 1.045 + .03 * u01(t, 16.28, 1.5) + .10 * math.exp(-max(t - 16.28, 0) * 16))
        elif name == "search": p = (565, 600, 545, 590, 1.22 + .05 * u01(t, 17.84, 1.4) - .10 * math.exp(-max(t - 17.84, 0) * 16))
        elif name == "final": p = (560, 0, 540, 0, 1.075 + .045 * u01(t, 19.3, 2.2) + .10 * math.exp(-max(t - 19.30, 0) * 16))
        elif name == "end": u = iexpo(u01(t, E["loop"] - .10, .28)); p = (lerp(540, 760, u), lerp(960, 640, u), lerp(540, 430, u), lerp(960, 690, u), 1.035 + .02 * u01(t, 22, 1) + 1.05 * u)
        elif name == "hook": p = (600, 800, 560, 760, 1.16 + .16 * u01(t, .74, .6) + .5 * (1 - oexpo(u01(t, .70, .20))))
        elif name in ("b1", "freeze", "b1x"): p = (560, 800, 540, 800, 1.06 + .7 * (1 - oexpo(u01(t, 3.58, .26))) + (.55 * icubic(u01(t, 4.94, .17)) if t > 4.9 else 0) + .10 * (math.exp(-(t - E["release"]) * 9) if t >= E["release"] else 0))
        elif name == "b2": p = (540, 1000, 540, 1000, 1.05 + .05 * u01(t, 5.12, 2.3) + .55 * (1 - oexpo(u01(t, 5.08, .22))) + .55 * icubic(u01(t, 7.32, .14)))
        elif name == "ins": p = (700, 620, 560, 900, 1.62 + .16 * u01(t, E["insert"], .8) + .3 * math.exp(-max(t - E["insert"], 0) * 18))
        cx, cy, ox, oy, z = p
        return cammat(cx, cy, ox + sx, oy + sy, z, sr)

    # -------------------------------------------------------------- looks
    def look(s, im, dark=1.0, sat=1.0, con=1.0, tint=0.0, band=0.0):
        f = im.astype(np.float32) / 255; l = (f @ np.array([.114, .587, .299], np.float32))[..., None]; f = l + (f - l) * sat
        if con != 1: f = np.clip((f - .42) * con + .42, 0, 1.2)
        if tint: f = f * (1 - tint) + tint * (l * np.array([.62, .92, .80], np.float32) + np.array([.012, .02, .012], np.float32))
        if band: f = f * (1 - band * np.exp(-((s.yy - 1104) / 190) ** 2))[..., None].astype(np.float32)
        return np.clip(f * dark * 255, 0, 255).astype(np.uint8)
    def freeze_parts(s):
        if s.fz is None:
            p = f"{s.work}/freeze_{'p' if s.prev else 'f'}.npy"; m = cv2.imread(s.work + "/freeze.png", 0); s.fzm = cv2.resize(m, (s.W, s.H), interpolation=cv2.INTER_CUBIC if s.k > 1 else cv2.INTER_AREA)
            g = cv2.resize(m, (540, 960), interpolation=cv2.INTER_AREA); o = cv2.dilate(g, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))); o = cv2.GaussianBlur(cv2.resize(o, (s.W, s.H), interpolation=cv2.INTER_CUBIC), (0, 0), 1.2 * s.k); s.fzo = np.clip((o.astype(np.float32) - 96) * 4, 0, 255).astype(np.uint8)
            i = s.img(352); im = cv2.resize(cv2.GaussianBlur(cv2.resize(i, (540, 960), interpolation=cv2.INTER_AREA), (0, 0), 7), (s.W, s.H), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255; l = im @ np.array([.114, .587, .299], np.float32)
            y = np.clip(s.yfull / 1920, 0, 1); l = np.clip(l * .62 * (1.05 - .35 * y), 0, 1)[..., None]; s.fz = np.clip((l * np.array([.56, .72, .64], np.float32) + np.array([.035, .052, .042], np.float32)) * 255, 0, 255).astype(np.uint8)
        return s.fz, s.fzm, s.fzo
    def fz_cam(s, t, layer):
        q = t - E["freeze"]; sx, sy, sr = shake(t); u = oexpo(u01(q, 0, .34)); d = {"bg": 60, "fg": 268}[layer] * u; z = 1.06 + {"bg": .03, "fg": -.045}[layer] * u + {"bg": .02, "fg": .035}[layer] * q; ex = icubic(u01(t, E["release"] - .10, .10)); return cammat(560, 800, 540 + sx, 800 + sy + d * (1 - ex), z, sr)

    # -------------------------------------------------------------- plate
    def plate(s, t):
        f = int(round(t * FPS)); name = shot(t); fn = lambda q: s.cam(q, name)
        if name == "hook": im = s.look(s.moved(s.frac(pw(t, HOOK)), fn, t), .94, .55, 1.28, .38, .25)
        elif name in ("b1", "b1x"): im = s.look(s.moved(s.frac(pw(t, B1)), fn, t), .97, 1.02, 1.08, 0, .34)
        elif name == "b2": im = s.look(s.moved(s.frac(pw(t, B2)), fn, t), .97, 1.02, 1.08, 0, .34)
        elif name == "ins": im = s.look(s.moved(s.frac(pw(t, INS)), fn, t), .50, .25, 1.25, .75, .2)
        elif name == "freeze":
            bg, m, o = s.freeze_parts(); im = s.warp(bg, s.fz_cam(t, "bg"), soft=True).astype(np.float32); M = s.fz_cam(t, "fg"); u = u01(t, E["freeze"], .06)
            src = s.look(s.img(352), 1.05, 1.05, 1.10); O = s.warp(o, M, cv2.BORDER_REPLICATE)[..., None].astype(np.float32) / 255 * u; im = im * (1 - O) + np.array([0x88, 0xB7, 0xA1], np.float32) * O; A = s.warp(m, M, cv2.BORDER_REPLICATE)[..., None].astype(np.float32) / 255; im = im * (1 - A) + s.warp(src, M).astype(np.float32) * A; im = np.clip(im, 0, 255).astype(np.uint8)
        else:
            n = a_src(f); im = s.moved(s.big(n), fn, t)
            if name == "rr" and t > E["rr_out"] - .05:                    # spotlight: the gym falls away, he stays lit
                u = .62 * io(u01(t, E["rr_out"] + .02, .5)) * (1 - u01(t, 16.16, .12))
                if u > 0: A = s.warp(s.mat(min(n, 841)), fn(t), cv2.BORDER_REPLICATE)[..., None].astype(np.float32) / 255; A = np.minimum(A + 0, 1); w = 1 - u * (1 - A); g = im.astype(np.float32); l = (g @ np.array([.114, .587, .299], np.float32))[..., None]; g = g * A + (g * .55 + l * np.array([.42, .47, .43], np.float32)) * (1 - A) * u + g * (1 - A) * (1 - u); im = np.clip(g * w, 0, 255).astype(np.uint8)
        if name == "gp" and 9.30 < t < 9.70:
            lx, ly = s.logo(t * FPS + 29); q = fn(t) @ np.array([lx, ly, 1]); z = fn(t)[0, 0]; X = lerp(-330, 330, u01(t, 9.33, .30)) * z; g = np.exp(-(((s.xx - q[0]) + .45 * (s.yfull - q[1]) - X) / (34 * z)) ** 2) * (np.abs(s.yfull - q[1]) < 110 * z); f_ = im.astype(np.float32); l = np.clip((f_.max(2) - 60) / 120, 0, 1); im = np.clip(f_ + (g * l * 150)[..., None], 0, 255).astype(np.uint8)
        d, cx, cy, hw = 0, 540, 1350, 330                                 # the shirt print sinks into the black shirt while an interface sits on it
        if name == "kilo": d = u01(t, E["ruler_in"], .2) * (1 - u01(t, E["ruler_out"] + .06, .09)); cx = 550
        elif name == "ticket": d = u01(t, 16.34, .16); cx, hw = 430, 380
        elif name == "search": d = 1; cx, cy, hw = 480, 1390, 350
        elif name == "final" and t < 19.5: d = 1 - u01(t, 19.32, .14); cx, cy, hw = 500, 1370, 340
        if d > 0:
            X = np.clip((np.abs(s.xx - cx) - hw + 60) / 150, 0, 1); Y = np.clip((np.abs(s.yfull - cy) - 130) / 130, 0, 1); m = (1 - X * X * (3 - 2 * X)) * (1 - Y * Y * (3 - 2 * Y)) * .93 * d; im = np.clip(im.astype(np.float32) * (1 - m[..., None]) + np.array([14, 12, 12], np.float32) * m[..., None], 0, 255).astype(np.uint8)
        k = t - E["slash"]
        if -1e-6 <= k < .32: im = s.slice(im, t, k)
        k = t - E["bam"]
        if -1e-6 <= k < .95: im = s.shatter(im, t, k)
        ab = max((7 * math.exp(-(t - q) * 9) for q in (E["slash"], E["bam"], E["floor2"], E["prix"], E["freeze"]) if 0 <= t - q < .22), default=0) * s.k
        if ab > .7: h = np.float32([[1 + ab / s.W * 1.6, 0, -ab * .8], [0, 1 + ab / s.W * 1.6, -ab * 1.4]]); g = np.float32([[1 - ab / s.W * 1.2, 0, ab * .6], [0, 1 - ab / s.W * 1.2, ab]]); im = np.dstack([cv2.warpAffine(im[..., 0], g, (s.W, s.H), borderMode=cv2.BORDER_REPLICATE), im[..., 1], cv2.warpAffine(im[..., 2], h, (s.W, s.H), borderMode=cv2.BORDER_REPLICATE)])
        im = im.astype(np.float32) * s.vig
        fl = sum(a * math.exp(-(t - q) * d) for q, a, d in ((E["slash"], .55, 26), (E["freeze"], .85, 22), (E["release"], .30, 24), (E["grand"], .16, 26), (E["prix"], .20, 26), (E["stamp"], .18, 26), (E["bam"], .95, 13), (E["insert"], .35, 30), (E["kilo"], .18, 26)) if -1e-6 <= t - q < .4)
        if fl > .01: im = im + (np.array([236, 250, 244], np.float32) - im) * min(fl, 1)
        oy, ox = (f * 53) % 127, (f * 89) % 127; l = im[..., 1:2]; im += s.grain[oy:oy + s.H, ox:ox + s.W] * (.55 + .45 * (1 - np.abs(l / 127.5 - 1)))
        return np.clip(im + .5, 0, 255).astype(np.uint8)

    def slice(s, under, t, k):
        """'klanje': the frame itself is cut along a blade line and the halves slide off"""
        top = s.look(s.moved(s.frac(pw(t, HOOK)), lambda q: s.cam(q, "hook"), t), .94, .55, 1.28, .38, .25); out = cv2.cvtColor(under, cv2.COLOR_BGR2BGRA); src = skia.Image.fromarray(cv2.cvtColor(top, cv2.COLOR_BGR2BGRA).copy(), colorType=skia.kBGRA_8888_ColorType, copy=True)
        with skia.Surface(out, colorType=skia.kBGRA_8888_ColorType, alphaType=skia.kPremul_AlphaType) as c:
            for sg in (-1, 1):
                P, d, r = s.half(k, sg); c.save(); c.scale(s.k, s.k); c.translate(*d); c.translate(540, 960); c.rotate(r); z = 1 + .09 * oexpo(u01(k, 0, .1)); c.scale(z, z); c.translate(-540, -960); c.drawPath(P, mg.fill("#000000", .75, 26)); c.clipPath(P, skia.ClipOp.kIntersect, True); c.scale(1 / s.k, 1 / s.k); c.drawImage(src, 0, 0); c.restore()
                c.save(); c.scale(s.k, s.k); c.translate(*d); c.translate(540, 960); c.rotate(r); c.translate(-540, -960); c.drawLine(*s.CA, *s.CB, mg.line("#F4FBEA", 4 * (1 - u01(k, .05, .25)) + 2, .95)); c.restore()
        return cv2.cvtColor(out, cv2.COLOR_BGRA2BGR)
    CA, CB = (-300, 1290), (1380, 470)
    def half(s, k, sg):
        A, B = np.array(s.CA, float), np.array(s.CB, float); D = (B - A) / np.hypot(*(B - A)); n = np.array([-D[1], D[0]]) * sg; e = .012 * u01(k, 0, .06) + 1.0 * icubic(u01(k, .03, .27)); d = n * 1250 * e + D * sg * (26 * oexpo(u01(k, 0, .07)) + 420 * icubic(u01(k, .03, .27)))
        P = skia.Path(); P.moveTo(*A); P.lineTo(*B); P.lineTo(*(B + n * 2600)); P.lineTo(*(A + n * 2600)); P.close(); return P, d, sg * 7 * icubic(u01(k, .03, .27))

    def make_shards(s):
        """spider-web fracture: jittered rays crossed by broken rings, long radial splinters"""
        r = np.random.default_rng(8); I = np.array([560, 800.0]); s.imp = I; n = 17; ang = np.sort(np.linspace(0, 2 * math.pi, n, endpoint=False) + r.uniform(-.13, .13, n)); R = [0, 62, 150, 285, 480, 760, 1160, 2300]
        V = np.array([[I + R[j] * (r.uniform(.80, 1.22) if 0 < j < len(R) - 1 else 1) * np.array([math.cos(a + r.uniform(-.05, .05) * (j > 1)), math.sin(a + r.uniform(-.05, .05) * (j > 1))]) for a in ang] for j in range(len(R))]); out = []
        for i in range(n):
            k = (i + 1) % n; j = 0
            while j < len(R) - 1:
                m = min(j + (2 if j > 0 and r.random() < .30 else 1), len(R) - 1); A, B, C, D = V[j][i], V[m][i], V[m][k], V[j][k]
                for q in ([[A, B, C]] if j == 0 else [[A, B, C], [A, C, D]] if r.random() < .38 else [[A, B, D], [B, C, D]] if r.random() < .25 else [[A, B, C, D]]):
                    q = np.array(q); c = q.mean(0); d = c - I
                    if q[:, 0].max() < -40 or q[:, 0].min() > 1120 or q[:, 1].max() < -40 or q[:, 1].min() > 1960: continue
                    c = np.clip(c, [40, 60], [1040, 1860]); out.append((q, c, np.hypot(*d), d / (np.hypot(*d) + 1), r.uniform(-1, 1, 4)))
                j = m
        return sorted(out, key=lambda o: -o[2])
    def shatter(s, under, t, k):
        """'Bam': his palm hits the lens, the glass cracks, then the picture falls out in splinters"""
        n = 1150 if k > .03 else 1149; src = s.warp(s.big(n), s.cam(E["bam"], "final")); src = skia.Image.fromarray(cv2.cvtColor(src, cv2.COLOR_BGR2BGRA).copy(), colorType=skia.kBGRA_8888_ColorType, copy=True); out = cv2.cvtColor(under, cv2.COLOR_BGR2BGRA); hold = .12
        with skia.Surface(out, colorType=skia.kBGRA_8888_ColorType, alphaType=skia.kPremul_AlphaType) as c:
            c.scale(s.k, s.k); sm = skia.SamplingOptions(skia.FilterMode.kLinear)
            for q, ce, dist, d, r in s.shards:
                j = max(0, k - hold - min(dist, 1000) * .00009 - .03 * abs(r[3])); cr = u01(k * 16000 - dist, 0, 200); a = 1 - u01(j, .34, .18)
                if a <= 0: continue
                P = skia.Path(); [P.lineTo(*x) if i else P.moveTo(*x) for i, x in enumerate(q)]; P.close(); vx, vy = d * (420 + 500 * (r[0] + 1)); X = ce[0] + vx * j; Y = ce[1] + vy * j * .6 + 2900 * j * j; Z = -800 * j * (1 + r[1])
                M = mg.plane(mg.rot(r[0] * 330 * j, r[1] * 330 * j, r[2] * 150 * j), 0, X, Y, max(Z, -900)); c.save(); c.concat(mg.mat(M)); c.translate(-ce[0], -ce[1]); lift = min(j * 6, 1)
                if j > 0: c.save(); c.translate(10, 26); c.drawPath(P, mg.fill("#000000", .45 * a, 18)); c.restore()
                c.save(); c.clipPath(P, skia.ClipOp.kIntersect, True); of = 7 * cr; c.save(); c.translate(r[0] * of, r[1] * of); c.scale(1 / s.k, 1 / s.k); c.drawImage(src, 0, 0, sm, skia.Paint(Alphaf=a)); c.restore()
                if cr > 0:
                    c.drawPath(P, mg.fill("#FFFFFF" if r[2] > 0 else "#0A120C", (.03 + .13 * abs(r[2]) + .22 * lift * max(r[2], 0)) * a * cr)); c.drawPath(P, mg.line("#EAF6EE", 2.2 + 2.4 * lift, .80 * a * cr)); c.drawPath(P, mg.line("#FFFFFF", 9, .16 * a * cr, blur=4))
                c.restore(); c.restore()
            if k < hold + .05:                                               # crushed glass at the point of impact
                rr = np.random.default_rng(2); a = 1 - u01(k, hold, .05)
                for _ in range(70): g = abs(rr.normal(0, 34)); w = rr.uniform(0, 6.283); c.drawCircle(s.imp[0] + g * math.cos(w), s.imp[1] + g * math.sin(w), rr.uniform(1, 4.5), mg.fill("#FFFFFF", rr.uniform(.35, .95) * a))
        return cv2.cvtColor(out, cv2.COLOR_BGRA2BGR)

    # -------------------------------------------------------------- graphics
    FAST = [(1.06, 1.95), (2.32, 2.85), (4.02, 4.25), (4.60, 4.78), (5.15, 5.95), (6.55, 6.95), (7.54, 7.8), (8.6, 9.2), (9.28, 9.7), (9.74, 10.5), (11.34, 11.5), (11.68, 12.16), (12.14, 12.95), (13.86, 14.95), (14.68, 15.05), (16.15, 16.7), (17.08, 17.9), (17.94, 18.2), (18.58, 18.9), (19.26, 20.1), (20.84, 21.6), (22.34, 22.9), (23.12, 23.42)]
    def layer(s, draw, ts):
        acc = None
        for q in ts:
            a = np.zeros((s.H, s.W, 4), np.uint8)
            with skia.Surface(a, colorType=skia.kBGRA_8888_ColorType, alphaType=skia.kPremul_AlphaType) as c: c.scale(s.k, s.k); draw(c, q)
            if len(ts) == 1: return a
            acc = a.astype(np.uint16) if acc is None else acc + a
        return ((acc + len(ts) // 2) // len(ts)).astype(np.uint8)
    def wallm(s, key, n):
        T = s.tr[key]; return A3(T[min(max(int(n) - int(s.tr[key + "_a"]), 0), len(T) - 1)])
    def gfx(s, t):
        f = int(round(t * FPS)); name = shot(t); fast = any(a <= t <= z for a, z in s.FAST); ns = (3 if s.prev else 8) if fast else 1; ts = [side(t, t + ((i + .5) / ns - .5) / FPS * .8) for i in range(ns)] if ns > 1 else [t]; back = front = mask = None; fn = lambda q: s.cam(q, name); T = lambda c, M: c.concat(mg.mat(M))
        if name == "sign":
            n = a_src(f); W = s.wallm("w1", n)
            def back(c, q):
                k = t - E["slash"]
                if k < .32:
                    P = skia.Path(); P.addRect(skia.Rect.MakeLTRB(-10, -10, 1090, 1930))
                    for sg in (-1, 1): H, d, r = s.half(k, sg); m = skia.Matrix(); m.setRotate(r, 540, 960); m.postTranslate(*d); H.transform(m); P = skia.Op(P, H, skia.PathOp.kDifference_PathOp)
                    c.clipPath(P, skia.ClipOp.kIntersect, True)
                T(c, fn(q) @ W); mg.sign_money(c, q)
            mask = n
            front = lambda c, q: mg.cut_line(c, (0, 1143), (1080, 616), q - E["slash"], 9) if q < 1.35 else None
        elif name == "hook" and t > E["slash"] - .06: front = lambda c, q: mg.cut_line(c, (0, 1143), (1080, 616), q - E["slash"], 9)
        elif name == "freeze":
            def back(c, q): sx, sy, _ = shake(q); c.translate(sx * .5, sy * .5); mg.intro_text(c, q)
            mask = "freeze"
        elif name == "b2":
            x = pw(t, B2); i = int(x) - 204; F = s.tr["floor"]; H = F[i] * (1 - (x - int(x))) + F[min(i + 1, len(F) - 1)] * (x - int(x))
            def back(c, q): T(c, fn(q) @ H @ mg.QUAD); mg.floor_team(c, q); mg.floor_pro(c, q)
            mask = "floor"
        elif name == "kilo" or (name == "gp" and t < 9.25):
            def front(c, q):
                a = u01(q, E["ruler_in"], .25) * (1 - u01(q, E["ruler_out"], .15)); p = skia.Paint(); p.setShader(mg.grad((0, 1180), (0, 1920), [(0, "#070A07", 0), (.35, "#070A07", .62 * a), (1, "#070A07", .85 * a)])); c.drawRect(skia.Rect.MakeLTRB(0, 1180, 1080, 1920), p); sx, sy, _ = shake(q); c.translate(sx * .4, sy * .4); mg.ruler(c, q)
        if name == "gp" and t >= 9.25:
            n = a_src(f); W = s.wallm("w2", n); mask = n; lx, ly = s.logo(n)
            if t > E["grand"] - .12:
                def back(c, q): T(c, fn(q) @ W); mg.sign_gp(c, q, 0)
            def front(c, q):
                T(c, fn(q)); mg.logo_focus(c, q, lx - 168, ly - 88, lx + 168, ly + 88)
        elif name == "ins":
            def front(c, q): sx, sy, _ = shake(q); c.translate(sx * .5, sy * .5); mg.points_cut(c, q)
        elif name == "rr" and t < E["rr_out"] + .06:
            def front(c, q):
                k = mg.rr_token(q)
                if k > 0:
                    r = lerp(1180, mg.RH, k) if k < 1 else mg.RH; cx, cy = lerp(540, mg.NODES[0][0], k), lerp(960, mg.NODES[0][1], k); c.save(); h = skia.Path(); h.addCircle(cx, cy, r); c.clipPath(h, skia.ClipOp.kDifference, True); mg.rr_bg(c, q)
                    if q > E["rr"] - .06: mg.rr_graph(c, q)
                    c.restore(); c.drawCircle(cx, cy, r + 3, mg.line(mg.SAGE, 11)); c.drawCircle(cx, cy, r - 7, mg.line("#0E130E", 7, .35))
        elif name == "ticket":
            n = a_src(f); mask = n if t > E["stamp"] else None
            if mask is not None:
                def back(c, q): mg.mini_tickets(c, q, False)
            def front(c, q): sx, sy, _ = shake(q); c.translate(sx * .4, sy * .4); mg.ticket(c, q); mg.mini_tickets(c, q, True)
        elif name == "search": front = lambda c, q: mg.search(c, q)
        elif name == "final":
            n = a_src(f); mask = min(n, 1150); W = s.wallm("w5", min(n, 1144))
            def back(c, q): T(c, fn(q) @ W); mg.sign_final(c, q)
            if t < E["search_out"] + .2: front = lambda c, q: mg.search(c, q)
        elif name == "end" and t > E["card"] - .04:
            n = a_src(f); mask = n; W = s.wallm("w6", n); P = np.array([[1, 0, .16 * (W[0, 2])], [0, 1, .10 * W[1, 2]], [0, 0, 1]])
            def back(c, q): T(c, fn(q) @ P); mg.board(c, q)
        G = None
        if back is not None:
            G = s.layer(back, ts)
            if mask is not None:
                ys = np.where(G[..., 3].any(1))[0]
                if len(ys):
                    y0, y1 = ys[0], ys[-1] + 1
                    if mask == "freeze": s.freeze_parts(); A = s.warp(s.fzo, s.fz_cam(t, "fg"), cv2.BORDER_REPLICATE)
                    elif mask == "floor": A = s.floor_occlusion(t, fn); D = s.detail; g = G[y0:y1].astype(np.float32); g[..., :3] *= D[y0:y1, :, None]; G[y0:y1] = np.clip(np.minimum(g, g[..., 3:4]), 0, 255)
                    else: A = s.warp(s.mat(mask), fn(t), cv2.BORDER_REPLICATE)
                    G[y0:y1] = (G[y0:y1].astype(np.uint16) * (255 - A[y0:y1, :, None].astype(np.uint16)) + 127) // 255
        if front is not None:
            Fg = s.layer(front, ts)
            if G is None: G = Fg
            else: a = 255 - Fg[..., 3:4].astype(np.uint16); G = (Fg + ((G.astype(np.uint16) * a + 127) // 255)).astype(np.uint8)
        return G
    def floor_occlusion(s, t, fn):
        """hands, feet and black gear in front of the painted floor; also the mat texture for the paint"""
        im = cv2.resize(s.warp(s.frac(pw(t, B2)), fn(t), soft=True), (1080, 1920), interpolation=cv2.INTER_AREA).astype(np.float32); g = cv2.GaussianBlur(im, (0, 0), 1.5); L = g @ np.array([.114, .587, .299], np.float32); sk = np.clip((g[..., 2] - g[..., 1] - 5) / 9, 0, 1); dk = np.clip((74 - L) / 22, 0, 1); a = np.maximum(sk, dk); a = cv2.morphologyEx(a, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8)); a = cv2.GaussianBlur(cv2.dilate(a, np.ones((5, 5), np.uint8)), (0, 0), 1.6); L0 = im @ np.array([.114, .587, .299], np.float32); d = np.clip(L0 / (cv2.GaussianBlur(L0, (0, 0), 26) + 1), .55, 1.25); s.detail = cv2.resize(np.clip(.80 + .9 * (d - 1), .35, 1.05), (s.W, s.H))
        return cv2.resize((a * 255).astype(np.uint8), (s.W, s.H), interpolation=cv2.INTER_LINEAR)

    def compose(s, f):
        t = f / FPS; P = s.plate(t); G = s.gfx(t); C = s.caps.render_region(f); out = P
        if G is not None:
            ys = np.where(G[..., 3].any(1))[0]
            if len(ys): out = P.copy(); y0, y1 = ys[0], ys[-1] + 1; g = G[y0:y1]; out[y0:y1] = np.minimum(g[..., :3].astype(np.uint16) + (P[y0:y1].astype(np.uint16) * (255 - g[..., 3:4].astype(np.uint16)) + 127) // 255, 255)
        if C is not None:
            out = out.copy() if out is P else out; y0, y1 = s.caps.region; o = out[y0:y1].astype(np.float32); o = o * (1 - C[..., 3:4]) + C[..., 2::-1] * 255; out[y0:y1] = np.clip(o + .5, 0, 255)
        return out, P, G, C


def pipe(path, w, h, kind):
    fmt = {"rgb": "bgr24", "rgba": "bgra", "cap": "rgba64le"}[kind]; base = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", fmt, "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-", "-vf"]; col = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv"]; sc = "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format="
    if kind == "rgb": a = base + [sc + "yuv422p10le", "-c:v", "prores_ks", "-profile:v", "3", "-vendor", "apl0", "-threads", "1"]
    else: a = base + [sc + "yuva444p10le", "-c:v", "prores_ks", "-profile:v", "4444", "-alpha_bits", "16", "-vendor", "apl0", "-qscale:v", "5", "-threads", "1"]
    return subprocess.Popen(a + col + [path], stdin=subprocess.PIPE)
def straight(G):
    a = G[..., 3:4].astype(np.float32); o = G.copy(); o[..., :3] = np.clip(G[..., :3] * 255.0 / np.maximum(a, 1) + .5, 0, 255); return o


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("work"); ap.add_argument("--prev", action="store_true"); ap.add_argument("--uhd", action="store_true"); ap.add_argument("--frames"); ap.add_argument("--sheet"); ap.add_argument("--cols", type=int, default=6); ap.add_argument("--tw", type=int, default=324); ap.add_argument("--range", nargs=2, type=int); ap.add_argument("--out"); ap.add_argument("--layers", action="store_true"); a = ap.parse_args()
    s = Scene(a.work, a.prev, 2.0 if a.uhd else 1.0)
    if a.frames:
        tl = []
        for f in [int(x) for x in a.frames.split(",")]:
            o = s.compose(f)[0]; o = cv2.resize(o, (a.tw, a.tw * 16 // 9), interpolation=cv2.INTER_AREA).copy(); cv2.putText(o, f"{f} {f / FPS:.2f}", (5, 16), 0, .45, (0, 0, 0), 3); cv2.putText(o, f"{f} {f / FPS:.2f}", (5, 16), 0, .45, (0, 255, 255), 1); tl.append(o)
        while len(tl) % a.cols and len(tl) > a.cols: tl.append(np.zeros_like(tl[0]))
        cv2.imwrite(a.sheet, np.vstack([np.hstack(tl[i:i + a.cols]) for i in range(0, len(tl), a.cols)])); sys.exit()
    os.makedirs(a.out, exist_ok=True); A, B = a.range; g = f"{a.out}/%s_{A:05d}.mov"; P = {"final": pipe(g % "final", s.W, s.H, "rgb")}
    if a.layers: P.update(plate=pipe(g % "plate", s.W, s.H, "rgb"), gfx=pipe(g % "gfx", s.W, s.H, "rgba"), caps=pipe(g % "caps", s.W, s.H, "cap"))
    Z = np.zeros((s.H, s.W, 4), np.uint8)
    for f in range(A, B):
        o, pl, G, C = s.compose(f); P["final"].stdin.write(o.tobytes())
        if a.layers:
            P["plate"].stdin.write(pl.tobytes()); P["gfx"].stdin.write((straight(G) if G is not None else Z).tobytes())
            c = np.zeros((s.H, s.W, 4), "<u2")
            if C is not None: y0, y1 = s.caps.region; al = C[..., 3:4]; c[y0:y1, :, :3] = np.clip(C[..., :3] / np.maximum(al, 1e-4), 0, 1) * 65535 + .5; c[y0:y1, :, 3:] = np.clip(al, 0, 1) * 65535 + .5
            P["caps"].stdin.write(c.tobytes())
        if f % 20 == 0: print(f, flush=True)
    for p in P.values(): p.stdin.close(); p.wait()
    print("done", A, B)
