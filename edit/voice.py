import numpy as np, subprocess, wave
from design import *
SR=48000; N=int(TOTAL*SR)+SR; out=np.zeros((N,2))
SRC=open('edl.py').read().split("SRC='")[1].split("'")[0]
for c in CLIPS:
    if not c['audio']: continue
    d=c['b']-c['a']
    raw=subprocess.run(['ffmpeg','-nostdin','-v','error','-ss',str(c['a']),'-t',str(d),'-i',SRC,'-vn','-ac','2','-ar',str(SR),'-f','s16le','-'],capture_output=True).stdout
    x=np.frombuffer(raw,np.int16).reshape(-1,2)/32768.0
    f=int(0.012*SR); r=np.ones(len(x)); r[:f]=np.linspace(0,1,f); r[-f:]=np.linspace(1,0,f); x=x*r[:,None]
    s=int(round(c['o0']*SR)); out[s:s+len(x)]+=x[:N-s]
y=(np.clip(out,-1,1)*32767).astype(np.int16)
with wave.open('voice_raw.wav','wb') as f: f.setnchannels(2);f.setsampwidth(2);f.setframerate(SR);f.writeframes(y.tobytes())
