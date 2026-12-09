"""Extract athlete mattes (source frames F0..F1) with BiRefNet.

Usage: matte.py OUTDIR F0 F1 [X0 X1]  (horizontal crop fed to the model)"""
import sys, os, numpy as np, subprocess
from PIL import Image
from rembg import new_session, remove
SRC='/home/user/Video-editing/source/intro_1.mp4'
OUT=sys.argv[1]; F0,F1=int(sys.argv[2]),int(sys.argv[3])
X0,X1=(int(sys.argv[4]),int(sys.argv[5])) if len(sys.argv)>5 else (1100,3700)
os.makedirs(OUT,exist_ok=True)
sess=new_session('birefnet-general-lite')
p=subprocess.Popen(['ffmpeg','-v','error','-ss',f'{F0/50:.4f}','-i',SRC,'-frames:v',str(F1-F0+1),'-f','rawvideo','-pix_fmt','gray','-'],stdout=subprocess.PIPE)
for f in range(F0,F1+1):
    g=np.frombuffer(p.stdout.read(3840*2160),np.uint8).reshape(2160,3840)
    fn=f'{OUT}/m{f:05d}.png'
    if os.path.exists(fn): continue
    m=remove(Image.fromarray(g[:,X0:X1]).convert('RGB'),session=sess,only_mask=True)
    Image.fromarray(np.array(m)).save(fn); print(f,flush=True)
