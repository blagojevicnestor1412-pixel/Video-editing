"""Compositor of "A Axope": plate from the 2160x3840 clip wherever it shows the same frame, elsewhere from the learned enlargement (sharpen.py).

usage: AXOPE_DIR=... CLIP4K=... python3 render_axope.py WORK --frames 40,190 --sheet out.png [--hd|--uhd]
       AXOPE_DIR=... CLIP4K=... python3 render_axope.py WORK --hd|--uhd --range 0 110 --out p.mp4     (prints "F frame graphic caption")"""
import argparse, os, subprocess, sys
import cv2
import numpy as np
import render as R
import render_ab
import seq
import axope as X
from axope_seq import HERE, WIN
from caption_renderer import CaptionRenderer, load_chunks
from tl import FPS, N
E, S4 = X.E, np.diag([.5, .5, 1.0])
# what the 4K clip shows: (first, after last, zoom of its own, None = covered by another shot)
MAP = [(0, 160, 1), (160, 202, 1.2), (202, 254, 1), (254, 359, None), (359, 846, 1), (846, 887, 1.2), (887, 1141, None), (1141, 1182, 1), (1182, 1237, 1.2), (1237, 1281, 1.3), (1281, 1314, 1)]
OFF = .35                                                                    # the 720p copy sits this many of its pixels to the right of and below the 4K clip
RAMP = {(202, 254): (254, -12), (359, 846): (359, 12), (1141, 1182): (1141, 24)}   # near a covered part the sharpness changes over some frames, not at once


class Clip:
    """sequential reader of the 4K clip; jumps restart it"""
    def __init__(s, path): s.path, s.p, s.at = path, None, None
    def get(s, f):
        if s.p is None or f != s.at:
            if s.p: s.p.kill(); s.p.wait()
            s.p = subprocess.Popen(["ffmpeg", "-v", "error", "-threads", "2", "-ss", f"{max(0, (f - .4) / FPS):.4f}", "-i", s.path, "-map", "0:v", "-vf", "scale=in_color_matrix=bt709:in_range=tv:out_range=pc:flags=lanczos+accurate_rnd+full_chroma_int,format=bgr24", "-fps_mode", "passthrough", "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0); s.at = f
        n = 2160 * 3840 * 3; b = bytearray(n); v = memoryview(b); k = 0
        while k < n:
            r = s.p.stdout.readinto(v[k:])
            assert r, f"4K clip ended at {f}"; k += r
        s.at = f + 1; return np.frombuffer(b, np.uint8).reshape(3840, 2160, 3)


class Cut(render_ab.Cut):
    def __init__(s, work):
        s.w, s.k, s.g = work, "a", X; s.tr = dict(np.load(work + "/track.npz")); _, ch = load_chunks(HERE + "/captions_axope.json"); s.caps = CaptionRenderer(ch, R.W, R.H, FPS, dict(R.CAP_STYLE, **seq.STYLE["a"])); s.edl = seq.EDL["a"]; s.clip4 = Clip(os.environ["CLIP4K"]); s.net = None; s.grain = np.random.default_rng(5)
        s.noise = np.load(work + "/n4/grain.npy") if os.path.exists(work + "/n4/grain.npy") else None
    def soft4(s, f):
        """the 720p frame enlarged to 4K, with the grain of the 4K clip"""
        c = f"{s.w}/n4/soft/{f:05d}.png"; o = cv2.imread(c) if os.path.exists(c) else None      # kept between the HD and the 4K render
        if o is None:
            import sharpen
            if s.net is None: sharpen.torch.set_num_threads(1); s.net = sharpen.load(s.w)
            o = sharpen.enlarge(s.net, cv2.imread(f"{s.w}/fr/{f:05d}.png")); os.makedirs(os.path.dirname(c), exist_ok=True); cv2.imwrite(c + ".tmp.png", o, [cv2.IMWRITE_PNG_COMPRESSION, 1]); os.replace(c + ".tmp.png", c)
        if s.noise is not None: r = np.random.default_rng(f); h, w = s.noise.shape; y, x = r.integers(0, h), r.integers(0, w); n = np.tile(np.roll(s.noise, (y, x), (0, 1)), (3840 // h + 1, 2160 // w + 1))[:3840, :2160]; o = np.clip(o.astype(np.int16) + n[..., None], 0, 255).astype(np.uint8)
        return o
    def plate(s, f):
        a, z, q = next(m for m in MAP if m[0] <= f < m[1])
        if q is None: return s.soft4(f)
        h = s.clip4.get(f)
        if q == 1:
            if (a, z) in RAMP:
                b, n = RAMP[(a, z)]; u = (f - b + .5) / n if n > 0 else (f - b + .5) / n
                if 0 <= u < 1: u = u * u * (3 - 2 * u); return cv2.addWeighted(h, u, s.soft4(f), 1 - u, 0)
            return h
        o = s.soft4(f); w, t = int(round(2160 / q)), int(round(3840 / q)); x, y = (2160 - w) // 2, (3840 - t) // 2; M = np.array([[1 / q, 0, (1 / q - 1) / 2], [0, 1 / q, (1 / q - 1) / 2]]) ; M[:, 2] += (2160 * (1 - 1 / q) / 2 - x, 3840 * (1 - 1 / q) / 2 - y)      # its zoom undone: the middle is real 4K, the rim comes from the 720p copy
        i = cv2.warpAffine(h, M, (w, t), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE); e = 90; ax = np.minimum(np.arange(w) - 6, w - 7 - np.arange(w)) / e; ay = np.minimum(np.arange(t) - 6, t - 7 - np.arange(t)) / e; m = np.minimum(np.clip(ay, 0, 1)[:, None], np.clip(ax, 0, 1)[None]).astype(np.float32); m = (m * m * (3 - 2 * m))[..., None]; r = o[y:y + t, x:x + w]; r[:] = (r * (1 - m) + i * m + .5).astype(np.uint8); return o
    def shake(s, t):
        """a short earthquake on the hit: starts from rest, fades to exactly nothing in 0.2 s (the picture is mirrored for the few pixels that come in at the edges)"""
        q = t - E["shake"]; u = q / .20
        if not 0 <= u < 1: return np.eye(3)
        k = (1 - u) ** 1.5 * min(1, q / .018); dx, dy, ro = 13 * k * np.sin(2 * np.pi * 14 * q + .9), 22 * k * np.sin(2 * np.pi * 17 * q + 1.7), np.radians(.42) * k * np.sin(2 * np.pi * 11 * q + .8); c, d = np.cos(ro), np.sin(ro)
        return np.array([[c, -d, 540 - c * 540 + d * 960 + dx], [d, c, 960 - d * 540 - c * 960 + dy], [0, 0, 1.0]])
    def cam(s, i, t): n = s.edl[i][4]; return s.shake(t) @ R.cam(n, t) if n == "s7" else super().cam(i, t)
    def put(s, im, C):
        """4K plate -> output, one resampling"""
        k = 2160 / R.W
        if np.allclose(C, np.eye(3), atol=1e-7): return im if k == 1 else cv2.resize(im, (R.W, R.H), interpolation=cv2.INTER_AREA)
        if k == 1: A = (np.diag([2, 2, 1.0]) @ C @ S4)[:2]; A[:, 2] += A[:, :2] @ [.5, .5] - .5; return cv2.warpAffine(im, A, (2160, 3840), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT_101)
        im = cv2.resize(im, (int(R.W * 1), int(R.H * 1)), interpolation=cv2.INTER_AREA) if k >= 2 else im; j = R.W / 1080; A = (np.diag([j, j, 1.0]) @ C @ np.diag([1 / j, 1 / j, 1.0]))[:2]; A[:, 2] += A[:, :2] @ [.5, .5] - .5; return cv2.warpAffine(im, A, (R.W, R.H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REFLECT_101)
    def graphic(s, i, f):
        t, n = f / FPS, s.edl[i][4]
        if n in ("s1", "s2", "s3"): return (X.sign_next, 0, 960) if E["next_in"] <= t <= E["end1"] else None
        if n == "s5": return (X.ruler, 0, 960) if t >= E["ruler"] - .01 else None
        if n == "s6": return (lambda c, q: (c.concat(R.g.mat(s.cam(i, q))), X.cats(c, q)), 0, 960) if t >= E["cats"] else None
        if n == "s7": A = s.track("s7", min(f, 1296)); return (lambda c, q: (c.concat(R.g.mat(s.cam(i, q) @ A)), X.closing(c, q, (R.cam(n, q) @ A)[0, 0]))), 0, 1100
    def mask4(s, f, P, C, y0, y1):
        """matte in output pixels, its edge pulled onto the detail of the plate (guided filter on luma)"""
        m = cv2.imread(f"{s.w}/mt/{f:05d}.png", 0); B = np.array([[1, 0, -OFF], [0, 1, -OFF], [0, 0, 1.0]]); A = (np.diag([R.K, R.K, 1.0]) @ C @ R.S @ B)[:2]; q = R.W / 720; A[:, 2] += (np.array([[A[0, 0], A[0, 1]], [A[1, 0], A[1, 1]]]) @ [.5, .5]) - .5; m = cv2.warpAffine(m, A, (R.W, R.H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)[y0:y1]
        g = cv2.cvtColor(P[y0:y1], cv2.COLOR_BGR2GRAY).astype(np.float32) / 255; p = m.astype(np.float32) / 255; k = max(3, int(round(5 * q)) | 1); bx = lambda v: cv2.blur(v, (k, k)); a, b = bx(g), bx(p); co = (bx(g * p) - a * b) / (bx(g * g) - a * a + 4e-4); r = np.clip(bx(co) * g + bx(b - co * a), 0, 1); e = cv2.GaussianBlur(np.minimum(p, 1 - p) * 2, (0, 0), 1.2 * q); w = np.clip(e * 3, 0, 1); return np.clip((p * (1 - w) + r * w) * 1.04 - .02, 0, 1)
    def picture(s, i, f):
        t = f / FPS; im = s.plate(f); n = s.edl[i][4]; sh = -.01 < t - E["shake"] < .21 and n == "s7"
        P = s.put(im, s.cam(i, t)) if not sh else np.mean([s.put(im, s.cam(i, t + d / FPS)).astype(np.float32) for d in (-.24, -.12, 0, .12, .24)], 0).round().astype(np.uint8); d = s.graphic(i, f)
        if d is None: return P, 0
        a, z = s.edl[i][:2]; lo, hi = (0, N) if n in ("s1", "s2", "s3") else (a, z - 1); ts = [min(max(t + ((j + .5) / 5 - .5) / FPS * .6, lo / FPS), hi / FPS) for j in range(5)]; G, y = s.lay(d[0], ts, d[1], d[2])
        if not G[..., 3].any(): return P, 0
        rows = np.flatnonzero(G[..., 3].max(1)); r0, r1 = y + rows[0], y + rows[-1] + 1; G = G[rows[0]:rows[-1] + 1]; m = s.mask4(f, P, s.cam(i, t), r0, r1)[..., None]; o = P if P.flags.writeable else P.copy(); r = o[r0:r1]; k = (1 - m) * (1 / 255); ga = int((G[..., 3:4] * (1 - m)).max()); r[:] = np.clip(G[..., :3] * (1 - m) + r * (1 - G[..., 3:4] * k) + .5, 0, 255).astype(np.uint8); return o, ga


def _cell(a):
    w, f, tw = a; global _S
    if "_S" not in globals(): cv2.setNumThreads(1); _S = Cut(w)
    o, ga, ca = _S.compose(f); o = cv2.resize(o, (tw, tw * 16 // 9), interpolation=cv2.INTER_AREA) if tw != R.W else o.copy(); z = tw / 324; [cv2.putText(o, f"{f} {f / FPS:.2f}", (5, int(16 * z)), 0, .45 * z, c, b) for c, b in (((0, 0, 0), 3), ((0, 255, 255), 1))]; return o
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("work"); ap.add_argument("--frames"); ap.add_argument("--sheet"); ap.add_argument("--cols", type=int, default=7); ap.add_argument("--tw", type=int, default=360); ap.add_argument("--range", nargs=2, type=int); ap.add_argument("--out"); ap.add_argument("--uhd", action="store_true"); ap.add_argument("--hd", action="store_true"); a = ap.parse_args(); R.setres(3 if a.uhd else 1.5)
    if a.frames:
        from multiprocessing import Pool
        fr = [n for x in a.frames.split(",") for n in (range(*[int(v) for v in x.split(":")]) if ":" in x else [int(x)])]
        with Pool(4) as p: T = p.map(_cell, [(a.work, f, a.tw) for f in fr], chunksize=1)
        while len(T) % a.cols: T.append(np.zeros_like(T[0]))
        cv2.imwrite(a.sheet, np.vstack([np.hstack(T[i:i + a.cols]) for i in range(0, len(T), a.cols)])); sys.exit()
    cv2.setNumThreads(1); s = Cut(a.work); A, Z = a.range; p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{R.W}x{R.H}", "-r", str(FPS), "-i", "-", "-vf", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709:flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-profile:v", "high", "-g", "50", "-bf", "2", "-threads", "2",
                                                                       "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv", "-video_track_timescale", "12800", a.out], stdin=subprocess.PIPE)
    for f in range(A, Z): o, ga, ca = s.compose(f); p.stdin.write(o.tobytes()); print("F", f, ga, ca, flush=True)
    p.stdin.close(); sys.exit(p.wait())
if __name__ == "__main__": main()
