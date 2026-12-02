"""Build PORTFOLIO_SHOWREEL.xml — Final Cut Pro 7 XML (xmeml v4) that Adobe Premiere Pro imports as a
ready-made timeline:  File > Import > PORTFOLIO_SHOWREEL.xml

V1      : six scene clips (S1..S6), cut exactly on the music grid
A1/A2   : music stem (L/R)      A3/A4 : sound-design stem (L/R)      A5/A6 : ambience stem (L/R)
Markers : one per section + every hero hit, named and coloured.

Media paths are written relative to this XML's parent folder (the deliverable root).  If Premiere asks to
locate media, point it at one file in SCENES/ or AUDIO/ and it relinks the rest automatically.
"""
import os, sys, pathlib
from xml.sax.saxutils import escape

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '.').resolve()   # deliverable root
FPS, W, H = 30, 3840, 2160
TOTAL = 41 * FPS
SCENES = [('S1_HOOK', 0, 3), ('S2_MOTION_GRAPHICS', 3, 10), ('S3_STORYTELLING', 10, 17),
          ('S4_PREMIUM', 17, 25), ('S5_RHYTHM', 25, 33), ('S6_OUTRO', 33, 41)]
STEMS = ['music', 'sfx', 'ambience']
MARKERS = [(0.5, 'ATTENTION — impact'), (1.0, 'IS — cut'), (1.5, 'EVERYTHING — boom'), (3.0, 'S2 · DESIGN IN MOTION'),
           (6.0, 'Dashboard build'), (10.0, 'S3 · EVERY FRAME HAS A PURPOSE'), (12.05, 'Speed ramp — slow-mo'),
           (10.15, 'Grade split LOG/GRADED'), (15.65, 'Eclipse flare'), (17.0, 'S4 · PREMIUM — torus match cut'),
           (18.6, 'Fly-through → APPS'), (21.8, 'PRODUCTS — metal card'), (23.5, 'Portfolio wall'),
           (25.0, 'S5 · RHYTHM & IMPACT'), (26.5, 'PRECISION.'), (28.5, 'CREATIVITY.'), (30.5, 'IMPACT.'),
           (32.5, 'Dramatic pause'), (33.0, 'S6 · OUTRO'), (36.05, "LET'S CREATE SOMETHING DIFFERENT."), (39.35, 'End mark')]


def url(p):
    return 'file://localhost' + pathlib.Path(p).resolve().as_posix().replace(' ', '%20')


def rate():
    return '<rate><timebase>30</timebase><ntsc>FALSE</ntsc></rate>'


def file_el(fid, path, dur, video=True, audio_ch=2):
    media = ''
    if video:
        media += f'<video><samplecharacteristics>{rate()}<width>{W}</width><height>{H}</height><anamorphic>FALSE</anamorphic><pixelaspectratio>square</pixelaspectratio><fielddominance>none</fielddominance></samplecharacteristics></video>'
    if audio_ch:
        media += f'<audio><samplecharacteristics><depth>32</depth><samplerate>48000</samplerate></samplecharacteristics><channelcount>{audio_ch}</channelcount></audio>'
    return (f'<file id="{fid}"><name>{escape(os.path.basename(path))}</name><pathurl>{url(path)}</pathurl>{rate()}'
            f'<duration>{dur}</duration><timecode>{rate()}<string>00:00:00:00</string><frame>0</frame><displayformat>NDF</displayformat></timecode>'
            f'<media>{media}</media></file>')


def build():
    seen = set()

    def fref(fid, path, dur, video, ch):
        if fid in seen:
            return f'<file id="{fid}"/>'
        seen.add(fid)
        return file_el(fid, path, dur, video, ch)

    v1 = []
    for i, (sid, a, b) in enumerate(SCENES):
        s, e = a * FPS, b * FPS
        path = ROOT / 'SCENES' / f'{sid}.mp4'
        v1.append(f'<clipitem id="clip-{sid}"><name>{sid}</name><enabled>TRUE</enabled><duration>{e - s}</duration>{rate()}'
                  f'<start>{s}</start><end>{e}</end><in>0</in><out>{e - s}</out>{fref("file-" + sid, path, e - s, True, 0)}'
                  f'<labels><label2>{["Violet", "Iris", "Caribbean", "Mango", "Rose", "Lavender"][i]}</label2></labels></clipitem>')
    vtrack = '<track>' + ''.join(v1) + '<enabled>TRUE</enabled><locked>FALSE</locked></track>'
    atracks = []
    for stem in STEMS:
        path = ROOT / 'AUDIO' / f'PORTFOLIO_SHOWREEL_{stem}.wav'
        fid = f'file-{stem}'
        for ch in (1, 2):
            ci = (f'<clipitem id="clip-{stem}-{ch}"><name>PORTFOLIO_SHOWREEL_{stem}.wav</name><enabled>TRUE</enabled><duration>{TOTAL}</duration>{rate()}'
                  f'<start>0</start><end>{TOTAL}</end><in>0</in><out>{TOTAL}</out>{fref(fid, path, TOTAL, False, 2)}'
                  f'<sourcetrack><mediatype>audio</mediatype><trackindex>{ch}</trackindex></sourcetrack>'
                  f'<labels><label2>{"Forest" if stem == "music" else "Cerulean" if stem == "sfx" else "Tan"}</label2></labels></clipitem>')
            atracks.append(f'<track>{ci}<enabled>TRUE</enabled><locked>FALSE</locked><outputchannelindex>{ch}</outputchannelindex></track>')
    markers = ''.join(f'<marker><name>{escape(n)}</name><comment>{escape(n)}</comment><in>{round(t * FPS)}</in><out>-1</out></marker>' for t, n in MARKERS)
    seq = (f'<sequence id="sequence-1"><name>PORTFOLIO_SHOWREEL</name><duration>{TOTAL}</duration>{rate()}'
           f'<timecode>{rate()}<string>00:00:00:00</string><frame>0</frame><displayformat>NDF</displayformat></timecode>'
           f'<media><video><format><samplecharacteristics>{rate()}<width>{W}</width><height>{H}</height><anamorphic>FALSE</anamorphic>'
           f'<pixelaspectratio>square</pixelaspectratio><fielddominance>none</fielddominance><colordepth>24</colordepth></samplecharacteristics></format>{vtrack}</video>'
           f'<audio><numOutputChannels>2</numOutputChannels><format><samplecharacteristics><depth>16</depth><samplerate>48000</samplerate></samplecharacteristics></format>'
           f'{"".join(atracks)}</audio></media>{markers}</sequence>')
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n<xmeml version="4">{seq}</xmeml>\n'


if __name__ == '__main__':
    out = ROOT / 'PREMIERE' / 'PORTFOLIO_SHOWREEL.xml'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build())
    import xml.dom.minidom
    xml.dom.minidom.parse(str(out))  # validate
    print('wrote', out)
