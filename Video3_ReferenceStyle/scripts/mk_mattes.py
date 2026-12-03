import numpy as np,cv2,json,sys,os
from rembg import remove,new_session
from PIL import Image
FPS=30000/1001
F=np.load('src_frames.npy',mmap_mode='r')
if not os.path.exists('mattes_hr.npy'):
    np.lib.format.open_memmap('mattes_hr.npy','w+',np.uint8,(F.shape[0],720,1280)).flush()
M=np.load('mattes_hr.npy',mmap_mode='r+')
E=json.load(open('edl.json'))
k,n=int(sys.argv[1]),int(sys.argv[2])
idx=sorted({i for s in E for i in range(int(s['src_in']*FPS)-1,int(s['src_out']*FPS)+3)})[k::n]
s=new_session('u2net_human_seg')
CUTS=[16.95,18.92,21.19,24.86,35.57,40.51,44.48,47.45,55.62]
for i in idx:
    t=i/FPS; camB=sum(c<=t for c in CUTS)%2==1
    x0=200 if camB else 300; x1=1280 if camB else 1060   # region containing the person
    fr=np.asarray(F[i])[:,x0:x1]
    m=np.asarray(remove(Image.fromarray(fr),session=s,only_mask=True,post_process_mask=True))
    full=np.zeros((720,1280),np.uint8); full[:,x0:x1]=m
    M[i]=full
M.flush(); print('done',k)
