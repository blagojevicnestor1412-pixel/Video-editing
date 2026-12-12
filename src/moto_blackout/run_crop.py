import sys, json, os, numpy as np, cv2
from ultralytics.models.sam import SAM2VideoPredictor
S='/tmp/claude-0/s/478637036063/scratchpad/moto'
C=json.load(open(f'{S}/seg/crops.json')); U=C['U']; T=C['T']
K=int(sys.argv[1]); tag=sys.argv[2]
bike_p=json.loads(sys.argv[3]); rider_p=json.loads(sys.argv[4])
A=np.array(T[str(K)])
def tr(ps): return [[float(A[0,0]*x+A[0,2]), float(A[1,1]*y+A[1,2]), l] for x,y,l in ps]
bp, rp = tr(bike_p), tr(rider_p)
n=max(len(bp),len(rp)); bp+= [[0,0,-1]]*(n-len(bp)); rp+= [[0,0,-1]]*(n-len(rp))
pts=[[p[:2] for p in bp],[p[:2] for p in rp]]; lab=[[p[2] for p in bp],[p[2] for p in rp]]
k=U.index(K); res={}
kmax=U.index(int(sys.argv[5]))+1 if len(sys.argv)>5 else len(U)
for name, idx in (('fwd', list(range(k, kmax))), ('bwd', list(range(k, (U.index(int(sys.argv[6])) if len(sys.argv)>6 else 0)-1, -1)))):
    if len(idx)<2: continue
    vid=f'{S}/seg/c_{tag}_{name}.mp4'; lst=vid+'.txt'
    import subprocess
    pp=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1024x1024','-r','30','-i','-','-c:v','libx264','-crf','2','-pix_fmt','yuv444p',vid],stdin=subprocess.PIPE)
    for j in idx: pp.stdin.write(cv2.imread(f'{S}/crop/{j:03d}.png').tobytes())
    pp.stdin.close(); pp.wait(); print('frames', len(idx), flush=True)
    pr=SAM2VideoPredictor(overrides=dict(conf=0.25, task='segment', mode='predict', imgsz=1024, model='sam2.1_l.pt', save=False, verbose=False))
    for jj,r in enumerate(pr(source=vid, points=pts, labels=lab, stream=True)):
        m=np.zeros((2,1024,1024),np.uint8)
        if r.masks is not None:
            d=r.masks.data.cpu().numpy()
            for o in range(min(2,len(d))): m[o]=cv2.resize(d[o].astype(np.float32),(1024,1024))>0.5
        res[U[idx[jj]]]=m
    print(name,'done',flush=True)
np.savez_compressed(f'{S}/seg/crop_{tag}.npz', **{str(i):v for i,v in res.items()})
