import numpy as np, subprocess, wave
SR=48000; T=28.70; N=int(T*SR)
def load(p):
    a=subprocess.run(['ffmpeg','-v','error','-i',p,'-ac','2','-ar',str(SR),'-f','f32le','-'],capture_output=True).stdout
    return np.frombuffer(a,np.float32).reshape(-1,2).copy()
def db(x): return 10**(x/20)
mix_d=np.zeros((N,2),np.float32); mix_m=np.zeros((N,2),np.float32); mix_s=np.zeros((N,2),np.float32)
D=load('dialog_proc.wav'); mix_d[:min(N,len(D))]=D[:N]
def place(buf,clip,t,gain_db=0,fin=0.0,fout=0.0,trim=0.0,length=None,rate=1.0):
    c=clip
    if rate!=1.0:
        idx=np.arange(0,len(c)-1,rate); c=np.stack([np.interp(idx,np.arange(len(c)),c[:,k]) for k in (0,1)],1).astype(np.float32)
    c=c[int(trim*SR):]
    if length: c=c[:int(length*SR)]
    c=c*db(gain_db)
    if fin>0: n=min(len(c),int(fin*SR)); c[:n]*=np.linspace(0,1,n)[:,None]
    if fout>0: n=min(len(c),int(fout*SR)); c[-n:]*=np.linspace(1,0,n)[:,None]
    i=int(t*SR)
    if i<0: c=c[-i:]; i=0
    e=min(N,i+len(c)); buf[i:e]+=c[:e-i]
S={k:load(f'sfx/{k}.mp3') for k in ['whoosh_med','impact_deep','boom_low','click_confirm','pop_glass','riser_short','whoosh_airy','swish_thin','digital_pulse','riser_fast','music_pulse','music_piano','music_underscore']}
def peak_t(c):  # time of max energy in clip
    e=np.abs(c).sum(1); return np.argmax(e)/SR
# --- SFX cues (output timeline) ---
rf=S['riser_fast']; place(mix_s,rf,1.87-peak_t(rf),-15,fin=0.4)
place(mix_s,S['impact_deep'],1.87-peak_t(S['impact_deep'])+0.0,-9)
place(mix_s,S['swish_thin'],2.42,-21)
wa=S['whoosh_airy']; place(mix_s,wa,3.17-peak_t(wa),-17)
for t0,r in ((5.05,1.0),(5.79,0.94),(6.32,0.88)):
    place(mix_s,S['pop_glass'],t0-0.02,-19,rate=r)
    place(mix_s,S['boom_low'],t0-0.01,-30,length=0.6,fout=0.3)
place(mix_s,S['swish_thin'],6.88,-22)
place(mix_s,S['click_confirm'],7.08,-24)
place(mix_s,S['digital_pulse'],9.10,-26)
place(mix_s,S['pop_glass'],8.96,-26,rate=1.1); place(mix_s,S['pop_glass'],9.16,-26,rate=1.0)
place(mix_s,S['swish_thin'],9.98,-17)
place(mix_s,S['pop_glass'],10.78,-24,rate=0.9)
wm=S['whoosh_med']; place(mix_s,wm,11.30-peak_t(wm),-19)
place(mix_s,S['click_confirm'],11.62,-23); place(mix_s,S['click_confirm'],13.55,-23)
place(mix_s,S['digital_pulse'],11.90,-28)
rs=S['riser_short']; place(mix_s,rs,15.68-peak_t(rs),-21,fin=0.8)
place(mix_s,S['boom_low'],14.47,-17)
place(mix_s,S['impact_deep'],15.68-peak_t(S['impact_deep']),-13)
for j in range(6): place(mix_s,S['pop_glass'],16.45+j*0.035,-30,rate=1.0+j*0.03)
wa2=S['whoosh_airy']; place(mix_s,wa2,17.42-peak_t(wa2),-17)
place(mix_s,S['click_confirm'],19.08,-23); place(mix_s,S['digital_pulse'],19.75,-27)
place(mix_s,wm,20.25-peak_t(wm),-19)
for t0 in (20.66,21.68,23.16): place(mix_s,S['pop_glass'],t0,-22)
place(mix_s,S['boom_low'],23.61,-15)
place(mix_s,S['whoosh_airy'],25.95-peak_t(wa),-20)
place(mix_s,S['impact_deep'],25.99-peak_t(S['impact_deep']),-14)
place(mix_s,wm,26.86-peak_t(wm),-20)
place(mix_s,S['click_confirm'],27.25,-26)
# --- music ---
place(mix_m,S['music_underscore'],0.0,-17,fin=0.3,length=1.95,fout=0.12)
mp=S['music_pulse']; place(mix_m,mp,1.87,-19,fin=0.05,length=21.9,fout=0.9)
pn=S['music_piano']; place(mix_m,pn,23.45,-15,fin=0.6,fout=1.2)
# sidechain duck music under dialogue
env=np.abs(mix_d).max(1); w=int(0.05*SR)
env=np.convolve(env,np.ones(w)/w,'same')
env=np.maximum.accumulate(env[::-1])[::-1]*0 + env  # keep simple
duck=1-0.45*np.clip(env/0.08,0,1)
# smooth gain
k=int(0.12*SR); duck=np.convolve(duck,np.ones(k)/k,'same')
mix_m*=duck[:,None]
out=mix_d+mix_m+mix_s
w=wave.open('mix_pre.wav','wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR)
w.writeframes((np.clip(out,-1,1)*32767).astype(np.int16).tobytes());w.close()
print('peak',np.abs(out).max())
