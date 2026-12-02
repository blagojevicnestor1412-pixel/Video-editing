import json,numpy as np,subprocess
FPS=30000/1001
EDL_RAW=[(0.72,2.12,'months'),(2.26,6.16,'purchased'),(6.42,10.46,'resold'),(10.78,11.74,'bestpart'),
 (12.04,16.90,'home'),(17.12,18.88,'choice'),(19.18,20.84,'dream'),(21.46,22.48,'forme'),(22.58,23.18,'however'),
 (25.34,28.28,'sunshine'),(28.28,33.10,'gratifying'),(33.44,40.44,'obstacles'),(41.06,44.30,'moreitems'),
 (44.56,46.62,'moreissues'),(46.88,47.52,'guess'),(47.86,49.42,'fault'),(49.86,55.24,'nosystem'),(55.66,60.88,'track')]
a=subprocess.run(['ffmpeg','-v','error','-i','src.mp4','-ac','1','-ar','48000','-f','f32le','-'],capture_output=True).stdout
A=np.frombuffer(a,np.float32); SR=48000; win=int(0.01*SR)
env=np.sqrt(np.convolve(A**2,np.ones(win)/win,'same'))
def snap(t,r=0.05):
    i0,i1=max(int((t-r)*SR),0),min(int((t+r)*SR),len(env)-1); return (i0+np.argmin(env[i0:i1]))/SR
out=[];t=0
for s,e,l in EDL_RAW:
    s2=round(snap(s)*FPS)/FPS; e2=round(snap(e)*FPS)/FPS
    out.append(dict(src_in=s2,src_out=e2,label=l,out_in=t,out_out=t+e2-s2)); t+=e2-s2
json.dump(out,open('edl.json','w'),indent=1)
W=json.load(open('words.json')); wo=[]
for i,w in enumerate(W):
    mid=(w['s']+w['e'])/2
    for seg in out:
        if seg['src_in']-0.03<=mid<=seg['src_out']+0.03:
            off=seg['out_in']-seg['src_in']
            wo.append(dict(i=i,w=w['w'].strip(),s=round(max(w['s'],seg['src_in'])+off,3),e=round(min(w['e'],seg['src_out'])+off,3),seg=seg['label'])); break
json.dump(wo,open('words_out.json','w'),ensure_ascii=False)
print('total',round(t,2))
for seg in out: print(f"{seg['label']:11s} src {seg['src_in']:6.2f}-{seg['src_out']:6.2f} out {seg['out_in']:6.2f}-{seg['out_out']:6.2f}")
print(' '.join(f"{w['w']}@{w['s']:.2f}" for w in wo))
