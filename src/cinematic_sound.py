"""Sound design for the cinematic intro (src/cinematic.py), mixed under the
original soundtrack (which is never altered; SFX duck only where they would
push past the original's own peak).

  cold open : layered hit, slow-motion sub drone, freeze = shutter + ring
  rewind    : the fight's own music reversed at a rising rate + air sweep
  arrival   : air / distant city bed, reverse swell into the walk-out hit
  walk-out  : arena boom, heartbeat (half-time on the grid) rising to the drop,
              low drone, metallic stamp for the "60"
  drop      : everything lands; body hits on the flash cuts
  victory   : riser + hit into the raise, soft stamps for the name
  end card  : one deep boom on black and a long tail
Usage: python3 cinematic_sound.py OUT.wav
"""
import os, sys, subprocess, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render import beat, BEAT, VIC_RAISE_OUT
import sound as S
from sound import (SR, load_src, bandnoise, sweep_noise, impact, riser, whoosh, place, place_st,
                   reverb_ir, verb, whoosh2, reverse_swell, big_hit, stamp)

DUR = 25.8
b = beat
END_T = b(64)
DROP = b(33)

def heartbeat(rng, strength=1.0):
    """lub-dub: two damped low thumps."""
    n = int(0.6 * SR); t = np.arange(n) / SR
    y = np.zeros(n)
    for d, a, f0 in ((0.0, 1.0, 58), (0.17, 0.7, 52)):
        tt = np.clip(t - d, 0, None); on = t >= d
        ph = 2 * np.pi * np.cumsum(on * (f0 + 30 * np.exp(-tt / 0.02))) / SR
        y += on * a * np.sin(ph) * np.exp(-tt / 0.07)
        y += on * a * bandnoise(n, 60, 300, rng) * np.exp(-tt / 0.02) * 0.25
    return strength * y / np.abs(y).max()

def drone(rng, dur, f0, f1):
    n = int(dur * SR); t = np.arange(n) / SR
    f = f0 * (f1 / f0) ** (t / dur)
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.sin(ph) + 0.35 * np.sin(2 * ph + 0.3) + 0.15 * np.sin(3.01 * ph)
    y += bandnoise(n, 40, 220, rng) * 0.5
    env = np.minimum(1, t / (0.3 * dur)) * np.minimum(1, (dur - t) / 0.15)
    return y * env / np.abs(y).max()

def air_bed(rng, dur):
    n = int(dur * SR); t = np.arange(n) / SR
    y = bandnoise(n, 150, 2500, rng) * (0.7 + 0.3 * np.sin(2 * np.pi * 0.23 * t))
    y += bandnoise(n, 30, 120, rng) * 0.6                     # distant traffic rumble
    env = np.minimum(1, t / 0.35) * np.minimum(1, (dur - t) / 0.3)
    return y * env / np.abs(y).max()

def shutter(rng):
    n = int(0.12 * SR); t = np.arange(n) / SR
    y = bandnoise(n, 1500, 9000, rng) * np.exp(-t / 0.004)
    t2 = np.clip(t - 0.045, 0, None)
    y += (t >= 0.045) * bandnoise(n, 1200, 7000, rng) * np.exp(-t2 / 0.006) * 0.7
    y += np.sin(2 * np.pi * 180 * t) * np.exp(-t / 0.02) * 0.4
    return y / np.abs(y).max()

def ring(dur, f=5200):
    n = int(dur * SR); t = np.arange(n) / SR
    return np.sin(2 * np.pi * f * t) * np.exp(-t / (dur * 0.4)) * np.minimum(1, t / 0.01)

def metal_stamp(rng):
    """Low metallic hit with inharmonic ring (the '60')."""
    dur = 2.0; n = int(dur * SR); t = np.arange(n) / SR
    y = np.zeros(n)
    for f, a, d in ((87, 1.0, 0.5), (213, 0.5, 0.35), (391, 0.35, 0.25), (742, 0.2, 0.18), (1311, 0.12, 0.1)):
        y += a * np.sin(2 * np.pi * f * t) * np.exp(-t / d)
    y += bandnoise(n, 800, 7000, rng) * np.exp(-t / 0.01) * 0.6
    ph = 2 * np.pi * np.cumsum(40 + 60 * np.exp(-t / 0.05)) / SR
    y += np.sin(ph) * np.exp(-t / 0.3) * 0.9
    return y / np.abs(y).max()

def rewind(music, rng, t0, t1):
    """The fight's music played backwards at a rate that rises then falls."""
    dur = t1 - t0; n = int(dur * SR)
    u = np.arange(n) / n
    rate = 1.0 + 9.0 * np.sin(np.pi * u) ** 1.5             # 1x -> 10x -> 1x
    pos = np.cumsum(rate)                                     # samples read (backwards)
    start = int(20.5 * SR)
    idx = np.clip(start - pos, 0, len(music) - 1)
    i0 = idx.astype(int); fr = idx - i0
    seg = music[i0] * (1 - fr[:, None]) + music[np.minimum(i0 + 1, len(music) - 1)] * fr[:, None]
    # band-limit (sounds like it is behind tape heads) and shape
    from scipy.signal import butter, sosfilt
    sos = butter(4, [250, 6000], 'bandpass', fs=SR, output='sos')
    seg = sosfilt(sos, seg, axis=0)
    env = np.sin(np.pi * u) ** 0.6
    seg *= env[:, None]
    air = sweep_noise(n, 600, 4000, rng) * np.sin(np.pi * u) ** 2 * 0.25
    seg += air[:, None]
    return seg / np.abs(seg).max()

# typed captions: (text, time the first character lands, click offset into the clip)
TYPED = [('ADCC SERBIAN NATIONALS 2026', b(8) + 0.10, 0),
         ('ANDREJ VELANAC', b(14) + 0.30, 30)]
PRE = 0.012            # clip starts this long before its first click

_clicks = None
def clicks():
    """Onset times of the keyboard clicks in source/title_sfx.wav."""
    global _clicks
    if _clicks is None:
        import librosa
        x = S.load_title_sfx().mean(1).astype(np.float32)
        _clicks = librosa.onset.onset_detect(y=x, sr=SR, units='time', hop_length=256, delta=0.05)
    return _clicks

def char_times(text, t0, off):
    """Output time each character of `text` appears (spaces ride with the next key)."""
    c = clicks()
    out, k = [], 0
    for ch in text:
        out.append(t0 + c[off + k] - c[off])
        if ch != ' ':
            k += 1
    # a space appears with the character after it
    for i in range(len(text) - 2, -1, -1):
        if text[i] == ' ':
            out[i] = out[i + 1]
    return out

def typing_segment(tsfx, text, off):
    c = clicks()
    nkeys = sum(ch != ' ' for ch in text)
    a = int((c[off] - PRE) * SR)
    e = int((c[off + nkeys - 1] + 0.07) * SR)
    seg = tsfx[a:e].copy()
    nf = int(0.02 * SR); seg[-nf:] *= np.linspace(1, 0, nf)[:, None]
    return seg, c[off + nkeys - 1] - c[off]

def main(out, stems=None):
    rng = np.random.default_rng(21)
    music = load_src()
    sfx = np.zeros_like(music)
    db = lambda d: 10 ** (d / 20)
    hall = reverb_ir(rng, 3.2, 0.9, lp=4500, pre=0.03)
    room = reverb_ir(rng, 0.8, 0.18, lp=7000)

    # --- cold open
    place_st(sfx, verb(big_hit(rng), hall, 0.45), b(0), db(-8))
    place(sfx, drone(rng, b(3) - b(0), 34, 30), b(0), db(-20))
    place(sfx, whoosh2(rng, 1.1, 0.55) * 0.8, b(0) + 0.05, db(-30), pan=0.2)
    # freeze: shutter + a thin ring that hangs over the frozen frame
    place_st(sfx, verb(shutter(rng), room, 0.3), b(3) - 0.01, db(-16))
    place(sfx, ring(0.9), b(3), db(-40))
    place(sfx, impact(rng, 1.2, 60, 30), b(3), db(-22))
    # --- rewind
    rw = rewind(music, rng, b(4), b(6))
    place_st(sfx, rw, b(4), db(-9))
    place(sfx, reverse_swell(rng, 0.5), b(6) - 0.5, db(-24))
    # --- arrival
    place(sfx, air_bed(rng, b(14) - b(6)), b(6), db(-34))
    place(sfx, whoosh(rng, 0.4), b(8) - 0.2, db(-34), pan=-0.3)
    place(sfx, whoosh(rng, 0.4), b(9) - 0.2, db(-34), pan=0.3)
    place(sfx, whoosh(rng, 0.4), b(11) - 0.2, db(-35), pan=-0.1)
    # --- walk-out hit and tension
    hb_times = [b(n) for n in range(16, 32, 2)] + [b(31), b(31) + BEAT / 2, b(32), b(32) + BEAT / 2]
    for i, ht in enumerate(hb_times):
        place(sfx, heartbeat(rng), ht, db(-21 + 0.8 * i))
    place(sfx, drone(rng, b(32) - b(15), 36, 44), b(15), db(-26))
    place_st(sfx, verb(whoosh2(rng, 0.5, 0.6), room, 0.25), b(19) - 0.3, db(-30), pan=-0.2)
    place(sfx, riser(rng, b(32) - b(28)), b(28), db(-27))
    # black beat: inhale into the drop
    place(sfx, reverse_swell(rng, BEAT), DROP - BEAT, db(-13))
    # --- drop
    place_st(sfx, verb(big_hit(rng), hall, 0.35), DROP, db(-8))
    place(sfx, impact(rng), DROP, db(-14))
    for t_hit, g in ((b(36), -26), (b(43), -18), (b(48), -21), (b(53), -21)):
        place_st(sfx, verb(impact(rng, 0.8, 90, 45), room, 0.3), t_hit, db(g))
    place(sfx, whoosh2(rng, 0.9, 0.4), b(41) - 0.1, db(-26))   # slow-motion legs
    place(sfx, heartbeat(rng), b(42), db(-20))
    # --- victory
    place(sfx, riser(rng, VIC_RAISE_OUT - 22.357), 22.357, db(-25))
    place(sfx, reverse_swell(rng, 0.7), VIC_RAISE_OUT - 0.7, db(-15))
    place_st(sfx, verb(big_hit(rng), hall, 0.35), VIC_RAISE_OUT, db(-10))
    for i in range(13):
        place_st(sfx, verb(stamp(rng), room, 0.25), VIC_RAISE_OUT + 0.02 + i * BEAT / 4,
                 db(-33 + 0.3 * i), pan=-0.5 + 0.08 * i)
    # --- typed captions in the bottom bar: the client's keyboard clip, one
    # character landing on each of its clicks
    tsfx = S.load_title_sfx()
    sfx_fx = sfx.copy()
    for text, t0, off in TYPED:
        seg, _ = typing_segment(tsfx, text, off)
        seg = S.peak_limit(seg * db(10), db(-9))
        place_st(sfx, seg, t0 - PRE, 1.0)

    # end card is SFX-free: tails of the victory hit stop on the cut to black
    te = np.arange(len(sfx)) / SR
    sfx *= np.clip(1 - (te - END_T) / 0.06, 0, 1)[:, None]
    # duck SFX only where they would exceed the original's own peak
    ceiling = np.maximum(np.abs(music).max(axis=1), 0.97)
    mix = music + sfx
    over = np.abs(mix).max(axis=1)
    g = np.ones(len(mix)); m = over > ceiling
    sabs = np.abs(sfx).max(axis=1) + 1e-9
    g[m] = np.clip(1 - (over[m] - ceiling[m]) / sabs[m], 0, 1)
    from numpy.lib.stride_tricks import sliding_window_view
    w = int(0.005 * SR)
    g = sliding_window_view(np.pad(g, (w, w), constant_values=1), 2 * w + 1).min(axis=1)
    k = np.ones(int(0.02 * SR)) / int(0.02 * SR)
    g = np.minimum(g, np.convolve(g, k, 'same'))
    mix = music + sfx * g[:, None]
    n = len(mix); t = np.arange(n) / SR
    tail = np.clip(1 - (t - (DUR - 0.25)) / 0.25, 0, 1)[:, None]
    mix *= tail
    if stems:
        # editable stems for the Premiere package; they sum to the mix
        fx = sfx_fx * np.clip(1 - (te - END_T) / 0.06, 0, 1)[:, None]
        typ = sfx - fx
        os.makedirs(stems, exist_ok=True)
        for name, x in (('A1_music.wav', music * tail), ('A2_sfx.wav', fx * g[:, None] * tail),
                        ('A3_typing.wav', typ * g[:, None] * tail)):
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2',
                            '-i', '-', '-c:a', 'pcm_f32le', os.path.join(stems, name)],
                           input=x.astype('<f4').tobytes(), check=True)
    print('mix peak', np.abs(mix).max())
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2',
                    '-i', '-', '-c:a', 'pcm_f32le', out],
                   input=mix.astype('<f4').tobytes(), check=True)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
