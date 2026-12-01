"""v2 audio: original 140 BPM score + beat-locked SFX (all synthesized here) + mix."""
import json, numpy as np, sys
src = open('/home/user/Video-editing/kupimotor/project/audio.py').read()
lib = src.split('# ---------------------------------------------------------------- SFX timeline')[0].replace('from timing import *', 'DURATION = 22.0')
exec(lib)                                        # synth palette: whoosh, impact, bass_hit, tick, mech_click, gear_shift, ui_blip, pop, shimmer, riser, engine, reverb...
CJ = json.load(open('vo_cues.json')); BPM = CJ['bpm']; BEAT = 60 / BPM; PHASE = CJ['phase']; DURATION = CJ['duration']; N = int(DURATION * SR)
W = {}
for w in CJ['words']: W.setdefault(w['w'].lower().strip(',.?!'), []).append(w['s'])
c = lambda k, n=0: W[k][n]
SD = c('motori') - 0.22; SE = c('ceo') - 0.25; SF = c('kupi') - 0.3; SC = c('izdiktiraj') - 0.3

sfx = np.zeros(N)
def put(x, t, g=1.0):
    s = int(t * SR)
    if s >= N: print('skip sfx at', round(t, 2)); return
    if s < 0: x = x[-s:]; s = 0
    e = min(N, s + len(x)); sfx[s:e] += x[:e - s] * g
# A hook: rev + slams
put(engine(1.2, (2600, 11000, 5000), .3), 0.0, .5)
for k in ('ma', 'samo', 'gledam'): put(impact(1.0, 50), c(k) - .01, .55); put(whoosh(.25, True, 900, 8000), c(k) - .2, .3)
put(whoosh(.6, True, 250, 6000), 0.9, .55)
# B listings
put(whoosh(.5, True, 400, 7000), c('već') - .1, .5)
for i in range(5): put(pop(), c('već') + i * .045 + .2, .35)
put(whoosh(.35, False, 6000, 600), c('motor') - .2, .35); put(impact(1.0, 60), c('motor'), .45)
for k in range(10): put(tick(.9), c('motor') + k * .04, .5)
put(ui_blip(1400, 2100), c('motor') + .25, .4)
put(whoosh(.3, True, 800, 7000), c('kupuješ') - .15, .45); put(mech_click(), c('kupuješ') + .05, .5)
put(whoosh(.45, True, 300, 6000), c('prodaješ') - .1, .5); put(gear_shift(), c('prodaješ') + .35, .55)
# C AI
put(ui_blip(900, 1350), c('izdiktiraj') - .1, .5)
for i in range(4): put(pop(), c('opis') - .35 + i * .13 + .5, .25)
put(impact(1.2, 48), c('eaj') - .02, .5); put(shimmer(1.0), c('eaj') + .05, .7); put(mech_click(), c('eaj'), .4)
put(ui_blip(2000, 3000), c('eaj') + .35, .3); put(ui_blip(2200, 3300), c('eaj') + .55, .28)
put(whoosh(.35, True, 900, 7000), c('napraviš') - .15, .3); put(mech_click(), c('oglas'), .45)
# D categories on the beat
put(whoosh(.45, True, 300, 6000), SD - .15, .45)
for k in ('motori', 'kvadovi', 'oprema', 'servisi'):
    put(gear_shift(), c(k) - .01, .75); put(whoosh(.28, True, 500, 7000), c(k) - .26, .32); put(bass_hit(.6, 58), c(k), .35)
# E world
put(whoosh(.7, False, 6000, 200), SE - .05, .5); put(riser(1.4), c('jedna') - .85, .35)
put(impact(1.6, 44), c('jedna') + .55, .7); put(shimmer(.8), c('jedna') + .55, .4)
# F reveal
put(riser(1.0), SF - .9, .25)
put(impact(2.2, 40), c('kupi') - .03, 1.0); put(engine(1.1, (3000, 12000, 5200), .3), c('kupi') - .03, .5)
put(mech_click(), c('kupi') + .3, .7); put(ui_blip(1200, 1800), c('preuzmi') - .05, .45)
put(pop(), c('preuzmi') + .15, .4); put(pop(), c('preuzmi') + .23, .4); put(bass_hit(.8, 50), c('odmah'), .45)
END_HIT = PHASE + np.floor((DURATION - 1.4 - PHASE) / (4 * BEAT)) * 4 * BEAT
put(impact(1.8, 42), END_HIT, .55); put(engine(.9, (2500, 8000, 2200), .3), END_HIT, .25)

# ---------------- music (D minor, 140 BPM)
mus = np.zeros(N); drums = np.zeros(N); bass = np.zeros(N)
def madd(buf, x, t, g=1.0):
    s = int(t * SR)
    if s >= N or s + len(x) <= 0: return
    if s < 0: x = x[-s:]; s = 0
    e = min(N, s + len(x)); buf[s:e] += x[:e - s] * g
mtof = lambda m: 440 * 2 ** ((m - 69) / 12)
def kick():
    n = int(.4 * SR); t = tt(n); return np.tanh(2.2 * np.sin(2 * np.pi * (46 + 140 * np.exp(-t * 38)) * t) * np.exp(-t * 8)) + hp(rng.standard_normal(n), 3000) * np.exp(-t * 220) * .25
def clap():
    n = int(.35 * SR); t = tt(n); x = bp(rng.standard_normal(n), 900, 5000)
    e = sum(np.exp(-np.maximum(t - o, 0) * 70) * (t >= o) for o in (0, .01, .02)) + np.exp(-np.maximum(t - .028, 0) * 11) * (t >= .028) * .6
    return reverb(x * e, .25) * .55
def hat(open_=False):
    n = int((.18 if open_ else .05) * SR); t = tt(n); return hp(rng.standard_normal(n), 7500) * np.exp(-t * (18 if open_ else 90)) * .32
def reese(f, d):   # rolling detuned saw bass
    n = int(d * SR); t = tt(n); x = sum(2 * ((f * k * t) % 1) - 1 for k in (1.0, 1.006, 0.994)) / 3
    e = np.exp(-t * 9); x = lp(x, 380, 2) * (1 - e) + lp(x, 1300, 2) * e; return np.tanh(x * 1.8) * np.clip(np.minimum(t / .004, 1) * np.minimum((d - t) / .02, 1), 0, 1)
def stab(freqs, d=.35):
    n = int(d * SR); t = tt(n); x = sum(2 * ((f * t) % 1) - 1 for f in freqs) / len(freqs)
    return lp(x, 2600) * np.exp(-t * 7)
PROG = [[50, 53, 57, 62], [46, 50, 53, 58], [41, 45, 48, 53], [48, 52, 55, 60]]   # Dm Bb F C
ROOT = [38, 34, 41, 36]
bar = 4 * BEAT; tb = PHASE - bar * np.ceil(PHASE / bar); k = 0
while tb < DURATION:
    ch = PROG[k % 4]
    for i in range(8):                                   # rolling 8th-note bass
        tt8 = tb + i * BEAT / 2
        if SC + 0.1 <= tt8 < SD - 0.25 and i % 2: continue
        madd(bass, reese(mtof(ROOT[k % 4] + (12 if i % 4 == 3 else 0)), BEAT / 2 * .92), tt8, .32)
    for i in (0, 3, 6):                                   # syncopated chord stabs
        madd(mus, stab([mtof(m + 12) for m in ch]), tb + i * BEAT / 2, .14 if tb >= 1.4 else .08)
    tb += bar; k += 1
def grid(a, b, step):
    s = PHASE + np.ceil((a - PHASE) / step) * step; out = []
    while s < b: out.append(s); s += step
    return out
for b in grid(0.0, DURATION - 0.6, BEAT):
    if c('kupi') - 1.0 <= b < c('kupi') - .02: continue                 # drop-out before the logo hit
    madd(drums, kick(), b, .62)
    if int(round((b - PHASE) / BEAT)) % 2 == 1 and b > 1.3: madd(drums, clap(), b, .5)
for b in grid(1.3, DURATION - 0.6, BEAT / 4):
    if c('kupi') - 1.0 <= b < c('kupi'): continue
    i = int(round((b - PHASE) / (BEAT / 4)))
    madd(drums, hat(i % 4 == 2), b + .004, .55 if i % 2 else .3)
for i, b in enumerate(grid(c('kupi') - 1.0, c('kupi') - .02, BEAT / 4)): madd(drums, clap(), b, .1 + .35 * i / 10)   # snare roll
# lowpass sweep during the AI section keeps energy but clears space for the VO
sec = (np.arange(N) / SR); filt = lp(mus + bass, 900)
m = np.clip(np.minimum((sec - SC) / .3, (SD - .2 - sec) / .3), 0, 1)
music = (mus + bass) * (1 - m) + filt * m + drums
music = reverb(music, .18)
music *= np.clip(np.minimum(sec / .05, 1) * np.minimum((DURATION - sec) / .6, 1), 0, 1)
music = np.tanh(music * 1.3) / 1.3
import os; os.makedirs('stems', exist_ok=True)
wr('stems/music.wav', music / np.abs(music).max() * .75); wr('stems/sfx.wav', sfx / np.abs(sfx).max() * .85)
print('ok', BPM, round(PHASE, 3), 'end hit', round(END_HIT, 2))
