"""Zajednicke funkcije za kolor: 'flat/log' izgled (PRE) i cinematic grade (POSLE)."""
import numpy as np

def to_f(im):
    return np.asarray(im, dtype=np.float32) / 255.0

def to_u8(a):
    return (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)

def luma(a):
    return a[..., 0] * 0.2126 + a[..., 1] * 0.7152 + a[..., 2] * 0.0722

def flat(a):
    """simulira neobradjen LOG snimak: podignute crne, niski kontrast, manje saturacije"""
    l = luma(a)[..., None]
    a = l + (a - l) * 0.55
    return 0.16 + a * 0.62

def cinematic(a, amount=1.0):
    """teal & orange + S-kriva + blagi fade crnih + vinjeta"""
    l = luma(a)[..., None]
    sat = l + (a - l) * 1.28
    # S kriva
    x = np.clip(sat, 0, 1)
    s = x * x * (3 - 2 * x)
    c = (x * 0.35 + s * 0.65) * 1.07
    # split toning: senke teal, svetla narandzasta
    lw = np.clip(luma(c), 0, 1)[..., None]
    shadow = np.array([0.0, 0.05, 0.09], np.float32)
    high = np.array([0.07, 0.025, -0.05], np.float32)
    c = c + shadow * (1 - lw) ** 2 + high * lw ** 2
    c = 0.025 + c * 0.975
    h, w = c.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    vig = 1 - 0.28 * np.clip(r - 0.45, 0, 1) ** 1.6
    c = c * vig[..., None]
    return a + (np.clip(c, 0, 1) - a) * amount
