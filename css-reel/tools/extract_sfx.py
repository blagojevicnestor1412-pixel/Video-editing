"""Isolate the camera-shutter hit that plays on the reference's film-burn transition.

How it was found (reference TikTok, 44.1 kHz AAC):
  * 5.75-6.85 s analysed in 5 ms windows; the hit is a mono, broadband transient that starts
    at 6.1725 s (soft pre-swell from ~6.155 s), sustains ~35 ms and decays to -42 dB by 6.24 s.
    Speech ("Because") starts at ~6.25 s; a music bed (bass) runs underneath.
  * Demucs htdemucs_ft (4 stems) puts the hit alone in the "drums" stem: the stem is at
    -60 dB before 6.155 s (no music drums), and speech/music stay in the other stems.

This script cuts the hit out of that stem:
  start 6.1525 s (20.0 ms = exactly one 50 fps frame before the transient), raised-cosine
  fade-in 2 ms, fade-out 6.232-6.252 s (before the speech leaks in), no EQ, no compression,
  no normalisation: the original attack and decay are kept.  Resampled to 48 kHz (soxr VHQ),
  24-bit stereo (identical channels; the source is mono).  Trailing digital silence pads the
  file to 0.12 s (6 frames at 50 fps) so Premiere never trims the decay at a frame boundary.

usage: python3 extract_sfx.py REFERENCE.mp4 OUT.wav WORKDIR
"""
import os
import subprocess
import sys

import numpy as np
import soundfile as sf

SEG_START = 3.0          # demucs is run on 3.0-9.0 s of the reference
CUT_START = 6.1525
TRANSIENT = 6.1725
FADE_OUT = (6.232, 6.252)
PAD_TO = 0.12            # seconds, whole frames at 50 fps


def main(ref, out, work):
    os.makedirs(work, exist_ok=True)
    seg = os.path.join(work, "seg.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(SEG_START), "-t", "6.0", "-i", ref,
                    "-vn", "-ar", "44100", seg], check=True)
    stem = os.path.join(work, "sep4", "htdemucs_ft", "seg", "drums.wav")
    if not os.path.exists(stem):
        subprocess.run([sys.executable, "-m", "demucs", "-n", "htdemucs_ft", "-o",
                        os.path.join(work, "sep4"), seg], check=True)
    x, sr = sf.read(stem)
    a = int(round((CUT_START - SEG_START) * sr))
    b = int(round((FADE_OUT[1] - SEG_START) * sr))
    y = x[a:b].mean(axis=1)
    n_in = int(0.002 * sr)
    y[:n_in] *= 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, n_in))
    f0 = int(round((FADE_OUT[0] - CUT_START) * sr))
    y[f0:] *= 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, len(y) - f0))
    tmp = os.path.join(work, "sfx_441.wav")
    sf.write(tmp, np.stack([y, y], 1), sr, subtype="FLOAT")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-af",
                    f"aresample=48000:resampler=soxr:precision=28,apad=whole_len={int(PAD_TO * 48000)}",
                    "-c:a", "pcm_s24le", out], check=True)
    print(f"wrote {out}: {len(y) / sr * 1000:.1f} ms, transient at +{(TRANSIENT - CUT_START) * 1000:.1f} ms")


if __name__ == "__main__":
    main(*sys.argv[1:4])
