"""PERSONAL PORTFOLIO - 3D scena (Blender 4.x, EEVEE).
blender -b -P scripts/build_portfolio.py  -> build/portfolio.blend
Scene:
  S1 0-160    3D kineticka tipografija VIDEO / EDITING, kamera prolazi kroz slovo O
  S2 160-318  BJJ tatami, bullet-time bacanje (stilizovani likovi bez lica)
  S2->S3      tatami se smanjuje i postaje sadrzaj preview monitora
  S3 300-408  3D montazni prostor: timeline, keyframe-ovi, skopovi, plutajuci slojevi
  (405-556 pokrivaju 2D demonstracije na V2)
  S4 528-752  razbacani klipovi se sklapaju u jednu sliku -> sazimaju u liniju svetla
  S5 750-840  linija svetla postaje horizont za zavrsnu kartu
"""
import bpy, bmesh, math, os, sys, random, json
from mathutils import Vector, Euler
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import *

random.seed(7)
TEX = B("tex")
FONT_BLACK = A("fonts", "InterDisplay-Black.otf")
FONT_SEMI = A("fonts", "Inter-SemiBold.ttf")
BLUE = (0.10, 0.45, 1.0)

# ------------------------------------------------------------ reset
bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
scn.render.fps = FPS
scn.frame_start, scn.frame_end = 0, NF - 1
scn.render.resolution_x, scn.render.resolution_y = RW, RH
scn.render.engine = "BLENDER_EEVEE"
ee = scn.eevee
ee.taa_render_samples = 16
ee.use_bloom = True; ee.bloom_threshold = 0.9; ee.bloom_intensity = 0.04; ee.bloom_radius = 5.5
ee.use_ssr = True; ee.use_ssr_refraction = False; ee.ssr_thickness = 0.4; ee.ssr_quality = 0.5
ee.use_gtao = True; ee.gtao_distance = 1.0
ee.use_soft_shadows = True; ee.shadow_cube_size = "1024"; ee.shadow_cascade_size = "2048"
ee.use_volumetric_lights = True; ee.volumetric_tile_size = "8"; ee.volumetric_end = 80
ee.use_motion_blur = True; ee.motion_blur_shutter = 0.5
scn.render.film_transparent = False
try:
    scn.view_settings.view_transform = "AgX"
    scn.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    scn.view_settings.view_transform = "Filmic"
scn.render.image_settings.file_format = "PNG"
scn.render.image_settings.color_depth = "8"

world = bpy.data.worlds.new("W"); scn.world = world; world.use_nodes = True
wn = world.node_tree.nodes
wn["Background"].inputs[0].default_value = (0.0025, 0.003, 0.0045, 1)
wn["Background"].inputs[1].default_value = 1.0
vol = wn.new("ShaderNodeVolumePrincipled")
vol.inputs["Density"].default_value = 0.012
vol.inputs["Anisotropy"].default_value = 0.55
world.node_tree.links.new(vol.outputs[0], wn["World Output"].inputs["Volume"])
# gustina magle po scenama
def kvol(fr, v):
    vol.inputs["Density"].default_value = v
    vol.inputs["Density"].keyframe_insert("default_value", frame=fr)
kvol(0, 0.004); kvol(150, 0.004); kvol(172, 0.007); kvol(296, 0.007); kvol(318, 0.0015); kvol(520, 0.0015); kvol(540, 0.0025); kvol(716, 0.0025); kvol(744, 0.0012)

# ------------------------------------------------------------ helpers
def link(o, col=None):
    (col or scn.collection).objects.link(o); return o

def mat(name, color=(0.8, 0.8, 0.8), metal=0.0, rough=0.4, emit=None, estr=0.0, alpha=1.0, spec=0.5):
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    try: p.inputs["Specular IOR Level"].default_value = spec
    except KeyError: pass
    if emit:
        p.inputs["Emission Color"].default_value = (*emit, 1)
        p.inputs["Emission Strength"].default_value = estr
    if alpha < 1:
        p.inputs["Alpha"].default_value = alpha
        m.blend_method = "BLEND"; m.shadow_method = "NONE"; m.show_transparent_back = False
    return m

def img_mat(name, path, estr=1.0, rough=0.35, base_dark=False, alpha=False):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; p = nt.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(path, check_existing=True)
    t.extension = "CLIP"
    nt.links.new(t.outputs[0], p.inputs["Base Color"])
    nt.links.new(t.outputs[0], p.inputs["Emission Color"])
    p.inputs["Emission Strength"].default_value = estr
    p.inputs["Roughness"].default_value = rough
    if base_dark:
        p.inputs["Base Color"].default_value = (0, 0, 0, 1)
        nt.links.remove(p.inputs["Base Color"].links[0])
    if alpha:
        nt.links.new(t.outputs[1], p.inputs["Alpha"])
        m.blend_method = "BLEND"; m.shadow_method = "NONE"
    m["tex"] = t.name
    return m

def emit_mat(name, color, s):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    e = nt.nodes.new("ShaderNodeEmission"); o = nt.nodes.new("ShaderNodeOutputMaterial")
    e.inputs[0].default_value = (*color, 1); e.inputs[1].default_value = s
    nt.links.new(e.outputs[0], o.inputs[0])
    return m

def kv(sock, fr, v, interp=None):
    sock.default_value = v; sock.keyframe_insert("default_value", frame=fr)

def box(name, size, loc, m=None, bevel=0.0):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]; v.co.y *= size[1]; v.co.z *= size[2]
    bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me)); o.location = loc
    if m: me.materials.append(m)
    if bevel:
        b = o.modifiers.new("b", "BEVEL"); b.width = bevel; b.segments = 3
    return o

def plane(name, w, h, loc, m=None, rot=(0, 0, 0)):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    for v in bm.verts:
        v.co.x *= w; v.co.y *= h
    uv = bm.loops.layers.uv.new("UV")
    for fc in bm.faces:
        for l in fc.loops:
            l[uv].uv = (l.vert.co.x / w + 0.5, l.vert.co.y / h + 0.5)
    bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me)); o.location = loc; o.rotation_euler = rot
    if m: me.materials.append(m)
    return o

def rrect(name, w, h, r, depth, loc, m=None, rot=(0, 0, 0), seg=6):
    """zaobljen pravougaonik sa UV (front lice) - paneli/ekrani"""
    import math as M
    pts = []
    for cx, cy, a0 in ((w/2-r, h/2-r, 0), (-w/2+r, h/2-r, 90), (-w/2+r, -h/2+r, 180), (w/2-r, -h/2+r, 270)):
        for i in range(seg + 1):
            a = M.radians(a0 + 90 * i / seg)
            pts.append((cx + r * M.cos(a), cy + r * M.sin(a)))
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    top = [bm.verts.new((x, y, depth / 2)) for x, y in pts]
    bot = [bm.verts.new((x, y, -depth / 2)) for x, y in pts]
    ft = bm.faces.new(top); fb = bm.faces.new(list(reversed(bot)))
    n = len(pts)
    for i in range(n):
        bm.faces.new((top[i], bot[i], bot[(i+1) % n], top[(i+1) % n]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv = bm.loops.layers.uv.new("UV")
    for fc in bm.faces:
        for l in fc.loops:
            l[uv].uv = (l.vert.co.x / w + 0.5, l.vert.co.y / h + 0.5)
    bm.normal_update()
    for fc in bm.faces:
        fc.material_index = 0 if fc.normal.z > 0.5 else (1 if fc.normal.z < -0.5 else 2)
    bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me)); o.location = loc; o.rotation_euler = rot
    return o

def setmats(o, *ms):
    # NAPOMENA: materials.clear() bi resetovao material_index na 0
    for m in ms: o.data.materials.append(m)

def empty(name, loc=(0, 0, 0)):
    e = link(bpy.data.objects.new(name, None)); e.location = loc; e.empty_display_size = 0.3; return e

def key(o, fr, loc=None, rot=None, scale=None, interp=None):
    if loc is not None: o.location = loc; o.keyframe_insert("location", frame=fr)
    if rot is not None: o.rotation_euler = rot; o.keyframe_insert("rotation_euler", frame=fr)
    if scale is not None:
        o.scale = scale if hasattr(scale, "__len__") else (scale,) * 3
        o.keyframe_insert("scale", frame=fr)

def set_interp(o, interp="BEZIER", easing="AUTO", path=None):
    ad = o.animation_data
    if not ad or not ad.action: return
    for fc in ad.action.fcurves:
        if path and fc.data_path != path: continue
        for k in fc.keyframe_points:
            k.interpolation = interp; k.easing = easing

def visible(o, start, end):
    """renderuje se samo u [start, end)"""
    for fr, h in ((0, start > 0), (start, False), (end, True)):
        if fr < 0: continue
        o.hide_render = h; o.keyframe_insert("hide_render", frame=fr)
        o.hide_viewport = h; o.keyframe_insert("hide_viewport", frame=fr)
    for fc in o.animation_data.action.fcurves:
        if fc.data_path in ("hide_render", "hide_viewport"):
            for k in fc.keyframe_points: k.interpolation = "CONSTANT"

def area(name, loc, energy, size, color=(1, 1, 1), rot=(0, 0, 0), shape="SQUARE", sy=None):
    l = bpy.data.lights.new(name, "AREA"); l.energy = energy; l.size = size; l.color = color
    if sy: l.shape = "RECTANGLE"; l.size_y = sy
    o = link(bpy.data.objects.new(name, l)); o.location = loc; o.rotation_euler = rot
    return o

def spot(name, loc, energy, angle, color=(1, 1, 1), blend=0.4, radius=0.1):
    l = bpy.data.lights.new(name, "SPOT"); l.energy = energy; l.spot_size = math.radians(angle)
    l.spot_blend = blend; l.color = color; l.shadow_soft_size = radius
    o = link(bpy.data.objects.new(name, l)); o.location = loc
    return o

def aim(o, target):
    d = Vector(target) - o.location
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

def kenergy(o, fr, e):
    o.data.energy = e; o.data.keyframe_insert("energy", frame=fr)

def text_mesh(name, body, font, size, extrude, bevel, align="CENTER"):
    cu = bpy.data.curves.new(name, "FONT"); cu.body = body
    cu.font = bpy.data.fonts.load(font, check_existing=True)
    cu.size = size; cu.extrude = extrude; cu.bevel_depth = bevel; cu.bevel_resolution = 3
    cu.align_x = align; cu.align_y = "BOTTOM"
    o = link(bpy.data.objects.new(name, cu))
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    bpy.data.objects.remove(o); bpy.data.curves.remove(cu)
    return link(bpy.data.objects.new(name, me))

def center_origin(o):
    vs = o.data.vertices
    c = sum((v.co for v in vs), Vector()) / len(vs)
    mn = Vector((min(v.co.x for v in vs), min(v.co.y for v in vs), min(v.co.z for v in vs)))
    mx = Vector((max(v.co.x for v in vs), max(v.co.y for v in vs), max(v.co.z for v in vs)))
    c = (mn + mx) / 2
    for v in vs: v.co -= c
    o.location += c
    return mx - mn

# ------------------------------------------------------------ zajednicki pod
M_FLOOR = mat("Floor", (0.012, 0.013, 0.016), 0.0, 0.18, spec=0.6)
floor = plane("Floor", 220, 220, (0, 40, 0), M_FLOOR)

# ============================================================ S1: VIDEO / EDITING
M_TXT = mat("Letters", (0.85, 0.87, 0.9), 0.75, 0.22)
letters = []
def word(txt, z, size):
    cu = bpy.data.curves.new("tmp", "FONT"); cu.font = bpy.data.fonts.load(FONT_BLACK, check_existing=True)
    cu.size = size; cu.align_x = "LEFT"
    tmp = link(bpy.data.objects.new("tmp", cu))
    def width(s):
        cu.body = s; bpy.context.view_layer.update(); return tmp.dimensions.x
    total = width(txt)
    out = []
    for i, ch in enumerate(txt):
        right = width(txt[:i + 1]); wch = width(ch)
        x_left = right - wch - total / 2
        o = text_mesh("L_%s_%d_%s" % (txt, i, ch), ch, FONT_BLACK, size, 0.16, 0.012, "LEFT")
        o.rotation_euler = (math.radians(90), 0, 0)
        o.location = (x_left, 0, z)
        dims = center_origin(o)
        o.data.materials.append(M_TXT)
        out.append(o)
    bpy.data.objects.remove(tmp); bpy.data.curves.remove(cu)
    return out

# text_mesh pravi mesh u lokalnim XY; rotacija 90deg oko X ga uspravlja (lice ka -Y)
# center_origin radi u lokalnim koordinatama pa koristimo world posle rotacije:
def fix_world(o):
    o.rotation_euler = (math.radians(90), 0, 0)
    bpy.context.view_layer.update()
    mw = o.matrix_world.copy()
    o.data.transform(mw); o.matrix_world.identity()
    vs = o.data.vertices
    mn = Vector((min(v.co.x for v in vs), min(v.co.y for v in vs), min(v.co.z for v in vs)))
    mx = Vector((max(v.co.x for v in vs), max(v.co.y for v in vs), max(v.co.z for v in vs)))
    c = (mn + mx) / 2
    for v in vs: v.co -= c
    o.location = c
    return mx - mn

def word2(txt, z, size):
    cu = bpy.data.curves.new("tmp", "FONT"); cu.font = bpy.data.fonts.load(FONT_BLACK, check_existing=True)
    cu.size = size; cu.align_x = "LEFT"; cu.space_character = 1.04
    tmp = link(bpy.data.objects.new("tmp", cu))
    def width(s):
        cu.body = s; bpy.context.view_layer.update(); return tmp.dimensions.x
    total = width(txt)
    out = []
    for i, ch in enumerate(txt):
        right = width(txt[:i + 1]) * 1.0 + i * 0.03 * size
        wch = width(ch)
        o = text_mesh("L_%s_%d" % (txt, i), ch, FONT_BLACK, size, 0.16, 0.012, "LEFT")
        o.location = (0, 0, 0)
        fix_world(o)
        o.location.x = right - wch / 2 - (total + (len(txt) - 1) * 0.03 * size) / 2
        o.location.z = z + o.location.z
        o.data.materials.append(M_TXT)
        out.append(o)
    bpy.data.objects.remove(tmp); bpy.data.curves.remove(cu)
    return out

L_VIDEO = word2("VIDEO", 1.55, 1.25)
L_EDIT = word2("EDITING", 0.25, 1.0)
letters = L_VIDEO + L_EDIT
O_LET = L_VIDEO[4]
O_POS = O_LET.location.copy()

# ulet slova: iz dubine, stagger po 1 frejm, udar ~f12
for i, o in enumerate(letters):
    fin = o.location.copy()
    st = 1 + i * 1 if o in L_VIDEO else 3 + (i - 5) * 1
    land = st + 7
    side = (o.location.x) * 0.6
    key(o, 0, loc=(fin.x + side, 26, fin.z + 4.0), rot=(math.radians(random.uniform(-120, 120)), math.radians(random.uniform(-90, 90)), math.radians(random.uniform(-60, 60))))
    key(o, st, loc=(fin.x + side, 26, fin.z + 4.0))
    key(o, land, loc=fin, rot=(0, 0, 0))
    key(o, land + 3, loc=(fin.x, fin.y + 0.06, fin.z))
    key(o, land + 8, loc=fin)
    set_interp(o, "EXPO", "EASE_OUT")
    # suptilno lebdenje pre prolaska kroz O
    key(o, 110, loc=fin, rot=(0, 0, 0))
    key(o, 150, loc=(fin.x * 1.25, fin.y - 0.4 * (1 if o is not O_LET else 0), fin.z + (fin.z - O_POS.z) * 0.15),
        rot=(0, math.radians(random.uniform(-8, 8)), 0))
    visible(o, 0, 175)

# laserska linija (hook u prvoj sekundi)
M_LASER = emit_mat("Laser", (0.35, 0.65, 1.0), 0)
laser = box("Laser", (30, 0.004, 0.006), (0, -0.4, 1.12), M_LASER)
em = M_LASER.node_tree.nodes["Emission"].inputs[1]
kv(em, 0, 0); kv(em, 1, 90); kv(em, 6, 60); kv(em, 14, 8); kv(em, 40, 1.2); kv(em, 150, 1.2); kv(em, 170, 0)
key(laser, 0, scale=(0.02, 1, 1)); key(laser, 5, scale=(1, 1, 1))
set_interp(laser, "EXPO", "EASE_OUT")
visible(laser, 0, 175)

# svetla S1
k1 = area("S1_Key", (0, -4, 8.5), 0, 3, (1, 0.97, 0.94), rot=(math.radians(40), 0, 0))
kenergy(k1, 0, 0); kenergy(k1, 6, 0); kenergy(k1, 9, 2600); kenergy(k1, 30, 380); kenergy(k1, 150, 320)
r1 = area("S1_Rim", (0, 3.5, 3.0), 900, 8, (0.25, 0.5, 1.0), rot=(math.radians(-60), 0, 0), sy=2)
r1.data.shape = "RECTANGLE"
kenergy(r1, 0, 0); kenergy(r1, 7, 0); kenergy(r1, 10, 1600); kenergy(r1, 40, 900)
sw = spot("S1_Sweep", (-7, -4, 3.5), 0, 22, (1, 1, 1), 0.3)
aim(sw, (-3, 0, 1.3))
kenergy(sw, 78, 0); kenergy(sw, 84, 2500); kenergy(sw, 118, 2500); kenergy(sw, 126, 0)
key(sw, 78, loc=(-7, -4, 3.5)); key(sw, 126, loc=(7, -4, 3.5))
# zakrenut snop prati slova
tgt = empty("SweepTgt", (-3, 0, 1.3)); key(tgt, 78, loc=(-3.5, 0, 1.3)); key(tgt, 126, loc=(3.5, 0, 1.3))
c = sw.constraints.new("TRACK_TO"); c.target = tgt; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
for o in (k1, r1, sw): visible(o, 0, 175)

# ============================================================ S2: BJJ
C2 = Vector((0, 30, 0))
S2_ROOT = empty("S2_ROOT", C2)
def p2(o):
    o.parent = S2_ROOT; o.location -= C2; return o

M_MAT = mat("Tatami", (0.018, 0.02, 0.024), 0, 0.75)
M_MAT_B = mat("TatamiBorder", (0.02, 0.10, 0.32), 0, 0.7)
M_LINE = emit_mat("MatLine", (0.3, 0.6, 1.0), 0.0)
mat_main = p2(box("Mat", (8.0, 8.0, 0.08), C2 + Vector((0, 0, 0.04)), M_MAT))
for sx, sy, w, h in ((0, 4.6, 10.4, 1.2), (0, -4.6, 10.4, 1.2), (4.6, 0, 1.2, 8.0), (-4.6, 0, 1.2, 8.0)):
    p2(box("MatB", (w, h, 0.08), C2 + Vector((sx, sy, 0.04)), M_MAT_B))
# svetleca ivica i centralni krug
for sx, sy, w, h in ((0, 4.0, 8.0, 0.03), (0, -4.0, 8.0, 0.03), (4.0, 0, 0.03, 8.0), (-4.0, 0, 0.03, 8.0)):
    p2(box("MatLine", (w, h, 0.005), C2 + Vector((sx, sy, 0.083)), M_LINE))
bpy.ops.mesh.primitive_torus_add(major_radius=1.6, minor_radius=0.012, location=C2 + Vector((0, 0, 0.085)))
ring = bpy.context.active_object; ring.scale.z = 0.3; ring.data.materials.append(M_LINE); p2(ring)
ml = M_LINE.node_tree.nodes["Emission"].inputs[1]
kv(ml, 150, 0); kv(ml, f(T["godina"]) - 2, 0.4); kv(ml, f(T["godina"]) + 2, 9); kv(ml, f(T["godina"]) + 12, 2.5)
kv(ml, f(T["jiujitsu"]), 2.5); kv(ml, f(T["jiujitsu"]) + 3, 8); kv(ml, f(T["jiujitsu"]) + 14, 2.5)
kv(ml, f(T["kreativnost"]), 2.5); kv(ml, f(T["kreativnost"]) + 3, 8); kv(ml, f(T["kreativnost"]) + 14, 3)
kv(ml, 284, 3); kv(ml, 292, 14); kv(ml, 312, 6)

# --- stilizovani likovi bez lica (poza: bacanje preko kuka, zamrznut trenutak)
def limb(name, a, b, r1, r2, m, parent):
    a, b = Vector(a), Vector(b)
    d = b - a; L = d.length
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=r1, radius2=r2, depth=L, location=(a + b) / 2)
    o = bpy.context.active_object; o.name = name
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    for p_, r in ((a, r1), (b, r2)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=r, location=p_)
        s = bpy.context.active_object; s.data.materials.append(m); s.parent = parent
        s.matrix_parent_inverse = parent.matrix_world.inverted()
        for poly in s.data.polygons: poly.use_smooth = True
    o.data.materials.append(m); o.parent = parent
    o.matrix_parent_inverse = parent.matrix_world.inverted()
    for poly in o.data.polygons: poly.use_smooth = True
    return o

def ellip(name, c, sc, rot, m, parent):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1, location=c)
    o = bpy.context.active_object; o.name = name; o.scale = sc; o.rotation_euler = rot
    o.data.materials.append(m); o.parent = parent; o.matrix_parent_inverse = parent.matrix_world.inverted()
    for poly in o.data.polygons: poly.use_smooth = True
    return o

def figure(name, J, m, belt_m, parent):
    """J: dict zglobova (lokalno u odnosu na centar tatamija)"""
    g = empty(name + "_root", C2); g.parent = parent; g.matrix_parent_inverse = parent.matrix_world.inverted()
    P = lambda k: C2 + Vector(J[k])
    # trup: grudi + karlica elipsoidi poravnati sa kicmom
    spine = P("chest") - P("pelvis")
    q = spine.to_track_quat("Z", "Y").to_euler()
    ellip(name + "_pelvis", P("pelvis") + spine * 0.12, (0.17, 0.12, 0.17), q, m, g)
    ellip(name + "_chest", P("chest") - spine * 0.08, (0.21, 0.13, 0.25), q, m, g)
    limb(name + "_spine", P("pelvis"), P("chest"), 0.13, 0.15, m, g)
    limb(name + "_neck", P("chest") + spine.normalized() * 0.14, P("head"), 0.05, 0.05, m, g)
    hd = P("head") - P("chest")
    ellip(name + "_head", P("head"), (0.105, 0.115, 0.135), hd.to_track_quat("Z", "Y").to_euler(), m, g)
    for s in ("L", "R"):
        limb(name + "_uarm" + s, P("sh" + s), P("el" + s), 0.062, 0.05, m, g)
        limb(name + "_farm" + s, P("el" + s), P("ha" + s), 0.05, 0.04, m, g)
        limb(name + "_thigh" + s, P("hip" + s), P("kn" + s), 0.095, 0.065, m, g)
        limb(name + "_shin" + s, P("kn" + s), P("ft" + s), 0.062, 0.045, m, g)
        limb(name + "_shoulder" + s, P("chest") + (P("sh" + s) - P("chest")) * 0.3, P("sh" + s), 0.09, 0.07, m, g)
    # pojas
    bpy.ops.mesh.primitive_torus_add(major_radius=0.165, minor_radius=0.028, location=P("pelvis") + spine * 0.18)
    b = bpy.context.active_object; b.rotation_euler = q; b.scale = (1, 0.78, 1)
    b.data.materials.append(belt_m); b.parent = g; b.matrix_parent_inverse = g.matrix_world.inverted()
    return g

M_FIG_A = mat("FigA", (0.035, 0.037, 0.042), 0.0, 0.38, spec=0.6)
M_FIG_B = mat("FigB", (0.82, 0.83, 0.86), 0.0, 0.42)
M_BELT = mat("Belt", (0.01, 0.01, 0.012), 0, 0.6)

# A baca (lice ka -X), B leti preko kuka A
JA = dict(pelvis=(0.15, 0, 0.86), chest=(-0.25, 0, 1.16), head=(-0.50, 0, 1.20),
          shL=(-0.22, 0.20, 1.25), shR=(-0.25, -0.20, 1.23),
          elL=(-0.50, 0.25, 1.02), haL=(-0.70, 0.08, 0.97),
          elR=(-0.55, -0.25, 1.05), haR=(-0.72, -0.05, 1.00),
          hipL=(0.15, 0.13, 0.86), hipR=(0.15, -0.13, 0.86),
          knL=(-0.06, 0.25, 0.48), knR=(0.00, -0.25, 0.47),
          ftL=(0.10, 0.30, 0.06), ftR=(0.14, -0.30, 0.06))
JB = dict(pelvis=(0.28, 0.02, 1.98), chest=(-0.18, 0.05, 1.66), head=(-0.60, 0.12, 1.52),
          shL=(-0.20, 0.26, 1.72), shR=(-0.16, -0.16, 1.60),
          elL=(-0.32, 0.56, 1.98), haL=(-0.20, 0.78, 2.28),
          elR=(-0.46, -0.12, 1.30), haR=(-0.70, -0.02, 1.02),
          hipL=(0.28, 0.14, 1.98), hipR=(0.28, -0.10, 1.98),
          knL=(0.58, 0.22, 2.34), knR=(0.66, -0.16, 2.18),
          ftL=(0.98, 0.26, 2.60), ftR=(1.04, -0.22, 2.48))
FIGS = empty("FIGS", C2); FIGS.parent = S2_ROOT; FIGS.location = (0, 0, 0)
FA = figure("FigA", JA, M_FIG_A, M_BELT, FIGS)
FB = figure("FigB", JB, M_FIG_B, M_BELT, FIGS)
# bullet-time: B se jedva primetno okrece/podize
key(FB, 160, loc=FB.location.copy(), rot=(0, 0, 0))
key(FB, 300, loc=FB.location + Vector((-0.05, 0, 0.06)), rot=(math.radians(-5), 0, 0))
set_interp(FB, "LINEAR")

# cestice prasine u snopu
M_DUST = emit_mat("Dust", (0.75, 0.85, 1.0), 6)
for i in range(70):
    p = C2 + Vector((random.uniform(-2.5, 2.5), random.uniform(-2.5, 2.5), random.uniform(0.1, 3.2)))
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=random.uniform(0.004, 0.01), location=p)
    d = bpy.context.active_object; d.data.materials.append(M_DUST); p2(d)
    key(d, 160, loc=d.location.copy())
    key(d, 320, loc=d.location + Vector((random.uniform(-0.15, 0.15), random.uniform(-0.15, 0.15), random.uniform(0.05, 0.25))))
    set_interp(d, "LINEAR")

# svetla S2 (deca S2_ROOT da se skaliraju zajedno)
top = spot("S2_Top", C2 + Vector((0, 0, 9)), 9000, 46, (1, 0.97, 0.93), 0.35, 0.25); aim(top, C2); p2(top)
rimL = area("S2_RimL", C2 + Vector((-4, 5, 2.2)), 1400, 4, (0.25, 0.5, 1.0)); aim(rimL, C2 + Vector((0, 0, 1.2))); p2(rimL)
rimR = area("S2_RimR", C2 + Vector((5, -3, 3)), 700, 3, (0.3, 0.55, 1.0)); aim(rimR, C2 + Vector((0, 0, 1.4))); p2(rimR)
fill = area("S2_Fill", C2 + Vector((-3, -6, 2)), 120, 6, (1, 1, 1)); aim(fill, C2 + Vector((0, 0, 1.2))); p2(fill)
for o in (top, rimL, rimR, fill):
    kenergy(o, 140, 0); kenergy(o, 165, o.data.energy if o.data.energy else 1)
kenergy(top, 165, 9000); kenergy(rimL, 165, 1400); kenergy(rimR, 165, 700); kenergy(fill, 165, 120)
kenergy(top, 140, 0); kenergy(rimL, 140, 0); kenergy(rimR, 140, 0); kenergy(fill, 140, 0)
# kada se svet smanji u monitor, svetla moraju da oslabe (energija ~ skala^2)
for o, e in ((top, 9000), (rimL, 1400), (rimR, 700), (fill, 120)):
    kenergy(o, 290, e); kenergy(o, 316, e * 0.16)

# tranzicija S2 -> monitor (S3)
MON_C = Vector((0, 33.6, 0.06)); MON_W, MON_H = 6.4, 3.6
SC = 0.40
key(S2_ROOT, 288, loc=C2, scale=1.0)
key(S2_ROOT, 316, loc=MON_C, scale=SC)
for fc in S2_ROOT.animation_data.action.fcurves:
    for k in fc.keyframe_points: k.interpolation = "BEZIER"; k.easing = "EASE_IN_OUT"
for o in [S2_ROOT] + list(S2_ROOT.children_recursive):
    if o.type in ("MESH", "LIGHT", "EMPTY"):
        visible(o, 140, 326)

# ============================================================ S3: montazni prostor
M_GLASS = mat("Glass", (0.012, 0.014, 0.02), 0.0, 0.12, alpha=0.88, spec=0.7)
M_EDGE = emit_mat("UIEdge", (0.25, 0.55, 1.0), 2.2)
M_UIBG = mat("UIBg", (0.01, 0.011, 0.014), 0, 0.3)
M_TRACK = mat("Track", (0.03, 0.033, 0.04), 0, 0.4)
S3 = []

def frame_panel(name, w, h, loc, inner_mat, rot=(0, 0, 0), edge=0.012, depth=0.04):
    root = empty(name, loc); root.rotation_euler = rot
    body = rrect(name + "_body", w + 0.12, h + 0.12, 0.06, depth, (0, 0, 0))
    setmats(body, M_GLASS, M_GLASS, M_EDGE)
    body.parent = root
    scr = plane(name + "_scr", w, h, (0, 0, depth / 2 + 0.002), inner_mat)
    scr.parent = root
    S3.extend([root, body, scr])
    return root, scr

# monitor (pozadina za tatami tokom tranzicije, zatim prikazuje klip)
M_MON = img_mat("MonitorImg", os.path.join(TEX, "clip_01_graded.png"), estr=0.0, rough=0.2)
mon_em = M_MON.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
mon_bc = M_MON.node_tree.nodes["Principled BSDF"].inputs["Base Color"]
kv(mon_em, 300, 0.0); kv(mon_em, 316, 0.0); kv(mon_em, 320, 5.0); kv(mon_em, 330, 1.25)
mon_root, mon_scr = frame_panel("Monitor", MON_W, MON_H, MON_C - Vector((0, 0, 0.05)), M_MON)
plane("TC", 1.4, 0.26, MON_C + Vector((-2.4, -2.1, 0.0)), img_mat("TCm", os.path.join(TEX, "tag_tc.png"), 1.6, alpha=True))
S3.append(bpy.data.objects["TC"])
plane("PV", 1.2, 0.22, MON_C + Vector((-2.5, 2.05, 0.0)), img_mat("PVm", os.path.join(TEX, "tag_preview.png"), 1.2, alpha=True))
S3.append(bpy.data.objects["PV"])

# skopovi
for i, (fn, w, h) in enumerate((("scope_wave_post.png", 2.6, 1.62), ("scope_vec_post.png", 1.62, 1.62), ("scope_hist_post.png", 2.3, 1.62))):
    x = (-2.75, -0.45, 1.85)[i] + w / 2 - 0.0
    m = img_mat("Scope%d" % i, os.path.join(TEX, fn), 1.6, 0.3)
    r, s = frame_panel("Scope%d" % i, w, h, Vector((x - 0.95, 29.9, 0.35)), m)
    key(r, 300, loc=r.location + Vector((0, 0, -1.2)), rot=(0, 0, 0))
    key(r, 322 + i * 4, loc=r.location + Vector((0, 0, 1.2)), rot=(math.radians(10), 0, 0))
    set_interp(r, "BEZIER", "EASE_OUT")

# timeline
TL_Y0 = 27.6
tl_root = empty("Timeline", (0, 0, 0)); S3.append(tl_root)
tracks = []
for i, name in enumerate(["V3", "V2", "V1", "A1", "A2"]):
    y = TL_Y0 - i * 0.62
    t = box("Track_" + name, (7.6, 0.5, 0.03), (0.15, y, 0.12), M_TRACK, 0.01); S3.append(t)
    tg = plane("Tag_" + name, 0.34, 0.26, (-4.05, y, 0.14), img_mat("Tag%s" % name, os.path.join(TEX, "tag_%s.png" % name), 1.4, alpha=True))
    S3.append(tg); tracks.append(y)
CL = ["clip_%02d" % i for i in range(1, 9)]
x = -3.6
clip_blocks = []
rng = random.Random(3)
for row, y in enumerate(tracks[:3]):
    x = -3.6 + rng.uniform(0, 0.6) * (row > 0)
    while x < 3.6:
        w = rng.uniform(0.6, 1.5)
        if x + w > 3.9: w = 3.9 - x
        if w < 0.3: break
        cn = rng.choice(CL)
        m = img_mat("Blk_%d_%.2f" % (row, x), os.path.join(TEX, cn + "_graded.png"), 0.9, 0.35)
        b = rrect("Blk", w - 0.04, 0.42, 0.04, 0.05, (x + w / 2, y, 0.17))
        setmats(b, m, M_UIBG, M_EDGE)
        clip_blocks.append(b); S3.append(b)
        x += w + rng.choice([0.0, 0.0, 0.08])
m_vo = img_mat("VOWave", os.path.join(TEX, "vo_wave.png"), 1.1)
vo = rrect("VO", 7.4, 0.42, 0.04, 0.05, (0.15, tracks[3], 0.17)); setmats(vo, m_vo, M_UIBG, M_EDGE); S3.append(vo)
mu = rrect("MUS", 7.4, 0.42, 0.04, 0.05, (0.15, tracks[4], 0.17))
setmats(mu, img_mat("MusWave", os.path.join(TEX, "vo_wave.png"), 0.6), M_UIBG, M_EDGE); S3.append(mu)
# blokovi uleću redom (kao da se montaza slaze)
for i, b in enumerate(clip_blocks):
    fin = b.location.copy()
    key(b, 300 + i * 2, loc=fin + Vector((0, 0, 2.5)), scale=(1, 1, 1))
    key(b, 314 + i * 2, loc=fin)
    set_interp(b, "BACK", "EASE_OUT")

# keyframe dijamanti
M_KF = emit_mat("KF", (0.35, 0.65, 1.0), 4)
M_KF_ON = emit_mat("KFOn", (1, 1, 1), 12)
kf_y = TL_Y0 + 0.62
kfl = box("KFLane", (7.6, 0.36, 0.02), (0.15, kf_y, 0.12), M_TRACK, 0.01); S3.append(kfl)
playhead_x0, playhead_x1 = -3.7, 3.9
PH0, PH1 = 318, 412
for i in range(14):
    xk = -3.4 + i * 0.52 + rng.uniform(-0.1, 0.1)
    bpy.ops.mesh.primitive_cube_add(size=0.16, location=(xk, kf_y, 0.2))
    d = bpy.context.active_object; d.rotation_euler = (0, 0, math.radians(45)); d.scale = (1, 1, 0.35)
    d.data.materials.append(M_KF); S3.append(d)
    t_pass = PH0 + (xk - playhead_x0) / (playhead_x1 - playhead_x0) * (PH1 - PH0)
    key(d, int(t_pass) - 1, scale=(1, 1, 0.35)); key(d, int(t_pass) + 2, scale=(1.8, 1.8, 0.6)); key(d, int(t_pass) + 8, scale=(1.15, 1.15, 0.4))
    key(d, 300, scale=(0.01, 0.01, 0.01)); key(d, 322 + i, scale=(1, 1, 0.35))
# playhead
M_PH = emit_mat("Playhead", (1, 1, 1), 6)
ph = box("Playhead", (0.025, 4.0, 0.02), (playhead_x0, TL_Y0 - 1.0, 0.3), M_PH); S3.append(ph)
phh = box("PlayheadHead", (0.16, 0.16, 0.03), (0, 2.05, 0), M_PH); phh.parent = ph; S3.append(phh)
key(ph, PH0, loc=(playhead_x0, TL_Y0 - 1.0, 0.3)); key(ph, PH1, loc=(playhead_x1, TL_Y0 - 1.0, 0.3))
set_interp(ph, "LINEAR")

# Reels kartice (izranjaju na "dinamicnih Reelsova")
fr_reels = f(T["reels"]) - 4
for i, cn in enumerate(["clip_02", "clip_04", "clip_05"]):
    m = img_mat("Reel%d" % i, os.path.join(TEX, cn + "_graded.png"), 1.0, 0.3)
    r, s = frame_panel("Reel%d" % i, 0.9, 1.6, Vector((-2.4 + i * 1.15, 24.9, 0.25)), m)
    key(r, fr_reels + i * 3, loc=r.location.copy(), rot=(0, 0, 0), scale=0.001)
    key(r, fr_reels + i * 3 + 1, scale=1.0)
    key(r, fr_reels + i * 3 + 9, loc=r.location + Vector((0, 0.3, 1.2)), rot=(math.radians(68), 0, math.radians(-6 + i * 6)))
    key(r, 412, loc=r.location + Vector((0, 0.45, 1.35)), rot=(math.radians(64), 0, math.radians(-8 + i * 8)))
    set_interp(r, "BACK", "EASE_OUT")
# cinematic (2.39:1) panel sa letterbox-om
fr_cin = f(T["cinematic"]) - 3
m = img_mat("Cine", os.path.join(TEX, "clip_06_graded.png"), 1.0, 0.3)
cr, cs = frame_panel("Cine", 3.0, 1.255, Vector((2.1, 25.8, 0.3)), m)
for sgn in (1, -1):
    lb = plane("LB", 3.0, 0.16, (0, sgn * 0.55, 0.026), mat("LBm", (0, 0, 0), 0, 0.5)); lb.parent = cr; S3.append(lb)
key(cr, fr_cin, loc=cr.location + Vector((4, 0, 0.3)), rot=(math.radians(60), 0, math.radians(-25)))
key(cr, fr_cin + 12, loc=cr.location + Vector((0, 0.2, 1.7)), rot=(math.radians(62), 0, math.radians(-10)))
key(cr, 412, loc=cr.location + Vector((-0.2, 0.3, 1.85)), rot=(math.radians(60), 0, math.radians(-12)))
set_interp(cr, "BEZIER", "EASE_OUT")

# plutajuci slojevi (AE-style stack) iznad monitora
for i, cn in enumerate(["clip_03", "clip_07", "clip_08"]):
    m = img_mat("Layer%d" % i, os.path.join(TEX, cn + "_graded.png"), 0.9, 0.3)
    r, s = frame_panel("Layer%d" % i, 1.5, 0.85 if i == 1 else 2.66 * 0.5, Vector((3.5 + i * 0.25, 31.4 + i * 0.5, 0.9 + i * 0.55)), m,
                       rot=(math.radians(12), math.radians(-14), math.radians(-12 + i * 5)))
    key(r, 300, loc=r.location + Vector((2.5, 0, 0)))
    key(r, 330 + i * 5, loc=r.location.copy())
    key(r, 412, loc=r.location + Vector((0, 0, 0.25)))
    set_interp(r, "BEZIER", "EASE_OUT")

# svetla S3
s3k = area("S3_Key", (0, 28, 10), 1500, 14, (0.9, 0.95, 1.0)); aim(s3k, (0, 29, 0))
s3r = area("S3_Rim", (-6, 36, 3), 800, 6, BLUE); aim(s3r, (0, 30, 0.5))
S3 += [s3k, s3r]
# podloga ispod radnog prostora
void = plane("Void", 80, 80, (0, 30, -0.02), M_FLOOR); S3.append(void)
for o in S3:
    visible(o, 286, 414)
visible(floor, 0, 300)   # veliki pod ide pre tranzicije
key(mon_root, 286, scale=0.001); key(mon_root, 296, scale=1.0); set_interp(mon_root, "BEZIER", "EASE_OUT")

# ============================================================ S4: klipovi -> prica
C4 = Vector((0, 80, 0))
GW, GH = 3.6, 6.4
GC = C4 + Vector((0, 0, 3.6))
COLS, ROWS = 4, 6
tw, th = GW / COLS, GH / ROWS
GRID = empty("GRID", GC)
story = os.path.join(TEX, "clip_02_graded.png")
S4o = [GRID]
tiles = []
for r in range(ROWS):
    for c in range(COLS):
        # back lice = deo jedne slike (prica), front = nasumican klip
        cn = random.choice(CL)
        m_front = img_mat("TF_%d_%d" % (r, c), os.path.join(TEX, cn + ("_flat.png" if random.random() < 0.5 else "_graded.png")), 0.8, 0.3)
        m_back = bpy.data.materials.new("TB_%d_%d" % (r, c)); m_back.use_nodes = True
        nt = m_back.node_tree; p = nt.nodes["Principled BSDF"]
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(story, check_existing=True)
        mp = nt.nodes.new("ShaderNodeMapping"); tc = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(tc.outputs["UV"], mp.inputs[0]); nt.links.new(mp.outputs[0], t.inputs[0])
        # back lice ima mirror UV (gledano spreda je flip po X)
        # finalna rotacija X -90: lokalni +X = desno, lokalni +Y = dole -> obrni V
        mp.inputs["Scale"].default_value = (1.0 / COLS, -1.0 / ROWS, 1)
        mp.inputs["Location"].default_value = (c / COLS, (r + 1) / ROWS, 0)
        nt.links.new(t.outputs[0], p.inputs["Base Color"]); nt.links.new(t.outputs[0], p.inputs["Emission Color"])
        p.inputs["Emission Strength"].default_value = 1.0; p.inputs["Roughness"].default_value = 0.3
        o = rrect("Tile_%d_%d" % (r, c), tw - 0.035, th - 0.035, 0.025, 0.03, (0, 0, 0))
        setmats(o, m_front, m_back, M_EDGE)
        o.parent = GRID
        fin_loc = Vector(((c + 0.5) * tw - GW / 2, 0, (r + 0.5) * th - GH / 2))
        # front (+Z lokalno) ka kameri dok je haos; finalno back (-Z) ka kameri (-Y)
        fin_rot = Euler((math.radians(-90), 0, 0))   # lokalni -Z -> -Y? (vidi dole)
        tiles.append((o, fin_loc))
        S4o.append(o)

# orijentacija: rrect lice +Z. Rot X +90 -> +Z ide ka -Y (ka kameri). Finalno zelimo back (-Z) ka -Y => rot X -90.
for i, (o, fin) in enumerate(tiles):
    chaos = Vector((random.uniform(-4.5, 4.5), random.uniform(-4, 7), random.uniform(-3.2, 3.8)))
    chaos_rot = Euler((math.radians(90 + random.uniform(-35, 35)), math.radians(random.uniform(-40, 40)), math.radians(random.uniform(-30, 30))))
    drift = Vector((random.uniform(-0.4, 0.4), random.uniform(-0.4, 0.4), random.uniform(-0.3, 0.3)))
    st = 612 + int(random.uniform(0, 22)) if True else 0
    key(o, 528, loc=chaos, rot=chaos_rot, scale=1.0)
    key(o, st, loc=chaos + drift, rot=Euler((chaos_rot.x + 0.15, chaos_rot.y + 0.1, chaos_rot.z)))
    key(o, st + 34, loc=fin, rot=(math.radians(-90), 0, 0))
    key(o, 700, loc=fin, rot=(math.radians(-90), 0, 0))
    for fc in o.animation_data.action.fcurves:
        ks = fc.keyframe_points
        if len(ks) < 2: continue
        ks[0].interpolation = "LINEAR"
        ks[1].interpolation = "BEZIER"; ks[1].easing = "EASE_IN_OUT"
        ks[1].handle_right_type = "AUTO_CLAMPED"
# hladnije ivice pre sklapanja, zatim spajanje bez razmaka (scale tile malo veci)
for o, fin in tiles:
    key(o, 690, scale=1.0); key(o, 698, scale=(1.012, 1.012, 1.0))

# svetlosni prelaz preko sklopljene slike
M_SWEEP = emit_mat("Sweep", (0.6, 0.8, 1.0), 0)
swp = box("Sweep", (0.08, 0.02, GH + 1), GC + Vector((-3, -0.12, 0)), M_SWEEP); visible(swp, 692, 718)
sws = M_SWEEP.node_tree.nodes["Emission"].inputs[1]
kv(sws, 694, 0); kv(sws, 698, 25); kv(sws, 712, 25); kv(sws, 716, 0)
key(swp, 696, loc=GC + Vector((-2.4, -0.12, 0)), rot=(0, math.radians(0), math.radians(0)))
key(swp, 714, loc=GC + Vector((2.4, -0.12, 0)))
set_interp(swp, "BEZIER", "EASE_IN_OUT")

# sazimanje price u liniju svetla
key(GRID, 716, scale=(1, 1, 1)); key(GRID, 742, scale=(1.02, 1, 0.004))
for fc in GRID.animation_data.action.fcurves:
    for k in fc.keyframe_points: k.interpolation = "EXPO"; k.easing = "EASE_IN"
M_LINE5 = emit_mat("Horizon", (0.45, 0.7, 1.0), 0)
hl = box("HorizonLine", (GW, 0.01, 0.012), GC, M_LINE5)
hls = M_LINE5.node_tree.nodes["Emission"].inputs[1]
kv(hls, 734, 0); kv(hls, 742, 60); kv(hls, 752, 40); kv(hls, int(f(T["pocetak"])), 45); kv(hls, 800, 22); kv(hls, NF, 18)
key(hl, 738, scale=(1, 1, 1)); key(hl, 790, scale=(14, 1, 1)); key(hl, NF, scale=(16, 1, 1))
set_interp(hl, "BEZIER", "EASE_OUT")
# odsjaj/halo oko linije
M_HALO = emit_mat("Halo", (0.15, 0.35, 0.9), 0)
halo = plane("Halo", 60, 0.9, GC + Vector((0, 0.3, 0)), M_HALO, rot=(math.radians(90), 0, 0))
hs = M_HALO.node_tree.nodes["Emission"].inputs[1]
kv(hs, 740, 0); kv(hs, 760, 1.1); kv(hs, NF, 0.8)
# halo: providan gradient (koristimo transparent mix)
nt = M_HALO.node_tree
tcn = nt.nodes.new("ShaderNodeTexCoord"); grd = nt.nodes.new("ShaderNodeTexGradient"); grd.gradient_type = "QUADRATIC_SPHERE"
mpn = nt.nodes.new("ShaderNodeMapping"); mpn.inputs["Scale"].default_value = (0.034, 2.3, 1)
mpn.inputs["Location"].default_value = (0, 0, 0)
nt.links.new(tcn.outputs["Object"], mpn.inputs[0]); nt.links.new(mpn.outputs[0], grd.inputs[0])
tr = nt.nodes.new("ShaderNodeBsdfTransparent"); mix = nt.nodes.new("ShaderNodeMixShader")
em_n = nt.nodes["Emission"]; out = nt.nodes["Material Output"]
nt.links.new(grd.outputs[1], mix.inputs[0]); nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(em_n.outputs[0], mix.inputs[2])
nt.links.new(mix.outputs[0], out.inputs[0])
M_HALO.blend_method = "BLEND"; M_HALO.shadow_method = "NONE"

# svetla S4/S5
s4k = area("S4_Key", C4 + Vector((0, -6, 8)), 1800, 8, (1, 0.97, 0.94)); aim(s4k, GC)
s4r = area("S4_Rim", C4 + Vector((0, 5, 6)), 900, 8, BLUE); aim(s4r, GC)
s4f = area("S4_Fill", C4 + Vector((-6, -4, 2)), 300, 5); aim(s4f, GC)
kenergy(s4k, 716, 1800); kenergy(s4k, 744, 60); kenergy(s4r, 716, 900); kenergy(s4r, 744, 40)
kenergy(s4f, 716, 300); kenergy(s4f, 744, 0)
S4o += [s4k, s4r, s4f]
floor4 = plane("Floor4", 120, 120, C4 + Vector((0, 10, 0)), M_FLOOR); S4o.append(floor4)
for o in S4o:
    visible(o, 520, NF + 1)
visible(hl, 520, NF + 1); visible(halo, 520, NF + 1)
# sazeti grid vise ne treba posle linije svetla
for o, _ in tiles:
    o.hide_render = True; o.keyframe_insert("hide_render", frame=746)
    for fc in o.animation_data.action.fcurves:
        if fc.data_path == "hide_render":
            for k in fc.keyframe_points: k.interpolation = "CONSTANT"

# ============================================================ kamere
def camera(name, lens=35, fstop=2.8, focus=None):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.sensor_fit = "AUTO"; cd.clip_start = 0.02; cd.clip_end = 400
    cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop
    o = link(bpy.data.objects.new(name, cd))
    t = empty(name + "_TGT"); c = o.constraints.new("TRACK_TO"); c.target = t
    c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
    fo = empty(name + "_FOCUS"); cd.dof.focus_object = fo
    return o, t, fo

CAM, CT, CF = camera("CAM_1_3", 32, 2.2)
OX, OZ = O_POS.x, O_POS.z
KEYS = [  # frame, cam, target, focus
    (0,   (1.0, -4.2, 0.55), (0.25, 0, 1.45), (0.25, 0, 1.3)),
    (14,  (0.8, -5.2, 0.6),  (0.15, 0, 1.4),  (0.15, 0, 1.3)),
    (60,  (-0.2, -6.3, 0.85), (0.0, 0, 1.35), (0, 0, 1.3)),
    (108, (-1.0, -7.3, 1.3), (0.0, 0, 1.30), (0, 0, 1.3)),
    (132, (OX * 0.6, -4.2, OZ + 0.15), (OX, 0, OZ), (OX, 0, OZ)),
    (150, (OX, -0.05, OZ), (OX, 6, OZ - 0.2), (OX, 0, OZ)),
    (166, (OX * 0.3, 14.0, 1.9), (0, 30, 1.2), (0, 30, 1.3)),
    (200, (-4.6, 26.2, 1.25), (0, 30, 1.35), (0, 30, 1.45)),
    (250, (-3.2, 34.0, 1.0), (0, 30, 1.45), (0, 30, 1.45)),
    (280, (2.6, 33.0, 2.2), (0, 30, 1.3), (0, 30, 1.3)),
    (296, (0.4, 30.4, 9.0), (0, 30.05, 0), (0, 30, 0.5)),
    (318, (0.0, 32.4, 11.5), (0, 32.0, 0), (0, 33.6, 0)),
    (348, (0.0, 21.0, 7.2), (0, 27.4, 0.6), (0, 26, 0.8)),
    (372, (2.6, 22.6, 4.8), (1.2, 27.0, 1.0), (1.6, 26, 1.6)),
    (394, (0.0, 29.0, 6.2), (0, 33.6, 0), (0, 33.6, 0)),
    (410, (0.0, 33.55, 1.55), (0, 33.62, 0), (0, 33.6, 0)),
]
for fr, cp, tp, fp in KEYS:
    key(CAM, fr, loc=cp); key(CT, fr, loc=tp); key(CF, fr, loc=fp)
for o in (CAM, CT, CF):
    for fc in o.animation_data.action.fcurves:
        for k in fc.keyframe_points: k.interpolation = "BEZIER"; k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"
# brzi zum kroz O (ubrzanje) i vrh kamere u S2
CAM.data.lens = 32
CAM.data.keyframe_insert("lens", frame=120); CAM.data.lens = 24; CAM.data.keyframe_insert("lens", frame=150)
CAM.data.lens = 35; CAM.data.keyframe_insert("lens", frame=175)
CAM.data.dof.aperture_fstop = 2.2; CAM.data.dof.keyframe_insert("aperture_fstop", frame=280)
CAM.data.dof.aperture_fstop = 8.0; CAM.data.dof.keyframe_insert("aperture_fstop", frame=300)
CAM.data.dof.aperture_fstop = 2.8; CAM.data.dof.keyframe_insert("aperture_fstop", frame=340)
# blago drhtanje rukom drzane kamere
for fc in CAM.animation_data.action.fcurves:
    if fc.data_path == "location":
        n = fc.modifiers.new("NOISE"); n.scale = 40; n.strength = 0.025; n.phase = fc.array_index * 13

CAM4, CT4, CF4 = camera("CAM_4_5", 35, 2.0)
K4 = [
    (528, (3.0, 66.5, 2.6), (0, 80, 3.4), (0, 78, 3.4)),
    (600, (-1.6, 68.6, 3.9), (0, 80, 3.6), (0, 79, 3.6)),
    (650, (0.6, 69.6, 3.5), (0, 80, 3.6), (0, 80, 3.6)),
    (700, (0.0, 70.0, 3.6), (0, 80, 3.6), (0, 80, 3.6)),
    (740, (0.0, 71.0, 3.6), (0, 80, 3.6), (0, 80, 3.6)),
    (790, (0.0, 70.6, 4.2), (0, 80, 3.2), (0, 80, 3.6)),
    (NF, (0.0, 70.2, 4.5), (0, 80, 3.1), (0, 80, 3.6)),
]
for fr, cp, tp, fp in K4:
    key(CAM4, fr, loc=cp); key(CT4, fr, loc=tp); key(CF4, fr, loc=fp)
for o in (CAM4, CT4, CF4):
    for fc in o.animation_data.action.fcurves:
        for k in fc.keyframe_points: k.interpolation = "BEZIER"; k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"
for fc in CAM4.animation_data.action.fcurves:
    if fc.data_path == "location":
        n = fc.modifiers.new("NOISE"); n.scale = 50; n.strength = 0.02; n.phase = fc.array_index * 7

scn.camera = CAM
m1 = scn.timeline_markers.new("S1_S3", frame=0); m1.camera = CAM
m2 = scn.timeline_markers.new("S4_S5", frame=520); m2.camera = CAM4

# ------------------------------------------------------------ kompozitor
scn.use_nodes = True
nt = scn.node_tree; nt.nodes.clear()
rl = nt.nodes.new("CompositorNodeRLayers")
gl = nt.nodes.new("CompositorNodeGlare"); gl.glare_type = "FOG_GLOW"; gl.quality = "MEDIUM"; gl.threshold = 1.2; gl.size = 7; gl.mix = -0.85
ld = nt.nodes.new("CompositorNodeLensdist"); ld.use_fit = True
ld.inputs["Distortion"].default_value = -0.006; ld.inputs["Dispersion"].default_value = 0.012
out = nt.nodes.new("CompositorNodeComposite")
nt.links.new(rl.outputs["Image"], gl.inputs[0]); nt.links.new(gl.outputs[0], ld.inputs[0]); nt.links.new(ld.outputs[0], out.inputs[0])

bpy.ops.wm.save_as_mainfile(filepath=B("portfolio.blend"))
print("SAVED", B("portfolio.blend"))
