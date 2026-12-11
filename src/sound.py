"""Subtle sound design layered under the original soundtrack.

Synthesised: sub impact and riser on the drop, a soft whoosh on the
silhouette accent and the event slate. The two full-screen titles
('U NASTAVKU...' and 'ANDREJ VELANAC') use the client's own title SFX,
source/title_sfx.wav.
Writes a 48 kHz stereo WAV: original audio + SFX, peak-limited.
"""
import os, sys, subprocess, numpy as np
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from render import beat, BEAT, VIC_RAISE_OUT, INTRO_END, SRC, DUR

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


def reverb_ir(rng, dur, decay, lp=6000, pre=0.012):
    """Synthetic stereo room IR: pre-delay + exponentially decaying noise."""
    n = int(dur * SR); t = np.arange(n) / SR
    ir = np.zeros((n, 2))
    for c in range(2):
        x = bandnoise(n, 120, lp, rng) * np.exp(-t / decay)
        x[:int(pre * SR)] = 0
        ir[:, c] = x / np.sqrt((x ** 2).sum())
    return ir

def verb(sig, ir, wet):
    """Mono -> stereo: dry centre + convolved tail."""
    from scipy.signal import fftconvolve
    out = np.zeros((len(sig) + len(ir) - 1, 2))
    out[:len(sig), 0] += sig; out[:len(sig), 1] += sig
    for c in range(2):
        out[:, c] += wet * fftconvolve(sig, ir[:, c])
    return out

def keystroke(rng, kind='key'):
    """Mechanical keyboard press + release, every key slightly different."""
    dur = 0.16; n = int(dur * SR); t = np.arange(n) / SR
    v = 2 ** (rng.uniform(-0.12, 0.12))           # per-key pitch variation
    g = 10 ** (rng.uniform(-2, 1.5) / 20)          # per-key level variation
    y = np.zeros(n)
    # switch click (top of travel)
    y += bandnoise(n, 2200 * v, 7500 * v, rng) * np.exp(-t / 0.0022) * 0.9
    # bottom-out "thock": damped plastic/plate modes
    d = int(rng.uniform(0.006, 0.010) * SR)
    td = np.clip(t - d / SR, 0, None); on = (t >= d / SR)
    for f0, a, dec in ((rng.uniform(190, 260), 0.9, 0.018), (rng.uniform(620, 880), 0.55, 0.011),
                       (rng.uniform(1900, 2600), 0.30, 0.006)):
        y += on * a * np.sin(2 * np.pi * f0 * v * td) * np.exp(-td / dec)
    y += on * bandnoise(n, 400, 4000, rng) * np.exp(-td / 0.004) * 0.6
    # release (quieter, a little later)
    r = int(rng.uniform(0.070, 0.095) * SR)
    tr = np.clip(t - r / SR, 0, None); onr = (t >= r / SR)
    y += onr * bandnoise(n, 2600 * v, 8000 * v, rng) * np.exp(-tr / 0.0018) * 0.35
    y += onr * np.sin(2 * np.pi * 700 * v * tr) * np.exp(-tr / 0.006) * 0.2
    if kind == 'dot':                               # period key: a touch brighter, lighter
        y *= 0.85
    return g * y / (np.abs(y).max() + 1e-9)

def whoosh2(rng, dur=0.62, peak=0.62):
    """Air whoosh: band sweeps up then down around the peak, soft attack."""
    n = int(dur * SR); t = np.arange(n) / SR; u = t / dur
    out = np.zeros(n); blk = 1024; win = np.hanning(blk * 2)
    for st in range(0, n, blk):
        uu = st / n
        c = 350 * (9 ** (np.exp(-((uu - peak) / 0.22) ** 2)))   # 350 Hz -> ~3 kHz -> back
        seg = bandnoise(blk * 2, c * 0.5, c * 1.8, rng) * win
        e = min(n, st + blk * 2); out[st:e] += seg[:e - st]
    env = np.where(u < peak, (u / peak) ** 2.5, np.exp(-(u - peak) / 0.12))
    y = out * env
    return y / (np.abs(y).max() + 1e-9)

def reverse_swell(rng, dur):
    """Reversed reverb tail of a noise hit: sucks into the downbeat."""
    n = int(dur * SR); t = np.arange(n) / SR
    y = bandnoise(n, 300, 9000, rng) * np.exp(-t / (dur * 0.35))
    y = y[::-1] * np.linspace(0, 1, n) ** 0.5
    y[-int(0.015 * SR):] *= np.linspace(1, 0, int(0.015 * SR))
    return y / (np.abs(y).max() + 1e-9)

def big_hit(rng):
    """Layered cinematic impact: kick punch + sub drop + crack + low ring."""
    dur = 2.6; n = int(dur * SR); t = np.arange(n) / SR
    ph = 2 * np.pi * np.cumsum(48 + 110 * np.exp(-t / 0.035)) / SR
    kick = np.sin(ph) * np.exp(-t / 0.16)
    ph2 = 2 * np.pi * np.cumsum(29 + 30 * np.exp(-t / 0.4)) / SR
    sub = np.sin(ph2) * np.exp(-t / 0.9) * 0.8
    crack = bandnoise(n, 2500, 12000, rng) * np.exp(-t / 0.006) * 0.55
    body = bandnoise(n, 80, 900, rng) * np.exp(-t / 0.07) * 0.45
    ring = sum(a * np.sin(2 * np.pi * f * t) for f, a in ((97, .5), (211, .3), (347, .2), (523, .1)))
    ring = ring * np.exp(-t / 0.7) * 0.12 * (1 - np.exp(-t / 0.01))
    y = kick + sub + crack + body + ring
    return y / np.abs(y).max()

def stamp(rng):
    """Soft low 'letter stamp' for the name title."""
    n = int(0.25 * SR); t = np.arange(n) / SR
    ph = 2 * np.pi * np.cumsum(70 + 90 * np.exp(-t / 0.02)) / SR
    y = np.sin(ph) * np.exp(-t / 0.06) + bandnoise(n, 1500, 6000, rng) * np.exp(-t / 0.003) * 0.25
    return y / np.abs(y).max()

def place_st(buf, sig, t, gain, pan=0.0):
    i = int(round(t * SR)); e = min(len(buf), i + len(sig))
    l = gain * np.sqrt(0.5 * (1 - pan)) * np.sqrt(2); r = gain * np.sqrt(0.5 * (1 + pan)) * np.sqrt(2)
    buf[i:e, 0] += sig[:e - i, 0] * l; buf[i:e, 1] += sig[:e - i, 1] * r

def peak_limit(x, thr):
    """Look-ahead peak limiter: 2 ms attack window, 40 ms release."""
    from numpy.lib.stride_tricks import sliding_window_view
    env = np.abs(x).max(axis=1)
    g = np.minimum(1.0, thr / (env + 1e-9))
    w = int(0.002 * SR)
    g = sliding_window_view(np.pad(g, (w, w), constant_values=1), 2 * w + 1).min(axis=1)
    k = np.ones(int(0.04 * SR)) / int(0.04 * SR)
    g = np.minimum(g, np.convolve(g, k, 'same'))
    return x * g[:, None]

def load_title_sfx():
    fn = os.path.join(os.path.dirname(SRC), 'title_sfx.wav')
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', fn, '-ac', '2', '-ar', str(SR),
                          '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()

def main(out, clips_dir=None):
    """clips_dir: also write every SFX as its own WAV clip (plus the music)
    for an NLE, with the same ducking/fades as the mix, and audio.json
    describing where each clip sits (start in frames at 50 fps)."""
    rng = np.random.default_rng(3)
    music = load_src()
    ev = []                      # (name, track, buffer) per SFX event
    def new(name, track):
        b = np.zeros_like(music); ev.append((name, track, b)); return b
    db = lambda d: 10 ** (d / 20)
    # drop
    r = riser(rng, 0.78); place(new('riser_pred_drop', 'A3'), r, 12.846 - 0.78, db(-24))
    place(new('impact_drop', 'A4'), impact(rng), 12.846, db(-15))
    # silhouette accent
    place(new('whoosh_silueta', 'A2'), whoosh(rng, 0.45), 5.489 - 0.30, db(-27), pan=-0.2)
    # title SFX supplied by the client (source/title_sfx.wav, cut from their
    # reference clip) on both full-screen titles, replacing the synthesized
    # keystrokes / hit / stamps
    tsfx = load_title_sfx()
    # the clip is sharp key clicks (~33 dB crest): lift it under its own
    # peak limiter so the clicks read over the music without spiking
    # finale: the typing stops the moment the last letter (C) lands;
    # 13 letters on a quarter-beat stagger from the hit
    t_last = VIC_RAISE_OUT + 12 * BEAT / 4 + 0.04
    for nm, t0, t1, gain_db, fo in (('kucanje_U_NASTAVKU', beat(0), INTRO_END, 12, 0.08),
                                    ('kucanje_ANDREJ_VELANAC', VIC_RAISE_OUT, t_last, 18, 0.015)):
        seg = tsfx[:int((t1 - t0) * SR)] * db(gain_db)
        seg = peak_limit(seg, db(-7))
        nf = int(fo * SR); seg[-nf:] *= np.linspace(1, 0, nf)[:, None]
        nf = int(0.004 * SR); seg[:nf] *= np.linspace(0, 1, nf)[:, None]
        place_st(new(nm, 'A5'), seg, t0, 1.0)
    room = reverb_ir(rng, 0.6, 0.12, lp=7000)
    # event slate 'ADCC SERBIAN NATIONALS': a medium whoosh as the title slides in
    wh = whoosh2(rng, 0.62, 0.62)
    place_st(new('whoosh_ADCC_natpis', 'A2'), verb(wh, room, 0.2), 6.650 + 0.09 - 0.62 * 0.62, db(-12), pan=-0.3)
    sfx = sum(b for _, _, b in ev)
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
    write_wav(out, mix)
    if clips_dir:
        import json
        os.makedirs(clips_dir, exist_ok=True)
        FPS = 50; spf = SR // FPS
        items = []
        def clip(name, track, x, total=None):
            nz = np.nonzero(np.abs(x).max(axis=1) > 1e-7)[0]
            i0 = (nz[0] // spf) * spf if total is None else 0          # start on a frame
            i1 = int(np.ceil((nz[-1] + 1) / spf) * spf) if total is None else len(x)
            fn = f'{track}_{name}.wav'
            write_wav(os.path.join(clips_dir, fn), x[i0:i1])
            items.append(dict(name=name, track=track, file=fn, start=int(i0 // spf),
                              frames=int((i1 - i0) // spf)))
        clip('muzika_original', 'A1', music * fade[:, None], total=True)
        for name, track, b in ev:
            clip(name, track, b * (g * fade)[:, None])
        json.dump(items, open(os.path.join(clips_dir, 'audio.json'), 'w'), indent=1)
        print('clips', [(i['name'], i['start']) for i in items])

def write_wav(fn, x):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2',
                    '-i', '-', '-c:a', 'pcm_f32le', fn],
                   input=np.ascontiguousarray(x).astype('<f4').tobytes(), check=True)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
