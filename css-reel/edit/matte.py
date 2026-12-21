"""Person matte for the talking-head shots: colour/position seeds -> GrabCut -> guided-filter alpha.

Works on the graded frames (bright wall / grey pads / skin / black shirt separate well there).
usage: python3 matte.py FRAMEDIR OUTDIR FIRST LAST        -> OUTDIR/NNNNN.png (1080x1920, 8 bit)
"""
import os, sys
import cv2
import numpy as np

SW, SH = 540, 960
cv2.setNumThreads(1)


def guided(I, p, r, eps):
    k = (2 * r + 1, 2 * r + 1)
    b = lambda x: cv2.boxFilter(x, -1, k)
    mI, mp = b(I), b(p)
    a = (b(I * p) - mI * mp) / (b(I * I) - mI * mI + eps)
    return b(a) * I + b(mp - a * mI)


def largest(m, min_frac=0.02):
    n, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=4)
    if n < 2:
        return m
    keep = np.zeros(n, bool)
    a = st[1:, 4]
    keep[1:] = a > max(a.max() * min_frac, 1500)
    return keep[lab]


def fill(m):
    inv = cv2.copyMakeBorder((~m).astype(np.uint8), 1, 0, 1, 1, cv2.BORDER_CONSTANT, value=1)
    n, lab = cv2.connectedComponents(inv, connectivity=4)
    return ~(lab == lab[0, 0])[1:, 1:-1]


def seeds(f):
    """Boolean maps (sure foreground, sure background) from colour + position."""
    g = cv2.GaussianBlur(f, (0, 0), 1.6).astype(np.float32)
    B, G, R = g[..., 0], g[..., 1], g[..., 2]
    L = 0.114 * B + 0.587 * G + 0.299 * R
    yy = np.mgrid[0:SH, 0:SW][0] / SH
    skin = ((R - B) > 17) & ((R - G) > 6) & (L > 45)
    skin = cv2.morphologyEx(skin.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)).astype(bool)
    skin = largest(skin, 0.06)
    dark = (L < 30) & (yy > 0.38)
    red = ((R - G) > 22) & (yy > 0.40)
    fg = skin | dark | red
    fg = largest(cv2.morphologyEx(fg.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)).astype(bool))
    fg = fill(fg)
    white = (L > 178) & ((R - B) < 14)
    pads = (L > 58) & (L < 118) & ((B - R) > 1.5) & (np.abs(R - G) < 9)
    logo = (yy < 0.24) & (L < 95) & ((R - G) < 3)
    bg = (white | pads | logo)
    bg = cv2.morphologyEx(bg.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)).astype(bool) & ~cv2.erode(fg.astype(np.uint8), np.ones((15, 15), np.uint8)).astype(bool)
    return fg, bg


def matte(full):
    f = cv2.resize(full, (SW, SH), interpolation=cv2.INTER_AREA)
    fg, bg = seeds(f)
    m = np.full((SH, SW), cv2.GC_PR_BGD, np.uint8)
    m[cv2.dilate(fg.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0] = cv2.GC_PR_FGD
    m[bg] = cv2.GC_BGD
    m[cv2.erode(fg.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0] = cv2.GC_FGD
    try:
        cv2.grabCut(f, m, None, np.zeros((1, 65)), np.zeros((1, 65)), 2, cv2.GC_INIT_WITH_MASK)
        r = (m == cv2.GC_FGD) | (m == cv2.GC_PR_FGD)
    except cv2.error:
        r = fg
    r = fill(largest(cv2.morphologyEx(r.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)).astype(bool), 0.05))
    half = cv2.resize(full, (1080, 1920), interpolation=cv2.INTER_AREA)
    a = cv2.resize(cv2.GaussianBlur(r.astype(np.float32), (0, 0), 0.8), (1080, 1920), interpolation=cv2.INTER_LINEAR)
    I = cv2.cvtColor(half, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
    q = guided(I, a, 7, 2e-4)
    q = np.clip((q - 0.12) / 0.76, 0, 1)
    core = cv2.erode(a, np.ones((17, 17), np.uint8)) > 0.98
    far = cv2.dilate(a, np.ones((17, 17), np.uint8)) < 0.02
    q[core], q[far] = 1, 0
    return (q * 255 + 0.5).astype(np.uint8)


if __name__ == "__main__":
    src, out, A, B = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    os.makedirs(out, exist_ok=True)
    for n in range(A, B):
        cv2.imwrite(f"{out}/{n:05d}.png", matte(cv2.imread(f"{src}/{n:05d}.jpg")), [cv2.IMWRITE_PNG_COMPRESSION, 2])
