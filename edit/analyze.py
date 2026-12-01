import cv2,json,numpy as np
exec(open('edl.py').read())
cap=cv2.VideoCapture(SRC)
fc=cv2.CascadeClassifier(cv2.data.haarcascades+'haarcascade_frontalface_default.xml')
pc=cv2.CascadeClassifier(cv2.data.haarcascades+'haarcascade_profileface.xml')
out={}
for cid,a,b,_ in EDL:
    bounds=[a]+[c for c in CUTS if a+0.04<c<b-0.04]+[b]
    segs=[]
    for s0,s1 in zip(bounds[:-1],bounds[1:]):
        xs=[];hs=[];ys=[];n=0
        for t in np.arange(s0+0.08,s1-0.04,0.2):
            cap.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,f=cap.read()
            if not ok: continue
            g=cv2.cvtColor(f,cv2.COLOR_BGR2GRAY)
            fs=list(fc.detectMultiScale(g,1.1,6,minSize=(40,40)))
            if not fs:
                fs=list(pc.detectMultiScale(g,1.1,6,minSize=(40,40)))+[(1280-x-w,y,w,h) for x,y,w,h in pc.detectMultiScale(cv2.flip(g,1),1.1,6,minSize=(40,40))]
            n+=1
            if fs:
                x,y,w,h=max(fs,key=lambda r:r[2]*r[3]); xs.append(x+w/2);ys.append(y+h/2);hs.append(h)
        fh=float(np.median(hs)) if hs else 0
        lay='mcu' if fh>=95 else 'wide'
        segs.append(dict(t0=s0,t1=s1,layout=lay,cx=float(np.median(xs)) if xs else 640,cy=float(np.median(ys)) if ys else 300,fh=fh,hits=f"{len(hs)}/{n}"))
    out[cid]=segs
    for s in segs: print(cid,f"{s['t0']:.2f}-{s['t1']:.2f}",s['layout'],int(s['cx']),int(s['cy']),int(s['fh']),s['hits'])
json.dump(out,open('shots.json','w'),indent=1)
