"""3x enlargement learned from the clip itself: pairs of the same frame at 720x1280 and 2160x3840.
It is used only for frames that exist in 720p alone; an L1 fit restores edges and removes compression, it does not invent detail.
train: python3 sharpen.py train WORK SECONDS     (WORK/fr/%05d.png, WORK/n4/hr/%05d.png -> WORK/n4/sharpen.pt)"""
import glob, sys, time
import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
HOLD = (230, 1159)                                                           # never trained on


class Net(nn.Module):
    def __init__(s, c=32):
        super().__init__(); s.b = nn.Sequential(nn.Conv2d(3, c, 5, padding=2), nn.PReLU(c), *[m for _ in range(5) for m in (nn.Conv2d(c, c, 3, padding=1), nn.PReLU(c))], nn.Conv2d(c, 27, 3, padding=1)); nn.init.zeros_(s.b[-1].weight); nn.init.zeros_(s.b[-1].bias)
    def forward(s, x): return F.interpolate(x, scale_factor=3, mode="bicubic", align_corners=False) + F.pixel_shuffle(s.b(x), 3)
T = lambda a: torch.from_numpy(a.astype(np.float32) / 255).permute(2, 0, 1)
def load(work): n = Net(); n.load_state_dict(torch.load(work + "/n4/sharpen.pt")); n.eval(); return n
def enlarge(net, im):
    with torch.no_grad(): return (net(T(im)[None])[0].permute(1, 2, 0).clamp(0, 1).numpy() * 255 + .5).astype(np.uint8)


if __name__ == "__main__":
    K, sec = sys.argv[2], float(sys.argv[3]); torch.manual_seed(1); r = np.random.default_rng(1); torch.set_num_threads(4)
    fs = [int(p[-9:-4]) for p in sorted(glob.glob(K + "/n4/hr/*.png"))]; ok = [f for f in fs if not (160 <= f < 202 or 846 <= f < 887 or 1182 <= f < 1281 or 1300 < f) and f != 600]
    D = {f: (cv2.imread(f"{K}/fr/{f:05d}.png"), cv2.imread(f"{K}/n4/hr/{f:05d}.png")) for f in ok}; tr = [f for f in ok if f not in HOLD]; net = Net(); P = 48; t0 = time.time(); i = 0; op = torch.optim.Adam(net.parameters(), 2e-3)
    act = {f: cv2.blur(np.abs(cv2.Laplacian(cv2.cvtColor(D[f][0], cv2.COLOR_BGR2GRAY).astype(np.float32), cv2.CV_32F)), (P, P)) for f in tr}
    def crop():
        f = tr[r.integers(len(tr))]
        for _ in range(4):
            y, x = r.integers(0, 1280 - P), r.integers(0, 720 - P)
            if act[f][y + P // 2, x + P // 2] > 2.2 or r.random() < .12: break
        l, h = D[f]; return T(l[y:y + P, x:x + P]), T(h[3 * y:3 * (y + P), 3 * x:3 * (x + P)])
    while (u := (time.time() - t0) / sec) < 1:
        for q in op.param_groups: q["lr"] = 2e-3 * (.5 + .5 * np.cos(np.pi * u)) + 1e-5
        a, b = zip(*[crop() for _ in range(12)]); o = net(torch.stack(a)); h = torch.stack(b); loss = (o - h)[..., 6:-6, 6:-6].abs().mean(); op.zero_grad(); loss.backward(); op.step(); i += 1
        if i % 200 == 0: print(i, "%.2f" % (loss.item() * 255), flush=True)
    torch.save(net.state_dict(), K + "/n4/sharpen.pt"); net.eval(); ps = lambda a, b: 10 * np.log10(65025 / ((a.astype(np.float32) - b) ** 2).mean())
    for f in HOLD:
        l, h = D[f]; t = time.time(); o = enlarge(net, l); dt = time.time() - t; z = cv2.resize(l, (2160, 3840), interpolation=cv2.INTER_LANCZOS4); s = slice(600, 1500), slice(500, 1500); print(f, "steps", i, "PSNR face: plain %.2f, learned %.2f dB, %.1f s per frame" % (ps(z[s], h[s]), ps(o[s], h[s]), dt)); cv2.imwrite(f"{K}/n4/cmp_{f}.png", np.hstack([v[700:1500, 700:1400] for v in (z, o, h)]))
