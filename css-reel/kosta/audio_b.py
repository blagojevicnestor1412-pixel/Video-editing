"""Sound of sequence B: the same voice, with paper accents that follow the ticket instead of the accents of sequence A. No music.
usage: python3 audio_b.py SOURCE.mp4 OUTDIR   -> mix.wav (48 kHz)"""
import importlib.util, os, subprocess, sys
import numpy as np
import soundfile as sf
HERE = os.path.dirname(os.path.abspath(__file__)); sp = importlib.util.spec_from_file_location("ka", HERE + "/audio.py"); K = importlib.util.module_from_spec(sp); sp.loader.exec_module(K); A, SR, L = K.A, K.SR, K.L
import seq


def slide(d, pan=(-.35, .35)):
    """a sheet drawn across a table: soft air with a grainy, slowly changing friction"""
    n = int(d * SR); r = np.random.default_rng(7); u = np.linspace(0, 1, n); env = np.sin(np.pi * u ** .8) ** 1.6; g = np.interp(np.arange(n), np.arange(0, n + 700, 700), .55 + .45 * r.random(len(np.arange(0, n + 700, 700))))
    x = A.lp(A.bp(A.noise(n), 900, 5200), 6500) * env * g; p = (np.linspace(*pan, n) + 1) * np.pi / 4; return A.wet(np.stack([x * np.cos(p), x * np.sin(p)], 1), A.ROOM, .22)
def press(): t = A.T(.30); return A.wet(A.fade(A.sweep_sine(86 + 64 * np.exp(-t * 55), np.exp(-t * 18)) + A.bp(A.noise(len(t)), 900, 3600) * np.exp(-t * 110) * .30, .001, .04), A.ROOM, .30)
def click(): t = A.T(.06); return A.wet(A.fade(A.bp(A.noise(len(t)), 1200, 4200) * np.exp(-t * 120) + np.sin(2 * np.pi * 420 * t) * np.exp(-t * 90) * .5, .0008, .01), A.ROOM, .3)
def accents():
    s = A.Bus(); s.add(4.42, slide(.86), .26); s.add(5.20, press(), .18)       # the edge prints the ticket
    for a, n, _ in seq.WIPES["b"]: s.add(a / 50 - .02, slide(n / 50 + .12), .10)
    s.add(16.66, press(), .34)                                                 # 77 KG is pressed onto the stub
    for t in (22.02, 22.45, 23.10): s.add(t, click(), .10)                     # each category stops in the window
    s.add(24.54, slide(.70), .24); s.add(25.12, press(), .30); return s.x[:L]


if __name__ == "__main__":
    src, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True); wr = lambda x, p: sf.write(f"{out}/{p}.wav", x, SR, subtype="FLOAT")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vn", "-ar", str(SR), "-ac", "2", "-c:a", "pcm_f32le", out + "/_v.wav"], check=True); v = sf.read(out + "/_v.wav")[0]; v = np.vstack([v, np.zeros((max(0, L - len(v)), 2))])[:L]
    fx = accents() * .55; wr(v + fx, "_x"); g = 10 ** ((-14.0 - A.lufs(out + "/_x.wav")[0]) / 20)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out + "/_x.wav", "-af", f"volume={g:.5f},aresample=192000,alimiter=limit=0.84:attack=2:release=60:level=0,aresample={SR}", "-c:a", "pcm_s24le", out + "/mix.wav"], check=True); wr(fx * g, "sfx"); wr(v * g, "voice")
    db = lambda x: 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9); print("mix LUFS / dBTP", A.lufs(out + "/mix.wav"), "gain %.2f dB" % (20 * np.log10(g)))
    for n, a in (("edge", 4.9), ("wipe", 13.6), ("77", 16.72), ("youth", 22.04), ("open", 24.9), ("press", 25.16)): i = slice(int((a - .06) * SR), int((a + .06) * SR)); print(n, "accent %.1f dB, voice %.1f dB" % (db(fx[i] * g), db(v[i] * g)))
    [os.remove(f"{out}/{f}.wav") for f in ("_v", "_x")]
