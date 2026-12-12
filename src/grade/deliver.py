"""Comparison deliverables from the original and the graded render.

    python3 deliver.py SRC GRADED OUT_DIR --frames 10,120,250,370,480

* before_after_XXXX.png  - split view (left: original S-Log3, right: graded)
* stack_XXXX.png         - original above, graded below
* still_XXXX.png         - graded still, full resolution
* side_by_side.mp4       - original | graded, same frame rate, audio copied
"""
import argparse, os, subprocess, numpy as np, cv2


def frame(path, k):
    cap = cv2.VideoCapture(path); cap.set(cv2.CAP_PROP_POS_FRAMES, k)
    ok, f = cap.read(); cap.release()
    assert ok, (path, k)
    return f


def label(img, text):
    cv2.putText(img, text, (18, 38), cv2.FONT_HERSHEY_DUPLEX, 0.85, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(img, text, (18, 38), cv2.FONT_HERSHEY_DUPLEX, 0.85, (235, 235, 235), 1, cv2.LINE_AA)
    return img


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('graded'); ap.add_argument('out')
    ap.add_argument('--frames', default='10,120,250,370,480')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for k in map(int, a.frames.split(',')):
        s, g = frame(a.src, k), frame(a.graded, k)
        W = s.shape[1]
        split = np.concatenate([s[:, :W // 2], g[:, W // 2:]], 1)
        cv2.line(split, (W // 2, 0), (W // 2, s.shape[0]), (255, 255, 255), 1)
        label(split, 'ORIGINAL S-LOG3'); cv2.putText(split, 'GRADED', (W // 2 + 18, 38), cv2.FONT_HERSHEY_DUPLEX, 0.85, (235, 235, 235), 1, cv2.LINE_AA)
        cv2.imwrite(os.path.join(a.out, f'before_after_{k:04d}.png'), split)
        cv2.imwrite(os.path.join(a.out, f'stack_{k:04d}.png'),
                    np.concatenate([label(s.copy(), 'ORIGINAL S-LOG3'), label(g.copy(), 'GRADED')], 0))
        cv2.imwrite(os.path.join(a.out, f'still_{k:04d}.png'), g)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a.src, '-i', a.graded, '-filter_complex',
                    "[0:v]drawtext=text='ORIGINAL S-LOG3':x=20:y=20:fontsize=26:fontcolor=white:borderw=2[l];"
                    "[1:v]drawtext=text='GRADED':x=20:y=20:fontsize=26:fontcolor=white:borderw=2[r];"
                    "[l][r]hstack=inputs=2[v]",
                    '-map', '[v]', '-map', '0:a?', '-c:a', 'copy', '-c:v', 'libx264', '-preset', 'slow', '-crf', '14',
                    '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
                    '-movflags', '+faststart', os.path.join(a.out, 'side_by_side.mp4')], check=True)
    print('done')
