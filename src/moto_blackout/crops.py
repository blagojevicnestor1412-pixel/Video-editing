import numpy as np, cv2, json
S='/tmp/claude-0/s/478637036063/scratchpad/moto'
M=np.load(f'{S}/seg/sam_l.npy')
f=[cv2.imread(f'{S}/fr/{i+1:03d}.png') for i in range(88)]
dup=[i for i in range(1,88) if np.abs(f[i].astype(np.float32)-f[i-1]).mean()<1.5]
U=[i for i in range(3,79) if i not in dup]
box={}
for i in U:
    ys,xs=np.nonzero(M[i,0]|M[i,1])
    if len(xs): box[i]=[xs.min(),ys.min(),xs.max(),ys.max()]
ks=sorted(box); arr=np.array([box[k] for k in ks],float)
# fill frames without mask by nearest
for i in U:
    if i not in box: box[i]=box[min(ks,key=lambda k:abs(k-i))]
cx=np.array([(box[i][0]+box[i][2])/2 for i in U]); cy=np.array([(box[i][1]+box[i][3])/2 for i in U])
sd=np.array([max(box[i][2]-box[i][0],box[i][3]-box[i][1])*1.6 for i in U])
def sm(a,r=2):
    p=np.pad(a,r,mode='edge'); return np.array([np.median(p[j:j+2*r+1]) for j in range(len(a))])
cx,cy,sd=sm(cx),sm(cy),np.clip(sm(sd),140,1000)
cx=cv2.GaussianBlur(cx.reshape(-1,1),(1,5),1).ravel(); cy=cv2.GaussianBlur(cy.reshape(-1,1),(1,5),1).ravel()
sd=cv2.GaussianBlur(sd.reshape(-1,1),(1,5),1).ravel()
R=1024; T={}
for j,i in enumerate(U):
    s=R/sd[j]; A=np.array([[s,0,R/2-s*cx[j]],[0,s,R/2-s*cy[j]]])
    T[i]=A.tolist()
    cv2.imwrite(f'{S}/crop/{j:03d}.png',cv2.warpAffine(f[i],A,(R,R),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE))
json.dump(dict(U=U,dup=dup,T={str(k):v for k,v in T.items()}),open(f'{S}/seg/crops.json','w'))
print(len(U),U); print('dup',dup)
