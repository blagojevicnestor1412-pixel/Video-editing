"""KupiMotor v4 — "VOŽNJA KROZ APLIKACIJU" (Blender 4.2, EEVEE Next).
New concept: a night ride, first-person, down an endless road built from the real app graphics.
  A  „Ma, samo gledam“      words painted on the asphalt, under the headlight
  B  „već biraš… motor“     tilt-up + speed ramp past listing billboards, hard brake, Ducati flips to face us
  C  „Kupuješ? Prodaješ?“   Ducati topples onto the road, lane change left (BMW) / right (phone with the form)
  D  „Izdiktiraj… AI…“      the voice becomes a waveform growing out of the centre line; giant AI rises, we ride through it
  E  categories             four gates (huge phones) — we fly THROUGH each screen on the beat
  F  „Ceo moto svet…“       crane up to a top-down view: the whole app laid out as a mosaic on the road;
                            „Jedna aplikacija“ — the mosaic vanishes, one phone remains, we dive into its screen
  G  logo / CTA             flash, logo, phone, PREUZMI KUPIMOTOR, official store badges
Usage: blender -b -P ride.py -- START END [samples] [still]"""
import bpy, bmesh, json, math, os, sys, bisect
from mathutils import Matrix, Vector, Euler

ROOT = '/home/user/Video-editing/kupimotor/'
TEX = ROOT + 'v4/tex/'
OUT = ROOT + 'v4/frames/'
FONT = ROOT + 'assets/fonts/Unbounded-Black-merged.ttf'
FPS, DUR = 60, 23.46
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
START, END = (int(argv[0]), int(argv[1])) if len(argv) >= 2 else (0, 1)
SAMPLES = int(argv[2]) if len(argv) >= 3 else 8
STILL = len(argv) >= 4 and argv[3] == 'still'

CUES = json.load(open(ROOT + 'v3/vo_cues.json'))
W = {}
for w in CUES['words']: W.setdefault(w['w'].lower().strip(',.?!'), []).append(w['s'])
def c(k, n=0): return W[k][n]
BEAT = 60 / CUES['bpm']
ENV = json.load(open(ROOT + 'v4/env.json'))
def env(t):
    i = t * 120
    if i < 0 or i >= len(ENV) - 1: return 0.0
    k = int(i); f = i - k; return ENV[k] * (1 - f) + ENV[k + 1] * f

# ------------------------------------------------------------------ easing
def cl(x, a=0.0, b=1.0): return max(a, min(b, x))
def eo3(p): p = cl(p); return 1 - (1 - p) ** 3
def eio(p): p = cl(p); return p * p * (3 - 2 * p)
def back(p, s=1.6): p = cl(p) - 1; return 1 + (s + 1) * p ** 3 + s * p ** 2
def pop(t, t0, d=0.3, s=1.6): return 0.0 if t < t0 else back((t - t0) / d, s)
def lin(t, a, b): return cl((t - a) / (b - a))
def mix(a, b, p): return a + (b - a) * p
def srgb(r, g, b): return tuple((v / 255) ** 2.2 for v in (r, g, b))
BLUE = srgb(0, 137, 255); WHITE = (1.0, 1.0, 1.0)

# ------------------------------------------------------------------ monotone cubic (no overshoot -> no jerks)
def pchip(ts, ys):
    n = len(ts); h = [ts[i + 1] - ts[i] for i in range(n - 1)]; d = [(ys[i + 1] - ys[i]) / h[i] for i in range(n - 1)]
    m = [0.0] * n
    for i in range(1, n - 1):
        if d[i - 1] * d[i] <= 0: m[i] = 0.0
        else:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]; m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    def f(t):
        if t <= ts[0]: return ys[0]
        if t >= ts[-1]: return ys[-1]
        i = bisect.bisect_right(ts, t) - 1; hh = h[i]; s = (t - ts[i]) / hh
        return ((2 * s ** 3 - 3 * s ** 2 + 1) * ys[i] + (s ** 3 - 2 * s ** 2 + s) * hh * m[i]
                + (-2 * s ** 3 + 3 * s ** 2) * ys[i + 1] + (s ** 3 - s ** 2) * hh * m[i + 1])
    return f
def track(keys):
    ts = [k[0] for k in keys]; return [pchip(ts, [k[j] for k in keys]) for j in range(1, len(keys[0]))]

YG = [94.0, 112.0, 124.0, 136.0]                      # category gates
CATS = ['motori', 'kvadovi', 'oprema', 'servisi']
TG = [c(k) + 0.35 for k in CATS]                      # moment we pass through each gate
MY = 163.0                                            # mosaic centre
T_CUT = c('kupi')
#            t      x     y      z     pitch  roll  yaw
CAM1 = track([
    (0.00, 0.0, -0.6, 2.30, 42, 0, 0),
    (1.55, 0.0, 0.5, 2.15, 47, 0, 0),
    (1.95, 0.0, 2.2, 1.75, 74, 0, 0),
    (2.40, 0.0, 9.0, 1.40, 82, 0, 0),
    (2.85, 0.0, 21.0, 1.30, 84, 0, 0),
    (3.30, 0.0, 31.4, 1.25, 90, 0, 0),
    (3.85, 0.0, 31.8, 1.25, 90, 0, 0),
    (4.12, -0.85, 35.6, 1.30, 89, 3, 11),
    (4.75, -0.90, 36.2, 1.30, 89, 2, 11.5),
    (5.14, 0.80, 38.5, 1.35, 89, -3, -10),
    (5.85, 0.85, 39.0, 1.40, 88, -1, -9),
    (6.40, 0.0, 41.3, 2.50, 72, 0, 0),
    (7.40, 0.0, 44.6, 2.40, 76, 0, 0),
    (8.10, 0.1, 52.0, 1.90, 84, 0, 0),
    (8.55, 0.2, 62.5, 1.60, 88, 0, 0),
    (8.95, 0.1, 74.0, 1.45, 90, 0, 0),
    (9.40, 0.0, 78.3, 1.35, 90, 0, 0),
    (9.90, 0.0, 78.6, 1.35, 90, 0, 0),
    (TG[0], 0.0, YG[0], 1.60, 90, -4, 0),
    (TG[1], 0.0, YG[1], 1.60, 90, 4, 0),
    (TG[2], 0.0, YG[2], 1.60, 90, -4, 0),
    (TG[3], 0.0, YG[3], 1.60, 90, 3, 0),
    (14.25, 0.0, 141.5, 2.40, 72, 0, 0),
    (14.70, 0.0, 153.0, 5.00, 25, 0, 0),
    (15.05, 0.0, MY - 0.7, 6.30, 0.5, 0, 0),
    (16.20, 0.0, MY, 5.80, 0, 0, 0),
    (16.90, 0.0, MY, 4.00, 0, 0, 8),
    (T_CUT, 0.0, MY, 0.62, 0, 0, 32),
])
CAM2 = track([
    (T_CUT, 0.0, 299.3, 2.06, 91.0, 0, 0),
    (19.40, 0.0, 300.0, 1.99, 90.3, 0, 0),
    (DUR, 0.0, 300.6, 1.97, 90.0, 0, 0),
])

# ------------------------------------------------------------------ scene setup
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_EEVEE_NEXT'
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, 100
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, int(round(DUR * FPS))
sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
sc.eevee.taa_render_samples = SAMPLES
sc.eevee.use_raytracing = False
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
sc.eevee.use_shadows = False
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGB'; sc.render.image_settings.color_depth = '8'

FOGC = (0.012, 0.032, 0.080); FOG0, FOG1 = 9.0, 75.0
w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True
wn, wl = w.node_tree.nodes, w.node_tree.links; wn.clear()
tc = wn.new('ShaderNodeTexCoord'); sp = wn.new('ShaderNodeSeparateXYZ'); wl.new(tc.outputs['Generated'], sp.inputs[0])
ab = wn.new('ShaderNodeMath'); ab.operation = 'ABSOLUTE'; wl.new(sp.outputs['Z'], ab.inputs[0])
rp = wn.new('ShaderNodeMapRange'); rp.inputs['From Min'].default_value = 0.0; rp.inputs['From Max'].default_value = 0.55
wl.new(ab.outputs[0], rp.inputs['Value'])
pw = wn.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 0.6; wl.new(rp.outputs['Result'], pw.inputs[0])
mxc = wn.new('ShaderNodeMix'); mxc.data_type = 'RGBA'; wl.new(pw.outputs[0], mxc.inputs['Factor'])
mxc.inputs['A'].default_value = (*FOGC, 1); mxc.inputs['B'].default_value = (0.0015, 0.002, 0.005, 1)
bg = wn.new('ShaderNodeBackground'); wl.new(mxc.outputs['Result'], bg.inputs[0])
wo = wn.new('ShaderNodeOutputWorld'); wl.new(bg.outputs[0], wo.inputs[0])

cam_data = bpy.data.cameras.new('Cam'); cam_data.lens = 28; cam_data.sensor_width = 36; cam_data.sensor_fit = 'HORIZONTAL'
cam_data.clip_start = 0.01; cam_data.clip_end = 400
cam = bpy.data.objects.new('Cam', cam_data); sc.collection.objects.link(cam); sc.camera = cam

def light(name, kind, loc, rot, energy, color, size=1.0, spot=None, spec=1.0):
    ld = bpy.data.lights.new(name, kind); ld.energy = energy; ld.color = color; ld.specular_factor = spec
    if kind == 'AREA': ld.size = size
    if kind == 'SPOT': ld.spot_size = math.radians(spot); ld.spot_blend = 0.7; ld.shadow_soft_size = 0.1
    ob = bpy.data.objects.new(name, ld); sc.collection.objects.link(ob); ob.parent = cam
    ob.location = loc; ob.rotation_euler = [math.radians(a) for a in rot]; return ob
light('Headlight', 'SPOT', (0, -0.25, 0.1), (0, 0, 0), 900, (1.0, 0.96, 0.9), spot=75, spec=0.15)
light('Key', 'AREA', (-1.0, 0.8, 0.6), (0, 0, 0), 90, (0.95, 0.97, 1.0), size=1.6, spec=0.08)
light('RimBlue', 'AREA', (1.9, 0.4, -5.0), (0, 180, 0), 380, (0.0, 0.5, 1.0), size=2.0, spec=0.0)
light('RimBlue2', 'AREA', (-2.0, 1.2, -4.5), (0, 180, 0), 220, (0.2, 0.55, 1.0), size=2.0, spec=0.0)

# compositor: soft glow on the emissive UI / lane lights
sc.use_nodes = True; ct = sc.node_tree; ct.nodes.clear()
rl = ct.nodes.new('CompositorNodeRLayers'); gl = ct.nodes.new('CompositorNodeGlare'); co = ct.nodes.new('CompositorNodeComposite')
gl.glare_type = 'FOG_GLOW'; gl.quality = 'MEDIUM'; gl.threshold = 0.9; gl.size = 8; gl.mix = -0.55
ct.links.new(rl.outputs['Image'], gl.inputs['Image']); ct.links.new(gl.outputs['Image'], co.inputs['Image'])

# ------------------------------------------------------------------ materials (all fogged by camera distance)
def nodes(mat): mat.use_nodes = True; nt = mat.node_tree; nt.nodes.clear(); return nt.nodes, nt.links
def attr(n, name):
    a = n.new('ShaderNodeAttribute'); a.attribute_type = 'OBJECT'; a.attribute_name = name; return a
def fog(n, l, sh):
    cd = n.new('ShaderNodeCameraData'); mr = n.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = FOG0; mr.inputs['From Max'].default_value = FOG1
    l.new(cd.outputs['View Distance'], mr.inputs['Value'])
    p = n.new('ShaderNodeMath'); p.operation = 'POWER'; p.inputs[1].default_value = 0.7; l.new(mr.outputs['Result'], p.inputs[0])
    fe = n.new('ShaderNodeEmission'); fe.inputs[0].default_value = (*FOGC, 1)
    mx = n.new('ShaderNodeMixShader'); l.new(p.outputs[0], mx.inputs[0]); l.new(sh, mx.inputs[1]); l.new(fe.outputs[0], mx.inputs[2]); return mx.outputs[0]
def finish(m, n, l, sh, alpha_sock, method='BLENDED'):
    sh = fog(n, l, sh)
    tr = n.new('ShaderNodeBsdfTransparent'); mx = n.new('ShaderNodeMixShader'); o = n.new('ShaderNodeOutputMaterial')
    l.new(alpha_sock, mx.inputs[0]); l.new(tr.outputs[0], mx.inputs[1]); l.new(sh, mx.inputs[2]); l.new(mx.outputs[0], o.inputs[0])
    m.surface_render_method = method; m.use_backface_culling = False; return m
def mat_pbr(name, col, rough, metal=0.0, emit=None, estr=0.0):
    m = bpy.data.materials.new(name); n, l = nodes(m)
    p = n.new('ShaderNodeBsdfPrincipled'); p.inputs['Base Color'].default_value = (*col, 1); p.inputs['Roughness'].default_value = rough; p.inputs['Metallic'].default_value = metal
    if emit: p.inputs['Emission Color'].default_value = (*emit, 1); p.inputs['Emission Strength'].default_value = estr
    return finish(m, n, l, p.outputs[0], attr(n, 'alpha').outputs['Fac'], 'DITHERED')
def mat_emit(name, col, strength):
    m = bpy.data.materials.new(name); n, l = nodes(m)
    e = n.new('ShaderNodeEmission'); e.inputs[0].default_value = (*col, 1); e.inputs[1].default_value = strength
    return finish(m, n, l, e.outputs[0], attr(n, 'alpha').outputs['Fac'])
def mat_flash():
    m = bpy.data.materials.new('Flash'); n, l = nodes(m)
    e = n.new('ShaderNodeEmission'); l.new(attr(n, 'tcolor').outputs['Color'], e.inputs[0])
    tr = n.new('ShaderNodeBsdfTransparent'); mx = n.new('ShaderNodeMixShader'); o = n.new('ShaderNodeOutputMaterial')
    l.new(attr(n, 'alpha').outputs['Fac'], mx.inputs[0]); l.new(tr.outputs[0], mx.inputs[1]); l.new(e.outputs[0], mx.inputs[2]); l.new(mx.outputs[0], o.inputs[0])
    m.surface_render_method = 'BLENDED'; return m
def mat_image(name, path, emission=1.0, gloss=0.0, mask=None, flip_back=True):
    m = bpy.data.materials.new(name); n, l = nodes(m)
    tx = n.new('ShaderNodeTexImage'); tx.image = bpy.data.images.load(path, check_existing=True); tx.interpolation = 'Cubic'; tx.name = 'IMG'
    uvn = n.new('ShaderNodeUVMap'); uv_out = uvn.outputs[0]
    if flip_back:   # seen from behind, the print reads the right way round
        s = n.new('ShaderNodeSeparateXYZ'); l.new(uv_out, s.inputs[0]); geo = n.new('ShaderNodeNewGeometry')
        inv = n.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0; l.new(s.outputs['X'], inv.inputs[1])
        mu = n.new('ShaderNodeMix'); mu.data_type = 'FLOAT'; l.new(geo.outputs['Backfacing'], mu.inputs['Factor']); l.new(s.outputs['X'], mu.inputs[2]); l.new(inv.outputs[0], mu.inputs[3])
        cb = n.new('ShaderNodeCombineXYZ'); l.new(mu.outputs[0], cb.inputs['X']); l.new(s.outputs['Y'], cb.inputs['Y']); uv_out = cb.outputs[0]
    l.new(uv_out, tx.inputs[0])
    em = n.new('ShaderNodeEmission'); em.inputs['Strength'].default_value = emission; l.new(tx.outputs['Color'], em.inputs['Color']); sh = em.outputs[0]
    if gloss > 0:
        g = n.new('ShaderNodeBsdfGlossy'); g.inputs['Roughness'].default_value = 0.06
        fr = n.new('ShaderNodeFresnel'); fr.inputs['IOR'].default_value = 1.5
        mf = n.new('ShaderNodeMath'); mf.operation = 'MULTIPLY'; mf.inputs[1].default_value = gloss; l.new(fr.outputs[0], mf.inputs[0])
        e0 = n.new('ShaderNodeEmission'); e0.inputs['Strength'].default_value = 0.0
        m0 = n.new('ShaderNodeMixShader'); l.new(mf.outputs[0], m0.inputs[0]); l.new(e0.outputs[0], m0.inputs[1]); l.new(g.outputs[0], m0.inputs[2])
        ad = n.new('ShaderNodeAddShader'); l.new(em.outputs[0], ad.inputs[0]); l.new(m0.outputs[0], ad.inputs[1]); sh = ad.outputs[0]
    a = n.new('ShaderNodeMath'); a.operation = 'MULTIPLY'; l.new(attr(n, 'alpha').outputs['Fac'], a.inputs[0]); l.new(tx.outputs['Alpha'], a.inputs[1]); fac = a.outputs[0]
    if mask:
        mk = n.new('ShaderNodeTexImage'); mk.image = bpy.data.images.load(mask, check_existing=True); mk.image.colorspace_settings.name = 'Non-Color'
        l.new(uvn.outputs[0], mk.inputs[0])
        a2 = n.new('ShaderNodeMath'); a2.operation = 'MULTIPLY'; l.new(fac, a2.inputs[0]); l.new(mk.outputs['Color'], a2.inputs[1]); fac = a2.outputs[0]
    return finish(m, n, l, sh, fac)
def mat_text(name):
    m = bpy.data.materials.new(name); n, l = nodes(m)
    geo = n.new('ShaderNodeNewGeometry'); vt = n.new('ShaderNodeVectorTransform'); vt.vector_type = 'NORMAL'; vt.convert_from = 'WORLD'; vt.convert_to = 'OBJECT'
    l.new(geo.outputs['Normal'], vt.inputs[0]); s = n.new('ShaderNodeSeparateXYZ'); l.new(vt.outputs[0], s.inputs[0])
    az = n.new('ShaderNodeMath'); az.operation = 'ABSOLUTE'; l.new(s.outputs['Z'], az.inputs[0])
    fr = n.new('ShaderNodeMath'); fr.operation = 'GREATER_THAN'; fr.inputs[1].default_value = 0.6; l.new(az.outputs[0], fr.inputs[0])
    col = attr(n, 'tcolor')
    pf = n.new('ShaderNodeBsdfPrincipled'); pf.inputs['Roughness'].default_value = 0.35; l.new(col.outputs['Color'], pf.inputs['Base Color'])
    l.new(col.outputs['Color'], pf.inputs['Emission Color']); pf.inputs['Emission Strength'].default_value = 1.0
    ps = n.new('ShaderNodeBsdfPrincipled'); ps.inputs['Base Color'].default_value = (0.0, 0.16, 0.55, 1); ps.inputs['Metallic'].default_value = 0.8; ps.inputs['Roughness'].default_value = 0.22
    mf = n.new('ShaderNodeMixShader'); l.new(fr.outputs[0], mf.inputs[0]); l.new(ps.outputs[0], mf.inputs[1]); l.new(pf.outputs[0], mf.inputs[2])
    return finish(m, n, l, mf.outputs[0], attr(n, 'alpha').outputs['Fac'], 'DITHERED')
def mat_road():
    m = bpy.data.materials.new('Road'); n, l = nodes(m)
    p = n.new('ShaderNodeBsdfPrincipled'); p.inputs['Base Color'].default_value = (0.010, 0.011, 0.014, 1); p.inputs['Specular IOR Level'].default_value = 0.6
    nz = n.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 3.0; nz.inputs['Detail'].default_value = 6
    rr = n.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value = 0.12; rr.inputs['To Max'].default_value = 0.42
    l.new(nz.outputs['Fac'], rr.inputs['Value']); l.new(rr.outputs['Result'], p.inputs['Roughness'])
    one = n.new('ShaderNodeValue'); one.outputs[0].default_value = 1.0
    return finish(m, n, l, p.outputs[0], one.outputs[0], 'DITHERED')

M_TEXT = mat_text('Type'); M_BODY = mat_pbr('Titanium', (0.035, 0.038, 0.045), 0.22, 1.0); M_GLASS = mat_pbr('Glass', (0.003, 0.003, 0.004), 0.04)
M_DASH = mat_emit('Dash', BLUE, 3.0); M_EDGE = mat_emit('Edge', (0.8, 0.85, 1.0), 0.7); M_POST = mat_emit('Post', BLUE, 4.0)
M_BAR = mat_emit('Bar', BLUE, 2.6); M_BEAM = mat_pbr('Beam', (0.05, 0.055, 0.065), 0.25, 1.0)

# ------------------------------------------------------------------ geometry
OBJS = []
def link(ob, props=('alpha',)):
    sc.collection.objects.link(ob)
    for p in props: ob[p] = 1.0 if p == 'alpha' else (1.0, 1.0, 1.0)
    OBJS.append(ob); return ob
def quad_mesh(name, w, h, y=0.0):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    v = [bm.verts.new((x, y, z)) for x, z in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
    f = bm.faces.new(v); uvl = bm.loops.layers.uv.new('UVMap')
    for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))): lp[uvl].uv = uv
    bm.to_mesh(me); bm.free(); return me
IMG_SIZE = {}
def img_size(tex):
    if tex not in IMG_SIZE: im = bpy.data.images.load(TEX + tex + '.png', check_existing=True); IMG_SIZE[tex] = tuple(im.size)
    return IMG_SIZE[tex]
def make_quad(name, tex, width, emission=0.97, gloss=0.18):
    iw, ih = img_size(tex); h = width * ih / iw
    me = quad_mesh(name, width, h); me.materials.append(mat_image(name + '_m', TEX + tex + '.png', emission, gloss))
    ob = link(bpy.data.objects.new(name, me)); ob['h'] = h; ob['w'] = width; return ob
def rrect(w, h, r, seg=12):
    pts = []
    for cx, cz, a0 in ((w / 2 - r, -h / 2 + r, -90), (w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg); pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts
SCREENS = {}
def bake(ob):
    bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active = ob
    keep = dict(ob.items()); bpy.ops.object.convert(target='MESH')
    for k, v in keep.items(): ob[k] = v
def make_phone(name, screen):
    PW, PH, PR, D, SW, SH = 0.600, 1.240, 0.086, 0.062, 0.560, 1.200
    me = bpy.data.meshes.new(name); bm = bmesh.new(); pts = rrect(PW, PH, PR)
    fv = [bm.verts.new((x, 0, z)) for x, z in pts]; bv = [bm.verts.new((x, D, z)) for x, z in pts]
    bm.faces.new(fv); bm.faces.new(list(reversed(bv)))
    for i in range(len(pts)): bm.faces.new((fv[i], fv[(i + 1) % len(pts)], bv[(i + 1) % len(pts)], bv[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.to_mesh(me); bm.free()
    me.materials.append(M_BODY); me.materials.append(M_GLASS)
    for p in me.polygons:
        if p.normal.y < -0.9: p.material_index = 1
        p.use_smooth = True
    ob = link(bpy.data.objects.new(name, me))
    bv_ = ob.modifiers.new('bev', 'BEVEL'); bv_.width = 0.006; bv_.segments = 4; bv_.limit_method = 'ANGLE'; bake(ob)
    sm = quad_mesh(name + '_scr', SW, SH, y=-0.0008)
    mat = mat_image(name + '_sm', TEX + screen + '.png', 1.0, 0.12, mask=TEX + 'screen_mask.png', flip_back=False); sm.materials.append(mat)
    so = link(bpy.data.objects.new(name + '_scr', sm)); so.parent = ob
    SCREENS[name] = [mat.node_tree.nodes['IMG'], screen]; ob['screen'] = so.name
    return ob
def set_screen(ph, screen):
    s = SCREENS[ph.name]
    if s[1] != screen: s[0].image = bpy.data.images.load(TEX + screen + '.png', check_existing=True); s[1] = screen
def make_text(name, txt, size, depth=0.08, color=WHITE):
    cu = bpy.data.curves.new(name, 'FONT'); cu.body = txt; cu.font = bpy.data.fonts.load(FONT, check_existing=True)
    cu.size = size; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.extrude = depth / 2; cu.bevel_depth = min(0.012, size * 0.02); cu.bevel_resolution = 2
    cu.materials.append(M_TEXT); ob = link(bpy.data.objects.new(name, cu), ('alpha', 'tcolor')); bake(ob); ob['tcolor'] = color; return ob
def merged(name, boxes, mat):
    """boxes: list of (cx, cy, cz, sx, sy, sz) -> one mesh"""
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    for cx, cy, cz, sx, sy, sz in boxes:
        r = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=r['verts']); bmesh.ops.translate(bm, vec=(cx, cy, cz), verts=r['verts'])
    bm.to_mesh(me); bm.free(); me.materials.append(mat); return link(bpy.data.objects.new(name, me))

# road + markings
road_me = bpy.data.meshes.new('road'); bm = bmesh.new()
bm.faces.new([bm.verts.new(v) for v in ((-60, -30, 0), (60, -30, 0), (60, 420, 0), (-60, 420, 0))]); bm.to_mesh(road_me); bm.free()
road_me.materials.append(mat_road()); road = link(bpy.data.objects.new('Road', road_me))
merged('Dashes', [(0, y + 0.9, 0.003, 0.12, 1.8, 0.006) for y in range(-20, 420, 4) if not (150 < y < 178)], M_DASH)
merged('Edges', [(sx * 3.4, 200, 0.003, 0.10, 460, 0.006) for sx in (-1, 1)], M_EDGE)
merged('Posts', [(sx * 4.1, y, 0.45, 0.08, 0.08, 0.9) for y in range(-10, 420, 6) for sx in (-1, 1)], M_POST)

# A — words painted on the asphalt
A_WORDS = [('ma', 'MA,', 4.05), ('samo', 'SAMO', 3.05), ('gledam', 'GLEDAM.', 2.05)]
A_OBJ = [(make_text('A_' + k, s, 0.62, 0.05), k, y) for k, s, y in A_WORDS]
# B — listing billboards + Ducati
BB = []
for i, tex in enumerate(['card_bmw', 'card_yamaha', 'card_triumph', 'card_sym', 'card_yamaha', 'card_bmw', 'card_sym', 'card_triumph']):
    side = -1 if i % 2 == 0 else 1; BB.append((make_quad(f'BB{i}', tex, 1.25), side, 8.0 + i * 2.8))
DUC = make_quad('Ducati', 'card_ducati', 1.3)
# C
BMW = make_quad('BMW', 'card_bmw', 1.5); T_KUP = make_text('T_kup', 'KUPUJEŠ?', 0.50)
PH_C = make_phone('PH_C', 'screen_form'); T_PRO = make_text('T_pro', 'PRODAJEŠ?', 0.50)
# D
import random; random.seed(7)
BARS = [merged(f'Bar{i}', [(x * 0.42, 0, 0.5 * hb, 0.26, 0.3, hb) for x in range(-7, 8) for hb in [max(0.08, math.exp(-(x / 4.2) ** 2) * random.uniform(0.55, 1.0))]], M_BAR) for i in range(26)]
T_IZD = make_text('T_izd', 'IZDIKTIRAJ', 0.65, 0.1); T_OPIS = make_text('T_opis', 'OPIS', 0.8, 0.1, color=BLUE)
T_A = make_text('T_A', 'A', 5.5, 0.9, BLUE); T_I = make_text('T_I', 'I', 5.5, 0.9, BLUE)
PH_D = make_phone('PH_D', 'screen_typed')
# E — gates
GATES = []
for k, (cat, scr, sign, flank) in enumerate([
        ('MOTORI', 'screen_feed', 'tab_moto', ('card_yamaha', 'card_triumph')),
        ('KVADOVI', 'screen_kvad', 'tab_atv', None),
        ('OPREMA', 'screen_oprema', 'tab_oprema', ('tile_oklopi', 'tile_gume')),
        ('SERVISI', 'screen_usluge', 'tile_servis', ('tile_detailing', 'tile_delovi'))]):
    g = dict(ph=make_phone(f'G{k}', scr), word=make_text(f'GW{k}', cat, 0.48), sign=make_quad(f'GS{k}', sign, 0.9 if sign.startswith('tab') else 0.55),
             fl=[make_quad(f'GF{k}{j}', t, 0.75 if t.startswith('card') else 0.6) for j, t in enumerate(flank)] if flank else [])
    GATES.append(g)
# F — mosaic of the whole app laid on the road
MOS_TEX = ['screen_feed', 'card_ducati', 'screen_kvad', 'tile_servis', 'screen_oprema', 'card_bmw', 'tab_moto', 'screen_usluge', 'tile_gume',
           'card_yamaha', 'screen_fav', 'tab_atv', 'card_triumph', 'screen_aires', 'tile_delovi', 'card_sym', 'screen_form', 'tile_oklopi',
           'tab_oprema', 'screen_listen', 'tile_detailing', 'screen_typed', 'card_ducati', 'screen_feed', 'card_bmw', 'tile_servis']
MOS = []; k = 0
for r in range(6):
    for col in range(5):
        if col == 2 and r in (2, 3): continue
        tex = MOS_TEX[k % len(MOS_TEX)]; k += 1; iw, ih = img_size(tex)
        sw, sh = 1.22, 2.0; wd = min(sw * 0.9, sh * 0.9 * iw / ih)
        q = make_quad(f'M{r}{col}', tex, wd, emission=0.7, gloss=0.0)
        cx, cy = (col - 2) * 1.34, MY + (2.5 - r) * 2.2
        MOS.append((q, cx, cy, math.hypot(cx, (cy - MY) * 0.6)))
PH_F = make_phone('PH_F', 'screen_feed')
T_CEO = make_text('T_ceo', 'CEO', 1.5, 0.12); T_MOTO = make_text('T_moto', 'MOTO', 1.5, 0.12); T_SVET = make_text('T_svet', 'SVET.', 1.5, 0.12, BLUE)
T_JED = make_text('T_jed', 'JEDNA', 0.5, 0.06); T_APL = make_text('T_apl', 'APLIKACIJA.', 0.38, 0.06, BLUE)
# G — final stage
LOGO = make_quad('Logo', 'logo', 2.0, emission=1.0, gloss=0.0)
PH_G = make_phone('PH_G', 'screen_feed')
T_PRE = make_text('T_pre', 'PREUZMI', 0.30, 0.06); T_KM = make_text('T_km', 'KUPIMOTOR', 0.30, 0.06, BLUE)
B_AS = make_quad('B_as', 'badge_as', 0.95, 1.0, 0.1); B_GP = make_quad('B_gp', 'badge_gp', 0.83, 1.0, 0.1)
FAR = [make_quad(f'FAR{i}', t, 1.0) for i, t in enumerate(['card_yamaha', 'card_bmw', 'card_triumph', 'card_sym'])]
# flash card glued to the lens
FL = link(bpy.data.objects.new('Flash', quad_mesh('flash', 1.0, 1.0)))
FL.data.materials.append(mat_flash()); FL['tcolor'] = (1.0, 1.0, 1.0); FL.parent = cam
FL.location = (0, 0, -0.03); FL.rotation_euler = (math.radians(90), 0, 0)

# ------------------------------------------------------------------ placement helpers
STAND = Matrix.Rotation(math.radians(90), 4, 'X')   # text: lying (XY, faces +Z) -> standing (faces -Y)
LIE = Matrix.Rotation(math.radians(-90), 4, 'X')     # quads/phones: standing (faces -Y) -> lying face-up, top towards +Y
def R(rx=0, ry=0, rz=0): return Euler((math.radians(rx), math.radians(ry), math.radians(rz)), 'XYZ').to_matrix().to_4x4()
def S(s): s = s if isinstance(s, (tuple, list)) else (s, s, s); return Matrix.Diagonal((*[max(1e-4, v) for v in s], 1))
def put(ob, loc, rot=(0, 0, 0), s=1.0, alpha=1.0, base=None):
    m = Matrix.Translation(loc) @ R(*rot)
    if base is not None: m = m @ base
    ob.matrix_world = m @ S(s); a = cl(alpha)
    ob['alpha'] = a
    if 'screen' in ob: bpy.data.objects[ob['screen']]['alpha'] = a
def hide(ob): put(ob, (0, -500, -50), s=1e-4, alpha=0.0)

def update(t):
    # camera
    tr, lens = (CAM1, 28) if t < T_CUT else (CAM2, 50)
    x, y, z, rx, ry, rz = [f(t) for f in tr]
    cam.location = (x, y, z); cam.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz)); cam_data.lens = lens
    # A
    for ob, k, yy in A_OBJ:
        p = pop(t, c(k) - 0.04, 0.32); put(ob, (0, yy, 0.005), s=(mix(0.6, 1, p), mix(0.6, 1, p), max(p, 1e-3)), alpha=lin(t, c(k) - 0.04, c(k) + 0.06))
    # B
    for ob, side, yy in BB:
        put(ob, (side * 1.75, yy, 1.05), (0, 0, -side * 37))
    flip = eo3(lin(t, c('motor') - 0.22, c('motor') + 0.12)); topple = eio(lin(t, 3.72, 4.08))
    h = DUC['h']; bz = mix(0.06, 0.01, topple)
    DUC.matrix_world = Matrix.Translation((0, 34.0, bz)) @ R(-90 * topple, 0, 90 * (1 - flip)) @ Matrix.Translation((0, 0, h / 2)) @ S(1.0)
    DUC['alpha'] = 1.0
    # C
    put(BMW, (-1.5, 39.0, 1.05), (0, 0, 10.8)); put(T_KUP, (-1.5, 39.0, 2.42), (0, 0, 10.8), s=pop(t, c('kupuješ') - 0.06), base=STAND)
    put(PH_C, (1.5, 42.5, 1.20), (0, 0, -10), s=1.8); set_screen(PH_C, 'screen_listen' if t >= c('izdiktiraj') - 0.05 else 'screen_form')
    put(T_PRO, (1.5, 42.5, 2.62), (0, 0, -10), s=pop(t, c('prodaješ') - 0.06), base=STAND)
    # D — voice waveform out of the centre line
    g = lin(t, 5.95, 6.35) * (1 - lin(t, 10.2, 10.6))
    for i, b in enumerate(BARS):
        hgt = 0.03 + g * min(1.25, env(t - 0.06 - i * 0.05) * 1.6)
        put(b, (0, 45.0 + i * 1.15, 0), s=(1, 1, hgt), alpha=1.0 if g > 0.001 else 0.0)
    out = eio(lin(t, 7.38, 7.62))
    put(T_IZD, (0, 48.5, 3.15 + 3 * out), s=pop(t, c('izdiktiraj') - 0.05), alpha=1 - out, base=STAND)
    put(T_OPIS, (0, 48.5, 2.35 + 3 * out), s=pop(t, c('opis') - 0.05), alpha=1 - out, base=STAND)
    ai = pop(t, c('eaj') - 0.08, 0.42, 1.2)
    put(T_A, (-2.4, 62.0, mix(-3.6, 2.0, ai)), base=STAND); put(T_I, (1.45, 62.0, mix(-3.6, 2.0, pop(t, c('eaj') + 0.02, 0.42, 1.2))), base=STAND)
    lift = eio(lin(t, 9.95, 10.4))
    put(PH_D, (0, 80.0 + 2 * lift, 1.35 + 5.5 * lift), (-40 * lift, 0, 0), s=1.25)
    set_screen(PH_D, 'screen_aires' if t >= c('oglas') - 0.05 else 'screen_typed')
    # E — gates rise on the beat, we fly through the screens
    for k, gd in enumerate(GATES):
        cue = c(CATS[k]); yy = YG[k]; up = pop(t, cue - 0.5, 0.34, 1.1)
        gz = mix(-3.0, 1.6, up)
        put(gd['ph'], (0, yy, gz), s=2.4)
        put(gd['sign'], (0, yy - 0.05, gz + 1.49 + 0.12 + gd['sign']['h'] / 2), s=1.0)
        put(gd['word'], (0, yy - 2.0, 0.40), s=pop(t, cue - 0.1, 0.28), base=STAND)
        for j, f in enumerate(gd['fl']):
            sd = -1 if j == 0 else 1; fu = pop(t, cue - 0.42 + 0.06 * j, 0.34, 1.1)
            put(f, (sd * 1.55, yy + 0.4, mix(-2.0, 1.25, fu)), (0, 0, -sd * 22))
    # F — mosaic
    for q, cx, cy, d in MOS:
        ap = eo3(lin(t, 14.35 + d * 0.07, 14.35 + d * 0.07 + 0.34)); dis = eio(lin(t, c('jedna') + 0.15 + (4.5 - d) * 0.05, c('jedna') + 0.4 + (4.5 - d) * 0.05))
        if ap <= 0 or dis >= 1: hide(q); continue
        put(q, (cx, cy, 0.01 + 0.6 * dis), (90 * (1 - ap) + 120 * dis, 0, 0), s=1 - 0.6 * dis, alpha=1 - dis, base=LIE)
    pf = eo3(lin(t, 14.35, 14.7))
    put(PH_F, (0, MY, 0.09), (90 * (1 - pf), 0, 0), s=1.4, alpha=pf, base=LIE)
    gone = eio(lin(t, 16.05, 16.35))
    for ob, k, yy, d0 in ((T_CEO, 'ceo', MY + 2.2, 0.0), (T_MOTO, 'motosvet', MY + 0.2, 0.0), (T_SVET, 'motosvet', MY - 1.8, 0.28)):
        p = pop(t, c(k) - 0.06 + d0, 0.3)
        put(ob, (0, yy, 0.9 + 4.5 * gone), s=(p, p, p), alpha=lin(t, c(k) - 0.06 + d0, c(k) + d0) * (1 - gone))
    put(T_JED, (0, MY + 1.45, 0.06), s=pop(t, c('jedna') - 0.05, 0.3)); put(T_APL, (0, MY - 1.45, 0.06), s=pop(t, c('aplikacija') - 0.05, 0.3))
    # G — final stage
    lg = pop(t, T_CUT, 0.4, 1.4)
    put(LOGO, (0, 304.0, 3.62), s=mix(1.25, 1.0, lg) if t >= T_CUT else 1e-4, alpha=lin(t, T_CUT, T_CUT + 0.08))
    php = pop(t, c('motor', 1) - 0.05, 0.45, 1.2)
    put(PH_G, (0, 304.0, mix(-1.2, 2.15, php)), (0, 0, 4 * math.sin(t * 1.3)), s=1.6)
    seq = ['screen_feed', 'screen_kvad', 'screen_oprema', 'screen_usluge', 'screen_fav', 'screen_aires']
    set_screen(PH_G, seq[int(max(0, (t - c('preuzmi')) / BEAT)) % len(seq)] if t >= c('preuzmi') else 'screen_feed')
    put(T_PRE, (0, 304.0, 0.86), s=pop(t, c('preuzmi') - 0.05), base=STAND); put(T_KM, (0, 304.0, 0.50), s=pop(t, c('preuzmi') + 0.15), base=STAND)
    put(B_AS, (-0.52, 303.9, 0.20), s=pop(t, c('odmah') - 0.05)); put(B_GP, (0.50, 303.9, 0.20), s=pop(t, c('odmah') + 0.07))
    for i, f in enumerate(FAR):
        sd = -1 if i % 2 == 0 else 1; put(f, (sd * 2.7, 309.0 + i * 3.5, 1.2), (0, 0, -sd * 30))
    # flash through the screen into the final stage
    fa = eio(lin(t, T_CUT - 0.2, T_CUT - 0.04)) * (1 - eio(lin(t, T_CUT + 0.04, T_CUT + 0.36)))
    FL['alpha'] = fa; FL['tcolor'] = tuple(mix(1.0, b, lin(t, T_CUT, T_CUT + 0.3)) for b in BLUE)
    FL.scale = (1, 1, 1)

def handler(scene, depsgraph=None):
    update((scene.frame_current + scene.frame_subframe - 1) / FPS)
bpy.app.handlers.frame_change_pre.append(handler)

if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    sc.render.use_lock_interface = True
    if STILL:
        for f in argv[4:]:
            sc.frame_set(int(f)); sc.render.filepath = OUT + f'still_{int(f):04d}'; bpy.ops.render.render(write_still=True)
    else:
        for fno in range(START + 1, END + 1):
            out = OUT + f'{fno:04d}.png'
            if os.path.exists(out) and os.path.getsize(out) > 1000: continue
            sc.frame_set(fno); sc.render.filepath = OUT + f'{fno:04d}'; bpy.ops.render.render(write_still=True)
