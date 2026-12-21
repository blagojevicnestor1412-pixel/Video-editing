"""Camera tracking so graphics can be locked to the gym.

wall   : similarity transform of the wall (logo, pad seams) for a talking-head range, relative to a
         reference frame; the speaker is masked out with his matte.
floor  : homography chain of the mats for the B-roll range (texture + seams in the lower frame).
All coordinates are 1080x1920. usage: python3 track.py FRAMES MATTES OUT.npz
"""
import os, sys
import cv2
import numpy as np

FR, MT, OUT = sys.argv[1:4]
W, H = 1080, 1920
LK = dict(winSize=(31, 31), maxLevel=4, criteria=(3, 40, 0.005))


def gray(n):
    f = cv2.imread(f"{FR}/full/{n:05d}.jpg", cv2.IMREAD_REDUCED_GRAYSCALE_2)
    return f


def person(n):
    p = f"{MT}/{n:05d}.png"
    return cv2.imread(p, 0) if os.path.exists(p) else np.zeros((H, W), np.uint8)


def smooth(X, s=1.2):
    r = int(4 * s); k = np.exp(-0.5 * (np.arange(-r, r + 1) / s) ** 2); k /= k.sum()
    P = np.pad(X, ((r, r),) + ((0, 0),) * (X.ndim - 1), mode="edge")
    return np.stack([np.tensordot(k, P[i:i + 2 * r + 1], axes=(0, 0)) for i in range(len(X))])


def wall(a, b, ref):
    g0 = gray(ref)
    m = (cv2.dilate(person(ref), np.ones((41, 41), np.uint8)) < 10).astype(np.uint8) * 255
    m[int(H * 0.62):] = 0
    p0 = cv2.goodFeaturesToTrack(g0, 400, 0.004, 14, mask=m, blockSize=9)
    out, q = [], []
    prev = None
    for n in range(a, b):
        g = gray(n)
        guess = p0 if prev is None else cv2.transform(p0, prev)
        p1, st, _ = cv2.calcOpticalFlowPyrLK(g0, g, p0, guess.astype(np.float32).copy(), flags=cv2.OPTFLOW_USE_INITIAL_FLOW, **LK)
        pm = cv2.dilate(person(n), np.ones((25, 25), np.uint8))
        xy = p1[:, 0]; ins = (xy[:, 0] > 2) & (xy[:, 0] < W - 3) & (xy[:, 1] > 2) & (xy[:, 1] < H - 3)
        ok = (st[:, 0] == 1) & ins
        ii = np.clip(xy.astype(int), 0, [W - 1, H - 1]); ok &= pm[ii[:, 1], ii[:, 0]] < 10
        M, inl = (None, None) if ok.sum() < 6 else cv2.estimateAffinePartial2D(p0[ok], p1[ok], method=cv2.RANSAC, ransacReprojThreshold=1.5, maxIters=4000)
        if M is None or inl.sum() < 5:
            M = prev if prev is not None else np.array([[1, 0, 0], [0, 1, 0]], float); q.append(0)
        else:
            q.append(int(inl.sum()))
        prev = M; out.append(M)
    return smooth(np.array(out)), np.array(q)


def floor(a, b):
    """H[n] maps floor points of frame a to frame n."""
    Hs, q = [np.eye(3)], [999]
    g0 = gray(a)
    clahe = cv2.createCLAHE(4.0, (8, 16)); g0 = clahe.apply(g0)
    for n in range(a + 1, b):
        g = clahe.apply(gray(n))
        m = np.zeros((H, W), np.uint8); m[int(H * 0.70):int(H * 0.985), 10:W - 10] = 255
        p0 = cv2.goodFeaturesToTrack(g0, 900, 0.003, 12, mask=m, blockSize=7)
        p1, st, _ = cv2.calcOpticalFlowPyrLK(g0, g, p0, None, **LK)
        pb, sb, _ = cv2.calcOpticalFlowPyrLK(g, g0, p1, None, **LK)
        ok = (st[:, 0] == 1) & (sb[:, 0] == 1) & (np.linalg.norm(pb - p0, axis=2)[:, 0] < 0.6)
        M, inl = cv2.findHomography(p0[ok], p1[ok], cv2.RANSAC, 1.2) if ok.sum() > 12 else (np.eye(3), np.zeros(1))
        q.append(int(inl.sum())); Hs.append(M @ Hs[-1]); Hs[-1] /= Hs[-1][2, 2]; g0 = g
    return np.array(Hs), np.array(q)


def head(a, b):
    """x centre and top of the head per frame (from the matte), smoothed."""
    r = []
    for n in range(a, b):
        m = person(n) > 128
        rows = np.where(m.sum(1) > 60)[0]
        if len(rows) == 0:
            r.append(r[-1] if r else (540, 330)); continue
        y0 = rows[0]; xs = np.where(m[y0 + 20:y0 + 260].any(0))[0]
        r.append((xs.mean(), y0))
    return smooth(np.array(r, float), 4)


if __name__ == "__main__":
    out = {}
    for name, a, b, ref in (("w1", 69, 196, 110), ("w2", 480, 600, 540), ("w5", 1010, 1151, 1060), ("w6", 1174, 1239, 1215)):
        out[name], q = wall(a, b, ref); out[name + "_a"] = a
        t = out[name][:, :, 2]
        print(name, "inliers min/median", q.min(), int(np.median(q)), "drift px", np.abs(t - t[0]).max(0).round(1).tolist(), "jitter", np.abs(np.diff(t, 2, axis=0)).mean().round(3))
    out["floor"], q = floor(204, 305); out["floor_a"] = 204
    print("floor inliers min/median", q.min(), int(np.median(q)))
    np.savez(OUT, **out)
