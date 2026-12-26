"""Axope (Maiko Hatta) for the motion graphics. The font file is not in the repository: its free licence covers personal use only
and forbids publishing or altering it. Give its folder in AXOPE_DIR.

Two things the file does not have are done when the letters are drawn, the file itself stays as it is:
  C with acute: the font's own C with an accent built from its stem width and corner angle (the accented letters in the file carry no accents)
  stem: em added on both sides of every upright, so a narrowed line keeps the weight of the original
  hs: horizontal scale of a line. Axope is almost square, so long lines at the old letter height need it to stay inside the frame"""
import os
import skia
import graphics  # puts the shared type tools (../edit) on the path
from mg import Type
DIR = os.environ.get("AXOPE_DIR", "")


class Axope(Type):
    def __init__(s, hs=1.0, stem=0.0):
        p = os.path.join(DIR, "AXOPE.otf")
        if not os.path.exists(p): raise SystemExit("Axope is missing: set AXOPE_DIR to the folder with AXOPE.otf (no other font is used instead)")
        super().__init__(p); s.hs, s.stem = hs, stem; assert s.tf.getFamilyName().upper() == "AXOPE"
        q = s.unit.getPath(s.tf.unicharToGlyph(ord("C"))).computeTightBounds(); x, top = q.centerX(), q.top(); s.acute = skia.Path()      # one stem wide, cut at the 45 degrees of the font's corners, one slit above the letter
        s.acute.addPoly([skia.Point(x - 155, top - 48), skia.Point(x - 5, top - 198), skia.Point(x + 205, top - 198), skia.Point(x + 55, top - 48)], True); s.rise = 1 + 198 / -top
        miss = [ch for ch in "SLEDCIPUT?02.GRANXBOG7KYHM13456 89" if not s.tf.unicharToGlyph(ord(ch))]; assert not miss, miss
    def glyphs(s, text, size, track=0.0):
        k = (text, size, track)
        if k not in s.cache:
            gs, _ = super().glyphs(text.replace("Ć", "C"), size, track / s.hs); out = []; x = 0
            for ch, (_, p, x0, adv) in zip(text, gs):
                q = skia.Path(p)
                if ch == "Ć": m = skia.Matrix(); m.setScale(size / 1000, size / 1000); d = skia.Path(); s.acute.transform(m, d); q.addPath(d)
                m = skia.Matrix(); m.setScale(s.hs, 1); r = skia.Path(); q.transform(m, r)
                if s.stem: e = s.stem * size; l, w = skia.Path(), skia.Path(); r.offset(-e, 0, l); r.offset(e, 0, w); r = skia.Op(l, w, skia.PathOp.kUnion_PathOp)
                out.append((ch, r, x0 * s.hs, adv * s.hs)); x = x0 * s.hs + adv * s.hs
            s.cache[k] = (out, x - track * size)
        return s.cache[k]

