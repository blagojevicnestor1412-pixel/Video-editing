"""Sound of "A Axope": his voice and the accents of version A at the same level. The accent of the old pin landing is gone; a deep BOOM lands with HALA SLODES.
usage: python3 audio_axope.py SOURCE.mp4 OUTDIR   -> mix.wav (48 kHz)"""
import os, subprocess, sys
import numpy as np
import soundfile as sf
import audio as K
from tl import E
A, SR, L = K.A, K.SR, K.L; HIT = 24.775


def boom():
    """a low drop with a rumble under it; harmonics up to 250 Hz so a phone speaker still gives it, almost nothing where speech is understood"""
    t = A.T(1.15); y = A.drive(A.sweep_sine(43 + 96 * np.exp(-t * 20), np.exp(-t * 4.6)), 2.4); y = A.lp(y, 260) + .42 * A.lp(A.drive(A.sweep_sine(104 + 90 * np.exp(-t * 26), np.exp(-t * 10)), 1.8), 340); r = A.lp(np.random.default_rng(4).normal(size=len(t)), 105); r *= np.exp(-t * 7) / (np.abs(r).max() + 1e-9)
    k = A.bp(A.noise(len(t)), 500, 1800) * np.exp(-t * 120) * .22; return A.wet(A.fade(y + .55 * r + k, .001, .25), A.HALL, .16)


if __name__ == "__main__":
    src, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True); wr = lambda x, p: sf.write(f"{out}/{p}.wav", x, SR, subtype="FLOAT")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vn", "-ar", str(SR), "-ac", "2", "-c:a", "pcm_f32le", out + "/_v.wav"], check=True); v = sf.read(out + "/_v.wav")[0]; v = np.vstack([v, np.zeros((max(0, L - len(v)), 2))])[:L]
    K.music()                                                                    # not used; keeps the noise of the accents the same as in version A
    fx = K.sfx() * .55; wr(v + fx, "_x"); g = 10 ** ((-14.0 - A.lufs(out + "/_x.wav")[0]) / 20)      # the gain of version A
    i = int((E["slodes"] - .02) * SR); old = fx[i:].copy(); fx[i:] = 0; s = A.Bus(); s.add(HIT, boom(), .50); b = s.x[:L]; mix = v + fx + b / g; wr(mix, "_x")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out + "/_x.wav", "-af", f"volume={g:.5f},aresample=192000,alimiter=limit=0.84:attack=2:release=60:level=0,aresample={SR}", "-c:a", "pcm_s24le", out + "/mix.wav"], check=True)
    m = sf.read(out + "/mix.wav")[0][:L]; sp = lambda x, a, z: 10 * np.log10((A.bp(x, 300, 4000)[int(a * SR):int(z * SR)] ** 2).mean() + 1e-12); lo = lambda x, a, z: 10 * np.log10((A.lp(x, 200)[int(a * SR):int(z * SR)] ** 2).mean() + 1e-12)
    print("LUFS / dBTP", A.lufs(out + "/mix.wav"), "gain %.2f dB" % (20 * np.log10(g)), "| boom 120-300 Hz, first 0.25 s: %.1f dB" % (10 * np.log10((A.bp(b, 120, 300)[int(HIT * SR):int((HIT + .25) * SR)] ** 2).mean())))
    for a, z, n in ((24.77, 25.02, "Ha-la"), (25.07, 25.54, "Slodes")): print(n, "speech band: voice alone %.1f, in the mix %.1f, boom alone %.1f dB | below 200 Hz: voice %.1f, mix %.1f dB" % (sp(v * g, a, z), sp(m, a, z), sp(b, a, z), lo(v * g, a, z), lo(m, a, z)))
    if len(sys.argv) > 3: o = sf.read(sys.argv[3])[0][:L]; d = m[:len(o)] - o[:len(m)]; e = int(24.7 * SR); print("largest difference from version A before the hit: %.4f" % np.abs(d[:e]).max())
    [os.remove(f"{out}/{f}.wav") for f in ("_v", "_x")]
