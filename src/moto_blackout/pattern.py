"""Clean optical-illusion frames from the reference screen recording:
crop the pattern field (no borders/overlays) and remove the red fixation
dot by copying each covered pixel from the same ray, whole stripe periods
further out (the pattern is periodic along every ray from the centre)."""
import numpy as np, cv2, subprocess, sys
S='/tmp/claude-0/s/478637036063/scratchpad/moto'
T0=float(sys.argv[1]) if len(sys.argv)>1 else 10.0
N=88
X0,Y0,PW,PH=120,2,1040,580
r=subprocess.run(['ffmpeg','-v','error','-ss',f'{T0}','-i',f'{S}/ill/ref2.mp4','-frames:v',str(2*N+60),
                  '-vf',f'crop={PW}:{PH}:{X0}:{Y0},scale=in_color_matrix=bt709:in_range=pc:out_range=pc','-f','rawvideo','-pix_fmt','bgr24','-'],capture_output=True).stdout
F60=np.frombuffer(r,np.uint8).reshape(-1,PH,PW,3)
# the screen recording has uneven frame pacing: measure the stripe phase of
# every 60 fps frame and pick, for each output frame, the one closest to an
# evenly advancing phase
def prof(f): g=cv2.cvtColor(f,cv2.COLOR_BGR2GRAY)[278,560:900].astype(float); return g-g.mean()
pos=[0.0]
for j in range(1,len(F60)):
    a,b=prof(F60[j-1]),prof(F60[j])
    pos.append(pos[-1]+max(range(-29,30),key=lambda s_: np.dot(a[40:-40],np.roll(b,s_)[40:-40])))
pos=np.array(pos); step=(pos[-1]-pos[0])/(len(pos)-1)*2
sel=[int(np.argmin(np.abs(pos-(pos[0]+step*k)))) for k in range(N)]
print('step/frame', round(step,2), 'max phase error', round(max(abs(pos[sel[k]]-(pos[0]+step*k)) for k in range(N)),1))
F=F60[sel].copy()
# dot centre: red pixels
hsv=cv2.cvtColor(F[0],cv2.COLOR_BGR2HSV)
red=((hsv[...,0]<8)|(hsv[...,0]>172))&(hsv[...,1]>150)&(hsv[...,2]>120)
win=np.zeros_like(red); win[278-60:278+60,519-60:519+60]=True
ys,xs=np.nonzero(red&win); cx,cy=xs.mean(),ys.mean()
R=float(np.sqrt(((xs-cx)**2+(ys-cy)**2).max()))+5
print('dot', round(cx,1), round(cy,1), 'radius', round(R,1))
# radial period per direction (median over frames)
angs=np.linspace(0,2*np.pi,360,endpoint=False)
per=np.zeros(360)
rr=np.arange(R+5,R+5+200)
for j,a in enumerate(angs):
    vals=[]
    for f in F[::11]:
        g=cv2.cvtColor(f,cv2.COLOR_BGR2GRAY).astype(np.float32)
        px=cx+rr*np.cos(a); py=cy+rr*np.sin(a)
        ok=(px>=0)&(px<PW-1)&(py>=0)&(py<PH-1)
        if ok.sum()<120: continue
        p=cv2.remap(g,px[ok].astype(np.float32).reshape(1,-1),py[ok].astype(np.float32).reshape(1,-1),cv2.INTER_LINEAR).ravel()
        p=p-p.mean(); ac=np.correlate(p,p,'full')[len(p)-1:]
        vals.append(np.argmax(ac[8:120])+8)
    per[j]=np.median(vals)
per=np.round(cv2.GaussianBlur(per.reshape(1,-1).astype(np.float32),(1,9),2,borderType=cv2.BORDER_WRAP).ravel(),2)
print('period range', per.min(), per.max())
yy,xx=np.mgrid[0:PH,0:PW].astype(np.float32)
dx,dy=xx-cx,yy-cy; rad=np.hypot(dx,dy); th=np.arctan2(dy,dx)%(2*np.pi)
P=np.interp(th, angs, per, period=2*np.pi).astype(np.float32)
k=np.ceil((R+2-rad)/P).clip(0,None)
mapx=(cx+dx*(1+k*P/np.maximum(rad,1e-3))).astype(np.float32); mapy=(cy+dy*(1+k*P/np.maximum(rad,1e-3))).astype(np.float32)
inside=(rad<R+2)
w=np.clip((R+2-rad)/3,0,1)[...,None]   # soft seam
out=[]
for f in F:
    src=cv2.remap(f,mapx,mapy,cv2.INTER_LINEAR)
    o=f.astype(np.float32)*(1-w)+src.astype(np.float32)*w
    out.append(np.clip(o,0,255).astype(np.uint8))
out=np.array(out)
np.save(f'{S}/ill/pattern.npy',out)
cv2.imwrite(f'{S}/ill/clean0.png',np.hstack([F[0][int(cy)-120:int(cy)+120,int(cx)-120:int(cx)+120],out[0][int(cy)-120:int(cy)+120,int(cx)-120:int(cx)+120]]))
