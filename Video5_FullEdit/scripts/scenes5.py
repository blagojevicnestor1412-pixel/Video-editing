
# ---------------- extra icons ----------------
def ic_heart(cv, x, y, s, c, a):
    pa = skia.Path(); pa.moveTo(x, y + s * .42)
    pa.cubicTo(x - s * .75, y - s * .05, x - s * .4, y - s * .62, x, y - s * .22)
    pa.cubicTo(x + s * .4, y - s * .62, x + s * .75, y - s * .05, x, y + s * .42); cv.drawPath(pa, paint(c, a))
def ic_up(cv, x, y, s, c, a):
    pa = skia.Path(); pa.moveTo(x - s * .5, y + s * .35); pa.lineTo(x - s * .12, y - s * .02); pa.lineTo(x + s * .08, y + s * .15); pa.lineTo(x + s * .45, y - s * .3)
    cv.drawPath(pa, paint(c, a, stroke=s * .1))
    ah = skia.Path(); ah.moveTo(x + s * .18, y - s * .32); ah.lineTo(x + s * .48, y - s * .34); ah.lineTo(x + s * .46, y - s * .05); cv.drawPath(ah, paint(c, a, stroke=s * .1))

def talk(t, s, head, side='r'):
    img = shot(t, s, head)
    return img * (1 - 0.55 * (SIDE if side == 'r' else SIDE_L))

# ============================================================
#              SCENES  (all cue times written in SOURCE time via S())
# ============================================================
def e_months(t, cv):
    img = talk(t, 1.08 + 0.025 * ss(prog(t, 0, S(2.2))), (430, 210))
    block(cv, t, [('OVER THE LAST', 'k', S(0.94)), ('12 MONTHS', 'Y', S(1.38))], 1210, 230, 'r')
    return img

def e_boxes(t, cv):
    img = NAVY.copy()
    slots = [(820, 620), (952, 620), (1084, 620), (886, 506), (1018, 506), (952, 392)]
    floor_shadow(cv, 952, 660, 520, 60, 0.55 * prog(t, S(2.3), S(2.6)))
    for i, (x, y) in enumerate(slots):
        t0 = S(2.36) + i * 0.13; q = prog(t, t0, t0 + 0.5)
        if q <= 0: continue
        yy = y - 180 * (1 - eo_back(q, 1.4)) if q < 1 else y
        box3d(cv, x, yy, 76, min(1, q * 3))
    q = prog(t, S(3.28), S(3.28) + 0.65)
    if q > 0:
        n = int(round(12000 * eo_cubic(q)))
        cv.save(); scl(cv, 952, 120, 0.7 + 0.3 * spring(prog(t, S(3.28), S(3.28) + .7) * 1.3))
        text(cv, f'{n:,}', 952, 140, font('black', 112), YEL, eo_expo(cl(q * 5)), align='c', tr=-3); cv.restore()
        text(cv, 'PHYSICAL PRODUCTS', 952, 182, font('xb', 22), WHITE, eo_expo(prog(t, S(4.14), S(4.4))) * 0.85, align='c', tr=2)
    block(cv, t, [("I'VE PURCHASED MORE THAN", 'k', S(2.30)), ('12,000', 'h', S(3.28)), ('PRODUCTS', 'h', S(4.62)), ('FROM EBAY.COM', 'b', S(5.26))], 70, 210, 'l')
    return img

def e_flip(t, cv):
    img = NAVY.copy()
    xs = [230, 520, 810]; y = 250; w, h = 230, 250
    for i, (lab, ic, sub, t0) in enumerate([('BUY', ic_cart, 'EBAY', S(6.44)), ('RESELL', ic_box, 'AMAZON', S(7.10)), ('PROFIT', ic_cash, '', S(7.95))]):
        q = prog(t, t0, t0 + 0.6); qm = prog(t, t0 + 0.3, t0 + 0.7)
        card(cv, xs[i] - w / 2 + 150, y, w, h, lab, ic, 'v', q, qm)
        if sub and q > 0: text(cv, 'ON ' + sub, xs[i] + 150, y + h + 44, font('xb', 22), WHITE, eo_expo(prog(t, t0 + .2, t0 + .5)) * .8, align='c', tr=2)
    for i, t0 in enumerate([S(7.0), S(7.85)]):
        p = eio_cubic(prog(t, t0, t0 + 0.3))
        if p > 0:
            x0 = xs[i] + 150 + w / 2 + 12; x1 = xs[i + 1] + 150 - w / 2 - 12
            pa = skia.Path(); pa.moveTo(x0, y + h / 2); pa.lineTo(x1, y + h / 2); cv.drawPath(trim_path(pa, p), paint(WHITE, 0.7, stroke=4))
            if p > 0.95:
                ah = skia.Path(); ah.moveTo(x1 - 12, y + h / 2 - 11); ah.lineTo(x1, y + h / 2); ah.lineTo(x1 - 12, y + h / 2 + 11); cv.drawPath(ah, paint(WHITE, 0.7, stroke=4))
    block(cv, t, [("THAT I'VE THEN", 'k', S(6.50)), ('RESOLD ON AMAZON', 'h', S(7.10))], 70, 70, 'l', 0.9)
    return img

def e_six(t, cv):
    img = talk(t, 1.10 + 0.025 * ss(prog(t, S(8.0), S(10.6))), (420, 220))
    block(cv, t, [('FOR MORE THAN', 'k', S(8.12)), ('SIX FIGURES', 'h', S(8.74)), ('IN PURE', 'k', S(9.46)), ('PROFIT.', 'y', S(10.02))], 1200, 200, 'r')
    for i in range(3):
        t0 = S(9.08) + i * 0.12; q = eo_back(prog(t, t0, t0 + 0.45), 1.5)
        if q > 0: coin(cv, 1080 - i * 86, 640 - 60 * q + 4 * math.sin(t * 3 + i), 34, t * 4 + i, min(1, q * 2))
    return img

def e_best(t, cv):
    img = talk(t, 1.14 + 0.02 * ss(prog(t, S(10.7), S(11.8))), (560, 240))
    block(cv, t, [('AND THE', 'k', S(10.82)), ('BEST PART IS,', 'y', S(11.06))], 1200, 250, 'r')
    return img

def e_home(t, cv):
    img = NAVY.copy()
    if t < S(13.55):
        q = eo_back(prog(t, S(12.04), S(12.04) + 0.55), 1.2); cy = 470 + 60 * (1 - q)
        cv.save(); scl(cv, 860, 470, 0.7 + 0.3 * q)
        island(cv, 860, cy, 330, 120, min(1, q * 2)); house(cv, 900, cy - 10, 95, min(1, q * 2))
        laptop(cv, 700, cy + 30, 70, eo_expo(prog(t, S(12.5), S(12.75)))); cv.restore()
        block(cv, t, [("I'VE DONE IT ALL", 'k', S(12.10)), ('FROM HOME,', 'h', S(12.74))], 70, 230, 'l', 1.05, out=S(13.55))
    else:
        w, h = 250, 280
        card(cv, 330, 180, w, h, 'PAJAMAS', ic_moon, 'v', prog(t, S(13.62), S(13.62) + .6), prog(t, S(14.30), S(14.30) + .4))
        card(cv, 700, 180, w, h, 'SUNDAY BEST', ic_tie, 'v', prog(t, S(15.14), S(15.14) + .6), prog(t, S(16.44), S(16.44) + .4))
        text(cv, 'SOMETIMES IN MY...', 640, 590, font('xb', 22), WHITE, eo_expo(prog(t, S(13.62), S(13.9))) * 0.85, align='c', tr=2)
    return img

def e_choice(t, cv):
    img = shot(t, 1.0 + 0.025 * ss(prog(t, S(17.0), S(19.0))), (660, 260)) * (1 - 0.6 * SIDE_L)
    block(cv, t, [('THE POINT IS,', 'k', S(17.14)), ('THE CHOICE', 'h', S(17.82)), ('WAS MINE.', 'y', S(18.22))], 70, 380, 'l')
    return img

def e_dream(t, cv):
    img = talk(t, 1.10 + 0.025 * ss(prog(t, S(19.0), S(21.0))), (420, 220))
    block(cv, t, [('SOUNDS LIKE A', 'k', S(19.22)), ('DREAM', 'h', S(19.80)), ('COME TRUE,', 'y', S(19.94)), ('RIGHT?', 'k', S(20.48))], 1200, 200, 'r')
    return img

def e_forme(t, cv):
    img = shot(t, 1.0 + 0.02 * ss(prog(t, S(21.3), S(22.6))), (640, 260)) * (1 - 0.55 * SIDE_L)
    block(cv, t, [('WELL,', 'k', S(21.48)), ('FOR ME', 'h', S(21.66)), ('IT WAS.', 'y', S(22.02))], 70, 430, 'l')
    return img

def e_however(t, cv):
    img = shot(t, 1.02 + 0.03 * ss(prog(t, S(22.5), S(23.3))), (600, 260)) * (1 - 0.55 * SIDE_L)
    block(cv, t, [('HOWEVER,', 'r', S(22.62))], 70, 520, 'l', 1.25)
    return img

def e_sun(t, cv):
    img = NAVY.copy()
    q = eo_back(prog(t, S(25.36), S(25.36) + .5), 1.4)
    if q > 0:
        rainbow(cv, 900, 520, 300, eio_cubic(prog(t, S(25.5), S(26.2))), 0.95)
        sun(cv, 1060, 230 + 80 * (1 - q), 70); cloud(cv, 720, 470, 70, min(1, q * 2)); cloud(cv, 1090, 480, 60, min(1, q * 2))
    k = eio_cubic(prog(t, S(26.2), S(27.2)))
    if k > 0:
        cv.drawRect(skia.Rect(0, 0, CW, CH), paint((5, 6, 14), 0.45 * k))
        cloud(cv, lerp(1450, 960, k), 250, 110, k, dark=True); cloud(cv, lerp(1500, 1120, k), 330, 85, k, dark=True)
        for i in range(14):
            rx = 880 + (i * 37) % 300 + 40 * math.sin(i); ry = 340 + ((t * 900 + i * 73) % 260)
            cv.drawLine(rx, ry, rx - 8, ry + 26, paint((150, 180, 230), 0.7 * k, stroke=3))
    block(cv, t, [('GROWING TO THIS LEVEL', 'k', S(25.46)), ("HASN'T BEEN ALL", 'h', S(26.18)), ('SUNSHINE', 'y', S(27.00)), ('& RAINBOWS.', 'y', S(27.72))], 70, 190, 'l')
    return img

def e_grat(t, cv):
    img = NAVY.copy()
    w, h = 225, 255; xs = [420, 680, 940]
    for i, (lab, ic, t0) in enumerate([('GRATIFYING', ic_heart, S(30.34)), ('LUCRATIVE', ic_cash, S(30.96)), ('LIFE-CHANGING', ic_up, S(32.26))]):
        card(cv, xs[i] - w / 2, 300, w, h, lab, ic, 'v', prog(t, t0, t0 + .6), prog(t, t0 + .3, t0 + .7))
    block(cv, t, [('WHILE THE BUSINESS', 'k', S(28.30)), ('HAS BEEN', 'h', S(29.32)), ('EXTREMELY', 'y', S(29.88))], 70, 60, 'l', 0.95)
    return img

ROAD = [(140, 640), (330, 560), (520, 610), (700, 470), (880, 520), (1060, 350), (1180, 250)]
def road_path():
    pa = skia.Path(); pa.moveTo(*ROAD[0])
    for i in range(1, len(ROAD)):
        x0, y0 = ROAD[i - 1]; x1, y1 = ROAD[i]; mx = (x0 + x1) / 2
        pa.cubicTo(mx, y0, mx, y1, x1, y1)
    return pa
RP = road_path()
def e_obst(t, cv):
    if t >= S(38.30):  # "was driving me absolutely nuts" -> talking head
        sh = 7 * math.sin(t * 55) * prog(t, S(40.02), S(40.1)) * (1 - prog(t, S(40.1), S(40.45)))
        img = shot(t, 1.0 + 0.03 * ss(prog(t, S(38.2), S(40.5))), (640 + sh, 260)) * (1 - 0.55 * SIDE_L)
        block(cv, t, [('WAS DRIVING ME', 'k', S(38.34)), ('ABSOLUTELY', 'h', S(39.38)), ('NUTS.', 'r', S(40.02))], 70, 380, 'l', 1.1)
        return img
    img = NAVY.copy()
    p = eio_cubic(prog(t, S(33.6), S(34.4)))
    cv.drawPath(trim_path(RP, p), paint((0, 0, 0), 0.5, stroke=34, blur=8))
    cv.drawPath(trim_path(RP, p), paint((70, 78, 110), 1, stroke=28))
    dash = paint(WHITE, 0.6, stroke=4); dash.setPathEffect(skia.DashPathEffect.Make([18, 16], -t * 60))
    cv.drawPath(trim_path(RP, p), dash)
    # start / end pins
    for (x, y), lab, t0, c in [(ROAD[0], 'EBAY', S(37.30), BLUE), (ROAD[-1], 'AMAZON', S(37.70), YEL)]:
        q = eo_back(prog(t, S(33.7) if lab == 'EBAY' else S(34.3), (S(33.7) if lab == 'EBAY' else S(34.3)) + .4))
        if q > 0:
            hl = eo_expo(prog(t, t0, t0 + .25))
            cv.save(); scl(cv, x, y, q * (1 + 0.15 * hl * (1 - prog(t, t0 + .25, t0 + .6))))
            cv.drawCircle(x, y, 26, paint(c, 1)); cv.drawCircle(x, y, 10, paint(NAVY1, 1))
            text(cv, lab, x, y - 40, font('black', 26), c if hl > 0.5 else WHITE, 1, align='c', tr=1); cv.restore()
    # hurdles pop along the road
    pm = skia.PathMeasure(RP, False); L = pm.getLength()
    hur = [(0.18, S(34.14)), (0.33, S(34.54)), (0.48, S(34.90)), (0.62, S(35.38)), (0.76, S(35.98)), (0.88, S(36.34))]
    stop = 0.0
    for f_, t0 in hur:
        q = prog(t, t0, t0 + .45)
        if q <= 0: continue
        pos, tan = pm.getPosTan(L * f_)
        x, y = pos.x(), pos.y()
        s = spring(q * 1.3, 10, 0.4)
        cv.save(); scl(cv, x, y - 10, max(0.01, s))
        cv.drawRRect(rr(x - 34, y - 44, 68, 40, 8), lin(0, y - 44, 0, y, [(250, 92, 84), (200, 40, 40)]))
        for k in range(3): cv.drawRect(skia.Rect(x - 30 + k * 22, y - 44, x - 20 + k * 22, y - 4), paint(WHITE, 0.85))
        cv.drawLine(x - 28, y - 4, x - 28, y + 14, paint((200, 200, 210), 1, stroke=5)); cv.drawLine(x + 28, y - 4, x + 28, y + 14, paint((200, 200, 210), 1, stroke=5))
        cv.restore()
    # runner dot that keeps getting stopped by hurdles
    prog_r = cl((t - S(34.0)) / (S(37.9) - S(34.0)))
    fr = 0.0
    for f_, t0 in hur:
        if t < t0 + 0.6: fr = min(f_ - 0.04, prog_r * 0.95); break
    else: fr = prog_r * 0.95
    if t > S(34.0) and p >= 1:
        pos, _ = pm.getPosTan(L * max(fr, 0.01)); hop = abs(math.sin(t * 9)) * 8
        cv.drawCircle(pos.x(), pos.y() + 6, 13, paint((0, 0, 0), 0.4, blur=4))
        cv.drawCircle(pos.x(), pos.y() - 14 - hop, 16, rad(pos.x() - 5, pos.y() - 20 - hop, 22, [(255, 255, 255), (200, 210, 230)]))
    block(cv, t, [('THE AMOUNT OF', 'k', S(33.48)), ('OBSTACLES', 'r', S(34.14)), ('I ENCOUNTERED EVERY DAY', 'k', S(34.90))], 70, 70, 'l')
    return img

ORDER = [(820, 650), (952, 650), (1084, 650), (886, 536), (1018, 536), (952, 422), (820, 422), (1084, 422), (886, 308), (1018, 308), (952, 194)]
def e_items(t, cv):
    img = NAVY.copy()
    floor_shadow(cv, 940, 660, 560, 60, 0.55)
    for i, (x, y) in enumerate(ORDER):
        t0 = S(41.10) + i * 0.22; q = prog(t, t0, t0 + 0.45)
        if q <= 0: continue
        yy = y - 220 * (1 - eo_back(q, 1.3)) if q < 1 else y
        box3d(cv, x, yy, 66, min(1, q * 3))
    block(cv, t, [('THE MORE ITEMS', 'h', S(41.10)), ("I'D PURCHASE", 'k', S(41.78)), ('ON EBAY', 'b', S(42.50)), ('TO GROW MY AMAZON BUSINESS', 'k', S(43.10))], 70, 230, 'l')
    return img

def e_issues(t, cv):
    img = NAVY.copy()
    sh = 4 * math.sin(t * 60) * prog(t, S(45.1), S(45.3)) * (1 - prog(t, S(45.7), S(46.6)))
    floor_shadow(cv, 940, 660, 560, 60, 0.55)
    for i, (x, y) in enumerate(ORDER): box3d(cv, x + sh * (1 + i % 3), y, 66, 0.55)
    for lab, t0, x, y in [('LATE', S(45.16), 820, 210), ('MISSING', S(45.40), 1080, 300), ('DAMAGED', S(45.62), 860, 430), ('RETURNS', S(45.96), 1100, 540), ('WRONG ITEM', S(46.16), 880, 620)]:
        warn_tag(cv, x, y, 250 if len(lab) < 9 else 300, lab, prog(t, t0, t0 + 0.5))
    block(cv, t, [('THE MORE', 'k', S(44.62)), ('ISSUES', 'r', S(45.16)), ("I'D ENCOUNTER.", 'h', S(46.16))], 70, 230, 'l')
    return img

def e_guess(t, cv):
    img = shot(t, 1.04 + 0.03 * ss(prog(t, S(46.8), S(47.6))), (600, 260)) * (1 - 0.55 * SIDE_L)
    block(cv, t, [('AND', 'k', S(46.90)), ('GUESS WHAT?', 'h', S(47.10))], 70, 470, 'l')
    return img

def e_fault(t, cv):
    t1 = S(48.20)
    shk = 2.5 * math.exp(-max(t - t1, 0) * 10) * math.sin((t - t1) * 70) if t > t1 else 0
    img = talk(t, 1.10 + 0.025 * ss(prog(t, S(47.7), S(49.6))), (420 + shk, 220))
    block(cv, t, [('IT WAS', 'k', S(47.84))], 1200, 160, 'r')
    q = prog(t, t1, t1 + 0.45)
    if q > 0:
        n = int(round(100 * eo_cubic(q)))
        cv.save(); scl(cv, 1200, 300, 0.7 + 0.3 * spring(prog(t, t1, t1 + .7) * 1.3))
        text(cv, f'{n}%', 1200, 330, font('black', 150), YEL, eo_expo(cl(q * 5)), align='r', tr=-4); cv.restore()
    block(cv, t, [('MY FAULT.', 'r', S(48.92))], 1200, 360, 'r')
    return img

def e_nosys(t, cv):
    if t >= S(51.15):   # "...to handle the various nuances to this specific E2A flipping model."
        img = talk(t, 1.10 + 0.03 * ss(prog(t, S(51.1), S(55.3))), (430, 220))
        block(cv, t, [('TO HANDLE THE VARIOUS', 'k', S(51.20)), ('NUANCES', 'h', S(52.32)), ('OF THIS SPECIFIC', 'k', S(52.80)), ('E2A FLIPPING', 'b', S(53.82)), ('MODEL.', 'b', S(54.88))], 1200, 160, 'r')
        q = eo_back(prog(t, S(53.9), S(54.3)))
        if q > 0:  # tiny ebay -> amazon chip
            cv.save(); scl(cv, 1020, 600, q)
            cv.drawRRect(rr(850, 570, 350, 62, 31), paint((10, 12, 28), 0.85))
            text(cv, 'EBAY', 905, 612, font('black', 26), BLUE, 1, align='c'); text(cv, 'AMAZON', 1120, 612, font('black', 26), YEL, 1, align='c')
            pa = skia.Path(); pa.moveTo(965, 601); pa.lineTo(1040, 601); cv.drawPath(trim_path(pa, eo_cubic(prog(t, S(54.1), S(54.5)))), paint(WHITE, 0.8, stroke=4))
            cv.restore()
        return img
    img = NAVY.copy()
    q = eo_back(prog(t, S(49.86), S(49.86) + .5), 1.3)
    if q > 0:
        x, y, w, h = 790, 110 + 60 * (1 - q), 360, 470; a = min(1, q * 2)
        cv.drawRRect(rr(x + 8, y + 24, w, h, 22), paint((0, 0, 0), 0.5 * a, blur=22))
        cv.drawRRect(rr(x, y, w, h, 22), lin(x, y, x, y + h, [(252, 250, 246), (226, 222, 214)], a=a))
        cv.drawRRect(rr(x + w / 2 - 70, y - 22, 140, 50, 12), lin(0, y - 22, 0, y + 28, [(120, 124, 140), (80, 84, 100)], a=a))
        text(cv, 'SYSTEM', x + 40, y + 80, font('black', 34), (30, 30, 34), a)
        for i, (lab, ic) in enumerate([('TRACKING', ic_truck), ('DELIVERY', ic_box), ('RETURNS', ic_cart)]):
            yy = y + 150 + i * 100
            cv.drawRRect(rr(x + 40, yy - 30, 50, 50, 10), paint((60, 60, 70), a, stroke=4))
            text(cv, lab, x + 112, yy + 8, font('xb', 30), (60, 60, 66), a)
            qx = prog(t, S(50.60) + i * 0.12, S(50.60) + .32 + i * 0.12)
            if qx > 0:
                pa = skia.Path(); cx, cy = x + 65, yy - 5
                pa.moveTo(cx - 16, cy - 16); pa.lineTo(cx + 16, cy + 16); pa.moveTo(cx + 16, cy - 16); pa.lineTo(cx - 16, cy + 16)
                cv.drawPath(trim_path(pa, eo_cubic(qx)), paint(RED, a, stroke=7))
    block(cv, t, [('I LITERALLY HAD', 'k', S(49.84)), ('NO SYSTEM', 'r', S(50.60))], 70, 270, 'l', 1.15)
    return img

ROUTE = skia.Path(); ROUTE.moveTo(560, 560); ROUTE.cubicTo(700, 380, 900, 640, 1080, 470)
def e_track(t, cv):
    img = NAVY.copy()
    qa = eo_back(prog(t, S(55.66), S(55.66) + .5))
    # warehouse pile (left) and house (right)
    if qa > 0:
        cv.save(); scl(cv, 820, 520, 0.7 + 0.3 * qa)
        floor_shadow(cv, 540, 600, 260, 44, 0.5)
        box3d(cv, 505, 600, 50); box3d(cv, 592, 600, 50); box3d(cv, 548, 524, 50)
        p = eio_cubic(prog(t, S(56.4), S(57.2)))
        dash = paint(WHITE, 0.55, stroke=5); dash.setPathEffect(skia.DashPathEffect.Make([16, 14], -t * 50))
        cv.drawPath(trim_path(ROUTE, p), dash)
        house(cv, 1110, 500, 70)
        cv.restore()
    # truck drives, stalls halfway with a question mark
    pm = skia.PathMeasure(ROUTE, False); L = pm.getLength()
    tp = 0.55 * eio_cubic(prog(t, S(56.8), S(58.4)))
    if t > S(56.8):
        pos, tan = pm.getPosTan(L * max(tp, 0.01)); x, y = pos.x(), pos.y()
        cv.save(); scl(cv, 820, 520, 0.7 + 0.3 * qa)
        bob = 2 * math.sin(t * 20) * (1 - prog(t, S(58.2), S(58.5)))
        cv.drawOval(skia.Rect(x - 60, y + 8, x + 60, y + 26), paint((0, 0, 0), 0.45, blur=6))
        cv.drawRRect(rr(x - 62, y - 70 + bob, 82, 64, 8), lin(0, y - 70, 0, y, [(250, 250, 248), (210, 214, 222)]))
        cv.drawRRect(rr(x + 20, y - 50 + bob, 44, 44, 8), lin(0, y - 50, 0, y, [(92, 190, 250), (60, 140, 220)]))
        cv.drawRect(skia.Rect(x + 30, y - 44 + bob, x + 56, y - 28 + bob), paint((220, 240, 255), 0.9))
        for wx in (x - 40, x + 40): cv.drawCircle(wx, y - 2, 13, paint((30, 32, 40), 1)); cv.drawCircle(wx, y - 2, 5, paint((160, 164, 176), 1))
        cv.restore()
        qq = prog(t, S(58.66), S(58.66) + .5)
        if qq > 0:
            sx, sy = 820 + (x - 820) * (0.7 + 0.3 * qa), 520 + (y - 520) * (0.7 + 0.3 * qa)
            s = spring(qq * 1.3, 10, 0.4); cv.save(); scl(cv, sx, sy - 140, s)
            cv.drawCircle(sx, sy - 140, 44, paint(YEL, 1)); text(cv, '?', sx, sy - 120, font('black', 60), NAVY1, 1, align='c'); cv.restore()
    # status card
    q2 = prog(t, S(59.30), S(59.30) + .5)
    if q2 > 0:
        s = 0.6 + 0.4 * spring(q2 * 1.3); cv.save(); scl(cv, 1010, 150, s)
        cv.drawRRect(rr(840, 110, 340, 84, 18), paint((0, 0, 0), 0.5, blur=14))
        cv.drawRRect(rr(840, 100, 340, 84, 18), lin(0, 100, 0, 184, [(252, 250, 246), (226, 222, 214)]))
        text(cv, 'DELIVERY STATUS', 866, 134, font('xb', 20), (90, 90, 96), 1, tr=2)
        blink = 0.55 + 0.45 * abs(math.sin(t * 5))
        cv.drawCircle(874, 160, 8, paint(RED, blink)); text(cv, 'UNKNOWN', 892, 170, font('black', 30), RED, 1)
        cv.restore()
    if t < S(58.10):
        block(cv, t, [('I HAD NO SYSTEM', 'k', S(55.70)), ('TO TRACK', 'h', S(56.80)), ('MY EBAY PURCHASES', 'b', S(57.16))], 70, 120, 'l', 1.0, out=S(58.10))
    else:
        block(cv, t, [('TO KNOW IF THEY WERE', 'k', S(58.14)), ('ACTUALLY DELIVERED', 'h', S(58.66)), ('SUCCESSFULLY?', 'y', S(60.20))], 70, 120, 'l', 1.0)
    return img

SCENES = [(S(0.75), e_months), (S(2.28), e_boxes), (S(6.42), e_flip), (S(8.08), e_six), (S(10.77), e_best), (S(12.01), e_home),
          (S(17.10), e_choice), (S(19.11), e_dream), (S(21.46), e_forme), (S(22.53), e_however), (S(25.33), e_sun),
          (S(28.29), e_grat), (S(33.38), e_obst), (S(41.04), e_items), (S(44.52), e_issues), (S(46.85), e_guess),
          (S(47.76), e_fault), (S(49.82), e_nosys), (S(55.63), e_track)]
SCENES[0] = (0.0, e_months)
BOUNDS = [a for a, _ in SCENES[1:]] + [S(38.30), S(13.55), S(51.15)]

CL = Layer(OW, OH)
def render_scene(fn, t, lock=None):
    global SEGLOCK
    SEGLOCK = lock
    CL.clear(); cv = CL.c; cv.save(); cv.scale(K, K)
    img = fn(t, cv); cv.restore(); SEGLOCK = None
    return over(img, CL.get())

def fn_at(t):
    fn = SCENES[0][1]
    for a, f_ in SCENES:
        if t >= a - 1e-6: fn = f_
    return fn

XD = 0.22   # dissolve length (s), centred on the cut, using real footage handles on both sides
EDGES = [s['out_in'] for s in EDL[1:]]
def edl_pair(b):
    k = min(range(len(EDGES)), key=lambda i: abs(EDGES[i] - b))
    if abs(EDGES[k] - b) < 0.06: return EDL[k], EDL[k + 1]
    return None, None
INTERNAL = [S(38.30), S(13.55), S(51.15)]
_frozen = {}
def edited(t, fi):
    img = None
    for k in range(1, len(SCENES)):
        b = SCENES[k][0]
        if abs(t - b) < XD / 2:
            A, B = edl_pair(b)
            w = ss((t - (b - XD / 2)) / XD)
            ia = render_scene(SCENES[k - 1][1], t, A); ib = render_scene(SCENES[k][1], t, B)
            img = ia * (1 - w) + ib * w; break
    if img is None:
        for b in INTERNAL:
            if 0 <= t - b < XD:
                if b not in _frozen: _frozen[b] = render_scene(fn_at(b - 1 / FPS), b - 1 / FPS)
                w = ss((t - b) / XD); img = _frozen[b] * (1 - w) + render_scene(fn_at(t), t) * w; break
    if img is None: img = render_scene(fn_at(t), t)
    return np.clip(img + GRAIN[fi % len(GRAIN)] * 0.016, 0, 1)

def frame(t, fi):
    img = edited(t, fi)
    if t < 0.12: img = img * eo_cubic(prog(t, 0, 0.12))
    if t > T_TOTAL - 0.3: img = img * (1 - eo_cubic(prog(t, T_TOTAL - 0.3, T_TOTAL)))
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)

if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'still':
        out = os.environ.get('SD', 'stills'); os.makedirs(out, exist_ok=True)
        for ts in sys.argv[2:]:
            t = float(ts); cv2.imwrite(f'{out}/f_{t:05.2f}.jpg', cv2.cvtColor(frame(t, int(t * FPS)), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 88])
    elif mode == 'seg':
        n0, n1, outp = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
        pr = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{OW}x{OH}', '-r', '30000/1001',
                               '-i', '-', '-c:v', 'libx264', '-crf', '12', '-preset', 'medium', '-pix_fmt', 'yuv420p', outp], stdin=subprocess.PIPE)
        for n in range(n0, n1): pr.stdin.write(frame(n / FPS, n).tobytes())
        pr.stdin.close(); pr.wait(); print('ok', outp)
