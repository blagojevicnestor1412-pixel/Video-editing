import sys, numpy as np
from PIL import Image
from scipy.optimize import minimize
sys.path.insert(0, '.')
from geometry import sd_ring

im = np.asarray(Image.open(sys.argv[1]).convert('L')).astype(np.float64) / 255
H, W = im.shape
ss = 4
ys, xs = (np.mgrid[0:H*ss, 0:W*ss] + 0.5) / ss

def render(p):
    cx, cy, ho, ro, to, hi, ri, ti = p
    px, py = xs - cx, ys - cy
    d = np.minimum(sd_ring(px, py, ho, ro, to), sd_ring(px, py, hi, max(ri, 0), ti))
    cov = (d < 0).astype(np.float64)
    return cov.reshape(H, ss, W, ss).mean(axis=(1, 3))

def loss(p):
    return np.mean((render(p) - im) ** 2)

p0 = [100.0, 100.0, 52.53, 24.9, 10.57, 25.33, 1.9, 10.25]
print('initial', loss(p0))
res = minimize(loss, p0, method='Nelder-Mead', options=dict(maxiter=1500, xatol=1e-3, fatol=1e-9))
print('fit', res.fun, np.round(res.x, 3))
r = render(res.x)
print('max abs err', np.abs(r - im).max(), 'mean abs err', np.abs(r - im).mean())
