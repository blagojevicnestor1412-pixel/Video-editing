"""Colour science for the forest grade (all float32, scene-linear inside).

Input   : 8-bit YCbCr (BT.709 matrix, legal range) carrying Sony S-Log3 code
          values in S-Gamut3.Cine primaries (verified in analysis.py).
Working : ACEScg (AP1, linear) for light/colour maths, ACEScct for grading
          controls (contrast, wheels), OkLab/OkLCh for hue-selective work.
Output  : Rec.709 primaries, BT.1886 (gamma 2.4) display encoding, through a
          custom tone scale with toe/shoulder and gamut compression.
"""
import numpy as np
import colour

F32 = np.float32

# ------------------------------------------------------------------ input
def ycbcr_to_rgb_legal(Y, Cb, Cr):
    """8-bit legal YCbCr -> legal-normalised R'G'B' (0 = code 16, 1 = 235),
    BT.709 matrix. No clipping: log footage can sit outside 0..1."""
    y = (Y.astype(F32) - 16.0) / 219.0
    cb = (Cb.astype(F32) - 128.0) / 224.0
    cr = (Cr.astype(F32) - 128.0) / 224.0
    r = y + 1.5748 * cr
    g = y - 0.187324 * cb - 0.468124 * cr
    b = y + 1.8556 * cb
    return np.stack([r, g, b], -1)


def legal_to_cv(x):
    """Legal-normalised value -> S-Log3 normalised code value (CV/1023).
    S-Log3 code values are written as-is into the 10-bit word (black 95,
    18% grey 420), so code = 64 + 876 * legal."""
    return (64.0 + 876.0 * x) / 1023.0


def slog3_decode(v):
    """S-Log3 normalised code value -> scene-linear reflection (0.18 grey)."""
    c = v * 1023.0
    hi = np.power(10.0, (c - 420.0) / 261.5) * 0.19 - 0.01
    lo = (c - 95.0) * 0.01125 / (171.2102946929 - 95.0)
    return np.where(c >= 171.2102946929, hi, lo).astype(F32)


def slog3_encode(x):
    x = np.asarray(x, F32)
    hi = (420.0 + np.log10(np.maximum(x + 0.01, 1e-6) / 0.19) * 261.5) / 1023.0
    lo = (x * (171.2102946929 - 95.0) / 0.01125 + 95.0) / 1023.0
    return np.where(x >= 0.01125, hi, lo).astype(F32)


def M(src, dst, cat='Bradford'):
    return colour.matrix_RGB_to_RGB(colour.RGB_COLOURSPACES[src], colour.RGB_COLOURSPACES[dst],
                                    chromatic_adaptation_transform=cat).astype(F32)


M_SG3C_AP1 = M('S-Gamut3.Cine', 'ACEScg')
M_SG3_AP1 = M('S-Gamut3', 'ACEScg')
M_709_AP1 = M('ITU-R BT.709', 'ACEScg')
M_AP1_709 = M('ACEScg', 'ITU-R BT.709')
M_AP1_XYZ = colour.RGB_COLOURSPACES['ACEScg'].matrix_RGB_to_XYZ.astype(F32)
M_XYZ_AP1 = colour.RGB_COLOURSPACES['ACEScg'].matrix_XYZ_to_RGB.astype(F32)
AP1_Y = M_AP1_XYZ[1]                      # luminance weights in AP1


def mat(img, m):
    return np.einsum('...c,dc->...d', img, m, optimize=True).astype(F32)


def luminance(ap1):
    return (ap1 @ AP1_Y).astype(F32)


# ----------------------------------------------------------------- ACEScct
_A, _B = 10.5402377416545, 0.0729055341958355
def to_cct(x):
    x = np.asarray(x, F32)
    return np.where(x <= 0.0078125, _A * x + _B,
                    (np.log2(np.maximum(x, 1e-10)) + 9.72) / 17.52).astype(F32)


def from_cct(y):
    y = np.asarray(y, F32)
    return np.where(y <= 0.155251141552511, (y - _B) / _A,
                    np.power(2.0, y * 17.52 - 9.72)).astype(F32)


CCT_GREY = float(to_cct(F32(0.18)))       # 0.4136


# ------------------------------------------------------------------ OkLab
_M1 = np.array([[0.8189330101, 0.3618667424, -0.1288597137],
                [0.0329845436, 0.9293118715, 0.0361456387],
                [0.0482003018, 0.2643662691, 0.6338517070]], F32)
_M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468],
                [1.9779984951, -2.4285922050, 0.4505937099],
                [0.0259040371, 0.7827717662, -0.8086757660]], F32)
# OkLab is defined against D65 XYZ; ACEScg white is ~D60, adapt first
_M_AP1_XYZ65 = (colour.adaptation.matrix_chromatic_adaptation_VonKries(
    colour.xy_to_XYZ(colour.RGB_COLOURSPACES['ACEScg'].whitepoint),
    colour.xy_to_XYZ(colour.CCS_ILLUMINANTS['CIE 1931 2 Degree Standard Observer']['D65']),
    'Bradford') @ M_AP1_XYZ).astype(F32)
_M_AP1_LMS = (_M1 @ _M_AP1_XYZ65).astype(F32)
_M_LMS_AP1 = np.linalg.inv(_M_AP1_LMS).astype(F32)
_M2i = np.linalg.inv(_M2).astype(F32)


def ap1_to_oklab(x):
    lms = mat(x, _M_AP1_LMS)
    lms = np.cbrt(lms)
    return mat(lms, _M2)


def oklab_to_ap1(lab):
    lms = mat(lab, _M2i)
    return mat(lms * lms * lms, _M_LMS_AP1)


def hex_to_oklch(h):
    rgb = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], F32) / 255
    lin = colour.models.eotf_sRGB(rgb).astype(F32)
    lab = ap1_to_oklab(mat(lin[None], M_709_AP1))[0]
    return float(lab[0]), float(np.hypot(lab[1], lab[2])), float(np.degrees(np.arctan2(lab[2], lab[1])) % 360)


# ------------------------------------------------------- white balance (CAT)
def wb_matrix(temp_k, tint):
    """Von Kries (CAT02) adaptation in AP1: treat 'temp_k/tint' as the scene
    white (tint = Duv * 1000, + is green) and adapt it to the working white
    (ACES ~D60), which the output matrix renders as display neutral."""
    def xy(T, duv):
        return colour.XYZ_to_xy(colour.temperature.CCT_to_XYZ_Ohno2013(np.array([T, duv])))
    src = colour.xy_to_XYZ(xy(temp_k, tint / 1000.0))
    dst = colour.xy_to_XYZ(colour.RGB_COLOURSPACES['ACEScg'].whitepoint)
    cat = colour.adaptation.matrix_chromatic_adaptation_VonKries(src, dst, 'CAT02')
    return (M_XYZ_AP1 @ cat @ M_AP1_XYZ).astype(F32)


# --------------------------------------------------------- display transform
def tonescale(x, grey_out=0.11, peak=1.0, contrast=1.18, toe=0.008):
    """Scene-linear -> display-linear. Hill/Michaelis-Menten curve with a
    power for midtone contrast and a quadratic toe (flare) so blacks are deep
    but not crushed; asymptotic shoulder gives a soft highlight roll-off."""
    p = contrast
    # solve s so 0.18 -> grey_out (before toe)
    g = grey_out + toe                      # approx compensation for toe
    s = 0.18 * ((peak / g) ** (1.0 / p) - 1.0)
    y = peak * np.power(np.maximum(x, 0) / (np.maximum(x, 0) + s), p)
    return (y * y / (y + toe)).astype(F32)


def gamut_compress(rgb, thr=(0.82, 0.86, 0.84), lim=(1.15, 1.25, 1.12), power=1.2):
    """ACES-RGC style: compress distance from achromatic into gamut."""
    ach = np.max(rgb, -1, keepdims=True)
    d = np.where(ach != 0, (ach - rgb) / np.maximum(np.abs(ach), 1e-6), 0)
    thr = np.array(thr, F32); lim = np.array(lim, F32)
    sc = (lim - thr) / np.power(np.power((1 - thr) / (lim - thr), -power) - 1, 1 / power)
    nd = d - thr
    cd = np.where(d < thr, d, thr + sc * nd / np.power(1 + np.power(np.maximum(nd, 0) / sc, power), 1 / power))
    return (ach - cd * np.abs(ach)).astype(F32)


def drt(ap1, cfg):
    """AP1 scene-linear -> Rec.709 display code values (gamma 2.4, 0..1).
    Blend of a hue-preserving (norm based) and a per-channel tone scale: the
    per-channel part gives the natural, film-like highlight desaturation."""
    rgb = mat(ap1, M_AP1_709)
    rgb = gamut_compress(rgb)
    rgb = np.maximum(rgb, 0)
    ts = lambda v: tonescale(v, cfg['grey_out'], cfg['peak'], cfg['contrast'], cfg['toe'])
    per = ts(rgb)
    nrm = np.max(rgb, -1, keepdims=True)
    hue = rgb * (ts(nrm) / np.maximum(nrm, 1e-6))
    w = cfg['per_channel']
    out = hue * (1 - w) + per * w
    out = np.clip(out, 0, 1)
    return np.power(out, 1 / 2.4).astype(F32)


def display_to_ycbcr(rgb):
    """Rec.709 display R'G'B' (0..1 float) -> legal YCbCr float (8-bit scale)."""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    cb = (b - y) / 1.8556
    cr = (r - y) / 1.5748
    return 16 + 219 * y, 128 + 224 * cb, 128 + 224 * cr
