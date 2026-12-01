#!/bin/bash
set -e
cd /home/user/Video-editing/kupimotor/v3
N=1408
until [ -f ../blender/frames/$(printf "%04d" $N).png ] && ! pgrep -f "build_and_render.py -- 0 1408" > /dev/null; do sleep 20; done
mkdir -p render; rm -f render/c*.mp4
Q=$(( (N+3)/4 ))
for k in 0 1 2 3; do a=$((k*Q)); b=$(((k+1)*Q)); [ $b -gt $N ] && b=$N; python3 compose.py $a $b render/c$k.mp4 & done; wait
printf "file 'c0.mp4'\nfile 'c1.mp4'\nfile 'c2.mp4'\nfile 'c3.mp4'\n" > render/list.txt
ffmpeg -nostdin -v error -y -f concat -safe 0 -i render/list.txt -c:v libx264 -preset slow -crf 16 -profile:v high -pix_fmt yuv420p -r 60 render/picture_only.mp4
ffmpeg -nostdin -v error -y -i render/picture_only.mp4 -i stems/mix.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 320k -movflags +faststart -shortest ../export/KupiMotor_v3_BLENDER3D_Gideon_9x16_60fps.mp4
ffprobe -v error -count_frames -show_entries stream=nb_read_frames:format=duration,size -of compact ../export/KupiMotor_v3_BLENDER3D_Gideon_9x16_60fps.mp4
echo FINISHED
