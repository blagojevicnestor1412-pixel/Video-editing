"""Build the Premiere Pro sequence (Final Cut Pro 7 XML / xmeml v4) for the CSS reel.

Premiere opens the file with File > Import as a new sequence (nothing in an existing project is
touched); File > Save then stores it as a normal .prproj project.

Tracks (as asked):
  V1  Original Video            aleksej reel pravi.mp4 (the sent export, used as the sync guide)
  V2  Film Burn / Camera Flash  CSS_FilmBurn_Flash_4K_ProRes4444.mov, frames 71-79 (1.42-1.60 s)
  V3  Animated Captions         CSS_Captions_4K_ProRes4444.mov, one clip per caption, so every
                                caption can be moved, trimmed or deleted on its own
  A1  Original Audio            audio of aleksej reel pravi.mp4
  A2  Extracted SFX             CSS_CameraShutter_SFX.wav, starts at 1.44 s so the hit (+20 ms in
                                the file) lands on 1.46 s = first frame of the new shot; -10 dB

usage: python3 build_premiere_xml.py OUT.xml [--root C:/CSS_Reel]
       captions-only sequence for another video (V1 video, V2 captions, A1 audio):
       python3 build_premiere_xml.py OUT.xml --no-fx --root C:/Titl_Captions --video "titl prompt.mp4" \
           --frames 1239 --data ../data/titl/captions.json --captions-mov X.mov --name "..."
"""
import argparse
import math
import os
import sys
import uuid
from urllib.parse import quote
from xml.sax.saxutils import escape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from caption_renderer import CaptionRenderer, load_chunks  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = 50
W, H = 2160, 3840
SEQ_FRAMES = 851

VIDEO_NAME = "aleksej reel pravi.mp4"
BURN_NAME = "CSS_FilmBurn_Flash_4K_ProRes4444.mov"
CAPS_NAME = "CSS_Captions_4K_ProRes4444.mov"
SFX_NAME = "CSS_CameraShutter_SFX.wav"

BURN_START, BURN_FRAMES = 71, 9          # 1.42 s .. 1.60 s (exclusive)
CUT_FRAME = 73                           # 1.46 s, first frame of the wider shot
SFX_START, SFX_FRAMES = 72, 6            # hit is 20 ms (1 frame) into the file
SFX_GAIN_DB = -10.0                      # same SFX-to-speech ratio as in the reference


def rate():
    return f"<rate><timebase>{FPS}</timebase><ntsc>FALSE</ntsc></rate>"


def timecode(frame):
    s, f = divmod(frame, FPS)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return (f"<timecode>{rate()}<string>{h:02d}:{m:02d}:{s:02d}:{f:02d}</string>"
            f"<frame>{frame}</frame><displayformat>NDF</displayformat></timecode>")


def video_chars():
    return (f"<samplecharacteristics>{rate()}<width>{W}</width><height>{H}</height>"
            "<anamorphic>FALSE</anamorphic><pixelaspectratio>square</pixelaspectratio>"
            "<fielddominance>none</fielddominance></samplecharacteristics>")


def audio_chars(depth):
    return (f"<samplecharacteristics><depth>{depth}</depth><samplerate>48000</samplerate>"
            "</samplecharacteristics><channelcount>2</channelcount>")


class Files:
    """First use of a file writes it in full, later uses reference it by id (xmeml rule)."""

    def __init__(self, root):
        self.root = root.rstrip("/")
        self.seen = set()

    def ref(self, fid, name, duration, tc_frame, video, audio_depth):
        if fid in self.seen:
            return f'<file id="{fid}"/>'
        self.seen.add(fid)
        url = "file://localhost/" + quote(f"{self.root}/Media/{name}", safe="/:")
        media = ""
        if video:
            media += f"<video>{video_chars()}</video>"
        if audio_depth:
            media += f"<audio>{audio_chars(audio_depth)}</audio>"
        return (f'<file id="{fid}"><name>{escape(name)}</name><pathurl>{url}</pathurl>{rate()}'
                f"<duration>{duration}</duration>{timecode(tc_frame)}<media>{media}</media></file>")


def link(ref, mediatype, track, clipindex, group=None):
    g = f"<groupindex>{group}</groupindex>" if group else ""
    return (f"<link><linkclipref>{ref}</linkclipref><mediatype>{mediatype}</mediatype>"
            f"<trackindex>{track}</trackindex><clipindex>{clipindex}</clipindex>{g}</link>")


def clipitem(cid, name, master, src_dur, start, end, inp, out, file_xml, *, video=True, alpha="none",
             extra="", channel_type=None):
    attr = f' premiereChannelType="{channel_type}"' if channel_type else ""
    body = (f'<clipitem id="{cid}"{attr}><masterclipid>{master}</masterclipid><name>{escape(name)}</name>'
            f"<enabled>TRUE</enabled><duration>{src_dur}</duration>{rate()}"
            f"<start>{start}</start><end>{end}</end><in>{inp}</in><out>{out}</out>")
    if video:
        body += (f"<alphatype>{alpha}</alphatype><pixelaspectratio>square</pixelaspectratio>"
                 "<anamorphic>FALSE</anamorphic><compositemode>normal</compositemode>")
    return body + file_xml + extra + "</clipitem>"


def audio_level(db):
    lin = 10 ** (db / 20)
    return ("<filter><effect><name>Audio Levels</name><effectid>audiolevels</effectid>"
            "<effectcategory>audiolevels</effectcategory><effecttype>audiolevels</effecttype>"
            "<mediatype>audio</mediatype><parameter authoringApp=\"PremierePro\">"
            "<parameterid>level</parameterid><name>Level</name><valuemin>0</valuemin>"
            f"<valuemax>3.98109</valuemax><value>{lin:.6f}</value></parameter></effect></filter>")


def vtrack(items):
    return ('<track TL.SQTrackShy="0" TL.SQTrackExpandedHeight="25" TL.SQTrackExpanded="0" '
            'MZ.TrackTargeted="1">' + "".join(items) + "<enabled>TRUE</enabled><locked>FALSE</locked></track>")


def atrack(items):
    return ('<track TL.SQTrackAudioKeyframeStyle="0" TL.SQTrackShy="0" TL.SQTrackExpandedHeight="25" '
            'TL.SQTrackExpanded="0" MZ.TrackTargeted="1" PannerCurrentValue="0.5" PannerIsInverted="true" '
            'PannerName="Balance" currentExplodedTrackIndex="0" totalExplodedTrackCount="1" '
            'premiereTrackType="Stereo">' + "".join(items)
            + "<enabled>TRUE</enabled><locked>FALSE</locked></track>")


def build(root, video_name=VIDEO_NAME, n=SEQ_FRAMES, data=None, caps_name=CAPS_NAME,
          seq_name="CSS Reel - Captions + Film Burn (copy)", fx=True, split_at=None):
    """fx=True adds the CSS reel's film burn (V2) and SFX (A2); without it the captions go on V2.
    split_at: the caption overlay was split there into <name>_part1.mov / _part2.mov (to stay
    under an upload size limit); every caption clip then points at the part that holds it."""
    files = Files(root)
    _, chunks = load_chunks(data or os.path.join(HERE, "..", "data", "captions.json"))
    rnd = CaptionRenderer(chunks, W, H, FPS)

    # V1 + A1: the sent edit, linked like a normal A/V clip
    v1 = clipitem("clipitem-v1", video_name, "masterclip-1", n, 0, n, 0, n,
                  files.ref("file-1", video_name, n, 0, True, 16),
                  extra=link("clipitem-v1", "video", 1, 1) + link("clipitem-a1", "audio", 1, 1, 1))
    a1 = clipitem("clipitem-a1", video_name, "masterclip-1", n, 0, n, 0, n,
                  files.ref("file-1", video_name, n, 0, True, 16), video=False,
                  channel_type="stereo",
                  extra="<sourcetrack><mediatype>audio</mediatype><trackindex>1</trackindex></sourcetrack>"
                        + link("clipitem-v1", "video", 1, 1) + link("clipitem-a1", "audio", 1, 1, 1))

    vtracks, atracks, markers = [vtrack([v1])], [atrack([a1])], ""
    if fx:
        # V2: film burn / camera flash, only on the first cut
        vtracks.append(vtrack([clipitem(
            "clipitem-burn", "Film Burn / Camera Flash", "masterclip-2", BURN_FRAMES,
            BURN_START, BURN_START + BURN_FRAMES, 0, BURN_FRAMES,
            files.ref("file-2", BURN_NAME, BURN_FRAMES, BURN_START, True, 0), alpha="straight")]))
        # A2: the camera-shutter hit from the reference
        atracks.append(atrack([clipitem(
            "clipitem-sfx", "Camera Shutter SFX (reference)", "masterclip-4", SFX_FRAMES,
            SFX_START, SFX_START + SFX_FRAMES, 0, SFX_FRAMES,
            files.ref("file-4", SFX_NAME, SFX_FRAMES, 0, False, 24), video=False, channel_type="stereo",
            extra="<sourcetrack><mediatype>audio</mediatype><trackindex>1</trackindex></sourcetrack>"
                  + audio_level(SFX_GAIN_DB))]))
        markers = (f"<marker><comment>Film burn / camera flash + SFX hit on the first cut "
                   f"(leak 1.42 s, cut 1.46 s, gone 1.60 s)</comment><name>CUT 1.46 s</name>"
                   f"<in>{CUT_FRAME}</in><out>-1</out></marker>")

    # captions: one clip per caption, all cut from the one full-length overlay (timecode 00:00:00:00)
    if split_at:
        stem = caps_name[:-4] if caps_name.endswith(".mov") else caps_name
        parts = [("file-3", "masterclip-3", f"{stem}_part1.mov", 0, split_at),
                 ("file-5", "masterclip-5", f"{stem}_part2.mov", split_at, n)]
    else:
        parts = [("file-3", "masterclip-3", caps_name, 0, n)]
    caps = []
    for i, c in enumerate(chunks):
        a, b = rnd.chunk_frames(c)
        text = " ".join(w.text for w in c.words)
        fid, master, name, p0, p1 = next(p for p in parts if p[3] <= a < p[4])
        assert b < p1, f"caption {i + 1} spans the split at frame {p1}"
        caps.append(clipitem(f"clipitem-cap{i + 1:02d}", f"CAP {i + 1:02d} {text}", master, p1 - p0,
                             a, b + 1, a - p0, b + 1 - p0,
                             files.ref(fid, name, p1 - p0, p0, True, 0), alpha="straight"))
    vtracks.append(vtrack(caps))

    outputs = ("<outputs>"
               "<group><index>1</index><numchannels>1</numchannels><downmix>0</downmix>"
               "<channel><index>1</index></channel></group>"
               "<group><index>2</index><numchannels>1</numchannels><downmix>0</downmix>"
               "<channel><index>2</index></channel></group></outputs>")
    seq = ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n<xmeml version="4">'
           f'<sequence id="sequence-1"><uuid>{uuid.uuid5(uuid.NAMESPACE_URL, "css-reel-captions-burn" if fx else seq_name)}</uuid>'
           f"<duration>{n}</duration>{rate()}<name>{escape(seq_name)}</name>"
           "<media><video><format>" + video_chars() + "</format>"
           + "".join(vtracks) + "</video>"
           "<audio><numOutputChannels>2</numOutputChannels><format><samplecharacteristics>"
           "<depth>16</depth><samplerate>48000</samplerate></samplecharacteristics></format>"
           + outputs + "".join(atracks) + "</audio></media>"
           + timecode(0) + markers + "</sequence></xmeml>\n")
    return seq


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--root", default="C:/CSS_Reel", help="folder the delivery is unpacked to")
    ap.add_argument("--video", default=VIDEO_NAME, help="file name of the edit on V1/A1")
    ap.add_argument("--frames", type=int, default=SEQ_FRAMES)
    ap.add_argument("--data", default=None, help="captions JSON (default data/captions.json)")
    ap.add_argument("--captions-mov", default=CAPS_NAME)
    ap.add_argument("--name", default="CSS Reel - Captions + Film Burn (copy)", help="sequence name")
    ap.add_argument("--no-fx", action="store_true", help="captions only: no film burn, no SFX")
    ap.add_argument("--split-at", type=int, default=None, help="caption overlay split into _part1/_part2 here")
    a = ap.parse_args()
    xml = build(a.root, a.video, a.frames, a.data, a.captions_mov, a.name, not a.no_fx, a.split_at)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(xml)
    print("wrote", a.out)


if __name__ == "__main__":
    main()
