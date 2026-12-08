"""Subtle sound design layered under the original soundtrack.

Everything is synthesised (no library samples): sub impacts on the drop and
the victory hit, filtered-noise risers into both, a soft whoosh on the
silhouette accent, and very quiet ticks on the title letters / dots.
Writes a 48 kHz stereo WAV: original audio + SFX, peak-limited.
"""
import sys, subprocess, numpy as np
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from render import beat, BEAT, VIC_RAISE_OUT, INTRO_END, SRC

SR = 48000

def load_src():
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', SRC, '-vn', '-ac', '2', '-ar', str(SR),
                          '-f', 'f32le', '-'], capture_output=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()

def onepole_lp(x, fc):
    a = np.exp(-2 * np.pi * fc / SR); y = np.empty_like(x); s = 0.0
    for i in range(len(x)):
        s = (1 - a) * x[i] + a * s; y[i] = s
    return y

def bandnoise(n, f_lo, f_hi, rng):
    X = np.fft.rfft(rng.standard_normal(n))
    fr = np.fft.rfftfreq(n, 1 / SR)
    X[(fr < f_lo) | (fr > f_hi)] = 0
    y = np.fft.irfft(X, n)
    return y / (np.abs(y).max() + 1e-9)

def sweep_noise(n, f0, f1, rng):
    """Noise whose band centre sweeps f0 -> f1 (STFT-style, 4096 blocks)."""
    out = np.zeros(n); blk = 2048; win = np.hanning(blk * 2)
    for i, st in enumerate(range(0, n, blk)):
        c = f0 * (f1 / f0) ** (st / max(n - 1, 1))
        seg = bandnoise(blk * 2, c * 0.6, c * 1.6, rng) * win
        e = min(n, st + blk * 2); out[st:e] += seg[:e - st]
    return out / (np.abs(out).max() + 1e-9)

def impact(rng, dur=1.6, f0=72, f1=34):
    n = int(dur * SR); t = np.arange(n) / SR
    ph = 2 * np.pi * np.cumsum(f1 + (f0 - f1) * np.exp(-t / 0.18)) / SR
    sub = np.sin(ph) * np.exp(-t / 0.45)
    click = bandnoise(n, 1500, 9000, rng) * np.exp(-t / 0.012) * 0.35
    body = bandnoise(n, 90, 700, rng) * np.exp(-t / 0.09) * 0.5
    tail = bandnoise(n, 200, 3000, rng) * np.exp(-t / 0.6) * 0.06   # room tail
    y = sub + click + body + tail
    return y / np.abs(y).max()

def riser(rng, dur):
    n = int(dur * SR); t = np.arange(n) / SR
    y = sweep_noise(n, 400, 5000, rng)
    env = (t / dur) ** 2.2
    env[-int(0.02 * SR):] *= np.linspace(1, 0, int(0.02 * SR))     # clean cut into hit
    return y * env

def whoosh(rng, dur=0.5):
    n = int(dur * SR); t = np.arange(n) / SR
    y = sweep_noise(n, 2500, 300, rng)
    env = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 2
    return y * env

def tick(rng, f=3200, dur=0.05):
    n = int(dur * SR); t = np.arange(n) / SR
    y = np.sin(2 * np.pi * f * t) * np.exp(-t / 0.008) + bandnoise(n, 4000, 12000, rng) * np.exp(-t / 0.004) * 0.4
    return y / np.abs(y).max()

def place(buf, sig, t, gain, pan=0.0):
    i = int(round(t * SR))
    if i < 0:
        sig = sig[-i:]; i = 0
    e = min(len(buf), i + len(sig))
    if e <= i:
        return
    l = gain * np.sqrt(0.5 * (1 - pan)); r = gain * np.sqrt(0.5 * (1 + pan))
    buf[i:e, 0] += sig[:e - i] * l; buf[i:e, 1] += sig[:e - i] * r

def main(out):
    rng = np.random.default_rng(3)
    music = load_src()
    sfx = np.zeros_like(music)
    db = lambda d: 10 ** (d / 20)
    # drop
    r = riser(rng, 0.78); place(sfx, r, 12.846 - 0.78, db(-24))
    place(sfx, impact(rng), 12.846, db(-15))
    # silhouette accent
    place(sfx, whoosh(rng, 0.45), 5.489 - 0.30, db(-27), pan=-0.2)
    # victory build + hit
    r = riser(rng, VIC_RAISE_OUT - 22.357); place(sfx, r, 22.357, db(-22))
    place(sfx, impact(rng, 2.2, 64, 30), VIC_RAISE_OUT, db(-13))
    # opening title 'U NASTAVKU...': barely-there ticks, dots slightly louder
    for i in range(9):
        place(sfx, tick(rng, 2600 + 90 * i), beat(0) + i * BEAT / 4, db(-38), pan=-0.6 + 0.15 * i)
    for j in (1, 2, 3):
        place(sfx, tick(rng, 1900), beat(2) + j * BEAT / 2, db(-31))
    # finale title 'ANDREJ VELANAC'
    for i in range(13):
        place(sfx, tick(rng, 2400 + 70 * i), VIC_RAISE_OUT + i * BEAT / 4, db(-38), pan=-0.6 + 0.1 * i)
    mix = music + sfx
    peak = np.abs(mix).max()
    # duck only the SFX where they would push past the original's own peak,
    # so the soundtrack itself is never altered
    ceiling = np.maximum(np.abs(music).max(axis=1), 0.97)
    over = np.abs(mix).max(axis=1)
    g = np.ones(len(mix))
    m = over > ceiling
    sabs = np.abs(sfx).max(axis=1) + 1e-9
    g[m] = np.clip(1 - (over[m] - ceiling[m]) / sabs[m], 0, 1)
    # smooth gain (fast attack via min-filter, 20 ms release)
    from numpy.lib.stride_tricks import sliding_window_view
    w = int(0.005 * SR)
    gp = np.pad(g, (w, w), constant_values=1)
    g = sliding_window_view(gp, 2 * w + 1).min(axis=1)
    k = np.ones(int(0.02 * SR)) / int(0.02 * SR)
    g = np.minimum(g, np.convolve(g, k, 'same'))
    mix = music + sfx * g[:, None]
    # tail fade to match picture
    n = len(mix); t = np.arange(n) / SR
    fade = np.clip(1 - (t - 25.05) / 0.7, 0, 1); mix *= fade[:, None]
    print('music peak', np.abs(music).max(), 'mix peak in', peak, 'out', np.abs(mix).max())
    # float WAV: no hard clipping of the original's hot peaks
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2',
                    '-i', '-', '-c:a', 'pcm_f32le', out],
                   input=mix.astype('<f4').tobytes(), check=True)

if __name__ == '__main__':
    main(sys.argv[1])
