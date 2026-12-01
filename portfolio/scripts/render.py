"""blender -b build/portfolio.blend -P scripts/render.py -- <pct> <samples> <outdir> [frames|all]
frames: lista '10,150,300' ili 'all' (RENDER_RANGES iz config-a). Preskace postojece frejmove."""
import bpy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import RENDER_RANGES

a = sys.argv[sys.argv.index("--") + 1:]
pct, samples, outdir = int(a[0]), int(a[1]), a[2]
sel = a[3] if len(a) > 3 else "all"
scn = bpy.context.scene
scn.render.resolution_percentage = pct
scn.eevee.taa_render_samples = samples
os.makedirs(outdir, exist_ok=True)
if sel == "all":
    frames = [fr for s, e in RENDER_RANGES for fr in range(s, e)]
else:
    frames = [int(x) for x in sel.split(",")]
for fr in frames:
    out = os.path.join(outdir, "f_%04d.png" % fr)
    if os.path.exists(out):
        continue
    scn.frame_set(fr)
    scn.render.filepath = out.replace(".png", ".tmp.png")
    bpy.ops.render.render(write_still=True)
    os.replace(scn.render.filepath, out)
    print("DONE", fr, flush=True)
