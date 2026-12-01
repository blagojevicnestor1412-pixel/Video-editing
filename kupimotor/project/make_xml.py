"""Premiere Pro (FCP7 XML): 1080x1920 @ 60 fps. V1 rendered picture, A1 VO, A2 music, A3 SFX, markers per VO line."""
import os
from xml.sax.saxutils import escape
from timing import *
EX = '/home/user/Video-editing/kupimotor/'
R = FPS; F = lambda s: int(round(s * R)); END = F(DURATION)
def fref(i, path, video):
    med = '<video><samplecharacteristics><width>1080</width><height>1920</height></samplecharacteristics></video>' if video else '<audio><samplecharacteristics><samplerate>48000</samplerate><depth>16</depth></samplecharacteristics><channelcount>2</channelcount></audio>'
    return f'<file id="f{i}"><name>{escape(os.path.basename(path))}</name><pathurl>file://localhost{escape(path)}</pathurl><rate><timebase>{R}</timebase><ntsc>FALSE</ntsc></rate><duration>{END}</duration><media>{med}</media></file>'
def item(i, name, path, video):
    return f'<track><clipitem id="c{i}"><name>{escape(name)}</name><enabled>TRUE</enabled><rate><timebase>{R}</timebase><ntsc>FALSE</ntsc></rate><start>0</start><end>{END}</end><in>0</in><out>{END}</out>{fref(i, path, video)}</clipitem></track>'
marks = ''.join(f'<marker><name>{escape(k)}</name><comment></comment><in>{F(v)}</in><out>-1</out></marker>' for k, v in CUE.items())
xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE xmeml>
<xmeml version="4"><sequence id="s1"><name>KupiMotor - Ma samo gledam - 9x16 60p</name><duration>{END}</duration><rate><timebase>{R}</timebase><ntsc>FALSE</ntsc></rate>{marks}
<media><video><format><samplecharacteristics><rate><timebase>{R}</timebase><ntsc>FALSE</ntsc></rate><width>1080</width><height>1920</height><pixelaspectratio>square</pixelaspectratio></samplecharacteristics></format>
{item(1, 'PICTURE (rendered motion graphics)', EX + 'project/render/picture_only.mp4', True)}</video>
<audio>{item(2, 'VO - Marcus (ElevenLabs via Higgsfield)', EX + 'project/stems/voiceover.wav', False)}{item(3, 'MUSIC - original score', EX + 'project/stems/music.wav', False)}{item(4, 'SFX - original', EX + 'project/stems/sfx.wav', False)}</audio></media></sequence></xmeml>'''
open(EX + 'export/KupiMotor_premiere_timeline.xml', 'w').write(xml)
import xml.etree.ElementTree as ET; ET.parse(EX + 'export/KupiMotor_premiere_timeline.xml'); print('xml ok')
