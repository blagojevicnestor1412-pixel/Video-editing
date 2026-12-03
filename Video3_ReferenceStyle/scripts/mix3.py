import numpy as np, subprocess, wave
SR=48000; T=22.94; N=int(T*SR)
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
S={k:load(f'sfx/{k}.mp3') for k in ['swish','whoosh','impact','lowhit','pop','confirm','errglitch','buzz','click','riser','glitch','counter','reverse','select','music']}
pk=lambda k: np.argmax(np.abs(S[k]).sum(1))/SR
# hook
place(mix_s,S['impact'],0.0,-14,length=1.5,fout=0.5)
place(mix_s,S['swish'],0.04-0.05,-20)
place(mix_s,S['lowhit'],0.58,-20,length=1.0,fout=0.4)
place(mix_s,S['swish'],0.66,-22)
# counter scene
place(mix_s,S['reverse'],1.38-pk('reverse'),-18)
place(mix_s,S['pop'],1.42,-20)
place(mix_s,S['counter'],1.50,-22,length=1.45,fout=0.2)
place(mix_s,S['lowhit'],2.37,-17,length=1.2,fout=0.5)
place(mix_s,S['select'],4.35,-21)
# flash transition
place(mix_s,S['riser'],5.26-pk('riser'),-22,fin=0.4)
place(mix_s,S['whoosh'],5.26-pk('whoosh'),-17)
for t0 in (5.30,5.37,5.44): place(mix_s,S['select'],t0,-26)
place(mix_s,S['click'],6.45,-17); place(mix_s,S['select'],6.47,-23)
place(mix_s,S['click'],7.08,-17); place(mix_s,S['select'],7.10,-23)
# six figures
place(mix_s,S['swish'],7.45-0.05,-21)
place(mix_s,S['counter'],7.57,-22,length=0.5,fout=0.1)
place(mix_s,S['impact'],8.05-pk('impact'),-13)
place(mix_s,S['pop'],8.85,-24)
# dream dialog
place(mix_s,S['swish'],9.36,-20)
place(mix_s,S['pop'],9.42,-17); place(mix_s,S['confirm'],9.45,-24)
place(mix_s,S['swish'],9.95,-28)
place(mix_s,S['click'],10.80,-14)
# however
place(mix_s,S['errglitch'],11.14,-15); place(mix_s,S['buzz'],11.16,-19); place(mix_s,S['glitch'],11.12,-21,length=0.3,fout=0.08)
place(mix_s,S['lowhit'],11.20,-18,length=1.0,fout=0.5)
# sunshine
place(mix_s,S['whoosh'],11.80-pk('whoosh'),-22)
place(mix_s,S['swish'],13.42,-22)
place(mix_s,S['buzz'],14.22,-24); place(mix_s,S['pop'],14.22,-22)
# fence words
place(mix_s,S['whoosh'],14.76-pk('whoosh'),-18); place(mix_s,S['lowhit'],14.78,-19,length=1.2,fout=0.5)
for w,t0 in [('the more',14.78),('items',15.17),('I would',15.35),('purchase',15.71),('on eBay',15.97),('the more',16.62),('issues',17.20),('I would',17.66),('encounter.',18.20)]:
    place(mix_s,S['select'],t0-0.02,-25)
place(mix_s,S['reverse'],16.56-pk('reverse'),-22)
place(mix_s,S['impact'],17.20-pk('impact'),-14)
place(mix_s,S['errglitch'],17.22,-24)
# guess / 100%
place(mix_s,S['riser'],19.15-pk('riser'),-21,fin=0.3)
place(mix_s,S['swish'],19.12,-20)
place(mix_s,S['counter'],19.76,-22,length=0.35,fout=0.08)
place(mix_s,S['impact'],20.10-pk('impact')+0.0,-11)
place(mix_s,S['pop'],20.77,-22)
# no system / end
place(mix_s,S['reverse'],21.06-pk('reverse'),-21)
place(mix_s,S['lowhit'],21.82,-16,length=1.0,fout=0.4)
place(mix_s,S['errglitch'],22.10,-20)
place(mix_s,S['impact'],22.46-pk('impact'),-11)
place(mix_s,S['buzz'],22.48,-21)
# music: dark slap loop; drop out on 'however', back in at 11.8, cut at end
m=S['music']
place(mix_m,m,0.0,-17,fin=0.02,length=11.14,fout=0.06)
place(mix_m,m,11.80,-17,trim=4.0,fin=0.15,length=22.44-11.80,fout=0.05)
env=np.abs(mix_d).max(1); w=int(0.05*SR); env=np.convolve(env,np.ones(w)/w,'same')
duck=1-0.40*np.clip(env/0.08,0,1); k=int(0.12*SR); duck=np.convolve(duck,np.ones(k)/k,'same')
mix_m*=duck[:,None]
out=(mix_d+mix_m+mix_s)*0.75
w=wave.open('mix_pre.wav','wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR)
w.writeframes((np.clip(out,-1,1)*32767).astype(np.int16).tobytes());w.close()
print('peak',np.abs(out).max())
