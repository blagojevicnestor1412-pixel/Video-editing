"""Sound of the new clip: its own track (voice, quiet music, closing noise) as it is, with the accents and the BOOM of audio_axope.py.
Its track starts with 2112 samples of encoder silence that players do not skip; they are cut, so the voice is on the lips and on the word times again.
usage: python3 audio_new.py CLIP.mp4 OUTDIR   -> mix.wav (48 kHz, 26.88 s)"""
import os, subprocess, sys
import numpy as np
import soundfile as sf
import audio as K
from audio_axope import A, HIT, SR, boom
from tl import E
L = int(26.88 * SR); LATE = 2112

if __name__ == "__main__":
    src, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True); wr = lambda x, p: sf.write(f"{out}/{p}.wav", x, SR, subtype="FLOAT"); fit = lambda x: np.vstack([x, np.zeros((max(0, L - len(x)), 2))])[:L]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vn", "-ar", str(SR), "-ac", "2", "-c:a", "pcm_f32le", out + "/_v.wav"], check=True); v = sf.read(out + "/_v.wav")[0]; assert np.abs(v[:1000]).max() < .02; v = fit(v[LATE:]); n = int(.03 * SR); v[-LATE - n:-LATE] *= np.linspace(1, 0, n)[:, None]; v[-LATE:] = 0
    K.music(); fx = fit(K.sfx() * .55); fx[int((E["slodes"] - .02) * SR):] = 0; wr(v + fx, "_x"); g = 10 ** ((-14.0 - A.lufs(out + "/_x.wav")[0]) / 20); s = A.Bus(); s.add(HIT, boom(), .50); b = fit(s.x); wr(v + fx + b / g, "_x")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", out + "/_x.wav", "-af", f"volume={g:.5f},aresample=192000,alimiter=limit=0.84:attack=2:release=60:level=0,aresample={SR}", "-c:a", "pcm_s24le", out + "/mix.wav"], check=True)
    m = fit(sf.read(out + "/mix.wav")[0]); db = lambda x, a, z: 10 * np.log10((A.bp(x, 300, 4000)[int(a * SR):int(z * SR)] ** 2).mean() + 1e-12)
    print("LUFS / dBTP", A.lufs(out + "/mix.wav"), "gain %.2f dB" % (20 * np.log10(g)), "seconds %.3f" % (len(m) / SR))
    for a, z, w in ((24.77, 25.02, "Ha-la"), (25.07, 25.54, "Slodes"), (25.62, 26.08, "Vidimo se")): print(w, "speech band: clip alone %.1f, in the mix %.1f, boom alone %.1f dB" % (db(v * g, a, z), db(m, a, z), db(b, a, z)))
    [os.remove(f"{out}/{f}.wav") for f in ("_v", "_x")]
