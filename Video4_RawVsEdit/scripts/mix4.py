import numpy as np, subprocess, wave
SR=48000; T=28.91; N=int(T*SR)
def load(p):
    a=subprocess.run(['ffmpeg','-v','error','-i',p,'-ac','2','-ar',str(SR),'-f','f32le','-'],capture_output=True).stdout
    return np.frombuffer(a,np.float32).reshape(-1,2).copy()
def db(x): return 10**(x/20)
mix_d=np.zeros((N,2),np.float32); mix_m=np.zeros((N,2),np.float32); mix_s=np.zeros((N,2),np.float32)
D=load('dialog_proc.wav'); mix_d[:min(N,len(D))]=D[:N]
def place(buf,clip,t,g=0,fin=0.0,fout=0.0,trim=0.0,length=None,rate=1.0):
    c=clip
    if rate!=1.0:
        idx=np.arange(0,len(c)-1,rate); c=np.stack([np.interp(idx,np.arange(len(c)),c[:,k]) for k in (0,1)],1).astype(np.float32)
    c=c[int(trim*SR):]
    if length: c=c[:int(length*SR)]
    c=c*db(g)
    if fin>0: n=min(len(c),int(fin*SR)); c[:n]*=np.linspace(0,1,n)[:,None]
    if fout>0: n=min(len(c),int(fout*SR)); c[-n:]*=np.linspace(1,0,n)[:,None]
    i=int(t*SR)
    if i<0: c=c[-i:]; i=0
    e=min(N,i+len(c)); buf[i:e]+=c[:e-i]
S={k:load(f'sfx/{k}.mp3') for k in ['whoosh','swish','pop','success','coin','box','thunder','buzzer','scribble','impact','music']}
pk=lambda k: np.argmax(np.abs(S[k]).sum(1))/SR
B=[1.37,5.24,7.40,9.34,10.28,15.15,16.92,17.58,20.55,22.32,24.49,25.09,26.79]
for b in B: place(mix_s,S['whoosh'],b-pk('whoosh'),-24)
place(mix_s,S['impact'],0.0,-20,length=1.5,fout=0.6); place(mix_s,S['swish'],0.55,-22)
for i in range(6): place(mix_s,S['box'],1.45+i*0.13+0.3,-20+i*0.3)
place(mix_s,S['coin'],2.95,-22)
for t0 in (5.26,5.92,6.92): place(mix_s,S['pop'],t0,-18); place(mix_s,S['success'],t0+0.32,-26)
for i in range(3): place(mix_s,S['coin'],7.9+i*0.12,-23)
place(mix_s,S['pop'],10.30,-19); place(mix_s,S['swish'],11.82,-23)
place(mix_s,S['pop'],11.89,-19); place(mix_s,S['success'],12.57,-25); place(mix_s,S['pop'],13.41,-19); place(mix_s,S['success'],14.71,-25)
place(mix_s,S['impact'],16.95,-20,length=1.2,fout=0.5)
place(mix_s,S['swish'],17.6,-22); place(mix_s,S['thunder'],18.4,-17,length=2.4,fin=0.2,fout=0.8)
for i in range(11): place(mix_s,S['box'],20.58+i*0.13+0.3,-21)
for t0 in (22.96,23.20,23.45,23.76,23.96): place(mix_s,S['buzzer'],t0,-27); place(mix_s,S['pop'],t0,-22)
place(mix_s,S['swish'],24.5,-22); place(mix_s,S['impact'],25.53,-17,length=1.4,fout=0.5)
place(mix_s,S['pop'],26.80,-20)
for i in range(3): place(mix_s,S['scribble'],27.58+i*0.12,-20)
place(mix_s,S['impact'],28.16,-20,length=0.8,fout=0.5)
m=S['music']; xf=int(0.02*SR)
bed=m.copy()
for _ in range(2):
    r=np.linspace(0,1,xf)[:,None]; bed[-xf:]=bed[-xf:]*(1-r)+m[:xf]*r; bed=np.concatenate([bed,m[xf:]])
place(mix_m,bed,0.0,-19,fin=0.05,length=16.92,fout=0.08)
place(mix_m,bed,17.58,-19,trim=17.58,fin=0.4,length=28.91-17.58,fout=0.6)
env=np.abs(mix_d).max(1); w=int(0.05*SR); env=np.convolve(env,np.ones(w)/w,'same')
duck=1-0.40*np.clip(env/0.08,0,1); k=int(0.12*SR); duck=np.convolve(duck,np.ones(k)/k,'same')
mix_m*=duck[:,None]
out=(mix_d+mix_m+mix_s)*0.75
w=wave.open('mix_pre.wav','wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR)
w.writeframes((np.clip(out,-1,1)*32767).astype(np.int16).tobytes());w.close()
print('peak',np.abs(out).max())
