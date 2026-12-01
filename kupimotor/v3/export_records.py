"""Export per-frame 3D scene description for Blender + textures. Runs the exact v2/v3 choreography in record mode."""
import sys, os, json, numpy as np, cv2
from multiprocessing import Pool
from PIL import Image
OUT = '/home/user/Video-editing/kupimotor/blender/data/'
def setup():
    global S; import scenes_v3 as S
def textures():
    import scenes_v3 as S
    os.makedirs(OUT + 'tex', exist_ok=True); os.makedirs(OUT + 'dyn', exist_ok=True)
    def save(arr, path): a = arr.copy(); a[..., 3] *= 255; Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), 'RGBA').save(path)
    for n, (tex, wh) in S.CARDS.items(): save(tex.levels[0], OUT + f'tex/card_{n}.png')
    for n, (tex, wh) in S.TILES.items(): save(tex.levels[0], OUT + f'tex/{n}.png')
    for k, a in S.SCR.items(): Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(OUT + f'tex/screen_{k}.png')
    m = (S.rrect_mask(S.SW, S.SH, S.PR - S.BZ) * 255).astype(np.uint8); Image.fromarray(m).save(OUT + 'tex/screen_mask.png')
    json.dump(dict(fps=S.FPS, dur=S.DUR, nframes=int(round(S.DUR * S.FPS)), PW=S.PW, PH=S.PH, SW=S.SW, SH=S.SH, PR=S.PR, BZ=S.BZ,
                   cards={n: list(wh) for n, (t, wh) in S.CARDS.items()}, tiles={n: list(wh) for n, (t, wh) in S.TILES.items()}), open(OUT + 'meta.json', 'w'))
def frame(i):
    t = i / S.FPS; S.MODE = 'rec'; S.REC = []
    S.render_t(t); cam = S.cam_state(t)
    keys = {id(v): k for k, v in S.SCR.items()}; recs = []
    for r in S.REC:
        r = dict(r)
        if r['kind'] == 'phone':
            scr = r.pop('screen'); k = keys.get(id(scr))
            if k is None:
                p = OUT + f"dyn/{r['oid']}_{i:05d}.jpg"; Image.fromarray(np.clip(scr, 0, 255).astype(np.uint8)).save(p, quality=93); r['screen'] = p
            else: r['screen'] = OUT + f'tex/screen_{k}.png'
        recs.append(r)
    S.REC = None
    return dict(i=i, cam=dict(pos=[float(v) for v in cam.pos], R=cam.R.tolist(), f=cam.f), objs=recs)
if __name__ == '__main__':
    textures()
    import scenes_v3 as S0; n = int(round(S0.DUR * S0.FPS))
    with Pool(4, initializer=setup) as p: frames = p.map(frame, range(n), chunksize=20)
    json.dump(frames, open(OUT + 'frames.json', 'w'))
    oids = sorted({o['oid'] for f in frames for o in f['objs'] if 'oid' in o})
    print('frames', len(frames), 'objects', len(oids)); print(oids)
