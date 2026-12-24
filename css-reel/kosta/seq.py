"""The two comparison cuts. A keeps the original order of shots; B rebuilds the training part. Both keep every spoken word:
the sound is the untouched voice track, only pictures without lip sync are moved.

EDL: (first output frame, frame after the last, source, first source frame, shot name for tracks and mattes)"""
import json, os
from tl import CAPS, E, FPS, N, SHOTS
HERE = os.path.dirname(os.path.abspath(__file__))
FD = HERE + "/fonts/"
B2N = 91                                                                     # the back shot, 70 source frames played over 91 (motion-compensated, folder b2s)

EDL = dict(a=[(a, z, "fr", a, n) for n, a, z in SHOTS],
           b=[(0, 202, "fr", 0, "s1"), (202, 410, "fr", 202, "s2"), (410, 452, "fr", 410, "s3"),
              (452, 479, "fr", 787, "b3"),                                  # close hold, he introduces himself
              (479, 552, "fr", 490, "b1"),                                  # he drops across the frame: KOSTA
              (552, 633, "b2s", 0, "b2"),                                   # cut on the leg swinging right; the hall moves the same way: VIN ZEMUN
              (633, 685, "fr", 633, "s4"),                                  # lip sync
              (685, 718, "fr", 462, "b1"),                                  # grips, the beginning of the same exchange
              (718, 814, "fr", 685, "b3"),                                  # one hold from above without a cut: CSS GRAND PRIX on the mat
              (814, 887, "fr", 814, "s5"), (887, 1182, "fr", 887, "s6"), (1182, 1314, "fr", 1182, "s7")])
# B: a slanted ticket edge carries the picture between talking and training: (first frame, frames, incoming clip index); both clips keep running under it
WIPES = dict(a=[], b=[(441, 13, 3), (633, 11, 6), (675, 13, 7), (814, 12, 9)])

# graphics on = captions off, first to last visible frame of every group
WIN = dict(a=[(E["next_in"], E["end1"]), (E["kosta"], E["end2"]), (14.36, 15.30), (E["ruler"], E["end3"]), (E["cats"], E["end"])],
           b=[(3.24, 8.52), (9.54, 12.90), (14.36, 17.74), (20.90, E["end"])])
def drop(ws): return [c for c in CAPS if not any(c[0][0][0] == w for w in ws)]
CAP = dict(a=[c for c in CAPS if c[0][0][0] not in ("CSS", "se")], b=[c for c in CAPS if c[0][0][0] not in ("CSS", "se")])
i = next(i for i, c in enumerate(CAP["a"]) if c[0][0][0] == "Ako"); CAP["a"][i:i] = [([("se", 13.86), ("na", 14.10)], 14.34), ([("Grand", 15.39), ("Prix-u", 15.67)], 16.14)]
i = next(i for i, c in enumerate(CAP["b"]) if c[0][0][0] == "Ako"); CAP["b"].insert(i, ([("se", 13.86), ("na", 14.10)], 14.34))
STYLE = dict(a=dict(font=FD + "Montserrat-ExtraBold.ttf", cap_em=.70, size=.0665, max_width=.875, base_tracking=-.030),
             b=dict(font=FD + "Manrope-ExtraBold.ttf", cap_em=.72, size=.0700, max_width=.875, base_tracking=-.030, in_slide=.0, in_track=.055, in_track_dur=.30))


def write(dst, k):
    ch = [dict({"words": [list(w) for w in ws]}, **({"end": e} if e else {})) for ws, e in CAP[k]]
    json.dump({"_comment": f"sequence {k.upper()} captions; dropped wherever a graphic is on screen", "video": {"width": 720, "height": 1280, "fps": FPS, "duration_frames": N}, "chunks": ch}, open(dst, "w"), ensure_ascii=False, indent=1)
if __name__ == "__main__":
    for k in "ab":
        write(f"{HERE}/captions_{k}.json", k); assert [e[0] for e in EDL[k]][1:] == [e[1] for e in EDL[k]][:-1] and EDL[k][-1][1] == N
