import numpy as np, subprocess, wave, json
SR=48000
E=json.load(open('edl.json')); T_END=E[-1]['out_out']; T=T_END+0.85; N=int(T*SR)
def S(src):
    for s in E:
        if s['src_in']-0.06<=src<=s['src_out']+0.06: return s['out_in']+(src-s['src_in'])
    for s in E:
        if s['src_in']>src: return s['out_in']
    return T_END
def load(p):
    a=subprocess.run(['ffmpeg','-v','error','-i',p,'-ac','2','-ar',str(SR),'-f','f32le','-'],capture_output=True).stdout
    return np.frombuffer(a,np.float32).reshape(-1,2).copy()
def db(x): return 10**(x/20)
mix_d=np.zeros((N,2),np.float32); mix_m=np.zeros((N,2),np.float32); mix_s=np.zeros((N,2),np.float32)
D=load('dialog_proc.wav'); mix_d[:min(N,len(D))]=D[:N]
def place(buf,clip,t,g=0,fin=0.0,fout=0.0,trim=0.0,length=None):
    c=clip[int(trim*SR):]
    if length: c=c[:int(length*SR)]
    c=c*db(g)
    if fin>0: n=min(len(c),int(fin*SR)); c[:n]*=np.linspace(0,1,n)[:,None]
    if fout>0: n=min(len(c),int(fout*SR)); c[-n:]*=np.linspace(1,0,n)[:,None]
    i=int(t*SR)
    if i<0: c=c[-i:]; i=0
    e=min(N,i+len(c))
    if e>i: buf[i:e]+=c[:e-i]
X={k:load(f'sfx/{k}.mp3') for k in ['whoosh','swish','pop','success','coin','box','thunder','buzzer','scribble','impact','music']}
pk=lambda k: np.argmax(np.abs(X[k]).sum(1))/SR
B=[S(x) for x in (2.28,6.42,8.08,10.77,12.01,13.55,17.10,19.11,21.46,22.53,25.33,28.29,33.38,38.30,41.04,44.52,46.85,47.76,49.82,51.15,55.63)]
TALK={S(x) for x in (10.77,17.10,19.11,21.46,22.53,38.30,46.85,47.76,51.15)}  # talk-to-talk cuts: no whoosh, just the dissolve
for b in B:
    if min(abs(b-x) for x in TALK)>0.05: place(mix_s,X['whoosh'],b-pk('whoosh'),-29,fin=0.08)
place(mix_s,X['impact'],0.0,-20,length=1.5,fout=0.6); place(mix_s,X['swish'],S(1.36),-22)
for i in range(6): place(mix_s,X['box'],S(2.36)+i*0.13+0.3,-20)
place(mix_s,X['coin'],S(3.9),-22)
for t0 in (6.44,7.10,7.95): place(mix_s,X['pop'],S(t0),-18); place(mix_s,X['success'],S(t0)+0.32,-26)
for i in range(3): place(mix_s,X['coin'],S(9.08)+i*0.12,-23)
place(mix_s,X['pop'],S(12.04),-19)
for t0,c in ((13.62,14.30),(15.14,16.44)): place(mix_s,X['pop'],S(t0),-19); place(mix_s,X['success'],S(c),-25)
place(mix_s,X['swish'],S(18.22),-22)
place(mix_s,X['impact'],S(22.62),-20,length=1.2,fout=0.5)
place(mix_s,X['swish'],S(25.4),-22); place(mix_s,X['thunder'],S(26.2),-17,length=2.4,fin=0.2,fout=0.8)
for t0 in (30.34,30.96,32.26): place(mix_s,X['pop'],S(t0),-19); place(mix_s,X['success'],S(t0)+0.32,-26)
for t0 in (34.14,34.54,34.90,35.38,35.98,36.34): place(mix_s,X['pop'],S(t0),-20); place(mix_s,X['buzzer'],S(t0)+0.05,-31)
place(mix_s,X['impact'],S(40.02),-19,length=1.0,fout=0.4)
for i in range(11): place(mix_s,X['box'],S(41.10)+i*0.22+0.3,-21)
for t0 in (45.16,45.40,45.62,45.96,46.16): place(mix_s,X['buzzer'],S(t0),-27); place(mix_s,X['pop'],S(t0),-22)
place(mix_s,X['swish'],S(46.9),-22); place(mix_s,X['impact'],S(48.20),-17,length=1.4,fout=0.5)
place(mix_s,X['pop'],S(49.9),-20)
for i in range(3): place(mix_s,X['scribble'],S(50.60)+i*0.12,-20)
place(mix_s,X['pop'],S(53.9),-21)
place(mix_s,X['pop'],S(55.7),-20); place(mix_s,X['swish'],S(56.8),-22)
place(mix_s,X['pop'],S(58.66),-19); place(mix_s,X['buzzer'],S(59.30),-27)
place(mix_s,X['impact'],T_END,-20,length=0.9,fout=0.6)
m=X['music']; xf=int(0.02*SR); bed=m.copy()
while len(bed)<N+SR*20:
    r=np.linspace(0,1,xf)[:,None]; bed[-xf:]=bed[-xf:]*(1-r)+m[:xf]*r; bed=np.concatenate([bed,m[xf:]])
h0,h1=S(22.53),S(25.33)  # music dips out on "However,"
place(mix_m,bed,0.0,-19,fin=0.05,length=h0+0.05,fout=0.08)
place(mix_m,bed,h1,-19,trim=h1,fin=0.4,length=T-h1,fout=0.7)
env=np.abs(mix_d).max(1); w=int(0.05*SR); env=np.convolve(env,np.ones(w)/w,'same')
duck=1-0.40*np.clip(env/0.08,0,1); k=int(0.12*SR); duck=np.convolve(duck,np.ones(k)/k,'same')
mix_m*=duck[:,None]
out=(mix_d+mix_m+mix_s)*0.75
w=wave.open('mix_pre.wav','wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR)
w.writeframes((np.clip(out,-1,1)*32767).astype(np.int16).tobytes());w.close()
print('peak',np.abs(out).max(), 'T',T)
