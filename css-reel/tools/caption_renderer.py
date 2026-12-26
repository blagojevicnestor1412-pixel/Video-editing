"""Animated caption renderer that recreates the @migs.visuals / Submagic caption look.

Style measured frame by frame from the reference (first 4.8 s):
  * heavy geometric sans (Inter Display ExtraBold, tracking -25, is the closest free match), sentence case,
    centred, one line of mostly 1-2 words (3-4 only where fast speech would otherwise flash a word)
  * every word enters on its spoken onset: fade + slide up + blur-to-sharp + letter spacing in,
    with real (sub-frame sampled) motion blur
  * the caption tightens its letter spacing over its life and collapses quickly in the last
    0.12 s ("letter spacing in"), then cuts; 0.08 s empty gap before the next caption
  * soft white bloom around white words, stronger glow around emphasised words
  * the reference emphasis colour is replaced by red #FF3038 with a subtle red glow
    (STYLE['red'] / render_captions.py --emph-color; the titl captions use sage green #A1B788)

All sizes are relative to the frame height so the same style renders at any resolution.
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field

import cv2
import freetype
import numpy as np
import uharfbuzz as hb

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

STYLE = dict(
    font=os.path.join(ROOT, "fonts", "InterDisplay-ExtraBold.ttf"),
    size=0.066,             # font size as a fraction of frame height (253 px at 3840)
    center_y=0.5755,        # cap-height centre of the line, fraction of frame height
    base_tracking=-0.025,   # em
    max_width=0.80,         # longest line, fraction of frame width (auto-fit above that)
    white=(1.0, 1.0, 1.0),
    red=(1.0, 0x30 / 255.0, 0x38 / 255.0),   # #FF3038
    # word entry ("slide up" + blur-to-sharp + letter spacing in)
    in_opacity_dur=0.08,
    in_blur_dur=0.09,
    in_slide_dur=0.12,
    in_track_dur=0.25,
    in_blur=0.045,          # gaussian sigma at the first instant, em
    in_slide=0.14,          # starts this far below its place, em
    in_track=0.035,         # extra letter spacing at the first instant, em (anchored at the word start)
    # caption-level letter spacing in
    hold_track=-0.005,      # em, linear over the caption's life
    exit_dur=0.12,          # s
    exit_track=-0.048,      # em, reached at the cut
    exit_pow=1.4,
    # glow (sigma in em, gain = peak opacity contribution)
    glow_white=((0.04, 0.40), (0.15, 0.45)),
    glow_red=((0.04, 0.55), (0.16, 0.75)),
    cap_em=0.727,           # cap height of the caption font, em (Inter Display)
    shadow=None,            # optional soft drop shadow: (sigma em, offset down em, opacity, (r, g, b))
    # motion blur
    shutter=0.5,            # fraction of a frame (180 degrees)
    mb_samples=8,
)


def ease_out_cubic(u):
    return 1.0 - (1.0 - u) ** 3


def ease_out_quad(u):
    return 1.0 - (1.0 - u) ** 2


def clamp01(x):
    return 0.0 if x < 0 else (1.0 if x > 1 else x)


class Font:
    def __init__(self, path: str, size_px: float):
        self.size = size_px
        blob = hb.Blob.from_file_path(path)
        face = hb.Face(blob)
        self.hb_font = hb.Font(face)
        self.upem = face.upem
        self.ft = freetype.Face(path)
        self.ft.set_char_size(int(round(size_px * 64)))
        self.cache: dict = {}

    def shape(self, text: str):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.hb_font, buf, {"kern": True, "liga": True})
        k = self.size / self.upem
        return [(i.codepoint, p.x_advance * k, p.x_offset * k, p.y_offset * k)
                for i, p in zip(buf.glyph_infos, buf.glyph_positions)]

    def glyph(self, gid: int, fx: float, fy: float):
        """Anti-aliased glyph bitmap with a sub-pixel offset (fx right, fy down), 1/8 px steps."""
        qx, qy = int(round(fx * 8)) % 8, int(round(fy * 8)) % 8
        key = (gid, qx, qy)
        g = self.cache.get(key)
        if g is None:
            m = freetype.Matrix(0x10000, 0, 0, 0x10000)
            v = freetype.Vector(qx * 8, -qy * 8)       # 26.6, FreeType y is up
            self.ft.set_transform(m, v)
            self.ft.load_glyph(gid, freetype.FT_LOAD_NO_HINTING | freetype.FT_LOAD_RENDER)
            s = self.ft.glyph
            bm = s.bitmap
            arr = np.array(bm.buffer, dtype=np.uint8).reshape(bm.rows, bm.pitch)[:, :bm.width]
            g = (arr.astype(np.float32) / 255.0, s.bitmap_left, s.bitmap_top)
            self.cache[key] = g
        return g


@dataclass
class Word:
    text: str
    start: float
    emph: bool
    glyphs: list = field(default_factory=list)


@dataclass
class Chunk:
    words: list
    start: float
    end: float


def load_chunks(path: str, lead: float = 0.02, gap: float = 0.08, gap_short: float = 0.04,
                min_last: float = 0.18):
    """lead: words start this much before their spoken onset so they are legible on the onset.
    gap: empty time between two captions (reference: 2 frames at 25 fps).
    gap_short: used instead when fast speech would leave the last word less than min_last on
    screen (still an empty break: 2 frames at 50 fps = 1 frame at 25 fps)."""
    data = json.load(open(path, encoding="utf-8"))
    chunks = []
    raw = data["chunks"]
    for i, c in enumerate(raw):
        words = []
        for txt, t in c["words"]:
            emph = txt.endswith("*")
            words.append(Word(txt.rstrip("*"), float(t) - lead, emph))
        if "end" in c:
            end = float(c["end"])
        else:
            nxt = float(raw[i + 1]["words"][0][1]) - lead
            end = nxt - gap
            if end - words[-1].start < min_last:
                end = nxt - gap_short
        chunks.append(Chunk(words, words[0].start, end))
        chunks[-1].max_width = c.get("max_width")        # optional: a longer line may use more of the frame
    return data["video"], chunks


class CaptionRenderer:
    def __init__(self, chunks, width: int, height: int, fps: float, style=None):
        self.st = dict(STYLE, **(style or {}))
        self.W, self.H, self.fps = width, height, fps
        self.size = self.st["size"] * height
        self.font = Font(self.st["font"], self.size)
        self.fonts = {1.0: self.font}
        self.chunks = chunks
        for c in chunks:
            max_w = (getattr(c, "max_width", None) or self.st["max_width"]) * width
            # auto-fit: a line wider than max_width is drawn at a proportionally smaller size
            nat = self._line_width(self.font, c, self.st["base_tracking"] * self.size)
            scale = 1.0 if nat <= max_w else round(max_w / nat, 3)
            if scale not in self.fonts:
                self.fonts[scale] = Font(self.st["font"], self.size * scale)
            c.scale, c.font = scale, self.fonts[scale]
            c.S = self.size * scale
            c.space = c.font.shape(" ")[0][1]
            for w in c.words:
                w.glyphs = c.font.shape(w.text)
        sig_max = max(s for s, _ in self.st["glow_white"] + self.st["glow_red"]) * self.size
        self.pad = int(math.ceil(3.2 * sig_max + self.st["in_slide"] * self.size))
        baseline = self.st["center_y"] * height + self.st["cap_em"] * self.size / 2
        top = int(math.floor(baseline - 1.05 * self.size - self.pad))
        bottom = int(math.ceil(baseline + 0.30 * self.size + self.pad))
        self.region = (max(0, top), min(height, bottom))
        self.baseline = baseline - self.region[0]

    @staticmethod
    def _line_width(font, c, tracking_px):
        x = 0.0
        for wi, w in enumerate(c.words):
            for g in font.shape(w.text):
                x += g[1] + tracking_px
            if wi < len(c.words) - 1:
                x += font.shape(" ")[0][1] + tracking_px
        return x - tracking_px

    # ---- timing ---------------------------------------------------------------
    def chunk_frames(self, c: Chunk):
        """Frames on which the chunk is drawn: [first, last]."""
        return int(math.ceil(c.start * self.fps - 1e-6)) - 0, int(math.ceil(c.end * self.fps - 1e-6)) - 1

    def active_chunk(self, frame: int):
        for c in self.chunks:
            a, b = self.chunk_frames(c)
            if a <= frame <= b:
                return c
        return None

    def caption_tracking(self, c: Chunk, t: float):
        st = self.st
        life = max(1e-3, c.end - c.start)
        tr = st["base_tracking"] + st["hold_track"] * clamp01((t - c.start) / life)
        e = clamp01((t - (c.end - st["exit_dur"])) / st["exit_dur"])
        tr += st["exit_track"] * (e ** st["exit_pow"])
        return tr

    # ---- one sub-frame sample ------------------------------------------------
    def render_sample(self, c: Chunk, t: float):
        st, S, font = self.st, c.S, c.font
        rh = self.region[1] - self.region[0]
        tc = self.caption_tracking(c, t) * S
        # layout with caption-level tracking (all words, so the line stays centred)
        pens = []
        x = 0.0
        for wi, w in enumerate(c.words):
            gx = []
            for (gid, adv, xo, yo) in w.glyphs:
                gx.append((gid, x + xo, yo))
                x += adv + tc
            pens.append((x, gx))
            if wi < len(c.words) - 1:
                x += c.space + tc
        line_w = x - tc
        x0 = self.W / 2 - line_w / 2
        white = np.zeros((rh, self.W), np.float32)
        red = np.zeros((rh, self.W), np.float32)
        for wi, w in enumerate(c.words):
            dt = t - w.start
            if dt < 0:
                continue
            op = ease_out_quad(clamp01(dt / st["in_opacity_dur"]))
            blur = st["in_blur"] * S * (1 - ease_out_cubic(clamp01(dt / st["in_blur_dur"])))
            dy = st["in_slide"] * S * (1 - ease_out_cubic(clamp01(dt / st["in_slide_dur"])))
            te = st["in_track"] * S * (1 - ease_out_cubic(clamp01(dt / st["in_track_dur"])))
            gx = pens[wi][1]
            n = len(gx)
            canvas = np.zeros((rh, self.W), np.float32)
            for j, (gid, gxp, yo) in enumerate(gx):
                px = x0 + gxp + te * j
                py = self.baseline - (1 - c.scale) * self.st["cap_em"] * self.size / 2 + dy - yo
                ix, iy = math.floor(px), math.floor(py)
                bmp, left, topb = font.glyph(gid, px - ix, py - iy)
                if bmp.size == 0:
                    continue
                gy0 = iy - topb
                gx0 = ix + left
                h, wdt = bmp.shape
                ya, yb = max(0, gy0), min(rh, gy0 + h)
                xa, xb = max(0, gx0), min(self.W, gx0 + wdt)
                if ya >= yb or xa >= xb:
                    continue
                sub = bmp[ya - gy0:yb - gy0, xa - gx0:xb - gx0]
                np.maximum(canvas[ya:yb, xa:xb], sub, out=canvas[ya:yb, xa:xb])
            if blur > 0.3:
                canvas = cv2.GaussianBlur(canvas, (0, 0), blur)
            target = red if w.emph else white
            target += canvas * op
        return white, red

    def composite(self, white, red, S):
        st = self.st
        np.clip(white, 0, 1, out=white)
        np.clip(red, 0, 1, out=red)
        gw = np.zeros_like(white)
        gr = np.zeros_like(red)
        if white.any():
            for sig, gain in st["glow_white"]:
                gw += cv2.GaussianBlur(white, (0, 0), sig * S) * gain
        if red.any():
            for sig, gain in st["glow_red"]:
                gr += cv2.GaussianBlur(red, (0, 0), sig * S) * gain
        np.clip(gw, 0, 1, out=gw)
        np.clip(gr, 0, 1, out=gr)
        at = np.clip(white + red, 0, 1)
        ag = np.clip(gw + gr, 0, 1)
        out = np.empty(white.shape + (4,), np.float32)
        wc, rc = st["white"], st["red"]
        inv = 1.0 - at
        for ch in range(3):
            out[..., ch] = wc[ch] * white + rc[ch] * red + (wc[ch] * gw + rc[ch] * gr) * inv
        out[..., 3] = at + ag * inv
        if st["shadow"]:
            sig, dy, gain, col = st["shadow"]
            sh = cv2.GaussianBlur(cv2.warpAffine(at, np.float32([[1, 0, 0], [0, 1, dy * S]]), at.shape[::-1]), (0, 0), sig * S) * gain * (1.0 - out[..., 3])
            for ch in range(3):
                out[..., ch] += col[ch] * sh
            out[..., 3] += sh
        return out          # premultiplied

    def render_region(self, frame: int):
        """Premultiplied RGBA float32 of the caption band, or None if nothing is drawn."""
        c = self.active_chunk(frame)
        if c is None:
            return None
        st = self.st
        t = frame / self.fps
        # motion blur: sample the shutter interval while something moves fast
        moving = any(-0.5 / self.fps < t - w.start < st["in_slide_dur"] + 0.5 / self.fps for w in c.words)
        moving = moving or (t > c.end - st["exit_dur"] - 0.5 / self.fps)
        n = st["mb_samples"] if moving else 1
        half = st["shutter"] / self.fps / 2
        acc_w = acc_r = None
        for k in range(n):
            ts = t if n == 1 else t - half + 2 * half * (k + 0.5) / n
            ts = min(ts, c.end - 1e-4)
            w_, r_ = self.render_sample(c, ts)
            if acc_w is None:
                acc_w, acc_r = w_, r_
            else:
                acc_w += w_
                acc_r += r_
        acc_w /= n
        acc_r /= n
        if not acc_w.any() and not acc_r.any():
            return None
        return self.composite(acc_w, acc_r, c.S)

    def render_frame(self, frame: int):
        """Full frame premultiplied RGBA float32 (H, W, 4)."""
        out = np.zeros((self.H, self.W, 4), np.float32)
        reg = self.render_region(frame)
        if reg is not None:
            out[self.region[0]:self.region[1]] = reg
        return out


def premult_to_straight(rgba):
    a = rgba[..., 3:4]
    rgb = np.where(a > 1e-6, rgba[..., :3] / np.maximum(a, 1e-6), 0.0)
    return np.concatenate([np.clip(rgb, 0, 1), np.clip(a, 0, 1)], axis=-1)
