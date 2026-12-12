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
    # fill small enclosed holes (specks would show through a bright fill)
    hb=(bd>0.5).astype(np.uint8)
    if hb.any():
        inv=(1-hb).astype(np.uint8)
        n_,lab_,st_,_=cv2.connectedComponentsWithStats(inv,connectivity=4)
        lim=min(300,0.004*hb.sum())
        for c_ in range(1,n_):
            x_,y_,w_,h_,ar_=st_[c_]
            if ar_<=lim and x_>0 and y_>0 and x_+w_<W and y_+h_<H:
                bd[lab_==c_]=1.0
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
    fs=W*H*3//2; Yb,Ub,Vb=20.0,128.0,128.5
    PAT=None
    if '--pattern' in sys.argv:
        # animated optical illusion living inside the matte: its centre rides
        # the bike's (smoothed) centroid and it scales with the bike's size
        PAT=np.load(f'{S}/ill/pattern.npy'); PCX,PCY=519.3,278.2
        ks=[i for i in U if alpha[i].max()>0.5]
        cxs=[];cys=[];sds=[]
        for i in ks:
            ys,xs=np.nonzero(alpha[i].astype(np.float32)>0.5); cxs.append(xs.mean()); cys.append(ys.mean())
            sds.append(1024/np.array(T[str(i)])[0,0])
        def smooth(v):
            v=np.array(v,float); p=np.pad(v,2,mode='edge'); v=np.array([np.median(p[j:j+5]) for j in range(len(v))])
            return cv2.GaussianBlur(v.reshape(-1,1),(1,7),1.5).ravel()
        cxs,cys,sds=smooth(cxs),smooth(cys),smooth(sds)
        allk=np.arange(88)
        CX=np.interp(allk,ks,cxs); CY=np.interp(allk,ks,cys); ref=60; ysr,xsr=np.nonzero(alpha[ref].astype(np.float32)>0.5)
        sdr=np.interp(ref,ks,sds)
        kx=1.08*(xsr.max()-xsr.min())/PAT.shape[2]/sdr; ky=1.08*(ysr.max()-ysr.min())/PAT.shape[1]/sdr
        sdi=np.interp(allk,ks,sds)
        f_=np.clip(sdi*kx,0.12,None)/(sdi*kx)       # keep stripes readable when tiny
        SX=sdi*kx*f_; SY=sdi*ky*f_
        SP=SX
        print('pattern scale x/y', np.round(SX[[6,20,40,60,70,76]],3), np.round(SY[[6,60,76]],3))
        def pattern_yuv(i):
            sx,sy=SX[i],SY[i]; src=PAT[i]
            small=cv2.resize(src,None,fx=sx,fy=sy,interpolation=cv2.INTER_AREA).astype(np.float32)
            M=np.float32([[1,0,CX[i]-PCX*sx],[0,1,CY[i]-PCY*sy]])
            bgr=cv2.warpAffine(small,M,(W,H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
            B_,G_,R_=bgr[...,0]/255,bgr[...,1]/255,bgr[...,2]/255
            Yp=16+219*(0.2126*R_+0.7152*G_+0.0722*B_)
            Up=128+224*(-0.1146*R_-0.3854*G_+0.5*B_); Vp=128+224*(0.5*R_-0.4542*G_-0.0458*B_)
            Up=cv2.resize(Up,(W//2,H//2),interpolation=cv2.INTER_AREA); Vp=cv2.resize(Vp,(W//2,H//2),interpolation=cv2.INTER_AREA)
            return Yp,Up,Vp      # nearly pure black (BT.709 limited range)
    p=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','yuv420p','-s',f'{W}x{H}','-r','30','-i','-',
        '-i',f'{S}/in/orig.mov','-map','0:v','-map','1:a','-c:a','copy','-c:v','libx264','-preset','veryslow','-crf','8',
        '-pix_fmt','yuv420p','-color_range','tv','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-movflags','+faststart',out],stdin=subprocess.PIPE)
    for i in range(88):
        fr=np.frombuffer(raw[i*fs:(i+1)*fs],np.uint8)
        Y=fr[:W*H].reshape(H,W).astype(np.float32); U=fr[W*H:W*H*5//4].reshape(H//2,W//2).astype(np.float32); V=fr[W*H*5//4:].reshape(H//2,W//2).astype(np.float32)
        a=alpha[i].astype(np.float32); ac=cv2.resize(a,(W//2,H//2),interpolation=cv2.INTER_AREA)
        if PAT is not None and a.max()>0:
            Yp,Up,Vp=pattern_yuv(i)
            Y=Y*(1-a)+Yp*a; U=U*(1-ac)+Up*ac; V=V*(1-ac)+Vp*ac
        else:
            Y=Y*(1-a)+Yb*a; U=U*(1-ac)+Ub*ac; V=V*(1-ac)+Vb*ac
        o=np.concatenate([Y.ravel(),U.ravel(),V.ravel()])
        p.stdin.write(np.clip(np.round(o),0,255).astype(np.uint8).tobytes())
    p.stdin.close(); p.wait(); print('wrote',out)
