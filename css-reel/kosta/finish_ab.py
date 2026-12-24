"""Check a rendered cut and join it with its sound, without another picture encode.
usage: python3 finish_ab.py a|b PARTS_DIR SOUND(.wav, or .mp4 to copy its track) OUT.mp4"""
import glob, re, subprocess, sys
from tl import FPS, N
import seq
k, parts, snd, out = sys.argv[1:5]; F = {}
for p in glob.glob(parts + "/p_*.log"):
    for a, b, c in re.findall(r"^F (\d+) (\d+) (\d+)$", open(p).read(), re.M): F[int(a)] = (int(b), int(c))
assert sorted(F) == list(range(N)), f"{len(F)} frames"
both = [f for f in F if F[f][0] and F[f][1]]; inside = [f for f in F if F[f][1] and any(a <= f / FPS <= z for a, z in seq.WIN[k])]; assert not both and not inside, (both[:9], inside[:9])
def runs(i): S = [f for f in range(N) if F[f][i]]; st = [f for f in S if f - 1 not in S]; return [(a / FPS, next(z for z in S if z >= a and z + 1 not in S) / FPS) for a in st]
print(k.upper(), "frames", len(F), "| captions with graphics:", len(both), "| graphics", runs(0), "\n  captions", runs(1))
L = sorted(glob.glob(parts + "/p_*.mp4")); open(parts + "/list.txt", "w").write("".join(f"file '{p}'\n" for p in L)); cp = snd.endswith(".mp4")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", parts + "/list.txt", "-i", snd, "-map", "0:v", "-map", "1:a", "-c:v", "copy", *(["-c:a", "copy"] if cp else ["-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-t", f"{N / FPS:.3f}"]), "-movflags", "+faststart", "-metadata", "title=CSS Grand Prix - Kosta " + {"a": "A (3D)", "b": "B (Ulaznica)"}[k], out], check=True)
