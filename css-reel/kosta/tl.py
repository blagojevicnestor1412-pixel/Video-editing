"""Kosta reel: shots, word-locked events and captions. Seconds = seconds of the original clip (nothing is cut or retimed)."""
import json, os
FPS, N = 50, 1314
HERE = os.path.dirname(os.path.abspath(__file__))
SHOTS = [("s1", 0, 202), ("s2", 202, 410), ("s3", 410, 452), ("b1", 452, 563), ("b2", 563, 633), ("s4", 633, 685), ("b3", 685, 814), ("s5", 814, 887), ("s6", 887, 1182), ("s7", 1182, 1314)]
def shot(f): return next(n for n, a, z in SHOTS if a <= f < z)

E = dict(next_in=3.24, q_out=4.30, line=4.60, date=5.17, row=6.13, css=6.38, grand=6.88, prix=7.18, city=7.56, out1=8.32, end1=8.50,
         kosta=9.54, vin=10.66, trener=11.50, zemun=11.92, end2=12.66,
         ruler=16.28, num=16.56, run=16.64, stop=17.28, out3=17.56, end3=17.74,
         cats=20.90, youth=21.98, beg=22.39, inter=23.07, out4=23.43, date2=23.66, shrink=24.26, hala=24.74, slodes=25.07, end=N / FPS)

# graphics on = captions off, first to last visible frame of every group
WINDOWS = [(E["next_in"], E["end1"]), (E["kosta"], E["end2"]), (E["ruler"], E["end3"]), (E["cats"], E["end"])]

# [words with onset], end; * = light blue
CAPS = [([("Sigurno", .28), ("poznaš", .65)], None), ([("lika*", 1.07), ("koji", 1.55)], None), ([("ti", 1.79), ("stalno*", 1.92)], None), ([("priča", 2.26), ("da", 2.41)], None),
        ([("će", 2.55), ("se", 2.66), ("takmičiti", 2.74)], 3.24),
        ([("svima", 8.54), ("ljudi", 9.00)], None), ([("ja", 9.23), ("sam", 9.38)], 9.54),
        ([("i", 13.01), ("takmičiću", 13.17)], None), ([("se", 13.86), ("na", 14.10)], 14.42), ([("CSS", 14.50), ("Grand", 15.37), ("Prix-u", 15.65)], 16.14),
        ([("Ako", 17.80), ("se", 17.98), ("nikad*", 18.09)], None), ([("nisi", 18.33), ("takmičio", 18.56)], 19.20), ([("nema", 19.28), ("o", 19.46), ("čemu", 19.55)], None), ([("da*", 19.81), ("brineš*", 19.92)], None),
        ([("jer", 20.45), ("su", 20.62), ("tu", 20.75)], 20.90)]


def write_caps(dst):
    ch = [dict({"words": [list(w) for w in ws]}, **({"end": e} if e else {})) for ws, e in CAPS]
    json.dump({"_comment": "Kosta captions; onsets from forced alignment, dropped wherever a graphic is on screen", "video": {"width": 720, "height": 1280, "fps": FPS, "duration_frames": N}, "chunks": ch}, open(dst, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__": write_caps(HERE + "/captions.json")
