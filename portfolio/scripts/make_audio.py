"""Audio za PERSONAL PORTFOLIO (sve sintetizovano ovde - bez licenci trecih strana).
Izlaz (48 kHz stereo, build/audio/):
  vo_clean.wav   - ociscen originalni snimak (ista duzina kao original, za A1 klipove u Premiere-u)
  vo_edit.wav    - VO rasporedjen po timeline-u (5 segmenata)
  music.wav      - muzika (A2)      sfx.wav - zvucni efekti (A3)      mix.wav - finalni miks"""
import os, subprocess, json
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
from config import *

SR = 48000
N = int(DUR * SR) + SR
OUTD = B("audio"); os.makedirs(OUTD, exist_ok=True)
rng = np.random.default_rng(11)
t_all = np.arange(N) / SR

def wav_write(path, x):
    x = np.asarray(x, np.float32)
    if x.ndim == 1: x = np.stack([x, x], 1)
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                          "-c:a", "pcm_s24le", path], stdin=subprocess.PIPE)
    p.stdin.write(x.astype(np.float32).tobytes()); p.stdin.close(); p.wait()

def wav_read(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()

def lp(x, fc, o=2): return sosfilt(butter(o, fc, "low", fs=SR, output="sos"), x, axis=0)
def hp(x, fc, o=2): return sosfilt(butter(o, fc, "high", fs=SR, output="sos"), x, axis=0)
def bp(x, lo, hi, o=2): return sosfilt(butter(o, [lo, hi], "band", fs=SR, output="sos"), x, axis=0)

def add(buf, sig, t0, gain=1.0, pan=0.0):
    i = int(t0 * SR)
    if i < 0: sig = sig[-i:]; i = 0
    n = min(len(sig), len(buf) - i)
    if n <= 0: return
    if sig.ndim == 1:
        l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
        buf[i:i + n, 0] += sig[:n] * gain * l * 1.414
        buf[i:i + n, 1] += sig[:n] * gain * r * 1.414
    else:
        buf[i:i + n] += sig[:n] * gain

def env(n, a, d, s=1.0, r=None):
    e = np.ones(n) * s
    ai = max(1, int(a * SR)); e[:ai] = np.linspace(0, 1, ai)
    di = int(d * SR)
    if di > 0: e[ai:ai + di] = np.linspace(1, s, len(e[ai:ai + di]))
    if r:
        ri = int(r * SR); e[-ri:] *= np.linspace(1, 0, ri)
    return e

def reverb_ir(sec=2.4, decay=3.0, seed=1):
    g = np.random.default_rng(seed)
    n = int(sec * SR); tt = np.arange(n) / SR
    ir = g.standard_normal((n, 2)) * np.exp(-decay * tt)[:, None]
    ir = lp(ir, 7000); ir[:int(0.01 * SR)] *= np.linspace(0, 1, int(0.01 * SR))[:, None]
    return ir / np.sqrt((ir ** 2).sum(0))

def reverb(x, wet=0.3, sec=2.4, decay=3.0):
    ir = reverb_ir(sec, decay)
    y = np.stack([fftconvolve(x[:, c], ir[:, c])[:len(x)] for c in range(2)], 1)
    return x * (1 - wet) + y * wet

def midi(m): return 440.0 * 2 ** ((m - 69) / 12)

# =========================================================== VO
src = wav_read(VO_SRC)
# ciscenje: HPF, blagi denoise preko ffmpeg-a, kompresija, prisustvo
tmp = os.path.join(OUTD, "vo_tmp.wav")
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", VO_SRC, "-af",
                "highpass=f=85,afftdn=nr=10:nf=-42,equalizer=f=220:t=q:w=1.2:g=-2.5,equalizer=f=3200:t=q:w=1.0:g=3,"
                "acompressor=threshold=-20dB:ratio=3:attack=6:release=120:makeup=4,alimiter=limit=0.9",
                "-ar", str(SR), "-ac", "2", tmp], check=True)
vo_clean = wav_read(tmp); os.remove(tmp)
wav_write(os.path.join(OUTD, "vo_clean.wav"), vo_clean)
vo = np.zeros((N, 2), np.float32)
for rs, re_, ts in VO_SEGS:
    seg = vo_clean[int(rs * SR):int(re_ * SR)].copy()
    f_ = int(0.012 * SR)
    seg[:f_] *= np.linspace(0, 1, f_)[:, None]; seg[-f_:] *= np.linspace(1, 0, f_)[:, None]
    add(vo, seg, ts)
vo_level = np.sqrt(np.mean(vo[np.abs(vo).max(1) > 0.01] ** 2))
vo *= 0.16 / (vo_level + 1e-9)

# =========================================================== MUZIKA
mus = np.zeros((N, 2), np.float32)
BEAT = 0.5   # 120 BPM
def saw(freq, n, det=0.0):
    ph = np.cumsum(np.full(n, freq * (1 + det) / SR)) % 1.0
    return 2 * ph - 1

def pad_chord(notes, t0, t1, gain=0.06, bright=1400, att=1.2):
    n = int((t1 - t0 + 1.5) * SR)
    s = np.zeros((n, 2))
    for m in notes:
        for d, pn in ((-0.004, -0.6), (0.0, 0.0), (0.005, 0.6)):
            v = saw(midi(m), n, d)
            l, r = np.cos((pn + 1) * np.pi / 4), np.sin((pn + 1) * np.pi / 4)
            s[:, 0] += v * l; s[:, 1] += v * r
    s = lp(s, bright, 4)
    e = env(n, att, 0, 1, 1.5)
    add(mus, s * e[:, None] * gain / len(notes), t0)

# akordi (d-mol -> optimisticnije F-dur na kraju)
CH = [(0.0, 5.3, [50, 57, 62, 65]),            # Dm
      (5.3, 10.3, [46, 53, 58, 62, 65]),       # Bb
      (10.3, 14.8, [41, 53, 57, 60, 65]),      # F
      (14.8, 19.3, [48, 55, 60, 64, 67]),      # C
      (19.3, 22.0, [43, 55, 58, 62, 67]),      # Gm
      (22.0, 24.7, [46, 58, 62, 65, 70]),      # Bb
      (24.7, 29.0, [41, 57, 60, 65, 69, 72])]  # F add
for a, b, notes in CH:
    bright = 900 if a < 10 else (2200 if a < 19.3 else 1500)
    if a >= 24.7: bright = 2600
    pad_chord(notes, a, b, 0.085 if a < 10.3 else (0.05 if a < 24.7 else 0.09), bright, att=0.6 if a > 0 else 2.0)

# zvonasti motiv (uvod i kraj)
def bell(freq, dur=2.5):
    n = int(dur * SR); tt = np.arange(n) / SR
    s = (np.sin(2 * np.pi * freq * tt) + 0.35 * np.sin(2 * np.pi * freq * 2.76 * tt) * np.exp(-tt * 3)
         + 0.2 * np.sin(2 * np.pi * freq * 5.4 * tt) * np.exp(-tt * 6))
    return s * np.exp(-tt * 1.6) * env(n, 0.003, 0)
for tt_, m in ((0.9, 74), (1.9, 72), (2.9, 69), (3.9, 65), (5.6, 70), (6.6, 69), (7.6, 65), (8.6, 62)):
    add(mus, bell(midi(m)), tt_, 0.05, pan=0.3 * np.sin(tt_))
for tt_, m in ((25.75, 69), (26.25, 72), (26.75, 77), (27.25, 76)):
    add(mus, bell(midi(m), 3.0), tt_, 0.05, pan=0.25 * np.cos(tt_))

# arpeggio 16-ine (scena 3) + sub puls
def pluck(freq, dur=0.32):
    n = int(dur * SR); tt = np.arange(n) / SR
    s = saw(freq, n) * 0.6 + np.sin(2 * np.pi * freq * tt)
    s = lp(s, 3000) * np.exp(-tt * 11)
    return s * env(n, 0.002, 0)
for a, b, notes in CH:
    if not (10.3 <= a < 19.3): continue
    seq = [notes[1] + 12, notes[2] + 12, notes[3] + 12, notes[2] + 12]
    k = 0; x = a
    while x < b - 0.01:
        add(mus, pluck(midi(seq[k % 4])), x, 0.06, pan=0.35 * (1 if k % 2 else -1))
        x += BEAT / 4; k += 1
def sub_hit(freq, dur=0.42):
    n = int(dur * SR); tt = np.arange(n) / SR
    f = freq * (1 + 1.5 * np.exp(-tt * 40))
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 7)
def hat(dur=0.06, g=1.0):
    n = int(dur * SR); s = hp(rng.standard_normal(n), 7000) * np.exp(-np.arange(n) / SR * 60)
    return s * g
def kick():
    n = int(0.5 * SR); tt = np.arange(n) / SR
    f = 48 + 110 * np.exp(-tt * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 6) + hp(rng.standard_normal(n), 2000) * np.exp(-tt * 200) * 0.3
for a, b, notes in CH:
    if not (10.3 <= a < 19.3): continue
    x = a; k = 0
    while x < b - 0.01:
        add(mus, sub_hit(midi(notes[0] - 12)), x, 0.22)
        if k % 2 == 0: add(mus, kick(), x, 0.30)
        add(mus, hat(), x + BEAT / 2, 0.05, pan=0.2)
        add(mus, hat(0.03), x + BEAT * 0.75, 0.025, pan=-0.3)
        x += BEAT; k += 1
# S4: polovicni tempo, "heartbeat" koji vodi ka sklapanju
x = 19.3
while x < 24.5:
    add(mus, kick(), x, 0.22); add(mus, sub_hit(midi(31)), x, 0.15)
    x += BEAT * 2 if x < 21.8 else BEAT
# drone/sub ispod svega
dr = np.sin(2 * np.pi * midi(26) * t_all) * 0.5 + np.sin(2 * np.pi * midi(38) * t_all) * 0.2
de = np.clip(t_all / 1.5, 0, 1) * (1 - np.clip((t_all - 27.2) / 0.8, 0, 1))
add(mus, (dr * de)[:N], 0, 0.05)
mus = reverb(mus, 0.28, 2.8, 2.4)

# =========================================================== SFX
sfx = np.zeros((N, 2), np.float32)
def noise(n): return rng.standard_normal(n)
def whoosh(dur, lo=300, hi=4000, rev=False, g=1.0):
    n = int(dur * SR); tt = np.linspace(0, 1, n)
    x = noise(n)
    out = np.zeros(n); blk = 1024
    for i in range(0, n, blk):
        c = tt[min(i, n - 1)]
        fc = lo + (hi - lo) * (np.sin(np.pi * c) if not rev else c ** 2)
        out[i:i + blk] = bp(x[i:i + blk], max(60, fc * 0.6), min(18000, fc * 1.5), 1)
    e = np.sin(np.pi * tt) ** 1.5 if not rev else tt ** 2.5 * (1 - np.clip((tt - 0.97) / 0.03, 0, 1))
    return out * e * g
def impact(g=1.0, low=40, dur=2.2):
    n = int(dur * SR); tt = np.arange(n) / SR
    f = low + 90 * np.exp(-tt * 18)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 2.2)
    crack = lp(noise(n), 5000) * np.exp(-tt * 25) * 0.6
    tail = lp(noise(n), 900) * np.exp(-tt * 3.5) * 0.35
    return (body + crack + tail) * g
def riser(dur, g=1.0, f0=200, f1=2400):
    n = int(dur * SR); tt = np.linspace(0, 1, n)
    f = f0 * (f1 / f0) ** tt
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.3 + np.sin(2 * np.pi * np.cumsum(f * 1.5) / SR) * 0.15
    nz = whoosh(dur, 400, 9000, rev=True)
    return (tone * tt ** 2 + nz) * g
def click(freq=2400, dur=0.05, g=1.0):
    n = int(dur * SR); tt = np.arange(n) / SR
    return np.sin(2 * np.pi * freq * tt) * np.exp(-tt * 90) * g
def thud(g=1.0):
    n = int(0.35 * SR); tt = np.arange(n) / SR
    f = 70 + 160 * np.exp(-tt * 40)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 14) + bp(noise(n), 1500, 6000) * np.exp(-tt * 70) * 0.4) * g
def beep(f1, dur=0.09, g=1.0):
    n = int(dur * SR); tt = np.arange(n) / SR
    return np.sin(2 * np.pi * f1 * tt) * env(n, 0.004, 0, 1, 0.03) * g
def shimmer(dur=1.2, g=1.0):
    n = int(dur * SR); tt = np.arange(n) / SR; s = np.zeros(n)
    for k, fr in enumerate((2093, 2637, 3136, 4186)):
        s += np.sin(2 * np.pi * fr * tt + k) * np.exp(-tt * (2 + k))
    return s * env(n, 0.01, 0) * g * 0.25
def tape(dur, up=True, g=1.0):
    n = int(dur * SR); tt = np.linspace(0, 1, n)
    f = (150 + 1800 * tt ** 2) if up else (1800 * (1 - tt) ** 2 + 80)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.4 + whoosh(dur, 500, 6000) * 0.8) * g

ft = lambda fr: fr / FPS
# S1: laser + slova + udar
add(sfx, riser(0.12, 0.4, 2000, 9000), 0.0)
add(sfx, impact(0.75, 36), ft(9))
for i in range(12):
    st = 1 + i if i < 5 else 3 + (i - 5)
    add(sfx, thud(0.25), ft(st + 7), pan=np.clip((i % 7 - 3) / 4, -1, 1))
add(sfx, whoosh(1.0, 300, 3000, g=0.25), ft(80), pan=-0.5)          # svetlosni snop
add(sfx, riser(1.0, 0.35), ft(118))
add(sfx, whoosh(0.9, 200, 6000, g=0.7), ft(132))                      # prolaz kroz O
add(sfx, impact(0.45, 50, 1.6), ft(160))
# S2
for fr_ in (f(T["godina"]) - 3, f(T["jiujitsu"]) - 2, f(T["kreativnost"]) - 2):
    add(sfx, whoosh(0.35, 800, 5000, g=0.22), ft(fr_) - 0.1); add(sfx, click(1800, 0.06, 0.25), ft(fr_ + 3))
add(sfx, whoosh(2.5, 200, 1500, g=0.18), ft(175), pan=0.4)            # orbit vazduh
add(sfx, riser(1.2, 0.45), ft(280)); add(sfx, whoosh(0.8, 300, 5000, g=0.5), ft(290))
add(sfx, impact(0.5, 60, 1.4), ft(318)); add(sfx, shimmer(1.0, 0.6), ft(318))
# S3: blokovi, keyframe-ovi, kartice
for i in range(14):
    add(sfx, click(1200 + 80 * (i % 5), 0.04, 0.22), ft(314 + 2 * i), pan=(i % 5 - 2) / 3)
for i in range(14):
    xk = -3.4 + i * 0.52
    tp = 318 + (xk + 3.7) / 7.6 * (412 - 318)
    add(sfx, beep(2600 + 60 * i, 0.05, 0.06), ft(tp), pan=(xk / 4))
for i in range(3):
    add(sfx, whoosh(0.3, 1000, 7000, g=0.3), ft(f(T["reels"]) - 4 + i * 3), pan=-0.5 + i * 0.5)
add(sfx, whoosh(0.6, 300, 4000, g=0.4), ft(f(T["cinematic"]) - 3), pan=0.6)
add(sfx, riser(0.9, 0.5), ft(380)); add(sfx, whoosh(0.5, 400, 8000, g=0.6), ft(396))
add(sfx, impact(0.5, 55, 1.2), ft(DEMO["grade"][0])); add(sfx, shimmer(0.8, 0.5), ft(DEMO["grade"][0]))
add(sfx, whoosh(0.9, 600, 5000, g=0.35), ft(DEMO["grade"][0] + 8))    # wipe
add(sfx, impact(0.3, 70, 0.8), ft(DEMO["track"][0]))
for i in range(4): add(sfx, beep(1400, 0.05, 0.12), ft(DEMO["track"][0] + 2 * i))
add(sfx, beep(1760, 0.08, 0.2), ft(DEMO["track"][0] + 10)); add(sfx, beep(2349, 0.14, 0.2), ft(DEMO["track"][0] + 12.5))
add(sfx, whoosh(0.35, 1200, 6000, g=0.25), ft(DEMO["track"][0] + 13))
s0 = DEMO["speed"][0]
add(sfx, impact(0.3, 70, 0.8), ft(s0))
add(sfx, tape(ft(16), True, 0.45), ft(s0 + 8)); add(sfx, tape(ft(10), False, 0.4), ft(s0 + 24))
add(sfx, whoosh(ft(22), 2000, 300, rev=True, g=0.5), ft(DEMO["mask"][0]))
add(sfx, impact(0.55, 45, 1.8), ft(DEMO["mask"][1]))
# S4: klipovi lete, zakljucavaju se
add(sfx, whoosh(2.0, 200, 1200, g=0.2), ft(560), pan=-0.3)
for i in range(24):
    tt_ = 612 + rng.integers(0, 22)
    add(sfx, whoosh(0.55, 500, 4000, g=0.08), ft(tt_ + 10), pan=rng.uniform(-0.8, 0.8))
    add(sfx, click(900 + rng.integers(0, 600), 0.05, 0.12), ft(tt_ + 34), pan=rng.uniform(-0.6, 0.6))
add(sfx, impact(0.55, 50, 1.6), ft(698)); add(sfx, shimmer(1.2, 0.7), ft(697))
add(sfx, whoosh(0.6, 800, 7000, g=0.35), ft(696))
for fr_ in (f(T["umetnost"]) - 1, f(T["pricanja"]) - 1, f(T["price"]) - 1):
    add(sfx, thud(0.35), ft(fr_))
add(sfx, riser(ft(26), 0.6, 150, 3000), ft(716))
add(sfx, impact(0.75, 32, 3.0), ft(742))
# S5
add(sfx, shimmer(1.8, 0.6), ft(f(T["pocetak"])))
add(sfx, whoosh(1.2, 300, 2500, g=0.25), ft(f(T["pocetak"]) + 2))
add(sfx, click(2200, 0.05, 0.15), ft(f(T["pocetak"]) + 14)); add(sfx, click(2600, 0.05, 0.12), ft(f(T["pocetak"]) + 28))
sfx = reverb(sfx, 0.18, 1.8, 3.5)

# =========================================================== miks
vo_env = np.abs(vo).max(1)
k = int(0.12 * SR)
vo_env = np.convolve(vo_env, np.ones(k) / k, "same")
duck = 1 - 0.45 * np.clip(vo_env / 0.05, 0, 1)
mus_d = mus * duck[:, None]
music_g, sfx_g = 0.85, 0.75
mix = vo + mus_d * music_g + sfx * sfx_g
# fade-out
fo = np.clip((DUR - t_all) / 0.6, 0, 1)[:, None]
mix *= fo
mix = np.tanh(mix * 1.15) / 1.15
NN = int(DUR * SR)
for name, x in (("vo_edit", vo), ("music", mus * music_g * fo), ("sfx", sfx * sfx_g * fo), ("mix", mix)):
    wav_write(os.path.join(OUTD, name + ".wav"), x[:NN])
# loudness -14 LUFS (za mreze) na miksu
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", os.path.join(OUTD, "mix.wav"), "-af",
                "loudnorm=I=-14:TP=-1.0:LRA=9", "-ar", str(SR), "-c:a", "pcm_s24le",
                os.path.join(OUTD, "mix_norm.wav")], check=True)
print("audio ok")
