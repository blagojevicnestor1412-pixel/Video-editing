#!/usr/bin/env bash
# Render all frames in parallel chunks and concatenate.  Usage: SCALE=2 ./render_all.sh <outdir> [workers]
set -euo pipefail
cd "$(dirname "$0")"
OUT=${1:-renders_tmp}; WORKERS=${2:-4}
TOTAL=1170   # 39 s @ 30 fps
mkdir -p "$OUT"
CH=$(( (TOTAL + WORKERS - 1) / WORKERS ))
pids=()
for ((i=0; i<WORKERS; i++)); do
  s=$(( i * CH )); e=$(( s + CH )); (( e > TOTAL )) && e=$TOTAL
  node src/render.js $s $e "$OUT/chunk_$i.mkv" 2> "$OUT/log_$i.txt" &
  pids+=($!)
done
for p in "${pids[@]}"; do wait $p; done
: > "$OUT/list.txt"
for ((i=0; i<WORKERS; i++)); do echo "file 'chunk_$i.mkv'" >> "$OUT/list.txt"; done
ffmpeg -y -loglevel error -f concat -safe 0 -i "$OUT/list.txt" -c copy "$OUT/video_master.mkv"
echo "done -> $OUT/video_master.mkv"
