"""Per-frame relative depth for the local-mask stage (stage 11).

    python3 depth.py SRC OUT.npy

Depth Anything V2 (small) predicts relative inverse depth on a neutral
Rec.709 view of the S-Log3 footage. To keep the masks free of flicker:
  * one normalisation for the whole clip (global percentiles, not per frame)
  * temporal Gaussian smoothing (sigma 3 frames) of the depth maps
  * maps are stored at 1/4 resolution and upsampled smoothly in grade.py
"""
import sys, numpy as np, cv2, torch
from transformers import AutoImageProcessor, AutoModelForDepthEstimation
import colorsci as cs
from io_utils import read_yuv

MODEL = 'depth-anything/Depth-Anything-V2-Small-hf'


def main(src, out):
    torch.set_num_threads(4)
    proc = AutoImageProcessor.from_pretrained(MODEL)
    net = AutoModelForDepthEstimation.from_pretrained(MODEL).eval()
    view = {'grey_out': 0.11, 'peak': 1.0, 'contrast': 1.15, 'toe': 0.006, 'per_channel': 0.3}
    maps = []
    for i, Y, U, V in read_yuv(src):
        H, W = Y.shape
        x = cs.mat(cs.slog3_decode(cs.legal_to_cv(cs.ycbcr_to_rgb_legal(Y, U, V))), cs.M_SG3C_AP1)
        rgb = (cs.drt(x * 1.5, view) * 255).astype(np.uint8)
        with torch.no_grad():
            inp = proc(images=rgb, return_tensors='pt')
            d = net(**inp).predicted_depth[0].numpy()
        maps.append(cv2.resize(d, (W // 4, H // 4), interpolation=cv2.INTER_AREA))
        if i % 50 == 0:
            print('depth', i, flush=True)
    D = np.stack(maps).astype(np.float32)
    lo, hi = np.percentile(D, 1), np.percentile(D, 99)
    D = np.clip((D - lo) / (hi - lo), 0, 1)          # 1 = near, 0 = far
    # temporal smoothing along t
    from scipy.ndimage import gaussian_filter1d
    D = gaussian_filter1d(D, 3.0, axis=0, mode='nearest')
    np.save(out, D.astype(np.float16))
    print('saved', D.shape)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
