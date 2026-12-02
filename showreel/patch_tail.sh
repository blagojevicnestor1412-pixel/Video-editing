#!/usr/bin/env bash
# Patch only the end of the showreel without re-rendering/re-encoding the whole thing.
#   ./patch_tail.sh <new_tail.mkv> <tail_start_frame> <total_frames>
# 1) splices the freshly rendered tail onto the existing intermediate master
# 2) keeps the existing 4K delivery stream up to its last keyframe before the change and
#    re-encodes only the rest with identical settings, then remuxes with the new mix
set -euo pipefail
cd "$(dirname "$0")"
TAIL=$1; START=$2; TOTAL=$3
OUT=../PORTFOLIO_SHOWREEL; TMP=renders_tmp/patch; mkdir -p $TMP
GRAIN="noise=c0s=5:c0f=t+u:c1s=0:c2s=0,format=yuv420p"
TAGS="-color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv"
SEC=$(python3 -c "print($TOTAL/30)")

# intermediate master (for scene clips)
ffmpeg -y -loglevel error -i renders_tmp/4k/video_master.mkv -frames:v $START -c copy $TMP/head.mkv
printf "file '%s'\nfile '%s'\n" "$PWD/$TMP/head.mkv" "$PWD/$TAIL" > $TMP/m.txt
ffmpeg -y -loglevel error -f concat -safe 0 -i $TMP/m.txt -c copy $TMP/video_master.mkv
mv $TMP/video_master.mkv renders_tmp/4k/video_master.mkv

# 4K delivery: last keyframe at or before START in the existing export
KF=$(ffprobe -v error -select_streams v -skip_frame nokey -show_entries frame=pts_time -of csv=p=0 $OUT/EXPORT/PORTFOLIO_SHOWREEL_4K.mp4 \
     | awk -F, -v s=$START '{f=int($1*30+0.5); if (f<=s) k=f} END{print k}')
echo "reusing frames 0..$((KF-1)) of the 4K export, re-encoding $KF..$((TOTAL-1))"
ffmpeg -y -loglevel error -i $OUT/EXPORT/PORTFOLIO_SHOWREEL_4K.mp4 -map 0:v -frames:v $KF -c copy $TMP/v_head.mp4
ffmpeg -y -loglevel error -i renders_tmp/4k/video_master.mkv -vf "trim=start_frame=$KF,setpts=PTS-STARTPTS,$GRAIN" \
  -c:v libx264 -preset slow -crf 16 -maxrate 60M -bufsize 120M -profile:v high -level 5.1 -tune film -g 60 $TAGS $TMP/v_tail.mp4
printf "file '%s'\nfile '%s'\n" "$PWD/$TMP/v_head.mp4" "$PWD/$TMP/v_tail.mp4" > $TMP/v.txt
ffmpeg -y -loglevel error -f concat -safe 0 -i $TMP/v.txt -i audio/stems/PORTFOLIO_SHOWREEL_mix.wav -map 0:v -map 1:a -c:v copy \
  -c:a aac -b:a 320k -ar 48000 -movflags +faststart -t $SEC $OUT/EXPORT/PORTFOLIO_SHOWREEL_4K.mp4
ffmpeg -y -loglevel error -i $OUT/EXPORT/PORTFOLIO_SHOWREEL_4K.mp4 -vf "scale=1920:1080:flags=lanczos" \
  -c:v libx264 -preset slow -crf 17 -profile:v high $TAGS -c:a copy -movflags +faststart $OUT/EXPORT/PORTFOLIO_SHOWREEL_1080p.mp4
echo "exports done"
