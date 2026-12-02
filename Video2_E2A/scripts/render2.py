import sys, os, math, subprocess
import numpy as np, cv2, skia
import engine as E
from engine import *

T_TOTAL = 56.60
RED = (226, 92, 74)
GREEN = (140, 210, 150)

def src_t(t):
    for s in E.EDL:
        if s['out_in'] - 1e-6 <= t < s['out_out'] + 1e-6:
            return s['src_in'] + (t - s['out_in'])
    s = E.EDL[-1]; return s['src_out'] + (t - s['out_out'])

def angle(t):
    st = src_t(t)
    return 'A' if sum(c <= st for c in E.CUTS) % 2 == 0 else 'B'

# framing presets per camera
def shot(t, look='neutral', push=0.0, blur=0.0, matte=False):
    a = angle(t)
    if a == 'A':  # wide frontal, subject centred, head ~ (0.52, 0.19)
        P = {'neutral': (1.06, (0.52, 0.42), (960, 470)),
             'punch': (1.42, (0.52, 0.30), (960, 400)),
             'right': (1.22, (0.52, 0.36), (1290, 470)),
             'left': (1.22, (0.52, 0.36), (630, 470))}[look]
    else:         # side close-up, head ~ (0.45, 0.25)
        P = {'neutral': (1.0, (0.5, 0.5), (960, 540)),
             'punch': (1.22, (0.48, 0.34), (940, 400)),
             'right': (1.08, (0.50, 0.45), (1180, 500)),
             'left': (1.08, (0.50, 0.45), (820, 500))}[look]
    sc, an, o = P
    return speaker(t, sc * (1 + push), an, o, blur=blur, matte=matte)

def scrim(img, side='left', k=0.62, start=0.55):
    # depth-of-field text panel: blur + darken toward the text side
    x = np.arange(W, dtype=np.float32) / W
    st = start + 0.08
    g = np.clip((st - x) / st, 0, 1) if side == 'left' else np.clip((x - (1 - st)) / st, 0, 1)
    g = (g ** 0.9)[None, :, None]
    sm = cv2.resize(img, (W // 8, H // 8), interpolation=cv2.INTER_AREA)
    sm = cv2.resize(cv2.GaussianBlur(sm, (0, 0), 3.5), (W, H), interpolation=cv2.INTER_LINEAR)
    l = sm.mean(axis=2, keepdims=True)
    sm = (l + (sm - l) * 0.55) * 0.30
    return img * (1 - g) + sm * g

def plate(t, dim=0.40, blur=34):
    b, _ = shot(t, 'neutral', blur=blur)
    return b * dim

def counter_text(v, fmt):
    return fmt.format(v)

def caps(specs):
    E.CAPS = [(a, b, caption_words(s, a, b)) for a, b, s in specs]

CAPTIONS = [
    (9.30, 10.30, 'And the *best *part is,'),
    (17.03, 18.72, 'Sounds like a *dream *come *true, right?'),
    (18.72, 19.75, 'Well, for *me it was.'),
    (20.50, 22.10, 'growing to this level|hasn\'t been all'),
    (28.30, 30.20, 'the amount of *obstacles'),
    (30.20, 31.20, 'I encountered *every *day'),
    (33.18, 35.34, 'was driving me|*absolutely *nuts.'),
    (40.81, 41.51, 'And guess *what?'),
    (43.18, 44.90, 'I literally had *no *system'),
]
caps(CAPTIONS)

def bezier_path(pts, gx, gy, gw, gh):
    pa = skia.Path(); pa.moveTo(gx + gw * pts[0][0], gy + gh * pts[0][1])
    for i in range(1, len(pts)):
        x0, y0 = gx + gw * pts[i-1][0], gy + gh * pts[i-1][1]; x1, y1 = gx + gw * pts[i][0], gy + gh * pts[i][1]
        pa.cubicTo((x0 + x1) / 2, y0, (x0 + x1) / 2, y1, x1, y1)
    return pa

def grad_fill(cv, seg, pos, gy, gh, gx, c, a):
    fill = skia.Path(seg); fill.lineTo(pos.x(), gy + gh); fill.lineTo(gx, gy + gh); fill.close()
    pp = skia.Paint(AntiAlias=True)
    pp.setShader(skia.GradientShader.MakeLinear([skia.Point(0, gy), skia.Point(0, gy + gh)], [ci(c, 0.26 * a), ci(c, 0)]))
    cv.drawPath(fill, pp)

def chip(cv, x, y, text, c_border, a, f=None, align='c', fill=(22, 22, 22)):
    f = f or font('mono', 22)
    w = text_w(text, f, 3) + 48
    if align == 'c': x -= w / 2
    rrect(cv, x, y, w, 52, 26, fill, 0.92 * a)
    rrect(cv, x, y, w, 52, 26, c_border, 0.8 * a, stroke=1.4)
    draw_text(cv, text, x + 24, y + 34, f, BONE, a, track=3)
    return w

def check(cv, x, y, s, c, a, p):
    pa = skia.Path(); pa.moveTo(x - s * .45, y); pa.lineTo(x - s * .12, y + s * .32); pa.lineTo(x + s * .5, y - s * .36)
    cv.drawPath(trim_path(pa, 0, max(0.001, p)), paint(c, a, stroke=4))

def house(cv, x, y, s, c, a, p=1.0, st=3.0):
    pa = skia.Path()
    pa.moveTo(x - s * .5, y - s * .05); pa.lineTo(x, y - s * .5); pa.lineTo(x + s * .5, y - s * .05)
    pa.moveTo(x - s * .38, y - s * .15); pa.lineTo(x - s * .38, y + s * .42); pa.lineTo(x + s * .38, y + s * .42); pa.lineTo(x + s * .38, y - s * .15)
    pa.moveTo(x - s * .1, y + s * .42); pa.lineTo(x - s * .1, y + s * .12); pa.lineTo(x + s * .1, y + s * .12); pa.lineTo(x + s * .1, y + s * .42)
    cv.drawPath(trim_path(pa, 0, max(0.001, p)), paint(c, a, stroke=st))

def moon(cv, x, y, s, c, a, p=1.0):
    pa = skia.Path(); pa.addCircle(x, y, s * .4)
    cut = skia.Path(); cut.addCircle(x + s * .2, y - s * .14, s * .34)
    m = skia.Op(pa, cut, skia.PathOp.kDifference_PathOp)
    cv.drawPath(trim_path(m, 0, max(0.001, p)), paint(c, a, stroke=2.8))

def tie(cv, x, y, s, c, a, p=1.0):
    pa = skia.Path()
    # collar
    pa.moveTo(x - s * .34, y - s * .50); pa.lineTo(x - s * .12, y - s * .36); pa.moveTo(x + s * .34, y - s * .50); pa.lineTo(x + s * .12, y - s * .36)
    # knot
    pa.moveTo(x - s * .12, y - s * .44); pa.lineTo(x + s * .12, y - s * .44); pa.lineTo(x + s * .08, y - s * .26); pa.lineTo(x - s * .08, y - s * .26); pa.close()
    # blade
    pa.moveTo(x - s * .08, y - s * .26); pa.lineTo(x - s * .19, y + s * .34); pa.lineTo(x, y + s * .52); pa.lineTo(x + s * .19, y + s * .34); pa.lineTo(x + s * .08, y - s * .26)
    cv.drawPath(trim_path(pa, 0, max(0.001, p)), paint(c, a, stroke=2.8))

def node_card(cv, x, y, w, h, title, sub, a, hl=0.0):
    glass_card(cv, x, y, w, h, a, hl)
    draw_text(cv, sub, x + w / 2, y + 60, font('mono', 18), GOLD if hl > .5 else MUTE, a, track=4, align='c')
    draw_text(cv, title, x + w / 2, y + h / 2 + 34, font('serif', 84), BONE, a, align='c')

# ======================================================================
def frame(t, Lb, Lf):
    Lb.clear(); Lf.clear()
    cb, cf = Lb.c, Lf.c
    base = None; matte = None; vig = 1.0; bloom = 0.0; shake = (0, 0)

    # ---- 0  HOOK: 12 months ------------------------------------------------
    if t < 1.37:
        base, _ = shot(t, 'right', push=0.05 * eio_cubic(prog(t, 0, 1.37)))
        base = scrim(base, 'left', 0.72, 0.62)
        draw_text(cf, 'OVER THE LAST', 150, 330, font('mono', 26), GOLD, eo_expo(prog(t, 0.0, 0.25)), track=7)
        n = int(round(lerp(1, 12, eo_cubic(prog(t, 0.25, 0.80)))))
        q = eo_expo(prog(t, 0.2, 0.45))
        draw_text(cf, '%d' % n, 140, 610, font('serif', 300), BONE, q)
        reveal_text(cf, 'months', 150 + font('serif', 300).measureText('12') + 30, 610, font('serif_i', 170), BONE, prog(t, 0.92, 1.30), stagger=0.06)
        # month ticks
        mons = 'JFMAMJJASOND'
        for i, m in enumerate(mons):
            p = eo_expo(prog(t, 0.25 + i * 0.045, 0.45 + i * 0.045))
            x = 160 + i * 52
            rrect(cf, x, 690, 40, 8, 4, GOLD if p > 0.5 else (70, 68, 64), max(p, 0.25))
            draw_text(cf, m, x + 20, 740, font('mono', 18), MUTE, p, align='c')
        fb = 1 - eo_cubic(prog(t, 0, 0.15))
        if fb > 0: rrect(cf, -10, -10, W + 20, H + 20, 0, (0, 0, 0), fb)

    # ---- 1  12,000 products from eBay.com -----------------------------------
    elif t < 5.21:
        lt = t - 1.37
        base = ink((0.5, 0.5), 0.12)
        out_p = eio_cubic(prog(t, 4.98, 5.21))
        # product field: iso boxes popping in a grid (parallax)
        cols, rows = 14, 6
        k = 0
        for r in range(rows):
            for c_ in range(cols):
                k += 1
                h = (k * 2654435761) % 1000 / 1000
                t0 = 1.38 + h * 1.9
                p = prog(t, t0, t0 + 0.35)
                if p <= 0: continue
                x = 90 + c_ * 135 + (r % 2) * 67 - lt * 14
                y = 170 + r * 145 + lt * 4
                d = abs(x - 960) / 960 * 0.6 + abs(y - 540) / 540 * 0.4
                al = eo_cubic(p) * (0.12 + 0.30 * d) * (1 - out_p)
                iso_block(cf, x, y + (1 - eo_back(p, 1.5)) * -40, 54, 54, 34, (64, 62, 58), al)
        # central scrim card behind numbers
        cf.drawRect(skia.Rect(0, 0, W, H), paint((11, 11, 12), 0.0))
        cf.drawOval(skia.Rect(420, 280, 1500, 820), paint((11, 11, 12), 0.85 * (1 - out_p), blur=60))
        cf.save(); s = 1 + out_p * 0.6; cf.translate(960, 540); cf.scale(s, s); cf.translate(-960, -540)
        al = 1 - out_p
        draw_text(cf, "I'VE PURCHASED MORE THAN", 960, 360, font('mono', 26), MUTE, eo_expo(prog(t, 1.37, 1.62)) * al, track=7, align='c')
        v = int(round(12000 * eo_quint(prog(t, 2.25, 3.25)) / 10) * 10)
        q = eo_expo(prog(t, 2.2, 2.45))
        draw_text(cf, '{:,}'.format(v), 960, 600, font('serif', 270), BONE, q * al, align='c')
        reveal_text(cf, 'physical products', 960, 700, font('serif_i', 92), GOLD, prog(t, 3.15, 3.75), a=al, align='c', stagger=0.03)
        # browser url chip
        bq = eo_expo(prog(t, 4.20, 4.50))
        if bq > 0:
            x, y = 960 - 260, 780 + (1 - bq) * 30
            rrect(cf, x, y, 520, 70, 35, (24, 24, 24), 0.95 * bq * al)
            rrect(cf, x, y, 520, 70, 35, (110, 106, 100), 0.6 * bq * al, stroke=1.3)
            for i, cc in enumerate(((236, 106, 94), (240, 190, 80), (110, 200, 120))):
                cf.drawCircle(x + 36 + i * 22, y + 35, 6, paint(cc, 0.8 * bq * al))
            url = 'ebay.com'[:int(cl(prog(t, 4.30, 4.75)) * 8 + 0.999)]
            draw_text(cf, url, x + 120, y + 46, font('mono', 30), BONE, bq * al, track=1)
            if int(t * 4) % 2 == 0: cf.drawRect(skia.Rect(x + 122 + text_w(url, font('mono', 30), 1), y + 20, x + 125 + text_w(url, font('mono', 30), 1), y + 52), paint(GOLD, bq * al))
        cf.restore()
        if out_p > 0: base = base * (1 - out_p) + plate(t) * out_p

    # ---- 2  eBay -> Amazon, six figures --------------------------------------
    elif t < 9.28:
        lt = t - 5.21
        rk = eo_cubic(prog(t, 9.06, 9.28))
        base = plate(t, lerp(0.40, 1.0, rk), 34 * (1 - rk)) if rk > 0 else plate(t)
        al = 1 - rk
        cam = lt * 9
        stage2 = eio_cubic(prog(t, 7.30, 7.75))  # flow moves up, money comes in
        cf.save(); cf.translate(-cam, -stage2 * 190)
        a1 = eo_expo(prog(t, 5.25, 5.75)) * al
        a2 = eo_expo(prog(t, 6.35, 6.85)) * al
        sc2 = lerp(1, 0.78, stage2)
        cf.save(); cf.translate(960 + cam, 520); cf.scale(sc2, sc2); cf.translate(-960 - cam, -520)
        node_card(cf, 250, 360, 440, 300, 'eBay', 'BUY', a1, inout(t, 5.3, 6.4, 0.2, 0.3))
        node_card(cf, 1230, 360, 440, 300, 'Amazon', 'RESELL', a2, eo_cubic(prog(t, 6.45, 6.8)))
        # arc
        arc = skia.Path(); arc.moveTo(700, 470); arc.cubicTo(860, 330, 1060, 330, 1220, 470)
        ap = eio_cubic(prog(t, 5.80, 6.50))
        if ap > 0:
            cf.drawPath(trim_path(arc, 0, ap), paint(MUTE, 0.7 * al, stroke=2))
            pm = skia.PathMeasure(arc, False)
            for j in range(5):
                q = ((t - 5.9) * 0.55 + j * 0.2) % 1.0
                if q > ap: continue
                pos, tan = pm.getPosTan(pm.getLength() * q)
                iso_block(cf, pos.x(), pos.y() + 8, 30, 30, 20, GOLD, al * 0.9 * math.sin(math.pi * q))
            if ap >= 1:
                pos, tan = pm.getPosTan(pm.getLength())
                draw_text(cf, '→', 1196, 482, font('mono', 40), MUTE, al)
        cf.restore(); cf.restore()
        # profit block
        if stage2 > 0:
            v = int(round(100000 * eo_quint(prog(t, 7.40, 8.30)) / 100) * 100)
            draw_text(cf, 'MORE THAN SIX FIGURES', 960, 650, font('mono', 26), MUTE, stage2 * al, track=7, align='c')
            draw_text(cf, '$' + '{:,}'.format(v) + ('+' if v >= 100000 else ''), 960, 860, font('serif', 230), BONE, stage2 * al, align='c')
            sq = eo_back(prog(t, 8.45, 8.80), 2.0)
            if sq > 0:
                cf.save(); cf.translate(1560, 650); cf.rotate(-8); cf.scale(sq, sq)
                rrect(cf, -150, -40, 300, 80, 12, GOLD, 0.95 * al)
                draw_text(cf, 'PURE PROFIT', 0, 12, font('sans_sb', 34), INK, al, track=3, align='c')
                cf.restore()

    # ---- 3  best part -----------------------------------------------------
    elif t < 10.28:
        base, _ = shot(t, 'punch', push=0.04 * prog(t, 9.28, 10.28))
        draw_captions(cf, t, y=960)

    # ---- 4  from home / pajamas / Sunday best ------------------------------
    elif t < 15.15:
        if t < 11.75:
            base, _ = shot(t, 'right', push=0.03 * prog(t, 10.28, 11.75))
            base = scrim(base, 'left', 0.7, 0.6)
            hp = eio_cubic(prog(t, 10.45, 11.15))
            house(cf, 300, 420, 260, GOLD, 1, hp, 3.6)
            draw_text(cf, "I'VE DONE IT ALL", 160, 640, font('mono', 24), MUTE, eo_expo(prog(t, 10.40, 10.7)), track=7)
            reveal_text(cf, 'from home.', 150, 770, font('serif', 150), BONE, prog(t, 10.98, 11.45), stagger=0.04)
            out = eio_cubic(prog(t, 11.55, 11.75))
            if out > 0: base = base * (1 - out) + plate(t) * out
        else:
            base = plate(t)
            cam = (t - 11.75) * 8
            draw_text(cf, 'SOMETIMES…', 960 - cam * .4, 230, font('mono', 24), MUTE, eo_expo(prog(t, 11.8, 12.1)), track=7, align='c')
            for i, (t0, ta, lab, ic) in enumerate(((11.80, 12.50, 'pajamas', 'moon'), (12.0, 14.40, 'Sunday best', 'tie'))):
                p = prog(t, t0, t0 + 0.55)
                if p <= 0: continue
                e = eo_expo(p)
                act = eo_cubic(prog(t, ta - 0.1, ta + 0.25)) if (i == 0 and t < 13.3) or (i == 1) else 0
                was = eo_cubic(prog(t, 13.3, 13.6)) if i == 0 else 0
                x = 370 + i * 640 - cam * (1 + i * 0.15); y = 310 + (1 - e) * 120 - act * 18
                a = e * (1 - 0.4 * was)
                glass_card(cf, x, y, 540, 480, a, act * (1 - was))
                icp = eio_cubic(prog(t, t0 + 0.15, t0 + 0.8))
                cf.drawCircle(x + 270, y + 190, 96, paint(GOLD if act > .5 else (110, 106, 100), (0.3 + 0.5 * act) * a, stroke=1.4))
                (moon if ic == 'moon' else tie)(cf, x + 270, y + 190, 130, BONE, a, icp)
                draw_text(cf, lab, x + 270, y + 400, font('serif', 84), BONE, a, align='c')
                draw_text(cf, '0%d' % (i + 1), x + 40, y + 60, font('mono', 20), GOLD if act > .5 else MUTE, a, track=3)
            # 'or' divider
            dq = eo_expo(prog(t, 13.35, 13.6))
            draw_text(cf, 'OR', 960 - cam * 1.07, 560, font('mono', 22), GOLD, dq, track=6, align='c')


    # ---- 5  the choice was mine (side cam, text behind) --------------------
    elif t < 16.95:
        base, matte = shot(t, 'neutral', push=0.05 * eio_cubic(prog(t, 15.15, 16.95)), matte=True)
        base = base * 0.85
        draw_text(cb, 'THE POINT IS,', 1820, 190, font('mono', 26), BONE, eo_expo(prog(t, 15.4, 15.8)), track=7, align='r')
        draw_text(cb, 'THE CHOICE WAS', 1820, 232, font('mono', 26), BONE, eo_expo(prog(t, 15.9, 16.3)), track=7, align='r')
        p = prog(t, 16.50, 16.85)
        if p > 0:
            cb.save(); s = lerp(1.15, 1.0, eo_expo(p)); cb.translate(1830, 470); cb.scale(s, s)
            draw_text(cb, 'mine.', 0, 0, font('serif_i', 300), GOLD, eo_cubic(p), align='r', blur=(1 - eo_expo(p)) * 10)
            cb.restore()

    # ---- 6  dream come true ------------------------------------------------
    elif t < 18.72:
        base, _ = shot(t, 'neutral', push=0.10 * eio_cubic(prog(t, 16.95, 18.72)))
        bloom = 0.35 * inout(t, 17.55, 18.72, 0.4, 0.3, eo_cubic, eo_cubic)
        draw_captions(cf, t, y=965)

    # ---- 7  well, for me it was --------------------------------------------
    elif t < 19.75:
        base, _ = shot(t, 'punch')
        draw_captions(cf, t, y=965)

    # ---- 8  However, --------------------------------------------------------
    elif t < 20.45:
        b2, _ = shot(t, 'punch')
        l = b2.mean(axis=2, keepdims=True)
        base = (l * 0.25 + b2 * 0.0) * 1.0
        vig = 0.7
        q = eo_expo(prog(t, 19.78, 19.98))
        cf.save(); s = lerp(1.1, 1.0, q); cf.translate(960, 600); cf.scale(s, s)
        draw_text(cf, 'However,', 0, 0, font('serif_i', 260), BONE, q, align='c')
        cf.restore()
        line(cf, 760, 680, 1160, 680, RED, 0.9 * q, 2, eo_expo(prog(t, 19.9, 20.3)), from_center=True)

    # ---- 9  sunshine and rainbows (struck through) -------------------------
    elif t < 23.46:
        base, _ = shot(t, 'right', push=0.04 * prog(t, 20.45, 23.46))
        base = scrim(base, 'left', 0.7, 0.62)
        q = eo_expo(prog(t, 20.50, 20.80))
        draw_text(cf, 'GROWING TO THIS LEVEL', 150, 330, font('mono', 24), MUTE, q, track=7)
        draw_text(cf, "HASN'T BEEN ALL", 150, 375, font('mono', 24), MUTE, eo_expo(prog(t, 21.3, 21.6)), track=7)
        reveal_text(cf, 'sunshine', 140, 560, font('serif', 190), BONE, prog(t, 22.08, 22.55), stagger=0.04)
        reveal_text(cf, '& rainbows.', 150, 740, font('serif_i', 150), BONE, prog(t, 22.52, 22.98), stagger=0.04)
        sp = eio_cubic(prog(t, 22.95, 23.30))
        line(cf, 120, 505, 900, 505, RED, 1, 6, sp)
        line(cf, 120, 690, 900, 690, RED, 1, 6, eio_cubic(prog(t, 23.05, 23.40)))

    # ---- 10 checklist: gratifying / lucrative / life-changing --------------
    elif t < 28.26:
        base = plate(t)
        cam = (t - 23.46) * 6
        cx, cy = 560 - cam, 230
        a = eo_expo(prog(t, 23.48, 24.0))
        glass_card(cf, cx, cy + (1 - a) * 80, 800, 620, a)
        y0 = cy + (1 - a) * 80
        draw_text(cf, 'THE BUSINESS HAS BEEN', cx + 60, y0 + 90, font('mono', 22), GOLD, a, track=6)
        line(cf, cx + 60, y0 + 120, cx + 740, y0 + 120, (255, 255, 255), 0.12 * a, 1, a)
        items = [(25.40, 'Gratifying'), (26.02, 'Lucrative'), (27.30, 'Life-changing')]
        for i, (t0, lab) in enumerate(items):
            p = prog(t, t0 - 0.05, t0 + 0.35)
            yy = y0 + 230 + i * 140
            rrect(cf, cx + 60, yy - 50, 70, 70, 18, (255, 255, 255), 0.06 * a)
            rrect(cf, cx + 60, yy - 50, 70, 70, 18, GOLD if p > 0 else (90, 88, 84), (0.4 + 0.5 * eo_cubic(p)) * a, stroke=1.4)
            check(cf, cx + 95, yy - 15, 44, GOLD, a, eio_cubic(p))
            draw_text(cf, lab, cx + 170, yy + 10, font('serif', 88), BONE, a * (0.35 + 0.65 * eo_cubic(p)))
            if i == 2:
                draw_text(cf, 'FINANCIALLY', cx + 172, yy - 60, font('mono', 18), MUTE, a * eo_expo(prog(t, 26.85, 27.2)), track=5)
        out = eio_cubic(prog(t, 28.05, 28.26))
        if out > 0:
            b2, _ = shot(t, 'right'); b2 = scrim(b2, 'left', 0.7, 0.62); base = base * (1 - out) + b2 * out

    # ---- 11 obstacles: chart, then error pile-up, then nuts ---------------
    elif t < 35.34:
        if t < 30.53:   # camera A: speaker right, chart left
            base, _ = shot(t, 'right', push=0.03 * prog(t, 28.26, 30.53))
            base = scrim(base, 'left', 0.72, 0.62)
            gx, gy, gw, gh = 140, 300, 680, 400
            q = eo_expo(prog(t, 28.30, 28.7))
            draw_text(cf, 'OBSTACLES / DAY', gx, gy - 50, font('mono', 22), GOLD, q, track=6)
            for i in range(6): line(cf, gx, gy + gh * i / 5, gx + gw, gy + gh * i / 5, (255, 255, 255), 0.07 * q, 1, q)
            pts = [(0, .90), (.15, .86), (.3, .80), (.45, .70), (.6, .58), (.75, .40), (.88, .22), (1, .05)]
            pa = bezier_path(pts, gx, gy, gw, gh)
            p2 = eio_cubic(prog(t, 28.9, 30.5))
            if p2 > 0:
                seg = trim_path(pa, 0, p2); pm = skia.PathMeasure(pa, False); pos, _ = pm.getPosTan(pm.getLength() * p2)
                grad_fill(cf, seg, pos, gy, gh, gx, RED, 1)
                cf.drawPath(seg, paint(RED, 0.5, stroke=9, blur=6)); cf.drawPath(seg, paint(RED, 1, stroke=3.2))
                cf.drawCircle(pos.x(), pos.y(), 8, paint(BONE, 1))
            for i in range(8):
                dq = eo_expo(prog(t, 30.2 + i * 0.03, 30.45 + i * 0.03))
                draw_text(cf, 'D%d' % (i + 1), gx + gw * i / 7, gy + gh + 40, font('mono', 16), MUTE, dq, align='c')
            draw_captions(cf, t, cx=1290, y=975, size=46)
        elif t < 33.18:  # error toasts pile up over blurred side cam
            base = plate(t, 0.42)
            toasts = [(30.60, 'Package not delivered'), (30.95, 'Tracking unavailable'), (31.30, 'Item not as described'),
                      (31.62, 'Return requested'), (31.92, 'Refund pending'), (32.20, 'Seller not responding'),
                      (32.45, 'Order delayed'), (32.68, 'Wrong item received')]
            draw_text(cf, 'AS I GREW MY EBAY → AMAZON BUSINESS', 960, 140, font('mono', 22), MUTE, eo_expo(prog(t, 30.55, 30.9)), track=6, align='c')
            for i, (t0, msg) in enumerate(toasts):
                p = prog(t, t0, t0 + 0.35)
                if p <= 0: continue
                e = eo_back(p, 1.3)
                rng_ = (i * 7919) % 13
                x = 960 - 330 + (rng_ - 6) * 34 + (i % 2) * 60 - 30
                y = 220 + i * 92 - (1 - e) * 40
                rot = ((i * 37) % 9 - 4) * 0.8
                cf.save(); cf.translate(x + 330, y + 40); cf.rotate(rot); cf.translate(-(x + 330), -(y + 40))
                a = eo_cubic(cl(p * 2))
                rrect(cf, x + 6, y + 14, 660, 84, 20, (0, 0, 0), 0.5 * a, blur=14)
                rrect(cf, x, y, 660, 84, 20, (30, 29, 28), 0.97 * a)
                rrect(cf, x, y, 660, 84, 20, (90, 60, 55), 0.8 * a, stroke=1.2)
                cf.drawCircle(x + 44, y + 42, 15, paint(RED, a))
                draw_text(cf, '!', x + 44, y + 52, font('sans_sb', 26), INK, a, align='c')
                draw_text(cf, msg, x + 80, y + 52, font('sans', 32), BONE, a)
                draw_text(cf, 'now', x + 620, y + 50, font('mono', 18), MUTE, a, align='r')
                cf.restore()
        else:            # side cam punch, nuts
            base, _ = shot(t, 'punch', push=0.06 * eio_cubic(prog(t, 33.18, 35.34)))
            sh = inout(t, 34.86, 35.25, 0.02, 0.3, eo_cubic, eo_cubic)
            if sh > 0:
                base = np.roll(base, (int(math.sin(t * 90) * 9 * sh), int(math.cos(t * 77) * 6 * sh)), axis=(0, 1))
            vig = 0.75
            draw_captions(cf, t, y=965)

    # ---- 12 items vs issues bars -----------------------------------------
    elif t < 40.81:
        base = ink((0.5, 0.55), 0.12)
        gx, gy, gw, gh = 360, 280, 1200, 520
        q = eo_expo(prog(t, 35.36, 35.7))
        draw_text(cf, 'THE MORE ITEMS I PURCHASED…', gx, gy - 70, font('mono', 24), BONE, q, track=6)
        draw_text(cf, '…THE MORE ISSUES', gx + gw, gy - 70, font('mono', 24), RED, eo_expo(prog(t, 38.72, 39.0)), track=6, align='r')
        line(cf, gx, gy + gh, gx + gw, gy + gh, (255, 255, 255), 0.25 * q, 1.2, q)
        for i in range(8):
            line(cf, gx, gy + gh * i / 8, gx + gw, gy + gh * i / 8, (255, 255, 255), 0.05 * q, 1, q)
        n = 10
        for i in range(n):
            x = gx + 40 + i * (gw - 80) / n
            hi = (0.18 + 0.78 * (i / (n - 1)) ** 1.3)
            hs = (0.06 + 0.70 * (i / (n - 1)) ** 1.6)
            p1 = eo_expo(prog(t, 35.75 + i * 0.12, 36.25 + i * 0.12))
            p2 = eo_expo(prog(t, 39.05 + i * 0.08, 39.55 + i * 0.08))
            bw = 40
            if p1 > 0: rrect(cf, x, gy + gh - gh * hi * p1, bw, gh * hi * p1, 6, (200, 196, 188), 0.85)
            if p2 > 0: rrect(cf, x + bw + 8, gy + gh - gh * hs * p2, bw, gh * hs * p2, 6, RED, 0.95)
        lq = eo_expo(prog(t, 36.0, 36.4))
        cf.drawCircle(gx + 10, gy + gh + 70, 9, paint((200, 196, 188), lq)); draw_text(cf, 'Items purchased on eBay', gx + 32, gy + gh + 79, font('sans', 28), BONE, lq)
        lq2 = eo_expo(prog(t, 39.1, 39.5))
        cf.drawCircle(gx + 520, gy + gh + 70, 9, paint(RED, lq2)); draw_text(cf, 'Issues encountered', gx + 542, gy + gh + 79, font('sans', 28), BONE, lq2)
        particles(cf, t, 0.4)

    # ---- 13 guess what ----------------------------------------------------
    elif t < 41.51:
        base, _ = shot(t, 'punch', push=0.06 * prog(t, 40.81, 41.51))
        draw_captions(cf, t, y=965)

    # ---- 14 100% my fault -------------------------------------------------
    elif t < 43.18:
        base = ink((0.5, 0.5), 0.10)
        v = int(round(100 * eo_quint(prog(t, 41.80, 42.40))))
        R = 250; cx, cy = 960, 470
        cf.drawCircle(cx, cy, R, paint((255, 255, 255), 0.07, stroke=14))
        if v > 0:
            arc = skia.Path(); arc.addArc(skia.Rect(cx - R, cy - R, cx + R, cy + R), -90, 359.9 * v / 100)
            cf.drawPath(arc, paint(RED, 0.45, stroke=26, blur=10)); cf.drawPath(arc, paint(RED, 1, stroke=14))
        draw_text(cf, '%d%%' % v, cx, cy + 70, font('serif', 200), BONE, eo_expo(prog(t, 41.55, 41.8)), align='c')
        reveal_text(cf, 'my fault.', 960, 900, font('serif_i', 150), BONE, prog(t, 42.55, 43.0), align='c', stagger=0.05)

    # ---- 15 no system: broken E2A model -----------------------------------
    elif t < 48.58:
        if t < 44.90:
            base, _ = shot(t, 'punch', push=0.04 * prog(t, 43.18, 44.9))
            draw_captions(cf, t, y=965)
            out = eio_cubic(prog(t, 44.70, 44.90))
            if out > 0: base = base * (1 - out) + ink((0.5, 0.5), 0.10) * out
        else:
            base = ink((0.5, 0.5), 0.10)
            q = eo_expo(prog(t, 44.9, 45.3))
            draw_text(cf, 'THE E2A FLIPPING MODEL', 960, 170, font('mono', 24), GOLD, q, track=7, align='c')
            hl = eo_cubic(prog(t, 47.05, 47.4))
            node_card(cf, 170, 380, 380, 260, 'eBay', 'BUY', q)
            node_card(cf, 1370, 380, 380, 260, 'Amazon', 'SELL', q)
            # broken path with missing 'system' node
            for (x0, x1) in ((550, 800), (1120, 1370)):
                L = eo_expo(prog(t, 45.0, 45.5))
                pa = skia.Path(); pa.moveTo(x0, 510); pa.lineTo(lerp(x0, x1, L), 510)
                p = paint(MUTE, 0.7, stroke=2); p.setPathEffect(skia.DashPathEffect.Make([10, 10], -t * 30))
                cf.drawPath(pa, p)
            sq = eo_expo(prog(t, 45.2, 45.6))
            rr = skia.RRect.MakeRectXY(skia.Rect(800, 400, 1120, 620), 26, 26)
            p = paint(RED, 0.9 * sq, stroke=2); p.setPathEffect(skia.DashPathEffect.Make([14, 10], t * 20))
            cf.drawRRect(rr, p)
            draw_text(cf, 'NO SYSTEM', 960, 470, font('mono', 24), RED, sq, track=6, align='c')
            draw_text(cf, '?', 960, 590, font('serif', 120), BONE, sq * (0.6 + 0.4 * math.sin(t * 6) ** 2), align='c')
            nu = [('Tracking', 300, 800), ('Delivery', 620, 860), ('Condition', 960, 820), ('Returns', 1300, 860), ('Fees', 1620, 800)]
            for i, (lab, x, y) in enumerate(nu):
                p = eo_expo(prog(t, 45.55 + i * 0.1, 45.95 + i * 0.1))
                if p <= 0: continue
                yy = y + 6 * math.sin(t * 2 + i)
                pa = skia.Path(); pa.moveTo(960, 620); pa.lineTo(x, yy - 30)
                pp = paint((120, 116, 110), 0.35 * p, stroke=1.2); pp.setPathEffect(skia.DashPathEffect.Make([4, 8], 0))
                cf.drawPath(pa, pp)
                chip(cf, x, yy - 26, lab.upper(), (110, 106, 100), p)
            draw_text(cf, 'VARIOUS NUANCES', 960, 980, font('mono', 20), MUTE, eo_expo(prog(t, 45.6, 46.0)), track=6, align='c')
            if hl > 0:
                chip(cf, 960, 260, 'E2A = EBAY TO AMAZON', GOLD, hl)

    # ---- 16 tracking card: delivered? -------------------------------------
    elif t < 53.89:
        base = plate(t, 0.40)
        cam = (t - 48.58) * 6
        a = eo_expo(prog(t, 48.62, 49.1))
        x, y = 330 - cam, 220 + (1 - a) * 80
        glass_card(cf, x, y, 1260, 640, a)
        draw_text(cf, 'EBAY ORDER  ·  TRACKING', x + 60, y + 80, font('mono', 22), MUTE, a, track=6)
        draw_text(cf, 'I had no system to track', x + 60, y + 170, font('serif', 76), BONE, a * eo_expo(prog(t, 48.7, 49.4)))
        steps = [(49.80, 'Purchased', True), (50.60, 'Shipped', None), (52.30, 'Delivered', None)]
        sx0, sx1, sy = x + 140, x + 1120, y + 360
        line(cf, sx0, sy, sx1, sy, (255, 255, 255), 0.12 * a, 3)
        for i, (t0, lab, ok) in enumerate(steps):
            p = eo_expo(prog(t, t0, t0 + 0.35))
            sx = lerp(sx0, sx1, i / 2)
            if i > 0:
                lp = eio_cubic(prog(t, t0 - 0.4, t0))
                pp = paint(GOLD if i == 1 else RED, 0.8 * a, stroke=3); pp.setPathEffect(skia.DashPathEffect.Make([10, 9], 0))
                pa = skia.Path(); pa.moveTo(lerp(sx0, sx1, (i - 1) / 2) + 34, sy); pa.lineTo(lerp(lerp(sx0, sx1, (i - 1) / 2) + 34, sx - 34, lp), sy)
                cf.drawPath(pa, pp)
            cf.drawCircle(sx, sy, 34, paint((28, 27, 26), a))
            cf.drawCircle(sx, sy, 34, paint(GOLD if ok else (RED if p > 0 else (90, 88, 84)), (0.4 + 0.6 * p) * a, stroke=2))
            if ok: check(cf, sx, sy, 34, GOLD, a, eio_cubic(prog(t, t0 + 0.1, t0 + 0.4)))
            elif p > 0: draw_text(cf, '?', sx, sy + 15, font('serif', 46), RED, p * a, align='c')
            draw_text(cf, lab, sx, sy + 90, font('sans', 32), BONE, a * (0.4 + 0.6 * p), align='c')
        # house + status
        hq = eo_expo(prog(t, 52.85, 53.25))
        house(cf, sx1 + 0, sy - 120, 70, RED, hq * a, eio_cubic(prog(t, 52.85, 53.3)), 2.4)
        st = eo_expo(prog(t, 53.10, 53.4))
        if st > 0:
            blink = 0.6 + 0.4 * (math.sin(t * 10) > 0)
            chip(cf, x + 1260 / 2, y + 520, 'STATUS: UNKNOWN', RED, st * a * blink)

    # ---- 17 end card ------------------------------------------------------
    else:
        lt = t - 53.89
        base = plate(t, lerp(0.4, 0.22, eo_cubic(prog(lt, 0, 0.5))))
        draw_text(cf, 'EBAY → AMAZON  ·  E2A', 960, 380, font('mono', 22), GOLD, eo_expo(prog(lt, 0.1, 0.6)), track=7, align='c')
        reveal_text(cf, '12,000 products.', 960, 520, font('serif', 120), BONE, prog(lt, 0.2, 0.8), align='c', stagger=0.02)
        reveal_text(cf, 'Zero systems.', 960, 650, font('serif_i', 120), RED, prog(lt, 0.55, 1.15), align='c', stagger=0.02)
        line(cf, 860, 710, 1060, 710, GOLD, 0.9, 1.6, eo_expo(prog(lt, 0.9, 1.4)), from_center=True)
        particles(cf, t, 0.5)
        fo = ei_expo(prog(t, T_TOTAL - 0.6, T_TOTAL))
        if fo > 0: rrect(cf, -10, -10, W + 20, H + 20, 0, (0, 0, 0), fo)

    # ---------------- composite ----------------
    img = base
    L1 = Lb.get()
    if L1[..., 3].max() > 0:
        if matte is not None: L1[..., 3] *= (1 - matte)
        img = over(img, L1)
    img = over(img, Lf.get())
    hi = np.clip(img - (0.72 - bloom * 0.4), 0, 1)
    if hi.max() > 0.01:
        sm = cv2.resize(hi, (W // 8, H // 8), interpolation=cv2.INTER_AREA)
        sm = cv2.GaussianBlur(sm, (0, 0), 5 + bloom * 10)
        img = img + cv2.resize(sm, (W, H)) * (np.array([0.32, 0.24, 0.17], np.float32) * (1 + bloom * 3))
    v = E.VIG if vig == 1.0 else 1 - (1 - E.VIG) * (1 / vig)
    img = img * v
    g = E.GRAIN[int(t * FPS) % len(E.GRAIN)]
    lum = img.mean(axis=2, keepdims=True)
    img = img + g[..., None] * 0.022 * (0.35 + 0.65 * np.clip(1 - np.abs(lum - 0.45) * 1.6, 0, 1))
    return np.clip(img * 255 + 0.5, 0, 255).astype(np.uint8)

if __name__ == '__main__':
    mode = sys.argv[1]
    Lb, Lf = Layer(), Layer()
    if mode == 'still':
        d = os.environ.get('SD', 'stills'); os.makedirs(d, exist_ok=True)
        for ts in sys.argv[2:]:
            t = float(ts)
            cv2.imwrite(d + '/%06.2f.jpg' % t, cv2.cvtColor(frame(t, Lb, Lf), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 88])
    else:
        n0, n1, outp = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
        p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H),
                              '-r', '30000/1001', '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '10', '-pix_fmt', 'yuv444p', outp], stdin=subprocess.PIPE)
        for n in range(n0, n1):
            p.stdin.write(frame(n / FPS, Lb, Lf).tobytes())
            if n % 30 == 0: print(outp, n, flush=True)
        p.stdin.close(); p.wait()
