"""Kosta reel compositor: footage < graphics on the wall (behind Kosta) < captions, 50 fps.

Output 720x1280, or 2160x3840 with --uhd: type and graphics are drawn at the output size, the source frames are
resampled once (reframe and enlargement in the same step).

sheet: python3 render.py WORK --frames 40,55,70 --sheet out.png
range: python3 render.py WORK --uhd --range 0 110 --out p_0000.mp4   (delivery H.264; prints a per-frame alpha log)
WORK holds fr/%05d.png (source frames), mt/%05d.png (mattes), track.npz
"""
import argparse, math, os, subprocess, sys
import cv2
import numpy as np
import skia
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, HERE + "/../tools"]
import graphics as g
import tl
from caption_renderer import CaptionRenderer, load_chunks
from tl import E, FPS, N, WINDOWS, shot
cv2.setNumThreads(1)
SW, SH = 720, 1280                                                           # source frames, mattes and tracks
LH = 960                                                                   # graphics never reach below this line (1080x1920 units)
def setres(r): global W, H, K; W, H, K = int(SW * r), int(SH * r), r * SW / 1080
setres(1)
S = np.diag([1.5, 1.5, 1.0]); Si = np.linalg.inv(S)
rgb = lambda h: tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
CAP_STYLE = dict(red=rgb(g.BLUE), glow_white=((.04, .30), (.15, .28)), glow_red=((.04, .42), (.16, .52)), shadow=(.085, .035, .55, rgb("#0E2740")))

# a cut that jumps in framing starts on a matched reframe and settles to the original picture: shot -> (zoom, x, y the head moves at the cut, seconds)
SOFT = {"s2": (1.17, -88, -100, 1.20), "s3": (1.07, -14, -42, .80), "s6": (1.045, -20, -6, 1.60), "s7": (1.10, -24, -92, 1.00)}
START = {n: a for n, a, _ in tl.SHOTS}
def cam(name, t):
    if name not in SOFT: return np.eye(3)
    z, dx, dy, d = SOFT[name]; u = g.u01(t, START[name] / FPS, d); v = 1 - (1 - (1 - u) ** 2 * (1 + 2 * u)); q = 1 + (z - 1) * v; cx, cy = 540, 760     # smooth settle, no kick at the cut
    m = np.array([[q, 0, cx - q * cx + dx * v], [0, q, cy - q * cy + dy * v], [0, 0, 1.0]]); m[0, 2] = min(0, max(m[0, 2], 1080 * (1 - q))); m[1, 2] = min(0, max(m[1, 2], 1920 * (1 - q))); return m


class Scene:
    def __init__(s, work):
        s.w = work; s.tr = dict(np.load(work + "/track.npz")); _, ch = load_chunks(HERE + "/captions.json"); s.caps = CaptionRenderer(ch, W, H, FPS, CAP_STYLE)
    def img(s, f): return cv2.imread(f"{s.w}/fr/{f:05d}.png")
    def warp(s, im, M, border=cv2.BORDER_REPLICATE):
        A = (np.diag([K, K, 1.0]) @ M @ S)[:2]
        if im.shape[1] == W and np.allclose(A, np.eye(3)[:2], atol=1e-5): return im
        if W > SW: A[:, 2] += (W / SW - 1) / 2 * np.array([A[0, 0], A[1, 1]]) / (W / SW)               # pixel centres, not corners
        return cv2.warpAffine(im, A.astype(np.float64), (W, H), flags=cv2.INTER_LANCZOS4 if im.ndim == 3 else cv2.INTER_LINEAR if W == SW else cv2.INTER_CUBIC, borderMode=border)
    def track(s, key, f): T = s.tr[key]; return S @ T[min(max(f - int(s.tr[key + "_a"]), 0), len(T) - 1)] @ Si
    def occ_ceiling(s, im):
        """grapple shot: head, foot and leg are skin or black against the blue ceiling"""
        f = cv2.GaussianBlur(im, (0, 0), 1.1).astype(np.float32); B, G, R = f[..., 0], f[..., 1], f[..., 2]; L = .114 * B + .587 * G + .299 * R; far = cv2.GaussianBlur(cv2.resize(cv2.medianBlur(cv2.resize(im, (180, 320), interpolation=cv2.INTER_AREA), 41), (SW, SH)), (0, 0), 8).astype(np.float32)
        sk = np.clip((R - B + 26) / 16, 0, 1) * np.clip((R - 60) / 20, 0, 1) * (np.arange(SH)[:, None] > 150); dk = np.clip((54 - L) / 14, 0, 1) * np.clip((44 - (B - R)) / 12, 0, 1); a = np.maximum(sk, dk)
        n, lab, st, _ = cv2.connectedComponentsWithStats((a > .5).astype(np.uint8), connectivity=8); keep = np.zeros(n, bool); keep[1:] = (st[1:, 4] > 500) & (st[1:, 1] + st[1:, 3] > 420); m = cv2.dilate(keep[lab].astype(np.uint8), np.ones((9, 9), np.uint8)); return cv2.GaussianBlur((a * m * 255).astype(np.uint8), (0, 0), .7)
    def occ_mat(s, im):
        f = cv2.GaussianBlur(im, (0, 0), 1.3).astype(np.float32); d = np.minimum(f[..., 0] - f[..., 2] - 34, (f[..., 1] - f[..., 2] - 10) * 1.6); a = np.clip(.5 - d / 16, 0, 1).astype(np.float32); return (cv2.GaussianBlur(cv2.morphologyEx(a, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)), (0, 0), .8) * 255).astype(np.uint8)
    def mask(s, f, name, im):
        if name == "b1": return s.occ_ceiling(im)
        if name == "b3": return s.occ_mat(im)
        return cv2.imread(f"{s.w}/mt/{f:05d}.png", 0)
    def layer(s, draw, ts):
        def one(q):
            a = np.zeros((int(LH * K), W, 4), np.uint8)
            with skia.Surface(a, colorType=skia.kBGRA_8888_ColorType, alphaType=skia.kPremul_AlphaType) as c: c.scale(K, K); draw(c, q)
            return a
        a, z = one(ts[0]), one(ts[-1])
        if np.array_equal(a, z): return a                                    # nothing moves inside the shutter
        acc = a.astype(np.uint16) + z
        for q in ts[1:-1]: acc += one(q)
        return ((acc + len(ts) // 2) // len(ts)).astype(np.uint8)
    def gfx(s, f, im, mat_test=False):
        """premultiplied BGRA, person already cut out; None when nothing is on screen"""
        t, name = f / FPS, shot(f); con = lambda c, M: c.concat(g.mat(M)); draw = None
        if name in ("s1", "s2", "s3") and E["next_in"] <= t <= E["end1"]: draw = g.sign_next                              # held still on screen, so both cuts pass under a steady sign
        elif name == "b1" and t >= E["kosta"]: A = s.track("b1", f) @ g.QK; draw = lambda c, q: (con(c, A), g.name(c, q))
        elif name == "b2": A = s.track("b2", f) @ g.QW; draw = lambda c, q: (con(c, A), g.trainer(c, q))
        elif name == "b3" and mat_test: A = s.track("b3", f) @ g.QF; draw = lambda c, q: (con(c, A), g.mat_print(c, q))
        elif name == "s5" and t >= E["ruler"] - .01: draw = g.ruler
        elif name == "s6" and t >= E["cats"]: draw = lambda c, q: (con(c, cam(name, q)), g.cats(c, q))
        elif name == "s7": A = s.track("s7", min(f, 1296)); draw = lambda c, q: (con(c, cam(name, q) @ A), g.closing(c, q))
        if draw is None: return None
        a, z = next((a, z) for n, a, z in tl.SHOTS if n == name); lo, hi = (0, N) if name in ("s1", "s2", "s3") else (a, z - 1); ts = [min(max(t + ((i + .5) / 5 - .5) / FPS * .6, lo / FPS), hi / FPS) for i in range(5)]
        G = s.layer(draw, ts)
        if not G[..., 3].any(): return None
        assert not G[-1, :, 3].any(), f"graphic reaches past the layer at frame {f}"; m = s.warp(s.mask(f, name, im), cam(name, t))[:len(G)]; G = ((G.astype(np.uint16) * (255 - m[..., None].astype(np.uint16)) + 127) // 255).astype(np.uint8)
        return G if G[..., 3].any() else None
    def compose(s, f, mat_test=False):
        im = s.img(f); P = s.warp(im, cam(shot(f), f / FPS)); G = s.gfx(f, im, mat_test); C = s.caps.render_region(f); out = P
        if G is not None: n = len(G); out = P.copy(); out[:n] = np.minimum(G[..., :3].astype(np.uint16) + (P[:n].astype(np.uint16) * (255 - G[..., 3:4].astype(np.uint16)) + 127) // 255, 255)
        if C is not None: out = out.copy(); y0, y1 = s.caps.region; o = out[y0:y1].astype(np.float32); out[y0:y1] = np.clip(o * (1 - C[..., 3:4]) + C[..., 2::-1] * 255 + .5, 0, 255)
        return out, 0 if G is None else int(G[..., 3].max()), 0 if C is None else int(round(float(C[..., 3].max()) * 255))


def _cell(a):
    w, f, tw, mt = a; global _S
    if "_S" not in globals(): _S = Scene(w)
    o, ga, ca = _S.compose(f, mt); o = cv2.resize(o, (tw, tw * 16 // 9), interpolation=cv2.INTER_AREA) if tw != W else o.copy(); z = tw / 324; cv2.putText(o, f"{f} {f / FPS:.2f}", (5, int(16 * z)), 0, .45 * z, (0, 0, 0), 3); cv2.putText(o, f"{f} {f / FPS:.2f}", (5, int(16 * z)), 0, .45 * z, (0, 255, 255), 1); return o
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("work"); ap.add_argument("--frames"); ap.add_argument("--sheet"); ap.add_argument("--cols", type=int, default=7); ap.add_argument("--tw", type=int, default=360); ap.add_argument("--range", nargs=2, type=int); ap.add_argument("--out"); ap.add_argument("--mat", action="store_true"); ap.add_argument("--uhd", action="store_true"); a = ap.parse_args(); setres(3 if a.uhd else 1)
    if a.frames:
        from multiprocessing import Pool
        fr = [n for x in a.frames.split(",") for n in (range(*[int(v) for v in x.split(":")]) if ":" in x else [int(x)])]
        with Pool(4) as p: T = p.map(_cell, [(a.work, f, a.tw, a.mat) for f in fr], chunksize=max(1, len(fr) // 16))
        while len(T) % a.cols: T.append(np.zeros_like(T[0]))
        cv2.imwrite(a.sheet, np.vstack([np.hstack(T[i:i + a.cols]) for i in range(0, len(T), a.cols)])); sys.exit()
    s = Scene(a.work); A, Z = a.range; p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-vf", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709:flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p", "-c:v", "libx264", "-preset", "medium" if a.uhd else "slow", "-crf", "16" if a.uhd else "14", "-profile:v", "high", "-g", "50", "-bf", "2", "-threads", "2",
                                                                  "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv", "-video_track_timescale", "12800", a.out], stdin=subprocess.PIPE)
    for f in range(A, Z): o, ga, ca = s.compose(f); p.stdin.write(o.tobytes()); print("F", f, ga, ca, flush=True)
    p.stdin.close(); sys.exit(p.wait())
