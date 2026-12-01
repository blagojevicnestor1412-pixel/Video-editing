"""Place the VO on the 140 BPM grid: split at natural pauses, snap category words + brand line onto beats."""
import json, subprocess, numpy as np, wave
SR = 48000; OFFSET = 0.25; BPM = 140; BEAT = 60 / BPM; DURATION = 22.0
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', '../tts/vo2_marcus.mp3', '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'], capture_output=True).stdout
a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
words = [w for s in json.load(open('../tts/vo2_marcus.mp3.words.json')) for w in s['words']]
sil = [(1.218, 1.472), (3.620, 3.810), (4.473, 4.663), (5.335, 5.506), (6.829, 7.017), (9.476, 9.680), (10.354, 10.550), (11.146, 11.369), (11.968, 12.161), (12.907, 13.126), (14.256, 14.478), (15.812, 16.043), (16.878, 17.076)]
cuts = [0.0] + [(s + e) / 2 for s, e in sil] + [len(a) / SR]
chunks = list(zip(cuts[:-1], cuts[1:]))
def first_word(c0, c1): return next(w for w in words if c0 - 0.05 <= w['s'] < c1)
# beat phase anchored on "Kupi" (brand line) -> downbeat
kupi = OFFSET + first_word(16.04, 16.88)['s']; PHASE = kupi % BEAT
snap_words = {'Motori', 'kvadovi', 'oprema', 'servisi', 'Kupi'}
out = np.zeros(int(DURATION * SR)); placed = []; prev_end = 0.0; shifts = []
for c0, c1 in chunks:
    w0 = first_word(c0, c1); key = w0['w'].strip(' ,.?!')
    shift = 0.0
    if key in snap_words:
        onset = OFFSET + w0['s']; target = PHASE + round((onset - PHASE) / BEAT) * BEAT; shift = target - onset
    start = OFFSET + c0 + shift
    if start < prev_end - 0.09: shift += prev_end - 0.09 - start; start = OFFSET + c0 + shift
    seg = a[int(c0 * SR):int(c1 * SR)].copy(); f = int(0.006 * SR); seg[:f] *= np.linspace(0, 1, f); seg[-f:] *= np.linspace(1, 0, f)
    s = int(start * SR); out[s:s + len(seg)] += seg[:len(out) - s]
    prev_end = start + (c1 - c0); shifts.append((c0, c1, shift))
cues = []
for w in words:
    sh = next(s for c0, c1, s in shifts if c0 - 0.05 <= w['s'] < c1)
    cues.append(dict(w=w['w'].strip(), s=round(OFFSET + w['s'] + sh, 3), e=round(OFFSET + w['e'] + sh, 3)))
json.dump(dict(bpm=BPM, phase=PHASE, offset=OFFSET, duration=DURATION, words=cues), open('vo_cues.json', 'w'), ensure_ascii=False, indent=1)
y = (np.clip(out, -1, 1) * 32767).astype(np.int16); y = np.stack([y, y], 1)
with wave.open('vo_timeline_raw.wav', 'wb') as f: f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR); f.writeframes(y.tobytes())
for c0, c1, s in shifts: print(f'{c0:6.2f}-{c1:6.2f} shift {s:+.3f}')
print(' '.join(f"{c['w']}@{c['s']:.2f}" for c in cues))
