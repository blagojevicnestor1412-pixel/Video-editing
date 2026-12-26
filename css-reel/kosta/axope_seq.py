"""Captions and graphic windows of "A Axope". Same cuts and length as sequence A; caption style untouched (seq.STYLE["a"])."""
import json, os
from axope import E
from tl import CAPS, FPS, N
HERE = os.path.dirname(os.path.abspath(__file__))
keep = lambda a, b: [c for c in CAPS if a <= c[0][0][1] < b]
CAP = keep(0, 8) + [
    ([("Ćao", 8.30), ("svima", 8.54), ("ljudi", 9.00)], 9.22), ([("ja", 9.23), ("sam", 9.38), ("Kosta*", 9.59)], 10.12), ([("treniram", 10.18), ("u", 10.66), ("VIN-u*", 10.75)], 11.16),
    ([("takođe", 11.21), ("sam", 11.55), ("trener", 11.73)], 12.06), ([("u", 12.08), ("VIN*", 12.18), ("Zemunu*", 12.40)], 12.98),
    ([("i", 13.01), ("takmičiću", 13.17), ("se", 13.86)], 14.08), ([("na", 14.10), ("CSS", 14.50), ("Grand", 15.37), ("Prix-u", 15.65)], 16.26)] + keep(17, 21) + [
    ([("Vidimo", 25.62), ("se", 25.92)], 26.18)]
WIN = [(E["next_in"], E["end1"]), (E["ruler"], E["end3"]), (E["cats"], E["bye"])]      # captions off; "Vidimo se" is the one caption that shares the screen with a sign


def write(dst):
    ch = [dict({"words": [list(w) for w in ws]}, **({"end": e} if e else {}), **({"max_width": .93} if len(ws) > 2 and len("".join(w for w, _ in ws)) > 14 else {})) for ws, e in CAP]
    json.dump({"_comment": "A Axope captions", "video": {"width": 720, "height": 1280, "fps": FPS, "duration_frames": N}, "chunks": ch}, open(dst, "w"), ensure_ascii=False, indent=1)
if __name__ == "__main__": write(HERE + "/captions_axope.json"); print(" | ".join(" ".join(w for w, _ in ws) for ws, _ in CAP))
