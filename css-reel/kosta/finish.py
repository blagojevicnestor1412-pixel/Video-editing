"""Join the rendered parts with the mix, encode the 720x1280 delivery file and check it: python3 finish.py PARTS_DIR MIX.wav OUT.mp4"""
import glob, re, subprocess, sys
from tl import CAPS, FPS, N, WINDOWS
parts, mix, out = sys.argv[1:4]; P = sorted(glob.glob(parts + "/p_*.mkv")); L = {}
for f in sorted(glob.glob(parts + "/p_*.log")):
    for m in re.finditer(r"^F (\d+) (\d+) (\d+)$", open(f).read(), re.M): L[int(m[1])] = (int(m[2]), int(m[3]))
assert sorted(L) == list(range(N)), "missing frames"
both = [f for f, (g, c) in L.items() if g and c]; ins = [f for f in L if any(a <= f / FPS < z for a, z in WINDOWS)]; leak = [f for f in ins if L[f][1]]
print("frames", len(L), "| graphics and captions together:", both, "| captions inside graphic windows:", leak)
run = lambda key: [(a, b) for a, b in __import__("functools").reduce(lambda r, f: r[:-1] + [(r[-1][0], f)] if r and f == r[-1][1] + 1 else r + [(f, f)], [f for f in range(N) if L[f][key]], [])]
print("graphics on:", [(round(a / FPS, 2), round(b / FPS, 2)) for a, b in run(0)]); print("captions on:", [(round(a / FPS, 2), round(b / FPS, 2)) for a, b in run(1)])
assert not both and not leak
open(parts + "/list.txt", "w").write("".join(f"file '{p}'\n" for p in P))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", parts + "/list.txt", "-i", mix, "-map", "0:v", "-map", "1:a", "-vf", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709:flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p",
                "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-profile:v", "high", "-g", "50", "-bf", "2", "-r", str(FPS), "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-t", f"{N / FPS:.3f}", "-movflags", "+faststart", "-metadata", "title=CSS Grand Prix - Kosta", out], check=True)
