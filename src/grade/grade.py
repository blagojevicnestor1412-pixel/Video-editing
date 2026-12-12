"""Golden Olive Forest - node-style grading pipeline.

    python3 grade.py SRC OUT_DIR --look C [--frames 10,250,480] [--render]
                     [--config config.json]

Every stage is a function with its own parameter block in config.json; the
order mirrors a Resolve node tree:

  02 nr          temporal (motion compensated) + chroma noise reduction (log)
  03 idt         S-Log3 / S-Gamut3.Cine -> ACEScg linear
  04 exposure    linear gain in stops
  05 balance     CAT02 white balance (scene white -> working white)
  06 primary     ACEScct contrast/pivot, saturation, black/white point
  07 tone        shadow / highlight refinement (ACEScct)
  08 secondary   OkLCh hue-vs-hue / hue-vs-sat / hue-vs-lum, lum-vs-sat,
                 sat-vs-sat
  09 foliage     palette-guided separation of vegetation hues
  10 look        colour wheels (shadow/mid/highlight), neutral deep blacks
  11 local       light-through-trees mask, atmosphere mask, foreground
                 local contrast (guided filter, temporally smoothed masks)
  12 film        density, halation, bloom, vignette (scene-referred)
  13 odt         custom tone scale + gamut compression -> Rec.709 g2.4
  14 finish      luma grain (display referred)

Global stages (03-10, 12 density, 13) are baked into the .cube LUT; NR,
local masks, halation, bloom, vignette and grain are spatial and are not.
"""
import argparse, json, os, sys, subprocess, numpy as np, cv2
import colorsci as cs
from io_utils import read_yuv, probe

F32 = np.float32
HERE = os.path.dirname(os.path.abspath(__file__))


# ------------------------------------------------------------- helpers
def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return (t * t * (3 - 2 * t)).astype(F32)


def periodic_curve(points, h):
    """Smooth periodic interpolation over hue (degrees) of (hue, value)
    control points (Catmull-Rom on a circle)."""
    pts = sorted(points)
    xs = np.array([p[0] for p in pts], F32); ys = np.array([p[1] for p in pts], F32)
    n = len(xs)
    xe = np.concatenate([xs[-2:] - 360, xs, xs[:2] + 360]); ye = np.concatenate([ys[-2:], ys, ys[:2]])
    h = np.asarray(h, F32) % 360
    out = np.zeros_like(h)
    for i in range(1, n + 2):
        x0, x1 = xe[i], xe[i + 1]
        m = (h >= x0) & (h < x1) if x1 <= 360 else ((h >= x0) | (h < x1 - 360))
        if x0 < 0:
            m = (h >= x0 + 360) | (h < x1)
        if not m.any():
            continue
        hh = h[m]
        if x0 < 0 and True:
            hh = np.where(hh >= x0 + 360, hh - 360, hh)
        elif x1 > 360:
            hh = np.where(hh < x1 - 360, hh + 360, hh)
        t = (hh - x0) / (x1 - x0)
        p0, p1, p2, p3 = ye[i - 1], ye[i], ye[i + 1], ye[i + 2]
        out[m] = 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                        + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)
    return out


def guided(I, p, r, eps):
    """He et al. guided filter (grey guide), box radius r."""
    k = (2 * r + 1, 2 * r + 1)
    mI = cv2.blur(I, k); mp = cv2.blur(p, k)
    cIp = cv2.blur(I * p, k) - mI * mp
    vI = cv2.blur(I * I, k) - mI * mI
    a = cIp / (vI + eps); b = mp - a * mI
    return (cv2.blur(a, k) * I + cv2.blur(b, k)).astype(F32)


# ---------------------------------------------------------- 02 noise
class NR:
    """Motion-compensated temporal averaging (DIS optical flow, photometric
    consistency weights, so moving/occluded areas fall back to the current
    frame: no ghosting) + guided chroma NR. Works on the 8-bit log source."""
    def __init__(self, p):
        self.p = p
        self.dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)

    def __call__(self, win, c):
        p = self.p
        Y, U, V = win[c]
        if p['temporal'] > 0 and len(win) > 1:
            g0 = np.clip(Y, 0, 255).astype(np.uint8)
            sY, sU, sV, sw = Y.copy(), U.copy(), V.copy(), np.ones_like(Y)
            H, W = Y.shape
            gx, gy = np.meshgrid(np.arange(W, dtype=F32), np.arange(H, dtype=F32))
            for j, (Yn, Un, Vn) in enumerate(win):
                if j == c:
                    continue
                g1 = np.clip(Yn, 0, 255).astype(np.uint8)
                fl = self.dis.calc(g0, g1, None)
                mx, my = gx + fl[..., 0], gy + fl[..., 1]
                Yw = cv2.remap(Yn, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                d = cv2.GaussianBlur(np.abs(Yw - Y), (0, 0), 1.5)
                w = np.exp(-(d / p['sigma']) ** 2).astype(F32) * p['temporal']
                sY += w * Yw
                sU += w * cv2.remap(Un, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                sV += w * cv2.remap(Vn, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                sw += w
            Y, U, V = sY / sw, sU / sw, sV / sw
        if p['chroma'] > 0:
            yn = Y / 255.0
            r = int(p['chroma_radius'])
            U = U * (1 - p['chroma']) + guided(yn, U, r, 2e-3) * p['chroma']
            V = V * (1 - p['chroma']) + guided(yn, V, r, 2e-3) * p['chroma']
        return Y, U, V


# ------------------------------------------------------ 03 .. 10 global
def idt(Y, U, V, p):
    L = cs.ycbcr_to_rgb_legal(Y, U, V)
    lin = cs.slog3_decode(cs.legal_to_cv(L))
    m = cs.M_SG3C_AP1 if p['gamut'] == 'S-Gamut3.Cine' else cs.M_SG3_AP1
    return cs.mat(lin, m)


class Global:
    """All per-pixel (LUT-able) operations, AP1 linear in -> AP1 linear out."""
    def __init__(self, cfg):
        self.c = cfg
        b = cfg['balance']
        self.wb = cs.wb_matrix(b['scene_temp'], b['scene_tint'])

    def __call__(self, x):
        c = self.c
        # 04 exposure
        x = x * F32(2 ** c['exposure']['stops'])
        # 05 balance
        x = cs.mat(x, self.wb)
        # 06 primary (ACEScct)
        p = c['primary']
        y = cs.to_cct(x)
        y = (y - p['pivot']) * p['contrast'] + p['pivot']
        y = y + p['offset']
        x = cs.from_cct(y)
        x = self.sat(x, p['saturation'])
        # 07 tone refinement
        t = c['tone']
        y = cs.to_cct(x)
        lum = cs.to_cct(np.maximum(cs.luminance(x), 1e-6))[..., None]
        sh = smoothstep(cs.CCT_GREY, cs.CCT_GREY - 0.25, lum)
        hi = smoothstep(cs.CCT_GREY + 0.05, cs.CCT_GREY + 0.40, lum)
        y = y + t['shadows'] * sh + t['highlights'] * hi
        x = cs.from_cct(y)
        # 08/09 secondaries + foliage in OkLCh
        x = self.secondary(x)
        # 10 look: colour wheels in ACEScct, luminance zones
        x = self.wheels(x)
        return x

    @staticmethod
    def sat(x, s):
        l = cs.luminance(x)[..., None]
        return (l + (x - l) * s).astype(F32)

    def secondary(self, x):
        s = self.c['secondary']
        lab = cs.ap1_to_oklab(np.maximum(x, 0))
        L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
        C = np.hypot(a, b); h = np.degrees(np.arctan2(b, a)) % 360
        # hue vs hue (foliage separation / palette pull)
        dh = periodic_curve(s['hue_vs_hue'], h)
        # weight hue moves by chroma so near-neutrals (bark) do not swing
        wC = smoothstep(0.004, 0.03, C)
        # lum vs hue for foliage: sunlit leaves -> golden yellow-green,
        # shaded leaves -> deeper forest green (palette separation)
        fol = smoothstep(70, 92, h) * smoothstep(165, 145, h)
        lh = np.interp(np.clip(L, 0, 1.5), [q[0] for q in s['lum_vs_hue']], [q[1] for q in s['lum_vs_hue']]).astype(F32)
        h2 = h + (dh + lh * fol) * wC
        # hue vs sat, lum vs sat, sat vs sat
        hs = periodic_curve(s['hue_vs_sat'], h)
        Lr = np.clip(L, 0, 1.5)
        ls = np.interp(Lr, [q[0] for q in s['lum_vs_sat']], [q[1] for q in s['lum_vs_sat']]).astype(F32)
        C2 = C * (1 + (hs - 1) * wC) * ls
        k = s['sat_vs_sat_knee']
        e = np.maximum(C2 - k, 0)
        C2 = np.where(C2 > k, k + e / (1 + e / s['sat_vs_sat_room']), C2)
        # hue vs lum (scaled by chroma: only coloured areas move)
        hl = periodic_curve(s['hue_vs_lum'], h)
        L2 = L * (1 + (hl - 1) * wC)
        # film density: saturated colours get denser (darker), organic look
        L2 = L2 - s['density'] * C2 * L2
        hr = np.radians(h2)
        lab2 = np.stack([L2, C2 * np.cos(hr), C2 * np.sin(hr)], -1).astype(F32)
        return cs.oklab_to_ap1(lab2)

    def wheels(self, x):
        w = self.c['look']
        y = cs.to_cct(x)
        lum = cs.to_cct(np.maximum(cs.luminance(x), 1e-6))[..., None]
        g = cs.CCT_GREY
        sh = smoothstep(g + 0.02, g - 0.20, lum) * smoothstep(w['black_neutral'], w['black_neutral'] + 0.08, lum)
        hi = smoothstep(g + 0.02, g + 0.30, lum)
        mi = np.clip(1 - sh - hi, 0, 1)
        y = (y + sh * np.array(w['shadows'], F32) + mi * np.array(w['midtones'], F32)
             + hi * np.array(w['highlights'], F32))
        return cs.from_cct(y)


# ------------------------------------------------------------ 11 local
class Local:
    """Spatial masks, all temporally stable:
      light - where natural light already falls (blurred scene luminance,
              EMA over time); gets gentle golden warmth + lift
      far   - atmospheric background from monocular depth (Depth Anything V2,
              clip-normalised, temporally smoothed): softer contrast, less
              saturation, faint warm haze
      near  - foreground (trunks): extra local contrast / texture
    Masks are refined with a guided filter on log luminance so they follow
    trunk edges without halos."""
    def __init__(self, p, depth=None):
        self.p = p; self.state = None
        self.depth = np.load(depth).astype(F32) if depth else None

    def masks(self, x, k):
        p = self.p
        H, W = x.shape[:2]
        l = np.maximum(cs.luminance(x), 1e-5)
        ll = np.log2(l / 0.18).astype(F32)
        small = cv2.resize(ll, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        light = smoothstep(p['light_lo'], p['light_hi'], cv2.GaussianBlur(small, (0, 0), p['light_blur'] / 4))
        if self.depth is not None:
            d = self.depth[min(k, len(self.depth) - 1)]
            far = smoothstep(p['far_hi'], p['far_lo'], d)
            near = smoothstep(p['near_lo'], p['near_hi'], d)
        else:
            far = np.zeros_like(light); near = np.zeros_like(light)
        light = light * (1 - near * p['light_near_cut'])
        m = np.stack([light, far, near], -1)
        if self.state is None:
            self.state = m
        else:
            self.state = self.state + (m - self.state) * p['ema']
        # edge-aware refinement at 1/2 res, guide = log luminance
        h2, w2 = H // 2, W // 2
        gi = cv2.resize((ll + 8) / 16, (w2, h2), interpolation=cv2.INTER_AREA)
        mm = cv2.resize(self.state, (w2, h2), interpolation=cv2.INTER_CUBIC)
        r = int(p['mask_refine_r'])
        mm = np.stack([guided(gi, mm[..., c], r, p['mask_refine_eps']) for c in range(3)], -1)
        up = cv2.resize(mm, (W, H), interpolation=cv2.INTER_LINEAR)
        return np.clip(up, 0, 1).astype(F32)

    def __call__(self, x, k):
        p = self.p
        m = self.masks(x, k)
        light, far, near = m[..., 0:1], m[..., 1:2], m[..., 2:3]
        y = cs.to_cct(x)
        y = y + light * (np.array(p['light_tint'], F32) + p['light_lift'])
        x = cs.from_cct(y)
        l = cs.luminance(x)[..., None]
        x = l + (x - l) * (1 + far * (p['far_sat'] - 1))
        x = x * (1 - far * p['far_haze']) + far * p['far_haze'] * (l * 0.6 + 0.04) * np.array(p['haze_tint'], F32)
        # local contrast on log luminance: guided-filter base / detail split
        # (edge preserving, so no halos round trunks)
        ll = np.log2(np.maximum(cs.luminance(x), 1e-5)).astype(F32)
        r = int(p['clarity_radius'])
        base = guided(ll, ll, r, p['clarity_eps'])
        amt = p['clarity'] + near[..., 0] * p['near_clarity'] - far[..., 0] * p['far_softness']
        ll2 = base + (ll - base) * (1 + amt)
        # large-scale (base) contrast: soften far, deepen near
        bmean = cv2.GaussianBlur(base, (0, 0), 60)
        ll2 = ll2 + (base - bmean) * (-far[..., 0] * p['far_flatten'] + near[..., 0] * p['near_depth'])
        x = x * np.power(2.0, ll2 - ll)[..., None].astype(F32)
        return x.astype(F32), m


# ------------------------------------------------------------- 12 film
def film_fx(x, p, H, W, vig):
    l = cs.luminance(x)
    if p['halation'] > 0:
        hl = np.maximum(l - p['halation_thr'], 0)[..., None] * np.ones(3, F32)
        hl = np.minimum(hl, 4.0)
        h1 = cv2.GaussianBlur(hl, (0, 0), p['halation_radius'])
        x = x + h1 * np.array(p['halation_tint'], F32) * p['halation']
    if p['bloom'] > 0:
        bl = np.maximum(x - p['bloom_thr'], 0)
        small = cv2.resize(bl, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        small = cv2.GaussianBlur(small, (0, 0), p['bloom_radius'] / 4)
        x = x + cv2.resize(small, (W, H), interpolation=cv2.INTER_CUBIC) * p['bloom']
    if p['vignette'] > 0:
        x = x * vig[..., None]
    return x.astype(F32)


def make_vignette(H, W, amt, power=2.4):
    yy, xx = np.mgrid[0:H, 0:W].astype(F32)
    r = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / np.sqrt(2)
    return (np.power(2.0, -amt * np.power(r, power) * 2.0)).astype(F32)


# ------------------------------------------------------------ 14 finish
def grain(disp, k, p, rng):
    if p['grain'] <= 0:
        return disp
    H, W = disp.shape[:2]
    n = rng.standard_normal((H, W)).astype(F32)
    n = cv2.GaussianBlur(n, (0, 0), p['grain_size'])
    n /= n.std() + 1e-6
    l = disp @ np.array([0.2126, 0.7152, 0.0722], F32)
    amp = p['grain'] * (0.35 + 2.4 * l * (1 - l))          # strongest in mid-tones
    return (disp + (n * amp)[..., None]).astype(F32)


# ------------------------------------------------------------- driver
def load_cfg(path, look):
    cfg = json.load(open(path))
    base = cfg['base']
    def merge(a, b):
        for k, v in b.items():
            if isinstance(v, dict):
                merge(a[k], v)
            else:
                a[k] = v
    if look:
        merge(base, cfg['looks'][look])
    return base


def grade_frame(x_ap1, k, cfg, G, Lc, vig, rng, H, W, stages=None):
    x = G(x_ap1)
    m = None
    if cfg['local']['enabled']:
        x, m = Lc(x, k)
    x = film_fx(x, cfg['film'], H, W, vig)
    d = cs.drt(x, cfg['odt'])
    d = grain(d, k, cfg['finish'], rng)
    return np.clip(d, 0, 1), m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('out')
    ap.add_argument('--config', default=os.path.join(HERE, 'config.json'))
    ap.add_argument('--look', default='C')
    ap.add_argument('--frames', default=None)
    ap.add_argument('--render', action='store_true')
    ap.add_argument('--start', type=int, default=0); ap.add_argument('--end', type=int, default=10 ** 9)
    ap.add_argument('--tag', default='')
    ap.add_argument('--depth', default=None, help='depth.npy from depth.py')
    args = ap.parse_args()
    cfg = load_cfg(args.config, args.look)
    os.makedirs(args.out, exist_ok=True)
    W, H, (fn, fd) = probe(args.src)
    G = Global(cfg); Lc = Local(cfg['local'], args.depth); nr = NR(cfg['nr'])
    vig = make_vignette(H, W, cfg['film']['vignette'])
    rng = np.random.default_rng(cfg['finish']['seed'])
    want = None
    if args.frames:
        want = sorted(int(v) for v in args.frames.split(','))
    rad = int(cfg['nr']['radius'])
    enc = None
    if args.render:
        tag = args.tag or args.look
        enc = subprocess.Popen(
            ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'yuv420p10le', '-s', f'{W}x{H}',
             '-r', f'{fn}/{fd}', '-i', '-', '-i', args.src, '-map', '0:v', '-map', '1:a?', '-c:a', 'copy',
             '-c:v', 'libx265', '-preset', 'slow', '-crf', '10', '-pix_fmt', 'yuv420p10le', '-tag:v', 'hvc1',
             '-x265-params', 'log-level=error:colorprim=bt709:transfer=bt709:colormatrix=bt709:range=limited',
             '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-color_range', 'tv',
             '-movflags', '+faststart', os.path.join(args.out, f'graded_{tag}_master_hevc10.mp4'),
             '-map', '0:v', '-map', '1:a?', '-c:a', 'copy',
             '-c:v', 'libx264', '-preset', 'slow', '-crf', '12', '-pix_fmt', 'yuv420p', '-profile:v', 'high',
             '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-color_range', 'tv',
             '-movflags', '+faststart', os.path.join(args.out, f'graded_{tag}_h264.mp4')],
            stdin=subprocess.PIPE)
    # sliding window over the decoded source for temporal NR
    from collections import deque
    buf = deque(); idx = deque()
    last = max(want) if want else None
    def process(c_i):
        k = idx[c_i]
        Y, U, V = nr(list(buf), c_i)
        x = idt(Y, U, V, cfg['idt'])
        d, m = grade_frame(x, k, cfg, G, Lc, vig, rng, H, W)
        return k, d, m
    def emit(k, d, m):
        if want is not None and k in want:
            cv2.imwrite(os.path.join(args.out, f'{args.look}{args.tag}_{k:04d}.png'),
                        (d[..., ::-1] * 255 + 0.5).astype(np.uint8))
            if m is not None:
                cv2.imwrite(os.path.join(args.out, f'mask{args.tag}_{k:04d}.png'),
                            (np.clip(m[..., ::-1], 0, 1) * 255).astype(np.uint8))
        if enc:
            Yf, Cb, Cr = cs.display_to_ycbcr(d)
            Cb = cv2.resize(Cb, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
            Cr = cv2.resize(Cr, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
            o = np.concatenate([(Yf * 4).ravel(), (Cb * 4).ravel(), (Cr * 4).ravel()])
            enc.stdin.write(np.clip(np.round(o), 0, 1023).astype('<u2').tobytes())
        if k % 24 == 0:
            print('frame', k, flush=True)
    # for previews only decode the needed neighbourhood; the local-mask EMA
    # gets a short run-in so stills match the render
    need = None
    if want is not None:
        need = set()
        for f in want:
            need.update(range(max(0, f - 12), f + rad + 1))
    done = set()
    for i, Y, U, V in read_yuv(args.src):
        if need is not None and i not in need:
            if i > last + rad:
                break
            continue
        if buf and idx[-1] != i - 1:
            buf.clear(); idx.clear(); Lc.state = None
        buf.append((Y, U, V)); idx.append(i)
        if len(buf) > 2 * rad + 1:
            buf.popleft(); idx.popleft()
        c_i = len(buf) - 1 - rad
        if c_i >= 0 and idx[c_i] not in done:
            k, d, m = process(c_i); done.add(k); emit(k, d, m)
        elif c_i < 0 and len(buf) == rad + 1 and idx[0] == 0:
            pass
    # flush the tail
    while len(buf) > 0:
        for c_i in range(len(buf)):
            k = idx[c_i]
            if k not in done and (need is None or k in need) and (want is None or k <= last):
                d_k = process(c_i); done.add(d_k[0]); emit(*d_k)
        break
    if enc:
        enc.stdin.close(); enc.wait()


if __name__ == '__main__':
    main()
