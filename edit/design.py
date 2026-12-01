"""Shared creative design: timing of graphics + sfx, derived from word timestamps."""
import json
TL=json.load(open('timeline.json'))
CLIPS=TL['clips']; WORDS=TL['words']; END=TL['end']; TOTAL=TL['total']; FPS=25
def clip(cid): return next(c for c in CLIPS if c['id']==cid)
def w(cid,text,nth=0):
    m=[x for x in WORDS if x['clip']==cid and x['w'].lower().strip('.,?!').startswith(text.lower())]
    return m[nth]
SECTIONS=[('hook',0),('title',clip('title')['o0']),('young',clip('c1')['o0']),('old',clip('c3')['o0']),('time',clip('c7')['o0']),
          ('love',clip('c9')['o0']),('memories',clip('c14')['o0']),('advice',clip('c17')['o0']),('end',clip('c21')['o0'])]
CHIPS=[('01','BEING YOUNG',clip('c1')['o0'],clip('c3')['o0']),('02','GROWING OLD',clip('c3')['o0'],clip('c7')['o0']),
       ('03','TIME',clip('c7')['o0'],clip('c9')['o0']),('04','LOVE & LOSS',clip('c9')['o0'],clip('c14')['o0']),
       ('05','MEMORIES',clip('c14')['o0'],clip('c17')['o0']),('06','ADVICE',clip('c17')['o0'],clip('c21')['o0'])]
# section transition times (whip)
WHIPS=[clip(c)['o0'] for c in ('title','c1','c3','c7','c9','c14','c17','c21')]
EV=dict(
  rich_hook=w('hook','rich')['o0'], happy_hook=w('hook','happy')['o0'],
  homework=w('c2','homework')['o0'],
  not_able=w('c4','not')['o0'], c4_end=clip('c4')['o1'],
  bend=w('c5','bend')['o0'], still=w('c6','still')['o0'],
  time1=w('c7','time')['o0'], imagination=w('c8','imagination')['o0'],
  love=w('c9','love')['o0'], passed=w('c10','passed')['o0'], died=w('c10','died')['o0'],
  cry=w('c11','cry')['o0'], life=w('c13','life')['o0'], memories=w('c14','memories')['o0'],
  remember=w('c15','remember')['o0'],
  rich=w('c17','rich')['o0'], happy1=w('c17','happy')['o0'], everybody=w('c17','everybody')['o0'], happy3=w('c17','happy',2)['o0'],
  hug=w('c18','hug')['o0'], be_yourself=w('c19','yourself')['o0'], successful=w('c20','successful')['o0'],
  keep_life=w('c21','life')['o0'], end=END,
)
KEYWORDS={'homework':'serif','young':'serif','old':'serif','stiff':'serif','time':'serif','imagination':'serif','love':'serif',
 'away':'serif','died':'serif','cry':'serif','life':'serif','memories':'serif','rich':'strike','happy':'serif','yourself':'serif',
 'successful':'serif','hug':'serif','floor':'serif','things':None}
if __name__=='__main__':
    for k,v in EV.items(): print(k,round(v,2))
