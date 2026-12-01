"""Final composite: python background plate (gradient, brand light, contact shadows) + Blender 3D render (RGBA)
+ 2D motion-graphics overlays (captions, callouts, waveform, logo, CTA) + grade/vignette/grain.
Usage: python3 compose.py START END out.mp4   |   python3 compose.py stills f1 f2 ..."""
import sys, os, subprocess, numpy as np, cv2
from PIL import Image
import scenes_v3 as S
BL = '/home/user/Video-editing/kupimotor/blender/frames/'
W, H, FPS = S.W, S.H, S.FPS

def overlay(t):
    S.MODE = 'ov'; S.OV_BASE = 0.0; o0 = S.render_t(t)
    S.OV_BASE = 255.0; o1 = S.render_t(t)
    keep = np.clip((o1 - o0) / 255.0, 0, 1)                 # (1 - alpha) per channel
    return o0, keep
def background(t):
    S.MODE = 'rec'; S.REC = None; return S.render_t(t)
def blender(i, still=False):
    p = BL + (f'still_{i + 1:04d}.png' if still else f'{i + 1:04d}.png')
    a = np.asarray(Image.open(p).convert('RGBA'), np.float32); return a[..., :3], a[..., 3:4] / 255.0
def frame(i, still=False):
    t = i / FPS
    bg = background(t)
    rgb, a = blender(i, still)
    d = bg * (1 - a) + rgb * a                                # PNG from Blender = straight (un-premultiplied) alpha
    o0, keep = overlay(t); d = d * keep + o0
    if t < 0.12: d *= S.eo3(t / 0.12)
    d *= S.VIG; d += S.GRAIN[i % 8] * 3.0
    return np.clip(d, 0, 255).astype(np.uint8)

if __name__ == '__main__':
    if sys.argv[1] == 'stills':
        os.makedirs('stills3', exist_ok=True)
        for f in sys.argv[2:]:
            i = int(f) - 1; Image.fromarray(frame(i, still=True)).save(f'stills3/c_{int(f):04d}.jpg', quality=92)
        sys.exit()
    a, b, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    enc = subprocess.Popen(['ffmpeg', '-nostdin', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                            '-c:v', 'libx264', '-preset', 'medium', '-crf', '14', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    for i in range(a, b): enc.stdin.write(frame(i).tobytes())
    enc.stdin.close(); enc.wait()
