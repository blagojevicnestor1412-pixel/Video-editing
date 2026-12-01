"""Original score + SFX (all synthesized here -> fully owned, no third-party samples) and final mix."""
import numpy as np, subprocess, wave
from scipy.signal import butter, sosfilt, fftconvolve
from timing import *

SR = 48000; N = int(DURATION * SR)
rng = np.random.default_rng(5)
def tt(n): return np.arange(n) / SR
def wr(path, x):
    x = np.clip(x, -1, 1); y = (x * 32767).astype(np.int16)
    if y.ndim == 1: y = np.stack([y, y], 1)
    with wave.open(path, 'wb') as f: f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR); f.writeframes(y.tobytes())
def bp(x, lo, hi, o=2): return sosfilt(butter(o, [lo, hi], 'bandpass', fs=SR, output='sos'), x)
def lp(x, fc, o=2): return sosfilt(butter(o, fc, 'lowpass', fs=SR, output='sos'), x)
def hp(x, fc, o=2): return sosfilt(butter(o, fc, 'highpass', fs=SR, output='sos'), x)
def env(n, a, d): t = tt(n); return np.minimum(t / max(a, 1e-4), 1) * np.exp(-np.maximum(t - a, 0) / d)
def sweep_noise(dur, f0, f1, bands=14, shape=None):
    """time-varying band-pass noise via a filterbank with moving gains (fast, smooth)."""
    n = int(dur * SR); x = rng.standard_normal(n); t = np.linspace(0, 1, n)
    fc = f0 * (f1 / f0) ** t; out = np.zeros(n)
    edges = np.geomspace(120, 12000, bands + 1)
    for lo, hi in zip(edges[:-1], edges[1:]):
        c = np.sqrt(lo * hi); g = np.exp(-(np.log(fc / c) / 0.45) ** 2)
        out += bp(x, lo, hi) * g
    if shape is not None: out *= shape(t)
    return out
_ir = None
def reverb(x, mix=0.25, dec=1.8):
    global _ir
    if _ir is None:
        n = int(SR * 2.4); _ir = lp(rng.standard_normal(n), 6000) * np.exp(-tt(n) / (dec / 4)); _ir /= np.sqrt((_ir ** 2).sum()) * 6
    return x * (1 - mix) + fftconvolve(x, _ir)[:len(x)] * mix

# ---------------------------------------------------------------- SFX palette
def whoosh(d=0.5, up=True, lo=250, hi=5000):
    return sweep_noise(d, lo if up else hi, hi if up else lo, shape=lambda t: np.sin(np.pi * t) ** (1.6 if up else 1.2)) * 1.4
def impact(d=1.8, f=46):
    n = int(d * SR); t = tt(n)
    body = np.sin(2 * np.pi * (f + 60 * np.exp(-t * 22)) * t) * np.exp(-t * 2.6)
    click = hp(rng.standard_normal(n), 1500) * np.exp(-t * 60) * 0.5
    return reverb(body + click, 0.3)
def bass_hit(d=1.0, f=52):
    n = int(d * SR); t = tt(n); return np.sin(2 * np.pi * (f + 80 * np.exp(-t * 30)) * t) * np.exp(-t * 4)
def tick(level=1.0):
    n = int(0.03 * SR); return hp(rng.standard_normal(n), 3000) * env(n, 0.0005, 0.005) * 0.6 * level
def mech_click():  # metallic, gear-like click
    n = int(0.25 * SR); t = tt(n); x = np.zeros(n)
    for f, a in ((2380, .5), (3710, .35), (5230, .25), (920, .4)): x += np.sin(2 * np.pi * f * t) * a * np.exp(-t * 38)
    x += hp(rng.standard_normal(n), 2500) * np.exp(-t * 120) * .6
    return x * 0.6
def gear_shift():  # moto gearbox "clunk"
    n = int(0.4 * SR); t = tt(n)
    thunk = np.sin(2 * np.pi * (90 + 40 * np.exp(-t * 40)) * t) * np.exp(-t * 18)
    mc = np.zeros(n); m = mech_click(); mc[:len(m)] = m
    return (thunk * 0.9 + mc * 0.8) * 0.8
def ui_blip(f=1500, f2=2250):
    n = int(0.16 * SR); t = tt(n)
    a = np.sin(2 * np.pi * f * t) * env(n, .002, .03); b = np.sin(2 * np.pi * f2 * t) * np.roll(env(n, .002, .04), int(.05 * SR))
    return (a + .8 * b) * .45
def pop():
    n = int(0.12 * SR); t = tt(n); return np.sin(2 * np.pi * (380 + 900 * np.exp(-t * 60)) * t) * env(n, .001, .03) * .6
def shimmer(d=1.0):
    n = int(d * SR); x = np.zeros(n); t = tt(n)
    for k in range(18):
        s = int(rng.uniform(0, d * .8) * SR); f = rng.uniform(2800, 7000); m = int(.25 * SR)
        g = np.sin(2 * np.pi * f * t[:m]) * env(m, .002, .05) * rng.uniform(.1, .25); e = min(n, s + m); x[s:e] += g[:e - s]
    return reverb(x, .45)
def riser(d=2.0):
    n = int(d * SR); t = np.linspace(0, 1, n)
    nz = sweep_noise(d, 300, 9000, shape=lambda t: t ** 2.4)
    tone = np.sin(2 * np.pi * np.cumsum(110 * 8 ** t) / SR) * t ** 3 * .25
    return nz * 1.2 + tone
def engine(d=1.4, rpm=(2200, 9500, 4200), peak=0.45):
    """Synthesized 4-stroke inline-4 rev: firing pulses -> resonant intake/exhaust filters."""
    n = int(d * SR); t = np.linspace(0, 1, n)
    r = np.where(t < peak, rpm[0] + (rpm[1] - rpm[0]) * (t / peak) ** 1.4, rpm[1] + (rpm[2] - rpm[1]) * ((t - peak) / (1 - peak)) ** 0.7)
    fire = r / 60 * 2                                   # 4 cyl / 2 revs
    ph = np.cumsum(fire) / SR; pulse = (np.sin(2 * np.pi * ph) > 0.6).astype(float) * (1 + .3 * rng.standard_normal(n))
    pulse += 0.5 * np.sin(2 * np.pi * ph) + 0.25 * np.sin(4 * np.pi * ph)
    x = bp(pulse, 60, 1800) + .6 * bp(pulse, 1800, 4500) * (r / rpm[1]) + .15 * hp(rng.standard_normal(n), 3000) * (r / rpm[1])
    x = np.tanh(x * 2.2) * np.minimum(t / .03, 1) * np.minimum((1 - t) / .25, 1)
    return lp(x, 6000) * .7

# ---------------------------------------------------------------- SFX timeline
sfx = np.zeros(N)
def put(x, t, g=1.0):
    s = int(t * SR)
    if s < 0: x = x[-s:]; s = 0
    e = min(N, s + len(x)); sfx[s:e] += x[:e - s] * g
C = CUE
put(engine(1.5), 0.0, .55); put(impact(), C['ma'] - .02, .75); put(bass_hit(), C['ma'], .5)
for k in ('ma', 'samo', 'gledam'): put(whoosh(.35, True, 600, 7000), C[k] - .22, .28)
put(whoosh(.9, True, 200, 3500), 1.35, .45); put(mech_click(), 2.5, .35)
put(whoosh(.5, False), S2 - .1, .35)
for k in range(9): put(tick(1.0 if k % 2 == 0 else .6), C['pet'] + .05 + k * .1, .8)
put(bass_hit(.8, 60), C['pet'] + .9, .45)
put(whoosh(.55, True, 400, 6000), C['pet'] + 1.0, .45)
for i in range(5): put(pop(), C['pet'] + 1.15 + i * .06, .35)
put(whoosh(.4, True, 500, 6000), C['cenu'] - .4, .3)
for k in range(12): put(tick(.8), C['cenu'] + k * .05, .55)
put(ui_blip(1300, 1950), C['cenu'] + .62, .45)
for k in range(14): put(mech_click() * .35, C['kilometara'] - .1 + k * .05, .5)
put(ui_blip(1600, 2400), C['kome'] + .1, .35)
put(whoosh(.45, True, 300, 5000), C['posaljes'] + .3, .45); put(pop(), C['posaljes'] + .82, .6); put(ui_blip(1800, 2700), C['posaljes'] + .9, .6)
put(whoosh(.5, False, 5000, 300), S3 - .55, .35)
put(whoosh(.75, True, 200, 4000), S3 - .1, .55); put(gear_shift(), S3 + .62, .6)
put(ui_blip(900, 1350), C['izdiktiras'] - .3, .5)
for i in range(4): put(pop(), C['izdiktiras'] + .1 + i * .24 + .7, .25)
put(mech_click(), C['ai'] - .05, .45); put(shimmer(1.2), C['ai'] + .1, .7)
put(ui_blip(2000, 3000), C['ai'] + .45, .35); put(ui_blip(2200, 3300), C['ai'] + .7, .3)
put(whoosh(.4, True, 800, 6000), C['sastavis'] - .05, .3); put(mech_click(), C['oglas2'] + .45, .45)
put(whoosh(.6, True, 200, 3000), S4 - .2, .5)
for k in ('motori', 'kvadovi', 'oprema', 'servisi'): put(gear_shift(), C[k] - .02, .7); put(whoosh(.3, True, 500, 5000), C[k] - .3, .22)
put(whoosh(.6, False, 4000, 250), C['sve'] - .3, .45); put(impact(1.2, 55), C['sve'] + .05, .45)
put(riser(1.9), C['kupimotor'] - 1.9, .38)
put(impact(2.2, 42), C['kupimotor'] - .05, .95); put(engine(1.0, (3000, 11000, 5000), .35), C['kupimotor'] - .05, .45)
put(mech_click(), C['kupimotor'] + .55, .7); put(ui_blip(1200, 1800), C['preuzmi'] - .05, .45)
put(pop(), C['preuzmi'] + .25, .4); put(pop(), C['preuzmi'] + .35, .4)
put(ui_blip(1000, 1500), C['znamo'] - .05, .25)
put(bass_hit(1.4, 45), C['vo_end'] + .35, .6); put(engine(.8, (2500, 7000, 2000), .3), C['vo_end'] + .3, .25)

# ---------------------------------------------------------------- original score (D minor, 96 BPM, downbeat on logo hit)
BPM = 96; BEAT = 60 / BPM; PHASE = C['kupimotor'] % BEAT
def beats(a, b, step=1.0):
    k = np.ceil((a - PHASE) / (BEAT * step)); out = []
    while PHASE + k * BEAT * step < b: out.append(PHASE + k * BEAT * step); k += 1
    return out
mus = np.zeros(N); drums = np.zeros(N); bass = np.zeros(N)
def madd(buf, x, t, g=1.0):
    s = int(t * SR)
    if s >= N or s + len(x) <= 0: return
    if s < 0: x = x[-s:]; s = 0
    e = min(N, s + len(x)); buf[s:e] += x[:e - s] * g
mtof = lambda m: 440 * 2 ** ((m - 69) / 12)
def pad(freqs, d):
    n = int(d * SR); t = tt(n); x = np.zeros(n)
    for f in freqs:
        for det in (-0.12, 0, 0.11): x += np.sign(np.sin(2 * np.pi * f * 2 ** (det / 12) * t + rng.uniform(0, 6))) * .18 + np.sin(2 * np.pi * f * 2 ** (det / 12) * t) * .4
    x = lp(x, 1400); a = np.minimum(t / 0.6, 1) * np.minimum((d - t) / 0.8, 1); return x * np.clip(a, 0, 1) / len(freqs)
def pluck(f, d=0.5):
    n = int(d * SR); t = tt(n); x = (np.sin(2 * np.pi * f * t) + .5 * np.sin(4 * np.pi * f * t) * np.exp(-t * 12)) * env(n, .003, .16)
    return x
def kick():
    n = int(.5 * SR); t = tt(n); return np.sin(2 * np.pi * (48 + 110 * np.exp(-t * 35)) * t) * np.exp(-t * 7) + hp(rng.standard_normal(n), 3000) * np.exp(-t * 200) * .2
def hat(o=False):
    n = int((.25 if o else .06) * SR); t = tt(n); return hp(rng.standard_normal(n), 7000) * np.exp(-t * (14 if o else 70)) * .35
def clap():
    n = int(.4 * SR); t = tt(n); x = bp(rng.standard_normal(n), 900, 4000)
    e = sum(np.exp(-np.maximum(t - o, 0) * 60) * (t >= o) for o in (0, .012, .024)) + np.exp(-np.maximum(t - .03, 0) * 9) * (t >= .03) * .5
    return reverb(x * e, .3) * .5
def sub(f, d):
    n = int(d * SR); t = tt(n); return np.sin(2 * np.pi * f * t) * np.clip(np.minimum(t / .02, 1) * np.minimum((d - t) / .05, 1), 0, 1)
PROG = [[62, 65, 69, 76], [58, 62, 65, 72], [53, 57, 60, 69], [60, 64, 67, 74]]   # Dm9  Bb  F  C
ROOT = [38, 34, 41, 36]
bar = 4 * BEAT; b0 = PHASE - bar * np.ceil(PHASE / bar)
k = 0; tb = b0
while tb < DURATION:
    ch = PROG[k % 4]
    madd(mus, pad([mtof(m) for m in ch], bar + .8), tb, .55 if tb < S5 - 1 else .7)
    if tb >= S2 - 0.3:
        for i in range(8):
            m = ch[[0, 2, 1, 3, 2, 0, 3, 1][i]] + 12
            madd(mus, pluck(mtof(m)), tb + i * BEAT / 2, .16 * (0.55 if S3 <= tb < S4 - .2 else 1))
    if tb >= 2.0:
        for i in range(4):
            madd(bass, sub(mtof(ROOT[k % 4]), BEAT * .9), tb + i * BEAT, .45)
    tb += bar; k += 1
for b in beats(2.4, DURATION - 1.0):
    quiet = (C['samo2'] - .2 <= b < C['ai']) or (C['kupimotor'] - 1.9 <= b < C['kupimotor'] - .01)
    if b < S2: madd(drums, kick(), b, .35); continue
    if quiet: continue
    madd(drums, kick(), b, .55)
    idx = int(round((b - PHASE) / BEAT))
    if idx % 2 == 1 and b >= S2 + 1.2: madd(drums, clap(), b, .45)
for b in beats(S2 + 1.0, DURATION - 1.0, 0.5):
    if (C['samo2'] - .2 <= b < C['ai']) or (C['kupimotor'] - 1.9 <= b < C['kupimotor']): continue
    madd(drums, hat(), b + .01, .5 if int(round((b - PHASE) / (BEAT / 2))) % 2 else .3)
# snare/clap roll into the logo
for i, b in enumerate(beats(C['kupimotor'] - 1.9, C['kupimotor'] - .02, 0.25)): madd(drums, clap(), b, .12 + .3 * i / 16)
music = reverb(mus, .35) + bass + drums
music *= np.clip(np.minimum(np.arange(N) / (SR * .4), 1) * np.minimum((N - np.arange(N)) / (SR * 1.0), 1), 0, 1)
music = np.tanh(music * 1.2) / 1.2

wr('stems/music.wav', music / np.abs(music).max() * .7)
wr('stems/sfx.wav', sfx / np.abs(sfx).max() * .8)
