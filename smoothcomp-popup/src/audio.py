"""Synthesise the sound design for the pop-up (48 kHz, 24-bit stereo WAV).

Usage: python3 audio.py OUT.wav

Layers, all locked to the picture (t = 0 is the first frame of the MOV):
  - soft whoosh     0.00-0.32 s  band-passed air rising into the impact
  - bass impact     0.245 s      sub drop 95->42 Hz + soft body, sits under the voice
  - digital shimmer 0.30-1.60 s  fine high sparkles that pan left->right with
                                 the light sweep, kept very low
Levels are mixed to sit well under dialogue (about -12 dBTP peak, quiet
integrated loudness); adjust the clip gain in Premiere to taste.
"""
import sys
import wave

import numpy as np
from scipy.signal import fftconvolve

FS = 48000
DUR = 47 / 25                      # exactly the clip length (1.88 s)
N = int(round(DUR * FS))
t = np.arange(N) / FS
T_IMPACT = 0.245
rng = np.random.default_rng(1412)


def db(x):
    return 10 ** (x / 20)


def pink(n):
    spec = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / FS)
    spec[1:] /= np.sqrt(f[1:])
    spec[0] = 0
    x = np.fft.irfft(spec, n)
    return x / np.max(np.abs(x))


def svf_bandpass(x, fc, q):
    """Time-varying TPT state-variable band-pass (unity peak gain)."""
    y = np.zeros_like(x)
    ic1 = ic2 = 0.0
    k = 1.0 / q
    for i in range(len(x)):
        g = np.tan(np.pi * min(fc[i], 0.45 * FS) / FS)
        a1 = 1.0 / (1.0 + g * (g + k))
        a2 = g * a1
        a3 = g * a2
        v3 = x[i] - ic2
        v1 = a1 * ic1 + a2 * v3
        v2 = ic2 + a2 * ic1 + a3 * v3
        ic1 = 2 * v1 - ic1
        ic2 = 2 * v2 - ic2
        y[i] = k * v1
    return y


def one_pole_lp(x, fc):
    a = np.exp(-2 * np.pi * fc / FS)
    y = np.zeros_like(x)
    s = 0.0
    for i in range(len(x)):
        s = (1 - a) * x[i] + a * s
        y[i] = s
    return y


def highpass(x, fc):
    return x - one_pole_lp(x, fc)


def reverb_ir(seconds, t60, lp_hz, predelay=0.012):
    n = int(seconds * FS)
    tt = np.arange(n) / FS
    env = 10 ** (-3 * tt / t60)
    ir = np.zeros((n, 2))
    for c in range(2):
        noise = one_pole_lp(rng.standard_normal(n), lp_hz)
        ir[:, c] = noise * env
    pd = int(predelay * FS)
    ir = np.vstack([np.zeros((pd, 2)), ir])
    return ir / np.sqrt(np.sum(ir ** 2, axis=0))


def apply_reverb(stereo, ir, wet):
    out = np.zeros_like(stereo)
    for c in range(2):
        out[:, c] = fftconvolve(stereo[:, c], ir[:, c])[: len(stereo)]
    return stereo + wet * out


# --------------------------------------------------------------- whoosh
def whoosh():
    seg = t < 0.42
    n = int(seg.sum())
    tt = t[:n]
    # air rises toward the impact, then releases
    fc = np.where(tt < 0.225,
                  380 * (2300 / 380) ** ((tt / 0.225) ** 1.4),
                  2300 * np.exp(-(tt - 0.225) / 0.10) + 700 * (1 - np.exp(-(tt - 0.225) / 0.10)))
    env = np.where(tt < 0.232, (tt / 0.232) ** 2.2,
                   np.exp(-(tt - 0.232) / 0.045))
    env *= 0.5 - 0.5 * np.cos(np.pi * np.clip(tt / 0.02, 0, 1))      # de-click start
    common = pink(n)
    out = np.zeros((N, 2))
    for c, seed_mix in enumerate((0.28, -0.28)):
        side = pink(n)
        src = common + seed_mix * side / 0.28 * 0.35
        bp = svf_bandpass(src, fc * (1.0 + 0.04 * (c - 0.5)), q=1.15)
        out[:n, c] = bp * env
    # faint tonal swell underneath, for a polished, "designed" feel
    ph = 2 * np.pi * np.cumsum(170 * (520 / 170) ** np.clip(tt / 0.24, 0, 1)) / FS
    tone = np.sin(ph) * env * 0.10
    out[:n, 0] += tone
    out[:n, 1] += tone
    return out / np.max(np.abs(out))


# --------------------------------------------------------------- impact
def impact():
    out = np.zeros(N)
    i0 = int(T_IMPACT * FS)
    tt = t[i0:] - T_IMPACT
    f = 42 + (95 - 42) * np.exp(-tt / 0.055)
    ph = 2 * np.pi * np.cumsum(f) / FS
    atk = 0.5 - 0.5 * np.cos(np.pi * np.clip(tt / 0.004, 0, 1))
    sub = np.sin(ph) * atk * np.exp(-tt / 0.15)
    body = one_pole_lp(one_pole_lp(rng.standard_normal(len(tt)), 260), 260)
    body = body / np.max(np.abs(body)) * atk * np.exp(-tt / 0.032)
    click = highpass(rng.standard_normal(len(tt)), 2500) * np.exp(-tt / 0.0025)
    x = sub + 0.55 * body + 0.025 * click
    x = np.tanh(1.6 * x) / np.tanh(1.6)                 # gentle harmonics for small speakers
    out[i0:] = x
    # fade so it is fully decayed before the clip ends
    out *= 1 - np.clip((t - 1.55) / 0.30, 0, 1)
    return np.stack([out, out], axis=1) / np.max(np.abs(out))


# -------------------------------------------------------------- shimmer
def shimmer():
    out = np.zeros((N, 2))
    notes = np.array([2637.0, 3136.0, 3520.0, 3951.1, 4698.6, 5274.0, 6271.9, 7040.0])
    # grain density follows the light sweep (centre of the sweep ~0.98 s)
    cand = rng.uniform(0.30, 1.42, 400)
    dens = np.exp(-0.5 * ((cand - 0.98) / 0.24) ** 2) + 0.35 * np.exp(-0.5 * ((cand - 0.34) / 0.05) ** 2)
    times = np.sort(cand[rng.uniform(0, 1, cand.size) < dens * 0.22])
    for tg in times:
        f = rng.choice(notes) * rng.choice([1.0, 1.0, 2.0]) * (1 + rng.uniform(-0.003, 0.003))
        if f > 9500:
            f /= 2
        dur = rng.uniform(0.04, 0.16)
        n = int(dur * FS)
        i0 = int(tg * FS)
        if i0 + n >= N:
            continue
        tt = np.arange(n) / FS
        env = (1 - np.exp(-tt / 0.0015)) * np.exp(-tt / (dur / 3.2))
        g = np.sin(2 * np.pi * f * tt + rng.uniform(0, 2 * np.pi)) * env * rng.uniform(0.35, 1.0)
        pan = np.clip((tg - 0.58) / 0.80, 0, 1) * 1.3 - 0.65 + rng.uniform(-0.15, 0.15)
        pan = np.clip(pan, -0.9, 0.9)
        th = (pan + 1) * np.pi / 4
        out[i0:i0 + n, 0] += g * np.cos(th)
        out[i0:i0 + n, 1] += g * np.sin(th)
    # airy sustained glint under the grains
    env = np.exp(-0.5 * ((t - 0.98) / 0.26) ** 2)
    trem = 0.75 + 0.25 * np.sin(2 * np.pi * 11 * t)
    air = highpass(highpass(rng.standard_normal(N), 6000), 6000) * env * trem * 0.08
    out[:, 0] += air * np.cos(np.pi / 4)
    out[:, 1] += air * np.sin(np.pi / 4)
    out = apply_reverb(out, reverb_ir(0.6, 0.45, 7000), wet=0.55)
    out *= (1 - np.clip((t - 1.62) / 0.24, 0, 1))[:, None]
    return out / np.max(np.abs(out))


def main(path):
    mix = (db(-18.0) * whoosh()
           + db(-13.5) * impact()
           + db(-31.0) * shimmer())
    mix = apply_reverb(mix, reverb_ir(0.5, 0.35, 4500), wet=0.10)
    for c in range(2):
        mix[:, c] = highpass(mix[:, c], 22)
    # tiny fades at the clip edges
    mix *= np.clip(t / 0.003, 0, 1)[:, None] * np.clip((DUR - t) / 0.03, 0, 1)[:, None]
    peak = np.max(np.abs(mix))
    mix *= db(-12.0) / peak                     # master: peak at -12 dBFS
    pcm = np.clip(np.round(mix * (2 ** 23 - 1)), -2 ** 23, 2 ** 23 - 1).astype(np.int32)
    raw = pcm.astype('<i4').tobytes()
    b = np.frombuffer(raw, np.uint8).reshape(-1, 4)[:, :3].tobytes()
    with wave.open(path, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(3)
        w.setframerate(FS)
        w.writeframes(b)
    print(f"wrote {path}: {N} samples, {DUR:.2f} s")


if __name__ == "__main__":
    main(sys.argv[1])
