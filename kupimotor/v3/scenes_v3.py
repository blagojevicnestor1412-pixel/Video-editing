"""KupiMotor — fast cut (22 s, 60 fps, 1080x1920). Beat-synced 3D motion graphics, real app assets only."""
import sys, os, math, json, subprocess, numpy as np, cv2
sys.path.insert(0, '/home/user/Video-editing/kupimotor/project')
from PIL import Image
from engine import *
import scenes as S1mod                      # reuse verified asset loaders (real screens, cards, logo, badges)
SCR, CARDS, SHARE, LOGO, LOGO_WH, BADGES = S1mod.SCR, S1mod.CARDS, S1mod.SHARE, S1mod.LOGO, S1mod.LOGO_WH, S1mod.BADGES
BG, VIG, GRAIN, light, draw_hero, chip_rgba, RAW = S1mod.BG, S1mod.VIG, S1mod.GRAIN, S1mod.light, S1mod.draw_hero, S1mod.chip_rgba, S1mod.RAW

V2 = '/home/user/Video-editing/kupimotor/v3/'
CJ = json.load(open(V2 + 'vo_cues.json'))
FPS = 60; DUR = CJ['duration']; BEAT = 60 / CJ['bpm']; PHASE = CJ['phase']
WORDS = CJ['words']
def cue(word, n=0):
    m = [w for w in WORDS if w['w'].lower().strip(',.?!') == word.lower()]; return m[n]['s']
C = dict(ma=cue('ma'), samo=cue('samo'), gledam=cue('gledam'), a1=cue('a'), vec=cue('već'), biras=cue('biraš'), sledeci=cue('sledeći'), motor=cue('motor'),
         kupujes=cue('kupuješ'), prodajes=cue('prodaješ'), izdiktiraj=cue('izdiktiraj'), opis=cue('opis'), ai=cue('eaj'), pomogne=cue('pomogne'),
         napravis=cue('napraviš'), oglas=cue('oglas'), motori=cue('motori'), kvadovi=cue('kvadovi'), oprema=cue('oprema'), servisi=cue('servisi'),
         ceo=cue('ceo'), motosvet=cue('motosvet'), jedna=cue('jedna'), aplikacija=cue('aplikacija'), kupi=cue('kupi'), preuzmi=cue('preuzmi'), odmah=cue('odmah'))
SB, SC, SD, SE, SF = C['a1'] - 0.12, C['izdiktiraj'] - 0.3, C['motori'] - 0.22, C['ceo'] - 0.25, C['kupi'] - 0.3

# ------------------------------------------------------------------ v3 capture layer (Blender export)
MODE = 'full'          # 'rec' -> record 3D + draw bg/shadows only, 'ov' -> overlays only on OV_BASE
OV_BASE = 0.0; REC = None
def phone_front(scr, glare=0.0, screen_overlay=None): return scr
def _shadow(dst, cam, center, scale, alpha):
    c = np.asarray(center, float); pc = cam.to_cam(c + np.array([0, 60 * scale, 140 * scale]))
    if pc[2] <= 60 or alpha < 0.01: return
    (sx, sy), z = cam.project(pc[None])[0][0], pc[2]; k = cam.f / z * scale; sh = np.zeros((H // 4, W // 4), np.float32)
    cv2.ellipse(sh, (int(sx / 4), int(sy / 4)), (max(1, int(PW * .55 * k / 4)), max(1, int(PH * .5 * k / 4))), 0, 0, 360, 1.0, -1)
    sh = cv2.resize(cv2.GaussianBlur(sh, (0, 0), 18 * k + 2), (W, H)); dst *= (1 - 0.55 * alpha * sh)[..., None]
def draw_phone(dst, cam, front, center, rotd, scale=1.0, alpha=1.0, oid='phone', focus=None, dof=0.0, shadow=True, **kw):
    if REC is not None: REC.append(dict(kind='phone', oid=oid, center=[float(v) for v in center], rot=[float(v) for v in rotd], scale=float(scale), alpha=float(alpha), focus=focus, screen=front))
    if MODE == 'rec' and shadow: _shadow(dst, cam, center, scale, alpha)
def draw_quad(dst, cam, tex, center, size, rotd=(0, 0, 0), alpha=1.0, focus=None, dof=0.0, oid='quad', texname='?', **kw):
    if REC is not None: REC.append(dict(kind='quad', oid=oid, tex=texname, center=[float(v) for v in center], size=[float(v) for v in size], rot=[float(v) for v in rotd], alpha=float(alpha), focus=focus))
def draw_hero(dst, cam, txt, size, center, rotd=(0, 0, 0), alpha=1.0, focus=None, dof=0.0, depth=26, color=(255, 255, 255), oid=None, layers=6, **kw):
    if REC is not None: REC.append(dict(kind='hero', oid=oid or 'hero_' + txt, txt=txt, size=float(size), center=[float(v) for v in center], rot=[float(v) for v in rotd], alpha=float(alpha), depth=float(depth), color=list(color), focus=focus))
def texname_of(name): return ('card_' + name) if name in CARDS else name

def tile_tex(name, r=26):
    im = Image.open(A_UI + name + '.png').convert('RGB'); w, h = im.size; pad = 30
    arr = np.zeros((h + 2 * pad, w + 2 * pad, 4), np.float32); m = rrect_mask(w - 8, h - 8, r); m = np.pad(m, 4)
    sh = np.zeros(arr.shape[:2], np.float32); sh[pad + 12:pad + 12 + h, pad:pad + w] = m; arr[..., 3] = cv2.GaussianBlur(sh, (0, 0), 12) * .5
    reg = arr[pad:pad + h, pad:pad + w]; reg[..., :3] = reg[..., :3] * (1 - m[..., None]) + np.asarray(im, np.float32) * m[..., None]; reg[..., 3] = np.maximum(reg[..., 3], m)
    return Tex(arr), (w + 2 * pad, h + 2 * pad)
A_UI = ROOT + 'assets/ui/'
TILES = {k: tile_tex(k) for k in ('tab_moto', 'tab_atv', 'tab_oprema', 'tile_servis', 'tile_gume', 'tile_delovi', 'tile_detailing', 'tile_oklopi')}

# VO envelope for the waveform
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', V2 + 'vo_timeline_raw.wav', '-ac', '1', '-ar', '6000', '-f', 's16le', '-'], capture_output=True).stdout
_a = np.abs(np.frombuffer(raw, np.int16).astype(np.float32) / 32768); ENV = np.array([_a[i:i + 100].mean() for i in range(0, len(_a), 100)]); ENV /= ENV.max()
def env_at(t): i = int(t * 60); return float(ENV[i]) if 0 <= i < len(ENV) else 0.0

def beat_pulse(t, decay=7.0):
    k = (t - PHASE) / BEAT; ph = (k - math.floor(k)) * BEAT; return math.exp(-ph * decay)
def shake(t, events, amp=9.0):
    sx = sy = 0.0
    for e in events:
        d = t - e
        if 0 <= d < 0.25:
            a = amp * math.exp(-d * 18); sx += a * math.sin(d * 90); sy += a * math.cos(d * 77)
    return sx, sy
SLAMS = [C['ma'], C['samo'], C['gledam'], C['ai'], C['jedna'] + 0.55, C['kupi']]

# ------------------------------------------------------------------ camera
def cam_state(t):
    x = y = 0.0; z = -1500.0; yaw = pitch = roll = 0.0
    yaw += math.sin(t * 0.9) * 1.6; pitch += math.cos(t * 0.7) * 1.0          # never fully static
    if t < SB:
        z = mix(-1650, -1450, eio(lin(t, 0, SB))); roll = mix(-2.5, 0, eoexp(lin(t, 0, 0.8)))
    elif t < SC:
        k = (t - SB) / (SC - SB)
        yaw += mix(0, 9, eio(k)); x = mix(0, 160, eio(k)); z = mix(-1450, -1350, eio(lin(t, C['vec'], C['motor'])))
        z = mix(z, -1350, eioexp(lin(t, C['motor'] - 0.15, C['motor'] + 0.2)))
    elif t < SD:
        z = mix(-1350, -1320, eio(lin(t, SC, C['ai']))); z = mix(z, -1420, eio(lin(t, C['ai'], SD)))
        yaw += mix(9, -4, eio(lin(t, SC, SD))); x = mix(160, 0, eio(lin(t, SC, SC + 0.7)))
    elif t < SE:
        cues = [C['motori'], C['kvadovi'], C['oprema'], C['servisi']]
        xx = mix(0, LX[0], eio(lin(t, SD, SD + 0.45)))
        for i in range(1, 4): xx = mix(xx, LX[i], eio(lin(t, cues[i] - 0.28, cues[i] + 0.1)))
        x = xx; z = mix(-1420, -1380, eio(lin(t, SD, SD + 0.45))); yaw += mix(-4, 0, eio(lin(t, SD, SD + 0.45))) - (xx - mix(LX[0], LX[3], lin(t, SD, SE))) * 0.004 * eio(lin(t, SD, SD + 0.45))
    elif t < SF:
        k = eioexp(lin(t, SE, C['motosvet'] + 0.3)); z = mix(-1380, -2500, k); x = mix(LX[3], 0, EX(t)); yaw += mix(0, 14, eio(lin(t, SE, C['jedna'])))
        imp = eioexp(lin(t, C['jedna'] - 0.1, C['aplikacija'] + 0.3)); z = mix(z, -1350, imp); yaw = mix(yaw, 0, imp)
    else:
        k = eio(lin(t, SF, SF + 0.8)); z = mix(-1350, -1500, k) + 140 * eio(lin(t, SF + 0.8, DUR)); y = mix(0, -40, k); pitch += mix(0, 1.5, k)
        yaw += 3 * math.sin((t - SF) * 0.8)
    sx, sy = shake(t, SLAMS)
    return Cam((x + sx, y + sy, z), yaw, pitch, roll)

# ------------------------------------------------------------------ objects
def card_pose(i, t):
    """B: listings burst out of the phone into a rotating helix; hero Ducati lands on 'motor'."""
    t0 = C['vec'] - 0.05 + i * 0.045; burst = eoexp(lin(t, t0, t0 + 0.55))
    spin = 220 * eio(lin(t, t0, C['motor'])) + 25 * (t - t0)              # speed ramp: fast then settles
    th = math.radians(i * 72 + spin)
    R, Rz = 640, 460; yv = [-360, 300, -80, 380, -260][i]
    orbit = np.array([R * math.sin(th), yv + 60 * math.sin(t * 2 + i), 300 - Rz * math.cos(th)])
    start = np.array([0, 60, 20.0]); pos = start + (orbit - start) * burst
    rotd = (6 * math.sin(t + i), -math.degrees(th) * 0.4, 4 * math.sin(t * 1.3 + i)); scale = mix(0.2, 0.92, burst); al = clamp(burst * 3)
    if i == 0:   # hero: Ducati
        h = eioexp(lin(t, C['motor'] - 0.18, C['motor'] + 0.12))
        cm = cam_state(t); tgt = cm.pos + cm.R @ np.array([0, 40, 1000.0])
        pos = pos + (tgt - pos) * h; rotd = mixv(rotd, (3, -8 + 4 * math.sin(t * 2), 0), h); scale = mix(scale, 1.0, h)
        flip = eioexp(lin(t, C['kupujes'] - 0.1, C['kupujes'] + 0.25))
        rotd = (rotd[0], rotd[1] + 180 * flip, rotd[2])
        out = eioexp(lin(t, C['prodajes'] - 0.05, C['prodajes'] + 0.3))
        pos = pos + np.array([-1100, -200, -100]) * out; rotd = (rotd[0], rotd[1], rotd[2] + 35 * out)
        return pos, rotd, scale, al, ('bmw' if flip > 0.5 else 'ducati')
    dim = eio(lin(t, C['motor'] - 0.2, C['motor'] + 0.1)) * 0.5
    out = eioexp(lin(t, C['prodajes'] - 0.1, C['prodajes'] + 0.35))
    pos = pos + np.array([math.copysign(1300, pos[0] if pos[0] else 1), 200, -300]) * out
    return pos, rotd, scale, al * (1 - dim) * (1 - out), ['ducati', 'bmw', 'yamaha', 'triumph', 'sym'][i]

def EX(t): return eio(lin(t, SE, SE + 0.5))
def pose_C(t):
    bob = math.sin(t * 2.1) * 10
    lean = eio(lin(t, SC, SC + 0.4)) * (1 - eio(lin(t, C['ai'], C['ai'] + 0.4)))
    return (0, 40 + bob - 70 * lean, 0), (4, -8 + 7 * math.sin(t * 1.4), 0)
def phone_pose(t):
    bob = math.sin(t * 2.1) * 10
    if t < SB + 0.1:
        p = eoexp(lin(t, 0.95, 1.5))
        return dict(center=(mix(1100, 0, p), mix(420, 70, p) + bob * p, mix(500, 0, p)), rot=(mix(18, 5, p), mix(80, -12, p), mix(-25, 0, p)), screen='feed', alpha=float(t > 0.93))
    if t < SC + 0.25:
        back = eio(lin(t, C['vec'], C['vec'] + 0.4)); z = mix(0, 380, back)
        z = mix(z, 700, eio(lin(t, C['motor'] - 0.2, C['motor'] + 0.1)))
        swing = eio(lin(t, C['prodajes'] + 0.05, SC + 0.25))
        cC, rC = pose_C(t); wob = 10 * math.sin(t) * eio(lin(t, SB, SB + 0.9))
        c = (0, mix(70 + bob, cC[1], swing), mix(z, 0, swing)); r = (mix(5, rC[0], swing), mix(-12 + wob, rC[1], swing) + 360 * swing, 0)
        return dict(center=c, rot=r, screen='feed' if swing < .5 else 'form', alpha=1.0 - 0.45 * eio(lin(t, C['motor'] - 0.2, C['motor'] + 0.1)) * (1 - swing))
    if t < SD:
        scr = 'form'
        if t >= C['izdiktiraj'] - 0.15: scr = 'listen'
        if t >= C['opis'] + 0.4: scr = 'typed'
        if t >= C['napravis'] - 0.1: scr = 'aires'
        cC, rC = pose_C(t)
        return dict(center=cC, rot=rC, screen=scr, alpha=1.0)
    return None

LINE = [('MOTORI', 'fav', 'motori'), ('KVADOVI', 'kvad', 'kvadovi'), ('OPREMA', 'oprema', 'oprema'), ('SERVISI', 'usluge', 'servisi')]
LX = [-930, -310, 310, 930]
ACCENTS = {0: [('ducati', -330, -330, 0.55), ('tab_moto', 330, 420, 0.9)], 1: [('tab_atv', -320, 420, 0.9)],
           2: [('tab_oprema', 330, -380, 0.9)], 3: [('tile_servis', -330, -300, 0.95), ('tile_gume', 330, 330, 0.95), ('tile_delovi', -300, 420, 0.9)]}

# ------------------------------------------------------------------ kinetic captions (word-synced)
GROUPS = [[('a', 'a1'), ('već', 'vec'), ('biraš', 'biras')], [('sledeći', 'sledeci'), ('motor.', 'motor')],
          [('opis', 'opis')], [('a', None), ('AI', 'ai'), ('ti', None)], [('pomogne', 'pomogne'), ('da', None)], [('napraviš', 'napravis'), ('oglas.', 'oglas')]]
WORD_T = {}
for w in WORDS: WORD_T.setdefault(w['w'].lower().strip(',.?!'), []).append(w['s'])
def group_times():
    out = []; used = {}
    seq = ['a', 'već', 'biraš', 'sledeći', 'motor', 'opis', 'a', 'eaj', 'ti', 'pomogne', 'da', 'napraviš', 'oglas']
    for k in seq:
        i = used.get(k, 0); out.append(WORD_T[k][i]); used[k] = i + 1
    return out
GT = group_times()
GRP = [[0, 1, 2], [3, 4], [9, 10], [11, 12]]
GTXT = ['a', 'već', 'biraš', 'sledeći', 'motor.', 'opis,', 'a', 'AI', 'ti', 'pomogne', 'da', 'napraviš', 'oglas.']
KEY = {'biraš', 'motor.', 'AI', 'oglas.', 'opis,'}
def draw_words(d, t):
    for gi, idx in enumerate(GRP):
        a = GT[idx[0]] - 0.04; b = GT[GRP[gi + 1][0]] - 0.04 if gi + 1 < len(GRP) else GT[idx[-1]] + 0.6
        if gi == 1: b = min(b, C['kupujes'] - 0.1)
        if not (a <= t < b): continue
        sprs = [text_rgba(GTXT[i], F_UNB, 70, BLUE if GTXT[i] in KEY else (255, 255, 255), var='Black') for i in idx]
        pad = int(70 * .3); tot = sum(s.shape[1] - 2 * pad for s in sprs) + 26 * (len(sprs) - 1); x = 540 - tot / 2
        for s, i in zip(sprs, idx):
            p = (t - GT[i] + 0.03) / 0.16
            if p > 0:
                sc = 0.6 + 0.4 * eoback(p, 2.2); al = clamp(p * 2.5) * clamp((b - t) / 0.06)
                cx = x + (s.shape[1] - 2 * pad) / 2
                sh = s.copy(); sh[..., :3] = 0; sh[..., 3] = cv2.GaussianBlur(sh[..., 3], (0, 0), 8) * .8
                pastec(d, sh, cx, 300 + 6, al, sc); pastec(d, s, cx, 300 + (1 - eo3(p)) * 26, al, sc)
            x += s.shape[1] - 2 * pad + 26
        return

def slam_word(d, txt, t0, cx, cy, size, color=(255, 255, 255), t1=None, rot=0.0):
    if t < t0 - 0.02 if False else None: pass
def big_word(d, t, txt, t0, t1, cx, cy, size, color=(255, 255, 255)):
    if not (t0 - 0.02 <= t < t1): return
    p = (t - t0 + 0.02) / 0.18; out = eio(lin(t, t1 - 0.12, t1))
    s = text_rgba(txt, F_UNB, size, color, var='Black')
    sc = 1.6 - 0.6 * eoback(p, 1.8); al = clamp(p * 3) * (1 - out)
    pastec(d, glow(s, 24, BLUE, .7), cx, cy, al * .5 * (1 - clamp(p - 1)) + .2 * al, sc, add=True)
    pastec(d, s, cx, cy - out * 30, al, sc)

# ------------------------------------------------------------------ frame
def render_t(t):
    global t_
    cam = cam_state(t); d = BG.copy() if MODE != 'ov' else np.full((H, W, 3), OV_BASE, np.float32); objs, ov = [], []
    bp = beat_pulse(t)
    if MODE != 'ov': d += light(540, 980, 680, 820, BLUE, 0.15 + 0.07 * bp)
    # ---------------- A: hook type
    if t < SB + 0.5:
        push = eio(lin(t, 0.95, 1.45)); gone = eio(lin(t, SB, SB + 0.4))
        for txt, key, (x, y) in S1mod.S1_WORDS:
            p = lin(t, C[key] - 0.06, C[key] + 0.2)
            if p <= 0: continue
            size = 124 if txt != 'GLEDAM.' else 160
            z = mix(-900, 0, eoexp(p)); s_ = 1 + 0.25 * (1 - eoback(p, 2.5)) if p < 1 else 1.0
            z = mix(z, 900, push) + 1600 * gone; yy_ = mix(y, y - 900 + (40 if txt == 'GLEDAM.' else 0), push)
            al = clamp(p * 4) * (1 - gone)
            objs.append((float(cam.to_cam((x, yy_, z))[2]), lambda dd, c, txt=txt, size=size, x=x, yy_=yy_, z=z, al=al:
                         draw_hero(dd, c, txt, size, (x, yy_, z), (0, 0, 0), al, focus=1500, dof=1.6, depth=34, oid='hero_' + txt)))
        for e in (C['ma'], C['samo'], C['gledam']):
            q = t - e
            if 0 <= q < 0.3 and MODE != 'ov': d += light(540, 860, 900, 600, BLUE, 0.35 * math.exp(-q * 12))
    # ---------------- B: listings helix + hero callouts + Kupuješ/Prodaješ
    if SB - 0.2 <= t < SC + 0.4:
        for i in range(5):
            if t < C['vec'] - 0.05 + i * 0.045: continue
            pos, rotd, scale, al, name = card_pose(i, t)
            if al < 0.01: continue
            tex, (w, h) = CARDS[name]
            if i == 0 and 90 < (rotd[1] % 360) < 270: rotd = (rotd[0], rotd[1] + 180, rotd[2])   # show front after flip
            fz = float(cam.to_cam(card_pose(0, t)[0])[2]) if t > C['motor'] - .2 else 1750
            objs.append((float(cam.to_cam(pos)[2]), lambda dd, c, tex=tex, w=w, h=h, pos=pos, rotd=rotd, scale=scale, al=al, fz=fz, i=i, name=name:
                         draw_quad(dd, c, tex, pos, (w * scale, h * scale), rotd, al, focus=fz, dof=1.0, oid=f'card_{i}', texname='card_' + name)))
        hp = eio(lin(t, C['motor'] - 0.05, C['motor'] + 0.12)) * (1 - eio(lin(t, C['kupujes'] - 0.12, C['kupujes'])))
        if hp > 0.01:
            def callouts(dd, c, hp=hp):
                p = lin(t, C['motor'], C['motor'] + 0.4); v = int(round(22800 * eo3(p) / 100) * 100)
                s = text_rgba(f'{v:,}'.replace(',', '.'), F_UNB, 120, (255, 255, 255), var='Black'); e = text_rgba('EUR', F_UNB, 50, BLUE, var='Bold')
                x = 540 - (s.shape[1] + e.shape[1] - 60) / 2; y = 465
                paste(dd, glow(s, 22, BLUE, .6), x - 55, y - s.shape[0] / 2 - 55, hp * .5, add=True)
                paste(dd, s, x, y - s.shape[0] / 2, hp); paste(dd, e, x + s.shape[1] - 50, y - e.shape[0] / 2 + 15, hp)
                q = eoback(lin(t, C['motor'] + 0.15, C['motor'] + 0.4), 2)
                k = text_rgba('6.700 km', F_UNB, 62, (255, 255, 255), var='Black'); w2, h2 = k.shape[1] + 20, 104
                pill = np.zeros((h2, w2, 4), np.float32); pill[..., :3] = BLUE; pill[..., 3] = rrect_mask(w2, h2, 52); paste(pill, k, 10, h2 / 2 - k.shape[0] / 2)
                pastec(dd, pill, 540, 1520, clamp(q) * hp, 0.7 + 0.3 * q)
            ov.append(callouts)
        if C['kupujes'] - 0.05 <= t < SC + 0.3:
            ov.append(lambda dd, c: big_word(dd, t, 'KUPUJEŠ?', C['kupujes'], C['prodajes'] + 0.3, 540, 290, 100, (255, 255, 255)))
            ov.append(lambda dd, c: big_word(dd, t, 'PRODAJEŠ?', C['prodajes'], SC + 0.25, 540, 400, 100, BLUE))
    # ---------------- phone (A-C)
    ph = phone_pose(t)
    if ph and ph['alpha'] > 0.01:
        front = phone_front(SCR[ph['screen']], glare=300 + 600 * math.sin(t * 0.9))
        objs.append((float(cam.to_cam(ph['center'])[2]), lambda dd, c, front=front, ph=ph: draw_phone(dd, c, front, ph['center'], ph['rot'], 0.8, ph['alpha'], focus=1500, dof=0.25, oid='phone_main')))
    # ---------------- C: dictation + AI
    if ph and SC <= t < SD:
        cc, rr = ph['center'], ph['rot']
        def sp(u, v, cam=cam, cc=cc, rr=rr): return cam.project(cam.to_cam(screen_to_world(cc, rr, 0.8, u, v))[None])[0][0]
        ov.append(lambda dd, c: big_word(dd, t, 'IZDIKTIRAJ', C['izdiktiraj'], C['ai'] - 0.12, 540, 300, 104, (255, 255, 255)))
        ov.append(lambda dd, c: big_word(dd, t, 'OPIS', C['opis'], C['ai'] - 0.12, 540, 425, 104, BLUE))
        w0, w1 = C['izdiktiraj'] - 0.2, C['ai'] + 0.2
        if w0 <= t < w1:
            al = eo3(lin(t, w0, w0 + 0.2)) * (1 - eo3(lin(t, w1 - 0.25, w1)))
            def wave(dd, c, al=al):
                n = 54; bw, gap = 12, 6; x0 = 540 - n * (bw + gap) / 2; lay = np.zeros((400, W, 4), np.float32)
                for i in range(n):
                    tt_ = t - abs(i - n / 2) / (n / 2) * 0.3; a_ = env_at(tt_) ** 0.7 * (0.3 + 0.7 * math.exp(-((i - n / 2) / (n / 3)) ** 2))
                    hh = 8 + a_ * 170; x = int(x0 + i * (bw + gap)); cv2.rectangle(lay, (x, int(200 - hh)), (x + bw, int(200 + hh)), (0, 137, 255, 1.0), -1, cv2.LINE_AA)
                g = lay.copy(); g[..., 3] = cv2.GaussianBlur(lay[..., 3], (0, 0), 14)
                paste(dd, g, 0, 1500 - 200, al * .8, add=True); paste(dd, lay, 0, 1500 - 200, al)
            ov.append(wave)
            if ph['screen'] == 'listen':
                bx, by = sp(0.28, 0.60)
                ov.append(lambda dd, c, bx=bx, by=by: [cv2.circle(dd, (int(bx), int(by)), int(20 + ((t - w0) * 1.6 - k / 3) % 1 * 90), tuple(float(v) * (1 - ((t - w0) * 1.6 - k / 3) % 1) for v in BLUE), 3, cv2.LINE_AA) for k in range(3)])
            for i, txt in enumerate(RAW):
                ts = C['opis'] - 0.35 + i * 0.13; q = lin(t, ts, ts + 0.55)
                if 0 < q < 1:
                    tx, ty = sp(0.5, 0.48); sx0 = 540 + (-250, 230, -190, 220)[i]
                    x = mix(sx0, tx, eio(q)); y = mix(1480, ty, eio(q)) - math.sin(math.pi * q) * 140
                    spr = chip_rgba(txt, size=36)
                    ov.append(lambda dd, c, spr=spr, x=x, y=y, q=q: pastec(dd, spr, x, y, clamp(q * 5) * (1 - ei3(q)), mix(1.0, 0.4, eio(q))))
        if C['ai'] - 0.05 <= t < C['oglas'] + 0.3:
            # giant 3D "AI" behind the phone
            p = eoexp(lin(t, C['ai'] - 0.05, C['ai'] + 0.25)); out = eio(lin(t, C['oglas'], C['oglas'] + 0.3))
            objs.append((float(cam.to_cam((0, -120, 520))[2]), lambda dd, c, p=p, out=out: draw_hero(dd, c, 'AI', 920, (0, -680, mix(1400, 520, p)), (0, mix(-30, 0, p), 0), clamp(p * 2) * (1 - out) * 0.95, focus=1500, dof=0.5, depth=60, color=(0, 137, 255), layers=8, oid='hero_AI')))
            bx, by = sp(0.5, 0.83); q = lin(t, C['ai'], C['ai'] + 0.4)
            if q < 1 and ph['screen'] == 'typed': ov.append(lambda dd, c, bx=bx, by=by, q=q: cv2.circle(dd, (int(bx), int(by)), int(18 + 70 * eo3(q)), (255 * (1 - q),) * 3, 4, cv2.LINE_AA))
            qb = lin(t, C['ai'] + 0.05, C['napravis'] + 0.1)
            if 0 < qb < 1:
                p0, p1 = sp(0, mix(-0.05, 1.05, eio(qb)) - 0.04), sp(1, mix(-0.05, 1.05, eio(qb)))
                def beam(dd, c, p0=p0, p1=p1, qb=qb):
                    lay = np.zeros((H, W), np.float32); cv2.line(lay, (int(p0[0]), int(p0[1])), (int(p1[0]), int(p1[1])), 1.0, 5, cv2.LINE_AA)
                    dd += ((lay * .9 + cv2.GaussianBlur(lay, (0, 0), 22) * 2.5) * math.sin(math.pi * qb))[..., None] * np.array([90, 180, 255], np.float32) * .55
                ov.append(beam)
            for i, (old, new, side, y0) in enumerate([('Kapović', 'Akrapovič', -1, 760), ('dijete', 'dete', 1, 1100)]):
                ts = C['ai'] + 0.15 + i * 0.18; te = C['oglas'] + 0.25
                if ts <= t < te:
                    def corr(dd, c, ts=ts, te=te, old=old, new=new, side=side, y0=y0):
                        a_ = clamp(lin(t, ts, ts + 0.12)) * (1 - eio(lin(t, te - 0.2, te))); x = 540 + side * 330 + side * (1 - eo3(lin(t, ts, ts + 0.25))) * 140
                        o = chip_rgba(old, fg=(160, 164, 175), bg=(30, 32, 38), size=46); n2 = chip_rgba(new, fg=(255, 255, 255), bg=BLUE, fnt=F_IB, size=46)
                        sw = eio(lin(t, ts + 0.22, ts + 0.45))
                        if sw < 1:
                            pastec(dd, o, x, y0, a_ * (1 - sw))
                            cv2.line(dd, (int(x - o.shape[1] / 2 + 14), int(y0)), (int(x - o.shape[1] / 2 + 14 + (o.shape[1] - 28) * min(1, sw * 2)), int(y0)), (230, 230, 235), 3, cv2.LINE_AA)
                        if sw > 0: pastec(dd, glow(n2, 14, BLUE, .7), x, y0, a_ * sw * .6, add=True); pastec(dd, n2, x, y0, a_ * sw, 0.8 + 0.2 * eoback(sw, 2))
                    ov.append(corr)
        if t >= C['napravis'] - 0.1:
            q = lin(t, C['napravis'], C['napravis'] + 0.3); out = eio(lin(t, SD - 0.25, SD))
            pts = np.array([sp(0.03, 0.465), sp(0.97, 0.465), sp(0.97, 0.892), sp(0.03, 0.892)], np.int32)
            def hl(dd, c, pts=pts, q=q, out=out):
                lay = np.zeros((H, W), np.float32); cv2.polylines(lay, [pts], True, 1.0, 4, cv2.LINE_AA)
                dd += ((lay + cv2.GaussianBlur(lay, (0, 0), 16) * 2.2) * eo3(q) * (1 - out))[..., None] * np.array(BLUE, np.float32) * .9
            ov.append(hl)
            bx, by = sp(0.5, 0.762); q2 = lin(t, C['oglas'], C['oglas'] + 0.35)
            if 0 < q2 < 1: ov.append(lambda dd, c, bx=bx, by=by, q2=q2: cv2.circle(dd, (int(bx), int(by)), int(16 + 70 * eo3(q2)), (255 * (1 - q2),) * 3, 4, cv2.LINE_AA))
    # ---------------- D: beat-synced categories (whip-pan between phones)
    if SD - 0.25 <= t < SE + 0.6:
        cues = [C['motori'], C['kvadovi'], C['oprema'], C['servisi']]
        conv = eioexp(lin(t, SE - 0.05, C['motosvet'] + 0.2)); enter = eoexp(lin(t, SD - 0.25, SD + 0.15))
        for i, (label, scr, key) in enumerate(LINE):
            nxt = cues[i + 1] if i < 3 else SE
            act = eo3(lin(t, cues[i] - 0.1, cues[i] + 0.1)) * (1 - eo3(lin(t, nxt - 0.15, nxt + 0.05))) if i < 3 else eo3(lin(t, cues[i] - 0.1, cues[i] + 0.1)) * (1 - conv)
            if t < SD: continue
            if i == 0: act = max(act, 1 - eo3(lin(t, cues[1] - 0.15, cues[1] + 0.05)))
            hand = eio(lin(t, SD, SD + 0.45))                       # hand-off from the AI phone
            x = mix(0, LX[0], hand) if i == 0 else LX[i]; z = 0
            yv = math.sin(t * 2 + i) * 12 - 40 * act
            if t >= SE - 0.05 and i == 3: continue                # becomes the E centre phone
            if t >= SE - 0.05 and i < 3: act = 0.0
            dx = x - cam.pos[0]; ry = -math.degrees(math.atan2(dx, z - cam.pos[2])) * 0.6 + 6 * math.sin(t * 1.5 + i)
            sc_ = 0.8 * (1 + 0.05 * act); al_ = 0.55 + 0.45 * act
            if i == 0:
                cC, rC = pose_C(t); ry = mix(rC[1], ry, hand); yv = mix(cC[1] - 40, yv, hand); sc_ = mix(0.8, sc_, hand); al_ = mix(1.0, al_, hand)
            else:
                al_ *= eo3(lin(t, SD + 0.42, SD + 0.75))
            al_ *= 1 - eio(lin(t, SE - 0.05, SE + 0.3)) if i < 3 else 1
            if al_ < 0.01: continue
            scr_img = SCR[scr]
            if i == 0 and t < C['motori'] + 0.2:
                pp = eioexp(lin(t, C['motori'] - 0.15, C['motori'] + 0.15)); sh = int(pp * SW)
                scr_img = SCR['aires'] if sh <= 0 else np.concatenate([SCR['aires'][:, sh:], SCR['fav'][:, :sh]], 1)
            front = phone_front(scr_img, glare=500 + 500 * math.sin(t + i))
            objs.append((float(cam.to_cam((x, 40 + yv, z))[2]), lambda dd, c, front=front, x=x, yv=yv, z=z, ry=ry, sc_=sc_, al_=al_, i=i:
                         draw_phone(dd, c, front, (x, 40 + yv, z), (4, ry, 0), sc_, al_, focus=1380, dof=0.4, oid=('phone_main' if i == 0 else f'phone_d{i}'))))
            # big category word behind the phone, slammed on the beat
            if act > 0.02:
                pw = eoexp(lin(t, cues[i] - 0.06, cues[i] + 0.16))
                objs.append((float(cam.to_cam((x, -560, 600))[2]), lambda dd, c, label=label, x=x, pw=pw, act=act:
                             draw_hero(dd, c, label, 150, (x, -860, mix(-300, 500, pw)), (0, 0, 0), act, focus=1880, dof=0.3, depth=40, layers=7, oid='label_' + label)))
            for name, ox, oy, sc in ACCENTS[i]:
                pa = eoback(lin(t, cues[i] - 0.02 + 0.05 * abs(ox) / 330, cues[i] + 0.3), 1.6) * act
                if pa <= 0.01: continue
                tex, (w, h) = (CARDS[name] if name in CARDS else TILES[name])
                pos = (x + ox * pa, 40 + oy + 20 * math.sin(t * 3 + ox), -220)
                objs.append((float(cam.to_cam(pos)[2]), lambda dd, c, tex=tex, w=w, h=h, pos=pos, sc=sc, pa=pa, ox=ox, i=i, name=name:
                             draw_quad(dd, c, tex, pos, (w * sc * clamp(pa), h * sc * clamp(pa)), (4, -ox * 0.03, ox * 0.012), clamp(pa * 2), oid=f'acc_{i}_{name}', texname=texname_of(name))))
    # ---------------- E: whole moto world orbiting -> implodes into one app
    if SE - 0.05 <= t < SF + 0.3:
        imp = eioexp(lin(t, C['jedna'] - 0.05, C['jedna'] + 0.55)); ent = eoexp(lin(t, SE - 0.05, SE + 0.5))
        items = [('ducati', 0), ('bmw', 0), ('yamaha', 0), ('triumph', 0), ('sym', 0), ('kvad', 1), ('oprema', 1), ('usluge', 1), ('tile_servis', 2), ('tab_atv', 2), ('tile_gume', 2), ('tab_oprema', 2)]
        for k, (name, kind) in enumerate(items):
            th = math.radians(k * 30 + 70 * (t - SE)); ph_ = math.radians(-35 + (k % 4) * 23)
            R = 950 * ent * (1 - imp)
            pos = (mix(LX[3], 0, EX(t)) + R * math.cos(ph_) * math.sin(th), R * math.sin(ph_) * 0.9 + 40, R * math.cos(ph_) * math.cos(th) * 0.9)
            al = clamp(ent * 2) * (1 - clamp((imp - 0.75) * 4))
            if al < 0.01: continue
            if kind == 1:
                front = phone_front(SCR[name])
                objs.append((float(cam.to_cam(pos)[2]), lambda dd, c, front=front, pos=pos, th=th, al=al, imp=imp, k=k:
                             draw_phone(dd, c, front, pos, (4, -math.degrees(th) * 0.3, 0), 0.55 * (1 - imp * 0.8), al, focus=2300, dof=0.35, shadow=False, oid=f'orb_{k}')))
            else:
                tex, (w, h) = (CARDS[name] if name in CARDS else TILES[name]); sc = (0.7 if kind == 0 else 0.85) * (1 - imp * 0.85)
                objs.append((float(cam.to_cam(pos)[2]), lambda dd, c, tex=tex, w=w, h=h, pos=pos, th=th, sc=sc, al=al, k=k, name=name:
                             draw_quad(dd, c, tex, pos, (w * sc, h * sc), (0, -math.degrees(th) * 0.4, 0), al, focus=2300, dof=0.6, oid=f'orb_{k}', texname=texname_of(name))))
        # central phone
        e = EX(t); cx_ = mix(LX[3], 0, e); cz = 0.0
        y3 = 40 + math.sin(t * 2 + 3) * 12 - 40; cy = mix(y3, 40 + math.sin(t * 2) * 8, e)
        ry3 = -math.degrees(math.atan2(LX[3] - cam.pos[0], cz - cam.pos[2])) * 0.6 + 6 * math.sin(t * 1.5 + 3)
        ry_ = mix(ry3, -10, e) + 360 * eioexp(lin(t, C['jedna'] + 0.25, C['aplikacija'] + 0.45))
        pp = eioexp(lin(t, SE + 0.1, SE + 0.45)); sh = int(pp * SW)
        scr_img = SCR['usluge'] if sh <= 0 else (SCR['feed'] if sh >= SW else np.concatenate([SCR['usluge'][:, sh:], SCR['feed'][:, :sh]], 1))
        front = phone_front(scr_img, glare=400 + 600 * math.sin(t))
        if t < SF:
            objs.append((float(cam.to_cam((cx_, cy, cz))[2]), lambda dd, c, front=front, cx_=cx_, cy=cy, ry_=ry_, e=e: draw_phone(dd, c, front, (cx_, cy, cz), (4, ry_, 0), mix(0.84, 0.8, e), 1.0, focus=mix(1380, 1500, e), oid='phone_d3')))
        q = t - (C['jedna'] + 0.55)
        if 0 <= q < 0.5 and MODE != 'ov': d += light(540, 980, 700, 900, (120, 190, 255), 0.9 * math.exp(-q * 9))
        def world_txt(dd, c):
            for txt, a, b, y, col, sz in (('CEO MOTO SVET.', C['ceo'], C['jedna'] - 0.05, 330, (255, 255, 255), 96), ('JEDNA', C['jedna'], SF + 0.15, 290, (255, 255, 255), 104), ('APLIKACIJA.', C['aplikacija'], SF + 0.15, 420, BLUE, 112)):
                if a - 0.02 <= t < b:
                    p = (t - a + 0.02) / 0.18; out = eio(lin(t, b - 0.1, b)); s = text_rgba(txt, F_UNB, sz, col, var='Black')
                    pastec(dd, s, 540, y - out * 30, clamp(p * 3) * (1 - out), 1.5 - 0.5 * eoback(p, 1.8))
        ov.append(world_txt)
    # ---------------- F: product reveal + logo + CTA (never static)
    if t >= SF - 0.05:
        k = eioexp(lin(t, SF - 0.05, SF + 0.6))
        c = (0, mix(40, 330, k) + math.sin(t * 1.6) * 6, mix(0, 170, k)); r = (mix(4, 6, k), mix(-10, -18, k) + 22 * math.sin((t - SF) * 0.9), 0)
        # real app screens slide through on every bar (UI stays alive)
        seq = ['feed', 'fav', 'kvad', 'usluge', 'feed']; t0s = C['kupi'] + 1.1; barl = 4 * BEAT
        j = int(max(0, (t - t0s) // barl)); j = min(j, len(seq) - 2); pj = eioexp(lin(t, t0s + j * barl, t0s + j * barl + 0.35)) if t >= t0s else 0.0
        a_, b_ = SCR[seq[j]], SCR[seq[j + 1]]
        if 0 < pj < 1:
            sh = int(pj * SW); scr = np.concatenate([a_[:, sh:], b_[:, :sh]], 1) if sh > 0 else a_
        else: scr = b_ if pj >= 1 else a_
        front = phone_front(scr, glare=200 + 700 * ((t - SF) * 0.35 % 1.4))
        lay = None
        fy = int(cam.project(cam.to_cam(np.array([0, c[1] + PH * 0.8 / 2 + 8, c[2]]))[None])[0][0][1])
        if REC is not None: REC.append(dict(kind='floor', y=float(c[1] + PH * 0.8 / 2 + 8), z=float(c[2])))
        if False:
            hgt = min(H - fy, fy); d[fy:fy + hgt] += lay[fy - hgt:fy][::-1] * (np.clip(1 - np.arange(hgt) / 380.0, 0, 1)[:, None, None] * 0.22)
            fl = np.zeros((H, W, 3), np.float32); fl[fy:] = np.linspace(1, 0, H - fy)[:, None, None] * np.array([8, 14, 26]); d += fl
        # floating background listings keep the end frame alive
        for i, n in enumerate(['ducati', 'bmw', 'yamaha', 'triumph']):
            tex, (w, h) = CARDS[n]; th = math.radians(i * 90 + 18 * (t - SF))
            pos = (900 * math.sin(th), -250 + i * 160, 1500 + 500 * math.cos(th))
            al = 0.45 * eo3(lin(t, SF + 0.4, SF + 1.2))
            objs.append((float(cam.to_cam(pos)[2]), lambda dd, c, tex=tex, w=w, h=h, pos=pos, th=th, al=al, i=i, n=n: draw_quad(dd, c, tex, pos, (w * .8, h * .8), (0, -math.degrees(th) * .3, 0), al, focus=1500, dof=1.4, oid=f'bg_{i}', texname='card_' + n)))
        objs.append((float(cam.to_cam(c)[2]), lambda dd, cm, front=front, c=c, r=r: draw_phone(dd, cm, front, c, r, 0.8, 1.0, shadow=True, oid='phone_d3')))
    for z, fn in sorted(objs, key=lambda o: -o[0]): fn(d, cam)
    if MODE == 'rec': return d
    for fn in ov: fn(d, cam)
    draw_words(d, t)
    if t >= SF: brand(d, t)
    return d

def brand(d, t):
    lw, lh = LOGO_WH; sc = 660 / lw; cx, cy = 540, 335; bx, by = cx - lw * sc / 2, cy - lh * sc / 2; k0 = C['kupi'] - 0.04
    pk = eoexp(lin(t, k0, k0 + 0.3)); pi_ = eoback(lin(t, k0 + 0.15, k0 + 0.5), 2.2); pm = eoexp(lin(t, C['kupi'] + 0.28, C['kupi'] + 0.6))
    d += light(cx, cy + 10, 560, 200, BLUE, 0.22 * eo3(lin(t, k0, k0 + 0.6)) * (0.7 + 0.3 * beat_pulse(t, 5)))
    a = cv2.resize(LOGO['kupi'], (int(lw * sc), int(lh * sc)), interpolation=cv2.INTER_AREA).copy()
    a[..., 3] *= np.clip((np.arange(a.shape[1])[None, :] - a.shape[1] * (pk * 1.3 - 0.3)) / -50.0, 0, 1); paste(d, a, bx, by)
    if pi_ > 0:
        ic = cv2.resize(LOGO['icon'], (int(lw * sc), int(lh * sc)), interpolation=cv2.INTER_AREA)
        ys, xs = np.where(LOGO['icon'][..., 3] > .1); M = cv2.getRotationMatrix2D((xs.mean() * sc, ys.mean() * sc), (1 - pi_) * 160, 1.0)
        paste(d, cv2.warpAffine(ic, M, (ic.shape[1], ic.shape[0])), bx, by - (1 - pi_) * 80, clamp(pi_ * 3))
    if pm > 0:
        m = cv2.resize(LOGO['motor'], (int(lw * sc), int(lh * sc)), interpolation=cv2.INTER_AREA).copy()
        m[..., 3] *= (np.arange(m.shape[0])[:, None] > m.shape[0] * 0.52); paste(d, m, bx, by + (1 - pm) * 70, clamp(pm * 2))
    sweep = ((t - C['kupi'] - 1.6) % 2.6) / 0.9
    if t > C['kupi'] + 1.6 and sweep < 1:   # recurring light sweep across the logo
        band = np.zeros((int(lh * sc), int(lw * sc)), np.float32); xs_ = np.arange(band.shape[1]); band[:] = np.exp(-((xs_ - sweep * (band.shape[1] + 300) + 150) / 45) ** 2)
        full = cv2.resize(LOGO['kupi'], (band.shape[1], band.shape[0])); mm = cv2.resize(LOGO['motor'], (band.shape[1], band.shape[0]))
        sh = np.zeros(band.shape + (4,), np.float32); sh[..., :3] = 255; sh[..., 3] = band * np.maximum(full[..., 3], mm[..., 3]) * 0.6
        paste(d, sh, bx, by, 1.0, add=True)
    c0 = C['preuzmi'] - 0.05
    if t >= c0:
        p = eoback(lin(t, c0, c0 + 0.3), 1.8); pul = 1 + 0.05 * math.exp(-max(0, t - C['odmah']) * 8) * (t >= C['odmah']) + 0.02 * beat_pulse(t, 6)
        s = text_rgba('PREUZMI KUPIMOTOR', F_UNB, 44, (255, 255, 255), var='Black', track=2); w2, h2 = s.shape[1] + 60, 112
        pill = np.zeros((h2, w2, 4), np.float32); pill[..., :3] = BLUE; pill[..., 3] = rrect_mask(w2, h2, 56); paste(pill, s, 30, h2 / 2 - s.shape[0] / 2)
        sh2 = ((t - c0 - 0.6) % 2.2) / 0.8
        if t > c0 + 0.6 and sh2 < 1:
            xs_ = np.arange(w2)[None, :]; pill[..., :3] += (np.exp(-((xs_ - sh2 * (w2 + 200) + 100) / 40) ** 2) * 120)[..., None] * pill[..., 3:4]
        pastec(d, glow(pill, 26, BLUE, .8), 540, 600, clamp(p) * .55, pul, add=True); pastec(d, pill, 540, 600 + (1 - clamp(p)) * 40, clamp(p * 2), (0.85 + 0.15 * p) * pul)
        for i, b in enumerate(BADGES):
            q = eoback(lin(t, c0 + 0.18 + i * 0.08, c0 + 0.5 + i * 0.08), 1.6); bs = 92 / b.shape[0]
            pastec(d, b, 540 + (-1 if i == 0 else 1) * 175, 735 + (1 - clamp(q)) * 40, clamp(q * 2), bs * (0.8 + 0.2 * q))

# motion blur: 2 subframes everywhere, 4 during whips/slams
WHIPS = [(0.9, 1.6), (C['vec'] - 0.1, C['vec'] + 0.6), (C['motor'] - 0.25, C['motor'] + 0.2), (C['kupujes'] - 0.15, C['kupujes'] + 0.3), (C['prodajes'] - 0.1, SC + 0.3),
         (C['ai'] - 0.1, C['ai'] + 0.3)] + [(C[k] - 0.3, C[k] + 0.14) for k in ('kvadovi', 'oprema', 'servisi')] + [(SD - 0.05, SD + 0.5)] + [(SE - 0.1, C['motosvet'] + 0.4), (C['jedna'] - 0.1, C['aplikacija'] + 0.5), (SF - 0.1, SF + 0.6)]
def render(i):
    t = i / FPS; n = 4 if any(a <= t <= b for a, b in WHIPS) else 2
    d = sum(render_t(t + (k - (n - 1) / 2) / (FPS * n) * 0.9) for k in range(n)) / n
    d *= VIG; d += GRAIN[i % 8] * 3.2
    if t > DUR - 0.25: d *= 1 - 0.0 * lin(t, DUR - 0.25, DUR)
    return np.clip(d, 0, 255).astype(np.uint8)

if __name__ == '__main__' and False:
    if sys.argv[1] == 'stills':
        os.makedirs(V2 + 'stills', exist_ok=True)
        for ts in sys.argv[2:]:
            Image.fromarray(render(int(round(float(ts) * FPS)))).resize((540, 960), Image.LANCZOS).save(V2 + f'stills/s_{float(ts):05.2f}.jpg', quality=90)
        sys.exit()
    a, b, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    enc = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                            '-c:v', 'libx264', '-preset', 'medium', '-crf', '14', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    for i in range(a, b): enc.stdin.write(render(i).tobytes())
    enc.stdin.close(); enc.wait()
