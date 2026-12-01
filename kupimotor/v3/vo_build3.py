"""Gideon VO: detect pauses, tighten them, snap category words + brand line onto a 140 BPM grid anchored on 'Ma'."""
import json, re, subprocess, numpy as np, wave
SR = 48000; OFFSET = 0.25; BPM = 140; BEAT = 60 / BPM; SRC = '../tts/vo3_gideon.mp3'
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', SRC, '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'], capture_output=True).stdout
a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768; dur = len(a) / SR
log = subprocess.run(['ffmpeg', '-nostdin', '-i', SRC, '-af', 'silencedetect=n=-40dB:d=0.12', '-f', 'null', '-'], capture_output=True, text=True).stderr
st = [float(x) for x in re.findall(r'silence_start: ([0-9.]+)', log)]; en = [float(x) for x in re.findall(r'silence_end: ([0-9.]+)', log)]
sil = [(s, e) for s, e in zip(st, en) if e < dur - 0.05]
words = [w for s in json.load(open(SRC + '.words.json')) for w in s['words']]
PAD = 0.06
segs = []; cur = 0.0
for s, e in sil: segs.append((cur, min(s + PAD, dur))); cur = max(e - PAD, 0)
segs.append((cur, dur))
def ov(w, c0, c1): return min(w['e'], c1) - max(w['s'], c0)
def seg_of(w): return max(segs, key=lambda p: ov(w, p[0], p[1]))
def key_of(c0, c1):
    ws = [w for w in words if seg_of(w) == (c0, c1)]; return (ws[0]['w'].strip(' ,.?!').lower() if ws else ''), ws
PHASE = OFFSET                                  # grid anchored on the first word
SNAP = {'motori', 'kvadovi', 'oprema', 'servisi', 'kupi'}
out = np.zeros(int(30 * SR)); cursor = OFFSET; placed = []
for c0, c1 in segs:
    k, ws = key_of(c0, c1)
    gap = 0.24 if placed else 0.0
    if k == 'kupi': gap = 0.36
    start = cursor + gap
    if k in SNAP and ws:
        onset_rel = max(ws[0]['s'], c0 + PAD) - c0
        cands = [PHASE + n * BEAT - onset_rel for n in range(200)]
        ok = [c for c in cands if cursor + 0.10 <= c <= cursor + 0.55]
        if ok: start = min(ok, key=lambda c: abs(c - (cursor + gap)))
    seg = a[int(c0 * SR):int(c1 * SR)].copy(); f = int(0.008 * SR); seg[:f] *= np.linspace(0, 1, f); seg[-f:] *= np.linspace(1, 0, f)
    s0 = int(start * SR); out[s0:s0 + len(seg)] += seg
    placed.append((c0, c1, start, k)); cursor = start + (c1 - c0)
DURATION = round(cursor + 3.4, 2)
out = out[:int(DURATION * SR)]
cues = []
for w in words:
    sg = seg_of(w); p = next(p for p in placed if (p[0], p[1]) == sg)
    ws_ = max(w['s'], p[0] + PAD * 0.8)
    cues.append(dict(w=w['w'].strip(), s=round(p[2] + ws_ - p[0], 3), e=round(p[2] + w['e'] - p[0], 3)))
# normalise Whisper spellings to the script
fix = {'Mas': 'Ma', 'ceomotosvet,': 'ceo', 'AI': 'eaj'}
cues2 = []
for c in cues:
    if c['w'] == 'ceomotosvet,':
        mid = c['s'] + (c['e'] - c['s']) * 0.28
        cues2 += [dict(w='ceo', s=c['s'], e=mid), dict(w='motosvet,', s=mid, e=c['e'])]
    else: cues2.append(dict(c, w=fix.get(c['w'], c['w'])))
json.dump(dict(bpm=BPM, phase=PHASE, offset=OFFSET, duration=DURATION, words=cues2), open('vo_cues.json', 'w'), ensure_ascii=False, indent=1)
y = (np.clip(out, -1, 1) * 32767).astype(np.int16); y = np.stack([y, y], 1)
with wave.open('vo_timeline_raw.wav', 'wb') as f: f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR); f.writeframes(y.tobytes())
print('DURATION', DURATION); print(' '.join(f"{c['w']}@{c['s']:.2f}" for c in cues2))
for k in ('motori,', 'kvadovi,', 'oprema,', 'servisi,', 'Kupi'):
    c = next(c for c in cues2 if c['w'] == k); print(k, round(((c['s'] - PHASE) / BEAT) % 1, 3), 'beat-phase (0 = on beat)')
