"""Camera tracks so the graphics sit on the gym's walls and mats (720x1280 px, relative to a reference frame of each shot).

talk shots : similarity (LK on pad seams / wall marks with the person masked out)
back shot  : homography of the wall plane;  top shot : homography of the mats;  grapple : similarity of the ceiling
usage: python3 track.py FRAMEDIR MATTEDIR OUT.npz
"""
import os, sys
import cv2
import numpy as np
FR, MT, OUT = sys.argv[1:4]; W, H = 720, 1280
LK = dict(winSize=(25, 25), maxLevel=4, criteria=(3, 40, .003)); CL = cv2.createCLAHE(3.0, (9, 16))
def gray(n): return CL.apply(cv2.GaussianBlur(cv2.imread(f"{FR}/{n:05d}.png", 0), (0, 0), .8))
def person(n):
    p = f"{MT}/{n:05d}.png"; return cv2.dilate(cv2.imread(p, 0), np.ones((17, 17), np.uint8)) if os.path.exists(p) else np.zeros((H, W), np.uint8)
def floor_occ(n):
    """top shot: everything that is not blue mat"""
    f = cv2.GaussianBlur(cv2.imread(f"{FR}/{n:05d}.png"), (0, 0), 1.5).astype(np.float32); B, G, R = f[..., 0], f[..., 1], f[..., 2]
    return cv2.dilate(((B - R < 34) | (G - R < 14)).astype(np.uint8) * 255, np.ones((13, 13), np.uint8))
def smooth(X, s):
    r = int(4 * s); k = np.exp(-.5 * (np.arange(-r, r + 1) / s) ** 2); k /= k.sum(); P = np.concatenate([2 * X[:1] - X[1:r + 1][::-1], X, 2 * X[-1:] - X[-r - 1:-1][::-1]]); return np.stack([np.tensordot(k, P[i:i + 2 * r + 1], axes=(0, 0)) for i in range(len(X))])


def track(a, z, ref, occ, box, hom=False, s=1.5, ransac=1.2):
    """frame-to-frame chain, re-anchored on fresh corners every frame, so nothing has to stay visible all the way"""
    def step(n, m):
        g0, g1 = gray(n), gray(m); k = (occ(n) < 40).astype(np.uint8) * 255; b = np.zeros_like(k); b[box[1]:box[3], box[0]:box[2]] = 255; k &= b
        p0 = cv2.goodFeaturesToTrack(g0, 700, .002, 7, mask=k, blockSize=7)
        if p0 is None or len(p0) < 8: return np.eye(3), 0
        p1, st, _ = cv2.calcOpticalFlowPyrLK(g0, g1, p0, None, **LK); pb, sb, _ = cv2.calcOpticalFlowPyrLK(g1, g0, p1, None, **LK); ok = (st[:, 0] == 1) & (sb[:, 0] == 1) & (np.linalg.norm(pb - p0, axis=2)[:, 0] < .5)
        if ok.sum() < 8: return np.eye(3), 0
        M, inl = cv2.findHomography(p0[ok], p1[ok], cv2.RANSAC, ransac, maxIters=4000, confidence=.999) if hom else cv2.estimateAffinePartial2D(p0[ok], p1[ok], method=cv2.RANSAC, ransacReprojThreshold=ransac, maxIters=4000, confidence=.999)
        if M is None: return np.eye(3), 0
        return (M if hom else np.vstack([M, [0, 0, 1.0]])), int(inl.sum())
    T, q = {ref: np.eye(3)}, []
    for n in range(ref, z - 1): S, i = step(n, n + 1); T[n + 1] = S @ T[n]; T[n + 1] /= T[n + 1][2, 2]; q.append(i)
    for n in range(ref, a, -1): S, i = step(n, n - 1); T[n - 1] = S @ T[n]; T[n - 1] /= T[n - 1][2, 2]; q.append(i)
    X = np.stack([T[n] for n in range(a, z)]); Y = smooth(X, s) if s else X; c = np.array([360, 250, 1.0]); p = (X @ c)[:, :2] / (X @ c)[:, 2:]
    return Y, q, p


if __name__ == "__main__":
    J = dict(s1=(150, 202, 165, person, (0, 0, W, H)), s2=(202, 410, 270, person, (0, 0, W, H)), s3=(410, 452, 420, person, (0, 0, W, H)), b1=(452, 563, 485, lambda n: np.zeros((H, W), np.uint8), (0, 0, W, 560)),
             b2=(563, 633, 600, person, (0, 0, W, 660), True), b3=(685, 814, 717, floor_occ, (0, 0, W, H), True), s5=(814, 887, 850, person, (0, 0, W, H)), s6=(1030, 1182, 1100, person, (0, 0, W, H)), s7=(1182, 1314, 1250, person, (0, 0, W, H)))
    only = sys.argv[4].split(",") if len(sys.argv) > 4 else J
    out = dict(np.load(OUT)) if os.path.exists(OUT) and len(sys.argv) > 4 else {}
    for k in only:
        a, z, ref, *r = J[k]; Y, q, p = track(a, z, ref, *r); out[k] = Y; out[k + "_a"] = a
        d = np.diff(p, axis=0); print(k, "inliers min/med", min(q), int(np.median(q)), "| point (360,250) path", p[::max(len(p) // 7, 1)].round(0).tolist(), "| jitter", np.abs(np.diff(d, axis=0)).mean().round(2), "| scale", np.sqrt(np.abs(np.linalg.det(Y[:, :2, :2])))[[0, -1]].round(3))
    np.savez(OUT, **out)
