import bpy, sys, os, time
argv = sys.argv[sys.argv.index("--")+1:]
pct = int(argv[0]); outdir = argv[1]; frames = [int(x) for x in argv[2:]]
s = bpy.context.scene
s.render.resolution_percentage = pct
os.makedirs(outdir, exist_ok=True)
for f in frames:
    s.frame_set(f)
    s.render.filepath = os.path.join(outdir, "s_%04d.png" % f)
    t = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME", f, round(time.time()-t,1), flush=True)
