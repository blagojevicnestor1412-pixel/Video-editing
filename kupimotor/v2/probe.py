import sys, numpy as np
import scenes_v2 as S
log = []
orig = S.draw_phone
def spy(dst, cam, front, center, rotd, scale=1.0, alpha=1.0, **kw):
    pc = cam.to_cam(np.asarray(center, float)[None]); (sx, sy), z = cam.project(pc)[0][0], pc[0, 2]
    log.append((alpha, sx, sy, scale * cam.f / z * 1240, rotd[1], scale))
    return orig(dst, cam, front, center, rotd, scale, alpha, **kw)
S.draw_phone = spy
for a, b in [(9.45, 10.30), (13.0, 13.95)]:
    prev = None; worst = (0, None)
    for i in range(int(a * 60), int(b * 60)):
        log.clear(); S.render_t(i / 60)
        main = [l for l in log if l[0] > 0.5 and l[3] > 0.0 and abs(l[4]) < 1e9 and l[5] > 0.7]
        if not main: prev = None; continue
        m = min(main, key=lambda l: abs(l[1] - 540))                       # biggest fully-visible phone
        if prev is not None:
            v = np.hypot(m[1] - prev[1], m[2] - prev[2]); dsz = abs(m[3] - prev[3]); dr = abs(((m[4] - prev[4]) + 180) % 360 - 180)
            if prev_v is not None:
                acc = abs(v - prev_v)
                if acc > worst[0]: worst = (acc, i / 60, round(v, 1), round(prev_v, 1), round(dsz, 1), round(dr, 1))
            prev_v = v
        else: prev_v = None
        prev = m
    print(f'{a:5.2f}-{b:5.2f}  max frame-to-frame velocity change: {worst[0]:.1f}px at t={worst[1]}  (v={worst[2]} prev={worst[3]} dsize={worst[4]} drot={worst[5]})')
