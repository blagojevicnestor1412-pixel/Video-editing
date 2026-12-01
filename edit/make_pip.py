import json,subprocess
T=json.load(open('timeline.json')); SRC=open('edl.py').read().split("SRC='")[1].split("'")[0]
n=len(T['clips']); pad=T['total']-T['end']; x,y=1378,144
parts=[f"[0:v]trim=start={c['a']:.3f}:end={c['b']:.3f},setpts=PTS-STARTPTS[v{i}]" for i,c in enumerate(T['clips'])]
fc=";".join(parts)+";"+"".join(f"[v{i}]" for i in range(n))+f"concat=n={n}:v=1:a=0,fps=25,tpad=stop_mode=clone:stop_duration={pad+0.1:.2f},scale=1920:1080:flags=lanczos,format=rgba[bg];"
fc+="[1:v]scale=506:900:flags=lanczos,format=rgba[p];[4:v]format=gray[m];[p][m]alphamerge[pm];"
fc+=f"[bg][2:v]overlay=0:0[b1];[b1][pm]overlay={x}:{y}[b2];[b2][3:v]overlay=0:0,format=yuv420p[out]"
subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-i',SRC,'-i','video_teal.mp4','-loop','1','-i','pip_shadow.png','-loop','1','-i','pip_border.png','-loop','1','-i','pip_mask.png',
 '-i','mix.wav','-filter_complex',fc,'-map','[out]','-map','5:a','-t',str(T['total']),'-c:v','libx264','-crf','19','-preset','medium','-c:a','aac','-b:a','256k','-movflags','+faststart',
 '../export/57_Years_Apart_PiP_teal_16x9.mp4'],check=True)
