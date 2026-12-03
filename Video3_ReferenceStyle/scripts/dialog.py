import json,numpy as np,subprocess,wave
SR=48000
a=subprocess.run(['ffmpeg','-v','error','-i','src.mp4','-ac','2','-ar','48000','-f','f32le','-'],capture_output=True).stdout
A=np.frombuffer(a,np.float32).reshape(-1,2)
E=json.load(open('edl.json'))
total=int(round(E[-1]['out_out']*SR))+SR
out=np.zeros((total,2),np.float32)
fade=int(0.012*SR)
for s in E:
    i0,i1=int(round(s['src_in']*SR)),int(round(s['src_out']*SR))
    seg=A[i0:i1].copy()
    r=np.linspace(0,1,fade)[:,None]
    seg[:fade]*=r; seg[-fade:]*=r[::-1]
    o=int(round(s['out_in']*SR))
    out[o:o+len(seg)]+=seg
out=out[:int(round(E[-1]['out_out']*SR))]
np.save('dialog.npy',out)
w=wave.open('dialog_raw.wav','wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR)
w.writeframes((np.clip(out,-1,1)*32767).astype(np.int16).tobytes());w.close()
