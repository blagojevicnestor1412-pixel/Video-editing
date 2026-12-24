"""Compositor of the comparison cuts A (3D type) and B (ticket). Same plate, mattes, tracks and reframes as render.py.

sheet: python3 render_ab.py a|b WORK --frames 40,190 --sheet out.png [--uhd]
range: python3 render_ab.py a|b WORK --uhd --range 0 110 --out p_0000.mp4
"""
import argparse, os, subprocess, sys
import cv2
import numpy as np
import skia
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, HERE + "/../tools"]
import render as R
import seq
from caption_renderer import CaptionRenderer, load_chunks
from tl import E, FPS, N
BLUE = "#69B6FA"


class Cut(R.Scene):
    def __init__(s, work, k):
        s.w, s.k = work, k; s.tr = dict(np.load(work + "/track.npz")); _, ch = load_chunks(f"{HERE}/captions_{k}.json"); s.caps = CaptionRenderer(ch, R.W, R.H, FPS, dict(R.CAP_STYLE, **seq.STYLE[k])); s.edl = seq.EDL[k]
        s.g = __import__("a3d" if k == "a" else "ticket")
    def clip(s, f): return next(i for i, e in enumerate(s.edl) if e[0] <= f < e[1])
    def src(s, i, f): a, z, d, q, n = s.edl[i]; return d, max(0, q + f - a), n
    def read(s, i, f): d, q, n = s.src(i, f); return cv2.imread(f"{s.w}/{d}/{q:05d}.png" if d == "fr" else f"{s.w}/{d}/{min(q, seq.B2N - 1):03d}.png")
    def matte(s, i, f, im):
        d, q, n = s.src(i, f)
        if n in ("b1", "b3"): return s.mask(q, n, im)
        return cv2.imread(f"{s.w}/mt/{q:05d}.png" if d == "fr" else f"{s.w}/b2m/{min(q, seq.B2N - 1):03d}.png", 0)
    def tracked(s, i, f, key=None):
        d, q, n = s.src(i, f)
        if d == "b2s": x = min(q, seq.B2N - 1) * 69 / (seq.B2N - 1); T = s.tr["b2"]; j = min(int(x), 68); return R.S @ (T[j] * (1 - x + j) + T[j + 1] * (x - j)) @ R.Si
        return s.track(key or n, q)
    def cam(s, i, t): n = s.edl[i][4]; return R.cam(n, t) if n[0] == "s" else np.eye(3)
    def lay(s, draw, ts, y0, y1):
        a0, a1 = int(y0 * R.K), int(y1 * R.K)
        def one(q):
            a = np.zeros((a1 - a0, R.W, 4), np.uint8)
            with skia.Surface(a, colorType=skia.kBGRA_8888_ColorType, alphaType=skia.kPremul_AlphaType) as c: c.translate(0, -a0); c.scale(R.K, R.K); draw(c, q)
            return a
        a, z = one(ts[0]), one(ts[-1])
        if np.array_equal(a, z): return a, a0
        acc = a.astype(np.uint16) + z
        for q in ts[1:-1]: acc += one(q)
        return ((acc + len(ts) // 2) // len(ts)).astype(np.uint8), a0
    def graphic(s, i, f):
        """draw(c, t) of the clip, and the design rows it may touch"""
        t, n = f / FPS, s.edl[i][4]; con = lambda c, M: c.concat(R.g.mat(M)); g = s.g; cam = lambda q: s.cam(i, q)
        if n in ("s1", "s2", "s3") and E["next_in"] <= t <= 8.52: return g.sign_next, 0, 960
        if s.k == "a":
            if n == "b1" and t >= E["kosta"]: A = s.tracked(i, f) @ R.g.QK; return (lambda c, q: (con(c, A), g.name(c, q))), 0, 960
            if n == "b2": A = s.tracked(i, f) @ R.g.QW; return (lambda c, q: (con(c, A), g.trainer(c, q))), 0, 960
            if n == "b3" and 14.36 <= t <= 15.30: A = s.tracked(i, f) @ g.QF; return (lambda c, q: (con(c, A), g.mat_print(c, q))), 1100, 1920
            if n == "s5" and t >= E["ruler"] - .01: return g.ruler, 0, 960
        else:
            if n == "b1" and 9.54 <= t < 11.2: A = s.tracked(i, f); return (lambda c, q: (con(c, A), g.name(c, q))), 0, 1100
            if n == "b2": A = s.tracked(i, f) @ g.QW; return (lambda c, q: (con(c, A), g.club(c, q))), 0, 960
            if n == "b3" and 14.36 <= t < 17: A = s.tracked(i, f) @ g.QF; return (lambda c, q: (con(c, A), g.mat_print(c, q))), 1000, 1920
            if n == "s5": return g.stub, 0, 960
        if n == "s6" and t >= E["cats"]: return (lambda c, q: (con(c, cam(q)), g.cats(c, q))), 0, 960
        if n == "s7" and s.k == "b" and f < 1230: return g.closing, 0, 1100                                                       # the frame is still settling: the ticket is held on screen until the wall stands
        if n == "s7": A = s.track("s7", min(f, 1296)); return (lambda c, q: (con(c, cam(q) @ A), g.closing(c, q, (cam(q) @ A)[0, 0]))), 0, 1100
        return None
    def picture(s, i, f):
        """clip i at output frame f with its own graphics behind the person"""
        t = f / FPS; im = s.read(i, f); C = s.cam(i, t); P = s.warp(im, C); d = s.graphic(i, f)
        if d is None: return P, 0
        a, z, _, _, n = s.edl[i]; lo, hi = (0, N) if n in ("s1", "s2", "s3") else (a, max(z - 1, f)); ts = [min(max(t + ((j + .5) / 5 - .5) / FPS * .6, lo / FPS), hi / FPS) for j in range(5)]
        G, y = s.lay(d[0], ts, d[1], d[2])
        if not G[..., 3].any(): return P, 0
        m = s.warp(s.matte(i, f, im), C)[y:y + len(G)]; G = ((G.astype(np.uint16) * (255 - m[..., None].astype(np.uint16)) + 127) // 255).astype(np.uint8); o = P if P.flags.writeable and P is not im else P.copy(); r = o[y:y + len(G)]
        o[y:y + len(G)] = np.minimum(G[..., :3].astype(np.uint16) + (r.astype(np.uint16) * (255 - G[..., 3:4].astype(np.uint16)) + 127) // 255, 255); return o, int(G[..., 3].max())
    def wipe(s, A, B, f, a, n):
        """incoming B behind a slanted paper edge that crosses left to right with a soft start and stop"""
        def x_at(q): u = (q - a + .5) / n; return -300 + 1680 * R.g.ss(min(max(u, 0), 1))
        yy = (np.arange(R.H, dtype=np.float32) + .5)[:, None] / R.K; xx = (np.arange(R.W, dtype=np.float32) + .5)[None] / R.K; k = xx + (yy - 960) * .2126; x0, x1 = x_at(f - .25), x_at(f + .25); w = max(x1 - x0, 1.5)      # 12 degrees, the slant of the type
        e = (x0 + x1) / 2; m = np.clip((e - k) / w + .5, 0, 1); d = k - e; band = np.clip((d + 26 + w / 2) / w, 0, 1) * np.clip((w / 2 - d) / w, 0, 1); hair = np.clip((d + 26 + w / 2) / w, 0, 1) * np.clip((w / 2 - d - 18) / w, 0, 1); sh = np.where(d > 0, np.exp(-d / 26), 0) * .42
        o = A.astype(np.float32) * (1 - sh[..., None]) + np.array(R.rgb("#0C2033")[::-1], np.float32) * 255 * sh[..., None]; o = o * (1 - m[..., None]) + B * m[..., None]
        for al, col in ((band, "#F3F8FC"), (hair, BLUE)): o = o * (1 - al[..., None]) + np.array(R.rgb(col)[::-1], np.float32) * 255 * al[..., None]
        return np.clip(o + .5, 0, 255).astype(np.uint8)
    def compose(s, f, *_):
        i = s.clip(f); W = next((w for w in seq.WIPES[s.k] if w[0] <= f < w[0] + w[1]), None)
        if W: (A, ga), (B, gb) = s.picture(W[2] - 1, f), s.picture(W[2], f); out, ga = s.wipe(A, B, f, *W[:2]), max(ga, gb)
        else: out, ga = s.picture(i, f)
        C = s.caps.render_region(f)
        if C is not None: out = out.copy(); y0, y1 = s.caps.region; o = out[y0:y1].astype(np.float32); out[y0:y1] = np.clip(o * (1 - C[..., 3:4]) + C[..., 2::-1] * 255 + .5, 0, 255)
        return out, ga, 0 if C is None else int(round(float(C[..., 3].max()) * 255))


def _cell(a):
    k, w, f, tw = a; global _S
    if "_S" not in globals(): _S = Cut(w, k)
    o, ga, ca = _S.compose(f); o = cv2.resize(o, (tw, tw * 16 // 9), interpolation=cv2.INTER_AREA) if tw != R.W else o.copy(); z = tw / 324; cv2.putText(o, f"{f} {f / FPS:.2f}", (5, int(16 * z)), 0, .45 * z, (0, 0, 0), 3); cv2.putText(o, f"{f} {f / FPS:.2f}", (5, int(16 * z)), 0, .45 * z, (0, 255, 255), 1); return o
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("k", choices="ab"); ap.add_argument("work"); ap.add_argument("--frames"); ap.add_argument("--sheet"); ap.add_argument("--cols", type=int, default=7); ap.add_argument("--tw", type=int, default=360); ap.add_argument("--range", nargs=2, type=int); ap.add_argument("--out"); ap.add_argument("--uhd", action="store_true"); ap.add_argument("--hd", action="store_true"); a = ap.parse_args(); R.setres(3 if a.uhd else 1.5 if a.hd else 1)
    if a.frames:
        from multiprocessing import Pool
        fr = [n for x in a.frames.split(",") for n in (range(*[int(v) for v in x.split(":")]) if ":" in x else [int(x)])]
        with Pool(4) as p: T = p.map(_cell, [(a.k, a.work, f, a.tw) for f in fr], chunksize=max(1, len(fr) // 16))
        while len(T) % a.cols: T.append(np.zeros_like(T[0]))
        cv2.imwrite(a.sheet, np.vstack([np.hstack(T[i:i + a.cols]) for i in range(0, len(T), a.cols)])); sys.exit()
    s = Cut(a.work, a.k); A, Z = a.range; p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{R.W}x{R.H}", "-r", str(FPS), "-i", "-", "-vf", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709:flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-profile:v", "high", "-g", "50", "-bf", "2", "-threads", "2",
                                                                       "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv", "-video_track_timescale", "12800", a.out], stdin=subprocess.PIPE)
    for f in range(A, Z): o, ga, ca = s.compose(f); p.stdin.write(o.tobytes()); print("F", f, ga, ca, flush=True)
    p.stdin.close(); sys.exit(p.wait())
