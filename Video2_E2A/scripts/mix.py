import numpy as np, subprocess, wave
SR=48000; T=56.60; N=int(T*SR)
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
S={k:load(f'sfx/{k}.mp3') for k in ['whoosh_med','impact_deep','boom_low','click_confirm','pop_glass','riser_short','whoosh_airy','swish_thin','digital_pulse','riser_fast','error1','error2','counter','music_pulse','music_underscore','music_morph']}
def peak_t(c):  # time of max energy in clip
    e=np.abs(c).sum(1); return np.argmax(e)/SR

pk=lambda k: peak_t(S[k])
# hook
place(mix_s,S['impact_deep'],0.02-pk('impact_deep')*0,-16,length=1.6,fout=0.6)
for i in range(12): place(mix_s,S['click_confirm'],0.25+i*0.045,-31,rate=1.0+i*0.02)
place(mix_s,S['swish_thin'],0.90,-21)
# 12,000
wm=S['whoosh_med']; place(mix_s,wm,1.37-pk('whoosh_med'),-17)
place(mix_s,S['counter'],2.22,-21,length=1.1,fout=0.2)
place(mix_s,S['boom_low'],3.25,-20,length=1.2,fout=0.5)
place(mix_s,S['pop_glass'],3.20,-24)
for i in range(8): place(mix_s,S['click_confirm'],4.30+i*0.055,-32,rate=1.2)
# flow
place(mix_s,S['whoosh_airy'],5.21-pk('whoosh_airy'),-19)
place(mix_s,S['click_confirm'],5.28,-23); place(mix_s,S['click_confirm'],6.38,-23)
place(mix_s,S['digital_pulse'],5.85,-27)
place(mix_s,S['riser_short'],7.40-pk('riser_short'),-24,fin=0.5)
place(mix_s,S['counter'],7.40,-21,length=0.95,fout=0.2)
place(mix_s,S['impact_deep'],8.45-pk('impact_deep'),-13)
# best part / home
place(mix_s,S['boom_low'],9.28,-21,length=1.0,fout=0.4)
place(mix_s,S['swish_thin'],10.40,-22); place(mix_s,S['pop_glass'],11.00,-25)
place(mix_s,wm,11.75-pk('whoosh_med'),-20)
place(mix_s,S['click_confirm'],12.50,-24); place(mix_s,S['click_confirm'],14.38,-24)
# mine
place(mix_s,S['whoosh_airy'],15.15-pk('whoosh_airy'),-22)
place(mix_s,S['boom_low'],16.50,-17,length=1.4,fout=0.6)
# however (music cut)
place(mix_s,S['impact_deep'],19.78-pk('impact_deep'),-9)
place(mix_s,S['swish_thin'],22.95,-19); place(mix_s,S['swish_thin'],23.05,-21)
# checklist
place(mix_s,wm,23.46-pk('whoosh_med'),-20)
for t0 in (25.40,26.02,27.30): place(mix_s,S['pop_glass'],t0,-21); place(mix_s,S['click_confirm'],t0+0.05,-27)
# obstacles
place(mix_s,S['whoosh_airy'],28.26-pk('whoosh_airy'),-21)
place(mix_s,S['digital_pulse'],28.9,-27)
for i,t0 in enumerate((30.60,30.95,31.30,31.62,31.92,32.20,32.45,32.68)):
    place(mix_s,S['error1' if i%2==0 else 'error2'],t0,-24+min(i,5)*0.8)
place(mix_s,S['riser_fast'],33.18-pk('riser_fast')+0.0,-26,fin=0.3)
place(mix_s,S['boom_low'],33.18,-15)
place(mix_s,S['impact_deep'],34.88-pk('impact_deep'),-14)
# bars
place(mix_s,wm,35.34-pk('whoosh_med'),-20)
for i in range(10): place(mix_s,S['click_confirm'],35.75+i*0.12,-31,rate=0.9+i*0.03)
for i in range(10): place(mix_s,S['pop_glass'],39.05+i*0.08,-30,rate=0.8+i*0.02)
place(mix_s,S['error2'],39.25,-25)
# guess / 100%
place(mix_s,S['riser_short'],41.51-pk('riser_short'),-22,fin=0.5)
place(mix_s,S['counter'],41.78,-21,length=0.7,fout=0.15)
place(mix_s,S['impact_deep'],42.55-pk('impact_deep'),-12)
# no system
place(mix_s,S['boom_low'],43.18,-19,length=1.2,fout=0.5)
place(mix_s,wm,44.90-pk('whoosh_med'),-20)
place(mix_s,S['error1'],45.25,-24)
for i in range(5): place(mix_s,S['pop_glass'],45.55+i*0.1,-28,rate=1.0+i*0.04)
place(mix_s,S['click_confirm'],47.10,-24)
# tracking
place(mix_s,S['whoosh_airy'],48.58-pk('whoosh_airy'),-21)
place(mix_s,S['click_confirm'],49.85,-22)
place(mix_s,S['error2'],50.65,-25); place(mix_s,S['error1'],52.35,-23)
place(mix_s,S['digital_pulse'],53.10,-24)
# end card
place(mix_s,S['impact_deep'],53.95-pk('impact_deep'),-14)
place(mix_s,S['swish_thin'],54.40,-22)
# --- music: confident pulse -> hard stop on "However" -> dark underscore -> morphing pulse ---
place(mix_m,S['music_pulse'],0.0,-18,fin=0.05,length=19.80,fout=0.08)
place(mix_m,S['music_underscore'],20.40,-18,fin=0.8,length=16.0,fout=1.5)
place(mix_m,S['music_morph'],35.20,-19,fin=1.2,fout=2.0)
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
