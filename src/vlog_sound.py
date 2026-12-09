"""Sound for the vlog intro v2 ("TRACES").

The music is the original soundtrack on its own timeline; the story is told
by how we hear it:
  - until the first big hit (5.49 s) it plays as if in his headphones:
    narrow band, mono, a little saturated, with the real world around it
    (street, the drive, the empty hall, his feet)
  - on the hit, light floods in and the music opens to full width
  - under the strobe/portal the music is sucked out (high-pass + duck) and
    an inhale takes its place; the drop slams back in at full
  - in the fight every impact sound sits on the frame where bodies hit
    (source motion peaks mapped through each clip's speed ramp); the
    multi-exposure scramble gets an echoing whoosh, one tap per trace
  - whips get whooshes panned with the motion; nothing sounds on the title
    text itself
Writes a 48 kHz float WAV.

Usage: python3 vlog_sound.py OUT.wav
"""
import os, sys, subprocess
import numpy as np
from scipy.signal import butter, sosfilt, sosfiltfilt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sound as S
from sound import (SR, load_src, bandnoise, sweep_noise, impact, riser, whoosh, place, place_st,
                   reverb_ir, verb, whoosh2, reverse_swell, big_hit)
from cinematic_sound import drone
import vlog_intro as V
from vlog_intro import B, HIT, DROP, END_T, DUR, CL, FPS


def db(d):
    return 10 ** (d / 20)


def t_of(clip, src_sec):
    """output time at which a clip shows source time src_sec."""
    c = CL[clip]
    lo, hi = c.o0, c.o1
    for _ in range(50):
        m = (lo + hi) / 2
        if float(c.fn(m)) < src_sec:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def env_curve(n, pts):
    """piecewise-linear gain over time: pts [(t, g)]."""
    t = np.arange(n) / SR
    ts, gs = zip(*pts)
    return np.interp(t, ts, gs)


# ------------------------------------------------------------ voices
def breath(rng, dur, inhale=True):
    n = int(dur * SR); t = np.arange(n) / SR; u = t / dur
    y = bandnoise(n, 350, 2600, rng) * 0.8 + bandnoise(n, 900, 1500, rng) * 0.5 + bandnoise(n, 2200, 5200, rng) * 0.25
    if inhale:
        env = np.sin(np.pi / 2 * np.clip(u / 0.85, 0, 1)) ** 1.5 * np.clip((1 - u) / 0.12, 0, 1)
    else:
        env = np.clip(u / 0.08, 0, 1) * (1 - u) ** 1.6
    return y * env / (np.abs(y * env).max() + 1e-9)


def footstep(rng, weight=1.0):
    n = int(0.35 * SR); t = np.arange(n) / SR
    ph = 2 * np.pi * np.cumsum(55 + 70 * np.exp(-t / 0.015)) / SR
    y = np.sin(ph) * np.exp(-t / 0.05) * weight
    y += bandnoise(n, 150, 1800, rng) * np.exp(-t / 0.025) * 0.5
    y += bandnoise(n, 2000, 7000, rng) * np.exp(-((t - 0.03) / 0.04) ** 2) * 0.12      # scuff
    return y / np.abs(y).max()


def body_hit(rng, heavy=1.0):
    """bodies on the mat: thump + slap of skin/cloth."""
    n = int(0.9 * SR); t = np.arange(n) / SR
    ph = 2 * np.pi * np.cumsum(48 + 90 * np.exp(-t / 0.025)) / SR
    y = np.sin(ph) * np.exp(-t / (0.10 + 0.08 * heavy))
    y += bandnoise(n, 900, 6000, rng) * np.exp(-t / 0.010) * 0.7       # slap
    y += bandnoise(n, 100, 900, rng) * np.exp(-t / 0.05) * 0.5
    return y / np.abs(y).max()


def clap(rng):
    n = int(0.25 * SR); t = np.arange(n) / SR
    y = bandnoise(n, 700, 5000, rng) * np.exp(-t / 0.012)
    y += bandnoise(n, 1500, 3000, rng) * np.exp(-t / 0.04) * 0.2
    return y / np.abs(y).max()


def zap(rng):
    """strobe light: a click and a short mains buzz."""
    n = int(0.12 * SR); t = np.arange(n) / SR
    y = bandnoise(n, 2000, 12000, rng) * np.exp(-t / 0.002)
    buzz = np.sign(np.sin(2 * np.pi * 100 * t)) * bandnoise(n, 800, 5000, rng) * np.exp(-t / 0.03) * 0.35
    return (y + buzz) / np.abs(y + buzz).max()


def murmur(rng, dur):
    """arena walla: many slowly swelling voices-band noises."""
    n = int(dur * SR); t = np.arange(n) / SR
    y = np.zeros(n)
    for i in range(24):
        f = rng.uniform(250, 1800)
        am = 0.5 + 0.5 * np.sin(2 * np.pi * rng.uniform(0.3, 2.2) * t + rng.uniform(0, 6.28))
        y += bandnoise(n, f * 0.8, f * 1.25, rng) * am ** 2
    y += bandnoise(n, 60, 250, rng) * 0.6
    return y / np.abs(y).max()


def rain(rng, dur):
    n = int(dur * SR); t = np.arange(n) / SR
    y = bandnoise(n, 1800, 9000, rng) * 0.5
    drops = (rng.random(n) < 30 / SR).astype(float)
    k = np.exp(-np.arange(int(0.004 * SR)) / (0.0008 * SR))
    y += np.convolve(drops, k, 'same') * bandnoise(n, 2500, 8000, rng) * 2
    y += bandnoise(n, 25, 140, rng) * 0.8          # distant traffic
    return y / np.abs(y).max()


# --------------------------------------------------------------- music
def music_bus(music):
    n = len(music); t = np.arange(n) / SR
    # headphones: mid + a little side, 280 Hz - 3.4 kHz, soft saturation
    mid = music.mean(axis=1)
    hp = sosfilt(butter(2, [280, 3400], 'bandpass', fs=SR, output='sos'), mid)
    hp = np.tanh(hp * 2.2) / 2.2 * 1.25
    bleed = sosfilt(butter(2, 110, 'low', fs=SR, output='sos'), mid) * 0.22    # kick felt through the room
    phones = np.stack([hp + bleed, hp + bleed], axis=1)
    g_ph = np.clip((HIT + 0.02 - t) / 0.05, 0, 1)
    g_full = 1 - g_ph
    # suck-out under the portal: rising high-pass and a duck, back on the drop
    hp_versions = [music]
    cuts = [180, 420, 900]
    for fc in cuts:
        hp_versions.append(sosfilt(butter(2, fc, 'high', fs=SR, output='sos'), music, axis=0))
    a, b_ = B(31.5), DROP - 0.03
    u = np.clip((t - a) / (b_ - a), 0, 1) * (t < DROP)
    pos = u * len(cuts)                       # 0..3 through the versions
    full = np.zeros_like(music)
    for i, v in enumerate(hp_versions):
        w = np.clip(1 - np.abs(pos - i), 0, 1)
        if i == 0:
            w = np.where(u <= 0, 1.0, w)
        full += v * w[:, None]
    duck = 1 - 0.72 * u ** 1.4
    full *= duck[:, None]
    return phones * g_ph[:, None] + full * g_full[:, None]


def main(out):
    rng = np.random.default_rng(7)
    music = load_src()
    n = len(music)
    sfx = np.zeros_like(music)
    hall = reverb_ir(rng, 3.4, 0.95, lp=4500, pre=0.03)
    room = reverb_ir(rng, 0.9, 0.2, lp=7000)
    arena = reverb_ir(rng, 2.2, 0.6, lp=5000, pre=0.02)

    # ---- memory -------------------------------------------------------
    # shirt: fabric under the hands
    for t0, d, g in ((0.12, 0.5, -30), (0.55, 0.45, -33), (0.95, 0.3, -36)):
        y = bandnoise(int(d * SR), 1500, 7000, rng) * np.sin(np.pi * np.linspace(0, 1, int(d * SR))) ** 2
        place(sfx, y, t0, db(g), pan=-0.2)
    # street: rain, tyres hiss, distant traffic
    st0, st1 = CL['street'].o0, CL['street'].o1
    r = rain(rng, st1 - st0 + 0.4)
    r *= np.minimum(1, np.arange(len(r)) / (0.35 * SR))
    r[-int(0.3 * SR):] *= np.linspace(1, 0, int(0.3 * SR))
    place(sfx, r, st0, db(-31))
    tyre = sweep_noise(int(1.3 * SR), 900, 2600, rng) * np.linspace(0, 1, int(1.3 * SR)) ** 2
    tyre[-int(0.25 * SR):] *= np.linspace(1, 0, int(0.25 * SR))
    place(sfx, tyre, st1 - 1.4, db(-33), pan=-0.3)
    # the drive: road rumble moving left
    dr0, dr1 = CL['drive'].o0, CL['drive'].o1
    road = bandnoise(int((dr1 - dr0) * SR), 40, 400, rng) * np.sin(np.pi * np.linspace(0, 1, int((dr1 - dr0) * SR))) ** 0.6
    place(sfx, road, dr0, db(-29))
    # empty hall: air + low hum
    fl0, fl1 = CL['floor'].o0, CL['poster'].o1
    place_st(sfx, verb(drone(rng, fl1 - fl0, 49, 52), hall, 0.4), fl0, db(-34))
    place(sfx, bandnoise(int((fl1 - fl0) * SR), 200, 3000, rng) * np.sin(np.pi * np.linspace(0, 1, int((fl1 - fl0) * SR))), fl0, db(-38))
    # poster -> face: drawn in, and a soft landing on his face
    zt = (CL['face'].o0 + CL['poster'].o1) / 2
    place(sfx, riser(rng, 0.7), zt - 0.7, db(-30))
    place_st(sfx, verb(impact(rng, 1.0, 70, 36), hall, 0.35), zt, db(-24))
    place(sfx, breath(rng, 0.55, inhale=False), CL['face'].o0 + 0.22, db(-30))
    # his feet: two steps where they land in the footage
    for f_src, w in ((230 / FPS, 1.0), (247 / FPS, 0.9)):
        place_st(sfx, verb(footstep(rng, w), room, 0.2), t_of('feet', f_src), db(-22))

    # ---- the hit: light, the sound opens -------------------------------
    place(sfx, reverse_swell(rng, 0.75), HIT - 0.75, db(-20))
    place_st(sfx, verb(big_hit(rng), hall, 0.4), HIT, db(-12))
    # arena walla from the hit to the drop, rising
    a0, a1 = HIT, DUR
    w = murmur(rng, a1 - a0)
    tt = np.arange(len(w)) / SR + a0
    gw = np.interp(tt, [a0, a0 + 0.6, DROP - 1.0, DROP - 0.2, DROP, END_T, DUR], [0, 0.55, 1.0, 0.3, 1.0, 0.8, 0.0])
    place_st(sfx, verb(w * gw, arena, 0.5)[:len(w)], a0, db(-31))

    # ---- whips ----------------------------------------------------------
    for c in V.CLIPS:
        if c.tin.get('type') == 'whip':
            prev = [p for p in V.CLIPS if p.o1 > c.o0 and p.o0 < c.o0 and p is not c][-1]
            tc = (c.o0 + prev.o1) / 2
            dx = c.tin['d'][0]
            d = prev.o1 - c.o0
            place(sfx, whoosh2(rng, d + 0.25, 0.55), tc - (d + 0.25) * 0.55, db(-27 if tc < HIT else -25), pan=0.6 * dx)
    # warm-up jumps land
    for f in (582, 600):
        place_st(sfx, verb(footstep(rng, 1.2), arena, 0.3), t_of('warmup', f / FPS), db(-24))
    # handshake: palms meet
    place_st(sfx, verb(clap(rng), arena, 0.35), t_of('handshake', 620 / FPS), db(-27))

    # ---- portal ---------------------------------------------------------
    for i in range(4):
        place(sfx, zap(rng), B(31) + i * B(1) / 4 - B(0) * 0 - 0.0, db(-24 + (i % 2) * -4), pan=0.1)
    place(sfx, breath(rng, DROP - B(32) + 0.05, inhale=True), B(32), db(-17))
    place(sfx, riser(rng, DROP - B(31.5)), B(31.5), db(-26))
    # the drop: through him into the fight
    place_st(sfx, verb(big_hit(rng), hall, 0.35), DROP, db(-9))
    place(sfx, whoosh2(rng, 0.5, 0.3), DROP - 0.12, db(-20))

    # ---- fight: impacts on the frames where bodies hit ------------------
    hits = [('takedown', 644, 1.0, -16), ('takedown', 675, 0.8, -20), ('takedown', 696, 0.7, -22),
            ('sweep', 873, 1.0, -16), ('pass', 990, 0.9, -18), ('slam', 1035, 1.2, -14),
            ('control', 935, 0.8, -19)]
    for clip, f, h, g in hits:
        t = t_of(clip, f / FPS)
        place_st(sfx, verb(body_hit(rng, h), arena, 0.3), t, db(g))
    # the traced scramble: one whoosh, echoed once per trace
    sc = CL['scramble']
    t_sw = t_of('scramble', 805 / FPS)
    ws = whoosh2(rng, 0.7, 0.5)
    for i in range(4):
        place(sfx, ws, t_sw - 0.35 + i * 0.11, db(-22 - 5 * i), pan=0.5 - 0.3 * i)
    # the choke: pressure building under the music
    ch0, ch1 = CL['choke'].o0, CL['choke'].o1
    place(sfx, drone(rng, ch1 - ch0, 41, 47), ch0, db(-27))
    place(sfx, breath(rng, 0.9, inhale=False), ch0 + 0.5, db(-29))

    # ---- victory ----------------------------------------------------------
    v0 = CL['victory'].o0
    place(sfx, reverse_swell(rng, 0.6), v0 + 0.2, db(-24))
    place(sfx, riser(rng, B(60) - (v0 + 0.6)), v0 + 0.6, db(-28))
    place_st(sfx, verb(big_hit(rng), hall, 0.45), B(60), db(-11))
    # (no sound on the title text itself)

    # ---- mix --------------------------------------------------------------
    te = np.arange(n) / SR
    mus = music_bus(music)
    sfx *= db(11)
    # the music makes a little room under big effects (max -4 dB)
    from scipy.ndimage import maximum_filter1d, uniform_filter1d
    e = np.sqrt(uniform_filter1d((sfx ** 2).mean(axis=1), int(0.03 * SR)))
    e = maximum_filter1d(e, int(0.04 * SR))
    e = uniform_filter1d(e, int(0.06 * SR))
    duck = np.maximum(db(-4), 1 / (1 + 1.6 * e))
    mix = mus * duck[:, None] + sfx
    # master limiter: instant attack (5 ms look-around), 80 ms release
    pk = np.abs(mix).max(axis=1)
    g = np.minimum(1, 0.97 / (pk + 1e-9))
    from numpy.lib.stride_tricks import sliding_window_view
    wl = int(0.005 * SR)
    g = sliding_window_view(np.pad(g, (wl, wl), constant_values=1), 2 * wl + 1).min(axis=1)
    rel = np.exp(-1 / (0.08 * SR))
    from scipy.signal import lfilter
    # release smoothing on the gain-reduction amount (peak-hold style)
    red = 1 - g
    sm = lfilter([1 - rel], [1, -rel], red)
    red = np.maximum(red, sm)
    mix *= (1 - red)[:, None]
    mix *= np.clip(1 - (te - (DUR - 0.35)) / 0.35, 0, 1)[:, None]
    print('mix peak', np.abs(mix).max())
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2',
                    '-i', '-', '-c:a', 'pcm_f32le', out],
                   input=mix.astype('<f4').tobytes(), check=True)


if __name__ == '__main__':
    main(sys.argv[1])
