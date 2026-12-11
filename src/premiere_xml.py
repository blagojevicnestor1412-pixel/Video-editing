"""Build a Final Cut Pro 7 XML (xmeml v4) for Premiere from an exported
layers folder (cinematic.py --layers DIR) plus audio stems.

    python3 src/premiere_xml.py DIR [SEQUENCE_NAME]

DIR must hold layers.json, media/ (video layers) and the WAV stems in
media/ (A1_music.wav, A2_sfx.wav, A3_typing.wav). Paths in the XML are
relative to DIR, so keep the folder together.
"""
import json, os, sys, subprocess
from urllib.parse import quote
from xml.sax.saxutils import escape

LABELS = {'V1': 'Footage (graded, effects baked)', 'V2': 'Name title (behind athlete)',
          'V3': 'Letterbox bars', 'V4': 'Captions A', 'V5': 'Captions B (typed)', 'V6': 'End card'}


def rate(fps):
    return f'<rate><timebase>{fps}</timebase><ntsc>FALSE</ntsc></rate>'


def file_el(fid, fn, frames, fps, W, H, video=True, alpha=False, audio_ch=0, sr=48000):
    url = 'media/' + quote(fn)
    media = ''
    if video:
        media += (f'<video><samplecharacteristics>{rate(fps)}<width>{W}</width><height>{H}</height>'
                  f'<anamorphic>FALSE</anamorphic><pixelaspectratio>square</pixelaspectratio>'
                  f'<fielddominance>none</fielddominance></samplecharacteristics></video>')
    if audio_ch:
        media += (f'<audio><samplecharacteristics><depth>32</depth><samplerate>{sr}</samplerate>'
                  f'</samplecharacteristics><channelcount>{audio_ch}</channelcount></audio>')
    return (f'<file id="{fid}"><name>{escape(fn)}</name><pathurl>{url}</pathurl>{rate(fps)}'
            f'<duration>{frames}</duration><media>{media}</media></file>')


def clipitem(cid, name, fid, fel, start, frames, fps, alpha=False, audio=False, track_ix=1):
    body = (f'<clipitem id="{cid}"><name>{escape(name)}</name><enabled>TRUE</enabled>'
            f'<duration>{frames}</duration>{rate(fps)}<start>{start}</start><end>{start + frames}</end>'
            f'<in>0</in><out>{frames}</out>')
    body += fel
    if alpha:
        body += '<alphatype>straight</alphatype>'
    if audio:
        body += (f'<sourcetrack><mediatype>audio</mediatype><trackindex>{track_ix}</trackindex></sourcetrack>')
    return body + '</clipitem>'


def main(d, seq_name):
    L = json.load(open(os.path.join(d, 'layers.json')))
    fps, W, H, total = L['fps'], L['width'], L['height'], L['frames']
    tracks = {}
    n = 0
    for it in L['items']:
        n += 1
        alpha = it['file'].endswith('.mov')
        fel = file_el(f'file-{n}', it['file'], it['frames'], fps, W, H, alpha=alpha)
        tracks.setdefault(it['track'], []).append(
            clipitem(f'clip-{n}', it['name'], f'file-{n}', fel, it['start'], it['frames'], fps, alpha=alpha))
    vxml = ''
    for tk in sorted(tracks):
        vxml += '<track>' + ''.join(tracks[tk]) + '<enabled>TRUE</enabled><locked>FALSE</locked></track>'
    axml = ''
    audio = L.get('audio') or [dict(name=st[:-4], track=st[:2], file=st, start=0, frames=total)
                                for st in ('A1_music.wav', 'A2_sfx.wav', 'A3_typing.wav')]
    atracks = {}
    for it in audio:
        p = os.path.join(d, 'media', it['file'])
        info = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=sample_rate,channels',
                               '-of', 'json', p], capture_output=True, text=True).stdout
        st = json.loads(info)['streams'][0]
        n += 1
        fel = file_el(f'file-{n}', it['file'], it['frames'], fps, W, H, video=False,
                      audio_ch=int(st['channels']), sr=int(st['sample_rate']))
        atracks.setdefault(it['track'], []).append((n, it, fel))
    for pi, tk in enumerate(sorted(atracks)):
        # Premiere pairs the two channels of a stereo file as L/R tracks
        for ch in (1, 2):
            items = ''
            for ci_, (n_, it, fel) in enumerate(atracks[tk]):
                links = ''.join(f'<link><linkclipref>clip-{n_}-{c}</linkclipref><mediatype>audio</mediatype>'
                                f'<trackindex>{2 * pi + c}</trackindex><clipindex>{ci_ + 1}</clipindex></link>'
                                for c in (1, 2))
                ci = clipitem(f'clip-{n_}-{ch}', it['name'], f'file-{n_}',
                              fel if ch == 1 else f'<file id="file-{n_}"/>', it['start'], it['frames'], fps,
                              audio=True, track_ix=ch)
                items += ci[:-len('</clipitem>')] + links + '</clipitem>'
            axml += (f'<track currentExplodedTrackIndex="{ch - 1}" totalExplodedTrackCount="2" '
                     f'premiereTrackType="Stereo">{items}<enabled>TRUE</enabled><locked>FALSE</locked>'
                     f'<outputchannelindex>{ch}</outputchannelindex></track>')
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n<xmeml version="4">'
           f'<sequence id="sequence-1"><name>{escape(seq_name)}</name><duration>{total}</duration>{rate(fps)}'
           '<timecode><rate><timebase>50</timebase><ntsc>FALSE</ntsc></rate><string>00:00:00:00</string>'
           '<frame>0</frame><displayformat>NDF</displayformat></timecode>'
           '<media><video><format><samplecharacteristics>'
           f'{rate(fps)}<width>{W}</width><height>{H}</height><anamorphic>FALSE</anamorphic>'
           '<pixelaspectratio>square</pixelaspectratio><fielddominance>none</fielddominance>'
           '</samplecharacteristics></format>' + vxml + '</video>'
           '<audio><numOutputChannels>2</numOutputChannels><format><samplecharacteristics>'
           '<depth>24</depth><samplerate>48000</samplerate></samplecharacteristics></format>'
           + axml + '</audio></media></sequence></xmeml>\n')
    out = os.path.join(d, f'{seq_name}.xml')
    open(out, 'w').write(xml)
    import xml.dom.minidom
    xml.dom.minidom.parse(out)
    print('wrote', out, 'video tracks', len(tracks), 'clips', len(L['items']))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else 'Cinematic intro - layers')
