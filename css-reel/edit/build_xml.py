"""Premiere sequence (FCP7 XML) for the creative edit.
usage: python3 build_xml.py OUT.xml [--root C:/Titl_Edit_HD]
V1 picture (one clip per shot) | V2 motion graphics (one clip per element) | V3 captions (one clip per caption)
A1 speech | A2 music | A3 sound effects        markers on every hit"""
import argparse, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, HERE + "/../tools")
import build_premiere_xml as X
from caption_renderer import CaptionRenderer, load_chunks
from timeline import E, N
X.W, X.H = 1080, 1920
F = lambda t: int(round(t * 50))
PICTURE, GFX, CAPS = "Titl_Edit_01_Picture.mp4", "Titl_Edit_02_Graphics_alpha.mov", "Titl_Edit_03_Captions_alpha.mov"
SHOTS = [(0, "Hook - face"), (37, "Hook - fight + cut"), (55, "500 EUR / 20.02."), (181, "Fight B-roll"), (F(E["freeze"]), "Freeze frame intro"), (F(E["release"]), "Speed ramp"), (256, "Thunder Top Team / PRO"),
         (373, "-91 KG"), (459, "Logo push-in + GRAND PRIX"), (F(E["insert"]), "Samo predaja"), (F(E["rr_in"]), "Round robin"), (F(E["rr_out"]), "Spotlight"), (814, "Free entry ticket"), (892, "Sign-up"), (965, "20.02. / Hala Slodes"), (1098, "BAM - glass + end board")]
GRAPHICS = [(53, 181, "500 EUR to 20.02. (wall sign)"), (201, 239, "ALEKSA MISELJIC"), (256, 335, "THUNDER TOP TEAM (floor)"), (335, 373, "PRO (floor)"), (373, 463, "-91 KG scale"), (463, 487, "Logo focus"), (487, 567, "GRAND PRIX (wall sign)"),
            (567, 608, "POENI cut to SAMO PREDAJA"), (608, 754, "Round robin graph"), (814, 892, "Ticket 0 EUR"), (892, 975, "Smoothcomp sign-up"), (975, 1047, "20.02. (wall sign)"), (1047, 1098, "HALA SLODES pin"), (1116, N, "End board")]
MARK = [("slash", "Cut 'klanje'"), ("five", "500 EUR lands"), ("flip", "20.02."), ("freeze", "Freeze + shutter"), ("release", "Ramp"), ("floor2", "PRO"), ("kilo", "-91 KG"), ("grand", "GRAND"), ("prix", "PRIX"), ("cut2", "POENI cut"), ("rr", "Round robin"), ("edges", "More fights"), ("stamp", "0 EUR stamp"), ("click", "Click"), ("date", "20.02."), ("hall", "Pin lands"), ("bam", "BAM"), ("brutal", "End board"), ("loop", "Loop whip")]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--root", default="C:/Titl_Edit_HD"); a = ap.parse_args()
    fl = X.Files(a.root); v1, v2, v3, au = [], [], [], []
    for i, (s, n) in enumerate(SHOTS):
        e = SHOTS[i + 1][0] if i + 1 < len(SHOTS) else N
        v1.append(X.clipitem(f"clipitem-p{i + 1:02d}", f"SHOT {i + 1:02d} {n}", "masterclip-1", N, s, e, s, e, fl.ref("file-1", PICTURE, N, 0, True, 0)))
    for i, (s, e, n) in enumerate(GRAPHICS):
        v2.append(X.clipitem(f"clipitem-g{i + 1:02d}", f"MG {i + 1:02d} {n}", "masterclip-2", N, s, e, s, e, fl.ref("file-2", GFX, N, 0, True, 0), alpha="straight"))
    _, ch = load_chunks(HERE + "/captions_edit.json"); r = CaptionRenderer(ch, 1080, 1920, 50); last = 0
    for i, c in enumerate(ch):
        s, e = r.chunk_frames(c); e = min(e + 1, N); s = max(s, last); last = e
        v3.append(X.clipitem(f"clipitem-c{i + 1:02d}", f"CAP {i + 1:02d} " + " ".join(w.text for w in c.words), "masterclip-3", N, s, e, s, e, fl.ref("file-3", CAPS, N, 0, True, 0), alpha="straight"))
    for i, (f, n) in enumerate((("Titl_Edit_Speech.wav", "Speech"), ("Titl_Edit_Music.wav", "Music"), ("Titl_Edit_SFX.wav", "Sound effects"))):
        au.append(X.atrack([X.clipitem(f"clipitem-a{i + 1}", n, f"masterclip-a{i + 1}", N, 0, N, 0, N, fl.ref(f"file-a{i + 1}", f, N, 0, False, 24), video=False, channel_type="stereo", extra="<sourcetrack><mediatype>audio</mediatype><trackindex>1</trackindex></sourcetrack>")]))
    mk = "".join(f"<marker><comment></comment><name>{X.escape(n)}</name><in>{F(E[k][0] if isinstance(E[k], list) else E[k])}</in><out>-1</out></marker>" for k, n in MARK)
    outs = "<outputs>" + "".join(f"<group><index>{i}</index><numchannels>1</numchannels><downmix>0</downmix><channel><index>{i}</index></channel></group>" for i in (1, 2)) + "</outputs>"
    name = "Titl Prompt - Creative Edit HD"
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n<xmeml version="4">' f'<sequence id="sequence-1"><uuid>{X.uuid.uuid5(X.uuid.NAMESPACE_URL, name)}</uuid><duration>{N}</duration>{X.rate()}<name>{name}</name><media><video><format>' + X.video_chars() + "</format>" + "".join(X.vtrack(v) for v in (v1, v2, v3)) + "</video>"
           "<audio><numOutputChannels>2</numOutputChannels><format><samplecharacteristics><depth>24</depth><samplerate>48000</samplerate></samplecharacteristics></format>" + outs + "".join(au) + "</audio></media>" + X.timecode(0) + mk + "</sequence></xmeml>\n")
    open(a.out, "w", encoding="utf-8").write(xml); print("wrote", a.out, len(v1), len(v2), len(v3))


if __name__ == "__main__":
    main()
