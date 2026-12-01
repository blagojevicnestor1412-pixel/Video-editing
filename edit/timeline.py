import json
exec(open('edl.py').read())
T=json.load(open('transcript.json')); W=[w for s in T for w in s['words']]
shots=json.load(open('shots.json'))
# fixups
FIX={'hook':(207.50,None),'c17':(207.50,None)}
SECTION={'hook':'hook','title':'title','c1':'young','c2':'young','c3':'old','c4':'old','c5':'old','c6':'old','c7':'time','c8':'time',
 'c9':'love','c10':'loss','c11':'loss','c12':'loss','c13':'loss','c14':'memories','c15':'memories','c17':'advice','c18':'advice','c19':'advice','c20':'advice','c21':'end'}
clips=[];t=0.0;words=[]
for cid,a,b,aud in EDL:
    fa,fb=FIX.get(cid,(None,None)); a=fa or a; b=fb or b
    segs=[]
    for s in shots[cid]:
        s0=max(s['t0'],a); s1=min(s['t1'],b)
        if s1-s0<0.3: continue
        lay='mcu' if s['fh']>=200 else 'wide'
        segs.append(dict(o0=round(t+s0-a,3),o1=round(t+s1-a,3),s0=s0,s1=s1,layout=lay,cx=s['cx'],cy=s['cy']))
    # stretch first/last seg to clip edges
    segs[0]['o0']=round(t,3); segs[0]['s0']=a; segs[-1]['o1']=round(t+b-a,3); segs[-1]['s1']=b
    clips.append(dict(id=cid,a=a,b=b,o0=round(t,3),o1=round(t+b-a,3),audio=aud,section=SECTION[cid],segs=segs))
    if aud:
        for w in W:
            if w['s']>=a-0.02 and w['e']<=b+0.05:
                words.append(dict(w=w['w'].strip(),o0=round(t+max(w['s'],a)-a,3),o1=round(t+min(w['e'],b)-a,3),clip=cid))
    t+=b-a
END=t; total=t+2.6
json.dump(dict(clips=clips,words=words,end=END,total=total),open('timeline.json','w'),indent=1)
for c in clips: print(c['id'],c['o0'],c['o1'],[ (s['layout'],round(s['o0'],2)) for s in c['segs']])
print('total',total)
