"""Check the rendered parts of "A Axope" and join them with the sound, without another picture encode.
usage: python3 finish_axope.py PARTS_DIR SOUND(.wav, or .mp4 to copy its track) OUT.mp4 [FRAMES, 1344 for the new clip]"""
import glob, re, subprocess, sys
from tl import FPS, N
from axope import E
from axope_seq import WIN
parts, snd, out = sys.argv[1:4]; F = {}; N = int(sys.argv[4]) if len(sys.argv) > 4 else N
for p in glob.glob(parts + "/*.log"):
    for a, b, c in re.findall(r"^F (\d+) (\d+) (\d+)$", open(p).read(), re.M): F[int(a)] = (int(b), int(c))
assert sorted(F) == list(range(N)), f"{len(F)} frames"
bye = lambda f: f / FPS >= E["bye"] - .01                                    # "Vidimo se" is read while HALA SLODES stands behind him
both = [f for f in F if F[f][0] and F[f][1] and not bye(f)]; inside = [f for f in F if F[f][1] and any(a <= f / FPS < z for a, z in WIN)]; assert not both and not inside, (both[:9], inside[:9])
def runs(i): S = {f for f in range(N) if F[f][i]}; st = [f for f in sorted(S) if f - 1 not in S]; return [(a / FPS, next(z for z in range(a, N) if z + 1 not in S) / FPS) for a in st]
G = runs(0); assert not any(a < 16.2 and z > E["end1"] + .01 for a, z in G), "a sign between the first title and DO 77 KG"
print("frames", len(F), "| captions over a sign before the farewell:", len(both), "| signs", G, "\n  captions", runs(1))
L = sorted(glob.glob(parts + "/[0-9]*.mp4")); open(parts + "/list.txt", "w").write("".join(f"file '{p}'\n" for p in L)); cp = snd.endswith(".mp4")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", parts + "/list.txt", "-i", snd, "-map", "0:v", "-map", "1:a", "-c:v", "copy", *(["-c:a", "copy"] if cp else ["-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-t", f"{N / FPS:.3f}"]), "-movflags", "+faststart", "-metadata", "title=CSS Grand Prix - Kosta A (Axope)", out], check=True)
