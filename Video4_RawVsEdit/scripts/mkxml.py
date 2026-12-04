import json
from xml.sax.saxutils import escape
E=json.load(open('edl.json')); SF=30000/1001; QF=30000/1001; NF=866
R24='<rate><timebase>30</timebase><ntsc>TRUE</ntsc></rate>'; R30='<rate><timebase>30</timebase><ntsc>TRUE</ntsc></rate>'
def f24(t): return int(round(t*QF))
SRC='<file id="src"><name>Talking Head Video Raw.mp4</name><pathurl>Talking Head Video Raw.mp4</pathurl>'+R30+'<duration>1834</duration><media><video><samplecharacteristics><width>1280</width><height>720</height></samplecharacteristics></video><audio><channelcount>2</channelcount></audio></media></file>'
MST='<file id="master"><name>FINAL_EDIT_V1.mp4</name><pathurl>FINAL_EDIT_V1.mp4</pathurl>'+R24+f'<duration>{NF}</duration><media><video><samplecharacteristics><width>1080</width><height>1920</height></samplecharacteristics></video><audio><channelcount>2</channelcount></audio></media></file>'
MIX='<file id="mix"><name>FINAL_EDIT_V1_mix.wav</name><pathurl>FINAL_EDIT_V1_mix.wav</pathurl>'+R24+f'<duration>{NF}</duration><media><audio><samplecharacteristics><depth>16</depth><samplerate>48000</samplerate></samplecharacteristics><channelcount>2</channelcount></audio></media></file>'
def clip(cid,name,en,st,ed,i,o,file,rate=R30):
    return f'<clipitem id="{cid}"><name>{escape(name)}</name><enabled>{en}</enabled><duration>{ed-st}</duration>{rate}<start>{st}</start><end>{ed}</end><in>{i}</in><out>{o}</out>{file}</clipitem>'
v1=[];a1=[]
for k,s in enumerate(E):
    st,ed=f24(s['out_in']),f24(s['out_out']); i=int(round(s['src_in']*SF)); o=i+int(round((ed-st)*SF/QF))
    nm=f"TH_{k+1:02d}_{s['label']}"
    v1.append(clip(f'v1_{k}',nm,'TRUE',st,ed,i,o,SRC if k==0 else '<file id="src"/>'))
    a1.append(clip(f'a1_{k}',nm+'_dialog','FALSE',st,ed,i,o,'<file id="src"/>'))
v2=[clip('v2_0','MASTER_raw_vs_final_layout','TRUE',0,NF,0,NF,MST,R24)]
a2=[clip('a2_0','MIX_dialog_music_sfx','TRUE',0,NF,0,NF,MIX,R24)]
MK=[(0,'01 HOOK  12 months'),(1.37,'02 BOXES  12,000 counter'),(5.24,'03 CARDS  buy/resell'),(7.40,'04 SIX FIGURES coins'),(9.34,'05 BEST PART'),(10.28,'06 HOME island / pajamas cards'),(15.15,'07 DREAM'),(16.92,'08 HOWEVER'),(17.58,'09 SUNSHINE storm'),(20.55,'10 MORE ITEMS stack'),(22.32,'11 ISSUES tags'),(24.49,'12 GUESS WHAT'),(25.09,'13 100% MY FAULT'),(26.79,'14 NO SYSTEM checklist')]
mk=''.join(f'<marker><name>{escape(n)}</name><comment></comment><in>{f24(t)}</in><out>-1</out></marker>' for t,n in MK)
x=('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n<xmeml version="4"><sequence id="FINAL_EDIT_V1"><name>FINAL_EDIT_V1</name>'
 f'<duration>{NF}</duration>{R24}<media><video><format><samplecharacteristics>{R24}<width>1080</width><height>1920</height><pixelaspectratio>square</pixelaspectratio></samplecharacteristics></format>'
 f'<track>{"".join(v1)}</track><track>{"".join(v2)}</track></video><audio><track>{"".join(a1)}</track><track>{"".join(a2)}</track></audio></media>{mk}</sequence></xmeml>')
open('FINAL_EDIT_V1.xml','w').write(x)
import xml.dom.minidom; xml.dom.minidom.parseString(x.split('\n',2)[2]); print('xml ok', len(v1),'cuts')
