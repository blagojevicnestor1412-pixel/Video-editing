import numpy as np, subprocess, sys, json
from faster_whisper import WhisperModel
m=WhisperModel("small",device="cpu",compute_type="int8")
REF="Ma, samo gledam. Tako uvek počinje. Pet minuta kasnije već znaš cenu sledećeg motora, koliko ima kilometara i kome ćeš prvo da pošalješ oglas. A kad odlučiš da prodaš svoj? Samo izdiktiraš opis, a AI ti pomogne da sastaviš oglas. Motori, kvadovi, oprema i servisi. Sve na jednom mestu. KupiMotor. Preuzmi aplikaciju. Znamo da ćeš samo da gledaš."
import re
norm=lambda s: re.sub(r'[^a-zčćšđž ]','',s.lower()).split()
def wer(r,h):
    d=np.arange(len(h)+1)
    for i,rw in enumerate(r,1):
        p=d.copy(); d[0]=i
        for j,hw in enumerate(h,1): d[j]=min(p[j]+1,d[j-1]+1,p[j-1]+(rw!=hw))
    return d[-1]/len(r)
for f in sys.argv[1:]:
    raw=subprocess.run(['ffmpeg','-v','error','-i',f,'-ac','1','-ar','16000','-f','s16le','-'],capture_output=True).stdout
    a=np.frombuffer(raw,np.int16).astype(np.float32)/32768
    segs,_=m.transcribe(a,language="sr",word_timestamps=True)
    segs=list(segs); txt=" ".join(s.text for s in segs)
    # pitch estimate via autocorrelation on voiced frames
    f0=[]
    for i in range(0,len(a)-1024,800):
        x=a[i:i+1024]
        if np.sqrt((x**2).mean())<0.03: continue
        ac=np.correlate(x,x,'full')[1023:]; lo,hi=16000//300,16000//60
        k=lo+np.argmax(ac[lo:hi]); 
        if ac[k]>0.4*ac[0]: f0.append(16000/k)
    print(f"== {f}  WER={wer(norm(REF),norm(txt)):.2f}  medianF0={np.median(f0):.0f}Hz  dur={len(a)/16000:.1f}s\n{txt}\n")
    json.dump([{"text":s.text,"words":[{"w":w.word,"s":w.start,"e":w.end} for w in s.words]} for s in segs],open(f+'.words.json','w'),ensure_ascii=False,indent=1)
