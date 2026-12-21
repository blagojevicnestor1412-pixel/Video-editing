#!/usr/bin/env bash
# Rebuild every deliverable from code: frames -> ProRes 4444 MOV, SFX WAV, preview MP4.
# Needs: python3 (numpy, scipy, opencv-python-headless), ffmpeg with prores_ks + libx264.
set -euo pipefail
cd "$(dirname "$0")"
BUILD=build; OUT=out
MOV=$OUT/Smoothcomp_PopUp_ProRes4444_Alpha_2160x2160_25p.mov
WAV=$OUT/Smoothcomp_PopUp_SFX_48k24.wav
MP4=$OUT/Smoothcomp_PopUp_PREVIEW.mp4
mkdir -p "$BUILD/frames" "$OUT"

echo "== render frames (16-bit RGBA, straight alpha)"
python3 src/render.py "$BUILD/frames"

echo "== sound design"
python3 src/audio.py "$WAV"

echo "== encode Apple ProRes 4444 + 16-bit alpha"
ffmpeg -hide_banner -y -loglevel error -framerate 25 -i "$BUILD/frames/frame_%04d.png" \
  -vf "scale=out_color_matrix=bt709:out_range=tv:flags=spline+accurate_rnd+full_chroma_int,format=yuva444p10le" \
  -c:v prores_ks -profile:v 4444 -pix_fmt yuva444p10le -alpha_bits 16 -vendor apl0 \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
  -metadata title="Smoothcomp pop-up" -r 25 "$MOV"
python3 src/mov_vendor.py "$MOV"

echo "== verify decode against master frames"
python3 src/verify.py "$MOV" "$BUILD/frames" | tail -2

echo "== review MP4 (dark + bright stand-in footage, with SFX)"
python3 src/preview_bg.py "$BUILD/preview_bg.png"
ffmpeg -hide_banner -y -loglevel error -loop 1 -framerate 25 -t 3.12 -i "$BUILD/preview_bg.png" -i "$MOV" -i "$WAV" \
  -filter_complex "[1:v]scale=900:900:flags=lanczos,format=yuva444p,split[a][b];[a]setpts=PTS+0.6/TB[a1];[b]setpts=PTS+0.6/TB[b1];\
[0:v]format=yuv444p[bg];[bg][a1]overlay=x=30:y=90:eof_action=pass:format=yuv444[t];[t][b1]overlay=x=990:y=90:eof_action=pass:format=yuv444,format=yuv420p[v];\
[2:a]adelay=600|600,apad[au]" \
  -map "[v]" -map "[au]" -t 3.12 -c:v libx264 -crf 14 -preset slow -tune animation -r 25 \
  -c:a aac -b:a 256k -movflags +faststart "$MP4"
echo "== dark-side version, cropped to the logo's maximum extent (1104 px box)"
python3 src/dark_crop_bg.py "$BUILD/dark_crop_bg.png" 528 1104
ffmpeg -hide_banner -y -loglevel error -loop 1 -framerate 25 -t 3.12 -i "$BUILD/dark_crop_bg.png" -i "$MOV" -i "$WAV" \
  -filter_complex "[1:v]crop=1104:1104:528:528,format=yuva444p12le,setpts=PTS+0.6/TB[l];[0:v]format=yuv444p12le[bg];\
[bg][l]overlay=0:0:eof_action=pass:format=yuv444p10,scale=1080:1080:flags=lanczos,format=yuv420p[v];[2:a]adelay=600|600,apad[au]" \
  -map "[v]" -map "[au]" -t 3.12 -c:v libx264 -crf 12 -preset slow -tune animation -r 25 \
  -c:a aac -b:a 256k -movflags +faststart "$OUT/Smoothcomp_PopUp_DARK_cropped_1080x1080.mp4"
ls -la "$OUT"
