"""Render the animated captions as a 4K ProRes 4444 overlay with alpha (straight), BT.709.

usage: python3 render_captions.py OUT.mov [--first N --last M] [--emph-color RRGGBB]
"""
import argparse
import os
import subprocess
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from caption_renderer import CaptionRenderer, load_chunks, premult_to_straight  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--data", default=os.path.join(ROOT, "data", "captions.json"))
    ap.add_argument("--first", type=int, default=0)
    ap.add_argument("--last", type=int, default=None)
    ap.add_argument("--title", default="CSS Reel - Animated Captions")
    ap.add_argument("--emph-color", default=None,
                    help="hex colour for emphasised words and their glow (default: red #FF3038)")
    a = ap.parse_args()
    style = {}
    if a.emph_color:
        h = a.emph_color.lstrip("#")
        style["red"] = tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    video, chunks = load_chunks(a.data)
    W, H, fps, n = video["width"], video["height"], video["fps"], video["duration_frames"]
    last = n - 1 if a.last is None else a.last
    r = CaptionRenderer(chunks, W, H, fps, style=style)
    cmd = ["ffmpeg", "-v", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgba64le", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
           "-vf", "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuva444p10le",
           "-c:v", "prores_ks", "-profile:v", "4444", "-alpha_bits", "16", "-vendor", "apl0",
           "-qscale:v", "4", "-bits_per_mb", "8000",
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
           "-timecode", "00:00:00:00", "-metadata", f"title={a.title}",
           a.out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    buf = np.zeros((H, W, 4), np.uint16)
    y0, y1 = r.region
    t0 = time.time()
    drawn = 0
    for f in range(a.first, last + 1):
        buf[y0:y1] = 0
        reg = r.render_region(f)
        if reg is not None:
            st = premult_to_straight(reg)
            buf[y0:y1] = (st * 65535.0 + 0.5).astype(np.uint16)
            drawn += 1
        p.stdin.write(buf.tobytes())
        if f % 50 == 0:
            print(f"frame {f}/{last}  {time.time() - t0:.0f}s", flush=True)
    p.stdin.close()
    p.wait()
    print(f"done: {last - a.first + 1} frames, {drawn} with captions, {time.time() - t0:.0f}s, rc={p.returncode}")


if __name__ == "__main__":
    main()
