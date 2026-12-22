"""Original score + sound design, synthesised from scratch on the edit's beat grid, then ducked and mixed.

usage: python3 audio.py SOURCE.mp4 OUTDIR     -> speech.wav music.wav sfx.wav mix.wav (48 kHz / 24 bit stereo)
"""
import json, os, subprocess, sys
import numpy as np
import soundfile as sf
from scipy.signal import butter, fftconvolve, lfilter, sosfilt, sosfiltfilt
from timeline import E, FPS, HERE, N, Q, SPEECH, b

SR = 48000
L = int(N / FPS * SR)
rng = np.random.default_rng(7)
F1 = 43.654


def T(d): return np.arange(int(d * SR)) / SR
def noise(n): return rng.standard_normal(n)
def st(x, pan=0.0):
    a = (pan + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)], 1) * 1.2
def filt(x, kind, f, order=2):
    return sosfilt(butter(order, np.array(f) / (SR / 2), kind, output="sos"), x, axis=0)
def lp(x, f, o=2): return filt(x, "lowpass", f, o)
def hp(x, f, o=2): return filt(x, "highpass", f, o)
def bp(x, a, c, o=2): return filt(x, "bandpass", (a, c), o)
def drive(x, g): return np.tanh(x * g) / np.tanh(g)
def fade(x, a=0.002, r=0.01):
    x = x.copy(); na, nr = max(int(a * SR), 1), max(int(r * SR), 1)
    x[:na] = (x[:na].T * np.linspace(0, 1, na)).T; x[-nr:] = (x[-nr:].T * np.linspace(1, 0, nr)).T
    return x
def sweep_sine(f, amp): return np.sin(2 * np.pi * np.cumsum(f) / SR) * amp
def reverb_ir(d, bright, pre=0.012):
    t = T(d); n = np.stack([noise(len(t)), noise(len(t))], 1) * np.exp(-6.9 * t / d)[:, None]
    n = lp(hp(n, 180), bright); n = np.vstack([np.zeros((int(pre * SR), 2)), n]); return n / np.sqrt((n ** 2).sum(0))
ROOM, HALL = reverb_ir(0.5, 6500), reverb_ir(2.2, 4200, 0.02)
def wet(x, ir, mix):
    x = st(x) if x.ndim == 1 else x
    w = np.stack([fftconvolve(x[:, c], ir[:, c]) for c in (0, 1)], 1); w[:len(x)] = w[:len(x)] * mix + x; w[len(x):] *= mix
    return w
def tv_noise(d, f0, f1, q=0.6, shape=None, power=1.0):
    """band noise whose centre glides f0 -> f1 (crossfaded filter bank, click free)"""
    n = int(d * SR); x = noise(n); u = np.linspace(0, 1, n) ** power
    f = f0 * (f1 / f0) ** u; cs = np.geomspace(min(f0, f1) * .8, max(f0, f1) * 1.25, 14); y = np.zeros(n)
    lf, lc = np.log(f), np.log(cs); w = (lc[1] - lc[0]) * 1.25
    for c, l in zip(cs, lc):
        y += bp(x, c * (1 - q / 2), min(c * (1 + q / 2), 21000), 1) * np.exp(-0.5 * ((lf - l) / w) ** 2)
    return y / (np.abs(y).max() + 1e-9) * (shape(np.linspace(0, 1, n)) if shape else 1)


class Bus:
    def __init__(s): s.x = np.zeros((L + SR * 4, 2))
    def add(s, t, y, g=1.0, pan=0.0):
        y = st(y, pan) if y.ndim == 1 else y
        i = int(round(t * SR)); j0 = max(0, -i); i = max(i, 0); m = min(len(y) - j0, len(s.x) - i)
        if m > 0: s.x[i:i + m] += y[j0:j0 + m] * g


# ---------------------------------------------------------------- instruments
def kick():
    t = T(0.42); f = 47 + 150 * np.exp(-t * 38) + 60 * np.exp(-t * 140)
    y = sweep_sine(f, np.exp(-t * 9.5)); y += hp(noise(len(t)), 2500) * np.exp(-t * 420) * .35
    return fade(drive(y, 2.2))
def sub808(f, d, glide=None):
    t = T(d); fr = f * (1 + 0.9 * np.exp(-t * 55))
    if glide: fr = fr * np.where(t > d * .55, (glide / f) ** np.clip((t - d * .55) / (d * .2), 0, 1), 1)
    y = sweep_sine(fr, np.exp(-t * 1.9 / max(d, .3)))
    y = drive(y, 3.2) * .8 + lp(drive(y, 9), 900) * .22      # harmonics so it reads on phone speakers
    return fade(y, .003, .05)
def snare():
    t = T(0.34); y = sweep_sine(185 + 90 * np.exp(-t * 60), np.exp(-t * 24)) * .7
    y += bp(noise(len(t)), 1300, 9000) * np.exp(-t * 17) * .8
    c = bp(noise(len(t)), 900, 3200) * sum(np.where(t >= d, np.exp(-(t - d) * 95), 0) for d in (0, .011, .023)) * .55
    return wet(fade(drive(y + c, 1.6)), ROOM, .35)
def hat(open_=False):
    t = T(.28 if open_ else .055)
    m = sum(np.sign(np.sin(2 * np.pi * f * t + i)) for i, f in enumerate((4133, 5417, 6389, 7841, 9203, 10331)))
    return fade(hp(m * .12 + noise(len(t)) * .5, 7600, 4) * np.exp(-t * (13 if open_ else 85)))
def taiko(f=78, v=1.0):
    t = T(1.1); y = sweep_sine(f * (1 + .7 * np.exp(-t * 28)), np.exp(-t * 6.2)) + .35 * sweep_sine(f * 1.59 * (1 + .3 * np.exp(-t * 30)), np.exp(-t * 11))
    y += lp(noise(len(t)), 700) * np.exp(-t * 48) * 1.1 + bp(noise(len(t)), 1800, 5200) * np.exp(-t * 150) * .4
    return wet(fade(drive(y, 1.5) * v), HALL, .30)
def pluck(f, d=.5, bright=.55):
    n = int(d * SR); p = SR / f; k = int(p - .5); ex = lp(noise(k), 1500 + 9000 * bright); ex = ex - ex.mean()
    x = np.zeros(n); x[:k] = ex[:min(k, n)] if k <= n else ex[:n]
    a = np.zeros(k + 2); a[0] = 1; g = 0.992; fr = p - .5 - k; a[k] = -g * (.5 + .5 * (1 - fr) - .25); a[k + 1] = -g * (1 - (.5 + .5 * (1 - fr) - .25))
    y = lfilter([1], a, x); y = y / (np.abs(y).max() + 1e-9); return fade(drive(y, 1.4) * np.exp(-T(d)[:n] * 3.0), .001, .04)
def saws(f, d, det=.012, v=7):
    t = T(d); y = np.zeros((len(t), 2))
    for i in range(v):
        k = f * (1 + det * (i / (v - 1) - .5) * 2); ph = (k * t + rng.random()) % 1; y += st(2 * ph - 1, (i / (v - 1) - .5) * 1.5)
    return y / v
def braam(f, d=1.3):
    t = T(d); e = np.minimum(t / .018, 1) * np.exp(-t * 2.4)
    y = sum(saws(f * m, d, .009) * g for m, g in ((1, 1), (2, .8), (3, .35), (4, .25)))
    lo, hi = lp(y, 420), lp(y, 2600); w = np.exp(-t * 5)[:, None]
    return wet(fade(drive((lo * (1 - w) + hi * w) * 2.6, 1.5) * e[:, None], .004, .1), HALL, .35)
def pad(fs, d):
    y = sum(saws(f, d, .007, 5) for f in fs) / len(fs); t = T(d)
    return lp(y, 850) * np.minimum(np.minimum(t / .25, 1), np.maximum(d - t, 0) / .3).clip(0, 1)[:, None]


# ---------------------------------------------------------------- effects
def boom(d=2.0, f=40, top=.8):
    t = T(d); y = sweep_sine(f + 95 * np.exp(-t * 17), np.exp(-t * 2.8 / d * 1.4)); y = drive(y, 2.6)
    y += lp(noise(len(t)), 1400) * np.exp(-t * 20) * .8 + hp(noise(len(t)), 1800) * np.exp(-t * 60) * top
    return wet(fade(y, .001, .2), HALL, .4)
def subdrop(d=1.2):
    t = T(d); return fade(drive(sweep_sine(28 + 62 * np.exp(-t * 3.2), np.exp(-t * 2.2)), 2.0), .004, .2)
def whoosh(d=.45, f0=300, f1=5200, peak=.62, pan=(-.7, .7)):
    sh = lambda u: np.where(u < peak, (u / peak) ** 2.4, ((1 - u) / (1 - peak)) ** 1.5)
    n = tv_noise(d, f0, f1, .9, sh); n += lp(tv_noise(d, f0 * .4, f1 * .25, .9, sh), 900) * .7
    p = (np.linspace(pan[0], pan[1], len(n)) + 1) * np.pi / 4
    return wet(np.stack([n * np.cos(p), n * np.sin(p)], 1) * .8, ROOM, .25)
def riser(d, f0=200, f1=7000):
    u = np.linspace(0, 1, int(d * SR)); n = tv_noise(d, f0, f1, .8, lambda x: x ** 2.2)
    tone = sweep_sine(110 * 2 ** (2.2 * u ** 1.6), u ** 2.5) * .25; trem = 1 - .5 * (np.sin(2 * np.pi * np.cumsum(6 + 26 * u ** 2) / SR) > 0) * u
    return fade(st(lp((n + tone) * trem, 9000)), .02, .006)
def slash():
    d = .55; t = T(d); y = tv_noise(d, 9500, 1500, .7, lambda u: np.minimum(u / .03, 1) * np.exp(-u * 7)) * 1.1
    for f in (2310, 3475, 4890, 6620, 8130): y += np.sin(2 * np.pi * f * (1 - .015 * t) * t + f) * np.exp(-t * (10 + f / 900)) * .13
    return wet(fade(y), HALL, .35)
def clang(f=310, d=.8):
    t = T(d); y = sum(np.sin(2 * np.pi * f * m * t + m) * np.exp(-t * k) * g for m, k, g in ((1, 9, .6), (2.76, 13, .45), (5.4, 20, .35), (8.93, 30, .22), (1.51, 11, .3)))
    y += bp(noise(len(t)), 700, 5000) * np.exp(-t * 70) * .9 + sweep_sine(70 + 80 * np.exp(-t * 40), np.exp(-t * 16)) * 1.0
    return wet(fade(drive(y, 1.4)), ROOM, .45)
def tick(f=2600, d=.022):
    t = T(d); return fade(np.sin(2 * np.pi * f * t) * np.exp(-t * 260) + hp(noise(len(t)), 5000) * np.exp(-t * 500) * .5, .0005, .003)
def flap():
    t = T(.05); return fade(bp(noise(len(t)), 900, 6200) * np.exp(-t * 130) + np.sin(2 * np.pi * 420 * t) * np.exp(-t * 110) * .5, .0005, .01)
def shutter():
    y = np.zeros(int(.2 * SR))
    for d, g in ((0, 1), (.052, .75), (.071, .4)):
        t = T(.05); k = bp(noise(len(t)), 1500, 9000) * np.exp(-t * 170) + np.sin(2 * np.pi * 1150 * t) * np.exp(-t * 190) * .4; i = int(d * SR); y[i:i + len(k)] += k * g
    return wet(y, ROOM, .3)
def reverse(x): return x[::-1].copy()
def thud(): t = T(.4); return wet(fade(drive(sweep_sine(62 + 130 * np.exp(-t * 45), np.exp(-t * 13)) + lp(noise(len(t)), 2400) * np.exp(-t * 60) * .9, 1.8)), ROOM, .3)
def paper(d=.22):
    n = int(d * SR); g = np.repeat(rng.random(n // 90 + 1), 90)[:n]; return fade(hp(noise(n), 2200) * g ** 2 * np.linspace(1, .3, n), .003, .03)
def key(): t = T(.035); return fade(bp(noise(len(t)), 1400 + 900 * rng.random(), 7000) * np.exp(-t * 190) + np.sin(2 * np.pi * (300 + 90 * rng.random()) * t) * np.exp(-t * 160) * .5, .0005, .005)
def click(): return np.concatenate([tick(3400, .02), np.zeros(int(.055 * SR)), tick(2500, .02) * .6])
def bell(f, d=.9, g=5.5): t = T(d); return wet(fade((np.sin(2 * np.pi * f * t + 1.6 * np.sin(2 * np.pi * f * 3.01 * t) * np.exp(-t * 9))) * np.exp(-t * g)), HALL, .35)
def spray(d=.3): return fade(tv_noise(d, 2600, 6400, .9, lambda u: np.minimum(u / .12, 1) * (1 - u) ** .6), .004, .03)
def glass():
    d = 1.5; n = int(d * SR); y = np.zeros((n, 2)); t0 = np.concatenate([[0] * 14, rng.exponential(.23, 150)])
    for s in t0:
        if s > d - .1: continue
        f = rng.uniform(2400, 11500); k = T(rng.uniform(.03, .22)); g = np.sin(2 * np.pi * f * k) * np.exp(-k * rng.uniform(20, 70)) * rng.uniform(.1, .5) * np.exp(-s * 1.7)
        i = int(s * SR); m = min(len(g), n - i); y[i:i + m] += st(g[:m], rng.uniform(-.9, .9))
    t = T(d); y += st(hp(noise(n), 3000) * np.exp(-t * 26)) * 1.0; return wet(y, HALL, .25)
def heartbeat():
    y = np.zeros(int(.5 * SR)); 
    for d, g in ((0, 1), (.17, .7)): t = T(.22); i = int(d * SR); y[i:i + len(t)] += sweep_sine(46 + 40 * np.exp(-t * 40), np.exp(-t * 18)) * g
    return y


# ---------------------------------------------------------------- score
def music():
    dr, bs, tn = Bus(), Bus(), Bus()
    K, S, H, O = kick(), snare(), hat(), hat(True)
    n = lambda s: F1 * 2 ** (s / 12)
    root = lambda bar: {0: 0, 1: 0, 2: 8, 3: 7}[bar % 4] if bar % 4 != 2 else -4
    full = [(4, 11), (14, 31), (45, 59.4), (62, 64)]                     # beats with the full kit
    on = lambda k, R: any(a - 1e-6 <= k < z for a, z in R)
    kicks = (0, 1.5, 2.75, 4, 5.25, 5.5, 7.0)                            # two-bar pattern
    kt = []
    for bar2 in range(8):
        for p in kicks:
            k = bar2 * 8 + p
            if on(k, full): dr.add(b(k), K, .95); kt.append(b(k))
        for p, ln in ((0, 1.4), (1.5, 1.1), (2.75, 1.1), (4, 1.2), (5.5, 1.4), (7, .9)):
            k = bar2 * 8 + p
            if on(k, full): bs.add(b(k), sub808(n(root(int(k // 4))) * (1 if root(int(k // 4)) >= 0 else 1), ln * Q, n(root(int(k // 4)) + 12) if p == 7 else None), .62)
        for p in (2, 6):
            if on(bar2 * 8 + p, full): dr.add(b(bar2 * 8 + p), S, .62)
    for k2 in range(128):                                                # hats: 8ths, rolls into bar ends
        k = k2 / 2
        if on(k, full + [(35, 40.5)]):
            dr.add(b(k), H, (.20 if k2 % 2 == 0 else .13) * (.6 if 34 < k < 41 else 1), .25)
            if k % 8 in (3.5, 6.5) and k < 59: [dr.add(b(k + j / 6), H, .07 + .03 * j, -.3) for j in range(1, 3)]
        if on(k, full) and k % 8 == 5: dr.add(b(k), O, .13, -.25)
    for k, v, f in ((4, 1, 74), (7, .8, 74), (7.5, .5, 96), (14, .9, 74), (15.5, .5, 96), (20, .7, 74), (23, .55, 96), (23.5, .7, 84), (24, 1.1, 66), (27, .95, 74), (28, .95, 66),
                    (31, .7, 74), (32, 1.0, 62), (45, .9, 74), (47, .9, 66), (52, .7, 74), (54, .95, 74), (55.5, .5, 96), (58, 1, 66), (59, .5, 96), (59.33, .6, 96), (59.66, .75, 96), (62, 1.1, 62)):
        dr.add(b(k), taiko(f, v), .42)
    ost = (0, 0, 7, 0, 3, 0, 2, -1 + 0)                                  # plucked ostinato, 8ths
    for k2 in range(128):
        k = k2 / 2; r = root(int(k // 4)); s = ost[k2 % 8]
        if on(k, [(0, 2.9), (4, 11), (14, 31), (45, 59.4), (62, 64)]):
            tn.add(b(k), pluck(n(24 + r + s), .42, .30 + .4 * (k2 % 4 == 0)), .20 * (1.25 if k2 % 4 == 0 else .85), -.35 if k2 % 2 else .35)
    arp = (0, 3, 7, 12, 15, 12, 7, 3)
    for j in range(28):                                                  # round-robin section: rising 16th arpeggio
        k = 34 + j / 4; s = arp[j % 8] + (0 if j < 14 else 12 if j > 21 else 5)
        tn.add(b(k), wet(pluck(n(36 + s), .5, .8), ROOM, .4), .10 + .005 * j, np.sin(j) * .6)
    for k, d, fs in ((0, 3, (0, 7)), (4, 7, (0, 3, 7)), (14, 6, (0, 3, 8)), (20, 4, (-1, 4, 7)), (24, 7, (0, 3, 7)), (34, 7, (0, 3, 7)), (41, 4, (-4, 3, 8)), (45, 8, (0, 3, 7)), (53, 6.4, (-1, 4, 7)), (62, 2, (0, 7))):
        tn.add(b(k), pad([n(24 + f) for f in fs], d * Q + .15), .16)
    for k, f, g in ((4, 0, .50), (14, 0, .34), (24, 0, .52), (27, -4, .46), (28, -5, .50), (45, 0, .34), (54, 0, .40), (58, -1, .46), (62, 0, .55)):
        tn.add(b(k), braam(n(12 + f)), g)
    # freeze: the track is sucked down into a low-pass; before BAM it cuts out completely
    side = np.ones(len(bs.x)); tt = np.arange(len(side)) / SR
    for k in kt: d = tt - k; side *= 1 - .75 * np.where((d >= 0) & (d < .3), np.exp(-np.maximum(d, 0) * 14), 0)
    m = dr.x + (bs.x + tn.x * .9) * side[:, None]
    lo = lp(m, 260, 4); g = np.interp(tt, [b(11) - .02, b(11) + .10, b(13) + .25, b(13) + .38], [0, 1, 1, 0])
    m = m * (1 - g[:, None]) + lo * g[:, None] * 1.3
    cut = np.interp(tt, [0, b(3), b(4) - .06, b(4) - .01, b(4), b(59.72), b(59.76), b(60) + 2.2 * Q, b(62)], [1, 1, .35, .35, 1, 1, 0, 0, 1])
    m = m * np.where(tt < b(62) - .012, cut, 1)[:, None]
    m = np.stack([drive(m[:, c] * .9, 1.25) for c in (0, 1)], 1)
    x = int(.012 * SR); m[:x] *= np.linspace(0, 1, x)[:, None]
    # the tail wraps to the head so the loop has no hole
    tail = m[L:L + int(.6 * SR)].copy(); m = m[:L]; m[:len(tail)] += tail * .5
    return m


def sfx():
    s = Bus(); e = E
    imp = boom()
    s.add(0.0, whoosh(.40, 2500, 300, .12), .30)                          # lands out of the loop whip
    riser(.96), whoosh(.32, 400, 6500), slash(), subdrop()                # V1 hook cut, not used: only keeps the noise generator in step, so every later sound is the V1 sound
    for i in range(9): s.add(e["sign"] + .01 + i * .034, tick(1700 + 90 * i), .13, -.5 + i * .11)     # 500 reels
    for i, t in enumerate(e["five"]): s.add(t, clang(300 - 26 * i), .44 if i else .60, -.45 + .3 * i)
    s.add(e["five"][3] + .14, bell(1396.9, 1.0), .10); s.add(e["five"][0], imp, .42)
    for i in range(10): s.add(e["flip"] - .20 + i * .030, flap(), .34, -.5 + i * .11)
    s.add(e["flip"], clang(230), .50); s.add(e["flip"], thud(), .6)
    s.add(e["broll"] - .20, whoosh(.42, 300, 6000, .5), .62)
    s.add(e["freeze"] - .30, reverse(whoosh(.3, 5000, 700, .2)), .30); s.add(e["freeze"], shutter(), .95); s.add(e["freeze"], boom(1.2, 44, .3), .45)
    s.add(e["freeze"] + .08, heartbeat(), .55); s.add(e["freeze"] + .10, spray(.2), .12)
    s.add(e["release"] - .26, riser(.27, 500, 9000), .30); s.add(e["release"], whoosh(.40, 500, 7000, .35), .60)
    for i, t in enumerate(e["floor1"]): s.add(t - .02, spray(.22), .26, -.4 + .4 * i); s.add(t, thud(), .55 + .1 * i)
    s.add(e["floor2"] - .03, spray(.30), .30); s.add(e["floor2"], imp, .36); s.add(e["floor2"], thud(), .7)
    s.add(e["aroll"] - .14, whoosh(.34, 500, 6000, .5, (.7, -.7)), .5)
    s.add(e["ruler_in"], whoosh(.22, 900, 4000, .4, (.5, 0)), .22)
    for v in range(0, 91, 3):                                             # weight ruler: ticks follow its easing
        u = v / 91; s.add(e["ruler_run"] + (1 - (1 - u) ** (1 / 2.2)) * (e["kilo"] - e["ruler_run"]), tick(1500 + 14 * v, .018), .10 + .0012 * v, -.4 + u * .8)
    s.add(e["kilo"], imp, .70); s.add(e["kilo"], clang(196), .42)
    s.add(e["zoom_in"] - .16, whoosh(.30, 400, 7500, .55), .62); s.add(e["zoom_in"] + .02, bell(1046.5, .8), .09); s.add(e["zoom_in"] + .05, tv_noise(.4, 3000, 11000, .7, lambda u: np.sin(np.pi * u) ** 2), .10)
    s.add(e["grand"] - .22, whoosh(.34, 6000, 500, .62), .40)
    s.add(e["grand"], imp, .66); s.add(e["grand"], clang(262), .5, -.2); s.add(e["prix"], clang(196), .55, .2); s.add(e["prix"], imp, .5)
    s.add(e["insert"] - .10, whoosh(.24, 700, 8000, .45), .45); s.add(e["insert"], shutter(), .45)
    s.add(e["cut2"] - .015, slash(), .72); s.add(e["cut2"], boom(1.0, 46, .5), .5)
    s.add(e["rr_in"], whoosh(.36, 5000, 350, .55, (.6, -.2)), .5); s.add(e["rr"], thud(), .5)
    sc = (0, 3, 7, 10, 12, 15)
    for i in range(6): s.add(e["rr"] + .06 + i * .075, bell(523.25 * 2 ** (sc[i] / 12), .5, 9), .12, np.sin(i * 1.05) * .7)
    s.add(e["rr"] + .52, whoosh(.90, 900, 3200, .55, (.1, -.1)), .10)            # the light running round the circle
    for i, f in enumerate((.30, .41, .50, .59, .70)): s.add(e["rr"] + .50 + .95 * f, bell(1046.5 * 2 ** (sc[i] / 12), .3, 14), .055, np.sin((i + 1) * 1.05) * .7)
    for i in range(6): s.add(e["edges"] + i * .095, whoosh(.12, 2500, 9000, .5, (0, np.sin(i * 1.05))), .16); s.add(e["edges"] + .07 + i * .095, bell(698.46 * 2 ** (sc[i] / 12), .5, 8), .14, np.sin(i * 1.05) * .7)
    for i in range(9): s.add(e["all"] + .02 + i * .042, tick(2200 + 170 * i, .02), .14, np.sin(i * 2.1) * .8)
    s.add(e["rr_out"] - .46, riser(.46, 400, 8000), .34); s.add(e["rr_out"], boom(1.6, 40, .4), .5); s.add(e["rr_out"] - .08, whoosh(.4, 6000, 300, .25), .45)
    s.add(e["ticket"] - .55, riser(.55), .30); s.add(e["ticket"] - .28, whoosh(.40, 400, 5000, .68, (.8, 0)), .5); s.add(e["ticket"], paper(), .40); s.add(e["ticket"], thud(), .4)
    s.add(e["stamp"], imp, .62); s.add(e["stamp"], thud(), .9); s.add(e["stamp"] + .10, paper(.20), .28); s.add(e["stamp"] + .22, paper(.22), .16, -.5); s.add(e["stamp"] + .34, paper(.22), .13, .5)
    s.add(17.62, paper(.25), .34); s.add(17.66, whoosh(.3, 500, 4500, .5, (0, .8)), .35)
    s.add(e["search"] - .06, whoosh(.24, 700, 3800, .5, (-.6, 0)), .28)
    t0, t1 = e["type"]
    for i in range(14): s.add(t0 + (t1 - t0) * i / 13, key(), .26 + .08 * rng.random(), -.2 + .03 * i)
    s.add(e["click"], click(), .55); s.add(e["check"], bell(1046.5, .7, 7), .16); s.add(e["check"] + .07, bell(1567.98, .9, 6), .16)
    s.add(e["date"] - .30, whoosh(.36, 400, 5000, .75), .42); s.add(e["date"], imp, .62); s.add(e["date"], clang(230), .5)
    for i in range(6): s.add(e["date"] - .16 + i * .028, flap(), .28, -.4 + i * .15)
    t = T(.36); s.add(e["pin"], sweep_sine(1500 * np.exp(-t * 3.0) + 260, np.minimum(t / .03, 1) * .5) * np.linspace(1, .5, len(t)), .10)
    for i in range(6): s.add(e["hall"] - .36 + i * .030, flap(), .26, -.4 + i * .15)
    s.add(e["hall"], imp, .60); s.add(e["hall"], clang(174), .52); s.add(e["hall"] + .12, bell(392, .8), .10)
    s.add(e["bam"] - .62, riser(.61, 250, 10000), .50); s.add(e["bam"] - .22, whoosh(.24, 300, 5000, .8), .5)
    s.add(e["bam"], boom(2.4, 34, 1.0), 1.15); s.add(e["bam"], subdrop(1.5), .9); s.add(e["bam"] - .004, glass(), .55); s.add(e["bam"], clang(120, 1.2), .5)
    s.add(e["brutal"], imp, .66); s.add(e["brutal"] - .24, whoosh(.3, 500, 4200, .7), .3)
    s.add(e["loop"] - .10, whoosh(.40, 300, 6500, .85), .55)
    amb = lp(hp(noise(len(s.x)), 90), 500) * .006; s.x += st(amb)
    s.add(e["sign"] - .02, whoosh(.24, 3200, 600, .55), .16)              # soft air under the pull-back to the sign
    return s.x[:L]


# ---------------------------------------------------------------- speech + mix
def speech(src, tmp):
    chain = ("highpass=f=85,afftdn=nr=9:nf=-46:tn=1,equalizer=f=240:t=q:w=1.1:g=-2.2,equalizer=f=3600:t=q:w=1.1:g=2.6,equalizer=f=9500:t=q:w=.9:g=1.6,"
             "acompressor=threshold=-23dB:ratio=3.2:attack=6:release=110:makeup=4,deesser=i=0.35,alimiter=limit=0.89:attack=2:release=40:level=0")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vn", "-ar", str(SR), "-ac", "2", "-af", chain, "-c:a", "pcm_f32le", tmp], check=True)
    x, _ = sf.read(tmp); y = np.zeros((L, 2)); f = int(.010 * SR)
    for a, z, o in SPEECH:
        k = x[int(a * SR):int(z * SR) + f].copy(); k[:f] *= np.linspace(0, 1, f)[:, None]; k[-f:] *= np.linspace(1, 0, f)[:, None]
        i = int(o * SR); m = min(len(k), L - i); y[i:i + m] += k[:m]
    return y


def follower(x, att, rel):
    e = np.abs(x).max(1); h = 48; e = e[:len(e) // h * h].reshape(-1, h).max(1); out = np.zeros(len(e)); v = 0
    a, r = np.exp(-1 / (att * 1000)), np.exp(-1 / (rel * 1000))
    for i, k in enumerate(e): v = k + (v - k) * (a if k > v else r); out[i] = v
    return np.interp(np.arange(len(x)), np.arange(len(out)) * h + h / 2, out)


def lufs(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    t = r[r.rindex("Summary"):]; g = lambda k: float(t.split(k)[1].split()[0]); return g("I:"), g("Peak:")


if __name__ == "__main__":
    src, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
    sp = speech(src, out + "/_sp.wav"); mu, fx = music(), sfx()
    def norm(x, target, name):
        sf.write(f"{out}/{name}.wav", x, SR, subtype="FLOAT"); i, _ = lufs(f"{out}/{name}.wav"); return x * 10 ** ((target - i) / 20)
    sp = norm(sp, -15.5, "speech"); mu = norm(mu, -17.5, "music"); fx = norm(fx, -19.57, "sfx")      # -19.0 in V1; the hook cut is gone, this keeps every other effect at its V1 level
    env = np.clip(follower(sp, .008, .20) / .22, 0, 1)
    mu *= 10 ** (-9.5 * env / 20)[:, None]; fx *= 10 ** (-3.0 * env / 20)[:, None]
    # keep the vocal band clear while someone speaks
    mid = sosfiltfilt(butter(2, [900 / 24000, 4200 / 24000], "bandpass", output="sos"), mu, axis=0); mu -= mid * (.45 * env)[:, None]
    sf.write(out + "/_fx.wav", fx, SR, subtype="FLOAT"); subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out + "/_fx.wav", "-af", "alimiter=limit=0.62:attack=1:release=80:level=0", "-c:a", "pcm_f32le", out + "/_fxl.wav"], check=True); fx = sf.read(out + "/_fxl.wav")[0][:len(sp)]
    mix = sp + mu + fx
    sf.write(out + "/mix_raw.wav", mix, SR, subtype="FLOAT"); i, _ = lufs(out + "/mix_raw.wav"); g = 10 ** ((-13.6 - i) / 20)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out + "/mix_raw.wav", "-af", f"volume={g:.5f},aresample=192000,alimiter=limit=0.84:attack=1.5:release=60:level=0,aresample={SR}", "-c:a", "pcm_s24le", out + "/mix.wav"], check=True)
    for n, x in (("speech", sp), ("music", mu), ("sfx", fx)): sf.write(f"{out}/{n}.wav", np.clip(x * g, -1, 1), SR, subtype="PCM_24")
    print("mix LUFS / peak dBTP", lufs(out + "/mix.wav"), "| stems", {n: lufs(f"{out}/{n}.wav") for n in ("speech", "music", "sfx")})
    print("speech over music+sfx while speaking: %.1f dB" % (10 * np.log10((sp[env > .5] ** 2).mean() / ((mu + fx)[env > .5] ** 2).mean())))
    for f in ("_sp.wav", "_fx.wav", "_fxl.wav", "mix_raw.wav"): os.remove(f"{out}/{f}")
