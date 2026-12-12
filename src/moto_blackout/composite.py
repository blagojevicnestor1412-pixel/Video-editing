"""Build the final bike alpha per frame from the zoomed SAM2 tracks and
composite a near-black fill. Usage: composite.py TAG [--out file.mp4] [--alpha]"""
import sys, json, numpy as np, cv2, subprocess, os
S='/tmp/claude-0/s/478637036063/scratchpad/moto'
tag=sys.argv[1]
C=json.load(open(f'{S}/seg/crops.json')); U=C['U']; T=C['T']; dup=set(C['dup'])
tags=tag.split(',')
Z=np.load(f'{S}/seg/crop_{tags[0]}.npz')
extra=[]
for t_ in tags[1:]:
    nm,rg=t_.split(':'); a_,b_=map(int,rg.split('-'))
    extra.append((np.load(f'{S}/seg/crop_{nm}.npz'),a_,b_))
fix={}
if os.path.exists(f'{S}/seg/fix_{tag}.npz'):
    F=np.load(f'{S}/seg/fix_{tag}.npz'); fix={int(k):F[k] for k in F.files}
H,W=910,512
f=[cv2.imread(f'{S}/fr/{i+1:03d}.png') for i in range(88)]
def back(m, i):
    A=np.array(T[str(i)]); Ai=cv2.invertAffineTransform(A)
    return cv2.warpAffine(m.astype(np.float32),Ai,(W,H),flags=cv2.INTER_LINEAR)
bike={}; rider={}
for i in range(88):
    if str(i) in Z.files and i not in dup:
        m=Z[str(i)]
        b=back(m[0],i); r=back(m[1],i)
        for Z2,a_,b_ in extra:
            if a_<=i<=b_ and str(i) in Z2.files:
                m2=Z2[str(i)]; b=np.maximum(b,back(m2[0],i)); r=np.maximum(r,back(m2[1],i))
        if i in fix: b=fix[i].astype(np.float32)/255 if fix[i].dtype==np.uint8 and fix[i].max()>1 else fix[i].astype(np.float32)
        bike[i]=b; rider[i]=r
    elif i in dup and i-1 in bike:
        bike[i]=bike[i-1]; rider[i]=rider[i-1]
    else:
        bike[i]=np.zeros((H,W),np.float32); rider[i]=np.zeros((H,W),np.float32)
gray=[cv2.cvtColor(x,cv2.COLOR_BGR2GRAY) for x in f]
dis=cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
alpha=[]
for i in range(88):
    bd=cv2.dilate(bike[i],np.ones((3,3),np.uint8))          # cover the outer edge pixel
    rr=rider[i]
    if os.path.exists(f'{S}/seg/fix/r{i}.png'):
        rr=np.maximum(rr,cv2.imread(f'{S}/seg/fix/r{i}.png',0).astype(np.float32)/255)
    if os.path.exists(f'{S}/seg/fix/b{i}.png'):
        bd=np.maximum(bd,cv2.imread(f'{S}/seg/fix/b{i}.png',0).astype(np.float32)/255)
    if os.path.exists(f'{S}/seg/fix/x{i}.png'):   # erase
        bd=bd*(1-cv2.imread(f'{S}/seg/fix/x{i}.png',0).astype(np.float32)/255)
    # orange/red livery pixels hugging the matte edge belong to the bike
    if bd.max()>0.5:
        hsv=cv2.cvtColor(f[i],cv2.COLOR_BGR2HSV)
        hh,ss,vv=hsv[...,0],hsv[...,1],hsv[...,2]
        orng=(((hh<=16)|(hh>=170))&(ss>110)&(vv>70)).astype(np.uint8)
        near=cv2.dilate((bd>0.5).astype(np.uint8),np.ones((25,25),np.uint8))
        add=cv2.dilate(orng*near,np.ones((3,3),np.uint8)).astype(np.float32)
        bd=np.maximum(bd,add)
    b=bd*(1-np.clip(rr,0,1))   # rider stays in front
    b=np.clip(b,0,1)
    # clean islands: keep components touching the main body
    bb=(b>0.5).astype(np.uint8)
    n,lab,st,_=cv2.connectedComponentsWithStats(bb)
    if n>2:
        big=st[1:,4].max()
        for c in range(1,n):
            if st[c,4]<0.02*big: b[lab==c]=0
    # motion blur of the matte along the bike's own motion (shutter ~180deg)
    if b.max()>0.5 and i not in dup:
        nb=[j for j in (i-1,i+1) if 0<=j<88 and j not in dup] or [i]
        j=i+1 if i+1<88 and (i+1) not in dup else (i+2 if i+2<88 else i-1)
        fl=dis.calc(gray[i],gray[min(j,87)],None)
        mm=b>0.5
        v=np.median(fl[mm],axis=0) if mm.sum()>20 else np.zeros(2)
        L=min(2.5,float(np.hypot(*v))*0.25*(1.0 if j==i+1 else 0.5))
        if L>1.2:
            k=int(np.ceil(L))*2+1; ker=np.zeros((k,k),np.float32)
            d=v/np.hypot(*v); c=k//2
            for t in np.linspace(-L/2,L/2,4*k):
                ker[int(round(c+d[1]*t)),int(round(c+d[0]*t))]=1
            ker/=ker.sum(); b=cv2.filter2D(b,-1,ker)
    elif i in dup:
        b=alpha[i-1]; alpha.append(b); continue
    b=np.clip(cv2.GaussianBlur(b,(0,0),0.6)*1.15,0,1)
    alpha.append(b)
np.save(f'{S}/seg/alpha_{tag.replace(",","+").replace(":","_")}.npy',np.array(alpha,np.float16))
if '--out' in sys.argv:
    out=sys.argv[sys.argv.index('--out')+1]
    # blend in the source's own YUV planes: outside the matte every sample is
    # passed through untouched (no RGB round trip)
    raw=subprocess.run(['ffmpeg','-v','error','-i',f'{S}/in/orig.mov','-f','rawvideo','-pix_fmt','yuv420p','-'],capture_output=True).stdout
    fs=W*H*3//2; Yb,Ub,Vb=20.0,128.0,128.5      # nearly pure black (BT.709 limited range)
    p=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','yuv420p','-s',f'{W}x{H}','-r','30','-i','-',
        '-i',f'{S}/in/orig.mov','-map','0:v','-map','1:a','-c:a','copy','-c:v','libx264','-preset','veryslow','-crf','8',
        '-pix_fmt','yuv420p','-color_range','tv','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-movflags','+faststart',out],stdin=subprocess.PIPE)
    for i in range(88):
        fr=np.frombuffer(raw[i*fs:(i+1)*fs],np.uint8)
        Y=fr[:W*H].reshape(H,W).astype(np.float32); U=fr[W*H:W*H*5//4].reshape(H//2,W//2).astype(np.float32); V=fr[W*H*5//4:].reshape(H//2,W//2).astype(np.float32)
        a=alpha[i].astype(np.float32); ac=cv2.resize(a,(W//2,H//2),interpolation=cv2.INTER_AREA)
        Y=Y*(1-a)+Yb*a; U=U*(1-ac)+Ub*ac; V=V*(1-ac)+Vb*ac
        o=np.concatenate([Y.ravel(),U.ravel(),V.ravel()])
        p.stdin.write(np.clip(np.round(o),0,255).astype(np.uint8).tobytes())
    p.stdin.close(); p.wait(); print('wrote',out)
