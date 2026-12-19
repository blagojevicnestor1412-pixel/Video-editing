"""Align a caption transcript (data/<name>/transcript.txt format) to the audio and write the
captions JSON the renderer reads.

Page timing: every word appears on its aligned onset (the renderer adds a 20 ms lead).  A page
lasts until the next page starts, except across a pause: when the gap between a page's last
word and the next page's first word is longer than PAUSE, the page ends HOLD after its last
word ends, so no caption stays up through silence.

usage: python3 build_captions.py TRANSCRIPT.txt AUDIO16K.f32 OUT.json --frames N --fps F
"""
import argparse
import json
import re

from align_words import Aligner

PAUSE = 0.45      # s of silence after which the caption is taken off early
HOLD = 0.30       # s a caption stays after its last word ends when a pause follows


def parse(path):
    lines = []
    for ln in open(path, encoding="utf-8"):
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        head, body = ln.split("|", 1)
        t0, t1 = map(float, head.split())
        pages = []
        for pg in body.split("/"):
            words = []
            for tok in re.findall(r"[^\s{]+(?:\{[^}]*\})?\*?", pg):
                m = re.fullmatch(r"(.+?)(\{[^}]*\})?(\*)?", tok)
                text, ac, star = m.group(1), m.group(2), m.group(3)
                if text.endswith("*"):
                    text, star = text[:-1], "*"
                words.append(dict(text=text, acoustic=ac[1:-1] if ac else text, emph=bool(star)))
            pages.append(words)
        lines.append((t0, t1, pages))
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("transcript")
    ap.add_argument("audio")
    ap.add_argument("out")
    ap.add_argument("--frames", type=int, required=True)
    ap.add_argument("--fps", type=float, required=True)
    ap.add_argument("--width", type=int, default=2160)
    ap.add_argument("--height", type=int, default=3840)
    a = ap.parse_args()
    al = Aligner(a.audio)
    pages = []
    for t0, t1, pgs in parse(a.transcript):
        flat = [w for pg in pgs for w in pg]
        res = al.align([" ".join(w["acoustic"].split()) for w in flat], t0, t1)
        k = 0
        for pg in pgs:
            out = []
            for w in pg:
                _, s, e, sc = res[k]
                k += 1
                out.append(dict(w, start=round(s, 3), end=round(e, 3), score=round(sc, 3)))
            pages.append(out)
    chunks = []
    for i, pg in enumerate(pages):
        c = {"words": [[w["text"] + ("*" if w["emph"] else ""), w["start"]] for w in pg],
             "spoken_end": pg[-1]["end"],
             "scores": [w["score"] for w in pg]}
        nxt = pages[i + 1][0]["start"] if i + 1 < len(pages) else None
        if nxt is None or nxt - pg[-1]["end"] > PAUSE:
            c["end"] = round(min(pg[-1]["end"] + HOLD, (nxt - 0.10) if nxt else 1e9,
                                 a.frames / a.fps), 3)
        chunks.append(c)
    data = {
        "_comment": ("Caption pages for the video. Word start times (s) come from forced alignment of the "
                     "speech (torchaudio MMS_FA). '*' after a word = emphasis (red #FF3038). A page lasts "
                     f"until the next one starts; across a pause longer than {PAUSE} s it ends {HOLD} s "
                     "after its last word ('end')."),
        "video": {"width": a.width, "height": a.height, "fps": a.fps, "duration_frames": a.frames},
        "chunks": chunks,
    }
    json.dump(data, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for c in chunks:
        print(f'{c["words"][0][1]:6.2f}-{c.get("end", 0) or 0:6.2f} spoken_end {c["spoken_end"]:6.2f} '
              + " ".join(f'{t}@{s:.2f}({sc:.2f})' for (t, s), sc in zip(c["words"], c["scores"])))


if __name__ == "__main__":
    main()
