"""
KupiMotor – kompletan zvuk (30 s, 48 kHz, stereo).
Sve je sintetisano u ovoj skripti (muzika, motor, mehanika, udari, riseri),
pa nema problema sa licencama. Naracija:
  - ako postoje assets/voice/line1.wav i line2.wav -> koriste se (pravi glas)
  - inace privremeni TTS (espeak-ng, srpski) kao vodic za tajming.
Izlaz: build/audio/mix.wav  (+ stems u build/audio/)
"""
import os, subprocess, numpy as np
from scipy import signal
from scipy.io import wavfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "build", "audio"); os.makedirs(OUT, exist_ok=True)
SR = 48000
DUR = 30.0
N = int(SR * DUR)
BPM = 120; BEAT = 60 / BPM
rng = np.random.default_rng(3)

def T(n): return np.arange(n) / SR
def empty(): return np.zeros((N, 2))
def place(buf, x, t0, gain=1.0, pan=0.0):
    if x.ndim == 1:
        l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
        x = np.stack([x * l * 1.414, x * r * 1.414], 1)
    i0 = int(t0 * SR)
    if i0 < 0: x = x[-i0:]; i0 = 0
    n = min(len(x), N - i0)
    if n > 0: buf[i0:i0 + n] += x[:n] * gain
def env_exp(n, tau): return np.exp(-T(n) / tau)
def lp(x, fc, order=2): b, a = signal.butter(order, fc / (SR / 2), "low"); return signal.lfilter(b, a, x, axis=0)
def hp(x, fc, order=2): b, a = signal.butter(order, fc / (SR / 2), "high"); return signal.lfilter(b, a, x, axis=0)
def bp(x, f1, f2, order=2): b, a = signal.butter(order, [f1 / (SR / 2), f2 / (SR / 2)], "band"); return signal.lfilter(b, a, x, axis=0)
def noise(n): return rng.standard_normal(n)
def norm(x, peak=1.0): m = np.max(np.abs(x)); return x / m * peak if m > 0 else x
def fade(x, fi=0.005, fo=0.02):
    x = x.copy(); a = int(fi * SR); b = int(fo * SR)
    if a: x[:a] *= np.linspace(0, 1, a)[:, None] if x.ndim == 2 else np.linspace(0, 1, a)
    if b: x[-b:] *= np.linspace(1, 0, b)[:, None] if x.ndim == 2 else np.linspace(1, 0, b)
    return x

def reverb(x, secs=2.2, mix=0.25, bright=6000):
    n = int(secs * SR)
    ir = np.stack([noise(n), noise(n)], 1) * env_exp(n, secs / 6.5)[:, None]
    ir = lp(ir, bright)
    ir[: int(0.012 * SR)] = 0
    wet = np.stack([signal.fftconvolve(x[:, 0], ir[:, 0])[: len(x)], signal.fftconvolve(x[:, 1], ir[:, 1])[: len(x)]], 1)
    wet = wet / (np.max(np.abs(wet)) + 1e-9) * np.max(np.abs(x)) * 0.9
    return x * (1 - mix) + wet * mix

def note(n):  # MIDI -> Hz
    return 440 * 2 ** ((n - 69) / 12)

# ------------------------------------------------------------------ instrumenti
def kick(big=False):
    n = int((0.9 if big else 0.45) * SR); t = T(n)
    f = 45 + 110 * np.exp(-t / 0.035)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * env_exp(n, 0.28 if big else 0.16)
    x += 0.4 * hp(noise(n), 2000) * env_exp(n, 0.004)
    return np.tanh(1.6 * x)

def snare():
    n = int(0.35 * SR)
    x = 0.8 * bp(noise(n), 1200, 7000) * env_exp(n, 0.07) + 0.5 * np.sin(2 * np.pi * 185 * T(n)) * env_exp(n, 0.05)
    return x

def clap():
    n = int(0.3 * SR); x = np.zeros(n)
    for d in (0, 0.011, 0.022):
        i = int(d * SR); m = n - i
        x[i:] += bp(noise(m), 900, 4000) * env_exp(m, 0.03 if d < 0.02 else 0.12)
    return x

def hat(open_=False):
    n = int((0.25 if open_ else 0.06) * SR)
    return hp(noise(n), 7000, 4) * env_exp(n, 0.07 if open_ else 0.015)

def saw(f, n, detune=0.0):
    t = T(n); out = np.zeros(n)
    for d in (-detune, 0, detune):
        out += signal.sawtooth(2 * np.pi * f * (1 + d) * t + rng.uniform(0, 6))
    return out / 3

def bass_note(f, dur):
    n = int(dur * SR)
    x = saw(f, n, 0.004) + 0.6 * np.sin(2 * np.pi * f / 2 * T(n))
    cutoff = 200 + 1400 * env_exp(n, 0.08)
    # vremenski promenljiv LP (blokovi)
    out = np.zeros(n); blk = 512; zi = None
    for i in range(0, n, blk):
        b, a = signal.butter(2, min(cutoff[i], 20000) / (SR / 2), "low")
        seg, zi = signal.lfilter(b, a, x[i:i + blk], zi=zi if zi is not None else signal.lfilter_zi(b, a) * 0)
        out[i:i + blk] = seg
    return np.tanh(1.5 * out) * fade(np.ones(n), 0.003, 0.03)

def pad(freqs, dur, bright=1800):
    n = int(dur * SR)
    x = sum(saw(f, n, 0.006) for f in freqs) / len(freqs)
    x = lp(x, bright)
    env = np.minimum(1, T(n) / 0.6) * np.minimum(1, (dur - T(n)) / 0.8).clip(0, 1)
    l = x * env; r = np.roll(x, 300) * env
    return np.stack([l, r], 1)

def riser(dur, f0=300, f1=6000, tone=True):
    n = int(dur * SR); t = T(n)
    x = noise(n)
    out = np.zeros(n); blk = 1024
    for i in range(0, n, blk):
        fc = f0 * (f1 / f0) ** (i / n)
        out[i:i + blk] = bp(x[i:i + blk + 0], fc * 0.7, min(fc * 1.4, 22000))[: len(out[i:i + blk])]
    env = (t / dur) ** 2
    if tone:
        f = 110 * (4 ** (t / dur))
        out += 0.5 * signal.sawtooth(2 * np.pi * np.cumsum(f) / SR) * 0.4
        out = lp(out, 9000)
    return out * env

def whoosh(dur=0.7, f_peak=1800, rev=False):
    n = int(dur * SR); t = T(n)
    x = noise(n); env = np.sin(np.pi * t / dur) ** 2
    out = np.zeros(n); blk = 512
    for i in range(0, n, blk):
        ph = i / n
        fc = 300 + f_peak * np.sin(np.pi * ph)
        out[i:i + blk] = bp(x[i:i + blk], fc * 0.6, fc * 1.6)[: len(out[i:i + blk])]
    out *= env
    if rev: out = out[::-1]
    return out

def impact(big=True):
    n = int(2.8 * SR); t = T(n)
    f = 32 + 80 * np.exp(-t / 0.08)
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * env_exp(n, 0.7)
    crack = hp(noise(n), 1500) * env_exp(n, 0.05)
    body = lp(noise(n), 400) * env_exp(n, 0.35)
    x = np.tanh(1.8 * (sub * 1.0 + crack * 0.35 + body * 0.6))
    return x

def metal_clank(f=None):
    f = f or rng.uniform(300, 900)
    n = int(0.9 * SR); t = T(n); x = np.zeros(n)
    for k, ratio in enumerate([1, 2.76, 5.4, 8.93, 13.3]):
        x += np.sin(2 * np.pi * f * ratio * t + rng.uniform(0, 6)) * env_exp(n, 0.35 / (k + 1)) / (k + 1)
    x += 0.5 * hp(noise(n), 2500) * env_exp(n, 0.01)
    return x * 0.6

def servo(dur=0.8, f0=180, f1=520):
    n = int(dur * SR); t = T(n)
    f = f0 + (f1 - f0) * (t / dur)
    x = signal.sawtooth(2 * np.pi * np.cumsum(f) / SR, 0.3) * 0.5 + 0.3 * bp(noise(n), 2000, 6000)
    x *= np.minimum(1, t / 0.05) * np.minimum(1, (dur - t) / 0.08)
    return lp(x, 5000)

def engine(dur, rpm_curve):
    """rpm_curve: funkcija t->rpm. 2-cilindar 4-takt."""
    n = int(dur * SR); t = T(n)
    rpm = rpm_curve(t)
    f0 = rpm / 60.0  # paljenje twin 270° ~ rpm/60
    ph = 2 * np.pi * np.cumsum(f0) / SR
    x = np.zeros(n)
    for k in range(1, 18):
        a = 1.0 / k ** 0.8 * (1 + 0.3 * np.sin(ph * 0.5 + k))
        x += a * np.sin(k * ph + rng.uniform(0, 6))
    pulse = (np.sin(ph) > 0.6).astype(float)
    pulse = lp(pulse, 600)
    x = x * (0.6 + 0.6 * pulse) + 0.6 * lp(noise(n), 900) * pulse
    load = np.clip((rpm - 1200) / 9000, 0, 1)
    x = np.tanh(x * (1.2 + 2.5 * load))
    x = lp(x, 2500) + 0.15 * hp(x, 2500)
    return x

# ------------------------------------------------------------------ MUZIKA
music = empty()
# 0-4 s: mracni dron (D)
dr = pad([note(38), note(45), note(50)], 4.6, 600)
place(music, dr, 0.0, 0.35)
place(music, lp(noise(int(4 * SR)), 120)[:, None] * np.ones((1, 2)) * 0.5, 0, 0.25)
# heartbeat kick u garazi (1, 2, 3 s)
for tt in (1.0, 2.0, 2.5, 3.0, 3.25, 3.5, 3.75):
    place(music, lp(kick(), 300), tt, 0.35)
# 4-10 s: half-time groove posle udara (salon se pali)
prog = [(50, [62, 65, 69]), (46, [58, 62, 65]), (41, [57, 60, 65]), (48, [55, 60, 64])]  # Dm Bb F C
bar = 4 * BEAT
for b in range(3):  # 4..10
    t0 = 4.0 + b * bar
    root, chord = prog[b % 4]
    place(music, pad([note(c) for c in chord], bar + 0.4, 1200 + b * 600), t0, 0.28)
    for i in range(4):
        tt = t0 + i * BEAT
        if t0 + i * BEAT >= 5.0:
            place(music, kick(), tt, 0.55 if i % 2 == 0 else 0.0)
            if i % 2 == 1: place(music, clap(), tt, 0.3, 0.1)
        place(music, bass_note(note(root - 12), BEAT * 0.9), tt, 0.32 if tt >= 5 else 0.0)
    for i in range(8):
        tt = t0 + i * BEAT / 2
        if tt >= 6.0: place(music, hat(), tt, 0.12, 0.3 if i % 2 else -0.3)
# 10-16 s: pun drop
for b in range(3):
    t0 = 10.0 + b * bar
    root, chord = prog[(b + 3) % 4] if b else prog[0]
    place(music, pad([note(c + 12) for c in chord], bar + 0.3, 3500), t0, 0.22)
    for i in range(4):
        tt = t0 + i * BEAT
        place(music, kick(), tt, 0.75)
        if i % 2 == 1: place(music, snare(), tt, 0.4, 0.05); place(music, clap(), tt, 0.25, -0.05)
        for s in range(2):
            place(music, bass_note(note(root - 12 + (12 if s else 0)), BEAT / 2 * 0.9), tt + s * BEAT / 2, 0.38)
    for i in range(16):
        tt = t0 + i * BEAT / 4
        place(music, hat(i % 4 == 2), tt, 0.1 if i % 2 else 0.16, 0.4 if i % 2 else -0.4)
# 14.5-16: riser + snare roll
place(music, riser(1.5, 400, 9000), 14.5, 0.45)
for i in range(12):
    place(music, snare(), 15.0 + i * (1.0 / 12), 0.12 + 0.02 * i)
# 16-22 s: transformacija – pulsirajuci arpeggio + bas, filter otvara
arp = [62, 65, 69, 74, 69, 65]
for i in range(int(6 / (BEAT / 4))):
    tt = 16.0 + i * BEAT / 4
    nt = arp[i % len(arp)] + (12 if (i // 24) % 2 else 0)
    n = int(BEAT / 4 * SR * 0.9)
    s = saw(note(nt), n, 0.003) * env_exp(n, 0.06)
    s = lp(s, 1200 + 5000 * (i / 48))
    place(music, s, tt, 0.13, 0.5 * np.sin(i))
for b in range(3):
    t0 = 16.0 + b * bar
    root, chord = prog[b % 4]
    for i in range(4):
        tt = t0 + i * BEAT
        place(music, kick(), tt, 0.6 if tt < 19.5 else 0.0)
        place(music, bass_note(note(root - 12), BEAT * 0.9), tt, 0.3 if tt < 19.5 else 0.0)
    place(music, pad([note(c) for c in chord], bar + 0.3, 2500), t0, 0.2)
place(music, riser(1.5, 300, 8000), 18.5, 0.4)
# 20-22: kratka tisina posle "usisavanja" pa UI
# 22-26 s: lagan groove ispod naracije (filtriran)
groove = empty()
for b in range(2):
    t0 = 22.0 + b * bar
    root, chord = prog[b % 4]
    place(groove, pad([note(c) for c in chord], bar + 0.3, 1500), t0, 0.25)
    for i in range(4):
        tt = t0 + i * BEAT
        place(groove, kick(), tt, 0.5)
        if i % 2 == 1: place(groove, clap(), tt, 0.25)
        place(groove, bass_note(note(root - 12), BEAT * 0.9), tt, 0.28)
    for i in range(8):
        place(groove, hat(), t0 + i * BEAT / 2, 0.08)
groove = lp(groove, 1600)
music += groove
place(music, riser(1.2, 500, 9000), 24.8, 0.35)
# 26-30 s: finale – veliki akord + udarci
place(music, pad([note(50), note(57), note(62), note(65), note(69), note(74)], 4.0, 4000), 26.0, 0.32)
for i, tt in enumerate([26.0, 27.0, 28.0]):
    place(music, kick(big=True), tt, 0.7)
place(music, bass_note(note(38), 3.5), 26.0, 0.35)
music = reverb(music, 1.6, 0.18)

# ------------------------------------------------------------------ SFX
sfx = empty()
# klik prekidaca fara (f15 = 0.47 s) + zujanje
place(sfx, metal_clank(2400) * 0.4, 0.47, 0.5, 0.2)
place(sfx, hp(noise(int(0.08 * SR)), 3000) * env_exp(int(0.08 * SR), 0.01), 0.47, 0.6)
# neonska lampa treperi (f44-56)
for tt in (1.47, 1.53, 1.67, 1.73, 1.87):
    n = int(0.06 * SR); place(sfx, (np.sin(2 * np.pi * 100 * T(n)) * 0.4 + hp(noise(n), 4000) * 0.3) * env_exp(n, 0.03), tt, 0.35)
hum = np.sin(2 * np.pi * 100 * T(int(2.2 * SR))) * 0.05
place(sfx, hum, 1.87, 0.5)
# motor: paljenje ~0.9 s, ler, gas pred udar
def rpm_a(t):
    r = np.full_like(t, 1150.0)
    r += 3500 * np.exp(-((t - 0.25) / 0.12) ** 2)       # startni trzaj
    r += 4200 * np.clip((t - 2.4) / 0.4, 0, 1) * np.exp(-np.clip(t - 2.8, 0, None) / 0.3)  # blip
    return r
eng = engine(4.3, rpm_a)
eng *= np.minimum(1, T(len(eng)) / 0.05)
starter = bp(noise(int(0.45 * SR)), 300, 1200) * (0.5 + 0.5 * np.sin(2 * np.pi * 22 * T(int(0.45 * SR))))
place(sfx, starter, 0.55, 0.25, -0.2)
place(sfx, eng, 0.95, 0.35)
# 4 s: UDAR + zidovi
place(sfx, riser(1.0, 200, 5000, tone=False), 3.0, 0.35)
place(sfx, impact(), 4.0, 0.9)
for k in range(20):
    place(sfx, metal_clank(), 4.05 + rng.uniform(0, 0.6), rng.uniform(0.15, 0.35), rng.uniform(-0.8, 0.8))
for k in range(6):
    place(sfx, whoosh(rng.uniform(0.6, 1.1), 1800), 4.1 + k * 0.12, 0.35, rng.uniform(-0.9, 0.9))
place(sfx, servo(0.9, 120, 400), 4.05, 0.3, -0.3); place(sfx, servo(0.9, 140, 480), 4.1, 0.3, 0.3)
# svetla salona se pale (5.0, 5.5, 6.0, 6.5 s) – "thunk" reflektora
for tt in (5.0, 5.5, 6.0, 6.5):
    n = int(0.5 * SR)
    th = lp(noise(n), 250) * env_exp(n, 0.08) + 0.4 * np.sin(2 * np.pi * 55 * T(n)) * env_exp(n, 0.12)
    place(sfx, th, tt, 0.5)
    place(sfx, metal_clank(1600) * 0.3, tt + 0.01, 0.25)
# 10-16: prolasci motora (doppler) na rezovima
def flyby(dur=1.6, rpm_peak=9000):
    def rc(t): return 5000 + rpm_peak * 0.5 * (1 + np.tanh((t - dur * 0.45) / 0.18))
    e = engine(dur, rc)
    t = T(len(e)); env = np.exp(-((t - dur * 0.5) / (dur * 0.25)) ** 2)
    e = e * env
    pan_t = np.tanh((t - dur * 0.5) / 0.3)
    return np.stack([e * (1 - pan_t) * 0.7, e * (1 + pan_t) * 0.7], 1)
for tt in (9.6, 11.6, 13.6):
    place(sfx, flyby(), tt, 0.4)
    place(sfx, whoosh(0.6, 2500), tt + 0.5, 0.3)
# kvad – dublji motor kod 12 s
# 16 s: udar + transformacija
place(sfx, impact(), 16.0, 0.85)
for k in range(10):
    place(sfx, servo(rng.uniform(0.4, 0.9), rng.uniform(100, 300), rng.uniform(400, 900)), 16.2 + k * 0.35, 0.2, rng.uniform(-0.7, 0.7))
    place(sfx, metal_clank(), 16.3 + k * 0.33, 0.18, rng.uniform(-0.7, 0.7))
# usisavanje u telefon (18.2-20 s) – reverse whoosh + sub drop
place(sfx, whoosh(1.8, 3000, rev=True), 18.2, 0.6)
n = int(1.2 * SR); t = T(n)
drop = np.sin(2 * np.pi * np.cumsum(90 * np.exp(-t / 0.4) + 30) / SR) * env_exp(n, 0.5)
place(sfx, drop, 19.95, 0.6)
place(sfx, impact(), 19.95, 0.55)
# UI "chime" kad se ekran upali (~20.3 s)
n = int(1.2 * SR); t = T(n)
chime = sum(np.sin(2 * np.pi * note(m) * t) * env_exp(n, 0.4) / (i + 1) for i, m in enumerate([86, 93, 98]))
place(sfx, chime, 20.25, 0.25)
# UI tap/swipe na promene ekrana (f660,705,745)
for f in (660, 705, 745):
    tt = f / 30
    n = int(0.05 * SR); place(sfx, bp(noise(n), 2000, 6000) * env_exp(n, 0.008), tt, 0.3)
    place(sfx, whoosh(0.3, 2500), tt, 0.12)
# 26 s: logo – udar + shimmer
place(sfx, impact(), 26.0, 0.8)
place(sfx, whoosh(0.9, 2500), 25.95, 0.3)
n = int(1.6 * SR); t = T(n)
shim = sum(np.sin(2 * np.pi * note(m) * t + i) * env_exp(n, 0.6) for i, m in enumerate([93, 98, 100, 105])) / 4
shim *= 1 + 0.5 * np.sin(2 * np.pi * 7 * t)
place(sfx, shim, 27.4, 0.22)  # sweep preko loga (f822)
place(sfx, metal_clank(3000) * 0.4, 27.75, 0.3)   # CTA
sfx = reverb(sfx, 1.2, 0.15)

# ------------------------------------------------------------------ NARACIJA
LINES = [
    ("line1", "Hoću da kupim motor. Koliko teško može da bude?", 0.45, 165),
    ("line2", "Pronaći motor nikad nije bilo lakše. Izabrati? E, to je već tvoj problem.", 21.75, 205),
]
voice = np.zeros(N)
voice_info = []
for name, text, t0, wpm in LINES:
    real = os.path.join(ROOT, "assets", "voice", name + ".wav")
    if os.path.exists(real):
        src = real; temp = False
    else:
        src = os.path.join(OUT, name + "_tts.wav"); temp = True
        subprocess.run(["espeak-ng", "-v", "sr", "-s", str(wpm), "-p", "30", "-a", "180", "-w", src, text], check=True)
    sr_, x = wavfile.read(src)
    x = x.astype(np.float64)
    if x.ndim == 2: x = x.mean(1)
    x /= (np.max(np.abs(x)) + 1e-9)
    if sr_ != SR:
        x = signal.resample_poly(x, SR, sr_)
    if temp:  # malo "radio" obrade da TTS zvuci manje sirovo
        x = hp(x, 90); x = lp(x, 7000)
    # kompresija
    x = np.sign(x) * (1 - np.exp(-2.2 * np.abs(x))) / (1 - np.exp(-2.2))
    i0 = int(t0 * SR); n = min(len(x), N - i0)
    voice[i0:i0 + n] += x[:n] * 0.9
    voice_info.append((name, t0, len(x) / SR, temp))
print("Naracija:", voice_info)
voice_st = np.stack([voice, voice], 1)
voice_st = reverb(voice_st, 0.6, 0.08)

# ducking muzike ispod glasa
env = np.abs(voice)
env = lp(env, 8)
env = np.clip(env / (env.max() + 1e-9) * 3, 0, 1)
duck = 1 - 0.55 * env
music *= duck[:, None]
sfx *= (1 - 0.3 * env)[:, None]

mix = music * 0.9 + sfx * 0.85 + voice_st * 1.0
# master: blagi kompresor + limiter
mix = np.tanh(mix * 1.1) * 0.95
mix = norm(mix, 0.89)
mix[-int(0.5 * SR):] *= np.linspace(1, 0, int(0.5 * SR))[:, None] ** 0.5
for nm, x in (("music", music), ("sfx", sfx), ("voice", voice_st), ("mix", mix)):
    wavfile.write(os.path.join(OUT, nm + ".wav"), SR, (np.clip(x, -1, 1) * 32767).astype(np.int16))
print("OK", OUT)
