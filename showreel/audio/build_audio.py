"""
PORTFOLIO_SHOWREEL — original score + sound design, synthesized from scratch (no third-party samples,
so there are no licensing restrictions).  120 BPM, D minor.  Output: 48 kHz stereo float WAV stems.

Stems:  music.wav  sfx.wav  ambience.wav  ->  mix.wav (mastered, peak -1 dBFS)
Every SFX cue below is placed on the exact frame of the matching animation (see src/*.js).
"""
import numpy as np, sys, os
from scipy import signal
from scipy.io import wavfile

SR = 48000
DUR = 39.0


# sections removed from the 39 s build timeline (start, end) — spliced out on the beat after synthesis
CUTS = [(23.5, 26.5)]


def splice(x):
    xf = int(0.012 * SR)
    for a, b in sorted(CUTS, reverse=True):
        ia, ib = int(a * SR), int(b * SR)
        head, tail = x[:ia].copy(), x[ib:].copy()
        r = np.linspace(0, 1, xf)[:, None]
        head[-xf:] = head[-xf:] * (1 - r) + tail[:xf] * r
        x = np.concatenate([head, tail[xf:], np.zeros((xf,) + x.shape[1:], x.dtype)])
    return x


def T(t):
    """Original 41 s cue time -> 39 s timeline (montage gaps 28.0-28.5, 30.0-30.5 and the 32.0-33.0 montage/pause removed)."""
    return t - 0.5 * (t >= 28.0) - 0.5 * (t >= 30.0) - 1.0 * (t >= 32.0)
N = int(SR * DUR)
rng = np.random.default_rng(7)
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), 'stems')
os.makedirs(OUT, exist_ok=True)


def buf():
    return np.zeros((N, 2), np.float32)


def tt(d):
    return np.arange(int(d * SR)) / SR


def place(bus, x, t0, gain=1.0, pan=0.0):
    """Add mono (n,) or stereo (n,2) clip at time t0 seconds with equal-power pan."""
    i = int(round(t0 * SR))
    if x.ndim == 1:
        l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
        x = np.stack([x * l * 1.4142, x * r * 1.4142], 1)
    if i < 0:
        x = x[-i:]; i = 0
    n = min(len(x), N - i)
    if n > 0:
        bus[i:i + n] += (x[:n] * gain).astype(np.float32)


def sos_filter(x, kind, f, order=2):
    f = np.atleast_1d(f)
    f = np.clip(f, 20, SR / 2 - 100)
    sos = signal.butter(order, f if len(f) > 1 else f[0], kind, fs=SR, output='sos')
    return signal.sosfilt(sos, x, axis=0)


def sweep_filter(x, kind, f0, f1, block=512, curve=1.0):
    """Time-varying filter (cutoff sweeps f0->f1, exponential)."""
    y = np.zeros_like(x)
    nb = int(np.ceil(len(x) / block))
    zi = None
    for b in range(nb):
        u = (b / max(1, nb - 1)) ** curve
        fc = f0 * (f1 / f0) ** u
        sos = signal.butter(2, np.clip(fc, 25, SR / 2 - 200), kind, fs=SR, output='sos')
        if zi is None:
            zi = np.zeros((sos.shape[0], 2) + x.shape[1:])
        seg = x[b * block:(b + 1) * block]
        y[b * block:(b + 1) * block], zi = signal.sosfilt(sos, seg, axis=0, zi=zi)
    return y


def env_ad(n, a, d, curve=4.0):
    t = np.arange(n) / SR
    e = np.where(t < a, t / max(a, 1e-4), np.exp(-(t - a) / max(d, 1e-4) * curve / 4))
    return e


def reverb_ir(seconds=2.2, damp=3.0, predelay=0.012):
    n = int(seconds * SR)
    t = np.arange(n) / SR
    ir = np.zeros((n, 2))
    for c in range(2):
        noise = rng.standard_normal(n)
        noise = sos_filter(noise, 'low', 7000)
        ir[:, c] = noise * np.exp(-t * damp)
    ir[: int(predelay * SR)] = 0
    ir /= np.sqrt((ir ** 2).sum(0, keepdims=True)) + 1e-9
    return ir


IR_HALL = reverb_ir(3.2, 2.2)
IR_ROOM = reverb_ir(1.0, 6.0)


def reverb(x, ir, wet=0.3):
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    y = np.stack([signal.fftconvolve(x[:, c], ir[:, c])[: len(x) + len(ir) - 1] for c in range(2)], 1)
    out = np.zeros_like(y)
    out[: len(x)] += x * (1 - wet)
    out += y * wet
    return out


def softclip(x, drive=1.0):
    return np.tanh(x * drive) / np.tanh(drive)


# ------------------------------------------------------------------ SFX design
def sub_impact(dur=1.6, f0=62, f1=32, decay=0.9, click=0.6, noise=0.5, drive=1.6):
    t = tt(dur)
    f = f1 + (f0 - f1) * np.exp(-t * 9)
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t / decay)
    body = softclip(body, drive)
    nz = sos_filter(rng.standard_normal(len(t)), 'low', 900) * np.exp(-t * 14) * noise
    ck = sos_filter(rng.standard_normal(len(t)), 'band', [1500, 6000]) * np.exp(-t * 180) * click
    return body + nz + ck


def boom(dur=3.5, f0=55, f1=27):
    x = sub_impact(dur, f0, f1, decay=1.6, click=0.9, noise=0.9, drive=2.2)
    rumble = sos_filter(rng.standard_normal(len(x)), 'low', 220) * np.exp(-tt(dur) * 1.4) * 0.6
    return reverb(x + rumble, IR_HALL, 0.25)


def whoosh(dur=0.6, peak=0.6, f_lo=300, f_hi=4500, pan0=-0.6, pan1=0.6, bright=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = rng.standard_normal(n)
    u = t / dur
    pk = peak
    amp = np.where(u < pk, (u / pk) ** 2.2, np.exp(-(u - pk) / (1 - pk + 1e-3) * 4))
    y = np.zeros(n)
    block = 256
    zi = None
    for b in range(0, n, block):
        uu = b / n
        fc = f_lo * (f_hi / f_lo) ** (np.sin(np.pi * min(1, uu / (pk * 2 if uu < pk else 1)) / 1) if uu < pk else max(0.0, 1 - (uu - pk) / (1 - pk + 1e-3)))
        fc = f_lo * (f_hi / f_lo) ** ((uu / pk) if uu < pk else max(0.0, 1 - (uu - pk) / (1 - pk + 1e-3)))
        sos = signal.butter(2, [max(40, fc * 0.45), min(SR / 2 - 300, fc * 1.8 * bright)], 'band', fs=SR, output='sos')
        if zi is None:
            zi = np.zeros((sos.shape[0], 2))
        y[b:b + block], zi = signal.sosfilt(sos, x[b:b + block], zi=zi)
    y *= amp
    y /= np.abs(y).max() + 1e-9
    pan = pan0 + (pan1 - pan0) * u
    l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    return np.stack([y * l, y * r], 1) * 1.2


def riser(dur=1.5, f0=200, f1=3000, tone=True):
    t = tt(dur)
    u = t / dur
    nz = sweep_filter(rng.standard_normal(len(t)), 'band' if False else 'high', 300, 6000, curve=1.6) * u ** 2.5
    out = nz * 0.6
    if tone:
        f = f0 * (f1 / f0) ** (u ** 1.5)
        ph = 2 * np.pi * np.cumsum(f) / SR
        saw = signal.sawtooth(ph) * 0.25 + signal.sawtooth(ph * 1.007) * 0.25
        out = out + sos_filter(saw, 'low', 5000) * u ** 2 * 0.35
    out = out / (np.abs(out).max() + 1e-9)
    return reverb(out, IR_HALL, 0.2)


def reverse_swell(dur=1.0, base=None):
    if base is None:
        base = sub_impact(1.2, 140, 60, decay=0.5, noise=1.0, click=0.8)
        base = base + sos_filter(rng.standard_normal(len(base)), 'band', [800, 5000]) * np.exp(-tt(len(base) / SR) * 4) * 0.6
    r = reverb(base, IR_HALL, 0.75)[::-1]
    n = int(dur * SR)
    r = r[-n:]
    return r / (np.abs(r).max() + 1e-9)


def click(freq=3800, dur=0.03, noise=0.6):
    t = tt(dur)
    s = np.sin(2 * np.pi * freq * t) * np.exp(-t * 260)
    nz = sos_filter(rng.standard_normal(len(t)), 'high', 2500) * np.exp(-t * 500) * noise
    s2 = np.sin(2 * np.pi * freq * 0.37 * t) * np.exp(-t * 120) * 0.4
    return s + nz + s2


def mech_click():
    a = click(4200, 0.04, 0.9)
    b = np.zeros(int(0.03 * SR)); b = np.concatenate([b, click(2600, 0.04, 0.7) * 0.6])
    out = np.zeros(max(len(a), len(b))); out[:len(a)] += a; out[:len(b)] += b
    return reverb(out, IR_ROOM, 0.15)


def blip(f0=1400, f1=2100, dur=0.07, harm=0.3):
    t = tt(dur)
    f = f0 + (f1 - f0) * (t / dur)
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = (np.sin(ph) + harm * np.sin(2 * ph)) * np.exp(-t * 45) * np.minimum(1, t * 2000)
    return s


def pop(f0=700, f1=180, dur=0.09):
    t = tt(dur)
    f = f1 + (f0 - f1) * np.exp(-t * 60)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t * 40) + sos_filter(rng.standard_normal(len(t)), 'band', [800, 3000]) * np.exp(-t * 300) * 0.3


def shing(dur=2.0, base=1900):
    t = tt(dur)
    parts = [1.0, 1.593, 2.135, 2.951, 3.761, 4.82]
    s = sum(np.sin(2 * np.pi * base * p * t + rng.random() * 6) * np.exp(-t * (1.4 + i * 0.7)) / (1 + i * 0.6) for i, p in enumerate(parts))
    nz = sos_filter(rng.standard_normal(len(t)), 'high', 5000) * np.exp(-t * 8) * 0.4
    att = np.minimum(1, t / 0.004)
    return reverb((s + nz) * att * 0.5, IR_HALL, 0.35)


def shimmer(dur=1.2, f=2600):
    t = tt(dur)
    s = sum(np.sin(2 * np.pi * f * k * t + k) * (0.5 + 0.5 * np.sin(2 * np.pi * (5 + k) * t)) for k in (1, 1.5, 2.01, 3.0)) / 4
    e = np.sin(np.pi * t / dur) ** 1.5
    return reverb(s * e * 0.5, IR_HALL, 0.5)


def tape_stop(dur=0.5, f0=220):
    t = tt(dur)
    f = f0 * (1 - t / dur) ** 2 + 20
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = signal.sawtooth(ph) * 0.5 + np.sin(ph * 0.5)
    return sos_filter(s, 'low', 1200) * (1 - t / dur) ** 0.5


def debris(dur=1.2, n=70):
    out = np.zeros(int(dur * SR))
    for k in range(n):
        t0 = (rng.random() ** 2) * dur * 0.9
        g = click(2000 + rng.random() * 5000, 0.02, 1.0) * (1 - t0 / dur) * (0.3 + rng.random() * 0.7)
        i = int(t0 * SR); out[i:i + len(g)] += g[: len(out) - i]
    return reverb(out * 0.5, IR_HALL, 0.3)


def tick_seq(times, f=5200, gain=0.25):
    return [(t, click(f, 0.012, 0.3) * gain) for t in times]


def bell(f=880, dur=3.0):
    t = tt(dur)
    s = sum(np.sin(2 * np.pi * f * p * t) * np.exp(-t * d) * a for p, d, a in [(1, 1.2, 1), (2.0, 2.0, 0.4), (3.01, 3.5, 0.2), (4.2, 5, 0.1)])
    return reverb(s * np.minimum(1, t / 0.003), IR_HALL, 0.45)


def piano(f, dur=2.5, vel=1.0):
    t = tt(dur)
    s = sum(np.sin(2 * np.pi * f * k * t * (1 + 0.0004 * k * k)) * np.exp(-t * (1.1 + k * 0.9)) / k ** 1.3 for k in range(1, 8))
    ham = sos_filter(rng.standard_normal(len(t)), 'band', [f * 2, min(f * 12, 15000)]) * np.exp(-t * 90) * 0.08
    return (s + ham) * np.minimum(1, t / 0.003) * vel


# ------------------------------------------------------------------ MUSIC
BPM = 120
BEAT = 60 / BPM
note = lambda m: 440 * 2 ** ((m - 69) / 12)
CHORDS = {'Dm': [50, 53, 57], 'Bb': [46, 50, 53], 'F': [41, 45, 48], 'C': [48, 52, 55], 'Gm': [43, 46, 50], 'A': [45, 49, 52]}
ROOT = {'Dm': 38, 'Bb': 34, 'F': 41, 'C': 36, 'Gm': 43, 'A': 33}
PROG = ['Dm', 'Bb', 'F', 'C']


def chord_at(t):
    if t < 3:
        return 'Dm'
    if t >= 31:
        return ['Dm', 'Bb', 'Gm', 'Dm'][min(3, int((t - 31) / 2))]
    return PROG[int((t - 3) / 2) % 4]


def kick(vel=1.0):
    t = tt(0.5)
    f = 46 + 130 * np.exp(-t * 32)
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.sin(ph) * np.exp(-t * 7.5)
    ck = np.zeros_like(s); c = click(3500, 0.008, 0.8) * 0.35; ck[:len(c)] = c
    return softclip(s * 1.2, 1.4) * vel + ck


def snare(vel=1.0, big=False):
    t = tt(0.6 if big else 0.3)
    nz = sos_filter(rng.standard_normal(len(t)), 'band', [1200, 8000]) * np.exp(-t * (9 if big else 22))
    body = np.sin(2 * np.pi * 190 * t) * np.exp(-t * 30) * 0.6
    s = nz + body
    if big:
        s = reverb(s, IR_HALL, 0.4)
    return s * vel


def clap(vel=1.0):
    out = np.zeros(int(0.35 * SR))
    for k, d in enumerate([0, 0.009, 0.019, 0.03]):
        t = tt(0.3 if k == 3 else 0.02)
        burst = sos_filter(rng.standard_normal(len(t)), 'band', [900, 5500]) * np.exp(-t * (14 if k == 3 else 200))
        i = int(d * SR); out[i:i + len(burst)] += burst
    return reverb(out, IR_ROOM, 0.25) * vel


def hat(vel=1.0, open_=False):
    t = tt(0.25 if open_ else 0.05)
    s = sos_filter(rng.standard_normal(len(t)), 'high', 7500) * np.exp(-t * (14 if open_ else 90))
    return s * vel


def pluck(f, dur=0.22, bright=2500):
    t = tt(dur)
    ph = 2 * np.pi * f * t
    s = signal.sawtooth(ph) * 0.6 + signal.square(ph * 1.003) * 0.2
    s = sweep_filter(s, 'low', bright, 300, block=256, curve=0.6)
    return s * np.exp(-t * 14) * np.minimum(1, t / 0.002)


def supersaw(freqs, dur, cutoff=1400, attack=0.6):
    t = tt(dur)
    out = np.zeros((len(t), 2))
    for f in freqs:
        for k, det in enumerate([-0.12, -0.05, 0, 0.05, 0.12]):
            ph = 2 * np.pi * f * (1 + det / 100) * t + rng.random() * 6
            s = signal.sawtooth(ph)
            pan = det / 0.12 * 0.7
            out[:, 0] += s * np.cos((pan + 1) * np.pi / 4)
            out[:, 1] += s * np.sin((pan + 1) * np.pi / 4)
    out = sos_filter(out, 'low', cutoff, 2)
    e = np.minimum(1, t / attack) * np.minimum(1, (dur - t) / 0.4)
    return out * e[:, None] / (len(freqs) * 3)


def build_music():
    M = buf()
    drums = buf()
    bass = buf()
    kick_env = np.zeros(N)

    def K(t, v=1.0):
        place(drums, kick(v), t, 0.9)
        i = int(t * SR); e = np.exp(-np.arange(int(0.35 * SR)) / SR * 9)
        n = min(len(e), N - i); kick_env[i:i + n] = np.maximum(kick_env[i:i + n], e[:n])

    # --- sections
    # 0-3 hook: no groove (impacts are SFX). Drone + pad from 1.5
    place(M, supersaw([note(m) for m in CHORDS['Dm']], 1.6, 900, 0.5), 1.5, 0.55)
    # 3-10 groove A
    t = 3.0
    while t < 10.0 - 1e-6:
        bar = t
        for k in (0, 1.0, 1.375):
            if bar + k < 10: K(bar + k, 0.95)
        for k in (0.5, 1.5):
            place(drums, clap(0.55), bar + k, 1.0)
        for k in range(8):
            tt_ = bar + k * 0.25
            if tt_ < 9.95: place(drums, hat(0.35 if k % 2 else 0.22), tt_, 1.0, 0.25)
        c = chord_at(bar + 0.01)
        place(bass, np.sin(2 * np.pi * note(ROOT[c]) * tt(1.95)) * np.minimum(1, tt(1.95) / 0.01) * np.minimum(1, (1.95 - tt(1.95)) / 0.05), bar, 0.55)
        place(M, supersaw([note(m) for m in CHORDS[c]], 2.0, 1100, 0.15), bar, 0.38)
        tones = [note(m + 12) for m in CHORDS[c]] + [note(CHORDS[c][0] + 24)]
        for k in range(16):
            place(M, pluck(tones[k % 4], 0.2, 1800 + 1500 * ((bar - 3) / 7)), bar + k * 0.125, 0.13, -0.4 if k % 2 else 0.4)
        t += 2.0
    # 10-17 cinematic half-time
    t = 10.0
    while t < 17.0 - 1e-6:
        bar = t
        c = chord_at(bar + 0.01)
        if not (14.4 < bar + 0 < 15.6):
            K(bar, 1.0)
            if bar + 1.0 < 17: place(drums, snare(0.9, big=True), bar + 1.0, 0.8)
        place(M, supersaw([note(m) for m in CHORDS[c]] + [note(CHORDS[c][0] - 12)], min(2.0, 17 - bar), 1500, 0.4), bar, 0.5)
        place(bass, sos_filter(signal.sawtooth(2 * np.pi * note(ROOT[c]) * tt(1.95)), 'low', 260) * np.minimum(1, tt(1.95) / 0.02) * np.minimum(1, (1.95 - tt(1.95)) / 0.1), bar, 0.65)
        t += 2.0
    for k in range(int((17 - 13.2) / 0.25)):
        tq = 13.2 + k * 0.25
        if not (14.6 < tq < 15.65): place(drums, hat(0.18), tq, 1.0, -0.3)
    # 17-25 full build
    t = 17.0
    while t < 25.0 - 1e-6:
        bar = t
        c = chord_at(bar + 0.01)
        for k in range(4):
            if bar + k * 0.5 < 23.5: K(bar + k * 0.5, 1.0)
        for k in (0.5, 1.5):
            if bar + k < 23.5: place(drums, clap(0.65), bar + k, 1.0)
        for k in range(16):
            tq = bar + k * 0.125
            if tq < 23.5: place(drums, hat(0.3 if k % 2 else 0.18, open_=(k % 4 == 2)), tq, 1.0, 0.3 if k % 2 else -0.3)
        place(bass, sos_filter(signal.sawtooth(2 * np.pi * note(ROOT[c]) * tt(1.98)), 'low', 380) * np.minimum(1, tt(1.98) / 0.01), bar, 0.55)
        place(M, supersaw([note(m) for m in CHORDS[c]], 2.0, 2200, 0.05), bar, 0.42)
        tones = [note(m + 12) for m in CHORDS[c]] + [note(CHORDS[c][1] + 24)]
        for k in range(16):
            tq = bar + k * 0.125
            place(M, pluck(tones[(k * 3) % 4], 0.2, 3500), tq, 0.15, -0.5 if k % 2 else 0.5)
        t += 2.0
    # snare roll 24.0-25.0
    for k in range(16):
        tq = 24.0 + 1.0 * (1 - (1 - k / 16) ** 1.6)
        place(drums, snare(0.25 + 0.5 * k / 16), tq, 0.8)
    # 25-31.5 peak
    t = 25.0
    while t < 31.0 - 1e-6:
        bar = t
        c = chord_at(bar + 0.01)
        for k in range(4):
            if bar + k * 0.5 < 31.0: K(bar + k * 0.5, 1.05)
        for k in (0.5, 1.5):
            if bar + k < 31.0: place(drums, clap(0.75), bar + k, 1.0); place(drums, snare(0.35), bar + k, 1.0)
        for k in range(16):
            tq = bar + k * 0.125
            if tq < 31.0: place(drums, hat(0.34 if k % 2 else 0.2), tq, 1.0, 0.35 if k % 2 else -0.35)
        place(bass, softclip(sos_filter(signal.sawtooth(2 * np.pi * note(ROOT[c]) * tt(1.98)), 'low', 520), 1.5) * np.minimum(1, tt(1.98) / 0.01), bar, 0.5)
        place(M, supersaw([note(m) for m in CHORDS[c]] + [note(CHORDS[c][0] + 12)], 2.0, 3000, 0.03), bar, 0.42)
        tones = [note(m + 12) for m in CHORDS[c]] + [note(CHORDS[c][0] + 24)]
        for k in range(16):
            tq = bar + k * 0.125
            if tq < 31.0: place(M, pluck(tones[k % 4], 0.18, 4200), tq, 0.16, -0.5 if k % 2 else 0.5)
        t += 2.0
    # 32-40 outro: pad + piano
    place(M, supersaw([note(m) for m in [50, 57, 62, 64, 65]], 8.0, 900, 1.5), 31.0, 0.55)
    mel = [(33.45, 74), (33.89, 77), (34.33, 81), (35.2, 76), (36.05, 74), (36.28, 81), (37.2, 79), (38.0, 77), (39.35, 74), (39.35, 62), (39.35, 69)]
    for tm, m in mel:
        place(M, reverb(piano(note(m), 3.0, 0.5), IR_HALL, 0.45), T(tm), 0.32, 0.15)
    place(bass, np.sin(2 * np.pi * note(26) * tt(7.5)) * np.minimum(1, tt(7.5) / 1.0) * np.minimum(1, (7.5 - tt(7.5)) / 2.0), 31.0, 0.5)

    # sidechain ducking of music + bass by the kick
    duck = 1 - 0.45 * kick_env
    M *= duck[:, None]; bass *= (1 - 0.6 * kick_env)[:, None]
    music = M + bass + drums
    # speed-ramp slow-motion: low-pass + dip 12.05-12.85
    a, b = int(11.95 * SR), int(13.0 * SR)
    seg = music[a:b].copy()
    music[a:b] = sweep_filter(seg, 'low', 9000, 350, curve=0.35) * 0.9
    # cut the peak cleanly at the end of IMPACT (31.0) so the outro starts on silence + pad
    fa, fb = int(30.97 * SR), int(31.0 * SR)
    music[fa:fb] *= np.linspace(1, 0, fb - fa)[:, None]
    music[fb:int(31.02 * SR)] *= 0.0  # hard switch from the peak into the outro
    return music


# ------------------------------------------------------------------ SFX timeline
def build_sfx():
    S = buf()
    def P(x, t, g=1.0, p=0.0):
        if any(a - 0.05 <= T(t) < b - 0.05 for a, b in CUTS):
            return  # cue belongs to a section that was edited out
        place(S, x, T(t), g, p)
    # --- HOOK
    P(click(5200, 0.02, 0.4), 0.04, 0.35)
    P(reverse_swell(0.45), 0.05, 0.5)
    P(sub_impact(1.6, 70, 34, 0.7), 0.5, 1.0)
    P(whoosh(0.35, 0.8, 600, 7000), 0.32, 0.5)
    P(boom(2.0, 60, 32), 0.5, 0.45)
    P(mech_click(), 1.0, 0.8)
    P(sub_impact(0.8, 110, 50, 0.25, click=1.0, noise=0.3), 1.0, 0.6)
    P(whoosh(0.4, 0.75, 800, 6000, 0.5, -0.5), 1.15, 0.25)
    P(boom(3.5, 52, 26), 1.5, 0.95)
    P(whoosh(0.5, 0.4, 300, 3500), 1.45, 0.4)
    P(shimmer(0.7, 2400), 2.0, 0.35)
    P(riser(0.55, 300, 2400), 2.45, 0.55)
    P(whoosh(0.6, 0.85, 200, 9000, -0.2, 0.2), 2.45, 0.7)
    P(sub_impact(1.2, 90, 38, 0.5), 3.0, 0.65)
    # --- MOTION GRAPHICS
    P(whoosh(0.5, 0.15, 3000, 300, 0, 0), 3.0, 0.4)
    P(pop(520, 160), 3.5, 0.5, -0.5); P(pop(640, 200), 3.56, 0.5, 0.5)
    P(blip(900, 1800, 0.5, 0.1) * np.hanning(int(0.5 * SR)), 3.55, 0.12)
    for k in range(3): P(click(4500, 0.015, 0.4), 3.8 + k * 0.03, 0.25, -0.6 + k * 0.6)
    P(whoosh(0.45, 0.55, 500, 6000, 0.4, -0.4), 4.02, 0.45)
    P(whoosh(0.6, 0.6, 400, 5000, -0.7, 0.7), 4.25, 0.55)
    P(mech_click(), 4.85, 0.55)
    P(pop(900, 400, 0.12), 4.72, 0.35)
    P(whoosh(0.65, 0.45, 300, 4000, 0.8, -0.1), 4.85, 0.5)
    P(sub_impact(0.9, 85, 45, 0.35, click=0.8), 5.15, 0.5)
    P(whoosh(0.5, 0.6, 600, 5000, 0.2, -0.8), 5.72, 0.4)
    for i, tc in enumerate([6.0, 6.12, 6.22, 6.34]): P(blip(1100 + i * 150, 1700 + i * 150), tc, 0.22, -0.4 + i * 0.3); P(whoosh(0.35, 0.5, 500, 4000), tc - 0.05, 0.15)
    for k in range(24): P(click(6500, 0.008, 0.2), 6.3 + k * 0.05, 0.08 * (1 - k / 30), -0.6)
    P(blip(700, 2200, 1.3, 0.05) * np.hanning(int(1.3 * SR)) * 0.6, 6.4, 0.08)
    P(pop(1200, 600, 0.08), 7.2, 0.3)
    for i in range(7): P(blip(800 + i * 90, 1000 + i * 90, 0.05), 6.6 + i * 0.07, 0.12, 0.6)
    for tc in (7.3, 7.5, 7.7): P(mech_click(), tc, 0.5, 0.3); P(blip(1500, 2400, 0.05), tc + 0.03, 0.2, 0.3)
    P(mech_click(), 7.95, 0.45, 0.2)
    for k in range(12): P(click(5000, 0.008, 0.2), 7.98 + k * 0.03, 0.1, -0.2 + k * 0.05)
    P(mech_click(), 8.4, 0.6, 0.5)
    P(blip(600, 2600, 0.5, 0.1) * np.linspace(0.2, 1, int(0.5 * SR)), 8.5, 0.18, 0.5)
    P(bell(1760, 1.6), 9.0, 0.18, 0.5)
    for i in range(4): P(whoosh(0.35, 0.3, 1200, 400, 0.3 - i * 0.2, -0.5), 8.95 + i * 0.06, 0.2)
    P(whoosh(0.45, 0.6, 2000, 12000, -0.9, 0.9, 1.4), 9.55, 0.5)
    P(riser(0.4, 800, 3000), 9.6, 0.35)
    P(whoosh(0.5, 0.7, 150, 3000), 9.6, 0.6)
    P(boom(3.0, 50, 28), 10.0, 0.75)
    # --- STORYTELLING
    P(shimmer(1.2, 1800), 10.2, 0.22)
    P(sub_impact(0.9, 90, 40, 0.3), 11.6, 0.5); P(whoosh(0.5, 0.2, 2500, 200), 11.6, 0.6)
    for k in range(10): P(whoosh(0.25, 0.5, 900, 6000, 0.9 if k % 2 else -0.9, 0), 11.62 + k * 0.045, 0.2)
    P(tape_stop(0.45, 260), 12.02, 0.45)
    P(reverb(sub_impact(1.6, 40, 25, 1.0, click=0, noise=0.2), IR_HALL, 0.5), 12.1, 0.4)
    P(riser(0.4, 300, 4000), 12.65, 0.6)
    for k in range(10): P(whoosh(0.2, 0.5, 1200, 8000, -0.9 if k % 2 else 0.9, 0), 12.95 + k * 0.025, 0.22)
    P(sub_impact(0.9, 95, 42, 0.35), 13.2, 0.6); P(whoosh(0.4, 0.15, 3000, 300), 13.2, 0.45)
    P(whoosh(1.3, 0.5, 400, 2500, 0.7, -0.7, 0.8), 10.15, 0.3)
    P(mech_click(), 11.4, 0.3)
    P(reverse_swell(0.8), 14.0, 0.3)
    P(riser(2.4, 120, 900, tone=True), 13.25, 0.3)
    P(boom(4.0, 48, 25), 15.65, 0.9)
    P(shing(2.5, 2400), 15.62, 0.3)
    P(shimmer(1.4, 3000), 15.95, 0.25)
    P(reverse_swell(0.5), 16.5, 0.6)
    P(whoosh(0.5, 0.85, 300, 5000), 16.5, 0.45)
    # --- PREMIUM
    P(sub_impact(1.2, 80, 36, 0.5), 17.0, 0.6)
    P(shing(1.8, 1500), 17.05, 0.22)
    P(whoosh(0.6, 0.5, 200, 2500, -0.3, 0.3), 17.0, 0.35)
    P(sub_impact(0.8, 100, 48, 0.3, click=0.7), 17.3, 0.45); P(whoosh(0.5, 0.35, 400, 5000, -0.6, 0.6), 17.25, 0.3)
    P(riser(0.5, 200, 2000), 17.85, 0.4)
    P(whoosh(0.7, 0.75, 150, 9000, 0.0, 0.0, 1.2), 18.0, 0.85)
    P(sub_impact(1.2, 75, 34, 0.5), 18.6, 0.7)
    P(sub_impact(0.6, 110, 55, 0.2, click=0.9), 18.75, 0.35); P(whoosh(0.4, 0.4, 600, 5000, -0.7, -0.2), 18.72, 0.3)
    for k in range(20): P(click(6200, 0.008, 0.2), 18.85 + k * 0.06, 0.06, 0.4)
    for i, tc in enumerate([19.05, 19.25, 19.45]): P(pop(800 + i * 120, 250), tc, 0.35, [-0.6, 0.7, 0.6][i]); P(blip(1300, 2000), tc + 0.02, 0.15, [-0.6, 0.7, 0.6][i])
    for i in range(3): P(blip(1000 + i * 100, 1300 + i * 100, 0.05), 19.5 + i * 0.15, 0.12, 0.4)
    P(blip(1200, 1800, 0.06), 19.8, 0.15, 0.4)
    P(whoosh(0.55, 0.7, 300, 4500, 0.5, -0.5), 21.3, 0.55)
    P(sub_impact(0.8, 90, 42, 0.3), 21.8, 0.5)
    P(shing(2.2, 2100), 21.85, 0.32)
    P(whoosh(1.1, 0.5, 2000, 9000, -0.7, 0.7, 1.3), 22.1, 0.18)
    P(sub_impact(0.6, 110, 52, 0.2, click=0.9), 22.0, 0.35); P(whoosh(0.4, 0.4, 600, 5000, 0.7, 0.2), 21.95, 0.3)
    P(sub_impact(1.4, 70, 32, 0.6), 23.5, 0.8); P(whoosh(0.6, 0.15, 4000, 300), 23.5, 0.5)
    P(whoosh(0.9, 0.5, 200, 1500, 0.4, -0.4, 0.7), 23.55, 0.3)
    P(riser(1.0, 200, 4000), 24.0, 0.65)
    P(whoosh(0.55, 0.92, 150, 12000, 0, 0, 1.4), 24.45, 0.8)
    # --- RHYTHM & IMPACT
    cuts = [25.0, 25.25, 25.5, 25.75, 26.0, 26.25]
    for i, tc in enumerate(cuts):
        P(sub_impact(0.5, 120, 55, 0.15, click=1.0, noise=0.4), tc, 0.55 if i == 0 else 0.4, (-0.3, 0.3)[i % 2])
        P(whoosh(0.25, 0.8, 800, 8000, (0.6, -0.6)[i % 2], 0), tc - 0.2, 0.25)
    P(boom(2.5, 60, 30), 25.0, 0.5)
    # PRECISION
    P(sub_impact(0.8, 100, 50, 0.3, click=1.0), 26.5, 0.5)
    for i in range(10):
        tc = 26.5 + 0.14 + i * 0.05 + 0.04
        P(mech_click(), tc, 0.32, -0.6 + i * 0.13); P(click(7000, 0.01, 0.2), tc - 0.04, 0.12, -0.6 + i * 0.13)
    P(blip(2500, 2500, 0.15, 0.0), 27.2, 0.12); P(whoosh(0.25, 0.6, 2000, 9000, -0.8, 0.8), 27.0, 0.25)
    # CREATIVITY
    P(whoosh(0.4, 0.5, 300, 5000), 28.45, 0.4)
    P(sub_impact(0.7, 90, 45, 0.3, click=0.5), 28.5, 0.4)
    scale_ = [62, 65, 67, 69, 72, 74, 77, 79, 81, 84, 86]
    for i, m in enumerate(scale_):
        P(pop(note(m) * 1.0, note(m) * 0.5, 0.12), 28.5 + i * 0.035, 0.32, -0.7 + i * 0.14)
        P(pluck(note(m + 12), 0.25, 5000), 28.5 + i * 0.035, 0.1, -0.7 + i * 0.14)
    P(shimmer(0.9, 3200), 28.55, 0.3)
    P(whoosh(0.6, 0.5, 800, 3500, -0.6, 0.6), 28.85, 0.25)
    # IMPACT
    P(reverse_swell(0.6), 29.92, 0.0)
    P(riser(0.25, 400, 5000, tone=False), 30.25, 0.3)
    P(boom(4.5, 58, 24), 30.5, 1.2)
    P(sub_impact(1.6, 140, 30, 0.8, click=1.2, noise=1.0, drive=2.6), 30.5, 0.9)
    P(debris(1.4, 90), 30.52, 0.55)
    P(whoosh(0.8, 0.1, 6000, 200, 0, 0, 1.2), 30.5, 0.6)
    P(shing(2.0, 1300), 30.95, 0.2)
    P(shimmer(0.6, 2200), 31.0, 0.2)
    for k in range(4): P(whoosh(0.35, 0.6, 500, 8000, -0.9 if k % 2 else 0.9, 0.9 if k % 2 else -0.9), 31.55 + k * 0.03, 0.35)
    # --- OUTRO
    P(sub_impact(2.0, 50, 30, 1.2, click=0.1, noise=0.3, drive=1.0), 33.0, 0.4)
    P(blip(1760, 1760, 1.2, 0.0) * np.hanning(int(1.2 * SR)), 33.05, 0.05)
    for i in range(4): P(whoosh(0.7, 0.5, 300, 2500, -0.3 + i * 0.2, 0.3 + i * 0.2, 0.6), 33.3 + i * 0.22, 0.12)
    P(whoosh(0.6, 0.5, 400, 3000, -0.4, 0.4, 0.7), 34.05, 0.12)
    P(reverse_swell(0.6), 35.5, 0.25)
    P(sub_impact(1.5, 60, 32, 0.8, click=0.2), 36.05, 0.45)
    P(whoosh(0.8, 0.4, 250, 3000, -0.3, 0.3, 0.7), 36.0, 0.2)
    P(shimmer(1.2, 2600), 37.0, 0.2)
    P(reverse_swell(0.5), 38.35, 0.15)
    P(riser(0.8, 600, 2400), 38.6, 0.25)
    P(boom(4.0, 46, 26), 39.35, 0.6)
    P(bell(587.33 * 2, 4.0), 39.35, 0.22)
    P(shimmer(1.6, 3500), 39.4, 0.15)
    P(click(4000, 0.015, 0.2), 39.6, 0.15); P(click(4400, 0.015, 0.2), 39.8, 0.12)
    return S


def build_ambience():
    A = buf()
    t = np.arange(N) / SR
    room = sos_filter(rng.standard_normal((N, 2)), 'low', 900) * 0.035
    air = sos_filter(rng.standard_normal((N, 2)), 'band', [2000, 9000]) * 0.008
    A += room + air
    # wind for landscape shots
    wind = sweep_filter(rng.standard_normal((int(3.4 * SR), 2)), 'band' if False else 'low', 500, 1500, curve=1.0)
    wenv = np.sin(np.linspace(0, np.pi, len(wind))) ** 0.7
    place(A, wind * wenv[:, None] * 0.35, 9.9, 1.0)
    # deep space drone for eclipse
    dd = tt(3.9)
    drone = (np.sin(2 * np.pi * 36.7 * dd) + 0.5 * np.sin(2 * np.pi * 55 * dd + np.sin(dd * 1.5))) * np.sin(np.pi * dd / 3.9)
    place(A, drone * 0.25, 13.2, 1.0)
    # studio hum under 3D section
    sh = tt(8.0)
    hum = sos_filter(rng.standard_normal(len(sh)), 'low', 200) * 0.12 * np.minimum(1, sh / 0.5) * np.minimum(1, (8 - sh) / 0.5)
    place(A, hum, 17.0, 1.0)
    # silence the bed during the dramatic pause, ease back in for outro
    A *= np.minimum(1, t / 0.1)[:, None]
    return A


def lufs_approx(x):
    # K-weighting approximation (high-shelf + RLB high-pass), gated mean square
    b, a = signal.iirfilter(2, 1500, btype='highpass', ftype='butter', fs=SR)
    y = signal.lfilter(*signal.butter(2, 60, 'high', fs=SR), x, axis=0)
    y = y + 0.58 * signal.lfilter(b, a, y, axis=0)
    blk = int(0.4 * SR); hop = int(0.1 * SR)
    ms = np.array([np.mean(np.sum(y[i:i + blk] ** 2, 1)) for i in range(0, len(y) - blk, hop)])
    ms = ms[ms > 10 ** ((-70 + 0.691) / 10)]
    rel = 10 * np.log10(ms.mean()) - 10
    ms = ms[10 * np.log10(ms) > rel]
    return -0.691 + 10 * np.log10(ms.mean())


def master(music, sfx, amb):
    music = music * 0.62
    sfx = sfx * 0.9
    amb = amb * 1.0
    mix = music + sfx + amb
    # glue compression (RMS, slow)
    env = np.sqrt(signal.lfilter([0.002], [1, -0.998], np.mean(mix ** 2, 1)) + 1e-9)
    thr = 0.25
    gain = np.where(env > thr, (thr / env) ** (1 - 1 / 2.5), 1.0)
    gain = signal.lfilter([0.01], [1, -0.99], gain)
    mix = mix * gain[:, None]
    # loudness normalize to ~ -14 LUFS (streaming standard), then soft limit to -1 dBFS
    L = lufs_approx(mix)
    g = 10 ** ((-14.0 - L) / 20)
    mix *= g
    ceiling = 10 ** (-1.0 / 20)
    mix = np.tanh(mix / ceiling * 0.95) * ceiling
    # fade out tail
    t = np.arange(N) / SR
    fade = np.clip((DUR - t) / 0.6, 0, 1)
    mix *= fade[:, None]
    return mix, g * gain


if __name__ == '__main__':
    print('music...'); music = build_music()
    print('sfx...'); sfx = build_sfx()
    print('ambience...'); amb = build_ambience()
    music, sfx, amb = splice(music), splice(sfx), splice(amb)
    N = len(music); DUR = N / SR
    mix, g = master(music, sfx, amb)
    # stems carry the same gain staging as the master so they sum back to (almost) the final mix in Premiere
    fade = np.clip((DUR - np.arange(N) / SR) / 0.6, 0, 1)
    for name, x, k in [('music', music, 0.62), ('sfx', sfx, 0.9), ('ambience', amb, 1.0)]:
        y = x * k * (g * fade)[:, None]
        y = np.clip(y, -0.98, 0.98)
        wavfile.write(os.path.join(OUT, f'PORTFOLIO_SHOWREEL_{name}.wav'), SR, y.astype(np.float32))
    wavfile.write(os.path.join(OUT, 'PORTFOLIO_SHOWREEL_mix.wav'), SR, mix.astype(np.float32))
    print('peak mix dBFS', 20 * np.log10(np.abs(mix).max()), 'approx LUFS', lufs_approx(mix))
