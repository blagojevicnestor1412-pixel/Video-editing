"""Frame IO: 8-bit 4:2:0 source decoded once to float, output encoded once."""
import subprocess, numpy as np, cv2

def probe(path):
    import json
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                          'stream=width,height,r_frame_rate', '-of', 'json', path],
                         capture_output=True, text=True).stdout
    s = json.loads(out)['streams'][0]
    n, d = map(int, s['r_frame_rate'].split('/'))
    return s['width'], s['height'], (n, d)


def read_yuv(path, frames=None):
    """Yield (index, Y, Cb, Cr) with chroma upsampled (bilinear, centred) to
    full size, as float32 8-bit code values."""
    W, H, _ = probe(path)
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', path, '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-'],
                         stdout=subprocess.PIPE)
    fs = W * H * 3 // 2
    i = 0
    want = set(frames) if frames is not None else None
    while True:
        b = p.stdout.read(fs)
        if len(b) < fs:
            break
        if want is None or i in want:
            a = np.frombuffer(b, np.uint8)
            Y = a[:W * H].reshape(H, W).astype(np.float32)
            U = a[W * H:W * H * 5 // 4].reshape(H // 2, W // 2).astype(np.float32)
            V = a[W * H * 5 // 4:].reshape(H // 2, W // 2).astype(np.float32)
            U = cv2.resize(U, (W, H), interpolation=cv2.INTER_LINEAR)
            V = cv2.resize(V, (W, H), interpolation=cv2.INTER_LINEAR)
            yield i, Y, U, V
            if want is not None and i >= max(want):
                break
        i += 1
    p.stdout.close(); p.kill()


def to_8bit_rgb(disp):
    return (np.clip(disp, 0, 1) * 255 + 0.5).astype(np.uint8)
