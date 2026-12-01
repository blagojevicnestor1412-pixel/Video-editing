"""Blender 4.2 — KupiMotor v3. Builds the 3D scene (modelled phone, glass screen, card planes, extruded type, lights,
glossy floor) and drives it per frame from the exported choreography (frames.json) with sub-frame interpolation
so EEVEE motion blur is real. Usage: blender -b -P build_and_render.py -- START END [samples]"""
import bpy, bmesh, json, math, sys, os
from mathutils import Matrix, Vector, Quaternion

D = '/home/user/Video-editing/kupimotor/blender/data/'
OUTDIR = '/home/user/Video-editing/kupimotor/blender/frames/'
FONT = '/home/user/Video-editing/kupimotor/assets/fonts/Unbounded-Black.ttf'
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
START, END = (int(argv[0]), int(argv[1])) if len(argv) >= 2 else (0, 1)
SAMPLES = int(argv[2]) if len(argv) >= 3 else 16
meta = json.load(open(D + 'meta.json')); FR = json.load(open(D + 'frames.json'))
U = 1 / 1000.0                                   # 1 px of the 2D layout = 1 mm
M3 = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0)))  # layout (x right, y down, z forward) -> Blender (x, y forward, z up)

def rot_my(rx, ry, rz):
    a, b, c = map(math.radians, (rx, ry, rz))
    Rx = Matrix(((1, 0, 0), (0, math.cos(a), -math.sin(a)), (0, math.sin(a), math.cos(a))))
    Ry = Matrix(((math.cos(b), 0, math.sin(b)), (0, 1, 0), (-math.sin(b), 0, math.cos(b))))
    Rz = Matrix(((math.cos(c), -math.sin(c), 0), (math.sin(c), math.cos(c), 0), (0, 0, 1)))
    return Ry @ Rx @ Rz
def world_matrix(center, rotd, s):
    R = M3 @ rot_my(*rotd) @ M3.transposed()
    return Matrix.Translation(M3 @ Vector(center) * U) @ R.to_4x4() @ Matrix.Diagonal((s, s, s, 1))
def mv(x, y, z): return M3 @ Vector((x, y, z)) * U     # map a layout-space local vertex into Blender local

# ------------------------------------------------------------------ scene
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'BLENDER_EEVEE_NEXT'
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, 100
sc.render.fps = 60; sc.frame_start, sc.frame_end = START + 1, END
sc.render.film_transparent = True
sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
sc.eevee.taa_render_samples = SAMPLES
sc.eevee.use_raytracing = True; sc.eevee.ray_tracing_method = 'SCREEN'
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
sc.eevee.use_shadows = False
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'; sc.render.image_settings.color_depth = '8'
sc.render.filepath = OUTDIR + '####'
w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.004, 0.006, 0.012, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 1.0

cam_data = bpy.data.cameras.new('Cam'); cam_data.lens = 50; cam_data.sensor_width = 36; cam_data.sensor_fit = 'HORIZONTAL'
cam_data.clip_start = 0.02; cam_data.clip_end = 100; cam_data.dof.use_dof = True; cam_data.dof.aperture_fstop = 2.2
cam = bpy.data.objects.new('Cam', cam_data); sc.collection.objects.link(cam); sc.camera = cam

def area(name, loc, target, energy, color, size, spec=0.25):
    ld = bpy.data.lights.new(name, 'AREA'); ld.energy = energy; ld.color = color; ld.size = size
    ob = bpy.data.objects.new(name, ld); sc.collection.objects.link(ob); ob.location = loc
    ld.specular_factor = spec
    d = Vector(target) - Vector(loc); ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); return ob
area('Key', (-1.6, -2.0, 1.8), (0, 0, 0), 220, (1, 0.97, 0.94), 2.5)
area('RimBlue', (1.8, 1.2, 0.9), (0, 0, 0), 420, (0.0, 0.54, 1.0), 1.5, spec=0.8)
area('RimBlue2', (-1.9, 1.0, -0.6), (0, 0, 0), 260, (0.1, 0.5, 1.0), 1.5)
area('Top', (0, -0.6, 2.6), (0, 0, 0), 120, (0.85, 0.9, 1.0), 3.0, spec=0.05)

# ------------------------------------------------------------------ materials
def nodes(mat): mat.use_nodes = True; nt = mat.node_tree; nt.nodes.clear(); return nt, nt.nodes, nt.links
def alpha_attr(n):
    a = n.new('ShaderNodeAttribute'); a.attribute_type = 'OBJECT'; a.attribute_name = 'alpha'; return a
def mat_metal(name, col, rough, metal=1.0, method='DITHERED'):
    m = bpy.data.materials.new(name); nt, n, l = nodes(m)
    p = n.new('ShaderNodeBsdfPrincipled'); p.inputs['Base Color'].default_value = (*col, 1); p.inputs['Metallic'].default_value = metal; p.inputs['Roughness'].default_value = rough
    tr = n.new('ShaderNodeBsdfTransparent'); mx = n.new('ShaderNodeMixShader'); o = n.new('ShaderNodeOutputMaterial'); a = alpha_attr(n)
    l.new(a.outputs['Fac'], mx.inputs[0]); l.new(tr.outputs[0], mx.inputs[1]); l.new(p.outputs[0], mx.inputs[2]); l.new(mx.outputs[0], o.inputs[0])
    m.surface_render_method = method; return m
def mat_image(name, img_path, emission=1.0, gloss=0.0, mask_path=None, method='BLENDED', flip_back=False):
    m = bpy.data.materials.new(name); nt, n, l = nodes(m)
    tx = n.new('ShaderNodeTexImage'); tx.image = bpy.data.images.load(img_path, check_existing=True); tx.interpolation = 'Cubic'; tx.name = 'IMG'
    if flip_back:   # cards seen from behind show their face un-mirrored (like a double-sided print)
        uvn = n.new('ShaderNodeUVMap'); sp = n.new('ShaderNodeSeparateXYZ'); l.new(uvn.outputs[0], sp.inputs[0])
        geo = n.new('ShaderNodeNewGeometry'); inv = n.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0; l.new(sp.outputs['X'], inv.inputs[1])
        mxu = n.new('ShaderNodeMix'); mxu.data_type = 'FLOAT'; nb = n.new('ShaderNodeMath'); nb.operation = 'SUBTRACT'; nb.inputs[0].default_value = 1.0; l.new(geo.outputs['Backfacing'], nb.inputs[1]); l.new(nb.outputs[0], mxu.inputs['Factor']); l.new(sp.outputs['X'], mxu.inputs[2]); l.new(inv.outputs[0], mxu.inputs[3])
        cmb = n.new('ShaderNodeCombineXYZ'); l.new(mxu.outputs[0], cmb.inputs['X']); l.new(sp.outputs['Y'], cmb.inputs['Y']); l.new(cmb.outputs[0], tx.inputs[0])
    em = n.new('ShaderNodeEmission'); em.inputs['Strength'].default_value = emission; l.new(tx.outputs['Color'], em.inputs['Color'])
    shader = em.outputs[0]
    if gloss > 0:   # glass reflection on top of the emissive UI
        gl = n.new('ShaderNodeBsdfGlossy'); gl.inputs['Roughness'].default_value = 0.06
        fr = n.new('ShaderNodeFresnel'); fr.inputs['IOR'].default_value = 1.5
        mfac = n.new('ShaderNodeMath'); mfac.operation = 'MULTIPLY'; mfac.inputs[1].default_value = gloss; l.new(fr.outputs[0], mfac.inputs[0])
        em0 = n.new('ShaderNodeEmission'); em0.inputs['Strength'].default_value = 0.0
        mx0 = n.new('ShaderNodeMixShader'); l.new(mfac.outputs[0], mx0.inputs[0]); l.new(em0.outputs[0], mx0.inputs[1]); l.new(gl.outputs[0], mx0.inputs[2])
        add = n.new('ShaderNodeAddShader'); l.new(em.outputs[0], add.inputs[0]); l.new(mx0.outputs[0], add.inputs[1]); shader = add.outputs[0]
    a = alpha_attr(n); fac = a.outputs['Fac']
    m1 = n.new('ShaderNodeMath'); m1.operation = 'MULTIPLY'; l.new(fac, m1.inputs[0]); l.new(tx.outputs['Alpha'], m1.inputs[1]); fac = m1.outputs[0]
    if mask_path:
        mk = n.new('ShaderNodeTexImage'); mk.image = bpy.data.images.load(mask_path, check_existing=True); mk.image.colorspace_settings.name = 'Non-Color'
        uv = n.new('ShaderNodeUVMap'); l.new(uv.outputs[0], mk.inputs[0]); l.new(uv.outputs[0], tx.inputs[0])
        m2 = n.new('ShaderNodeMath'); m2.operation = 'MULTIPLY'; l.new(fac, m2.inputs[0]); l.new(mk.outputs['Color'], m2.inputs[1]); fac = m2.outputs[0]
    tr = n.new('ShaderNodeBsdfTransparent'); mx = n.new('ShaderNodeMixShader'); o = n.new('ShaderNodeOutputMaterial')
    l.new(fac, mx.inputs[0]); l.new(tr.outputs[0], mx.inputs[1]); l.new(shader, mx.inputs[2]); l.new(mx.outputs[0], o.inputs[0])
    m.surface_render_method = method; m.use_backface_culling = False; return m
def mat_text(name):
    """front faces: object colour (emissive-ish), extrusion: deep brand blue metal."""
    m = bpy.data.materials.new(name); nt, n, l = nodes(m)
    geo = n.new('ShaderNodeNewGeometry'); vt = n.new('ShaderNodeVectorTransform'); vt.vector_type = 'NORMAL'; vt.convert_from = 'WORLD'; vt.convert_to = 'OBJECT'
    l.new(geo.outputs['Normal'], vt.inputs[0]); sep = n.new('ShaderNodeSeparateXYZ'); l.new(vt.outputs[0], sep.inputs[0])
    front = n.new('ShaderNodeMath'); front.operation = 'GREATER_THAN'; front.inputs[1].default_value = 0.6; l.new(sep.outputs['Z'], front.inputs[0])
    col = n.new('ShaderNodeAttribute'); col.attribute_type = 'OBJECT'; col.attribute_name = 'tcolor'
    pf = n.new('ShaderNodeBsdfPrincipled'); pf.inputs['Roughness'].default_value = 0.35; l.new(col.outputs['Color'], pf.inputs['Base Color'])
    l.new(col.outputs['Color'], pf.inputs['Emission Color']); pf.inputs['Emission Strength'].default_value = 0.85
    ps = n.new('ShaderNodeBsdfPrincipled'); ps.inputs['Base Color'].default_value = (0.0, 0.16, 0.55, 1); ps.inputs['Metallic'].default_value = 0.7; ps.inputs['Roughness'].default_value = 0.25
    mxf = n.new('ShaderNodeMixShader'); l.new(front.outputs[0], mxf.inputs[0]); l.new(ps.outputs[0], mxf.inputs[1]); l.new(pf.outputs[0], mxf.inputs[2])
    a = alpha_attr(n); tr = n.new('ShaderNodeBsdfTransparent'); mx = n.new('ShaderNodeMixShader'); o = n.new('ShaderNodeOutputMaterial')
    l.new(a.outputs['Fac'], mx.inputs[0]); l.new(tr.outputs[0], mx.inputs[1]); l.new(mxf.outputs[0], mx.inputs[2]); l.new(mx.outputs[0], o.inputs[0])
    m.surface_render_method = 'DITHERED'; return m

M_BODY = mat_metal('Titanium', (0.035, 0.038, 0.045), 0.22)
M_GLASS = mat_metal('BlackGlass', (0.003, 0.003, 0.004), 0.04, metal=0.0)
M_TEXT = mat_text('HeroType')

# ------------------------------------------------------------------ geometry builders (layout-space -> Blender local)
def rrect_pts(w, h, r, seg=14):
    pts = []
    for cx, cy, a0 in ((w / 2 - r, -h / 2 + r, -90), (w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg); pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts
def make_phone(name):
    PW, PH, PR, BZ, SW, SH = meta['PW'], meta['PH'], meta['PR'], meta['BZ'], meta['SW'], meta['SH']; depth = 62
    me = bpy.data.meshes.new(name + '_body'); bm = bmesh.new()
    pts = rrect_pts(PW, PH, PR)
    fv = [bm.verts.new(mv(x, y, 0)) for x, y in pts]; bv = [bm.verts.new(mv(x, y, depth)) for x, y in pts]
    ff = bm.faces.new(fv); bf = bm.faces.new(list(reversed(bv)))
    for i in range(len(pts)): bm.faces.new((fv[i], fv[(i + 1) % len(pts)], bv[(i + 1) % len(pts)], bv[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.normal_update(); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    me.materials.append(M_BODY); me.materials.append(M_GLASS)
    for p in me.polygons:
        if p.normal.y < -0.9: p.material_index = 1            # front face = black glass
    bev = ob.modifiers.new('bev', 'BEVEL'); bev.width = 0.006; bev.segments = 5; bev.limit_method = 'ANGLE'
    for p in me.polygons: p.use_smooth = True
    # screen
    sm = bpy.data.meshes.new(name + '_screen'); bm = bmesh.new()
    v = [bm.verts.new(mv(x, y, -0.8)) for x, y in ((-SW / 2, -SH / 2), (SW / 2, -SH / 2), (SW / 2, SH / 2), (-SW / 2, SH / 2))]
    f = bm.faces.new(v); uvl = bm.loops.layers.uv.new('UVMap')
    for lp, uv in zip(f.loops, ((0, 1), (1, 1), (1, 0), (0, 0))): lp[uvl].uv = uv
    bm.to_mesh(sm); bm.free(); so = bpy.data.objects.new(name + '_screen', sm); sc.collection.objects.link(so); so.parent = ob
    ms = mat_image(name + '_scrmat', D + 'tex/screen_feed.png', emission=1.0, gloss=0.12, mask_path=D + 'tex/screen_mask.png', method='DITHERED')
    sm.materials.append(ms)
    ob['alpha'] = 1.0; so['alpha'] = 1.0
    return dict(ob=ob, parts=[ob, so], img=ms.node_tree.nodes['IMG'], kind='phone')
def make_quad(name, tex):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    v = [bm.verts.new(mv(x, y, 0)) for x, y in ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5))]
    f = bm.faces.new(v); uvl = bm.loops.layers.uv.new('UVMap')
    for lp, uv in zip(f.loops, ((0, 1), (1, 1), (1, 0), (0, 0))): lp[uvl].uv = uv
    bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    m = mat_image(name + '_mat', D + f'tex/{tex}.png', emission=0.97, gloss=0.18, flip_back=True); me.materials.append(m); ob['alpha'] = 1.0
    return dict(ob=ob, parts=[ob], img=m.node_tree.nodes['IMG'], kind='quad', tex=tex)
def make_hero(name, txt, size, depth):
    cu = bpy.data.curves.new(name, 'FONT'); cu.body = txt; cu.font = bpy.data.fonts.load(FONT, check_existing=True)
    cu.size = size * U; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.extrude = depth * U / 2; cu.bevel_depth = 0.0025; cu.bevel_resolution = 3
    tx = bpy.data.objects.new(name + '_txt', cu); sc.collection.objects.link(tx); cu.materials.append(M_TEXT)
    tx.rotation_euler = (math.radians(90), 0, 0); tx.location = (0, depth * U / 2, 0)       # front face at the pivot, extrusion goes back
    em = bpy.data.objects.new(name, None); sc.collection.objects.link(em); tx.parent = em
    tx['alpha'] = 1.0; tx['tcolor'] = (1.0, 1.0, 1.0)
    return dict(ob=em, parts=[tx], kind='hero')
def make_floor():
    me = bpy.data.meshes.new('floor'); bm = bmesh.new()
    v = [bm.verts.new((x, y, 0)) for x, y in ((-6, -3), (6, -3), (6, 12), (-6, 12))]; bm.faces.new(v); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new('Floor', me); sc.collection.objects.link(ob)
    m = bpy.data.materials.new('FloorMat'); nt, n, l = nodes(m)
    p = n.new('ShaderNodeBsdfPrincipled'); p.inputs['Base Color'].default_value = (0.004, 0.006, 0.012, 1); p.inputs['Roughness'].default_value = 0.14; p.inputs['Specular IOR Level'].default_value = 0.7
    # fade the floor out with distance from the hero so it melts into the background
    tc = n.new('ShaderNodeTexCoord'); ob_c = n.new('ShaderNodeVectorMath'); ob_c.operation = 'LENGTH'; l.new(tc.outputs['Object'], ob_c.inputs[0])
    rmp = n.new('ShaderNodeMapRange'); rmp.inputs['From Min'].default_value = 0.4; rmp.inputs['From Max'].default_value = 2.6; rmp.inputs['To Min'].default_value = 1; rmp.inputs['To Max'].default_value = 0
    l.new(ob_c.outputs['Value'], rmp.inputs['Value'])
    a = alpha_attr(n); mul = n.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; l.new(a.outputs['Fac'], mul.inputs[0]); l.new(rmp.outputs['Result'], mul.inputs[1])
    tr = n.new('ShaderNodeBsdfTransparent'); mx = n.new('ShaderNodeMixShader'); o = n.new('ShaderNodeOutputMaterial')
    l.new(mul.outputs[0], mx.inputs[0]); l.new(tr.outputs[0], mx.inputs[1]); l.new(p.outputs[0], mx.inputs[2]); l.new(mx.outputs[0], o.inputs[0])
    m.surface_render_method = 'BLENDED'; me.materials.append(m); ob['alpha'] = 0.0
    return ob

# ------------------------------------------------------------------ build object pool from the export
POOL = {}; FLOOR = make_floor()
first = {}
for f in FR:
    for o in f['objs']:
        if 'oid' in o and o['oid'] not in first: first[o['oid']] = o
for oid, o in first.items():
    if o['kind'] == 'phone': POOL[oid] = make_phone(oid)
    elif o['kind'] == 'quad': POOL[oid] = make_quad(oid, o['tex'])
    elif o['kind'] == 'hero': POOL[oid] = make_hero(oid, o['txt'], o['size'], o['depth'])
# bake static geometry (bevelled phone bodies, extruded text) into plain meshes -> no re-evaluation per motion-blur step
for oid, ent in POOL.items():
    for part in ent['parts']:
        if part.type == 'FONT' or part.modifiers:
            bpy.ops.object.select_all(action='DESELECT'); part.select_set(True); bpy.context.view_layer.objects.active = part
            keep = dict(part.items()); bpy.ops.object.convert(target='MESH')
            for k, v in keep.items(): part[k] = v
    if ent['kind'] == 'phone' and ent['ob'].type == 'MESH' and ent['ob'].modifiers:
        pass
IMG_CACHE = {}
def image(path):
    if path not in IMG_CACHE:
        IMG_CACHE[path] = bpy.data.images.load(path, check_existing=True)
        if len(IMG_CACHE) > 80:
            k = next(iter(IMG_CACHE)); im = IMG_CACHE.pop(k)
            if im.users == 0: bpy.data.images.remove(im)
    return IMG_CACHE[path]

# ------------------------------------------------------------------ per-frame driver (with sub-frame interpolation)
BYF = [{o['oid']: o for o in f['objs'] if 'oid' in o} for f in FR]
FLOORS = [next((o for o in f['objs'] if o['kind'] == 'floor'), None) for f in FR]
def lerp(a, b, p): return a + (b - a) * p
def lerpv(a, b, p): return [lerp(x, y, p) for x, y in zip(a, b)]
def cam_at(fi, p):
    c0, c1 = FR[fi]['cam'], FR[min(fi + 1, len(FR) - 1)]['cam']
    pos = lerpv(c0['pos'], c1['pos'], p)
    R0 = Matrix(c0['R']); R1 = Matrix(c1['R'])
    q = R0.to_quaternion().slerp(R1.to_quaternion(), p); R = q.to_matrix()
    X = M3 @ R.col[0]; Yd = M3 @ R.col[1]; Z = M3 @ R.col[2]
    m = Matrix((X, -Yd, -Z)).transposed().to_4x4(); m.translation = M3 @ Vector(pos) * U; return m
def apply(frame_float):
    fi = max(0, min(len(FR) - 1, int(math.floor(frame_float)) - 1)); p = frame_float - math.floor(frame_float)
    if fi >= len(FR) - 1: p = 0.0
    A, B = BYF[fi], BYF[min(fi + 1, len(FR) - 1)]
    cam.matrix_world = cam_at(fi, p)
    focus = None
    for oid, ent in POOL.items():
        a, b = A.get(oid), B.get(oid)
        if a is None and b is None or (a is None and p < 0.5) or (b is None and p >= 0.5 and a is None):
            for part in ent['parts']: part['alpha'] = 0.0
            ent['ob'].matrix_world = Matrix.Translation((0, -50, 0)); continue
        if a is None: a = b
        if b is None: b = a
        c = lerpv(a['center'], b['center'], p); r = lerpv(a['rot'], b['rot'], p); al = lerp(a['alpha'], b['alpha'], p)
        if ent['kind'] == 'phone':
            s = lerp(a['scale'], b['scale'], p); ent['ob'].matrix_world = world_matrix(c, r, s)
            scr = a['screen'] if p < 0.5 else b['screen']
            if ent['img'].image.filepath != scr: ent['img'].image = image(scr)
            if oid in ('phone_main', 'phone_d3') and al > 0.9 and a.get('focus'): focus = a['focus']
        elif ent['kind'] == 'quad':
            sz = lerpv(a['size'], b['size'], p)
            ent['ob'].matrix_world = world_matrix(c, r, 1.0) @ Matrix.Diagonal((sz[0] * U * 1000, 1, sz[1] * U * 1000, 1)) if False else \
                world_matrix(c, r, 1.0) @ (M3 @ Matrix.Diagonal((sz[0], sz[1], 1)) @ M3.transposed()).to_4x4()
            tex = a['tex']
            if tex != ent.get('tex'):
                ent['img'].image = image(D + f'tex/{tex}.png'); ent['tex'] = tex
        else:
            ent['ob'].matrix_world = world_matrix(c, r, 1.0)
            col = a.get('color', [255, 255, 255]); ent['parts'][0]['tcolor'] = tuple((v / 255.0) ** 2.2 for v in col)
            if focus is None and al > 0.5 and a.get('focus'): focus = a['focus']
        for part in ent['parts']: part['alpha'] = max(0.0, min(1.0, al))
    fl = FLOORS[fi] or FLOORS[min(fi + 1, len(FR) - 1)]
    if fl:
        FLOOR.location = (0, fl['z'] * U, -fl['y'] * U); FLOOR['alpha'] = 1.0
    else: FLOOR['alpha'] = 0.0; FLOOR.location = (0, 0, -50)
    if focus: cam_data.dof.focus_distance = max(0.2, focus * U)
def handler(scene, depsgraph=None):
    apply(scene.frame_current + scene.frame_subframe)
bpy.app.handlers.frame_change_pre.append(handler)

if __name__ == '__main__':
    os.makedirs(OUTDIR, exist_ok=True)
    if len(argv) >= 4 and argv[3] == 'still':
        for fno in range(START + 1, END + 1):
            sc.frame_set(fno); sc.render.filepath = OUTDIR + f'still_{fno:04d}'; bpy.ops.render.render(write_still=True)
    else:   # frame-by-frame (the handler-driven scene is evaluated reliably), resumable
        sc.render.use_lock_interface = True
        for fno in range(START + 1, END + 1):
            out = OUTDIR + f'{fno:04d}.png'
            if os.path.exists(out) and os.path.getsize(out) > 1000: continue
            sc.frame_set(fno); sc.render.filepath = OUTDIR + f'{fno:04d}'; bpy.ops.render.render(write_still=True)
