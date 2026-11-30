"""Render sekvence. Argumenti: pct samples step outdir [start end] [nomb]"""
import bpy, sys, os, time
a = sys.argv[sys.argv.index("--")+1:]
pct, samples, step, outdir = int(a[0]), int(a[1]), int(a[2]), a[3]
start = int(a[4]) if len(a) > 4 else 1
end = int(a[5]) if len(a) > 5 else bpy.context.scene.frame_end
s = bpy.context.scene
s.render.resolution_percentage = pct
s.eevee.taa_render_samples = samples
if "nomb" in a: s.eevee.use_motion_blur = False
os.makedirs(outdir, exist_ok=True)
for f in range(start, end + 1, step):
    fp = os.path.join(outdir, "f_%04d.png" % f)
    if os.path.exists(fp) and os.path.getsize(fp) > 0:
        continue   # nastavak posle prekida
    s.frame_set(f)
    s.render.filepath = fp + ".tmp.png"
    t = time.time(); bpy.ops.render.render(write_still=True)
    os.replace(fp + ".tmp.png", fp)
    print("FRAME", f, round(time.time() - t, 1), flush=True)
