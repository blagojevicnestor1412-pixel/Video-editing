"""Premiere Pro / FCP7 XML: 1080x1920 25fps sequence. V1 source cuts (editable), V2 finished composite,
A1 dialogue cuts from source, A2 score, A3 SFX."""
import json, os, subprocess
from xml.sax.saxutils import escape
from design import *
ROOT='/home/user/Video-editing'; SRC=open('edl.py').read().split("SRC='")[1].split("'")[0]
def dur(p): return float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',p],capture_output=True,text=True).stdout)
R=25; F=lambda s:int(round(s*R))
files={}
def fileref(key,path,w=None,h=None,video=True,audio=True):
    if key in files: return f'<file id="{key}"/>'
    files[key]=1; d=F(dur(path))
    m=''
    if video: m+=f'<video><samplecharacteristics><width>{w}</width><height>{h}</height></samplecharacteristics></video>'
    if audio: m+='<audio><samplecharacteristics><samplerate>48000</samplerate><depth>16</depth></samplecharacteristics><channelcount>2</channelcount></audio>'
    return f'<file id="{key}"><name>{escape(os.path.basename(path))}</name><pathurl>file://localhost{escape(path)}</pathurl><rate><timebase>{R}</timebase><ntsc>FALSE</ntsc></rate><duration>{d}</duration><media>{m}</media></file>'
def item(i,name,start,end,inn,out,fref,extra=''):
    return f'<clipitem id="ci{i}"><name>{escape(name)}</name><enabled>TRUE</enabled><rate><timebase>{R}</timebase><ntsc>FALSE</ntsc></rate><start>{start}</start><end>{end}</end><in>{inn}</in><out>{out}</out>{fref}{extra}</clipitem>'
scale='<filter><effect><name>Basic Motion</name><effectid>basic</effectid><effectcategory>motion</effectcategory><effecttype>motion</effecttype><mediatype>video</mediatype><parameter><parameterid>scale</parameterid><name>Scale</name><value>150</value></parameter></effect></filter>'
v1=[];a1=[];n=0
for c in CLIPS:
    s,e=F(c['o0']),F(c['o1']); i0=F(c['a']); i1=i0+(e-s)
    n+=1; v1.append(item(n,c['id'],s,e,i0,i1,fileref('src',SRC,1280,720),scale))
    if c['audio']: n+=1; a1.append(item(n,c['id'],s,e,i0,i1,fileref('src',SRC,1280,720)))
END_F=F(TOTAL)
fin=ROOT+'/edit/video_only.mp4'
n+=1; v2=[item(n,'FINAL composite (graphics + grade)',0,END_F,0,END_F,fileref('comp',fin,1080,1920,audio=False))]
n+=1; a2=[item(n,'Score (original)',0,END_F,0,END_F,fileref('music',ROOT+'/edit/music.wav',video=False))]
n+=1; a3=[item(n,'SFX',0,END_F,0,END_F,fileref('sfx',ROOT+'/edit/sfx.wav',video=False))]
markers=''.join(f'<marker><name>{k}</name><comment></comment><in>{F(v)}</in><out>-1</out></marker>' for k,v in EV.items())
trk=lambda items:'<track>'+''.join(items)+'</track>'
xml=f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE xmeml>
<xmeml version="4"><sequence id="seq1"><name>57 Years Apart - 9x16 Edit (Claude)</name><duration>{END_F}</duration>
<rate><timebase>{R}</timebase><ntsc>FALSE</ntsc></rate>{markers}
<media><video><format><samplecharacteristics><rate><timebase>{R}</timebase><ntsc>FALSE</ntsc></rate><width>1080</width><height>1920</height><pixelaspectratio>square</pixelaspectratio></samplecharacteristics></format>
{trk(v1)}{trk(v2)}</video>
<audio>{trk(a1)}{trk(a2)}{trk(a3)}</audio></media></sequence></xmeml>'''
open('57_Years_Apart_9x16_claude.xml','w').write(xml)
import xml.etree.ElementTree as ET; ET.parse('57_Years_Apart_9x16_claude.xml'); print('xml ok', len(v1),'cuts')
