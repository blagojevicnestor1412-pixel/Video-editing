import sys, numpy as np, cv2
S='/tmp/claude-0/s/478637036063/scratchpad/moto'
M=np.load(sys.argv[1]); frames=[int(x) for x in sys.argv[2].split(',')]; out=sys.argv[3]
tiles=[]
for i in frames:
    im=cv2.imread(f'{S}/fr/{i+1:03d}.png').astype(np.float32)
    b=M[i,0]>0; r=M[i,1]>0 if M.shape[1]>1 else np.zeros_like(b)
    ys,xs=np.nonzero(b|r)
    if len(xs)==0: x0,y0,x1,y1=0,0,512,910
    else: x0,y0,x1,y1=xs.min(),ys.min(),xs.max(),ys.max()
    p=25; x0=max(0,x0-p);y0=max(0,y0-p);x1=min(512,x1+p);y1=min(910,y1+p)
    ov=im.copy(); ov[b]=ov[b]*0.45+np.array([0,0,255])*0.55; ov[r]=ov[r]*0.5+np.array([255,80,0])*0.5
    # contour of bike
    cs,_=cv2.findContours(b.astype(np.uint8),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
    cv2.drawContours(ov,cs,-1,(0,255,255),1)
    a=np.hstack([im[y0:y1,x0:x1],ov[y0:y1,x0:x1]])
    s=300/a.shape[0]; a=cv2.resize(a,None,fx=s,fy=s)
    a=cv2.copyMakeBorder(np.clip(a,0,255).astype(np.uint8),0,0,0,max(0,600-a.shape[1]),cv2.BORDER_CONSTANT)[:, :600]
    cv2.putText(a,str(i),(5,20),0,0.6,(0,255,255),2); tiles.append(a)
while len(tiles)%3: tiles.append(np.zeros_like(tiles[0]))
rows=[np.hstack(tiles[j:j+3]) for j in range(0,len(tiles),3)]
cv2.imwrite(out,np.vstack(rows).astype(np.uint8))
