"""Person matte for the Kosta clip (native 720x1280): colour seeds -> clean background and foreground estimates
(push-pull fill) -> alpha solved from I = aF + (1-a)B in a thin band. Soft hair, motion blurred fingers and palm.

usage: python3 matte.py FRAMEDIR OUTDIR FIRST LAST
"""
import os, sys
import cv2
import numpy as np
cv2.setNumThreads(1)
EL = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))


def pushpull(im, m):
    """fill im outside mask m smoothly from its inside (normalised pyramid)"""
    if min(m.shape) <= 4 or m.min() > .999:
        w = m.sum(); return np.where(m[..., None] > 0, im, (im * m[..., None]).sum((0, 1)) / max(w, 1e-6))
    h, w = m.shape; s = ((w + 1) // 2, (h + 1) // 2)
    a = cv2.resize(im * m[..., None], s, interpolation=cv2.INTER_AREA); b = cv2.resize(m, s, interpolation=cv2.INTER_AREA)
    lo = pushpull(a / np.maximum(b, 1e-4)[..., None], np.minimum(b * 4, 1) * (b > .02)); up = cv2.resize(lo, (w, h), interpolation=cv2.INTER_LINEAR)
    return im * m[..., None] + up * (1 - m[..., None])


def comps(m, amin):
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8); k = st[:, 4] >= amin; k[0] = False; return k[lab].astype(np.uint8)
def fill(m):
    inv = cv2.copyMakeBorder(1 - m, 1, 0, 1, 1, cv2.BORDER_CONSTANT, value=1); n, lab = cv2.connectedComponents(inv, connectivity=4); return (lab != lab[0, 0]).astype(np.uint8)[1:, 1:-1]


def seeds(f, solid=True):
    g = cv2.GaussianBlur(f, (0, 0), 1.0).astype(np.float32); B, G, R = g[..., 0], g[..., 1], g[..., 2]; L = .114 * B + .587 * G + .299 * R
    skin = (R - B > 10) & (R - G > 4); dark = (L < 62) & (np.abs(B - R) < 34); red = (R - G > 20) & (R - B > 12)
    m = (skin | dark | red).astype(np.uint8); m = cv2.morphologyEx(m, cv2.MORPH_OPEN, EL(3)); m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, EL(7 if solid else 3))
    return fill(comps(m, 900)) if solid else comps(m, 900)


XR = np.array([[1182, 440], [1195, 417], [1210, 338], [1225, 287], [1250, 260], [1278, 290], [1290, 259], [1300, 284], [1304, 300], [1307, 303], [1313, 303]], float)   # right ear in the last shot
def matte(f, soft=9, n=0):
    """soft: half width of the solved band in px (wide for the motion-blurred palm)"""
    s = seeds(f); I = f.astype(np.float32); B = pushpull(I, (1 - cv2.dilate(s, EL(41))).astype(np.float32)); G = cv2.GaussianBlur(I, (0, 0), 1.0)
    d = np.sqrt((((G - B) * np.array([1.0, 1.0, 1.3], np.float32)) ** 2).sum(2))                      # distance from the empty wall
    xr = int(np.interp(n, XR[:, 0], XR[:, 1])) + 8 if 1182 <= n < 1297 else 110 if n >= 1297 else 720; k, lab, st, _ = cv2.connectedComponentsWithStats(s, connectivity=8)
    if k > 1:                                                                                         # close the faded temples and neck of the body, never the gaps between fingers
        body = (lab == 1 + st[1:, 4].argmax()).astype(np.uint8)
        if 563 <= n < 633: body = s.copy(); body[:, :190] = 0; body[:, 520:] = 0
        body[:, xr:] = 0; c = cv2.copyMakeBorder(body, 0, 60, 60, 60, cv2.BORDER_REPLICATE); c = cv2.morphologyEx(c, cv2.MORPH_CLOSE, EL(55))[:-60, 60:-60]
        add = (c & (d > 8.5)).astype(np.uint8); add = cv2.morphologyEx(add, cv2.MORPH_OPEN, EL(3)); s = comps(fill(cv2.morphologyEx(s | add, cv2.MORPH_CLOSE, EL(9))), 900)
        if xr < 720: s[:, xr:] &= cv2.dilate(seeds(f, False), EL(3))[:, xr:]
    hole = comps(cv2.morphologyEx((s & (d < 9)).astype(np.uint8), cv2.MORPH_OPEN, EL(7)), 260)        # wall seen through an arm loop is wall
    s = s & (1 - cv2.dilate(hole, EL(5)) * (d < 14).astype(np.uint8))
    core = cv2.erode(s, EL(9 if soft < 12 else 2 * soft // 2 | 1), borderValue=1); far = 1 - cv2.dilate(s, EL(2 * soft + 1)); B = pushpull(I, far.astype(np.float32)); F = pushpull(I, core.astype(np.float32)); D = F - B
    a = ((I - B) * D).sum(2) / np.maximum((D * D).sum(2), 60); a = np.clip((a - .06) / .86, 0, 1)
    a = np.where(core > 0, 1, np.where(far > 0, 0, a)).astype(np.float32); near = cv2.dilate(s, EL(9 if soft < 12 else 2 * soft - 5)); a *= cv2.GaussianBlur(near.astype(np.float32), (0, 0), 1.5)
    inner = cv2.erode(s, EL(5), borderValue=1); a = np.maximum(a, cv2.GaussianBlur(inner.astype(np.float32), (0, 0), .8)); return (cv2.GaussianBlur(a, (0, 0), .5) * 255 + .5).astype(np.uint8)


def palm(f, old):
    """last frames: the hand rushes at the lens. Its blurred edge is read from how far the colour leaves the grey wall towards skin,
    relative to the skin right next to it; the head keeps the normal matte."""
    g = cv2.GaussianBlur(f.astype(np.float32), (0, 0), 1.7); c = g[..., 2] - g[..., 0]; wall = pushpull(np.repeat(c[..., None], 3, 2), (1 - cv2.dilate((old > 8).astype(np.uint8), EL(31))).astype(np.float32))[..., 0]; c = c - wall
    skin = cv2.GaussianBlur(cv2.dilate(cv2.GaussianBlur(c, (0, 0), 3.0), EL(27)), (0, 0), 7.0); a = np.clip((c / np.maximum(skin, 16) - .20) / .50, 0, 1); a = a * a * (3 - 2 * a)
    L = g @ np.array([.114, .587, .299], np.float32); hair = cv2.morphologyEx(((L < 72) & (g[..., 2] - g[..., 0] < 26)).astype(np.uint8), cv2.MORPH_OPEN, EL(9)); hair[:, 330:] = 0; hair = comps(hair, 700)
    top = np.where(hair.any(0), hair.argmax(0), 1280).astype(np.float32); head = (np.arange(f.shape[0])[:, None] >= top[None] - 9).astype(np.float32); head[:, 330:] = 0; head[620:, :] = 1
    return (np.maximum(a, old / 255.0 * cv2.GaussianBlur(head, (0, 0), 2.5)) * 255 + .5).astype(np.uint8)


if __name__ == "__main__":
    src, out, A, Z = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]); os.makedirs(out, exist_ok=True)
    for n in range(A, Z):
        f = cv2.imread(f"{src}/{n:05d}.png"); a = matte(f, 24 if n >= 1300 else 9, n); a = palm(f, a) if 1303 <= n <= 1310 else a; cv2.imwrite(f"{out}/{n:05d}.png", a, [cv2.IMWRITE_PNG_COMPRESSION, 2])
