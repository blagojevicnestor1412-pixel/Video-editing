"""Synthesizes SFX + original ambient score, builds dialogue stem, mixes."""
import numpy as np, wave, subprocess, json
from design import *
SR=48000; N=int(TOTAL*SR)+SR
rng=np.random.default_rng(7)
def wr(path,x):
    x=np.clip(x,-1,1); y=(x*32767).astype(np.int16)
    if y.ndim==1: y=np.stack([y,y],1)
    with wave.open(path,'wb') as f: f.setnchannels(2);f.setsampwidth(2);f.setframerate(SR);f.writeframes(y.tobytes())
def env(n,a,d):  # attack/decay exp env
    t=np.arange(n)/SR; e=np.minimum(t/max(a,1e-4),1)*np.exp(-np.maximum(t-a,0)/d); return e
def lp(x,fc):   # one-pole lowpass, fc array or scalar
    fc=np.broadcast_to(np.asarray(fc,float),x.shape); a=1-np.exp(-2*np.pi*fc/SR); y=np.empty_like(x); s=0.0
    for i in range(len(x)): s+=a[i]*(x[i]-s); y[i]=s
    return y
def bp(x,fc,q=1.5): return lp(x,fc*1.3)-lp(x,fc/1.3)
def reverb(x,mix=0.25,dec=1.2):
    ir=rng.standard_normal(int(SR*dec))*np.exp(-np.arange(int(SR*dec))/SR/(dec/5)); ir=lp(ir,4000); ir/=np.abs(ir).sum()**0.5*8
    wet=np.convolve(x,ir)[:len(x)+len(ir)]; out=np.zeros(len(wet)); out[:len(x)]+=x*(1-mix); out+=wet*mix; return out
def whoosh(dur=0.45,up=True,f0=300,f1=3500):
    n=int(dur*SR); t=np.linspace(0,1,n); nz=rng.standard_normal(n)
    fc=f0*(f1/f0)**(t if up else 1-t); e=np.sin(np.pi*t)**2 if up else np.sin(np.pi*t)**1.5
    return bp(nz,fc)*e*1.6
def impact():
    n=int(1.6*SR); t=np.arange(n)/SR
    sub=np.sin(2*np.pi*(48+40*np.exp(-t*18))*t)*np.exp(-t*3.2)
    tr=lp(rng.standard_normal(n),2500)*np.exp(-t*30)*0.8
    return reverb(sub*0.9+tr,0.3,1.6)[:n]
def bass_hit():
    n=int(1.0*SR); t=np.arange(n)/SR
    return np.sin(2*np.pi*(55+70*np.exp(-t*25))*t)*np.exp(-t*4.5)
def riser(dur=1.6):
    n=int(dur*SR); t=np.linspace(0,1,n)
    nz=bp(rng.standard_normal(n),400*(12**t))*t**2.2
    tone=np.sin(2*np.pi*np.cumsum(180*(4**t))/SR)*t**3*0.25
    return (nz*1.4+tone)
def blip(f=1400,f2=2100):
    n=int(0.12*SR); t=np.arange(n)/SR
    return (np.sin(2*np.pi*f*t)*env(n,0.002,0.025)+np.sin(2*np.pi*f2*t)*np.roll(env(n,0.002,0.03),int(0.045*SR))*0.8)*0.5
def tick():
    n=int(0.03*SR); return lp(rng.standard_normal(n),6000)*env(n,0.0005,0.004)*0.6
def sparkle(dur=1.0):
    n=int(dur*SR); x=np.zeros(n); t=np.arange(n)/SR
    for k in range(14):
        s=int(rng.uniform(0,dur*0.75)*SR); f=rng.uniform(2500,6500); m=int(0.25*SR)
        seg=np.sin(2*np.pi*f*t[:m])*env(m,0.002,0.06)*rng.uniform(0.15,0.35); e=min(n,s+m); x[s:e]+=seg[:e-s]
    return reverb(x,0.4,1.5)[:n]
def heartbeat():
    n=int(0.8*SR); t=np.arange(n)/SR; x=np.zeros(n)
    for off,a in ((0,1),(0.18,0.7)):
        s=int(off*SR); m=int(0.25*SR); tt=t[:m]; x[s:s+m]+=np.sin(2*np.pi*(45+30*np.exp(-tt*30))*tt)*np.exp(-tt*16)*a
    return lp(x,300)*1.2
def flatline(dur=1.6):
    n=int(dur*SR); t=np.arange(n)/SR
    return np.sin(2*np.pi*880*t)*np.minimum(t/0.01,1)*np.exp(-t*1.4)*0.16
def typing(dur=0.5,rate=22):
    n=int(dur*SR); x=np.zeros(n)
    for k in range(int(dur*rate)):
        s=int(k/rate*SR+rng.uniform(0,0.01)*SR); c=tick()*rng.uniform(0.5,1); e=min(n,s+len(c)); x[s:e]+=c[:e-s]
    return x
# ---------- SFX timeline
sfx=np.zeros(N)
def put(x,t,g=1.0):
    s=int(t*SR); 
    if s<0: x=x[-s:]; s=0
    e=min(N,s+len(x)); sfx[s:e]+=x[:e-s]*g
put(impact(),0.0,0.9); put(bass_hit(),0.0,0.7)
put(whoosh(0.35,True,800,5000),EV['rich_hook']-0.05,0.35); put(tick(),EV['rich_hook']+0.12,0.8)
put(sparkle(1.0),EV['happy_hook'],0.5)
put(riser(1.3),clip('title')['o0']-1.0,0.32)
for t in WHIPS: put(whoosh(0.42,True),t-0.22,0.5)
# title counter ticks + hit
t0=clip('title')['o0']
for k in range(16): put(tick(),t0+0.1+k*0.045,0.7)
put(bass_hit(),t0+0.85,0.6); put(blip(1200,1800),t0+0.95,0.5); put(blip(1500,2250),t0+1.1,0.45)
# chips (typing)
for _,_,a,b in CHIPS: put(typing(0.4),a+0.1,0.4)
put(blip(),EV['homework']-0.08,0.6)
put(typing(0.5,30),EV['not_able']+0.1,0.25); put(whoosh(0.8,False,3000,300),EV['not_able']+0.3,0.18)
put(whoosh(0.3,False,2500,400),EV['bend'],0.3)
put(blip(1700,2550),EV['still']+0.05,0.55)
for k in range(8): put(tick(),EV['time1']-0.4+k*0.25,0.5)
put(sparkle(1.2),EV['imagination'],0.55)
for k in range(5): put(heartbeat(),EV['love']+k*0.85,0.55)
put(flatline(1.8),EV['passed']+0.15,0.8)
put(impact()*0.5,EV['life'],0.35)
put(sparkle(1.4),EV['memories'],0.35)
put(whoosh(0.3,True,600,4000),EV['rich']-0.05,0.3); put(tick(),EV['rich']+0.15,0.7)
put(sparkle(1.0),EV['happy1'],0.45)
for k in range(3): put(bass_hit()*0.4,EV['everybody']+k*0.35,0.5)
put(sparkle(1.0),EV['hug'],0.35)
put(impact(),EV['be_yourself']-0.02,0.55)
for k in range(5): put(blip(900+k*180,1350+k*270),EV['successful']-0.3+k*0.08,0.3)
put(riser(1.0),EV['end']-0.8,0.2); put(impact(),EV['end']+0.2,0.6)
# ---------- Original ambient score (A minor -> F -> C -> G), 72bpm
def note(f,dur,kind='pad'):
    n=int(dur*SR); t=np.arange(n)/SR
    if kind=='pad':
        x=sum(np.sin(2*np.pi*f*d*t+rng.uniform(0,6)) for d in (0.996,1.0,1.004))/3
        x+=0.25*sum(np.sin(2*np.pi*2*f*d*t) for d in (0.997,1.003))/2
        a=np.minimum(t/1.2,1)*np.minimum((dur-t)/1.2,1); return x*np.clip(a,0,1)
    if kind=='piano':
        x=np.sin(2*np.pi*f*t)+0.4*np.sin(2*np.pi*2*f*t)*np.exp(-t*3)+0.15*np.sin(2*np.pi*3*f*t)*np.exp(-t*5)
        return x*env(n,0.004,0.9)
    if kind=='sub': return np.sin(2*np.pi*f*t)*np.clip(np.minimum(t/0.3,1)*np.minimum((dur-t)/0.5,1),0,1)
mtof=lambda m:440*2**((m-69)/12)
prog=[[57,60,64],[53,57,60],[48,52,55],[55,59,62]]   # Am F C G
bar=60/72*4
mus=np.zeros(N); pno=np.zeros(N)
def madd(buf,x,t,g):
    s=int(t*SR); e=min(N,s+len(x)); 
    if s<N: buf[s:e]+=x[:e-s]*g
t=0.0;k=0
while t<TOTAL+bar:
    ch=prog[k%4]
    for m in ch: madd(mus,note(mtof(m),bar+1.2,'pad'),t,0.10)
    madd(mus,note(mtof(ch[0]-12),bar+0.5,'sub'),t,0.10)
    # arpeggio piano (8th notes) — sparse
    pat=[ch[0]+12,ch[1]+12,ch[2]+12,ch[1]+12+12, ch[2]+12,ch[1]+12,ch[0]+12+12,ch[2]+12]
    for i,m in enumerate(pat):
        if (k%2==1 or i%2==0): madd(pno,note(mtof(m),1.6,'piano'),t+i*bar/8,0.07)
    t+=bar;k+=1
mus=lp(mus,1800)
# automation: piano drops out during loss, returns at memories; swell at advice; end fade
tt=np.arange(N)/SR
def ramp(t,a,b,va,vb): return np.where(t<a,va,np.where(t>b,vb,va+(vb-va)*(t-a)/(b-a)))
pg=ramp(tt,EV['passed'],EV['passed']+0.6,1,0)*1+ramp(tt,clip('c14')['o0']-0.3,clip('c14')['o0']+1.0,0,1)
pg=np.where(tt<EV['passed'],1,np.where(tt<clip('c14')['o0']-0.3,ramp(tt,EV['passed'],EV['passed']+0.6,1,0),ramp(tt,clip('c14')['o0']-0.3,clip('c14')['o0']+1.0,0,1)))
mg=np.ones(N)*0.9
mg*=np.where((tt>EV['passed'])&(tt<clip('c14')['o0']),0.65,1)
mg*=ramp(tt,0,0.6,0.3,1)*ramp(tt,TOTAL-1.5,TOTAL,1,0)
music=(mus+pno*pg)*mg
music=reverb(music,0.35,2.5)[:N]
wr('sfx.wav',sfx*0.9); wr('music.wav',music/np.max(np.abs(music))*0.5)
print('sfx peak',np.abs(sfx).max())
