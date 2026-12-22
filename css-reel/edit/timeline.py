"""Single source of truth for the edit: cuts, beat grid, caption remap and event times (seconds, output)."""
import json, os

FPS, N = 50, 1171                       # 23.42 s = 16 bars, so the music and the picture loop together
Q = N / FPS / 64                        # one beat; 163.96 BPM (feels half-time, 82)
HERE = os.path.dirname(os.path.abspath(__file__))


def b(k):
    return k * Q


# speech: (source in, source out, output in) - pauses trimmed so the key words land on beats
SPEECH = [(0.28, 9.45, 0.00), (9.75, 16.86, 9.17), (17.24, 18.80, 16.28), (18.92, 23.38, 17.84), (23.82, 24.78, 22.30)]

# talking-head picture: (first output frame, last+1, source offset)
AROLL = [(0, 181, 14), (373, 459, 14), (459, 814, 29), (814, 892, 48), (892, 1098, 54), (1098, 1171, 76)]


def s2o(t):
    """source time -> output time (for words)"""
    for a, z, o in SPEECH:
        if a - 0.02 <= t <= z + 0.02:
            return t - a + o
    raise ValueError(t)


E = dict(
    sign=1.28, five=[b(4), b(4) + .10, b(4) + .19, b(4) + .29], flip=b(7), broll=3.62, freeze=b(11), release=b(13),
    floor1=[5.20, 5.52, 5.74], floor2=b(18.5), aroll=7.46, ruler_in=7.56, ruler_run=7.90, kilo=b(24), ruler_out=9.02,
    zoom_in=9.29, grand=b(27), prix=b(28), insert=b(31), cut2=b(32), rr_in=12.16, rr=b(34), edges=13.88, all=14.50, rr_out=b(41),
    ticket=b(45), stamp=b(47), search=17.96, type=(18.08, 18.60), click=b(51.5), check=b(52), search_out=19.30,
    date=b(54), pin=b(57), hall=b(58), bam=b(60), card=22.36, brutal=b(62), loop=23.24, end=N / FPS)


def captions(src, dst):
    d = json.load(open(src))
    v = dict(d["video"], duration_frames=N)
    out = []
    for c in d["chunks"]:
        n = {"words": [[w, round(s2o(t), 3)] for w, t in c["words"]], "spoken_end": round(s2o(c["spoken_end"]), 3)}
        out.append(n)
    for i, n in enumerate(out):                       # hold through short gaps, clear in pauses (same rule as before)
        nxt = out[i + 1]["words"][0][1] if i + 1 < len(out) else N / FPS
        if nxt - n["spoken_end"] > 0.45 or i + 1 == len(out):
            n["end"] = round(min(n["spoken_end"] + 0.30, nxt - 0.10), 3)
    out[-1]["end"] = 23.30
    json.dump({"_comment": "titl captions retimed to the edit", "video": v, "chunks": out}, open(dst, "w"), ensure_ascii=False, indent=1)


# V2 rule: graphics on = captions off. Windows run from the first to the last visible graphics frame; the breaks
# between neighbouring graphics (all under half a second) belong to the window, so no caption flickers in between.
MG_WINDOWS = [(E["sign"], 14.98), (16.28, N / FPS)]


def captions_v2(src, dst):
    """same captions, same timing; whatever is spoken under a graphic is dropped"""
    d = json.load(open(src)); out = []
    for c in d["chunks"]:
        a = c["words"][0][1]
        if any(x <= a < z for x, z in MG_WINDOWS): continue
        nxt = min([x for x, _ in MG_WINDOWS if x > a] + [1e9]); follow = [k for k in d["chunks"] if k["words"][0][1] > a][:1]
        if follow and follow[0]["words"][0][1] >= nxt - 1e-6: c = dict(c, end=nxt)          # last caption leaves (with its own exit) on the frame before the graphic
        out.append(c)
    json.dump(dict(d, _comment="V2: captions only where no motion graphic is on screen", chunks=out), open(dst, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    captions(HERE + "/../data/titl/captions.json", HERE + "/captions_edit.json")
    captions_v2(HERE + "/captions_edit.json", HERE + "/captions_v2.json")
    for k, v in E.items():
        print(k, v if not isinstance(v, float) else round(v, 3), end=" | ")
