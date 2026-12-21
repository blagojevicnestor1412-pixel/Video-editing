"""Decode the MOV back to RGBA and compare it with the rendered master frames."""
import subprocess, sys, cv2, numpy as np
mov, frames_dir = sys.argv[1], sys.argv[2]
W = H = 2160
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', mov, '-vf',
                      'scale=in_color_matrix=bt709:in_range=tv:flags=spline+accurate_rnd+full_chroma_int,format=rgba64le',
                      '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
dec = np.frombuffer(raw, np.uint16).reshape(-1, H, W, 4).astype(np.float32) / 65535
print('decoded frames:', dec.shape[0])
worst = (0, 0, 0)
for f in range(dec.shape[0]):
    src = cv2.imread(f'{frames_dir}/frame_{f:04d}.png', cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535
    src = cv2.cvtColor(src, cv2.COLOR_BGRA2RGBA)
    ea = np.abs(dec[f, ..., 3] - src[..., 3]).max()
    # colour error weighted by alpha = what is visible after compositing
    ec = (np.abs(dec[f, ..., :3] * dec[f, ..., 3:] - src[..., :3] * src[..., 3:])).max()
    if f in (0, 1, 6, 12, 24, 45, 46) or ea > worst[1] or ec > worst[2]:
        print(f'frame {f:2d}: max alpha err {ea*255:.2f}/255, max visible colour err {ec*255:.2f}/255, '
              f'alpha coverage {np.mean(src[..., 3] > 0)*100:.1f}% of pixels')
    worst = (f, max(worst[1], ea), max(worst[2], ec))
print(f'WORST over clip: alpha {worst[1]*255:.2f}/255, visible colour {worst[2]*255:.2f}/255')
corner = dec[:, :8, :8, 3].max()
print('fully transparent corners (alpha max in 8x8 corner, all frames):', corner)
