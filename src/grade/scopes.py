"""Scopes + QC numbers for display-referred Rec.709 frames (PNG, full range).

    python3 scopes.py OUT.png IMG [IMG ...]      -> scope sheet + stats (stdout)

Per image: luma waveform, RGB parade, vectorscope (Cb/Cr, with 75% targets
and skin line), luma histogram, saturation histogram; plus the palette hue
targets drawn on the vectorscope. Stats: black/white clipping, legal-range
(16-235) excursion after YCbCr conversion, OkLCh hue/chroma distribution of
foliage compared with the reference palette.
"""
import sys, json, numpy as np, cv2
import colorsci as cs

PALETTE = ['#EAC16E', '#F8DB88', '#A5B653', '#52974C', '#B7D650', '#CBA300', '#738B22', '#A4DC91']
KR, KB = 0.2126, 0.0722


def ycc(rgb):
    y = rgb @ np.array([KR, 1 - KR - KB, KB])
    cb = (rgb[..., 2] - y) / (2 * (1 - KB)); cr = (rgb[..., 0] - y) / (2 * (1 - KR))
    return y, cb, cr


def waveform(ch, H=256, W=512):
    h, w = ch.shape
    xs = (np.arange(w) * W // w)
    img = np.zeros((H, W), np.float32)
    v = np.clip((ch * (H - 1)).astype(int), 0, H - 1)
    np.add.at(img, (H - 1 - v, np.broadcast_to(xs, ch.shape)), 1)
    return np.clip(np.log1p(img) / np.log1p(img.max() * 0.6 + 1), 0, 1)


def scope_sheet(rgb):
    y, cb, cr = ycc(rgb)
    wf = waveform(y)
    wf_img = cv2.cvtColor((wf * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
    par = []
    for c, col in zip((0, 1, 2), ((0, 0, 255), (0, 255, 0), (255, 0, 0))):
        w = waveform(rgb[..., c], 256, 256)
        par.append((w[..., None] * np.array(col, np.float32)).astype(np.uint8))
    par = np.hstack(par)[:, ::1]
    par = cv2.resize(par, (512, 256))
    for im in (wf_img, par):
        for lv in (0.1, 0.5, 0.9):
            cv2.line(im, (0, int(255 - lv * 255)), (511, int(255 - lv * 255)), (60, 60, 60), 1)
    # vectorscope (x = Cb, y = -Cr), 2x gain
    S = 256; vs = np.zeros((S, S), np.float32)
    g = 1.5
    xi = np.clip(((cb * g + 0.5) * (S - 1)).astype(int), 0, S - 1)
    yi = np.clip(((-cr * g + 0.5) * (S - 1)).astype(int), 0, S - 1)
    np.add.at(vs, (yi.ravel(), xi.ravel()), 1)
    vs = np.clip(np.log1p(vs) / np.log1p(vs.max() * 0.5 + 1), 0, 1)
    vsi = cv2.cvtColor((vs * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
    cv2.circle(vsi, (S // 2, S // 2), int(0.25 * g * S), (50, 50, 50), 1)
    cv2.line(vsi, (S // 2, 0), (S // 2, S), (40, 40, 40)); cv2.line(vsi, (0, S // 2), (S, S // 2), (40, 40, 40))
    # skin line (approx 123 deg) and palette targets
    for hx in PALETTE:
        c = np.array([int(hx[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255
        _, b_, r_ = ycc(c[None, None])
        px = int((b_[0, 0] * g + 0.5) * (S - 1)); py = int((-r_[0, 0] * g + 0.5) * (S - 1))
        cv2.circle(vsi, (px, py), 4, tuple(int(v * 255) for v in c[::-1]), -1)
    ang = np.radians(123)
    cv2.line(vsi, (S // 2, S // 2), (int(S / 2 + np.cos(ang) * S / 2), int(S / 2 - np.sin(ang) * S / 2)), (40, 70, 110), 1)
    vsi = cv2.resize(vsi, (256, 256))
    # histograms
    def hist(v, col):
        h = np.histogram(v, 128, (0, 1))[0].astype(np.float32); h /= h.max() + 1e-6
        im = np.zeros((128, 256, 3), np.uint8)
        for i, hv in enumerate(h):
            cv2.line(im, (2 * i, 127), (2 * i, 127 - int(hv * 120)), col, 2)
        return im
    sat = np.max(rgb, -1) - np.min(rgb, -1)
    hs = np.vstack([hist(y, (220, 220, 220)), hist(sat, (60, 200, 230))])
    return np.hstack([wf_img, par, vsi, hs])


def stats(rgb):
    y, cb, cr = ycc(rgb)
    Y8 = 16 + 219 * y
    lab = cs.ap1_to_oklab(cs.mat(np.power(np.clip(rgb, 0, 1), 2.4).astype(np.float32), cs.M_709_AP1))
    C = np.hypot(lab[..., 1], lab[..., 2]); h = np.degrees(np.arctan2(lab[..., 2], lab[..., 1])) % 360
    col = C > 0.03
    w = C[col]
    hh = h[col]
    def wq(q):
        o = np.argsort(hh); cw = np.cumsum(w[o]); return float(hh[o][np.searchsorted(cw, q * cw[-1])])
    return {
        'clip_black_%': float((rgb.min(-1) <= 0.5 / 255).mean() * 100),
        'clip_white_%': float((rgb.max(-1) >= 254.5 / 255).mean() * 100),
        'luma_p1_p50_p99': [round(float(np.percentile(y, q)), 3) for q in (1, 50, 99)],
        'Y_codes_min_max': [round(float(Y8.min()), 1), round(float(Y8.max()), 1)],
        'chroma_p50_p99': [round(float(np.percentile(C, q)), 4) for q in (50, 99)],
        'hue_p10_p50_p90 (C>0.03)': [round(wq(q), 1) for q in (0.1, 0.5, 0.9)],
        'share_hue_<100 (golden)': round(float(w[hh < 100].sum() / w.sum()), 3),
        'share_hue_100_130 (olive/yellow-green)': round(float(w[(hh >= 100) & (hh < 130)].sum() / w.sum()), 3),
        'share_hue_130_160 (forest)': round(float(w[(hh >= 130) & (hh < 160)].sum() / w.sum()), 3),
        'share_hue_>160 (cyan/teal)': round(float(w[hh >= 160].sum() / w.sum()), 3),
    }


if __name__ == '__main__':
    out = sys.argv[1]; rows = []
    for p in sys.argv[2:]:
        rgb = cv2.imread(p)[..., ::-1].astype(np.float32) / 255
        rows.append(scope_sheet(rgb))
        print(p, json.dumps(stats(rgb)))
    cv2.imwrite(out, np.vstack(rows))
