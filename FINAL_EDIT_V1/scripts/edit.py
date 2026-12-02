import json,numpy as np,wave,subprocess
FPS=30000/1001
# (src_in, src_out, label)
EDL_RAW=[
 (18.66,20.52,'hook'),
 (0.42,1.64,'welcome'),
 (1.78,5.27,'about'),
 (7.38,8.40,'name'),
 (8.56,9.36,'host'),
 (11.00,16.10,'curious'),
 (16.44,17.22,'start'),
 (17.24,18.48,'tellsme'),
 (20.77,22.46,'likehelp'),
 (22.64,24.78,'results'),
 (24.92,26.50,'performance'),
 (26.58,27.97,'health'),
 (27.98,28.89,'relations'),
 (29.86,33.05,'finale'),
]
# load audio for energy snapping
a=subprocess.run(['ffmpeg','-v','error','-i','src.mp4','-ac','1','-ar','48000','-f','f32le','-'],capture_output=True).stdout
A=np.frombuffer(a,np.float32)
SR=48000
win=int(0.01*SR)
env=np.sqrt(np.convolve(A**2,np.ones(win)/win,'same'))
def snap(t,r=0.05):
    i0,i1=int((t-r)*SR),int((t+r)*SR)
    i0=max(i0,0); i1=min(i1,len(env)-1)
    return (i0+np.argmin(env[i0:i1]))/SR
EDL=[]
for s,e,l in EDL_RAW:
    s2,e2=snap(s),snap(e)
    # quantize to frames
    s2=round(s2*FPS)/FPS; e2=round(e2*FPS)/FPS
    EDL.append((s2,e2,l))
out=[];t=0
for s,e,l in EDL:
    out.append(dict(src_in=s,src_out=e,label=l,out_in=t,out_out=t+(e-s)))
    t+=e-s
json.dump(out,open('edl.json','w'),indent=1)
W=json.load(open('words_med.json'))
wo=[]
for i,w in enumerate(W):
    mid=(w['s']+w['e'])/2
    for seg in out:
        if seg['src_in']-0.03<=mid<=seg['src_out']+0.03:
            off=seg['out_in']-seg['src_in']
            wo.append(dict(i=i,w=w['w'].strip(),s=round(max(w['s'],seg['src_in'])+off,3),e=round(min(w['e'],seg['src_out'])+off,3),seg=seg['label']))
            break
json.dump(wo,open('words_out.json','w'),indent=0,ensure_ascii=False)
print('total',round(t,2))
for seg in out: print(f"{seg['label']:12s} src {seg['src_in']:6.2f}-{seg['src_out']:6.2f}  out {seg['out_in']:6.2f}-{seg['out_out']:6.2f}")
print(' '.join(f"{w['w']}@{w['s']:.2f}" for w in wo))
