#!/usr/bin/env bash
# Spaja renderovane frejmove + zvuk + titlove u finalni MP4 (1080x1920, 60 fps).
# Upotreba: scripts/finish.sh <folder_sa_frejmovima> <izlaz.mp4> [fps_step]
set -euo pipefail
cd "$(dirname "$0")/.."
FR=${1:-build/frames}; OUTF=${2:-output/KupiMotor_9x16_30s.mp4}; STEP=${3:-1}
FPS=${FPS:-60}
INFPS=$((FPS / STEP))
mkdir -p "$(dirname "$OUTF")"
# INTERP=1: frejmovi renderovani sa korakom >1 interpoliraju se (motion compensation) do $FPS
if [ "${INTERP:-0}" = "1" ] && [ "$STEP" -gt 1 ]; then
  VF="minterpolate=fps=$FPS:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1:scd=fdiff:scd_threshold=8"
else
  VF="fps=$FPS"
fi
ffmpeg -y -hide_banner -loglevel warning \
  -framerate $INFPS -pattern_type glob -i "$FR/f_*.png" \
  -i build/audio/mix.wav \
  -filter_complex "[0:v]$VF,scale=1080:1920:flags=lanczos,subtitles=scripts/captions.ass:fontsdir=/usr/share/fonts/truetype/montserrat,format=yuv420p[v];[1:a]loudnorm=I=-14:TP=-1.0:LRA=9[a]" \
  -map "[v]" -map "[a]" -t 30 \
  -c:v libx264 -preset slow -crf 16 -profile:v high -pix_fmt yuv420p -r $FPS \
  -c:a aac -b:a 320k -ar 48000 -movflags +faststart "$OUTF"
ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate:format=duration -of compact "$OUTF"
