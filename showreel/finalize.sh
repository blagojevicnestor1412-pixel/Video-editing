#!/usr/bin/env bash
# Finishing pass: film grain + delivery encodes + Premiere package.
#   ./finalize.sh <video_master.mkv> <deliverable_dir>
set -euo pipefail
cd "$(dirname "$0")"
SRC=${1:-renders_tmp/4k/video_master.mkv}
OUT=${2:-../PORTFOLIO_SHOWREEL}
mkdir -p "$OUT"/{EXPORT,SCENES,AUDIO,PREMIERE}
MIX=audio/stems/PORTFOLIO_SHOWREEL_mix.wav
# subtle temporal film grain (luma only) + BT.709 tagging
GRAIN="noise=c0s=5:c0f=t+u:c1s=0:c2s=0,format=yuv420p"
TAGS="-color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv"

# 1) 4K master with audio
ffmpeg -y -loglevel error -stats -i "$SRC" -i "$MIX" -map 0:v -map 1:a -vf "$GRAIN" \
  -c:v libx264 -preset slow -crf 16 -maxrate 60M -bufsize 120M -profile:v high -level 5.1 -tune film -g 60 $TAGS \
  -c:a aac -b:a 320k -ar 48000 -movflags +faststart -t 39 "$OUT/EXPORT/PORTFOLIO_SHOWREEL_4K.mp4"
# 2) 1080p version for social / web
ffmpeg -y -loglevel error -i "$OUT/EXPORT/PORTFOLIO_SHOWREEL_4K.mp4" -vf "scale=1920:1080:flags=lanczos" \
  -c:v libx264 -preset slow -crf 17 -profile:v high $TAGS -c:a copy -movflags +faststart "$OUT/EXPORT/PORTFOLIO_SHOWREEL_1080p.mp4"
# 3) scene clips for the Premiere timeline (video only, frame-exact)
declare -a SC=("S1_HOOK 0 3" "S2_MOTION_GRAPHICS 3 10" "S3_STORYTELLING 10 17" "S4_PREMIUM 17 25" "S5_RHYTHM 25 31" "S6_OUTRO 31 39")
for s in "${SC[@]}"; do
  set -- $s
  ffmpeg -y -loglevel error -i "$SRC" -vf "trim=start_frame=$(( $2*30 )):end_frame=$(( $3*30 )),setpts=PTS-STARTPTS,$GRAIN" -an \
    -c:v libx264 -preset slow -crf 16 -profile:v high -g 30 $TAGS -movflags +faststart "$OUT/SCENES/$1.mp4"
done
# 4) audio stems
cp audio/stems/PORTFOLIO_SHOWREEL_{music,sfx,ambience,mix}.wav "$OUT/AUDIO/"
# 5) Premiere timeline
python3 premiere/make_xml.py "$OUT"
ls -la "$OUT"/*
