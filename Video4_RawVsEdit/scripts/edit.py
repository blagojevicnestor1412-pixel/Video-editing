import json,numpy as np,subprocess
FPS=30000/1001
EDL_RAW=[(0.70,2.10,'months',.05),(2.27,6.14,'purchased',.03),(6.44,10.50,'resold',.05),(10.80,11.66,'bestpart',.04),
 (12.06,16.86,'home',.05),(19.14,20.90,'dream',.04),(22.56,23.16,'however',.03),(25.36,28.28,'sunshine',.03),
 (41.04,42.80,'moreitems',.02),(44.56,46.64,'moreissues',.04),(46.86,47.44,'guess',.02),
 (47.80,49.48,'fault',.04),(49.80,51.21,'nosystem',.015)]
a=subprocess.run(['ffmpeg','-v','error','-i','src.mp4','-ac','1','-ar','48000','-f','f32le','-'],capture_output=True).stdout
A=np.frombuffer(a,np.float32); SR=48000; win=int(0.01*SR)
env=np.sqrt(np.convolve(A**2,np.ones(win)/win,'same'))
def snap(t,r):
    i0,i1=max(int((t-r)*SR),0),min(int((t+r)*SR),len(env)-1); return (i0+np.argmin(env[i0:i1]))/SR
out=[];t=0
for s,e,l,r in EDL_RAW:
    s2=snap(s,r); e2=snap(e,r)
    d=round((e2-s2)*FPS)/FPS          # integer number of output frames
    out.append(dict(src_in=s2,src_out=s2+d,label=l,out_in=t,out_out=t+d)); t+=d
json.dump(out,open('edl.json','w'),indent=1)
W=json.load(open('words.json')); wo=[]
for i,w in enumerate(W):
    mid=(w['s']+w['e'])/2
    for seg in out:
        if seg['src_in']-0.03<=mid<=seg['src_out']+0.03:
            off=seg['out_in']-seg['src_in']
            wo.append(dict(i=i,w=w['w'].strip(),s=round(max(w['s'],seg['src_in'])+off,3),e=round(min(w['e'],seg['src_out'])+off,3),seg=seg['label'])); break
json.dump(wo,open('words_out.json','w'),ensure_ascii=False)
print('total',round(t,3),'frames',round(t*FPS))
for seg in out: print(f"{seg['label']:11s} src {seg['src_in']:6.2f}-{seg['src_out']:6.2f} out {seg['out_in']:6.2f}-{seg['out_out']:6.2f}")
print(' '.join(f"{w['w']}@{w['s']:.2f}" for w in wo))
