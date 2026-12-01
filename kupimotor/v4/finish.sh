#!/bin/bash
cd /home/user/Video-editing/kupimotor/v4
until [ -s frames/1408.png ] && ! pgrep -f "ride.py -- 0 1408" >/dev/null; do sleep 30; done
ffmpeg -nostdin -v error -y -framerate 60 -i frames/%04d.png -i ../v3/stems/mix.wav \
  -vf "vignette=angle=PI/5,noise=alls=5:allf=t,fade=t=in:st=0:d=0.12,format=yuv420p" \
  -c:v libx264 -preset medium -crf 15 -profile:v high -c:a aac -b:a 320k -shortest -movflags +faststart \
  ../export/KupiMotor_v4_VOZNJA_9x16_60fps.mp4 && echo FINISHED
