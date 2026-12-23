"""Kosta reel sound: his original voice and three discreet accents. The delivered version has no music;
--music adds the quiet rhythmic instrumental.

The pulse is set so that beats fall on the date (5.17 s), the stop on 77 (17.28 s) and the Slodes pin (25.1 s).
usage: python3 audio.py SOURCE.mp4 OUTDIR [--music]   -> voice.wav sfx.wav (music.wav) mix.wav (48 kHz)
"""
import importlib.util, os, subprocess, sys
import numpy as np
import soundfile as sf
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); from tl import E, FPS, N
sys.path.insert(0, HERE + "/../edit"); sp_ = importlib.util.spec_from_file_location("inst", HERE + "/../edit/audio.py"); A = importlib.util.module_from_spec(sp_); sp_.loader.exec_module(A)
SR = 48000; L = A.L = int(N / FPS * SR); Q, T0 = .6025, .35
b = lambda k: T0 + k * Q
D1, B1, A1 = 36.708, 29.135, 27.5                                             # D minor, low and calm
def n(s, f=D1): return f * 2 ** (s / 12)
def softkick(): t = A.T(.36); return A.fade(np.tanh(A.sweep_sine(46 + 74 * np.exp(-t * 34), np.exp(-t * 10.5)) * 1.7) + A.lp(A.noise(len(t)), 900) * np.exp(-t * 130) * .18, .001, .04)
def rim(): t = A.T(.09); return A.wet(A.fade(A.bp(A.noise(len(t)), 1100, 4200) * np.exp(-t * 85) * .7 + np.sin(2 * np.pi * 480 * t) * np.exp(-t * 70) * .5), A.ROOM, .35)
def shaker(): t = A.T(.07); return A.fade(A.bp(A.noise(len(t)), 5200, 12000) * np.minimum(t / .016, 1) * np.exp(-t * 55), .002, .01)
def bass(f, d): t = A.T(d); y = np.sin(2 * np.pi * f * t) + .30 * np.sin(4 * np.pi * f * t) + .10 * np.sin(6 * np.pi * f * t); return A.fade(np.tanh(y * 1.1) * np.minimum(t / .012, 1) * np.exp(-t * 1.6 / d), .003, .06)


def music():
    dr, bs, tn = A.Bus(), A.Bus(), A.Bus(); K, R, H = softkick(), rim(), shaker(); end = 41
    chord = {0: (0, (0, 7, 15)), 1: (-4, (8, 15, 20)), 2: (3, (3, 10, 19)), 3: (-2, (10, 14, 17))}                # Dm  Bb  F  C, one per bar
    calm = lambda k: k < 4 or 29 <= k < 34                                                                      # his opening line and "ako se nikad nisi takmicio" stay almost bare
    for k in range(0, 44):
        bar = (k - 8) // 4; r, ch = chord[bar % 4]; c = calm(k)
        if (k - 8) % 4 == 0: tn.add(b(k), A.pad([n(24 + x) for x in ch], 4 * Q + .25), .20 if c else .26)
        if k == 0: tn.add(b(-1) + .30, A.pad([n(24 + x) for x in chord[2][1]], 4 * Q), .14)
        if not c and k < end:
            if (k - 8) % 4 in (0, 2): dr.add(b(k), K, .60)
            if (k - 8) % 4 == 1: dr.add(b(k + .5), K, .34)
            if (k - 8) % 4 in (1, 3): dr.add(b(k), R, .20, .12)
            bs.add(b(k), bass(n(r + 12), .52), .34 if (k - 8) % 4 in (0, 2) else .20)
        for h in range(2):
            if not c and k < end: dr.add(b(k + h / 2), H, .10 if h else .055, .3)
        for h, g in ((0, 1), (.5, .62), (.75, .45)):
            if k < end + .1 and (not c or h != .75): j = int((k + h) * 4) % 7; tn.add(b(k + h), A.pluck(n(24 + ch[j % 3] + (12 if j == 5 else 0)), .55, .16), .13 * g * (.8 if c else 1), .35 if h else -.3)
    tn.add(b(41), A.wet(A.pluck(n(24), 1.2, .3), A.HALL, .5), .20); dr.add(b(41), K, .62); bs.add(b(41), bass(n(12), 1.1), .36)
    m = A.hp(dr.x + bs.x + tn.x, 34); m = A.lp(m, 9000, 1)[:L]; t = np.arange(L) / SR
    return m * (np.interp(t, [0, .5], [0, 1]) * np.interp(t, [25.95, 26.26], [1, 0]))[:, None]


def sfx():
    s = A.Bus()
    air = A.whoosh(.46, 380, 2600, .62, (-.15, .15)); s.add(E["date"] - .10, A.lp(air, 5200), .20); s.add(E["date"] + .20, softkick(), .30)        # the line lifts and the date is there
    t = A.T(.30); stop = A.sweep_sine(92 + 70 * np.exp(-t * 60), np.exp(-t * 17)) + A.bp(A.noise(len(t)), 1500, 5200) * np.exp(-t * 150) * .28; s.add(E["stop"], A.wet(A.fade(stop, .001, .04), A.ROOM, .30), .34)                             # 77 clicks into place
    s.add(E["slodes"] + .06, A.wet(A.fade(stop, .001, .04), A.ROOM, .30), .32); s.add(E["slodes"] + .06, A.bell(587.33, .8, 7), .055)                 # the pin lands
    return s.x[:L]


if __name__ == "__main__":
    src, out = sys.argv[1:3]; with_music = "--music" in sys.argv; os.makedirs(out, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vn", "-ar", str(SR), "-ac", "2", "-c:a", "pcm_f32le", out + "/_v.wav"], check=True); v = sf.read(out + "/_v.wav")[0]; v = np.vstack([v, np.zeros((max(0, L - len(v)), 2))])[:L]
    mu, fx = music(), sfx(); wr = lambda x, p: sf.write(f"{out}/{p}.wav", x, SR, subtype="FLOAT")
    wr(mu, "_m"); mu *= 10 ** ((-25.5 - A.lufs(out + "/_m.wav")[0]) / 20)                                       # 11 LU below the voice before ducking
    env = np.clip(A.follower(v, .010, .28) / .20, 0, 1); mid = A.sosfiltfilt(A.butter(2, [700 / 24000, 4500 / 24000], "bandpass", output="sos"), mu, axis=0)
    mu = (mu - mid * (.5 * env)[:, None]) * 10 ** (-5.0 * env / 20)[:, None]; fx *= .55
    mu = mu if with_music else mu * 0; mix = v + mu + fx; wr(mix, "_x"); g = 10 ** ((-14.0 - A.lufs(out + "/_x.wav")[0]) / 20)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out + "/_x.wav", "-af", f"volume={g:.5f},aresample=192000,alimiter=limit=0.84:attack=2:release=60:level=0,aresample={SR}", "-c:a", "pcm_s24le", out + "/mix.wav"], check=True)
    stems = [("voice", v), ("sfx", fx)] + ([("music", mu)] if with_music else [])
    for k, x in stems: wr(x * g, k)
    a = env > .5; print("mix LUFS / dBTP", A.lufs(out + "/mix.wav"), "gain %.2f dB" % (20 * np.log10(g)), {k: A.lufs(f"{out}/{k}.wav") for k, _ in stems})
    print("voice over everything else while he speaks: %.1f dB" % (10 * np.log10((v[a] ** 2).mean() / ((mu + fx)[a] ** 2).mean())), "| beats on date/77/Slodes:", [round(b(k), 3) for k in (8, 28, 41)])
    [os.remove(f"{out}/{f}.wav") for f in ("_v", "_m", "_x")]
